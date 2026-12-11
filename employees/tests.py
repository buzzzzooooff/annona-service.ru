from django.core import mail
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
        self.office.kitchen = self.kitchen
        self.office.save(update_fields=['kitchen'])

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

    def test_kitchen_staff_can_sign_in_without_changing_their_password(self):
        password = 'Kitchen-password-test-2026!'
        for role in (User.Role.OPERATOR, User.Role.MANAGER):
            with self.subTest(role=role):
                self.client.force_login(self.superadmin)
                response = self.client.post(
                    '/api/employees/operators/create/',
                    {
                        'username': f'new_{role}', 'email': f'{role}@example.com',
                        'password': password, 'role': role, 'kitchen': self.kitchen.pk,
                        **({'office': self.office.pk} if role == User.Role.MANAGER else {}),
                    },
                    format='json',
                )
                self.assertEqual(response.status_code, 201, response.data)

                client = APIClient()
                login = client.post(
                    '/api/auth/login/', {'username': f'new_{role}', 'password': password},
                    format='json',
                )
                self.assertEqual(login.status_code, 200, login.data)
                self.assertFalse(login.data['user']['is_first_login'])
                self.assertEqual(login.data['user']['role'], role)

    def test_admin_can_change_kitchen_logins_and_reset_passwords(self):
        for role in (User.Role.OPERATOR, User.Role.MANAGER):
            with self.subTest(role=role):
                member = User.objects.create_user(username=f'old_{role}', role=role)
                profile = KitchenOperatorProfile.objects.create(
                    user=member, kitchen=self.kitchen, office=self.office if role == User.Role.MANAGER else None,
                )
                self.client.force_login(self.superadmin)
                response = self.client.patch(f'/api/employees/operators/{profile.pk}/', {
                    'username': f'updated_{role}',
                }, format='json')
                self.assertEqual(response.status_code, 200, response.data)

                password = 'Replacement-password-2026!'
                response = self.client.post(f'/api/auth/users/{member.pk}/reset-password/', {
                    'new_password': password,
                }, format='json')
                self.assertEqual(response.status_code, 200, response.data)
                login = APIClient().post('/api/auth/login/', {
                    'username': f'updated_{role}', 'password': password,
                }, format='json')
                self.assertEqual(login.status_code, 200, login.data)
                self.assertFalse(login.data['user']['is_first_login'])

    def test_temporary_password_is_only_available_to_admin_until_setup(self):
        temporary = 'Temporary-password-47!'
        self.client.force_login(self.superadmin)
        response = self.client.post('/api/employees/create/', {
            'first_name': 'Тест', 'last_name': 'Сотрудник',
            'phone': '+79990004727', 'organization': self.organization.pk, 'office': self.office.pk,
            'employee_number': 'TEMP-PASSWORD-CARD', 'password': temporary,
        }, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        profile = EmployeeProfile.objects.select_related('user').get(pk=response.data['id'])
        path = f'/api/employees/{profile.pk}/'
        self.assertNotEqual(profile.user.temporary_password_ciphertext, temporary)
        self.assertNotIn('temporary_password', self.client.get('/api/employees/').data[0])
        self.assertEqual(self.client.get(path).data['temporary_password'], temporary)

        operator = APIClient()
        operator.force_login(self.operator_user)
        self.assertNotIn('temporary_password', operator.get(path).data)

        employee = APIClient()
        response = employee.post('/api/auth/employee/login/', {
            'employee_number': profile.employee_number, 'password': temporary, 'privacy_consent': True,
        }, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        new_password = 'Permanent-password-47!'
        response = employee.post('/api/auth/change-password/', {
            'current_password': temporary, 'new_password': new_password,
            'new_password_confirm': new_password,
        }, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        profile.user.refresh_from_db()
        self.assertEqual(profile.user.temporary_password_ciphertext, '')
        updated = self.client.get(path)
        self.assertIsNone(updated.data['temporary_password'])
        self.assertFalse(updated.data['is_first_login'])

    def test_smtp_rejection_is_reported_without_losing_the_employee(self):
        from smtplib import SMTPRecipientsRefused
        from unittest.mock import patch

        self.client.force_login(self.superadmin)
        address = 'rejected@example.com'
        rejected = SMTPRecipientsRefused({address: (550, b'5.1.1 Mailbox not found')})
        with patch('employees.mail.send_employee_invitation', side_effect=rejected):
            response = self.client.post('/api/employees/create/', {
                'first_name': 'Тест', 'last_name': 'Отказ', 'email': address,
                'phone': '+79990004727', 'organization': self.organization.pk, 'office': self.office.pk,
                'employee_number': 'MAIL-REJECT', 'password': 'Temporary-password-47!',
            }, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['invitation']['status'], 'rejected')
        self.assertIn('не найден', response.data['invitation']['message'])
        self.assertTrue(EmployeeProfile.objects.filter(employee_number='MAIL-REJECT').exists())

    def test_invitation_uses_card_and_employee_login_link(self):
        self.client.force_login(self.superadmin)
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post('/api/employees/create/', {
                'email': 'new-employee@example.com', 'first_name': 'Егор', 'last_name': 'Орлов',
                'phone': '+7 (900) 000-47-27',
                'organization': self.organization.pk, 'office': self.office.pk,
                'employee_number': '000456', 'password': 'Temporary-password-47!',
            }, format='json')

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['username'], 'EgorOrlov4727')
        self.assertNotIn('password', response.data)
        self.assertEqual(response.data['invitation']['status'], 'sent')
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['new-employee@example.com'])
        self.assertIn('000456', mail.outbox[0].body)
        self.assertIn('/employee/login', mail.outbox[0].body)
        self.assertNotIn('Temporary-password-47!', mail.outbox[0].body)

    def test_employee_can_be_created_without_email_but_card_must_be_unique(self):
        self.client.force_login(self.superadmin)
        payload = {
            'first_name': 'Егор', 'last_name': 'Орлов', 'phone': '+7 (900) 000-47-27',
            'organization': self.organization.pk, 'office': self.office.pk,
            'employee_number': '000456', 'password': 'Temporary-password-47!',
        }
        with self.captureOnCommitCallbacks(execute=True) as callbacks:
            response = self.client.post('/api/employees/create/', payload, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        self.assertFalse(callbacks)

        duplicate = self.client.post('/api/employees/create/', payload, format='json')
        self.assertEqual(duplicate.status_code, 400, duplicate.data)
        self.assertIn('уже привязан', str(duplicate.data))

        different_card = self.client.post('/api/employees/create/', {
            **payload, 'employee_number': '000457',
        }, format='json')
        self.assertEqual(different_card.status_code, 201, different_card.data)
        self.assertEqual(different_card.data['username'], 'EgorOrlov4727-2')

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
            'phone': '+79000000001',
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
