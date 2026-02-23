from __future__ import annotations

from workspaces.models import Workspace, WorkspaceMember
from workspaces.role_permissions import has_workspace_permission


# Summary: Служебная функция `_workspace_ids_for_user` выполняет внутренний шаг обработки данных.
def _workspace_ids_for_user(user):
    member_ids = WorkspaceMember.objects.filter(
        user=user,
        is_active=True,
    ).values_list('workspace_id', flat=True)
    creator_ids = Workspace.objects.filter(created_by=user).values_list('id', flat=True)
    return {int(x) for x in list(member_ids) + list(creator_ids)}


# Summary: Служебная функция `_has_any_workspace_permission` выполняет внутренний шаг обработки данных.
def _has_any_workspace_permission(user, code: str) -> bool:
    ws_ids = _workspace_ids_for_user(user)
    for ws_id in ws_ids:
        if has_workspace_permission(user, int(ws_id), code):
            return True
    return False


# Summary: Служебная функция `_collect_workspace_permissions` выполняет внутренний шаг обработки данных.
def _collect_workspace_permissions(user, codes):
    ws_ids = _workspace_ids_for_user(user)
    out = {str(c): False for c in (codes or [])}
    if not ws_ids:
        return out
    for code in list(out.keys()):
        out[code] = any(has_workspace_permission(user, int(ws_id), code) for ws_id in ws_ids)
    return out


