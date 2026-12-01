"""
REST API & Real-Time SSE endpoints for AgriConnect AI.
Supports both Django Session cookies (dashboards) and HS256 Bearer JWT (API clients).
"""

import json
import re
import secrets
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.core.paginator import Paginator
from django.db import IntegrityError
from django.db.models import Avg, Count, F, Min, Max, Q, Sum
from django.http import JsonResponse, StreamingHttpResponse
from django.utils import timezone
from django.utils.text import slugify
from django.views.decorators.http import require_GET, require_http_methods

from ai_ml.ai_agent import _detect_crop, generate_ai_reply
from ai_ml.demand_forecaster import get_demand_dashboard_data, resolve_market_mode
from ai_ml.languages import SCHEDULED_LANGUAGES
from ai_ml.market_sync import get_market_sync_status, import_official_file, sync_market_prices
from ai_ml.ml_predictor import DEFAULT_CROP_BASELINES, predict_crop_price

from .demo_data import ensure_crop_categories_seeded, load_demo_dataset, reset_demo_dataset
from .models import (
    AdminAuditLog,
    Bid,
    CropCategory,
    CropListing,
    CropSubcategory,
    EquipmentItem,
    EquipmentOrder,
    FarmerWithdrawal,
    MarketPriceRecord,
    Notification,
    OTPChallenge,
    RewardPointLedger,
    SearchQueryStat,
    Transaction,
    User,
    Wallet,
    WalletTransaction,
)
from .realtime import event_bus
from .reporting import generate_report_data, render_csv_response
from .security import (
    api_role_required,
    create_access_token,
    get_request_user,
    hash_aadhaar,
    hash_otp,
    validate_aadhaar,
    validate_mobile,
)
from .services import (
    _validate_image_file,
    accept_bid,
    admin_verify_payment_proof,
    award_points,
    create_notification,
    get_farmer_earnings_summary,
    get_or_create_wallet,
    log_admin_action,
    notify_admins,
    place_live_bid,
    purchase_equipment,
    reject_bid,
    request_farmer_withdrawal,
    serialize_bid,
    serialize_listing,
    serialize_transaction,
    serialize_withdrawal,
    submit_payment_proof,
    wallet_refund,
    wallet_topup,
)


def _json_body(request) -> dict:
    if not request.body:
        return {}
    try:
        return json.loads(request.body.decode("utf-8"))
    except Exception:
        return {}


def _serialize_user(user: User) -> dict:
    wallet_balance = 0.0
    if user.role == User.Role.BUYER:
        wallet = Wallet.objects.filter(buyer=user).first()
        wallet_balance = float(wallet.balance) if wallet else 0.0
    return {
        "id": user.id,
        "username": user.username,
        "role": user.role,
        "full_name": user.full_name or user.username,
        "mobile": user.mobile or "",
        "masked_aadhaar": user.masked_aadhaar,
        "aadhaar_verified": user.aadhaar_verified,
        "preferred_language": user.preferred_language,
        "location": user.location,
        "business_name": user.business_name,
        "reward_points": user.reward_points_balance,
        "wallet_balance": wallet_balance,
        "is_suspended": user.is_suspended,
        "is_demo": user.is_demo,
        "created_at": user.created_at.isoformat(),
    }


# ---------------------------------------------------------------------------
# 1. Authentication & Aadhaar + Mobile OTP Endpoints
# ---------------------------------------------------------------------------


@require_http_methods(["POST"])
def api_request_otp(request):
    """
    Step 1 of Farmer/Buyer Login & Registration.
    Requires mobile number, 12-digit Aadhaar card number, and role ('farmer' or 'buyer').
    """
    data = _json_body(request)
    role = (data.get("role") or "").strip().lower()
    mode = (data.get("mode") or "login").strip().lower()

    if role not in (User.Role.FARMER, User.Role.BUYER):
        return JsonResponse({"error": "OTP login is only for Farmer and Buyer accounts."}, status=400)

    ok_mob, mobile, err_mob = validate_mobile(data.get("mobile", ""))
    if not ok_mob:
        return JsonResponse({"error": err_mob}, status=400)

    ok_aadhaar, cleaned_aadhaar, verhoeff_ok, err_aadhaar = validate_aadhaar(data.get("aadhaar_number", ""))
    if not ok_aadhaar:
        return JsonResponse({"error": err_aadhaar}, status=400)

    aadhaar_digest = hash_aadhaar(cleaned_aadhaar)
    existing = User.objects.filter(mobile=mobile).first()

    if mode == "login":
        if not existing:
            return JsonResponse(
                {"error": "No account found with this mobile number. Please register first (100% free for farmers)."},
                status=404,
            )
        if existing.role != role:
            return JsonResponse(
                {"error": f"This mobile number is registered as a {existing.role}. Use the {existing.role} login page."},
                status=403,
            )
        if existing.aadhaar_hash != aadhaar_digest:
            return JsonResponse(
                {"error": "Aadhaar number does not match the registered account for this mobile number."},
                status=401,
            )
        if existing.is_suspended:
            return JsonResponse({"error": "Your account has been suspended by Admin."}, status=403)
    elif mode == "register":
        if existing:
            return JsonResponse(
                {"error": "An account with this mobile number already exists. Please use Login."},
                status=409,
            )
        if User.objects.filter(aadhaar_hash=aadhaar_digest, role=role).exists():
            return JsonResponse(
                {"error": f"This Aadhaar card is already registered for a {role} account."},
                status=409,
            )
    else:
        return JsonResponse({"error": "Invalid auth mode. Use 'login' or 'register'."}, status=400)

    # Rate-limit OTP requests (max 5 per 10 minutes per mobile)
    recent_otps = OTPChallenge.objects.filter(
        mobile=mobile, created_at__gte=timezone.now() - timedelta(minutes=10)
    ).count()
    if recent_otps >= 5:
        return JsonResponse(
            {"error": "Too many OTP requests. Please wait a few minutes before retrying."},
            status=429,
        )

    # Invalidate older unused challenges for this mobile & role
    OTPChallenge.objects.filter(mobile=mobile, role=role, is_used=False).update(is_used=True)

    otp_code = f"{secrets.randbelow(900000) + 100000}"
    challenge = OTPChallenge.objects.create(
        mobile=mobile,
        aadhaar_hash=aadhaar_digest,
        role=role,
        otp_hash=hash_otp(mobile, otp_code),
        sandbox_otp_preview=otp_code if settings.SANDBOX_MODE else "",
        expires_at=timezone.now() + timedelta(minutes=10),
    )

    resp = {
        "challenge_id": challenge.id,
        "mobile": mobile,
        "masked_aadhaar": f"XXXX-XXXX-{cleaned_aadhaar[-4:]}",
        "verhoeff_checksum_valid": verhoeff_ok,
        "is_simulated_otp": settings.SANDBOX_MODE,
        "message": (
            "Demo sandbox OTP generated (no external SMS gateway connected)."
            if settings.SANDBOX_MODE
            else "OTP sent to your registered mobile number."
        ),
    }
    if settings.SANDBOX_MODE:
        resp["sandbox_otp"] = otp_code
    return JsonResponse(resp)


