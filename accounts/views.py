import os
import uuid

from django.conf import settings
from django.contrib.sessions.models import Session
from django.core.files.storage import default_storage
from django.utils import timezone
from rest_framework import generics, permissions
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError

from .models import UserSession
from .security import (
    build_otpauth_uri,
    consume_backup_code,
    generate_backup_codes,
    generate_twofa_secret,
    record_login_event,
    twofa_status_payload,
    verify_totp_code,
)
from .serializers import (
    EmailOrUsernameTokenObtainPairSerializer,
    RegisterSerializer,
    UserSerializer,
    UserUpdateSerializer,
)


# Summary: Класс `RegisterView` описывает сущность и связанную с ней логику.
class RegisterView(generics.CreateAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = RegisterSerializer


# Summary: Класс `LoginView` описывает сущность и связанную с ней логику.
class LoginView(TokenObtainPairView):
    permission_classes = [permissions.AllowAny]
    serializer_class = EmailOrUsernameTokenObtainPairSerializer

    # Summary: Функция `post` обрабатывает вход и создает login event.
    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        try:
            serializer.is_valid(raise_exception=True)
        except TokenError as exc:
            raise InvalidToken(exc.args[0])
        user = getattr(serializer, 'user', None)
        if user:
            try:
                record_login_event(user, request)
            except Exception:
                pass
        return Response(serializer.validated_data, status=200)


# Summary: Класс `RefreshView` описывает сущность и связанную с ней логику.
class RefreshView(TokenRefreshView):
    permission_classes = [permissions.AllowAny]


# Summary: Класс `MeView` описывает сущность и связанную с ней логику.
class MeView(APIView):
    # Summary: Функция `get` реализует сценарий: get.
    def get(self, request):
        return Response(UserSerializer(request.user).data)

    # Summary: Функция `patch` реализует сценарий: patch.
    def patch(self, request):
        ser = UserUpdateSerializer(instance=request.user, data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        ser.save()
        return Response(UserSerializer(request.user).data)


# Summary: Класс `MeAvatarUploadView` описывает сущность и связанную с ней логику.
class MeAvatarUploadView(APIView):
    """Upload avatar image and bind it to current user profile."""

    # Summary: Служебная функция `_build_public_url` выполняет внутренний шаг обработки данных.
    def _build_public_url(self, request, saved_name: str) -> str:
        media_url = str(getattr(settings, 'MEDIA_URL', '/media/') or '/media/')
        if not media_url.endswith('/'):
            media_url = f'{media_url}/'
        return request.build_absolute_uri(f'{media_url}{saved_name}')

    # Summary: Функция `post` реализует сценарий: post.
    def post(self, request):
        file_obj = request.FILES.get('avatar')
        if not file_obj:
            return Response({'detail': 'avatar file is required'}, status=400)

        content_type = str(getattr(file_obj, 'content_type', '') or '').lower()
        if not content_type.startswith('image/'):
            return Response({'detail': 'avatar must be an image'}, status=400)

        size = int(getattr(file_obj, 'size', 0) or 0)
        if size <= 0:
            return Response({'detail': 'empty file'}, status=400)
        if size > 5 * 1024 * 1024:
            return Response({'detail': 'max avatar size is 5MB'}, status=400)

        ext = os.path.splitext(getattr(file_obj, 'name', '') or '')[1].lower()
        if ext not in ('.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp'):
            ext = '.png'

        old_url = (request.user.avatar_url or '').strip()
        saved_name = default_storage.save(
            f'avatars/u{request.user.id}_{uuid.uuid4().hex[:12]}{ext}',
            file_obj,
        )
        public_url = self._build_public_url(request, saved_name)
        request.user.avatar_url = public_url
        request.user.save(update_fields=['avatar_url'])

        # Best-effort cleanup of previous local avatar file.
        try:
            media_url = str(getattr(settings, 'MEDIA_URL', '/media/') or '/media/')
            if old_url and media_url in old_url:
                old_name = old_url.split(media_url, 1)[-1].lstrip('/')
                if old_name.startswith('avatars/') and default_storage.exists(old_name):
                    default_storage.delete(old_name)
        except Exception:
            pass

        return Response(UserSerializer(request.user).data, status=200)


# Summary: Класс `TwoFAStatusView` возвращает текущий статус 2FA.
class TwoFAStatusView(APIView):
    # Summary: Функция `get` реализует сценарий: get.
    def get(self, request):
        return Response(twofa_status_payload(request.user))


# Summary: Класс `TwoFASetupView` подготавливает 2FA secret и backup-codes.
class TwoFASetupView(APIView):
    # Summary: Функция `post` реализует сценарий: post.
    def post(self, request):
        user = request.user
        secret = generate_twofa_secret()
        plain_codes, hashed_codes = generate_backup_codes(count=8)
        user.twofa_secret = secret
        user.twofa_backup_codes = hashed_codes
        user.twofa_enabled = False
        user.save(update_fields=['twofa_secret', 'twofa_backup_codes', 'twofa_enabled'])
        return Response({
            'secret': secret,
            'otpauth_uri': build_otpauth_uri(user, secret, issuer='Tusk'),
            'backup_codes': plain_codes,
            'status': twofa_status_payload(user),
        })


# Summary: Класс `TwoFAEnableView` включает 2FA после проверки TOTP-кода.
class TwoFAEnableView(APIView):
    # Summary: Функция `post` реализует сценарий: post.
    def post(self, request):
        user = request.user
        secret = str(getattr(user, 'twofa_secret', '') or '')
        if not secret:
            raise ValidationError({'detail': '2FA secret is not initialized. Call /api/auth/2fa/setup/ first'})
        code = str(request.data.get('otp_code') or '').strip()
        if not verify_totp_code(secret, code):
            raise ValidationError({'detail': 'Invalid otp_code'})
        user.twofa_enabled = True
        user.save(update_fields=['twofa_enabled'])
        return Response({'ok': True, 'status': twofa_status_payload(user)})


# Summary: Класс `TwoFADisableView` выключает 2FA по коду подтверждения.
class TwoFADisableView(APIView):
    # Summary: Функция `post` реализует сценарий: post.
    def post(self, request):
        user = request.user
        if not user.twofa_enabled:
            return Response({'ok': True, 'status': twofa_status_payload(user)})
        otp_code = str(request.data.get('otp_code') or '').strip()
        backup_code = str(request.data.get('backup_code') or '').strip()
        verified = False
        if otp_code and verify_totp_code(str(user.twofa_secret or ''), otp_code):
            verified = True
        elif backup_code and consume_backup_code(user, backup_code):
            verified = True
        if not verified:
            raise ValidationError({'detail': '2FA verification failed'})

        user.twofa_enabled = False
        user.twofa_secret = ''
        user.twofa_backup_codes = []
        user.save(update_fields=['twofa_enabled', 'twofa_secret', 'twofa_backup_codes'])
        return Response({'ok': True, 'status': twofa_status_payload(user)})


# Summary: Класс `TwoFARegenerateBackupView` перевыпускает backup-коды.
class TwoFARegenerateBackupView(APIView):
    # Summary: Функция `post` реализует сценарий: post.
    def post(self, request):
        user = request.user
        if not user.twofa_enabled:
            raise ValidationError({'detail': '2FA is not enabled'})
        otp_code = str(request.data.get('otp_code') or '').strip()
        if not verify_totp_code(str(user.twofa_secret or ''), otp_code):
            raise ValidationError({'detail': 'Invalid otp_code'})
        plain_codes, hashed_codes = generate_backup_codes(count=8)
        user.twofa_backup_codes = hashed_codes
        user.save(update_fields=['twofa_backup_codes'])
        return Response({'backup_codes': plain_codes, 'status': twofa_status_payload(user)})


# Summary: Служебная функция `_session_payload` формирует JSON-схему user-session.
def _session_payload(s: UserSession, current_session_key: str):
    return {
        'session_key': s.session_key,
        'ip_address': s.ip_address or '',
        'user_agent': s.user_agent or '',
        'is_current': bool(s.session_key == current_session_key),
        'is_active': bool(s.is_active),
        'created_at': s.created_at.isoformat() if s.created_at else None,
        'last_seen_at': s.last_seen_at.isoformat() if s.last_seen_at else None,
    }


# Summary: Класс `SessionListView` возвращает активные сессии пользователя.
class SessionListView(APIView):
    # Summary: Функция `get` реализует сценарий: get.
    def get(self, request):
        current_key = str(getattr(request.session, 'session_key', '') or '')
        qs = UserSession.objects.filter(user=request.user, is_active=True).order_by('-last_seen_at')
        return Response({'items': [_session_payload(x, current_key) for x in qs]})


# Summary: Класс `SessionRevokeView` завершает выбранную сессию пользователя.
class SessionRevokeView(APIView):
    # Summary: Функция `delete` реализует сценарий: delete.
    def delete(self, request, session_key: str):
        key = str(session_key or '').strip()
        if not key:
            return Response({'detail': 'session_key required'}, status=400)
        if key == str(getattr(request.session, 'session_key', '') or ''):
            return Response({'detail': 'Нельзя удалить текущую сессию этим способом'}, status=400)

        obj = UserSession.objects.filter(user=request.user, session_key=key, is_active=True).first()
        if not obj:
            return Response({'detail': 'session not found'}, status=404)
        obj.is_active = False
        obj.save(update_fields=['is_active', 'last_seen_at'])

        try:
            Session.objects.filter(session_key=key).delete()
        except Exception:
            pass
        return Response({'ok': True})
