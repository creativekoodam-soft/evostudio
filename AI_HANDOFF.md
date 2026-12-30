# Evostudio — AI Handoff & Disaster-Recovery Briefing

> **Security rule:** This file contains **zero** secrets, API keys, PINs, tokens, or `DATABASE_URL` values. Never commit credentials here.

Use this document to bring any AI assistant (ChatGPT, Claude, Gemini, Cursor, or Antigravity) up to speed from zero context. All paths, tables, routes, constants, and commands below are verified directly against the codebase.

---

## 1. Product Identity & Business Rules

- **Product & Owner:** **Evostudio** — Post-Production Studio Marketplace + Studio OS PWA/Mobile App. Product of **Evolution Entertainment** (*NOT* Creative Koodam).
- **Business Model (Zero-Commission SaaS):**
  - **Free Tier (`₹0`):** Marketplace listing, bookings, basic studio operations.
  - **Pro Tier (`₹1,499/mo` or `₹14,990/yr`):** `PRO_MONTHLY_PAISE = 149900`, `PRO_ANNUAL_PAISE = 1499000`, with a **30-day free trial** (`plan_status = 'trialing'`, `trial_ends_at`).
  - Entitlement check: `studio_has_pro(studio_row)` in `server.py`.
  - **Strict UI Rule:** Subscription tiers and SaaS pricing are **strictly hidden from Creators**. Only Studio Partners and Admin OS see them.
- **EvoTrap (Non-Destructive Copy-on-Export Locker):**
  - `evotrap.py` encrypts deliverables using **Copy-on-Export full-file AES-256-GCM** (original master folder is strictly **read-only**).
  - Key derivation: **PBKDF2-HMAC-SHA256** (100,000 iterations, 16-byte salt, 32-byte key) from 20-char KDM key (`EVO-XXXX-XXXX-XXXX-XXXX`).
  - Wire format: `[12-byte IV] + [ciphertext] + [16-byte GCM auth tag]`. Native OpenSSL via `ctypes` with Node.js fallback.
  - **Studio OS** embeds EvoTrap locking controls; `public/evotrap.html` (`https://evostudio.in/evotrap.html`) is **Client-only unlock** (after balance settlement).
- **Authoritative Monetary Math:**
  - All money calculations use **integer paise** on the backend.
  - Helper functions in `server.py`: `paise_to_inr(paise)`, `round_gst_paise(subtotal_paise, is_gst_reg=True)`, `compute_booking_financials(...)`, and `derive_payment_status(...)`.
  - **Indian CGST/GST Whole-Rupee Rounding (`round_gst_paise`):** computes 18% GST half-up in paise, then rounds to the nearest whole rupee (multiple of `100` paise). Remaining balances `<= 99` paise after a payment are treated as `paid`.

---

## 2. Repositories, Architecture & Live Stack

### Repositories & Paths
- **Web + Backend Repo:** `/Users/creativekoodam/Gemapp/evostudio`
  - Remote: `https://github.com/creativekoodam-soft/evostudio.git` (`origin/main`)
  - Backend: Python stdlib HTTP server (`server.py`, ~10,312 lines) + `evotrap.py` + `psycopg[binary]>=3.1.0` (`requirements.txt`). Runs on SQLite (`evostudio.db`) locally and PostgreSQL/Supabase in production via `DATABASE_URL`.
  - Frontend (PWA): Static files in `public/` (`index.html`, `app.js`, `styles.css`, `admin.html`, `pay.html`, `evotrap.html`, `legal.html`, `manifest.json`, `sw.js`, `icon.svg`).
- **Mobile App Repo:** `/Users/creativekoodam/Gemapp/evostudio_mobile`
  - Flutter app (`version: 1.0.0+1`, Dart SDK `^3.12.2`), connected to `server.py`.
  - Key packages: `http`, `image_picker`, `shared_preferences`, `url_launcher`, `pdf`, `printing`, `flutter_cashfree_pg_sdk`.
  - Screens (`lib/screens/`): `splash_screen.dart`, `login_screen.dart`, `creator_home_screen.dart`, `studio_detail_screen.dart`, `creator_bookings_screen.dart`, `studio_os_screen.dart`.
  - Services (`lib/services/`): `api_client.dart`, `cashfree_checkout_helper.dart`.

### Git Account Note
Always push the web repo using the `creativekoodam-soft` GitHub account:
```bash
gh auth switch --user creativekoodam-soft && git push
```

