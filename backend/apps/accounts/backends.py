from django.contrib.auth.backends import ModelBackend
from .utils import is_demo_admin_blocked


class SecureModelBackend(ModelBackend):
    """
    Extends Django's ModelBackend to prevent the seeded demo administrator
    account (admin@haraworkshop.com) from authenticating through any
    Django authentication path (including /admin/ and /api/auth/login/).
    """

    def user_can_authenticate(self, user):
        if not super().user_can_authenticate(user):
            return False
        if is_demo_admin_blocked(user):
            return False
        return True
