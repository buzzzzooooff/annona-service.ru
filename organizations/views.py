
from rest_framework import generics
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated

from .models import Organization, Office, Kitchen
from .serializers import (
    OrganizationSerializer,
    OfficeSerializer,
    KitchenSerializer,
)


class SuperAdminOnly:
    permission_classes = [IsAuthenticated]

    def check_permissions(self, request):
        super().check_permissions(request)

        if request.user.role != 'superadmin':
            raise PermissionDenied('Доступ только для супер администратора.')


class OrganizationListCreateView(
    SuperAdminOnly,
    generics.ListCreateAPIView,
):
    queryset = Organization.objects.all().order_by('name')
    serializer_class = OrganizationSerializer


class OrganizationDetailView(
    SuperAdminOnly,
    generics.RetrieveUpdateAPIView,
):
    queryset = Organization.objects.all()
    serializer_class = OrganizationSerializer


class OfficeListCreateView(
    SuperAdminOnly,
    generics.ListCreateAPIView,
):
    queryset = Office.objects.select_related(
        'organization'
    ).all().order_by('name')
    serializer_class = OfficeSerializer

    def get_queryset(self):
        queryset = super().get_queryset()
        organization_id = self.request.query_params.get('organization')

        if organization_id:
            queryset = queryset.filter(
                organization_id=organization_id
            )

        return queryset


class OfficeDetailView(
    SuperAdminOnly,
    generics.RetrieveUpdateAPIView,
):
    queryset = Office.objects.select_related('organization')
    serializer_class = OfficeSerializer


class KitchenListCreateView(
    SuperAdminOnly,
    generics.ListCreateAPIView,
):
    queryset = Kitchen.objects.prefetch_related(
        'organizations'
    ).all().order_by('name')
    serializer_class = KitchenSerializer


class KitchenDetailView(
    SuperAdminOnly,
    generics.RetrieveUpdateAPIView,
):
    queryset = Kitchen.objects.prefetch_related('organizations')
    serializer_class = KitchenSerializer
