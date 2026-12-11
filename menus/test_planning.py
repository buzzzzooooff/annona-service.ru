from datetime import datetime, time, timezone
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APITestCase

from catalog.models import OrganizationProduct, Product, ProductCategory
from employees.models import EmployeeProfile, KitchenOperatorProfile
from menus.checkout import checkout_revision
from menus.models import KitchenProduct, KitchenStock, Menu
from orders.models import Order
from organizations.models import Kitchen, Office, Organization
from schedules.models import OfficeSchedule


class PlanningWorkflowTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        user_model = get_user_model()
        cls.now = datetime(2026, 12, 7, 6, tzinfo=timezone.utc)
        cls.date = cls.now.date()
        cls.kitchen = Kitchen.objects.create(name='Кухня А')
        cls.other_kitchen = Kitchen.objects.create(name='Кухня Б')
        cls.organization = Organization.objects.create(name='Организация')
        cls.office = Office.objects.create(
            name='Офис А', kitchen=cls.kitchen, organization=cls.organization,
            timezone='Europe/Moscow',
        )
        cls.other_office = Office.objects.create(
            name='Офис Б', kitchen=cls.kitchen, organization=cls.organization,
        )
        cls.manager = user_model.objects.create_user(username='manager', role='manager')
        KitchenOperatorProfile.objects.create(user=cls.manager, kitchen=cls.kitchen, office=cls.office)
        cls.operator = user_model.objects.create_user(username='operator', role='operator')
        KitchenOperatorProfile.objects.create(user=cls.operator, kitchen=cls.kitchen)
        cls.employee = user_model.objects.create_user(username='employee', role='employee')
        EmployeeProfile.objects.create(user=cls.employee, office=cls.office, organization=cls.organization)
        cls.other_employee = user_model.objects.create_user(username='other-employee', role='employee')
        EmployeeProfile.objects.create(
            user=cls.other_employee, office=cls.other_office, organization=cls.organization,
        )
        category = ProductCategory.objects.create(name='Категория')
        cls.product = Product.objects.create(
            name='Блюдо', category=category, weight_grams=220, is_halal=True,
        )
        cls.unassigned = Product.objects.create(name='Чужое блюдо', category=category, weight_grams=220)
        priced = OrganizationProduct.objects.create(organization=cls.organization, office=cls.office, product=cls.product, price=100)
        cls.assignment = KitchenProduct.objects.create(kitchen=cls.kitchen, organization_product=priced)
        OfficeSchedule.objects.create(
            office=cls.office, weekday=cls.date.weekday(), is_working_day=True,
            order_open_time=time(8), order_close_time=time(10), planned_delivery_time=time(12),
        )

    def save_plan(self, product, publish=False):
        return self.client.put(
            reverse('kitchen-planning'),
            {'date': self.date.isoformat(), 'items': [{'product': product.pk, 'quantity': 5}], 'publish': publish},
            format='json',
        )

    def test_only_manager_can_publish_using_the_assigned_assortment(self):
        self.client.force_authenticate(self.operator)
        response = self.save_plan(self.product, publish=True)
        self.assertEqual(response.status_code, 403, response.data)

        self.client.force_authenticate(self.manager)
        response = self.save_plan(self.unassigned, publish=True)
        self.assertEqual(response.status_code, 400, response.data)
        self.assertFalse(Menu.objects.exists())
        response = self.save_plan(self.product)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertFalse(Menu.objects.get().is_published)
        response = self.save_plan(self.product, publish=True)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(Menu.objects.get().is_published)
        self.assertEqual(KitchenStock.objects.get().prepared_quantity, 5)

    def test_employee_selects_kitchen_menu_and_orders_only_in_office_window(self):
        self.client.force_authenticate(self.manager)
        response = self.save_plan(self.product, publish=True)
        self.assertEqual(response.status_code, 200, response.data)
        menu = Menu.objects.get()
        payload = {
            'menu_id': menu.pk, 'checkout_revision': checkout_revision(menu, menu.items.all()),
            'items': [{'menu_item_id': menu.items.get().pk, 'quantity': 2}],
        }

        self.client.force_authenticate(self.other_employee)
        response = self.client.get(reverse('menu-list'))
        self.assertEqual(response.data, [])
        response = self.client.post(reverse('order-list-create'), payload, format='json')
        self.assertEqual(response.status_code, 404, response.data)

        self.client.force_authenticate(self.employee)
        with patch('django.utils.timezone.now', return_value=self.now.replace(hour=4)):
            response = self.client.get(reverse('menu-list'))
            self.assertEqual(response.data[0]['schedule']['state'], 'upcoming')
            response = self.client.post(reverse('order-list-create'), payload, format='json')
            self.assertEqual(response.status_code, 400, response.data)
        with patch('django.utils.timezone.now', return_value=self.now):
            response = self.client.get(reverse('menu-list'))
            self.assertEqual(response.data[0]['schedule']['state'], 'open')
            self.assertTrue(response.data[0]['items'][0]['is_halal'])
            self.assertEqual(response.data[0]['items'][0]['weight_grams'], 220)
            response = self.client.post(reverse('order-list-create'), payload, format='json')
            self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(KitchenStock.objects.get().reserved_quantity, 2)

    def test_checkout_rejects_an_old_price_and_keeps_the_accepted_order_price(self):
        self.client.force_authenticate(self.manager)
        self.assertEqual(self.save_plan(self.product, publish=True).status_code, 200)
        menu = Menu.objects.get()
        item = menu.items.get()

        self.client.force_authenticate(self.employee)
        with patch('django.utils.timezone.now', return_value=self.now):
            original = self.client.get(reverse('menu-list')).data[0]
            self.assertEqual(original['items'][0]['price'], '100.00')
            payload = {
                'menu_id': menu.pk, 'checkout_revision': original['checkout_revision'],
                'items': [{'menu_item_id': item.pk, 'quantity': 1}],
            }
            OrganizationProduct.objects.filter(pk=item.organization_product_id).update(price='135.00')
            rejected = self.client.post(reverse('order-list-create'), payload, format='json')
            self.assertEqual(rejected.status_code, 409, rejected.data)
            self.assertFalse(Order.objects.exists())
            current = self.client.get(reverse('menu-list')).data[0]
            self.assertEqual(current['items'][0]['price'], '135.00')
            payload['checkout_revision'] = current['checkout_revision']
            accepted = self.client.post(reverse('order-list-create'), payload, format='json')
            self.assertEqual(accepted.status_code, 201, accepted.data)

        OrganizationProduct.objects.filter(pk=item.organization_product_id).update(price='160.00')
        self.assertEqual(Order.objects.get().items.get().price, 135)

    def test_editing_and_removing_published_menu_preserves_orders(self):
        self.client.force_authenticate(self.manager)
        self.assertEqual(self.save_plan(self.product, publish=True).status_code, 200)
        menu = Menu.objects.get()
        first_item = menu.items.get()

        self.client.force_authenticate(self.employee)
        with patch('django.utils.timezone.now', return_value=self.now):
            listed = self.client.get(reverse('menu-list')).data[0]
            payload = {
                'menu_id': menu.pk, 'checkout_revision': listed['checkout_revision'],
                'items': [{'menu_item_id': first_item.pk, 'quantity': 1}],
            }
            self.assertEqual(self.client.post(reverse('order-list-create'), payload, format='json').status_code, 201)

        fresh = get_user_model().objects.create_user(username='another-employee', role='employee')
        EmployeeProfile.objects.create(user=fresh, office=self.office, organization=self.organization)

        OrganizationProduct.objects.create(
            organization=self.organization, office=self.office, product=self.unassigned, price=180,
        )
        self.unassigned.photo = 'products/new-dish.jpg'
        self.unassigned.save(update_fields=['photo'])
        self.client.force_authenticate(self.manager)
        url = reverse('kitchen-planning')
        edited = self.client.put(url, {
            'date': self.date, 'replace_menu': True,
            'items': [{'product': self.unassigned.pk, 'quantity': 4}],
        }, format='json')
        self.assertEqual(edited.status_code, 200, edited.data)
        listed = self.client.get(url).data
        self.assertEqual(listed['plans'][0]['items'][0]['photo'], '/media/products/new-dish.jpg')
        self.assertEqual(listed['plans'][0]['items'][0]['product'], self.unassigned.pk)
        first_item.refresh_from_db()
        self.assertFalse(first_item.is_available)
        self.assertEqual(first_item.planned_stock.prepared_quantity, 1)

        self.client.force_authenticate(fresh)
        with patch('django.utils.timezone.now', return_value=self.now):
            rejected = self.client.post(reverse('order-list-create'), payload, format='json')
            self.assertEqual(rejected.status_code, 409, rejected.data)
            current = self.client.get(reverse('menu-list')).data[0]
            new_payload = {
                'menu_id': menu.pk, 'checkout_revision': current['checkout_revision'],
                'items': [{'menu_item_id': current['items'][0]['id'], 'quantity': 1}],
            }

        self.client.force_authenticate(self.manager)
        from datetime import timedelta
        with patch('django.utils.timezone.now', return_value=self.now + timedelta(days=1)):
            rejected = self.client.delete(url, {'date': self.date}, format='json')
        self.assertEqual(rejected.status_code, 400, rejected.data)
        with patch('django.utils.timezone.now', return_value=self.now):
            removed = self.client.delete(url, {'date': self.date}, format='json')
        self.assertEqual(removed.status_code, 204, removed.data)
        self.assertEqual(self.client.get(url).data['plans'], [])
        self.client.force_authenticate(fresh)
        with patch('django.utils.timezone.now', return_value=self.now):
            self.assertEqual(self.client.get(reverse('menu-list')).data, [])
            rejected = self.client.post(reverse('order-list-create'), new_payload, format='json')
            self.assertEqual(rejected.status_code, 409, rejected.data)
        self.assertEqual(Order.objects.get().items.get().menu_item_id, first_item.pk)
        self.client.force_authenticate(self.manager)
        restored = self.client.put(url, {
            'date': self.date, 'publish': True,
            'items': [{'product': self.product.pk, 'quantity': 1}],
        }, format='json')
        self.assertEqual(restored.status_code, 200, restored.data)
        first_item.refresh_from_db()
        self.assertEqual(first_item.planned_stock.available_quantity, 1)
        self.assertEqual(first_item.planned_stock.reserved_quantity, 1)


    def test_office_limit_error_precedes_stock_error(self):
        from limits.models import DailyLimit
        self.client.force_authenticate(self.manager)
        self.assertEqual(self.save_plan(self.product, publish=True).status_code, 200)
        DailyLimit.objects.create(office=self.office, amount='90.00')
        self.client.force_authenticate(self.employee)
        with patch('django.utils.timezone.now', return_value=self.now):
            listed = self.client.get(reverse('menu-list')).data[0]
            self.assertEqual(str(listed['budget']['remaining']), '90.00')
            response = self.client.post(reverse('order-list-create'), {
                'menu_id': listed['id'], 'checkout_revision': listed['checkout_revision'],
                'items': [{'menu_item_id': listed['items'][0]['id'], 'quantity': 20}],
            }, format='json')
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('лимит офиса', str(response.data))

    def test_bulk_status_and_order_conversation_are_scoped_and_audited(self):
        admin = get_user_model().objects.create_user(username='audit-admin', role='superadmin')
        self.client.force_authenticate(self.manager)
        self.assertEqual(self.save_plan(self.product, publish=True).status_code, 200)
        self.client.force_authenticate(self.employee)
        with patch('django.utils.timezone.now', return_value=self.now):
            listed = self.client.get(reverse('menu-list')).data[0]
            accepted = self.client.post(reverse('order-list-create'), {
                'menu_id': listed['id'], 'checkout_revision': listed['checkout_revision'],
                'items': [{'menu_item_id': listed['items'][0]['id'], 'quantity': 1}],
            }, format='json')
        self.assertEqual(accepted.status_code, 201, accepted.data)
        order_id = accepted.data['id']
        messages = f'/api/orders/{order_id}/messages/'
        self.assertEqual(self.client.post(messages, {'text': 'Можно без прибора?'}, format='json').status_code, 201)
        self.assertEqual(self.client.get('/api/auth/audit/').status_code, 403)

        self.client.force_authenticate(self.operator)
        bulk = '/api/orders/bulk-status/'
        self.assertEqual(self.client.post(bulk, {'orders': [order_id], 'status': 'ready'}, format='json').status_code, 200)
        self.assertEqual(self.client.post(bulk, {'orders': [order_id], 'status': 'new'}, format='json').status_code, 200)
        self.assertEqual(Order.objects.get(pk=order_id).status, Order.Status.NEW)
        self.assertEqual(self.client.post(messages, {'text': 'Да, убрали прибор.'}, format='json').status_code, 201)

        self.client.force_authenticate(self.other_employee)
        self.assertEqual(self.client.get(messages).status_code, 404)
        self.client.force_authenticate(admin)
        response = self.client.get('/api/orders/messages/', {'q': 'ПРИБОР'})
        self.assertEqual(len(response.data['items']), 2)
        log = self.client.get('/api/auth/audit/', {'q': 'operator статусов'}).data['items']
        self.assertEqual(len(log), 2)
        self.assertEqual({row['details']['status'] for row in log}, {'ready', 'new'})

    def test_operator_can_read_but_cannot_update_office_schedule(self):
        schedule = OfficeSchedule.objects.get(office=self.office)
        self.client.force_authenticate(self.operator)
        url = reverse('office-schedule-detail', args=[schedule.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.patch(url, {'order_open_time': '07:00'}, format='json').status_code, 403)
        self.assertEqual(self.client.post('/api/schedules/exceptions/', {
            'office': self.office.pk, 'date': self.date, 'exception_type': 'holiday',
        }, format='json').status_code, 403)

    def test_offices_of_one_kitchen_have_independent_prices_and_portions(self):
        OrganizationProduct.objects.create(
            organization=self.organization, office=self.other_office,
            product=self.product, price=180,
        )
        self.client.force_authenticate(self.manager)
        self.assertEqual(self.save_plan(self.product, publish=True).status_code, 200)
        first = Menu.objects.get(office=self.office).items.get()
        self.assertEqual(first.price, 100)

        manager = get_user_model().objects.create_user(username='other-manager', role='manager')
        KitchenOperatorProfile.objects.create(user=manager, kitchen=self.kitchen, office=self.other_office)
        self.client.force_authenticate(manager)
        self.assertEqual(self.save_plan(self.product, publish=True).status_code, 200)
        second = Menu.objects.get(office=self.other_office).items.get()
        self.assertEqual(second.price, 180)
        self.assertNotEqual(first.planned_stock_id, second.planned_stock_id)

        second.planned_stock.reserved_quantity = 2
        second.planned_stock.save(update_fields=['reserved_quantity'])
        payload = {'date': self.date, 'items': [{'product': self.product.pk, 'quantity': 1}]}
        url = reverse('kitchen-planning')
        self.assertEqual(self.client.put(url, payload, format='json').status_code, 400)
        payload['items'][0]['quantity'] = 3
        self.assertEqual(self.client.put(url, payload, format='json').status_code, 200)
        second.planned_stock.refresh_from_db()
        first.planned_stock.refresh_from_db()
        self.assertEqual(second.planned_stock.prepared_quantity, 3)
        self.assertEqual(first.planned_stock.prepared_quantity, 5)
