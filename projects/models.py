from django.conf import settings
from django.db import models

from workspaces.models import Workspace


# Summary: Класс `ProjectRole` описывает сущность и связанную с ней логику.
class ProjectRole(models.Model):
    id = models.SmallIntegerField(primary_key=True)
    code = models.CharField(max_length=32, unique=True)
    name = models.CharField(max_length=64, unique=True)

    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        db_table = 'project_roles'

    # Summary: Служебная функция `__str__` выполняет внутренний шаг обработки данных.
    def __str__(self):
        return self.code


# Summary: Класс `Project` описывает сущность и связанную с ней логику.
class Project(models.Model):
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name='projects')
    key = models.CharField(max_length=16)
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True, null=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.RESTRICT, related_name='created_projects')
    is_archived = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        db_table = 'projects'
        constraints = [
            models.UniqueConstraint(fields=['workspace','key'], name='uq_projects_key_per_ws'),
        ]

    # Summary: Служебная функция `__str__` выполняет внутренний шаг обработки данных.
    def __str__(self):
        return f'{self.key}: {self.name}'


# Summary: Класс `ProjectMember` описывает сущность и связанную с ней логику.
class ProjectMember(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='members')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='project_memberships')
    role = models.ForeignKey(ProjectRole, on_delete=models.RESTRICT)
    joined_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)

    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        db_table = 'project_members'
        unique_together = (('project','user'),)

    # Summary: Служебная функция `__str__` выполняет внутренний шаг обработки данных.
    def __str__(self):
        return f'{self.project_id}:{self.user_id}:{self.role.code}'
