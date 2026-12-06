
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        EMPLOYEE = 'employee', 'Сотрудник'
        OPERATOR = 'operator', 'Оператор кухни'
        MANAGER = 'manager', 'Заведующий кухней'
        SUPERADMIN = 'superadmin', 'Главный администратор'

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.EMPLOYEE,
        verbose_name='Роль пользователя',
    )

    is_first_login = models.BooleanField(
        default=True,
        verbose_name='Первый вход',
    )

    temporary_password_ciphertext = models.TextField(blank=True, editable=False)

    privacy_consent_at = models.DateTimeField(
        null=True, blank=True, editable=False, verbose_name='Дата согласия на обработку персональных данных',
    )
    privacy_consent_version = models.CharField(
        max_length=32, blank=True, editable=False, verbose_name='Редакция согласия',
    )

    @property
    def requires_privacy_consent(self):
        return (
            self.role == self.Role.EMPLOYEE
            and self.is_first_login
            and self.privacy_consent_at is None
        )

    def save(self, *args, **kwargs):
        if self.is_superuser:
            self.role = self.Role.SUPERADMIN
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.username} ({self.get_role_display()})'


class AuditEvent(models.Model):
    occurred_at = models.DateTimeField(auto_now_add=True, db_index=True)
    actor = models.CharField(max_length=150)
    role = models.CharField(max_length=20)
    action = models.CharField(max_length=100)
    method = models.CharField(max_length=8)
    path = models.CharField(max_length=255)
    details = models.JSONField(default=dict)
    search_text = models.TextField(blank=True, editable=False)

    class Meta:
        ordering = ['-occurred_at', '-pk']
