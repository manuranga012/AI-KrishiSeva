"""
Comprehensive integration & unit test suite for AgriConnect AI.
Verifies Aadhaar KYC auth, role-separated portals, live bidding,
post-bid Payment Screenshot + UTR verification, wallet, rewards,
equipment discounts, ML forecasting, and multilingual AI.
"""

from io import BytesIO
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase
from PIL import Image

from core.models import CropListing, EquipmentItem, MarketPriceRecord, Notification, Transaction, User
from core.realtime import event_bus
from core.services import award_points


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
