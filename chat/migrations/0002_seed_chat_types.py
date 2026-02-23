from django.db import migrations


def seed_types(apps, schema_editor):
    ChatType = apps.get_model('chat', 'ChatType')
    MessageType = apps.get_model('chat', 'MessageType')

    chat_types = [
        (1, 'direct', 'Direct'),
        (2, 'group', 'Group'),
        (3, 'project', 'Project Chat'),
    ]
    for tid, code, name in chat_types:
        ChatType.objects.update_or_create(id=tid, defaults={'code': code, 'name': name})

    msg_types = [
        (1, 'text', 'Text'),
        (2, 'system', 'System'),
    ]
    for tid, code, name in msg_types:
        MessageType.objects.update_or_create(id=tid, defaults={'code': code, 'name': name})


def unseed_types(apps, schema_editor):
    ChatType = apps.get_model('chat', 'ChatType')
    MessageType = apps.get_model('chat', 'MessageType')
    ChatType.objects.filter(id__in=[1,2,3]).delete()
    MessageType.objects.filter(id__in=[1,2]).delete()


class Migration(migrations.Migration):
    dependencies = [
        ('chat', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(seed_types, reverse_code=unseed_types),
    ]
