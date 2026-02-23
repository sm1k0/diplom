from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('projects', '0002_seed_project_roles'),
        ('tasks', '0002_task_watchers'),
    ]

    operations = [
        migrations.CreateModel(
            name='TaskTemplate',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=120)),
                ('title', models.CharField(max_length=300)),
                ('description', models.TextField(blank=True, null=True)),
                ('priority', models.SmallIntegerField(default=2)),
                ('due_days', models.IntegerField(blank=True, null=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('created_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL)),
                ('project', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='task_templates', to='projects.project')),
            ],
            options={
                'db_table': 'task_templates',
            },
        ),
        migrations.CreateModel(
            name='TaskTemplateChecklistItem',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('content', models.TextField()),
                ('position', models.IntegerField(default=0)),
                ('template', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='checklist', to='tasks.tasktemplate')),
            ],
            options={
                'db_table': 'task_template_checklist_items',
            },
        ),
        migrations.CreateModel(
            name='TaskTemplateTag',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('tag', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to='tasks.tag')),
                ('template', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to='tasks.tasktemplate')),
            ],
            options={
                'db_table': 'task_template_tag_map',
                'unique_together': {('template', 'tag')},
            },
        ),
        migrations.AddConstraint(
            model_name='tasktemplate',
            constraint=models.UniqueConstraint(fields=('project', 'name'), name='uq_task_template_name_per_project'),
        ),
        migrations.AddField(
            model_name='tasktemplate',
            name='tags',
            field=models.ManyToManyField(blank=True, related_name='task_templates', through='tasks.TaskTemplateTag', to='tasks.tag'),
        ),
    ]
