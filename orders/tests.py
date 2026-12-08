from datetime import date, datetime, time, timedelta, timezone as datetime_timezone
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase

from catalog.models import OrganizationProduct, Product, ProductCategory
from employees.models import EmployeeProfile
from menus.checkout import checkout_revision
from menus.models import Menu, MenuItem
from orders.models import Order, OrderItem, OrderStatusHistory
from orders.services import create_order
from orders.serializers import CreateOrderSerializer
from orders.status_services import change_order_status
from limits.models import DailyLimit
from organizations.models import Office, Organization
from schedules.models import OfficeSchedule


class CreateOrderTests(TestCase):
    def setUp(self):
        self.today = date(2026, 11, 27)
        self.fixed_now = datetime(
            2026, 11, 27, 6, 0, tzinfo=datetime_timezone.utc
        )

        User = get_user_model()
        self.employee = User.objects.create_user(
            username="order-test-employee",
            password="test-password",
            role="employee",
        )

        self.organization = Organization.objects.create(
            name="Тестовая организация"
        )
        self.office = Office.objects.create(
            organization=self.organization,
            name="Тестовый офис",
            city="Москва",
            address="Тестовый адрес",
            timezone="Europe/Moscow",
        )
        EmployeeProfile.objects.create(
            user=self.employee,
            organization=self.organization,
            office=self.office,
        )

        self.category = ProductCategory.objects.create(name="Тестовая категория")
        self.product = Product.objects.create(
            name="Тестовое блюдо",
            category=self.category,
            weight_grams=300,
        )
        self.organization_product = OrganizationProduct.objects.create(
            organization=self.organization,
            product=self.product,
            price=Decimal("150.00"),
        )
        self.menu = Menu.objects.create(
            organization=self.organization,
            date=self.today,
            title="Тестовое меню",
            is_published=True,
        )
        self.menu_item = MenuItem.objects.create(
            menu=self.menu,
            organization_product=self.organization_product,
            price=Decimal("175.00"),
            stock_quantity=5,
        )

        self.daily_limit = DailyLimit.objects.create(
            office=self.office,
            amount=Decimal("1000.00"),
        )

        OfficeSchedule.objects.create(
            office=self.office,
            weekday=self.today.weekday(),
            is_working_day=True,
            order_open_time=time(8, 0),
            order_close_time=time(11, 0),
            planned_delivery_time=time(12, 0),
        )

    def create_with_fixed_time(self, items=None):
        if items is None:
            items = [{"menu_item_id": self.menu_item.pk, "quantity": 2}]

        with patch("orders.services.timezone.now", return_value=self.fixed_now):
            return create_order(
                employee=self.employee,
                menu=self.menu,
                items=items,
                comment="Тестовый комментарий",
            )

    def test_new_limit_counts_existing_orders_without_cancelling_them(self):
        order = self.create_with_fixed_time()
        employee = self.create_second_employee()
        self.daily_limit.amount = Decimal('300.00')
        self.daily_limit.save(update_fields=['amount'])
        with patch("orders.services.timezone.now", return_value=self.fixed_now):
            with self.assertRaisesMessage(ValidationError, "Превышен дневной лимит офиса"):
                create_order(employee, self.menu, [{"menu_item_id": self.menu_item.pk, "quantity": 1}])
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.NEW)
        self.assertEqual(order.total_amount, Decimal('350.00'))
        self.assertEqual(Order.objects.count(), 1)

    def test_weekly_change_closes_checkout_without_changing_existing_orders(self):
        order = self.create_with_fixed_time()
        employee = self.create_second_employee()
        OfficeSchedule.objects.filter(office=self.office).update(order_close_time=time(9))
        with patch("orders.services.timezone.now", return_value=self.fixed_now):
            with self.assertRaisesMessage(ValidationError, "Сейчас приём заказов закрыт"):
                create_order(employee, self.menu, [{"menu_item_id": self.menu_item.pk, "quantity": 1}])
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.NEW)
        self.assertEqual(Order.objects.count(), 1)

    def test_windows_open_exactly_at_office_local_time(self):
        schedule = OfficeSchedule.objects.get(office=self.office)
        schedule.order_open_time = time(10)
        schedule.save(update_fields=['order_open_time'])
        items = [{"menu_item_id": self.menu_item.pk, "quantity": 1}]

        for zone, utc_hour in (("Europe/Moscow", 7), ("Asia/Yekaterinburg", 5)):
            with self.subTest(zone=zone):
                self.office.timezone = zone
                self.office.save(update_fields=["timezone"])
                opens = datetime.combine(self.today, time(utc_hour), tzinfo=datetime_timezone.utc)
                for outside in (opens - timedelta(seconds=1), opens + timedelta(hours=1)):
                    with patch("orders.services.timezone.now", return_value=outside):
                        with self.assertRaisesMessage(ValidationError, "Сейчас приём заказов закрыт."):
                            create_order(employee=self.employee, menu=self.menu, items=items)
                with patch("orders.services.timezone.now", return_value=opens):
                    order = create_order(employee=self.employee, menu=self.menu, items=items)
                    self.assertEqual(order.order_date, self.today)
                    order.delete()

    def test_creates_order_and_saves_price_snapshot(self):
        order = self.create_with_fixed_time()

        self.assertEqual(order.order_date, self.today)
        self.assertEqual(order.total_amount, Decimal("350.00"))
        self.assertEqual(order.status, Order.Status.NEW)

        order_item = OrderItem.objects.get(order=order)
        self.assertEqual(order_item.product_name, "Тестовое блюдо")
        self.assertEqual(order_item.price, Decimal("175.00"))
        self.assertEqual(order_item.quantity, 2)

        self.menu_item.refresh_from_db()
        self.assertEqual(self.menu_item.stock_quantity, 3)

        self.assertTrue(
            OrderStatusHistory.objects.filter(
                order=order,
                new_status=Order.Status.NEW,
                changed_by=self.employee,
            ).exists()
        )

    def test_checkout_can_select_one_dish_from_a_larger_menu(self):
        product = Product.objects.create(name="Второе блюдо", category=self.category, weight_grams=150)
        listing = OrganizationProduct.objects.create(
            organization=self.organization, product=product, price=200,
        )
        other = MenuItem.objects.create(menu=self.menu, organization_product=listing, price=200)
        self.menu_item.refresh_from_db()
        other.refresh_from_db()
        revision = checkout_revision(self.menu, [self.menu_item, other])
        with patch("orders.services.timezone.now", return_value=self.fixed_now):
            order = create_order(
                employee=self.employee,
                menu=self.menu,
                items=[{"menu_item_id": self.menu_item.pk, "quantity": 1}],
                expected_revision=revision,
            )
        self.assertEqual(list(order.items.values_list("menu_item_id", flat=True)), [self.menu_item.pk])
        self.assertEqual(order.total_amount, Decimal("175.00"))

    def test_rejects_second_order_for_same_day(self):
        self.create_with_fixed_time()

        with self.assertRaises(ValidationError):
            self.create_with_fixed_time()

        self.assertEqual(Order.objects.filter(employee=self.employee).count(), 1)

    def test_rejects_order_when_order_window_is_closed(self):
        late_now = datetime(
            2026, 11, 27, 9, 0, tzinfo=datetime_timezone.utc
        )
        with patch("orders.services.timezone.now", return_value=late_now):
            with self.assertRaises(ValidationError):
                create_order(
                    employee=self.employee,
                    menu=self.menu,
                    items=[{"menu_item_id": self.menu_item.pk, "quantity": 1}],
                )

        self.assertEqual(Order.objects.count(), 0)

    def test_rejects_inactive_product(self):
        self.product.is_active = False
        self.product.save(update_fields=["is_active"])

        with self.assertRaises(ValidationError):
            self.create_with_fixed_time()

        self.assertEqual(Order.objects.count(), 0)

    def test_rejects_quantity_above_available_stock(self):
        with self.assertRaises(ValidationError):
            self.create_with_fixed_time(
                [{"menu_item_id": self.menu_item.pk, "quantity": 6}]
            )

        self.assertEqual(Order.objects.count(), 0)
        self.menu_item.refresh_from_db()
        self.assertEqual(self.menu_item.stock_quantity, 5)

    def test_rejects_order_for_inactive_office(self):
        self.office.is_active = False
        self.office.save(update_fields=["is_active"])

        with self.assertRaises(ValidationError):
            self.create_with_fixed_time()

        self.assertEqual(Order.objects.count(), 0)

    def test_rejects_order_for_inactive_organization(self):
        self.organization.is_active = False
        self.organization.save(update_fields=["is_active"])

        with self.assertRaises(ValidationError):
            self.create_with_fixed_time()

        self.assertEqual(Order.objects.count(), 0)


    def create_second_employee(self):
        User = get_user_model()
        employee = User.objects.create_user(
            username="order-test-employee-2",
            password="test-password",
            role="employee",
        )
        EmployeeProfile.objects.create(
            user=employee,
            organization=self.organization,
            office=self.office,
        )
        return employee

    def test_daily_limit_is_shared_by_all_employees_of_office(self):
        self.daily_limit.amount = Decimal("500.00")
        self.daily_limit.save(update_fields=["amount"])

        self.create_with_fixed_time(
            [{"menu_item_id": self.menu_item.pk, "quantity": 2}]
        )

        second_employee = self.create_second_employee()

        with patch("orders.services.timezone.now", return_value=self.fixed_now):
            with self.assertRaises(ValidationError):
                create_order(
                    employee=second_employee,
                    menu=self.menu,
                    items=[
                        {"menu_item_id": self.menu_item.pk, "quantity": 1}
                    ],
                )

        self.assertEqual(
            Order.objects.filter(organization=self.organization).count(),
            1,
        )

    def test_each_office_has_its_own_daily_budget(self):
        self.daily_limit.amount = Decimal("350.00")
        self.daily_limit.save(update_fields=["amount"])
        self.create_with_fixed_time()

        other_office = Office.objects.create(
            organization=self.organization, name="Второй офис",
            city="Москва", address="Тестовый адрес",
        )
        DailyLimit.objects.create(office=other_office, amount=Decimal("175.00"))
        OfficeSchedule.objects.create(
            office=other_office, weekday=self.today.weekday(), is_working_day=True,
            order_open_time=time(8), order_close_time=time(11),
        )
        second_employee = self.create_second_employee()
        EmployeeProfile.objects.filter(user=second_employee).update(office=other_office)

        with patch("orders.services.timezone.now", return_value=self.fixed_now):
            order = create_order(
                employee=second_employee, menu=self.menu,
                items=[{"menu_item_id": self.menu_item.pk, "quantity": 1}],
            )

        self.assertEqual(order.office, other_office)
        self.assertEqual(order.total_amount, Decimal("175.00"))

    def test_cancelled_order_releases_office_daily_budget(self):
        self.daily_limit.amount = Decimal("350.00")
        self.daily_limit.save(update_fields=["amount"])

        first_order = self.create_with_fixed_time(
            [{"menu_item_id": self.menu_item.pk, "quantity": 2}]
        )

        change_order_status(
            order=first_order,
            new_status=Order.Status.CANCELLED,
            changed_by=self.employee,
            comment="Тест отмены",
        )

        second_employee = self.create_second_employee()

        with patch("orders.services.timezone.now", return_value=self.fixed_now):
            second_order = create_order(
                employee=second_employee,
                menu=self.menu,
                items=[
                    {"menu_item_id": self.menu_item.pk, "quantity": 1}
                ],
            )

        self.assertEqual(second_order.total_amount, Decimal("175.00"))
        self.assertEqual(
            Order.objects.filter(
                organization=self.organization,
                status=Order.Status.CANCELLED,
            ).count(),
            1,
        )



