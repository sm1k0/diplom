from __future__ import annotations

from datetime import timedelta
from typing import Any

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.http import HttpRequest, HttpResponse
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils import translation
from django.views.decorators.csrf import ensure_csrf_cookie

from accounts.security import record_login_event
from chat.models import Chat, ChatMember, Message
from workspaces.models import Workspace, WorkspaceMember
from workspaces.role_permissions import has_workspace_permission

from .forms import RegisterForm, SettingsForm


# Summary: Служебная функция `_has_any_workspace_permission` выполняет внутренний шаг обработки данных.
def _has_any_workspace_permission(user, code: str) -> bool:
    ws_ids = set(
        WorkspaceMember.objects.filter(
            user=user,
            is_active=True,
        ).values_list('workspace_id', flat=True)
    )
    ws_ids.update(Workspace.objects.filter(created_by=user).values_list('id', flat=True))
    for ws_id in ws_ids:
        if has_workspace_permission(user, int(ws_id), code):
            return True
    return False


# Summary: Служебная функция `_can_open_admin_panel` выполняет внутренний шаг обработки данных.
def _can_open_admin_panel(user) -> bool:
    return (
        _has_any_workspace_permission(user, 'workspace.members.manage')
        or _has_any_workspace_permission(user, 'workspace.invites.manage')
        or _has_any_workspace_permission(user, 'workspace.roles.permissions.manage')
        or _has_any_workspace_permission(user, 'audit.view')
    )


# Summary: Функция `home` реализует сценарий: home.
def home(request: HttpRequest) -> HttpResponse:
    if request.user.is_authenticated:
        return redirect("ui:dashboard")
    return redirect("ui:login")


# Summary: Функция `login_view` реализует сценарий: login view.
def login_view(request: HttpRequest) -> HttpResponse:
    if request.user.is_authenticated:
        return redirect("ui:dashboard")

    form = AuthenticationForm(request, data=request.POST or None)
    form.fields['username'].widget.attrs.update({'class':'input','placeholder':'username'})
    form.fields['password'].widget.attrs.update({'class':'input','placeholder':'••••••••'})
    if request.method == "POST" and form.is_valid():
        user = form.get_user()
        login(request, user)
        try:
            record_login_event(user, request)
        except Exception:
            pass
        return redirect("ui:dashboard")

    return render(request, "siteui/auth/login.html", {"form": form})


# Summary: Функция `logout_view` реализует сценарий: logout view.
def logout_view(request: HttpRequest) -> HttpResponse:
    logout(request)
    return redirect("ui:login")


# Summary: Функция `register_view` реализует сценарий: register view.
def register_view(request: HttpRequest) -> HttpResponse:
    if request.user.is_authenticated:
        return redirect("ui:dashboard")

    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        return redirect("ui:dashboard")

    return render(request, "siteui/auth/register.html", {"form": form})


# Summary: Функция `forgot_password_view` реализует сценарий: forgot password view.
def forgot_password_view(request: HttpRequest) -> HttpResponse:
    # UI only (reset flow can be implemented via email later)
    return render(request, "siteui/auth/forgot.html")


# Summary: Функция `dashboard` реализует сценарий: dashboard.
@login_required
@ensure_csrf_cookie
def dashboard(request: HttpRequest) -> HttpResponse:
    # SPA shell, data loaded via fetch from DRF
    return render(request, "siteui/app/dashboard.html")


# Summary: Функция `tasks_list` реализует сценарий: tasks list.
@login_required
@ensure_csrf_cookie
def tasks_list(request: HttpRequest) -> HttpResponse:
    if not _has_any_workspace_permission(request.user, 'task.view'):
        raise Http404()
    return render(request, "siteui/app/tasks_list.html")


# Summary: Функция `tasks_kanban` реализует сценарий: tasks kanban.
@login_required
@ensure_csrf_cookie
def tasks_kanban(request: HttpRequest) -> HttpResponse:
    if not _has_any_workspace_permission(request.user, 'task.view'):
        raise Http404()
    return render(request, "siteui/app/tasks_kanban.html")


# Summary: Функция `task_detail` реализует сценарий: task detail.
@login_required
@ensure_csrf_cookie
def task_detail(request: HttpRequest, task_id: int) -> HttpResponse:
    if not _has_any_workspace_permission(request.user, 'task.view'):
        raise Http404()
    return render(request, "siteui/app/task_detail.html", {"task_id": task_id})