### Live Infrastructure
- **Live Domain:** `https://evostudio.in`
- **Hosting:** Render web service (`render.yaml`, `healthCheckPath: /api/health`, `startCommand: python3 server.py`).
- **Database:** Supabase PostgreSQL (project ref: `vnjwhfexzsqmrifuktyj`). Local dev uses SQLite (`evostudio.db`).
- **Keep-Alive Ping:** `cron-job.org` pings `GET /api/health` every 10 minutes.
- **Payments:** Cashfree Production **whitelisted & verified** using API version `x-api-version: 2023-08-01` and idempotent webhook handling (`/api/payments/webhook`).
- **Empty-Slate Production Mode:** `EVOSTUDIO_SEED_DEMO=0` disables demo seeding on boot and relies on `ADMIN_PHONE`, `ADMIN_PIN`, and `ADMIN_NAME` for the admin account. (Demo cleanup helper: `scripts/clear_demo_data.py`.)

### Required Render Environment Variables (Names Only)
| Variable | Purpose |
|---|---|
| `EVOSTUDIO_ENV` | Runtime environment (`production`) |
| `EVOSTUDIO_SECRET` | Primary server signing secret (auto-generated on Render) |
| `EVOSTUDIO_SESSION_SECRET` | Optional dedicated session signing secret |
| `DATABASE_URL` | Supabase PostgreSQL connection string |
| `CASHFREE_ENV` | Cashfree mode (`production`) |
| `CASHFREE_CLIENT_ID` | Cashfree PG client ID (`CASHFREE_APP_ID` alias supported) |
| `CASHFREE_CLIENT_SECRET` | Cashfree PG client secret (`CASHFREE_SECRET_KEY` alias supported) |
| `CASHFREE_WEBHOOK_SECRET` | Cashfree webhook HMAC verification secret |
| `ALLOWED_ORIGINS` | Allowed CORS origins (comma-separated) |
| `PUBLIC_BASE_URL` | Canonical public URL (`https://evostudio.in`) |
| `EVOSTUDIO_SEED_DEMO` | `0` for empty-slate production, `1` for demo seed |
| `ADMIN_PHONE` / `ADMIN_PIN` / `ADMIN_NAME` | Bootstrap admin credentials when `EVOSTUDIO_SEED_DEMO=0` |
| `EVOSTUDIO_ALLOW_MOCK_PAY` | Keep unset/`0` in production |
| `SUPABASE_URL` | Optional Supabase project URL for persistent media storage |
| `SUPABASE_SERVICE_ROLE_KEY` | Optional Supabase service role key for Storage uploads (secret) |
| `SUPABASE_STORAGE_BUCKET` | Optional Storage bucket name (default: `evostudio-media`) |
| `PLATFORM_LEGAL_NAME` | Optional SaaS invoice issuer name (default: `Evolution Entertainment`) |
| `PLATFORM_ADDRESS` | Optional SaaS invoice issuer address (default: `Chennai, Tamil Nadu, India`) |
| `PLATFORM_GSTIN` | Optional platform GSTIN (empty = Non-GST Bill of Supply; set = 18% GST w/ SAC `998314`) |
| `HOST` / `PORT` | Server bind address & port (default Render injects `PORT`) |

---

## 3. Database Tables & Core API Endpoints

### Database Tables (`supabase/schema.sql` — 22 tables; 20 managed directly in `server.py`)
1. `profiles` — Optional Supabase Auth metadata
2. `users` — Mobile + PIN auth accounts (`creator`, `studio`, `admin`)
3. `creator_wallet` — Creator profile, saved studios, projects, loyalty points/tier
4. `studios` — Studio directory, bank/UPI fields, GST, SaaS plan/trial fields, `partner_type`
5. `studio_rooms` — Suites/rooms with hourly, half-day, full-day, overnight rates
6. `engineers` — Studio engineers & specialties
7. `room_slots` — Cinema-style slot holds/bookings/blocks (default = available)
8. `bookings` — Bookings & enquiries with `slot_range` GiST exclusion constraints (no room/engineer overlap), 3-axis status (`session_status`, `payment_status`, `delivery_status`), EvoTrap & TDS fields
9. `token_payouts` — T+1 escrow & Easy Split payout ledger
10. `invoices` — Tax invoices / bills of supply with GST & TDS
11. `loyalty_ledger` — EvoClub points earned/redeemed
12. `studio_tasks` — Follow-up reminders & tasks
13. `studio_reviews` — Verified creator ratings & reviews
14. `payment_orders` — Cashfree PG orders & idempotent fulfillment
15. `payment_events` — Idempotent Cashfree webhook event log
16. `payouts` — Post-session payout settlements
17. `deliverables` — Deliverable vault (RLS enabled when Supabase `auth.uid()` exists)
18. `booking_payments` — Authoritative integer-paise transaction ledger
19. `payment_reminders` — WhatsApp/payment reminder log
20. `studio_customers` — Per-studio CRM & credit limits
21. `studio_quotations` — Studio quotations/estimates & conversion to bookings
22. `support_tickets` — Disputes, refunds, onboarding & bug tickets

