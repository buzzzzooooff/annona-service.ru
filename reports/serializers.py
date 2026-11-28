
from rest_framework import serializers


class ReportDateRangeSerializer(serializers.Serializer):
    date_from = serializers.DateField(required=True)
    date_to = serializers.DateField(required=True)

    def validate(self, attrs):
        if attrs['date_from'] > attrs['date_to']:
            raise serializers.ValidationError(
                'Начальная дата не может быть позже конечной.'
            )

        if (attrs['date_to'] - attrs['date_from']).days > 366:
            raise serializers.ValidationError(
                'Период отчёта не может превышать один год.'
            )

        return attrs


class ReportFilterSerializer(ReportDateRangeSerializer):
    organization_id = serializers.IntegerField(
        required=False,
        min_value=1,
    )
    office_id = serializers.IntegerField(
        required=False,
        min_value=1,
    )
    kitchen_id = serializers.IntegerField(
        required=False,
        min_value=1,
    )

