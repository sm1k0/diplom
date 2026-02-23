from __future__ import annotations

import random
from datetime import timedelta
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from accounts.models import User
from workspaces.models import Workspace, WorkspaceMember, WorkspaceRole
from projects.models import Project, ProjectMember, ProjectRole
from tasks.models import TaskStatus, Task, Tag

# templates (если есть)
try:
    from tasks.models import TaskTemplate, TaskTemplateChecklistItem, TaskTemplateTag
except Exception:
    TaskTemplate = TaskTemplateChecklistItem = TaskTemplateTag = None

# chat (если есть)
try:
    from chat.models import Chat, ChatMember, Message, ChatType, MessageType
except Exception:
    Chat = ChatMember = Message = ChatType = MessageType = None

# notifications (если есть)
try:
    from notifications.models import Notification, NotificationType
except Exception:
    Notification = NotificationType = None


RU_FIRST = ["Илья","Анна","Максим","Светлана","Артём","Мария","Софья","Кирилл","Даниил","Виктория","Егор","Полина","Никита","Алиса","Роман","Ксения","Тимур","Елена","Глеб","Дарья"]
RU_LAST  = ["Иванов","Петров","Сидоров","Смирнова","Кузнецов","Волкова","Орлова","Зайцев","Фёдоров","Морозова","Соколова","Николаев","Андреева","Васильев","Новикова","Павлов","Козлова","Кузьмина","Сергеев","Крылова"]

TASK_TITLES = [
    "Сверстать экран {x}",
    "Починить баг: {x}",
    "Добавить фичу: {x}",
    "Написать тесты: {x}",
    "Рефакторинг: {x}",
    "Оптимизировать запросы: {x}",
    "Сделать документацию: {x}",
    "Собрать релиз: {x}",
    "Добавить фильтры: {x}",
    "Проверить права (RBAC): {x}",
]
TASK_X = [
    "kanban drag&drop", "ws notifications", "шаблоны задач", "поиск", "календарь",
    "activity feed", "профиль", "настройки", "экспорт csv", "импорт csv",
    "комменты тредами", "реакции", "теги", "watchers", "инвайты",
]

CHECKLIST_POOL = [
    "Согласовать требования",
    "Сделать прототип",
    "Реализовать API",
    "Сделать UI",
    "Покрыть тестами",
    "Проверить права доступа",
    "Обновить документацию",
]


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
        # ставим пароль на 1, чтобы все демо логинились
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


# Summary: Функция `ensure_notification_types` реализует сценарий: ensure notification types.
def ensure_notification_types():
    if not NotificationType:
        return
    for code, name in [
        ("task_assigned","Task assigned"),
        ("task_status_changed","Task status changed"),
        ("task_due","Task due"),
        ("task_comment","Task comment"),
        ("chat_message","Chat message"),
        ("mention","Mention"),
    ]:
        NotificationType.objects.get_or_create(code=code, defaults={"name": name})


# Summary: Функция `ensure_statuses` реализует сценарий: ensure statuses.
def ensure_statuses(project: Project, creator: User):
    if TaskStatus.objects.filter(project=project).exists():
        return
    TaskStatus.objects.create(project=project, name="Backlog", position=0, is_done=False, created_by=creator)
    TaskStatus.objects.create(project=project, name="In Progress", position=1, is_done=False, created_by=creator)
    TaskStatus.objects.create(project=project, name="Review", position=2, is_done=False, created_by=creator)
    TaskStatus.objects.create(project=project, name="Done", position=3, is_done=True, created_by=creator)


# Summary: Функция `ensure_tags` реализует сценарий: ensure tags.
def ensure_tags(project: Project):
    palette = ["#FF5C5C","#00E5FF","#7C8CFF","#3DFFB0","#FFB020","#B388FF","#00C2FF","#FF4FD8"]
    names = ["bug","feature","docs","urgent","design","backend","frontend","research"]
    tags = []
    for i, n in enumerate(names):
        t, _ = Tag.objects.get_or_create(project=project, name=n, defaults={"color": palette[i % len(palette)]})
        tags.append(t)
    return tags


# Summary: Функция `create_templates` реализует сценарий: create templates.
def create_templates(project: Project, creator: User, tags: list[Tag], count: int = 6):
    if TaskTemplate is None:
        return
    existing = TaskTemplate.objects.filter(project=project).count()
    need = max(0, count - existing)
    for i in range(need):
        name = f"шаблон-{existing+i+1}"
        tpl = TaskTemplate.objects.create(
            project=project,
            name=name,
            title=f"Типовая задача #{existing+i+1}",
            description="Автосоздано seed_big.py",
            priority=random.choice([1,2,2,3,4]),
            due_days=random.choice([None,1,2,3,5,7,14]),
            created_by=creator,
        )
        # checklist 3-6 items
        items = random.sample(CHECKLIST_POOL, k=random.randint(3,6))
        for pos, it in enumerate(items):
            TaskTemplateChecklistItem.objects.create(template=tpl, content=it, position=pos)
        # tags 1-3
        for tg in random.sample(tags, k=random.randint(1,3)):
            TaskTemplateTag.objects.get_or_create(template=tpl, tag=tg)


