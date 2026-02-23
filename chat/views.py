from datetime import datetime

from django.db import transaction
from django.utils import timezone
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from workspaces.models import WorkspaceMember
from workspaces.role_permissions import has_workspace_permission

from .models import Chat, ChatMember, ChatType, Message
from .serializers import (
    ChatCreateSerializer,
    ChatMemberSerializer,
    ChatSerializer,
    ChatTypeSerializer,
    MessageSerializer,
)


# Summary: Служебная функция `_allowed_workspace_ids_for_code` выполняет внутренний шаг обработки данных.
def _allowed_workspace_ids_for_code(user, code: str):
    ws_ids = (
        WorkspaceMember.objects
        .filter(user=user, is_active=True)
        .values_list('workspace_id', flat=True)
        .distinct()
    )
    out = []
    for ws_id in ws_ids:
        if has_workspace_permission(user, int(ws_id), code):
            out.append(int(ws_id))
    return out


# Summary: Служебная функция `_ensure_workspace_member` выполняет внутренний шаг обработки данных.
def _ensure_workspace_member(user, workspace_id: int):
    if not WorkspaceMember.objects.filter(workspace_id=workspace_id, user=user, is_active=True).exists():
        raise PermissionDenied('Not a workspace member')


# Summary: Служебная функция `_ensure_chat_member` выполняет внутренний шаг обработки данных.
def _ensure_chat_member(user, chat: Chat):
    if not ChatMember.objects.filter(chat=chat, user=user).exists():
        raise PermissionDenied('Not a chat member')


# Summary: Класс `ChatTypeViewSet` описывает сущность и связанную с ней логику.
class ChatTypeViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    queryset = ChatType.objects.all()
    serializer_class = ChatTypeSerializer
    permission_classes = [IsAuthenticated]


