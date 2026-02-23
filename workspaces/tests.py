from django.test import TestCase
from django.contrib.auth import get_user_model
from django.utils import timezone
from datetime import timedelta
from rest_framework.test import APIClient

from .models import Workspace, WorkspaceMember, WorkspaceRole
from .role_permissions import permission_codes, workspace_permission_matrix
from .serializers import WorkspaceInviteSerializer

User = get_user_model()


# Summary: Класс `WorkspaceInviteSerializerValidationTests` описывает сценарии валидации инвайтов.
class WorkspaceInviteSerializerValidationTests(TestCase):
    # Summary: Функция `setUp` подготавливает тестовые данные.
    def setUp(self):
        WorkspaceRole.objects.get_or_create(id=1, defaults={'code': 'owner', 'name': 'Owner'})

    # Summary: Функция `test_invalid_email_rejected` проверяет отклонение некорректного email.
    def test_invalid_email_rejected(self):
        ser = WorkspaceInviteSerializer(data={
            'role_id': 1,
            'email': 'bad-email',
            'expires_at': (timezone.now() + timedelta(days=7)).isoformat(),
        })
        self.assertFalse(ser.is_valid())
        self.assertIn('email', ser.errors)

    # Summary: Функция `test_email_is_normalized_to_lowercase` проверяет нормализацию email.
    def test_email_is_normalized_to_lowercase(self):
        ser = WorkspaceInviteSerializer(data={
            'role_id': 1,
            'email': 'TEST@EXAMPLE.COM',
            'expires_at': (timezone.now() + timedelta(days=7)).isoformat(),
        })
        self.assertTrue(ser.is_valid(), ser.errors)
        self.assertEqual(ser.validated_data['email'], 'test@example.com')


# Summary: Класс `WorkspaceRolePermissionsCatalogTests` проверяет полноту и дефолты матрицы прав.
class WorkspaceRolePermissionsCatalogTests(TestCase):
    # Summary: Функция `setUp` подготавливает тестовые роли и workspace.
    def setUp(self):
        self.owner_role, _ = WorkspaceRole.objects.get_or_create(id=1, defaults={'code': 'owner', 'name': 'Owner'})
        self.admin_role, _ = WorkspaceRole.objects.get_or_create(id=2, defaults={'code': 'admin', 'name': 'Admin'})
        self.member_role, _ = WorkspaceRole.objects.get_or_create(id=3, defaults={'code': 'member', 'name': 'Member'})
        self.viewer_role, _ = WorkspaceRole.objects.get_or_create(id=4, defaults={'code': 'viewer', 'name': 'Viewer'})

        self.owner = User.objects.create_user(username='ws_owner_matrix', email='ws_owner_matrix@example.com', password='1')
        self.workspace = Workspace.objects.create(name='WS Matrix', slug='ws-matrix-test', created_by=self.owner)
        WorkspaceMember.objects.create(workspace=self.workspace, user=self.owner, role=self.owner_role, is_active=True)

    # Summary: Функция `test_permission_catalog_contains_full_action_set` проверяет полный набор действий.
    def test_permission_catalog_contains_full_action_set(self):
        expected = {
            'workspace.members.manage',
            'workspace.invites.manage',
            'workspace.roles.permissions.manage',
            'workspace.settings.manage',
            'audit.view',
            'project.view',
            'project.create',
            'project.update',
            'project.members.manage',
            'task.view',
            'task.create',
            'task.update',
            'task.delete',
            'task.move',
            'task.comment.create',
            'task.comment.delete',
            'task.attachment.upload',
            'task.attachment.delete',
            'task.template.manage',
            'kanban.columns.manage',
            'reports.view',
            'ai.analytics.view',
            'reports.export',
            'chat.view',
            'chat.create',
            'chat.message.send',
        }
        self.assertTrue(expected.issubset(permission_codes()))

    # Summary: Функция `test_workspace_permission_matrix_returns_all_actions_and_role_defaults` проверяет матрицу и дефолты ролей.
    def test_workspace_permission_matrix_returns_all_actions_and_role_defaults(self):
        matrix = workspace_permission_matrix(self.workspace.id)
        roles = matrix.get('roles') or []
        rows = matrix.get('permissions') or []
        self.assertGreaterEqual(len(roles), 4)
        self.assertGreaterEqual(len(rows), 20)

        by_code = {str(r.get('code')): r for r in rows}
        self.assertIn('task.view', by_code)
        self.assertIn('project.view', by_code)
        self.assertIn('chat.view', by_code)
        self.assertIn('ai.analytics.view', by_code)
        self.assertIn('workspace.settings.manage', by_code)

        def _role_enabled(row_code: str, role_code: str):
            row = by_code[row_code]
            for cell in (row.get('roles') or []):
                if str(cell.get('role_code')) == role_code:
                    return bool(cell.get('is_enabled'))
            self.fail(f'Role "{role_code}" not found in row "{row_code}"')

        self.assertTrue(_role_enabled('task.view', 'member'))
        self.assertTrue(_role_enabled('project.view', 'viewer'))
        self.assertTrue(_role_enabled('chat.view', 'viewer'))
        self.assertFalse(_role_enabled('workspace.members.manage', 'member'))
        self.assertFalse(_role_enabled('task.delete', 'member'))


