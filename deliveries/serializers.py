
from rest_framework import serializers

from .models import Delivery, DeliveryPackage, DeliveryStatusHistory


class DeliveryPackageSerializer(serializers.ModelSerializer):
    order_status = serializers.CharField(source='order.status', read_only=True)
    order_number = serializers.IntegerField(source='order_id', read_only=True)
    employee_name = serializers.SerializerMethodField()

    class Meta:
        model = DeliveryPackage
        fields = [
            'id',
            'order',
            'order_number',
            'order_status',
            'employee_name',
            'package_number',
            'is_active',
        ]
        read_only_fields = fields

    def get_employee_name(self, obj):
        user = obj.order.employee
        return user.get_full_name() or user.username


class DeliveryStatusHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = DeliveryStatusHistory
        fields = [
            'id',
            'old_status',
            'new_status',
            'changed_by',
            'comment',
            'created_at',
        ]
        read_only_fields = fields


class DeliverySerializer(serializers.ModelSerializer):
    reference = serializers.CharField(read_only=True)
    office_name = serializers.CharField(source='office.name', read_only=True)
    office_timezone = serializers.CharField(source='office.timezone', read_only=True)
    packages = DeliveryPackageSerializer(many=True, read_only=True)
    status_history = DeliveryStatusHistorySerializer(many=True, read_only=True)

    class Meta:
        model = Delivery
        fields = [
            'id',
            'kitchen',
            'organization',
            'office',
            'office_timezone',
            'office_name',
            'reference',
            'delivery_date',
            'planned_arrival',
            'actual_departure',
            'actual_arrival',
            'courier_name',
            'courier_phone',
            'status',
            'delay_reason',
            'package_count',
            'packages',
            'status_history',
            'created_at',
        ]
        read_only_fields = fields
