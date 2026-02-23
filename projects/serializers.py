from django.contrib.auth import get_user_model
import re
from rest_framework import serializers

from workspaces.models import Workspace

from .models import Project, ProjectMember, ProjectRole

User = get_user_model()


# Summary: Класс `ProjectRoleSerializer` описывает сущность и связанную с ней логику.
class ProjectRoleSerializer(serializers.ModelSerializer):
    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        model = ProjectRole
        fields = ('id', 'code', 'name')


# Summary: Класс `ProjectSerializer` описывает сущность и связанную с ней логику.
class ProjectSerializer(serializers.ModelSerializer):
    workspace_id = serializers.IntegerField()
    created_by_id = serializers.IntegerField(read_only=True)
    KEY_RE = re.compile(r'^[A-Z0-9][A-Z0-9_-]{1,15}$')

    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        model = Project
        fields = (
            'id', 'workspace_id', 'key', 'name', 'description',
            'created_by_id', 'is_archived', 'created_at', 'updated_at',
        )
        read_only_fields = ('created_at', 'updated_at', 'created_by_id')

    # Summary: Функция `validate_workspace_id` реализует сценарий: validate workspace id.
    def validate_workspace_id(self, value: int) -> int:
        if not Workspace.objects.filter(id=value).exists():
            raise serializers.ValidationError('Invalid workspace_id')
        if self.instance and self.instance.workspace_id != value:
            raise serializers.ValidationError('workspace_id cannot be changed')
        return value

    # Summary: Функция `validate_key` реализует сценарий: validate key.
    def validate_key(self, value: str) -> str:
        key = (value or '').strip().upper()
        if not key:
            raise serializers.ValidationError('Project key is required')
        if not self.KEY_RE.fullmatch(key):
            raise serializers.ValidationError('Project key must be 2-16 chars: A-Z, 0-9, _ or -')
        return key

    # Summary: Функция `validate_name` реализует сценарий: validate name.
    def validate_name(self, value: str) -> str:
        name = (value or '').strip()
        if len(name) < 2 or len(name) > 200:
            raise serializers.ValidationError('Project name must be 2-200 characters')
        return name

    # Summary: Функция `validate_description` реализует сценарий: validate description.
    def validate_description(self, value):
        desc = (value or '').strip()
        if len(desc) > 4000:
            raise serializers.ValidationError('Description is too long (max 4000)')
        return desc

    # Summary: Функция `create` реализует сценарий: create.
    def create(self, validated_data):
        ws_id = validated_data.pop('workspace_id')
        return Project.objects.create(workspace_id=ws_id, **validated_data)


# Summary: Класс `ProjectMemberSerializer` описывает сущность и связанную с ней логику.
class ProjectMemberSerializer(serializers.ModelSerializer):
    user_id = serializers.IntegerField()
    role_id = serializers.IntegerField()

    user_username = serializers.CharField(source='user.username', read_only=True)
    user_email = serializers.CharField(source='user.email', read_only=True)
    role_code = serializers.CharField(source='role.code', read_only=True)
    role_name = serializers.CharField(source='role.name', read_only=True)

    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        model = ProjectMember
        fields = (
            'project_id', 'user_id', 'role_id',
            'user_username', 'user_email', 'role_code', 'role_name',
            'joined_at', 'is_active',
        )
        read_only_fields = ('project_id', 'joined_at')

    # Summary: Функция `validate_role_id` реализует сценарий: validate role id.
    def validate_role_id(self, value):
        if not ProjectRole.objects.filter(id=value).exists():
            raise serializers.ValidationError('Invalid role_id')
        return value
