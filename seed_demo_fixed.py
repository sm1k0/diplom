from __future__ import annotations
from datetime import timedelta
from django.utils import timezone
from django.db import transaction
from django.db.models import Q

from accounts.models import User
from workspaces.models import Workspace, WorkspaceMember, WorkspaceRole
from projects.models import Project, ProjectMember, ProjectRole
from tasks.models import TaskStatus, Task, Tag

try:
    from tasks.models import TaskTemplate, TaskTemplateChecklistItem, TaskTemplateTag
except Exception:
    TaskTemplate = TaskTemplateChecklistItem = TaskTemplateTag = None

try:
    from chat.models import Chat, ChatMember, Message, ChatType, MessageType
except Exception:
    Chat = ChatMember = Message = ChatType = MessageType = None


# Summary: Функция `upsert_user` реализует сценарий: upsert user.
def upsert_user(email: str, username: str, first_name: str, last_name: str,
                is_staff=False, is_superuser=False, password="1") -> User:
    u = User.objects.filter(Q(email=email) | Q(username=username)).first()
    if u:
        u.email = email
        u.username = username
        u.first_name = first_name
        u.last_name = last_name
        u.is_staff = is_staff
        u.is_superuser = is_superuser
        u.is_active = True
        # принудительно ставим пароль "1", чтобы точно логинилось
        u.set_password(password)
        if hasattr(u, "language"):
            u.language = "ru"
        if hasattr(u, "theme"):
            u.theme = "dark"
        u.save()
        return u

    u = User.objects.create_user(
        email=email,
        username=username,
        password=password,
        first_name=first_name,
        last_name=last_name,
    )
    u.is_staff = is_staff
    u.is_superuser = is_superuser
    u.is_active = True
    if hasattr(u, "language"):
        u.language = "ru"
    if hasattr(u, "theme"):
        u.theme = "dark"
    u.save()
    return u


# Summary: Функция `ensure_roles` реализует сценарий: ensure roles.
def ensure_roles():
    wr_owner, _ = WorkspaceRole.objects.get_or_create(code="owner", defaults={"name": "Owner"})
    wr_admin, _ = WorkspaceRole.objects.get_or_create(code="admin", defaults={"name": "Admin"})
    wr_member, _ = WorkspaceRole.objects.get_or_create(code="member", defaults={"name": "Member"})
    wr_viewer, _ = WorkspaceRole.objects.get_or_create(code="viewer", defaults={"name": "Viewer"})

    pr_manager, _ = ProjectRole.objects.get_or_create(code="manager", defaults={"name": "Project Manager"})
    pr_member, _ = ProjectRole.objects.get_or_create(code="member", defaults={"name": "Project Member"})
    pr_viewer, _ = ProjectRole.objects.get_or_create(code="viewer", defaults={"name": "Project Viewer"})
    return (wr_owner, wr_admin, wr_member, wr_viewer), (pr_manager, pr_member, pr_viewer)


# Summary: Функция `ensure_statuses` реализует сценарий: ensure statuses.
def ensure_statuses(project: Project, creator: User):
    if TaskStatus.objects.filter(project=project).exists():
        return
    TaskStatus.objects.create(project=project, name="Backlog", position=0, is_done=False, created_by=creator)
    TaskStatus.objects.create(project=project, name="In Progress", position=1, is_done=False, created_by=creator)
    TaskStatus.objects.create(project=project, name="Review", position=2, is_done=False, created_by=creator)
    TaskStatus.objects.create(project=project, name="Done", position=3, is_done=True, created_by=creator)


