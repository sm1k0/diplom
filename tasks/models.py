from django.conf import settings
from django.db import models

from projects.models import Project
from workspaces.models import Workspace


# Summary: Класс `TaskStatus` описывает сущность и связанную с ней логику.
class TaskStatus(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='task_statuses')
    name = models.CharField(max_length=100)
    position = models.IntegerField()
    is_done = models.BooleanField(default=False)
    # When False, the column is hidden from Kanban UI (tasks can still have this status).
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        db_table = 'task_statuses'
        constraints = [
            models.UniqueConstraint(fields=['project','name'], name='uq_task_status_name_per_project'),
            models.UniqueConstraint(fields=['project','position'], name='uq_task_status_position_per_project'),
        ]

    # Summary: Служебная функция `__str__` выполняет внутренний шаг обработки данных.
    def __str__(self):
        return f'{self.project_id}:{self.name}'


# Summary: Класс `Tag` описывает сущность и связанную с ней логику.
class Tag(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='tags')
    name = models.CharField(max_length=100)
    color = models.CharField(max_length=7)
    created_at = models.DateTimeField(auto_now_add=True)

    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        db_table = 'task_tags'
        constraints = [
            models.UniqueConstraint(fields=['project','name'], name='uq_task_tag_name_per_project'),
        ]


# Summary: Класс `TaskTemplate` описывает сущность и связанную с ней логику.
class TaskTemplate(models.Model):
    """Reusable task blueprint inside a project."""
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='task_templates')
    name = models.CharField(max_length=120)
    title = models.CharField(max_length=300)
    description = models.TextField(blank=True, null=True)
    priority = models.SmallIntegerField(default=2)
    # due date = today + due_days (optional)
    due_days = models.IntegerField(null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    tags = models.ManyToManyField(Tag, through='TaskTemplateTag', related_name='task_templates', blank=True)

    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        db_table = 'task_templates'
        constraints = [
            models.UniqueConstraint(fields=['project', 'name'], name='uq_task_template_name_per_project'),
        ]

    # Summary: Служебная функция `__str__` выполняет внутренний шаг обработки данных.
    def __str__(self):
        return f'{self.project_id}:{self.name}'


# Summary: Класс `TaskTemplateChecklistItem` описывает сущность и связанную с ней логику.
class TaskTemplateChecklistItem(models.Model):
    template = models.ForeignKey(TaskTemplate, on_delete=models.CASCADE, related_name='checklist')
    content = models.TextField()
    position = models.IntegerField(default=0)

    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        db_table = 'task_template_checklist_items'


# Summary: Класс `TaskTemplateTag` описывает сущность и связанную с ней логику.
class TaskTemplateTag(models.Model):
    template = models.ForeignKey(TaskTemplate, on_delete=models.CASCADE)
    tag = models.ForeignKey(Tag, on_delete=models.CASCADE)

    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        db_table = 'task_template_tag_map'
        unique_together = (('template', 'tag'),)


# Summary: Класс `Epic` описывает сущность эпика внутри проекта.
class Epic(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='epics')
    key = models.CharField(max_length=32)
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True, null=True)
    is_done = models.BooleanField(default=False)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='created_epics')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # Summary: Класс `Meta` описывает метаданные эпика.
    class Meta:
        db_table = 'task_epics'
        constraints = [
            models.UniqueConstraint(fields=['project', 'key'], name='uq_task_epic_key_per_project'),
        ]
        indexes = [models.Index(fields=['project', 'is_done'])]

    # Summary: Служебная функция `__str__` возвращает строку эпика.
    def __str__(self):
        return f'{self.project_id}:{self.key}'


# Summary: Класс `Sprint` описывает сущность спринта внутри проекта.
class Sprint(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='sprints')
    name = models.CharField(max_length=200)
    goal = models.TextField(blank=True, null=True)
    start_date = models.DateField()
    end_date = models.DateField()
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='created_sprints')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # Summary: Класс `Meta` описывает метаданные спринта.
    class Meta:
        db_table = 'task_sprints'
        indexes = [
            models.Index(fields=['project', 'is_active']),
            models.Index(fields=['project', 'start_date', 'end_date']),
        ]

    # Summary: Служебная функция `__str__` возвращает строку спринта.
    def __str__(self):
        return f'{self.project_id}:{self.name}'


