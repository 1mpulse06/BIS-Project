from django.contrib import admin
from django.urls import path, reverse


class UmsAdminSite(admin.AdminSite):
    site_header = "University Management System"
    site_title = "UMS Admin"
    index_title = "Панель управления"

    def index(self, request, extra_context=None):
        from .dashboard import build_context  # импорт здесь: модели ещё не загружены при старте

        # главная страница = дашборд + обычный список таблиц
        context = {**build_context(request.user), **(extra_context or {})}
        return super().index(request, context)

    def get_app_list(self, request, app_label=None):
        """Добавляет в список разделов (главная и боковое меню) отдельный раздел «Аналитика»."""
        app_list = super().get_app_list(request, app_label)
        if app_label is None and request.user.has_perm("ums.view_user"):
            app_list.append(self.analytics_section())
        return app_list

    @staticmethod
    def analytics_section():
        url = reverse("admin:analytics")
        links = [
            ("Аналитика студентов", url),
            ("Задолженности", url + "?debt=some"),
            ("Запись закрыта (3+ долга)", url + "?debt=blocked"),
            ("Зона риска (GPA ниже 2.0)", url + "?gpa=low"),
            ("Отличники (GPA 3.0+)", url + "?gpa=high"),
        ]
        return {
            "name": "Аналитика",
            "app_label": "analytics",
            "app_url": url,
            "has_module_perms": True,
            "models": [
                {"name": name, "object_name": f"analytics{i}", "admin_url": link,
                 "add_url": None, "view_only": True, "perms": {"view": True}}
                for i, (name, link) in enumerate(links)
            ],
        }

    def get_urls(self):
        from . import analytics

        # admin_view: пускает только вошедших сотрудников (is_staff), остальных — на страницу входа
        custom = [
            path("analytics/", self.admin_view(lambda r: analytics.analytics_page(r, self)), name="analytics"),
            path("analytics/data/", self.admin_view(analytics.analytics_data), name="analytics_data"),
            path("analytics/options/", self.admin_view(analytics.analytics_options), name="analytics_options"),
        ]
        return custom + super().get_urls()
