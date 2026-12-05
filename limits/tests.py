from rest_framework.test import APITestCase

from accounts.models import User
from organizations.models import Office, Organization
from limits.models import DailyLimit


class DailyLimitAPITests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username='daily_limit_superadmin',
            password='Strong-Password-2026!',
            role='superadmin',
        )
        self.client.force_authenticate(user=self.admin)

        self.organization = Organization.objects.create(
            name='Организация для проверки лимитов',
        )
        self.office = Office.objects.create(
            organization=self.organization, name='Офис', city='Москва', address='Тестовый адрес',
        )

    def test_superadmin_can_create_limit_for_active_office(self):
        response = self.client.post(
            '/api/limits/',
            {
                'office': self.office.pk,
                'amount': '1500.00',
            },
            format='json',
        )

        self.assertEqual(response.status_code, 201, response.data)
        self.assertTrue(
            DailyLimit.objects.filter(
                office=self.office,
                is_active=True,
            ).exists()
        )

    def test_duplicate_active_limit_explains_which_limit_to_change(self):
        DailyLimit.objects.create(office=self.office, amount='1500.00')

        response = self.client.post(
            '/api/limits/',
            {'office': self.office.pk, 'amount': '1600.00'},
            format='json',
        )

        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('уже установлен активный дневной лимит', str(response.data))
        self.assertEqual(DailyLimit.objects.filter(office=self.office).count(), 1)

    def test_cannot_create_limit_for_inactive_office(self):
        self.office.is_active = False
        self.office.save(update_fields=['is_active'])

        response = self.client.post(
            '/api/limits/',
            {
                'office': self.office.pk,
                'amount': '1500.00',
            },
            format='json',
        )

        self.assertEqual(response.status_code, 400, response.data)
        self.assertFalse(
            DailyLimit.objects.filter(
                office=self.office,
            ).exists()
        )

    def test_cannot_reactivate_limit_for_inactive_office(self):
        limit = DailyLimit.objects.create(
            office=self.office,
            amount='1500.00',
            is_active=False,
        )

        self.office.is_active = False
        self.office.save(update_fields=['is_active'])

        response = self.client.patch(
            f'/api/limits/{limit.pk}/',
            {'is_active': True},
            format='json',
        )

        self.assertEqual(response.status_code, 400, response.data)

        limit.refresh_from_db()
        self.assertFalse(limit.is_active)

    def test_can_deactivate_limit_for_inactive_office(self):
        limit = DailyLimit.objects.create(
            office=self.office,
            amount='1500.00',
            is_active=True,
        )

        self.office.is_active = False
        self.office.save(update_fields=['is_active'])

        response = self.client.patch(
            f'/api/limits/{limit.pk}/',
            {'is_active': False},
            format='json',
        )

        self.assertEqual(response.status_code, 200, response.data)

        limit.refresh_from_db()
        self.assertFalse(limit.is_active)

    def test_non_superadmin_cannot_manage_limits(self):
        employee = User.objects.create_user(
            username='daily_limit_employee',
            password='Strong-Password-2026!',
            role='employee',
        )
        self.client.force_authenticate(user=employee)

        response = self.client.get('/api/limits/')

        self.assertEqual(response.status_code, 403)