@require_http_methods(["POST"])
def api_verify_otp(request):
    """
    Step 2 of Farmer/Buyer Login & Registration.
    Verifies OTP, creates user if registering (free for farmers + 100 bonus points),
    starts session, and returns JWT access token.
    """
    data = _json_body(request)
    role = (data.get("role") or "").strip().lower()
    mode = (data.get("mode") or "login").strip().lower()
    otp = str(data.get("otp") or "").strip()

    if role not in (User.Role.FARMER, User.Role.BUYER):
        return JsonResponse({"error": "Invalid role."}, status=400)

    ok_mob, mobile, err_mob = validate_mobile(data.get("mobile", ""))
    if not ok_mob:
        return JsonResponse({"error": err_mob}, status=400)

    ok_aadhaar, cleaned_aadhaar, _, err_aadhaar = validate_aadhaar(data.get("aadhaar_number", ""))
    if not ok_aadhaar:
        return JsonResponse({"error": err_aadhaar}, status=400)

    aadhaar_digest = hash_aadhaar(cleaned_aadhaar)
    challenge = (
        OTPChallenge.objects.filter(
            mobile=mobile,
            aadhaar_hash=aadhaar_digest,
            role=role,
            is_used=False,
            expires_at__gte=timezone.now(),
        )
        .order_by("-created_at")
        .first()
    )
    if not challenge:
        return JsonResponse({"error": "No active OTP challenge found. Request a new OTP."}, status=400)

    if challenge.attempts >= 5:
        return JsonResponse({"error": "Too many failed OTP attempts. Request a new OTP."}, status=429)

    if hash_otp(mobile, otp) != challenge.otp_hash:
        challenge.attempts += 1
        challenge.save(update_fields=["attempts"])
        return JsonResponse({"error": "Invalid OTP code."}, status=401)

    challenge.is_used = True
    challenge.save(update_fields=["is_used"])

    user = User.objects.filter(mobile=mobile, role=role).first()
    created = False
    if mode == "register":
        if user:
            return JsonResponse({"error": "Account already exists."}, status=409)
        full_name = (data.get("full_name") or "").strip()
        if not full_name:
            return JsonResponse({"error": "Full name is required for registration."}, status=400)
        username = f"{role}_{mobile}"
        user = User.objects.create(
            username=username,
            role=role,
            full_name=full_name,
            mobile=mobile,
            aadhaar_hash=aadhaar_digest,
            aadhaar_last4=cleaned_aadhaar[-4:],
            aadhaar_verified=True,
            preferred_language=(data.get("preferred_language") or "en")[:10],
            location=(data.get("location") or "")[:120],
            business_name=(data.get("business_name") or "")[:150],
        )
        user.set_unusable_password()
        user.save()
        created = True
        if role == User.Role.FARMER:
            award_points(user, 100, "Free Farmer Registration Welcome Bonus", f"REG-{user.id}")
            create_notification(
                user,
                "Welcome to AI-KrishiSeva!",
                "Free farmer registration complete. +100 loyalty points credited.",
                category=Notification.Category.REWARD,
                link_tab="tabEquipment",
            )
        else:
            get_or_create_wallet(user)
            award_points(user, 50, "Buyer Aadhaar KYC Verification Bonus", f"REG-{user.id}")
            create_notification(
                user,
                "Buyer KYC Verified",
                "Welcome to AI-KrishiSeva! +50 loyalty points credited.",
                category=Notification.Category.REWARD,
            )
        notify_admins(
            f"New {role.title()} Registered",
            f"{full_name} ({user.masked_aadhaar}) joined the platform.",
            category=Notification.Category.ADMIN,
            link_tab="tabUsers",
        )
    else:
        if not user or user.aadhaar_hash != aadhaar_digest:
            return JsonResponse({"error": "Account or Aadhaar mismatch."}, status=401)
        if user.is_suspended:
            return JsonResponse({"error": "Account suspended by Admin."}, status=403)

    login(request, user)
    token = create_access_token(user)
    return JsonResponse(
        {
            "created": created,
            "access_token": token,
            "user": _serialize_user(user),
            "redirect_url": f"/{role}/dashboard/",
        },
        status=201 if created else 200,
    )


@require_http_methods(["POST"])
def api_admin_login(request):
    """Dedicated Admin login using username/email and password."""
    data = _json_body(request)
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""
    user = authenticate(request, username=username, password=password)
    if not user or user.role != User.Role.ADMIN:
        return JsonResponse({"error": "Invalid Admin credentials."}, status=401)
    if user.is_suspended:
        return JsonResponse({"error": "Admin account is suspended."}, status=403)
    login(request, user)
    return JsonResponse(
        {
            "access_token": create_access_token(user),
            "user": _serialize_user(user),
            "redirect_url": "/admin/dashboard/",
        }
    )


@require_http_methods(["POST"])
def api_logout(request):
    logout(request)
    return JsonResponse({"ok": True})


@require_GET
def api_me(request):
    user = get_request_user(request)
    if not user:
        return JsonResponse({"authenticated": False}, status=401)
    return JsonResponse({"authenticated": True, "user": _serialize_user(user)})


# ---------------------------------------------------------------------------
# 2. Marketplace & Crop Listings
# ---------------------------------------------------------------------------


CATEGORY_ALIASES = {
    "vegetables": ["VEGETABLES", "Vegetables"],
    "cereals & millets": ["CEREALS & MILLETS", "Grains", "Cereals & Millets"],
    "grains": ["CEREALS & MILLETS", "Grains"],
    "oil seeds": ["OIL SEEDS", "Oilseeds", "Oil Seeds"],
    "oilseeds": ["OIL SEEDS", "Oilseeds"],
    "fruits": ["FRUITS", "Fruits"],
    "honey": ["HONEY", "Honey"],
    "plantation crops": ["PLANTATION CROPS", "Plantation Crops"],
    "spices": ["SPICES", "Spices"],
    "pulses": ["PULSES", "Pulses"],
}


def _record_search_signal(keyword: str) -> None:
    cleaned = (keyword or "").strip().lower()[:80]
    if len(cleaned) < 2:
        return
    try:
        matched = _detect_crop(cleaned) or ""
        stat, created = SearchQueryStat.objects.get_or_create(
            keyword=cleaned,
            defaults={"matched_crop": matched, "search_count": 1},
        )
        if not created:
            SearchQueryStat.objects.filter(id=stat.id).update(
                search_count=F("search_count") + 1,
                matched_crop=matched or stat.matched_crop,
                last_searched_at=timezone.now(),
            )
    except Exception:
        pass


