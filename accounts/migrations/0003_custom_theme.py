from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0002_user_preferences'),
    ]

    operations = [
        migrations.AddField(
            model_name='user',
            name='theme_custom_enabled',
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name='user',
            name='theme_custom',
            field=models.JSONField(blank=True, default=dict),
        ),
        migrations.AlterField(
            model_name='user',
            name='theme',
            field=models.CharField(
                choices=[('neo', 'Neo-tech'), ('dark', 'Dark'), ('light', 'Light'), ('custom', 'Custom')],
                default='neo',
                max_length=16,
            ),
        ),
    ]
