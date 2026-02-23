from django.contrib import admin

from .models import Notification, NotificationType


# Summary: Класс `NotificationTypeAdmin` описывает сущность и связанную с ней логику.
@admin.register(NotificationType)
class NotificationTypeAdmin(admin.ModelAdmin):
    list_display = ('id', 'code', 'name')
    search_fields = ('code', 'name')


# Summary: Класс `NotificationAdmin` описывает сущность и связанную с ней логику.
@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'type', 'is_read', 'created_at')
    list_filter = ('type', 'is_read')
    search_fields = ('user__username', 'user__email', 'type__code')
