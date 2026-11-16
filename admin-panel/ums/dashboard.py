from datetime import timedelta

from django.db.models import Avg, Count
from django.db.models.functions import TruncDate
from django.utils import timezone

from .models import Course, Enrollment, LogRecord, News, Request, User

GPA_BUCKETS = [(0, 2.0, "< 2.0"), (2.0, 2.5, "2.0–2.5"), (2.5, 3.0, "2.5–3.0"), (3.0, 3.5, "3.0–3.5"), (3.5, 4.01, "3.5–4.0")]


def bars(rows):
    """[(label, value)] → [(label, value, ширина в %)] для CSS-диаграммы."""
    top = max((value for _, value in rows), default=0) or 1
    return [(label, value, round(value * 100 / top)) for label, value in rows]


def build_context(user):
    """Данные для дашборда на главной странице панели."""
    students = User.objects.filter(role=User.Role.STUDENT)

    majors = students.exclude(major="").values_list("major").annotate(n=Count("id")).order_by("-n")

    gpa_rows = [(label, students.filter(gpa__gte=low, gpa__lt=high).count()) for low, high, label in GPA_BUCKETS]

    courses = Course.objects.annotate(n=Count("enrollments")).order_by("-n")
    fill = sorted(
        ((c.name, c.n, c.capacity, min(100, round(c.n * 100 / c.capacity)) if c.capacity else 100) for c in courses),
        key=lambda row: row[3], reverse=True,
    )[:8]  # самые заполненные сверху

    today = timezone.localdate()
    week_ago = today - timedelta(days=6)
    per_day = dict(
        LogRecord.objects.filter(timestamp__date__gte=week_ago)
        .annotate(day=TruncDate("timestamp")).values_list("day").annotate(n=Count("id"))
    )
    activity = bars([((week_ago + timedelta(days=i)).strftime("%d.%m"), per_day.get(week_ago + timedelta(days=i), 0))
                     for i in range(7)])

    return {
        "cards": [
            ("Студентов", students.count(), "ums_user_changelist", "?role__exact=STUDENT", "blue"),
            ("Преподавателей", User.objects.filter(role=User.Role.TEACHER).count(), "ums_user_changelist",
             "?role__exact=TEACHER", "teal"),
            ("Курсов", courses.count(), "ums_course_changelist", "", "green"),
            ("Записей на курсы", Enrollment.objects.count(), "ums_enrollment_changelist", "", "purple"),
            ("Заявок ждут решения", Request.objects.filter(status=Request.Status.PENDING).count(),
             "ums_request_changelist", "?status__exact=PENDING", "orange"),
            ("Заблокировано", User.objects.filter(is_active=False).count(), "ums_user_changelist",
             "?is_active__exact=0", "red"),
        ],
        "avg_gpa": students.aggregate(v=Avg("gpa"))["v"],
        "news_total": News.objects.count(),
        "majors": bars(list(majors)),
        "gpa_chart": bars(gpa_rows),
        "course_fill": fill,
        "activity": activity,
        "pending_requests": Request.objects.filter(status=Request.Status.PENDING).select_related("sender")[:5],
        "recent_logs": LogRecord.objects.select_related("user")[:8] if user.has_perm("ums.view_logrecord") else None,
    }
