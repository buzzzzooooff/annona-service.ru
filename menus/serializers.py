from limits.budget import office_budget
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.utils import timezone
from schedules.services import get_effective_schedule
from rest_framework import serializers

from employees.models import EmployeeProfile
from .checkout import checkout_revision, current_item_price, office_menu_items
from .models import Menu, MenuItem, KitchenProduct, KitchenStock


class MenuItemSerializer(serializers.ModelSerializer):
    price = serializers.SerializerMethodField()

    def get_price(self, obj):
        return str(current_item_price(obj))

    organization_id = serializers.IntegerField(
        source='organization_product.organization_id', read_only=True,
    )
    weight_grams = serializers.IntegerField(
        source='organization_product.product.weight_grams', read_only=True,
    )
    energy_kcal = serializers.IntegerField(
        source='organization_product.product.energy_kcal', read_only=True,
    )
    is_halal = serializers.BooleanField(
        source='organization_product.product.is_halal', read_only=True,
    )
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
            'organization_id',
            'product_name',
            'category_name',
            'photo',
            'weight_grams',
            'energy_kcal',
            'is_halal',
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
        if obj.planned_stock_id:
            return obj.planned_stock.available_quantity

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
    items = serializers.SerializerMethodField()
    checkout_revision = serializers.SerializerMethodField()
    budget = serializers.SerializerMethodField()
    schedule = serializers.SerializerMethodField()

    def employee_profile(self):
        if not hasattr(self, '_profile'):
            request = self.context.get('request')
            self._profile = (
                EmployeeProfile.objects.select_related('office').filter(user=request.user).first()
                if request and request.user.role == 'employee' else None
            )
        return self._profile

    def visible_items(self, menu):
        profile = self.employee_profile()
        items = menu.items.all()
        if profile:
            return office_menu_items(items, profile.organization_id, profile.office_id)
        return [item for item in items if item.is_available]

    def get_items(self, menu):
        return MenuItemSerializer(self.visible_items(menu), many=True, context=self.context).data

    def get_checkout_revision(self, menu):
        return checkout_revision(menu, self.visible_items(menu))

    def get_budget(self, menu):
        profile = self.employee_profile()
        return office_budget(profile.office, menu.date) if profile else None

    def get_schedule(self, menu):
        profile = self.employee_profile()
        if not profile:
            return None
        office = profile.office
        schedule = get_effective_schedule(office, menu.date)
        try:
            tz = ZoneInfo(office.timezone)
        except (ValueError, ZoneInfoNotFoundError):
            return {'state': 'unconfigured', 'timezone': office.timezone}

        def at(field):
            value = schedule[field]
            return datetime.combine(menu.date, value, tzinfo=tz) if value else None

        start = at('order_open_time')
        end = at('order_close_time')
        delivery = at('planned_delivery_time')
        now = timezone.now()
        if not schedule['is_working_day'] or not start or not end or start >= end:
            state = 'unconfigured'
        elif now < start:
            state = 'upcoming'
        elif now >= end:
            state = 'closed'
        else:
            state = 'open'
        return {
            'state': state, 'timezone': office.timezone,
            'opens_at': start, 'closes_at': end, 'delivery_at': delivery,
            'server_now': now,
        }

    class Meta:
        model = Menu
        fields = (
            'id',
            'organization',
            'date',
            'title',
            'is_published',
            'created_at',
            'kitchen',
            'office',
            'items',
            'checkout_revision',
            'budget',
            'schedule',
        )
        read_only_fields = ('id', 'created_at', 'is_published', 'office')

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
