"""
HTML page views for AI-KrishiSeva:
- Session-aware Landing Page (redirects authenticated users to their role dashboard)
- Separate Login / Registration pages for Farmer, Buyer, and Admin
- Separate Role-Protected Dashboards for Farmer, Buyer, and Admin
- Protected Media Serving for Buyer Payment Screenshots
- Automated Printable Invoices & API Documentation
"""

import mimetypes
from pathlib import Path

from django.conf import settings
from django.contrib.auth import logout
from django.http import FileResponse, Http404, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.csrf import ensure_csrf_cookie

from ai_ml.languages import SCHEDULED_LANGUAGES

from .models import CropListing, EquipmentOrder, Transaction, User
from .reporting import build_equipment_invoice_context, build_transaction_invoice_context
from .security import get_dashboard_url_for_role, page_role_required


def _redirect_if_authenticated(request):
    """Redirects authenticated users cleanly to their role dashboard; logs out suspended users."""
    user = request.user
    if user.is_authenticated:
        if user.is_suspended:
            logout(request)
            return redirect("/?suspended=1")
        return redirect(get_dashboard_url_for_role(user.role))
    return None


@ensure_csrf_cookie
def landing_page(request):
    redir = _redirect_if_authenticated(request)
    if redir:
        return redir

    open_listings_count = CropListing.objects.filter(status=CropListing.Status.OPEN).count()
    farmers_count = User.objects.filter(role=User.Role.FARMER).count()
    verified_deals_count = Transaction.objects.filter(
        verification_status=Transaction.VerificationStatus.VERIFIED
    ).count()
    return render(
        request,
        "landing.html",
        {
            "open_listings_count": open_listings_count,
            "farmers_count": farmers_count,
            "verified_deals_count": verified_deals_count,
            "languages_count": len(SCHEDULED_LANGUAGES),
            "suspended_notice": request.GET.get("suspended") == "1",
        },
    )


@ensure_csrf_cookie
def login_farmer_page(request):
    redir = _redirect_if_authenticated(request)
    if redir:
        return redir
    return render(
        request,
        "auth/login_otp.html",
        {
            "role": "farmer",
            "role_title": "Farmer Portal",
            "accent": "emerald",
            "mode": "login",
            "sandbox_mode": settings.SANDBOX_MODE,
            "languages": SCHEDULED_LANGUAGES,
            "demo_mobile": "9876543210",
            "demo_aadhaar": "234567890123",
            "next_url": request.GET.get("next", ""),
        },
    )


@ensure_csrf_cookie
def register_farmer_page(request):
    redir = _redirect_if_authenticated(request)
    if redir:
        return redir
    return render(
        request,
        "auth/login_otp.html",
        {
            "role": "farmer",
            "role_title": "Farmer Free Registration",
            "accent": "emerald",
            "mode": "register",
            "sandbox_mode": settings.SANDBOX_MODE,
            "languages": SCHEDULED_LANGUAGES,
            "demo_mobile": "",
            "demo_aadhaar": "",
            "next_url": request.GET.get("next", ""),
        },
    )


@ensure_csrf_cookie
def login_buyer_page(request):
    redir = _redirect_if_authenticated(request)
    if redir:
        return redir
    return render(
        request,
        "auth/login_otp.html",
        {
            "role": "buyer",
            "role_title": "Buyer Portal",
            "accent": "amber",
            "mode": "login",
            "sandbox_mode": settings.SANDBOX_MODE,
            "languages": SCHEDULED_LANGUAGES,
            "demo_mobile": "9845011223",
            "demo_aadhaar": "345678901234",
            "next_url": request.GET.get("next", ""),
        },
    )


@ensure_csrf_cookie
def register_buyer_page(request):
    redir = _redirect_if_authenticated(request)
    if redir:
        return redir
    return render(
        request,
        "auth/login_otp.html",
        {
            "role": "buyer",
            "role_title": "Buyer Registration",
            "accent": "amber",
            "mode": "register",
            "sandbox_mode": settings.SANDBOX_MODE,
            "languages": SCHEDULED_LANGUAGES,
            "demo_mobile": "",
            "demo_aadhaar": "",
            "next_url": request.GET.get("next", ""),
        },
    )


@ensure_csrf_cookie
def login_admin_page(request):
    redir = _redirect_if_authenticated(request)
    if redir:
        return redir
    return render(
        request,
        "auth/login_admin.html",
        {
            "sandbox_mode": settings.SANDBOX_MODE,
            "next_url": request.GET.get("next", ""),
        },
    )


@ensure_csrf_cookie
@page_role_required(User.Role.FARMER)
def farmer_dashboard_page(request):
    return render(
        request,
        "dashboards/farmer_dashboard.html",
        {"user": request.user, "languages": SCHEDULED_LANGUAGES},
    )


@ensure_csrf_cookie
@page_role_required(User.Role.BUYER)
def buyer_dashboard_page(request):
    return render(
        request,
        "dashboards/buyer_dashboard.html",
        {"user": request.user, "languages": SCHEDULED_LANGUAGES},
    )


@ensure_csrf_cookie
@page_role_required(User.Role.ADMIN)
def admin_dashboard_page(request):
    return render(
        request,
        "dashboards/admin_dashboard.html",
        {"user": request.user, "languages": SCHEDULED_LANGUAGES},
    )


@ensure_csrf_cookie
def api_docs_page(request):
    return render(request, "api_docs.html")


def transaction_invoice_page(request, tx_id: int):
    if not request.user.is_authenticated:
        return redirect("landing")
    tx = get_object_or_404(
        Transaction.objects.select_related("listing", "farmer", "buyer", "verified_by"),
        id=tx_id,
    )
    if request.user.role != User.Role.ADMIN and request.user.id not in (tx.farmer_id, tx.buyer_id):
        return HttpResponseForbidden("You do not have permission to view this invoice.")
    return render(request, "invoices/invoice_transaction.html", build_transaction_invoice_context(tx))


def equipment_invoice_page(request, order_id: int):
    if not request.user.is_authenticated:
        return redirect("landing")
    order = get_object_or_404(EquipmentOrder.objects.select_related("item", "user"), id=order_id)
    if request.user.role != User.Role.ADMIN and request.user.id != order.user_id:
        return HttpResponseForbidden("You do not have permission to view this invoice.")
    return render(request, "invoices/invoice_equipment.html", build_equipment_invoice_context(order))


def protected_media_view(request, file_path: str):
    """
    Serves uploaded media safely:
    - payment_proofs/ screenshots are restricted strictly to Admin or the deal's Farmer/Buyer.
    - crops/ and equipment/ images are public marketplace assets.
    """
    media_root = Path(settings.MEDIA_ROOT).resolve()
    target = (media_root / file_path).resolve()
    if not str(target).startswith(str(media_root)) or not target.is_file():
        raise Http404("Media file not found.")

    rel_norm = file_path.replace("\\", "/").lstrip("/")
    if rel_norm.startswith("payment_proofs/"):
        user = request.user
        if not user.is_authenticated or user.is_suspended:
            return HttpResponseForbidden("Authentication required to view payment screenshots.")
        if user.role != User.Role.ADMIN:
            tx = Transaction.objects.filter(payment_screenshot=rel_norm).first()
            if not tx or user.id not in (tx.farmer_id, tx.buyer_id):
                return HttpResponseForbidden("You are not authorized to access this payment screenshot.")

    content_type, _ = mimetypes.guess_type(str(target))
    return FileResponse(open(target, "rb"), content_type=content_type or "application/octet-stream")