@require_http_methods(["GET", "POST"])
def api_listings(request):
    viewer = get_request_user(request)
    if request.method == "GET":
        qs = CropListing.objects.select_related("farmer", "subcategory").prefetch_related("bids__buyer")
        q = (request.GET.get("q") or "").strip()
        category = (request.GET.get("category") or "").strip()
        grade = (request.GET.get("grade") or "").strip()
        location = (request.GET.get("location") or "").strip()
        status_filter = (request.GET.get("status") or "").strip().lower()
        mine = request.GET.get("mine") == "1"

        if q:
            _record_search_signal(q)
            tokens = [tok for tok in re.split(r"\s+", q) if tok]
            for tok in tokens:
                qs = qs.filter(
                    Q(crop_name__icontains=tok)
                    | Q(location__icontains=tok)
                    | Q(farmer__location__icontains=tok)
                    | Q(category__icontains=tok)
                    | Q(description__icontains=tok)
                )
        if category:
            alias_values = CATEGORY_ALIASES.get(category.lower())
            if alias_values:
                cat_q = Q()
                for val in alias_values:
                    cat_q |= Q(category__iexact=val)
                cat_q |= Q(subcategory__category__name__iexact=category)
                qs = qs.filter(cat_q)
            else:
                qs = qs.filter(Q(category__iexact=category) | Q(subcategory__category__name__iexact=category))
        if grade:
            qs = qs.filter(quality_grade__iexact=grade)
        if location:
            qs = qs.filter(Q(location__icontains=location) | Q(farmer__location__icontains=location))

        if mine:
            if not viewer:
                return JsonResponse({"error": "Authentication required."}, status=401)
            qs = qs.filter(farmer=viewer)
            if status_filter and status_filter != "all":
                qs = qs.filter(status=status_filter)
        else:
            if status_filter == "all" and viewer and viewer.role == User.Role.ADMIN:
                pass
            elif status_filter in dict(CropListing.Status.choices):
                qs = qs.filter(status=status_filter)
            else:
                qs = qs.filter(status=CropListing.Status.OPEN)

        sort_key = (request.GET.get("sort") or "newest").strip().lower()
        sort_map = {
            "newest": ("-created_at", "-id"),
            "highest_bid": ("-current_highest_bid", "-min_price", "-created_at"),
            "lowest_price": ("min_price", "current_highest_bid", "-created_at"),
            "crop_name": ("crop_name", "-created_at"),
        }
        order_fields = sort_map.get(sort_key, sort_map["newest"])
        qs = qs.distinct().order_by(*order_fields)

        try:
            page_num = max(1, int(request.GET.get("page") or 1))
        except (TypeError, ValueError):
            page_num = 1
        try:
            page_size = min(100, max(1, int(request.GET.get("page_size") or 24)))
        except (TypeError, ValueError):
            page_size = 24

        paginator = Paginator(qs, page_size)
        page_obj = paginator.get_page(page_num)

        return JsonResponse(
            {
                "listings": [serialize_listing(item, current_user=viewer) for item in page_obj.object_list],
                "pagination": {
                    "page": page_obj.number,
                    "page_size": page_size,
                    "total": paginator.count,
                    "total_pages": paginator.num_pages,
                    "has_next": page_obj.has_next(),
                    "has_prev": page_obj.has_previous(),
                },
            }
        )

    # POST -> Farmer creates new crop listing
    user = get_request_user(request)
    if not user:
        return JsonResponse({"error": "Authentication required."}, status=401)
    if user.role != User.Role.FARMER:
        return JsonResponse({"error": "Only farmers can create crop listings."}, status=403)

    if request.content_type and "multipart/form-data" in request.content_type:
        data = request.POST
        photo = request.FILES.get("photo")
    else:
        data = _json_body(request)
        photo = None

    crop_name = (data.get("crop_name") or "").strip()
    location = (data.get("location") or user.location or "").strip()
    if not crop_name or not location:
        return JsonResponse({"error": "Crop name and location are required."}, status=400)

    try:
        quantity = Decimal(str(data.get("quantity", "0")))
        min_price = Decimal(str(data.get("min_price", "0")))
        if quantity <= 0 or min_price <= 0:
            raise ValueError()
    except (InvalidOperation, ValueError):
        return JsonResponse({"error": "Quantity and minimum price must be positive numbers."}, status=400)

    grade = (data.get("quality_grade") or "A").upper()
    if grade not in dict(CropListing.Grade.choices):
        grade = CropListing.Grade.A

    if photo:
        try:
            _validate_image_file(photo)
        except ValueError as exc:
            return JsonResponse({"error": str(exc)}, status=400)

    sub_id = data.get("subcategory_id")
    sub_obj = CropSubcategory.objects.filter(id=sub_id).first() if sub_id else CropSubcategory.objects.filter(name__iexact=crop_name).first()
    cat_value = (data.get("category") or (sub_obj.category.name if sub_obj else "VEGETABLES")).strip()

    listing = CropListing.objects.create(
        farmer=user,
        crop_name=crop_name,
        category=cat_value,
        subcategory=sub_obj,
        quantity=quantity,
        unit=(data.get("unit") or "Quintal").strip(),
        quality_grade=grade,
        min_price=min_price,
        location=location,
        harvest_date=data.get("harvest_date") or None,
        description=(data.get("description") or "").strip(),
        photo=photo,
        is_demo=user.is_demo,
    )
    award_points(user, 25, f"Listed {listing.crop_name} ({listing.quantity} {listing.unit})", f"LST-{listing.id}")
    create_notification(
        user,
        f"Crop Listed: {listing.crop_name}",
        f"Your lot ({listing.quantity} {listing.unit}) is live for bidding. +25 loyalty points credited.",
        category=Notification.Category.REWARD,
        link_tab="tabListings",
    )
    payload = serialize_listing(listing)
    event_bus.publish("listing_created", {"listing": payload}, public=True)
    return JsonResponse({"listing": payload, "points_awarded": 25}, status=201)


@require_GET
def api_listing_detail(request, listing_id: int):
    viewer = get_request_user(request)
    listing = CropListing.objects.select_related("farmer").prefetch_related("bids__buyer").filter(id=listing_id).first()
    if not listing:
        return JsonResponse({"error": "Listing not found."}, status=404)
    bids_qs = listing.bids.select_related("buyer").order_by("-amount", "-updated_at", "-created_at")
    if listing.status == CropListing.Status.OPEN:
        bids_qs = bids_qs.filter(status__in=[Bid.Status.ACTIVE, Bid.Status.OUTBID])
    bids = [serialize_bid(b) for b in bids_qs]
    return JsonResponse({"listing": serialize_listing(listing, current_user=viewer), "bids": bids})


# ---------------------------------------------------------------------------
# 3. Live Bidding, Bid Accept/Reject & SSE Stream
# ---------------------------------------------------------------------------


