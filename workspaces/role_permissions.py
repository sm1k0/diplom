from __future__ import annotations

from typing import Dict, List, Set

from .models import Workspace, WorkspaceMember, WorkspaceRole, WorkspaceRolePermission


PERMISSION_CATALOG: List[Dict[str, str]] = [
    {'code': 'workspace.members.manage', 'label': 'Управлять участниками workspace', 'group': 'Workspace'},
    {'code': 'workspace.invites.manage', 'label': 'Управлять инвайтами workspace', 'group': 'Workspace'},
    {'code': 'workspace.roles.permissions.manage', 'label': 'Настраивать матрицу прав', 'group': 'Workspace'},
    {'code': 'workspace.settings.manage', 'label': 'Изменять настройки workspace', 'group': 'Workspace'},
    {'code': 'audit.view', 'label': 'Смотреть аудит workspace', 'group': 'Workspace'},

    {'code': 'project.view', 'label': 'Смотреть проекты', 'group': 'Projects'},
    {'code': 'project.create', 'label': 'Создавать проекты', 'group': 'Projects'},
    {'code': 'project.update', 'label': 'Редактировать проекты', 'group': 'Projects'},
    {'code': 'project.delete', 'label': 'Удалять проекты', 'group': 'Projects'},
    {'code': 'project.members.manage', 'label': 'Управлять участниками проекта', 'group': 'Projects'},

    {'code': 'task.view', 'label': 'Смотреть задачи и канбан', 'group': 'Tasks'},
    {'code': 'task.create', 'label': 'Создавать задачи', 'group': 'Tasks'},
    {'code': 'task.update', 'label': 'Редактировать задачи', 'group': 'Tasks'},
    {'code': 'task.delete', 'label': 'Удалять задачи', 'group': 'Tasks'},
    {'code': 'task.move', 'label': 'Перемещать задачи по колонкам', 'group': 'Tasks'},
    {'code': 'task.comment.create', 'label': 'Добавлять комментарии к задачам', 'group': 'Tasks'},
    {'code': 'task.comment.delete', 'label': 'Удалять комментарии задач', 'group': 'Tasks'},
    {'code': 'task.attachment.upload', 'label': 'Добавлять файлы к задачам', 'group': 'Tasks'},
    {'code': 'task.attachment.delete', 'label': 'Удалять файлы из задач', 'group': 'Tasks'},
    {'code': 'task.attachment.version.manage', 'label': 'Управлять версиями файлов задач', 'group': 'Tasks'},
    {'code': 'task.attachment.preview.view', 'label': 'Смотреть предпросмотр файлов задач', 'group': 'Tasks'},
    {'code': 'task.template.manage', 'label': 'Управлять шаблонами задач', 'group': 'Tasks'},
    {'code': 'task.block.manage', 'label': 'Блокировать/разблокировать задачи', 'group': 'Tasks'},
    {'code': 'task.dependency.view', 'label': 'Смотреть зависимости задач и critical path', 'group': 'Tasks'},
    {'code': 'task.dependency.manage', 'label': 'Управлять зависимостями задач', 'group': 'Tasks'},
    {'code': 'epic.manage', 'label': 'Управлять эпиками', 'group': 'Tasks'},
    {'code': 'sprint.view', 'label': 'Смотреть метрики спринтов', 'group': 'Tasks'},
    {'code': 'sprint.manage', 'label': 'Управлять спринтами и backlog', 'group': 'Tasks'},
    {'code': 'kanban.columns.manage', 'label': 'Настраивать колонки канбана', 'group': 'Tasks'},
    {'code': 'automation.rules.manage', 'label': 'Управлять автоматизациями задач', 'group': 'Tasks'},
    {'code': 'sla.manage', 'label': 'Управлять SLA и эскалациями', 'group': 'Tasks'},

    {'code': 'reports.view', 'label': 'Смотреть аналитику', 'group': 'Reports'},
    {'code': 'ai.analytics.view', 'label': 'Смотреть AI-аналитику', 'group': 'Reports'},
    {'code': 'reports.export', 'label': 'Скачивать отчеты (docx/xlsx/csv)', 'group': 'Reports'},

    {'code': 'chat.view', 'label': 'Смотреть чаты и сообщения', 'group': 'Chat'},
    {'code': 'chat.create', 'label': 'Создавать чаты', 'group': 'Chat'},
    {'code': 'chat.message.send', 'label': 'Отправлять сообщения в чатах', 'group': 'Chat'},

    {'code': 'workspace.role_templates.manage', 'label': 'Применять шаблоны матрицы прав', 'group': 'Security'},
    {'code': 'security.2fa.manage', 'label': 'Управлять 2FA', 'group': 'Security'},
    {'code': 'security.sessions.manage', 'label': 'Управлять сессиями', 'group': 'Security'},
]

