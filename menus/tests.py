from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from catalog.models import OrganizationProduct, Product, ProductCategory
from employees.models import KitchenOperatorProfile
from menus.models import Menu, MenuItem
from organizations.models import Kitchen, KitchenOrganization, Organization


User = get_user_model()


class MenuAccessSecurityTests(APITestCase):
    def setUp(self):
        self.org_a = Organization.objects.create(name='Организация А')
        self.org_b = Organization.objects.create(name='Организация Б')

        self.kitchen = Kitchen.objects.create(
            name='Кухня А',
            city='Москва',
            address='Тестовый адрес, 1',
        )
        KitchenOrganization.objects.create(
            kitchen=self.kitchen,
            organization=self.org_a,
        )

        self.operator = User.objects.create_user(
            username='menu_operator',
            password='test-password-123',
            role='operator',
            is_first_login=False,
        )
        KitchenOperatorProfile.objects.create(
            user=self.operator,
            kitchen=self.kitchen,
        )

        self.superadmin = User.objects.create_user(
            username='menu_superadmin',
            password='test-password-123',
            role='superadmin',
            is_first_login=False,
        )

        category = ProductCategory.objects.create(name='Основные блюда')
        product_a = Product.objects.create(
            name='Блюдо А',
            category=category,
            weight_grams=300,
        )
        product_b = Product.objects.create(
            name='Блюдо Б',
            category=category,
            weight_grams=350,
        )

        self.org_product_a = OrganizationProduct.objects.create(
            organization=self.org_a,
            product=product_a,
            price=Decimal('100.00'),
        )
        self.org_product_b = OrganizationProduct.objects.create(
            organization=self.org_b,
            product=product_b,
            price=Decimal('150.00'),
        )

        today = date.today()
        self.menu_a = Menu.objects.create(
            organization=self.org_a,
            date=today,
            title='Меню А',
        )
        self.menu_a2 = Menu.objects.create(
            organization=self.org_a,
            date=today + timedelta(days=1),
            title='Меню А 2',
        )
        self.menu_b = Menu.objects.create(
            organization=self.org_b,
            date=today + timedelta(days=2),
            title='Меню Б',
        )
        self.item = MenuItem.objects.create(
            menu=self.menu_a,
            organization_product=self.org_product_a,
            price=Decimal('110.00'),
            stock_quantity=20,
        )

    def test_operator_cannot_change_price_stock_and_availability(self):
        self.client.force_authenticate(self.operator)
        response = self.client.patch(
            f'/api/menus/items/{self.item.pk}/',
            {
                'price': '125.00',
                'stock_quantity': 12,
                'is_available': False,
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN, response.data)
        self.item.refresh_from_db()
        self.assertEqual(self.item.price, Decimal('110.00'))
        self.assertEqual(self.item.stock_quantity, 20)
        self.assertTrue(self.item.is_available)

    def test_operator_cannot_reassign_existing_item(self):
        self.client.force_authenticate(self.operator)
        response = self.client.patch(
            f'/api/menus/items/{self.item.pk}/',
            {
                'menu': self.menu_b.pk,
                'organization_product': self.org_product_b.pk,
                'price': '130.00',
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN, response.data)
        self.item.refresh_from_db()
        self.assertEqual(self.item.menu_id, self.menu_a.pk)
        self.assertEqual(
            self.item.organization_product_id,
            self.org_product_a.pk,
        )
        self.assertEqual(self.item.price, Decimal('110.00'))

    def test_operator_cannot_reassign_menu_organization(self):
        self.client.force_authenticate(self.operator)
        response = self.client.patch(
            f'/api/menus/{self.menu_a.pk}/',
            {
                'organization': self.org_b.pk,
                'title': 'Новое название',
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN, response.data)
        self.menu_a.refresh_from_db()
        self.assertEqual(self.menu_a.organization_id, self.org_a.pk)
        self.assertEqual(self.menu_a.title, 'Меню А')

    def test_superadmin_can_reassign_menu_organization(self):
        self.client.force_authenticate(self.superadmin)
        response = self.client.patch(
            f'/api/menus/{self.menu_a.pk}/',
            {'organization': self.org_b.pk},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.menu_a.refresh_from_db()
        self.assertEqual(self.menu_a.organization_id, self.org_b.pk)

    def test_superadmin_can_reassign_item_menu_and_product(self):
        self.client.force_authenticate(self.superadmin)
        response = self.client.patch(
            f'/api/menus/items/{self.item.pk}/',
            {
                'menu': self.menu_b.pk,
                'organization_product': self.org_product_b.pk,
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.item.refresh_from_db()
        self.assertEqual(self.item.menu_id, self.menu_b.pk)
        self.assertEqual(
            self.item.organization_product_id,
            self.org_product_b.pk,
        )

    def test_operator_cannot_create_menu_in_own_kitchen(self):
        self.client.force_authenticate(self.operator)
        response = self.client.post(
            '/api/menus/create/',
            {
                'organization': self.org_a.pk,
                'date': (date.today() + timedelta(days=10)).isoformat(),
                'title': 'Новое меню',
            },
            format='json',
        )
        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
            response.data,
        )

    def test_menu_cannot_be_published_during_creation(self):
        self.client.force_authenticate(self.superadmin)
        response = self.client.post(
            '/api/menus/create/',
            {
                'organization': self.org_a.pk,
                'date': (date.today() + timedelta(days=20)).isoformat(),
                'title': 'Меню через API',
                'is_published': True,
            },
            format='json',
        )
        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
            response.data,
        )
        created = Menu.objects.get(pk=response.data['id'])
        self.assertFalse(created.is_published)

    def test_unpublished_menu_cannot_be_published_by_patch(self):
        self.client.force_authenticate(self.superadmin)
        response = self.client.patch(
            f'/api/menus/{self.menu_a.pk}/',
            {'is_published': True},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.menu_a.refresh_from_db()
        self.assertFalse(self.menu_a.is_published)

    def test_cannot_create_menu_for_inactive_organization(self):
        self.org_a.is_active = False
        self.org_a.save(update_fields=['is_active'])

        self.client.force_authenticate(self.superadmin)
        response = self.client.post(
            '/api/menus/create/',
            {
                'organization': self.org_a.pk,
                'date': (date.today() + timedelta(days=20)).isoformat(),
                'title': 'Меню неактивной организации',
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_operator_cannot_create_menu_with_inactive_kitchen(self):
        self.kitchen.is_active = False
        self.kitchen.save(update_fields=['is_active'])

        self.client.force_authenticate(self.operator)
        response = self.client.post(
            '/api/menus/create/',
            {
                'organization': self.org_a.pk,
                'date': (date.today() + timedelta(days=20)).isoformat(),
                'title': 'Меню отключённой кухни',
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_cannot_publish_menu_for_inactive_organization(self):
        self.assertTrue(self.menu_a.items.exists())
        self.org_a.is_active = False
        self.org_a.save(update_fields=['is_active'])

        self.client.force_authenticate(self.superadmin)
        response = self.client.post(
            f'/api/menus/{self.menu_a.pk}/publish/',
            {},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.menu_a.refresh_from_db()
        self.assertFalse(self.menu_a.is_published)

    def test_operator_cannot_create_item_in_own_kitchen_menu(self):
        self.client.force_authenticate(self.operator)
        response = self.client.post(
            '/api/menus/items/',
            {
                'menu': self.menu_a2.pk,
                'organization_product': self.org_product_a.pk,
                'price': '115.00',
                'stock_quantity': 15,
                'is_available': True,
            },
            format='json',
        )
        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
            response.data,
        )
        self.assertFalse(
            MenuItem.objects.filter(
                menu=self.menu_a2,
                organization_product=self.org_product_a,
            ).exists()
        )
