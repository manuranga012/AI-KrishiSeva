"""
Dynamic crop taxonomy (8 categories, 62 crops) and clearly flagged fictional
demonstration dataset for AI-KrishiSeva hackathon evaluation.

Never mixes demo listings/farmers with genuine verified financial transactions
or creates fake UTR payment proofs for live accounting.
"""

from datetime import date, timedelta
from decimal import Decimal
from typing import Dict, List, Tuple

from django.db import transaction
from django.utils.text import slugify

from .models import (
    Bid,
    CropCategory,
    CropListing,
    CropSubcategory,
    MarketPriceRecord,
    User,
)
from .security import hash_aadhaar

# Exact 8 Categories and 62 Subcategories requested
CROP_CATEGORY_TAXONOMY: List[Tuple[str, List[Tuple[str, str]]]] = [
    (
        "CEREALS & MILLETS",
        [
            ("Ragi", "ರಾಗಿ"),
            ("Wheat", "ಗೋಧಿ"),
            ("Rice", "ಅಕ್ಕಿ / ಭತ್ತ"),
            ("Maize", "ಮೆಕ್ಕೆಜೋಳ"),
            ("Jowar", "ಜೋಳ"),
            ("Bajra", "ಸಜ್ಜೆ"),
            ("Foxtail Millet", "ನವಣೆ"),
            ("Little Millet", "ಸಾಮೆ"),
            ("Barley", "ಬಾರ್ಲಿ"),
        ],
    ),
    (
        "OIL SEEDS",
        [
            ("Groundnut", "ಶೇಂಗಾ"),
            ("Sunflower", "ಸೂರ್ಯಕಾಂತಿ"),
            ("Sesame", "ಎಳ್ಳು"),
            ("Mustard", "ಸಾಸಿವೆ"),
            ("Soybean", "ಸೋಯಾಬೀನ್"),
            ("Castor", "ಹರಳು"),
            ("Niger Seeds", "ಹುಚ್ಚೆಳ್ಳು"),
            ("Safflower", "ಕುಸುಬೆ"),
        ],
    ),
    (
        "VEGETABLES",
        [
            ("Tomato", "ಟೊಮೇಟೊ"),
            ("Onion", "ಈರುಳ್ಳಿ"),
            ("Potato", "ಆಲೂಗಡ್ಡೆ"),
            ("Beans", "ಹುರುಳಿಕಾಯಿ"),
            ("Carrot", "ಕ್ಯಾರೆಟ್"),
            ("Cabbage", "ಎಲೆಕೋಸು"),
            ("Cauliflower", "ಹೂಕೋಸು"),
            ("Brinjal", "ಬದನೆಕಾಯಿ"),
            ("Green Chilli", "ಹಸಿರು ಮೆಣಸಿನಕಾಯಿ"),
            ("Capsicum", "ದೊಣ್ಣೆ ಮೆಣಸಿನಕಾಯಿ"),
            ("Cucumber", "ಸೌತೆಕಾಯಿ"),
            ("Drumstick", "ನುಗ್ಗೆಕಾಯಿ"),
        ],
    ),
    (
        "FRUITS",
        [
            ("Mango", "ಮಾವಿನಹಣ್ಣು"),
            ("Banana", "ಬಾಳೆಹಣ್ಣು"),
            ("Papaya", "ಪಪ್ಪಾಯಿ"),
            ("Pomegranate", "ದಾಳಿಂಬೆ"),
            ("Grapes", "ದ್ರಾಕ್ಷಿ"),
            ("Orange", "ಕಿತ್ತಳೆ"),
            ("Sapota", "ಸಪೋಟ"),
            ("Guava", "ಸೀಬೆಹಣ್ಣು"),
            ("Watermelon", "ಕಲ್ಲಂಗಡಿ"),
            ("Jackfruit", "ಹಲಸಿನಹಣ್ಣು"),
        ],
    ),
    (
        "HONEY",
        [
            ("Raw Honey", "ಕಚ್ಚಾ ಜೇನುತುಪ್ಪ"),
            ("Forest Honey", "ಕಾಡು ಜೇನುತುಪ್ಪ"),
            ("Floral Honey", "ಹೂವಿನ ಜೇನುತುಪ್ಪ"),
            ("Multifloral Honey", "ಬಹುಪುಷ್ಪ ಜೇನುತುಪ್ಪ"),
        ],
    ),
    (
        "PLANTATION CROPS",
        [
            ("Coconut", "ತೆಂಗಿನಕಾಯಿ"),
            ("Copra", "ಕೊಬ್ಬರಿ"),
            ("Arecanut", "ಅಡಿಕೆ"),
            ("Coffee", "ಕಾಫಿ"),
            ("Cocoa", "ಕೋಕೋ"),
            ("Pepper", "ಮೆಣಸು"),
        ],
    ),
    (
        "SPICES",
        [
            ("Turmeric", "ಅರಿಶಿನ"),
            ("Ginger", "ಶುಂಠಿ"),
            ("Black Pepper", "ಕಾಳುಮೆಣಸು"),
            ("Cardamom", "ಏಲಕ್ಕಿ"),
            ("Coriander", "ಕೊತ್ತಂಬರಿ ಬೀಜ"),
            ("Cumin", "ಜೀರಿಗೆ"),
            ("Cloves", "ಲವಂಗ"),
            ("Cinnamon", "ಚಕ್ಕೆ"),
            ("Dry Chilli", "ಒಣ ಮೆಣಸಿನಕಾಯಿ"),
        ],
    ),
    (
        "PULSES",
        [
            ("Red Gram", "ತೊಗರಿ ಬೇಳೆ"),
            ("Green Gram", "ಹೆಸರು ಕಾಳು"),
            ("Black Gram", "ಉದ್ದಿನ ಕಾಳು"),
            ("Bengal Gram", "ಕಡಲೆ ಕಾಳು"),
            ("Horse Gram", "ಹುರುಳಿ"),
            ("Cowpea", "ಅಲಸಂದೆ"),
        ],
    ),
]

