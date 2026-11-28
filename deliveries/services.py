
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .models import Delivery, DeliveryPackage, DeliveryStatusHistory
from orders.models import Order
from orders.status_services import change_order_status
from notifications.services import notify_delivery_delayed


@transaction.atomic
def create_delivery(
    kitchen,
    organization,
    office,
    delivery_date,
    planned_arrival,
    orders,
    changed_by=None,
):
    if not kitchen.is_active:
        raise ValidationError('Нельзя создать доставку от неактивной кухни.')

    if not organization.is_active:
        raise ValidationError('Нельзя создать доставку для неактивной организации.')

    if not office.is_active:
        raise ValidationError('Нельзя создать доставку для неактивного офиса.')

    if office.organization_id != organization.pk:
        raise ValidationError('Офис не принадлежит этой организации.')

    if not kitchen.organizations.filter(pk=organization.pk).exists():
        raise ValidationError('Кухня не обслуживает эту организацию.')

    if Delivery.objects.filter(
        office=office,
        delivery_date=delivery_date,
        status__in=[
            Delivery.Status.PLANNED,
            Delivery.Status.PREPARING,
            Delivery.Status.READY,
            Delivery.Status.ON_THE_WAY,
            Delivery.Status.DELAYED,
        ],
    ).exists():
        raise ValidationError('Для этого офиса доставка на эту дату уже создана.')

    if not orders:
        raise ValidationError('В доставке должен быть хотя бы один заказ.')

    if planned_arrival and timezone.is_naive(planned_arrival):
        raise ValidationError('Время доставки должно содержать часовой пояс.')

    order_ids = [order.pk for order in orders]
    if len(order_ids) != len(set(order_ids)):
        raise ValidationError('В списке есть повторяющиеся заказы.')

    # Получаем актуальные данные и блокируем заказы на время транзакции.
    locked_orders = list(
        Order.objects
        .select_for_update()
        .filter(pk__in=order_ids)
        .order_by('pk')
    )

    if len(locked_orders) != len(order_ids):
        raise ValidationError(
            'Один или несколько заказов больше не существуют.'
        )

    for order in locked_orders:
        if order.organization_id != organization.pk:
            raise ValidationError('Заказ относится к другой организации.')

        if order.office_id != office.pk:
            raise ValidationError('Заказ относится к другому офису.')

        if order.order_date != delivery_date:
            raise ValidationError('Дата заказа не совпадает с датой доставки.')

        if order.status not in (
            Order.Status.ACCEPTED,
            Order.Status.PREPARING,
            Order.Status.PACKING,
            Order.Status.READY,
        ):
            raise ValidationError(
                f'Заказ №{order.pk} нельзя включить в доставку '
                f'со статусом «{order.status}».'
            )

        if DeliveryPackage.objects.filter(
            order=order,
            is_active=True,
        ).exists():
            raise ValidationError(f'Заказ №{order.pk} уже включён в активную доставку.')

    delivery = Delivery(
        kitchen=kitchen,
        organization=organization,
        office=office,
        delivery_date=delivery_date,
        planned_arrival=planned_arrival,
        package_count=len(orders),
    )
    delivery.full_clean()
    delivery.save()

    DeliveryStatusHistory.objects.create(
        delivery=delivery,
        old_status='',
        new_status=delivery.status,
        changed_by=changed_by,
        comment='Доставка создана.',
    )

    for number, order in enumerate(locked_orders, start=1):
        DeliveryPackage.objects.create(
            delivery=delivery,
            order=order,
            package_number=number,
        )

    return delivery


@transaction.atomic
def update_delivery_planned_arrival(delivery, planned_arrival):
    delivery = Delivery.objects.select_for_update().get(pk=delivery.pk)

    editable_statuses = (
        Delivery.Status.PLANNED,
        Delivery.Status.PREPARING,
        Delivery.Status.READY,
    )

    if delivery.status not in editable_statuses:
        raise ValidationError(
            'Плановое время можно изменить только до отправки доставки.'
        )

    if timezone.is_naive(planned_arrival):
        raise ValidationError(
            'Время прибытия должно содержать часовой пояс.'
        )

    delivery.planned_arrival = planned_arrival
    delivery.full_clean()
    delivery.save(update_fields=['planned_arrival'])

    return delivery


