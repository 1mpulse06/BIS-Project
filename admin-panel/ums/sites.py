from django.contrib import admin


class UmsAdminSite(admin.AdminSite):
    site_header = "University Management System"
    site_title = "UMS Admin"
    index_title = "Панель управления"

    def index(self, request, extra_context=None):
        from .dashboard import build_context  # импорт здесь: модели ещё не загружены при старте

        # главная страница = дашборд + обычный список таблиц
        context = {**build_context(request.user), **(extra_context or {})}
        return super().index(request, context)
