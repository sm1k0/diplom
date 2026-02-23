from django.contrib import admin

from .models import (
    ChecklistItem,
    Tag,
    Task,
    TaskAttachment,
    TaskComment,
    TaskStatus,
    TaskTag,
    TaskWatcher,
)


# Summary: Класс `TaskStatusAdmin` описывает сущность и связанную с ней логику.
@admin.register(TaskStatus)
class TaskStatusAdmin(admin.ModelAdmin):
    list_display = ('id', 'project', 'name', 'position', 'is_done')
    list_filter = ('project', 'is_done')
    search_fields = ('name', 'project__key', 'project__name')


# Summary: Класс `TagAdmin` описывает сущность и связанную с ней логику.
@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ('id', 'project', 'name', 'color', 'created_at')
    list_filter = ('project',)
    search_fields = ('name', 'project__key')


# Summary: Класс `TaskAdmin` описывает сущность и связанную с ней логику.
@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ('id', 'project', 'title', 'status', 'priority', 'assignee', 'due_at', 'updated_at')
    list_filter = ('project', 'status', 'priority')
    search_fields = ('title', 'description', 'project__key', 'assignee__username')


# Summary: Класс `TaskCommentAdmin` описывает сущность и связанную с ней логику.
@admin.register(TaskComment)
class TaskCommentAdmin(admin.ModelAdmin):
    list_display = ('id', 'task', 'author', 'created_at', 'deleted_at')
    list_filter = ('deleted_at',)
    search_fields = ('task__title', 'author__username', 'body')


# Summary: Класс `ChecklistItemAdmin` описывает сущность и связанную с ней логику.
@admin.register(ChecklistItem)
class ChecklistItemAdmin(admin.ModelAdmin):
    list_display = ('id', 'task', 'content', 'is_done', 'position')
    list_filter = ('is_done',)
    search_fields = ('task__title', 'content')


# Summary: Класс `TaskAttachmentAdmin` описывает сущность и связанную с ней логику.
@admin.register(TaskAttachment)
class TaskAttachmentAdmin(admin.ModelAdmin):
    list_display = ('id', 'task', 'uploader', 'file_name', 'file_size', 'created_at')
    search_fields = ('task__title', 'file_name', 'uploader__username')


# Summary: Класс `TaskTagAdmin` описывает сущность и связанную с ней логику.
@admin.register(TaskTag)
class TaskTagAdmin(admin.ModelAdmin):
    list_display = ('id', 'task', 'tag')
    search_fields = ('task__title', 'tag__name')


# Summary: Класс `TaskWatcherAdmin` описывает сущность и связанную с ней логику.
@admin.register(TaskWatcher)
class TaskWatcherAdmin(admin.ModelAdmin):
    list_display = ('id', 'task', 'user', 'created_at')
    search_fields = ('task__title', 'user__username')
