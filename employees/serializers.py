
from django.db import transaction

from rest_framework import serializers

from accounts.models import User
from organizations.models import Organization, Office, Kitchen
from .models import EmployeeProfile, KitchenOperatorProfile


class EmployeeProfileSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True)
    email = serializers.EmailField(source='user.email', read_only=True)

    class Meta:
        model = EmployeeProfile
        fields = (
            'id',
            'user',
            'username',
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
            return

        role = request.user.role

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


class EmployeeCreateSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=8)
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

        if User.objects.filter(username=attrs['username']).exists():
            raise serializers.ValidationError('Логин уже занят.')

        if User.objects.filter(email=attrs['email']).exists():
            raise serializers.ValidationError('Email уже используется.')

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

        user = User.objects.create_user(
            password=password,
            role='employee',
            is_first_login=True,
            **user_fields,
        )

        profile = EmployeeProfile.objects.create(
            user=user,
            organization=organization,
            office=office,
            **validated_data,
        )

        return profile

    def to_representation(self, instance):
        return EmployeeProfileSerializer(instance).data


class KitchenOperatorProfileSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True)
    kitchen_name = serializers.CharField(source='kitchen.name', read_only=True)

    class Meta:
        model = KitchenOperatorProfile
        fields = (
            'id',
            'user',
            'username',
            'kitchen',
            'kitchen_name',
            'phone',
        )
        read_only_fields = ('id', 'user')


class KitchenOperatorCreateSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=8)
    first_name = serializers.CharField(required=False, allow_blank=True)
    last_name = serializers.CharField(required=False, allow_blank=True)
    kitchen = serializers.PrimaryKeyRelatedField(
        queryset=Kitchen.objects.all()
    )
    phone = serializers.CharField(max_length=30, required=False, allow_blank=True)

    def validate(self, attrs):
        if not attrs['kitchen'].is_active:
            raise serializers.ValidationError(
                'Нельзя создавать оператора для неактивной кухни.'
            )

        if User.objects.filter(username=attrs['username']).exists():
            raise serializers.ValidationError('Логин уже занят.')

        if User.objects.filter(email=attrs['email']).exists():
            raise serializers.ValidationError('Email уже используется.')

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

        user = User.objects.create_user(
            password=password,
            role='operator',
            is_first_login=True,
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
