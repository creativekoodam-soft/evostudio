# EVOSTUDIO — PROJECT ARCHITECTURE & PRODUCT SPECIFICATION

**Cinema Post-Production Marketplace, Studio SaaS OS & 3-Method Output Delivery System (Chennai / Tamil Nadu)**

*Prepared: November 2026 | Target Market: Chennai & Tamil Nadu Post-Production Ecosystem | App Type: Progressive Web App (PWA) + Python Backend*

---

## 1. EXECUTIVE SUMMARY & PROBLEM STATEMENT

Evostudio is a two-sided cinema post-production marketplace and Studio Partner Operating System (SaaS) built for the Tamil Nadu film, OTT, indie music video, and digital creator ecosystem (centered around Chennai hubs: Kodambakkam, Vadapalani, Saligramam, and Alwarpet).

Core Industry Problems Solved by Evostudio:

- 1. Opaque Availability & Manual Call-Sheet Friction: Filmmakers currently call 5-10 dubbing, Dolby Atmos, and DI color grading studios via phone/WhatsApp just to check if a 2-hour or 4-hour slot is open.
- 2. Last-Minute Cancellations & Uncompensated Idle Engineers: Studios hold acoustic stages and sound engineers on verbal promises, losing revenue when a client cancels or no-shows at the last minute.
- 3. The Cinema 'Pay Later at Delivery' Trap: In post-production workflows, clients routinely point to urgent festival, censor, or OTT submission deadlines to collect the final output (via cloud link, WhatsApp, or physical SSD) while promising to pay the remaining 90% balance 'in 2 days' — leading to severe bad debt for studios.
- 4. Fragmented Multi-Studio Scheduling: A single project requires booking Dubbing at Studio A, DI Color Grading at Studio B, and Dolby Atmos Mixing at Studio C, with no unified cart, invoice ledger, or loyalty reward system.
## 2. CORE VALUE PROPOSITION & BUSINESS MODEL

Evostudio combines a BookMyShow-style visual slot discovery marketplace for Creators with a vertical SaaS Operating System for Studio Owners:

- 10% Confirmation Token at Booking (T+1 Bank Settlement): Creators lock green showtime slots across one or more studios by paying a 10% token advance. Evostudio schedules automatic T+1 (Next Morning 10:00 AM) NEFT/IMPS bank payouts to the studio. If a client fails to show up, the studio marks 'No-Show', retains the 10% token, and re-opens the slot.
- 90% In-App Completion Settlement & Instant Output Release: No 48-hour credit is given. When session work wraps, the creator pays the remaining 90% balance in-app via UPI. The moment the 90% payment succeeds, Evostudio automatically releases the master deliverable, issues a paid GST invoice, credits EvoClub loyalty points, and prompts a 1-5 Star studio review.
- Two-Tier Studio SaaS Model (Free Tier vs. Rs. 999/mo Pro Tier):
  - Free Plan (Rs. 0/month): Studio gets a dedicated shareable showcase URL (evostudio.in/s/<slug>) and live slot grid, capped at 1 online 1-hour booking per day (auto-resets at 12:00 AM midnight) and 10 bookings per month. Manual slot blocking, confirm/no-show controls, and GST invoicing are locked.
  - Pro SaaS Plan (Rs. 999/month): Unlocks unlimited multi-hour/full-day call sheets, 7-day multi-date manual slot blocking for walk-in clients, booking confirm/no-show controls, GST PDF invoicing, and 3-Method Output Delivery tools.
- Zero Plan Exposure Rule (Crucial UX Policy): Creators/clients NEVER see whether a studio is on the Free Tier or Pro Tier. If a Free Tier studio reaches its 1-booking daily cap, creators only see a neutral 'All Online Slots Filled Today' banner with a 1-tap 'Book Tomorrow' button. Quota counters and upgrade prompts appear exclusively inside the Studio Partner OS and Founder Admin Console.
## 3. THE 3-METHOD STUDIO OUTPUT DELIVERY SYSTEM (ZERO SOFTWARE INSTALL)

