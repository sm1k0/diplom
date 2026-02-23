from django.urls import path

from .views import (
    LoginView,
    MeAvatarUploadView,
    MeView,
    RefreshView,
    RegisterView,
    SessionListView,
    SessionRevokeView,
    TwoFADisableView,
    TwoFAEnableView,
    TwoFARegenerateBackupView,
    TwoFASetupView,
    TwoFAStatusView,
)

urlpatterns = [
    path('register/', RegisterView.as_view(), name='register'),
    path('login/', LoginView.as_view(), name='login'),
    path('refresh/', RefreshView.as_view(), name='token_refresh'),
    path('me/', MeView.as_view(), name='me'),
    path('me/avatar/', MeAvatarUploadView.as_view(), name='me_avatar_upload'),
    path('2fa/status/', TwoFAStatusView.as_view(), name='twofa_status'),
    path('2fa/setup/', TwoFASetupView.as_view(), name='twofa_setup'),
    path('2fa/enable/', TwoFAEnableView.as_view(), name='twofa_enable'),
    path('2fa/disable/', TwoFADisableView.as_view(), name='twofa_disable'),
    path('2fa/regenerate-backup/', TwoFARegenerateBackupView.as_view(), name='twofa_regenerate_backup'),
    path('sessions/', SessionListView.as_view(), name='sessions_list'),
    path('sessions/<str:session_key>/', SessionRevokeView.as_view(), name='sessions_revoke'),
]
