
from django.core.exceptions import ValidationError as DjangoValidationError
from django.shortcuts import get_object_or_404

from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from employees.models import KitchenOperatorProfile
from .models import Order
from .serializers import OrderSerializer
from .status_serializers import ChangeOrderStatusSerializer
from .status_services import change_order_status


class ChangeOrderStatusView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        user = request.user

        if user.role not in ('operator', 'superadmin'):
            raise PermissionDenied(
                'Изменять статусы заказов может только оператор кухни.'
            )

        order = get_object_or_404(Order, pk=pk)

        if user.role == 'operator':
            try:
                operator = KitchenOperatorProfile.objects.select_related(
                    'kitchen'
                ).get(user=user)
            except KitchenOperatorProfile.DoesNotExist:
                raise PermissionDenied('Профиль оператора не найден.')

            if not operator.kitchen.organizations.filter(
                pk=order.organization_id
            ).exists():
                raise PermissionDenied('Нет доступа к этому заказу.')

        serializer = ChangeOrderStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            order = change_order_status(
                order=order,
                new_status=serializer.validated_data['status'],
                changed_by=user,
                comment=serializer.validated_data.get('comment', ''),
            )
        except DjangoValidationError as exc:
            raise ValidationError(exc.messages)

        return Response(OrderSerializer(order).data)
