from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import User
from organizations.models import Organization, Office, Kitchen
from employees.models import EmployeeProfile, KitchenOperatorProfile


class EmployeeProfileAccessTests(TestCase):
    def setUp(self):
        self.client = APIClient()

        self.organization = Organization.objects.create(
            name='Тестовая организация',
        )
        self.other_organization = Organization.objects.create(
            name='Другая организация',
        )

        self.office = Office.objects.create(
            organization=self.organization,
            name='Главный офис',
            city='Москва',
            address='Тестовая улица, 1',
        )
        self.second_office = Office.objects.create(
            organization=self.organization,
            name='Второй офис',
            city='Москва',
            address='Тестовая улица, 2',
        )
        self.other_office = Office.objects.create(
            organization=self.other_organization,
            name='Чужой офис',
            city='Казань',
            address='Тестовая улица, 3',
        )

        self.kitchen = Kitchen.objects.create(
            name='Тестовая кухня',
            city='Москва',
            address='Тестовый адрес',
        )
        self.kitchen.organizations.add(self.organization)

        self.employee_user = User.objects.create_user(
            username='employee_access_test',
            password='Test-password-2026!',
            role='employee',
            is_first_login=False,
        )
        self.employee = EmployeeProfile.objects.create(
            user=self.employee_user,
            organization=self.organization,
            office=self.office,
            employee_number='EMP-001',
            phone='111111',
        )

        self.other_employee_user = User.objects.create_user(
            username='other_employee_access_test',
            password='Test-password-2026!',
            role='employee',
            is_first_login=False,
        )
        self.other_employee = EmployeeProfile.objects.create(
            user=self.other_employee_user,
            organization=self.other_organization,
            office=self.other_office,
            employee_number='EMP-002',
            phone='222222',
        )

        self.operator_user = User.objects.create_user(
            username='operator_access_test',
            password='Test-password-2026!',
            role='operator',
            is_first_login=False,
        )
        KitchenOperatorProfile.objects.create(
            user=self.operator_user,
            kitchen=self.kitchen,
        )

        self.superadmin = User.objects.create_user(
            username='superadmin_access_test',
            password='Test-password-2026!',
            role='superadmin',
            is_first_login=False,
        )

        self.employee_url = f'/api/employees/{self.employee.pk}/'

    def test_employee_can_update_own_phone(self):
        self.client.force_login(self.employee_user)

        response = self.client.patch(
            self.employee_url,
            {'phone': '999999'},
            format='json',
        )

        self.assertEqual(response.status_code, 200)

        self.employee.refresh_from_db()
        self.assertEqual(self.employee.phone, '999999')

    def test_employee_cannot_change_organization_office_or_number(self):
        self.client.force_login(self.employee_user)

        response = self.client.patch(
            self.employee_url,
            {
                'organization': self.other_organization.pk,
                'office': self.other_office.pk,
                'employee_number': 'HACKED',
                'phone': '333333',
            },
            format='json',
        )

        self.assertEqual(response.status_code, 200)

        self.employee.refresh_from_db()
        self.assertEqual(
            self.employee.organization_id,
            self.organization.pk,
        )
        self.assertEqual(self.employee.office_id, self.office.pk)
        self.assertEqual(self.employee.employee_number, 'EMP-001')
        self.assertEqual(self.employee.phone, '333333')

    def test_operator_can_view_but_cannot_update_employee_profile(self):
        self.client.force_login(self.operator_user)

        response = self.client.get(self.employee_url)
        self.assertEqual(response.status_code, 200)

        response = self.client.patch(
            self.employee_url,
            {'phone': '444444'},
            format='json',
        )
        self.assertEqual(response.status_code, 403)

        self.employee.refresh_from_db()
        self.assertEqual(self.employee.phone, '111111')

    def test_employee_cannot_view_another_organizations_profile(self):
        self.client.force_login(self.employee_user)

        response = self.client.get(
            f'/api/employees/{self.other_employee.pk}/'
        )

        self.assertEqual(response.status_code, 403)

    def test_operator_cannot_view_profile_outside_kitchen_organizations(self):
        self.client.force_login(self.operator_user)

        response = self.client.get(
            f'/api/employees/{self.other_employee.pk}/'
        )

        self.assertEqual(response.status_code, 403)

    def test_superadmin_can_update_employee_profile(self):
        self.client.force_login(self.superadmin)

        response = self.client.patch(
            self.employee_url,
            {
                'employee_number': 'EMP-999',
                'office': self.second_office.pk,
            },
            format='json',
        )

        self.assertEqual(response.status_code, 200)

        self.employee.refresh_from_db()
        self.assertEqual(self.employee.employee_number, 'EMP-999')
        self.assertEqual(
            self.employee.office_id,
            self.second_office.pk,
        )


class InactiveEntityAccountCreationTests(TestCase):
    def setUp(self):
        self.client = APIClient()

        self.admin = User.objects.create_user(
            username='inactive_entity_admin',
            password='Test-password-2026!',
            role='superadmin',
        )
        self.client.force_authenticate(user=self.admin)

        self.organization = Organization.objects.create(
            name='Организация для проверки',
        )
        self.office = Office.objects.create(
            organization=self.organization,
            name='Офис для проверки',
            city='Москва',
            address='Тестовый адрес',
        )
        self.kitchen = Kitchen.objects.create(
            name='Кухня для проверки',
            city='Москва',
            address='Тестовый адрес',
        )

    def employee_payload(self, suffix):
        return {
            'username': f'inactive_employee_{suffix}',
            'email': f'inactive_employee_{suffix}@example.com',
            'password': 'Test-password-2026!',
            'organization': self.organization.pk,
            'office': self.office.pk,
            'employee_number': f'EMP-{suffix}',
        }

    def test_employee_creation_rejected_for_inactive_organization(self):
        self.organization.is_active = False
        self.organization.save(update_fields=['is_active'])

        response = self.client.post(
            '/api/employees/create/',
            self.employee_payload('org'),
            format='json',
        )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(
            User.objects.filter(username='inactive_employee_org').exists()
        )

    def test_employee_creation_rejected_for_inactive_office(self):
        self.office.is_active = False
        self.office.save(update_fields=['is_active'])

        response = self.client.post(
            '/api/employees/create/',
            self.employee_payload('office'),
            format='json',
        )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(
            User.objects.filter(username='inactive_employee_office').exists()
        )

    def test_operator_creation_rejected_for_inactive_kitchen(self):
        self.kitchen.is_active = False
        self.kitchen.save(update_fields=['is_active'])

        response = self.client.post(
            '/api/employees/operators/create/',
            {
                'username': 'inactive_kitchen_operator',
                'email': 'inactive_kitchen_operator@example.com',
                'password': 'Test-password-2026!',
                'kitchen': self.kitchen.pk,
            },
            format='json',
        )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(
            User.objects.filter(
                username='inactive_kitchen_operator'
            ).exists()
        )
