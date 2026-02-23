from django.contrib.auth import get_user_model
from django.db.models import Max
from urllib.parse import urlparse
from rest_framework import serializers

from .models import (
    ChecklistItem,
    Epic,
    Sprint,
    Tag,
    Task,
    TaskAttachment,
    TaskAttachmentVersion,
    TaskAutomationRule,
    TaskBlockEvent,
    TaskComment,
    TaskDependency,
    TaskSLAEvent,
    TaskSLAPolicy,
    TaskStatus,
    TaskStatusHistory,
    TaskTemplate,
    TaskTemplateChecklistItem,
)

User = get_user_model()


# Summary: Класс `TaskStatusSerializer` описывает сущность и связанную с ней логику.
class TaskStatusSerializer(serializers.ModelSerializer):
    # position is assigned server-side on create (append to end).
    position = serializers.IntegerField(required=False)

    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        model = TaskStatus
        fields = ('id','project_id','name','position','is_done','is_active')
        extra_kwargs = {
            'project_id': {'required': False},
        }

    # Summary: Функция `validate_name` реализует сценарий: validate name.
    def validate_name(self, value: str) -> str:
        name = (value or '').strip()
        if len(name) < 2 or len(name) > 100:
            raise serializers.ValidationError('Status name must be 2-100 characters')
        return name


# Summary: Класс `TagSerializer` описывает сущность и связанную с ней логику.
class TagSerializer(serializers.ModelSerializer):
    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        model = Tag
        fields = ('id','project_id','name','color','created_at')
        read_only_fields = ('created_at',)


# Summary: Класс `EpicSerializer` описывает сериализацию эпиков.
class EpicSerializer(serializers.ModelSerializer):
    # Summary: Класс `Meta` описывает поля сериализации эпика.
    class Meta:
        model = Epic
        fields = ('id', 'project_id', 'key', 'name', 'description', 'is_done', 'created_by_id', 'created_at', 'updated_at')
        read_only_fields = ('created_by_id', 'created_at', 'updated_at')

    # Summary: Функция `validate_key` валидирует код эпика.
    def validate_key(self, value: str) -> str:
        key = (value or '').strip().upper()
        if len(key) < 2 or len(key) > 32:
            raise serializers.ValidationError('epic key must be 2-32 chars')
        return key


# Summary: Класс `SprintSerializer` описывает сериализацию спринтов.
class SprintSerializer(serializers.ModelSerializer):
    # Summary: Класс `Meta` описывает поля сериализации спринта.
    class Meta:
        model = Sprint
        fields = ('id', 'project_id', 'name', 'goal', 'start_date', 'end_date', 'is_active', 'created_by_id', 'created_at', 'updated_at')
        read_only_fields = ('created_by_id', 'created_at', 'updated_at')

    # Summary: Функция `validate` валидирует диапазон дат спринта.
    def validate(self, attrs):
        start_date = attrs.get('start_date', getattr(self.instance, 'start_date', None))
        end_date = attrs.get('end_date', getattr(self.instance, 'end_date', None))
        if start_date and end_date and end_date < start_date:
            raise serializers.ValidationError({'end_date': 'end_date cannot be before start_date'})
        return attrs


# Summary: Класс `TaskTemplateChecklistItemSerializer` описывает сущность и связанную с ней логику.
class TaskTemplateChecklistItemSerializer(serializers.ModelSerializer):
    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        model = TaskTemplateChecklistItem
        fields = ('id', 'template_id', 'content', 'position')


# Summary: Класс `TaskTemplateSerializer` описывает сущность и связанную с ней логику.
class TaskTemplateSerializer(serializers.ModelSerializer):
    tags = serializers.PrimaryKeyRelatedField(queryset=Tag.objects.all(), many=True, required=False)
    checklist = TaskTemplateChecklistItemSerializer(many=True, required=False)

    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        model = TaskTemplate
        fields = (
            'id', 'project_id', 'name', 'title', 'description', 'priority', 'due_days',
            'created_by', 'created_at', 'tags', 'checklist'
        )
        read_only_fields = ('created_by', 'created_at')

    # Summary: Функция `create` реализует сценарий: create.
    def create(self, validated_data):
        tags = validated_data.pop('tags', [])
        checklist = validated_data.pop('checklist', [])
        tmpl = TaskTemplate.objects.create(**validated_data)
        if tags:
            tmpl.tags.set(tags)
        if checklist:
            TaskTemplateChecklistItem.objects.bulk_create([
                TaskTemplateChecklistItem(template=tmpl, content=i.get('content',''), position=i.get('position', 0))
                for i in checklist
                if i.get('content')
            ])
        return tmpl

    # Summary: Функция `update` реализует сценарий: update.
    def update(self, instance, validated_data):
        tags = validated_data.pop('tags', None)
        checklist = validated_data.pop('checklist', None)
        for k, v in validated_data.items():
            setattr(instance, k, v)
        instance.save()
        if tags is not None:
            instance.tags.set(tags)
        if checklist is not None:
            instance.checklist.all().delete()
            TaskTemplateChecklistItem.objects.bulk_create([
                TaskTemplateChecklistItem(template=instance, content=i.get('content',''), position=i.get('position', 0))
                for i in checklist
                if i.get('content')
            ])
        return instance
