/* Centralized English & Kannada (ಕನ್ನಡ) i18n module for AI-KrishiSeva
 * Enabled ONLY on Farmer Dashboard, Login Page, and Registration Page.
 */
(function () {
  const STORAGE_KEY = "ai_krishiseva_lang";

  const CROP_KN = {
    "Ragi": "ರಾಗಿ",
    "Wheat": "ಗೋಧಿ",
    "Rice": "ಅಕ್ಕಿ / ಭತ್ತ",
    "Paddy (Rice)": "ಭತ್ತ (ಅಕ್ಕಿ)",
    "Paddy Rice": "ಭತ್ತ (ಅಕ್ಕಿ)",
    "Maize": "ಮೆಕ್ಕೆಜೋಳ",
    "Jowar": "ಜೋಳ",
    "Bajra": "ಸಜ್ಜೆ",
    "Foxtail Millet": "ನವಣೆ",
    "Little Millet": "ಸಾಮೆ",
    "Barley": "ಬಾರ್ಲಿ",
    "Groundnut": "ಶೇಂಗಾ",
    "Sunflower": "ಸೂರ್ಯಕಾಂತಿ",
    "Sesame": "ಎಳ್ಳು",
    "Mustard": "ಸಾಸಿವೆ",
    "Soybean": "ಸೋಯಾಬೀನ್",
    "Castor": "ಹರಳು",
    "Niger Seeds": "ಹುಚ್ಚೆಳ್ಳು",
    "Safflower": "ಕುಸುಬೆ",
    "Tomato": "ಟೊಮೇಟೊ",
    "Onion": "ಈರುಳ್ಳಿ",
    "Potato": "ಆಲೂಗಡ್ಡೆ",
    "Beans": "ಹುರುಳಿಕಾಯಿ",
    "Carrot": "ಕ್ಯಾರೆಟ್",
    "Cabbage": "ಎಲೆಕೋಸು",
    "Cauliflower": "ಹೂಕೋಸು",
    "Brinjal": "ಬದನೆಕಾಯಿ",
    "Green Chilli": "ಹಸಿರು ಮೆಣಸಿನಕಾಯಿ",
    "Capsicum": "ದೊಣ್ಣೆ ಮೆಣಸಿನಕಾಯಿ",
    "Cucumber": "ಸೌತೆಕಾಯಿ",
    "Drumstick": "ನುಗ್ಗೆಕಾಯಿ",
    "Mango": "ಮಾವಿನಹಣ್ಣು",
    "Banana": "ಬಾಳೆಹಣ್ಣು",
    "Papaya": "ಪಪ್ಪಾಯಿ",
    "Pomegranate": "ದಾಳಿಂಬೆ",
    "Grapes": "ದ್ರಾಕ್ಷಿ",
    "Orange": "ಕಿತ್ತಳೆ",
    "Sapota": "ಸಪೋಟ",
    "Guava": "ಸೀಬೆಹಣ್ಣು",
    "Watermelon": "ಕಲ್ಲಂಗಡಿ",
    "Jackfruit": "ಹಲಸಿನಹಣ್ಣು",
    "Raw Honey": "ಕಚ್ಚಾ ಜೇನುತುಪ್ಪ",
    "Forest Honey": "ಕಾಡು ಜೇನುತುಪ್ಪ",
    "Floral Honey": "ಹೂವಿನ ಜೇನುತುಪ್ಪ",
    "Multifloral Honey": "ಬಹುಪುಷ್ಪ ಜೇನುತುಪ್ಪ",
    "Coconut": "ತೆಂಗಿನಕಾಯಿ",
    "Copra": "ಕೊಬ್ಬರಿ",
    "Arecanut": "ಅಡಿಕೆ",
    "Coffee": "ಕಾಫಿ",
    "Cocoa": "ಕೋಕೋ",
    "Pepper": "ಮೆಣಸು",
    "Turmeric": "ಅರಿಶಿನ",
    "Ginger": "ಶುಂಠಿ",
    "Black Pepper": "ಕಾಳುಮೆಣಸು",
    "Cardamom": "ಏಲಕ್ಕಿ",
    "Coriander": "ಕೊತ್ತಂಬರಿ ಬೀಜ",
    "Cumin": "ಜೀರಿಗೆ",
    "Cloves": "ಲವಂಗ",
    "Cinnamon": "ಚಕ್ಕೆ",
    "Dry Chilli": "ಒಣ ಮೆಣಸಿನಕಾಯಿ",
    "Red Gram": "ತೊಗರಿ ಬೇಳೆ",
    "Green Gram": "ಹೆಸರು ಕಾಳು",
    "Black Gram": "ಉದ್ದಿನ ಕಾಳು",
    "Bengal Gram": "ಕಡಲೆ ಕಾಳು",
    "Horse Gram": "ಹುರುಳಿ",
    "Cowpea": "ಅಲಸಂದೆ",
  };

  const CATEGORY_KN = {
    "CEREALS & MILLETS": "ಧಾನ್ಯಗಳು ಮತ್ತು ಸಿರಿಧಾನ್ಯಗಳು",
    "OIL SEEDS": "ಎಣ್ಣೆ ಬೀಜಗಳು",
    "VEGETABLES": "ತರಕಾರಿಗಳು",
    "FRUITS": "ಹಣ್ಣುಗಳು",
    "HONEY": "ಜೇನುತುಪ್ಪ",
    "PLANTATION CROPS": "ತೋಟಗಾರಿಕಾ ಬೆಳೆಗಳು",
    "SPICES": "ಮಸಾಲೆ ಪದಾರ್ಥಗಳು",
    "PULSES": "ದ್ವಿದಳ ಧಾನ್ಯಗಳು",
  };

  const UNIT_KN = {
    "Quintal": "ಕ್ವಿಂಟಾಲ್",
    "Kg": "ಕೆಜಿ",
    "Ton": "ಟನ್",
  };

  const STATUS_KN = {
    "open": "ತೆರೆದಿದೆ",
    "accepted": "ಒಪ್ಪಿಕೊಳ್ಳಲಾಗಿದೆ",
    "completed": "ಪೂರ್ಣಗೊಂಡಿದೆ",
    "cancelled": "ರದ್ದುಗೊಂಡಿದೆ",
    "active": "ಸಕ್ರಿಯ",
    "outbid": "ಮೀರಿದ ಬಿಡ್",
    "rejected": "ತಿರಸ್ಕರಿಸಲಾಗಿದೆ",
    "awaiting_proof": "ಪುರಾವೆ ನಿರೀಕ್ಷೆಯಲ್ಲಿದೆ",
    "proof_submitted": "ಪುರಾವೆ ಸಲ್ಲಿಸಲಾಗಿದೆ",
    "verified": "ಪರಿಶೀಲಿಸಲಾಗಿದೆ",
    "processing": "ಪ್ರಕ್ರಿಯೆಯಲ್ಲಿದೆ",
  };

  const DEMAND_KN = {
    "High Demand": "ಹೆಚ್ಚಿನ ಬೇಡಿಕೆ",
    "Moderate Demand": "ಮಧ್ಯಮ ಬೇಡಿಕೆ",
    "Low Demand": "ಕಡಿಮೆ ಬೇಡಿಕೆ",
    "Steady": "ಸ್ಥಿರ",
    "Balanced": "ಸಮತೋಲಿತ",
    "Supply Shortage (High Buyer Competition)": "ಪೂರೈಕೆ ಕೊರತೆ (ಹೆಚ್ಚು ಖರೀದಿದಾರರ ಪೈಪೋಟಿ)",
    "Surplus Supply (Lower Buyer Density)": "ಹೆಚ್ಚುವರಿ ಪೂರೈಕೆ (ಕಡಿಮೆ ಖರೀದಿದಾರರು)",
    "Balanced Supply & Demand": "ಸಮತೋಲಿತ ಪೂರೈಕೆ ಮತ್ತು ಬೇಡಿಕೆ",
    "Rising": "ಏರಿಕೆ",
    "Cooling": "ಇಳಿಕೆ",
    "Stable": "ಸ್ಥಿರ",
    "Unavailable": "ಲಭ್ಯವಿಲ್ಲ",
  };

  const DICT = {
    en: {
      // Navbar & Switcher
      "nav.lang_label": "Language",
      "nav.farmer_badge": "Farmer",
      "nav.aadhaar_badge": "Aadhaar",
      "nav.live_bidding": "Live Bidding",
      "nav.alerts": "Alerts",
      "nav.logout": "Logout",
      "nav.my_dashboard": "My Dashboard",
      "nav.register_free": "Register Free",
      "nav.farmer_login": "Farmer Login",
      "nav.buyer_login": "Buyer Login",
      "nav.admin_login": "Admin Login",

      // Auth (Login & Registration)
      "auth.farmer_portal": "FARMER PORTAL",
      "auth.buyer_portal": "BUYER PORTAL",
      "auth.farmer_free_badge": "Free • ₹0 Fee",
      "auth.buyer_wallet_badge": "Wallet Optional Until Purchase",
      "auth.register_farmer_heading": "Create Farmer Account",
      "auth.login_farmer_heading": "Farmer Sign In",
      "auth.register_buyer_heading": "Create Buyer Account",
      "auth.login_buyer_heading": "Buyer Sign In",
      "auth.subtitle": "Aadhaar-verified authentication: enter your Mobile Number and 12-digit Aadhaar Card Number to receive an OTP.",
      "auth.voice_guide": "Voice Guide:",
      "auth.listen_instructions": "Listen Instructions",
      "auth.stop": "Stop",
      "auth.demo_farmer": "Demo Farmer:",
      "auth.demo_buyer": "Demo Buyer:",
      "auth.mobile_short": "Mobile:",
      "auth.aadhaar_short": "Aadhaar:",
      "auth.fill_demo": "Fill Demo",
      "auth.full_name_label": "Full Name *",
      "auth.full_name_ph": "e.g., Ramesh Gowda",
      "auth.business_name_label": "Business / Mandi Name",
      "auth.business_name_ph": "e.g., Kaveri Agro Traders",
      "auth.location_label": "District / Mandi Location",
      "auth.location_ph": "e.g., Shivamogga, Karnataka",
      "auth.pref_lang_label": "Preferred Language",
      "auth.mobile_label": "Mobile Number (10 digits) *",
      "auth.aadhaar_label": "Aadhaar Card Number (12 digits) *",
      "auth.aadhaar_note": "Stored securely as salted SHA-256 hash; only last 4 digits are displayed.",
      "auth.otp_label": "Enter 6-Digit OTP *",
      "auth.verify_farmer_btn": "Verify OTP & Enter Farmer Dashboard",
      "auth.verify_buyer_btn": "Verify OTP & Enter Buyer Dashboard",
      "auth.request_otp": "Request OTP",
      "auth.resend_otp": "Resend OTP",
      "auth.new_farmer_link": "Don't have a Farmer account? Register Now",
      "auth.new_buyer_link": "Don't have a Buyer account? Register Now",
      "auth.already_registered": "Already have an account? Login Now",
      "auth.back_home": "Back to Home",
      "auth.otp_sent_toast": "OTP sent successfully!",
      "auth.auth_success_toast": "Authenticated successfully! Redirecting...",
      "auth.aadhaar_verified": "Aadhaar verified",
      "auth.sandbox_otp": "Sandbox OTP",
      "auth.otp_mobile_msg": "OTP sent to your mobile.",
      "auth.val_mobile": "Enter a valid 10-digit mobile number.",
      "auth.val_aadhaar": "Enter a valid 12-digit Aadhaar number.",
      "auth.val_name": "Please enter your full name.",
      "auth.val_otp": "Enter the 6-digit OTP.",

      // Farmer KPIs & Voice Bar
      "kpi.active_listings": "Active Listings",
      "kpi.highest_bid": "Highest Live Bid",
      "kpi.total_active_bids": "Total Active Bids:",
      "kpi.withdrawable": "Withdrawable Earnings",
      "kpi.withdraw_btn": "Withdraw",
      "kpi.loyalty_points": "Loyalty Points (Non-Cash)",
      "voice.badge": "VOICE-FIRST ASSISTANT",
      "voice.title": "Speak in your own language — no typing needed",
      "voice.examples": "Say e.g. \"Sell 10 quintal tomato for 22000\", \"Show market prices\", \"Check my earnings\", or tap a button below.",
      "voice.tap_speak": "🎤 Tap & Speak",
      "voice.listening": "🔴 Listening...",
      "voice.read_summary": "🔊 Read Summary",
      "voice.stop_speaker": "🔇 Stop Speaker",
      "voice.btn_sell": "🌾 Sell Crop by Voice",
      "voice.btn_prices": "📊 Hear Market Prices",
      "voice.btn_earnings": "💰 Hear My Earnings",
      "voice.btn_bids": "🤝 Hear Bid Advice",
      "voice.btn_equip": "🛠️ Equipment & Seeds",
      "voice.heard": "Heard:",

      // Tabs
      "tab.listings": "My Crops & Live Bids",
      "tab.profit": "AI Profitability Analyzer",
      "tab.sales": "Earnings, Withdraw & Proofs",
      "tab.intel": "Market Intelligence (ML)",
      "tab.ai": "Multilingual AI & Voice",
      "tab.equipment": "Rewards & Equipment Store",

      // Tab 1: Add Crop & My Listings
      "crop.form_heading": "List New Crop (Free)",
      "crop.fill_voice": "🎤 Fill by Voice",
      "crop.points_pill": "+25 Points",
      "crop.form_sub": "Zero listing fee. Speak your crop, quantity & price or fill below.",
      "crop.cat_label": "Crop Category *",
      "crop.subcat_label": "Select Crop (Subcategory)",
      "crop.subcat_placeholder": "-- Choose crop or type below --",
      "crop.choose_from_cat": "-- Choose crop from {cat} --",
      "crop.name_label": "Crop Name *",
      "crop.name_ph": "e.g., Copra, Ragi, Tomato",
      "crop.qty_label": "Quantity *",
      "crop.unit_label": "Unit",
      "crop.grade_label": "Quality Grade",
      "crop.grade_a": "Grade A – Premium Quality",
      "crop.grade_b": "Grade B – Standard Quality",
      "crop.grade_c": "Grade C – Economy Quality",
      "crop.grade_note": "Self-declared platform tiers (not official AGMARK certification).",
      "crop.min_price_label": "Minimum Reserve Price (₹ Total Lot) *",
      "crop.location_label": "Mandi / Village Location *",
      "crop.photo_label": "Crop Photo (optional)",
      "crop.notes_label": "Notes / Harvest Details",
      "crop.notes_ph": "Freshly harvested, farm-sorted lot.",
      "crop.publish_btn": "Publish Crop for Live Bidding",
      "crop.bidding_room": "Live Bidding Room",
      "crop.listen_advice": "🔊 Listen Advice",
      "crop.waiting_bids": "Waiting for bids",
      "crop.select_listing_prompt": "Select any listing below to inspect & accept/reject bids in real time.",
      "crop.my_listings": "My Crop Listings",
      "crop.filter_ph": "Filter crop / location...",
      "crop.status_all": "All Statuses",
      "crop.status_open": "Open Only",
      "crop.status_accepted": "Bid Accepted",
      "crop.status_completed": "Completed",
      "crop.status_cancelled": "Cancelled",
      "crop.sort_newest": "Newest First",
      "crop.sort_highest": "Highest Bid",
      "crop.sort_most_bids": "Most Bids",
      "crop.sort_name": "Crop Name (A-Z)",
      "crop.none_filtered": "No matching listings for current filter.",
      "crop.none_yet": "No crops listed yet. Use the form above to list your first crop for free!",
      "crop.min_short": "Min:",
      "crop.top_bid_short": "Top Bid:",
      "crop.inspect_bidders": "Inspect {count} Unique Bidder(s)",
      "crop.no_bids_on_lot": "No bids yet on {crop} (Min: {min}). Buyers see your lot live!",
      "crop.aadhaar_kyc": "Aadhaar KYC",
      "crop.highest_bid_pill": "Highest Bid",
      "crop.qty_short": "Qty:",
      "crop.status_short": "Status:",
      "crop.delivery_short": "Delivery:",
      "crop.accept_bid": "Accept Bid",
      "crop.reject_bid": "Reject",
      "crop.live_bids_title": "Live Bids",
      "crop.min_reserve": "Min Reserve:",
      "crop.grade_short": "Grade",

      // Tab 2: Sales, Withdrawals & Proofs
      "sales.verified_total": "Total Verified Sales",
      "sales.pending_audit": "Pending Admin Audit",
      "sales.withdrawn_total": "Total Withdrawn",
      "sales.available_withdraw": "Available to Withdraw",
      "sales.withdraw_heading": "Withdraw Crop Earnings",
      "sales.listen": "🔊 Listen",
      "sales.zero_fee": "0% Fee Payout",
      "sales.withdraw_desc": "Withdraw verified crop sale proceeds directly to your UPI ID or Bank Account. (Loyalty points remain non-cash rewards for equipment discounts.)",
      "sales.withdraw_amt_label": "Withdraw Amount (₹) *",
      "sales.withdraw_all": "Withdraw All",
      "sales.payout_method": "Payout Method *",
      "sales.method_upi": "UPI Instant Transfer",
      "sales.method_bank": "Bank Account (IMPS / NEFT)",
      "sales.upi_label": "UPI ID *",
      "sales.holder_label": "Account Holder Name *",
      "sales.acc_label": "Bank Account Number *",
      "sales.ifsc_label": "IFSC Code *",
      "sales.withdraw_submit": "Withdraw Amount",
      "sales.withdraw_history": "Withdrawal History",
      "sales.th_ref": "Reference",
      "sales.th_dest": "Destination",
      "sales.th_amount": "Amount",
      "sales.th_status": "Status",
      "sales.th_date": "Date",
      "sales.no_withdrawals": "No withdrawals yet.",
      "sales.tx_heading": "Sales Transactions & Automated Invoices",
      "sales.deals_all": "All Deals",
      "sales.deals_awaiting": "Accepted (Awaiting Proof)",
      "sales.deals_submitted": "Proof Submitted (Pending Audit)",
      "sales.deals_verified": "Completed & Verified",
      "sales.deals_rejected": "Proof Rejected",
      "sales.export_sales": "Export Sales Report (CSV)",
      "sales.export_withdrawals": "Export Withdrawals (CSV)",
      "sales.tx_desc": "After you accept a bid, the buyer uploads their Payment Screenshot & UTR Number for Admin verification. Open any deal's printable Invoice or download CSV reports anytime.",
      "sales.th_receipt": "Receipt",
      "sales.th_crop": "Crop",
      "sales.th_buyer": "Buyer",
      "sales.th_method": "Method",
      "sales.th_utr": "UTR Number",
      "sales.th_screenshot": "Screenshot",
      "sales.th_invoice": "Invoice",
      "sales.no_deals": "No matching sales deals found.",
      "sales.pending": "Pending",
      "sales.view_proof": "View Proof",
      "sales.invoice_pdf": "Invoice / PDF",
      "sales.pill_accepted": "Accepted (Awaiting Proof):",
      "sales.pill_audit": "Pending Admin Audit:",
      "sales.pill_completed": "Completed & Verified:",

      // Tab 3: Market Intelligence
      "intel.heading": "AGMARKNET Live Market Intelligence & Forecasting",
      "intel.sub": "Observed prices strictly separated by mode; predictions disabled when history < 5 records.",
      "intel.mode_label": "Data Mode",
      "intel.mode_auto": "Auto (Live if synced)",
      "intel.mode_live": "Live AGMARKNET Only",
      "intel.mode_demo": "Demo Sample Data",
      "intel.crop_label": "Crop",
      "intel.state_label": "State",
      "intel.all_states": "All States",
      "intel.district_label": "District",
      "intel.all_districts": "All Districts",
      "intel.market_label": "Market (Mandi)",
      "intel.all_markets": "All Markets",
      "intel.grade_label": "Grade",
      "intel.apply_btn": "Apply & Forecast",
      "intel.chart_heading": "Observed Price History vs. ML Estimate",
      "intel.comp_heading": "Cross-Mandi Price Comparison",
      "intel.records_heading": "Observed Market Price Records",
      "intel.kpi_modal": "Latest Observed Modal",
      "intel.kpi_pred": "Predicted (+7d / +30d)",
      "intel.kpi_demand": "Independent Demand",
      "intel.kpi_best_mandi": "Highest-Price Mandi",
      "intel.mode_prefix": "Mode:",
      "intel.source_prefix": "Source:",
      "intel.market_date": "Market Date:",
      "intel.updated": "Updated:",
      "intel.val_acc": "Validation Accuracy:",
      "intel.conf_unavail": "Forecast Confidence: Unavailable (insufficient historical data)",
      "intel.key_factors": "Key Factors:",
      "intel.switch_demo": "Switch to Demo Data",
      "intel.badge_demo": "DEMO DATA",
      "intel.badge_live": "LIVE DATA • AGMARKNET",
      "intel.th_crop_var": "Crop / Variety",
      "intel.th_grade": "Grade",
      "intel.th_mandi": "Market (Mandi)",
      "intel.th_dist_state": "District / State",
      "intel.th_minmax": "Min–Max (₹/qtl)",
      "intel.th_modal": "Modal Rate",
      "intel.th_arrivals": "Arrivals",
      "intel.th_date_src": "Date & Source",
      "intel.not_reported": "Not reported",

      // Tab 4: AI Assistant
      "ai.heading": "AI-KrishiSeva Multilingual AI & Voice Assistant",
      "ai.sub": "Supports 22 Scheduled Indian Languages architecture (English, Hindi, Kannada active end-to-end).",
      "ai.voice_reply": "Voice Reply",
      "ai.q1": "ಅರಸೀಕೆರೆ ಕೊಬ್ಬರಿ ಬೆಲೆ?",
      "ai.q2": "ಹೆಚ್ಚು ಕೊಬ್ಬರಿ ಬೆಲೆ ಮಂಡಿ?",
      "ai.q3": "ಮುಂದಿನ ವಾರ ಕೊಬ್ಬರಿ?",
      "ai.q4": "Compare Arsikere vs Tiptur",
      "ai.q5": "Expected Ragi Price?",
      "ai.q6": "Bid Advice",
      "ai.input_ph": "Ask about prices, bids, mandis, or rewards...",
      "ai.voice_mic": "Voice Mic",
      "ai.stop_speak": "Stop Speaker",
      "ai.send": "Send",

      // Tab 5: Profitability Analyzer
      "prof.badge": "AI FARMER PROFITABILITY ANALYZER",
      "prof.heading": "Traditional Mandi vs Direct Buyer Net Profit Comparison",
      "prof.sub": "Connect an active crop listing or enter estimated mandi & expense values to see your true net earnings.",
      "prof.listen": "🔊 Listen Profit Summary",
      "prof.autofill_label": "Auto-Fill from My Crop Listing (Actual Platform Data)",
      "prof.manual_opt": "-- Enter values manually --",
      "prof.load_btn": "Load",
      "prof.crop_label": "Crop Name *",
      "prof.qty_label": "Quantity (Quintals) *",
      "prof.mandi_price": "Expected Mandi Price (₹/qtl) *",
      "prof.estimated": "(Estimated)",
      "prof.direct_bid": "Highest Direct Buyer Bid (₹/qtl) *",
      "prof.transport": "Mandi Transportation Expenses (₹)",
      "prof.loading": "Loading & Unloading Charges (₹)",
      "prof.other": "Other Mandi Selling Expenses (₹)",
      "prof.commission": "Mandi Commission / Middleman Fee (₹)",
      "prof.direct_exp": "Direct Selling Expenses (₹)",
      "prof.direct_exp_hint": "(e.g., farm-gate packing; platform fee is ₹0)",
      "prof.calc_btn": "Calculate Net Profitability",
      "prof.result_heading": "Side-by-Side Net Earnings Comparison",
      "prof.trad_net": "Traditional Mandi Net",
      "prof.direct_net": "Direct Buyer Net",
      "prof.add_profit": "Additional Farmer Profit",
      "prof.improvement": "Profit Improvement",

      // Tab 6: Equipment & Rewards
      "eq.banner": "Exclusive Equipment Discounts + Loyalty Points: Verified farmers get Company Sponsor Discounts + Exclusive Member Discounts on seeds, fertilizers, and tools, plus extra savings by redeeming non-cash loyalty points.",
      "eq.heading": "Agricultural Equipment Marketplace (Exclusive Deals)",
      "eq.search_ph": "Search seeds, tools...",
      "eq.cat_all": "All Categories",
      "eq.cat_seeds": "Seeds",
      "eq.cat_fert": "Fertilizers",
      "eq.cat_tools": "Farm Tools & Machinery",
      "eq.filter_btn": "Filter",
      "eq.orders_heading": "My Equipment Orders & Savings",
      "eq.export_csv": "Export CSV",
      "eq.th_item": "Item",
      "eq.th_qty": "Qty",
      "eq.th_paid": "Paid",
      "eq.th_saved": "Saved",
      "eq.th_invoice": "Invoice",
      "eq.ledger_heading": "My Loyalty Points Ledger",
      "eq.pts_unit": "pts",
      "eq.th_pts": "Points",
      "eq.th_reason": "Reason",
      "eq.no_orders": "No equipment orders yet.",
      "eq.none_found": "No matching agricultural equipment found.",
      "eq.order_btn": "Order with Exclusive Discounts",
      "eq.redeem_upto": "Redeem up to {pts} loyalty pts",
      "eq.modal_title": "Order Equipment",
      "eq.modal_qty": "Quantity",
      "eq.modal_pts": "Redeem Loyalty Points",
      "eq.modal_avail": "Available:",
      "eq.cancel": "Cancel",
      "eq.confirm": "Confirm Exclusive Order",

      // Modals
      "modal.inspect_bids": "Inspect Live Bids",
      "modal.close": "Close",
      "modal.screenshot_title": "Buyer Payment Screenshot",
      "modal.notifications": "My Notifications",
      "modal.mark_read": "Mark All Read",
      "modal.no_notifications": "No notifications yet.",
      "modal.all_read_toast": "All notifications marked as read.",

      // Footer & Policies
      "footer.pill": "Direct Agri Marketplace",
      "footer.tagline": "\"Empowering Farmers, Connecting Markets, Growing Together.\"",
      "footer.desc": "AI-KrishiSeva is an intelligent agricultural marketplace that connects farmers and buyers, provides agricultural market price information, supports online crop trading and delivers AI-powered market insights.",
      "footer.gov_heading": "GOVERNMENT SITES",
      "footer.gov_dmi": "Directorate of Marketing & Inspection (DMI)",
      "footer.gov_moafw": "Ministry of Agriculture and Farmers Welfare",
      "footer.gov_agmarknet": "AGMARKNET",
      "footer.gov_enam": "National Agriculture Market (e-NAM)",
      "footer.gov_datagov": "Government Open Data Platform",
      "footer.gov_karnataka": "Karnataka Agriculture Department",
      "footer.quick_heading": "QUICK LINKS",
      "footer.link_home": "Home",
      "footer.link_about": "About Us",
      "footer.link_farmer_dash": "Farmer Dashboard",
      "footer.link_marketplace": "Crop Marketplace",
      "footer.link_intel": "Market Price Information",
      "footer.link_ai": "AI Krishi Assistant",
      "footer.link_farmer_portal": "Farmer Portal",
      "footer.link_buyer_portal": "Buyer Portal",
      "footer.link_apidocs": "API & System Info",
      "footer.link_contact": "Contact Us",
      "footer.contact_heading": "CONTACT US",
      "footer.email_label": "Email",
      "footer.phone_label": "Phone (Project Support)",
      "footer.email_btn": "Contact Us via Email",
      "footer.connect": "Connect With Us",
      "footer.copy": "© 2026 AI-KrishiSeva. All Rights Reserved.",
      "footer.privacy": "Privacy Policy",
      "footer.terms": "Terms and Conditions",
      "footer.disclaimer": "Disclaimer",
      "footer.back_top": "Back to Top",
      "footer.modal_title": "Platform Policy",

      // Toasts / Feedback
      "toast.speaker_stopped": "Speaker stopped.",
      "toast.bid_accepted": "Bid accepted! Buyer notified to submit Payment Screenshot & UTR.",
      "toast.bid_rejected": "Bid rejected.",
      "toast.listed_crop": "Listed {crop}! +{pts} loyalty points earned.",
    },

    kn: {
      // Navbar & Switcher
      "nav.lang_label": "ಭಾಷೆ",
      "nav.farmer_badge": "ರೈತ",
      "nav.aadhaar_badge": "ಆಧಾರ್",
      "nav.live_bidding": "ನೇರ ಬಿಡ್ಡಿಂಗ್",
      "nav.alerts": "ಸೂಚನೆಗಳು",
      "nav.logout": "ಲಾಗೌಟ್",
      "nav.my_dashboard": "ನನ್ನ ಡ್ಯಾಶ್‌ಬೋರ್ಡ್",
      "nav.register_free": "ಉಚಿತ ನೋಂದಣಿ",
      "nav.farmer_login": "ರೈತರ ಲಾಗಿನ್",
      "nav.buyer_login": "ಖರೀದಿದಾರರ ಲಾಗಿನ್",
      "nav.admin_login": "ನಿರ್ವಾಹಕರ ಲಾಗಿನ್",

      // Auth (Login & Registration)
      "auth.farmer_portal": "ರೈತರ ಪೋರ್ಟಲ್",
      "auth.buyer_portal": "ಖರೀದಿದಾರರ ಪೋರ್ಟಲ್",
      "auth.farmer_free_badge": "ಉಚಿತ • ₹0 ಶುಲ್ಕ",
      "auth.buyer_wallet_badge": "ಖರೀದಿಯವರೆಗೆ ವಾಲೆಟ್ ಐಚ್ಛಿಕ",
      "auth.register_farmer_heading": "ರೈತರ ಖಾತೆ ನೋಂದಣಿ",
      "auth.login_farmer_heading": "ರೈತರ ಲಾಗಿನ್",
      "auth.register_buyer_heading": "ಖರೀದಿದಾರರ ಖಾತೆ ನೋಂದಣಿ",
      "auth.login_buyer_heading": "ಖರೀದಿದಾರರ ಲಾಗಿನ್",
      "auth.subtitle": "ಆಧಾರ್ ಪರಿಶೀಲಿತ ದೃಢೀಕರಣ: ಓಟಿಪಿ (OTP) ಪಡೆಯಲು ನಿಮ್ಮ ಮೊಬೈಲ್ ಸಂಖ್ಯೆ ಮತ್ತು 12-ಅಂಕಿಯ ಆಧಾರ್ ಸಂಖ್ಯೆಯನ್ನು ನಮೂದಿಸಿ.",
      "auth.voice_guide": "ಧ್ವನಿ ಮಾರ್ಗದರ್ಶಿ:",
      "auth.listen_instructions": "ಸೂಚನೆಗಳನ್ನು ಕೇಳಿ",
      "auth.stop": "ನಿಲ್ಲಿಸಿ",
      "auth.demo_farmer": "ಡೆಮೊ ರೈತ:",
      "auth.demo_buyer": "ಡೆಮೊ ಖರೀದಿದಾರ:",
      "auth.mobile_short": "ಮೊಬೈಲ್:",
      "auth.aadhaar_short": "ಆಧಾರ್:",
      "auth.fill_demo": "ಡೆಮೊ ವಿವರ ತುಂಬಿ",
      "auth.full_name_label": "ಪೂರ್ಣ ಹೆಸರು *",
      "auth.full_name_ph": "ಉದಾ., ರಮೇಶ್ ಗೌಡ",
      "auth.business_name_label": "ವ್ಯಾಪಾರ / ಮಂಡಿ ಹೆಸರು",
      "auth.business_name_ph": "ಉದಾ., ಕಾವೇರಿ ಆಗ್ರೋ ಟ್ರೇಡರ್ಸ್",
      "auth.location_label": "ಜಿಲ್ಲೆ / ಮಂಡಿ ಸ್ಥಳ",
      "auth.location_ph": "ಉದಾ., ಶಿವಮೊಗ್ಗ, ಕರ್ನಾಟಕ",
      "auth.pref_lang_label": "ಆದ್ಯತೆಯ ಭಾಷೆ",
      "auth.mobile_label": "ಮೊಬೈಲ್ ಸಂಖ್ಯೆ (10 ಅಂಕಿಗಳು) *",
      "auth.aadhaar_label": "ಆಧಾರ್ ಕಾರ್ಡ್ ಸಂಖ್ಯೆ (12 ಅಂಕಿಗಳು) *",
      "auth.aadhaar_note": "ಸುರಕ್ಷಿತವಾಗಿ SHA-256 ಹ್ಯಾಶ್ ಆಗಿ ಸಂಗ್ರಹಿಸಲಾಗುತ್ತದೆ; ಕೊನೆಯ 4 ಅಂಕಿಗಳು ಮಾತ್ರ ಗೋಚರಿಸುತ್ತವೆ.",
      "auth.otp_label": "6-ಅಂಕಿಯ ಓಟಿಪಿ (OTP) ನಮೂದಿಸಿ *",
      "auth.verify_farmer_btn": "ಓಟಿಪಿ ಪರಿಶೀಲಿಸಿ ಮತ್ತು ರೈತರ ಡ್ಯಾಶ್‌ಬೋರ್ಡ್ ಪ್ರವೇಶಿಸಿ",
      "auth.verify_buyer_btn": "ಓಟಿಪಿ ಪರಿಶೀಲಿಸಿ ಮತ್ತು ಖರೀದಿದಾರರ ಡ್ಯಾಶ್‌ಬೋರ್ಡ್ ಪ್ರವೇಶಿಸಿ",
      "auth.request_otp": "ಓಟಿಪಿ (OTP) ಪಡೆಯಿರಿ",
      "auth.resend_otp": "ಮತ್ತೆ ಓಟಿಪಿ ಕಳುಹಿಸಿ",
      "auth.new_farmer_link": "ಖಾತೆ ಇಲ್ಲವೇ? ಈಗಲೇ ರೈತರ ನೋಂದಣಿ ಮಾಡಿ",
      "auth.new_buyer_link": "ಖಾತೆ ಇಲ್ಲವೇ? ಈಗಲೇ ಖರೀದಿದಾರರ ನೋಂದಣಿ ಮಾಡಿ",
      "auth.already_registered": "ಈಗಾಗಲೇ ಖಾತೆ ಇದೆಯೇ? ಈಗಲೇ ಲಾಗಿನ್ ಆಗಿ",
      "auth.back_home": "ಮುಖಪುಟಕ್ಕೆ ಹಿಂತಿರುಗಿ",
      "auth.otp_sent_toast": "ಓಟಿಪಿ ಯಶಸ್ವಿಯಾಗಿ ಕಳುಹಿಸಲಾಗಿದೆ!",
      "auth.auth_success_toast": "ದೃಢೀಕರಣ ಯಶಸ್ವಿಯಾಗಿದೆ! ಡ್ಯಾಶ್‌ಬೋರ್ಡ್ ತೆರೆಯುತ್ತಿದೆ...",
      "auth.aadhaar_verified": "ಆಧಾರ್ ಪರಿಶೀಲಿಸಲಾಗಿದೆ",
      "auth.sandbox_otp": "ಪ್ರಾಯೋಗಿಕ ಓಟಿಪಿ",
      "auth.otp_mobile_msg": "ನಿಮ್ಮ ಮೊಬೈಲ್‌ಗೆ ಓಟಿಪಿ ಕಳುಹಿಸಲಾಗಿದೆ.",
      "auth.val_mobile": "ದಯವಿಟ್ಟು ಮಾನ್ಯ 10-ಅಂಕಿಯ ಮೊಬೈಲ್ ಸಂಖ್ಯೆಯನ್ನು ನಮೂದಿಸಿ.",
      "auth.val_aadhaar": "ದಯವಿಟ್ಟು ಮಾನ್ಯ 12-ಅಂಕಿಯ ಆಧಾರ್ ಸಂಖ್ಯೆಯನ್ನು ನಮೂದಿಸಿ.",
      "auth.val_name": "ದಯವಿಟ್ಟು ನಿಮ್ಮ ಪೂರ್ಣ ಹೆಸರನ್ನು ನಮೂದಿಸಿ.",
      "auth.val_otp": "ದಯವಿಟ್ಟು 6-ಅಂಕಿಯ ಓಟಿಪಿ ನಮೂದಿಸಿ.",

      // Farmer KPIs & Voice Bar
      "kpi.active_listings": "ಸಕ್ರಿಯ ಬೆಳೆ ಪಟ್ಟಿಗಳು",
      "kpi.highest_bid": "ಅತ್ಯಧಿಕ ನೇರ ಬಿಡ್",
      "kpi.total_active_bids": "ಒಟ್ಟು ಸಕ್ರಿಯ ಬಿಡ್‌ಗಳು:",
      "kpi.withdrawable": "ಪಡೆಯಬಹುದಾದ ಗಳಿಕೆ",
      "kpi.withdraw_btn": "ಹಣ ಪಡೆಯಿರಿ",
      "kpi.loyalty_points": "ಲಾಯಲ್ಟಿ ಪಾಯಿಂಟ್‌ಗಳು (ನಗದು ರಹಿತ)",
      "voice.badge": "ಧ್ವನಿ-ಆಧಾರಿತ ಸಹಾಯಕ",
      "voice.title": "ನಿಮ್ಮದೇ ಭಾಷೆಯಲ್ಲಿ ಮಾತನಾಡಿ — ಟೈಪ್ ಮಾಡುವ ಅಗತ್ಯವಿಲ್ಲ",
      "voice.examples": "ಉದಾ. \"10 ಕ್ವಿಂಟಾಲ್ ಟೊಮೆಟೊ 22000 ಕ್ಕೆ ಮಾರಾಟ ಮಾಡಿ\", \"ಮಾರುಕಟ್ಟೆ ಬೆಲೆ ತೋರಿಸಿ\", \"ನನ್ನ ಗಳಿಕೆ ಪರಿಶೀಲಿಸಿ\" ಎಂದು ಹೇಳಿ ಅಥವಾ ಕೆಳಗಿನ ಬಟನ್ ಒತ್ತಿ.",
      "voice.tap_speak": "🎤 ಒತ್ತಿ ಮಾತನಾಡಿ",
      "voice.listening": "🔴 ಕೇಳಿಸಿಕೊಳ್ಳುತ್ತಿದೆ...",
      "voice.read_summary": "🔊 ಸಾರಾಂಶ ಕೇಳಿ",
      "voice.stop_speaker": "🔇 ಧ್ವನಿ ನಿಲ್ಲಿಸಿ",
      "voice.btn_sell": "🌾 ಧ್ವನಿಯಿಂದ ಬೆಳೆ ಮಾರಾಟ",
      "voice.btn_prices": "📊 ಮಾರುಕಟ್ಟೆ ಬೆಲೆ ಕೇಳಿ",
      "voice.btn_earnings": "💰 ನನ್ನ ಗಳಿಕೆ ಕೇಳಿ",
      "voice.btn_bids": "🤝 ಬಿಡ್ ಸಲಹೆ ಕೇಳಿ",
      "voice.btn_equip": "🛠️ ಉಪಕರಣ ಮತ್ತು ಬೀಜಗಳು",
      "voice.heard": "ಕೇಳಿಸಿಕೊಂಡಿದ್ದು:",

      // Tabs
      "tab.listings": "ನನ್ನ ಬೆಳೆಗಳು ಮತ್ತು ನೇರ ಬಿಡ್‌ಗಳು",
      "tab.profit": "AI ಲಾಭಾಂಶ ವಿಶ್ಲೇಷಕ",
      "tab.sales": "ಗಳಿಕೆ, ಹಣ ಪಡೆಯುವಿಕೆ ಮತ್ತು ಪುರಾವೆಗಳು",
      "tab.intel": "ಮಾರುಕಟ್ಟೆ ಮಾಹಿತಿ ಮತ್ತು ಮುನ್ಸೂಚನೆ (ML)",
      "tab.ai": "ಬಹುಭಾಷಾ AI ಮತ್ತು ಧ್ವನಿ ಸಹಾಯಕ",
      "tab.equipment": "ಬಹುಮಾನ ಮತ್ತು ಕೃಷಿ ಉಪಕರಣ ಮಳಿಗೆ",

      // Tab 1: Add Crop & My Listings
      "crop.form_heading": "ಹೊಸ ಬೆಳೆ ಪಟ್ಟಿ ಮಾಡಿ (ಉಚಿತ)",
      "crop.fill_voice": "🎤 ಧ್ವನಿಯಿಂದ ತುಂಬಿ",
      "crop.points_pill": "+25 ಪಾಯಿಂಟ್‌ಗಳು",
      "crop.form_sub": "ಶೂನ್ಯ ಪಟ್ಟಿ ಶುಲ್ಕ. ನಿಮ್ಮ ಬೆಳೆ, ಪ್ರಮಾಣ ಮತ್ತು ಬೆಲೆ ಹೇಳಿ ಅಥವಾ ಕೆಳಗೆ ತುಂಬಿ.",
      "crop.cat_label": "ಬೆಳೆ ವರ್ಗ *",
      "crop.subcat_label": "ಬೆಳೆ ಆಯ್ಕೆಮಾಡಿ (ಉಪವರ್ಗ)",
      "crop.subcat_placeholder": "-- ಬೆಳೆ ಆಯ್ಕೆಮಾಡಿ ಅಥವಾ ಕೆಳಗೆ ಟೈಪ್ ಮಾಡಿ --",
      "crop.choose_from_cat": "-- {cat} ವರ್ಗದಿಂದ ಬೆಳೆ ಆಯ್ಕೆಮಾಡಿ --",
      "crop.name_label": "ಬೆಳೆ ಹೆಸರು *",
      "crop.name_ph": "ಉದಾ., ಕೊಬ್ಬರಿ, ರಾಗಿ, ಟೊಮೆಟೊ",
      "crop.qty_label": "ಪ್ರಮಾಣ *",
      "crop.unit_label": "ಘಟಕ",
      "crop.grade_label": "ಗುಣಮಟ್ಟದ ಶ್ರೇಣಿ",
      "crop.grade_a": "ಶ್ರೇಣಿ A – ಪ್ರೀಮಿಯಂ ಗುಣಮಟ್ಟ",
      "crop.grade_b": "ಶ್ರೇಣಿ B – ಸಾಮಾನ್ಯ ಗುಣಮಟ್ಟ",
      "crop.grade_c": "ಶ್ರೇಣಿ C – ಆರ್ಥಿಕ ಗುಣಮಟ್ಟ",
      "crop.grade_note": "ರೈತ ಘೋಷಿತ ಪ್ಲಾಟ್‌ಫಾರ್ಮ್ ಶ್ರೇಣಿಗಳು (ಅಧಿಕೃತ AGMARK ಪ್ರಮಾಣಪತ್ರವಲ್ಲ).",
      "crop.min_price_label": "ಕನಿಷ್ಠ ಮೀಸಲು ಬೆಲೆ (₹ ಒಟ್ಟು ಲಾಟ್) *",
      "crop.location_label": "ಮಂಡಿ / ಗ್ರಾಮದ ಸ್ಥಳ *",
      "crop.photo_label": "ಬೆಳೆ ಫೋಟೋ (ಐಚ್ಛಿಕ)",
      "crop.notes_label": "ಟಿಪ್ಪಣಿ / ಕೊಯ್ಲು ವಿವರಗಳು",
      "crop.notes_ph": "ತಾಜಾ ಕೊಯ್ಲು ಮಾಡಿದ, ವಿಂಗಡಿಸಿದ ಬೆಳೆ.",
      "crop.publish_btn": "ನೇರ ಬಿಡ್ಡಿಂಗ್‌ಗೆ ಬೆಳೆ ಪ್ರಕಟಿಸಿ",
      "crop.bidding_room": "ನೇರ ಬಿಡ್ಡಿಂಗ್ ಕೊಠಡಿ",
      "crop.listen_advice": "🔊 ಸಲಹೆ ಕೇಳಿ",
      "crop.waiting_bids": "ಬಿಡ್‌ಗಳಿಗಾಗಿ ಕಾಯುತ್ತಿದೆ",
      "crop.select_listing_prompt": "ನೈಜ ಸಮಯದಲ್ಲಿ ಬಿಡ್‌ಗಳನ್ನು ಪರಿಶೀಲಿಸಲು ಮತ್ತು ಒಪ್ಪಿಕೊಳ್ಳಲು/ತಿರಸ್ಕರಿಸಲು ಕೆಳಗಿನ ಯಾವುದೇ ಬೆಳೆ ಪಟ್ಟಿಯನ್ನು ಆಯ್ಕೆಮಾಡಿ.",
      "crop.my_listings": "ನನ್ನ ಬೆಳೆ ಪಟ್ಟಿಗಳು",
      "crop.filter_ph": "ಬೆಳೆ / ಸ್ಥಳ ಹುಡುಕಿ...",
      "crop.status_all": "ಎಲ್ಲಾ ಸ್ಥಿತಿಗಳು",
      "crop.status_open": "ತೆರೆದಿರುವವು ಮಾತ್ರ",
      "crop.status_accepted": "ಬಿಡ್ ಒಪ್ಪಲಾಗಿದೆ",
      "crop.status_completed": "ಪೂರ್ಣಗೊಂಡಿದೆ",
      "crop.status_cancelled": "ರದ್ದುಗೊಂಡಿದೆ",
      "crop.sort_newest": "ಹೊಸದು ಮೊದಲು",
      "crop.sort_highest": "ಅತ್ಯಧಿಕ ಬಿಡ್",
      "crop.sort_most_bids": "ಹೆಚ್ಚು ಬಿಡ್‌ಗಳು",
      "crop.sort_name": "ಬೆಳೆ ಹೆಸರು (A-Z)",
      "crop.none_filtered": "ಪ್ರಸ್ತುತ ಫಿಲ್ಟರ್‌ಗೆ ಯಾವುದೇ ಬೆಳೆ ಪಟ್ಟಿ ಕಂಡುಬಂದಿಲ್ಲ.",
      "crop.none_yet": "ಇನ್ನೂ ಯಾವುದೇ ಬೆಳೆ ಪಟ್ಟಿ ಮಾಡಿಲ್ಲ. ಮೇಲಿನ ಫಾರ್ಮ್ ಬಳಸಿ ಉಚಿತವಾಗಿ ಪ್ರಕಟಿಸಿ!",
      "crop.min_short": "ಕನಿಷ್ಠ:",
      "crop.top_bid_short": "ಗರಿಷ್ಠ ಬಿಡ್:",
      "crop.inspect_bidders": "{count} ಖರೀದಿದಾರರ ಬಿಡ್‌ಗಳನ್ನು ಪರಿಶೀಲಿಸಿ",
      "crop.no_bids_on_lot": "{crop} ಗೆ ಇನ್ನೂ ಬಿಡ್‌ಗಳು ಬಂದಿಲ್ಲ (ಕನಿಷ್ಠ: {min}). ಖರೀದಿದಾರರು ಇದನ್ನು ನೇರವಾಗಿ ನೋಡುತ್ತಿದ್ದಾರೆ!",
      "crop.aadhaar_kyc": "ಆಧಾರ್ KYC",
      "crop.highest_bid_pill": "ಅತ್ಯಧಿಕ ಬಿಡ್",
      "crop.qty_short": "ಪ್ರಮಾಣ:",
      "crop.status_short": "ಸ್ಥಿತಿ:",
      "crop.delivery_short": "ವಿತರಣೆ:",
      "crop.accept_bid": "ಬಿಡ್ ಒಪ್ಪಿ",
      "crop.reject_bid": "ತಿರಸ್ಕರಿಸಿ",
      "crop.live_bids_title": "ನೇರ ಬಿಡ್‌ಗಳು",
      "crop.min_reserve": "ಕನಿಷ್ಠ ಮೀಸಲು:",
      "crop.grade_short": "ಶ್ರೇಣಿ",

      // Tab 2: Sales, Withdrawals & Proofs
      "sales.verified_total": "ಒಟ್ಟು ಪರಿಶೀಲಿಸಿದ ಮಾರಾಟ",
      "sales.pending_audit": "ನಿರ್ವಾಹಕರ ಪರಿಶೀಲನೆ ಬಾಕಿ",
      "sales.withdrawn_total": "ಒಟ್ಟು ಪಡೆದ ಹಣ",
      "sales.available_withdraw": "ಪಡೆಯಲು ಲಭ್ಯವಿರುವ ಹಣ",
      "sales.withdraw_heading": "ಬೆಳೆ ಮಾರಾಟದ ಹಣ ಪಡೆಯಿರಿ",
      "sales.listen": "🔊 ಕೇಳಿ",
      "sales.zero_fee": "0% ಶುಲ್ಕ ಪಾವತಿ",
      "sales.withdraw_desc": "ಪರಿಶೀಲಿಸಿದ ಬೆಳೆ ಮಾರಾಟದ ಹಣವನ್ನು ನೇರವಾಗಿ ನಿಮ್ಮ UPI ID ಅಥವಾ ಬ್ಯಾಂಕ್ ಖಾತೆಗೆ ಪಡೆಯಿರಿ. (ಲಾಯಲ್ಟಿ ಪಾಯಿಂಟ್‌ಗಳು ಉಪಕರಣ ರಿಯಾಯಿತಿಗೆ ಮಾತ್ರ.)",
      "sales.withdraw_amt_label": "ಪಡೆಯುವ ಮೊತ್ತ (₹) *",
      "sales.withdraw_all": "ಪೂರ್ಣ ಹಣ ಪಡೆಯಿರಿ",
      "sales.payout_method": "ಪಾವತಿ ವಿಧಾನ *",
      "sales.method_upi": "ತಕ್ಷಣದ UPI ವರ್ಗಾವಣೆ",
      "sales.method_bank": "ಬ್ಯಾಂಕ್ ಖಾತೆ (IMPS / NEFT)",
      "sales.upi_label": "UPI ಐಡಿ *",
      "sales.holder_label": "ಖಾತೆದಾರರ ಹೆಸರು *",
      "sales.acc_label": "ಬ್ಯಾಂಕ್ ಖಾತೆ ಸಂಖ್ಯೆ *",
      "sales.ifsc_label": "IFSC ಕೋಡ್ *",
      "sales.withdraw_submit": "ಮೊತ್ತ ಪಡೆಯಿರಿ",
      "sales.withdraw_history": "ಹಣ ಪಡೆದ ಇತಿಹಾಸ",
      "sales.th_ref": "ಉಲ್ಲೇಖ ಸಂಖ್ಯೆ",
      "sales.th_dest": "ಖಾತೆ / UPI",
      "sales.th_amount": "ಮೊತ್ತ",
      "sales.th_status": "ಸ್ಥಿತಿ",
      "sales.th_date": "ದಿನಾಂಕ",
      "sales.no_withdrawals": "ಇನ್ನೂ ಯಾವುದೇ ಹಣ ಪಡೆಯಲಾಗಿಲ್ಲ.",
      "sales.tx_heading": "ಮಾರಾಟ ವಹಿವಾಟುಗಳು ಮತ್ತು ಸ್ವಯಂಚಾಲಿತ ರಶೀದಿಗಳು",
      "sales.deals_all": "ಎಲ್ಲಾ ವಹಿವಾಟುಗಳು",
      "sales.deals_awaiting": "ಒಪ್ಪಲಾಗಿದೆ (ಪುರಾವೆ ಬಾಕಿ)",
      "sales.deals_submitted": "ಪುರಾವೆ ಸಲ್ಲಿಸಲಾಗಿದೆ (ಪರಿಶೀಲನೆ ಬಾಕಿ)",
      "sales.deals_verified": "ಪೂರ್ಣಗೊಂಡಿದೆ ಮತ್ತು ಪರಿಶೀಲಿಸಲಾಗಿದೆ",
      "sales.deals_rejected": "ಪುರಾವೆ ತಿರಸ್ಕರಿಸಲಾಗಿದೆ",
      "sales.export_sales": "ಮಾರಾಟ ವರದಿ (CSV) ಡೌನ್‌ಲೋಡ್",
      "sales.export_withdrawals": "ಪಾವತಿ ವರದಿ (CSV) ಡೌನ್‌ಲೋಡ್",
      "sales.tx_desc": "ನೀವು ಬಿಡ್ ಒಪ್ಪಿಕೊಂಡ ನಂತರ, ಖರೀದಿದಾರರು ಪಾವತಿ ಸ್ಕ್ರೀನ್‌ಶಾಟ್ ಮತ್ತು UTR ಸಂಖ್ಯೆಯನ್ನು ಸಲ್ಲಿಸುತ್ತಾರೆ. ಯಾವುದೇ ವಹಿವಾಟಿನ ಮುದ್ರಿಸಬಹುದಾದ ಬಿಲ್/ರಶೀದಿಯನ್ನು ಪಡೆಯಿರಿ.",
      "sales.th_receipt": "ರಶೀದಿ ಸಂಖ್ಯೆ",
      "sales.th_crop": "ಬೆಳೆ",
      "sales.th_buyer": "ಖರೀದಿದಾರ",
      "sales.th_method": "ವಿಧಾನ",
      "sales.th_utr": "UTR ಸಂಖ್ಯೆ",
      "sales.th_screenshot": "ಸ್ಕ್ರೀನ್‌ಶಾಟ್",
      "sales.th_invoice": "ರಶೀದಿ / PDF",
      "sales.no_deals": "ಹೊಂದಾಣಿಕೆಯಾಗುವ ಮಾರಾಟ ವಹಿವಾಟುಗಳಿಲ್ಲ.",
      "sales.pending": "ಬಾಕಿ ಇದೆ",
      "sales.view_proof": "ಪುರಾವೆ ನೋಡಿ",
      "sales.invoice_pdf": "ರಶೀದಿ / PDF",
      "sales.pill_accepted": "ಒಪ್ಪಲಾಗಿದೆ (ಪುರಾವೆ ಬಾಕಿ):",
      "sales.pill_audit": "ನಿರ್ವಾಹಕರ ಪರಿಶೀಲನೆ ಬಾಕಿ:",
      "sales.pill_completed": "ಪೂರ್ಣಗೊಂಡಿದೆ ಮತ್ತು ಪರಿಶೀಲಿಸಲಾಗಿದೆ:",

      // Tab 3: Market Intelligence
      "intel.heading": "AGMARKNET ನೇರ ಮಾರುಕಟ್ಟೆ ಮಾಹಿತಿ ಮತ್ತು ಬೆಲೆ ಮುನ್ಸೂಚನೆ",
      "intel.sub": "ದಾಖಲಾದ ಬೆಲೆಗಳನ್ನು ಮೋಡ್ ಪ್ರಕಾರ ಪ್ರತ್ಯೇಕಿಸಲಾಗಿದೆ; 5 ಕ್ಕಿಂತ ಕಡಿಮೆ ದಾಖಲೆಗಳಿದ್ದರೆ ಮುನ್ಸೂಚನೆ ನೀಡಲಾಗುವುದಿಲ್ಲ.",
      "intel.mode_label": "ದತ್ತಾಂಶ ಮೋಡ್",
      "intel.mode_auto": "ಸ್ವಯಂ (ಲೈವ್ ಇದ್ದರೆ ಲೈವ್)",
      "intel.mode_live": "ಲೈವ್ AGMARKNET ಮಾತ್ರ",
      "intel.mode_demo": "ಡೆಮೊ ಮಾದರಿ ದತ್ತಾಂಶ",
      "intel.crop_label": "ಬೆಳೆ",
      "intel.state_label": "ರಾಜ್ಯ",
      "intel.all_states": "ಎಲ್ಲಾ ರಾಜ್ಯಗಳು",
      "intel.district_label": "ಜಿಲ್ಲೆ",
      "intel.all_districts": "ಎಲ್ಲಾ ಜಿಲ್ಲೆಗಳು",
      "intel.market_label": "ಮಾರುಕಟ್ಟೆ (ಮಂಡಿ)",
      "intel.all_markets": "ಎಲ್ಲಾ ಮಾರುಕಟ್ಟೆಗಳು",
      "intel.grade_label": "ಶ್ರೇಣಿ",
      "intel.apply_btn": "ಅನ್ವಯಿಸಿ ಮತ್ತು ಮುನ್ಸೂಚನೆ ನೋಡಿ",
      "intel.chart_heading": "ದಾಖಲಾದ ಬೆಲೆ ಇತಿಹಾಸ ಮತ್ತು ML ಅಂದಾಜು",
      "intel.comp_heading": "ವಿವಿಧ ಮಂಡಿಗಳ ಬೆಲೆ ಹೋಲಿಕೆ",
      "intel.records_heading": "ದಾಖಲಾದ ಮಾರುಕಟ್ಟೆ ಬೆಲೆ ವಿವರಗಳು",
      "intel.kpi_modal": "ಇತ್ತೀಚಿನ ಮಾದರಿ (Modal) ಬೆಲೆ",
      "intel.kpi_pred": "ಅಂದಾಜು (+7 ದಿನ / +30 ದಿನ)",
      "intel.kpi_demand": "ಸ್ವತಂತ್ರ ಬೇಡಿಕೆ ವಿಶ್ಲೇಷಣೆ",
      "intel.kpi_best_mandi": "ಅತ್ಯಧಿಕ ಬೆಲೆ ಮಾರುಕಟ್ಟೆ",
      "intel.mode_prefix": "ಮೋಡ್:",
      "intel.source_prefix": "ಮೂಲ:",
      "intel.market_date": "ಮಾರುಕಟ್ಟೆ ದಿನಾಂಕ:",
      "intel.updated": "ನವೀಕರಿಸಿದ ಸಮಯ:",
      "intel.val_acc": "ಮಾದರಿ ನಿಖರತೆ:",
      "intel.conf_unavail": "ಮುನ್ಸೂಚನೆ ವಿಶ್ವಾಸಾರ್ಹತೆ: ಲಭ್ಯವಿಲ್ಲ (ಸಾಕಷ್ಟು ಐತಿಹಾಸಿಕ ದಾಖಲೆಗಳಿಲ್ಲ)",
      "intel.key_factors": "ಪ್ರಮುಖ ಅಂಶಗಳು:",
      "intel.switch_demo": "ಡೆಮೊ ದತ್ತಾಂಶಕ್ಕೆ ಬದಲಾಯಿಸಿ",
      "intel.badge_demo": "ಡೆಮೊ ದತ್ತಾಂಶ",
      "intel.badge_live": "ಲೈವ್ ದತ್ತಾಂಶ • AGMARKNET",
      "intel.th_crop_var": "ಬೆಳೆ / ತಳಿ",
      "intel.th_grade": "ಶ್ರೇಣಿ",
      "intel.th_mandi": "ಮಾರುಕಟ್ಟೆ (ಮಂಡಿ)",
      "intel.th_dist_state": "ಜಿಲ್ಲೆ / ರಾಜ್ಯ",
      "intel.th_minmax": "ಕನಿಷ್ಠ–ಗರಿಷ್ಠ (₹/ಕ್ವಿಂಟಾಲ್)",
      "intel.th_modal": "ಮಾದರಿ ದರ",
      "intel.th_arrivals": "ಆವಕ (Arrivals)",
      "intel.th_date_src": "ದಿನಾಂಕ ಮತ್ತು ಮೂಲ",
      "intel.not_reported": "ವರದಿಯಾಗಿಲ್ಲ",

      // Tab 4: AI Assistant
      "ai.heading": "AI-KrishiSeva ಬಹುಭಾಷಾ AI ಮತ್ತು ಧ್ವನಿ ಸಹಾಯಕ",
      "ai.sub": "22 ಭಾರತೀಯ ಭಾಷೆಗಳ ಬೆಂಬಲದೊಂದಿಗೆ ಕನ್ನಡ, ಇಂಗ್ಲಿಷ್ ಮತ್ತು ಹಿಂದಿ ನೇರ ಸಂವಾದ ಲಭ್ಯ.",
      "ai.voice_reply": "ಧ್ವನಿ ಉತ್ತರ",
      "ai.q1": "ಅರಸೀಕೆರೆ ಕೊಬ್ಬರಿ ಬೆಲೆ?",
      "ai.q2": "ಹೆಚ್ಚು ಕೊಬ್ಬರಿ ಬೆಲೆ ಮಂಡಿ?",
      "ai.q3": "ಮುಂದಿನ ವಾರ ಕೊಬ್ಬರಿ?",
      "ai.q4": "ಅರಸೀಕೆರೆ ಮತ್ತು ತಿಪಟೂರು ಹೋಲಿಸಿ",
      "ai.q5": "ಮುಂದಿನ ವಾರ ರಾಗಿ ಬೆಲೆ?",
      "ai.q6": "ಬಿಡ್ ಸಲಹೆ",
      "ai.input_ph": "ಬೆಲೆ, ಬಿಡ್, ಮಂಡಿ ಅಥವಾ ಬಹುಮಾನಗಳ ಬಗ್ಗೆ ಕೇಳಿ...",
      "ai.voice_mic": "ಧ್ವನಿ ಮೈಕ್",
      "ai.stop_speak": "ಧ್ವನಿ ನಿಲ್ಲಿಸಿ",
      "ai.send": "ಕಳುಹಿಸಿ",

      // Tab 5: Profitability Analyzer
      "prof.badge": "AI ರೈತರ ಲಾಭಾಂಶ ವಿಶ್ಲೇಷಕ",
      "prof.heading": "ಸಾಂಪ್ರದಾಯಿಕ ಮಂಡಿ vs ನೇರ ಖರೀದಿದಾರ ನಿವ್ವಳ ಲಾಭ ಹೋಲಿಕೆ",
      "prof.sub": "ಸಕ್ರಿಯ ಬೆಳೆ ಪಟ್ಟಿಯನ್ನು ಸಂಪರ್ಕಿಸಿ ಅಥವಾ ಅಂದಾಜು ಮಂಡಿ ಮತ್ತು ಖರ್ಚು ವಿವರಗಳನ್ನು ನಮೂದಿಸಿ ನಿವ್ವಳ ಆದಾಯ ನೋಡಿ.",
      "prof.listen": "🔊 ಲಾಭಾಂಶ ಸಾರಾಂಶ ಕೇಳಿ",
      "prof.autofill_label": "ನನ್ನ ಬೆಳೆ ಪಟ್ಟಿಯಿಂದ ಸ್ವಯಂಚಾಲಿತವಾಗಿ ತುಂಬಿ (ನೈಜ ದತ್ತಾಂಶ)",
      "prof.manual_opt": "-- ಕೈಯಾರೆ ಮೌಲ್ಯಗಳನ್ನು ನಮೂದಿಸಿ --",
      "prof.load_btn": "ಲೋಡ್ ಮಾಡಿ",
      "prof.crop_label": "ಬೆಳೆ ಹೆಸರು *",
      "prof.qty_label": "ಪ್ರಮಾಣ (ಕ್ವಿಂಟಾಲ್) *",
      "prof.mandi_price": "ನಿರೀಕ್ಷಿತ ಮಂಡಿ ಬೆಲೆ (₹/ಕ್ವಿಂಟಾಲ್) *",
      "prof.estimated": "(ಅಂದಾಜು)",
      "prof.direct_bid": "ಅತ್ಯಧಿಕ ನೇರ ಖರೀದಿದಾರ ಬಿಡ್ (₹/ಕ್ವಿಂಟಾಲ್) *",
      "prof.transport": "ಮಂಡಿ ಸಾಗಣೆ ವೆಚ್ಚ (₹)",
      "prof.loading": "ಲೋಡಿಂಗ್ ಮತ್ತು ಅನ್‌ಲೋಡಿಂಗ್ ವೆಚ್ಚ (₹)",
      "prof.other": "ಇತರೆ ಮಂಡಿ ಮಾರಾಟ ವೆಚ್ಚಗಳು (₹)",
      "prof.commission": "ಮಂಡಿ ಕಮಿಷನ್ / ಮಧ್ಯವರ್ತಿ ಶುಲ್ಕ (₹)",
      "prof.direct_exp": "ನೇರ ಮಾರಾಟ ವೆಚ್ಚ (₹)",
      "prof.direct_exp_hint": "(ಉದಾ., ಪ್ಯಾಕಿಂಗ್ ವೆಚ್ಚ; ಪ್ಲಾಟ್‌ಫಾರ್ಮ್ ಶುಲ್ಕ ₹0)",
      "prof.calc_btn": "ನಿವ್ವಳ ಲಾಭವನ್ನು ಲೆಕ್ಕಹಾಕಿ",
      "prof.result_heading": "ಮುಖಾಮುಖಿ ನಿವ್ವಳ ಗಳಿಕೆ ಹೋಲಿಕೆ",
      "prof.trad_net": "ಸಾಂಪ್ರದಾಯಿಕ ಮಂಡಿ ನಿವ್ವಳ ಆದಾಯ",
      "prof.direct_net": "ನೇರ ಖರೀದಿದಾರ ನಿವ್ವಳ ಆದಾಯ",
      "prof.add_profit": "ಹೆಚ್ಚುವರಿ ರೈತ ಲಾಭ",
      "prof.improvement": "ಲಾಭದ ಹೆಚ್ಚಳ",

      // Tab 6: Equipment & Rewards
      "eq.banner": "ವಿಶೇಷ ಕೃಷಿ ಉಪಕರಣ ರಿಯಾಯಿತಿ + ಲಾಯಲ್ಟಿ ಪಾಯಿಂಟ್‌ಗಳು: ಪರಿಶೀಲಿಸಿದ ರೈತರಿಗೆ ಬೀಜಗಳು, ರಸಗೊಬ್ಬರಗಳು ಮತ್ತು ಯಂತ್ರೋಪಕರಣಗಳ ಮೇಲೆ ಕಂಪನಿ ಪ್ರಾಯೋಜಿತ + ವಿಶೇಷ ಸದಸ್ಯ ರಿಯಾಯಿತಿ ಮತ್ತು ಲಾಯಲ್ಟಿ ಪಾಯಿಂಟ್ ಉಳಿತಾಯ ಸಿಗುತ್ತದೆ.",
      "eq.heading": "ಕೃಷಿ ಉಪಕರಣ ಮಾರುಕಟ್ಟೆ (ವಿಶೇಷ ಕೊಡುಗೆಗಳು)",
      "eq.search_ph": "ಬೀಜಗಳು, ಉಪಕರಣಗಳನ್ನು ಹುಡುಕಿ...",
      "eq.cat_all": "ಎಲ್ಲಾ ವರ್ಗಗಳು",
      "eq.cat_seeds": "ಬೀಜಗಳು",
      "eq.cat_fert": "ರಸಗೊಬ್ಬರಗಳು",
      "eq.cat_tools": "ಕೃಷಿ ಉಪಕರಣಗಳು ಮತ್ತು ಯಂತ್ರಗಳು",
      "eq.filter_btn": "ಫಿಲ್ಟರ್",
      "eq.orders_heading": "ನನ್ನ ಉಪಕರಣ ಆರ್ಡರ್‌ಗಳು ಮತ್ತು ಉಳಿತಾಯ",
      "eq.export_csv": "CSV ಡೌನ್‌ಲೋಡ್",
      "eq.th_item": "ವಸ್ತು",
      "eq.th_qty": "ಪ್ರಮಾಣ",
      "eq.th_paid": "ಪಾವತಿಸಿದ ಮೊತ್ತ",
      "eq.th_saved": "ಉಳಿತಾಯ",
      "eq.th_invoice": "ರಶೀದಿ",
      "eq.ledger_heading": "ನನ್ನ ಲಾಯಲ್ಟಿ ಪಾಯಿಂಟ್‌ಗಳ ಖಾತೆ",
      "eq.pts_unit": "ಪಾಯಿಂಟ್‌ಗಳು",
      "eq.th_pts": "ಪಾಯಿಂಟ್‌ಗಳು",
      "eq.th_reason": "ಕಾರಣ",
      "eq.no_orders": "ಇನ್ನೂ ಯಾವುದೇ ಉಪಕರಣ ಆರ್ಡರ್‌ಗಳಿಲ್ಲ.",
      "eq.none_found": "ಹೊಂದಾಣಿಕೆಯಾಗುವ ಕೃಷಿ ಉಪಕರಣಗಳು ಕಂಡುಬಂದಿಲ್ಲ.",
      "eq.order_btn": "ವಿಶೇಷ ರಿಯಾಯಿತಿಯೊಂದಿಗೆ ಆರ್ಡರ್ ಮಾಡಿ",
      "eq.redeem_upto": "{pts} ಪಾಯಿಂಟ್‌ಗಳವರೆಗೆ ಬಳಸಬಹುದು",
      "eq.modal_title": "ಉಪಕರಣ ಆರ್ಡರ್ ಮಾಡಿ",
      "eq.modal_qty": "ಪ್ರಮಾಣ",
      "eq.modal_pts": "ಲಾಯಲ್ಟಿ ಪಾಯಿಂಟ್ ಬಳಸಿ",
      "eq.modal_avail": "ಲಭ್ಯವಿರುವುದು:",
      "eq.cancel": "ರದ್ದುಮಾಡಿ",
      "eq.confirm": "ಆರ್ಡರ್ ದೃಢೀಕರಿಸಿ",

      // Modals
      "modal.inspect_bids": "ನೇರ ಬಿಡ್‌ಗಳನ್ನು ಪರಿಶೀಲಿಸಿ",
      "modal.close": "ಮುಚ್ಚಿ",
      "modal.screenshot_title": "ಖರೀದಿದಾರರ ಪಾವತಿ ಸ್ಕ್ರೀನ್‌ಶಾಟ್",
      "modal.notifications": "ನನ್ನ ಸೂಚನೆಗಳು",
      "modal.mark_read": "ಎಲ್ಲಾ ಓದಿದಂತೆ ಗುರುತಿಸಿ",
      "modal.no_notifications": "ಇನ್ನೂ ಯಾವುದೇ ಸೂಚನೆಗಳಿಲ್ಲ.",
      "modal.all_read_toast": "ಎಲ್ಲಾ ಸೂಚನೆಗಳನ್ನು ಓದಿದಂತೆ ಗುರುತಿಸಲಾಗಿದೆ.",

      // Footer & Policies
      "footer.pill": "ನೇರ ಕೃಷಿ ಮಾರುಕಟ್ಟೆ",
      "footer.tagline": "\"ರೈತರ ಸಬಲೀಕರಣ, ಮಾರುಕಟ್ಟೆಗಳ ಸಂಪರ್ಕ, ಒಟ್ಟಾಗಿ ಅಭಿವೃದ್ಧಿ.\"",
      "footer.desc": "AI-KrishiSeva ರೈತರು ಮತ್ತು ಖರೀದಿದಾರರನ್ನು ಸಂಪರ್ಕಿಸುವ, ಕೃಷಿ ಮಾರುಕಟ್ಟೆ ಬೆಲೆ ಮಾಹಿತಿಯನ್ನು ಒದಗಿಸುವ, ಆನ್‌ಲೈನ್ ಬೆಳೆ ವ್ಯಾಪಾರವನ್ನು ಬೆಂಬಲಿಸುವ ಮತ್ತು AI-ಆಧಾರಿತ ಮಾರುಕಟ್ಟೆ ಒಳನೋಟಗಳನ್ನು ನೀಡುವ ಬುದ್ಧಿವಂತ ಕೃಷಿ ಮಾರುಕಟ್ಟೆಯಾಗಿದೆ.",
      "footer.gov_heading": "ಸರ್ಕಾರಿ ಜಾಲತಾಣಗಳು",
      "footer.gov_dmi": "ಮಾರುಕಟ್ಟೆ ಮತ್ತು ತಪಾಸಣೆ ನಿರ್ದೇಶನಾಲಯ (DMI)",
      "footer.gov_moafw": "ಕೃಷಿ ಮತ್ತು ರೈತರ ಕಲ್ಯಾಣ ಸಚಿವಾಲಯ",
      "footer.gov_agmarknet": "ಅಗ್ಮಾರ್ಕ್‌ನೆಟ್ (AGMARKNET)",
      "footer.gov_enam": "ರಾಷ್ಟ್ರೀಯ ಕೃಷಿ ಮಾರುಕಟ್ಟೆ (e-NAM)",
      "footer.gov_datagov": "ಸರ್ಕಾರಿ ಮುಕ್ತ ದತ್ತಾಂಶ ವೇದಿಕೆ (data.gov.in)",
      "footer.gov_karnataka": "ಕರ್ನಾಟಕ ಕೃಷಿ ಇಲಾಖೆ (ರೈತ ಮಿತ್ರ)",
      "footer.quick_heading": "ತ್ವರಿತ ಲಿಂಕ್‌ಗಳು",
      "footer.link_home": "ಮುಖಪುಟ",
      "footer.link_about": "ನಮ್ಮ ಬಗ್ಗೆ",
      "footer.link_farmer_dash": "ರೈತರ ಡ್ಯಾಶ್‌ಬೋರ್ಡ್",
      "footer.link_marketplace": "ಬೆಳೆ ಮಾರುಕಟ್ಟೆ",
      "footer.link_intel": "ಮಾರುಕಟ್ಟೆ ಬೆಲೆ ಮಾಹಿತಿ",
      "footer.link_ai": "AI ಕೃಷಿ ಸಹಾಯಕ",
      "footer.link_farmer_portal": "ರೈತರ ಪೋರ್ಟಲ್",
      "footer.link_buyer_portal": "ಖರೀದಿದಾರರ ಪೋರ್ಟಲ್",
      "footer.link_apidocs": "API ಮತ್ತು ವ್ಯವಸ್ಥೆಯ ಮಾಹಿತಿ",
      "footer.link_contact": "ನಮ್ಮನ್ನು ಸಂಪರ್ಕಿಸಿ",
      "footer.contact_heading": "ಸಂಪರ್ಕಿಸಿ",
      "footer.email_label": "ಇಮೇಲ್",
      "footer.phone_label": "ದೂರವಾಣಿ (ಸಹಾಯವಾಣಿ)",
      "footer.email_btn": "ಇಮೇಲ್ ಮೂಲಕ ಸಂಪರ್ಕಿಸಿ",
      "footer.connect": "ನಮ್ಮೊಂದಿಗೆ ಸಂಪರ್ಕದಲ್ಲಿರಿ",
      "footer.copy": "© 2026 AI-KrishiSeva. ಎಲ್ಲಾ ಹಕ್ಕುಗಳನ್ನು ಕಾಯ್ದಿರಿಸಲಾಗಿದೆ.",
      "footer.privacy": "ಗೌಪ್ಯತಾ ನೀತಿ",
      "footer.terms": "ನಿಯಮಗಳು ಮತ್ತು ಷರತ್ತುಗಳು",
      "footer.disclaimer": "ಹಕ್ಕು ನಿರಾಕರಣೆ",
      "footer.back_top": "ಮೇಲಕ್ಕೆ ಹೋಗಿ",
      "footer.modal_title": "ಪ್ಲಾಟ್‌ಫಾರ್ಮ್ ನೀತಿ",

      // Toasts / Feedback
      "toast.speaker_stopped": "ಧ್ವನಿ ನಿಲ್ಲಿಸಲಾಗಿದೆ.",
      "toast.bid_accepted": "ಬಿಡ್ ಒಪ್ಪಿಕೊಳ್ಳಲಾಗಿದೆ! ಪಾವತಿ ಸ್ಕ್ರೀನ್‌ಶಾಟ್ ಮತ್ತು UTR ಸಲ್ಲಿಸಲು ಖರೀದಿದಾರರಿಗೆ ಸೂಚಿಸಲಾಗಿದೆ.",
      "toast.bid_rejected": "ಬಿಡ್ ತಿರಸ್ಕರಿಸಲಾಗಿದೆ.",
      "toast.listed_crop": "{crop} ಪಟ್ಟಿ ಮಾಡಲಾಗಿದೆ! +{pts} ಲಾಯಲ್ಟಿ ಪಾಯಿಂಟ್‌ಗಳು ಲಭಿಸಿವೆ.",
    },
  };

  function getSiteLang() {
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      if (saved === "kn" || saved === "en") return saved;
    } catch (e) {}
    const def = document.body?.dataset?.defaultLang;
    return def === "kn" ? "kn" : "en";
  }

  function t(key, params = null) {
    const lang = getSiteLang();
    let str = (DICT[lang] && DICT[lang][key]) || DICT.en[key] || key;
    if (params && typeof params === "object") {
      Object.entries(params).forEach(([k, v]) => {
        str = str.replaceAll(`{${k}}`, String(v ?? ""));
      });
    }
    return str;
  }

  function tCrop(cropName) {
    if (getSiteLang() !== "kn") return cropName || "";
    const raw = String(cropName || "").trim();
    if (CROP_KN[raw]) return CROP_KN[raw];
    const matchKey = Object.keys(CROP_KN).find((k) => k.toLowerCase() === raw.toLowerCase());
    return matchKey ? CROP_KN[matchKey] : raw;
  }

  function tCategory(catName) {
    if (getSiteLang() !== "kn") return catName || "";
    const raw = String(catName || "").trim();
    return CATEGORY_KN[raw.toUpperCase()] || raw;
  }

  function tUnit(unit) {
    if (getSiteLang() !== "kn") return unit || "";
    return UNIT_KN[unit] || unit || "";
  }

  function tStatus(status) {
    if (getSiteLang() !== "kn") return String(status || "").replace("_", " ").toUpperCase();
    const key = String(status || "").trim().toLowerCase();
    return STATUS_KN[key] || key.toUpperCase();
  }

  function tDemand(label) {
    if (getSiteLang() !== "kn") return label || "";
    return DEMAND_KN[label] || label || "";
  }

  function tError(msg) {
    const text = String(msg || "");
    if (getSiteLang() !== "kn") return text;
    if (/10-digit mobile/i.test(text)) return t("auth.val_mobile");
    if (/12-digit aadhaar/i.test(text)) return t("auth.val_aadhaar");
    if (/expired otp|invalid otp/i.test(text)) return "ಅಮಾನ್ಯ ಅಥವಾ ಅವಧಿ ಮೀರಿದ ಓಟಿಪಿ. ದಯವಿಟ್ಟು ಹೊಸ ಓಟಿಪಿ ಪಡೆಯಿರಿ.";
    if (/insufficient.*balance|available balance/i.test(text)) return "ಪಡೆಯಲು ಸಾಕಷ್ಟು ಪರಿಶೀಲಿಸಿದ ಬ್ಯಾಲೆನ್ಸ್ ಇಲ್ಲ.";
    if (/too many|rate limit/i.test(text)) return "ಹಲವು ಪ್ರಯತ್ನಗಳಾಗಿವೆ. ದಯವಿಟ್ಟು ಸ್ವಲ್ಪ ಸಮಯದ ನಂತರ ಪ್ರಯತ್ನಿಸಿ.";
    if (/already registered/i.test(text)) return "ಈ ಮೊಬೈಲ್ ಸಂಖ್ಯೆ ಈಗಾಗಲೇ ನೋಂದಾಯಿತವಾಗಿದೆ. ದಯವಿಟ್ಟು ಲಾಗಿನ್ ಆಗಿ.";
    if (/not registered|no farmer account|no buyer account/i.test(text)) return "ಖಾತೆ ಕಂಡುಬಂದಿಲ್ಲ. ದಯವಿಟ್ಟು ಮೊದಲು ನೋಂದಣಿ ಮಾಡಿ.";
    return text;
  }

  function applyPageTranslations() {
    const lang = getSiteLang();
    document.documentElement.lang = lang === "kn" ? "kn" : "en";
    document.body.classList.toggle("lang-kn", lang === "kn");

    const switcher = document.getElementById("siteLangSelect");
    if (switcher && switcher.value !== lang) {
      switcher.value = lang;
    }

    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const key = el.getAttribute("data-i18n");
      if (key) {
        const val = t(key);
        if (val) el.textContent = val;
      }
    });

    document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
      const key = el.getAttribute("data-i18n-placeholder");
      if (key) el.setAttribute("placeholder", t(key));
    });

    document.querySelectorAll("[data-i18n-aria]").forEach((el) => {
      const key = el.getAttribute("data-i18n-aria");
      if (key) el.setAttribute("aria-label", t(key));
    });

    document.querySelectorAll("[data-i18n-prompt]").forEach((el) => {
      const key = el.getAttribute("data-i18n-prompt");
      if (key) {
        const txt = t(key);
        el.textContent = txt;
        if (el.hasAttribute("data-ai-prompt-farmerAi")) {
          el.setAttribute("data-ai-prompt-farmerAi", lang === "kn" ? (el.getAttribute("data-kn-prompt") || txt) : (el.getAttribute("data-en-prompt") || txt));
        }
      }
    });
  }

  function setSiteLang(nextLang, syncVoice = true) {
    const norm = nextLang === "kn" ? "kn" : "en";
    try {
      localStorage.setItem(STORAGE_KEY, norm);
    } catch (e) {}

    if (syncVoice) {
      ["voiceBarLang", "farmerAiLang", "authHelpLang", "prefLang"].forEach((id) => {
        const el = document.getElementById(id);
        if (el && (el.value === "en" || el.value === "kn")) {
          el.value = norm;
        }
      });
    }

    applyPageTranslations();
    window.dispatchEvent(new CustomEvent("krishiLangChange", { detail: { lang: norm } }));
  }

  function initPageI18n() {
    const initial = getSiteLang();
    const switcher = document.getElementById("siteLangSelect");
    if (switcher) {
      switcher.value = initial;
      switcher.addEventListener("change", () => setSiteLang(switcher.value, true));
    }
    ["voiceBarLang", "farmerAiLang", "authHelpLang"].forEach((id) => {
      const el = document.getElementById(id);
      if (el) {
        if (initial === "kn" && el.value === "en") {
          el.value = "kn";
        }
        el.addEventListener("change", () => {
          if (el.value === "kn" || el.value === "en") {
            setSiteLang(el.value, true);
          }
        });
      }
    });
    applyPageTranslations();
  }

  window.KrishiI18n = {
    getSiteLang,
    setSiteLang,
    t,
    tCrop,
    tCategory,
    tUnit,
    tStatus,
    tDemand,
    tError,
    applyPageTranslations,
    initPageI18n,
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initPageI18n);
  } else {
    initPageI18n();
  }
})();
