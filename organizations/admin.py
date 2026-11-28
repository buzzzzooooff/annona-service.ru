
from django.contrib import admin

from .models import Organization, Office, Kitchen, KitchenOrganization


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'inn', 'is_active', 'created_at')
    search_fields = ('name', 'legal_name', 'inn')
    list_filter = ('is_active',)


@admin.register(Office)
class OfficeAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'name',
        'organization',
        'city',
        'timezone',
        'kitchen',
        'is_active',
    )
    search_fields = ('name', 'city', 'address', 'organization__name')
    list_filter = ('is_active', 'city', 'organization')


@admin.register(Kitchen)
class KitchenAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'city', 'address', 'is_active')
    search_fields = ('name', 'city', 'address')
    list_filter = ('is_active',)


@admin.register(KitchenOrganization)
class KitchenOrganizationAdmin(admin.ModelAdmin):
    list_display = ('id', 'kitchen', 'organization')
    list_select_related = ('kitchen', 'organization')
    search_fields = ('kitchen__name', 'organization__name')
