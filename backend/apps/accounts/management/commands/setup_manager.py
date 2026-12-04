import os
from django.core.management.base import BaseCommand, CommandError
from apps.accounts.models import User, UserRole
from apps.accounts.utils import normalize_email_address


class Command(BaseCommand):
    help = 'Creates or updates the single authorized Workshop Manager (ADMIN) account from arguments or environment variables.'

    def add_arguments(self, parser):
        parser.add_argument('--email', type=str, help='Manager email address (defaults to MANAGER_EMAIL env var)')
        parser.add_argument('--password', type=str, help='Manager password (defaults to MANAGER_PASSWORD env var)')
        parser.add_argument('--first-name', type=str, default='Samuel', help='First name')
        parser.add_argument('--last-name', type=str, default='A', help='Last name')

    def handle(self, *args, **options):
        raw_email = (options.get('email') or os.environ.get('MANAGER_EMAIL') or '').strip()
        password = (options.get('password') or os.environ.get('MANAGER_PASSWORD') or '').strip()

        if not raw_email:
            raise CommandError('Manager email is required via --email or MANAGER_EMAIL environment variable.')
        if not password or len(password) < 8:
            raise CommandError('A password of at least 8 characters is required via --password or MANAGER_PASSWORD.')

        email = normalize_email_address(raw_email)
        user, created = User.objects.get_or_create(
            email=email,
            defaults={
                'first_name': options['first_name'],
                'last_name': options['last_name'],
                'role': UserRole.ADMIN,
                'is_staff': True,
                'is_superuser': True,
                'is_active': True,
            },
        )
        user.role = UserRole.ADMIN
        user.is_staff = True
        user.is_superuser = True
        user.is_active = True
        user.set_password(password)
        user.save()

        action_label = 'Created' if created else 'Updated'
        self.stdout.write(self.style.SUCCESS(f'{action_label} authorized manager account: {user.email}'))
