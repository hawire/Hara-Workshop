import re
from rest_framework.exceptions import ValidationError

def normalize_phone_number(phone_str: str) -> str:
    """
    Normalizes a phone number to standard Ethiopian/E.164 canonical format (+251...).
    Accepts:
      +251911234567 -> +251911234567
      251911234567  -> +251911234567
      00251911234567-> +251911234567
      0911234567    -> +251911234567
      911234567     -> +251911234567
      0712345678    -> +251712345678 (Safaricom Ethiopia)
      +251 911 234 567 -> +251911234567
      0911-234-567  -> +251911234567
    """
    if not phone_str:
        return None

    raw = str(phone_str).strip()
    if not raw:
        return None

    # Remove formatting characters: spaces, hyphens, parentheses, periods, slashes
    cleaned = re.sub(r'[\s\-\(\)\.\/]', '', raw)

    # 1. Handle Ethiopian national formats
    if cleaned.startswith('00251'):
        cleaned = '+' + cleaned[2:]
    elif cleaned.startswith('251') and len(cleaned) == 12:
        cleaned = '+' + cleaned
    elif cleaned.startswith('0') and len(cleaned) == 10:
        cleaned = '+251' + cleaned[1:]
    elif (cleaned.startswith('9') or cleaned.startswith('7')) and len(cleaned) == 9:
        cleaned = '+251' + cleaned
    elif cleaned.startswith('1') and len(cleaned) == 9:
        cleaned = '+251' + cleaned

    if cleaned.startswith('251') and len(cleaned) == 12:
        cleaned = '+' + cleaned

    ethiopian_regex = r'^\+251[1-9]\d{8}$'
    if re.match(ethiopian_regex, cleaned):
        return cleaned

    intl_regex = r'^\+[1-9]\d{7,14}$'
    if re.match(intl_regex, cleaned):
        return cleaned

    raise ValidationError('Please enter a valid phone number (e.g. 0911234567 or +251911234567).')

DEMO_ADMIN_EMAIL = 'admin@haraworkshop.com'


def normalize_email_address(email_str: str) -> str:
    """
    Normalizes email by trimming whitespace and converting to lowercase.
    """
    if not email_str:
        return ''
    return str(email_str).strip().lower()


def is_demo_admin_email(email_str: str | None) -> bool:
    return normalize_email_address(email_str or '') == DEMO_ADMIN_EMAIL


def is_demo_admin_blocked(user_or_email) -> bool:
    """
    Returns True when the target user/email is the seeded demo administrator
    (admin@haraworkshop.com), which must be blocked from authenticating or using
    admin privileges both before and after production manager initialization.
    """
    if user_or_email is None:
        return False
    email = getattr(user_or_email, 'email', user_or_email)
    return is_demo_admin_email(email)


def deactivate_demo_admin_and_revoke_tokens() -> tuple[bool, int]:
    """
    Deactivates the seeded demo admin@haraworkshop.com account, strips all admin
    privileges, sets an unusable password, and blacklists any outstanding JWT
    refresh tokens belonging to that account.
    """
    from rest_framework_simplejwt.token_blacklist.models import (
        BlacklistedToken,
        OutstandingToken,
    )
    from .models import User, UserRole

    demo_admin = User.objects.filter(email__iexact=DEMO_ADMIN_EMAIL).first()
    if not demo_admin:
        return False, 0

    demo_admin.is_active = False
    demo_admin.is_staff = False
    demo_admin.is_superuser = False
    demo_admin.role = UserRole.CUSTOMER
    demo_admin.set_unusable_password()
    demo_admin.save(
        update_fields=['is_active', 'is_staff', 'is_superuser', 'role', 'password']
    )

    revoked_count = 0
    for outstanding in OutstandingToken.objects.filter(user=demo_admin):
        _, created = BlacklistedToken.objects.get_or_create(token=outstanding)
        if created:
            revoked_count += 1

    return True, revoked_count


def lock_manager_initialization_state(manager_email: str, state=None):
    """
    Persists the singleton ManagerInitializationState lock in PostgreSQL.
    Must be called inside transaction.atomic().
    """
    from django.utils import timezone
    from .models import ManagerInitializationState

    if state is None:
        state, _ = ManagerInitializationState.objects.select_for_update().get_or_create(pk=1)
    state.is_initialized = True
    state.initialized_at = timezone.now()
    state.initialized_by_email = normalize_email_address(manager_email)
    state.save()
    return state
