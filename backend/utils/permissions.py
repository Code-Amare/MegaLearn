from django.middleware.csrf import CsrfViewMiddleware
from rest_framework.permissions import BasePermission
from rest_framework.authentication import SessionAuthentication
from .is_authenticated import is_authenticated_cookie


class CsrfExemptMixin(BasePermission):
    # this permission class automatically checks the CSRF token.

    def has_permission(self, request, view):
        if request.method in ("POST", "GET", "PUT", "PATCH", "DELETE"):
            # Middleware requires a get_response callable
            reason = CsrfViewMiddleware(lambda r: None).process_view(
                request, None, (), {}
            )
            if reason:
                return False
        return True


def RolePermissionFactory(allowed_roles):
    class RolePermission(BasePermission):

        def has_permission(self, request, view):
            # print(request.user)
            return request.user.is_authenticated and request.user.role in allowed_roles

    return RolePermission


class IsNotRestricted(BasePermission):
    message = "Your account is restricted and cannot access this resource."

    def has_permission(self, request, view):
        is_authenticated, user = is_authenticated_cookie(request)
        if not is_authenticated:
            return None
        return not user.is_restricted
