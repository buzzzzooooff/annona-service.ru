
from django.shortcuts import get_object_or_404

from rest_framework import generics
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated

from employees.models import EmployeeProfile, KitchenOperatorProfile

from .models import Product, ProductCategory, OrganizationProduct
from .serializers import (
    ProductSerializer,
    ProductCategorySerializer,
    OrganizationProductSerializer,
)


class ProductCategoryListView(generics.ListAPIView):
    serializer_class = ProductCategorySerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        queryset = ProductCategory.objects.all()

        if self.request.user.role != 'superadmin':
            queryset = queryset.filter(is_active=True)

        return queryset.order_by('name')


class ProductCategoryCreateView(generics.CreateAPIView):
    serializer_class = ProductCategorySerializer
    permission_classes = [IsAuthenticated]
    queryset = ProductCategory.objects.all()

    def perform_create(self, serializer):
        if self.request.user.role != 'superadmin':
            raise PermissionDenied('Недостаточно прав.')

        serializer.save()


class ProductCategoryDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = ProductCategorySerializer
    permission_classes = [IsAuthenticated]
    queryset = ProductCategory.objects.all()

    def check_object_permissions(self, request, obj):
        super().check_object_permissions(request, obj)

        if request.user.role != 'superadmin':
            raise PermissionDenied('Недостаточно прав.')

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=['is_active'])


class ProductListView(generics.ListAPIView):
    serializer_class = ProductSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        queryset = Product.objects.select_related('category').all()

        if self.request.user.role != 'superadmin':
            queryset = queryset.filter(is_active=True)

        category_id = self.request.query_params.get('category')
        if category_id:
            queryset = queryset.filter(category_id=category_id)

        return queryset.order_by('name')


class ProductCreateView(generics.CreateAPIView):
    serializer_class = ProductSerializer
    permission_classes = [IsAuthenticated]
    queryset = Product.objects.all()

    def perform_create(self, serializer):
        if self.request.user.role != 'superadmin':
            raise PermissionDenied(
                'Создавать блюда может только главный администратор.'
            )

        serializer.save()


class ProductDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = ProductSerializer
    permission_classes = [IsAuthenticated]
    queryset = Product.objects.all()

    def check_object_permissions(self, request, obj):
        super().check_object_permissions(request, obj)

        if request.user.role != 'superadmin':
            raise PermissionDenied('Недостаточно прав.')

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=['is_active'])


class OrganizationProductListView(generics.ListAPIView):
    serializer_class = OrganizationProductSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        queryset = OrganizationProduct.objects.select_related(
            'organization',
            'product',
        )

        user = self.request.user

        if user.role == 'superadmin':
            pass

        elif user.role == 'employee':
            profile = get_object_or_404(EmployeeProfile, user=user)
            queryset = queryset.filter(
                organization=profile.organization,
                is_available=True,
                product__is_active=True,
            )

        elif user.role == 'operator':
            profile = get_object_or_404(
                KitchenOperatorProfile,
                user=user,
            )
            if not profile.kitchen.is_active:
                return queryset.none()

            queryset = queryset.filter(
                organization__in=profile.kitchen.organizations.filter(
                    is_active=True
                ),
                organization__is_active=True,
                product__is_active=True,
            )

        else:
            return queryset.none()

        organization_id = self.request.query_params.get('organization')
        if organization_id:
            queryset = queryset.filter(organization_id=organization_id)

        return queryset.order_by('product__name')


class OrganizationProductCreateView(generics.CreateAPIView):
    serializer_class = OrganizationProductSerializer
    permission_classes = [IsAuthenticated]
    queryset = OrganizationProduct.objects.all()

    def perform_create(self, serializer):
        if self.request.user.role not in ('operator', 'superadmin'):
            raise PermissionDenied('Недостаточно прав.')

        organization = serializer.validated_data['organization']

        if self.request.user.role == 'operator':
            profile = get_object_or_404(
                KitchenOperatorProfile,
                user=self.request.user,
            )

            if not profile.kitchen.is_active:
                raise PermissionDenied(
                    'Неактивная кухня не может изменять каталог.'
                )

            if not organization.is_active:
                raise PermissionDenied(
                    'Нельзя добавлять блюда для неактивной организации.'
                )

            product = serializer.validated_data['product']
            if not product.is_active:
                raise PermissionDenied(
                    'Нельзя добавлять неактивное блюдо.'
                )

            if not profile.kitchen.organizations.filter(
                pk=organization.pk,
                is_active=True,
            ).exists():
                raise PermissionDenied('Нет доступа к организации.')

        serializer.save()


class OrganizationProductDetailView(
    generics.RetrieveUpdateAPIView
):
    serializer_class = OrganizationProductSerializer
    permission_classes = [IsAuthenticated]
    queryset = OrganizationProduct.objects.select_related(
        'organization',
        'product',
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

        if not profile.kitchen.is_active:
            raise PermissionDenied(
                'Неактивная кухня не может изменять каталог.'
            )

        if (
            not obj.organization.is_active
            or not obj.product.is_active
        ):
            raise PermissionDenied(
                'Нельзя изменять позицию неактивной организации или блюда.'
            )

        if not profile.kitchen.organizations.filter(
            pk=obj.organization_id,
            is_active=True,
        ).exists():
            raise PermissionDenied(
                'Нет доступа к блюду этой организации.'
            )
