from django.core.validators import MinValueValidator
from django.db import models


class DailyLimit(models.Model):
    office = models.ForeignKey(
        'organizations.Office',
        on_delete=models.PROTECT,
        related_name='daily_limits',
        verbose_name='Офис'
    )

    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(0)],
        verbose_name='Дневной лимит (руб.)'
    )

    is_active = models.BooleanField(
        default=True,
        verbose_name='Активен'
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Дата создания'
    )

    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name='Последнее изменение'
    )

    class Meta:
        verbose_name = 'Дневной лимит'
        verbose_name_plural = 'Дневные лимиты'
        ordering = ['office']
        constraints = [
            models.UniqueConstraint(
                fields=['office'],
                condition=models.Q(is_active=True),
                name='unique_active_daily_limit_per_office'
            )
        ]

    def __str__(self):
        return f'{self.office.name} — {self.amount} ₽'