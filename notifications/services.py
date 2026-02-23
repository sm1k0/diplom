from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable, Optional

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.contrib.auth import get_user_model
from django.utils import timezone

from .models import Notification, NotificationType


User = get_user_model()


MENTION_RE = re.compile(r'(?<!\w)@([A-Za-z0-9_\.\-]{1,64})')


# Summary: Класс `NotifPayload` описывает сущность и связанную с ней логику.
@dataclass
class NotifPayload:
    title: str
    type_code: str
    payload: dict


# Summary: Служебная функция `_get_type` выполняет внутренний шаг обработки данных.
def _get_type(code: str) -> NotificationType:
    return NotificationType.objects.get(code=code)


# Summary: Функция `create_notification` реализует сценарий: create notification.
def create_notification(
    *,
    user_id: int,
    type_code: str,
    payload: dict,
    is_read: bool = False,
) -> Notification:
    ntype = _get_type(type_code)
    return Notification.objects.create(
        user_id=user_id,
        type=ntype,
        is_read=is_read,
        payload=payload or {},
    )


# Summary: Функция `push_notification` реализует сценарий: push notification.
def push_notification(*, user_id: int, notification: Notification, title: str, type_code: str):
    """Push one notification to the user's websocket group."""
    channel_layer = get_channel_layer()
    if not channel_layer:
        return

    async_to_sync(channel_layer.group_send)(
        f'notif_user_{user_id}',
        {
            'type': 'notif.event',
            'payload': {
                'id': notification.id,
                'title': title,
                'type_code': type_code,
                'is_read': notification.is_read,
                'payload': notification.payload,
                'created_at': notification.created_at.isoformat(),
            },
        },
    )


# Summary: Функция `create_and_push` реализует сценарий: create and push.
def create_and_push(
    *,
    user_id: int,
    type_code: str,
    title: str,
    payload: Optional[dict] = None,
):
    """Create notification in DB and push via websocket."""
    notif = create_notification(user_id=user_id, type_code=type_code, payload=payload or {})
    push_notification(user_id=user_id, notification=notif, title=title, type_code=type_code)
    return notif


# Summary: Функция `extract_mentions` реализует сценарий: extract mentions.
def extract_mentions(text: str) -> list[str]:
    if not text:
        return []
    return list({m.group(1) for m in MENTION_RE.finditer(text)})


# Summary: Функция `notify_mentions` реализует сценарий: notify mentions.
def notify_mentions(
    *,
    text: str,
    title: str,
    payload: dict,
    exclude_user_id: Optional[int] = None,
):
    """Notify mentioned users (@username) if they have notify_mentions enabled."""
    usernames = extract_mentions(text)
    if not usernames:
        return

    qs = User.objects.filter(username__in=usernames)
    if exclude_user_id:
        qs = qs.exclude(id=exclude_user_id)
    qs = qs.filter(notify_mentions=True, is_active=True)

    for u in qs:
        create_and_push(
            user_id=u.id,
            type_code='mention',
            title=title,
            payload=payload,
        )
