
from django.contrib import admin

from .models import OfficeSchedule, ScheduleException


@admin.register(OfficeSchedule)
class OfficeScheduleAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'office',
        'weekday',
        'is_working_day',
        'order_open_time',
        'order_close_time',
        'planned_delivery_time',
    )
    list_filter = ('office', 'weekday', 'is_working_day')
    list_select_related = ('office',)


@admin.register(ScheduleException)
class ScheduleExceptionAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'office',
        'date',
        'exception_type',
        'is_working_day',
        'order_open_time',
        'order_close_time',
        'planned_delivery_time',
    )
    list_filter = ('exception_type', 'is_working_day', 'office')
    search_fields = ('office__name', 'comment')
    list_select_related = ('office',)
    date_hierarchy = 'date'
