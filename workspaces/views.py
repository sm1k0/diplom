from datetime import timedelta

from django.utils import timezone
from django.contrib.auth import get_user_model
from django.db import transaction

from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.views import APIView
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Workspace, WorkspaceInvite, WorkspaceMember, WorkspaceRole, WorkspaceRolePermission
from .permissions import IsWorkspaceMember
from .role_permissions import (
    default_permissions_for_role,
    has_workspace_permission,
    permission_catalog,
    permission_codes,
    workspace_permission_matrix,
)
from .serializers import WorkspaceInviteSerializer, WorkspaceMemberSerializer, WorkspaceRoleSerializer, WorkspaceSerializer

User = get_user_model()


# Summary: Класс `WorkspaceViewSet` описывает сущность и связанную с ней логику.
class WorkspaceViewSet(viewsets.ModelViewSet):
    serializer_class = WorkspaceSerializer
    permission_classes = [IsAuthenticated]

    # Summary: Функция `get_queryset` реализует сценарий: get queryset.
    def get_queryset(self):
        # Only workspaces where current user is a member
        return Workspace.objects.filter(members__user=self.request.user, members__is_active=True).distinct()

    # Summary: Функция `perform_create` реализует сценарий: perform create.
    def perform_create(self, serializer):
        ws = serializer.save(created_by=self.request.user)
        owner_role = WorkspaceRole.objects.get(id=1)
        WorkspaceMember.objects.create(workspace=ws, user=self.request.user, role=owner_role)

    # Summary: Функция `perform_update` реализует сценарий: perform update.
    def perform_update(self, serializer):
        ws = serializer.instance
        if not has_workspace_permission(self.request.user, int(ws.id), 'workspace.settings.manage'):
            raise PermissionDenied('Недостаточно прав для изменения workspace')
        serializer.save()

    # Summary: Функция `perform_destroy` реализует сценарий: perform destroy.
    def perform_destroy(self, instance):
        if not has_workspace_permission(self.request.user, int(instance.id), 'workspace.settings.manage'):
            raise PermissionDenied('Недостаточно прав для удаления workspace')
        instance.delete()

    # Summary: Функция `get_permissions` реализует сценарий: get permissions.
    def get_permissions(self):
        if self.action in (
            'retrieve', 'update', 'partial_update', 'destroy',
            'members', 'roles', 'permissions_matrix',
            'permissions_templates', 'permissions_apply_template',
            'permissions_copy_from', 'permissions_simulate',
        ):
            return [IsAuthenticated(), IsWorkspaceMember()]
        return super().get_permissions()

    # Summary: Функция `members` реализует сценарий: members.
    @action(detail=True, methods=['get','post'], url_path='members')
    def members(self, request, pk=None):
        ws = self.get_object()
        if request.method == 'GET':
            members = WorkspaceMember.objects.filter(workspace=ws).select_related('role')
            data = WorkspaceMemberSerializer(members, many=True).data
            return Response(data)

        # POST: add member (admin/owner)
        if not has_workspace_permission(request.user, ws.id, 'workspace.members.manage'):
            return Response({'detail':'Forbidden'}, status=status.HTTP_403_FORBIDDEN)

        ser = WorkspaceMemberSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        user_id = ser.validated_data['user_id']
        role_id = ser.validated_data['role_id']
        role = WorkspaceRole.objects.get(id=role_id)
        obj, created = WorkspaceMember.objects.update_or_create(
            workspace=ws,
            user_id=user_id,
            defaults={'role': role, 'is_active': True},
        )
        return Response(WorkspaceMemberSerializer(obj).data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)

    # Summary: Функция `update_member` реализует сценарий: update member.
    @action(detail=True, methods=['patch'], url_path=r'members/(?P<user_id>\d+)')
    def update_member(self, request, pk=None, user_id=None):
        ws = self.get_object()
        if not has_workspace_permission(request.user, ws.id, 'workspace.members.manage'):
            return Response({'detail':'Forbidden'}, status=status.HTTP_403_FORBIDDEN)

        member = WorkspaceMember.objects.get(workspace=ws, user_id=user_id)
        role_id = request.data.get('role_id')
        is_active = request.data.get('is_active')
        if role_id is not None:
            member.role = WorkspaceRole.objects.get(id=int(role_id))
        if is_active is not None:
            member.is_active = bool(is_active)
        member.save()
        return Response(WorkspaceMemberSerializer(member).data)

    # Summary: Функция `invites` реализует сценарий: invites.
    @action(detail=True, methods=['get', 'post'], url_path='invites')
    def invites(self, request, pk=None):
        """List/create invites for workspace (admin/owner)."""
        ws = self.get_object()
        if not has_workspace_permission(request.user, ws.id, 'workspace.invites.manage'):
            return Response({'detail': 'Forbidden'}, status=status.HTTP_403_FORBIDDEN)

        if request.method == 'GET':
            qs = WorkspaceInvite.objects.filter(workspace=ws).order_by('-created_at')
            return Response(WorkspaceInviteSerializer(qs, many=True).data)

        # POST create invite
        ser = WorkspaceInviteSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        role_id = ser.validated_data['role_id']
        role = WorkspaceRole.objects.get(id=role_id)
        email = ser.validated_data.get('email') or None
        expires_days = int(request.data.get('expires_days', 7))
        expires_at = timezone.now() + timedelta(days=max(1, min(expires_days, 90)))

        invite = WorkspaceInvite.objects.create(
            workspace=ws,
            role=role,
            email=email,
            created_by=request.user,
            expires_at=expires_at,
        )
        return Response(WorkspaceInviteSerializer(invite).data, status=status.HTTP_201_CREATED)

    # Summary: Функция `permissions_matrix` реализует сценарий: permissions matrix.
    @action(detail=True, methods=['get', 'patch'], url_path='permissions')
    def permissions_matrix(self, request, pk=None):
        ws = self.get_object()
        if not has_workspace_permission(request.user, ws.id, 'workspace.roles.permissions.manage'):
            return Response({'detail': 'Forbidden'}, status=status.HTTP_403_FORBIDDEN)

        if request.method == 'GET':
            return Response(workspace_permission_matrix(ws.id))

        body = request.data if isinstance(request.data, dict) else {}
        items = body.get('items')
        if not isinstance(items, list):
            items = [body]

        valid_codes = permission_codes()
        normalized = []
        for x in items:
            if not isinstance(x, dict):
                return Response({'detail': 'Invalid payload item'}, status=status.HTTP_400_BAD_REQUEST)
            try:
                role_id = int(x.get('role_id'))
            except Exception:
                return Response({'detail': 'role_id required'}, status=status.HTTP_400_BAD_REQUEST)
            code = str(x.get('code') or '').strip()
            if code not in valid_codes:
                return Response({'detail': f'Unknown permission code: {code}'}, status=status.HTTP_400_BAD_REQUEST)
            if 'is_enabled' not in x:
                return Response({'detail': 'is_enabled required'}, status=status.HTTP_400_BAD_REQUEST)
            role = WorkspaceRole.objects.filter(id=role_id).first()
            if not role:
                return Response({'detail': f'Invalid role_id: {role_id}'}, status=status.HTTP_400_BAD_REQUEST)
            is_enabled = bool(x.get('is_enabled'))
            normalized.append((role, role_id, code, is_enabled))

        with transaction.atomic():
            for role, role_id, code, is_enabled in normalized:
                default_enabled = code in default_permissions_for_role(role.code)
                if is_enabled == default_enabled:
                    WorkspaceRolePermission.objects.filter(workspace=ws, role_id=role_id, code=code).delete()
                    continue
                WorkspaceRolePermission.objects.update_or_create(
                    workspace=ws,
                    role_id=role_id,
                    code=code,
                    defaults={'is_enabled': is_enabled, 'updated_by': request.user},
                )

        return Response(workspace_permission_matrix(ws.id))

    # Summary: Функция `permissions_templates` возвращает шаблоны матрицы прав.
    @action(detail=True, methods=['get'], url_path='permissions/templates')
    def permissions_templates(self, request, pk=None):
        ws = self.get_object()
        if not (
            has_workspace_permission(request.user, ws.id, 'workspace.roles.permissions.manage')
            or has_workspace_permission(request.user, ws.id, 'workspace.role_templates.manage')
        ):
            return Response({'detail': 'Forbidden'}, status=status.HTTP_403_FORBIDDEN)

        all_codes = sorted(permission_codes())
        base_member = set(default_permissions_for_role('member'))
        base_viewer = set(default_permissions_for_role('viewer'))
        templates = [
            {
                'id': 'balanced',
                'title': 'Balanced',
                'description': 'Сбалансированный шаблон по умолчанию',
                'roles': {
                    'owner': all_codes,
                    'admin': all_codes,
                    'member': sorted(base_member),
                    'viewer': sorted(base_viewer),
                },
            },
            {
                'id': 'strict',
                'title': 'Strict',
                'description': 'Строгий доступ: минимум прав для member/viewer',
                'roles': {
                    'owner': all_codes,
                    'admin': all_codes,
                    'member': sorted({
                        'project.view', 'task.view', 'task.create', 'task.update', 'task.comment.create',
                        'task.attachment.upload', 'task.attachment.preview.view',
                        'reports.view', 'ai.analytics.view', 'chat.view', 'chat.message.send',
                    }),
                    'viewer': sorted({'project.view', 'task.view', 'reports.view', 'ai.analytics.view', 'chat.view'}),
                },
            },
            {
                'id': 'collaborative',
                'title': 'Collaborative',
                'description': 'Коллаборативный режим: у member расширенные рабочие действия',
                'roles': {
                    'owner': all_codes,
                    'admin': all_codes,
                    'member': sorted(base_member | {
                        'sprint.view', 'task.dependency.view', 'task.attachment.version.manage',
                        'task.block.manage', 'automation.rules.manage',
                    }),
                    'viewer': sorted(base_viewer | {'sprint.view', 'task.dependency.view'}),
                },
            },
        ]
        return Response({'templates': templates})

    # Summary: Служебная функция `_apply_role_permissions_template` применяет шаблон прав к workspace.
    def _apply_role_permissions_template(self, ws, role_to_codes: dict, actor):
        valid_codes = permission_codes()
        roles = list(WorkspaceRole.objects.order_by('id').values('id', 'code'))
        role_by_code = {str(r['code']): int(r['id']) for r in roles}
        role_ids = [int(r['id']) for r in roles]

        with transaction.atomic():
            WorkspaceRolePermission.objects.filter(workspace=ws, role_id__in=role_ids).delete()
            for role_code, codes in (role_to_codes or {}).items():
                rid = role_by_code.get(str(role_code))
                if not rid:
                    continue
                desired = {str(c) for c in (codes or []) if str(c) in valid_codes}
                defaults = default_permissions_for_role(role_code)
                for code in valid_codes:
                    is_enabled = code in desired
                    if is_enabled == (code in defaults):
                        continue
                    WorkspaceRolePermission.objects.create(
                        workspace=ws,
                        role_id=rid,
                        code=code,
                        is_enabled=is_enabled,
                        updated_by=actor,
                    )

    # Summary: Функция `permissions_apply_template` применяет шаблон матрицы прав.
    @action(detail=True, methods=['post'], url_path='permissions/apply-template')
    def permissions_apply_template(self, request, pk=None):
        ws = self.get_object()
        if not (
            has_workspace_permission(request.user, ws.id, 'workspace.roles.permissions.manage')
            or has_workspace_permission(request.user, ws.id, 'workspace.role_templates.manage')
        ):
            return Response({'detail': 'Forbidden'}, status=status.HTTP_403_FORBIDDEN)

        template_id = str(request.data.get('template_id') or '').strip().lower()
        templates_resp = self.permissions_templates(request, pk=pk).data
        templates = {str(t['id']).lower(): t for t in (templates_resp.get('templates') or [])}
        tmpl = templates.get(template_id)
        if not tmpl:
            return Response({'detail': 'Unknown template_id'}, status=status.HTTP_400_BAD_REQUEST)
        self._apply_role_permissions_template(ws, tmpl.get('roles') or {}, request.user)
        return Response(workspace_permission_matrix(ws.id))

    # Summary: Функция `permissions_copy_from` копирует матрицу прав из другого workspace.
    @action(detail=True, methods=['post'], url_path='permissions/copy-from')
    def permissions_copy_from(self, request, pk=None):
        ws = self.get_object()
        if not (
            has_workspace_permission(request.user, ws.id, 'workspace.roles.permissions.manage')
            or has_workspace_permission(request.user, ws.id, 'workspace.role_templates.manage')
        ):
            return Response({'detail': 'Forbidden'}, status=status.HTTP_403_FORBIDDEN)
        source_workspace_id = request.data.get('source_workspace_id')
        try:
            source_workspace_id = int(source_workspace_id)
        except Exception:
            return Response({'detail': 'source_workspace_id required'}, status=status.HTTP_400_BAD_REQUEST)

        src = Workspace.objects.filter(id=source_workspace_id).first()
        if not src:
            return Response({'detail': 'source workspace not found'}, status=status.HTTP_404_NOT_FOUND)
        if not has_workspace_permission(request.user, src.id, 'workspace.roles.permissions.manage'):
            return Response({'detail': 'No access to source workspace permissions'}, status=status.HTTP_403_FORBIDDEN)

        roles = list(WorkspaceRole.objects.order_by('id').values('id', 'code'))
        role_code_by_id = {int(r['id']): str(r['code']) for r in roles}

        # reconstruct desired matrix for source workspace
        src_matrix = workspace_permission_matrix(src.id)
        role_to_codes = {str(r['code']): set() for r in (src_matrix.get('roles') or [])}
        for p in (src_matrix.get('permissions') or []):
            code = str(p.get('code'))
            for cell in (p.get('roles') or []):
                rid = int(cell.get('role_id') or 0)
                rcode = role_code_by_id.get(rid)
                if not rcode:
                    continue
                if bool(cell.get('is_enabled')):
                    role_to_codes.setdefault(rcode, set()).add(code)

        role_to_codes = {k: sorted(v) for k, v in role_to_codes.items()}
        self._apply_role_permissions_template(ws, role_to_codes, request.user)
        return Response(workspace_permission_matrix(ws.id))

    # Summary: Функция `permissions_simulate` симулирует доступ и UI-флаги для выбранной роли.
    @action(detail=True, methods=['post'], url_path='permissions/simulate')
    def permissions_simulate(self, request, pk=None):
        ws = self.get_object()
        if not (
            has_workspace_permission(request.user, ws.id, 'workspace.roles.permissions.manage')
            or has_workspace_permission(request.user, ws.id, 'workspace.role_templates.manage')
        ):
            return Response({'detail': 'Forbidden'}, status=status.HTTP_403_FORBIDDEN)

        role_code = str(request.data.get('role_code') or '').strip().lower()
        role_id = request.data.get('role_id')
        if not role_code and role_id:
            try:
                role = WorkspaceRole.objects.filter(id=int(role_id)).values('code').first()
                role_code = str(role['code']).lower() if role else ''
            except Exception:
                role_code = ''
        if not role_code:
            return Response({'detail': 'role_code or role_id required'}, status=status.HTTP_400_BAD_REQUEST)

        valid_codes = sorted(permission_codes())
        enabled = set(default_permissions_for_role(role_code))
        overrides = (
            WorkspaceRolePermission.objects
            .filter(workspace=ws, role__code=role_code)
            .values('code', 'is_enabled')
        )
        for ov in overrides:
            code = str(ov['code'])
            if code not in valid_codes:
                continue
            if bool(ov['is_enabled']):
                enabled.add(code)
            else:
                enabled.discard(code)

        ui_flags = {
            'admin_panel': bool({'workspace.members.manage', 'workspace.invites.manage', 'workspace.roles.permissions.manage'} & enabled),
            'project_view': 'project.view' in enabled,
            'task_view': 'task.view' in enabled,
            'task_create': 'task.create' in enabled,
            'task_move': 'task.move' in enabled,
            'kanban_manage': 'kanban.columns.manage' in enabled,
            'chat_view': 'chat.view' in enabled,
            'chat_send': 'chat.message.send' in enabled,
            'reports_view': 'reports.view' in enabled,
            'reports_export': 'reports.export' in enabled,
            'ai_analytics_view': 'ai.analytics.view' in enabled,
        }
        allowed_actions = [x for x in valid_codes if x in enabled]
        denied_actions = [x for x in valid_codes if x not in enabled]
        return Response({
            'workspace_id': ws.id,
            'role_code': role_code,
            'allowed_actions': allowed_actions,
            'denied_actions': denied_actions,
            'ui_flags': ui_flags,
            'catalog': permission_catalog(),
        })


