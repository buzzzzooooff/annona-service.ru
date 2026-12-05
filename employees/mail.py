import logging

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
