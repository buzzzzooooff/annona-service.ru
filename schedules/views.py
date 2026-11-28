
from django.shortcuts import get_object_or_404

from rest_framework import generics
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated

from employees.models import KitchenOperatorProfile
from organizations.models import Office

from .models import OfficeSchedule, ScheduleException
from .serializers import (
    OfficeScheduleSerializer,
    ScheduleExceptionSerializer,
)


class ScheduleAccessMixin:
    permission_classes = [IsAuthenticated]

    def check_office_access(self, office):
        user = self.request.user

        if user.role == 'superadmin':
            return

        if user.role != 'operator':
            raise PermissionDenied('Недостаточно прав.')

        try:
            operator = KitchenOperatorProfile.objects.select_related(
                'kitchen'
            ).get(user=user)
        except KitchenOperatorProfile.DoesNotExist:
            raise PermissionDenied('Профиль оператора не найден.')

        if not operator.kitchen.organizations.filter(
            pk=office.organization_id
        ).exists():
            raise PermissionDenied('Нет доступа к этому офису.')

    def get_queryset(self):
        queryset = super().get_queryset()

        if self.request.user.role == 'superadmin':
            return queryset

        if self.request.user.role != 'operator':
            return queryset.none()

        try:
            operator = KitchenOperatorProfile.objects.get(
                user=self.request.user
            )
        except KitchenOperatorProfile.DoesNotExist:
            return queryset.none()

        return queryset.filter(
            office__organization__in=operator.kitchen.organizations.all()
        )

    def perform_create(self, serializer):
        office = serializer.validated_data['office']
        self.check_office_access(office)
        serializer.save()

    def perform_update(self, serializer):
        office = serializer.validated_data.get(
            'office',
            serializer.instance.office,
        )
        self.check_office_access(office)
        serializer.save()


class OfficeScheduleListCreateView(
    ScheduleAccessMixin,
    generics.ListCreateAPIView,
):
    serializer_class = OfficeScheduleSerializer
    queryset = OfficeSchedule.objects.select_related(
        'office',
        'office__organization',
    ).all()

    def get_queryset(self):
        queryset = super().get_queryset()

        office_id = self.request.query_params.get('office')
        if office_id:
            queryset = queryset.filter(office_id=office_id)

        return queryset


class OfficeScheduleDetailView(
    ScheduleAccessMixin,
    generics.RetrieveUpdateAPIView,
):
    serializer_class = OfficeScheduleSerializer
    queryset = OfficeSchedule.objects.select_related(
        'office',
        'office__organization',
    ).all()


class ScheduleExceptionListCreateView(
    ScheduleAccessMixin,
    generics.ListCreateAPIView,
):
    serializer_class = ScheduleExceptionSerializer
    queryset = ScheduleException.objects.select_related(
        'office',
        'office__organization',
    ).all()

    def get_queryset(self):
        queryset = super().get_queryset()

        office_id = self.request.query_params.get('office')
        date_from = self.request.query_params.get('date_from')
        date_to = self.request.query_params.get('date_to')

        if office_id:
            queryset = queryset.filter(office_id=office_id)

        if date_from:
            queryset = queryset.filter(date__gte=date_from)

        if date_to:
            queryset = queryset.filter(date__lte=date_to)

        return queryset


class ScheduleExceptionDetailView(
    ScheduleAccessMixin,
    generics.RetrieveUpdateAPIView,
):
    serializer_class = ScheduleExceptionSerializer
    queryset = ScheduleException.objects.select_related(
        'office',
        'office__organization',
    ).all()
from datetime import date

from django.shortcuts import get_object_or_404
from rest_framework import status, viewsets
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from organizations.models import Office

from .access import get_accessible_offices
from .models import OfficeSchedule, ScheduleException
from .permissions import IsSuperadminOrReadOnly
from .serializers import (
    EffectiveScheduleSerializer,
    OfficeScheduleSerializer,
    ScheduleExceptionSerializer,
)
from .services import get_effective_schedule


