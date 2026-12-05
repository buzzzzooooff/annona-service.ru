from zoneinfo import ZoneInfo

from django.utils import timezone
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from catalog.models import OrganizationProduct
from employees.models import KitchenOperatorProfile
from schedules.services import get_effective_schedule

from .checkout import current_item_price
from .models import KitchenProduct, KitchenStock, Menu, MenuItem


class PlannedItemSerializer(serializers.Serializer):
    product = serializers.IntegerField(min_value=1)
    quantity = serializers.IntegerField(min_value=0, max_value=100000)


class PlanSerializer(serializers.Serializer):
    date = serializers.DateField()
    items = PlannedItemSerializer(many=True, allow_empty=False)
    publish = serializers.BooleanField(default=False)
    replace_menu = serializers.BooleanField(default=False)

    def validate_items(self, items):
        if len({item['product'] for item in items}) != len(items):
            raise serializers.ValidationError('Блюдо указано несколько раз.')
        return items


class KitchenPlanningView(APIView):
    permission_classes = [IsAuthenticated]

    def get_office(self, request):
        if request.user.role != 'manager':
            raise PermissionDenied('Меню составляет заведующий офисом.')
        profile = get_object_or_404(
            KitchenOperatorProfile.objects.select_related('office__kitchen', 'office__organization'),
            user=request.user,
        )
        office = profile.office
        if not office:
            raise PermissionDenied('Попросите администратора назначить вам офис.')
        if not office.is_active or not office.organization.is_active or not office.kitchen or not office.kitchen.is_active:
            raise PermissionDenied('Офис или его кухня отключены.')
        return office

    def get(self, request):
        office = self.get_office(request)
        products = OrganizationProduct.objects.filter(
            office=office, is_available=True, product__is_active=True,
        ).select_related('product__category').order_by('product__category__name', 'product__name')
        plans = [{
            'date': menu.date,
            'published': menu.is_published,
            'items': [{
                'product': item.organization_product.product_id,
                'name': item.organization_product.product.name,
                'quantity': item.planned_stock.prepared_quantity if menu.is_published and item.planned_stock else item.stock_quantity,
                'reserved': item.planned_stock.reserved_quantity if item.planned_stock else 0,
                'available': item.planned_stock.available_quantity if item.planned_stock else item.stock_quantity,
                'price': current_item_price(item),
                'photo': item.organization_product.product.photo.url if item.organization_product.product.photo else None,
            } for item in menu.items.all() if item.is_available],
        } for menu in Menu.objects.filter(office=office, is_archived=False).prefetch_related(
            'items__organization_product__product', 'items__planned_stock',
        ).order_by('date')]
        selected = serializers.DateField().run_validation(request.query_params['date']) if 'date' in request.query_params else None
        schedule = get_effective_schedule(office, selected) if selected else None
        return Response({
            'office': office.name, 'timezone': office.timezone, 'schedule': schedule,
            'products': [{
                'id': price.product_id, 'name': price.product.name,
                'category': price.product.category.name, 'price': price.price,
                'photo': price.product.photo.url if price.product.photo else None,
            } for price in products],
            'plans': plans,
        })

    @transaction.atomic
    def put(self, request):
        office = self.get_office(request)
        serializer = PlanSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        quantities = {item['product']: item['quantity'] for item in data['items']}
        menu, _ = Menu.objects.select_for_update().get_or_create(
            office=office, date=data['date'], defaults={'kitchen': office.kitchen},
        )
        if menu.is_published and not data['replace_menu']:
            self.update_published_portions(menu, quantities)
        else:
            self.save_composition(menu, office, quantities, menu.is_published or data['publish'])
        return Response({'date': menu.date, 'published': menu.is_published})

    @transaction.atomic
    def delete(self, request):
        office = self.get_office(request)
        date = serializers.DateField().run_validation(request.data.get('date', serializers.empty))
        if date < timezone.localdate(timezone=ZoneInfo(office.timezone)):
            raise serializers.ValidationError('Меню за прошедшую дату нельзя удалить.')
        menu = get_object_or_404(
            Menu.objects.select_for_update(), office=office, date=date, is_archived=False,
        )
        self.remove_items(menu)
        menu.is_published = False
        menu.is_archived = True
        menu.save(update_fields=['is_published', 'is_archived'])
        return Response(status=204)

    def save_composition(self, menu, office, quantities, publish):
        if not menu.is_published and any(quantity < 1 for quantity in quantities.values()):
            raise serializers.ValidationError({'items': 'Для каждого блюда укажите хотя бы одну порцию.'})
        prices = OrganizationProduct.objects.filter(
            office=office, product_id__in=quantities, is_available=True, product__is_active=True,
        )
        prices = {price.product_id: price for price in prices}
        if prices.keys() != quantities.keys():
            raise serializers.ValidationError({'items': 'Для одного из блюд нет действующей цены в этом офисе.'})
        self.remove_items(menu, keep_prices=[price.pk for price in prices.values()])
        for product_id, quantity in quantities.items():
            price = prices[product_id]
            stock = None
            if publish:
                assignment, _ = KitchenProduct.objects.get_or_create(
                    kitchen=office.kitchen, organization_product=price,
                )
                if not assignment.is_active:
                    assignment.is_active = True
                    assignment.save(update_fields=['is_active'])
                stock, _ = KitchenStock.objects.select_for_update().get_or_create(
                    kitchen_product=assignment, date=menu.date,
                )
                if not menu.is_published:
                    quantity += stock.reserved_quantity
                self.set_stock(stock, quantity)
            defaults = {'price': price.price, 'stock_quantity': quantity, 'is_available': True}
            if stock is not None:
                defaults['planned_stock'] = stock
            MenuItem.objects.update_or_create(
                menu=menu, organization_product=price, defaults=defaults,
            )
        menu.kitchen = office.kitchen
        menu.is_published = publish
        menu.is_archived = False
        menu.save(update_fields=['is_published', 'is_archived', 'kitchen'])

    def remove_items(self, menu, keep_prices=()):
        items = menu.items.select_for_update().filter(is_available=True).exclude(
            organization_product_id__in=keep_prices,
        )
        for item in items:
            if item.planned_stock_id:
                stock = KitchenStock.objects.select_for_update().get(pk=item.planned_stock_id)
                self.set_stock(stock, stock.reserved_quantity)
            item.is_available = False
            item.save(update_fields=['is_available'])

    def update_published_portions(self, menu, quantities):
        items = {
            item.organization_product.product_id: item
            for item in menu.items.select_related('organization_product').filter(is_available=True)
        }
        if items.keys() != quantities.keys():
            raise serializers.ValidationError({'items': 'В опубликованном меню можно менять только количество порций.'})
        for product_id, item in items.items():
            stock = KitchenStock.objects.select_for_update().get(pk=item.planned_stock_id)
            quantity = quantities[product_id]
            self.set_stock(stock, quantity)
            item.stock_quantity = quantity
            item.save(update_fields=['stock_quantity'])

    @staticmethod
    def set_stock(stock, quantity):
        if quantity < stock.reserved_quantity:
            raise serializers.ValidationError({'items': f'Для блюда «{stock.kitchen_product.organization_product.product.name}» уже заказано {stock.reserved_quantity} порц. Укажите минимум {stock.reserved_quantity}.'})
        stock.prepared_quantity = quantity
        stock.save(update_fields=['prepared_quantity', 'updated_at'])
