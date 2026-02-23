from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from chat.models import ChatType
from projects.models import Project, ProjectMember, ProjectRole
from reports.ai_analytics import compute_user_utility
from tasks.models import Task, TaskComment, TaskStatus
from workspaces.models import Workspace, WorkspaceMember, WorkspaceRole

User = get_user_model()


# Summary: Класс `AIAnalyticsScoringTests` описывает сущность и связанную с ней логику.
class AIAnalyticsScoringTests(TestCase):
    # Summary: Служебная функция `_mk_task` выполняет внутренний шаг обработки данных.
    def _mk_task(
        self,
        task_id: int,
        owner_id: int,
        author_id: int,
        created_at,
        priority: int = 2,
        *,
        is_done: bool = True,
        started_offset_days: int = 1,
        completed_offset_days: int = 2,
        due_offset_days: int = 3,
    ):
        started_at = created_at + timedelta(days=started_offset_days) if started_offset_days is not None else None
        completed_at = created_at + timedelta(days=completed_offset_days) if (is_done and completed_offset_days is not None) else None
        due_at = created_at + timedelta(days=due_offset_days) if due_offset_days is not None else None
        return {
            'id': task_id,
            'owner_id': owner_id,
            'author_id': author_id,
            'priority': priority,
            'is_done': is_done,
            'title': f'task-{task_id}',
            'description': '',
            'created_at': created_at,
            'updated_at': completed_at or created_at,
            'started_at': started_at,
            'completed_at': completed_at,
            'due_at': due_at,
        }

    # Summary: Функция `test_compute_user_utility_normal_data` реализует сценарий: test compute user utility normal data.
    def test_compute_user_utility_normal_data(self):
        end_date = timezone.now().date()
        start_date = end_date - timedelta(days=13)
        base_dt = timezone.now() - timedelta(days=12)

        tasks = []
        for i in range(1, 13):
            tasks.append(self._mk_task(task_id=i, owner_id=1, author_id=1, created_at=base_dt + timedelta(days=i), priority=(i % 4) + 1))
        tasks.append(self._mk_task(task_id=100, owner_id=1, author_id=1, created_at=base_dt + timedelta(days=4), is_done=False, completed_offset_days=None, due_offset_days=8))
        tasks.append(self._mk_task(task_id=101, owner_id=1, author_id=1, created_at=base_dt + timedelta(days=5), is_done=False, completed_offset_days=None, due_offset_days=9))

        comments = [
            {'id': 1, 'author_id': 1, 'body': '@lead проверь деплой', 'mentions_count': 1, 'created_at': timezone.now()},
            {'id': 2, 'author_id': 1, 'body': 'обновил описание', 'mentions_count': 0, 'created_at': timezone.now()},
            {'id': 3, 'author_id': 2, 'body': '@user1 принял', 'mentions_count': 1, 'created_at': timezone.now()},
        ]

        result = compute_user_utility(
            user_id=1,
            username='user1',
            task_rows=tasks,
            comment_rows=comments,
            period_start=start_date,
            period_end=end_date,
            has_status_history=False,
            has_blocked_events=False,
        )

        self.assertIsNotNone(result['utility_score'])
        self.assertGreater(result['utility_score'], 45)
        self.assertGreater(result['confidence'], 0.25)
        self.assertEqual(result['components']['quality']['status'], 'unknown')

    # Summary: Функция `test_compute_user_utility_low_data_confidence` реализует сценарий: test compute user utility low data confidence.
    def test_compute_user_utility_low_data_confidence(self):
        end_date = timezone.now().date()
        start_date = end_date - timedelta(days=6)
        base_dt = timezone.now() - timedelta(days=5)

        tasks = [
            self._mk_task(task_id=1, owner_id=1, author_id=1, created_at=base_dt, priority=2),
            self._mk_task(task_id=2, owner_id=1, author_id=1, created_at=base_dt + timedelta(days=1), priority=3, is_done=False, completed_offset_days=None),
        ]
        comments = [{'id': 1, 'author_id': 1, 'body': 'ok', 'mentions_count': 0, 'created_at': timezone.now()}]

        result = compute_user_utility(
            user_id=1,
            username='user1',
            task_rows=tasks,
            comment_rows=comments,
            period_start=start_date,
            period_end=end_date,
            has_status_history=False,
            has_blocked_events=False,
        )
        self.assertLessEqual(result['confidence'], 0.4)

    # Summary: Функция `test_compute_user_utility_without_status_history_warnings` реализует сценарий: test compute user utility without status history warnings.
    def test_compute_user_utility_without_status_history_warnings(self):
        end_date = timezone.now().date()
        start_date = end_date - timedelta(days=13)
        base_dt = timezone.now() - timedelta(days=10)
        tasks = [self._mk_task(task_id=i, owner_id=1, author_id=1, created_at=base_dt + timedelta(days=i)) for i in range(1, 8)]

        result = compute_user_utility(
            user_id=1,
            username='user1',
            task_rows=tasks,
            comment_rows=[],
            period_start=start_date,
            period_end=end_date,
            has_status_history=False,
            has_blocked_events=False,
        )
        warnings_blob = ' '.join(result.get('warnings') or []).lower()
        self.assertIn('история', warnings_blob)
        self.assertEqual(result['components']['quality']['status'], 'unknown')
        self.assertIsNone(result['components']['quality']['score'])


