from rest_framework import permissions


class IsSpecialist(permissions.BasePermission):
    def has_permission(self, request, view):
        """Kiểm tra người dùng có vai trò chuyên viên."""
        if not request.user or not request.user.is_authenticated:
            return False
        return getattr(request.user, 'user_role', None) == 'specialist'


class IsAdmin(permissions.BasePermission):
    def has_permission(self, request, view):
        """Kiểm tra người dùng có vai trò quản trị viên hoặc superuser."""
        if not request.user or not request.user.is_authenticated:
            return False
        return getattr(request.user, 'user_role', None) == 'admin' or request.user.is_superuser