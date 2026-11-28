
from django.db import transaction
from django.utils.dateparse import parse_date
from django.shortcuts import get_object_or_404

from rest_framework import generics
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from employees.models import EmployeeProfile, KitchenOperatorProfile
from organizations.models import Kitchen

from .models import (
    Menu, MenuItem, KitchenProduct, KitchenStock, KitchenStockHistory,
)
from .serializers import MenuSerializer, MenuItemWriteSerializer


class MenuListView(generics.ListAPIView):
    serializer_class = MenuSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        queryset = Menu.objects.prefetch_related(
            'items__organization_product__product__category'
        ).all()

        user = self.request.user

        if user.role == 'employee':
            profile = get_object_or_404(EmployeeProfile, user=user)
            queryset = queryset.filter(
                organization=profile.organization,
                is_published=True,
            )
        elif user.role == 'operator':
            profile = get_object_or_404(
                KitchenOperatorProfile,
                user=user,
            )
            queryset = queryset.filter(
                organization__in=profile.kitchen.organizations.all(),
            )
        elif user.role != 'superadmin':
            return queryset.none()

        organization_id = self.request.query_params.get('organization')
        date = self.request.query_params.get('date')

        if organization_id:
            queryset = queryset.filter(organization_id=organization_id)

        if date:
            queryset = queryset.filter(date=date)

        return queryset.order_by('-date')


class MenuCreateView(generics.CreateAPIView):
    serializer_class = MenuSerializer
    permission_classes = [IsAuthenticated]

    def perform_create(self, serializer):
        if self.request.user.role not in ('operator', 'superadmin'):
            raise PermissionDenied('Недостаточно прав.')

        organization = serializer.validated_data['organization']

        if not organization.is_active:
            raise PermissionDenied(
                'Нельзя создавать меню для неактивной организации.'
            )

        if self.request.user.role == 'operator':
            profile = get_object_or_404(
                KitchenOperatorProfile,
                user=self.request.user,
            )
            if not profile.kitchen.is_active:
                raise PermissionDenied('Кухня временно отключена.')

            if not profile.kitchen.organizations.filter(
                pk=organization.pk
            ).exists():
                raise PermissionDenied('Нет доступа к организации.')

        serializer.save()


class MenuDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = MenuSerializer
    permission_classes = [IsAuthenticated]
    queryset = Menu.objects.prefetch_related(
        'items__organization_product__product__category'
    )

    def check_object_permissions(self, request, obj):
        super().check_object_permissions(request, obj)

        if request.user.role == 'superadmin':
            return

        if request.user.role != 'operator':
            raise PermissionDenied('Недостаточно прав.')

        profile = get_object_or_404(
            KitchenOperatorProfile,
            user=request.user,
        )

        if not profile.kitchen.organizations.filter(
            pk=obj.organization_id
        ).exists():
            raise PermissionDenied('Нет доступа к меню.')

    def perform_update(self, serializer):
        if serializer.instance.is_published:
            raise PermissionDenied(
                'Опубликованное меню нельзя редактировать.'
            )
        serializer.save()

    def perform_destroy(self, instance):
        if instance.is_published:
            raise PermissionDenied(
                'Опубликованное меню нельзя удалить.'
            )
        instance.delete()


class MenuPublishView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        if request.user.role not in ('operator', 'superadmin'):
            raise PermissionDenied('Недостаточно прав.')

        menu = get_object_or_404(Menu, pk=pk)

        if not menu.organization.is_active:
            raise PermissionDenied(
                'Нельзя публиковать меню неактивной организации.'
            )

        if request.user.role == 'operator':
            profile = get_object_or_404(
                KitchenOperatorProfile,
                user=request.user,
            )
            if not profile.kitchen.is_active:
                raise PermissionDenied('Кухня временно отключена.')

            if not profile.kitchen.organizations.filter(
                pk=menu.organization_id
            ).exists():
                raise PermissionDenied('Нет доступа к меню.')

        if not menu.items.exists():
            return Response(
                {'detail': 'Нельзя опубликовать пустое меню.'},
                status=400,
            )

        menu.is_published = True
        menu.save(update_fields=['is_published'])

        return Response(MenuSerializer(menu).data)


