
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from accounts.models import User

from .models import DailyLimit
from .serializers import DailyLimitSerializer


class IsSuperAdmin(IsAuthenticated):
    message = 'Доступ разрешён только главному администратору.'

    def has_permission(self, request, view):
        return (
            super().has_permission(request, view)
            and request.user.role == User.Role.SUPERADMIN
        )


class DailyLimitViewSet(viewsets.ModelViewSet):
    serializer_class = DailyLimitSerializer
    permission_classes = [IsSuperAdmin]

    def get_queryset(self):
        queryset = DailyLimit.objects.select_related(
            'office'
        ).order_by('office__name')

        office_id = self.request.query_params.get(
            'office_id'
        )

        if office_id:
            queryset = queryset.filter(
                office_id=office_id
            )

        return queryset

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=['is_active', 'updated_at'])
