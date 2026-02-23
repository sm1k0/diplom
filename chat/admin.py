from django.contrib import admin

from .models import (
    Chat,
    ChatMember,
    ChatType,
    Message,
    MessageAttachment,
    MessageType,
)


# Summary: Класс `ChatTypeAdmin` описывает сущность и связанную с ней логику.
@admin.register(ChatType)
class ChatTypeAdmin(admin.ModelAdmin):
    list_display = ('id', 'code', 'name')
    search_fields = ('code', 'name')


# Summary: Класс `MessageTypeAdmin` описывает сущность и связанную с ней логику.
@admin.register(MessageType)
class MessageTypeAdmin(admin.ModelAdmin):
    list_display = ('id', 'code', 'name')
    search_fields = ('code', 'name')


# Summary: Класс `ChatAdmin` описывает сущность и связанную с ней логику.
@admin.register(Chat)
class ChatAdmin(admin.ModelAdmin):
    list_display = ('id', 'workspace', 'type', 'project', 'title', 'created_by', 'updated_at', 'is_archived')
    list_filter = ('type', 'workspace', 'is_archived')
    search_fields = ('title', 'workspace__name', 'project__key', 'direct_user1__username', 'direct_user2__username')


# Summary: Класс `ChatMemberAdmin` описывает сущность и связанную с ней логику.
@admin.register(ChatMember)
class ChatMemberAdmin(admin.ModelAdmin):
    list_display = ('id', 'chat', 'user', 'role', 'joined_at', 'last_read_at')
    list_filter = ('role',)
    search_fields = ('chat__title', 'user__username', 'user__email')


# Summary: Класс `MessageAdmin` описывает сущность и связанную с ней логику.
@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ('id', 'chat', 'sender', 'type', 'created_at', 'deleted_at')
    list_filter = ('type', 'deleted_at')
    search_fields = ('body', 'sender__username')


# Summary: Класс `MessageAttachmentAdmin` описывает сущность и связанную с ней логику.
@admin.register(MessageAttachment)
class MessageAttachmentAdmin(admin.ModelAdmin):
    list_display = ('id', 'message', 'file_name', 'file_size', 'created_at')
    search_fields = ('file_name',)
