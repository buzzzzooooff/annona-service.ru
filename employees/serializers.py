from accounts.temporary_passwords import encrypt_temporary_password

from django.db import transaction

from rest_framework import serializers

from accounts.models import User
from .mail import send_employee_invitation
from .usernames import generated_username, phone_digits
from organizations.models import Organization, Office, Kitchen
from .models import EmployeeProfile, KitchenOperatorProfile


def validate_client_card(number, profile=None):
    if not number:
        raise serializers.ValidationError('Укажите номер карты клиента.')
    matches = EmployeeProfile.objects.filter(employee_number=number)
    if profile is not None:
        matches = matches.exclude(pk=profile.pk)
    if matches.exists():
        raise serializers.ValidationError('Этот номер карты уже привязан к сотруднику.')
    return number


def validate_employee_email(email, user=None):
    matches = User.objects.filter(email__iexact=email)
    if user is not None:
        matches = matches.exclude(pk=user.pk)
    if email and matches.exists():
        raise serializers.ValidationError('Этот адрес электронной почты уже используется.')
    return email


def validate_login_fields(attrs, *, require_phone=False):
    errors = {}
    if not attrs.get('username'):
        for field, label in (('first_name', 'имя'), ('last_name', 'фамилию')):
            if not attrs.get(field):
                errors[field] = f'Укажите {label} для создания логина.'
        require_phone = True
    if require_phone and not 10 <= len(phone_digits(attrs.get('phone', ''))) <= 15:
        errors['phone'] = 'Укажите номер телефона из 10–15 цифр.'
    if errors:
        raise serializers.ValidationError(errors)


def validate_username_change(username, user):
    from django.contrib.auth.validators import UnicodeUsernameValidator

    if username == user.username:
        return username
    UnicodeUsernameValidator()(username)
    if User.objects.filter(username__iexact=username).exclude(pk=user.pk).exists():
        raise serializers.ValidationError('Этот логин уже используется.')
    return username


def save_user_fields(user, fields):
    if fields:
        for field, value in fields.items():
            setattr(user, field, value)
        user.save(update_fields=list(fields))


class EmployeeProfileSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', max_length=150, required=False)
    first_name = serializers.CharField(source='user.first_name', read_only=True)
    last_name = serializers.CharField(source='user.last_name', read_only=True)
    email = serializers.EmailField(source='user.email', required=False, allow_blank=True)
    employee_number = serializers.CharField(max_length=50, required=False)

    class Meta:
        model = EmployeeProfile
        validators = []
        fields = (
            'id',
            'user',
            'username',
            'first_name',
            'last_name',
            'email',
            'organization',
            'office',
            'employee_number',
            'phone',
        )
        read_only_fields = ('id', 'user')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        request = self.context.get('request')
        if request is None or not request.user.is_authenticated:
            self.fields['email'].read_only = True
            self.fields['username'].read_only = True
            return

        role = request.user.role
        if role != User.Role.SUPERADMIN:
            self.fields['email'].read_only = True
            self.fields['username'].read_only = True

        if role == 'employee':
            for field_name in ('organization', 'office', 'employee_number'):
                self.fields[field_name].read_only = True

        elif role != 'superadmin':
            for field_name in (
                'organization',
                'office',
                'employee_number',
                'phone',
            ):
                self.fields[field_name].read_only = True


    def validate_username(self, username):
        return validate_username_change(username, self.instance.user)

    def validate_employee_number(self, number):
        return validate_client_card(number, self.instance)

    def validate_email(self, email):
        return validate_employee_email(email, self.instance.user if self.instance else None)

    @transaction.atomic
    def update(self, instance, validated_data):
        user_fields = validated_data.pop('user', {})
        profile = super().update(instance, validated_data)
        save_user_fields(profile.user, user_fields)
        return profile

class EmployeeCreateSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150, required=False, allow_blank=True)
    email = serializers.EmailField(required=False, allow_blank=True)
    password = serializers.CharField(write_only=True, min_length=8, trim_whitespace=False)
    first_name = serializers.CharField(required=False, allow_blank=True)
    last_name = serializers.CharField(required=False, allow_blank=True)
    organization = serializers.PrimaryKeyRelatedField(
        queryset=Organization.objects.all()
    )
    office = serializers.PrimaryKeyRelatedField(
        queryset=Office.objects.all()
    )
    employee_number = serializers.CharField(max_length=50)
    phone = serializers.CharField(max_length=30, required=False, allow_blank=True)

    def validate_employee_number(self, number):
        return validate_client_card(number)

    def validate_email(self, email):
        return validate_employee_email(email)

    def validate(self, attrs):
        if attrs['office'].organization_id != attrs['organization'].pk:
            raise serializers.ValidationError(
                'Офис не принадлежит указанной организации.'
            )

        if not attrs['organization'].is_active:
            raise serializers.ValidationError(
                'Нельзя создавать сотрудника в неактивной организации.'
            )

        if not attrs['office'].is_active:
            raise serializers.ValidationError(
                'Нельзя создавать сотрудника в неактивном офисе.'
            )

        if attrs.get('username') and User.objects.filter(username__iexact=attrs['username']).exists():
            raise serializers.ValidationError('Логин уже занят.')

        validate_login_fields(attrs, require_phone=True)
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        password = validated_data.pop('password')
        organization = validated_data.pop('organization')
        office = validated_data.pop('office')

        user_fields = {
            key: validated_data.pop(key)
            for key in ('username', 'email', 'first_name', 'last_name')
            if key in validated_data
        }

        if not user_fields.get('username'):
            user_fields['username'] = generated_username(
                user_fields['first_name'], user_fields['last_name'], validated_data['phone'],
            )

        user = User.objects.create_user(
            password=password,
            role='employee',
            is_first_login=True,
            temporary_password_ciphertext=encrypt_temporary_password(password),
            **user_fields,
        )

        profile = EmployeeProfile.objects.create(
            user=user,
            organization=organization,
            office=office,
            **validated_data,
        )

        if user.email:
            transaction.on_commit(lambda: send_employee_invitation(
                user.email, profile.employee_number, user.first_name,
            ))

        return profile

    def to_representation(self, instance):
        return EmployeeProfileSerializer(instance).data


class KitchenOperatorProfileSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', max_length=150, required=False)
    first_name = serializers.CharField(source='user.first_name', read_only=True)
    last_name = serializers.CharField(source='user.last_name', read_only=True)
    email = serializers.EmailField(source='user.email', read_only=True)
    role = serializers.CharField(source='user.role', read_only=True)
    kitchen_name = serializers.CharField(source='kitchen.name', read_only=True)

    kitchen = serializers.PrimaryKeyRelatedField(queryset=Kitchen.objects.all(), required=False)

    def validate_username(self, username):
        return validate_username_change(username, self.instance.user)

    def validate(self, attrs):
        if self.instance.user.role == User.Role.MANAGER:
            office = attrs.get('office', self.instance.office)
            if not office or not office.kitchen:
                raise serializers.ValidationError({'office': 'Выберите офис с назначенной кухней.'})
            attrs['kitchen'] = office.kitchen
        else:
            attrs.pop('office', None)
        return attrs

    @transaction.atomic
    def update(self, instance, validated_data):
        user_fields = validated_data.pop('user', {})
        profile = super().update(instance, validated_data)
        save_user_fields(profile.user, user_fields)
        return profile

    class Meta:
        model = KitchenOperatorProfile
        fields = (
            'id',
            'user',
            'username',
            'first_name',
            'last_name',
            'email',
            'kitchen',
            'kitchen_name',
            'office',
            'role',
            'phone',
        )
        read_only_fields = ('id', 'user')


class KitchenOperatorCreateSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=('operator', 'manager'), default='operator')
    username = serializers.CharField(max_length=150, required=False, allow_blank=True)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=8, trim_whitespace=False)
    first_name = serializers.CharField(required=False, allow_blank=True)
    last_name = serializers.CharField(required=False, allow_blank=True)
    kitchen = serializers.PrimaryKeyRelatedField(
        queryset=Kitchen.objects.all(), required=False
    )
    office = serializers.PrimaryKeyRelatedField(queryset=Office.objects.all(), required=False)
    phone = serializers.CharField(max_length=30, required=False, allow_blank=True)

    def validate(self, attrs):
        office = attrs.get('office')
        if attrs['role'] == User.Role.MANAGER:
            if not office and attrs.get('kitchen'):
                candidates = list(attrs['kitchen'].offices.filter(is_active=True)[:2])
                office = candidates[0] if len(candidates) == 1 else None
            if not office or not office.kitchen or not office.is_active:
                raise serializers.ValidationError({'office': 'Выберите активный офис с назначенной кухней.'})
            attrs.update(office=office, kitchen=office.kitchen)
        elif not attrs.get('kitchen'):
            raise serializers.ValidationError({'kitchen': 'Выберите кухню оператора.'})
        else:
            attrs.pop('office', None)
        if not attrs['kitchen'].is_active:
            raise serializers.ValidationError(
                'Нельзя создавать оператора для неактивной кухни.'
            )

        if attrs.get('username') and User.objects.filter(username__iexact=attrs['username']).exists():
            raise serializers.ValidationError('Логин уже занят.')

        if User.objects.filter(email=attrs['email']).exists():
            raise serializers.ValidationError('Email уже используется.')

        validate_login_fields(attrs)
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        password = validated_data.pop('password')
        kitchen = validated_data.pop('kitchen')

        user_fields = {
            key: validated_data.pop(key)
            for key in ('username', 'email', 'first_name', 'last_name')
            if key in validated_data
        }

        if not user_fields.get('username'):
            user_fields['username'] = generated_username(
                user_fields['first_name'], user_fields['last_name'], validated_data['phone'],
            )

        user = User.objects.create_user(
            password=password,
            role=validated_data.pop('role'),
            is_first_login=False,
            **user_fields,
        )

        profile = KitchenOperatorProfile.objects.create(
            user=user,
            kitchen=kitchen,
            **validated_data,
        )

        return profile

    def to_representation(self, instance):
        return KitchenOperatorProfileSerializer(instance).data