*(Note: `supabase/schema.sql` includes Supabase-only RLS policies for `bookings` and `deliverables` inside a guarded `DO $$ ... END $$;` block.)*

### Core API Routes (`server.py`)
- **Health & State:** `GET /api/health`, `GET /api/state`
- **Auth / RBAC:** `POST /api/auth/login`, `/api/auth/register`, `/api/auth/logout`, `GET /api/auth/me`
- **Marketplace & Studios:** `/api/studios/claim-or-create`, `/api/studios/update-tax-profile`, `/api/studios/add-photo`, `/api/studios/upload-photo`, `/api/studios/rate`, `/api/studios/upgrade-tier`, `/api/slots/toggle-block`
- **Creator:** `/api/creator/update-profile`, `/api/creator/toggle-save`, `/api/creator/add-project`
- **Bookings & 3-Axis Tracking:** `/api/bookings/create`, `/api/bookings/create-direct` (Direct Booking), `/api/bookings/status`, `/api/bookings/check-in`, `/api/bookings/update-tracking`, `/api/bookings/configure-delivery`, `/api/bookings/pay-balance`, `/api/bookings/record-reminder`, `/api/cart/checkout`
- **Invoices & Payouts:** `/api/invoices/create`, `/api/invoices/mark-paid`, `/api/payouts/settle`, `/api/payouts/settle-all`
- **Public Payment Link (`pay.html`):** `/api/public/pay-info`, `/api/public/create-pay-order`
- **Cashfree PG:** `/api/payments/create-order`, `/api/payments/verify-order`, `/api/payments/webhook`
- **Pending Payments, Reports & CSV:** `/api/studio/pending-payments`, `/api/studio/reports`, `/api/studio/exports/csv`
- **Customers (CRM):** `/api/studio/customers`, `/api/studio/customer-detail`, `/api/studio/customers/update`
- **Quotations:** `/api/studio/quotations`, `/api/studio/quotations/create`, `/api/studio/quotations/update-status`
- **Subscriptions & Trial:** `/api/studio/subscription`, `/api/studio/subscription/start-trial`
- **Team & Engineers (incl. Solo/UPI):** `/api/studio/team`, `/api/studio/team/add`, `/api/studio/team/update`, `/api/studio/team/toggle-owner-engineer`
- **Tasks:** `/api/tasks/create`, `/api/tasks/toggle`
- **Support Tickets:** `/api/support/tickets/create`, `/api/support/my-tickets`, `/api/admin/support-tickets`, `/api/admin/support-tickets/update`
- **Admin OS:** `/api/admin/toggle-verify`, `/api/admin/studios/set-plan`
- **EvoTrap:** `/api/evotrap/bookings`, `/api/evotrap/booking-info`, `/api/evotrap/pick-folder`, `/api/evotrap/inspect-folder`, `/api/evotrap/lock-folder`, `/api/evotrap/register-lock`, `/api/evotrap/unlock-folder`

---

## 4. Design System ("Emberglass") & Conventions

- **Design System:** **Emberglass** — unified across `public/styles.css` (web) and `evostudio_mobile/lib/design/emberglass.dart` + `lib/theme/app_theme.dart` (Flutter).
- **Palette (Web CSS tokens):**
  - Ground / Surface: `#F5F7FA` (`--bg`), `#EEF2F6` (`--bg-subtle`), `rgba(255,255,255,0.92)` (`--surface`), `#0F172A` (`--text`), `#475569` (`--text-secondary`), `#64748B` (`--text-muted`).
  - Brand (Ember): `#DC2626` (`--brand`), `#F97316` (`--brand-light`), `#EA580C` (`--brand-accent`), gradient `linear-gradient(135deg, #F97316, #DC2626)`.
  - Semantic: Emerald `#059669` (`--emerald`, Checked In/Settled/Open), Gold/Amber `#D97706` (`--gold`/`--amber`, EvoClub/Warnings).
