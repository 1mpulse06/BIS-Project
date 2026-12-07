"""Endpoints used by the Angular client.

Authentication: token in `Authorization: Bearer <token>` (see `auth.py`).
Errors are returned as `{"error": "..."}` with a meaningful HTTP status, which is the
shape the frontend already understands.
"""

from datetime import datetime

from django.contrib.auth import authenticate
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from ums.models import (
    MAX_CREDITS,
    MAX_FAILED_COURSES,
    Attendance,
    Course,
    Enrollment,
    LibraryBook,
    LibraryLoan,
    Message,
    News,
    Request,
    Session,
    Task,
    User,
)

from .. import tokens
from . import payloads as p


def error(message, code=status.HTTP_400_BAD_REQUEST):
    return Response({"error": message}, status=code)


def require_role(user, role):
    """Returns an error response when the role does not match, otherwise None."""
    if user.role != role:
        return error("This page is not available for your role", status.HTTP_403_FORBIDDEN)
    return None


def parse_date(value):
    return datetime.strptime(str(value), "%Y-%m-%d").date()


def overlaps(first, second):
    """Two classes of different courses that share a day and some time."""
    return (first.course_id != second.course_id and first.day_of_week == second.day_of_week
            and first.start_time < second.end_time and second.start_time < first.end_time)


def has_time_conflict(student, course):
    taken = Session.objects.filter(course__enrollments__student=student)
    return any(overlaps(new, old) for new in course.sessions.all() for old in taken)


