from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('tasks', '0003_task_templates'),
    ]

    operations = [
        migrations.AddField(
            model_name='taskstatus',
            name='is_active',
            field=models.BooleanField(db_index=True, default=True),
        ),
    ]
