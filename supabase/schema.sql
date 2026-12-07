-- ============================================================================
-- EVOSTUDIO: Cinema Studio Marketplace + Management PWA (Tamil Nadu-First)
-- Complete PostgreSQL / Supabase Schema + Overlap-Proof Constraints + RLS
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS btree_gist;

-- 1. PROFILES (Creators, Studio Owners, Platform Admins)
CREATE TABLE IF NOT EXISTS profiles (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  role TEXT NOT NULL CHECK (role IN ('creator', 'studio_owner', 'admin')),
  full_name TEXT NOT NULL,
  phone TEXT NOT NULL UNIQUE,
  email TEXT,
  company_or_channel TEXT,
  city TEXT DEFAULT 'Chennai',
  loyalty_points INTEGER NOT NULL DEFAULT 0,
  loyalty_tier TEXT NOT NULL DEFAULT 'Silver' CHECK (loyalty_tier IN ('Silver', 'Gold', 'Platinum')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 1B. APP USERS (Mobile + PIN Auth Sessions)
CREATE TABLE IF NOT EXISTS users (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  name TEXT NOT NULL,
  phone TEXT NOT NULL UNIQUE,
  pin_hash TEXT NOT NULL,
  role TEXT NOT NULL CHECK (role IN ('creator', 'studio', 'admin')),
  studio_id UUID,
  staff_role TEXT,
  banner_or_company TEXT,
  tier TEXT NOT NULL DEFAULT 'Silver',
  points INTEGER NOT NULL DEFAULT 0,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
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
  saved_studios_json JSONB NOT NULL DEFAULT '[]'::jsonb,
  projects_json JSONB NOT NULL DEFAULT '[]'::jsonb,
  loyalty_points INTEGER NOT NULL DEFAULT 620,
  loyalty_tier TEXT NOT NULL DEFAULT 'Gold'
);

-- 2. STUDIOS (Directory Listings + SaaS Subscription Status)
CREATE TABLE IF NOT EXISTS studios (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  owner_id UUID REFERENCES profiles(id) ON DELETE SET NULL,
  name TEXT NOT NULL,
  slug TEXT NOT NULL UNIQUE,
  city TEXT NOT NULL DEFAULT 'Chennai',
  locality TEXT NOT NULL, -- e.g., Vadapalani, Saligramam, Kodambakkam, Alwarpet, T. Nagar
  address TEXT NOT NULL,
  tagline TEXT,
  description TEXT,
  cover_photo TEXT NOT NULL DEFAULT '',
  gallery_json JSONB NOT NULL DEFAULT '[]'::jsonb,
  services TEXT[] NOT NULL DEFAULT '{}', -- e.g., {'Dubbing', 'Dolby Atmos Mixing', 'DI / Color Grading', 'Editing', 'SFX / Foley', 'Preview Theatre'}
  languages TEXT[] NOT NULL DEFAULT '{Tamil, English}',
  equipment_highlights TEXT[] NOT NULL DEFAULT '{}',
  portfolio_links TEXT[] NOT NULL DEFAULT '{}',
  budget_band TEXT NOT NULL CHECK (budget_band IN ('Indie Friendly (₹)', 'Mid-Tier Pro (₹₹)', 'Premier Feature (₹₹₹)')),
  whatsapp_number TEXT NOT NULL,
  contact_phone TEXT NOT NULL,
  gst_registered BOOLEAN NOT NULL DEFAULT TRUE,
  gstin TEXT,
  bank_account_label TEXT NOT NULL DEFAULT 'HDFC Bank Chennai •••• 5501 (IFSC: HDFC0001204)',
  is_claimed BOOLEAN NOT NULL DEFAULT FALSE,
  is_verified BOOLEAN NOT NULL DEFAULT FALSE,
  loyalty_partner BOOLEAN NOT NULL DEFAULT TRUE, -- Opted into Model 1 Platform Perk Pass
  subscription_tier TEXT NOT NULL DEFAULT 'free' CHECK (subscription_tier IN ('free', 'pro_saas', 'enterprise')),
  rating NUMERIC(3,2) NOT NULL DEFAULT 4.80,
  review_count INTEGER NOT NULL DEFAULT 12,
  open_hour INTEGER NOT NULL DEFAULT 9,  -- 09:00 AM default
  close_hour INTEGER NOT NULL DEFAULT 22, -- 10:00 PM default
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 3. STUDIO ROOMS / SUITES (Each has its own Cinema-Style Slot Grid & Shift Pricing)
CREATE TABLE IF NOT EXISTS studio_rooms (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  studio_id UUID NOT NULL REFERENCES studios(id) ON DELETE CASCADE,
  name TEXT NOT NULL, -- e.g., "Atmos Mix Stage A", "DaVinci Resolve DI Suite 1", "Vocal/Dubbing Booth B"
  category TEXT NOT NULL, -- Dubbing, Mixing, DI / Color, Edit Suite, Preview Theatre
  capacity INTEGER NOT NULL DEFAULT 4,
  hourly_rate INTEGER NOT NULL,       -- in INR (₹)
  half_day_rate INTEGER NOT NULL,     -- 4-hour Call Sheet rate in INR (₹)
  full_day_rate INTEGER NOT NULL,     -- 8-hour Shift rate in INR (₹)
  overnight_rate INTEGER NOT NULL DEFAULT 0, -- 8-hour Overnight Shift (21:00-05:00) rate in INR (₹)
  photo_url TEXT NOT NULL DEFAULT '',
  specs TEXT[] NOT NULL DEFAULT '{}', -- e.g., {'Neumann U87', 'Pro Tools HDX', 'Genelec 5.1'}
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 3B. STUDIO ENGINEERS (Separate Resource Scheduling & Specialty Allocation)
CREATE TABLE IF NOT EXISTS engineers (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  studio_id UUID NOT NULL REFERENCES studios(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  specialty TEXT NOT NULL, -- e.g., 'Dolby Atmos Lead & Re-Recording Mixer', 'Senior DI Colorist'
  hourly_or_shift_rate INTEGER NOT NULL DEFAULT 500,
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 4. ROOM SLOTS & BOOKINGS (Cinema-Ticket Style: Default = Available unless present here as 'booked', 'blocked', or 'hold')
CREATE TABLE IF NOT EXISTS room_slots (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  studio_id UUID NOT NULL REFERENCES studios(id) ON DELETE CASCADE,
  room_id UUID NOT NULL REFERENCES studio_rooms(id) ON DELETE CASCADE,
  slot_date DATE NOT NULL,
  slot_hour INTEGER NOT NULL CHECK (slot_hour >= 0 AND slot_hour <= 23), -- e.g., 9 = 09:00-10:00, 21 = 21:00-22:00, 0 = 00:00-01:00
  status TEXT NOT NULL CHECK (status IN ('hold', 'booked', 'blocked')),
  booking_id UUID,
  blocked_reason TEXT, -- e.g., "Walk-in client", "Maintenance", "Offline Kollywood Feature lock"
  updated_by TEXT NOT NULL DEFAULT 'studio',
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE(room_id, slot_date, slot_hour)
);

-- 5. BOOKINGS & ENQUIRIES (Links Creators, Studios, Rooms, Shifts, and Assigned Engineers)
CREATE TABLE IF NOT EXISTS bookings (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  booking_code TEXT NOT NULL UNIQUE, -- e.g., EVO-2026-841
  order_group_id TEXT,
  studio_id UUID NOT NULL REFERENCES studios(id) ON DELETE CASCADE,
  room_id UUID NOT NULL REFERENCES studio_rooms(id) ON DELETE CASCADE,
  engineer_id UUID REFERENCES engineers(id) ON DELETE SET NULL,
  creator_name TEXT NOT NULL,
  creator_phone TEXT NOT NULL,
  creator_project TEXT NOT NULL, -- e.g., "Indie Feature 'Kadaloram'", "Brand Commercial"
  booking_date DATE NOT NULL,
  slot_hours INTEGER[] NOT NULL, -- e.g., '{10, 11, 12, 13}' or overnight '{21, 22, 23, 0, 1, 2, 3, 4}'
  booking_mode TEXT NOT NULL DEFAULT 'hourly' CHECK (booking_mode IN ('hourly', 'shift')),
  shift_name TEXT, -- e.g., 'Morning Shift (09:00-13:00)', 'Overnight DI / Atmos Shift (21:00-05:00)'
  booking_type TEXT NOT NULL DEFAULT 'hourly' CHECK (booking_type IN ('hourly', 'half_day', 'full_day', 'overnight')),
  slot_range TSTZRANGE NOT NULL, -- Exact start & end timestamp for overlap-proof gist exclusion
  status TEXT NOT NULL DEFAULT 'requested' CHECK (status IN ('requested', 'confirmed', 'completed', 'cancelled', 'no_show')),
  loyalty_perk_id TEXT,
  loyalty_perk_label TEXT,
  loyalty_perk_applied TEXT,
  loyalty_points_redeemed INTEGER NOT NULL DEFAULT 0,
  subtotal_amount INTEGER NOT NULL DEFAULT 0,
  discount_amount INTEGER NOT NULL DEFAULT 0,
  estimated_amount INTEGER NOT NULL DEFAULT 0,
  token_amount INTEGER NOT NULL DEFAULT 0,
  token_payment_status TEXT NOT NULL DEFAULT 'paid_escrow',
  payout_status TEXT NOT NULL DEFAULT 'scheduled_t1' CHECK (payout_status IN ('scheduled_t1', 'settled_to_studio', 'forfeited_to_studio')),
  payout_date TEXT,
  advance_paid INTEGER NOT NULL DEFAULT 0,
  tds_rate NUMERIC(5,4) NOT NULL DEFAULT 0.0000,
  tds_amount INTEGER NOT NULL DEFAULT 0,
  tds_pan TEXT,
  paid_net_of_tds BOOLEAN NOT NULL DEFAULT FALSE,
  check_in_pin TEXT,
  checked_in BOOLEAN NOT NULL DEFAULT FALSE,
  delivery_mode TEXT NOT NULL DEFAULT 'cloud_link',
  delivery_file_label TEXT,
  preview_url TEXT,
  master_url TEXT,
  handoff_voucher TEXT,
  overtime_notes TEXT,
  final_bill_approved BOOLEAN NOT NULL DEFAULT FALSE,
  evotrap_locked BOOLEAN NOT NULL DEFAULT FALSE,
  evotrap_file_count INTEGER NOT NULL DEFAULT 0,
  evotrap_recovery_json JSONB,
  notes TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

  -- OVERLAP-PROOF POSTGRESQL CONSTRAINTS (via btree_gist extension)
  -- 1. Room cannot be double-booked for overlapping time ranges
  CONSTRAINT no_overlapping_room_bookings EXCLUDE USING gist (
    room_id WITH =,
    slot_range WITH &&
  ) WHERE (status NOT IN ('cancelled', 'no_show')),

  -- 2. Engineer cannot be double-booked across two different rooms/sessions at the same time
  CONSTRAINT no_overlapping_engineer_bookings EXCLUDE USING gist (
    engineer_id WITH =,
    slot_range WITH &&
  ) WHERE (engineer_id IS NOT NULL AND status NOT IN ('cancelled', 'no_show'))
);

-- 6. STUDIO INVOICES (Generated by Studio -> Credits Loyalty Points to Creator when marked 'paid')
CREATE TABLE IF NOT EXISTS invoices (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  invoice_number TEXT NOT NULL UNIQUE, -- e.g., INV-EVO-1042
  booking_id UUID REFERENCES bookings(id) ON DELETE SET NULL,
  studio_id UUID NOT NULL REFERENCES studios(id) ON DELETE CASCADE,
  studio_name TEXT,
  studio_gstin TEXT,
  client_name TEXT NOT NULL,
  client_phone TEXT NOT NULL,
  project_title TEXT NOT NULL,
  room_name TEXT NOT NULL,
  hours_or_shifts TEXT NOT NULL,
  subtotal INTEGER NOT NULL,
  discount_amount INTEGER NOT NULL DEFAULT 0,
  gst_percentage NUMERIC(5,2) NOT NULL DEFAULT 18.00,
  gst_amount INTEGER NOT NULL DEFAULT 0,
  total_amount INTEGER NOT NULL,
  advance_paid INTEGER NOT NULL DEFAULT 0,
  balance_due INTEGER NOT NULL DEFAULT 0,
  payment_status TEXT NOT NULL DEFAULT 'pending' CHECK (payment_status IN ('pending', 'partial', 'paid')),
  tds_rate NUMERIC(5,4) NOT NULL DEFAULT 0.0000,
  tds_amount INTEGER NOT NULL DEFAULT 0,
  tds_pan TEXT,
  paid_net_of_tds BOOLEAN NOT NULL DEFAULT FALSE,
  is_bill_of_supply BOOLEAN NOT NULL DEFAULT FALSE,
  loyalty_points_awarded INTEGER NOT NULL DEFAULT 0,
  issued_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  paid_at TIMESTAMPTZ
);

-- 7. LOYALTY LEDGER (Platform-Wide Earn & Redeem History — Model 1 Perk Pass)
CREATE TABLE IF NOT EXISTS loyalty_ledger (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  creator_phone TEXT NOT NULL,
  studio_id UUID REFERENCES studios(id) ON DELETE SET NULL,
  studio_name TEXT NOT NULL,
  transaction_type TEXT NOT NULL CHECK (transaction_type IN ('earned', 'redeemed')),
  points INTEGER NOT NULL,
  description TEXT NOT NULL,
  reference_code TEXT, -- Invoice number or Booking code
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 8. STUDIO REMINDERS & FOLLOW-UP TASKS (Studio Operating Loop)
CREATE TABLE IF NOT EXISTS studio_tasks (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  studio_id UUID NOT NULL REFERENCES studios(id) ON DELETE CASCADE,
  title TEXT NOT NULL,
  category TEXT NOT NULL CHECK (category IN ('follow_up', 'payment_due', 'room_prep', 'client_call')),
  due_label TEXT NOT NULL,
  client_name TEXT,
  client_phone TEXT,
  is_done BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 8B. STUDIO REVIEWS (Verified Creator Star Ratings)
CREATE TABLE IF NOT EXISTS studio_reviews (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  studio_id UUID NOT NULL REFERENCES studios(id) ON DELETE CASCADE,
  booking_id UUID REFERENCES bookings(id) ON DELETE SET NULL,
  creator_name TEXT NOT NULL,
  creator_role TEXT NOT NULL DEFAULT 'Filmmaker & Creator',
  project_title TEXT NOT NULL,
  rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
  comment TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 8C. TOKEN PAYOUTS (T+1 Escrow & Razorpay Route Settlement Ledger)
CREATE TABLE IF NOT EXISTS token_payouts (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  booking_id UUID NOT NULL REFERENCES bookings(id) ON DELETE CASCADE,
  booking_code TEXT NOT NULL,
  studio_id UUID NOT NULL REFERENCES studios(id) ON DELETE CASCADE,
  studio_name TEXT NOT NULL,
  bank_account_label TEXT NOT NULL,
  creator_name TEXT NOT NULL,
  session_total INTEGER NOT NULL,
  token_amount INTEGER NOT NULL,
  payment_ref TEXT NOT NULL,
  scheduled_for TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('scheduled_t1', 'settled_to_studio')),
  settled_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  route_transfer_id TEXT,
  easy_split_transfer_id TEXT,
  cashfree_vendor_id TEXT,
  studio_payout_amount INTEGER,
  platform_fee_amount INTEGER
);

-- 8D. PAYOUTS (90% Post-Session Balance Settlement Ledger)
CREATE TABLE IF NOT EXISTS payouts (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  booking_id UUID NOT NULL REFERENCES bookings(id) ON DELETE CASCADE,
  booking_code TEXT,
  studio_id UUID NOT NULL REFERENCES studios(id) ON DELETE CASCADE,
  studio_name TEXT,
  amount INTEGER NOT NULL,
  route_transfer_id TEXT,
  easy_split_transfer_id TEXT,
  cashfree_vendor_id TEXT,
  studio_payout_amount INTEGER,
  platform_fee_amount INTEGER,
  status TEXT NOT NULL DEFAULT 'settled',
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 8E. PAYMENT EVENTS (Idempotent Razorpay Webhook Log)
CREATE TABLE IF NOT EXISTS payment_events (
  payment_id TEXT PRIMARY KEY,
  event_type TEXT NOT NULL,
  booking_id TEXT,
  amount INTEGER,
  payload JSONB,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================================
-- 9. ROW-LEVEL SECURITY (RLS) & DELIVERABLES PROTECTION
-- ============================================================================

ALTER TABLE bookings ENABLE ROW LEVEL SECURITY;

-- Policy 1: Admin has full access to all bookings
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE policyname = 'admin_all_bookings') THEN
    CREATE POLICY admin_all_bookings ON bookings
      FOR ALL
      USING (EXISTS (SELECT 1 FROM profiles WHERE id = auth.uid() AND role = 'admin'));
  END IF;
END $$;

-- Policy 2: Studio owner has full access to their own studio's bookings
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE policyname = 'studio_owner_bookings') THEN
    CREATE POLICY studio_owner_bookings ON bookings
      FOR ALL
      USING (EXISTS (SELECT 1 FROM studios WHERE studios.id = bookings.studio_id AND studios.owner_id = auth.uid()));
  END IF;
END $$;

-- Policy 3: Creators can view their own bookings
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE policyname = 'creator_view_own_bookings') THEN
    CREATE POLICY creator_view_own_bookings ON bookings
      FOR SELECT
      USING (creator_phone = (SELECT phone FROM profiles WHERE id = auth.uid()));
  END IF;
END $$;

-- 10. DELIVERABLES (Dedicated Vault with Strict RLS)
CREATE TABLE IF NOT EXISTS deliverables (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  booking_id UUID NOT NULL REFERENCES bookings(id) ON DELETE CASCADE,
  delivery_mode TEXT NOT NULL DEFAULT 'cloud_link',
  preview_url TEXT,
  master_url TEXT,
  handoff_voucher TEXT,
  is_unlocked BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE deliverables ENABLE ROW LEVEL SECURITY;

-- RLS Policy: Deliverables (master_url & handoff_voucher) are strictly readable by Creators
-- ONLY when the linked booking status is 'completed' (final bill settled / verified).
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE policyname = 'deliverables_creator_access') THEN
    CREATE POLICY deliverables_creator_access ON deliverables
      FOR SELECT
      USING (
        EXISTS (
          SELECT 1 FROM bookings b
          JOIN profiles p ON p.phone = b.creator_phone
          WHERE b.id = deliverables.booking_id
            AND p.id = auth.uid()
            AND b.status = 'completed'
        )
        OR EXISTS (
          SELECT 1 FROM bookings b
          JOIN studios s ON s.id = b.studio_id
          WHERE b.id = deliverables.booking_id
            AND s.owner_id = auth.uid()
        )
        OR EXISTS (
          SELECT 1 FROM profiles WHERE id = auth.uid() AND role = 'admin'
        )
      );
  END IF;
END $$;
