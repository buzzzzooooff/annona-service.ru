
from datetime import date, datetime, time
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from catalog.models import ProductCategory, Product, OrganizationProduct
from employees.models import EmployeeProfile
from menus.models import Menu, MenuItem
from orders.models import Order, OrderItem
from organizations.models import Organization, Office, Kitchen
from notifications.models import Notification

from .models import Delivery
from .services import create_delivery, change_delivery_status


User = get_user_model()


class DeliveryServiceTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.organization = Organization.objects.create(
            name='Тестовая организация',
            legal_name='ООО Тест',
            inn='1234567890',
        )

        cls.office = Office.objects.create(
            organization=cls.organization,
            name='Главный офис',
            city='Москва',
            address='Тестовый адрес',
            timezone='Europe/Moscow',
        )

        cls.kitchen = Kitchen.objects.create(
            name='Тестовая кухня',
            city='Москва',
            address='Тестовый адрес кухни',
        )
        cls.kitchen.organizations.add(cls.organization)

        cls.user = User.objects.create_user(
            username='delivery_test_admin',
            password='TestPassword123!',
            role='employee',
        )

        EmployeeProfile.objects.create(
            user=cls.user,
            organization=cls.organization,
            office=cls.office,
            employee_number='TESTADMIN',
        )

        cls.category = ProductCategory.objects.create(
            name='Тестовая категория',
        )

        cls.product = Product.objects.create(
            name='Тестовое блюдо',
            description='Тест',
            category=cls.category,
            weight_grams=300,
            ingredients='Тестовые ингредиенты',
            allergens='',
            is_active=True,
        )

        cls.organization_product = OrganizationProduct.objects.create(
            organization=cls.organization,
            product=cls.product,
            price=Decimal('350.00'),
            is_available=True,
        )

        cls.test_date = date(2026, 11, 19)

        cls.menu = Menu.objects.create(
            organization=cls.organization,
            date=cls.test_date,
            title='Тестовое меню',
            is_published=True,
        )

        cls.menu_item = MenuItem.objects.create(
            menu=cls.menu,
            organization_product=cls.organization_product,
            price=Decimal('350.00'),
            stock_quantity=100,
            is_available=True,
        )

    def create_order(self, number, status=Order.Status.READY):
        employee = User.objects.create_user(
            username=f'delivery_test_employee_{number}',
            password='TestPassword123!',
            role='employee',
        )

        EmployeeProfile.objects.create(
            user=employee,
            organization=self.organization,
            office=self.office,
            employee_number=f'TEST{number:03d}',
        )

        order = Order.objects.create(
            employee=employee,
            organization=self.organization,
            office=self.office,
            menu=self.menu,
            order_date=self.test_date,
            status=status,
            total_amount=Decimal('350.00'),
        )

        OrderItem.objects.create(
            order=order,
            menu_item=self.menu_item,
            product_name=self.product.name,
            price=Decimal('350.00'),
            quantity=1,
        )

        return order

    def create_delivery(self, orders):
        planned_arrival = timezone.make_aware(
            datetime.combine(self.test_date, time(12, 0)),
            ZoneInfo('Europe/Moscow'),
        )

        return create_delivery(
            kitchen=self.kitchen,
            organization=self.organization,
            office=self.office,
            delivery_date=self.test_date,
            planned_arrival=planned_arrival,
            orders=orders,
            changed_by=self.user,
        )

    def move_delivery_to_delayed(self, delivery):
        transitions = [
            Delivery.Status.PREPARING,
            Delivery.Status.READY,
            Delivery.Status.ON_THE_WAY,
            Delivery.Status.DELAYED,
        ]

        for status in transitions:
            change_delivery_status(
                delivery=delivery,
                new_status=status,
                changed_by=self.user,
                comment='Тестовая задержка' if status == Delivery.Status.DELAYED else '',
            )

    def test_create_delivery_with_packages(self):
        order1 = self.create_order(1)
        order2 = self.create_order(2)

        delivery = self.create_delivery([order1, order2])

        self.assertEqual(delivery.packages.count(), 2)
        self.assertEqual(delivery.package_count, 2)

        numbers = list(
            delivery.packages.order_by('package_number')
            .values_list('package_number', flat=True)
        )

        self.assertEqual(numbers, [1, 2])
        self.assertEqual(delivery.status_history.count(), 1)

    def test_delivery_cannot_be_empty(self):
        with self.assertRaises(ValidationError):
            self.create_delivery([])

    def test_order_cannot_be_added_twice(self):
        order = self.create_order(1)

        self.create_delivery([order])

        with self.assertRaises(ValidationError):
            self.create_delivery([order])

    def test_second_delivery_for_same_office_and_date_is_forbidden(self):
        order1 = self.create_order(1)
        order2 = self.create_order(2)

        self.create_delivery([order1])

        with self.assertRaises((ValidationError, IntegrityError)):
            with transaction.atomic():
                self.create_delivery([order2])

    def test_delivery_status_history_is_created(self):
        order = self.create_order(1)
        delivery = self.create_delivery([order])

        change_delivery_status(
            delivery=delivery,
            new_status=Delivery.Status.PREPARING,
            changed_by=self.user,
            comment='Начали подготовку',
        )

        delivery.refresh_from_db()

        self.assertEqual(
            delivery.status,
            Delivery.Status.PREPARING,
        )
        self.assertEqual(delivery.status_history.count(), 2)

    def test_delivery_cannot_depart_until_all_orders_are_ready(self):
        ready_order = self.create_order(1)
        preparing_order = self.create_order(
            2,
            status=Order.Status.PREPARING,
        )
        delivery = self.create_delivery([
            ready_order,
            preparing_order,
        ])

        change_delivery_status(
            delivery=delivery,
            new_status=Delivery.Status.PREPARING,
            changed_by=self.user,
        )
        change_delivery_status(
            delivery=delivery,
            new_status=Delivery.Status.READY,
            changed_by=self.user,
        )

        with self.assertRaisesMessage(
            ValidationError,
            'не все заказы готовы',
        ):
            change_delivery_status(
                delivery=delivery,
                new_status=Delivery.Status.ON_THE_WAY,
                changed_by=self.user,
            )

        delivery.refresh_from_db()
        ready_order.refresh_from_db()
        preparing_order.refresh_from_db()

        self.assertEqual(delivery.status, Delivery.Status.READY)
        self.assertIsNone(delivery.actual_departure)
        self.assertEqual(ready_order.status, Order.Status.READY)
        self.assertEqual(
            preparing_order.status,
            Order.Status.PREPARING,
        )
        self.assertEqual(delivery.status_history.count(), 3)

    def test_delivery_can_depart_when_all_orders_are_ready(self):
        order1 = self.create_order(1)
        order2 = self.create_order(2)
        delivery = self.create_delivery([order1, order2])

        change_delivery_status(
            delivery=delivery,
            new_status=Delivery.Status.PREPARING,
            changed_by=self.user,
        )
        change_delivery_status(
            delivery=delivery,
            new_status=Delivery.Status.READY,
            changed_by=self.user,
        )
        change_delivery_status(
            delivery=delivery,
            new_status=Delivery.Status.ON_THE_WAY,
            changed_by=self.user,
        )

        delivery.refresh_from_db()
        order1.refresh_from_db()
        order2.refresh_from_db()

        self.assertEqual(
            delivery.status,
            Delivery.Status.ON_THE_WAY,
        )
        self.assertIsNotNone(delivery.actual_departure)
        self.assertEqual(order1.status, Order.Status.ON_THE_WAY)
        self.assertEqual(order2.status, Order.Status.ON_THE_WAY)

    def test_invalid_status_transition_is_forbidden(self):
        order = self.create_order(1)
        delivery = self.create_delivery([order])

        with self.assertRaises(ValidationError):
            change_delivery_status(
                delivery=delivery,
                new_status=Delivery.Status.ARRIVED,
                changed_by=self.user,
            )

    def test_delay_notification_is_sent_only_to_delivery_employees(self):
        order1 = self.create_order(1)
        order2 = self.create_order(2)
        outsider_order = self.create_order(3)

        delivery = self.create_delivery([order1, order2])

        self.move_delivery_to_delayed(delivery)

        notifications = Notification.objects.filter(
            delivery=delivery,
            notification_type=Notification.Type.DELIVERY_DELAYED,
        )

        self.assertEqual(notifications.count(), 2)

        notified_user_ids = set(
            notifications.values_list('user_id', flat=True)
        )

        self.assertEqual(
            notified_user_ids,
            {order1.employee_id, order2.employee_id},
        )

        self.assertNotIn(
            outsider_order.employee_id,
            notified_user_ids,
        )

    def test_repeated_delay_does_not_create_duplicate_notifications(self):
        order1 = self.create_order(1)
        order2 = self.create_order(2)

        delivery = self.create_delivery([order1, order2])

        self.move_delivery_to_delayed(delivery)

        first_notification_count = Notification.objects.filter(
            delivery=delivery,
            notification_type=Notification.Type.DELIVERY_DELAYED,
        ).count()

        self.assertEqual(first_notification_count, 2)

        # Повторный вызов отправки уведомлений безопасен:
        # get_or_create не создаёт дубликаты для тех же получателей.
        from notifications.services import notify_delivery_delayed

        notify_delivery_delayed(delivery)

        final_notification_count = Notification.objects.filter(
            delivery=delivery,
            notification_type=Notification.Type.DELIVERY_DELAYED,
        ).count()

        self.assertEqual(final_notification_count, 2)
