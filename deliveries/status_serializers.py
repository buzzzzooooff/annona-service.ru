
from rest_framework import serializers

from .models import Delivery


class ChangeDeliveryStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Delivery.Status.choices)
    undo = serializers.BooleanField(default=False)
    prepare_orders = serializers.BooleanField(default=False)
    comment = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=255,
    )
