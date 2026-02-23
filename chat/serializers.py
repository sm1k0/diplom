from django.contrib.auth import get_user_model
from rest_framework import serializers

from .models import Chat, ChatMember, ChatType, Message, MessageAttachment

User = get_user_model()


# Summary: Класс `ChatTypeSerializer` описывает сущность и связанную с ней логику.
class ChatTypeSerializer(serializers.ModelSerializer):
    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        model = ChatType
        fields = ('id','code','name')


# Summary: Класс `ChatSerializer` описывает сущность и связанную с ней логику.
class ChatSerializer(serializers.ModelSerializer):
    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        model = Chat
        fields = ('id','workspace_id','type_id','project_id','direct_user1_id','direct_user2_id','title','created_by_id','is_archived','created_at','updated_at')


# Summary: Класс `ChatCreateSerializer` описывает сущность и связанную с ней логику.
class ChatCreateSerializer(serializers.Serializer):
    workspace_id = serializers.IntegerField()
    type_id = serializers.IntegerField()
    title = serializers.CharField(required=False, allow_blank=True)
    project_id = serializers.IntegerField(required=False)
    target_user_id = serializers.IntegerField(required=False)
    member_ids = serializers.ListField(child=serializers.IntegerField(), required=False)

    # Summary: Функция `validate_workspace_id` реализует сценарий: validate workspace id.
    def validate_workspace_id(self, value):
        if int(value) <= 0:
            raise serializers.ValidationError('workspace_id must be > 0')
        return int(value)

    # Summary: Функция `validate_type_id` реализует сценарий: validate type id.
    def validate_type_id(self, value):
        v = int(value)
        if v not in (1, 2):
            raise serializers.ValidationError('Only type_id=1 (direct) or type_id=2 (group) is allowed')
        return v

    # Summary: Функция `validate_title` реализует сценарий: validate title.
    def validate_title(self, value):
        title = (value or '').strip()
        if not title:
            return ''
        if len(title) < 2 or len(title) > 200:
            raise serializers.ValidationError('title must be 2-200 chars')
        return title

    # Summary: Функция `validate_member_ids` реализует сценарий: validate member ids.
    def validate_member_ids(self, value):
        if value in (None, []):
            return []
        out = []
        seen = set()
        for raw in value:
            uid = int(raw)
            if uid <= 0:
                raise serializers.ValidationError('member_ids must contain positive integers')
            if uid in seen:
                continue
            seen.add(uid)
            out.append(uid)
        if len(out) > 200:
            raise serializers.ValidationError('Too many members (max 200)')
        return out

    # Summary: Функция `validate` реализует сценарий: validate.
    def validate(self, attrs):
        type_id = int(attrs.get('type_id') or 0)
        if type_id == 1:
            target = attrs.get('target_user_id')
            if not target or int(target) <= 0:
                raise serializers.ValidationError({'target_user_id': 'target_user_id is required for direct chat'})
        if type_id == 2:
            members = attrs.get('member_ids') or []
            if not members:
                raise serializers.ValidationError({'member_ids': 'member_ids is required for group chat'})
        return attrs


# Summary: Класс `ChatMemberSerializer` описывает сущность и связанную с ней логику.
class ChatMemberSerializer(serializers.ModelSerializer):
    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        model = ChatMember
        fields = ('chat_id','user_id','role','joined_at','last_read_message_id','last_read_at')
        read_only_fields = ('joined_at',)


# Summary: Класс `MessageAttachmentSerializer` описывает сущность и связанную с ней логику.
class MessageAttachmentSerializer(serializers.ModelSerializer):
    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        model = MessageAttachment
        fields = ('id','file_url','file_name','file_type','file_size','created_at')
        read_only_fields = ('created_at',)


# Summary: Класс `MessageSerializer` описывает сущность и связанную с ней логику.
class MessageSerializer(serializers.ModelSerializer):
    attachments = MessageAttachmentSerializer(many=True, read_only=True)
    sender_username = serializers.CharField(source='sender.username', read_only=True)
    sender_display_name = serializers.SerializerMethodField()
    sender_avatar_url = serializers.CharField(source='sender.avatar_url', read_only=True)

    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        model = Message
        fields = (
            'id', 'chat_id', 'sender_id', 'sender_username', 'sender_display_name', 'sender_avatar_url',
            'type_id', 'body', 'reply_to_id', 'created_at', 'edited_at', 'deleted_at', 'attachments',
        )
        read_only_fields = (
            'sender_id', 'sender_username', 'sender_display_name', 'sender_avatar_url',
            'created_at', 'edited_at', 'deleted_at', 'attachments',
        )

    # Summary: Функция `get_sender_display_name` реализует сценарий: get sender display name.
    def get_sender_display_name(self, obj):
        sender = getattr(obj, 'sender', None)
        if not sender:
            return ''
        full_name = f"{(sender.first_name or '').strip()} {(sender.last_name or '').strip()}".strip()
        return full_name or sender.username
