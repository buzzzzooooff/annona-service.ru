import re
import unicodedata

from accounts.models import User


RUSSIAN = dict(zip(
    'абвгдеёжзийклмнопрстуфхцчшщъыьэюя',
    ('a', 'b', 'v', 'g', 'd', 'e', 'e', 'zh', 'z', 'i', 'y', 'k', 'l', 'm', 'n', 'o',
     'p', 'r', 's', 't', 'u', 'f', 'kh', 'ts', 'ch', 'sh', 'shch', '', 'y', '', 'e', 'yu', 'ya'),
    strict=True,
))


def phone_digits(phone):
    return re.sub(r'[^0-9]', '', phone)


def generated_username(first_name, last_name, phone):
    def latin(name):
        text = name.lower().translate(str.maketrans(RUSSIAN))
        text = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode()
        return ''.join(part.capitalize() for part in re.findall(r'[a-z]+', text))

    base = (latin(first_name) + latin(last_name) or 'User')[:130] + phone_digits(phone)[-4:]
    username = base
    suffix = 2
    while User.objects.filter(username__iexact=username).exists():
        username = f'{base}-{suffix}'
        suffix += 1
    return username
