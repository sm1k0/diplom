from rest_framework import serializers

from .models import Notification, NotificationType


# Summary: Класс `NotificationTypeSerializer` описывает сущность и связанную с ней логику.
class NotificationTypeSerializer(serializers.ModelSerializer):
    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        model = NotificationType
        fields = ('id','code','name')


# Summary: Класс `NotificationSerializer` описывает сущность и связанную с ней логику.
class NotificationSerializer(serializers.ModelSerializer):
    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        model = Notification
        fields = ('id','user_id','type_id','is_read','payload','created_at')
        read_only_fields = ('user_id','created_at')
