from django.core.validators import MinValueValidator
from django.db import models


class Menu(models.Model):
    organization = models.ForeignKey(
        'organizations.Organization',
        on_delete=models.PROTECT,
        related_name='menus',
        null=True, blank=True,
        verbose_name='Организация'
    )

    kitchen = models.ForeignKey(
        'organizations.Kitchen', on_delete=models.PROTECT,
        related_name='planned_menus', null=True, blank=True,
        verbose_name='Кухня',
    )

    office = models.ForeignKey(
        'organizations.Office', on_delete=models.PROTECT,
        null=True, blank=True, related_name='menus',
    )

    date = models.DateField(
        verbose_name='Дата меню'
    )

    title = models.CharField(
        max_length=255,
        blank=True,
        verbose_name='Название меню'
    )

    is_published = models.BooleanField(
        default=False,
        verbose_name='Опубликовано'
    )

    is_archived = models.BooleanField(default=False, editable=False)

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Дата создания'
    )

    class Meta:
        verbose_name = 'Меню'
        verbose_name_plural = 'Меню'
        ordering = ['-date']
        constraints = [
            models.UniqueConstraint(
                fields=['organization', 'date'], condition=models.Q(office__isnull=True),
                name='unique_menu_per_org_date'
            ),
            models.UniqueConstraint(fields=['kitchen', 'date'], condition=models.Q(office__isnull=True), name='unique_menu_per_kitchen_date'),
            models.UniqueConstraint(fields=['office', 'date'], name='unique_menu_per_office_date'),
        ]

    def __str__(self):
        return f'{self.kitchen or self.organization} — {self.date}'


class MenuItem(models.Model):
    menu = models.ForeignKey(
        Menu,
        on_delete=models.CASCADE,
        related_name='items',
        verbose_name='Меню'
    )

    organization_product = models.ForeignKey(
        'catalog.OrganizationProduct',
        on_delete=models.PROTECT,
        related_name='menu_items',
        verbose_name='Блюдо организации'
    )

    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(0)],
        verbose_name='Цена в меню'
    )

    planned_stock = models.ForeignKey(
        'KitchenStock', on_delete=models.PROTECT, null=True, blank=True,
        related_name='planned_menu_items',
    )

    stock_quantity = models.PositiveIntegerField(
        null=True,
        blank=True,
        verbose_name='Количество порций (пусто — без ограничения)'
    )

    is_available = models.BooleanField(
        default=True,
        verbose_name='Доступно для заказа'
    )

    class Meta:
        verbose_name = 'Позиция меню'
        verbose_name_plural = 'Позиции меню'
        constraints = [
            models.UniqueConstraint(
                fields=['menu', 'organization_product'],
                name='unique_product_in_menu'
            )
        ]

    def clean(self):
        from django.core.exceptions import ValidationError

        super().clean()

        if (
            self.menu_id
            and self.menu.organization_id is not None
            and self.organization_product_id
            and self.menu.organization_id
            != self.organization_product.organization_id
        ):
            raise ValidationError(
                'Блюдо не принадлежит организации этого меню.'
            )

    def __str__(self):
        return f'{self.organization_product.product.name} — {self.menu.date}'

class KitchenProduct(models.Model):
    kitchen = models.ForeignKey(
        'organizations.Kitchen',
        on_delete=models.PROTECT,
        related_name='menu_products',
        verbose_name='Кухня'
    )
    organization_product = models.ForeignKey(
        'catalog.OrganizationProduct',
        on_delete=models.PROTECT,
        related_name='kitchen_assignments',
        verbose_name='Блюдо организации'
    )
    is_active = models.BooleanField(default=True, verbose_name='Активно')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Блюдо кухни'
        verbose_name_plural = 'Ассортимент кухонь'
        constraints = [
            models.UniqueConstraint(
                fields=['kitchen', 'organization_product'],
                name='unique_kitchen_organization_product'
            )
        ]

    def __str__(self):
        return f'{self.kitchen} — {self.organization_product}'


class KitchenStock(models.Model):
    kitchen_product = models.ForeignKey(
        KitchenProduct,
        on_delete=models.PROTECT,
        related_name='stocks',
        verbose_name='Блюдо кухни'
    )
    date = models.DateField(verbose_name='Дата')
    prepared_quantity = models.PositiveIntegerField(
        default=0,
        verbose_name='Приготовлено порций'
    )
    reserved_quantity = models.PositiveIntegerField(
        default=0,
        verbose_name='Зарезервировано порций'
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Остаток кухни'
        verbose_name_plural = 'Остатки кухонь'
        constraints = [
            models.UniqueConstraint(
                fields=['kitchen_product', 'date'],
                name='unique_kitchen_product_stock_date'
            ),
            models.CheckConstraint(
                condition=models.Q(reserved_quantity__lte=models.F('prepared_quantity')),
                name='kitchen_stock_reserved_lte_prepared'
            ),
        ]
        ordering = ['date', 'kitchen_product']

    @property
    def available_quantity(self):
        return self.prepared_quantity - self.reserved_quantity

    def __str__(self):
        return f'{self.kitchen_product} — {self.date}'


class KitchenStockHistory(models.Model):
    class Action(models.TextChoices):
        PREPARED = 'prepared', 'Приготовлено'
        ADDED = 'added', 'Пополнение'
        RESERVED = 'reserved', 'Заказано'
        RELEASED = 'released', 'Возврат резерва'
        ADJUSTED = 'adjusted', 'Корректировка'

    stock = models.ForeignKey(
        KitchenStock,
        on_delete=models.PROTECT,
        related_name='history',
        verbose_name='Остаток'
    )
    action = models.CharField(max_length=20, choices=Action.choices)
    quantity = models.PositiveIntegerField()
    prepared_after = models.PositiveIntegerField()
    reserved_after = models.PositiveIntegerField()
    order = models.ForeignKey(
        'orders.Order',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='kitchen_stock_history'
    )
    changed_by = models.ForeignKey(
        'accounts.User',
        on_delete=models.PROTECT,
        null=True,
        blank=True
    )
    comment = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'История остатков'
        verbose_name_plural = 'История остатков'
