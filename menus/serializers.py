from rest_framework import serializers

from employees.models import EmployeeProfile
from .models import Menu, MenuItem, KitchenProduct, KitchenStock


class MenuItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(
        source='organization_product.product.name',
        read_only=True,
    )
    category_name = serializers.CharField(
        source='organization_product.product.category.name',
        read_only=True,
    )
    photo = serializers.ImageField(
        source='organization_product.product.photo',
        read_only=True,
    )
    ingredients = serializers.CharField(
        source='organization_product.product.ingredients',
        read_only=True,
    )
    allergens = serializers.CharField(
        source='organization_product.product.allergens',
        read_only=True,
    )
    stock_quantity = serializers.SerializerMethodField()
    is_available = serializers.SerializerMethodField()

    class Meta:
        model = MenuItem
        fields = (
            'id',
            'organization_product',
            'product_name',
            'category_name',
            'photo',
            'ingredients',
            'allergens',
            'price',
            'stock_quantity',
            'is_available',
        )

    def _employee_kitchen(self):
        if hasattr(self, '_cached_employee_kitchen'):
            return self._cached_employee_kitchen

        request = self.context.get('request')
        kitchen = None

        if (
            request is not None
            and request.user.is_authenticated
            and getattr(request.user, 'role', None) == 'employee'
        ):
            profile = (
                EmployeeProfile.objects
                .select_related('office__kitchen')
                .filter(user=request.user)
                .first()
            )
            if profile and profile.office and profile.office.kitchen_id:
                kitchen = profile.office.kitchen

        self._cached_employee_kitchen = kitchen
        return kitchen

    def _kitchen_stock(self, obj):
        kitchen = self._employee_kitchen()
        if kitchen is None:
            return None

        kitchen_product = KitchenProduct.objects.filter(
            kitchen=kitchen,
            organization_product=obj.organization_product,
            is_active=True,
        ).first()

        if kitchen_product is None:
            return 0

        stock = KitchenStock.objects.filter(
            kitchen_product=kitchen_product,
            date=obj.menu.date,
        ).first()

        return stock.available_quantity if stock else 0

    def get_stock_quantity(self, obj):
        kitchen = self._employee_kitchen()
        if kitchen is not None:
            return self._kitchen_stock(obj)
        return obj.stock_quantity

    def get_is_available(self, obj):
        product = obj.organization_product.product

        if (
            not obj.is_available
            or not obj.organization_product.is_available
            or not product.is_active
        ):
            return False

        kitchen = self._employee_kitchen()
        if kitchen is not None:
            return self._kitchen_stock(obj) > 0

        if obj.stock_quantity is not None:
            return obj.stock_quantity > 0

        return True


class MenuSerializer(serializers.ModelSerializer):
    items = MenuItemSerializer(many=True, read_only=True)

    class Meta:
        model = Menu
        fields = (
            'id',
            'organization',
            'date',
            'title',
            'is_published',
            'created_at',
            'items',
        )
        read_only_fields = ('id', 'created_at', 'is_published')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get('request')

        if (
            self.instance is not None
            and request is not None
            and request.user.is_authenticated
            and request.user.role == 'operator'
        ):
            self.fields['organization'].read_only = True


class MenuItemWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = MenuItem
        fields = (
            'id',
            'menu',
            'organization_product',
            'price',
            'stock_quantity',
            'is_available',
        )
        read_only_fields = ('id',)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get('request')

        if (
            self.instance is not None
            and request is not None
            and request.user.is_authenticated
            and request.user.role == 'operator'
        ):
            self.fields['menu'].read_only = True
            self.fields['organization_product'].read_only = True

    def validate(self, attrs):
        menu = attrs.get('menu') or (
            self.instance.menu if self.instance else None
        )
        organization_product = attrs.get('organization_product') or (
            self.instance.organization_product if self.instance else None
        )

        if (
            menu
            and organization_product
            and menu.organization_id != organization_product.organization_id
        ):
            raise serializers.ValidationError(
                'Товар не принадлежит организации меню.'
            )

        return attrs
