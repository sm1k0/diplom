from django.contrib import admin

from .models import Project, ProjectMember, ProjectRole


# Summary: Класс `ProjectRoleAdmin` описывает сущность и связанную с ней логику.
@admin.register(ProjectRole)
class ProjectRoleAdmin(admin.ModelAdmin):
    list_display = ('id', 'code', 'name')
    search_fields = ('code', 'name')


# Summary: Класс `ProjectAdmin` описывает сущность и связанную с ней логику.
@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ('id', 'workspace', 'key', 'name', 'created_by', 'is_archived', 'updated_at')
    list_filter = ('is_archived', 'workspace')
    search_fields = ('key', 'name', 'workspace__name', 'created_by__username')


# Summary: Класс `ProjectMemberAdmin` описывает сущность и связанную с ней логику.
@admin.register(ProjectMember)
class ProjectMemberAdmin(admin.ModelAdmin):
    list_display = ('id', 'project', 'user', 'role', 'is_active', 'joined_at')
    list_filter = ('is_active', 'role')
    search_fields = ('project__key', 'project__name', 'user__username', 'user__email')