def int_or_none(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


# ─── Authentication ───────────────────────────────────────

class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        username = str(request.data.get("username", "")).strip()
        password = str(request.data.get("password", ""))
        if not username or not password:
            return error("Username and password are required")

        # authenticate() also runs the failed-login signal, so brute-force lock still works.
        user = authenticate(request, username=username, password=password)
        if user is None:
            return error("Invalid username or password", status.HTTP_401_UNAUTHORIZED)

        token = tokens.issue(user)
        return Response({"token": token.key, "user": p.user_json(user)})


class LogoutView(APIView):
    def post(self, request):
        tokens.revoke([request.user], "выход", actor=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    def get(self, request):
        return Response(p.user_json(request.user))


# ─── Schedule ─────────────────────────────────────────────

class ScheduleView(APIView):
    def get(self, request):
        user = request.user
        return Response({
            "user": p.user_json(user),
            "courses": self.courses(user),
            "sessions": [p.session_json(s) for s in self.sessions(user)],
        })

    @staticmethod
    def courses(user):
        if user.role == User.Role.STUDENT:
            rows = []
            for enrollment in user.enrollments.select_related("course").prefetch_related("course__instructors"):
                row = p.enrollment_json(enrollment)
                rows.append({
                    "code": row["code"],
                    "title": row["title"],
                    "credits": row["credits"],
                    "instructor": p.instructors_of(enrollment.course),
                    "score": row["total"],
                    "grade": row["letter"],
                })
            return sorted(rows, key=lambda row: row["code"])

        if user.role == User.Role.TEACHER:
            courses = Course.objects.filter(instructors=user)
        else:
            courses = Course.objects.all()

        return [
            {
                "code": p.course_code(course),
                "title": course.name,
                "credits": course.credits,
                "instructor": p.instructors_of(course),
                "score": None,
                "grade": None,
            }
            for course in courses.prefetch_related("instructors").distinct()
        ]

    @staticmethod
    def sessions(user):
        sessions = Session.objects.select_related("course").prefetch_related("course__instructors")
        if user.role == User.Role.STUDENT:
            sessions = sessions.filter(course__enrollments__student=user)
        elif user.role == User.Role.TEACHER:
            sessions = sessions.filter(course__instructors=user)
        return sessions.distinct()


# ─── Registration ─────────────────────────────────────────

class RegistrationView(APIView):
    def get(self, request):
        denied = require_role(request.user, User.Role.STUDENT)
        if denied:
            return denied
        return Response(self.payload(request.user))

    def post(self, request):
        user = request.user
        denied = require_role(user, User.Role.STUDENT)
        if denied:
            return denied

        code = str(request.data.get("code", "")).strip()
        if not code:
            return error("Course code is required")

        with transaction.atomic():
            # select_for_update keeps the free-places check safe when two students
            # register for the last place at the same time.
            course = (
                Course.objects.select_for_update().filter(code=code).first()
                or Course.objects.select_for_update().filter(name=code).first()
            )
            if course is None:
                return error("Course not found")

            if Enrollment.objects.filter(student=user, course=course).exists():
                return error("Already registered", status.HTTP_409_CONFLICT)

            if course.target_major != "Any" and course.target_major != user.major:
                return error(f"Only for {course.target_major}", status.HTTP_409_CONFLICT)
            if course.target_year and course.target_year != user.year_of_study:
                return error(f"Only for year {course.target_year}", status.HTTP_409_CONFLICT)

            if has_time_conflict(user, course):
                return error("This course overlaps with your current schedule", status.HTTP_409_CONFLICT)

            enrollment = Enrollment(student=user, course=course)
            try:
                enrollment.full_clean()  # 21 credits, failed courses, free places
                enrollment.save()
            except ValidationError as exc:
                return error(" ".join(exc.messages), status.HTTP_409_CONFLICT)

        return Response(self.payload(user))

    @staticmethod
    def payload(user):
        enrolled_ids = set(user.enrollments.values_list("course_id", flat=True))
        credits = sum(e.course.credits for e in user.enrollments.select_related("course"))
        failed = sum(1 for e in user.enrollments.all() if e.is_failed)

        courses = []
        for course in Course.objects.prefetch_related("instructors", "sessions"):
            enrolled = course.pk in enrolled_ids
            if enrolled:
                reason = "Already registered"
            elif credits + course.credits > MAX_CREDITS:
                reason = f"Credit limit is {MAX_CREDITS}"
            elif failed >= MAX_FAILED_COURSES:
                reason = "Too many failed courses"
            elif course.target_major != "Any" and course.target_major != user.major:
                reason = f"Only for {course.target_major}"
            elif course.target_year and course.target_year != user.year_of_study:
                reason = f"Only for year {course.target_year}"
            elif course.free_places <= 0:
                reason = "No free places"
            else:
                reason = None

            courses.append({
                "code": p.course_code(course),
                "title": course.name,
                "credits": course.credits,
                "instructor": p.instructors_of(course),
                "targetMajor": course.target_major,
                "targetYear": course.target_year,
                "lectureDays": sorted({s.day_of_week for s in course.sessions.all() if s.kind == "LECTURE"}),
                "enrolled": enrolled,
                "eligible": reason is None,
                "reason": reason,
            })

        courses.sort(key=lambda row: row["code"])
        return {"credits": credits, "limit": MAX_CREDITS, "courses": courses}


class RegistrationPreviewView(APIView):
    """The student's week plus one candidate course (nothing is saved); overlapping classes are marked."""

    def post(self, request):
        user = request.user
        denied = require_role(user, User.Role.STUDENT)
        if denied:
            return denied

        code = str(request.data.get("code", "")).strip()
        course = Course.objects.filter(code=code).first() or Course.objects.filter(name=code).first()
        if not code or course is None:
            return error("Course not found", status.HTTP_404_NOT_FOUND)
        if Enrollment.objects.filter(student=user, course=course).exists():
            return error("Already registered", status.HTTP_409_CONFLICT)

        ids = set(user.enrollments.values_list("course_id", flat=True)) | {course.pk}
        sessions = list(
            course.sessions.model.objects.filter(course_id__in=ids)
            .select_related("course").prefetch_related("course__instructors")
            .order_by("day_of_week", "start_time")
        )
        items = [{**p.session_json(s), "status": "NEW" if s.course_id == course.pk else "EXISTING"} for s in sessions]

        conflicts = False
        for i, first in enumerate(sessions):
            for j in range(i + 1, len(sessions)):
                second = sessions[j]
                if overlaps(first, second):
                    items[i]["status"] = items[j]["status"] = "CONFLICT"
                    # Only an overlap with the candidate course stops its registration.
                    conflicts = conflicts or course.pk in (first.course_id, second.course_id)

        return Response({
            "course": {"code": p.course_code(course), "title": course.name},
            "sessions": items,
            "hasConflicts": conflicts,
        })


class SearchView(APIView):
    """One search over courses, library books and people (shared database mode of the portal)."""

    def get(self, request):
        words = str(request.query_params.get("q", "")).strip()[:100].split()
        if len("".join(words)) < 2:
            return Response({"courses": [], "books": [], "people": []})

        def matches(*fields):
            # Every word must match one of the fields. SQLite ignores case only for Latin letters,
            # so other spellings are tried too. The ORM escapes the value (no SQL injection).
            condition = Q()
            for word in words:
                any_field = Q()
                for field in fields:
                    for form in {word, word.lower(), word.title()}:
                        any_field |= Q(**{f"{field}__icontains": form})
                condition &= any_field
            return condition

        courses = Course.objects.filter(matches("code", "name")).prefetch_related("instructors").order_by("name")[:20]
        books = LibraryBook.objects.filter(matches("title", "author", "isbn")).order_by("title")[:20]
        people = User.objects.filter(matches("username", "first_name", "last_name"), is_active=True).order_by("last_name")[:20]
        return Response({
            "courses": [{"code": p.course_code(c), "title": c.name, "credits": c.credits,
                         "instructor": p.instructors_of(c)} for c in courses],
            "books": [{"title": b.title, "author": b.author, "isbn": b.isbn, "copies": b.copies,
                       "available": b.available} for b in books],
            "people": [{"username": u.username, "fullName": p.full_name(u), "role": u.role} for u in people],
        })


class NewsView(APIView):
    """Published news written in the admin panel."""

    def get(self, request):
        rows = News.objects.filter(is_published=True).select_related("author").order_by("-created_at")[:30]
        return Response({"news": [{
            "id": n.pk, "title": n.title, "content": n.content,
            "author": p.full_name(n.author) if n.author else "University",
            "createdAt": timezone.localtime(n.created_at).date().isoformat(),
        } for n in rows]})


class RequestsView(APIView):
    """A user's own requests; a manager approves them in the admin panel."""

    def get(self, request):
        return Response(self.payload(request.user))

    def post(self, request):
        content = str(request.data.get("content", "")).strip()
        if not 5 <= len(content) <= 500:
            return error("The request is too short" if len(content) < 5 else "The request is too long")
        Request.objects.create(sender=request.user, content=content)
        return Response(self.payload(request.user), status=status.HTTP_201_CREATED)

    @staticmethod
    def payload(user):
        rows = Request.objects.filter(sender=user).order_by("-created_at", "-pk")
        return {"requests": [{
            "id": r.pk, "content": r.content, "status": r.status,
            "createdAt": timezone.localtime(r.created_at).date().isoformat(),
        } for r in rows]}


# ─── Grades and transcript ────────────────────────────────

class GradesView(APIView):
    def get(self, request):
        user = request.user

        if user.role == User.Role.STUDENT:
            rows = [
                p.enrollment_json(enrollment)
                for enrollment in user.enrollments.select_related("course").order_by("course__code")
            ]
            return Response({"role": "STUDENT", "rows": rows})

        if user.role == User.Role.TEACHER:
            courses = Course.objects.filter(instructors=user).prefetch_related("instructors").distinct()
            payload = []
            for course in courses.order_by("code"):
                students = []
                for enrollment in course.enrollments.select_related("student").order_by("student__last_name"):
                    row = p.enrollment_json(enrollment)
                    students.append({
                        "id": str(enrollment.student_id),
                        "fullName": p.full_name(enrollment.student),
                        "att1": row["att1"],
                        "att2": row["att2"],
                        "finalScore": row["finalScore"],
                        "total": row["total"],
                        "letter": row["letter"],
                    })
                payload.append({"code": p.course_code(course), "title": course.name, "students": students})
            return Response({"role": "TEACHER", "courses": payload})

        return error("Grades are not available for your role", status.HTTP_403_FORBIDDEN)

    def post(self, request):
        user = request.user
        denied = require_role(user, User.Role.TEACHER)
        if denied:
            return denied

        code = str(request.data.get("code", "")).strip()
        student_id = int_or_none(str(request.data.get("studentId", "")).strip())
        course = (
            Course.objects.filter(instructors=user)
            .filter(Q(code=code) | Q(name=code))
            .first()
        )
        if course is None:
            return error("You do not teach this course", status.HTTP_403_FORBIDDEN)
        if student_id is None:
            return error("Course and student are required")

        enrollment = course.enrollments.filter(student_id=student_id).first()
        if enrollment is None:
            return error("Student is not registered to this course")

        att1 = int_or_none(request.data.get("att1"))
        att2 = int_or_none(request.data.get("att2"))
        final = int_or_none(request.data.get("finalScore"))
        if att1 is None or att2 is None or final is None:
            return error("All three marks are required")
        if not (0 <= att1 <= 30 and 0 <= att2 <= 30 and 0 <= final <= 40):
            return error("Attestations are 0-30 and the exam is 0-40")

        enrollment.attestation1, enrollment.attestation2, enrollment.final_exam = att1, att2, final
        enrollment.save(update_fields=["attestation1", "attestation2", "final_exam"])
        return Response({"ok": True})


class TranscriptView(APIView):
    def get(self, request):
        user = request.user
        denied = require_role(user, User.Role.STUDENT)
        if denied:
            return denied

        entries = []
        earned = 0
        graded_credits = 0
        point_sum = 0.0

        for enrollment in user.enrollments.select_related("course").order_by("course__code"):
            total = p.enrollment_total(enrollment)
            letter = p.letter_for(total)
            if letter is None:
                continue
            points = p.points_for(letter)
            passed = total >= p.PASSING_SCORE
            entries.append({
                "code": p.course_code(enrollment.course),
                "title": enrollment.course.name,
                "credits": enrollment.course.credits,
                "letter": letter,
                "points": points,
                "passed": passed,
            })
            graded_credits += enrollment.course.credits
            point_sum += points * enrollment.course.credits
            if passed:
                earned += enrollment.course.credits

        gpa = round(point_sum / graded_credits, 2) if graded_credits else 0
        return Response({"credits": earned, "gpa": gpa, "entries": entries})


# ─── Attendance ───────────────────────────────────────────

class AttendanceView(APIView):
    def get(self, request):
        user = request.user

        if user.role == User.Role.STUDENT:
            summary = []
            for enrollment in user.enrollments.select_related("course").order_by("course__code"):
                records = Attendance.objects.filter(student=user, session__course=enrollment.course)
                total = records.count()
                present = records.filter(
                    status__in=[Attendance.Status.PRESENT, Attendance.Status.LATE]
                ).count()
                summary.append({
                    "code": p.course_code(enrollment.course),
                    "title": enrollment.course.name,
                    "present": present,
                    "total": total,
                })
            return Response({"role": "STUDENT", "summary": summary, "records": self.records(user)})

        if user.role == User.Role.TEACHER:
            sessions = []
            teaching = Session.objects.filter(course__instructors=user).select_related("course")
            for session in teaching.distinct().order_by("day_of_week", "start_time"):
                students = [
                    {
                        "id": str(enrollment.student_id),
                        "username": enrollment.student.username,
                        "fullName": p.full_name(enrollment.student),
                    }
                    for enrollment in session.course.enrollments.select_related("student")
                    .order_by("student__last_name")
                ]
                sessions.append({
                    "id": session.pk,
                    "code": p.course_code(session.course),
                    "title": session.course.name,
                    "day": session.day_of_week,
                    "start": session.start_time.strftime("%H:%M"),
                    "end": session.end_time.strftime("%H:%M"),
                    "students": students,
                })
            return Response({"role": "TEACHER", "sessions": sessions, "records": self.records(user)})

        return error("Attendance is not available for your role", status.HTTP_403_FORBIDDEN)

    @staticmethod
    def records(user):
        query = Attendance.objects.select_related("student", "session__course")
        if user.role == User.Role.STUDENT:
            query = query.filter(student=user)
        else:
            query = query.filter(session__course__instructors=user)

        return [
            {
                "code": p.course_code(record.session.course),
                "student": p.full_name(record.student),
                "date": record.date.isoformat(),
                "status": record.status,
            }
            for record in query.distinct().order_by("-date")[:20]
        ]

    def post(self, request):
        user = request.user
        denied = require_role(user, User.Role.TEACHER)
        if denied:
            return denied

        session_id = int_or_none(request.data.get("sessionId"))
        student_id = int_or_none(str(request.data.get("studentId", "")).strip())
        if session_id is None or student_id is None:
            return error("Session and student are required")

        session = Session.objects.filter(pk=session_id, course__instructors=user).select_related("course").first()
        if session is None:
            return error("This session is not yours", status.HTTP_403_FORBIDDEN)
        if not session.course.enrollments.filter(student_id=student_id).exists():
            return error("Student is not registered to this course")

        try:
            day = parse_date(request.data.get("date", ""))
        except ValueError:
            return error("Date must look like 2026-11-11")
        if day > timezone.localdate():
            return error("Attendance cannot be marked for a future date")
        if day.isoweekday() != session.day_of_week:
            return error("There is no class on this day of the week")

        new_status = str(request.data.get("status", "")).strip().upper()
        if new_status not in Attendance.Status.values:
            return error("Status must be PRESENT, ABSENT or LATE")

        Attendance.objects.update_or_create(
            student_id=student_id, session=session, date=day, defaults={"status": new_status},
        )
        return Response({"ok": True})


# ─── Library ──────────────────────────────────────────────

class LibraryView(APIView):
    def get(self, request):
        return Response(self.payload(request.user))

    @staticmethod
    def payload(user):
        books = [
            {
                "id": book.pk,
                "title": book.title,
                "author": book.author,
                "isbn": book.isbn,
                "copies": book.copies,
                "available": book.available,
            }
            for book in LibraryBook.objects.all()
        ]
        loans = [
            {
                "id": loan.pk,
                "title": loan.book.title,
                "borrowedAt": loan.borrowed_at.isoformat(),
                "dueAt": loan.due_at.isoformat(),
                "returnedAt": loan.returned_at.isoformat() if loan.returned_at else None,
            }
            for loan in user.loans.select_related("book").order_by("returned_at", "-borrowed_at")
        ]
        return {"books": books, "loans": loans}


class BorrowView(APIView):
    def post(self, request):
        book_id = int_or_none(request.data.get("bookId"))
        if book_id is None:
            return error("Book is required")

        with transaction.atomic():
            book = LibraryBook.objects.select_for_update().filter(pk=book_id).first()
            if book is None:
                return error("Book not found", status.HTTP_404_NOT_FOUND)
            if book.loans.filter(user=request.user, returned_at__isnull=True).exists():
                return error("You already have this book", status.HTTP_409_CONFLICT)
            if book.available <= 0:
                return error("No copies available", status.HTTP_409_CONFLICT)
            LibraryLoan.objects.create(book=book, user=request.user)

        return Response(LibraryView.payload(request.user))


class ReturnBookView(APIView):
    def post(self, request):
        loan_id = int_or_none(request.data.get("loanId"))
        if loan_id is None:
            return error("Loan is required")

        updated = request.user.loans.filter(pk=loan_id, returned_at__isnull=True).update(
            returned_at=timezone.localdate()
        )
        if not updated:
            return error("Loan not found", status.HTTP_404_NOT_FOUND)
        return Response(LibraryView.payload(request.user))


# ─── Messages ─────────────────────────────────────────────

class MessagesView(APIView):
    def get(self, request):
        return Response(self.payload(request.user))

    @staticmethod
    def payload(user):
        def row(message):
            return {
                "sender": message.sender.username,
                "recipient": message.receiver.username,
                "body": message.text,
                "sentAt": message.sent_at.strftime("%Y-%m-%d %H:%M"),
            }

        inbox = [
            row(message)
            for message in user.received_messages.select_related("sender", "receiver").order_by("-sent_at")
        ]
        sent = [
            row(message)
            for message in user.sent_messages.select_related("sender", "receiver").order_by("-sent_at")
        ]
        contacts = [
            {"id": str(other.pk), "username": other.username, "fullName": p.full_name(other)}
            for other in User.objects.exclude(pk=user.pk).order_by("last_name", "first_name")
        ]
        return {"inbox": inbox, "sent": sent, "contacts": contacts}

    def post(self, request):
        recipient_name = str(request.data.get("recipient", "")).strip()
        body = str(request.data.get("body", "")).strip()
        if not body:
            return error("Message is empty")
        if len(body) > 2000:
            return error("Message is too long")

        recipient = User.objects.filter(username=recipient_name).first()
        if recipient is None:
            return error("Unknown recipient")
        if recipient.pk == request.user.pk:
            return error("You cannot message yourself")

        Message.objects.create(sender=request.user, receiver=recipient, text=body)
        return Response(self.payload(request.user))


# ─── To-do list ───────────────────────────────────────────

class TasksView(APIView):
    def get(self, request):
        return Response({"tasks": self.rows()})

    @staticmethod
    def rows():
        return [
            {
                "id": task.pk,
                "title": task.title,
                "dueDate": task.due_date.isoformat(),
                "priority": task.priority,
                "done": task.done,
            }
            for task in Task.objects.all()
        ]

    def post(self, request):
        title = str(request.data.get("title", "")).strip()
        priority = str(request.data.get("priority", "")).strip().upper()
        if not title:
            return error("Task text is required")
        if len(title) > 200:
            return error("Task text is too long")

        try:
            due_date = parse_date(request.data.get("dueDate", ""))
        except ValueError:
            return error("Deadline must look like 2026-12-01")
        if priority not in Task.Priority.values:
            return error("Priority must be HIGH, MEDIUM or LOW")

        Task.objects.create(title=title, due_date=due_date, priority=priority)
        return Response({"tasks": self.rows()}, status=status.HTTP_201_CREATED)


class TaskDoneView(APIView):
    def post(self, request):
        task_id = int_or_none(request.data.get("id"))
        done = request.data.get("done")
        if task_id is None or not isinstance(done, bool):
            return error("Task and state are required")

        if not Task.objects.filter(pk=task_id).update(done=done):
            return error("Task not found", status.HTTP_404_NOT_FOUND)
        return Response({"tasks": TasksView.rows()})
