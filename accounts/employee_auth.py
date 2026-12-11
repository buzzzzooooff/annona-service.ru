import logging
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import authenticate, login
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.cache import cache
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.utils.decorators import method_decorator
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from rest_framework import serializers, throttling
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from employees.models import EmployeeProfile
from .employee_access import active_employee_profiles
from .models import User
from .passwords import PRIVACY_CONSENT_VERSION, privacy_consent_context, set_permanent_password
from .serializers import CurrentUserSerializer


logger = logging.getLogger(__name__)


class EmployeeCardSerializer(serializers.Serializer):
    employee_number = serializers.CharField(max_length=50)


class EmployeeLoginSerializer(EmployeeCardSerializer):
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    privacy_consent = serializers.BooleanField(required=False, write_only=True)


class ResetTokenSerializer(serializers.Serializer):
    uid = serializers.CharField(max_length=32)
    token = serializers.CharField(max_length=128)

    def validate(self, attrs):
        try:
            user_id = int(urlsafe_base64_decode(attrs['uid']))
            profile = active_employee_profiles().get(
                user_id=user_id, user__email__gt='',
            )
        except (ValueError, OverflowError, EmployeeProfile.DoesNotExist):
            raise serializers.ValidationError('Ссылка недействительна. Запросите новое письмо.') from None

        if not default_token_generator.check_token(profile.user, attrs['token']):
            raise serializers.ValidationError('Ссылка истекла или уже использована. Запросите новое письмо.')
        attrs['user'] = profile.user
        return attrs


class ResetPasswordSerializer(ResetTokenSerializer):
    new_password = serializers.CharField(write_only=True, trim_whitespace=False)
    new_password_confirm = serializers.CharField(write_only=True, trim_whitespace=False)
    privacy_consent = serializers.BooleanField(required=False, write_only=True)

    def validate(self, attrs):
        attrs = super().validate(attrs)
        if attrs['new_password'] != attrs['new_password_confirm']:
            raise serializers.ValidationError({'new_password_confirm': 'Пароли не совпадают.'})

        try:
            validate_password(attrs['new_password'], attrs['user'])
        except DjangoValidationError as error:
            raise serializers.ValidationError({'new_password': error.messages}) from error

        if attrs['user'].requires_privacy_consent and not attrs.get('privacy_consent'):
            raise serializers.ValidationError({'privacy_consent': 'Подтвердите согласие на обработку персональных данных.'})
        return attrs


class EmployeeLoginThrottle(throttling.SimpleRateThrottle):
    scope = 'employee_login'
    rate = '60/min'

    def get_cache_key(self, request, view):
        return self.cache_format % {'scope': self.scope, 'ident': request.META.get('REMOTE_ADDR', '')}


class EmployeeResetThrottle(EmployeeLoginThrottle):
    scope = 'employee_reset'
    rate = '10/min'


@method_decorator(csrf_protect, name='dispatch')
@method_decorator(never_cache, name='dispatch')
class PublicEmployeeAuthView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]


class EmployeeLoginView(PublicEmployeeAuthView):
    throttle_classes = [EmployeeLoginThrottle]

    def post(self, request):
        serializer = EmployeeLoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        profile = active_employee_profiles().filter(
            employee_number=serializer.validated_data['employee_number'],
        ).first()
        password = serializer.validated_data['password']
        user = authenticate(
            request, username=profile.user.username if profile else '', password=password,
        )
        if profile is None or user is None or user.pk != profile.user_id:
            raise serializers.ValidationError('Неверный номер карты или пароль.')

        if not user.is_first_login:
            raise serializers.ValidationError('Ваш постоянный пароль уже установлен. Войдите по логину.')

        if not serializer.validated_data.get('privacy_consent'):
            raise serializers.ValidationError({'privacy_consent': 'Подтвердите согласие на обработку персональных данных.'})

        if user.requires_privacy_consent:
            consent_at = timezone.now()
            consent_recorded = User.objects.filter(
                pk=user.pk, password=user.password, is_active=True, is_first_login=True, privacy_consent_at__isnull=True,
            ).update(privacy_consent_at=consent_at, privacy_consent_version=PRIVACY_CONSENT_VERSION)
            if not consent_recorded:
                raise serializers.ValidationError({'detail': 'Данные входа изменились. Войдите заново.'})
            user.privacy_consent_at = consent_at
            user.privacy_consent_version = PRIVACY_CONSENT_VERSION

        login(request, user)
        return Response({'user': CurrentUserSerializer(user).data, 'detail': 'Вход выполнен.'})


class EmployeePasswordResetRequestView(PublicEmployeeAuthView):
    throttle_classes = [EmployeeResetThrottle]

    def post(self, request):
        serializer = EmployeeCardSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        profile = active_employee_profiles().filter(
            employee_number=serializer.validated_data['employee_number'],
            user__email__gt='',
        ).first()
        if profile and cache.add(f'employee-reset-email:{profile.user_id}', True, timeout=60):
            user = profile.user
            fragment = urlencode({
                'uid': urlsafe_base64_encode(force_bytes(user.pk)),
                'token': default_token_generator.make_token(user),
            })
            url = f"{settings.FRONTEND_URL.rstrip('/')}/employee/reset-password#{fragment}"
            try:
                send_mail(
                    'Сброс пароля в «Аннона Сервис»',
                    f'Чтобы задать новый пароль, откройте ссылку в течение часа:\n{url}\n\n'
                    'Если вы не запрашивали сброс пароля, просто проигнорируйте это письмо.',
                    settings.DEFAULT_FROM_EMAIL,
                    [user.email],
                )
            except Exception:
                cache.delete(f'employee-reset-email:{profile.user_id}')
                logger.exception('Не удалось отправить письмо для восстановления пароля сотрудника.')

        return Response({
            'detail': 'Если к карте привязана почта, на неё придёт письмо. '
                      'Если почты нет или письмо не пришло, обратитесь к администратору.',
        })


class EmployeePasswordResetPreviewView(PublicEmployeeAuthView):
    throttle_classes = [EmployeeLoginThrottle]

    def post(self, request):
        serializer = ResetTokenSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data['user']
        consent = None
        if user.requires_privacy_consent:
            consent = render_to_string(
                f'accounts/privacy_consent_{PRIVACY_CONSENT_VERSION}.html',
                privacy_consent_context(user),
            )
        return Response({'consent_document': consent})


class EmployeePasswordResetView(PublicEmployeeAuthView):
    throttle_classes = [EmployeeLoginThrottle]

    def post(self, request):
        serializer = ResetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        set_permanent_password(serializer.validated_data['user'], serializer.validated_data['new_password'])
        return Response({'detail': 'Новый пароль сохранён. Теперь можно войти.'})
