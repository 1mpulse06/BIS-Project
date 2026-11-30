from datetime import timedelta

from django.db.models import Avg, Count, F, Q
from django.db.models.functions import TruncDate
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from .models import Attendance, Course, Enrollment, LibraryLoan, LogRecord, News, Request, User

LOW_ATTENDANCE = 70        # % посещаемости, ниже которого студент попадает в список
MIN_MARKS = 4              # сколько отметок нужно, чтобы считать процент
REQUEST_WAIT_DAYS = 3      # заявка «зависла», если ждёт дольше

GPA_BUCKETS = [(0, 2.0, "< 2.0"), (2.0, 2.5, "2.0–2.5"), (2.5, 3.0, "2.5–3.0"), (3.0, 3.5, "3.0–3.5"), (3.5, 4.01, "3.5–4.0")]


def bars(rows):
    """[(label, value)] → [(label, value, ширина в %)] для CSS-диаграммы."""
    top = max((value for _, value in rows), default=0) or 1
    return [(label, value, round(value * 100 / top)) for label, value in rows]


def alerts(user):
    """Блок «Требует внимания»: только проблемы, которые есть сейчас и которые пользователь может открыть."""
    from .analytics import debt_groups  # здесь, чтобы не было циклического импорта

    today = timezone.localdate()
    courses = Course.objects.annotate(n=Count("enrollments", distinct=True))
    students = list(User.objects.filter(role=User.Role.STUDENT).values_list("id", flat=True))
    waiting_day = today - timedelta(days=REQUEST_WAIT_DAYS)

    checks = [
        # (право, текст, количество, ссылка на отфильтрованный список)
        ("ums.view_course", _("Курсы без преподавателя"), Course.objects.filter(instructors__isnull=True).count(),
         reverse("admin:ums_course_changelist") + "?has_teacher=no"),
        ("ums.view_course", _("Курсы без свободных мест"), courses.filter(n__gte=F("capacity")).count(),
         reverse("admin:ums_course_changelist") + "?places=full"),
        ("ums.view_user", _("Студенты с закрытой записью (3+ долга)"), debt_groups(students)["blocked"],
         reverse("admin:ums_user_changelist") + "?debt=blocked"),
        ("ums.view_attendance", _("Студенты с посещаемостью ниже {}%").format(LOW_ATTENDANCE), len(low_attendance()),
         "#attendance"),
        ("ums.view_request", _("Заявки ждут решения больше {} дней").format(REQUEST_WAIT_DAYS),
         Request.objects.filter(status=Request.Status.PENDING, created_at__date__lt=waiting_day).count(),
         reverse("admin:ums_request_changelist") + f"?status__exact=PENDING&created_at__date__lt={waiting_day:%Y-%m-%d}"),
        ("ums.view_libraryloan", _("Просроченные книги в библиотеке"),
         LibraryLoan.objects.filter(returned_at__isnull=True, due_at__lt=today).count(),
         reverse("admin:ums_libraryloan_changelist") + f"?returned_at__isnull=True&due_at__lt={today:%Y-%m-%d}"),
    ]
    return [(text, count, url) for perm, text, count, url in checks if count and user.has_perm(perm)]


def attendance_percent(queryset):
    """% посещённых пар (опоздание считается как присутствие)."""
    totals = queryset.aggregate(all=Count("id"), absent=Count("id", filter=Q(status=Attendance.Status.ABSENT)))
    if not totals["all"]:
        return None
    return round((totals["all"] - totals["absent"]) * 100 / totals["all"])


def low_attendance():
    """Студенты, у которых посещаемость ниже порога (не меньше MIN_MARKS отметок)."""
    rows = (
        Attendance.objects.values("student_id", "student__first_name", "student__last_name", "student__username")
        .annotate(all=Count("id"), absent=Count("id", filter=Q(status=Attendance.Status.ABSENT)))
        .filter(all__gte=MIN_MARKS)
    )
    result = []
    for r in rows:
        percent = round((r["all"] - r["absent"]) * 100 / r["all"])
        if percent < LOW_ATTENDANCE:
            name = f'{r["student__first_name"]} {r["student__last_name"]}'.strip() or r["student__username"]
            result.append({"id": r["student_id"], "name": name, "percent": percent, "missed": r["absent"]})
    return sorted(result, key=lambda r: r["percent"])


def attendance_by_course():
    """[(предмет, % посещаемости)] — хуже всего сверху."""
    rows = (
        Attendance.objects.values("session__course__name")
        .annotate(all=Count("id"), absent=Count("id", filter=Q(status=Attendance.Status.ABSENT)))
    )
    data = [(r["session__course__name"], round((r["all"] - r["absent"]) * 100 / r["all"])) for r in rows]
    return sorted(data, key=lambda row: row[1])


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
            (_("Студентов"), students.count(), "ums_user_changelist", "?role__exact=STUDENT", "blue"),
            (_("Преподавателей"), User.objects.filter(role=User.Role.TEACHER).count(), "ums_user_changelist",
             "?role__exact=TEACHER", "teal"),
            (_("Курсов"), courses.count(), "ums_course_changelist", "", "green"),
            (_("Записей на курсы"), Enrollment.objects.count(), "ums_enrollment_changelist", "", "purple"),
            (_("Заявок ждут решения"), Request.objects.filter(status=Request.Status.PENDING).count(),
             "ums_request_changelist", "?status__exact=PENDING", "orange"),
            (_("Заблокировано"), User.objects.filter(is_active=False).count(), "ums_user_changelist",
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
        "alerts": alerts(user),
        "attendance": {
            "total": attendance_percent(Attendance.objects.all()),
            "by_course": attendance_by_course(),
            "low": low_attendance()[:8],
            "low_limit": LOW_ATTENDANCE,
        } if user.has_perm("ums.view_attendance") else None,
    }