# Summary: Класс `Task` описывает сущность и связанную с ней логику.
class Task(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='tasks')
    status = models.ForeignKey(TaskStatus, on_delete=models.RESTRICT, related_name='tasks')
    epic = models.ForeignKey(Epic, on_delete=models.SET_NULL, null=True, blank=True, related_name='tasks')
    sprint = models.ForeignKey(Sprint, on_delete=models.SET_NULL, null=True, blank=True, related_name='tasks')
    # Stable order in kanban column (lower value appears first).
    kanban_order = models.IntegerField(default=0, db_index=True)
    title = models.CharField(max_length=300)
    description = models.TextField(blank=True, null=True)
    TASK_TYPE_CHOICES = (
        ('feature', 'Feature'),
        ('bug', 'Bug'),
        ('tech_debt', 'Tech debt'),
        ('refactor', 'Refactor'),
        ('docs', 'Docs'),
        ('automation', 'Automation'),
        ('chore', 'Chore'),
    )
    task_type = models.CharField(max_length=32, choices=TASK_TYPE_CHOICES, default='feature')
    story_points = models.IntegerField(default=0)
    priority = models.SmallIntegerField(default=2)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.RESTRICT, related_name='authored_tasks')
    assignee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='assigned_tasks')
    due_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    is_deleted = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    tags = models.ManyToManyField(Tag, through='TaskTag', related_name='tasks', blank=True)

    # Users who receive updates about this task (watchers)
    watchers = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        through='TaskWatcher',
        related_name='watched_tasks',
        blank=True,
    )

    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        db_table = 'tasks'
        indexes = [
            models.Index(fields=['project']),
            models.Index(fields=['assignee']),
            models.Index(fields=['status']),
            models.Index(fields=['due_at']),
            models.Index(fields=['sprint']),
            models.Index(fields=['epic']),
            models.Index(fields=['task_type']),
        ]


# Summary: Класс `TaskTag` описывает сущность и связанную с ней логику.
class TaskTag(models.Model):
    task = models.ForeignKey(Task, on_delete=models.CASCADE)
    tag = models.ForeignKey(Tag, on_delete=models.CASCADE)

    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        db_table = 'task_tag_map'
        unique_together = (('task','tag'),)


# Summary: Класс `TaskWatcher` описывает сущность и связанную с ней логику.
class TaskWatcher(models.Model):
    task = models.ForeignKey(Task, on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        db_table = 'task_watchers'
        unique_together = (('task', 'user'),)


# Summary: Класс `ChecklistItem` описывает сущность и связанную с ней логику.
class ChecklistItem(models.Model):
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name='checklist')
    content = models.TextField()
    is_done = models.BooleanField(default=False)
    position = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        db_table = 'task_checklist_items'
        indexes = [models.Index(fields=['task'])]


# Summary: Класс `TaskComment` описывает сущность и связанную с ней логику.
class TaskComment(models.Model):
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name='comments')
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.RESTRICT, related_name='task_comments')
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    edited_at = models.DateTimeField(null=True, blank=True)
    deleted_at = models.DateTimeField(null=True, blank=True)

    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        db_table = 'task_comments'
        indexes = [models.Index(fields=['task'])]


# Summary: Класс `TaskAttachment` описывает сущность и связанную с ней логику.
class TaskAttachment(models.Model):
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name='attachments')
    uploader = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.RESTRICT, related_name='task_attachments')
    file_url = models.TextField()
    file_name = models.TextField()
    file_type = models.TextField()
    file_size = models.BigIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        db_table = 'task_attachments'
        indexes = [models.Index(fields=['task'])]


# Summary: Класс `TaskAttachmentVersion` хранит версионность файлов задачи.
class TaskAttachmentVersion(models.Model):
    attachment = models.ForeignKey(TaskAttachment, on_delete=models.CASCADE, related_name='versions')
    version = models.PositiveIntegerField()
    file_url = models.TextField()
    file_name = models.TextField()
    file_type = models.TextField()
    file_size = models.BigIntegerField()
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='task_attachment_versions')
    created_at = models.DateTimeField(auto_now_add=True)

    # Summary: Класс `Meta` описывает метаданные версий вложения.
    class Meta:
        db_table = 'task_attachment_versions'
        unique_together = (('attachment', 'version'),)
        indexes = [models.Index(fields=['attachment', 'version'])]


