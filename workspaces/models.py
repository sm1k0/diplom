from django.conf import settings
from django.db import models
from django.utils import timezone

import uuid


# Summary: Класс `WorkspaceRole` описывает сущность и связанную с ней логику.
class WorkspaceRole(models.Model):
    id = models.SmallIntegerField(primary_key=True)
    code = models.CharField(max_length=32, unique=True)
    name = models.CharField(max_length=64, unique=True)

    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        db_table = 'workspace_roles'

    # Summary: Служебная функция `__str__` выполняет внутренний шаг обработки данных.
    def __str__(self):
        return self.code


# Summary: Класс `Workspace` описывает сущность и связанную с ней логику.
class Workspace(models.Model):
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, unique=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.RESTRICT, related_name='created_workspaces')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        db_table = 'workspaces'

    # Summary: Служебная функция `__str__` выполняет внутренний шаг обработки данных.
    def __str__(self):
        return self.name


# Summary: Класс `WorkspaceMember` описывает сущность и связанную с ней логику.
class WorkspaceMember(models.Model):
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name='members')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='workspace_memberships')
    role = models.ForeignKey(WorkspaceRole, on_delete=models.RESTRICT)
    joined_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)

    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        db_table = 'workspace_members'
        unique_together = (('workspace', 'user'),)

    # Summary: Служебная функция `__str__` выполняет внутренний шаг обработки данных.
    def __str__(self):
        return f'{self.workspace_id}:{self.user_id}:{self.role.code}'


# Summary: Класс `WorkspaceRolePermission` описывает сущность и связанную с ней логику.
class WorkspaceRolePermission(models.Model):
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name='role_permissions')
    role = models.ForeignKey(WorkspaceRole, on_delete=models.CASCADE, related_name='workspace_permissions')
    code = models.CharField(max_length=96)
    is_enabled = models.BooleanField(default=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='updated_workspace_role_permissions',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        db_table = 'workspace_role_permissions'
        unique_together = (('workspace', 'role', 'code'),)
        indexes = [
            models.Index(fields=['workspace', 'role'], name='workspace_r_workspa_8eaee1_idx'),
            models.Index(fields=['workspace', 'code'], name='workspace_r_workspa_4b4042_idx'),
        ]

    # Summary: Служебная функция `__str__` выполняет внутренний шаг обработки данных.
    def __str__(self):
        return f'{self.workspace_id}:{self.role_id}:{self.code}={int(self.is_enabled)}'


# Summary: Класс `WorkspaceInvite` описывает сущность и связанную с ней логику.
class WorkspaceInvite(models.Model):
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name='invites')
    role = models.ForeignKey(WorkspaceRole, on_delete=models.RESTRICT)
    email = models.EmailField(null=True, blank=True)

    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.RESTRICT, related_name='created_workspace_invites')
    accepted_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='accepted_workspace_invites')

    expires_at = models.DateTimeField()
    accepted_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        db_table = 'workspace_invites'
        indexes = [models.Index(fields=['token'])]

    # Summary: Функция `is_active` реализует сценарий: is active.
    def is_active(self) -> bool:
        return self.revoked_at is None and self.accepted_at is None and self.expires_at > timezone.now()
