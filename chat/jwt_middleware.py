"""Channels middleware for WebSocket authentication.

Primary mode for UI: Django session (AuthMiddlewareStack in ASGI).
Optional mode for API clients: access JWT via querystring token.

Behavior:
- If scope['user'] is already authenticated (session), do nothing.
- If user is anonymous and ?token=<access> is provided, authenticate via JWT.
"""

from __future__ import annotations

import urllib.parse

from asgiref.sync import sync_to_async
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from rest_framework_simplejwt.tokens import AccessToken

User = get_user_model()


# Summary: Служебная функция `_get_user` выполняет внутренний шаг обработки данных.
@sync_to_async
def _get_user(user_id: int):
    try:
        return User.objects.get(id=user_id)
    except User.DoesNotExist:
        return AnonymousUser()


# Summary: Класс `OptionalJwtAuthMiddleware` описывает сущность и связанную с ней логику.
class OptionalJwtAuthMiddleware:
    """Optional JWT auth for Channels via querystring: ws://...?...token=<access>"""

    # Summary: Служебная функция `__init__` выполняет внутренний шаг обработки данных.
    def __init__(self, inner):
        self.inner = inner

    # Summary: Служебная функция `__call__` выполняет внутренний шаг обработки данных.
    async def __call__(self, scope, receive, send):
        # If session auth already set a user, do not override.
        user = scope.get('user')
        if user is not None and getattr(user, 'is_authenticated', False):
            return await self.inner(scope, receive, send)

        # Otherwise try JWT
        scope['user'] = AnonymousUser()
        query_string = scope.get('query_string', b'').decode()
        params = urllib.parse.parse_qs(query_string)
        token = params.get('token', [None])[0]

        if token:
            try:
                access = AccessToken(token)
                user_id = int(access.get('user_id'))
                scope['user'] = await _get_user(user_id)
            except Exception:
                scope['user'] = AnonymousUser()

        return await self.inner(scope, receive, send)


# Backward compatible alias
# Summary: Класс `JwtAuthMiddleware` описывает сущность и связанную с ней логику.
class JwtAuthMiddleware(OptionalJwtAuthMiddleware):
    pass


# Summary: Функция `JwtAuthMiddlewareStack` реализует сценарий: JwtAuthMiddlewareStack.
def JwtAuthMiddlewareStack(inner):
    return OptionalJwtAuthMiddleware(inner)