Because cinema deliverables range from 2 GB audio stems to 350 GB+ 4K ProRes 4444 folders, a single cloud-upload box does not fit real post-production workflows. Evostudio introduces a 3-Method Output Delivery System that requires ZERO desktop software installation for studios:

- Method 1 — Cloud Master Link (Google Drive / Frame.io / WeTransfer):
  - Best for: 500 MB to 25 GB mixes, trailers, and color grades already uploaded to cloud storage.
  - Workflow: The studio pastes a free Watermarked Preview Link plus the unwatermarked Master Download Link into Evostudio. The client can watch the preview anytime, while the Master Link button stays hidden until the 90% balance is paid in-app.
- Method 2 — WhatsApp / Drive Package + 8-Digit Studio Voucher (Browser Package):
  - Best for: 1 GB to 15 GB WAV stems or MP4 masters sent directly over WhatsApp or Google Drive so the client can pre-download large files before their deadline.
  - Workflow: The studio sends the packaged deliverable to the client right away so download time is not wasted, paired with an 8-digit release voucher (e.g., EVO-4920). The code remains masked (EVO-****) on the client's screen until they complete the 90% payment in-app.
- Method 3 — Physical Hard Disk (SSD / HDD) + 8-Digit Studio Voucher:
  - Best for: 50 GB to 500 GB+ 4K/8K ProRes, RAW, or Dolby Atmos DCP folders copied onto the client's physical Samsung T7 SSD or Seagate HDD at the studio.
  - Workflow: Before copying the master folder onto the client's physical drive, the studio engineer compresses/archives it with an 8-digit code (e.g., EVO-7741) using built-in macOS/Windows archive tools and hands the physical SSD back immediately. The client takes their drive home and pays the 90% balance in-app to reveal the 8-digit code on screen and via WhatsApp.
## 4. THREE-ROLE PRODUCT WORKFLOW & FEATURE MATRIX

### 4.1 Creator / Filmmaker Workspace (Consumer App)

- BookMyShow-Inspired Light Theme UI: Clean white/emerald/slate visual hierarchy, horizontal service category pills (Dubbing, Dolby Atmos, DI & Color, Editing, SFX & Foley, Preview Theatre), Promoted/Verified Studio Poster Carousel, and 'Browse by Studio Hub' quick cycler.
- Interactive Showtime Slot Matrix & Smart Shift Pricing: 7-day horizontal calendar strip + date picker; 9:00 AM to 8:00 PM hourly grid (Green = Open, Amber = Token Hold, Grey = Booked/Blocked). Automatically applies 4-Hr Call Sheet and 8-Hr Full Shift bundle rates when 4+ or 8+ hours are selected.
- Multi-Studio Session Cart: Creators can combine slots from multiple studios (e.g., ADR at Kodambakkam + DI Grade at Vadapalani) in a single checkout, apply cross-studio EvoClub Perk Passes, and pay a combined 10% token.
- My Bookings, 90% Balance Pay & 3-Method Delivery Test Lab: Dedicated view showing all bookings, 1-click 90% UPI balance settlement, interactive 3-Method Delivery Simulator, printable GST tax invoices, and 1-5 Star studio rating submission.
- EvoClub Loyalty Wallet & Creator Profile: Tracks Silver/Gold/Platinum tier status, points ledger (+2 pts per Rs. 100 settled), redeemable Perk Passes (+1 Bonus Buffer Hour, 10% Partner Discount, Priority Multi-Suite Hold), active film slate budget bars, and saved studios.
### 4.2 Studio Partner Operating System (Studio SaaS)

