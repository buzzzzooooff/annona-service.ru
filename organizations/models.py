from django.db import models


class Organization(models.Model):
    name = models.CharField(
        max_length=255,
        verbose_name='Название организации'
    )

    legal_name = models.CharField(
        max_length=255,
        blank=True,
        verbose_name='Юридическое название'
    )

    inn = models.CharField(
        max_length=12,
        blank=True,
        verbose_name='ИНН'
    )

    is_active = models.BooleanField(
        default=True,
        verbose_name='Активна'
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Дата создания'
    )

    class Meta:
        verbose_name = 'Организация'
        verbose_name_plural = 'Организации'
        ordering = ['name']

    def __str__(self):
        return self.name


class Office(models.Model):
    organization = models.ForeignKey(
        Organization,
        on_delete=models.PROTECT,
        related_name='offices',
        verbose_name='Организация'
    )

    name = models.CharField(
        max_length=255,
        verbose_name='Название офиса'
    )

    city = models.CharField(
        max_length=100,
        verbose_name='Город'
    )

    address = models.CharField(
        max_length=255,
        verbose_name='Адрес'
    )

    timezone = models.CharField(
        max_length=64,
        default='Europe/Moscow',
        verbose_name='Часовой пояс'
    )

    kitchen = models.ForeignKey(
        'organizations.Kitchen',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='offices',
        verbose_name='Закреплённая кухня'
    )

    is_active = models.BooleanField(
        default=True,
        verbose_name='Активен'
    )

    class Meta:
        verbose_name = 'Офис'
        verbose_name_plural = 'Офисы'
        ordering = ['organization', 'name']

    def __str__(self):
        return f'{self.organization.name} — {self.name}'


class Kitchen(models.Model):
    name = models.CharField(
        max_length=255,
        verbose_name='Название кухни'
    )

    city = models.CharField(
        max_length=100,
        verbose_name='Город'
    )

    address = models.CharField(
        max_length=255,
        verbose_name='Адрес'
    )

    is_active = models.BooleanField(
        default=True,
        verbose_name='Активна'
    )

    organizations = models.ManyToManyField(
        Organization,
        through='KitchenOrganization',
        related_name='kitchens',
        verbose_name='Обслуживаемые организации'
    )

    class Meta:
        verbose_name = 'Кухня'
        verbose_name_plural = 'Кухни'

    def __str__(self):
        return self.name


class KitchenOrganization(models.Model):
    kitchen = models.ForeignKey(
        Kitchen,
        on_delete=models.PROTECT,
        verbose_name='Кухня'
    )

    organization = models.ForeignKey(
        Organization,
        on_delete=models.PROTECT,
        verbose_name='Организация'
    )

    class Meta:
        verbose_name = 'Связь кухни и организации'
        verbose_name_plural = 'Связи кухонь и организаций'
        constraints = [
            models.UniqueConstraint(
                fields=['kitchen', 'organization'],
                name='unique_kitchen_organization'
            )
        ]

    def __str__(self):
        return f'{self.kitchen.name} — {self.organization.name}'