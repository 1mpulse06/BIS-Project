"""Аналитика с фильтрами: backend (JSON API) для страницы /admin/analytics/."""
from django.core.exceptions import PermissionDenied
from django.db.models import Avg, Count, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.http import JsonResponse
from django.template.response import TemplateResponse
from django.utils.text import format_lazy
from django.utils.translation import gettext_lazy as _

from .dashboard import GPA_BUCKETS
from .models import MAX_FAILED_COURSES, PASSING_SCORE, Course, Enrollment, User

# Параметры фильтра из адресной строки: ?school=FIT&major=...&year=2&course=5&gpa=high
GPA_RANGES = {"low": (0, 2.0), "mid": (2.0, 3.0), "high": (3.0, 4.01)}

# Задолженности: сколько курсов студент завалил (итог < 50 после финала)
DEBT_CHOICES = [
    ("none", _("без долгов")),
    ("some", format_lazy(_("есть долги (1–{})"), MAX_FAILED_COURSES - 1)),
    ("blocked", format_lazy(_("запись закрыта ({}+)"), MAX_FAILED_COURSES)),
]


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
    if params.get("debt") in dict(DEBT_CHOICES):
        filters["debt"] = params["debt"]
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
    if "debt" in filters:
        students = filter_by_debt(students, filters["debt"])
    return students.distinct()


def with_total(enrollments):
    """Добавляет к записям сумму баллов (пустые оценки считаются как 0)."""
    return enrollments.annotate(
        score=Coalesce("attestation1", Value(0)) + Coalesce("attestation2", Value(0))
        + Coalesce("final_exam", Value(0))
    )


def failed_counts():
    """{id студента: сколько курсов он завалил} — только для тех, у кого есть долги."""
    failed = with_total(Enrollment.objects.filter(final_exam__isnull=False)).filter(score__lt=PASSING_SCORE)
    return dict(failed.values_list("student_id").annotate(n=Count("id")))


def filter_by_debt(students, value):
    """Фильтр «Задолженности»: none / some / blocked. Общий для списка пользователей и аналитики."""
    counts = failed_counts()
    if value == "none":
        return students.exclude(id__in=list(counts))
    if value == "some":
        return students.filter(id__in=[i for i, n in counts.items() if n < MAX_FAILED_COURSES])
    if value == "blocked":
        return students.filter(id__in=[i for i, n in counts.items() if n >= MAX_FAILED_COURSES])
    return students


def debt_groups(ids):
    """Сколько студентов из выборки в каждой группе задолженностей: {"none": .., "some": .., "blocked": ..}."""
    counts = failed_counts()
    groups = {"none": 0, "some": 0, "blocked": 0}
    for i in ids:
        n = counts.get(i, 0)
        groups["none" if n == 0 else "some" if n < MAX_FAILED_COURSES else "blocked"] += 1
    return groups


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

    debt = debt_groups(ids)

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
            "debtors": debt["some"] + debt["blocked"],
            "blocked": debt["blocked"],
        },
        "schools": rows(base, "school", dict(User.School.choices)),
        "majors": rows(base.exclude(major=""), "major"),
        "years": sorted(rows(base, "year_of_study"), key=lambda r: r["label"]),
        "debt": [{"label": label, "value": debt[key]} for key, label in DEBT_CHOICES],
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
        "gpa": [{"value": "low", "label": _("ниже 2.0")}, {"value": "mid", "label": "2.0 – 3.0"},
                {"value": "high", "label": _("3.0 и выше")}],
        "debt": [{"value": v, "label": l} for v, l in DEBT_CHOICES],
    })


def page_texts():
    """Тексты для JavaScript на странице — переводятся на сервере на язык пользователя."""
    keys = {
        "students": _("Студентов"), "avg_gpa": _("Средний GPA"), "enrollments": _("Записей на предметы"),
        "avg_score": _("Средний балл"), "passed": _("Сдали"), "failed": _("Не сдали"),
        "in_progress": _("Идёт обучение"), "at_risk": _("В зоне риска (GPA < 2)"), "debtors": _("Должников"),
        "blocked": _("Запись закрыта (3+ долга)"), "going": _("Идёт"), "no_data": _("Нет данных"),
        "filter": _("Фильтр"), "all_students": _("Показаны все студенты"), "loading": _("загрузка…"),
        "load_error": _("ошибка загрузки"), "year": _("курс"),
    }
    return {key: str(value) for key, value in keys.items()}


def analytics_page(request, admin_site):
    """Страница с фильтрами и графиками; данные она подгружает из analytics_data."""
    check_access(request)
    context = {**admin_site.each_context(request), "title": _("Аналитика"), "texts": page_texts()}
    return TemplateResponse(request, "admin/analytics.html", context)
