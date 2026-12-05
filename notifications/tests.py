
from django.contrib.auth import get_user_model
from django.utils import timezone

from rest_framework import status
from rest_framework.test import APITestCase

from deliveries.models import Delivery
from notifications.models import Notification
from organizations.models import Organization, Office, Kitchen


User = get_user_model()


class NotificationModelTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='employee1',
            password='testpassword123',
        )

        self.other_user = User.objects.create_user(
            username='employee2',
            password='testpassword123',
        )

        self.organization = Organization.objects.create(
            name='Тестовая организация',
            legal_name='ООО Тест',
            inn='1234567890',
        )

        self.office = Office.objects.create(
            organization=self.organization,
            name='Тестовый офис',
            city='Москва',
            address='Тестовый адрес',
        )

        self.kitchen = Kitchen.objects.create(
            name='Тестовая кухня',
            city='Москва',
            address='Тестовый адрес',
        )
        self.kitchen.organizations.add(self.organization)

        self.delivery = Delivery.objects.create(
            kitchen=self.kitchen,
            organization=self.organization,
            office=self.office,
            delivery_date=timezone.localdate(),
            planned_arrival=timezone.now(),
            courier_name='Тестовый курьер',
            courier_phone='+79990000000',
        )

    def create_notification(self, user=None):
        return Notification.objects.create(
            user=user or self.user,
            delivery=self.delivery,
            notification_type='delivery_delayed',
            title='Задержка доставки',
            message='Доставка задерживается',
        )

    def test_notification_creation(self):
        notification = self.create_notification()

        self.assertEqual(notification.user, self.user)
        self.assertEqual(notification.delivery, self.delivery)

    def test_notification_can_be_marked_as_read(self):
        notification = self.create_notification()
        notification.read_at = timezone.now()
        notification.save()

        self.assertIsNotNone(notification.read_at)

    def test_duplicate_notification_is_forbidden(self):
        self.create_notification()

        with self.assertRaises(Exception):
            self.create_notification()

    def test_api_returns_only_current_user_notifications(self):
        own_notification = self.create_notification()
        self.create_notification(user=self.other_user)

        self.client.force_authenticate(user=self.user)

        response = self.client.get('/api/notifications/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['id'], own_notification.id)

    def test_api_returns_unread_count_for_current_user(self):
        self.create_notification()
        self.create_notification(user=self.other_user)

        self.client.force_authenticate(user=self.user)

        response = self.client.get('/api/notifications/unread-count/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['unread_count'], 1)

    def test_user_cannot_mark_another_users_notification_as_read(self):
        foreign_notification = self.create_notification(
            user=self.other_user
        )

        self.client.force_authenticate(user=self.user)

        response = self.client.post(
            f'/api/notifications/{foreign_notification.id}/read/'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

        foreign_notification.refresh_from_db()
        self.assertIsNone(foreign_notification.read_at)

    def test_user_can_mark_own_notification_as_read(self):
        notification = self.create_notification()

        self.client.force_authenticate(user=self.user)

        response = self.client.post(
            f'/api/notifications/{notification.id}/read/'
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        notification.refresh_from_db()
        self.assertIsNotNone(notification.read_at)

    def test_mark_all_read_affects_only_current_user(self):
        own_notification = self.create_notification()
        foreign_notification = self.create_notification(
            user=self.other_user
        )

        self.client.force_authenticate(user=self.user)

        response = self.client.post(
            '/api/notifications/mark-all-read/'
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['updated_count'], 1)

        own_notification.refresh_from_db()
        foreign_notification.refresh_from_db()

        self.assertIsNotNone(own_notification.read_at)
        self.assertIsNone(foreign_notification.read_at)

    def test_unauthenticated_user_cannot_access_notifications(self):
        response = self.client.get('/api/notifications/')

        self.assertIn(response.status_code, (401, 403))

    def test_marking_notification_as_read_twice_is_idempotent(self):
        notification = self.create_notification()
        self.client.force_authenticate(user=self.user)

        first_response = self.client.post(
            f'/api/notifications/{notification.id}/read/'
        )
        notification.refresh_from_db()
        original_read_at = notification.read_at

        second_response = self.client.post(
            f'/api/notifications/{notification.id}/read/'
        )
        notification.refresh_from_db()

        self.assertEqual(first_response.status_code, status.HTTP_200_OK)
        self.assertEqual(second_response.status_code, status.HTTP_200_OK)
        self.assertEqual(notification.read_at, original_read_at)

    def test_mark_all_read_returns_zero_when_nothing_is_unread(self):
        notification = self.create_notification()
        notification.read_at = timezone.now()
        notification.save(update_fields=['read_at'])

        self.client.force_authenticate(user=self.user)

        response = self.client.post('/api/notifications/mark-all-read/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['updated_count'], 0)

    def test_previous_office_day_is_hidden_at_local_midnight(self):
        from datetime import datetime, timezone as utc
        from unittest.mock import patch
        from employees.models import EmployeeProfile

        self.office.timezone = 'Europe/Moscow'
        self.office.save(update_fields=['timezone'])
        EmployeeProfile.objects.create(user=self.user, office=self.office, organization=self.organization)
        old = self.create_notification()
        now = datetime(2026, 12, 4, 21, 2, tzinfo=utc.utc)
        Notification.objects.filter(pk=old.pk).update(created_at=now.replace(minute=59, hour=20))
        today = Notification.objects.create(user=self.user, notification_type=Notification.Type.ORDER_ACCEPTED,
                                            title='Заказ принят', message='Сегодня')
        Notification.objects.filter(pk=today.pk).update(created_at=now.replace(minute=1))
        self.client.force_authenticate(user=self.user)
        with patch('notifications.views.timezone.now', return_value=now):
            self.assertEqual([row['id'] for row in self.client.get('/api/notifications/').data], [today.pk])
            self.assertEqual(self.client.get('/api/notifications/unread-count/').data['unread_count'], 1)
            self.assertEqual(self.client.post('/api/notifications/mark-all-read/').data['updated_count'], 1)
        self.assertIsNone(Notification.objects.get(pk=old.pk).read_at)
