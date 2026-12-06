import json
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.db.models import Q
from django.utils import timezone
from django.utils.dateparse import parse_date

from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import AuditEvent, User


AUDIT_TIMEZONE = ZoneInfo('Europe/Moscow')
ACTIONS = {
    'login': 'Вход по логину',
    'employee-login': 'Вход сотрудника',
    'logout': 'Выход',
    'employee-create': 'Создание сотрудника',
    'operator-create': 'Создание участника команды кухни',
    'order-list-create': 'Оформление заказа',
    'delivery-list-create': 'Создание или пополнение доставки',
    'delivery-status': 'Изменение статуса доставки',
    'delivery-planned-arrival': 'Изменение времени доставки',
    'office-schedule-list': 'Создание окна приёма заказов',
    'office-schedule-detail': 'Изменение окна приёма заказов',
    'schedule-exception-list': 'Создание исключения расписания',
    'schedule-exception-detail': 'Изменение исключения расписания',
    'order-status': 'Изменение статуса заказа',
    'bulk-order-status': 'Изменение статусов группы заказов',
    'order-issue': 'Сообщение или изменение состава заказа',
    'order-messages': 'Сообщение по заказу',
    'change-password': 'Установка постоянного пароля',
    'admin-password-reset': 'Сброс пароля администратором',
    'employee-password-reset-request': 'Запрос сброса пароля',
    'employee-password-reset-confirm': 'Смена забытого пароля',
    'employee-invitation': 'Повторная отправка приглашения',
    'employee-detail': 'Изменение профиля сотрудника',
    'operator-detail': 'Изменение профиля команды кухни',
    'order-detail': 'Изменение заказа',
    'delivery-detail': 'Изменение доставки',
    'notification-mark-read': 'Уведомление отмечено прочитанным',
    'notification-mark-all-read': 'Все уведомления отмечены прочитанными',
    'organization-list-create': 'Создание организации',
    'organization-detail': 'Изменение организации',
    'office-list-create': 'Создание офиса',
    'office-detail': 'Изменение офиса',
    'kitchen-list-create': 'Создание кухни',
    'kitchen-detail': 'Изменение кухни',
    'category-create': 'Создание категории блюд',
    'category-detail': 'Изменение категории блюд',
    'product-create': 'Создание блюда',
    'product-detail': 'Изменение блюда',
    'organization-product-create': 'Назначение цены блюда',
    'organization-product-detail': 'Изменение цены блюда',
    'daily-limit-list': 'Создание дневного лимита',
    'daily-limit-detail': 'Изменение дневного лимита',
    'kitchen-products': 'Изменение ассортимента кухни',
    'kitchen-stock': 'Изменение остатков кухни',
    'menu-create': 'Создание меню',
    'menu-publish': 'Публикация меню',
    'menu-detail': 'Изменение меню',
    'menu-item-create': 'Добавление блюда в меню',
    'menu-item-detail': 'Изменение блюда в меню',
    'feedback-list-create': 'Создание обращения',
    'feedback-detail': 'Изменение обращения',
    'feedback-comment-create': 'Ответ на обращение',
    'feedback-status-change': 'Изменение статуса обращения',
    'feedback-assign-operator': 'Назначение оператора на обращение',
    'feedback-attachment-create': 'Добавление вложения к обращению',
}


def record_event(actor, role, action, method, path, details):
    search_text = ' '.join((actor, action, path, timezone.localtime().isoformat(),
                            json.dumps(details, ensure_ascii=False))).casefold()
    AuditEvent.objects.create(actor=actor, role=role, action=action[:100],
                              method=method, path=path[:255], details=details, search_text=search_text)


class AuditMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.method not in ('POST', 'PUT', 'PATCH', 'DELETE') or not request.path.startswith('/api/'):
            return self.get_response(request)
        actor = (request.user.username, request.user.role) if request.user.is_authenticated else None
        safe_fields = ('status', 'date', 'delivery_date', 'office', 'office_id', 'product', 'publish', 'replace_menu', 'planned_arrival', 'undo')
        details = {}
        if request.content_type == 'application/json' and request.META.get('CONTENT_LENGTH', '').isdigit() and int(request.META['CONTENT_LENGTH']) <= 65536:
            try:
                payload = json.loads(request.body)
                if isinstance(payload, dict):
                    details = {key: payload[key] for key in safe_fields
                               if key in payload and isinstance(payload[key], (str, int, bool)) and len(str(payload[key])) <= 64}
                    for key in ('orders', 'order_ids'):
                        if isinstance(payload.get(key), list):
                            details[key] = [pk for pk in payload[key][:200] if type(pk) is int]
                    if request.path == '/api/menus/planning/' and isinstance(payload.get('items'), list):
                        details['items'] = [
                            [item['product'], item['quantity']] for item in payload['items'][:200]
                            if isinstance(item, dict) and type(item.get('product')) is int
                            and type(item.get('quantity')) is int
                        ]
            except (ValueError, UnicodeError):
                pass
        response = self.get_response(request)
        if not (200 <= response.status_code < 300):
            return response
        if request.user.is_authenticated:
            actor = (request.user.username, request.user.role)
        if actor is None:
            return response
        route = request.resolver_match.url_name if request.resolver_match else None
        if route == 'kitchen-planning':
            action = ('Снятие меню с публикации или удаление черновика' if request.method == 'DELETE'
                      else 'Публикация меню' if details.get('publish') else 'Изменение меню или порций')
        elif route == 'order-detail':
            action = 'Отмена заказа' if request.method == 'DELETE' else 'Изменение комментария к заказу'
        else:
            action = ACTIONS.get(route, 'Изменение данных')
        data = getattr(response, 'data', None)
        if isinstance(data, dict) and isinstance(data.get('id'), int):
            details['id'] = data['id']
        if route == 'delivery-list-create' and isinstance(data, dict) and data.get('planned_arrival'):
            details['planned_arrival'] = data['planned_arrival']
        if route in ('employee-create', 'operator-create') and isinstance(data, dict) and data.get('username'):
            details['username'] = data['username']
        record_event(actor[0], actor[1], action, request.method, request.path, details)
        return response


class AuditLogView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if request.user.role != 'superadmin':
            raise PermissionDenied('Журнал доступен администратору.')
        query = request.query_params.get('q', '').strip()[:150]
        all_events = AuditEvent.objects.all()
        raw_actions = list(all_events.order_by().values_list('action', flat=True).distinct())
        actions = sorted({ACTIONS.get(value, value) for value in raw_actions}, key=str.casefold)
        rows = all_events
        actor = request.query_params.get('actor', '')
        role = request.query_params.get('role', '')
        action = request.query_params.get('action', '')
        if actor:
            rows = rows.filter(actor=actor)
        if role:
            rows = rows.filter(role=role)
        if action:
            rows = rows.filter(action__in=[value for value in raw_actions if ACTIONS.get(value, value) == action])

        dates = {}
        for field in ('date_from', 'date_to'):
            value = request.query_params.get(field)
            if value:
                try:
                    dates[field] = parse_date(value)
                except ValueError:
                    dates[field] = None
                if not dates[field] or dates[field].year < 1900 or dates[field].year > 9998:
                    raise ValidationError({field: 'Укажите дату в формате ГГГГ-ММ-ДД.'})
        start, end = dates.get('date_from'), dates.get('date_to')
        if start and end and start > end:
            raise ValidationError({'date_to': 'Конец периода должен быть не раньше начала.'})
        if start:
            rows = rows.filter(occurred_at__gte=datetime.combine(start, time.min, tzinfo=AUDIT_TIMEZONE))
        if end:
            rows = rows.filter(occurred_at__lt=datetime.combine(end + timedelta(days=1), time.min, tzinfo=AUDIT_TIMEZONE))

        if query:
            for word in query.split():
                normalized = word.casefold()
                matching_actions = [value for value in raw_actions if normalized in ACTIONS.get(value, value).casefold()]
                rows = rows.filter(Q(search_text__contains=normalized) | Q(action__in=matching_actions))
        page = request.query_params.get('page', '')
        offset = (min(int(page), 10000) - 1) * 50 if len(page) <= 5 and page.isascii() and page.isdecimal() and 0 < int(page) else 0
        data = list(rows.values('id', 'occurred_at', 'actor', 'role', 'action', 'method', 'path', 'details')[offset:offset + 51])
        for entry in data:
            entry['action'] = ACTIONS.get(entry['action'], entry['action'])
        return Response({
            'items': data[:50],
            'has_more': len(data) > 50,
            'filters': {
                'actors': list(all_events.order_by('actor').values_list('actor', flat=True).distinct()),
                'actions': actions,
                'roles': [{'value': value, 'label': label} for value, label in User.Role.choices],
            },
        })