class MenuItemCreateView(generics.CreateAPIView):
    serializer_class = MenuItemWriteSerializer
    permission_classes = [IsAuthenticated]

    def perform_create(self, serializer):
        if self.request.user.role not in ('operator', 'superadmin'):
            raise PermissionDenied('Недостаточно прав.')

        menu = serializer.validated_data['menu']

        if not menu.organization.is_active:
            raise PermissionDenied(
                'Нельзя добавлять блюда в меню неактивной организации.'
            )

        if menu.is_published:
            raise PermissionDenied('Меню уже опубликовано.')

        if self.request.user.role == 'operator':
            profile = get_object_or_404(
                KitchenOperatorProfile,
                user=self.request.user,
            )
            if not profile.kitchen.is_active:
                raise PermissionDenied('Кухня временно отключена.')

            if not profile.kitchen.organizations.filter(
                pk=menu.organization_id
            ).exists():
                raise PermissionDenied('Нет доступа к меню.')

        serializer.save()


class MenuItemDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = MenuItemWriteSerializer
    permission_classes = [IsAuthenticated]
    queryset = MenuItem.objects.select_related(
        'menu',
        'menu__organization',
    )

    def check_object_permissions(self, request, obj):
        super().check_object_permissions(request, obj)

        if request.user.role == 'superadmin':
            return

        if request.user.role != 'operator':
            raise PermissionDenied('Недостаточно прав.')

        profile = get_object_or_404(
            KitchenOperatorProfile,
            user=request.user,
        )

        if not profile.kitchen.organizations.filter(
            pk=obj.menu.organization_id
        ).exists():
            raise PermissionDenied('Нет доступа к позиции меню.')

    def perform_update(self, serializer):
        if serializer.instance.menu.is_published:
            raise PermissionDenied('Опубликованное меню нельзя менять.')
        serializer.save()

    def perform_destroy(self, instance):
        if instance.menu.is_published:
            raise PermissionDenied('Опубликованное меню нельзя менять.')
        instance.delete()


class KitchenProductsView(APIView):
    """
    Ассортимент кухни.
    Оператор видит только свою кухню.
    Суперадминистратор может просматривать и назначать блюда.
    """
    permission_classes = [IsAuthenticated]

    def _get_kitchen(self, request):
        if request.user.role == 'operator':
            profile = get_object_or_404(
                KitchenOperatorProfile,
                user=request.user,
            )
            return profile.kitchen

        if request.user.role == 'superadmin':
            kitchen_id = request.query_params.get('kitchen_id')
            if not kitchen_id:
                raise PermissionDenied('Укажите kitchen_id.')
            return get_object_or_404(Kitchen, pk=kitchen_id)

        raise PermissionDenied('Недостаточно прав.')

    def get(self, request):
        kitchen = self._get_kitchen(request)

        queryset = KitchenProduct.objects.filter(
            kitchen=kitchen
        ).select_related(
            'organization_product',
            'organization_product__product',
            'organization_product__organization',
        ).order_by('organization_product__product__name')

        return Response({
            'kitchen': {
                'id': kitchen.id,
                'name': kitchen.name,
            },
            'items': [
                {
                    'id': item.id,
                    'organization_product_id': item.organization_product_id,
                    'product_name': item.organization_product.product.name,
                    'organization_name': item.organization_product.organization.name,
                    'price': str(item.organization_product.price),
                    'is_active': item.is_active,
                }
                for item in queryset
            ],
        })

    def post(self, request):
        if request.user.role != 'superadmin':
            raise PermissionDenied('Назначать блюда кухне может только суперадминистратор.')

        kitchen = get_object_or_404(Kitchen, pk=request.data.get('kitchen_id'))
        organization_product = get_object_or_404(
            __import__('catalog.models', fromlist=['OrganizationProduct']).OrganizationProduct,
            pk=request.data.get('organization_product_id'),
        )

        if not kitchen.organizations.filter(
            pk=organization_product.organization_id
        ).exists():
            raise PermissionDenied(
                'Кухня не обслуживает организацию выбранного блюда.'
            )

        is_active = request.data.get('is_active', True)

        if is_active:
            if not kitchen.is_active:
                raise PermissionDenied(
                    'Нельзя назначать блюда неактивной кухне.'
                )

            if not organization_product.organization.is_active:
                raise PermissionDenied(
                    'Нельзя назначать блюда неактивной организации.'
                )

            if not organization_product.product.is_active:
                raise PermissionDenied(
                    'Нельзя назначать неактивное блюдо.'
                )

            if not organization_product.is_available:
                raise PermissionDenied(
                    'Блюдо отключено в каталоге организации.'
                )

        if not isinstance(is_active, bool):
            return Response(
                {'detail': 'is_active должен быть true или false.'},
                status=400,
            )

        item, created = KitchenProduct.objects.update_or_create(
            kitchen=kitchen,
            organization_product=organization_product,
            defaults={'is_active': is_active},
        )

        return Response({
            'id': item.id,
            'kitchen_id': kitchen.id,
            'organization_product_id': organization_product.id,
            'product_name': organization_product.product.name,
            'is_active': item.is_active,
            'created': created,
        }, status=201 if created else 200)


