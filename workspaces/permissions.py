from rest_framework.permissions import BasePermission

from .models import WorkspaceMember


# Summary: Класс `IsWorkspaceMember` описывает сущность и связанную с ней логику.
class IsWorkspaceMember(BasePermission):
    # Summary: Функция `has_object_permission` реализует сценарий: has object permission.
    def has_object_permission(self, request, view, obj):
        # obj is Workspace
        return WorkspaceMember.objects.filter(workspace=obj, user=request.user, is_active=True).exists()


# Summary: Класс `IsWorkspaceAdminOrOwner` описывает сущность и связанную с ней логику.
class IsWorkspaceAdminOrOwner(BasePermission):
    # Summary: Функция `has_object_permission` реализует сценарий: has object permission.
    def has_object_permission(self, request, view, obj):
        qs = WorkspaceMember.objects.select_related('role').filter(workspace=obj, user=request.user, is_active=True)
        if not qs.exists():
            return False
        role_code = qs.first().role.code
        return role_code in ('admin','owner')
