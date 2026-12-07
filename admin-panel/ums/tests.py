from datetime import timedelta

from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.authtoken.models import Token

from .models import Attendance, Course, Enrollment, LogRecord, Message, Request, Session, User


class RoleAccessTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def login(self, username, password):
        self.client.login(username=username, password=password)

    def test_roles_get_correct_rights(self):
        admin = User.objects.get(username="admin")
        manager = User.objects.get(username="manager")
        student = User.objects.get(username="student1")
        self.assertTrue(admin.is_staff and admin.is_superuser)
        self.assertTrue(manager.is_staff and not manager.is_superuser)
        self.assertTrue(manager.groups.filter(name="Managers").exists())
        self.assertFalse(student.is_staff)

    def test_admin_sees_everything(self):
        self.login("admin", "admin123")
        for url in ["/admin/", "/admin/ums/user/add/", "/admin/ums/logrecord/"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_manager_has_limited_access(self):
        self.login("manager", "manager123")
        for url in ["/admin/", "/admin/ums/course/", "/admin/ums/request/"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)
        for url in ["/admin/ums/user/add/", "/admin/ums/logrecord/"]:
            self.assertEqual(self.client.get(url).status_code, 403, url)

    def test_student_cannot_open_panel(self):
        self.login("student1", "stud123")
        self.assertEqual(self.client.get("/admin/").status_code, 302)

    def test_failed_login_is_logged(self):
        self.client.login(username="admin", password="wrong")
        self.assertTrue(LogRecord.objects.filter(action__contains="Неудачная попытка входа").exists())

    def test_changing_role_updates_rights(self):
        user = User.objects.get(username="teacher1")
        user.role = User.Role.MANAGER
        user.save()
        user.refresh_from_db()
        self.assertTrue(user.is_staff)
        self.assertTrue(user.groups.filter(name="Managers").exists())


class AdminFeatureTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def post_action(self, url, action, ids):
        return self.client.post(url, {"action": action, "_selected_action": ids})

    def test_account_locked_after_5_failed_logins(self):
        for _ in range(5):
            self.client.login(username="student1", password="wrong")
        self.assertFalse(User.objects.get(username="student1").is_active)

    def test_csv_export(self):
        self.client.login(username="admin", password="admin123")
        ids = list(User.objects.values_list("pk", flat=True))
        response = self.post_action("/admin/ums/user/", "export_csv", ids)
        self.assertEqual(response["Content-Type"], "text/csv; charset=utf-8")
        content = response.content.decode("utf-8-sig")
        self.assertIn("admin", content)
        self.assertNotIn("pbkdf2", content)  # хеши паролей не выгружаются

    def test_reset_password(self):
        self.client.login(username="admin", password="admin123")
        student = User.objects.get(username="student1")
        self.post_action("/admin/ums/user/", "reset_password", [student.pk])
        student.refresh_from_db()
        self.assertFalse(student.check_password("stud123"))

    def test_manager_cannot_block_users(self):
        self.client.login(username="manager", password="manager123")
        student = User.objects.get(username="student1")
        self.post_action("/admin/ums/user/", "block_users", [student.pk])
        student.refresh_from_db()
        self.assertTrue(student.is_active)

    def test_approving_request_notifies_sender(self):
        self.client.login(username="manager", password="manager123")
        req = Request.objects.filter(status=Request.Status.PENDING).first()
        self.post_action("/admin/ums/request/", "approve", [req.pk])
        req.refresh_from_db()
        self.assertEqual(req.status, Request.Status.APPROVED)
        self.assertTrue(Message.objects.filter(receiver=req.sender, text__contains="одобрена").exists())

    def test_course_filters(self):
        self.client.login(username="admin", password="admin123")
        Course.objects.create(name="No teacher")
        response = self.client.get("/admin/ums/course/?has_teacher=no")
        self.assertContains(response, "No teacher")
        self.assertEqual(self.client.get("/admin/ums/course/?places=free").status_code, 200)
        self.assertEqual(self.client.get("/admin/ums/user/?gpa_range=high").status_code, 200)

    def test_dashboard_on_home_page(self):
        self.client.login(username="admin", password="admin123")
        response = self.client.get("/admin/")
        self.assertContains(response, "Требует внимания")
        self.assertContains(response, "Журнал действий")
        self.assertNotContains(response, "Распределение GPA")  # графики с главной убраны
        self.assertEqual(len(response.context["cards"]), 4)

    def test_manager_dashboard_hides_log(self):
        self.client.login(username="manager", password="manager123")
        response = self.client.get("/admin/")
        self.assertContains(response, "Заявки на рассмотрении")
        self.assertNotContains(response, "Весь журнал")

    def test_dashboard_alerts_and_links(self):
        self.client.login(username="admin", password="admin123")
        response = self.client.get("/admin/")
        self.assertContains(response, "Требует внимания")
        alerts = response.context["alerts"]
        self.assertTrue(any("3+ долга" in text for text, _, _ in alerts))
        for text, count, url in alerts:  # каждая ссылка открывает рабочую страницу
            self.assertGreater(count, 0)
            if not url.startswith("#"):
                self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_dashboard_attendance(self):
        from .dashboard import LOW_ATTENDANCE
        self.client.login(username="admin", password="admin123")
        response = self.client.get("/admin/")
        self.assertContains(response, "Посещаемость ниже")
        attendance = response.context["attendance"]
        self.assertIsNotNone(attendance["total"])
        self.assertTrue(all(s["percent"] < LOW_ATTENDANCE for s in attendance["low"]))

    def test_manager_sees_attendance_but_not_library_alert(self):
        self.client.login(username="manager", password="manager123")
        response = self.client.get("/admin/")
        self.assertContains(response, "Посещаемость")
        self.assertNotIn("Просроченные книги в библиотеке", [t for t, _, _ in response.context["alerts"]])

    def test_language_switch(self):
        self.client.login(username="admin", password="admin123")
        self.assertContains(self.client.get("/admin/"), "Требует внимания")  # по умолчанию русский
        self.client.post("/i18n/setlang/", {"language": "en", "next": "/admin/"})
        response = self.client.get("/admin/")
        self.assertContains(response, "Needs attention")
        self.assertContains(self.client.get("/admin/analytics/"), "Top students (top 10 by GPA)")
        self.client.post("/i18n/setlang/", {"language": "ru", "next": "/admin/"})
        self.assertContains(self.client.get("/admin/"), "Требует внимания")

    def test_student_page_shows_courses(self):
        self.client.login(username="admin", password="admin123")
        student = User.objects.get(username="student2")
        response = self.client.get(f"/admin/ums/user/{student.pk}/change/")
        self.assertContains(response, "Курсы студента")
        self.assertContains(response, "из 21 кредитов")


class AnalyticsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def data(self, query=""):
        return self.client.get(f"/admin/analytics/data/{query}").json()

    def test_page_and_api_for_admin(self):
        self.client.login(username="admin", password="admin123")
        self.assertContains(self.client.get("/admin/analytics/"), "Лучшие студенты")
        self.assertIn("FIT", [s["value"] for s in self.client.get("/admin/analytics/options/").json()["schools"]])
        total = self.data()["summary"]["students"]
        self.assertEqual(total, User.objects.filter(role=User.Role.STUDENT).count())

    def test_filters_narrow_results(self):
        self.client.login(username="admin", password="admin123")
        everyone = self.data()["summary"]["students"]
        high = self.data("?gpa=high")
        self.assertLess(high["summary"]["students"], everyone)
        self.assertTrue(all(s["gpa"] >= 3.0 for s in high["top_students"]))
        year2 = self.data("?year=2")["summary"]["students"]
        self.assertEqual(year2, User.objects.filter(role=User.Role.STUDENT, year_of_study=2).count())

    def test_course_filter_counts_only_that_course(self):
        self.client.login(username="admin", password="admin123")
        course = Course.objects.get(name="Information Security")
        d = self.data(f"?course={course.pk}")
        self.assertEqual(d["summary"]["enrollments"], course.enrollments.count())
        self.assertEqual([c["name"] for c in d["courses"]], ["Information Security"])

    def test_bad_filter_values_are_ignored(self):
        self.client.login(username="admin", password="admin123")
        d = self.data("?school=HACK&year=abc&gpa=<script>")
        self.assertEqual(d["filters"], {})

    def test_manager_allowed_student_not(self):
        self.client.login(username="manager", password="manager123")
        self.assertEqual(self.client.get("/admin/analytics/data/").status_code, 200)
        self.client.logout()
        self.client.login(username="student1", password="stud123")
        self.assertEqual(self.client.get("/admin/analytics/data/").status_code, 302)

    def test_analytics_section_in_menu(self):
        self.client.login(username="admin", password="admin123")
        response = self.client.get("/admin/")
        section = next(app for app in response.context["app_list"] if app["name"] == "Аналитика")
        for model in section["models"]:  # каждая ссылка раздела открывается
            self.assertEqual(self.client.get(model["admin_url"]).status_code, 200, model["admin_url"])
        self.assertContains(self.client.get("/admin/ums/"), "Курсы")  # страница одного приложения не ломается

    def test_debt_filter(self):
        self.client.login(username="admin", password="admin123")
        debtor = User.objects.get(username="student42")  # в демо-данных у него 3 заваленных курса
        self.assertEqual(debtor.failed_courses, 3)

        blocked = self.data("?debt=blocked")
        self.assertEqual(blocked["summary"]["students"], 1)
        self.assertEqual([s["id"] for s in blocked["top_students"]], [debtor.pk])

        groups = {g["label"]: g["value"] for g in self.data()["debt"]}
        self.assertEqual(sum(groups.values()), User.objects.filter(role=User.Role.STUDENT).count())
        no_debt = self.data("?debt=none")["summary"]
        self.assertEqual(no_debt["failed"], 0)  # у студентов без долгов нет заваленных курсов

        response = self.client.get("/admin/ums/user/?debt=blocked")
        self.assertContains(response, "student42")
        self.assertNotContains(response, "student1<")

    def test_enrollment_result_filter(self):
        self.client.login(username="admin", password="admin123")
        for value in ("passed", "failed", "progress"):
            self.assertEqual(self.client.get(f"/admin/ums/enrollment/?result={value}").status_code, 200)
        for value in ("none", "partial", "full"):
            self.assertEqual(self.client.get(f"/admin/ums/user/?load={value}").status_code, 200)


class TokenTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def api_login(self):
        response = self.client.post("/api/auth/login", {"username": "student1", "password": "stud123"})
        return response.json()["token"]

    def me(self, key):
        return self.client.get("/api/me", HTTP_AUTHORIZATION=f"Bearer {key}").status_code

    def make_old(self, key):
        Token.objects.filter(key=key).update(created=timezone.now() - timedelta(days=8))

    def test_token_issued_logged_and_works(self):
        key = self.api_login()
        self.assertEqual(self.me(key), 200)
        self.assertTrue(LogRecord.objects.filter(action="Выдан токен: student1").exists())

    def test_expired_token_is_rejected_and_replaced(self):
        key = self.api_login()
        self.make_old(key)
        self.assertEqual(self.me(key), 401)
        self.assertFalse(Token.objects.filter(key=key).exists())
        key = self.api_login()
        self.make_old(key)
        self.assertNotEqual(self.api_login(), key)  # при входе просроченный заменяется новым

    def test_admin_sees_masked_key_and_revokes(self):
        key = self.api_login()
        student = User.objects.get(username="student1")
        self.client.login(username="admin", password="admin123")
        page = self.client.get("/admin/authtoken/tokenproxy/")
        self.assertContains(page, key[-4:])
        self.assertNotContains(page, key)
        self.client.post("/admin/authtoken/tokenproxy/", {"action": "revoke_tokens", "_selected_action": [student.pk]})
        self.assertFalse(Token.objects.filter(user=student).exists())
        self.assertEqual(self.me(key), 401)

    def test_blocking_user_removes_token(self):
        self.api_login()
        student = User.objects.get(username="student1")
        self.client.login(username="admin", password="admin123")
        self.client.post("/admin/ums/user/", {"action": "block_users", "_selected_action": [student.pk]})
        self.assertFalse(Token.objects.filter(user=student).exists())

    def test_manager_cannot_open_tokens(self):
        self.client.login(username="manager", password="manager123")
        self.assertEqual(self.client.get("/admin/authtoken/tokenproxy/").status_code, 403)


class PortalSharedDatabaseTests(TestCase):
    """The Angular portal can work with the admin panel's database through its JSON API."""

    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def auth(self):
        key = self.client.post("/api/auth/login", {"username": "student1", "password": "stud123"}).json()["token"]
        return {"HTTP_AUTHORIZATION": f"Bearer {key}"}

    def test_registration_list_and_preview(self):
        headers = self.auth()
        courses = self.client.get("/api/registration", **headers).json()["courses"]
        self.assertIn("lectureDays", courses[0])
        student = User.objects.get(username="student1")
        free = Course.objects.exclude(enrollments__student=student).filter(sessions__isnull=False).first()
        data = self.client.post("/api/registration/preview", {"code": free.code or free.name}, **headers).json()
        self.assertEqual(data["course"]["title"], free.name)
        self.assertTrue(any(s["status"] != "EXISTING" for s in data["sessions"]))

    def test_search_courses_books_and_people(self):
        headers = self.auth()
        data = self.client.get("/api/search?q=OOP", **headers).json()
        self.assertTrue(any(c["title"] == "OOP" for c in data["courses"]))
        self.assertTrue(self.client.get("/api/search?q=clean", **headers).json()["books"])
        self.assertTrue(self.client.get("/api/search?q=student1", **headers).json()["people"])
        self.assertEqual(self.client.get("/api/search?q=a", **headers).json()["courses"], [])  # too short
        self.assertEqual(self.client.get("/api/search?q=%25%25", **headers).json()["people"], [])  # "%" is not a wildcard
        self.assertEqual(self.client.get("/api/search?q=OOP").status_code, 401)

    def test_news_and_requests(self):
        headers = self.auth()
        self.assertTrue(self.client.get("/api/news", **headers).json()["news"])
        before = len(self.client.get("/api/requests", **headers).json()["requests"])
        response = self.client.post("/api/requests", {"content": "Please give me a certificate"}, **headers)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(len(response.json()["requests"]), before + 1)
        self.assertEqual(response.json()["requests"][0]["status"], "PENDING")
        self.assertEqual(self.client.post("/api/requests", {"content": "a"}, **headers).status_code, 400)
        self.assertEqual(self.client.get("/api/news").status_code, 401)

    def test_revoked_token_logs_portal_out(self):
        headers = self.auth()
        self.assertEqual(self.client.get("/api/schedule", **headers).status_code, 200)
        Token.objects.filter(user__username="student1").delete()
        self.assertEqual(self.client.get("/api/schedule", **headers).status_code, 401)


class PortalRuleTests(TestCase):
    """The portal API must enforce the rules itself, not only through disabled buttons."""

    def setUp(self):
        self.student = User.objects.create_user("s", password="x", role=User.Role.STUDENT)
        self.teacher = User.objects.create_user("t", password="x", role=User.Role.TEACHER)

    def course(self, code, day=1, start="09:00", end="10:00"):
        course = Course.objects.create(name=code, code=code, credits=3, capacity=10)
        course.instructors.add(self.teacher)
        Session.objects.create(course=course, day_of_week=day, start_time=start, end_time=end, room="1")
        return course

    def post(self, user, path, data):
        token = Token.objects.get_or_create(user=user)[0]
        return self.client.post("/api/" + path, data, content_type="application/json",
                                HTTP_AUTHORIZATION=f"Bearer {token.key}")

    def test_debtor_sees_no_eligible_course(self):
        for number in range(3):
            Enrollment.objects.create(student=self.student, course=self.course(f"F{number}", day=number + 1),
                                      attestation1=0, attestation2=0, final_exam=0)
        self.course("NEW", day=5)
        token = Token.objects.create(user=self.student)
        rows = self.client.get("/api/registration", HTTP_AUTHORIZATION=f"Bearer {token.key}").json()["courses"]
        self.assertFalse([row for row in rows if row["eligible"]])

    def test_overlapping_course_is_rejected_by_server(self):
        Enrollment.objects.create(student=self.student, course=self.course("A"))
        self.course("B", start="09:30", end="10:30")
        self.course("C", start="10:00", end="11:00")
        self.assertEqual(self.post(self.student, "registration", {"code": "B"}).status_code, 409)
        self.assertEqual(self.post(self.student, "registration", {"code": "C"}).status_code, 200)

    def test_attendance_date_must_be_a_past_class_day(self):
        course = self.course("A")
        Enrollment.objects.create(student=self.student, course=course)
        today = timezone.localdate()
        monday = today - timedelta(days=today.weekday())

        def mark(date):
            return self.post(self.teacher, "attendance", {
                "sessionId": course.sessions.get().pk, "studentId": str(self.student.pk),
                "date": date.isoformat(), "status": "PRESENT"}).status_code

        self.assertEqual(mark(monday + timedelta(days=7)), 400)   # future Monday
        self.assertEqual(mark(monday - timedelta(days=6)), 400)   # past Tuesday
        self.assertEqual(mark(monday - timedelta(days=7)), 200)   # past Monday
        self.assertEqual(Attendance.objects.count(), 1)


class EnrollmentRulesTests(TestCase):
    def setUp(self):
        self.student = User.objects.create_user("s", password="x", role=User.Role.STUDENT)

    def enroll(self, course, **marks):
        e = Enrollment(student=self.student, course=course, **marks)
        e.full_clean()
        e.save()
        return e

    def test_credit_limit(self):
        self.enroll(Course.objects.create(name="A", credits=10))
        self.enroll(Course.objects.create(name="B", credits=10))
        with self.assertRaises(ValidationError):
            self.enroll(Course.objects.create(name="C", credits=5))

    def test_no_free_places(self):
        course = Course.objects.create(name="Small", capacity=0)
        with self.assertRaises(ValidationError):
            self.enroll(course)

    def test_three_failed_courses_block_registration(self):
        for i in range(3):
            self.enroll(Course.objects.create(name=f"F{i}", credits=1),
                        attestation1=5, attestation2=5, final_exam=5)
        with self.assertRaises(ValidationError):
            self.enroll(Course.objects.create(name="Next", credits=1))

    def test_grade_limits(self):
        with self.assertRaises(ValidationError):
            self.enroll(Course.objects.create(name="G"), attestation1=31)

    def test_only_students_can_enroll(self):
        teacher = User.objects.create_user("t", password="x", role=User.Role.TEACHER)
        with self.assertRaises(ValidationError):
            Enrollment(student=teacher, course=Course.objects.create(name="T")).full_clean()
