from rest_framework import mixins, status, viewsets
from django.conf import settings
from django.core.files.storage import default_storage
from django.db import transaction, IntegrityError
from django.db.models import Max, F
from django.utils import timezone
from urllib.parse import urlparse
import os
import uuid
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from projects.models import Project, ProjectMember
from workspaces.role_permissions import has_workspace_permission

from .models import (
    ChecklistItem,
    Epic,
    Sprint,
    Tag,
    Task,
    TaskAttachment,
    TaskAttachmentVersion,
    TaskAutomationRule,
    TaskBlockEvent,
    TaskComment,
    TaskDependency,
    TaskSLAEvent,
    TaskSLAPolicy,
    TaskStatus,
    TaskStatusHistory,
    TaskTemplate,
)
from .permissions import IsTaskProjectMember
from .serializers import (
    ChecklistItemSerializer,
    EpicSerializer,
    SprintSerializer,
    TagSerializer,
    TaskAttachmentSerializer,
    TaskAttachmentVersionSerializer,
    TaskAutomationRuleSerializer,
    TaskBlockEventSerializer,
    TaskCommentSerializer,
    TaskDependencySerializer,
    TaskSLAEventSerializer,
    TaskSLAPolicySerializer,
    TaskSerializer,
    TaskStatusSerializer,
    TaskStatusHistorySerializer,
    TaskTemplateSerializer,
)
from .services import (
    apply_automation_rules,
    build_dependency_graph,
    compute_project_velocity,
    compute_sprint_metrics,
    create_status_history,
    run_overdue_automation_for_workspace,
    run_sla_checks_for_workspace,
    run_sla_for_task,
)

from config.pagination import OptionalPaginationMixin


# Summary: Служебная функция `_is_project_member` выполняет внутренний шаг обработки данных.
def _is_project_member(user, project_id: int) -> bool:
    return ProjectMember.objects.filter(project_id=project_id, user=user, is_active=True).exists()


# Summary: Служебная функция `_workspace_id_for_project` выполняет внутренний шаг обработки данных.
def _workspace_id_for_project(project_id: int):
    return (
        Project.objects
        .filter(id=project_id)
        .values_list('workspace_id', flat=True)
        .first()
    )


# Summary: Служебная функция `_has_workspace_permission_for_project` выполняет внутренний шаг обработки данных.
def _has_workspace_permission_for_project(user, project_id: int, code: str) -> bool:
    ws_id = _workspace_id_for_project(project_id)
    if not ws_id:
        return False
    return has_workspace_permission(user, int(ws_id), code)


# Summary: Служебная функция `_allowed_project_ids_for_code` выполняет внутренний шаг обработки данных.
def _allowed_project_ids_for_code(user, code: str):
    memberships = (
        ProjectMember.objects
        .filter(user=user, is_active=True)
        .values_list('project_id', 'project__workspace_id')
        .distinct()
    )
    out = []
    for project_id, ws_id in memberships:
        if ws_id and has_workspace_permission(user, int(ws_id), code):
            out.append(int(project_id))
    return out


# Summary: Служебная функция `_can_manage_project_with_workspace_fallback` выполняет внутренний шаг обработки данных.
def _can_manage_project_with_workspace_fallback(user, project_id: int) -> bool:
    if _is_project_member(user, project_id):
        return True
    return _has_workspace_permission_for_project(user, project_id, 'kanban.columns.manage')


# Summary: Служебная функция `_is_project_manager_or_ws_admin` выполняет внутренний шаг обработки данных.
def _is_project_manager_or_ws_admin(user, project_id: int, code: str = 'kanban.columns.manage') -> bool:
    """Allow template management for project managers or workspace admin/owner."""
    pm = ProjectMember.objects.filter(project_id=project_id, user=user, is_active=True).select_related('role', 'project__workspace').first()
    # Project manager
    if pm and pm.role and pm.role.code == 'manager':
        return True
    # Workspace permission matrix (new RBAC)
    ws_id = None
    if pm and pm.project_id:
        ws_id = pm.project.workspace_id
    if not ws_id:
        ws_id = _workspace_id_for_project(project_id)
    if ws_id and has_workspace_permission(user, int(ws_id), code):
        return True
    # Workspace admin/owner
    try:
        from workspaces.models import WorkspaceMember
        if not ws_id:
            return False
        wm = WorkspaceMember.objects.filter(workspace_id=ws_id, user=user, is_active=True).select_related('role').first()
        return bool(wm and wm.role.code in ('owner', 'admin'))
    except Exception:
        return False


# Summary: Служебная функция `_workspace_id_for_task` определяет workspace задачи.
def _workspace_id_for_task(task: Task):
    try:
        return int(task.project.workspace_id)
    except Exception:
        return None


# Summary: Служебная функция `_attachment_preview_kind` определяет тип предпросмотра файла.
def _attachment_preview_kind(file_type: str, file_name: str) -> str:
    ft = str(file_type or '').lower()
    name = str(file_name or '').lower()
    if ft.startswith('image/') or name.endswith(('.png', '.jpg', '.jpeg', '.gif', '.webp', '.bmp')):
        return 'image'
    if ft in ('application/pdf',) or name.endswith('.pdf'):
        return 'pdf'
    if 'sheet' in ft or name.endswith(('.xlsx', '.xls', '.csv')):
        return 'table'
    if ft.startswith('text/') or name.endswith(('.txt', '.md', '.json', '.log')):
        return 'text'
    return 'binary'


# Summary: Служебная функция `_scan_uploaded_file` выполняет базовую антивирусную проверку файла.
def _scan_uploaded_file(file_obj):
    # Lightweight fallback scan (EICAR + suspicious extensions).
    name = str(getattr(file_obj, 'name', '') or '').lower()
    if name.endswith(('.exe', '.bat', '.cmd', '.js', '.vbs', '.scr', '.ps1', '.msi')):
        return False, 'blocked executable extension'

    try:
        pos = file_obj.tell()
    except Exception:
        pos = None

    try:
        head = file_obj.read(1024 * 1024)
        if isinstance(head, bytes):
            marker = b'EICAR-STANDARD-ANTIVIRUS-TEST-FILE'
            if marker in head:
                return False, 'eicar signature'
    finally:
        try:
            if pos is not None:
                file_obj.seek(pos)
            else:
                file_obj.seek(0)
        except Exception:
            pass
    return True, ''


