# CODE SUMMARY

Автоматически сформированное summary по функциям и классам backend-кода (без `migrations/`).

## `accounts/admin.py`

### Classes

- `UserAdmin` — Класс `UserAdmin`: UserAdmin.

## `accounts/apps.py`

### Classes

- `AccountsConfig` — Класс `AccountsConfig`: AccountsConfig.

## `accounts/middleware.py`

### Classes

- `UserLanguageMiddleware` — Persist user-selected language across sessions.
  - `process_request(self, request)` — Метод `process_request`: Process request.

## `accounts/models.py`

### Classes

- `User` — Custom user to enforce unique email and store profile fields.
  - `custom_theme_css(self)` — Return a safe inline CSS vars string like: "--bg:#000;--primary:#fff".
  - `custom_theme_css_inline(self)` — Template-safe accessor for CSS vars.

## `accounts/serializers.py`

### Classes

- `UserSerializer` — Класс `UserSerializer`: UserSerializer.
- `UserUpdateSerializer` — Класс `UserUpdateSerializer`: UserUpdateSerializer.
- `RegisterSerializer` — Класс `RegisterSerializer`: RegisterSerializer.
  - `validate_password(self, value)` — Метод `validate_password`: Validate password.
  - `create(self, validated_data)` — Метод `create`: Create.
- `EmailOrUsernameTokenObtainPairSerializer` — Allow login by username or email in the `username` field.
  - `authenticate(self, attrs)` — Метод `authenticate`: Authenticate.
  - `get_token(cls, user)` — Метод `get_token`: Get token.
  - `validate(self, attrs)` — Метод `validate`: Validate.

## `accounts/views.py`

### Classes

- `RegisterView` — Класс `RegisterView`: RegisterView.
- `LoginView` — Класс `LoginView`: LoginView.
- `RefreshView` — Класс `RefreshView`: RefreshView.
- `MeView` — Класс `MeView`: MeView.
  - `get(self, request)` — Метод `get`: Get.
  - `patch(self, request)` — Метод `patch`: Patch.

## `analytics/apps.py`

### Classes

- `AnalyticsConfig` — Класс `AnalyticsConfig`: AnalyticsConfig.

## `audit/admin.py`

### Classes

- `ActivityLogAdmin` — Класс `ActivityLogAdmin`: ActivityLogAdmin.

## `audit/apps.py`

### Classes

- `AuditConfig` — Класс `AuditConfig`: AuditConfig.

## `audit/models.py`

### Classes

- `ActivityLog` — Класс `ActivityLog`: ActivityLog.

## `audit/serializers.py`

### Classes

- `ActivityLogSerializer` — Класс `ActivityLogSerializer`: ActivityLogSerializer.

## `audit/views.py`

### Classes

- `ActivityLogViewSet` — Класс `ActivityLogViewSet`: ActivityLogViewSet.
  - `get_queryset(self)` — Метод `get_queryset`: Get queryset.

## `chat/admin.py`

### Classes

- `ChatTypeAdmin` — Класс `ChatTypeAdmin`: ChatTypeAdmin.
- `MessageTypeAdmin` — Класс `MessageTypeAdmin`: MessageTypeAdmin.
- `ChatAdmin` — Класс `ChatAdmin`: ChatAdmin.
- `ChatMemberAdmin` — Класс `ChatMemberAdmin`: ChatMemberAdmin.
- `MessageAdmin` — Класс `MessageAdmin`: MessageAdmin.
- `MessageAttachmentAdmin` — Класс `MessageAttachmentAdmin`: MessageAttachmentAdmin.

## `chat/apps.py`

### Classes

- `ChatConfig` — Класс `ChatConfig`: ChatConfig.

## `chat/consumers.py`

### Functions

- `_is_member(chat_id, user_id)` — Функция `_is_member`: Is member.
- `_create_message(chat_id, sender_id, body)` — Функция `_create_message`: Create message.
- `_notify_chat_members(chat_id, sender_id, body, message_id)` — Create notifications for chat members (except sender) and push via WS.

### Classes

- `ChatConsumer` — Класс `ChatConsumer`: ChatConsumer.
  - `connect(self)` — Метод `connect`: Connect.
  - `disconnect(self, close_code)` — Метод `disconnect`: Disconnect.
  - `receive(self, text_data=..., bytes_data=...)` — Метод `receive`: Receive.
  - `chat_message(self, event)` — Метод `chat_message`: Chat message.

