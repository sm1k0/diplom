from django.db import migrations


# Summary: Функция `seed_types` добавляет типы уведомлений для security/automation/SLA.
def seed_types(apps, schema_editor):
    NotificationType = apps.get_model('notifications', 'NotificationType')
    rows = [
        (7, 'automation_rule', 'Automation rule'),
        (8, 'sla_breach', 'SLA breach'),
        (9, 'login_alert', 'Login alert'),
    ]
    for tid, code, name in rows:
        NotificationType.objects.update_or_create(id=tid, defaults={'code': code, 'name': name})


# Summary: Функция `unseed_types` удаляет добавленные типы уведомлений.
def unseed_types(apps, schema_editor):
    NotificationType = apps.get_model('notifications', 'NotificationType')
    NotificationType.objects.filter(id__in=[7, 8, 9]).delete()


# Summary: Класс `Migration` описывает операции миграции сидов notification types.
class Migration(migrations.Migration):
    dependencies = [
        ('notifications', '0002_seed_notification_types'),
    ]

    operations = [
        migrations.RunPython(seed_types, reverse_code=unseed_types),
    ]
