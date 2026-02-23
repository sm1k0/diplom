from rest_framework import mixins, viewsets
from rest_framework.permissions import IsAuthenticated

from config.pagination import OptionalPaginationMixin
from workspaces.models import WorkspaceMember
from workspaces.role_permissions import has_workspace_permission

from .models import ActivityLog
from .serializers import ActivityLogSerializer


# Summary: Класс `ActivityLogViewSet` описывает сущность и связанную с ней логику.
class ActivityLogViewSet(OptionalPaginationMixin, mixins.ListModelMixin, viewsets.GenericViewSet):
    serializer_class = ActivityLogSerializer
    permission_classes = [IsAuthenticated]

    # Summary: Функция `get_queryset` реализует сценарий: get queryset.
    def get_queryset(self):
        qs = ActivityLog.objects.all().order_by('-created_at')
        ws_ids = (
            WorkspaceMember.objects
            .filter(user=self.request.user, is_active=True)
            .values_list('workspace_id', flat=True)
            .distinct()
        )
        allowed_ws = [int(ws_id) for ws_id in ws_ids if has_workspace_permission(self.request.user, int(ws_id), 'audit.view')]
        if not allowed_ws:
            return ActivityLog.objects.none()
        qs = qs.filter(workspace_id__in=allowed_ws)
        workspace_id = self.request.query_params.get('workspace_id')
        project_id = self.request.query_params.get('project_id')
        if workspace_id:
            qs = qs.filter(workspace_id=workspace_id)
        if project_id:
            qs = qs.filter(project_id=project_id)
        return qs.distinct()