## `chat/jwt_middleware.py`

### Functions

- `_get_user(user_id)` — Функция `_get_user`: Get user.
- `JwtAuthMiddlewareStack(inner)` — Функция `JwtAuthMiddlewareStack`: JwtAuthMiddlewareStack.

### Classes

- `OptionalJwtAuthMiddleware` — Optional JWT auth for Channels via querystring: ws://...?...token=<access>
  - `__init__(self, inner)` — Метод `__init__`: Init.
  - `__call__(self, scope, receive, send)` — Метод `__call__`: Call.
- `JwtAuthMiddleware` — Класс `JwtAuthMiddleware`: JwtAuthMiddleware.

## `chat/models.py`

### Classes

- `ChatType` — Класс `ChatType`: ChatType.
  - `__str__(self)` — Метод `__str__`: Str.
- `MessageType` — Класс `MessageType`: MessageType.
  - `__str__(self)` — Метод `__str__`: Str.
- `Chat` — Класс `Chat`: Chat.
  - `save(self, *args, **kwargs)` — Метод `save`: Save.
- `ChatMember` — Класс `ChatMember`: ChatMember.
- `Message` — Класс `Message`: Message.
- `MessageAttachment` — Класс `MessageAttachment`: MessageAttachment.

## `chat/serializers.py`

### Classes

- `ChatTypeSerializer` — Класс `ChatTypeSerializer`: ChatTypeSerializer.
- `ChatSerializer` — Класс `ChatSerializer`: ChatSerializer.
- `ChatCreateSerializer` — Класс `ChatCreateSerializer`: ChatCreateSerializer.
- `ChatMemberSerializer` — Класс `ChatMemberSerializer`: ChatMemberSerializer.
- `MessageAttachmentSerializer` — Класс `MessageAttachmentSerializer`: MessageAttachmentSerializer.
- `MessageSerializer` — Класс `MessageSerializer`: MessageSerializer.

## `chat/views.py`

### Functions

- `_ensure_workspace_member(user, workspace_id)` — Функция `_ensure_workspace_member`: Ensure workspace member.
- `_ensure_chat_member(user, chat)` — Функция `_ensure_chat_member`: Ensure chat member.

### Classes

- `ChatTypeViewSet` — Класс `ChatTypeViewSet`: ChatTypeViewSet.
- `ChatViewSet` — Класс `ChatViewSet`: ChatViewSet.
  - `get_queryset(self)` — Метод `get_queryset`: Get queryset.
  - `create(self, request, *args, **kwargs)` — Метод `create`: Create.
  - `members(self, request, pk=...)` — Метод `members`: Members.
  - `mark_read(self, request, pk=...)` — Метод `mark_read`: Mark read.
- `MessageViewSet` — Класс `MessageViewSet`: MessageViewSet.
  - `get_queryset(self)` — Метод `get_queryset`: Get queryset.
  - `perform_create(self, serializer)` — Метод `perform_create`: Perform create.

## `config/pagination.py`

### Classes

- `NeoPagePagination` — Default UI pagination.
- `OptionalPaginationMixin` — Opt-in pagination.
  - `list(self, request, *args, **kwargs)` — Метод `list`: List.

## `notifications/admin.py`

### Classes

- `NotificationTypeAdmin` — Класс `NotificationTypeAdmin`: NotificationTypeAdmin.
- `NotificationAdmin` — Класс `NotificationAdmin`: NotificationAdmin.

## `notifications/apps.py`

### Classes

- `NotificationsConfig` — Класс `NotificationsConfig`: NotificationsConfig.

## `notifications/consumers.py`

### Classes

- `NotificationsConsumer` — Per-user notifications stream.
  - `connect(self)` — Метод `connect`: Connect.
  - `disconnect(self, close_code)` — Метод `disconnect`: Disconnect.
  - `notif_event(self, event)` — Метод `notif_event`: Notif event.

## `notifications/models.py`

### Classes

- `NotificationType` — Класс `NotificationType`: NotificationType.
  - `__str__(self)` — Метод `__str__`: Str.
- `Notification` — Класс `Notification`: Notification.

## `notifications/serializers.py`

### Classes

- `NotificationTypeSerializer` — Класс `NotificationTypeSerializer`: NotificationTypeSerializer.
- `NotificationSerializer` — Класс `NotificationSerializer`: NotificationSerializer.