- **Typography:** `Inter` (UI/sans) + `JetBrains Mono` (numbers, KPIs, prices, codes with `tabular-nums`). Both bundled as variable fonts in Flutter (`assets/fonts/`).
- **i18n (EN / தமிழ்):** Bilingual dictionary in `public/app.js` (`toggleLanguage()`, `headerLangToggleBtn`) and `evostudio_mobile/lib/localization/i18n.dart`.
- **Cache Busting:** Bump query versions in `public/index.html` whenever changing JS/CSS:
  - Currently: `styles.css?v=41`, `app.js?v=61`.
- **Auth PIN Policy:** **6-digit PIN** required for new signup/registration/reset; **4–6 digit PIN** accepted on login for backwards compatibility.

---

## 5. Verification & QA Checklist (Commands)

### Web / Backend (`/Users/creativekoodam/Gemapp/evostudio`)
```bash
# Syntax checks
python3 -m py_compile server.py evotrap.py
node --check public/app.js

# Test suites
python3 test_evostudio.py
python3 test_evotrap.py
```

### Flutter Mobile (`/Users/creativekoodam/Gemapp/evostudio_mobile`)
```bash
# Static analysis & tests
flutter analyze
flutter test

# Release builds
flutter build apk --release
flutter build appbundle --release

# Device install / testing (phone or tablet, e.g. R9WN92C8N9J)
adb devices
adb -s R9WN92C8N9J install -r build/app/outputs/flutter-apk/app-release.apk
```

---

## 6. Current Status & Pending Backlog

- **Latest Verified Commit (before this doc):** `e51dba9` — *Remove fake signup defaults, add Edit Profile & Photos modal, unify ₹1,499/mo copy (app.js?v=56)*
- **Current Web Asset Versions:** `app.js?v=61`, `styles.css?v=41`
- **Mobile Repo Commit:** `ca20fa7` — *Initial commit: Evostudio Mobile Flutter App connected to server.py*

### Completed in Prompt #62 (Official Evostudio Sprocket Logo Rollout & Cinema Splash Animation)
- **Web Logo Rollout (`/Users/creativekoodam/Gemapp/evostudio`):**
  - Installed `brand/evostudio_sprocket_mark.svg` as `public/icon.svg` and `brand/evostudio_sprocket_horizontal.svg` as `public/logo-horizontal.svg`.
  - Updated favicons, header brand marks, login card logos, and `.brand-logo-svg` sizing (`object-fit: contain`, zero clipping) across `public/index.html`, `public/admin.html`, `public/evotrap.html`, `public/pay.html`, `public/legal.html`, and `public/styles.css`.
  - Added official Sprocket horizontal lockup header (`logo-horizontal.svg`) to printable GST Invoices and Quotations in `public/app.js` and bumped `app.js?v=61` in `public/index.html` and `public/admin.html`.
- **Flutter Mobile Icons & Brand Mark (`/Users/creativekoodam/Gemapp/evostudio_mobile`):**
  - Generated crisp SDF anti-aliased PNG assets from `brand/evostudio_sprocket_mark.svg`:
    - Android launcher icons across `mipmap-{mdpi,hdpi,xhdpi,xxhdpi,xxxhdpi}/ic_launcher.png` on cinema-dark `#0C0C0E` with subtle warm Ember glow.
    - Play Store icon at `brand/play_store_icon_512.png` (`512x512`, opaque background, safe padding).
    - Transparent in-app marks `assets/images/evostudio_sprocket_mark.png` and `assets/images/evostudio_sprocket_mark_white.png` registered in `pubspec.yaml`.
  - Replaced the legacy equaliser bars in `EmberLogo` (`lib/design/emberglass.dart`) with the official Sprocket mark so `login_screen.dart`, `creator_home_screen.dart`, and `studio_os_screen.dart` all display the new logo.
- **Cinema Sprocket Splash Animation (`lib/screens/splash_screen.dart`):**
  - Redesigned `SplashScreen` around a smooth 1.65s single-controller animation: Sprocket mark fades and scales in (`Curves.easeOutBack`) with a crisp cinema-reel quarter-turn locking cleanly upright over a warm Ember radial glow.
  - **Evostudio** wordmark + `"Chennai Post-Production OS"` subtitle slides/fades in beneath, transitioning via `FadeTransition` into `LoginScreen` / authenticated home with existing token auto-login intact.
  - Updated `test/widget_test.dart`; verified `flutter analyze`, `flutter test`, and rebuilt signed `app-release.aab` & `app-release.apk`.

