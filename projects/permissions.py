from rest_framework.permissions import BasePermission

from .models import ProjectMember


# Summary: Класс `IsProjectMember` описывает сущность и связанную с ней логику.
class IsProjectMember(BasePermission):
    # Summary: Функция `has_object_permission` реализует сценарий: has object permission.
    def has_object_permission(self, request, view, obj):
        return ProjectMember.objects.filter(project=obj, user=request.user, is_active=True).exists()


# Summary: Класс `IsProjectManager` описывает сущность и связанную с ней логику.
class IsProjectManager(BasePermission):
    # Summary: Функция `has_object_permission` реализует сценарий: has object permission.
    def has_object_permission(self, request, view, obj):
        qs = ProjectMember.objects.select_related('role').filter(project=obj, user=request.user, is_active=True)
        if not qs.exists():
            return False
        return qs.first().role.code == 'manager'
