
from django.urls import path

from .views import (
    DeliveryOptionsView,
    DeliveryListCreateView,
    DeliveryDetailView,
    ChangeDeliveryStatusView,
)

urlpatterns = [
    path('options/', DeliveryOptionsView.as_view(), name='delivery-options'),
    path('', DeliveryListCreateView.as_view(), name='delivery-list-create'),
    path('<int:pk>/', DeliveryDetailView.as_view(), name='delivery-detail'),
    path(
        '<int:pk>/status/',
        ChangeDeliveryStatusView.as_view(),
        name='delivery-status',
    ),
]
