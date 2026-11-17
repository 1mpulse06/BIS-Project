from rest_framework.authentication import TokenAuthentication


class BearerTokenAuthentication(TokenAuthentication):
    """DRF token authentication with the `Bearer` keyword the Angular client sends."""

    keyword = "Bearer"
