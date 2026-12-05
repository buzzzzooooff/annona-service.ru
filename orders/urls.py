from django.urls import path

from .views import (
    OrderListCreateView,
    OrderDetailView,
    ChangeOrderStatusView,
    BulkStatusView, OrderIssueView, OrderWorkDetailsView,
)

from .messages import AdminOrderMessagesView, OrderMessagesView

urlpatterns = [
    path('messages/', AdminOrderMessagesView.as_view(), name='admin-order-messages'),
    path('<int:pk>/messages/', OrderMessagesView.as_view(), name='order-messages'),
    path("bulk-status/", BulkStatusView.as_view(), name="bulk-order-status"),
    path("<int:pk>/issue/", OrderIssueView.as_view(), name="order-issue"),
    path("<int:pk>/work-details/", OrderWorkDetailsView.as_view(), name="order-work-details"),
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