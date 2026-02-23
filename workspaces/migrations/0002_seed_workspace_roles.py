from django.db import migrations


def seed_roles(apps, schema_editor):
    WorkspaceRole = apps.get_model('workspaces', 'WorkspaceRole')
    roles = [
        (1, 'owner', 'Owner'),
        (2, 'admin', 'Admin'),
        (3, 'member', 'Member'),
        (4, 'viewer', 'Viewer'),
    ]
    for rid, code, name in roles:
        WorkspaceRole.objects.update_or_create(id=rid, defaults={'code': code, 'name': name})


def unseed_roles(apps, schema_editor):
    WorkspaceRole = apps.get_model('workspaces', 'WorkspaceRole')
    WorkspaceRole.objects.filter(id__in=[1,2,3,4]).delete()


class Migration(migrations.Migration):
    dependencies = [
        ('workspaces', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(seed_roles, reverse_code=unseed_roles),
    ]