# Summary: Класс `ChecklistItemSerializer` описывает сущность и связанную с ней логику.
class ChecklistItemSerializer(serializers.ModelSerializer):
    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        model = ChecklistItem
        fields = ('id','task_id','content','is_done','position','created_at')
        read_only_fields = ('created_at',)


# Summary: Класс `TaskCommentSerializer` описывает сущность и связанную с ней логику.
class TaskCommentSerializer(serializers.ModelSerializer):
    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        model = TaskComment
        fields = ('id','task_id','author_id','body','created_at','edited_at','deleted_at')
        read_only_fields = ('author_id','created_at','edited_at','deleted_at')


# Summary: Класс `TaskAttachmentSerializer` описывает сущность и связанную с ней логику.
class TaskAttachmentSerializer(serializers.ModelSerializer):
    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        model = TaskAttachment
        fields = ('id','task_id','uploader_id','file_url','file_name','file_type','file_size','created_at')
        read_only_fields = ('uploader_id','created_at')

    # Summary: Функция `validate_file_url` реализует сценарий: validate file url.
    def validate_file_url(self, value: str) -> str:
        raw = (value or '').strip()
        if not raw:
            raise serializers.ValidationError('file_url is required')
        parsed = urlparse(raw)
        if parsed.scheme not in ('http', 'https'):
            raise serializers.ValidationError('file_url must use http/https')
        return raw

    # Summary: Функция `validate_file_name` реализует сценарий: validate file name.
    def validate_file_name(self, value: str) -> str:
        name = (value or '').strip()
        if len(name) < 1 or len(name) > 300:
            raise serializers.ValidationError('file_name must be 1-300 chars')
        return name

    # Summary: Функция `validate_file_type` реализует сценарий: validate file type.
    def validate_file_type(self, value: str) -> str:
        ft = (value or '').strip()
        if len(ft) > 120:
            raise serializers.ValidationError('file_type is too long')
        return ft

    # Summary: Функция `validate_file_size` реализует сценарий: validate file size.
    def validate_file_size(self, value: int) -> int:
        try:
            size = int(value)
        except Exception:
            raise serializers.ValidationError('file_size must be integer')
        if size < 0:
            raise serializers.ValidationError('file_size must be >= 0')
        if size > 1024 * 1024 * 1024:
            raise serializers.ValidationError('file_size exceeds 1GB limit')
        return size


# Summary: Класс `TaskAttachmentVersionSerializer` описывает сериализацию версий вложений.
class TaskAttachmentVersionSerializer(serializers.ModelSerializer):
    # Summary: Класс `Meta` описывает поля версии вложения.
    class Meta:
        model = TaskAttachmentVersion
        fields = ('id', 'attachment_id', 'version', 'file_url', 'file_name', 'file_type', 'file_size', 'uploaded_by_id', 'created_at')
        read_only_fields = ('uploaded_by_id', 'created_at')


# Summary: Класс `TaskDependencySerializer` описывает сериализацию зависимостей задач.
class TaskDependencySerializer(serializers.ModelSerializer):
    # Summary: Класс `Meta` описывает поля зависимости.
    class Meta:
        model = TaskDependency
        fields = ('id', 'from_task_id', 'to_task_id', 'dependency_type', 'created_by_id', 'created_at')
        read_only_fields = ('created_by_id', 'created_at')

    # Summary: Функция `validate` валидирует зависимость задач.
    def validate(self, attrs):
        from_task_id = int(attrs.get('from_task_id') or getattr(self.instance, 'from_task_id', 0) or 0)
        to_task_id = int(attrs.get('to_task_id') or getattr(self.instance, 'to_task_id', 0) or 0)
        if from_task_id <= 0 or to_task_id <= 0:
            raise serializers.ValidationError('from_task_id and to_task_id are required')
        if from_task_id == to_task_id:
            raise serializers.ValidationError('from_task_id cannot be equal to to_task_id')
        from_task = Task.objects.filter(id=from_task_id).only('project_id').first()
        to_task = Task.objects.filter(id=to_task_id).only('project_id').first()
        if not from_task or not to_task:
            raise serializers.ValidationError('invalid task ids')
        if int(from_task.project_id) != int(to_task.project_id):
            raise serializers.ValidationError('dependency tasks must belong to the same project')
        return attrs


