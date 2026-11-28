from decimal import Decimal

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404

from rest_framework import serializers, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from employees.models import EmployeeProfile, KitchenOperatorProfile
from deliveries.models import Delivery
from menus.models import Menu, MenuItem
from orders.models import Order, OrderItem
from .serializers import OrderSerializer, CreateOrderSerializer
from .status_services import change_order_status
from .services import create_order


class ChangeOrderStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Order.Status.choices)
    comment = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=255,
    )


def get_order_queryset(user):
    queryset = Order.objects.select_related(
        "employee",
        "organization",
        "office",
        "menu",
    ).prefetch_related(
        "items",
        "status_history",
    )

    if user.role == "superadmin":
        return queryset

    if user.role == "employee":
        return queryset.filter(employee=user)

    if user.role == "operator":
        try:
            profile = KitchenOperatorProfile.objects.select_related(
                "kitchen",
            ).get(user=user)
        except KitchenOperatorProfile.DoesNotExist:
            return queryset.none()

        if profile.kitchen.is_active:
            return queryset.filter(
                organization__in=profile.kitchen.organizations.all(),
            ).distinct()

        # После отключения кухни оператор работает только с заказами,
        # которые уже входят в незавершённые доставки этой кухни.
        return queryset.filter(
            delivery_packages__is_active=True,
            delivery_packages__delivery__kitchen=profile.kitchen,
            delivery_packages__delivery__status__in=[
                Delivery.Status.PLANNED,
                Delivery.Status.PREPARING,
                Delivery.Status.READY,
                Delivery.Status.ON_THE_WAY,
                Delivery.Status.DELAYED,
            ],
        ).distinct()

    return queryset.none()


class OrderListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        queryset = get_order_queryset(request.user)

        order_date = request.query_params.get("date")
        order_status = request.query_params.get("status")
        office_id = request.query_params.get("office_id")

        if order_date:
            queryset = queryset.filter(order_date=order_date)

        if order_status:
            if order_status not in Order.Status.values:
                raise ValidationError({
                    "status": "Неизвестный статус заказа.",
                })
            queryset = queryset.filter(status=order_status)

        if office_id:
            queryset = queryset.filter(office_id=office_id)

        serializer = OrderSerializer(queryset, many=True)
        return Response(serializer.data)

    def post(self, request):
        if request.user.role != "employee":
            raise PermissionDenied(
                "Создавать заказы могут только сотрудники."
            )

        serializer = CreateOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            profile = EmployeeProfile.objects.select_related(
                "organization", "office"
            ).get(user=request.user)
        except EmployeeProfile.DoesNotExist:
            raise ValidationError(
                "Для пользователя не создан профиль сотрудника."
            )

        menu = get_object_or_404(
            Menu.objects.select_related("organization"),
            pk=serializer.validated_data["menu_id"],
            organization=profile.organization,
            is_published=True,
        )

        try:
            order = create_order(
                employee=request.user,
                menu=menu,
                items=serializer.validated_data["items"],
                comment=serializer.validated_data.get("comment", ""),
            )
        except DjangoValidationError as exc:
            if hasattr(exc, "message_dict"):
                raise ValidationError(exc.message_dict)
            raise ValidationError(exc.messages)
        except IntegrityError:
            raise ValidationError(
                "Заказ на эту дату уже существует. Обновите страницу."
            )

        return Response(
            OrderSerializer(order).data,
            status=status.HTTP_201_CREATED,
        )


class OrderDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get_object(self, request, pk):
        return get_object_or_404(
            get_order_queryset(request.user),
            pk=pk,
        )

    def get(self, request, pk):
        order = self.get_object(request, pk)
        return Response(OrderSerializer(order).data)

    def patch(self, request, pk):
        order = self.get_object(request, pk)

        if request.user.role == "employee":
            if order.employee_id != request.user.pk:
                raise PermissionDenied("Это не ваш заказ.")

            if order.status != Order.Status.NEW:
                raise ValidationError(
                    "Изменять можно только новые заказы."
                )

            if "comment" not in request.data:
                raise ValidationError({
                    "comment": "Для изменения передайте комментарий.",
                })

            serializer = serializers.Serializer(
                data={"comment": request.data["comment"]},
            )
            serializer.fields["comment"] = serializers.CharField(
                allow_blank=True,
                max_length=2000,
            )
            serializer.is_valid(raise_exception=True)

            order.comment = serializer.validated_data["comment"]
            order.save(update_fields=["comment", "updated_at"])

            return Response(OrderSerializer(order).data)

        if request.user.role != "superadmin":
            raise PermissionDenied(
                "Недостаточно прав для изменения заказа."
            )

        if "comment" in request.data:
            order.comment = request.data["comment"]
            order.save(update_fields=["comment", "updated_at"])

        return Response(OrderSerializer(order).data)

    def delete(self, request, pk):
        order = self.get_object(request, pk)

        if request.user.role != "employee" or order.employee_id != request.user.pk:
            raise PermissionDenied(
                "Отменить заказ самостоятельно может только его владелец."
            )

        try:
            change_order_status(
                order=order,
                new_status=Order.Status.CANCELLED,
                changed_by=request.user,
                comment="Заказ отменён сотрудником.",
            )
        except (DjangoValidationError, ValueError) as exc:
            raise ValidationError(str(exc))

        return Response(status=status.HTTP_204_NO_CONTENT)


class ChangeOrderStatusView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        if request.user.role not in ("operator", "superadmin"):
            raise PermissionDenied(
                "Изменять статус заказа может оператор или супер администратор."
            )

        order = get_object_or_404(
            get_order_queryset(request.user),
            pk=pk,
        )

        serializer = ChangeOrderStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            order = change_order_status(
                order=order,
                new_status=serializer.validated_data["status"],
                changed_by=request.user,
                comment=serializer.validated_data.get("comment", ""),
            )
        except (DjangoValidationError, ValueError) as exc:
            raise ValidationError(str(exc))

        return Response(OrderSerializer(order).data)