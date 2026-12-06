
from django.urls import path

from .views import (
    EmployeeListView,
    EmployeeCreateView,
    EmployeeDetailView,
    EmployeeInvitationView,
    KitchenOperatorListView,
    KitchenOperatorCreateView,
    KitchenOperatorDetailView,
)

urlpatterns = [
    path('', EmployeeListView.as_view(), name='employee-list'),
    path('create/', EmployeeCreateView.as_view(), name='employee-create'),
    path('<int:pk>/', EmployeeDetailView.as_view(), name='employee-detail'),
    path('<int:pk>/invitation/', EmployeeInvitationView.as_view(), name='employee-invitation'),
    path(
        'operators/',
        KitchenOperatorListView.as_view(),
        name='operator-list',
    ),
    path(
        'operators/create/',
        KitchenOperatorCreateView.as_view(),
        name='operator-create',
    ),
    path(
        'operators/<int:pk>/',
        KitchenOperatorDetailView.as_view(),
        name='operator-detail',
    ),
]
