"""Токены аутентификации: срок действия, выдача и отзыв (всё пишется в журнал)."""
from datetime import timedelta

from django.conf import settings
from django.utils import timezone
from rest_framework.authtoken.models import Token

from .models import LogRecord


def lifetime():
    return timedelta(days=settings.TOKEN_LIFETIME_DAYS)


def expires_at(token):
    return token.created + lifetime()


def is_expired(token):
    return timezone.now() >= expires_at(token)


def revoke(users, reason, actor=None):
    """Удаляет токены пользователей: после этого им нужно войти заново. Возвращает количество."""
    tokens = list(Token.objects.filter(user__in=users).select_related("user"))
    for token in tokens:
        LogRecord.objects.create(user=actor, action=f"Токен отозван ({reason}): {token.user.username}")
        Token.objects.filter(key=token.key).delete()
    return len(tokens)


def issue(user):
    """Токен для входа: действующий возвращается как есть, просроченный заменяется новым."""
    token = Token.objects.filter(user=user).first()
    if token and is_expired(token):
        revoke([user], "истёк срок действия")
        token = None
    if token is None:
        token = Token.objects.create(user=user)
        LogRecord.objects.create(user=user, action=f"Выдан токен: {user.username}")
    return token
