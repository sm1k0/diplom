from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ('workspaces', '0004_rename_workspace_in_token_7edb89_idx_workspace_i_token_1a6fb9_idx'),
    ]

    operations = [
        migrations.CreateModel(
            name='WorkspaceRolePermission',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('code', models.CharField(max_length=96)),
                ('is_enabled', models.BooleanField(default=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('role', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='workspace_permissions', to='workspaces.workspacerole')),
                ('updated_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='updated_workspace_role_permissions', to=settings.AUTH_USER_MODEL)),
                ('workspace', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='role_permissions', to='workspaces.workspace')),
            ],
            options={
                'db_table': 'workspace_role_permissions',
                'unique_together': {('workspace', 'role', 'code')},
            },
        ),
        migrations.AddIndex(
            model_name='workspacerolepermission',
            index=models.Index(fields=['workspace', 'role'], name='workspace_r_workspa_8eaee1_idx'),
        ),
        migrations.AddIndex(
            model_name='workspacerolepermission',
            index=models.Index(fields=['workspace', 'code'], name='workspace_r_workspa_4b4042_idx'),
        ),
    ]
