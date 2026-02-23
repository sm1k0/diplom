from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from datetime import timedelta

from chat.models import ChatType
from projects.models import Project, ProjectMember, ProjectRole
from workspaces.models import Workspace, WorkspaceMember, WorkspaceRole

from .models import Epic, Sprint, Task, TaskAttachmentVersion, TaskAutomationRule, TaskDependency, TaskSLAEvent, TaskSLAPolicy, TaskStatus
from .serializers import TaskSerializer


User = get_user_model()


# Summary: Класс `TaskSerializerValidationTests` описывает сценарии валидации задач.
class TaskSerializerValidationTests(TestCase):
    # Summary: Функция `setUp` подготавливает тестовые данные.
    def setUp(self):
        ChatType.objects.get_or_create(id=3, defaults={'code': 'project', 'name': 'Project'})
        self.user = User.objects.create_user(
            username='task_tester',
            email='task_tester@example.com',
            password='1',
        )
        self.workspace = Workspace.objects.create(
            name='Workspace',
            slug='workspace-task-test',
            created_by=self.user,
        )
        self.project_a = Project.objects.create(
            workspace=self.workspace,
            key='PROJA',
            name='Project A',
            created_by=self.user,
        )
        self.project_b = Project.objects.create(
            workspace=self.workspace,
            key='PROJB',
            name='Project B',
            created_by=self.user,
        )
        self.status_a = TaskStatus.objects.filter(project=self.project_a, is_done=False).order_by('position', 'id').first()
        if self.status_a is None:
            self.status_a = TaskStatus.objects.create(project=self.project_a, name='To Do', position=100, is_done=False)
        self.status_b = TaskStatus.objects.create(project=self.project_b, name='External status', position=999, is_done=False)

    # Summary: Функция `test_completed_at_cannot_be_before_started_at` проверяет валидность порядка дат.
    def test_completed_at_cannot_be_before_started_at(self):
        started = timezone.now()
        completed = started - timedelta(hours=1)
        ser = TaskSerializer(data={
            'project_id': self.project_a.id,
            'status_id': self.status_a.id,
            'title': 'Новая задача',
            'priority': 2,
            'started_at': started.isoformat(),
            'completed_at': completed.isoformat(),
        })
        self.assertFalse(ser.is_valid())
        self.assertIn('completed_at', ser.errors)

    # Summary: Функция `test_priority_must_be_in_range` проверяет границы приоритета.
    def test_priority_must_be_in_range(self):
        ser = TaskSerializer(data={
            'project_id': self.project_a.id,
            'status_id': self.status_a.id,
            'title': 'Новая задача',
            'priority': 8,
        })
        self.assertFalse(ser.is_valid())
        self.assertIn('priority', ser.errors)


# Summary: Класс `TaskKanbanOrderingAPITests` описывает сценарии API сортировки канбана.
class TaskKanbanOrderingAPITests(TestCase):
    # Summary: Функция `setUp` подготавливает тестовые данные.
    def setUp(self):
        ChatType.objects.get_or_create(id=3, defaults={'code': 'project', 'name': 'Project'})
        self.owner_role, _ = WorkspaceRole.objects.get_or_create(id=1, defaults={'code': 'owner', 'name': 'Owner'})
        self.member_role, _ = WorkspaceRole.objects.get_or_create(id=3, defaults={'code': 'member', 'name': 'Member'})
        self.pm_role, _ = ProjectRole.objects.get_or_create(id=1, defaults={'code': 'manager', 'name': 'Manager'})
        self.pr_member_role, _ = ProjectRole.objects.get_or_create(id=2, defaults={'code': 'member', 'name': 'Member'})

        self.owner = User.objects.create_user(username='owner_kb', email='owner_kb@example.com', password='1')
        self.user = User.objects.create_user(username='user_kb', email='user_kb@example.com', password='1')

        self.workspace = Workspace.objects.create(name='WS Kanban', slug='ws-kanban', created_by=self.owner)
        WorkspaceMember.objects.create(workspace=self.workspace, user=self.owner, role=self.owner_role, is_active=True)
        WorkspaceMember.objects.create(workspace=self.workspace, user=self.user, role=self.member_role, is_active=True)

        self.project = Project.objects.create(workspace=self.workspace, key='KB', name='Kanban Project', created_by=self.owner)
        ProjectMember.objects.create(project=self.project, user=self.owner, role=self.pm_role, is_active=True)
        ProjectMember.objects.create(project=self.project, user=self.user, role=self.pr_member_role, is_active=True)

        self.status_todo = TaskStatus.objects.filter(project=self.project, is_done=False).order_by('position', 'id').first()
        self.status_done = TaskStatus.objects.filter(project=self.project, is_done=True).order_by('position', 'id').first()
        if self.status_todo is None:
            self.status_todo = TaskStatus.objects.create(project=self.project, name='To Do', position=10, is_done=False)
        if self.status_done is None:
            self.status_done = TaskStatus.objects.create(project=self.project, name='Done', position=20, is_done=True)

        self.t1 = Task.objects.create(
            project=self.project,
            status=self.status_todo,
            kanban_order=1,
            title='T1',
            description='',
            priority=2,
            author=self.owner,
            assignee=self.user,
        )
        self.t2 = Task.objects.create(
            project=self.project,
            status=self.status_todo,
            kanban_order=2,
            title='T2',
            description='',
            priority=2,
            author=self.owner,
            assignee=self.user,
        )
        self.t3 = Task.objects.create(
            project=self.project,
            status=self.status_todo,
            kanban_order=3,
            title='T3',
            description='',
            priority=2,
            author=self.owner,
            assignee=self.user,
        )
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    # Summary: Функция `test_reorder_persists_order_in_column` проверяет сохранение порядка в колонке.
    def test_reorder_persists_order_in_column(self):
        response = self.client.post(
            '/api/tasks/reorder/',
            {
                'project_id': self.project.id,
                'status_id': self.status_todo.id,
                'task_ids': [self.t3.id, self.t1.id, self.t2.id],
            },
            format='json',
        )
        self.assertEqual(response.status_code, 200)
        self.t1.refresh_from_db()
        self.t2.refresh_from_db()
        self.t3.refresh_from_db()
        self.assertEqual(self.t3.kanban_order, 1)
        self.assertEqual(self.t1.kanban_order, 2)
        self.assertEqual(self.t2.kanban_order, 3)

    # Summary: Функция `test_change_status_moves_task_to_end_of_target_column` проверяет перемещение в конец колонки.
    def test_change_status_moves_task_to_end_of_target_column(self):
        existing_done = Task.objects.create(
            project=self.project,
            status=self.status_done,
            kanban_order=1,
            title='Done-1',
            description='',
            priority=2,
            author=self.owner,
            assignee=self.user,
        )
        response = self.client.patch(
            f'/api/tasks/{self.t1.id}/change-status/',
            {'status_id': self.status_done.id},
            format='json',
        )
        self.assertEqual(response.status_code, 200)
        self.t1.refresh_from_db()
        existing_done.refresh_from_db()
        self.assertEqual(self.t1.status_id, self.status_done.id)
        self.assertGreater(self.t1.kanban_order, existing_done.kanban_order)