# Summary: Функция `task_create` реализует сценарий: task create.
@login_required
@ensure_csrf_cookie
def task_create(request: HttpRequest) -> HttpResponse:
    # UI only. Real create is via API.
    if not _has_any_workspace_permission(request.user, 'task.create'):
        raise Http404()
    return render(request, "siteui/app/task_form.html", {"mode": "create"})


# Summary: Функция `search_view` реализует сценарий: search view.
@login_required
@ensure_csrf_cookie
def search_view(request: HttpRequest) -> HttpResponse:
    # SPA-like: results are loaded via fetch from /api/reports/search/
    return render(request, "siteui/app/search.html")


# Summary: Функция `projects_list` реализует сценарий: projects list.
@login_required
@ensure_csrf_cookie
def projects_list(request: HttpRequest) -> HttpResponse:
    if not _has_any_workspace_permission(request.user, 'project.view'):
        raise Http404()
    return render(request, "siteui/app/projects_list.html")


# Summary: Функция `project_detail` реализует сценарий: project detail.
@login_required
@ensure_csrf_cookie
def project_detail(request: HttpRequest, project_id: int) -> HttpResponse:
    if not _has_any_workspace_permission(request.user, 'project.view'):
        raise Http404()
    return render(request, "siteui/app/project_detail.html", {"project_id": project_id})


# Summary: Функция `analytics_view` реализует сценарий: analytics view.
@login_required
@ensure_csrf_cookie
def analytics_view(request: HttpRequest) -> HttpResponse:
    if not _has_any_workspace_permission(request.user, 'reports.view'):
        raise Http404()
    return render(request, "siteui/app/analytics.html")


# Summary: Функция `analytics_ai_view` реализует сценарий: analytics ai view.
@login_required
@ensure_csrf_cookie
def analytics_ai_view(request: HttpRequest) -> HttpResponse:
    if not _has_any_workspace_permission(request.user, 'ai.analytics.view'):
        raise Http404()
    return render(request, "siteui/app/analytics_ai.html")


# Summary: Функция `calendar_view` реализует сценарий: calendar view.
@login_required
@ensure_csrf_cookie
def calendar_view(request: HttpRequest) -> HttpResponse:
    return render(request, "siteui/app/calendar.html")


# Summary: Функция `notifications_view` реализует сценарий: notifications view.
@login_required
@ensure_csrf_cookie
def notifications_view(request: HttpRequest) -> HttpResponse:
    return render(request, "siteui/app/notifications.html")


# Summary: Функция `admin_panel_view` реализует сценарий: admin panel view.
@login_required
@ensure_csrf_cookie
def admin_panel_view(request: HttpRequest) -> HttpResponse:
    # Custom in-app admin panel (workspace admin/owner). Data loaded via API.
    # Gate UI as well (API is also protected).
    if not _can_open_admin_panel(request.user):
        raise Http404()
    return render(request, "siteui/app/admin_panel.html")


