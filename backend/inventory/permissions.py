
from rest_framework.permissions import BasePermission, SAFE_METHODS


class IsAdminOrStaff(BasePermission):
    """
    Allows authenticated users belonging to the Admin or Staff group.
    """

    def has_permission(self, request, view):
        user = request.user

        if not user or not user.is_authenticated:
            return False

        return (
            user.groups.filter(name="Admin").exists()
            or user.groups.filter(name="Staff").exists()
        )


class IsAdminOrReadOnly(BasePermission):
    """
    Admins have full access.
    Staff have read-only access.
    """

    def has_permission(self, request, view):
        user = request.user

        if not user or not user.is_authenticated:
            return False

        if user.groups.filter(name="Admin").exists():
            return True

        if user.groups.filter(name="Staff").exists():
            return request.method in SAFE_METHODS

        return False


class IsAdminUserManagement(BasePermission):
    """
    Only authenticated Admin-group users can manage user accounts.
    """

    def has_permission(self, request, view):
        user = request.user

        return (
            user
            and user.is_authenticated
            and user.groups.filter(name="Admin").exists()
        )