# Summary: Класс `TaskStatusHistorySerializer` описывает сериализацию истории статусов.
class TaskStatusHistorySerializer(serializers.ModelSerializer):
    # Summary: Класс `Meta` описывает поля истории статусов.
    class Meta:
        model = TaskStatusHistory
        fields = ('id', 'task_id', 'from_status_id', 'to_status_id', 'changed_by_id', 'changed_at')
        read_only_fields = ('changed_by_id', 'changed_at')


# Summary: Класс `TaskBlockEventSerializer` описывает сериализацию блокировок задачи.
class TaskBlockEventSerializer(serializers.ModelSerializer):
    # Summary: Класс `Meta` описывает поля событий блокировки.
    class Meta:
        model = TaskBlockEvent
        fields = ('id', 'task_id', 'is_blocked', 'reason', 'created_by_id', 'created_at')
        read_only_fields = ('created_by_id', 'created_at')


# Summary: Класс `TaskSLAPolicySerializer` описывает сериализацию SLA-политик.
class TaskSLAPolicySerializer(serializers.ModelSerializer):
    # Summary: Класс `Meta` описывает поля SLA-политики.
    class Meta:
        model = TaskSLAPolicy
        fields = (
            'id', 'workspace_id', 'name', 'task_type', 'priority',
            'response_hours', 'resolve_hours', 'warn_before_hours',
            'auto_escalate_priority', 'is_active', 'created_by_id',
            'created_at', 'updated_at',
        )
        read_only_fields = ('created_by_id', 'created_at', 'updated_at')

    # Summary: Функция `validate_priority` валидирует приоритет политики.
    def validate_priority(self, value):
        if value in (None, ''):
            return None
        p = int(value)
        if p < 1 or p > 4:
            raise serializers.ValidationError('priority must be 1..4')
        return p


# Summary: Класс `TaskSLAEventSerializer` описывает сериализацию SLA-событий.
class TaskSLAEventSerializer(serializers.ModelSerializer):
    # Summary: Класс `Meta` описывает поля SLA-события.
    class Meta:
        model = TaskSLAEvent
        fields = ('id', 'task_id', 'policy_id', 'event_type', 'details', 'created_at')


# Summary: Класс `TaskAutomationRuleSerializer` описывает сериализацию правил автоматизаций.
class TaskAutomationRuleSerializer(serializers.ModelSerializer):
    # Summary: Класс `Meta` описывает поля правила автоматизации.
    class Meta:
        model = TaskAutomationRule
        fields = (
            'id', 'workspace_id', 'name', 'trigger', 'conditions', 'actions',
            'is_active', 'last_run_at', 'created_by_id', 'created_at', 'updated_at',
        )
        read_only_fields = ('last_run_at', 'created_by_id', 'created_at', 'updated_at')