# Summary: Класс `AIAnalyticsAPITests` описывает сущность и связанную с ней логику.
class AIAnalyticsAPITests(TestCase):
    # Summary: Функция `setUp` реализует сценарий: set up.
    def setUp(self):
        ChatType.objects.get_or_create(id=3, defaults={'code': 'project', 'name': 'Project'})

        self.owner_role, _ = WorkspaceRole.objects.get_or_create(id=1, defaults={'code': 'owner', 'name': 'Owner'})
        self.admin_role, _ = WorkspaceRole.objects.get_or_create(id=2, defaults={'code': 'admin', 'name': 'Admin'})
        self.member_role, _ = WorkspaceRole.objects.get_or_create(id=3, defaults={'code': 'member', 'name': 'Member'})
        self.viewer_role, _ = WorkspaceRole.objects.get_or_create(id=4, defaults={'code': 'viewer', 'name': 'Viewer'})

        self.pr_manager, _ = ProjectRole.objects.get_or_create(id=1, defaults={'code': 'manager', 'name': 'Project Manager'})
        self.pr_member, _ = ProjectRole.objects.get_or_create(id=2, defaults={'code': 'member', 'name': 'Project Member'})
        self.pr_viewer, _ = ProjectRole.objects.get_or_create(id=3, defaults={'code': 'viewer', 'name': 'Project Viewer'})

        self.owner = User.objects.create_user(username='owner1', email='owner1@example.com', password='1')
        self.lead = User.objects.create_user(username='lead1', email='lead1@example.com', password='1')
        self.user = User.objects.create_user(username='user1', email='user1@example.com', password='1')

        self.ws = Workspace.objects.create(name='WS', slug='ws-test', created_by=self.owner)
        WorkspaceMember.objects.create(workspace=self.ws, user=self.owner, role=self.owner_role, is_active=True)
        WorkspaceMember.objects.create(workspace=self.ws, user=self.lead, role=self.member_role, is_active=True)
        WorkspaceMember.objects.create(workspace=self.ws, user=self.user, role=self.member_role, is_active=True)

        self.project = Project.objects.create(workspace=self.ws, key='PRJ', name='Project', created_by=self.owner)
        ProjectMember.objects.create(project=self.project, user=self.owner, role=self.pr_manager, is_active=True)
        ProjectMember.objects.create(project=self.project, user=self.lead, role=self.pr_manager, is_active=True)
        ProjectMember.objects.create(project=self.project, user=self.user, role=self.pr_member, is_active=True)

        self.st_todo = TaskStatus.objects.filter(project=self.project, is_done=False).order_by('position').first()
        self.st_done = TaskStatus.objects.filter(project=self.project, is_done=True).order_by('position').first()
        if self.st_todo is None:
            self.st_todo = TaskStatus.objects.create(project=self.project, name='To Do', position=10, is_done=False)
        if self.st_done is None:
            self.st_done = TaskStatus.objects.create(project=self.project, name='Done', position=11, is_done=True)

        now = timezone.now()
        Task.objects.create(
            project=self.project,
            status=self.st_todo,
            title='Open task',
            description='',
            priority=2,
            author=self.owner,
            assignee=self.user,
            due_at=now + timedelta(days=1),
            started_at=now - timedelta(days=1),
        )
        done_task = Task.objects.create(
            project=self.project,
            status=self.st_done,
            title='Done task',
            description='',
            priority=1,
            author=self.lead,
            assignee=self.user,
            due_at=now - timedelta(days=1),
            started_at=now - timedelta(days=4),
            completed_at=now - timedelta(days=2),
        )
        TaskComment.objects.create(task=done_task, author=self.user, body='@lead done')

    # Summary: Функция `test_user_role_view_hides_other_user_scores` реализует сценарий: test user role view hides other user scores.
    def test_user_role_view_hides_other_user_scores(self):
        self.client.force_login(self.user)
        response = self.client.get(
            '/api/ai-analytics/',
            {
                'project_id': self.project.id,
                'role_view': 'user',
                'start': (timezone.now().date() - timedelta(days=14)).isoformat(),
                'end': timezone.now().date().isoformat(),
            },
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['tab']['role_view'], 'user')

        section_ids = [s.get('id') for s in data['tab'].get('sections') or []]
        self.assertIn('personal_report', section_ids)
        self.assertNotIn('user_scores', section_ids)

        forbidden = self.client.get(
            '/api/ai-analytics/',
            {
                'project_id': self.project.id,
                'role_view': 'user',
                'user_id': self.lead.id,
            },
        )
        self.assertEqual(forbidden.status_code, 403)


