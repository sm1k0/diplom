from django.contrib import admin

from .models import ActivityLog


# Summary: Класс `ActivityLogAdmin` описывает сущность и связанную с ней логику.
@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):
    list_display = ('id', 'workspace', 'project', 'actor', 'entity_type', 'action', 'created_at')
    list_filter = ('workspace', 'project', 'entity_type', 'action')
    search_fields = ('actor__username', 'entity_type', 'action')
