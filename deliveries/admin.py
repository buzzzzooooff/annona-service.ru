
from django.contrib import admin

from .models import (
    Delivery,
    DeliveryPackage,
    DeliveryStatusHistory,
)


class DeliveryPackageInline(admin.TabularInline):
    model = DeliveryPackage
    extra = 0
    readonly_fields = ('package_number', 'order')
    can_delete = False


class DeliveryStatusHistoryInline(admin.TabularInline):
    model = DeliveryStatusHistory
    extra = 0
    readonly_fields = (
        'old_status',
        'new_status',
        'changed_by',
        'comment',
        'created_at',
    )
    can_delete = False


@admin.register(Delivery)
class DeliveryAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'kitchen',
        'organization',
        'office',
        'delivery_date',
        'planned_arrival',
        'status',
        'package_count',
    )
    list_filter = (
        'status',
        'delivery_date',
        'kitchen',
        'organization',
    )
    search_fields = (
        'office__name',
        'organization__name',
        'kitchen__name',
        'courier_name',
    )
    list_select_related = ('kitchen', 'organization', 'office')
    inlines = (
        DeliveryPackageInline,
        DeliveryStatusHistoryInline,
    )


@admin.register(DeliveryPackage)
class DeliveryPackageAdmin(admin.ModelAdmin):
    list_display = ('id', 'delivery', 'order', 'package_number')
    list_select_related = ('delivery', 'order')


@admin.register(DeliveryStatusHistory)
class DeliveryStatusHistoryAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'delivery',
        'old_status',
        'new_status',
        'changed_by',
        'created_at',
    )
    list_filter = ('old_status', 'new_status', 'created_at')
    readonly_fields = (
        'delivery',
        'old_status',
        'new_status',
        'changed_by',
        'comment',
        'created_at',
    )