@require_http_methods(["POST"])
@api_role_required(User.Role.BUYER)
def api_place_bid(request, listing_id: int):
    data = _json_body(request)
    try:
        amount = Decimal(str(data.get("amount", "0")))
        if not amount.is_finite():
            raise InvalidOperation()
        qty_raw = data.get("quantity_requested")
        qty_req = Decimal(str(qty_raw)) if qty_raw not in (None, "") else None
        if qty_req is not None and not qty_req.is_finite():
            raise InvalidOperation()
    except InvalidOperation:
        return JsonResponse({"error": "Invalid bid amount or quantity."}, status=400)

    try:
        bid = place_live_bid(
            listing_id,
            request.api_user,
            amount,
            note=data.get("note", ""),
            quantity_requested=qty_req,
            delivery_terms=data.get("delivery_terms", ""),
        )
    except CropListing.DoesNotExist:
        return JsonResponse({"error": "Listing not found."}, status=404)
    except ValueError as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    except IntegrityError:
        return JsonResponse({"error": "Bid update conflict detected. Please refresh and retry."}, status=409)

    updated = bool(getattr(bid, "_was_updated", False))
    bid.listing.refresh_from_db()
    return JsonResponse(
        {
            "bid": serialize_bid(bid),
            "listing": serialize_listing(bid.listing, current_user=request.api_user),
            "updated": updated,
            "message": "Your bid has been raised!" if updated else "Live bid placed!",
        },
        status=200 if updated else 201,
    )


@require_http_methods(["POST"])
@api_role_required(User.Role.FARMER)
def api_accept_bid(request, bid_id: int):
    try:
        tx = accept_bid(bid_id, request.api_user)
    except Bid.DoesNotExist:
        return JsonResponse({"error": "Bid not found."}, status=404)
    except PermissionError as exc:
        return JsonResponse({"error": str(exc)}, status=403)
    except ValueError as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    return JsonResponse({"transaction": serialize_transaction(tx)})


@require_http_methods(["POST"])
@api_role_required(User.Role.FARMER)
def api_reject_bid(request, bid_id: int):
    try:
        bid = reject_bid(bid_id, request.api_user)
    except Bid.DoesNotExist:
        return JsonResponse({"error": "Bid not found."}, status=404)
    except PermissionError as exc:
        return JsonResponse({"error": str(exc)}, status=403)
    except ValueError as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    return JsonResponse({"bid": serialize_bid(bid)})


@require_GET
def api_events_stream(request):
    """Authenticated, user/role-scoped real-time SSE stream for live bidding & notifications."""
    user = get_request_user(request)
    if not user:
        return JsonResponse({"error": "Authentication required for live stream."}, status=401)
    if user.is_suspended:
        return JsonResponse({"error": "Account suspended."}, status=403)

    sub = event_bus.subscribe(user_id=user.id, role=user.role)

    def generator():
        try:
            yield from event_bus.stream_events(sub)
        finally:
            event_bus.unsubscribe(sub)

    response = StreamingHttpResponse(generator(), content_type="text/event-stream")
    response["Cache-Control"] = "no-cache"
    response["X-Accel-Buffering"] = "no"
    return response


# ---------------------------------------------------------------------------
# 4. Transactions & Buyer Payment Proof (Screenshot + UTR) + Admin Audit
# ---------------------------------------------------------------------------


@require_GET
@api_role_required(User.Role.FARMER, User.Role.BUYER, User.Role.ADMIN)
def api_transactions(request):
    user = request.api_user
    qs = Transaction.objects.select_related("listing", "farmer", "buyer", "bid")
    if user.role == User.Role.FARMER:
        qs = qs.filter(farmer=user)
    elif user.role == User.Role.BUYER:
        qs = qs.filter(buyer=user)

    status_filter = (request.GET.get("status") or "").strip()
    if status_filter:
        qs = qs.filter(verification_status=status_filter)

    return JsonResponse({"transactions": [serialize_transaction(tx) for tx in qs[:100]]})


@require_http_methods(["POST"])
@api_role_required(User.Role.BUYER)
def api_submit_payment_proof(request, tx_id: int):
    """
    After winning a bid, the buyer submits:
    - utr_number (unique 10-24 alphanumeric UTR reference)
    - payment_screenshot (image upload)
    - payment_method ('upi', 'bank_transfer', or 'wallet')
    """
    utr_number = request.POST.get("utr_number", "")
    payment_method = request.POST.get("payment_method", Transaction.PaymentMethod.UPI)
    screenshot = request.FILES.get("payment_screenshot")

    try:
        tx = submit_payment_proof(
            tx_id=tx_id,
            buyer=request.api_user,
            utr_number=utr_number,
            screenshot_file=screenshot,
            payment_method=payment_method,
        )
    except Transaction.DoesNotExist:
        return JsonResponse({"error": "Transaction not found."}, status=404)
    except PermissionError as exc:
        return JsonResponse({"error": str(exc)}, status=403)
    except ValueError as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    return JsonResponse({"transaction": serialize_transaction(tx)})


@require_http_methods(["POST"])
@api_role_required(User.Role.ADMIN)
def api_admin_verify_payment(request, tx_id: int):
    data = _json_body(request)
    decision = (data.get("decision") or "").strip().lower()
    notes = (data.get("notes") or "").strip()

    try:
        tx = admin_verify_payment_proof(tx_id, request.api_user, decision, notes)
    except Transaction.DoesNotExist:
        return JsonResponse({"error": "Transaction not found."}, status=404)
    except ValueError as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    return JsonResponse({"transaction": serialize_transaction(tx)})


# ---------------------------------------------------------------------------
# 5. Buyer Prepaid Wallet (Sandbox Top-up, Ledger, Refunds)
# ---------------------------------------------------------------------------


@require_GET
@api_role_required(User.Role.BUYER)
def api_wallet(request):
    wallet = get_or_create_wallet(request.api_user)
    entries = [
        {
            "id": e.id,
            "tx_type": e.tx_type,
            "amount": float(e.amount),
            "reference_code": e.reference_code,
            "description": e.description,
            "status": e.status,
            "created_at": e.created_at.isoformat(),
        }
        for e in wallet.entries.all()[:50]
    ]
    return JsonResponse({"balance": float(wallet.balance), "transactions": entries})


@require_http_methods(["POST"])
@api_role_required(User.Role.BUYER)
def api_wallet_topup(request):
    data = _json_body(request)
    try:
        amount = Decimal(str(data.get("amount", "0")))
        entry = wallet_topup(request.api_user, amount, data.get("gateway_ref"))
    except (InvalidOperation, ValueError) as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    wallet = get_or_create_wallet(request.api_user)
    return JsonResponse(
        {
            "balance": float(wallet.balance),
            "entry": {
                "id": entry.id,
                "reference_code": entry.reference_code,
                "amount": float(entry.amount),
                "tx_type": entry.tx_type,
            },
        },
        status=201,
    )


@require_http_methods(["POST"])
@api_role_required(User.Role.ADMIN)
def api_admin_wallet_refund(request):
    data = _json_body(request)
    buyer = User.objects.filter(id=data.get("buyer_id"), role=User.Role.BUYER).first()
    if not buyer:
        return JsonResponse({"error": "Buyer not found."}, status=404)
    try:
        amount = Decimal(str(data.get("amount", "0")))
        entry = wallet_refund(buyer, amount, data.get("reason") or "Admin Refund", admin_user=request.api_user)
    except (InvalidOperation, ValueError) as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    wallet = get_or_create_wallet(buyer)
    return JsonResponse({"buyer_id": buyer.id, "new_balance": float(wallet.balance), "reference": entry.reference_code})


