from django.contrib import admin
from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Avg, Count
from django.shortcuts import render

from .models import Course, Enrollment, LogRecord, News, Request, User


@staff_member_required
def stats(request):
    """Сводка по системе для админа и менеджера."""
    roles = dict(User.objects.values_list("role").annotate(n=Count("id")))
    role_rows = [(label, roles.get(value, 0)) for value, label in User.Role.choices]

    courses = Course.objects.annotate(n=Count("enrollments")).order_by("-n")
    context = {
        **admin.site.each_context(request),
        "title": "Статистика системы",
        "users_total": User.objects.count(),
        "users_blocked": User.objects.filter(is_active=False).count(),
        "role_rows": role_rows,
        "courses_total": courses.count(),
        "enrollments_total": Enrollment.objects.count(),
        "avg_gpa": User.objects.filter(role=User.Role.STUDENT).aggregate(v=Avg("gpa"))["v"],
        "requests_pending": Request.objects.filter(status=Request.Status.PENDING).count(),
        "news_total": News.objects.count(),
        "top_courses": courses[:5],
        "full_courses": [c for c in courses if c.n >= c.capacity],
        "recent_logs": LogRecord.objects.select_related("user")[:10],
    }
    return render(request, "ums/stats.html", context)
