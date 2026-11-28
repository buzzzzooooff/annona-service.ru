
from rest_framework import serializers

from organizations.models import Organization
from .models import DailyLimit


class DailyLimitSerializer(serializers.ModelSerializer):
    organization_name = serializers.CharField(
        source='organization.name',
        read_only=True,
    )

    class Meta:
        model = DailyLimit
        fields = (
            'id',
            'organization',
            'organization_name',
            'amount',
            'is_active',
            'created_at',
            'updated_at',
        )
        read_only_fields = (
            'id',
            'created_at',
            'updated_at',
        )

    def validate_organization(self, organization):
        if not organization.is_active:
            raise serializers.ValidationError(
                'Нельзя установить лимит для неактивной организации.'
            )

        return organization

    def validate(self, attrs):
        organization = attrs.get(
            'organization',
            getattr(self.instance, 'organization', None),
        )
        is_active = attrs.get(
            'is_active',
            getattr(self.instance, 'is_active', True),
        )

        if organization and is_active and not organization.is_active:
            raise serializers.ValidationError({
                'organization': (
                    'Нельзя активировать дневной лимит для неактивной организации.'
                )
            })

        if organization and is_active:
            queryset = DailyLimit.objects.filter(
                organization=organization,
                is_active=True,
            )

            if self.instance:
                queryset = queryset.exclude(pk=self.instance.pk)

            if queryset.exists():
                raise serializers.ValidationError({
                    'organization': (
                        'У этой организации уже есть активный дневной лимит.'
                    )
                })

        return attrs