# ---------------------------------------------------------------------------
# 6. Loyalty Rewards & Equipment Marketplace
# ---------------------------------------------------------------------------


@require_GET
@api_role_required(User.Role.FARMER, User.Role.BUYER, User.Role.ADMIN)
def api_rewards(request):
    user = request.api_user
    entries = [
        {
            "id": r.id,
            "points_delta": r.points_delta,
            "reason": r.reason,
            "reference_code": r.reference_code,
            "created_at": r.created_at.isoformat(),
        }
        for r in RewardPointLedger.objects.filter(user=user)[:50]
    ]
    return JsonResponse(
        {
            "balance": user.reward_points_balance,
            "policy_note": "Loyalty points are strictly non-cash, non-loan rewards redeemable for Equipment Marketplace discounts.",
            "ledger": entries,
        }
    )


@require_http_methods(["GET", "POST"])
def api_equipment(request):
    if request.method == "GET":
        items = EquipmentItem.objects.filter(is_active=True)
        category = (request.GET.get("category") or "").strip().lower()
        q = (request.GET.get("q") or "").strip()
        if category:
            items = items.filter(category=category)
        if q:
            items = items.filter(Q(name__icontains=q) | Q(description__icontains=q) | Q(sponsor_name__icontains=q))
        return JsonResponse(
            {
                "items": [
                    {
                        "id": i.id,
                        "name": i.name,
                        "category": i.category,
                        "description": i.description,
                        "price": float(i.price),
                        "sponsor_name": i.sponsor_name,
                        "sponsor_discount_pct": i.sponsor_discount_pct,
                        "member_discount_pct": i.member_discount_pct,
                        "total_exclusive_discount_pct": min(80, i.sponsor_discount_pct + i.member_discount_pct),
                        "exclusive_tag": i.exclusive_tag,
                        "discounted_price": round(
                            max(0.0, float(i.price) * (1 - min(80, i.sponsor_discount_pct + i.member_discount_pct) / 100.0)),
                            2,
                        ),
                        "max_points_redeemable": i.max_points_redeemable,
                        "stock": i.stock,
                        "image_url": i.image.url if i.image else "",
                    }
                    for i in items
                ]
            }
        )

    user = get_request_user(request)
    if not user or user.role != User.Role.ADMIN:
        return JsonResponse({"error": "Admin access required."}, status=403)
    if request.content_type and "multipart/form-data" in request.content_type:
        data = request.POST
        image_file = request.FILES.get("image")
    else:
        data = _json_body(request)
        image_file = None
    try:
        item_name = (data.get("name") or "").strip()
        item_price = Decimal(str(data.get("price", "0")))
        if not item_name or item_price <= 0:
            return JsonResponse({"error": "Equipment name and positive price are required."}, status=400)
        if image_file:
            _validate_image_file(image_file)
        item = EquipmentItem.objects.create(
            name=item_name,
            category=data.get("category") or EquipmentItem.Category.SEEDS,
            description=(data.get("description") or "").strip(),
            price=item_price,
            sponsor_name=(data.get("sponsor_name") or "AgriCare Sponsor").strip(),
            sponsor_discount_pct=min(70, max(0, int(data.get("sponsor_discount_pct", 10)))),
            member_discount_pct=min(30, max(0, int(data.get("member_discount_pct", 5)))),
            exclusive_tag=(data.get("exclusive_tag") or "Verified Farmer Exclusive").strip(),
            max_points_redeemable=max(0, int(data.get("max_points_redeemable", 100))),
            stock=max(0, int(data.get("stock", 50))),
            image=image_file,
        )
    except Exception as exc:
        return JsonResponse({"error": f"Invalid equipment data: {exc}"}, status=400)
    log_admin_action(
        user,
        "create_equipment",
        "EquipmentItem",
        item.id,
        f"Added equipment '{item.name}' (INR {item.price}, stock {item.stock})",
    )
    return JsonResponse({"id": item.id, "name": item.name}, status=201)


@require_http_methods(["PATCH", "POST"])
@api_role_required(User.Role.ADMIN)
def api_equipment_update(request, item_id: int):
    item = EquipmentItem.objects.filter(id=item_id).first()
    if not item:
        return JsonResponse({"error": "Equipment item not found."}, status=404)
    data = _json_body(request)
    for field in ("name", "category", "description", "sponsor_name", "exclusive_tag"):
        if field in data and data[field] is not None:
            setattr(item, field, str(data[field]).strip())
    if "sponsor_discount_pct" in data:
        item.sponsor_discount_pct = min(70, max(0, int(data["sponsor_discount_pct"])))
    if "member_discount_pct" in data:
        item.member_discount_pct = min(30, max(0, int(data["member_discount_pct"])))
    if "max_points_redeemable" in data:
        item.max_points_redeemable = max(0, int(data["max_points_redeemable"]))
    if "stock" in data:
        item.stock = max(0, int(data["stock"]))
    if "price" in data:
        item.price = Decimal(str(data["price"]))
    if "is_active" in data:
        item.is_active = bool(data["is_active"])
    item.save()
    log_admin_action(
        request.api_user,
        "update_equipment",
        "EquipmentItem",
        item.id,
        f"Updated equipment '{item.name}' (price INR {item.price}, stock {item.stock})",
    )
    return JsonResponse({"ok": True, "id": item.id})


@require_http_methods(["POST"])
@api_role_required(User.Role.FARMER, User.Role.BUYER)
def api_equipment_order(request):
    data = _json_body(request)
    try:
        order = purchase_equipment(
            user=request.api_user,
            item_id=int(data.get("item_id")),
            quantity=int(data.get("quantity", 1)),
            points_to_redeem=int(data.get("points_to_redeem", 0)),
        )
    except EquipmentItem.DoesNotExist:
        return JsonResponse({"error": "Equipment item not found."}, status=404)
    except (ValueError, TypeError) as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    return JsonResponse(
        {
            "order": {
                "id": order.id,
                "item_name": order.item.name,
                "quantity": order.quantity,
                "original_total": float(order.original_total),
                "sponsor_discount_amount": float(order.sponsor_discount_amount),
                "member_discount_amount": float(order.member_discount_amount),
                "points_redeemed": order.points_redeemed,
                "points_discount_amount": float(order.points_discount_amount),
                "final_payable": float(order.final_payable),
                "remaining_points": request.api_user.reward_points_balance,
            }
        },
        status=201,
    )


