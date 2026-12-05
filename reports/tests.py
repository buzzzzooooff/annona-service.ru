from datetime import date
from decimal import Decimal

from django.urls import reverse
from django.utils import timezone

from openpyxl import load_workbook
from io import BytesIO
import re

from organizations.models import Organization, Office, Kitchen
from menus.models import Menu
from orders.models import Order
from deliveries.models import Delivery, DeliveryPackage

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


    def create_report_fixture(self):
        organization = Organization.objects.create(
            name='=1+1',
        )
        office = Office.objects.create(
            organization=organization,
            name='Тестовый офис',
            city='Москва',
            address='Тестовый адрес',
        )
        kitchen = Kitchen.objects.create(
            name='Тестовая кухня',
            city='Москва',
            address='Тестовый адрес кухни',
        )
        kitchen.organizations.add(organization)

        employee = User.objects.create_user(
            username='report_fixture_employee',
            password='TestPassword123!',
            role='employee',
        )

        menu = Menu.objects.create(
            organization=organization,
            date=date(2026, 11, 20),
            title='Тестовое меню',
            is_published=True,
        )

        active_order = Order.objects.create(
            employee=employee,
            organization=organization,
            office=office,
            menu=menu,
            order_date=date(2026, 11, 20),
            status=Order.Status.ACCEPTED,
            total_amount=Decimal('100.00'),
        )

        cancelled_employee = User.objects.create_user(
            username='report_cancelled_employee',
            password='TestPassword123!',
            role='employee',
        )

        cancelled_order = Order.objects.create(
            employee=cancelled_employee,
            organization=organization,
            office=office,
            menu=menu,
            order_date=date(2026, 11, 20),
            status=Order.Status.CANCELLED,
            total_amount=Decimal('200.00'),
        )

        delivery = Delivery.objects.create(
            kitchen=kitchen,
            organization=organization,
            office=office,
            delivery_date=date(2026, 11, 20),
            planned_arrival=timezone.now(),
            status=Delivery.Status.DELAYED,
            package_count=1,
        )

        DeliveryPackage.objects.create(
            delivery=delivery,
            order=active_order,
            package_number=1,
        )

        return organization, office, kitchen, active_order, cancelled_order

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


    def test_report_aggregates_real_orders_and_deliveries(self):
        self.create_report_fixture()
        self.client.force_authenticate(user=self.superadmin)

        response = self.client.get(
            reverse('report-overview'),
            {
                'date_from': '2026-11-01',
                'date_to': '2026-11-30',
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        summary = response.data['summary']
        self.assertEqual(summary['orders_count'], 2)
        self.assertEqual(summary['active_orders_count'], 1)
        self.assertEqual(summary['cancelled_orders_count'], 1)
        self.assertEqual(summary['all_orders_amount'], '300.00')
        self.assertEqual(summary['active_orders_amount'], '100.00')
        self.assertEqual(summary['cancelled_orders_amount'], '200.00')
        self.assertEqual(summary['deliveries_count'], 1)
        self.assertEqual(summary['delayed_deliveries_count'], 1)

    def test_kitchen_filter_returns_only_orders_attached_to_its_deliveries(self):
        _, _, kitchen, _, _ = self.create_report_fixture()
        self.client.force_authenticate(user=self.superadmin)

        response = self.client.get(
            reverse('report-orders'),
            {
                'date_from': '2026-11-01',
                'date_to': '2026-11-30',
                'kitchen_id': kitchen.pk,
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['summary']['orders_count'], 1)
        self.assertEqual(
            response.data['orders'][0]['status'],
            Order.Status.ACCEPTED,
        )

    def test_excel_user_strings_are_stored_as_text_not_formulas(self):
        self.create_report_fixture()
        self.client.force_authenticate(user=self.superadmin)

        response = self.client.get(
            reverse('report-excel'),
            {
                'date_from': '2026-11-01',
                'date_to': '2026-11-30',
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        workbook = load_workbook(
            BytesIO(response.content),
            data_only=False,
        )
        organization_cell = workbook['Заказы']['D2']

        self.assertEqual(organization_cell.value, '=1+1')
        self.assertEqual(organization_cell.data_type, 's')

    def test_compact_date_format_is_rejected(self):
        self.client.force_authenticate(user=self.superadmin)

        response = self.client.get(
            reverse('report-overview'),
            {
                'date_from': '20261101',
                'date_to': '2026-11-30',
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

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

    def test_pdf_export_supports_multiple_pages(self):
        _, office, _, active_order, _ = self.create_report_fixture()
        self.client.force_authenticate(user=self.superadmin)

        for index in range(70):
            employee = User.objects.create_user(
                username=f'pdf_page_employee_{index}',
                password='TestPassword123!',
                role='employee',
            )
            Order.objects.create(
                employee=employee,
                organization=active_order.organization,
                office=office,
                menu=active_order.menu,
                order_date=active_order.order_date,
                status=Order.Status.ACCEPTED,
                total_amount=Decimal('100.00'),
            )

        response = self.client.get(
            reverse('report-pdf'),
            {
                'date_from': '2026-11-01',
                'date_to': '2026-11-30',
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.content.startswith(b'%PDF'))

        page_count = len(re.findall(rb'/Type\s*/Page\b', response.content))
        self.assertGreater(
            page_count,
            1,
            'PDF должен корректно разбивать большую таблицу на несколько страниц',
        )


    def test_delivery_later_than_original_time_counts_as_delayed(self):
        from datetime import timedelta
        from deliveries.services import update_delivery_planned_arrival

        _, office, _, _, _ = self.create_report_fixture()
        delivery = Delivery.objects.get(office=office)
        delivery.status = Delivery.Status.PLANNED
        delivery.save(update_fields=['status'])
        original = delivery.planned_arrival
        self.client.force_authenticate(user=self.superadmin)
        period = {'date_from': '2026-11-20', 'date_to': '2026-11-20'}

        for hours, delayed in ((2, 1), (-1, 0), (0, 0)):
            with self.subTest(hours=hours):
                update_delivery_planned_arrival(delivery, original + timedelta(hours=hours))
                response = self.client.get(reverse('report-overview'), period)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.data['summary']['delayed_deliveries_count'], delayed)
                self.assertEqual(response.data['kitchens'][0]['delayed_count'], delayed)
                self.assertEqual(response.data['deliveries'][0]['is_delayed'], bool(delayed))
