import json

from asgiref.sync import sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from .models import ChatMember, Message
from django.contrib.auth import get_user_model

from notifications.services import create_and_push, notify_mentions

User = get_user_model()


# Summary: Служебная функция `_is_member` выполняет внутренний шаг обработки данных.
@sync_to_async
def _is_member(chat_id: int, user_id: int) -> bool:
    return ChatMember.objects.filter(chat_id=chat_id, user_id=user_id).exists()


# Summary: Служебная функция `_create_message` выполняет внутренний шаг обработки данных.
@sync_to_async
def _create_message(chat_id: int, sender_id: int, body: str) -> dict:
    msg = Message.objects.create(
        chat_id=chat_id,
        sender_id=sender_id,
        type_id=1,
        body=body,
    )
    try:
        sender = User.objects.get(id=sender_id)
        sender_username = sender.username
        sender_full_name = f"{(sender.first_name or '').strip()} {(sender.last_name or '').strip()}".strip()
        sender_display_name = sender_full_name or sender.username
        sender_avatar_url = (sender.avatar_url or '').strip()
    except Exception:
        sender_username = str(sender_id)
        sender_display_name = sender_username
        sender_avatar_url = ''
    return {
        'id': msg.id,
        'chat_id': chat_id,
        'sender_id': sender_id,
        'sender_username': sender_username,
        'sender_display_name': sender_display_name,
        'sender_avatar_url': sender_avatar_url,
        'type_id': 1,
        'body': body,
        'created_at': msg.created_at.isoformat(),
    }


# Summary: Служебная функция `_notify_chat_members` выполняет внутренний шаг обработки данных.
@sync_to_async
def _notify_chat_members(chat_id: int, sender_id: int, body: str, message_id: int):
    """Create notifications for chat members (except sender) and push via WS."""
    members = (
        ChatMember.objects
        .filter(chat_id=chat_id)
        .select_related('user')
    )
    for m in members:
        if m.user_id == sender_id:
            continue
        u = m.user
        if not getattr(u, 'notify_chat', True):
            continue
        create_and_push(
            user_id=u.id,
            type_code='chat_message',
            title=f'Новое сообщение в чате',
            payload={'chat_id': chat_id, 'message_id': message_id},
        )

    # Mentions
    notify_mentions(
        text=body,
        title='Вас упомянули в чате',
        payload={'chat_id': chat_id, 'message_id': message_id},
        exclude_user_id=sender_id,
    )


# Summary: Класс `ChatConsumer` описывает сущность и связанную с ней логику.
class ChatConsumer(AsyncWebsocketConsumer):
    # Summary: Функция `connect` реализует сценарий: connect.
    async def connect(self):
        self.chat_id = int(self.scope['url_route']['kwargs']['chat_id'])
        user = self.scope.get('user')
        if not user or not user.is_authenticated:
            await self.close(code=4401)
            return
        if not await _is_member(self.chat_id, user.id):
            await self.close(code=4403)
            return

        self.group_name = f'chat_{self.chat_id}'
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    # Summary: Функция `disconnect` реализует сценарий: disconnect.
    async def disconnect(self, close_code):
        if hasattr(self, 'group_name'):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    # Summary: Функция `receive` реализует сценарий: receive.
    async def receive(self, text_data=None, bytes_data=None):
        user = self.scope.get('user')
        if not user or not user.is_authenticated:
            return

        try:
            payload = json.loads(text_data or '{}')
        except Exception:
            return

        body = (payload.get('body') or '').strip()
        if not body:
            return

        msg = await _create_message(self.chat_id, user.id, body)
        try:
            await _notify_chat_members(self.chat_id, user.id, body, int(msg.get('id')))
        except Exception:
            pass
        await self.channel_layer.group_send(
            self.group_name,
            {'type': 'chat.message', 'message': msg},
        )

    # Summary: Функция `chat_message` реализует сценарий: chat message.
    async def chat_message(self, event):
        await self.send(text_data=json.dumps(event['message']))
