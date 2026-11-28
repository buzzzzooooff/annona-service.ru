
from rest_framework.permissions import BasePermission


class IsSuperAdmin(BasePermission):
    message = 'Доступ разрешён только супер администратору.'

    def has_permission(self, request, view):
        return (
            request.user.is_authenticated
            and request.user.role == 'superadmin'
        )
