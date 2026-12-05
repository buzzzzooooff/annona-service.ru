from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class EmployeeProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='employee_profile',
        verbose_name='Пользователь'
    )

    organization = models.ForeignKey(
        'organizations.Organization',
        on_delete=models.PROTECT,
        related_name='employees',
        verbose_name='Организация'
    )

    office = models.ForeignKey(
        'organizations.Office',
        on_delete=models.PROTECT,
        related_name='employees',
        verbose_name='Офис'
    )

    employee_number = models.CharField(
        max_length=50,
        blank=True,
        verbose_name='Номер карты клиента'
    )

    phone = models.CharField(
        max_length=30,
        blank=True,
        verbose_name='Телефон'
    )

    class Meta:
        verbose_name = 'Профиль сотрудника'
        verbose_name_plural = 'Профили сотрудников'
        constraints = [
            models.UniqueConstraint(
                fields=['employee_number'],
                condition=~models.Q(employee_number=''),
                name='unique_employee_client_card',
            ),
        ]

    def clean(self):
        super().clean()

        if self.user_id and self.user.role != 'employee':
            raise ValidationError({
                'user': 'Для профиля сотрудника нужна роль «Сотрудник».'
            })

        if (
            self.organization_id
            and self.office_id
            and self.office.organization_id != self.organization_id
        ):
            raise ValidationError({
                'office': 'Выбранный офис принадлежит другой организации.'
            })

    def __str__(self):
        return f'{self.user.username} — {self.organization.name}'


class KitchenOperatorProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='operator_profile',
        verbose_name='Пользователь'
    )

    kitchen = models.ForeignKey(
        'organizations.Kitchen',
        on_delete=models.PROTECT,
        related_name='operators',
        verbose_name='Кухня'
    )

    office = models.ForeignKey(
        'organizations.Office', on_delete=models.PROTECT,
        null=True, blank=True, related_name='kitchen_managers',
    )

    phone = models.CharField(
        max_length=30,
        blank=True,
        verbose_name='Телефон'
    )

    class Meta:
        verbose_name = 'Профиль оператора кухни'
        verbose_name_plural = 'Профили операторов кухни'

    def clean(self):
        super().clean()

        if self.user_id and self.user.role not in ('operator', 'manager'):
            raise ValidationError({
                'user': 'Для профиля кухни нужна роль оператора или заведующего.'
            })

    def __str__(self):
        return f'{self.user.username} — {self.kitchen.name}'
