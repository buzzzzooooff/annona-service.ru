
from .models import Notification


def notify_delivery_delayed(delivery):
    employees = (
        delivery.packages.filter(is_active=True)
        .select_related('order')
        .values_list('order__employee_id', flat=True)
        .distinct()
    )

    for employee_id in employees:
        Notification.objects.get_or_create(
            user_id=employee_id,
            delivery=delivery,
            notification_type='delivery_delayed',
            defaults={
                'title': 'Задержка доставки',
                'message': (
                    f'Доставка {delivery.reference} задерживается. '
                    f'Причина: {delivery.delay_reason or "не указана"}.'
                ),
            },
        )


def notify_order_status_changed(order, new_status):
    notifications = {
        'accepted': (
            Notification.Type.ORDER_ACCEPTED,
            'Заказ принят',
            f'Ваш заказ №{order.pk} принят кухней.',
        ),
        'preparing': (
            Notification.Type.ORDER_PREPARING,
            'Заказ готовится',
            f'Кухня начала готовить ваш заказ №{order.pk}.',
        ),
        'packing': (
            Notification.Type.ORDER_PACKING,
            'Заказ комплектуется',
            f'Ваш заказ №{order.pk} комплектуется.',
        ),
        'ready': (
            Notification.Type.ORDER_READY,
            'Заказ готов',
            f'Ваш заказ №{order.pk} готов к отправке.',
        ),
        'on_the_way': (
            Notification.Type.ORDER_ON_THE_WAY,
            'Заказ в пути',
            f'Ваш заказ №{order.pk} отправлен в офис.',
        ),
        'arrived': (
            Notification.Type.ORDER_ARRIVED,
            'Заказ прибыл',
            f'Ваш заказ №{order.pk} прибыл в офис.',
        ),
        'cancelled': (
            Notification.Type.ORDER_CANCELLED,
            'Заказ отменён',
            f'Ваш заказ №{order.pk} отменён.',
        ),
    }

    notification_data = notifications.get(new_status)
    if not notification_data:
        return

    notification_type, title, message = notification_data

    Notification.objects.get_or_create(
        user_id=order.employee_id,
        order=order,
        notification_type=notification_type,
        defaults={
            'title': title,
            'message': message,
        },
    )
