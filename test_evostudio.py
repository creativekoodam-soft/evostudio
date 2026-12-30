#!/usr/bin/env python3
"""
Automated End-to-End Verification Suite for Evostudio PWA
Verifies:
1. Default-open Cinema-Style Slot Grid & Multi-Date Calendar Slot Blocking (Pro SaaS studios)
2. Multi-Studio Session Cart Checkout across studios + 10% Token Advance + Loyalty Perk
3. Free Tier Studio Rules (1-hr/day, max 10/month, auto-lock until midnight reset, Pro-only management tools)
4. Post-Session 90% In-App Balance Payment (/api/bookings/pay-balance) + Automatic GST Invoice + EvoPoints Award + 90% Studio Bank Payout Scheduling
5. Verified Creator Star Rating & Studio Review Engine (/api/studios/rate)
6. Founder Admin 1-Click Batch Payout Settlement (/api/payouts/settle-all) & New Studio Partner Onboarding (/api/studios/claim-or-create)
"""

import base64
import hashlib
import hmac
import json
import os
from datetime import datetime, timedelta
import server


class MockHandler(server.EvostudioHandler):
    """In-process HTTP handler harness for sandbox-safe testing without TCP socket binding."""

    def __init__(self, headers=None):
        self.response_status = 200
        self.response_data = None
        self.response_headers = {}
        self.headers = headers or {}

    def _send_json(self, data, status=200, headers=None):
        self.response_status = status
        self.response_data = data
        self.response_headers = headers or {}

    def _send_csv(self, csv_text, filename, status=200):
        self.response_status = status
        self.response_data = ("\ufeff" + csv_text).encode("utf-8")
        self.csv_filename = filename


def api_get_state(date_str=None, role=None, token=None):
    current_user = None
    if token:
        payload = server.verify_session_token(token)
        if payload:
            conn = server.get_db()
            row = conn.execute("SELECT * FROM users WHERE id = ?", (payload["uid"],)).fetchone()
            conn.close()
            if row:
                current_user = dict(row)
    return server.build_state_payload(date_str, role=role, current_user=current_user)


def api_post(endpoint, payload, expect_status=200, token=None, custom_headers=None):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    if custom_headers:
        headers.update(custom_headers)
    h = MockHandler(headers=headers)
    if endpoint == "/api/auth/login":
        h.handle_auth_login(payload)
    elif endpoint == "/api/auth/register":
        h.handle_auth_register(payload)
    elif endpoint == "/api/auth/logout":
        h.handle_auth_logout()
    elif endpoint == "/api/auth/me":
        h.handle_auth_me()
    elif endpoint == "/api/slots/toggle-block":
        h.handle_toggle_block(payload)
    elif endpoint == "/api/bookings/create":
        h.handle_create_booking(payload)
    elif endpoint == "/api/bookings/create-direct":
        h.handle_create_direct_booking(payload)
    elif endpoint == "/api/bookings/update-tracking":
        h.handle_update_booking_tracking(payload)
    elif endpoint == "/api/bookings/record-reminder":
        h.handle_record_payment_reminder(payload)
    elif endpoint == "/api/studio/customers/update":
        h.handle_studio_customers_update(payload)
    elif endpoint == "/api/studio/quotations/create":
        h.handle_studio_quotations_create(payload)
    elif endpoint == "/api/studio/quotations/update-status":
        h.handle_studio_quotations_update_status(payload)
    elif endpoint == "/api/studio/subscription/start-trial":
        h.handle_studio_subscription_start_trial(payload)
    elif endpoint == "/api/studio/subscription/create-order":
        h.handle_studio_subscription_create_order(payload)
    elif endpoint == "/api/studio/team/add":
        h.handle_studio_team_add(payload)
    elif endpoint == "/api/studio/team/update":
        h.handle_studio_team_update(payload)
    elif endpoint == "/api/studio/team/toggle-owner-engineer":
        h.handle_studio_team_toggle_owner_engineer(payload)
    elif endpoint == "/api/admin/studios/set-plan":
        h.handle_admin_set_plan(payload)
    elif endpoint == "/api/admin/studios/set-cashfree-vendor":
        h.handle_admin_set_cashfree_vendor(payload)
    elif endpoint == "/api/admin/studios/sync-cashfree-vendor":
        h.handle_admin_sync_cashfree_vendor(payload)
    elif endpoint == "/api/evotrap/register-lock":
        h.handle_evotrap_register_lock(payload)
    elif endpoint == "/api/public/create-pay-order":
        h.handle_public_create_pay_order(payload)
    elif endpoint == "/api/cart/checkout":
        h.handle_cart_checkout(payload)
    elif endpoint == "/api/bookings/status":
        h.handle_booking_status(payload)
    elif endpoint == "/api/bookings/dispute":
        h.handle_booking_dispute(payload)
    elif endpoint == "/api/bookings/check-in":
        h.handle_check_in(payload)
    elif endpoint == "/api/bookings/configure-delivery":
        h.handle_configure_delivery(payload)
    elif endpoint == "/api/bookings/pay-balance":
        h.handle_pay_booking_balance(payload)
    elif endpoint == "/api/payouts/settle":
        h.handle_settle_payout(payload)
    elif endpoint == "/api/payouts/settle-all":
        h.handle_settle_all_payouts(payload)
    elif endpoint == "/api/invoices/create":
        h.handle_create_invoice(payload)
    elif endpoint == "/api/invoices/mark-paid":
        h.handle_mark_invoice_paid(payload)
    elif endpoint == "/api/studios/upgrade-tier":
        h.handle_upgrade_tier(payload)
    elif endpoint == "/api/studios/update-tax-profile":
        h.handle_update_tax_profile(payload)
    elif endpoint == "/api/payments/create-order":
        h.handle_payments_create_order(payload)
    elif endpoint == "/api/payments/verify-order":
        h.handle_payments_verify_order(payload)
    elif endpoint == "/api/payments/webhook":
        h.handle_payments_webhook(payload)
    elif endpoint == "/api/studios/rate":
        h.handle_rate_studio(payload)
    elif endpoint == "/api/studios/upload-photo":
        h.handle_upload_studio_photo(payload)
    elif endpoint == "/api/studios/update-profile":
        h.handle_update_studio_profile(payload)
    elif endpoint == "/api/studios/rooms/upsert":
        h.handle_upsert_studio_room(payload)
    elif endpoint == "/api/account/delete":
        h.handle_account_delete(payload)
    elif endpoint == "/api/admin/studios/delete":
        h.handle_admin_delete_studio(payload)
    elif endpoint == "/api/studios/claim-or-create":
        h.handle_claim_or_create_studio(payload)
    elif endpoint == "/api/admin/toggle-verify":
        h.handle_admin_toggle_verify(payload)
    elif endpoint == "/api/support/tickets/create":
        h.handle_support_create_ticket(payload)
    elif endpoint == "/api/admin/support-tickets/update":
        h.handle_admin_update_support_ticket(payload)
    else:
        raise ValueError(f"Unknown endpoint {endpoint}")
    assert h.response_status == expect_status, f"Endpoint {endpoint} returned {h.response_status}, expected {expect_status}: {h.response_data}"
    return h.response_data


