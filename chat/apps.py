from django.apps import AppConfig


# Summary: Класс `ChatConfig` описывает сущность и связанную с ней логику.
class ChatConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'chat'
