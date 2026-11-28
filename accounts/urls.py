from django.urls import path

from .views import (
    CsrfCookieView,
    LoginView,
    LogoutView,
    CurrentUserView,
    ChangePasswordView,
    AdminPasswordResetView,
)

urlpatterns = [
    path('csrf/', CsrfCookieView.as_view(), name='csrf'),
    path('login/', LoginView.as_view(), name='login'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('me/', CurrentUserView.as_view(), name='current-user'),
    path('change-password/', ChangePasswordView.as_view(), name='change-password'),
    path('users/<int:user_id>/reset-password/', AdminPasswordResetView.as_view(), name='admin-password-reset'),
]