@require_GET
@api_role_required(User.Role.FARMER, User.Role.BUYER, User.Role.ADMIN)
def api_equipment_orders(request):
    qs = EquipmentOrder.objects.select_related("item", "user")
    if request.api_user.role != User.Role.ADMIN:
        qs = qs.filter(user=request.api_user)
    return JsonResponse(
        {
            "orders": [
                {
                    "id": o.id,
                    "buyer_name": o.user.full_name or o.user.username,
                    "item_name": o.item.name,
                    "sponsor_name": o.item.sponsor_name,
                    "quantity": o.quantity,
                    "original_total": float(o.original_total),
                    "final_payable": float(o.final_payable),
                    "points_redeemed": o.points_redeemed,
                    "sponsor_discount_amount": float(o.sponsor_discount_amount),
                    "member_discount_amount": float(o.member_discount_amount),
                    "total_saved": float(
                        o.sponsor_discount_amount + o.member_discount_amount + o.points_discount_amount
                    ),
                    "status": o.status,
                    "created_at": o.created_at.isoformat(),
                }
                for o in qs[:50]
            ]
        }
    )


# ---------------------------------------------------------------------------
# 7. Market Intelligence & ML Price Prediction + AI Multilingual Voice
# ---------------------------------------------------------------------------


@require_GET
def api_market_intelligence(request):
    crop = (request.GET.get("crop") or "Tomato").strip()
    grade = (request.GET.get("grade") or "A").strip()
    mandi = (request.GET.get("mandi") or "").strip()
    state = (request.GET.get("state") or "").strip()
    district = (request.GET.get("district") or "").strip()
    mode = (request.GET.get("mode") or "auto").strip().lower()
    if mode not in ("auto", "live", "demo"):
        mode = "auto"

    forecast = predict_crop_price(
        crop,
        quality_grade=grade,
        mandi_name=mandi,
        state=state,
        district=district,
        mode=mode,
    )
    active_mode, is_demo_filter, _ = resolve_market_mode(mode)
    mode_crops = set(MarketPriceRecord.objects.filter(is_demo=is_demo_filter).values_list("crop_name", flat=True))
    available_crops = sorted(
        mode_crops
        | set(CropSubcategory.objects.filter(is_active=True).values_list("name", flat=True))
        | set(DEFAULT_CROP_BASELINES.keys())
    )
    forecast["available_crops"] = available_crops
    forecast["requested_mode"] = mode
    return JsonResponse(forecast)


@require_GET
def api_demand_forecast(request):
    crop = (request.GET.get("crop") or "").strip()
    mode = (request.GET.get("mode") or "auto").strip().lower()
    if mode not in ("auto", "live", "demo"):
        mode = "auto"
    return JsonResponse(get_demand_dashboard_data(crop, mode=mode))


@require_GET
def api_compare_grades(request):
    crop = (request.GET.get("crop") or "").strip()
    if not crop:
        return JsonResponse({"error": "Provide ?crop=<name> to compare grades."}, status=400)
    grades_summary = []
    for code, label in CropListing.Grade.choices:
        lots = CropListing.objects.filter(
            status=CropListing.Status.OPEN,
            crop_name__icontains=crop,
            quality_grade=code,
        )
        agg = lots.aggregate(
            lot_count=Count("id"),
            avg_min=Avg("min_price"),
            max_top=Max("current_highest_bid"),
            total_qty=Sum("quantity"),
        )
        grades_summary.append(
            {
                "grade": code,
                "label": label,
                "open_lots": agg["lot_count"] or 0,
                "total_quantity": float(agg["total_qty"] or 0.0),
                "avg_reserve_price": round(float(agg["avg_min"] or 0.0), 2),
                "highest_live_bid": round(float(agg["max_top"] or 0.0), 2),
            }
        )
    return JsonResponse(
        {
            "crop_name": crop,
            "disclaimer": "Quality grades (Grade A/B/C) are farmer-declared platform tiers for buyer comparison, not official AGMARK certification.",
            "grades": grades_summary,
        }
    )


@require_http_methods(["GET", "POST"])
def api_categories(request):
    if CropCategory.objects.count() == 0:
        ensure_crop_categories_seeded()

    if request.method == "GET":
        cats = CropCategory.objects.filter(is_active=True).prefetch_related("subcategories").order_by("display_order", "name")
        payload = []
        for c in cats:
            subs = [
                {
                    "id": s.id,
                    "name": s.name,
                    "kannada_name": s.kannada_name,
                    "category_id": c.id,
                    "category_name": c.name,
                }
                for s in c.subcategories.filter(is_active=True).order_by("name")
            ]
            payload.append(
                {
                    "id": c.id,
                    "name": c.name,
                    "slug": c.slug,
                    "display_order": c.display_order,
                    "subcategories": subs,
                }
            )
        return JsonResponse({"categories": payload})

    user = get_request_user(request)
    if not user or user.role != User.Role.ADMIN:
        return JsonResponse({"error": "Admin access required."}, status=403)
    data = _json_body(request)
    name = (data.get("name") or "").strip()
    if not name:
        return JsonResponse({"error": "Category name is required."}, status=400)
    if CropCategory.objects.filter(name__iexact=name).exists():
        return JsonResponse({"error": f"Category '{name}' already exists."}, status=409)
    cat = CropCategory.objects.create(
        name=name,
        slug=slugify(name)[:90] or f"cat-{CropCategory.objects.count()+1}",
        display_order=int(data.get("display_order") or (CropCategory.objects.count() + 1)),
    )
    log_admin_action(user, "create_category", "CropCategory", cat.id, f"Added crop category '{cat.name}'")
    return JsonResponse({"category": {"id": cat.id, "name": cat.name, "slug": cat.slug, "subcategories": []}}, status=201)


@require_http_methods(["PATCH", "PUT", "DELETE"])
@api_role_required(User.Role.ADMIN)
def api_category_detail(request, cat_id: int):
    cat = CropCategory.objects.filter(id=cat_id).first()
    if not cat:
        return JsonResponse({"error": "Category not found."}, status=404)
    if request.method == "DELETE":
        name = cat.name
        cat.delete()
        log_admin_action(request.api_user, "delete_category", "CropCategory", cat_id, f"Deleted category '{name}'")
        return JsonResponse({"ok": True})

    data = _json_body(request)
    new_name = (data.get("name") or "").strip()
    if new_name and new_name.lower() != cat.name.lower():
        if CropCategory.objects.filter(name__iexact=new_name).exclude(id=cat.id).exists():
            return JsonResponse({"error": f"Category '{new_name}' already exists."}, status=409)
        old_name = cat.name
        cat.name = new_name
        cat.slug = slugify(new_name)[:90] or cat.slug
        CropListing.objects.filter(category__iexact=old_name).update(category=new_name)
    if "display_order" in data:
        cat.display_order = int(data["display_order"])
    if "is_active" in data:
        cat.is_active = bool(data["is_active"])
    cat.save()
    log_admin_action(request.api_user, "update_category", "CropCategory", cat.id, f"Updated category '{cat.name}'")
    return JsonResponse({"ok": True, "id": cat.id, "name": cat.name})


