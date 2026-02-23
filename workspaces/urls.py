from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import WorkspaceInviteAcceptAPIView, WorkspaceRoleViewSet, WorkspaceViewSet

router = DefaultRouter()
# IMPORTANT: register 'roles' BEFORE '' so it doesn't get captured as pk='roles'
router.register(r'roles', WorkspaceRoleViewSet, basename='workspace-role')
router.register(r'', WorkspaceViewSet, basename='workspace')

urlpatterns = [
    path('invites/<uuid:token>/accept/', WorkspaceInviteAcceptAPIView.as_view(), name='workspace-invite-accept'),
]

urlpatterns += router.urls
