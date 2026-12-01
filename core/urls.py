"""URL routing for AgriConnect AI pages and REST/SSE APIs."""

from django.urls import path

from . import views_api, views_pages

urlpatterns = [
    # Public & Separate Login/Register Pages
    path("", views_pages.landing_page, name="landing"),
    path("login/farmer/", views_pages.login_farmer_page, name="login_farmer"),
    path("register/farmer/", views_pages.register_farmer_page, name="register_farmer"),
    path("login/buyer/", views_pages.login_buyer_page, name="login_buyer"),
    path("register/buyer/", views_pages.register_buyer_page, name="register_buyer"),
    path("login/admin/", views_pages.login_admin_page, name="login_admin"),
    path("api/docs/", views_pages.api_docs_page, name="api_docs"),
    # Three Separate Role Dashboards
    path("farmer/dashboard/", views_pages.farmer_dashboard_page, name="farmer_dashboard"),
    path("buyer/dashboard/", views_pages.buyer_dashboard_page, name="buyer_dashboard"),
    path("admin/dashboard/", views_pages.admin_dashboard_page, name="admin_dashboard"),
    # Automated Printable Invoices
    path("invoices/transaction/<int:tx_id>/", views_pages.transaction_invoice_page, name="transaction_invoice"),
    path("invoices/equipment/<int:order_id>/", views_pages.equipment_invoice_page, name="equipment_invoice"),
    # Auth APIs
    path("api/auth/request-otp/", views_api.api_request_otp, name="api_request_otp"),
    path("api/auth/verify-otp/", views_api.api_verify_otp, name="api_verify_otp"),
    path("api/auth/admin-login/", views_api.api_admin_login, name="api_admin_login"),
    path("api/auth/logout/", views_api.api_logout, name="api_logout"),
    path("api/auth/me/", views_api.api_me, name="api_me"),
    # Marketplace & Live Bidding APIs
    path("api/categories/", views_api.api_categories, name="api_categories"),
    path("api/categories/<int:cat_id>/", views_api.api_category_detail, name="api_category_detail"),
    path("api/categories/<int:cat_id>/subcategories/", views_api.api_subcategory_create, name="api_subcategory_create"),
    path("api/subcategories/<int:sub_id>/", views_api.api_subcategory_detail, name="api_subcategory_detail"),
    path("api/listings/", views_api.api_listings, name="api_listings"),
    path("api/listings/compare-grades/", views_api.api_compare_grades, name="api_compare_grades"),
    path("api/listings/<int:listing_id>/", views_api.api_listing_detail, name="api_listing_detail"),
    path("api/listings/<int:listing_id>/bid/", views_api.api_place_bid, name="api_place_bid"),
    path("api/bids/<int:bid_id>/accept/", views_api.api_accept_bid, name="api_accept_bid"),
    path("api/bids/<int:bid_id>/reject/", views_api.api_reject_bid, name="api_reject_bid"),
    path("api/events/stream/", views_api.api_events_stream, name="api_events_stream"),
    # Transactions & Payment Screenshot + UTR Proof APIs
    path("api/transactions/", views_api.api_transactions, name="api_transactions"),
    path("api/transactions/<int:tx_id>/submit-proof/", views_api.api_submit_payment_proof, name="api_submit_payment_proof"),
    path("api/transactions/<int:tx_id>/verify/", views_api.api_admin_verify_payment, name="api_admin_verify_payment"),
    # Buyer Prepaid Wallet APIs
    path("api/wallet/", views_api.api_wallet, name="api_wallet"),
    path("api/wallet/topup/", views_api.api_wallet_topup, name="api_wallet_topup"),
    path("api/wallet/refund/", views_api.api_admin_wallet_refund, name="api_admin_wallet_refund"),
    # Farmer Earnings & Withdraw APIs
    path("api/farmer/earnings/", views_api.api_farmer_earnings, name="api_farmer_earnings"),
    path("api/farmer/withdraw/", views_api.api_farmer_withdraw, name="api_farmer_withdraw"),
    # Rewards & Equipment Marketplace APIs
    path("api/rewards/", views_api.api_rewards, name="api_rewards"),
    path("api/equipment/", views_api.api_equipment, name="api_equipment"),
    path("api/equipment/<int:item_id>/", views_api.api_equipment_update, name="api_equipment_update"),
    path("api/equipment/order/", views_api.api_equipment_order, name="api_equipment_order"),
    path("api/equipment/orders/", views_api.api_equipment_orders, name="api_equipment_orders"),
    # Market Intelligence & AI Multilingual Voice APIs
    path("api/market/intelligence/", views_api.api_market_intelligence, name="api_market_intelligence"),
    path("api/market/demand/", views_api.api_demand_forecast, name="api_demand_forecast"),
    path("api/market/sync/", views_api.api_market_sync, name="api_market_sync"),
    path("api/market/status/", views_api.api_market_status, name="api_market_status"),
    path("api/ai/languages/", views_api.api_ai_languages, name="api_ai_languages"),
    path("api/ai/chat/", views_api.api_ai_chat, name="api_ai_chat"),
    # Admin Oversight APIs
    path("api/admin/overview/", views_api.api_admin_overview, name="api_admin_overview"),
    path("api/admin/demo-data/", views_api.api_admin_demo_data, name="api_admin_demo_data"),
    path("api/admin/users/<int:user_id>/toggle-status/", views_api.api_admin_toggle_user, name="api_admin_toggle_user"),
    # Automated Transaction Reports API (CSV & JSON)
    path("api/reports/transactions/", views_api.api_transaction_reports, name="api_transaction_reports"),
    # Role-Scoped Notification Center APIs
    path("api/notifications/", views_api.api_notifications, name="api_notifications"),
    path("api/notifications/read/", views_api.api_notifications_read, name="api_notifications_read"),
]