# Summary: Класс `TaskDependency` хранит связи между задачами.
class TaskDependency(models.Model):
    DEP_TYPE_CHOICES = (
        ('blocks', 'Blocks'),
        ('depends_on', 'Depends on'),
        ('relates', 'Relates'),
    )
    from_task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name='outgoing_dependencies')
    to_task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name='incoming_dependencies')
    dependency_type = models.CharField(max_length=32, choices=DEP_TYPE_CHOICES, default='depends_on')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='created_task_dependencies')
    created_at = models.DateTimeField(auto_now_add=True)

    # Summary: Класс `Meta` описывает метаданные зависимости задач.
    class Meta:
        db_table = 'task_dependencies'
        unique_together = (('from_task', 'to_task', 'dependency_type'),)
        indexes = [models.Index(fields=['from_task']), models.Index(fields=['to_task'])]


# Summary: Класс `TaskStatusHistory` хранит историю переходов статусов задачи.
class TaskStatusHistory(models.Model):
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name='status_history')
    from_status = models.ForeignKey(TaskStatus, on_delete=models.SET_NULL, null=True, blank=True, related_name='history_from')
    to_status = models.ForeignKey(TaskStatus, on_delete=models.SET_NULL, null=True, blank=True, related_name='history_to')
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='changed_task_statuses')
    changed_at = models.DateTimeField(auto_now_add=True)

    # Summary: Класс `Meta` описывает метаданные истории статусов.
    class Meta:
        db_table = 'task_status_history'
        indexes = [models.Index(fields=['task', 'changed_at'])]


# Summary: Класс `TaskBlockEvent` хранит события блокировки/разблокировки задачи.
class TaskBlockEvent(models.Model):
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name='block_events')
    is_blocked = models.BooleanField(default=True)
    reason = models.TextField(blank=True, null=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='task_block_events')
    created_at = models.DateTimeField(auto_now_add=True)

    # Summary: Класс `Meta` описывает метаданные событий блокировки.
    class Meta:
        db_table = 'task_block_events'
        indexes = [models.Index(fields=['task', 'created_at'])]


# Summary: Класс `TaskSLAPolicy` хранит SLA-политику для задач workspace.
class TaskSLAPolicy(models.Model):
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name='task_sla_policies')
    name = models.CharField(max_length=120)
    task_type = models.CharField(max_length=32, choices=Task.TASK_TYPE_CHOICES, blank=True, null=True)
    priority = models.SmallIntegerField(blank=True, null=True)
    response_hours = models.PositiveIntegerField(default=4)
    resolve_hours = models.PositiveIntegerField(default=24)
    warn_before_hours = models.PositiveIntegerField(default=2)
    auto_escalate_priority = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='created_sla_policies')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # Summary: Класс `Meta` описывает метаданные SLA-политики.
    class Meta:
        db_table = 'task_sla_policies'
        indexes = [models.Index(fields=['workspace', 'is_active'])]


# Summary: Класс `TaskSLAEvent` хранит события SLA (warning/breach/escalation).
class TaskSLAEvent(models.Model):
    EVENT_CHOICES = (
        ('warning', 'Warning'),
        ('breach', 'Breach'),
        ('escalation', 'Escalation'),
    )
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name='sla_events')
    policy = models.ForeignKey(TaskSLAPolicy, on_delete=models.SET_NULL, null=True, blank=True, related_name='events')
    event_type = models.CharField(max_length=32, choices=EVENT_CHOICES)
    details = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    # Summary: Класс `Meta` описывает метаданные SLA-события.
    class Meta:
        db_table = 'task_sla_events'
        indexes = [models.Index(fields=['task', 'event_type', 'created_at'])]


# Summary: Класс `TaskAutomationRule` хранит правила автоматизации задач.
class TaskAutomationRule(models.Model):
    TRIGGER_CHOICES = (
        ('task_created', 'Task created'),
        ('task_updated', 'Task updated'),
        ('task_status_changed', 'Task status changed'),
        ('task_overdue', 'Task overdue'),
    )

    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name='task_automation_rules')
    name = models.CharField(max_length=160)
    trigger = models.CharField(max_length=32, choices=TRIGGER_CHOICES)
    conditions = models.JSONField(default=dict, blank=True)
    actions = models.JSONField(default=dict, blank=True)
    is_active = models.BooleanField(default=True)
    last_run_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='created_task_automation_rules')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # Summary: Класс `Meta` описывает метаданные правила автоматизации.
    class Meta:
        db_table = 'task_automation_rules'
        indexes = [models.Index(fields=['workspace', 'trigger', 'is_active'])]
