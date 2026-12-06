import base64
import gzip
import os
from tempfile import NamedTemporaryFile

from django.contrib.auth.password_validation import validate_password
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import User


class Command(BaseCommand):
    help = 'Create the first administrator for an empty deployment.'

    @transaction.atomic
    def handle(self, *args, **options):
        if User.objects.filter(role=User.Role.SUPERADMIN).exists():
            return
        if User.objects.exists():
            raise CommandError('Bootstrap requires an empty user database.')
        password = os.environ.get('ANNONA_ADMIN_PASSWORD')
        if not password:
            raise CommandError('Set ANNONA_ADMIN_PASSWORD before the initial launch.')
        user = User(username='annona_admin', role=User.Role.SUPERADMIN)
        validate_password(password, user)
        User.objects.create_superuser(
            username=user.username, role=user.role, password=password, is_first_login=False,
        )
        snapshot = os.environ.get('ANNONA_CUTOVER_FIXTURE')
        if snapshot:
            with NamedTemporaryFile(suffix='.json') as fixture:
                fixture.write(gzip.decompress(base64.b64decode(snapshot, validate=True)))
                fixture.flush()
                call_command('loaddata', fixture.name, verbosity=0)
        self.stdout.write(self.style.SUCCESS('Initial administrator created.'))
