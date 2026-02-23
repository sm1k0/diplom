from django.db import migrations, models


def fill_kanban_order(apps, schema_editor):
    Task = apps.get_model('tasks', 'Task')
    rows = (
        Task.objects
        .all()
        .order_by('project_id', 'status_id', 'created_at', 'id')
        .values_list('id', 'project_id', 'status_id')
    )
    current_key = None
    pos = 0
    for task_id, project_id, status_id in rows.iterator():
        key = (int(project_id), int(status_id))
        if key != current_key:
            current_key = key
            pos = 1
        else:
            pos += 1
        Task.objects.filter(id=task_id).update(kanban_order=pos)


class Migration(migrations.Migration):

    dependencies = [
        ('tasks', '0004_taskstatus_is_active'),
    ]

    operations = [
        migrations.AddField(
            model_name='task',
            name='kanban_order',
            field=models.IntegerField(db_index=True, default=0),
        ),
        migrations.RunPython(fill_kanban_order, migrations.RunPython.noop),
    ]

