from collections import defaultdict
from datetime import date
from decimal import Decimal

from django.db.models import Exists, OuterRef
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from orders.models import Order
from deliveries.models import Delivery, DeliveryStatusHistory


ZERO = Decimal('0.00')


def parse_date_parameter(value, parameter_name):
    if not value:
        return None

    try:
        parsed_date = date.fromisoformat(value)
        if parsed_date.isoformat() != value:
            raise ValueError
        return parsed_date
    except (TypeError, ValueError):
        raise ValidationError({
            parameter_name: 'Укажите дату в формате ГГГГ-ММ-ДД.'
        })


def parse_id_parameter(value, parameter_name):
    if not value:
        return None

    try:
        result = int(value)
    except (TypeError, ValueError):
        raise ValidationError({
            parameter_name: 'Укажите корректный числовой идентификатор.'
        })

    if result <= 0:
        raise ValidationError({
            parameter_name: 'Идентификатор должен быть положительным числом.'
        })

    return result


def get_report_filters(params):
    today = timezone.localdate()

    date_from = parse_date_parameter(
        params.get('date_from'),
        'date_from',
    )

    date_to = parse_date_parameter(
        params.get('date_to'),
        'date_to',
    )

    if date_to is None:
        date_to = today

    if date_from is None:
        date_from = date_to.replace(day=1)

    if date_from > date_to:
        raise ValidationError({
            'date_from': 'Начальная дата не может быть позже конечной.'
        })

    if (date_to - date_from).days > 366:
        raise ValidationError({
            'date_to': 'Период отчёта не может превышать 366 дней.'
        })

    return {
        'date_from': date_from,
        'date_to': date_to,
        'organization_id': parse_id_parameter(
            params.get('organization_id'),
            'organization_id',
        ),
        'office_id': parse_id_parameter(
            params.get('office_id'),
            'office_id',
        ),
        'kitchen_id': parse_id_parameter(
            params.get('kitchen_id'),
            'kitchen_id',
        ),
    }


def money_to_string(value):
    return str(value if value is not None else ZERO)


def add_order_to_group(groups, key, name, order):
    if key not in groups:
        groups[key] = {
            'id': key,
            'name': name,
            'orders_count': 0,
            'active_orders_count': 0,
            'cancelled_orders_count': 0,
            'all_orders_amount': ZERO,
            'active_orders_amount': ZERO,
            'cancelled_orders_amount': ZERO,
        }

    group = groups[key]
    amount = order.total_amount or ZERO

    group['orders_count'] += 1
    group['all_orders_amount'] += amount

    if order.status == 'cancelled':
        group['cancelled_orders_count'] += 1
        group['cancelled_orders_amount'] += amount
    else:
        group['active_orders_count'] += 1
        group['active_orders_amount'] += amount


def finalize_groups(groups):
    result = []

    for group in groups.values():
        item = dict(group)

        for field in (
            'all_orders_amount',
            'active_orders_amount',
            'cancelled_orders_amount',
        ):
            item[field] = money_to_string(item[field])

        result.append(item)

    return sorted(result, key=lambda item: item['name'].lower())