# Summary: Класс `WorkspaceInviteAcceptAPIView` описывает сущность и связанную с ней логику.
class WorkspaceInviteAcceptAPIView(APIView):
    permission_classes = [IsAuthenticated]

    # Summary: Функция `post` реализует сценарий: post.
    def post(self, request, token):
        try:
            invite = WorkspaceInvite.objects.select_related('workspace', 'role').get(token=token)
        except WorkspaceInvite.DoesNotExist:
            return Response({'detail': 'Invite not found'}, status=status.HTTP_404_NOT_FOUND)

        if not invite.is_active():
            return Response({'detail': 'Invite is not active'}, status=status.HTTP_400_BAD_REQUEST)

        # If invite email is set, enforce it
        if invite.email and invite.email.lower() != (request.user.email or '').lower():
            return Response({'detail': 'Invite is not for this user'}, status=status.HTTP_403_FORBIDDEN)

        # Join workspace
        member, _ = WorkspaceMember.objects.update_or_create(
            workspace=invite.workspace,
            user=request.user,
            defaults={'role': invite.role, 'is_active': True},
        )
        invite.accepted_by = request.user
        invite.accepted_at = timezone.now()
        invite.save(update_fields=['accepted_by', 'accepted_at'])

        return Response({'workspace_id': invite.workspace_id, 'role_id': member.role_id})


# Summary: Класс `WorkspaceRoleViewSet` описывает сущность и связанную с ней логику.
class WorkspaceRoleViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    queryset = WorkspaceRole.objects.all()
    serializer_class = WorkspaceRoleSerializer
    permission_classes = [IsAuthenticated]
