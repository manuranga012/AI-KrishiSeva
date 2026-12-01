"""
AI-KrishiSeva Agent: Multilingual Voice & Market Intelligence Assistant.

Understands Kannada, English, Hindi, and mixed Kannada-English questions,
extracting:
- Crop name (across all 62 crops, Kannada names, synonyms, transliterations)
- Market / APMC names (single or two-market comparison, Karnataka towns & mandis)
- Date or forecast period (today, next_week, next_month)
- Intent (market_price, market_compare, highest_price_market, price_forecast,
  demand_forecast, voice_list, dashboard_summary, profitability_nav, etc.)

Always queries stored MarketPriceRecord and Demand Forecaster instead of
inventing prices. When data is unavailable, returns the explicit missing-data response.
"""

import json
import logging
import os
import re
import urllib.request
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

from django.db.models import Sum

from ai_ml.demand_forecaster import compute_crop_demand
from core.models import CropListing, CropSubcategory, FarmerWithdrawal, Transaction, User

from .languages import get_language_meta, get_template
from .ml_predictor import DEFAULT_CROP_BASELINES, compare_crop_markets, predict_crop_price

logger = logging.getLogger(__name__)

# Kannada, Hindi, English, and transliterated crop synonyms
CROP_ALIASES: Dict[str, str] = {
    # Plantation Crops
    "copra": "Copra",
    "ಕೊಬ್ಬರಿ": "Copra",
    "ಕೊಪ್ಪರಿ": "Copra",
    "kobbari": "Copra",
    "koppari": "Copra",
    "dry coconut": "Copra",
    "coconut": "Coconut",
    "ತೆಂಗಿನಕಾಯಿ": "Coconut",
    "ತೆಂಗು": "Coconut",
    "thenginakayi": "Coconut",
    "thengu": "Coconut",
    "nariyal": "Coconut",
    "arecanut": "Arecanut",
    "areca": "Arecanut",
    "supari": "Arecanut",
    "ಅಡಿಕೆ": "Arecanut",
    "adike": "Arecanut",
    "coffee": "Coffee",
    "ಕಾಫಿ": "Coffee",
    "cocoa": "Cocoa",
    "ಕೋಕೋ": "Cocoa",
    # Cereals & Millets
    "ragi": "Ragi",
    "finger millet": "Ragi",
    "ರಾಗಿ": "Ragi",
    "wheat": "Wheat",
    "gehu": "Wheat",
    "gehun": "Wheat",
    "गेहूं": "Wheat",
    "ಗೋಧಿ": "Wheat",
    "godhi": "Wheat",
    "rice": "Rice",
    "paddy": "Rice",
    "dhan": "Rice",
    "chawal": "Rice",
    "धान": "Rice",
    "चावल": "Rice",
    "ಭತ್ತ": "Rice",
    "ಅಕ್ಕಿ": "Rice",
    "bhatta": "Rice",
    "akki": "Rice",
    "maize": "Maize",
    "corn": "Maize",
    "makka": "Maize",
    "मक्का": "Maize",
    "ಮೆಕ್ಕೆಜೋಳ": "Maize",
    "mekkejola": "Maize",
    "jowar": "Jowar",
    "sorghum": "Jowar",
    "ಜೋಳ": "Jowar",
    "jola": "Jowar",
    "bajra": "Bajra",
    "ಸಜ್ಜೆ": "Bajra",
    "foxtail millet": "Foxtail Millet",
    "ನವಣೆ": "Foxtail Millet",
    "little millet": "Little Millet",
    "ಸಾಮೆ": "Little Millet",
    "barley": "Barley",
    "ಬಾರ್ಲಿ": "Barley",
    # Vegetables
    "tomato": "Tomato",
    "tamatar": "Tomato",
    "टमाटर": "Tomato",
    "ಟೊಮೆಟೊ": "Tomato",
    "ಟೊಮೇಟೊ": "Tomato",
    "ಟೊಮ್ಯಾಟೊ": "Tomato",
    "onion": "Onion",
    "pyaz": "Onion",
    "pyaaz": "Onion",
    "प्याज": "Onion",
    "ಈರುಳ್ಳಿ": "Onion",
    "eerulli": "Onion",
    "ullagaddi": "Onion",
    "potato": "Potato",
    "aloo": "Potato",
    "आलू": "Potato",
    "ಆಲೂಗಡ್ಡೆ": "Potato",
    "alugadde": "Potato",
    "beans": "Beans",
    "ಹುರುಳಿಕಾಯಿ": "Beans",
    "carrot": "Carrot",
    "ಕ್ಯಾರೆಟ್": "Carrot",
    "cabbage": "Cabbage",
    "ಎಲೆಕೋಸು": "Cabbage",
    "cauliflower": "Cauliflower",
    "ಹೂಕೋಸು": "Cauliflower",
    "brinjal": "Brinjal",
    "ಬದನೆಕಾಯಿ": "Brinjal",
    "green chilli": "Green Chilli",
    "ಹಸಿರು ಮೆಣಸಿನಕಾಯಿ": "Green Chilli",
    "capsicum": "Capsicum",
    "cucumber": "Cucumber",
    "ಸೌತೆಕಾಯಿ": "Cucumber",
    "drumstick": "Drumstick",
    "ನುಗ್ಗೆಕಾಯಿ": "Drumstick",
    # Oil Seeds
    "groundnut": "Groundnut",
    "peanut": "Groundnut",
    "moongfali": "Groundnut",
    "ಶೇಂಗಾ": "Groundnut",
    "ಕಡಲೆಕಾಯಿ": "Groundnut",
    "shenga": "Groundnut",
    "sunflower": "Sunflower",
    "ಸೂರ್ಯಕಾಂತಿ": "Sunflower",
    "sesame": "Sesame",
    "ಎಳ್ಳು": "Sesame",
    "mustard": "Mustard",
    "ಸಾಸಿವೆ": "Mustard",
    "soybean": "Soybean",
    "soya": "Soybean",
    "ಸೋಯಾಬೀನ್": "Soybean",
    "castor": "Castor",
    "ಹರಳು": "Castor",
    "niger seeds": "Niger Seeds",
    "safflower": "Safflower",
    # Fruits
    "mango": "Mango",
    "ಮಾವಿನಹಣ್ಣು": "Mango",
    "ಮಾವು": "Mango",
    "mavu": "Mango",
    "banana": "Banana",
    "ಬಾಳೆಹಣ್ಣು": "Banana",
    "ಬಾಳೆ": "Banana",
    "papaya": "Papaya",
    "ಪಪ್ಪಾಯಿ": "Papaya",
    "pomegranate": "Pomegranate",
    "ದಾಳಿಂಬೆ": "Pomegranate",
    "grapes": "Grapes",
    "ದ್ರಾಕ್ಷಿ": "Grapes",
    "orange": "Orange",
    "ಕಿತ್ತಳೆ": "Orange",
    "sapota": "Sapota",
    "chikoo": "Sapota",
    "guava": "Guava",
    "watermelon": "Watermelon",
    "jackfruit": "Jackfruit",
    # Honey
    "raw honey": "Raw Honey",
    "forest honey": "Forest Honey",
    "floral honey": "Floral Honey",
    "multifloral honey": "Multifloral Honey",
    "honey": "Raw Honey",
    "ಜೇನುತುಪ್ಪ": "Raw Honey",
    "ಜೇನು": "Raw Honey",
    "jenu": "Raw Honey",
    # Spices
    "turmeric": "Turmeric",
    "haldi": "Turmeric",
    "हल्दी": "Turmeric",
    "ಅರಿಶಿನ": "Turmeric",
    "arishina": "Turmeric",
    "ginger": "Ginger",
    "ಶುಂಠಿ": "Ginger",
    "black pepper": "Black Pepper",
    "ಕಾಳುಮೆಣಸು": "Black Pepper",
    "pepper": "Pepper",
    "ಮೆಣಸು": "Pepper",
    "cardamom": "Cardamom",
    "ಏಲಕ್ಕಿ": "Cardamom",
    "coriander": "Coriander",
    "ಕೊತ್ತಂಬರಿ": "Coriander",
    "cumin": "Cumin",
    "ಜೀರಿಗೆ": "Cumin",
    "cloves": "Cloves",
    "cinnamon": "Cinnamon",
    "dry chilli": "Dry Chilli",
    "chilli": "Dry Chilli",
    "mirchi": "Dry Chilli",
    "ಒಣ ಮೆಣಸಿನಕಾಯಿ": "Dry Chilli",
    # Pulses
    "red gram": "Red Gram",
    "toor": "Red Gram",
    "tur": "Red Gram",
    "ತೊಗರಿ": "Red Gram",
    "togari": "Red Gram",
    "green gram": "Green Gram",
    "moong": "Green Gram",
    "ಹೆಸರು": "Green Gram",
    "black gram": "Black Gram",
    "urad": "Black Gram",
    "ಉದ್ದು": "Black Gram",
    "bengal gram": "Bengal Gram",
    "chana": "Bengal Gram",
    "ಕಡಲೆ": "Bengal Gram",
    "horse gram": "Horse Gram",
    "ಹುರುಳಿ": "Horse Gram",
    "cowpea": "Cowpea",
    "ಅಲಸಂದೆ": "Cowpea",
}

