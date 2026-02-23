import json

from channels.generic.websocket import AsyncWebsocketConsumer


# Summary: Класс `NotificationsConsumer` описывает сущность и связанную с ней логику.
class NotificationsConsumer(AsyncWebsocketConsumer):
    """Per-user notifications stream.

    Auth: UI uses Django session cookies (AuthMiddlewareStack). Optional JWT is
    handled by OptionalJwtAuthMiddleware in ASGI.

    Group name: notif_user_<user_id>
    """

    # Summary: Функция `connect` реализует сценарий: connect.
    async def connect(self):
        user = self.scope.get('user')
        if not user or not user.is_authenticated:
            await self.close(code=4401)
            return

        self.group_name = f'notif_user_{user.id}'
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    # Summary: Функция `disconnect` реализует сценарий: disconnect.
    async def disconnect(self, close_code):
        if hasattr(self, 'group_name'):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    # Summary: Функция `notif_event` реализует сценарий: notif event.
    async def notif_event(self, event):
        payload = event.get('payload') or {}
        await self.send(text_data=json.dumps(payload))
