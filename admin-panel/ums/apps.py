from django.apps import AppConfig
from django.contrib.admin import apps as admin_apps


class UmsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "ums"
    verbose_name = "Университет"

    def ready(self):
        from . import signals  # noqa: F401  подключаем обработчики сигналов


class UmsAdminConfig(admin_apps.AdminConfig):
    default = False  # подключается в settings.py вместо django.contrib.admin
    default_site = "ums.sites.UmsAdminSite"