MARKET_ALIASES: Dict[str, str] = {
    "arsikere": "Arsikere",
    "arasikere": "Arsikere",
    "ಅರಸೀಕೆರೆ": "Arsikere",
    "ಅರಸಿಕೆರೆ": "Arsikere",
    "tiptur": "Tiptur",
    "ತಿಪಟೂರು": "Tiptur",
    "ತಿಪಟೂರಿನಲ್ಲಿ": "Tiptur",
    "ತಿಪಟುರು": "Tiptur",
    "hassan": "Hassan",
    "ಹಾಸನ": "Hassan",
    "shivamogga": "Shivamogga",
    "shimoga": "Shivamogga",
    "ಶಿವಮೊಗ್ಗ": "Shivamogga",
    "tumakuru": "Tumakuru",
    "tumkur": "Tumakuru",
    "ತುಮಕೂರು": "Tumakuru",
    "chikkamagaluru": "Chikkamagaluru",
    "chikmagalur": "Chikkamagaluru",
    "ಚಿಕ್ಕಮಗಳೂರು": "Chikkamagaluru",
    "davanagere": "Davanagere",
    "davangere": "Davanagere",
    "ದಾವಣಗೆರೆ": "Davanagere",
    "chitradurga": "Chitradurga",
    "ಚಿತ್ರದುರ್ಗ": "Chitradurga",
    "mandya": "Mandya",
    "ಮಂಡ್ಯ": "Mandya",
    "mysuru": "Mysuru",
    "mysore": "Mysuru",
    "ಮೈಸೂರು": "Mysuru",
    "ramanagara": "Ramanagara",
    "ರಾಮನಗರ": "Ramanagara",
    "kolar": "Kolar",
    "ಕೋಲಾರ": "Kolar",
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "ಬೆಂಗಳೂರು": "Bengaluru",
    "hubballi": "Hubballi",
    "ಹುಬ್ಬಳ್ಳಿ": "Hubballi",
    "nashik": "Nashik",
    "ನಾಸಿಕ್": "Nashik",
    "indore": "Indore",
    "erode": "Erode",
}