@require_http_methods(["POST"])
@api_role_required(User.Role.ADMIN)
def api_subcategory_create(request, cat_id: int):
    cat = CropCategory.objects.filter(id=cat_id).first()
    if not cat:
        return JsonResponse({"error": "Category not found."}, status=404)
    data = _json_body(request)
    name = (data.get("name") or "").strip()
    kannada_name = (data.get("kannada_name") or "").strip()
    if not name:
        return JsonResponse({"error": "Crop name is required."}, status=400)
    if CropSubcategory.objects.filter(name__iexact=name).exists():
        return JsonResponse({"error": f"Crop '{name}' already exists."}, status=409)
    sub = CropSubcategory.objects.create(category=cat, name=name, kannada_name=kannada_name)
    log_admin_action(request.api_user, "create_subcategory", "CropSubcategory", sub.id, f"Added crop '{sub.name}' under '{cat.name}'")
    return JsonResponse(
        {"subcategory": {"id": sub.id, "name": sub.name, "kannada_name": sub.kannada_name, "category_id": cat.id}},
        status=201,
    )


@require_http_methods(["PATCH", "PUT", "DELETE"])
@api_role_required(User.Role.ADMIN)
def api_subcategory_detail(request, sub_id: int):
    sub = CropSubcategory.objects.filter(id=sub_id).first()
    if not sub:
        return JsonResponse({"error": "Subcategory not found."}, status=404)
    if request.method == "DELETE":
        name = sub.name
        sub.delete()
        log_admin_action(request.api_user, "delete_subcategory", "CropSubcategory", sub_id, f"Deleted crop '{name}'")
        return JsonResponse({"ok": True})
    data = _json_body(request)
    new_name = (data.get("name") or "").strip()
    if new_name and new_name.lower() != sub.name.lower():
        if CropSubcategory.objects.filter(name__iexact=new_name).exclude(id=sub.id).exists():
            return JsonResponse({"error": f"Crop '{new_name}' already exists."}, status=409)
        sub.name = new_name
    if "kannada_name" in data:
        sub.kannada_name = (data.get("kannada_name") or "").strip()
    sub.save()
    log_admin_action(request.api_user, "update_subcategory", "CropSubcategory", sub.id, f"Updated crop '{sub.name}'")
    return JsonResponse({"ok": True, "id": sub.id, "name": sub.name})


@require_http_methods(["POST"])
@api_role_required(User.Role.ADMIN)
def api_admin_demo_data(request):
    data = _json_body(request)
    action = (data.get("action") or "load").strip().lower()
    if action == "reset":
        summary = reset_demo_dataset()
        log_admin_action(
            request.api_user,
            "reset_demo_data",
            "DemoDataset",
            None,
            f"Reset demo dataset ({summary['demo_farmers_total']} demo farmers, {summary['demo_listings_total']} demo listings)",
        )
    elif action == "load":
        summary = load_demo_dataset()
        log_admin_action(
            request.api_user,
            "load_demo_data",
            "DemoDataset",
            None,
            f"Loaded demo dataset ({summary['demo_farmers_total']} demo farmers, {summary['demo_listings_total']} demo listings)",
        )
    else:
        return JsonResponse({"error": "Action must be 'load' or 'reset'."}, status=400)
    return JsonResponse({"ok": True, "action": action, "summary": summary})


@require_http_methods(["POST"])
@api_role_required(User.Role.ADMIN)
def api_market_sync(request):
    if request.FILES.get("file"):
        up_file = request.FILES["file"]
        try:
            summary = import_official_file(up_file, filename=getattr(up_file, "name", "upload.csv"))
        except Exception as exc:
            return JsonResponse({"error": f"Unable to import market file: {exc}"}, status=400)
        log_admin_action(
            request.api_user,
            "import_market_file",
            "MarketPriceRecord",
            None,
            f"Imported official file ({up_file.name}): +{summary['live_inserted']} live, ~{summary['live_updated']} updated",
        )
        return JsonResponse(summary)

    data = _json_body(request)
    state = (data.get("state") or "Karnataka").strip()
    commodity = (data.get("commodity") or "").strip()
    try:
        limit = int(data.get("limit") or 100)
        max_pages = int(data.get("max_pages") or 3)
    except (TypeError, ValueError):
        return JsonResponse({"error": "Invalid limit or max_pages."}, status=400)
    include_demo = data.get("include_demo_refresh")
    include_demo_bool = True if include_demo is None else bool(include_demo)
    summary = sync_market_prices(
        state_filter=state,
        commodity_filter=commodity,
        include_demo_refresh=include_demo_bool,
        limit=limit,
        max_pages=max_pages,
    )
    log_admin_action(
        request.api_user,
        "sync_market_prices",
        "MarketPriceRecord",
        None,
        f"Market sync ({summary['live_api_status']}): +{summary['live_inserted']} live, +{summary['demo_records_added']} demo",
    )
    return JsonResponse(summary)


@require_GET
def api_market_status(request):
    return JsonResponse(get_market_sync_status())


@require_GET
def api_ai_languages(request):
    return JsonResponse(
        {
            "total_languages": len(SCHEDULED_LANGUAGES),
            "languages": SCHEDULED_LANGUAGES,
        }
    )


@require_http_methods(["POST"])
def api_ai_chat(request):
    data = _json_body(request)
    user = get_request_user(request)
    message = data.get("message", "")
    language = data.get("language") or (user.preferred_language if user else "en")
    action_hint = (data.get("action") or "").strip()
    mode = (data.get("mode") or "auto").strip().lower()
    if mode not in ("auto", "live", "demo"):
        mode = "auto"
    result = generate_ai_reply(user, message, language, action_hint=action_hint, mode=mode)
    return JsonResponse(result)


# ---------------------------------------------------------------------------
# 8. Admin Oversight Endpoints
# ---------------------------------------------------------------------------


