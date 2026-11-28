
from django.contrib import admin

from .models import Order, OrderItem, OrderStatusHistory


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ('product_name', 'price', 'quantity')


class OrderStatusHistoryInline(admin.TabularInline):
    model = OrderStatusHistory
    extra = 0
    readonly_fields = (
        'old_status',
        'new_status',
        'changed_by',
        'comment',
        'created_at',
    )
    can_delete = False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'employee',
        'organization',
        'office',
        'order_date',
        'status',
        'total_amount',
        'created_at',
    )
    list_filter = ('status', 'order_date', 'organization', 'office')
    search_fields = (
        'employee__username',
        'employee__first_name',
        'employee__last_name',
        'organization__name',
        'office__name',
    )
    list_select_related = ('employee', 'organization', 'office')
    inlines = (OrderItemInline, OrderStatusHistoryInline)


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'order',
        'product_name',
        'price',
        'quantity',
    )
    list_select_related = ('order',)


@admin.register(OrderStatusHistory)
class OrderStatusHistoryAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'order',
        'old_status',
        'new_status',
        'changed_by',
        'created_at',
    )
    list_filter = ('old_status', 'new_status', 'created_at')
    readonly_fields = (
        'order',
        'old_status',
        'new_status',
        'changed_by',
        'comment',
        'created_at',
    )