class KitchenStockView(APIView):
    """
    Остатки кухни по дате.
    Оператор управляет только остатками собственной кухни.
    """
    permission_classes = [IsAuthenticated]

    def _get_kitchen(self, request):
        if request.user.role == 'operator':
            profile = get_object_or_404(
                KitchenOperatorProfile,
                user=request.user,
            )
            return profile.kitchen

        if request.user.role == 'superadmin':
            kitchen_id = request.query_params.get('kitchen_id')
            if not kitchen_id:
                raise PermissionDenied('Укажите kitchen_id.')
            return get_object_or_404(Kitchen, pk=kitchen_id)

        raise PermissionDenied('Недостаточно прав.')

    def get(self, request):
        kitchen = self._get_kitchen(request)
        raw_date = request.query_params.get('date')

        if raw_date:
            target_date = parse_date(raw_date)
            if target_date is None:
                return Response(
                    {'detail': 'Некорректная дата. Используйте YYYY-MM-DD.'},
                    status=400,
                )
        else:
            from django.utils import timezone
            target_date = timezone.localdate()

        products = KitchenProduct.objects.filter(
            kitchen=kitchen,
            is_active=True,
        ).select_related(
            'organization_product__product',
            'organization_product__organization',
        ).order_by('organization_product__product__name')

        rows = []

        for product in products:
            stock = KitchenStock.objects.filter(
                kitchen_product=product,
                date=target_date,
            ).first()

            history = []
            if stock:
                history = [
                    {
                        'id': entry.id,
                        'action': entry.action,
                        'action_label': entry.get_action_display(),
                        'quantity': entry.quantity,
                        'prepared_after': entry.prepared_after,
                        'reserved_after': entry.reserved_after,
                        'comment': entry.comment,
                        'created_at': entry.created_at,
                        'changed_by': (
                            entry.changed_by.get_full_name()
                            or entry.changed_by.username
                            if entry.changed_by else None
                        ),
                    }
                    for entry in stock.history.select_related(
                        'changed_by'
                    )[:30]
                ]

            prepared = stock.prepared_quantity if stock else 0
            reserved = stock.reserved_quantity if stock else 0

            rows.append({
                'kitchen_product_id': product.id,
                'organization_product_id': product.organization_product_id,
                'product_name': product.organization_product.product.name,
                'organization_name': product.organization_product.organization.name,
                'price': str(product.organization_product.price),
                'stock_id': stock.id if stock else None,
                'prepared_quantity': prepared,
                'reserved_quantity': reserved,
                'available_quantity': prepared - reserved,
                'is_prepared': stock is not None,
                'history': history,
            })

        return Response({
            'kitchen': {'id': kitchen.id, 'name': kitchen.name},
            'date': target_date,
            'items': rows,
        })

    @transaction.atomic
    def post(self, request):
        if request.user.role not in ('operator', 'superadmin'):
            raise PermissionDenied('Недостаточно прав.')

        if request.user.role == 'operator':
            profile = get_object_or_404(
                KitchenOperatorProfile,
                user=request.user,
            )
            kitchen = profile.kitchen
        else:
            kitchen = get_object_or_404(
                Kitchen,
                pk=request.data.get('kitchen_id'),
            )

        try:
            kitchen_product_id = int(request.data.get('kitchen_product_id'))
        except (TypeError, ValueError):
            return Response(
                {'detail': 'Укажите корректный kitchen_product_id.'},
                status=400,
            )

        kitchen_product = get_object_or_404(
            KitchenProduct,
            pk=kitchen_product_id,
            kitchen=kitchen,
            is_active=True,
        )

        raw_date = request.data.get('date')
        target_date = parse_date(raw_date) if raw_date else None

        if target_date is None:
            return Response(
                {'detail': 'Укажите дату в формате YYYY-MM-DD.'},
                status=400,
            )

        has_set = 'prepared_quantity' in request.data
        has_add = 'add_quantity' in request.data

        if has_set == has_add:
            return Response(
                {'detail': 'Укажите либо prepared_quantity, либо add_quantity.'},
                status=400,
            )

        raw_quantity = (
            request.data.get('prepared_quantity')
            if has_set else request.data.get('add_quantity')
        )

        if isinstance(raw_quantity, bool):
            return Response({'detail': 'Количество должно быть целым числом.'}, status=400)

        try:
            quantity = int(raw_quantity)
            if quantity < 0 or quantity != raw_quantity:
                raise ValueError
            if has_add and quantity < 1:
                raise ValueError
        except (TypeError, ValueError):
            return Response(
                {'detail': 'Количество должно быть целым неотрицательным числом.'},
                status=400,
            )

        stock, _ = KitchenStock.objects.get_or_create(
            kitchen_product=kitchen_product,
            date=target_date,
            defaults={'prepared_quantity': 0, 'reserved_quantity': 0},
        )

        stock = KitchenStock.objects.select_for_update().get(pk=stock.pk)

        old_prepared = stock.prepared_quantity
        old_reserved = stock.reserved_quantity

        if has_set:
            new_prepared = quantity
            action = (
                KitchenStockHistory.Action.PREPARED
                if old_prepared == 0 and old_reserved == 0
                else KitchenStockHistory.Action.ADJUSTED
            )
            history_quantity = abs(new_prepared - old_prepared)
        else:
            new_prepared = old_prepared + quantity
            action = KitchenStockHistory.Action.ADDED
            history_quantity = quantity

        if new_prepared < old_reserved:
            return Response(
                {
                    'detail': (
                        f'Нельзя установить {new_prepared} порций: '
                        f'{old_reserved} уже зарезервировано.'
                    )
                },
                status=400,
            )

        stock.prepared_quantity = new_prepared
        stock.save(update_fields=['prepared_quantity', 'updated_at'])

        KitchenStockHistory.objects.create(
            stock=stock,
            action=action,
            quantity=history_quantity,
            prepared_after=stock.prepared_quantity,
            reserved_after=stock.reserved_quantity,
            changed_by=request.user,
            comment=str(request.data.get('comment', ''))[:255],
        )

        return Response({
            'stock_id': stock.id,
            'kitchen_product_id': kitchen_product.id,
            'date': target_date,
            'prepared_quantity': stock.prepared_quantity,
            'reserved_quantity': stock.reserved_quantity,
            'available_quantity': stock.available_quantity,
        })
