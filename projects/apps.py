from django.apps import AppConfig


# Summary: Класс `ProjectsConfig` описывает сущность и связанную с ней логику.
class ProjectsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'projects'

    # Summary: Функция `ready` реализует сценарий: ready.
    def ready(self):
        from . import signals  # noqa: F401