# Summary: Служебная функция `_store_task_file` сохраняет загруженный файл и возвращает метаданные.
def _store_task_file(request, task_id: int, file_obj):
    clean, reason = _scan_uploaded_file(file_obj)
    if not clean:
        raise ValidationError(f'Файл отклонен проверкой безопасности: {reason}')

    size = int(getattr(file_obj, 'size', 0) or 0)
    if size <= 0:
        raise ValidationError('empty file')
    if size > 1024 * 1024 * 1024:
        raise ValidationError('max file size is 1GB')

    src_name = str(getattr(file_obj, 'name', '') or '')
    ext = os.path.splitext(src_name)[1].lower()
    safe_name = f'tasks/{int(task_id)}/{uuid.uuid4().hex[:16]}{ext}'
    stored_name = default_storage.save(safe_name, file_obj)

    media_url = str(getattr(settings, 'MEDIA_URL', '/media/') or '/media/')
    if not media_url.endswith('/'):
        media_url = f'{media_url}/'
    file_url = request.build_absolute_uri(f'{media_url}{stored_name}')
    file_type = str(getattr(file_obj, 'content_type', '') or '')
    return {
        'file_url': file_url,
        'file_name': src_name or os.path.basename(stored_name),
        'file_type': file_type,
        'file_size': size,
    }


# Summary: Служебная функция `_storage_name_from_url` достает storage-путь из публичного URL.
def _storage_name_from_url(file_url: str):
    raw = str(file_url or '').strip()
    if not raw:
        return ''
    media_url = str(getattr(settings, 'MEDIA_URL', '/media/') or '/media/')
    parsed = urlparse(raw)
    path = parsed.path or raw
    if media_url in path:
        return path.split(media_url, 1)[-1].lstrip('/')
    return ''


# Summary: Класс `TaskTemplateViewSet` описывает сущность и связанную с ней логику.
class TaskTemplateViewSet(viewsets.ModelViewSet):
    serializer_class = TaskTemplateSerializer
    permission_classes = [IsAuthenticated]

    # Summary: Функция `get_queryset` реализует сценарий: get queryset.
    def get_queryset(self):
        qs = TaskTemplate.objects.all()
        project_id = self.request.query_params.get('project_id')
        if project_id:
            qs = qs.filter(project_id=project_id)
        allowed_projects = _allowed_project_ids_for_code(self.request.user, 'task.view')
        if not allowed_projects:
            return TaskTemplate.objects.none()
        return qs.filter(project_id__in=allowed_projects).distinct()

    # Summary: Функция `perform_create` реализует сценарий: perform create.
    def perform_create(self, serializer):
        project_id = serializer.validated_data.get('project_id') or self.request.data.get('project_id')
        try:
            project_id = int(project_id)
        except Exception:
            raise ValidationError('project_id is required')
        if not _is_project_manager_or_ws_admin(self.request.user, project_id, code='task.template.manage'):
            raise PermissionDenied('Forbidden')
        serializer.save(created_by=self.request.user, project_id=project_id)

    # Summary: Функция `perform_update` реализует сценарий: perform update.
    def perform_update(self, serializer):
        obj = serializer.instance
        if not _is_project_manager_or_ws_admin(self.request.user, obj.project_id, code='task.template.manage'):
            raise PermissionDenied('Forbidden')
        serializer.save()

    # Summary: Функция `perform_destroy` реализует сценарий: perform destroy.
    def perform_destroy(self, instance):
        if not _is_project_manager_or_ws_admin(self.request.user, instance.project_id, code='task.template.manage'):
            raise PermissionDenied('Forbidden')
        instance.delete()


