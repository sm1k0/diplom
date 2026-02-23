from django.conf import settings
from django.db import models

from projects.models import Project
from workspaces.models import Workspace


# Summary: Класс `ChatType` описывает сущность и связанную с ней логику.
class ChatType(models.Model):
    id = models.SmallIntegerField(primary_key=True)
    code = models.CharField(max_length=32, unique=True)
    name = models.CharField(max_length=64, unique=True)

    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        db_table = 'chat_types'

    # Summary: Служебная функция `__str__` выполняет внутренний шаг обработки данных.
    def __str__(self):
        return self.code


# Summary: Класс `MessageType` описывает сущность и связанную с ней логику.
class MessageType(models.Model):
    id = models.SmallIntegerField(primary_key=True)
    code = models.CharField(max_length=32, unique=True)
    name = models.CharField(max_length=64, unique=True)

    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        db_table = 'message_types'

    # Summary: Служебная функция `__str__` выполняет внутренний шаг обработки данных.
    def __str__(self):
        return self.code


# Summary: Класс `Chat` описывает сущность и связанную с ней логику.
class Chat(models.Model):
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name='chats')
    type = models.ForeignKey(ChatType, on_delete=models.RESTRICT)
    project = models.ForeignKey(Project, on_delete=models.CASCADE, null=True, blank=True, related_name='chats')
    direct_user1 = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True, related_name='direct_chats_1')
    direct_user2 = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True, related_name='direct_chats_2')
    title = models.CharField(max_length=255, null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.RESTRICT, related_name='created_chats')
    is_archived = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        db_table = 'chats'
        constraints = [
            models.UniqueConstraint(
                fields=['workspace','direct_user1','direct_user2'],
                condition=models.Q(type_id=1),
                name='uq_direct_chat_pair',
            ),
            models.UniqueConstraint(
                fields=['project'],
                condition=models.Q(type_id=3),
                name='uq_project_chat',
            ),
        ]

    # Summary: Функция `save` реализует сценарий: save.
    def save(self, *args, **kwargs):
        # Keep ordering for direct chats so unique constraint works
        if self.type_id == 1 and self.direct_user1_id and self.direct_user2_id:
            if self.direct_user1_id > self.direct_user2_id:
                self.direct_user1_id, self.direct_user2_id = self.direct_user2_id, self.direct_user1_id
        super().save(*args, **kwargs)


# Summary: Класс `ChatMember` описывает сущность и связанную с ней логику.
class ChatMember(models.Model):
    chat = models.ForeignKey(Chat, on_delete=models.CASCADE, related_name='members')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='chat_memberships')
    role = models.CharField(max_length=16, default='member')  # owner/moderator/member
    joined_at = models.DateTimeField(auto_now_add=True)
    last_read_message = models.ForeignKey('Message', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    last_read_at = models.DateTimeField(null=True, blank=True)

    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        db_table = 'chat_members'
        unique_together = (('chat','user'),)
        constraints = [models.CheckConstraint(check=models.Q(role__in=['owner','moderator','member']), name='chat_member_role_chk')]


# Summary: Класс `Message` описывает сущность и связанную с ней логику.
class Message(models.Model):
    chat = models.ForeignKey(Chat, on_delete=models.CASCADE, related_name='messages')
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='messages')
    type = models.ForeignKey(MessageType, on_delete=models.RESTRICT)
    body = models.TextField()
    reply_to = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    edited_at = models.DateTimeField(null=True, blank=True)
    deleted_at = models.DateTimeField(null=True, blank=True)

    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        db_table = 'messages'
        indexes = [models.Index(fields=['chat','created_at'])]


# Summary: Класс `MessageAttachment` описывает сущность и связанную с ней логику.
class MessageAttachment(models.Model):
    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name='attachments')
    file_url = models.TextField()
    file_name = models.TextField()
    file_type = models.TextField()
    file_size = models.BigIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        db_table = 'message_attachments'
        indexes = [models.Index(fields=['message'])]

