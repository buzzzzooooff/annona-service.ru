from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from urllib.parse import parse_qs, urlsplit
from rest_framework.test import APIClient

from employees.models import EmployeeProfile
from organizations.models import Office, Organization
from .models import User


class AuthenticationTests(TestCase):
    def setUp(self):
        self.password = 'Old-Strong-Password-2026!'
        self.user = User.objects.create_user(
            username='auth_test_user',
            password=self.password,
            email='auth-test@example.com',
            role='employee',
            is_first_login=True,
        )
        self.client = APIClient()
        cache.clear()
        organization = Organization.objects.create(name='Организация для проверки входа')
        office = Office.objects.create(
            organization=organization, name='Офис', city='Москва', address='Проверочный адрес',
        )
        self.card = EmployeeProfile.objects.create(
            user=self.user, organization=organization, office=office, employee_number='000123',
        ).employee_number

    def test_login_returns_user(self):
        response = self.client.post(
            '/api/auth/employee/login/',
            {'employee_number': self.card, 'password': self.password, 'privacy_consent': True},
            format='json',
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['user']['username'], 'auth_test_user')
        self.assertTrue(response.data['user']['is_first_login'])
        self.assertFalse(response.data['user']['requires_privacy_consent'])
        self.assertEqual(response.data['user']['employee_number'], self.card)
        self.user.refresh_from_db()
        self.assertIsNotNone(self.user.privacy_consent_at)
        self.assertEqual(self.user.privacy_consent_version, 'v1')

        new_password = 'New-Strong-Password-2026!'
        response = self.client.post('/api/auth/change-password/', {
            'current_password': self.password,
            'new_password': new_password,
            'new_password_confirm': new_password,
        }, format='json')
        self.assertEqual(response.status_code, 200, response.data)

    def test_card_login_requires_consent_before_opening_a_session(self):
        response = self.client.post('/api/auth/employee/login/', {
            'employee_number': self.card, 'password': self.password,
        }, format='json')
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('privacy_consent', response.data)
        self.assertEqual(self.client.get('/api/auth/me/').status_code, 403)
        self.user.refresh_from_db()
        self.assertIsNone(self.user.privacy_consent_at)

    def test_first_login_by_employee_username_points_to_card_login(self):
        response = self.client.post('/api/auth/login/', {
            'username': self.user.username, 'password': self.password,
        }, format='json')
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('Войдите по номеру карты', str(response.data))
        self.assertEqual(self.client.get('/api/auth/me/').status_code, 403)

    def test_login_by_username_rejects_employee_from_inactive_office(self):
        self.user.is_first_login = False
        self.user.save(update_fields=['is_first_login'])
        office = self.user.employee_profile.office
        office.is_active = False
        office.save(update_fields=['is_active'])

        response = self.client.post('/api/auth/login/', {
            'username': self.user.username, 'password': self.password,
        }, format='json')
        self.assertEqual(response.status_code, 400, response.data)

    def test_invalid_login_is_rejected(self):
        response = self.client.post(
            '/api/auth/employee/login/',
            {'employee_number': self.card, 'password': 'wrong-password'},
            format='json',
        )
        self.assertEqual(response.status_code, 400)

    def test_current_user_requires_authentication(self):
        response = self.client.get('/api/auth/me/')
        self.assertEqual(response.status_code, 403)

    def test_current_user_returns_logged_in_user(self):
        self.client.force_login(self.user)
        response = self.client.get('/api/auth/me/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['username'], 'auth_test_user')

    def test_password_confirmation_mismatch_is_rejected(self):
        self.client.force_login(self.user)
        response = self.client.post(
            '/api/auth/change-password/',
            {
                'current_password': self.password,
                'new_password': 'New-Strong-Password-2026!',
                'new_password_confirm': 'Different-Strong-Password-2026!',
            },
            format='json',
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn('new_password_confirm', response.data)

    def test_password_change_succeeds(self):
        self.client.force_login(self.user)
        new_password = 'New-Strong-Password-2026!'
        response = self.client.post(
            '/api/auth/change-password/',
            {
                'current_password': self.password,
                'new_password': new_password,
                'new_password_confirm': new_password,
                'privacy_consent': True,
            },
            format='json',
        )
        self.assertEqual(response.status_code, 200)

        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(new_password))
        self.assertFalse(self.user.is_first_login)
        self.assertIsNotNone(self.user.privacy_consent_at)
        self.assertEqual(self.user.privacy_consent_version, 'v1')

        self.client.post('/api/auth/logout/')
        login = self.client.post('/api/auth/employee/login/', {
            'employee_number': self.card, 'password': new_password,
        }, format='json')
        self.assertEqual(login.status_code, 400, login.data)
        self.assertIn('Войдите по логину', str(login.data))

        login = self.client.post('/api/auth/login/', {
            'username': self.user.username, 'password': new_password,
        }, format='json')
        self.assertEqual(login.status_code, 200, login.data)
        self.assertFalse(login.data['user']['requires_privacy_consent'])

    def test_first_login_employee_cannot_change_password_without_consent(self):
        self.client.force_login(self.user)
        response = self.client.post('/api/auth/change-password/', {
            'current_password': self.password,
            'new_password': 'New-Strong-Password-2026!',
            'new_password_confirm': 'New-Strong-Password-2026!',
            'privacy_consent': False,
        }, format='json')
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('privacy_consent', response.data)
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_first_login)
        self.assertTrue(self.user.check_password(self.password))
        self.assertIsNone(self.user.privacy_consent_at)

    def test_employee_with_permanent_password_does_not_need_consent_prompt(self):
        self.user.is_first_login = False
        self.user.save(update_fields=['is_first_login'])
        self.client.force_login(self.user)
        response = self.client.get('/api/auth/me/')
        self.assertFalse(response.data['requires_privacy_consent'])

    def test_kitchen_user_never_needs_employee_consent(self):
        self.user.role = User.Role.OPERATOR
        self.user.save(update_fields=['role'])
        self.client.force_login(self.user)
        response = self.client.post('/api/auth/change-password/', {
            'current_password': self.password,
            'new_password': 'New-Strong-Password-2026!',
            'new_password_confirm': 'New-Strong-Password-2026!',
        }, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.user.refresh_from_db()
        self.assertIsNone(self.user.privacy_consent_at)
        self.assertEqual(self.client.get('/privacy-consent/').status_code, 404)

    def test_policy_is_public_and_consent_document_is_private(self):
        self.assertContains(self.client.get('/privacy-policy/'), 'Политика обработки персональных данных')
        self.assertEqual(self.client.get('/privacy-consent/').status_code, 404)
        preview = self.client.get('/privacy-consent/?preview=1')
        self.assertContains(preview, '[ФИО сотрудника]')
        self.assertNotContains(preview, self.user.username)

        self.client.force_login(self.user)
        response = self.client.get('/privacy-consent/')
        self.assertContains(response, self.user.username)
        self.assertIn('no-store', response['Cache-Control'])

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
    def test_email_reset_uses_one_time_link_and_preserves_first_login_consent(self):
        base = '/api/auth/employee/password-reset/'
        response = self.client.post(base, {'employee_number': self.card}, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.user.email])
        link = next(line for line in mail.outbox[0].body.splitlines() if '#uid=' in line)
        params = {name: values[0] for name, values in parse_qs(urlsplit(link).fragment).items()}

        preview = self.client.post(f'{base}preview/', params, format='json')
        self.assertEqual(preview.status_code, 200, preview.data)
        self.assertIn(self.user.username, preview.data['consent_document'])

        password = 'New-Password-From-Email-47!'
        payload = {**params, 'new_password': password, 'new_password_confirm': password}
        missing_consent = self.client.post(f'{base}confirm/', payload, format='json')
        self.assertEqual(missing_consent.status_code, 400, missing_consent.data)
        self.assertIn('privacy_consent', missing_consent.data)

        reset = self.client.post(f'{base}confirm/', {**payload, 'privacy_consent': True}, format='json')
        self.assertEqual(reset.status_code, 200, reset.data)
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_first_login)
        self.assertIsNotNone(self.user.privacy_consent_at)
        self.assertTrue(self.user.check_password(password))
        self.assertEqual(self.client.post(f'{base}confirm/', payload, format='json').status_code, 400)

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
    def test_reset_request_does_not_disclose_cards_without_email(self):
        self.user.email = ''
        self.user.save(update_fields=['email'])
        base = '/api/auth/employee/password-reset/'
        no_email = self.client.post(base, {'employee_number': self.card}, format='json')
        unknown_card = self.client.post(base, {'employee_number': 'does-not-exist'}, format='json')
        self.assertEqual(no_email.status_code, 200, no_email.data)
        self.assertEqual(no_email.data, unknown_card.data)
        self.assertFalse(getattr(mail, 'outbox', []))

    def test_admin_can_issue_new_temporary_password_without_email(self):
        self.user.email = ''
        self.user.save(update_fields=['email'])
        admin = User.objects.create_user(username='password-admin', role=User.Role.SUPERADMIN, is_first_login=False)
        self.client.force_login(admin)

        temporary = 'Replacement-Temporary-Password-47!'
        response = self.client.post(f'/api/auth/users/{self.user.pk}/reset-password/', {
            'new_password': temporary,
        }, format='json')
        self.assertEqual(response.status_code, 200, response.data)

        employee_session = APIClient()
        login = employee_session.post('/api/auth/employee/login/', {
            'employee_number': self.card, 'password': temporary, 'privacy_consent': True,
        }, format='json')
        self.assertEqual(login.status_code, 200, login.data)
        self.assertTrue(login.data['user']['is_first_login'])

    def test_first_login_user_cannot_access_work_api(self):
        self.client.force_login(self.user)
        response = self.client.get('/api/orders/protected-test/')
        self.assertEqual(response.status_code, 403)

    def test_logout(self):
        self.client.force_login(self.user)
        response = self.client.post('/api/auth/logout/')
        self.assertEqual(response.status_code, 200)

        response = self.client.get('/api/auth/me/')
        self.assertEqual(response.status_code, 403)

    def test_csrf_endpoint_sets_cookie(self):
        response = self.client.get('/api/auth/csrf/')
        self.assertEqual(response.status_code, 200)
        self.assertIn('csrftoken', response.cookies)

    def test_authenticated_password_change_requires_csrf(self):
        client = APIClient(enforce_csrf_checks=True)
        client.get('/api/auth/csrf/')
        client.force_login(self.user)

        new_password = 'New-Strong-Password-2026!'
        payload = {
            'current_password': self.password,
            'new_password': new_password,
            'new_password_confirm': new_password,
            'privacy_consent': True,
        }

        response = client.post(
            '/api/auth/change-password/',
            payload,
            format='json',
        )
        self.assertEqual(response.status_code, 403)

        csrf_token = client.cookies['csrftoken'].value
        response = client.post(
            '/api/auth/change-password/',
            payload,
            format='json',
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(response.status_code, 200)


class AuditFiltersTests(TestCase):
    def test_combines_actor_role_action_and_moscow_date(self):
        from datetime import datetime, timezone
        from accounts.models import AuditEvent

        admin = User.objects.create_user(username='audit-admin', role='superadmin')
        client = APIClient()
        client.force_authenticate(user=admin)
        for actor, day in (('ivan', 4), ('ivan', 5), ('anna', 5)):
            event = AuditEvent.objects.create(
                actor=actor, role='employee', action='notification-mark-read', method='POST', path='/api/notifications/1/read/',
            )
            AuditEvent.objects.filter(pk=event.pk).update(occurred_at=datetime(2026, 12, day, 21, 30, tzinfo=timezone.utc))
        response = client.get('/api/auth/audit/', {
            'actor': 'ivan', 'role': 'employee', 'action': 'Уведомление отмечено прочитанным',
            'date_from': '2026-12-06', 'date_to': '2026-12-06',
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data['items']), 1)
        self.assertEqual(response.data['items'][0]['actor'], 'ivan')
        self.assertEqual(response.data['items'][0]['action'], 'Уведомление отмечено прочитанным')
