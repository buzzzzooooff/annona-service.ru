
from django.conf import settings
from django.db import models


class Notification(models.Model):

    class Type(models.TextChoices):
        DELIVERY_STATUS_CHANGED = 'delivery_status_changed', 'Статус доставки изменился'
        DELIVERY_TIME_CHANGED = 'delivery_time_changed', 'Время доставки изменилось'
        DELIVERY_DELAYED = 'delivery_delayed', 'Задержка доставки'
        ORDER_ACCEPTED = 'order_accepted', 'Заказ принят'
        ORDER_PREPARING = 'order_preparing', 'Заказ готовится'
        ORDER_PACKING = 'order_packing', 'Заказ комплектуется'
        ORDER_READY = 'order_ready', 'Заказ готов'
        ORDER_ON_THE_WAY = 'order_on_the_way', 'Заказ в пути'
        ORDER_ARRIVED = 'order_arrived', 'Заказ прибыл'
        ORDER_ISSUE = 'order_issue', 'Проблема с заказом'
        ORDER_CANCELLED = 'order_cancelled', 'Заказ отменён'

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='notifications',
        verbose_name='Получатель',
    )

    delivery = models.ForeignKey(
        'deliveries.Delivery',
        on_delete=models.CASCADE,
        related_name='notifications',
        null=True,
        blank=True,
        verbose_name='Доставка',
    )

    order = models.ForeignKey(
        'orders.Order',
        on_delete=models.CASCADE,
        related_name='notifications',
        null=True,
        blank=True,
        verbose_name='Заказ',
    )

    notification_type = models.CharField(
        max_length=50,
        choices=Type.choices,
        verbose_name='Тип уведомления',
    )

    title = models.CharField(
        max_length=200,
        verbose_name='Заголовок',
    )

    message = models.TextField(
        verbose_name='Текст уведомления',
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Дата создания',
    )

    read_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='Дата прочтения',
    )

    class Meta:
        verbose_name = 'Уведомление'
        verbose_name_plural = 'Уведомления'
        ordering = ['-created_at']

        constraints = [
            models.UniqueConstraint(
                fields=['user', 'delivery', 'notification_type'],
                condition=models.Q(delivery__isnull=False) & ~models.Q(notification_type__in=['delivery_time_changed', 'delivery_status_changed']),
                name='unique_user_delivery_notification_type',
            ),
            models.UniqueConstraint(
                fields=['user', 'order', 'notification_type'],
                condition=models.Q(order__isnull=False) & ~models.Q(notification_type='order_issue'),
                name='unique_user_order_notification_type',
            ),
        ]

        indexes = [
            models.Index(
                fields=['user', 'read_at'],
                name='notification_user_read_idx',
            ),
        ]

    def __str__(self):
        return f'{self.title} — {self.user}'
