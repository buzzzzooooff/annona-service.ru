from collections import defaultdict
from decimal import Decimal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Sum, F
from django.utils import timezone

from employees.models import EmployeeProfile
from menus.models import (
    Menu, MenuItem, KitchenProduct, KitchenStock, KitchenStockHistory,
)
from limits.models import DailyLimit
from schedules.services import get_effective_schedule

from .models import Order, OrderItem, OrderStatusHistory


@transaction.atomic
def create_order(employee, menu, items, comment=""):
    try:
        profile = (
            EmployeeProfile.objects.select_related("organization", "office", "office__kitchen")
            .get(user=employee)
        )
    except EmployeeProfile.DoesNotExist:
        raise ValidationError("Профиль сотрудника не найден.")

    organization = profile.organization
    office = profile.office

    organization = (
        organization.__class__.objects
        .select_for_update()
        .get(pk=organization.pk)
    )

    if not organization.is_active:
        raise ValidationError("Ваша организация временно отключена.")

    if not office.is_active:
        raise ValidationError("Ваш офис временно отключён.")

    if office.organization_id != organization.pk:
        raise ValidationError("Офис не принадлежит организации сотрудника.")

    kitchen = office.kitchen if office.kitchen_id else None

    if kitchen:
        if not kitchen.is_active:
            raise ValidationError("Кухня вашего офиса временно отключена.")
        if not kitchen.organizations.filter(pk=organization.pk).exists():
            raise ValidationError("Кухня не обслуживает вашу организацию.")

    try:
        office_tz = ZoneInfo(office.timezone)
    except (ZoneInfoNotFoundError, ValueError, TypeError):
        raise ValidationError(
            "У офиса указан некорректный часовой пояс. Обратитесь к администратору."
        )

    local_now = timezone.localtime(timezone.now(), office_tz)
    today = local_now.date()
    current_time = local_now.time().replace(tzinfo=None)

    locked_menu = Menu.objects.select_for_update().filter(pk=menu.pk).first()
    if locked_menu is None:
        raise ValidationError("Выбранное меню не найдено.")

    menu = locked_menu

    if menu.organization_id != organization.pk:
        raise ValidationError("Это меню недоступно вашей организации.")
    if not menu.is_published:
        raise ValidationError("Меню ещё не опубликовано.")
    if menu.date != today:
        raise ValidationError("Можно заказать только меню на текущую дату.")

    schedule = get_effective_schedule(office=office, target_date=today)

    if not schedule["is_working_day"]:
        raise ValidationError("Сегодня офис не принимает заказы.")

    open_time = schedule["order_open_time"]
    close_time = schedule["order_close_time"]

    if open_time is None or close_time is None:
        raise ValidationError("Расписание приёма заказов не настроено.")
    if open_time >= close_time:
        raise ValidationError("В расписании офиса указано некорректное время приёма заказов.")
    if current_time < open_time or current_time >= close_time:
        raise ValidationError("Сейчас приём заказов закрыт.")
    if not items:
        raise ValidationError("Корзина пуста.")

    quantities = defaultdict(int)

    for item in items:
        try:
            raw_id = item["menu_item_id"]
            raw_quantity = item["quantity"]

            if isinstance(raw_id, bool) or isinstance(raw_quantity, bool):
                raise ValueError

            menu_item_id = int(raw_id)
            quantity = int(raw_quantity)

            if menu_item_id != raw_id or quantity != raw_quantity:
                raise ValueError
        except (KeyError, TypeError, ValueError):
            raise ValidationError("Некорректная позиция заказа.")

        if menu_item_id < 1 or quantity < 1:
            raise ValidationError("ID блюда и количество должны быть положительными.")

        quantities[menu_item_id] += quantity

    if Order.objects.filter(employee=employee, order_date=today).exists():
        raise ValidationError("Вы уже оформили заказ на сегодня.")

    active_limit = DailyLimit.objects.filter(
        organization=organization,
        is_active=True,
    ).first()

    menu_items = (
        MenuItem.objects.select_for_update()
        .select_related("menu", "organization_product", "organization_product__product")
        .filter(menu=menu, pk__in=quantities.keys())
    )
    menu_items_by_id = {item.pk: item for item in menu_items}

    if len(menu_items_by_id) != len(quantities):
        raise ValidationError("Одно или несколько блюд не найдены в меню.")

    total = Decimal("0.00")
    prepared_items = []

    for menu_item_id, quantity in quantities.items():
        menu_item = menu_items_by_id[menu_item_id]
        organization_product = menu_item.organization_product
        product = organization_product.product

        if organization_product.organization_id != organization.pk:
            raise ValidationError("Блюдо не принадлежит вашей организации.")
        if not menu_item.is_available:
            raise ValidationError(f"Блюдо «{product.name}» недоступно.")
        if not organization_product.is_available or not product.is_active:
            raise ValidationError(f"Блюдо «{product.name}» отключено.")

        kitchen_stock = None

        if kitchen:
            kitchen_product = KitchenProduct.objects.filter(
                kitchen=kitchen,
                organization_product=organization_product,
                is_active=True,
            ).first()

            if kitchen_product is None:
                raise ValidationError(
                    f"Блюдо «{product.name}» не назначено кухне вашего офиса."
                )

            kitchen_stock = KitchenStock.objects.filter(
                kitchen_product=kitchen_product,
                date=today,
            ).first()

            if kitchen_stock is None:
                raise ValidationError(
                    f"Блюдо «{product.name}» ещё не подготовлено на сегодня."
                )

            if kitchen_stock.available_quantity < quantity:
                raise ValidationError(
                    f"Недостаточно порций блюда «{product.name}». "
                    f"Доступно: {kitchen_stock.available_quantity}."
                )
        elif (
            menu_item.stock_quantity is not None
            and menu_item.stock_quantity < quantity
        ):
            raise ValidationError(f"Недостаточно порций: {product.name}.")

        total += menu_item.price * quantity
        prepared_items.append({
            "menu_item": menu_item,
            "quantity": quantity,
            "price": menu_item.price,
            "product_name": product.name,
            "kitchen_stock": kitchen_stock,
        })

    if active_limit is not None:
        spent = (
            Order.objects.filter(organization=organization, order_date=today)
            .exclude(status=Order.Status.CANCELLED)
            .aggregate(total=Sum("total_amount"))["total"]
            or Decimal("0.00")
        )

        if spent + total > active_limit.amount:
            remaining = max(active_limit.amount - spent, Decimal("0.00"))
            raise ValidationError(
                "Превышен дневной бюджет организации. "
                f"Остаток бюджета: {remaining:.2f} руб.; "
                f"сумма заказа: {total:.2f} руб."
            )

    order = Order.objects.create(
        employee=employee,
        organization=organization,
        office=office,
        menu=menu,
        order_date=today,
        total_amount=total,
        comment=comment,
    )

    for item in prepared_items:
        kitchen_stock = item["kitchen_stock"]

        if kitchen_stock is not None:
            # Условное UPDATE — защита от резервирования одной порции
            # двумя параллельными запросами.
            updated = KitchenStock.objects.filter(
                pk=kitchen_stock.pk,
                prepared_quantity__gte=F("reserved_quantity") + item["quantity"],
            ).update(
                reserved_quantity=F("reserved_quantity") + item["quantity"],
            )

            if updated != 1:
                raise ValidationError(
                    f"Блюдо «{item['product_name']}» только что закончилось "
                    "или порций недостаточно."
                )

            kitchen_stock.refresh_from_db()

        order_item = OrderItem.objects.create(
            order=order,
            menu_item=item["menu_item"],
            product_name=item["product_name"],
            price=item["price"],
            quantity=item["quantity"],
            kitchen_stock=kitchen_stock,
        )

        if kitchen_stock is not None:
            KitchenStockHistory.objects.create(
                stock=kitchen_stock,
                action=KitchenStockHistory.Action.RESERVED,
                quantity=item["quantity"],
                prepared_after=kitchen_stock.prepared_quantity,
                reserved_after=kitchen_stock.reserved_quantity,
                order=order,
                changed_by=employee,
                comment=f"Резервирование для заказа #{order.pk}",
            )
        else:
            menu_item = item["menu_item"]
            if menu_item.stock_quantity is not None:
                menu_item.stock_quantity -= item["quantity"]
                menu_item.save(update_fields=["stock_quantity"])

    OrderStatusHistory.objects.create(
        order=order,
        old_status="",
        new_status=Order.Status.NEW,
        changed_by=employee,
        comment="Заказ создан.",
    )

    return order