- Phone-Number-Only OTP Login + Inline New Studio Signup: Studio owners do not pick from a dropdown list. Entering their registered mobile number (e.g., +91 98400 11001) + 6-digit OTP routes them directly into their own studio's management console. New studio owners can click '+ New Studio Signup' right on the login screen to onboard their facility and generate their public URL immediately.
- Multi-Date 7-Day Slot Calendar & 1-Tap Walk-In Blocker: Pro studios can select any date on the 7-day strip or date picker and tap any open hour cell to block/unblock it for offline walk-in sessions.
- Booking Confirmation, No-Show Protection & 3-Method Output Delivery: 1-tap Confirm, No-Show (retains 10% token & frees slot), and 'Deliver Output' modal to configure Method 1 (Cloud Link), Method 2 (WhatsApp Package), or Method 3 (Physical SSD).
- GST Invoice Generator & T+1 Payout Tracker: Pre-fills client and session details from any booking, auto-deducts the 10% token paid, calculates 18% GST, generates a printable PDF tax invoice, and shares payment summaries via WhatsApp.
### 4.3 Founder Admin Console (Standalone admin.html)

- 5-Tab Modern SaaS Command Center: Accessible at /admin.html with a dark-header executive layout and 5 interactive upper-menu tabs:
  1. Overview & Analytics: Real-time KPI cards (Gross Booking Volume, Pending Bank Escrow, Settled Studio Payouts, Studio SaaS MRR/ARR) + visual slot occupancy bar charts across all Chennai studios.
  2. T+1 Bank Payouts: Queue of all 10% token advances and 90% completion settlements with individual 'Settle to Bank Now' and 1-click 'Settle All Pending' batch NEFT/IMPS actions.
  3. Studios & SaaS Tiers: Toggle Verified badges, switch studios between Free Plan and Pro SaaS (Rs. 999/mo), and onboard new studios.
  4. Bookings & Reviews: Full audit log of platform bookings and verified filmmaker star reviews.
  5. Platform Rules: Live configuration for Pro SaaS monthly pricing, Free Tier daily/monthly caps, token advance percentage, and EvoClub loyalty earn rates.
## 5. TECHNICAL ARCHITECTURE & MOBILE PWA RESPONSIVENESS

- Frontend Architecture: Vanilla ES2022 JavaScript SPA (public/app.js), semantic HTML5 (public/index.html & public/admin.html), and responsive CSS Grid/Flexbox design system (public/styles.css) with Service Worker (public/sw.js) and Web App Manifest.
- Dual-Engine Persistence: Runs seamlessly against the Python HTTP + SQLite backend (server.py) or standalone in browser localStorage (seeded via public/seed_state.js) for instant zero-setup demos.
- Mobile Viewport Containment (393 x 852px iPhone 16 Pro Frame): All CSS grid tracks use minmax(0, 1fr) with min-width: 0 on grid children, and all modal sheets (#accountQuickModal, #cartModal, #payBalanceModal, #deliverOutputModal, #rateStudioModal, #createInvoiceModal) are mounted inside #appShell so popups, top-right Account Quick Menu, and floating 5-tab bottom navigation fit inside mobile viewports with zero horizontal overflow.
## 6. KEY QUESTIONS FOR EXTERNAL AI REVIEW & FEEDBACK

When sharing this specification with another AI for critique, consider asking:

- 1. Product & Workflow Critique: How can the 3-Method Output Delivery System (Cloud Link, WhatsApp Package, Physical SSD Handoff) be made even smoother for busy sound engineers and colorists in Chennai?
- 2. Pricing & Monetization: Is the Free Tier cap (1 hour/day, 10 bookings/month) vs. Rs. 999/month Pro SaaS tier optimally structured for Indian post-production studios, or should Evostudio also charge a small convenience fee on the 10% token / 90% settlement?
- 3. Payment Gateway & Escrow Compliance (India): What is the best way to implement the 10% Token + 90% Completion split settlement in India using Razorpay Route or Cashfree Easy Split so T+1 studio payouts are automated and RBI-compliant?
- 4. Adoption & Go-To-Market: What features or incentives would make independent filmmakers and studio owners in Kodambakkam and Vadapalani switch from WhatsApp/phone booking to Evostudio within the first 90 days?
