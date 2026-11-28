
from rest_framework import serializers

from .models import Organization, Office, Kitchen, KitchenOrganization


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

    class Meta:
        model = Office
        fields = '__all__'
        read_only_fields = ('id',)


class KitchenSerializer(serializers.ModelSerializer):
    organizations = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Organization.objects.all(),
        required=False,
    )

    class Meta:
        model = Kitchen
        fields = (
            'id',
            'name',
            'city',
            'address',
            'is_active',
            'organizations',
        )
        read_only_fields = ('id',)

    def update(self, instance, validated_data):
        organizations = validated_data.pop('organizations', None)

        for field, value in validated_data.items():
            setattr(instance, field, value)

        instance.save()

        if organizations is not None:
            instance.organizations.set(organizations)

        return instance

    def create(self, validated_data):
        organizations = validated_data.pop('organizations', [])
        instance = Kitchen.objects.create(**validated_data)
        instance.organizations.set(organizations)
        return instance