# Summary: Класс `TaskStatusViewSet` описывает сущность и связанную с ней логику.
class TaskStatusViewSet(viewsets.ModelViewSet):
    serializer_class = TaskStatusSerializer
    permission_classes = [IsAuthenticated]

    # Summary: Функция `get_queryset` реализует сценарий: get queryset.
    def get_queryset(self):
        qs = TaskStatus.objects.all()
        project_id = self.request.query_params.get('project_id')
        if project_id:
            qs = qs.filter(project_id=project_id)
        include_inactive = self.request.query_params.get('include_inactive')
        if str(include_inactive).lower() not in ('1', 'true', 'yes', 'y'):
            qs = qs.filter(is_active=True)
        allowed_projects = _allowed_project_ids_for_code(self.request.user, 'task.view')
        if not allowed_projects:
            return TaskStatus.objects.none()
        return qs.filter(project_id__in=allowed_projects).distinct()

    # Summary: Служебная функция `_require_manage_rights` выполняет внутренний шаг обработки данных.
    def _require_manage_rights(self, project_id: int):
        if not _is_project_manager_or_ws_admin(self.request.user, project_id, code='kanban.columns.manage'):
            raise PermissionDenied('Недостаточно прав')

    # Summary: Функция `perform_create` реализует сценарий: perform create.
    def perform_create(self, serializer):
        project_id = serializer.validated_data.get('project_id') or self.request.data.get('project_id')
        try:
            project_id = int(project_id)
        except Exception:
            raise ValidationError('project_id is required')
        if not _can_manage_project_with_workspace_fallback(self.request.user, project_id):
            raise PermissionDenied('Forbidden')
        self._require_manage_rights(project_id)

        # Always append to the end. Reorder can be done via /reorder.
        max_pos = TaskStatus.objects.filter(project_id=project_id).aggregate(Max('position')).get('position__max') or 0
        serializer.save(project_id=project_id, position=max_pos + 1)

    # Summary: Функция `perform_update` реализует сценарий: perform update.
    def perform_update(self, serializer):
        obj = serializer.instance
        if not _can_manage_project_with_workspace_fallback(self.request.user, obj.project_id):
            raise PermissionDenied('Forbidden')
        self._require_manage_rights(obj.project_id)
        serializer.save()

    # Summary: Функция `perform_destroy` реализует сценарий: perform destroy.
    def perform_destroy(self, instance):
        if not _can_manage_project_with_workspace_fallback(self.request.user, instance.project_id):
            raise PermissionDenied('Forbidden')
        self._require_manage_rights(instance.project_id)
        try:
            instance.delete()
        except IntegrityError:
            raise ValidationError('Нельзя удалить колонку: в ней есть задачи')

    # Summary: Функция `reorder` реализует сценарий: reorder.
    @action(detail=False, methods=['post'], url_path='reorder')
    def reorder(self, request):
        """Reorder columns inside a project.

        Payload: {"project_id": 1, "ids": [3,5,2]} (ids can be partial; missing ones will be appended)
        """
        project_id = request.data.get('project_id')
        ids = request.data.get('ids') or request.data.get('order')
        try:
            project_id = int(project_id)
        except Exception:
            return Response({'detail': 'project_id required'}, status=status.HTTP_400_BAD_REQUEST)
        if not _can_manage_project_with_workspace_fallback(request.user, project_id):
            return Response({'detail': 'Forbidden'}, status=status.HTTP_403_FORBIDDEN)
        if not _is_project_manager_or_ws_admin(request.user, project_id):
            return Response({'detail': 'Недостаточно прав'}, status=status.HTTP_403_FORBIDDEN)
        if not isinstance(ids, list) or not ids:
            return Response({'detail': 'ids required'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            ids = [int(x) for x in ids]
        except Exception:
            return Response({'detail': 'ids must be integers'}, status=status.HTTP_400_BAD_REQUEST)

        current = list(TaskStatus.objects.filter(project_id=project_id).order_by('position','id').values_list('id', flat=True))
        # keep order as provided + append the rest
        seen = set()
        ordered = []
        for sid in ids:
            if sid in seen:
                continue
            if sid in current:
                ordered.append(sid)
                seen.add(sid)
        for sid in current:
            if sid not in seen:
                ordered.append(sid)
                seen.add(sid)

        # Two-phase update to avoid UNIQUE constraint collisions
        with transaction.atomic():
            TaskStatus.objects.filter(project_id=project_id, id__in=ordered).update(position=-F('id'))
            for pos, sid in enumerate(ordered, start=1):
                TaskStatus.objects.filter(project_id=project_id, id=sid).update(position=pos)

        data = TaskStatusSerializer(TaskStatus.objects.filter(project_id=project_id).order_by('position','id'), many=True).data
        return Response(data)


# Summary: Класс `EpicViewSet` описывает API эпиков.
class EpicViewSet(viewsets.ModelViewSet):
    serializer_class = EpicSerializer
    permission_classes = [IsAuthenticated]

    # Summary: Функция `get_queryset` возвращает эпики доступных проектов.
    def get_queryset(self):
        qs = Epic.objects.all().order_by('-created_at', '-id')
        project_id = self.request.query_params.get('project_id')
        if project_id:
            qs = qs.filter(project_id=project_id)
        allowed_projects = _allowed_project_ids_for_code(self.request.user, 'task.view')
        if not allowed_projects:
            return Epic.objects.none()
        return qs.filter(project_id__in=allowed_projects).distinct()

    # Summary: Функция `perform_create` создает эпик при наличии прав.
    def perform_create(self, serializer):
        project_id = serializer.validated_data.get('project_id') or self.request.data.get('project_id')
        try:
            project_id = int(project_id)
        except Exception:
            raise ValidationError('project_id is required')
        if not _has_workspace_permission_for_project(self.request.user, project_id, 'epic.manage'):
            raise PermissionDenied('Недостаточно прав для управления эпиками')
        serializer.save(project_id=project_id, created_by=self.request.user)

    # Summary: Функция `perform_update` обновляет эпик при наличии прав.
    def perform_update(self, serializer):
        obj = serializer.instance
        if not _has_workspace_permission_for_project(self.request.user, obj.project_id, 'epic.manage'):
            raise PermissionDenied('Недостаточно прав для управления эпиками')
        serializer.save()

    # Summary: Функция `perform_destroy` удаляет эпик при наличии прав.
    def perform_destroy(self, instance):
        if not _has_workspace_permission_for_project(self.request.user, instance.project_id, 'epic.manage'):
            raise PermissionDenied('Недостаточно прав для управления эпиками')
        instance.delete()


# Summary: Класс `SprintViewSet` описывает API спринтов.
class SprintViewSet(viewsets.ModelViewSet):
    serializer_class = SprintSerializer
    permission_classes = [IsAuthenticated]

    # Summary: Функция `get_queryset` возвращает спринты доступных проектов.
    def get_queryset(self):
        qs = Sprint.objects.all().order_by('-start_date', '-id')
        project_id = self.request.query_params.get('project_id')
        if project_id:
            qs = qs.filter(project_id=project_id)
        allowed_projects = _allowed_project_ids_for_code(self.request.user, 'task.view')
        if not allowed_projects:
            return Sprint.objects.none()
        return qs.filter(project_id__in=allowed_projects).distinct()

    # Summary: Функция `perform_create` создает спринт при наличии прав.
    def perform_create(self, serializer):
        project_id = serializer.validated_data.get('project_id') or self.request.data.get('project_id')
        try:
            project_id = int(project_id)
        except Exception:
            raise ValidationError('project_id is required')
        if not _has_workspace_permission_for_project(self.request.user, project_id, 'sprint.manage'):
            raise PermissionDenied('Недостаточно прав для управления спринтами')
        serializer.save(project_id=project_id, created_by=self.request.user)

    # Summary: Функция `perform_update` обновляет спринт при наличии прав.
    def perform_update(self, serializer):
        obj = serializer.instance
        if not _has_workspace_permission_for_project(self.request.user, obj.project_id, 'sprint.manage'):
            raise PermissionDenied('Недостаточно прав для управления спринтами')
        serializer.save()

    # Summary: Функция `perform_destroy` удаляет спринт при наличии прав.
    def perform_destroy(self, instance):
        if not _has_workspace_permission_for_project(self.request.user, instance.project_id, 'sprint.manage'):
            raise PermissionDenied('Недостаточно прав для управления спринтами')
        instance.delete()

    # Summary: Функция `metrics` возвращает метрики velocity/burndown по спринту.
    @action(detail=True, methods=['get'], url_path='metrics')
    def metrics(self, request, pk=None):
        sprint = self.get_object()
        if not _has_workspace_permission_for_project(request.user, sprint.project_id, 'sprint.view'):
            return Response({'detail': 'Недостаточно прав для просмотра метрик спринта'}, status=status.HTTP_403_FORBIDDEN)
        return Response(compute_sprint_metrics(sprint))

    # Summary: Функция `velocity` возвращает project velocity по последним спринтам.
    @action(detail=False, methods=['get'], url_path='velocity')
    def velocity(self, request):
        project_id = request.query_params.get('project_id')
        if not project_id:
            return Response({'detail': 'project_id required'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            project_id = int(project_id)
        except Exception:
            return Response({'detail': 'project_id must be integer'}, status=status.HTTP_400_BAD_REQUEST)
        if not _has_workspace_permission_for_project(request.user, project_id, 'sprint.view'):
            return Response({'detail': 'Недостаточно прав для просмотра velocity'}, status=status.HTTP_403_FORBIDDEN)
        return Response(compute_project_velocity(project_id=project_id, last_n=_safe_int(request.query_params.get('last_n'), 6)))


# Summary: Класс `TaskDependencyViewSet` описывает API зависимостей задач.
class TaskDependencyViewSet(viewsets.ModelViewSet):
    serializer_class = TaskDependencySerializer
    permission_classes = [IsAuthenticated]

    # Summary: Функция `get_queryset` возвращает зависимости доступных проектов.
    def get_queryset(self):
        qs = TaskDependency.objects.all().order_by('-created_at', '-id')
        project_id = self.request.query_params.get('project_id')
        if project_id:
            qs = qs.filter(from_task__project_id=project_id, to_task__project_id=project_id)
        allowed_projects = _allowed_project_ids_for_code(self.request.user, 'task.view')
        if not allowed_projects:
            return TaskDependency.objects.none()
        return qs.filter(from_task__project_id__in=allowed_projects, to_task__project_id__in=allowed_projects).distinct()

    # Summary: Функция `perform_create` создает зависимость при наличии прав.
    def perform_create(self, serializer):
        from_task_id = serializer.validated_data.get('from_task_id')
        task = Task.objects.filter(id=from_task_id).only('project_id').first()
        if not task:
            raise ValidationError('from_task_id is invalid')
        if not _has_workspace_permission_for_project(self.request.user, task.project_id, 'task.dependency.manage'):
            raise PermissionDenied('Недостаточно прав для управления зависимостями задач')
        serializer.save(created_by=self.request.user)

    # Summary: Функция `perform_update` обновляет зависимость при наличии прав.
    def perform_update(self, serializer):
        obj = serializer.instance
        if not _has_workspace_permission_for_project(self.request.user, obj.from_task.project_id, 'task.dependency.manage'):
            raise PermissionDenied('Недостаточно прав для управления зависимостями задач')
        serializer.save()

    # Summary: Функция `perform_destroy` удаляет зависимость при наличии прав.
    def perform_destroy(self, instance):
        if not _has_workspace_permission_for_project(self.request.user, instance.from_task.project_id, 'task.dependency.manage'):
            raise PermissionDenied('Недостаточно прав для управления зависимостями задач')
        instance.delete()

    # Summary: Функция `graph` возвращает граф зависимостей и critical path.
    @action(detail=False, methods=['get'], url_path='graph')
    def graph(self, request):
        project_id = request.query_params.get('project_id')
        if not project_id:
            return Response({'detail': 'project_id required'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            project_id = int(project_id)
        except Exception:
            return Response({'detail': 'project_id must be integer'}, status=status.HTTP_400_BAD_REQUEST)
        if not _has_workspace_permission_for_project(request.user, project_id, 'task.dependency.view'):
            return Response({'detail': 'Недостаточно прав для просмотра графа зависимостей'}, status=status.HTTP_403_FORBIDDEN)
        return Response(build_dependency_graph(project_id))


# Summary: Класс `TagViewSet` описывает сущность и связанную с ней логику.
class TagViewSet(viewsets.ModelViewSet):
    serializer_class = TagSerializer
    permission_classes = [IsAuthenticated]

    # Summary: Функция `get_queryset` реализует сценарий: get queryset.
    def get_queryset(self):
        qs = Tag.objects.all()
        project_id = self.request.query_params.get('project_id')
        if project_id:
            qs = qs.filter(project_id=project_id)
        allowed_projects = _allowed_project_ids_for_code(self.request.user, 'task.view')
        if not allowed_projects:
            return Tag.objects.none()
        return qs.filter(project_id__in=allowed_projects).distinct()


# Summary: Класс `TaskViewSet` описывает сущность и связанную с ней логику.
class TaskViewSet(OptionalPaginationMixin, viewsets.ModelViewSet):
    serializer_class = TaskSerializer
    permission_classes = [IsAuthenticated]

    # Summary: Функция `get_queryset` реализует сценарий: get queryset.
    def get_queryset(self):
        from django.db.models import Q
        from django.utils import timezone
        from datetime import timedelta

        allowed_projects = _allowed_project_ids_for_code(self.request.user, 'task.view')
        if not allowed_projects:
            return Task.objects.none()

        qs = Task.objects.filter(is_deleted=False).order_by('-created_at', '-id')
        project_id = self.request.query_params.get('project_id')
        status_id = self.request.query_params.get('status_id')
        assignee_id = self.request.query_params.get('assignee_id')
        q = self.request.query_params.get('q')
        priority = self.request.query_params.get('priority')
        due = self.request.query_params.get('due')
        tag_id = self.request.query_params.get('tag_id')
        my = self.request.query_params.get('my')
        watching = self.request.query_params.get('watching')
        if project_id:
            qs = qs.filter(project_id=project_id)
        if status_id:
            qs = qs.filter(status_id=status_id)
        if assignee_id:
            qs = qs.filter(assignee_id=assignee_id)

        if q:
            qs = qs.filter(Q(title__icontains=q) | Q(description__icontains=q))

        if priority:
            try:
                qs = qs.filter(priority=int(priority))
            except Exception:
                pass

        if tag_id:
            try:
                qs = qs.filter(tags__id=int(tag_id))
            except Exception:
                pass

        if my == '1':
            qs = qs.filter(assignee_id=self.request.user.id)

        if watching == '1':
            qs = qs.filter(watchers__id=self.request.user.id)

        if due:
            now = timezone.now()
            if due == 'today':
                start = now.replace(hour=0, minute=0, second=0, microsecond=0)
                end = start + timedelta(days=1)
                qs = qs.filter(due_at__gte=start, due_at__lt=end)
            elif due == 'overdue':
                qs = qs.filter(due_at__lt=now).exclude(status__is_done=True)
            elif due == 'this_week':
                end = now + timedelta(days=7)
                qs = qs.filter(due_at__gte=now, due_at__lte=end)

        return qs.filter(project_id__in=allowed_projects).distinct()

    # Summary: Функция `perform_create` реализует сценарий: perform create.
    def perform_create(self, serializer):
        # Accept both "project_id" (integer) and "project" (FK) in validated_data.
        project_id = serializer.validated_data.get('project_id')
        if not project_id and serializer.validated_data.get('project') is not None:
            try:
                project_id = int(serializer.validated_data['project'].id)
            except Exception:
                project_id = None
        # Fallback: request payload
        if not project_id:
            try:
                project_id = int(self.request.data.get('project_id') or 0)
            except Exception:
                project_id = None
        if not project_id:
            raise ValidationError('project_id is required')
        if not _is_project_member(self.request.user, project_id):
            raise PermissionDenied('Not a project member')
        if not _has_workspace_permission_for_project(self.request.user, project_id, 'task.create'):
            raise PermissionDenied('Недостаточно прав для создания задач')
        # status_id is NOT NULL in DB. UI may omit it -> choose first status by position.
        status_id = serializer.validated_data.get('status_id')
        if not status_id:
            try:
                status_id = int(self.request.data.get('status_id') or 0)
            except Exception:
                status_id = None

        if not status_id:
            default_status = TaskStatus.objects.filter(project_id=project_id).order_by('position', 'id').first()
            if not default_status:
                raise PermissionDenied('No statuses configured for this project')
            status_id = default_status.id

        # Ensure project_id + status_id are always persisted.
        task = serializer.save(author=self.request.user, project_id=project_id, status_id=status_id)
        create_status_history(task=task, from_status_id=None, to_status_id=task.status_id, changed_by_id=self.request.user.id)
        try:
            apply_automation_rules(task, trigger='task_created', actor_user_id=self.request.user.id)
            run_sla_for_task(task)
        except Exception:
            pass

    # Summary: Функция `perform_update` реализует сценарий: perform update.
    def perform_update(self, serializer):
        obj = serializer.instance
        if not _has_workspace_permission_for_project(self.request.user, obj.project_id, 'task.update'):
            raise PermissionDenied('Недостаточно прав для редактирования задач')
        old_status_id = int(obj.status_id) if obj.status_id else None
        task = serializer.save()
        new_status_id = int(task.status_id) if task.status_id else None
        if old_status_id != new_status_id:
            create_status_history(task=task, from_status_id=old_status_id, to_status_id=new_status_id, changed_by_id=self.request.user.id)
            try:
                apply_automation_rules(task, trigger='task_status_changed', actor_user_id=self.request.user.id)
            except Exception:
                pass
        else:
            try:
                apply_automation_rules(task, trigger='task_updated', actor_user_id=self.request.user.id)
            except Exception:
                pass
        try:
            run_sla_for_task(task)
        except Exception:
            pass

    # Summary: Функция `perform_destroy` реализует сценарий: perform destroy.
    def perform_destroy(self, instance):
        if not _has_workspace_permission_for_project(self.request.user, instance.project_id, 'task.delete'):
            raise PermissionDenied('Недостаточно прав для удаления задач')
        instance.delete()

    # Summary: Функция `change_status` реализует сценарий: change status.
    @action(detail=True, methods=['patch'], url_path='change-status')
    def change_status(self, request, pk=None):
        task = self.get_object()
        if not IsTaskProjectMember().has_object_permission(request, self, task):
            return Response({'detail':'Forbidden'}, status=status.HTTP_403_FORBIDDEN)
        if not _has_workspace_permission_for_project(request.user, task.project_id, 'task.move'):
            return Response({'detail':'Недостаточно прав для перемещения задач'}, status=status.HTTP_403_FORBIDDEN)
        status_id = request.data.get('status_id')
        if not status_id:
            return Response({'detail':'status_id required'}, status=status.HTTP_400_BAD_REQUEST)
        # Ensure status belongs to same project
        new_status = TaskStatus.objects.get(id=int(status_id))
        if new_status.project_id != task.project_id:
            return Response({'detail':'Invalid status for this project'}, status=status.HTTP_400_BAD_REQUEST)
        old_status_id = int(task.status_id) if task.status_id else None
        task.status = new_status
        max_order = (
            Task.objects
            .filter(project_id=task.project_id, status_id=new_status.id)
            .exclude(id=task.id)
            .aggregate(Max('kanban_order'))
            .get('kanban_order__max') or 0
        )
        task.kanban_order = int(max_order) + 1
        task.save(update_fields=['status', 'kanban_order', 'updated_at'])
        create_status_history(task=task, from_status_id=old_status_id, to_status_id=task.status_id, changed_by_id=request.user.id)
        try:
            apply_automation_rules(task, trigger='task_status_changed', actor_user_id=request.user.id)
            run_sla_for_task(task)
        except Exception:
            pass
        return Response(TaskSerializer(task).data)

    # Summary: Функция `reorder` реализует сценарий: reorder.
    @action(detail=False, methods=['post'], url_path='reorder')
    def reorder(self, request):
        """Persist kanban order inside one status column.

        Payload:
          {
            "project_id": 12,
            "status_id": 4,
            "task_ids": [100, 101, 90]
          }
        """
        project_id = request.data.get('project_id')
        status_id = request.data.get('status_id')
        task_ids = request.data.get('task_ids') or request.data.get('ids')

        try:
            project_id = int(project_id)
            status_id = int(status_id)
        except Exception:
            return Response({'detail': 'project_id and status_id are required integers'}, status=status.HTTP_400_BAD_REQUEST)

        if not isinstance(task_ids, list):
            return Response({'detail': 'task_ids must be list[int]'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            ordered_ids = [int(x) for x in task_ids]
        except Exception:
            return Response({'detail': 'task_ids must contain integers'}, status=status.HTTP_400_BAD_REQUEST)

        if not _is_project_member(request.user, project_id):
            return Response({'detail': 'Forbidden'}, status=status.HTTP_403_FORBIDDEN)
        if not _has_workspace_permission_for_project(request.user, project_id, 'task.move'):
            return Response({'detail': 'Недостаточно прав для перемещения задач'}, status=status.HTTP_403_FORBIDDEN)

        status_obj = TaskStatus.objects.filter(id=status_id, project_id=project_id).first()
        if not status_obj:
            return Response({'detail': 'Invalid status for this project'}, status=status.HTTP_400_BAD_REQUEST)

        zone_tasks = list(
            Task.objects
            .filter(project_id=project_id, status_id=status_id, is_deleted=False)
            .values_list('id', flat=True)
        )
        zone_set = set(int(x) for x in zone_tasks)
        if not zone_set:
            return Response({'updated': 0, 'status_id': status_id, 'task_ids': []})

        ordered_unique = []
        seen = set()
        for tid in ordered_ids:
            if tid in seen:
                continue
            if tid in zone_set:
                ordered_unique.append(tid)
                seen.add(tid)
        for tid in zone_tasks:
            if tid not in seen:
                ordered_unique.append(int(tid))
                seen.add(int(tid))

        with transaction.atomic():
            for idx, tid in enumerate(ordered_unique, start=1):
                Task.objects.filter(id=tid).update(kanban_order=idx)

        return Response({
            'updated': len(ordered_unique),
            'status_id': status_id,
            'task_ids': ordered_unique,
        })

    # Summary: Функция `backlog` возвращает backlog по проекту с группировкой по эпику/спринту.
    @action(detail=False, methods=['get'], url_path='backlog')
    def backlog(self, request):
        project_id = request.query_params.get('project_id')
        if not project_id:
            return Response({'detail': 'project_id required'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            project_id = int(project_id)
        except Exception:
            return Response({'detail': 'project_id must be integer'}, status=status.HTTP_400_BAD_REQUEST)
        if not _has_workspace_permission_for_project(request.user, project_id, 'task.view'):
            return Response({'detail': 'Недостаточно прав для просмотра backlog'}, status=status.HTTP_403_FORBIDDEN)

        qs = (
            Task.objects
            .filter(project_id=project_id, is_deleted=False)
            .select_related('status', 'epic', 'sprint')
            .order_by('sprint_id', 'epic_id', 'kanban_order', 'id')
        )
        rows = []
        for t in qs:
            rows.append({
                'id': int(t.id),
                'title': t.title,
                'status': getattr(t.status, 'name', ''),
                'priority': int(t.priority or 0),
                'task_type': t.task_type,
                'story_points': int(t.story_points or 0),
                'epic_id': int(t.epic_id) if t.epic_id else None,
                'epic_key': (t.epic.key if t.epic else None),
                'epic_name': (t.epic.name if t.epic else None),
                'sprint_id': int(t.sprint_id) if t.sprint_id else None,
                'sprint_name': (t.sprint.name if t.sprint else None),
                'due_at': t.due_at.isoformat() if t.due_at else None,
            })
        epics = list(Epic.objects.filter(project_id=project_id).values('id', 'key', 'name', 'is_done'))
        sprints = list(Sprint.objects.filter(project_id=project_id).values('id', 'name', 'start_date', 'end_date', 'is_active'))
        return Response({'project_id': project_id, 'epics': epics, 'sprints': sprints, 'tasks': rows})


# Summary: Класс `ChecklistItemViewSet` описывает сущность и связанную с ней логику.
class ChecklistItemViewSet(viewsets.ModelViewSet):
    serializer_class = ChecklistItemSerializer
    permission_classes = [IsAuthenticated]

    # Summary: Функция `get_queryset` реализует сценарий: get queryset.
    def get_queryset(self):
        qs = ChecklistItem.objects.all()
        task_id = self.request.query_params.get('task_id')
        if task_id:
            qs = qs.filter(task_id=task_id)
        allowed_projects = _allowed_project_ids_for_code(self.request.user, 'task.view')
        if not allowed_projects:
            return ChecklistItem.objects.none()
        return qs.filter(task__project_id__in=allowed_projects).distinct()


# Summary: Класс `TaskCommentViewSet` описывает сущность и связанную с ней логику.
class TaskCommentViewSet(viewsets.ModelViewSet):
    serializer_class = TaskCommentSerializer
    permission_classes = [IsAuthenticated]

    # Summary: Функция `get_queryset` реализует сценарий: get queryset.
    def get_queryset(self):
        qs = TaskComment.objects.all()
        task_id = self.request.query_params.get('task_id')
        if task_id:
            qs = qs.filter(task_id=task_id)
        allowed_projects = _allowed_project_ids_for_code(self.request.user, 'task.view')
        if not allowed_projects:
            return TaskComment.objects.none()
        return qs.filter(task__project_id__in=allowed_projects).distinct()

    # Summary: Функция `perform_create` реализует сценарий: perform create.
    def perform_create(self, serializer):
        task_id = serializer.validated_data['task_id']
        task = Task.objects.get(id=task_id)
        if not _is_project_member(self.request.user, task.project_id):
            raise PermissionDenied('Not a project member')
        if not _has_workspace_permission_for_project(self.request.user, task.project_id, 'task.comment.create'):
            raise PermissionDenied('Недостаточно прав для комментариев к задачам')
        serializer.save(author=self.request.user)

    # Summary: Функция `perform_destroy` реализует сценарий: perform destroy.
    def perform_destroy(self, instance):
        if not _has_workspace_permission_for_project(self.request.user, instance.task.project_id, 'task.comment.delete'):
            raise PermissionDenied('Недостаточно прав для удаления комментариев')
        instance.delete()


# Summary: Класс `TaskAttachmentViewSet` описывает сущность и связанную с ней логику.
class TaskAttachmentViewSet(viewsets.ModelViewSet):
    serializer_class = TaskAttachmentSerializer
    permission_classes = [IsAuthenticated]

    # Summary: Функция `get_queryset` реализует сценарий: get queryset.
    def get_queryset(self):
        qs = TaskAttachment.objects.all()
        task_id = self.request.query_params.get('task_id')
        if task_id:
            qs = qs.filter(task_id=task_id)
        allowed_projects = _allowed_project_ids_for_code(self.request.user, 'task.view')
        if not allowed_projects:
            return TaskAttachment.objects.none()
        return qs.filter(task__project_id__in=allowed_projects).distinct()

    # Summary: Функция `perform_create` реализует сценарий: perform create.
    def perform_create(self, serializer):
        task_id = serializer.validated_data['task_id']
        task = Task.objects.get(id=task_id)
        if not _is_project_member(self.request.user, task.project_id):
            raise PermissionDenied('Not a project member')
        if not _has_workspace_permission_for_project(self.request.user, task.project_id, 'task.attachment.upload'):
            raise PermissionDenied('Недостаточно прав для добавления файлов')
        attachment = serializer.save(uploader=self.request.user)
        try:
            TaskAttachmentVersion.objects.get_or_create(
                attachment_id=attachment.id,
                version=1,
                defaults={
                    'file_url': attachment.file_url,
                    'file_name': attachment.file_name,
                    'file_type': attachment.file_type,
                    'file_size': attachment.file_size,
                    'uploaded_by_id': self.request.user.id,
                },
            )
        except Exception:
            pass

    # Summary: Функция `perform_destroy` реализует сценарий: perform destroy.
    def perform_destroy(self, instance):
        if not _has_workspace_permission_for_project(self.request.user, instance.task.project_id, 'task.attachment.delete'):
            raise PermissionDenied('Недостаточно прав для удаления файлов')
        try:
            # Remove current storage object when it is local media path.
            for url in [instance.file_url] + list(instance.versions.values_list('file_url', flat=True)):
                name = _storage_name_from_url(url)
                if name and default_storage.exists(name):
                    default_storage.delete(name)
        except Exception:
            pass
        instance.delete()

    # Summary: Функция `upload` загружает файл вложения напрямую в storage.
    @action(detail=False, methods=['post'], url_path='upload')
    def upload(self, request):
        task_id = request.data.get('task_id')
        try:
            task_id = int(task_id)
        except Exception:
            return Response({'detail': 'task_id required'}, status=status.HTTP_400_BAD_REQUEST)
        task = Task.objects.filter(id=task_id).select_related('project').first()
        if not task:
            return Response({'detail': 'task not found'}, status=status.HTTP_404_NOT_FOUND)
        if not _is_project_member(request.user, task.project_id):
            return Response({'detail': 'Forbidden'}, status=status.HTTP_403_FORBIDDEN)
        if not _has_workspace_permission_for_project(request.user, task.project_id, 'task.attachment.upload'):
            return Response({'detail': 'Недостаточно прав для добавления файлов'}, status=status.HTTP_403_FORBIDDEN)

        file_obj = request.FILES.get('file')
        if not file_obj:
            return Response({'detail': 'file is required'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            meta = _store_task_file(request, task_id=task.id, file_obj=file_obj)
        except ValidationError as exc:
            return Response({'detail': str(exc.detail if hasattr(exc, 'detail') else exc)}, status=status.HTTP_400_BAD_REQUEST)

        attachment = TaskAttachment.objects.create(
            task_id=task.id,
            uploader_id=request.user.id,
            file_url=meta['file_url'],
            file_name=meta['file_name'],
            file_type=meta['file_type'],
            file_size=meta['file_size'],
        )
        TaskAttachmentVersion.objects.create(
            attachment_id=attachment.id,
            version=1,
            file_url=attachment.file_url,
            file_name=attachment.file_name,
            file_type=attachment.file_type,
            file_size=attachment.file_size,
            uploaded_by_id=request.user.id,
        )
        return Response(TaskAttachmentSerializer(attachment).data, status=status.HTTP_201_CREATED)

    # Summary: Функция `new_version` загружает новую версию файла вложения.
    @action(detail=True, methods=['post'], url_path='new-version')
    def new_version(self, request, pk=None):
        attachment = self.get_object()
        if not _has_workspace_permission_for_project(request.user, attachment.task.project_id, 'task.attachment.version.manage'):
            return Response({'detail': 'Недостаточно прав для загрузки новой версии'}, status=status.HTTP_403_FORBIDDEN)
        file_obj = request.FILES.get('file')
        if not file_obj:
            return Response({'detail': 'file is required'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            meta = _store_task_file(request, task_id=attachment.task_id, file_obj=file_obj)
        except ValidationError as exc:
            return Response({'detail': str(exc.detail if hasattr(exc, 'detail') else exc)}, status=status.HTTP_400_BAD_REQUEST)

        next_version = (
            TaskAttachmentVersion.objects
            .filter(attachment_id=attachment.id)
            .aggregate(Max('version'))
            .get('version__max') or 0
        ) + 1
        TaskAttachmentVersion.objects.create(
            attachment_id=attachment.id,
            version=int(next_version),
            file_url=meta['file_url'],
            file_name=meta['file_name'],
            file_type=meta['file_type'],
            file_size=int(meta['file_size']),
            uploaded_by_id=request.user.id,
        )
        attachment.file_url = meta['file_url']
        attachment.file_name = meta['file_name']
        attachment.file_type = meta['file_type']
        attachment.file_size = int(meta['file_size'])
        attachment.save(update_fields=['file_url', 'file_name', 'file_type', 'file_size'])
        return Response({
            'attachment': TaskAttachmentSerializer(attachment).data,
            'version': int(next_version),
            'versions': TaskAttachmentVersionSerializer(attachment.versions.order_by('version'), many=True).data,
        })

    # Summary: Функция `preview` возвращает метаданные предпросмотра файла.
    @action(detail=True, methods=['get'], url_path='preview')
    def preview(self, request, pk=None):
        attachment = self.get_object()
        if not _has_workspace_permission_for_project(request.user, attachment.task.project_id, 'task.attachment.preview.view'):
            return Response({'detail': 'Недостаточно прав для просмотра предпросмотра файла'}, status=status.HTTP_403_FORBIDDEN)
        kind = _attachment_preview_kind(attachment.file_type, attachment.file_name)
        return Response({
            'id': int(attachment.id),
            'file_url': attachment.file_url,
            'file_name': attachment.file_name,
            'file_type': attachment.file_type,
            'file_size': int(attachment.file_size or 0),
            'preview_kind': kind,
            'versions': TaskAttachmentVersionSerializer(attachment.versions.order_by('version'), many=True).data,
        })


# Summary: Класс `TaskStatusHistoryViewSet` описывает API истории статусов.
class TaskStatusHistoryViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = TaskStatusHistorySerializer
    permission_classes = [IsAuthenticated]

    # Summary: Функция `get_queryset` возвращает историю статусов доступных задач.
    def get_queryset(self):
        qs = TaskStatusHistory.objects.all().order_by('-changed_at', '-id')
        task_id = self.request.query_params.get('task_id')
        if task_id:
            qs = qs.filter(task_id=task_id)
        allowed_projects = _allowed_project_ids_for_code(self.request.user, 'task.view')
        if not allowed_projects:
            return TaskStatusHistory.objects.none()
        return qs.filter(task__project_id__in=allowed_projects).distinct()


# Summary: Класс `TaskBlockEventViewSet` описывает API блокировок задач.
class TaskBlockEventViewSet(viewsets.ModelViewSet):
    serializer_class = TaskBlockEventSerializer
    permission_classes = [IsAuthenticated]

    # Summary: Функция `get_queryset` возвращает блокировки доступных задач.
    def get_queryset(self):
        qs = TaskBlockEvent.objects.all().order_by('-created_at', '-id')
        task_id = self.request.query_params.get('task_id')
        if task_id:
            qs = qs.filter(task_id=task_id)
        allowed_projects = _allowed_project_ids_for_code(self.request.user, 'task.view')
        if not allowed_projects:
            return TaskBlockEvent.objects.none()
        return qs.filter(task__project_id__in=allowed_projects).distinct()

    # Summary: Функция `perform_create` создает событие блокировки при наличии прав.
    def perform_create(self, serializer):
        task_id = serializer.validated_data.get('task_id')
        task = Task.objects.filter(id=task_id).only('project_id').first()
        if not task:
            raise ValidationError('task_id is invalid')
        if not _has_workspace_permission_for_project(self.request.user, task.project_id, 'task.block.manage'):
            raise PermissionDenied('Недостаточно прав для блокировки задач')
        serializer.save(created_by=self.request.user)

    # Summary: Функция `perform_destroy` удаляет событие блокировки при наличии прав.
    def perform_destroy(self, instance):
        if not _has_workspace_permission_for_project(self.request.user, instance.task.project_id, 'task.block.manage'):
            raise PermissionDenied('Недостаточно прав для блокировки задач')
        instance.delete()


# Summary: Класс `TaskSLAPolicyViewSet` описывает API SLA-политик.
class TaskSLAPolicyViewSet(viewsets.ModelViewSet):
    serializer_class = TaskSLAPolicySerializer
    permission_classes = [IsAuthenticated]

    # Summary: Функция `get_queryset` возвращает SLA-политики доступных workspace.
    def get_queryset(self):
        qs = TaskSLAPolicy.objects.all().order_by('-id')
        workspace_id = self.request.query_params.get('workspace_id')
        if workspace_id:
            qs = qs.filter(workspace_id=workspace_id)
        # membership restriction
        ws_ids = (
            ProjectMember.objects
            .filter(user=self.request.user, is_active=True)
            .values_list('project__workspace_id', flat=True)
            .distinct()
        )
        return qs.filter(workspace_id__in=list(ws_ids)).distinct()

    # Summary: Функция `perform_create` создает SLA-политику при наличии прав.
    def perform_create(self, serializer):
        workspace_id = serializer.validated_data.get('workspace_id') or self.request.data.get('workspace_id')
        try:
            workspace_id = int(workspace_id)
        except Exception:
            raise ValidationError('workspace_id is required')
        if not has_workspace_permission(self.request.user, workspace_id, 'sla.manage'):
            raise PermissionDenied('Недостаточно прав для управления SLA')
        serializer.save(workspace_id=workspace_id, created_by=self.request.user)

    # Summary: Функция `perform_update` обновляет SLA-политику при наличии прав.
    def perform_update(self, serializer):
        obj = serializer.instance
        if not has_workspace_permission(self.request.user, int(obj.workspace_id), 'sla.manage'):
            raise PermissionDenied('Недостаточно прав для управления SLA')
        serializer.save()

    # Summary: Функция `perform_destroy` удаляет SLA-политику при наличии прав.
    def perform_destroy(self, instance):
        if not has_workspace_permission(self.request.user, int(instance.workspace_id), 'sla.manage'):
            raise PermissionDenied('Недостаточно прав для управления SLA')
        instance.delete()

    # Summary: Функция `run_check` запускает SLA-check для workspace.
    @action(detail=False, methods=['post'], url_path='run-check')
    def run_check(self, request):
        workspace_id = request.data.get('workspace_id') or request.query_params.get('workspace_id')
        try:
            workspace_id = int(workspace_id)
        except Exception:
            return Response({'detail': 'workspace_id required'}, status=status.HTTP_400_BAD_REQUEST)
        if not has_workspace_permission(request.user, workspace_id, 'sla.manage'):
            return Response({'detail': 'Недостаточно прав для SLA-check'}, status=status.HTTP_403_FORBIDDEN)
        return Response(run_sla_checks_for_workspace(workspace_id))


# Summary: Класс `TaskSLAEventViewSet` описывает API SLA-событий.
class TaskSLAEventViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = TaskSLAEventSerializer
    permission_classes = [IsAuthenticated]

    # Summary: Функция `get_queryset` возвращает SLA-события доступных задач.
    def get_queryset(self):
        qs = TaskSLAEvent.objects.select_related('task').order_by('-created_at', '-id')
        task_id = self.request.query_params.get('task_id')
        if task_id:
            qs = qs.filter(task_id=task_id)
        allowed_projects = _allowed_project_ids_for_code(self.request.user, 'task.view')
        if not allowed_projects:
            return TaskSLAEvent.objects.none()
        return qs.filter(task__project_id__in=allowed_projects).distinct()


# Summary: Класс `TaskAutomationRuleViewSet` описывает API automation-правил.
class TaskAutomationRuleViewSet(viewsets.ModelViewSet):
    serializer_class = TaskAutomationRuleSerializer
    permission_classes = [IsAuthenticated]

    # Summary: Функция `get_queryset` возвращает automation-правила доступных workspace.
    def get_queryset(self):
        qs = TaskAutomationRule.objects.all().order_by('-updated_at', '-id')
        workspace_id = self.request.query_params.get('workspace_id')
        if workspace_id:
            qs = qs.filter(workspace_id=workspace_id)
        ws_ids = (
            ProjectMember.objects
            .filter(user=self.request.user, is_active=True)
            .values_list('project__workspace_id', flat=True)
            .distinct()
        )
        return qs.filter(workspace_id__in=list(ws_ids)).distinct()

    # Summary: Функция `perform_create` создает automation-правило при наличии прав.
    def perform_create(self, serializer):
        workspace_id = serializer.validated_data.get('workspace_id') or self.request.data.get('workspace_id')
        try:
            workspace_id = int(workspace_id)
        except Exception:
            raise ValidationError('workspace_id is required')
        if not has_workspace_permission(self.request.user, workspace_id, 'automation.rules.manage'):
            raise PermissionDenied('Недостаточно прав для automation-правил')
        serializer.save(workspace_id=workspace_id, created_by=self.request.user)

    # Summary: Функция `perform_update` обновляет automation-правило при наличии прав.
    def perform_update(self, serializer):
        obj = serializer.instance
        if not has_workspace_permission(self.request.user, int(obj.workspace_id), 'automation.rules.manage'):
            raise PermissionDenied('Недостаточно прав для automation-правил')
        serializer.save()

    # Summary: Функция `perform_destroy` удаляет automation-правило при наличии прав.
    def perform_destroy(self, instance):
        if not has_workspace_permission(self.request.user, int(instance.workspace_id), 'automation.rules.manage'):
            raise PermissionDenied('Недостаточно прав для automation-правил')
        instance.delete()

    # Summary: Функция `run_overdue` вручную запускает overdue-правила.
    @action(detail=False, methods=['post'], url_path='run-overdue')
    def run_overdue(self, request):
        workspace_id = request.data.get('workspace_id') or request.query_params.get('workspace_id')
        try:
            workspace_id = int(workspace_id)
        except Exception:
            return Response({'detail': 'workspace_id required'}, status=status.HTTP_400_BAD_REQUEST)
        if not has_workspace_permission(request.user, workspace_id, 'automation.rules.manage'):
            return Response({'detail': 'Недостаточно прав для запуска automation'}, status=status.HTTP_403_FORBIDDEN)
        return Response(run_overdue_automation_for_workspace(workspace_id=workspace_id, actor_user_id=request.user.id))