@transaction.atomic
def change_delivery_status(delivery, new_status, changed_by, comment=''):
    delivery = Delivery.objects.select_for_update().get(pk=delivery.pk)

    transitions = {
        Delivery.Status.PLANNED: [
            Delivery.Status.PREPARING,
            Delivery.Status.CANCELLED,
        ],
        Delivery.Status.PREPARING: [
            Delivery.Status.READY,
            Delivery.Status.CANCELLED,
        ],
        Delivery.Status.READY: [
            Delivery.Status.ON_THE_WAY,
            Delivery.Status.CANCELLED,
        ],
        Delivery.Status.ON_THE_WAY: [
            Delivery.Status.ARRIVED,
            Delivery.Status.DELAYED,
        ],
        Delivery.Status.DELAYED: [
            Delivery.Status.ARRIVED,
        ],
        Delivery.Status.ARRIVED: [],
        Delivery.Status.CANCELLED: [],
    }

    if new_status not in transitions.get(delivery.status, []):
        raise ValidationError('Недопустимый переход статуса доставки.')

    if new_status == Delivery.Status.ON_THE_WAY:
        order_ids = list(
            delivery.packages.values_list('order_id', flat=True)
        )

        if not order_ids:
            raise ValidationError(
                'Нельзя отправить доставку без заказов.'
            )

        locked_orders = list(
            Order.objects
            .select_for_update()
            .filter(pk__in=order_ids)
            .order_by('pk')
        )

        if len(locked_orders) != len(order_ids):
            raise ValidationError(
                'Не удалось проверить все заказы доставки.'
            )

        not_ready_orders = [
            order.pk
            for order in locked_orders
            if order.status != Order.Status.READY
        ]

        if not_ready_orders:
            numbers = ', '.join(
                str(order_id) for order_id in not_ready_orders
            )
            raise ValidationError(
                'Нельзя отправить доставку: '
                f'не все заказы готовы. Не готовы заказы: {numbers}.'
            )

    old_status = delivery.status
    delivery.status = new_status

    if new_status == Delivery.Status.ON_THE_WAY:
        delivery.actual_departure = timezone.now()

    elif new_status == Delivery.Status.DELAYED:
        delivery.delay_reason = comment or 'Причина не указана.'

    elif new_status == Delivery.Status.ARRIVED:
        delivery.actual_arrival = timezone.now()

    delivery.save()

    if new_status == Delivery.Status.CANCELLED:
        delivery.packages.filter(is_active=True).update(is_active=False)

    DeliveryStatusHistory.objects.create(
        delivery=delivery,
        old_status=old_status,
        new_status=new_status,
        changed_by=changed_by,
        comment=comment,
    )

    packages = delivery.packages.select_related('order')

    if new_status == Delivery.Status.ON_THE_WAY:
        for package in packages:
            order = package.order
            if order.status == Order.Status.READY:
                change_order_status(
                    order=order,
                    new_status=Order.Status.ON_THE_WAY,
                    changed_by=changed_by,
                    comment='Доставка отправлена.',
                    allow_delivery_transition=True,
                )

    elif new_status == Delivery.Status.ARRIVED:
        for package in packages:
            order = package.order
            if order.status == Order.Status.ON_THE_WAY:
                change_order_status(
                    order=order,
                    new_status=Order.Status.ARRIVED,
                    changed_by=changed_by,
                    comment='Доставка прибыла в офис.',
                    allow_delivery_transition=True,
                )

    elif new_status == Delivery.Status.DELAYED:
        notify_delivery_delayed(delivery)

    return delivery
