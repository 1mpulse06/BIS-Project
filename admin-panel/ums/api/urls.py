from django.urls import path

from .views import (
    AttendanceView,
    BorrowView,
    GradesView,
    LibraryView,
    LoginView,
    LogoutView,
    MeView,
    NewsView,
    RequestsView,
    MessagesView,
    RegistrationPreviewView,
    RegistrationView,
    ReturnBookView,
    ScheduleView,
    SearchView,
    TaskDoneView,
    TasksView,
    TranscriptView,
)

# Paths are written without a trailing slash: that is exactly what the Angular
# services call, and it avoids APPEND_SLASH redirects on POST requests.
urlpatterns = [
    path("auth/login", LoginView.as_view()),
    path("auth/logout", LogoutView.as_view()),
    path("me", MeView.as_view()),
    path("schedule", ScheduleView.as_view()),
    path("search", SearchView.as_view()),
    path("news", NewsView.as_view()),
    path("requests", RequestsView.as_view()),
    path("registration", RegistrationView.as_view()),
    path("registration/preview", RegistrationPreviewView.as_view()),
    path("grades", GradesView.as_view()),
    path("transcript", TranscriptView.as_view()),
    path("attendance", AttendanceView.as_view()),
    path("library", LibraryView.as_view()),
    path("library/borrow", BorrowView.as_view()),
    path("library/return", ReturnBookView.as_view()),
    path("messages", MessagesView.as_view()),
    path("tasks", TasksView.as_view()),
    path("tasks/done", TaskDoneView.as_view()),
]
