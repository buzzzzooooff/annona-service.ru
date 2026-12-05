from django.core.validators import MinValueValidator
from django.db import models


class ProductCategory(models.Model):
    name = models.CharField(
        max_length=100,
        unique=True,
        verbose_name='Название категории'
    )

    is_active = models.BooleanField(
        default=True,
        verbose_name='Активна'
    )

    class Meta:
        verbose_name = 'Категория блюд'
        verbose_name_plural = 'Категории блюд'

    def __str__(self):
        return self.name


class Product(models.Model):
    name = models.CharField(
        max_length=255,
        verbose_name='Название блюда'
    )

    description = models.TextField(
        blank=True,
        verbose_name='Описание'
    )

    category = models.ForeignKey(
        ProductCategory,
        on_delete=models.PROTECT,
        related_name='products',
        verbose_name='Категория'
    )

    weight_grams = models.PositiveIntegerField(
        verbose_name='Вес (граммы)'
    )

    energy_kcal = models.PositiveIntegerField(
        null=True, blank=True, verbose_name='Энергетическая ценность, ккал'
    )

    is_halal = models.BooleanField(default=False, verbose_name='Халяль')

    ingredients = models.TextField(
        blank=True,
        verbose_name='Состав'
    )

    allergens = models.CharField(
        max_length=500,
        blank=True,
        verbose_name='Аллергены'
    )

    photo = models.ImageField(
        upload_to='products/',
        blank=True,
        null=True,
        verbose_name='Фотография'
    )

    is_active = models.BooleanField(
        default=True,
        verbose_name='Активно'
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Дата создания'
    )

    class Meta:
        verbose_name = 'Блюдо'
        verbose_name_plural = 'Блюда'
        ordering = ['name']

    def __str__(self):
        return self.name


class OrganizationProduct(models.Model):
    organization = models.ForeignKey(
        'organizations.Organization',
        on_delete=models.PROTECT,
        related_name='product_settings',
        verbose_name='Организация'
    )

    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name='organization_settings',
        verbose_name='Блюдо'
    )

    office = models.ForeignKey(
        'organizations.Office', on_delete=models.PROTECT,
        null=True, blank=True, related_name='catalog_prices',
    )

    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(0)],
        verbose_name='Цена'
    )

    is_available = models.BooleanField(
        default=True,
        verbose_name='Доступно для заказа'
    )

    class Meta:
        verbose_name = 'Настройка блюда для организации'
        verbose_name_plural = 'Настройки блюд для организаций'
        constraints = [
            models.UniqueConstraint(
                fields=['organization', 'product'],
                condition=models.Q(office__isnull=True),
                name='unique_product_per_organization'
            ),
            models.UniqueConstraint(fields=['office', 'product'], name='unique_product_per_office'),
        ]

    def __str__(self):
        return f'{self.product.name} — {self.organization.name}: {self.price} ₽'