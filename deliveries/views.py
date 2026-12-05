
from django.core.exceptions import ValidationError as DjangoValidationError
from django.shortcuts import get_object_or_404
from django.db import IntegrityError

from rest_framework import serializers, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from deliveries.models import Delivery
from employees.models import KitchenOperatorProfile
from organizations.models import Kitchen
from organizations.models import Organization, Office
from orders.models import Order

from .serializers import DeliverySerializer
from .status_serializers import ChangeDeliveryStatusSerializer
from .services import (
    create_delivery,
    change_delivery_status,
    update_delivery_planned_arrival,
    undo_delivery_status,
)


class CreateDeliverySerializer(serializers.Serializer):
    kitchen_id = serializers.IntegerField(min_value=1)
    organization_id = serializers.IntegerField(min_value=1)
    office_id = serializers.IntegerField(min_value=1)
    delivery_date = serializers.DateField()
    planned_arrival = serializers.DateTimeField(required=False)
    append = serializers.BooleanField(default=False)
    order_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        allow_empty=False,
    )

    def validate_order_ids(self, value):
        if len(value) != len(set(value)):
            raise serializers.ValidationError(
                'В списке есть повторяющиеся заказы.'
            )
        return value


class DeliveryOptionsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if request.user.role != 'operator':
            raise PermissionDenied(
                'Получать параметры доставки могут только операторы кухни.'
            )

        operator = get_object_or_404(
            KitchenOperatorProfile.objects.select_related('kitchen'),
            user=request.user,
        )
        kitchen = operator.kitchen

        if not kitchen.is_active:
            raise PermissionDenied(
                'Нельзя получать параметры доставки для неактивной кухни.'
            )

        organizations = Organization.objects.filter(
            is_active=True, offices__kitchen=kitchen, offices__is_active=True,
        ).distinct().order_by('name')

        data = {
            'kitchen': {
                'id': kitchen.id,
                'name': kitchen.name,
            },
            'organizations': [
                {
                    'id': organization.id,
                    'name': organization.name,
                    'offices': [
                        {
                            'id': office.id,
                            'name': office.name,
                            'city': office.city,
                            'address': office.address,
                            'timezone': office.timezone,
                        }
                        for office in organization.offices.filter(
                            is_active=True,
                            kitchen=kitchen,
                        ).order_by('name')
                    ],
                }
                for organization in organizations
            ],
        }

        return Response(data)


class DeliveryListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get_queryset(self, user):
        queryset = Delivery.objects.select_related(
            'kitchen', 'organization', 'office'
        ).prefetch_related('packages__order', 'status_history')

        if user.role == 'superadmin':
            return queryset

        if user.role == 'operator':
            try:
                operator = KitchenOperatorProfile.objects.get(user=user)
            except KitchenOperatorProfile.DoesNotExist:
                return queryset.none()

            return queryset.filter(kitchen=operator.kitchen)

        return queryset.none()

    def get(self, request):
        queryset = self.get_queryset(request.user)

        delivery_date = request.query_params.get('date')
        delivery_status = request.query_params.get('status')
        office_id = request.query_params.get('office')

        if delivery_date:
            queryset = queryset.filter(delivery_date=delivery_date)

        if delivery_status:
            queryset = queryset.filter(status=delivery_status)

        if office_id:
            queryset = queryset.filter(office_id=office_id)

        return Response(DeliverySerializer(queryset, many=True).data)

    def post(self, request):
        if request.user.role not in ('operator', 'superadmin'):
            raise PermissionDenied(
                'Создавать доставки могут только операторы кухни.'
            )

        serializer = CreateDeliverySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        kitchen = get_object_or_404(Kitchen, pk=data['kitchen_id'])
        organization = get_object_or_404(
            Organization, pk=data['organization_id']
        )
        office = get_object_or_404(Office, pk=data['office_id'])

        if request.user.role == 'operator':
            operator = get_object_or_404(
                KitchenOperatorProfile, user=request.user
            )
            if operator.kitchen_id != kitchen.id:
                raise PermissionDenied('У вас нет доступа к этой кухне.')

        orders = list(
            Order.objects.filter(pk__in=data['order_ids'])
        )

        if len(orders) != len(data['order_ids']):
            raise ValidationError('Один или несколько заказов не найдены.')

        try:
            delivery = create_delivery(
                kitchen=kitchen,
                organization=organization,
                office=office,
                delivery_date=data['delivery_date'],
                planned_arrival=data.get('planned_arrival'),
                append=data['append'],
                orders=orders,
                changed_by=request.user,
            )
        except DjangoValidationError as exc:
            raise ValidationError(exc.messages)
        except IntegrityError:
            if Delivery.objects.filter(
                office=office,
                delivery_date=data['delivery_date'],
                status__in=[
                    Delivery.Status.PLANNED,
                    Delivery.Status.PREPARING,
                    Delivery.Status.READY,
                    Delivery.Status.ON_THE_WAY,
                    Delivery.Status.DELAYED,
                ],
            ).exists():
                raise ValidationError(
                    'Для этого офиса доставка на эту дату уже создана.'
                )

            conflicting_order_ids = list(
                Order.objects.filter(
                    pk__in=data['order_ids'],
                    delivery_packages__is_active=True,
                ).values_list('pk', flat=True)
            )

            if conflicting_order_ids:
                numbers = ', '.join(
                    str(order_id) for order_id in conflicting_order_ids
                )
                raise ValidationError(
                    f'Заказы уже включены в другую доставку: {numbers}.'
                )

            raise ValidationError(
                'Не удалось создать доставку из-за конфликта данных. '
                'Обновите список заказов и попробуйте снова.'
            )

        delivery = self.get_queryset(request.user).get(pk=delivery.pk)

        return Response(
            DeliverySerializer(delivery).data,
            status=status.HTTP_201_CREATED,
        )


class DeliveryDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get_object(self, request, pk):
        delivery = get_object_or_404(
            Delivery.objects.select_related(
                'kitchen', 'organization', 'office'
            ).prefetch_related('packages__order', 'status_history'),
            pk=pk,
        )

        if request.user.role == 'superadmin':
            return delivery

        if request.user.role == 'operator':
            operator = get_object_or_404(
                KitchenOperatorProfile, user=request.user
            )
            if delivery.kitchen_id == operator.kitchen_id:
                return delivery

        raise PermissionDenied('Нет доступа к этой доставке.')

    def get(self, request, pk):
        delivery = self.get_object(request, pk)
        return Response(DeliverySerializer(delivery).data)


class UpdateDeliveryPlannedArrivalSerializer(serializers.Serializer):
    planned_arrival = serializers.DateTimeField()


class UpdateDeliveryPlannedArrivalView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        if request.user.role not in ('operator', 'superadmin'):
            raise PermissionDenied(
                'Изменять плановое время доставки могут только оператор кухни и суперадминистратор.'
            )

        delivery = DeliveryDetailView().get_object(request, pk)

        serializer = UpdateDeliveryPlannedArrivalSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            delivery = update_delivery_planned_arrival(
                delivery=delivery,
                planned_arrival=serializer.validated_data['planned_arrival'],
            )
        except DjangoValidationError as exc:
            raise ValidationError(exc.messages)

        delivery = Delivery.objects.prefetch_related(
            'packages__order', 'status_history'
        ).get(pk=delivery.pk)

        return Response(DeliverySerializer(delivery).data)


class ChangeDeliveryStatusView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        if request.user.role not in ('operator', 'superadmin'):
            raise PermissionDenied(
                'Изменять статус доставки может только оператор кухни.'
            )

        delivery = self.get_object_for_status(request, pk)

        serializer = ChangeDeliveryStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            if serializer.validated_data['undo']:
                delivery = undo_delivery_status(delivery, serializer.validated_data['status'], request.user)
            else:
                delivery = change_delivery_status(
                    delivery=delivery,
                    new_status=serializer.validated_data['status'],
                    changed_by=request.user,
                    comment=serializer.validated_data.get('comment', ''),
                    prepare_orders=serializer.validated_data['prepare_orders'],
                )
        except DjangoValidationError as exc:
            raise ValidationError(exc.messages)

        delivery = Delivery.objects.prefetch_related(
            'packages__order', 'status_history'
        ).get(pk=delivery.pk)

        return Response(DeliverySerializer(delivery).data)

    def get_object_for_status(self, request, pk):
        delivery = get_object_or_404(Delivery, pk=pk)

        if request.user.role == 'superadmin':
            return delivery

        operator = get_object_or_404(
            KitchenOperatorProfile, user=request.user
        )

        if delivery.kitchen_id != operator.kitchen_id:
            raise PermissionDenied('Нет доступа к этой доставке.')

        # Неактивная кухня не может продолжать работу с уже
        # завершённой или отменённой доставкой.
        if (
            not operator.kitchen.is_active
            and delivery.status in (
                Delivery.Status.ARRIVED,
                Delivery.Status.CANCELLED,
            )
        ):
            raise PermissionDenied(
                'Нельзя изменять завершённую доставку неактивной кухни.'
            )

        return delivery

