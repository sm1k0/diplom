from rest_framework.routers import DefaultRouter

from .views import NotificationTypeViewSet, NotificationViewSet

router = DefaultRouter()
router.register(r'types', NotificationTypeViewSet, basename='notification-type')
router.register(r'', NotificationViewSet, basename='notification')

urlpatterns = router.urls