# Summary: Функция `messages_view` реализует сценарий: messages view.
@login_required
@ensure_csrf_cookie
def messages_view(request: HttpRequest) -> HttpResponse:
    if not _has_any_workspace_permission(request.user, 'chat.view'):
        raise Http404()
    # real chats from DB
    user = request.user
    memberships = (
        ChatMember.objects
        .filter(user=user)
        .select_related('chat', 'chat__direct_user1', 'chat__direct_user2', 'chat__project')
        .order_by('-joined_at')
    )

    chat_ids = [m.chat_id for m in memberships]
    active_chat_id = request.GET.get('chat')
    if active_chat_id:
        try:
            active_chat_id = int(active_chat_id)
        except Exception:
            active_chat_id = None
    if not active_chat_id and chat_ids:
        active_chat_id = chat_ids[0]

    chats_payload = []
    # fetch last message per chat (simple, good enough for diploma)
    last_messages = {}
    if chat_ids:
        for msg in (
            Message.objects.filter(chat_id__in=chat_ids, deleted_at__isnull=True)
            .order_by('chat_id', '-created_at')
        ):
            if msg.chat_id not in last_messages:
                last_messages[msg.chat_id] = msg

    for m in memberships:
        chat = m.chat
        title = chat.title
        chat_avatar_url = ''
        chat_avatar_label = ''
        if not title and chat.type_id == 1:
            # direct chat: show other participant
            other = chat.direct_user2 if chat.direct_user1_id == user.id else chat.direct_user1
            title = f"ЛС: {other.username}" if other else "Личный чат"
            if other:
                chat_avatar_url = (other.avatar_url or '').strip()
                chat_avatar_label = (other.first_name or other.username or '')[:1].upper()
        elif not title and chat.type_id == 3 and chat.project_id:
            title = f"Проект: {chat.project.key}" if chat.project else f"Проект #{chat.project_id}"
        if not chat_avatar_label:
            chat_avatar_label = (title or 'Ч')[:1].upper()

        last = last_messages.get(chat.id)
        last_text = last.body[:64] if last else ""

        # unread count (by last_read_message)
        unread = 0
        if m.last_read_message_id:
            unread = Message.objects.filter(
                chat_id=chat.id,
                deleted_at__isnull=True,
                id__gt=m.last_read_message_id,
            ).exclude(sender_id=user.id).count()
        else:
            unread = Message.objects.filter(
                chat_id=chat.id,
                deleted_at__isnull=True,
            ).exclude(sender_id=user.id).count()

        chats_payload.append({
            'id': chat.id,
            'title': title,
            'last': last_text,
            'unread': unread,
            'avatar_url': chat_avatar_url,
            'avatar_label': chat_avatar_label,
        })

    active_chat = None
    thread = []
    if active_chat_id:
        active_chat = Chat.objects.filter(id=active_chat_id, members__user=user).first()
        if active_chat:
            msgs = (
                Message.objects
                .filter(chat=active_chat, deleted_at__isnull=True)
                .select_related('sender')
                .order_by('-created_at')[:80]
            )
            msgs = reversed(list(msgs))
            for msg in msgs:
                sender = msg.sender
                sender_name = 'System'
                sender_avatar_url = ''
                sender_avatar_label = 'S'
                if sender:
                    sender_name = f"{(sender.first_name or '').strip()} {(sender.last_name or '').strip()}".strip() or sender.username
                    sender_avatar_url = (sender.avatar_url or '').strip()
                    sender_avatar_label = (sender.first_name or sender.username or 'U')[:1].upper()
                thread.append({
                    'id': msg.id,
                    'me': msg.sender_id == user.id,
                    'name': sender_name,
                    'avatar_url': sender_avatar_url,
                    'avatar_label': sender_avatar_label,
                    'time': msg.created_at.strftime('%H:%M'),
                    'text': msg.body,
                })

            # mark as read (set last_read_message)
            last_id = thread[-1]['id'] if thread else None
            if last_id:
                ChatMember.objects.filter(chat=active_chat, user=user).update(last_read_message_id=last_id, last_read_at=timezone.now())

    return render(
        request,
        "siteui/app/messages.html",
        {
            "chats": chats_payload,
            "thread": thread,
            "active_chat": active_chat,
        },
    )


# Summary: Функция `profile_view` реализует сценарий: profile view.
@login_required
@ensure_csrf_cookie
def profile_view(request: HttpRequest) -> HttpResponse:
    return render(request, "siteui/app/profile.html")


# Summary: Функция `settings_view` реализует сценарий: settings view.
@login_required
@ensure_csrf_cookie
def settings_view(request: HttpRequest) -> HttpResponse:
    user = request.user
    form = SettingsForm(request.POST or None, instance=user)
    if request.method == 'POST' and form.is_valid():
        saved_user = form.save()
        lang = getattr(saved_user, 'language', None) or getattr(user, 'language', None)
        # Apply language immediately
        if lang:
            translation.activate(lang)
            request.LANGUAGE_CODE = lang
        messages.success(request, "Настройки сохранены")
        resp = redirect('ui:settings')
        if lang:
            resp.set_cookie(
                settings.LANGUAGE_COOKIE_NAME,
                lang,
                max_age=getattr(settings, 'LANGUAGE_COOKIE_AGE', None),
                path=getattr(settings, 'LANGUAGE_COOKIE_PATH', '/'),
                domain=getattr(settings, 'LANGUAGE_COOKIE_DOMAIN', None),
                secure=getattr(settings, 'LANGUAGE_COOKIE_SECURE', False),
                httponly=getattr(settings, 'LANGUAGE_COOKIE_HTTPONLY', False),
                samesite=getattr(settings, 'LANGUAGE_COOKIE_SAMESITE', None),
            )
        return resp

    return render(request, "siteui/app/settings.html", {'form': form})
