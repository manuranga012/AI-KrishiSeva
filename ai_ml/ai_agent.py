"""
AI-KrishiSeva Agent: Voice-first agricultural advisor for farmers with limited
digital literacy. Understands English, Hindi, and Kannada crop/market commands,
parses spoken crop listings into structured form fields, reads dashboard summaries
aloud, and guides users step-by-step across 22 scheduled Indian languages.
"""

import json
import os
import re
import urllib.request
from decimal import Decimal
from typing import Any, Dict, Optional

from django.db.models import Sum

from core.models import CropListing, FarmerWithdrawal, Transaction, User

from .languages import get_language_meta, get_template
from .ml_predictor import DEFAULT_CROP_BASELINES, predict_crop_price

CROP_ALIASES: Dict[str, str] = {
    "tomato": "Tomato",
    "tamatar": "Tomato",
    "टमाटर": "Tomato",
    "ಟೊಮೆಟೊ": "Tomato",
    "onion": "Onion",
    "pyaz": "Onion",
    "pyaaz": "Onion",
    "प्याज": "Onion",
    "ಈರುಳ್ಳಿ": "Onion",
    "potato": "Potato",
    "aloo": "Potato",
    "आलू": "Potato",
    "ಆಲೂಗಡ್ಡೆ": "Potato",
    "wheat": "Wheat",
    "gehu": "Wheat",
    "gehun": "Wheat",
    "गेहूं": "Wheat",
    "ಗೋಧಿ": "Wheat",
    "rice": "Paddy (Rice)",
    "paddy": "Paddy (Rice)",
    "dhan": "Paddy (Rice)",
    "chawal": "Paddy (Rice)",
    "धान": "Paddy (Rice)",
    "चावल": "Paddy (Rice)",
    "ಭತ್ತ": "Paddy (Rice)",
    "ಅಕ್ಕಿ": "Paddy (Rice)",
    "maize": "Maize",
    "corn": "Maize",
    "makka": "Maize",
    "मक्का": "Maize",
    "ಮೆಕ್ಕೆಜೋಳ": "Maize",
    "turmeric": "Turmeric",
    "haldi": "Turmeric",
    "हल्दी": "Turmeric",
    "ಅರಿಶಿನ": "Turmeric",
    "soybean": "Soybean",
    "soya": "Soybean",
    "groundnut": "Groundnut",
    "moongfali": "Groundnut",
    "chilli": "Chilli",
    "mirchi": "Chilli",
}

CROP_CATEGORIES: Dict[str, str] = {
    "Tomato": "Vegetables",
    "Onion": "Vegetables",
    "Potato": "Vegetables",
    "Wheat": "Grains",
    "Paddy (Rice)": "Grains",
    "Maize": "Grains",
    "Turmeric": "Spices",
    "Chilli": "Spices",
    "Soybean": "Oilseeds",
    "Groundnut": "Oilseeds",
}


def _detect_crop(text: str) -> Optional[str]:
    lower = text.lower()
    for alias, canonical in CROP_ALIASES.items():
        if alias in lower:
            return canonical
    for crop in DEFAULT_CROP_BASELINES.keys():
        if crop.lower() in lower:
            return crop
    return None


