from django.conf import settings
from django.db import models


# Summary: Класс `NotificationType` описывает сущность и связанную с ней логику.
class NotificationType(models.Model):
    id = models.SmallIntegerField(primary_key=True)
    code = models.CharField(max_length=64, unique=True)
    name = models.CharField(max_length=128, unique=True)

    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        db_table = 'notification_types'

    # Summary: Служебная функция `__str__` выполняет внутренний шаг обработки данных.
    def __str__(self):
        return self.code


# Summary: Класс `Notification` описывает сущность и связанную с ней логику.
class Notification(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notifications')
    type = models.ForeignKey(NotificationType, on_delete=models.RESTRICT)
    is_read = models.BooleanField(default=False)
    payload = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        db_table = 'notifications'
        indexes = [
            models.Index(fields=['user','created_at']),
        ]
