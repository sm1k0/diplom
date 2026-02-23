from django.contrib.auth import get_user_model
from django.test import TestCase


User = get_user_model()


# Summary: Класс `LanguagePreferenceTests` описывает сущность и связанную с ней логику.
class LanguagePreferenceTests(TestCase):
    # Summary: Функция `setUp` реализует сценарий: set up.
    def setUp(self):
        self.user = User.objects.create_user(
            username='lang_user',
            email='lang_user@example.com',
            password='1',
            language='ru',
            theme='neo',
            timezone='UTC',
        )
        self.client.force_login(self.user)

    # Summary: Функция `test_settings_post_updates_language_and_cookie` реализует сценарий: test settings post updates language and cookie.
    def test_settings_post_updates_language_and_cookie(self):
        response = self.client.post(
            '/settings/',
            {
                'language': 'en',
                'theme': 'neo',
                'timezone': 'UTC',
                'theme_custom_enabled': '',
                'theme_custom': '{}',
                'compact_mode': '',
                'enable_glow': 'on',
                'notify_chat': 'on',
                'notify_tasks': 'on',
                'notify_mentions': 'on',
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual(self.user.language, 'en')
        self.assertEqual(self.client.cookies.get('django_language').value, 'en')
        self.assertContains(response, '<html lang="en">', html=False)

    # Summary: Функция `test_i18n_setlang_syncs_user_language_via_middleware` реализует сценарий: test i18n setlang syncs user language via middleware.
    def test_i18n_setlang_syncs_user_language_via_middleware(self):
        response = self.client.post(
            '/i18n/setlang/',
            {'language': 'en', 'next': '/settings/'},
            follow=False,
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.cookies.get('django_language').value, 'en')

        # Trigger next request with the new cookie so middleware can sync profile language.
        response2 = self.client.get('/settings/')
        self.assertEqual(response2.status_code, 200)

        self.user.refresh_from_db()
        self.assertEqual(self.user.language, 'en')
        self.assertContains(response2, '<html lang="en">', html=False)

    # Summary: Функция `test_settings_rejects_invalid_timezone` реализует сценарий: test settings rejects invalid timezone.
    def test_settings_rejects_invalid_timezone(self):
        response = self.client.post(
            '/settings/',
            {
                'language': 'ru',
                'theme': 'neo',
                'timezone': 'Bad/Timezone',
                'theme_custom_enabled': '',
                'theme_custom': '{}',
                'compact_mode': '',
                'enable_glow': 'on',
                'notify_chat': 'on',
                'notify_tasks': 'on',
                'notify_mentions': 'on',
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual(self.user.timezone, 'UTC')
        self.assertContains(response, 'Некорректный часовой пояс')
