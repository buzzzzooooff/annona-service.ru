from rest_framework.permissions import BasePermission


class IsSuperadminOrReadOnly(BasePermission):
    """
    Изменять расписания может супер администратор.
    Остальные пользователи могут только просматривать доступные им расписания.
    """

    def has_permission(self, request, view):
        user = request.user

        if not user or not user.is_authenticated:
            return False

        if request.method in ("GET", "HEAD", "OPTIONS"):
            return True

        return user.role == "superadmin"