_ALL_CODES: Set[str] = {x['code'] for x in PERMISSION_CATALOG}

ROLE_DEFAULTS: Dict[str, Set[str]] = {
    'owner': set(_ALL_CODES),
    'admin': set(_ALL_CODES),
    'member': {
        'project.view',
        'task.create',
        'task.view',
        'task.update',
        'task.move',
        'task.comment.create',
        'task.attachment.upload',
        'task.attachment.version.manage',
        'task.attachment.preview.view',
        'task.dependency.view',
        'sprint.view',
        'reports.view',
        'ai.analytics.view',
        'reports.export',
        'chat.view',
        'chat.create',
        'chat.message.send',
        'security.2fa.manage',
        'security.sessions.manage',
    },
    'viewer': {
        'project.view',
        'task.view',
        'task.attachment.preview.view',
        'task.dependency.view',
        'sprint.view',
        'reports.view',
        'ai.analytics.view',
        'chat.view',
    },
}


# Summary: Функция `permission_codes` реализует сценарий: permission codes.
def permission_codes() -> Set[str]:
    return set(_ALL_CODES)


# Summary: Функция `permission_catalog` реализует сценарий: permission catalog.
def permission_catalog() -> List[Dict[str, str]]:
    return [dict(x) for x in PERMISSION_CATALOG]


# Summary: Функция `default_permissions_for_role` реализует сценарий: default permissions for role.
def default_permissions_for_role(role_code: str) -> Set[str]:
    return set(ROLE_DEFAULTS.get(str(role_code or ''), set()))


# Summary: Функция `has_workspace_permission` реализует сценарий: has workspace permission.
def has_workspace_permission(user, workspace_id: int, code: str) -> bool:
    if not user or not getattr(user, 'is_authenticated', False):
        return False
    code = str(code or '').strip()
    if not code:
        return False
    if code not in _ALL_CODES:
        return False
    # system admins always have access to workspace actions
    if getattr(user, 'is_superuser', False) or getattr(user, 'is_staff', False):
        return True
    # creator keeps manage access even if membership data became inconsistent
    if Workspace.objects.filter(id=workspace_id, created_by=user).exists():
        return True

    wm = (
        WorkspaceMember.objects
        .filter(workspace_id=workspace_id, user=user, is_active=True)
        .select_related('role')
        .first()
    )
    if not wm or not wm.role:
        return False
    role_code = str(getattr(wm.role, 'code', '') or '').strip().lower()
    role_id = int(getattr(wm, 'role_id', 0) or 0)
    is_owner = role_code == 'owner' or role_id == 1
    is_admin = role_code == 'admin' or role_id == 2
    # owner should never lose access to critical workspace actions
    if is_owner:
        return True

    override = (
        WorkspaceRolePermission.objects
        .filter(workspace_id=workspace_id, role_id=wm.role_id, code=code)
        .values_list('is_enabled', flat=True)
        .first()
    )
    if override is not None:
        return bool(override)
    if is_admin:
        return True
    return code in default_permissions_for_role(role_code)


# Summary: Функция `workspace_permission_matrix` реализует сценарий: workspace permission matrix.
def workspace_permission_matrix(workspace_id: int) -> Dict[str, list]:
    roles = list(WorkspaceRole.objects.order_by('id').values('id', 'code', 'name'))
    catalog = permission_catalog()
    override_rows = list(
        WorkspaceRolePermission.objects
        .filter(workspace_id=workspace_id, code__in=[x['code'] for x in catalog])
        .values('role_id', 'code', 'is_enabled')
    )
    override_map = {(int(x['role_id']), str(x['code'])): bool(x['is_enabled']) for x in override_rows}

    out = []
    for p in catalog:
        code = p['code']
        row = {'code': code, 'label': p['label'], 'group': p['group'], 'roles': []}
        for r in roles:
            role_id = int(r['id'])
            role_code = str(r['code'])
            default_enabled = code in default_permissions_for_role(role_code)
            is_enabled = override_map.get((role_id, code), default_enabled)
            row['roles'].append({
                'role_id': role_id,
                'role_code': role_code,
                'is_enabled': bool(is_enabled),
                'default_enabled': bool(default_enabled),
                'is_overridden': (role_id, code) in override_map,
            })
        out.append(row)

    return {'roles': roles, 'permissions': out}
