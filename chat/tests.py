from asgiref.sync import async_to_sync
from django.contrib.auth import get_user_model
from django.test import TestCase

from chat.consumers import _create_message
from chat.models import Chat, ChatMember, ChatType, Message, MessageType
from workspaces.models import Workspace, WorkspaceMember, WorkspaceRole


User = get_user_model()


# Summary: Класс `ChatAvatarRenderingTests` описывает сущность и связанную с ней логику.
class ChatAvatarRenderingTests(TestCase):
    # Summary: Функция `setUp` реализует сценарий: set up.
    def setUp(self):
        self.owner_role = WorkspaceRole.objects.create(id=1, code='owner', name='Owner')
        self.member_role = WorkspaceRole.objects.create(id=3, code='member', name='Member')
        self.direct_type = ChatType.objects.create(id=1, code='direct', name='Direct')
        self.text_type = MessageType.objects.create(id=1, code='text', name='Text')

        self.user1 = User.objects.create_user(
            username='owner1',
            email='owner1@example.com',
            password='pass12345',
            avatar_url='https://cdn.example.com/u1.png',
        )
        self.user2 = User.objects.create_user(
            username='member2',
            email='member2@example.com',
            password='pass12345',
            avatar_url='https://cdn.example.com/u2.png',
            first_name='Иван',
        )

        self.workspace = Workspace.objects.create(
            name='WS',
            slug='ws',
            created_by=self.user1,
        )
        WorkspaceMember.objects.create(workspace=self.workspace, user=self.user1, role=self.owner_role, is_active=True)
        WorkspaceMember.objects.create(workspace=self.workspace, user=self.user2, role=self.member_role, is_active=True)

        self.chat = Chat.objects.create(
            workspace=self.workspace,
            type=self.direct_type,
            direct_user1=self.user1,
            direct_user2=self.user2,
            created_by=self.user1,
        )
        ChatMember.objects.create(chat=self.chat, user=self.user1, role='owner')
        ChatMember.objects.create(chat=self.chat, user=self.user2, role='member')

    # Summary: Функция `test_messages_page_context_contains_avatar_data` реализует сценарий: test messages page context contains avatar data.
    def test_messages_page_context_contains_avatar_data(self):
        Message.objects.create(
            chat=self.chat,
            sender=self.user2,
            type=self.text_type,
            body='Привет',
        )
        self.client.force_login(self.user1)
        response = self.client.get(f'/messages/?chat={self.chat.id}')
        self.assertEqual(response.status_code, 200)

        thread = response.context['thread']
        self.assertTrue(thread)
        self.assertEqual(thread[0]['avatar_url'], self.user2.avatar_url)
        self.assertIn(self.user2.first_name, thread[0]['name'])

        chats_payload = response.context['chats']
        direct_chat = next((item for item in chats_payload if item['id'] == self.chat.id), None)
        self.assertIsNotNone(direct_chat)
        self.assertEqual(direct_chat['avatar_url'], self.user2.avatar_url)
        self.assertContains(response, self.user2.avatar_url)

    # Summary: Функция `test_websocket_payload_contains_sender_avatar_url` реализует сценарий: test websocket payload contains sender avatar url.
    def test_websocket_payload_contains_sender_avatar_url(self):
        payload = async_to_sync(_create_message)(self.chat.id, self.user2.id, 'Живое сообщение')
        self.assertEqual(payload['sender_id'], self.user2.id)
        self.assertEqual(payload['sender_avatar_url'], self.user2.avatar_url)
        self.assertIn('sender_display_name', payload)
