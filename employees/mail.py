import logging
from smtplib import SMTPRecipientsRefused

from django.core.mail.backends.console import EmailBackend as ConsoleBackend
from django.core.mail import get_connection

from django.conf import settings
from django.core.mail import send_mail


logger = logging.getLogger(__name__)


def send_employee_invitation(email, card, first_name='', *, fail_silently=True):
    url = f"{settings.FRONTEND_URL.rstrip('/')}/employee/login"
    greeting = f'Здравствуйте, {first_name}!' if first_name else 'Здравствуйте!'
    message = (
        f'{greeting}\n\n'
        'Для вас создана учётная запись в сервисе корпоративного питания «Аннона Сервис».\n\n'
        f'Номер карты клиента: {card}\n'
        f'Вход для сотрудников: {url}\n\n'
        'Введите номер карты и временный пароль, который вы получили у администратора. '
        'При первом входе задайте свой пароль и подтвердите согласие на обработку персональных данных.\n\n'
        'Если вы забыли пароль, воспользуйтесь ссылкой «Забыли пароль?» на странице входа.\n\n'
        'Команда «Аннона Сервис»'
    )

    try:
        return send_mail('Вход в «Аннона Сервис»', message, settings.DEFAULT_FROM_EMAIL, [email])
    except Exception:
        if not fail_silently:
            raise
        logger.exception('Не удалось отправить приглашение сотруднику.')
        return 0


def employee_invitation_result(profile):
    email = profile.user.email
    if not email:
        return {'status': 'not_requested', 'message': 'Приглашение не отправлено. Электронная почта не указана.'}

    try:
        connection = get_connection()
        if isinstance(connection, ConsoleBackend):
            return {'status': 'failed', 'message': 'Отправка писем на сервере не настроена.'}
        sent = send_employee_invitation(
            email, profile.employee_number, profile.user.first_name, fail_silently=False,
        )
        if sent:
            return {'status': 'sent', 'message': f'Приглашение отправлено на {email}.'}
    except SMTPRecipientsRefused as exc:
        for code, reason in exc.recipients.values():
            if code == 550 and b'5.1.1' in reason:
                return {'status': 'rejected', 'message': f'Почтовый сервер сообщил, что ящик {email} не найден. Проверьте адрес.'}
        return {'status': 'rejected', 'message': f'Почтовый сервер отклонил письмо на {email}. Проверьте адрес или повторите позже.'}
    except (OSError, ValueError):
        logger.warning('Сбой SMTP при отправке приглашения сотруднику.', exc_info=True)
    return {'status': 'failed', 'message': 'Не удалось отправить приглашение. Повторите отправку из карточки сотрудника.'}
