from django.db import migrations


def seed_roles(apps, schema_editor):
    ProjectRole = apps.get_model('projects', 'ProjectRole')
    roles = [
        (1, 'manager', 'Project Manager'),
        (2, 'member', 'Project Member'),
        (3, 'viewer', 'Project Viewer'),
    ]
    for rid, code, name in roles:
        ProjectRole.objects.update_or_create(id=rid, defaults={'code': code, 'name': name})


def unseed_roles(apps, schema_editor):
    ProjectRole = apps.get_model('projects', 'ProjectRole')
    ProjectRole.objects.filter(id__in=[1,2,3]).delete()


class Migration(migrations.Migration):
    dependencies = [
        ('projects', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(seed_roles, reverse_code=unseed_roles),
    ]
