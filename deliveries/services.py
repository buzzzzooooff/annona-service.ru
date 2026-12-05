from datetime import datetime
from zoneinfo import ZoneInfo
from django.db.models import Max
from schedules.services import get_effective_schedule
from notifications.models import Notification

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .models import Delivery, DeliveryPackage, DeliveryStatusHistory
from orders.models import Order
from orders.status_services import KITCHEN_STATUSES, change_order_status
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
    append=False,
):
    if not kitchen.is_active:
        raise ValidationError('Нельзя создать доставку от неактивной кухни.')

    if not organization.is_active:
        raise ValidationError('Нельзя создать доставку для неактивной организации.')

    if not office.is_active:
        raise ValidationError('Нельзя создать доставку для неактивного офиса.')

    if office.organization_id != organization.pk:
        raise ValidationError('Офис не принадлежит этой организации.')

    if office.kitchen_id != kitchen.pk:
        raise ValidationError('Этот офис не закреплён за выбранной кухней.')

    existing = Delivery.objects.select_for_update().filter(
        office=office, delivery_date=delivery_date,
        status__in=[Delivery.Status.PLANNED, Delivery.Status.PREPARING, Delivery.Status.READY,
                    Delivery.Status.ON_THE_WAY, Delivery.Status.DELAYED],
    ).first()
    if existing and not append:
        raise ValidationError('Для этого офиса доставка на эту дату уже создана.')
    if append and (not existing or existing.status not in (
        Delivery.Status.PLANNED, Delivery.Status.PREPARING, Delivery.Status.READY,
    )):
        raise ValidationError('Добавлять заказы можно только в доставку до отправления.')
    original_planned_arrival = None
    if not existing:
        scheduled = get_effective_schedule(office, delivery_date)['planned_delivery_time']
        if scheduled is not None:
            original_planned_arrival = datetime.combine(
                delivery_date, scheduled, tzinfo=ZoneInfo(office.timezone),
            )
        if planned_arrival is None:
            planned_arrival = original_planned_arrival
        if planned_arrival is None:
            raise ValidationError('Укажите плановое время прибытия.')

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

        if order.menu.kitchen_id and order.menu.kitchen_id != kitchen.pk:
            raise ValidationError('Заказ относится к меню другой кухни.')

        if order.office_id != office.pk:
            raise ValidationError('Заказ относится к другому офису.')

        if order.order_date != delivery_date:
            raise ValidationError('Дата заказа не совпадает с датой доставки.')

        if order.status not in (
            Order.Status.NEW,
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

    if existing:
        last_package = existing.packages.aggregate(last=Max('package_number'))['last'] or 0
        for number, order in enumerate(locked_orders, start=last_package + 1):
            DeliveryPackage.objects.create(delivery=existing, order=order, package_number=number)
        existing.package_count = existing.packages.filter(is_active=True).count()
        existing.save(update_fields=['package_count'])
        return existing

    delivery = Delivery(
        kitchen=kitchen,
        organization=organization,
        office=office,
        delivery_date=delivery_date,
        planned_arrival=planned_arrival,
        original_planned_arrival=original_planned_arrival or planned_arrival,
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

    if delivery.planned_arrival == planned_arrival:
        return delivery
    if delivery.original_planned_arrival is None:
        delivery.original_planned_arrival = delivery.planned_arrival
    delivery.planned_arrival = planned_arrival
    delivery.full_clean()
    delivery.save(update_fields=['planned_arrival', 'original_planned_arrival'])
    local_arrival = timezone.localtime(planned_arrival, ZoneInfo(delivery.office.timezone))
    Notification.objects.bulk_create([
        Notification(user_id=employee_id, delivery=delivery,
                     notification_type=Notification.Type.DELIVERY_TIME_CHANGED,
                     title=f'Новое время доставки {delivery.reference}',
                     message=f'Новое время прибытия: {local_arrival:%d.%m.%Y в %H:%M} по времени офиса.')
        for employee_id in delivery.packages.filter(is_active=True)
        .values_list('order__employee_id', flat=True).distinct()
    ])

    return delivery


@transaction.atomic
def change_delivery_status(delivery, new_status, changed_by, comment='', prepare_orders=False):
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

    employee_ids = list(delivery.packages.filter(is_active=True)
                        .values_list('order__employee_id', flat=True).distinct())

    if new_status == Delivery.Status.ON_THE_WAY:
        order_ids = list(
            delivery.packages.filter(is_active=True).values_list('order_id', flat=True)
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

        if prepare_orders:
            for order in locked_orders:
                if order.status not in KITCHEN_STATUSES:
                    raise ValidationError(f'Заказ №{order.pk} уже вышел из подготовки.')
                if order.status != Order.Status.READY:
                    change_order_status(order, Order.Status.READY, changed_by,
                                        comment='Подготовка перед отправкой доставки.', allow_workflow_edit=True)
                    order.status = Order.Status.READY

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

    packages = delivery.packages.filter(is_active=True).select_related('order')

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

    if new_status != Delivery.Status.DELAYED:
        Notification.objects.bulk_create([
            Notification(user_id=employee_id, delivery=delivery,
                         notification_type=Notification.Type.DELIVERY_STATUS_CHANGED,
                         title='Статус доставки изменился',
                         message=f'{delivery.office.name} · {delivery.reference}: {delivery.get_status_display()}.')
            for employee_id in employee_ids
        ])

    return delivery


@transaction.atomic
def undo_delivery_status(delivery, expected_status, changed_by):
    delivery = Delivery.objects.select_for_update().get(pk=delivery.pk)
    latest = delivery.status_history.order_by('-created_at', '-pk').first()
    comment = 'Исправление статуса доставки.'
    if (
        not latest or not latest.old_status or latest.comment == comment
        or latest.new_status != delivery.status or latest.old_status != expected_status
    ):
        raise ValidationError('Статус доставки изменился. Обновите список.')

    current, previous = delivery.status, latest.old_status
    active_states = [
        Delivery.Status.PLANNED, Delivery.Status.PREPARING, Delivery.Status.READY,
        Delivery.Status.ON_THE_WAY, Delivery.Status.DELAYED,
    ]
    if previous in active_states and Delivery.objects.filter(
        office=delivery.office, delivery_date=delivery.delivery_date, status__in=active_states,
    ).exclude(pk=delivery.pk).exists():
        raise ValidationError('На этот офис и дату уже есть другая активная доставка.')

    if current == Delivery.Status.CANCELLED:
        packages = delivery.packages.select_related('order')
        if (
            packages.count() != delivery.package_count
            or packages.exclude(order__status__in=KITCHEN_STATUSES).exists()
            or DeliveryPackage.objects.filter(
                is_active=True, order_id__in=packages.values('order_id'),
            ).exclude(delivery=delivery).exists()
        ):
            raise ValidationError('Состав доставки изменился. Создайте доставку заново.')
        packages.update(is_active=True)

    order_statuses = {
        Delivery.Status.ARRIVED: (Order.Status.ARRIVED, Order.Status.ON_THE_WAY),
        Delivery.Status.ON_THE_WAY: (Order.Status.ON_THE_WAY, Order.Status.READY),
    }
    if current in order_statuses:
        old_order_status, restored_order_status = order_statuses[current]
        for package in delivery.packages.filter(is_active=True).select_related('order'):
            if package.order.status == old_order_status:
                change_order_status(package.order, restored_order_status, changed_by,
                                    comment=comment, allow_delivery_transition=True)

    delivery.status = previous
    if current == Delivery.Status.ARRIVED:
        delivery.actual_arrival = None
    if current == Delivery.Status.ON_THE_WAY:
        delivery.actual_departure = None
    if current == Delivery.Status.DELAYED:
        delivery.delay_reason = ''
    delivery.save()
    DeliveryStatusHistory.objects.create(
        delivery=delivery, old_status=current, new_status=previous, changed_by=changed_by, comment=comment,
    )
    Notification.objects.bulk_create([
        Notification(user_id=user_id, delivery=delivery,
                     notification_type=Notification.Type.DELIVERY_STATUS_CHANGED,
                     title='Статус доставки исправлен',
                     message=f'{delivery.reference}: {delivery.get_status_display()}.')
        for user_id in delivery.packages.filter(is_active=True).values_list('order__employee_id', flat=True).distinct()
    ])
    return delivery
