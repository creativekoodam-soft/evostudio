#!/usr/bin/env python3
"""Safe, dry-run-by-default cleanup script for known Evostudio seeded demo data.

Usage:
  # Dry run (default — makes ZERO modifications):
  python3 scripts/clear_demo_data.py

  # Actually delete known demo rows in a single transaction:
  python3 scripts/clear_demo_data.py --confirm-delete-demo

Environment variables:
  DATABASE_URL  PostgreSQL/Supabase connection URL (optional; defaults to ./evostudio.db SQLite)
  DB_PATH       Override SQLite path (optional)
  ADMIN_PHONE   Preserved admin phone number (never deleted even if matching a pattern)
"""

import argparse
import os
import re
import sqlite3
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_SQLITE_PATH = os.path.join(BASE_DIR, "evostudio.db")

DEMO_STUDIO_IDS = ("stu-1", "stu-2", "stu-3", "stu-4")
DEMO_ROOM_IDS = (
    "rm-101",
    "rm-102",
    "rm-103",
    "rm-201",
    "rm-202",
    "rm-301",
    "rm-302",
    "rm-401",
)
DEMO_ENGINEER_IDS = ("eng-1", "eng-2", "eng-3", "eng-4", "eng-5", "eng-6")
DEMO_BOOKING_IDS = ("bk-101", "bk-102", "bk-103")
DEMO_PAYOUT_IDS = ("pay-101", "pay-102", "pay-103")
DEMO_INVOICE_IDS = ("inv-1001", "inv-1002")
DEMO_REVIEW_IDS = ("rev-101", "rev-102", "rev-103", "rev-104")
DEMO_LEDGER_REFS = ("INV-EVO-0988", "INV-EVO-0994", "INV-EVO-1001", "EVO-2026-801")
DEMO_WALLET_PHONES = ("+91 98401 22334",)
DEMO_TASK_TITLES = (
    "Collect ₹8,748 balance on INV-EVO-1002 (10% Token ₹810 already settled)",
    "Confirm 2:00 PM Dubbing Booth 1 slot (₹180 Token Paid by Nila Creations)",
)


def _normalize_phone_10(phone: str) -> str:
    digits = re.sub(r"\D", "", phone or "")
    return digits[-10:] if len(digits) >= 10 else digits


def _placeholders(n: int, is_pg: bool) -> str:
    token = "%s" if is_pg else "?"
    return ", ".join([token] * n)