# Summary: Класс `TaskSerializer` описывает сущность и связанную с ней логику.
class TaskSerializer(serializers.ModelSerializer):
    tags = serializers.PrimaryKeyRelatedField(queryset=Tag.objects.all(), many=True, required=False)
    watchers = serializers.PrimaryKeyRelatedField(queryset=User.objects.all(), many=True, required=False)

    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        model = Task
        fields = (
            'id','project_id','status_id','epic_id','sprint_id','task_type','story_points','kanban_order','title','description','priority','author_id','assignee_id',
            'due_at','started_at','completed_at','is_deleted','created_at','updated_at','tags','watchers'
        )
        read_only_fields = ('author_id','created_at','updated_at')

    # Summary: Функция `validate_title` реализует сценарий: validate title.
    def validate_title(self, value: str) -> str:
        title = (value or '').strip()
        if len(title) < 2 or len(title) > 300:
            raise serializers.ValidationError('Task title must be 2-300 characters')
        return title

    # Summary: Функция `validate_priority` реализует сценарий: validate priority.
    def validate_priority(self, value: int) -> int:
        if int(value) < 1 or int(value) > 4:
            raise serializers.ValidationError('Priority must be between 1 and 4')
        return int(value)

    # Summary: Функция `validate_story_points` валидирует story points.
    def validate_story_points(self, value: int) -> int:
        points = int(value)
        if points < 0 or points > 1000:
            raise serializers.ValidationError('story_points must be 0..1000')
        return points

    # Summary: Функция `validate_kanban_order` реализует сценарий: validate kanban order.
    def validate_kanban_order(self, value: int) -> int:
        try:
            val = int(value)
        except Exception:
            raise serializers.ValidationError('kanban_order must be integer')
        if val < 0:
            raise serializers.ValidationError('kanban_order must be >= 0')
        return val

    # Summary: Функция `validate` реализует сценарий: validate.
    def validate(self, attrs):
        project_raw = attrs.get('project_id') or attrs.get('project')
        status_raw = attrs.get('status_id') or attrs.get('status')

        project_id = getattr(project_raw, 'id', project_raw)
        status_id = getattr(status_raw, 'id', status_raw)
        if self.instance is not None:
            if not project_id:
                project_id = getattr(self.instance, 'project_id', None)
            if not status_id:
                status_id = getattr(self.instance, 'status_id', None)

        if project_id and status_id:
            st = TaskStatus.objects.filter(id=int(status_id)).only('project_id').first()
            if not st:
                raise serializers.ValidationError({'status_id': 'Invalid status_id'})
            if int(st.project_id) != int(project_id):
                raise serializers.ValidationError({'status_id': 'Status does not belong to this project'})

        epic_raw = attrs.get('epic_id') or attrs.get('epic')
        sprint_raw = attrs.get('sprint_id') or attrs.get('sprint')
        epic_id = getattr(epic_raw, 'id', epic_raw)
        sprint_id = getattr(sprint_raw, 'id', sprint_raw)
        if self.instance is not None:
            if epic_id in (None, ''):
                epic_id = getattr(self.instance, 'epic_id', None)
            if sprint_id in (None, ''):
                sprint_id = getattr(self.instance, 'sprint_id', None)

        if epic_id:
            epic = Epic.objects.filter(id=int(epic_id)).only('project_id').first()
            if not epic:
                raise serializers.ValidationError({'epic_id': 'Invalid epic_id'})
            if project_id and int(epic.project_id) != int(project_id):
                raise serializers.ValidationError({'epic_id': 'Epic does not belong to this project'})

        if sprint_id:
            sprint = Sprint.objects.filter(id=int(sprint_id)).only('project_id').first()
            if not sprint:
                raise serializers.ValidationError({'sprint_id': 'Invalid sprint_id'})
            if project_id and int(sprint.project_id) != int(project_id):
                raise serializers.ValidationError({'sprint_id': 'Sprint does not belong to this project'})

        started_at = attrs.get('started_at', getattr(self.instance, 'started_at', None))
        completed_at = attrs.get('completed_at', getattr(self.instance, 'completed_at', None))
        if started_at and completed_at and completed_at < started_at:
            raise serializers.ValidationError({'completed_at': 'completed_at cannot be before started_at'})
        return attrs

    # Summary: Функция `create` реализует сценарий: create.
    def create(self, validated_data):
        tags = validated_data.pop('tags', [])
        watchers = validated_data.pop('watchers', [])

        # Safety: status_id is NOT NULL. If client omitted it, choose first status in the project.
        if not validated_data.get('status_id') and validated_data.get('project_id'):
            default_status = TaskStatus.objects.filter(project_id=validated_data['project_id']).order_by('position', 'id').first()
            if default_status:
                validated_data['status_id'] = default_status.id

        if (validated_data.get('kanban_order') in (None, 0)) and validated_data.get('project_id') and validated_data.get('status_id'):
            max_order = (
                Task.objects
                .filter(project_id=validated_data['project_id'], status_id=validated_data['status_id'])
                .aggregate(Max('kanban_order'))
                .get('kanban_order__max') or 0
            )
            validated_data['kanban_order'] = int(max_order) + 1

        task = Task.objects.create(**validated_data)
        if tags:
            task.tags.set(tags)
        if watchers:
            task.watchers.set(watchers)
        return task

    # Summary: Функция `update` реализует сценарий: update.
    def update(self, instance, validated_data):
        tags = validated_data.pop('tags', None)
        watchers = validated_data.pop('watchers', None)
        for k, v in validated_data.items():
            setattr(instance, k, v)
        instance.save()
        if tags is not None:
            instance.tags.set(tags)
        if watchers is not None:
            instance.watchers.set(watchers)
        return instance
