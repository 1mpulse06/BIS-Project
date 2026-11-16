from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase

from .models import Course, Enrollment, LogRecord, User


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
        for url in ["/admin/", "/admin/stats/", "/admin/ums/user/add/", "/admin/ums/logrecord/"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_manager_has_limited_access(self):
        self.login("manager", "manager123")
        for url in ["/admin/", "/admin/stats/", "/admin/ums/course/", "/admin/ums/request/"]:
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