## `notifications/services.py`

### Functions

- `_get_type(code)` — Функция `_get_type`: Get type.
- `create_notification(*, user_id, type_code, payload, is_read=...)` — Функция `create_notification`: Create notification.
- `push_notification(*, user_id, notification, title, type_code)` — Push one notification to the user's websocket group.
- `create_and_push(*, user_id, type_code, title, payload=...)` — Create notification in DB and push via websocket.
- `extract_mentions(text)` — Функция `extract_mentions`: Extract mentions.
- `notify_mentions(*, text, title, payload, exclude_user_id=...)` — Notify mentioned users (@username) if they have notify_mentions enabled.

### Classes

- `NotifPayload` — Класс `NotifPayload`: NotifPayload.

## `notifications/views.py`

### Classes

- `NotificationTypeViewSet` — Класс `NotificationTypeViewSet`: NotificationTypeViewSet.
- `NotificationViewSet` — Класс `NotificationViewSet`: NotificationViewSet.
  - `get_queryset(self)` — Метод `get_queryset`: Get queryset.
  - `unread_count(self, request)` — Метод `unread_count`: Unread count.
  - `mark_read(self, request)` — Метод `mark_read`: Mark read.

## `projects/admin.py`

### Classes

- `ProjectRoleAdmin` — Класс `ProjectRoleAdmin`: ProjectRoleAdmin.
- `ProjectAdmin` — Класс `ProjectAdmin`: ProjectAdmin.
- `ProjectMemberAdmin` — Класс `ProjectMemberAdmin`: ProjectMemberAdmin.

## `projects/apps.py`

### Classes

- `ProjectsConfig` — Класс `ProjectsConfig`: ProjectsConfig.
  - `ready(self)` — Метод `ready`: Ready.

## `projects/models.py`

### Classes

- `ProjectRole` — Класс `ProjectRole`: ProjectRole.
  - `__str__(self)` — Метод `__str__`: Str.
- `Project` — Класс `Project`: Project.
  - `__str__(self)` — Метод `__str__`: Str.
- `ProjectMember` — Класс `ProjectMember`: ProjectMember.
  - `__str__(self)` — Метод `__str__`: Str.

## `projects/permissions.py`

### Classes

- `IsProjectMember` — Класс `IsProjectMember`: IsProjectMember.
  - `has_object_permission(self, request, view, obj)` — Метод `has_object_permission`: Has object permission.
- `IsProjectManager` — Класс `IsProjectManager`: IsProjectManager.
  - `has_object_permission(self, request, view, obj)` — Метод `has_object_permission`: Has object permission.

## `projects/serializers.py`

### Classes

- `ProjectRoleSerializer` — Класс `ProjectRoleSerializer`: ProjectRoleSerializer.
- `ProjectSerializer` — Класс `ProjectSerializer`: ProjectSerializer.
  - `validate_workspace_id(self, value)` — Метод `validate_workspace_id`: Validate workspace id.
  - `create(self, validated_data)` — Метод `create`: Create.
- `ProjectMemberSerializer` — Класс `ProjectMemberSerializer`: ProjectMemberSerializer.
  - `validate_role_id(self, value)` — Метод `validate_role_id`: Validate role id.

## `projects/signals.py`

### Functions

- `create_project_defaults(sender, instance, created, **kwargs)` — Функция `create_project_defaults`: Create project defaults.

## `projects/views.py`

### Classes

- `ProjectViewSet` — Класс `ProjectViewSet`: ProjectViewSet.
  - `get_queryset(self)` — Метод `get_queryset`: Get queryset.
  - `perform_create(self, serializer)` — Метод `perform_create`: Perform create.
  - `get_permissions(self)` — Метод `get_permissions`: Get permissions.
  - `members(self, request, pk=...)` — Метод `members`: Members.
  - `update_member(self, request, pk=..., user_id=...)` — Метод `update_member`: Update member.
- `ProjectRoleViewSet` — Класс `ProjectRoleViewSet`: ProjectRoleViewSet.

## `reports/apps.py`

### Classes

- `ReportsConfig` — Класс `ReportsConfig`: ReportsConfig.

## `reports/exporters.py`

### Functions

