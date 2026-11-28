
from django.contrib import admin

from .models import EmployeeProfile, KitchenOperatorProfile


@admin.register(EmployeeProfile)
class EmployeeProfileAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'user',
        'organization',
        'office',
        'employee_number',
        'phone',
    )
    search_fields = (
        'user__username',
        'user__email',
        'employee_number',
        'phone',
    )
    list_filter = ('organization', 'office')
    list_select_related = ('user', 'organization', 'office')


@admin.register(KitchenOperatorProfile)
class KitchenOperatorProfileAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'user',
        'kitchen',
        'phone',
    )
    search_fields = ('user__username', 'user__email', 'phone')
    list_filter = ('kitchen',)
    list_select_related = ('user', 'kitchen')
