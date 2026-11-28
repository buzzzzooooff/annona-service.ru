from employees.models import EmployeeProfile, KitchenOperatorProfile
from organizations.models import Office


def get_accessible_offices(user):
    if user.role == "superadmin":
        return Office.objects.all()

    if user.role == "employee":
        try:
            profile = EmployeeProfile.objects.select_related(
                "office",
            ).get(user=user)
        except EmployeeProfile.DoesNotExist:
            return Office.objects.none()

        return Office.objects.filter(
            pk=profile.office_id,
            is_active=True,
            organization__is_active=True,
        )

    if user.role == "operator":
        try:
            profile = KitchenOperatorProfile.objects.select_related(
                "kitchen",
            ).get(user=user)
        except KitchenOperatorProfile.DoesNotExist:
            return Office.objects.none()

        if not profile.kitchen.is_active:
            return Office.objects.none()

        return Office.objects.filter(
            organization__in=profile.kitchen.organizations.filter(
                is_active=True,
            ),
            is_active=True,
        ).distinct()

    return Office.objects.none()