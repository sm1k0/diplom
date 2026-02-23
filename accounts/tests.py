import json
import time

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient
from django.test import TestCase

from accounts.models import UserSession
from accounts.security import totp_at


User = get_user_model()


# Summary: Класс `MeViewAvatarTests` описывает сущность и связанную с ней логику.
class MeViewAvatarTests(TestCase):
    # Summary: Функция `setUp` реализует сценарий: set up.
    def setUp(self):
        self.user = User.objects.create_user(
            username='profile_user',
            email='profile_user@example.com',
            password='testpass123',
        )
        self.client.force_login(self.user)

    # Summary: Функция `test_patch_me_updates_avatar_url` реализует сценарий: test patch me updates avatar url.
    def test_patch_me_updates_avatar_url(self):
        response = self.client.patch(
            '/api/auth/me/',
            data=json.dumps({'avatar_url': 'https://example.com/avatar.png', 'first_name': 'Илья'}),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual(self.user.avatar_url, 'https://example.com/avatar.png')
        self.assertEqual(self.user.first_name, 'Илья')
        self.assertEqual(response.json().get('avatar_url'), 'https://example.com/avatar.png')

    # Summary: Функция `test_patch_me_rejects_non_http_avatar_url` реализует сценарий: test patch me rejects non http avatar url.
    def test_patch_me_rejects_non_http_avatar_url(self):
        response = self.client.patch(
            '/api/auth/me/',
            data=json.dumps({'avatar_url': 'ftp://example.com/avatar.png'}),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 400)
        self.user.refresh_from_db()
        self.assertFalse(self.user.avatar_url)

    # Summary: Функция `test_avatar_upload_updates_profile_avatar_url` реализует сценарий: test avatar upload updates profile avatar url.
    def test_avatar_upload_updates_profile_avatar_url(self):
        png_bytes = (
            b'\x89PNG\r\n\x1a\n'
            b'\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89'
            b'\x00\x00\x00\x0cIDAT\x08\xd7c\xf8\xff\xff?\x00\x05\xfe\x02\xfeA\xa3\xdd\x1f'
            b'\x00\x00\x00\x00IEND\xaeB`\x82'
        )
        avatar = SimpleUploadedFile('avatar.png', png_bytes, content_type='image/png')
        response = self.client.post('/api/auth/me/avatar/', data={'avatar': avatar})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.user.refresh_from_db()
        self.assertTrue((self.user.avatar_url or '').startswith('http'))
        self.assertIn('/media/avatars/', self.user.avatar_url or '')
        self.assertEqual(data.get('avatar_url'), self.user.avatar_url)

    # Summary: Функция `test_avatar_upload_rejects_non_image_file` реализует сценарий: test avatar upload rejects non image file.
    def test_avatar_upload_rejects_non_image_file(self):
        txt = SimpleUploadedFile('bad.txt', b'not-image', content_type='text/plain')
        response = self.client.post('/api/auth/me/avatar/', data={'avatar': txt})
        self.assertEqual(response.status_code, 400)


# Summary: Класс `SecurityTwoFATests` проверяет 2FA и управление сессиями.
class SecurityTwoFATests(TestCase):
    # Summary: Функция `setUp` подготавливает пользователя и API client.
    def setUp(self):
        self.user = User.objects.create_user(
            username='twofa_user',
            email='twofa_user@example.com',
            password='testpass123',
        )
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    # Summary: Функция `test_twofa_enable_and_login_requires_otp` проверяет включение 2FA и обязательность OTP.
    def test_twofa_enable_and_login_requires_otp(self):
        setup = self.client.post('/api/auth/2fa/setup/', data={}, format='json')
        self.assertEqual(setup.status_code, 200)
        secret = setup.json().get('secret')
        self.assertTrue(secret)

        code = totp_at(secret, int(time.time()))
        enable = self.client.post('/api/auth/2fa/enable/', data={'otp_code': code}, format='json')
        self.assertEqual(enable.status_code, 200)

        login_client = APIClient()
        no_otp = login_client.post('/api/auth/login/', data={'username': self.user.username, 'password': 'testpass123'}, format='json')
        self.assertIn(no_otp.status_code, (400, 401))

        with_otp = login_client.post(
            '/api/auth/login/',
            data={'username': self.user.username, 'password': 'testpass123', 'otp_code': totp_at(secret, int(time.time()))},
            format='json',
        )
        self.assertEqual(with_otp.status_code, 200)
        self.assertIn('access', with_otp.json())
        self.assertIn('refresh', with_otp.json())

    # Summary: Функция `test_sessions_list_and_revoke` проверяет список и отзыв сессий.
    def test_sessions_list_and_revoke(self):
        # trigger middleware session tracking
        self.client.get('/api/auth/me/')
        UserSession.objects.create(
            user=self.user,
            session_key='old-session-key',
            ip_address='127.0.0.1',
            user_agent='pytest',
            is_active=True,
        )

        sessions = self.client.get('/api/auth/sessions/')
        self.assertEqual(sessions.status_code, 200)
        items = sessions.json().get('items') or []
        self.assertTrue(any(x.get('session_key') == 'old-session-key' for x in items))

        revoke = self.client.delete('/api/auth/sessions/old-session-key/')
        self.assertEqual(revoke.status_code, 200)
        row = UserSession.objects.get(session_key='old-session-key')
        self.assertFalse(row.is_active)