CROP_CATEGORIES: Dict[str, str] = {
    "Tomato": "VEGETABLES",
    "Onion": "VEGETABLES",
    "Potato": "VEGETABLES",
    "Wheat": "CEREALS & MILLETS",
    "Rice": "CEREALS & MILLETS",
    "Ragi": "CEREALS & MILLETS",
    "Maize": "CEREALS & MILLETS",
    "Copra": "PLANTATION CROPS",
    "Coconut": "PLANTATION CROPS",
    "Arecanut": "PLANTATION CROPS",
    "Turmeric": "SPICES",
    "Groundnut": "OIL SEEDS",
    "Soybean": "OIL SEEDS",
    "Mango": "FRUITS",
    "Raw Honey": "HONEY",
    "Red Gram": "PULSES",
}


def _contains_kannada(text: str) -> bool:
    return any("\u0c80" <= ch <= "\u0cff" for ch in (text or ""))


def _detect_crop(text: str) -> Optional[str]:
    lower = (text or "").lower()
    # Sort longer aliases first so 'black pepper' wins over 'pepper'
    for alias in sorted(CROP_ALIASES.keys(), key=len, reverse=True):
        if alias in lower:
            return CROP_ALIASES[alias]
    for sub in CropSubcategory.objects.all():
        if sub.name.lower() in lower or (sub.kannada_name and sub.kannada_name in text):
            return sub.name
    for crop in DEFAULT_CROP_BASELINES.keys():
        if crop.lower() in lower:
            return crop
    return None


def _detect_markets(text: str) -> List[str]:
    lower = (text or "").lower()
    found: List[Tuple[int, str]] = []
    seen = set()
    for alias in sorted(MARKET_ALIASES.keys(), key=len, reverse=True):
        pos = lower.find(alias)
        if pos != -1:
            canonical = MARKET_ALIASES[alias]
            if canonical not in seen:
                seen.add(canonical)
                found.append((pos, canonical))
    # Also match unknown market words like "<Place> market" / "<Place> ಮಾರುಕಟ್ಟೆಯಲ್ಲಿ" cleanly
    if not found:
        ignore_words = {
            "which", "best", "highest", "this", "crop", "price", "other", "next", "what",
            "ಯಾವ", "ಈ", "ಇತರೆ", "ಮುಂದಿನ", "ಇತ್ತೀಚಿನ",
        }
        for match in re.finditer(
            r"([a-zA-Z]{3,24}|[\u0c80-\u0cff]{3,24})\s+(?:market|mandi|apmc|ಮಾರುಕಟ್ಟೆಯಲ್ಲಿ|ಮಾರುಕಟ್ಟೆಯ|ಮಾರುಕಟ್ಟೆ|ಮಂಡಿಯಲ್ಲಿ|ಮಂಡಿ)",
            text or "",
            re.I,
        ):
            token = match.group(1).strip()
            if token.lower() not in ignore_words:
                found.append((match.start(), token.title() if token.isascii() else token))
                break
    found.sort(key=lambda x: x[0])
    return [name for _, name in found[:2]]


