from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from workspaces.models import WorkspaceMember
from workspaces.role_permissions import has_workspace_permission

from chat.models import Chat, ChatMember, Message

from tasks.models import TaskStatus
from audit.models import ActivityLog

from .models import Project, ProjectMember, ProjectRole
from .permissions import IsProjectManager, IsProjectMember
from .serializers import ProjectMemberSerializer, ProjectRoleSerializer, ProjectSerializer

from config.pagination import OptionalPaginationMixin


# Summary: Служебная функция `_allowed_workspace_ids_for_code` выполняет внутренний шаг обработки данных.
def _allowed_workspace_ids_for_code(user, code: str):
    ws_ids = (
        WorkspaceMember.objects
        .filter(user=user, is_active=True)
        .values_list('workspace_id', flat=True)
        .distinct()
    )
    out = []
    for ws_id in ws_ids:
        if has_workspace_permission(user, int(ws_id), code):
            out.append(int(ws_id))
    return out


# Summary: Класс `ProjectViewSet` описывает сущность и связанную с ней логику.
class ProjectViewSet(OptionalPaginationMixin, viewsets.ModelViewSet):
    serializer_class = ProjectSerializer
    permission_classes = [IsAuthenticated]

    # Summary: Функция `get_queryset` реализует сценарий: get queryset.
    def get_queryset(self):
        # projects where user is a member + has explicit project.view permission in workspace
        allowed_ws = _allowed_workspace_ids_for_code(self.request.user, 'project.view')
        if not allowed_ws:
            return Project.objects.none()
        return Project.objects.filter(
            workspace_id__in=allowed_ws,
            members__user=self.request.user,
            members__is_active=True,
        ).order_by('-created_at', '-id').distinct()

    # Summary: Функция `perform_create` реализует сценарий: perform create.
    def perform_create(self, serializer):
        ws_id = serializer.validated_data.get('workspace_id')
        if not ws_id:
            # fallback for clients that send workspace as FK
            ws = serializer.validated_data.get('workspace')
            ws_id = getattr(ws, 'id', None)
        if not ws_id:
            try:
                ws_id = int(self.request.data.get('workspace_id') or 0)
            except Exception:
                ws_id = None
        if not ws_id:
            raise PermissionDenied('workspace_id required')
        wm = WorkspaceMember.objects.filter(
            workspace_id=ws_id,
            user=self.request.user,
            is_active=True,
        ).select_related('role').first()
        if not wm:
            raise PermissionDenied('Not a workspace member')

        if not has_workspace_permission(self.request.user, int(ws_id), 'project.create'):
            raise PermissionDenied('Недостаточно прав для создания проекта')
        extra = {}
        if 'workspace_id' not in serializer.validated_data:
            extra['workspace_id'] = int(ws_id)
        proj = serializer.save(created_by=self.request.user, **extra)
        manager_role = ProjectRole.objects.get(id=1)
        ProjectMember.objects.create(project=proj, user=self.request.user, role=manager_role)

        # Default task statuses (Kanban columns)
        defaults = [
            ('Backlog', 0, False),
            ('In Progress', 1, False),
            ('Review', 2, False),
            ('Done', 3, True),
        ]
        for name, position, is_done in defaults:
            TaskStatus.objects.get_or_create(
                project=proj,
                name=name,
                defaults={'position': position, 'is_done': is_done},
            )

        # Project chat (one per project)
        try:
            chat = Chat.objects.get_or_create(
                workspace=proj.workspace,
                project=proj,
                type_id=3,
                defaults={'title': f'Проект: {proj.key}', 'created_by': self.request.user},
            )[0]
            ChatMember.objects.get_or_create(chat=chat, user=self.request.user, defaults={'role': 'owner'})
            Message.objects.create(chat=chat, sender=None, type_id=2, body='Чат проекта создан')
        except Exception:
            pass

        # Audit
        try:
            ActivityLog.objects.create(
                workspace=proj.workspace,
                project=proj,
                actor=self.request.user,
                entity_type='project',
                entity_id=proj.id,
                action='create',
                payload={'key': proj.key, 'name': proj.name},
            )
        except Exception:
            pass

    # Summary: Функция `perform_update` реализует сценарий: perform update.
    def perform_update(self, serializer):
        project = serializer.instance
        if not has_workspace_permission(self.request.user, int(project.workspace_id), 'project.update'):
            raise PermissionDenied('Недостаточно прав для редактирования проекта')
        serializer.save()

    # Summary: Функция `perform_destroy` реализует сценарий: perform destroy.
    def perform_destroy(self, instance):
        if not has_workspace_permission(self.request.user, int(instance.workspace_id), 'project.delete'):
            raise PermissionDenied('Недостаточно прав для удаления проекта')
        instance.delete()

    # Summary: Функция `get_permissions` реализует сценарий: get permissions.
    def get_permissions(self):
        if self.action in ('retrieve','update','partial_update','destroy','members'):
            return [IsAuthenticated(), IsProjectMember()]
        return super().get_permissions()

    # Summary: Функция `members` реализует сценарий: members.
    @action(detail=True, methods=['get','post'], url_path='members')
    def members(self, request, pk=None):
        project = self.get_object()
        if request.method == 'GET':
            members = ProjectMember.objects.filter(project=project).select_related('role')
            return Response(ProjectMemberSerializer(members, many=True).data)

        if not (
            IsProjectManager().has_object_permission(request, self, project)
            or has_workspace_permission(request.user, project.workspace_id, 'project.members.manage')
        ):
            return Response({'detail':'Forbidden'}, status=status.HTTP_403_FORBIDDEN)

        ser = ProjectMemberSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        user_id = ser.validated_data['user_id']
        role_id = ser.validated_data['role_id']
        role = ProjectRole.objects.get(id=role_id)
        obj, created = ProjectMember.objects.update_or_create(
            project=project,
            user_id=user_id,
            defaults={'role': role, 'is_active': True},
        )

        # Auto-add project members to the project chat and leave a system message.
        try:
            chat = Chat.objects.filter(type_id=3, project=project).first()
            if chat:
                ChatMember.objects.get_or_create(chat=chat, user_id=int(user_id), defaults={'role': 'member'})

                # System message "X added Y" (no sender)
                if created:
                    try:
                        added_user = request.user.__class__.objects.get(id=int(user_id))
                        body = f"{request.user.username} добавил(а) {added_user.username} в проект"
                    except Exception:
                        body = f"{request.user.username} добавил(а) пользователя #{user_id} в проект"
                    Message.objects.create(chat=chat, sender=None, type_id=2, body=body)
        except Exception:
            # Do not fail project membership update because of chat side-effects.
            pass

        return Response(ProjectMemberSerializer(obj).data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)

    # Summary: Функция `update_member` реализует сценарий: update member.
    @action(detail=True, methods=['patch'], url_path=r'members/(?P<user_id>\d+)')
    def update_member(self, request, pk=None, user_id=None):
        project = self.get_object()
        if not (
            IsProjectManager().has_object_permission(request, self, project)
            or has_workspace_permission(request.user, project.workspace_id, 'project.members.manage')
        ):
            return Response({'detail':'Forbidden'}, status=status.HTTP_403_FORBIDDEN)

        member = ProjectMember.objects.get(project=project, user_id=user_id)
        role_id = request.data.get('role_id')
        is_active = request.data.get('is_active')
        if role_id is not None:
            member.role = ProjectRole.objects.get(id=int(role_id))
        if is_active is not None:
            member.is_active = bool(is_active)
        member.save()
        return Response(ProjectMemberSerializer(member).data)


# Summary: Класс `ProjectRoleViewSet` описывает сущность и связанную с ней логику.
class ProjectRoleViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    queryset = ProjectRole.objects.all()
    serializer_class = ProjectRoleSerializer
    permission_classes = [IsAuthenticated]