# Summary: Функция `ensure_chat_types` реализует сценарий: ensure chat types.
def ensure_chat_types():
    if not ChatType:
        return
    ChatType.objects.get_or_create(code="project", defaults={"name":"Project Chat"})
    ChatType.objects.get_or_create(code="direct", defaults={"name":"Direct"})
    ChatType.objects.get_or_create(code="group", defaults={"name":"Group"})


# Summary: Функция `ensure_message_types` реализует сценарий: ensure message types.
def ensure_message_types():
    if not MessageType:
        return
    MessageType.objects.get_or_create(code="text", defaults={"name":"Text"})
    MessageType.objects.get_or_create(code="system", defaults={"name":"System"})


# Summary: Функция `get_or_create_project_chat` реализует сценарий: get or create project chat.
def get_or_create_project_chat(project: Project, owner: User):
    if not Chat:
        return None
    ct_project = ChatType.objects.get(code="project")
    chat = Chat.objects.filter(project=project, type=ct_project).first()
    if not chat:
        chat = Chat.objects.create(workspace=project.workspace, type=ct_project, project=project,
                                   title=f"{project.key} chat", created_by=owner)
    return chat


# Summary: Функция `get_or_create_direct_chat` реализует сценарий: get or create direct chat.
def get_or_create_direct_chat(ws: Workspace, u1: User, u2: User, creator: User):
    if not Chat:
        return None
    ct_direct = ChatType.objects.get(code="direct")
    chat = Chat.objects.filter(workspace=ws, type=ct_direct).filter(
        Q(direct_user1=u1, direct_user2=u2) | Q(direct_user1=u2, direct_user2=u1)
    ).first()
    if not chat:
        chat = Chat.objects.create(workspace=ws, type=ct_direct, direct_user1=u1, direct_user2=u2, created_by=creator)
    return chat


# Summary: Функция `add_members_to_chat` реализует сценарий: add members to chat.
def add_members_to_chat(chat, users):
    if not ChatMember:
        return
    for u in users:
        ChatMember.objects.get_or_create(chat=chat, user=u, defaults={"role":"member"})


# Summary: Функция `add_messages` реализует сценарий: add messages.
def add_messages(chat, users, n=12):
    if not Message:
        return
    mt_text = MessageType.objects.get(code="text")
    mt_sys = MessageType.objects.get(code="system")
    if Message.objects.filter(chat=chat).exists():
        return
    Message.objects.create(chat=chat, sender=None, type=mt_sys, body="Демо чат создан seed_big.py")
    phrases = [
        "принял", "ок", "сделаю сегодня", "нужно уточнить требования", "проверю позже",
        "скинь скрин", "готово", "завёл задачу", "поправил", "посмотри в kanban",
        "добавил фильтры", "пушнул уведомления",
    ]
    for _ in range(n):
        sender = random.choice(users)
        body = random.choice(phrases)
        Message.objects.create(chat=chat, sender=sender, type=mt_text, body=body)


# Summary: Функция `create_tasks` реализует сценарий: create tasks.
def create_tasks(project: Project, statuses: list[TaskStatus], users: list[User], tags: list[Tag],
                 total: int = 120):
    existing = Task.objects.filter(project=project).count()
    need = max(0, total - existing)
    now = timezone.now()

    for i in range(need):
        title = random.choice(TASK_TITLES).format(x=random.choice(TASK_X))
        title = f"{title} #{existing+i+1}"

        status = random.choices(
            statuses,
            weights=[0.25, 0.35, 0.2, 0.2],
            k=1
        )[0]
        priority = random.choices([1,2,3,4], weights=[0.2,0.45,0.25,0.1], k=1)[0]
        assignee = random.choice(users)

        # дедлайн: часть просрочены, часть сегодня, часть в будущем
        due_roll = random.random()
        if due_roll < 0.15:
            due_at = now - timedelta(days=random.randint(1,10))
        elif due_roll < 0.35:
            due_at = now
        else:
            due_at = now + timedelta(days=random.randint(1,30))

        t = Task.objects.create(
            project=project,
            status=status,
            title=title,
            description="Автоданные для демонстрации (seed_big.py)",
            priority=priority,
            author=random.choice(users),
            assignee=assignee,
            due_at=due_at,
        )
        # теги 0-3
        if hasattr(t, "tags") and random.random() < 0.9:
            t.tags.set(random.sample(tags, k=random.randint(0,3)))


# Summary: Функция `create_fake_notifications` реализует сценарий: create fake notifications.
def create_fake_notifications(users: list[User], per_user: int = 25):
    if not Notification or not NotificationType:
        return
    ensure_notification_types()
    types = list(NotificationType.objects.all())
    for u in users:
        count = Notification.objects.filter(user=u).count()
        need = max(0, per_user - count)
        for i in range(need):
            nt = random.choice(types)
            Notification.objects.create(
                user=u,
                type=nt,
                is_read=(random.random() < 0.6),
                payload={"seed": True, "i": i},
            )


