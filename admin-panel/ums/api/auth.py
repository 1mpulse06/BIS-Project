from rest_framework.authentication import TokenAuthentication
from rest_framework.exceptions import AuthenticationFailed

from ..tokens import is_expired, revoke


class BearerTokenAuthentication(TokenAuthentication):
    """DRF token authentication with the `Bearer` keyword the Angular client sends.

    A token lives TOKEN_LIFETIME_DAYS days; an expired one is deleted and rejected.
    """

    keyword = "Bearer"

    def authenticate_credentials(self, key):
        user, token = super().authenticate_credentials(key)
        if is_expired(token):
            revoke([user], "истёк срок действия")
            raise AuthenticationFailed("Token has expired. Sign in again.")
        return user, token
