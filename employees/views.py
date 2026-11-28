
from django.shortcuts import get_object_or_404

from rest_framework import generics
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated

from accounts.models import User
from .models import EmployeeProfile, KitchenOperatorProfile
from .serializers import (
    EmployeeProfileSerializer,
    EmployeeCreateSerializer,
    KitchenOperatorProfileSerializer,
    KitchenOperatorCreateSerializer,
)


class SuperAdminPermission:
    permission_classes = [IsAuthenticated]

    def check_permissions(self, request):
        super().check_permissions(request)

        if request.user.role != 'superadmin':
            raise PermissionDenied('Доступ только для супер администратора.')


class EmployeeListView(generics.ListAPIView):
    serializer_class = EmployeeProfileSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        queryset = EmployeeProfile.objects.select_related(
            'user', 'organization', 'office'
        )

        if user.role == 'superadmin':
            return queryset

        if user.role == 'operator':
            operator = get_object_or_404(
                KitchenOperatorProfile,
                user=user,
            )
            return queryset.filter(
                organization__in=operator.kitchen.organizations.all()
            )

        return queryset.filter(user=user)


class EmployeeCreateView(
    SuperAdminPermission,
    generics.CreateAPIView,
):
    serializer_class = EmployeeCreateSerializer


class EmployeeDetailView(generics.RetrieveUpdateAPIView):
    serializer_class = EmployeeProfileSerializer
    permission_classes = [IsAuthenticated]
    queryset = EmployeeProfile.objects.select_related(
        'user', 'organization', 'office'
    )

    def get_object(self):
        profile = super().get_object()
        user = self.request.user

        if user.role == 'superadmin':
            return profile

        if user.role == 'employee' and profile.user_id == user.pk:
            return profile

        if user.role == 'operator':
            operator = get_object_or_404(
                KitchenOperatorProfile,
                user=user,
            )
            if operator.kitchen.organizations.filter(
                pk=profile.organization_id
            ).exists():
                return profile

        raise PermissionDenied('Нет доступа к профилю сотрудника.')

    def update(self, request, *args, **kwargs):
        if request.user.role == 'operator':
            raise PermissionDenied(
                'Операторы могут просматривать профили, '
                'но не могут их изменять.'
            )

        return super().update(request, *args, **kwargs)


class KitchenOperatorListView(
    SuperAdminPermission,
    generics.ListAPIView,
):
    serializer_class = KitchenOperatorProfileSerializer
    queryset = KitchenOperatorProfile.objects.select_related(
        'user', 'kitchen'
    )


class KitchenOperatorCreateView(
    SuperAdminPermission,
    generics.CreateAPIView,
):
    serializer_class = KitchenOperatorCreateSerializer


class KitchenOperatorDetailView(
    SuperAdminPermission,
    generics.RetrieveUpdateAPIView,
):
    serializer_class = KitchenOperatorProfileSerializer
    queryset = KitchenOperatorProfile.objects.select_related(
        'user', 'kitchen'
    )
