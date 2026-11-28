
from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from rest_framework import status
from rest_framework.test import APITestCase

from organizations.models import Organization, Office, Kitchen
from employees.models import EmployeeProfile, KitchenOperatorProfile
from feedback.models import Feedback
from feedback.services import create_feedback, change_feedback_status


User = get_user_model()


class FeedbackAPITests(APITestCase):
    def setUp(self):
        self.organization = Organization.objects.create(
            name='Тестовая организация',
            legal_name='ООО Тестовая организация',
            inn='1234567890',
        )

        self.office = Office.objects.create(
            organization=self.organization,
            name='Главный офис',
            city='Москва',
            address='Тестовая улица, 1',
        )

        self.kitchen = Kitchen.objects.create(
            name='Основная кухня',
            city='Москва',
            address='Тестовый адрес, 2',
        )
        self.kitchen.organizations.add(self.organization)

        self.employee1 = User.objects.create_user(
            username='employee1',
            password='test-password-123',
            role='employee',
        )
        EmployeeProfile.objects.create(
            user=self.employee1,
            organization=self.organization,
            office=self.office,
            employee_number='EMP001',
            phone='+79990000001',
        )

        self.employee2 = User.objects.create_user(
            username='employee2',
            password='test-password-123',
            role='employee',
        )
        EmployeeProfile.objects.create(
            user=self.employee2,
            organization=self.organization,
            office=self.office,
            employee_number='EMP002',
            phone='+79990000002',
        )

        self.operator1 = User.objects.create_user(
            username='operator1',
            password='test-password-123',
            role='operator',
        )
        KitchenOperatorProfile.objects.create(
            user=self.operator1,
            kitchen=self.kitchen,
            phone='+79990000003',
        )

        self.operator2 = User.objects.create_user(
            username='operator2',
            password='test-password-123',
            role='operator',
        )
        KitchenOperatorProfile.objects.create(
            user=self.operator2,
            kitchen=self.kitchen,
            phone='+79990000004',
        )

        self.feedback = create_feedback(
            employee=self.employee1,
            feedback_type='complaint',
            subject='Проблема с заказом',
            message='В заказе отсутствовал один продукт.',
        )

    def create_other_organization(self):
        organization = Organization.objects.create(
            name='Другая организация',
            legal_name='ООО Другая организация',
            inn='9876543210',
        )

        office = Office.objects.create(
            organization=organization,
            name='Другой офис',
            city='Санкт-Петербург',
            address='Другая улица, 10',
        )

        kitchen = Kitchen.objects.create(
            name='Другая кухня',
            city='Санкт-Петербург',
            address='Другой адрес, 20',
        )
        kitchen.organizations.add(organization)

        return organization, office, kitchen

    def create_foreign_feedback(self):
        organization, office, kitchen = self.create_other_organization()

        employee = User.objects.create_user(
            username='foreign_employee',
            password='test-password-123',
            role='employee',
        )
        EmployeeProfile.objects.create(
            user=employee,
            organization=organization,
            office=office,
            employee_number='FOREIGN001',
            phone='+79990000005',
        )

        return create_feedback(
            employee=employee,
            feedback_type='complaint',
            subject='Обращение другой организации',
            message='Это обращение не должно быть доступно чужой кухне.',
        )

    @staticmethod
    def create_test_image():
        image = Image.new('RGB', (100, 100), color='red')
        buffer = BytesIO()
        image.save(buffer, format='JPEG')
        buffer.seek(0)

        return SimpleUploadedFile(
            'test.jpg',
            buffer.read(),
            content_type='image/jpeg',
        )

    def test_employee_can_create_feedback(self):
        self.client.force_authenticate(user=self.employee1)

        response = self.client.post(
            '/api/feedback/',
            {
                'feedback_type': 'complaint',
                'subject': 'Новое обращение',
                'message': 'Описание проблемы.',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_employee_sees_only_own_feedback(self):
        create_feedback(
            employee=self.employee2,
            feedback_type='suggestion',
            subject='Предложение',
            message='Предложение второго сотрудника.',
        )

        self.client.force_authenticate(user=self.employee1)

        response = self.client.get('/api/feedback/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['id'], self.feedback.id)

    def test_employee_cannot_view_another_employee_feedback(self):
        other_feedback = create_feedback(
            employee=self.employee2,
            feedback_type='complaint',
            subject='Чужое обращение',
            message='Это обращение другого сотрудника.',
        )

        self.client.force_authenticate(user=self.employee1)

        response = self.client.get(
            f'/api/feedback/{other_feedback.id}/'
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_employee_cannot_add_internal_comment(self):
        self.client.force_authenticate(user=self.employee1)

        response = self.client.post(
            f'/api/feedback/{self.feedback.id}/comments/',
            {
                'message': 'Внутренний комментарий.',
                'is_internal': True,
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_employee_can_add_public_comment_with_string_false(self):
        self.client.force_authenticate(user=self.employee1)

        response = self.client.post(
            f'/api/feedback/{self.feedback.id}/comments/',
            {
                'message': 'Обычный комментарий.',
                'is_internal': 'false',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertFalse(response.data['is_internal'])

    def test_invalid_internal_flag_is_rejected(self):
        self.client.force_authenticate(user=self.employee1)

        response = self.client.post(
            f'/api/feedback/{self.feedback.id}/comments/',
            {
                'message': 'Комментарий.',
                'is_internal': 'not-a-boolean',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.feedback.comments.count(), 0)

    def test_status_change_uses_fresh_feedback_state(self):
        self.client.force_authenticate(user=self.operator1)

        stale_feedback = Feedback.objects.get(pk=self.feedback.pk)
        Feedback.objects.filter(pk=self.feedback.pk).update(
            status=Feedback.Status.IN_PROGRESS
        )

        updated = change_feedback_status(
            user=self.operator1,
            feedback=stale_feedback,
            new_status=Feedback.Status.WAITING,
            comment='Ожидаем ответ.',
        )

        self.assertEqual(updated.status, Feedback.Status.WAITING)

        history = list(
            self.feedback.status_history.order_by('created_at')
            .values_list('old_status', 'new_status')
        )
        self.assertEqual(
            history[-1],
            (Feedback.Status.IN_PROGRESS, Feedback.Status.WAITING),
        )

    def test_employee_cannot_change_feedback_status(self):
        self.client.force_authenticate(user=self.employee1)

        response = self.client.post(
            f'/api/feedback/{self.feedback.id}/status/',
            {
                'status': 'in_progress',
                'comment': 'Начали работу.',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_operator_can_change_feedback_status(self):
        self.client.force_authenticate(user=self.operator1)

        response = self.client.post(
            f'/api/feedback/{self.feedback.id}/status/',
            {
                'status': 'in_progress',
                'comment': 'Начали проверку.',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.feedback.refresh_from_db()
        self.assertEqual(self.feedback.status, 'in_progress')

    def test_employee_can_see_public_status_history_comment(self):
        self.client.force_authenticate(user=self.operator1)

        change_response = self.client.post(
            f'/api/feedback/{self.feedback.id}/status/',
            {
                'status': 'in_progress',
                'comment': 'Обращение принято в работу.',
            },
            format='json',
        )
        self.assertEqual(change_response.status_code, status.HTTP_200_OK)

        self.client.force_authenticate(user=self.employee1)

        response = self.client.get(
            f'/api/feedback/{self.feedback.id}/'
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(
            any(
                item['comment'] == 'Обращение принято в работу.'
                for item in response.data['status_history']
            )
        )

    def test_operator_can_assign_another_operator(self):
        self.client.force_authenticate(user=self.operator1)

        response = self.client.post(
            f'/api/feedback/{self.feedback.id}/assign/',
            {
                'operator_id': self.operator2.id,
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.feedback.refresh_from_db()
        self.assertEqual(
            self.feedback.assigned_operator_id,
            self.operator2.id,
        )

    def test_employee_does_not_see_internal_comments(self):
        self.client.force_authenticate(user=self.operator1)

        self.client.post(
            f'/api/feedback/{self.feedback.id}/comments/',
            {
                'message': 'Внутренняя заметка оператора.',
                'is_internal': True,
            },
            format='json',
        )

        self.client.force_authenticate(user=self.employee1)

        response = self.client.get(
            f'/api/feedback/{self.feedback.id}/'
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['comments']), 0)

    def test_operator_can_see_internal_comments(self):
        self.client.force_authenticate(user=self.operator1)

        self.client.post(
            f'/api/feedback/{self.feedback.id}/comments/',
            {
                'message': 'Внутренняя заметка оператора.',
                'is_internal': True,
            },
            format='json',
        )

        response = self.client.get(
            f'/api/feedback/{self.feedback.id}/'
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['comments']), 1)
        self.assertTrue(response.data['comments'][0]['is_internal'])

    def test_operator_sees_only_feedback_from_served_organizations(self):
        foreign_feedback = self.create_foreign_feedback()

        self.client.force_authenticate(user=self.operator1)

        response = self.client.get('/api/feedback/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        visible_ids = [item['id'] for item in response.data]

        self.assertIn(self.feedback.id, visible_ids)
        self.assertNotIn(foreign_feedback.id, visible_ids)

    def test_operator_cannot_view_feedback_from_unserved_organization(self):
        foreign_feedback = self.create_foreign_feedback()

        self.client.force_authenticate(user=self.operator1)

        response = self.client.get(
            f'/api/feedback/{foreign_feedback.id}/'
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_operator_cannot_assign_operator_from_another_kitchen(self):
        organization, office, kitchen = self.create_other_organization()

        foreign_operator = User.objects.create_user(
            username='foreign_operator',
            password='test-password-123',
            role='operator',
        )
        KitchenOperatorProfile.objects.create(
            user=foreign_operator,
            kitchen=kitchen,
            phone='+79990000006',
        )

        self.client.force_authenticate(user=self.operator1)

        response = self.client.post(
            f'/api/feedback/{self.feedback.id}/assign/',
            {
                'operator_id': foreign_operator.id,
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        self.feedback.refresh_from_db()
        self.assertIsNone(self.feedback.assigned_operator_id)

    def test_invalid_status_transition_is_rejected(self):
        self.client.force_authenticate(user=self.operator1)

        response = self.client.post(
            f'/api/feedback/{self.feedback.id}/status/',
            {
                'status': 'waiting',
                'comment': 'Попытка пропустить этап.',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        self.feedback.refresh_from_db()
        self.assertEqual(self.feedback.status, 'new')

    def _upload_feedback_image_and_get_url(self):
        self.client.force_authenticate(user=self.employee1)

        response = self.client.post(
            f'/api/feedback/{self.feedback.id}/attachments/',
            {'file': self.create_test_image()},
            format='multipart',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        return response.data['file']

    def test_feedback_attachment_is_available_to_owner(self):
        file_url = self._upload_feedback_image_and_get_url()

        self.client.force_authenticate(user=self.employee1)
        response = self.client.get(file_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response['Content-Type'], 'image/jpeg')
        self.assertEqual(response['X-Content-Type-Options'], 'nosniff')

    def test_feedback_attachment_is_hidden_from_another_employee(self):
        file_url = self._upload_feedback_image_and_get_url()

        self.client.force_authenticate(user=self.employee2)
        response = self.client.get(file_url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_feedback_attachment_is_available_to_serving_operator(self):
        file_url = self._upload_feedback_image_and_get_url()

        self.client.force_authenticate(user=self.operator1)
        response = self.client.get(file_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response['Content-Type'], 'image/jpeg')

    def test_employee_can_upload_valid_image(self):
        self.client.force_authenticate(user=self.employee1)

        response = self.client.post(
            f'/api/feedback/{self.feedback.id}/attachments/',
            {
                'file': self.create_test_image(),
            },
            format='multipart',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_employee_cannot_upload_fake_image(self):
        self.client.force_authenticate(user=self.employee1)

        fake_file = SimpleUploadedFile(
            'fake.jpg',
            b'This is not an image.',
            content_type='image/jpeg',
        )

        response = self.client.post(
            f'/api/feedback/{self.feedback.id}/attachments/',
            {
                'file': fake_file,
            },
            format='multipart',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_employee_cannot_upload_image_larger_than_5mb(self):
        self.client.force_authenticate(user=self.employee1)

        large_file = SimpleUploadedFile(
            'large.jpg',
            b'x' * (5 * 1024 * 1024 + 1),
            content_type='image/jpeg',
        )

        response = self.client.post(
            f'/api/feedback/{self.feedback.id}/attachments/',
            {
                'file': large_file,
            },
            format='multipart',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
