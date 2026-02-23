from django.contrib import admin

from .models import Workspace, WorkspaceInvite, WorkspaceMember, WorkspaceRole, WorkspaceRolePermission


# Summary: Класс `WorkspaceRoleAdmin` описывает сущность и связанную с ней логику.
@admin.register(WorkspaceRole)
class WorkspaceRoleAdmin(admin.ModelAdmin):
    list_display = ('id', 'code', 'name')
    search_fields = ('code', 'name')


# Summary: Класс `WorkspaceAdmin` описывает сущность и связанную с ней логику.
@admin.register(Workspace)
class WorkspaceAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'slug', 'created_by', 'is_active', 'created_at')
    list_filter = ('is_active',)
    search_fields = ('name', 'slug', 'created_by__username', 'created_by__email')


# Summary: Класс `WorkspaceMemberAdmin` описывает сущность и связанную с ней логику.
@admin.register(WorkspaceMember)
class WorkspaceMemberAdmin(admin.ModelAdmin):
    list_display = ('id', 'workspace', 'user', 'role', 'is_active', 'joined_at')
    list_filter = ('is_active', 'role')
    search_fields = ('workspace__name', 'user__username', 'user__email')


# Summary: Класс `WorkspaceInviteAdmin` описывает сущность и связанную с ней логику.
@admin.register(WorkspaceInvite)
class WorkspaceInviteAdmin(admin.ModelAdmin):
    list_display = ('id', 'workspace', 'email', 'role', 'token', 'expires_at', 'accepted_at', 'revoked_at', 'created_by')
    list_filter = ('role',)
    search_fields = ('workspace__name', 'email', 'token')


# Summary: Класс `WorkspaceRolePermissionAdmin` описывает сущность и связанную с ней логику.
@admin.register(WorkspaceRolePermission)
class WorkspaceRolePermissionAdmin(admin.ModelAdmin):
    list_display = ('id', 'workspace', 'role', 'code', 'is_enabled', 'updated_by', 'updated_at')
    list_filter = ('role', 'is_enabled')
    search_fields = ('workspace__name', 'code', 'updated_by__username', 'updated_by__email')
