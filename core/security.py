"""
Security, Aadhaar KYC validation/hashing, UTR validation, and JWT/Session auth helpers.
Never stores or returns raw Aadhaar numbers.
"""

import base64
import hashlib
import hmac
import json
import re
import time
from functools import wraps
from typing import Any, Callable, Optional, Tuple

from django.conf import settings
from django.contrib.auth import logout
from django.http import JsonResponse
from django.shortcuts import redirect
from django.urls import reverse
from urllib.parse import quote

from .models import User

# Verhoeff tables for Aadhaar checksum inspection
_D_TABLE = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
    [1, 2, 3, 4, 0, 6, 7, 8, 9, 5],
    [2, 3, 4, 0, 1, 7, 8, 9, 5, 6],
    [3, 4, 0, 1, 2, 8, 9, 5, 6, 7],
    [4, 0, 1, 2, 3, 9, 5, 6, 7, 8],
    [5, 9, 8, 7, 6, 0, 4, 3, 2, 1],
    [6, 5, 9, 8, 7, 1, 0, 4, 3, 2],
    [7, 6, 5, 9, 8, 2, 1, 0, 4, 3],
    [8, 7, 6, 5, 9, 3, 2, 1, 0, 4],
    [9, 8, 7, 6, 5, 4, 3, 2, 1, 0],
]
_P_TABLE = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
    [1, 5, 7, 6, 2, 8, 3, 0, 9, 4],
    [5, 8, 0, 3, 7, 9, 6, 1, 4, 2],
    [8, 9, 1, 6, 0, 4, 3, 5, 2, 7],
    [9, 4, 5, 3, 1, 2, 6, 8, 7, 0],
    [4, 2, 8, 6, 5, 7, 3, 9, 0, 1],
    [2, 7, 9, 3, 8, 0, 6, 4, 1, 5],
    [7, 0, 4, 6, 9, 1, 3, 2, 5, 8],
]


def verify_verhoeff(digits: str) -> bool:
    """Checks UIDAI Verhoeff checksum on a 12-digit Aadhaar string."""
    if not digits.isdigit():
        return False
    c = 0
    for idx, ch in enumerate(reversed(digits)):
        c = _D_TABLE[c][_P_TABLE[idx % 8][int(ch)]]
    return c == 0


def normalize_mobile(raw_mobile: str) -> str:
    """Normalizes an Indian mobile number to 10 digits."""
    cleaned = re.sub(r"\D", "", (raw_mobile or "").strip())
    if len(cleaned) == 12 and cleaned.startswith("91"):
        cleaned = cleaned[2:]
    elif len(cleaned) == 11 and cleaned.startswith("0"):
        cleaned = cleaned[1:]
    return cleaned


def validate_mobile(raw_mobile: str) -> Tuple[bool, str, str]:
    """Returns (is_valid, normalized_mobile, error_message)."""
    mobile = normalize_mobile(raw_mobile)
    if not re.fullmatch(r"[6-9]\d{9}", mobile):
        return False, "", "Enter a valid 10-digit Indian mobile number starting with 6-9."
    return True, mobile, ""


def validate_aadhaar(raw_aadhaar: str) -> Tuple[bool, str, bool, str]:
    """
    Validates a 12-digit Aadhaar number.
    Returns (is_valid, cleaned_12_digits, verhoeff_ok, error_message).
    """
    cleaned = re.sub(r"[\s-]", "", (raw_aadhaar or "").strip())
    if not re.fullmatch(r"\d{12}", cleaned):
        return False, "", False, "Aadhaar number must be exactly 12 digits."
    if len(set(cleaned)) == 1:
        return False, "", False, "Aadhaar number cannot consist of a single repeated digit."
    if cleaned[0] in ("0", "1"):
        return False, "", False, "Aadhaar number cannot start with 0 or 1."
    verhoeff_ok = verify_verhoeff(cleaned)
    if not settings.SANDBOX_MODE and not verhoeff_ok:
        return False, "", False, "Invalid Aadhaar checksum."
    return True, cleaned, verhoeff_ok, ""


