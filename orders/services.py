from collections import defaultdict
from decimal import Decimal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from employees.models import EmployeeProfile
from menus.checkout import checkout_revision, current_item_price, office_menu_items
from menus.models import (
    Menu, MenuItem, KitchenProduct, KitchenStock, KitchenStockHistory,
)
from limits.budget import office_budget
from schedules.services import get_effective_schedule

from .models import Order, OrderItem, OrderStatusHistory


class MenuChanged(ValidationError):
    pass


@transaction.atomic
def create_order(employee, menu, items, comment="", expected_revision=None):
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
        raise MenuChanged("Меню больше недоступно. Проверьте обновлённое меню.")

    menu = locked_menu

    if menu.office_id and menu.office_id != office.pk:
        raise ValidationError("Это меню недоступно вашему офису.")
    if not menu.office_id and Menu.objects.filter(office=office, date=menu.date).exists():
        raise MenuChanged("Меню вашего офиса изменилось. Проверьте выбранные блюда.")
    if menu.kitchen_id and menu.kitchen_id != office.kitchen_id:
        raise ValidationError("Это меню недоступно вашему офису.")
    if menu.organization_id is not None and menu.organization_id != organization.pk:
        raise ValidationError("Это меню недоступно вашей организации.")
    if not menu.is_published:
        raise MenuChanged("Меню снято с публикации. Заказ не оформлен.")
    if menu.date != today:
        raise ValidationError("Приём заказов на выбранную дату сейчас закрыт.")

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

    locked_items = (
        MenuItem.objects.select_for_update()
        .select_related("organization_product__product")
        .filter(menu=menu, is_available=True)
        .order_by("pk")
    )
    if expected_revision is not None:
        menu_items = office_menu_items(locked_items, organization.pk, office.pk)
        if checkout_revision(menu, menu_items) != expected_revision:
            raise MenuChanged("Меню или цены изменились. Проверьте актуальные блюда и соберите заказ заново.")
    else:
        menu_items = locked_items
    menu_items_by_id = {item.pk: item for item in menu_items if item.pk in quantities}

    if len(menu_items_by_id) != len(quantities):
        raise ValidationError("Одно или несколько блюд не найдены в меню.")

    total = sum((current_item_price(item) * quantities[item.pk] for item in menu_items_by_id.values()), Decimal('0.00'))
    budget = office_budget(office, today)
    if budget and total > budget['remaining']:
        raise ValidationError(
            f"Превышен дневной лимит офиса. Осталось {budget['remaining']:.2f} ₽, "
            f"сумма заказа {total:.2f} ₽."
        )

    prepared_items = []

    for menu_item_id, quantity in quantities.items():
        menu_item = menu_items_by_id[menu_item_id]
        organization_product = menu_item.organization_product
        product = organization_product.product

        if organization_product.organization_id != organization.pk or organization_product.office_id not in (None, office.pk):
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

            kitchen_stock = menu_item.planned_stock or KitchenStock.objects.filter(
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

        price = current_item_price(menu_item)
        prepared_items.append({
            "menu_item": menu_item,
            "quantity": quantity,
            "price": price,
            "product_name": product.name,
            "kitchen_stock": kitchen_stock,
        })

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
