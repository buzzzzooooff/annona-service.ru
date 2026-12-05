
from rest_framework import serializers

from .models import DailyLimit


class DailyLimitSerializer(serializers.ModelSerializer):
    office_name = serializers.CharField(
        source='office.name',
        read_only=True,
    )

    class Meta:
        model = DailyLimit
        validators = []
        fields = (
            'id',
            'office',
            'office_name',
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

    def validate_office(self, office):
        if not office.is_active:
            raise serializers.ValidationError(
                'Нельзя установить лимит для неактивного офиса.'
            )

        return office

    def validate(self, attrs):
        office = attrs.get(
            'office',
            getattr(self.instance, 'office', None),
        )
        is_active = attrs.get(
            'is_active',
            getattr(self.instance, 'is_active', True),
        )

        if office and is_active and not office.is_active:
            raise serializers.ValidationError({
                'office': (
                    'Нельзя активировать дневной лимит для неактивного офиса.'
                )
            })

        if office and is_active:
            queryset = DailyLimit.objects.filter(
                office=office,
                is_active=True,
            )

            if self.instance:
                queryset = queryset.exclude(pk=self.instance.pk)

            if queryset.exists():
                raise serializers.ValidationError({
                    'office': (
                        'Для этого офиса уже установлен активный дневной лимит. Измените действующий лимит или отключите его.'
                    )
                })

        return attrs
