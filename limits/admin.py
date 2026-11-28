
from django.contrib import admin

from .models import DailyLimit


@admin.register(DailyLimit)
class DailyLimitAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'organization',
        'amount',
        'is_active',
        'created_at',
        'updated_at',
    )
    list_filter = ('is_active',)
    search_fields = ('organization__name',)
    list_select_related = ('organization',)
    readonly_fields = ('created_at', 'updated_at')
