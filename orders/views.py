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
from notifications.models import Notification
from schedules.services import get_effective_schedule
from schedules.serializers import EffectiveScheduleSerializer
from orders.models import Order, OrderItem, OrderMessage
from .serializers import OrderSerializer, CreateOrderSerializer, OrderCommentSerializer
from .status_services import KITCHEN_STATUSES, change_order_status, release_order_item
from .services import MenuChanged, create_order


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
        "items__menu_item__organization_product__product",
        "status_history__changed_by",
        "delivery_packages",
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
                Q(menu__kitchen=profile.kitchen)
                | Q(menu__kitchen__isnull=True, office__kitchen=profile.kitchen)
                | Q(delivery_packages__is_active=True, delivery_packages__delivery__kitchen=profile.kitchen),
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

        if not profile.office.kitchen_id:
            raise ValidationError("Вашему офису ещё не назначена кухня.")

        menu = get_object_or_404(
            Menu.objects.select_related("organization").filter(Q(office_id=profile.office_id) | Q(office__isnull=True)),
            pk=serializer.validated_data["menu_id"],
            kitchen_id=profile.office.kitchen_id,
        )

        try:
            order = create_order(
                employee=request.user,
                menu=menu,
                items=serializer.validated_data["items"],
                comment=serializer.validated_data.get("comment", ""),
                expected_revision=serializer.validated_data["checkout_revision"],
            )
        except MenuChanged as exc:
            return Response({'detail': exc.messages[0]}, status=status.HTTP_409_CONFLICT)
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

    @transaction.atomic
    def patch(self, request, pk):
        if request.user.role not in ("employee", "superadmin"):
            raise PermissionDenied("Недостаточно прав для изменения заказа.")
        orders = Order.objects.select_for_update()
        if request.user.role == "employee":
            orders = orders.filter(employee=request.user)
        order = get_object_or_404(orders, pk=pk)
        if request.user.role == "employee" and order.status != Order.Status.NEW:
            raise ValidationError("Заказ уже обработан. Комментарий можно изменить, пока заказ новый.")

        serializer = OrderCommentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order.comment = serializer.validated_data["comment"]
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
            raise ValidationError(exc.messages[0] if isinstance(exc, DjangoValidationError) else str(exc))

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

        if serializer.validated_data['status'] in (Order.Status.ON_THE_WAY, Order.Status.ARRIVED):
            raise ValidationError('Отправление и прибытие отмечаются во вкладке «Доставки».')

        try:
            order = change_order_status(
                order=order,
                new_status=serializer.validated_data["status"],
                changed_by=request.user,
                comment=serializer.validated_data.get("comment", ""),
                allow_workflow_edit=True,
            )
        except (DjangoValidationError, ValueError) as exc:
            raise ValidationError(str(exc))

        return Response(OrderSerializer(order).data)

class BulkStatusView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request):
        if request.user.role not in ('operator', 'superadmin'):
            raise PermissionDenied('Нет доступа к комплектации.')
        serializer = ChangeOrderStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        target = serializer.validated_data['status']
        if target not in KITCHEN_STATUSES:
            raise ValidationError({'status': 'Выберите статус подготовки заказа.'})
        ids = serializers.ListField(
            child=serializers.IntegerField(min_value=1), allow_empty=False,
        ).run_validation(request.data.get('orders'))
        queryset = get_order_queryset(request.user)
        orders = list(Order.objects.select_for_update().filter(
            pk__in=queryset.filter(pk__in=ids, status__in=KITCHEN_STATUSES).values('pk'),
        ).order_by('pk'))
        if len(orders) != len(set(ids)):
            raise PermissionDenied('Один из заказов недоступен.')
        for order in orders:
            try:
                change_order_status(order, target, request.user, allow_workflow_edit=True)
            except DjangoValidationError as exc:
                raise ValidationError(f'Заказ №{order.pk}: {exc.messages[0]}')
        return Response({'updated': len(orders)})


class OrderIssueView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request, pk):
        if request.user.role not in ('operator', 'superadmin'):
            raise PermissionDenied('Нет доступа к заказу.')
        get_object_or_404(get_order_queryset(request.user), pk=pk)
        deliveries = list(Delivery.objects.select_for_update().filter(
            pk__in=Delivery.objects.filter(packages__order_id=pk, packages__is_active=True).values('pk'),
        ).order_by('pk'))
        order = Order.objects.select_for_update().get(pk=pk)
        message = serializers.CharField(max_length=500).run_validation(request.data.get('message'))
        cancel = serializers.BooleanField().run_validation(request.data.get('cancel', False))
        item_id = serializers.IntegerField(min_value=1, allow_null=True).run_validation(
            request.data.get('item')
        )
        if cancel or item_id:
            if order.status in (Order.Status.ON_THE_WAY, Order.Status.ARRIVED, Order.Status.CANCELLED):
                raise ValidationError('Этот заказ уже отправлен, доставлен или отменён.')
        if item_id and not cancel:
            items = order.items.filter(is_unavailable=False)
            item = get_object_or_404(items.select_related('menu_item', 'kitchen_stock'), pk=item_id)
            if items.count() <= 1:
                raise ValidationError('Это последнее блюдо. Отмените заказ целиком.')
            try:
                release_order_item(item, order, request.user)
            except DjangoValidationError as exc:
                raise ValidationError(exc.messages)
            item.is_unavailable = True
            item.save(update_fields=['is_unavailable'])
            order.total_amount -= item.price * item.quantity
            order.save(update_fields=['total_amount', 'updated_at'])
        if cancel:
            order.delivery_packages.filter(
                is_active=True, delivery__status__in=(
                    Delivery.Status.PLANNED, Delivery.Status.PREPARING, Delivery.Status.READY,
                ),
            ).update(is_active=False)
            for delivery in deliveries:
                delivery.package_count = delivery.packages.filter(is_active=True).count()
                delivery.save(update_fields=['package_count'])
            try:
                change_order_status(
                    order, Order.Status.CANCELLED, request.user,
                    comment=message[:255], allow_pre_dispatch_cancel=True,
                )
            except DjangoValidationError as exc:
                raise ValidationError(exc.messages)
        OrderMessage.objects.create(order=order, author=request.user, text=message)
        Notification.objects.create(
            user=order.employee, order=order, notification_type=Notification.Type.ORDER_ISSUE,
            title=f'Сообщение по заказу №{order.pk}', message=message,
        )
        return Response({'detail': 'Сотруднику отправлено уведомление.'})


class OrderWorkDetailsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        if request.user.role not in ('operator', 'superadmin'):
            raise PermissionDenied('Нет доступа к контактам.')
        order = get_object_or_404(get_order_queryset(request.user), pk=pk)
        profile = EmployeeProfile.objects.filter(user=order.employee).first()
        schedule = get_effective_schedule(order.office, order.order_date)
        return Response({
            'client_card': profile.employee_number if profile else '',
            'phone': profile.phone if profile else '',
            'schedule': EffectiveScheduleSerializer(schedule).data,
        })
