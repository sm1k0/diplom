from rest_framework.permissions import BasePermission

from projects.models import ProjectMember


# Summary: Класс `IsTaskProjectMember` описывает сущность и связанную с ней логику.
class IsTaskProjectMember(BasePermission):
    # Summary: Функция `has_object_permission` реализует сценарий: has object permission.
    def has_object_permission(self, request, view, obj):
        # obj is Task or TaskStatus or Tag -> has project
        project = getattr(obj, 'project', None)
        if project is None and hasattr(obj, 'task'):
            project = obj.task.project
        if project is None:
            return False
        return ProjectMember.objects.filter(project=project, user=request.user, is_active=True).exists()