# Summary: Класс `ChatViewSet` описывает сущность и связанную с ней логику.
class ChatViewSet(viewsets.ModelViewSet):
    serializer_class = ChatSerializer
    permission_classes = [IsAuthenticated]

    # Summary: Функция `get_queryset` реализует сценарий: get queryset.
    def get_queryset(self):
        allowed_ws = _allowed_workspace_ids_for_code(self.request.user, 'chat.view')
        if not allowed_ws:
            return Chat.objects.none()
        return Chat.objects.filter(
            workspace_id__in=allowed_ws,
            members__user=self.request.user,
        ).distinct().order_by('-updated_at')

    # Summary: Функция `create` реализует сценарий: create.
    def create(self, request, *args, **kwargs):
        ser = ChatCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        workspace_id = ser.validated_data['workspace_id']
        type_id = ser.validated_data['type_id']
        title = ser.validated_data.get('title') or None

        _ensure_workspace_member(request.user, workspace_id)
        if not has_workspace_permission(request.user, workspace_id, 'chat.create'):
            raise PermissionDenied('Недостаточно прав для создания чата')

        if type_id == 1:
            target_user_id = ser.validated_data.get('target_user_id')
            if not target_user_id:
                return Response({'detail':'target_user_id required'}, status=status.HTTP_400_BAD_REQUEST)
            if int(target_user_id) == int(request.user.id):
                return Response({'detail': 'Нельзя создать диалог с самим собой'}, status=status.HTTP_400_BAD_REQUEST)
            target_user = request.user.__class__.objects.filter(id=int(target_user_id), is_active=True).first()
            if not target_user:
                return Response({'detail': 'target_user_id not found'}, status=status.HTTP_400_BAD_REQUEST)
            _ensure_workspace_member(request.user, workspace_id)
            _ensure_workspace_member(target_user, workspace_id)

        with transaction.atomic():
            chat_type = ChatType.objects.get(id=type_id)

            if type_id == 1:
                target_user_id = ser.validated_data['target_user_id']
                # ordering inside model.save()
                chat, created = Chat.objects.get_or_create(
                    workspace_id=workspace_id,
                    type_id=1,
                    direct_user1_id=min(request.user.id, int(target_user_id)),
                    direct_user2_id=max(request.user.id, int(target_user_id)),
                    defaults={'created_by': request.user, 'title': None},
                )
                # members
                ChatMember.objects.get_or_create(chat=chat, user_id=request.user.id, defaults={'role': 'owner'})
                ChatMember.objects.get_or_create(chat=chat, user_id=int(target_user_id), defaults={'role': 'member'})

            elif type_id == 2:
                member_ids = set(ser.validated_data.get('member_ids', []))
                member_ids.add(request.user.id)
                valid_member_ids = set(
                    WorkspaceMember.objects
                    .filter(workspace_id=workspace_id, is_active=True, user_id__in=list(member_ids))
                    .values_list('user_id', flat=True)
                )
                if request.user.id not in valid_member_ids:
                    return Response({'detail': 'Current user is not an active workspace member'}, status=status.HTTP_403_FORBIDDEN)
                if valid_member_ids != member_ids:
                    return Response({'detail': 'All members must be active workspace members'}, status=status.HTTP_400_BAD_REQUEST)
                chat = Chat.objects.create(
                    workspace_id=workspace_id,
                    type=chat_type,
                    title=title or 'Group chat',
                    created_by=request.user,
                )
                for uid in valid_member_ids:
                    ChatMember.objects.create(chat=chat, user_id=int(uid), role='owner' if uid == request.user.id else 'member')
            else:
                return Response({'detail':'Project chats are created automatically'}, status=status.HTTP_400_BAD_REQUEST)

        return Response(ChatSerializer(chat).data, status=status.HTTP_201_CREATED)

    # Summary: Функция `members` реализует сценарий: members.
    @action(detail=True, methods=['get'], url_path='members')
    def members(self, request, pk=None):
        chat = self.get_object()
        _ensure_chat_member(request.user, chat)
        members = ChatMember.objects.filter(chat=chat)
        return Response(ChatMemberSerializer(members, many=True).data)

    # Summary: Функция `mark_read` реализует сценарий: mark read.
    @action(detail=True, methods=['patch'], url_path='read')
    def mark_read(self, request, pk=None):
        chat = self.get_object()
        _ensure_chat_member(request.user, chat)
        message_id = request.data.get('last_read_message_id')
        cm = ChatMember.objects.get(chat=chat, user=request.user)
        if message_id:
            cm.last_read_message_id = int(message_id)
        cm.last_read_at = timezone.now()
        cm.save()
        return Response(ChatMemberSerializer(cm).data)


# Summary: Класс `MessageViewSet` описывает сущность и связанную с ней логику.
class MessageViewSet(viewsets.ModelViewSet):
    serializer_class = MessageSerializer
    permission_classes = [IsAuthenticated]

    # Summary: Функция `get_queryset` реализует сценарий: get queryset.
    def get_queryset(self):
        allowed_ws = _allowed_workspace_ids_for_code(self.request.user, 'chat.view')
        if not allowed_ws:
            return Message.objects.none()
        qs = Message.objects.all().select_related('chat').order_by('-created_at')
        chat_id = self.request.query_params.get('chat_id')
        if chat_id:
            qs = qs.filter(chat_id=chat_id)
        return qs.filter(
            chat__workspace_id__in=allowed_ws,
            chat__members__user=self.request.user,
        ).distinct()

    # Summary: Функция `perform_create` реализует сценарий: perform create.
    def perform_create(self, serializer):
        chat_id = serializer.validated_data['chat_id']
        chat = Chat.objects.get(id=chat_id)
        _ensure_chat_member(self.request.user, chat)
        if not has_workspace_permission(self.request.user, chat.workspace_id, 'chat.message.send'):
            raise PermissionDenied('Недостаточно прав для отправки сообщений')
        serializer.save(sender=self.request.user)
