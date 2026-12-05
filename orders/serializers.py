
from rest_framework import serializers

from .models import Order, OrderItem, OrderStatusHistory


class OrderItemSerializer(serializers.ModelSerializer):
    photo = serializers.ImageField(
        source='menu_item.organization_product.product.photo', read_only=True,
    )
    is_halal = serializers.BooleanField(
        source='menu_item.organization_product.product.is_halal', read_only=True,
    )
    subtotal = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        read_only=True,
    )

    class Meta:
        model = OrderItem
        fields = [
            'id',
            'menu_item',
            'product_name',
            'photo',
            'is_halal',
            'price',
            'quantity',
            'is_unavailable',
            'subtotal',
        ]
        read_only_fields = [
            'id',
            'product_name',
            'price',
            'subtotal',
        ]


class OrderStatusHistorySerializer(serializers.ModelSerializer):
    changed_by_name = serializers.SerializerMethodField()

    class Meta:
        model = OrderStatusHistory
        fields = [
            'id',
            'old_status',
            'new_status',
            'changed_by',
            'changed_by_name',
            'comment',
            'created_at',
        ]
        read_only_fields = fields

    def get_changed_by_name(self, obj):
        if not obj.changed_by:
            return None
        return obj.changed_by.get_full_name() or obj.changed_by.username


class OrderSerializer(serializers.ModelSerializer):
    can_restore_delivery_status = serializers.SerializerMethodField()

    def get_can_restore_delivery_status(self, order):
        return order.status in (Order.Status.ON_THE_WAY, Order.Status.ARRIVED) and not any(
            package.is_active for package in order.delivery_packages.all()
        )

    items = OrderItemSerializer(many=True, read_only=True)
    status_history = OrderStatusHistorySerializer(many=True, read_only=True)
    employee_name = serializers.SerializerMethodField()
    organization_name = serializers.CharField(
        source='organization.name',
        read_only=True,
    )
    office_name = serializers.CharField(
        source='office.name',
        read_only=True,
    )
    menu_title = serializers.CharField(
        source='menu.title',
        read_only=True,
    )

    class Meta:
        model = Order
        fields = [
            'id',
            'employee',
            'employee_name',
            'organization',
            'organization_name',
            'office',
            'office_name',
            'menu',
            'menu_title',
            'order_date',
            'status',
            'total_amount',
            'comment',
            'items',
            'status_history',
            'can_restore_delivery_status',
            'created_at',
            'updated_at',
        ]
        read_only_fields = fields

    def get_employee_name(self, obj):
        return obj.employee.get_full_name() or obj.employee.username


class OrderCommentSerializer(serializers.Serializer):
    comment = serializers.CharField(allow_blank=True, max_length=2000)


class CreateOrderSerializer(serializers.Serializer):
    menu_id = serializers.IntegerField(min_value=1)
    checkout_revision = serializers.RegexField(r'^[0-9a-f]{64}$')
    items = serializers.ListField(
        child=serializers.DictField(),
        allow_empty=False,
    )
    comment = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=2000,
    )

    def validate_items(self, value):
        prepared_items = []

        for item in value:
            if 'menu_item_id' not in item or 'quantity' not in item:
                raise serializers.ValidationError(
                    'Каждая позиция должна содержать menu_item_id и quantity.'
                )

            raw_menu_item_id = item['menu_item_id']
            raw_quantity = item['quantity']

            def parse_positive_integer(value, field_name):
                if isinstance(value, bool):
                    raise serializers.ValidationError(
                        f'{field_name}: ожидается целое положительное число.'
                    )

                if isinstance(value, int):
                    parsed = value
                elif (
                    isinstance(value, str)
                    and value.strip().isdigit()
                ):
                    parsed = int(value.strip())
                else:
                    raise serializers.ValidationError(
                        f'{field_name}: ожидается целое положительное число.'
                    )

                if parsed < 1:
                    raise serializers.ValidationError(
                        f'{field_name}: значение должно быть больше нуля.'
                    )

                return parsed

            menu_item_id = parse_positive_integer(
                raw_menu_item_id,
                'menu_item_id',
            )
            quantity = parse_positive_integer(
                raw_quantity,
                'quantity',
            )

            prepared_items.append({
                'menu_item_id': menu_item_id,
                'quantity': quantity,
            })

        return prepared_items
