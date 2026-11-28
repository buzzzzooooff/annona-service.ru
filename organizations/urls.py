
from django.urls import path

from .views import (
    OrganizationListCreateView,
    OrganizationDetailView,
    OfficeListCreateView,
    OfficeDetailView,
    KitchenListCreateView,
    KitchenDetailView,
)

urlpatterns = [
    path(
        '',
        OrganizationListCreateView.as_view(),
        name='organization-list-create',
    ),
    path(
        '<int:pk>/',
        OrganizationDetailView.as_view(),
        name='organization-detail',
    ),
    path(
        'offices/',
        OfficeListCreateView.as_view(),
        name='office-list-create',
    ),
    path(
        'offices/<int:pk>/',
        OfficeDetailView.as_view(),
        name='office-detail',
    ),
    path(
        'kitchens/',
        KitchenListCreateView.as_view(),
        name='kitchen-list-create',
    ),
    path(
        'kitchens/<int:pk>/',
        KitchenDetailView.as_view(),
        name='kitchen-detail',
    ),
]
