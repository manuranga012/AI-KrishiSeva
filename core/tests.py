"""
Comprehensive integration & unit test suite for AgriConnect AI.
Verifies Aadhaar KYC auth, role-separated portals, live bidding,
post-bid Payment Screenshot + UTR verification, wallet, rewards,
equipment discounts, ML forecasting, and multilingual AI.
"""

from io import BytesIO
from pathlib import Path
from unittest.mock import patch
import urllib.error
from django.conf import settings
from django.core.management import call_command
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from PIL import Image

from core.models import AdminAuditLog, Bid, CropCategory, CropListing, CropSubcategory, EquipmentItem, MarketPriceRecord, MarketSyncLog, Notification, Transaction, User
from core.realtime import event_bus
from core.services import award_points, serialize_listing
from ai_ml.market_sync import sync_market_prices


def _make_test_image(name="proof.png") -> SimpleUploadedFile:
    buf = BytesIO()
    img = Image.new("RGB", (120, 80), color=(34, 197, 94))
    img.save(buf, format="PNG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/png")


class AgriConnectEndToEndTests(TestCase):
    def setUp(self):
        self.admin_user = User.objects.create_user(
            username="admin_test",
            password="StrongAdminPassword1!",
            role=User.Role.ADMIN,
            full_name="Test Admin",
        )
        self.equip = EquipmentItem.objects.create(
            name="Hybrid Seeds",
            category=EquipmentItem.Category.SEEDS,
            price=1000,
            sponsor_name="SeedCo",
            sponsor_discount_pct=20,
            max_points_redeemable=150,
            stock=10,
        )
        MarketPriceRecord.objects.create(
            crop_name="Tomato",
            mandi_name="Shivamogga APMC",
            state="Karnataka",
            min_price=2100,
            max_price=2500,
            modal_price=2350,
            price_date="2026-11-25",
        )

    def _register_otp_user(self, client: Client, role: str, mobile: str, aadhaar: str, full_name: str):
        req_resp = client.post(
            "/api/auth/request-otp/",
            data={
                "role": role,
                "mode": "register",
                "mobile": mobile,
                "aadhaar_number": aadhaar,
            },
            content_type="application/json",
        )
        self.assertEqual(req_resp.status_code, 200, req_resp.content)
        otp = req_resp.json()["sandbox_otp"]
        ver_resp = client.post(
            "/api/auth/verify-otp/",
            data={
                "role": role,
                "mode": "register",
                "mobile": mobile,
                "aadhaar_number": aadhaar,
                "otp": otp,
                "full_name": full_name,
                "location": "Shivamogga",
            },
            content_type="application/json",
        )
        self.assertEqual(ver_resp.status_code, 201, ver_resp.content)
        return ver_resp.json()

    def test_aadhaar_validation_and_role_isolation(self):
        c = Client()
        # Rejects invalid Aadhaar (too short / repeated digits / starts with 1)
        for bad_aadhaar in ("12345", "222222222222", "123456789012"):
            r = c.post(
                "/api/auth/request-otp/",
                data={"role": "farmer", "mode": "register", "mobile": "9876543299", "aadhaar_number": bad_aadhaar},
                content_type="application/json",
            )
            self.assertEqual(r.status_code, 400)

        # Separate pages render properly
        self.assertEqual(c.get("/login/farmer/").status_code, 200)
        self.assertEqual(c.get("/login/buyer/").status_code, 200)
        self.assertEqual(c.get("/login/admin/").status_code, 200)

        # Register farmer -> cannot access buyer or admin dashboards
        self._register_otp_user(c, "farmer", "9876543211", "234567890123", "Kisan Test")
        self.assertEqual(c.get("/farmer/dashboard/").status_code, 200)
        self.assertEqual(c.get("/buyer/dashboard/").status_code, 302)
        self.assertEqual(c.get("/admin/dashboard/").status_code, 302)

    def test_full_judge_demo_flow_with_utr_and_screenshot(self):
        farmer_c = Client()
        buyer1_c = Client()
        buyer2_c = Client()
        admin_c = Client()

        # 1. Free Farmer Registration (+100 pts)
        f_auth = self._register_otp_user(farmer_c, "farmer", "9876540001", "234567890123", "Ramesh Farmer")
        self.assertEqual(f_auth["user"]["reward_points"], 100)
        self.assertEqual(f_auth["user"]["masked_aadhaar"], "XXXX-XXXX-0123")

        # 2. Farmer lists Tomato (+25 pts)
        listing_resp = farmer_c.post(
            "/api/listings/",
            data={
                "crop_name": "Tomato",
                "category": "Vegetables",
                "quantity": "10",
                "unit": "Quintal",
                "quality_grade": "A",
                "min_price": "20000",
                "location": "Shivamogga",
                "photo": _make_test_image("tomato.png"),
            },
        )
        self.assertEqual(listing_resp.status_code, 201, listing_resp.content)
        listing_id = listing_resp.json()["listing"]["id"]
        self.assertEqual(listing_resp.json()["points_awarded"], 25)

        # 3. Two Buyers register with Aadhaar + OTP & place competing bids
        self._register_otp_user(buyer1_c, "buyer", "9845000001", "345678901234", "Buyer One")
        self._register_otp_user(buyer2_c, "buyer", "9845000002", "456789012345", "Buyer Two")

        b1 = buyer1_c.post(f"/api/listings/{listing_id}/bid/", data={"amount": 21000}, content_type="application/json")
        self.assertEqual(b1.status_code, 201)

        # Lower bid must fail
        low = buyer2_c.post(f"/api/listings/{listing_id}/bid/", data={"amount": 20500}, content_type="application/json")
        self.assertEqual(low.status_code, 400)

        # Higher bid succeeds
        b2 = buyer2_c.post(f"/api/listings/{listing_id}/bid/", data={"amount": 23500}, content_type="application/json")
        self.assertEqual(b2.status_code, 201)
        winning_bid_id = b2.json()["bid"]["id"]

        # 4. Farmer accepts best bid -> creates Transaction awaiting_proof
        acc = farmer_c.post(f"/api/bids/{winning_bid_id}/accept/")
        self.assertEqual(acc.status_code, 200, acc.content)
        tx_id = acc.json()["transaction"]["id"]
        self.assertEqual(acc.json()["transaction"]["verification_status"], "awaiting_proof")

        # 5. Winning Buyer submits Payment Screenshot + UTR number
        # Missing screenshot fails
        bad_proof = buyer2_c.post(
            f"/api/transactions/{tx_id}/submit-proof/",
            data={"utr_number": "UTR20261130001", "payment_method": "upi"},
        )
        self.assertEqual(bad_proof.status_code, 400)

        good_proof = buyer2_c.post(
            f"/api/transactions/{tx_id}/submit-proof/",
            data={
                "utr_number": "UTR20261130001",
                "payment_method": "upi",
                "payment_screenshot": _make_test_image("upi_receipt.png"),
            },
        )
        self.assertEqual(good_proof.status_code, 200, good_proof.content)
        self.assertEqual(good_proof.json()["transaction"]["verification_status"], "proof_submitted")
        self.assertEqual(good_proof.json()["transaction"]["utr_number"], "UTR20261130001")

        # 6. Admin logs in via separate Admin endpoint & verifies UTR + Screenshot
        adm_login = admin_c.post(
            "/api/auth/admin-login/",
            data={"username": "admin_test", "password": "StrongAdminPassword1!"},
            content_type="application/json",
        )
        self.assertEqual(adm_login.status_code, 200)

        verify_resp = admin_c.post(
            f"/api/transactions/{tx_id}/verify/",
            data={"decision": "verify", "notes": "UTR matched"},
            content_type="application/json",
        )
        self.assertEqual(verify_resp.status_code, 200, verify_resp.content)
        self.assertEqual(verify_resp.json()["transaction"]["verification_status"], "verified")

        # Check Farmer loyalty points: 100 (reg) + 25 (listing) + 150 (sale) = 275
        rew_resp = farmer_c.get("/api/rewards/")
        self.assertEqual(rew_resp.json()["balance"], 275)

        # 6b. Farmer Earnings & Withdraw Amount
        earn_resp = farmer_c.get("/api/farmer/earnings/")
        self.assertEqual(earn_resp.status_code, 200)
        self.assertEqual(earn_resp.json()["available_balance"], 23500.0)

        # Cannot withdraw more than available earnings
        over_wd = farmer_c.post(
            "/api/farmer/withdraw/",
            data={"amount": 30000, "payout_method": "upi", "upi_id": "ramesh@upi"},
            content_type="application/json",
        )
        self.assertEqual(over_wd.status_code, 400)

        # Valid UPI withdrawal succeeds
        wd1 = farmer_c.post(
            "/api/farmer/withdraw/",
            data={"amount": 10000, "payout_method": "upi", "upi_id": "ramesh@upi"},
            content_type="application/json",
        )
        self.assertEqual(wd1.status_code, 201, wd1.content)
        self.assertEqual(wd1.json()["available_balance"], 13500.0)

        # Valid Bank Transfer withdrawal masks account number
        wd2 = farmer_c.post(
            "/api/farmer/withdraw/",
            data={
                "amount": 3500,
                "payout_method": "bank_transfer",
                "account_holder": "Ramesh Farmer",
                "account_number": "123456789012",
                "ifsc_code": "SBIN0001234",
            },
            content_type="application/json",
        )
        self.assertEqual(wd2.status_code, 201, wd2.content)
        self.assertEqual(wd2.json()["available_balance"], 10000.0)
        self.assertEqual(wd2.json()["withdrawal"]["destination_label"], "Bank A/C XXXX9012")

        # 7. Farmer redeems points in Equipment Marketplace with sponsor + exclusive member discounts
        eq_resp = farmer_c.post(
            "/api/equipment/order/",
            data={"item_id": self.equip.id, "quantity": 1, "points_to_redeem": 150},
            content_type="application/json",
        )
        self.assertEqual(eq_resp.status_code, 201, eq_resp.content)
        # Price 1000 - 20% sponsor (200) - 150 pts = 650
        self.assertEqual(eq_resp.json()["order"]["final_payable"], 650.0)
        self.assertEqual(eq_resp.json()["order"]["remaining_points"], 125)

        # Admin adds exclusive 10% member discount -> combined 30% off + filtering works
        upd_eq = admin_c.patch(
            f"/api/equipment/{self.equip.id}/",
            data={"member_discount_pct": 10, "stock": 20},
            content_type="application/json",
        )
        self.assertEqual(upd_eq.status_code, 200)
        eq_list = farmer_c.get("/api/equipment/?category=seeds&q=Hybrid").json()["items"]
        self.assertEqual(eq_list[0]["total_exclusive_discount_pct"], 30)
        self.assertEqual(eq_list[0]["discounted_price"], 700.0)
        eq_orders = farmer_c.get("/api/equipment/orders/").json()["orders"]
        self.assertEqual(len(eq_orders), 1)

        # 8. Buyer demos Prepaid Wallet top-up
        topup_resp = buyer1_c.post(
            "/api/wallet/topup/",
            data={"amount": 10000},
            content_type="application/json",
        )
        self.assertEqual(topup_resp.status_code, 201)
        self.assertEqual(topup_resp.json()["balance"], 10000.0)

        # 9. Market Intelligence ML (Price + Demand Forecasting + Recommendations) & Multilingual AI
        for d_off in range(1, 7):
            MarketPriceRecord.objects.create(
                crop_name="Tomato",
                variety=f"V{d_off}",
                mandi_name="Shivamogga APMC",
                state="Karnataka",
                min_price=2100 + d_off * 15,
                max_price=2500 + d_off * 15,
                modal_price=2320 + d_off * 20,
                price_date=f"2026-11-{15 + d_off:02d}",
            )
        intel = farmer_c.get("/api/market/intelligence/?crop=Tomato&grade=A")
        self.assertEqual(intel.status_code, 200)
        intel_data = intel.json()
        self.assertGreater(intel_data["predicted_modal_price"], 0)
        self.assertIn("demand_score", intel_data["demand_forecast"])
        self.assertGreater(intel_data["demand_forecast"]["forecasted_7d_demand_tonnes"], 0)
        self.assertEqual(len(intel_data["forward_outlook"]), 3)
        self.assertTrue(len(intel_data["recommendations"]["timing_action"]) > 5)
        self.assertGreater(len(intel_data["recommendations"]["top_demand_crops"]), 0)

        for lang in ("en", "hi", "kn"):
            df_chat = farmer_c.post(
                "/api/ai/chat/",
                data={"message": "What is Tomato demand forecast?", "language": lang},
                content_type="application/json",
            )
            self.assertEqual(df_chat.status_code, 200)
            self.assertEqual(df_chat.json()["intent"], "demand_forecast")

        langs = farmer_c.get("/api/ai/languages/")
        self.assertEqual(langs.json()["total_languages"], 23)  # 22 Scheduled Indian Languages + English

        for lang in ("en", "hi", "kn"):
            chat = farmer_c.post(
                "/api/ai/chat/",
                data={"message": "What is Tomato price?", "language": lang},
                content_type="application/json",
            )
            self.assertEqual(chat.status_code, 200)
            self.assertTrue(len(chat.json()["reply"]) > 10)

            summary = farmer_c.post(
                "/api/ai/chat/",
                data={"message": "", "language": lang, "action": "dashboard_summary"},
                content_type="application/json",
            )
            self.assertEqual(summary.status_code, 200)
            self.assertEqual(summary.json()["intent"], "dashboard_summary")
            self.assertIn("10000", summary.json()["reply"])

        # 10. Voice-first crop form auto-fill (EN/HI/KN) & voice tab navigation
        v_en = farmer_c.post(
            "/api/ai/chat/",
            data={"message": "Sell 10 quintal tomato for 22000", "language": "en"},
            content_type="application/json",
        )
        self.assertEqual(v_en.status_code, 200)
        self.assertEqual(v_en.json()["ui_action"]["type"], "fill_listing")
        self.assertEqual(v_en.json()["ui_action"]["fields"]["crop_name"], "Tomato")
        self.assertEqual(v_en.json()["ui_action"]["fields"]["quantity"], 10.0)
        self.assertEqual(v_en.json()["ui_action"]["fields"]["min_price"], 22000.0)

        v_hi = farmer_c.post(
            "/api/ai/chat/",
            data={"message": "10 क्विंटल प्याज 28000 में बेचो", "language": "hi"},
            content_type="application/json",
        )
        self.assertEqual(v_hi.json()["ui_action"]["fields"]["crop_name"], "Onion")

        v_kn = farmer_c.post(
            "/api/ai/chat/",
            data={"message": "5 ಕ್ವಿಂಟಾಲ್ ಟೊಮೆಟೊ 12000 ರೂಪಾಯಿಗೆ ಮಾರಾಟ", "language": "kn"},
            content_type="application/json",
        )
        self.assertEqual(v_kn.json()["ui_action"]["fields"]["crop_name"], "Tomato")

        v_earn = farmer_c.post(
            "/api/ai/chat/",
            data={"message": "Check my earnings", "language": "en"},
            content_type="application/json",
        )
        self.assertEqual(v_earn.json()["ui_action"]["tab"], "tabSales")

        # 11. Automated Invoice & Transaction Report Generation (HTML/PDF + JSON + CSV)
        inv_tx_farmer = farmer_c.get(f"/invoices/transaction/{tx_id}/")
        self.assertEqual(inv_tx_farmer.status_code, 200)
        self.assertIn(b"INV-", inv_tx_farmer.content)
        self.assertIn(b"UTR20261130001", inv_tx_farmer.content)

        # Unrelated buyer1 cannot view buyer2's deal invoice
        self.assertEqual(buyer1_c.get(f"/invoices/transaction/{tx_id}/").status_code, 403)
        self.assertEqual(admin_c.get(f"/invoices/transaction/{tx_id}/").status_code, 200)

        eq_order_id = eq_resp.json()["order"]["id"]
        inv_eq = farmer_c.get(f"/invoices/equipment/{eq_order_id}/")
        self.assertEqual(inv_eq.status_code, 200)
        self.assertIn(b"INV-EQP-", inv_eq.content)

        rep_json = admin_c.get("/api/reports/transactions/?report_type=trades&format=json")
        self.assertEqual(rep_json.status_code, 200)
        self.assertEqual(rep_json.json()["summary"]["verified_count"], 1)
        self.assertEqual(rep_json.json()["summary"]["verified_volume_inr"], 23500.0)

        for rtype in ("trades", "equipment", "withdrawals", "wallet"):
            csv_resp = admin_c.get(f"/api/reports/transactions/?report_type={rtype}&format=csv")
            self.assertEqual(csv_resp.status_code, 200)
            self.assertIn("text/csv", csv_resp["Content-Type"])
            self.assertIn(f"ai_krishiseva_{rtype}_report.csv", csv_resp["Content-Disposition"])

    def test_session_redirects_logout_and_suspended_enforcement(self):
        farmer_c = Client()
        buyer_c = Client()
        admin_c = Client()

        # Public landing page accessible when logged out
        pub = Client().get("/")
        self.assertEqual(pub.status_code, 200)
        self.assertIn(b"Register Free", pub.content)
        self.assertIn(b"Farmer Login", pub.content)
        self.assertIn(b"Buyer Login", pub.content)
        self.assertIn(b"Admin Login", pub.content)

        # Farmer session auto-redirects from landing and all auth pages to Farmer Dashboard
        f_data = self._register_otp_user(farmer_c, "farmer", "9876541111", "234567890123", "Session Farmer")
        farmer_id = f_data["user"]["id"]
        for url in ("/", "/login/farmer/", "/register/farmer/", "/login/buyer/", "/login/admin/"):
            resp = farmer_c.get(url)
            self.assertEqual(resp.status_code, 302, f"Expected redirect for farmer on {url}")
            self.assertEqual(resp["Location"], "/farmer/dashboard/")

        # Farmer dashboard shows authenticated nav + Logout and no login buttons
        dash = farmer_c.get("/farmer/dashboard/")
        self.assertEqual(dash.status_code, 200)
        self.assertIn(b"Session Farmer", dash.content)
        self.assertIn(b"Logout", dash.content)

        # Buyer session auto-redirects to Buyer Dashboard
        self._register_otp_user(buyer_c, "buyer", "9845111111", "345678901234", "Session Buyer")
        for url in ("/", "/login/buyer/", "/login/farmer/", "/login/admin/"):
            resp = buyer_c.get(url)
            self.assertEqual(resp.status_code, 302)
            self.assertEqual(resp["Location"], "/buyer/dashboard/")

        # Admin session auto-redirects to Admin Dashboard
        adm_resp = admin_c.post(
            "/api/auth/admin-login/",
            data={"username": "admin_test", "password": "StrongAdminPassword1!"},
            content_type="application/json",
        )
        self.assertEqual(adm_resp.status_code, 200)
        for url in ("/", "/login/admin/", "/login/farmer/", "/login/buyer/"):
            resp = admin_c.get(url)
            self.assertEqual(resp.status_code, 302)
            self.assertEqual(resp["Location"], "/admin/dashboard/")

        # Admin overview returns full stats + activity feed
        ov = admin_c.get("/api/admin/overview/")
        self.assertEqual(ov.status_code, 200)
        stats = ov.json()["stats"]
        self.assertGreaterEqual(stats["total_farmers"], 1)
        self.assertGreaterEqual(stats["total_buyers"], 1)
        self.assertGreaterEqual(stats["active_users"], 2)
        self.assertEqual(stats["suspended_users"], 0)
        self.assertIn("recent_activities", ov.json())

        # Admin suspends farmer -> Farmer page & API immediately blocked and session invalidated
        tog = admin_c.post(f"/api/admin/users/{farmer_id}/toggle-status/")
        self.assertEqual(tog.status_code, 200)
        self.assertTrue(tog.json()["user"]["is_suspended"])

        # Suspended farmer refreshing dashboard gets logged out & redirected cleanly to /?suspended=1
        susp_page = farmer_c.get("/farmer/dashboard/")
        self.assertEqual(susp_page.status_code, 302)
        self.assertEqual(susp_page["Location"], "/?suspended=1")
        # Subsequent landing load shows suspension banner without redirect loop
        susp_landing = farmer_c.get("/?suspended=1")
        self.assertEqual(susp_landing.status_code, 200)
        self.assertIn(b"suspended by an administrator", susp_landing.content)
        # Re-requesting OTP while suspended is rejected 403
        susp_otp = farmer_c.post(
            "/api/auth/request-otp/",
            data={"role": "farmer", "mode": "login", "mobile": "9876541111", "aadhaar_number": "234567890123"},
            content_type="application/json",
        )
        self.assertEqual(susp_otp.status_code, 403)

        # Admin reactivates farmer
        tog2 = admin_c.post(f"/api/admin/users/{farmer_id}/toggle-status/")
        self.assertFalse(tog2.json()["user"]["is_suspended"])

        # Logout invalidates buyer session completely
        lo = buyer_c.post("/api/auth/logout/")
        self.assertEqual(lo.status_code, 200)
        self.assertEqual(buyer_c.get("/").status_code, 200)
        dash_after_logout = buyer_c.get("/buyer/dashboard/")
        self.assertEqual(dash_after_logout.status_code, 302)
        self.assertEqual(dash_after_logout["Location"], "/login/buyer/?next=/buyer/dashboard/")

    def test_security_csrf_media_sse_otp_ratelimit_and_rewards(self):
        # 1. CSRF enforcement on session-authenticated browser endpoints
        csrf_client = Client(enforce_csrf_checks=True)
        landing = csrf_client.get("/")
        self.assertEqual(landing.status_code, 200)
        csrf_token = csrf_client.cookies["csrftoken"].value

        # Missing CSRF header -> 403 Forbidden
        no_csrf = csrf_client.post(
            "/api/auth/admin-login/",
            data={"username": "admin_test", "password": "StrongAdminPassword1!"},
            content_type="application/json",
        )
        self.assertEqual(no_csrf.status_code, 403)

        # With valid CSRF header -> 200 OK
        with_csrf = csrf_client.post(
            "/api/auth/admin-login/",
            data={"username": "admin_test", "password": "StrongAdminPassword1!"},
            content_type="application/json",
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(with_csrf.status_code, 200)

        # 2. SSE auth & role-scoped privacy
        anon_sse = Client().get("/api/events/stream/")
        self.assertEqual(anon_sse.status_code, 401)

        sub_farmer1 = event_bus.subscribe(user_id=101, role="farmer")
        sub_buyer_other = event_bus.subscribe(user_id=999, role="buyer")
        try:
            event_bus.publish(
                "payment_proof_submitted",
                {"transaction_id": 55, "utr_number": "SECRET_UTR"},
                user_ids=[101, 202],
                roles=[User.Role.ADMIN],
            )
            self.assertFalse(sub_farmer1.q.empty())
            self.assertTrue(sub_buyer_other.q.empty())
        finally:
            event_bus.unsubscribe(sub_farmer1)
            event_bus.unsubscribe(sub_buyer_other)

        # 3. Protected payment proof media permissions
        farmer_c = Client()
        buyer_win_c = Client()
        buyer_other_c = Client()
        admin_c = Client()
        self._register_otp_user(farmer_c, "farmer", "9876542222", "234567890123", "Media Farmer")
        self._register_otp_user(buyer_win_c, "buyer", "9845222221", "345678901234", "Media Winner")
        self._register_otp_user(buyer_other_c, "buyer", "9845222222", "456789012345", "Media Intruder")
        admin_c.post(
            "/api/auth/admin-login/",
            data={"username": "admin_test", "password": "StrongAdminPassword1!"},
            content_type="application/json",
        )

        l_resp = farmer_c.post(
            "/api/listings/",
            data={
                "crop_name": "Onion",
                "category": "Vegetables",
                "quantity": "5",
                "unit": "Quintal",
                "quality_grade": "A",
                "min_price": "8000",
                "location": "Mysuru",
            },
        )
        lid = l_resp.json()["listing"]["id"]
        bid_id = buyer_win_c.post(f"/api/listings/{lid}/bid/", data={"amount": 9000}, content_type="application/json").json()["bid"]["id"]
        tx_id = farmer_c.post(f"/api/bids/{bid_id}/accept/").json()["transaction"]["id"]
        proof_resp = buyer_win_c.post(
            f"/api/transactions/{tx_id}/submit-proof/",
            data={"utr_number": "UTRPRIV998877", "payment_method": "upi", "payment_screenshot": _make_test_image("priv.png")},
        )
        self.assertEqual(proof_resp.status_code, 200)
        proof_url = proof_resp.json()["transaction"]["payment_screenshot_url"]

        self.assertEqual(Client().get(proof_url).status_code, 403)
        self.assertEqual(buyer_other_c.get(proof_url).status_code, 403)
        self.assertEqual(farmer_c.get(proof_url).status_code, 200)
        self.assertEqual(buyer_win_c.get(proof_url).status_code, 200)
        self.assertEqual(admin_c.get(proof_url).status_code, 200)

        # 4. OTP request rate limiting (1 registration call + 4 login calls = 5 allowed; 6th returns 429)
        rl_client = Client()
        for i in range(4):
            ok = rl_client.post(
                "/api/auth/request-otp/",
                data={"role": "farmer", "mode": "login", "mobile": "9876542222", "aadhaar_number": "234567890123"},
                content_type="application/json",
            )
            self.assertEqual(ok.status_code, 200, f"Call {i+2} should succeed: {ok.content}")
        blocked = rl_client.post(
            "/api/auth/request-otp/",
            data={"role": "farmer", "mode": "login", "mobile": "9876542222", "aadhaar_number": "234567890123"},
            content_type="application/json",
        )
        self.assertEqual(blocked.status_code, 429)

        # 5. Idempotent reward ledger credits
        farmer_user = User.objects.get(mobile="9876542222", role=User.Role.FARMER)
        before_pts = farmer_user.reward_points_balance
        award_points(farmer_user, 75, "Idempotent bonus", "IDEM-KEY-1")
        award_points(farmer_user, 75, "Idempotent bonus duplicate", "IDEM-KEY-1")
        farmer_user.refresh_from_db()
        self.assertEqual(farmer_user.reward_points_balance, before_pts + 75)

    def test_kannada_voice_notifications_bid_fields_and_ml_honesty(self):
        farmer_c = Client()
        buyer_c = Client()
        self._register_otp_user(farmer_c, "farmer", "9876543333", "234567890123", "Kannada Farmer")
        self._register_otp_user(buyer_c, "buyer", "9845333333", "345678901234", "Kannada Buyer")

        # 1. Kannada voice missing price -> must NOT invent a spoken price
        v_resp = farmer_c.post(
            "/api/ai/chat/",
            data={"message": "ನನ್ನ ಬಳಿ 10 ಕ್ವಿಂಟಾಲ್ ಟೊಮೆಟೊ ಇದೆ, ಮಾರಾಟಕ್ಕೆ ಪಟ್ಟಿ ಮಾಡಿ.", "language": "kn"},
            content_type="application/json",
        )
        self.assertEqual(v_resp.status_code, 200)
        ui_act = v_resp.json()["ui_action"]
        self.assertEqual(ui_act["type"], "fill_listing")
        self.assertEqual(ui_act["fields"]["crop_name"], "Tomato")
        self.assertEqual(ui_act["fields"]["quantity"], 10.0)
        self.assertIsNone(ui_act["fields"]["min_price"])
        self.assertIn("min_price", ui_act["fields"]["missing_fields"])
        self.assertGreater(ui_act["fields"]["suggested_min_price"], 0)

        # 2. Bidding supports quantity_requested and delivery_terms + creates Notifications
        l_resp = farmer_c.post(
            "/api/listings/",
            data={
                "crop_name": "Tomato",
                "category": "Vegetables",
                "quantity": "10",
                "unit": "Quintal",
                "quality_grade": "A",
                "min_price": "22000",
                "location": "Shivamogga",
            },
        )
        lid = l_resp.json()["listing"]["id"]
        bid_resp = buyer_c.post(
            f"/api/listings/{lid}/bid/",
            data={
                "amount": 24000,
                "quantity_requested": 10,
                "delivery_terms": "Farm-gate pickup within 12 hours",
                "note": "Immediate settlement",
            },
            content_type="application/json",
        )
        self.assertEqual(bid_resp.status_code, 201, bid_resp.content)
        bid_data = bid_resp.json()["bid"]
        self.assertEqual(bid_data["quantity_requested"], 10.0)
        self.assertEqual(bid_data["delivery_terms"], "Farm-gate pickup within 12 hours")

        # Farmer notification center received bid notification and can mark read
        notif_resp = farmer_c.get("/api/notifications/")
        self.assertEqual(notif_resp.status_code, 200)
        self.assertGreaterEqual(notif_resp.json()["unread_count"], 1)
        read_resp = farmer_c.post("/api/notifications/read/", data={}, content_type="application/json")
        self.assertEqual(read_resp.status_code, 200)
        self.assertEqual(read_resp.json()["unread_count"], 0)

        # 3. ML metadata honesty when only 1 observation exists in DB
        intel = farmer_c.get("/api/market/intelligence/?crop=Tomato&grade=A")
        self.assertEqual(intel.status_code, 200)
        intel_json = intel.json()
        self.assertIsNone(intel_json["confidence_pct"])
        self.assertIn("Sample", intel_json["data_source_type"])
        self.assertIn("disclaimer", intel_json)

    def test_single_bid_per_buyer_raise_and_integrity(self):
        farmer_c = Client()
        buyer_a_c = Client()
        buyer_b_c = Client()
        self._register_otp_user(farmer_c, "farmer", "9876544441", "234567890123", "BidTest Farmer")
        self._register_otp_user(buyer_a_c, "buyer", "9845444441", "345678901234", "Buyer Alpha")
        self._register_otp_user(buyer_b_c, "buyer", "9845444442", "456789012345", "Buyer Beta")

        l_resp = farmer_c.post(
            "/api/listings/",
            data={
                "crop_name": "Tomato",
                "category": "Vegetables",
                "quantity": "10",
                "unit": "Quintal",
                "quality_grade": "A",
                "min_price": "18000",
                "location": "Shivamogga",
            },
        )
        self.assertEqual(l_resp.status_code, 201)
        lid = l_resp.json()["listing"]["id"]

        # 1-2. Buyer A places first bid -> 1 bid record created, bid_count = 1
        r1 = buyer_a_c.post(
            f"/api/listings/{lid}/bid/",
            data={"amount": 20000, "quantity_requested": 8, "delivery_terms": "Pickup tomorrow", "note": "First"},
            content_type="application/json",
        )
        self.assertEqual(r1.status_code, 201, r1.content)
        self.assertFalse(r1.json()["updated"])
        bid_a_id = r1.json()["bid"]["id"]
        self.assertEqual(Bid.objects.filter(listing_id=lid).count(), 1)
        self.assertEqual(r1.json()["listing"]["bid_count"], 1)
        self.assertTrue(r1.json()["listing"]["has_active_bid"])
        self.assertEqual(r1.json()["listing"]["my_bid_amount"], 20000.0)

        # 3-5. Buyer A raises their own bid -> updates existing record, bid_count remains 1
        r2 = buyer_a_c.post(
            f"/api/listings/{lid}/bid/",
            data={"amount": 22000, "quantity_requested": 10, "delivery_terms": "Immediate crane pickup", "note": "Raised"},
            content_type="application/json",
        )
        self.assertEqual(r2.status_code, 200, r2.content)
        self.assertTrue(r2.json()["updated"])
        self.assertEqual(r2.json()["bid"]["id"], bid_a_id)
        self.assertEqual(r2.json()["bid"]["amount"], 22000.0)
        self.assertEqual(r2.json()["bid"]["quantity_requested"], 10.0)
        self.assertEqual(r2.json()["bid"]["delivery_terms"], "Immediate crane pickup")
        self.assertEqual(Bid.objects.filter(listing_id=lid).count(), 1)
        self.assertEqual(r2.json()["listing"]["bid_count"], 1)

        # Equal or lower bid from Buyer A must be rejected
        eq_reject = buyer_a_c.post(f"/api/listings/{lid}/bid/", data={"amount": 22000}, content_type="application/json")
        self.assertEqual(eq_reject.status_code, 400)
        low_reject = buyer_a_c.post(f"/api/listings/{lid}/bid/", data={"amount": 21000}, content_type="application/json")
        self.assertEqual(low_reject.status_code, 400)
        huge_reject = buyer_a_c.post(
            f"/api/listings/{lid}/bid/", data={"amount": "600000000000000000000"}, content_type="application/json"
        )
        self.assertEqual(huge_reject.status_code, 400)

        # 6-7 & 11. Buyer B places bid -> bid_count becomes 2 and Buyer A's record stays intact as outbid
        r_b = buyer_b_c.post(
            f"/api/listings/{lid}/bid/",
            data={"amount": 25000, "quantity_requested": 10, "delivery_terms": "APMC yard"},
            content_type="application/json",
        )
        self.assertEqual(r_b.status_code, 201)
        self.assertNotEqual(r_b.json()["bid"]["id"], bid_a_id)
        self.assertEqual(Bid.objects.filter(listing_id=lid).count(), 2)
        self.assertEqual(r_b.json()["listing"]["bid_count"], 2)

        # Check Buyer A's record remained Buyer A's and is now 'outbid' with 22000
        bid_a = Bid.objects.get(id=bid_a_id)
        self.assertEqual(bid_a.buyer.mobile, "9845444441")
        self.assertEqual(bid_a.status, Bid.Status.OUTBID)
        self.assertEqual(float(bid_a.amount), 22000.0)

        # 8-9. Buyer A tries lower bid than highest (25000) -> rejected 400
        bad_raise = buyer_a_c.post(f"/api/listings/{lid}/bid/", data={"amount": 24000}, content_type="application/json")
        self.assertEqual(bad_raise.status_code, 400)

        # Buyer A raises again above Buyer B -> updates existing bid_a_id, still total 2 bids
        r3 = buyer_a_c.post(f"/api/listings/{lid}/bid/", data={"amount": 27000}, content_type="application/json")
        self.assertEqual(r3.status_code, 200)
        self.assertEqual(r3.json()["bid"]["id"], bid_a_id)
        self.assertEqual(Bid.objects.filter(listing_id=lid).count(), 2)

        # 10. Bid history shows unique latest entries (2 entries: 27000 Buyer A, 25000 Buyer B)
        det = buyer_a_c.get(f"/api/listings/{lid}/")
        self.assertEqual(det.status_code, 200)
        det_json = det.json()
        self.assertEqual(det_json["listing"]["bid_count"], 2)
        self.assertEqual(len(det_json["bids"]), 2)
        self.assertEqual(det_json["bids"][0]["amount"], 27000.0)
        self.assertEqual(det_json["bids"][1]["amount"], 25000.0)

        # 12. Farmer accepts winning bid -> transaction created and new bids rejected without corrupting tx
        acc = farmer_c.post(f"/api/bids/{bid_a_id}/accept/")
        self.assertEqual(acc.status_code, 200)
        tx_id = acc.json()["transaction"]["id"]
        closed_bid = buyer_b_c.post(f"/api/listings/{lid}/bid/", data={"amount": 29000}, content_type="application/json")
        self.assertEqual(closed_bid.status_code, 400)
        self.assertEqual(Transaction.objects.get(id=tx_id).amount, 27000)

    def test_buyer_marketplace_search_and_combined_filters(self):
        farmer1_c = Client()
        farmer2_c = Client()
        buyer_c = Client()
        # Note: farmer2 profile location is 'Arasikere, Hassan' while listing location is 'APMC Yard'
        self._register_otp_user(farmer1_c, "farmer", "9876555551", "234567890123", "Malnad Grower")
        User.objects.filter(mobile="9876555551", role=User.Role.FARMER).update(location="Malnad Hub")
        self._register_otp_user(farmer2_c, "farmer", "9876555552", "345678901234", "Hassan Grower")
        User.objects.filter(mobile="9876555552", role=User.Role.FARMER).update(location="Arasikere, Hassan")
        self._register_otp_user(buyer_c, "buyer", "9845555551", "456789012345", "Search Buyer")

        l1 = farmer1_c.post(
            "/api/listings/",
            data={
                "crop_name": "Tomato",
                "category": "Vegetables",
                "quantity": "10",
                "unit": "Quintal",
                "quality_grade": "A",
                "min_price": "20000",
                "location": "Shivamogga District",
            },
        ).json()["listing"]["id"]
        l2 = farmer1_c.post(
            "/api/listings/",
            data={
                "crop_name": "Onion",
                "category": "Vegetables",
                "quantity": "8",
                "unit": "Quintal",
                "quality_grade": "B",
                "min_price": "15000",
                "location": "Davanagere",
            },
        ).json()["listing"]["id"]
        l3 = farmer2_c.post(
            "/api/listings/",
            data={
                "crop_name": "Paddy Rice",
                "category": "Grains",
                "quantity": "20",
                "unit": "Quintal",
                "quality_grade": "A",
                "min_price": "38000",
                "location": "APMC Yard",
            },
        ).json()["listing"]["id"]
        # Closed listing should never show in open search
        l4_closed = farmer1_c.post(
            "/api/listings/",
            data={
                "crop_name": "Tomato Closed",
                "category": "Vegetables",
                "quantity": "5",
                "unit": "Quintal",
                "quality_grade": "A",
                "min_price": "9000",
                "location": "Shivamogga",
            },
        ).json()["listing"]["id"]
        CropListing.objects.filter(id=l4_closed).update(status=CropListing.Status.COMPLETED)

        def ids_for(query):
            r = buyer_c.get(f"/api/listings/{query}")
            self.assertEqual(r.status_code, 200)
            return [x["id"] for x in r.json()["listings"]]

        # 1-3. Exact, partial, lower & uppercase crop searches
        self.assertEqual(ids_for("?status=open&q=Tomato"), [l1])
        self.assertEqual(ids_for("?status=open&q=Tom"), [l1])
        self.assertEqual(ids_for("?status=open&q=tomato"), [l1])
        self.assertEqual(ids_for("?status=open&q=TOMATO"), [l1])

        # 4. Partial location & farmer profile location searches
        self.assertEqual(ids_for("?status=open&q=Shiva"), [l1])
        self.assertEqual(ids_for("?status=open&q=Arasikere"), [l3])

        # 5-7. Category, grade, and combined filters
        self.assertEqual(set(ids_for("?status=open&category=Vegetables")), {l1, l2})
        self.assertEqual(set(ids_for("?status=open&grade=A")), {l1, l3})
        self.assertEqual(ids_for("?status=open&q=Tom&category=Vegetables&grade=A"), [l1])
        self.assertEqual(ids_for("?status=open&q=Tom&category=Vegetables&grade=B"), [])

        # 8. Nonexistent crop returns empty; default open search excludes closed listings
        self.assertEqual(ids_for("?status=open&q=NonExistentCropXYZ"), [])
        self.assertNotIn(l4_closed, ids_for("?q=Tomato"))

        # 9. Clearing filters returns all 3 open listings
        self.assertEqual(set(ids_for("?status=open&q=&category=&grade=")), {l1, l2, l3})

        # 10. Sorting & Pagination
        low_sort = ids_for("?status=open&sort=lowest_price")
        self.assertEqual(low_sort, [l2, l1, l3])
        name_sort = ids_for("?status=open&sort=crop_name")
        self.assertEqual(name_sort, [l2, l3, l1])  # Onion, Paddy Rice, Tomato
        p1 = buyer_c.get("/api/listings/?status=open&sort=crop_name&page=1&page_size=2").json()
        self.assertEqual(len(p1["listings"]), 2)
        self.assertEqual(p1["pagination"]["total"], 3)
        self.assertEqual(p1["pagination"]["total_pages"], 2)
        self.assertTrue(p1["pagination"]["has_next"])
        p2 = buyer_c.get("/api/listings/?status=open&sort=crop_name&page=2&page_size=2").json()
        self.assertEqual(len(p2["listings"]), 1)
        self.assertFalse(p2["pagination"]["has_next"])

    def test_utr_duplication_payment_permissions_wallet_and_audit_logs(self):
        farmer_c = Client()
        buyer_c = Client()
        other_buyer_c = Client()
        admin_c = Client()
        self._register_otp_user(farmer_c, "farmer", "9876566661", "234567890123", "Pay Farmer")
        self._register_otp_user(buyer_c, "buyer", "9845666661", "345678901234", "Pay Buyer")
        self._register_otp_user(other_buyer_c, "buyer", "9845666662", "456789012345", "Other Buyer")
        admin_c.post(
            "/api/auth/admin-login/",
            data={"username": "admin_test", "password": "StrongAdminPassword1!"},
            content_type="application/json",
        )

        # Create 2 deals
        tx_ids = []
        for crop in ("Tomato", "Onion"):
            lid = farmer_c.post(
                "/api/listings/",
                data={
                    "crop_name": crop,
                    "category": "Vegetables",
                    "quantity": "5",
                    "unit": "Quintal",
                    "quality_grade": "A",
                    "min_price": "5000",
                    "location": "Mysuru",
                },
            ).json()["listing"]["id"]
            bid_id = buyer_c.post(f"/api/listings/{lid}/bid/", data={"amount": 6000}, content_type="application/json").json()["bid"]["id"]
            tx_id = farmer_c.post(f"/api/bids/{bid_id}/accept/").json()["transaction"]["id"]
            tx_ids.append(tx_id)

        # Wallet topup integrity: invalid amount rejected, duplicate ref rejected, valid topup works
        self.assertEqual(buyer_c.post("/api/wallet/topup/", data={"amount": -100}, content_type="application/json").status_code, 400)
        ok_topup = buyer_c.post(
            "/api/wallet/topup/",
            data={"amount": 7000, "gateway_ref": "SIM-UNIQUE-101"},
            content_type="application/json",
        )
        self.assertEqual(ok_topup.status_code, 201)
        dup_topup = buyer_c.post(
            "/api/wallet/topup/",
            data={"amount": 1000, "gateway_ref": "SIM-UNIQUE-101"},
            content_type="application/json",
        )
        self.assertEqual(dup_topup.status_code, 400)

        # Fake non-image screenshot rejected 400
        fake_file = SimpleUploadedFile("bad.txt", b"not-an-image", content_type="text/plain")
        bad_img = buyer_c.post(
            f"/api/transactions/{tx_ids[0]}/submit-proof/",
            data={"utr_number": "UTRUNIQUE0001", "payment_method": "wallet", "payment_screenshot": fake_file},
        )
        self.assertEqual(bad_img.status_code, 400)
        self.assertEqual(buyer_c.get("/api/wallet/").json()["balance"], 7000.0)

        # Unrelated buyer cannot submit proof for tx_ids[0]
        self.assertEqual(
            other_buyer_c.post(
                f"/api/transactions/{tx_ids[0]}/submit-proof/",
                data={"utr_number": "UTRUNIQUE0001", "payment_method": "upi", "payment_screenshot": _make_test_image()},
            ).status_code,
            403,
        )

        # Valid wallet payment proof submission debits wallet once
        ok_proof = buyer_c.post(
            f"/api/transactions/{tx_ids[0]}/submit-proof/",
            data={"utr_number": "UTRUNIQUE0001", "payment_method": "wallet", "payment_screenshot": _make_test_image("w.png")},
        )
        self.assertEqual(ok_proof.status_code, 200)
        self.assertEqual(buyer_c.get("/api/wallet/").json()["balance"], 1000.0)

        # Re-submitting while proof_submitted is rejected 400 (prevents double wallet debit)
        re_sub = buyer_c.post(
            f"/api/transactions/{tx_ids[0]}/submit-proof/",
            data={"utr_number": "UTRUNIQUE0001", "payment_method": "wallet", "payment_screenshot": _make_test_image("w2.png")},
        )
        self.assertEqual(re_sub.status_code, 400)
        self.assertEqual(buyer_c.get("/api/wallet/").json()["balance"], 1000.0)

        # Reusing same UTR on second transaction fails 400
        dup_utr = buyer_c.post(
            f"/api/transactions/{tx_ids[1]}/submit-proof/",
            data={"utr_number": "UTRUNIQUE0001", "payment_method": "upi", "payment_screenshot": _make_test_image("u2.png")},
        )
        self.assertEqual(dup_utr.status_code, 400)

        # Farmer & buyer cannot verify payments (403); Admin verifies and logs audit trail
        self.assertEqual(
            farmer_c.post(f"/api/transactions/{tx_ids[0]}/verify/", data={"decision": "verify"}, content_type="application/json").status_code,
            403,
        )
        self.assertEqual(
            buyer_c.post(f"/api/transactions/{tx_ids[0]}/verify/", data={"decision": "verify"}, content_type="application/json").status_code,
            403,
        )
        self.assertEqual(
            admin_c.post(f"/api/transactions/{tx_ids[0]}/verify/", data={"decision": "verify", "notes": "UTR checked"}, content_type="application/json").status_code,
            200,
        )
        # Double verification rejected 400; AdminAuditLog captured
        self.assertEqual(
            admin_c.post(f"/api/transactions/{tx_ids[0]}/verify/", data={"decision": "verify"}, content_type="application/json").status_code,
            400,
        )
        self.assertTrue(AdminAuditLog.objects.filter(action="verify_payment", target_id=tx_ids[0]).exists())
        ov = admin_c.get("/api/admin/overview/")
        self.assertEqual(ov.status_code, 200)
        self.assertGreaterEqual(len(ov.json()["audit_logs"]), 1)

        # Negative reward points debit rejected
        buyer_user = User.objects.get(mobile="9845666661", role=User.Role.BUYER)
        with self.assertRaises(ValueError):
            award_points(buyer_user, -999999, "Over-redeem test", "NEG-TEST-1")

    def test_crop_categories_admin_crud_grades_and_demo_reset(self):
        farmer_c = Client()
        buyer_c = Client()
        admin_c = Client()
        self._register_otp_user(farmer_c, "farmer", "9876577771", "234567890123", "Real Farmer One")
        self._register_otp_user(buyer_c, "buyer", "9845777771", "345678901234", "Real Buyer One")
        admin_c.post(
            "/api/auth/admin-login/",
            data={"username": "admin_test", "password": "StrongAdminPassword1!"},
            content_type="application/json",
        )

        # 1. Dynamic categories endpoint seeds all 8 requested categories & 62 crops
        cats_resp = farmer_c.get("/api/categories/")
        self.assertEqual(cats_resp.status_code, 200)
        cats = cats_resp.json()["categories"]
        self.assertEqual(len(cats), 8)
        total_crops = sum(len(c["subcategories"]) for c in cats)
        self.assertEqual(total_crops, 64)

        # 2. Admin adds, prevents duplicate, edits, and deletes custom category & subcategory
        add_cat = admin_c.post("/api/categories/", data={"name": "FLOWERS"}, content_type="application/json")
        self.assertEqual(add_cat.status_code, 201)
        new_cat_id = add_cat.json()["category"]["id"]
        dup_cat = admin_c.post("/api/categories/", data={"name": "flowers"}, content_type="application/json")
        self.assertEqual(dup_cat.status_code, 409)

        add_sub = admin_c.post(
            f"/api/categories/{new_cat_id}/subcategories/",
            data={"name": "Jasmine", "kannada_name": "ಮಲ್ಲಿಗೆ"},
            content_type="application/json",
        )
        self.assertEqual(add_sub.status_code, 201)
        sub_id = add_sub.json()["subcategory"]["id"]
        dup_sub = admin_c.post(
            f"/api/categories/{new_cat_id}/subcategories/",
            data={"name": "jasmine"},
            content_type="application/json",
        )
        self.assertEqual(dup_sub.status_code, 409)

        self.assertEqual(
            admin_c.patch(f"/api/categories/{new_cat_id}/", data={"name": "FLORICULTURE"}, content_type="application/json").status_code,
            200,
        )
        self.assertEqual(admin_c.delete(f"/api/subcategories/{sub_id}/").status_code, 200)
        self.assertEqual(admin_c.delete(f"/api/categories/{new_cat_id}/").status_code, 200)

        # 3. Create real farmer listing & real transaction (must remain untouched across demo resets)
        real_lid = farmer_c.post(
            "/api/listings/",
            data={
                "crop_name": "Copra",
                "category": "PLANTATION CROPS",
                "quantity": "5",
                "unit": "Quintal",
                "quality_grade": "A",
                "min_price": "45000",
                "location": "Arsikere",
            },
        ).json()["listing"]["id"]
        real_bid = buyer_c.post(f"/api/listings/{real_lid}/bid/", data={"amount": 46000}, content_type="application/json").json()["bid"]["id"]
        real_tx = farmer_c.post(f"/api/bids/{real_bid}/accept/").json()["transaction"]["id"]

        # 4. Load demo dataset -> 16 fictional demo farmers across Karnataka, all 8 categories, Grades A/B/C
        demo_load = admin_c.post("/api/admin/demo-data/", data={"action": "load"}, content_type="application/json")
        self.assertEqual(demo_load.status_code, 200)
        summary = demo_load.json()["summary"]
        self.assertEqual(summary["demo_farmers_total"], 16)
        self.assertGreaterEqual(summary["demo_listings_total"], 24)
        self.assertEqual(Transaction.objects.count(), 1)  # Zero fake demo financial transactions

        # Buyer compares Tomato across Grades A, B, and C
        cmp_grades = buyer_c.get("/api/listings/compare-grades/?crop=Tomato")
        self.assertEqual(cmp_grades.status_code, 200)
        grades_data = {g["grade"]: g for g in cmp_grades.json()["grades"]}
        self.assertGreaterEqual(grades_data["A"]["open_lots"], 1)
        self.assertGreaterEqual(grades_data["B"]["open_lots"], 1)
        self.assertGreaterEqual(grades_data["C"]["open_lots"], 1)
        self.assertIn("not official AGMARK", cmp_grades.json()["disclaimer"])

        # Marketplace category filter works across all categories (e.g., HONEY)
        honey_lots = buyer_c.get("/api/listings/?status=open&category=HONEY").json()["listings"]
        self.assertGreaterEqual(len(honey_lots), 2)
        self.assertTrue(all(x["is_demo"] for x in honey_lots))

        # 5. Reset demo dataset -> real transaction & real farmer preserved untouched
        demo_reset = admin_c.post("/api/admin/demo-data/", data={"action": "reset"}, content_type="application/json")
        self.assertEqual(demo_reset.status_code, 200)
        self.assertEqual(demo_reset.json()["summary"]["demo_farmers_total"], 16)
        self.assertTrue(Transaction.objects.filter(id=real_tx).exists())
        self.assertTrue(User.objects.filter(mobile="9876577771", is_demo=False).exists())

    def test_kannada_english_market_ai_price_and_demand_forecasting(self):
        admin_c = Client()
        buyer_c = Client()
        admin_c.post(
            "/api/auth/admin-login/",
            data={"username": "admin_test", "password": "StrongAdminPassword1!"},
            content_type="application/json",
        )
        self._register_otp_user(buyer_c, "buyer", "9845888881", "345678901234", "Demand Buyer")

        # 1. Sync market price histories cleanly and verify no duplicate daily records on repeat sync
        sync1 = admin_c.post("/api/market/sync/", data={"state": "Karnataka"}, content_type="application/json")
        self.assertEqual(sync1.status_code, 200)
        count1 = MarketPriceRecord.objects.count()
        self.assertGreater(count1, 100)
        sync2 = admin_c.post("/api/market/sync/", data={"state": "Karnataka"}, content_type="application/json")
        self.assertEqual(sync2.status_code, 200)
        self.assertEqual(MarketPriceRecord.objects.count(), count1)

        # 2. Kannada market price query: Arsikere Copra -> real DB prices + comparison + Tiptur highest
        kn_ars = buyer_c.post(
            "/api/ai/chat/",
            data={"message": "ಅರಸೀಕೆರೆ ಮಾರುಕಟ್ಟೆಯಲ್ಲಿ ಕೊಬ್ಬರಿ ಬೆಲೆ ಎಷ್ಟು?", "language": "kn"},
            content_type="application/json",
        ).json()
        self.assertIn("Arsikere", kn_ars["reply"])
        self.assertIn("Tiptur", kn_ars["reply"])
        self.assertGreaterEqual(len(kn_ars["price_comparison"]), 2)
        self.assertEqual(kn_ars["price_comparison"][0]["mandi_name"], "Tiptur APMC")

        # 3. Kannada highest-price market query
        kn_hi = buyer_c.post(
            "/api/ai/chat/",
            data={"message": "ಯಾವ ಮಾರುಕಟ್ಟೆಯಲ್ಲಿ ಕೊಬ್ಬರಿಗೆ ಹೆಚ್ಚು ಬೆಲೆ ಇದೆ?", "language": "kn"},
            content_type="application/json",
        ).json()
        self.assertEqual(kn_hi["intent"], "highest_price_market")
        self.assertIn("Tiptur", kn_hi["reply"])

        # 4. Kannada next-week price forecast query (Copra has >= 12 historical records)
        kn_fc = buyer_c.post(
            "/api/ai/chat/",
            data={"message": "ಮುಂದಿನ ವಾರ ಕೊಬ್ಬರಿ ಬೆಲೆ ಏರಿಕೆಯಾಗುತ್ತದೆಯೇ?", "language": "kn"},
            content_type="application/json",
        ).json()
        self.assertEqual(kn_fc["intent"], "price_forecast")
        self.assertIsNotNone(kn_fc["forecast_card"])
        self.assertIn("ಖಚಿತವಲ್ಲದ ಅಂದಾಜು", kn_fc["reply"])

        # 5. English comparison & Ragi next-week forecast
        en_cmp = buyer_c.post(
            "/api/ai/chat/",
            data={"message": "Compare copra prices in Arsikere and Tiptur.", "language": "en"},
            content_type="application/json",
        ).json()
        self.assertEqual(en_cmp["intent"], "market_compare")
        self.assertEqual(len(en_cmp["price_comparison"]), 2)

        en_ragi = buyer_c.post(
            "/api/ai/chat/",
            data={"message": "What is the expected Ragi price next week?", "language": "en"},
            content_type="application/json",
        ).json()
        self.assertEqual(en_ragi["intent"], "price_forecast")
        self.assertIn("Ragi", en_ragi["reply"])

        # 6. Missing market data -> must return exact Kannada unavailable response without inventing price
        kn_missing = buyer_c.post(
            "/api/ai/chat/",
            data={"message": "Bidar ಮಾರುಕಟ್ಟೆಯಲ್ಲಿ ಕೊಬ್ಬರಿ ಬೆಲೆ ಎಷ್ಟು?", "language": "kn"},
            content_type="application/json",
        ).json()
        self.assertEqual(
            kn_missing["reply"],
            "ಈ ಮಾರುಕಟ್ಟೆಯ ಇತ್ತೀಚಿನ ಬೆಲೆ ಮಾಹಿತಿ ಲಭ್ಯವಿಲ್ಲ. ದಯವಿಟ್ಟು ನಂತರ ಪ್ರಯತ್ನಿಸಿ.",
        )

        # 7. Price intelligence validation metrics vs insufficient data check
        copra_intel = buyer_c.get("/api/market/intelligence/?crop=Copra&grade=A").json()
        self.assertTrue(copra_intel["forecast_available"])
        self.assertTrue(copra_intel["model_validation"]["validation_performed"])
        self.assertEqual(len(copra_intel["model_validation"]["metrics"]), 3)
        self.assertGreater(copra_intel["predicted_30d_modal_price"], 0)

        cardamom_intel = buyer_c.get("/api/market/intelligence/?crop=Cardamom&grade=A").json()
        self.assertFalse(cardamom_intel["forecast_available"])
        self.assertIsNone(cardamom_intel["confidence_pct"])

        # 8. Buyer search tracking + Independent Demand Forecasting endpoint
        buyer_c.get("/api/listings/?status=open&q=Copra")
        demand_res = buyer_c.get("/api/market/demand/?crop=Copra").json()
        self.assertIn("selected_crop", demand_res)
        self.assertGreaterEqual(demand_res["selected_crop"]["search_interest_hits"], 1)
        self.assertGreaterEqual(len(demand_res["crop_wise_demand"]), 1)
        self.assertIn("methodology_note", demand_res["selected_crop"])

    def test_responsive_footer_links_contact_and_role_visibility(self):
        gov_urls = (
            b"https://dmi.gov.in/",
            b"https://agriwelfare.gov.in/",
            b"https://agmarknet.gov.in/",
            b"https://enam.gov.in/",
            b"https://data.gov.in/",
            b"https://raitamitra.karnataka.gov.in/",
        )
        # 1. Public pages show footer without role dashboard links
        anon_c = Client()
        for url in ("/", "/login/farmer/", "/api/docs/"):
            resp = anon_c.get(url)
            self.assertEqual(resp.status_code, 200)
            self.assertIn(b'id="site-footer"', resp.content)
            self.assertIn(b"Empowering Farmers, Connecting Markets, Growing Together.", resp.content)
            self.assertIn(b"mailto:krishiseva012@gmail.com", resp.content)
            self.assertIn(b"tel:1800123465", resp.content)
            self.assertIn(b"All Rights Reserved", resp.content)
            self.assertIn(b'rel="noopener noreferrer"', resp.content)
            for g in gov_urls:
                self.assertIn(g, resp.content)
            self.assertNotIn(b"facebook.com", resp.content)  # Unconfigured social links stay hidden
            self.assertNotIn(b"/farmer/dashboard/", resp.content)
            self.assertNotIn(b"/buyer/dashboard/", resp.content)

        # 2. Farmer role sees Farmer quick links only
        farmer_c = Client()
        self._register_otp_user(farmer_c, "farmer", "9876590001", "234567890123", "Footer Farmer")
        f_dash = farmer_c.get("/farmer/dashboard/")
        self.assertEqual(f_dash.status_code, 200)
        self.assertIn(b'id="site-footer"', f_dash.content)
        self.assertIn(b"/farmer/dashboard/#tabIntel", f_dash.content)
        self.assertNotIn(b"/buyer/dashboard/", f_dash.content)
        self.assertNotIn(b"/admin/dashboard/", f_dash.content)

        # 3. Buyer role sees Buyer quick links only
        buyer_c = Client()
        self._register_otp_user(buyer_c, "buyer", "9845900001", "345678901234", "Footer Buyer")
        b_dash = buyer_c.get("/buyer/dashboard/")
        self.assertEqual(b_dash.status_code, 200)
        self.assertIn(b'id="site-footer"', b_dash.content)
        self.assertIn(b"/buyer/dashboard/#tabMarket", b_dash.content)
        self.assertNotIn(b"/farmer/dashboard/", b_dash.content)

        # 4. Admin role sees Admin quick links & social icons render when configured
        admin_c = Client()
        admin_c.post(
            "/api/auth/admin-login/",
            data={"username": "admin_test", "password": "StrongAdminPassword1!"},
            content_type="application/json",
        )
        with override_settings(SOCIAL_LINKS={"facebook": "https://facebook.com/aikrishiseva", "youtube": "", "instagram": "", "linkedin": ""}):
            a_dash = admin_c.get("/admin/dashboard/")
            self.assertEqual(a_dash.status_code, 200)
            self.assertIn(b"/admin/dashboard/#tabTaxonomy", a_dash.content)
            self.assertIn(b"https://facebook.com/aikrishiseva", a_dash.content)

    def test_crop_grade_static_image_mapping_and_fallback(self):
        farmer_c = Client()
        self._register_otp_user(farmer_c, "farmer", "9845900111", "456789012345", "Image Farmer")
        farmer = User.objects.filter(role=User.Role.FARMER).order_by("-id").first()
        ragi_a = CropListing.objects.create(
            farmer=farmer,
            crop_name="Ragi",
            category="Cereals & Millets",
            quantity=10,
            unit="Quintal",
            quality_grade="A",
            min_price=3200,
            location="Mandya",
        )
        copra_a = CropListing.objects.create(
            farmer=farmer,
            crop_name="Copra",
            category="Plantation Crops",
            quantity=5,
            unit="Quintal",
            quality_grade="A",
            min_price=11000,
            location="Tiptur",
        )
        tomato_c = CropListing.objects.create(
            farmer=farmer,
            crop_name="Tomato",
            category="Vegetables",
            quantity=8,
            unit="Quintal",
            quality_grade="C",
            min_price=1200,
            location="Kolar",
        )

        # Canonical CropName_Grade_<A|B|C>.jpg URL mapping + real/missing image resolution
        s_ragi = serialize_listing(ragi_a)
        s_copra = serialize_listing(copra_a)
        s_tomato = serialize_listing(tomato_c)
        self.assertEqual(s_ragi["grade_image_url"], "/static/images/crops/Ragi_Grade_A.jpg")
        self.assertEqual(s_copra["grade_image_url"], "/static/images/crops/Copra_Grade_A.jpg")
        self.assertEqual(s_tomato["grade_image_url"], "/static/images/crops/Tomato_Grade_C.jpg")

        missing_crop = CropListing.objects.create(
            farmer=farmer,
            crop_name="MissingCropSample",
            category="Vegetables",
            quantity=4,
            unit="Quintal",
            quality_grade="C",
            min_price=1500,
            location="Kolar",
        )
        s_missing = serialize_listing(missing_crop)
        self.assertFalse(s_missing["grade_image_exists"])
        self.assertEqual(s_missing["grade_image_url"], "/static/images/crops/MissingCropSample_Grade_C.jpg")
        self.assertEqual(s_missing["display_image_url"], "/static/img/krishiseva_logo.jpg")
        self.assertTrue(s_missing["is_placeholder_image"])

        # User-supplied manual crop images resolve directly to static/images/crops/
        self.assertTrue(s_ragi["grade_image_exists"])
        self.assertEqual(s_ragi["display_image_url"], "/static/images/crops/Ragi_Grade_A.jpg")
        self.assertFalse(s_ragi["is_placeholder_image"])

        # Temporarily simulate a user-added crop image in static/images/crops/ and verify live resolution & cleanup
        crops_dir = Path(settings.BASE_DIR) / "static" / "images" / "crops"
        crops_dir.mkdir(parents=True, exist_ok=True)
        temp_crop = CropListing.objects.create(
            farmer=farmer,
            crop_name="TestRagiSample",
            category="Cereals & Millets",
            quantity=3,
            unit="Quintal",
            quality_grade="B",
            min_price=2900,
            location="Hassan",
        )
        temp_file = crops_dir / "TestRagiSample_Grade_B.jpg"
        try:
            temp_file.write_bytes(b"\xff\xd8\xff\xe0\x00\x10JFIF")
            serialized_present = serialize_listing(temp_crop)
            self.assertTrue(serialized_present["grade_image_exists"])
            self.assertEqual(serialized_present["grade_image_url"], "/static/images/crops/TestRagiSample_Grade_B.jpg")
            self.assertEqual(serialized_present["display_image_url"], "/static/images/crops/TestRagiSample_Grade_B.jpg")
            self.assertFalse(serialized_present["is_placeholder_image"])

            # Verify /api/listings/ serves display_image_url and all 3 dashboards expose static base + renderCropImageTag
            api_res = farmer_c.get("/api/listings/?status=open")
            self.assertEqual(api_res.status_code, 200)
            listings_payload = api_res.json().get("listings", [])
            matched = next((x for x in listings_payload if x["id"] == temp_crop.id), None)
            self.assertIsNotNone(matched)
            self.assertEqual(matched["display_image_url"], "/static/images/crops/TestRagiSample_Grade_B.jpg")

            f_html = farmer_c.get("/farmer/dashboard/").content
            self.assertIn(b'data-crops-static-url="/static/images/crops/"', f_html)
            self.assertIn(b'data-default-crop-img="/static/img/krishiseva_logo.jpg"', f_html)
            self.assertIn(b"renderCropImageTag", f_html)

            buyer_c = Client()
            self._register_otp_user(buyer_c, "buyer", "9845900333", "567890123456", "Img Test Buyer")
            b_html = buyer_c.get("/buyer/dashboard/").content
            self.assertIn(b'data-crops-static-url="/static/images/crops/"', b_html)
            self.assertIn(b"renderCropImageTag", b_html)

            admin_c = Client()
            admin_c.post(
                "/api/auth/admin-login/",
                data={"username": "admin_test", "password": "StrongAdminPassword1!"},
                content_type="application/json",
            )
            a_html = admin_c.get("/admin/dashboard/").content
            self.assertIn(b'data-crops-static-url="/static/images/crops/"', a_html)
            self.assertIn(b"renderCropImageTag", a_html)
        finally:
            temp_file.unlink(missing_ok=True)

    def test_live_agmarknet_sync_mode_separation_filters_and_failures(self):
        admin_c = Client()
        buyer_c = Client()
        farmer_c = Client()
        admin_c.post(
            "/api/auth/admin-login/",
            data={"username": "admin_test", "password": "StrongAdminPassword1!"},
            content_type="application/json",
        )
        self._register_otp_user(buyer_c, "buyer", "9845911111", "345678901234", "Live Mode Buyer")
        self._register_otp_user(farmer_c, "farmer", "9876511111", "234567890123", "Live Mode Farmer")

        # 1. Before any live sync, ?mode=live must clearly state unavailable without inventing a price
        empty_live = buyer_c.get("/api/market/intelligence/?crop=Copra&mode=live").json()
        self.assertTrue(empty_live["live_unavailable"])
        self.assertFalse(empty_live["forecast_available"])
        self.assertFalse(empty_live["is_demo_data"])
        self.assertEqual(empty_live["data_mode_label"], "LIVE DATA")
        self.assertIsNone(empty_live["current_observed_modal"])
        self.assertIsNone(empty_live["predicted_modal_price"])

        ai_unavail = buyer_c.post(
            "/api/ai/chat/",
            data={"message": "What is today's copra price in Arsikere?", "language": "en", "mode": "live"},
            content_type="application/json",
        ).json()
        self.assertTrue(ai_unavail["live_unavailable"])
        self.assertIn("unavailable", ai_unavail["reply"].lower())

        # 2. Simulate official data.gov.in API failure (HTTP 429 & network error) -> no invented live data
        def fail_429(req, timeout=15):
            raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", {}, None)

        with patch.dict("os.environ", {"DATA_GOV_IN_API_KEY": "secret-test-key-xyz"}):
            res_429 = sync_market_prices(state_filter="Karnataka", include_demo_refresh=False, urlopen_fn=fail_429)
            self.assertEqual(res_429["live_api_status"], "rate_limited")
            self.assertEqual(MarketPriceRecord.objects.filter(is_demo=False).count(), 0)
            self.assertNotIn("secret-test-key-xyz", res_429["live_message"])

        # 3. Mock valid data.gov.in API response (mixed TitleCase/lowercase, duplicates & invalid rows)
        class _FakeResp:
            def __init__(self, payload_dict):
                self._raw = __import__("json").dumps(payload_dict).encode("utf-8")

            def read(self):
                return self._raw

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        mock_records = {
            "total": 7,
            "records": [
                {
                    "State": "Karnataka",
                    "District": "Hassan",
                    "Market": "Arsikere APMC",
                    "Commodity": "Copra",
                    "Variety": "Ball Copra",
                    "Grade": "FAQ",
                    "Arrival_Date": "01/12/2026",
                    "Min_Price": "10200",
                    "Max_Price": "11000",
                    "Modal_Price": "10650",
                },
                {
                    "state": "Karnataka",
                    "district": "Tumakuru",
                    "market": "Tiptur APMC",
                    "commodity": "Copra",
                    "variety": "Ball Copra",
                    "grade": "FAQ",
                    "arrival_date": "01/12/2026",
                    "min_price": "10800",
                    "max_price": "11600",
                    "modal_price": "11250",
                    "arrivals": "48.5",
                },
                # Historical days for Ragi in Tumakuru to verify time-series ML forecast (>= 5 points)
                {"State": "Karnataka", "District": "Tumakuru", "Market": "Tumakuru APMC", "Commodity": "Ragi", "Variety": "Local Red", "Grade": "FAQ", "Arrival_Date": "25/11/2026", "Min_Price": "3600", "Max_Price": "3900", "Modal_Price": "3780"},
                {"State": "Karnataka", "District": "Tumakuru", "Market": "Tumakuru APMC", "Commodity": "Ragi", "Variety": "Local Red", "Grade": "FAQ", "Arrival_Date": "26/11/2026", "Min_Price": "3620", "Max_Price": "3920", "Modal_Price": "3810"},
                {"State": "Karnataka", "District": "Tumakuru", "Market": "Tumakuru APMC", "Commodity": "Ragi", "Variety": "Local Red", "Grade": "FAQ", "Arrival_Date": "27/11/2026", "Min_Price": "3650", "Max_Price": "3950", "Modal_Price": "3840"},
                {"State": "Karnataka", "District": "Tumakuru", "Market": "Tumakuru APMC", "Commodity": "Ragi", "Variety": "Local Red", "Grade": "FAQ", "Arrival_Date": "28/11/2026", "Min_Price": "3690", "Max_Price": "3990", "Modal_Price": "3890"},
                {"State": "Karnataka", "District": "Tumakuru", "Market": "Tumakuru APMC", "Commodity": "Ragi", "Variety": "Local Red", "Grade": "FAQ", "Arrival_Date": "29/11/2026", "Min_Price": "3720", "Max_Price": "4040", "Modal_Price": "3940"},
                # Invalid records that must be cleaned/skipped
                {"State": "Karnataka", "Market": "Bad Mandi", "Commodity": "Copra", "Arrival_Date": "bad-date", "Modal_Price": "9000"},
                {"State": "Karnataka", "Market": "Zero Mandi", "Commodity": "Copra", "Arrival_Date": "01/12/2026", "Modal_Price": "0"},
            ],
        }

        def ok_fetch(req, timeout=15):
            return _FakeResp(mock_records)

        with patch.dict("os.environ", {"DATA_GOV_IN_API_KEY": "valid-test-key", "DATA_GOV_IN_RESOURCE_ID": "35985678-0d79-46b4-9ed6-6f13308a1d24"}):
            sync_ok = sync_market_prices(state_filter="Karnataka", include_demo_refresh=False, urlopen_fn=ok_fetch)
            self.assertEqual(sync_ok["live_api_status"], "ok")
            self.assertEqual(sync_ok["live_inserted"], 7)
            self.assertEqual(sync_ok["live_skipped"], 2)

            # Repeat sync updates without creating duplicate rows
            sync_dup = sync_market_prices(state_filter="Karnataka", include_demo_refresh=False, urlopen_fn=ok_fetch)
            self.assertEqual(sync_dup["live_inserted"], 0)
            self.assertEqual(sync_dup["live_updated"], 7)
            self.assertEqual(MarketPriceRecord.objects.filter(is_demo=False).count(), 7)

        # Arsikere Copra record has no arrival tonnage in API -> must stay None (not invented 25.00)
        ars_rec = MarketPriceRecord.objects.get(is_demo=False, crop_name="Copra", mandi_name="Arsikere APMC")
        self.assertIsNone(ars_rec.arrival_tonnes)

        # 4. Permitted CSV file import via /api/market/sync/ + State/District/Market filters + Live vs Demo isolation
        csv_content = (
            "State,District,Market,Commodity,Variety,Grade,Arrival_Date,Min_Price,Max_Price,Modal_Price\n"
            "Karnataka,Hassan,Hassan APMC,Ragi,Hybrid,FAQ,30/11/2026,3400,3700,3560\n"
        ).encode("utf-8")
        csv_upload = SimpleUploadedFile("agmarknet.csv", csv_content, content_type="text/csv")
        imp_res = admin_c.post("/api/market/sync/", data={"file": csv_upload})
        self.assertEqual(imp_res.status_code, 200, imp_res.content)
        self.assertEqual(imp_res.json()["live_inserted"], 1)

        # Filter Ragi by District=Tumakuru in live mode -> predicts cleanly from live Tumakuru history (>=5 obs)
        live_ragi = buyer_c.get("/api/market/intelligence/?crop=Ragi&mode=live&state=Karnataka&district=Tumakuru").json()
        self.assertFalse(live_ragi["is_demo_data"])
        self.assertEqual(live_ragi["data_mode_label"], "LIVE DATA")
        self.assertTrue(live_ragi["forecast_available"])
        self.assertTrue(all(not r["is_demo"] for r in live_ragi["records_table"]))
        self.assertTrue(all(r["district"] == "Tumakuru" for r in live_ragi["records_table"]))

        # Switch to Demo mode -> returns only demo rows, never mixing live rows
        admin_c.post("/api/market/sync/", data={"state": "Karnataka", "include_demo_refresh": True}, content_type="application/json")
        demo_copra = buyer_c.get("/api/market/intelligence/?crop=Copra&mode=demo").json()
        self.assertTrue(demo_copra["is_demo_data"])
        self.assertEqual(demo_copra["data_mode_label"], "DEMO DATA")
        self.assertTrue(all(r["is_demo"] for r in demo_copra["records_table"]))
        self.assertNotEqual(demo_copra["current_observed_modal"], 11250.0)

        # 5. Live Kannada & English AI responses include district, min/max/modal, highest market, source & update time
        kn_live = buyer_c.post(
            "/api/ai/chat/",
            data={"message": "ಅರಸೀಕೆರೆ ಮಾರುಕಟ್ಟೆಯಲ್ಲಿ ಕೊಪ್ಪರಿ ಬೆಲೆ ಎಷ್ಟು?", "language": "kn", "mode": "live"},
            content_type="application/json",
        ).json()
        self.assertEqual(kn_live["data_mode"], "live")
        self.assertIn("10,650", kn_live["reply"])
        self.assertIn("Hassan", kn_live["reply"])
        self.assertIn("Tiptur", kn_live["reply"])
        self.assertIn("LIVE DATA", kn_live["reply"])

        en_hi = buyer_c.post(
            "/api/ai/chat/",
            data={"message": "Which market has the highest ragi price?", "language": "en", "mode": "live"},
            content_type="application/json",
        ).json()
        self.assertIn("Tumakuru", en_hi["reply"])
        self.assertIn("3,940", en_hi["reply"])
        self.assertIn("LIVE DATA", en_hi["reply"])

        # 6. /api/market/status/ & Dashboards expose source status & mode switcher without leaking secrets
        with patch.dict("os.environ", {"DATA_GOV_IN_API_KEY": "super-secret-api-key-999"}):
            status_json = farmer_c.get("/api/market/status/").json()
            self.assertTrue(status_json["api_key_configured"])
            self.assertEqual(status_json["resource_id"], "35985678-0d79-46b4-9ed6-6f13308a1d24")
            self.assertFalse(status_json["enam_investigation"]["open_public_api_available"])
            self.assertNotIn("super-secret-api-key-999", str(status_json))

        for path in ("/farmer/dashboard/", "/buyer/dashboard/", "/admin/dashboard/"):
            resp = (farmer_c if "farmer" in path else buyer_c if "buyer" in path else admin_c).get(path)
            self.assertEqual(resp.status_code, 200)
            self.assertIn(b"AGMARKNET", resp.content)

        # Verify management command --show-schedule exits cleanly
        call_command("sync_market_prices", show_schedule=True)

    def test_bilingual_kn_en_farmer_login_register_only(self):
        import re

        anon_c = Client()
        # 1. Login & Registration pages have language switcher & i18n module
        for path in ("/login/farmer/", "/register/farmer/", "/login/buyer/", "/register/buyer/"):
            resp = anon_c.get(path)
            self.assertEqual(resp.status_code, 200)
            self.assertIn(b'id="siteLangSelect"', resp.content)
            self.assertIn("ಕನ್ನಡ (Kannada)".encode("utf-8"), resp.content)
            self.assertIn(b"i18n_kn_en.js", resp.content)
            self.assertIn(b"Noto+Sans+Kannada", resp.content)

        # 2. Landing, Admin Login, and API Docs do NOT enable the bilingual switcher
        for path in ("/", "/login/admin/", "/api/docs/"):
            resp = anon_c.get(path)
            self.assertEqual(resp.status_code, 200)
            self.assertNotIn(b'id="siteLangSelect"', resp.content)
            self.assertNotIn(b"i18n_kn_en.js", resp.content)

        # 3. Farmer Dashboard enables switcher; Buyer & Admin Dashboards remain strictly untranslated
        farmer_c = Client()
        buyer_c = Client()
        admin_c = Client()
        self._register_otp_user(farmer_c, "farmer", "9876522221", "234567890123", "Kannada UI Farmer")
        self._register_otp_user(buyer_c, "buyer", "9845222229", "345678901234", "Untouched Buyer")
        admin_c.post(
            "/api/auth/admin-login/",
            data={"username": "admin_test", "password": "StrongAdminPassword1!"},
            content_type="application/json",
        )

        f_resp = farmer_c.get("/farmer/dashboard/")
        self.assertEqual(f_resp.status_code, 200)
        self.assertIn(b'id="siteLangSelect"', f_resp.content)
        self.assertIn(b"i18n_kn_en.js", f_resp.content)
        self.assertIn(b"Noto+Sans+Kannada", f_resp.content)

        b_resp = buyer_c.get("/buyer/dashboard/")
        self.assertEqual(b_resp.status_code, 200)
        self.assertNotIn(b'id="siteLangSelect"', b_resp.content)
        self.assertNotIn(b"i18n_kn_en.js", b_resp.content)

        a_resp = admin_c.get("/admin/dashboard/")
        self.assertEqual(a_resp.status_code, 200)
        self.assertNotIn(b'id="siteLangSelect"', a_resp.content)
        self.assertNotIn(b"i18n_kn_en.js", a_resp.content)

        # 4. Verify every data-i18n key used in Login, Register & Farmer HTML exists in i18n_kn_en.js
        i18n_js = (Path(settings.BASE_DIR) / "static" / "js" / "i18n_kn_en.js").read_text(encoding="utf-8")
        self.assertIn("ai_krishiseva_lang", i18n_js)
        self.assertIn("ಕೊಬ್ಬರಿ", i18n_js)
        self.assertIn("ರಾಗಿ", i18n_js)

        for html_bytes in (
            anon_c.get("/login/farmer/").content,
            anon_c.get("/register/farmer/").content,
            f_resp.content,
        ):
            html_str = html_bytes.decode("utf-8")
            keys = set(re.findall(r'data-i18n(?:-[a-z]+)?="([a-z0-9_.]+)"', html_str))
            self.assertGreater(len(keys), 15)
            for k in keys:
                self.assertEqual(
                    len(re.findall(rf'"{re.escape(k)}"\s*:', i18n_js)),
                    2,
                    f"Missing EN or KN translation entry for key '{k}' in i18n_kn_en.js",
                )
