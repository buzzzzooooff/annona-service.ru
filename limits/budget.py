from decimal import Decimal
from django.db.models import Sum

from orders.models import Order
from .models import DailyLimit


def office_budget(office, date):
    limit = DailyLimit.objects.filter(office=office, is_active=True).first()
    if limit is None:
        return None
    spent = (Order.objects.filter(office=office, order_date=date)
             .exclude(status=Order.Status.CANCELLED)
             .aggregate(total=Sum('total_amount'))['total'] or Decimal('0.00'))
    return {'amount': limit.amount, 'remaining': max(limit.amount - spent, Decimal('0.00'))}
