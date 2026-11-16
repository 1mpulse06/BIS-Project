from django.apps import AppConfig


class UmsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "ums"
    verbose_name = "Университет"

    def ready(self):
        from . import signals  # noqa: F401  подключаем обработчики сигналов
