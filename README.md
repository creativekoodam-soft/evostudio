# Evostudio — Cinema Studio Marketplace + Management PWA

A focused, **Tamil Nadu-first** platform to help creators discover and book post-production studios (Dubbing, Dolby Atmos Mixing, DI/Color Grading, Editing, SFX/Foley, Preview Theatres) while giving studio owners lightweight daily software to manage their **Cinema-Style Slot Grid**, **Bookings**, **GST/Studio Invoices**, and **Platform-Wide Creator Loyalty (Model 1: Perk Pass)**.

---

## 🚀 Instant Local Launch (Zero External Setup Needed)

Evostudio includes a zero-dependency local backend (`server.py` + SQLite `evostudio.db`) alongside the cloud PostgreSQL schema (`supabase/schema.sql`), so you can run and test the entire app immediately on your Mac:

```bash
cd /Users/creativekoodam/Gemapp/evostudio
python3 server.py
```

Then open **[http://127.0.0.1:4173](http://127.0.0.1:4173)** in your browser (or install it as a PWA from Chrome/Safari/Edge).

To run the automated end-to-end verification suite at any time:

```bash
python3 test_evostudio.py
```

---

## ✨ Core Features Implemented

1. **Creator Marketplace (Chennai / Tamil Nadu Hubs)**
   - Search & filter by **Locality** (*Kodambakkam, Vadapalani, Saligramam, Alwarpet*), **Service Type** (*Dubbing, Dolby Atmos Mixing, DI / Color Grading, Editing, SFX / Foley, Preview Theatre*), and **Budget Band**.
   - Automatic **Tamil Cinema Call-Sheet Pricing**: Selecting 4+ slots automatically applies the **4-Hr Call Sheet Rate**; selecting 8+ slots applies the **8-Hr Full Shift Rate**.
   - Direct **1-Tap WhatsApp**, phone call, and instant slot hold actions with **0% booking commission**.

2. **Cinema-Style Visual Slot Grid ("Default-Open" Rule)**
   - Every room displays a 12-hour daily slot grid (**9:00 AM – 9:00 PM**).
   - **Default-Open**: Every slot shows as **Green (Available)** unless the studio owner blocks it from the Studio SaaS dashboard or confirms/holds a creator booking.
   - **Studio 1-Tap Slot Blocker**: In the **Studio Owner SaaS** tab, studio managers can tap any Green slot to block it immediately for walk-in/offline clients, or tap any Blocked slot to re-open it to the public.

3. **Studio-Owner SaaS & Built-In GST / Studio Invoicing**
   - Switch between any studio in the **Studio Owner SaaS** view to manage incoming slot hold requests, confirm or release slots, and track follow-up tasks.
   - **1-Tap Invoice Generator**: Auto-fill invoices from any confirmed booking (or create custom walk-in bills) with Subtotal, Partner Perk Discounts, 18% GST / Non-GST toggle, Advance Paid, and Balance Due.
   - Includes a **Printable / Save-as-PDF Tax Invoice modal** and **1-Tap WhatsApp Invoice Share**.

4. **Platform-Wide Creator Loyalty Wallet (Model 1: Perk Pass)**
   - The moment any studio clicks **"Mark Paid & Credit EvoPoints"** on an invoice, the creator's wallet automatically earns platform-wide **EvoPoints** (20 points per ₹1,000 billed).
   - Creators can redeem their **EvoPoints** across **any participating studio on Evostudio** for standardized perks:
     - **200 Pts**: `+1 Bonus Buffer Hour`
     - **350 Pts**: `10% Partner Studio Discount (up to ₹1,000)`
     - **500 Pts**: `Zero-Advance Priority Slot Hold`

---

## 📁 Project Structure

- `public/index.html` — Mobile-first PWA interface (Creator Marketplace, Studio Owner SaaS, and EvoPoints Loyalty views)
- `public/admin.html` — Founder Admin Console (5-tab SaaS analytics, bank payout settlements, studio supply, and pricing rules)
- `public/styles.css` — BookMyShow-inspired light-theme cinema post-production design system + print stylesheet for PDF invoices
- `public/app.js` — Interactive client state (`evostudio_state_v9`), authentication, slot grid controller, Check-In PIN verification, editable final bill, and 3-method deliverable engine
- `public/seed_state.js` — Seed state for Chennai studios, rooms, bookings, invoices, and loyalty ledger
- `public/manifest.json` & `public/sw.js` — Installable Progressive Web App manifest and offline service worker
- `server.py` — Local REST API & SQLite engine (`evostudio.db`)
- `supabase/schema.sql` — Production PostgreSQL / Supabase schema for cloud deployment
- `Evostudio_Project_Specification.pdf` & `Evostudio_V2_Production_Architecture.pdf` — Detailed specification and V2 production architecture docs
- `test_evostudio.py` — End-to-end automated test suite

---

## 🔑 Generated Login Credentials (`Mobile Number` + `4-Digit PIN`)

### Creator Accounts
| Creator Name | Production Banner | Tier & Points | Mobile Number | 4-Digit PIN |
| :--- | :--- | :--- | :--- | :--- |
| **Karthik Subbaraj** | Madras Frame Works | Gold (`620★`) | `98401 22334` | `2334` |
| **Ananya Ramesh** | Nila Creations | Silver (`340★`) | `98409 77881` | `7881` |
| **Lokesh Kanagaraj** | G Squad Pictures | Platinum (`1,180★`) | `98405 66778` | `6778` |

### Studio Partner Accounts
| Studio Facility Name | Locality | SaaS Tier | Mobile Number | 4-Digit PIN |
| :--- | :--- | :--- | :--- | :--- |
| **Kodambakkam Atmos & Dubbing Lab** | Kodambakkam | **Pro Plan** (`₹999/mo`) | `98400 11001` | `1001` |
| **Vadapalani Chroma DI & Color House** | Vadapalani | **Pro Plan** (`₹999/mo`) | `98400 22002` | `2002` |
| **Saligramam Indie Edit & Vocal Hub** | Saligramam | **Pro Plan** (`₹999/mo`) | `98400 33003` | `3303` |
| **Alwarpet Sonic Canvas & Preview Lounge** | Alwarpet | **Free Plan** (`1-hr/day, 10/mo`) | `98400 44004` | `4404` |

### Studio Arrival 4-Digit Check-In PINs
| Booking Code | Project Title | Studio Partner | Arrival Check-In PIN |
| :--- | :--- | :--- | :--- |
| **`#EVO-2026-801`** | Feature Film 'Kadaloram' — Theatrical Trailer Atmos Mix | Kodambakkam Atmos & Dubbing Lab | **`7492`** |
| **`#EVO-2026-809`** | OTT Anthology 'Madras Nights' Ep 3 Dubbing | Kodambakkam Atmos & Dubbing Lab | **`3815`** |
| **`#EVO-2026-794`** | 'Veyil' Indie Music Video — 4K HDR Grade | Vadapalani Chroma DI & Color House | **`6204`** |
| **New Bookings** | Created via Multi-Studio Cart Checkout | Selected Studio Partner | **`5190`** |

