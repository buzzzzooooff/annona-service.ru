from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class Order(models.Model):
    class Status(models.TextChoices):
        NEW = 'new', 'Новый'
        ACCEPTED = 'accepted', 'Принят кухней'
        PREPARING = 'preparing', 'Готовится'
        PACKING = 'packing', 'Комплектуется'
        READY = 'ready', 'Готов к отправке'
        ON_THE_WAY = 'on_the_way', 'В пути'
        ARRIVED = 'arrived', 'Прибыл в офис'
        CANCELLED = 'cancelled', 'Отменён'

    employee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='orders',
        verbose_name='Сотрудник'
    )

    organization = models.ForeignKey(
        'organizations.Organization',
        on_delete=models.PROTECT,
        related_name='orders',
        verbose_name='Организация'
    )

    office = models.ForeignKey(
        'organizations.Office',
        on_delete=models.PROTECT,
        related_name='orders',
        verbose_name='Офис'
    )

    menu = models.ForeignKey(
        'menus.Menu',
        on_delete=models.PROTECT,
        related_name='orders',
        verbose_name='Меню'
    )

    order_date = models.DateField(
        verbose_name='Дата заказа'
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.NEW,
        verbose_name='Статус'
    )

    total_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        verbose_name='Общая сумма'
    )

    comment = models.TextField(
        blank=True,
        verbose_name='Комментарий к заказу'
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Создан'
    )

    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name='Последнее изменение'
    )

    class Meta:
        verbose_name = 'Заказ'
        verbose_name_plural = 'Заказы'
        ordering = ['-order_date', '-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['employee', 'order_date'],
                name='unique_employee_order_per_day'
            )
        ]

    def __str__(self):
        return f'Заказ №{self.pk} — {self.employee}'


class OrderItem(models.Model):
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name='items',
        verbose_name='Заказ'
    )

    menu_item = models.ForeignKey(
        'menus.MenuItem',
        on_delete=models.PROTECT,
        related_name='order_items',
        verbose_name='Блюдо из меню'
    )

    product_name = models.CharField(
        max_length=255,
        verbose_name='Название блюда на момент заказа'
    )

    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(0)],
        verbose_name='Цена на момент заказа'
    )

    quantity = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        verbose_name='Количество'
    )

    kitchen_stock = models.ForeignKey(
        'menus.KitchenStock',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='order_items',
        verbose_name='Кухонный резерв'
    )

    is_unavailable = models.BooleanField(default=False, verbose_name="Блюдо исключено из заказа")

    stock_released = models.BooleanField(
        default=False,
        verbose_name='Резерв возвращён'
    )

    class Meta:
        verbose_name = 'Позиция заказа'
        verbose_name_plural = 'Позиции заказов'

    def __str__(self):
        return f'{self.product_name} × {self.quantity}'

    @property
    def subtotal(self):
        return self.price * self.quantity


class OrderStatusHistory(models.Model):
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name='status_history',
        verbose_name='Заказ'
    )

    old_status = models.CharField(
        max_length=20,
        choices=Order.Status.choices,
        blank=True,
        verbose_name='Предыдущий статус'
    )

    new_status = models.CharField(
        max_length=20,
        choices=Order.Status.choices,
        verbose_name='Новый статус'
    )

    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        verbose_name='Кто изменил'
    )

    comment = models.CharField(
        max_length=255,
        blank=True,
        verbose_name='Комментарий'
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Дата изменения'
    )

    class Meta:
        verbose_name = 'История статусов заказа'
        verbose_name_plural = 'История статусов заказов'
        ordering = ['created_at']

    def __str__(self):
        return f'Заказ №{self.order_id}: {self.get_new_status_display()}'

class OrderMessage(models.Model):
    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name='messages')
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    text = models.CharField(max_length=500)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    search_text = models.TextField(blank=True, editable=False)

    def save(self, *args, **kwargs):
        self.search_text = ' '.join((
            str(self.order_id), self.text, self.order.employee.username, self.order.employee.get_full_name(),
            self.author.username if self.author else '', self.author.get_full_name() if self.author else '',
        )).casefold()
        super().save(*args, **kwargs)

    class Meta:
        ordering = ['created_at', 'pk']