- `_append_charts_csv(w, charts)` — Функция `_append_charts_csv`: Append charts csv.
- `_tasks_to_csv(payload)` — Функция `_tasks_to_csv`: Tasks to csv.
- `_write_charts_sheet(wb, payload)` — Функция `_write_charts_sheet`: Write charts sheet.
- `_tasks_to_xlsx(payload)` — Функция `_tasks_to_xlsx`: Tasks to xlsx.
- `_tasks_to_docx(payload)` — Функция `_tasks_to_docx`: Tasks to docx.
- `normalize_export_format(fmt)` — Normalize format aliases.
- `export_report(payload, fmt)` — Функция `export_report`: Export report.

### Classes

- `ExportPayload` — Класс `ExportPayload`: ExportPayload.

## `reports/views.py`

### Functions

- `_workspace_ids_for_member(user)` — Функция `_workspace_ids_for_member`: Workspace ids for member.
- `_allowed_workspace_ids(user, code)` — Функция `_allowed_workspace_ids`: Allowed workspace ids.

### Classes

- `SummaryView` — Класс `SummaryView`: SummaryView.
  - `get(self, request)` — Метод `get`: Get.
- `SearchView` — Global search across projects, tasks and messages.
  - `get(self, request)` — Метод `get`: Get.
- `ChartsView` — Charts payload for Analytics page.
  - `get(self, request)` — Метод `get`: Get.
- `ExportView` — Export report in docx/xlsx/csv.
  - `get(self, request)` — Метод `get`: Get.

## `seed_big.py`

### Functions

- `upsert_user(email, username, first_name, last_name, is_staff=..., is_superuser=..., password=...)` — Функция `upsert_user`: Upsert user.
- `ensure_roles()` — Функция `ensure_roles`: Ensure roles.
- `ensure_notification_types()` — Функция `ensure_notification_types`: Ensure notification types.
- `ensure_statuses(project, creator)` — Функция `ensure_statuses`: Ensure statuses.
- `ensure_tags(project)` — Функция `ensure_tags`: Ensure tags.
- `create_templates(project, creator, tags, count=...)` — Функция `create_templates`: Create templates.
- `ensure_chat_types()` — Функция `ensure_chat_types`: Ensure chat types.
- `ensure_message_types()` — Функция `ensure_message_types`: Ensure message types.
- `get_or_create_project_chat(project, owner)` — Функция `get_or_create_project_chat`: Get or create project chat.
- `get_or_create_direct_chat(ws, u1, u2, creator)` — Функция `get_or_create_direct_chat`: Get or create direct chat.
- `add_members_to_chat(chat, users)` — Функция `add_members_to_chat`: Add members to chat.
- `add_messages(chat, users, n=...)` — Функция `add_messages`: Add messages.
- `create_tasks(project, statuses, users, tags, total=...)` — Функция `create_tasks`: Create tasks.
- `create_fake_notifications(users, per_user=...)` — Функция `create_fake_notifications`: Create fake notifications.
- `run()` — Функция `run`: Run.

## `seed_demo.py`

### Functions

- `upsert_user(email, username, first_name, last_name, is_staff=..., is_superuser=..., password=...)` — Функция `upsert_user`: Upsert user.
- `ensure_roles()` — Функция `ensure_roles`: Ensure roles.
- `ensure_statuses(project, creator)` — Функция `ensure_statuses`: Ensure statuses.
- `seed_project_data(project, owner, admin, member)` — Функция `seed_project_data`: Seed project data.
- `run()` — Функция `run`: Run.

## `seed_demo_fixed.py`

### Functions

- `upsert_user(email, username, first_name, last_name, is_staff=..., is_superuser=..., password=...)` — Функция `upsert_user`: Upsert user.
- `ensure_roles()` — Функция `ensure_roles`: Ensure roles.
- `ensure_statuses(project, creator)` — Функция `ensure_statuses`: Ensure statuses.
- `seed_project(project, owner, admin, member)` — Функция `seed_project`: Seed project.
- `run()` — Функция `run`: Run.

## `siteui/apps.py`

### Classes

- `SiteuiConfig` — Класс `SiteuiConfig`: SiteuiConfig.

## `siteui/context_processors.py`

### Functions

- `ui_flags(request)` — Template flags.

## `siteui/forms.py`

### Classes

