-- ============================================================================
-- EVOSTUDIO: Cinema Studio Marketplace + Management PWA (Tamil Nadu-First)
-- Complete PostgreSQL / Supabase Schema (100% type-aligned with server.py)
--
-- If upgrading from an earlier partial UUID schema boot, reset public schema:
--   DROP SCHEMA public CASCADE; CREATE SCHEMA public;
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS btree_gist;

-- 1. PROFILES (Optional Supabase Auth user metadata)
CREATE TABLE IF NOT EXISTS profiles (
  id TEXT PRIMARY KEY,
  role TEXT NOT NULL CHECK (role IN ('creator', 'studio_owner', 'admin')),
  full_name TEXT NOT NULL,
  phone TEXT NOT NULL UNIQUE,
  email TEXT,
  company_or_channel TEXT,
  city TEXT DEFAULT 'Chennai',
  loyalty_points INTEGER NOT NULL DEFAULT 0,
  loyalty_tier TEXT NOT NULL DEFAULT 'Silver' CHECK (loyalty_tier IN ('Silver', 'Gold', 'Platinum')),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 1B. APP USERS (Mobile + PIN Auth Sessions)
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

-- 1C. CREATOR WALLET & PROFILE METADATA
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

-- 2. STUDIOS (Directory Listings + SaaS Subscription Status)
CREATE TABLE IF NOT EXISTS studios (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  slug TEXT NOT NULL UNIQUE,
  city TEXT NOT NULL DEFAULT 'Chennai',
  locality TEXT NOT NULL,
  address TEXT NOT NULL,
  tagline TEXT NOT NULL,
  description TEXT NOT NULL,
  cover_photo TEXT NOT NULL DEFAULT '',
  gallery_json TEXT NOT NULL DEFAULT '[]',
  services_json TEXT NOT NULL DEFAULT '[]',
  languages_json TEXT NOT NULL DEFAULT '["Tamil","English"]',
  equipment_json TEXT NOT NULL DEFAULT '[]',
  portfolio_json TEXT NOT NULL DEFAULT '[]',
  budget_band TEXT NOT NULL,
  whatsapp_number TEXT NOT NULL,
  contact_phone TEXT NOT NULL,
  gstin TEXT NOT NULL DEFAULT '',
  bank_account_label TEXT NOT NULL DEFAULT 'HDFC Bank •••• 8821 (IFSC: HDFC0001204)',
  bank_holder_name TEXT NOT NULL DEFAULT '',
  bank_name TEXT NOT NULL DEFAULT '',
  bank_account_number TEXT NOT NULL DEFAULT '',
  bank_ifsc TEXT NOT NULL DEFAULT '',
  is_claimed INTEGER NOT NULL DEFAULT 1,
  is_verified INTEGER NOT NULL DEFAULT 1,
  loyalty_partner INTEGER NOT NULL DEFAULT 1,
  subscription_tier TEXT NOT NULL DEFAULT 'pro_saas',
  plan_tier TEXT NOT NULL DEFAULT 'free',
  plan_status TEXT NOT NULL DEFAULT 'active',
  billing_cycle TEXT NOT NULL DEFAULT 'monthly',
  trial_ends_at TEXT NOT NULL DEFAULT '',
  plan_expires_at TEXT NOT NULL DEFAULT '',
  rating DOUBLE PRECISION NOT NULL DEFAULT 4.9,
  review_count INTEGER NOT NULL DEFAULT 24,
  open_hour INTEGER NOT NULL DEFAULT 9,
  close_hour INTEGER NOT NULL DEFAULT 21,
  gst_registered INTEGER NOT NULL DEFAULT 1,
  owner_works_as_engineer INTEGER NOT NULL DEFAULT 0,
  partner_type TEXT NOT NULL DEFAULT 'studio',
  upi_id TEXT NOT NULL DEFAULT '',
  allow_remote_sessions INTEGER NOT NULL DEFAULT 0,
  cashfree_vendor_id TEXT NOT NULL DEFAULT '',
  cashfree_vendor_status TEXT NOT NULL DEFAULT 'not_linked' CHECK (cashfree_vendor_status IN ('not_linked', 'pending', 'active')),
  latitude DOUBLE PRECISION,
  longitude DOUBLE PRECISION,
  pan_number TEXT NOT NULL DEFAULT '',
  owner_id TEXT
);

-- 3. STUDIO ROOMS / SUITES (Each has its own Cinema-Style Slot Grid & Shift Pricing)
CREATE TABLE IF NOT EXISTS studio_rooms (
  id TEXT PRIMARY KEY,
  studio_id TEXT NOT NULL REFERENCES studios(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  category TEXT NOT NULL,
  capacity INTEGER NOT NULL,
  hourly_rate INTEGER NOT NULL,
  half_day_rate INTEGER NOT NULL,
  full_day_rate INTEGER NOT NULL,
  overnight_rate INTEGER NOT NULL DEFAULT 0,
  photo_url TEXT NOT NULL DEFAULT '',
  specs_json TEXT NOT NULL DEFAULT '[]'
);

-- 3B. STUDIO ENGINEERS (Separate Resource Scheduling & Specialty Allocation)
CREATE TABLE IF NOT EXISTS engineers (
  id TEXT PRIMARY KEY,
  studio_id TEXT NOT NULL REFERENCES studios(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  specialty TEXT NOT NULL,
  hourly_or_shift_rate INTEGER NOT NULL,
  is_active INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 4. ROOM SLOTS (Cinema-Ticket Style: Default = Available unless present here)
CREATE TABLE IF NOT EXISTS room_slots (
  id SERIAL PRIMARY KEY,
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

-- 5. BOOKINGS & ENQUIRIES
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
  tds_rate DOUBLE PRECISION NOT NULL DEFAULT 0.0,
  tds_amount INTEGER NOT NULL DEFAULT 0,
  tds_pan TEXT,
  paid_net_of_tds INTEGER NOT NULL DEFAULT 0,
  engineer_id TEXT,
  attendee_name TEXT NOT NULL DEFAULT '',
  attendee_phone TEXT NOT NULL DEFAULT '',
  dispute_status TEXT NOT NULL DEFAULT 'none' CHECK (dispute_status IN ('none', 'open', 'resolved')),
  noshow_lat DOUBLE PRECISION,
  noshow_lng DOUBLE PRECISION,
  noshow_distance_m INTEGER,
  noshow_gps_verified INTEGER NOT NULL DEFAULT 0,
  booking_mode TEXT NOT NULL DEFAULT 'hourly',
  shift_name TEXT,
  slot_range TSTZRANGE,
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
  booking_notes TEXT NOT NULL DEFAULT '',

  CONSTRAINT no_overlapping_room_bookings EXCLUDE USING gist (
    room_id WITH =,
    slot_range WITH &&
  ) WHERE (slot_range IS NOT NULL AND status NOT IN ('cancelled', 'no_show')),

  CONSTRAINT no_overlapping_engineer_bookings EXCLUDE USING gist (
    engineer_id WITH =,
    slot_range WITH &&
  ) WHERE (engineer_id IS NOT NULL AND slot_range IS NOT NULL AND status NOT IN ('cancelled', 'no_show'))
);

-- 6. TOKEN PAYOUTS (T+1 Escrow & Cashfree Easy Split Ledger)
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

-- 7. STUDIO INVOICES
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
  gst_percentage DOUBLE PRECISION NOT NULL DEFAULT 18.0,
  gst_amount INTEGER NOT NULL DEFAULT 0,
  total_amount INTEGER NOT NULL,
  advance_paid INTEGER NOT NULL DEFAULT 0,
  balance_due INTEGER NOT NULL DEFAULT 0,
  payment_status TEXT NOT NULL CHECK (payment_status IN ('pending', 'partial', 'paid')),
  loyalty_points_awarded INTEGER NOT NULL DEFAULT 0,
  issued_at TEXT NOT NULL,
  paid_at TEXT,
  tds_rate DOUBLE PRECISION NOT NULL DEFAULT 0.0,
  tds_amount INTEGER NOT NULL DEFAULT 0,
  tds_pan TEXT,
  paid_net_of_tds INTEGER NOT NULL DEFAULT 0,
  is_bill_of_supply INTEGER NOT NULL DEFAULT 0
);

-- 8. LOYALTY LEDGER
CREATE TABLE IF NOT EXISTS loyalty_ledger (
  id SERIAL PRIMARY KEY,
  creator_phone TEXT NOT NULL,
  studio_id TEXT,
  studio_name TEXT NOT NULL,
  transaction_type TEXT NOT NULL CHECK (transaction_type IN ('earned', 'redeemed')),
  points INTEGER NOT NULL,
  description TEXT NOT NULL,
  reference_code TEXT NOT NULL,
  created_at TEXT NOT NULL
);

-- 9. STUDIO REMINDERS & FOLLOW-UP TASKS
CREATE TABLE IF NOT EXISTS studio_tasks (
  id SERIAL PRIMARY KEY,
  studio_id TEXT NOT NULL,
  title TEXT NOT NULL,
  category TEXT NOT NULL,
  due_label TEXT NOT NULL,
  client_name TEXT,
  client_phone TEXT,
  is_done INTEGER NOT NULL DEFAULT 0
);

-- 10. STUDIO REVIEWS (Verified Creator Star Ratings)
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

-- 11. PAYMENT ORDERS (Cashfree PG Orders & Idempotent Fulfillment)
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

-- 12. PAYMENT EVENTS (Idempotent Cashfree Webhook Log)
CREATE TABLE IF NOT EXISTS payment_events (
  payment_id TEXT PRIMARY KEY,
  event_type TEXT NOT NULL,
  booking_id TEXT,
  amount INTEGER,
  payload TEXT,
  created_at TEXT NOT NULL
);

-- 12. PAYOUTS (Post-Session Cashfree Easy Split Ledger)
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

-- 13. DELIVERABLES (Dedicated Vault with Optional Supabase RLS)
CREATE TABLE IF NOT EXISTS deliverables (
  id TEXT PRIMARY KEY,
  booking_id TEXT NOT NULL REFERENCES bookings(id) ON DELETE CASCADE,
  delivery_mode TEXT NOT NULL DEFAULT 'cloud_link',
  preview_url TEXT,
  master_url TEXT,
  handoff_voucher TEXT,
  is_unlocked INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 14. BOOKING PAYMENTS LEDGER (Authoritative Paise-Level Transaction History)
CREATE TABLE IF NOT EXISTS booking_payments (
  id TEXT PRIMARY KEY,
  booking_id TEXT NOT NULL REFERENCES bookings(id) ON DELETE CASCADE,
  amount_paise INTEGER NOT NULL,
  payment_method TEXT NOT NULL CHECK (payment_method IN ('cash', 'upi', 'bank_transfer', 'cashfree', 'credit', 'complimentary')),
  transaction_reference TEXT NOT NULL DEFAULT '',
  recorded_by TEXT NOT NULL DEFAULT '',
  payment_source TEXT NOT NULL CHECK (payment_source IN ('direct_advance', 'offline_record', 'cashfree', 'legacy_backfill')),
  idempotency_key TEXT UNIQUE,
  created_at TEXT NOT NULL
);

-- 15. PAYMENT REMINDERS LOG
CREATE TABLE IF NOT EXISTS payment_reminders (
  id TEXT PRIMARY KEY,
  booking_id TEXT NOT NULL REFERENCES bookings(id) ON DELETE CASCADE,
  studio_id TEXT NOT NULL,
  channel TEXT NOT NULL DEFAULT 'whatsapp',
  sent_by TEXT NOT NULL DEFAULT '',
  sent_at TEXT NOT NULL
);

-- 16. STUDIO CUSTOMERS DIRECTORY (Private CRM & Credit Terms per Studio)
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

-- 17. STUDIO QUOTATIONS & ESTIMATES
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

-- 18. SUPPORT TICKETS (Disputes, Refunds, Onboarding, Bugs)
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

-- 19. SUBSCRIPTION INVOICES (Evolution Entertainment SaaS Billing)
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

-- Supabase-only Row-Level Security Policies (skipped automatically on plain PostgreSQL without auth.uid())
DO $$ BEGIN
  IF EXISTS (
    SELECT 1 FROM pg_proc p
    JOIN pg_namespace n ON n.oid = p.pronamespace
    WHERE n.nspname = 'auth' AND p.proname = 'uid'
  ) THEN
    ALTER TABLE bookings ENABLE ROW LEVEL SECURITY;
    ALTER TABLE deliverables ENABLE ROW LEVEL SECURITY;

    IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE policyname = 'admin_all_bookings') THEN
      CREATE POLICY admin_all_bookings ON bookings
        FOR ALL
        USING (EXISTS (SELECT 1 FROM profiles WHERE id = auth.uid()::text AND role = 'admin'));
    END IF;

    IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE policyname = 'studio_owner_bookings') THEN
      CREATE POLICY studio_owner_bookings ON bookings
        FOR ALL
        USING (EXISTS (SELECT 1 FROM studios WHERE studios.id = bookings.studio_id AND studios.owner_id = auth.uid()::text));
    END IF;

    IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE policyname = 'creator_view_own_bookings') THEN
      CREATE POLICY creator_view_own_bookings ON bookings
        FOR SELECT
        USING (creator_phone = (SELECT phone FROM profiles WHERE id = auth.uid()::text));
    END IF;

    IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE policyname = 'deliverables_creator_access') THEN
      CREATE POLICY deliverables_creator_access ON deliverables
        FOR SELECT
        USING (
          EXISTS (
            SELECT 1 FROM bookings b
            JOIN profiles p ON p.phone = b.creator_phone
            WHERE b.id = deliverables.booking_id
              AND p.id = auth.uid()::text
              AND b.status = 'completed'
          )
          OR EXISTS (
            SELECT 1 FROM bookings b
            JOIN studios s ON s.id = b.studio_id
            WHERE b.id = deliverables.booking_id
              AND s.owner_id = auth.uid()::text
          )
          OR EXISTS (
            SELECT 1 FROM profiles WHERE id = auth.uid()::text AND role = 'admin'
          )
        );
    END IF;
  END IF;
END $$;
