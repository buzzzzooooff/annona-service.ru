
from rest_framework import serializers

from .models import Order


class ChangeOrderStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Order.Status.choices)
    comment = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=255,
    )