# Summary: Класс `ExportAPITests` описывает сценарии выгрузки отчетов и графиков.
class ExportAPITests(TestCase):
    # Summary: Функция `setUp` подготавливает тестовые данные.
    def setUp(self):
        ChatType.objects.get_or_create(id=3, defaults={'code': 'project', 'name': 'Project'})
        self.owner_role, _ = WorkspaceRole.objects.get_or_create(id=1, defaults={'code': 'owner', 'name': 'Owner'})
        self.member_role, _ = WorkspaceRole.objects.get_or_create(id=3, defaults={'code': 'member', 'name': 'Member'})
        self.pr_manager, _ = ProjectRole.objects.get_or_create(id=1, defaults={'code': 'manager', 'name': 'Project Manager'})
        self.pr_member, _ = ProjectRole.objects.get_or_create(id=2, defaults={'code': 'member', 'name': 'Project Member'})

        self.owner = User.objects.create_user(username='owner_exp', email='owner_exp@example.com', password='1')
        self.user = User.objects.create_user(username='user_exp', email='user_exp@example.com', password='1')

        self.ws = Workspace.objects.create(name='WS Export', slug='ws-export', created_by=self.owner)
        WorkspaceMember.objects.create(workspace=self.ws, user=self.owner, role=self.owner_role, is_active=True)
        WorkspaceMember.objects.create(workspace=self.ws, user=self.user, role=self.member_role, is_active=True)

        self.project = Project.objects.create(workspace=self.ws, key='EXP', name='Export Project', created_by=self.owner)
        ProjectMember.objects.create(project=self.project, user=self.owner, role=self.pr_manager, is_active=True)
        ProjectMember.objects.create(project=self.project, user=self.user, role=self.pr_member, is_active=True)

        self.status_todo = TaskStatus.objects.filter(project=self.project, is_done=False).order_by('position', 'id').first()
        self.status_done = TaskStatus.objects.filter(project=self.project, is_done=True).order_by('position', 'id').first()
        if self.status_todo is None:
            self.status_todo = TaskStatus.objects.create(project=self.project, name='To Do', position=10, is_done=False)
        if self.status_done is None:
            self.status_done = TaskStatus.objects.create(project=self.project, name='Done', position=20, is_done=True)

        now = timezone.now()
        t1 = Task.objects.create(
            project=self.project,
            status=self.status_todo,
            title='Task open',
            description='',
            priority=2,
            author=self.owner,
            assignee=self.user,
            due_at=now + timedelta(days=2),
            started_at=now - timedelta(days=1),
        )
        t2 = Task.objects.create(
            project=self.project,
            status=self.status_done,
            title='Task done',
            description='',
            priority=1,
            author=self.owner,
            assignee=self.user,
            due_at=now - timedelta(days=1),
            started_at=now - timedelta(days=4),
            completed_at=now - timedelta(days=2),
        )
        TaskComment.objects.create(task=t1, author=self.user, body='обновил прогресс')
        TaskComment.objects.create(task=t2, author=self.owner, body='@user_exp проверь')

    # Summary: Функция `test_export_csv_available_on_all_aliases` проверяет доступность CSV выгрузки по алиасам.
    def test_export_csv_available_on_all_aliases(self):
        self.client.force_login(self.user)
        urls = [
            '/api/files/reports/export/',
            '/api/files/reports/export',
            '/api/reports/export/',
            '/api/reports/export',
        ]
        for url in urls:
            response = self.client.get(url, {'project_id': self.project.id, 'days': 14, 'format': 'csv'})
            self.assertEqual(response.status_code, 200, msg=f'failed for {url}')
            self.assertIn('text/csv', response.get('Content-Type', ''))
            self.assertIn('attachment;', response.get('Content-Disposition', ''))
            body = response.content.decode('utf-8', errors='ignore')
            self.assertIn('Charts data', body)
            self.assertIn('tasks_by_status', body)

    # Summary: Функция `test_export_requires_permission` проверяет запрет выгрузки без доступа.
    def test_export_requires_permission(self):
        outsider = User.objects.create_user(username='outsider_exp', email='outsider_exp@example.com', password='1')
        self.client.force_login(outsider)
        response = self.client.get('/api/reports/export/', {'project_id': self.project.id, 'format': 'csv'})
        self.assertIn(response.status_code, (403, 404))