def run_tests():
    if os.path.exists(server.DB_PATH):
        os.remove(server.DB_PATH)
    server.init_db()

    # 1. Verify initial state, Default-Open Slot Grid, and seeded Studio Reviews
    state = api_get_state()
    assert len(state["studios"]) >= 4, "Should seed 4 Chennai studios"
    assert len(state["token_payouts"]) >= 3, "Should seed T+1 token payouts"
    assert len(state["studio_reviews"]) >= 4, "Should seed verified creator reviews"

    # 1b. Verify Users Table & Salted SHA-256 PIN Hashes
    conn = server.get_db()
    users = conn.execute("SELECT id, name, phone, pin_hash, role, studio_id, staff_role FROM users").fetchall()
    conn.close()
    assert len(users) == 9, f"Expected 9 seeded accounts, found {len(users)}"
    for u in users:
        assert "$" in u["pin_hash"], f"User {u['id']} pin_hash should be salted with salt$hash"

    # 1c. Verify Authentication Endpoints (/api/auth/login, /api/auth/me, /api/auth/logout)
    # Wrong PIN returns 401
    api_post("/api/auth/login", {"phone": "9840122334", "pin": "0000"}, expect_status=401)

    # Valid Creator Login
    c_login = api_post("/api/auth/login", {"phone": "9840122334", "pin": "2334", "expected_role": "creator"}, expect_status=200)
    creator_token = c_login["token"]
    assert c_login["user"]["role"] == "creator"
    assert "pin_hash" not in c_login["user"]

    # Valid Studio 1 Engineer Login
    eng_login = api_post("/api/auth/login", {"phone": "9840011099", "pin": "1099", "expected_role": "studio"}, expect_status=200)
    stu1_eng_token = eng_login["token"]
    assert eng_login["user"]["role"] == "studio"
    assert eng_login["user"]["staff_role"] == "engineer"
    assert server.resolve_studio_id(eng_login["user"]["studio_id"]) == "stu-1"

    # Valid Studio 1 Owner Login
    stu1_owner_login = api_post("/api/auth/login", {"phone": "9840011001", "pin": "1001", "expected_role": "studio"}, expect_status=200)
    stu1_owner_token = stu1_owner_login["token"]
    assert stu1_owner_login["user"]["staff_role"] == "owner"

    # Valid Studio 2 Owner Login
    stu2_owner_login = api_post("/api/auth/login", {"phone": "9840022002", "pin": "2002", "expected_role": "studio"}, expect_status=200)
    stu2_owner_token = stu2_owner_login["token"]

    # Valid Studio 4 Owner Login
    stu4_owner_login = api_post("/api/auth/login", {"phone": "9840044004", "pin": "4404", "expected_role": "studio"}, expect_status=200)
    stu4_owner_token = stu4_owner_login["token"]

    # Valid Founder Admin Login
    admin_login = api_post("/api/auth/login", {"phone": "9840000000", "pin": "9999", "expected_role": "admin"}, expect_status=200)
    admin_token = admin_login["token"]
    assert admin_login["user"]["role"] == "admin"

    # Verify /api/auth/me
    me_resp = api_post("/api/auth/me", {}, token=stu1_eng_token, expect_status=200)
    assert me_resp["authenticated"] is True
    assert me_resp["user"]["staff_role"] == "engineer"

    unauth_me = api_post("/api/auth/me", {}, token=None, expect_status=200)
    assert unauth_me["authenticated"] is False

    # 1d. Verify Server-Side Gating: master_url & handoff_voucher are hidden from Creator until payment
    creator_state = api_get_state(role="creator", token=creator_token)
    bk101_creator = [b for b in creator_state["bookings"] if b["id"] == "bk-101"][0]
    bk102_creator = [b for b in creator_state["bookings"] if b["id"] == "bk-102"][0]
    bk103_creator = [b for b in creator_state["bookings"] if b["id"] == "bk-103"][0]
    assert bk101_creator["master_url"] is None, "Unpaid confirmed booking must redact master_url"
    assert bk101_creator["handoff_voucher"] is None, "Unpaid confirmed booking must redact handoff_voucher"
    assert bk102_creator["master_url"] is None, "Unpaid requested booking must redact master_url"
    assert bk102_creator["handoff_voucher"] is None, "Unpaid requested booking must redact handoff_voucher"
    assert bk103_creator["master_url"] is not None, "Completed booking must reveal master_url"
    assert bk103_creator["handoff_voucher"] == "EVO-7741-6W2N-9R4K-8P1M", "Completed booking must reveal release key"

    # Gating check: Querying with ?role=studio WITHOUT an authenticated studio session MUST NOT reveal vouchers
    unauth_studio_state = api_get_state(role="studio", token=None)
    bk101_unauth = [b for b in unauth_studio_state["bookings"] if b["id"] == "bk-101"][0]
    assert bk101_unauth["master_url"] is None, "Unauthenticated query with ?role=studio must NOT bypass security"
    assert bk101_unauth["handoff_voucher"] is None, "Unauthenticated query with ?role=studio must NOT reveal voucher"

    # Authenticated Studio 1 session sees the configured links & vouchers for Studio 1
    studio_state = api_get_state(token=stu1_owner_token)
    bk101_studio = [b for b in studio_state["bookings"] if b["id"] == "bk-101"][0]
    assert bk101_studio["master_url"] is not None
    assert bk101_studio["handoff_voucher"] == "EVO-8810-9K4M-7X2W-5B3Q"

    # Cross-studio check: Studio 2 session sees Studio 2 bookings but CANNOT see Studio 1 unreleased vouchers
    studio2_state = api_get_state(token=stu2_owner_token)
    bk101_from_stu2 = [b for b in studio2_state["bookings"] if b["id"] == "bk-101"][0]
    assert bk101_from_stu2["handoff_voucher"] is None, "Studio 2 must NOT see Studio 1 unreleased handoff voucher"

    # 2. Verify Pro Studio (stu-1) Multi-Date Calendar Slot Blocking & Unblocking works on future dates
    future_date = (datetime.now() + timedelta(days=3)).strftime("%Y-%m-%d")
    blocked_future = api_post(
        "/api/slots/toggle-block",
        {
            "studio_id": "stu-1",
            "room_id": "rm-101",
            "slot_date": future_date,
            "slot_hour": 14,
            "reason": "Blocked via Multi-Date Studio Calendar",
        },
    )
    slot_14_future = [s for s in blocked_future["studios"][0]["rooms"][0]["slot_grid"] if s["hour"] == 14][0]
    assert slot_14_future["status"] == "blocked"

    unblocked_future = api_post(
        "/api/slots/toggle-block",
        {
            "studio_id": "stu-1",
            "room_id": "rm-101",
            "slot_date": future_date,
            "slot_hour": 14,
        },
    )
    slot_14_reopened = [s for s in unblocked_future["studios"][0]["rooms"][0]["slot_grid"] if s["hour"] == 14][0]
    assert slot_14_reopened["status"] == "available"

    # 3. Verify Free Tier Studio (stu-4) Calendar & Slot Blocker is FREE (HTTP 200)
    api_post(
        "/api/slots/toggle-block",
        {
            "studio_id": "stu-4",
            "room_id": "rm-401",
            "slot_date": state["selected_date"],
            "slot_hour": 9,
        },
        expect_status=200,
    )
    api_post(
        "/api/slots/toggle-block",
        {
            "studio_id": "stu-4",
            "room_id": "rm-401",
            "slot_date": state["selected_date"],
            "slot_hour": 9,
        },
        expect_status=200,
    )

    # 4. Verify Free Tier Studio (stu-4) 1-hour booking cap & auto-lock for today while tomorrow stays open
    api_post(
        "/api/cart/checkout",
        {
            "creator_name": "Karthik Subbaraj",
            "creator_phone": "+91 98401 22334",
            "creator_project": "2-Hour Attempt on Free Studio",
            "selected_date": state["selected_date"],
            "items": [
                {
                    "studio_id": "stu-4",
                    "room_id": "rm-401",
                    "slot_date": state["selected_date"],
                    "slot_hours": [10, 11],
                }
            ],
        },
        expect_status=409,
    )

    after_free_bk = api_post(
        "/api/cart/checkout",
        {
            "creator_name": "Karthik Subbaraj",
            "creator_phone": "+91 98401 22334",
            "creator_project": "Alwarpet 1-Hr Preview Screening",
            "selected_date": state["selected_date"],
            "items": [
                {
                    "studio_id": "stu-4",
                    "room_id": "rm-401",
                    "slot_date": state["selected_date"],
                    "slot_hours": [10],
                }
            ],
        },
    )
    stu4_after = [s for s in after_free_bk["studios"] if s["id"] == "stu-4"][0]
    assert stu4_after["free_daily_limit_reached"] is True
    assert stu4_after["total_available_slots"] == 0
    new_bk = [b for b in after_free_bk["bookings"] if b["creator_project"] == "Alwarpet 1-Hr Preview Screening"][0]
    assert len(new_bk["check_in_pin"]) == 4, "Newly booked session must auto-generate 4-digit arrival PIN"
    assert new_bk["handoff_voucher"] is None, "Newly booked session must hide voucher from Creator view before payment"

    # Unauthenticated state query does NOT reveal voucher
    new_bk_unauth = [b for b in api_get_state(role="studio")["bookings"] if b["creator_project"] == "Alwarpet 1-Hr Preview Screening"][0]
    assert new_bk_unauth["handoff_voucher"] is None, "Unauthenticated state query must redact voucher"

    # Authenticated Studio 4 user sees the voucher
    new_bk_stu4 = [b for b in api_get_state(token=stu4_owner_token)["bookings"] if b["creator_project"] == "Alwarpet 1-Hr Preview Screening"][0]
    assert new_bk_stu4["handoff_voucher"].startswith("EVO-"), "Newly booked session must auto-generate 14-char voucher in studio view"

    # 4b. Verify 4-Digit Studio Arrival Check-In PIN Verification (/api/bookings/check-in)
    # Unauthenticated returns 401
    api_post(
        "/api/bookings/check-in",
        {"booking_id": "bk-102", "pin": "3815"},
        expect_status=401,
    )
    # Cross-studio (Studio 2 trying to check in Studio 1 booking) returns 403
    api_post(
        "/api/bookings/check-in",
        {"booking_id": "bk-102", "pin": "3815"},
        token=stu2_owner_token,
        expect_status=403,
    )
    # Wrong PIN returns 400
    api_post(
        "/api/bookings/check-in",
        {"booking_id": "bk-102", "pin": "0000"},
        token=stu1_eng_token,
        expect_status=400,
    )
    # Right PIN (3815) with Studio 1 Engineer token marks checked_in = 1 and status confirmed (200)
    checked_in_state = api_post(
        "/api/bookings/check-in",
        {"booking_id": "bk-102", "pin": "3815"},
        token=stu1_eng_token,
        expect_status=200,
    )
    bk102_checked = [b for b in checked_in_state["bookings"] if b["id"] == "bk-102"][0]
    assert bk102_checked["checked_in"] == 1
    assert bk102_checked["status"] == "checked_in"
    assert bk102_checked["room_name"] == "ADR / Dubbing Booth 1"
    assert "ADR / Dubbing Booth 1" in bk102_checked["slot_summary"]

    # Pay-to-Release Gate: paying balance while 'checked_in' (before Deliver Output & Bill) must fail with 400
    api_post(
        "/api/bookings/pay-balance",
        {"booking_id": "bk-102", "selected_date": state["selected_date"]},
        expect_status=400,
    )

    # Creator state before completion must strip master_url, handoff_voucher, and kdm_key
    creator_state_before = api_get_state(role="creator", token=creator_token)
    bk101_locked = [b for b in creator_state_before["bookings"] if b["id"] == "bk-101"][0]
    assert bk101_locked["master_url"] is None, "master_url must be stripped before payment"
    assert bk101_locked["handoff_voucher"] is None, "handoff_voucher must be stripped before payment"
    assert bk101_locked["kdm_key"] is None, "kdm_key must be stripped before payment"
    assert bk101_locked["room_name"] == "Atmos Mix Stage A"
    assert "Atmos Mix Stage A" in bk101_locked["slot_summary"]

    # 5. Verify Editable Final Session Bill (Overtime Hours) & Pay-to-Release
    bk101_before = [b for b in state["bookings"] if b["id"] == "bk-101"][0]
    assert bk101_before["balance_due"] == 8748  # (8100 + 18% GST 1458) - 810 token
    assert bk101_before["remaining_balance"] == 8748

    # Configure delivery: unauthenticated returns 401
    api_post(
        "/api/bookings/configure-delivery",
        {"booking_id": "bk-101", "adjusted_total_amount": 10500},
        expect_status=401,
    )
    # Configure delivery: cross-studio returns 403
    api_post(
        "/api/bookings/configure-delivery",
        {"booking_id": "bk-101", "adjusted_total_amount": 10500},
        token=stu2_owner_token,
        expect_status=403,
    )
    # Studio 1 Engineer adjusts total bill for +2 hours Atmos overtime (from ₹8,100 to ₹10,500)
    adjusted_state = api_post(
        "/api/bookings/configure-delivery",
        {
            "booking_id": "bk-101",
            "adjusted_total_amount": 10500,
            "overtime_notes": "+2 Hrs Dolby Atmos Stem QC Overtime",
            "delivery_mode": "cloud_link",
            "delivery_file_label": "Kadaloram_Trailer_Atmos_7.1.4_Master_V2 (21.2 GB)",
            "preview_url": "https://vimeo.com/showcase/atmos-reel",
            "master_url": "https://drive.google.com/drive/folders/kadaloram-master-v2",
        },
        token=stu1_eng_token,
        expect_status=200,
    )
    bk101_adj = [b for b in adjusted_state["bookings"] if b["id"] == "bk-101"][0]
    assert bk101_adj["estimated_amount"] == 10500
    assert bk101_adj["final_subtotal"] == 10500
    assert bk101_adj["gst_amount"] == 1890
    assert bk101_adj["gross_total"] == 12390
    assert bk101_adj["remaining_balance"] == 11580  # (10500 + 1890) - 810
    assert bk101_adj["balance_due"] == 11580
    assert bk101_adj["final_bill_approved"] == 1
    assert bk101_adj["status"] == "delivery_ready"

    inv_1002_adj = [i for i in adjusted_state["invoices"] if i["booking_id"] == "bk-101"][0]
    assert inv_1002_adj["subtotal"] - inv_1002_adj["discount_amount"] == 10500
    assert inv_1002_adj["gst_amount"] == 1890
    assert inv_1002_adj["gross_total"] == 12390
    assert inv_1002_adj["net_payable"] == 11580

    # Creator pays the adjusted final balance
    after_pay_bal = api_post(
        "/api/bookings/pay-balance",
        {"booking_id": "bk-101", "selected_date": state["selected_date"]},
    )
    bk101_after = [b for b in after_pay_bal["bookings"] if b["id"] == "bk-101"][0]
    assert bk101_after["balance_due"] == 0
    assert bk101_after["status"] == "completed"
    assert after_pay_bal["points_just_awarded"] > 0
    assert after_pay_bal["unlocked_master_url"] == "https://drive.google.com/drive/folders/kadaloram-master-v2"
    assert after_pay_bal["unlocked_handoff_voucher"] is not None

    # Now creator can see the unlocked release key and master link in /api/state
    creator_state_after = api_get_state(role="creator", token=creator_token)
    bk101_unlocked = [b for b in creator_state_after["bookings"] if b["id"] == "bk-101"][0]
    assert bk101_unlocked["master_url"] == "https://drive.google.com/drive/folders/kadaloram-master-v2"
    assert bk101_unlocked["handoff_voucher"] is not None
    assert bk101_unlocked["kdm_key"] == bk101_unlocked["handoff_voucher"]

    # Verify exact invoice math on inv-1002 (bk-101)
    inv_1002 = [i for i in creator_state_after["invoices"] if i["booking_id"] == "bk-101"][0]
    assert inv_1002["token_paid"] == 810, f"Expected token_paid 810, got {inv_1002['token_paid']}"
    assert inv_1002["advance_paid"] == 810, f"Expected advance_paid 810, got {inv_1002['advance_paid']}"
    expected_gross = inv_1002["total_amount"]
    assert inv_1002["gross_total"] == expected_gross
    assert inv_1002["balance_paid"] == expected_gross - 810 - inv_1002["tds_amount"]

    # 6. Verify Creator Star Rating & Review Submission (/api/studios/rate)
    after_rate = api_post(
        "/api/studios/rate",
        {
            "studio_id": "stu-1",
            "booking_id": "bk-101",
            "creator_name": "Karthik Subbaraj",
            "creator_role": "Independent Filmmaker & Showrunner",
            "project_title": "Feature Film 'Kadaloram' — Theatrical Trailer Atmos Mix",
            "rating": 5,
            "comment": "Fantastic Atmos 7.1.4 translation and seamless 90% in-app completion checkout!",
        },
    )
    stu1_rated = [s for s in after_rate["studios"] if s["id"] == "stu-1"][0]
    assert stu1_rated["review_count"] == 39
    assert any("seamless 90% in-app completion" in r["comment"] for r in after_rate["studio_reviews"])

    # 7. Verify RBAC on /api/studios/upgrade-tier (Engineer blocked 403, Owner allowed 200)
    api_post(
        "/api/studios/upgrade-tier",
        {"studio_id": "stu-1", "tier": "free"},
        token=stu1_eng_token,
        expect_status=403,
    )
    api_post(
        "/api/studios/upgrade-tier",
        {"studio_id": "stu-1", "tier": "pro_saas"},
        token=stu1_owner_token,
        expect_status=200,
    )

    # 8. Verify Admin-Only Endpoints (/api/admin/toggle-verify & /api/payouts/settle-all)
    # Toggle Verify: unauthenticated 401, creator 403, admin 200
    api_post("/api/admin/toggle-verify", {"studio_id": "stu-1"}, expect_status=401)
    api_post("/api/admin/toggle-verify", {"studio_id": "stu-1"}, token=creator_token, expect_status=403)
    api_post("/api/admin/toggle-verify", {"studio_id": "stu-1"}, token=admin_token, expect_status=200)

    # Batch Settlement: unauthenticated 401, creator 403, admin 200
    api_post("/api/payouts/settle-all", {}, expect_status=401)
    api_post("/api/payouts/settle-all", {}, token=creator_token, expect_status=403)
    after_batch_settle = api_post("/api/payouts/settle-all", {}, token=admin_token, expect_status=200)
    pending_payouts = [p for p in after_batch_settle["token_payouts"] if p["status"] == "scheduled_t1"]
    assert len(pending_payouts) == 0, "All scheduled payouts should be settled"

    # 9. Verify New Studio Signup from Login Page (/api/studios/claim-or-create)
    after_signup = api_post(
        "/api/studios/claim-or-create",
        {
            "name": "Mylapore Acoustic Scoring Stage",
            "locality": "Alwarpet",
            "primary_service": "Dolby Atmos Mixing",
            "hourly_rate": 2800,
            "phone": "+91 98400 77889",
            "bank_account_label": "HDFC Bank Mylapore •••• 7788 (IFSC: HDFC0001204)",
            "subscription_tier": "pro_saas",
            "gst_registered": 1,
            "gstin": "33AABCS8821M1Z5",
        },
    )
    assert after_signup.get("created_studio_id") is not None
    assert any(s["name"] == "Mylapore Acoustic Scoring Stage" for s in after_signup["studios"])

    # 10. Verify GST vs Non-GST Invoicing (stu-4 Non-GST vs stu-1 GST)
    # Upgrade stu-4 to pro_saas so it can issue invoices
    api_post(
        "/api/studios/upgrade-tier",
        {"studio_id": "stu-4", "tier": "pro_saas"},
        token=stu4_owner_token,
        expect_status=200,
    )
    inv_stu4 = api_post(
        "/api/invoices/create",
        {
            "studio_id": "stu-4",
            "client_name": "Test Client Non-GST",
            "client_phone": "+91 98401 22334",
            "project_title": "Indie Doc Short",
            "room_name": "25-Seater 4K Atmos Preview Theatre",
            "hours_or_shifts": "2 Hours",
            "subtotal": 9000,
            "discount_amount": 0,
            "advance_paid": 900,
            "selected_date": state["selected_date"],
        },
        token=stu4_owner_token,
        expect_status=200,
    )
    inv4 = [i for i in inv_stu4["invoices"] if i["client_name"] == "Test Client Non-GST"][0]
    assert inv4["gst_amount"] == 0, f"Non-GST studio must have gst_amount == 0, got {inv4['gst_amount']}"
    assert inv4["gst_percentage"] == 0.0, f"Non-GST studio must have gst_percentage == 0.0, got {inv4['gst_percentage']}"
    assert inv4["is_bill_of_supply"] == 1, f"Non-GST studio must set is_bill_of_supply == 1, got {inv4['is_bill_of_supply']}"

    inv_stu1 = api_post(
        "/api/invoices/create",
        {
            "studio_id": "stu-1",
            "client_name": "Test Client GST",
            "client_phone": "+91 98401 22334",
            "project_title": "Feature Atmos Dub",
            "room_name": "Atmos Mix Stage A",
            "hours_or_shifts": "2 Hours",
            "subtotal": 10000,
            "discount_amount": 1000,
            "gst_percentage": 18.0,
            "advance_paid": 900,
            "selected_date": state["selected_date"],
        },
        token=stu1_owner_token,
        expect_status=200,
    )
    inv1 = [i for i in inv_stu1["invoices"] if i["client_name"] == "Test Client GST"][0]
    assert inv1["gst_amount"] == round(9000 * 0.18), f"GST studio must have 18% GST (1620), got {inv1['gst_amount']}"
    assert inv1["is_bill_of_supply"] == 0

    # 11. Verify /api/studios/update-tax-profile & RBAC
    api_post("/api/studios/update-tax-profile", {"studio_id": "stu-1", "gst_registered": 0}, expect_status=401)
    api_post("/api/studios/update-tax-profile", {"studio_id": "stu-1", "gst_registered": 0}, token=stu1_eng_token, expect_status=403)
    res_tax = api_post("/api/studios/update-tax-profile", {"studio_id": "stu-1", "gst_registered": 0, "gstin": ""}, token=stu1_owner_token, expect_status=200)
    assert res_tax["studio"]["gst_registered"] == 0
    res_tax2 = api_post("/api/studios/update-tax-profile", {"studio_id": "stu-1", "gst_registered": 1, "gstin": "33AABCK4829L1Z5"}, token=stu1_owner_token, expect_status=200)
    assert res_tax2["studio"]["gst_registered"] == 1
    assert res_tax2["studio"]["gstin"] == "33AABCK4829L1Z5"

    # 12. Verify Corporate Net-of-TDS Balance Settlement
    api_post(
        "/api/bookings/configure-delivery",
        {
            "booking_id": "bk-102",
            "delivery_mode": "cloud_link",
            "delivery_file_label": "MadrasNights_Ep3_Stems.zip",
            "preview_url": "https://vimeo.com/showcase/madrasnights",
            "master_url": "https://drive.google.com/drive/folders/madrasnights-stems",
            "overtime_notes": "All stems checked",
        },
        token=stu1_eng_token,
        expect_status=200,
    )
    after_tds_pay = api_post(
        "/api/bookings/pay-balance",
        {
            "booking_id": "bk-102",
            "tds_rate": 0.10,
            "tds_pan": "AABCN9912K",
            "selected_date": state["selected_date"],
        },
        expect_status=200,
    )
    bk102_after = [b for b in after_tds_pay["bookings"] if b["id"] == "bk-102"][0]
    assert bk102_after["status"] == "completed"
    assert bk102_after["paid_net_of_tds"] == 1
    assert bk102_after["tds_rate"] == 0.10
    assert bk102_after["tds_amount"] == 180
    assert bk102_after["tds_pan"] == "AABCN9912K"
    assert after_tds_pay["unlocked_master_url"] == "https://drive.google.com/drive/folders/madrasnights-stems"
    assert after_tds_pay["unlocked_handoff_voucher"] is not None

    # 13. Verify Cashfree Webhook & Easy Split Settlement (/api/payments/webhook)
    webhook_secret = "cf_whsec_evostudio_dev_secret_2026"
    test_payment_id = "cf_pay_test_wh_9911"
    webhook_ts = "1733550000000"
    webhook_body = {
        "type": "PAYMENT_SUCCESS_WEBHOOK",
        "event_time": "2026-12-07T11:50:00+05:30",
        "data": {
            "order": {
                "order_id": "order_evo_801",
                "order_amount": 2500.00,
                "order_currency": "INR",
                "order_tags": {
                    "booking_id": "bk-101",
                    "booking_code": "EVO-2026-801",
                },
            },
            "payment": {
                "cf_payment_id": test_payment_id,
                "payment_amount": 2500.00,
                "payment_currency": "INR",
                "payment_status": "SUCCESS",
            },
        },
    }
    raw_json = json.dumps(webhook_body, separators=(",", ":"))
    raw_bytes = raw_json.encode("utf-8")
    valid_sig = base64.b64encode(
        hmac.new(webhook_secret.encode("utf-8"), webhook_ts.encode("utf-8") + raw_bytes, hashlib.sha256).digest()
    ).decode("utf-8")

    # Reject invalid signature (401)
    api_post(
        "/api/payments/webhook",
        webhook_body,
        expect_status=401,
        custom_headers={"x-webhook-timestamp": webhook_ts, "x-webhook-signature": "invalid_sig_abc123"},
    )

    # Process valid signature (200)
    wh_res = api_post(
        "/api/payments/webhook",
        webhook_body,
        expect_status=200,
        custom_headers={"x-webhook-timestamp": webhook_ts, "x-webhook-signature": valid_sig},
    )
    assert wh_res["status"] == "processed"
    assert wh_res["payment_id"] == test_payment_id

    # Verify Cashfree Easy Split metadata in payouts table
    conn = server.get_db()
    po_row = conn.execute("SELECT * FROM payouts WHERE id = ?", (f"payout-{test_payment_id}",)).fetchone()
    conn.close()
    assert po_row is not None
    assert po_row["easy_split_transfer_id"].startswith("cf_split_")
    assert po_row["cashfree_vendor_id"].startswith("cf_vendor_")
    assert po_row["studio_payout_amount"] > 0
    assert po_row["platform_fee_amount"] > 0

    # Replay of identical payment_id -> deduplicated (200, duplicate=True)
    wh_replay = api_post(
        "/api/payments/webhook",
        webhook_body,
        expect_status=200,
        custom_headers={"x-webhook-timestamp": webhook_ts, "x-webhook-signature": valid_sig},
    )
    assert wh_replay.get("duplicate") is True

    # 14. Verify Post-Production Shift & Overnight Booking (Overnight DI / Atmos Shift)
    next_day_iso = (datetime.strptime(state["selected_date"], "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%d")
    overnight_bk_res = api_post(
        "/api/cart/checkout",
        {
            "creator_name": "Karthik Subbaraj",
            "creator_phone": "+91 98401 22334",
            "creator_project": "Kadaloram Overnight Atmos Shift",
            "selected_date": state["selected_date"],
            "items": [
                {
                    "studio_id": "stu-1",
                    "room_id": "rm-101",
                    "slot_date": state["selected_date"],
                    "slot_hours": [21, 22, 23, 0, 1, 2, 3, 4],
                    "booking_mode": "shift",
                    "shift_id": "overnight",
                    "shift_name": "Overnight DI / Atmos Shift (8h: 21:00–05:00 next day)",
                }
            ],
        },
        expect_status=200,
    )
    overnight_bk = [b for b in overnight_bk_res["bookings"] if b["creator_project"] == "Kadaloram Overnight Atmos Shift"][0]
    assert overnight_bk["booking_mode"] == "shift"
    assert "Overnight" in overnight_bk["shift_name"]
    assert overnight_bk["subtotal_amount"] >= 16500

    # Verify slots were reserved in room_slots on both date D (hours 21..23) and date D+1 (hours 0..4)
    conn = server.get_db()
    d1_held_slots = [r["slot_hour"] for r in conn.execute(
        "SELECT slot_hour FROM room_slots WHERE room_id = 'rm-101' AND slot_date = ? AND slot_hour IN (21, 22, 23)",
        (state["selected_date"],),
    ).fetchall()]
    d2_held_slots = [r["slot_hour"] for r in conn.execute(
        "SELECT slot_hour FROM room_slots WHERE room_id = 'rm-101' AND slot_date = ? AND slot_hour IN (0, 1, 2, 3, 4)",
        (next_day_iso,),
    ).fetchall()]
    conn.close()
    assert sorted(d1_held_slots) == [21, 22, 23], "Overnight shift must hold hours 21, 22, 23 on Day 1"
    assert sorted(d2_held_slots) == [0, 1, 2, 3, 4], "Overnight shift must hold hours 0..4 on Day 2"

    # Conflicting booking on Day 2 during the overnight hours (e.g. 02:00) must return 409 Conflict
    api_post(
        "/api/cart/checkout",
        {
            "creator_name": "Ananya Ramesh",
            "creator_phone": "+91 98409 77881",
            "creator_project": "Conflicting Early Morning ADR",
            "selected_date": next_day_iso,
            "items": [
                {
                    "studio_id": "stu-1",
                    "room_id": "rm-101",
                    "slot_date": next_day_iso,
                    "slot_hours": [2, 3],
                }
            ],
        },
        expect_status=409,
    )

    # 15. Verify Engineer Resource Scheduling & Overlap Conflict (409)
    # Book engineer Arun Kumar (eng-1) in room rm-102
    api_post(
        "/api/cart/checkout",
        {
            "creator_name": "Karthik Subbaraj",
            "creator_phone": "+91 98401 22334",
            "creator_project": "Dubbing Session with Arun Kumar",
            "selected_date": state["selected_date"],
            "items": [
                {
                    "studio_id": "stu-1",
                    "room_id": "rm-102",
                    "slot_date": state["selected_date"],
                    "slot_hours": [16, 17],
                    "engineer_id": "eng-1",
                }
            ],
        },
        expect_status=200,
    )

    # Attempting to double-book Arun Kumar (eng-1) in a different room (rm-103) at overlapping hour 17 must return 409 Conflict
    eng_conflict = api_post(
        "/api/cart/checkout",
        {
            "creator_name": "Ananya Ramesh",
            "creator_phone": "+91 98409 77881",
            "creator_project": "Foley Session Attempt with Double-Booked Engineer",
            "selected_date": state["selected_date"],
            "items": [
                {
                    "studio_id": "stu-1",
                    "room_id": "rm-103",
                    "slot_date": state["selected_date"],
                    "slot_hours": [17, 18],
                    "engineer_id": "eng-1",
                }
            ],
        },
        expect_status=409,
    )
    assert "Arun Kumar is already booked" in eng_conflict["error"]

    # 16. Verify PostgreSQL Overlap-Proof Constraints & RLS in supabase/schema.sql
    schema_path = os.path.join(os.path.dirname(__file__), "supabase", "schema.sql")
    with open(schema_path, "r", encoding="utf-8") as f:
        schema_sql = f.read()

    assert "CREATE EXTENSION IF NOT EXISTS btree_gist;" in schema_sql, "schema.sql must enable btree_gist extension"
    assert "EXCLUDE USING gist" in schema_sql, "schema.sql must use EXCLUDE USING gist"
    assert "room_id WITH =" in schema_sql and "slot_range WITH &&" in schema_sql, "schema.sql must enforce EXCLUDE USING gist on room_id"
    assert "engineer_id WITH =" in schema_sql and "slot_range WITH &&" in schema_sql, "schema.sql must enforce EXCLUDE USING gist on engineer_id"
    assert "ALTER TABLE bookings ENABLE ROW LEVEL SECURITY;" in schema_sql, "schema.sql must enable RLS on bookings"
    assert "ALTER TABLE deliverables ENABLE ROW LEVEL SECURITY;" in schema_sql, "schema.sql must enable RLS on deliverables"

    # 17. Verify Tamil / English (தமிழ் / EN) Toggle & 1-Click WhatsApp Sharing Integration
    html_path = os.path.join(server.PUBLIC_DIR, "index.html")
    with open(html_path, "r", encoding="utf-8") as f:
        index_html = f.read()

    assert 'id="headerLangToggleBtn"' in index_html, "index.html must have headerLangToggleBtn for Tamil/English toggle"
    assert "toggleLanguage()" in index_html, "headerLangToggleBtn must call toggleLanguage()"

    app_js_path = os.path.join(server.PUBLIC_DIR, "app.js")
    with open(app_js_path, "r", encoding="utf-8") as f:
        app_js = f.read()

    assert "const I18N = {" in app_js, "app.js must define I18N dictionary"
    assert "CURRENT_LANG" in app_js, "app.js must track CURRENT_LANG"
    assert "evostudio_lang" in app_js, "app.js must persist language in localStorage under evostudio_lang"
    assert "toggleLanguage()" in app_js, "app.js must define toggleLanguage()"

    # Verify essential Tamil i18n keys
    for req_key in [
        "mode_hourly",
        "mode_shift",
        "share_studio_wa",
        "wa_payment_preview",
        "send_pin_wa",
        "checkin_pin_label",
        "checkin_pin_desc",
        "checkin_verify_btn",
        "verified_checkin",
        "cart_confirm_btn",
    ]:
        assert f"{req_key}:" in app_js, f"app.js I18N dictionary must include key '{req_key}'"

    # Verify WhatsApp action helpers
    assert "function shareStudioOnWhatsApp" in app_js, "app.js must define shareStudioOnWhatsApp helper"
    assert "function sendWhatsAppPaymentPreviewLink" in app_js, "app.js must define sendWhatsAppPaymentPreviewLink helper"
    assert "function sendCheckInPinViaWhatsApp" in app_js, "app.js must define sendCheckInPinViaWhatsApp helper"
    assert "https://wa.me/" in app_js, "app.js must construct https://wa.me/ links"

    # Verify WhatsApp ?studio=<slug> deep-link handling in handleInitialRoute
    assert "params.get('studio')" in app_js or 'params.get("studio")' in app_js, "handleInitialRoute must parse ?studio= query param"
    assert "openStudioShowcaseBySlug" in app_js, "handleInitialRoute must navigate directly to shared studio"

    # Verify Studio Photo Upload (/api/studios/upload-photo) RBAC + File Save
    stu1_id = stu1_owner_login["user"]["studio_id"]
    tiny_png_b64 = base64.b64encode(
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
    ).decode("ascii")
    # Unauthenticated -> 401
    api_post("/api/studios/upload-photo", {
        "studio_id": stu1_id,
        "filename": "room.png",
        "image_base64": tiny_png_b64,
        "caption": "Atmos Suite",
    }, expect_status=401)
    # Creator -> 403
    api_post("/api/studios/upload-photo", {
        "studio_id": stu1_id,
        "filename": "room.png",
        "image_base64": tiny_png_b64,
        "caption": "Atmos Suite",
    }, expect_status=403, token=creator_token)
    # Studio 2 Owner uploading for Studio 1 -> 403
    api_post("/api/studios/upload-photo", {
        "studio_id": stu1_id,
        "filename": "room.png",
        "image_base64": tiny_png_b64,
        "caption": "Atmos Suite",
    }, expect_status=403, token=stu2_owner_token)
    # Invalid extension -> 400
    api_post("/api/studios/upload-photo", {
        "studio_id": stu1_id,
        "filename": "bad.gif",
        "image_base64": tiny_png_b64,
    }, expect_status=400, token=stu1_owner_token)
    # Studio 1 Engineer valid upload -> 200 & saved to public/uploads/
    up_res = api_post("/api/studios/upload-photo", {
        "studio_id": stu1_id,
        "filename": "console_room.png",
        "image_base64": tiny_png_b64,
        "caption": "Dolby Atmos Console",
    }, expect_status=200, token=stu1_eng_token)
    uploaded_url = up_res.get("uploaded_photo_url", "")
    assert uploaded_url.startswith("/uploads/"), f"Expected /uploads/ prefix, got {uploaded_url}"
    saved_disk_path = os.path.join(server.PUBLIC_DIR, uploaded_url.lstrip("/"))
    assert os.path.exists(saved_disk_path), f"Uploaded file not found at {saved_disk_path}"
    st1 = next(s for s in up_res["studios"] if s["id"] == stu1_id)
    assert uploaded_url in st1["studio_photos"], "Uploaded URL must be appended to studio_photos"
    os.remove(saved_disk_path)

    # 8. Cloud Readiness: GET /api/health, public/robots.txt, and noindex meta tags
    health_handler = MockHandler()
    health_handler.path = "/api/health"
    health_handler.do_GET()
    assert health_handler.response_status == 200, f"Expected 200 from /api/health, got {health_handler.response_status}"
    assert health_handler.response_data == {
        "ok": True,
        "service": "evostudio",
        "db": "connected",
        "backend": "sqlite",
        "env": server.EVOSTUDIO_ENV,
        "storage": "supabase" if server.supabase_storage_enabled() else "local",
    }, f"Unexpected /api/health payload: {health_handler.response_data}"

    robots_path = os.path.join(server.PUBLIC_DIR, "robots.txt")
    assert os.path.exists(robots_path), "public/robots.txt must exist"
    with open(robots_path, "r", encoding="utf-8") as rf:
        robots_txt = rf.read()
    for required_line in ["Allow: /", "Allow: /s/*", "Disallow: /admin.html", "Disallow: /evotrap.html", "Disallow: /api/"]:
        assert required_line in robots_txt, f"Missing '{required_line}' in public/robots.txt"

    for hidden_page in ["admin.html", "evotrap.html"]:
        page_path = os.path.join(server.PUBLIC_DIR, hidden_page)
        with open(page_path, "r", encoding="utf-8") as pf:
            page_html = pf.read()
        assert '<meta name="robots" content="noindex, nofollow"' in page_html, f"Missing noindex meta tag in {hidden_page}"

    # 9. PostgreSQL Query Translator & DbWrapper Unit Tests
    translated = server.translate_sql_for_postgres(
        "SELECT * FROM studios WHERE id = ? AND tagline != 'Why? ''test?''' AND created_at <= datetime('now', 'localtime')"
    )
    assert translated == "SELECT * FROM studios WHERE id = %s AND tagline != 'Why? ''test?''' AND created_at <= CURRENT_TIMESTAMP", translated

    translated_ignore = server.translate_sql_for_postgres(
        "INSERT OR IGNORE INTO users (id, name) VALUES (?, ?)"
    )
    assert translated_ignore == "INSERT INTO users (id, name) VALUES (%s, %s) ON CONFLICT DO NOTHING", translated_ignore

    translated_pct = server.translate_sql_for_postgres(
        "SELECT * FROM studios WHERE tagline LIKE '%test%' AND name = ? AND note = '10% Off'"
    )
    assert (
        translated_pct == "SELECT * FROM studios WHERE tagline LIKE '%%test%%' AND name = %s AND note = '10%% Off'"
    ), translated_pct

    row_dict = server.RowDict({"cnt": 42, "name": "Evostudio"})
    assert row_dict["cnt"] == 42 and row_dict[0] == 42 and dict(row_dict)["name"] == "Evostudio"

    with open(os.path.join(server.BASE_DIR, "supabase", "schema.sql"), "r", encoding="utf-8") as sf:
        pg_stmts = server._split_sql_statements(sf.read())
    assert any("DO $$" in s and "END $$" in s for s in pg_stmts), "Schema splitter must preserve DO $$ ... END $$ blocks"

    class _FakePgCursor:
        def __init__(self):
            self.last_sql = None
            self.last_params = None

        def execute(self, sql, params=()):
            self.last_sql = sql
            self.last_params = params

        def fetchone(self):
            return server.RowDict({"ok": 1})

    fake_pg_cur = _FakePgCursor()
    wrapped_pg_cur = server.CursorWrapper(fake_pg_cur, is_postgres=True)
    wrapped_pg_cur.execute("SELECT 1 WHERE id = ?", ("stu-1",))
    assert fake_pg_cur.last_sql == "SELECT 1 WHERE id = %s" and fake_pg_cur.last_params == ("stu-1",)
    assert wrapped_pg_cur.fetchone()[0] == 1

    # 10. Regression Test: Vignesh (9840566778) books Foley (rm-103) at hour 20 on 2026-12-07
    vignesh_login = api_post(
        "/api/auth/login",
        {"phone": "9840566778", "pin": "6778", "role": "creator"},
        expect_status=200,
    )
    vignesh_token = vignesh_login["token"]
    target_date = "2026-12-07"
    vignesh_checkout = api_post(
        "/api/cart/checkout",
        {
            "creator_name": "Vignesh",
            "creator_phone": "98405 66778",
            "creator_project": "Foley Night Session",
            "selected_date": target_date,
            "items": [
                {
                    "studio_id": "stu-1",
                    "room_id": "rm-103",
                    "slot_date": target_date,
                    "slot_hours": [20],
                    "booking_mode": "hourly",
                }
            ],
        },
        expect_status=200,
        token=vignesh_token,
    )
    created_code = vignesh_checkout["created_booking_code"]

    vignesh_state = api_get_state(date_str=target_date, token=vignesh_token)
    matched_bks = [b for b in vignesh_state["bookings"] if b["booking_code"] == created_code]
    assert len(matched_bks) == 1, f"Expected Vignesh booking {created_code} in GET /api/state"
    assert matched_bks[0]["slot_hours"] == [20]

    # Verify room_slots DB row is marked 'booked' and studio slot_grid hour 20 is 'booked'
    conn = server.get_db()
    slot_row = conn.execute(
        "SELECT status FROM room_slots WHERE room_id = ? AND slot_date = ? AND slot_hour = ?",
        ("rm-103", target_date, 20),
    ).fetchone()
    conn.close()
    assert slot_row is not None and slot_row["status"] == "booked", f"Expected room_slots status 'booked', got {slot_row}"

    stu1_state = next(s for s in vignesh_state["studios"] if s["id"] == "stu-1")
    rm103_state = next(r for r in stu1_state["rooms"] if r["id"] == "rm-103")
    hr20_slot = next(sl for sl in rm103_state["slot_grid"] if sl["hour"] == 20)
    assert hr20_slot["status"] == "booked", f"Expected rm-103 hour 20 status 'booked', got {hr20_slot}"

    # 11. Cashfree Payment Gateway Orders, Verification & Webhook Idempotency Tests
    from unittest.mock import patch

    # 11a. Missing credentials returns 503 when EVOSTUDIO_ALLOW_MOCK_PAY is unset
    saved_env = {
        k: os.environ.get(k)
        for k in ("CASHFREE_APP_ID", "CASHFREE_SECRET_KEY", "CASHFREE_CLIENT_ID", "CASHFREE_CLIENT_SECRET", "EVOSTUDIO_ALLOW_MOCK_PAY")
    }
    for k in saved_env:
        os.environ.pop(k, None)

    cf_test_date = "2026-12-09"
    token_cart_payload = {
        "purpose": "token",
        "creator_name": "Vignesh",
        "creator_phone": "98405 66778",
        "creator_project": "Cashfree PG Feature Mix",
        "selected_date": cf_test_date,
        "items": [
            {
                "studio_id": "stu-1",
                "room_id": "rm-103",
                "slot_date": cf_test_date,
                "slot_hours": [14],
                "booking_mode": "hourly",
            }
        ],
    }
    missing_creds_res = api_post(
        "/api/payments/create-order",
        token_cart_payload,
        expect_status=503,
        token=vignesh_token,
    )
    assert "not configured" in missing_creds_res["error"].lower()

    # 11b. Mocked Cashfree HTTP: create-order -> verify-order (ACTIVE 402 -> PAID 200) -> idempotent re-verify
    os.environ["CASHFREE_APP_ID"] = "cf_test_app_id"
    os.environ["CASHFREE_SECRET_KEY"] = "cf_test_secret_key"
    os.environ["CASHFREE_ENV"] = "sandbox"

    cf_calls = []
    cf_order_status_state = {"status": "ACTIVE"}

    def fake_cashfree_api(method, path, body=None):
        cf_calls.append((method, path, body))
        if method == "POST" and path == "/orders":
            return {
                "cf_order_id": "cf_ord_9001",
                "order_id": body["order_id"],
                "payment_session_id": "session_live_test_9001",
                "order_status": "ACTIVE",
            }
        if method == "GET" and path.startswith("/orders/"):
            return {
                "cf_order_id": "cf_ord_9001",
                "order_id": path.split("/orders/", 1)[1],
                "order_status": cf_order_status_state["status"],
            }
        raise AssertionError(f"Unexpected Cashfree call: {method} {path}")

    with patch.object(server, "cashfree_api_request", side_effect=fake_cashfree_api):
        create_tok_res = api_post(
            "/api/payments/create-order",
            token_cart_payload,
            expect_status=200,
            token=vignesh_token,
        )
        assert create_tok_res["ok"] is True
        assert create_tok_res["payment_session_id"] == "session_live_test_9001"
        assert create_tok_res["cf_env"] == "sandbox"
        assert create_tok_res["amount_inr"] > 0
        tok_order_id = create_tok_res["order_id"]

        # Verify before payment is completed -> 402
        unpaid_res = api_post(
            "/api/payments/verify-order",
            {"order_id": tok_order_id, "selected_date": cf_test_date},
            expect_status=402,
            token=vignesh_token,
        )
        assert unpaid_res["ok"] is False

        # Mark PAID on Cashfree -> verify-order fulfills booking
        cf_order_status_state["status"] = "PAID"
        paid_tok_res = api_post(
            "/api/payments/verify-order",
            {"order_id": tok_order_id, "selected_date": cf_test_date},
            expect_status=200,
            token=vignesh_token,
        )
        assert paid_tok_res["ok"] is True
        cf_bk_id = paid_tok_res["created_booking_id"]
        cf_bk_code = paid_tok_res["created_booking_code"]

        # Idempotent re-verify does not create duplicate bookings
        reverify_res = api_post(
            "/api/payments/verify-order",
            {"order_id": tok_order_id, "selected_date": cf_test_date},
            expect_status=200,
            token=vignesh_token,
        )
        assert reverify_res.get("already_paid") is True

        # 11c. Balance payment order + Webhook HMAC-SHA256 fulfillment + Webhook & verify idempotency
        studio_login = api_post(
            "/api/auth/login",
            {"phone": "9840011001", "pin": "1001", "expected_role": "studio"},
            expect_status=200,
        )
        studio_token = studio_login["token"]
        bk_obj = next(b for b in paid_tok_res["bookings"] if b["id"] == cf_bk_id)
        api_post(
            "/api/bookings/check-in",
            {"booking_id": cf_bk_id, "pin": bk_obj["check_in_pin"], "selected_date": cf_test_date},
            expect_status=200,
            token=studio_token,
        )
        api_post(
            "/api/bookings/configure-delivery",
            {
                "booking_id": cf_bk_id,
                "delivery_mode": "cloud_link",
                "delivery_file_label": "CF_Master.mov",
                "preview_url": "https://vimeo.com/cf-preview",
                "master_url": "https://drive.google.com/cf-master",
                "final_bill_approved": 1,
                "selected_date": cf_test_date,
            },
            expect_status=200,
            token=studio_token,
        )

        create_bal_res = api_post(
            "/api/payments/create-order",
            {
                "purpose": "balance",
                "booking_id": cf_bk_id,
                "tds_rate": 0.10,
                "tds_pan": "AAACF1234A",
                "selected_date": cf_test_date,
            },
            expect_status=200,
            token=vignesh_token,
        )
        assert create_bal_res["ok"] is True
        bal_order_id = create_bal_res["order_id"]

        # Send signed Cashfree PAYMENT_SUCCESS_WEBHOOK
        wh_payload = {
            "type": "PAYMENT_SUCCESS_WEBHOOK",
            "data": {
                "order": {"order_id": bal_order_id, "order_amount": create_bal_res["amount_inr"]},
                "payment": {"cf_payment_id": "cf_pay_wh_9002", "payment_amount": create_bal_res["amount_inr"]},
            },
        }
        raw_wh = json.dumps(wh_payload, separators=(",", ":")).encode("utf-8")
        wh_ts = str(int(server.time.time()))
        wh_sig = base64.b64encode(
            hmac.new(
                server.CASHFREE_WEBHOOK_SECRET.encode("utf-8"),
                wh_ts.encode("utf-8") + raw_wh,
                hashlib.sha256,
            ).digest()
        ).decode("utf-8")

        wh_res = api_post(
            "/api/payments/webhook",
            wh_payload,
            expect_status=200,
            custom_headers={
                "x-webhook-timestamp": wh_ts,
                "x-webhook-signature": wh_sig,
            },
        )
        assert wh_res["ok"] is True and wh_res["status"] == "processed"

        # Duplicate webhook returns duplicate=True
        wh_res2 = api_post(
            "/api/payments/webhook",
            wh_payload,
            expect_status=200,
            custom_headers={
                "x-webhook-timestamp": wh_ts,
                "x-webhook-signature": wh_sig,
            },
        )
        assert wh_res2.get("duplicate") is True

        # Verify-order after webhook is idempotent and returns unlocked voucher
        bal_verify_after_wh = api_post(
            "/api/payments/verify-order",
            {"order_id": bal_order_id, "selected_date": cf_test_date},
            expect_status=200,
            token=vignesh_token,
        )
        assert bal_verify_after_wh.get("already_paid") is True
        assert bal_verify_after_wh.get("unlocked_handoff_voucher")

    # =========================================================================
    # DIRECT BOOKING, 3-AXIS TRACKING, LEDGER & RBAC VERIFICATION
    # =========================================================================
    stu4_owner_token = api_post("/api/auth/login", {"phone": "9840044004", "pin": "4404"})["token"]
    stu1_owner_token = api_post("/api/auth/login", {"phone": "9840011001", "pin": "1001"})["token"]
    stu1_eng_token = api_post("/api/auth/login", {"phone": "9840011099", "pin": "1099"})["token"]
    creator1_token = api_post("/api/auth/login", {"phone": "9840122334", "pin": "2334"})["token"]

    dir_date = (datetime.now() + timedelta(days=5)).strftime("%Y-%m-%d")

    # 1. Free-tier Direct Booking + Multiple partial payments (10k + 20k + 30k + 40k = 100k)
    dir_res = api_post(
        "/api/bookings/create-direct",
        {
            "studio_id": "stu-4",
            "creator_name": "Karthik Subbaraj",
            "creator_phone": "9840122334",
            "project_title": "Direct Feature Mix",
            "room_id": "rm-401",
            "slot_date": dir_date,
            "slot_hours": [10, 11],
            "rate_mode": "package",
            "negotiated_amount": 100000,
            "advance_amount": 10000,
            "advance_payment_method": "cash",
            "booking_notes": "VIP confidential studio rate",
            "idempotency_key": "test-dir-adv-1",
            "selected_date": dir_date,
        },
        expect_status=200,
        token=stu4_owner_token,
    )
    dir_bk_id = dir_res["created_booking_id"]
    dir_bk = next(b for b in dir_res["bookings"] if b["id"] == dir_bk_id)
    assert dir_bk["booking_source"] == "direct"
    assert dir_bk["payment_status"] == "advance_received"
    assert dir_bk["paid_amount"] == 10000
    assert dir_bk["remaining_balance"] == 90000

    # Partial payment 2 (+20k -> 30k)
    p2 = api_post(
        "/api/bookings/update-tracking",
        {
            "booking_id": dir_bk_id,
            "payment_amount": 20000,
            "payment_method": "upi",
            "idempotency_key": "test-dir-pmt-2",
            "selected_date": dir_date,
        },
        expect_status=200,
        token=stu4_owner_token,
    )
    bk_p2 = next(b for b in p2["bookings"] if b["id"] == dir_bk_id)
    assert bk_p2["payment_status"] == "partially_paid"
    assert bk_p2["paid_amount"] == 30000

    # Partial payment 3 (+30k -> 60k)
    api_post(
        "/api/bookings/update-tracking",
        {
            "booking_id": dir_bk_id,
            "payment_amount": 30000,
            "payment_method": "bank_transfer",
            "idempotency_key": "test-dir-pmt-3",
            "selected_date": dir_date,
        },
        expect_status=200,
        token=stu4_owner_token,
    )

    # 2. Duplicate idempotency_key, negative payment, and overpayment rejections
    api_post(
        "/api/bookings/update-tracking",
        {
            "booking_id": dir_bk_id,
            "payment_amount": 1000,
            "payment_method": "cash",
            "idempotency_key": "test-dir-pmt-3",
        },
        expect_status=409,
        token=stu4_owner_token,
    )
    api_post(
        "/api/bookings/update-tracking",
        {
            "booking_id": dir_bk_id,
            "payment_amount": -500,
            "payment_method": "cash",
            "idempotency_key": "test-dir-pmt-neg",
        },
        expect_status=400,
        token=stu4_owner_token,
    )
    api_post(
        "/api/bookings/update-tracking",
        {
            "booking_id": dir_bk_id,
            "payment_amount": 45000,
            "payment_method": "cash",
            "idempotency_key": "test-dir-pmt-over",
        },
        expect_status=400,
        token=stu4_owner_token,
    )

    # Exact final settlement (+40k -> 100k -> paid)
    p4 = api_post(
        "/api/bookings/update-tracking",
        {
            "booking_id": dir_bk_id,
            "payment_amount": 40000,
            "payment_method": "upi",
            "idempotency_key": "test-dir-pmt-4",
            "selected_date": dir_date,
        },
        expect_status=200,
        token=stu4_owner_token,
    )
    bk_p4 = next(b for b in p4["bookings"] if b["id"] == dir_bk_id)
    assert bk_p4["payment_status"] == "paid"
    assert bk_p4["remaining_balance"] == 0
    assert len(bk_p4["payments"]) == 4

    # 8. booking_notes stripped from Creator responses
    creator_state = api_get_state(date_str=dir_date, token=creator1_token)
    bk_for_creator = next(b for b in creator_state["bookings"] if b["id"] == dir_bk_id)
    assert "booking_notes" not in bk_for_creator, "booking_notes must be stripped from Creator responses!"
    assert "payments" not in bk_for_creator

    # 3. Simultaneous room & engineer booking conflict (409)
    api_post(
        "/api/bookings/create-direct",
        {
            "studio_id": "stu-4",
            "creator_name": "Conflict Room",
            "creator_phone": "9840099999",
            "project_title": "Overlap",
            "room_id": "rm-401",
            "slot_date": dir_date,
            "slot_hours": [11, 12],
            "rate_mode": "hourly",
        },
        expect_status=409,
        token=stu4_owner_token,
    )
    # Book stu-1 room rm-101 with eng-1, then try rm-102 with same eng-1 at overlapping hour -> 409
    stu1_dir_date = (datetime.now() + timedelta(days=6)).strftime("%Y-%m-%d")
    api_post(
        "/api/bookings/create-direct",
        {
            "studio_id": "stu-1",
            "creator_name": "Client A",
            "creator_phone": "9840088881",
            "project_title": "Eng Lock A",
            "room_id": "rm-101",
            "engineer_id": "eng-1",
            "slot_date": stu1_dir_date,
            "slot_hours": [14, 15],
            "rate_mode": "hourly",
            "negotiated_amount": 5000,
        },
        expect_status=200,
        token=stu1_owner_token,
    )
    api_post(
        "/api/bookings/create-direct",
        {
            "studio_id": "stu-1",
            "creator_name": "Client B",
            "creator_phone": "9840088882",
            "project_title": "Eng Lock B",
            "room_id": "rm-102",
            "engineer_id": "eng-1",
            "slot_date": stu1_dir_date,
            "slot_hours": [15, 16],
            "rate_mode": "hourly",
            "negotiated_amount": 5000,
        },
        expect_status=409,
        token=stu1_owner_token,
    )

    # 4. Credit booking with past payment_due_date -> overdue
    past_due = (datetime.now() - timedelta(days=2)).strftime("%Y-%m-%d")
    cred_res = api_post(
        "/api/bookings/create-direct",
        {
            "studio_id": "stu-4",
            "creator_name": "Credit Client",
            "creator_phone": "9840077771",
            "project_title": "Credit Overdue",
            "room_id": "rm-401",
            "slot_date": dir_date,
            "slot_hours": [13],
            "rate_mode": "hourly",
            "negotiated_amount": 3000,
            "advance_amount": 0,
            "is_credit_booking": True,
            "payment_due_date": past_due,
            "selected_date": dir_date,
        },
        expect_status=200,
        token=stu4_owner_token,
    )
    cred_bk = next(b for b in cred_res["bookings"] if b["id"] == cred_res["created_booking_id"])
    assert cred_bk["payment_status"] == "overdue"

    # 5. Complimentary booking -> ₹0 balance & paid
    comp_res = api_post(
        "/api/bookings/create-direct",
        {
            "studio_id": "stu-4",
            "creator_name": "Comp Client",
            "creator_phone": "9840077772",
            "project_title": "Promo Test",
            "room_id": "rm-401",
            "slot_date": dir_date,
            "slot_hours": [14],
            "rate_mode": "complimentary",
            "selected_date": dir_date,
        },
        expect_status=200,
        token=stu4_owner_token,
    )
    comp_bk = next(b for b in comp_res["bookings"] if b["id"] == comp_res["created_booking_id"])
    assert comp_bk["gross_total"] == 0
    assert comp_bk["remaining_balance"] == 0
    assert comp_bk["payment_status"] == "paid"

    # 6. Cancellation releases room slots while preserving booking_payments records
    cancel_res = api_post(
        "/api/bookings/update-tracking",
        {
            "booking_id": dir_bk_id,
            "session_status": "cancelled",
            "selected_date": dir_date,
        },
        expect_status=200,
        token=stu4_owner_token,
    )
    cancelled_bk = next(b for b in cancel_res["bookings"] if b["id"] == dir_bk_id)
    assert cancelled_bk["session_status"] == "cancelled"
    assert len(cancelled_bk["payments"]) == 4, "Cancellation must preserve booking_payments history!"
    # Slot 10 on dir_date should now be free to rebook
    rebook_res = api_post(
        "/api/bookings/create-direct",
        {
            "studio_id": "stu-4",
            "creator_name": "Rebook Client",
            "creator_phone": "9840077773",
            "project_title": "Rebooked Slot",
            "room_id": "rm-401",
            "slot_date": dir_date,
            "slot_hours": [10],
            "rate_mode": "complimentary",
            "selected_date": dir_date,
        },
        expect_status=200,
        token=stu4_owner_token,
    )
    assert rebook_res["ok"] is True

    # 7. Cross-studio access rejection (403) & Engineer RBAC restrictions
    api_post(
        "/api/bookings/update-tracking",
        {"booking_id": dir_bk_id, "booking_notes": "Cross-tenant tamper"},
        expect_status=403,
        token=stu1_owner_token,
    )
    # Create a direct booking on stu-1 to test Engineer RBAC
    stu1_dir_res = api_post(
        "/api/bookings/create-direct",
        {
            "studio_id": "stu-1",
            "creator_name": "RBAC Client",
            "creator_phone": "9840066661",
            "project_title": "RBAC Check",
            "room_id": "rm-101",
            "slot_date": stu1_dir_date,
            "slot_hours": [17],
            "rate_mode": "hourly",
            "negotiated_amount": 5000,
            "advance_amount": 1000,
            "is_credit_booking": True,
            "idempotency_key": "test-rbac-adv",
        },
        expect_status=200,
        token=stu1_owner_token,
    )
    rbac_bk_id = stu1_dir_res["created_booking_id"]
    rbac_pmt_id = next(b for b in stu1_dir_res["bookings"] if b["id"] == rbac_bk_id)["payments"][0]["id"]
    # Engineer cannot bypass PIN, change negotiated price, reverse payment, or release unpaid credit delivery
    api_post(
        "/api/bookings/update-tracking",
        {"booking_id": rbac_bk_id, "action": "check_in", "bypass_pin": True},
        expect_status=403,
        token=stu1_eng_token,
    )
    api_post(
        "/api/bookings/update-tracking",
        {"booking_id": rbac_bk_id, "negotiated_amount": 2000},
        expect_status=403,
        token=stu1_eng_token,
    )
    api_post(
        "/api/bookings/update-tracking",
        {"booking_id": rbac_bk_id, "reverse_payment_id": rbac_pmt_id, "idempotency_key": "eng-rev-1"},
        expect_status=403,
        token=stu1_eng_token,
    )
    api_post(
        "/api/bookings/update-tracking",
        {"booking_id": rbac_bk_id, "delivery_status": "released"},
        expect_status=403,
        token=stu1_eng_token,
    )

    # 9. Marketplace Pay-to-Release protection intact even on manual delivery_status='released'
    ananya_token = api_post("/api/auth/login", {"phone": "9840977881", "pin": "7881"})["token"]
    mkt_date = (datetime.now() + timedelta(days=7)).strftime("%Y-%m-%d")
    mkt_res = api_post(
        "/api/bookings/create",
        {
            "studio_id": "stu-1",
            "room_id": "rm-102",
            "slot_date": mkt_date,
            "slot_hours": [10, 11],
            "creator_name": "Ananya Ramesh",
            "creator_phone": "9840977881",
            "creator_project": "Pay-to-Release Guard Test",
        },
        expect_status=200,
        token=ananya_token,
    )
    mkt_bk_id = next(b["id"] for b in mkt_res["bookings"] if b["creator_project"] == "Pay-to-Release Guard Test")
    api_post(
        "/api/bookings/configure-delivery",
        {
            "booking_id": mkt_bk_id,
            "delivery_mode": "cloud_link",
            "master_url": "https://secret.example.com/master.mov",
            "selected_date": mkt_date,
        },
        expect_status=200,
        token=stu1_owner_token,
    )
    api_post(
        "/api/bookings/update-tracking",
        {"booking_id": mkt_bk_id, "delivery_status": "released", "selected_date": mkt_date},
        expect_status=200,
        token=stu1_owner_token,
    )
    ananya_state = api_get_state(date_str=mkt_date, token=ananya_token)
    mkt_ananya = next(b for b in ananya_state["bookings"] if b["id"] == mkt_bk_id)
    assert mkt_ananya["master_url"] is None, "Unpaid marketplace master_url must remain hidden!"
    assert mkt_ananya["kdm_key"] is None, "Unpaid marketplace kdm_key must remain hidden!"

    # 10. Running migrate_db() / init_db() twice on populated DB causes zero corruption or double-counting
    conn_m = server.get_db()
    cur_m = conn_m.cursor()
    pmt_count_before = cur_m.execute("SELECT COUNT(*) FROM booking_payments").fetchone()[0]
    pmt_sum_before = cur_m.execute("SELECT SUM(amount_paise) FROM booking_payments").fetchone()[0]
    server.migrate_db(cur_m)
    conn_m.commit()
    server.migrate_db(cur_m)
    conn_m.commit()
    pmt_count_after = cur_m.execute("SELECT COUNT(*) FROM booking_payments").fetchone()[0]
    pmt_sum_after = cur_m.execute("SELECT SUM(amount_paise) FROM booking_payments").fetchone()[0]
    bk102_after = cur_m.execute("SELECT delivery_status FROM bookings WHERE id = 'bk-102'").fetchone()[0]
    conn_m.close()
    assert pmt_count_before == pmt_count_after, "Running migrate_db twice must not duplicate booking_payments!"
    assert pmt_sum_before == pmt_sum_after, "Running migrate_db twice must not double-count advances!"
    assert bk102_after == "released", "Running migrate_db twice must not reset tracking fields!"

    # =========================================================================
    # FREE VS PRO FEATURE ENFORCEMENT + 30-DAY TRIAL + ADMIN PLAN OVERRIDE
    # =========================================================================
    import urllib.parse

    admin_tok = api_post("/api/auth/login", {"phone": "9840000000", "pin": "9999"})["token"]
    # Reset stu-4 to Free Plan (line 515 temporarily upgraded it for GST invoice test)
    api_post(
        "/api/admin/studios/set-plan",
        {"studio_id": "stu-4", "plan_tier": "free", "plan_status": "active", "trial_ends_at": ""},
        expect_status=200,
        token=admin_tok,
    )

    # 5. Creator /api/state NEVER contains plan_tier, plan_status, has_pro, or trial_ends_at
    for cr_st in api_get_state(token=creator1_token)["studios"]:
        assert "plan_tier" not in cr_st
        assert "plan_status" not in cr_st
        assert "has_pro" not in cr_st
        assert "trial_ends_at" not in cr_st

    # 2. Free studio (stu-4) gets 403 (code: pro_required) on Pro-only endpoints
    h_pp_free = MockHandler(headers={"Authorization": f"Bearer {stu4_owner_token}"})
    h_pp_free.handle_studio_pending_payments(urllib.parse.urlparse("/api/studio/pending-payments?studio_id=stu-4"))
    assert h_pp_free.response_status == 403 and h_pp_free.response_data.get("code") == "pro_required"

    qt_free = api_post(
        "/api/studio/quotations/create",
        {
            "studio_id": "stu-4",
            "customer_name": "Test",
            "customer_phone": "9840011111",
            "project_title": "Free Gate",
            "line_items": [{"description": "Mix", "qty": 1, "unit_rate": 1000}],
        },
        expect_status=403,
        token=stu4_owner_token,
    )
    assert qt_free.get("code") == "pro_required"

    h_csv_free = MockHandler(headers={"Authorization": f"Bearer {stu4_owner_token}"})
    h_csv_free.handle_studio_exports_csv(urllib.parse.urlparse("/api/studio/exports/csv?studio_id=stu-4&month=all&type=invoices"))
    assert h_csv_free.response_status == 403 and h_csv_free.response_data.get("code") == "pro_required"

    evo_free = api_post(
        "/api/evotrap/register-lock",
        {"booking_id": comp_bk["id"], "file_count": 2},
        expect_status=403,
        token=stu4_owner_token,
    )
    assert evo_free.get("code") == "pro_required"

    # 3. Free studio starts 30-day Pro trial -> gets 200 on Pro endpoints; second trial rejected (409)
    trial_res = api_post(
        "/api/studio/subscription/start-trial",
        {"studio_id": "stu-4"},
        expect_status=200,
        token=stu4_owner_token,
    )
    assert trial_res["subscription"]["has_pro"] is True
    assert trial_res["subscription"]["plan_status"] == "trialing"
    assert trial_res["subscription"]["trial_days_left"] >= 29
    api_post(
        "/api/studio/subscription/start-trial",
        {"studio_id": "stu-4"},
        expect_status=409,
        token=stu4_owner_token,
    )

    # 4. Founder Admin can set plan via /api/admin/studios/set-plan (non-admin gets 403)
    api_post(
        "/api/admin/studios/set-plan",
        {"studio_id": "stu-4", "plan_tier": "free", "plan_status": "active"},
        expect_status=403,
        token=stu4_owner_token,
    )
    adm_set = api_post(
        "/api/admin/studios/set-plan",
        {"studio_id": "stu-4", "plan_tier": "pro", "plan_status": "trialing"},
        expect_status=200,
        token=admin_tok,
    )
    assert adm_set["subscription"]["has_pro"] is True

    # =========================================================================
    # PENDING PAYMENTS LEDGER & 1-CLICK WHATSAPP REMINDERS VERIFICATION
    # =========================================================================
    import urllib.parse

    def api_get_pending(studio_id=None, expect_status=200, token=None):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        h = MockHandler(headers=headers)
        q = f"?studio_id={studio_id}" if studio_id else ""
        h.handle_studio_pending_payments(urllib.parse.urlparse(f"/api/studio/pending-payments{q}"))
        assert h.response_status == expect_status, f"Pending payments returned {h.response_status}, expected {expect_status}: {h.response_data}"
        return h.response_data

    # 3. Cross-studio 403, Creator 403, & Engineer 403 rejection
    api_get_pending(studio_id="stu-4", expect_status=403, token=stu1_owner_token)
    api_get_pending(studio_id="stu-4", expect_status=403, token=creator1_token)
    api_get_pending(studio_id="stu-1", expect_status=403, token=stu1_eng_token)

    # 1. Exact integer-paise KPI math on stu-4 (excludes cancelled dir_bk_id & complimentary comp_bk)
    # Create one fresh partially paid booking on stu-4 (gross 10000 INR, advance 2500 INR -> 7500 INR due)
    ledger_date = (datetime.now() + timedelta(days=8)).strftime("%Y-%m-%d")
    due_soon_date = (datetime.now() + timedelta(days=3)).strftime("%Y-%m-%d")
    pp_res = api_post(
        "/api/bookings/create-direct",
        {
            "studio_id": "stu-4",
            "creator_name": "Ledger Client",
            "creator_phone": "9840055551",
            "project_title": "Ledger Math Test",
            "room_id": "rm-401",
            "slot_date": ledger_date,
            "slot_hours": [10],
            "rate_mode": "package",
            "negotiated_amount": 10000,
            "advance_amount": 2500,
            "advance_payment_method": "upi",
            "payment_due_date": due_soon_date,
            "idempotency_key": "test-ledger-adv-1",
            "selected_date": ledger_date,
        },
        expect_status=200,
        token=stu4_owner_token,
    )
    pp_bk_id = pp_res["created_booking_id"]

    led1 = api_get_pending(studio_id="stu-4", expect_status=200, token=stu4_owner_token)
    s1 = led1["summary"]
    item_ids_1 = {it["booking_id"] for it in led1["items"]}
    # Cancelled (dir_bk_id) & Complimentary (comp_bk) must NOT be in pending items
    assert dir_bk_id not in item_ids_1
    assert comp_bk["id"] not in item_ids_1
    # cred_bk (3000 INR overdue) + pp_bk_id (7500 INR due soon) -> 10500 INR = 1050000 paise (+ any seeded unpaid stu-4)
    assert s1["overdue_paise"] >= 300000
    assert s1["due_soon_paise"] >= 750000
    assert s1["total_outstanding_paise"] >= 1050000
    assert led1["items"][0]["days_overdue"] > 0, "Overdue bookings must sort first!"

    # 2. Partial payment immediately reduces total_outstanding_paise and increases collected_this_month_paise
    api_post(
        "/api/bookings/update-tracking",
        {
            "booking_id": pp_bk_id,
            "payment_amount": 2500,
            "payment_method": "cash",
            "idempotency_key": "test-ledger-pmt-2",
            "selected_date": ledger_date,
        },
        expect_status=200,
        token=stu4_owner_token,
    )
    led2 = api_get_pending(studio_id="stu-4", expect_status=200, token=stu4_owner_token)
    s2 = led2["summary"]
    assert s2["total_outstanding_paise"] == s1["total_outstanding_paise"] - 250000
    assert s2["collected_this_month_paise"] == s1["collected_this_month_paise"] + 250000

    # 4. Reminder logging returns last_reminded_at & appears in ledger item
    rem_res = api_post(
        "/api/bookings/record-reminder",
        {"booking_id": pp_bk_id, "channel": "whatsapp"},
        expect_status=200,
        token=stu4_owner_token,
    )
    assert rem_res.get("last_reminded_at")
    led_after_rem = api_get_pending(studio_id="stu-4", expect_status=200, token=stu4_owner_token)
    rem_item = next(it for it in led_after_rem["items"] if it["booking_id"] == pp_bk_id)
    assert rem_item["last_reminded_at"] == rem_res["last_reminded_at"]

    # Settle remaining 5000 INR -> booking removed from pending list
    api_post(
        "/api/bookings/update-tracking",
        {
            "booking_id": pp_bk_id,
            "payment_amount": 5000,
            "payment_method": "upi",
            "idempotency_key": "test-ledger-pmt-3",
            "selected_date": ledger_date,
        },
        expect_status=200,
        token=stu4_owner_token,
    )
    led3 = api_get_pending(studio_id="stu-4", expect_status=200, token=stu4_owner_token)
    assert pp_bk_id not in {it["booking_id"] for it in led3["items"]}

    # =========================================================================
    # SIGNED PUBLIC PAYMENT LINK & CASHFREE PUBLIC CHECKOUT VERIFICATION
    # =========================================================================
    # Create an unpaid direct booking on stu-4 to test public pay link
    pub_date = (datetime.now() + timedelta(days=9)).strftime("%Y-%m-%d")
    pub_res = api_post(
        "/api/bookings/create-direct",
        {
            "studio_id": "stu-4",
            "creator_name": "Public Pay Client",
            "creator_phone": "9840055599",
            "project_title": "Public Pay Link Test",
            "room_id": "rm-401",
            "slot_date": pub_date,
            "slot_hours": [10],
            "rate_mode": "package",
            "negotiated_amount": 8000,
            "advance_amount": 2000,
            "advance_payment_method": "cash",
            "booking_notes": "SECRET_INTERNAL_NOTE_MUST_NOT_LEAK",
            "idempotency_key": "test-pub-adv-1",
            "selected_date": pub_date,
        },
        expect_status=200,
        token=stu4_owner_token,
    )
    pub_bk_id = pub_res["created_booking_id"]
    led_pub = api_get_pending(studio_id="stu-4", expect_status=200, token=stu4_owner_token)
    pub_item = next(it for it in led_pub["items"] if it["booking_id"] == pub_bk_id)
    assert "pay.html?token=" in pub_item["pay_link"]
    pub_token = pub_item["pay_link"].split("token=", 1)[1]

    def api_get_public_pay_info(tok, expect_status=200):
        h = MockHandler(headers={})
        h.handle_public_pay_info(urllib.parse.urlparse(f"/api/public/pay-info?token={tok}"))
        assert h.response_status == expect_status, f"Public pay-info returned {h.response_status}: {h.response_data}"
        return h.response_data

    # 1. Valid signed token returns exact balance_due_paise & omits booking_notes / internal fields
    info = api_get_public_pay_info(pub_token, expect_status=200)
    assert info["gross_total_paise"] == 800000
    assert info["paid_paise"] == 200000
    assert info["balance_due_paise"] == 600000
    assert "booking_notes" not in info
    assert "created_by_user_id" not in info
    assert "master_url" not in info

    # 2. Tampered token is rejected (403)
    api_get_public_pay_info(pub_token[:-3] + "xyz", expect_status=403)
    api_post("/api/public/create-pay-order", {"token": "tampered.token"}, expect_status=403)

    # 3. Mocked public Cashfree create-pay-order -> verify-order inserts into booking_payments & marks paid
    os.environ["EVOSTUDIO_ALLOW_MOCK_PAY"] = "1"
    os.environ["CASHFREE_APP_ID"] = ""
    os.environ["CASHFREE_SECRET_KEY"] = ""
    pub_order = api_post("/api/public/create-pay-order", {"token": pub_token}, expect_status=200)
    assert pub_order["ok"] is True
    assert pub_order["amount_inr"] == 6000
    pub_verify = api_post(
        "/api/payments/verify-order",
        {"order_id": pub_order["order_id"], "token": pub_token},
        expect_status=200,
    )
    assert pub_verify["ok"] is True
    assert pub_verify["payment_status"] == "paid"

    info_after = api_get_public_pay_info(pub_token, expect_status=200)
    assert info_after["balance_due_paise"] == 0
    assert info_after["payment_status"] == "paid"
    led_after_pub = api_get_pending(studio_id="stu-4", expect_status=200, token=stu4_owner_token)
    assert pub_bk_id not in {it["booking_id"] for it in led_after_pub["items"]}

    # 4. Regression test: Indian CGST whole-rupee GST rounding (₹10 + 18% GST = 1200 paise, never 1180) & <=99 paise settlement
    legacy_fin = server.compute_booking_financials(
        {"rate_mode": "package", "negotiated_amount_paise": 1000},
        True,
        [{"amount_paise": 1120, "payment_source": "cashfree"}],
    )
    assert legacy_fin["gst_paise"] == 200 and legacy_fin["gross_paise"] == 1200
    assert legacy_fin["remaining_paise"] == 0 and legacy_fin["payment_status"] == "paid"

    round_date = (datetime.now() + timedelta(days=9)).strftime("%Y-%m-%d")
    round_bk_res = api_post(
        "/api/bookings/create-direct",
        {
            "studio_id": "stu-1",
            "creator_name": "Rounding Client",
            "creator_phone": "9840055599",
            "project_title": "Rounding 1200 Paise Test",
            "room_id": "rm-101",
            "slot_date": round_date,
            "slot_hours": [14],
            "rate_mode": "package",
            "negotiated_amount": 10,
            "advance_amount": 0,
            "idempotency_key": "test-round-1200",
            "selected_date": round_date,
        },
        expect_status=200,
        token=stu1_owner_token,
    )
    round_bk_id = round_bk_res["created_booking_id"]
    led_round = api_get_pending(studio_id="stu-1", expect_status=200, token=stu1_owner_token)
    round_item = next(it for it in led_round["items"] if it["booking_id"] == round_bk_id)
    round_tok = round_item["pay_link"].split("token=", 1)[1]
    round_info = api_get_public_pay_info(round_tok, expect_status=200)
    assert round_info["gross_total_paise"] == 1200, f"Expected 1200 paise, got {round_info['gross_total_paise']}"
    assert round_info["balance_due_paise"] == 1200, f"Expected 1200 paise, got {round_info['balance_due_paise']}"
    assert round_info["balance_due"] == 12, f"Expected balance_due 12, got {round_info['balance_due']}"
    round_order = api_post("/api/public/create-pay-order", {"token": round_tok}, expect_status=200)
    assert round_order["amount_inr"] == round_info["balance_due"] == 12, f"Order amount {round_order['amount_inr']} must match pay-info 12"
    round_verify = api_post(
        "/api/payments/verify-order",
        {"order_id": round_order["order_id"], "token": round_tok},
        expect_status=200,
    )
    assert round_verify["payment_status"] == "paid"
    round_info_paid = api_get_public_pay_info(round_tok, expect_status=200)
    assert round_info_paid["payment_status"] == "paid"
    assert round_info_paid["balance_due_paise"] == 0, f"Paid booking must return balance_due_paise=0, got {round_info_paid['balance_due_paise']}"

    # Solo Freelancer / Technician, Optional UPI ID & Remote Session PIN Bypass
    api_post(
        "/api/studios/update-tax-profile",
        {
            "studio_id": "stu-1",
            "gst_registered": 1,
            "gstin": "33AABCK4829L1Z5",
            "partner_type": "solo",
            "upi_id": "test@okaxis",
            "allow_remote_sessions": 1,
        },
        token=stu1_eng_token,
        expect_status=403,
    )
    solo_res = api_post(
        "/api/studios/update-tax-profile",
        {
            "studio_id": "stu-1",
            "gst_registered": 1,
            "gstin": "33AABCK4829L1Z5",
            "partner_type": "solo",
            "upi_id": "test@okaxis",
            "allow_remote_sessions": 1,
        },
        token=stu1_owner_token,
        expect_status=200,
    )
    assert solo_res["studio"]["partner_type"] == "solo"
    assert solo_res["studio"]["upi_id"] == "test@okaxis"
    assert solo_res["studio"]["allow_remote_sessions"] == 1

    # Public pay-info returns studio_upi_id
    solo_pay_info = api_get_public_pay_info(round_tok, expect_status=200)
    assert solo_pay_info["studio_upi_id"] == "test@okaxis", f"Expected test@okaxis, got {solo_pay_info.get('studio_upi_id')}"

    # Remote-enabled solo studio can transition booking cleanly without physical PIN bypass error
    remote_bk_res = api_post(
        "/api/bookings/create-direct",
        {
            "studio_id": "stu-1",
            "room_id": "rm-101",
            "creator_name": "Remote Client",
            "creator_phone": "9840099988",
            "creator_project": "Remote Mix Session",
            "slot_date": round_date,
            "slot_hours": [16],
            "rate_mode": "package",
            "negotiated_amount": 5000,
            "advance_amount": 0,
            "idempotency_key": "test-remote-solo-pin-bypass",
            "selected_date": round_date,
        },
        token=stu1_owner_token,
        expect_status=200,
    )
    remote_bk_id = remote_bk_res["created_booking_id"]
    remote_chk = api_post(
        "/api/bookings/update-tracking",
        {
            "booking_id": remote_bk_id,
            "action": "check_in",
            "bypass_pin": True,
            "selected_date": round_date,
        },
        token=stu1_owner_token,
        expect_status=200,
    )
    assert remote_chk["ok"] is True
    remote_deliv = api_post(
        "/api/bookings/configure-delivery",
        {
            "booking_id": remote_bk_id,
            "delivery_mode": "cloud_link",
            "delivery_file_label": "RemoteMix_Final.wav",
            "preview_url": "https://vimeo.com/remote-preview",
            "master_url": "https://drive.google.com/remote-master",
            "selected_date": round_date,
        },
        token=stu1_owner_token,
        expect_status=200,
    )
    assert remote_deliv["configured_booking_id"] == remote_bk_id
    print("PASS: Solo technician profile, UPI ID on pay-info, and remote PIN bypass")

    # =========================================================================
    # CUSTOMER DIRECTORY + CREDIT HISTORY VERIFICATION
    # =========================================================================
    def api_get_customers(studio_id=None, q="", flt="all", expect_status=200, token=None):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        h = MockHandler(headers=headers)
        qs_parts = [f"filter={flt}"]
        if studio_id:
            qs_parts.append(f"studio_id={studio_id}")
        if q:
            qs_parts.append(f"q={urllib.parse.quote(q)}")
        h.handle_studio_customers(urllib.parse.urlparse(f"/api/studio/customers?{'&'.join(qs_parts)}"))
        assert h.response_status == expect_status, f"Customers returned {h.response_status}: {h.response_data}"
        return h.response_data

    def api_get_customer_detail(phone, studio_id=None, expect_status=200, token=None):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        h = MockHandler(headers=headers)
        q = f"?phone={urllib.parse.quote(phone)}" + (f"&studio_id={studio_id}" if studio_id else "")
        h.handle_studio_customer_detail(urllib.parse.urlparse(f"/api/studio/customer-detail{q}"))
        assert h.response_status == expect_status, f"Customer detail returned {h.response_status}: {h.response_data}"
        return h.response_data

    # 3. Cross-studio & Creator 403 rejections + Engineer RBAC on credit_limit_paise
    api_get_customers(studio_id="stu-4", expect_status=403, token=stu1_owner_token)
    api_get_customers(studio_id="stu-4", expect_status=403, token=creator1_token)
    api_get_customer_detail("9840122334", studio_id="stu-4", expect_status=403, token=stu1_owner_token)
    api_post(
        "/api/studio/customers/update",
        {"studio_id": "stu-1", "phone": "9840122334", "credit_limit_paise": 500000},
        expect_status=403,
        token=stu1_eng_token,
    )
    eng_custs = api_get_customers(studio_id="stu-1", expect_status=200, token=stu1_eng_token)["customers"]
    assert len(eng_custs) > 0, "Engineer should see operational customer list for own studio"
    for ec in eng_custs:
        for stripped_k in ("total_billed_paise", "total_paid_paise", "outstanding_paise", "overdue_paise", "credit_limit_paise"):
            assert stripped_k not in ec, f"Engineer must not see {stripped_k} in /api/studio/customers"
        assert "display_name" in ec and "phone_10" in ec and "total_bookings" in ec
    eng_cd = api_get_customer_detail("9840122334", studio_id="stu-1", expect_status=200, token=stu1_eng_token)["customer"]
    for stripped_k in ("total_billed_paise", "total_paid_paise", "outstanding_paise", "overdue_paise", "credit_limit_paise"):
        assert stripped_k not in eng_cd, f"Engineer must not see {stripped_k} in /api/studio/customer-detail"
    assert "bookings" in eng_cd and "total_bookings" in eng_cd
    eng_state = api_get_state(role="studio", token=stu1_eng_token)
    assert eng_state["token_payouts"] == [] and eng_state["payouts"] == [], "Engineer state must strip studio-wide payouts"

    # 1. Direct + marketplace bookings with different phone formats (+91 / spaces) merge into one customer
    merge_date = (datetime.now() + timedelta(days=10)).strftime("%Y-%m-%d")
    api_post(
        "/api/bookings/create",
        {
            "studio_id": "stu-4",
            "room_id": "rm-401",
            "slot_date": merge_date,
            "slot_hours": [10],
            "creator_name": "Ananya Ramesh",
            "creator_phone": "+91 98409 77881",
            "creator_project": "Marketplace Merge Test",
        },
        expect_status=200,
        token=ananya_token,
    )
    api_post(
        "/api/bookings/create-direct",
        {
            "studio_id": "stu-4",
            "creator_name": "Ananya Ramesh",
            "creator_phone": "9840977881",
            "project_title": "Direct Merge Test",
            "room_id": "rm-401",
            "slot_date": merge_date,
            "slot_hours": [12],
            "rate_mode": "package",
            "negotiated_amount": 12000,
            "advance_amount": 2000,
            "advance_payment_method": "upi",
            "idempotency_key": "test-merge-dir-1",
            "selected_date": merge_date,
        },
        expect_status=200,
        token=stu4_owner_token,
    )

    cust_detail = api_get_customer_detail("9840977881", studio_id="stu-4", expect_status=200, token=stu4_owner_token)["customer"]
    assert cust_detail["direct_bookings"] >= 1
    assert cust_detail["marketplace_bookings"] >= 1
    assert cust_detail["total_bookings"] == cust_detail["direct_bookings"] + cust_detail["marketplace_bookings"]
    assert cust_detail["outstanding_paise"] >= 1000000

    # 2. over_credit_limit triggers accurately when outstanding_paise > credit_limit_paise
    upd_cust = api_post(
        "/api/studio/customers/update",
        {
            "studio_id": "stu-4",
            "phone": "9840977881",
            "company_name": "Nila Creations",
            "gstin": "33AAACN1234A1Z5",
            "credit_limit_paise": 500000,  # 5,000 INR limit < 10,000+ INR outstanding
            "default_payment_terms_days": 15,
            "internal_notes": "PRIVATE_CRM_CREDIT_NOTE",
        },
        expect_status=200,
        token=stu4_owner_token,
    )["customer"]
    assert upd_cust["over_credit_limit"] is True
    assert upd_cust["internal_notes"] == "PRIVATE_CRM_CREDIT_NOTE"

    # 4. internal_notes are never returned in Creator /api/state responses
    ananya_state_json = json.dumps(api_get_state(date_str=merge_date, token=ananya_token))
    assert "PRIVATE_CRM_CREDIT_NOTE" not in ananya_state_json

    # =========================================================================
    # QUOTATIONS & ESTIMATES + CONVERT TO DIRECT BOOKING VERIFICATION
    # =========================================================================
    def api_get_quotations(studio_id=None, status="all", q="", expect_status=200, token=None):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        h = MockHandler(headers=headers)
        parts = [f"status={status}"]
        if studio_id:
            parts.append(f"studio_id={studio_id}")
        if q:
            parts.append(f"q={urllib.parse.quote(q)}")
        h.handle_studio_quotations(urllib.parse.urlparse(f"/api/studio/quotations?{'&'.join(parts)}"))
        assert h.response_status == expect_status, f"Quotations returned {h.response_status}: {h.response_data}"
        return h.response_data

    # 3. Cross-studio & Creator 403 rejection on all quotation endpoints
    api_get_quotations(studio_id="stu-4", expect_status=403, token=stu1_owner_token)
    api_get_quotations(studio_id="stu-4", expect_status=403, token=creator1_token)
    api_post(
        "/api/studio/quotations/create",
        {
            "studio_id": "stu-4",
            "customer_name": "X",
            "customer_phone": "9840011111",
            "project_title": "X",
            "line_items": [{"description": "Mix", "qty": 1, "unit_rate": 1000}],
        },
        expect_status=403,
        token=stu1_owner_token,
    )

    # 1. Server recomputation: 18% GST on stu-1 vs 0% GST on stu-4
    qt_gst = api_post(
        "/api/studio/quotations/create",
        {
            "studio_id": "stu-1",
            "customer_name": "Lokesh",
            "customer_phone": "9840022221",
            "project_title": "Atmos Mix Quote",
            "room_id": "rm-101",
            "line_items": [
                {"description": "Atmos Mix", "qty": 2, "unit_rate": 5000},
                {"description": "Stem Export", "qty": 1, "unit_rate": 2000},
            ],
            "discount": 2000,
        },
        expect_status=200,
        token=stu1_owner_token,
    )["quotation"]
    # Subtotal = 12,000, Discount = 2,000, Taxable = 10,000, GST 18% = 1,800, Total = 11,800 INR (1,180,000 paise)
    assert qt_gst["subtotal_paise"] == 1200000
    assert qt_gst["discount_paise"] == 200000
    assert qt_gst["gst_percentage"] == 18
    assert qt_gst["gst_amount_paise"] == 180000
    assert qt_gst["total_paise"] == 1180000

    qt_nongst = api_post(
        "/api/studio/quotations/create",
        {
            "studio_id": "stu-4",
            "customer_name": "Indie Client",
            "customer_phone": "9840022222",
            "project_title": "Non-GST Quote",
            "room_id": "rm-401",
            "line_items": [{"description": "Session", "qty": 3, "unit_rate": 2000}],
            "discount": 1000,
        },
        expect_status=200,
        token=stu4_owner_token,
    )["quotation"]
    assert qt_nongst["gst_percentage"] == 0
    assert qt_nongst["gst_amount_paise"] == 0
    assert qt_nongst["total_paise"] == 500000
    api_post("/api/studio/quotations/update-status", {"quotation_id": qt_nongst["id"], "status": "accepted"}, expect_status=200, token=stu4_owner_token)
    api_post("/api/studio/quotations/update-status", {"quotation_id": qt_nongst["id"], "status": "sent"}, expect_status=403, token=stu1_owner_token)

    # 2. Convert quote to Direct Booking via create-direct with quotation_id
    conv_date = (datetime.now() + timedelta(days=11)).strftime("%Y-%m-%d")
    conv_res = api_post(
        "/api/bookings/create-direct",
        {
            "studio_id": "stu-4",
            "creator_name": qt_nongst["customer_name"],
            "creator_phone": qt_nongst["customer_phone"],
            "project_title": qt_nongst["project_title"],
            "room_id": "rm-401",
            "slot_date": conv_date,
            "slot_hours": [10],
            "rate_mode": "package",
            "negotiated_amount": 5000,
            "quotation_id": qt_nongst["id"],
            "selected_date": conv_date,
        },
        expect_status=200,
        token=stu4_owner_token,
    )
    conv_bk_id = conv_res["created_booking_id"]
    qts_after = api_get_quotations(studio_id="stu-4", status="converted", token=stu4_owner_token)["quotations"]
    conv_qt = next(q for q in qts_after if q["id"] == qt_nongst["id"])
    assert conv_qt["status"] == "converted"
    assert conv_qt["converted_booking_id"] == conv_bk_id

    # 4. Migration runs twice cleanly without corrupting studio_quotations
    conn_q = server.get_db()
    cur_q = conn_q.cursor()
    q_cnt_before = cur_q.execute("SELECT COUNT(*) FROM studio_quotations").fetchone()[0]
    server.migrate_db(cur_q)
    conn_q.commit()
    server.migrate_db(cur_q)
    conn_q.commit()
    q_cnt_after = cur_q.execute("SELECT COUNT(*) FROM studio_quotations").fetchone()[0]
    conn_q.close()
    assert q_cnt_before == q_cnt_after

    # =========================================================================
    # MONTHLY BUSINESS REPORTS & CA-READY CSV EXPORTS VERIFICATION
    # =========================================================================
    def api_get_reports(studio_id=None, month="all", expect_status=200, token=None):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        h = MockHandler(headers=headers)
        parts = [f"month={month}"]
        if studio_id:
            parts.append(f"studio_id={studio_id}")
        h.handle_studio_reports(urllib.parse.urlparse(f"/api/studio/reports?{'&'.join(parts)}"))
        assert h.response_status == expect_status, f"Reports returned {h.response_status}: {h.response_data}"
        return h.response_data

    def api_get_csv(studio_id=None, month="all", exp_type="invoices", expect_status=200, token=None):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        h = MockHandler(headers=headers)
        parts = [f"month={month}", f"type={exp_type}"]
        if studio_id:
            parts.append(f"studio_id={studio_id}")
        h.handle_studio_exports_csv(urllib.parse.urlparse(f"/api/studio/exports/csv?{'&'.join(parts)}"))
        assert h.response_status == expect_status, f"CSV export returned {h.response_status}: {h.response_data}"
        return h

    # 4. Engineer gets 403 on reports & CSV export; Creator & cross-studio get 403 on all report/export endpoints
    api_get_reports(studio_id="stu-1", expect_status=403, token=stu1_eng_token)
    api_get_reports(studio_id="stu-4", expect_status=403, token=stu1_owner_token)
    api_get_reports(studio_id="stu-4", expect_status=403, token=creator1_token)
    api_get_csv(studio_id="stu-1", exp_type="invoices", expect_status=403, token=stu1_eng_token)
    api_get_csv(studio_id="stu-4", exp_type="invoices", expect_status=403, token=stu1_owner_token)
    api_get_csv(studio_id="stu-4", exp_type="invoices", expect_status=403, token=creator1_token)

    # 3. CSV formula injection sanitization + 1. KPIs & cancelled exclusion
    inj_date = (datetime.now() + timedelta(days=12)).strftime("%Y-%m-%d")
    api_post(
        "/api/bookings/create-direct",
        {
            "studio_id": "stu-4",
            "creator_name": "=SUM(A1:A2)",
            "creator_phone": "9840033331",
            "project_title": "+CMD|CALC",
            "room_id": "rm-401",
            "slot_date": inj_date,
            "slot_hours": [10, 11],
            "rate_mode": "package",
            "negotiated_amount": 4000,
            "advance_amount": 1000,
            "advance_payment_method": "cash",
            "idempotency_key": "test-rep-inj-1",
            "selected_date": inj_date,
        },
        expect_status=200,
        token=stu4_owner_token,
    )

    rep = api_get_reports(studio_id="stu-4", month="all", expect_status=200, token=stu4_owner_token)
    assert rep["summary"]["cancelled_bookings"] >= 1
    assert rep["summary"]["gross_billed_paise"] > 0
    assert rep["source_breakdown"]["direct"]["count"] >= 1
    assert rep["source_breakdown"]["marketplace"]["count"] >= 1
    assert len(rep["room_utilization"]) >= 1
    assert rep["payment_method_breakdown"]["cash"]["amount_paise"] >= 100000

    # 2. CSV downloads for invoices, payments, bookings with UTF-8 BOM & formula neutralization
    for ctype in ("invoices", "payments", "bookings"):
        h_csv = api_get_csv(studio_id="stu-4", month="all", exp_type=ctype, expect_status=200, token=stu4_owner_token)
        assert h_csv.response_data.startswith(b"\xef\xbb\xbf"), f"{ctype} CSV must start with UTF-8 BOM"
        csv_str = h_csv.response_data.decode("utf-8-sig")
        assert "'=SUM(A1:A2)" in csv_str
        if ctype == "bookings":
            assert "'+CMD|CALC" in csv_str

    # =========================================================================
    # TEAM / ENGINEERS MANAGEMENT (Owner-only Add / Reset PIN / Deactivate / Owner-as-Engineer)
    # =========================================================================
    def api_get_team(studio_id=None, expect_status=200, token=None):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        h = MockHandler(headers=headers)
        qs = f"?studio_id={studio_id}" if studio_id else ""
        h.handle_studio_team(urllib.parse.urlparse(f"/api/studio/team{qs}"))
        assert h.response_status == expect_status, f"GET /api/studio/team returned {h.response_status}: {h.response_data}"
        return h.response_data

    # 1. Owner adds an engineer -> logs in cleanly (200) and scoped strictly to that studio
    # Reject 4-digit PIN on new team add
    api_post(
        "/api/studio/team/add",
        {"studio_id": "stu-1", "name": "Short Pin Eng", "phone": "9840998876", "pin": "4321"},
        expect_status=400,
        token=stu1_owner_token,
    )
    add_res = api_post(
        "/api/studio/team/add",
        {"studio_id": "stu-1", "name": "Karthik Mixer", "phone": "9840998877", "pin": "432199"},
        expect_status=201,
        token=stu1_owner_token,
    )
    assert add_res["ok"] is True
    new_eng_id = add_res["member"]["id"]
    new_eng_roster_id = add_res["engineer_id"]
    assert "pin_hash" not in add_res["member"]

    team_list = api_get_team(expect_status=200, token=stu1_owner_token)
    assert any(m["id"] == new_eng_id and m["is_active"] is True and "pin_hash" not in m for m in team_list["members"])

    login_new = api_post(
        "/api/auth/login",
        {"phone": "9840998877", "pin": "432199", "expected_role": "studio"},
        expect_status=200,
    )
    new_eng_token = login_new["token"]
    assert login_new["user"]["studio_id"] == "stu-1"
    assert login_new["user"]["staff_role"] == "engineer"

    # 2. Duplicate phone rejected (409); Engineer / Creator / cross-studio access rejected (403)
    api_post(
        "/api/studio/team/add",
        {"studio_id": "stu-1", "name": "Dup Eng", "phone": "9840998877", "pin": "111122"},
        expect_status=409,
        token=stu1_owner_token,
    )
    api_get_team(expect_status=403, token=new_eng_token)
    api_get_team(expect_status=403, token=creator1_token)
    api_get_team(studio_id="stu-4", expect_status=403, token=stu1_owner_token)
    api_post(
        "/api/studio/team/add",
        {"studio_id": "stu-4", "name": "Cross", "phone": "9840112299", "pin": "222233"},
        expect_status=403,
        token=stu1_owner_token,
    )
    api_post(
        "/api/studio/team/update",
        {"studio_id": "stu-1", "user_id": new_eng_id, "new_pin": "999988"},
        expect_status=403,
        token=new_eng_token,
    )
    api_post(
        "/api/studio/team/toggle-owner-engineer",
        {"studio_id": "stu-4", "owner_works_as_engineer": 1},
        expect_status=403,
        token=stu1_owner_token,
    )

    # 3. Owner resets PIN -> 4-digit reset rejected (400), 6-digit succeeds, old fails, new succeeds
    api_post(
        "/api/studio/team/update",
        {"studio_id": "stu-1", "user_id": new_eng_id, "new_pin": "8765"},
        expect_status=400,
        token=stu1_owner_token,
    )
    api_post(
        "/api/studio/team/update",
        {"studio_id": "stu-1", "user_id": new_eng_id, "new_pin": "876543"},
        expect_status=200,
        token=stu1_owner_token,
    )
    api_post("/api/auth/login", {"phone": "9840998877", "pin": "432199"}, expect_status=401)
    relogin = api_post("/api/auth/login", {"phone": "9840998877", "pin": "876543"}, expect_status=200)
    relogin_token = relogin["token"]

    # 4. Owner deactivates engineer -> existing token & login immediately rejected (401/403)
    api_post(
        "/api/studio/team/update",
        {"studio_id": "stu-1", "user_id": new_eng_id, "is_active": 0},
        expect_status=200,
        token=stu1_owner_token,
    )
    deact_login = api_post("/api/auth/login", {"phone": "9840998877", "pin": "876543"}, expect_status=403)
    assert deact_login["ok"] is False
    # Existing token must be rejected on authenticated endpoints
    h_me = MockHandler(headers={"Authorization": f"Bearer {relogin_token}"})
    h_me.handle_auth_me()
    assert h_me.response_data["authenticated"] is False
    h_cust = MockHandler(headers={"Authorization": f"Bearer {relogin_token}"})
    h_cust.handle_studio_customers(urllib.parse.urlparse("/api/studio/customers?studio_id=stu-1"))
    assert h_cust.response_status in (401, 403)
    # Deactivated engineer must NOT appear in build_state_payload()["engineers"]
    st_after_deact = api_get_state()
    assert not any(e["id"] == new_eng_roster_id for e in st_after_deact["engineers"])
    assert all("phone" not in e and "pin_hash" not in e for e in st_after_deact["engineers"])

    # 5. owner_works_as_engineer adds Owner to selectable Engineer dropdown
    tog_on = api_post(
        "/api/studio/team/toggle-owner-engineer",
        {"studio_id": "stu-1", "owner_works_as_engineer": 1},
        expect_status=200,
        token=stu1_owner_token,
    )
    assert tog_on["owner_works_as_engineer"] is True
    owner_eng_id = tog_on["engineer_id"]
    st_with_owner_eng = api_get_state()
    assert any(e["id"] == owner_eng_id and e["studio_id"] == "stu-1" for e in st_with_owner_eng["engineers"])
    # Toggle off removes Owner from dropdown
    tog_off = api_post(
        "/api/studio/team/toggle-owner-engineer",
        {"studio_id": "stu-1", "owner_works_as_engineer": 0},
        expect_status=200,
        token=stu1_owner_token,
    )
    assert tog_off["owner_works_as_engineer"] is False
    st_without_owner_eng = api_get_state()
    assert not any(e["id"] == owner_eng_id for e in st_without_owner_eng["engineers"])

    print("ALL TEAM / ENGINEERS MANAGEMENT TESTS PASSED!")

    # =========================================================================
    # SUPPORT TICKETS (Disputes, Refunds, Onboarding + Admin Inbox Isolation)
    # =========================================================================
    def api_get_my_tickets(expect_status=200, token=None):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        h = MockHandler(headers=headers)
        h.handle_support_my_tickets()
        assert h.response_status == expect_status, f"GET /api/support/my-tickets returned {h.response_status}: {h.response_data}"
        return h.response_data

    def api_get_admin_tickets(expect_status=200, token=None):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        h = MockHandler(headers=headers)
        h.handle_admin_support_tickets()
        assert h.response_status == expect_status, f"GET /api/admin/support-tickets returned {h.response_status}: {h.response_data}"
        return h.response_data

    # 1. Creator & Engineer can submit tickets (200)
    c_tk = api_post(
        "/api/support/tickets/create",
        {
            "category": "dispute",
            "booking_code": "EVO-2026-101",
            "subject": "Check-in dispute",
            "message": "Arrived on time and shared 4-digit PIN.",
        },
        expect_status=200,
        token=creator1_token,
    )
    assert c_tk["ok"] is True and c_tk["ticket_code"].startswith("SUP-")

    e_tk = api_post(
        "/api/support/tickets/create",
        {
            "category": "onboarding",
            "subject": "Need mic room setup help",
            "message": "How do I view assigned bookings?",
        },
        expect_status=200,
        token=stu1_eng_token,
    )
    assert e_tk["ok"] is True and e_tk["ticket_code"].startswith("SUP-")

    # 2. my-tickets isolates strictly per user
    c_list = api_get_my_tickets(expect_status=200, token=creator1_token)["tickets"]
    e_list = api_get_my_tickets(expect_status=200, token=stu1_eng_token)["tickets"]
    assert any(t["ticket_code"] == c_tk["ticket_code"] for t in c_list)
    assert not any(t["ticket_code"] == e_tk["ticket_code"] for t in c_list)
    assert any(t["ticket_code"] == e_tk["ticket_code"] for t in e_list)
    assert not any(t["ticket_code"] == c_tk["ticket_code"] for t in e_list)
    assert all(t["user_role"] == "creator" for t in c_list if t["ticket_code"] == c_tk["ticket_code"])
    assert all(t["user_role"] == "engineer" and t["studio_id"] == "stu-1" for t in e_list if t["ticket_code"] == e_tk["ticket_code"])

    # 3. Non-admins get 403 on /api/admin/support-tickets and update
    api_get_admin_tickets(expect_status=403, token=creator1_token)
    api_get_admin_tickets(expect_status=403, token=stu1_owner_token)
    api_get_admin_tickets(expect_status=403, token=stu1_eng_token)
    api_post(
        "/api/admin/support-tickets/update",
        {"ticket_code": c_tk["ticket_code"], "status": "resolved", "admin_reply": "Nope"},
        expect_status=403,
        token=creator1_token,
    )

    # 4. Founder Admin can view all tickets, reply, and mark resolved
    adm_all = api_get_admin_tickets(expect_status=200, token=admin_token)["tickets"]
    assert any(t["ticket_code"] == c_tk["ticket_code"] for t in adm_all)
    assert any(t["ticket_code"] == e_tk["ticket_code"] for t in adm_all)

    upd = api_post(
        "/api/admin/support-tickets/update",
        {
            "ticket_code": c_tk["ticket_code"],
            "status": "resolved",
            "admin_reply": "Verified PIN check-in; no-show claim cleared.",
        },
        expect_status=200,
        token=admin_token,
    )
    assert upd["ok"] is True
    assert upd["ticket"]["status"] == "resolved"
    assert "Verified PIN check-in" in upd["ticket"]["admin_reply"]

    c_after = api_get_my_tickets(expect_status=200, token=creator1_token)["tickets"]
    matched = [t for t in c_after if t["ticket_code"] == c_tk["ticket_code"]][0]
    assert matched["status"] == "resolved"
    assert "Verified PIN check-in" in matched["admin_reply"]

    print("ALL SUPPORT TICKET TESTS PASSED!")

    # =========================================================================
    # EMPTY-SLATE PRODUCTION MODE (EVOSTUDIO_ENV=production, EVOSTUDIO_SEED_DEMO=0)
    # =========================================================================
    import tempfile

    orig_db_path = server.DB_PATH
    prod_env_keys = ("EVOSTUDIO_ENV", "EVOSTUDIO_SEED_DEMO", "ADMIN_PHONE", "ADMIN_PIN", "ADMIN_NAME")
    prod_saved_env = {k: os.environ.get(k) for k in prod_env_keys}
    tmp_dir = tempfile.mkdtemp(prefix="evostudio_prod_empty_")
    try:
        server.DB_PATH = os.path.join(tmp_dir, "prod_empty.db")
        os.environ["EVOSTUDIO_ENV"] = "production"
        os.environ.pop("EVOSTUDIO_SEED_DEMO", None)
        assert server.should_seed_demo() is False, "production should default EVOSTUDIO_SEED_DEMO to 0"

        os.environ["EVOSTUDIO_SEED_DEMO"] = "0"
        os.environ["ADMIN_PHONE"] = "9000011111"
        os.environ["ADMIN_PIN"] = "4826"
        os.environ["ADMIN_NAME"] = "Production Founder"
        assert server.should_seed_demo() is False

        server.init_db()

        conn = server.get_db()
        cur = conn.cursor()
        for tbl in ("studios", "studio_rooms", "engineers", "bookings", "invoices", "token_payouts", "studio_reviews", "creator_wallet"):
            cnt = cur.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
            assert cnt == 0, f"Expected 0 rows in {tbl} under empty-slate production mode, got {cnt}"
        users = cur.execute("SELECT id, name, phone, role FROM users").fetchall()
        conn.close()

        assert len(users) == 1, f"Expected exactly 1 user (Founder Admin), got {len(users)}: {users}"
        assert users[0]["phone"] == "9000011111"
        assert users[0]["role"] == "admin"
        assert users[0]["name"] == "Production Founder"

        # Configured Founder Admin can log in cleanly; default dev admin cannot
        prod_login = api_post(
            "/api/auth/login",
            {"phone": "9000011111", "pin": "4826", "expected_role": "admin"},
            expect_status=200,
        )
        assert prod_login["user"]["role"] == "admin"
        api_post(
            "/api/auth/login",
            {"phone": "9840000000", "pin": "9999", "expected_role": "admin"},
            expect_status=401,
        )
    finally:
        server.DB_PATH = orig_db_path
        for k, v in prod_saved_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        import shutil
        shutil.rmtree(tmp_dir, ignore_errors=True)

    print("ALL EMPTY-SLATE PRODUCTION MODE TESTS PASSED!")

    # =========================================================================
    # STUDIO ONBOARDING: STRUCTURED BANK DETAILS + UPI + 6-DIGIT PIN + RATE >= 0
    # =========================================================================
    # 1. Reject 4-digit PIN on new studio registration
    api_post(
        "/api/auth/register",
        {
            "name": "Short Pin Studio",
            "phone": "9840771122",
            "pin": "1234",
            "role": "studio",
            "studio_name": "Short Pin Studio",
        },
        expect_status=400,
    )
    # 2. Reject negative base_hourly_rate with friendly 400 error
    neg_rate_res = api_post(
        "/api/auth/register",
        {
            "name": "Neg Rate Studio",
            "phone": "9840771123",
            "pin": "654321",
            "role": "studio",
            "studio_name": "Neg Rate Studio",
            "base_hourly_rate": -500,
        },
        expect_status=400,
    )
    assert "0 or greater" in neg_rate_res.get("error", "")

    # 3. Register new studio with structured bank details + UPI ID + 6-digit PIN + rate=0
    reg_stu = api_post(
        "/api/auth/register",
        {
            "name": "Aaradhya Sound Lab",
            "phone": "9840771199",
            "pin": "654321",
            "role": "studio",
            "studio_name": "Aaradhya Sound Lab",
            "locality": "Vadapalani",
            "primary_service": "Dubbing",
            "base_hourly_rate": 0,
            "bank_holder_name": "Aaradhya Media Pvt Ltd",
            "bank_name": "HDFC Bank",
            "bank_account_number": "50200012345678",
            "bank_ifsc": "hdfc0001204",
            "upi_id": "aaradhya@okaxis",
        },
        expect_status=200,
    )
    assert reg_stu["ok"] is True
    new_stu_id = reg_stu["user"]["studio_id"]
    assert new_stu_id

    # Verify structured bank columns and formatted legacy bank_account_label
    conn_chk = server.get_db()
    stu_row = dict(conn_chk.execute("SELECT * FROM studios WHERE id = ?", (new_stu_id,)).fetchone())
    conn_chk.close()
    assert stu_row["bank_holder_name"] == "Aaradhya Media Pvt Ltd"
    assert stu_row["bank_name"] == "HDFC Bank"
    assert stu_row["bank_account_number"] == "50200012345678"
    assert stu_row["bank_ifsc"] == "HDFC0001204"
    assert stu_row["upi_id"] == "aaradhya@okaxis"
    assert "5678" in stu_row["bank_account_label"] and "HDFC0001204" in stu_row["bank_account_label"]
    # Prompt #54: No fake defaults on new studio signup
    assert stu_row["review_count"] == 0, f"Expected review_count=0, got {stu_row['review_count']}"
    assert float(stu_row["rating"]) == 0.0, f"Expected rating=0.0, got {stu_row['rating']}"
    assert stu_row["cover_photo"] == "", f"Expected empty cover_photo, got {stu_row['cover_photo']!r}"
    assert stu_row["gallery_json"] == "[]", f"Expected empty gallery_json, got {stu_row['gallery_json']!r}"
    assert stu_row["address"] == "", f"Expected empty address, got {stu_row['address']!r}"

    # 4. Log in with the new 6-digit PIN (200)
    new_stu_login = api_post(
        "/api/auth/login",
        {"phone": "9840771199", "pin": "654321", "expected_role": "studio"},
        expect_status=200,
    )
    assert new_stu_login["ok"] is True
    assert new_stu_login["user"]["studio_id"] == new_stu_id
    new_stu_token = new_stu_login["token"]

    # Prompt #54: Owner updates studio profile, address, hours, and room rates (200)
    conn_rm = server.get_db()
    first_rm = dict(conn_rm.execute("SELECT * FROM studio_rooms WHERE studio_id = ? LIMIT 1", (new_stu_id,)).fetchone())
    conn_rm.close()
    upd_res = api_post(
        "/api/studios/update-profile",
        {
            "studio_id": new_stu_id,
            "name": "Aaradhya Sound Lab Pro",
            "locality": "Kodambakkam",
            "address": "42, Arcot Road, Kodambakkam, Chennai 600024",
            "tagline": "Boutique Dubbing & ADR Facility",
            "description": "Calibrated 5.1 dubbing suite with acoustic vocal booth.",
            "equipment": ["Neumann U87 Ai", "Pro Tools HDX"],
            "open_hour": 8,
            "close_hour": 22,
            "rooms": [
                {
                    "id": first_rm["id"],
                    "name": "Suite A — Main Dubbing",
                    "category": "Dubbing",
                    "capacity": 8,
                    "hourly_rate": 1800,
                    "shift_4h_rate": 6500,
                    "shift_8h_rate": 12000,
                    "overnight_rate": 14000,
                    "description": "Floating acoustic vocal booth",
                }
            ],
        },
        token=new_stu_token,
        expect_status=200,
    )
    assert upd_res["ok"] is True
    assert upd_res["studio"]["address"] == "42, Arcot Road, Kodambakkam, Chennai 600024"
    assert upd_res["studio"]["name"] == "Aaradhya Sound Lab Pro"
    conn_rm2 = server.get_db()
    upd_rm = dict(conn_rm2.execute("SELECT * FROM studio_rooms WHERE id = ?", (first_rm["id"],)).fetchone())
    conn_rm2.close()
    assert upd_rm["name"] == "Suite A — Main Dubbing"
    assert upd_rm["hourly_rate"] == 1800
    assert upd_rm["half_day_rate"] == 6500
    assert upd_rm["full_day_rate"] == 12000
    assert upd_rm["overnight_rate"] == 14000

    # Engineer must get 403 on /api/studios/update-profile
    eng_add = api_post(
        "/api/studio/team/add",
        {
            "name": "Profile Test Engineer",
            "phone": "9840771188",
            "pin": "112233",
        },
        token=new_stu_token,
        expect_status=201,
    )
    assert eng_add["ok"] is True
    eng_login_p54 = api_post(
        "/api/auth/login",
        {"phone": "9840771188", "pin": "112233", "expected_role": "studio"},
        expect_status=200,
    )
    api_post(
        "/api/studios/update-profile",
        {"studio_id": new_stu_id, "name": "Hacked By Engineer"},
        token=eng_login_p54["token"],
        expect_status=403,
    )

    # =========================================================================
    # PROMPT #55: SELF-SERVICE ACCOUNT & STUDIO CASCADE DELETION
    # =========================================================================
    # 1. Wrong confirm_text -> 400; wrong PIN -> 401
    api_post(
        "/api/account/delete",
        {"pin": "654321", "confirm_text": "nope"},
        token=new_stu_token,
        expect_status=400,
    )
    api_post(
        "/api/account/delete",
        {"pin": "000000", "confirm_text": "DELETE"},
        token=new_stu_token,
        expect_status=401,
    )
    # 2. Engineer cannot delete the studio -> 403
    api_post(
        "/api/account/delete",
        {"pin": "112233", "confirm_text": "DELETE"},
        token=eng_login_p54["token"],
        expect_status=403,
    )

    # 3. Creator self-delete removes user, bookings, wallet, releases room_slots, login fails (401)
    del_creator_reg = api_post(
        "/api/auth/register",
        {
            "name": "Temp Creator Delete",
            "phone": "9840772200",
            "pin": "224466",
            "role": "creator",
        },
        expect_status=200,
    )
    del_creator_token = del_creator_reg["token"]
    del_creator_uid = del_creator_reg["user"]["id"]
    conn_dc = server.get_db()
    dc_cur = conn_dc.cursor()
    dc_bid = "bk-del-creator-1"
    dc_cur.execute(
        """
        INSERT INTO bookings (
            id, booking_code, studio_id, room_id, room_name, creator_name,
            creator_phone, creator_project, booking_date, slot_hours_json,
            booking_type, status, created_at
        ) VALUES (?, 'EVO-DEL-C1', ?, ?, 'Suite A', 'Temp Creator Delete',
            '+91 98407 72200', 'Delete Test Film', '2026-12-31', '[10]',
            'token', 'confirmed', '2026-12-30 10:00:00')
        """,
        (dc_bid, new_stu_id, first_rm["id"]),
    )
    dc_cur.execute(
        """
        INSERT INTO room_slots (room_id, studio_id, slot_date, slot_hour, status, booking_id, blocked_reason)
        VALUES (?, ?, '2026-12-31', 10, 'booked', ?, 'Temp creator hold')
        """,
        (first_rm["id"], new_stu_id, dc_bid),
    )
    conn_dc.commit()
    conn_dc.close()

    del_c_res = api_post(
        "/api/account/delete",
        {"pin": "224466", "confirm_text": "DELETE"},
        token=del_creator_token,
        expect_status=200,
    )
    assert del_c_res["ok"] is True and del_c_res["deleted"] is True

    conn_dc2 = server.get_db()
    assert conn_dc2.execute("SELECT COUNT(*) FROM users WHERE id = ?", (del_creator_uid,)).fetchone()[0] == 0
    assert conn_dc2.execute("SELECT COUNT(*) FROM bookings WHERE id = ?", (dc_bid,)).fetchone()[0] == 0
    assert conn_dc2.execute("SELECT COUNT(*) FROM room_slots WHERE booking_id = ?", (dc_bid,)).fetchone()[0] == 0
    assert conn_dc2.execute("SELECT COUNT(*) FROM creator_wallet WHERE phone LIKE '%72200%'").fetchone()[0] == 0
    conn_dc2.close()
    api_post(
        "/api/auth/login",
        {"phone": "9840772200", "pin": "224466", "expected_role": "creator"},
        expect_status=401,
    )

    # 4. Studio Owner self-delete cascades studio, rooms, engineers, bookings, invoices, payments, quotations, staff logins
    conn_ds = server.get_db()
    ds_cur = conn_ds.cursor()
    ds_bid = "bk-del-studio-1"
    ds_cur.execute(
        """
        INSERT INTO bookings (
            id, booking_code, studio_id, room_id, room_name, creator_name,
            creator_phone, creator_project, booking_date, slot_hours_json,
            booking_type, status, created_at
        ) VALUES (?, 'EVO-DEL-S1', ?, ?, 'Suite A', 'Studio Client',
            '+91 98401 99887', 'Studio Cascade Test', '2026-12-31', '[11]',
            'direct', 'confirmed', '2026-12-30 10:00:00')
        """,
        (ds_bid, new_stu_id, first_rm["id"]),
    )
    ds_cur.execute(
        """
        INSERT INTO invoices (
            id, invoice_number, booking_id, studio_id, studio_name, studio_gstin,
            client_name, client_phone, project_title, room_name, hours_or_shifts,
            subtotal, total_amount, payment_status, issued_at
        ) VALUES ('inv-del-s1', 'INV-DEL-S1', ?, ?, 'Aaradhya Sound Lab Pro', '',
            'Studio Client', '+91 98401 99887', 'Studio Cascade Test', 'Suite A', '1 Hr',
            1800, 1800, 'pending', '2026-12-30 10:00:00')
        """,
        (ds_bid, new_stu_id),
    )
    ds_cur.execute(
        """
        INSERT INTO booking_payments (id, booking_id, amount_paise, payment_method, payment_source, created_at)
        VALUES ('bp-del-s1', ?, 50000, 'upi', 'studio_manual', '2026-12-30 10:00:00')
        """,
        (ds_bid,),
    )
    ds_cur.execute(
        """
        INSERT INTO studio_quotations (
            id, quote_code, studio_id, customer_name, customer_phone, project_title,
            line_items_json, subtotal_paise, total_paise, created_at, updated_at
        ) VALUES ('qt-del-s1', 'QT-DEL-S1', ?, 'Studio Client', '9840199887', 'Quote Test',
            '[]', 180000, 180000, '2026-12-30 10:00:00', '2026-12-30 10:00:00')
        """,
        (new_stu_id,),
    )
    conn_ds.commit()
    conn_ds.close()

    del_s_res = api_post(
        "/api/account/delete",
        {"pin": "654321", "confirm_text": "DELETE"},
        token=new_stu_token,
        expect_status=200,
    )
    assert del_s_res["ok"] is True and del_s_res["deleted"] is True

    conn_ds2 = server.get_db()
    for tbl, col, val in (
        ("studios", "id", new_stu_id),
        ("studio_rooms", "studio_id", new_stu_id),
        ("engineers", "studio_id", new_stu_id),
        ("bookings", "studio_id", new_stu_id),
        ("invoices", "studio_id", new_stu_id),
        ("booking_payments", "booking_id", ds_bid),
        ("studio_quotations", "studio_id", new_stu_id),
        ("users", "studio_id", new_stu_id),
    ):
        cnt = conn_ds2.execute(f"SELECT COUNT(*) FROM {tbl} WHERE {col} = ?", (val,)).fetchone()[0]
        assert cnt == 0, f"Orphaned rows found in {tbl} after studio delete: {cnt}"
    conn_ds2.close()
    print("ALL SELF-SERVICE ACCOUNT & STUDIO CASCADE DELETE TESTS PASSED!")

    # 5. Legacy 4-digit PIN account login still works cleanly (200)
    legacy_login = api_post(
        "/api/auth/login",
        {"phone": "9840122334", "pin": "2334", "expected_role": "creator"},
        expect_status=200,
    )
    assert legacy_login["ok"] is True
    print("ALL STUDIO ONBOARDING (STRUCTURED BANK, UPI, 6-DIGIT PIN & LEGACY 4-DIGIT LOGIN) TESTS PASSED!")

    # =========================================================================
    # CASHFREE EASY SPLIT (cashfree_vendor_id + order_splits) TESTS
    # =========================================================================
    es_admin_token = api_post(
        "/api/auth/login",
        {"phone": "9840000000", "pin": "9999", "expected_role": "admin"},
        expect_status=200,
    )["token"]
    es_creator_token = legacy_login["token"]
    es_stu1_token = stu1_owner_token

    # 1. RBAC: unauth -> 401, creator & studio owner -> 403
    api_post(
        "/api/admin/studios/set-cashfree-vendor",
        {"studio_id": "stu-1", "cashfree_vendor_id": "cf_vnd_x", "cashfree_vendor_status": "active"},
        expect_status=401,
    )
    api_post(
        "/api/admin/studios/set-cashfree-vendor",
        {"studio_id": "stu-1", "cashfree_vendor_id": "cf_vnd_x", "cashfree_vendor_status": "active"},
        token=es_creator_token,
        expect_status=403,
    )
    api_post(
        "/api/admin/studios/set-cashfree-vendor",
        {"studio_id": "stu-1", "cashfree_vendor_id": "cf_vnd_x", "cashfree_vendor_status": "active"},
        token=es_stu1_token,
        expect_status=403,
    )

    # 2. Admin links active vendor on stu-1
    link_res = api_post(
        "/api/admin/studios/set-cashfree-vendor",
        {"studio_id": "stu-1", "cashfree_vendor_id": "cf_vnd_stu1_test", "cashfree_vendor_status": "active"},
        token=es_admin_token,
        expect_status=200,
    )
    assert link_res["ok"] is True
    assert link_res["cashfree_vendor_id"] == "cf_vnd_stu1_test"
    assert link_res["cashfree_vendor_status"] == "active"

    # 3. Verify privacy: Creators & public state NEVER see cashfree_vendor_id or bank_account_number
    pub_state = server.build_state_payload(current_user=None)
    pub_stu1 = next(s for s in pub_state["studios"] if s["id"] == "stu-1")
    assert "cashfree_vendor_id" not in pub_stu1
    assert "cashfree_vendor_status" not in pub_stu1
    assert "bank_account_number" not in pub_stu1

    creator_state = api_get_state(token=es_creator_token)
    creator_stu1 = next(s for s in creator_state["studios"] if s["id"] == "stu-1")
    assert "cashfree_vendor_id" not in creator_stu1
    assert "cashfree_vendor_status" not in creator_stu1
    assert "bank_account_number" not in creator_stu1

    stu_state = api_get_state(token=es_stu1_token)
    stu_stu1 = next(s for s in stu_state["studios"] if s["id"] == "stu-1")
    assert stu_stu1.get("cashfree_vendor_status") == "active"
    assert "cashfree_vendor_id" not in stu_stu1

    adm_state = api_get_state(token=es_admin_token)
    adm_stu1 = next(s for s in adm_state["studios"] if s["id"] == "stu-1")
    assert adm_stu1.get("cashfree_vendor_id") == "cf_vnd_stu1_test"
    assert adm_stu1.get("cashfree_vendor_status") == "active"

    # 4. Verify mocked Cashfree order payload includes order_splits when active, omits when not_linked
    os.environ["CASHFREE_APP_ID"] = "cf_test_app_id"
    os.environ["CASHFREE_SECRET_KEY"] = "cf_test_secret_key"
    os.environ["CASHFREE_ENV"] = "sandbox"

    es_cf_orders = []

    def fake_es_cf_api(method, path, body=None):
        es_cf_orders.append((method, path, body))
        if method == "POST" and path == "/orders":
            return {
                "cf_order_id": f"cf_es_{len(es_cf_orders)}",
                "order_id": body["order_id"],
                "payment_session_id": f"sess_es_{len(es_cf_orders)}",
                "order_status": "ACTIVE",
            }
        raise AssertionError(f"Unexpected Easy Split Cashfree call: {method} {path}")

    es_date = (datetime.now() + timedelta(days=40)).strftime("%Y-%m-%d")
    es_stu1_room_id = creator_stu1["rooms"][0]["id"]
    es_cart_payload = {
        "purpose": "token",
        "creator_name": "Vignesh",
        "creator_phone": "9840122334",
        "creator_project": "Easy Split Test",
        "selected_date": es_date,
        "items": [
            {
                "studio_id": "stu-1",
                "room_id": es_stu1_room_id,
                "slot_date": es_date,
                "slot_hours": [10, 11],
                "booking_mode": "hourly",
            }
        ],
    }

    with patch.object(server, "cashfree_api_request", side_effect=fake_es_cf_api):
        # Active vendor -> order_splits MUST be attached with percentage 100
        api_post("/api/payments/create-order", es_cart_payload, token=es_creator_token, expect_status=200)
        assert len(es_cf_orders) == 1
        assert es_cf_orders[0][2].get("order_splits") == [
            {"vendor_id": "cf_vnd_stu1_test", "percentage": 100}
        ]

        # Also check public pay link order creation with active vendor
        es_bk_id = "bk-es-pub-1"
        conn_es = server.get_db()
        conn_es.execute(
            """
            INSERT OR REPLACE INTO bookings (
                id, booking_code, studio_id, room_id, room_name, creator_name, creator_phone,
                creator_project, booking_date, slot_hours_json, booking_type,
                estimated_amount, token_amount, discount_amount, advance_paid,
                status, payment_status, created_at
            ) VALUES (?, 'EVO-ES1', 'stu-1', ?, 'Dolby Suite', 'Vignesh', '9840122334',
                'Easy Split Pub', ?, '[14,15]', 'hourly', 5000, 0, 0, 0, 'confirmed', 'unpaid', '2026-12-30 10:00')
            """,
            (es_bk_id, es_stu1_room_id, es_date),
        )
        conn_es.commit()
        conn_es.close()
        es_pub_tok = server.generate_pay_link_token(es_bk_id, "stu-1")
        api_post("/api/public/create-pay-order", {"token": es_pub_tok}, expect_status=200)
        assert len(es_cf_orders) == 2
        assert es_cf_orders[1][2].get("order_splits") == [
            {"vendor_id": "cf_vnd_stu1_test", "percentage": 100}
        ]

        # Unlink vendor -> order_splits MUST be omitted
        api_post(
            "/api/admin/studios/set-cashfree-vendor",
            {"studio_id": "stu-1", "cashfree_vendor_id": "", "cashfree_vendor_status": "not_linked"},
            token=es_admin_token,
            expect_status=200,
        )
        api_post("/api/payments/create-order", es_cart_payload, token=es_creator_token, expect_status=200)
        assert len(es_cf_orders) == 3
        assert "order_splits" not in es_cf_orders[2][2]

        api_post("/api/public/create-pay-order", {"token": es_pub_tok}, expect_status=200)
        assert len(es_cf_orders) == 4
        assert "order_splits" not in es_cf_orders[3][2]

    print("ALL CASHFREE EASY SPLIT (order_splits, RBAC & PRIVACY) TESTS PASSED!")

    # =========================================================================
    # PROMPT #57: DISPUTES (WITH PROOF), GPS NO-SHOW, PAN & ATTENDEE TESTS
    # =========================================================================
    p57_date = (datetime.now() + timedelta(days=45)).strftime("%Y-%m-%d")

    # 1. PAN number saved by Owner (200), blocked for Engineer (403), stripped from Creator/public state
    api_post(
        "/api/studios/update-tax-profile",
        {"studio_id": "stu-1", "gst_registered": 1, "gstin": "33AABCK4829L1Z5", "pan_number": "ABCDE1234F"},
        token=stu1_eng_token,
        expect_status=403,
    )
    pan_res = api_post(
        "/api/studios/update-tax-profile",
        {
            "studio_id": "stu-1",
            "gst_registered": 1,
            "gstin": "33AABCK4829L1Z5",
            "pan_number": "abcde1234f",
            "allow_remote_sessions": 0,
        },
        token=stu1_owner_token,
        expect_status=200,
    )
    assert pan_res["ok"] is True

    p57_pub_stu1 = next(s for s in server.build_state_payload(current_user=None)["studios"] if s["id"] == "stu-1")
    assert "pan_number" not in p57_pub_stu1
    p57_cr_stu1 = next(s for s in api_get_state(token=es_creator_token)["studios"] if s["id"] == "stu-1")
    assert "pan_number" not in p57_cr_stu1
    p57_adm_stu1 = next(s for s in api_get_state(token=es_admin_token)["studios"] if s["id"] == "stu-1")
    assert p57_adm_stu1.get("pan_number") == "ABCDE1234F"

    # 2. Studio GPS pin via update-profile
    gps_prof_res = api_post(
        "/api/studios/update-profile",
        {"studio_id": "stu-1", "latitude": 13.0524, "longitude": 80.2121},
        token=stu1_owner_token,
        expect_status=200,
    )
    assert gps_prof_res["ok"] is True
    p57_st_gps = next(s for s in server.build_state_payload(current_user=None)["studios"] if s["id"] == "stu-1")
    assert abs(float(p57_st_gps["latitude"]) - 13.0524) < 1e-4
    assert abs(float(p57_st_gps["longitude"]) - 80.2121) < 1e-4

    # 3. Optional attendee_name & attendee_phone persisted on Direct Booking
    dir_att_res = api_post(
        "/api/bookings/create-direct",
        {
            "studio_id": "stu-1",
            "creator_name": "Karthik Producer",
            "creator_phone": "9840122334",
            "project_title": "Attendee GPS Test",
            "room_id": es_stu1_room_id,
            "slot_date": p57_date,
            "slot_hours": [10, 11],
            "rate_mode": "hourly",
            "attendee_name": "Ravi AD",
            "attendee_phone": "9840199999",
        },
        token=stu1_owner_token,
        expect_status=200,
    )
    assert dir_att_res["ok"] is True
    p57_bk_id = dir_att_res["created_booking_id"]
    p57_bk_obj = next(b for b in dir_att_res["bookings"] if b["id"] == p57_bk_id)
    assert p57_bk_obj["attendee_name"] == "Ravi AD"
    assert p57_bk_obj["attendee_phone"] == "9840199999"

    # 4. Booking-specific dispute: wrong creator -> 403; valid owner -> open + proof photo; Admin resolve -> resolved
    other_cr_reg = api_post(
        "/api/auth/register",
        {"role": "creator", "name": "Other Creator", "phone": "9840877665", "pin": "123456"},
        expect_status=200,
    )
    other_cr_token = other_cr_reg["token"]
    api_post(
        "/api/bookings/dispute",
        {"booking_id": p57_bk_id, "reason": "No-Show Dispute", "message": "Not my booking"},
        token=other_cr_token,
        expect_status=403,
    )

    tiny_png_b64 = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
    dsp_res = api_post(
        "/api/bookings/dispute",
        {
            "booking_id": p57_bk_id,
            "reason": "No-Show Dispute",
            "message": "Studio door was closed on arrival.",
            "proof_image_base64": tiny_png_b64,
            "proof_filename": "door_proof.png",
        },
        token=es_creator_token,
        expect_status=200,
    )
    assert dsp_res["ok"] is True
    assert dsp_res["dispute_status"] == "open"
    assert dsp_res["proof_image_url"].startswith("/uploads/dispute_")
    p57_tkt_id = dsp_res["ticket"]["id"]

    conn_p57 = server.get_db()
    assert conn_p57.execute("SELECT dispute_status FROM bookings WHERE id = ?", (p57_bk_id,)).fetchone()[0] == "open"
    conn_p57.close()

    api_post(
        "/api/admin/support-tickets/update",
        {"id": p57_tkt_id, "status": "resolved", "admin_reply": "Reviewed proof photo and resolved."},
        token=es_admin_token,
        expect_status=200,
    )
    conn_p57 = server.get_db()
    assert conn_p57.execute("SELECT dispute_status FROM bookings WHERE id = ?", (p57_bk_id,)).fetchone()[0] == "resolved"
    conn_p57.close()

    # 5. No-Show Haversine GPS verification: within 200m -> 1; 5 km away -> 0
    ns_near_res = api_post(
        "/api/bookings/status",
        {"booking_id": p57_bk_id, "status": "no_show", "staff_lat": 13.0529, "staff_lng": 80.2121},
        token=stu1_owner_token,
        expect_status=200,
    )
    ns_near_bk = next(b for b in ns_near_res["bookings"] if b["id"] == p57_bk_id)
    assert ns_near_bk["noshow_gps_verified"] in (1, True)
    assert int(ns_near_bk["noshow_distance_m"]) <= 200

    # Create a second booking and test 5 km away
    dir_far_res = api_post(
        "/api/bookings/create-direct",
        {
            "studio_id": "stu-1",
            "creator_name": "Karthik Producer",
            "creator_phone": "9840122334",
            "project_title": "Far GPS Test",
            "room_id": es_stu1_room_id,
            "slot_date": p57_date,
            "slot_hours": [14, 15],
            "rate_mode": "hourly",
        },
        token=stu1_owner_token,
        expect_status=200,
    )
    p57_far_id = dir_far_res["created_booking_id"]
    ns_far_res = api_post(
        "/api/bookings/status",
        {"booking_id": p57_far_id, "status": "no_show", "staff_lat": 13.0974, "staff_lng": 80.2121},
        token=stu1_owner_token,
        expect_status=200,
    )
    ns_far_bk = next(b for b in ns_far_res["bookings"] if b["id"] == p57_far_id)
    assert ns_far_bk["noshow_gps_verified"] in (0, False)
    assert int(ns_far_bk["noshow_distance_m"]) > 2000

    print("ALL PROMPT #57 (DISPUTES, GPS NO-SHOW, PAN & ATTENDEE) TESTS PASSED!")

    # --- Prompt #58: Security Hardening Regression Tests ---
    prev_disable_rl = os.environ.pop("EVOSTUDIO_DISABLE_RATE_LIMIT", None)
    prev_evostudio_env = os.environ.get("EVOSTUDIO_ENV")
    try:
        server.AUTH_RATE_LIMITER.clear_all()
        server.LIGHT_RATE_LIMITER.clear_all()

        # 1. Brute-force rate limiting on POST /api/auth/login (5 fails -> 6th returns 429 + Retry-After)
        victim_phone = "9840199999"
        other_phone = "9840188888"
        rl_headers = {"X-Forwarded-For": "10.99.0.1"}

        for attempt in range(5):
            h_fail = MockHandler(headers=rl_headers)
            h_fail.handle_auth_login({"phone": victim_phone, "pin": "000000"})
            assert h_fail.response_status == 401, f"Attempt {attempt + 1} expected 401, got {h_fail.response_status}"

        h_blocked = MockHandler(headers=rl_headers)
        h_blocked.handle_auth_login({"phone": victim_phone, "pin": "000000"})
        assert h_blocked.response_status == 429, f"6th attempt expected 429, got {h_blocked.response_status}"
        assert h_blocked.response_data.get("ok") is False
        assert int(h_blocked.response_data.get("retry_after_seconds", 0)) > 0
        assert "Retry-After" in h_blocked.response_headers
        assert int(h_blocked.response_headers["Retry-After"]) > 0

        # A different phone from the same IP is NOT blocked
        h_other = MockHandler(headers=rl_headers)
        h_other.handle_auth_login({"phone": other_phone, "pin": "000000"})
        assert h_other.response_status == 401, f"Different phone should not be rate-limited, got {h_other.response_status}"

        # Reset counter immediately on successful login
        reset_headers = {"X-Forwarded-For": "10.99.0.2"}
        # Register a dedicated account for reset test
        reg_rl = MockHandler(headers=reset_headers)
        reg_rl.handle_auth_register({
            "name": "RL Reset User",
            "phone": "9840177771",
            "pin": "654321",
            "role": "creator",
        })
        assert reg_rl.response_status == 200
        for _ in range(3):
            h_f = MockHandler(headers=reset_headers)
            h_f.handle_auth_login({"phone": "9840177771", "pin": "111111"})
            assert h_f.response_status == 401
        h_ok = MockHandler(headers=reset_headers)
        h_ok.handle_auth_login({"phone": "9840177771", "pin": "654321"})
        assert h_ok.response_status == 200
        # Counter was reset, so 5 more failures are allowed before 429
        for _ in range(5):
            h_f2 = MockHandler(headers=reset_headers)
            h_f2.handle_auth_login({"phone": "9840177771", "pin": "111111"})
            assert h_f2.response_status == 401
        h_blk2 = MockHandler(headers=reset_headers)
        h_blk2.handle_auth_login({"phone": "9840177771", "pin": "111111"})
        assert h_blk2.response_status == 429

        # Light rate limit on POST /api/auth/register (max 10 / 15 min per IP)
        spam_headers = {"X-Forwarded-For": "10.99.0.3"}
        for i in range(10):
            h_reg_spam = MockHandler(headers=spam_headers)
            h_reg_spam.handle_auth_register({})  # 400 validation error, still counted
            assert h_reg_spam.response_status != 429
        h_reg_blk = MockHandler(headers=spam_headers)
        h_reg_blk.handle_auth_register({})
        assert h_reg_blk.response_status == 429
        assert "Retry-After" in h_reg_blk.response_headers

        # 2. Strict HTTP security headers & production cookie flags
        class HeaderCaptureHandler(server.EvostudioHandler):
            def __init__(self, path="/"):
                self.path = path
                self.captured_headers = {}

            def send_header(self, keyword, value):
                self.captured_headers[keyword] = value

            def end_headers(self):
                # Call EvostudioHandler.end_headers while stubbing SimpleHTTPRequestHandler.end_headers
                orig_super = server.SimpleHTTPRequestHandler.end_headers
                server.SimpleHTTPRequestHandler.end_headers = lambda _self: None
                try:
                    super().end_headers()
                finally:
                    server.SimpleHTTPRequestHandler.end_headers = orig_super

        os.environ["EVOSTUDIO_ENV"] = "development"
        hc_dev = HeaderCaptureHandler("/")
        hc_dev.end_headers()
        assert hc_dev.captured_headers.get("X-Content-Type-Options") == "nosniff"
        assert hc_dev.captured_headers.get("X-Frame-Options") == "SAMEORIGIN"
        assert hc_dev.captured_headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
        assert hc_dev.captured_headers.get("Permissions-Policy") == "camera=(self), geolocation=(self), microphone=()"
        assert "Strict-Transport-Security" not in hc_dev.captured_headers
        dev_cookie = server.build_session_cookie("tok123")
        assert "HttpOnly" in dev_cookie and "Path=/" in dev_cookie and "SameSite=Lax" in dev_cookie
        assert "; Secure" not in dev_cookie

        os.environ["EVOSTUDIO_ENV"] = "production"
        hc_prod = HeaderCaptureHandler("/")
        hc_prod.end_headers()
        assert hc_prod.captured_headers.get("Strict-Transport-Security") == "max-age=31536000; includeSubDomains"
        prod_cookie = server.build_session_cookie("tok123")
        assert "HttpOnly" in prod_cookie and "Path=/" in prod_cookie and "SameSite=Lax" in prod_cookie
        assert "; Secure" in prod_cookie

        # 3. Strict image upload validation (magic bytes + <= 5 MB -> 413)
        svg_payload = base64.b64encode(b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>").decode("ascii")
        api_post(
            "/api/studios/upload-photo",
            {"studio_id": "stu-1", "filename": "evil.png", "image_base64": svg_payload},
            token=stu1_owner_token,
            expect_status=400,
        )

        html_payload = base64.b64encode(b"<html><body><script>alert(1)</script></body></html>").decode("ascii")
        api_post(
            "/api/studios/upload-photo",
            {"studio_id": "stu-1", "filename": "spoof.jpg", "image_base64": html_payload},
            token=stu1_owner_token,
            expect_status=400,
        )

        # >5 MB payload returns HTTP 413
        oversize_png = b"\x89PNG\r\n\x1a\n" + (b"\x00" * (5 * 1024 * 1024))
        oversize_b64 = base64.b64encode(oversize_png).decode("ascii")
        api_post(
            "/api/studios/upload-photo",
            {"studio_id": "stu-1", "filename": "huge.png", "image_base64": oversize_b64},
            token=stu1_owner_token,
            expect_status=413,
        )

        # Genuine minimal PNG succeeds with HTTP 200 (and clean up uploaded file)
        tiny_png = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
        tiny_png_b64 = base64.b64encode(tiny_png).decode("ascii")
        ok_up = api_post(
            "/api/studios/upload-photo",
            {"studio_id": "stu-1", "filename": "valid_sec.png", "image_base64": tiny_png_b64},
            token=stu1_owner_token,
            expect_status=200,
        )
        uploaded_rel = ok_up.get("uploaded_photo_url", "")
        if uploaded_rel.startswith("/uploads/"):
            uploaded_abs = os.path.join(server.PUBLIC_DIR, uploaded_rel.lstrip("/"))
            if os.path.exists(uploaded_abs):
                os.remove(uploaded_abs)

        assert server.detect_image_magic(b"\xff\xd8\xff\xe0\x00\x10JFIF") == "jpeg"
        assert server.detect_image_magic(b"\x89PNG\r\n\x1a\n\x00\x00") == "png"
        assert server.detect_image_magic(b"RIFF\x12\x00\x00\x00WEBP") == "webp"
        assert server.detect_image_magic(b"<svg></svg>") is None

        print("ALL PROMPT #58 (SECURITY HARDENING) TESTS PASSED!")

        # --- Prompt #59: Supabase Storage Adapter, Health & Structured 500 Logging ---
        import io as _io
        import urllib.request as _urllib_req

        saved_sb_url = os.environ.pop("SUPABASE_URL", None)
        saved_sb_key = os.environ.pop("SUPABASE_SERVICE_ROLE_KEY", None)
        saved_sb_bucket = os.environ.pop("SUPABASE_STORAGE_BUCKET", None)
        orig_urlopen = _urllib_req.urlopen
        try:
            # 1. Without Supabase env vars: /api/health reports "local" and local fallback works
            h_health_local = MockHandler()
            h_health_local.handle_health()
            assert h_health_local.response_status == 200
            assert h_health_local.response_data.get("storage") == "local"

            local_url = server.save_base64_upload("sb_test", "local_fallback.png", tiny_png_b64)
            assert local_url.startswith("/uploads/sb_test_")
            local_abs = os.path.join(server.PUBLIC_DIR, local_url.lstrip("/"))
            assert os.path.exists(local_abs)
            os.remove(local_abs)

            # 2. With Supabase env vars + mocked HTTP upload: permanent public URL & /api/health -> "supabase"
            os.environ["SUPABASE_URL"] = "https://mockproj.supabase.co"
            os.environ["SUPABASE_SERVICE_ROLE_KEY"] = "test-service-role-key-not-real"
            os.environ.pop("SUPABASE_STORAGE_BUCKET", None)  # default: evostudio-media

            captured_reqs = []

            class _MockResp:
                def __enter__(self):
                    return self

                def __exit__(self, *args):
                    return False

                def read(self):
                    return b'{"Key":"evostudio-media/ok"}'

            def _mock_urlopen(req, timeout=20):
                captured_reqs.append(req)
                return _MockResp()

            _urllib_req.urlopen = _mock_urlopen

            h_health_sb = MockHandler()
            h_health_sb.handle_health()
            assert h_health_sb.response_status == 200
            assert h_health_sb.response_data.get("storage") == "supabase"
            # Ensure no secrets leak in /api/health
            assert "test-service-role-key-not-real" not in json.dumps(h_health_sb.response_data)

            sb_url = server.save_base64_upload("stu_sb", "studio_cover.png", tiny_png_b64)
            assert sb_url.startswith("https://mockproj.supabase.co/storage/v1/object/public/evostudio-media/stu_sb_"), (
                f"Unexpected Supabase URL: {sb_url}"
            )
            assert len(captured_reqs) == 1
            req0 = captured_reqs[0]
            assert req0.get_method() == "POST"
            assert req0.full_url.startswith("https://mockproj.supabase.co/storage/v1/object/evostudio-media/stu_sb_")
            hdrs_lower = {k.lower(): v for k, v in req0.header_items()}
            assert hdrs_lower.get("authorization") == "Bearer test-service-role-key-not-real"
            assert hdrs_lower.get("apikey") == "test-service-role-key-not-real"
            assert hdrs_lower.get("content-type") == "image/png"
            assert hdrs_lower.get("x-upsert") == "true"

            # 3. Structured single-line JSON error logging with request_id
            import sys as _sys
            old_stderr = _sys.stderr
            buf_err = _io.StringIO()
            _sys.stderr = buf_err
            try:
                h_err = MockHandler()
                h_err.path = "/api/bookings/dispute?x=1"
                rid = h_err._log_unhandled_error("POST", RuntimeError("simulated db boom"))
            finally:
                _sys.stderr = old_stderr
            first_line = buf_err.getvalue().splitlines()[0]
            parsed_log = json.loads(first_line)
            assert parsed_log["request_id"] == rid
            assert parsed_log["method"] == "POST"
            assert parsed_log["path"] == "/api/bookings/dispute"
            assert parsed_log["error"] == "simulated db boom"

            print("ALL PROMPT #59 (SUPABASE STORAGE, HEALTH & STRUCTURED 500 LOGGING) TESTS PASSED!")

            # --- Prompt #60: Self-Serve Pro Subscription Checkout & Invoices ---
            saved_cf_env = {
                k: os.environ.get(k)
                for k in ("CASHFREE_APP_ID", "CASHFREE_SECRET_KEY", "EVOSTUDIO_ALLOW_MOCK_PAY", "PLATFORM_GSTIN", "PLATFORM_LEGAL_NAME")
            }
            orig_cf_req = server.cashfree_api_request
            try:
                os.environ["CASHFREE_APP_ID"] = "cf_test_sub_app"
                os.environ["CASHFREE_SECRET_KEY"] = "cf_test_sub_secret"
                os.environ.pop("PLATFORM_GSTIN", None)
                os.environ.pop("PLATFORM_LEGAL_NAME", None)

                cf_captured = []

                def _mock_cf_sub(method, path, body=None):
                    cf_captured.append({"method": method, "path": path, "body": body})
                    if method == "POST" and path == "/orders":
                        return {
                            "cf_order_id": f"cf_sub_{len(cf_captured)}",
                            "payment_session_id": f"session_sub_{len(cf_captured)}",
                        }
                    if method == "GET" and path.startswith("/orders/"):
                        return {"order_status": "PAID", "order_id": path.split("/orders/", 1)[1]}
                    return {}

                server.cashfree_api_request = _mock_cf_sub

                # 1. RBAC: Engineer & Creator get 403
                api_post(
                    "/api/studio/subscription/create-order",
                    {"studio_id": "stu-1", "billing_cycle": "monthly"},
                    token=stu1_eng_token,
                    expect_status=403,
                )
                api_post(
                    "/api/studio/subscription/create-order",
                    {"studio_id": "stu-1", "billing_cycle": "monthly"},
                    token=creator_token,
                    expect_status=403,
                )

                # 2. Owner creates monthly (₹1,499) & annual (₹14,990) orders with NO order_splits
                ord_m = api_post(
                    "/api/studio/subscription/create-order",
                    {"studio_id": "stu-1", "billing_cycle": "monthly"},
                    token=stu1_owner_token,
                    expect_status=200,
                )
                assert ord_m["amount_inr"] == 1499
                assert ord_m["gst_percentage"] == 0
                assert "order_splits" not in (cf_captured[-1]["body"] or {}), "Subscription order MUST NOT have order_splits"

                ord_a = api_post(
                    "/api/studio/subscription/create-order",
                    {"studio_id": "stu-1", "billing_cycle": "annual"},
                    token=stu1_owner_token,
                    expect_status=200,
                )
                assert ord_a["amount_inr"] == 14990
                assert "order_splits" not in (cf_captured[-1]["body"] or {}), "Annual subscription order MUST NOT have order_splits"

                # 3. Verify monthly order -> activates Pro, sets plan_expires_at, creates 1 SUB-... invoice
                v1 = api_post(
                    "/api/payments/verify-order",
                    {"order_id": ord_m["order_id"]},
                    token=stu1_owner_token,
                    expect_status=200,
                )
                assert v1["subscription"]["plan_tier"] == "pro"
                assert v1["subscription"]["plan_status"] == "active"
                first_expiry = v1["subscription"]["plan_expires_at"]
                assert first_expiry
                assert v1["subscription_invoice"]["invoice_code"].startswith("SUB-")

                # 4. Repeat verify-order -> idempotent, NO duplicate invoice, NO double extension
                api_post(
                    "/api/payments/verify-order",
                    {"order_id": ord_m["order_id"]},
                    token=stu1_owner_token,
                    expect_status=200,
                )
                conn_sub = server.get_db()
                inv_cnt = conn_sub.execute(
                    "SELECT COUNT(*) FROM subscription_invoices WHERE cashfree_order_id = ?",
                    (ord_m["order_id"],),
                ).fetchone()[0]
                exp_after = conn_sub.execute("SELECT plan_expires_at FROM studios WHERE id = 'stu-1'").fetchone()[0]
                conn_sub.close()
                assert inv_cnt == 1, f"Expected 1 subscription invoice, got {inv_cnt}"
                assert exp_after == first_expiry, f"Expiry changed on repeat verify: {first_expiry} vs {exp_after}"

                # 5. GET /api/studio/subscription exposes subscription_invoices to Owner only
                import urllib.parse as _up
                h_sub_owner = MockHandler(headers={"Authorization": f"Bearer {stu1_owner_token}"})
                h_sub_owner.handle_studio_subscription(_up.urlparse("/api/studio/subscription?studio_id=stu-1"))
                assert h_sub_owner.response_status == 200
                assert len(h_sub_owner.response_data.get("subscription_invoices", [])) >= 1
                assert h_sub_owner.response_data["platform_billing"]["legal_name"] == "Evolution Entertainment"

                h_sub_eng = MockHandler(headers={"Authorization": f"Bearer {stu1_eng_token}"})
                h_sub_eng.handle_studio_subscription(_up.urlparse("/api/studio/subscription?studio_id=stu-1"))
                assert h_sub_eng.response_status == 200
                assert "subscription_invoices" not in h_sub_eng.response_data

                print("ALL PROMPT #60 (PRO SUBSCRIPTION CHECKOUT & INVOICES) TESTS PASSED!")
            finally:
                server.cashfree_api_request = orig_cf_req
                for k, v in saved_cf_env.items():
                    if v is None:
                        os.environ.pop(k, None)
                    else:
                        os.environ[k] = v
        finally:
            _urllib_req.urlopen = orig_urlopen
            if saved_sb_url is not None:
                os.environ["SUPABASE_URL"] = saved_sb_url
            else:
                os.environ.pop("SUPABASE_URL", None)
            if saved_sb_key is not None:
                os.environ["SUPABASE_SERVICE_ROLE_KEY"] = saved_sb_key
            else:
                os.environ.pop("SUPABASE_SERVICE_ROLE_KEY", None)
            if saved_sb_bucket is not None:
                os.environ["SUPABASE_STORAGE_BUCKET"] = saved_sb_bucket
            else:
                os.environ.pop("SUPABASE_STORAGE_BUCKET", None)
    finally:
        server.AUTH_RATE_LIMITER.clear_all()
        server.LIGHT_RATE_LIMITER.clear_all()
        if prev_disable_rl is not None:
            os.environ["EVOSTUDIO_DISABLE_RATE_LIMIT"] = prev_disable_rl
        else:
            os.environ.pop("EVOSTUDIO_DISABLE_RATE_LIMIT", None)
        if prev_evostudio_env is not None:
            os.environ["EVOSTUDIO_ENV"] = prev_evostudio_env
        else:
            os.environ.pop("EVOSTUDIO_ENV", None)

    for k, v in saved_env.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v

    # Reset DB back to clean initial state and export seed_state.js
    os.remove(server.DB_PATH)
    server.init_db()
    clean_state = api_get_state()
    with open(os.path.join(server.PUBLIC_DIR, "seed_state.js"), "w", encoding="utf-8") as f:
        f.write("window.EVOSTUDIO_SEED_STATE = " + json.dumps(clean_state, ensure_ascii=False, indent=2) + ";\n")

    print("ALL END-TO-END TESTS (CALENDAR VIEW, 90% IN-APP BALANCE PAY, STAR RATINGS, STUDIO SIGNUP, BATCH PAYOUTS) PASSED!")


if __name__ == "__main__":
    run_tests()
