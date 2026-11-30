from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("ums.api.urls")),
    path("i18n/", include("django.conf.urls.i18n")),  # смена языка (set_language)
    path("", RedirectView.as_view(url="/admin/", permanent=False)),
]
