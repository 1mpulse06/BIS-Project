from django.contrib import admin
from django.urls import path


class UmsAdminSite(admin.AdminSite):
    site_header = "University Management System"
    site_title = "UMS Admin"
    index_title = "Панель управления"

    def index(self, request, extra_context=None):
        from .dashboard import build_context  # импорт здесь: модели ещё не загружены при старте

        # главная страница = дашборд + обычный список таблиц
        context = {**build_context(request.user), **(extra_context or {})}
        return super().index(request, context)

    def get_urls(self):
        from . import analytics

        # admin_view: пускает только вошедших сотрудников (is_staff), остальных — на страницу входа
        custom = [
            path("analytics/", self.admin_view(lambda r: analytics.analytics_page(r, self)), name="analytics"),
            path("analytics/data/", self.admin_view(analytics.analytics_data), name="analytics_data"),
            path("analytics/options/", self.admin_view(analytics.analytics_options), name="analytics_options"),
        ]
        return custom + super().get_urls()
