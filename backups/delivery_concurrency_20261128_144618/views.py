
from django.core.exceptions import ValidationError as DjangoValidationError
from django.shortcuts import get_object_or_404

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
from .services import create_delivery, change_delivery_status


class CreateDeliverySerializer(serializers.Serializer):
    kitchen_id = serializers.IntegerField(min_value=1)
    organization_id = serializers.IntegerField(min_value=1)
    office_id = serializers.IntegerField(min_value=1)
    delivery_date = serializers.DateField()
    planned_arrival = serializers.DateTimeField()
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
                planned_arrival=data['planned_arrival'],
                orders=orders,
                changed_by=request.user,
            )
        except DjangoValidationError as exc:
            raise ValidationError(exc.messages)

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
            delivery = change_delivery_status(
                delivery=delivery,
                new_status=serializer.validated_data['status'],
                changed_by=request.user,
                comment=serializer.validated_data.get('comment', ''),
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

        return delivery

