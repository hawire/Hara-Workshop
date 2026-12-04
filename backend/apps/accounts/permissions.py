from rest_framework import permissions
from .models import UserRole
from .utils import is_demo_admin_blocked


class IsAdmin(permissions.BasePermission):
    """
    Allows access only to active, non-demo authenticated Admin users
    (role=ADMIN, is_superuser, or is_staff).
    """
    def has_permission(self, request, view):
        user = getattr(request, 'user', None)
        return bool(
            user and
            user.is_authenticated and
            user.is_active and
            not is_demo_admin_blocked(user) and
            (user.role == UserRole.ADMIN or user.is_superuser or user.is_staff)
        )


class IsCustomer(permissions.BasePermission):
    """
    Allows access only to authenticated Customer users.
    """
    def has_permission(self, request, view):
        return bool(
            request.user and
            request.user.is_authenticated and
            request.user.is_active and
            request.user.role == UserRole.CUSTOMER
        )


class IsOwnerOrAdmin(permissions.BasePermission):
    """
    Allows full access to active non-demo Admins, and restricts Customers strictly to objects they own.
    """
    def has_permission(self, request, view):
        user = getattr(request, 'user', None)
        return bool(user and user.is_authenticated and user.is_active and not is_demo_admin_blocked(user))

    def has_object_permission(self, request, view, obj):
        user = getattr(request, 'user', None)
        if not user or not user.is_authenticated or not user.is_active or is_demo_admin_blocked(user):
            return False
        # Admins have full access to all objects
        if user.role == UserRole.ADMIN or user.is_superuser or user.is_staff:
            return True
        # Customer ownership validation
        if user.role == UserRole.CUSTOMER:
            if hasattr(obj, 'customer'):
                return obj.customer == user
            if hasattr(obj, 'user'):
                return obj.user == user
            if hasattr(obj, 'order') and hasattr(obj.order, 'customer'):
                return obj.order.customer == user
        return False

# Aliases to guarantee 100% backward-compatibility across all existing app viewsets
IsStaffUser = IsAdmin
IsManagerOrAdmin = IsAdmin
IsSuperAdmin = IsAdmin
IsProductionStaff = IsAdmin
IsSalesOrManager = IsAdmin
IsAccountant = IsAdmin
IsOwnerOrStaff = IsOwnerOrAdmin
