from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APITestCase

from .models import Kitchen, Office, Organization


class OfficeKitchenAPITests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = get_user_model().objects.create_user(
            username='office-admin', role='superadmin', is_first_login=False,
        )
        cls.organization = Organization.objects.create(name='Организация')
        other_organization = Organization.objects.create(name='Другая организация')
        cls.kitchen = Kitchen.objects.create(name='Кухня')
        cls.second_kitchen = Kitchen.objects.create(name='Вторая кухня')
        cls.other_kitchen = Kitchen.objects.create(name='Чужая кухня')
        cls.kitchen.organizations.add(cls.organization)
        cls.second_kitchen.organizations.add(cls.organization)
        cls.other_kitchen.organizations.add(other_organization)

    def setUp(self):
        self.client.force_authenticate(self.admin)
        self.office_url = reverse('office-list-create')
        self.payload = {
            'organization': self.organization.pk,
            'name': 'Офис',
            'city': 'Москва',
            'address': 'Тестовый адрес',
            'timezone': 'Europe/Moscow',
        }

    def test_create_office_with_eligible_kitchen(self):
        response = self.client.post(
            self.office_url, {**self.payload, 'kitchen': self.kitchen.pk},
        )

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['kitchen_name'], self.kitchen.name)
        self.assertEqual(Office.objects.get().kitchen_id, self.kitchen.pk)

    def test_create_office_requires_kitchen(self):
        for kitchen_field in ({}, {'kitchen': None}):
            with self.subTest(kitchen_field=kitchen_field):
                response = self.client.post(
                    self.office_url, {**self.payload, **kitchen_field}, format='json',
                )

                self.assertEqual(response.status_code, 400, response.data)
                self.assertIn('kitchen', response.data)

        self.assertFalse(Office.objects.exists())

    def test_office_assignment_derives_organization_access(self):
        response = self.client.post(
            self.office_url, {**self.payload, 'kitchen': self.other_kitchen.pk},
        )

        self.assertEqual(response.status_code, 201, response.data)
        self.assertTrue(self.other_kitchen.organizations.filter(pk=self.organization.pk).exists())

    def test_change_office_kitchen(self):
        office = Office.objects.create(
            organization=self.organization, kitchen=self.kitchen, name='Офис',
        )
        response = self.client.patch(
            reverse('office-detail', args=[office.pk]),
            {'kitchen': self.second_kitchen.pk},
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['kitchen_name'], self.second_kitchen.name)
        office.refresh_from_db()
        self.assertEqual(office.kitchen_id, self.second_kitchen.pk)

    def test_cannot_remove_organization_with_assigned_office(self):
        Office.objects.create(
            organization=self.organization, kitchen=self.kitchen, name='Офис',
        )
        response = self.client.patch(
            reverse('kitchen-detail', args=[self.kitchen.pk]),
            {'organizations': []},
            format='json',
        )

        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('organizations', response.data)
        self.assertTrue(self.kitchen.organizations.filter(pk=self.organization.pk).exists())

    def test_kitchen_assignment_can_move_an_office_between_kitchens(self):
        office = Office.objects.create(
            organization=self.organization, kitchen=self.kitchen, name='Офис',
        )
        response = self.client.patch(
            reverse('kitchen-detail', args=[self.second_kitchen.pk]),
            {'offices': [office.pk]},
            format='json',
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['offices'], [office.pk])
        office.refresh_from_db()
        self.assertEqual(office.kitchen_id, self.second_kitchen.pk)
        self.assertFalse(self.kitchen.organizations.filter(pk=self.organization.pk).exists())

    def test_organization_creation_does_not_assign_a_kitchen(self):
        response = self.client.post(
            reverse('organization-list-create'), {'name': 'Новая организация'},
        )

        self.assertEqual(response.status_code, 201, response.data)
        self.assertFalse(Organization.objects.get(pk=response.data['id']).kitchens.exists())
