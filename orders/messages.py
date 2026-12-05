from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from notifications.models import Notification
from .models import OrderMessage
from .views import get_order_queryset


class OrderMessageSerializer(serializers.ModelSerializer):
    author_name = serializers.SerializerMethodField()

    def get_author_name(self, entry):
        return (entry.author.get_full_name() or entry.author.username) if entry.author else 'Команда кухни'

    class Meta:
        model = OrderMessage
        fields = ('id', 'order', 'author_name', 'text', 'created_at')


def messages():
    return OrderMessage.objects.select_related('author', 'order__employee')


class OrderMessagesView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        order = get_object_or_404(get_order_queryset(request.user), pk=pk)
        return Response(OrderMessageSerializer(messages().filter(order=order), many=True).data)

    def post(self, request, pk):
        if request.user.role not in ('employee', 'operator'):
            raise PermissionDenied('Писать могут сотрудник и оператор кухни.')
        order = get_object_or_404(get_order_queryset(request.user), pk=pk)
        text = serializers.CharField(max_length=500).run_validation(request.data.get('text', ''))
        entry = OrderMessage.objects.create(order=order, author=request.user, text=text)
        if request.user.role == 'operator':
            Notification.objects.create(user=order.employee, order=order, notification_type=Notification.Type.ORDER_ISSUE,
                                        title=f'Сообщение по заказу №{order.pk}', message=text)
        return Response(OrderMessageSerializer(entry).data, status=201)


class AdminOrderMessagesView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if request.user.role != 'superadmin':
            raise PermissionDenied('Переписки доступны администратору.')
        rows = messages().order_by('-created_at', '-pk')
        office = request.query_params.get('office_id', '')
        if office.isascii() and office.isdecimal() and len(office) <= 18:
            rows = rows.filter(order__office_id=int(office))
        for word in request.query_params.get('q', '').strip()[:150].split():
            rows = rows.filter(search_text__contains=word.casefold())
        page = request.query_params.get('page', '')
        offset = (min(int(page), 10000) - 1) * 50 if len(page) <= 5 and page.isascii() and page.isdecimal() and 0 < int(page) else 0
        data = list(rows[offset:offset + 51])
        return Response({'items': [
            {**OrderMessageSerializer(entry).data, 'employee_name': entry.order.employee.get_full_name() or entry.order.employee.username}
            for entry in data[:50]
        ], 'has_more': len(data) > 50})
