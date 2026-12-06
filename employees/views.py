from accounts.temporary_passwords import read_temporary_password
from rest_framework.response import Response
from rest_framework.views import APIView

from django.shortcuts import get_object_or_404

from rest_framework import generics, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated

from accounts.models import User
from .mail import employee_invitation_result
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
                office__kitchen_id=operator.kitchen_id
            )

        return queryset.filter(user=user)


class EmployeeCreateView(
    SuperAdminPermission,
    generics.CreateAPIView,
):
    serializer_class = EmployeeCreateSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        profile = serializer.save()
        return Response({
            **serializer.data, 'invitation': employee_invitation_result(profile),
        }, status=status.HTTP_201_CREATED)


class EmployeeInvitationView(SuperAdminPermission, APIView):
    def post(self, request, pk):
        profile = get_object_or_404(EmployeeProfile.objects.select_related('user'), pk=pk)
        return Response(employee_invitation_result(profile))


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
            if profile.office.kitchen_id == operator.kitchen_id:
                return profile

        raise PermissionDenied('Нет доступа к профилю сотрудника.')

    def retrieve(self, request, *args, **kwargs):
        profile = self.get_object()
        data = self.get_serializer(profile).data
        if request.user.role == User.Role.SUPERADMIN:
            data['is_first_login'] = profile.user.is_first_login
            data['temporary_password'] = read_temporary_password(profile.user)
        response = Response(data)
        response['Cache-Control'] = 'no-store'
        return response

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