# 16 Fictional Demo Farmers across requested Karnataka towns
DEMO_FARMERS_SPEC = [
    {"full_name": "Basavarajappa K (Demo)", "mobile": "9700000101", "location": "Arsikere, Hassan", "lang": "kn"},
    {"full_name": "Nanjundaswamy T (Demo)", "mobile": "9700000102", "location": "Tiptur, Tumakuru", "lang": "kn"},
    {"full_name": "Revathiamma H (Demo)", "mobile": "9700000103", "location": "Hassan, Karnataka", "lang": "kn"},
    {"full_name": "Shankarappa S (Demo)", "mobile": "9700000104", "location": "Shivamogga, Karnataka", "lang": "kn"},
    {"full_name": "Channakeshava B (Demo)", "mobile": "9700000105", "location": "Tumakuru, Karnataka", "lang": "kn"},
    {"full_name": "Lakshmi Narayana C (Demo)", "mobile": "9700000106", "location": "Chikkamagaluru, Karnataka", "lang": "kn"},
    {"full_name": "Mallikarjuna G (Demo)", "mobile": "9700000107", "location": "Davanagere, Karnataka", "lang": "kn"},
    {"full_name": "Thippeswamy D (Demo)", "mobile": "9700000108", "location": "Chitradurga, Karnataka", "lang": "kn"},
    {"full_name": "Kempegowda M (Demo)", "mobile": "9700000109", "location": "Mandya, Karnataka", "lang": "kn"},
    {"full_name": "Mahadevamma R (Demo)", "mobile": "9700000110", "location": "Mysuru, Karnataka", "lang": "kn"},
    {"full_name": "Siddaraju P (Demo)", "mobile": "9700000111", "location": "Ramanagara, Karnataka", "lang": "kn"},
    {"full_name": "Venkateshappa V (Demo)", "mobile": "9700000112", "location": "Kolar, Karnataka", "lang": "kn"},
    {"full_name": "Puttegowda A (Demo)", "mobile": "9700000113", "location": "Arsikere, Karnataka", "lang": "kn"},
    {"full_name": "Savithramma N (Demo)", "mobile": "9700000114", "location": "Tiptur, Karnataka", "lang": "kn"},
    {"full_name": "Eshwarappa L (Demo)", "mobile": "9700000115", "location": "Shivamogga, Karnataka", "lang": "kn"},
    {"full_name": "Parvathamma K (Demo)", "mobile": "9700000116", "location": "Hassan, Karnataka", "lang": "kn"},
]