- `RegisterForm` — Класс `RegisterForm`: RegisterForm.
  - `__init__(self, *args, **kwargs)` — Метод `__init__`: Init.
  - `clean(self)` — Метод `clean`: Clean.
  - `save(self, commit=...)` — Метод `save`: Save.
- `SettingsForm` — Класс `SettingsForm`: SettingsForm.
  - `__init__(self, *args, **kwargs)` — Метод `__init__`: Init.
  - `clean_theme_custom(self)` — Метод `clean_theme_custom`: Clean theme custom.

## `siteui/views.py`

### Functions

- `home(request)` — Функция `home`: Home.
- `login_view(request)` — Функция `login_view`: Login view.
- `logout_view(request)` — Функция `logout_view`: Logout view.
- `register_view(request)` — Функция `register_view`: Register view.
- `forgot_password_view(request)` — Функция `forgot_password_view`: Forgot password view.
- `dashboard(request)` — Функция `dashboard`: Dashboard.
- `tasks_list(request)` — Функция `tasks_list`: Tasks list.
- `tasks_kanban(request)` — Функция `tasks_kanban`: Tasks kanban.
- `task_detail(request, task_id)` — Функция `task_detail`: Task detail.
- `task_create(request)` — Функция `task_create`: Task create.
- `search_view(request)` — Функция `search_view`: Search view.
- `projects_list(request)` — Функция `projects_list`: Projects list.
- `project_detail(request, project_id)` — Функция `project_detail`: Project detail.
- `analytics_view(request)` — Функция `analytics_view`: Analytics view.
- `calendar_view(request)` — Функция `calendar_view`: Calendar view.
- `notifications_view(request)` — Функция `notifications_view`: Notifications view.
- `admin_panel_view(request)` — Функция `admin_panel_view`: Admin panel view.
- `messages_view(request)` — Функция `messages_view`: Messages view.
- `profile_view(request)` — Функция `profile_view`: Profile view.
- `settings_view(request)` — Функция `settings_view`: Settings view.

## `tasks/admin.py`

### Classes

- `TaskStatusAdmin` — Класс `TaskStatusAdmin`: TaskStatusAdmin.
- `TagAdmin` — Класс `TagAdmin`: TagAdmin.
- `TaskAdmin` — Класс `TaskAdmin`: TaskAdmin.
- `TaskCommentAdmin` — Класс `TaskCommentAdmin`: TaskCommentAdmin.
- `ChecklistItemAdmin` — Класс `ChecklistItemAdmin`: ChecklistItemAdmin.
- `TaskAttachmentAdmin` — Класс `TaskAttachmentAdmin`: TaskAttachmentAdmin.
- `TaskTagAdmin` — Класс `TaskTagAdmin`: TaskTagAdmin.
- `TaskWatcherAdmin` — Класс `TaskWatcherAdmin`: TaskWatcherAdmin.

## `tasks/apps.py`

### Classes

- `TasksConfig` — Класс `TasksConfig`: TasksConfig.

## `tasks/models.py`

### Classes

- `TaskStatus` — Класс `TaskStatus`: TaskStatus.
  - `__str__(self)` — Метод `__str__`: Str.
- `Tag` — Класс `Tag`: Tag.
- `TaskTemplate` — Reusable task blueprint inside a project.
  - `__str__(self)` — Метод `__str__`: Str.
- `TaskTemplateChecklistItem` — Класс `TaskTemplateChecklistItem`: TaskTemplateChecklistItem.
- `TaskTemplateTag` — Класс `TaskTemplateTag`: TaskTemplateTag.
- `Task` — Класс `Task`: Task.
- `TaskTag` — Класс `TaskTag`: TaskTag.
- `TaskWatcher` — Класс `TaskWatcher`: TaskWatcher.
- `ChecklistItem` — Класс `ChecklistItem`: ChecklistItem.
- `TaskComment` — Класс `TaskComment`: TaskComment.
- `TaskAttachment` — Класс `TaskAttachment`: TaskAttachment.

## `tasks/permissions.py`

### Classes

- `IsTaskProjectMember` — Класс `IsTaskProjectMember`: IsTaskProjectMember.
  - `has_object_permission(self, request, view, obj)` — Метод `has_object_permission`: Has object permission.

## `tasks/serializers.py`

### Classes

