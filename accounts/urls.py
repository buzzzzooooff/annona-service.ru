from django.urls import path
from .audit import AuditLogView

from .employee_auth import (
    EmployeeLoginView,
    EmployeePasswordResetPreviewView,
    EmployeePasswordResetRequestView,
    EmployeePasswordResetView,
)
from .views import (
    CsrfCookieView,
    LoginView,
    LogoutView,
    CurrentUserView,
    ChangePasswordView,
    AdminPasswordResetView,
)

urlpatterns = [
    path('audit/', AuditLogView.as_view(), name='audit-log'),
    path('csrf/', CsrfCookieView.as_view(), name='csrf'),
    path('login/', LoginView.as_view(), name='login'),
    path('employee/login/', EmployeeLoginView.as_view(), name='employee-login'),
    path('employee/password-reset/', EmployeePasswordResetRequestView.as_view(), name='employee-password-reset-request'),
    path('employee/password-reset/preview/', EmployeePasswordResetPreviewView.as_view(), name='employee-password-reset-preview'),
    path('employee/password-reset/confirm/', EmployeePasswordResetView.as_view(), name='employee-password-reset-confirm'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('me/', CurrentUserView.as_view(), name='current-user'),
    path('change-password/', ChangePasswordView.as_view(), name='change-password'),
    path(
        'users/<int:user_id>/reset-password/',
        AdminPasswordResetView.as_view(),
        name='admin-password-reset',
    ),
]
