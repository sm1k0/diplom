from django.db.models.signals import post_save
from django.dispatch import receiver

from chat.models import Chat, ChatMember, ChatType
from tasks.models import TaskStatus

from .models import Project


DEFAULT_STATUSES = [
    ('Backlog', 0, False),
    ('In Progress', 1, False),
    ('Review', 2, False),
    ('Done', 3, True),
]


# Summary: Функция `create_project_defaults` реализует сценарий: create project defaults.
@receiver(post_save, sender=Project)
def create_project_defaults(sender, instance: Project, created: bool, **kwargs):
    if not created:
        return

    # Default Kanban statuses
    if not TaskStatus.objects.filter(project=instance).exists():
        TaskStatus.objects.bulk_create(
            [
                TaskStatus(project=instance, name=name, position=pos, is_done=is_done)
                for name, pos, is_done in DEFAULT_STATUSES
            ]
        )

    # One project chat per project
    project_type = ChatType.objects.get(id=3)
    chat, _ = Chat.objects.get_or_create(
        type=project_type,
        project=instance,
        defaults={
            'workspace': instance.workspace,
            'title': f"{instance.key} project chat",
            'created_by': instance.created_by,
        },
    )

    # Ensure creator is a chat member
    ChatMember.objects.get_or_create(chat=chat, user=instance.created_by, defaults={'role': 'owner'})
