from rest_framework import generics, serializers
from rest_framework.permissions import IsAuthenticated

from .models import OrganizationProduct


class OfficePriceSerializer(serializers.ModelSerializer):
    office_name = serializers.CharField(source='office.name', read_only=True)
    product_name = serializers.CharField(source='product.name', read_only=True)

    class Meta:
        model = OrganizationProduct
        validators = []
        fields = ('id', 'office', 'office_name', 'product', 'product_name', 'price', 'is_available')

    def validate(self, attrs):
        instance = self.instance
        office = attrs.get('office', instance.office if instance else None)
        if office is None:
            raise serializers.ValidationError({'office': 'Выберите офис.'})
        product = attrs.get('product', instance.product if instance else None)
        if instance and (office != instance.office or product != instance.product):
            raise serializers.ValidationError('Чтобы сменить офис или блюдо, создайте новую цену.')
        existing = OrganizationProduct.objects.filter(office=office, product=product)
        if instance is None and existing.exists():
            raise serializers.ValidationError({'product': 'У этого блюда уже есть цена для выбранного офиса.'})
        attrs['organization'] = office.organization
        return attrs


class CanSetOfficePrices(IsAuthenticated):
    message = 'Цены офисов настраивает главный администратор.'

    def has_permission(self, request, view):
        return super().has_permission(request, view) and request.user.role == 'superadmin'


class OfficePriceAccess:
    serializer_class = OfficePriceSerializer
    permission_classes = [CanSetOfficePrices]

    def get_queryset(self):
        queryset = OrganizationProduct.objects.filter(office__isnull=False).select_related('office', 'product')
        office_id = self.request.query_params.get('office')
        if office_id is not None:
            if not office_id.isdecimal():
                raise serializers.ValidationError({'office': 'Укажите офис.'})
            queryset = queryset.filter(office_id=office_id)
        return queryset.order_by('product__name')


class OfficePriceList(OfficePriceAccess, generics.ListCreateAPIView):
    pass


class OfficePriceDetail(OfficePriceAccess, generics.RetrieveUpdateAPIView):
    pass
