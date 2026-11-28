
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from employees.models import EmployeeProfile, KitchenOperatorProfile

from .models import Feedback, FeedbackComment, FeedbackStatusHistory


def can_access_feedback(user, feedback):
    """Проверяет, имеет ли пользователь доступ к обращению."""

    if not user.is_authenticated:
        return False

    if user.role == 'superadmin':
        return True

    if user.role == 'employee':
        return feedback.employee_id == user.id

    if user.role == 'operator':
        return KitchenOperatorProfile.objects.filter(
            user=user,
            kitchen__organizations=feedback.organization,
        ).exists()

    return False


def can_manage_feedback(user, feedback):
    """Проверяет, может ли пользователь обрабатывать обращение."""

    if not user.is_authenticated:
        return False

    if user.role == 'superadmin':
        return True

    if user.role != 'operator':
        return False

    return KitchenOperatorProfile.objects.filter(
        user=user,
        kitchen__organizations=feedback.organization,
    ).exists()


@transaction.atomic
def create_feedback(
    employee,
    feedback_type,
    subject,
    message,
):
    """Создаёт обращение сотрудника."""

    if not employee.is_authenticated or employee.role != 'employee':
        raise PermissionDenied(
            'Создавать обращения могут только сотрудники.'
        )

    try:
        profile = EmployeeProfile.objects.select_related(
            'organization',
            'office',
        ).get(user=employee)
    except EmployeeProfile.DoesNotExist:
        raise ValidationError(
            'У сотрудника не заполнен профиль.'
        )

    if profile.office.organization_id != profile.organization_id:
        raise ValidationError(
            'Офис сотрудника не соответствует его организации.'
        )

    feedback = Feedback(
        employee=employee,
        organization=profile.organization,
        office=profile.office,
        feedback_type=feedback_type,
        subject=subject.strip(),
        message=message.strip(),
    )

    feedback.full_clean()
    feedback.save()

    FeedbackStatusHistory.objects.create(
        feedback=feedback,
        old_status='',
        new_status=Feedback.Status.NEW,
        changed_by=employee,
        comment='Обращение создано.',
    )

    return feedback


@transaction.atomic
def add_feedback_comment(
    user,
    feedback,
    message,
    is_internal=False,
):
    """Добавляет комментарий к обращению."""

    if not can_access_feedback(user, feedback):
        raise PermissionDenied(
            'У вас нет доступа к этому обращению.'
        )

    if is_internal and user.role not in ('operator', 'superadmin'):
        raise PermissionDenied(
            'Внутренние комментарии доступны только операторам.'
        )

    message = message.strip()

    if not message:
        raise ValidationError(
            'Текст комментария не может быть пустым.'
        )

    comment = FeedbackComment(
        feedback=feedback,
        author=user,
        message=message,
        is_internal=is_internal,
    )

    comment.full_clean()
    comment.save()

    return comment


@transaction.atomic
def change_feedback_status(
    user,
    feedback,
    new_status,
    comment='',
):
    """Изменяет статус обращения и сохраняет историю."""

    if not can_manage_feedback(user, feedback):
        raise PermissionDenied(
            'У вас нет прав на изменение статуса обращения.'
        )

    valid_statuses = dict(Feedback.Status.choices)

    if new_status not in valid_statuses:
        raise ValidationError(
            'Указан неизвестный статус обращения.'
        )

    allowed_transitions = {
        Feedback.Status.NEW: {
            Feedback.Status.IN_PROGRESS,
            Feedback.Status.CLOSED,
        },
        Feedback.Status.IN_PROGRESS: {
            Feedback.Status.WAITING,
            Feedback.Status.RESOLVED,
            Feedback.Status.CLOSED,
        },
        Feedback.Status.WAITING: {
            Feedback.Status.IN_PROGRESS,
            Feedback.Status.RESOLVED,
            Feedback.Status.CLOSED,
        },
        Feedback.Status.RESOLVED: {
            Feedback.Status.IN_PROGRESS,
            Feedback.Status.CLOSED,
        },
        Feedback.Status.CLOSED: set(),
    }

    old_status = feedback.status

    if new_status == old_status:
        raise ValidationError(
            'Обращение уже находится в этом статусе.'
        )

    if new_status not in allowed_transitions[old_status]:
        raise ValidationError(
            'Переход между этими статусами запрещён.'
        )

    feedback.status = new_status

    if new_status == Feedback.Status.RESOLVED:
        feedback.resolved_at = timezone.now()
    elif old_status == Feedback.Status.RESOLVED:
        feedback.resolved_at = None

    feedback.full_clean()
    feedback.save(
        update_fields=[
            'status',
            'resolved_at',
            'updated_at',
        ]
    )

    FeedbackStatusHistory.objects.create(
        feedback=feedback,
        old_status=old_status,
        new_status=new_status,
        changed_by=user,
        comment=comment.strip(),
    )

    return feedback


@transaction.atomic
def assign_feedback_operator(
    user,
    feedback,
    operator,
):
    """Назначает обращение оператору кухни."""

    if not can_manage_feedback(user, feedback):
        raise PermissionDenied(
            'У вас нет прав на назначение оператора.'
        )

    if operator.role != 'operator':
        raise ValidationError(
            'Назначить можно только пользователя с ролью оператора.'
        )

    operator_profile = KitchenOperatorProfile.objects.filter(
        user=operator,
        kitchen__organizations=feedback.organization,
    ).first()

    if operator_profile is None:
        raise ValidationError(
            'Оператор не обслуживает организацию этого обращения.'
        )

    feedback.assigned_operator = operator
    feedback.full_clean()
    feedback.save(
        update_fields=[
            'assigned_operator',
            'updated_at',
        ]
    )

    return feedback