### Completed in Prompt #61 (Play Store Closed Testing Prep — `applicationId` & Release Signing Config)
- Audited `/Users/creativekoodam/Gemapp/evostudio_mobile/android/app/build.gradle.kts`, `AndroidManifest.xml`, and `pubspec.yaml` (`version: 1.0.0+1`).
- Updated production `applicationId` to **`in.evostudio.app`** (keeping `namespace = "com.evostudio.evostudio_mobile"` consistent with `MainActivity.kt`) and updated `android:label` from `evostudio_mobile` to **`Evostudio`**.
- Added `android/key.properties`, `*.jks`, and `*.keystore` to `evostudio_mobile/.gitignore` so signing secrets can never be committed.
- Created `evostudio_mobile/android/key.properties.example` (`storePassword`, `keyPassword`, `keyAlias=upload`, `storeFile=/Users/creativekoodam/evostudio-upload-key.jks`).
- Updated `android/app/build.gradle.kts` to load `android/key.properties` into `signingConfigs.release` when present, falling back to debug signing with a clear Gradle warning when absent.
- Verified `flutter analyze`, `flutter test`, `flutter build apk --release`, and `flutter build appbundle --release`.

### Completed in Prompt #60 (Self-Serve Pro Subscription Checkout & Evolution Entertainment Invoices)
- Added `subscription_invoices` table idempotently in `server.py` (SQLite `migrate_db()` & Postgres `init_db()`) and `supabase/schema.sql`.
- Added dynamic platform billing helpers (`get_platform_billing_config()`, `compute_subscription_pricing()`) reading optional `PLATFORM_LEGAL_NAME` (default `Evolution Entertainment`), `PLATFORM_ADDRESS`, and `PLATFORM_GSTIN` (empty → Non-GST *Bill of Supply*; set → 18% GST via `round_gst_paise` with SAC `998314`).
- Added Owner-only `POST /api/studio/subscription/create-order` (`monthly` → `149900` paise / `₹1,499`, `annual` → `1499000` paise / `₹14,990`; `403` for Engineers/Creators). Creates a Cashfree order with **NO `order_splits`** (100% revenue to Evolution Entertainment).
- Updated `_fulfill_payment_order` (called idempotently by both `/api/payments/verify-order` and `/api/payments/webhook`) with `_execute_subscription_fulfillment`: activates `plan_tier = 'pro'`, `plan_status = 'active'`, `billing_cycle`, extends `plan_expires_at` by `30` or `365` days, and issues a single `SUB-YYYY-NNN` row in `subscription_invoices`.
- Updated `GET /api/studio/subscription` to return `platform_billing` and Owner-only `subscription_invoices` (hidden from Engineers/Creators).
- Web Studio Partner OS (`app.js?v=60`, `public/index.html`, `public/admin.html`): wired **Upgrade Monthly (`₹1,499/mo`)** & **Upgrade Annual (`₹14,990/yr · Save 2 Months`)** buttons through Cashfree Web SDK v3 modal → `/api/payments/verify-order`, plus **Subscription Billing History** with a **Print / PDF Invoice** Emberglass invoice window issued by **Evolution Entertainment**.
- Flutter Mobile (`evostudio_mobile`): added `createSubscriptionOrder` in `api_client.dart`, `CashfreeCheckoutHelper.paySubscription` in `cashfree_checkout_helper.dart`, wired **Upgrade Monthly / Annual** and **Subscription Invoices** with **Print / Save PDF** (`pdf` + `printing`) in `studio_os_screen.dart`.
- Added Prompt #60 tests in `test_evostudio.py` covering Owner monthly/annual order creation without `order_splits`, Engineer/Creator `403`, idempotent `verify-order` activation & single `SUB-...` invoice creation, and Owner-only invoice visibility.

