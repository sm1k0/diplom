from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from config.pagination import OptionalPaginationMixin

from .models import Notification, NotificationType
from .serializers import NotificationSerializer, NotificationTypeSerializer


# Summary: Класс `NotificationTypeViewSet` описывает сущность и связанную с ней логику.
class NotificationTypeViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    queryset = NotificationType.objects.all()
    serializer_class = NotificationTypeSerializer
    permission_classes = [IsAuthenticated]


# Summary: Класс `NotificationViewSet` описывает сущность и связанную с ней логику.
class NotificationViewSet(OptionalPaginationMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]

    # Summary: Функция `get_queryset` реализует сценарий: get queryset.
    def get_queryset(self):
        return Notification.objects.filter(user=self.request.user).order_by('-created_at')

    # Summary: Функция `unread_count` реализует сценарий: unread count.
    @action(detail=False, methods=['get'], url_path='unread-count')
    def unread_count(self, request):
        cnt = Notification.objects.filter(user=request.user, is_read=False).count()
        return Response({'unread': cnt})

    # Summary: Функция `mark_read` реализует сценарий: mark read.
    @action(detail=False, methods=['patch'], url_path='mark-read')
    def mark_read(self, request):
        ids = request.data.get('ids')
        if ids:
            Notification.objects.filter(user=request.user, id__in=ids).update(is_read=True)
        else:
            Notification.objects.filter(user=request.user).update(is_read=True)
        return Response({'ok': True})
