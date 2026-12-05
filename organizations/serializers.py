from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


from django.db import transaction
from rest_framework import serializers

from .models import Organization, Office, Kitchen


def sync_kitchen_organizations(kitchens):
    for kitchen in kitchens:
        kitchen.organizations.set(
            kitchen.offices.order_by().values_list('organization_id', flat=True).distinct()
        )


class OrganizationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Organization
        fields = '__all__'
        read_only_fields = ('id', 'created_at')


class OfficeSerializer(serializers.ModelSerializer):
    organization_name = serializers.CharField(
        source='organization.name',
        read_only=True,
    )
    kitchen_name = serializers.CharField(
        source='kitchen.name',
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = Office
        fields = '__all__'
        read_only_fields = ('id',)

    def validate_timezone(self, value):
        try:
            ZoneInfo(value)
        except (ValueError, ZoneInfoNotFoundError):
            raise serializers.ValidationError('Укажите часовой пояс в формате IANA, например Europe/Moscow.') from None
        return value

    def validate(self, attrs):
        kitchen = attrs.get(
            'kitchen',
            self.instance.kitchen if self.instance else None,
        )

        if kitchen is None:
            raise serializers.ValidationError({
                'kitchen': 'Для офиса необходимо выбрать кухню.'
            })

        return attrs

    @transaction.atomic
    def create(self, validated_data):
        office = super().create(validated_data)
        sync_kitchen_organizations([office.kitchen])
        return office

    @transaction.atomic
    def update(self, instance, validated_data):
        previous_kitchen = instance.kitchen
        office = super().update(instance, validated_data)
        sync_kitchen_organizations({office.kitchen, previous_kitchen} - {None})
        return office


class KitchenSerializer(serializers.ModelSerializer):
    organizations = serializers.PrimaryKeyRelatedField(many=True, read_only=True)
    offices = serializers.PrimaryKeyRelatedField(
        many=True, queryset=Office.objects.all(), required=False,
    )

    class Meta:
        model = Kitchen
        fields = (
            'id', 'name', 'city', 'address', 'is_active', 'organizations', 'offices',
        )
        read_only_fields = ('id',)

    def validate(self, attrs):
        if 'organizations' in self.initial_data:
            raise serializers.ValidationError({
                'organizations': 'Назначайте кухне офисы.',
            })
        return attrs

    def assign_offices(self, kitchen, offices):
        office_ids = [office.pk for office in offices]
        affected_ids = set(
            Office.objects.filter(pk__in=office_ids, kitchen__isnull=False)
            .values_list('kitchen_id', flat=True)
        )
        kitchen.offices.exclude(pk__in=office_ids).update(kitchen=None)
        Office.objects.filter(pk__in=office_ids).update(kitchen=kitchen)
        sync_kitchen_organizations(
            Kitchen.objects.filter(pk__in=affected_ids | {kitchen.pk})
        )

    @transaction.atomic
    def create(self, validated_data):
        offices = validated_data.pop('offices', [])
        kitchen = super().create(validated_data)
        self.assign_offices(kitchen, offices)
        return kitchen

    @transaction.atomic
    def update(self, instance, validated_data):
        offices = validated_data.pop('offices', None)
        kitchen = super().update(instance, validated_data)
        if offices is not None:
            self.assign_offices(kitchen, offices)
        return kitchen