### Completed in Prompt #59 (Supabase Storage Adapter, Health & Structured 500 Logging)
- Added zero-dependency stdlib (`urllib.request`) **Supabase Storage** adapter in `server.py`:
  - Helpers `get_supabase_storage_config()`, `supabase_storage_enabled()`, and `upload_bytes_to_supabase_storage(raw_bytes, object_path, content_type)` reading `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, and `SUPABASE_STORAGE_BUCKET` (default: `evostudio-media`).
  - Uploads via `POST {SUPABASE_URL}/storage/v1/object/{bucket}/{object_path}` with `Authorization`, `apikey`, `Content-Type`, and `x-upsert: true`, returning the permanent public URL `{SUPABASE_URL}/storage/v1/object/public/{bucket}/{object_path}`.
  - Updated `save_base64_upload` (shared by studio photo uploads & booking dispute proof uploads) to keep all Prompt #58 validation (magic bytes JPEG/PNG/WebP + `<= 5 MB`) and upload to Supabase Storage when configured, falling back cleanly to local `public/uploads/` otherwise.
- Added `"storage": "supabase" | "local"` to `GET /api/health` (without exposing keys or secrets).
- Added `_log_unhandled_error(method, exc)` in `EvostudioHandler` and wired it into `do_GET`/`do_POST` exception catchers to emit a single-line structured JSON error log (`level`, `request_id`, `method`, `path`, `error`) to `sys.stderr` and include `request_id` in the HTTP 500 JSON response.
- Added Prompt #59 unit tests in `test_evostudio.py` covering mocked Supabase upload & `/api/health` `"storage": "supabase"`, local fallback & `"storage": "local"`, and structured JSON 500 logging; updated the existing exact `/api/health` assertion.

### Completed in Prompt #58 (Security Hardening — Rate Limiting, Headers, Cookies & Upload Magic Bytes)
- Added thread-safe in-memory `SlidingWindowRateLimiter` in `server.py` (with `EVOSTUDIO_DISABLE_RATE_LIMIT=1` toggle for non-security unit tests):
  - Brute-force protection keyed by `(normalized_phone, client_ip)` on `POST /api/auth/login` and `POST /api/account/delete`: allows up to **5 failed attempts / 15-min window**; 6th attempt returns **`HTTP 429`** (`retry_after_seconds` + `Retry-After` header). Resets immediately on successful login (and deletion).
  - Lighter per-IP rate limit (**10 requests / 15-min window**) on `POST /api/auth/register` and `POST /api/bookings/dispute` (`HTTP 429` + `Retry-After`).
- Hardened `EvostudioHandler.end_headers()` to emit on every response: `X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy: camera=(self), geolocation=(self), microphone=()`, and `Strict-Transport-Security: max-age=31536000; includeSubDomains` when `EVOSTUDIO_ENV == 'production'`.
- Added `build_session_cookie(...)` so session `Set-Cookie` headers consistently include `HttpOnly; Path=/; SameSite=Lax` plus `; Secure` in production (`EVOSTUDIO_ENV == 'production'`). Verified all PIN hash and HMAC signature comparisons use `hmac.compare_digest`.
- Hardened `save_base64_upload` and `handle_upload_studio_photo` with `UploadValidationError` and `detect_image_magic(...)`: enforces decoded size **`<= 5 MB`** (`HTTP 413` if exceeded) and strict magic-byte verification allowing only genuine **JPEG** (`\xff\xd8\xff`), **PNG** (`\x89PNG\r\n\x1a\n`), or **WebP** (`RIFF....WEBP`) matching the file extension (`HTTP 400` otherwise).
- Added Prompt #58 regression tests in `test_evostudio.py` covering login lockout/reset/isolation, register spam limit, security headers & prod cookie flags, SVG/HTML-as-image `HTTP 400`, >5 MB `HTTP 413`, and genuine image uploads.

### Completed in Prompt #57 (Booking Disputes w/ Proof, Studio GPS No-Show Verification, Optional PAN & On-Site Attendee)
- Added idempotent columns across `server.py` (SQLite + PostgreSQL migrations & CREATE TABLE) and `supabase/schema.sql`:
  - `studios`: `latitude REAL`, `longitude REAL`, `pan_number TEXT NOT NULL DEFAULT ''` (Owner & Admin only; stripped from Creator/public payloads).
  - `bookings`: `attendee_name TEXT NOT NULL DEFAULT ''`, `attendee_phone TEXT NOT NULL DEFAULT ''`, `dispute_status TEXT NOT NULL DEFAULT 'none'`, `noshow_lat REAL`, `noshow_lng REAL`, `noshow_distance_m INTEGER`, `noshow_gps_verified INTEGER NOT NULL DEFAULT 0`.
  - `support_tickets`: `booking_id TEXT NOT NULL DEFAULT ''`, `proof_image_url TEXT NOT NULL DEFAULT ''`.
- Added `POST /api/bookings/dispute` (locked to booking owner Creator, booking's Studio staff, or Admin; `403` otherwise) with optional base64 proof photo upload (`save_base64_upload`), linked `support_tickets` row (`category='dispute'`), and `bookings.dispute_status = 'open'`. Updated `POST /api/admin/support-tickets/update` to clear `bookings.dispute_status = 'resolved'` when Admin resolves a linked dispute ticket.
- Extended `POST /api/studios/update-profile` & `POST /api/studios/update-tax-profile` to validate and save `latitude`, `longitude`, and `pan_number` (10-char PAN regex, uppercase; Owner/Admin only).
- Updated `handle_booking_status` for `no_show`: accepts optional `staff_lat`/`staff_lng`, computes Haversine distance (`noshow_distance_m`) against studio pin when `allow_remote_sessions == 0`, and sets `noshow_gps_verified = 1` if `<= 200m` else `0`.
- Added optional `attendee_name`/`attendee_phone` to `_prepare_cart_checkout`/`_execute_cart_checkout`, `handle_cart_checkout`, and `handle_create_direct_booking`.
- Web UI (`app.js?v=59`, `public/index.html`, `public/admin.html`):
  - Booking-locked **`Report Issue / Dispute`** button & modal (with proof photo upload) on Creator & Studio OS booking cards + **`OPEN DISPUTE · PAYOUT HELD`** badge + clickable proof photo preview in `/admin.html`.
  - **`Pin My Studio Location (GPS)`** in Edit Profile & Photos, optional **`PAN Number (for Cashfree Easy Split KYC)`** in Tax & GST Profile, and 1-tap **`Open in Google Maps`** on public studio showcase pages.
  - Non-blocking browser geolocation capture on `No-Show` + **`✓ Studio GPS Verified`** / **`⚠ GPS Unverified (Admin Review)`** badges in `/admin.html`.
  - Optional **On-Site Attendee** fields on checkout & direct booking; **`Share PIN on WhatsApp`** pre-targets `attendee_phone` when present.
- Flutter Mobile (`evostudio_mobile`):
  - Parsed `latitude`, `longitude`, `panNumber`, `attendeeName`, `attendeePhone`, `disputeStatus`, and `noshowGpsVerified` in `StudioModel`/`BookingModel`.
  - Added `submitBookingDispute(...)` in `api_client.dart`, shared `booking_dispute_sheet.dart` (with `image_picker` camera/gallery proof), **`Report Issue / Dispute`** + **`OPEN DISPUTE · PAYOUT HELD`** on Creator & Studio OS booking cards, optional **PAN Number** field in Studio Owner Tax & GST Profile, and 1-tap **Open in Maps** icon button in `StudioDetailScreen`.
- Added Prompt #57 unit tests in `test_evostudio.py` covering dispute RBAC/proof/resolve, GPS No-Show Haversine `<= 200m` vs `5km`, PAN RBAC/privacy, and attendee persistence.

### Completed in Prompt #56 (Cashfree Easy Split Vendor Onboarding & `order_splits`)
- Added idempotent `studios` columns in `server.py` (SQLite + PostgreSQL migrations & CREATE TABLE) and `supabase/schema.sql`: `cashfree_vendor_id TEXT NOT NULL DEFAULT ''` and `cashfree_vendor_status TEXT NOT NULL DEFAULT 'not_linked'` (`'not_linked'` | `'pending'` | `'active'`).
- Added Founder Admin endpoints:
  - `POST /api/admin/studios/set-cashfree-vendor` (links/updates/unlinks a studio's `cashfree_vendor_id` & `cashfree_vendor_status`; `401` unauth, `403` non-admin).
  - `POST /api/admin/studios/sync-cashfree-vendor` (calls Cashfree `POST /easy-split/vendors` using studio bank holder, account number, IFSC / UPI, email, and phone when Easy Split credentials are configured).
- Hardened `build_state_payload` so Creators and public marketplace payloads **never** receive `cashfree_vendor_id`, `cashfree_vendor_status`, `bank_account_number`, `bank_ifsc`, `bank_holder_name`, or `bank_name` (Studio owners see only `cashfree_vendor_status`; Founder Admin sees both `cashfree_vendor_id` and `cashfree_vendor_status`).
- Added `build_cashfree_order_splits(...)` and attached `"order_splits": [{"vendor_id": ..., "percentage": 100}]` (or per-vendor `amount` for multi-studio carts) in `handle_payments_create_order` and `handle_public_create_pay_order` when the studio's `cashfree_vendor_id` is non-empty and `cashfree_vendor_status == 'active'`. Omitted cleanly when unlinked/pending.
- Updated `/admin.html` Studios list with a compact **Easy Split Vendor** badge (`Active: <vendor_id>`, `Pending: <vendor_id>`, or `Not Linked`) + quick **Link Vendor ID** button (`adminLinkCashfreeVendor`).
- Updated Studio Partner OS (`Tax & GST Profile` modal & `Plan & Billing` section) with a read-only **Direct Payout Status** badge (`Easy Split Active` vs `Direct UPI / Standard Payout`).
- Bumped `app.js?v=58` in both `public/index.html` and `public/admin.html`.
- Added unit tests in `test_evostudio.py` covering `order_splits` attachment when active, omission when not linked, `403` for non-admins, and privacy filtering for Creators/public state.

### Completed in Prompt #55 (Self-Service Account & Studio Deletion + Mobile Polish)
- Added `POST /api/account/delete` (Creator & Studio Owner only; `403` for Engineers & Founder Admin) with PIN + `"DELETE"` confirmation and atomic FK-safe cascade delete helpers (`_cascade_delete_studio`, `_cascade_delete_creator`) compatible with both SQLite and PostgreSQL.
- Added `POST /api/admin/studios/delete` (Founder Admin only; `403` for everyone else) reusing `_cascade_delete_studio`.
- Added red **Danger Zone** + permanent deletion warning modal (`#deleteAccountModal`) in Web Creator Profile, Studio Partner OS Plan & Billing / Edit Profile modal (Owner-only), and `/admin.html` Studios list (`Delete` button).
- Added Play Store Data Safety **Account Deletion** disclosure in `public/legal.html#privacy` and bumped `app.js?v=57` in both `public/index.html` and `public/admin.html`.
- Added `deleteAccount` in Flutter `api_client.dart`, shared `delete_account_dialog.dart`, Danger Zone flows in `creator_home_screen.dart` & `studio_os_screen.dart` (Owner-only), plus synced Prompt #54 `New` rating badge & empty-photo placeholder in mobile.
- Added Prompt #55 tests to `test_evostudio.py` covering bad PIN/`DELETE` text, Engineer `403`, Creator cascade delete + slot release + login `401`, and Studio Owner full cascade delete.

