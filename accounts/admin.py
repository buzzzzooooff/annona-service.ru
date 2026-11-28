
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = (
        'id',
        'username',
        'email',
        'first_name',
        'last_name',
        'role',
        'is_first_login',
        'is_active',
        'is_staff',
    )

    list_filter = (
        'role',
        'is_first_login',
        'is_active',
        'is_staff',
    )

    search_fields = (
        'username',
        'email',
        'first_name',
        'last_name',
    )

    ordering = ('username',)

    fieldsets = UserAdmin.fieldsets + (
        (
            'Настройки приложения',
            {
                'fields': (
                    'role',
                    'is_first_login',
                ),
            },
        ),
    )

    add_fieldsets = UserAdmin.add_fieldsets + (
        (
            'Настройки приложения',
            {
                'fields': (
                    'role',
                    'is_first_login',
                ),
            },
        ),
    )
