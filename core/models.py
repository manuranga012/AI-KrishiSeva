"""
Database models for AgriConnect AI.
Covers Farmer/Buyer/Admin auth with masked Aadhaar KYC, Crop Marketplace,
Live Bidding, Post-Bid Payment Proof (Screenshot + UTR), Prepaid Wallet,
Loyalty Rewards, Equipment Marketplace, and Market Intelligence.
"""

from decimal import Decimal
from django.contrib.auth.models import AbstractUser
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q, Sum


class User(AbstractUser):
    """Custom user supporting role-separated Farmer, Buyer, and Admin accounts."""

    class Role(models.TextChoices):
        FARMER = "farmer", "Farmer"
        BUYER = "buyer", "Buyer"
        ADMIN = "admin", "Admin"

    role = models.CharField(max_length=16, choices=Role.choices, default=Role.FARMER, db_index=True)
    full_name = models.CharField(max_length=120, blank=True)
    mobile = models.CharField(max_length=15, unique=True, null=True, blank=True, db_index=True)
    aadhaar_hash = models.CharField(max_length=64, blank=True, db_index=True)
    aadhaar_last4 = models.CharField(max_length=4, blank=True)
    aadhaar_verified = models.BooleanField(default=False)
    preferred_language = models.CharField(max_length=10, default="en")
    location = models.CharField(max_length=120, blank=True)
    business_name = models.CharField(max_length=150, blank=True)
    is_suspended = models.BooleanField(default=False)
    is_demo = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def masked_aadhaar(self) -> str:
        if self.aadhaar_last4:
            return f"XXXX-XXXX-{self.aadhaar_last4}"
        return "Not Provided"

    @property
    def reward_points_balance(self) -> int:
        total = self.reward_entries.aggregate(total=Sum("points_delta"))["total"]
        return int(total or 0)

    def __str__(self) -> str:
        label = self.full_name or self.username
        return f"{label} ({self.role})"


class OTPChallenge(models.Model):
    """Stores short-lived hashed OTP challenges tied to mobile + Aadhaar + role."""

    mobile = models.CharField(max_length=15, db_index=True)
    aadhaar_hash = models.CharField(max_length=64, db_index=True)
    role = models.CharField(max_length=16, choices=User.Role.choices)
    otp_hash = models.CharField(max_length=64)
    sandbox_otp_preview = models.CharField(max_length=10, blank=True)
    expires_at = models.DateTimeField()
    is_used = models.BooleanField(default=False)
    attempts = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class CropCategory(models.Model):
    """Dynamic top-level agricultural crop categories managed by Admin."""

    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=90, unique=True)
    display_order = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["display_order", "name"]

    def __str__(self) -> str:
        return self.name


class CropSubcategory(models.Model):
    """Individual crop / commodity under a CropCategory."""

    category = models.ForeignKey(CropCategory, on_delete=models.CASCADE, related_name="subcategories")
    name = models.CharField(max_length=100, unique=True)
    kannada_name = models.CharField(max_length=100, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.name} ({self.category.name})"


class CropListing(models.Model):
    """Produce listed by a farmer for real-time buyer bidding."""

    class Status(models.TextChoices):
        OPEN = "open", "Open for Bidding"
        ACCEPTED = "accepted", "Bid Accepted (Awaiting Payment)"
        COMPLETED = "completed", "Sold & Verified"
        CANCELLED = "cancelled", "Cancelled"

    class Grade(models.TextChoices):
        A = "A", "Grade A – Premium Quality"
        B = "B", "Grade B – Standard Quality"
        C = "C", "Grade C – Economy Quality"

    farmer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="crop_listings")
    crop_name = models.CharField(max_length=100, db_index=True)
    category = models.CharField(max_length=60, default="VEGETABLES", db_index=True)
    subcategory = models.ForeignKey(
        CropSubcategory, on_delete=models.SET_NULL, null=True, blank=True, related_name="listings"
    )
    quantity = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.1"))])
    unit = models.CharField(max_length=20, default="Quintal")
    quality_grade = models.CharField(max_length=2, choices=Grade.choices, default=Grade.A)
    min_price = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal("1.00"))],
        help_text="Minimum total or lot reserve price in INR",
    )
    current_highest_bid = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    location = models.CharField(max_length=120, db_index=True)
    harvest_date = models.DateField(null=True, blank=True)
    description = models.TextField(blank=True)
    photo = models.ImageField(upload_to="crops/", null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN, db_index=True)
    is_demo = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "category", "quality_grade"]),
        ]

    def __str__(self) -> str:
        return f"{self.crop_name} ({self.quantity} {self.unit}) - {self.status}"