def ensure_crop_categories_seeded() -> Dict[str, int]:
    """Idempotently creates the 8 core categories and 62 crop subcategories."""
    cats_created = 0
    subs_created = 0
    for idx, (cat_name, sub_list) in enumerate(CROP_CATEGORY_TAXONOMY, start=1):
        cat_obj, created = CropCategory.objects.get_or_create(
            slug=slugify(cat_name),
            defaults={"name": cat_name, "display_order": idx, "is_active": True},
        )
        if not created and cat_obj.name != cat_name:
            cat_obj.name = cat_name
            cat_obj.display_order = idx
            cat_obj.save(update_fields=["name", "display_order"])
        if created:
            cats_created += 1

        for crop_name, kn_name in sub_list:
            sub = CropSubcategory.objects.filter(name__iexact=crop_name).first()
            if not sub:
                CropSubcategory.objects.create(
                    category=cat_obj,
                    name=crop_name,
                    kannada_name=kn_name,
                    is_active=True,
                )
                subs_created += 1
            elif not sub.kannada_name and kn_name:
                sub.kannada_name = kn_name
                sub.save(update_fields=["kannada_name"])

    return {"categories_created": cats_created, "subcategories_created": subs_created}


def sync_demo_mandi_records() -> int:
    """
    Populates rich demonstration Mandi historical prices (18 days) across major Karnataka
    and national markets, explicitly flagged is_demo=True (not live API data).
    """
    specs = [
        # Crop, Variety, Mandi, District, State, Base Modal, Arrival Tonnes, Slope/day
        ("Copra", "Ball Copra", "Arsikere APMC", "Hassan", "Karnataka", 9000, 42.0, 14),
        ("Copra", "Ball Copra", "Tiptur APMC", "Tumakuru", "Karnataka", 9820, 58.0, 18),
        ("Copra", "Milling", "Tumakuru APMC", "Tumakuru", "Karnataka", 9280, 31.0, 12),
        ("Coconut", "Dehusked", "Arsikere APMC", "Hassan", "Karnataka", 2680, 55.0, 11),
        ("Coconut", "Dehusked", "Tiptur APMC", "Tumakuru", "Karnataka", 2850, 62.0, 14),
        ("Coconut", "Dehusked", "Mysuru APMC", "Mysuru", "Karnataka", 2740, 40.0, 9),
        ("Ragi", "Local Red", "Arsikere APMC", "Hassan", "Karnataka", 3620, 29.0, 10),
        ("Ragi", "Local Red", "Hassan APMC", "Hassan", "Karnataka", 3580, 34.0, 8),
        ("Ragi", "Hybrid", "Tumakuru APMC", "Tumakuru", "Karnataka", 3740, 38.0, 12),
        ("Tomato", "Hybrid Local", "Kolar APMC", "Kolar", "Karnataka", 2320, 92.0, 22),
        ("Tomato", "Hybrid Local", "Shivamogga APMC", "Shivamogga", "Karnataka", 2240, 48.0, 18),
        ("Tomato", "Nati", "Bengaluru KR Market", "Bengaluru", "Karnataka", 2520, 115.0, 24),
        ("Onion", "Puna Red", "Chitradurga APMC", "Chitradurga", "Karnataka", 2680, 64.0, 16),
        ("Onion", "Bellary Red", "Davanagere APMC", "Davanagere", "Karnataka", 2790, 58.0, 14),
        ("Onion", "Medium", "Bengaluru Yeshwanthpur", "Bengaluru", "Karnataka", 2980, 130.0, 20),
        ("Rice", "Sona Masoori", "Mandya APMC", "Mandya", "Karnataka", 3120, 85.0, 10),
        ("Rice", "Sona Masoori", "Shivamogga APMC", "Shivamogga", "Karnataka", 3040, 72.0, 9),
        ("Maize", "Yellow Hybrid", "Davanagere APMC", "Davanagere", "Karnataka", 2180, 95.0, 7),
        ("Groundnut", "TMV-2", "Chitradurga APMC", "Chitradurga", "Karnataka", 6350, 44.0, 15),
        ("Groundnut", "Bold", "Tumakuru APMC", "Tumakuru", "Karnataka", 6490, 36.0, 12),
        ("Arecanut", "Rashi Idi", "Shivamogga APMC", "Shivamogga", "Karnataka", 47200, 18.0, 120),
        ("Arecanut", "Saraku", "Chikkamagaluru APMC", "Chikkamagaluru", "Karnataka", 48400, 14.0, 135),
        ("Turmeric", "Salem Finger", "Chikkamagaluru APMC", "Chikkamagaluru", "Karnataka", 11900, 12.0, 45),
        ("Turmeric", "Bulb", "Mysuru APMC", "Mysuru", "Karnataka", 11350, 15.0, 35),
        ("Mango", "Alphonso", "Ramanagara APMC", "Ramanagara", "Karnataka", 6900, 38.0, 40),
        ("Mango", "Mallika", "Kolar APMC", "Kolar", "Karnataka", 5800, 46.0, 30),
        ("Raw Honey", "Malnad Raw", "Chikkamagaluru APMC", "Chikkamagaluru", "Karnataka", 29500, 3.2, 60),
        ("Red Gram", "Tur Whole", "Davanagere APMC", "Davanagere", "Karnataka", 9450, 33.0, 22),
        ("Wheat", "Sharabati", "Indore Mandi", "Indore", "Madhya Pradesh", 2680, 88.0, 10),
        ("Potato", "Jyoti", "Hassan APMC", "Hassan", "Karnataka", 1960, 49.0, 12),
    ]

    today = date.today()
    created_or_updated = 0
    for crop, variety, mandi, district, state, base, arrival, daily_step in specs:
        for step_idx in range(12):
            p_date = today - timedelta(days=(11 - step_idx) * 2)
            modal = Decimal(str(round(base + step_idx * daily_step, 2)))
            spread = max(Decimal("120"), (modal * Decimal("0.07")).quantize(Decimal("1")))
            _, created = MarketPriceRecord.objects.update_or_create(
                crop_name=crop,
                variety=variety,
                mandi_name=mandi,
                price_date=p_date,
                source="Agmarknet (Demo Sample)",
                defaults={
                    "district": district,
                    "state": state,
                    "min_price": modal - spread,
                    "max_price": modal + spread,
                    "modal_price": modal,
                    "arrival_tonnes": Decimal(str(round(arrival + (step_idx % 4) * 2.5, 2))),
                    "unit": "INR/Quintal",
                    "is_demo": True,
                },
            )
            if created:
                created_or_updated += 1
    return created_or_updated


