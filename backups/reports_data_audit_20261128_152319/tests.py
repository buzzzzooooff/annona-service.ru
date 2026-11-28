from django.urls import reverse

from rest_framework import status
from rest_framework.test import APITestCase, APIClient

from accounts.models import User


class ReportsAPITests(APITestCase):
    def setUp(self):
        self.superadmin = User.objects.create_user(
            username='reports_admin',
            password='TestPassword123!',
            role='superadmin',
        )

        self.employee = User.objects.create_user(
            username='reports_employee',
            password='TestPassword123!',
            role='employee',
        )

        self.operator = User.objects.create_user(
            username='reports_operator',
            password='TestPassword123!',
            role='operator',
        )

        self.client = APIClient()

    def test_superadmin_can_open_overview(self):
        self.client.force_authenticate(user=self.superadmin)

        response = self.client.get(
            reverse('report-overview')
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('summary', response.data)
        self.assertIn('orders', response.data)
        self.assertIn('deliveries', response.data)

    def test_employee_cannot_open_reports(self):
        self.client.force_authenticate(user=self.employee)

        response = self.client.get(
            reverse('report-overview')
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_operator_cannot_open_reports(self):
        self.client.force_authenticate(user=self.operator)

        response = self.client.get(
            reverse('report-overview')
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_anonymous_user_cannot_open_reports(self):
        response = self.client.get(
            reverse('report-overview')
        )

        self.assertIn(
            response.status_code,
            (
                status.HTTP_401_UNAUTHORIZED,
                status.HTTP_403_FORBIDDEN,
            ),
        )

    def test_invalid_date_range_returns_400(self):
        self.client.force_authenticate(user=self.superadmin)

        response = self.client.get(
            reverse('report-overview'),
            {
                'date_from': '2026-11-20',
                'date_to': '2026-11-01',
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_invalid_date_format_returns_400(self):
        self.client.force_authenticate(user=self.superadmin)

        response = self.client.get(
            reverse('report-overview'),
            {
                'date_from': '20.11.2026',
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_orders_endpoint_is_available_to_superadmin(self):
        self.client.force_authenticate(user=self.superadmin)

        response = self.client.get(
            reverse('report-orders')
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('orders', response.data)

    def test_deliveries_endpoint_is_available_to_superadmin(self):
        self.client.force_authenticate(user=self.superadmin)

        response = self.client.get(
            reverse('report-deliveries')
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('deliveries', response.data)



    def test_report_period_over_366_days_is_rejected(self):
        self.client.force_authenticate(user=self.superadmin)

        response = self.client.get(
            reverse('report-overview'),
            {
                'date_from': '2025-11-01',
                'date_to': '2026-11-03',
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertIn('date_to', response.data)

    def test_report_period_of_exactly_366_days_is_allowed(self):
        self.client.force_authenticate(user=self.superadmin)

        response = self.client.get(
            reverse('report-overview'),
            {
                'date_from': '2025-11-01',
                'date_to': '2026-11-02',
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_excel_export(self):
        self.client.force_authenticate(user=self.superadmin)

        response = self.client.get(
            reverse('report-excel')
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response['Content-Type'],
            'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )
        self.assertTrue(response.content.startswith(b'PK'))

    def test_pdf_export(self):
        self.client.force_authenticate(user=self.superadmin)

        response = self.client.get(
            reverse('report-pdf')
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response['Content-Type'],
            'application/pdf',
        )
        self.assertTrue(response.content.startswith(b'%PDF'))