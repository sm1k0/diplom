from __future__ import annotations

import uuid
import time

from django.core.cache import cache
from django.http import HttpResponse, JsonResponse

from . import error_views
from .request_id import set_request_id


# Summary: Класс `RequestIdMiddleware` описывает сущность и связанную с ней логику.
class RequestIdMiddleware:
    """Attach request id to request/response and logging context."""

    # Summary: Функция `__init__` реализует сценарий: init.
    def __init__(self, get_response):
        self.get_response = get_response

    # Summary: Функция `__call__` реализует сценарий: call.
    def __call__(self, request):
        rid = request.headers.get('X-Request-ID') or uuid.uuid4().hex[:16]
        set_request_id(rid)
        request.request_id = rid
        response = self.get_response(request)
        if isinstance(response, HttpResponse):
            response['X-Request-ID'] = rid
        return response


# Summary: Класс `CustomErrorPagesMiddleware` описывает сущность и связанную с ней логику.
class CustomErrorPagesMiddleware:
    """Render friendly error pages for UI routes, keep API responses untouched."""

    # Summary: Функция `__init__` реализует сценарий: init.
    def __init__(self, get_response):
        self.get_response = get_response

    # Summary: Служебная функция `_is_managed_path` выполняет внутренний шаг обработки данных.
    def _is_managed_path(self, path: str) -> bool:
        p = (path or '').lower()
        if p.startswith('/static/'):
            return False
        if p.startswith('/favicon'):
            return False
        return True

    # Summary: Функция `__call__` реализует сценарий: call.
    def __call__(self, request):
        try:
            response = self.get_response(request)
        except Exception:
            if self._is_managed_path(getattr(request, 'path', '')):
                return error_views.error_500(request)
            raise

        if not isinstance(response, HttpResponse):
            return response
        if not self._is_managed_path(getattr(request, 'path', '')):
            return response
        if response.status_code == 401:
            return error_views.error_401(request)
        if response.status_code == 400:
            return error_views.error_400(request)
        if response.status_code == 403:
            return error_views.error_403(request)
        if response.status_code == 404:
            return error_views.error_404(request)
        if response.status_code == 405:
            return error_views.error_405(request)
        if response.status_code >= 500:
            return error_views.error_500(request)
        return response


# Summary: Класс `APIRateLimitMiddleware` ограничивает частоту запросов к чувствительным API.
class APIRateLimitMiddleware:
    # Summary: Функция `__init__` инициализирует middleware.
    def __init__(self, get_response):
        self.get_response = get_response
        self.rules = [
            # auth
            {'prefix': '/api/auth/login', 'methods': {'POST'}, 'limit': 10, 'window': 60, 'scope': 'ip'},
            # chat send/create
            {'prefix': '/api/chat/messages', 'methods': {'POST'}, 'limit': 120, 'window': 60, 'scope': 'user_or_ip'},
            {'prefix': '/api/chat/chats', 'methods': {'POST'}, 'limit': 40, 'window': 60, 'scope': 'user_or_ip'},
            # heavy export
            {'prefix': '/api/reports/export', 'methods': {'GET'}, 'limit': 20, 'window': 3600, 'scope': 'user_or_ip'},
            {'prefix': '/api/files/reports/export', 'methods': {'GET'}, 'limit': 20, 'window': 3600, 'scope': 'user_or_ip'},
        ]

    # Summary: Служебная функция `_ip` получает IP адрес.
    def _ip(self, request):
        xff = request.META.get('HTTP_X_FORWARDED_FOR', '')
        if xff:
            return str(xff.split(',')[0]).strip()
        return str(request.META.get('REMOTE_ADDR', '') or '')

    # Summary: Служебная функция `_identity` строит identity ключ пользователя.
    def _identity(self, request, scope: str):
        user = getattr(request, 'user', None)
        if scope == 'ip':
            return f'ip:{self._ip(request)}'
        if user and getattr(user, 'is_authenticated', False):
            return f'user:{int(user.id)}'
        return f'ip:{self._ip(request)}'

    # Summary: Служебная функция `_find_rule` подбирает rule для запроса.
    def _find_rule(self, request):
        path = str(getattr(request, 'path', '') or '').rstrip('/')
        method = str(getattr(request, 'method', 'GET') or 'GET').upper()
        for rule in self.rules:
            pref = str(rule['prefix']).rstrip('/')
            if path == pref and method in set(rule['methods']):
                return rule
        return None

    # Summary: Функция `__call__` применяет ограничение и вызывает следующий middleware.
    def __call__(self, request):
        rule = self._find_rule(request)
        if rule:
            ident = self._identity(request, rule.get('scope', 'user_or_ip'))
            window = int(rule.get('window') or 60)
            limit = int(rule.get('limit') or 60)
            bucket = int(time.time() // max(1, window))
            key = f'rl:{rule["prefix"]}:{ident}:{bucket}'
            added = cache.add(key, 1, timeout=window)
            if added:
                used = 1
            else:
                try:
                    used = int(cache.incr(key))
                except Exception:
                    used = int(cache.get(key) or 1)
            if used > limit:
                retry_after = max(1, window - (int(time.time()) % window))
                return JsonResponse(
                    {'detail': 'Rate limit exceeded', 'retry_after': retry_after},
                    status=429,
                    headers={'Retry-After': str(retry_after)},
                )
        return self.get_response(request)
