
from rest_framework import serializers

from .models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    is_read = serializers.SerializerMethodField()
    delivery_reference = serializers.CharField(source='delivery.reference', read_only=True, default=None)

    class Meta:
        model = Notification
        fields = (
            'id',
            'notification_type',
            'title',
            'message',
            'delivery',
            'delivery_reference',
            'created_at',
            'read_at',
            'is_read',
        )
        read_only_fields = fields

    def get_is_read(self, obj):
        return obj.read_at is not None
