from django.core.exceptions import ValidationError
from django.db import models


class OfficeSchedule(models.Model):
    office = models.ForeignKey(
        'organizations.Office',
        on_delete=models.PROTECT,
        related_name='schedules',
        verbose_name='Офис'
    )

    weekday = models.PositiveSmallIntegerField(
        choices=[
            (0, 'Понедельник'),
            (1, 'Вторник'),
            (2, 'Среда'),
            (3, 'Четверг'),
            (4, 'Пятница'),
            (5, 'Суббота'),
            (6, 'Воскресенье'),
        ],
        verbose_name='День недели'
    )

    is_working_day = models.BooleanField(
        default=True,
        verbose_name='Рабочий день'
    )

    order_open_time = models.TimeField(
        null=True, blank=True,
        verbose_name='Открытие приёма заказов'
    )

    order_close_time = models.TimeField(
        null=True, blank=True,
        verbose_name='Закрытие приёма заказов'
    )

    planned_delivery_time = models.TimeField(
        null=True, blank=True,
        verbose_name='Плановое время доставки'
    )

    class Meta:
        verbose_name = 'Расписание офиса'
        verbose_name_plural = 'Расписания офисов'
        ordering = ['office', 'weekday']
        constraints = [
            models.UniqueConstraint(
                fields=['office', 'weekday'],
                name='unique_office_weekday_schedule'
            )
        ]

    def clean(self):
        super().clean()

        if self.order_open_time and self.order_close_time:
            if self.order_open_time >= self.order_close_time:
                raise ValidationError({
                    'order_close_time': (
                        'Время закрытия должно быть позже открытия.'
                    )
                })

        if self.order_close_time and self.planned_delivery_time:
            if self.order_close_time >= self.planned_delivery_time:
                raise ValidationError({
                    'planned_delivery_time': (
                        'Доставка должна быть позже закрытия заказов.'
                    )
                })

    def __str__(self):
        return f'{self.office.name} — {self.get_weekday_display()}'


class ScheduleException(models.Model):
    class ExceptionType(models.TextChoices):
        HOLIDAY = 'holiday', 'Праздничный день'
        DAY_OFF = 'day_off', 'Выходной'
        SPECIAL = 'special', 'Особое расписание'

    office = models.ForeignKey(
        'organizations.Office',
        on_delete=models.PROTECT,
        related_name='schedule_exceptions',
        verbose_name='Офис'
    )

    date = models.DateField(
        verbose_name='Дата'
    )

    exception_type = models.CharField(
        max_length=20,
        choices=ExceptionType.choices,
        verbose_name='Тип исключения'
    )

    is_working_day = models.BooleanField(
        default=False,
        verbose_name='Рабочий день'
    )

    order_open_time = models.TimeField(
        null=True,
        blank=True,
        verbose_name='Открытие заказов'
    )

    order_close_time = models.TimeField(
        null=True,
        blank=True,
        verbose_name='Закрытие заказов'
    )

    planned_delivery_time = models.TimeField(
        null=True,
        blank=True,
        verbose_name='Плановая доставка'
    )

    comment = models.CharField(
        max_length=255,
        blank=True,
        verbose_name='Комментарий'
    )

    class Meta:
        verbose_name = 'Исключение расписания'
        verbose_name_plural = 'Исключения расписания'
        constraints = [
            models.UniqueConstraint(
                fields=['office', 'date'],
                name='unique_office_schedule_exception'
            )
        ]

    def __str__(self):
        return f'{self.office.name} — {self.date}'