def _build_rules(is_pg: bool, admin_phone: str):
    """Return ordered list of (table, description, where_sql, params) in FK-safe deletion order."""
    p = "%s" if is_pg else "?"
    admin_10 = _normalize_phone_10(admin_phone)

    stu_ph = _placeholders(len(DEMO_STUDIO_IDS), is_pg)
    bk_ph = _placeholders(len(DEMO_BOOKING_IDS), is_pg)
    demo_bk_subq = (
        f"SELECT id FROM bookings WHERE id IN ({bk_ph}) OR studio_id IN ({stu_ph})"
    )
    demo_bk_params = list(DEMO_BOOKING_IDS) + list(DEMO_STUDIO_IDS)

    rules = [
        (
            "payment_orders",
            "Payment orders referencing demo bookings (stu-1..stu-4 / bk-101..bk-103)",
            f"booking_id IN ({demo_bk_subq})",
            demo_bk_params,
        ),
        (
            "deliverables",
            "Deliverables for demo/studio bookings (stu-1..stu-4 / bk-101..bk-103)",
            f"booking_id IN ({demo_bk_subq})",
            demo_bk_params,
        ),
        (
            "payment_reminders",
            "Payment reminders for demo studios/bookings (stu-1..stu-4)",
            f"studio_id IN ({stu_ph}) OR booking_id IN ({demo_bk_subq})",
            list(DEMO_STUDIO_IDS) + demo_bk_params,
        ),
        (
            "booking_payments",
            "Booking payments for demo/studio bookings (stu-1..stu-4 / bk-101..bk-103)",
            f"booking_id IN ({demo_bk_subq})",
            demo_bk_params,
        ),
        (
            "token_payouts",
            "Token payouts for demo studios/bookings (pay-101..pay-103 / stu-1..stu-4)",
            f"id IN ({_placeholders(len(DEMO_PAYOUT_IDS), is_pg)}) OR studio_id IN ({stu_ph}) OR booking_id IN ({demo_bk_subq})",
            list(DEMO_PAYOUT_IDS) + list(DEMO_STUDIO_IDS) + demo_bk_params,
        ),
        (
            "invoices",
            "Invoices for demo studios/bookings (inv-1001..inv-1002 / stu-1..stu-4)",
            f"id IN ({_placeholders(len(DEMO_INVOICE_IDS), is_pg)}) OR studio_id IN ({stu_ph}) OR booking_id IN ({demo_bk_subq})",
            list(DEMO_INVOICE_IDS) + list(DEMO_STUDIO_IDS) + demo_bk_params,
        ),
        (
            "studio_reviews",
            "Reviews for demo studios (rev-101..rev-104 / stu-1..stu-4)",
            f"id IN ({_placeholders(len(DEMO_REVIEW_IDS), is_pg)}) OR studio_id IN ({stu_ph})",
            list(DEMO_REVIEW_IDS) + list(DEMO_STUDIO_IDS),
        ),
        (
            "room_slots",
            "Room slots for demo studios (stu-1..stu-4)",
            f"studio_id IN ({stu_ph})",
            list(DEMO_STUDIO_IDS),
        ),
        (
            "studio_quotations",
            "Quotations for demo studios (stu-1..stu-4)",
            f"studio_id IN ({stu_ph})",
            list(DEMO_STUDIO_IDS),
        ),
        (
            "studio_customers",
            "Customers for demo studios (stu-1..stu-4)",
            f"studio_id IN ({stu_ph})",
            list(DEMO_STUDIO_IDS),
        ),
        (
            "bookings",
            "Bookings for demo studios (bk-101..bk-103 / stu-1..stu-4)",
            f"id IN ({bk_ph}) OR studio_id IN ({stu_ph})",
            list(DEMO_BOOKING_IDS) + list(DEMO_STUDIO_IDS),
        ),
        (
            "studio_tasks",
            "Tasks for demo studios (stu-1..stu-4)",
            f"studio_id IN ({stu_ph}) OR title IN ({_placeholders(len(DEMO_TASK_TITLES), is_pg)})",
            list(DEMO_STUDIO_IDS) + list(DEMO_TASK_TITLES),
        ),
        (
            "loyalty_ledger",
            "Loyalty ledger entries for demo studios/refs",
            f"reference_code IN ({_placeholders(len(DEMO_LEDGER_REFS), is_pg)}) OR studio_id IN ({stu_ph})",
            list(DEMO_LEDGER_REFS) + list(DEMO_STUDIO_IDS),
        ),
        (
            "creator_wallet",
            "Demo creator wallet (+91 98401 22334)",
            f"phone IN ({_placeholders(len(DEMO_WALLET_PHONES), is_pg)})",
            list(DEMO_WALLET_PHONES),
        ),
        (
            "engineers",
            "Engineers for demo studios (eng-1..eng-6 / stu-1..stu-4)",
            f"id IN ({_placeholders(len(DEMO_ENGINEER_IDS), is_pg)}) OR studio_id IN ({stu_ph})",
            list(DEMO_ENGINEER_IDS) + list(DEMO_STUDIO_IDS),
        ),
        (
            "studio_rooms",
            "Rooms for demo studios (rm-101..rm-401 / stu-1..stu-4)",
            f"id IN ({_placeholders(len(DEMO_ROOM_IDS), is_pg)}) OR studio_id IN ({stu_ph})",
            list(DEMO_ROOM_IDS) + list(DEMO_STUDIO_IDS),
        ),
        (
            "studios",
            "Demo studios (stu-1..stu-4)",
            f"id IN ({stu_ph})",
            list(DEMO_STUDIO_IDS),
        ),
    ]

    user_where = f"(id LIKE {p} OR id LIKE {p} OR id LIKE {p} OR studio_id IN ({stu_ph})) AND role != 'admin'"
    user_params = ["usr-creator-%", "usr-studio-%", "usr-eng-%"] + list(DEMO_STUDIO_IDS)
    if admin_10:
        user_where += f" AND phone != {p}"
        user_params.append(admin_10)
    rules.append(
        (
            "users",
            "Demo users (usr-creator-*, usr-studio-*, usr-eng-*, or stu-1..stu-4 staff; preserves admins & ADMIN_PHONE)",
            user_where,
            user_params,
        )
    )
    return rules


def _table_exists(cur, table: str, is_pg: bool) -> bool:
    if is_pg:
        cur.execute(
            "SELECT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = %s)",
            (table,),
        )
        return bool(cur.fetchone()[0])
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (table,))
    return cur.fetchone() is not None


def _connect(use_psycopg: bool = False):
    db_url = os.environ.get("DATABASE_URL", "").strip()
    if db_url.startswith(("postgres://", "postgresql://")):
        if use_psycopg:
            import psycopg  # noqa: PLC0415

            conn = psycopg.connect(db_url, autocommit=False)
            return conn, True, f"PostgreSQL/psycopg ({db_url.split('@')[-1].split('/')[0]})"
        try:
            import psycopg2  # noqa: PLC0415

            conn = psycopg2.connect(db_url)
            conn.autocommit = False
            return conn, True, f"PostgreSQL/psycopg2 ({db_url.split('@')[-1].split('/')[0]})"
        except ImportError:
            import psycopg  # noqa: PLC0415

            conn = psycopg.connect(db_url, autocommit=False)
            return conn, True, f"PostgreSQL/psycopg ({db_url.split('@')[-1].split('/')[0]})"

    sqlite_path = os.environ.get("DB_PATH", DEFAULT_SQLITE_PATH).strip() or DEFAULT_SQLITE_PATH
    if not os.path.exists(sqlite_path):
        print(f"ERROR: SQLite database not found at {sqlite_path}", file=sys.stderr)
        sys.exit(1)
    conn = sqlite3.connect(sqlite_path)
    return conn, False, f"SQLite ({sqlite_path})"