- `TaskStatusSerializer` — Класс `TaskStatusSerializer`: TaskStatusSerializer.
- `TagSerializer` — Класс `TagSerializer`: TagSerializer.
- `TaskTemplateChecklistItemSerializer` — Класс `TaskTemplateChecklistItemSerializer`: TaskTemplateChecklistItemSerializer.
- `TaskTemplateSerializer` — Класс `TaskTemplateSerializer`: TaskTemplateSerializer.
  - `create(self, validated_data)` — Метод `create`: Create.
  - `update(self, instance, validated_data)` — Метод `update`: Update.
- `ChecklistItemSerializer` — Класс `ChecklistItemSerializer`: ChecklistItemSerializer.
- `TaskCommentSerializer` — Класс `TaskCommentSerializer`: TaskCommentSerializer.
- `TaskAttachmentSerializer` — Класс `TaskAttachmentSerializer`: TaskAttachmentSerializer.
- `TaskSerializer` — Класс `TaskSerializer`: TaskSerializer.
  - `create(self, validated_data)` — Метод `create`: Create.
  - `update(self, instance, validated_data)` — Метод `update`: Update.

## `tasks/views.py`

### Functions

- `_is_project_member(user, project_id)` — Функция `_is_project_member`: Is project member.
- `_workspace_id_for_project(project_id)` — Функция `_workspace_id_for_project`: Workspace id for project.
- `_has_workspace_permission_for_project(user, project_id, code)` — Функция `_has_workspace_permission_for_project`: Has workspace permission for project.
- `_can_manage_project_with_workspace_fallback(user, project_id)` — Функция `_can_manage_project_with_workspace_fallback`: Can manage project with workspace fallback.
- `_is_project_manager_or_ws_admin(user, project_id)` — Allow template management for project managers or workspace admin/owner.

### Classes

- `TaskTemplateViewSet` — Класс `TaskTemplateViewSet`: TaskTemplateViewSet.
  - `get_queryset(self)` — Метод `get_queryset`: Get queryset.
  - `perform_create(self, serializer)` — Метод `perform_create`: Perform create.
  - `perform_update(self, serializer)` — Метод `perform_update`: Perform update.
  - `perform_destroy(self, instance)` — Метод `perform_destroy`: Perform destroy.
- `TaskStatusViewSet` — Класс `TaskStatusViewSet`: TaskStatusViewSet.
  - `get_queryset(self)` — Метод `get_queryset`: Get queryset.
  - `_require_manage_rights(self, project_id)` — Метод `_require_manage_rights`: Require manage rights.
  - `perform_create(self, serializer)` — Метод `perform_create`: Perform create.
  - `perform_update(self, serializer)` — Метод `perform_update`: Perform update.
  - `perform_destroy(self, instance)` — Метод `perform_destroy`: Perform destroy.
  - `reorder(self, request)` — Reorder columns inside a project.
- `TagViewSet` — Класс `TagViewSet`: TagViewSet.
  - `get_queryset(self)` — Метод `get_queryset`: Get queryset.
- `TaskViewSet` — Класс `TaskViewSet`: TaskViewSet.
  - `get_queryset(self)` — Метод `get_queryset`: Get queryset.
  - `perform_create(self, serializer)` — Метод `perform_create`: Perform create.
  - `perform_update(self, serializer)` — Метод `perform_update`: Perform update.
  - `change_status(self, request, pk=...)` — Метод `change_status`: Change status.
- `ChecklistItemViewSet` — Класс `ChecklistItemViewSet`: ChecklistItemViewSet.
  - `get_queryset(self)` — Метод `get_queryset`: Get queryset.
- `TaskCommentViewSet` — Класс `TaskCommentViewSet`: TaskCommentViewSet.
  - `get_queryset(self)` — Метод `get_queryset`: Get queryset.
  - `perform_create(self, serializer)` — Метод `perform_create`: Perform create.
- `TaskAttachmentViewSet` — Класс `TaskAttachmentViewSet`: TaskAttachmentViewSet.
  - `get_queryset(self)` — Метод `get_queryset`: Get queryset.
  - `perform_create(self, serializer)` — Метод `perform_create`: Perform create.

## `workspaces/admin.py`

### Classes

