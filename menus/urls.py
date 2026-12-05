
from django.urls import path

from .views import (
    MenuListView,
    MenuCreateView,
    MenuDetailView,
    MenuPublishView,
    MenuItemCreateView,
    MenuItemDetailView,
    KitchenProductsView,
    KitchenStockView,
)

from .planning import KitchenPlanningView

urlpatterns = [
    path('planning/', KitchenPlanningView.as_view(), name='kitchen-planning'),
    path('kitchen-products/', KitchenProductsView.as_view(), name='kitchen-products'),
    path('kitchen-stock/', KitchenStockView.as_view(), name='kitchen-stock'),
    path('', MenuListView.as_view(), name='menu-list'),
    path('create/', MenuCreateView.as_view(), name='menu-create'),
    path('<int:pk>/', MenuDetailView.as_view(), name='menu-detail'),
    path(
        '<int:pk>/publish/',
        MenuPublishView.as_view(),
        name='menu-publish',
    ),
    path('items/', MenuItemCreateView.as_view(), name='menu-item-create'),
    path(
        'items/<int:pk>/',
        MenuItemDetailView.as_view(),
        name='menu-item-detail',
    ),
]
