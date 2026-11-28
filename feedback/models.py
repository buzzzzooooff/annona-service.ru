
from django.conf import settings
from django.core.validators import FileExtensionValidator
from django.db import models


class Feedback(models.Model):

    class FeedbackType(models.TextChoices):
        COMPLAINT = 'complaint', 'Жалоба'
        SUGGESTION = 'suggestion', 'Предложение'
        QUESTION = 'question', 'Вопрос'

    class Status(models.TextChoices):
        NEW = 'new', 'Новое'
        IN_PROGRESS = 'in_progress', 'В работе'
        WAITING = 'waiting', 'Ожидает ответа'
        RESOLVED = 'resolved', 'Решено'
        CLOSED = 'closed', 'Закрыто'

    employee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='feedback_requests',
    )

    organization = models.ForeignKey(
        'organizations.Organization',
        on_delete=models.PROTECT,
        related_name='feedback_requests',
    )

    office = models.ForeignKey(
        'organizations.Office',
        on_delete=models.PROTECT,
        related_name='feedback_requests',
    )

    feedback_type = models.CharField(
        max_length=20,
        choices=FeedbackType.choices,
    )

    subject = models.CharField(max_length=200)

    message = models.TextField()

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.NEW,
    )

    assigned_operator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_feedback_requests',
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    resolved_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['organization', 'status']),
            models.Index(fields=['employee', 'created_at']),
        ]

    def __str__(self):
        return f'{self.subject} — {self.get_status_display()}'


class FeedbackComment(models.Model):

    feedback = models.ForeignKey(
        Feedback,
        on_delete=models.CASCADE,
        related_name='comments',
    )

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='feedback_comments',
    )

    message = models.TextField()

    is_internal = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f'Комментарий к обращению #{self.feedback_id}'


class FeedbackAttachment(models.Model):

    feedback = models.ForeignKey(
        Feedback,
        on_delete=models.CASCADE,
        related_name='attachments',
    )

    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='feedback_attachments',
    )

    file = models.ImageField(
        upload_to='feedback/%Y/%m/%d/',
        validators=[
            FileExtensionValidator(
                allowed_extensions=['jpg', 'jpeg', 'png', 'webp'],
            ),
        ],
    )

    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'Файл обращения #{self.feedback_id}'


class FeedbackStatusHistory(models.Model):

    feedback = models.ForeignKey(
        Feedback,
        on_delete=models.CASCADE,
        related_name='status_history',
    )

    old_status = models.CharField(
        max_length=20,
        choices=Feedback.Status.choices,
        blank=True,
    )

    new_status = models.CharField(
        max_length=20,
        choices=Feedback.Status.choices,
    )

    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='feedback_status_changes',
    )

    comment = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f'Обращение #{self.feedback_id}: {self.old_status} → {self.new_status}'
