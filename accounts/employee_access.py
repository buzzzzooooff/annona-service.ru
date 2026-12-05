from employees.models import EmployeeProfile

from .models import User


def active_employee_profiles():
    return EmployeeProfile.objects.select_related('user', 'organization').filter(
        user__role=User.Role.EMPLOYEE,
        user__is_active=True,
        organization__is_active=True,
        office__is_active=True,
    )