def parse_voice_listing(text: str) -> Optional[Dict[str, Any]]:
    """
    Extracts structured crop listing fields from natural spoken text, e.g.:
    - 'Sell 10 quintal tomato for 22000'
    - 'ನನ್ನ ಬಳಿ 10 ಕ್ವಿಂಟಾಲ್ ಟೊಮೆಟೊ ಇದೆ, ಮಾರಾಟಕ್ಕೆ ಪಟ್ಟಿ ಮಾಡಿ.' (missing price -> asks user)
    """
    crop = _detect_crop(text)
    if not crop:
        return None

    numbers = [float(n) for n in re.findall(r"\d+(?:\.\d+)?", text)]
    lower = text.lower()
    unit = "Quintal"
    if any(u in lower for u in ("kg", "kilo", "किलो", "ಕೆಜಿ")):
        unit = "Kg"
    elif any(u in lower for u in ("ton", "tonne", "टन", "ಟನ್")):
        unit = "Ton"

    grade = "A"
    if re.search(r"\bgrade\s*b\b|ग्रेड\s*b|ಗ್ರೇಡ್\s*b", lower):
        grade = "B"
    elif re.search(r"\bgrade\s*c\b|ग्रेड\s*c|ಗ್ರೇಡ್\s*c", lower):
        grade = "C"

    missing_fields: list[str] = []
    quantity: Optional[float] = numbers[0] if numbers else None
    min_price: Optional[float] = max(numbers[1], 100.0) if len(numbers) >= 2 else None

    if quantity is None:
        missing_fields.append("quantity")
    if min_price is None:
        missing_fields.append("min_price")

    forecast = predict_crop_price(crop, grade)
    suggested_total = round(forecast["predicted_modal_price"] * (quantity or 10.0), 0)

    return {
        "crop_name": crop,
        "category": CROP_CATEGORIES.get(crop, "Vegetables"),
        "quantity": quantity,
        "unit": unit,
        "quality_grade": grade,
        "min_price": round(min_price, 0) if min_price is not None else None,
        "suggested_min_price": suggested_total,
        "missing_fields": missing_fields,
    }


def _detect_intent(text: str, action_hint: str = "") -> str:
    if action_hint:
        return action_hint
    lower = text.lower()
    if any(w in lower for w in ("profit", "expense", "transport", "commission", "calculator", "मुनाफा", "खर्च", "ಲಾಭ", "ಖರ್ಚು")):
        return "profitability_nav"
    if any(w in lower for w in ("buyer", "who bid", "highest buyer", "खरीदार", "ಖರೀದಿದಾರ")):
        return "buyer_check"
    if any(w in lower for w in ("transaction", "deal status", "order status", "लेनदेन", "ವಹಿವಾಟು")):
        return "transaction_status"
    if any(w in lower for w in ("summary", "status", "dashboard", "my account", "सारांश", "मेरा खाता", "ವಿವರ", "ಸಾರಾಂಶ")):
        return "dashboard_summary"
    if any(w in lower for w in ("login", "register", "sign in", "aadhaar", "otp", "लॉगिन", "आधार", "ಲಾಗಿನ್", "ಆಧಾರ್")):
        return "login_help"
    if any(w in lower for w in ("withdraw", "earning", "money", "payout", "income", "कमाई", "पैसा", "निकासी", "ಗಳಿಕೆ", "ಹಣ")):
        return "earnings_check"
    if any(w in lower for w in ("equipment", "seed", "fertilizer", "tool", "sprayer", "बीज", "खाद", "औज़ार", "ಬೀಜ", "ಗೊಬ್ಬರ")):
        return "equipment_nav"
    if parse_voice_listing(text) and any(
        w in lower for w in ("sell", "list", "post", "add", "bech", "बेच", "सूची", "ಮಾರಾಟ", "ಪಟ್ಟಿ")
    ):
        return "voice_list"
    if any(w in lower for w in ("bid", "offer", "accept", "reject", "बोली", "ಬಿಡ್", "स्वीकार", "ಒಪ್ಪಿ")):
        return "bid_advice"
    if any(w in lower for w in ("list", "sell", "post", "upload", "फसल", "सूची", "ಬೆಳೆ", "ಮಾರಾಟ")):
        return "list_guide"
    if any(w in lower for w in ("utr", "screenshot", "pay", "wallet", "payment", "भुगतान", "ಪಾವತಿ", "ಸ್ಕ್ರೀನ್")):
        return "payment_guide"
    if any(w in lower for w in ("point", "reward", "discount", "पॉइंट", "रिवॉर्ड", "ಪಾಯಿಂಟ್")):
        return "rewards_info"
    if any(w in lower for w in ("demand", "recommend", "forecast", "hold", "when to sell", "मांग", "सलाह", "ಅನುಮಾನ", "ಬೇಡಿಕೆ", "ಶಿಫಾರಸು")):
        return "demand_forecast"
    if any(w in lower for w in ("price", "rate", "mandi", "predict", "market", "भाव", "मंडी", "ಬೆಲೆ", "ಮಂಡಿ")):
        return "price_check"
    return "general"


