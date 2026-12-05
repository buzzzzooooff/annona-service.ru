
from django.urls import path

from .office_prices import OfficePriceDetail, OfficePriceList

from .views import (
    ProductCategoryListView,
    ProductCategoryCreateView,
    ProductCategoryDetailView,
    ProductListView,
    ProductCreateView,
    ProductDetailView,
    OrganizationProductListView,
    OrganizationProductCreateView,
    OrganizationProductDetailView,
)

urlpatterns = [
    path('office-prices/', OfficePriceList.as_view()),
    path('office-prices/<int:pk>/', OfficePriceDetail.as_view()),
    path(
        'categories/',
        ProductCategoryListView.as_view(),
        name='category-list',
    ),
    path(
        'categories/create/',
        ProductCategoryCreateView.as_view(),
        name='category-create',
    ),
    path(
        'categories/<int:pk>/',
        ProductCategoryDetailView.as_view(),
        name='category-detail',
    ),
    path(
        'products/',
        ProductListView.as_view(),
        name='product-list',
    ),
    path(
        'products/create/',
        ProductCreateView.as_view(),
        name='product-create',
    ),
    path(
        'products/<int:pk>/',
        ProductDetailView.as_view(),
        name='product-detail',
    ),
    path(
        'organization-products/',
        OrganizationProductListView.as_view(),
        name='organization-product-list',
    ),
    path(
        'organization-products/create/',
        OrganizationProductCreateView.as_view(),
        name='organization-product-create',
    ),
    path(
        'organization-products/<int:pk>/',
        OrganizationProductDetailView.as_view(),
        name='organization-product-detail',
    ),
]

from django.urls import path

from .office_prices import OfficePriceDetail, OfficePriceList

from .views import (
    ProductCategoryListView,
    ProductCategoryCreateView,
    ProductCategoryDetailView,
    ProductListView,
    ProductCreateView,
    ProductDetailView,
    OrganizationProductListView,
    OrganizationProductCreateView,
    OrganizationProductDetailView,
)

urlpatterns = [
    path('office-prices/', OfficePriceList.as_view()),
    path('office-prices/<int:pk>/', OfficePriceDetail.as_view()),
    path(
        'categories/',
        ProductCategoryListView.as_view(),
        name='category-list',
    ),
    path(
        'categories/create/',
        ProductCategoryCreateView.as_view(),
        name='category-create',
    ),
    path(
        'categories/<int:pk>/',
        ProductCategoryDetailView.as_view(),
        name='category-detail',
    ),
    path(
        'products/',
        ProductListView.as_view(),
        name='product-list',
    ),
    path(
        'products/create/',
        ProductCreateView.as_view(),
        name='product-create',
    ),
    path(
        'products/<int:pk>/',
        ProductDetailView.as_view(),
        name='product-detail',
    ),
    path(
        'organization-products/',
        OrganizationProductListView.as_view(),
        name='organization-product-list',
    ),
    path(
        'organization-products/create/',
        OrganizationProductCreateView.as_view(),
        name='organization-product-create',
    ),
    path(
        'organization-products/<int:pk>/',
        OrganizationProductDetailView.as_view(),
        name='organization-product-detail',
    ),
]