class Bid(models.Model):
    """Individual bid placed by a buyer on an open crop listing."""

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        OUTBID = "outbid", "Outbid"
        ACCEPTED = "accepted", "Accepted"
        REJECTED = "rejected", "Rejected"

    listing = models.ForeignKey(CropListing, on_delete=models.CASCADE, related_name="bids")
    buyer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="bids_placed")
    amount = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal("1.00"))])
    quantity_requested = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    delivery_terms = models.CharField(max_length=160, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE, db_index=True)
    note = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-amount", "-updated_at", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["listing", "buyer"],
                condition=Q(status__in=["active", "outbid"]),
                name="unique_open_bid_per_buyer_listing",
            ),
        ]

    def __str__(self) -> str:
        return f"Bid INR {self.amount} on {self.listing_id} by {self.buyer_id}"


class Transaction(models.Model):
    """
    Deal settlement record created when a farmer accepts a bid.
    Buyer must upload a payment screenshot and UTR number for verification.
    """

    class PaymentMethod(models.TextChoices):
        UPI = "upi", "UPI / QR Transfer"
        BANK_TRANSFER = "bank_transfer", "NEFT / IMPS / RTGS"
        WALLET = "wallet", "Buyer Prepaid Wallet"

    class VerificationStatus(models.TextChoices):
        AWAITING_PROOF = "awaiting_proof", "Awaiting Payment Screenshot & UTR"
        PROOF_SUBMITTED = "proof_submitted", "Proof Submitted (Pending Admin Audit)"
        VERIFIED = "verified", "Verified & Completed"
        REJECTED = "rejected", "Proof Rejected (Resubmit Required)"

    listing = models.OneToOneField(CropListing, on_delete=models.CASCADE, related_name="transaction")
    bid = models.OneToOneField(Bid, on_delete=models.CASCADE, related_name="transaction")
    farmer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="sales_transactions")
    buyer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="purchase_transactions")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    payment_method = models.CharField(max_length=20, choices=PaymentMethod.choices, default=PaymentMethod.UPI)
    utr_number = models.CharField(max_length=32, unique=True, null=True, blank=True, db_index=True)
    payment_screenshot = models.ImageField(upload_to="payment_proofs/", null=True, blank=True)
    verification_status = models.CharField(
        max_length=24, choices=VerificationStatus.choices, default=VerificationStatus.AWAITING_PROOF, db_index=True
    )
    admin_notes = models.TextField(blank=True)
    verified_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="verified_transactions"
    )
    receipt_number = models.CharField(max_length=40, unique=True, blank=True)
    proof_submitted_at = models.DateTimeField(null=True, blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["verification_status", "-created_at"]),
        ]

    def __str__(self) -> str:
        return f"TX #{self.id} ({self.receipt_number}) - {self.verification_status}"


class Wallet(models.Model):
    """Buyer prepaid wallet; funding is optional until a purchase/payment happens."""

    buyer = models.OneToOneField(User, on_delete=models.CASCADE, related_name="wallet")
    balance = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"Wallet({self.buyer_id}): INR {self.balance}"