def _farmer_earnings_snapshot(user: Optional[User]) -> Dict[str, float]:
    if not user or user.role != User.Role.FARMER:
        return {"available": 0.0, "pending": 0.0}
    verified = (
        Transaction.objects.filter(
            farmer=user, verification_status=Transaction.VerificationStatus.VERIFIED
        ).aggregate(total=Sum("amount"))["total"]
        or Decimal("0.00")
    )
    pending = (
        Transaction.objects.filter(
            farmer=user,
            verification_status__in=[
                Transaction.VerificationStatus.AWAITING_PROOF,
                Transaction.VerificationStatus.PROOF_SUBMITTED,
            ],
        ).aggregate(total=Sum("amount"))["total"]
        or Decimal("0.00")
    )
    withdrawn = (
        FarmerWithdrawal.objects.filter(farmer=user)
        .exclude(status=FarmerWithdrawal.Status.REJECTED)
        .aggregate(total=Sum("amount"))["total"]
        or Decimal("0.00")
    )
    available = max(Decimal("0.00"), verified - withdrawn)
    return {"available": float(available), "pending": float(pending)}


def _call_gemini_if_configured(prompt: str, context_summary: str, lang_name: str) -> Optional[str]:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-2.0-flash:generateContent?key={api_key}"
    )
    system_prompt = (
        f"You are AI-KrishiSeva, a friendly voice-first assistant for Indian farmers with limited digital literacy. "
        f"Reply strictly in {lang_name}. Use simple, clear spoken words. Use only the verified live context below. "
        f"Keep answers under 70 words.\n\nContext:\n{context_summary}"
    )
    payload = json.dumps(
        {
            "contents": [{"parts": [{"text": f"{system_prompt}\n\nUser question: {prompt}"}]}]
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=6) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            candidates = data.get("candidates") or []
            if candidates:
                parts = candidates[0].get("content", {}).get("parts", [])
                if parts and parts[0].get("text"):
                    return parts[0]["text"].strip()
    except Exception:
        return None
    return None


def generate_ai_reply(
    user: Optional[User],
    message: str,
    language: str = "en",
    action_hint: str = "",
) -> Dict[str, Any]:
    lang_meta = get_language_meta(language)
    lang_code = lang_meta["code"]
    text = (message or "").strip()

    user_listing = None
    open_count = 0
    highest_overall = 0.0
    if user and user.role == User.Role.FARMER:
        open_qs = CropListing.objects.filter(farmer=user, status=CropListing.Status.OPEN)
        open_count = open_qs.count()
        user_listing = open_qs.order_by("-current_highest_bid").first()
        highest_overall = float(user_listing.current_highest_bid) if user_listing else 0.0
    if not user_listing:
        user_listing = CropListing.objects.filter(status=CropListing.Status.OPEN).first()

    detected_crop = _detect_crop(text) if text else None
    crop = detected_crop or (user_listing.crop_name if user_listing else "Tomato")
    forecast = predict_crop_price(crop, quality_grade="A")
    intent = _detect_intent(text, action_hint=action_hint) if (text or action_hint) else "greeting"
    earnings = _farmer_earnings_snapshot(user)
    ui_action: Optional[Dict[str, Any]] = None

    if intent == "greeting":
        fallback_reply = get_template(lang_code, "greeting")
    elif intent == "dashboard_summary":
        name = (user.full_name or user.username) if user else "Farmer"
        pts = user.reward_points_balance if user else 0
        fallback_reply = get_template(lang_code, "dashboard_summary").format(
            name=name,
            open_count=open_count,
            highest_bid=int(highest_overall),
            available=int(earnings["available"]),
            points=pts,
        )
    elif intent == "voice_list":
        parsed = parse_voice_listing(text)
        if parsed:
            ui_action = {"type": "fill_listing", "fields": parsed}
            missing = parsed.get("missing_fields") or []
            if "quantity" in missing:
                fallback_reply = get_template(lang_code, "voice_crop_missing_qty").format(crop=parsed["crop_name"])
            elif "min_price" in missing:
                fallback_reply = get_template(lang_code, "voice_crop_missing_price").format(
                    quantity=parsed["quantity"],
                    unit=parsed["unit"],
                    crop=parsed["crop_name"],
                    suggested_price=int(parsed["suggested_min_price"]),
                )
            else:
                fallback_reply = get_template(lang_code, "voice_crop_filled").format(
                    quantity=parsed["quantity"],
                    unit=parsed["unit"],
                    crop=parsed["crop_name"],
                    grade=parsed["quality_grade"],
                    min_price=int(parsed["min_price"]),
                )
        else:
            fallback_reply = get_template(lang_code, "list_guide")
            ui_action = {"type": "navigate_tab", "tab": "tabListings"}
    elif intent == "profitability_nav":
        ui_action = {"type": "navigate_tab", "tab": "tabProfit"}
        fallback_reply = (
            "Opening the AI Farmer Profitability Analyzer. Enter your mandi price, direct bid, "
            "transportation, loading/unloading, and commission expenses to see your exact net profit comparison."
        )
    elif intent == "buyer_check":
        active_buyers = User.objects.filter(role=User.Role.BUYER, is_suspended=False).count()
        if user_listing and user_listing.bids.exists():
            top_bid = user_listing.bids.select_related("buyer").order_by("-amount").first()
            b_name = top_bid.buyer.business_name or top_bid.buyer.full_name
            ref_total = round(forecast["current_avg_modal"] * float(user_listing.quantity), 0)
            diff_note = "above" if float(top_bid.amount) >= ref_total else "below"
            fallback_reply = (
                f"There are {active_buyers} verified buyers on the platform. On your {user_listing.crop_name} lot "
                f"({user_listing.quantity} {user_listing.unit}), {b_name} offers the highest bid at INR {float(top_bid.amount):.0f}, "
                f"which is {diff_note} the sample mandi reference total of INR {ref_total:.0f}. Remember to deduct transport/loading costs."
            )
        else:
            fallback_reply = f"There are {active_buyers} verified buyers currently active, and no bids have been placed on your selected lot yet."
    elif intent == "transaction_status":
        tx_qs = Transaction.objects.select_related("listing")
        if user and user.role == User.Role.FARMER:
            tx_qs = tx_qs.filter(farmer=user)
        elif user and user.role == User.Role.BUYER:
            tx_qs = tx_qs.filter(buyer=user)
        latest_tx = tx_qs.order_by("-created_at").first()
        if latest_tx:
            fallback_reply = (
                f"Latest deal {latest_tx.receipt_number} ({latest_tx.listing.crop_name}, INR {float(latest_tx.amount):.0f}) "
                f"is currently '{latest_tx.get_verification_status_display()}'."
            )
        else:
            fallback_reply = "No accepted crop trade transactions found yet."
        ui_action = {"type": "navigate_tab", "tab": "tabSales"}
    elif intent == "earnings_check":
        fallback_reply = get_template(lang_code, "earnings_summary").format(
            available=int(earnings["available"]),
            pending=int(earnings["pending"]),
        )
        ui_action = {"type": "navigate_tab", "tab": "tabSales"}
    elif intent == "equipment_nav":
        pts = user.reward_points_balance if user else 0
        fallback_reply = get_template(lang_code, "equipment_nav").format(points=pts)
        ui_action = {"type": "navigate_tab", "tab": "tabEquipment"}
    elif intent == "login_help":
        fallback_reply = get_template(lang_code, "login_help")
    elif intent == "demand_forecast":
        df = forecast["demand_forecast"]
        rec = forecast["recommendations"]
        fallback_reply = get_template(lang_code, "demand_forecast_template").format(
            crop=forecast["crop_name"],
            demand_level=df["demand_level"],
            score=df["demand_score"],
            tonnes=df["forecasted_7d_demand_tonnes"],
            action=rec["timing_action"],
            best_mandi=forecast["best_mandi"],
            best_price=forecast["best_mandi_price"],
        )
        ui_action = {"type": "navigate_tab", "tab": "tabIntel", "crop": forecast["crop_name"]}
    elif intent == "price_check":
        fallback_reply = get_template(lang_code, "price_template").format(
            crop=forecast["crop_name"],
            grade=forecast["quality_grade"],
            avg=forecast["current_avg_modal"],
            pred=forecast["predicted_modal_price"],
            trend=forecast["trend"],
            best_mandi=forecast["best_mandi"],
            best_price=forecast["best_mandi_price"],
        )
        ui_action = {"type": "navigate_tab", "tab": "tabIntel", "crop": forecast["crop_name"]}
    elif intent == "bid_advice" and user_listing:
        highest = float(user_listing.current_highest_bid)
        min_p = float(user_listing.min_price)
        if highest <= 0:
            fallback_reply = get_template(lang_code, "bid_advice_none").format(
                crop=user_listing.crop_name,
                pred=forecast["predicted_modal_price"],
            )
        elif highest >= min_p * 1.05:
            pct = ((highest - min_p) / max(min_p, 1.0)) * 100.0
            fallback_reply = get_template(lang_code, "bid_advice_accept").format(
                crop=user_listing.crop_name,
                highest=highest,
                min_price=min_p,
                pct=pct,
            )
        else:
            fallback_reply = get_template(lang_code, "bid_advice_wait").format(
                crop=user_listing.crop_name,
                highest=highest,
                min_price=min_p,
                best_mandi=forecast["best_mandi"],
            )
    elif intent == "list_guide":
        fallback_reply = get_template(lang_code, "list_guide")
        ui_action = {"type": "navigate_tab", "tab": "tabListings"}
    elif intent == "payment_guide":
        fallback_reply = get_template(lang_code, "payment_guide")
        ui_action = {"type": "navigate_tab", "tab": "tabSales"}
    elif intent == "rewards_info":
        pts = user.reward_points_balance if user else 100
        fallback_reply = get_template(lang_code, "rewards_info").format(points=pts)
    else:
        fallback_reply = (
            get_template(lang_code, "greeting")
            + " "
            + get_template(lang_code, "price_template").format(
                crop=forecast["crop_name"],
                grade=forecast["quality_grade"],
                avg=forecast["current_avg_modal"],
                pred=forecast["predicted_modal_price"],
                trend=forecast["trend"],
                best_mandi=forecast["best_mandi"],
                best_price=forecast["best_mandi_price"],
            )
        )

    context_summary = (
        f"Crop: {forecast['crop_name']}, Avg Mandi Price: INR {forecast['current_avg_modal']}/qtl, "
        f"ML Forecast: INR {forecast['predicted_modal_price']}/qtl ({forecast['trend']}), "
        f"Best Mandi: {forecast['best_mandi']} (INR {forecast['best_mandi_price']}). "
        f"Open Listings: {open_count}, Withdrawable Earnings: INR {earnings['available']}, "
        f"Reward Points: {user.reward_points_balance if user else 0}."
    )
    # Keep structured voice_list & dashboard_summary deterministic so form-filling & figures stay 100% exact
    llm_reply = None
    if text and intent not in ("voice_list", "dashboard_summary", "earnings_check", "login_help"):
        llm_reply = _call_gemini_if_configured(text, context_summary, lang_meta["name"])

    return {
        "reply": llm_reply or fallback_reply,
        "intent": intent,
        "ui_action": ui_action,
        "language": lang_meta,
        "engine": "gemini-2.0-flash" if llm_reply else "AI-KrishiSeva Voice-First Indic Engine",
        "market_snapshot": {
            "crop_name": forecast["crop_name"],
            "predicted_modal_price": forecast["predicted_modal_price"],
            "best_mandi": forecast["best_mandi"],
            "trend": forecast["trend"],
        },
    }
