from rest_framework.routers import DefaultRouter

from .views import ChatTypeViewSet, ChatViewSet, MessageViewSet

router = DefaultRouter()
router.register(r'types', ChatTypeViewSet, basename='chat-type')
router.register(r'chats', ChatViewSet, basename='chat')
router.register(r'messages', MessageViewSet, basename='message')

urlpatterns = router.urls
