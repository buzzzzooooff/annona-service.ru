
from datetime import date, datetime, time
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from rest_framework.test import APIClient
from django.utils import timezone

from catalog.models import ProductCategory, Product, OrganizationProduct
from employees.models import EmployeeProfile, KitchenOperatorProfile
from menus.models import Menu, MenuItem
from orders.models import Order, OrderItem
from orders.status_services import change_order_status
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

        cls.kitchen = Kitchen.objects.create(
            name='Тестовая кухня',
            city='Москва',
            address='Тестовый адрес кухни',
        )
        cls.kitchen.organizations.add(cls.organization)

        cls.office = Office.objects.create(
            organization=cls.organization,
            kitchen=cls.kitchen,
            name='Главный офис',
            city='Москва',
            address='Тестовый адрес',
            timezone='Europe/Moscow',
        )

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

    def test_append_new_order_and_notify_every_employee_when_arrival_changes(self):
        from datetime import timedelta
        from django.utils import timezone
        from deliveries.services import create_delivery, update_delivery_planned_arrival
        from notifications.models import Notification

        first = self.create_order(1, status=Order.Status.NEW)
        second = self.create_order(2, status=Order.Status.NEW)
        arrival = timezone.now() + timedelta(days=1)
        fields = dict(kitchen=self.kitchen, organization=self.organization, office=self.office,
                      delivery_date=self.test_date, changed_by=self.user)
        delivery = create_delivery(**fields, orders=[first], planned_arrival=arrival)
        appended = create_delivery(**fields, orders=[second], planned_arrival=None, append=True)
        self.assertEqual(delivery.pk, appended.pk)
        self.assertEqual(appended.package_count, 2)
        self.assertEqual(set(appended.packages.values_list('package_number', flat=True)), {1, 2})
        for shift in (1, 2):
            update_delivery_planned_arrival(delivery, arrival + timedelta(hours=shift))
        notifications = Notification.objects.filter(
            delivery=delivery, notification_type=Notification.Type.DELIVERY_TIME_CHANGED,
        )
        self.assertEqual(notifications.count(), 4)
        self.assertSetEqual(set(notifications.values_list('user_id', flat=True)), {first.employee_id, second.employee_id})

    def test_undo_dispatch_returns_orders_to_ready(self):
        from deliveries.services import undo_delivery_status

        order = self.create_order(1)
        delivery = create_delivery(
            kitchen=self.kitchen, organization=self.organization, office=self.office,
            delivery_date=self.test_date, changed_by=self.user,
            orders=[order], planned_arrival=timezone.now(),
        )
        for status in (Delivery.Status.PREPARING, Delivery.Status.READY, Delivery.Status.ON_THE_WAY):
            delivery = change_delivery_status(delivery, status, self.user)
        self.assertIsNotNone(delivery.actual_departure)
        delivery = undo_delivery_status(delivery, Delivery.Status.READY, self.user)
        order.refresh_from_db()
        self.assertEqual(delivery.status, Delivery.Status.READY)
        self.assertIsNone(delivery.actual_departure)
        self.assertEqual(order.status, Order.Status.READY)
        self.assertTrue(delivery.packages.get().is_active)
        with self.assertRaisesMessage(ValidationError, 'Статус доставки изменился'):
            undo_delivery_status(delivery, Delivery.Status.ON_THE_WAY, self.user)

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

    def test_rejects_delivery_for_inactive_kitchen(self):
        order = self.create_order(9101)

        self.kitchen.is_active = False
        self.kitchen.save(update_fields=['is_active'])

        with self.assertRaises(ValidationError):
            self.create_delivery([order])

        self.assertEqual(Delivery.objects.count(), 0)

    def test_rejects_delivery_for_inactive_organization(self):
        order = self.create_order(9102)

        self.organization.is_active = False
        self.organization.save(update_fields=['is_active'])

        with self.assertRaises(ValidationError):
            self.create_delivery([order])

        self.assertEqual(Delivery.objects.count(), 0)

    def test_rejects_delivery_for_inactive_office(self):
        order = self.create_order(9103)

        self.office.is_active = False
        self.office.save(update_fields=['is_active'])

        with self.assertRaises(ValidationError):
            self.create_delivery([order])

        self.assertEqual(Delivery.objects.count(), 0)

    def test_rejects_delivery_for_office_assigned_to_another_kitchen(self):
        order = self.create_order(9103)
        other_kitchen = Kitchen.objects.create(name='Другая кухня')
        other_kitchen.organizations.add(self.organization)
        self.office.kitchen = other_kitchen
        self.office.save(update_fields=['kitchen'])

        with self.assertRaisesMessage(ValidationError, 'Этот офис не закреплён'):
            self.create_delivery([order])

        self.assertFalse(Delivery.objects.exists())

    def test_order_status_cannot_bypass_active_delivery(self):
        order = self.create_order(9104)
        self.create_delivery([order])

        with self.assertRaises(ValidationError):
            change_order_status(
                order=order,
                new_status=Order.Status.ON_THE_WAY,
                changed_by=self.user,
                comment='Попытка изменить статус напрямую',
            )

        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.READY)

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

    def test_create_delivery_checks_fresh_order_status(self):
        order = self.create_order(1)

        # Имитируем изменение статуса после загрузки объекта в память.
        Order.objects.filter(pk=order.pk).update(
            status=Order.Status.CANCELLED
        )

        # Передаём сервису устаревший объект со статусом READY.
        self.assertEqual(order.status, Order.Status.READY)

        with self.assertRaisesMessage(
            ValidationError,
            'нельзя включить в доставку',
        ):
            self.create_delivery([order])

        self.assertFalse(
            Delivery.objects.filter(
                office=self.office,
                delivery_date=self.test_date,
            ).exists()
        )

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

    def test_confirmed_departure_prepares_only_its_packages_and_notifies_employee(self):
        order = self.create_order(991, status=Order.Status.NEW)
        unrelated = self.create_order(992, status=Order.Status.NEW)
        delivery = self.create_delivery([order])
        change_delivery_status(delivery, Delivery.Status.PREPARING, self.user)
        change_delivery_status(delivery, Delivery.Status.READY, self.user)
        change_delivery_status(delivery, Delivery.Status.ON_THE_WAY, self.user, prepare_orders=True)
        order.refresh_from_db()
        unrelated.refresh_from_db()
        self.assertEqual(order.status, Order.Status.ON_THE_WAY)
        self.assertEqual(unrelated.status, Order.Status.NEW)
        latest = Notification.objects.filter(
            delivery=delivery, user=order.employee, notification_type=Notification.Type.DELIVERY_STATUS_CHANGED,
        ).first()
        self.assertIn(delivery.reference, latest.message)
        self.assertFalse(Notification.objects.filter(delivery=delivery, user=unrelated.employee).exists())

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


    def test_cancelled_delivery_releases_order_for_new_delivery(self):
        order = self.create_order(9001)
        first_delivery = self.create_delivery([order])

        change_delivery_status(
            delivery=first_delivery,
            new_status=Delivery.Status.CANCELLED,
            changed_by=self.user,
            comment='Тестовая отмена',
        )

        package = first_delivery.packages.get(order=order)
        self.assertFalse(package.is_active)

        second_delivery = self.create_delivery([order])

        self.assertNotEqual(first_delivery.pk, second_delivery.pk)
        self.assertEqual(first_delivery.packages.count(), 1)
        self.assertEqual(second_delivery.packages.count(), 1)
        self.assertTrue(
            second_delivery.packages.get(order=order).is_active
        )


    def test_operator_can_exclude_unavailable_order_and_dispatch_ready_order(self):
        ready_order = self.create_order(9911)
        unavailable_order = self.create_order(9912, status=Order.Status.PREPARING)
        delivery = self.create_delivery([ready_order, unavailable_order])
        operator = User.objects.create_user(username='issue-operator', role='operator')
        KitchenOperatorProfile.objects.create(user=operator, kitchen=self.kitchen)
        client = APIClient()
        client.force_authenticate(operator)
        response = client.post(
            f'/api/orders/{unavailable_order.pk}/issue/',
            {'message': 'Сегодня заказ доставить не получится.', 'cancel': True},
            format='json',
        )

        self.assertEqual(response.status_code, 200, response.data)
        unavailable_order.refresh_from_db()
        delivery.refresh_from_db()
        self.assertEqual(unavailable_order.status, Order.Status.CANCELLED)
        self.assertEqual(delivery.package_count, 1)
        self.assertFalse(delivery.packages.get(order=unavailable_order).is_active)
        self.assertTrue(Notification.objects.filter(
            order=unavailable_order, user=unavailable_order.employee,
            notification_type=Notification.Type.ORDER_ISSUE,
        ).exists())

        for target in (Delivery.Status.PREPARING, Delivery.Status.READY, Delivery.Status.ON_THE_WAY):
            delivery = change_delivery_status(delivery, target, operator)
        ready_order.refresh_from_db()
        self.assertEqual(ready_order.status, Order.Status.ON_THE_WAY)

    def test_operator_can_exclude_one_dish_from_order(self):
        order = self.create_order(9916, status=Order.Status.PREPARING)
        removed = order.items.get()
        OrderItem.objects.create(
            order=order, menu_item=self.menu_item, product_name='Второе блюдо',
            price=Decimal('250.00'), quantity=1,
        )
        order.total_amount = Decimal('600.00')
        order.save(update_fields=['total_amount'])
        operator = User.objects.create_user(username='dish-issue-operator', role='operator')
        KitchenOperatorProfile.objects.create(user=operator, kitchen=self.kitchen)
        client = APIClient()
        client.force_authenticate(operator)
        response = client.post(
            f'/api/orders/{order.pk}/issue/',
            {'message': 'Одно блюдо недоступно.', 'item': removed.pk},
            format='json',
        )

        self.assertEqual(response.status_code, 200, response.data)
        order.refresh_from_db()
        removed.refresh_from_db()
        self.assertTrue(removed.is_unavailable)
        self.assertTrue(removed.stock_released)
        self.assertEqual(order.total_amount, Decimal('250.00'))
        self.assertEqual(order.status, Order.Status.PREPARING)
        self.assertTrue(Notification.objects.filter(order=order, user=order.employee).exists())

    def test_bulk_status_only_updates_selected_orders(self):
        first = self.create_order(9913, status=Order.Status.PACKING)
        second = self.create_order(9914, status=Order.Status.PACKING)
        excluded = self.create_order(9915, status=Order.Status.PACKING)
        operator = User.objects.create_user(username='packing-operator', role='operator')
        KitchenOperatorProfile.objects.create(user=operator, kitchen=self.kitchen)
        client = APIClient()
        client.force_authenticate(operator)
        response = client.post(
            '/api/orders/bulk-status/',
            {'orders': [first.pk, second.pk], 'status': Order.Status.READY},
            format='json',
        )

        self.assertEqual(response.status_code, 200, response.data)
        for order in (first, second, excluded):
            order.refresh_from_db()
        self.assertEqual(first.status, Order.Status.READY)
        self.assertEqual(second.status, Order.Status.READY)
        self.assertEqual(excluded.status, Order.Status.PACKING)


class DeliveryOptionsAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()

        self.organization = Organization.objects.create(
            name='Организация оператора',
        )
        self.kitchen = Kitchen.objects.create(
            name='Кухня оператора',
            city='Москва',
            address='Адрес кухни',
        )
        self.office = Office.objects.create(
            organization=self.organization,
            kitchen=self.kitchen,
            name='Активный офис',
            city='Москва',
            address='Тестовый адрес',
        )
        self.inactive_office = Office.objects.create(
            organization=self.organization,
            kitchen=self.kitchen,
            name='Неактивный офис',
            city='Москва',
            address='Другой адрес',
            is_active=False,
        )

        self.inactive_organization = Organization.objects.create(
            name='Неактивная организация',
            is_active=False,
        )
        Office.objects.create(
            organization=self.inactive_organization,
            kitchen=self.kitchen,
            name='Офис неактивной организации',
            city='Москва',
            address='Адрес',
        )

        self.other_organization = Organization.objects.create(
            name='Чужая организация',
        )
        Office.objects.create(
            organization=self.other_organization,
            name='Чужой офис',
            city='Казань',
            address='Чужой адрес',
        )

        self.kitchen.organizations.add(
            self.organization,
            self.inactive_organization,
        )

        self.other_kitchen = Kitchen.objects.create(
            name='Другая кухня',
            city='Казань',
            address='Другой адрес',
        )
        self.other_kitchen.organizations.add(self.other_organization)
        self.other_kitchen.organizations.add(self.organization)
        Office.objects.create(
            organization=self.organization,
            kitchen=self.other_kitchen,
            name='Активный офис другой кухни',
            city='Москва',
            address='Другой адрес',
        )

        self.operator = User.objects.create_user(
            username='delivery_options_operator',
            password='Strong-Password-2026!',
            role='operator',
            is_first_login=False,
        )
        KitchenOperatorProfile.objects.create(
            user=self.operator,
            kitchen=self.kitchen,
        )

        self.employee = User.objects.create_user(
            username='delivery_options_employee',
            password='Strong-Password-2026!',
            role='employee',
            is_first_login=False,
        )

    def test_operator_receives_only_active_kitchen_options(self):
        self.client.force_login(self.operator)

        response = self.client.get('/api/deliveries/options/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.data['kitchen'],
            {
                'id': self.kitchen.id,
                'name': self.kitchen.name,
            },
        )

        organizations = response.data['organizations']
        self.assertEqual(len(organizations), 1)
        self.assertEqual(
            organizations[0]['id'],
            self.organization.id,
        )
        self.assertEqual(
            [office['id'] for office in organizations[0]['offices']],
            [self.office.id],
        )

    def test_operator_cannot_receive_options_for_inactive_kitchen(self):
        self.kitchen.is_active = False
        self.kitchen.save(update_fields=['is_active'])

        self.client.force_login(self.operator)
        response = self.client.get('/api/deliveries/options/')

        self.assertEqual(response.status_code, 403)

    def test_employee_cannot_receive_delivery_options(self):
        self.client.force_login(self.employee)

        response = self.client.get('/api/deliveries/options/')

        self.assertEqual(response.status_code, 403)

    def test_unauthenticated_user_cannot_receive_delivery_options(self):
        response = self.client.get('/api/deliveries/options/')

        self.assertIn(response.status_code, (401, 403))

    def test_inactive_kitchen_operator_can_finish_existing_delivery_only(self):
        from datetime import date, datetime, time
        from zoneinfo import ZoneInfo
        from menus.models import Menu
        from orders.models import Order
        from deliveries.services import create_delivery

        delivery_date = date(2026, 11, 28)
        menu = Menu.objects.create(
            organization=self.organization,
            date=delivery_date,
            title='Меню для проверки отключённой кухни',
            is_published=True,
        )

        included_order = Order.objects.create(
            employee=self.employee,
            organization=self.organization,
            office=self.office,
            menu=menu,
            order_date=delivery_date,
            status=Order.Status.ACCEPTED,
            total_amount='100.00',
        )

        outside_employee = User.objects.create_user(
            username='inactive_kitchen_outside_employee',
            password='Strong-Password-2026!',
            role='employee',
            is_first_login=False,
        )

        outside_order = Order.objects.create(
            employee=outside_employee,
            organization=self.organization,
            office=self.office,
            menu=menu,
            order_date=delivery_date,
            status=Order.Status.ACCEPTED,
            total_amount='100.00',
        )

        planned_arrival = timezone.make_aware(
            datetime.combine(delivery_date, time(12, 0)),
            ZoneInfo('Europe/Moscow'),
        )
        delivery = create_delivery(
            kitchen=self.kitchen,
            organization=self.organization,
            office=self.office,
            delivery_date=delivery_date,
            planned_arrival=planned_arrival,
            orders=[included_order],
            changed_by=self.operator,
        )

        self.kitchen.is_active = False
        self.kitchen.save(update_fields=['is_active'])
        self.client.force_login(self.operator)

        orders_response = self.client.get('/api/orders/')
        self.assertEqual(orders_response.status_code, 200)
        visible_order_ids = {
            item['id'] for item in orders_response.data
        }
        self.assertIn(included_order.pk, visible_order_ids)
        self.assertNotIn(outside_order.pk, visible_order_ids)

        deliveries_response = self.client.get('/api/deliveries/')
        self.assertEqual(deliveries_response.status_code, 200)
        visible_delivery_ids = {
            item['id'] for item in deliveries_response.data
        }
        self.assertIn(delivery.pk, visible_delivery_ids)

        order_status_response = self.client.post(
            f'/api/orders/{included_order.pk}/status/',
            {'status': Order.Status.PREPARING},
            format='json',
        )
        self.assertEqual(
            order_status_response.status_code,
            200,
            order_status_response.data,
        )

        delivery_status_response = self.client.post(
            f'/api/deliveries/{delivery.pk}/status/',
            {'status': Delivery.Status.PREPARING},
            format='json',
        )
        self.assertEqual(
            delivery_status_response.status_code,
            200,
            delivery_status_response.data,
        )

        outside_status_response = self.client.post(
            f'/api/orders/{outside_order.pk}/status/',
            {'status': Order.Status.PREPARING},
            format='json',
        )
        self.assertEqual(outside_status_response.status_code, 404)

    def test_inactive_kitchen_cannot_create_new_delivery(self):
        from datetime import date
        from menus.models import Menu
        from orders.models import Order

        delivery_date = date.today()
        menu = Menu.objects.create(
            organization=self.organization,
            date=delivery_date,
            title='Меню для проверки запрета доставки',
            is_published=True,
        )
        order = Order.objects.create(
            employee=self.employee,
            organization=self.organization,
            office=self.office,
            menu=menu,
            order_date=delivery_date,
            status=Order.Status.ACCEPTED,
            total_amount='100.00',
        )

        self.kitchen.is_active = False
        self.kitchen.save(update_fields=['is_active'])
        self.client.force_login(self.operator)

        response = self.client.post(
            '/api/deliveries/',
            {
                'kitchen_id': self.kitchen.pk,
                'organization_id': self.organization.pk,
                'office_id': self.office.pk,
                'delivery_date': delivery_date.isoformat(),
                'planned_arrival': timezone.now().isoformat(),
                'order_ids': [order.pk],
            },
            format='json',
        )

        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('неактивной кухни', str(response.data))

    def _create_planned_arrival_test_delivery(self, kitchen=None, organization=None, office=None, status=None):
        from datetime import timedelta
        from django.utils import timezone
        from .models import Delivery

        organization = organization or self.organization
        office = office or self.office
        kitchen = kitchen or self.kitchen

        return Delivery.objects.create(
            kitchen=kitchen,
            organization=organization,
            office=office,
            delivery_date=timezone.localdate(),
            planned_arrival=timezone.now() + timedelta(days=1),
            status=status or Delivery.Status.PLANNED,
        )

    def test_operator_can_update_delivery_planned_arrival(self):
        from datetime import timedelta
        from django.utils import timezone

        delivery = self._create_planned_arrival_test_delivery()
        new_arrival = timezone.now() + timedelta(days=2)

        self.client.force_login(self.operator)
        response = self.client.patch(
            f'/api/deliveries/{delivery.pk}/planned-arrival/',
            {'planned_arrival': new_arrival.isoformat()},
            format='json',
        )

        self.assertEqual(response.status_code, 200)
        delivery.refresh_from_db()
        self.assertEqual(
            delivery.planned_arrival,
            new_arrival,
        )

    def test_operator_cannot_update_other_kitchen_delivery(self):
        from django.utils import timezone
        from .models import Delivery

        other_office = Office.objects.create(
            organization=self.other_organization,
            name='Офис другой кухни',
            city='Казань',
            address='Адрес другой кухни',
        )
        delivery = self._create_planned_arrival_test_delivery(
            kitchen=self.other_kitchen,
            organization=self.other_organization,
            office=other_office,
        )

        self.client.force_login(self.operator)
        response = self.client.patch(
            f'/api/deliveries/{delivery.pk}/planned-arrival/',
            {'planned_arrival': timezone.now().isoformat()},
            format='json',
        )

        self.assertEqual(response.status_code, 403)

    def test_operator_cannot_update_delivery_after_departure(self):
        from django.utils import timezone
        from .models import Delivery

        delivery = self._create_planned_arrival_test_delivery(
            status=Delivery.Status.ON_THE_WAY,
        )

        self.client.force_login(self.operator)
        response = self.client.patch(
            f'/api/deliveries/{delivery.pk}/planned-arrival/',
            {'planned_arrival': timezone.now().isoformat()},
            format='json',
        )

        self.assertEqual(response.status_code, 400)

    def test_employee_cannot_update_delivery_planned_arrival(self):
        from django.utils import timezone

        delivery = self._create_planned_arrival_test_delivery()

        self.client.force_login(self.employee)
        response = self.client.patch(
            f'/api/deliveries/{delivery.pk}/planned-arrival/',
            {'planned_arrival': timezone.now().isoformat()},
            format='json',
        )

        self.assertEqual(response.status_code, 403)
