import os
from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email
from django.db import transaction
from django.db.models import Q
from apps.accounts.models import ManagerInitializationState, User, UserRole
from apps.accounts.utils import (
    deactivate_demo_admin_and_revoke_tokens,
    lock_manager_initialization_state,
    normalize_email_address,
)
from apps.core.models import AuditLog


class Command(BaseCommand):
    help = 'Initializes the single authorized Workshop Manager (ADMIN) account once from arguments or environment variables.'

    def add_arguments(self, parser):
        parser.add_argument('--email', type=str, help='Manager email address (defaults to MANAGER_EMAIL env var)')
        parser.add_argument('--password', type=str, help='Manager password (defaults to MANAGER_PASSWORD env var)')
        parser.add_argument('--first-name', type=str, default='Samuel', help='First name')
        parser.add_argument('--last-name', type=str, default='A', help='Last name')

    def handle(self, *args, **options):
        raw_email = (options.get('email') or os.environ.get('MANAGER_EMAIL') or '').strip()
        password = str(options.get('password') or os.environ.get('MANAGER_PASSWORD') or '')
        first_name = (options.get('first_name') or 'Samuel').strip()[:150] or 'Samuel'
        last_name = (options.get('last_name') or 'A').strip()[:150] or 'A'

        if not raw_email:
            raise CommandError('Manager email is required via --email or MANAGER_EMAIL environment variable.')
        if not password or len(password) > 128:
            raise CommandError('A valid password (1-128 characters) is required via --password or MANAGER_PASSWORD.')

        try:
            validate_email(raw_email)
        except DjangoValidationError as exc:
            raise CommandError('Please provide a valid manager email address.') from exc

        email = normalize_email_address(raw_email)

        with transaction.atomic():
            state, _ = ManagerInitializationState.objects.select_for_update().get_or_create(pk=1)
            if state.is_initialized:
                raise CommandError(
                    'Manager initialization has already been completed and is permanently locked.'
                )

            existing_real_managers = User.objects.filter(
                Q(role=UserRole.ADMIN) | Q(is_superuser=True) | Q(is_staff=True)
            ).exclude(email__iexact='admin@haraworkshop.com')
            if existing_real_managers.exists():
                raise CommandError(
                    'A manager account already exists. Initialization cannot create additional managers or reset existing passwords.'
                )

            if email == 'admin@haraworkshop.com' or User.objects.filter(email__iexact=email).exists():
                raise CommandError(
                    'An account with this email already exists. Use a unique manager email.'
                )

            restricted_email = (getattr(settings, 'ADMIN_MANAGER_EMAIL', '') or '').strip().lower()
            if restricted_email and email != restricted_email:
                raise CommandError(
                    'Email does not match the configured ADMIN_MANAGER_EMAIL restriction.'
                )

            candidate_user = User(email=email, first_name=first_name, last_name=last_name)
            try:
                validate_password(password, user=candidate_user)
            except DjangoValidationError as exc:
                raise CommandError(' '.join(exc.messages)) from exc

            user = User.objects.create_superuser(
                email=email,
                password=password,
                first_name=first_name,
                last_name=last_name,
            )

            demo_deactivated, revoked_tokens = deactivate_demo_admin_and_revoke_tokens()
            lock_manager_initialization_state(user.email, state=state)

            try:
                with transaction.atomic():
                    AuditLog.objects.create(
                        user=user,
                        action='CREATE',
                        resource='ManagerInitialization',
                        resource_id=str(user.id),
                        metadata={
                            'email': user.email,
                            'source': 'cli',
                            'demo_admin_deactivated': demo_deactivated,
                            'revoked_demo_tokens': revoked_tokens,
                        },
                    )
            except Exception:
                pass

        self.stdout.write(self.style.SUCCESS(f'Initialized authorized manager account: {user.email}'))
