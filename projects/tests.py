from django.contrib.auth import get_user_model
from django.test import TestCase

from workspaces.models import Workspace

from .serializers import ProjectSerializer


User = get_user_model()


# Summary: Класс `ProjectSerializerValidationTests` описывает сценарии валидации сериализатора проектов.
class ProjectSerializerValidationTests(TestCase):
    # Summary: Функция `setUp` подготавливает тестовые данные.
    def setUp(self):
        self.user = User.objects.create_user(
            username='project_tester',
            email='project_tester@example.com',
            password='1',
        )
        self.workspace = Workspace.objects.create(
            name='Workspace',
            slug='workspace-test',
            created_by=self.user,
        )

    # Summary: Функция `test_invalid_project_key_rejected` проверяет отклонение некорректного ключа проекта.
    def test_invalid_project_key_rejected(self):
        ser = ProjectSerializer(data={
            'workspace_id': self.workspace.id,
            'key': 'ab*',
            'name': 'Demo project',
        })
        self.assertFalse(ser.is_valid())
        self.assertIn('key', ser.errors)

    # Summary: Функция `test_project_key_is_normalized_to_uppercase` проверяет нормализацию ключа проекта.
    def test_project_key_is_normalized_to_uppercase(self):
        ser = ProjectSerializer(data={
            'workspace_id': self.workspace.id,
            'key': 'abc_1',
            'name': 'Demo project',
        })
        self.assertTrue(ser.is_valid(), ser.errors)
        self.assertEqual(ser.validated_data['key'], 'ABC_1')
