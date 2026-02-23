from django.db import migrations


def seed_types(apps, schema_editor):
    NotificationType = apps.get_model('notifications', 'NotificationType')
    types = [
        (1, 'task_assigned', 'Task assigned'),
        (2, 'task_status_changed', 'Task status changed'),
        (3, 'task_due', 'Task due'),
        (4, 'task_comment', 'Task comment'),
        (5, 'chat_message', 'Chat message'),
        (6, 'mention', 'Mention'),
    ]
    for tid, code, name in types:
        NotificationType.objects.update_or_create(id=tid, defaults={'code': code, 'name': name})


def unseed_types(apps, schema_editor):
    NotificationType = apps.get_model('notifications', 'NotificationType')
    NotificationType.objects.filter(id__in=[1,2,3,4,5,6]).delete()


class Migration(migrations.Migration):
    dependencies = [
        ('notifications', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(seed_types, reverse_code=unseed_types),
    ]
