import re
import secrets

from django.contrib.auth import get_user_model
from rest_framework import serializers

from .models import Workspace, WorkspaceInvite, WorkspaceMember, WorkspaceRole

User = get_user_model()


# Summary: Класс `WorkspaceRoleSerializer` описывает сущность и связанную с ней логику.
class WorkspaceRoleSerializer(serializers.ModelSerializer):
    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        model = WorkspaceRole
        fields = ('id','code','name')


# Summary: Класс `WorkspaceSerializer` описывает сущность и связанную с ней логику.
class WorkspaceSerializer(serializers.ModelSerializer):
    # Accept any string (including Cyrillic) and normalize to ASCII slug.
    slug = serializers.CharField(required=False, allow_blank=True)
    created_by_id = serializers.IntegerField(read_only=True)

    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        model = Workspace
        fields = ('id','name','slug','created_by_id','is_active','created_at','updated_at')
        read_only_fields = ('created_at','updated_at')

    # Summary: Служебная функция `_ascii_slugify` выполняет внутренний шаг обработки данных.
    def _ascii_slugify(self, value: str) -> str:
        ru2lat = {
            'а':'a','б':'b','в':'v','г':'g','д':'d','е':'e','ё':'yo','ж':'zh','з':'z','и':'i','й':'y','к':'k','л':'l','м':'m','н':'n','о':'o','п':'p','р':'r','с':'s','т':'t','у':'u','ф':'f','х':'h','ц':'ts','ч':'ch','ш':'sh','щ':'sch','ъ':'','ы':'y','ь':'','э':'e','ю':'yu','я':'ya'
        }
        s = (value or '').strip()
        out = []
        for ch in s:
            low = ch.lower()
            if low in ru2lat:
                out.append(ru2lat[low])
            else:
                out.append(ch)
        s = ''.join(out).lower()
        s = re.sub(r'[^a-z0-9\s-]+', '', s)
        s = re.sub(r'\s+', '-', s)
        s = re.sub(r'-{2,}', '-', s)
        s = s.strip('-')
        return s

    # Summary: Функция `validate_slug` реализует сценарий: validate slug.
    def validate_slug(self, value: str) -> str:
        # If slug omitted/blank, derive from name.
        candidate = (value or '').strip()
        if not candidate:
            candidate = (self.initial_data.get('name') or '').strip()
        slug = self._ascii_slugify(candidate)
        if not slug:
            slug = f"ws-{secrets.token_hex(4)}"

        # Ensure uniqueness (retry with suffix if needed)
        qs = Workspace.objects.filter(slug=slug)
        if self.instance:
            qs = qs.exclude(id=self.instance.id)
        if qs.exists():
            slug = f"{slug}-{secrets.token_hex(2)}"
        return slug


# Summary: Класс `WorkspaceMemberSerializer` описывает сущность и связанную с ней логику.
class WorkspaceMemberSerializer(serializers.ModelSerializer):
    user_id = serializers.IntegerField()
    role_id = serializers.IntegerField()

    user_username = serializers.CharField(source='user.username', read_only=True)
    user_email = serializers.CharField(source='user.email', read_only=True)
    role_code = serializers.CharField(source='role.code', read_only=True)
    role_name = serializers.CharField(source='role.name', read_only=True)

    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        model = WorkspaceMember
        fields = (
            'workspace_id', 'user_id', 'role_id',
            'user_username', 'user_email', 'role_code', 'role_name',
            'joined_at', 'is_active',
        )
        read_only_fields = ('workspace_id', 'joined_at')

    # Summary: Функция `validate_role_id` реализует сценарий: validate role id.
    def validate_role_id(self, value):
        if not WorkspaceRole.objects.filter(id=value).exists():
            raise serializers.ValidationError('Invalid role_id')
        return value


# Summary: Класс `WorkspaceInviteSerializer` описывает сущность и связанную с ней логику.
class WorkspaceInviteSerializer(serializers.ModelSerializer):
    workspace_id = serializers.IntegerField(read_only=True)
    role_id = serializers.IntegerField()
    email = serializers.EmailField(required=False, allow_blank=True, allow_null=True)
    created_by_id = serializers.IntegerField(read_only=True)
    accepted_by_id = serializers.IntegerField(read_only=True)

    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        model = WorkspaceInvite
        fields = (
            'id','workspace_id','role_id','email','token',
            'expires_at','accepted_at','revoked_at','created_at','created_by_id','accepted_by_id',
        )
        read_only_fields = ('token','accepted_at','revoked_at','created_at','created_by_id','accepted_by_id')

    # Summary: Функция `validate_role_id` реализует сценарий: validate role id.
    def validate_role_id(self, value):
        if not WorkspaceRole.objects.filter(id=value).exists():
            raise serializers.ValidationError('Invalid role_id')
        return value

    # Summary: Функция `validate_email` реализует сценарий: validate email.
    def validate_email(self, value):
        if value in (None, ''):
            return None
        email = str(value).strip().lower()
        if len(email) > 254:
            raise serializers.ValidationError('Email is too long')
        return email


