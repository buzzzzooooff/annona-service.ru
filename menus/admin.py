
from django.contrib import admin

from .models import Menu, MenuItem


class MenuItemInline(admin.TabularInline):
    model = MenuItem
    extra = 0
    autocomplete_fields = ('organization_product',)


@admin.register(Menu)
class MenuAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'organization',
        'date',
        'title',
        'is_published',
        'created_at',
    )
    search_fields = ('organization__name', 'title')
    list_filter = ('organization', 'is_published', 'date')
    list_select_related = ('organization',)
    inlines = (MenuItemInline,)


@admin.register(MenuItem)
class MenuItemAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'menu',
        'organization_product',
        'price',
        'stock_quantity',
        'is_available',
    )
    list_filter = ('is_available',)
    list_select_related = ('menu', 'organization_product')


from .models import KitchenProduct, KitchenStock, KitchenStockHistory


@admin.register(KitchenProduct)
class KitchenProductAdmin(admin.ModelAdmin):
    list_display = ('id', 'kitchen', 'organization_product', 'is_active')
    list_filter = ('kitchen', 'is_active')
    search_fields = ('kitchen__name', 'organization_product__product__name')


@admin.register(KitchenStock)
class KitchenStockAdmin(admin.ModelAdmin):
    list_display = (
        'id', 'kitchen_product', 'date',
        'prepared_quantity', 'reserved_quantity', 'updated_at'
    )
    list_filter = ('date', 'kitchen_product__kitchen')


@admin.register(KitchenStockHistory)
class KitchenStockHistoryAdmin(admin.ModelAdmin):
    list_display = (
        'id', 'stock', 'action', 'quantity',
        'prepared_after', 'reserved_after', 'created_at'
    )
    list_filter = ('action', 'created_at')
    readonly_fields = (
        'stock', 'action', 'quantity', 'prepared_after',
        'reserved_after', 'order', 'changed_by', 'comment', 'created_at'
    )
