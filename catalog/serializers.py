
from rest_framework import serializers

from .models import Product, ProductCategory, OrganizationProduct


class ProductCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductCategory
        fields = ('id', 'name', 'is_active')
        read_only_fields = ('id',)


class ProductSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(
        source='category.name',
        read_only=True,
    )

    class Meta:
        model = Product
        fields = (
            'id',
            'name',
            'description',
            'category',
            'category_name',
            'weight_grams',
            'energy_kcal',
            'is_halal',
            'ingredients',
            'allergens',
            'photo',
            'is_active',
            'created_at',
        )
        read_only_fields = ('id', 'created_at')


class OrganizationProductSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(
        source='product.name',
        read_only=True,
    )
    organization_name = serializers.CharField(
        source='organization.name',
        read_only=True,
    )

    class Meta:
        model = OrganizationProduct
        fields = (
            'id',
            'organization',
            'organization_name',
            'product',
            'product_name',
            'price',
            'is_available',
        )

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
            self.fields['product'].read_only = True

    def validate(self, attrs):
        price = attrs.get(
            'price',
            self.instance.price if self.instance else None,
        )

        if price is not None and price < 0:
            raise serializers.ValidationError(
                'Цена не может быть отрицательной.'
            )

        return attrs
