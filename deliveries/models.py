
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class Delivery(models.Model):
    class Status(models.TextChoices):
        PLANNED = 'planned', 'Запланирована'
        PREPARING = 'preparing', 'Формируется'
        READY = 'ready', 'Готова к отправке'
        ON_THE_WAY = 'on_the_way', 'В пути'
        DELAYED = 'delayed', 'Задерживается'
        ARRIVED = 'arrived', 'Прибыла в офис'
        CANCELLED = 'cancelled', 'Отменена'

    kitchen = models.ForeignKey(
        'organizations.Kitchen',
        on_delete=models.PROTECT,
        related_name='deliveries',
        verbose_name='Кухня'
    )
    organization = models.ForeignKey(
        'organizations.Organization',
        on_delete=models.PROTECT,
        related_name='deliveries',
        verbose_name='Организация'
    )
    office = models.ForeignKey(
        'organizations.Office',
        on_delete=models.PROTECT,
        related_name='deliveries',
        verbose_name='Офис'
    )
    delivery_date = models.DateField(verbose_name='Дата доставки')
    planned_arrival = models.DateTimeField(verbose_name='Плановое прибытие')
    actual_departure = models.DateTimeField(
        null=True, blank=True, verbose_name='Фактическое отправление'
    )
    actual_arrival = models.DateTimeField(
        null=True, blank=True, verbose_name='Фактическое прибытие'
    )
    courier_name = models.CharField(
        max_length=150, blank=True, verbose_name='Имя курьера'
    )
    courier_phone = models.CharField(
        max_length=30, blank=True, verbose_name='Телефон курьера'
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PLANNED,
        verbose_name='Статус'
    )
    delay_reason = models.TextField(blank=True, verbose_name='Причина задержки')
    package_count = models.PositiveIntegerField(
        default=0, verbose_name='Количество пакетов'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Доставка'
        verbose_name_plural = 'Доставки'
        constraints = [
            models.UniqueConstraint(
                fields=['office', 'delivery_date'],
                condition=models.Q(status__in=[
                    'planned', 'preparing', 'ready',
                    'on_the_way', 'delayed',
                ]),
                name='unique_active_delivery_per_office_day',
            )
        ]
        ordering = ['-delivery_date', 'office']

    def clean(self):
        super().clean()

        if self.office_id and self.organization_id:
            if self.office.organization_id != self.organization_id:
                raise ValidationError(
                    'Офис не принадлежит выбранной организации.'
                )

        if self.kitchen_id and self.organization_id:
            if not self.kitchen.organizations.filter(
                pk=self.organization_id
            ).exists():
                raise ValidationError(
                    'Кухня не обслуживает выбранную организацию.'
                )

        if self.actual_arrival and self.actual_departure:
            if self.actual_arrival < self.actual_departure:
                raise ValidationError(
                    'Прибытие не может быть раньше отправления.'
                )

    def __str__(self):
        return f'{self.office} — {self.delivery_date}'


class DeliveryPackage(models.Model):
    delivery = models.ForeignKey(
        Delivery,
        on_delete=models.CASCADE,
        related_name='packages',
        verbose_name='Доставка'
    )
    order = models.ForeignKey(
        'orders.Order',
        on_delete=models.PROTECT,
        related_name='delivery_packages',
        verbose_name='Заказ'
    )
    is_active = models.BooleanField(
        default=True,
        verbose_name='Активен в доставке',
    )
    package_number = models.PositiveIntegerField(
        verbose_name='Номер пакета'
    )

    class Meta:
        verbose_name = 'Пакет доставки'
        verbose_name_plural = 'Пакеты доставки'
        constraints = [
            models.UniqueConstraint(
                fields=['delivery', 'package_number'],
                name='unique_package_number_per_delivery',
            ),
            models.UniqueConstraint(
                fields=['order'],
                condition=models.Q(is_active=True),
                name='unique_active_package_per_order',
            ),
        ]
        ordering = ['package_number']

    def clean(self):
        super().clean()

        if self.delivery_id and self.order_id:
            delivery = self.delivery
            order = self.order

            if order.organization_id != delivery.organization_id:
                raise ValidationError(
                    'Заказ принадлежит другой организации.'
                )

            if order.office_id != delivery.office_id:
                raise ValidationError(
                    'Заказ принадлежит другому офису.'
                )

            if order.order_date != delivery.delivery_date:
                raise ValidationError(
                    'Дата заказа не совпадает с датой доставки.'
                )

    def __str__(self):
        return f'Пакет №{self.package_number}'


class DeliveryStatusHistory(models.Model):
    delivery = models.ForeignKey(
        Delivery,
        on_delete=models.CASCADE,
        related_name='status_history',
        verbose_name='Доставка'
    )
    old_status = models.CharField(
        max_length=20,
        choices=Delivery.Status.choices,
        blank=True,
        verbose_name='Предыдущий статус'
    )
    new_status = models.CharField(
        max_length=20,
        choices=Delivery.Status.choices,
        verbose_name='Новый статус'
    )
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='delivery_status_changes',
        verbose_name='Кто изменил'
    )
    comment = models.TextField(blank=True, verbose_name='Комментарий')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'История статусов доставки'
        verbose_name_plural = 'История статусов доставки'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.delivery} — {self.get_new_status_display()}'
