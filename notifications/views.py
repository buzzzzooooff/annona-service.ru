
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.utils import timezone

from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Notification
from .serializers import NotificationSerializer


def visible_notifications(user):
    notifications = Notification.objects.filter(user=user)
    if user.role != 'employee':
        return notifications
    profile = getattr(user, 'employee_profile', None)
    zone = ZoneInfo(profile.office.timezone) if profile else timezone.get_default_timezone()
    day = timezone.localdate(timezone=zone)
    return notifications.filter(
        created_at__gte=datetime.combine(day, time.min, tzinfo=zone),
        created_at__lt=datetime.combine(day + timedelta(days=1), time.min, tzinfo=zone),
    )


class NotificationListView(generics.ListAPIView):
    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return visible_notifications(self.request.user).select_related('delivery')


class UnreadNotificationCountView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        count = visible_notifications(request.user).filter(read_at__isnull=True).count()

        return Response({'unread_count': count})


class MarkNotificationReadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        notification = generics.get_object_or_404(
            visible_notifications(request.user),
            pk=pk,
        )

        if notification.read_at is None:
            notification.read_at = timezone.now()
            notification.save(update_fields=['read_at'])

        return Response(
            NotificationSerializer(notification).data,
            status=status.HTTP_200_OK,
        )


class MarkAllNotificationsReadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        updated_count = visible_notifications(request.user).filter(
            read_at__isnull=True,
        ).update(read_at=timezone.now())

        return Response({
            'updated_count': updated_count,
        })
