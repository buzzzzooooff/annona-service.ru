from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F

from menus.models import KitchenStock, KitchenStockHistory

from .models import Order, OrderStatusHistory
from notifications.services import notify_order_status_changed


ALLOWED_TRANSITIONS = {
    Order.Status.NEW: [Order.Status.ACCEPTED, Order.Status.CANCELLED],
    Order.Status.ACCEPTED: [Order.Status.PREPARING],
    Order.Status.PREPARING: [Order.Status.PACKING],
    Order.Status.PACKING: [Order.Status.READY],
    Order.Status.READY: [Order.Status.ON_THE_WAY],
    Order.Status.ON_THE_WAY: [Order.Status.ARRIVED],
    Order.Status.ARRIVED: [],
    Order.Status.CANCELLED: [],
}


@transaction.atomic
def change_order_status(
    order,
    new_status,
    changed_by,
    comment='',
    allow_delivery_transition=False,
):
    order = Order.objects.select_for_update().get(pk=order.pk)

    if new_status not in Order.Status.values:
        raise ValidationError('Неизвестный статус заказа.')

    if new_status not in ALLOWED_TRANSITIONS.get(order.status, []):
        raise ValidationError('Недопустимый переход статуса заказа.')

    if (
        not allow_delivery_transition
        and new_status in (Order.Status.ON_THE_WAY, Order.Status.ARRIVED)
        and order.delivery_packages.filter(is_active=True).exists()
    ):
        raise ValidationError(
            'Статус заказа в активной доставке меняется через управление доставкой.'
        )

    old_status = order.status

    if new_status == Order.Status.CANCELLED:
        order_items = order.items.select_related(
            'menu_item', 'kitchen_stock'
        )

        for item in order_items:
            if item.stock_released:
                continue

            if item.kitchen_stock_id:
                stock = item.kitchen_stock

                updated = KitchenStock.objects.filter(
                    pk=stock.pk,
                    reserved_quantity__gte=item.quantity,
                ).update(
                    reserved_quantity=F('reserved_quantity') - item.quantity,
                )

                if updated != 1:
                    raise ValidationError(
                        f'Не удалось освободить резерв блюда «{item.product_name}». '
                        'Проверьте остатки кухни.'
                    )

                stock.refresh_from_db()

                KitchenStockHistory.objects.create(
                    stock=stock,
                    action=KitchenStockHistory.Action.RELEASED,
                    quantity=item.quantity,
                    prepared_after=stock.prepared_quantity,
                    reserved_after=stock.reserved_quantity,
                    order=order,
                    changed_by=changed_by,
                    comment=f'Возврат резерва при отмене заказа #{order.pk}',
                )

                item.stock_released = True
                item.save(update_fields=['stock_released'])

            else:
                # Совместимость со старыми заказами, созданными до
                # подключения кухонных остатков.
                menu_item = item.menu_item
                if menu_item.stock_quantity is not None:
                    menu_item.stock_quantity += item.quantity
                    menu_item.save(update_fields=['stock_quantity'])

                item.stock_released = True
                item.save(update_fields=['stock_released'])

    order.status = new_status
    order.save(update_fields=['status', 'updated_at'])

    OrderStatusHistory.objects.create(
        order=order,
        old_status=old_status,
        new_status=new_status,
        changed_by=changed_by,
        comment=comment,
    )

    notify_order_status_changed(order, new_status)

    return order