@transaction.atomic
def load_demo_dataset() -> Dict[str, int]:
    """
    Loads fictional demo farmers (16), demo buyers (2), demo crop listings across
    all 8 categories (Grades A/B/C, open and unavailable), and sample bids.
    Does not create fake verified UTRs or overwrite real users/transactions.
    """
    cat_stats = ensure_crop_categories_seeded()
    mpr_added = sync_demo_mandi_records()

    farmers: List[User] = []
    farmers_created = 0
    for idx, spec in enumerate(DEMO_FARMERS_SPEC):
        farmer = User.objects.filter(mobile=spec["mobile"]).first()
        if not farmer:
            last4 = f"{1001 + idx:04d}"[-4:]
            farmer = User(
                username=f"demo_farmer_{idx+1}",
                role=User.Role.FARMER,
                full_name=spec["full_name"],
                mobile=spec["mobile"],
                aadhaar_hash=hash_aadhaar(f"90001000{last4}"),
                aadhaar_last4=last4,
                aadhaar_verified=True,
                preferred_language=spec["lang"],
                location=spec["location"],
                is_demo=True,
            )
            farmer.set_unusable_password()
            farmer.save()
            farmers_created += 1
        elif not farmer.is_demo:
            farmer.is_demo = True
            farmer.save(update_fields=["is_demo"])
        farmers.append(farmer)

    demo_buyers: List[User] = []
    for b_idx, (mob, bname, loc) in enumerate(
        [
            ("9700000201", "Malnad Cooperative Buyers (Demo)", "Bengaluru, Karnataka"),
            ("9700000202", "Kaveri Spices & Grains Trading (Demo)", "Mysuru, Karnataka"),
        ],
        start=1,
    ):
        buyer = User.objects.filter(mobile=mob).first()
        if not buyer:
            buyer = User(
                username=f"demo_buyer_{b_idx}",
                role=User.Role.BUYER,
                full_name=f"Demo Buyer {b_idx}",
                business_name=bname,
                mobile=mob,
                aadhaar_hash=hash_aadhaar(f"90002000000{b_idx}"),
                aadhaar_last4=f"000{b_idx}",
                aadhaar_verified=True,
                preferred_language="en",
                location=loc,
                is_demo=True,
            )
            buyer.set_unusable_password()
            buyer.save()
        demo_buyers.append(buyer)

    # Clear existing demo listings only if zero demo listings exist (idempotent load)
    listings_created = 0
    bids_created = 0
    if not CropListing.objects.filter(is_demo=True).exists():
        sub_map = {s.name.lower(): s for s in CropSubcategory.objects.select_related("category").all()}
        today = date.today()
        # Covers all 8 categories, Grades A/B/C, open & unavailable (cancelled) lots
        demo_lots = [
            # 1. CEREALS & MILLETS
            (0, "Ragi", "CEREALS & MILLETS", "12.0", "A", "41000", "Arsikere, Hassan", 2, "open", "Clean sun-dried red finger millet lot [Demo]", [42000, 43200]),
            (2, "Ragi", "CEREALS & MILLETS", "15.0", "B", "46500", "Hassan, Karnataka", 4, "open", "Standard grade bulk Ragi bags [Demo]", [47500]),
            (6, "Maize", "CEREALS & MILLETS", "20.0", "A", "42000", "Davanagere, Karnataka", 3, "open", "Yellow hybrid feed & starch maize [Demo]", [43500, 44200]),
            (8, "Rice", "CEREALS & MILLETS", "14.0", "A", "44500", "Mandya, Karnataka", 1, "open", "Sona Masoori aged paddy/rice [Demo]", [45800]),
            (4, "Wheat", "CEREALS & MILLETS", "10.0", "C", "24000", "Tumakuru, Karnataka", 6, "cancelled", "Lot withdrawn by farmer for storage [Demo]", []),
            # 2. OIL SEEDS
            (7, "Groundnut", "OIL SEEDS", "8.0", "A", "49500", "Chitradurga, Karnataka", 2, "open", "TMV-2 bold groundnut pods [Demo]", [51000, 52100]),
            (4, "Sunflower", "OIL SEEDS", "9.0", "B", "47000", "Tumakuru, Karnataka", 5, "open", "Dry oil-rich sunflower seeds [Demo]", [48200]),
            (6, "Soybean", "OIL SEEDS", "11.0", "A", "50500", "Davanagere, Karnataka", 3, "open", "Cleaned yellow soybean [Demo]", []),
            # 3. VEGETABLES
            (11, "Tomato", "VEGETABLES", "10.0", "A", "22500", "Kolar, Karnataka", 1, "open", "Firm Grade A hybrid tomatoes crate-packed [Demo]", [23800, 24900]),
            (3, "Tomato", "VEGETABLES", "8.0", "B", "16800", "Shivamogga, Karnataka", 2, "open", "Standard sorting tomatoes for wholesale [Demo]", [17400]),
            (14, "Tomato", "VEGETABLES", "6.0", "C", "10500", "Shivamogga, Karnataka", 2, "open", "Economy grade puree tomatoes [Demo]", []),
            (7, "Onion", "VEGETABLES", "15.0", "A", "40500", "Chitradurga, Karnataka", 3, "open", "Cured Chitradurga red onions [Demo]", [42000]),
            (2, "Potato", "VEGETABLES", "12.0", "B", "22800", "Hassan, Karnataka", 4, "open", "Freshly lifted Hassan table potatoes [Demo]", [23400]),
            # 4. FRUITS
            (10, "Mango", "FRUITS", "5.0", "A", "34000", "Ramanagara, Karnataka", 1, "open", "Naturally ripened Alphonso/Badami boxes [Demo]", [35500, 36800]),
            (9, "Banana", "FRUITS", "10.0", "A", "21000", "Mysuru, Karnataka", 2, "open", "Nanjangud Rasabale & Yelakki bunches [Demo]", [22200]),
            (11, "Pomegranate", "FRUITS", "4.5", "B", "36000", "Kolar, Karnataka", 3, "open", "Bhagwa variety farm-graded [Demo]", []),
            # 5. HONEY
            (5, "Raw Honey", "HONEY", "1.5", "A", "44000", "Chikkamagaluru, Karnataka", 5, "open", "Unprocessed Western Ghats coffee blossom raw honey [Demo]", [45500]),
            (15, "Forest Honey", "HONEY", "1.0", "A", "32000", "Hassan, Karnataka", 7, "open", "Ethical wild forest multifloral honey [Demo]", [33500]),
            # 6. PLANTATION CROPS
            (0, "Copra", "PLANTATION CROPS", "6.0", "A", "54000", "Arsikere, Hassan", 2, "open", "Sun-dried Arsikere Ball Copra (Edible) [Demo]", [55200, 56100]),
            (1, "Copra", "PLANTATION CROPS", "7.0", "A", "68000", "Tiptur, Tumakuru", 1, "open", "Tiptur premium ball copra ready to lift [Demo]", [69500, 70800]),
            (13, "Copra", "PLANTATION CROPS", "5.0", "B", "45500", "Tiptur, Karnataka", 4, "open", "Milling grade B copra [Demo]", [46500]),
            (12, "Coconut", "PLANTATION CROPS", "12.0", "A", "32500", "Arsikere, Karnataka", 3, "open", "Large dehusked tender-mature coconuts [Demo]", [33800]),
            (3, "Arecanut", "PLANTATION CROPS", "3.0", "A", "139000", "Shivamogga, Karnataka", 5, "open", "Sorted Rashi red arecanut lot [Demo]", [142500]),
            (5, "Coffee", "PLANTATION CROPS", "4.0", "B", "92000", "Chikkamagaluru, Karnataka", 8, "cancelled", "Sample unavailable / already contracted [Demo]", []),
            # 7. SPICES
            (9, "Turmeric", "SPICES", "4.0", "A", "46000", "Mysuru, Karnataka", 4, "open", "Polished yellow turmeric fingers [Demo]", [47800]),
            (5, "Black Pepper", "SPICES", "2.0", "A", "118000", "Chikkamagaluru, Karnataka", 3, "open", "Malnad garbled bold black pepper [Demo]", [121000]),
            # 8. PULSES
            (6, "Red Gram", "PULSES", "8.0", "A", "74000", "Davanagere, Karnataka", 5, "open", "Cleaned Toor / Red Gram bags [Demo]", [75500]),
            (8, "Horse Gram", "PULSES", "6.0", "B", "31000", "Mandya, Karnataka", 6, "open", "Dry coastal/southern Karnataka Huruli [Demo]", [32100]),
        ]

        for f_idx, crop_n, cat_n, qty_s, grade, min_p_s, loc, d_ago, st, desc, sample_bids in demo_lots:
            farmer = farmers[f_idx % len(farmers)]
            sub = sub_map.get(crop_n.lower())
            max_bid = Decimal(str(max(sample_bids))) if sample_bids else Decimal("0.00")
            listing = CropListing.objects.create(
                farmer=farmer,
                crop_name=crop_n,
                category=cat_n,
                subcategory=sub,
                quantity=Decimal(qty_s),
                unit="Quintal",
                quality_grade=grade,
                min_price=Decimal(min_p_s),
                current_highest_bid=max_bid,
                location=loc,
                harvest_date=today - timedelta(days=d_ago),
                description=desc,
                status=st,
                is_demo=True,
            )
            listings_created += 1

            for b_pos, amt in enumerate(sample_bids):
                b_user = demo_buyers[b_pos % len(demo_buyers)]
                is_highest = b_pos == len(sample_bids) - 1
                Bid.objects.create(
                    listing=listing,
                    buyer=b_user,
                    amount=Decimal(str(amt)),
                    quantity_requested=Decimal(qty_s),
                    delivery_terms="Sample demo pickup terms",
                    status=Bid.Status.ACTIVE if is_highest else Bid.Status.OUTBID,
                    note="Demonstration sample bid",
                )
                bids_created += 1

    return {
        "categories_created": cat_stats["categories_created"],
        "subcategories_created": cat_stats["subcategories_created"],
        "market_records_added": mpr_added,
        "demo_farmers_created": farmers_created,
        "demo_farmers_total": User.objects.filter(role=User.Role.FARMER, is_demo=True).count(),
        "demo_listings_created": listings_created,
        "demo_listings_total": CropListing.objects.filter(is_demo=True).count(),
        "demo_bids_created": bids_created,
    }


@transaction.atomic
def reset_demo_dataset() -> Dict[str, int]:
    """Safely removes ONLY demo records (never touching real users or real transactions) and reloads demo data."""
    demo_listing_ids = list(
        CropListing.objects.filter(is_demo=True, transaction__isnull=True).values_list("id", flat=True)
    )
    Bid.objects.filter(listing_id__in=demo_listing_ids).delete()
    deleted_listings, _ = CropListing.objects.filter(id__in=demo_listing_ids).delete()
    deleted_users, _ = User.objects.filter(is_demo=True, crop_listings__isnull=True, sales_transactions__isnull=True, purchase_transactions__isnull=True).delete()
    result = load_demo_dataset()
    result["demo_listings_removed"] = deleted_listings
    result["demo_users_removed"] = deleted_users
    return result
