from django.urls import path

from .views import (
    OrderListCreateView,
    OrderDetailView,
    ChangeOrderStatusView,
)

urlpatterns = [
    path(
        "",
        OrderListCreateView.as_view(),
        name="order-list-create",
    ),
    path(
        "<int:pk>/",
        OrderDetailView.as_view(),
        name="order-detail",
    ),
    path(
        "<int:pk>/status/",
        ChangeOrderStatusView.as_view(),
        name="order-status",
    ),
]