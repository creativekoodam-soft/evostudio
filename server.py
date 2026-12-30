#!/usr/bin/env python3
"""
Evostudio — Cinema Studio Marketplace + Management PWA Backend Server
Includes:
- 2-Step Mobile OTP Authentication (Creator, Studio Partner, Platform Admin)
- Multi-Studio Session Cart & Checkout
- 10% Token Advance Payment Protection & 90% Post-Session In-App Balance Completion
- T+1 Studio Bank Payout Escrow Ledger & Batch Settlement
- Default-Open Cinema Slot Grid & Multi-Date Calendar Blocker
- Verified Creator Star Rating & Studio Review Engine
- Studio GST Invoicing (auto-deducting the 10% Token Advance) & Platform-Wide EvoPoints
- Founder / Platform Admin Control Panel
"""

import base64
import csv
import hashlib
import hmac
import http.cookies
import io
import json
import math
import os
import random
import re
import secrets
import sqlite3
import subprocess
import sys
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from typing import Optional, Dict, Any, List

import evotrap

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PUBLIC_DIR = os.path.join(BASE_DIR, "public")
DB_PATH = os.path.join(BASE_DIR, "evostudio.db")
EVOSTUDIO_ENV = os.environ.get("EVOSTUDIO_ENV", "development").strip().lower()
IS_PRODUCTION = EVOSTUDIO_ENV == "production"


def should_seed_demo() -> bool:
    """Return True when demo data seeding is enabled (defaults to '0' in production, '1' otherwise)."""
    env_mode = os.environ.get("EVOSTUDIO_ENV", "development").strip().lower()
    raw = os.environ.get("EVOSTUDIO_SEED_DEMO")
    if raw is None or raw.strip() == "":
        return env_mode != "production"
    return raw.strip().lower() in ("1", "true", "yes", "on")


EVOSTUDIO_SEED_DEMO = "1" if should_seed_demo() else "0"
PORT = int(os.environ.get("PORT", 4173))
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
DB_BACKEND = "postgres" if DATABASE_URL.startswith(("postgres://", "postgresql://")) else "sqlite"

SESSION_SECRET = os.environ.get("EVOSTUDIO_SECRET") or os.environ.get("EVOSTUDIO_SESSION_SECRET")
if not SESSION_SECRET:
    if IS_PRODUCTION:
        raise RuntimeError("EVOSTUDIO_SECRET must be set when EVOSTUDIO_ENV=production")
    SESSION_SECRET = "evostudio-hmac-session-secret-salt-2026-chennai"

CASHFREE_ENV = os.environ.get("CASHFREE_ENV", "production" if IS_PRODUCTION else "sandbox").strip().lower()
CASHFREE_WEBHOOK_SECRET = os.environ.get("CASHFREE_WEBHOOK_SECRET") or (
    "" if IS_PRODUCTION else "cf_whsec_evostudio_dev_secret_2026"
)
CASHFREE_APP_ID = (os.environ.get("CASHFREE_APP_ID") or os.environ.get("CASHFREE_CLIENT_ID") or "").strip()
CASHFREE_SECRET_KEY = (os.environ.get("CASHFREE_SECRET_KEY") or os.environ.get("CASHFREE_CLIENT_SECRET") or "").strip()
ALLOWED_ORIGINS = os.environ.get("ALLOWED_ORIGINS", "" if IS_PRODUCTION else "*").strip()


def is_production_env() -> bool:
    """Return True when runtime environment is production (reads env dynamically for tests)."""
    return os.environ.get("EVOSTUDIO_ENV", EVOSTUDIO_ENV).strip().lower() == "production"


def build_session_cookie(token: str, max_age: int = 604800) -> str:
    """Build hardened session Set-Cookie header with HttpOnly, Path, SameSite, and Secure in prod."""
    cookie = f"evostudio_session={token}; HttpOnly; Path=/; SameSite=Lax; Max-Age={int(max_age)}"
    if is_production_env():
        cookie += "; Secure"
    return cookie


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter."""

    def __init__(self):
        self._lock = threading.Lock()
        self._buckets: Dict[Any, List[float]] = {}

    def _prune(self, key: Any, window_seconds: float, now: float) -> List[float]:
        cutoff = now - window_seconds
        entries = self._buckets.get(key)
        if not entries:
            return []
        fresh = [ts for ts in entries if ts > cutoff]
        if fresh:
            self._buckets[key] = fresh
        else:
            self._buckets.pop(key, None)
        return fresh

    def check(self, key: Any, max_attempts: int, window_seconds: float):
        """Return (is_blocked, retry_after_seconds) without recording a new attempt."""
        now = time.monotonic()
        with self._lock:
            fresh = self._prune(key, window_seconds, now)
            if len(fresh) >= max_attempts:
                retry_after = max(1, int(math.ceil((fresh[0] + window_seconds) - now)))
                return True, retry_after
            return False, 0

    def record(self, key: Any, window_seconds: float):
        """Record an attempt timestamp for key."""
        now = time.monotonic()
        with self._lock:
            fresh = self._prune(key, window_seconds, now)
            fresh.append(now)
            self._buckets[key] = fresh

    def reset(self, key: Any):
        with self._lock:
            self._buckets.pop(key, None)

    def clear_all(self):
        with self._lock:
            self._buckets.clear()


AUTH_RATE_LIMITER = SlidingWindowRateLimiter()
LIGHT_RATE_LIMITER = SlidingWindowRateLimiter()
AUTH_RATE_LIMIT_MAX_FAILS = 5
AUTH_RATE_LIMIT_WINDOW_SEC = 15 * 60
LIGHT_RATE_LIMIT_MAX_REQS = 10
LIGHT_RATE_LIMIT_WINDOW_SEC = 15 * 60


def is_rate_limit_disabled() -> bool:
    return os.environ.get("EVOSTUDIO_DISABLE_RATE_LIMIT", "").strip() == "1"


def get_cashfree_config():
    cf_env = os.environ.get("CASHFREE_ENV", CASHFREE_ENV).strip().lower()
    cf_env = "production" if cf_env == "production" else "sandbox"
    base_url = "https://api.cashfree.com/pg" if cf_env == "production" else "https://sandbox.cashfree.com/pg"
    app_id = (os.environ.get("CASHFREE_APP_ID") or os.environ.get("CASHFREE_CLIENT_ID") or CASHFREE_APP_ID or "").strip()
    secret_key = (
        os.environ.get("CASHFREE_SECRET_KEY") or os.environ.get("CASHFREE_CLIENT_SECRET") or CASHFREE_SECRET_KEY or ""
    ).strip()
    allow_mock = os.environ.get("EVOSTUDIO_ALLOW_MOCK_PAY", "").strip() == "1"
    return {
        "cf_env": cf_env,
        "base_url": base_url,
        "app_id": app_id,
        "secret_key": secret_key,
        "allow_mock": allow_mock,
    }


def cashfree_api_request(method: str, path: str, body: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    cfg = get_cashfree_config()
    url = f"{cfg['base_url']}{path}"
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "x-api-version": "2023-08-01",
        "x-client-id": cfg["app_id"],
        "x-client-secret": cfg["secret_key"],
    }
    data_bytes = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data_bytes, headers=headers, method=method.upper())
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        err_raw = e.read().decode("utf-8", errors="replace")
        try:
            err_json = json.loads(err_raw)
            msg = err_json.get("message") or err_json.get("error") or err_raw
        except Exception:
            msg = err_raw or str(e)
        raise RuntimeError(f"Cashfree API error ({e.code}): {msg}")
    except Exception as e:
        raise RuntimeError(f"Cashfree API request failed: {e}")


def build_cashfree_order_splits(studio_row=None, prepared_items=None) -> Optional[List[Dict[str, Any]]]:
    """Return Cashfree Easy Split `order_splits` for active linked studio vendor(s) (0% commission)."""
    if studio_row is not None:
        sd = dict(studio_row)
        vid = str(sd.get("cashfree_vendor_id") or "").strip()
        vstatus = str(sd.get("cashfree_vendor_status") or "not_linked").strip().lower()
        if vid and vstatus == "active":
            return [{"vendor_id": vid, "percentage": 100}]
        return None

    if prepared_items:
        vendor_amounts: Dict[str, int] = {}
        for it in prepared_items:
            st = it.get("studio")
            if not st:
                return None
            sd = dict(st)
            vid = str(sd.get("cashfree_vendor_id") or "").strip()
            vstatus = str(sd.get("cashfree_vendor_status") or "not_linked").strip().lower()
            if not (vid and vstatus == "active"):
                return None
            vendor_amounts[vid] = vendor_amounts.get(vid, 0) + int(it.get("token_amount") or 0)
        if not vendor_amounts:
            return None
        if len(vendor_amounts) == 1:
            only_vid = next(iter(vendor_amounts.keys()))
            return [{"vendor_id": only_vid, "percentage": 100}]
        return [{"vendor_id": vid, "amount": float(amt)} for vid, amt in vendor_amounts.items() if amt > 0]

    return None


def haversine_distance_m(lat1: float, lng1: float, lat2: float, lng2: float) -> int:
    """Compute great-circle distance between two lat/lng points in integer meters."""
    r = 6371000.0
    p1 = math.radians(float(lat1))
    p2 = math.radians(float(lat2))
    dp = math.radians(float(lat2) - float(lat1))
    dl = math.radians(float(lng2) - float(lng1))
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return int(round(r * c))


def parse_optional_coord(val, min_val: float, max_val: float) -> Optional[float]:
    if val is None or str(val).strip() == "":
        return None
    try:
        f = float(val)
    except (TypeError, ValueError):
        return None
    if math.isnan(f) or math.isinf(f) or f < min_val or f > max_val:
        return None
    return round(f, 6)


def is_valid_pan(pan: str) -> bool:
    return bool(re.fullmatch(r"[A-Z]{5}[0-9]{4}[A-Z]", pan))


class UploadValidationError(ValueError):
    """Raised when an uploaded image fails size or magic-byte validation."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.status_code = status_code


def detect_image_magic(raw_bytes: bytes) -> Optional[str]:
    """Inspect magic bytes and return 'jpeg', 'png', or 'webp' if genuine, else None."""
    if len(raw_bytes) >= 3 and raw_bytes[:3] == b"\xff\xd8\xff":
        return "jpeg"
    if len(raw_bytes) >= 8 and raw_bytes[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if len(raw_bytes) >= 12 and raw_bytes[:4] == b"RIFF" and raw_bytes[8:12] == b"WEBP":
        return "webp"
    return None


def get_supabase_storage_config() -> Dict[str, str]:
    """Read optional Supabase Storage config from environment dynamically."""
    url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    bucket = os.environ.get("SUPABASE_STORAGE_BUCKET", "evostudio-media").strip() or "evostudio-media"
    return {"url": url, "service_role_key": key, "bucket": bucket}


def supabase_storage_enabled() -> bool:
    cfg = get_supabase_storage_config()
    return bool(cfg["url"] and cfg["service_role_key"])


def upload_bytes_to_supabase_storage(raw_bytes: bytes, object_path: str, content_type: str) -> str:
    """Upload raw image bytes to Supabase Storage via stdlib urllib and return its public URL."""
    cfg = get_supabase_storage_config()
    url = cfg["url"]
    key = cfg["service_role_key"]
    bucket = cfg["bucket"]
    if not url or not key:
        raise RuntimeError("Supabase Storage is not configured (missing SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY).")
    clean_path = str(object_path or "").lstrip("/")
    if not clean_path:
        raise ValueError("object_path is required for Supabase Storage upload.")
    upload_url = f"{url}/storage/v1/object/{bucket}/{clean_path}"
    headers = {
        "Authorization": f"Bearer {key}",
        "apikey": key,
        "Content-Type": content_type or "application/octet-stream",
        "x-upsert": "true",
    }
    req = urllib.request.Request(upload_url, data=raw_bytes, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            resp.read()
    except urllib.error.HTTPError as e:
        err_raw = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Supabase Storage upload failed ({e.code}): {err_raw[:240]}")
    except Exception as e:
        raise RuntimeError(f"Supabase Storage upload request failed: {e}")
    return f"{url}/storage/v1/object/public/{bucket}/{clean_path}"


def save_base64_upload(prefix: str, filename: str, image_base64: str) -> str:
    """Save a validated base64 image (.jpg/.jpeg/.png/.webp, <= 5 MB, verified magic bytes).

    Uploads to Supabase Storage when SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are set;
    otherwise falls back to local public/uploads/.
    """
    base_name = os.path.basename(filename or "proof.jpg")
    stem, ext = os.path.splitext(base_name)
    ext_lower = ext.lower()
    allowed_ext_map = {
        ".jpg": "jpeg",
        ".jpeg": "jpeg",
        ".png": "png",
        ".webp": "webp",
    }
    if ext_lower not in allowed_ext_map:
        raise UploadValidationError("Unsupported image format. Allowed: .jpg, .jpeg, .png, .webp", status_code=400)
    b64 = (image_base64 or "").strip()
    if "," in b64 and b64.startswith("data:"):
        b64 = b64.split(",", 1)[1].strip()
    try:
        raw_bytes = base64.b64decode(b64, validate=True)
    except Exception:
        raise UploadValidationError("Invalid base64 image payload.", status_code=400)
    max_bytes = 5 * 1024 * 1024
    if len(raw_bytes) == 0:
        raise UploadValidationError("Image payload is empty.", status_code=400)
    if len(raw_bytes) > max_bytes:
        raise UploadValidationError("Image size exceeds the 5 MB limit.", status_code=413)
    detected = detect_image_magic(raw_bytes)
    if not detected or detected != allowed_ext_map[ext_lower]:
        raise UploadValidationError(
            "Invalid image content: file signature does not match a genuine JPEG, PNG, or WebP image.",
            status_code=400,
        )
    content_type_map = {
        "jpeg": "image/jpeg",
        "png": "image/png",
        "webp": "image/webp",
    }
    clean_prefix = re.sub(r"[^a-zA-Z0-9_-]", "_", prefix or "img")[:32]
    clean_stem = re.sub(r"[^a-zA-Z0-9_-]", "_", stem)[:48] or "photo"
    safe_filename = f"{clean_prefix}_{int(time.time() * 1000)}_{clean_stem}{ext_lower}"

    if supabase_storage_enabled():
        return upload_bytes_to_supabase_storage(raw_bytes, safe_filename, content_type_map[detected])

    uploads_dir = os.path.join(PUBLIC_DIR, "uploads")
    os.makedirs(uploads_dir, exist_ok=True)
    file_path = os.path.join(uploads_dir, safe_filename)
    with open(file_path, "wb") as f:
        f.write(raw_bytes)
    return f"/uploads/{safe_filename}"


def normalize_phone(phone: str) -> str:
    digits = re.sub(r"\D", "", phone or "")
    if len(digits) >= 10:
        return digits[-10:]
    return digits


def hash_pin(pin: str, salt: Optional[str] = None) -> str:
    if not salt:
        salt = secrets.token_hex(8)
    h = hashlib.sha256((salt + str(pin).strip()).encode("utf-8")).hexdigest()
    return f"{salt}${h}"


def is_valid_new_pin(pin: str) -> bool:
    return bool(re.fullmatch(r"\d{6}", str(pin or "").strip()))


def is_valid_login_pin(pin: str) -> bool:
    return bool(re.fullmatch(r"\d{4,6}", str(pin or "").strip()))


def format_bank_details_label(
    holder_name: str = "",
    bank_name: str = "",
    account_number: str = "",
    ifsc: str = "",
    fallback_label: str = "",
) -> str:
    holder = str(holder_name or "").strip()
    bname = str(bank_name or "").strip()
    acc = re.sub(r"\s+", "", str(account_number or "").strip())
    ifsc_code = str(ifsc or "").strip().upper()
    parts = []
    if bname:
        parts.append(bname)
    elif holder:
        parts.append(holder)
    if acc:
        tail = acc[-4:] if len(acc) >= 4 else acc
        parts.append(f"•••• {tail}")
    summary = " ".join(parts).strip()
    if ifsc_code:
        summary = f"{summary} (IFSC: {ifsc_code})" if summary else f"IFSC: {ifsc_code}"
    if holder and bname and summary:
        summary = f"{summary} · {holder}"
    if summary:
        return summary
    return str(fallback_label or "").strip()


def verify_pin(pin: str, pin_hash: str) -> bool:
    try:
        salt, expected_hash = pin_hash.split("$", 1)
        h = hashlib.sha256((salt + str(pin).strip()).encode("utf-8")).hexdigest()
        return hmac.compare_digest(h, expected_hash)
    except Exception:
        return False


def create_session_token(user_id: str, role: str, studio_id: Optional[str] = None, staff_role: Optional[str] = None) -> str:
    payload = {
        "uid": user_id,
        "role": role,
        "sid": studio_id,
        "staff": staff_role,
        "iat": int(time.time()),
        "exp": int(time.time()) + 7 * 86400,  # 7 days
    }
    payload_json = json.dumps(payload, separators=(",", ":"))
    payload_b64 = base64.urlsafe_b64encode(payload_json.encode("utf-8")).decode("utf-8").rstrip("=")
    sig = hmac.new(SESSION_SECRET.encode("utf-8"), payload_b64.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{payload_b64}.{sig}"


def verify_session_token(token: str) -> Optional[Dict]:
    if not token or "." not in token:
        return None
    try:
        payload_b64, sig = token.split(".", 1)
        expected_sig = hmac.new(SESSION_SECRET.encode("utf-8"), payload_b64.encode("utf-8"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected_sig):
            return None
        pad = len(payload_b64) % 4
        if pad:
            payload_b64 += "=" * (4 - pad)
        payload_json = base64.urlsafe_b64decode(payload_b64.encode("utf-8")).decode("utf-8")
        payload = json.loads(payload_json)
        if payload.get("exp", 0) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


PUBLIC_BASE_URL = os.environ.get("PUBLIC_BASE_URL", "https://evostudio.in").rstrip("/")


def generate_pay_link_token(booking_id: str, studio_id: str) -> str:
    """Create a URL-safe HMAC-SHA256 signed token scoped to a single booking & studio."""
    payload = {
        "purpose": "pay_link",
        "bid": str(booking_id),
        "sid": str(studio_id),
    }
    payload_json = json.dumps(payload, separators=(",", ":"))
    payload_b64 = base64.urlsafe_b64encode(payload_json.encode("utf-8")).decode("utf-8").rstrip("=")
    sig = hmac.new(SESSION_SECRET.encode("utf-8"), payload_b64.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{payload_b64}.{sig}"


def verify_pay_link_token(token: str) -> Optional[Dict]:
    """Verify HMAC-SHA256 signature of a public payment link token."""
    if not token or "." not in token:
        return None
    try:
        payload_b64, sig = token.split(".", 1)
        expected_sig = hmac.new(SESSION_SECRET.encode("utf-8"), payload_b64.encode("utf-8"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected_sig):
            return None
        pad = len(payload_b64) % 4
        if pad:
            payload_b64 += "=" * (4 - pad)
        payload_json = base64.urlsafe_b64decode(payload_b64.encode("utf-8")).decode("utf-8")
        payload = json.loads(payload_json)
        if payload.get("purpose") != "pay_link" or not payload.get("bid") or not payload.get("sid"):
            return None
        return payload
    except Exception:
        return None


def resolve_studio_id(st_id: Optional[str]) -> Optional[str]:
    if not st_id:
        return None
    if st_id in ("st-kodambakkam", "kodambakkam-atmos-dubbing-lab"):
        return "stu-1"
    if st_id in ("st-vadapalani", "vadapalani-chroma-di-color"):
        return "stu-2"
    if st_id in ("st-saligramam", "saligramam-indie-edit-vocal"):
        return "stu-3"
    if st_id in ("st-alwarpet", "alwarpet-sonic-canvas"):
        return "stu-4"
    return st_id


SHIFT_PRESETS = [
    {
        "id": "morning",
        "name": "Morning Shift (4h: 09:00–13:00)",
        "duration_hours": 4,
        "hours": [9, 10, 11, 12],
        "rate_key": "half_day_rate",
        "spans_next_day": False,
        "day1_hours": [9, 10, 11, 12],
        "day2_hours": [],
    },
    {
        "id": "afternoon",
        "name": "Afternoon Shift (4h: 14:00–18:00)",
        "duration_hours": 4,
        "hours": [14, 15, 16, 17],
        "rate_key": "half_day_rate",
        "spans_next_day": False,
        "day1_hours": [14, 15, 16, 17],
        "day2_hours": [],
    },
    {
        "id": "fullday",
        "name": "Full Day (8h: 10:00–18:00)",
        "duration_hours": 8,
        "hours": [10, 11, 12, 13, 14, 15, 16, 17],
        "rate_key": "full_day_rate",
        "spans_next_day": False,
        "day1_hours": [10, 11, 12, 13, 14, 15, 16, 17],
        "day2_hours": [],
    },
    {
        "id": "overnight",
        "name": "Overnight DI / Atmos Shift (8h: 21:00–05:00 next day)",
        "duration_hours": 8,
        "hours": [21, 22, 23, 0, 1, 2, 3, 4],
        "rate_key": "overnight_rate",
        "spans_next_day": True,
        "day1_hours": [21, 22, 23],
        "day2_hours": [0, 1, 2, 3, 4],
    },
]


def seed_engineers(cur):
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS engineers (
            id TEXT PRIMARY KEY,
            studio_id TEXT NOT NULL,
            name TEXT NOT NULL,
            specialty TEXT NOT NULL,
            hourly_or_shift_rate INTEGER NOT NULL,
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (studio_id) REFERENCES studios(id) ON DELETE CASCADE
        );
        """
    )
    studio_count = cur.execute("SELECT COUNT(*) FROM studios").fetchone()[0]
    if should_seed_demo() and studio_count > 0:
        engineers_data = [
            ("eng-1", "stu-1", "Arun Kumar", "Dolby Atmos Mixing & ADR", 500),
            ("eng-2", "stu-1", "Rajesh Kannan", "Senior Sound Recordist & Foley", 400),
            ("eng-3", "stu-2", "Karthik Raja", "Senior Colorist (DaVinci Resolve)", 750),
            ("eng-4", "stu-2", "Suresh Balaji", "Online Editor & Conform", 450),
            ("eng-5", "stu-3", "Vigneshwaran", "Podcast & Vocal Engineer", 300),
            ("eng-6", "stu-4", "Deepak Nathan", "Chief Mastering & Preview Engineer", 800),
        ]
        cur.executemany(
            """
            INSERT INTO engineers (id, studio_id, name, specialty, hourly_or_shift_rate)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT DO NOTHING
            """,
            engineers_data,
        )


def ensure_founder_admin(cur):
    """Ensure the Founder Admin account exists using ADMIN_PHONE/ADMIN_PIN/ADMIN_NAME env vars.

    Falls back to local dev defaults (9840000000 / 9999) ONLY when demo seeding is enabled.
    """
    seed_demo = should_seed_demo()
    admin_phone = os.environ.get("ADMIN_PHONE", "").strip()
    admin_pin = os.environ.get("ADMIN_PIN", "").strip()
    admin_name = os.environ.get("ADMIN_NAME", "").strip()

    if seed_demo:
        if not admin_phone:
            admin_phone = "9840000000"
        if not admin_pin:
            admin_pin = "9999"
    if not admin_name:
        admin_name = "Evostudio Founder Admin"

    if not admin_phone or not admin_pin:
        print(
            "WARNING: ADMIN_PHONE or ADMIN_PIN not set with EVOSTUDIO_SEED_DEMO=0; "
            "skipping Founder Admin auto-creation.",
            file=sys.stderr,
        )
        return False

    digits = re.sub(r"\D", "", admin_phone)
    if len(digits) >= 10:
        admin_phone = digits[-10:]

    existing = cur.execute("SELECT id FROM users WHERE phone = ?", (admin_phone,)).fetchone()
    if existing:
        return True

    admin_id = "usr-admin-1"
    id_taken = cur.execute("SELECT id FROM users WHERE id = ?", (admin_id,)).fetchone()
    if id_taken:
        admin_id = f"usr-admin-{admin_phone[-6:]}"

    cur.execute(
        """
        INSERT INTO users (
            id, name, phone, pin_hash, role, studio_id, staff_role,
            banner_or_company, tier, points, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT DO NOTHING
        """,
        (
            admin_id,
            admin_name,
            admin_phone,
            hash_pin(admin_pin),
            "admin",
            None,
            None,
            "Evostudio Platform HQ",
            "admin",
            0,
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        ),
    )
    return True


def seed_users(cur):
    if not should_seed_demo():
        ensure_founder_admin(cur)
        return

    users_data = [
        # 3 Creators:
        (
            "usr-creator-1",
            "Karthik Subbaraj",
            "9840122334",
            hash_pin("2334"),
            "creator",
            None,
            None,
            "Madras Frame Works",
            "Gold",
            620,
            "2026-11-01 10:00:00",
        ),
        (
            "usr-creator-2",
            "Ananya Ramesh",
            "9840977881",
            hash_pin("7881"),
            "creator",
            None,
            None,
            "Nila Creations",
            "Silver",
            200,
            "2026-11-02 11:30:00",
        ),
        (
            "usr-creator-3",
            "Vignesh Shivan",
            "9840566778",
            hash_pin("6778"),
            "creator",
            None,
            None,
            "Rowdy Pictures",
            "Platinum",
            950,
            "2026-11-03 14:15:00",
        ),
        # 4 Studio Owners:
        (
            "usr-studio-1-owner",
            "S. Murugesan",
            "9840011001",
            hash_pin("1001"),
            "studio",
            "stu-1",
            "owner",
            "Kodambakkam Atmos & Dubbing Lab",
            "pro_saas",
            0,
            "2026-10-15 09:00:00",
        ),
        (
            "usr-studio-2-owner",
            "R. Devaraj",
            "9840022002",
            hash_pin("2002"),
            "studio",
            "stu-2",
            "owner",
            "Vadapalani Chroma DI & Color House",
            "pro_saas",
            0,
            "2026-10-16 09:00:00",
        ),
        (
            "usr-studio-3-owner",
            "P. Priya",
            "9840033003",
            hash_pin("3303"),
            "studio",
            "stu-3",
            "owner",
            "Saligramam Indie Edit & Vocal Hub",
            "pro_saas",
            0,
            "2026-10-18 09:00:00",
        ),
        (
            "usr-studio-4-owner",
            "K. Arumugam",
            "9840044004",
            hash_pin("4404"),
            "studio",
            "stu-4",
            "owner",
            "Alwarpet Sonic Canvas & Preview Lounge",
            "free",
            0,
            "2026-10-20 09:00:00",
        ),
        # 1 Studio Engineer staff (Kodambakkam Atmos / stu-1):
        (
            "usr-studio-1-engineer",
            "Arun Kumar",
            "9840011099",
            hash_pin("1099"),
            "studio",
            "stu-1",
            "engineer",
            "Kodambakkam Atmos & Dubbing Lab",
            "pro_saas",
            0,
            "2026-10-22 10:00:00",
        ),
    ]
    cur.executemany(
        """
        INSERT INTO users (
            id, name, phone, pin_hash, role, studio_id, staff_role,
            banner_or_company, tier, points, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT DO NOTHING
        """,
        users_data,
    )
    ensure_founder_admin(cur)


def generate_check_in_pin():
    return f"{random.randint(1000, 9999)}"


def generate_handoff_voucher():
    chars = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
    seg = lambda n: "".join(random.choice(chars) for _ in range(n))
    return f"EVO-{seg(4)}-{seg(4)}-{seg(4)}-{seg(4)}"


class RowDict(dict):
    """Dict subclass supporting both column-name and positional [0] indexing like sqlite3.Row."""

    def __getitem__(self, key):
        if isinstance(key, int):
            return list(self.values())[key]
        return super().__getitem__(key)


def translate_sql_for_postgres(sql: str) -> str:
    """Translate SQLite SQL syntax (?, datetime('now', ...), INSERT OR IGNORE/REPLACE) to PostgreSQL."""
    # Replace datetime('now', 'localtime') or datetime('now') with CURRENT_TIMESTAMP
    sql = re.sub(
        r"datetime\(\s*'now'\s*(?:,\s*'localtime'\s*)?\)",
        "CURRENT_TIMESTAMP",
        sql,
        flags=re.IGNORECASE,
    )
    # Translate INSERT OR IGNORE INTO ... -> INSERT INTO ... ON CONFLICT DO NOTHING (if not already present)
    if re.search(r"\bINSERT\s+OR\s+IGNORE\s+INTO\b", sql, flags=re.IGNORECASE):
        sql = re.sub(r"\bINSERT\s+OR\s+IGNORE\s+INTO\b", "INSERT INTO", sql, flags=re.IGNORECASE)
        if not re.search(r"\bON\s+CONFLICT\b", sql, flags=re.IGNORECASE):
            sql = sql.rstrip().rstrip(";") + " ON CONFLICT DO NOTHING"

    # Escape literal % characters before converting ? placeholders to %s for psycopg
    sql = sql.replace("%", "%%")

    # Replace ? placeholders outside single-quoted string literals with %s
    out = []
    in_quote = False
    i = 0
    n = len(sql)
    while i < n:
        ch = sql[i]
        if ch == "'":
            out.append(ch)
            if in_quote and i + 1 < n and sql[i + 1] == "'":
                out.append("'")
                i += 2
                continue
            in_quote = not in_quote
        elif ch == "?" and not in_quote:
            out.append("%s")
        else:
            out.append(ch)
        i += 1
    return "".join(out)


def _split_sql_statements(sql_script: str) -> List[str]:
    """Split a SQL script into individual statements, respecting string literals, comments, and $$ blocks."""
    statements: List[str] = []
    buf: List[str] = []
    in_quote = False
    in_dollar = False
    i = 0
    n = len(sql_script)
    while i < n:
        ch = sql_script[i]
        nxt = sql_script[i + 1] if i + 1 < n else ""
        if not in_quote and not in_dollar and ch == "-" and nxt == "-":
            # Skip single-line comment
            while i < n and sql_script[i] != "\n":
                i += 1
            continue
        if not in_quote and ch == "$" and nxt == "$":
            in_dollar = not in_dollar
            buf.append("$$")
            i += 2
            continue
        if not in_dollar and ch == "'":
            buf.append(ch)
            if in_quote and nxt == "'":
                buf.append("'")
                i += 2
                continue
            in_quote = not in_quote
            i += 1
            continue
        if ch == ";" and not in_quote and not in_dollar:
            stmt = "".join(buf).strip()
            if stmt:
                statements.append(stmt)
            buf = []
            i += 1
            continue
        buf.append(ch)
        i += 1
    tail = "".join(buf).strip()
    if tail:
        statements.append(tail)
    return statements


class CursorWrapper:
    """Unified cursor wrapper supporting SQLite and PostgreSQL (psycopg)."""

    def __init__(self, cursor, is_postgres: bool = False):
        self._cur = cursor
        self._is_postgres = is_postgres

    def execute(self, sql: str, params=()):
        if self._is_postgres:
            sql = translate_sql_for_postgres(sql)
        self._cur.execute(sql, params)
        return self

    def executemany(self, sql: str, seq_of_params):
        if self._is_postgres:
            sql = translate_sql_for_postgres(sql)
        self._cur.executemany(sql, seq_of_params)
        return self

    def executescript(self, sql_script: str):
        if self._is_postgres:
            for stmt in _split_sql_statements(sql_script):
                self._cur.execute(stmt)
            return self
        self._cur.executescript(sql_script)
        return self

    def fetchone(self):
        return self._cur.fetchone()

    def fetchall(self):
        return self._cur.fetchall()

    def __getattr__(self, name):
        return getattr(self._cur, name)


class DbWrapper:
    """Unified connection wrapper around sqlite3.Connection and psycopg.Connection."""

    def __init__(self, conn, is_postgres: bool = False):
        self._conn = conn
        self._is_postgres = is_postgres

    def cursor(self):
        return CursorWrapper(self._conn.cursor(), is_postgres=self._is_postgres)

    def execute(self, sql: str, params=()):
        cur = self.cursor()
        return cur.execute(sql, params)

    def executemany(self, sql: str, seq_of_params):
        cur = self.cursor()
        return cur.executemany(sql, seq_of_params)

    def executescript(self, sql_script: str):
        cur = self.cursor()
        return cur.executescript(sql_script)

    def commit(self):
        return self._conn.commit()

    def rollback(self):
        return self._conn.rollback()

    def close(self):
        return self._conn.close()

    def __getattr__(self, name):
        return getattr(self._conn, name)


def get_db():
    if DB_BACKEND == "postgres":
        import psycopg
        from psycopg.rows import dict_row

        def row_dict_factory(cursor):
            make_dict = dict_row(cursor)
            return lambda values: RowDict(make_dict(values))

        conn = psycopg.connect(DATABASE_URL, row_factory=row_dict_factory)
        return DbWrapper(conn, is_postgres=True)

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return DbWrapper(conn, is_postgres=False)


PRO_MONTHLY_PAISE = 149900
PRO_ANNUAL_PAISE = 1499000
PLATFORM_SUBSCRIPTION_SAC = "998314"


def get_platform_billing_config() -> Dict[str, Any]:
    """Read optional platform legal/tax billing metadata dynamically."""
    legal_name = os.environ.get("PLATFORM_LEGAL_NAME", "Evolution Entertainment").strip() or "Evolution Entertainment"
    address = os.environ.get("PLATFORM_ADDRESS", "Chennai, Tamil Nadu, India").strip() or "Chennai, Tamil Nadu, India"
    gstin = os.environ.get("PLATFORM_GSTIN", "").strip().upper()
    return {
        "legal_name": legal_name,
        "address": address,
        "gstin": gstin,
        "sac_code": PLATFORM_SUBSCRIPTION_SAC,
        "is_gst_registered": bool(gstin),
    }


def compute_subscription_pricing(billing_cycle: str) -> Dict[str, Any]:
    """Server-authoritative pricing for Evostudio Pro subscriptions (100% Evolution Entertainment)."""
    cycle = str(billing_cycle or "monthly").strip().lower()
    if cycle not in ("monthly", "annual"):
        raise ValueError("billing_cycle must be 'monthly' or 'annual'.")
    amount_paise = PRO_ANNUAL_PAISE if cycle == "annual" else PRO_MONTHLY_PAISE
    days = 365 if cycle == "annual" else 30
    pb = get_platform_billing_config()
    if pb["is_gst_registered"]:
        gst_pct = 18
        gst_amount_paise = round_gst_paise(amount_paise, is_gst_reg=True)
    else:
        gst_pct = 0
        gst_amount_paise = 0
    total_paise = amount_paise + gst_amount_paise
    return {
        "billing_cycle": cycle,
        "days": days,
        "amount_paise": amount_paise,
        "gst_percentage": gst_pct,
        "gst_amount_paise": gst_amount_paise,
        "total_paise": total_paise,
        "amount_inr": int(round(total_paise / 100.0)),
    }


def studio_has_pro(studio_row) -> bool:
    """Authoritatively check whether a studio currently holds an active Pro entitlement."""
    if not studio_row:
        return False
    sd = dict(studio_row) if not isinstance(studio_row, dict) else studio_row
    tier = (sd.get("plan_tier") or ("pro" if sd.get("subscription_tier") == "pro_saas" else "free")).strip().lower()
    if tier != "pro":
        return False
    status = (sd.get("plan_status") or "active").strip().lower()
    today_str = datetime.now().strftime("%Y-%m-%d")
    if status == "active":
        exp = (sd.get("plan_expires_at") or "").strip()
        return not exp or exp >= today_str
    if status == "trialing":
        trial_end = (sd.get("trial_ends_at") or "").strip()
        return bool(trial_end and trial_end >= today_str)
    return False


def derive_payment_status(gross_paise, paid_paise, payment_due_date="", rate_mode="hourly", has_advance_only=False, today_str=None):
    """Authoritatively derive booking payment_status from ledger totals in integer paise."""
    if rate_mode == "complimentary" or gross_paise <= 0:
        return "paid"
    if paid_paise >= gross_paise or (paid_paise > 0 and (gross_paise - paid_paise) <= 99):
        return "paid"
    due = (payment_due_date or "").strip()
    if due:
        if not today_str:
            today_str = datetime.now().strftime("%Y-%m-%d")
        if due < today_str:
            return "overdue"
    if paid_paise > 0:
        return "advance_received" if has_advance_only else "partially_paid"
    return "unpaid"


def paise_to_inr(paise):
    """Round non-negative integer paise to nearest whole INR (half-up, matching JS Math.round)."""
    return (max(0, int(paise or 0)) + 50) // 100


def round_gst_paise(subtotal_paise, is_gst_reg=True):
    """Compute 18% GST rounded to the nearest whole rupee (multiple of 100 paise, half-up)."""
    if not is_gst_reg or int(subtotal_paise or 0) <= 0:
        return 0
    raw_gst_paise = (int(subtotal_paise) * 18 + 50) // 100
    return ((raw_gst_paise + 50) // 100) * 100


def compute_booking_financials(bk_dict, is_gst_reg, payment_rows):
    """Compute authoritative subtotal, GST, gross, paid, remaining in paise & INR."""
    rate_mode = bk_dict.get("rate_mode") or "hourly"
    if rate_mode == "complimentary":
        subtotal_paise = 0
        gst_paise = 0
        gross_paise = 0
    else:
        neg_paise = bk_dict.get("negotiated_amount_paise")
        if neg_paise is not None:
            subtotal_paise = max(0, int(neg_paise))
        else:
            subtotal_paise = max(0, int(bk_dict.get("estimated_amount") or 0)) * 100
        gst_paise = round_gst_paise(subtotal_paise, is_gst_reg)
        gross_paise = subtotal_paise + gst_paise

    paid_paise = sum(int(r["amount_paise"] or 0) for r in payment_rows)
    raw_remaining_paise = max(0, gross_paise - paid_paise)
    remaining_paise = 0 if (paid_paise > 0 and raw_remaining_paise <= 99) else raw_remaining_paise
    has_adv_only = len(payment_rows) > 0 and all(
        r["payment_source"] in ("direct_advance", "legacy_backfill") for r in payment_rows
    )
    payment_status = derive_payment_status(
        gross_paise,
        paid_paise,
        bk_dict.get("payment_due_date") or "",
        rate_mode,
        has_advance_only=has_adv_only,
    )
    return {
        "subtotal_paise": subtotal_paise,
        "gst_paise": gst_paise,
        "gross_paise": gross_paise,
        "paid_paise": paid_paise,
        "remaining_paise": remaining_paise,
        "subtotal_inr": paise_to_inr(subtotal_paise),
        "gst_inr": paise_to_inr(gst_paise),
        "gross_inr": paise_to_inr(gross_paise),
        "paid_inr": paise_to_inr(paid_paise),
        "remaining_inr": paise_to_inr(remaining_paise),
        "payment_status": payment_status,
    }


def backfill_booking_tracking_and_payments(cur):
    """Idempotently backfill tracking columns and legacy booking_payments rows."""
    today_str = datetime.now().strftime("%Y-%m-%d")
    rows = cur.execute("SELECT * FROM bookings").fetchall()
    studio_gst_map = {
        r["id"]: (bool(r["gst_registered"]) if "gst_registered" in r.keys() else True)
        for r in cur.execute("SELECT id, gst_registered FROM studios").fetchall()
    }
    for row in rows:
        bk = dict(row)
        bk_id = bk["id"]
        legacy_status = bk.get("status") or "requested"
        est_inr = max(0, int(bk.get("estimated_amount") or 0))
        token_inr = max(0, int(bk.get("token_amount") or 0))
        adv_inr = max(0, int(bk.get("advance_paid") or 0))
        is_gst_reg = studio_gst_map.get(bk.get("studio_id"), True)

        # 1. Backfill booking_payments only if no payment row exists for this booking
        existing_pmt = cur.execute(
            "SELECT COUNT(*) FROM booking_payments WHERE booking_id = ?",
            (bk_id,),
        ).fetchone()[0]
        if existing_pmt == 0:
            if legacy_status == "completed":
                gst_inr = int(round(est_inr * 0.18)) if is_gst_reg else 0
                gross_inr = est_inr + gst_inr
                backfill_inr = max(adv_inr, token_inr, gross_inr)
            else:
                backfill_inr = max(token_inr, adv_inr)
            if backfill_inr > 0:
                idem_key = f"legacy_backfill:{bk_id}"
                cur.execute(
                    """
                    INSERT INTO booking_payments (
                        id, booking_id, amount_paise, payment_method,
                        transaction_reference, recorded_by, payment_source,
                        idempotency_key, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(idempotency_key) DO NOTHING
                    """,
                    (
                        f"bp-legacy-{bk_id}",
                        bk_id,
                        backfill_inr * 100,
                        "cashfree",
                        f"LEGACY-{bk.get('booking_code') or bk_id}",
                        "system_migration",
                        "legacy_backfill",
                        idem_key,
                        bk.get("created_at") or datetime.now().strftime("%Y-%m-%d %H:%M"),
                    ),
                )

        # 2. Backfill tracking fields ONLY when uninitialized
        needs_tracking_backfill = (
            bk.get("negotiated_amount_paise") is None
            or not bk.get("booking_source")
            or not bk.get("session_status")
            or not bk.get("payment_status")
            or not bk.get("delivery_status")
        )
        if not needs_tracking_backfill:
            continue

        booking_source = bk.get("booking_source") or "marketplace"
        rate_mode = bk.get("rate_mode") or "hourly"
        neg_paise = bk.get("negotiated_amount_paise")
        if neg_paise is None:
            neg_paise = 0 if rate_mode == "complimentary" else est_inr * 100

        if legacy_status in ("cancelled", "no_show"):
            sess_st = "cancelled"
        elif legacy_status == "completed":
            sess_st = "completed"
        elif legacy_status == "delivery_ready":
            sess_st = "completed" if bk.get("checked_in") else "in_progress"
        elif legacy_status == "checked_in" or bk.get("checked_in"):
            sess_st = "checked_in"
        else:
            sess_st = "scheduled"

        if legacy_status == "completed":
            deliv_st = "released"
        elif bk.get("evotrap_locked"):
            deliv_st = "protected"
        elif legacy_status == "delivery_ready" or bk.get("master_url"):
            deliv_st = "ready"
        else:
            deliv_st = "pending"

        pmt_rows = [
            dict(r)
            for r in cur.execute(
                "SELECT amount_paise, payment_source FROM booking_payments WHERE booking_id = ?",
                (bk_id,),
            ).fetchall()
        ]
        paid_paise = sum(int(r["amount_paise"] or 0) for r in pmt_rows)
        gst_paise = int(round(neg_paise * 18 / 100)) if (is_gst_reg and rate_mode != "complimentary") else 0
        gross_paise = 0 if rate_mode == "complimentary" else (neg_paise + gst_paise)
        has_adv_only = len(pmt_rows) > 0 and all(
            r["payment_source"] in ("direct_advance", "legacy_backfill") for r in pmt_rows
        )
        pay_st = derive_payment_status(
            gross_paise,
            paid_paise,
            bk.get("payment_due_date") or "",
            rate_mode,
            has_advance_only=has_adv_only,
            today_str=today_str,
        )

        cur.execute(
            """
            UPDATE bookings
            SET booking_source = ?,
                session_status = ?,
                payment_status = ?,
                delivery_status = ?,
                rate_mode = ?,
                negotiated_amount_paise = ?
            WHERE id = ?
            """,
            (booking_source, sess_st, pay_st, deliv_st, rate_mode, neg_paise, bk_id),
        )


def migrate_db(cur):
    existing_cols = {row[1] for row in cur.execute("PRAGMA table_info(bookings)").fetchall()}
    new_cols = [
        ("check_in_pin", "TEXT"),
        ("checked_in", "INTEGER NOT NULL DEFAULT 0"),
        ("delivery_mode", "TEXT NOT NULL DEFAULT 'cloud_link'"),
        ("delivery_file_label", "TEXT"),
        ("preview_url", "TEXT"),
        ("master_url", "TEXT"),
        ("handoff_voucher", "TEXT"),
        ("overtime_notes", "TEXT"),
        ("final_bill_approved", "INTEGER NOT NULL DEFAULT 0"),
        ("evotrap_locked", "INTEGER NOT NULL DEFAULT 0"),
        ("evotrap_file_count", "INTEGER NOT NULL DEFAULT 0"),
        ("evotrap_recovery_json", "TEXT"),
        ("tds_rate", "REAL NOT NULL DEFAULT 0.0"),
        ("tds_amount", "INTEGER NOT NULL DEFAULT 0"),
        ("tds_pan", "TEXT"),
        ("paid_net_of_tds", "INTEGER NOT NULL DEFAULT 0"),
        ("engineer_id", "TEXT"),
        ("booking_mode", "TEXT NOT NULL DEFAULT 'hourly'"),
        ("shift_name", "TEXT"),
        ("booking_source", "TEXT NOT NULL DEFAULT 'marketplace'"),
        ("session_status", "TEXT NOT NULL DEFAULT 'scheduled'"),
        ("payment_status", "TEXT NOT NULL DEFAULT 'unpaid'"),
        ("delivery_status", "TEXT NOT NULL DEFAULT 'pending'"),
        ("advance_payment_method", "TEXT NOT NULL DEFAULT ''"),
        ("is_credit_booking", "INTEGER NOT NULL DEFAULT 0"),
        ("payment_due_date", "TEXT NOT NULL DEFAULT ''"),
        ("created_by_user_id", "TEXT NOT NULL DEFAULT ''"),
        ("rate_mode", "TEXT NOT NULL DEFAULT 'hourly'"),
        ("negotiated_amount_paise", "INTEGER"),
        ("booking_notes", "TEXT NOT NULL DEFAULT ''"),
        ("attendee_name", "TEXT NOT NULL DEFAULT ''"),
        ("attendee_phone", "TEXT NOT NULL DEFAULT ''"),
        ("dispute_status", "TEXT NOT NULL DEFAULT 'none'"),
        ("noshow_lat", "REAL"),
        ("noshow_lng", "REAL"),
        ("noshow_distance_m", "INTEGER"),
        ("noshow_gps_verified", "INTEGER NOT NULL DEFAULT 0"),
    ]
    for col_name, col_type in new_cols:
        if col_name not in existing_cols:
            cur.execute(f"ALTER TABLE bookings ADD COLUMN {col_name} {col_type};")

    existing_rm_cols = {row[1] for row in cur.execute("PRAGMA table_info(studio_rooms)").fetchall()}
    if "overnight_rate" not in existing_rm_cols:
        cur.execute("ALTER TABLE studio_rooms ADD COLUMN overnight_rate INTEGER;")
        cur.execute("UPDATE studio_rooms SET overnight_rate = full_day_rate WHERE overnight_rate IS NULL;")

    existing_stu_cols = {row[1] for row in cur.execute("PRAGMA table_info(studios)").fetchall()}
    if "gst_registered" not in existing_stu_cols:
        cur.execute("ALTER TABLE studios ADD COLUMN gst_registered INTEGER NOT NULL DEFAULT 1;")
    for col_name, col_type in [
        ("cover_photo", "TEXT NOT NULL DEFAULT ''"),
        ("gallery_json", "TEXT NOT NULL DEFAULT '[]'"),
        ("services_json", "TEXT NOT NULL DEFAULT '[]'"),
        ("bank_holder_name", "TEXT NOT NULL DEFAULT ''"),
        ("bank_name", "TEXT NOT NULL DEFAULT ''"),
        ("bank_account_number", "TEXT NOT NULL DEFAULT ''"),
        ("bank_ifsc", "TEXT NOT NULL DEFAULT ''"),
        ("plan_tier", "TEXT NOT NULL DEFAULT 'free'"),
        ("plan_status", "TEXT NOT NULL DEFAULT 'active'"),
        ("billing_cycle", "TEXT NOT NULL DEFAULT 'monthly'"),
        ("trial_ends_at", "TEXT NOT NULL DEFAULT ''"),
        ("plan_expires_at", "TEXT NOT NULL DEFAULT ''"),
        ("owner_works_as_engineer", "INTEGER NOT NULL DEFAULT 0"),
        ("partner_type", "TEXT NOT NULL DEFAULT 'studio'"),
        ("upi_id", "TEXT NOT NULL DEFAULT ''"),
        ("allow_remote_sessions", "INTEGER NOT NULL DEFAULT 0"),
        ("cashfree_vendor_id", "TEXT NOT NULL DEFAULT ''"),
        ("cashfree_vendor_status", "TEXT NOT NULL DEFAULT 'not_linked'"),
        ("latitude", "REAL"),
        ("longitude", "REAL"),
        ("pan_number", "TEXT NOT NULL DEFAULT ''"),
    ]:
        if col_name not in existing_stu_cols:
            cur.execute(f"ALTER TABLE studios ADD COLUMN {col_name} {col_type};")
    # Ensure stu-4 Alwarpet Free studio is set to non-GST, and seeded pro_saas studios have plan_tier='pro'
    cur.execute("UPDATE studios SET gst_registered = 0 WHERE id = 'stu-4';")
    cur.execute("UPDATE studios SET plan_tier = 'pro' WHERE subscription_tier = 'pro_saas' AND plan_tier = 'free' AND trial_ends_at = '' AND plan_expires_at = '';")

    existing_inv_cols = {row[1] for row in cur.execute("PRAGMA table_info(invoices)").fetchall()}
    existing_rm_cols = {row[1] for row in cur.execute("PRAGMA table_info(studio_rooms)").fetchall()}
    if "description" not in existing_rm_cols:
        cur.execute("ALTER TABLE studio_rooms ADD COLUMN description TEXT NOT NULL DEFAULT '';")
    new_inv_cols = [
        ("tds_rate", "REAL NOT NULL DEFAULT 0.0"),
        ("tds_amount", "INTEGER NOT NULL DEFAULT 0"),
        ("tds_pan", "TEXT"),
        ("paid_net_of_tds", "INTEGER NOT NULL DEFAULT 0"),
        ("is_bill_of_supply", "INTEGER NOT NULL DEFAULT 0"),
    ]
    for col_name, col_type in new_inv_cols:
        if col_name not in existing_inv_cols:
            cur.execute(f"ALTER TABLE invoices ADD COLUMN {col_name} {col_type};")

    existing_po_cols = {row[1] for row in cur.execute("PRAGMA table_info(token_payouts)").fetchall()}
    new_po_cols = [
        ("route_transfer_id", "TEXT"),
        ("easy_split_transfer_id", "TEXT"),
        ("cashfree_vendor_id", "TEXT"),
        ("studio_payout_amount", "INTEGER"),
        ("platform_fee_amount", "INTEGER"),
    ]
    for col_name, col_type in new_po_cols:
        if col_name not in existing_po_cols:
            cur.execute(f"ALTER TABLE token_payouts ADD COLUMN {col_name} {col_type};")

    existing_payouts_cols = {row[1] for row in cur.execute("PRAGMA table_info(payouts)").fetchall()}
    for col_name, col_type in [("easy_split_transfer_id", "TEXT"), ("cashfree_vendor_id", "TEXT")]:
        if col_name not in existing_payouts_cols:
            cur.execute(f"ALTER TABLE payouts ADD COLUMN {col_name} {col_type};")

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS payment_orders (
            order_id TEXT PRIMARY KEY,
            purpose TEXT NOT NULL,
            user_phone TEXT,
            booking_id TEXT,
            payload_json TEXT,
            amount_inr INTEGER NOT NULL,
            cf_order_id TEXT,
            payment_session_id TEXT,
            status TEXT NOT NULL DEFAULT 'pending',
            created_at TEXT NOT NULL,
            paid_at TEXT
        );
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS payment_orders (
            order_id TEXT PRIMARY KEY,
            purpose TEXT NOT NULL,
            user_phone TEXT,
            booking_id TEXT,
            payload_json TEXT,
            amount_inr INTEGER NOT NULL,
            cf_order_id TEXT,
            payment_session_id TEXT,
            status TEXT NOT NULL DEFAULT 'pending',
            created_at TEXT NOT NULL,
            paid_at TEXT
        );
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS payment_events (
            payment_id TEXT PRIMARY KEY,
            event_type TEXT NOT NULL,
            booking_id TEXT,
            amount INTEGER,
            payload TEXT,
            created_at TEXT NOT NULL
        );
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS payouts (
            id TEXT PRIMARY KEY,
            booking_id TEXT NOT NULL,
            booking_code TEXT,
            studio_id TEXT NOT NULL,
            studio_name TEXT,
            amount INTEGER NOT NULL,
            route_transfer_id TEXT,
            easy_split_transfer_id TEXT,
            cashfree_vendor_id TEXT,
            studio_payout_amount INTEGER,
            platform_fee_amount INTEGER,
            status TEXT NOT NULL DEFAULT 'settled',
            created_at TEXT NOT NULL
        );
        """
    )

    # Safe backfill for seeded demo bookings if needed
    cur.execute(
        """
        UPDATE bookings
        SET check_in_pin = '7492',
            checked_in = 1,
            delivery_mode = coalesce(delivery_mode, 'cloud_link'),
            delivery_file_label = coalesce(delivery_file_label, 'Kadaloram_Trailer_Atmos_7.1.4_Master (18.4 GB)'),
            preview_url = coalesce(preview_url, 'https://vimeo.com/showcase/atmos-reel'),
            master_url = coalesce(master_url, 'https://vimeo.com/showcase/atmos-reel'),
            handoff_voucher = CASE WHEN handoff_voucher IS NULL OR handoff_voucher = 'EVO-8810-9K4M-7X' THEN 'EVO-8810-9K4M-7X2W-5B3Q' ELSE handoff_voucher END,
            final_bill_approved = 1
        WHERE id = 'bk-101'
        """
    )
    cur.execute(
        """
        UPDATE bookings
        SET check_in_pin = '3815',
            checked_in = 0,
            delivery_mode = coalesce(delivery_mode, 'browser_file'),
            delivery_file_label = coalesce(delivery_file_label, 'MadrasNights_Ep3_24bit_WAV_Stems (4.2 GB)'),
            preview_url = coalesce(preview_url, 'https://vimeo.com/showcase/atmos-reel'),
            master_url = coalesce(master_url, 'https://vimeo.com/showcase/atmos-reel'),
            handoff_voucher = CASE WHEN handoff_voucher IS NULL OR handoff_voucher = 'EVO-4920-3P8Q-5M' THEN 'EVO-4920-3P8Q-5M7K-2N9X' ELSE handoff_voucher END,
            final_bill_approved = 0
        WHERE id = 'bk-102'
        """
    )
    cur.execute(
        """
        UPDATE bookings
        SET check_in_pin = '6204',
            checked_in = 1,
            delivery_mode = coalesce(delivery_mode, 'physical_hdd'),
            delivery_file_label = coalesce(delivery_file_label, 'Veyil_4K_DI_ProRes4444_Master (310 GB on Client SSD)'),
            preview_url = coalesce(preview_url, 'https://youtube.com/@chromadi-showreel'),
            master_url = coalesce(master_url, 'Physical Drive Hand-Off: Client Samsung T7 Shield 2TB SSD'),
            handoff_voucher = CASE WHEN handoff_voucher IS NULL OR handoff_voucher = 'EVO-7741-6W2N-9R' THEN 'EVO-7741-6W2N-9R4K-8P1M' ELSE handoff_voucher END,
            final_bill_approved = 1
        WHERE id = 'bk-103'
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            phone TEXT NOT NULL UNIQUE,
            pin_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK (role IN ('creator', 'studio', 'admin')),
            studio_id TEXT,
            staff_role TEXT,
            banner_or_company TEXT,
            tier TEXT DEFAULT 'Silver',
            points INTEGER DEFAULT 0,
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL
        );
        """
    )
    existing_user_cols = {row[1] for row in cur.execute("PRAGMA table_info(users)").fetchall()}
    if "is_active" not in existing_user_cols:
        cur.execute("ALTER TABLE users ADD COLUMN is_active INTEGER NOT NULL DEFAULT 1;")
    u_count = cur.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    if u_count == 0:
        seed_users(cur)
    else:
        ensure_founder_admin(cur)

    seed_engineers(cur)

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS booking_payments (
            id TEXT PRIMARY KEY,
            booking_id TEXT NOT NULL,
            amount_paise INTEGER NOT NULL,
            payment_method TEXT NOT NULL,
            transaction_reference TEXT NOT NULL DEFAULT '',
            recorded_by TEXT NOT NULL DEFAULT '',
            payment_source TEXT NOT NULL,
            idempotency_key TEXT UNIQUE,
            created_at TEXT NOT NULL
        );
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS payment_reminders (
            id TEXT PRIMARY KEY,
            booking_id TEXT NOT NULL,
            studio_id TEXT NOT NULL,
            channel TEXT NOT NULL DEFAULT 'whatsapp',
            sent_by TEXT NOT NULL DEFAULT '',
            sent_at TEXT NOT NULL
        );
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS studio_customers (
            id TEXT PRIMARY KEY,
            studio_id TEXT NOT NULL,
            phone_10 TEXT NOT NULL,
            display_name TEXT NOT NULL DEFAULT '',
            company_name TEXT NOT NULL DEFAULT '',
            gstin TEXT NOT NULL DEFAULT '',
            credit_limit_paise INTEGER NOT NULL DEFAULT 0,
            default_payment_terms_days INTEGER NOT NULL DEFAULT 0,
            internal_notes TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL,
            UNIQUE (studio_id, phone_10)
        );
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS studio_quotations (
            id TEXT PRIMARY KEY,
            quote_code TEXT NOT NULL,
            studio_id TEXT NOT NULL,
            customer_name TEXT NOT NULL,
            customer_phone TEXT NOT NULL,
            company_name TEXT NOT NULL DEFAULT '',
            gstin TEXT NOT NULL DEFAULT '',
            project_title TEXT NOT NULL,
            room_id TEXT NOT NULL DEFAULT '',
            line_items_json TEXT NOT NULL,
            subtotal_paise INTEGER NOT NULL,
            discount_paise INTEGER NOT NULL DEFAULT 0,
            gst_percentage INTEGER NOT NULL DEFAULT 0,
            gst_amount_paise INTEGER NOT NULL DEFAULT 0,
            total_paise INTEGER NOT NULL,
            valid_until TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'draft',
            converted_booking_id TEXT NOT NULL DEFAULT '',
            client_notes TEXT NOT NULL DEFAULT '',
            internal_notes TEXT NOT NULL DEFAULT '',
            created_by_user_id TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS support_tickets (
            id TEXT PRIMARY KEY,
            ticket_code TEXT NOT NULL,
            user_phone TEXT DEFAULT '',
            user_name TEXT DEFAULT '',
            user_role TEXT DEFAULT '',
            studio_id TEXT DEFAULT '',
            booking_id TEXT NOT NULL DEFAULT '',
            booking_code TEXT DEFAULT '',
            category TEXT NOT NULL,
            subject TEXT NOT NULL,
            message TEXT NOT NULL,
            proof_image_url TEXT NOT NULL DEFAULT '',
            status TEXT DEFAULT 'open',
            admin_reply TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        """
    )
    existing_st_cols = {row[1] for row in cur.execute("PRAGMA table_info(support_tickets)").fetchall()}
    for col_name, col_type in [
        ("booking_id", "TEXT NOT NULL DEFAULT ''"),
        ("proof_image_url", "TEXT NOT NULL DEFAULT ''"),
    ]:
        if col_name not in existing_st_cols:
            cur.execute(f"ALTER TABLE support_tickets ADD COLUMN {col_name} {col_type};")
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS subscription_invoices (
            id TEXT PRIMARY KEY,
            invoice_code TEXT NOT NULL,
            studio_id TEXT NOT NULL,
            studio_name TEXT NOT NULL,
            studio_gstin TEXT DEFAULT '',
            billing_cycle TEXT NOT NULL,
            amount_paise INTEGER NOT NULL,
            gst_percentage INTEGER NOT NULL DEFAULT 0,
            gst_amount_paise INTEGER NOT NULL DEFAULT 0,
            total_paise INTEGER NOT NULL,
            period_start TEXT NOT NULL,
            period_end TEXT NOT NULL,
            cashfree_order_id TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'paid',
            created_at TEXT NOT NULL
        );
        """
    )
    backfill_booking_tracking_and_payments(cur)


def init_db():
    conn = get_db()
    cur = conn.cursor()

    if DB_BACKEND == "postgres":
        # Auto-heal partial earlier boot if empty UUID-typed tables exist
        uuid_check = cur.execute(
            "SELECT data_type FROM information_schema.columns WHERE table_schema = 'public' AND table_name = 'users' AND column_name = 'id'"
        ).fetchone()
        if uuid_check and uuid_check[0].lower() == "uuid":
            u_existing = cur.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            if u_existing == 0:
                cur.executescript(
                    "DROP TABLE IF EXISTS deliverables, payouts, token_payouts, payment_events, studio_reviews, studio_tasks, loyalty_ledger, invoices, bookings, room_slots, engineers, studio_rooms, studios, creator_wallet, users, profiles CASCADE;"
                )
            conn.commit()

        schema_path = os.path.join(BASE_DIR, "supabase", "schema.sql")
        with open(schema_path, "r", encoding="utf-8") as sf:
            schema_sql = sf.read()
        cur.executescript(schema_sql)
        conn.commit()

        # Idempotent migration for existing PostgreSQL / Supabase bookings table
        cur.execute("ALTER TABLE bookings DROP CONSTRAINT IF EXISTS bookings_status_check;")
        cur.execute(
            "ALTER TABLE bookings ADD CONSTRAINT bookings_status_check CHECK (status IN ('requested', 'checked_in', 'delivery_ready', 'confirmed', 'completed', 'cancelled', 'no_show'));"
        )
        pg_new_cols = [
            ("booking_source", "TEXT NOT NULL DEFAULT 'marketplace'"),
            ("session_status", "TEXT NOT NULL DEFAULT 'scheduled'"),
            ("payment_status", "TEXT NOT NULL DEFAULT 'unpaid'"),
            ("delivery_status", "TEXT NOT NULL DEFAULT 'pending'"),
            ("advance_payment_method", "TEXT NOT NULL DEFAULT ''"),
            ("is_credit_booking", "INTEGER NOT NULL DEFAULT 0"),
            ("payment_due_date", "TEXT NOT NULL DEFAULT ''"),
            ("created_by_user_id", "TEXT NOT NULL DEFAULT ''"),
            ("rate_mode", "TEXT NOT NULL DEFAULT 'hourly'"),
            ("negotiated_amount_paise", "INTEGER"),
            ("booking_notes", "TEXT NOT NULL DEFAULT ''"),
            ("attendee_name", "TEXT NOT NULL DEFAULT ''"),
            ("attendee_phone", "TEXT NOT NULL DEFAULT ''"),
            ("dispute_status", "TEXT NOT NULL DEFAULT 'none'"),
            ("noshow_lat", "DOUBLE PRECISION"),
            ("noshow_lng", "DOUBLE PRECISION"),
            ("noshow_distance_m", "INTEGER"),
            ("noshow_gps_verified", "INTEGER NOT NULL DEFAULT 0"),
        ]
        for col_name, col_type in pg_new_cols:
            cur.execute(f"ALTER TABLE bookings ADD COLUMN IF NOT EXISTS {col_name} {col_type};")
        for col_name, col_type in [
            ("cover_photo", "TEXT NOT NULL DEFAULT ''"),
            ("gallery_json", "TEXT NOT NULL DEFAULT '[]'"),
            ("services_json", "TEXT NOT NULL DEFAULT '[]'"),
            ("bank_holder_name", "TEXT NOT NULL DEFAULT ''"),
            ("bank_name", "TEXT NOT NULL DEFAULT ''"),
            ("bank_account_number", "TEXT NOT NULL DEFAULT ''"),
            ("bank_ifsc", "TEXT NOT NULL DEFAULT ''"),
            ("plan_tier", "TEXT NOT NULL DEFAULT 'free'"),
            ("plan_status", "TEXT NOT NULL DEFAULT 'active'"),
            ("billing_cycle", "TEXT NOT NULL DEFAULT 'monthly'"),
            ("trial_ends_at", "TEXT NOT NULL DEFAULT ''"),
            ("plan_expires_at", "TEXT NOT NULL DEFAULT ''"),
            ("owner_works_as_engineer", "INTEGER NOT NULL DEFAULT 0"),
            ("partner_type", "TEXT NOT NULL DEFAULT 'studio'"),
            ("upi_id", "TEXT NOT NULL DEFAULT ''"),
            ("allow_remote_sessions", "INTEGER NOT NULL DEFAULT 0"),
            ("cashfree_vendor_id", "TEXT NOT NULL DEFAULT ''"),
            ("cashfree_vendor_status", "TEXT NOT NULL DEFAULT 'not_linked'"),
            ("latitude", "DOUBLE PRECISION"),
            ("longitude", "DOUBLE PRECISION"),
            ("pan_number", "TEXT NOT NULL DEFAULT ''"),
        ]:
            cur.execute(f"ALTER TABLE studios ADD COLUMN IF NOT EXISTS {col_name} {col_type};")
        cur.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS is_active INTEGER NOT NULL DEFAULT 1;")
        cur.execute("ALTER TABLE studio_rooms ADD COLUMN IF NOT EXISTS description TEXT NOT NULL DEFAULT '';")
        cur.execute("UPDATE studios SET plan_tier = 'pro' WHERE subscription_tier = 'pro_saas' AND plan_tier = 'free' AND trial_ends_at = '' AND plan_expires_at = '';")
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS booking_payments (
                id TEXT PRIMARY KEY,
                booking_id TEXT NOT NULL REFERENCES bookings(id) ON DELETE CASCADE,
                amount_paise INTEGER NOT NULL,
                payment_method TEXT NOT NULL,
                transaction_reference TEXT NOT NULL DEFAULT '',
                recorded_by TEXT NOT NULL DEFAULT '',
                payment_source TEXT NOT NULL,
                idempotency_key TEXT UNIQUE,
                created_at TEXT NOT NULL
            );
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS payment_reminders (
                id TEXT PRIMARY KEY,
                booking_id TEXT NOT NULL REFERENCES bookings(id) ON DELETE CASCADE,
                studio_id TEXT NOT NULL,
                channel TEXT NOT NULL DEFAULT 'whatsapp',
                sent_by TEXT NOT NULL DEFAULT '',
                sent_at TEXT NOT NULL
            );
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS studio_customers (
                id TEXT PRIMARY KEY,
                studio_id TEXT NOT NULL,
                phone_10 TEXT NOT NULL,
                display_name TEXT NOT NULL DEFAULT '',
                company_name TEXT NOT NULL DEFAULT '',
                gstin TEXT NOT NULL DEFAULT '',
                credit_limit_paise INTEGER NOT NULL DEFAULT 0,
                default_payment_terms_days INTEGER NOT NULL DEFAULT 0,
                internal_notes TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL,
                UNIQUE (studio_id, phone_10)
            );
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS studio_quotations (
                id TEXT PRIMARY KEY,
                quote_code TEXT NOT NULL,
                studio_id TEXT NOT NULL,
                customer_name TEXT NOT NULL,
                customer_phone TEXT NOT NULL,
                company_name TEXT NOT NULL DEFAULT '',
                gstin TEXT NOT NULL DEFAULT '',
                project_title TEXT NOT NULL,
                room_id TEXT NOT NULL DEFAULT '',
                line_items_json TEXT NOT NULL,
                subtotal_paise INTEGER NOT NULL,
                discount_paise INTEGER NOT NULL DEFAULT 0,
                gst_percentage INTEGER NOT NULL DEFAULT 0,
                gst_amount_paise INTEGER NOT NULL DEFAULT 0,
                total_paise INTEGER NOT NULL,
                valid_until TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'draft',
                converted_booking_id TEXT NOT NULL DEFAULT '',
                client_notes TEXT NOT NULL DEFAULT '',
                internal_notes TEXT NOT NULL DEFAULT '',
                created_by_user_id TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS support_tickets (
                id TEXT PRIMARY KEY,
                ticket_code TEXT NOT NULL,
                user_phone TEXT DEFAULT '',
                user_name TEXT DEFAULT '',
                user_role TEXT DEFAULT '',
                studio_id TEXT DEFAULT '',
                booking_id TEXT NOT NULL DEFAULT '',
                booking_code TEXT DEFAULT '',
                category TEXT NOT NULL,
                subject TEXT NOT NULL,
                message TEXT NOT NULL,
                proof_image_url TEXT NOT NULL DEFAULT '',
                status TEXT DEFAULT 'open',
                admin_reply TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )
        cur.execute("ALTER TABLE support_tickets ADD COLUMN IF NOT EXISTS booking_id TEXT NOT NULL DEFAULT '';")
        cur.execute("ALTER TABLE support_tickets ADD COLUMN IF NOT EXISTS proof_image_url TEXT NOT NULL DEFAULT '';")
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS subscription_invoices (
                id TEXT PRIMARY KEY,
                invoice_code TEXT NOT NULL,
                studio_id TEXT NOT NULL,
                studio_name TEXT NOT NULL,
                studio_gstin TEXT DEFAULT '',
                billing_cycle TEXT NOT NULL,
                amount_paise INTEGER NOT NULL,
                gst_percentage INTEGER NOT NULL DEFAULT 0,
                gst_amount_paise INTEGER NOT NULL DEFAULT 0,
                total_paise INTEGER NOT NULL,
                period_start TEXT NOT NULL,
                period_end TEXT NOT NULL,
                cashfree_order_id TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'paid',
                created_at TEXT NOT NULL
            );
            """
        )
        backfill_booking_tracking_and_payments(cur)
        conn.commit()

        u_count = cur.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if should_seed_demo():
            if u_count == 0:
                seed_users(cur)
                s_count = cur.execute("SELECT COUNT(*) FROM studios").fetchone()[0]
                if s_count == 0:
                    seed_initial_data(cur)
                seed_engineers(cur)
            else:
                ensure_founder_admin(cur)
        else:
            ensure_founder_admin(cur)
        conn.commit()

        conn.close()
        return

    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS creator_wallet (
            phone TEXT PRIMARY KEY,
            full_name TEXT NOT NULL,
            role_title TEXT NOT NULL DEFAULT 'Writer & Director',
            company_or_channel TEXT NOT NULL,
            bio TEXT NOT NULL DEFAULT '',
            city TEXT NOT NULL DEFAULT 'Chennai, Tamil Nadu',
            imdb_url TEXT NOT NULL DEFAULT '',
            showreel_url TEXT NOT NULL DEFAULT '',
            avatar_url TEXT NOT NULL DEFAULT '',
            saved_studios_json TEXT NOT NULL DEFAULT '[]',
            projects_json TEXT NOT NULL DEFAULT '[]',
            loyalty_points INTEGER NOT NULL DEFAULT 620,
            loyalty_tier TEXT NOT NULL DEFAULT 'Gold'
        );

        CREATE TABLE IF NOT EXISTS studios (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            slug TEXT NOT NULL UNIQUE,
            city TEXT NOT NULL DEFAULT 'Chennai',
            locality TEXT NOT NULL,
            address TEXT NOT NULL,
            tagline TEXT NOT NULL,
            description TEXT NOT NULL,
            cover_photo TEXT NOT NULL,
            gallery_json TEXT NOT NULL,
            services_json TEXT NOT NULL,
            languages_json TEXT NOT NULL,
            equipment_json TEXT NOT NULL,
            portfolio_json TEXT NOT NULL,
            budget_band TEXT NOT NULL,
            whatsapp_number TEXT NOT NULL,
            contact_phone TEXT NOT NULL,
            gstin TEXT NOT NULL,
            bank_account_label TEXT NOT NULL DEFAULT 'HDFC Bank •••• 8821 (IFSC: HDFC0001204)',
            bank_holder_name TEXT NOT NULL DEFAULT '',
            bank_name TEXT NOT NULL DEFAULT '',
            bank_account_number TEXT NOT NULL DEFAULT '',
            bank_ifsc TEXT NOT NULL DEFAULT '',
            is_claimed INTEGER NOT NULL DEFAULT 1,
            is_verified INTEGER NOT NULL DEFAULT 1,
            loyalty_partner INTEGER NOT NULL DEFAULT 1,
            subscription_tier TEXT NOT NULL DEFAULT 'pro_saas',
            rating REAL NOT NULL DEFAULT 4.9,
            review_count INTEGER NOT NULL DEFAULT 24,
            open_hour INTEGER NOT NULL DEFAULT 9,
            close_hour INTEGER NOT NULL DEFAULT 21,
            gst_registered INTEGER NOT NULL DEFAULT 1,
            plan_tier TEXT NOT NULL DEFAULT 'free',
            plan_status TEXT NOT NULL DEFAULT 'active',
            billing_cycle TEXT NOT NULL DEFAULT 'monthly',
            trial_ends_at TEXT NOT NULL DEFAULT '',
            plan_expires_at TEXT NOT NULL DEFAULT '',
            owner_works_as_engineer INTEGER NOT NULL DEFAULT 0,
            partner_type TEXT NOT NULL DEFAULT 'studio',
            upi_id TEXT NOT NULL DEFAULT '',
            allow_remote_sessions INTEGER NOT NULL DEFAULT 0,
            cashfree_vendor_id TEXT NOT NULL DEFAULT '',
            cashfree_vendor_status TEXT NOT NULL DEFAULT 'not_linked',
            latitude REAL,
            longitude REAL,
            pan_number TEXT NOT NULL DEFAULT ''
        );

        CREATE TABLE IF NOT EXISTS studio_rooms (
            id TEXT PRIMARY KEY,
            studio_id TEXT NOT NULL,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            capacity INTEGER NOT NULL,
            hourly_rate INTEGER NOT NULL,
            half_day_rate INTEGER NOT NULL,
            full_day_rate INTEGER NOT NULL,
            overnight_rate INTEGER NOT NULL DEFAULT 0,
            photo_url TEXT NOT NULL,
            specs_json TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            FOREIGN KEY (studio_id) REFERENCES studios(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS room_slots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            studio_id TEXT NOT NULL,
            room_id TEXT NOT NULL,
            slot_date TEXT NOT NULL,
            slot_hour INTEGER NOT NULL,
            status TEXT NOT NULL CHECK (status IN ('hold', 'booked', 'blocked')),
            booking_id TEXT,
            blocked_reason TEXT,
            updated_by TEXT NOT NULL DEFAULT 'studio',
            UNIQUE(room_id, slot_date, slot_hour)
        );

        CREATE TABLE IF NOT EXISTS bookings (
            id TEXT PRIMARY KEY,
            booking_code TEXT NOT NULL UNIQUE,
            order_group_id TEXT,
            studio_id TEXT NOT NULL,
            room_id TEXT NOT NULL,
            room_name TEXT NOT NULL,
            creator_name TEXT NOT NULL,
            creator_phone TEXT NOT NULL,
            creator_project TEXT NOT NULL,
            booking_date TEXT NOT NULL,
            slot_hours_json TEXT NOT NULL,
            booking_type TEXT NOT NULL,
            status TEXT NOT NULL CHECK (status IN ('requested', 'checked_in', 'delivery_ready', 'confirmed', 'completed', 'cancelled', 'no_show')),
            loyalty_perk_id TEXT,
            loyalty_perk_label TEXT,
            loyalty_points_redeemed INTEGER NOT NULL DEFAULT 0,
            subtotal_amount INTEGER NOT NULL DEFAULT 0,
            discount_amount INTEGER NOT NULL DEFAULT 0,
            estimated_amount INTEGER NOT NULL DEFAULT 0,
            token_amount INTEGER NOT NULL DEFAULT 0,
            token_payment_status TEXT NOT NULL DEFAULT 'paid_escrow',
            payout_status TEXT NOT NULL DEFAULT 'scheduled_t1' CHECK (payout_status IN ('scheduled_t1', 'settled_to_studio', 'forfeited_to_studio')),
            payout_date TEXT,
            advance_paid INTEGER NOT NULL DEFAULT 0,
            notes TEXT,
            created_at TEXT NOT NULL,
            check_in_pin TEXT,
            checked_in INTEGER NOT NULL DEFAULT 0,
            delivery_mode TEXT NOT NULL DEFAULT 'cloud_link',
            delivery_file_label TEXT,
            preview_url TEXT,
            master_url TEXT,
            handoff_voucher TEXT,
            overtime_notes TEXT,
            final_bill_approved INTEGER NOT NULL DEFAULT 0,
            evotrap_locked INTEGER NOT NULL DEFAULT 0,
            evotrap_file_count INTEGER NOT NULL DEFAULT 0,
            evotrap_recovery_json TEXT,
            tds_rate REAL NOT NULL DEFAULT 0.0,
            tds_amount INTEGER NOT NULL DEFAULT 0,
            tds_pan TEXT,
            paid_net_of_tds INTEGER NOT NULL DEFAULT 0,
            engineer_id TEXT,
            booking_mode TEXT NOT NULL DEFAULT 'hourly',
            shift_name TEXT,
            booking_source TEXT NOT NULL DEFAULT 'marketplace',
            session_status TEXT NOT NULL DEFAULT 'scheduled',
            payment_status TEXT NOT NULL DEFAULT 'unpaid',
            delivery_status TEXT NOT NULL DEFAULT 'pending',
            advance_payment_method TEXT NOT NULL DEFAULT '',
            is_credit_booking INTEGER NOT NULL DEFAULT 0,
            payment_due_date TEXT NOT NULL DEFAULT '',
            created_by_user_id TEXT NOT NULL DEFAULT '',
            rate_mode TEXT NOT NULL DEFAULT 'hourly',
            negotiated_amount_paise INTEGER,
            booking_notes TEXT NOT NULL DEFAULT ''
        );

        CREATE TABLE IF NOT EXISTS token_payouts (
            id TEXT PRIMARY KEY,
            booking_id TEXT NOT NULL,
            booking_code TEXT NOT NULL,
            studio_id TEXT NOT NULL,
            studio_name TEXT NOT NULL,
            bank_account_label TEXT NOT NULL,
            creator_name TEXT NOT NULL,
            session_total INTEGER NOT NULL,
            token_amount INTEGER NOT NULL,
            payment_ref TEXT NOT NULL,
            scheduled_for TEXT NOT NULL,
            status TEXT NOT NULL CHECK (status IN ('scheduled_t1', 'settled_to_studio')),
            settled_at TEXT,
            created_at TEXT NOT NULL,
            route_transfer_id TEXT,
            easy_split_transfer_id TEXT,
            cashfree_vendor_id TEXT,
            studio_payout_amount INTEGER,
            platform_fee_amount INTEGER
        );

        CREATE TABLE IF NOT EXISTS invoices (
            id TEXT PRIMARY KEY,
            invoice_number TEXT NOT NULL UNIQUE,
            booking_id TEXT,
            studio_id TEXT NOT NULL,
            studio_name TEXT NOT NULL,
            studio_gstin TEXT NOT NULL,
            client_name TEXT NOT NULL,
            client_phone TEXT NOT NULL,
            project_title TEXT NOT NULL,
            room_name TEXT NOT NULL,
            hours_or_shifts TEXT NOT NULL,
            subtotal INTEGER NOT NULL,
            discount_amount INTEGER NOT NULL DEFAULT 0,
            gst_percentage REAL NOT NULL DEFAULT 18.0,
            gst_amount INTEGER NOT NULL DEFAULT 0,
            total_amount INTEGER NOT NULL,
            advance_paid INTEGER NOT NULL DEFAULT 0,
            balance_due INTEGER NOT NULL DEFAULT 0,
            payment_status TEXT NOT NULL CHECK (payment_status IN ('pending', 'partial', 'paid')),
            loyalty_points_awarded INTEGER NOT NULL DEFAULT 0,
            issued_at TEXT NOT NULL,
            paid_at TEXT,
            tds_rate REAL NOT NULL DEFAULT 0.0,
            tds_amount INTEGER NOT NULL DEFAULT 0,
            tds_pan TEXT,
            paid_net_of_tds INTEGER NOT NULL DEFAULT 0,
            is_bill_of_supply INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS loyalty_ledger (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            creator_phone TEXT NOT NULL,
            studio_id TEXT,
            studio_name TEXT NOT NULL,
            transaction_type TEXT NOT NULL CHECK (transaction_type IN ('earned', 'redeemed')),
            points INTEGER NOT NULL,
            description TEXT NOT NULL,
            reference_code TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS studio_tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            studio_id TEXT NOT NULL,
            title TEXT NOT NULL,
            category TEXT NOT NULL,
            due_label TEXT NOT NULL,
            client_name TEXT,
            client_phone TEXT,
            is_done INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS studio_reviews (
            id TEXT PRIMARY KEY,
            studio_id TEXT NOT NULL,
            booking_id TEXT,
            creator_name TEXT NOT NULL,
            creator_role TEXT NOT NULL DEFAULT 'Filmmaker & Creator',
            project_title TEXT NOT NULL,
            rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
            comment TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS payment_orders (
            order_id TEXT PRIMARY KEY,
            purpose TEXT NOT NULL,
            user_phone TEXT,
            booking_id TEXT,
            payload_json TEXT,
            amount_inr INTEGER NOT NULL,
            cf_order_id TEXT,
            payment_session_id TEXT,
            status TEXT NOT NULL DEFAULT 'pending',
            created_at TEXT NOT NULL,
            paid_at TEXT
        );

        CREATE TABLE IF NOT EXISTS payment_events (
            payment_id TEXT PRIMARY KEY,
            event_type TEXT NOT NULL,
            booking_id TEXT,
            amount INTEGER,
            payload TEXT,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS payouts (
            id TEXT PRIMARY KEY,
            booking_id TEXT NOT NULL,
            booking_code TEXT,
            studio_id TEXT NOT NULL,
            studio_name TEXT,
            amount INTEGER NOT NULL,
            route_transfer_id TEXT,
            easy_split_transfer_id TEXT,
            cashfree_vendor_id TEXT,
            studio_payout_amount INTEGER,
            platform_fee_amount INTEGER,
            status TEXT NOT NULL DEFAULT 'settled',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            phone TEXT NOT NULL UNIQUE,
            pin_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK (role IN ('creator', 'studio', 'admin')),
            studio_id TEXT,
            staff_role TEXT,
            banner_or_company TEXT,
            tier TEXT DEFAULT 'Silver',
            points INTEGER DEFAULT 0,
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS engineers (
            id TEXT PRIMARY KEY,
            studio_id TEXT NOT NULL,
            name TEXT NOT NULL,
            specialty TEXT NOT NULL,
            hourly_or_shift_rate INTEGER NOT NULL,
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (studio_id) REFERENCES studios(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS booking_payments (
            id TEXT PRIMARY KEY,
            booking_id TEXT NOT NULL,
            amount_paise INTEGER NOT NULL,
            payment_method TEXT NOT NULL,
            transaction_reference TEXT NOT NULL DEFAULT '',
            recorded_by TEXT NOT NULL DEFAULT '',
            payment_source TEXT NOT NULL,
            idempotency_key TEXT UNIQUE,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS payment_reminders (
            id TEXT PRIMARY KEY,
            booking_id TEXT NOT NULL,
            studio_id TEXT NOT NULL,
            channel TEXT NOT NULL DEFAULT 'whatsapp',
            sent_by TEXT NOT NULL DEFAULT '',
            sent_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS studio_customers (
            id TEXT PRIMARY KEY,
            studio_id TEXT NOT NULL,
            phone_10 TEXT NOT NULL,
            display_name TEXT NOT NULL DEFAULT '',
            company_name TEXT NOT NULL DEFAULT '',
            gstin TEXT NOT NULL DEFAULT '',
            credit_limit_paise INTEGER NOT NULL DEFAULT 0,
            default_payment_terms_days INTEGER NOT NULL DEFAULT 0,
            internal_notes TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL,
            UNIQUE (studio_id, phone_10)
        );

        CREATE TABLE IF NOT EXISTS studio_quotations (
            id TEXT PRIMARY KEY,
            quote_code TEXT NOT NULL,
            studio_id TEXT NOT NULL,
            customer_name TEXT NOT NULL,
            customer_phone TEXT NOT NULL,
            company_name TEXT NOT NULL DEFAULT '',
            gstin TEXT NOT NULL DEFAULT '',
            project_title TEXT NOT NULL,
            room_id TEXT NOT NULL DEFAULT '',
            line_items_json TEXT NOT NULL,
            subtotal_paise INTEGER NOT NULL,
            discount_paise INTEGER NOT NULL DEFAULT 0,
            gst_percentage INTEGER NOT NULL DEFAULT 0,
            gst_amount_paise INTEGER NOT NULL DEFAULT 0,
            total_paise INTEGER NOT NULL,
            valid_until TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'draft',
            converted_booking_id TEXT NOT NULL DEFAULT '',
            client_notes TEXT NOT NULL DEFAULT '',
            internal_notes TEXT NOT NULL DEFAULT '',
            created_by_user_id TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        """
    )

    migrate_db(cur)
    conn.commit()

    count = cur.execute("SELECT COUNT(*) FROM studios").fetchone()[0]
    if count == 0 and should_seed_demo():
        seed_initial_data(cur)
        conn.commit()

    conn.close()


def seed_initial_data(cur):
    seed_users(cur)
    seed_engineers(cur)
    today = datetime.now().strftime("%Y-%m-%d")
    tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")

    creator_projects = [
        {
            "id": "proj-1",
            "title": "Kadaloram (Feature Film)",
            "format": "2h 18m • Dolby Atmos & 4K DCI",
            "stage": "Atmos Final Mix",
            "budget_allocated": 180000,
            "budget_spent": 64500,
            "delivery_date": "2026-11-28",
        },
        {
            "id": "proj-2",
            "title": "Veyil — Indie Music Video",
            "format": "4m 12s • Sony FX9 4K HDR",
            "stage": "DI Color Completed",
            "budget_allocated": 35000,
            "budget_spent": 27080,
            "delivery_date": "2026-11-10",
        },
        {
            "id": "proj-3",
            "title": "Madras Nights (OTT Anthology Ep 3)",
            "format": "42m • 5.1 Surround & ADR",
            "stage": "Lead ADR & Dubbing",
            "budget_allocated": 95000,
            "budget_spent": 18000,
            "delivery_date": "2026-12-05",
        },
    ]
    cur.execute(
        """
        INSERT INTO creator_wallet (
            phone, full_name, role_title, company_or_channel, bio, city,
            imdb_url, showreel_url, avatar_url, saved_studios_json, projects_json,
            loyalty_points, loyalty_tier
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "+91 98401 22334",
            "Karthik Subbaraj",
            "Independent Filmmaker & Showrunner",
            "Madras Frame Works",
            "Directing Tamil independent features, OTT anthology originals, and narrative music videos across Chennai.",
            "Chennai, Tamil Nadu",
            "https://imdb.com/name/nm4829102",
            "https://vimeo.com/madrasframeworks",
            "https://images.unsplash.com/photo-1534528741775-53994a69daeb?auto=format&fit=crop&w=400&q=80",
            json.dumps(["stu-1", "stu-2"]),
            json.dumps(creator_projects),
            620,
            "Gold",
        ),
    )

    studios = [
        (
            "stu-1",
            "Kodambakkam Atmos & Dubbing Lab",
            "kodambakkam-atmos-dubbing-lab",
            "Chennai",
            "Kodambakkam",
            "No. 42, Arcot Road, Near AVM Studios, Kodambakkam, Chennai 600024",
            "Dolby Atmos 7.1.4 mixing stage and dual isolated ADR booths",
            "Engineered for Tamil theatrical features, OTT originals, and high-turnaround trailers. Floating box-in-box acoustic architecture with zero metro vibration and veteran Pro Tools HDX re-recording mixers.",
            "https://images.unsplash.com/photo-1598488035139-bdbb2231ce04?auto=format&fit=crop&w=1200&q=85",
            json.dumps(
                [
                    "https://images.unsplash.com/photo-1598488035139-bdbb2231ce04?auto=format&fit=crop&w=1200&q=85",
                    "https://images.unsplash.com/photo-1598653222000-6b7b7a552625?auto=format&fit=crop&w=900&q=80",
                    "https://images.unsplash.com/photo-1511671782779-c97d3d27a1d4?auto=format&fit=crop&w=900&q=80",
                ]
            ),
            json.dumps(["Dubbing", "Dolby Atmos Mixing", "SFX / Foley", "Preview Theatre"]),
            json.dumps(["Tamil", "English", "Telugu", "Malayalam"]),
            json.dumps(["Dolby Atmos 7.1.4 RMU", "Neumann U87 Ai & Schoeps CMIT", "Avid Pro Tools HDX3 + S6 Console", "Genelec SAM 7.1.4 Monitoring"]),
            json.dumps(["https://vimeo.com/showcase/atmos-reel"]),
            "Mid-Tier Pro (₹₹)",
            "919840011001",
            "+91 98400 11001",
            "33AABCK4829L1Z5",
            "HDFC Bank Kodambakkam •••• 8821 (IFSC: HDFC0001204)",
            1,
            1,
            1,
            "pro_saas",
            4.9,
            38,
            9,
            21,
            1,
        ),
        (
            "stu-2",
            "Vadapalani Chroma DI & Color House",
            "vadapalani-chroma-di-color",
            "Chennai",
            "Vadapalani",
            "18, 100 Feet Road, Opposite SIMS Hospital, Vadapalani, Chennai 600026",
            "4K HDR DaVinci Resolve grading theatre and online conform suites",
            "Dedicated color grading and theatrical DI finishing facility in Vadapalani. Equipped with Barco 4K DCI laser projection, Sony BVM-HX310 HDR mastering reference, and 100GbE NVMe SAN.",
            "https://images.unsplash.com/photo-1574717024653-61fd2cf4d44d?auto=format&fit=crop&w=1200&q=85",
            json.dumps(
                [
                    "https://images.unsplash.com/photo-1574717024653-61fd2cf4d44d?auto=format&fit=crop&w=1200&q=85",
                    "https://images.unsplash.com/photo-1535016120720-40c646be5580?auto=format&fit=crop&w=900&q=80",
                    "https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?auto=format&fit=crop&w=900&q=80",
                ]
            ),
            json.dumps(["DI / Color Grading", "Editing", "Preview Theatre"]),
            json.dumps(["Tamil", "English", "Hindi"]),
            json.dumps(["DaVinci Resolve Advanced Panel", "Barco 4K DCI Laser Projector", "Sony BVM-HX310 HDR Reference", "100GbE Shared NVMe Storage"]),
            json.dumps(["https://youtube.com/@chromadi-showreel"]),
            "Premier Feature (₹₹₹)",
            "919840022002",
            "+91 98400 22002",
            "33AADCV9910E1Z2",
            "ICICI Bank Vadapalani •••• 4410 (IFSC: ICIC0006026)",
            1,
            1,
            1,
            "pro_saas",
            4.8,
            29,
            9,
            21,
            1,
        ),
        (
            "stu-3",
            "Saligramam Indie Edit & Vocal Hub",
            "saligramam-indie-edit-vocal",
            "Chennai",
            "Saligramam",
            "7, Dasarathapuram Main Rd, Saligramam, Chennai 600093",
            "Creator-focused dubbing pod, voiceover booth, and Mac Studio M3 edit suites",
            "Built for independent filmmakers, digital ad teams, and music video directors who need transparent hourly rates, fast plug-and-play thunderbolt RAID workflows, and zero friction.",
            "https://images.unsplash.com/photo-1598653222000-6b7b7a552625?auto=format&fit=crop&w=1200&q=85",
            json.dumps(
                [
                    "https://images.unsplash.com/photo-1598653222000-6b7b7a552625?auto=format&fit=crop&w=1200&q=85",
                    "https://images.unsplash.com/photo-1590602847861-f357a9332bbc?auto=format&fit=crop&w=900&q=80",
                    "https://images.unsplash.com/photo-1574717024653-61fd2cf4d44d?auto=format&fit=crop&w=900&q=80",
                ]
            ),
            json.dumps(["Dubbing", "Editing", "DI / Color Grading"]),
            json.dumps(["Tamil", "English"]),
            json.dumps(["Neumann TLM 103 & Shure SM7B", "Mac Studio M3 Ultra Edit Pods", "DaVinci Resolve Mini Panel", "Yamaha HS8 5.1 Pre-Mix Setup"]),
            json.dumps(["https://instagram.com/saligramam_indiehub"]),
            "Indie Friendly (₹)",
            "919840033003",
            "+91 98400 33003",
            "33AAECS7741K1Z9",
            "Axis Bank Saligramam •••• 9102 (IFSC: UTIB0001593)",
            1,
            1,
            1,
            "pro_saas",
            4.7,
            51,
            9,
            21,
            1,
        ),
        (
            "stu-4",
            "Alwarpet Sonic Canvas & Preview Lounge",
            "alwarpet-sonic-canvas",
            "Chennai",
            "Alwarpet",
            "24, TTK Road, Alwarpet, Chennai 600018",
            "Boutique 25-seater 4K Atmos preview theatre and hybrid analog mix room",
            "Private client-facing screening room and surround mixing suite trusted by ad agencies, OTT commissioning editors, and film composers in central Chennai.",
            "https://images.unsplash.com/photo-1511671782779-c97d3d27a1d4?auto=format&fit=crop&w=1200&q=85",
            json.dumps(
                [
                    "https://images.unsplash.com/photo-1511671782779-c97d3d27a1d4?auto=format&fit=crop&w=1200&q=85",
                    "https://images.unsplash.com/photo-1598488035139-bdbb2231ce04?auto=format&fit=crop&w=900&q=80",
                    "https://images.unsplash.com/photo-1598653222000-6b7b7a552625?auto=format&fit=crop&w=900&q=80",
                ]
            ),
            json.dumps(["Preview Theatre", "Dolby Atmos Mixing", "Dubbing", "SFX / Foley"]),
            json.dumps(["Tamil", "English", "Telugu"]),
            json.dumps(["25-Seater Recliner DCP Preview", "Christie 4K RGB Laser", "SSL Origin 32-Ch Hybrid Desk", "Foley Pit with 12 Surface Zones"]),
            json.dumps(["https://soniccanvas.in/reel"]),
            "Premier Feature (₹₹₹)",
            "919840044004",
            "+91 98400 44004",
            "33AABCA5512M1Z8",
            "Kotak Bank Alwarpet •••• 3319 (IFSC: KKBK0008418)",
            0,
            1,
            1,
            "free",
            4.9,
            19,
            9,
            21,
            0,
        ),
    ]
    cur.executemany(
        """
        INSERT INTO studios (
            id, name, slug, city, locality, address, tagline, description,
            cover_photo, gallery_json, services_json, languages_json,
            equipment_json, portfolio_json, budget_band, whatsapp_number,
            contact_phone, gstin, bank_account_label, is_claimed, is_verified,
            loyalty_partner, subscription_tier, rating, review_count,
            open_hour, close_hour, gst_registered
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """,
        studios,
    )
    cur.execute("UPDATE studios SET plan_tier = 'pro' WHERE subscription_tier = 'pro_saas';")
    seed_engineers(cur)

    rooms = [
        (
            "rm-101",
            "stu-1",
            "Atmos Mix Stage A",
            "Dolby Atmos Mixing",
            8,
            2500,
            9000,
            16500,
            18000,
            "https://images.unsplash.com/photo-1598488035139-bdbb2231ce04?auto=format&fit=crop&w=800&q=80",
            json.dumps(["Dolby Atmos 7.1.4", "Avid S6 Console", "Pro Tools HDX3", "Re-Recording Mixer Included"]),
        ),
        (
            "rm-102",
            "stu-1",
            "ADR / Dubbing Booth 1",
            "Dubbing",
            4,
            900,
            3200,
            6000,
            6500,
            "https://images.unsplash.com/photo-1590602847861-f357a9332bbc?auto=format&fit=crop&w=800&q=80",
            json.dumps(["Neumann U87 Ai", "Sennheiser MKH416", "Dual Talent Talkback", "Recordist Included"]),
        ),
        (
            "rm-103",
            "stu-1",
            "Foley & SFX Stage B",
            "SFX / Foley",
            5,
            1500,
            5500,
            10000,
            11000,
            "https://images.unsplash.com/photo-1511671782779-c97d3d27a1d4?auto=format&fit=crop&w=800&q=80",
            json.dumps(["Multi-Surface Foley Pits", "DPA 4060 Pair", "SoundMiner HD Library"]),
        ),
        (
            "rm-201",
            "stu-2",
            "4K DI Grading Theatre 1",
            "DI / Color Grading",
            10,
            3000,
            11000,
            20000,
            22000,
            "https://images.unsplash.com/photo-1574717024653-61fd2cf4d44d?auto=format&fit=crop&w=800&q=80",
            json.dumps(["Barco 4K Laser", "DaVinci Resolve Advanced Panel", "100GbE SAN"]),
        ),
        (
            "rm-202",
            "stu-2",
            "HDR Online & Conform Suite 2",
            "DI / Color Grading",
            4,
            1800,
            6500,
            12000,
            13000,
            "https://images.unsplash.com/photo-1535016120720-40c646be5580?auto=format&fit=crop&w=800&q=80",
            json.dumps(["Sony BVM-HX310 HDR", "Resolve Mini Panel", "Dolby Vision Mastering"]),
        ),
        (
            "rm-301",
            "stu-3",
            "Indie Vocal & Dubbing Pod A",
            "Dubbing",
            3,
            600,
            2200,
            4000,
            4500,
            "https://images.unsplash.com/photo-1598653222000-6b7b7a552625?auto=format&fit=crop&w=800&q=80",
            json.dumps(["Neumann TLM 103", "Zero-Latency Talkback", "Logic Pro / Pro Tools"]),
        ),
        (
            "rm-302",
            "stu-3",
            "Mac Studio M3 Ultra Edit Suite 1",
            "Editing",
            3,
            500,
            1800,
            3200,
            3500,
            "https://images.unsplash.com/photo-1574717024653-61fd2cf4d44d?auto=format&fit=crop&w=800&q=80",
            json.dumps(["Premiere Pro / FCP / Resolve", "Dual 4K Reference Display", "40Gbps RAID"]),
        ),
        (
            "rm-401",
            "stu-4",
            "25-Seater 4K Atmos Preview Theatre",
            "Preview Theatre",
            25,
            4500,
            16000,
            30000,
            32000,
            "https://images.unsplash.com/photo-1511671782779-c97d3d27a1d4?auto=format&fit=crop&w=800&q=80",
            json.dumps(["25 VIP Recliners", "Encrypted DCP Playback", "Dolby Atmos 7.1.4"]),
        ),
    ]
    cur.executemany(
        "INSERT INTO studio_rooms (id, studio_id, name, category, capacity, hourly_rate, half_day_rate, full_day_rate, overnight_rate, photo_url, specs_json) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        rooms,
    )

    initial_slots = [
        ("stu-1", "rm-101", today, 10, "booked", "bk-101", "Confirmed Booking: 'Kadaloram' Trailer Mix", "studio"),
        ("stu-1", "rm-101", today, 11, "booked", "bk-101", "Confirmed Booking: 'Kadaloram' Trailer Mix", "studio"),
        ("stu-1", "rm-101", today, 12, "booked", "bk-101", "Confirmed Booking: 'Kadaloram' Trailer Mix", "studio"),
        ("stu-1", "rm-101", today, 13, "booked", "bk-101", "Confirmed Booking: 'Kadaloram' Trailer Mix", "studio"),
        ("stu-1", "rm-101", today, 16, "blocked", None, "Offline Walk-In Feature Film Lock", "studio"),
        ("stu-1", "rm-101", today, 17, "blocked", None, "Offline Walk-In Feature Film Lock", "studio"),
        ("stu-1", "rm-102", today, 14, "hold", "bk-102", "10% Token Paid: Nila Creations (Lead Dubbing)", "creator"),
        ("stu-1", "rm-102", today, 15, "hold", "bk-102", "10% Token Paid: Nila Creations (Lead Dubbing)", "creator"),
        ("stu-1", "rm-102", today, 18, "blocked", None, "Studio Mic Calibration / Offline Client", "studio"),
        ("stu-2", "rm-201", today, 11, "booked", "bk-103", "Confirmed: 'Veyil' Music Video DI Grade", "studio"),
        ("stu-2", "rm-201", today, 12, "booked", "bk-103", "Confirmed: 'Veyil' Music Video DI Grade", "studio"),
        ("stu-2", "rm-201", today, 15, "blocked", None, "Offline Production House Call Sheet", "studio"),
        ("stu-2", "rm-201", today, 16, "blocked", None, "Offline Production House Call Sheet", "studio"),
        ("stu-3", "rm-301", today, 10, "blocked", None, "Offline YouTube Channel Dubbing", "studio"),
        ("stu-3", "rm-301", tomorrow, 11, "booked", None, "Confirmed Indie Short ADR", "studio"),
    ]
    cur.executemany(
        """
        INSERT INTO room_slots (studio_id, room_id, slot_date, slot_hour, status, booking_id, blocked_reason, updated_by)
        VALUES (?,?,?,?,?,?,?,?)
        """,
        initial_slots,
    )

    bookings = [
        (
            "bk-101",
            "EVO-2026-801",
            "ORD-991",
            "stu-1",
            "rm-101",
            "Atmos Mix Stage A",
            "Karthik Subbaraj",
            "+91 98401 22334",
            "Feature Film 'Kadaloram' — Theatrical Trailer Atmos Mix",
            today,
            json.dumps([10, 11, 12, 13]),
            "half_day",
            "delivery_ready",
            "perk-discount-10",
            "10% Partner Studio Discount (350 pts)",
            350,
            9000,
            900,
            8100,
            810,
            "paid_escrow",
            "settled_to_studio",
            today,
            810,
            "Need 5.1 & Dolby Atmos DCP stems exported by 2 PM.",
            "2026-11-05 18:30",
            "7492",
            1,
            "cloud_link",
            "Kadaloram_Trailer_Atmos_7.1.4_Master (18.4 GB)",
            "https://vimeo.com/showcase/atmos-reel",
            "https://vimeo.com/showcase/atmos-reel",
            "EVO-8810-9K4M-7X2W-5B3Q",
            None,
            1,
            0,
            0,
            None,
            0.0,
            0,
            None,
            0,
            "eng-1",
            "shift",
            "Morning Shift (4h: 09:00–13:00)",
        ),
        (
            "bk-102",
            "EVO-2026-809",
            "ORD-995",
            "stu-1",
            "rm-102",
            "ADR / Dubbing Booth 1",
            "Ananya Ramesh (Nila Creations)",
            "+91 98409 77881",
            "OTT Anthology 'Madras Nights' Ep 3 Dubbing",
            today,
            json.dumps([14, 15]),
            "hourly",
            "requested",
            "perk-buffer-1hr",
            "+1 Bonus Buffer Hour (200 pts)",
            200,
            1800,
            0,
            1800,
            180,
            "paid_escrow",
            "scheduled_t1",
            tomorrow,
            180,
            "2 lead actors arriving at 1:45 PM. 10% Token Advance (₹180) paid.",
            "2026-11-06 00:45",
            "3815",
            0,
            "browser_file",
            "MadrasNights_Ep3_24bit_WAV_Stems (4.2 GB)",
            "https://vimeo.com/showcase/atmos-reel",
            "https://vimeo.com/showcase/atmos-reel",
            "EVO-4920-3P8Q-5M7K-2N9X",
            None,
            0,
            0,
            0,
            None,
            0.0,
            0,
            None,
            0,
            "eng-2",
            "hourly",
            None,
        ),
        (
            "bk-103",
            "EVO-2026-794",
            "ORD-982",
            "stu-2",
            "rm-201",
            "4K DI Grading Theatre 1",
            "Karthik Subbaraj",
            "+91 98401 22334",
            "'Veyil' Indie Music Video — 4K HDR Grade",
            today,
            json.dumps([11, 12]),
            "hourly",
            "completed",
            None,
            None,
            0,
            6000,
            0,
            6000,
            600,
            "paid_escrow",
            "settled_to_studio",
            today,
            6000,
            "Bringing XML + Sony FX9 RAW drive.",
            "2026-11-04 15:20",
            "6204",
            1,
            "physical_hdd",
            "Veyil_4K_DI_ProRes4444_Master (310 GB on Client SSD)",
            "https://youtube.com/@chromadi-showreel",
            "Physical Drive Hand-Off: Client Samsung T7 Shield 2TB SSD",
            "EVO-7741-6W2N-9R4K-8P1M",
            None,
            1,
            0,
            0,
            None,
            0.0,
            0,
            None,
            0,
            "eng-3",
            "hourly",
            None,
        ),
    ]
    cur.executemany(
        """
        INSERT INTO bookings (
            id, booking_code, order_group_id, studio_id, room_id, room_name,
            creator_name, creator_phone, creator_project, booking_date,
            slot_hours_json, booking_type, status, loyalty_perk_id,
            loyalty_perk_label, loyalty_points_redeemed, subtotal_amount,
            discount_amount, estimated_amount, token_amount, token_payment_status,
            payout_status, payout_date, advance_paid, notes, created_at,
            check_in_pin, checked_in, delivery_mode, delivery_file_label,
            preview_url, master_url, handoff_voucher, overtime_notes,
            final_bill_approved, evotrap_locked, evotrap_file_count,
            evotrap_recovery_json, tds_rate, tds_amount, tds_pan,
            paid_net_of_tds, engineer_id, booking_mode, shift_name
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """,
        bookings,
    )
    backfill_booking_tracking_and_payments(cur)

    payouts = [
        (
            "pay-101",
            "bk-102",
            "EVO-2026-809",
            "stu-1",
            "Kodambakkam Atmos & Dubbing Lab",
            "HDFC Bank Kodambakkam •••• 8821 (IFSC: HDFC0001204)",
            "Ananya Ramesh (Nila Creations)",
            1800,
            180,
            "UPI-UTR-631094821",
            f"{tomorrow} 10:00 AM (T+1)",
            "scheduled_t1",
            None,
            "2026-11-06 00:45",
            None,
            None,
            None,
        ),
        (
            "pay-102",
            "bk-101",
            "EVO-2026-801",
            "stu-1",
            "Kodambakkam Atmos & Dubbing Lab",
            "HDFC Bank Kodambakkam •••• 8821 (IFSC: HDFC0001204)",
            "Karthik Subbaraj",
            8100,
            810,
            "UPI-UTR-630881920",
            f"{today} 10:00 AM (T+1)",
            "settled_to_studio",
            f"{today} 09:58 AM",
            "2026-11-05 18:30",
            None,
            None,
            None,
        ),
        (
            "pay-103",
            "bk-103",
            "EVO-2026-794",
            "stu-2",
            "Vadapalani Chroma DI & Color House",
            "ICICI Bank Vadapalani •••• 4410 (IFSC: ICIC0006026)",
            "Karthik Subbaraj",
            6000,
            600,
            "UPI-UTR-629774102",
            f"{today} 10:00 AM (T+1)",
            "settled_to_studio",
            f"{today} 09:55 AM",
            "2026-11-04 15:20",
            None,
            None,
            None,
        ),
    ]
    cur.executemany(
        """
        INSERT INTO token_payouts (
            id, booking_id, booking_code, studio_id, studio_name,
            bank_account_label, creator_name, session_total, token_amount,
            payment_ref, scheduled_for, status, settled_at, created_at,
            route_transfer_id, studio_payout_amount, platform_fee_amount
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """,
        payouts,
    )

    invoices = [
        (
            "inv-1001",
            "INV-EVO-1001",
            "bk-103",
            "stu-2",
            "Vadapalani Chroma DI & Color House",
            "33AADCV9910E1Z2",
            "Karthik Subbaraj",
            "+91 98401 22334",
            "'Veyil' Indie Music Video — 4K HDR Grade",
            "4K DI Grading Theatre 1",
            "2 Hours (11:00 - 13:00)",
            6000,
            0,
            18.0,
            1080,
            7080,
            600,
            0,
            "paid",
            140,
            "2026-11-04 19:10",
            "2026-11-04 19:45",
            0.0,
            0,
            None,
            0,
            0,
        ),
        (
            "inv-1002",
            "INV-EVO-1002",
            "bk-101",
            "stu-1",
            "Kodambakkam Atmos & Dubbing Lab",
            "33AABCK4829L1Z5",
            "Karthik Subbaraj",
            "+91 98401 22334",
            "Feature Film 'Kadaloram' — Theatrical Trailer Atmos Mix",
            "Atmos Mix Stage A",
            "4-Hr Call Sheet (10:00 - 14:00)",
            9000,
            900,
            18.0,
            1458,
            9558,
            810,
            8748,
            "partial",
            0,
            "2026-11-05 20:00",
            None,
            0.0,
            0,
            None,
            0,
            0,
        ),
    ]
    cur.executemany("INSERT INTO invoices VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", invoices)

    ledger = [
        (
            "+91 98401 22334",
            "stu-3",
            "Saligramam Indie Edit & Vocal Hub",
            "earned",
            500,
            "Early Creator Pilot Bonus + 3 Shift Dubbing Completion",
            "INV-EVO-0988",
            "2026-10-28 17:00",
        ),
        (
            "+91 98401 22334",
            "stu-1",
            "Kodambakkam Atmos & Dubbing Lab",
            "earned",
            330,
            "Paid Invoice: Song Mastering & 5.1 Pre-Mix",
            "INV-EVO-0994",
            "2026-11-01 21:15",
        ),
        (
            "+91 98401 22334",
            "stu-2",
            "Vadapalani Chroma DI & Color House",
            "earned",
            140,
            "Paid Invoice: 'Veyil' Indie Music Video — 4K HDR Grade",
            "INV-EVO-1001",
            "2026-11-04 19:45",
        ),
        (
            "+91 98401 22334",
            "stu-1",
            "Kodambakkam Atmos & Dubbing Lab",
            "redeemed",
            -350,
            "Redeemed Cross-Platform Perk: 10% Partner Studio Discount (saved ₹900)",
            "EVO-2026-801",
            "2026-11-05 18:30",
        ),
    ]
    cur.executemany(
        """
        INSERT INTO loyalty_ledger (creator_phone, studio_id, studio_name, transaction_type, points, description, reference_code, created_at)
        VALUES (?,?,?,?,?,?,?,?)
        """,
        ledger,
    )

    tasks = [
        (
            "stu-1",
            "Collect ₹8,748 balance on INV-EVO-1002 (10% Token ₹810 already settled)",
            "payment_due",
            "Due Today, 2:00 PM",
            "Karthik Subbaraj",
            "+91 98401 22334",
            0,
        ),
        (
            "stu-1",
            "Confirm 2:00 PM Dubbing Booth 1 slot (₹180 Token Paid by Nila Creations)",
            "follow_up",
            "10% Token Protected",
            "Ananya Ramesh",
            "+91 98409 77881",
            0,
        ),
    ]
    cur.executemany(
        """
        INSERT INTO studio_tasks (studio_id, title, category, due_label, client_name, client_phone, is_done)
        VALUES (?,?,?,?,?,?,?)
        """,
        tasks,
    )

    reviews = [
        (
            "rev-101",
            "stu-1",
            "bk-101",
            "Lokesh Kanagaraj",
            "Feature Film Director",
            "Theatrical Teaser Atmos Stem Mix",
            5,
            "Zero metro rumble on Stage A and super tight 7.1.4 translation. Booking with the 10% token locked our mix engineer immediately.",
            "2026-11-03",
        ),
        (
            "rev-102",
            "stu-2",
            "bk-103",
            "Karthik Subbaraj",
            "Independent Filmmaker & Showrunner",
            "'Veyil' Indie Music Video — 4K HDR Grade",
            5,
            "Sony HX310 HDR reference and Barco laser projection are spot-on calibrated. Paid the remaining 90% right in Evostudio after final export.",
            "2026-11-04",
        ),
        (
            "rev-103",
            "stu-3",
            None,
            "Sudha Kongara",
            "Writer & Director",
            "OTT Pilot Lead ADR Session",
            5,
            "Fastest plug-and-play ADR booth in Saligramam. Neumann TLM 103 chain was clean and ready 10 minutes before our call time.",
            "2026-11-01",
        ),
        (
            "rev-104",
            "stu-4",
            None,
            "Gautham Vasudev Menon",
            "Director & Producer",
            "Client DCP Preview Screening",
            5,
            "25-seater recliner theatre in Alwarpet feels like a private multiplex screen with reference-grade Christie 4K laser projection.",
            "2026-10-29",
        ),
    ]
    cur.executemany(
        "INSERT INTO studio_reviews VALUES (?,?,?,?,?,?,?,?,?)",
        reviews,
    )


def compute_tier(points):
    if points >= 1000:
        return "Platinum"
    if points >= 500:
        return "Gold"
    return "Silver"


def build_state_payload(date_str=None, role=None, current_user=None):
    if not date_str:
        date_str = datetime.now().strftime("%Y-%m-%d")
    month_prefix = date_str[:7]

    conn = get_db()
    cur = conn.cursor()

    wallet_row = None
    if current_user and current_user.get("role") == "creator":
        norm_p = normalize_phone(current_user.get("phone", ""))
        wallet_row = cur.execute(
            "SELECT * FROM creator_wallet WHERE phone LIKE ? OR phone LIKE ? LIMIT 1",
            (f"%{norm_p}%", f"%{norm_p[-10:]}%"),
        ).fetchone()
    if not wallet_row:
        wallet_row = cur.execute("SELECT * FROM creator_wallet LIMIT 1").fetchone()

    wallet = dict(wallet_row) if wallet_row else {}
    if wallet:
        wallet["saved_studios"] = json.loads(wallet.pop("saved_studios_json", "[]"))
        wallet["projects"] = json.loads(wallet.pop("projects_json", "[]"))

    studios_rows = cur.execute("SELECT * FROM studios ORDER BY is_claimed DESC, rating DESC").fetchall()
    rooms_rows = cur.execute("SELECT * FROM studio_rooms").fetchall()
    room_name_map = {r["id"]: r["name"] for r in rooms_rows}
    next_date_str = (datetime.strptime(date_str, "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%d")
    slots_rows = cur.execute("SELECT * FROM room_slots WHERE slot_date IN (?, ?)", (date_str, next_date_str)).fetchall()
    inactive_user_ids = {
        r["id"]
        for r in cur.execute("SELECT id FROM users WHERE COALESCE(is_active, 1) = 0").fetchall()
    }
    engineers = []
    eng_ids_seen = set()
    for e in cur.execute("SELECT id, studio_id, name, specialty, hourly_or_shift_rate, is_active FROM engineers WHERE is_active = 1").fetchall():
        ed = dict(e)
        eid = ed.get("id") or ""
        if eid.startswith("eng-usr-") and eid[4:] in inactive_user_ids:
            continue
        engineers.append(ed)
        eng_ids_seen.add(eid)
    # Include studio owners who toggled owner_works_as_engineer = 1
    owner_names_by_studio = {}
    for ur in cur.execute(
        "SELECT studio_id, name FROM users WHERE role = 'studio' AND LOWER(COALESCE(staff_role, 'owner')) = 'owner' AND COALESCE(is_active, 1) = 1"
    ).fetchall():
        rsid = resolve_studio_id(ur["studio_id"])
        if rsid and rsid not in owner_names_by_studio:
            owner_names_by_studio[rsid] = ur["name"]
    for st in studios_rows:
        st_dict = dict(st)
        if int(st_dict.get("owner_works_as_engineer") or 0) == 1:
            owner_eng_id = f"eng-owner-{st_dict['id']}"
            if owner_eng_id not in eng_ids_seen:
                o_name = owner_names_by_studio.get(st_dict["id"]) or f"{st_dict['name']} Owner"
                engineers.append(
                    {
                        "id": owner_eng_id,
                        "studio_id": st_dict["id"],
                        "name": f"{o_name} (Owner)",
                        "specialty": "Studio Owner & Engineer",
                        "hourly_or_shift_rate": 0,
                        "is_active": 1,
                    }
                )
                eng_ids_seen.add(owner_eng_id)
    eng_map = {e["id"]: e["name"] for e in engineers}

    daily_booking_counts = {}
    for row in cur.execute(
        "SELECT studio_id, COUNT(*) AS cnt FROM bookings WHERE booking_date = ? AND status NOT IN ('cancelled', 'no_show') GROUP BY studio_id",
        (date_str,),
    ).fetchall():
        daily_booking_counts[row["studio_id"]] = row["cnt"]

    monthly_booking_counts = {}
    for row in cur.execute(
        "SELECT studio_id, COUNT(*) AS cnt FROM bookings WHERE substr(booking_date, 1, 7) = ? AND status NOT IN ('cancelled', 'no_show') GROUP BY studio_id",
        (month_prefix,),
    ).fetchall():
        monthly_booking_counts[row["studio_id"]] = row["cnt"]

    studio_tier_map = {st["id"]: st["subscription_tier"] for st in studios_rows}

    slot_map = {}
    for s in slots_rows:
        if s["slot_date"] == date_str:
            slot_map[f"{s['room_id']}_{s['slot_hour']}"] = dict(s)
        slot_map[f"{s['room_id']}_{s['slot_date']}_{s['slot_hour']}"] = dict(s)

    rooms_by_studio = {}
    for r in rooms_rows:
        rd = dict(r)
        rd["specs"] = json.loads(rd.pop("specs_json"))
        rd["overnight_rate"] = rd.get("overnight_rate") or rd.get("full_day_rate") or (rd["hourly_rate"] * 8)
        st_id = rd["studio_id"]
        is_free = studio_tier_map.get(st_id) == "free"
        daily_cnt = daily_booking_counts.get(st_id, 0)
        monthly_cnt = monthly_booking_counts.get(st_id, 0)
        is_free_capped = is_free and (daily_cnt >= 1 or monthly_cnt >= 10)
        grid = []
        avail_count = 0
        for hr in range(9, 21):
            key = f"{rd['id']}_{hr}"
            existing = slot_map.get(key)
            status = existing["status"] if existing else "available"
            reason = existing["blocked_reason"] if existing else "Open for instant slot booking"
            locked_by_free_cap = False

            if status == "available" and is_free_capped:
                status = "blocked"
                reason = "Slot unavailable for online booking today"
                locked_by_free_cap = True

            if status == "available":
                avail_count += 1
            grid.append(
                {
                    "hour": hr,
                    "label": f"{hr:02d}:00",
                    "display": f"{hr if hr <= 12 else hr - 12}:00 {'AM' if hr < 12 else 'PM'}",
                    "status": status,
                    "reason": reason,
                    "locked_by_free_cap": locked_by_free_cap,
                    "booking_id": existing["booking_id"] if existing else None,
                }
            )
        rd["slot_grid"] = grid
        rd["available_slots_count"] = avail_count

        shifts = []
        for sp in SHIFT_PRESETS:
            sp_id = sp["id"]
            if sp_id in ("morning", "afternoon"):
                price = rd["half_day_rate"]
            elif sp_id == "fullday":
                price = rd["full_day_rate"]
            else:
                price = rd["overnight_rate"]

            available = True
            shift_reason = "Shift available for instant booking"
            if is_free_capped:
                available = False
                shift_reason = "Shift booking unavailable on free tier"
            else:
                for h in sp["day1_hours"]:
                    k1 = f"{rd['id']}_{date_str}_{h}"
                    if k1 in slot_map and slot_map[k1]["status"] in ("booked", "blocked", "hold"):
                        available = False
                        shift_reason = f"Slot {h:02d}:00 on {date_str} already reserved"
                        break
                if available and sp["day2_hours"]:
                    for h in sp["day2_hours"]:
                        k2 = f"{rd['id']}_{next_date_str}_{h}"
                        if k2 in slot_map and slot_map[k2]["status"] in ("booked", "blocked", "hold"):
                            available = False
                            shift_reason = f"Slot {h:02d}:00 on {next_date_str} already reserved"
                            break

            shifts.append(
                {
                    "id": sp["id"],
                    "name": sp["name"],
                    "duration_hours": sp["duration_hours"],
                    "hours": sp["hours"],
                    "rate": price,
                    "rate_formatted": f"₹{price:,}",
                    "available": available,
                    "reason": shift_reason,
                    "spans_next_day": sp["spans_next_day"],
                }
            )
        rd["shifts"] = shifts
        rooms_by_studio.setdefault(rd["studio_id"], []).append(rd)

    studios = []
    studio_gst_map = {}
    for st in studios_rows:
        sd = dict(st)
        studio_gst_map[sd["id"]] = bool(sd["gst_registered"]) if "gst_registered" in sd else True
        sd["gallery"] = json.loads(sd.pop("gallery_json"))
        sd["studio_photos"] = list(sd["gallery"])
        sd["services"] = json.loads(sd.pop("services_json"))
        sd["languages"] = json.loads(sd.pop("languages_json"))
        sd["equipment"] = json.loads(sd.pop("equipment_json"))
        sd["portfolio"] = json.loads(sd.pop("portfolio_json"))
        sd["is_claimed"] = bool(sd["is_claimed"])
        sd["is_verified"] = bool(sd["is_verified"])
        sd["loyalty_partner"] = bool(sd["loyalty_partner"])
        is_free = sd["subscription_tier"] == "free"
        d_cnt = daily_booking_counts.get(sd["id"], 0)
        m_cnt = monthly_booking_counts.get(sd["id"], 0)
        sd["daily_bookings_count"] = d_cnt
        sd["monthly_bookings_count"] = m_cnt
        sd["daily_booking_limit"] = 1 if is_free else None
        sd["daily_max_slot_hours"] = 1 if is_free else None
        sd["monthly_booking_limit"] = 10 if is_free else None
        sd["free_daily_limit_reached"] = is_free and d_cnt >= 1
        sd["free_monthly_limit_reached"] = is_free and m_cnt >= 10
        sd["free_cap_reached"] = sd["free_daily_limit_reached"] or sd["free_monthly_limit_reached"]
        sd["management_tools_enabled"] = not is_free
        sd["daily_reset_label"] = "12:00 AM Midnight"
        sd["pro_monthly_price"] = 1499
        sd["pro_annual_price"] = 14990
        is_owning_or_admin = bool(
            current_user
            and (
                current_user.get("role") == "admin"
                or (current_user.get("role") == "studio" and resolve_studio_id(current_user.get("studio_id")) == sd["id"])
            )
        )
        if is_owning_or_admin:
            sd["has_pro"] = studio_has_pro(sd)
            sd["owner_works_as_engineer"] = bool(int(sd.get("owner_works_as_engineer") or 0))
            sd["cashfree_vendor_status"] = str(sd.get("cashfree_vendor_status") or "not_linked")
            if current_user.get("role") != "admin":
                sd.pop("cashfree_vendor_id", None)
        else:
            sd.pop("plan_tier", None)
            sd.pop("plan_status", None)
            sd.pop("billing_cycle", None)
            sd.pop("trial_ends_at", None)
            sd.pop("plan_expires_at", None)
            sd.pop("has_pro", None)
            sd.pop("owner_works_as_engineer", None)
            sd.pop("cashfree_vendor_id", None)
            sd.pop("cashfree_vendor_status", None)
            sd.pop("bank_account_number", None)
            sd.pop("bank_ifsc", None)
            sd.pop("bank_holder_name", None)
            sd.pop("bank_name", None)
            sd.pop("pan_number", None)
        sd["rooms"] = rooms_by_studio.get(sd["id"], [])
        sd["total_available_slots"] = sum(r["available_slots_count"] for r in sd["rooms"])
        sd["min_hourly_rate"] = min((r["hourly_rate"] for r in sd["rooms"]), default=1000)
        studios.append(sd)

    def _format_hr_12h(hr):
        h = int(hr) % 24
        suffix = "AM" if h < 12 else "PM"
        h12 = 12 if h % 12 == 0 else h % 12
        return f"{h12}:00 {suffix}"

    payments_by_booking = {}
    for pmt in cur.execute("SELECT * FROM booking_payments ORDER BY created_at ASC, id ASC").fetchall():
        pd = dict(pmt)
        payments_by_booking.setdefault(pd["booking_id"], []).append(pd)

    bookings = []
    booking_map = {}
    for b in cur.execute("SELECT * FROM bookings ORDER BY created_at DESC, id DESC").fetchall():
        bd = dict(b)
        slot_hours = json.loads(bd.pop("slot_hours_json"))
        bd["slot_hours"] = slot_hours
        room_name = bd.get("room_name") or room_name_map.get(bd.get("room_id"), "")
        bd["room_name"] = room_name
        est = int(bd.get("estimated_amount", 0))
        adv = int(bd.get("advance_paid", 0))
        token_paid = int(bd.get("token_amount") or 0)
        is_gst_reg = studio_gst_map.get(bd.get("studio_id"), True)
        pmt_rows = payments_by_booking.get(bd["id"], [])
        fin = compute_booking_financials(bd, is_gst_reg, pmt_rows)

        final_subtotal = fin["subtotal_inr"]
        gst_amount = fin["gst_inr"]
        gross_total = fin["gross_inr"]
        is_completed = bd.get("status") == "completed"
        if pmt_rows or bd.get("booking_source") == "direct":
            remaining_balance = 0 if is_completed and bd.get("booking_source") != "direct" else fin["remaining_inr"]
        else:
            remaining_balance = 0 if is_completed else max(0, gross_total - token_paid)

        bd["final_subtotal"] = final_subtotal
        bd["gst_amount"] = gst_amount
        bd["gross_total"] = gross_total
        bd["subtotal_paise"] = fin["subtotal_paise"]
        bd["gst_paise"] = fin["gst_paise"]
        bd["token_paid"] = token_paid
        bd["remaining_balance"] = remaining_balance
        bd["balance_due"] = remaining_balance
        bd["balance_payment_status"] = "paid_full" if remaining_balance == 0 else "balance_pending"
        bd["booking_source"] = bd.get("booking_source") or "marketplace"
        bd["session_status"] = bd.get("session_status") or "scheduled"
        bd["payment_status"] = fin["payment_status"]
        bd["delivery_status"] = bd.get("delivery_status") or "pending"
        bd["advance_payment_method"] = bd.get("advance_payment_method") or ""
        bd["is_credit_booking"] = bool(bd.get("is_credit_booking", 0))
        bd["payment_due_date"] = bd.get("payment_due_date") or ""
        bd["rate_mode"] = bd.get("rate_mode") or "hourly"
        bd["paid_amount"] = fin["paid_inr"]
        bd["paid_amount_paise"] = fin["paid_paise"]
        bd["gross_total_paise"] = fin["gross_paise"]
        bd["remaining_balance_paise"] = fin["remaining_paise"]
        bd["evotrap_locked"] = bool(bd.get("evotrap_locked", 0))
        bd["evotrap_file_count"] = int(bd.get("evotrap_file_count", 0))
        bd["engineer_name"] = eng_map.get(bd.get("engineer_id"))
        session_mode = bd.get("booking_mode") or "hourly"
        shift_label = bd.get("shift_name") or ""
        bd["booking_mode"] = session_mode
        bd["session_mode"] = session_mode
        bd["shift_name"] = bd.get("shift_name")
        bd["shift_label"] = shift_label

        if session_mode == "shift" and shift_label:
            time_part = shift_label
        elif slot_hours:
            if len(slot_hours) == 1:
                time_part = _format_hr_12h(slot_hours[0])
            elif slot_hours == list(range(slot_hours[0], slot_hours[0] + len(slot_hours))):
                time_part = f"{_format_hr_12h(slot_hours[0])} – {_format_hr_12h(slot_hours[-1] + 1)} ({len(slot_hours)}h)"
            else:
                time_part = ", ".join(_format_hr_12h(h) for h in slot_hours)
        else:
            time_part = (bd.get("booking_type") or "Session").replace("_", " ").title()

        bd["slot_summary"] = f"{room_name} · {time_part}" if room_name else time_part

        # Server-side gating: Derive permission strictly from current_user (never trust ?role= query param!)
        can_view_delivery = False
        is_owning_staff = False
        if current_user:
            u_role = current_user.get("role")
            if u_role == "admin":
                can_view_delivery = True
                is_owning_staff = True
            elif u_role == "studio":
                # Studio staff can view delivery info ONLY for their own studio's bookings
                u_sid = resolve_studio_id(current_user.get("studio_id"))
                b_sid = resolve_studio_id(bd.get("studio_id"))
                if u_sid and b_sid and u_sid == b_sid:
                    can_view_delivery = True
                    is_owning_staff = True
            elif u_role == "creator":
                norm_user_p = normalize_phone(current_user.get("phone", ""))
                norm_bk_p = normalize_phone(bd.get("creator_phone", ""))
                if norm_user_p == norm_bk_p or not norm_user_p:
                    if bd["booking_source"] == "direct":
                        can_view_delivery = (bd["delivery_status"] == "released") or (bd.get("status") == "completed")
                    else:
                        # Marketplace invariant: NEVER expose master_url or kdm_key for unpaid marketplace bookings
                        can_view_delivery = (bd.get("status") == "completed") and (fin["payment_status"] == "paid")
        else:
            # Unauthenticated: NEVER trust role query param. Only completed & paid bookings can reveal delivery links.
            if bd.get("status") == "completed" and fin["payment_status"] == "paid":
                can_view_delivery = True

        if not can_view_delivery:
            bd["master_url"] = None
            bd["handoff_voucher"] = None
            bd["kdm_key"] = None
        else:
            bd["kdm_key"] = bd.get("handoff_voucher")

        if is_owning_staff:
            bd["payments"] = pmt_rows
        else:
            bd.pop("booking_notes", None)
            bd.pop("created_by_user_id", None)
            bd.pop("negotiated_amount_paise", None)
            bd.pop("payments", None)

        booking_map[bd["id"]] = bd
        bookings.append(bd)

    is_engineer_staff = bool(
        current_user
        and current_user.get("role") == "studio"
        and (current_user.get("staff_role") or "").strip().lower() == "engineer"
    )
    if is_engineer_staff:
        payouts = []
        route_payouts = []
    else:
        payouts = [dict(p) for p in cur.execute("SELECT * FROM token_payouts ORDER BY created_at DESC").fetchall()]
        route_payouts = [dict(p) for p in cur.execute("SELECT * FROM payouts ORDER BY created_at DESC").fetchall()]
    invoices = []
    for inv_row in cur.execute("SELECT * FROM invoices ORDER BY issued_at DESC").fetchall():
        idict = dict(inv_row)
        linked_bk = booking_map.get(idict.get("booking_id"))
        if linked_bk:
            token_paid = int(linked_bk.get("token_amount") or 0)
        elif idict.get("payment_status") == "paid":
            token_paid = 0
        else:
            token_paid = int(idict.get("advance_paid") or 0)
        gross_total = int(idict.get("total_amount") or 0)
        tds_amt = int(idict.get("tds_amount") or 0)
        net_payable = max(0, gross_total - token_paid - tds_amt)
        idict["token_paid"] = token_paid
        idict["gross_total"] = gross_total
        idict["net_payable"] = net_payable
        idict["balance_paid"] = net_payable if idict.get("payment_status") == "paid" else 0
        invoices.append(idict)
    ledger = [dict(l) for l in cur.execute("SELECT * FROM loyalty_ledger ORDER BY id DESC").fetchall()]
    tasks = [dict(t) for t in cur.execute("SELECT * FROM studio_tasks ORDER BY is_done ASC, id DESC").fetchall()]
    reviews = [dict(r) for r in cur.execute("SELECT * FROM studio_reviews ORDER BY created_at DESC, id DESC").fetchall()]

    conn.close()

    safe_curr_user = None
    if current_user:
        safe_curr_user = {
            "id": current_user["id"],
            "name": current_user["name"],
            "phone": current_user["phone"],
            "role": current_user["role"],
            "studio_id": current_user.get("studio_id"),
            "staff_role": current_user.get("staff_role"),
            "banner_or_company": current_user.get("banner_or_company"),
            "tier": current_user.get("tier"),
            "points": current_user.get("points"),
        }

    return {
        "selected_date": date_str,
        "current_user": safe_curr_user,
        "wallet": wallet,
        "studios": studios,
        "bookings": bookings,
        "engineers": engineers,
        "shift_presets": SHIFT_PRESETS,
        "token_payouts": payouts,
        "payouts": route_payouts,
        "invoices": invoices,
        "loyalty_ledger": ledger,
        "studio_tasks": tasks,
        "studio_reviews": reviews,
        "loyalty_perks_catalog": [
            {
                "id": "perk-buffer-1hr",
                "title": "+1 Bonus Buffer Hour",
                "points_cost": 200,
                "discount_type": "buffer",
                "discount_value": 0,
                "badge": "Popular",
                "description": "Complimentary 1-hour buffer for stem exports, patch setup, or director review at any partner studio.",
            },
            {
                "id": "perk-discount-10",
                "title": "10% Partner Studio Discount",
                "points_cost": 350,
                "discount_type": "percent_10_cap_1000",
                "discount_value": 10,
                "badge": "Savings",
                "description": "Instant 10% reduction (up to ₹1,000) on room charges across any participating Tamil Nadu studio.",
            },
            {
                "id": "perk-priority-hold",
                "title": "Priority Multi-Suite Hold",
                "points_cost": 500,
                "discount_type": "priority_hold",
                "discount_value": 0,
                "badge": "Pro Pass",
                "description": "Priority call-sheet engineer allocation and flexible rescheduling protection.",
            },
        ],
    }


class EvostudioHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=PUBLIC_DIR, **kwargs)

    def log_message(self, format, *args):
        pass

    def _send_cors_headers(self):
        allowed = os.environ.get("ALLOWED_ORIGINS", ALLOWED_ORIGINS).strip()
        if allowed == "*":
            self.send_header("Access-Control-Allow-Origin", "*")
        elif allowed:
            allowed_list = [o.strip() for o in allowed.split(",") if o.strip()]
            origin = self.headers.get("Origin", "") if hasattr(self, "headers") and self.headers else ""
            if origin in allowed_list:
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Vary", "Origin")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, X-Requested-With")

    def do_OPTIONS(self):
        self.send_response(204)
        self._send_cors_headers()
        self.send_header("Access-Control-Max-Age", "86400")
        self.end_headers()

    def _send_json(self, data, status=200, headers=None):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self._send_cors_headers()
        if headers:
            for k, v in headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _send_csv(self, csv_text: str, filename: str, status: int = 200):
        body = ("\ufeff" + csv_text).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/csv; charset=utf-8")
        self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self._send_cors_headers()
        self.end_headers()
        self.wfile.write(body)

    def _read_body(self):
        length = int(self.headers.get("Content-Length", 0))
        if length == 0:
            self.raw_body = b""
            return {}
        self.raw_body = self.rfile.read(length)
        return json.loads(self.raw_body.decode("utf-8"))

    def _read_multipart_photo_body(self):
        """Parse multipart/form-data upload into the same dict shape as JSON upload."""
        import email.parser
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        ct = self.headers.get("Content-Type", "")
        msg_bytes = f"Content-Type: {ct}\r\nMIME-Version: 1.0\r\n\r\n".encode("utf-8") + raw
        msg = email.parser.BytesParser().parsebytes(msg_bytes)
        data = {}
        for part in msg.walk():
            if part.get_content_maintype() == "multipart":
                continue
            disp = part.get("Content-Disposition", "")
            if not disp:
                continue
            field_name = part.get_param("name", header="content-disposition")
            file_name = part.get_filename()
            payload_bytes = part.get_payload(decode=True) or b""
            if file_name:
                data["filename"] = file_name
                data["image_base64"] = base64.b64encode(payload_bytes).decode("ascii")
            elif field_name:
                data[field_name] = payload_bytes.decode("utf-8", errors="replace").strip()
        if "is_cover" in data:
            data["is_cover"] = str(data["is_cover"]).lower() in ("1", "true", "yes")
        return data

    def get_current_user(self) -> Optional[Dict]:
        auth_header = ""
        cookie_header = ""
        if hasattr(self, "headers") and self.headers:
            auth_header = self.headers.get("Authorization", "")
            cookie_header = self.headers.get("Cookie", "")

        token = None
        if auth_header and auth_header.startswith("Bearer "):
            token = auth_header[7:].strip()
        elif cookie_header:
            cookies = http.cookies.SimpleCookie()
            try:
                cookies.load(cookie_header)
                if "evostudio_session" in cookies:
                    token = cookies["evostudio_session"].value
            except Exception:
                pass

        if not token:
            return None

        payload = verify_session_token(token)
        if not payload:
            return None

        conn = get_db()
        cur = conn.cursor()
        row = cur.execute("SELECT * FROM users WHERE id = ?", (payload["uid"],)).fetchone()
        conn.close()
        if not row:
            return None
        user_dict = dict(row)
        if user_dict.get("is_active") is not None and int(user_dict.get("is_active")) == 0:
            return None
        return user_dict

    def _get_client_ip(self) -> str:
        if hasattr(self, "headers") and self.headers:
            xff = str(self.headers.get("X-Forwarded-For") or "").strip()
            if xff:
                return xff.split(",")[0].strip() or "127.0.0.1"
        addr = getattr(self, "client_address", None)
        if isinstance(addr, (tuple, list)) and len(addr) >= 1 and addr[0]:
            return str(addr[0])
        return "127.0.0.1"

    def _send_rate_limited(self, retry_after: int, message: str):
        self._send_json(
            {"ok": False, "error": message, "retry_after_seconds": int(retry_after)},
            429,
            headers={"Retry-After": str(int(retry_after))},
        )

    def handle_auth_login(self, p):
        phone_raw = p.get("phone", "")
        pin = str(p.get("pin", "")).strip()
        expected_role = p.get("expected_role")

        if not phone_raw or not pin:
            self._send_json({"ok": False, "error": "Phone number and PIN are required."}, 400)
            return

        if not is_valid_login_pin(pin):
            self._send_json({"ok": False, "error": "PIN must be 4 to 6 numeric digits."}, 400)
            return

        phone_norm = normalize_phone(phone_raw)
        rl_key = (phone_norm, self._get_client_ip())
        if not is_rate_limit_disabled():
            blocked, retry_after = AUTH_RATE_LIMITER.check(
                rl_key, AUTH_RATE_LIMIT_MAX_FAILS, AUTH_RATE_LIMIT_WINDOW_SEC
            )
            if blocked:
                self._send_rate_limited(
                    retry_after,
                    "Too many failed PIN attempts. Please wait 15 minutes and try again.",
                )
                return

        conn = get_db()
        cur = conn.cursor()
        user_row = cur.execute(
            "SELECT * FROM users WHERE phone = ? OR phone = ?",
            (phone_norm, f"+91 {phone_norm[:5]} {phone_norm[5:]}"),
        ).fetchone()
        conn.close()

        if not user_row:
            if not is_rate_limit_disabled():
                AUTH_RATE_LIMITER.record(rl_key, AUTH_RATE_LIMIT_WINDOW_SEC)
            self._send_json({"ok": False, "error": "Invalid mobile number or PIN. Please check your credentials."}, 401)
            return

        user = dict(user_row)
        if not verify_pin(pin, user["pin_hash"]):
            if not is_rate_limit_disabled():
                AUTH_RATE_LIMITER.record(rl_key, AUTH_RATE_LIMIT_WINDOW_SEC)
            self._send_json({"ok": False, "error": "Invalid mobile number or PIN. Please check your credentials."}, 401)
            return

        if user.get("is_active") is not None and int(user.get("is_active")) == 0:
            self._send_json({"ok": False, "error": "This account has been deactivated. Please contact your Studio Owner."}, 403)
            return

        if expected_role and user["role"] != expected_role:
            self._send_json(
                {
                    "ok": False,
                    "error": f"Role mismatch: Account is registered as '{user['role']}', not '{expected_role}'.",
                },
                403,
            )
            return

        # Reset failure counter immediately on successful login
        AUTH_RATE_LIMITER.reset(rl_key)

        token = create_session_token(
            user["id"],
            user["role"],
            user.get("studio_id"),
            user.get("staff_role"),
        )
        safe_user = {
            "id": user["id"],
            "name": user["name"],
            "phone": user["phone"],
            "role": user["role"],
            "studio_id": user.get("studio_id"),
            "staff_role": user.get("staff_role"),
            "banner_or_company": user.get("banner_or_company"),
            "tier": user.get("tier"),
            "points": user.get("points"),
        }
        cookie_val = build_session_cookie(token)
        self._send_json({"ok": True, "token": token, "user": safe_user}, 200, headers={"Set-Cookie": cookie_val})

    def handle_auth_register(self, p):
        if not is_rate_limit_disabled():
            reg_key = ("register", self._get_client_ip())
            blocked, retry_after = LIGHT_RATE_LIMITER.check(
                reg_key, LIGHT_RATE_LIMIT_MAX_REQS, LIGHT_RATE_LIMIT_WINDOW_SEC
            )
            if blocked:
                self._send_rate_limited(
                    retry_after,
                    "Too many registration attempts. Please wait 15 minutes and try again.",
                )
                return
            LIGHT_RATE_LIMITER.record(reg_key, LIGHT_RATE_LIMIT_WINDOW_SEC)

        name = p.get("name", "").strip()
        phone_raw = p.get("phone", "")
        pin = str(p.get("pin", "")).strip()
        role = p.get("role", "creator").strip().lower()

        if not name or not phone_raw or not pin:
            self._send_json({"ok": False, "error": "Name, mobile number, and 6-digit PIN are required."}, 400)
            return

        if not is_valid_new_pin(pin):
            self._send_json({"ok": False, "error": "PIN must be exactly 6 numeric digits."}, 400)
            return

        if role not in ("creator", "studio"):
            self._send_json({"ok": False, "error": "Invalid role. Must be 'creator' or 'studio'."}, 400)
            return

        phone_norm = normalize_phone(phone_raw)
        if len(phone_norm) < 10:
            self._send_json({"ok": False, "error": "Valid 10-digit mobile number required."}, 400)
            return

        # Pre-validate studio rate & structured bank fields before opening DB transaction
        raw_rate = p.get("base_hourly_rate", p.get("hourly_rate", 1500))
        if raw_rate in (None, ""):
            raw_rate = 0
        try:
            studio_rate = int(float(raw_rate))
        except (ValueError, TypeError):
            self._send_json({"ok": False, "error": "Base hourly rate must be a valid number (0 or greater)."}, 400)
            return
        if studio_rate < 0:
            self._send_json({"ok": False, "error": "Base hourly rate must be 0 or greater."}, 400)
            return

        conn = get_db()
        cur = conn.cursor()
        existing = cur.execute("SELECT id FROM users WHERE phone = ?", (phone_norm,)).fetchone()
        if existing:
            conn.close()
            self._send_json({"ok": False, "error": "An account with this mobile number already exists."}, 400)
            return

        pin_hashed = hash_pin(pin)
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        user_id = f"usr-{secrets.token_hex(4)}"

        studio_id = None
        staff_role = None
        banner = p.get("banner_or_company") or p.get("studio_name") or ("Independent Creator" if role == "creator" else "Studio Partner")

        if role == "creator":
            cur.execute(
                """
                INSERT INTO users (id, name, phone, pin_hash, role, studio_id, staff_role, banner_or_company, tier, points, created_at)
                VALUES (?, ?, ?, ?, 'creator', NULL, NULL, ?, 'Silver', 250, ?)
                """,
                (user_id, name, phone_norm, pin_hashed, banner, now_str),
            )
            cur.execute(
                """
                INSERT INTO creator_wallet (
                    phone, full_name, role_title, company_or_channel, bio, city,
                    imdb_url, showreel_url, avatar_url, saved_studios_json, projects_json,
                    loyalty_points, loyalty_tier
                ) VALUES (?, ?, 'Creator', ?, '', 'Chennai, Tamil Nadu', '', '', '', '[]', '[]', 250, 'Silver')
                ON CONFLICT (phone) DO NOTHING
                """,
                (f"+91 {phone_norm[:5]} {phone_norm[5:]}", name, banner),
            )
        elif role == "studio":
            staff_role = "owner"
            studio_name = (p.get("studio_name") or name).strip()
            studio_id = f"stu-{secrets.token_hex(3)}"
            base_slug = re.sub(r"[^a-z0-9]+", "-", studio_name.lower()).strip("-") or studio_id
            slug = base_slug
            if cur.execute("SELECT id FROM studios WHERE slug = ?", (slug,)).fetchone():
                slug = f"{base_slug}-{secrets.token_hex(2)}"
            locality = str(p.get("locality") or "Kodambakkam").strip() or "Kodambakkam"
            service = str(p.get("primary_service") or "Dubbing").strip() or "Dubbing"
            rate = studio_rate
            bank_holder_name = str(p.get("bank_holder_name") or "").strip()
            bank_name = str(p.get("bank_name") or "").strip()
            bank_account_number = re.sub(r"\s+", "", str(p.get("bank_account_number") or "").strip())
            bank_ifsc = str(p.get("bank_ifsc") or "").strip().upper()
            upi_id = str(p.get("upi_id") or "").strip()
            legacy_bank = p.get("bank_account_label") or p.get("bank_details") or ""
            bank = format_bank_details_label(
                bank_holder_name,
                bank_name,
                bank_account_number,
                bank_ifsc,
                fallback_label=legacy_bank or "Bank details pending",
            )
            cover_photo = str(p.get("cover_photo") or p.get("cover_image_url") or "").strip()
            gallery_init = json.dumps([cover_photo]) if cover_photo else "[]"
            address_init = str(p.get("address") or "").strip()
            formatted_phone = f"+91 {phone_norm[:5]} {phone_norm[5:]}"
            cur.execute(
                """
                INSERT INTO studios (
                    id, name, slug, city, locality, address, tagline, description,
                    cover_photo, gallery_json, services_json, languages_json,
                    equipment_json, portfolio_json, budget_band, whatsapp_number,
                    contact_phone, gstin, bank_account_label,
                    bank_holder_name, bank_name, bank_account_number, bank_ifsc, upi_id,
                    is_claimed, is_verified, loyalty_partner, subscription_tier,
                    rating, review_count, open_hour, close_hour, gst_registered
                ) VALUES (
                    ?, ?, ?, 'Chennai', ?, ?, '', '',
                    ?, ?, ?, '["Tamil", "English"]',
                    '[]', '[]', 'Mid-Tier (₹₹)', ?,
                    ?, '', ?,
                    ?, ?, ?, ?, ?,
                    1, 1, 1, 'free',
                    0.0, 0, 9, 21, 0
                )
                """,
                (
                    studio_id,
                    studio_name,
                    slug,
                    locality,
                    address_init,
                    cover_photo,
                    gallery_init,
                    json.dumps([service]),
                    phone_norm,
                    formatted_phone,
                    bank,
                    bank_holder_name,
                    bank_name,
                    bank_account_number,
                    bank_ifsc,
                    upi_id,
                ),
            )
            room_id = f"rm-{secrets.token_hex(3)}"
            cur.execute(
                """
                INSERT INTO studio_rooms (id, studio_id, name, category, capacity, hourly_rate, half_day_rate, full_day_rate, overnight_rate, photo_url, specs_json, description)
                VALUES (?, ?, 'Studio Main Suite', ?, 6, ?, ?, ?, ?, ?, '["Professional Monitoring", "Acoustically Treated"]', '')
                """,
                (room_id, studio_id, service, rate, rate * 4, rate * 8, rate * 9, cover_photo),
            )
            cur.execute(
                """
                INSERT INTO users (id, name, phone, pin_hash, role, studio_id, staff_role, banner_or_company, tier, points, created_at)
                VALUES (?, ?, ?, ?, 'studio', ?, 'owner', ?, 'free', 0, ?)
                """,
                (user_id, name, phone_norm, pin_hashed, studio_id, studio_name, now_str),
            )

        conn.commit()
        conn.close()

        token = create_session_token(user_id, role, studio_id, staff_role)
        safe_user = {
            "id": user_id,
            "name": name,
            "phone": phone_norm,
            "role": role,
            "studio_id": studio_id,
            "staff_role": staff_role,
            "banner_or_company": banner,
            "tier": "Silver" if role == "creator" else "free",
            "points": 250 if role == "creator" else 0,
        }
        cookie_val = build_session_cookie(token)
        self._send_json({"ok": True, "token": token, "user": safe_user}, 200, headers={"Set-Cookie": cookie_val})

    def handle_auth_logout(self):
        cookie_val = build_session_cookie("", max_age=0)
        self._send_json({"ok": True, "message": "Signed out successfully"}, 200, headers={"Set-Cookie": cookie_val})

    def handle_auth_me(self):
        user = self.get_current_user()
        if not user:
            self._send_json({"ok": True, "authenticated": False, "user": None}, 200)
            return
        safe_user = {
            "id": user["id"],
            "name": user["name"],
            "phone": user["phone"],
            "role": user["role"],
            "studio_id": user.get("studio_id"),
            "staff_role": user.get("staff_role"),
            "banner_or_company": user.get("banner_or_company"),
            "tier": user.get("tier"),
            "points": user.get("points"),
        }
        self._send_json({"ok": True, "authenticated": True, "user": safe_user}, 200)

    def _log_unhandled_error(self, method: str, exc: Exception) -> str:
        """Emit a single-line structured JSON error log to stderr and return a trace request_id."""
        request_id = f"req-{secrets.token_hex(4)}"
        raw_path = getattr(self, "path", "") or ""
        parsed_path = urllib.parse.urlparse(raw_path).path
        log_entry = {
            "level": "error",
            "request_id": request_id,
            "method": method,
            "path": parsed_path,
            "error": str(exc),
        }
        print(json.dumps(log_entry), file=sys.stderr, flush=True)
        traceback.print_exc(file=sys.stderr)
        return request_id

    def handle_health(self):
        db_ok = True
        try:
            conn = get_db()
            conn.execute("SELECT 1").fetchone()
            conn.close()
        except Exception:
            db_ok = False
        status = 200 if db_ok else 503
        self._send_json(
            {
                "ok": db_ok,
                "service": "evostudio",
                "db": "connected" if db_ok else "disconnected",
                "backend": DB_BACKEND,
                "env": EVOSTUDIO_ENV,
                "storage": "supabase" if supabase_storage_enabled() else "local",
            },
            status,
        )

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.send_header("Permissions-Policy", "camera=(self), geolocation=(self), microphone=()")
        if is_production_env():
            self.send_header("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        parsed = urllib.parse.urlparse(getattr(self, "path", "") or "")
        path_lower = parsed.path.lower()
        if path_lower in ("", "/") or path_lower.endswith((".html", ".js", ".css")):
            self.send_header("Cache-Control", "no-cache, must-revalidate")
        super().end_headers()

    def do_GET(self):
        try:
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path == "/api/health":
                self.handle_health()
                return
            if parsed.path == "/api/auth/me":
                self.handle_auth_me()
                return
            if parsed.path == "/api/state":
                qs = urllib.parse.parse_qs(parsed.query)
                date_str = qs.get("date", [datetime.now().strftime("%Y-%m-%d")])[0]
                user = self.get_current_user()
                self._send_json(build_state_payload(date_str, current_user=user))
                return
            if parsed.path == "/api/evotrap/bookings":
                self.handle_evotrap_bookings()
                return
            if parsed.path == "/api/evotrap/booking-info":
                self.handle_evotrap_booking_info(parsed)
                return
            if parsed.path == "/api/evotrap/pick-folder":
                self.handle_evotrap_pick_folder()
                return
            if parsed.path == "/api/studio/pending-payments":
                self.handle_studio_pending_payments(parsed)
                return
            if parsed.path == "/api/studio/customers":
                self.handle_studio_customers(parsed)
                return
            if parsed.path == "/api/studio/customer-detail":
                self.handle_studio_customer_detail(parsed)
                return
            if parsed.path == "/api/studio/quotations":
                self.handle_studio_quotations(parsed)
                return
            if parsed.path == "/api/studio/reports":
                self.handle_studio_reports(parsed)
                return
            if parsed.path == "/api/studio/exports/csv":
                self.handle_studio_exports_csv(parsed)
                return
            if parsed.path == "/api/studio/subscription":
                self.handle_studio_subscription(parsed)
                return
            if parsed.path == "/api/studio/team":
                self.handle_studio_team(parsed)
                return
            if parsed.path == "/api/public/pay-info":
                self.handle_public_pay_info(parsed)
                return
            if parsed.path == "/api/support/my-tickets":
                self.handle_support_my_tickets()
                return
            if parsed.path == "/api/admin/support-tickets":
                self.handle_admin_support_tickets()
                return
            return super().do_GET()
        except Exception as exc:
            request_id = self._log_unhandled_error("GET", exc)
            try:
                self._send_json({"ok": False, "error": str(exc), "request_id": request_id}, 500)
            except Exception:
                pass

    def do_POST(self):
        try:
            parsed = urllib.parse.urlparse(self.path)
            content_type = (self.headers.get("Content-Type") or "").lower()
            if parsed.path == "/api/studios/upload-photo" and "multipart/form-data" in content_type:
                payload = self._read_multipart_photo_body()
            else:
                try:
                    payload = self._read_body()
                except Exception as e:
                    self._send_json({"ok": False, "error": f"Invalid JSON: {e}"}, 400)
                    return

            if parsed.path == "/api/auth/login":
                self.handle_auth_login(payload)
            elif parsed.path == "/api/auth/register":
                self.handle_auth_register(payload)
            elif parsed.path == "/api/auth/logout":
                self.handle_auth_logout()
            elif parsed.path == "/api/studios/update-tax-profile":
                self.handle_update_tax_profile(payload)
            elif parsed.path == "/api/studios/update-profile":
                self.handle_update_studio_profile(payload)
            elif parsed.path == "/api/studios/rooms/upsert":
                self.handle_upsert_studio_room(payload)
            elif parsed.path == "/api/payments/create-order":
                self.handle_payments_create_order(payload)
            elif parsed.path == "/api/payments/verify-order":
                self.handle_payments_verify_order(payload)
            elif parsed.path == "/api/payments/webhook":
                self.handle_payments_webhook(payload)
            elif parsed.path == "/api/slots/toggle-block":
                self.handle_toggle_block(payload)
            elif parsed.path == "/api/bookings/create":
                self.handle_create_booking(payload)
            elif parsed.path == "/api/bookings/create-direct":
                self.handle_create_direct_booking(payload)
            elif parsed.path == "/api/bookings/update-tracking":
                self.handle_update_booking_tracking(payload)
            elif parsed.path == "/api/bookings/record-reminder":
                self.handle_record_payment_reminder(payload)
            elif parsed.path == "/api/studio/customers/update":
                self.handle_studio_customers_update(payload)
            elif parsed.path == "/api/studio/quotations/create":
                self.handle_studio_quotations_create(payload)
            elif parsed.path == "/api/studio/quotations/update-status":
                self.handle_studio_quotations_update_status(payload)
            elif parsed.path == "/api/studio/subscription/start-trial":
                self.handle_studio_subscription_start_trial(payload)
            elif parsed.path == "/api/studio/subscription/create-order":
                self.handle_studio_subscription_create_order(payload)
            elif parsed.path == "/api/studio/team/add":
                self.handle_studio_team_add(payload)
            elif parsed.path == "/api/studio/team/update":
                self.handle_studio_team_update(payload)
            elif parsed.path == "/api/studio/team/toggle-owner-engineer":
                self.handle_studio_team_toggle_owner_engineer(payload)
            elif parsed.path == "/api/admin/studios/set-plan":
                self.handle_admin_set_plan(payload)
            elif parsed.path == "/api/admin/studios/set-cashfree-vendor":
                self.handle_admin_set_cashfree_vendor(payload)
            elif parsed.path == "/api/admin/studios/sync-cashfree-vendor":
                self.handle_admin_sync_cashfree_vendor(payload)
            elif parsed.path == "/api/admin/studios/delete":
                self.handle_admin_delete_studio(payload)
            elif parsed.path == "/api/account/delete":
                self.handle_account_delete(payload)
            elif parsed.path == "/api/support/tickets/create":
                self.handle_support_create_ticket(payload)
            elif parsed.path == "/api/admin/support-tickets/update":
                self.handle_admin_update_support_ticket(payload)
            elif parsed.path == "/api/public/create-pay-order":
                self.handle_public_create_pay_order(payload)
            elif parsed.path == "/api/cart/checkout":
                self.handle_cart_checkout(payload)
            elif parsed.path == "/api/bookings/status":
                self.handle_booking_status(payload)
            elif parsed.path == "/api/bookings/dispute":
                self.handle_booking_dispute(payload)
            elif parsed.path == "/api/bookings/check-in":
                self.handle_check_in(payload)
            elif parsed.path == "/api/bookings/configure-delivery":
                self.handle_configure_delivery(payload)
            elif parsed.path == "/api/bookings/pay-balance":
                self.handle_pay_booking_balance(payload)
            elif parsed.path == "/api/payouts/settle":
                self.handle_settle_payout(payload)
            elif parsed.path == "/api/payouts/settle-all":
                self.handle_settle_all_payouts(payload)
            elif parsed.path == "/api/invoices/create":
                self.handle_create_invoice(payload)
            elif parsed.path == "/api/invoices/mark-paid":
                self.handle_mark_invoice_paid(payload)
            elif parsed.path == "/api/studios/claim-or-create":
                self.handle_claim_or_create_studio(payload)
            elif parsed.path == "/api/studios/add-photo":
                self.handle_add_studio_photo(payload)
            elif parsed.path == "/api/studios/upload-photo":
                self.handle_upload_studio_photo(payload)
            elif parsed.path == "/api/studios/upgrade-tier":
                self.handle_upgrade_tier(payload)
            elif parsed.path == "/api/studios/rate":
                self.handle_rate_studio(payload)
            elif parsed.path == "/api/admin/toggle-verify":
                self.handle_admin_toggle_verify(payload)
            elif parsed.path == "/api/creator/update-profile":
                self.handle_update_creator_profile(payload)
            elif parsed.path == "/api/creator/toggle-save":
                self.handle_toggle_save_studio(payload)
            elif parsed.path == "/api/creator/add-project":
                self.handle_add_creator_project(payload)
            elif parsed.path == "/api/tasks/create":
                self.handle_create_task(payload)
            elif parsed.path == "/api/tasks/toggle":
                self.handle_toggle_task(payload)
            elif parsed.path == "/api/evotrap/register-lock":
                self.handle_evotrap_register_lock(payload)
            elif parsed.path == "/api/evotrap/lock-folder":
                self.handle_evotrap_lock_folder(payload)
            elif parsed.path == "/api/evotrap/unlock-folder":
                self.handle_evotrap_unlock_folder(payload)
            elif parsed.path == "/api/evotrap/inspect-folder":
                self.handle_evotrap_inspect_folder(payload)
            else:
                self._send_json({"ok": False, "error": f"Unknown POST endpoint: {parsed.path}"}, 404)
        except Exception as exc:
            request_id = self._log_unhandled_error("POST", exc)
            try:
                self._send_json({"ok": False, "error": str(exc), "request_id": request_id}, 500)
            except Exception:
                pass
            self._send_json({"error": "Endpoint not found"}, 404)

    def handle_update_tax_profile(self, p):
        user = self.get_current_user()
        if not user:
            self._send_json({"ok": False, "error": "Authentication required"}, 401)
            return

        studio_id = p.get("studio_id")
        if not studio_id:
            self._send_json({"ok": False, "error": "studio_id is required"}, 400)
            return

        studio_id = resolve_studio_id(studio_id)
        u_sid = resolve_studio_id(user.get("studio_id"))

        is_admin = (user["role"] == "admin")
        is_owner = (user["role"] == "studio" and user.get("staff_role") == "owner" and u_sid == studio_id)

        if not (is_admin or is_owner):
            self._send_json(
                {
                    "ok": False,
                    "error": "Forbidden: Only the Studio Owner or Platform Admin can update GST and tax profile.",
                },
                403,
            )
            return

        gst_registered = 1 if p.get("gst_registered") in (1, "1", True) else 0
        gstin = str(p.get("gstin", "")).strip().upper()

        if gst_registered and not gstin:
            self._send_json({"ok": False, "error": "A valid 15-character GSTIN is required when GST registration is enabled."}, 400)
            return

        conn = get_db()
        cur = conn.cursor()
        existing_row = cur.execute("SELECT * FROM studios WHERE id = ?", (studio_id,)).fetchone()
        existing = dict(existing_row) if existing_row else {}

        raw_partner_type = p.get("partner_type")
        if raw_partner_type is not None and str(raw_partner_type).strip() != "":
            partner_type = str(raw_partner_type).strip().lower()
            if partner_type not in ("studio", "solo"):
                conn.close()
                self._send_json({"ok": False, "error": "partner_type must be 'studio' or 'solo'."}, 400)
                return
        else:
            partner_type = (existing.get("partner_type") or "studio").strip().lower()

        if "upi_id" in p and p.get("upi_id") is not None:
            upi_id = str(p.get("upi_id") or "").strip()
        else:
            upi_id = str(existing.get("upi_id") or "").strip()

        if "allow_remote_sessions" in p and p.get("allow_remote_sessions") is not None:
            allow_remote_sessions = 1 if p.get("allow_remote_sessions") in (1, "1", True) else 0
        else:
            allow_remote_sessions = int(existing.get("allow_remote_sessions") or 0)

        if "pan_number" in p and p.get("pan_number") is not None:
            pan_number = str(p.get("pan_number") or "").strip().upper()
            if pan_number and not is_valid_pan(pan_number):
                conn.close()
                self._send_json({"ok": False, "error": "PAN must be a valid 10-character alphanumeric PAN (e.g., ABCDE1234F)."}, 400)
                return
        else:
            pan_number = str(existing.get("pan_number") or "").strip().upper()

        cur.execute(
            "UPDATE studios SET gst_registered = ?, gstin = ?, partner_type = ?, upi_id = ?, allow_remote_sessions = ?, pan_number = ? WHERE id = ?",
            (gst_registered, gstin, partner_type, upi_id, allow_remote_sessions, pan_number, studio_id),
        )
        conn.commit()
        updated_studio = dict(cur.execute("SELECT * FROM studios WHERE id = ?", (studio_id,)).fetchone())
        conn.close()

        selected_date = p.get("selected_date")
        state = build_state_payload(selected_date, current_user=user)
        state["updated_studio"] = updated_studio
        self._send_json({"ok": True, "studio": updated_studio, "state": state}, 200)

    def _require_studio_owner_or_admin(self, studio_id):
        """Return (user, resolved_studio_id) or send 401/403 and return (None, None)."""
        user = self.get_current_user()
        if not user:
            self._send_json({"ok": False, "error": "Authentication required"}, 401)
            return None, None
        resolved = resolve_studio_id(studio_id or user.get("studio_id"))
        if not resolved:
            self._send_json({"ok": False, "error": "studio_id is required"}, 400)
            return None, None
        u_sid = resolve_studio_id(user.get("studio_id"))
        is_admin = (user.get("role") == "admin")
        is_owner = (user.get("role") == "studio" and user.get("staff_role") == "owner" and u_sid == resolved)
        if not (is_admin or is_owner):
            self._send_json(
                {
                    "ok": False,
                    "error": "Forbidden: Only the Studio Owner or Platform Admin can update studio profile and rooms.",
                },
                403,
            )
            return None, None
        return user, resolved

    def _upsert_room_in_tx(self, cur, studio_id, rm, fallback_photo=""):
        rm_id = str(rm.get("id") or "").strip()
        name = str(rm.get("name") or "Studio Suite").strip() or "Studio Suite"
        category = str(rm.get("category") or "Dubbing").strip() or "Dubbing"
        try:
            capacity = max(1, int(float(rm.get("capacity") or 6)))
        except (ValueError, TypeError):
            capacity = 6
        try:
            hourly = max(0, int(float(rm.get("hourly_rate") if rm.get("hourly_rate") not in (None, "") else 0)))
        except (ValueError, TypeError):
            hourly = 0
        raw_half = rm.get("half_day_rate", rm.get("shift_4h_rate"))
        raw_full = rm.get("full_day_rate", rm.get("shift_8h_rate"))
        raw_over = rm.get("overnight_rate")
        try:
            half_day = max(0, int(float(raw_half))) if raw_half not in (None, "") else hourly * 4
        except (ValueError, TypeError):
            half_day = hourly * 4
        try:
            full_day = max(0, int(float(raw_full))) if raw_full not in (None, "") else hourly * 8
        except (ValueError, TypeError):
            full_day = hourly * 8
        try:
            overnight = max(0, int(float(raw_over))) if raw_over not in (None, "") else hourly * 9
        except (ValueError, TypeError):
            overnight = hourly * 9
        description = str(rm.get("description") or "").strip()
        photo_url = str(rm.get("photo_url") or fallback_photo or "").strip()
        specs_raw = rm.get("specs")
        if isinstance(specs_raw, list):
            specs_list = [str(s).strip() for s in specs_raw if str(s).strip()]
        elif isinstance(specs_raw, str):
            specs_list = [s.strip() for s in specs_raw.split(",") if s.strip()]
        else:
            specs_list = None

        existing_rm = None
        if rm_id:
            existing_rm = cur.execute(
                "SELECT * FROM studio_rooms WHERE id = ? AND studio_id = ?",
                (rm_id, studio_id),
            ).fetchone()
        if existing_rm:
            ex = dict(existing_rm)
            final_specs = json.dumps(specs_list) if specs_list is not None else ex.get("specs_json", "[]")
            final_photo = photo_url if "photo_url" in rm else (ex.get("photo_url") or "")
            final_desc = description if "description" in rm else (ex.get("description") or "")
            cur.execute(
                """
                UPDATE studio_rooms
                SET name = ?, category = ?, capacity = ?, hourly_rate = ?,
                    half_day_rate = ?, full_day_rate = ?, overnight_rate = ?,
                    photo_url = ?, specs_json = ?, description = ?
                WHERE id = ? AND studio_id = ?
                """,
                (
                    name, category, capacity, hourly,
                    half_day, full_day, overnight,
                    final_photo, final_specs, final_desc,
                    rm_id, studio_id,
                ),
            )
            return rm_id
        new_id = rm_id or f"rm-{secrets.token_hex(3)}"
        final_specs = json.dumps(specs_list if specs_list is not None else ["Professional Monitoring", "Acoustically Treated"])
        cur.execute(
            """
            INSERT INTO studio_rooms (
                id, studio_id, name, category, capacity,
                hourly_rate, half_day_rate, full_day_rate, overnight_rate,
                photo_url, specs_json, description
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                new_id, studio_id, name, category, capacity,
                hourly, half_day, full_day, overnight,
                photo_url, final_specs, description,
            ),
        )
        return new_id

    def handle_update_studio_profile(self, p):
        """Owner/Admin endpoint to edit studio profile, address, hours, photos, and rooms/rates."""
        user, studio_id = self._require_studio_owner_or_admin(p.get("studio_id"))
        if not user:
            return

        conn = get_db()
        cur = conn.cursor()
        row = cur.execute("SELECT * FROM studios WHERE id = ?", (studio_id,)).fetchone()
        if not row:
            conn.close()
            self._send_json({"ok": False, "error": "Studio not found"}, 404)
            return
        ex = dict(row)

        name = str(p["name"]).strip() if "name" in p and p.get("name") is not None else ex["name"]
        if not name:
            name = ex["name"]
        locality = str(p["locality"]).strip() if "locality" in p and p.get("locality") is not None else ex["locality"]
        address = str(p["address"]).strip() if "address" in p and p.get("address") is not None else ex["address"]
        tagline = str(p["tagline"]).strip() if "tagline" in p and p.get("tagline") is not None else ex["tagline"]
        description = str(p["description"]).strip() if "description" in p and p.get("description") is not None else ex["description"]

        def _normalize_list_field(key, existing_json):
            if key not in p or p.get(key) is None:
                return existing_json
            val = p.get(key)
            if isinstance(val, list):
                items = [str(x).strip() for x in val if str(x).strip()]
            elif isinstance(val, str):
                items = [x.strip() for x in val.split(",") if x.strip()]
            else:
                return existing_json
            return json.dumps(items)

        equipment_json = _normalize_list_field("equipment", ex.get("equipment_json", "[]"))
        services_json = _normalize_list_field("services", ex.get("services_json", "[]"))

        open_hour = int(ex.get("open_hour") if ex.get("open_hour") is not None else 9)
        close_hour = int(ex.get("close_hour") if ex.get("close_hour") is not None else 21)
        if "open_hour" in p and p.get("open_hour") not in (None, ""):
            try:
                open_hour = max(0, min(23, int(p.get("open_hour"))))
            except (ValueError, TypeError):
                pass
        if "close_hour" in p and p.get("close_hour") not in (None, ""):
            try:
                close_hour = max(1, min(24, int(p.get("close_hour"))))
            except (ValueError, TypeError):
                pass
        if close_hour <= open_hour:
            conn.close()
            self._send_json({"ok": False, "error": "Close hour must be later than open hour."}, 400)
            return

        cover_photo = str(p["cover_photo"]).strip() if "cover_photo" in p and p.get("cover_photo") is not None else (ex.get("cover_photo") or "")
        gallery_json = ex.get("gallery_json") or "[]"
        if "gallery" in p and isinstance(p.get("gallery"), list):
            gal_list = [str(u).strip() for u in p.get("gallery") if str(u).strip()]
            gallery_json = json.dumps(gal_list)
            if cover_photo and cover_photo not in gal_list and "cover_photo" not in p:
                cover_photo = gal_list[0] if gal_list else ""

        latitude = ex.get("latitude")
        longitude = ex.get("longitude")
        if "latitude" in p or "longitude" in p:
            raw_lat = p.get("latitude")
            raw_lng = p.get("longitude")
            if raw_lat in (None, "") and raw_lng in (None, ""):
                latitude = None
                longitude = None
            else:
                parsed_lat = parse_optional_coord(raw_lat, -90.0, 90.0)
                parsed_lng = parse_optional_coord(raw_lng, -180.0, 180.0)
                if parsed_lat is None or parsed_lng is None:
                    conn.close()
                    self._send_json({"ok": False, "error": "Invalid latitude or longitude coordinates."}, 400)
                    return
                latitude = parsed_lat
                longitude = parsed_lng

        pan_number = str(ex.get("pan_number") or "").strip().upper()
        if "pan_number" in p and p.get("pan_number") is not None:
            pan_number = str(p.get("pan_number") or "").strip().upper()
            if pan_number and not is_valid_pan(pan_number):
                conn.close()
                self._send_json({"ok": False, "error": "PAN must be a valid 10-character alphanumeric PAN (e.g., ABCDE1234F)."}, 400)
                return

        cur.execute(
            """
            UPDATE studios
            SET name = ?, locality = ?, address = ?, tagline = ?, description = ?,
                equipment_json = ?, services_json = ?, open_hour = ?, close_hour = ?,
                cover_photo = ?, gallery_json = ?, latitude = ?, longitude = ?, pan_number = ?
            WHERE id = ?
            """,
            (
                name, locality, address, tagline, description,
                equipment_json, services_json, open_hour, close_hour,
                cover_photo, gallery_json, latitude, longitude, pan_number, studio_id,
            ),
        )

        # Optional room deletion
        remove_ids = p.get("remove_room_ids")
        if isinstance(remove_ids, list):
            for rid in remove_ids:
                rid_s = str(rid).strip()
                if rid_s:
                    cur.execute(
                        "DELETE FROM studio_rooms WHERE id = ? AND studio_id = ?",
                        (rid_s, studio_id),
                    )

        # Optional rooms upsert
        rooms_payload = p.get("rooms")
        if isinstance(rooms_payload, list):
            for rm in rooms_payload:
                if isinstance(rm, dict):
                    self._upsert_room_in_tx(cur, studio_id, rm, fallback_photo="")

        conn.commit()
        updated_studio = dict(cur.execute("SELECT * FROM studios WHERE id = ?", (studio_id,)).fetchone())
        conn.close()

        state = build_state_payload(p.get("selected_date"), current_user=user)
        state["updated_studio"] = updated_studio
        self._send_json({"ok": True, "studio": updated_studio, "state": state}, 200)

    def handle_upsert_studio_room(self, p):
        """Owner/Admin endpoint to add, update, or remove a single studio room."""
        user, studio_id = self._require_studio_owner_or_admin(p.get("studio_id"))
        if not user:
            return
        conn = get_db()
        cur = conn.cursor()
        st = cur.execute("SELECT id FROM studios WHERE id = ?", (studio_id,)).fetchone()
        if not st:
            conn.close()
            self._send_json({"ok": False, "error": "Studio not found"}, 404)
            return
        if p.get("delete") and p.get("id"):
            cur.execute("DELETE FROM studio_rooms WHERE id = ? AND studio_id = ?", (str(p["id"]).strip(), studio_id))
            room_id = str(p["id"]).strip()
        else:
            room_id = self._upsert_room_in_tx(cur, studio_id, p, fallback_photo="")
        conn.commit()
        conn.close()
        state = build_state_payload(p.get("selected_date"), current_user=user)
        self._send_json({"ok": True, "room_id": room_id, "state": state}, 200)

    def _table_exists(self, cur, table_name):
        if DB_BACKEND == "postgres":
            row = cur.execute(
                "SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = ?",
                (table_name,),
            ).fetchone()
            return bool(row)
        row = cur.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
            (table_name,),
        ).fetchone()
        return bool(row)

    def _delete_by_booking_ids(self, cur, booking_ids):
        if not booking_ids:
            return
        placeholders = ",".join(["?"] * len(booking_ids))
        params = tuple(booking_ids)
        for tbl in (
            "payment_orders",
            "deliverables",
            "payment_reminders",
            "booking_payments",
            "token_payouts",
            "invoices",
            "studio_reviews",
            "room_slots",
        ):
            if tbl == "deliverables" and not self._table_exists(cur, tbl):
                continue
            cur.execute(f"DELETE FROM {tbl} WHERE booking_id IN ({placeholders})", params)

    def _cascade_delete_studio(self, cur, studio_id):
        b_rows = cur.execute("SELECT id FROM bookings WHERE studio_id = ?", (studio_id,)).fetchall()
        booking_ids = [r["id"] for r in b_rows]
        self._delete_by_booking_ids(cur, booking_ids)

        for tbl in (
            "payment_reminders",
            "token_payouts",
            "invoices",
            "studio_reviews",
            "room_slots",
            "studio_quotations",
            "studio_customers",
            "bookings",
            "studio_tasks",
            "support_tickets",
            "engineers",
            "studio_rooms",
        ):
            cur.execute(f"DELETE FROM {tbl} WHERE studio_id = ?", (studio_id,))

        cur.execute("DELETE FROM studios WHERE id = ?", (studio_id,))
        cur.execute("DELETE FROM users WHERE studio_id = ?", (studio_id,))
        return {"bookings_deleted": len(booking_ids)}

    def _cascade_delete_creator(self, cur, user_id, phone_norm, user_name=""):
        p10 = normalize_phone(phone_norm)

        def _matching_ids(table, id_col, phone_col):
            if not p10:
                return []
            rows = cur.execute(f"SELECT {id_col}, {phone_col} FROM {table}").fetchall()
            return [r[id_col] for r in rows if normalize_phone(r[phone_col] or "") == p10]

        booking_ids = _matching_ids("bookings", "id", "creator_phone")
        self._delete_by_booking_ids(cur, booking_ids)

        if p10:
            for tbl, col in (
                ("payment_orders", "user_phone"),
                ("invoices", "client_phone"),
                ("bookings", "creator_phone"),
                ("loyalty_ledger", "creator_phone"),
                ("creator_wallet", "phone"),
                ("support_tickets", "user_phone"),
            ):
                rows = cur.execute(f"SELECT rowid, {col} FROM {tbl}").fetchall() if DB_BACKEND != "postgres" else None
                if DB_BACKEND != "postgres":
                    rids = [r[0] for r in rows if normalize_phone(r[1] or "") == p10]
                    if rids:
                        ph = ",".join(["?"] * len(rids))
                        cur.execute(f"DELETE FROM {tbl} WHERE rowid IN ({ph})", tuple(rids))
                else:
                    pk_map = {
                        "payment_orders": "order_id",
                        "invoices": "id",
                        "bookings": "id",
                        "loyalty_ledger": "id",
                        "creator_wallet": "phone",
                        "support_tickets": "id",
                    }
                    pk = pk_map[tbl]
                    p_rows = cur.execute(f"SELECT {pk}, {col} FROM {tbl}").fetchall()
                    p_ids = [r[pk] for r in p_rows if normalize_phone(r[col] or "") == p10]
                    if p_ids:
                        ph = ",".join(["?"] * len(p_ids))
                        cur.execute(f"DELETE FROM {tbl} WHERE {pk} IN ({ph})", tuple(p_ids))

        if user_name:
            cur.execute("DELETE FROM studio_reviews WHERE LOWER(TRIM(creator_name)) = LOWER(TRIM(?))", (user_name,))

        cur.execute("DELETE FROM users WHERE id = ?", (user_id,))
        return {"bookings_deleted": len(booking_ids)}

    def handle_account_delete(self, p):
        """Self-service permanent account & data deletion (Creator or Studio Owner)."""
        user = self.get_current_user()
        if not user:
            self._send_json({"ok": False, "error": "Authentication required."}, 401)
            return

        role = user.get("role")
        if role == "admin":
            self._send_json(
                {"ok": False, "error": "Forbidden: Founder Admin accounts cannot self-delete via this route."},
                403,
            )
            return
        if role == "studio" and user.get("staff_role") == "engineer":
            self._send_json(
                {"ok": False, "error": "Forbidden: Only the Studio Owner can permanently delete a studio account."},
                403,
            )
            return

        confirm_text = str(p.get("confirm_text") or "").strip().upper()
        pin = str(p.get("pin") or "").strip()
        if confirm_text != "DELETE":
            self._send_json({"ok": False, "error": "Please type DELETE to confirm permanent account deletion."}, 400)
            return
        if not pin:
            self._send_json({"ok": False, "error": "Current PIN is required to confirm account deletion."}, 400)
            return

        phone_norm = normalize_phone(user.get("phone") or "")
        rl_key = (phone_norm, self._get_client_ip())
        if not is_rate_limit_disabled():
            blocked, retry_after = AUTH_RATE_LIMITER.check(
                rl_key, AUTH_RATE_LIMIT_MAX_FAILS, AUTH_RATE_LIMIT_WINDOW_SEC
            )
            if blocked:
                self._send_rate_limited(
                    retry_after,
                    "Too many failed PIN attempts. Please wait 15 minutes and try again.",
                )
                return

        conn = get_db()
        cur = conn.cursor()
        user_row = cur.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone()
        if not user_row:
            conn.close()
            self._send_json({"ok": False, "error": "Account not found."}, 404)
            return

        if not verify_pin(pin, user_row["pin_hash"]):
            if not is_rate_limit_disabled():
                AUTH_RATE_LIMITER.record(rl_key, AUTH_RATE_LIMIT_WINDOW_SEC)
            conn.close()
            self._send_json({"ok": False, "error": "Incorrect PIN. Account deletion aborted."}, 401)
            return

        AUTH_RATE_LIMITER.reset(rl_key)

        try:
            if role == "studio":
                studio_id = resolve_studio_id(user_row["studio_id"])
                if not studio_id:
                    conn.close()
                    self._send_json({"ok": False, "error": "No studio linked to this account."}, 400)
                    return
                summary = self._cascade_delete_studio(cur, studio_id)
            else:
                summary = self._cascade_delete_creator(
                    cur, user_row["id"], user_row["phone"], user_row["name"] or ""
                )
            conn.commit()
        except Exception as exc:
            conn.rollback()
            conn.close()
            self._send_json({"ok": False, "error": f"Deletion failed: {exc}"}, 500)
            return
        conn.close()

        cookie_val = build_session_cookie("", max_age=0)
        self._send_json(
            {"ok": True, "deleted": True, "summary": summary},
            200,
            headers={"Set-Cookie": cookie_val},
        )

    def handle_admin_delete_studio(self, p):
        """Founder Admin endpoint to permanently delete a studio and all its related data."""
        user = self.get_current_user()
        if not user:
            self._send_json({"ok": False, "error": "Authentication required."}, 401)
            return
        if user.get("role") != "admin":
            self._send_json({"ok": False, "error": "Forbidden: Founder Admin privileges required."}, 403)
            return

        studio_id = resolve_studio_id(p.get("studio_id"))
        if not studio_id:
            self._send_json({"ok": False, "error": "studio_id is required."}, 400)
            return

        conn = get_db()
        cur = conn.cursor()
        st = cur.execute("SELECT id, name FROM studios WHERE id = ?", (studio_id,)).fetchone()
        if not st:
            conn.close()
            self._send_json({"ok": False, "error": "Studio not found."}, 404)
            return
        try:
            summary = self._cascade_delete_studio(cur, studio_id)
            conn.commit()
        except Exception as exc:
            conn.rollback()
            conn.close()
            self._send_json({"ok": False, "error": f"Deletion failed: {exc}"}, 500)
            return
        conn.close()

        state = build_state_payload(p.get("selected_date"), current_user=user)
        state["ok"] = True
        state["deleted"] = True
        state["deleted_studio_id"] = studio_id
        state["summary"] = summary
        self._send_json(state, 200)

    def _prepare_cart_checkout(self, cur, p):
        items = p.get("items") or []
        if not items:
            return {"error": "Cart is empty"}, 400, None

        creator_name = (p.get("creator_name") or "Karthik Subbaraj").strip()
        creator_phone = (p.get("creator_phone") or "+91 98401 22334").strip()
        creator_project = (p.get("creator_project") or "Multi-Studio Post Session").strip()
        attendee_name = str(p.get("attendee_name") or "").strip()[:120]
        attendee_phone = str(p.get("attendee_phone") or "").strip()[:32]
        perk_id = p.get("loyalty_perk_id") or None
        notes = (p.get("notes") or "").strip()
        selected_date = p.get("selected_date") or items[0]["slot_date"]

        wallet = cur.execute("SELECT * FROM creator_wallet LIMIT 1").fetchone()
        pts_redeemed = 0
        perk_label = None
        if perk_id:
            if perk_id == "perk-buffer-1hr":
                pts_redeemed = 200
                perk_label = "+1 Bonus Buffer Hour (200 pts)"
            elif perk_id == "perk-discount-10":
                pts_redeemed = 350
                perk_label = "10% Partner Studio Discount (350 pts)"
            elif perk_id == "perk-priority-hold":
                pts_redeemed = 500
                perk_label = "Priority Multi-Suite Hold (500 pts)"

            if wallet and wallet["loyalty_points"] < pts_redeemed:
                return {"error": "Insufficient EvoPoints in wallet for this Perk Pass."}, 400, None

        free_studio_dates_in_cart = set()
        free_studio_month_adds = {}
        claimed_engineer_slots = set()
        prepared_items = []
        total_token_paid = 0

        for idx, it in enumerate(items):
            slot_hours = sorted([int(h) for h in (it.get("slot_hours") or [])])
            shift_id = it.get("shift_id")
            shift_name = it.get("shift_name")
            booking_mode = it.get("booking_mode")
            if shift_id:
                for sp in SHIFT_PRESETS:
                    if sp["id"] == shift_id:
                        if not shift_name:
                            shift_name = sp["name"]
                        if not booking_mode:
                            booking_mode = "shift"
                        if not slot_hours:
                            slot_hours = sorted(sp["hours"])
                            it["slot_hours"] = slot_hours
                        break

            if not booking_mode:
                booking_mode = "shift" if shift_name else "hourly"

            is_overnight = (
                (shift_id == "overnight")
                or (shift_name and "overnight" in shift_name.lower())
                or (21 in slot_hours and 0 in slot_hours)
            )
            next_date_str = (datetime.strptime(it["slot_date"], "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%d")

            st_row = cur.execute("SELECT id, name, subscription_tier FROM studios WHERE id = ?", (it["studio_id"],)).fetchone()
            if st_row and st_row["subscription_tier"] == "free":
                if len(slot_hours) > 1:
                    return {
                        "error": f"{st_row['name']} accepts 1-hour online slot bookings per session. Please select a single 1-hour slot or contact the studio for custom call sheets."
                    }, 409, None

                existing_daily_cnt = cur.execute(
                    "SELECT COUNT(*) FROM bookings WHERE studio_id = ? AND booking_date = ? AND status NOT IN ('cancelled', 'no_show')",
                    (it["studio_id"], it["slot_date"]),
                ).fetchone()[0]
                month_prefix = it["slot_date"][:7]
                existing_monthly_cnt = cur.execute(
                    "SELECT COUNT(*) FROM bookings WHERE studio_id = ? AND substr(booking_date, 1, 7) = ? AND status NOT IN ('cancelled', 'no_show')",
                    (it["studio_id"], month_prefix),
                ).fetchone()[0]

                key = (it["studio_id"], it["slot_date"])
                m_key = (it["studio_id"], month_prefix)
                projected_monthly = existing_monthly_cnt + free_studio_month_adds.get(m_key, 0) + 1

                if existing_monthly_cnt >= 10 or projected_monthly > 10:
                    return {
                        "error": f"Online slots for {st_row['name']} are currently filled. Please message the studio on WhatsApp for direct availability."
                    }, 409, None

                if existing_daily_cnt >= 1 or key in free_studio_dates_in_cart:
                    return {
                        "error": f"Online slots for {st_row['name']} are filled for {it['slot_date']}. Please select tomorrow's date or contact the studio."
                    }, 409, None
                free_studio_dates_in_cart.add(key)
                free_studio_month_adds[m_key] = free_studio_month_adds.get(m_key, 0) + 1

            # Room slot conflict check
            if is_overnight:
                taken_d1 = cur.execute(
                    "SELECT slot_hour FROM room_slots WHERE room_id = ? AND slot_date = ? AND slot_hour IN (21, 22, 23)",
                    (it["room_id"], it["slot_date"]),
                ).fetchall()
                taken_d2 = cur.execute(
                    "SELECT slot_hour FROM room_slots WHERE room_id = ? AND slot_date = ? AND slot_hour IN (0, 1, 2, 3, 4)",
                    (it["room_id"], next_date_str),
                ).fetchall()
                if taken_d1 or taken_d2:
                    return {"error": "One or more slots in your cart were just taken."}, 409, None
            else:
                placeholders = ",".join(["?"] * len(slot_hours))
                taken = cur.execute(
                    f"SELECT slot_hour FROM room_slots WHERE room_id = ? AND slot_date = ? AND slot_hour IN ({placeholders})",
                    [it["room_id"], it["slot_date"]] + slot_hours,
                ).fetchall()
                if taken:
                    return {"error": "One or more slots in your cart were just taken."}, 409, None

            # Engineer conflict check
            engineer_id = it.get("engineer_id")
            if engineer_id:
                if is_overnight:
                    req_pairs = [(it["slot_date"], h) for h in [21, 22, 23]] + [(next_date_str, h) for h in [0, 1, 2, 3, 4]]
                else:
                    req_pairs = [(it["slot_date"], h) for h in slot_hours]

                for pair in req_pairs:
                    if (engineer_id, pair) in claimed_engineer_slots:
                        return {"error": "Engineer is double-booked across sessions in this order."}, 409, None
                    claimed_engineer_slots.add((engineer_id, pair))

                eng_bks = cur.execute(
                    "SELECT id, booking_date, slot_hours_json, booking_mode, shift_name FROM bookings WHERE engineer_id = ? AND status NOT IN ('cancelled', 'no_show')",
                    (engineer_id,),
                ).fetchall()
                eng_row = cur.execute("SELECT name FROM engineers WHERE id = ?", (engineer_id,)).fetchone()
                eng_name = eng_row["name"] if eng_row else engineer_id

                for eb in eng_bks:
                    eb_date = eb["booking_date"]
                    eb_hours = json.loads(eb["slot_hours_json"])
                    eb_next_date = (datetime.strptime(eb_date, "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%d")
                    is_eb_overnight = (eb["shift_name"] and "overnight" in eb["shift_name"].lower()) or (21 in eb_hours and 0 in eb_hours)

                    for h in eb_hours:
                        eb_pair = (eb_next_date, h) if (is_eb_overnight and h < 12) else (eb_date, h)
                        if eb_pair in req_pairs:
                            return {
                                "error": f"Engineer {eng_name} is already booked for overlapping hours on {eb_pair[0]}. Please choose another engineer or time slot."
                            }, 409, None

            room = cur.execute("SELECT * FROM studio_rooms WHERE id = ?", (it["room_id"],)).fetchone()
            studio = cur.execute("SELECT * FROM studios WHERE id = ?", (it["studio_id"],)).fetchone()
            if not room or not studio:
                return {"error": "Selected studio or room not found."}, 404, None

            overnight_rate = room["overnight_rate"] if ("overnight_rate" in room.keys() and room["overnight_rate"]) else room["full_day_rate"]
            if booking_mode == "shift":
                if is_overnight:
                    booking_type = "overnight"
                    subtotal = overnight_rate
                elif shift_id == "fullday" or (shift_name and "full day" in shift_name.lower()):
                    booking_type = "full_day"
                    subtotal = room["full_day_rate"]
                else:
                    booking_type = "half_day"
                    subtotal = room["half_day_rate"]
            else:
                num_hours = len(slot_hours)
                if is_overnight:
                    booking_type = "overnight"
                    subtotal = overnight_rate
                elif num_hours >= 8:
                    booking_type = "full_day"
                    subtotal = room["full_day_rate"] + ((num_hours - 8) * room["hourly_rate"])
                elif num_hours >= 4:
                    booking_type = "half_day"
                    subtotal = room["half_day_rate"] + ((num_hours - 4) * room["hourly_rate"])
                else:
                    booking_type = "hourly"
                    subtotal = num_hours * room["hourly_rate"]

            discount_amount = 0
            if idx == 0 and perk_id == "perk-discount-10":
                discount_amount = min(1000, int(round(subtotal * 0.10)))

            estimated_amount = max(0, subtotal - discount_amount)
            token_amount = max(100, int(round(estimated_amount * 0.10)))
            total_token_paid += token_amount

            prepared_items.append({
                "studio_id": it["studio_id"],
                "room_id": it["room_id"],
                "slot_date": it["slot_date"],
                "next_date_str": next_date_str,
                "slot_hours": slot_hours,
                "service_note": it.get("service_note") or notes,
                "shift_id": shift_id,
                "shift_name": shift_name,
                "booking_mode": booking_mode,
                "booking_type": booking_type,
                "is_overnight": is_overnight,
                "engineer_id": engineer_id,
                "room": room,
                "studio": studio,
                "subtotal": subtotal,
                "discount_amount": discount_amount,
                "estimated_amount": estimated_amount,
                "token_amount": token_amount,
            })

        return None, 200, {
            "creator_name": creator_name,
            "creator_phone": creator_phone,
            "creator_project": creator_project,
            "attendee_name": attendee_name,
            "attendee_phone": attendee_phone,
            "perk_id": perk_id,
            "perk_label": perk_label,
            "pts_redeemed": pts_redeemed,
            "wallet": wallet,
            "selected_date": selected_date,
            "items": prepared_items,
            "total_token_paid": total_token_paid,
        }

    def _execute_cart_checkout(self, cur, prepared):
        order_group_id = f"ORD-{int(datetime.now().timestamp()) % 10000:04d}"
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        tomorrow_str = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
        created_codes = []
        created_ids = []

        for idx, item in enumerate(prepared["items"]):
            studio_id = item["studio_id"]
            room_id = item["room_id"]
            slot_date = item["slot_date"]
            slot_hours = item["slot_hours"]
            room = item["room"]
            studio = item["studio"]
            token_amount = item["token_amount"]

            bk_seq = cur.execute("SELECT COUNT(*) FROM bookings").fetchone()[0] + 810
            while cur.execute(
                "SELECT 1 FROM bookings WHERE id = ? OR booking_code = ?",
                (f"bk-{bk_seq}", f"EVO-2026-{bk_seq}"),
            ).fetchone():
                bk_seq += 1
            booking_id = f"bk-{bk_seq}"
            booking_code = f"EVO-2026-{bk_seq}"
            created_ids.append(booking_id)
            created_codes.append(booking_code)
            pin = generate_check_in_pin()
            voucher = generate_handoff_voucher()

            cur.execute(
                """
                INSERT INTO bookings (
                    id, booking_code, order_group_id, studio_id, room_id, room_name,
                    creator_name, creator_phone, creator_project, booking_date,
                    slot_hours_json, booking_type, status, loyalty_perk_id,
                    loyalty_perk_label, loyalty_points_redeemed, subtotal_amount,
                    discount_amount, estimated_amount, token_amount, token_payment_status,
                    payout_status, payout_date, advance_paid, notes, created_at,
                    check_in_pin, checked_in, delivery_mode, delivery_file_label,
                    preview_url, master_url, handoff_voucher, overtime_notes,
                    final_bill_approved, evotrap_locked, evotrap_file_count,
                    evotrap_recovery_json, tds_rate, tds_amount, tds_pan,
                    paid_net_of_tds, engineer_id, booking_mode, shift_name,
                    attendee_name, attendee_phone
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    booking_id,
                    booking_code,
                    order_group_id,
                    studio_id,
                    room_id,
                    room["name"],
                    prepared["creator_name"],
                    prepared["creator_phone"],
                    prepared["creator_project"],
                    slot_date,
                    json.dumps(slot_hours),
                    item["booking_type"],
                    "requested",
                    prepared["perk_id"] if idx == 0 else None,
                    prepared["perk_label"] if idx == 0 else None,
                    prepared["pts_redeemed"] if idx == 0 else 0,
                    item["subtotal"],
                    item["discount_amount"],
                    item["estimated_amount"],
                    token_amount,
                    "paid_escrow",
                    "scheduled_t1",
                    tomorrow_str,
                    token_amount,
                    item["service_note"],
                    now_str,
                    pin,
                    0,
                    "cloud_link",
                    f"{prepared['creator_project']} — Master Package",
                    "https://vimeo.com/showcase/atmos-reel",
                    "https://drive.google.com/drive/folders/evostudio-master",
                    voucher,
                    None,
                    0,
                    0,
                    0,
                    None,
                    0.0,
                    0,
                    None,
                    0,
                    item["engineer_id"],
                    item["booking_mode"],
                    item["shift_name"],
                    prepared.get("attendee_name") or "",
                    prepared.get("attendee_phone") or "",
                ),
            )

            if item["is_overnight"]:
                for hr in [21, 22, 23]:
                    cur.execute(
                        """
                        INSERT INTO room_slots (studio_id, room_id, slot_date, slot_hour, status, booking_id, blocked_reason, updated_by)
                        VALUES (?, ?, ?, ?, 'booked', ?, ?, 'creator')
                        ON CONFLICT (room_id, slot_date, slot_hour) DO UPDATE SET
                            status = EXCLUDED.status,
                            booking_id = EXCLUDED.booking_id,
                            blocked_reason = EXCLUDED.blocked_reason,
                            updated_by = EXCLUDED.updated_by
                        """,
                        (
                            studio_id,
                            room_id,
                            slot_date,
                            hr,
                            booking_id,
                            f"10% Token Paid ({booking_code}): {prepared['creator_project']}",
                        ),
                    )
                for hr in [0, 1, 2, 3, 4]:
                    cur.execute(
                        """
                        INSERT INTO room_slots (studio_id, room_id, slot_date, slot_hour, status, booking_id, blocked_reason, updated_by)
                        VALUES (?, ?, ?, ?, 'booked', ?, ?, 'creator')
                        ON CONFLICT (room_id, slot_date, slot_hour) DO UPDATE SET
                            status = EXCLUDED.status,
                            booking_id = EXCLUDED.booking_id,
                            blocked_reason = EXCLUDED.blocked_reason,
                            updated_by = EXCLUDED.updated_by
                        """,
                        (
                            studio_id,
                            room_id,
                            item["next_date_str"],
                            hr,
                            booking_id,
                            f"10% Token Paid ({booking_code}): {prepared['creator_project']}",
                        ),
                    )
            else:
                for hr in slot_hours:
                    cur.execute(
                        """
                        INSERT INTO room_slots (studio_id, room_id, slot_date, slot_hour, status, booking_id, blocked_reason, updated_by)
                        VALUES (?, ?, ?, ?, 'booked', ?, ?, 'creator')
                        ON CONFLICT (room_id, slot_date, slot_hour) DO UPDATE SET
                            status = EXCLUDED.status,
                            booking_id = EXCLUDED.booking_id,
                            blocked_reason = EXCLUDED.blocked_reason,
                            updated_by = EXCLUDED.updated_by
                        """,
                        (
                            studio_id,
                            room_id,
                            slot_date,
                            hr,
                            booking_id,
                            f"10% Token Paid ({booking_code}): {prepared['creator_project']}",
                        ),
                    )

            pay_seq = cur.execute("SELECT COUNT(*) FROM token_payouts").fetchone()[0] + 201
            while cur.execute("SELECT 1 FROM token_payouts WHERE id = ?", (f"pay-{pay_seq}",)).fetchone():
                pay_seq += 1
            payout_id = f"pay-{pay_seq}"
            payment_ref = f"UPI-UTR-{631095000 + pay_seq}"
            transfer_id = f"cf_split_tok_{pay_seq}"
            vendor_id = f"cf_vendor_{studio_id}"
            platform_fee = int(round(token_amount * 0.05))
            studio_payout = token_amount - platform_fee
            cur.execute(
                """
                INSERT INTO token_payouts (
                    id, booking_id, booking_code, studio_id, studio_name,
                    bank_account_label, creator_name, session_total, token_amount,
                    payment_ref, scheduled_for, status, settled_at, created_at,
                    route_transfer_id, easy_split_transfer_id, cashfree_vendor_id,
                    studio_payout_amount, platform_fee_amount
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    payout_id,
                    booking_id,
                    booking_code,
                    studio_id,
                    studio["name"],
                    studio["bank_account_label"],
                    prepared["creator_name"],
                    item["estimated_amount"],
                    token_amount,
                    payment_ref,
                    f"{tomorrow_str} 10:00 AM (T+1)",
                    "scheduled_t1",
                    None,
                    now_str,
                    transfer_id,
                    transfer_id,
                    vendor_id,
                    studio_payout,
                    platform_fee,
                ),
            )

            cur.execute(
                """
                INSERT INTO studio_tasks (studio_id, title, category, due_label, client_name, client_phone, is_done)
                VALUES (?, ?, 'follow_up', ?, ?, ?, 0)
                """,
                (
                    studio_id,
                    f"Confirm {len(slot_hours)}hr slot for {room['name']} (10% Token ₹{token_amount} paid in escrow)",
                    "10% Token Paid • Confirm Slot",
                    prepared["creator_name"],
                    prepared["creator_phone"],
                ),
            )

        wallet = prepared["wallet"]
        pts_redeemed = prepared["pts_redeemed"]
        if pts_redeemed > 0 and wallet:
            new_pts = wallet["loyalty_points"] - pts_redeemed
            cur.execute(
                "UPDATE creator_wallet SET loyalty_points = ?, loyalty_tier = ? WHERE phone = ?",
                (new_pts, compute_tier(new_pts), wallet["phone"]),
            )
            cur.execute(
                """
                INSERT INTO loyalty_ledger (creator_phone, studio_id, studio_name, transaction_type, points, description, reference_code, created_at)
                VALUES (?, ?, ?, 'redeemed', ?, ?, ?, ?)
                """,
                (
                    wallet["phone"],
                    prepared["items"][0]["studio_id"],
                    "Multi-Studio Cart Checkout",
                    -pts_redeemed,
                    f"Redeemed Cross-Platform Perk: {prepared['perk_label']}",
                    created_codes[0],
                    now_str,
                ),
            )

        return {
            "created_booking_id": created_ids[0],
            "created_booking_ids": created_ids,
            "created_booking_code": created_codes[0],
            "created_booking_codes": created_codes,
            "total_token_paid": prepared["total_token_paid"],
        }

    def _prepare_balance_payment(self, cur, p):
        booking_id = p.get("booking_id")
        tds_rate = float(p.get("tds_rate", 0.0) or 0.0)
        tds_pan = (p.get("tds_pan") or "").strip().upper() or None

        if tds_rate > 0 and not tds_pan:
            return {"error": "Deductor PAN/TAN is required when TDS is selected."}, 400, None

        bk = cur.execute("SELECT * FROM bookings WHERE id = ?", (booking_id,)).fetchone()
        if not bk:
            return {"error": "Booking not found"}, 404, None

        is_public_pay = bool(p.get("public_pay_link"))
        if not is_public_pay:
            if bk["status"] in ("requested", "checked_in", "confirmed"):
                return {
                    "error": "Balance payment is locked until the studio delivers output & final bill (delivery_ready)."
                }, 400, None
            if bk["status"] != "delivery_ready":
                return {"error": f"Booking cannot be paid in current status '{bk['status']}'."}, 400, None
        else:
            if bk["status"] in ("cancelled", "no_show") or (bk["session_status"] if "session_status" in bk.keys() else "") == "cancelled":
                return {"error": "Cancelled booking cannot be paid."}, 400, None

        studio = cur.execute("SELECT * FROM studios WHERE id = ?", (bk["studio_id"],)).fetchone()
        is_gst_reg = bool(studio["gst_registered"]) if studio and "gst_registered" in studio.keys() else True

        pmt_rows = [
            dict(r)
            for r in cur.execute("SELECT * FROM booking_payments WHERE booking_id = ?", (booking_id,)).fetchall()
        ]
        if is_public_pay:
            bk_dict = dict(bk)
            fin = compute_booking_financials(bk_dict, is_gst_reg, pmt_rows)
            final_subtotal = fin["subtotal_inr"]
            discount = int(bk["discount_amount"] or 0)
            subtotal = final_subtotal + discount
            taxable = final_subtotal
            tds_amount = 0
            paid_net_of_tds = 0
            gst_pct = 18.0 if (is_gst_reg and (bk_dict.get("rate_mode") or "hourly") != "complimentary") else 0.0
            gst_amount = fin["gst_inr"]
            gross_total = fin["gross_inr"]
            token_paid = fin["paid_inr"]
            is_settled = (
                fin["payment_status"] == "paid"
                or bk_dict.get("payment_status") == "paid"
                or (bk_dict.get("status") == "completed" and (bk_dict.get("balance_payment_status") == "paid_full" or fin["remaining_inr"] == 0))
            )
            remaining_balance = 0 if is_settled else fin["remaining_inr"]
            payable_now = remaining_balance
        else:
            discount = int(bk["discount_amount"] or 0)
            final_subtotal = max(0, int(bk["estimated_amount"] or 0))
            subtotal = final_subtotal + discount
            taxable = final_subtotal

            # CBDT Circular No. 23/2017: TDS is strictly computed on the taxable subtotal (excluding GST)
            tds_amount = int(round(taxable * tds_rate)) if tds_rate > 0 else 0
            paid_net_of_tds = 1 if tds_amount > 0 else 0

            gst_pct = 18.0 if is_gst_reg else 0.0
            gst_amount = int(round(taxable * 0.18)) if is_gst_reg else 0
            gross_total = taxable + gst_amount
            token_paid = int(bk["token_amount"] or 0)
            remaining_balance = max(0, gross_total - token_paid)
            payable_now = max(0, remaining_balance - tds_amount)

        return None, 200, {
            "booking_id": booking_id,
            "bk": bk,
            "studio": studio,
            "is_gst_reg": is_gst_reg,
            "discount": discount,
            "subtotal": subtotal,
            "taxable": taxable,
            "est_amount": final_subtotal,
            "tds_rate": tds_rate,
            "tds_pan": tds_pan,
            "tds_amount": tds_amount,
            "paid_net_of_tds": paid_net_of_tds,
            "gst_pct": gst_pct,
            "gst_amount": gst_amount,
            "gross_total": gross_total,
            "token_paid": token_paid,
            "remaining_balance": remaining_balance,
            "payable_now": payable_now,
            "selected_date": p.get("selected_date") or bk["booking_date"],
        }

    def _execute_balance_payment(self, cur, prepared):
        booking_id = prepared["booking_id"]
        bk = prepared["bk"]
        studio = prepared["studio"]
        is_gst_reg = prepared["is_gst_reg"]
        gross_total = prepared["gross_total"]
        tds_rate = prepared["tds_rate"]
        tds_amount = prepared["tds_amount"]
        tds_pan = prepared["tds_pan"]
        paid_net_of_tds = prepared["paid_net_of_tds"]
        gst_pct = prepared["gst_pct"]
        gst_amount = prepared["gst_amount"]
        subtotal = prepared["subtotal"]
        discount = prepared["discount"]
        taxable = prepared["taxable"]
        token_paid = prepared["token_paid"]
        est_amount = prepared["est_amount"]
        payable_now = prepared["payable_now"]

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        tomorrow_str = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")

        is_direct_bk = (bk["booking_source"] if "booking_source" in bk.keys() else "marketplace") == "direct"
        if is_direct_bk:
            cur.execute(
                """
                UPDATE bookings
                SET payment_status = 'paid',
                    advance_paid = ?,
                    tds_rate = ?,
                    tds_amount = ?,
                    tds_pan = ?,
                    paid_net_of_tds = ?
                WHERE id = ?
                """,
                (gross_total, tds_rate, tds_amount, tds_pan, paid_net_of_tds, booking_id),
            )
        else:
            cur.execute(
                """
                UPDATE bookings
                SET status = 'completed',
                    session_status = 'completed',
                    payment_status = 'paid',
                    delivery_status = 'released',
                    advance_paid = ?,
                    tds_rate = ?,
                    tds_amount = ?,
                    tds_pan = ?,
                    paid_net_of_tds = ?
                WHERE id = ?
                """,
                (gross_total, tds_rate, tds_amount, tds_pan, paid_net_of_tds, booking_id),
            )
        rem_bal_inr = int(prepared.get("remaining_balance", max(0, gross_total - token_paid)))
        if rem_bal_inr > 0:
            pmt_id = f"bp-bal-{booking_id}-{int(datetime.now().timestamp() * 1000) % 1000000}"
            idem_key = f"pay_balance:{booking_id}:{now_str}"
            cur.execute(
                """
                INSERT INTO booking_payments (
                    id, booking_id, amount_paise, payment_method,
                    transaction_reference, recorded_by, payment_source,
                    idempotency_key, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(idempotency_key) DO NOTHING
                """,
                (
                    pmt_id,
                    booking_id,
                    rem_bal_inr * 100,
                    "cashfree",
                    f"BAL-{bk['booking_code']}",
                    bk["creator_phone"] or "creator",
                    "cashfree",
                    idem_key,
                    now_str,
                ),
            )
        cur.execute(
            "UPDATE room_slots SET status = 'booked' WHERE booking_id = ?",
            (booking_id,),
        )

        inv = cur.execute("SELECT * FROM invoices WHERE booking_id = ?", (booking_id,)).fetchone()
        pts_awarded = max(50, int(round(est_amount / 50.0)))

        if inv:
            pts_awarded = max(50, int(round(gross_total / 50.0)))
            cur.execute(
                """
                UPDATE invoices
                SET payment_status = 'paid',
                    subtotal = ?,
                    discount_amount = ?,
                    gst_percentage = ?,
                    gst_amount = ?,
                    total_amount = ?,
                    advance_paid = ?,
                    balance_due = 0,
                    loyalty_points_awarded = ?,
                    paid_at = ?,
                    tds_rate = ?,
                    tds_amount = ?,
                    tds_pan = ?,
                    paid_net_of_tds = ?,
                    is_bill_of_supply = ?
                WHERE id = ?
                """,
                (
                    subtotal,
                    discount,
                    gst_pct,
                    gst_amount,
                    gross_total,
                    token_paid,
                    pts_awarded,
                    now_str,
                    tds_rate,
                    tds_amount,
                    tds_pan,
                    paid_net_of_tds,
                    0 if is_gst_reg else 1,
                    inv["id"],
                ),
            )
            inv_number = inv["invoice_number"]
        else:
            inv_count = cur.execute("SELECT COUNT(*) FROM invoices").fetchone()[0] + 1001
            while cur.execute(
                "SELECT 1 FROM invoices WHERE id = ? OR invoice_number = ?",
                (f"inv-{inv_count}", f"INV-EVO-{inv_count}"),
            ).fetchone():
                inv_count += 1
            invoice_id = f"inv-{inv_count}"
            inv_number = f"INV-EVO-{inv_count}"
            is_bos = 0 if is_gst_reg else 1
            total_amount = taxable + gst_amount
            pts_awarded = max(50, int(round(total_amount / 50.0)))
            slot_hours = json.loads(bk["slot_hours_json"])
            cur.execute(
                """
                INSERT INTO invoices (
                    id, invoice_number, booking_id, studio_id, studio_name, studio_gstin,
                    client_name, client_phone, project_title, room_name, hours_or_shifts,
                    subtotal, discount_amount, gst_percentage, gst_amount, total_amount,
                    advance_paid, balance_due, payment_status, loyalty_points_awarded,
                    issued_at, paid_at, tds_rate, tds_amount, tds_pan, paid_net_of_tds, is_bill_of_supply
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    invoice_id,
                    inv_number,
                    booking_id,
                    bk["studio_id"],
                    studio["name"] if studio else "Partner Studio",
                    studio["gstin"] if studio else "",
                    bk["creator_name"],
                    bk["creator_phone"],
                    bk["creator_project"],
                    bk["room_name"],
                    f"{len(slot_hours)} Hrs ({bk['booking_date']})",
                    subtotal,
                    discount,
                    gst_pct,
                    gst_amount,
                    total_amount,
                    token_paid,
                    0,
                    "paid",
                    pts_awarded,
                    now_str,
                    now_str,
                    tds_rate,
                    tds_amount,
                    tds_pan,
                    paid_net_of_tds,
                    is_bos,
                ),
            )

        if payable_now > 0 and studio:
            pay_seq = cur.execute("SELECT COUNT(*) FROM token_payouts").fetchone()[0] + 201
            while cur.execute("SELECT 1 FROM token_payouts WHERE id = ?", (f"pay-{pay_seq}",)).fetchone():
                pay_seq += 1
            payout_id = f"pay-{pay_seq}"
            payment_ref = f"UPI-BAL-{631099000 + pay_seq}"
            transfer_id = f"cf_split_bal_{pay_seq}"
            vendor_id = f"cf_vendor_{bk['studio_id']}"
            platform_fee = int(round(payable_now * 0.05))
            studio_payout = payable_now - platform_fee
            cur.execute(
                """
                INSERT INTO token_payouts (
                    id, booking_id, booking_code, studio_id, studio_name,
                    bank_account_label, creator_name, session_total, token_amount,
                    payment_ref, scheduled_for, status, settled_at, created_at,
                    route_transfer_id, easy_split_transfer_id, cashfree_vendor_id,
                    studio_payout_amount, platform_fee_amount
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    payout_id,
                    booking_id,
                    f"{bk['booking_code']}-BAL90",
                    bk["studio_id"],
                    studio["name"],
                    studio["bank_account_label"],
                    bk["creator_name"],
                    est_amount,
                    payable_now,
                    payment_ref,
                    f"{tomorrow_str} 10:00 AM (Settlement net of TDS)",
                    "scheduled_t1",
                    None,
                    now_str,
                    transfer_id,
                    transfer_id,
                    vendor_id,
                    studio_payout,
                    platform_fee,
                ),
            )

        self._award_loyalty_points(
            cur,
            bk["studio_id"],
            studio["name"] if studio else "Evostudio Partner",
            pts_awarded,
            f"Session Balance Paid (Net of TDS: {tds_amount > 0}): {bk['creator_project']}",
            inv_number,
            now_str,
        )

        updated_bk = dict(cur.execute("SELECT * FROM bookings WHERE id = ?", (booking_id,)).fetchone())
        return {
            "points_just_awarded": pts_awarded,
            "paid_booking_id": booking_id,
            "paid_balance_amount": payable_now,
            "tds_deducted": tds_amount,
            "unlocked_master_url": updated_bk.get("master_url"),
            "unlocked_handoff_voucher": updated_bk.get("handoff_voucher"),
            "updated_booking": updated_bk,
        }

    def _fulfill_payment_order(self, cur, order_row, payment_id=None):
        order_id = order_row["order_id"]
        if order_row["status"] == "paid":
            return {"already_paid": True, "order_id": order_id}, 200

        purpose = order_row["purpose"]
        order_payload = json.loads(order_row["payload_json"] or "{}")
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

        if purpose == "token":
            err, status_code, prepared = self._prepare_cart_checkout(cur, order_payload)
            if err:
                return err, status_code
            result = self._execute_cart_checkout(cur, prepared)
            fulfilled_booking_id = result.get("created_booking_id")
        elif purpose == "balance":
            err, status_code, prepared = self._prepare_balance_payment(cur, order_payload)
            if err:
                return err, status_code
            result = self._execute_balance_payment(cur, prepared)
            fulfilled_booking_id = order_row["booking_id"] or result.get("paid_booking_id")
        elif purpose == "subscription":
            result, status_code = self._execute_subscription_fulfillment(cur, order_row, order_payload)
            if status_code != 200:
                return result, status_code
            fulfilled_booking_id = None
        else:
            return {"ok": False, "error": f"Unknown payment order purpose: {purpose}"}, 400

        cur.execute(
            """
            UPDATE payment_orders
            SET status = 'paid',
                paid_at = ?,
                booking_id = COALESCE(booking_id, ?)
            WHERE order_id = ?
            """,
            (now_str, fulfilled_booking_id, order_id),
        )

        if payment_id:
            existing_evt = cur.execute("SELECT 1 FROM payment_events WHERE payment_id = ?", (payment_id,)).fetchone()
            if not existing_evt:
                cur.execute(
                    """
                    INSERT INTO payment_events (payment_id, event_type, booking_id, amount, payload, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        payment_id,
                        "PAYMENT_SUCCESS_WEBHOOK",
                        fulfilled_booking_id,
                        order_row["amount_inr"],
                        json.dumps({"order_id": order_id, "purpose": purpose}),
                        now_str,
                    ),
                )

        return result, 200

    def handle_payments_create_order(self, p):
        user = self.get_current_user()
        if not user:
            self._send_json({"ok": False, "error": "Authentication required."}, 401)
            return

        purpose = (p.get("purpose") or "").strip().lower()
        if purpose not in ("token", "balance"):
            self._send_json({"ok": False, "error": "Invalid purpose. Must be 'token' or 'balance'."}, 400)
            return

        cfg = get_cashfree_config()
        has_creds = bool(cfg["app_id"] and cfg["secret_key"])
        if not has_creds and not cfg["allow_mock"]:
            self._send_json({"ok": False, "error": "Cashfree API credentials not configured on server."}, 503)
            return

        conn = get_db()
        cur = conn.cursor()

        if purpose == "token":
            err, status_code, prepared = self._prepare_cart_checkout(cur, p)
            if err:
                conn.close()
                self._send_json({"ok": False, **err}, status_code)
                return
            amount_inr = int(prepared["total_token_paid"])
            booking_id = None
        else:
            err, status_code, prepared = self._prepare_balance_payment(cur, p)
            if err:
                conn.close()
                self._send_json({"ok": False, **err}, status_code)
                return
            amount_inr = int(prepared["payable_now"])
            booking_id = prepared["booking_id"]

        if amount_inr <= 0:
            conn.close()
            self._send_json({"ok": False, "error": "Payable amount must be greater than zero."}, 400)
            return

        order_id = f"EVO_ORD_{int(time.time())}_{secrets.token_hex(4)}"
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        user_phone = normalize_phone(user.get("phone") or p.get("creator_phone") or "") or "9840122334"

        cur.execute(
            """
            INSERT INTO payment_orders (
                order_id, purpose, user_phone, booking_id, payload_json,
                amount_inr, cf_order_id, payment_session_id, status, created_at, paid_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?, NULL)
            """,
            (
                order_id,
                purpose,
                user_phone,
                booking_id,
                json.dumps(p),
                amount_inr,
                None,
                None,
                now_str,
            ),
        )
        conn.commit()

        if has_creds:
            try:
                cf_body = {
                    "order_id": order_id,
                    "order_amount": float(amount_inr),
                    "order_currency": "INR",
                    "customer_details": {
                        "customer_id": str(user.get("id") or f"cust_{user_phone}"),
                        "customer_name": (user.get("name") or p.get("creator_name") or "Evostudio Creator")[:100],
                        "customer_phone": user_phone,
                    },
                    "order_tags": {
                        "purpose": purpose,
                        **({"booking_id": str(booking_id)} if booking_id else {}),
                    },
                }
                order_splits = (
                    build_cashfree_order_splits(prepared_items=prepared.get("items"))
                    if purpose == "token"
                    else build_cashfree_order_splits(studio_row=prepared.get("studio"))
                )
                if order_splits:
                    cf_body["order_splits"] = order_splits
                cf_resp = cashfree_api_request("POST", "/orders", cf_body)
                cf_order_id = str(cf_resp.get("cf_order_id") or "")
                payment_session_id = str(cf_resp.get("payment_session_id") or "")
                if not payment_session_id:
                    raise RuntimeError("Cashfree did not return a payment_session_id")
            except Exception as e:
                cur.execute("UPDATE payment_orders SET status = 'failed' WHERE order_id = ?", (order_id,))
                conn.commit()
                conn.close()
                self._send_json({"ok": False, "error": str(e)}, 502)
                return
        else:
            cf_order_id = f"cf_mock_{secrets.token_hex(6)}"
            payment_session_id = f"session_mock_{secrets.token_hex(12)}"

        cur.execute(
            """
            UPDATE payment_orders
            SET cf_order_id = ?, payment_session_id = ?
            WHERE order_id = ?
            """,
            (cf_order_id, payment_session_id, order_id),
        )
        conn.commit()
        conn.close()

        self._send_json(
            {
                "ok": True,
                "order_id": order_id,
                "cf_order_id": cf_order_id,
                "payment_session_id": payment_session_id,
                "cf_env": cfg["cf_env"],
                "amount_inr": amount_inr,
            },
            200,
        )

    def handle_payments_verify_order(self, p):
        user = self.get_current_user()
        pay_token = (p.get("token") or "").strip()
        token_claims = verify_pay_link_token(pay_token) if pay_token else None
        if not user and not token_claims:
            self._send_json({"ok": False, "error": "Authentication required."}, 401)
            return

        order_id = (p.get("order_id") or p.get("orderId") or "").strip()
        if not order_id:
            self._send_json({"ok": False, "error": "order_id is required."}, 400)
            return

        conn = get_db()
        cur = conn.cursor()
        order_row = cur.execute("SELECT * FROM payment_orders WHERE order_id = ?", (order_id,)).fetchone()
        if not order_row:
            conn.close()
            self._send_json({"ok": False, "error": "Payment order not found."}, 404)
            return

        if not user and token_claims and order_row["booking_id"] != token_claims["bid"]:
            conn.close()
            self._send_json({"ok": False, "error": "Invalid payment token for this order."}, 403)
            return

        order_payload = json.loads(order_row["payload_json"] or "{}")
        selected_date = p.get("selected_date") or order_payload.get("selected_date")

        if order_row["status"] == "paid":
            conn.close()
            if not user:
                self._send_json({"ok": True, "already_paid": True, "order_id": order_id, "payment_status": "paid"}, 200)
                return
            state = build_state_payload(selected_date, current_user=user)
            state["ok"] = True
            state["already_paid"] = True
            state["order_id"] = order_id
            if order_row["booking_id"]:
                bk = None
                c2 = get_db()
                bk_row = c2.cursor().execute("SELECT * FROM bookings WHERE id = ?", (order_row["booking_id"],)).fetchone()
                c2.close()
                if bk_row:
                    bk = dict(bk_row)
                    state["paid_booking_id"] = bk["id"]
                    state["unlocked_master_url"] = bk.get("master_url")
                    state["unlocked_handoff_voucher"] = bk.get("handoff_voucher")
                    state["updated_booking"] = bk
            self._send_json(state, 200)
            return

        cfg = get_cashfree_config()
        has_creds = bool(cfg["app_id"] and cfg["secret_key"])
        cf_payment_id = f"cf_pay_{order_id}"

        if has_creds:
            try:
                cf_resp = cashfree_api_request("GET", f"/orders/{urllib.parse.quote(order_id)}")
            except Exception as e:
                conn.close()
                self._send_json({"ok": False, "error": str(e)}, 502)
                return

            order_status = (cf_resp.get("order_status") or "").upper()
            if order_status != "PAID":
                conn.close()
                self._send_json(
                    {
                        "ok": False,
                        "error": f"Payment not completed yet (status: {order_status or 'UNKNOWN'}).",
                        "order_status": order_status,
                    },
                    402,
                )
                return
            if cf_resp.get("cf_order_id"):
                cf_payment_id = f"cf_pay_{cf_resp['cf_order_id']}"
        elif not cfg["allow_mock"]:
            conn.close()
            self._send_json({"ok": False, "error": "Cashfree API credentials not configured on server."}, 503)
            return

        result, status_code = self._fulfill_payment_order(cur, order_row, payment_id=cf_payment_id)
        if status_code != 200:
            conn.close()
            self._send_json({"ok": False, **result}, status_code)
            return

        conn.commit()
        conn.close()

        if not user:
            self._send_json(
                {
                    "ok": True,
                    "order_id": order_id,
                    "booking_id": order_row["booking_id"],
                    "payment_status": "paid",
                },
                200,
            )
            return

        state = build_state_payload(selected_date, current_user=user)
        state.update(result)
        state["ok"] = True
        state["order_id"] = order_id
        self._send_json(state, 200)

    def handle_payments_webhook(self, payload=None):
        secret = os.environ.get("CASHFREE_WEBHOOK_SECRET") or CASHFREE_WEBHOOK_SECRET
        if not secret:
            self._send_json({"ok": False, "error": "Webhook secret not configured"}, 503)
            return
        received_sig = ""
        webhook_ts = ""
        if hasattr(self, "headers") and self.headers:
            received_sig = self.headers.get("x-webhook-signature", "") or self.headers.get("X-Webhook-Signature", "")
            webhook_ts = self.headers.get("x-webhook-timestamp", "") or self.headers.get("X-Webhook-Timestamp", "")

        raw_bytes = getattr(self, "raw_body", b"")
        if not raw_bytes and payload is not None:
            raw_bytes = json.dumps(payload, separators=(",", ":")).encode("utf-8")

        sig_payload = webhook_ts.encode("utf-8") + raw_bytes
        expected_sig = base64.b64encode(
            hmac.new(secret.encode("utf-8"), sig_payload, hashlib.sha256).digest()
        ).decode("utf-8")
        if not webhook_ts or not received_sig or not hmac.compare_digest(expected_sig, received_sig):
            self._send_json({"ok": False, "error": "Invalid webhook signature"}, 401)
            return

        if payload is None:
            try:
                payload = json.loads(raw_bytes.decode("utf-8"))
            except Exception as e:
                self._send_json({"ok": False, "error": f"Invalid JSON payload: {e}"}, 400)
                return

        event = payload.get("type") or payload.get("event")
        if event != "PAYMENT_SUCCESS_WEBHOOK":
            self._send_json({"ok": True, "message": f"Ignored event: {event}"}, 200)
            return

        data = payload.get("data", {}) or {}
        payment_entity = data.get("payment", {}) or {}
        order_entity = data.get("order", {}) or {}
        payment_id = str(payment_entity.get("cf_payment_id") or payment_entity.get("payment_id") or "")
        if not payment_id:
            self._send_json({"ok": False, "error": "Missing payment id"}, 400)
            return

        conn = get_db()
        cur = conn.cursor()

        existing = cur.execute("SELECT * FROM payment_events WHERE payment_id = ?", (payment_id,)).fetchone()
        if existing:
            conn.close()
            self._send_json({"ok": True, "duplicate": True, "message": "Payment event already processed"}, 200)
            return

        order_id = str(order_entity.get("order_id") or "").strip()
        if order_id:
            order_row = cur.execute("SELECT * FROM payment_orders WHERE order_id = ?", (order_id,)).fetchone()
            if order_row:
                if order_row["status"] == "paid":
                    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
                    cur.execute(
                        """
                        INSERT INTO payment_events (payment_id, event_type, booking_id, amount, payload, created_at)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (payment_id, event, order_row["booking_id"], order_row["amount_inr"], json.dumps(payload), now_str),
                    )
                    conn.commit()
                    conn.close()
                    self._send_json({"ok": True, "duplicate": True, "message": "Order already fulfilled"}, 200)
                    return

                result, status_code = self._fulfill_payment_order(cur, order_row, payment_id=payment_id)
                if status_code != 200:
                    conn.close()
                    self._send_json({"ok": False, **result}, status_code)
                    return
                conn.commit()
                conn.close()
                self._send_json({"ok": True, "status": "processed", "payment_id": payment_id, "order_id": order_id}, 200)
                return

        notes = order_entity.get("order_tags") or payment_entity.get("payment_meta") or {}
        booking_id = notes.get("booking_id")
        booking_code = notes.get("booking_code")

        bk = None
        if booking_id:
            bk = cur.execute("SELECT * FROM bookings WHERE id = ?", (booking_id,)).fetchone()
        elif booking_code:
            bk = cur.execute("SELECT * FROM bookings WHERE booking_code = ?", (booking_code,)).fetchone()

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        # Cashfree sends payment amounts in INR
        amount_inr = int(round(float(payment_entity.get("payment_amount") or order_entity.get("order_amount") or 0)))

        cur.execute(
            """
            INSERT INTO payment_events (payment_id, event_type, booking_id, amount, payload, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (payment_id, event, bk["id"] if bk else booking_id, amount_inr, json.dumps(payload), now_str),
        )

        if bk:
            cur.execute(
                """
                UPDATE bookings
                SET status = 'completed',
                    advance_paid = estimated_amount
                WHERE id = ?
                """,
                (bk["id"],),
            )
            cur.execute("UPDATE room_slots SET status = 'booked' WHERE booking_id = ?", (bk["id"],))

            studio = cur.execute("SELECT * FROM studios WHERE id = ?", (bk["studio_id"],)).fetchone()
            platform_fee = int(round(amount_inr * 0.05))
            studio_payout = max(0, amount_inr - platform_fee)
            transfer_id = f"cf_split_{payment_id}"
            vendor_id = f"cf_vendor_{bk['studio_id']}"
            payout_id = f"payout-{payment_id}"

            cur.execute(
                """
                INSERT INTO payouts (
                    id, booking_id, booking_code, studio_id, studio_name, amount,
                    route_transfer_id, easy_split_transfer_id, cashfree_vendor_id,
                    studio_payout_amount, platform_fee_amount, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'settled', ?)
                ON CONFLICT (id) DO UPDATE SET
                    booking_id = EXCLUDED.booking_id,
                    booking_code = EXCLUDED.booking_code,
                    studio_id = EXCLUDED.studio_id,
                    studio_name = EXCLUDED.studio_name,
                    amount = EXCLUDED.amount,
                    route_transfer_id = EXCLUDED.route_transfer_id,
                    easy_split_transfer_id = EXCLUDED.easy_split_transfer_id,
                    cashfree_vendor_id = EXCLUDED.cashfree_vendor_id,
                    studio_payout_amount = EXCLUDED.studio_payout_amount,
                    platform_fee_amount = EXCLUDED.platform_fee_amount,
                    status = EXCLUDED.status,
                    created_at = EXCLUDED.created_at
                """,
                (
                    payout_id,
                    bk["id"],
                    bk["booking_code"],
                    bk["studio_id"],
                    studio["name"] if studio else "Studio",
                    amount_inr,
                    transfer_id,
                    transfer_id,
                    vendor_id,
                    studio_payout,
                    platform_fee,
                    now_str,
                ),
            )

        conn.commit()
        conn.close()
        self._send_json({"ok": True, "status": "processed", "payment_id": payment_id}, 200)

    def handle_toggle_block(self, p):
        studio_id = p.get("studio_id")
        room_id = p.get("room_id")
        slot_date = p.get("slot_date")
        slot_hour = int(p.get("slot_hour"))
        reason = p.get("reason") or "Blocked by Studio Owner (Walk-in / Offline Session)"

        conn = get_db()
        cur = conn.cursor()

        existing = cur.execute(
            "SELECT * FROM room_slots WHERE room_id = ? AND slot_date = ? AND slot_hour = ?",
            (room_id, slot_date, slot_hour),
        ).fetchone()

        action_taken = "blocked"
        if existing:
            cur.execute("DELETE FROM room_slots WHERE id = ?", (existing["id"],))
            action_taken = "unblocked"
        else:
            cur.execute(
                """
                INSERT INTO room_slots (studio_id, room_id, slot_date, slot_hour, status, blocked_reason, updated_by)
                VALUES (?, ?, ?, ?, 'blocked', ?, 'studio')
                """,
                (studio_id, room_id, slot_date, slot_hour, reason),
            )

        conn.commit()
        conn.close()
        state = build_state_payload(slot_date)
        state["action_taken"] = action_taken
        self._send_json(state)

    def handle_create_booking(self, p):
        """Single-room booking wrapper that routes through the unified Cart Checkout engine."""
        cart_payload = {
            "creator_name": p.get("creator_name", "Karthik Subbaraj"),
            "creator_phone": p.get("creator_phone", "+91 98401 22334"),
            "creator_project": p.get("creator_project", "Feature Film Post Session"),
            "loyalty_perk_id": p.get("loyalty_perk_id"),
            "notes": p.get("notes", ""),
            "selected_date": p.get("slot_date"),
            "items": [
                {
                    "studio_id": p["studio_id"],
                    "room_id": p["room_id"],
                    "slot_date": p["slot_date"],
                    "slot_hours": p["slot_hours"],
                    "engineer_id": p.get("engineer_id"),
                    "booking_mode": p.get("booking_mode"),
                    "shift_id": p.get("shift_id"),
                    "shift_name": p.get("shift_name"),
                }
            ],
        }
        self.handle_cart_checkout(cart_payload)

    def handle_create_direct_booking(self, p):
        """
        Studio-side Direct Booking (Free & Pro tiers, 0% commission).
        Atomically creates booking, reserves room & engineer slots, and records optional advance in booking_payments.
        """
        user = self.get_current_user()
        if not user:
            self._send_json({"ok": False, "error": "Authentication required to create direct booking."}, 401)
            return
        if user.get("role") not in ("studio", "admin"):
            self._send_json({"ok": False, "error": "Forbidden: Studio staff credentials required."}, 403)
            return

        studio_id = resolve_studio_id(p.get("studio_id") or user.get("studio_id"))
        if user.get("role") == "studio":
            u_sid = resolve_studio_id(user.get("studio_id"))
            if not u_sid or studio_id != u_sid:
                self._send_json({"ok": False, "error": "Forbidden: Cannot create direct bookings for another studio."}, 403)
                return

        creator_name = (p.get("creator_name") or "").strip()
        creator_phone = (p.get("creator_phone") or "").strip()
        project_title = (p.get("project_title") or p.get("creator_project") or "Direct Studio Session").strip()
        room_id = (p.get("room_id") or "").strip()
        engineer_id = (p.get("engineer_id") or "").strip() or None
        slot_date = (p.get("slot_date") or "").strip()
        rate_mode = (p.get("rate_mode") or "hourly").strip().lower()
        is_credit_booking = 1 if p.get("is_credit_booking") else 0
        payment_due_date = (p.get("payment_due_date") or "").strip()
        booking_notes = (p.get("booking_notes") or "").strip()
        attendee_name = str(p.get("attendee_name") or "").strip()[:120]
        attendee_phone = str(p.get("attendee_phone") or "").strip()[:32]
        idempotency_key = (p.get("idempotency_key") or "").strip() or None
        selected_date = p.get("selected_date") or slot_date

        if not creator_name or not creator_phone or not room_id or not slot_date:
            self._send_json({"ok": False, "error": "creator_name, creator_phone, room_id, and slot_date are required."}, 400)
            return

        if rate_mode not in ("hourly", "package", "complimentary"):
            self._send_json({"ok": False, "error": "Invalid rate_mode. Must be hourly, package, or complimentary."}, 400)
            return

        shift_id = p.get("shift_id") or None
        shift_label = (p.get("shift_label") or p.get("shift_name") or "").strip() or None
        session_mode = (p.get("session_mode") or p.get("booking_mode") or ("shift" if (shift_id or shift_label) else "hourly")).strip()
        slot_hours = sorted([int(h) for h in (p.get("slot_hours") or [])])

        if shift_id and not slot_hours:
            for sp in SHIFT_PRESETS:
                if sp["id"] == shift_id:
                    slot_hours = sorted(sp["hours"])
                    if not shift_label:
                        shift_label = sp["name"]
                    session_mode = "shift"
                    break

        if not slot_hours:
            self._send_json({"ok": False, "error": "At least one slot hour or shift is required."}, 400)
            return

        is_overnight = (
            (shift_id == "overnight")
            or (shift_label and "overnight" in shift_label.lower())
            or (21 in slot_hours and 0 in slot_hours)
        )
        next_date_str = (datetime.strptime(slot_date, "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%d")

        advance_payment_method = (
            p.get("advance_payment_method")
            or ("complimentary" if rate_mode == "complimentary" else ("credit" if is_credit_booking else "cash"))
        ).strip().lower()
        if advance_payment_method not in ("cash", "upi", "bank_transfer", "cashfree", "credit", "complimentary"):
            self._send_json({"ok": False, "error": "Invalid advance_payment_method."}, 400)
            return

        conn = get_db()
        cur = conn.cursor()
        try:
            studio = cur.execute("SELECT * FROM studios WHERE id = ?", (studio_id,)).fetchone()
            room = cur.execute("SELECT * FROM studio_rooms WHERE id = ? AND studio_id = ?", (room_id, studio_id)).fetchone()
            if not studio or not room:
                conn.close()
                self._send_json({"ok": False, "error": "Studio or room not found."}, 404)
                return

            is_gst_reg = bool(studio["gst_registered"]) if "gst_registered" in studio.keys() else True

            if rate_mode == "complimentary":
                neg_paise = 0
                advance_paise = 0
                advance_payment_method = "complimentary"
            else:
                if p.get("negotiated_amount_paise") is not None:
                    neg_paise = int(p["negotiated_amount_paise"])
                elif p.get("negotiated_amount") is not None and str(p.get("negotiated_amount")).strip() != "":
                    neg_paise = int(round(float(p["negotiated_amount"]) * 100))
                else:
                    if session_mode == "shift":
                        if is_overnight:
                            base_inr = room["overnight_rate"] or room["full_day_rate"]
                        elif shift_id == "fullday" or (shift_label and "full day" in shift_label.lower()):
                            base_inr = room["full_day_rate"]
                        else:
                            base_inr = room["half_day_rate"]
                    else:
                        base_inr = len(slot_hours) * int(room["hourly_rate"])
                    neg_paise = int(base_inr) * 100

                if neg_paise < 0:
                    conn.close()
                    self._send_json({"ok": False, "error": "Negotiated amount cannot be negative."}, 400)
                    return

                advance_paise = int(round(float(p.get("advance_amount") or 0) * 100))
                if advance_paise < 0:
                    conn.close()
                    self._send_json({"ok": False, "error": "Advance amount cannot be negative."}, 400)
                    return

            gst_paise = round_gst_paise(neg_paise, is_gst_reg and rate_mode != "complimentary")
            gross_paise = neg_paise + gst_paise
            if advance_paise > gross_paise:
                conn.close()
                self._send_json({"ok": False, "error": "Advance amount cannot exceed total booking amount."}, 400)
                return

            if idempotency_key:
                dup = cur.execute("SELECT id FROM booking_payments WHERE idempotency_key = ?", (idempotency_key,)).fetchone()
                if dup:
                    conn.close()
                    self._send_json({"ok": False, "error": "Duplicate submission (idempotency_key already processed)."}, 409)
                    return

            # Room slot conflict check
            if is_overnight:
                taken_d1 = cur.execute(
                    "SELECT slot_hour FROM room_slots WHERE room_id = ? AND slot_date = ? AND slot_hour IN (21, 22, 23)",
                    (room_id, slot_date),
                ).fetchall()
                taken_d2 = cur.execute(
                    "SELECT slot_hour FROM room_slots WHERE room_id = ? AND slot_date = ? AND slot_hour IN (0, 1, 2, 3, 4)",
                    (room_id, next_date_str),
                ).fetchall()
                if taken_d1 or taken_d2:
                    conn.close()
                    self._send_json({"ok": False, "error": "One or more room slots are already booked or blocked."}, 409)
                    return
            else:
                placeholders = ",".join(["?"] * len(slot_hours))
                taken = cur.execute(
                    f"SELECT slot_hour FROM room_slots WHERE room_id = ? AND slot_date = ? AND slot_hour IN ({placeholders})",
                    [room_id, slot_date] + slot_hours,
                ).fetchall()
                if taken:
                    conn.close()
                    self._send_json({"ok": False, "error": "One or more room slots are already booked or blocked."}, 409)
                    return

            # Engineer conflict check
            if engineer_id:
                req_pairs = (
                    [(slot_date, h) for h in [21, 22, 23]] + [(next_date_str, h) for h in [0, 1, 2, 3, 4]]
                    if is_overnight
                    else [(slot_date, h) for h in slot_hours]
                )
                eng_bks = cur.execute(
                    "SELECT id, booking_date, slot_hours_json, shift_name FROM bookings WHERE engineer_id = ? AND status NOT IN ('cancelled', 'no_show') AND COALESCE(session_status, 'scheduled') != 'cancelled'",
                    (engineer_id,),
                ).fetchall()
                for eb in eng_bks:
                    eb_date = eb["booking_date"]
                    eb_hours = json.loads(eb["slot_hours_json"])
                    eb_next_date = (datetime.strptime(eb_date, "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%d")
                    is_eb_overnight = (eb["shift_name"] and "overnight" in eb["shift_name"].lower()) or (21 in eb_hours and 0 in eb_hours)
                    for h in eb_hours:
                        eb_pair = (eb_next_date, h) if (is_eb_overnight and h < 12) else (eb_date, h)
                        if eb_pair in req_pairs:
                            conn.close()
                            self._send_json({"ok": False, "error": "Selected engineer is already booked for overlapping hours."}, 409)
                            return

            now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
            ts_part = int(datetime.now().timestamp() * 1000) % 1000000
            bk_id = f"bk-dir-{ts_part}-{random.randint(100, 999)}"
            bk_code = f"DIR-{random.randint(1000, 9999)}"
            pin = f"{random.randint(1000, 9999)}"
            pay_status = derive_payment_status(
                gross_paise,
                advance_paise,
                payment_due_date,
                rate_mode,
                has_advance_only=(advance_paise > 0),
            )
            est_inr = neg_paise // 100
            adv_inr = advance_paise // 100
            booking_type = "complimentary" if rate_mode == "complimentary" else ("package" if rate_mode == "package" else "hourly")

            cur.execute(
                """
                INSERT INTO bookings (
                    id, booking_code, order_group_id, studio_id, room_id, room_name,
                    creator_name, creator_phone, creator_project, booking_date,
                    slot_hours_json, booking_type, status,
                    subtotal_amount, discount_amount, estimated_amount, token_amount,
                    token_payment_status, payout_status, advance_paid, notes, created_at,
                    check_in_pin, checked_in, delivery_mode, engineer_id, booking_mode, shift_name,
                    booking_source, session_status, payment_status, delivery_status,
                    advance_payment_method, is_credit_booking, payment_due_date,
                    created_by_user_id, rate_mode, negotiated_amount_paise, booking_notes,
                    attendee_name, attendee_phone
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    bk_id,
                    bk_code,
                    None,
                    studio_id,
                    room_id,
                    room["name"],
                    creator_name,
                    creator_phone,
                    project_title,
                    slot_date,
                    json.dumps(slot_hours),
                    booking_type,
                    "confirmed",
                    est_inr,
                    0,
                    est_inr,
                    adv_inr,
                    "paid_direct" if advance_paise > 0 else "direct_unpaid",
                    "settled_to_studio",
                    adv_inr,
                    "",
                    now_str,
                    pin,
                    0,
                    "cloud_link",
                    engineer_id,
                    session_mode,
                    shift_label,
                    "direct",
                    "scheduled",
                    pay_status,
                    "pending",
                    advance_payment_method,
                    is_credit_booking,
                    payment_due_date,
                    user["id"],
                    rate_mode,
                    neg_paise,
                    booking_notes,
                    attendee_name,
                    attendee_phone,
                ),
            )

            # Reserve room slots atomically
            if is_overnight:
                for h in [21, 22, 23]:
                    cur.execute(
                        "INSERT INTO room_slots (studio_id, room_id, slot_date, slot_hour, status, booking_id, blocked_reason, updated_by) VALUES (?, ?, ?, ?, 'booked', ?, ?, 'studio')",
                        (studio_id, room_id, slot_date, h, bk_id, f"Direct: {project_title}"),
                    )
                for h in [0, 1, 2, 3, 4]:
                    cur.execute(
                        "INSERT INTO room_slots (studio_id, room_id, slot_date, slot_hour, status, booking_id, blocked_reason, updated_by) VALUES (?, ?, ?, ?, 'booked', ?, ?, 'studio')",
                        (studio_id, room_id, next_date_str, h, bk_id, f"Direct: {project_title}"),
                    )
            else:
                for h in slot_hours:
                    cur.execute(
                        "INSERT INTO room_slots (studio_id, room_id, slot_date, slot_hour, status, booking_id, blocked_reason, updated_by) VALUES (?, ?, ?, ?, 'booked', ?, ?, 'studio')",
                        (studio_id, room_id, slot_date, h, bk_id, f"Direct: {project_title}"),
                    )

            if advance_paise > 0:
                pmt_id = f"bp-dir-{ts_part}-{random.randint(100, 999)}"
                cur.execute(
                    """
                    INSERT INTO booking_payments (
                        id, booking_id, amount_paise, payment_method,
                        transaction_reference, recorded_by, payment_source,
                        idempotency_key, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        pmt_id,
                        bk_id,
                        advance_paise,
                        advance_payment_method,
                        (p.get("transaction_reference") or f"DIR-ADV-{bk_code}").strip(),
                        user["id"],
                        "direct_advance",
                        idempotency_key or f"direct_adv:{bk_id}",
                        now_str,
                    ),
                )

            quotation_id = (p.get("quotation_id") or "").strip()
            if quotation_id:
                cur.execute(
                    """
                    UPDATE studio_quotations
                    SET status = 'converted',
                        converted_booking_id = ?,
                        updated_at = ?
                    WHERE id = ? AND studio_id = ?
                    """,
                    (bk_id, now_str, quotation_id, studio_id),
                )

            conn.commit()
        except Exception as e:
            conn.rollback()
            conn.close()
            self._send_json({"ok": False, "error": f"Failed to create direct booking: {e}"}, 500)
            return

        conn.close()
        state = build_state_payload(selected_date, current_user=user)
        state["ok"] = True
        state["created_booking_id"] = bk_id
        state["created_booking_code"] = bk_code
        self._send_json(state, 200)

    def handle_update_booking_tracking(self, p):
        """
        Independent 3-axis tracking (Session / Payment / Delivery) + offline ledger payments with strict RBAC & tenant isolation.
        """
        user = self.get_current_user()
        if not user:
            self._send_json({"ok": False, "error": "Authentication required."}, 401)
            return
        if user.get("role") not in ("studio", "admin"):
            self._send_json({"ok": False, "error": "Forbidden: Studio staff credentials required."}, 403)
            return

        booking_id = (p.get("booking_id") or "").strip()
        if not booking_id:
            self._send_json({"ok": False, "error": "Missing booking_id."}, 400)
            return

        selected_date = p.get("selected_date")
        is_owner = (user.get("role") == "admin") or ((user.get("staff_role") or "owner").strip().lower() == "owner")
        owner_authorized = bool(p.get("owner_authorized"))

        conn = get_db()
        cur = conn.cursor()
        bk_row = cur.execute("SELECT * FROM bookings WHERE id = ?", (booking_id,)).fetchone()
        if not bk_row:
            conn.close()
            self._send_json({"ok": False, "error": "Booking not found."}, 404)
            return

        bk = dict(bk_row)
        if user.get("role") == "studio":
            u_sid = resolve_studio_id(user.get("studio_id"))
            b_sid = resolve_studio_id(bk.get("studio_id"))
            if not u_sid or u_sid != b_sid:
                conn.close()
                self._send_json({"ok": False, "error": "Forbidden: Cross-studio access denied."}, 403)
                return

        studio = cur.execute("SELECT gst_registered FROM studios WHERE id = ?", (bk["studio_id"],)).fetchone()
        is_gst_reg = bool(studio["gst_registered"]) if (studio and "gst_registered" in studio.keys()) else True

        pmt_rows = [
            dict(r)
            for r in cur.execute("SELECT * FROM booking_payments WHERE booking_id = ? ORDER BY created_at ASC, id ASC", (booking_id,)).fetchall()
        ]
        fin = compute_booking_financials(bk, is_gst_reg, pmt_rows)

        new_session_status = bk.get("session_status") or "scheduled"
        new_delivery_status = bk.get("delivery_status") or "pending"
        new_legacy_status = bk.get("status") or "confirmed"
        new_checked_in = int(bk.get("checked_in") or 0)
        new_neg_paise = bk.get("negotiated_amount_paise")
        new_est_amount = int(bk.get("estimated_amount") or 0)
        new_booking_notes = bk.get("booking_notes") or ""
        new_due_date = bk.get("payment_due_date") or ""
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

        # 1. Negotiated amount change (Owner only)
        if "negotiated_amount_paise" in p or "negotiated_amount" in p:
            if not is_owner and not owner_authorized:
                conn.close()
                self._send_json({"ok": False, "error": "Forbidden: Only Studio Owner can modify negotiated price."}, 403)
                return
            if p.get("negotiated_amount_paise") is not None:
                upd_neg = int(p["negotiated_amount_paise"])
            else:
                upd_neg = int(round(float(p["negotiated_amount"]) * 100))
            if upd_neg < 0:
                conn.close()
                self._send_json({"ok": False, "error": "Negotiated amount cannot be negative."}, 400)
                return
            new_neg_paise = upd_neg
            new_est_amount = upd_neg // 100
            bk["negotiated_amount_paise"] = new_neg_paise
            bk["estimated_amount"] = new_est_amount
            fin = compute_booking_financials(bk, is_gst_reg, pmt_rows)

        # 2. Notes & due date
        if "booking_notes" in p and p["booking_notes"] is not None:
            new_booking_notes = str(p["booking_notes"]).strip()
        if "payment_due_date" in p and p["payment_due_date"] is not None:
            new_due_date = str(p["payment_due_date"]).strip()
            bk["payment_due_date"] = new_due_date

        # 3. Check-in (with PIN, Owner bypass for direct bookings, or remote-enabled studio)
        studio_remote_row = cur.execute("SELECT allow_remote_sessions FROM studios WHERE id = ?", (bk["studio_id"],)).fetchone()
        studio_allows_remote = bool(studio_remote_row and int(studio_remote_row["allow_remote_sessions"] or 0) == 1)
        if p.get("action") == "check_in" or p.get("session_status") == "checked_in":
            if p.get("bypass_pin"):
                if not studio_allows_remote and (bk.get("booking_source") or "marketplace") != "direct":
                    conn.close()
                    self._send_json({"ok": False, "error": "PIN bypass is only permitted for Direct bookings or remote-enabled studios."}, 400)
                    return
                if not is_owner and not owner_authorized:
                    conn.close()
                    self._send_json({"ok": False, "error": "Forbidden: Only Studio Owner can bypass check-in PIN."}, 403)
                    return
                if owner_authorized and not is_owner:
                    new_booking_notes = f"{new_booking_notes}\n[Audit: PIN bypass owner-authorized by {user['id']} at {now_str}]".strip()
            elif p.get("pin") is not None:
                entered_pin = str(p.get("pin") or "").strip()
                if entered_pin != str(bk.get("check_in_pin") or "").strip():
                    conn.close()
                    self._send_json({"ok": False, "error": "Invalid Check-In PIN."}, 400)
                    return
            new_checked_in = 1
            new_session_status = "checked_in"
            if new_legacy_status == "requested":
                new_legacy_status = "checked_in"

        # 4. Session status transitions
        if "session_status" in p and p["session_status"]:
            req_sess = str(p["session_status"]).strip().lower()
            if req_sess not in ("scheduled", "checked_in", "in_progress", "completed", "cancelled"):
                conn.close()
                self._send_json({"ok": False, "error": "Invalid session_status."}, 400)
                return
            new_session_status = req_sess
            if req_sess == "cancelled":
                new_legacy_status = "cancelled"
                cur.execute("DELETE FROM room_slots WHERE booking_id = ?", (booking_id,))

        # 5. Delivery status transitions
        if "delivery_status" in p and p["delivery_status"]:
            req_deliv = str(p["delivery_status"]).strip().lower()
            if req_deliv not in ("pending", "ready", "protected", "released", "withheld"):
                conn.close()
                self._send_json({"ok": False, "error": "Invalid delivery_status."}, 400)
                return
            if req_deliv == "released" and fin["payment_status"] != "paid" and (bk.get("is_credit_booking") or bk.get("booking_source") == "direct"):
                if not is_owner and not owner_authorized:
                    conn.close()
                    self._send_json({"ok": False, "error": "Forbidden: Only Studio Owner can release unpaid credit deliveries."}, 403)
                    return
            new_delivery_status = req_deliv

        # 6. Payment reversal (Owner only)
        if p.get("reverse_payment_id"):
            if not is_owner and not owner_authorized:
                conn.close()
                self._send_json({"ok": False, "error": "Forbidden: Only Studio Owner can reverse payments."}, 403)
                return
            idem_key = (p.get("idempotency_key") or "").strip()
            if not idem_key:
                conn.close()
                self._send_json({"ok": False, "error": "idempotency_key is required for payment reversal."}, 400)
                return
            dup = cur.execute("SELECT id FROM booking_payments WHERE idempotency_key = ?", (idem_key,)).fetchone()
            if dup:
                conn.close()
                self._send_json({"ok": False, "error": "Duplicate payment reversal (idempotency_key already processed)."}, 409)
                return
            orig = cur.execute(
                "SELECT * FROM booking_payments WHERE id = ? AND booking_id = ?",
                (p["reverse_payment_id"], booking_id),
            ).fetchone()
            if not orig:
                conn.close()
                self._send_json({"ok": False, "error": "Original payment record not found."}, 404)
                return
            rev_id = f"bp-rev-{int(datetime.now().timestamp() * 1000) % 1000000}-{random.randint(100, 999)}"
            cur.execute(
                """
                INSERT INTO booking_payments (
                    id, booking_id, amount_paise, payment_method,
                    transaction_reference, recorded_by, payment_source,
                    idempotency_key, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    rev_id,
                    booking_id,
                    -abs(int(orig["amount_paise"])),
                    orig["payment_method"],
                    f"REV-{orig['id']}",
                    user["id"],
                    "offline_record",
                    idem_key,
                    now_str,
                ),
            )

        # 7. Record offline payment (Owner & Engineer)
        has_payment_input = (
            p.get("payment_amount") is not None
            or p.get("payment_amount_paise") is not None
            or p.get("amount") is not None
        )
        if has_payment_input:
            idem_key = (p.get("idempotency_key") or "").strip()
            if not idem_key:
                conn.close()
                self._send_json({"ok": False, "error": "idempotency_key is required when recording a payment."}, 400)
                return
            dup = cur.execute("SELECT id FROM booking_payments WHERE idempotency_key = ?", (idem_key,)).fetchone()
            if dup:
                conn.close()
                self._send_json({"ok": False, "error": "Duplicate payment submission (idempotency_key already processed)."}, 409)
                return

            if p.get("payment_amount_paise") is not None:
                new_paise = int(p["payment_amount_paise"])
            else:
                raw_amt = p.get("payment_amount") if p.get("payment_amount") is not None else p.get("amount")
                new_paise = int(round(float(raw_amt) * 100))

            if new_paise <= 0:
                conn.close()
                self._send_json({"ok": False, "error": "Payment amount must be greater than zero."}, 400)
                return

            pmt_rows_curr = [
                dict(r)
                for r in cur.execute("SELECT * FROM booking_payments WHERE booking_id = ?", (booking_id,)).fetchall()
            ]
            curr_fin = compute_booking_financials(bk, is_gst_reg, pmt_rows_curr)
            if curr_fin["paid_paise"] + new_paise > curr_fin["gross_paise"]:
                conn.close()
                self._send_json(
                    {
                        "ok": False,
                        "error": f"Overpayment rejected: remaining balance is ₹{curr_fin['remaining_paise'] / 100:.2f}.",
                    },
                    400,
                )
                return

            pmt_method = (p.get("payment_method") or "cash").strip().lower()
            if pmt_method not in ("cash", "upi", "bank_transfer", "cashfree", "credit", "complimentary"):
                conn.close()
                self._send_json({"ok": False, "error": "Invalid payment_method."}, 400)
                return

            pmt_id = f"bp-off-{int(datetime.now().timestamp() * 1000) % 1000000}-{random.randint(100, 999)}"
            cur.execute(
                """
                INSERT INTO booking_payments (
                    id, booking_id, amount_paise, payment_method,
                    transaction_reference, recorded_by, payment_source,
                    idempotency_key, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    pmt_id,
                    booking_id,
                    new_paise,
                    pmt_method,
                    (p.get("transaction_reference") or "").strip(),
                    user["id"],
                    "offline_record",
                    idem_key,
                    now_str,
                ),
            )

        # Recompute authoritative payment_status from ledger
        final_pmt_rows = [
            dict(r)
            for r in cur.execute("SELECT * FROM booking_payments WHERE booking_id = ?", (booking_id,)).fetchall()
        ]
        final_fin = compute_booking_financials(bk, is_gst_reg, final_pmt_rows)
        new_advance_paid = final_fin["paid_paise"] // 100

        cur.execute(
            """
            UPDATE bookings
            SET status = ?,
                checked_in = ?,
                session_status = ?,
                payment_status = ?,
                delivery_status = ?,
                negotiated_amount_paise = ?,
                estimated_amount = ?,
                advance_paid = ?,
                payment_due_date = ?,
                booking_notes = ?
            WHERE id = ?
            """,
            (
                new_legacy_status,
                new_checked_in,
                new_session_status,
                final_fin["payment_status"],
                new_delivery_status,
                new_neg_paise,
                new_est_amount,
                new_advance_paid,
                new_due_date,
                new_booking_notes,
                booking_id,
            ),
        )
        conn.commit()
        conn.close()

        state = build_state_payload(selected_date or bk["booking_date"], current_user=user)
        state["ok"] = True
        state["updated_booking_id"] = booking_id
        self._send_json(state, 200)

    def handle_studio_pending_payments(self, parsed):
        """Server-computed Pending Payments Ledger in integer paise with strict tenant isolation."""
        user = self.get_current_user()
        if not user:
            self._send_json({"ok": False, "error": "Authentication required."}, 401)
            return
        if user.get("role") not in ("studio", "admin"):
            self._send_json({"ok": False, "error": "Forbidden: Studio staff credentials required."}, 403)
            return
        if user.get("role") == "studio" and (user.get("staff_role") or "").strip().lower() == "engineer":
            self._send_json({"ok": False, "error": "Forbidden: Only Studio Owner can view pending payment totals."}, 403)
            return

        qs = urllib.parse.parse_qs(parsed.query)
        req_studio_id = resolve_studio_id(qs.get("studio_id", [None])[0] or user.get("studio_id"))
        if user.get("role") == "studio":
            u_sid = resolve_studio_id(user.get("studio_id"))
            if not u_sid or req_studio_id != u_sid:
                self._send_json({"ok": False, "error": "Forbidden: Cross-studio ledger access denied."}, 403)
                return

        if not req_studio_id:
            self._send_json({"ok": False, "error": "Missing studio_id."}, 400)
            return

        conn = get_db()
        cur = conn.cursor()
        studio = cur.execute("SELECT * FROM studios WHERE id = ?", (req_studio_id,)).fetchone()
        if not studio:
            conn.close()
            self._send_json({"ok": False, "error": "Studio not found."}, 404)
            return
        if not studio_has_pro(studio):
            conn.close()
            self._send_json({"ok": False, "code": "pro_required", "error": "Pending Payments Ledger requires Evostudio Pro."}, 403)
            return
        is_gst_reg = bool(studio["gst_registered"]) if "gst_registered" in studio.keys() else True

        today_str = datetime.now().strftime("%Y-%m-%d")
        today_dt = datetime.strptime(today_str, "%Y-%m-%d")
        seven_days_str = (today_dt + timedelta(days=7)).strftime("%Y-%m-%d")
        month_prefix = today_str[:7]

        bks = [
            dict(r)
            for r in cur.execute("SELECT * FROM bookings WHERE studio_id = ?", (req_studio_id,)).fetchall()
        ]
        pmts_by_bk = {}
        collected_this_month_paise = 0
        for pr in cur.execute(
            """
            SELECT bp.*
            FROM booking_payments bp
            JOIN bookings b ON b.id = bp.booking_id
            WHERE b.studio_id = ?
            ORDER BY bp.created_at ASC, bp.id ASC
            """,
            (req_studio_id,),
        ).fetchall():
            pd = dict(pr)
            pmts_by_bk.setdefault(pd["booking_id"], []).append(pd)
            if str(pd.get("created_at") or "")[:7] == month_prefix:
                collected_this_month_paise += int(pd.get("amount_paise") or 0)

        last_rem_map = {}
        for rr in cur.execute(
            "SELECT booking_id, sent_at FROM payment_reminders WHERE studio_id = ? ORDER BY sent_at ASC",
            (req_studio_id,),
        ).fetchall():
            last_rem_map[rr["booking_id"]] = rr["sent_at"]

        total_outstanding_paise = 0
        overdue_paise = 0
        due_soon_paise = 0
        overdue_count = 0
        unpaid_booking_count = 0
        items = []

        for bk in bks:
            legacy_st = (bk.get("status") or "").lower()
            sess_st = (bk.get("session_status") or "scheduled").lower()
            rate_mode = (bk.get("rate_mode") or "hourly").lower()
            if legacy_st in ("cancelled", "no_show") or sess_st == "cancelled" or rate_mode == "complimentary":
                continue

            pmt_rows = pmts_by_bk.get(bk["id"], [])
            fin = compute_booking_financials(bk, is_gst_reg, pmt_rows)
            bal_paise = fin["remaining_paise"]
            if bal_paise <= 0:
                continue

            total_outstanding_paise += bal_paise
            unpaid_booking_count += 1

            due_date = (bk.get("payment_due_date") or "").strip()
            days_overdue = 0
            if due_date:
                try:
                    due_dt = datetime.strptime(due_date[:10], "%Y-%m-%d")
                    if due_date[:10] < today_str:
                        days_overdue = (today_dt - due_dt).days
                        overdue_paise += bal_paise
                        overdue_count += 1
                    elif due_date[:10] <= seven_days_str:
                        due_soon_paise += bal_paise
                except ValueError:
                    pass

            items.append(
                {
                    "booking_id": bk["id"],
                    "booking_code": bk.get("booking_code") or "",
                    "creator_name": bk.get("creator_name") or "",
                    "creator_phone": bk.get("creator_phone") or "",
                    "project_title": bk.get("creator_project") or "",
                    "booking_source": bk.get("booking_source") or "marketplace",
                    "room_name": bk.get("room_name") or "",
                    "slot_date": bk.get("booking_date") or "",
                    "payment_due_date": due_date,
                    "subtotal_paise": fin["subtotal_paise"],
                    "gst_paise": fin["gst_paise"],
                    "gross_total_paise": fin["gross_paise"],
                    "paid_paise": fin["paid_paise"],
                    "balance_due_paise": bal_paise,
                    "payment_status": fin["payment_status"],
                    "days_overdue": days_overdue,
                    "is_credit_booking": bool(bk.get("is_credit_booking", 0)),
                    "last_reminded_at": last_rem_map.get(bk["id"]),
                    "pay_link": f"{PUBLIC_BASE_URL}/pay.html?token={generate_pay_link_token(bk['id'], req_studio_id)}",
                    "payments": pmt_rows,
                }
            )

        items.sort(
            key=lambda x: (
                0 if x["days_overdue"] > 0 else 1,
                -x["days_overdue"],
                x["payment_due_date"] or "9999-99-99",
                x["slot_date"] or "9999-99-99",
            )
        )
        conn.close()
        self._send_json(
            {
                "ok": True,
                "studio_id": req_studio_id,
                "studio_name": studio["name"],
                "summary": {
                    "total_outstanding_paise": total_outstanding_paise,
                    "overdue_paise": overdue_paise,
                    "due_soon_paise": due_soon_paise,
                    "collected_this_month_paise": collected_this_month_paise,
                    "overdue_count": overdue_count,
                    "unpaid_booking_count": unpaid_booking_count,
                },
                "items": items,
            },
            200,
        )

    def handle_record_payment_reminder(self, p):
        """Log a WhatsApp/SMS payment reminder sent by studio staff."""
        user = self.get_current_user()
        if not user:
            self._send_json({"ok": False, "error": "Authentication required."}, 401)
            return
        if user.get("role") not in ("studio", "admin"):
            self._send_json({"ok": False, "error": "Forbidden: Studio staff credentials required."}, 403)
            return

        booking_id = (p.get("booking_id") or "").strip()
        channel = (p.get("channel") or "whatsapp").strip().lower()
        if not booking_id:
            self._send_json({"ok": False, "error": "Missing booking_id."}, 400)
            return

        conn = get_db()
        cur = conn.cursor()
        bk = cur.execute("SELECT id, studio_id FROM bookings WHERE id = ?", (booking_id,)).fetchone()
        if not bk:
            conn.close()
            self._send_json({"ok": False, "error": "Booking not found."}, 404)
            return

        if user.get("role") == "studio":
            u_sid = resolve_studio_id(user.get("studio_id"))
            b_sid = resolve_studio_id(bk["studio_id"])
            if not u_sid or u_sid != b_sid:
                conn.close()
                self._send_json({"ok": False, "error": "Forbidden: Cross-studio access denied."}, 403)
                return

        st_row = cur.execute("SELECT * FROM studios WHERE id = ?", (bk["studio_id"],)).fetchone()
        if not studio_has_pro(st_row):
            conn.close()
            self._send_json({"ok": False, "code": "pro_required", "error": "WhatsApp Payment Reminders require Evostudio Pro."}, 403)
            return

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        rem_id = f"rem-{int(datetime.now().timestamp() * 1000) % 1000000}-{random.randint(100, 999)}"
        cur.execute(
            """
            INSERT INTO payment_reminders (id, booking_id, studio_id, channel, sent_by, sent_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (rem_id, booking_id, bk["studio_id"], channel, user["id"], now_str),
        )
        conn.commit()
        conn.close()
        self._send_json(
            {
                "ok": True,
                "id": rem_id,
                "booking_id": booking_id,
                "last_reminded_at": now_str,
            },
            200,
        )

    def _build_studio_customers_data(self, cur, studio_id):
        """Aggregate non-cancelled bookings by 10-digit phone and join studio_customers metadata."""
        studio = cur.execute("SELECT id, name, gst_registered FROM studios WHERE id = ?", (studio_id,)).fetchone()
        if not studio:
            return None, None
        is_gst_reg = bool(studio["gst_registered"]) if "gst_registered" in studio.keys() else True
        today_str = datetime.now().strftime("%Y-%m-%d")

        meta_by_phone = {}
        for mr in cur.execute("SELECT * FROM studio_customers WHERE studio_id = ?", (studio_id,)).fetchall():
            md = dict(mr)
            meta_by_phone[md["phone_10"]] = md

        pmts_by_bk = {}
        for pr in cur.execute(
            """
            SELECT bp.*
            FROM booking_payments bp
            JOIN bookings b ON b.id = bp.booking_id
            WHERE b.studio_id = ?
            ORDER BY bp.created_at ASC, bp.id ASC
            """,
            (studio_id,),
        ).fetchall():
            pd = dict(pr)
            pmts_by_bk.setdefault(pd["booking_id"], []).append(pd)

        customers = {}
        bks = [
            dict(r)
            for r in cur.execute(
                "SELECT * FROM bookings WHERE studio_id = ? ORDER BY booking_date DESC, created_at DESC",
                (studio_id,),
            ).fetchall()
        ]

        for bk in bks:
            legacy_st = (bk.get("status") or "").lower()
            sess_st = (bk.get("session_status") or "scheduled").lower()
            if legacy_st in ("cancelled", "no_show") or sess_st == "cancelled":
                continue

            phone_10 = normalize_phone(bk.get("creator_phone") or "")
            if not phone_10:
                continue

            pmt_rows = pmts_by_bk.get(bk["id"], [])
            fin = compute_booking_financials(bk, is_gst_reg, pmt_rows)
            due_date = (bk.get("payment_due_date") or "").strip()
            is_overdue = bool(fin["remaining_paise"] > 0 and due_date and due_date[:10] < today_str)

            cust = customers.get(phone_10)
            if not cust:
                meta = meta_by_phone.get(phone_10, {})
                cust = {
                    "phone_10": phone_10,
                    "display_name": meta.get("display_name") or bk.get("creator_name") or "",
                    "company_name": meta.get("company_name") or "",
                    "gstin": meta.get("gstin") or "",
                    "credit_limit_paise": int(meta.get("credit_limit_paise") or 0),
                    "default_payment_terms_days": int(meta.get("default_payment_terms_days") or 0),
                    "internal_notes": meta.get("internal_notes") or "",
                    "total_bookings": 0,
                    "direct_bookings": 0,
                    "marketplace_bookings": 0,
                    "total_billed_paise": 0,
                    "total_paid_paise": 0,
                    "outstanding_paise": 0,
                    "overdue_paise": 0,
                    "last_session_date": "",
                    "over_credit_limit": False,
                    "projects": [],
                    "bookings": [],
                    "payments": [],
                }
                customers[phone_10] = cust

            if not cust["display_name"] and bk.get("creator_name"):
                cust["display_name"] = bk["creator_name"]

            src = (bk.get("booking_source") or "marketplace").lower()
            cust["total_bookings"] += 1
            if src == "direct":
                cust["direct_bookings"] += 1
            else:
                cust["marketplace_bookings"] += 1

            cust["total_billed_paise"] += fin["gross_paise"]
            cust["total_paid_paise"] += fin["paid_paise"]
            cust["outstanding_paise"] += fin["remaining_paise"]
            if is_overdue:
                cust["overdue_paise"] += fin["remaining_paise"]

            bdate = bk.get("booking_date") or ""
            if bdate and bdate > cust["last_session_date"]:
                cust["last_session_date"] = bdate

            proj = bk.get("creator_project") or ""
            if proj and proj not in cust["projects"]:
                cust["projects"].append(proj)

            cust["bookings"].append(
                {
                    "id": bk["id"],
                    "booking_code": bk.get("booking_code") or "",
                    "project_title": proj,
                    "room_name": bk.get("room_name") or "",
                    "slot_date": bdate,
                    "booking_source": src,
                    "session_status": sess_st,
                    "payment_status": fin["payment_status"],
                    "subtotal_paise": fin["subtotal_paise"],
                    "gst_paise": fin["gst_paise"],
                    "gross_total_paise": fin["gross_paise"],
                    "paid_paise": fin["paid_paise"],
                    "balance_due_paise": fin["remaining_paise"],
                    "payment_due_date": due_date,
                }
            )
            for pm in pmt_rows:
                cust["payments"].append(
                    {
                        **pm,
                        "booking_code": bk.get("booking_code") or "",
                    }
                )

        # Include studio_customers rows with 0 active bookings too
        for phone_10, meta in meta_by_phone.items():
            if phone_10 not in customers:
                customers[phone_10] = {
                    "phone_10": phone_10,
                    "display_name": meta.get("display_name") or "",
                    "company_name": meta.get("company_name") or "",
                    "gstin": meta.get("gstin") or "",
                    "credit_limit_paise": int(meta.get("credit_limit_paise") or 0),
                    "default_payment_terms_days": int(meta.get("default_payment_terms_days") or 0),
                    "internal_notes": meta.get("internal_notes") or "",
                    "total_bookings": 0,
                    "direct_bookings": 0,
                    "marketplace_bookings": 0,
                    "total_billed_paise": 0,
                    "total_paid_paise": 0,
                    "outstanding_paise": 0,
                    "overdue_paise": 0,
                    "last_session_date": "",
                    "over_credit_limit": False,
                    "projects": [],
                    "bookings": [],
                    "payments": [],
                }

        for cust in customers.values():
            lim = cust["credit_limit_paise"]
            cust["over_credit_limit"] = bool(lim > 0 and cust["outstanding_paise"] > lim)
            cust["payments"].sort(key=lambda x: str(x.get("created_at") or ""), reverse=True)

        return studio, customers

    def handle_studio_customers(self, parsed):
        """GET /api/studio/customers — Customer Directory with credit & payment metrics."""
        user = self.get_current_user()
        if not user:
            self._send_json({"ok": False, "error": "Authentication required."}, 401)
            return
        if user.get("role") not in ("studio", "admin"):
            self._send_json({"ok": False, "error": "Forbidden: Studio staff credentials required."}, 403)
            return

        qs = urllib.parse.parse_qs(parsed.query)
        req_studio_id = resolve_studio_id(qs.get("studio_id", [None])[0] or user.get("studio_id"))
        if user.get("role") == "studio":
            u_sid = resolve_studio_id(user.get("studio_id"))
            if not u_sid or req_studio_id != u_sid:
                self._send_json({"ok": False, "error": "Forbidden: Cross-studio access denied."}, 403)
                return

        if not req_studio_id:
            self._send_json({"ok": False, "error": "Missing studio_id."}, 400)
            return

        q = (qs.get("q", [""])[0] or "").strip().lower()
        filt = (qs.get("filter", ["all"])[0] or "all").strip().lower()

        conn = get_db()
        cur = conn.cursor()
        studio, customers_map = self._build_studio_customers_data(cur, req_studio_id)
        conn.close()
        if not studio:
            self._send_json({"ok": False, "error": "Studio not found."}, 404)
            return

        items = []
        for cust in customers_map.values():
            if q:
                hay = " ".join(
                    [
                        cust["display_name"],
                        cust["phone_10"],
                        cust["company_name"],
                        cust["gstin"],
                        " ".join(cust["projects"]),
                    ]
                ).lower()
                if q not in hay:
                    continue
            if filt == "with_balance" and cust["outstanding_paise"] <= 0:
                continue
            if filt == "overdue" and cust["overdue_paise"] <= 0:
                continue
            if filt == "repeat" and cust["total_bookings"] < 2:
                continue

            summary_item = {k: v for k, v in cust.items() if k not in ("bookings", "payments", "projects")}
            items.append(summary_item)

        items.sort(
            key=lambda x: (
                0 if x["overdue_paise"] > 0 else 1,
                -x["outstanding_paise"],
                -x["total_billed_paise"],
            )
        )
        is_engineer = user.get("role") == "studio" and (user.get("staff_role") or "").strip().lower() == "engineer"
        if is_engineer:
            for item in items:
                for fin_key in ("total_billed_paise", "total_paid_paise", "outstanding_paise", "overdue_paise", "credit_limit_paise"):
                    item.pop(fin_key, None)
        self._send_json({"ok": True, "studio_id": req_studio_id, "customers": items}, 200)

    def handle_studio_customer_detail(self, parsed):
        """GET /api/studio/customer-detail?phone=<phone> — Full profile, bookings & payments timeline."""
        user = self.get_current_user()
        if not user:
            self._send_json({"ok": False, "error": "Authentication required."}, 401)
            return
        if user.get("role") not in ("studio", "admin"):
            self._send_json({"ok": False, "error": "Forbidden: Studio staff credentials required."}, 403)
            return

        qs = urllib.parse.parse_qs(parsed.query)
        req_studio_id = resolve_studio_id(qs.get("studio_id", [None])[0] or user.get("studio_id"))
        if user.get("role") == "studio":
            u_sid = resolve_studio_id(user.get("studio_id"))
            if not u_sid or req_studio_id != u_sid:
                self._send_json({"ok": False, "error": "Forbidden: Cross-studio access denied."}, 403)
                return

        phone_10 = normalize_phone(qs.get("phone", [""])[0] or "")
        if not phone_10:
            self._send_json({"ok": False, "error": "Missing or invalid phone parameter."}, 400)
            return

        conn = get_db()
        cur = conn.cursor()
        studio, customers_map = self._build_studio_customers_data(cur, req_studio_id)
        conn.close()
        if not studio:
            self._send_json({"ok": False, "error": "Studio not found."}, 404)
            return

        cust = customers_map.get(phone_10)
        if not cust:
            self._send_json({"ok": False, "error": "Customer not found for this studio."}, 404)
            return

        is_engineer = user.get("role") == "studio" and (user.get("staff_role") or "").strip().lower() == "engineer"
        if is_engineer:
            cust = dict(cust)
            for fin_key in ("total_billed_paise", "total_paid_paise", "outstanding_paise", "overdue_paise", "credit_limit_paise"):
                cust.pop(fin_key, None)
        self._send_json({"ok": True, "studio_id": req_studio_id, "customer": cust}, 200)

    def handle_studio_customers_update(self, p):
        """POST /api/studio/customers/update — Save customer CRM metadata (Owner-only for credit limit/terms)."""
        user = self.get_current_user()
        if not user:
            self._send_json({"ok": False, "error": "Authentication required."}, 401)
            return
        if user.get("role") not in ("studio", "admin"):
            self._send_json({"ok": False, "error": "Forbidden: Studio staff credentials required."}, 403)
            return

        studio_id = resolve_studio_id(p.get("studio_id") or user.get("studio_id"))
        if user.get("role") == "studio":
            u_sid = resolve_studio_id(user.get("studio_id"))
            if not u_sid or studio_id != u_sid:
                self._send_json({"ok": False, "error": "Forbidden: Cross-studio access denied."}, 403)
                return

        phone_10 = normalize_phone(p.get("phone") or p.get("phone_10") or "")
        if len(phone_10) < 10:
            self._send_json({"ok": False, "error": "Valid 10-digit phone number is required."}, 400)
            return

        is_owner = (user.get("role") == "admin") or ((user.get("staff_role") or "owner").strip().lower() == "owner")
        if ("credit_limit_paise" in p or "default_payment_terms_days" in p) and not is_owner:
            self._send_json({"ok": False, "error": "Forbidden: Only Studio Owner can modify credit limit or payment terms."}, 403)
            return

        conn = get_db()
        cur = conn.cursor()
        st_row = cur.execute("SELECT * FROM studios WHERE id = ?", (studio_id,)).fetchone()
        if ("credit_limit_paise" in p and int(p.get("credit_limit_paise") or 0) > 0) and not studio_has_pro(st_row):
            conn.close()
            self._send_json({"ok": False, "code": "pro_required", "error": "Credit Limit Controls require Evostudio Pro."}, 403)
            return
        existing = cur.execute(
            "SELECT * FROM studio_customers WHERE studio_id = ? AND phone_10 = ?",
            (studio_id, phone_10),
        ).fetchone()
        ex = dict(existing) if existing else {}

        display_name = str(p.get("display_name") if p.get("display_name") is not None else ex.get("display_name", "")).strip()
        company_name = str(p.get("company_name") if p.get("company_name") is not None else ex.get("company_name", "")).strip()
        gstin = str(p.get("gstin") if p.get("gstin") is not None else ex.get("gstin", "")).strip().upper()
        internal_notes = str(p.get("internal_notes") if p.get("internal_notes") is not None else ex.get("internal_notes", "")).strip()
        credit_limit_paise = (
            max(0, int(p["credit_limit_paise"]))
            if "credit_limit_paise" in p and p["credit_limit_paise"] is not None
            else int(ex.get("credit_limit_paise") or 0)
        )
        default_terms = (
            max(0, int(p["default_payment_terms_days"]))
            if "default_payment_terms_days" in p and p["default_payment_terms_days"] is not None
            else int(ex.get("default_payment_terms_days") or 0)
        )
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

        if existing:
            cur.execute(
                """
                UPDATE studio_customers
                SET display_name = ?,
                    company_name = ?,
                    gstin = ?,
                    credit_limit_paise = ?,
                    default_payment_terms_days = ?,
                    internal_notes = ?,
                    updated_at = ?
                WHERE studio_id = ? AND phone_10 = ?
                """,
                (
                    display_name,
                    company_name,
                    gstin,
                    credit_limit_paise,
                    default_terms,
                    internal_notes,
                    now_str,
                    studio_id,
                    phone_10,
                ),
            )
            cust_id = ex["id"]
        else:
            cust_id = f"cust-{studio_id}-{phone_10}"
            cur.execute(
                """
                INSERT INTO studio_customers (
                    id, studio_id, phone_10, display_name, company_name, gstin,
                    credit_limit_paise, default_payment_terms_days, internal_notes, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    cust_id,
                    studio_id,
                    phone_10,
                    display_name,
                    company_name,
                    gstin,
                    credit_limit_paise,
                    default_terms,
                    internal_notes,
                    now_str,
                ),
            )

        conn.commit()
        _, customers_map = self._build_studio_customers_data(cur, studio_id)
        conn.close()
        self._send_json({"ok": True, "customer": customers_map.get(phone_10)}, 200)

    def _serialize_quotation_row(self, row, room_name_map=None):
        qd = dict(row)
        try:
            qd["line_items"] = json.loads(qd.pop("line_items_json", "[]"))
        except Exception:
            qd["line_items"] = []
        if room_name_map is not None:
            qd["room_name"] = room_name_map.get(qd.get("room_id") or "", "")
        return qd

    def handle_studio_quotations(self, parsed):
        """GET /api/studio/quotations — List studio quotations with optional ?status= and ?q= filters."""
        user = self.get_current_user()
        if not user:
            self._send_json({"ok": False, "error": "Authentication required."}, 401)
            return
        if user.get("role") not in ("studio", "admin"):
            self._send_json({"ok": False, "error": "Forbidden: Studio staff credentials required."}, 403)
            return

        qs = urllib.parse.parse_qs(parsed.query)
        req_studio_id = resolve_studio_id(qs.get("studio_id", [None])[0] or user.get("studio_id"))
        if user.get("role") == "studio":
            u_sid = resolve_studio_id(user.get("studio_id"))
            if not u_sid or req_studio_id != u_sid:
                self._send_json({"ok": False, "error": "Forbidden: Cross-studio access denied."}, 403)
                return

        status_filter = (qs.get("status", [""])[0] or "").strip().lower()
        q = (qs.get("q", [""])[0] or "").strip().lower()

        conn = get_db()
        cur = conn.cursor()
        room_map = {
            r["id"]: r["name"]
            for r in cur.execute("SELECT id, name FROM studio_rooms WHERE studio_id = ?", (req_studio_id,)).fetchall()
        }
        rows = cur.execute(
            "SELECT * FROM studio_quotations WHERE studio_id = ? ORDER BY created_at DESC, id DESC",
            (req_studio_id,),
        ).fetchall()
        conn.close()

        quotations = []
        for r in rows:
            qd = self._serialize_quotation_row(r, room_map)
            if status_filter and status_filter != "all" and (qd.get("status") or "").lower() != status_filter:
                continue
            if q:
                hay = " ".join(
                    [
                        qd.get("quote_code") or "",
                        qd.get("customer_name") or "",
                        qd.get("customer_phone") or "",
                        qd.get("company_name") or "",
                        qd.get("project_title") or "",
                    ]
                ).lower()
                if q not in hay:
                    continue
            quotations.append(qd)

        self._send_json({"ok": True, "studio_id": req_studio_id, "quotations": quotations}, 200)

    def handle_studio_quotations_create(self, p):
        """POST /api/studio/quotations/create — Server-computed quotation in integer paise."""
        user = self.get_current_user()
        if not user:
            self._send_json({"ok": False, "error": "Authentication required."}, 401)
            return
        if user.get("role") not in ("studio", "admin"):
            self._send_json({"ok": False, "error": "Forbidden: Studio staff credentials required."}, 403)
            return

        studio_id = resolve_studio_id(p.get("studio_id") or user.get("studio_id"))
        if user.get("role") == "studio":
            u_sid = resolve_studio_id(user.get("studio_id"))
            if not u_sid or studio_id != u_sid:
                self._send_json({"ok": False, "error": "Forbidden: Cross-studio access denied."}, 403)
                return

        customer_name = (p.get("customer_name") or "").strip()
        customer_phone = (p.get("customer_phone") or "").strip()
        project_title = (p.get("project_title") or "").strip()
        raw_items = p.get("line_items") or []
        if not customer_name or not customer_phone or not project_title or not raw_items:
            self._send_json(
                {"ok": False, "error": "customer_name, customer_phone, project_title, and at least one line item are required."},
                400,
            )
            return

        conn = get_db()
        cur = conn.cursor()
        studio = cur.execute("SELECT * FROM studios WHERE id = ?", (studio_id,)).fetchone()
        if not studio:
            conn.close()
            self._send_json({"ok": False, "error": "Studio not found."}, 404)
            return
        if not studio_has_pro(studio):
            conn.close()
            self._send_json({"ok": False, "code": "pro_required", "error": "Quotations & Estimates require Evostudio Pro."}, 403)
            return
        is_gst_reg = bool(studio["gst_registered"]) if "gst_registered" in studio.keys() else True

        computed_items = []
        subtotal_paise = 0
        for item in raw_items:
            desc = str(item.get("description") or "").strip()
            if not desc:
                continue
            qty = max(1, int(item.get("qty") or 1))
            if item.get("unit_rate_paise") is not None:
                unit_rate_paise = max(0, int(item["unit_rate_paise"]))
            else:
                unit_rate_paise = max(0, int(round(float(item.get("unit_rate") or 0) * 100)))
            amt_paise = qty * unit_rate_paise
            subtotal_paise += amt_paise
            computed_items.append(
                {
                    "description": desc,
                    "qty": qty,
                    "unit_rate_paise": unit_rate_paise,
                    "amount_paise": amt_paise,
                }
            )

        if not computed_items:
            conn.close()
            self._send_json({"ok": False, "error": "At least one valid line item with description is required."}, 400)
            return

        if p.get("discount_paise") is not None:
            discount_paise = max(0, int(p["discount_paise"]))
        else:
            discount_paise = max(0, int(round(float(p.get("discount") or 0) * 100)))
        discount_paise = min(subtotal_paise, discount_paise)

        taxable_paise = subtotal_paise - discount_paise
        gst_pct = 18 if is_gst_reg else 0
        gst_amount_paise = int(round(taxable_paise * 18 / 100)) if is_gst_reg else 0
        total_paise = taxable_paise + gst_amount_paise

        year_str = datetime.now().strftime("%Y")
        existing_cnt = cur.execute(
            "SELECT COUNT(*) FROM studio_quotations WHERE studio_id = ? AND quote_code LIKE ?",
            (studio_id, f"QT-{year_str}-%"),
        ).fetchone()[0]
        seq = existing_cnt + 1
        quote_code = f"QT-{year_str}-{seq:03d}"
        while cur.execute(
            "SELECT 1 FROM studio_quotations WHERE studio_id = ? AND quote_code = ?",
            (studio_id, quote_code),
        ).fetchone():
            seq += 1
            quote_code = f"QT-{year_str}-{seq:03d}"

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        qt_id = f"qt-{int(datetime.now().timestamp() * 1000) % 1000000}-{random.randint(100, 999)}"
        cur.execute(
            """
            INSERT INTO studio_quotations (
                id, quote_code, studio_id, customer_name, customer_phone,
                company_name, gstin, project_title, room_id, line_items_json,
                subtotal_paise, discount_paise, gst_percentage, gst_amount_paise,
                total_paise, valid_until, status, converted_booking_id,
                client_notes, internal_notes, created_by_user_id, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'draft', '', ?, ?, ?, ?, ?)
            """,
            (
                qt_id,
                quote_code,
                studio_id,
                customer_name,
                customer_phone,
                (p.get("company_name") or "").strip(),
                (p.get("gstin") or "").strip().upper(),
                project_title,
                (p.get("room_id") or "").strip(),
                json.dumps(computed_items),
                subtotal_paise,
                discount_paise,
                gst_pct,
                gst_amount_paise,
                total_paise,
                (p.get("valid_until") or "").strip(),
                (p.get("client_notes") or "").strip(),
                (p.get("internal_notes") or "").strip(),
                user["id"],
                now_str,
                now_str,
            ),
        )
        conn.commit()
        room_map = {
            r["id"]: r["name"]
            for r in cur.execute("SELECT id, name FROM studio_rooms WHERE studio_id = ?", (studio_id,)).fetchall()
        }
        row = cur.execute("SELECT * FROM studio_quotations WHERE id = ?", (qt_id,)).fetchone()
        conn.close()
        self._send_json({"ok": True, "quotation": self._serialize_quotation_row(row, room_map)}, 200)

    def handle_studio_quotations_update_status(self, p):
        """POST /api/studio/quotations/update-status — Update quotation status or converted_booking_id."""
        user = self.get_current_user()
        if not user:
            self._send_json({"ok": False, "error": "Authentication required."}, 401)
            return
        if user.get("role") not in ("studio", "admin"):
            self._send_json({"ok": False, "error": "Forbidden: Studio staff credentials required."}, 403)
            return

        qt_id = (p.get("quotation_id") or p.get("id") or "").strip()
        new_status = (p.get("status") or "").strip().lower()
        if not qt_id or new_status not in ("draft", "sent", "accepted", "converted", "declined"):
            self._send_json({"ok": False, "error": "Valid quotation_id and status are required."}, 400)
            return

        conn = get_db()
        cur = conn.cursor()
        qt_row = cur.execute("SELECT * FROM studio_quotations WHERE id = ?", (qt_id,)).fetchone()
        if not qt_row:
            conn.close()
            self._send_json({"ok": False, "error": "Quotation not found."}, 404)
            return

        if user.get("role") == "studio":
            u_sid = resolve_studio_id(user.get("studio_id"))
            q_sid = resolve_studio_id(qt_row["studio_id"])
            if not u_sid or u_sid != q_sid:
                conn.close()
                self._send_json({"ok": False, "error": "Forbidden: Cross-studio access denied."}, 403)
                return

        st_row = cur.execute("SELECT * FROM studios WHERE id = ?", (qt_row["studio_id"],)).fetchone()
        if not studio_has_pro(st_row):
            conn.close()
            self._send_json({"ok": False, "code": "pro_required", "error": "Quotations & Estimates require Evostudio Pro."}, 403)
            return

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        converted_bk_id = (p.get("converted_booking_id") or qt_row["converted_booking_id"] or "").strip()
        cur.execute(
            """
            UPDATE studio_quotations
            SET status = ?,
                converted_booking_id = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (new_status, converted_bk_id, now_str, qt_id),
        )
        conn.commit()
        updated = cur.execute("SELECT * FROM studio_quotations WHERE id = ?", (qt_id,)).fetchone()
        conn.close()
        self._send_json({"ok": True, "quotation": self._serialize_quotation_row(updated)}, 200)

    def _compute_studio_report_data(self, cur, studio_id: str, month: str):
        """Compute monthly (or all-time) business report & export rows in integer paise."""
        studio = cur.execute("SELECT id, name, gst_registered FROM studios WHERE id = ?", (studio_id,)).fetchone()
        if not studio:
            return None
        is_gst_reg = bool(studio["gst_registered"]) if "gst_registered" in studio.keys() else True
        is_all = month.lower() == "all"

        rooms = {r["id"]: dict(r) for r in cur.execute("SELECT id, name FROM studio_rooms WHERE studio_id = ?", (studio_id,)).fetchall()}
        meta_by_phone = {
            r["phone_10"]: dict(r)
            for r in cur.execute("SELECT * FROM studio_customers WHERE studio_id = ?", (studio_id,)).fetchall()
        }
        bks = [
            dict(r)
            for r in cur.execute(
                "SELECT * FROM bookings WHERE studio_id = ? ORDER BY booking_date DESC, created_at DESC",
                (studio_id,),
            ).fetchall()
        ]
        bk_map = {b["id"]: b for b in bks}

        pmts_by_bk = {}
        all_pmts = [
            dict(r)
            for r in cur.execute(
                """
                SELECT bp.*
                FROM booking_payments bp
                JOIN bookings b ON b.id = bp.booking_id
                WHERE b.studio_id = ?
                ORDER BY bp.created_at DESC, bp.id DESC
                """,
                (studio_id,),
            ).fetchall()
        ]
        for pr in all_pmts:
            pmts_by_bk.setdefault(pr["booking_id"], []).append(pr)

        taxable_billed_paise = 0
        gst_collected_paise = 0
        gross_billed_paise = 0
        outstanding_paise = 0
        tds_deducted_paise = 0
        total_bookings = 0
        cancelled_bookings = 0
        total_hours_booked = 0

        source_breakdown = {
            "direct": {"count": 0, "gross_billed_paise": 0},
            "marketplace": {"count": 0, "gross_billed_paise": 0},
        }
        room_util = {}
        client_totals = {}
        active_booking_rows = []

        for bk in bks:
            bdate = str(bk.get("booking_date") or "")
            if not is_all and bdate[:7] != month:
                continue

            legacy_st = (bk.get("status") or "").lower()
            sess_st = (bk.get("session_status") or "scheduled").lower()
            if legacy_st in ("cancelled", "no_show") or sess_st == "cancelled":
                cancelled_bookings += 1
                continue

            pmt_rows = pmts_by_bk.get(bk["id"], [])
            fin = compute_booking_financials(bk, is_gst_reg, pmt_rows)
            try:
                hrs = len(json.loads(bk.get("slot_hours_json") or "[]"))
            except Exception:
                hrs = 0

            total_bookings += 1
            total_hours_booked += hrs
            taxable_billed_paise += fin["subtotal_paise"]
            gst_collected_paise += fin["gst_paise"]
            gross_billed_paise += fin["gross_paise"]
            outstanding_paise += fin["remaining_paise"]
            tds_deducted_paise += max(0, int(bk.get("tds_amount") or 0)) * 100

            src = (bk.get("booking_source") or "marketplace").lower()
            if src not in source_breakdown:
                src = "marketplace"
            source_breakdown[src]["count"] += 1
            source_breakdown[src]["gross_billed_paise"] += fin["gross_paise"]

            rm_id = bk.get("room_id") or ""
            rm_name = bk.get("room_name") or rooms.get(rm_id, {}).get("name") or rm_id
            if rm_id not in room_util:
                room_util[rm_id] = {
                    "room_id": rm_id,
                    "room_name": rm_name,
                    "bookings_count": 0,
                    "hours_booked": 0,
                    "gross_billed_paise": 0,
                }
            room_util[rm_id]["bookings_count"] += 1
            room_util[rm_id]["hours_booked"] += hrs
            room_util[rm_id]["gross_billed_paise"] += fin["gross_paise"]

            phone_10 = normalize_phone(bk.get("creator_phone") or "")
            if phone_10:
                if phone_10 not in client_totals:
                    meta = meta_by_phone.get(phone_10, {})
                    client_totals[phone_10] = {
                        "phone_10": phone_10,
                        "client_name": meta.get("display_name") or bk.get("creator_name") or phone_10,
                        "bookings_count": 0,
                        "gross_billed_paise": 0,
                        "paid_paise": 0,
                        "outstanding_paise": 0,
                    }
                client_totals[phone_10]["bookings_count"] += 1
                client_totals[phone_10]["gross_billed_paise"] += fin["gross_paise"]
                client_totals[phone_10]["paid_paise"] += fin["paid_paise"]
                client_totals[phone_10]["outstanding_paise"] += fin["remaining_paise"]

            meta = meta_by_phone.get(phone_10, {})
            active_booking_rows.append(
                {
                    "booking": bk,
                    "fin": fin,
                    "hours": hrs,
                    "room_name": rm_name,
                    "source": src,
                    "company_name": meta.get("company_name") or "",
                    "gstin": meta.get("gstin") or "",
                    "gst_pct": 18 if (is_gst_reg and (bk.get("rate_mode") or "hourly") != "complimentary") else 0,
                }
            )

        collected_paise = 0
        method_breakdown = {
            "cash": {"count": 0, "amount_paise": 0},
            "upi": {"count": 0, "amount_paise": 0},
            "bank_transfer": {"count": 0, "amount_paise": 0},
            "cashfree": {"count": 0, "amount_paise": 0},
            "complimentary": {"count": 0, "amount_paise": 0},
        }
        month_payments = []
        for pr in all_pmts:
            pdate = str(pr.get("created_at") or "")
            if not is_all and pdate[:7] != month:
                continue
            amt_p = int(pr.get("amount_paise") or 0)
            collected_paise += amt_p
            m = (pr.get("payment_method") or "cash").lower()
            if m in method_breakdown:
                method_breakdown[m]["count"] += 1
                method_breakdown[m]["amount_paise"] += amt_p
            linked_bk = bk_map.get(pr["booking_id"], {})
            month_payments.append({**pr, "booking_code": linked_bk.get("booking_code") or "", "creator_name": linked_bk.get("creator_name") or ""})

        room_list = sorted(room_util.values(), key=lambda x: -x["gross_billed_paise"])
        top_clients = sorted(client_totals.values(), key=lambda x: -x["gross_billed_paise"])[:5]

        return {
            "studio_id": studio_id,
            "studio_name": studio["name"],
            "month": month,
            "summary": {
                "taxable_billed_paise": taxable_billed_paise,
                "gst_collected_paise": gst_collected_paise,
                "gross_billed_paise": gross_billed_paise,
                "collected_paise": collected_paise,
                "outstanding_paise": outstanding_paise,
                "tds_deducted_paise": tds_deducted_paise,
                "total_bookings": total_bookings,
                "cancelled_bookings": cancelled_bookings,
                "total_hours_booked": total_hours_booked,
            },
            "source_breakdown": source_breakdown,
            "payment_method_breakdown": method_breakdown,
            "room_utilization": room_list,
            "top_clients": top_clients,
            "active_booking_rows": active_booking_rows,
            "month_payments": month_payments,
        }

    def handle_studio_reports(self, parsed):
        """GET /api/studio/reports?month=YYYY-MM — Monthly business report in integer paise."""
        user = self.get_current_user()
        if not user:
            self._send_json({"ok": False, "error": "Authentication required."}, 401)
            return
        if user.get("role") not in ("studio", "admin"):
            self._send_json({"ok": False, "error": "Forbidden: Studio staff credentials required."}, 403)
            return
        if user.get("role") == "studio" and (user.get("staff_role") or "").strip().lower() == "engineer":
            self._send_json({"ok": False, "error": "Forbidden: Only Studio Owner can view revenue reports."}, 403)
            return

        qs = urllib.parse.parse_qs(parsed.query)
        req_studio_id = resolve_studio_id(qs.get("studio_id", [None])[0] or user.get("studio_id"))
        if user.get("role") == "studio":
            u_sid = resolve_studio_id(user.get("studio_id"))
            if not u_sid or req_studio_id != u_sid:
                self._send_json({"ok": False, "error": "Forbidden: Cross-studio access denied."}, 403)
                return

        month = (qs.get("month", [""])[0] or datetime.now().strftime("%Y-%m")).strip()
        conn = get_db()
        cur = conn.cursor()
        data = self._compute_studio_report_data(cur, req_studio_id, month)
        conn.close()
        if not data:
            self._send_json({"ok": False, "error": "Studio not found."}, 404)
            return

        data.pop("active_booking_rows", None)
        data.pop("month_payments", None)
        self._send_json({"ok": True, **data}, 200)

    def handle_studio_exports_csv(self, parsed):
        """GET /api/studio/exports/csv?month=YYYY-MM&type=invoices|payments|bookings — Owner-only CA CSV."""
        user = self.get_current_user()
        if not user:
            self._send_json({"ok": False, "error": "Authentication required."}, 401)
            return
        if user.get("role") not in ("studio", "admin"):
            self._send_json({"ok": False, "error": "Forbidden: Studio staff credentials required."}, 403)
            return

        is_owner = (user.get("role") == "admin") or ((user.get("staff_role") or "owner").strip().lower() == "owner")
        if not is_owner:
            self._send_json({"ok": False, "error": "Forbidden: Only Studio Owner can export CA CSV reports."}, 403)
            return

        qs = urllib.parse.parse_qs(parsed.query)
        req_studio_id = resolve_studio_id(qs.get("studio_id", [None])[0] or user.get("studio_id"))
        if user.get("role") == "studio":
            u_sid = resolve_studio_id(user.get("studio_id"))
            if not u_sid or req_studio_id != u_sid:
                self._send_json({"ok": False, "error": "Forbidden: Cross-studio access denied."}, 403)
                return

        month = (qs.get("month", [""])[0] or datetime.now().strftime("%Y-%m")).strip()
        export_type = (qs.get("type", ["invoices"])[0] or "invoices").strip().lower()
        if export_type not in ("invoices", "payments", "bookings"):
            self._send_json({"ok": False, "error": "Invalid type. Must be invoices, payments, or bookings."}, 400)
            return

        conn = get_db()
        cur = conn.cursor()
        st_row = cur.execute("SELECT * FROM studios WHERE id = ?", (req_studio_id,)).fetchone()
        if not st_row:
            conn.close()
            self._send_json({"ok": False, "error": "Studio not found."}, 404)
            return
        if not studio_has_pro(st_row):
            conn.close()
            self._send_json({"ok": False, "code": "pro_required", "error": "CA-Ready CSV Exports require Evostudio Pro."}, 403)
            return
        data = self._compute_studio_report_data(cur, req_studio_id, month)
        conn.close()
        if not data:
            self._send_json({"ok": False, "error": "Studio not found."}, 404)
            return

        def _csv_safe(val):
            s = "" if val is None else str(val)
            if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
                return "'" + s
            return s

        def _fmt_inr_paise(p):
            return f"{int(p or 0) / 100:.2f}"

        buf = io.StringIO()
        writer = csv.writer(buf)

        if export_type == "invoices":
            writer.writerow([
                "Invoice/Booking Code", "Date", "Source", "Client Name", "Client Phone",
                "Company", "GSTIN", "Taxable Subtotal (INR)", "GST %", "GST Amount (INR)",
                "Gross Total (INR)", "Paid (INR)", "Balance Due (INR)", "TDS (INR)", "Payment Status",
            ])
            for row in data["active_booking_rows"]:
                bk = row["booking"]
                fin = row["fin"]
                writer.writerow([
                    _csv_safe(bk.get("booking_code")),
                    _csv_safe(bk.get("booking_date")),
                    _csv_safe(row["source"]),
                    _csv_safe(bk.get("creator_name")),
                    _csv_safe(bk.get("creator_phone")),
                    _csv_safe(row["company_name"]),
                    _csv_safe(row["gstin"]),
                    _fmt_inr_paise(fin["subtotal_paise"]),
                    str(row["gst_pct"]),
                    _fmt_inr_paise(fin["gst_paise"]),
                    _fmt_inr_paise(fin["gross_paise"]),
                    _fmt_inr_paise(fin["paid_paise"]),
                    _fmt_inr_paise(fin["remaining_paise"]),
                    _fmt_inr_paise(int(bk.get("tds_amount") or 0) * 100),
                    _csv_safe(fin["payment_status"]),
                ])
        elif export_type == "payments":
            writer.writerow([
                "Payment Date", "Booking Code", "Client Name", "Method",
                "Transaction Reference", "Source", "Amount (INR)", "Recorded By",
            ])
            for pm in data["month_payments"]:
                writer.writerow([
                    _csv_safe(pm.get("created_at")),
                    _csv_safe(pm.get("booking_code")),
                    _csv_safe(pm.get("creator_name")),
                    _csv_safe(pm.get("payment_method")),
                    _csv_safe(pm.get("transaction_reference")),
                    _csv_safe(pm.get("payment_source")),
                    _fmt_inr_paise(pm.get("amount_paise")),
                    _csv_safe(pm.get("recorded_by")),
                ])
        else:
            writer.writerow([
                "Booking Code", "Session Date", "Source", "Room", "Project Title",
                "Client Name", "Client Phone", "Hours", "Session Status",
                "Payment Status", "Delivery Status", "Gross Total (INR)", "Paid (INR)", "Balance Due (INR)",
            ])
            for row in data["active_booking_rows"]:
                bk = row["booking"]
                fin = row["fin"]
                writer.writerow([
                    _csv_safe(bk.get("booking_code")),
                    _csv_safe(bk.get("booking_date")),
                    _csv_safe(row["source"]),
                    _csv_safe(row["room_name"]),
                    _csv_safe(bk.get("creator_project")),
                    _csv_safe(bk.get("creator_name")),
                    _csv_safe(bk.get("creator_phone")),
                    str(row["hours"]),
                    _csv_safe(bk.get("session_status") or "scheduled"),
                    _csv_safe(fin["payment_status"]),
                    _csv_safe(bk.get("delivery_status") or "pending"),
                    _fmt_inr_paise(fin["gross_paise"]),
                    _fmt_inr_paise(fin["paid_paise"]),
                    _fmt_inr_paise(fin["remaining_paise"]),
                ])

        filename = f"evostudio_{export_type}_{month}.csv"
        self._send_csv(buf.getvalue(), filename, 200)

    def _build_subscription_payload(self, studio_row):
        sd = dict(studio_row)
        has_pro = studio_has_pro(sd)
        plan_tier = (sd.get("plan_tier") or ("pro" if sd.get("subscription_tier") == "pro_saas" else "free")).lower()
        plan_status = (sd.get("plan_status") or "active").lower()
        trial_ends_at = (sd.get("trial_ends_at") or "").strip()
        trial_days_left = 0
        if plan_status == "trialing" and trial_ends_at:
            try:
                t_dt = datetime.strptime(trial_ends_at[:10], "%Y-%m-%d")
                today_dt = datetime.strptime(datetime.now().strftime("%Y-%m-%d"), "%Y-%m-%d")
                trial_days_left = max(0, (t_dt - today_dt).days)
            except ValueError:
                trial_days_left = 0
        trial_eligible = (not has_pro) and (not trial_ends_at)
        return {
            "studio_id": sd["id"],
            "studio_name": sd.get("name") or "",
            "plan_tier": plan_tier,
            "plan_status": plan_status,
            "billing_cycle": (sd.get("billing_cycle") or "monthly").lower(),
            "trial_ends_at": trial_ends_at,
            "plan_expires_at": (sd.get("plan_expires_at") or "").strip(),
            "trial_days_left": trial_days_left,
            "trial_eligible": trial_eligible,
            "has_pro": has_pro,
            "pricing": {
                "monthly_paise": PRO_MONTHLY_PAISE,
                "annual_paise": PRO_ANNUAL_PAISE,
                "booking_commission_pct": 0,
            },
            "entitlements": {
                "direct_bookings": True,
                "calendar_slot_blocker": True,
                "check_in_pin": True,
                "counter_pay": True,
                "customer_history": True,
                "monthly_reports": True,
                "pending_payments_ledger": has_pro,
                "whatsapp_reminders": has_pro,
                "quotations": has_pro,
                "ca_csv_exports": has_pro,
                "evotrap_lock": has_pro,
                "cloud_link_release": has_pro,
                "credit_limit_controls": has_pro,
            },
        }

    def _execute_subscription_fulfillment(self, cur, order_row, order_payload):
        """Idempotently activate/extend Pro subscription and issue Evolution Entertainment invoice."""
        order_id = order_row["order_id"]
        studio_id = resolve_studio_id(order_payload.get("studio_id"))
        if not studio_id:
            return {"ok": False, "error": "Missing studio_id in subscription payment order."}, 400

        studio = cur.execute("SELECT * FROM studios WHERE id = ?", (studio_id,)).fetchone()
        if not studio:
            return {"ok": False, "error": "Studio not found for subscription activation."}, 404
        sd = dict(studio)

        existing_inv = cur.execute(
            "SELECT * FROM subscription_invoices WHERE cashfree_order_id = ?",
            (order_id,),
        ).fetchone()
        if existing_inv:
            return {
                "already_paid": True,
                "order_id": order_id,
                "subscription": self._build_subscription_payload(studio),
                "subscription_invoice": dict(existing_inv),
            }, 200

        billing_cycle = str(order_payload.get("billing_cycle") or "monthly").strip().lower()
        if billing_cycle not in ("monthly", "annual"):
            billing_cycle = "monthly"
        days = 365 if billing_cycle == "annual" else 30

        today_dt = datetime.strptime(datetime.now().strftime("%Y-%m-%d"), "%Y-%m-%d")
        base_dt = today_dt
        cur_exp = str(sd.get("plan_expires_at") or "").strip()
        if cur_exp:
            try:
                exp_dt = datetime.strptime(cur_exp[:10], "%Y-%m-%d")
                if exp_dt > today_dt:
                    base_dt = exp_dt
            except ValueError:
                pass
        period_start = base_dt.strftime("%Y-%m-%d")
        period_end = (base_dt + timedelta(days=days)).strftime("%Y-%m-%d")

        cur.execute(
            """
            UPDATE studios
            SET plan_tier = 'pro',
                plan_status = 'active',
                billing_cycle = ?,
                plan_expires_at = ?,
                subscription_tier = 'pro_saas'
            WHERE id = ?
            """,
            (billing_cycle, period_end, studio_id),
        )

        year_str = datetime.now().strftime("%Y")
        cnt_row = cur.execute(
            "SELECT COUNT(*) FROM subscription_invoices WHERE invoice_code LIKE ?",
            (f"SUB-{year_str}-%",),
        ).fetchone()
        seq = int(cnt_row[0] if cnt_row else 0) + 1
        invoice_code = f"SUB-{year_str}-{seq:03d}"
        inv_id = f"subinv-{secrets.token_hex(4)}"
        now_iso = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        pricing = compute_subscription_pricing(billing_cycle)
        amount_paise = int(order_payload.get("amount_paise") or pricing["amount_paise"])
        gst_pct = int(order_payload.get("gst_percentage") if order_payload.get("gst_percentage") is not None else pricing["gst_percentage"])
        gst_amount_paise = int(order_payload.get("gst_amount_paise") if order_payload.get("gst_amount_paise") is not None else pricing["gst_amount_paise"])
        total_paise = int(order_payload.get("total_paise") or (amount_paise + gst_amount_paise))

        cur.execute(
            """
            INSERT INTO subscription_invoices (
                id, invoice_code, studio_id, studio_name, studio_gstin,
                billing_cycle, amount_paise, gst_percentage, gst_amount_paise,
                total_paise, period_start, period_end, cashfree_order_id, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'paid', ?)
            """,
            (
                inv_id,
                invoice_code,
                studio_id,
                str(sd.get("name") or order_payload.get("studio_name") or ""),
                str(sd.get("gstin") or order_payload.get("studio_gstin") or ""),
                billing_cycle,
                amount_paise,
                gst_pct,
                gst_amount_paise,
                total_paise,
                period_start,
                period_end,
                order_id,
                now_iso,
            ),
        )
        updated_studio = cur.execute("SELECT * FROM studios WHERE id = ?", (studio_id,)).fetchone()
        inv_row = cur.execute("SELECT * FROM subscription_invoices WHERE id = ?", (inv_id,)).fetchone()
        return {
            "order_id": order_id,
            "subscription": self._build_subscription_payload(updated_studio),
            "subscription_invoice": dict(inv_row) if inv_row else None,
        }, 200

    def handle_studio_subscription(self, parsed):
        """GET /api/studio/subscription — Owner/Engineer plan, trial & entitlements view."""
        user = self.get_current_user()
        if not user:
            self._send_json({"ok": False, "error": "Authentication required."}, 401)
            return
        if user.get("role") not in ("studio", "admin"):
            self._send_json({"ok": False, "error": "Forbidden: Studio staff credentials required."}, 403)
            return

        qs = urllib.parse.parse_qs(parsed.query)
        req_studio_id = resolve_studio_id(qs.get("studio_id", [None])[0] or user.get("studio_id"))
        if user.get("role") == "studio":
            u_sid = resolve_studio_id(user.get("studio_id"))
            if not u_sid or req_studio_id != u_sid:
                self._send_json({"ok": False, "error": "Forbidden: Cross-studio access denied."}, 403)
                return

        is_owner = (user.get("role") == "admin") or ((user.get("staff_role") or "owner").strip().lower() == "owner")
        conn = get_db()
        cur = conn.cursor()
        studio = cur.execute("SELECT * FROM studios WHERE id = ?", (req_studio_id,)).fetchone()
        if not studio:
            conn.close()
            self._send_json({"ok": False, "error": "Studio not found."}, 404)
            return

        resp = {
            "ok": True,
            "subscription": self._build_subscription_payload(studio),
            "platform_billing": get_platform_billing_config(),
        }
        if is_owner:
            inv_rows = cur.execute(
                "SELECT * FROM subscription_invoices WHERE studio_id = ? ORDER BY created_at DESC, id DESC",
                (req_studio_id,),
            ).fetchall()
            resp["subscription_invoices"] = [dict(r) for r in inv_rows]
        conn.close()
        self._send_json(resp, 200)

    def handle_studio_subscription_create_order(self, p):
        """POST /api/studio/subscription/create-order — Owner-only Pro subscription Cashfree order (NO order_splits)."""
        user, studio_id = self._require_studio_owner(p.get("studio_id"))
        if not user:
            return

        billing_cycle = str(p.get("billing_cycle") or "monthly").strip().lower()
        if billing_cycle not in ("monthly", "annual"):
            self._send_json({"ok": False, "error": "billing_cycle must be 'monthly' or 'annual'."}, 400)
            return

        cfg = get_cashfree_config()
        has_creds = bool(cfg["app_id"] and cfg["secret_key"])
        if not has_creds and not cfg["allow_mock"]:
            self._send_json({"ok": False, "error": "Cashfree API credentials not configured on server."}, 503)
            return

        conn = get_db()
        cur = conn.cursor()
        studio = cur.execute("SELECT * FROM studios WHERE id = ?", (studio_id,)).fetchone()
        if not studio:
            conn.close()
            self._send_json({"ok": False, "error": "Studio not found."}, 404)
            return
        sd = dict(studio)

        pricing = compute_subscription_pricing(billing_cycle)
        amount_inr = int(pricing["amount_inr"])
        order_id = f"EVO_SUB_{int(time.time())}_{secrets.token_hex(4)}"
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        user_phone = normalize_phone(user.get("phone") or sd.get("whatsapp_number") or "") or "9840122334"

        order_payload = {
            "studio_id": studio_id,
            "studio_name": str(sd.get("name") or ""),
            "studio_gstin": str(sd.get("gstin") or ""),
            "billing_cycle": billing_cycle,
            "amount_paise": pricing["amount_paise"],
            "gst_percentage": pricing["gst_percentage"],
            "gst_amount_paise": pricing["gst_amount_paise"],
            "total_paise": pricing["total_paise"],
        }

        cur.execute(
            """
            INSERT INTO payment_orders (
                order_id, purpose, user_phone, booking_id, payload_json,
                amount_inr, cf_order_id, payment_session_id, status, created_at, paid_at
            ) VALUES (?, 'subscription', ?, NULL, ?, ?, NULL, NULL, 'pending', ?, NULL)
            """,
            (order_id, user_phone, json.dumps(order_payload), amount_inr, now_str),
        )
        conn.commit()

        if has_creds:
            try:
                # Subscription revenue goes 100% to Evolution Entertainment — NEVER attach order_splits!
                cf_body = {
                    "order_id": order_id,
                    "order_amount": float(amount_inr),
                    "order_currency": "INR",
                    "customer_details": {
                        "customer_id": str(user.get("id") or f"studio_{studio_id}"),
                        "customer_name": (user.get("name") or sd.get("name") or "Evostudio Partner")[:100],
                        "customer_phone": user_phone,
                    },
                    "order_tags": {
                        "purpose": "subscription",
                        "studio_id": str(studio_id),
                        "billing_cycle": billing_cycle,
                    },
                }
                cf_resp = cashfree_api_request("POST", "/orders", cf_body)
                cf_order_id = str(cf_resp.get("cf_order_id") or "")
                payment_session_id = str(cf_resp.get("payment_session_id") or "")
                if not payment_session_id:
                    raise RuntimeError("Cashfree did not return a payment_session_id")
            except Exception as e:
                cur.execute("UPDATE payment_orders SET status = 'failed' WHERE order_id = ?", (order_id,))
                conn.commit()
                conn.close()
                self._send_json({"ok": False, "error": str(e)}, 502)
                return
        else:
            cf_order_id = f"cf_mock_{secrets.token_hex(6)}"
            payment_session_id = f"session_mock_{secrets.token_hex(12)}"

        cur.execute(
            "UPDATE payment_orders SET cf_order_id = ?, payment_session_id = ? WHERE order_id = ?",
            (cf_order_id, payment_session_id, order_id),
        )
        conn.commit()
        conn.close()

        self._send_json(
            {
                "ok": True,
                "order_id": order_id,
                "cf_order_id": cf_order_id,
                "payment_session_id": payment_session_id,
                "cf_env": cfg["cf_env"],
                "amount_inr": amount_inr,
                "billing_cycle": billing_cycle,
                "gst_percentage": pricing["gst_percentage"],
                "gst_amount_paise": pricing["gst_amount_paise"],
                "total_paise": pricing["total_paise"],
            },
            200,
        )

    def handle_studio_subscription_start_trial(self, p):
        """POST /api/studio/subscription/start-trial — Owner-only one-time 30-day Pro trial."""
        user = self.get_current_user()
        if not user:
            self._send_json({"ok": False, "error": "Authentication required."}, 401)
            return
        if user.get("role") not in ("studio", "admin"):
            self._send_json({"ok": False, "error": "Forbidden: Studio staff credentials required."}, 403)
            return

        is_owner = (user.get("role") == "admin") or ((user.get("staff_role") or "owner").strip().lower() == "owner")
        if not is_owner:
            self._send_json({"ok": False, "error": "Forbidden: Only Studio Owner can start a Pro trial."}, 403)
            return

        studio_id = resolve_studio_id(p.get("studio_id") or user.get("studio_id"))
        if user.get("role") == "studio":
            u_sid = resolve_studio_id(user.get("studio_id"))
            if not u_sid or studio_id != u_sid:
                self._send_json({"ok": False, "error": "Forbidden: Cross-studio access denied."}, 403)
                return

        conn = get_db()
        cur = conn.cursor()
        studio = cur.execute("SELECT * FROM studios WHERE id = ?", (studio_id,)).fetchone()
        if not studio:
            conn.close()
            self._send_json({"ok": False, "error": "Studio not found."}, 404)
            return

        sd = dict(studio)
        if studio_has_pro(sd):
            conn.close()
            self._send_json({"ok": False, "error": "Studio already has an active Pro plan or trial."}, 409)
            return
        if (sd.get("trial_ends_at") or "").strip():
            conn.close()
            self._send_json({"ok": False, "error": "30-day Pro trial has already been used for this studio."}, 409)
            return

        trial_end = (datetime.now() + timedelta(days=30)).strftime("%Y-%m-%d")
        cur.execute(
            """
            UPDATE studios
            SET plan_tier = 'pro',
                plan_status = 'trialing',
                trial_ends_at = ?,
                subscription_tier = 'pro_saas'
            WHERE id = ?
            """,
            (trial_end, studio_id),
        )
        conn.commit()
        updated = cur.execute("SELECT * FROM studios WHERE id = ?", (studio_id,)).fetchone()
        conn.close()
        self._send_json({"ok": True, "subscription": self._build_subscription_payload(updated)}, 200)

    def _require_studio_owner(self, studio_id_hint=None):
        """Enforce Studio Owner (or Admin) auth and same-studio scoping for Team endpoints."""
        user = self.get_current_user()
        if not user:
            self._send_json({"ok": False, "error": "Authentication required."}, 401)
            return None, None
        if user.get("role") not in ("studio", "admin"):
            self._send_json({"ok": False, "error": "Forbidden: Studio Owner credentials required."}, 403)
            return None, None
        is_owner = (user.get("role") == "admin") or ((user.get("staff_role") or "owner").strip().lower() == "owner")
        if not is_owner:
            self._send_json({"ok": False, "error": "Forbidden: Only Studio Owner can manage team members."}, 403)
            return None, None
        studio_id = resolve_studio_id(studio_id_hint or user.get("studio_id"))
        if user.get("role") == "studio":
            u_sid = resolve_studio_id(user.get("studio_id"))
            if not u_sid or not studio_id or studio_id != u_sid:
                self._send_json({"ok": False, "error": "Forbidden: Cross-studio access denied."}, 403)
                return None, None
        if not studio_id:
            self._send_json({"ok": False, "error": "Studio ID is required."}, 400)
            return None, None
        return user, studio_id

    @staticmethod
    def _safe_team_member(row) -> Dict:
        d = dict(row)
        return {
            "id": d["id"],
            "name": d["name"],
            "phone": d["phone"],
            "staff_role": d.get("staff_role") or "engineer",
            "is_active": bool(int(d.get("is_active") if d.get("is_active") is not None else 1)),
            "created_at": d.get("created_at") or "",
        }

    def handle_studio_team(self, parsed):
        """GET /api/studio/team — Owner-only list of staff engineers & owner-engineer flag."""
        qs = urllib.parse.parse_qs(parsed.query)
        user, studio_id = self._require_studio_owner(qs.get("studio_id", [None])[0])
        if not user:
            return
        conn = get_db()
        cur = conn.cursor()
        studio = cur.execute("SELECT id, name, owner_works_as_engineer FROM studios WHERE id = ?", (studio_id,)).fetchone()
        if not studio:
            conn.close()
            self._send_json({"ok": False, "error": "Studio not found."}, 404)
            return
        rows = cur.execute(
            """
            SELECT id, name, phone, staff_role, is_active, created_at
            FROM users
            WHERE role = 'studio'
              AND (studio_id = ? OR studio_id = ?)
              AND LOWER(COALESCE(staff_role, '')) = 'engineer'
            ORDER BY COALESCE(is_active, 1) DESC, name ASC
            """,
            (studio_id, studio["id"]),
        ).fetchall()
        conn.close()
        sd = dict(studio)
        self._send_json(
            {
                "ok": True,
                "studio_id": studio_id,
                "owner_works_as_engineer": bool(int(sd.get("owner_works_as_engineer") or 0)),
                "members": [self._safe_team_member(r) for r in rows],
            },
            200,
        )

    def handle_studio_team_add(self, p):
        """POST /api/studio/team/add — Owner-only creation of an Engineer staff login."""
        user, studio_id = self._require_studio_owner(p.get("studio_id"))
        if not user:
            return
        name = str(p.get("name") or "").strip()
        phone_raw = str(p.get("phone") or "").strip()
        pin = str(p.get("pin") or "").strip()
        specialty = str(p.get("specialty") or "Studio Engineer").strip() or "Studio Engineer"
        try:
            rate = int(p.get("hourly_or_shift_rate") or 0)
        except Exception:
            rate = 0
        if rate < 0:
            rate = 0

        if not name:
            self._send_json({"ok": False, "error": "Engineer name is required."}, 400)
            return
        phone_norm = normalize_phone(phone_raw)
        if len(phone_norm) != 10 or not phone_norm.isdigit():
            self._send_json({"ok": False, "error": "Valid 10-digit mobile number is required."}, 400)
            return
        if not is_valid_new_pin(pin):
            self._send_json({"ok": False, "error": "PIN must be exactly 6 numeric digits."}, 400)
            return

        conn = get_db()
        cur = conn.cursor()
        studio = cur.execute("SELECT id, name FROM studios WHERE id = ?", (studio_id,)).fetchone()
        if not studio:
            conn.close()
            self._send_json({"ok": False, "error": "Studio not found."}, 404)
            return

        existing = cur.execute(
            "SELECT id FROM users WHERE phone = ? OR phone = ?",
            (phone_norm, f"+91 {phone_norm[:5]} {phone_norm[5:]}"),
        ).fetchone()
        if existing:
            conn.close()
            self._send_json({"ok": False, "error": "A user with this mobile number already exists."}, 409)
            return

        user_id = f"usr-eng-{secrets.token_hex(5)}"
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        pin_hashed = hash_pin(pin)
        cur.execute(
            """
            INSERT INTO users (id, name, phone, pin_hash, role, studio_id, staff_role, banner_or_company, tier, points, is_active, created_at)
            VALUES (?, ?, ?, ?, 'studio', ?, 'engineer', ?, 'free', 0, 1, ?)
            """,
            (user_id, name, phone_norm, pin_hashed, studio_id, studio["name"], now_str),
        )
        eng_id = f"eng-{user_id}"
        cur.execute(
            """
            INSERT INTO engineers (id, studio_id, name, specialty, hourly_or_shift_rate, is_active)
            VALUES (?, ?, ?, ?, ?, 1)
            ON CONFLICT(id) DO UPDATE SET name = EXCLUDED.name, specialty = EXCLUDED.specialty, is_active = 1
            """,
            (eng_id, studio_id, name, specialty, rate),
        )
        conn.commit()
        created = cur.execute(
            "SELECT id, name, phone, staff_role, is_active, created_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
        conn.close()
        self._send_json(
            {"ok": True, "member": self._safe_team_member(created), "engineer_id": eng_id},
            201,
        )

    def handle_studio_team_update(self, p):
        """POST /api/studio/team/update — Owner-only Reset PIN, Activate/Deactivate, or Remove engineer."""
        user, studio_id = self._require_studio_owner(p.get("studio_id"))
        if not user:
            return
        target_id = str(p.get("user_id") or p.get("id") or "").strip()
        if not target_id:
            self._send_json({"ok": False, "error": "user_id is required."}, 400)
            return

        action = str(p.get("action") or "").strip().lower()
        new_pin = p.get("new_pin")
        is_active_param = p.get("is_active")

        conn = get_db()
        cur = conn.cursor()
        target = cur.execute(
            "SELECT id, name, phone, role, studio_id, staff_role, is_active, created_at FROM users WHERE id = ?",
            (target_id,),
        ).fetchone()
        if not target:
            conn.close()
            self._send_json({"ok": False, "error": "Engineer not found."}, 404)
            return
        td = dict(target)
        if resolve_studio_id(td.get("studio_id")) != studio_id:
            conn.close()
            self._send_json({"ok": False, "error": "Forbidden: Cross-studio access denied."}, 403)
            return
        if td.get("role") != "studio" or (td.get("staff_role") or "").strip().lower() != "engineer":
            conn.close()
            self._send_json({"ok": False, "error": "Only Engineer staff accounts can be modified here."}, 400)
            return

        eng_id = f"eng-{target_id}"

        if action == "remove":
            cur.execute("UPDATE engineers SET is_active = 0 WHERE id = ? AND studio_id = ?", (eng_id, studio_id))
            cur.execute("DELETE FROM users WHERE id = ?", (target_id,))
            conn.commit()
            conn.close()
            self._send_json({"ok": True, "removed": True, "user_id": target_id}, 200)
            return

        updated_any = False
        if new_pin is not None and str(new_pin).strip() != "":
            pin_str = str(new_pin).strip()
            if not is_valid_new_pin(pin_str):
                conn.close()
                self._send_json({"ok": False, "error": "New PIN must be exactly 6 numeric digits."}, 400)
                return
            cur.execute("UPDATE users SET pin_hash = ? WHERE id = ?", (hash_pin(pin_str), target_id))
            updated_any = True

        if action in ("deactivate", "reactivate", "activate"):
            is_active_param = 0 if action == "deactivate" else 1
        elif action == "toggle_active" and is_active_param is None:
            curr_active = int(td.get("is_active") if td.get("is_active") is not None else 1)
            is_active_param = 0 if curr_active else 1

        if is_active_param is not None:
            new_active = 1 if (is_active_param is True or str(is_active_param).strip().lower() in ("1", "true", "yes")) else 0
            cur.execute("UPDATE users SET is_active = ? WHERE id = ?", (new_active, target_id))
            cur.execute("UPDATE engineers SET is_active = ? WHERE id = ? AND studio_id = ?", (new_active, eng_id, studio_id))
            updated_any = True

        if not updated_any:
            conn.close()
            self._send_json({"ok": False, "error": "Provide new_pin, is_active, or action."}, 400)
            return

        conn.commit()
        refreshed = cur.execute(
            "SELECT id, name, phone, staff_role, is_active, created_at FROM users WHERE id = ?",
            (target_id,),
        ).fetchone()
        conn.close()
        self._send_json({"ok": True, "member": self._safe_team_member(refreshed)}, 200)

    def handle_studio_team_toggle_owner_engineer(self, p):
        """POST /api/studio/team/toggle-owner-engineer — Include/exclude Studio Owner in Engineer dropdown."""
        user, studio_id = self._require_studio_owner(p.get("studio_id"))
        if not user:
            return
        conn = get_db()
        cur = conn.cursor()
        studio = cur.execute("SELECT id, name, owner_works_as_engineer FROM studios WHERE id = ?", (studio_id,)).fetchone()
        if not studio:
            conn.close()
            self._send_json({"ok": False, "error": "Studio not found."}, 404)
            return
        sd = dict(studio)
        val_param = p.get("owner_works_as_engineer")
        if val_param is None:
            new_val = 0 if int(sd.get("owner_works_as_engineer") or 0) == 1 else 1
        else:
            new_val = 1 if (val_param is True or str(val_param).strip().lower() in ("1", "true", "yes")) else 0

        cur.execute("UPDATE studios SET owner_works_as_engineer = ? WHERE id = ?", (new_val, studio_id))

        owner_row = cur.execute(
            "SELECT name FROM users WHERE role = 'studio' AND (studio_id = ? OR studio_id = ?) AND LOWER(COALESCE(staff_role, 'owner')) = 'owner' ORDER BY id ASC LIMIT 1",
            (studio_id, sd["id"]),
        ).fetchone()
        owner_name = owner_row["name"] if owner_row else f"{sd['name']} Owner"
        owner_eng_id = f"eng-owner-{studio_id}"
        if new_val == 1:
            cur.execute(
                """
                INSERT INTO engineers (id, studio_id, name, specialty, hourly_or_shift_rate, is_active)
                VALUES (?, ?, ?, 'Studio Owner & Engineer', 0, 1)
                ON CONFLICT(id) DO UPDATE SET name = EXCLUDED.name, is_active = 1
                """,
                (owner_eng_id, studio_id, f"{owner_name} (Owner)"),
            )
        else:
            cur.execute("UPDATE engineers SET is_active = 0 WHERE id = ? AND studio_id = ?", (owner_eng_id, studio_id))

        conn.commit()
        conn.close()
        self._send_json(
            {
                "ok": True,
                "studio_id": studio_id,
                "owner_works_as_engineer": bool(new_val),
                "engineer_id": owner_eng_id,
            },
            200,
        )

    def handle_admin_set_plan(self, p):
        """POST /api/admin/studios/set-plan — Founder Admin only manual plan/pilot override."""
        user = self.get_current_user()
        if not user:
            self._send_json({"ok": False, "error": "Authentication required."}, 401)
            return
        if user.get("role") != "admin":
            self._send_json({"ok": False, "error": "Forbidden: Founder Admin credentials required."}, 403)
            return

        studio_id = resolve_studio_id(p.get("studio_id"))
        plan_tier = (p.get("plan_tier") or "free").strip().lower()
        plan_status = (p.get("plan_status") or "active").strip().lower()
        billing_cycle = (p.get("billing_cycle") or "monthly").strip().lower()
        trial_ends_at = (p.get("trial_ends_at") or "").strip()
        plan_expires_at = (p.get("plan_expires_at") or "").strip()

        if not studio_id or plan_tier not in ("free", "pro") or plan_status not in ("active", "trialing", "past_due", "cancelled"):
            self._send_json({"ok": False, "error": "Invalid studio_id, plan_tier, or plan_status."}, 400)
            return

        if plan_tier == "pro" and plan_status == "trialing" and not trial_ends_at:
            trial_ends_at = (datetime.now() + timedelta(days=30)).strftime("%Y-%m-%d")

        conn = get_db()
        cur = conn.cursor()
        studio = cur.execute("SELECT * FROM studios WHERE id = ?", (studio_id,)).fetchone()
        if not studio:
            conn.close()
            self._send_json({"ok": False, "error": "Studio not found."}, 404)
            return

        temp_sd = {
            **dict(studio),
            "plan_tier": plan_tier,
            "plan_status": plan_status,
            "trial_ends_at": trial_ends_at,
            "plan_expires_at": plan_expires_at,
        }
        sub_tier = "pro_saas" if studio_has_pro(temp_sd) else "free"
        cur.execute(
            """
            UPDATE studios
            SET plan_tier = ?,
                plan_status = ?,
                billing_cycle = ?,
                trial_ends_at = ?,
                plan_expires_at = ?,
                subscription_tier = ?
            WHERE id = ?
            """,
            (plan_tier, plan_status, billing_cycle, trial_ends_at, plan_expires_at, sub_tier, studio_id),
        )
        conn.commit()
        updated = cur.execute("SELECT * FROM studios WHERE id = ?", (studio_id,)).fetchone()
        conn.close()
        self._send_json({"ok": True, "subscription": self._build_subscription_payload(updated)}, 200)

    def handle_admin_set_cashfree_vendor(self, p):
        """POST /api/admin/studios/set-cashfree-vendor — Founder Admin only Easy Split vendor link."""
        user = self.get_current_user()
        if not user:
            self._send_json({"ok": False, "error": "Authentication required."}, 401)
            return
        if user.get("role") != "admin":
            self._send_json({"ok": False, "error": "Forbidden: Founder Admin credentials required."}, 403)
            return

        studio_id = resolve_studio_id(p.get("studio_id"))
        vendor_id = str(p.get("cashfree_vendor_id") or "").strip()
        raw_status = str(p.get("cashfree_vendor_status") or ("active" if vendor_id else "not_linked")).strip().lower()
        if not studio_id:
            self._send_json({"ok": False, "error": "Missing studio_id."}, 400)
            return
        if raw_status not in ("not_linked", "pending", "active"):
            self._send_json({"ok": False, "error": "Invalid cashfree_vendor_status."}, 400)
            return
        if raw_status == "active" and not vendor_id:
            self._send_json({"ok": False, "error": "cashfree_vendor_id is required when status is 'active'."}, 400)
            return
        if not vendor_id:
            raw_status = "not_linked"

        conn = get_db()
        cur = conn.cursor()
        studio = cur.execute("SELECT id, name FROM studios WHERE id = ?", (studio_id,)).fetchone()
        if not studio:
            conn.close()
            self._send_json({"ok": False, "error": "Studio not found."}, 404)
            return

        cur.execute(
            "UPDATE studios SET cashfree_vendor_id = ?, cashfree_vendor_status = ? WHERE id = ?",
            (vendor_id, raw_status, studio_id),
        )
        conn.commit()
        conn.close()
        self._send_json(
            {
                "ok": True,
                "studio_id": studio_id,
                "cashfree_vendor_id": vendor_id,
                "cashfree_vendor_status": raw_status,
            },
            200,
        )

    def handle_admin_sync_cashfree_vendor(self, p):
        """POST /api/admin/studios/sync-cashfree-vendor — Create/register vendor in Cashfree Easy Split."""
        user = self.get_current_user()
        if not user:
            self._send_json({"ok": False, "error": "Authentication required."}, 401)
            return
        if user.get("role") != "admin":
            self._send_json({"ok": False, "error": "Forbidden: Founder Admin credentials required."}, 403)
            return

        studio_id = resolve_studio_id(p.get("studio_id"))
        if not studio_id:
            self._send_json({"ok": False, "error": "Missing studio_id."}, 400)
            return

        cfg = get_cashfree_config()
        if not (cfg["app_id"] and cfg["secret_key"]):
            self._send_json({"ok": False, "error": "Cashfree API credentials not configured on server."}, 503)
            return

        conn = get_db()
        cur = conn.cursor()
        st_row = cur.execute("SELECT * FROM studios WHERE id = ?", (studio_id,)).fetchone()
        if not st_row:
            conn.close()
            self._send_json({"ok": False, "error": "Studio not found."}, 404)
            return

        sd = dict(st_row)
        vendor_id = str(p.get("cashfree_vendor_id") or sd.get("cashfree_vendor_id") or f"EVO_{re.sub(r'[^A-Za-z0-9]', '', studio_id)[:20]}").strip()
        email = str(p.get("email") or f"{vendor_id.lower()}@evostudio.in").strip()
        phone = normalize_phone(p.get("phone") or sd.get("contact_phone") or "")
        bank_holder = str(p.get("bank_holder_name") or sd.get("bank_holder_name") or sd.get("name") or "").strip()
        bank_acc = re.sub(r"\s+", "", str(p.get("bank_account_number") or sd.get("bank_account_number") or "").strip())
        bank_ifsc = str(p.get("bank_ifsc") or sd.get("bank_ifsc") or "").strip().upper()
        upi_id = str(p.get("upi_id") or sd.get("upi_id") or "").strip()

        if not phone or (not (bank_acc and bank_ifsc) and not upi_id):
            conn.close()
            self._send_json(
                {"ok": False, "error": "Studio requires phone and either bank account + IFSC or UPI ID to sync vendor."},
                400,
            )
            return

        vendor_payload: Dict[str, Any] = {
            "vendor_id": vendor_id,
            "status": "ACTIVE",
            "name": (sd.get("name") or bank_holder)[:100],
            "email": email,
            "phone": phone,
            "verify_account": bool(p.get("verify_account", False)),
            "dashboard_access": False,
            "schedule_option": 1,
        }
        if bank_acc and bank_ifsc:
            vendor_payload["bank"] = {
                "account_number": bank_acc,
                "account_holder": bank_holder or sd.get("name") or "Studio Partner",
                "ifsc": bank_ifsc,
            }
        if upi_id:
            vendor_payload["upi"] = {
                "vpa": upi_id,
                "account_holder": bank_holder or sd.get("name") or "Studio Partner",
            }

        try:
            cf_resp = cashfree_api_request("POST", "/easy-split/vendors", vendor_payload)
        except Exception as e:
            conn.close()
            self._send_json({"ok": False, "error": str(e)}, 502)
            return

        cf_status_raw = str(cf_resp.get("status") or "ACTIVE").strip().lower()
        new_status = "active" if cf_status_raw == "active" else "pending"
        cur.execute(
            "UPDATE studios SET cashfree_vendor_id = ?, cashfree_vendor_status = ? WHERE id = ?",
            (vendor_id, new_status, studio_id),
        )
        conn.commit()
        conn.close()
        self._send_json(
            {
                "ok": True,
                "studio_id": studio_id,
                "cashfree_vendor_id": vendor_id,
                "cashfree_vendor_status": new_status,
                "cashfree_response": cf_resp,
            },
            200,
        )

    def handle_support_create_ticket(self, p):
        """POST /api/support/tickets/create — Logged-in Creator, Studio Owner, or Engineer."""
        user = self.get_current_user()
        if not user:
            self._send_json({"ok": False, "error": "Authentication required."}, 401)
            return

        role = (user.get("role") or "").strip().lower()
        staff_role = (user.get("staff_role") or "").strip().lower()
        if role == "creator":
            user_role = "creator"
        elif role == "studio" and staff_role == "engineer":
            user_role = "engineer"
        elif role == "studio":
            user_role = "studio"
        elif role == "admin":
            user_role = "guest"
        else:
            user_role = "guest"

        category = (p.get("category") or "other").strip().lower()
        if category not in ("dispute", "refund", "onboarding", "bug", "other"):
            category = "other"

        subject = str(p.get("subject") or "").strip()[:160]
        message = str(p.get("message") or "").strip()[:4000]
        booking_code = str(p.get("booking_code") or "").strip().upper()[:40]

        if not subject or not message:
            self._send_json({"ok": False, "error": "Subject and message are required."}, 400)
            return

        now_iso = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        year = datetime.now().strftime("%Y")
        tid = f"sup-{secrets.token_hex(6)}"
        user_phone = str(user.get("phone") or "").strip()
        user_name = str(user.get("name") or "").strip()
        studio_id = resolve_studio_id(user.get("studio_id")) if user.get("studio_id") else ""

        conn = get_db()
        cur = conn.cursor()
        cnt_row = cur.execute("SELECT COUNT(*) FROM support_tickets").fetchone()
        next_num = int(cnt_row[0] if cnt_row else 0) + 1
        ticket_code = f"SUP-{year}-{next_num:03d}"

        cur.execute(
            """
            INSERT INTO support_tickets (
                id, ticket_code, user_phone, user_name, user_role, studio_id,
                booking_code, category, subject, message, status, admin_reply,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'open', '', ?, ?)
            """,
            (
                tid,
                ticket_code,
                user_phone,
                user_name,
                user_role,
                studio_id,
                booking_code,
                category,
                subject,
                message,
                now_iso,
                now_iso,
            ),
        )
        conn.commit()
        conn.close()
        self._send_json({"ok": True, "ticket_code": ticket_code, "id": tid, "status": "open"}, 200)

    def handle_support_my_tickets(self):
        """GET /api/support/my-tickets — Returns only the signed-in user's own tickets."""
        user = self.get_current_user()
        if not user:
            self._send_json({"ok": False, "error": "Authentication required."}, 401)
            return

        user_phone = str(user.get("phone") or "").strip()
        conn = get_db()
        cur = conn.cursor()
        rows = cur.execute(
            """
            SELECT * FROM support_tickets
            WHERE user_phone = ?
            ORDER BY created_at DESC, rowid DESC
            """
            if DB_BACKEND != "postgres"
            else """
            SELECT * FROM support_tickets
            WHERE user_phone = ?
            ORDER BY created_at DESC, id DESC
            """,
            (user_phone,),
        ).fetchall()
        conn.close()
        self._send_json({"ok": True, "tickets": [dict(r) for r in rows]}, 200)

    def handle_admin_support_tickets(self):
        """GET /api/admin/support-tickets — Founder Admin only."""
        user = self.get_current_user()
        if not user:
            self._send_json({"ok": False, "error": "Authentication required."}, 401)
            return
        if user.get("role") != "admin":
            self._send_json({"ok": False, "error": "Forbidden: Founder Admin credentials required."}, 403)
            return

        conn = get_db()
        cur = conn.cursor()
        rows = cur.execute(
            """
            SELECT * FROM support_tickets
            ORDER BY created_at DESC, id DESC
            """
        ).fetchall()
        conn.close()
        self._send_json({"ok": True, "tickets": [dict(r) for r in rows]}, 200)

    def handle_admin_update_support_ticket(self, p):
        """POST /api/admin/support-tickets/update — Founder Admin only."""
        user = self.get_current_user()
        if not user:
            self._send_json({"ok": False, "error": "Authentication required."}, 401)
            return
        if user.get("role") != "admin":
            self._send_json({"ok": False, "error": "Forbidden: Founder Admin credentials required."}, 403)
            return

        ticket_id = str(p.get("id") or "").strip()
        ticket_code = str(p.get("ticket_code") or "").strip()
        status = str(p.get("status") or "").strip().lower()
        admin_reply = str(p.get("admin_reply") if p.get("admin_reply") is not None else "").strip()[:4000]

        if not ticket_id and not ticket_code:
            self._send_json({"ok": False, "error": "Ticket id or ticket_code is required."}, 400)
            return
        if status and status not in ("open", "in_progress", "resolved"):
            self._send_json({"ok": False, "error": "Invalid status. Must be open, in_progress, or resolved."}, 400)
            return

        conn = get_db()
        cur = conn.cursor()
        if ticket_id:
            existing = cur.execute("SELECT * FROM support_tickets WHERE id = ?", (ticket_id,)).fetchone()
        else:
            existing = cur.execute("SELECT * FROM support_tickets WHERE ticket_code = ?", (ticket_code,)).fetchone()

        if not existing:
            conn.close()
            self._send_json({"ok": False, "error": "Support ticket not found."}, 404)
            return

        existing_d = dict(existing)
        new_status = status or existing_d.get("status") or "open"
        now_iso = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cur.execute(
            """
            UPDATE support_tickets
            SET status = ?, admin_reply = ?, updated_at = ?
            WHERE id = ?
            """,
            (new_status, admin_reply, now_iso, existing_d["id"]),
        )
        linked_bk_id = str(existing_d.get("booking_id") or "").strip()
        if new_status == "resolved" and linked_bk_id and str(existing_d.get("category") or "").lower() == "dispute":
            cur.execute("UPDATE bookings SET dispute_status = 'resolved' WHERE id = ?", (linked_bk_id,))
        conn.commit()
        updated = cur.execute("SELECT * FROM support_tickets WHERE id = ?", (existing_d["id"],)).fetchone()
        conn.close()
        self._send_json({"ok": True, "ticket": dict(updated)}, 200)

    def handle_public_pay_info(self, parsed):
        """Public signed-token endpoint returning minimal client-safe payment info."""
        qs = urllib.parse.parse_qs(parsed.query)
        token = (qs.get("token", [""])[0] or "").strip()
        claims = verify_pay_link_token(token)
        if not claims:
            self._send_json({"ok": False, "error": "Invalid or tampered payment link token."}, 403)
            return

        conn = get_db()
        cur = conn.cursor()
        bk_row = cur.execute(
            "SELECT * FROM bookings WHERE id = ? AND studio_id = ?",
            (claims["bid"], claims["sid"]),
        ).fetchone()
        if not bk_row:
            conn.close()
            self._send_json({"ok": False, "error": "Booking not found."}, 404)
            return

        bk = dict(bk_row)
        studio_row = cur.execute("SELECT * FROM studios WHERE id = ?", (bk["studio_id"],)).fetchone()
        studio = dict(studio_row) if studio_row else {}
        is_gst_reg = bool(studio.get("gst_registered", 1))
        pmt_rows = [
            dict(r)
            for r in cur.execute("SELECT * FROM booking_payments WHERE booking_id = ?", (bk["id"],)).fetchall()
        ]
        fin = compute_booking_financials(bk, is_gst_reg, pmt_rows)
        conn.close()

        is_settled = (
            fin["payment_status"] == "paid"
            or bk.get("payment_status") == "paid"
            or (bk.get("status") == "completed" and (bk.get("balance_payment_status") == "paid_full" or fin["remaining_inr"] == 0))
        )
        balance_due_paise = 0 if is_settled else fin["remaining_paise"]
        payment_status = "paid" if is_settled else fin["payment_status"]

        self._send_json(
            {
                "ok": True,
                "studio_name": studio.get("name") or "Studio",
                "project_title": bk.get("creator_project") or "",
                "booking_code": bk.get("booking_code") or "",
                "room_name": bk.get("room_name") or "",
                "slot_date": bk.get("booking_date") or "",
                "payment_due_date": bk.get("payment_due_date") or "",
                "gross_total_paise": fin["gross_paise"],
                "paid_paise": fin["paid_paise"],
                "balance_due_paise": balance_due_paise,
                "balance_due": paise_to_inr(balance_due_paise),
                "payment_status": payment_status,
                "gst_registered": is_gst_reg,
                "studio_upi_id": studio.get("upi_id") or "",
            },
            200,
        )

    def handle_public_create_pay_order(self, p):
        """Public signed-token endpoint to create a Cashfree balance payment order."""
        token = (p.get("token") or "").strip()
        claims = verify_pay_link_token(token)
        if not claims:
            self._send_json({"ok": False, "error": "Invalid or tampered payment link token."}, 403)
            return

        cfg = get_cashfree_config()
        has_creds = bool(cfg["app_id"] and cfg["secret_key"])
        if not has_creds and not cfg["allow_mock"]:
            self._send_json({"ok": False, "error": "Online payment activating soon — please pay via UPI/Bank Transfer."}, 503)
            return

        conn = get_db()
        cur = conn.cursor()
        bk_row = cur.execute(
            "SELECT * FROM bookings WHERE id = ? AND studio_id = ?",
            (claims["bid"], claims["sid"]),
        ).fetchone()
        if not bk_row:
            conn.close()
            self._send_json({"ok": False, "error": "Booking not found."}, 404)
            return

        bk = dict(bk_row)
        err, status_code, prepared = self._prepare_balance_payment(
            cur,
            {"booking_id": bk["id"], "public_pay_link": True},
        )
        if err:
            conn.close()
            self._send_json({"ok": False, **err}, status_code)
            return

        amount_inr = int(prepared["payable_now"])
        if amount_inr <= 0:
            conn.close()
            self._send_json({"ok": False, "error": "Booking is already paid in full."}, 400)
            return

        order_id = f"EVO_PUB_{int(time.time())}_{secrets.token_hex(4)}"
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        cust_phone = normalize_phone(bk.get("creator_phone") or "") or "9840122334"
        order_payload = {
            "booking_id": bk["id"],
            "public_pay_link": True,
            "selected_date": bk.get("booking_date"),
        }

        cur.execute(
            """
            INSERT INTO payment_orders (
                order_id, purpose, user_phone, booking_id, payload_json,
                amount_inr, cf_order_id, payment_session_id, status, created_at, paid_at
            ) VALUES (?, 'balance', ?, ?, ?, ?, ?, ?, 'pending', ?, NULL)
            """,
            (
                order_id,
                cust_phone,
                bk["id"],
                json.dumps(order_payload),
                amount_inr,
                None,
                None,
                now_str,
            ),
        )
        conn.commit()

        if has_creds:
            try:
                cf_body = {
                    "order_id": order_id,
                    "order_amount": float(amount_inr),
                    "order_currency": "INR",
                    "customer_details": {
                        "customer_id": f"cust_{cust_phone}",
                        "customer_name": (bk.get("creator_name") or "Evostudio Client")[:100],
                        "customer_phone": cust_phone,
                    },
                    "order_tags": {
                        "purpose": "balance",
                        "booking_id": str(bk["id"]),
                    },
                }
                order_splits = build_cashfree_order_splits(studio_row=prepared.get("studio"))
                if order_splits:
                    cf_body["order_splits"] = order_splits
                cf_resp = cashfree_api_request("POST", "/orders", cf_body)
                cf_order_id = str(cf_resp.get("cf_order_id") or "")
                payment_session_id = str(cf_resp.get("payment_session_id") or "")
                if not payment_session_id:
                    raise RuntimeError("Cashfree did not return payment_session_id")
            except Exception as e:
                conn.close()
                self._send_json({"ok": False, "error": str(e)}, 502)
                return
        else:
            cf_order_id = f"mock_cf_{order_id}"
            payment_session_id = f"session_mock_{order_id}"

        cur.execute(
            "UPDATE payment_orders SET cf_order_id = ?, payment_session_id = ? WHERE order_id = ?",
            (cf_order_id, payment_session_id, order_id),
        )
        conn.commit()
        conn.close()

        self._send_json(
            {
                "ok": True,
                "order_id": order_id,
                "payment_session_id": payment_session_id,
                "cf_env": cfg["cf_env"],
                "amount_inr": amount_inr,
            },
            200,
        )

    def handle_cart_checkout(self, p):
        """
        Multi-Studio Cart Checkout with 10% Token Advance Protection & T+1 Studio Bank Payout Scheduling.
        """
        items = p.get("items") or []
        if not items:
            self._send_json({"error": "Cart is empty"}, 400)
            return

        creator_name = p.get("creator_name", "Karthik Subbaraj").strip()
        creator_phone = p.get("creator_phone", "+91 98401 22334").strip()
        creator_project = p.get("creator_project", "Multi-Studio Post Session").strip()
        attendee_name = str(p.get("attendee_name") or "").strip()[:120]
        attendee_phone = str(p.get("attendee_phone") or "").strip()[:32]
        perk_id = p.get("loyalty_perk_id") or None
        notes = p.get("notes", "").strip()
        selected_date = p.get("selected_date") or items[0]["slot_date"]

        conn = get_db()
        cur = conn.cursor()
        wallet = cur.execute("SELECT * FROM creator_wallet LIMIT 1").fetchone()

        pts_redeemed = 0
        perk_label = None
        if perk_id:
            if perk_id == "perk-buffer-1hr":
                pts_redeemed = 200
                perk_label = "+1 Bonus Buffer Hour (200 pts)"
            elif perk_id == "perk-discount-10":
                pts_redeemed = 350
                perk_label = "10% Partner Studio Discount (350 pts)"
            elif perk_id == "perk-priority-hold":
                pts_redeemed = 500
                perk_label = "Priority Multi-Suite Hold (500 pts)"

            if wallet and wallet["loyalty_points"] < pts_redeemed:
                conn.close()
                self._send_json({"error": "Insufficient EvoPoints in wallet for this Perk Pass."}, 400)
                return

        free_studio_dates_in_cart = set()
        free_studio_month_adds = {}
        claimed_engineer_slots = set()

        for it in items:
            slot_hours = sorted([int(h) for h in it["slot_hours"]])
            shift_id = it.get("shift_id")
            shift_name = it.get("shift_name")
            booking_mode = it.get("booking_mode")
            if shift_id:
                for sp in SHIFT_PRESETS:
                    if sp["id"] == shift_id:
                        if not shift_name:
                            shift_name = sp["name"]
                        if not booking_mode:
                            booking_mode = "shift"
                        if not it.get("slot_hours"):
                            slot_hours = sorted(sp["hours"])
                            it["slot_hours"] = slot_hours
                        break

            is_overnight = (
                (shift_id == "overnight")
                or (shift_name and "overnight" in shift_name.lower())
                or (21 in slot_hours and 0 in slot_hours)
            )
            next_date_str = (datetime.strptime(it["slot_date"], "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%d")

            st_row = cur.execute("SELECT id, name, subscription_tier FROM studios WHERE id = ?", (it["studio_id"],)).fetchone()
            if st_row and st_row["subscription_tier"] == "free":
                if len(slot_hours) > 1:
                    conn.close()
                    self._send_json(
                        {
                            "error": f"{st_row['name']} accepts 1-hour online slot bookings per session. Please select a single 1-hour slot or contact the studio for custom call sheets."
                        },
                        409,
                    )
                    return

                existing_daily_cnt = cur.execute(
                    "SELECT COUNT(*) FROM bookings WHERE studio_id = ? AND booking_date = ? AND status NOT IN ('cancelled', 'no_show')",
                    (it["studio_id"], it["slot_date"]),
                ).fetchone()[0]
                month_prefix = it["slot_date"][:7]
                existing_monthly_cnt = cur.execute(
                    "SELECT COUNT(*) FROM bookings WHERE studio_id = ? AND substr(booking_date, 1, 7) = ? AND status NOT IN ('cancelled', 'no_show')",
                    (it["studio_id"], month_prefix),
                ).fetchone()[0]

                key = (it["studio_id"], it["slot_date"])
                m_key = (it["studio_id"], month_prefix)
                projected_monthly = existing_monthly_cnt + free_studio_month_adds.get(m_key, 0) + 1

                if existing_monthly_cnt >= 10 or projected_monthly > 10:
                    conn.close()
                    self._send_json(
                        {
                            "error": f"Online slots for {st_row['name']} are currently filled. Please message the studio on WhatsApp for direct availability."
                        },
                        409,
                    )
                    return

                if existing_daily_cnt >= 1 or key in free_studio_dates_in_cart:
                    conn.close()
                    self._send_json(
                        {
                            "error": f"Online slots for {st_row['name']} are filled for {it['slot_date']}. Please select tomorrow's date or contact the studio."
                        },
                        409,
                    )
                    return
                free_studio_dates_in_cart.add(key)
                free_studio_month_adds[m_key] = free_studio_month_adds.get(m_key, 0) + 1

            # Room slot conflict check
            if is_overnight:
                taken_d1 = cur.execute(
                    "SELECT slot_hour FROM room_slots WHERE room_id = ? AND slot_date = ? AND slot_hour IN (21, 22, 23)",
                    (it["room_id"], it["slot_date"]),
                ).fetchall()
                taken_d2 = cur.execute(
                    "SELECT slot_hour FROM room_slots WHERE room_id = ? AND slot_date = ? AND slot_hour IN (0, 1, 2, 3, 4)",
                    (it["room_id"], next_date_str),
                ).fetchall()
                if taken_d1 or taken_d2:
                    conn.close()
                    self._send_json({"error": "One or more slots in your cart were just taken."}, 409)
                    return
            else:
                placeholders = ",".join(["?"] * len(slot_hours))
                taken = cur.execute(
                    f"SELECT slot_hour FROM room_slots WHERE room_id = ? AND slot_date = ? AND slot_hour IN ({placeholders})",
                    [it["room_id"], it["slot_date"]] + slot_hours,
                ).fetchall()
                if taken:
                    conn.close()
                    self._send_json({"error": "One or more slots in your cart were just taken."}, 409)
                    return

            # Engineer conflict check
            engineer_id = it.get("engineer_id")
            if engineer_id:
                if is_overnight:
                    req_pairs = [(it["slot_date"], h) for h in [21, 22, 23]] + [(next_date_str, h) for h in [0, 1, 2, 3, 4]]
                else:
                    req_pairs = [(it["slot_date"], h) for h in slot_hours]

                for pair in req_pairs:
                    if (engineer_id, pair) in claimed_engineer_slots:
                        conn.close()
                        self._send_json({"error": "Engineer is double-booked across sessions in this order."}, 409)
                        return
                    claimed_engineer_slots.add((engineer_id, pair))

                eng_bks = cur.execute(
                    "SELECT id, booking_date, slot_hours_json, booking_mode, shift_name FROM bookings WHERE engineer_id = ? AND status NOT IN ('cancelled', 'no_show')",
                    (engineer_id,),
                ).fetchall()
                eng_row = cur.execute("SELECT name FROM engineers WHERE id = ?", (engineer_id,)).fetchone()
                eng_name = eng_row["name"] if eng_row else engineer_id

                for eb in eng_bks:
                    eb_date = eb["booking_date"]
                    eb_hours = json.loads(eb["slot_hours_json"])
                    eb_next_date = (datetime.strptime(eb_date, "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%d")
                    is_eb_overnight = (eb["shift_name"] and "overnight" in eb["shift_name"].lower()) or (21 in eb_hours and 0 in eb_hours)

                    for h in eb_hours:
                        if is_eb_overnight and h < 12:
                            eb_pair = (eb_next_date, h)
                        else:
                            eb_pair = (eb_date, h)

                        if eb_pair in req_pairs:
                            conn.close()
                            self._send_json(
                                {
                                    "error": f"Engineer {eng_name} is already booked for overlapping hours on {eb_pair[0]}. Please choose another engineer or time slot."
                                },
                                409,
                            )
                            return

        order_group_id = f"ORD-{int(datetime.now().timestamp()) % 10000:04d}"
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        tomorrow_str = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
        created_codes = []
        total_token_paid = 0

        for idx, it in enumerate(items):
            studio_id = it["studio_id"]
            room_id = it["room_id"]
            slot_date = it["slot_date"]
            slot_hours = sorted([int(h) for h in it["slot_hours"]])
            item_service_note = it.get("service_note") or notes
            shift_id = it.get("shift_id")
            shift_name = it.get("shift_name")
            booking_mode = it.get("booking_mode")
            engineer_id = it.get("engineer_id")

            if shift_id:
                for sp in SHIFT_PRESETS:
                    if sp["id"] == shift_id:
                        if not shift_name:
                            shift_name = sp["name"]
                        booking_mode = "shift"
                        break

            if not booking_mode:
                booking_mode = "shift" if shift_name else "hourly"

            room = cur.execute("SELECT * FROM studio_rooms WHERE id = ?", (room_id,)).fetchone()
            studio = cur.execute("SELECT * FROM studios WHERE id = ?", (studio_id,)).fetchone()

            is_overnight = (
                (shift_id == "overnight")
                or (shift_name and "overnight" in shift_name.lower())
                or (21 in slot_hours and 0 in slot_hours)
            )
            next_date_str = (datetime.strptime(slot_date, "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%d")
            overnight_rate = room["overnight_rate"] if ("overnight_rate" in room.keys() and room["overnight_rate"]) else room["full_day_rate"]

            if booking_mode == "shift":
                if is_overnight:
                    booking_type = "overnight"
                    subtotal = overnight_rate
                elif shift_id == "fullday" or (shift_name and "full day" in shift_name.lower()):
                    booking_type = "full_day"
                    subtotal = room["full_day_rate"]
                else:
                    booking_type = "half_day"
                    subtotal = room["half_day_rate"]
            else:
                num_hours = len(slot_hours)
                if is_overnight:
                    booking_type = "overnight"
                    subtotal = overnight_rate
                elif num_hours >= 8:
                    booking_type = "full_day"
                    subtotal = room["full_day_rate"] + ((num_hours - 8) * room["hourly_rate"])
                elif num_hours >= 4:
                    booking_type = "half_day"
                    subtotal = room["half_day_rate"] + ((num_hours - 4) * room["hourly_rate"])
                else:
                    booking_type = "hourly"
                    subtotal = num_hours * room["hourly_rate"]

            discount_amount = 0
            if idx == 0 and perk_id == "perk-discount-10":
                discount_amount = min(1000, int(round(subtotal * 0.10)))

            estimated_amount = max(0, subtotal - discount_amount)
            token_amount = max(100, int(round(estimated_amount * 0.10)))
            total_token_paid += token_amount

            bk_seq = cur.execute("SELECT COUNT(*) FROM bookings").fetchone()[0] + 810
            while cur.execute(
                "SELECT 1 FROM bookings WHERE id = ? OR booking_code = ?",
                (f"bk-{bk_seq}", f"EVO-2026-{bk_seq}"),
            ).fetchone():
                bk_seq += 1
            booking_id = f"bk-{bk_seq}"
            booking_code = f"EVO-2026-{bk_seq}"
            created_codes.append(booking_code)
            pin = generate_check_in_pin()
            voucher = generate_handoff_voucher()

            cur.execute(
                """
                INSERT INTO bookings (
                    id, booking_code, order_group_id, studio_id, room_id, room_name,
                    creator_name, creator_phone, creator_project, booking_date,
                    slot_hours_json, booking_type, status, loyalty_perk_id,
                    loyalty_perk_label, loyalty_points_redeemed, subtotal_amount,
                    discount_amount, estimated_amount, token_amount, token_payment_status,
                    payout_status, payout_date, advance_paid, notes, created_at,
                    check_in_pin, checked_in, delivery_mode, delivery_file_label,
                    preview_url, master_url, handoff_voucher, overtime_notes,
                    final_bill_approved, evotrap_locked, evotrap_file_count,
                    evotrap_recovery_json, tds_rate, tds_amount, tds_pan,
                    paid_net_of_tds, engineer_id, booking_mode, shift_name,
                    attendee_name, attendee_phone
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    booking_id,
                    booking_code,
                    order_group_id,
                    studio_id,
                    room_id,
                    room["name"],
                    creator_name,
                    creator_phone,
                    creator_project,
                    slot_date,
                    json.dumps(slot_hours),
                    booking_type,
                    "requested",
                    perk_id if idx == 0 else None,
                    perk_label if idx == 0 else None,
                    pts_redeemed if idx == 0 else 0,
                    subtotal,
                    discount_amount,
                    estimated_amount,
                    token_amount,
                    "paid_escrow",
                    "scheduled_t1",
                    tomorrow_str,
                    token_amount,
                    item_service_note,
                    now_str,
                    pin,
                    0,
                    "cloud_link",
                    f"{creator_project} — Master Package",
                    "https://vimeo.com/showcase/atmos-reel",
                    "https://drive.google.com/drive/folders/evostudio-master",
                    voucher,
                    None,
                    0,
                    0,
                    0,
                    None,
                    0.0,
                    0,
                    None,
                    0,
                    engineer_id,
                    booking_mode,
                    shift_name,
                    attendee_name,
                    attendee_phone,
                ),
            )
            if token_amount > 0:
                cur.execute(
                    """
                    INSERT INTO booking_payments (
                        id, booking_id, amount_paise, payment_method,
                        transaction_reference, recorded_by, payment_source,
                        idempotency_key, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(idempotency_key) DO NOTHING
                    """,
                    (
                        f"bp-tok-{booking_id}",
                        booking_id,
                        int(token_amount) * 100,
                        "cashfree",
                        f"TOK-{booking_code}",
                        creator_phone,
                        "cashfree",
                        f"checkout_token:{booking_id}",
                        now_str,
                    ),
                )
            cur.execute(
                "UPDATE bookings SET payment_status = ?, negotiated_amount_paise = ? WHERE id = ?",
                (
                    "advance_received" if token_amount > 0 else "unpaid",
                    int(estimated_amount) * 100,
                    booking_id,
                ),
            )

            if is_overnight:
                for hr in [21, 22, 23]:
                    cur.execute(
                        """
                        INSERT INTO room_slots (studio_id, room_id, slot_date, slot_hour, status, booking_id, blocked_reason, updated_by)
                        VALUES (?, ?, ?, ?, 'booked', ?, ?, 'creator')
                        ON CONFLICT (room_id, slot_date, slot_hour) DO UPDATE SET
                            status = EXCLUDED.status,
                            booking_id = EXCLUDED.booking_id,
                            blocked_reason = EXCLUDED.blocked_reason,
                            updated_by = EXCLUDED.updated_by
                        """,
                        (
                            studio_id,
                            room_id,
                            slot_date,
                            hr,
                            booking_id,
                            f"10% Token Paid ({booking_code}): {creator_project}",
                        ),
                    )
                for hr in [0, 1, 2, 3, 4]:
                    cur.execute(
                        """
                        INSERT INTO room_slots (studio_id, room_id, slot_date, slot_hour, status, booking_id, blocked_reason, updated_by)
                        VALUES (?, ?, ?, ?, 'booked', ?, ?, 'creator')
                        ON CONFLICT (room_id, slot_date, slot_hour) DO UPDATE SET
                            status = EXCLUDED.status,
                            booking_id = EXCLUDED.booking_id,
                            blocked_reason = EXCLUDED.blocked_reason,
                            updated_by = EXCLUDED.updated_by
                        """,
                        (
                            studio_id,
                            room_id,
                            next_date_str,
                            hr,
                            booking_id,
                            f"10% Token Paid ({booking_code}): {creator_project}",
                        ),
                    )
            else:
                for hr in slot_hours:
                    cur.execute(
                        """
                        INSERT INTO room_slots (studio_id, room_id, slot_date, slot_hour, status, booking_id, blocked_reason, updated_by)
                        VALUES (?, ?, ?, ?, 'booked', ?, ?, 'creator')
                        ON CONFLICT (room_id, slot_date, slot_hour) DO UPDATE SET
                            status = EXCLUDED.status,
                            booking_id = EXCLUDED.booking_id,
                            blocked_reason = EXCLUDED.blocked_reason,
                            updated_by = EXCLUDED.updated_by
                        """,
                        (
                            studio_id,
                            room_id,
                            slot_date,
                            hr,
                            booking_id,
                            f"10% Token Paid ({booking_code}): {creator_project}",
                        ),
                    )

            pay_seq = cur.execute("SELECT COUNT(*) FROM token_payouts").fetchone()[0] + 201
            while cur.execute("SELECT 1 FROM token_payouts WHERE id = ?", (f"pay-{pay_seq}",)).fetchone():
                pay_seq += 1
            payout_id = f"pay-{pay_seq}"
            payment_ref = f"UPI-UTR-{631095000 + pay_seq}"
            transfer_id = f"cf_split_tok_{pay_seq}"
            vendor_id = f"cf_vendor_{studio_id}"
            platform_fee = int(round(token_amount * 0.05))
            studio_payout = token_amount - platform_fee
            cur.execute(
                """
                INSERT INTO token_payouts (
                    id, booking_id, booking_code, studio_id, studio_name,
                    bank_account_label, creator_name, session_total, token_amount,
                    payment_ref, scheduled_for, status, settled_at, created_at,
                    route_transfer_id, easy_split_transfer_id, cashfree_vendor_id,
                    studio_payout_amount, platform_fee_amount
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    payout_id,
                    booking_id,
                    booking_code,
                    studio_id,
                    studio["name"],
                    studio["bank_account_label"],
                    creator_name,
                    estimated_amount,
                    token_amount,
                    payment_ref,
                    f"{tomorrow_str} 10:00 AM (T+1)",
                    "scheduled_t1",
                    None,
                    now_str,
                    transfer_id,
                    transfer_id,
                    vendor_id,
                    studio_payout,
                    platform_fee,
                ),
            )

            cur.execute(
                """
                INSERT INTO studio_tasks (studio_id, title, category, due_label, client_name, client_phone, is_done)
                VALUES (?, ?, 'follow_up', ?, ?, ?, 0)
                """,
                (
                    studio_id,
                    f"Confirm {len(slot_hours)}hr slot for {room['name']} (10% Token ₹{token_amount} paid in escrow)",
                    "10% Token Paid • Confirm Slot",
                    creator_name,
                    creator_phone,
                ),
            )

        if pts_redeemed > 0 and wallet:
            new_pts = wallet["loyalty_points"] - pts_redeemed
            cur.execute(
                "UPDATE creator_wallet SET loyalty_points = ?, loyalty_tier = ? WHERE phone = ?",
                (new_pts, compute_tier(new_pts), wallet["phone"]),
            )
            cur.execute(
                """
                INSERT INTO loyalty_ledger (creator_phone, studio_id, studio_name, transaction_type, points, description, reference_code, created_at)
                VALUES (?, ?, ?, 'redeemed', ?, ?, ?, ?)
                """,
                (
                    wallet["phone"],
                    items[0]["studio_id"],
                    "Multi-Studio Cart Checkout",
                    -pts_redeemed,
                    f"Redeemed Cross-Platform Perk: {perk_label}",
                    created_codes[0],
                    now_str,
                ),
            )

        conn.commit()
        conn.close()
        state = build_state_payload(selected_date, current_user=self.get_current_user())
        state["created_booking_code"] = created_codes[0]
        state["created_booking_codes"] = created_codes
        state["total_token_paid"] = total_token_paid
        self._send_json(state)

    def handle_booking_dispute(self, p):
        """POST /api/bookings/dispute — Booking-locked dispute with optional proof photo."""
        if not is_rate_limit_disabled():
            dsp_key = ("dispute", self._get_client_ip())
            blocked, retry_after = LIGHT_RATE_LIMITER.check(
                dsp_key, LIGHT_RATE_LIMIT_MAX_REQS, LIGHT_RATE_LIMIT_WINDOW_SEC
            )
            if blocked:
                self._send_rate_limited(
                    retry_after,
                    "Too many dispute submissions. Please wait 15 minutes and try again.",
                )
                return
            LIGHT_RATE_LIMITER.record(dsp_key, LIGHT_RATE_LIMIT_WINDOW_SEC)

        user = self.get_current_user()
        if not user:
            self._send_json({"ok": False, "error": "Authentication required."}, 401)
            return

        booking_id = str(p.get("booking_id") or "").strip()
        reason = str(p.get("reason") or "Session Issue").strip()[:120]
        message = str(p.get("message") or "").strip()[:4000]
        proof_b64 = str(p.get("proof_image_base64") or "").strip()
        proof_filename = str(p.get("proof_filename") or "dispute_proof.jpg").strip()

        if not booking_id:
            self._send_json({"ok": False, "error": "booking_id is required."}, 400)
            return
        if not message:
            self._send_json({"ok": False, "error": "Please describe the issue or dispute."}, 400)
            return

        conn = get_db()
        cur = conn.cursor()
        bk_row = cur.execute("SELECT * FROM bookings WHERE id = ?", (booking_id,)).fetchone()
        if not bk_row:
            conn.close()
            self._send_json({"ok": False, "error": "Booking not found."}, 404)
            return

        bk = dict(bk_row)
        role = user.get("role")
        allowed = False
        if role == "admin":
            allowed = True
        elif role == "studio":
            u_sid = resolve_studio_id(user.get("studio_id"))
            allowed = bool(u_sid and u_sid == bk.get("studio_id"))
        elif role == "creator":
            u_phone = normalize_phone(user.get("phone") or "")
            b_phone = normalize_phone(bk.get("creator_phone") or "")
            allowed = bool(u_phone and b_phone and u_phone == b_phone)

        if not allowed:
            conn.close()
            self._send_json({"ok": False, "error": "Forbidden: You can only dispute your own booking."}, 403)
            return

        proof_url = ""
        if proof_b64:
            try:
                proof_url = save_base64_upload(f"dispute_{booking_id}", proof_filename, proof_b64)
            except UploadValidationError as uve:
                conn.close()
                self._send_json({"ok": False, "error": str(uve)}, uve.status_code)
                return
            except ValueError as ve:
                conn.close()
                self._send_json({"ok": False, "error": str(ve)}, 400)
                return

        ticket_id = f"tkt-dsp-{int(time.time() * 1000)}-{secrets.token_hex(2)}"
        ticket_code = f"DSP-{secrets.token_hex(2).upper()}-{int(time.time()) % 1000:03d}"
        now_iso = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        slot_summary = f"{bk.get('booking_date', '')} · {bk.get('room_name', '')}"
        subject = f"[{bk.get('booking_code', booking_id)}] {reason}"
        full_message = f"Booking: {bk.get('booking_code', booking_id)} ({slot_summary})\nReason: {reason}\n\n{message}"

        cur.execute(
            """
            INSERT INTO support_tickets (
                id, ticket_code, user_phone, user_name, user_role,
                studio_id, booking_id, booking_code, category,
                subject, message, proof_image_url, status,
                admin_reply, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'dispute', ?, ?, ?, 'open', '', ?, ?)
            """,
            (
                ticket_id,
                ticket_code,
                user.get("phone") or "",
                user.get("name") or "",
                role or "",
                bk.get("studio_id") or "",
                booking_id,
                bk.get("booking_code") or "",
                subject,
                full_message,
                proof_url,
                now_iso,
                now_iso,
            ),
        )
        cur.execute("UPDATE bookings SET dispute_status = 'open' WHERE id = ?", (booking_id,))
        conn.commit()
        ticket_row = cur.execute("SELECT * FROM support_tickets WHERE id = ?", (ticket_id,)).fetchone()
        conn.close()
        self._send_json(
            {
                "ok": True,
                "ticket": dict(ticket_row),
                "booking_id": booking_id,
                "dispute_status": "open",
                "proof_image_url": proof_url,
            },
            200,
        )

    def handle_booking_status(self, p):
        booking_id = p["booking_id"]
        new_status = p["status"]
        selected_date = p.get("selected_date")

        conn = get_db()
        cur = conn.cursor()
        bk = cur.execute("SELECT * FROM bookings WHERE id = ?", (booking_id,)).fetchone()
        if not bk:
            conn.close()
            self._send_json({"error": "Booking not found"}, 404)
            return

        if new_status != "no_show":
            if bk["status"] in ("requested", "checked_in", "confirmed") and new_status == "completed":
                conn.close()
                self._send_json(
                    {
                        "error": "Balance payment is locked until the studio delivers output & final bill (delivery_ready)."
                    },
                    400,
                )
                return

        st = cur.execute("SELECT * FROM studios WHERE id = ?", (bk["studio_id"],)).fetchone()
        st_dict = dict(st) if st else {}
        if st_dict and st_dict.get("subscription_tier") == "free" and new_status == "no_show" and p.get("require_pro"):
            conn.close()
            self._send_json(
                {
                    "error": "Booking Management & No-Show Token Controls require the Pro SaaS Plan (₹1,499/mo)."
                },
                403,
            )
            return

        cur.execute("UPDATE bookings SET status = ? WHERE id = ?", (new_status, booking_id))

        if new_status == "confirmed":
            cur.execute(
                "UPDATE room_slots SET status = 'booked', blocked_reason = ? WHERE booking_id = ?",
                (f"Confirmed: {bk['creator_project']}", booking_id),
            )
        elif new_status in ("cancelled", "no_show"):
            cur.execute("DELETE FROM room_slots WHERE booking_id = ?", (booking_id,))
            cur.execute("UPDATE bookings SET session_status = 'cancelled' WHERE id = ?", (booking_id,))
            if new_status == "no_show":
                staff_lat = parse_optional_coord(p.get("staff_lat"), -90.0, 90.0)
                staff_lng = parse_optional_coord(p.get("staff_lng"), -180.0, 180.0)
                studio_lat = parse_optional_coord(st_dict.get("latitude"), -90.0, 90.0)
                studio_lng = parse_optional_coord(st_dict.get("longitude"), -180.0, 180.0)
                allow_remote = int(st_dict.get("allow_remote_sessions") or 0)
                noshow_dist = None
                gps_verified = 0
                if allow_remote == 0 and staff_lat is not None and staff_lng is not None and studio_lat is not None and studio_lng is not None:
                    noshow_dist = haversine_distance_m(studio_lat, studio_lng, staff_lat, staff_lng)
                    gps_verified = 1 if noshow_dist <= 200 else 0
                cur.execute(
                    """
                    UPDATE bookings
                    SET payout_status = 'forfeited_to_studio',
                        noshow_lat = ?,
                        noshow_lng = ?,
                        noshow_distance_m = ?,
                        noshow_gps_verified = ?
                    WHERE id = ?
                    """,
                    (staff_lat, staff_lng, noshow_dist, gps_verified, booking_id),
                )

        conn.commit()
        conn.close()
        self._send_json(build_state_payload(selected_date or bk["booking_date"], role=p.get("role")))

    def handle_check_in(self, p):
        user = self.get_current_user()
        if not user:
            self._send_json({"error": "Authentication required to check in session."}, 401)
            return

        if user.get("role") not in ("admin", "studio"):
            self._send_json({"error": "Forbidden: Studio staff credentials required for check-in."}, 403)
            return

        booking_id = p.get("booking_id")
        entered_pin = str(p.get("pin", "")).strip()
        selected_date = p.get("selected_date")

        if not booking_id or not entered_pin:
            self._send_json({"error": "Missing booking_id or pin"}, 400)
            return

        conn = get_db()
        cur = conn.cursor()
        bk = cur.execute("SELECT * FROM bookings WHERE id = ?", (booking_id,)).fetchone()
        if not bk:
            conn.close()
            self._send_json({"error": "Booking not found"}, 404)
            return

        if user.get("role") == "studio":
            u_sid = resolve_studio_id(user.get("studio_id"))
            b_sid = resolve_studio_id(bk["studio_id"])
            if u_sid != b_sid:
                conn.close()
                self._send_json({"error": "Forbidden: Cannot check in bookings for another studio."}, 403)
                return

        expected_pin = str(bk["check_in_pin"] or "").strip()
        if entered_pin != expected_pin:
            conn.close()
            self._send_json(
                {"error": f"Invalid Check-In PIN ({entered_pin}). Verification failed."},
                400,
            )
            return

        new_status = "checked_in" if bk["status"] == "requested" else bk["status"]
        curr_sess = bk["session_status"] if "session_status" in bk.keys() and bk["session_status"] else "scheduled"
        new_sess_status = "checked_in" if curr_sess in ("scheduled", "") else curr_sess
        cur.execute(
            """
            UPDATE bookings
            SET checked_in = 1,
                status = ?,
                session_status = ?
            WHERE id = ?
            """,
            (new_status, new_sess_status, booking_id),
        )
        if new_status == "checked_in":
            cur.execute(
                "UPDATE room_slots SET status = 'booked', blocked_reason = ? WHERE booking_id = ?",
                (f"Checked In ({expected_pin}): {bk['creator_project']}", booking_id),
            )
        conn.commit()
        updated_bk = dict(cur.execute("SELECT * FROM bookings WHERE id = ?", (booking_id,)).fetchone())
        conn.close()

        state = build_state_payload(selected_date or bk["booking_date"], current_user=user)
        state["checked_in_booking_id"] = booking_id
        state["updated_booking"] = updated_bk
        self._send_json(state)

    def handle_configure_delivery(self, p):
        user = self.get_current_user()
        if not user:
            self._send_json({"error": "Authentication required to configure deliverable."}, 401)
            return

        if user.get("role") not in ("admin", "studio"):
            self._send_json({"error": "Forbidden: Studio staff credentials required to configure deliverable."}, 403)
            return

        booking_id = p.get("booking_id")
        selected_date = p.get("selected_date")

        if not booking_id:
            self._send_json({"error": "Missing booking_id"}, 400)
            return

        conn = get_db()
        cur = conn.cursor()
        bk = cur.execute("SELECT * FROM bookings WHERE id = ?", (booking_id,)).fetchone()
        if not bk:
            conn.close()
            self._send_json({"error": "Booking not found"}, 404)
            return

        if user.get("role") == "studio":
            u_sid = resolve_studio_id(user.get("studio_id"))
            b_sid = resolve_studio_id(bk["studio_id"])
            if u_sid != b_sid:
                conn.close()
                self._send_json({"error": "Forbidden: Cannot configure deliverable for another studio's booking."}, 403)
                return

        delivery_mode = p.get("delivery_mode") or bk["delivery_mode"] or "cloud_link"
        if delivery_mode == "cloud_link":
            st_check = cur.execute("SELECT * FROM studios WHERE id = ?", (bk["studio_id"],)).fetchone()
            if not studio_has_pro(st_check):
                conn.close()
                self._send_json({"ok": False, "code": "pro_required", "error": "Cloud Link Pay-to-Release requires Evostudio Pro."}, 403)
                return
        delivery_file_label = p.get("delivery_file_label") or bk["delivery_file_label"] or "Studio Master Package"
        preview_url = p.get("preview_url") or bk["preview_url"] or ""
        master_url = p.get("master_url") or bk["master_url"] or ""
        voucher = p.get("handoff_voucher") or bk["handoff_voucher"]
        if not voucher or len(voucher) < 12:
            voucher = generate_handoff_voucher()
        overtime_notes = p.get("overtime_notes") or bk["overtime_notes"] or ""

        # Overtime bill adjustment
        base_discount = int(bk["discount_amount"] or 0)
        base_taxable = max(0, int(bk["subtotal_amount"] or 0) - base_discount)
        token_paid = int(bk["token_amount"] or 0)

        if "overtime_amount" in p and p["overtime_amount"] is not None:
            overtime_amt = max(0, int(p["overtime_amount"]))
            final_subtotal = max(0, base_taxable + overtime_amt)
        elif "adjusted_total_amount" in p and p["adjusted_total_amount"] is not None:
            final_subtotal = max(token_paid, int(p["adjusted_total_amount"]))
        else:
            final_subtotal = int(bk["estimated_amount"])

        new_subtotal_amount = final_subtotal + base_discount
        studio = cur.execute("SELECT * FROM studios WHERE id = ?", (bk["studio_id"],)).fetchone()
        is_gst_reg = bool(studio["gst_registered"]) if studio and "gst_registered" in studio.keys() else True
        gst_pct = 18.0 if is_gst_reg else 0.0
        gst_amount = paise_to_inr(round_gst_paise(final_subtotal * 100, is_gst_reg))
        gross_total = final_subtotal + gst_amount
        remaining_balance = max(0, gross_total - token_paid)

        next_status = "completed" if bk["status"] == "completed" else "delivery_ready"
        curr_deliv = bk["delivery_status"] if "delivery_status" in bk.keys() and bk["delivery_status"] else "pending"
        if curr_deliv == "released":
            next_deliv_status = "released"
        elif bk["evotrap_locked"]:
            next_deliv_status = "protected"
        else:
            next_deliv_status = "ready"

        cur.execute(
            """
            UPDATE bookings
            SET delivery_mode = ?,
                delivery_file_label = ?,
                preview_url = ?,
                master_url = ?,
                handoff_voucher = ?,
                overtime_notes = ?,
                subtotal_amount = ?,
                estimated_amount = ?,
                negotiated_amount_paise = ?,
                final_bill_approved = 1,
                status = ?,
                delivery_status = ?
            WHERE id = ?
            """,
            (
                delivery_mode,
                delivery_file_label,
                preview_url,
                master_url,
                voucher,
                overtime_notes,
                new_subtotal_amount,
                final_subtotal,
                final_subtotal * 100,
                next_status,
                next_deliv_status,
                booking_id,
            ),
        )

        inv = cur.execute("SELECT * FROM invoices WHERE booking_id = ?", (booking_id,)).fetchone()
        if inv:
            inv_discount = int(inv["discount_amount"] or 0)
            inv_subtotal = final_subtotal + inv_discount
            inv_bal = 0 if next_status == "completed" else remaining_balance
            cur.execute(
                """
                UPDATE invoices
                SET subtotal = ?,
                    gst_percentage = ?,
                    gst_amount = ?,
                    total_amount = ?,
                    advance_paid = ?,
                    balance_due = ?
                WHERE id = ?
                """,
                (inv_subtotal, gst_pct, gst_amount, gross_total, token_paid, inv_bal, inv["id"]),
            )

        conn.commit()
        updated_bk = dict(cur.execute("SELECT * FROM bookings WHERE id = ?", (booking_id,)).fetchone())
        conn.close()

        state = build_state_payload(selected_date or bk["booking_date"], current_user=user)
        state["configured_booking_id"] = booking_id
        state["updated_booking"] = updated_bk
        self._send_json(state)

    def handle_pay_booking_balance(self, p):
        """
        Creator pays the remaining balance directly through Evostudio after session completion.
        Supports Corporate Net-of-TDS settlement (Section 194C 2%, Section 194J 10%).
        - TDS is calculated strictly on base taxable subtotal (excluding GST) per CBDT Circular 23/2017.
        - Updates booking status -> 'completed', advance_paid -> estimated_amount, paid_net_of_tds -> 1
        - Creates or marks linked GST / Bill of Supply invoice as 'paid'
        - Schedules completion payout in token_payouts for the studio's bank account
        - Awards EvoPoints (1 pt per ₹50 of total session value) to Creator Wallet
        """
        booking_id = p.get("booking_id")
        selected_date = p.get("selected_date")
        tds_rate = float(p.get("tds_rate", 0.0) or 0.0)
        tds_pan = (p.get("tds_pan") or "").strip().upper() or None

        conn = get_db()
        cur = conn.cursor()
        bk = cur.execute("SELECT * FROM bookings WHERE id = ?", (booking_id,)).fetchone()
        if not bk:
            conn.close()
            self._send_json({"error": "Booking not found"}, 404)
            return

        if bk["status"] in ("requested", "checked_in", "confirmed"):
            conn.close()
            self._send_json(
                {
                    "error": "Balance payment is locked until the studio delivers output & final bill (delivery_ready)."
                },
                400,
            )
            return
        if bk["status"] != "delivery_ready":
            conn.close()
            self._send_json(
                {"error": f"Booking cannot be paid in current status '{bk['status']}'."},
                400,
            )
            return

        studio = cur.execute("SELECT * FROM studios WHERE id = ?", (bk["studio_id"],)).fetchone()
        is_gst_reg = bool(studio["gst_registered"]) if studio and "gst_registered" in studio.keys() else True

        discount = int(bk["discount_amount"] or 0)
        final_subtotal = max(0, int(bk["estimated_amount"] or 0))
        subtotal = final_subtotal + discount
        taxable = final_subtotal

        # CBDT Circular No. 23/2017: TDS is strictly computed on the taxable subtotal (excluding GST)
        tds_amount = int(round(taxable * tds_rate)) if tds_rate > 0 else 0
        paid_net_of_tds = 1 if tds_amount > 0 else 0

        gst_pct = 18.0 if is_gst_reg else 0.0
        gst_amount = int(round(taxable * 0.18)) if is_gst_reg else 0
        gross_total = taxable + gst_amount
        token_paid = int(bk["token_amount"] or 0)
        remaining_balance = max(0, gross_total - token_paid)
        payable_now = max(0, remaining_balance - tds_amount)
        est_amount = final_subtotal
        prepared = {"remaining_balance": remaining_balance}

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        tomorrow_str = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")

        is_direct_bk = (bk["booking_source"] if "booking_source" in bk.keys() else "marketplace") == "direct"
        if is_direct_bk:
            cur.execute(
                """
                UPDATE bookings
                SET payment_status = 'paid',
                    advance_paid = ?,
                    tds_rate = ?,
                    tds_amount = ?,
                    tds_pan = ?,
                    paid_net_of_tds = ?
                WHERE id = ?
                """,
                (gross_total, tds_rate, tds_amount, tds_pan, paid_net_of_tds, booking_id),
            )
        else:
            cur.execute(
                """
                UPDATE bookings
                SET status = 'completed',
                    session_status = 'completed',
                    payment_status = 'paid',
                    delivery_status = 'released',
                    advance_paid = ?,
                    tds_rate = ?,
                    tds_amount = ?,
                    tds_pan = ?,
                    paid_net_of_tds = ?
                WHERE id = ?
                """,
                (gross_total, tds_rate, tds_amount, tds_pan, paid_net_of_tds, booking_id),
            )
        rem_bal_inr = int(prepared.get("remaining_balance", max(0, gross_total - token_paid)))
        if rem_bal_inr > 0:
            pmt_id = f"bp-bal-{booking_id}-{int(datetime.now().timestamp() * 1000) % 1000000}"
            idem_key = f"pay_balance:{booking_id}:{now_str}"
            cur.execute(
                """
                INSERT INTO booking_payments (
                    id, booking_id, amount_paise, payment_method,
                    transaction_reference, recorded_by, payment_source,
                    idempotency_key, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(idempotency_key) DO NOTHING
                """,
                (
                    pmt_id,
                    booking_id,
                    rem_bal_inr * 100,
                    "cashfree",
                    f"BAL-{bk['booking_code']}",
                    bk["creator_phone"] or "creator",
                    "cashfree",
                    idem_key,
                    now_str,
                ),
            )
        cur.execute(
            "UPDATE room_slots SET status = 'booked' WHERE booking_id = ?",
            (booking_id,),
        )

        inv = cur.execute("SELECT * FROM invoices WHERE booking_id = ?", (booking_id,)).fetchone()
        pts_awarded = max(50, int(round(est_amount / 50.0)))

        if inv:
            pts_awarded = max(50, int(round(gross_total / 50.0)))
            cur.execute(
                """
                UPDATE invoices
                SET payment_status = 'paid',
                    subtotal = ?,
                    discount_amount = ?,
                    gst_percentage = ?,
                    gst_amount = ?,
                    total_amount = ?,
                    advance_paid = ?,
                    balance_due = 0,
                    loyalty_points_awarded = ?,
                    paid_at = ?,
                    tds_rate = ?,
                    tds_amount = ?,
                    tds_pan = ?,
                    paid_net_of_tds = ?,
                    is_bill_of_supply = ?
                WHERE id = ?
                """,
                (
                    subtotal,
                    discount,
                    gst_pct,
                    gst_amount,
                    gross_total,
                    token_paid,
                    pts_awarded,
                    now_str,
                    tds_rate,
                    tds_amount,
                    tds_pan,
                    paid_net_of_tds,
                    0 if is_gst_reg else 1,
                    inv["id"],
                ),
            )
            inv_number = inv["invoice_number"]
        else:
            inv_count = cur.execute("SELECT COUNT(*) FROM invoices").fetchone()[0] + 1001
            while cur.execute(
                "SELECT 1 FROM invoices WHERE id = ? OR invoice_number = ?",
                (f"inv-{inv_count}", f"INV-EVO-{inv_count}"),
            ).fetchone():
                inv_count += 1
            invoice_id = f"inv-{inv_count}"
            inv_number = f"INV-EVO-{inv_count}"
            if not is_gst_reg:
                gst_pct = 0.0
                gst_amount = 0
                is_bos = 1
            else:
                gst_pct = 18.0
                gst_amount = int(round(taxable * 0.18))
                is_bos = 0
            total_amount = taxable + gst_amount
            pts_awarded = max(50, int(round(total_amount / 50.0)))
            slot_hours = json.loads(bk["slot_hours_json"])
            cur.execute(
                """
                INSERT INTO invoices (
                    id, invoice_number, booking_id, studio_id, studio_name, studio_gstin,
                    client_name, client_phone, project_title, room_name, hours_or_shifts,
                    subtotal, discount_amount, gst_percentage, gst_amount, total_amount,
                    advance_paid, balance_due, payment_status, loyalty_points_awarded,
                    issued_at, paid_at, tds_rate, tds_amount, tds_pan, paid_net_of_tds, is_bill_of_supply
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    invoice_id,
                    inv_number,
                    booking_id,
                    bk["studio_id"],
                    studio["name"] if studio else "Partner Studio",
                    studio["gstin"] if studio else "",
                    bk["creator_name"],
                    bk["creator_phone"],
                    bk["creator_project"],
                    bk["room_name"],
                    f"{len(slot_hours)} Hrs ({bk['booking_date']})",
                    subtotal,
                    discount,
                    gst_pct,
                    gst_amount,
                    total_amount,
                    int(bk["token_amount"] or 0),
                    0,
                    "paid",
                    pts_awarded,
                    now_str,
                    now_str,
                    tds_rate,
                    tds_amount,
                    tds_pan,
                    paid_net_of_tds,
                    is_bos,
                ),
            )

        if payable_now > 0 and studio:
            pay_seq = cur.execute("SELECT COUNT(*) FROM token_payouts").fetchone()[0] + 201
            while cur.execute("SELECT 1 FROM token_payouts WHERE id = ?", (f"pay-{pay_seq}",)).fetchone():
                pay_seq += 1
            payout_id = f"pay-{pay_seq}"
            payment_ref = f"UPI-BAL-{631099000 + pay_seq}"
            transfer_id = f"cf_split_bal_{pay_seq}"
            vendor_id = f"cf_vendor_{bk['studio_id']}"
            platform_fee = int(round(payable_now * 0.05))
            studio_payout = payable_now - platform_fee
            cur.execute(
                """
                INSERT INTO token_payouts (
                    id, booking_id, booking_code, studio_id, studio_name,
                    bank_account_label, creator_name, session_total, token_amount,
                    payment_ref, scheduled_for, status, settled_at, created_at,
                    route_transfer_id, easy_split_transfer_id, cashfree_vendor_id,
                    studio_payout_amount, platform_fee_amount
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    payout_id,
                    booking_id,
                    f"{bk['booking_code']}-BAL90",
                    bk["studio_id"],
                    studio["name"],
                    studio["bank_account_label"],
                    bk["creator_name"],
                    est_amount,
                    payable_now,
                    payment_ref,
                    f"{tomorrow_str} 10:00 AM (Settlement net of TDS)",
                    "scheduled_t1",
                    None,
                    now_str,
                    transfer_id,
                    transfer_id,
                    vendor_id,
                    studio_payout,
                    platform_fee,
                ),
            )

        self._award_loyalty_points(
            cur,
            bk["studio_id"],
            studio["name"] if studio else "Evostudio Partner",
            pts_awarded,
            f"Session Balance Paid (Net of TDS: {tds_amount > 0}): {bk['creator_project']}",
            inv_number,
            now_str,
        )

        updated_bk = dict(cur.execute("SELECT * FROM bookings WHERE id = ?", (booking_id,)).fetchone())
        conn.commit()
        conn.close()
        curr_u = self.get_current_user()
        state = build_state_payload(selected_date or bk["booking_date"], current_user=curr_u)
        state["points_just_awarded"] = pts_awarded
        state["paid_booking_id"] = booking_id
        state["paid_balance_amount"] = payable_now
        state["tds_deducted"] = tds_amount
        state["unlocked_master_url"] = updated_bk.get("master_url")
        state["unlocked_handoff_voucher"] = updated_bk.get("handoff_voucher")
        state["updated_booking"] = updated_bk
        self._send_json(state)

    def handle_settle_payout(self, p):
        """Founder Admin triggers T+1 Bank Settlement of the 10% Token Advance to the Studio's Bank Account."""
        user = self.get_current_user()
        if not user:
            self._send_json({"error": "Authentication required. Please sign in as an admin."}, 401)
            return
        if user.get("role") != "admin":
            self._send_json({"error": "Forbidden: Only Founder / Platform Admins can settle bank payouts."}, 403)
            return

        payout_id = p["payout_id"]
        selected_date = p.get("selected_date")
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

        conn = get_db()
        cur = conn.cursor()
        po = cur.execute("SELECT * FROM token_payouts WHERE id = ?", (payout_id,)).fetchone()
        if po:
            cur.execute(
                "UPDATE token_payouts SET status = 'settled_to_studio', settled_at = ? WHERE id = ?",
                (now_str, payout_id),
            )
            cur.execute(
                "UPDATE bookings SET payout_status = 'settled_to_studio' WHERE id = ?",
                (po["booking_id"],),
            )
            conn.commit()
        conn.close()
        self._send_json(build_state_payload(selected_date, current_user=user))

    def handle_settle_all_payouts(self, p):
        """Founder Admin 1-Click Batch Settlement of all scheduled T+1 and 90% completion payouts."""
        user = self.get_current_user()
        if not user:
            self._send_json({"error": "Authentication required. Please sign in as an admin."}, 401)
            return
        if user.get("role") != "admin":
            self._send_json({"error": "Forbidden: Only Founder / Platform Admins can settle bank payouts."}, 403)
            return

        selected_date = p.get("selected_date")
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

        conn = get_db()
        cur = conn.cursor()
        cur.execute(
            "UPDATE token_payouts SET status = 'settled_to_studio', settled_at = ? WHERE status = 'scheduled_t1'",
            (now_str,),
        )
        cur.execute(
            "UPDATE bookings SET payout_status = 'settled_to_studio' WHERE payout_status = 'scheduled_t1'"
        )
        conn.commit()
        conn.close()
        self._send_json(build_state_payload(selected_date, current_user=user))

    def handle_rate_studio(self, p):
        """Creator submits a 1-5 Star Rating & Verified Review after work is done at a studio."""
        studio_id = p.get("studio_id")
        booking_id = p.get("booking_id") or None
        creator_name = (p.get("creator_name") or "Karthik Subbaraj").strip()
        creator_role = (p.get("creator_role") or "Filmmaker & Creator").strip()
        project_title = (p.get("project_title") or "Post-Production Session").strip()
        rating = max(1, min(5, int(p.get("rating", 5))))
        comment = (p.get("comment") or "Great studio session and acoustics.").strip()
        selected_date = p.get("selected_date")

        conn = get_db()
        cur = conn.cursor()
        st = cur.execute("SELECT rating, review_count FROM studios WHERE id = ?", (studio_id,)).fetchone()
        if not st:
            conn.close()
            self._send_json({"error": "Studio not found"}, 404)
            return

        rev_id = f"rev-{int(datetime.now().timestamp() * 1000) % 1000000}"
        now_date = datetime.now().strftime("%Y-%m-%d")
        cur.execute(
            "INSERT INTO studio_reviews VALUES (?,?,?,?,?,?,?,?,?)",
            (rev_id, studio_id, booking_id, creator_name, creator_role, project_title, rating, comment, now_date),
        )

        old_count = int(st["review_count"] or 0)
        old_rating = float(st["rating"] or 4.9)
        new_count = old_count + 1
        new_rating = round(((old_rating * old_count) + rating) / new_count, 1)

        cur.execute(
            "UPDATE studios SET rating = ?, review_count = ? WHERE id = ?",
            (new_rating, new_count, studio_id),
        )
        conn.commit()
        conn.close()
        state = build_state_payload(selected_date, current_user=self.get_current_user())
        state["created_review_id"] = rev_id
        self._send_json(state)

    def handle_create_invoice(self, p):
        studio_id = p["studio_id"]
        booking_id = p.get("booking_id") or None
        client_name = p["client_name"].strip()
        client_phone = p["client_phone"].strip()
        project_title = p["project_title"].strip()
        room_name = p["room_name"].strip()
        hours_or_shifts = p["hours_or_shifts"].strip()
        subtotal = int(p.get("subtotal", 0))
        discount_amount = int(p.get("discount_amount", 0))
        advance_paid = int(p.get("advance_paid", 0))
        selected_date = p.get("selected_date")

        conn = get_db()
        cur = conn.cursor()
        studio = cur.execute("SELECT * FROM studios WHERE id = ?", (studio_id,)).fetchone()
        if studio and studio["subscription_tier"] == "free":
            conn.close()
            self._send_json(
                {
                    "error": "GST Invoice & PDF Billing is a Pro Studio Management tool. Upgrade to Pro SaaS (₹1,499/mo) to issue invoices."
                },
                403,
            )
            return

        is_gst_reg = bool(studio["gst_registered"]) if studio and "gst_registered" in studio.keys() else True
        taxable = max(0, subtotal - discount_amount)
        if not is_gst_reg:
            gst_percentage = 0.0
            gst_amount = 0
            is_bill_of_supply = 1
        else:
            gst_percentage = float(p.get("gst_percentage", 18.0))
            gst_amount = int(round(taxable * (gst_percentage / 100.0)))
            is_bill_of_supply = 0

        total_amount = taxable + gst_amount
        balance_due = max(0, total_amount - advance_paid)
        payment_status = "paid" if balance_due == 0 else ("partial" if advance_paid > 0 else "pending")

        inv_count = cur.execute("SELECT COUNT(*) FROM invoices").fetchone()[0] + 1001
        invoice_id = f"inv-{inv_count}"
        invoice_number = f"INV-EVO-{inv_count}"
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

        loyalty_awarded = 0
        paid_at = None
        if payment_status == "paid":
            loyalty_awarded = max(50, int(round(total_amount / 50.0)))
            paid_at = now_str

        cur.execute(
            """
            INSERT INTO invoices (
                id, invoice_number, booking_id, studio_id, studio_name, studio_gstin,
                client_name, client_phone, project_title, room_name, hours_or_shifts,
                subtotal, discount_amount, gst_percentage, gst_amount, total_amount,
                advance_paid, balance_due, payment_status, loyalty_points_awarded,
                issued_at, paid_at, tds_rate, tds_amount, tds_pan, paid_net_of_tds, is_bill_of_supply
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """,
            (
                invoice_id,
                invoice_number,
                booking_id,
                studio_id,
                studio["name"] if studio else "Partner Studio",
                studio["gstin"] if studio else "",
                client_name,
                client_phone,
                project_title,
                room_name,
                hours_or_shifts,
                subtotal,
                discount_amount,
                gst_percentage,
                gst_amount,
                total_amount,
                advance_paid,
                balance_due,
                payment_status,
                loyalty_awarded,
                now_str,
                paid_at,
                0.0,
                0,
                None,
                0,
                is_bill_of_supply,
            ),
        )

        if loyalty_awarded > 0:
            self._award_loyalty_points(
                cur,
                studio_id,
                studio["name"],
                loyalty_awarded,
                f"Paid Invoice: {project_title}",
                invoice_number,
                now_str,
            )

        conn.commit()
        conn.close()
        state = build_state_payload(selected_date, current_user=self.get_current_user())
        state["created_invoice_number"] = invoice_number
        self._send_json(state)

    def handle_mark_invoice_paid(self, p):
        invoice_id = p["invoice_id"]
        selected_date = p.get("selected_date")

        conn = get_db()
        cur = conn.cursor()
        inv = cur.execute("SELECT * FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
        if not inv:
            conn.close()
            self._send_json({"error": "Invoice not found"}, 404)
            return

        if inv["payment_status"] == "paid":
            conn.close()
            self._send_json(build_state_payload(selected_date))
            return

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        pts_awarded = max(50, int(round(inv["total_amount"] / 50.0)))

        cur.execute(
            """
            UPDATE invoices
            SET payment_status = 'paid',
                advance_paid = total_amount,
                balance_due = 0,
                loyalty_points_awarded = ?,
                paid_at = ?
            WHERE id = ?
            """,
            (pts_awarded, now_str, invoice_id),
        )

        if inv["booking_id"]:
            cur.execute("UPDATE bookings SET status = 'completed' WHERE id = ?", (inv["booking_id"],))

        self._award_loyalty_points(
            cur,
            inv["studio_id"],
            inv["studio_name"],
            pts_awarded,
            f"Paid Invoice: {inv['project_title']}",
            inv["invoice_number"],
            now_str,
        )

        conn.commit()
        conn.close()
        state = build_state_payload(selected_date, current_user=self.get_current_user())
        state["points_just_awarded"] = pts_awarded
        self._send_json(state)

    def _award_loyalty_points(self, cur, studio_id, studio_name, points, description, ref_code, now_str):
        wallet = cur.execute("SELECT * FROM creator_wallet LIMIT 1").fetchone()
        if wallet:
            new_pts = wallet["loyalty_points"] + points
            cur.execute(
                "UPDATE creator_wallet SET loyalty_points = ?, loyalty_tier = ? WHERE phone = ?",
                (new_pts, compute_tier(new_pts), wallet["phone"]),
            )
            cur.execute(
                """
                INSERT INTO loyalty_ledger (creator_phone, studio_id, studio_name, transaction_type, points, description, reference_code, created_at)
                VALUES (?, ?, ?, 'earned', ?, ?, ?, ?)
                """,
                (wallet["phone"], studio_id, studio_name, points, description, ref_code, now_str),
            )

    def handle_claim_or_create_studio(self, p):
        conn = get_db()
        cur = conn.cursor()
        created_studio_id = None
        if p.get("claim_studio_id"):
            created_studio_id = p["claim_studio_id"]
            cur.execute(
                "UPDATE studios SET is_claimed = 1, is_verified = 1 WHERE id = ?",
                (created_studio_id,),
            )
        else:
            name = p["name"].strip()
            locality = p.get("locality", "Vadapalani").strip()
            service = p.get("primary_service", "Dubbing").strip()
            raw_rate = p.get("base_hourly_rate", p.get("hourly_rate", 1200))
            if raw_rate in (None, ""):
                raw_rate = 0
            try:
                hourly_rate = int(float(raw_rate))
            except (ValueError, TypeError):
                conn.close()
                self._send_json({"ok": False, "error": "Base hourly rate must be a valid number (0 or greater)."}, 400)
                return
            if hourly_rate < 0:
                conn.close()
                self._send_json({"ok": False, "error": "Base hourly rate must be 0 or greater."}, 400)
                return
            phone = p.get("phone", "+91 98400 55667").strip()
            bank_holder_name = str(p.get("bank_holder_name") or "").strip()
            bank_name = str(p.get("bank_name") or "").strip()
            bank_account_number = re.sub(r"\s+", "", str(p.get("bank_account_number") or "").strip())
            bank_ifsc = str(p.get("bank_ifsc") or "").strip().upper()
            upi_id = str(p.get("upi_id") or "").strip()
            legacy_bank = str(p.get("bank_account_label") or p.get("bank_details") or "").strip()
            bank_label = format_bank_details_label(
                bank_holder_name,
                bank_name,
                bank_account_number,
                bank_ifsc,
                fallback_label=legacy_bank or "Bank details pending",
            )
            subscription_tier = p.get("subscription_tier", "pro_saas").strip()
            cover = (p.get("cover_photo") or "").strip()
            gallery_init = json.dumps([cover]) if cover else "[]"
            address_init = str(p.get("address") or "").strip()
            stu_id = f"stu-{int(datetime.now().timestamp()) % 100000}"
            created_studio_id = stu_id
            slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or stu_id
            if cur.execute("SELECT id FROM studios WHERE slug = ?", (slug,)).fetchone():
                slug = f"{slug}-{secrets.token_hex(2)}"
            gst_registered = 1 if p.get("gst_registered") in (1, "1", True, None) else 0
            gstin = (p.get("gstin") or "33AABCE1122K1Z5").strip().upper()
            cur.execute(
                """
                INSERT INTO studios (
                    id, name, slug, city, locality, address, tagline, description,
                    cover_photo, gallery_json, services_json, languages_json,
                    equipment_json, portfolio_json, budget_band, whatsapp_number,
                    contact_phone, gstin, bank_account_label,
                    bank_holder_name, bank_name, bank_account_number, bank_ifsc, upi_id,
                    is_claimed, is_verified, loyalty_partner, subscription_tier,
                    rating, review_count, open_hour, close_hour, gst_registered
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    stu_id,
                    name,
                    slug,
                    "Chennai",
                    locality,
                    address_init,
                    f"Verified {service} & Post-Production Facility in {locality}",
                    f"Newly onboarded {service} studio on Evostudio with real-time Cinema-Style Slot Grid.",
                    cover,
                    gallery_init,
                    json.dumps([service, "Editing"]),
                    json.dumps(["Tamil", "English"]),
                    json.dumps(["Neumann U87", "Pro Tools / DaVinci Resolve", "Acoustic Treated Room"]),
                    json.dumps(["https://evostudio.in/portfolio"]),
                    "Mid-Tier Pro (₹₹)",
                    phone.replace("+", "").replace(" ", ""),
                    phone,
                    gstin,
                    bank_label,
                    bank_holder_name,
                    bank_name,
                    bank_account_number,
                    bank_ifsc,
                    upi_id,
                    1,
                    1,
                    1,
                    subscription_tier,
                    0.0,
                    0,
                    9,
                    21,
                    gst_registered,
                ),
            )
            rm_id = f"rm-{int(datetime.now().timestamp()) % 100000}"
            cur.execute(
                "INSERT INTO studio_rooms (id, studio_id, name, category, capacity, hourly_rate, half_day_rate, full_day_rate, overnight_rate, photo_url, specs_json, description) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    rm_id,
                    stu_id,
                    f"Main {service} Suite 1",
                    service,
                    5,
                    hourly_rate,
                    int(hourly_rate * 3.6),
                    int(hourly_rate * 6.8),
                    int(hourly_rate * 7.5),
                    cover,
                    json.dumps(["Industry Standard Acoustics", "Dedicated Engineer"]),
                    "",
                ),
            )

        conn.commit()
        conn.close()
        state = build_state_payload(p.get("selected_date"))
        state["created_studio_id"] = created_studio_id
        self._send_json(state)

    def handle_add_studio_photo(self, p):
        studio_id = p["studio_id"]
        photo_url = p["photo_url"].strip()
        conn = get_db()
        cur = conn.cursor()
        st = cur.execute("SELECT gallery_json FROM studios WHERE id = ?", (studio_id,)).fetchone()
        if st and photo_url:
            gal = json.loads(st["gallery_json"])
            gal.insert(0, photo_url)
            cur.execute(
                "UPDATE studios SET cover_photo = ?, gallery_json = ? WHERE id = ?",
                (photo_url, json.dumps(gal), studio_id),
            )
            conn.commit()
        conn.close()
        self._send_json(build_state_payload(p.get("selected_date")))

    def handle_upload_studio_photo(self, p):
        """Authenticated Studio Owner/Engineer or Admin uploads a base64 photo to public/uploads/."""
        user = self.get_current_user()
        if not user:
            self._send_json({"error": "Authentication required. Please sign in as a studio partner."}, 401)
            return

        role = user.get("role")
        if role == "admin":
            pass
        elif role == "studio":
            u_sid = resolve_studio_id(user.get("studio_id"))
            t_sid = resolve_studio_id(p.get("studio_id"))
            if not t_sid or u_sid != t_sid:
                self._send_json({"error": "Forbidden: Cannot upload photos for another studio."}, 403)
                return
        else:
            self._send_json({"error": "Forbidden: Studio Partner or Admin privileges required."}, 403)
            return

        studio_id = resolve_studio_id(p.get("studio_id") or user.get("studio_id"))
        filename = (p.get("filename") or "").strip()
        image_base64 = (p.get("image_base64") or "").strip()
        caption = (p.get("caption") or "").strip()

        if not studio_id or not filename or not image_base64:
            self._send_json({"error": "studio_id, filename, and image_base64 are required."}, 400)
            return

        try:
            photo_url = save_base64_upload(studio_id, filename, image_base64)
        except UploadValidationError as uve:
            self._send_json({"ok": False, "error": str(uve)}, uve.status_code)
            return
        except ValueError as ve:
            self._send_json({"ok": False, "error": str(ve)}, 400)
            return
        conn = get_db()
        cur = conn.cursor()
        st = cur.execute("SELECT cover_photo, gallery_json FROM studios WHERE id = ?", (studio_id,)).fetchone()
        if not st:
            conn.close()
            self._send_json({"error": "Studio not found"}, 404)
            return

        gal = json.loads(st["gallery_json"] or "[]")
        is_cover = str(p.get("is_cover", "")).lower() in ("1", "true", "yes")
        if is_cover:
            if photo_url not in gal:
                gal.insert(0, photo_url)
            cover = photo_url
        else:
            gal.append(photo_url)
            cover = st["cover_photo"] or photo_url
        cur.execute(
            "UPDATE studios SET cover_photo = ?, gallery_json = ? WHERE id = ?",
            (cover, json.dumps(gal), studio_id),
        )
        conn.commit()
        conn.close()

        state = build_state_payload(p.get("selected_date"), current_user=user)
        state["uploaded_photo_url"] = photo_url
        state["caption"] = caption
        self._send_json(state)

    def handle_upgrade_tier(self, p):
        user = self.get_current_user()
        if not user:
            self._send_json({"error": "Authentication required. Please sign in as a studio owner."}, 401)
            return

        if user.get("role") == "admin":
            pass
        elif user.get("role") == "studio":
            if user.get("staff_role") == "engineer":
                self._send_json({"error": "Forbidden: Only Studio Owners can manage subscription tiers and billing."}, 403)
                return
            u_sid = resolve_studio_id(user.get("studio_id"))
            t_sid = resolve_studio_id(p.get("studio_id"))
            if t_sid and u_sid != t_sid:
                self._send_json({"error": "Forbidden: Cannot modify subscription for another studio."}, 403)
                return
        else:
            self._send_json({"error": "Forbidden: Studio Owner or Admin privileges required."}, 403)
            return

        studio_id = p["studio_id"]
        tier = p["tier"]
        conn = get_db()
        cur = conn.cursor()
        plan_tier = "pro" if tier == "pro_saas" else "free"
        cur.execute("UPDATE studios SET subscription_tier = ?, plan_tier = ? WHERE id = ?", (tier, plan_tier, studio_id))
        conn.commit()
        conn.close()
        self._send_json(build_state_payload(p.get("selected_date"), current_user=user))

    def handle_admin_toggle_verify(self, p):
        user = self.get_current_user()
        if not user:
            self._send_json({"error": "Authentication required. Please sign in as an admin."}, 401)
            return
        if user.get("role") != "admin":
            self._send_json({"error": "Forbidden: Only Founder / Platform Admins can modify studio verification."}, 403)
            return

        studio_id = p["studio_id"]
        conn = get_db()
        cur = conn.cursor()
        cur.execute(
            "UPDATE studios SET is_verified = CASE WHEN is_verified = 1 THEN 0 ELSE 1 END, is_claimed = 1 WHERE id = ?",
            (studio_id,),
        )
        conn.commit()
        conn.close()
        self._send_json(build_state_payload(p.get("selected_date"), current_user=user))

    def handle_update_creator_profile(self, p):
        conn = get_db()
        cur = conn.cursor()
        cur.execute(
            """
            UPDATE creator_wallet
            SET full_name = ?, role_title = ?, company_or_channel = ?, bio = ?, imdb_url = ?, showreel_url = ?
            """,
            (
                p.get("full_name", "Karthik Subbaraj").strip(),
                p.get("role_title", "Writer & Director").strip(),
                p.get("company_or_channel", "Madras Frame Works").strip(),
                p.get("bio", "").strip(),
                p.get("imdb_url", "").strip(),
                p.get("showreel_url", "").strip(),
            ),
        )
        conn.commit()
        conn.close()
        self._send_json(build_state_payload(p.get("selected_date")))

    def handle_upload_studio_photo(self, p):
        """Authenticated Studio Owner/Engineer or Admin uploads a base64 photo to public/uploads/."""
        user = self.get_current_user()
        if not user:
            self._send_json({"error": "Authentication required. Please sign in as a studio partner."}, 401)
            return

        role = user.get("role")
        if role == "admin":
            pass
        elif role == "studio":
            u_sid = resolve_studio_id(user.get("studio_id"))
            t_sid = resolve_studio_id(p.get("studio_id"))
            if not t_sid or u_sid != t_sid:
                self._send_json({"error": "Forbidden: Cannot upload photos for another studio."}, 403)
                return
        else:
            self._send_json({"error": "Forbidden: Studio Partner or Admin privileges required."}, 403)
            return

        studio_id = resolve_studio_id(p.get("studio_id") or user.get("studio_id"))
        filename = (p.get("filename") or "").strip()
        image_base64 = (p.get("image_base64") or "").strip()
        caption = (p.get("caption") or "").strip()

        if not studio_id or not filename or not image_base64:
            self._send_json({"error": "studio_id, filename, and image_base64 are required."}, 400)
            return

        try:
            photo_url = save_base64_upload(studio_id, filename, image_base64)
        except UploadValidationError as uve:
            self._send_json({"ok": False, "error": str(uve)}, uve.status_code)
            return
        except ValueError as ve:
            self._send_json({"ok": False, "error": str(ve)}, 400)
            return
        conn = get_db()
        cur = conn.cursor()
        st = cur.execute("SELECT cover_photo, gallery_json FROM studios WHERE id = ?", (studio_id,)).fetchone()
        if not st:
            conn.close()
            self._send_json({"error": "Studio not found"}, 404)
            return

        gal = json.loads(st["gallery_json"] or "[]")
        is_cover = str(p.get("is_cover", "")).lower() in ("1", "true", "yes")
        if is_cover:
            if photo_url not in gal:
                gal.insert(0, photo_url)
            cover = photo_url
        else:
            gal.append(photo_url)
            cover = st["cover_photo"] or photo_url
        cur.execute(
            "UPDATE studios SET cover_photo = ?, gallery_json = ? WHERE id = ?",
            (cover, json.dumps(gal), studio_id),
        )
        conn.commit()
        conn.close()

        state = build_state_payload(p.get("selected_date"), current_user=user)
        state["uploaded_photo_url"] = photo_url
        state["caption"] = caption
        self._send_json(state)

    def handle_toggle_save_studio(self, p):
        studio_id = p["studio_id"]
        conn = get_db()
        cur = conn.cursor()
        w = cur.execute("SELECT phone, saved_studios_json FROM creator_wallet LIMIT 1").fetchone()
        if w:
            saved = json.loads(w["saved_studios_json"] or "[]")
            if studio_id in saved:
                saved.remove(studio_id)
            else:
                saved.append(studio_id)
            cur.execute("UPDATE creator_wallet SET saved_studios_json = ? WHERE phone = ?", (json.dumps(saved), w["phone"]))
            conn.commit()
        conn.close()
        self._send_json(build_state_payload(p.get("selected_date")))

    def handle_upload_studio_photo(self, p):
        """Authenticated Studio Owner/Engineer or Admin uploads a base64 photo to public/uploads/."""
        user = self.get_current_user()
        if not user:
            self._send_json({"error": "Authentication required. Please sign in as a studio partner."}, 401)
            return

        role = user.get("role")
        if role == "admin":
            pass
        elif role == "studio":
            u_sid = resolve_studio_id(user.get("studio_id"))
            t_sid = resolve_studio_id(p.get("studio_id"))
            if not t_sid or u_sid != t_sid:
                self._send_json({"error": "Forbidden: Cannot upload photos for another studio."}, 403)
                return
        else:
            self._send_json({"error": "Forbidden: Studio Partner or Admin privileges required."}, 403)
            return

        studio_id = resolve_studio_id(p.get("studio_id") or user.get("studio_id"))
        filename = (p.get("filename") or "").strip()
        image_base64 = (p.get("image_base64") or "").strip()
        caption = (p.get("caption") or "").strip()

        if not studio_id or not filename or not image_base64:
            self._send_json({"error": "studio_id, filename, and image_base64 are required."}, 400)
            return

        try:
            photo_url = save_base64_upload(studio_id, filename, image_base64)
        except UploadValidationError as uve:
            self._send_json({"ok": False, "error": str(uve)}, uve.status_code)
            return
        except ValueError as ve:
            self._send_json({"ok": False, "error": str(ve)}, 400)
            return
        conn = get_db()
        cur = conn.cursor()
        st = cur.execute("SELECT cover_photo, gallery_json FROM studios WHERE id = ?", (studio_id,)).fetchone()
        if not st:
            conn.close()
            self._send_json({"error": "Studio not found"}, 404)
            return

        gal = json.loads(st["gallery_json"] or "[]")
        is_cover = str(p.get("is_cover", "")).lower() in ("1", "true", "yes")
        if is_cover:
            if photo_url not in gal:
                gal.insert(0, photo_url)
            cover = photo_url
        else:
            gal.append(photo_url)
            cover = st["cover_photo"] or photo_url
        cur.execute(
            "UPDATE studios SET cover_photo = ?, gallery_json = ? WHERE id = ?",
            (cover, json.dumps(gal), studio_id),
        )
        conn.commit()
        conn.close()

        state = build_state_payload(p.get("selected_date"), current_user=user)
        state["uploaded_photo_url"] = photo_url
        state["caption"] = caption
        self._send_json(state)

    def handle_add_creator_project(self, p):
        conn = get_db()
        cur = conn.cursor()
        w = cur.execute("SELECT phone, projects_json FROM creator_wallet LIMIT 1").fetchone()
        if w:
            projects = json.loads(w["projects_json"] or "[]")
            projects.insert(
                0,
                {
                    "id": f"proj-{int(datetime.now().timestamp())}",
                    "title": p.get("title", "Untitled Film").strip(),
                    "format": p.get("format", "Feature • Dolby Atmos & 4K").strip(),
                    "stage": p.get("stage", "In Post-Production").strip(),
                    "budget_allocated": int(p.get("budget_allocated", 100000)),
                    "budget_spent": 0,
                    "delivery_date": p.get("delivery_date", "2026-12-15"),
                },
            )
            cur.execute("UPDATE creator_wallet SET projects_json = ? WHERE phone = ?", (json.dumps(projects), w["phone"]))
            conn.commit()
        conn.close()
        self._send_json(build_state_payload(p.get("selected_date")))

    def handle_upload_studio_photo(self, p):
        """Authenticated Studio Owner/Engineer or Admin uploads a base64 photo to public/uploads/."""
        user = self.get_current_user()
        if not user:
            self._send_json({"error": "Authentication required. Please sign in as a studio partner."}, 401)
            return

        role = user.get("role")
        if role == "admin":
            pass
        elif role == "studio":
            u_sid = resolve_studio_id(user.get("studio_id"))
            t_sid = resolve_studio_id(p.get("studio_id"))
            if not t_sid or u_sid != t_sid:
                self._send_json({"error": "Forbidden: Cannot upload photos for another studio."}, 403)
                return
        else:
            self._send_json({"error": "Forbidden: Studio Partner or Admin privileges required."}, 403)
            return

        studio_id = resolve_studio_id(p.get("studio_id") or user.get("studio_id"))
        filename = (p.get("filename") or "").strip()
        image_base64 = (p.get("image_base64") or "").strip()
        caption = (p.get("caption") or "").strip()

        if not studio_id or not filename or not image_base64:
            self._send_json({"error": "studio_id, filename, and image_base64 are required."}, 400)
            return

        try:
            photo_url = save_base64_upload(studio_id, filename, image_base64)
        except UploadValidationError as uve:
            self._send_json({"ok": False, "error": str(uve)}, uve.status_code)
            return
        except ValueError as ve:
            self._send_json({"ok": False, "error": str(ve)}, 400)
            return
        conn = get_db()
        cur = conn.cursor()
        st = cur.execute("SELECT cover_photo, gallery_json FROM studios WHERE id = ?", (studio_id,)).fetchone()
        if not st:
            conn.close()
            self._send_json({"error": "Studio not found"}, 404)
            return

        gal = json.loads(st["gallery_json"] or "[]")
        is_cover = str(p.get("is_cover", "")).lower() in ("1", "true", "yes")
        if is_cover:
            if photo_url not in gal:
                gal.insert(0, photo_url)
            cover = photo_url
        else:
            gal.append(photo_url)
            cover = st["cover_photo"] or photo_url
        cur.execute(
            "UPDATE studios SET cover_photo = ?, gallery_json = ? WHERE id = ?",
            (cover, json.dumps(gal), studio_id),
        )
        conn.commit()
        conn.close()

        state = build_state_payload(p.get("selected_date"), current_user=user)
        state["uploaded_photo_url"] = photo_url
        state["caption"] = caption
        self._send_json(state)

    def handle_create_task(self, p):
        conn = get_db()
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO studio_tasks (studio_id, title, category, due_label, client_name, client_phone, is_done)
            VALUES (?, ?, ?, ?, ?, ?, 0)
            """,
            (
                p["studio_id"],
                p["title"].strip(),
                p.get("category", "follow_up"),
                p.get("due_label", "Today"),
                p.get("client_name", ""),
                p.get("client_phone", ""),
            ),
        )
        conn.commit()
        conn.close()
        self._send_json(build_state_payload(p.get("selected_date")))

    def handle_upload_studio_photo(self, p):
        """Authenticated Studio Owner/Engineer or Admin uploads a base64 photo to public/uploads/."""
        user = self.get_current_user()
        if not user:
            self._send_json({"error": "Authentication required. Please sign in as a studio partner."}, 401)
            return

        role = user.get("role")
        if role == "admin":
            pass
        elif role == "studio":
            u_sid = resolve_studio_id(user.get("studio_id"))
            t_sid = resolve_studio_id(p.get("studio_id"))
            if not t_sid or u_sid != t_sid:
                self._send_json({"error": "Forbidden: Cannot upload photos for another studio."}, 403)
                return
        else:
            self._send_json({"error": "Forbidden: Studio Partner or Admin privileges required."}, 403)
            return

        studio_id = resolve_studio_id(p.get("studio_id") or user.get("studio_id"))
        filename = (p.get("filename") or "").strip()
        image_base64 = (p.get("image_base64") or "").strip()
        caption = (p.get("caption") or "").strip()

        if not studio_id or not filename or not image_base64:
            self._send_json({"error": "studio_id, filename, and image_base64 are required."}, 400)
            return

        try:
            photo_url = save_base64_upload(studio_id, filename, image_base64)
        except UploadValidationError as uve:
            self._send_json({"ok": False, "error": str(uve)}, uve.status_code)
            return
        except ValueError as ve:
            self._send_json({"ok": False, "error": str(ve)}, 400)
            return
        conn = get_db()
        cur = conn.cursor()
        st = cur.execute("SELECT cover_photo, gallery_json FROM studios WHERE id = ?", (studio_id,)).fetchone()
        if not st:
            conn.close()
            self._send_json({"error": "Studio not found"}, 404)
            return

        gal = json.loads(st["gallery_json"] or "[]")
        is_cover = str(p.get("is_cover", "")).lower() in ("1", "true", "yes")
        if is_cover:
            if photo_url not in gal:
                gal.insert(0, photo_url)
            cover = photo_url
        else:
            gal.append(photo_url)
            cover = st["cover_photo"] or photo_url
        cur.execute(
            "UPDATE studios SET cover_photo = ?, gallery_json = ? WHERE id = ?",
            (cover, json.dumps(gal), studio_id),
        )
        conn.commit()
        conn.close()

        state = build_state_payload(p.get("selected_date"), current_user=user)
        state["uploaded_photo_url"] = photo_url
        state["caption"] = caption
        self._send_json(state)

    def handle_toggle_task(self, p):
        conn = get_db()
        cur = conn.cursor()
        cur.execute("UPDATE studio_tasks SET is_done = CASE WHEN is_done = 1 THEN 0 ELSE 1 END WHERE id = ?", (p["task_id"],))
        conn.commit()
        conn.close()
        self._send_json(build_state_payload(p.get("selected_date")))

    def handle_upload_studio_photo(self, p):
        """Authenticated Studio Owner/Engineer or Admin uploads a base64 photo to public/uploads/."""
        user = self.get_current_user()
        if not user:
            self._send_json({"error": "Authentication required. Please sign in as a studio partner."}, 401)
            return

        role = user.get("role")
        if role == "admin":
            pass
        elif role == "studio":
            u_sid = resolve_studio_id(user.get("studio_id"))
            t_sid = resolve_studio_id(p.get("studio_id"))
            if not t_sid or u_sid != t_sid:
                self._send_json({"error": "Forbidden: Cannot upload photos for another studio."}, 403)
                return
        else:
            self._send_json({"error": "Forbidden: Studio Partner or Admin privileges required."}, 403)
            return

        studio_id = resolve_studio_id(p.get("studio_id") or user.get("studio_id"))
        filename = (p.get("filename") or "").strip()
        image_base64 = (p.get("image_base64") or "").strip()
        caption = (p.get("caption") or "").strip()

        if not studio_id or not filename or not image_base64:
            self._send_json({"error": "studio_id, filename, and image_base64 are required."}, 400)
            return

        try:
            photo_url = save_base64_upload(studio_id, filename, image_base64)
        except UploadValidationError as uve:
            self._send_json({"ok": False, "error": str(uve)}, uve.status_code)
            return
        except ValueError as ve:
            self._send_json({"ok": False, "error": str(ve)}, 400)
            return
        conn = get_db()
        cur = conn.cursor()
        st = cur.execute("SELECT cover_photo, gallery_json FROM studios WHERE id = ?", (studio_id,)).fetchone()
        if not st:
            conn.close()
            self._send_json({"error": "Studio not found"}, 404)
            return

        gal = json.loads(st["gallery_json"] or "[]")
        is_cover = str(p.get("is_cover", "")).lower() in ("1", "true", "yes")
        if is_cover:
            if photo_url not in gal:
                gal.insert(0, photo_url)
            cover = photo_url
        else:
            gal.append(photo_url)
            cover = st["cover_photo"] or photo_url
        cur.execute(
            "UPDATE studios SET cover_photo = ?, gallery_json = ? WHERE id = ?",
            (cover, json.dumps(gal), studio_id),
        )
        conn.commit()
        conn.close()

        state = build_state_payload(p.get("selected_date"), current_user=user)
        state["uploaded_photo_url"] = photo_url
        state["caption"] = caption
        self._send_json(state)

    def handle_evotrap_bookings(self):
        user = self.get_current_user()
        if not user:
            self._send_json({"error": "Unauthorized: Studio authentication required"}, 401)
            return
        role = user.get("role")
        if role not in ("studio", "admin"):
            self._send_json({"error": "Forbidden: Studio Partner or Admin access required"}, 403)
            return

        conn = get_db()
        cur = conn.cursor()
        if role == "admin":
            rows = cur.execute("SELECT * FROM bookings ORDER BY created_at DESC, id DESC").fetchall()
        else:
            u_sid = resolve_studio_id(user.get("studio_id"))
            if not u_sid:
                conn.close()
                self._send_json({"ok": True, "bookings": []})
                return
            rows = cur.execute(
                "SELECT * FROM bookings WHERE studio_id = ? ORDER BY created_at DESC, id DESC",
                (u_sid,),
            ).fetchall()

        studio_names = {
            r["id"]: r["name"] for r in cur.execute("SELECT id, name FROM studios").fetchall()
        }
        conn.close()

        result = []
        for r in rows:
            bk = dict(r)
            est = int(bk.get("estimated_amount") or 0)
            adv = int(bk.get("advance_paid") or 0)
            token_paid = int(bk.get("token_amount") or 0)
            balance_due = 0 if bk.get("status") == "completed" else max(0, est - adv)
            result.append({
                "id": bk["id"],
                "booking_code": bk["booking_code"],
                "studio_id": bk["studio_id"],
                "studio_name": studio_names.get(bk["studio_id"], "Studio Partner"),
                "creator_project": bk["creator_project"],
                "creator_name": bk["creator_name"],
                "booking_date": bk["booking_date"],
                "status": bk["status"],
                "estimated_amount": est,
                "advance_paid": adv,
                "token_amount": token_paid,
                "balance_due": balance_due,
                "delivery_mode": bk.get("delivery_mode"),
                "delivery_file_label": bk.get("delivery_file_label"),
                "handoff_voucher": bk.get("handoff_voucher"),
                "kdm_key": bk.get("handoff_voucher"),
                "evotrap_locked": bool(bk.get("evotrap_locked", 0)),
                "evotrap_file_count": int(bk.get("evotrap_file_count", 0)),
            })
        self._send_json({"ok": True, "bookings": result})

    def handle_evotrap_booking_info(self, parsed):
        qs = urllib.parse.parse_qs(parsed.query)
        booking_id = qs.get("booking_id", [None])[0] or qs.get("booking", [None])[0]
        if not booking_id:
            self._send_json({"error": "booking_id parameter is required"}, 400)
            return

        user = self.get_current_user()
        conn = get_db()
        cur = conn.cursor()
        b = cur.execute(
            "SELECT * FROM bookings WHERE id = ? OR booking_code = ?",
            (booking_id, booking_id),
        ).fetchone()

        if not b:
            conn.close()
            self._send_json({"error": f"Booking '{booking_id}' not found"}, 404)
            return


        user = self.get_current_user()
        if user and user.get("role") == "studio":
            u_sid = resolve_studio_id(user.get("studio_id"))
            b_sid = resolve_studio_id(b["studio_id"])
            if u_sid != b_sid:
                conn.close()
                self._send_json({"error": "Forbidden: Cannot register lock for another studio's booking."}, 403)
                return


        bk = dict(b)
        st = cur.execute("SELECT name FROM studios WHERE id = ?", (bk["studio_id"],)).fetchone()
        studio_name = st["name"] if st else "Studio Partner"
        conn.close()

        est = int(bk.get("estimated_amount") or 0)
        adv = int(bk.get("advance_paid") or 0)
        balance_due = max(0, est - adv)

        # Release key gating (NEVER trust ?role= query param):
        # 1. Admin always has access.
        # 2. Studio staff has access ONLY if user.studio_id matches bk.studio_id.
        # 3. Creator / client has access ONLY if status == 'completed'.
        is_authorized_studio = False
        if user:
            if user.get("role") == "admin":
                is_authorized_studio = True
            elif user.get("role") == "studio":
                u_sid = resolve_studio_id(user.get("studio_id"))
                b_sid = resolve_studio_id(bk.get("studio_id"))
                if u_sid and b_sid and u_sid == b_sid:
                    is_authorized_studio = True

        handoff_voucher = bk["handoff_voucher"] if (bk["status"] == "completed" or is_authorized_studio) else None
        is_settled = bk["status"] == "completed"

        self._send_json(
            {
                "booking_id": bk["id"],
                "booking_code": bk["booking_code"],
                "project_title": bk["creator_project"],
                "studio_name": studio_name,
                "status": bk["status"],
                "settled": is_settled,
                "balance_due": 0 if is_settled else balance_due,
                "preview_url": bk.get("preview_url") or "https://vimeo.com/showcase/atmos-reel",
                "handoff_voucher": handoff_voucher,
                "evotrap_locked": bool(bk.get("evotrap_locked", 0)),
                "evotrap_file_count": int(bk.get("evotrap_file_count", 0)),
            }
        )

    def handle_evotrap_register_lock(self, p):
        booking_id = p.get("booking_id")
        if not booking_id:
            self._send_json({"error": "booking_id is required"}, 400)
            return

        file_count = int(p.get("file_count") or p.get("evotrap_file_count") or 0)
        conn = get_db()
        cur = conn.cursor()
        b = cur.execute(
            "SELECT * FROM bookings WHERE id = ? OR booking_code = ?",
            (booking_id, booking_id),
        ).fetchone()
        if not b:
            conn.close()
            self._send_json({"error": f"Booking '{booking_id}' not found"}, 404)
            return

        st_evotrap = cur.execute("SELECT * FROM studios WHERE id = ?", (b["studio_id"],)).fetchone()
        if not studio_has_pro(st_evotrap):
            conn.close()
            self._send_json({"ok": False, "code": "pro_required", "error": "EvoTrap AES-256-GCM Lock requires Evostudio Pro."}, 403)
            return

        user = self.get_current_user()
        if user and user.get("role") == "studio":
            u_sid = resolve_studio_id(user.get("studio_id"))
            b_sid = resolve_studio_id(b["studio_id"])
            if u_sid != b_sid:
                conn.close()
                self._send_json({"error": "Forbidden: Cannot register lock for another studio's booking."}, 403)
                return


        manifest_backup = p.get("manifest_backup")
        manifest_json = None
        if manifest_backup:
            manifest_json = json.dumps(manifest_backup) if isinstance(manifest_backup, dict) else str(manifest_backup)

        release_key = (p.get("release_key") or p.get("kdm_key") or "").strip().upper()
        set_clauses = ["evotrap_locked = 1", "evotrap_file_count = ?"]
        params = [file_count]
        if manifest_json:
            set_clauses.append("evotrap_recovery_json = ?")
            params.append(manifest_json)
        if release_key and len(release_key) >= 12:
            set_clauses.append("handoff_voucher = ?")
            params.append(release_key)
            set_clauses.append("delivery_mode = 'browser_file'")

        params.extend([b["id"], b["booking_code"]])
        cur.execute(
            f"UPDATE bookings SET {', '.join(set_clauses)} WHERE id = ? OR booking_code = ?",
            tuple(params),
        )
        conn.commit()
        conn.close()
        self._send_json(
            {
                "ok": True,
                "booking_id": b["id"],
                "booking_code": b["booking_code"],
                "evotrap_locked": 1,
                "evotrap_file_count": file_count,
                "recovery_stored": bool(manifest_json),
            }
        )

    def handle_evotrap_pick_folder(self):
        if sys.platform == "darwin":
            try:
                proc = subprocess.run(
                    ["osascript", "-e", 'POSIX path of (choose folder with prompt "Select Deliverable Folder")'],
                    capture_output=True,
                    text=True,
                    timeout=120,
                )
                if proc.returncode == 0:
                    folder_path = proc.stdout.strip().rstrip("/")
                    self._send_json({"ok": True, "path": folder_path})
                    return
                else:
                    self._send_json({"ok": False, "cancelled": True, "path": None, "message": "User cancelled folder selection"})
                    return
            except Exception as e:
                self._send_json({"ok": False, "error": f"Folder picker error: {e}", "path": None}, 500)
                return
        else:
            self._send_json({"ok": False, "error": "Native Finder picker is only available on macOS", "path": None}, 400)

    def handle_evotrap_lock_folder(self, p):
        source_folder = p.get("source_folder") or p.get("source_dir") or p.get("folder_path")
        dest_folder = p.get("dest_folder") or p.get("destination_folder") or p.get("dest_dir")
        booking_id = p.get("booking_id")
        if not source_folder or not dest_folder or not booking_id:
            self._send_json({"error": "source_folder, dest_folder, and booking_id are required"}, 400)
            return

        source_folder = os.path.abspath(source_folder)
        dest_folder = os.path.abspath(dest_folder)

        if source_folder == dest_folder:
            self._send_json({"error": "Source Master Folder and Destination SSD Folder cannot be the same. EvoTrap never modifies original master files."}, 400)
            return

        if not os.path.isdir(source_folder):
            self._send_json({"error": f"Source folder '{source_folder}' does not exist or is not a directory"}, 400)
            return

        # Double-lock guard on destination
        manifest_check_p = os.path.join(dest_folder, evotrap.MANIFEST_FILENAME)
        if os.path.exists(manifest_check_p):
            bk_code = "Unknown"
            try:
                with open(manifest_check_p, "r", encoding="utf-8") as f:
                    existing_m = json.load(f)
                    bk_code = existing_m.get("booking_code") or existing_m.get("booking_id") or "Unknown"
            except Exception:
                pass
            self._send_json({"error": f"Destination folder is already locked by EvoTrap (Booking #{bk_code}). Unlock it before locking again."}, 400)
            return

        conn = get_db()
        cur = conn.cursor()
        b = cur.execute(
            "SELECT * FROM bookings WHERE id = ? OR booking_code = ?",
            (booking_id, booking_id),
        ).fetchone()
        if not b:
            conn.close()
            self._send_json({"error": f"Booking '{booking_id}' not found"}, 404)
            return

        st_evotrap = cur.execute("SELECT * FROM studios WHERE id = ?", (b["studio_id"],)).fetchone()
        if not studio_has_pro(st_evotrap):
            conn.close()
            self._send_json({"ok": False, "code": "pro_required", "error": "EvoTrap AES-256-GCM Lock requires Evostudio Pro."}, 403)
            return

        user = self.get_current_user()
        if user and user.get("role") == "studio":
            u_sid = resolve_studio_id(user.get("studio_id"))
            b_sid = resolve_studio_id(b["studio_id"])
            if u_sid != b_sid:
                conn.close()
                self._send_json({"error": "Forbidden: Cannot register lock for another studio's booking."}, 403)
                return


        bk = dict(b)
        user = self.get_current_user()
        if user and user.get("role") == "studio":
            u_sid = resolve_studio_id(user.get("studio_id"))
            b_sid = resolve_studio_id(bk["studio_id"])
            if u_sid != b_sid:
                conn.close()
                self._send_json({"error": "Forbidden: Cannot lock deliverable for another studio's booking."}, 403)
                return

        release_key = bk.get("handoff_voucher")
        if not release_key:
            release_key = generate_handoff_voucher()
            cur.execute("UPDATE bookings SET handoff_voucher = ? WHERE id = ?", (release_key, bk["id"]))
            conn.commit()
            bk["handoff_voucher"] = release_key

        try:
            res = evotrap.export_package(source_folder, dest_folder, booking_id=bk["id"], key=release_key, server_url=f"http://127.0.0.1:{PORT}")
        except PermissionError as e:
            conn.close()
            self._send_json({"error": str(e)}, 403)
            return
        except Exception as e:
            conn.close()
            self._send_json({"error": f"EvoTrap export failed: {e}"}, 400)
            return

        # Enrich manifest with SQLite metadata
        manifest_p = os.path.join(dest_folder, evotrap.MANIFEST_FILENAME)
        if os.path.exists(manifest_p):
            try:
                st = cur.execute("SELECT name FROM studios WHERE id = ?", (bk["studio_id"],)).fetchone()
                s_name = st["name"] if st else "Studio Partner"
                with open(manifest_p, "r", encoding="utf-8") as mf:
                    m_data = json.load(mf)
                m_data["booking_code"] = bk["booking_code"]
                m_data["project_title"] = bk["creator_project"]
                m_data["studio_name"] = s_name
                m_data["balance_due"] = max(0, int(bk.get("estimated_amount", 0)) - int(bk.get("advance_paid", 0)))
                m_data["preview_url"] = bk.get("preview_url") or "https://vimeo.com/showcase/atmos-reel"
                with open(manifest_p, "w", encoding="utf-8") as mf:
                    json.dump(m_data, mf, indent=2)
            except Exception:
                pass

        file_count = res.get("file_count", 0)
        m_json = json.dumps(m_data) if 'm_data' in locals() and m_data else None
        if m_json:
            cur.execute(
                "UPDATE bookings SET evotrap_locked = 1, evotrap_file_count = ?, evotrap_recovery_json = ? WHERE id = ?",
                (file_count, m_json, bk["id"]),
            )
        else:
            cur.execute(
                "UPDATE bookings SET evotrap_locked = 1, evotrap_file_count = ? WHERE id = ?",
                (file_count, bk["id"]),
            )
        conn.commit()
        conn.close()

        self._send_json(
            {
                "ok": True,
                "source_folder": source_folder,
                "dest_folder": dest_folder,
                "folder_path": dest_folder,
                "booking_id": bk["id"],
                "booking_code": bk["booking_code"],
                "locked_files": file_count,
                "file_count": file_count,
                "elapsed_ms": res.get("elapsed_ms", 0),
                "release_key": release_key,
                "manifest_path": os.path.join(dest_folder, evotrap.MANIFEST_FILENAME),
            }
        )

    def handle_evotrap_unlock_folder(self, p):
        folder_path = p.get("folder_path")
        if not folder_path:
            self._send_json({"error": "folder_path is required"}, 400)
            return

        folder_path = os.path.abspath(folder_path)
        manifest_path = os.path.join(folder_path, evotrap.MANIFEST_FILENAME)
        if not os.path.exists(manifest_path):
            self._send_json({"error": f"Folder is not locked by EvoTrap (no {evotrap.MANIFEST_FILENAME})"}, 400)
            return

        try:
            with open(manifest_path, "r", encoding="utf-8") as f:
                manifest = json.load(f)
        except Exception as e:
            self._send_json({"error": f"Corrupt manifest: {e}"}, 400)
            return

        key = p.get("key")
        conn = get_db()
        cur = conn.cursor()
        bk_row = cur.execute(
            "SELECT * FROM bookings WHERE id = ? OR booking_code = ?",
            (manifest.get("booking_id"), manifest.get("booking_code")),
        ).fetchone()

        if not key:
            # Auto-unlock checking Evostudio payment
            if not bk_row:
                conn.close()
                self._send_json({"error": f"Booking '{manifest.get('booking_id')}' not found on server"}, 404)
                return

            bk = dict(bk_row)
            est = int(bk.get("estimated_amount") or 0)
            adv = int(bk.get("advance_paid") or 0)
            balance_due = max(0, est - adv)

            if bk.get("status") != "completed":
                conn.close()
                self._send_json(
                    {
                        "ok": False,
                        "error": f"Payment Pending: ₹{balance_due:,} due on Evostudio",
                        "balance_due": balance_due,
                        "status": bk.get("status"),
                        "booking_code": bk.get("booking_code"),
                    },
                    402,
                )
                return

            key = bk.get("handoff_voucher")
            if not key:
                conn.close()
                self._send_json({"error": "No handoff release key registered for this booking"}, 400)
                return

        conn.close()

        try:
            res = evotrap.unlock(folder_path, key=key)
        except PermissionError as e:
            self._send_json({"ok": False, "error": str(e)}, 403)
            return
        except Exception as e:
            self._send_json({"ok": False, "error": str(e)}, 400)
            return

        unlocked_count = res.get("file_count") or res.get("restored_count") or len(manifest.get("files", {}))
        self._send_json(
            {
                "ok": True,
                "folder_path": folder_path,
                "unlocked_files": unlocked_count,
                "file_count": unlocked_count,
                "elapsed_ms": res.get("elapsed_ms", 0),
            }
        )

    def handle_evotrap_inspect_folder(self, p):
        folder_path = p.get("folder_path")
        if not folder_path:
            self._send_json({"error": "folder_path is required"}, 400)
            return

        folder_path = os.path.abspath(folder_path)
        if not os.path.isdir(folder_path):
            self._send_json({"error": f"Folder '{folder_path}' does not exist or is not a directory"}, 400)
            return

        try:
            info = evotrap.inspect_folder(folder_path)
        except PermissionError as e:
            self._send_json({"error": str(e)}, 403)
            return
        except Exception as e:
            self._send_json({"error": f"Inspect failed: {e}"}, 400)
            return

        if info["status"] == "locked":
            conn = get_db()
            cur = conn.cursor()
            bk_row = cur.execute(
                "SELECT * FROM bookings WHERE id = ? OR booking_code = ?",
                (info.get("booking_id"), info.get("booking_code")),
            ).fetchone()

            payment_status = bk_row["status"] if bk_row else "unknown"
            est = int(bk_row["estimated_amount"]) if bk_row else 0
            adv = int(bk_row["advance_paid"]) if bk_row else 0
            balance_due = max(0, est - adv) if bk_row else info.get("balance_due", 0)
            booking_code = bk_row["booking_code"] if bk_row else info.get("booking_code")
            project_title = bk_row["creator_project"] if bk_row else info.get("project_title")
            studio_name = info.get("studio_name")
            if bk_row:
                st_row = cur.execute("SELECT name FROM studios WHERE id = ?", (bk_row["studio_id"],)).fetchone()
                if st_row:
                    studio_name = st_row["name"]

            conn.close()

            self._send_json(
                {
                    "ok": True,
                    "status": "locked",
                    "folder_path": folder_path,
                    "booking_id": info.get("booking_id"),
                    "booking_code": booking_code,
                    "project_title": project_title,
                    "studio_name": studio_name,
                    "balance_due": balance_due,
                    "payment_status": payment_status,
                    "file_count": info.get("file_count", 0),
                    "locked_at": info.get("locked_at"),
                    "preview_url": info.get("preview_url"),
                }
            )
        else:
            self._send_json(
                {
                    "ok": True,
                    "status": "unlocked",
                    "folder_path": folder_path,
                    "file_count": info.get("file_count", 0),
                    "files": info.get("files", []),
                    "message": "Folder is not locked by EvoTrap",
                }
            )


def main():
    init_db()
    if "--init-only" in sys.argv:
        print("Evostudio SQLite database initialized at:", DB_PATH)
        return

    host = os.environ.get("HOST") or ("0.0.0.0" if ("PORT" in os.environ or IS_PRODUCTION) else "127.0.0.1")
    server = ThreadingHTTPServer((host, PORT), EvostudioHandler)
    print(f"Evostudio PWA running at http://{host}:{PORT} (env={EVOSTUDIO_ENV}, db={DB_BACKEND})")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