def build_report_data(params):
    filters = get_report_filters(params)

    orders_queryset = (
        Order.objects
        .select_related(
            'employee',
            'organization',
            'office',
        )
        .filter(
            order_date__gte=filters['date_from'],
            order_date__lte=filters['date_to'],
        )
    )

    deliveries_queryset = (
        Delivery.objects
        .annotate(was_marked_delayed=Exists(DeliveryStatusHistory.objects.filter(
            delivery_id=OuterRef('pk'), new_status=Delivery.Status.DELAYED,
        )))
        .select_related(
            'kitchen',
            'organization',
            'office',
        )
        .filter(
            delivery_date__gte=filters['date_from'],
            delivery_date__lte=filters['date_to'],
        )
    )

    if filters['organization_id']:
        orders_queryset = orders_queryset.filter(
            organization_id=filters['organization_id']
        )
        deliveries_queryset = deliveries_queryset.filter(
            organization_id=filters['organization_id']
        )

    if filters['office_id']:
        orders_queryset = orders_queryset.filter(
            office_id=filters['office_id']
        )
        deliveries_queryset = deliveries_queryset.filter(
            office_id=filters['office_id']
        )

    if filters['kitchen_id']:
        orders_queryset = orders_queryset.filter(
            delivery_packages__is_active=True,
            delivery_packages__delivery__kitchen_id=filters['kitchen_id']
        ).distinct()

        deliveries_queryset = deliveries_queryset.filter(
            kitchen_id=filters['kitchen_id']
        )

    orders = list(
        orders_queryset.order_by('order_date', 'id')
    )

    deliveries = list(
        deliveries_queryset.order_by('delivery_date', 'id')
    )

    orders_count = len(orders)
    cancelled_orders = [
        order for order in orders
        if order.status == 'cancelled'
    ]
    active_orders = [
        order for order in orders
        if order.status != 'cancelled'
    ]

    all_orders_amount = sum(
        (order.total_amount or ZERO for order in orders),
        ZERO,
    )

    active_orders_amount = sum(
        (order.total_amount or ZERO for order in active_orders),
        ZERO,
    )

    cancelled_orders_amount = sum(
        (order.total_amount or ZERO for order in cancelled_orders),
        ZERO,
    )

    status_groups = defaultdict(
        lambda: {
            'orders_count': 0,
            'amount': ZERO,
        }
    )

    organization_groups = {}
    office_groups = {}

    order_rows = []

    for order in orders:
        amount = order.total_amount or ZERO

        status_groups[order.status]['orders_count'] += 1
        status_groups[order.status]['amount'] += amount

        add_order_to_group(
            organization_groups,
            order.organization_id,
            order.organization.name,
            order,
        )

        add_order_to_group(
            office_groups,
            order.office_id,
            order.office.name,
            order,
        )

        order_rows.append({
            'id': order.id,
            'date': order.order_date.isoformat(),
            'employee': order.employee.username,
            'organization': order.organization.name,
            'office': order.office.name,
            'status': order.status,
            'amount': money_to_string(amount),
        })

    status_breakdown = []

    for status, values in sorted(status_groups.items()):
        status_breakdown.append({
            'status': status,
            'orders_count': values['orders_count'],
            'amount': money_to_string(values['amount']),
        })

    delivery_status_groups = defaultdict(int)
    kitchen_groups = {}

    delivery_rows = []
    delayed_deliveries_count = 0

    for delivery in deliveries:
        delivery_status_groups[delivery.status] += 1

        kitchen_id = delivery.kitchen_id

        if kitchen_id not in kitchen_groups:
            kitchen_groups[kitchen_id] = {
                'id': kitchen_id,
                'name': delivery.kitchen.name,
                'deliveries_count': 0,
                'packages_count': 0,
                'delayed_count': 0,
            }

        kitchen_groups[kitchen_id]['deliveries_count'] += 1
        kitchen_groups[kitchen_id]['packages_count'] += (
            delivery.package_count or 0
        )

        was_postponed = (
            delivery.original_planned_arrival is not None
            and delivery.planned_arrival > delivery.original_planned_arrival
        )
        is_delayed = delivery.status == Delivery.Status.DELAYED or (
            delivery.status != Delivery.Status.CANCELLED
            and (delivery.was_marked_delayed or was_postponed)
        )
        if is_delayed:
            delayed_deliveries_count += 1
            kitchen_groups[kitchen_id]['delayed_count'] += 1

        delivery_rows.append({
            'id': delivery.id,
            'reference': delivery.reference,
            'date': delivery.delivery_date.isoformat(),
            'organization': delivery.organization.name,
            'office': delivery.office.name,
            'kitchen': delivery.kitchen.name,
            'status': delivery.status,
            'is_delayed': is_delayed,
            'packages_count': delivery.package_count or 0,
            'courier': delivery.courier_name or '',
        })

    delivery_status_breakdown = [
        {
            'status': status,
            'deliveries_count': count,
        }
        for status, count in sorted(delivery_status_groups.items())
    ]

    summary = {
        'orders_count': orders_count,
        'active_orders_count': len(active_orders),
        'cancelled_orders_count': len(cancelled_orders),
        'all_orders_amount': money_to_string(all_orders_amount),
        'active_orders_amount': money_to_string(active_orders_amount),
        'cancelled_orders_amount': money_to_string(
            cancelled_orders_amount
        ),
        'deliveries_count': len(deliveries),
        'delayed_deliveries_count': delayed_deliveries_count,
    }

    serialized_filters = {
        'date_from': filters['date_from'].isoformat(),
        'date_to': filters['date_to'].isoformat(),
        'organization_id': filters['organization_id'],
        'office_id': filters['office_id'],
        'kitchen_id': filters['kitchen_id'],
    }

    return {
        'filters': serialized_filters,
        'summary': summary,
        'status_breakdown': status_breakdown,
        'delivery_status_breakdown': delivery_status_breakdown,
        'organizations': finalize_groups(organization_groups),
        'offices': finalize_groups(office_groups),
        'kitchens': sorted(
            kitchen_groups.values(),
            key=lambda item: item['name'].lower(),
        ),
        'orders': order_rows,
        'deliveries': delivery_rows,
    }