def hash_aadhaar(cleaned_aadhaar: str) -> str:
    """Returns a keyed SHA-256 hex digest of the Aadhaar number."""
    return hmac.new(
        settings.SECRET_KEY.encode("utf-8"),
        f"aadhaar:{cleaned_aadhaar}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def hash_otp(mobile: str, otp: str) -> str:
    """Returns a keyed SHA-256 hex digest of the OTP tied to mobile."""
    return hmac.new(
        settings.SECRET_KEY.encode("utf-8"),
        f"otp:{mobile}:{otp}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def validate_utr_number(raw_utr: str) -> Tuple[bool, str, str]:
    """Validates bank/UPI UTR reference (10-24 uppercase alphanumeric characters)."""
    cleaned = re.sub(r"\s+", "", (raw_utr or "").strip().upper())
    if not re.fullmatch(r"[A-Z0-9]{10,24}", cleaned):
        return False, "", "UTR number must be 10 to 24 alphanumeric characters (e.g., 431298765432 or UTR202611309812)."
    return True, cleaned, ""


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def create_access_token(user: User, ttl_seconds: int = 86400) -> str:
    """Creates a signed HS256 JWT for API clients."""
    header = _b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode("utf-8"))
    now = int(time.time())
    payload = _b64url_encode(
        json.dumps(
            {
                "sub": user.id,
                "role": user.role,
                "name": user.full_name or user.username,
                "iat": now,
                "exp": now + ttl_seconds,
            },
            separators=(",", ":"),
        ).encode("utf-8")
    )
    signing_input = f"{header}.{payload}".encode("ascii")
    sig = hmac.new(settings.SECRET_KEY.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header}.{payload}.{_b64url_encode(sig)}"


def decode_access_token(token: str) -> Optional[dict[str, Any]]:
    """Verifies and decodes an HS256 JWT; returns payload dict or None."""
    try:
        parts = token.split(".")
        if len(parts) != 3:
            return None
        header_b64, payload_b64, sig_b64 = parts
        signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
        expected_sig = hmac.new(settings.SECRET_KEY.encode("utf-8"), signing_input, hashlib.sha256).digest()
        actual_sig = _b64url_decode(sig_b64)
        if not hmac.compare_digest(expected_sig, actual_sig):
            return None
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        if payload.get("exp", 0) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


def get_request_user(request) -> Optional[User]:
    """Resolves the authenticated User from either Django session or Bearer JWT."""
    if getattr(request, "user", None) and request.user.is_authenticated:
        return request.user
    auth_header = request.META.get("HTTP_AUTHORIZATION", "")
    if auth_header.startswith("Bearer "):
        token = auth_header[7:].strip()
        payload = decode_access_token(token)
        if payload and payload.get("sub"):
            return User.objects.filter(id=payload["sub"], is_active=True).first()
    return None


def api_role_required(*allowed_roles: str) -> Callable:
    """Decorator for JSON API views checking session/JWT auth and allowed roles."""
    def decorator(view_func: Callable) -> Callable:
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            user = get_request_user(request)
            if not user:
                return JsonResponse({"error": "Authentication required."}, status=401)
            if user.is_suspended:
                return JsonResponse({"error": "Account is suspended. Contact Admin."}, status=403)
            if allowed_roles and user.role not in allowed_roles:
                return JsonResponse(
                    {"error": f"Access denied for role '{user.role}'. Required: {', '.join(allowed_roles)}."},
                    status=403,
                )
            request.api_user = user
            return view_func(request, *args, **kwargs)
        return wrapper
    return decorator


def get_dashboard_url_for_role(role: str) -> str:
    return {
        User.Role.FARMER: "/farmer/dashboard/",
        User.Role.BUYER: "/buyer/dashboard/",
        User.Role.ADMIN: "/admin/dashboard/",
    }.get(role, "/")


def is_safe_next_url_for_role(next_url: str, role: str) -> bool:
    """Allows relative redirect targets only if authorized for the user's role."""
    if not next_url or not next_url.startswith("/") or next_url.startswith("//"):
        return False
    allowed_prefixes = {
        User.Role.FARMER: ("/farmer/", "/invoices/", "/api/docs/"),
        User.Role.BUYER: ("/buyer/", "/invoices/", "/api/docs/"),
        User.Role.ADMIN: ("/admin/", "/invoices/", "/api/docs/"),
    }.get(role, ())
    return any(next_url.startswith(p) for p in allowed_prefixes)


def page_role_required(expected_role: str) -> Callable:
    """Decorator for HTML dashboard views enforcing role auth & safe redirects."""
    login_routes = {
        User.Role.FARMER: "login_farmer",
        User.Role.BUYER: "login_buyer",
        User.Role.ADMIN: "login_admin",
    }

    def decorator(view_func: Callable) -> Callable:
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            user = request.user
            if not user.is_authenticated:
                login_url = reverse(login_routes.get(expected_role, "landing"))
                full_path = request.get_full_path()
                if is_safe_next_url_for_role(full_path, expected_role):
                    return redirect(f"{login_url}?next={quote(full_path)}")
                return redirect(login_url)
            if user.is_suspended:
                logout(request)
                return redirect("/?suspended=1")
            if user.role != expected_role:
                return redirect(get_dashboard_url_for_role(user.role))
            return view_func(request, *args, **kwargs)
        return wrapper
    return decorator
