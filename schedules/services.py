from datetime import date

from .models import OfficeSchedule, ScheduleException


def get_effective_schedule(office, target_date):
    """
    Возвращает расписание офиса на дату.
    Исключение конкретной даты имеет приоритет над недельным расписанием.
    """

    if not isinstance(target_date, date):
        raise TypeError("target_date должен быть объектом date.")

    exception = ScheduleException.objects.filter(
        office=office,
        date=target_date,
    ).first()

    if exception:
        return {
            "office_id": office.pk,
            "date": target_date,
            "is_working_day": exception.is_working_day,
            "order_open_time": exception.order_open_time,
            "order_close_time": exception.order_close_time,
            "planned_delivery_time": exception.planned_delivery_time,
            "source": "exception",
        }

    schedule = OfficeSchedule.objects.filter(
        office=office,
        weekday=target_date.weekday(),
    ).first()

    if not schedule:
        return {
            "office_id": office.pk,
            "date": target_date,
            "is_working_day": False,
            "order_open_time": None,
            "order_close_time": None,
            "planned_delivery_time": None,
            "source": "none",
        }

    return {
        "office_id": office.pk,
        "date": target_date,
        "is_working_day": schedule.is_working_day,
        "order_open_time": schedule.order_open_time,
        "order_close_time": schedule.order_close_time,
        "planned_delivery_time": schedule.planned_delivery_time,
        "source": "weekly_schedule",
    }