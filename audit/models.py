from django.conf import settings
from django.db import models

from projects.models import Project
from workspaces.models import Workspace


# Summary: Класс `ActivityLog` описывает сущность и связанную с ней логику.
class ActivityLog(models.Model):
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name='activity')
    project = models.ForeignKey(Project, on_delete=models.SET_NULL, null=True, blank=True, related_name='activity')
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    entity_type = models.CharField(max_length=64)
    entity_id = models.BigIntegerField(null=True, blank=True)
    action = models.CharField(max_length=64)
    payload = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        db_table = 'activity_log'
        indexes = [
            models.Index(fields=['workspace','created_at']),
            models.Index(fields=['project','created_at']),
        ]