@require_GET
@api_role_required(User.Role.ADMIN)
def api_admin_overview(request):
    users = User.objects.exclude(role=User.Role.ADMIN).order_by("-created_at")
    listings = CropListing.objects.select_related("farmer").order_by("-created_at")[:50]
    bids = Bid.objects.select_related("listing", "buyer").order_by("-created_at")[:50]
    txs = Transaction.objects.select_related("listing", "farmer", "buyer").order_by("-created_at")[:50]
    wallet_txs = WalletTransaction.objects.select_related("wallet__buyer").order_by("-created_at")[:40]
    withdrawals = FarmerWithdrawal.objects.select_related("farmer").order_by("-created_at")[:30]
    audit_logs = AdminAuditLog.objects.select_related("admin_user").order_by("-created_at")[:30]

    gmv = (
        Transaction.objects.filter(verification_status=Transaction.VerificationStatus.VERIFIED)
        .aggregate(total=Sum("amount"))["total"]
        or Decimal("0.00")
    )

    activities = []
    for l in listings[:6]:
        activities.append({"type": "listing", "label": f"{l.farmer.full_name or l.farmer.username} listed {l.crop_name} ({l.quantity} {l.unit})", "at": l.created_at.isoformat()})
    for b in bids[:6]:
        activities.append({"type": "bid", "label": f"{b.buyer.business_name or b.buyer.full_name} bid INR {b.amount} on {b.listing.crop_name}", "at": b.created_at.isoformat()})
    for t in txs[:6]:
        activities.append({"type": "tx", "label": f"Deal {t.receipt_number}: {t.crop_name if hasattr(t, 'crop_name') else t.listing.crop_name} (INR {t.amount}) — {t.verification_status}", "at": t.created_at.isoformat()})
    activities.sort(key=lambda x: x["at"], reverse=True)

    return JsonResponse(
        {
            "stats": {
                "total_farmers": User.objects.filter(role=User.Role.FARMER).count(),
                "total_buyers": User.objects.filter(role=User.Role.BUYER).count(),
                "active_users": User.objects.exclude(role=User.Role.ADMIN).filter(is_suspended=False).count(),
                "suspended_users": User.objects.exclude(role=User.Role.ADMIN).filter(is_suspended=True).count(),
                "total_listings": CropListing.objects.count(),
                "open_listings": CropListing.objects.filter(status=CropListing.Status.OPEN).count(),
                "total_bids": Bid.objects.count(),
                "completed_transactions": Transaction.objects.filter(
                    verification_status=Transaction.VerificationStatus.VERIFIED
                ).count(),
                "pending_utr_audits": Transaction.objects.filter(
                    verification_status=Transaction.VerificationStatus.PROOF_SUBMITTED
                ).count(),
                "total_wallet_transactions": WalletTransaction.objects.count(),
                "verified_gmv": float(gmv),
            },
            "users": [_serialize_user(u) for u in users[:100]],
            "listings": [serialize_listing(l) for l in listings],
            "bids": [serialize_bid(b) for b in bids],
            "transactions": [serialize_transaction(t) for t in txs],
            "withdrawals": [serialize_withdrawal(w) for w in withdrawals],
            "recent_activities": activities[:15],
            "audit_logs": [
                {
                    "id": a.id,
                    "admin_name": (a.admin_user.full_name or a.admin_user.username) if a.admin_user else "System",
                    "action": a.action,
                    "target_type": a.target_type,
                    "target_id": a.target_id,
                    "summary": a.summary,
                    "created_at": a.created_at.isoformat(),
                }
                for a in audit_logs
            ],
            "wallet_transactions": [
                {
                    "id": wt.id,
                    "buyer_id": wt.wallet.buyer_id,
                    "buyer_name": wt.wallet.buyer.full_name or wt.wallet.buyer.username,
                    "tx_type": wt.tx_type,
                    "amount": float(wt.amount),
                    "reference_code": wt.reference_code,
                    "description": wt.description,
                    "created_at": wt.created_at.isoformat(),
                }
                for wt in wallet_txs
            ],
        }
    )


@require_http_methods(["POST"])
@api_role_required(User.Role.ADMIN)
def api_admin_toggle_user(request, user_id: int):
    target = User.objects.filter(id=user_id).exclude(role=User.Role.ADMIN).first()
    if not target:
        return JsonResponse({"error": "User not found."}, status=404)
    target.is_suspended = not target.is_suspended
    target.save(update_fields=["is_suspended"])
    log_admin_action(
        request.api_user,
        "suspend_user" if target.is_suspended else "activate_user",
        "User",
        target.id,
        f"{'Suspended' if target.is_suspended else 'Activated'} {target.role} {target.full_name or target.username}",
    )
    return JsonResponse({"user": _serialize_user(target)})


# ---------------------------------------------------------------------------
# 9. Farmer Earnings & Bank / UPI Withdrawal Endpoints
# ---------------------------------------------------------------------------


@require_GET
@api_role_required(User.Role.FARMER)
def api_farmer_earnings(request):
    return JsonResponse(get_farmer_earnings_summary(request.api_user))


@require_http_methods(["POST"])
@api_role_required(User.Role.FARMER)
def api_farmer_withdraw(request):
    data = _json_body(request)
    try:
        amount = Decimal(str(data.get("amount", "0")))
        withdrawal = request_farmer_withdrawal(
            farmer=request.api_user,
            amount=amount,
            payout_method=data.get("payout_method", "upi"),
            upi_id=data.get("upi_id", ""),
            account_number=data.get("account_number", ""),
            ifsc_code=data.get("ifsc_code", ""),
            account_holder=data.get("account_holder", ""),
        )
    except (InvalidOperation, ValueError) as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    summary = get_farmer_earnings_summary(request.api_user)
    summary["withdrawal"] = serialize_withdrawal(withdrawal)
    return JsonResponse(summary, status=201)


# ---------------------------------------------------------------------------
# 10. Automated Transaction Reports (JSON & CSV)
# ---------------------------------------------------------------------------


@require_GET
@api_role_required(User.Role.FARMER, User.Role.BUYER, User.Role.ADMIN)
def api_transaction_reports(request):
    report_type = (request.GET.get("report_type") or "trades").strip().lower()
    status_filter = (request.GET.get("status") or "").strip().lower()
    out_format = (request.GET.get("format") or "json").strip().lower()

    if report_type not in ("trades", "equipment", "withdrawals", "wallet"):
        return JsonResponse(
            {"error": "Invalid report_type. Choose trades, equipment, withdrawals, or wallet."},
            status=400,
        )

    headers, rows, summary = generate_report_data(request.api_user, report_type, status_filter)
    if out_format == "csv":
        filename = f"ai_krishiseva_{report_type}_report.csv"
        return render_csv_response(filename, headers, rows)

    return JsonResponse({"summary": summary, "headers": headers, "rows": rows})


# ---------------------------------------------------------------------------
# 11. Role-Scoped Notification Center
# ---------------------------------------------------------------------------


@require_GET
@api_role_required(User.Role.FARMER, User.Role.BUYER, User.Role.ADMIN)
def api_notifications(request):
    qs = Notification.objects.filter(user=request.api_user)[:30]
    unread_count = Notification.objects.filter(user=request.api_user, is_read=False).count()
    return JsonResponse(
        {
            "unread_count": unread_count,
            "notifications": [
                {
                    "id": n.id,
                    "title": n.title,
                    "message": n.message,
                    "category": n.category,
                    "link_tab": n.link_tab,
                    "is_read": n.is_read,
                    "created_at": n.created_at.isoformat(),
                }
                for n in qs
            ],
        }
    )


@require_http_methods(["POST"])
@api_role_required(User.Role.FARMER, User.Role.BUYER, User.Role.ADMIN)
def api_notifications_read(request):
    data = _json_body(request)
    notif_id = data.get("notification_id")
    if notif_id:
        Notification.objects.filter(id=notif_id, user=request.api_user).update(is_read=True)
    else:
        Notification.objects.filter(user=request.api_user, is_read=False).update(is_read=True)
    return JsonResponse({"ok": True, "unread_count": 0})
