from django.urls import path

from . import views

app_name = "ui"

urlpatterns = [
    path("", views.home, name="home"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("register/", views.register_view, name="register"),
    path("forgot-password/", views.forgot_password_view, name="forgot"),

    path("dashboard/", views.dashboard, name="dashboard"),
    path("tasks/", views.tasks_list, name="tasks_list"),
    path("tasks/kanban/", views.tasks_kanban, name="tasks_kanban"),
    path("tasks/create/", views.task_create, name="task_create"),
    path("tasks/<int:task_id>/", views.task_detail, name="task_detail"),

    path("search/", views.search_view, name="search"),

    path("projects/", views.projects_list, name="projects_list"),
    path("projects/<int:project_id>/", views.project_detail, name="project_detail"),

    path("analytics/", views.analytics_view, name="analytics"),
    path("analytics/ai/", views.analytics_ai_view, name="analytics_ai"),
    path("calendar/", views.calendar_view, name="calendar"),
    path("notifications/", views.notifications_view, name="notifications"),
    path("admin-panel/", views.admin_panel_view, name="admin_panel"),
    path("messages/", views.messages_view, name="messages"),
    path("profile/", views.profile_view, name="profile"),
    path("settings/", views.settings_view, name="settings"),
]