# Summary: Класс `WorkspacePermissionTemplatesAPITests` проверяет API шаблонов/копирования/симуляции прав.
class WorkspacePermissionTemplatesAPITests(TestCase):
    # Summary: Функция `setUp` подготавливает owner и два workspace.
    def setUp(self):
        self.owner_role, _ = WorkspaceRole.objects.get_or_create(id=1, defaults={'code': 'owner', 'name': 'Owner'})
        self.admin_role, _ = WorkspaceRole.objects.get_or_create(id=2, defaults={'code': 'admin', 'name': 'Admin'})
        self.member_role, _ = WorkspaceRole.objects.get_or_create(id=3, defaults={'code': 'member', 'name': 'Member'})
        self.viewer_role, _ = WorkspaceRole.objects.get_or_create(id=4, defaults={'code': 'viewer', 'name': 'Viewer'})

        self.owner = User.objects.create_user(username='ws_tpl_owner', email='ws_tpl_owner@example.com', password='1')
        self.ws1 = Workspace.objects.create(name='WS1', slug='ws-templates-1', created_by=self.owner)
        self.ws2 = Workspace.objects.create(name='WS2', slug='ws-templates-2', created_by=self.owner)
        WorkspaceMember.objects.create(workspace=self.ws1, user=self.owner, role=self.owner_role, is_active=True)
        WorkspaceMember.objects.create(workspace=self.ws2, user=self.owner, role=self.owner_role, is_active=True)

        self.client = APIClient()
        self.client.force_authenticate(self.owner)

    # Summary: Функция `test_templates_apply_copy_and_simulate` проверяет весь сценарий шаблонов.
    def test_templates_apply_copy_and_simulate(self):
        # templates list
        resp_tpl = self.client.get(f'/api/workspaces/{self.ws1.id}/permissions/templates/')
        self.assertEqual(resp_tpl.status_code, 200)
        templates = resp_tpl.json().get('templates') or []
        self.assertTrue(any(str(t.get('id')) == 'strict' for t in templates))

        # apply strict template on ws1
        resp_apply = self.client.post(
            f'/api/workspaces/{self.ws1.id}/permissions/apply-template/',
            data={'template_id': 'strict'},
            format='json',
        )
        self.assertEqual(resp_apply.status_code, 200)
        perms_after_apply = resp_apply.json().get('permissions') or []
        self.assertTrue(len(perms_after_apply) > 0)

        # copy permissions from ws1 to ws2
        resp_copy = self.client.post(
            f'/api/workspaces/{self.ws2.id}/permissions/copy-from/',
            data={'source_workspace_id': self.ws1.id},
            format='json',
        )
        self.assertEqual(resp_copy.status_code, 200)
        perms_after_copy = resp_copy.json().get('permissions') or []
        self.assertTrue(len(perms_after_copy) > 0)

        # simulate member in ws2
        resp_sim = self.client.post(
            f'/api/workspaces/{self.ws2.id}/permissions/simulate/',
            data={'role_code': 'member'},
            format='json',
        )
        self.assertEqual(resp_sim.status_code, 200)
        sim = resp_sim.json()
        self.assertEqual(sim.get('role_code'), 'member')
        self.assertIn('allowed_actions', sim)
        self.assertIn('ui_flags', sim)