- `WorkspaceRoleAdmin` — Класс `WorkspaceRoleAdmin`: WorkspaceRoleAdmin.
- `WorkspaceAdmin` — Класс `WorkspaceAdmin`: WorkspaceAdmin.
- `WorkspaceMemberAdmin` — Класс `WorkspaceMemberAdmin`: WorkspaceMemberAdmin.
- `WorkspaceInviteAdmin` — Класс `WorkspaceInviteAdmin`: WorkspaceInviteAdmin.
- `WorkspaceRolePermissionAdmin` — Класс `WorkspaceRolePermissionAdmin`: WorkspaceRolePermissionAdmin.

## `workspaces/apps.py`

### Classes

- `WorkspacesConfig` — Класс `WorkspacesConfig`: WorkspacesConfig.

## `workspaces/models.py`

### Classes

- `WorkspaceRole` — Класс `WorkspaceRole`: WorkspaceRole.
  - `__str__(self)` — Метод `__str__`: Str.
- `Workspace` — Класс `Workspace`: Workspace.
  - `__str__(self)` — Метод `__str__`: Str.
- `WorkspaceMember` — Класс `WorkspaceMember`: WorkspaceMember.
  - `__str__(self)` — Метод `__str__`: Str.
- `WorkspaceRolePermission` — Класс `WorkspaceRolePermission`: WorkspaceRolePermission.
  - `__str__(self)` — Метод `__str__`: Str.
- `WorkspaceInvite` — Класс `WorkspaceInvite`: WorkspaceInvite.
  - `is_active(self)` — Метод `is_active`: Is active.

## `workspaces/permissions.py`

### Classes

- `IsWorkspaceMember` — Класс `IsWorkspaceMember`: IsWorkspaceMember.
  - `has_object_permission(self, request, view, obj)` — Метод `has_object_permission`: Has object permission.
- `IsWorkspaceAdminOrOwner` — Класс `IsWorkspaceAdminOrOwner`: IsWorkspaceAdminOrOwner.
  - `has_object_permission(self, request, view, obj)` — Метод `has_object_permission`: Has object permission.

## `workspaces/role_permissions.py`

### Functions

- `permission_codes()` — Функция `permission_codes`: Permission codes.
- `permission_catalog()` — Функция `permission_catalog`: Permission catalog.
- `default_permissions_for_role(role_code)` — Функция `default_permissions_for_role`: Default permissions for role.
- `has_workspace_permission(user, workspace_id, code)` — Функция `has_workspace_permission`: Has workspace permission.
- `workspace_permission_matrix(workspace_id)` — Функция `workspace_permission_matrix`: Workspace permission matrix.

## `workspaces/serializers.py`

### Classes

- `WorkspaceRoleSerializer` — Класс `WorkspaceRoleSerializer`: WorkspaceRoleSerializer.
- `WorkspaceSerializer` — Класс `WorkspaceSerializer`: WorkspaceSerializer.
  - `_ascii_slugify(self, value)` — Метод `_ascii_slugify`: Ascii slugify.
  - `validate_slug(self, value)` — Метод `validate_slug`: Validate slug.
- `WorkspaceMemberSerializer` — Класс `WorkspaceMemberSerializer`: WorkspaceMemberSerializer.
  - `validate_role_id(self, value)` — Метод `validate_role_id`: Validate role id.
- `WorkspaceInviteSerializer` — Класс `WorkspaceInviteSerializer`: WorkspaceInviteSerializer.
  - `validate_role_id(self, value)` — Метод `validate_role_id`: Validate role id.

## `workspaces/views.py`

### Classes

- `WorkspaceViewSet` — Класс `WorkspaceViewSet`: WorkspaceViewSet.
  - `get_queryset(self)` — Метод `get_queryset`: Get queryset.
  - `perform_create(self, serializer)` — Метод `perform_create`: Perform create.
  - `get_permissions(self)` — Метод `get_permissions`: Get permissions.
  - `members(self, request, pk=...)` — Метод `members`: Members.
  - `update_member(self, request, pk=..., user_id=...)` — Метод `update_member`: Update member.
  - `invites(self, request, pk=...)` — List/create invites for workspace (admin/owner).
  - `permissions_matrix(self, request, pk=...)` — Метод `permissions_matrix`: Permissions matrix.
- `WorkspaceInviteAcceptAPIView` — Класс `WorkspaceInviteAcceptAPIView`: WorkspaceInviteAcceptAPIView.
  - `post(self, request, token)` — Метод `post`: Post.
- `WorkspaceRoleViewSet` — Класс `WorkspaceRoleViewSet`: WorkspaceRoleViewSet.