# Summary: Функция `run` реализует сценарий: run.
@transaction.atomic
def run():
    random.seed(42)

    (wr_owner, wr_admin, wr_member, wr_viewer), (pr_manager, pr_member, pr_viewer) = ensure_roles()

    # core users
    owner = upsert_user("owner@tusk.local", "owner", "Илья", "Оунер", True, True)
    admin = upsert_user("admin@tusk.local", "admin", "Анна", "Админ", True, False)
    member = upsert_user("member@tusk.local", "member", "Максим", "Сотрудник", False, False)
    viewer = upsert_user("viewer@tusk.local", "viewer", "Светлана", "Наблюдатель", False, False)

    # more users
    extra_users = []
    for i in range(1, 21):  # +20 человек
        fn = random.choice(RU_FIRST)
        ln = random.choice(RU_LAST)
        username = f"user{i}"
        email = f"user{i}@tusk.local"
        u = upsert_user(email, username, fn, ln, False, False)
        extra_users.append(u)

    all_users = [owner, admin, member, viewer] + extra_users

    ws = Workspace.objects.filter(slug="demo").first()
    if not ws:
        ws = Workspace.objects.create(name="Demo Workspace", slug="demo", created_by=owner)

    # workspace membership
    WorkspaceMember.objects.get_or_create(workspace=ws, user=owner, defaults={"role": wr_owner})
    WorkspaceMember.objects.get_or_create(workspace=ws, user=admin, defaults={"role": wr_admin})
    WorkspaceMember.objects.get_or_create(workspace=ws, user=member, defaults={"role": wr_member})
    WorkspaceMember.objects.get_or_create(workspace=ws, user=viewer, defaults={"role": wr_viewer})

    # всем остальным — member
    for u in extra_users:
        WorkspaceMember.objects.get_or_create(workspace=ws, user=u, defaults={"role": wr_member})

    # projects (много)
    project_specs = [
        ("DIP", "Диплом / Tusk Manager"),
        ("SOC", "Social / задачи"),
        ("API", "Backend API"),
        ("WEB", "Web UI"),
        ("MOB", "Mobile"),
        ("OPS", "DevOps"),
        ("DOC", "Docs"),
        ("QA", "Testing"),
    ]

    projects = []
    for key, name in project_specs:
        p = Project.objects.filter(workspace=ws, key=key).first()
        if not p:
            p = Project.objects.create(workspace=ws, key=key, name=name, created_by=owner, description="Seed project")
        projects.append(p)

    # membership per project (разные роли)
    for p in projects:
        ProjectMember.objects.get_or_create(project=p, user=owner, defaults={"role": pr_manager})
        ProjectMember.objects.get_or_create(project=p, user=admin, defaults={"role": pr_manager})

        # 8 участников на проект
        members = random.sample(extra_users, k=8)
        for u in members[:6]:
            ProjectMember.objects.get_or_create(project=p, user=u, defaults={"role": pr_member})
        for u in members[6:]:
            ProjectMember.objects.get_or_create(project=p, user=u, defaults={"role": pr_viewer})

        # + главный member
        ProjectMember.objects.get_or_create(project=p, user=member, defaults={"role": pr_member})

        ensure_statuses(p, owner)
        tags = ensure_tags(p)

        statuses = list(TaskStatus.objects.filter(project=p).order_by("position"))
        # 120 задач на проект
        create_tasks(p, statuses, [owner, admin, member] + members, tags, total=120)

        # templates 6 на проект
        create_templates(p, admin, tags, count=6)

    # chat seed
    if Chat:
        ensure_chat_types()
        ensure_message_types()

        # project chats
        for p in projects:
            chat = get_or_create_project_chat(p, owner)
            if chat:
                # добавим участников проекта (первые 12)
                pm_users = list(ProjectMember.objects.filter(project=p).select_related("user")[:12].values_list("user", flat=True))
                users = list(User.objects.filter(id__in=pm_users))
                add_members_to_chat(chat, users)
                add_messages(chat, users, n=18)

        # direct chats (10 штук)
        pairs = []
        pool = extra_users[:]
        random.shuffle(pool)
        for i in range(0, min(20, len(pool)-1), 2):
            pairs.append((pool[i], pool[i+1]))

        for u1, u2 in pairs[:10]:
            dchat = get_or_create_direct_chat(ws, u1, u2, owner)
            if dchat:
                add_members_to_chat(dchat, [u1, u2])
                add_messages(dchat, [u1, u2], n=10)

    # fake notifications
    create_fake_notifications(all_users, per_user=30)

    print("✅ BIG seed done.")
    print("логины: owner/admin/member/viewer + user1..user20, пароль всем: 1")


run()