class WalletTransaction(models.Model):
    """Ledger entries for buyer prepaid wallet top-ups, debits, and refunds."""

    class TxType(models.TextChoices):
        TOPUP = "topup", "Sandbox Top-Up"
        DEBIT = "debit", "Crop Payment Debit"
        REFUND = "refund", "Refund Credited"

    wallet = models.ForeignKey(Wallet, on_delete=models.CASCADE, related_name="entries")
    tx_type = models.CharField(max_length=16, choices=TxType.choices, db_index=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    reference_code = models.CharField(max_length=48, unique=True)
    description = models.CharField(max_length=255)
    status = models.CharField(max_length=20, default="completed")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class RewardPointLedger(models.Model):
    """
    Loyalty points ledger for farmers (and buyers).
    Strictly non-cash, non-loan reward points redeemable only for equipment discounts.
    """

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reward_entries")
    points_delta = models.IntegerField()
    reason = models.CharField(max_length=160)
    reference_code = models.CharField(max_length=64, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class EquipmentItem(models.Model):
    """Agricultural supplies with company-sponsored discounts and loyalty point redemption."""

    class Category(models.TextChoices):
        SEEDS = "seeds", "Seeds"
        FERTILIZERS = "fertilizers", "Fertilizers"
        TOOLS = "tools", "Farm Tools & Machinery"

    name = models.CharField(max_length=120)
    category = models.CharField(max_length=24, choices=Category.choices, default=Category.SEEDS)
    description = models.TextField(blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    sponsor_name = models.CharField(max_length=100, default="AgriCare Sponsor")
    sponsor_discount_pct = models.PositiveSmallIntegerField(default=10)
    member_discount_pct = models.PositiveSmallIntegerField(default=0)
    exclusive_tag = models.CharField(max_length=60, default="Verified Farmer Exclusive")
    max_points_redeemable = models.PositiveIntegerField(default=100)
    stock = models.PositiveIntegerField(default=50)
    image = models.ImageField(upload_to="equipment/", null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["category", "name"]


class EquipmentOrder(models.Model):
    """Tracks farmer equipment orders using sponsor + exclusive member discounts + loyalty points."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="equipment_orders")
    item = models.ForeignKey(EquipmentItem, on_delete=models.PROTECT, related_name="orders")
    quantity = models.PositiveIntegerField(default=1)
    original_total = models.DecimalField(max_digits=10, decimal_places=2)
    sponsor_discount_amount = models.DecimalField(max_digits=10, decimal_places=2)
    member_discount_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    points_redeemed = models.PositiveIntegerField(default=0)
    points_discount_amount = models.DecimalField(max_digits=10, decimal_places=2)
    final_payable = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=24, default="confirmed")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class MarketPriceRecord(models.Model):
    """Historical mandi price dataset (AGMARKNET / data.gov.in live feed or flagged demo sample)."""

    crop_name = models.CharField(max_length=80, db_index=True)
    variety = models.CharField(max_length=80, blank=True, default="FAQ")
    grade = models.CharField(max_length=40, blank=True, default="FAQ")
    mandi_name = models.CharField(max_length=100, db_index=True)
    district = models.CharField(max_length=80, blank=True, default="")
    state = models.CharField(max_length=60, default="Karnataka")
    min_price = models.DecimalField(max_digits=10, decimal_places=2)
    max_price = models.DecimalField(max_digits=10, decimal_places=2)
    modal_price = models.DecimalField(max_digits=10, decimal_places=2)
    arrival_tonnes = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, default=None)
    raw_arrival_unit = models.CharField(max_length=24, blank=True, default="Tonnes")
    unit = models.CharField(max_length=24, default="INR/Quintal")
    price_date = models.DateField(db_index=True)
    source = models.CharField(max_length=80, default="Agmarknet (Demo Sample)")
    is_demo = models.BooleanField(default=True, db_index=True)
    fetched_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-price_date", "crop_name"]
        indexes = [
            models.Index(fields=["crop_name", "mandi_name", "-price_date"]),
            models.Index(fields=["is_demo", "crop_name", "-price_date"]),
            models.Index(fields=["is_demo", "state", "district", "mandi_name"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["crop_name", "variety", "grade", "mandi_name", "price_date", "source"],
                name="unique_daily_mandi_price_record",
            )
        ]


class FarmerWithdrawal(models.Model):
    """Tracks farmer crop-sale earnings withdrawals to UPI or Bank Account."""

    class PayoutMethod(models.TextChoices):
        UPI = "upi", "UPI Instant Transfer"
        BANK_TRANSFER = "bank_transfer", "Bank Account (IMPS/NEFT)"

    class Status(models.TextChoices):
        COMPLETED = "completed", "Completed"
        PROCESSING = "processing", "Processing"
        REJECTED = "rejected", "Rejected"

    farmer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="withdrawals")
    amount = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal("1.00"))])
    payout_method = models.CharField(max_length=20, choices=PayoutMethod.choices, default=PayoutMethod.UPI)
    destination_label = models.CharField(max_length=120)
    ifsc_code = models.CharField(max_length=16, blank=True)
    account_holder = models.CharField(max_length=120, blank=True)
    reference_code = models.CharField(max_length=48, unique=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.COMPLETED)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Payout {self.reference_code} - INR {self.amount} ({self.status})"


class Notification(models.Model):
    """Database-backed notification feed scoped strictly to individual users."""

    class Category(models.TextChoices):
        BID = "bid", "Bidding"
        PAYMENT = "payment", "Payment & UTR"
        REWARD = "reward", "Loyalty Rewards"
        WALLET = "wallet", "Wallet & Refund"
        ADMIN = "admin", "Platform Alert"

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="notifications")
    title = models.CharField(max_length=120)
    message = models.CharField(max_length=320)
    category = models.CharField(max_length=16, choices=Category.choices, default=Category.BID)
    link_tab = models.CharField(max_length=40, blank=True)
    is_read = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Notif({self.user_id}): {self.title}"


class AdminAuditLog(models.Model):
    """Immutable audit log of sensitive administrative actions."""

    admin_user = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, related_name="admin_audit_logs"
    )
    action = models.CharField(max_length=48, db_index=True)
    target_type = models.CharField(max_length=40)
    target_id = models.PositiveIntegerField(null=True, blank=True)
    summary = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.action} ({self.target_type}#{self.target_id})"


class SearchQueryStat(models.Model):
    """Aggregated privacy-safe buyer crop search signals for demand forecasting."""

    keyword = models.CharField(max_length=80, unique=True)
    matched_crop = models.CharField(max_length=100, blank=True, db_index=True)
    search_count = models.PositiveIntegerField(default=1)
    last_searched_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-search_count", "-last_searched_at"]

    def __str__(self) -> str:
        return f"{self.keyword} ({self.search_count})"


class MarketSyncLog(models.Model):
    """Audit and freshness log for scheduled or manual AGMARKNET / data.gov.in sync runs."""

    class Status(models.TextChoices):
        OK = "ok", "Success"
        NOT_CONFIGURED = "not_configured", "API Key Not Configured"
        RATE_LIMITED = "rate_limited", "Rate Limited (HTTP 429)"
        ERROR = "error", "API / Network Error"

    source_name = models.CharField(max_length=80, default="data.gov.in / AGMARKNET Live")
    resource_id = models.CharField(max_length=64, blank=True, default="35985678-0d79-46b4-9ed6-6f13308a1d24")
    state_filter = models.CharField(max_length=60, blank=True, default="")
    commodity_filter = models.CharField(max_length=80, blank=True, default="")
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.NOT_CONFIGURED)
    records_fetched = models.PositiveIntegerField(default=0)
    records_inserted = models.PositiveIntegerField(default=0)
    records_updated = models.PositiveIntegerField(default=0)
    records_skipped = models.PositiveIntegerField(default=0)
    message = models.TextField(blank=True)
    started_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-started_at"]

    def __str__(self) -> str:
        return f"{self.source_name} [{self.status}] +{self.records_inserted}/~{self.records_updated}"