class OfficeScheduleViewSet(viewsets.ModelViewSet):
    serializer_class = OfficeScheduleSerializer
    permission_classes = [
        IsAuthenticated,
        IsSuperadminOrReadOnly,
    ]

    def get_queryset(self):
        queryset = OfficeSchedule.objects.select_related(
            "office",
            "office__organization",
        )

        queryset = queryset.filter(
            office__in=get_accessible_offices(self.request.user),
        )

        office_id = self.request.query_params.get("office_id")
        weekday = self.request.query_params.get("weekday")

        if office_id:
            queryset = queryset.filter(office_id=office_id)

        if weekday is not None:
            try:
                weekday = int(weekday)
            except (TypeError, ValueError):
                raise ValidationError({
                    "weekday": "Укажите число от 0 до 6.",
                })

            if weekday not in range(7):
                raise ValidationError({
                    "weekday": "Укажите число от 0 до 6.",
                })

            queryset = queryset.filter(weekday=weekday)

        return queryset.order_by("office_id", "weekday")

    def perform_create(self, serializer):
        office = serializer.validated_data["office"]

        if not get_accessible_offices(self.request.user).filter(
            pk=office.pk,
        ).exists():
            raise PermissionDenied(
                "Нет доступа к выбранному офису."
            )

        serializer.save()

    def perform_update(self, serializer):
        office = serializer.validated_data.get(
            "office",
            serializer.instance.office,
        )

        if not get_accessible_offices(self.request.user).filter(
            pk=office.pk,
        ).exists():
            raise PermissionDenied(
                "Нет доступа к выбранному офису."
            )

        serializer.save()


class ScheduleExceptionViewSet(viewsets.ModelViewSet):
    serializer_class = ScheduleExceptionSerializer
    permission_classes = [
        IsAuthenticated,
        IsSuperadminOrReadOnly,
    ]

    def get_queryset(self):
        queryset = ScheduleException.objects.select_related(
            "office",
            "office__organization",
        )

        queryset = queryset.filter(
            office__in=get_accessible_offices(self.request.user),
        )

        office_id = self.request.query_params.get("office_id")
        date_from = self.request.query_params.get("date_from")
        date_to = self.request.query_params.get("date_to")

        if office_id:
            queryset = queryset.filter(office_id=office_id)

        if date_from:
            try:
                date.fromisoformat(date_from)
            except ValueError:
                raise ValidationError({
                    "date_from": "Некорректная дата. Формат: ГГГГ-ММ-ДД.",
                })

            queryset = queryset.filter(date__gte=date_from)

        if date_to:
            try:
                date.fromisoformat(date_to)
            except ValueError:
                raise ValidationError({
                    "date_to": "Некорректная дата. Формат: ГГГГ-ММ-ДД.",
                })

            queryset = queryset.filter(date__lte=date_to)

        return queryset.order_by("date", "office_id")

    def perform_create(self, serializer):
        office = serializer.validated_data["office"]

        if not get_accessible_offices(self.request.user).filter(
            pk=office.pk,
        ).exists():
            raise PermissionDenied(
                "Нет доступа к выбранному офису."
            )

        serializer.save()

    def perform_update(self, serializer):
        office = serializer.validated_data.get(
            "office",
            serializer.instance.office,
        )

        if not get_accessible_offices(self.request.user).filter(
            pk=office.pk,
        ).exists():
            raise PermissionDenied(
                "Нет доступа к выбранному офису."
            )

        serializer.save()


class EffectiveScheduleView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, office_id):
        office = get_object_or_404(
            get_accessible_offices(request.user),
            pk=office_id,
        )

        raw_date = request.query_params.get("date")

        if not raw_date:
            raise ValidationError({
                "date": "Укажите дату в формате ГГГГ-ММ-ДД.",
            })

        try:
            target_date = date.fromisoformat(raw_date)
        except ValueError:
            raise ValidationError({
                "date": "Некорректная дата. Формат: ГГГГ-ММ-ДД.",
            })

        data = get_effective_schedule(office, target_date)
        serializer = EffectiveScheduleSerializer(data)

        return Response(serializer.data, status=status.HTTP_200_OK)