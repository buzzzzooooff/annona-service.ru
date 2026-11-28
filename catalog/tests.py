from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import User
from employees.models import KitchenOperatorProfile
from organizations.models import (
    Organization,
    Kitchen,
    KitchenOrganization,
)
from .models import ProductCategory, Product, OrganizationProduct


class OrganizationProductPermissionTests(TestCase):
    def setUp(self):
        self.organization = Organization.objects.create(
            name='Организация А',
        )
        self.other_organization = Organization.objects.create(
            name='Организация Б',
        )

        self.kitchen = Kitchen.objects.create(
            name='Кухня А',
            city='Москва',
            address='Тестовый адрес',
        )
        KitchenOrganization.objects.create(
            kitchen=self.kitchen,
            organization=self.organization,
        )

        self.category = ProductCategory.objects.create(
            name='Основные блюда',
        )

        self.product = Product.objects.create(
            name='Блюдо А',
            category=self.category,
            weight_grams=300,
        )
        self.other_product = Product.objects.create(
            name='Блюдо Б',
            category=self.category,
            weight_grams=250,
        )

        self.organization_product = OrganizationProduct.objects.create(
            organization=self.organization,
            product=self.product,
            price='350.00',
            is_available=True,
        )

        self.operator = User.objects.create_user(
            username='catalog_operator',
            password='Strong-Password-2026!',
            role='operator',
            is_first_login=False,
        )
        KitchenOperatorProfile.objects.create(
            user=self.operator,
            kitchen=self.kitchen,
        )

        self.operator_client = APIClient()
        self.operator_client.force_login(self.operator)

    def test_operator_can_update_price_and_availability(self):
        response = self.operator_client.patch(
            f'/api/catalog/organization-products/{self.organization_product.pk}/',
            {
                'price': '420.00',
                'is_available': False,
            },
            format='json',
        )

        self.assertEqual(response.status_code, 200)

        self.organization_product.refresh_from_db()
        self.assertEqual(str(self.organization_product.price), '420.00')
        self.assertFalse(self.organization_product.is_available)

    def test_operator_cannot_reassign_organization_or_product(self):
        response = self.operator_client.patch(
            f'/api/catalog/organization-products/{self.organization_product.pk}/',
            {
                'organization': self.other_organization.pk,
                'product': self.other_product.pk,
                'price': '390.00',
            },
            format='json',
        )

        self.assertEqual(response.status_code, 200)

        self.organization_product.refresh_from_db()
        self.assertEqual(
            self.organization_product.organization_id,
            self.organization.pk,
        )
        self.assertEqual(
            self.organization_product.product_id,
            self.product.pk,
        )
        self.assertEqual(str(self.organization_product.price), '390.00')

    def test_superadmin_can_reassign_organization_and_product(self):
        superadmin = User.objects.create_user(
            username='catalog_superadmin',
            password='Strong-Password-2026!',
            role='superadmin',
            is_first_login=False,
        )

        client = APIClient()
        client.force_login(superadmin)

        response = client.patch(
            f'/api/catalog/organization-products/{self.organization_product.pk}/',
            {
                'organization': self.other_organization.pk,
                'product': self.other_product.pk,
            },
            format='json',
        )

        self.assertEqual(response.status_code, 200)

        self.organization_product.refresh_from_db()
        self.assertEqual(
            self.organization_product.organization_id,
            self.other_organization.pk,
        )
        self.assertEqual(
            self.organization_product.product_id,
            self.other_product.pk,
        )

    def test_inactive_kitchen_operator_cannot_update_catalog_item(self):
        self.kitchen.is_active = False
        self.kitchen.save(update_fields=['is_active'])

        response = self.operator_client.patch(
            f'/api/catalog/organization-products/{self.organization_product.pk}/',
            {'price': '500.00'},
            format='json',
        )

        self.assertEqual(response.status_code, 403)

    def test_inactive_kitchen_operator_sees_no_organization_products(self):
        self.kitchen.is_active = False
        self.kitchen.save(update_fields=['is_active'])

        response = self.operator_client.get(
            '/api/catalog/organization-products/'
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, [])
