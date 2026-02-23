from rest_framework import serializers

from .models import ActivityLog


# Summary: Класс `ActivityLogSerializer` описывает сущность и связанную с ней логику.
class ActivityLogSerializer(serializers.ModelSerializer):
    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        model = ActivityLog
        fields = ('id','workspace_id','project_id','actor_id','entity_type','entity_id','action','payload','created_at')
