from django.contrib import admin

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
    RewardPointLedger,
    SearchQueryStat,
    Transaction,
    User,
    Wallet,
    WalletTransaction,
)

admin.site.register(AdminAuditLog)
admin.site.register(CropCategory)
admin.site.register(CropSubcategory)
admin.site.register(SearchQueryStat)
admin.site.register(User)
admin.site.register(CropListing)
admin.site.register(Bid)
admin.site.register(Transaction)
admin.site.register(FarmerWithdrawal)
admin.site.register(Notification)
admin.site.register(Wallet)
admin.site.register(WalletTransaction)
admin.site.register(RewardPointLedger)
admin.site.register(EquipmentItem)
admin.site.register(EquipmentOrder)
admin.site.register(MarketPriceRecord)
