
from django.contrib import admin

from .models import Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'user',
        'delivery',
        'notification_type',
        'title',
        'created_at',
        'read_at',
    )
    list_filter = ('notification_type', 'created_at', 'read_at')
    search_fields = (
        'user__username',
        'user__email',
        'title',
        'message',
    )
    list_select_related = ('user', 'delivery')
    readonly_fields = ('created_at',)
