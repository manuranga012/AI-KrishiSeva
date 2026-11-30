"""
Security middlewares for AI-KrishiSeva:
1. BearerJWTExemptCSRFMiddleware: allows stateless Bearer JWT API requests without
   disabling Django CSRF protection for browser session requests.
2. SuspendedUserSessionMiddleware: invalidates sessions for users suspended by Admin.
"""

from django.contrib.auth import logout
from django.http import JsonResponse
from django.shortcuts import redirect

from .security import decode_access_token


class BearerJWTExemptCSRFMiddleware:
    """Exempts CSRF only when a valid Bearer JWT is supplied without a session cookie."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        auth_header = request.META.get("HTTP_AUTHORIZATION", "")
        has_session_cookie = bool(request.COOKIES.get("sessionid"))
        if auth_header.startswith("Bearer ") and not has_session_cookie:
            token = auth_header[7:].strip()
            if decode_access_token(token):
                request._dont_enforce_csrf_checks = True
        return self.get_response(request)


class SuspendedUserSessionMiddleware:
    """Blocks and logs out any authenticated user marked is_suspended."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user and user.is_authenticated and getattr(user, "is_suspended", False):
            logout(request)
            if request.path.startswith("/api/"):
                return JsonResponse({"error": "Account suspended by Admin."}, status=403)
            return redirect("/?suspended=1")
        return self.get_response(request)