REMAINING_CHECK_TABLES = (
    "bookings",
    "users",
    "studios",
    "invoices",
    "booking_payments",
    "studio_quotations",
    "support_tickets",
    "payment_orders",
)


def _print_remaining_report(cur, is_pg: bool, admin_phone: str, matched_by_table: dict, deleted: bool):
    p = "%s" if is_pg else "?"
    admin_10 = _normalize_phone_10(admin_phone)
    header = (
        "Remaining non-admin rows (after deletion):"
        if deleted
        else "Remaining non-admin QA/test rows (if demo rows were removed):"
    )
    print(header)
    for table in REMAINING_CHECK_TABLES:
        if not _table_exists(cur, table, is_pg):
            print(f"  [skip]   {table:<20} (table does not exist)")
            continue
        if table == "users":
            if admin_10:
                cur.execute(
                    f"SELECT COUNT(*) FROM users WHERE NOT (role = 'admin' AND phone = {p})",
                    (admin_10,),
                )
            else:
                cur.execute("SELECT COUNT(*) FROM users WHERE role != 'admin'")
        else:
            cur.execute(f"SELECT COUNT(*) FROM {table}")
        total = int(cur.fetchone()[0])
        remaining = total if deleted else max(0, total - int(matched_by_table.get(table, 0)))
        status = "CLEAN" if remaining == 0 else "EXTRA"
        print(f"  [{status:<5}]  {table:<20} {remaining:>5} rows remaining (current total: {total})")


def main():
    parser = argparse.ArgumentParser(
        description="Safely inspect (dry-run) or delete known Evostudio seeded demo rows."
    )
    parser.add_argument(
        "--confirm-delete-demo",
        action="store_true",
        help="Actually delete matched demo rows inside a single transaction. Without this flag, runs in dry-run mode.",
    )
    parser.add_argument(
        "--use-psycopg",
        action="store_true",
        help="Prefer psycopg (v3) over psycopg2 when connecting to PostgreSQL.",
    )
    args = parser.parse_args()

    admin_phone = os.environ.get("ADMIN_PHONE", "").strip()
    conn, is_pg, label = _connect(use_psycopg=args.use_psycopg)
    cur = conn.cursor()

    mode_str = "DELETE (CONFIRMED)" if args.confirm_delete_demo else "DRY-RUN (no changes will be made)"
    print(f"Target DB: {label}")
    print(f"Mode:      {mode_str}")
    if admin_phone:
        print(f"Preserved ADMIN_PHONE: {_normalize_phone_10(admin_phone)}")
    print("-" * 72)

    rules = _build_rules(is_pg, admin_phone)
    total_matched = 0
    total_deleted = 0
    matched_by_table = {}

    try:
        for table, desc, where_sql, params in rules:
            if not _table_exists(cur, table, is_pg):
                print(f"  [skip]   {table:<20} (table does not exist)")
                continue
            cur.execute(f"SELECT COUNT(*) FROM {table} WHERE {where_sql}", params)
            count = int(cur.fetchone()[0])
            matched_by_table[table] = count
            total_matched += count
            if args.confirm_delete_demo and count > 0:
                cur.execute(f"DELETE FROM {table} WHERE {where_sql}", params)
                deleted = cur.rowcount if cur.rowcount is not None and cur.rowcount >= 0 else count
                total_deleted += deleted
                print(f"  [delete] {table:<20} {deleted:>5} rows  — {desc}")
            else:
                print(f"  [match]  {table:<20} {count:>5} rows  — {desc}")

        print("-" * 72)
        _print_remaining_report(cur, is_pg, admin_phone, matched_by_table, deleted=args.confirm_delete_demo)
        print("-" * 72)
        if args.confirm_delete_demo:
            conn.commit()
            print(f"Committed transaction. Total demo rows deleted: {total_deleted}")
        else:
            conn.rollback()
            print(f"Dry-run complete. Total demo rows that would be removed: {total_matched}")
            print("Re-run with --confirm-delete-demo to execute deletion.")
    except Exception as exc:
        conn.rollback()
        print(f"ERROR: Rolled back transaction due to error: {exc}", file=sys.stderr)
        sys.exit(1)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