### Completed in Prompt #54 (Creative Koodam Onboarding & Profile Fixes)
- Removed fake signup defaults in `handle_auth_register` & `handle_claim_or_create_studio`: empty `cover_photo`/`gallery_json` (`""` / `"[]"`), `rating = 0.0`, `review_count = 0`, empty `address` (no fake `"No. 1, Main Road"`).
- Added `POST /api/studios/update-profile` & `POST /api/studios/rooms/upsert` (Owner/Admin only; `403` for Engineers/Creators/cross-studio) and `studio_rooms.description` migration.
- Added `multipart/form-data` + `is_cover` support to `POST /api/studios/upload-photo` (keeping base64 JSON Flutter compatibility intact).
- Added **Edit Profile & Photos** Emberglass modal in Web Studio Partner OS (`Profile & Address`, `Studio Photos`, `Rooms & Rates`), sleek neutral placeholder banners for photo-less studios, and **`New`** rating badge when `review_count === 0`.
- Unified all remaining `₹999/mo` / `₹999/month` / stale `10/mo` quota strings to **`₹1,499/mo`** and accurate Free Plan copy (**Unlimited Direct Bookings, Calendar, Check-In PIN & Counter Pay — 0% booking commission**), and removed the stale `Pro Tool` badge from the Calendar header.
- Bumped `public/index.html` to `app.js?v=56` and added Prompt #54 coverage in `test_evostudio.py`.

### Pending Next Tasks (starting at Prompt #62)
1. **Creator Walkthrough:** End-to-end live walkthrough of Creator discovery, slot booking, 10% token checkout, and deliverable unlock.
2. **Play Store Release Prep:** Generate/configure upload keystore, sign release bundle, build `.aab` (`flutter build appbundle --release`), and upload to Google Play Closed Testing.
3. **Post-Launch Infrastructure & Integrations:**
   - SMS OTP provider integration (replace/augment PIN-only auth)
   - Cashfree Easy Split live vendor activation & settlement verification in production dashboard
   - Supabase Storage for persistent uploaded studio photos/assets (replacing ephemeral local `public/uploads/`)
   - Upgrade Render plan to **Starter** (always-on, no cold starts)