# Summary: Функция `ui_flags` реализует сценарий: ui flags.
def ui_flags(request):
    """Template flags.

    - UI_IS_ADMIN: user is workspace owner/admin in at least one workspace.
    - UI_CAN_REPORTS_VIEW: user can open analytics pages in at least one workspace.
    - UI_CAN_REPORTS_EXPORT: user can export reports in at least one workspace.
    """
    user = getattr(request, 'user', None)
    if not user or not getattr(user, 'is_authenticated', False):
        return {}

    managed_codes = [
        'workspace.members.manage',
        'workspace.invites.manage',
        'workspace.roles.permissions.manage',
        'workspace.role_templates.manage',
        'workspace.settings.manage',
        'audit.view',
        'project.view',
        'project.create',
        'project.update',
        'project.delete',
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
        'task.attachment.version.manage',
        'task.attachment.preview.view',
        'task.template.manage',
        'task.block.manage',
        'task.dependency.view',
        'task.dependency.manage',
        'epic.manage',
        'sprint.view',
        'sprint.manage',
        'kanban.columns.manage',
        'automation.rules.manage',
        'sla.manage',
        'reports.view',
        'ai.analytics.view',
        'reports.export',
        'chat.view',
        'chat.create',
        'chat.message.send',
        'security.2fa.manage',
        'security.sessions.manage',
    ]
    perms = _collect_workspace_permissions(user, managed_codes)

    is_role_admin = WorkspaceMember.objects.filter(
        user=user,
        is_active=True,
        role__code__in=('owner', 'admin'),
    ).exists()
    can_members_manage = bool(perms.get('workspace.members.manage'))
    can_invites_manage = bool(perms.get('workspace.invites.manage'))
    can_perms_manage = bool(perms.get('workspace.roles.permissions.manage'))
    can_audit_view = bool(perms.get('audit.view'))
    can_project_view = bool(perms.get('project.view'))
    can_task_view = bool(perms.get('task.view'))
    can_chat_view = bool(perms.get('chat.view'))
    can_reports_view = bool(perms.get('reports.view'))
    can_ai_analytics_view = bool(perms.get('ai.analytics.view'))
    can_reports_export = bool(perms.get('reports.export'))
    can_admin_panel = is_role_admin or can_members_manage or can_invites_manage or can_perms_manage or can_audit_view

    return {
        'UI_IS_ADMIN': can_admin_panel,
        'UI_ROLE_IS_ADMIN': is_role_admin,
        'UI_CAN_ADMIN_PANEL': can_admin_panel,
        'UI_CAN_WORKSPACE_MEMBERS_MANAGE': can_members_manage,
        'UI_CAN_WORKSPACE_INVITES_MANAGE': can_invites_manage,
        'UI_CAN_WORKSPACE_PERMS_MANAGE': can_perms_manage,
        'UI_CAN_WORKSPACE_SETTINGS_MANAGE': bool(perms.get('workspace.settings.manage')),
        'UI_CAN_WORKSPACE_ROLE_TEMPLATES_MANAGE': bool(perms.get('workspace.role_templates.manage')),
        'UI_CAN_AUDIT_VIEW': can_audit_view,
        'UI_CAN_PROJECT_VIEW': can_project_view,
        'UI_CAN_PROJECT_CREATE': bool(perms.get('project.create')),
        'UI_CAN_PROJECT_UPDATE': bool(perms.get('project.update')),
        'UI_CAN_PROJECT_DELETE': bool(perms.get('project.delete')),
        'UI_CAN_PROJECT_MEMBERS_MANAGE': bool(perms.get('project.members.manage')),
        'UI_CAN_TASK_VIEW': can_task_view,
        'UI_CAN_TASK_CREATE': bool(perms.get('task.create')),
        'UI_CAN_TASK_UPDATE': bool(perms.get('task.update')),
        'UI_CAN_TASK_DELETE': bool(perms.get('task.delete')),
        'UI_CAN_TASK_MOVE': bool(perms.get('task.move')),
        'UI_CAN_TASK_COMMENT_CREATE': bool(perms.get('task.comment.create')),
        'UI_CAN_TASK_COMMENT_DELETE': bool(perms.get('task.comment.delete')),
        'UI_CAN_TASK_ATTACHMENT_UPLOAD': bool(perms.get('task.attachment.upload')),
        'UI_CAN_TASK_ATTACHMENT_DELETE': bool(perms.get('task.attachment.delete')),
        'UI_CAN_TASK_ATTACHMENT_VERSION_MANAGE': bool(perms.get('task.attachment.version.manage')),
        'UI_CAN_TASK_ATTACHMENT_PREVIEW_VIEW': bool(perms.get('task.attachment.preview.view')),
        'UI_CAN_TASK_TEMPLATE_MANAGE': bool(perms.get('task.template.manage')),
        'UI_CAN_TASK_BLOCK_MANAGE': bool(perms.get('task.block.manage')),
        'UI_CAN_TASK_DEPENDENCY_VIEW': bool(perms.get('task.dependency.view')),
        'UI_CAN_TASK_DEPENDENCY_MANAGE': bool(perms.get('task.dependency.manage')),
        'UI_CAN_EPIC_MANAGE': bool(perms.get('epic.manage')),
        'UI_CAN_SPRINT_VIEW': bool(perms.get('sprint.view')),
        'UI_CAN_SPRINT_MANAGE': bool(perms.get('sprint.manage')),
        'UI_CAN_KANBAN_MANAGE': bool(perms.get('kanban.columns.manage')),
        'UI_CAN_AUTOMATION_RULES_MANAGE': bool(perms.get('automation.rules.manage')),
        'UI_CAN_SLA_MANAGE': bool(perms.get('sla.manage')),
        'UI_CAN_REPORTS_VIEW': can_reports_view,
        'UI_CAN_AI_ANALYTICS_VIEW': can_ai_analytics_view,
        'UI_CAN_REPORTS_EXPORT': can_reports_export,
        'UI_CAN_CHAT_VIEW': can_chat_view,
        'UI_CAN_CHAT_CREATE': bool(perms.get('chat.create')),
        'UI_CAN_CHAT_SEND': bool(perms.get('chat.message.send')),
        'UI_CAN_SECURITY_2FA_MANAGE': bool(perms.get('security.2fa.manage')),
        'UI_CAN_SECURITY_SESSIONS_MANAGE': bool(perms.get('security.sessions.manage')),
    }
