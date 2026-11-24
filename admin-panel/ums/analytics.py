"""Аналитика с фильтрами: backend (JSON API) для страницы /admin/analytics/."""
from django.core.exceptions import PermissionDenied
from django.db.models import Avg, Count, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.http import JsonResponse
from django.template.response import TemplateResponse

from .dashboard import GPA_BUCKETS
from .models import PASSING_SCORE, Course, Enrollment, User

# Параметры фильтра из адресной строки: ?school=FIT&major=...&year=2&course=5&gpa=high
GPA_RANGES = {"low": (0, 2.0), "mid": (2.0, 3.0), "high": (3.0, 4.01)}


def check_access(request):
    """Страница доступна админу и менеджеру (право просмотра пользователей)."""
    if not request.user.has_perm("ums.view_user"):
        raise PermissionDenied


def parse_filters(params):
    """Берём только известные параметры и проверяем их, лишнее игнорируем."""
    filters = {}
    if params.get("school") in User.School.values:
        filters["school"] = params["school"]
    if params.get("major"):
        filters["major"] = params["major"][:50]
    if params.get("year", "").isdigit():
        filters["year"] = int(params["year"])
    if params.get("course", "").isdigit():
        filters["course"] = int(params["course"])
    if params.get("gpa") in GPA_RANGES:
        filters["gpa"] = params["gpa"]
    return filters


def filtered_students(filters):
    students = User.objects.filter(role=User.Role.STUDENT)
    if "school" in filters:
        students = students.filter(school=filters["school"])
    if "major" in filters:
        students = students.filter(major=filters["major"])
    if "year" in filters:
        students = students.filter(year_of_study=filters["year"])
    if "course" in filters:
        students = students.filter(enrollments__course_id=filters["course"])
    if "gpa" in filters:
        low, high = GPA_RANGES[filters["gpa"]]
        students = students.filter(gpa__gte=low, gpa__lt=high)
    return students.distinct()


def with_total(enrollments):
    """Добавляет к записям сумму баллов (пустые оценки считаются как 0)."""
    return enrollments.annotate(
        score=Coalesce("attestation1", Value(0)) + Coalesce("attestation2", Value(0))
        + Coalesce("final_exam", Value(0))
    )


def rows(queryset, field, labels=None):
    """Группировка «значение → количество» для диаграммы."""
    data = queryset.exclude(**{f"{field}__isnull": True}).values_list(field).annotate(n=Count("id")).order_by("-n")
    return [{"label": (labels or {}).get(value, str(value)), "value": n} for value, n in data]


def as_float(value):
    return round(float(value), 2) if value is not None else None


def analytics_data(request):
    """GET /admin/analytics/data/ — цифры для дашборда с учётом фильтров (JSON)."""
    check_access(request)
    filters = parse_filters(request.GET)
    students = filtered_students(filters)
    ids = list(students.values_list("id", flat=True))
    base = User.objects.filter(id__in=ids)  # без JOIN-ов, чтобы группировки считались правильно

    enrollments = with_total(Enrollment.objects.filter(student_id__in=ids))
    if "course" in filters:
        enrollments = enrollments.filter(course_id=filters["course"])
    graded = enrollments.filter(final_exam__isnull=False)

    courses = (
        enrollments.values("course_id", "course__name", "course__capacity")
        .annotate(n=Count("id"), avg=Avg("score", filter=Q(final_exam__isnull=False)),
                  failed=Count("id", filter=Q(final_exam__isnull=False, score__lt=PASSING_SCORE)))
        .order_by("-n")
    )

    top = (
        base.annotate(credits=Coalesce(Sum("enrollments__course__credits"), Value(0)))
        .exclude(gpa__isnull=True).order_by("-gpa", "last_name")[:10]
    )

    return JsonResponse({
        "filters": filters,
        "summary": {
            "students": len(ids),
            "avg_gpa": as_float(base.aggregate(v=Avg("gpa"))["v"]),
            "enrollments": enrollments.count(),
            "passed": graded.filter(score__gte=PASSING_SCORE).count(),
            "failed": graded.filter(score__lt=PASSING_SCORE).count(),
            "in_progress": enrollments.filter(final_exam__isnull=True).count(),
            "avg_score": as_float(graded.aggregate(v=Avg("score"))["v"]),
            "at_risk": base.filter(gpa__lt=2.0).count(),
        },
        "schools": rows(base, "school", dict(User.School.choices)),
        "majors": rows(base.exclude(major=""), "major"),
        "years": sorted(rows(base, "year_of_study"), key=lambda r: r["label"]),
        "gpa": [{"label": label, "value": base.filter(gpa__gte=low, gpa__lt=high).count()}
                for low, high, label in GPA_BUCKETS],
        "courses": [{"id": c["course_id"], "name": c["course__name"], "students": c["n"],
                     "capacity": c["course__capacity"], "avg_score": as_float(c["avg"]), "failed": c["failed"]}
                    for c in courses],
        "top_students": [{"id": s.id, "name": s.get_full_name() or s.username, "major": s.major,
                          "year": s.year_of_study, "gpa": as_float(s.gpa), "credits": s.credits} for s in top],
    })


def analytics_options(request):
    """GET /admin/analytics/options/ — варианты для выпадающих списков фильтра."""
    check_access(request)
    students = User.objects.filter(role=User.Role.STUDENT)
    return JsonResponse({
        "schools": [{"value": v, "label": l} for v, l in User.School.choices],
        "majors": sorted(set(students.exclude(major="").values_list("major", flat=True))),
        "years": sorted(set(students.exclude(year_of_study__isnull=True).values_list("year_of_study", flat=True))),
        "courses": [{"value": c.id, "label": c.name} for c in Course.objects.order_by("name")],
        "gpa": [{"value": "low", "label": "ниже 2.0"}, {"value": "mid", "label": "2.0 – 3.0"},
                {"value": "high", "label": "3.0 и выше"}],
    })


def analytics_page(request, admin_site):
    """Страница с фильтрами и графиками; данные она подгружает из analytics_data."""
    check_access(request)
    context = {**admin_site.each_context(request), "title": "Аналитика"}
    return TemplateResponse(request, "admin/analytics.html", context)
