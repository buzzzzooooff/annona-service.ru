from datetime import time

from django.test import TestCase

from organizations.models import Organization, Office
from schedules.serializers import (
    OfficeScheduleSerializer,
    ScheduleExceptionSerializer,
)


class ScheduleSerializerValidationTests(TestCase):
    def setUp(self):
        self.organization = Organization.objects.create(
            name='Тестовая организация',
        )
        self.office = Office.objects.create(
            organization=self.organization,
            name='Тестовый офис',
            city='Москва',
            address='Тестовый адрес',
        )

    def test_weekly_schedule_rejects_close_before_open(self):
        serializer = OfficeScheduleSerializer(data={
            'office': self.office.pk,
            'weekday': 0,
            'is_working_day': True,
            'order_open_time': '11:00:00',
            'order_close_time': '10:00:00',
            'planned_delivery_time': '12:00:00',
        })
        self.assertFalse(serializer.is_valid())
        self.assertIn('order_close_time', serializer.errors)

    def test_weekly_schedule_rejects_delivery_before_close(self):
        serializer = OfficeScheduleSerializer(data={
            'office': self.office.pk,
            'weekday': 0,
            'is_working_day': True,
            'order_open_time': '08:00:00',
            'order_close_time': '12:00:00',
            'planned_delivery_time': '11:00:00',
        })
        self.assertFalse(serializer.is_valid())
        self.assertIn('planned_delivery_time', serializer.errors)

    def test_working_exception_requires_all_times(self):
        serializer = ScheduleExceptionSerializer(data={
            'office': self.office.pk,
            'date': '2026-12-01',
            'exception_type': 'special',
            'is_working_day': True,
            'order_open_time': '08:00:00',
            'order_close_time': None,
            'planned_delivery_time': None,
            'comment': 'Особый рабочий день',
        })
        self.assertFalse(serializer.is_valid())

    def test_working_exception_rejects_invalid_time_order(self):
        serializer = ScheduleExceptionSerializer(data={
            'office': self.office.pk,
            'date': '2026-12-01',
            'exception_type': 'special',
            'is_working_day': True,
            'order_open_time': '10:00:00',
            'order_close_time': '09:00:00',
            'planned_delivery_time': '12:00:00',
            'comment': '',
        })
        self.assertFalse(serializer.is_valid())
        self.assertIn('order_close_time', serializer.errors)

    def test_day_off_exception_can_have_no_times(self):
        serializer = ScheduleExceptionSerializer(data={
            'office': self.office.pk,
            'date': '2026-12-02',
            'exception_type': 'day_off',
            'is_working_day': False,
            'order_open_time': None,
            'order_close_time': None,
            'planned_delivery_time': None,
            'comment': 'Выходной',
        })
        self.assertTrue(serializer.is_valid(), serializer.errors)