# Summary: Функция `seed_project` реализует сценарий: seed project.
def seed_project(project: Project, owner: User, admin: User, member: User):
    ensure_statuses(project, owner)
    statuses = list(TaskStatus.objects.filter(project=project).order_by("position"))
    by_pos = {s.position: s for s in statuses}

    tag_bug, _ = Tag.objects.get_or_create(project=project, name="bug", defaults={"color": "#FF5C5C"})
    tag_feat, _ = Tag.objects.get_or_create(project=project, name="feature", defaults={"color": "#00E5FF"})
    tag_docs, _ = Tag.objects.get_or_create(project=project, name="docs", defaults={"color": "#7C8CFF"})

    now = timezone.now()

    # Summary: Функция `create_task_if_missing` реализует сценарий: create task if missing.
    def create_task_if_missing(title, status, priority, assignee, due_days, tags):
        if Task.objects.filter(project=project, title=title).exists():
            return
        t = Task.objects.create(
            project=project,
            status=status,
            title=title,
            description=f"seed для проекта {project.key}",
            priority=priority,
            author=owner,
            assignee=assignee,
            due_at=(now + timedelta(days=due_days)) if due_days is not None else None,
        )
        if hasattr(t, "tags"):
            t.tags.set(tags)
        return t

    create_task_if_missing("Сверстать Dashboard", by_pos[0], 2, admin, 2, [tag_feat])
    create_task_if_missing("Исправить bug: status_id", by_pos[1], 3, member, 1, [tag_bug])
    create_task_if_missing("Добавить Task Templates", by_pos[2], 2, admin, 3, [tag_feat])
    create_task_if_missing("Документация API", by_pos[3], 1, member, None, [tag_docs])
    create_task_if_missing("Просроченная задача (overdue)", by_pos[1], 4, member, -2, [tag_bug])

    # templates (если есть модели)
    if TaskTemplate and not TaskTemplate.objects.filter(project=project).exists():
        tpl = TaskTemplate.objects.create(
            project=project,
            name="релиз",
            title="Подготовить релиз",
            description="Шаблон релиза",
            priority=3,
            due_days=7,
            created_by=admin,
        )
        TaskTemplateChecklistItem.objects.create(template=tpl, content="Прогнать тесты", position=0)
        TaskTemplateChecklistItem.objects.create(template=tpl, content="Собрать сборку", position=1)
        TaskTemplateChecklistItem.objects.create(template=tpl, content="Обновить changelog", position=2)
        TaskTemplateChecklistItem.objects.create(template=tpl, content="Деплой", position=3)
        TaskTemplateTag.objects.get_or_create(template=tpl, tag=tag_feat)

    # chats (совместимо с direct_user1/direct_user2)
    if Chat:
        ct_project, _ = ChatType.objects.get_or_create(code="project", defaults={"name": "Project Chat"})
        ct_direct, _ = ChatType.objects.get_or_create(code="direct", defaults={"name": "Direct"})
        mt_text, _ = MessageType.objects.get_or_create(code="text", defaults={"name": "Text"})
        mt_system, _ = MessageType.objects.get_or_create(code="system", defaults={"name": "System"})

        # project chat
        pchat = Chat.objects.filter(project=project, type=ct_project).first()
        if not pchat:
            pchat = Chat.objects.create(
                workspace=project.workspace,
                type=ct_project,
                project=project,
                title=f"{project.key} chat",
                created_by=owner,
            )

        for u in (owner, admin, member):
            ChatMember.objects.get_or_create(chat=pchat, user=u, defaults={"role": "member"})

        if not Message.objects.filter(chat=pchat).exists():
            Message.objects.create(chat=pchat, sender=None, type=mt_system, body=f"Чат проекта {project.key} создан")
            Message.objects.create(chat=pchat, sender=owner, type=mt_text, body="Демо сообщение в проектном чате")

        # direct chat — ищем в обе стороны
        dchat = Chat.objects.filter(workspace=project.workspace, type=ct_direct).filter(
            Q(direct_user1=owner, direct_user2=member) | Q(direct_user1=member, direct_user2=owner)
        ).first()

        if not dchat:
            dchat = Chat.objects.create(
                workspace=project.workspace,
                type=ct_direct,
                direct_user1=owner,
                direct_user2=member,
                created_by=owner,
            )

        for u in (owner, member):
            ChatMember.objects.get_or_create(chat=dchat, user=u, defaults={"role": "member"})

        if not Message.objects.filter(chat=dchat).exists():
            Message.objects.create(chat=dchat, sender=owner, type=mt_text, body="Демо диалог 1:1")
            Message.objects.create(chat=dchat, sender=member, type=mt_text, body="Ок 👍")


# Summary: Функция `run` реализует сценарий: run.
@transaction.atomic
def run():
    (wr_owner, wr_admin, wr_member, wr_viewer), (pr_manager, pr_member, pr_viewer) = ensure_roles()

    owner = upsert_user("owner@tusk.local", "owner", "Илья", "Оунер", True, True)
    admin = upsert_user("admin@tusk.local", "admin", "Анна", "Админ", True, False)
    member = upsert_user("member@tusk.local", "member", "Максим", "Сотрудник", False, False)
    viewer = upsert_user("viewer@tusk.local", "viewer", "Светлана", "Наблюдатель", False, False)

    ws = Workspace.objects.filter(slug="demo").first()
    if not ws:
        ws = Workspace.objects.create(name="Demo Workspace", slug="demo", created_by=owner)

    WorkspaceMember.objects.get_or_create(workspace=ws, user=owner, defaults={"role": wr_owner})
    WorkspaceMember.objects.get_or_create(workspace=ws, user=admin, defaults={"role": wr_admin})
    WorkspaceMember.objects.get_or_create(workspace=ws, user=member, defaults={"role": wr_member})
    WorkspaceMember.objects.get_or_create(workspace=ws, user=viewer, defaults={"role": wr_viewer})

    p1 = Project.objects.filter(workspace=ws, key="DIP").first()
    if not p1:
        p1 = Project.objects.create(workspace=ws, key="DIP", name="Диплом / Tusk Manager", created_by=owner)

    p2 = Project.objects.filter(workspace=ws, key="SOC").first()
    if not p2:
        p2 = Project.objects.create(workspace=ws, key="SOC", name="Social / задачи", created_by=owner)

    ProjectMember.objects.get_or_create(project=p1, user=owner, defaults={"role": pr_manager})
    ProjectMember.objects.get_or_create(project=p1, user=admin, defaults={"role": pr_manager})
    ProjectMember.objects.get_or_create(project=p1, user=member, defaults={"role": pr_member})
    ProjectMember.objects.get_or_create(project=p1, user=viewer, defaults={"role": pr_viewer})

    ProjectMember.objects.get_or_create(project=p2, user=owner, defaults={"role": pr_manager})
    ProjectMember.objects.get_or_create(project=p2, user=member, defaults={"role": pr_member})

    seed_project(p1, owner, admin, member)
    seed_project(p2, owner, admin, member)

    print("✅ seed ok. логины: owner/admin/member/viewer пароль: 1")


run()
