"""
Idempotent database seeding command for AgriConnect AI hackathon demo.
Usage: python manage.py seed_data
"""

from datetime import date, timedelta
from decimal import Decimal
from io import BytesIO

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.utils import timezone
from PIL import Image, ImageDraw

from core.demo_data import ensure_crop_categories_seeded, load_demo_dataset
from core.models import (
    Bid,
    CropListing,
    EquipmentItem,
    MarketPriceRecord,
    Transaction,
    User,
    WalletTransaction,
)
from core.security import hash_aadhaar
from core.services import award_points, get_or_create_wallet


def _make_sample_png(title: str, subtitle: str, bg=(236, 253, 245)) -> ContentFile:
    img = Image.new("RGB", (520, 320), color=bg)
    draw = ImageDraw.Draw(img)
    draw.rectangle([12, 12, 508, 308], outline=(21, 128, 61), width=4)
    draw.text((32, 48), title, fill=(20, 83, 45))
    draw.text((32, 100), subtitle, fill=(21, 34, 24))
    buf = BytesIO()
    img.save(buf, format="PNG")
    return ContentFile(buf.getvalue(), name="sample.png")


class Command(BaseCommand):
    help = "Seeds AgriConnect AI with demo users (masked Aadhaar), crops, bids, UTR proof sample, wallet, equipment, and Agmarknet prices."

    def handle(self, *args, **options):
        # 1. Admin Account
        admin_user, created = User.objects.get_or_create(
            username="admin",
            defaults={
                "role": User.Role.ADMIN,
                "full_name": "Platform Admin",
                "email": "admin@agriconnect.local",
                "is_staff": True,
                "is_superuser": True,
                "aadhaar_verified": True,
            },
        )
        if created:
            admin_user.set_password("Admin@1234")
            admin_user.save()

        # 2. Demo Farmers (Free registration, masked Aadhaar)
        farmer1, f1_new = User.objects.get_or_create(
            mobile="9876543210",
            defaults={
                "username": "farmer_9876543210",
                "role": User.Role.FARMER,
                "full_name": "Ramesh Gowda",
                "aadhaar_hash": hash_aadhaar("234567890123"),
                "aadhaar_last4": "0123",
                "aadhaar_verified": True,
                "preferred_language": "kn",
                "location": "Shivamogga, Karnataka",
            },
        )
        if f1_new:
            farmer1.set_unusable_password()
            farmer1.save()
            award_points(farmer1, 100, "Free Farmer Registration Welcome Bonus", "SEED-F1")

        farmer2, f2_new = User.objects.get_or_create(
            mobile="9876500001",
            defaults={
                "username": "farmer_9876500001",
                "role": User.Role.FARMER,
                "full_name": "Sita Devi",
                "aadhaar_hash": hash_aadhaar("298765432109"),
                "aadhaar_last4": "2109",
                "aadhaar_verified": True,
                "preferred_language": "hi",
                "location": "Nashik, Maharashtra",
            },
        )
        if f2_new:
            farmer2.set_unusable_password()
            farmer2.save()
            award_points(farmer2, 100, "Free Farmer Registration Welcome Bonus", "SEED-F2")

        # 3. Demo Buyers (Aadhaar verified + optional Prepaid Wallet)
        buyer1, b1_new = User.objects.get_or_create(
            mobile="9845011223",
            defaults={
                "username": "buyer_9845011223",
                "role": User.Role.BUYER,
                "full_name": "Arjun Shetty",
                "business_name": "Kaveri Agro Traders",
                "aadhaar_hash": hash_aadhaar("345678901234"),
                "aadhaar_last4": "1234",
                "aadhaar_verified": True,
                "preferred_language": "en",
                "location": "Bengaluru, Karnataka",
            },
        )
        if b1_new:
            buyer1.set_unusable_password()
            buyer1.save()
            w1 = get_or_create_wallet(buyer1)
            w1.balance = Decimal("35000.00")
            w1.save()
            WalletTransaction.objects.create(
                wallet=w1,
                tx_type=WalletTransaction.TxType.TOPUP,
                amount=Decimal("35000.00"),
                reference_code="SBX-SEED-001",
                description="Initial Sandbox Wallet Top-Up",
            )

        buyer2, b2_new = User.objects.get_or_create(
            mobile="9900112233",
            defaults={
                "username": "buyer_9900112233",
                "role": User.Role.BUYER,
                "full_name": "Priya Nair",
                "business_name": "Deccan Fresh Exports",
                "aadhaar_hash": hash_aadhaar("456789012345"),
                "aadhaar_last4": "2345",
                "aadhaar_verified": True,
                "preferred_language": "en",
                "location": "Mysuru, Karnataka",
            },
        )
        if b2_new:
            buyer2.set_unusable_password()
            buyer2.save()
            w2 = get_or_create_wallet(buyer2)
            w2.balance = Decimal("20000.00")
            w2.save()
            WalletTransaction.objects.create(
                wallet=w2,
                tx_type=WalletTransaction.TxType.TOPUP,
                amount=Decimal("20000.00"),
                reference_code="SBX-SEED-002",
                description="Initial Sandbox Wallet Top-Up",
            )

        # 4. Crop Listings & Sample Live Bids
        if CropListing.objects.count() == 0:
            l1 = CropListing.objects.create(
                farmer=farmer1,
                crop_name="Tomato",
                category="Vegetables",
                quantity=Decimal("10.00"),
                unit="Quintal",
                quality_grade=CropListing.Grade.A,
                min_price=Decimal("22000.00"),
                current_highest_bid=Decimal("24500.00"),
                location="Shivamogga, Karnataka",
                harvest_date=date.today() - timedelta(days=1),
                description="Freshly harvested Grade A hybrid tomatoes, crate packed.",
                status=CropListing.Status.OPEN,
            )
            award_points(farmer1, 25, "Listed Tomato (10 Quintal)", f"LST-{l1.id}")

            Bid.objects.create(listing=l1, buyer=buyer2, amount=Decimal("23200.00"), status=Bid.Status.OUTBID, note="Pickup tomorrow morning")
            Bid.objects.create(listing=l1, buyer=buyer1, amount=Decimal("24500.00"), status=Bid.Status.ACTIVE, note="Immediate UPI payment")

            l2 = CropListing.objects.create(
                farmer=farmer1,
                crop_name="Turmeric",
                category="Spices",
                quantity=Decimal("5.00"),
                unit="Quintal",
                quality_grade=CropListing.Grade.A,
                min_price=Decimal("56000.00"),
                current_highest_bid=Decimal("58500.00"),
                location="Shivamogga, Karnataka",
                harvest_date=date.today() - timedelta(days=3),
                description="Sun-dried high-curcumin Salem turmeric fingers.",
                status=CropListing.Status.OPEN,
            )
            award_points(farmer1, 25, "Listed Turmeric (5 Quintal)", f"LST-{l2.id}")
            Bid.objects.create(listing=l2, buyer=buyer2, amount=Decimal("58500.00"), status=Bid.Status.ACTIVE)

            l3 = CropListing.objects.create(
                farmer=farmer2,
                crop_name="Onion",
                category="Vegetables",
                quantity=Decimal("12.00"),
                unit="Quintal",
                quality_grade=CropListing.Grade.A,
                min_price=Decimal("31000.00"),
                current_highest_bid=Decimal("0.00"),
                location="Nashik, Maharashtra",
                harvest_date=date.today() - timedelta(days=2),
                description="Cured Nashik Red onions ready for dispatch.",
                status=CropListing.Status.OPEN,
            )
            award_points(farmer2, 25, "Listed Onion (12 Quintal)", f"LST-{l3.id}")

            # Accepted deal with Buyer Payment Screenshot + UTR ready for Admin Audit demo
            l4 = CropListing.objects.create(
                farmer=farmer1,
                crop_name="Paddy (Rice)",
                category="Grains",
                quantity=Decimal("8.00"),
                unit="Quintal",
                quality_grade=CropListing.Grade.A,
                min_price=Decimal("22000.00"),
                current_highest_bid=Decimal("24000.00"),
                location="Shivamogga, Karnataka",
                harvest_date=date.today() - timedelta(days=4),
                description="Sona Masoori paddy lot.",
                status=CropListing.Status.ACCEPTED,
            )
            accepted_bid = Bid.objects.create(
                listing=l4, buyer=buyer1, amount=Decimal("24000.00"), status=Bid.Status.ACCEPTED
            )
            tx = Transaction(
                listing=l4,
                bid=accepted_bid,
                farmer=farmer1,
                buyer=buyer1,
                amount=Decimal("24000.00"),
                payment_method=Transaction.PaymentMethod.UPI,
                utr_number="433412987654",
                verification_status=Transaction.VerificationStatus.PROOF_SUBMITTED,
                receipt_number="AGRI-20261130-DEMO01",
                proof_submitted_at=timezone.now(),
            )
            tx.payment_screenshot.save(
                "demo_utr_proof.png",
                _make_sample_png("UPI PAYMENT RECEIPT", "UTR: 433412987654 | Amount: INR 24,000"),
                save=False,
            )
            tx.save()

        # Ensure demo farmer has at least 1 verified completed sale for immediate Withdraw Amount demo
        if not Transaction.objects.filter(
            farmer=farmer1, verification_status=Transaction.VerificationStatus.VERIFIED
        ).exists():
            l5 = CropListing.objects.create(
                farmer=farmer1,
                crop_name="Maize",
                category="Grains",
                quantity=Decimal("8.50"),
                unit="Quintal",
                quality_grade=CropListing.Grade.A,
                min_price=Decimal("17000.00"),
                current_highest_bid=Decimal("18500.00"),
                location="Shivamogga, Karnataka",
                harvest_date=date.today() - timedelta(days=7),
                description="Dry yellow hybrid maize, moisture under 12%.",
                status=CropListing.Status.COMPLETED,
            )
            b5 = Bid.objects.create(
                listing=l5, buyer=buyer2, amount=Decimal("18500.00"), status=Bid.Status.ACCEPTED
            )
            tx5 = Transaction(
                listing=l5,
                bid=b5,
                farmer=farmer1,
                buyer=buyer2,
                amount=Decimal("18500.00"),
                payment_method=Transaction.PaymentMethod.UPI,
                utr_number="433100998877",
                verification_status=Transaction.VerificationStatus.VERIFIED,
                admin_notes="Verified seed deal ready for farmer payout withdrawal.",
                verified_by=admin_user,
                receipt_number="AGRI-20261128-VER01",
                proof_submitted_at=timezone.now() - timedelta(days=1),
                verified_at=timezone.now() - timedelta(days=1),
            )
            tx5.payment_screenshot.save(
                "demo_verified_proof.png",
                _make_sample_png("VERIFIED UPI RECEIPT", "UTR: 433100998877 | Amount: INR 18,500"),
                save=False,
            )
            tx5.save()
            award_points(farmer1, 150, "Completed sale of Maize (AGRI-20261128-VER01)", tx5.receipt_number)

        # 5. Sponsored Equipment Marketplace with Exclusive Discounts
        equipment_catalog = [
            {
                "name": "Hybrid Tomato Seed Pack (500g)",
                "category": EquipmentItem.Category.SEEDS,
                "description": "High-yield disease-tolerant hybrid seeds.",
                "price": Decimal("1200.00"),
                "sponsor_name": "Kaveri Seeds Sponsor",
                "sponsor_discount_pct": 15,
                "member_discount_pct": 5,
                "exclusive_tag": "Verified Farmer Exclusive",
                "max_points_redeemable": 120,
                "stock": 60,
            },
            {
                "name": "Organic Bio-NPK Fertilizer (50 kg)",
                "category": EquipmentItem.Category.FERTILIZERS,
                "description": "Enriched organic NPK booster for vegetable & grain crops.",
                "price": Decimal("950.00"),
                "sponsor_name": "IFFCO Green Partner",
                "sponsor_discount_pct": 20,
                "member_discount_pct": 5,
                "exclusive_tag": "Monsoon Harvest Deal",
                "max_points_redeemable": 100,
                "stock": 80,
            },
            {
                "name": "Battery Knapsack Sprayer (16L)",
                "category": EquipmentItem.Category.TOOLS,
                "description": "Rechargeable 12V crop sprayer with dual brass nozzles.",
                "price": Decimal("3200.00"),
                "sponsor_name": "AgriCare Equipment",
                "sponsor_discount_pct": 12,
                "member_discount_pct": 8,
                "exclusive_tag": "20% Combined Exclusive Off",
                "max_points_redeemable": 250,
                "stock": 25,
            },
            {
                "name": "Soil pH & Moisture Digital Tester",
                "category": EquipmentItem.Category.TOOLS,
                "description": "Instant 3-in-1 soil health probe for precision farming.",
                "price": Decimal("850.00"),
                "sponsor_name": "AgriSense CSR",
                "sponsor_discount_pct": 10,
                "member_discount_pct": 10,
                "exclusive_tag": "Smart Farming Exclusive",
                "max_points_redeemable": 100,
                "stock": 40,
            },
            {
                "name": "Solar Insect Light Trap",
                "category": EquipmentItem.Category.TOOLS,
                "description": "Zero-electricity eco pest trap with auto-dusk solar sensor.",
                "price": Decimal("2400.00"),
                "sponsor_name": "GreenShield AgriTech",
                "sponsor_discount_pct": 15,
                "member_discount_pct": 10,
                "exclusive_tag": "Eco Pest Exclusive (25% Off)",
                "max_points_redeemable": 200,
                "stock": 30,
            },
            {
                "name": "Micro-Drip Irrigation Kit (1 Acre)",
                "category": EquipmentItem.Category.TOOLS,
                "description": "Complete inline lateral drip tubing, filter, and emitters for water savings.",
                "price": Decimal("6500.00"),
                "sponsor_name": "Jain Irrigation Partner",
                "sponsor_discount_pct": 18,
                "member_discount_pct": 7,
                "exclusive_tag": "Water Saver Exclusive",
                "max_points_redeemable": 400,
                "stock": 18,
            },
        ]
        for item_data in equipment_catalog:
            obj, created_eq = EquipmentItem.objects.get_or_create(
                name=item_data["name"], defaults=item_data
            )
            if not created_eq and obj.member_discount_pct == 0:
                obj.member_discount_pct = item_data["member_discount_pct"]
                obj.exclusive_tag = item_data["exclusive_tag"]
                obj.save(update_fields=["member_discount_pct", "exclusive_tag"])

        # 6. Historical Mandi Prices (Agmarknet / data.gov.in / eNAM sample data)
        if MarketPriceRecord.objects.count() == 0:
            base_crops = [
                ("Tomato", "Shivamogga APMC", "Karnataka", 2350),
                ("Tomato", "Bengaluru KR Market", "Karnataka", 2620),
                ("Tomato", "Kolar APMC", "Karnataka", 2480),
                ("Onion", "Nashik Lasalgaon", "Maharashtra", 2950),
                ("Onion", "Hubballi APMC", "Karnataka", 2790),
                ("Onion", "Bengaluru Yeshwanthpur", "Karnataka", 3080),
                ("Paddy (Rice)", "Shivamogga APMC", "Karnataka", 2920),
                ("Paddy (Rice)", "Davangere APMC", "Karnataka", 3010),
                ("Turmeric", "Erode APMC", "Tamil Nadu", 12100),
                ("Turmeric", "Sangli APMC", "Maharashtra", 11750),
                ("Wheat", "Indore Mandi", "Madhya Pradesh", 2680),
                ("Potato", "Agra Mandi", "Uttar Pradesh", 1920),
            ]
            records = []
            today = date.today()
            for crop, mandi, state, base in base_crops:
                for day_offset in range(7):
                    d = today - timedelta(days=(6 - day_offset) * 3)
                    modal = Decimal(str(base + day_offset * 35))
                    records.append(
                        MarketPriceRecord(
                            crop_name=crop,
                            mandi_name=mandi,
                            state=state,
                            min_price=modal - Decimal("180"),
                            max_price=modal + Decimal("210"),
                            modal_price=modal,
                            arrival_tonnes=Decimal("32.50"),
                            price_date=d,
                            source="Agmarknet (Demo Sample)",
                            is_demo=True,
                        )
                    )
            MarketPriceRecord.objects.bulk_create(records)

        ensure_crop_categories_seeded()
        load_demo_dataset()

        self.stdout.write(self.style.SUCCESS("AgriConnect AI seed data loaded successfully!"))