def _detect_horizon(text: str) -> str:
    lower = (text or "").lower()
    if any(w in lower for w in ("next month", "30 day", "ಮುಂದಿನ ತಿಂಗಳು", "ತಿಂಗಳು", "अगले महीने")):
        return "next_month"
    if any(w in lower for w in ("next week", "7 day", "ಮುಂದಿನ ವಾರ", "ಮುಂದಿನ ದಿನ", "ಏರಿಕೆ", "ಹೇಗಿರಬಹುದು", "अगले हफ्ते")):
        return "next_week"
    return "today"


def parse_voice_listing(text: str) -> Optional[Dict[str, Any]]:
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
    ref_rate = forecast["predicted_modal_price"] or DEFAULT_CROP_BASELINES.get(crop, 2200.0)
    suggested_total = round(ref_rate * (quantity or 10.0), 0)

    sub = CropSubcategory.objects.select_related("category").filter(name__iexact=crop).first()
    category_name = sub.category.name if sub else CROP_CATEGORIES.get(crop, "VEGETABLES")

    return {
        "crop_name": crop,
        "category": category_name,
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
    lower = (text or "").lower()
    crop = _detect_crop(text)
    markets = _detect_markets(text)
    horizon = _detect_horizon(text)

    if any(w in lower for w in ("profit", "expense", "transport", "commission", "calculator", "मुनाफा", "खर्च", "ಲಾಭ", "ಖರ್ಚು")):
        return "profitability_nav"
    if any(w in lower for w in ("buyer", "who bid", "highest buyer", "खरीदार", "ಖರೀದಿದಾರ")):
        return "buyer_check"
    if any(w in lower for w in ("transaction", "deal status", "order status", "लेनदेन", "ವಹಿವಾಟು")):
        return "transaction_status"
    if any(w in lower for w in ("summary", "dashboard", "my account", "सारांश", "मेरा खाता", "ವಿವರ", "ಸಾರಾಂಶ")):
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

    # Market Comparison / Highest Price / Forecasting / Live Price queries
    if (len(markets) >= 2 or "compare" in lower or "ಹೋಲಿಕೆ" in lower) and crop:
        return "market_compare"
    if any(w in lower for w in ("highest", "best market", "more price", "which market", "ಹೆಚ್ಚು ಬೆಲೆ", "ಯಾವ ಮಾರುಕಟ್ಟೆ", "अधिक भाव")) and crop:
        return "highest_price_market"
    if (
        horizon in ("next_week", "next_month")
        or any(w in lower for w in ("expected", "predict", "forecast", "rise", "increase", "ಏರಿಕೆ", "ಹೇಗಿರಬಹುದು", "ಮುನ್ಸೂಚನೆ"))
    ) and crop:
        if any(w in lower for w in ("demand", "ಬೇಡಿಕೆ", "मांग")):
            return "demand_forecast"
        return "price_forecast"
    if any(w in lower for w in ("demand", "ಬೇಡಿಕೆ", "मांग")):
        return "demand_forecast"
    if crop and (markets or any(w in lower for w in ("price", "rate", "mandi", "market", "ಎಷ್ಟು", "ಬೆಲೆ", "ಮಾರುಕಟ್ಟೆ", "ಮಂಡಿ", "भाव", "मंडी"))):
        return "market_price"

    if any(w in lower for w in ("bid", "offer", "accept", "reject", "बोली", "ಬಿಡ್", "स्वीकार", "ಒಪ್ಪಿ")):
        return "bid_advice"
    if any(w in lower for w in ("list", "sell", "post", "upload", "फसल", "सूची", "ಬೆಳೆ", "ಮಾರಾಟ")):
        return "list_guide"
    if any(w in lower for w in ("utr", "screenshot", "pay", "wallet", "payment", "भुगतान", "ಪಾವತಿ", "ಸ್ಕ್ರೀನ್")):
        return "payment_guide"
    if any(w in lower for w in ("point", "reward", "discount", "पॉइंट", "रिवॉर्ड", "ಪಾಯಿಂಟ್")):
        return "rewards_info"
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


def _call_gemini_if_configured(prompt: str, context_summary: str, lang_name: str) -> Tuple[Optional[str], Optional[str]]:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None, None
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-2.0-flash:generateContent?key={api_key}"
    )
    system_prompt = (
        f"You are AI-KrishiSeva, a friendly voice-first assistant for Indian farmers. "
        f"Reply strictly in {lang_name}. Use only the exact verified prices & dates below without inventing numbers. "
        f"Keep answers concise.\n\nContext:\n{context_summary}"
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
                    return parts[0]["text"].strip(), None
        return None, "External Gemini service returned empty output; answered using local verified data engine."
    except Exception as exc:
        logger.warning("Gemini API request failed; using local verified data engine: %s", exc)
        return None, "External Gemini AI service is currently unavailable; answered using local verified data engine."


def _fmt_market_place(m: Dict[str, Any], lang_code: str) -> str:
    dist = (m.get("district") or "").strip()
    state = (m.get("state") or "").strip()
    loc_parts = [p for p in (dist, state) if p]
    if not loc_parts:
        return m["mandi_name"]
    loc_str = ", ".join(loc_parts)
    if lang_code == "kn":
        return f"{m['mandi_name']} ({loc_str} ಜಿಲ್ಲೆ)" if dist else f"{m['mandi_name']} ({loc_str})"
    return f"{m['mandi_name']} ({loc_str})"


def _fmt_source_line(source: str, fetched_at: Optional[str], is_demo: bool, lang_code: str) -> str:
    mode_tag = "DEMO DATA" if is_demo else "LIVE DATA"
    ts_clean = (fetched_at or "").replace("T", " ")[:19] or "N/A"
    src_clean = source or ("Agmarknet (Demo Sample)" if is_demo else "data.gov.in / AGMARKNET Live")
    if lang_code == "kn":
        return f"ದತ್ತಾಂಶ ಮೂಲ [{mode_tag}]: {src_clean} | ಕೊನೆಯ ನವೀಕರಣ: {ts_clean}"
    return f"Data Source [{mode_tag}]: {src_clean} | Last Updated: {ts_clean}"


def generate_ai_reply(
    user: Optional[User],
    message: str,
    language: str = "en",
    action_hint: str = "",
    mode: str = "auto",
) -> Dict[str, Any]:
    text = (message or "").strip()
    effective_lang = "kn" if _contains_kannada(text) else (language or "en")
    lang_meta = get_language_meta(effective_lang)
    lang_code = lang_meta["code"]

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
    markets = _detect_markets(text) if text else []
    horizon = _detect_horizon(text) if text else "today"
    crop = detected_crop or (user_listing.crop_name if user_listing else "Tomato")
    primary_market = markets[0] if markets else ""
    secondary_market = markets[1] if len(markets) >= 2 else ""

    forecast = predict_crop_price(crop, quality_grade="A", mandi_name=primary_market, mode=mode)
    comparison = compare_crop_markets(crop, target_market=primary_market, compare_market=secondary_market, mode=mode)
    intent = _detect_intent(text, action_hint=action_hint) if (text or action_hint) else "greeting"
    earnings = _farmer_earnings_snapshot(user)
    ui_action: Optional[Dict[str, Any]] = None
    price_cards: List[Dict[str, Any]] = []
    forecast_card: Optional[Dict[str, Any]] = None

    missing_kn = "ಈ ಮಾರುಕಟ್ಟೆಯ ಇತ್ತೀಚಿನ ಬೆಲೆ ಮಾಹಿತಿ ಲಭ್ಯವಿಲ್ಲ. ದಯವಿಟ್ಟು ನಂತರ ಪ್ರಯತ್ನಿಸಿ."
    missing_en = "Latest price information for this market/crop is not available right now. Please try again later."
    live_unavail_kn = (
        f"ಲೈವ್ AGMARKNET / data.gov.in ದತ್ತಾಂಶ ಪ್ರಸ್ತುತ ಲಭ್ಯವಿಲ್ಲ ({forecast.get('sync_status', {}).get('last_sync_message', 'API key not configured')}). "
        "ಖಚಿತವಲ್ಲದ ಬೆಲೆಗಳನ್ನು ರಚಿಸಲಾಗಿಲ್ಲ; ದಯವಿಟ್ಟು Demo Mode ಬಳಸಿ ಅಥವಾ Sync ನಡೆಸಿ."
    )
    live_unavail_en = (
        f"Live AGMARKNET / data.gov.in market data is currently unavailable ({forecast.get('sync_status', {}).get('last_sync_message', 'API not synced')}). "
        "No live price was invented; sync official data or switch to Demo Mode."
    )

    if intent == "greeting":
        fallback_reply = get_template(lang_code, "greeting")
    elif intent in ("market_price", "market_compare", "highest_price_market"):
        req_m = comparison.get("requested_market")
        cmp_m = comparison.get("compare_market")
        hi_m = comparison.get("highest_market")

        if forecast.get("live_unavailable"):
            fallback_reply = live_unavail_kn if lang_code == "kn" else live_unavail_en
        elif not comparison["found"] or (primary_market and comparison.get("requested_market_missing")):
            fallback_reply = missing_kn if lang_code == "kn" else missing_en
        else:
            price_cards = comparison["markets"][:4]
            src_footer = _fmt_source_line(
                hi_m.get("source", ""),
                hi_m.get("fetched_at") or forecast.get("last_updated"),
                comparison.get("is_demo_data", True),
                lang_code,
            )
            hi_place = _fmt_market_place(hi_m, lang_code)
            if intent == "market_compare":
                rows_to_show = [m for m in (req_m, cmp_m) if m] or comparison["markets"][:3]
                price_cards = rows_to_show
                lines = [
                    f"{_fmt_market_place(m, lang_code)} ({m['price_date']}): ₹{m['modal_price']:,.0f}/qtl (Min ₹{m['min_price']:,.0f} – Max ₹{m['max_price']:,.0f})"
                    for m in rows_to_show
                ]
                diff_txt = ""
                if len(rows_to_show) >= 2:
                    sorted_two = sorted(rows_to_show, key=lambda x: x["modal_price"], reverse=True)
                    diff = sorted_two[0]["modal_price"] - sorted_two[1]["modal_price"]
                    diff_txt = (
                        f" {sorted_two[0]['mandi_name']} ₹{diff:,.0f}/ಕ್ವಿಂಟಾಲ್ ಹೆಚ್ಚು ದರ ನೀಡುತ್ತಿದೆ."
                        if lang_code == "kn"
                        else f" {sorted_two[0]['mandi_name']} leads by ₹{diff:,.0f}/quintal."
                    )
                if lang_code == "kn":
                    fallback_reply = (
                        f"{comparison['crop_name']} ಮಾರುಕಟ್ಟೆ ಬೆಲೆ ಹೋಲಿಕೆ:\n• "
                        + "\n• ".join(lines)
                        + f"\nಅತ್ಯಧಿಕ ಬೆಲೆ ಮಾರುಕಟ್ಟೆ: {hi_place} (₹{hi_m['modal_price']:,.0f}/qtl).{diff_txt}\n{src_footer}"
                    )
                else:
                    fallback_reply = (
                        f"{comparison['crop_name']} market comparison ({rows_to_show[0]['unit']}):\n• "
                        + "\n• ".join(lines)
                        + f"\nHighest price market: {hi_place} (₹{hi_m['modal_price']:,.0f}/qtl).{diff_txt}\n{src_footer}"
                    )
            elif intent == "highest_price_market":
                top_lines = [
                    f"{_fmt_market_place(m, lang_code)}: ₹{m['modal_price']:,.0f}/qtl ({m['price_date']})"
                    for m in comparison["markets"][:3]
                ]
                if lang_code == "kn":
                    fallback_reply = (
                        f"{comparison['crop_name']} ಗೆ ಅತ್ಯಧಿಕ ಬೆಲೆ {hi_place} ಮಾರುಕಟ್ಟೆಯಲ್ಲಿದೆ: "
                        f"₹{hi_m['modal_price']:,.0f} ಪ್ರತಿ ಕ್ವಿಂಟಾಲ್ (ಕನಿಷ್ಠ ₹{hi_m['min_price']:,.0f}, ಗರಿಷ್ಠ ₹{hi_m['max_price']:,.0f}, ದಿನಾಂಕ: {hi_m['price_date']}).\n"
                        f"ಹೋಲಿಕೆ: " + " | ".join(top_lines) + f"\n{src_footer}"
                    )
                else:
                    fallback_reply = (
                        f"Highest observed price for {comparison['crop_name']} is in {hi_place} at "
                        f"₹{hi_m['modal_price']:,.0f}/quintal (Min ₹{hi_m['min_price']:,.0f}, Max ₹{hi_m['max_price']:,.0f}, Market Date: {hi_m['price_date']}).\n"
                        f"Comparison: " + " | ".join(top_lines) + f"\n{src_footer}"
                    )
            else:
                focus = req_m or hi_m
                focus_place = _fmt_market_place(focus, lang_code)
                others = [m for m in comparison["markets"] if m["mandi_name"] != focus["mandi_name"]][:2]
                comp_str = " | ".join(f"{_fmt_market_place(m, lang_code)}: ₹{m['modal_price']:,.0f}" for m in [focus] + others)
                if lang_code == "kn":
                    fallback_reply = (
                        f"{focus_place} ಮಾರುಕಟ್ಟೆಯಲ್ಲಿ {comparison['crop_name']} ಬೆಲೆ ₹{focus['modal_price']:,.0f} ಪ್ರತಿ ಕ್ವಿಂಟಾಲ್ "
                        f"(ಕನಿಷ್ಠ ₹{focus['min_price']:,.0f}, ಗರಿಷ್ಠ ₹{focus['max_price']:,.0f}, ದಿನಾಂಕ: {focus['price_date']}).\n"
                        f"ಹೋಲಿಕೆ: {comp_str}.\nಅತ್ಯಧಿಕ ಬೆಲೆ: {hi_place} (₹{hi_m['modal_price']:,.0f}/qtl).\n{src_footer}"
                    )
                else:
                    fallback_reply = (
                        f"Latest {comparison['crop_name']} rate in {focus_place} ({focus['price_date']}): "
                        f"Modal ₹{focus['modal_price']:,.0f}/quintal (Min ₹{focus['min_price']:,.0f}, Max ₹{focus['max_price']:,.0f}). "
                        f"Comparison: {comp_str}. Highest price: {hi_place} (₹{hi_m['modal_price']:,.0f}/qtl).\n{src_footer}"
                    )
            ui_action = {"type": "navigate_tab", "tab": "tabIntel", "crop": comparison["crop_name"]}
    elif intent in ("price_forecast", "price_check"):
        price_cards = comparison.get("markets", [])[:3]
        if forecast.get("live_unavailable"):
            fallback_reply = live_unavail_kn if lang_code == "kn" else live_unavail_en
        elif not forecast["forecast_available"]:
            fallback_reply = missing_kn if lang_code == "kn" else (
                f"Historical records for {crop} ({primary_market or 'all markets'}) are insufficient ({forecast['observation_count']} records) to generate a reliable ML price forecast."
            )
        else:
            target_pred = forecast["predicted_30d_modal_price"] if horizon == "next_month" else forecast["predicted_modal_price"]
            period_label_kn = "ಮುಂದಿನ 30 ದಿನಗಳಲ್ಲಿ" if horizon == "next_month" else "ಮುಂದಿನ 7 ದಿನಗಳಲ್ಲಿ"
            period_label_en = "next 30 days" if horizon == "next_month" else "next 7 days"
            dir_kn = {"Rising": "ಏರಿಕೆಯಾಗುವ ಸಾಧ್ಯತೆ ಇದೆ", "Cooling": "ಸ್ವಲ್ಪ ಇಳಿಕೆಯಾಗುವ ಸಾಧ್ಯತೆ ಇದೆ", "Stable": "ಸ್ಥಿರವಾಗಿರುವ ಸಾಧ್ಯತೆ ಇದೆ"}.get(forecast["trend"], "ಸ್ಥಿರ")
            src_footer = _fmt_source_line(
                forecast.get("data_source_type", ""),
                forecast.get("last_updated"),
                forecast.get("is_demo_data", True),
                lang_code,
            )
            forecast_card = {
                "crop_name": forecast["crop_name"],
                "market": primary_market or forecast["best_mandi"],
                "current_observed_modal": forecast["current_observed_modal"],
                "predicted_price": target_pred,
                "low": forecast["predicted_min_price"],
                "high": forecast["predicted_max_price"],
                "trend": forecast["trend"],
                "confidence_pct": forecast["confidence_pct"],
                "latest_date": forecast["latest_observed_date"],
                "factors": forecast["influencing_factors"],
                "horizon": period_label_en,
            }
            if lang_code == "kn":
                fallback_reply = (
                    f"{primary_market or forecast['best_mandi']} ಭಾಗದಲ್ಲಿ {forecast['crop_name']} ಬೆಲೆ {period_label_kn} {dir_kn} "
                    f"(ಖಚಿತವಲ್ಲದ ಅಂದಾಜು). ಪ್ರಸ್ತುತ ದಾಖಲಿತ ಬೆಲೆ: ₹{forecast['current_observed_modal']:,.0f}/ಕ್ವಿಂಟಾಲ್ ({forecast['latest_observed_date']}), "
                    f"ಅಂದಾಜು ಶ್ರೇಣಿ: ₹{forecast['predicted_min_price']:,.0f} – ₹{forecast['predicted_max_price']:,.0f}/ಕ್ವಿಂಟಾಲ್. "
                    f"ಮಾದರಿ ವಿಶ್ವಾಸಾರ್ಹತೆ: {forecast['confidence_pct'] or 'N/A'}%.\n{src_footer}"
                )
            else:
                fallback_reply = (
                    f"{forecast['crop_name']} ({primary_market or forecast['best_mandi']}): Observed modal ₹{forecast['current_observed_modal']:,.0f}/qtl "
                    f"({forecast['latest_observed_date']}). For the {period_label_en}, ML estimate indicates a {forecast['trend']} trend around "
                    f"₹{target_pred:,.0f}/qtl (interval ₹{forecast['predicted_min_price']:,.0f}–₹{forecast['predicted_max_price']:,.0f}, "
                    f"validation accuracy: {forecast['confidence_pct'] or 'N/A'}%). Analytical estimate only; prices are not guaranteed.\n{src_footer}"
                )
            ui_action = {"type": "navigate_tab", "tab": "tabIntel", "crop": forecast["crop_name"]}
    elif intent == "demand_forecast":
        df = compute_crop_demand(crop, location_filter=primary_market, mode=mode)
        if lang_code == "kn":
            fallback_reply = (
                f"{df['crop_name']} ಬೇಡಿಕೆ ವಿಶ್ಲೇಷಣೆ: {df['demand_level']} (ಅಂಕ {df['demand_score']}/100). "
                f"ಮುಂದಿನ 7 ದಿನಗಳ ಅಂದಾಜು ಬೇಡಿಕೆ: {df['expected_7d_demand_quintals']} ಕ್ವಿಂಟಾಲ್ "
                f"(ಸಕ್ರಿಯ ಬಿಡ್‌ಗಳು: {df['total_bids']}, ಪೂರ್ಣಗೊಂಡ ಆರ್ಡರ್‌ಗಳು: {df['completed_orders_count']}). "
                f"ಸ್ಥಿತಿ: {df['supply_demand_imbalance']}."
            )
        else:
            fallback_reply = (
                f"Independent Demand Forecast for {df['crop_name']}: {df['demand_level']} ({df['demand_score']}/100). "
                f"Expected 7-day demand: {df['expected_7d_demand_quintals']} quintals (30-day: {df['expected_30d_demand_quintals']} qtl) "
                f"based on {df['total_bids']} platform bids, {df['completed_orders_count']} completed orders, and arrivals. "
                f"Supply balance: {df['supply_demand_imbalance']}."
            )
        ui_action = {"type": "navigate_tab", "tab": "tabIntel", "crop": df["crop_name"]}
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
            "transportation, loading/unloading, and commission expenses to see your net earnings comparison."
        )
    elif intent == "buyer_check":
        active_buyers = User.objects.filter(role=User.Role.BUYER, is_suspended=False).count()
        if user_listing and user_listing.bids.exists():
            top_bid = user_listing.bids.select_related("buyer").order_by("-amount").first()
            b_name = top_bid.buyer.business_name or top_bid.buyer.full_name
            fallback_reply = (
                f"There are {active_buyers} verified buyers on the platform. On your {user_listing.crop_name} lot, "
                f"{b_name} offers the highest bid at INR {float(top_bid.amount):.0f}."
            )
        else:
            fallback_reply = f"There are {active_buyers} verified buyers currently active, and no bids on your selected lot yet."
    elif intent == "transaction_status":
        tx_qs = Transaction.objects.select_related("listing")
        if user and user.role == User.Role.FARMER:
            tx_qs = tx_qs.filter(farmer=user)
        elif user and user.role == User.Role.BUYER:
            tx_qs = tx_qs.filter(buyer=user)
        latest_tx = tx_qs.order_by("-created_at").first()
        fallback_reply = (
            f"Latest deal {latest_tx.receipt_number} ({latest_tx.listing.crop_name}, INR {float(latest_tx.amount):.0f}) is '{latest_tx.get_verification_status_display()}'."
            if latest_tx
            else "No accepted crop trade transactions found yet."
        )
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
    elif intent == "bid_advice" and user_listing:
        highest = float(user_listing.current_highest_bid)
        min_p = float(user_listing.min_price)
        if highest <= 0:
            fallback_reply = get_template(lang_code, "bid_advice_none").format(
                crop=user_listing.crop_name,
                pred=forecast["predicted_modal_price"] or forecast.get("current_observed_modal") or min_p,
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
        fallback_reply = get_template(lang_code, "greeting")

    # Never override deterministic DB market price/compare/forecast/voice answers with ungrounded LLM numbers
    llm_reply = None
    service_notice = None
    deterministic_intents = (
        "voice_list",
        "dashboard_summary",
        "earnings_check",
        "login_help",
        "market_price",
        "market_compare",
        "highest_price_market",
        "price_forecast",
        "demand_forecast",
    )
    if text and intent not in deterministic_intents:
        context_summary = (
            f"Crop: {forecast['crop_name']}, Observed Avg: INR {forecast['current_avg_modal']}/qtl, "
            f"Best Mandi: {forecast['best_mandi']} (INR {forecast['best_mandi_price']})."
        )
        llm_reply, service_notice = _call_gemini_if_configured(text, context_summary, lang_meta["name"])

    return {
        "reply": llm_reply or fallback_reply,
        "intent": intent,
        "ui_action": ui_action,
        "language": lang_meta,
        "engine": "gemini-2.0-flash" if llm_reply else "AI-KrishiSeva Verified Market & Voice Engine",
        "service_notice": service_notice,
        "entities": {
            "crop_name": detected_crop,
            "markets": markets,
            "horizon": horizon,
        },
        "price_comparison": price_cards,
        "forecast_card": forecast_card,
        "historical_series": forecast.get("historical_series", []),
        "forward_outlook": forecast.get("forward_outlook", []),
        "data_mode": forecast.get("active_mode", "demo"),
        "data_mode_label": forecast.get("data_mode_label", "DEMO DATA"),
        "live_unavailable": forecast.get("live_unavailable", False),
        "data_source": forecast.get("data_source_type"),
        "last_updated": forecast.get("last_updated"),
        "is_demo_data": forecast.get("is_demo_data", True),
        "market_snapshot": {
            "crop_name": forecast["crop_name"],
            "predicted_modal_price": forecast["predicted_modal_price"],
            "best_mandi": forecast["best_mandi"],
            "trend": forecast["trend"],
        },
    }
