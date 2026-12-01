from datetime import timedelta

from django.contrib.auth.models import Group, Permission
from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.db.models.signals import post_migrate, post_save
from django.dispatch import receiver
from django.utils import timezone

from .models import LogRecord, User
from .tokens import revoke

MANAGERS_GROUP = "Managers"
MAX_FAILED_LOGINS = 5         # после 5 неверных паролей подряд...
LOCK_WINDOW_MINUTES = 15      # ...за 15 минут аккаунт блокируется

# Что может менеджер: codename-ы стандартных прав Django (add/change/delete/view)
MANAGER_PERMISSIONS = [
    "view_user",
    "add_course", "change_course", "delete_course", "view_course",
    "add_enrollment", "change_enrollment", "delete_enrollment", "view_enrollment",
    "change_request", "view_request",
    "add_news", "change_news", "delete_news", "view_news",
    "add_message", "view_message",
    "view_attendance",
]


def ensure_managers_group():
    group, _ = Group.objects.get_or_create(name=MANAGERS_GROUP)
    group.permissions.set(Permission.objects.filter(
        content_type__app_label="ums", codename__in=MANAGER_PERMISSIONS,
    ))
    return group


@receiver(post_migrate)
def create_groups(sender, **kwargs):
    if sender.name == "ums":
        ensure_managers_group()


@receiver(post_save, sender=User)
def sync_role_access(sender, instance, created, **kwargs):
    """Роль решает доступ к панели: админ — всё, менеджер — группа Managers, остальные — нет доступа."""
    if created and instance.is_superuser and instance.role != User.Role.ADMIN:
        instance.role = User.Role.ADMIN  # createsuperuser создаёт админа
        User.objects.filter(pk=instance.pk).update(role=instance.role)

    if not instance.is_active:
        revoke([instance], "аккаунт заблокирован")

    is_admin = instance.role == User.Role.ADMIN
    is_staff = is_admin or instance.role == User.Role.MANAGER
    if instance.is_staff != is_staff or instance.is_superuser != is_admin:
        instance.is_staff, instance.is_superuser = is_staff, is_admin
        User.objects.filter(pk=instance.pk).update(is_staff=is_staff, is_superuser=is_admin)

    group = ensure_managers_group()
    if instance.role == User.Role.MANAGER:
        instance.groups.add(group)
    else:
        instance.groups.remove(group)


@receiver(user_logged_in)
def log_login(sender, request, user, **kwargs):
    LogRecord.objects.create(user=user, action="Вход в панель")


@receiver(user_logged_out)
def log_logout(sender, request, user, **kwargs):
    if user:
        LogRecord.objects.create(user=user, action="Выход из панели")


@receiver(user_login_failed)
def log_failed_login(sender, credentials, **kwargs):
    username = credentials.get("username", "?")
    action = f"Неудачная попытка входа: {username}"
    LogRecord.objects.create(action=action)

    # Защита от подбора пароля: много ошибок за короткое время — блокировка
    since = timezone.now() - timedelta(minutes=LOCK_WINDOW_MINUTES)
    attempts = LogRecord.objects.filter(action=action, timestamp__gte=since).count()
    if attempts >= MAX_FAILED_LOGINS:
        locked = User.objects.filter(username=username, is_active=True).update(is_active=False)
        if locked:
            revoke(User.objects.filter(username=username), "подбор пароля")
            LogRecord.objects.create(
                action=f"Аккаунт {username} заблокирован: {attempts} неверных паролей за {LOCK_WINDOW_MINUTES} мин"
            )
