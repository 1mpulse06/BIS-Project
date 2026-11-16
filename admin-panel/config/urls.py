from django.contrib import admin
from django.urls import path
from django.views.generic import RedirectView

from ums.views import stats

urlpatterns = [
    path("admin/stats/", stats, name="ums-stats"),
    path("admin/", admin.site.urls),
    path("", RedirectView.as_view(url="/admin/", permanent=False)),
]
