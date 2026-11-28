
from django.contrib import admin

from .models import ProductCategory, Product, OrganizationProduct


@admin.register(ProductCategory)
class ProductCategoryAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'is_active')
    search_fields = ('name',)
    list_filter = ('is_active',)


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'name',
        'category',
        'weight_grams',
        'is_active',
        'created_at',
    )
    search_fields = ('name', 'ingredients', 'allergens')
    list_filter = ('category', 'is_active')
    list_select_related = ('category',)


@admin.register(OrganizationProduct)
class OrganizationProductAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'organization',
        'product',
        'price',
        'is_available',
    )
    search_fields = ('organization__name', 'product__name')
    list_filter = ('organization', 'is_available')
    list_select_related = ('organization', 'product')