# Summary: Класс `TaskAdvancedFeaturesAPITests` проверяет спринты/эпики/зависимости/SLA/автоматизации/файлы.
class TaskAdvancedFeaturesAPITests(TestCase):
    # Summary: Функция `setUp` подготавливает контекст проекта.
    def setUp(self):
        ChatType.objects.get_or_create(id=3, defaults={'code': 'project', 'name': 'Project'})
        self.owner_role, _ = WorkspaceRole.objects.get_or_create(id=1, defaults={'code': 'owner', 'name': 'Owner'})
        self.pm_role, _ = ProjectRole.objects.get_or_create(id=1, defaults={'code': 'manager', 'name': 'Manager'})

        self.owner = User.objects.create_user(username='owner_adv', email='owner_adv@example.com', password='1')
        self.workspace = Workspace.objects.create(name='WS Adv', slug='ws-adv', created_by=self.owner)
        WorkspaceMember.objects.create(workspace=self.workspace, user=self.owner, role=self.owner_role, is_active=True)
        self.project = Project.objects.create(workspace=self.workspace, key='ADV', name='Advanced', created_by=self.owner)
        ProjectMember.objects.create(project=self.project, user=self.owner, role=self.pm_role, is_active=True)

        self.status_todo = TaskStatus.objects.filter(project=self.project, is_done=False).order_by('position', 'id').first()
        self.status_done = TaskStatus.objects.filter(project=self.project, is_done=True).order_by('position', 'id').first()
        if self.status_todo is None:
            self.status_todo = TaskStatus.objects.create(project=self.project, name='To Do', position=10, is_done=False)
        if self.status_done is None:
            self.status_done = TaskStatus.objects.create(project=self.project, name='Done', position=20, is_done=True)

        self.client = APIClient()
        self.client.force_authenticate(self.owner)

    # Summary: Функция `test_sprint_metrics_and_backlog` проверяет метрики спринта и backlog.
    def test_sprint_metrics_and_backlog(self):
        sprint = Sprint.objects.create(
            project=self.project,
            name='Sprint 1',
            start_date=timezone.now().date() - timedelta(days=2),
            end_date=timezone.now().date() + timedelta(days=3),
            is_active=True,
            created_by=self.owner,
        )
        epic = Epic.objects.create(project=self.project, key='EP1', name='Epic 1', created_by=self.owner)
        Task.objects.create(
            project=self.project,
            status=self.status_done,
            sprint=sprint,
            epic=epic,
            title='Done item',
            description='',
            task_type='feature',
            story_points=5,
            priority=2,
            author=self.owner,
            assignee=self.owner,
            completed_at=timezone.now() - timedelta(hours=2),
        )
        Task.objects.create(
            project=self.project,
            status=self.status_todo,
            sprint=sprint,
            epic=epic,
            title='Open item',
            description='',
            task_type='feature',
            story_points=3,
            priority=2,
            author=self.owner,
            assignee=self.owner,
        )

        metrics = self.client.get(f'/api/tasks/sprints/{sprint.id}/metrics/')
        self.assertEqual(metrics.status_code, 200)
        payload = metrics.json()
        self.assertEqual(payload.get('sprint_id'), sprint.id)
        self.assertIn('burndown', payload)
        self.assertGreaterEqual(payload.get('total_points', 0), 8)

        backlog = self.client.get('/api/tasks/backlog/', {'project_id': self.project.id})
        self.assertEqual(backlog.status_code, 200)
        self.assertEqual(backlog.json().get('project_id'), self.project.id)
        self.assertTrue(len(backlog.json().get('tasks') or []) >= 2)

    # Summary: Функция `test_dependency_graph_returns_critical_path` проверяет граф зависимостей и critical path.
    def test_dependency_graph_returns_critical_path(self):
        t1 = Task.objects.create(project=self.project, status=self.status_todo, title='A', description='', task_type='feature', story_points=2, priority=2, author=self.owner, assignee=self.owner)
        t2 = Task.objects.create(project=self.project, status=self.status_todo, title='B', description='', task_type='feature', story_points=3, priority=2, author=self.owner, assignee=self.owner)
        t3 = Task.objects.create(project=self.project, status=self.status_todo, title='C', description='', task_type='feature', story_points=4, priority=2, author=self.owner, assignee=self.owner)
        TaskDependency.objects.create(from_task=t1, to_task=t2, dependency_type='blocks', created_by=self.owner)
        TaskDependency.objects.create(from_task=t2, to_task=t3, dependency_type='blocks', created_by=self.owner)

        response = self.client.get('/api/tasks/dependencies/graph/', {'project_id': self.project.id})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertFalse(data.get('has_cycle'))
        self.assertEqual(data.get('critical_path_task_ids'), [t1.id, t2.id, t3.id])

    # Summary: Функция `test_automation_rule_applies_on_task_create` проверяет применение automation правила.
    def test_automation_rule_applies_on_task_create(self):
        TaskAutomationRule.objects.create(
            workspace=self.workspace,
            name='Raise priority',
            trigger='task_created',
            conditions={'project_id': self.project.id},
            actions={'set_priority': 4},
            is_active=True,
            created_by=self.owner,
        )
        response = self.client.post(
            '/api/tasks/',
            {
                'project_id': self.project.id,
                'status_id': self.status_todo.id,
                'title': 'Auto task',
                'description': '',
                'priority': 1,
                'assignee_id': self.owner.id,
            },
            format='json',
        )
        self.assertEqual(response.status_code, 201)
        task_id = response.json().get('id')
        task = Task.objects.get(id=task_id)
        self.assertEqual(task.priority, 4)

    # Summary: Функция `test_sla_check_escalates_priority_and_creates_event` проверяет SLA эскалацию.
    def test_sla_check_escalates_priority_and_creates_event(self):
        TaskSLAPolicy.objects.create(
            workspace=self.workspace,
            name='Critical SLA',
            task_type='feature',
            response_hours=0,
            resolve_hours=0,
            warn_before_hours=0,
            auto_escalate_priority=True,
            is_active=True,
            created_by=self.owner,
        )
        task = Task.objects.create(
            project=self.project,
            status=self.status_todo,
            title='SLA task',
            description='',
            task_type='feature',
            story_points=1,
            priority=1,
            author=self.owner,
            assignee=self.owner,
            created_at=timezone.now() - timedelta(hours=5),
        )
        response = self.client.post('/api/tasks/sla-policies/run-check/', {'workspace_id': self.workspace.id}, format='json')
        self.assertEqual(response.status_code, 200)
        task.refresh_from_db()
        self.assertGreaterEqual(task.priority, 2)
        self.assertTrue(TaskSLAEvent.objects.filter(task=task).exists())

    # Summary: Функция `test_attachment_upload_new_version_and_preview` проверяет upload/версии/preview файлов.
    def test_attachment_upload_new_version_and_preview(self):
        task = Task.objects.create(
            project=self.project,
            status=self.status_todo,
            title='File task',
            description='',
            task_type='feature',
            story_points=1,
            priority=2,
            author=self.owner,
            assignee=self.owner,
        )
        f1 = SimpleUploadedFile('doc1.txt', b'hello', content_type='text/plain')
        up = self.client.post('/api/tasks/attachments/upload/', {'task_id': task.id, 'file': f1})
        self.assertEqual(up.status_code, 201, up.content)
        att_id = up.json().get('id')
        self.assertTrue(att_id)

        f2 = SimpleUploadedFile('doc2.txt', b'hello-v2', content_type='text/plain')
        v2 = self.client.post(f'/api/tasks/attachments/{att_id}/new-version/', {'file': f2})
        self.assertEqual(v2.status_code, 200, v2.content)
        self.assertTrue(len(v2.json().get('versions') or []) >= 2)
        self.assertTrue(TaskAttachmentVersion.objects.filter(attachment_id=att_id).count() >= 2)

        prev = self.client.get(f'/api/tasks/attachments/{att_id}/preview/')
        self.assertEqual(prev.status_code, 200)
        self.assertIn(prev.json().get('preview_kind'), ('text', 'binary', 'image', 'pdf', 'table'))
