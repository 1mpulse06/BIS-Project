from django.apps import AppConfig
from django.contrib.admin import apps as admin_apps
from django.utils.translation import gettext_lazy as _


class UmsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "ums"
    verbose_name = _("Университет")

    def ready(self):
        from . import signals  # noqa: F401  подключаем обработчики сигналов


class UmsAdminConfig(admin_apps.AdminConfig):
    default = False  # подключается в settings.py вместо django.contrib.admin
    default_site = "ums.sites.UmsAdminSite"
