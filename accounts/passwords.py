from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import User


PRIVACY_CONSENT_VERSION = 'v1'


def privacy_consent_context(user):
    profile = getattr(user, 'employee_profile', None)
    return {
        'full_name': ' '.join(filter(None, (user.last_name, user.first_name))) or user.username,
        'organization_name': profile.organization.name if profile else 'организация не указана',
        'username': user.username,
    }


def set_permanent_password(user, password):
    previous_password = user.password
    user.set_password(password)
    updates = {'password': user.password, 'is_first_login': False, 'temporary_password_ciphertext': ''}
    if user.requires_privacy_consent:
        updates.update(
            privacy_consent_at=timezone.now(),
            privacy_consent_version=PRIVACY_CONSENT_VERSION,
        )

    if not User.objects.filter(
        pk=user.pk, password=previous_password, is_active=True,
    ).update(**updates):
        raise ValidationError({'detail': 'Пароль уже изменился. Войдите заново.'})
