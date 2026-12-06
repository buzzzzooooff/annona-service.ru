import base64

from cryptography.fernet import Fernet, InvalidToken
from django.utils.crypto import salted_hmac


def _cipher():
    key = salted_hmac('annona.employee-temporary-password.v1', '', algorithm='sha256').digest()
    return Fernet(base64.urlsafe_b64encode(key))


def encrypt_temporary_password(password):
    return _cipher().encrypt(password.encode()).decode('ascii')


def read_temporary_password(user):
    if not user.is_first_login or not user.temporary_password_ciphertext:
        return None
    try:
        password = _cipher().decrypt(user.temporary_password_ciphertext.encode()).decode()
    except (InvalidToken, ValueError):
        return None
    return password
