from __future__ import annotations

from django.conf import settings
from django.contrib.auth import logout
from django.utils import translation
from django.utils.deprecation import MiddlewareMixin

from .models import UserSession


# Summary: Класс `UserLanguageMiddleware` описывает сущность и связанную с ней логику.
class UserLanguageMiddleware(MiddlewareMixin):
    """Persist user-selected language across sessions.

    LocaleMiddleware reads language from session/cookie. This middleware
    ensures authenticated user's preferred language is applied.
    """

    # Summary: Служебная функция `_is_supported` выполняет внутренний шаг обработки данных.
    def _is_supported(self, lang: str) -> bool:
        if not lang:
            return False
        try:
            return str(lang) in {code for code, _ in settings.LANGUAGES}
        except Exception:
            return False

    # Summary: Функция `process_request` реализует сценарий: process request.
    def process_request(self, request):
        user = getattr(request, 'user', None)
        if not user or not getattr(user, 'is_authenticated', False):
            return

        cookie_lang = request.COOKIES.get(settings.LANGUAGE_COOKIE_NAME)
        user_lang = getattr(user, 'language', None)

        lang = None
        if self._is_supported(cookie_lang) and cookie_lang != user_lang:
            # User changed language via /i18n/setlang/: sync into profile.
            try:
                user.language = cookie_lang
                user.save(update_fields=['language'])
                user_lang = cookie_lang
            except Exception:
                pass
            lang = cookie_lang
        elif self._is_supported(user_lang):
            lang = user_lang
        elif self._is_supported(cookie_lang):
            lang = cookie_lang

        if lang:
            translation.activate(lang)
            request.LANGUAGE_CODE = lang

    # Summary: Функция `process_response` реализует сценарий: process response.
    def process_response(self, request, response):
        user = getattr(request, 'user', None)
        if not user or not getattr(user, 'is_authenticated', False):
            return response

        # Respect language cookie explicitly set by current view (e.g. /i18n/setlang/).
        if settings.LANGUAGE_COOKIE_NAME in getattr(response, 'cookies', {}):
            return response

        lang = getattr(user, 'language', None)
        if not self._is_supported(lang):
            return response

        cur_cookie = request.COOKIES.get(settings.LANGUAGE_COOKIE_NAME)
        if cur_cookie == lang:
            return response

        response.set_cookie(
            settings.LANGUAGE_COOKIE_NAME,
            lang,
            max_age=getattr(settings, 'LANGUAGE_COOKIE_AGE', None),
            path=getattr(settings, 'LANGUAGE_COOKIE_PATH', '/'),
            domain=getattr(settings, 'LANGUAGE_COOKIE_DOMAIN', None),
            secure=getattr(settings, 'LANGUAGE_COOKIE_SECURE', False),
            httponly=getattr(settings, 'LANGUAGE_COOKIE_HTTPONLY', False),
            samesite=getattr(settings, 'LANGUAGE_COOKIE_SAMESITE', None),
        )
        return response


# Summary: Класс `SessionTrackingMiddleware` отслеживает и валидирует активные пользовательские сессии.
class SessionTrackingMiddleware(MiddlewareMixin):
    # Summary: Служебная функция `_ip` извлекает IP-адрес запроса.
    def _ip(self, request) -> str:
        xff = request.META.get('HTTP_X_FORWARDED_FOR', '')
        if xff:
            return str(xff.split(',')[0]).strip()
        return str(request.META.get('REMOTE_ADDR', '') or '')

    # Summary: Служебная функция `_ua` извлекает User-Agent запроса.
    def _ua(self, request) -> str:
        return str(request.META.get('HTTP_USER_AGENT', '') or '')[:500]

    # Summary: Функция `process_request` проверяет, не отозвана ли текущая сессия.
    def process_request(self, request):
        user = getattr(request, 'user', None)
        if not user or not getattr(user, 'is_authenticated', False):
            return
        key = str(getattr(request.session, 'session_key', '') or '')
        if not key:
            return
        revoked = UserSession.objects.filter(user=user, session_key=key, is_active=False).exists()
        if revoked:
            logout(request)
            try:
                request.session.flush()
            except Exception:
                pass

    # Summary: Функция `process_response` обновляет запись активной сессии.
    def process_response(self, request, response):
        user = getattr(request, 'user', None)
        if not user or not getattr(user, 'is_authenticated', False):
            return response
        key = str(getattr(request.session, 'session_key', '') or '')
        if not key:
            return response
        try:
            obj, created = UserSession.objects.get_or_create(
                user=user,
                session_key=key,
                defaults={
                    'ip_address': self._ip(request),
                    'user_agent': self._ua(request),
                    'is_active': True,
                },
            )
            update_fields = []
            if not created:
                if not obj.is_active:
                    obj.is_active = True
                    update_fields.append('is_active')
                ip = self._ip(request)
                ua = self._ua(request)
                if obj.ip_address != ip:
                    obj.ip_address = ip
                    update_fields.append('ip_address')
                if obj.user_agent != ua:
                    obj.user_agent = ua
                    update_fields.append('user_agent')
                if update_fields:
                    update_fields.append('last_seen_at')
                    obj.save(update_fields=update_fields)
                else:
                    obj.save(update_fields=['last_seen_at'])
        except Exception:
            pass
        return response
