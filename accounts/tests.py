from django.test import TestCase
from rest_framework.test import APIClient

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

    def test_login_returns_user(self):
        response = self.client.post(
            '/api/auth/login/',
            {'username': 'auth_test_user', 'password': self.password},
            format='json',
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['user']['username'], 'auth_test_user')
        self.assertTrue(response.data['user']['is_first_login'])

    def test_invalid_login_is_rejected(self):
        response = self.client.post(
            '/api/auth/login/',
            {'username': 'auth_test_user', 'password': 'wrong-password'},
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
            },
            format='json',
        )
        self.assertEqual(response.status_code, 200)

        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(new_password))
        self.assertFalse(self.user.is_first_login)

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