class CreateOrderSerializerValidationTests(TestCase):
    def test_rejects_boolean_menu_item_id(self):
        serializer = CreateOrderSerializer(data={
            'menu_id': 1,
            'checkout_revision': 'a' * 64,
            'items': [{'menu_item_id': True, 'quantity': 1}],
        })
        self.assertFalse(serializer.is_valid())

    def test_rejects_boolean_quantity(self):
        serializer = CreateOrderSerializer(data={
            'menu_id': 1,
            'checkout_revision': 'a' * 64,
            'items': [{'menu_item_id': 1, 'quantity': True}],
        })
        self.assertFalse(serializer.is_valid())

    def test_rejects_fractional_quantity(self):
        serializer = CreateOrderSerializer(data={
            'menu_id': 1,
            'checkout_revision': 'a' * 64,
            'items': [{'menu_item_id': 1, 'quantity': 1.5}],
        })
        self.assertFalse(serializer.is_valid())

    def test_accepts_integer_values_and_integer_strings(self):
        serializer = CreateOrderSerializer(data={
            'menu_id': 1,
            'checkout_revision': 'a' * 64,
            'items': [
                {'menu_item_id': 1, 'quantity': 2},
                {'menu_item_id': '2', 'quantity': '3'},
            ],
        })
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(
            serializer.validated_data['items'],
            [
                {'menu_item_id': 1, 'quantity': 2},
                {'menu_item_id': 2, 'quantity': 3},
            ],
        )
