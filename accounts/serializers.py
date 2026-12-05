
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password

from rest_framework import serializers

from .employee_access import active_employee_profiles
from .models import User


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        user = authenticate(
            username=attrs['username'],
            password=attrs['password'],
        )

        if not user:
            raise serializers.ValidationError('Неверный логин или пароль.')

        if user.role == User.Role.EMPLOYEE:
            if not active_employee_profiles().filter(user_id=user.pk).exists():
                raise serializers.ValidationError('Доступ к аккаунту сотрудника закрыт. Обратитесь к администратору.')
            if user.is_first_login:
                raise serializers.ValidationError(
                    'Войдите по номеру карты с временным паролем и задайте постоянный пароль. '
                    'После этого можно входить по логину.'
                )

        if not user.is_active:
            raise serializers.ValidationError(
                'Учетная запись отключена.'
            )

        attrs['user'] = user
        return attrs


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True, trim_whitespace=False)
    new_password = serializers.CharField(write_only=True, trim_whitespace=False)
    new_password_confirm = serializers.CharField(write_only=True, trim_whitespace=False)
    privacy_consent = serializers.BooleanField(write_only=True, required=False)

    def validate_new_password(self, value):
        validate_password(value, self.context['request'].user)
        return value

    def validate(self, attrs):
        if attrs['new_password'] != attrs['new_password_confirm']:
            raise serializers.ValidationError({
                'new_password_confirm': 'Новые пароли не совпадают.'
            })

        user = self.context['request'].user

        if not user.check_password(attrs['current_password']):
            raise serializers.ValidationError(
                {'current_password': 'Неверный текущий пароль.'}
            )

        if attrs['current_password'] == attrs['new_password']:
            raise serializers.ValidationError(
                {'new_password': 'Новый пароль должен отличаться.'}
            )

        if user.requires_privacy_consent and not attrs.get('privacy_consent'):
            raise serializers.ValidationError({
                'privacy_consent': 'Подтвердите согласие на обработку персональных данных.',
            })

        return attrs


class CurrentUserSerializer(serializers.ModelSerializer):
    kitchen_name = serializers.SerializerMethodField()
    requires_privacy_consent = serializers.BooleanField(read_only=True)
    employee_number = serializers.SerializerMethodField()
    office_timezone = serializers.SerializerMethodField()

    def get_office_timezone(self, obj):
        profile = getattr(obj, 'employee_profile', None) if obj.role == User.Role.EMPLOYEE else None
        return profile.office.timezone if profile else None

    def get_employee_number(self, obj):
        if obj.role != User.Role.EMPLOYEE:
            return ''
        profile = getattr(obj, 'employee_profile', None)
        return profile.employee_number if profile else ''

    def get_kitchen_name(self, obj):
        if obj.role not in ('operator', 'manager'):
            return None
        profile = getattr(obj, 'operator_profile', None)
        if profile and profile.kitchen_id:
            return profile.kitchen.name
        return None

    class Meta:
        model = User
        fields = (
            'id',
            'username',
            'email',
            'first_name',
            'last_name',
            'role',
            'is_first_login',
            'requires_privacy_consent',
            'employee_number',
            'office_timezone',
            'kitchen_name',
        )
        read_only_fields = fields



class AdminPasswordResetSerializer(serializers.Serializer):
    new_password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate_new_password(self, value):
        validate_password(value)
        return value
