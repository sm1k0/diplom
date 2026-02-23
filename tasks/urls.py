from rest_framework.routers import DefaultRouter

from .views import (
    ChecklistItemViewSet,
    EpicViewSet,
    SprintViewSet,
    TagViewSet,
    TaskAttachmentViewSet,
    TaskAutomationRuleViewSet,
    TaskBlockEventViewSet,
    TaskCommentViewSet,
    TaskDependencyViewSet,
    TaskSLAEventViewSet,
    TaskSLAPolicyViewSet,
    TaskStatusViewSet,
    TaskStatusHistoryViewSet,
    TaskTemplateViewSet,
    TaskViewSet,
)

router = DefaultRouter()
router.register(r'statuses', TaskStatusViewSet, basename='task-status')
router.register(r'status-history', TaskStatusHistoryViewSet, basename='task-status-history')
router.register(r'tags', TagViewSet, basename='task-tag')
router.register(r'templates', TaskTemplateViewSet, basename='task-template')
router.register(r'epics', EpicViewSet, basename='task-epic')
router.register(r'sprints', SprintViewSet, basename='task-sprint')
router.register(r'dependencies', TaskDependencyViewSet, basename='task-dependency')
router.register(r'blocks', TaskBlockEventViewSet, basename='task-block')
router.register(r'sla-policies', TaskSLAPolicyViewSet, basename='task-sla-policy')
router.register(r'sla-events', TaskSLAEventViewSet, basename='task-sla-event')
router.register(r'automation-rules', TaskAutomationRuleViewSet, basename='task-automation-rule')
router.register(r'checklist', ChecklistItemViewSet, basename='task-checklist')
router.register(r'comments', TaskCommentViewSet, basename='task-comment')
router.register(r'attachments', TaskAttachmentViewSet, basename='task-attachment')
router.register(r'', TaskViewSet, basename='task')

urlpatterns = router.urls
