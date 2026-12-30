// ============================================================================
// EVOSTUDIO — BookMyShow-Inspired Light Theme Client Controller (v7)
// Features:
// 1. Phone-Only Studio Partner OTP Login (auto-matches studio by mobile number) + Inline New Studio Signup on Login Screen
// 2. Top-Right Account & Quick Menu Sheet (works on Mobile & Desktop with 1-tap Sign Out, Cart, and Navigation — never opens Invoice sheet!)
// 3. Studio Partner OS Multi-Date 7-Day Interactive Calendar Strip + Full Date Picker for blocking/opening slots on any date
// 4. Creator Post-Session 90% In-App Balance Payment + 1–5 ★ Star Rating & Review System
// 5. Zero Plan Exposure to Creators/Clients (Free/Pro Plan rules visible only inside Studio Partner OS & Admin)
// 6. Redesigned Modern SaaS Founder Admin Console with 5 Working Upper-Menu Tabs, Visual Charts, Batch Payouts & Pricing Rules
// ============================================================================

let APP_STATE = null;
let CURRENT_USER = null;
let PENDING_LOGIN_ROLE = 'creator'; // 'creator' | 'studio'
let CREATOR_SIGNUP_MODE = false;
let STUDIO_SIGNUP_MODE = false; // false = existing studio login by phone, true = new studio registration
let GENERATED_OTP = '482910';
let SESSION_ROLE = null; // 'creator' | 'studio' | 'admin'
let CURRENT_PAGE = 'explore';
let STUDIO_SUBTAB = 'slots'; // 'slots' | 'bookings' | 'pending' | 'customers' | 'quotes' | 'invoices'
let TEAM_STATE = { loadedFor: null, loading: false, members: [], owner_works_as_engineer: false, error: null, showAddForm: false };
let PENDING_LEDGER_DATA = null;
let PENDING_LEDGER_FILTER = 'all';
let CUSTOMERS_DIR_DATA = null;
let CUSTOMERS_DIR_FILTER = 'all';
let CUSTOMERS_DIR_QUERY = '';
let QUOTES_DATA = null;
let QUOTES_STATUS_FILTER = 'all';
let QUOTES_SEARCH_QUERY = '';
let ACTIVE_DIRECT_QUOTATION_ID = null;
let REPORTS_DATA = null;
let REPORTS_MONTH = new Date().toISOString().slice(0, 7);
let STUDIO_SUBSCRIPTION_DATA = null;
let ADMIN_SUBTAB = 'overview'; // 'overview' | 'payouts' | 'studios' | 'bookings' | 'settings'
let ACTIVE_STUDIO_ID = 'stu-1';
let SHOWCASE_STUDIO_SLUG = null;
let FILTER_SAVED_ONLY = false;
let ACTIVE_STAR_RATING = 5;

const SELECTED_SLOTS = {};
const ROOM_BOOKING_MODE = {}; // roomId -> 'hourly' | 'shift'
const SELECTED_SHIFT = {}; // roomId -> shift_id
const SELECTED_ENGINEER = {}; // roomId -> engineer_id (or '' for 'room_only')
let SESSION_CART = [];

function setRoomBookingMode(roomId, mode) {
  ROOM_BOOKING_MODE[roomId] = mode;
  renderStudioShowcasePage();
}

function selectRoomShift(studioId, roomId, shiftId) {
  SELECTED_SHIFT[roomId] = shiftId;
  delete SELECTED_SLOTS[roomId];
  renderStudioShowcasePage();
}

function selectRoomEngineer(roomId, engineerId) {
  SELECTED_ENGINEER[roomId] = engineerId;
  renderStudioShowcasePage();
}

// ============================================================================
// TAMIL / ENGLISH (தமிழ் / EN) I18N DICTIONARY & HELPERS
// ============================================================================
let CURRENT_LANG = localStorage.getItem('evostudio_lang') || 'en';

const I18N = {
  en: {
    lang_btn: 'தமிழ்',
    brand_subtitle: 'It All Starts Here!',
    partner_title: 'Evostudio Partner',
    all_hubs: 'Chennai · All Hubs',
    nav_home: 'Home',
    nav_bookings: 'Bookings & 90% Pay',
    nav_evoclub: 'EvoClub',
    nav_profile: 'Profile',
    nav_cart: 'Cart',
    nav_signout: 'Sign Out',
    nav_slot_cal: 'Slot Calendar',
    nav_partner_bookings: 'Bookings',
    nav_invoices: 'Invoices & T+1',
    nav_public_page: 'Public Page',
    hero_featured: 'Featured Chennai Studios',
    hero_see_all: 'See All ›',
    hero_browse_hub: 'BROWSE BY STUDIO HUB ›',
    hero_browse_hub_sub: 'Filter open suites across Kodambakkam, Vadapalani, Saligramam & Alwarpet',
    hero_all_facilities: 'All Post-Production Facilities',
    search_placeholder: 'Search studio, Dolby Atmos, DaVinci Resolve, Neumann U87...',
    all_services: 'All Services',
    mode_hourly: '⏱ Hourly (09:00–20:00)',
    mode_shift: '🌙 Shifts & Overnight',
    tap_slots_hint: 'Tap green showtime slots',
    select_shift_hint: 'Select post-production shift preset',
    assigned_engineer: '🎧 Assigned Studio Engineer',
    bring_own_eng: 'Bring Own Engineer / Room Only (₹0)',
    engineer_subtitle: 'Bring your own engineer or assign a dedicated studio technician.',
    clear: 'Clear',
    add_to_cart: '+ Add to Cart',
    pay_10_token: 'Pay 10% Token',
    pay_90_balance: 'Pay 90% Balance in App',
    token_now: '10% Token Now',
    balance_in_app: '90% in App After Work',
    avail_slots: 'open',
    state_available: 'Available',
    state_booked: 'Booked',
    state_blocked: 'Blocked',
    state_hold: 'On Hold',
    state_selected: 'Selected',
    verified_checkin: '✓ Studio Arrival Verified',
    checkin_pin_label: '📍 Studio Arrival Check-In PIN:',
    checkin_pin_desc: '(Share at studio desk to start session)',
    checkin_verify_btn: 'Verify Check-In →',
    send_pin_wa: '📲 Send Check-In PIN via WhatsApp',
    evotrap_locked: '🔒 EvoTrap Locked',
    master_link_active: '✓ Master Link Active',
    pending_90: 'Pending 90% Completion',
    download_master: '⬇ Download Master Output →',
    watch_preview: '▶ Watch Watermarked Preview',
    share_studio_wa: '📲 Share Studio Link on WhatsApp',
    wa_payment_preview: '📲 WhatsApp Payment & Preview Link',
    studio_os_title: 'Creator Bookings & Studio Arrival Check-In',
    studio_invoices_title: 'Studio GST Invoices',
    studio_payouts_title: 'Bank Transfers (10% Tokens & 90% Settlements)',
    deliver_output: '🎬 Deliver Output',
    output_settings: '🎬 Output Settings',
    confirm: 'Confirm',
    no_show: 'No-Show',
    invoice: 'Invoice',
    completed_badge: 'Completed ✓',
    cart_title: 'Your Multi-Studio Session Cart',
    cart_empty: 'Your Multi-Studio Session Cart is empty',
    cart_total_value: 'Combined Session Value',
    cart_token_due: '10% Booking Confirmation Token Due Now',
    cart_balance_due: 'Remaining 90% Balance (Payable in App After Work Done)',
    cart_confirm_btn: 'Pay 10% Token & Confirm →',
  },
  ta: {
    lang_btn: 'English',
    brand_subtitle: 'அனைத்தும் ஸ்டுடியோவில்தான் தொடங்குகிறது!',
    partner_title: 'ஈவோஸ்டுடியோ பார்ட்னர்',
    all_hubs: 'சென்னை · அனைத்து பகுதிகள்',
    nav_home: 'முகப்பு',
    nav_bookings: 'பதிவுகள் & 90% கட்டணம்',
    nav_evoclub: 'ஈவோ கிளப்',
    nav_profile: 'சுயவிவரம்',
    nav_cart: 'கார்ட்',
    nav_signout: 'வெளியேறு',
    nav_slot_cal: 'ஸ்லாட் காலண்டர்',
    nav_partner_bookings: 'பதிவுகள்',
    nav_invoices: 'விலைப்பட்டியல் & T+1',
    nav_public_page: 'பொதுப் பக்கம்',
    hero_featured: 'சென்னையின் முன்னணி ஸ்டுடியோக்கள்',
    hero_see_all: 'அனைத்தும் பார் ›',
    hero_browse_hub: 'ஸ்டுடியோ பகுதிகள் வாரியாக தேடுக ›',
    hero_browse_hub_sub: 'கோடம்பாக்கம், வடபழனி, சாலிகிராமம் & ஆழ்வார்பேட்டை அரங்குகள்',
    hero_all_facilities: 'அனைத்து போஸ்ட்-புரொடக்ஷன் ஸ்டுடியோக்கள்',
    search_placeholder: 'ஸ்டுடியோ, டால்பி அட்மோஸ், டாாவின்சி ரிசால்வ், நியூமன் மைக்...',
    all_services: 'அனைத்து சேவைகள்',
    mode_hourly: '⏱ மணிநேர பதிவு (09:00–20:00)',
    mode_shift: '🌙 இரவு & ஷிப்ட் பதிவு',
    tap_slots_hint: 'பச்சை நிற நேர ஸ்லாட்டுகளைத் தேர்வு செய்யவும்',
    select_shift_hint: 'போஸ்ட்-புரொடக்ஷன் ஷிப்ட் தொகுப்பைத் தேர்வு செய்யவும்',
    assigned_engineer: '🎧 நியமிக்கப்பட்ட ஸ்டுடியோ பொறியாளர்',
    bring_own_eng: 'சொந்த பொறியாளர் / அறை மட்டும் (₹0)',
    engineer_subtitle: 'உங்கள் சொந்த பொறியாளரை அழைத்து வாருங்கள் அல்லது ஸ்டுடியோ பொறியாளரை நியமியுங்கள்.',
    clear: 'அழி',
    add_to_cart: '+ கார்ட்டில் சேர்',
    pay_10_token: '10% முன்பணம் செலுத்தவும்',
    pay_90_balance: 'மீதி 90% கட்டணத்தை செயலியில் செலுத்தவும்',
    token_now: '10% முன்பணம் இப்போது',
    balance_in_app: '90% பணி முடிந்ததும் செயலியில்',
    avail_slots: 'கிடைக்கும்',
    state_available: 'கிடைக்கும்',
    state_booked: 'பதிவு செய்யப்பட்டது',
    state_blocked: 'தடுக்கப்பட்டது',
    state_hold: 'முன்பதிவில் உள்ளது',
    state_selected: 'தேர்வு செய்யப்பட்டது',
    verified_checkin: '✓ ஸ்டுடியோ வருகை உறுதி செய்யப்பட்டது',
    checkin_pin_label: '📍 ஸ்டுடியோ வருகை பதிவு பின் (PIN):',
    checkin_pin_desc: '(அமர்வை தொடங்க ஸ்டுடியோ டெஸ்கில் பகிரவும்)',
    checkin_verify_btn: 'வருகையை உறுதிசெய் →',
    send_pin_wa: '📲 வருகை பின்னை வாட்ஸ்அப்பில் அனுப்புக',
    evotrap_locked: '🔒 ஈவோட்ராப் பூட்டப்பட்டது',
    master_link_active: '✓ மாஸ்டர் இணைப்பு தயார்',
    pending_90: '90% கட்டணத்திற்காக காத்திருக்கிறது',
    download_master: '⬇ மாஸ்டர் கோப்பை பதிவிறக்குக →',
    watch_preview: '▶ வாட்டர்மார்க் முன்னோட்டம் பார்',
    share_studio_wa: '📲 ஸ்டுடியோ இணைப்பை வாட்ஸ்அப்பில் பகிர்க',
    wa_payment_preview: '📲 வாட்ஸ்அப் கட்டண & முன்னோட்ட இணைப்பு',
    studio_os_title: 'படைப்பாளர் பதிவுகள் & வருகை சரிபார்ப்பு',
    studio_invoices_title: 'ஸ்டுடியோ ஜிஎஸ்டி விலைப்பட்டியல்கள்',
    studio_payouts_title: 'வங்கி பரிவர்த்தனைகள் (10% முன்பணம் & 90% தீர்வுகள்)',
    deliver_output: '🎬 வெளியீட்டை வழங்குக',
    output_settings: '🎬 வெளியீட்டு அமைப்புகள்',
    confirm: 'உறுதிசெய்',
    no_show: 'வரவில்லை',
    invoice: 'விலைப்பட்டியல்',
    completed_badge: 'நிறைவடைந்தது ✓',
    cart_title: 'உங்கள் ஸ்டுடியோ அமர்வு கார்ட்',
    cart_empty: 'உங்கள் ஸ்டுடியோ அமர்வு கார்ட் காலியாக உள்ளது',
    cart_total_value: 'மொத்த அமர்வு மதிப்பு',
    cart_token_due: '10% முன்பணம் இப்போது செலுத்த வேண்டியது',
    cart_balance_due: 'மீதி 90% கட்டணம் (பணி முடிந்ததும் செலுத்தலாம்)',
    cart_confirm_btn: '10% முன்பணம் செலுத்தி உறுதிசெய் →',
  }
};

function t(key, fallback = '') {
  const dict = I18N[CURRENT_LANG] || I18N.en;
  return dict[key] || I18N.en[key] || fallback || key;
}

function toggleLanguage() {
  CURRENT_LANG = CURRENT_LANG === 'ta' ? 'en' : 'ta';
  localStorage.setItem('evostudio_lang', CURRENT_LANG);
  updateLangToggleUI();
  translateStaticDOM();
  renderAll();
  showToast(CURRENT_LANG === 'ta' ? 'தமிழ் மொழிக்கு மாற்றப்பட்டது' : 'Switched to English');
}

function updateLangToggleUI() {
  const btn = document.getElementById('headerLangToggleBtn');
  if (btn) {
    btn.innerHTML = CURRENT_LANG === 'ta'
      ? `<span style="color:var(--brand); font-weight:800;">தமிழ்</span> / EN`
      : `தமிழ் / <span style="color:var(--brand); font-weight:800;">EN</span>`;
    btn.title = CURRENT_LANG === 'ta' ? 'Switch to English' : 'தமிழுக்கு மாறுக';
  }
}

function translateStaticDOM() {
  const fTitle = document.getElementById('featuredStudiosTitle');
  if (fTitle) fTitle.textContent = t('hero_featured');

  const sBtn = document.getElementById('seeAllStudiosBtn');
  if (sBtn) sBtn.textContent = t('hero_see_all');

  const bTitle = document.getElementById('browseHubTitle');
  if (bTitle) bTitle.textContent = t('hero_browse_hub');

  const bSub = document.getElementById('browseHubSub');
  if (bSub) bSub.textContent = t('hero_browse_hub_sub');

  const aTitle = document.getElementById('allFacilitiesTitle');
  if (aTitle) aTitle.textContent = t('hero_all_facilities');

  const sInput = document.getElementById('searchInput');
  if (sInput) sInput.placeholder = t('search_placeholder');
}

function shareStudioOnWhatsApp(slug) {
  const st = APP_STATE?.studios.find((s) => s.slug === slug || s.id === slug) || APP_STATE?.studios[0];
  if (!st) return;
  const baseUrl = location.origin + location.pathname;
  const shareUrl = `${baseUrl}?studio=${encodeURIComponent(st.slug)}`;
  const text = CURRENT_LANG === 'ta'
    ? `வணக்கம்! ${st.name} (${st.locality}, சென்னை) ஸ்டுடியோவின் நேரடி அறை கிடைக்கும் நேரம் மற்றும் வசதிகளை ஈவோஸ்டுடியோவில் பார்வையிடவும் & முன்பதிவு செய்யவும்:\n${shareUrl}`
    : `Check out live room availability & technical specs for ${st.name} (${st.locality}, Chennai) on Evostudio:\n${shareUrl}`;
  const waUrl = `https://wa.me/?text=${encodeURIComponent(text)}`;
  window.open(waUrl, '_blank', 'noopener,noreferrer');
}

function sendWhatsAppPaymentPreviewLink(bookingId) {
  const bk = (APP_STATE?.bookings || []).find((b) => b.id === bookingId);
  if (!bk) return;
  const st = (APP_STATE?.studios || []).find((s) => s.id === bk.studio_id);
  const cleanPhone = (bk.creator_phone || '').replace(/[^0-9]/g, '');
  const baseUrl = location.origin + location.pathname;
  const studioParam = st ? `?studio=${encodeURIComponent(st.slug)}` : '';
  const portalUrl = `${baseUrl}${studioParam}`;
  const remBalance = Math.max(0, bk.estimated_amount - bk.advance_paid);

  const text = CURRENT_LANG === 'ta'
    ? `வணக்கம் ${bk.creator_name},\n\n${st ? st.name : 'எங்கள் ஸ்டுடியோவில்'} உங்கள் பணி முன்னோட்டம் தயாராக உள்ளது!\n\nதிட்டம்: ${bk.creator_project}\nபதிவு எண்: #${bk.booking_code}\nசெலுத்த வேண்டிய மீதித் தொகை: ₹${remBalance.toLocaleString('en-IN')}\n\nமுன்னோட்டத்தைப் பார்த்து பாதுகாப்பாக மீதி 90% கட்டணத்தை செலுத்த இங்கே கிளிக் செய்யவும்:\n${portalUrl}\n\n(கட்டணம் செலுத்தியவுடன் மாஸ்டர் கோப்புகள் தானாகவே திறக்கப்படும்).`
    : `Hi ${bk.creator_name},\n\nYour post-production session at ${st ? st.name : 'the studio'} is ready for review!\n\nProject: ${bk.creator_project}\nBooking Code: #${bk.booking_code}\nBalance Due: ₹${remBalance.toLocaleString('en-IN')}\n\nWatch your preview and complete safe 90% payment on Evostudio:\n${portalUrl}\n\n(Master delivery files and vouchers unlock automatically once payment is completed in-app).`;

  const waUrl = cleanPhone ? `https://wa.me/${cleanPhone}?text=${encodeURIComponent(text)}` : `https://wa.me/?text=${encodeURIComponent(text)}`;
  window.open(waUrl, '_blank', 'noopener,noreferrer');
}

function sendCheckInPinViaWhatsApp(bookingId) {
  const bk = (APP_STATE?.bookings || []).find((b) => b.id === bookingId);
  if (!bk) return;
  const st = (APP_STATE?.studios || []).find((s) => s.id === bk.studio_id);
  const studioPhone = (bk.attendee_phone || st?.whatsapp_number || st?.contact_phone || '').replace(/[^0-9]/g, '');
  const pin = bk.check_in_pin || '7492';

  const text = CURRENT_LANG === 'ta'
    ? `வணக்கம் ${st ? st.name : 'ஸ்டுடியோ குழு'},\n\nநான் ஸ்டுடியோவுக்கு வந்துவிட்டேன்!\nதிட்டம்: ${bk.creator_project}\nபதிவு எண்: #${bk.booking_code}\nஎனது வருகை பதிவு பின் (Check-In PIN): ${pin}\n\nஅமர்வைத் தொடங்க Studio OS-இல் வருகையை உறுதிசெய்யவும்.`
    : `Hi ${st ? st.name : 'Studio Team'},\n\nI have arrived at the studio for our scheduled session!\nProject: ${bk.creator_project}\nBooking Code: #${bk.booking_code}\nArrival Check-In PIN: ${pin}\n\nPlease verify my check-in on Studio OS to begin the session.`;

  const waUrl = studioPhone ? `https://wa.me/${studioPhone}?text=${encodeURIComponent(text)}` : `https://wa.me/?text=${encodeURIComponent(text)}`;
  window.open(waUrl, '_blank', 'noopener,noreferrer');
}

let PLATFORM_RULES = {
  pro_monthly_price: 1499,
  free_daily_hour_limit: 1,
  free_monthly_booking_limit: 10,
  token_advance_percent: 10,
  in_app_balance_pay_enabled: true,
  loyalty_pts_per_100: 2,
};

const SERVICE_PILLS = [
  { id: 'all', label: 'All Studios' },
  { id: 'Dubbing', label: 'Dubbing' },
  { id: 'Dolby Atmos Mixing', label: 'Dolby Atmos' },
  { id: 'DI / Color Grading', label: 'DI & Color' },
  { id: 'Editing', label: 'Editing' },
  { id: 'SFX / Foley', label: 'SFX & Foley' },
  { id: 'Preview Theatre', label: 'Preview Theatre' },
];

const CHENNAI_HUBS = ['all', 'Kodambakkam', 'Vadapalani', 'Saligramam', 'Alwarpet'];

document.addEventListener('DOMContentLoaded', async () => {
  if ('serviceWorker' in navigator && location.protocol.startsWith('http')) {
    navigator.serviceWorker.register('sw.js').catch(() => {});
  }
  loadCartFromStorage();
  updateLangToggleUI();
  translateStaticDOM();
  await checkAuthSession();
  await fetchState();
  handleInitialRoute();
  window.addEventListener('hashchange', handleHashRoute);
});

async function checkAuthSession() {
  if (location.protocol.startsWith('http')) {
    try {
      const token = localStorage.getItem('evostudio_token');
      const headers = {};
      if (token) headers['Authorization'] = `Bearer ${token}`;
      const res = await fetch('/api/auth/me', {
        headers,
        credentials: 'same-origin',
      });
      if (res.ok) {
        const data = await res.json();
        if (data.user) {
          CURRENT_USER = data.user;
          SESSION_ROLE = data.user.role;
          if (data.user.role === 'studio' && data.user.studio_id) {
            ACTIVE_STUDIO_ID = data.user.studio_id;
          }
        }
      } else {
        CURRENT_USER = null;
      }
    } catch (e) {
      console.warn('Auth session check error:', e);
    }
  }
}

function loadCartFromStorage() {
  try {
    const raw = localStorage.getItem('evostudio_cart_v1');
    if (raw) SESSION_CART = JSON.parse(raw);
  } catch (e) {
    SESSION_CART = [];
  }
}

function saveCartToStorage() {
  localStorage.setItem('evostudio_cart_v1', JSON.stringify(SESSION_CART));
}

async function apiCall(endpoint, payload = null, dateStr = null) {
  if (location.protocol.startsWith('http')) {
    try {
      const token = localStorage.getItem('evostudio_token');
      const authHeaders = {};
      if (token) authHeaders['Authorization'] = `Bearer ${token}`;

      if (!payload) {
        const params = new URLSearchParams();
        if (dateStr) params.set('date', dateStr);
        if (SESSION_ROLE) params.set('role', SESSION_ROLE);
        const query = params.toString() ? `?${params.toString()}` : '';
        const res = await fetch(`${endpoint}${query}`, {
          headers: authHeaders,
          credentials: 'same-origin',
        });
        if (res.ok) return await res.json();
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.error || `HTTP ${res.status}`);
      } else {
        const bodyObj = { ...payload };
        if (SESSION_ROLE && !bodyObj.role) bodyObj.role = SESSION_ROLE;
        const res = await fetch(endpoint, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            ...authHeaders,
          },
          credentials: 'same-origin',
          body: JSON.stringify(bodyObj),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || 'Request failed');
        return data;
      }
    } catch (err) {
      if (payload && err.message && !err.message.includes('Failed to fetch')) {
        throw err;
      }
    }
  }
  return localEngineDispatch(endpoint, payload, dateStr);
}

function getLocalStore() {
  const saved = localStorage.getItem('evostudio_state_v9');
  if (saved) {
    try {
      const parsed = JSON.parse(saved);
      if (parsed && parsed.studios && parsed.token_payouts) {
        return parsed;
      }
    } catch (e) {}
  }
  const initial = JSON.parse(JSON.stringify(window.EVOSTUDIO_SEED_STATE));
  localStorage.setItem('evostudio_state_v9', JSON.stringify(initial));
  return initial;
}

function saveLocalStore(state) {
  localStorage.setItem('evostudio_state_v9', JSON.stringify(state));
}

function computeTier(points) {
  if (points >= 1000) return 'Platinum';
  if (points >= 500) return 'Gold';
  return 'Silver';
}

function normalizePhoneDigits(phoneStr) {
  const digits = String(phoneStr || '').replace(/[^0-9]/g, '');
  return digits.length > 10 ? digits.slice(-10) : digits;
}

function recomputeStudioSlots(st, state) {
  if (!st) return;
  const dateStr = state.selected_date || new Date().toISOString().slice(0, 10);
  const monthPrefix = dateStr.slice(0, 7);

  const activeDailyBookings = (state.bookings || []).filter(
    (b) => b.studio_id === st.id && b.booking_date === dateStr && b.status !== 'cancelled' && b.status !== 'no_show'
  ).length;

  const activeMonthlyBookings = (state.bookings || []).filter(
    (b) =>
      b.studio_id === st.id &&
      String(b.booking_date || '').slice(0, 7) === monthPrefix &&
      b.status !== 'cancelled' &&
      b.status !== 'no_show'
  ).length;

  const isFree = st.subscription_tier === 'free';
  st.daily_bookings_count = activeDailyBookings;
  st.monthly_bookings_count = activeMonthlyBookings;
  st.daily_booking_limit = isFree ? PLATFORM_RULES.free_daily_hour_limit : null;
  st.daily_max_slot_hours = isFree ? PLATFORM_RULES.free_daily_hour_limit : null;
  st.monthly_booking_limit = isFree ? PLATFORM_RULES.free_monthly_booking_limit : null;
  st.free_daily_limit_reached = isFree && activeDailyBookings >= PLATFORM_RULES.free_daily_hour_limit;
  st.free_monthly_limit_reached = isFree && activeMonthlyBookings >= PLATFORM_RULES.free_monthly_booking_limit;
  st.free_cap_reached = st.free_daily_limit_reached || st.free_monthly_limit_reached;
  st.management_tools_enabled = !isFree;
  st.daily_reset_label = '12:00 AM Midnight';
  st.pro_monthly_price = PLATFORM_RULES.pro_monthly_price;
  st.reviews = (state.studio_reviews || []).filter((r) => r.studio_id === st.id);

  (st.rooms || []).forEach((rm) => {
    const manualBlocksMap = (state.manual_blocks && state.manual_blocks[`${rm.id}_${dateStr}`]) || {};
    const activeBookingsForRoomDate = (state.bookings || []).filter(
      (b) => b.room_id === rm.id && b.booking_date === dateStr && b.status !== 'cancelled' && b.status !== 'no_show'
    );

    (rm.slot_grid || []).forEach((sl) => {
      const hr = sl.hour;
      const bkMatch = activeBookingsForRoomDate.find((b) => (b.slot_hours || []).includes(hr));
      if (bkMatch) {
        sl.status = bkMatch.status === 'confirmed' || bkMatch.status === 'completed' ? 'booked' : 'hold';
        sl.locked_by_free_cap = false;
        sl.booking_id = bkMatch.id;
        sl.reason =
          sl.status === 'booked'
            ? `Confirmed: ${bkMatch.creator_project}`
            : `10% Token Paid (${bkMatch.booking_code}): ${bkMatch.creator_project}`;
      } else if (manualBlocksMap[hr]) {
        sl.status = 'blocked';
        sl.locked_by_free_cap = false;
        sl.booking_id = null;
        sl.reason = manualBlocksMap[hr];
      } else if (st.free_cap_reached) {
        sl.status = 'blocked';
        sl.locked_by_free_cap = true;
        sl.booking_id = null;
        sl.reason = 'Slot unavailable for online booking today';
      } else {
        if (sl.locked_by_free_cap || (sl.booking_id && !bkMatch) || !manualBlocksMap[hr]) {
          if (!sl.booking_id && sl.status === 'blocked' && ! state.manual_blocks_initialized) {
            // Preserve seeded initial blocks on today's date
          } else {
            sl.status = 'available';
            sl.locked_by_free_cap = false;
            sl.booking_id = null;
            sl.reason = 'Open for instant slot booking';
          }
        }
      }
    });
    rm.available_slots_count = rm.slot_grid.filter((g) => g.status === 'available').length;
  });
  st.total_available_slots = (st.rooms || []).reduce((acc, r) => acc + r.available_slots_count, 0);
}

function ensureManualBlocksSeeded(state) {
  if (state.manual_blocks_initialized) return;
  state.manual_blocks = state.manual_blocks || {};
  const d = state.selected_date;
  (state.studios || []).forEach((st) => {
    (st.rooms || []).forEach((rm) => {
      const key = `${rm.id}_${d}`;
      state.manual_blocks[key] = state.manual_blocks[key] || {};
      (rm.slot_grid || []).forEach((sl) => {
        if (sl.status === 'blocked' && !sl.booking_id && !sl.locked_by_free_cap) {
          state.manual_blocks[key][sl.hour] = sl.reason || 'Blocked by Studio Owner';
        }
      });
    });
  });
  state.manual_blocks_initialized = true;
}

function localEngineDispatch(endpoint, p, dateStr) {
  const state = getLocalStore();
  ensureManualBlocksSeeded(state);

  if (dateStr && dateStr !== state.selected_date) {
    state.selected_date = dateStr;
  }
  (state.bookings || []).forEach((b) => {
    b.balance_due = Math.max(0, (b.estimated_amount || 0) - (b.advance_paid || 0));
  });
  (state.studios || []).forEach((st) => recomputeStudioSlots(st, state));

  if (endpoint === '/api/state') {
    saveLocalStore(state);
    const isPrivileged = SESSION_ROLE === 'studio' || SESSION_ROLE === 'admin';
    if (!isPrivileged) {
      const cloned = JSON.parse(JSON.stringify(state));
      (cloned.bookings || []).forEach((b) => {
        if (b.status !== 'completed') {
          b.master_url = null;
          b.handoff_voucher = null;
        }
      });
      return cloned;
    }
    return state;
  }

  if (endpoint === '/api/slots/toggle-block') {
    const st = state.studios.find((s) => s.id === p.studio_id);
    if (st && st.subscription_tier === 'free') {
      throw new Error(
        'Manual Slot Blocking is available in Studio OS. Upgrade to Pro SaaS (₹1,499/mo) for full billing & automation.'
      );
    }
    const targetDate = p.slot_date || state.selected_date;
    state.selected_date = targetDate;
    const rm = st?.rooms.find((r) => r.id === p.room_id);
    const hr = Number(p.slot_hour);
    const key = `${p.room_id}_${targetDate}`;
    state.manual_blocks[key] = state.manual_blocks[key] || {};

    let action_taken = 'blocked';
    if (state.manual_blocks[key][hr]) {
      delete state.manual_blocks[key][hr];
      action_taken = 'unblocked';
    } else {
      state.manual_blocks[key][hr] = p.reason || `Blocked by Studio Owner (${targetDate})`;
      action_taken = 'blocked';
    }
    recomputeStudioSlots(st, state);
    saveLocalStore(state);
    return { ...state, action_taken };
  }

  if (endpoint === '/api/cart/checkout') {
    const items = p.items || [];
    const freeStudioDatesInCart = new Set();
    const freeStudioMonthAdds = {};

    for (const it of items) {
      const st = state.studios.find((s) => s.id === it.studio_id);
      const hours = (it.slot_hours || []).map(Number);
      if (st && st.subscription_tier === 'free') {
        if (hours.length > 1) {
          throw new Error(
            `${st.name} accepts 1-hour online slot bookings per session. Please select a single 1-hour slot or contact the studio for custom call sheets.`
          );
        }
        const dKey = `${st.id}_${it.slot_date}`;
        const mKey = `${st.id}_${String(it.slot_date).slice(0, 7)}`;
        const projectedMonthly = (st.monthly_bookings_count || 0) + (freeStudioMonthAdds[mKey] || 0) + 1;

        if (st.free_monthly_limit_reached || projectedMonthly > 10) {
          throw new Error(
            `Online slots for ${st.name} are currently filled. Please message the studio on WhatsApp for direct availability.`
          );
        }
        if (st.free_daily_limit_reached || freeStudioDatesInCart.has(dKey)) {
          throw new Error(
            `Online slots for ${st.name} are filled for ${it.slot_date}. Please select tomorrow's date or contact the studio.`
          );
        }
        freeStudioDatesInCart.add(dKey);
        freeStudioMonthAdds[mKey] = (freeStudioMonthAdds[mKey] || 0) + 1;
      }
    }

    let pts_redeemed = 0;
    let perk_label = null;
    if (p.loyalty_perk_id === 'perk-buffer-1hr') {
      pts_redeemed = 200;
      perk_label = '+1 Bonus Buffer Hour (200 pts)';
    } else if (p.loyalty_perk_id === 'perk-discount-10') {
      pts_redeemed = 350;
      perk_label = '10% Partner Studio Discount (350 pts)';
    } else if (p.loyalty_perk_id === 'perk-priority-hold') {
      pts_redeemed = 500;
      perk_label = 'Priority Multi-Suite Hold (500 pts)';
    }

    const orderGroupId = `ORD-${Math.floor(1000 + Math.random() * 9000)}`;
    const createdCodes = [];
    let totalTokenPaid = 0;

    items.forEach((it, idx) => {
      const st = state.studios.find((s) => s.id === it.studio_id);
      const rm = st?.rooms.find((r) => r.id === it.room_id);
      const hours = it.slot_hours.map(Number).sort((a, b) => a - b);
      const pricing = calculateSmartShiftPrice(rm, hours.length);
      const discount_amount =
        idx === 0 && p.loyalty_perk_id === 'perk-discount-10'
          ? Math.min(1000, Math.round(pricing.subtotal * 0.1))
          : 0;
      const estimated_amount = Math.max(0, pricing.subtotal - discount_amount);
      const token_amount = Math.max(100, Math.round(estimated_amount * 0.1));
      totalTokenPaid += token_amount;

      const booking_code = `EVO-2026-${810 + state.bookings.length}`;
      const booking_id = `bk-${Date.now()}-${idx}`;
      createdCodes.push(booking_code);

      state.bookings.unshift({
        id: booking_id,
        booking_code,
        order_group_id: orderGroupId,
        studio_id: st.id,
        room_id: rm.id,
        room_name: rm.name,
        creator_name: p.creator_name,
        creator_phone: p.creator_phone,
        creator_project: p.creator_project,
        booking_date: it.slot_date,
        slot_hours: hours,
        booking_type: pricing.type,
        status: 'requested',
        loyalty_perk_id: idx === 0 ? p.loyalty_perk_id : null,
        loyalty_perk_label: idx === 0 ? perk_label : null,
        loyalty_points_redeemed: idx === 0 ? pts_redeemed : 0,
        subtotal_amount: pricing.subtotal,
        discount_amount,
        estimated_amount,
        token_amount,
        token_payment_status: 'paid_escrow',
        payout_status: 'scheduled_t1',
        payout_date: 'Tomorrow 10:00 AM (T+1)',
        advance_paid: token_amount,
        balance_due: Math.max(0, estimated_amount - token_amount),
        notes: p.notes || '',
        created_at: 'Just now',
      });

      state.token_payouts.unshift({
        id: `pay-${Date.now()}-${idx}`,
        booking_id,
        booking_code,
        studio_id: st.id,
        studio_name: st.name,
        bank_account_label: st.bank_account_label || 'HDFC Bank •••• 8821 (IFSC: HDFC0001204)',
        creator_name: p.creator_name,
        session_total: estimated_amount,
        token_amount,
        payment_ref: `UPI-UTR-${Math.floor(10000000 + Math.random() * 90000000)}`,
        scheduled_for: 'Tomorrow 10:00 AM (T+1)',
        status: 'scheduled_t1',
        settled_at: null,
        created_at: 'Just now',
      });

      recomputeStudioSlots(st, state);
    });

    if (pts_redeemed > 0) {
      state.wallet.loyalty_points -= pts_redeemed;
      state.wallet.loyalty_tier = computeTier(state.wallet.loyalty_points);
      state.loyalty_ledger.unshift({
        creator_phone: state.wallet.phone,
        studio_id: items[0].studio_id,
        studio_name: 'Multi-Studio Session Cart',
        transaction_type: 'redeemed',
        points: -pts_redeemed,
        description: `Redeemed Cross-Platform Perk: ${perk_label}`,
        reference_code: createdCodes[0],
        created_at: 'Just now',
      });
    }

    saveLocalStore(state);
    return {
      ...state,
      created_booking_code: createdCodes[0],
      created_booking_codes: createdCodes,
      total_token_paid: totalTokenPaid,
    };
  }

  if (endpoint === '/api/bookings/status') {
    const bk = state.bookings.find((b) => b.id === p.booking_id);
    if (bk) {
      const st = state.studios.find((s) => s.id === bk.studio_id);
      if (st && st.subscription_tier === 'free') {
        throw new Error('Booking Management & No-Show Token Controls require the Pro SaaS Plan (₹1,499/mo).');
      }
      bk.status = p.status;
      if (p.status === 'no_show') {
        bk.payout_status = 'forfeited_to_studio';
      }
      recomputeStudioSlots(st, state);
    }
    saveLocalStore(state);
    return state;
  }

  if (endpoint === '/api/bookings/check-in') {
    const bk = state.bookings.find((b) => b.id === p.booking_id);
    if (!bk) throw new Error('Booking not found');
    const entered = String(p.pin || '').trim();
    const actual = String(bk.check_in_pin || '').trim();
    if (!entered || entered !== actual) {
      throw new Error(`Invalid Studio Arrival PIN. Please ask the creator to open EvoStudio for booking ${bk.booking_code}.`);
    }
    bk.checked_in = 1;
    if (bk.status === 'requested') {
      bk.status = 'checked_in';
    }
    saveLocalStore(state);
    return { ...state, updated_booking: bk };
  }

  if (endpoint === '/api/bookings/configure-delivery') {
    const bk = state.bookings.find((b) => b.id === p.booking_id);
    if (!bk) throw new Error('Booking not found');
    if (bk.status === 'requested') {
      throw new Error('Cannot deliver output before client arrives and checks in.');
    }
    if (p.delivery_mode) bk.delivery_mode = p.delivery_mode;
    if (p.delivery_file_label) bk.delivery_file_label = p.delivery_file_label;
    if (p.preview_url !== undefined) bk.preview_url = p.preview_url;
    if (p.master_url !== undefined) bk.master_url = p.master_url;
    if (p.handoff_voucher) bk.handoff_voucher = p.handoff_voucher;
    if (!bk.handoff_voucher) {
      bk.handoff_voucher = generateStrongEvoPassphrase();
    }
    const st = state.studios.find((s) => s.id === bk.studio_id);
    const isGst = st ? (st.gst_registered !== 0 && st.gst_registered !== false) : true;
    const tokenPaid = Number(bk.token_amount || 0);
    if (p.adjusted_total_amount !== undefined && p.adjusted_total_amount !== null) {
      const adj = Math.max(tokenPaid, Number(p.adjusted_total_amount));
      bk.estimated_amount = adj;
      bk.subtotal_amount = adj + Number(bk.discount_amount || 0);
      bk.final_subtotal = adj;
      bk.gst_amount = isGst ? Math.round(adj * 0.18) : 0;
      bk.gross_total = adj + bk.gst_amount;
      bk.remaining_balance = bk.status === 'completed' ? 0 : Math.max(0, bk.gross_total - tokenPaid);
      bk.balance_due = bk.remaining_balance;
    }
    if (p.overtime_notes !== undefined) bk.overtime_notes = p.overtime_notes;
    if (bk.status !== 'completed') bk.status = 'delivery_ready';
    saveLocalStore(state);
    return { ...state, updated_booking: bk };
  }

  if (endpoint === '/api/bookings/pay-balance') {
    const bk = state.bookings.find((b) => b.id === p.booking_id);
    if (!bk) throw new Error('Booking not found');
    if (bk.status !== 'delivery_ready') {
      throw new Error('Balance payment is locked until the studio delivers output & final bill (delivery_ready).');
    }
    const st = state.studios.find((s) => s.id === bk.studio_id);
    const isGst = st ? (st.gst_registered !== 0 && st.gst_registered !== false) : true;
    const finalSubtotal = Math.max(0, Number(bk.final_subtotal ?? bk.estimated_amount ?? 0));
    const gstAmount = isGst ? Math.round(finalSubtotal * 0.18) : 0;
    const grossTotal = finalSubtotal + gstAmount;
    const tokenPaid = Number(bk.token_paid ?? bk.token_amount ?? 0);
    const tdsRate = Number(p.tds_rate || 0);
    const tdsAmount = tdsRate > 0 ? Math.round(finalSubtotal * tdsRate) : 0;
    const remaining = Math.max(0, grossTotal - tokenPaid);
    const netPayable = Math.max(0, remaining - tdsAmount);

    bk.status = 'completed';
    bk.advance_paid = grossTotal;
    bk.final_subtotal = finalSubtotal;
    bk.gst_amount = gstAmount;
    bk.gross_total = grossTotal;
    bk.token_paid = tokenPaid;
    bk.tds_rate = tdsRate;
    bk.tds_amount = tdsAmount;
    bk.tds_pan = p.tds_pan || null;
    bk.paid_net_of_tds = tdsAmount > 0 ? 1 : 0;
    bk.remaining_balance = 0;
    bk.balance_due = 0;
    bk.kdm_key = bk.handoff_voucher;

    if (remaining > 0 && st) {
      state.token_payouts.unshift({
        id: `pay-${Date.now()}-90pct`,
        booking_id: bk.id,
        booking_code: `${bk.booking_code}-90PCT`,
        studio_id: st.id,
        studio_name: st.name,
        bank_account_label: st.bank_account_label || 'HDFC Bank •••• 8821 (IFSC: HDFC0001204)',
        creator_name: bk.creator_name,
        session_total: bk.estimated_amount,
        token_amount: remaining,
        payment_ref: `UPI-FINAL-${Math.floor(10000000 + Math.random() * 90000000)}`,
        scheduled_for: 'Tomorrow 10:00 AM (90% Final Settlement)',
        status: 'scheduled_t1',
        settled_at: null,
        created_at: 'Just now',
      });
    }

    const pts_awarded = Math.max(50, Math.round((bk.estimated_amount || 0) / 50));
    let inv = state.invoices.find((i) => i.booking_id === bk.id);
    if (inv) {
      inv.payment_status = 'paid';
      inv.advance_paid = inv.total_amount;
      inv.balance_due = 0;
      inv.loyalty_points_awarded = pts_awarded;
      inv.paid_at = 'Just now';
    } else if (st) {
      const invNum = `INV-EVO-${1001 + state.invoices.length}`;
      const gst_amount = Math.round(bk.estimated_amount * 0.18);
      const total_amount = bk.estimated_amount + gst_amount;
      inv = {
        id: `inv-${Date.now()}`,
        invoice_number: invNum,
        booking_id: bk.id,
        studio_id: st.id,
        studio_name: st.name,
        studio_gstin: st.gstin,
        client_name: bk.creator_name,
        client_phone: bk.creator_phone,
        project_title: bk.creator_project,
        room_name: bk.room_name,
        hours_or_shifts: `${(bk.slot_hours || []).length} Hrs (${formatHourList(bk.slot_hours)})`,
        subtotal: bk.subtotal_amount,
        discount_amount: bk.discount_amount,
        gst_percentage: 18,
        gst_amount,
        total_amount,
        advance_paid: total_amount,
        balance_due: 0,
        payment_status: 'paid',
        loyalty_points_awarded: pts_awarded,
        issued_at: 'Just now',
        paid_at: 'Just now',
      };
      state.invoices.unshift(inv);
    }

    state.wallet.loyalty_points += pts_awarded;
    state.wallet.loyalty_tier = computeTier(state.wallet.loyalty_points);
    state.loyalty_ledger.unshift({
      creator_phone: bk.creator_phone,
      studio_id: bk.studio_id,
      studio_name: st?.name || 'Partner Studio',
      transaction_type: 'earned',
      points: pts_awarded,
      description: `90% Final Balance Paid in App: ${bk.creator_project}`,
      reference_code: inv?.invoice_number || bk.booking_code,
      created_at: 'Just now',
    });

    const rating = Number(p.rating || 0);
    if (rating >= 1 && rating <= 5 && st) {
      state.studio_reviews = state.studio_reviews || [];
      state.studio_reviews.unshift({
        id: `rev-${Date.now()}`,
        studio_id: st.id,
        booking_id: bk.id,
        creator_name: bk.creator_name,
        creator_project: bk.creator_project,
        rating,
        comment: (p.review_comment || '').trim() || 'Great studio session and smooth acoustic setup.',
        created_at: state.selected_date,
      });
      const oldCnt = st.review_count || 1;
      st.review_count = oldCnt + 1;
      st.rating = Number((((st.rating * oldCnt) + rating) / st.review_count).toFixed(1));
    }

    if (st) recomputeStudioSlots(st, state);
    saveLocalStore(state);
    return {
      ...state,
      points_just_awarded: pts_awarded,
      paid_balance_amount: remaining,
      unlocked_master_url: bk.master_url,
      unlocked_handoff_voucher: bk.handoff_voucher,
      updated_booking: bk,
    };
  }

  if (endpoint === '/api/studios/rate') {
    const st = state.studios.find((s) => s.id === p.studio_id);
    const rating = Math.max(1, Math.min(5, Number(p.rating || 5)));
    if (st) {
      state.studio_reviews = state.studio_reviews || [];
      state.studio_reviews.unshift({
        id: `rev-${Date.now()}`,
        studio_id: st.id,
        booking_id: p.booking_id || null,
        creator_name: p.creator_name || state.wallet?.full_name || 'Karthik Subbaraj',
        creator_project: p.creator_project || 'Post-Production Session',
        rating,
        comment: (p.comment || '').trim() || 'Excellent studio session and engineer support.',
        created_at: state.selected_date,
      });
      const oldCnt = st.review_count || 1;
      st.review_count = oldCnt + 1;
      st.rating = Number((((st.rating * oldCnt) + rating) / st.review_count).toFixed(1));
      recomputeStudioSlots(st, state);
    }
    saveLocalStore(state);
    return state;
  }

  if (endpoint === '/api/payouts/settle') {
    const po = state.token_payouts.find((x) => x.id === p.payout_id);
    if (po) {
      po.status = 'settled_to_studio';
      po.settled_at = 'Just now';
      const bk = state.bookings.find((b) => b.id === po.booking_id);
      if (bk) bk.payout_status = 'settled_to_studio';
    }
    saveLocalStore(state);
    return state;
  }

  if (endpoint === '/api/payouts/settle-all') {
    (state.token_payouts || []).forEach((po) => {
      if (po.status === 'scheduled_t1') {
        po.status = 'settled_to_studio';
        po.settled_at = 'Just now';
      }
    });
    (state.bookings || []).forEach((bk) => {
      if (bk.payout_status === 'scheduled_t1') {
        bk.payout_status = 'settled_to_studio';
      }
    });
    saveLocalStore(state);
    return state;
  }

  if (endpoint === '/api/invoices/create') {
    const st = state.studios.find((s) => s.id === p.studio_id);
    if (st && st.subscription_tier === 'free') {
      throw new Error(
        'GST Invoice & PDF Billing is a Pro Studio Management tool. Upgrade to Pro SaaS (₹1,499/mo) to issue invoices.'
      );
    }
    const taxable = Math.max(0, p.subtotal - p.discount_amount);
    const gst_amount = Math.round(taxable * (p.gst_percentage / 100));
    const total_amount = taxable + gst_amount;
    const balance_due = Math.max(0, total_amount - p.advance_paid);
    const payment_status = balance_due === 0 ? 'paid' : p.advance_paid > 0 ? 'partial' : 'pending';
    const invNum = `INV-EVO-${1001 + state.invoices.length}`;
    const awarded = payment_status === 'paid' ? Math.max(50, Math.round(total_amount / 50)) : 0;

    state.invoices.unshift({
      id: `inv-${Date.now()}`,
      invoice_number: invNum,
      booking_id: p.booking_id,
      studio_id: st.id,
      studio_name: st.name,
      studio_gstin: st.gstin,
      client_name: p.client_name,
      client_phone: p.client_phone,
      project_title: p.project_title,
      room_name: p.room_name,
      hours_or_shifts: p.hours_or_shifts,
      subtotal: p.subtotal,
      discount_amount: p.discount_amount,
      gst_percentage: p.gst_percentage,
      gst_amount,
      total_amount,
      advance_paid: p.advance_paid,
      balance_due,
      payment_status,
      loyalty_points_awarded: awarded,
      issued_at: 'Just now',
    });

    if (awarded > 0) {
      state.wallet.loyalty_points += awarded;
      state.wallet.loyalty_tier = computeTier(state.wallet.loyalty_points);
      state.loyalty_ledger.unshift({
        creator_phone: p.client_phone,
        studio_id: st.id,
        studio_name: st.name,
        transaction_type: 'earned',
        points: awarded,
        description: `Paid Invoice: ${p.project_title}`,
        reference_code: invNum,
        created_at: 'Just now',
      });
    }
    saveLocalStore(state);
    return { ...state, created_invoice_number: invNum };
  }

  if (endpoint === '/api/invoices/mark-paid') {
    const inv = state.invoices.find((i) => i.id === p.invoice_id);
    if (inv) {
      const st = state.studios.find((s) => s.id === inv.studio_id);
      if (st && st.subscription_tier === 'free') {
        throw new Error('GST Invoice management requires the Pro SaaS Plan (₹1,499/mo).');
      }
    }
    let awarded = 0;
    if (inv && inv.payment_status !== 'paid') {
      awarded = Math.max(50, Math.round(inv.total_amount / 50));
      inv.payment_status = 'paid';
      inv.advance_paid = inv.total_amount;
      inv.balance_due = 0;
      inv.loyalty_points_awarded = awarded;
      state.wallet.loyalty_points += awarded;
      state.wallet.loyalty_tier = computeTier(state.wallet.loyalty_points);
      state.loyalty_ledger.unshift({
        creator_phone: inv.client_phone,
        studio_id: inv.studio_id,
        studio_name: inv.studio_name,
        transaction_type: 'earned',
        points: awarded,
        description: `Paid Invoice: ${inv.project_title}`,
        reference_code: inv.invoice_number,
        created_at: 'Just now',
      });
    }
    saveLocalStore(state);
    return { ...state, points_just_awarded: awarded };
  }

  if (endpoint === '/api/studios/claim-or-create') {
    if (p.claim_studio_id) {
      const st = state.studios.find((s) => s.id === p.claim_studio_id);
      if (st) {
        st.is_claimed = true;
        st.is_verified = true;
      }
    } else {
      const stuId = `stu-${Date.now()}`;
      const rmId = `rm-${Date.now()}`;
      const cover =
        p.cover_photo ||
        'https://images.unsplash.com/photo-1598488035139-bdbb2231ce04?auto=format&fit=crop&w=1200&q=85';
      const grid = [];
      for (let hr = 9; hr < 21; hr++) {
        grid.push({
          hour: hr,
          label: `${String(hr).padStart(2, '0')}:00`,
          display: `${hr <= 12 ? hr : hr - 12}:00 ${hr < 12 ? 'AM' : 'PM'}`,
          status: 'available',
          reason: 'Open for instant slot booking',
          booking_id: null,
        });
      }
      const slug = p.name.toLowerCase().replace(/\s+/g, '-').replace(/&/g, 'and');
      const newStudio = {
        id: stuId,
        name: p.name,
        slug,
        city: 'Chennai',
        locality: p.locality,
        address: `${p.locality} Main Road, Chennai`,
        tagline: `Verified ${p.primary_service} Studio in ${p.locality}`,
        description: `Newly listed ${p.primary_service} facility in ${p.locality} with default-open Cinema Slot Grid.`,
        cover_photo: cover,
        gallery: [cover],
        services: [p.primary_service, 'Editing'],
        languages: ['Tamil', 'English'],
        equipment: ['Neumann U87', 'Pro Tools / DaVinci Resolve'],
        portfolio: [],
        budget_band: 'Mid-Tier Pro (₹₹)',
        whatsapp_number: p.phone.replace(/[^0-9]/g, ''),
        contact_phone: p.phone,
        gstin: '33AABCE1122K1Z5',
        bank_account_label: p.bank_account_label || 'HDFC Bank Chennai •••• 5501 (IFSC: HDFC0001204)',
        is_claimed: true,
        is_verified: true,
        loyalty_partner: true,
        subscription_tier: p.subscription_tier || 'free',
        rating: 5.0,
        review_count: 1,
        open_hour: 9,
        close_hour: 21,
        total_available_slots: 12,
        min_hourly_rate: p.hourly_rate,
        reviews: [],
        rooms: [
          {
            id: rmId,
            studio_id: stuId,
            name: `Main ${p.primary_service} Suite 1`,
            category: p.primary_service,
            capacity: 5,
            hourly_rate: p.hourly_rate,
            half_day_rate: Math.round(p.hourly_rate * 3.6),
            full_day_rate: Math.round(p.hourly_rate * 6.8),
            photo_url: cover,
            specs: ['Acoustic Floating Room', 'Engineer Included'],
            available_slots_count: 12,
            slot_grid: grid,
          },
        ],
      };
      recomputeStudioSlots(newStudio, state);
      state.studios.unshift(newStudio);
    }
    saveLocalStore(state);
    return state;
  }

  if (endpoint === '/api/studios/add-photo') {
    const st = state.studios.find((s) => s.id === p.studio_id);
    if (st && st.subscription_tier === 'free') {
      throw new Error('Gallery Photo Management requires the Pro SaaS Plan (₹1,499/mo).');
    }
    if (st && p.photo_url) {
      st.cover_photo = p.photo_url;
      st.gallery.unshift(p.photo_url);
    }
    saveLocalStore(state);
    return state;
  }

  if (endpoint === '/api/studios/upgrade-tier') {
    const st = state.studios.find((s) => s.id === p.studio_id);
    if (st) {
      st.subscription_tier = p.tier;
      recomputeStudioSlots(st, state);
    }
    saveLocalStore(state);
    return state;
  }

  if (endpoint === '/api/admin/toggle-verify') {
    const st = state.studios.find((s) => s.id === p.studio_id);
    if (st) {
      st.is_verified = !st.is_verified;
      st.is_claimed = true;
    }
    saveLocalStore(state);
    return state;
  }

  if (endpoint === '/api/creator/update-profile') {
    state.wallet.full_name = p.full_name;
    state.wallet.role_title = p.role_title;
    state.wallet.company_or_channel = p.company_or_channel;
    state.wallet.bio = p.bio;
    state.wallet.imdb_url = p.imdb_url;
    state.wallet.showreel_url = p.showreel_url;
    saveLocalStore(state);
    return state;
  }

  if (endpoint === '/api/creator/toggle-save') {
    const saved = state.wallet.saved_studios || [];
    const idx = saved.indexOf(p.studio_id);
    if (idx >= 0) saved.splice(idx, 1);
    else saved.push(p.studio_id);
    state.wallet.saved_studios = saved;
    saveLocalStore(state);
    return state;
  }

  if (endpoint === '/api/creator/add-project') {
    state.wallet.projects = state.wallet.projects || [];
    state.wallet.projects.unshift({
      id: `proj-${Date.now()}`,
      title: p.title,
      format: p.format,
      stage: p.stage,
      budget_allocated: Number(p.budget_allocated || 100000),
      budget_spent: 0,
      delivery_date: p.delivery_date,
    });
    saveLocalStore(state);
    return state;
  }

  return state;
}

async function fetchState(dateStr) {
  APP_STATE = await apiCall('/api/state', null, dateStr);
  const dateInput = document.getElementById('globalDateInput');
  const expDate = document.getElementById('exploreDateInput');
  if (dateInput && APP_STATE.selected_date) dateInput.value = APP_STATE.selected_date;
  if (expDate && APP_STATE.selected_date) expDate.value = APP_STATE.selected_date;
}

function getNextDateString(currentDateStr, offsetDays = 1) {
  const base = currentDateStr ? new Date(`${currentDateStr}T00:00:00`) : new Date();
  base.setDate(base.getDate() + offsetDays);
  const yyyy = base.getFullYear();
  const mm = String(base.getMonth() + 1).padStart(2, '0');
  const dd = String(base.getDate()).padStart(2, '0');
  return `${yyyy}-${mm}-${dd}`;
}

function jumpToNextAvailableDay() {
  const nextDate = getNextDateString(APP_STATE?.selected_date, 1);
  onDateChange(nextDate);
}

function buildSevenDayCalendarStrip(selectedDateStr) {
  const days = [];
  const dowNames = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
  const monthNames = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const startStr = new Date().toISOString().slice(0, 10);
  const baseDate = new Date(`${startStr}T00:00:00`);

  for (let i = 0; i < 7; i++) {
    const d = new Date(baseDate);
    d.setDate(baseDate.getDate() + i);
    const yyyy = d.getFullYear();
    const mm = String(d.getMonth() + 1).padStart(2, '0');
    const dd = String(d.getDate()).padStart(2, '0');
    const iso = `${yyyy}-${mm}-${dd}`;
    days.push({
      iso,
      dow: i === 0 ? 'Today' : i === 1 ? 'Tmrw' : dowNames[d.getDay()],
      label: `${dd} ${monthNames[d.getMonth()]}`,
      isActive: iso === selectedDateStr,
    });
  }
  return days;
}

// ============================================================================
// 1. PRODUCTION SIGN-IN & ACCOUNT REGISTRATION
// ============================================================================

function showAuthError(msg) {
  const el = document.getElementById('authErrorBanner');
  if (!el) return;
  if (!msg) {
    el.style.display = 'none';
    el.textContent = '';
  } else {
    el.textContent = msg;
    el.style.display = 'block';
  }
}

function setLoginRole(role) {
  PENDING_LOGIN_ROLE = role;
  showAuthError('');
  document.getElementById('authRoleCreator')?.classList.toggle('active', role === 'creator');
  document.getElementById('authRoleStudio')?.classList.toggle('active', role === 'studio');

  const cFields = document.getElementById('authFieldsCreator');
  const sFields = document.getElementById('authFieldsStudio');
  if (cFields) cFields.style.display = role === 'creator' ? 'block' : 'none';
  if (sFields) sFields.style.display = role === 'studio' ? 'block' : 'none';

  STUDIO_SIGNUP_MODE = false;
  CREATOR_SIGNUP_MODE = false;
  toggleCreatorSignupMode(false);
  toggleStudioSignupMode(false);
}

function toggleCreatorSignupMode(enableSignup) {
  CREATOR_SIGNUP_MODE = Boolean(enableSignup);
  showAuthError('');
  const existingBox = document.getElementById('creatorLoginExistingBox');
  const signupBox = document.getElementById('creatorSignupNewBox');
  const btn = document.getElementById('sendOtpPrimaryBtn');

  if (existingBox) existingBox.style.display = CREATOR_SIGNUP_MODE ? 'none' : 'block';
  if (signupBox) signupBox.style.display = CREATOR_SIGNUP_MODE ? 'block' : 'none';
  if (btn && PENDING_LOGIN_ROLE === 'creator') {
    btn.textContent = CREATOR_SIGNUP_MODE ? 'Create Account & Sign In →' : 'Sign In →';
  }
}

function toggleStudioSignupMode(enableSignup) {
  STUDIO_SIGNUP_MODE = Boolean(enableSignup);
  showAuthError('');
  const existingBox = document.getElementById('studioLoginExistingBox');
  const signupBox = document.getElementById('studioSignupNewBox');
  const btn = document.getElementById('sendOtpPrimaryBtn');

  if (existingBox) existingBox.style.display = STUDIO_SIGNUP_MODE ? 'none' : 'block';
  if (signupBox) signupBox.style.display = STUDIO_SIGNUP_MODE ? 'block' : 'none';
  if (btn && PENDING_LOGIN_ROLE === 'studio') {
    btn.textContent = STUDIO_SIGNUP_MODE ? 'Register Studio & Sign In →' : 'Sign In to Studio OS →';
  }
}

function backToOtpRequest() {
  showAuthError('');
}

async function requestLoginOtp() {
  showAuthError('');

  if (PENDING_LOGIN_ROLE === 'creator') {
    if (CREATOR_SIGNUP_MODE) {
      const name = document.getElementById('loginCreatorName')?.value.trim();
      const banner = document.getElementById('loginCreatorBanner')?.value.trim() || 'Independent Production';
      const rawPhone = document.getElementById('signupCreatorPhone')?.value.trim();
      const pin = document.getElementById('signupCreatorPin')?.value.trim();
      const digits = normalizePhoneDigits(rawPhone);

      if (!name || digits.length < 10 || !/^\d{6}$/.test(pin || '')) {
        showAuthError('Please enter your Full Name, 10-digit Mobile Number, and a 6-digit numeric PIN.');
        return;
      }

      if (location.protocol.startsWith('http')) {
        try {
          const res = await apiCall('/api/auth/register', {
            name,
            phone: rawPhone,
            pin,
            role: 'creator',
            banner_or_company: banner,
          });
          if (res && res.token) {
            localStorage.setItem('evostudio_token', res.token);
            CURRENT_USER = res.user;
          }
        } catch (err) {
          showAuthError(err.message || 'Registration failed');
          return;
        }
      }

      if (APP_STATE && APP_STATE.wallet) {
        APP_STATE.wallet.full_name = name;
        APP_STATE.wallet.company_or_channel = banner;
        APP_STATE.wallet.phone = `+91 ${digits.slice(0, 5)} ${digits.slice(5)}`;
        APP_STATE.wallet.loyalty_points = 250;
        APP_STATE.wallet.loyalty_tier = 'Silver';
        saveLocalStore(APP_STATE);
      }
      SESSION_ROLE = 'creator';
      await fetchState();
      document.getElementById('authGate').style.display = 'none';
      document.getElementById('appShell').style.display = 'block';
      navigateTo('explore');
      showToast(`Welcome to Evostudio, ${name}!`);
      return;
    }

    const enteredPhone = document.getElementById('loginCreatorPhone')?.value.trim();
    const enteredPin = document.getElementById('loginCreatorPin')?.value.trim();
    const digits = normalizePhoneDigits(enteredPhone);

    if (location.protocol.startsWith('http')) {
      try {
        const res = await apiCall('/api/auth/login', {
          phone: enteredPhone,
          pin: enteredPin,
          expected_role: 'creator',
        });
        if (res && res.token) {
          localStorage.setItem('evostudio_token', res.token);
          CURRENT_USER = res.user;
        }
        SESSION_ROLE = 'creator';
        await fetchState();
        document.getElementById('authGate').style.display = 'none';
        document.getElementById('appShell').style.display = 'block';
        navigateTo('explore');
        showToast(`Signed in as ${res.user ? res.user.name : 'Creator'}`);
        return;
      } catch (err) {
        showAuthError(err.message || 'Invalid mobile number or PIN.');
        return;
      }
    }

    if (digits.length < 10 || enteredPin !== digits.slice(-4)) {
      showAuthError('Invalid mobile number or access PIN. Please check your credentials.');
      return;
    }

    if (APP_STATE && APP_STATE.wallet) {
      if (digits === '9840977881') {
        APP_STATE.wallet.full_name = 'Ananya Ramesh';
        APP_STATE.wallet.role_title = 'Creative Producer & Post Supervisor';
        APP_STATE.wallet.company_or_channel = 'Nila Creations';
        APP_STATE.wallet.phone = '+91 98409 77881';
        APP_STATE.wallet.loyalty_points = 340;
        APP_STATE.wallet.loyalty_tier = 'Silver';
      } else if (digits === '9840566778') {
        APP_STATE.wallet.full_name = 'Lokesh Kanagaraj';
        APP_STATE.wallet.role_title = 'Feature Film Director & Producer';
        APP_STATE.wallet.company_or_channel = 'G Squad Pictures';
        APP_STATE.wallet.phone = '+91 98405 66778';
        APP_STATE.wallet.loyalty_points = 1180;
        APP_STATE.wallet.loyalty_tier = 'Platinum';
      } else if (digits === '9840122334') {
        APP_STATE.wallet.full_name = 'Karthik Subbaraj';
        APP_STATE.wallet.role_title = 'Independent Filmmaker & Showrunner';
        APP_STATE.wallet.company_or_channel = 'Madras Frame Works';
        APP_STATE.wallet.phone = '+91 98401 22334';
        APP_STATE.wallet.loyalty_points = 620;
        APP_STATE.wallet.loyalty_tier = 'Gold';
      } else {
        showAuthError('Account not found. Please use a registered Creator account or create a new account.');
        return;
      }
      saveLocalStore(APP_STATE);
    }

    SESSION_ROLE = 'creator';
    document.getElementById('authGate').style.display = 'none';
    document.getElementById('appShell').style.display = 'block';
    navigateTo('explore');
    showToast(`Signed in as ${APP_STATE.wallet.full_name} (${APP_STATE.wallet.company_or_channel})`);
    return;
  }

  if (PENDING_LOGIN_ROLE === 'studio') {
    if (STUDIO_SIGNUP_MODE) {
      const name = document.getElementById('signupStuName')?.value.trim();
      const locality = document.getElementById('signupStuLocality')?.value.trim() || 'Kodambakkam';
      const primary_service = document.getElementById('signupStuService')?.value || 'Dubbing';
      const rawRate = document.getElementById('signupStuRate')?.value;
      const hourly_rate = rawRate === '' || rawRate == null ? 0 : Number(rawRate);
      const rawPhone = document.getElementById('signupStuPhone')?.value.trim();
      const pin = document.getElementById('signupStuPin')?.value.trim() || '';
      const bank_holder_name = document.getElementById('signupStuBankHolder')?.value.trim() || '';
      const bank_name = document.getElementById('signupStuBankName')?.value.trim() || '';
      const bank_account_number = (document.getElementById('signupStuBankAcc')?.value || '').replace(/\s+/g, '').trim();
      const bank_ifsc = (document.getElementById('signupStuBankIfsc')?.value || '').trim().toUpperCase();
      const upi_id = document.getElementById('signupStuUpi')?.value.trim() || '';
      const bankParts = [];
      if (bank_name) bankParts.push(bank_name);
      else if (bank_holder_name) bankParts.push(bank_holder_name);
      if (bank_account_number) bankParts.push(`•••• ${bank_account_number.slice(-4)}`);
      let bank_account_label = bankParts.join(' ');
      if (bank_ifsc) bank_account_label = bank_account_label ? `${bank_account_label} (IFSC: ${bank_ifsc})` : `IFSC: ${bank_ifsc}`;
      if (bank_holder_name && bank_name && bank_account_label) bank_account_label = `${bank_account_label} · ${bank_holder_name}`;
      if (!bank_account_label) bank_account_label = 'Bank details pending';
      const digits = normalizePhoneDigits(rawPhone);

      if (!name || digits.length < 10) {
        showAuthError('Please enter your Studio Facility Name and 10-digit Studio Mobile Number.');
        return;
      }
      if (!/^\d{6}$/.test(pin)) {
        showAuthError('Please set a 6-digit numeric Studio PIN.');
        return;
      }
      if (Number.isNaN(hourly_rate) || hourly_rate < 0) {
        showAuthError('Base hourly rate must be 0 or greater.');
        return;
      }

      if (location.protocol.startsWith('http')) {
        try {
          const res = await apiCall('/api/auth/register', {
            name,
            phone: rawPhone,
            pin,
            role: 'studio',
            studio_name: name,
            locality,
            primary_service,
            hourly_rate,
            base_hourly_rate: hourly_rate,
            bank_account_label,
            bank_holder_name,
            bank_name,
            bank_account_number,
            bank_ifsc,
            upi_id,
          });
          if (res && res.token) {
            localStorage.setItem('evostudio_token', res.token);
            CURRENT_USER = res.user;
          }
          if (res && res.user && res.user.studio_id) {
            ACTIVE_STUDIO_ID = res.user.studio_id;
          }
          SESSION_ROLE = 'studio';
          STUDIO_SIGNUP_MODE = false;
          STUDIO_SUBTAB = 'slots';
          await fetchState();
          document.getElementById('authGate').style.display = 'none';
          document.getElementById('appShell').style.display = 'block';
          navigateTo('studio-os');
          showToast(`Registered ${name} — your studio workspace is now live.`);
          return;
        } catch (err) {
          showAuthError(err.message || 'Studio registration failed');
          return;
        }
      }

      const formattedPhone = `+91 ${digits.slice(0, 5)} ${digits.slice(5)}`;
      APP_STATE = await apiCall('/api/studios/claim-or-create', {
        name,
        locality,
        primary_service,
        hourly_rate,
        phone: formattedPhone,
        bank_account_label,
        bank_holder_name,
        bank_name,
        bank_account_number,
        bank_ifsc,
        upi_id,
        subscription_tier: 'free',
        selected_date: APP_STATE.selected_date,
      });

      SESSION_ROLE = 'studio';
      ACTIVE_STUDIO_ID = APP_STATE.studios[0].id;
      STUDIO_SIGNUP_MODE = false;
      STUDIO_SUBTAB = 'slots';
      document.getElementById('authGate').style.display = 'none';
      document.getElementById('appShell').style.display = 'block';
      navigateTo('studio-os');
      showToast(`Registered ${name} — your studio workspace is now live.`);
      return;
    }

    const enteredPhone = document.getElementById('loginStudioPhone')?.value.trim();
    const enteredPin = document.getElementById('loginStudioPin')?.value.trim();

    if (location.protocol.startsWith('http')) {
      try {
        const res = await apiCall('/api/auth/login', {
          phone: enteredPhone,
          pin: enteredPin,
          expected_role: 'studio',
        });
        if (res && res.token) {
          localStorage.setItem('evostudio_token', res.token);
          CURRENT_USER = res.user;
        }
        if (res && res.user && res.user.studio_id) {
          ACTIVE_STUDIO_ID = res.user.studio_id;
        }
        SESSION_ROLE = 'studio';
        STUDIO_SUBTAB = 'slots';
        await fetchState();
        document.getElementById('authGate').style.display = 'none';
        document.getElementById('appShell').style.display = 'block';
        navigateTo('studio-os');
        showToast(`Signed in to Studio OS as ${res.user.name} (${res.user.staff_role === 'engineer' ? 'Sound Engineer' : 'Studio Owner'})`);
        return;
      } catch (err) {
        showAuthError(err.message || 'Invalid studio credentials');
        return;
      }
    }

    const targetDigits = normalizePhoneDigits(enteredPhone);
    const matchedStudio = APP_STATE.studios.find(
      (s) =>
        normalizePhoneDigits(s.contact_phone) === targetDigits ||
        normalizePhoneDigits(s.whatsapp_number) === targetDigits
    );

    if (!matchedStudio || enteredPin !== targetDigits.slice(-4)) {
      showAuthError('Invalid studio mobile number or access PIN. Please check your studio credentials.');
      return;
    }

    SESSION_ROLE = 'studio';
    ACTIVE_STUDIO_ID = matchedStudio.id;
    STUDIO_SUBTAB = 'slots';
    document.getElementById('authGate').style.display = 'none';
    document.getElementById('appShell').style.display = 'block';
    navigateTo('studio-os');
    showToast(`Signed in to ${matchedStudio.name} (${matchedStudio.locality})`);
  }
}

function onBrandClick() {
  if (SESSION_ROLE === 'studio') navigateTo('studio-os');
  else if (SESSION_ROLE === 'admin') navigateTo('admin-os');
  else navigateTo('explore');
}

// ============================================================================
// TOP-RIGHT PROFILE / ACCOUNT QUICK MENU (Fixes Mobile Top Menu & Sign Out!)
// ============================================================================
function onAvatarCircleClick() {
  openAccountQuickModal();
}

function openAccountQuickModal() {
  const body = document.getElementById('accountQuickModalBody');
  if (!body || !APP_STATE) return;

  const isMobileSim = document.body.classList.contains('mobile-sim-active');

  if (SESSION_ROLE === 'studio') {
    const st = APP_STATE.studios.find((s) => s.id === ACTIVE_STUDIO_ID) || APP_STATE.studios[0];
    const isFree = st.subscription_tier === 'free';
    body.innerHTML = `
      <div class="card-box" style="background:var(--surface-2); box-shadow:none; margin-bottom:12px;">
        <div style="font-size:0.7rem; font-weight:800; color:var(--brand); text-transform:uppercase;">
          Studio Partner Account
        </div>
        <div style="font-weight:800; font-size:1rem; margin-top:2px;">${escapeHtml(st.name)}</div>
        <div style="font-size:0.76rem; color:var(--text-secondary);">
          ${escapeHtml(st.locality)} · ${escapeHtml(st.contact_phone)}
        </div>
        <div style="margin-top:8px;">
          <span class="tag" style="background:${isFree ? '#fef3c7' : '#ecfdf5'}; color:${isFree ? '#92400e' : '#047857'}; border-color:${isFree ? '#f59e0b' : '#a7f3d0'}; font-weight:700;">
            ${isFree ? 'Free Plan (Unlimited Direct Bookings)' : 'Pro SaaS Plan (₹1,499/mo)'}
          </span>
        </div>
      </div>

      <div style="display:flex; flex-direction:column; gap:8px;">
        <button class="btn btn-ghost" style="justify-content:flex-start; width:100%;" onclick="closeModal('accountQuickModal'); switchStudioSubtab('slots');">
          📅 Slot Grid & Multi-Date Calendar
        </button>
        <button class="btn btn-ghost" style="justify-content:flex-start; width:100%;" onclick="closeModal('accountQuickModal'); switchStudioSubtab('bookings');">
          🎬 Creator Bookings & Token Status
        </button>
        <button class="btn btn-ghost" style="justify-content:flex-start; width:100%;" onclick="closeModal('accountQuickModal'); switchStudioSubtab('invoices');">
          🧾 GST Invoices & T+1 Bank Transfers
        </button>
        <button class="btn btn-ghost" style="justify-content:flex-start; width:100%;" onclick="closeModal('accountQuickModal'); openStudioShowcaseBySlug('${st.slug}');">
          🔗 View Public Studio Showcase Page
        </button>
        <button class="btn btn-ghost" style="justify-content:flex-start; width:100%;" onclick="closeModal('accountQuickModal'); toggleMobileSimulator();">
          📱 Switch to ${isMobileSim ? 'Desktop View' : 'Mobile View (iPhone 16 Pro)'}
        </button>
        <button class="btn btn-danger-ghost" style="width:100%; margin-top:6px; padding:10px;" onclick="closeModal('accountQuickModal'); logoutToLoginScreen();">
          Sign Out of Studio Partner →
        </button>
      </div>
    `;
  } else {
    const w = APP_STATE.wallet || {};
    body.innerHTML = `
      <div class="card-box" style="background:var(--surface-2); box-shadow:none; margin-bottom:12px;">
        <div style="font-size:0.7rem; font-weight:800; color:var(--brand); text-transform:uppercase;">
          Creator Account · ${escapeHtml(w.loyalty_tier || 'Gold')} Tier
        </div>
        <div style="font-weight:800; font-size:1rem; margin-top:2px;">${escapeHtml(w.full_name || 'Karthik Subbaraj')}</div>
        <div style="font-size:0.76rem; color:var(--text-secondary);">
          ${escapeHtml(w.company_or_channel || 'Madras Frame Works')} · ${escapeHtml(w.phone || '+91 98401 22334')}
        </div>
        <div style="font-size:0.76rem; font-weight:700; color:var(--gold); margin-top:4px;">
          ★ ${w.loyalty_points || 620} EvoPoints Available
        </div>
      </div>

      <div style="display:flex; flex-direction:column; gap:8px;">
        <button class="btn btn-emerald" style="width:100%;" onclick="closeModal('accountQuickModal'); openCartModal();">
          🛒 Open Multi-Studio Cart (${SESSION_CART.length})
        </button>
        <button class="btn btn-ghost" style="justify-content:flex-start; width:100%;" onclick="closeModal('accountQuickModal'); navigateTo('creator-profile');">
          👤 Creator Profile, Projects & Saved Studios
        </button>
        <button class="btn btn-ghost" style="justify-content:flex-start; width:100%;" onclick="closeModal('accountQuickModal'); navigateTo('creator-history');">
          🎟️ My Bookings, Pay 90% Balance & Rate Studios
        </button>
        <button class="btn btn-ghost" style="justify-content:flex-start; width:100%;" onclick="closeModal('accountQuickModal'); navigateTo('creator-loyalty');">
          ★ EvoClub Perk Passes & Rewards
        </button>
        <button class="btn btn-ghost" style="justify-content:flex-start; width:100%;" onclick="closeModal('accountQuickModal'); toggleMobileSimulator();">
          📱 Switch to ${isMobileSim ? 'Desktop View' : 'Mobile View (iPhone 16 Pro)'}
        </button>
        <button class="btn btn-danger-ghost" style="width:100%; margin-top:6px; padding:10px;" onclick="closeModal('accountQuickModal'); logoutToLoginScreen();">
          Sign Out →
        </button>
      </div>
    `;
  }

  document.getElementById('accountQuickModal').classList.add('open');
}

function cycleLocalityQuickFilter() {
  if (SESSION_ROLE === 'studio') return;
  const sel = document.getElementById('localityFilter');
  if (!sel) return;
  const currIdx = CHENNAI_HUBS.indexOf(sel.value);
  const nextHub = CHENNAI_HUBS[(currIdx + 1) % CHENNAI_HUBS.length];
  sel.value = nextHub;
  const lbl = document.getElementById('headerLocalityLabel');
  if (lbl) {
    lbl.textContent = nextHub === 'all' ? 'Chennai · All Hubs' : `Chennai · ${nextHub}`;
  }
  if (CURRENT_PAGE !== 'explore') navigateTo('explore');
  else renderExploreDirectory();
  showToast(nextHub === 'all' ? 'Showing all Chennai studio hubs' : `Filtered to ${nextHub} studios`);
}

async function logoutToLoginScreen() {
  if (location.protocol.startsWith('http')) {
    try {
      await apiCall('/api/auth/logout', {});
    } catch (e) {}
  }
  localStorage.removeItem('evostudio_token');
  CURRENT_USER = null;
  SESSION_ROLE = null;
  STUDIO_SIGNUP_MODE = false;
  toggleStudioSignupMode(false);
  backToOtpRequest();
  if (location.hash) {
    history.replaceState(null, '', location.pathname + location.search);
  }
  document.getElementById('appShell').style.display = 'none';
  document.getElementById('authGate').style.display = 'grid';
}

function handleInitialRoute() {
  if (document.getElementById('adminAuthGate')) {
    return;
  }

  const params = new URLSearchParams(location.search);
  const studioSlugFromQuery = params.get('studio');
  const mobileParam = params.get('mobile');
  const hash = location.hash || '';

  if (mobileParam === '1') {
    document.body.classList.add('mobile-sim-active');
  }

  if (studioSlugFromQuery) {
    SESSION_ROLE = SESSION_ROLE || 'creator';
    document.getElementById('authGate').style.display = 'none';
    document.getElementById('appShell').style.display = 'block';
    openStudioShowcaseBySlug(studioSlugFromQuery);
    return;
  }

  if (hash.startsWith('#/studio/')) {
    const slug = hash.replace('#/studio/', '').trim();
    SESSION_ROLE = SESSION_ROLE || 'creator';
    document.getElementById('authGate').style.display = 'none';
    document.getElementById('appShell').style.display = 'block';
    openStudioShowcaseBySlug(slug);
    return;
  }

  if (SESSION_ROLE) {
    document.getElementById('authGate').style.display = 'none';
    document.getElementById('appShell').style.display = 'block';
    if (SESSION_ROLE === 'studio') {
      navigateTo('studio-os');
    } else if (SESSION_ROLE === 'admin') {
      navigateTo('admin-os');
    } else {
      navigateTo('explore');
    }
    return;
  }

  document.getElementById('authGate').style.display = 'grid';
  document.getElementById('appShell').style.display = 'none';
}

function toggleMobileSimulator(enable) {
  if (typeof enable === 'boolean') {
    document.body.classList.toggle('mobile-sim-active', enable);
  } else {
    document.body.classList.toggle('mobile-sim-active');
  }
  renderHeaderNav();
}

function handleHashRoute() {
  const hash = location.hash || '';
  if (hash.startsWith('#/studio/')) {
    const slug = hash.replace('#/studio/', '').trim();
    SESSION_ROLE = SESSION_ROLE || 'creator';
    document.getElementById('authGate').style.display = 'none';
    document.getElementById('appShell').style.display = 'block';
    openStudioShowcaseBySlug(slug);
  }
}

function navigateTo(page, slug = null) {
  CURRENT_PAGE = page;
  if (slug) SHOWCASE_STUDIO_SLUG = slug;

  const pages = [
    'pageExplore',
    'pageStudioShowcase',
    'pageCreatorHistory',
    'pageCreatorLoyalty',
    'pageCreatorProfile',
    'pageStudioOS',
    'pageAdminOS',
  ];
  const map = {
    explore: 'pageExplore',
    'studio-showcase': 'pageStudioShowcase',
    'creator-history': 'pageCreatorHistory',
    'creator-loyalty': 'pageCreatorLoyalty',
    'creator-profile': 'pageCreatorProfile',
    'studio-os': 'pageStudioOS',
    'admin-os': 'pageAdminOS',
  };

  pages.forEach((id) => {
    const el = document.getElementById(id);
    if (el) el.style.display = id === map[page] ? 'block' : 'none';
  });

  renderHeaderNav();
  renderAll();
  const wrap = document.querySelector('.page-wrap');
  if (wrap) wrap.scrollTo({ top: 0, behavior: 'smooth' });
  window.scrollTo({ top: 0, behavior: 'smooth' });
}

function switchStudioSubtab(subtab) {
  const isEngineer = CURRENT_USER?.staff_role === 'engineer';
  if (isEngineer && ['pending', 'reports', 'plan'].includes(subtab)) {
    subtab = 'slots';
  }
  STUDIO_SUBTAB = subtab;
  if (subtab === 'pending') {
    fetchPendingPaymentsLedger(false);
  } else if (subtab === 'customers') {
    fetchStudioCustomers(false);
  } else if (subtab === 'quotes') {
    fetchStudioQuotations(false);
  } else if (subtab === 'reports') {
    fetchStudioReports(false);
  } else if (subtab === 'plan') {
    fetchStudioSubscription(false);
  }
  navigateTo('studio-os');
}

function switchAdminSubtab(subtab) {
  ADMIN_SUBTAB = subtab;
  const nav = document.getElementById('adminTopNav');
  if (nav) {
    nav.querySelectorAll('.nav-item').forEach((btn) => {
      btn.classList.toggle('active', btn.getAttribute('data-admin-tab') === subtab);
    });
  }
  if (subtab === 'support') {
    fetchAdminSupportTickets(true);
  }
  renderAdminOSPage();
}

function openStudioShowcaseBySlug(slug) {
  const st = APP_STATE.studios.find((s) => s.slug === slug || s.id === slug);
  if (!st) {
    navigateTo('explore');
    return;
  }
  SHOWCASE_STUDIO_SLUG = st.slug;
  location.hash = `#/studio/${st.slug}`;
  navigateTo('studio-showcase', st.slug);
}

function getShareableStudioUrl(slug) {
  const base = location.href.split('?')[0].split('#')[0];
  return `${base}?studio=${encodeURIComponent(slug)}#/studio/${encodeURIComponent(slug)}`;
}

async function copyStudioShareUrl(slug) {
  const url = getShareableStudioUrl(slug);
  try {
    await navigator.clipboard.writeText(url);
    showToast('Studio Showcase URL copied to clipboard');
  } catch (e) {
    prompt('Copy this Studio Showcase URL to share with clients:', url);
  }
}

// ============================================================================
// BMS-STYLE COMPACT HEADER & FLOATING 5-BUTTON BOTTOM PILL DOCK
// ============================================================================
function renderHeaderNav() {
  const nav = document.getElementById('mainNavLinks');
  const mobNav = document.getElementById('mobileBottomNav');
  const ptsBtn = document.getElementById('headerPointsBtn');
  const badgeDot = document.getElementById('headerCartBadge');
  const titleText = document.getElementById('headerTitleText');
  const locLabel = document.getElementById('headerLocalityLabel');

  if (!nav) return;

  const w = APP_STATE?.wallet || { loyalty_points: 620 };
  const ptsText = document.getElementById('headerPointsText');
  if (ptsText) ptsText.textContent = `${w.loyalty_points}★`;

  if (badgeDot) {
    if (SESSION_CART.length > 0 && SESSION_ROLE !== 'studio') {
      badgeDot.style.display = 'flex';
      badgeDot.textContent = String(SESSION_CART.length);
    } else {
      badgeDot.style.display = 'none';
    }
  }

  const activeStudio = APP_STATE?.studios.find((s) => s.id === ACTIVE_STUDIO_ID) || APP_STATE?.studios[0];

  if (SESSION_ROLE === 'studio') {
    if (titleText) titleText.textContent = t('partner_title');
    if (locLabel && activeStudio) locLabel.textContent = `${activeStudio.name} · ${activeStudio.locality}`;
    if (ptsBtn) ptsBtn.style.display = 'none';

    const isEngineer = CURRENT_USER?.staff_role === 'engineer';
    nav.innerHTML = `
      <button class="nav-item ${CURRENT_PAGE === 'studio-os' && STUDIO_SUBTAB === 'slots' ? 'active' : ''}" onclick="switchStudioSubtab('slots')">
        ${t('nav_slot_cal')}
      </button>
      <button class="nav-item ${CURRENT_PAGE === 'studio-os' && STUDIO_SUBTAB === 'bookings' ? 'active' : ''}" onclick="switchStudioSubtab('bookings')">
        ${t('nav_partner_bookings')}
      </button>
      ${
        isEngineer
          ? ''
          : `<button class="nav-item ${CURRENT_PAGE === 'studio-os' && STUDIO_SUBTAB === 'pending' ? 'active' : ''}" onclick="switchStudioSubtab('pending')">
        Pending Payments
      </button>`
      }
      <button class="nav-item ${CURRENT_PAGE === 'studio-os' && STUDIO_SUBTAB === 'customers' ? 'active' : ''}" onclick="switchStudioSubtab('customers')">
        Customers
      </button>
      <button class="nav-item ${CURRENT_PAGE === 'studio-os' && STUDIO_SUBTAB === 'quotes' ? 'active' : ''}" onclick="switchStudioSubtab('quotes')">
        Quotes
      </button>
      ${
        isEngineer
          ? ''
          : `<button class="nav-item ${CURRENT_PAGE === 'studio-os' && STUDIO_SUBTAB === 'reports' ? 'active' : ''}" onclick="switchStudioSubtab('reports')">
        Reports
      </button>
      <button class="nav-item ${CURRENT_PAGE === 'studio-os' && STUDIO_SUBTAB === 'plan' ? 'active' : ''}" onclick="switchStudioSubtab('plan')">
        Plan &amp; Billing
      </button>`
      }
      <button class="nav-item ${CURRENT_PAGE === 'studio-os' && STUDIO_SUBTAB === 'invoices' ? 'active' : ''}" onclick="switchStudioSubtab('invoices')">
        ${t('nav_invoices')}
      </button>
      <button class="nav-item ${CURRENT_PAGE === 'studio-showcase' ? 'active' : ''}" onclick="openStudioShowcaseBySlug('${activeStudio.slug}')">
        ${t('nav_public_page')}
      </button>
      <button class="nav-item" onclick="logoutToLoginScreen()">
        ${t('nav_signout')}
      </button>
    `;

    if (mobNav) {
      mobNav.innerHTML = `
        <button class="mob-tab ${CURRENT_PAGE === 'studio-os' && STUDIO_SUBTAB === 'slots' ? 'active' : ''}" onclick="switchStudioSubtab('slots')">
          <svg viewBox="0 0 24 24"><rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="14" y="14" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/></svg>
          <span>${t('nav_slot_cal')}</span>
        </button>
        <button class="mob-tab ${CURRENT_PAGE === 'studio-os' && STUDIO_SUBTAB === 'bookings' ? 'active' : ''}" onclick="switchStudioSubtab('bookings')">
          <svg viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="18" rx="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/></svg>
          <span>${t('nav_partner_bookings')}</span>
        </button>
        ${
          isEngineer
            ? ''
            : `<button class="mob-tab ${CURRENT_PAGE === 'studio-os' && STUDIO_SUBTAB === 'pending' ? 'active' : ''}" onclick="switchStudioSubtab('pending')">
          <svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/></svg>
          <span>Pending</span>
        </button>`
        }
        <button class="mob-tab ${CURRENT_PAGE === 'studio-os' && STUDIO_SUBTAB === 'customers' ? 'active' : ''}" onclick="switchStudioSubtab('customers')">
          <svg viewBox="0 0 24 24"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/></svg>
          <span>Customers</span>
        </button>
        <button class="mob-tab ${CURRENT_PAGE === 'studio-os' && STUDIO_SUBTAB === 'quotes' ? 'active' : ''}" onclick="switchStudioSubtab('quotes')">
          <svg viewBox="0 0 24 24"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><line x1="8" y1="13" x2="16" y2="13"/><line x1="8" y1="17" x2="16" y2="17"/></svg>
          <span>Quotes</span>
        </button>
        ${
          isEngineer
            ? ''
            : `<button class="mob-tab ${CURRENT_PAGE === 'studio-os' && STUDIO_SUBTAB === 'reports' ? 'active' : ''}" onclick="switchStudioSubtab('reports')">
          <svg viewBox="0 0 24 24"><line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/></svg>
          <span>Reports</span>
        </button>
        <button class="mob-tab ${CURRENT_PAGE === 'studio-os' && STUDIO_SUBTAB === 'plan' ? 'active' : ''}" onclick="switchStudioSubtab('plan')">
          <svg viewBox="0 0 24 24"><rect x="2" y="5" width="20" height="14" rx="2"/><line x1="2" y1="10" x2="22" y2="10"/></svg>
          <span>Plan</span>
        </button>`
        }
        <button class="mob-tab ${CURRENT_PAGE === 'studio-os' && STUDIO_SUBTAB === 'invoices' ? 'active' : ''}" onclick="switchStudioSubtab('invoices')">
          <svg viewBox="0 0 24 24"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>
          <span>${t('nav_invoices')}</span>
        </button>
        <button class="mob-tab ${CURRENT_PAGE === 'studio-showcase' ? 'active' : ''}" onclick="openStudioShowcaseBySlug('${activeStudio.slug}')">
          <svg viewBox="0 0 24 24"><path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></svg>
          <span>${t('nav_public_page')}</span>
        </button>
        <button class="mob-tab" onclick="openAccountQuickModal()">
          <svg viewBox="0 0 24 24"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" y1="12" x2="9" y2="12"/></svg>
          <span>${t('nav_profile')}</span>
        </button>
      `;
    }
  } else {
    // CREATOR WORKSPACE
    if (titleText) titleText.textContent = t('brand_subtitle');
    const currLoc = document.getElementById('localityFilter')?.value || 'all';
    if (locLabel) locLabel.textContent = currLoc === 'all' ? t('all_hubs') : `Chennai · ${currLoc}`;
    if (ptsBtn) ptsBtn.style.display = 'inline-flex';

    nav.innerHTML = `
      <button class="nav-item ${CURRENT_PAGE === 'explore' || CURRENT_PAGE === 'studio-showcase' ? 'active' : ''}" onclick="navigateTo('explore')">
        ${t('nav_home')}
      </button>
      <button class="nav-item ${CURRENT_PAGE === 'creator-history' ? 'active' : ''}" onclick="navigateTo('creator-history')">
        ${t('nav_bookings')}
      </button>
      <button class="nav-item ${CURRENT_PAGE === 'creator-loyalty' ? 'active' : ''}" onclick="navigateTo('creator-loyalty')">
        ${t('nav_evoclub')}
      </button>
      <button class="nav-item ${CURRENT_PAGE === 'creator-profile' ? 'active' : ''}" onclick="navigateTo('creator-profile')">
        ${t('nav_profile')}
      </button>
      <button class="nav-item" onclick="openCartModal()">
        ${t('nav_cart')} (${SESSION_CART.length})
      </button>
      <button class="nav-item" onclick="logoutToLoginScreen()">
        ${t('nav_signout')}
      </button>
    `;

    if (mobNav) {
      mobNav.innerHTML = `
        <button class="mob-tab ${CURRENT_PAGE === 'explore' || CURRENT_PAGE === 'studio-showcase' ? 'active' : ''}" onclick="navigateTo('explore')">
          <svg viewBox="0 0 24 24"><path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></svg>
          <span>${t('nav_home')}</span>
        </button>
        <button class="mob-tab ${CURRENT_PAGE === 'creator-history' ? 'active' : ''}" onclick="navigateTo('creator-history')">
          <svg viewBox="0 0 24 24"><rect x="2" y="5" width="20" height="14" rx="2"/><line x1="2" y1="10" x2="22" y2="10"/></svg>
          <span>${t('nav_bookings')}</span>
        </button>
        <button class="mob-tab ${CURRENT_PAGE === 'creator-loyalty' ? 'active' : ''}" onclick="navigateTo('creator-loyalty')">
          <svg viewBox="0 0 24 24"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>
          <span>${t('nav_evoclub')}</span>
        </button>
        <button class="mob-tab ${CURRENT_PAGE === 'creator-profile' ? 'active' : ''}" onclick="navigateTo('creator-profile')">
          <svg viewBox="0 0 24 24"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>
          <span>${t('nav_profile')}</span>
        </button>
        <button class="mob-tab" onclick="openAccountQuickModal()">
          <svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>
          <span>${CURRENT_LANG === 'ta' ? 'பட்டியல்' : 'Menu'}</span>
        </button>
      `;
    }
  }
}

function onDateChange(newDate) {
  if (!newDate) return;
  Object.keys(SELECTED_SLOTS).forEach((k) => delete SELECTED_SLOTS[k]);
  fetchState(newDate).then(() => {
    renderAll();
    showToast(`Showing slot calendar for ${newDate}`);
  });
}

function renderAll() {
  if (!APP_STATE) return;
  updateLangToggleUI();
  translateStaticDOM();
  renderHeaderNav();
  renderExploreDirectory();
  renderStudioShowcasePage();
  renderCreatorHistoryPage();
  renderCreatorLoyaltyPage();
  renderCreatorProfilePage();
  renderStudioOSPage();
  renderAdminOSPage();
}

// ============================================================================
// 2. CREATOR VIEW 1: BMS-STYLE PILLS, POSTER CAROUSEL & DIRECTORY
// ============================================================================
function selectServicePill(srvId) {
  const srvSel = document.getElementById('serviceFilter');
  if (srvSel) srvSel.value = srvId;
  renderExploreDirectory();
}

function resetFilters() {
  const s = document.getElementById('searchInput');
  const l = document.getElementById('localityFilter');
  const v = document.getElementById('serviceFilter');
  if (s) s.value = '';
  if (l) l.value = 'all';
  if (v) v.value = 'all';
  FILTER_SAVED_ONLY = false;
  renderHeaderNav();
  renderExploreDirectory();
}

function renderExploreDirectory() {
  const grid = document.getElementById('directoryGrid');
  const pillsBox = document.getElementById('bmsServicePills');
  const posterBox = document.getElementById('bmsPosterCarousel');
  if (!grid || !APP_STATE) return;

  const q = (document.getElementById('searchInput')?.value || '').toLowerCase().trim();
  const loc = document.getElementById('localityFilter')?.value || 'all';
  const srv = document.getElementById('serviceFilter')?.value || 'all';
  const savedList = APP_STATE.wallet?.saved_studios || [];

  if (pillsBox) {
    pillsBox.innerHTML = SERVICE_PILLS.map(
      (p) => `
        <button
          type="button"
          class="bms-category-pill ${srv === p.id ? 'active' : ''}"
          onclick="selectServicePill('${p.id}')"
        >
          ${escapeHtml(p.label)}
        </button>
      `
    ).join('');
  }

  const filtered = APP_STATE.studios.filter((st) => {
    if (FILTER_SAVED_ONLY && !savedList.includes(st.id)) return false;
    if (loc !== 'all' && st.locality !== loc) return false;
    if (srv !== 'all' && !st.services.includes(srv)) return false;
    if (q) {
      const hay = [st.name, st.locality, st.tagline, st.description, ...st.services, ...st.equipment]
        .join(' ')
        .toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  if (posterBox) {
    const posterItems = filtered.length > 0 ? filtered : APP_STATE.studios;
    posterBox.innerHTML = posterItems
      .map((st, idx) => {
        const minRate = st.min_hourly_rate || Math.min(...st.rooms.map((r) => r.hourly_rate));
        const noSlotsToday = st.total_available_slots === 0;
        return `
          <div class="bms-poster-card" onclick="openStudioShowcaseBySlug('${st.slug}')">
            <div class="bms-poster-img-wrap">
              ${st.cover_photo ? `<img src="${escapeHtml(st.cover_photo)}" alt="${escapeHtml(st.name)}" loading="lazy" />` : renderStudioPlaceholderHtml(st.name, 'Photos coming soon', 'width:100%; height:100%;')}
              ${idx < 2 ? `<span class="bms-promoted-tag">PROMOTED</span>` : `<span class="bms-promoted-tag" style="background:#EA580C;">VERIFIED</span>`}
              <span class="bms-open-tag" style="${noSlotsToday ? 'color:#fbbf24;' : ''}">${noSlotsToday ? '● Booked Today · Next Day Open' : `● ${st.total_available_slots} slots open`}</span>
            </div>
            <div class="bms-poster-stats">
              <span>${formatStudioRatingHtml(st, false)}</span>
              <span>${st.rooms.length} ${st.rooms.length === 1 ? 'Suite' : 'Suites'}</span>
            </div>
            <div class="bms-poster-name">${escapeHtml(st.name)}</div>
            <div class="bms-poster-sub">${escapeHtml(st.locality)} · ₹${minRate}/hr</div>
          </div>
        `;
      })
      .join('');
  }

  if (filtered.length === 0) {
    grid.innerHTML = `
      <div class="card-box" style="grid-column:1/-1; text-align:center; padding:36px 20px;">
        <h3 style="font-weight:700; font-size:1.05rem;">No studios match your current filter</h3>
        <p style="color:var(--text-secondary); font-size:0.84rem; margin:6px 0 14px;">Reset filters to view all Chennai post-production facilities.</p>
        <button class="btn btn-emerald" onclick="resetFilters()">Show All Studios</button>
      </div>
    `;
    return;
  }

  grid.innerHTML = filtered
    .map((st) => {
      const isSaved = savedList.includes(st.id);
      const minRate = st.min_hourly_rate || Math.min(...st.rooms.map((r) => r.hourly_rate));
      const noSlotsToday = st.total_available_slots === 0;
      return `
        <article class="studio-card">
          <div class="card-media" onclick="openStudioShowcaseBySlug('${st.slug}')">
            ${st.cover_photo ? `<img src="${escapeHtml(st.cover_photo)}" alt="${escapeHtml(st.name)}" loading="lazy" />` : renderStudioPlaceholderHtml(st.name, 'Photos coming soon', 'width:100%; height:100%;')}
            <div class="media-overlay-top">
              <div style="display:flex; gap:6px; flex-wrap:wrap;">
                <span class="pill-dark">${escapeHtml(st.locality)}</span>
                ${
                  noSlotsToday
                    ? `<span class="pill-dark" style="background:rgba(15,23,42,0.82); color:#fff;">● Booked Today · Next Day Open</span>`
                    : `<span class="pill-open">● ${st.total_available_slots} slots open</span>`
                }
              </div>
              <button
                type="button"
                class="save-heart-btn ${isSaved ? 'saved' : ''}"
                title="${isSaved ? 'Remove from Saved' : 'Save Studio'}"
                onclick="event.stopPropagation(); toggleSaveStudio('${st.id}')"
              >
                ${isSaved ? '♥' : '♡'}
              </button>
            </div>
          </div>

          <div class="card-body">
            <div class="card-meta-row">
              <span>${escapeHtml(st.partner_type === 'solo' ? 'Solo Technician' : 'Studio Facility')} · ${escapeHtml(st.budget_band)} · ${st.rooms.length} ${st.rooms.length === 1 ? 'Suite' : 'Suites'}</span>
              <span>${formatStudioRatingHtml(st, true)}</span>
            </div>

            <h2 class="card-title" onclick="openStudioShowcaseBySlug('${st.slug}')">
              ${escapeHtml(st.name)}
            </h2>
            <p class="card-tagline">${escapeHtml(st.tagline)}</p>

            <div class="tag-list">
              ${st.services.slice(0, 3).map((s) => `<span class="tag">${escapeHtml(s)}</span>`).join('')}
              ${st.equipment.slice(0, 1).map((e) => `<span class="tag">${escapeHtml(e)}</span>`).join('')}
            </div>

            <div class="card-footer">
              <div class="price-from">
                From <strong>₹${minRate.toLocaleString('en-IN')}</strong> / hr
                <div style="font-size:0.68rem; color:var(--brand); font-weight:600;">10% token · 90% in-app pay</div>
              </div>
              <div style="display:flex; gap:6px;">
                <button class="btn btn-ghost" onclick="copyStudioShareUrl('${st.slug}')" title="Copy Client Showcase Link">
                  Share
                </button>
                <button class="btn btn-emerald" onclick="openStudioShowcaseBySlug('${st.slug}')">
                  Book Slots →
                </button>
              </div>
            </div>
          </div>
        </article>
      `;
    })
    .join('');
}

async function toggleSaveStudio(studioId) {
  APP_STATE = await apiCall('/api/creator/toggle-save', {
    studio_id: studioId,
    selected_date: APP_STATE.selected_date,
  });
  renderAll();
  showToast('Updated your Saved Studios list');
}

// ============================================================================
// 3. DEDICATED SHAREABLE STUDIO SHOWCASE PAGE (With Calendar Strip & Verified Creator Reviews)
// ============================================================================
function renderStudioShowcasePage() {
  const container = document.getElementById('studioShowcaseContent');
  if (!container || !APP_STATE) return;

  const st =
    APP_STATE.studios.find((s) => s.slug === SHOWCASE_STUDIO_SLUG || s.id === SHOWCASE_STUDIO_SLUG) ||
    APP_STATE.studios[0];
  if (!st) return;

  const shareUrl = getShareableStudioUrl(st.slug);
  const waShareUrl = `https://wa.me/?text=${encodeURIComponent(
    `Check out ${st.name} (${st.locality}, Chennai) live room availability & specs on Evostudio: ${shareUrl}`
  )}`;
  const waDirectStudio = `https://wa.me/${st.whatsapp_number}?text=${encodeURIComponent(
    `Hi ${st.name}, I am viewing your Evostudio showcase page for ${APP_STATE.selected_date} and would like to book a session.`
  )}`;

  const g0 = st.gallery?.[0] || st.cover_photo;
  const g1 = st.gallery?.[1] || st.rooms?.[0]?.photo_url || st.cover_photo;
  const g2 = st.gallery?.[2] || st.rooms?.[1]?.photo_url || st.cover_photo;

  const tomorrowDate = getNextDateString(APP_STATE.selected_date, 1);
  const calDays = buildSevenDayCalendarStrip(APP_STATE.selected_date);

  const calStripHtml = `
    <div class="cal-strip no-scrollbar">
      ${calDays
        .map(
          (d) => `
          <button type="button" class="cal-day-btn ${d.isActive ? 'active' : ''}" onclick="onDateChange('${d.iso}')">
            <div class="cal-day-dow">${d.dow}</div>
            <div class="cal-day-num">${d.label}</div>
          </button>
        `
        )
        .join('')}
    </div>
  `;

  const creatorNextDayBanner = st.total_available_slots === 0
    ? `
      <div class="card-box" style="margin-bottom:16px; background:var(--surface-2); border-color:var(--border); display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px;">
        <div>
          <div style="font-weight:800; font-size:0.9rem; color:var(--text);">
            All Online Slots Are Filled for ${APP_STATE.selected_date}
          </div>
          <div style="font-size:0.76rem; color:var(--text-secondary); margin-top:2px;">
            Tap tomorrow's date above or click below to view open green slots immediately, or message the studio on WhatsApp.
          </div>
        </div>
        <div style="display:flex; gap:8px; flex-wrap:wrap;">
          <button class="btn btn-emerald" onclick="jumpToNextAvailableDay()">
            Book Tomorrow (${tomorrowDate}) →
          </button>
          <a href="${waDirectStudio}" target="_blank" rel="noopener" class="btn btn-ghost" style="background:#fff;">
            WhatsApp Studio
          </a>
        </div>
      </div>
    `
    : '';

  const suitesHtml = st.rooms
    .map((rm) => {
      const mode = ROOM_BOOKING_MODE[rm.id] || 'hourly';
      const selSet = SELECTED_SLOTS[rm.id] || new Set();
      const selectedHours = Array.from(selSet).sort((a, b) => a - b);
      const selectedShiftId = SELECTED_SHIFT[rm.id] || null;
      const selectedEngId = SELECTED_ENGINEER[rm.id] || '';

      const studioEngineers = (APP_STATE.engineers || []).filter((e) => e.studio_id === st.id);
      const roomShifts = rm.shifts || APP_STATE.shift_presets || [];
      const selectedShift = roomShifts.find((s) => s.id === selectedShiftId);

      const pricing = calculateSmartShiftPrice(rm, selectedHours.length);

      let subtotal = 0;
      let pricingLabel = '';
      let hasSelection = false;

      if (mode === 'shift' && selectedShift) {
        subtotal = selectedShift.rate;
        pricingLabel = selectedShift.name;
        hasSelection = true;
      } else if (mode === 'hourly' && selectedHours.length > 0) {
        subtotal = pricing.subtotal;
        pricingLabel = `${selectedHours.length} slot(s) selected (${formatHourList(selectedHours)}) — ${pricing.label}`;
        hasSelection = true;
      }

      const tokenAmt = Math.max(100, Math.round(subtotal * 0.1));

      const slotsHtml = rm.slot_grid
        .map((sl) => {
          const isSelected = selSet.has(sl.hour);
          let cls = 'open';
          let stateLabel = 'Available';
          if (sl.status === 'booked' || sl.status === 'blocked') {
            cls = 'unavailable';
            stateLabel = sl.status === 'booked' ? 'Booked' : 'Blocked';
          } else if (sl.status === 'hold') {
            cls = 'hold';
            stateLabel = 'On Hold';
          } else if (isSelected) {
            cls = 'selected';
            stateLabel = 'Selected';
          }
          const canClick = sl.status === 'available';
          return `
            <button
              type="button"
              class="slot-cell ${cls}"
              title="${escapeHtml(sl.reason)}"
              ${canClick ? `onclick="toggleCreatorSlot('${st.id}', '${rm.id}', ${sl.hour})"` : 'disabled'}
            >
              ${sl.display}
              <span class="slot-state">${stateLabel}</span>
            </button>
          `;
        })
        .join('');

      const shiftsGridHtml = `
        <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(220px, 1fr)); gap:10px; margin-bottom:12px;">
          ${roomShifts
            .map((sh) => {
              const isSel = selectedShiftId === sh.id;
              const isAvail = sh.available;
              return `
                <div
                  onclick="${isAvail ? `selectRoomShift('${st.id}', '${rm.id}', '${sh.id}')` : ''}"
                  style="
                    border: 2px solid ${isSel ? 'var(--brand)' : isAvail ? 'var(--border)' : '#fca5a5'};
                    background: ${isSel ? 'rgba(16, 185, 129, 0.08)' : isAvail ? 'var(--surface)' : '#fef2f2'};
                    border-radius: 8px;
                    padding: 10px 12px;
                    cursor: ${isAvail ? 'pointer' : 'not-allowed'};
                    opacity: ${isAvail ? '1' : '0.75'};
                    transition: all 0.15s ease;
                  "
                >
                  <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:6px;">
                    <div style="font-weight:700; font-size:0.84rem; color:var(--text);">${escapeHtml(sh.name)}</div>
                    <span class="tag" style="${isAvail ? 'background:#ecfdf5; color:#047857; border-color:#a7f3d0;' : 'background:#fee2e2; color:#b91c1c; border-color:#fca5a5;'}">
                      ${isAvail ? (isSel ? 'Selected ✓' : 'Available') : 'Unavailable'}
                    </span>
                  </div>
                  <div style="display:flex; justify-content:space-between; align-items:center; margin-top:8px;">
                    <div style="font-size:0.72rem; color:var(--text-secondary);">
                      ${sh.duration_hours}h · ${sh.spans_next_day ? 'Overnight (Next Day)' : 'Day Shift'}
                    </div>
                    <div style="font-weight:800; font-size:0.92rem; color:var(--brand);">
                      ₹${sh.rate.toLocaleString('en-IN')}
                    </div>
                  </div>
                </div>
              `;
            })
            .join('')}
        </div>
      `;

      return `
        <div class="suite-card">
          <div class="suite-header">
            <div style="display:flex; gap:12px; align-items:center; flex-wrap:wrap;">
              ${
                rm.photo_url || st.cover_photo
                  ? `<img src="${escapeHtml(rm.photo_url || st.cover_photo)}" alt="${escapeHtml(rm.name)}" style="width:76px; height:54px; object-fit:cover; border-radius:8px; border:1px solid var(--border);" />`
                  : `<div style="width:76px; height:54px; border-radius:8px; border:1px solid var(--border); background:linear-gradient(135deg, rgba(15,23,42,0.06), rgba(234,88,12,0.1)); display:flex; align-items:center; justify-content:center; font-size:0.65rem; font-weight:700; color:var(--text-secondary);">Suite</div>`
              }
              <div>
                <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
                  <h3 style="font-size:0.98rem; font-weight:700;">${escapeHtml(rm.name)}</h3>
                  <span class="pill-open" style="padding:2px 8px;">${rm.available_slots_count} ${t('avail_slots', 'open')}</span>
                </div>
                <div style="font-size:0.75rem; color:var(--text-secondary); margin-top:2px;">
                  ${escapeHtml(rm.category)} · Up to ${rm.capacity} people · ${rm.specs.join(' · ')}
                </div>
              </div>
            </div>

            <div style="display:flex; gap:6px; flex-wrap:wrap; font-size:0.73rem;">
              <span class="tag">Hourly: <strong style="color:var(--text);">₹${rm.hourly_rate.toLocaleString('en-IN')}</strong></span>
              <span class="tag">4-Hr Call Sheet: <strong style="color:var(--text);">₹${rm.half_day_rate.toLocaleString('en-IN')}</strong></span>
              <span class="tag">8-Hr Shift: <strong style="color:var(--text);">₹${rm.full_day_rate.toLocaleString('en-IN')}</strong></span>
              <span class="tag">Overnight: <strong style="color:var(--text);">₹${(rm.overnight_rate || rm.full_day_rate).toLocaleString('en-IN')}</strong></span>
            </div>
          </div>

          <div style="display:flex; justify-content:space-between; align-items:center; margin:12px 0 8px; flex-wrap:wrap; gap:8px;">
            <div style="display:flex; gap:6px; align-items:center;">
              <span style="font-size:0.74rem; font-weight:700; color:var(--text-secondary);">Mode:</span>
              <button
                type="button"
                class="btn ${mode === 'hourly' ? 'btn-emerald' : 'btn-ghost'}"
                style="padding:4px 10px; font-size:0.74rem;"
                onclick="setRoomBookingMode('${rm.id}', 'hourly')"
              >
                ${t('mode_hourly', '⏱ Hourly (09:00–20:00)')}
              </button>
              <button
                type="button"
                class="btn ${mode === 'shift' ? 'btn-emerald' : 'btn-ghost'}"
                style="padding:4px 10px; font-size:0.74rem;"
                onclick="setRoomBookingMode('${rm.id}', 'shift')"
              >
                ${t('mode_shift', '🌙 Shifts & Overnight')}
              </button>
            </div>
            <div style="font-size:0.72rem; color:var(--text-secondary);">
              ${mode === 'hourly' ? `${t('tap_slots_hint', 'Tap green showtime slots')} (${APP_STATE.selected_date})` : t('select_shift_hint', 'Select post-production shift preset')}
            </div>
          </div>

          ${mode === 'hourly' ? `
            <div class="slot-matrix">
              ${slotsHtml}
            </div>
          ` : shiftsGridHtml}

          <div style="margin:10px 0; padding:10px 12px; background:var(--surface-2); border-radius:8px; border:1px solid var(--border); display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
            <div>
              <div style="font-size:0.78rem; font-weight:700; color:var(--text);">${t('assigned_engineer', '🎧 Assigned Studio Engineer')}</div>
              <div style="font-size:0.72rem; color:var(--text-secondary);">${t('engineer_subtitle', 'Bring your own engineer or assign a dedicated studio technician.')}</div>
            </div>
            <select class="field" style="width:auto; padding:5px 8px; font-size:0.75rem; font-weight:600;" onchange="selectRoomEngineer('${rm.id}', this.value)">
              <option value="" ${selectedEngId === '' ? 'selected' : ''}>${t('bring_own_eng', 'Bring Own Engineer / Room Only (₹0)')}</option>
              ${studioEngineers
                .map(
                  (e) => `
                <option value="${e.id}" ${selectedEngId === e.id ? 'selected' : ''}>
                  ${escapeHtml(e.name)} — ${escapeHtml(e.specialty)} (+₹${e.hourly_or_shift_rate}/session)
                </option>
              `
                )
                .join('')}
            </select>
          </div>

          ${
            hasSelection
              ? `
              <div style="margin-top:14px; padding-top:12px; border-top:1px solid var(--border); display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;">
                <div>
                  <div style="font-weight:700; font-size:0.86rem; color:var(--brand);">
                    ${pricingLabel} ${selectedEngId ? `· 🎧 ${escapeHtml((studioEngineers.find((e) => e.id === selectedEngId) || {}).name || '')}` : '· Room Only'}
                  </div>
                  <div style="font-size:0.76rem; color:var(--text-secondary);">
                    Total: <strong>₹${subtotal.toLocaleString('en-IN')}</strong> · ${t('token_now', '10% Token Now')}: <strong style="color:var(--text);">₹${tokenAmt.toLocaleString('en-IN')}</strong> · ${t('balance_in_app', '90% in App After Work')}: ₹${(subtotal - tokenAmt).toLocaleString('en-IN')}
                  </div>
                </div>
                <div style="display:flex; gap:8px; flex-wrap:wrap;">
                  <button class="btn btn-ghost" onclick="clearRoomSelection('${rm.id}')">${t('clear', 'Clear')}</button>
                  <button class="btn btn-ghost" onclick="addSelectedSlotsToCart('${st.id}', '${rm.id}', false)">
                    ${t('add_to_cart', '+ Add to Cart')}
                  </button>
                  <button class="btn btn-emerald" onclick="addSelectedSlotsToCart('${st.id}', '${rm.id}', true)">
                    ${t('pay_10_token', 'Pay 10% Token')} (₹${tokenAmt.toLocaleString('en-IN')}) →
                  </button>
                </div>
              </div>
            `
              : ''
          }
        </div>
      `;
    })
    .join('');

  const reviewsList = st.reviews || [];
  const reviewsSectionHtml = `
    <div class="card-box" style="margin-top:20px;">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; margin-bottom:12px;">
        <div>
          <h2 style="font-size:1.05rem; font-weight:800;">
            Verified Filmmaker & Creator Reviews (${formatStudioRatingHtml(st, true)})
          </h2>
          <p style="font-size:0.76rem; color:var(--text-secondary);">
            Submitted by creators after completing post-production sessions at ${escapeHtml(st.name)}.
          </p>
        </div>
        <button class="btn btn-ghost" onclick="openRateStudioModal('${st.id}')">
          ★ Rate This Studio
        </button>
      </div>
      ${
        reviewsList.length === 0
          ? `<p style="font-size:0.8rem; color:var(--text-secondary);">No written reviews yet. Be the first creator to rate a session!</p>`
          : reviewsList
              .map(
                (rv) => `
              <div class="row-item">
                <div>
                  <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
                    <strong style="font-size:0.86rem;">${escapeHtml(rv.creator_name)}</strong>
                    <span class="tag" style="color:var(--gold); border-color:#fcd34d; background:#fffbeb;">
                      ${'★'.repeat(rv.rating)}${'☆'.repeat(Math.max(0, 5 - rv.rating))} (${rv.rating}.0)
                    </span>
                    <span style="font-size:0.72rem; color:var(--text-secondary);">Project: ${escapeHtml(rv.creator_project)}</span>
                  </div>
                  <p style="font-size:0.8rem; color:var(--text); margin-top:4px;">"${escapeHtml(rv.comment)}"</p>
                </div>
                <span style="font-size:0.72rem; color:var(--text-muted);">${escapeHtml(rv.created_at)}</span>
              </div>
            `
              )
              .join('')
      }
    </div>
  `;

  container.innerHTML = `
    <div style="margin-bottom:14px; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;">
      ${
        SESSION_ROLE === 'studio'
          ? `<button class="btn btn-ghost" onclick="switchStudioSubtab('slots')">← Back to Studio OS</button>`
          : `<button class="btn btn-ghost" onclick="navigateTo('explore')">← Back to Home</button>`
      }
      <div style="display:flex; gap:8px; flex-wrap:wrap;">
        ${
          st.latitude != null && st.longitude != null
            ? `<a href="https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(`${st.latitude},${st.longitude}`)}" target="_blank" rel="noopener" class="btn btn-ghost" style="background:#f0fdf4; border-color:#a7f3d0; color:#047857; font-weight:700;">
                📍 Open in Google Maps
              </a>`
            : ''
        }
        <button class="btn btn-ghost" onclick="openRateStudioModal('${st.id}')">★ Rate Studio</button>
        <a href="${waDirectStudio}" target="_blank" rel="noopener" class="btn btn-ghost">
          WhatsApp Studio
        </a>
      </div>
    </div>

    <div class="url-share-bar">
      <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
        <span style="font-size:0.7rem; font-weight:700; color:var(--text-secondary); text-transform:uppercase;">
          Studio Link
        </span>
        <span class="url-code">evostudio.in/s/${escapeHtml(st.slug)}</span>
      </div>
      <div style="display:flex; gap:8px;">
        <button class="btn btn-ghost" onclick="copyStudioShareUrl('${st.slug}')">
          Copy Link
        </button>
        <a href="${waShareUrl}" target="_blank" rel="noopener" class="btn btn-emerald">
          Share on WhatsApp
        </a>
      </div>
    </div>

    <div class="showcase-gallery">
      <div class="gallery-main">
        ${g0 ? `<img src="${escapeHtml(g0)}" alt="${escapeHtml(st.name)} Main Stage" />` : renderStudioPlaceholderHtml(st.name, 'Studio photos coming soon — owner can upload real photos in Studio OS', 'width:100%; height:100%; border-radius:14px;')}
      </div>
      <div class="gallery-side">
        ${g1 ? `<img src="${escapeHtml(g1)}" alt="${escapeHtml(st.name)} Suite View 1" />` : renderStudioPlaceholderHtml(st.name, 'Suite view', 'width:100%; height:100%; border-radius:12px;')}
        ${g2 ? `<img src="${escapeHtml(g2)}" alt="${escapeHtml(st.name)} Suite View 2" />` : renderStudioPlaceholderHtml(st.name, 'Acoustic room', 'width:100%; height:100%; border-radius:12px;')}
      </div>
    </div>

    <div class="grid-2" style="margin-bottom:20px;">
      <div>
        <div style="display:flex; align-items:center; gap:6px; margin-bottom:6px; flex-wrap:wrap;">
          <span class="tag">${escapeHtml(st.locality)}, ${escapeHtml(st.city)}</span>
          <span class="tag">${escapeHtml(st.budget_band)}</span>
          <span class="tag">${formatStudioRatingHtml(st, true)}</span>
        </div>
        <h1 style="font-size:1.45rem; font-weight:800; letter-spacing:-0.025em; margin-bottom:6px;">
          ${escapeHtml(st.name)}
        </h1>
        <p style="color:var(--text-secondary); font-size:0.85rem; margin-bottom:10px;">
          ${escapeHtml(st.description || st.tagline || 'Independent post-production facility listed on Evostudio.')}
        </p>
        <div style="font-size:0.78rem; color:var(--text-secondary);">
          Address: <strong style="color:var(--text);">${escapeHtml(st.address || `${st.locality}, ${st.city}`)}</strong>
        </div>
      </div>

      <div class="card-box">
        <div style="font-size:0.72rem; text-transform:uppercase; letter-spacing:0.04em; color:var(--text-secondary); font-weight:700; margin-bottom:8px;">
          Installed Hardware & 10% Token + 90% App Pay
        </div>
        <div class="tag-list" style="margin-bottom:10px;">
          ${st.equipment.map((eq) => `<span class="tag" style="color:var(--text);">${escapeHtml(eq)}</span>`).join('')}
        </div>
        <div style="font-size:0.75rem; color:var(--text-secondary);">
          Lock your slot with a <strong>10% token advance</strong> now, and pay the remaining <strong>90% balance in-app</strong> once your session wraps to earn automatic EvoClub points.
        </div>
      </div>
    </div>

    <div style="margin-bottom:10px; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
      <div style="display:flex; align-items:center; gap:10px; flex-wrap:wrap;">
        <h2 style="font-size:1.12rem; font-weight:800;">Select Date & Showtime Slots</h2>
        <input
          type="date"
          class="field"
          style="width:auto; padding:5px 10px; font-size:0.76rem; font-weight:700;"
          value="${APP_STATE.selected_date}"
          onchange="onDateChange(this.value)"
        />
      </div>
      <span class="tag" style="background:#ecfdf5; color:#047857; border-color:#a7f3d0; font-weight:700;">
        ✓ Verified Evostudio Facility · 10% Token Protection
      </span>
    </div>

    ${calStripHtml}
    ${creatorNextDayBanner}
    ${suitesHtml}
    ${reviewsSectionHtml}
  `;
}

// ============================================================================
// 4. CREATOR VIEW 2: BOOKING HISTORY, 90% IN-APP BALANCE PAY & STUDIO RATINGS
// ============================================================================
function getBookingFinancials(bk) {
  const st = (APP_STATE.studios || []).find((s) => s.id === bk.studio_id);
  const isGst = st ? (st.gst_registered !== 0 && st.gst_registered !== false) : true;
  const finalSubtotal =
    bk.subtotal_paise !== undefined && bk.subtotal_paise !== null
      ? Math.round(Number(bk.subtotal_paise) / 100)
      : bk.final_subtotal !== undefined && bk.final_subtotal !== null
      ? Number(bk.final_subtotal)
      : Math.max(0, Number(bk.estimated_amount || 0));
  const gstAmount =
    bk.gst_paise !== undefined && bk.gst_paise !== null
      ? Math.round(Number(bk.gst_paise) / 100)
      : bk.gst_amount !== undefined && bk.gst_amount !== null
      ? Number(bk.gst_amount)
      : isGst
      ? Math.round(finalSubtotal * 0.18)
      : 0;
  const grossTotal =
    bk.gross_total_paise !== undefined && bk.gross_total_paise !== null
      ? Math.round(Number(bk.gross_total_paise) / 100)
      : bk.gross_total !== undefined && bk.gross_total !== null
      ? Number(bk.gross_total)
      : finalSubtotal + gstAmount;
  const tokenPaid =
    bk.token_paid !== undefined && bk.token_paid !== null
      ? Number(bk.token_paid)
      : Number(bk.token_amount || 0);
  const tdsAmount = Number(bk.tds_amount || 0);
  const isCompleted = bk.status === 'completed';
  const remainingBalance =
    bk.remaining_balance_paise !== undefined && bk.remaining_balance_paise !== null && (!isCompleted || bk.booking_source === 'direct')
      ? Math.round(Number(bk.remaining_balance_paise) / 100)
      : bk.remaining_balance !== undefined && bk.remaining_balance !== null
      ? Number(bk.remaining_balance)
      : isCompleted
      ? 0
      : Math.max(0, grossTotal - tokenPaid);
  const netPayable = Math.max(0, remainingBalance - tdsAmount);
  return { isGst, finalSubtotal, gstAmount, grossTotal, tokenPaid, tdsAmount, remainingBalance, netPayable };
}

function getInvoiceFinancials(inv) {
  const finalSubtotal = Math.max(0, Number(inv.subtotal || 0) - Number(inv.discount_amount || 0));
  const gstAmount = Number(inv.gst_amount || 0);
  const grossTotal =
    inv.gross_total !== undefined && inv.gross_total !== null
      ? Number(inv.gross_total)
      : Number(inv.total_amount || finalSubtotal + gstAmount);
  const tokenPaid =
    inv.token_paid !== undefined && inv.token_paid !== null
      ? Number(inv.token_paid)
      : Number(inv.advance_paid || 0);
  const tdsAmount = Number(inv.tds_amount || 0);
  const netPayable =
    inv.net_payable !== undefined && inv.net_payable !== null
      ? Number(inv.net_payable)
      : Math.max(0, grossTotal - tokenPaid - tdsAmount);
  const isPaid = inv.payment_status === 'paid';
  return { finalSubtotal, gstAmount, grossTotal, tokenPaid, tdsAmount, netPayable, isPaid };
}

function renderCreatorHistoryPage() {
  const container = document.getElementById('creatorHistoryContent');
  if (!container || !APP_STATE) return;
  if (typeof ensureThreeMethodDeliverablesSeeded === 'function') {
    ensureThreeMethodDeliverablesSeeded();
  }

  container.innerHTML = `
    <div class="bms-section-row" style="margin-top:0;">
      <div>
        <h1 class="bms-section-title" style="font-size:1.25rem;">My Studio Bookings, Output Deliverables & Invoices</h1>
        <p style="font-size:0.78rem; color:var(--text-secondary);">
          Track your booked studio sessions, settle final balances in-app, and access studio master deliverables.
        </p>
      </div>
      <div style="display:flex; gap:8px; flex-wrap:wrap;">
        <button class="btn btn-emerald" onclick="openCartModal()">
          Cart (${SESSION_CART.length})
        </button>
      </div>
    </div>

    <div class="grid-2">
      <div class="card-box">
        <h2 style="font-size:0.98rem; font-weight:700; margin-bottom:12px;">Studio Session Bookings (${APP_STATE.bookings.length})</h2>
        ${APP_STATE.bookings
          .map((bk) => {
            const st = APP_STATE.studios.find((s) => s.id === bk.studio_id);
            const { finalSubtotal, gstAmount, grossTotal, tokenPaid, tdsAmount, remainingBalance, netPayable } =
              getBookingFinancials(bk);
            const isCompleted = bk.status === 'completed';
            const isDeliveryReady = bk.status === 'delivery_ready';
            const isCheckedIn = bk.status === 'checked_in';
            const isCancelled = bk.status === 'cancelled' || bk.status === 'no_show';
            const potentialPts = Math.max(50, Math.round(grossTotal / 50));
            const mode = bk.delivery_mode || (bk.id === 'bk-102' ? 'browser_file' : bk.id === 'bk-103' ? 'physical_hdd' : 'cloud_link');
            const voucher = isCompleted ? (bk.kdm_key || bk.handoff_voucher || 'EVO-8810') : null;
            const fileLabel = bk.delivery_file_label || (bk.id === 'bk-102' ? 'MadrasNights_Ep3_24bit_WAV_Stems (4.2 GB)' : bk.id === 'bk-103' ? 'Veyil_4K_DI_ProRes4444_Master (310 GB on Client SSD)' : 'Kadaloram_Trailer_Atmos_7.1.4_Master (18.4 GB)');
            const slotSummary = bk.slot_summary || `${bk.room_name ? bk.room_name + ' · ' : ''}${formatHourList(bk.slot_hours)}`;

            let methodBoxHtml = '';
            if (isCheckedIn) {
              methodBoxHtml = `
                <div style="margin-top:8px; padding:10px; border-radius:10px; background:#ecfdf5; border:1px solid #a7f3d0;">
                  <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px;">
                    <span style="font-size:0.74rem; font-weight:800; color:#047857;">
                      ✓ Checked In · Session In Progress
                    </span>
                    <span class="tag" style="background:#fff; color:#047857; border-color:#a7f3d0; font-weight:700;">
                      Output & Final Bill Pending Studio Delivery
                    </span>
                  </div>
                  <div style="font-size:0.72rem; color:#065f46; margin-top:4px;">
                    Your session is underway. Watermarked preview and final balance payment will unlock once the studio delivers output.
                  </div>
                </div>
              `;
            } else if (bk.status === 'requested' || bk.status === 'confirmed') {
              methodBoxHtml = `
                <div style="margin-top:8px; padding:10px; border-radius:10px; background:var(--surface-2); border:1px solid var(--border);">
                  <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px;">
                    <span style="font-size:0.72rem; font-weight:700; color:var(--text-secondary);">
                      ⏳ Awaiting Studio Arrival Check-In
                    </span>
                    <span class="tag" style="background:#fff; font-weight:700; color:var(--text-secondary);">
                      Pay-to-Release Gate Locked
                    </span>
                  </div>
                </div>
              `;
            } else if (!isCancelled && mode === 'cloud_link') {
              methodBoxHtml = `
                <div style="margin-top:8px; padding:10px; border-radius:10px; background:#ecfdf5; border:1px solid #a7f3d0;">
                  <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px;">
                    <span style="font-size:0.7rem; font-weight:800; color:#047857; text-transform:uppercase;">
                      ☁️ Method 1: Cloud Master Link (Google Drive / Frame.io)
                    </span>
                    <span class="tag" style="background:#fff; font-weight:700; color:${isCompleted ? '#047857' : '#b45309'};">
                      ${isCompleted ? t('master_link_active', '✓ Master Link Unlocked') : '🔒 Pay Balance to Unlock Master Link'}
                    </span>
                  </div>
                  <div style="font-size:0.76rem; font-weight:700; margin-top:4px;">${escapeHtml(fileLabel)}</div>
                  <div style="display:flex; gap:6px; flex-wrap:wrap; margin-top:8px;">
                    <a href="${escapeHtml(bk.preview_url || 'https://vimeo.com/showcase/atmos-reel')}" target="_blank" rel="noopener" class="btn btn-ghost" style="padding:4px 9px; font-size:0.72rem; background:#fff;">
                      ${t('watch_preview', '▶ Watch Watermarked Preview')}
                    </a>
                    ${
                      isCompleted && bk.master_url
                        ? `<a href="${escapeHtml(bk.master_url)}" target="_blank" rel="noopener" class="btn btn-emerald" style="padding:4px 10px; font-size:0.72rem;">
                            ${t('download_master', '⬇ Download Master Output →')}
                          </a>`
                        : isDeliveryReady
                        ? `<button type="button" class="btn btn-emerald" style="padding:4px 10px; font-size:0.72rem;" onclick="openPayBalanceModal('${bk.id}')">
                            Pay Balance (₹${remainingBalance.toLocaleString('en-IN')}) to Unlock Master Link →
                          </button>`
                        : ''
                    }
                  </div>
                </div>
              `;
            } else if (!isCancelled && (mode === 'browser_file' || mode === 'evotrap_aes')) {
              methodBoxHtml = `
                <div style="margin-top:8px; padding:10px; border-radius:10px; background:#f5f3ff; border:1px solid #ddd6fe;">
                  <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px;">
                    <span style="font-size:0.7rem; font-weight:800; color:#6d28d9; text-transform:uppercase;">
                      📦 Studio Package + KDM Release Key
                    </span>
                    <span class="tag" style="background:#fff; font-family:var(--font-mono); font-variant-numeric:tabular-nums; font-weight:800; color:${isCompleted ? '#047857' : '#6d28d9'};">
                      KDM Key: ${isCompleted && voucher ? escapeHtml(voucher) : 'EVO-••••-••••-••'}
                    </span>
                  </div>
                  <div style="font-size:0.76rem; font-weight:700; margin-top:4px;">${escapeHtml(fileLabel)}</div>
                  <div style="display:flex; gap:6px; flex-wrap:wrap; margin-top:8px;">
                    ${
                      isDeliveryReady && bk.preview_url
                        ? `<a href="${escapeHtml(bk.preview_url)}" target="_blank" rel="noopener" class="btn btn-ghost" style="padding:4px 9px; font-size:0.72rem; background:#fff;">
                            ${t('watch_preview', '▶ Watch Watermarked Preview')}
                          </a>`
                        : ''
                    }
                    ${
                      isCompleted
                        ? `<button type="button" class="btn btn-emerald" style="padding:4px 10px; font-size:0.72rem;" onclick="openDeliverySimulatorModal('${bk.id}')">
                            🔑 View KDM Key (${escapeHtml(voucher)})
                          </button>`
                        : isDeliveryReady
                        ? `<button type="button" class="btn btn-emerald" style="padding:4px 10px; font-size:0.72rem;" onclick="openPayBalanceModal('${bk.id}')">
                            Pay Balance (₹${remainingBalance.toLocaleString('en-IN')}) to Unlock KDM Key →
                          </button>`
                        : ''
                    }
                  </div>
                </div>
              `;
            } else if (!isCancelled) {
              methodBoxHtml = `
                <div style="margin-top:8px; padding:10px; border-radius:10px; background:#fffbeb; border:1px solid #fde68a;">
                  <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px;">
                    <span style="font-size:0.7rem; font-weight:800; color:#b45309; text-transform:uppercase;">
                      💽 Physical SSD Handoff · Counter QR / KDM Key
                    </span>
                    <span class="tag" style="background:#fff; font-family:var(--font-mono); font-variant-numeric:tabular-nums; font-weight:800; color:${isCompleted ? '#047857' : '#b45309'};">
                      KDM Key: ${isCompleted && voucher ? escapeHtml(voucher) : 'EVO-••••-••••-••'}
                    </span>
                  </div>
                  <div style="font-size:0.76rem; font-weight:700; margin-top:4px;">${escapeHtml(fileLabel)}</div>
                  <div style="display:flex; gap:6px; flex-wrap:wrap; margin-top:8px;">
                    ${
                      isDeliveryReady && bk.preview_url
                        ? `<a href="${escapeHtml(bk.preview_url)}" target="_blank" rel="noopener" class="btn btn-ghost" style="padding:4px 9px; font-size:0.72rem; background:#fff;">
                            ${t('watch_preview', '▶ Watch Watermarked Preview')}
                          </a>`
                        : ''
                    }
                    <button type="button" class="btn btn-ghost" style="padding:4px 10px; font-size:0.72rem; background:#fff; border-color:#fcd34d; color:#92400e; font-weight:700;" onclick="openDeliverySimulatorModal('${bk.id}')">
                      💽 ${isCompleted ? `View KDM Key (${escapeHtml(voucher)})` : 'Open SSD Handoff & Counter QR →'}
                    </button>
                  </div>
                </div>
              `;
            }

            return `
              <div class="row-item" style="flex-direction:column; align-items:stretch;">
                <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:10px; flex-wrap:wrap;">
                  <div style="flex:1; min-width:0;">
                    <div style="font-weight:700; font-size:0.88rem;">
                      ${escapeHtml(bk.creator_project)}
                      <span class="tag" style="margin-left:4px; text-transform:uppercase; color:${isCompleted ? '#047857' : isCheckedIn ? '#047857' : 'var(--gold)'};">${bk.status}</span>
                      ${
                        bk.evotrap_locked && !isCompleted
                          ? `<span class="tag" style="margin-left:4px; background:#fef2f2; color:#b91c1c; border-color:#fca5a5; font-weight:800; font-family:var(--font-mono); font-variant-numeric:tabular-nums;">${t('evotrap_locked', '🔒 EvoTrap Locked')} (${bk.evotrap_file_count || 1} files)</span>`
                          : ''
                      }
                      ${
                        bk.dispute_status === 'open'
                          ? `<span class="tag" style="margin-left:4px; background:#fef2f2; color:#b91c1c; border-color:#fca5a5; font-weight:800;">OPEN DISPUTE · PAYOUT HELD</span>`
                          : ''
                      }
                    </div>
                    <div style="font-size:0.76rem; color:var(--text-secondary); margin-top:2px;">
                      ${escapeHtml(st?.name || '')}${bk.room_name ? ` · <strong>${escapeHtml(bk.room_name)}</strong>` : ''}
                    </div>
                    ${
                      bk.attendee_name || bk.attendee_phone
                        ? `<div style="font-size:0.72rem; color:#0369a1; font-weight:600;">👤 On-Site Attendee: ${escapeHtml(bk.attendee_name || 'Assigned')}${bk.attendee_phone ? ` (${escapeHtml(bk.attendee_phone)})` : ''}</div>`
                        : ''
                    }
                    <div style="font-size:0.74rem; color:var(--text-secondary);">
                      Date: ${bk.booking_date} · ${escapeHtml(slotSummary)} · <span class="mono-num">#${bk.booking_code}</span>
                    </div>
                    <div style="margin-top:4px; display:flex; align-items:center; gap:6px; flex-wrap:wrap;">
                      ${
                        bk.checked_in || isCheckedIn || isDeliveryReady || isCompleted
                          ? `<span class="tag" style="background:#ecfdf5; color:#047857; border-color:#a7f3d0; font-weight:700;">
                              ${t('verified_checkin', '✓ Studio Arrival Verified')} (PIN <span class="mono-num">${escapeHtml(bk.check_in_pin || '7492')}</span>)
                            </span>`
                          : `<span class="tag" style="background:#eff6ff; color:#1d4ed8; border-color:#93c5fd; font-weight:800;">
                              ${t('checkin_pin_label', '📍 Studio Arrival Check-In PIN:')} <strong class="mono-num" style="font-size:0.82rem; margin-left:3px;">${escapeHtml(bk.check_in_pin || '7492')}</strong> ${t('checkin_pin_desc', '(Share at studio desk to start session)')}
                            </span>
                            <button type="button" class="btn btn-ghost" style="padding:3px 8px; font-size:0.7rem; color:#047857; background:#fff; border-color:#a7f3d0; font-weight:700;" onclick="sendCheckInPinViaWhatsApp('${bk.id}')">
                              ${t('send_pin_wa', '📲 Send Check-In PIN via WhatsApp')}
                            </button>`
                      }
                    </div>
                    <div class="mono-num" style="font-size:0.74rem; color:var(--brand); font-weight:600; margin-top:4px;">
                      ${
                        isCompleted
                          ? `✓ 100% Settled (Gross: ₹${grossTotal.toLocaleString('en-IN')}${tdsAmount > 0 ? ` · TDS: -₹${tdsAmount.toLocaleString('en-IN')}` : ''}) · Master & KDM Unlocked`
                          : `Subtotal: ₹${finalSubtotal.toLocaleString('en-IN')}${gstAmount > 0 ? ` + GST: ₹${gstAmount.toLocaleString('en-IN')}` : ''} = Gross: ₹${grossTotal.toLocaleString('en-IN')} · Token Paid: ₹${tokenPaid.toLocaleString('en-IN')} · Balance: ₹${remainingBalance.toLocaleString('en-IN')}`
                      }
                    </div>
                  </div>
                  <div style="display:flex; flex-direction:column; align-items:flex-end; gap:6px;">
                    <div class="mono-num" style="font-weight:800; font-size:0.92rem;">₹${grossTotal.toLocaleString('en-IN')}</div>
                    <div style="display:flex; gap:6px; flex-wrap:wrap; align-items:center;">
                      ${
                        isDeliveryReady
                          ? `<button class="btn btn-emerald" style="padding:5px 10px; font-size:0.72rem;" onclick="openPayBalanceModal('${bk.id}')">
                              Pay Balance (₹${remainingBalance.toLocaleString('en-IN')}) & Earn +${potentialPts}★
                            </button>`
                          : isCheckedIn
                          ? `<span class="tag" style="background:#ecfdf5; color:#047857; border-color:#a7f3d0; font-weight:700;">✓ Checked In · Session In Progress</span>`
                          : ''
                      }
                      <button class="btn btn-ghost" style="padding:5px 9px; font-size:0.72rem;" onclick="openRateStudioModal('${bk.studio_id}', '${bk.id}')">
                        ★ Rate Studio
                      </button>
                      <button class="btn btn-danger-ghost" style="padding:5px 9px; font-size:0.72rem;" onclick="openBookingDisputeModal('${bk.id}')">
                        Report Issue / Dispute
                      </button>
                    </div>
                  </div>
                </div>
                ${methodBoxHtml}
              </div>
            `;
          })
          .join('')}
      </div>

      <div class="card-box">
        <h2 style="font-size:0.98rem; font-weight:700; margin-bottom:12px;">Studio Tax Invoices (${APP_STATE.invoices.length})</h2>
        ${APP_STATE.invoices
          .map((inv) => {
            const { grossTotal, tokenPaid, tdsAmount, netPayable, isPaid } = getInvoiceFinancials(inv);
            const linkedBk = APP_STATE.bookings.find((b) => b.id === inv.booking_id);
            const canPayInApp = !isPaid && linkedBk && linkedBk.status === 'delivery_ready';
            return `
              <div class="row-item">
                <div>
                  <div style="font-weight:700; font-size:0.88rem;">
                    ${inv.invoice_number} — ${escapeHtml(inv.studio_name)}
                    <span class="tag" style="margin-left:4px; text-transform:uppercase; color:${isPaid ? 'var(--brand)' : 'var(--gold)'};">${inv.payment_status}</span>
                  </div>
                  <div style="font-size:0.76rem; color:var(--text-secondary);">
                    ${escapeHtml(inv.project_title)} · ${escapeHtml(inv.room_name)}
                  </div>
                  <div style="font-size:0.74rem; color:var(--text-secondary); margin-top:2px;">
                    Gross: ₹${grossTotal.toLocaleString('en-IN')} · Token Paid: ₹${tokenPaid.toLocaleString('en-IN')}${tdsAmount > 0 ? ` · TDS: ₹${tdsAmount.toLocaleString('en-IN')}` : ''} · ${isPaid ? `Net Settled: ₹${netPayable.toLocaleString('en-IN')}` : `Net Payable: ₹${netPayable.toLocaleString('en-IN')}`}
                  </div>
                </div>
                <div style="display:flex; gap:6px; flex-wrap:wrap;">
                  ${
                    canPayInApp
                      ? `<button class="btn btn-emerald" style="padding:5px 10px; font-size:0.72rem;" onclick="openPayBalanceModal('${inv.booking_id}')">
                          Pay Balance in App
                        </button>`
                      : ''
                  }
                  <button class="btn btn-ghost" style="padding:5px 10px; font-size:0.72rem;" onclick="openPrintableInvoice('${inv.id}')">
                    PDF Invoice
                  </button>
                </div>
              </div>
            `;
          })
          .join('')}
      </div>
    </div>
  `;
}

let ACTIVE_DELIVERY_METHOD_TAB = 'cloud_link';

function generateStrongEvoPassphrase() {
  const chars = '23456789ABCDEFGHJKLMNPQRSTUVWXYZ';
  const seg = (n) => Array.from({ length: n }, () => chars[Math.floor(Math.random() * chars.length)]).join('');
  return `EVO-${seg(4)}-${seg(4)}-${seg(4)}-${seg(4)}`;
}

function ensureThreeMethodDeliverablesSeeded() {
  if (!APP_STATE || !APP_STATE.bookings) return;
  const isPrivileged = SESSION_ROLE === 'studio' || SESSION_ROLE === 'admin';
  APP_STATE.bookings.forEach((bk) => {
    if (bk.id === 'bk-101') {
      bk.check_in_pin = bk.check_in_pin || '7492';
      bk.delivery_mode = bk.delivery_mode || 'cloud_link';
      bk.delivery_file_label = bk.delivery_file_label || 'Kadaloram_Trailer_Atmos_7.1.4_Master (18.4 GB)';
      bk.preview_url = bk.preview_url || 'https://vimeo.com/showcase/atmos-reel';
      if (isPrivileged || bk.status === 'completed') {
        bk.master_url = bk.master_url || 'https://vimeo.com/showcase/atmos-reel';
        bk.handoff_voucher = bk.handoff_voucher || 'EVO-8810-9K4M-7X2W-5B3Q';
      }
    } else if (bk.id === 'bk-102') {
      bk.check_in_pin = bk.check_in_pin || '3815';
      bk.delivery_mode = bk.delivery_mode || 'browser_file';
      bk.delivery_file_label = bk.delivery_file_label || 'MadrasNights_Ep3_24bit_WAV_Stems (4.2 GB)';
      bk.preview_url = bk.preview_url || 'https://vimeo.com/showcase/atmos-reel';
      if (isPrivileged || bk.status === 'completed') {
        bk.master_url = bk.master_url || 'https://vimeo.com/showcase/atmos-reel';
        bk.handoff_voucher = bk.handoff_voucher || 'EVO-4920-3P8Q-5M7K-2N9X';
      }
    } else if (bk.id === 'bk-103') {
      bk.check_in_pin = bk.check_in_pin || '6204';
      bk.delivery_mode = bk.delivery_mode || 'physical_hdd';
      bk.delivery_file_label = bk.delivery_file_label || 'Veyil_4K_DI_ProRes4444_Master (310 GB on Client SSD)';
      bk.preview_url = bk.preview_url || 'https://youtube.com/@chromadi-showreel';
      if (isPrivileged || bk.status === 'completed') {
        bk.master_url = bk.master_url || 'Physical Drive Hand-Off: Client Samsung T7 Shield 2TB SSD';
        bk.handoff_voucher = bk.handoff_voucher || 'EVO-7741-6W2N-9R4K-8P1M';
      }
    } else {
      bk.check_in_pin = bk.check_in_pin || '5190';
    }
  });
}

function resetThreeMethodDemoToPending() {
  if (!APP_STATE || !APP_STATE.bookings) return;
  ensureThreeMethodDeliverablesSeeded();
  APP_STATE.bookings.forEach((bk) => {
    if (bk.id === 'bk-101') {
      bk.status = 'confirmed';
      bk.estimated_amount = 8100;
      bk.advance_paid = 810;
      bk.balance_due = 7290;
      bk.delivery_mode = 'cloud_link';
    } else if (bk.id === 'bk-102') {
      bk.status = 'confirmed';
      bk.estimated_amount = 1800;
      bk.advance_paid = 180;
      bk.balance_due = 1620;
      bk.delivery_mode = 'browser_file';
    } else if (bk.id === 'bk-103') {
      bk.status = 'confirmed';
      bk.estimated_amount = 6000;
      bk.advance_paid = 600;
      bk.balance_due = 5400;
      bk.delivery_mode = 'physical_hdd';
    }
  });
  saveLocalStore(APP_STATE);
  renderAll();
  showToast('Reset all 3 Demo Bookings so you can test Counter QR, Cloud Link, and 14-Char Key Handoff!');
}

async function copyGeneratedVoucher(codeStr) {
  try {
    await navigator.clipboard.writeText(codeStr);
    showToast(`Copied 14-char key (${codeStr}) — paste directly into Keka / 7-Zip (zero typo risk!)`);
  } catch (e) {
    prompt('Copy this auto-generated 14-character release key:', codeStr);
  }
}

function regenerateBookingVoucher(bookingId) {
  const bk = APP_STATE.bookings.find((b) => b.id === bookingId);
  if (!bk) return;
  bk.handoff_voucher = generateStrongEvoPassphrase();
  bk.kdm_key = bk.handoff_voucher;
  saveLocalStore(APP_STATE);
  renderDeliverOutputModalBody(bookingId);
  showToast(`Generated new 20-character KDM key: ${bk.handoff_voucher}`);
}

function openDeliverySimulatorModal(bookingId) {
  ensureThreeMethodDeliverablesSeeded();
  const bk = APP_STATE.bookings.find((b) => b.id === bookingId) || APP_STATE.bookings[0];
  if (!bk) return;

  const { remainingBalance } = getBookingFinancials(bk);
  const isPaid = bk.status === 'completed';
  const canPay = bk.status === 'delivery_ready';
  const voucher = isPaid ? (bk.kdm_key || bk.handoff_voucher || 'EVO-4920-3P8Q-5M') : null;
  const isSSD = bk.delivery_mode === 'physical_hdd';

  const body = document.getElementById('deliverOutputModalBody') || document.getElementById('invoicePrintContent');
  if (!body) return;

  body.innerHTML = `
    <div class="card-box" style="background:${isSSD ? '#fffbeb' : '#f5f3ff'}; border-color:${isSSD ? '#fde68a' : '#ddd6fe'}; box-shadow:none; margin-bottom:12px;">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px;">
        <span style="font-size:0.72rem; font-weight:800; color:${isSSD ? '#b45309' : '#6d28d9'}; text-transform:uppercase;">
          ${isSSD ? '💽 Physical SSD Counter QR or 14-Char Key Handoff' : '📦 Cloud / WhatsApp Package + 14-Char Release Key'}
        </span>
        <span class="tag" style="background:#fff; font-weight:800; color:${isPaid ? '#047857' : '#b45309'};">
          ${isPaid ? '✓ Final Bill Settled' : `Final Balance Due: ₹${remainingBalance.toLocaleString('en-IN')}`}
        </span>
      </div>
      <div style="font-weight:800; font-size:0.9rem; margin-top:4px;">
        ${escapeHtml(bk.delivery_file_label || 'Studio Master Package')}
      </div>
      <div style="font-size:0.74rem; color:var(--text-secondary); margin-top:2px;">
        Booking #${bk.booking_code} · Arrival Check-In PIN: <strong>${escapeHtml(bk.check_in_pin || '7492')}</strong>
      </div>
    </div>

    ${
      isSSD && !isPaid
        ? `<div class="card-box" style="background:#ecfdf5; border-color:#a7f3d0; box-shadow:none; margin-bottom:12px;">
            <div style="font-size:0.72rem; font-weight:800; color:#047857; text-transform:uppercase;">
              ⚡ Recommended In-Studio Fast Track (Saves 2+ Hours of Archiving 310 GB)
            </div>
            <div style="font-size:0.78rem; color:#065f46; margin-top:3px;">
              Standing at the studio desk? Click <strong>Pay Final Bill Now</strong> below via UPI QR so the engineer can copy the raw 310 GB folder straight to your SSD without waiting to archive it!
            </div>
          </div>`
        : ''
    }

    <div class="card-box" style="background:var(--surface-2); box-shadow:none; margin-bottom:12px;">
      <div style="font-size:0.74rem; font-weight:800; text-transform:uppercase; color:var(--text-secondary); margin-bottom:6px;">
        Step 1: Server-Gated 14-Character Release Key Status
      </div>
      ${
        isPaid
          ? `<div style="padding:10px; border-radius:8px; background:#ecfdf5; border:1px solid #a7f3d0; font-size:0.8rem; color:#065f46; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
              <div>
                ✅ <strong>Final Bill Settled!</strong> App-Generated 14-Char Key:
                <span class="mono-num" style="font-size:0.95rem; font-weight:800; background:#fff; padding:2px 8px; border-radius:6px; margin-left:4px; border:1px solid #6ee7b7;">${voucher}</span>
              </div>
              <button type="button" class="btn btn-ghost" style="padding:3px 8px; font-size:0.7rem; background:#fff;" onclick="copyGeneratedVoucher('${voucher}')">
                Copy Key
              </button>
            </div>`
          : `<div style="padding:10px; border-radius:8px; background:#fffbeb; border:1px solid #fde68a; font-size:0.8rem; color:#92400e;">
              ⏳ <strong>Held on Server Until Final Bill Settlement:</strong> <code>EVO-••••-••••-••</code> — Settle the final balance (<strong>₹${remainingBalance.toLocaleString('en-IN')}</strong>) to release the key.
            </div>`
      }
    </div>

    <div class="form-row">
      <label>Step 2: Enter 14-Character Key to Verify Master Deliverable</label>
      <div style="display:flex; gap:8px;">
        <input
          type="text"
          id="simVoucherInput"
          class="field"
          value="${isPaid ? voucher : ''}"
          placeholder="Try typing EVO-1111 before paying, or pay to auto-fill!"
          style="font-family:var(--font-mono); font-variant-numeric:tabular-nums; font-weight:800; font-size:0.9rem;"
        />
        <button type="button" class="btn btn-emerald" onclick="verifySimulatorVoucher('${bk.id}')">
          Verify →
        </button>
      </div>
    </div>

    <div id="simVoucherResultBox" style="margin-top:10px;"></div>

    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-top:14px; padding-top:12px; border-top:1px solid var(--border);">
      <div style="display:flex; gap:6px; flex-wrap:wrap;">
        <button type="button" class="btn btn-ghost" style="font-size:0.72rem; padding:5px 9px;" onclick="openDeliverySimulatorModal('bk-102')">
          Test Method 2 (Package)
        </button>
        <button type="button" class="btn btn-ghost" style="font-size:0.72rem; padding:5px 9px;" onclick="openDeliverySimulatorModal('bk-103')">
          Test Method 3 (Physical SSD)
        </button>
      </div>
      ${
        canPay
          ? `<button type="button" class="btn btn-emerald" onclick="closeModal('deliverOutputModal'); openPayBalanceModal('${bk.id}');">
              Pay Final Bill (₹${remainingBalance.toLocaleString('en-IN')}) Now →
            </button>`
          : `<button type="button" class="btn btn-ghost" onclick="closeModal('deliverOutputModal')">Done</button>`
      }
    </div>
  `;

  document.getElementById('deliverOutputModal')?.classList.add('open');
}

function verifySimulatorVoucher(bookingId) {
  const bk = APP_STATE.bookings.find((b) => b.id === bookingId);
  const entered = (document.getElementById('simVoucherInput')?.value || '').trim().toUpperCase();
  const box = document.getElementById('simVoucherResultBox');
  if (!bk || !box) return;

  const expected = (bk.handoff_voucher || 'EVO-4920-3P8Q-5M').toUpperCase();
  if (entered === expected) {
    box.innerHTML = `
      <div style="padding:12px; border-radius:10px; background:#ecfdf5; border:1px solid #a7f3d0; color:#065f46; font-size:0.8rem;">
        <div style="font-weight:800; font-size:0.88rem; margin-bottom:4px;">
          ✅ 14-Character Key Verified (${expected})!
        </div>
        <div style="margin-bottom:6px;">
          <strong>${escapeHtml(bk.delivery_file_label)}</strong> is verified and ready for your NLE / DAW timeline.
        </div>
        <div style="font-family:var(--font-mono); font-variant-numeric:tabular-nums; font-size:0.74rem; background:#fff; padding:8px; border-radius:6px; border:1px solid #a7f3d0;">
          Manifest #${bk.booking_code} · 24-bit WAV / 4K ProRes 4444 Checksum OK
        </div>
      </div>
    `;
  } else {
    box.innerHTML = `
      <div style="padding:12px; border-radius:10px; background:#fffbeb; border:1px solid #fde68a; color:#92400e; font-size:0.8rem;">
        <strong>Key Not Matched:</strong> Entered <code>${escapeHtml(entered || '(empty)')}</code>. Complete the final bill settlement in Evostudio to receive the server-released 14-character key.
      </div>
    `;
  }
}

function openDeliverOutputModal(bookingId, initialMode) {
  ensureThreeMethodDeliverablesSeeded();
  const bk = APP_STATE.bookings.find((b) => b.id === bookingId) || APP_STATE.bookings[0];
  if (!bk) return;
  ACTIVE_DELIVERY_METHOD_TAB = initialMode || bk.delivery_mode || 'cloud_link';
  renderDeliverOutputModalBody(bk.id);
  document.getElementById('deliverOutputModal').classList.add('open');
}

function switchDeliverMethodTab(bookingId, mode) {
  ACTIVE_DELIVERY_METHOD_TAB = mode;
  renderDeliverOutputModalBody(bookingId);
}

async function verifyStudioCheckInPin(bookingId, inputElId) {
  if (typeof ensureThreeMethodDeliverablesSeeded === 'function') {
    ensureThreeMethodDeliverablesSeeded();
  }
  const bk = APP_STATE.bookings.find((b) => b.id === bookingId);
  if (!bk) return;
  const entered = (document.getElementById(inputElId)?.value || '').trim();
  if (!entered) {
    showToast('Please enter the 4-digit Creator Arrival PIN.');
    return;
  }

  try {
    const res = await apiCall('/api/bookings/check-in', {
      booking_id: bookingId,
      pin: entered,
      selected_date: APP_STATE.selected_date,
    });
    if (res && res.bookings) {
      APP_STATE = res;
    } else {
      bk.checked_in = 1;
      if (bk.status === 'requested') bk.status = 'checked_in';
      saveLocalStore(APP_STATE);
    }
    renderAll();
    if (document.getElementById('deliverOutputModal')?.classList.contains('open')) {
      renderDeliverOutputModalBody(bookingId);
    }
    showToast(`✓ Creator Arrival Verified (PIN ${entered})! 10% Token released & false No-Show blocked.`);
  } catch (err) {
    showToast(err.message || `Invalid Check-In PIN (${entered}). Ask the Creator for their 4-digit Arrival PIN.`);
  }
}

function renderDeliverOutputModalBody(bookingId) {
  const bk = APP_STATE.bookings.find((b) => b.id === bookingId);
  const body = document.getElementById('deliverOutputModalBody');
  if (!bk || !body) return;

  const mode = ACTIVE_DELIVERY_METHOD_TAB;
  const minKeyLen = mode === 'browser_file' || mode === 'evotrap_aes' ? 19 : 12;
  if (!bk.handoff_voucher || bk.handoff_voucher.length < minKeyLen) {
    bk.handoff_voucher = generateStrongEvoPassphrase();
    bk.kdm_key = bk.handoff_voucher;
  }
  const voucher = bk.handoff_voucher;
  const { isGst, finalSubtotal, gstAmount, grossTotal, tokenPaid, remainingBalance } = getBookingFinancials(bk);
  const isCheckedIn = Boolean(bk.checked_in || bk.status === 'checked_in' || bk.status === 'delivery_ready' || bk.status === 'completed');

  body.innerHTML = `
    <div class="card-box" style="background:var(--surface-2); box-shadow:none; margin-bottom:12px; padding:10px 12px;">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px;">
        <div style="font-weight:800; font-size:0.88rem;">${escapeHtml(bk.creator_project)}</div>
        ${
          isCheckedIn
            ? `<span class="tag" style="background:#ecfdf5; color:#047857; border-color:#a7f3d0; font-weight:700;">
                ✓ Client Checked In (PIN ${escapeHtml(bk.check_in_pin || '7492')})
              </span>`
            : `<div style="display:flex; align-items:center; gap:6px;">
                <input
                  type="text"
                  id="modalCheckInPin_${bk.id}"
                  class="field"
                  maxlength="4"
                  placeholder="4-Digit PIN"
                  style="width:105px; padding:4px 8px; font-size:0.76rem; font-family:var(--font-mono); font-variant-numeric:tabular-nums; font-weight:800; text-align:center;"
                />
                <button type="button" class="btn btn-emerald" style="padding:4px 10px; font-size:0.72rem;" onclick="verifyStudioCheckInPin('${bk.id}', 'modalCheckInPin_${bk.id}')">
                  Verify Check-In
                </button>
              </div>`
        }
      </div>
      <div style="font-size:0.74rem; color:var(--text-secondary); margin-top:2px;">
        Client: <strong>${escapeHtml(bk.creator_name)}</strong> · Gross Total: <strong>₹${grossTotal.toLocaleString('en-IN')}</strong> (${isGst ? 'incl. 18% GST' : '0% GST'}) · Token Paid: ₹${tokenPaid.toLocaleString('en-IN')} · Balance Due: <strong style="color:var(--brand);">₹${remainingBalance.toLocaleString('en-IN')}</strong>
      </div>
    </div>

    <!-- EDITABLE FINAL SESSION BILL -->
    <div class="card-box" style="background:#fffbeb; border-color:#fde68a; box-shadow:none; margin-bottom:12px; padding:10px 12px;">
      <div style="font-size:0.72rem; font-weight:800; color:#92400e; text-transform:uppercase; margin-bottom:6px;">
        Final Session Bill
      </div>
      <div style="display:grid; grid-template-columns:1fr 1fr; gap:8px;">
        <div>
          <label style="font-size:0.7rem; color:#78350f; font-weight:700;">Subtotal (₹, excl. GST)</label>
          <input type="number" id="delivFinalBillInput" class="field" value="${finalSubtotal}" style="background:#fff; font-weight:800;" />
        </div>
        <div>
          <label style="font-size:0.7rem; color:#78350f; font-weight:700;">Note</label>
          <input type="text" id="delivOvertimeNote" class="field" value="${escapeHtml(bk.overtime_notes || bk.notes || 'Standard call sheet hours')}" style="background:#fff;" />
        </div>
      </div>
      <div style="font-size:0.71rem; color:#92400e; margin-top:6px;">
        Subtotal ₹${finalSubtotal.toLocaleString('en-IN')} + ${isGst ? `18% GST ₹${gstAmount.toLocaleString('en-IN')}` : '0% GST'} = Gross ₹${grossTotal.toLocaleString('en-IN')}
      </div>
    </div>

    <div class="role-tabs" style="margin-bottom:12px;">
      <button type="button" class="role-tab ${mode === 'physical_hdd' ? 'active' : ''}" onclick="switchDeliverMethodTab('${bk.id}', 'physical_hdd')">
        1. Counter Pay (No Lock)
      </button>
      <button type="button" class="role-tab ${mode === 'cloud_link' ? 'active' : ''}" onclick="switchDeliverMethodTab('${bk.id}', 'cloud_link')">
        2. Cloud Link (Remote)
      </button>
      <button type="button" class="role-tab ${mode === 'browser_file' || mode === 'evotrap_aes' ? 'active' : ''}" onclick="switchDeliverMethodTab('${bk.id}', 'browser_file')">
        3. EvoTrap Lock (Drive / SSD)
      </button>
    </div>

    ${
      mode === 'physical_hdd'
        ? `
        <div class="form-row">
          <label>Deliverable Name / Note</label>
          <input type="text" id="delivFileLabel" class="field" value="${escapeHtml(bk.delivery_file_label || '')}" placeholder="e.g. Final Master Mix (WAV + Stems)" />
        </div>
        <div style="font-size:0.76rem; color:var(--text-secondary); background:var(--surface-2); border:1px solid var(--border); border-radius:8px; padding:10px 12px; margin-bottom:10px;">
          Client pays balance in app or at the counter, then copy files directly—no lock or key needed.
        </div>
      `
        : mode === 'cloud_link'
        ? `
        <div class="form-row">
          <label>Deliverable Name</label>
          <input type="text" id="delivFileLabel" class="field" value="${escapeHtml(bk.delivery_file_label || '')}" placeholder="e.g. Final Master Mix (WAV + Stems)" />
        </div>
        <div class="form-row">
          <label>Watermarked Preview URL (Optional)</label>
          <input type="text" id="delivPreviewUrl" class="field" value="${escapeHtml(bk.preview_url || '')}" placeholder="https://vimeo.com/..." />
        </div>
        <div class="form-row">
          <label>Master Download URL (Locked Until Paid)</label>
          <input type="text" id="delivMasterUrl" class="field" value="${escapeHtml(bk.master_url || '')}" placeholder="https://drive.google.com/..." />
        </div>
      `
        : `
        <div class="card-box" style="background:var(--surface-2); border:1px solid var(--border); box-shadow:none; margin-bottom:12px; padding:12px;">
          <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px; margin-bottom:10px;">
            <span style="font-size:0.78rem; font-weight:800; color:var(--text-primary);">Copy &amp; Lock Deliverables to Client Drive</span>
            ${
              bk.evotrap_locked
                ? `<span class="tag" style="background:#ecfdf5; color:#047857; border-color:#a7f3d0; font-weight:700;">
                    🔒 Locked ${escapeHtml(evoTrapModalSourceHandle ? evoTrapModalSourceHandle.name + '_evotrap' : 'folder_evotrap')} (${bk.evotrap_file_count || 1} files)
                  </span>`
                : ''
            }
          </div>

          <div style="display:grid; grid-template-columns:1fr 1fr; gap:8px; margin-bottom:10px;">
            <div style="background:#fff; border:1px solid var(--border); border-radius:8px; padding:8px;">
              <div style="font-size:0.68rem; color:var(--text-secondary); margin-bottom:4px; font-weight:700;">1. SOURCE FOLDER</div>
              <button type="button" class="btn btn-ghost" style="width:100%; padding:6px 8px; font-size:0.74rem;" onclick="evoTrapModalPickSource('${bk.id}')">
                📁 Pick Source Master Folder
              </button>
              <div id="evoTrapModalSourceName" style="font-size:0.7rem; color:#047857; margin-top:4px; font-family:var(--font-mono); font-variant-numeric:tabular-nums; word-break:break-all;">
                ${evoTrapModalSourceHandle ? `✓ ${escapeHtml(evoTrapModalSourceHandle.name)}` : 'Not selected'}
              </div>
            </div>
            <div style="background:#fff; border:1px solid var(--border); border-radius:8px; padding:8px;">
              <div style="font-size:0.68rem; color:var(--text-secondary); margin-bottom:4px; font-weight:700;">2. CLIENT DRIVE</div>
              <button type="button" class="btn btn-ghost" style="width:100%; padding:6px 8px; font-size:0.74rem;" onclick="evoTrapModalPickDest('${bk.id}')">
                💾 Pick Client Drive / Pen Drive
              </button>
              <div id="evoTrapModalDestName" style="font-size:0.7rem; color:var(--brand); margin-top:4px; font-family:var(--font-mono); font-variant-numeric:tabular-nums; word-break:break-all;">
                ${
                  evoTrapModalDestHandle
                    ? `✓ ${escapeHtml(evoTrapModalDestHandle.name)}/${evoTrapModalSourceHandle ? escapeHtml(evoTrapModalSourceHandle.name) + '_evotrap' : '<folder>_evotrap'}/`
                    : 'Not selected'
                }
              </div>
            </div>
          </div>

          <button type="button" id="btnEvoTrapModalExport" class="btn btn-emerald" style="width:100%; padding:8px 12px; font-size:0.78rem; font-weight:800;" onclick="evoTrapModalExportAndLock('${bk.id}')">
            🔒 3. Lock &amp; Copy to Client Drive
          </button>
          <div id="evoTrapModalExportResult" style="display:none; margin-top:8px; padding:8px 10px; border-radius:6px; background:#ecfdf5; border:1px solid #a7f3d0; font-size:0.72rem; color:#047857;"></div>
        </div>

        <div class="form-row">
          <label>Watermarked Preview URL (Optional)</label>
          <input type="text" id="delivPreviewUrl" class="field" value="${escapeHtml(bk.preview_url || '')}" placeholder="https://vimeo.com/..." />
        </div>

        <div class="form-row">
          <label>20-Char Unlock Key</label>
          <div style="display:flex; gap:6px;">
            <input type="text" id="delivVoucherInput" class="field mono-num" value="${escapeHtml(voucher)}" readonly style="font-weight:800; background:var(--surface-2); color:#047857;" />
            <button type="button" class="btn btn-emerald" style="flex-shrink:0;" onclick="copyGeneratedVoucher('${voucher}')">
              📋 Copy Key
            </button>
          </div>
          <div style="margin-top:6px; font-size:0.71rem; color:var(--text-secondary);">
            <a href="/evotrap.html?booking=${encodeURIComponent(bk.id)}" target="_blank" rel="noopener" style="color:var(--brand); text-decoration:underline;">
              Client Unlock Page (/evotrap.html) ↗
            </a>
          </div>
        </div>
      `
    }

    <div style="display:flex; justify-content:flex-end; gap:8px; margin-top:14px;">
      <button type="button" class="btn btn-ghost" onclick="closeModal('deliverOutputModal')">Cancel</button>
      <button type="button" class="btn btn-emerald" onclick="saveStudioDeliverableConfig('${bk.id}')">
        Save Final Bill & Delivery Setup →
      </button>
    </div>
  `;
}

let evoTrapModalSourceHandle = null;
let evoTrapModalDestHandle = null;

function evoTrapBytesToHex(bytes) {
  return Array.from(bytes).map((b) => b.toString(16).padStart(2, '0')).join('');
}

async function evoTrapDeriveAesKey(keyStr, saltBytes) {
  const enc = new TextEncoder();
  const normalizedKey = keyStr.trim().toUpperCase();
  const keyMaterial = await crypto.subtle.importKey(
    'raw',
    enc.encode(normalizedKey),
    { name: 'PBKDF2' },
    false,
    ['deriveKey']
  );
  return await crypto.subtle.deriveKey(
    { name: 'PBKDF2', salt: saltBytes, iterations: 100000, hash: 'SHA-256' },
    keyMaterial,
    { name: 'AES-GCM', length: 256 },
    false,
    ['encrypt', 'decrypt']
  );
}

async function evoTrapCollectFiles(dirHandle, basePath = '') {
  const files = [];
  for await (const [name, handle] of dirHandle.entries()) {
    if (name.startsWith('.')) continue;
    if (name === 'OPEN_TO_UNLOCK.html') continue;
    if (name.toUpperCase() === 'README_EVOTRAP.TXT') continue;
    if (name.toLowerCase().startsWith('evotrap')) continue;
    if (name === 'Thumbs.db' || name === 'desktop.ini' || name === 'ehthumbs.db') continue;
    const relPath = basePath ? `${basePath}/${name}` : name;
    if (handle.kind === 'file') {
      files.push({ relPath, handle });
    } else if (handle.kind === 'directory') {
      const sub = await evoTrapCollectFiles(handle, relPath);
      files.push(...sub);
    }
  }
  return files;
}

async function evoTrapGetOrCreateFileHandle(dirHandle, relPath) {
  const parts = relPath.replace(/\\/g, '/').split('/').filter(Boolean);
  let curr = dirHandle;
  for (let i = 0; i < parts.length - 1; i++) {
    curr = await curr.getDirectoryHandle(parts[i], { create: true });
  }
  return await curr.getFileHandle(parts[parts.length - 1], { create: true });
}

function evoTrapUpdateModalFolderLabels() {
  const srcEl = document.getElementById('evoTrapModalSourceName');
  const dstEl = document.getElementById('evoTrapModalDestName');
  const btnEl = document.getElementById('btnEvoTrapModalExport');
  if (srcEl) {
    srcEl.textContent = evoTrapModalSourceHandle ? `✓ ${evoTrapModalSourceHandle.name}` : 'Not selected';
  }
  if (dstEl) {
    const subName = evoTrapModalSourceHandle ? `${evoTrapModalSourceHandle.name}_evotrap` : '<folder>_evotrap';
    dstEl.textContent = evoTrapModalDestHandle
      ? `✓ ${evoTrapModalDestHandle.name}/${subName}/`
      : `Will create ${subName}/ inside`;
  }
  if (btnEl && !btnEl.disabled) {
    btnEl.textContent = '🔒 3. Lock & Copy to Client Drive';
  }
}

async function evoTrapModalPickSource(bookingId) {
  if (!('showDirectoryPicker' in window)) {
    showToast('File System Access API requires Chrome or Edge desktop browser.');
    return;
  }
  try {
    evoTrapModalSourceHandle = await window.showDirectoryPicker({ mode: 'read' });
    evoTrapUpdateModalFolderLabels();
  } catch (err) {
    if (err.name !== 'AbortError') showToast('Folder selection error: ' + err.message);
  }
}

async function evoTrapModalPickDest(bookingId) {
  if (!('showDirectoryPicker' in window)) {
    showToast('File System Access API requires Chrome or Edge desktop browser.');
    return;
  }
  try {
    evoTrapModalDestHandle = await window.showDirectoryPicker({ mode: 'readwrite' });
    evoTrapUpdateModalFolderLabels();
  } catch (err) {
    if (err.name !== 'AbortError') showToast('Folder selection error: ' + err.message);
  }
}

async function evoTrapModalExportAndLock(bookingId) {
  const bk = APP_STATE.bookings.find((b) => b.id === bookingId);
  if (!bk) return;
  if (!evoTrapModalSourceHandle || !evoTrapModalDestHandle) {
    showToast('Please pick both Source Master Folder and Client SSD / Pen Drive first.');
    return;
  }
  if (await evoTrapModalSourceHandle.isSameEntry(evoTrapModalDestHandle)) {
    showToast('Source Master Folder and Client SSD cannot be the same! EvoTrap never modifies original masters.');
    return;
  }

  let kdmKey = (document.getElementById('delivVoucherInput')?.value || bk.kdm_key || bk.handoff_voucher || '')
    .trim()
    .toUpperCase();
  if (!kdmKey || kdmKey.length < 19) {
    kdmKey = generateStrongEvoPassphrase();
    bk.handoff_voucher = kdmKey;
    bk.kdm_key = kdmKey;
    const inp = document.getElementById('delivVoucherInput');
    if (inp) inp.value = kdmKey;
  }

  const btn = document.getElementById('btnEvoTrapModalExport');
  const resBox = document.getElementById('evoTrapModalExportResult');
  const lockedFolderName = `${evoTrapModalSourceHandle.name}_evotrap`;
  if (btn) {
    btn.disabled = true;
    btn.textContent = `🔒 Encrypting & Exporting to ${lockedFolderName}/...`;
  }
  if (resBox) resBox.style.display = 'none';

  try {
    const newTotal = Number(document.getElementById('delivFinalBillInput')?.value || bk.estimated_amount);
    const lbl = (document.getElementById('delivFileLabel')?.value || bk.delivery_file_label || '').trim();
    const prev = (document.getElementById('delivPreviewUrl')?.value || bk.preview_url || '').trim();
    const note = (document.getElementById('delivOvertimeNote')?.value || '').trim();

    // Sync final bill + KDM key to server first
    const cfgRes = await apiCall('/api/bookings/configure-delivery', {
      booking_id: bk.id,
      delivery_mode: 'browser_file',
      delivery_file_label: lbl,
      preview_url: prev,
      handoff_voucher: kdmKey,
      adjusted_total_amount: newTotal,
      overtime_notes: note,
      selected_date: APP_STATE.selected_date,
    });
    if (cfgRes && cfgRes.bookings) {
      APP_STATE = cfgRes;
    }

    const lockedDestHandle = await evoTrapModalDestHandle.getDirectoryHandle(lockedFolderName, { create: true });
    if (await evoTrapModalSourceHandle.isSameEntry(lockedDestHandle)) {
      throw new Error('Source Master Folder and Destination locked folder cannot be the same.');
    }

    try {
      await lockedDestHandle.getFileHandle('.evotrap_manifest.json');
      throw new Error(`Destination subfolder '${lockedFolderName}' is already locked by EvoTrap. Unlock it or pick another folder.`);
    } catch (chkErr) {
      if (chkErr.name !== 'NotFoundError' && chkErr.message.includes('already locked')) {
        throw chkErr;
      }
    }

    const t0 = performance.now();
    const targetFiles = await evoTrapCollectFiles(evoTrapModalSourceHandle);
    if (targetFiles.length === 0) {
      throw new Error('No target media files found in selected Source Master Folder.');
    }

    const saltBytes = new Uint8Array(16);
    crypto.getRandomValues(saltBytes);
    const saltHex = evoTrapBytesToHex(saltBytes);
    const aesKey = await evoTrapDeriveAesKey(kdmKey, saltBytes);
    const filesMeta = [];

    for (const item of targetFiles) {
      const file = await item.handle.getFile();
      const fileBuf = await file.arrayBuffer();
      const ivBytes = new Uint8Array(12);
      crypto.getRandomValues(ivBytes);
      const cipherBuf = await crypto.subtle.encrypt({ name: 'AES-GCM', iv: ivBytes }, aesKey, fileBuf);
      const combined = new Uint8Array(12 + cipherBuf.byteLength);
      combined.set(ivBytes, 0);
      combined.set(new Uint8Array(cipherBuf), 12);

      const encHandle = await evoTrapGetOrCreateFileHandle(lockedDestHandle, `${item.relPath}.evotrap`);
      const writable = await encHandle.createWritable();
      await writable.write(combined);
      await writable.close();

      filesMeta.push({
        rel_path: item.relPath,
        evotrap_path: `${item.relPath}.evotrap`,
        size: file.size,
        iv: evoTrapBytesToHex(ivBytes),
      });
    }

    const updatedBk = (APP_STATE.bookings || []).find((b) => b.id === bookingId) || bk;
    const studioObj = (APP_STATE.studios || []).find((s) => s.id === updatedBk.studio_id);
    const { remainingBalance } = getBookingFinancials(updatedBk);

    const manifestData = {
      evotrap_version: 2,
      algorithm: 'AES-256-GCM',
      kdf: 'PBKDF2-HMAC-SHA256',
      iterations: 100000,
      salt: saltHex,
      locked_at: new Date().toISOString(),
      source_folder_name: evoTrapModalSourceHandle.name,
      locked_folder_name: lockedFolderName,
      booking_id: updatedBk.id,
      booking_code: updatedBk.booking_code,
      project_title: updatedBk.creator_project,
      studio_name: studioObj ? studioObj.name : 'Partner Studio',
      balance_due: remainingBalance,
      preview_url: updatedBk.preview_url || 'https://vimeo.com/showcase/atmos-reel',
      server_url: window.location.origin,
      file_count: targetFiles.length,
      files: filesMeta,
    };

    const mHandle = await lockedDestHandle.getFileHandle('.evotrap_manifest.json', { create: true });
    const mWritable = await mHandle.createWritable();
    await mWritable.write(JSON.stringify(manifestData, null, 2));
    await mWritable.close();

    const readmeLines = [
      'EvoTrap — Protected Studio Deliverables',
      '========================================',
      `Project: ${updatedBk.creator_project || evoTrapModalSourceHandle.name}`,
      `Booking ID: ${updatedBk.id}`,
      `Booking Code: #${updatedBk.booking_code || updatedBk.id}`,
      `Studio: ${studioObj ? studioObj.name : 'Partner Studio'}`,
      '',
      'These files are encrypted with full-file AES-256-GCM.',
      'To unlock and restore the original master files:',
      `1. Open: ${window.location.origin}/evotrap.html`,
      `2. Select this folder (${lockedFolderName}) and pick a destination folder.`,
      '3. Enter your 20-character KDM release key (or click Auto-Unlock after payment).',
      '',
    ];
    const readmeHandle = await lockedDestHandle.getFileHandle('README_EVOTRAP.txt', { create: true });
    const readmeWritable = await readmeHandle.createWritable();
    await readmeWritable.write(readmeLines.join('\n'));
    await readmeWritable.close();

    await apiCall('/api/evotrap/register-lock', {
      booking_id: updatedBk.id,
      file_count: targetFiles.length,
      release_key: kdmKey,
      manifest_backup: manifestData,
    });

    const elapsedMs = performance.now() - t0;
    updatedBk.evotrap_locked = true;
    updatedBk.evotrap_file_count = targetFiles.length;
    updatedBk.handoff_voucher = kdmKey;
    updatedBk.kdm_key = kdmKey;
    saveLocalStore(APP_STATE);

    if (resBox) {
      resBox.style.display = 'block';
      resBox.innerHTML = `✅ Locked <strong>${escapeHtml(lockedFolderName)} (${targetFiles.length} files)</strong> on <code>${escapeHtml(evoTrapModalDestHandle.name)}</code> in ${elapsedMs.toFixed(1)} ms!`;
    }
    showToast(`Locked ${lockedFolderName} (${targetFiles.length} files)!`);
    renderAll();
  } catch (err) {
    showToast('EvoTrap Export failed: ' + (err.message || err));
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.textContent = '🔒 3. Lock & Copy to Client Drive';
    }
  }
}

async function openEvoTrapDesktopUI(bookingId) {
  const bk = APP_STATE.bookings.find((b) => b.id === bookingId);
  if (!bk) return;

  let kdmKey = (document.getElementById('delivVoucherInput')?.value || bk.kdm_key || bk.handoff_voucher || '')
    .trim()
    .toUpperCase();
  if (!kdmKey || kdmKey.length < 19) {
    kdmKey = generateStrongEvoPassphrase();
    bk.handoff_voucher = kdmKey;
    bk.kdm_key = kdmKey;
    const inp = document.getElementById('delivVoucherInput');
    if (inp) inp.value = kdmKey;
  }

  const mode =
    ACTIVE_DELIVERY_METHOD_TAB === 'browser_file' || ACTIVE_DELIVERY_METHOD_TAB === 'evotrap_aes'
      ? 'browser_file'
      : bk.delivery_mode || 'browser_file';
  const newTotal = Number(document.getElementById('delivFinalBillInput')?.value || bk.estimated_amount);
  const lbl = (document.getElementById('delivFileLabel')?.value || bk.delivery_file_label || '').trim();
  const note = (document.getElementById('delivOvertimeNote')?.value || '').trim();

  const targetUrl = `/evotrap.html?booking=${encodeURIComponent(bk.id)}&key=${encodeURIComponent(kdmKey)}`;
  const popup = window.open('about:blank', '_blank', 'noopener');

  try {
    const res = await apiCall('/api/bookings/configure-delivery', {
      booking_id: bk.id,
      delivery_mode: mode,
      delivery_file_label: lbl,
      handoff_voucher: kdmKey,
      adjusted_total_amount: newTotal,
      overtime_notes: note,
      selected_date: APP_STATE.selected_date,
    });
    if (res && res.bookings) {
      APP_STATE = res;
    } else {
      bk.delivery_mode = mode;
      bk.handoff_voucher = kdmKey;
      bk.kdm_key = kdmKey;
      saveLocalStore(APP_STATE);
    }
    renderAll();
  } catch (err) {
    console.warn('Could not auto-sync delivery config before opening EvoTrap UI:', err);
  }

  if (popup) {
    popup.location.href = targetUrl;
  } else {
    window.open(targetUrl, '_blank', 'noopener');
  }
}

async function saveStudioDeliverableConfig(bookingId) {
  const bk = APP_STATE.bookings.find((b) => b.id === bookingId);
  if (!bk) return;
  const mode = ACTIVE_DELIVERY_METHOD_TAB;
  const newTotal = Number(document.getElementById('delivFinalBillInput')?.value || bk.estimated_amount);
  const note = (document.getElementById('delivOvertimeNote')?.value || '').trim();
  const lbl = (document.getElementById('delivFileLabel')?.value || '').trim();
  const prev = (document.getElementById('delivPreviewUrl')?.value || '').trim();
  const mast = (document.getElementById('delivMasterUrl')?.value || '').trim();
  const vc = (document.getElementById('delivVoucherInput')?.value || '').trim();

  try {
    const res = await apiCall('/api/bookings/configure-delivery', {
      booking_id: bookingId,
      delivery_mode: mode,
      delivery_file_label: lbl,
      preview_url: prev,
      master_url: mast,
      handoff_voucher: vc,
      adjusted_total_amount: newTotal,
      overtime_notes: note,
      selected_date: APP_STATE.selected_date,
    });
    if (res && res.bookings) {
      APP_STATE = res;
    } else {
      bk.delivery_mode = mode;
      if (newTotal >= bk.advance_paid) {
        bk.estimated_amount = newTotal;
        bk.balance_due = Math.max(0, newTotal - bk.advance_paid);
      }
      if (note) bk.notes = note;
      if (lbl) bk.delivery_file_label = lbl;
      if (prev) bk.preview_url = prev;
      if (mast) bk.master_url = mast;
      if (vc) {
        bk.handoff_voucher = vc;
        bk.kdm_key = vc;
      }
      saveLocalStore(APP_STATE);
    }
    closeModal('deliverOutputModal');
    renderAll();
    const updatedBk = (APP_STATE.bookings || []).find((b) => b.id === bookingId) || bk;
    showToast(`Saved Final Bill (₹${updatedBk.estimated_amount.toLocaleString('en-IN')}) & delivery setup for #${updatedBk.booking_code}`);
  } catch (err) {
    alert(err.message || 'Could not save delivery setup');
  }
}

// ============================================================================
// PAY REMAINING 90% BALANCE IN-APP & STAR RATING MODALS
// ============================================================================
function setStarRating(stars) {
  ACTIVE_STAR_RATING = stars;
  document.querySelectorAll('.star-btn').forEach((btn) => {
    const val = Number(btn.getAttribute('data-star'));
    btn.classList.toggle('active', val <= stars);
  });
}

function openPayBalanceModal(bookingId) {
  const bk = APP_STATE.bookings.find((b) => b.id === bookingId);
  if (!bk) return;
  const st = APP_STATE.studios.find((s) => s.id === bk.studio_id);
  const { isGst, finalSubtotal: subtotal, gstAmount, grossTotal: grandTotal, tokenPaid, remainingBalance: balanceBeforeTds } =
    getBookingFinancials(bk);
  const slotSummary = bk.slot_summary || `${bk.room_name ? bk.room_name + ' · ' : ''}${formatHourList(bk.slot_hours)}`;
  const ptsToEarn = Math.max(50, Math.round(grandTotal / 50));
  ACTIVE_STAR_RATING = 5;

  const body = document.getElementById('payBalanceModalBody');

  window._updatePayBalanceTds = function() {
    const rateVal = parseFloat(document.getElementById('payBalanceTdsRate')?.value || '0');
    const tdsAmount = rateVal > 0 ? Math.round(subtotal * rateVal) : 0;
    const payableNow = Math.max(0, balanceBeforeTds - tdsAmount);

    const tdsLine = document.getElementById('payBalanceTdsLine');
    if (tdsLine) {
      if (tdsAmount > 0) {
        tdsLine.style.display = 'flex';
        tdsLine.innerHTML = `
          <span>Less: Corporate TDS (${(rateVal * 100).toFixed(0)}% under Sec 194C/J)</span>
          <span>-₹${tdsAmount.toLocaleString('en-IN')}</span>
        `;
      } else {
        tdsLine.style.display = 'none';
      }
    }

    const panBox = document.getElementById('payBalanceTdsPanBox');
    if (panBox) {
      panBox.style.display = rateVal > 0 ? 'block' : 'none';
    }

    const payNowEl = document.getElementById('payBalancePayableNow');
    if (payNowEl) {
      payNowEl.textContent = `₹${payableNow.toLocaleString('en-IN')}`;
    }

    const isHighValue = payableNow > 100000;
    const smartCollectBox = document.getElementById('payBalanceSmartCollectBox');
    const standardUpiBox = document.getElementById('payBalanceStandardUpiBox');
    const payBtn = document.getElementById('payBalanceSubmitBtn');

    if (smartCollectBox && standardUpiBox && payBtn) {
      if (isHighValue) {
        smartCollectBox.style.display = 'block';
        standardUpiBox.style.display = 'none';
        payBtn.textContent = `Confirm Cashfree AutoCollect RTGS Settlement (₹${payableNow.toLocaleString('en-IN')}) →`;
        payBtn.className = 'btn btn-brand';
      } else {
        smartCollectBox.style.display = 'none';
        standardUpiBox.style.display = 'block';
        payBtn.textContent = `Pay ₹${payableNow.toLocaleString('en-IN')} via UPI & Complete →`;
        payBtn.className = 'btn btn-emerald';
      }
    }
  };

  body.innerHTML = `
    <div class="card-box" style="background:var(--surface-2); box-shadow:none; margin-bottom:14px;">
      <div style="font-weight:800; font-size:0.94rem;">${escapeHtml(st?.name || 'Studio Session')} — ${escapeHtml(bk.room_name)}</div>
      <div style="font-size:0.76rem; color:var(--text-secondary); margin-top:2px;">
        Project: <strong>${escapeHtml(bk.creator_project)}</strong> · ${bk.booking_date} (${escapeHtml(slotSummary)})
      </div>
      ${
        bk.overtime_notes
          ? `<div style="font-size:0.72rem; color:#92400e; background:#fffbeb; border:1px solid #fde68a; border-radius:6px; padding:4px 8px; margin-top:6px;">
              <strong>Overtime / Billing Note:</strong> ${escapeHtml(bk.overtime_notes)}
            </div>`
          : ''
      }
      <div style="margin-top:10px; padding-top:8px; border-top:1px solid var(--border); font-size:0.8rem;">
        <div style="display:flex; justify-content:space-between; margin-bottom:4px;">
          <span style="color:var(--text-secondary);">Taxable Session Subtotal</span>
          <strong>₹${subtotal.toLocaleString('en-IN')}</strong>
        </div>
        <div style="display:flex; justify-content:space-between; margin-bottom:4px;">
          <span style="color:var(--text-secondary);">${isGst ? 'GST (18% On Taxable Value)' : 'GST (0% — Bill of Supply)'}</span>
          <strong>₹${gstAmount.toLocaleString('en-IN')}</strong>
        </div>
        <div style="display:flex; justify-content:space-between; margin-bottom:4px; font-weight:700;">
          <span>Grand Total Session Value</span>
          <span>₹${grandTotal.toLocaleString('en-IN')}</span>
        </div>
        <div style="display:flex; justify-content:space-between; margin-bottom:4px; color:var(--brand);">
          <span>Less: 10% Confirmation Token Already Paid</span>
          <span>-₹${tokenPaid.toLocaleString('en-IN')}</span>
        </div>
        <div id="payBalanceTdsLine" style="display:none; justify-content:space-between; margin-bottom:4px; color:#d97706; font-weight:700;">
        </div>
        <div style="display:flex; justify-content:space-between; font-size:0.95rem; font-weight:800; padding-top:6px; border-top:1px solid var(--border);">
          <span>Net Balance Payable Now</span>
          <span id="payBalancePayableNow" style="color:var(--brand);">₹${balanceBeforeTds.toLocaleString('en-IN')}</span>
        </div>
      </div>
    </div>

    <!-- Corporate TDS Deduction Selector -->
    <div class="card-box" style="margin-bottom:14px; background:#f8fafc; border:1px solid #e2e8f0; padding:12px;">
      <div style="font-weight:700; font-size:0.82rem; margin-bottom:6px; display:flex; justify-content:space-between; align-items:center;">
        <span>Corporate / Production TDS Deduction</span>
        <span class="tag" style="font-size:0.65rem;">Sec 194C / 194J</span>
      </div>
      <div class="form-row" style="margin-bottom:8px;">
        <select id="payBalanceTdsRate" class="select-field" style="font-size:0.8rem;" onchange="window._updatePayBalanceTds()">
          <option value="0">Individual / No TDS Deduction (0%)</option>
          <option value="0.02">Section 194C — Production / Contractor (2% TDS on Taxable Subtotal)</option>
          <option value="0.10">Section 194J — Professional / Technical (10% TDS on Taxable Subtotal)</option>
        </select>
      </div>
      <div id="payBalanceTdsPanBox" style="display:none;">
        <div class="form-row" style="margin-bottom:0;">
          <label style="font-size:0.75rem;">Company / Deductor PAN or TAN (Required for TDS Credit):</label>
          <input
            type="text"
            id="payBalanceTdsPan"
            class="field"
            maxlength="10"
            placeholder="e.g. AABCM1234K"
            style="text-transform:uppercase; font-family:var(--font-mono); font-variant-numeric:tabular-nums; font-weight:700; font-size:0.82rem;"
          />
        </div>
        <div style="font-size:0.7rem; color:var(--text-secondary); margin-top:4px;">
          Under CBDT Circular 23/2017, TDS is computed strictly on the base taxable value excluding GST. Deliverable locks will release immediately upon settling the net payable balance.
        </div>
      </div>
    </div>

    <!-- Cashfree AutoCollect vs Standard UPI container -->
    <div id="payBalanceSmartCollectBox" style="display:none; margin-bottom:14px; background:linear-gradient(135deg, #eff6ff 0%, #dbeafe 100%); border:1px solid #93c5fd; border-radius:10px; padding:12px;">
      <div style="display:flex; align-items:center; justify-content:space-between; margin-bottom:6px;">
        <span style="font-size:0.75rem; font-weight:800; color:#1e40af; text-transform:uppercase;">⚡ Cashfree AutoCollect — Virtual Account</span>
        <span class="tag" style="background:#bfdbfe; color:#1e3a8a; border:none; font-weight:700;">RTGS / NEFT / IMPS</span>
      </div>
      <div style="font-size:0.74rem; color:#1e3a8a; margin-bottom:8px;">
        NPCI restricts standard consumer UPI payments to <strong>₹1,00,000 per transaction</strong>. For high-value cinema productions, transfer directly via Corporate NetBanking / RTGS to this unique session escrow account:
      </div>
      <div style="background:#ffffff; border-radius:8px; padding:10px; font-size:0.78rem; border:1px solid #bfdbfe;">
        <div style="display:flex; justify-content:space-between; margin-bottom:3px;">
          <span style="color:var(--text-secondary);">Virtual Account Number:</span>
          <strong style="font-family:var(--font-mono); font-variant-numeric:tabular-nums; letter-spacing:0.04em;">EVO2026${bk.booking_code.replace(/[^A-Za-z0-9]/g, '')}</strong>
        </div>
        <div style="display:flex; justify-content:space-between; margin-bottom:3px;">
          <span style="color:var(--text-secondary);">IFSC Code:</span>
          <strong style="font-family:var(--font-mono); font-variant-numeric:tabular-nums;">YESB0CMSNOC</strong>
        </div>
        <div style="display:flex; justify-content:space-between; margin-bottom:3px;">
          <span style="color:var(--text-secondary);">Beneficiary Name:</span>
          <strong>Evostudio Payments — Client Escrow</strong>
        </div>
        <div style="display:flex; justify-content:space-between;">
          <span style="color:var(--text-secondary);">Escrow Bank:</span>
          <strong>Yes Bank / Cashfree AutoCollect</strong>
        </div>
      </div>
    </div>

    <div id="payBalanceStandardUpiBox" class="bms-club-banner" style="padding:10px 12px; margin-bottom:14px;">
      <div style="font-size:0.76rem; color:#78350f;">
        <strong>Instant EvoClub Reward:</strong> Completing this payment in-app credits <strong>+${ptsToEarn} EvoPoints</strong> to your wallet and issues your official tax invoice / bill of supply automatically!
      </div>
    </div>

    <div class="form-row">
      <label>Rate Your Studio Experience (1 to 5 Stars)</label>
      <div class="star-picker">
        ${[1, 2, 3, 4, 5]
          .map(
            (n) => `
            <button type="button" class="star-btn ${n <= 5 ? 'active' : ''}" data-star="${n}" onclick="setStarRating(${n})">
              ${n} ★
            </button>
          `
          )
          .join('')}
      </div>
    </div>

    <div class="form-row">
      <label>Creator Review Note (Optional)</label>
      <input
        type="text"
        id="payBalanceReviewInput"
        class="field"
        placeholder="e.g., Great acoustic isolation and fast Pro Tools stem bounce!"
      />
    </div>

    <div style="display:flex; justify-content:flex-end; gap:8px; margin-top:16px;">
      <button class="btn btn-ghost" onclick="closeModal('payBalanceModal')">Cancel</button>
      <button id="payBalanceSubmitBtn" class="btn btn-emerald" onclick="submitPayBookingBalance('${bk.id}')">
        Pay ₹${balanceBeforeTds.toLocaleString('en-IN')} via UPI & Complete →
      </button>
    </div>
  `;

  document.getElementById('payBalanceModal').classList.add('open');
  window._updatePayBalanceTds();
}

async function runCashfreeWebCheckout({ purpose, payload, selectedDate }) {
  const orderRes = await apiCall('/api/payments/create-order', {
    purpose,
    ...payload,
  });
  if (!orderRes || !orderRes.ok || !orderRes.payment_session_id) {
    throw new Error(orderRes?.error || 'Could not initialize Cashfree payment order.');
  }
  const { order_id, payment_session_id, cf_env } = orderRes;

  if (typeof Cashfree !== 'function') {
    if (String(payment_session_id).startsWith('session_mock_')) {
      return await apiCall('/api/payments/verify-order', {
        order_id,
        selected_date: selectedDate,
      });
    }
    throw new Error('Cashfree Payment SDK not loaded. Please check your internet connection and reload.');
  }

  const cashfree = Cashfree({ mode: cf_env === 'production' ? 'production' : 'sandbox' });
  const result = await cashfree.checkout({
    paymentSessionId: payment_session_id,
    redirectTarget: '_modal',
  });
  if (result && result.error) {
    throw new Error(result.error.message || 'Payment was cancelled or failed.');
  }

  return await apiCall('/api/payments/verify-order', {
    order_id,
    selected_date: selectedDate,
  });
}

async function submitPayBookingBalance(bookingId) {
  const comment = document.getElementById('payBalanceReviewInput')?.value || '';
  const tdsRate = parseFloat(document.getElementById('payBalanceTdsRate')?.value || '0');
  const tdsPan = (document.getElementById('payBalanceTdsPan')?.value || '').trim().toUpperCase();

  if (tdsRate > 0 && !tdsPan) {
    alert('Please enter your Company / Deductor PAN or TAN to claim TDS deduction credit.');
    return;
  }

  try {
    const data = await runCashfreeWebCheckout({
      purpose: 'balance',
      selectedDate: APP_STATE.selected_date,
      payload: {
        booking_id: bookingId,
        rating: ACTIVE_STAR_RATING,
        review_comment: comment,
        tds_rate: tdsRate,
        tds_pan: tdsPan,
        selected_date: APP_STATE.selected_date,
      },
    });
    closeModal('payBalanceModal');
    APP_STATE = data;
    renderAll();
    const keyMsg = data.unlocked_handoff_voucher ? ` · 🔓 Release Key Unlocked: ${data.unlocked_handoff_voucher}` : '';
    const tdsMsg = data.tds_deducted > 0 ? ` · TDS Deducted: ₹${data.tds_deducted.toLocaleString('en-IN')}` : '';
    showToast(
      `Balance Settled! Credited +${data.points_just_awarded} EvoPoints & saved your ${ACTIVE_STAR_RATING}★ review.${tdsMsg}${keyMsg}`
    );
  } catch (e) {
    alert(e.message || 'Could not process balance payment');
  }
}

function openRateStudioModal(studioId, bookingId = null) {
  const st = APP_STATE.studios.find((s) => s.id === studioId) || APP_STATE.studios[0];
  const bk = bookingId ? APP_STATE.bookings.find((b) => b.id === bookingId) : null;
  ACTIVE_STAR_RATING = 5;

  const body = document.getElementById('rateStudioModalBody');
  body.innerHTML = `
    <div style="margin-bottom:12px;">
      <div style="font-weight:800; font-size:0.95rem;">${escapeHtml(st.name)} (${escapeHtml(st.locality)})</div>
      <div style="font-size:0.75rem; color:var(--text-secondary);">Current Studio Rating: ★ ${st.rating} (${st.review_count} reviews)</div>
    </div>

    <div class="form-row">
      <label>Select Star Rating</label>
      <div class="star-picker">
        ${[1, 2, 3, 4, 5]
          .map(
            (n) => `
            <button type="button" class="star-btn ${n <= 5 ? 'active' : ''}" data-star="${n}" onclick="setStarRating(${n})">
              ${n} ★
            </button>
          `
          )
          .join('')}
      </div>
    </div>

    <div class="form-row">
      <label>Your Name / Production House</label>
      <input type="text" id="rateCreatorName" class="field" value="${escapeHtml(APP_STATE.wallet?.full_name || 'Karthik Subbaraj')}" />
    </div>

    <div class="form-row">
      <label>Project / Film Title</label>
      <input type="text" id="rateProjectTitle" class="field" value="${escapeHtml(bk?.creator_project || 'Feature Film Post Session')}" />
    </div>

    <div class="form-row">
      <label>Your Experience (Acoustics, Engineer, Equipment)</label>
      <input type="text" id="rateCommentInput" class="field" placeholder="e.g., Crystal clear Neumann U87 chain and zero metro noise." />
    </div>

    <div style="display:flex; justify-content:flex-end; gap:8px; margin-top:16px;">
      <button class="btn btn-ghost" onclick="closeModal('rateStudioModal')">Cancel</button>
      <button class="btn btn-emerald" onclick="submitStudioRating('${st.id}', '${bookingId || ''}')">
        Submit ★ Review →
      </button>
    </div>
  `;

  document.getElementById('rateStudioModal').classList.add('open');
}

async function submitStudioRating(studioId, bookingId) {
  const creator_name = document.getElementById('rateCreatorName')?.value || 'Karthik Subbaraj';
  const creator_project = document.getElementById('rateProjectTitle')?.value || 'Post-Production Session';
  const comment =
    document.getElementById('rateCommentInput')?.value ||
    'Excellent acoustics, calibrated monitoring, and smooth workflow.';

  APP_STATE = await apiCall('/api/studios/rate', {
    studio_id: studioId,
    booking_id: bookingId || null,
    creator_name,
    creator_project,
    rating: ACTIVE_STAR_RATING,
    comment,
    selected_date: APP_STATE.selected_date,
  });
  closeModal('rateStudioModal');
  renderAll();
  showToast(`Thank you! Your ${ACTIVE_STAR_RATING}★ review has been published.`);
}

// ============================================================================
// 5. CREATOR VIEW 3: DEDICATED EVOCLUB LOYALTY & PERK PASS PAGE
// ============================================================================
function renderCreatorLoyaltyPage() {
  const container = document.getElementById('creatorLoyaltyContent');
  if (!container || !APP_STATE) return;

  const w = APP_STATE.wallet || { loyalty_points: 620, loyalty_tier: 'Gold' };

  container.innerHTML = `
    <div class="bms-club-banner" style="margin-bottom:20px;">
      <div>
        <div style="font-size:0.72rem; font-weight:800; text-transform:uppercase; color:#92400e;">
          Evostudio <span style="background:#f59e0b; color:#fff; padding:1px 6px; border-radius:4px;">CLUB</span> · ${escapeHtml(w.loyalty_tier)} Member
        </div>
        <div style="font-weight:800; font-size:1.3rem; color:#0f172a; margin-top:4px;">
          ${w.loyalty_points} EvoPoints Available
        </div>
        <div style="font-size:0.78rem; color:#78350f;">
          Earned automatically whenever you pay your 90% session balance in-app or settle a studio GST invoice.
        </div>
      </div>
      <button class="bms-club-btn" onclick="navigateTo('explore')">
        Book & Redeem →
      </button>
    </div>

    <div class="grid-2">
      <div class="card-box">
        <h2 style="font-size:0.98rem; font-weight:700; margin-bottom:12px;">Available Cross-Studio Perk Passes</h2>
        ${APP_STATE.loyalty_perks_catalog
          .map((pk) => {
            const canRedeem = w.loyalty_points >= pk.points_cost;
            return `
              <div class="row-item">
                <div style="flex:1; min-width:0;">
                  <div style="font-weight:700; font-size:0.88rem;">
                    ${escapeHtml(pk.title)}
                    <span class="tag" style="margin-left:4px; color:var(--gold);">${pk.points_cost} pts</span>
                  </div>
                  <div style="font-size:0.76rem; color:var(--text-secondary); margin-top:2px;">
                    ${escapeHtml(pk.description)}
                  </div>
                </div>
                <button class="btn ${canRedeem ? 'btn-emerald' : 'btn-ghost'}" onclick="navigateTo('explore'); showToast('Select green slots at any studio and apply this Perk Pass in your Cart!');">
                  ${canRedeem ? 'Use in Cart →' : `${pk.points_cost} pts`}
                </button>
              </div>
            `;
          })
          .join('')}
      </div>

      <div class="card-box">
        <h2 style="font-size:0.98rem; font-weight:700; margin-bottom:12px;">EvoPoints Activity Ledger</h2>
        ${APP_STATE.loyalty_ledger
          .map(
            (l) => `
            <div class="row-item">
              <div style="flex:1; min-width:0;">
                <div style="font-weight:600; font-size:0.84rem;">${escapeHtml(l.description)}</div>
                <div style="font-size:0.74rem; color:var(--text-secondary);">
                  ${escapeHtml(l.studio_name)} · Ref: ${escapeHtml(l.reference_code)}
                </div>
              </div>
              <strong style="font-size:0.9rem; color:${l.points > 0 ? 'var(--brand)' : 'var(--gold)'};">
                ${l.points > 0 ? `+${l.points}` : l.points} pts
              </strong>
            </div>
          `
          )
          .join('')}
      </div>
    </div>
  `;
}

// ============================================================================
// 6. CREATOR VIEW 4: DEDICATED CREATOR PROFILE, PROJECTS & SAVED STUDIOS
// ============================================================================
function renderCreatorProfilePage() {
  const container = document.getElementById('creatorProfileContent');
  if (!container || !APP_STATE) return;

  const w = APP_STATE.wallet || {};
  const projects = w.projects || [];
  const savedIds = w.saved_studios || [];
  const savedStudios = APP_STATE.studios.filter((s) => savedIds.includes(s.id));

  container.innerHTML = `
    <div class="card-box" style="margin-bottom:18px; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:14px;">
      <div style="display:flex; align-items:center; gap:12px; flex-wrap:wrap;">
        <img
          src="${escapeHtml(w.avatar_url || 'https://images.unsplash.com/photo-1534528741775-53994a69daeb?auto=format&fit=crop&w=400&q=80')}"
          alt="${escapeHtml(w.full_name)}"
          style="width:58px; height:58px; border-radius:50%; object-fit:cover; border:2px solid var(--brand);"
        />
        <div>
          <div style="display:flex; align-items:center; gap:6px; flex-wrap:wrap;">
            <h1 style="font-size:1.18rem; font-weight:800;">${escapeHtml(w.full_name)}</h1>
            <span class="tag" style="background:#fef3c7; color:#92400e; border-color:#f59e0b;">${escapeHtml(w.loyalty_tier)} Creator</span>
          </div>
          <div style="font-size:0.78rem; color:var(--text-secondary); margin-top:2px;">
            ${escapeHtml(w.role_title || 'Filmmaker')} · <strong>${escapeHtml(w.company_or_channel)}</strong>
          </div>
          <p style="font-size:0.76rem; color:var(--text-secondary); margin-top:4px; max-width:540px;">
            ${escapeHtml(w.bio || '')}
          </p>
        </div>
      </div>

      <div style="display:flex; gap:6px; flex-wrap:wrap;">
        <button class="btn btn-ghost" onclick="openEditProfileModal()">Edit Profile</button>
        <button class="btn btn-ghost" onclick="openSupportTicketModal()">Help / Report an Issue</button>
        <button class="btn btn-emerald" onclick="openAddProjectModal()">+ Add Project</button>
        <button class="btn btn-danger-ghost" onclick="logoutToLoginScreen()">Sign Out</button>
      </div>
    </div>

    <div class="grid-2">
      <div class="card-box">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:12px;">
          <h2 style="font-size:0.98rem; font-weight:700;">Active Post-Production Projects (${projects.length})</h2>
          <button class="btn btn-ghost" style="padding:4px 9px; font-size:0.72rem;" onclick="openAddProjectModal()">+ New</button>
        </div>
        ${projects
          .map((p) => {
            const pct = Math.min(100, Math.round(((p.budget_spent || 0) / Math.max(1, p.budget_allocated)) * 100));
            return `
              <div class="row-item" style="flex-direction:column; align-items:stretch; gap:6px;">
                <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:4px;">
                  <div>
                    <div style="font-weight:700; font-size:0.88rem;">${escapeHtml(p.title)}</div>
                    <div style="font-size:0.73rem; color:var(--text-secondary);">${escapeHtml(p.format)} · Delivery: ${escapeHtml(p.delivery_date)}</div>
                  </div>
                  <span class="pill-open" style="font-size:0.66rem;">${escapeHtml(p.stage)}</span>
                </div>
                <div style="display:flex; justify-content:space-between; font-size:0.73rem; color:var(--text-secondary);">
                  <span>Spend: ₹${(p.budget_spent || 0).toLocaleString('en-IN')} / ₹${(p.budget_allocated || 0).toLocaleString('en-IN')} (${pct}%)</span>
                  <a href="#" onclick="navigateTo('explore'); return false;" style="color:var(--brand); font-weight:600;">Book Suite →</a>
                </div>
                <div style="height:5px; background:var(--surface-2); border-radius:99px; overflow:hidden;">
                  <div style="height:100%; width:${pct}%; background:var(--brand);"></div>
                </div>
              </div>
            `;
          })
          .join('')}
      </div>

      <div class="card-box">
        <h2 style="font-size:0.98rem; font-weight:700; margin-bottom:12px;">Saved / Shortlisted Studios (${savedStudios.length})</h2>
        ${
          savedStudios.length === 0
            ? `<p style="font-size:0.8rem; color:var(--text-secondary);">Tap the heart icon on any studio card to shortlist it here.</p>`
            : savedStudios
                .map(
                  (st) => `
              <div class="row-item">
                <div style="display:flex; align-items:center; gap:10px;">
                  ${st.cover_photo ? `<img src="${escapeHtml(st.cover_photo)}" style="width:44px; height:36px; border-radius:6px; object-fit:cover;" />` : `<div style="width:44px; height:36px; border-radius:6px; background:var(--surface-2); border:1px solid var(--border); display:flex; align-items:center; justify-content:center; font-size:0.62rem; font-weight:700; color:var(--text-secondary);">No img</div>`}
                  <div>
                    <div style="font-weight:700; font-size:0.84rem;">${escapeHtml(st.name)}</div>
                    <div style="font-size:0.72rem; color:var(--text-secondary);">${escapeHtml(st.locality)} · ${st.total_available_slots} slots open</div>
                  </div>
                </div>
                <button class="btn btn-ghost" onclick="openStudioShowcaseBySlug('${st.slug}')">Book →</button>
              </div>
            `
                )
                .join('')
        }
      </div>
    </div>

    <div class="card-box" style="margin-top:18px; border-color:#fca5a5; background:linear-gradient(135deg, #fff5f5 0%, #fef2f2 100%);">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px;">
        <div>
          <div style="font-size:0.7rem; font-weight:800; color:#b91c1c; text-transform:uppercase; letter-spacing:0.04em;">Danger Zone</div>
          <div style="font-weight:800; font-size:0.96rem; color:#7f1d1d; margin-top:2px;">Delete Account Permanently</div>
          <div style="font-size:0.76rem; color:#991b1b; margin-top:2px;">
            Permanently remove your creator profile, bookings, EvoPoints, reviews, and support tickets. This cannot be undone.
          </div>
        </div>
        <button type="button" class="btn" style="background:#dc2626; color:#fff; border:1px solid #b91c1c; font-weight:800;" onclick="openDeleteAccountModal('creator')">
          Delete Account
        </button>
      </div>
    </div>
  `;
}

// ============================================================================
// 7. STUDIO PARTNER OS (With 7-Day Multi-Date Calendar Strip, Phone-Bound Studio & Pro Tool Gating)
// ============================================================================
function renderStudioOSPage() {
  const container = document.getElementById('studioOSContent');
  if (!container || !APP_STATE) return;

  const studio = APP_STATE.studios.find((s) => s.id === ACTIVE_STUDIO_ID) || APP_STATE.studios[0];
  if (!studio) return;

  const isFreeTier = studio.subscription_tier === 'free';
  const studioBookings = APP_STATE.bookings.filter((b) => b.studio_id === studio.id);
  const studioInvoices = APP_STATE.invoices.filter((i) => i.studio_id === studio.id);
  const studioPayouts = (APP_STATE.token_payouts || []).filter((p) => p.studio_id === studio.id);

  const totalRevenue = studioInvoices.reduce((acc, i) => acc + i.total_amount, 0);
  const tokenProtectedTotal = studioPayouts.reduce((acc, p) => acc + p.token_amount, 0);

  const calDays = buildSevenDayCalendarStrip(APP_STATE.selected_date);
  const calendarControlStripHtml = `
    <div style="margin-bottom:12px;">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:8px;">
        <div>
          <span style="font-size:0.74rem; font-weight:800; color:var(--text-secondary); text-transform:uppercase;">
            Studio Slot Calendar · Active Date: <strong style="color:var(--brand);">${APP_STATE.selected_date}</strong>
          </span>
        </div>
        <div style="display:flex; align-items:center; gap:6px;">
          <span style="font-size:0.74rem; color:var(--text-secondary);">Jump to date:</span>
          <input
            type="date"
            class="field"
            style="width:auto; padding:4px 8px; font-size:0.75rem; font-weight:700;"
            value="${APP_STATE.selected_date}"
            onchange="onDateChange(this.value)"
          />
        </div>
      </div>
      <div class="cal-strip no-scrollbar">
        ${calDays
          .map(
            (d) => `
            <button type="button" class="cal-day-btn ${d.isActive ? 'active' : ''}" onclick="onDateChange('${d.iso}')">
              <div class="cal-day-dow">${d.dow}</div>
              <div class="cal-day-num">${d.label}</div>
            </button>
          `
          )
          .join('')}
      </div>
    </div>
  `;

  const proLockBannerHtml = isFreeTier
    ? `
      <div class="card-box" style="margin-bottom:16px; background:linear-gradient(135deg, #fffbeb 0%, #fef3c7 100%); border-color:#f59e0b; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px;">
        <div style="max-width:680px;">
          <div style="font-size:0.7rem; font-weight:800; text-transform:uppercase; color:#92400e;">
            Free Plan · 0% Booking Commission · Unlimited Direct Bookings &amp; Calendar
          </div>
          <div style="font-weight:800; font-size:0.98rem; color:#0f172a; margin-top:2px;">
            Unlock Full Studio Management OS with Pro (₹1,499/mo)
          </div>
          <div style="font-size:0.76rem; color:#78350f; margin-top:2px;">
            Your Free Plan includes <strong>Unlimited Direct Bookings, Calendar, Check-In PIN &amp; Counter Pay — 0% booking commission</strong>. Upgrade to <strong>Pro SaaS (₹1,499/mo)</strong> to unlock Pending Payments Ledger, Quotations, GST Invoicing, CA-ready CSV exports &amp; EvoTrap file lock.
          </div>
        </div>
        <button class="btn btn-emerald" style="padding:9px 14px; font-size:0.8rem;" onclick="adminToggleStudioSaaS('${studio.id}', 'free')">
          Upgrade to Pro (₹1,499/mo) →
        </button>
      </div>
    `
    : '';

  const roomsControlHtml = studio.rooms
    .map((rm) => {
      const cells = rm.slot_grid
        .map((sl) => {
          let cls = 'open';
          let stateText = 'Open';
          if (sl.status === 'booked') {
            cls = 'unavailable';
            stateText = 'Booked';
          } else if (sl.status === 'blocked') {
            cls = 'unavailable';
            stateText = sl.locked_by_free_cap ? '12 AM Reset' : 'Blocked';
          } else if (sl.status === 'hold') {
            cls = 'hold';
            stateText = 'Token Hold';
          }
          return `
            <button
              type="button"
              class="slot-cell ${cls}"
              title="Tap to toggle block/open for ${APP_STATE.selected_date}"
              onclick="studioToggleSlotBlock('${studio.id}', '${rm.id}', ${sl.hour})"
            >
              ${sl.display}
              <span class="slot-state">${stateText}</span>
            </button>
          `;
        })
        .join('');

      return `
        <div class="suite-card" style="padding:12px; ${isFreeTier ? 'opacity:0.85;' : ''}">
          <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px; flex-wrap:wrap; gap:6px;">
            <div style="font-weight:700; font-size:0.88rem;">${escapeHtml(rm.name)}</div>
            <span class="pill-open" style="font-size:0.68rem;">${rm.available_slots_count} / 12 open on ${APP_STATE.selected_date}</span>
          </div>
          <div class="slot-matrix">${cells}</div>
        </div>
      `;
    })
    .join('');

  const bookingsSectionHtml = `
    <div class="card-box" style="margin-bottom:18px;">
      <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px; flex-wrap:wrap; gap:6px;">
        <h2 style="font-size:0.96rem; font-weight:700;">${t('studio_os_title', 'Creator Bookings & Studio Arrival Check-In')}</h2>
        <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
          <button class="btn btn-emerald" style="padding:6px 12px; font-size:0.76rem; font-weight:800;" onclick="openDirectBookingModal('${studio.id}')">+ Add Direct Booking</button>
          ${
            isFreeTier
              ? `<span class="tag" style="background:#fef3c7; color:#92400e; border-color:#f59e0b;">🔒 Pro Required for Confirm / No-Show</span>`
              : ''
          }
        </div>
      </div>
      ${
        studioBookings.length === 0
          ? `<p style="font-size:0.8rem; color:var(--text-secondary);">No bookings yet for this facility.</p>`
          : studioBookings
              .map((bk) => {
                const { finalSubtotal, gstAmount, grossTotal, tokenPaid, remainingBalance } = getBookingFinancials(bk);
                const isCheckedIn = Boolean(
                  bk.checked_in || bk.status === 'checked_in' || bk.status === 'delivery_ready' || bk.status === 'completed'
                );
                const slotSummary = bk.slot_summary || `${bk.room_name ? bk.room_name + ' · ' : ''}${formatHourList(bk.slot_hours)}`;
                return `
                  <div class="row-item" style="flex-direction:column; align-items:stretch; gap:8px;">
                    <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:12px; flex-wrap:wrap;">
                      <div class="flex-1 min-w-[240px]" style="flex:1 1 240px; min-width:240px;">
                        <div style="font-weight:700; font-size:0.86rem; display:flex; align-items:center; flex-wrap:wrap; gap:4px;">
                          <span>${escapeHtml(bk.creator_project)}</span>
                          <span class="tag" style="background:${bk.booking_source === 'direct' ? '#dbeafe' : '#f1f5f9'}; color:${bk.booking_source === 'direct' ? '#1d4ed8' : '#475569'}; border-color:${bk.booking_source === 'direct' ? '#93c5fd' : '#cbd5e1'}; font-weight:800; text-transform:uppercase;">${bk.booking_source === 'direct' ? 'DIRECT' : 'MARKETPLACE'}</span>
                          <span class="tag" style="text-transform:uppercase;">S: ${escapeHtml(bk.session_status || bk.status)}</span>
                          <span class="tag" style="text-transform:uppercase; background:${bk.payment_status === 'paid' ? '#ecfdf5' : bk.payment_status === 'overdue' ? '#fef2f2' : '#fffbeb'}; color:${bk.payment_status === 'paid' ? '#047857' : bk.payment_status === 'overdue' ? '#b91c1c' : '#b45309'}; border-color:${bk.payment_status === 'paid' ? '#a7f3d0' : bk.payment_status === 'overdue' ? '#fca5a5' : '#fde68a'};">P: ${escapeHtml(bk.payment_status || 'unpaid')}</span>
                          <span class="tag" style="text-transform:uppercase;">D: ${escapeHtml(bk.delivery_status || 'pending')}</span>
                          ${
                            isCheckedIn
                              ? `<span class="tag" style="background:#ecfdf5; color:#047857; border-color:#a7f3d0; font-weight:700;">✓ Checked In</span>`
                              : ''
                          }
                          ${
                            bk.evotrap_locked && bk.status !== 'completed'
                              ? `<span class="tag" style="background:#fef2f2; color:#b91c1c; border-color:#fca5a5; font-weight:800; font-family:var(--font-mono); font-variant-numeric:tabular-nums;">🔒 EvoTrap Locked (${bk.evotrap_file_count || 1} files)</span>`
                              : ''
                          }
                          ${
                            bk.dispute_status === 'open'
                              ? `<span class="tag" style="background:#fef2f2; color:#b91c1c; border-color:#fca5a5; font-weight:800;">OPEN DISPUTE · PAYOUT HELD</span>`
                              : ''
                          }
                        </div>
                        <div style="font-size:0.74rem; color:var(--text-secondary); margin-top:2px;">
                          ${escapeHtml(bk.creator_name)} (${escapeHtml(bk.creator_phone)})${bk.room_name ? ` · <strong>${escapeHtml(bk.room_name)}</strong>` : ''}
                        </div>
                        ${
                          bk.attendee_name || bk.attendee_phone
                            ? `<div style="font-size:0.72rem; color:#0369a1; font-weight:600; margin-top:1px;">
                                👤 On-Site Attendee: <strong>${escapeHtml(bk.attendee_name || 'Assigned')}</strong>${bk.attendee_phone ? ` (${escapeHtml(bk.attendee_phone)})` : ''}
                              </div>`
                            : ''
                        }
                        <div style="font-size:0.72rem; color:var(--text-secondary);">
                          Date: <strong>${bk.booking_date}</strong> · ${escapeHtml(slotSummary)} · <span class="mono-num">#${bk.booking_code}</span>
                        </div>
                        ${
                          bk.engineer_name
                            ? `<div style="font-size:0.72rem; color:#0369a1; font-weight:600; margin-top:2px;">
                                🎧 Assigned Engineer: <strong>${escapeHtml(bk.engineer_name)}</strong>
                              </div>`
                            : ''
                        }
                        <div class="mono-num" style="font-size:0.72rem; color:var(--brand); font-weight:600; margin-top:2px;">
                          Subtotal: ₹${finalSubtotal.toLocaleString('en-IN')}${gstAmount > 0 ? ` + GST: ₹${gstAmount.toLocaleString('en-IN')}` : ''} = Gross: ₹${grossTotal.toLocaleString('en-IN')} · Paid: ₹${(bk.paid_amount !== undefined ? bk.paid_amount : tokenPaid).toLocaleString('en-IN')} · Balance: ₹${remainingBalance.toLocaleString('en-IN')}
                        </div>
                        ${
                          bk.booking_notes
                            ? `<div style="font-size:0.72rem; color:#475569; margin-top:3px; background:#f8fafc; padding:4px 8px; border-radius:6px; border:1px solid #e2e8f0;">📝 Staff Note: ${escapeHtml(bk.booking_notes)}</div>`
                            : ''
                        }
                        ${
                          (bk.payments || []).length > 0
                            ? `<details style="margin-top:4px; font-size:0.72rem;">
                                <summary style="cursor:pointer; color:#0369a1; font-weight:700;">💳 Payment History (${bk.payments.length})</summary>
                                <div style="margin-top:4px; padding:6px 8px; background:#f8fafc; border-radius:6px; border:1px solid #e2e8f0;">
                                  ${bk.payments
                                    .map(
                                      (pm) => `<div style="display:flex; justify-content:space-between; padding:2px 0; border-bottom:1px dashed #e2e8f0;">
                                        <span><strong>₹${(Number(pm.amount_paise || 0) / 100).toLocaleString('en-IN')}</strong> · ${escapeHtml(String(pm.payment_method || '').toUpperCase())} (${escapeHtml(pm.payment_source || '')})</span>
                                        <span style="color:var(--text-secondary);">${escapeHtml(pm.created_at || '')}</span>
                                      </div>`
                                    )
                                    .join('')}
                                </div>
                              </details>`
                            : ''
                        }
                      </div>
                      <div class="flex flex-wrap items-center gap-2" style="display:flex; gap:6px; flex-wrap:wrap; align-items:center;">
                        ${
                          bk.session_status !== 'cancelled' && bk.payment_status !== 'paid' && remainingBalance > 0
                            ? `<button class="btn btn-emerald" style="padding:6px 10px; font-size:0.74rem;" onclick="openRecordPaymentModal('${bk.id}')">💳 Record Payment</button>`
                            : ''
                        }
                        ${
                          bk.booking_source === 'direct' && bk.session_status === 'scheduled' && CURRENT_USER?.staff_role !== 'engineer'
                            ? `<button class="btn btn-ghost" style="padding:6px 10px; font-size:0.74rem;" onclick="updateBookingTracking('${bk.id}', { action: 'check_in', bypass_pin: true })">✓ Check In</button>`
                            : ''
                        }
                        ${
                          bk.session_status === 'checked_in'
                            ? `<button class="btn btn-ghost" style="padding:6px 10px; font-size:0.74rem;" onclick="updateBookingTracking('${bk.id}', { session_status: 'in_progress' })">▶ Start Session</button>`
                            : ''
                        }
                        ${
                          bk.session_status === 'in_progress'
                            ? `<button class="btn btn-ghost" style="padding:6px 10px; font-size:0.74rem;" onclick="updateBookingTracking('${bk.id}', { session_status: 'completed' })">✓ Complete Session</button>`
                            : ''
                        }
                        ${
                          bk.session_status !== 'cancelled' && bk.session_status !== 'completed'
                            ? `<button class="btn btn-danger-ghost" style="padding:6px 10px; font-size:0.74rem;" onclick="updateBookingTracking('${bk.id}', { session_status: 'cancelled' })">Cancel</button>`
                            : ''
                        }
                        <button class="btn btn-ghost" style="padding:6px 10px; font-size:0.72rem; color:#b91c1c; border-color:#fecaca;" onclick="openBookingDisputeModal('${bk.id}')">Report Issue / Dispute</button>
                        ${
                          isFreeTier
                            ? `<button class="btn btn-ghost" style="font-size:0.7rem;" onclick="adminToggleStudioSaaS('${studio.id}', 'free')">🔒 Upgrade ₹999</button>`
                            : bk.status === 'requested'
                            ? `
                            <button class="btn btn-emerald" style="padding:6px 10px; font-size:0.74rem;" onclick="document.getElementById('rowCheckInPin_${bk.id}')?.focus()">Verify Check-In</button>
                            ${!isCheckedIn ? `<button class="btn btn-danger-ghost" style="padding:6px 10px; font-size:0.74rem;" onclick="updateBookingStatus('${bk.id}', 'no_show')">${t('no_show', 'No-Show')}</button>` : ''}
                          `
                            : bk.status === 'checked_in' || bk.status === 'confirmed'
                            ? `
                            <button class="btn btn-emerald" style="padding:6px 10px; font-size:0.74rem;" onclick="openDeliverOutputModal('${bk.id}')">Deliver Output &amp; Bill</button>
                            <button class="btn btn-ghost" style="padding:6px 10px; font-size:0.74rem;" onclick="openCreateInvoiceModal('${bk.id}')">${t('invoice', 'Invoice')}</button>
                          `
                            : bk.status === 'delivery_ready'
                            ? `
                            <span class="tag" style="background:#fffbeb; color:#b45309; border-color:#fde68a; font-weight:700; padding:5px 10px;">⏳ Awaiting Creator Payment</span>
                            <button class="btn btn-ghost" style="padding:6px 10px; font-size:0.74rem;" onclick="openDeliverOutputModal('${bk.id}')">Edit Output / Bill</button>
                            <button class="btn btn-ghost" style="padding:6px 10px; font-size:0.74rem; color:#047857; border-color:#a7f3d0; background:#f0fdf4; font-weight:700;" onclick="sendWhatsAppPaymentPreviewLink('${bk.id}')" title="Send WhatsApp Payment & Preview link to Creator">📲 ${t('wa_payment_preview', 'WhatsApp Payment & Preview Link')}</button>
                          `
                            : bk.status === 'completed'
                            ? `
                            <span class="pill-open" style="font-size:0.68rem;">✓ Paid &amp; Released</span>
                            <button class="btn btn-ghost" style="padding:6px 10px; font-size:0.74rem;" onclick="openDeliverOutputModal('${bk.id}')">${t('output_settings', '🎬 Output Settings')}</button>
                          `
                            : `<span class="tag" style="text-transform:uppercase;">${bk.status}</span>`
                        }
                      </div>
                    </div>

                    ${
                      !isFreeTier && !isCheckedIn && bk.status !== 'cancelled' && bk.status !== 'no_show'
                        ? `<div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; padding:8px 10px; border-radius:8px; background:var(--surface-2); border:1px solid var(--border);">
                            <span style="font-size:0.73rem; color:var(--text-secondary);">
                              📍 <strong>Client Arrival Check-In:</strong> Enter the Creator's 4-digit PIN when they arrive at the studio desk (releases 10% token &amp; blocks false No-Show):
                            </span>
                            <div style="display:flex; align-items:center; gap:6px;">
                              <input
                                type="text"
                                id="rowCheckInPin_${bk.id}"
                                class="field"
                                maxlength="4"
                                placeholder="4-Digit PIN"
                                style="width:105px; padding:4px 8px; font-size:0.76rem; font-family:var(--font-mono); font-variant-numeric:tabular-nums; font-weight:800; text-align:center; background:#fff;"
                              />
                              <button type="button" class="btn btn-emerald" style="padding:5px 10px; font-size:0.72rem;" onclick="verifyStudioCheckInPin('${bk.id}', 'rowCheckInPin_${bk.id}')">
                                ${t('checkin_verify_btn', 'Verify Check-In →')}
                              </button>
                            </div>
                          </div>`
                        : ''
                    }
                  </div>
                `;
              })
              .join('')
      }
    </div>
  `;

  const invoicesSectionHtml = `
    <div class="card-box" style="margin-bottom:18px;">
      <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px; flex-wrap:wrap; gap:6px;">
        <h2 style="font-size:0.96rem; font-weight:700;">${t('studio_invoices_title', 'Studio GST Invoices')}</h2>
        ${
          isFreeTier
            ? `<button class="btn btn-ghost" style="padding:5px 10px; font-size:0.72rem;" onclick="adminToggleStudioSaaS('${studio.id}', 'free')">🔒 Pro Only (₹1,499/mo)</button>`
            : `<button class="btn btn-emerald" style="padding:5px 10px; font-size:0.72rem;" onclick="openCreateInvoiceModal()">+ New Invoice</button>`
        }
      </div>
      ${
        isFreeTier
          ? `<div style="padding:12px; border-radius:10px; background:var(--surface-2); font-size:0.78rem; color:var(--text-secondary);">
              GST Invoicing and WhatsApp PDF billing are exclusive to <strong>Pro SaaS (₹1,499/mo)</strong> studios.
            </div>`
          : studioInvoices.length === 0
          ? `<p style="font-size:0.8rem; color:var(--text-secondary);">No invoices issued yet.</p>`
          : studioInvoices
              .map((inv) => {
                const { grossTotal, tokenPaid, tdsAmount, netPayable, isPaid } = getInvoiceFinancials(inv);
                const waMsg = encodeURIComponent(
                  `Invoice ${inv.invoice_number} from ${inv.studio_name}\nProject: ${inv.project_title}\nGross: ₹${grossTotal} (Token Paid: ₹${tokenPaid}${tdsAmount > 0 ? ` · TDS: ₹${tdsAmount}` : ''} · Net Payable: ₹${netPayable})`
                );
                return `
                  <div class="row-item">
                    <div style="flex:1; min-width:0;">
                      <div style="font-weight:700; font-size:0.86rem;">
                        ${inv.invoice_number} — ₹${grossTotal.toLocaleString('en-IN')}
                        <span class="tag" style="margin-left:4px; text-transform:uppercase; color:${isPaid ? 'var(--brand)' : 'var(--gold)'};">${inv.payment_status}</span>
                      </div>
                      <div style="font-size:0.74rem; color:var(--text-secondary);">
                        ${escapeHtml(inv.client_name)} · ${escapeHtml(inv.project_title)}
                      </div>
                      <div style="font-size:0.72rem; color:var(--text-secondary);">
                        Token Paid: ₹${tokenPaid.toLocaleString('en-IN')}${tdsAmount > 0 ? ` · TDS: ₹${tdsAmount.toLocaleString('en-IN')}` : ''} · ${isPaid ? `Net Settled: ₹${netPayable.toLocaleString('en-IN')}` : `Net Payable: ₹${netPayable.toLocaleString('en-IN')}`}
                      </div>
                    </div>
                    <div style="display:flex; gap:6px; flex-wrap:wrap;">
                      ${
                        !isPaid
                          ? `<button class="btn btn-emerald" style="padding:5px 9px; font-size:0.72rem;" onclick="markInvoicePaid('${inv.id}')">Mark Paid</button>`
                          : ''
                      }
                      <button class="btn btn-ghost" style="padding:5px 9px; font-size:0.72rem;" onclick="openPrintableInvoice('${inv.id}')">PDF</button>
                      <a href="https://wa.me/${inv.client_phone.replace(/[^0-9]/g, '')}?text=${waMsg}" target="_blank" class="btn btn-ghost" style="padding:5px 9px; font-size:0.72rem;">WhatsApp</a>
                    </div>
                  </div>
                `;
              })
              .join('')
      }
    </div>

    <div class="card-box">
      <h2 style="font-size:0.96rem; font-weight:700; margin-bottom:10px;">${t('studio_payouts_title', 'Bank Transfers (10% Tokens & 90% Settlements)')}</h2>
      ${studioPayouts
        .map(
          (po) => `
          <div class="row-item">
            <div style="flex:1; min-width:0;">
              <div style="font-weight:700; font-size:0.82rem;">
                Payout: ₹${po.token_amount.toLocaleString('en-IN')} (#${po.booking_code})
              </div>
              <div style="font-size:0.72rem; color:var(--text-secondary);">
                ${escapeHtml(po.bank_account_label)}
              </div>
            </div>
            <span class="tag" style="color:${po.status === 'settled_to_studio' ? 'var(--brand)' : 'var(--gold)'};">
              ${po.status === 'settled_to_studio' ? `Settled ✓` : po.scheduled_for}
            </span>
          </div>
        `
        )
        .join('')}
    </div>
  `;

  container.innerHTML = `
    <div class="card-box" style="margin-bottom:14px; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;">
      <div>
        <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
          <h1 style="font-size:1.15rem; font-weight:800;">${escapeHtml(studio.name)}</h1>
          <span class="tag">${escapeHtml(studio.locality)}</span>
          <span class="tag">${escapeHtml(studio.partner_type === 'solo' ? 'Solo Technician' : 'Studio Facility')}</span>
          <span class="tag">${formatStudioRatingHtml(studio, false)}</span>
          ${
            CURRENT_USER?.staff_role === 'engineer'
              ? `<span class="tag" style="background:#e0e7ff; color:#3730a3; border-color:#c7d2fe; font-weight:800;">🎧 Sound Engineer Staff</span>`
              : `<span class="tag" style="background:#fef3c7; color:#92400e; border-color:#fde68a; font-weight:700;">Studio Owner</span>`
          }
        </div>
        <div style="font-size:0.75rem; color:var(--text-secondary); margin-top:2px;">
          Registered Mobile: <strong>${escapeHtml(studio.contact_phone)}</strong> · Bank: ${escapeHtml(studio.bank_account_label)} · Tax Profile: <strong style="color:${studio.gst_registered ? 'var(--brand)' : 'var(--text-secondary)'};">${studio.gst_registered ? `GST Registered (${escapeHtml(studio.gstin || 'Active')})` : 'Bill of Supply (Non-GST)'}</strong>
        </div>
      </div>

      <div style="display:flex; gap:6px; flex-wrap:wrap;">
        <button class="btn btn-ghost" onclick="copyStudioShareUrl('${studio.slug}')">Share URL</button>
        <button class="btn btn-ghost" style="color:#047857; font-weight:700;" onclick="shareStudioOnWhatsApp('${studio.slug}')">📲 ${t('share_studio_wa', 'WhatsApp Share')}</button>
        <button class="btn btn-ghost" onclick="openStudioTaxProfileModal('${studio.id}')">Tax &amp; GST Profile</button>
        ${CURRENT_USER?.staff_role === 'engineer' ? '' : `<button class="btn btn-emerald" style="background:linear-gradient(135deg,#0f172a,#334155); border-color:#334155;" onclick="openStudioProfileModal('${studio.id}')">Edit Profile &amp; Photos</button>`}
        <button class="btn btn-ghost" onclick="openSupportTicketModal()">Help / Support</button>
        ${
          isFreeTier
            ? `<button class="btn btn-emerald" onclick="adminToggleStudioSaaS('${studio.id}', 'free')">${CURRENT_USER?.staff_role === 'engineer' ? 'Upgrade Pro (Owner Only)' : 'Upgrade Pro (₹1,499/mo)'}</button>`
            : `<button class="btn btn-emerald" onclick="openCreateInvoiceModal()">+ GST Invoice</button>`
        }
        <button class="btn btn-danger-ghost" onclick="logoutToLoginScreen()">Sign Out</button>
      </div>
    </div>

    ${proLockBannerHtml}

    <div class="${CURRENT_USER?.staff_role === 'engineer' ? 'grid-2' : 'grid-4'}" style="margin-bottom:16px;">
      <div class="card-box">
        <div style="font-size:0.7rem; color:var(--text-secondary);">Open Slots (${APP_STATE.selected_date.slice(5)})</div>
        <div style="font-size:1.3rem; font-weight:800; color:var(--brand); margin-top:2px;">${studio.total_available_slots}</div>
      </div>
      ${
        CURRENT_USER?.staff_role === 'engineer'
          ? ''
          : `<div class="card-box">
        <div style="font-size:0.7rem; color:var(--text-secondary);">App Payouts</div>
        <div style="font-size:1.3rem; font-weight:800; color:var(--gold); margin-top:2px;">₹${tokenProtectedTotal.toLocaleString('en-IN')}</div>
      </div>`
      }
      <div class="card-box">
        <div style="font-size:0.7rem; color:var(--text-secondary);">Bookings (This Month)</div>
        <div style="font-size:1.3rem; font-weight:800; margin-top:2px;">
          ${studio.monthly_bookings_count || 0}${isFreeTier ? ' (Unlimited)' : ' (Pro)'}
        </div>
      </div>
      ${
        CURRENT_USER?.staff_role === 'engineer'
          ? ''
          : `<div class="card-box">
        <div style="font-size:0.7rem; color:var(--text-secondary);">Total Billed</div>
        <div style="font-size:1.3rem; font-weight:800; color:var(--rose); margin-top:2px;">₹${totalRevenue.toLocaleString('en-IN')}</div>
      </div>`
      }
    </div>

    ${
      STUDIO_SUBTAB === 'bookings'
        ? bookingsSectionHtml
        : STUDIO_SUBTAB === 'pending' && CURRENT_USER?.staff_role !== 'engineer'
        ? renderPendingPaymentsSection(studio)
        : STUDIO_SUBTAB === 'customers'
        ? renderCustomersDirectorySection(studio)
        : STUDIO_SUBTAB === 'quotes'
        ? renderQuotationsSection(studio)
        : STUDIO_SUBTAB === 'reports' && CURRENT_USER?.staff_role !== 'engineer'
        ? renderStudioReportsSection(studio)
        : STUDIO_SUBTAB === 'plan' && CURRENT_USER?.staff_role !== 'engineer'
        ? renderStudioPlanBillingSection(studio)
        : STUDIO_SUBTAB === 'invoices'
        ? invoicesSectionHtml
        : `
          <div class="grid-2">
            <div>
              <div class="card-box" style="margin-bottom:18px;">
                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px; flex-wrap:wrap; gap:6px;">
                  <h2 style="font-size:0.98rem; font-weight:700;">Multi-Date Slot Calendar & 1-Tap Blocker</h2>
                  <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
                    <button class="btn btn-emerald" style="padding:5px 10px; font-size:0.74rem; font-weight:800;" onclick="openDirectBookingModal('${studio.id}')">+ Add Direct Booking</button>
                    <span class="pill-open" style="font-size:0.66rem;">Tap Any Hour to Block/Open</span>
                  </div>
                </div>
                <p style="font-size:0.74rem; color:var(--text-secondary); margin-bottom:10px;">
                  Select any date on the calendar below and tap an hour slot to block or open it for walk-in sessions.
                </p>
                ${calendarControlStripHtml}
                ${roomsControlHtml}
              </div>
              ${bookingsSectionHtml}
            </div>
            <div>
              ${invoicesSectionHtml}
              ${CURRENT_USER?.staff_role !== 'engineer' ? renderTeamEngineersSection(studio) : ''}
            </div>
          </div>
        `
    }
  `;
}

// ============================================================================
// 8. REDESIGNED MODERN SAAS FOUNDER ADMIN CONSOLE (5 Working Tabs + Visual Analytics)
// ============================================================================
function renderAdminOSPage() {
  const container = document.getElementById('adminOSContent');
  if (!container || !APP_STATE) return;

  const payouts = APP_STATE.token_payouts || [];
  const bookings = APP_STATE.bookings || [];
  const studios = APP_STATE.studios || [];
  const reviews = APP_STATE.studio_reviews || [];

  const gbv = bookings.reduce((acc, b) => acc + b.estimated_amount, 0);
  const pendingPayoutsList = payouts.filter((p) => p.status === 'scheduled_t1');
  const pendingEscrow = pendingPayoutsList.reduce((acc, p) => acc + p.token_amount, 0);
  const settledTokens = payouts
    .filter((p) => p.status === 'settled_to_studio')
    .reduce((acc, p) => acc + p.token_amount, 0);
  const proStudiosCount = studios.filter((s) => s.subscription_tier === 'pro_saas').length;
  const freeStudiosCount = studios.length - proStudiosCount;
  const mrr = proStudiosCount * PLATFORM_RULES.pro_monthly_price;

  // Sub-components for the 5 Admin Tabs
  const kpiHeaderHtml = `
    <div class="grid-4" style="margin-bottom:20px;">
      <div class="admin-kpi-card">
        <div class="admin-kpi-top">
          <span>Gross Booking Volume (GMV)</span>
          <span class="pill-open" style="font-size:0.64rem; white-space:nowrap;">${gbv > 0 ? '+24% MoM' : 'LIVE'}</span>
        </div>
        <div class="admin-kpi-val">₹${gbv.toLocaleString('en-IN')}</div>
        <div style="font-size:0.73rem; color:var(--text-secondary);">Across ${bookings.length} studio sessions</div>
      </div>

      <div class="admin-kpi-card">
        <div class="admin-kpi-top">
          <span>Pending Bank Escrow (T+1 & 90%)</span>
          <span class="tag" style="color:var(--gold); white-space:nowrap; padding:2px 7px; font-size:0.64rem;">${pendingPayoutsList.length} Queued</span>
        </div>
        <div class="admin-kpi-val" style="color:var(--gold);">₹${pendingEscrow.toLocaleString('en-IN')}</div>
        <div style="font-size:0.73rem; color:var(--text-secondary);">Ready for NEFT/IMPS settlement</div>
      </div>

      <div class="admin-kpi-card">
        <div class="admin-kpi-top">
          <span>Settled Studio Bank Payouts</span>
          <span class="pill-open" style="font-size:0.64rem;">100% On-Time</span>
        </div>
        <div class="admin-kpi-val" style="color:var(--brand);">₹${settledTokens.toLocaleString('en-IN')}</div>
        <div style="font-size:0.73rem; color:var(--text-secondary);">Transferred to studio bank accounts</div>
      </div>

      <div class="admin-kpi-card">
        <div class="admin-kpi-top">
          <span>Studio SaaS MRR (₹${Number(PLATFORM_RULES.pro_monthly_price || 1499).toLocaleString('en-IN')}/mo)</span>
          <span class="tag">${proStudiosCount} Pro · ${freeStudiosCount} Free</span>
        </div>
        <div class="admin-kpi-val">₹${mrr.toLocaleString('en-IN')}<span style="font-size:0.82rem; font-weight:600; color:var(--text-secondary);">/mo</span></div>
        <div style="font-size:0.73rem; color:var(--text-secondary);">ARR Run-Rate: ₹${(mrr * 12).toLocaleString('en-IN')}/yr</div>
      </div>
    </div>
  `;

  const studioAnalyticsChartHtml = `
    <div class="card-box" style="margin-bottom:20px;">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; margin-bottom:14px;">
        <div>
          <h2 style="font-size:1.02rem; font-weight:800;">Chennai Studio Performance & Slot Utilization Matrix</h2>
          <p style="font-size:0.76rem; color:var(--text-secondary);">
            Live booking revenue, slot occupancy, and SaaS tier status across Chennai post-production hubs.
          </p>
        </div>
        <div style="display:flex; gap:8px;">
          <button class="btn btn-ghost" onclick="switchAdminSubtab('studios')">Manage Studios →</button>
          <button class="btn btn-emerald" onclick="openOnboardStudioModal()">+ Onboard Studio</button>
        </div>
      </div>

      <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(240px, 1fr)); gap:14px;">
        ${studios
          .map((st) => {
            const stBookings = bookings.filter((b) => b.studio_id === st.id);
            const stRev = stBookings.reduce((acc, b) => acc + b.estimated_amount, 0);
            const totalSlots = st.rooms.length * 12;
            const occupiedSlots = Math.max(0, totalSlots - st.total_available_slots);
            const occPct = Math.min(100, Math.round((occupiedSlots / Math.max(1, totalSlots)) * 100));
            const isPro = st.subscription_tier === 'pro_saas';

            return `
              <div style="border:1px solid var(--border); border-radius:12px; padding:12px; background:var(--surface-2);">
                <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:8px;">
                  <div>
                    <div style="font-weight:800; font-size:0.88rem;">${escapeHtml(st.name)}</div>
                    <div style="font-size:0.72rem; color:var(--text-secondary);">${escapeHtml(st.locality)} · ★ ${st.rating} (${st.review_count})</div>
                  </div>
                  <span class="tag" style="background:${isPro ? 'var(--brand-soft)' : '#fef3c7'}; color:${isPro ? 'var(--brand)' : '#92400e'}; border-color:${isPro ? 'var(--brand-border)' : '#f59e0b'};">
                    ${isPro ? 'Pro ₹1,499' : `Free (${st.monthly_bookings_count || 0}/10)`}
                  </span>
                </div>
                <div style="display:flex; justify-content:space-between; font-size:0.75rem; margin-top:10px;">
                  <span>Volume: <strong>₹${stRev.toLocaleString('en-IN')}</strong></span>
                  <span>Occupancy: <strong>${occPct}%</strong> (${occupiedSlots}/${totalSlots} slots)</span>
                </div>
                <div class="admin-bar-track">
                  <div class="admin-bar-fill" style="width:${Math.max(12, occPct)}%;"></div>
                </div>
              </div>
            `;
          })
          .join('')}
      </div>
    </div>
  `;

  const payoutsTabHtml = `
    <div class="card-box" style="margin-bottom:20px;">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; margin-bottom:12px;">
        <div>
          <h2 style="font-size:1.05rem; font-weight:800;">Studio Bank Payout Queue (10% Advances & 90% Final Settlements)</h2>
          <p style="font-size:0.76rem; color:var(--text-secondary);">
            Approve T+1 10% booking tokens and 90% in-app completion payments to transfer funds via NEFT/IMPS.
          </p>
        </div>
        ${
          pendingPayoutsList.length > 0
            ? `<button class="btn btn-emerald" onclick="adminSettleAllPayouts()">
                ✓ Settle All Pending (${pendingPayoutsList.length} · ₹${pendingEscrow.toLocaleString('en-IN')})
              </button>`
            : `<span class="pill-open">All Bank Payouts Settled ✓</span>`
        }
      </div>

      ${payouts
        .map((po) => {
          const isSettled = po.status === 'settled_to_studio';
          return `
            <div class="row-item">
              <div style="flex:1; min-width:0;">
                <div style="font-weight:700; font-size:0.9rem;">
                  ${escapeHtml(po.studio_name)} — <span style="color:var(--brand);">₹${po.token_amount.toLocaleString('en-IN')}</span>
                  <span style="font-size:0.74rem; color:var(--text-secondary); font-weight:500;">(Session Total: ₹${po.session_total.toLocaleString('en-IN')} · #${po.booking_code})</span>
                </div>
                <div style="font-size:0.76rem; color:var(--text-secondary); margin-top:2px;">
                  Destination Bank: <strong>${escapeHtml(po.bank_account_label)}</strong>
                </div>
                <div style="font-size:0.72rem; color:var(--text-secondary);">
                  Creator: ${escapeHtml(po.creator_name)} · UTR/Ref: ${po.payment_ref} · Window: ${po.scheduled_for}
                </div>
                ${
                  po.easy_split_transfer_id || po.route_transfer_id
                    ? `<div style="font-size:0.7rem; color:#1e40af; background:#eff6ff; padding:2px 6px; border-radius:4px; display:inline-block; margin-top:2px;">
                        Cashfree Easy Split: Studio ₹${(po.studio_payout_amount || 0).toLocaleString('en-IN')} · Fee ₹${(po.platform_fee_amount || 0).toLocaleString('en-IN')} (Trf: ${escapeHtml(po.easy_split_transfer_id || po.route_transfer_id)}${po.cashfree_vendor_id ? ` · Vendor: ${escapeHtml(po.cashfree_vendor_id)}` : ''})
                      </div>`
                    : ''
                }
              </div>
              <div>
                ${
                  isSettled
                    ? `<span class="pill-open">Settled to Bank ✓ (${escapeHtml(po.settled_at || 'Done')})</span>`
                    : `<button class="btn btn-emerald" onclick="adminSettlePayout('${po.id}')">Settle to Bank Now →</button>`
                }
              </div>
            </div>
          `;
        })
        .join('')}
    </div>
  `;

  const studiosTabHtml = `
    <div class="card-box" style="margin-bottom:20px;">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; margin-bottom:12px;">
        <div>
          <h2 style="font-size:1.05rem; font-weight:800;">Studio Supply, Verification & SaaS Plan Matrix</h2>
          <p style="font-size:0.76rem; color:var(--text-secondary);">
            Manage studio verification badges, switch between Free Plan (Unlimited Direct Bookings) and Pro SaaS (₹1,499/mo), or onboard new studios.
          </p>
        </div>
        <button class="btn btn-emerald" onclick="openOnboardStudioModal()">+ Onboard New Studio</button>
      </div>

      ${studios
        .map(
          (st) => `
          <div class="row-item">
            <div style="display:flex; align-items:center; gap:12px; flex:1; min-width:0;">
              ${st.cover_photo ? `<img src="${escapeHtml(st.cover_photo)}" style="width:56px; height:42px; border-radius:8px; object-fit:cover; border:1px solid var(--border);" />` : `<div style="width:56px; height:42px; border-radius:8px; border:1px solid var(--border); background:var(--surface-2); display:flex; align-items:center; justify-content:center; font-size:0.62rem; font-weight:700; color:var(--text-secondary);">No img</div>`}
              <div>
                <div style="font-weight:800; font-size:0.9rem;">
                  ${escapeHtml(st.name)} (${escapeHtml(st.locality)})
                  <span style="font-size:0.78rem; margin-left:6px;">${formatStudioRatingHtml(st, false)}</span>
                </div>
                <div style="font-size:0.74rem; color:var(--text-secondary);">
                  Phone: <strong>${escapeHtml(st.contact_phone)}</strong> · URL: evostudio.in/s/${escapeHtml(st.slug)} · ${st.rooms.length} Suites
                </div>
                <div style="font-size:0.72rem; color:var(--text-secondary); margin-top:2px;">
                  ${
                    st.subscription_tier === 'pro_saas'
                      ? '<span style="color:var(--brand); font-weight:700;">Pro SaaS (₹1,499/mo) · All Studio Management Tools Active · Unlimited Bookings</span>'
                      : `<span style="color:#92400e; font-weight:700;">Free Plan · Unlimited Direct Bookings &amp; Calendar · 0% Commission</span>`
                  }
                </div>
                <div style="font-size:0.72rem; margin-top:4px; display:flex; align-items:center; gap:6px; flex-wrap:wrap;">
                  ${
                    st.cashfree_vendor_id && st.cashfree_vendor_status === 'active'
                      ? `<span class="tag" style="background:#ecfdf5; color:#047857; border-color:#a7f3d0; font-weight:700;">Easy Split Active: ${escapeHtml(st.cashfree_vendor_id)}</span>`
                      : st.cashfree_vendor_id && st.cashfree_vendor_status === 'pending'
                      ? `<span class="tag" style="background:#fef3c7; color:#92400e; border-color:#fde68a; font-weight:700;">Easy Split Pending: ${escapeHtml(st.cashfree_vendor_id)}</span>`
                      : `<span class="tag" style="background:#f3f4f6; color:#4b5563; border-color:#e5e7eb; font-weight:600;">Easy Split: Not Linked</span>`
                  }
                </div>
              </div>
            </div>
            <div style="display:flex; gap:6px; flex-wrap:wrap;">
              <button class="btn btn-ghost" style="padding:6px 10px; font-size:0.74rem;" onclick="adminLinkCashfreeVendor('${st.id}', '${escapeHtml(st.cashfree_vendor_id || '').replace(/'/g, "\\'")}', '${escapeHtml(st.cashfree_vendor_status || 'not_linked')}')">
                Link Vendor ID
              </button>
              <button class="btn btn-ghost" style="padding:6px 10px; font-size:0.74rem;" onclick="adminToggleVerifyStudio('${st.id}')">
                ${st.is_verified ? '✓ Verified' : 'Verify Studio'}
              </button>
              <button class="btn ${st.has_pro === false || st.subscription_tier === 'free' ? 'btn-emerald' : 'btn-ghost'}" style="padding:6px 10px; font-size:0.74rem;" onclick="adminSetStudioPlan('${st.id}', 'free', 'active')">Free</button>
              <button class="btn ${st.plan_status === 'trialing' ? 'btn-emerald' : 'btn-ghost'}" style="padding:6px 10px; font-size:0.74rem;" onclick="adminSetStudioPlan('${st.id}', 'pro', 'trialing')">Pro Trial (30d)</button>
              <button class="btn ${st.has_pro && st.plan_status !== 'trialing' ? 'btn-emerald' : 'btn-ghost'}" style="padding:6px 10px; font-size:0.74rem;" onclick="adminSetStudioPlan('${st.id}', 'pro', 'active')">Pro Active</button>
              <button class="btn btn-danger-ghost" style="padding:6px 10px; font-size:0.74rem; color:#b91c1c; border-color:#fca5a5;" onclick="adminDeleteStudio('${st.id}', '${escapeHtml(st.name).replace(/'/g, "\\'")}')">Delete</button>
            </div>
          </div>
        `
        )
        .join('')}
    </div>
  `;

  const bookingsAndReviewsTabHtml = `
    <div class="grid-2">
      <div class="card-box">
        <h2 style="font-size:1.02rem; font-weight:800; margin-bottom:12px;">All Platform Bookings (${bookings.length})</h2>
        ${bookings
          .map((bk) => {
            const st = studios.find((s) => s.id === bk.studio_id);
            const { grossTotal, tokenPaid, remainingBalance } = getBookingFinancials(bk);
            const slotSummary = bk.slot_summary || `${bk.room_name ? bk.room_name + ' · ' : ''}${formatHourList(bk.slot_hours)}`;
            return `
              <div class="row-item">
                <div>
                  <div style="font-weight:700; font-size:0.86rem;">
                    #${bk.booking_code} — ${escapeHtml(bk.creator_project)}
                    <span class="tag" style="margin-left:4px; text-transform:uppercase;">${bk.status}</span>
                    ${
                      bk.dispute_status === 'open'
                        ? `<span class="tag" style="margin-left:4px; background:#fef2f2; color:#b91c1c; border-color:#fca5a5; font-weight:800;">OPEN DISPUTE · PAYOUT HELD</span>`
                        : ''
                    }
                    ${
                      bk.status === 'no_show'
                        ? bk.noshow_gps_verified
                          ? `<span class="tag" style="margin-left:4px; background:#ecfdf5; color:#047857; border-color:#a7f3d0; font-weight:700;">✓ Studio GPS Verified${bk.noshow_distance_m != null ? ` (${bk.noshow_distance_m}m)` : ''}</span>`
                          : `<span class="tag" style="margin-left:4px; background:#fef3c7; color:#92400e; border-color:#fde68a; font-weight:700;">⚠ GPS Unverified (Admin Review)${bk.noshow_distance_m != null ? ` (${bk.noshow_distance_m}m)` : ''}</span>`
                        : ''
                    }
                  </div>
                  <div style="font-size:0.74rem; color:var(--text-secondary);">
                    ${escapeHtml(st?.name || '')}${bk.room_name ? ` · ${escapeHtml(bk.room_name)}` : ''} · ${escapeHtml(bk.creator_name)} (${escapeHtml(bk.creator_phone)})
                  </div>
                  <div style="font-size:0.72rem; color:var(--brand); font-weight:600;">
                    Date: ${bk.booking_date} · ${escapeHtml(slotSummary)} · Gross: ₹${grossTotal.toLocaleString('en-IN')} · Token: ₹${tokenPaid.toLocaleString('en-IN')} · Balance: ₹${remainingBalance.toLocaleString('en-IN')}
                  </div>
                </div>
              </div>
            `;
          })
          .join('')}
      </div>

      <div class="card-box">
        <h2 style="font-size:1.02rem; font-weight:800; margin-bottom:12px;">Verified Creator Reviews (${reviews.length})</h2>
        ${reviews
          .map((rv) => {
            const st = studios.find((s) => s.id === rv.studio_id);
            return `
              <div class="row-item">
                <div>
                  <div style="font-weight:700; font-size:0.86rem;">
                    ${escapeHtml(st?.name || 'Studio')} — <span style="color:var(--gold);">${'★'.repeat(rv.rating)} (${rv.rating}.0)</span>
                  </div>
                  <div style="font-size:0.74rem; color:var(--text-secondary);">
                    By <strong>${escapeHtml(rv.creator_name)}</strong> on "${escapeHtml(rv.creator_project)}"
                  </div>
                  <div style="font-size:0.78rem; margin-top:3px;">"${escapeHtml(rv.comment)}"</div>
                </div>
              </div>
            `;
          })
          .join('')}
      </div>
    </div>
  `;

  const settingsTabHtml = `
    <div class="grid-2">
      <div class="card-box">
        <h2 style="font-size:1.05rem; font-weight:800; margin-bottom:6px;">SaaS Pricing & Free Tier Quota Rules</h2>
        <p style="font-size:0.76rem; color:var(--text-secondary); margin-bottom:14px;">
          Configure platform-wide SaaS subscription pricing, Free Tier booking caps, and 10% Token + 90% In-App settlement rules.
        </p>

        <div class="form-row">
          <label>Studio Pro SaaS Monthly Subscription (₹ / month)</label>
          <input type="number" id="ruleProPrice" class="field" value="${PLATFORM_RULES.pro_monthly_price}" />
        </div>
        <div style="display:grid; grid-template-columns:1fr 1fr; gap:12px;">
          <div class="form-row">
            <label>Free Plan Daily Slot Cap (Hours / Day)</label>
            <input type="number" id="ruleFreeDaily" class="field" value="${PLATFORM_RULES.free_daily_hour_limit}" />
          </div>
          <div class="form-row">
            <label>Free Plan Monthly Cap (Bookings / Month)</label>
            <input type="number" id="ruleFreeMonthly" class="field" value="${PLATFORM_RULES.free_monthly_booking_limit}" />
          </div>
        </div>
        <div style="display:grid; grid-template-columns:1fr 1fr; gap:12px;">
          <div class="form-row">
            <label>Creator Booking Confirmation Token (%)</label>
            <input type="number" id="ruleTokenPct" class="field" value="${PLATFORM_RULES.token_advance_percent}" />
          </div>
          <div class="form-row">
            <label>EvoClub Loyalty Earn Rate (Pts per ₹100)</label>
            <input type="number" id="ruleLoyaltyRate" class="field" value="${PLATFORM_RULES.loyalty_pts_per_100}" />
          </div>
        </div>

        <button class="btn btn-emerald" style="margin-top:8px;" onclick="savePlatformRulesFromAdmin()">
          Save Platform Rules & Apply Live →
        </button>
      </div>

      <div class="card-box">
        <h2 style="font-size:1.05rem; font-weight:800; margin-bottom:10px;">Active Marketplace Policy Summary</h2>
        <div class="row-item">
          <div>
            <div style="font-weight:700; font-size:0.86rem;">Zero Plan Exposure to Creators</div>
            <div style="font-size:0.74rem; color:var(--text-secondary);">Clients never see if a studio is on the Free Tier; only the studio owner sees plan quotas inside Studio Partner OS.</div>
          </div>
          <span class="pill-open">Active ✓</span>
        </div>
        <div class="row-item">
          <div>
            <div style="font-weight:700; font-size:0.86rem;">10% Token Now + 90% In-App Completion Pay</div>
            <div style="font-size:0.74rem; color:var(--text-secondary);">Creators lock slots with a 10% token and can pay the remaining 90% in-app after session wrap to earn EvoPoints and rate the studio.</div>
          </div>
          <span class="pill-open">Active ✓</span>
        </div>
        <div class="row-item">
          <div>
            <div style="font-weight:700; font-size:0.86rem;">Pro-Only Studio Management Tools (₹${PLATFORM_RULES.pro_monthly_price}/mo)</div>
            <div style="font-size:0.74rem; color:var(--text-secondary);">Multi-date manual slot blocking, booking confirmations, and GST invoice PDF generation are gated to Pro SaaS studios.</div>
          </div>
          <span class="pill-open">Active ✓</span>
        </div>
      </div>
    </div>
  `;

  let activeBodyHtml = '';
  if (ADMIN_SUBTAB === 'payouts') {
    activeBodyHtml = payoutsTabHtml;
  } else if (ADMIN_SUBTAB === 'studios') {
    activeBodyHtml = studiosTabHtml;
  } else if (ADMIN_SUBTAB === 'bookings') {
    activeBodyHtml = bookingsAndReviewsTabHtml;
  } else if (ADMIN_SUBTAB === 'settings') {
    activeBodyHtml = settingsTabHtml;
  } else if (ADMIN_SUBTAB === 'support') {
    activeBodyHtml = renderAdminSupportTicketsTab();
  } else {
    activeBodyHtml = `
      ${studioAnalyticsChartHtml}
      <div class="grid-2">
        <div>${payoutsTabHtml}</div>
        <div>${studiosTabHtml}</div>
      </div>
    `;
  }

  container.innerHTML = `
    ${kpiHeaderHtml}
    ${activeBodyHtml}
  `;
}

function savePlatformRulesFromAdmin() {
  PLATFORM_RULES.pro_monthly_price = Number(document.getElementById('ruleProPrice')?.value || 1499);
  PLATFORM_RULES.free_daily_hour_limit = Number(document.getElementById('ruleFreeDaily')?.value || 1);
  PLATFORM_RULES.free_monthly_booking_limit = Number(document.getElementById('ruleFreeMonthly')?.value || 10);
  PLATFORM_RULES.token_advance_percent = Number(document.getElementById('ruleTokenPct')?.value || 10);
  PLATFORM_RULES.loyalty_pts_per_100 = Number(document.getElementById('ruleLoyaltyRate')?.value || 2);
  renderAll();
  showToast(`Platform rules updated! Pro SaaS set to ₹${PLATFORM_RULES.pro_monthly_price}/mo.`);
}

async function adminSettleAllPayouts() {
  APP_STATE = await apiCall('/api/payouts/settle-all', {
    selected_date: APP_STATE.selected_date,
  });
  renderAll();
  showToast('All pending T+1 10% tokens and 90% balance payouts settled to studio bank accounts!');
}

// ============================================================================
// SUPPORT TICKETS (Creator / Studio Partner / Engineer + Founder Admin Inbox)
// ============================================================================
let ADMIN_SUPPORT_TICKETS = [];
let ADMIN_SUPPORT_LOADING = false;

function _supportStatusBadge(status) {
  const s = String(status || 'open').toLowerCase();
  if (s === 'resolved') {
    return `<span class="tag" style="background:#ecfdf5; color:#047857; border-color:#a7f3d0; font-weight:700; text-transform:uppercase;">resolved</span>`;
  }
  if (s === 'in_progress') {
    return `<span class="tag" style="background:#fffbeb; color:#b45309; border-color:#fde68a; font-weight:700; text-transform:uppercase;">in progress</span>`;
  }
  return `<span class="tag" style="background:#eff6ff; color:#1d4ed8; border-color:#bfdbfe; font-weight:700; text-transform:uppercase;">open</span>`;
}

function openSupportTicketModal(prefillBookingCode = '', prefillCategory = 'dispute') {
  const modal = document.getElementById('supportTicketModal');
  if (!modal) {
    showToast('Support modal unavailable on this page.');
    return;
  }
  const catEl = document.getElementById('supCategory');
  const codeEl = document.getElementById('supBookingCode');
  const subEl = document.getElementById('supSubject');
  const msgEl = document.getElementById('supMessage');
  if (catEl && prefillCategory) catEl.value = prefillCategory;
  if (codeEl) codeEl.value = prefillBookingCode || '';
  if (subEl) subEl.value = '';
  if (msgEl) msgEl.value = '';
  modal.classList.add('open');
  loadMySupportTickets();
}

async function loadMySupportTickets() {
  const listEl = document.getElementById('mySupportTicketsList');
  if (!listEl) return;
  listEl.innerHTML = 'Loading tickets...';
  try {
    const token = localStorage.getItem('evostudio_token');
    const headers = token ? { Authorization: `Bearer ${token}` } : {};
    const res = await fetch('/api/support/my-tickets', { headers, credentials: 'same-origin' });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || 'Could not load tickets');
    const tickets = data.tickets || [];
    if (tickets.length === 0) {
      listEl.innerHTML = `<div style="padding:8px 0; color:var(--text-secondary);">No tickets submitted yet.</div>`;
      return;
    }
    listEl.innerHTML = tickets
      .map(
        (tk) => `
        <div style="border:1px solid var(--border); border-radius:8px; padding:8px 10px; margin-bottom:8px; background:var(--surface-2, #f8fafc);">
          <div style="display:flex; justify-content:space-between; align-items:center; gap:6px; flex-wrap:wrap;">
            <strong style="color:var(--text-primary, #0f172a);">${escapeHtml(tk.ticket_code)} · ${escapeHtml(tk.subject)}</strong>
            ${_supportStatusBadge(tk.status)}
          </div>
          <div style="font-size:0.71rem; color:var(--text-secondary); margin-top:2px;">
            ${escapeHtml(tk.category)}${tk.booking_code ? ` · Booking: <span class="mono-num">${escapeHtml(tk.booking_code)}</span>` : ''} · ${escapeHtml(tk.created_at || '')}
          </div>
          <div style="font-size:0.75rem; margin-top:4px; color:var(--text-primary, #1e293b);">${escapeHtml(tk.message)}</div>
          ${
            tk.admin_reply
              ? `<div style="margin-top:6px; padding:6px 8px; border-radius:6px; background:#ecfdf5; border:1px solid #a7f3d0; color:#065f46; font-size:0.74rem;">
                  <strong>Support Reply:</strong> ${escapeHtml(tk.admin_reply)}
                </div>`
              : ''
          }
        </div>
      `
      )
      .join('');
  } catch (e) {
    listEl.innerHTML = `<div style="color:#b91c1c;">${escapeHtml(e.message || 'Failed to load tickets')}</div>`;
  }
}

async function submitSupportTicket() {
  const category = (document.getElementById('supCategory')?.value || 'other').trim();
  const booking_code = (document.getElementById('supBookingCode')?.value || '').trim();
  const subject = (document.getElementById('supSubject')?.value || '').trim();
  const message = (document.getElementById('supMessage')?.value || '').trim();
  if (!subject || !message) {
    showToast('Please enter both a subject and message.');
    return;
  }
  const btn = document.getElementById('supSubmitBtn');
  if (btn) btn.disabled = true;
  try {
    const token = localStorage.getItem('evostudio_token');
    const headers = { 'Content-Type': 'application/json' };
    if (token) headers.Authorization = `Bearer ${token}`;
    const res = await fetch('/api/support/tickets/create', {
      method: 'POST',
      headers,
      credentials: 'same-origin',
      body: JSON.stringify({ category, booking_code, subject, message }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || 'Failed to submit ticket');
    showToast(`Ticket submitted! Reference: ${data.ticket_code}`);
    if (document.getElementById('supSubject')) document.getElementById('supSubject').value = '';
    if (document.getElementById('supMessage')) document.getElementById('supMessage').value = '';
    if (document.getElementById('supBookingCode')) document.getElementById('supBookingCode').value = '';
    await loadMySupportTickets();
  } catch (e) {
    showToast(e.message || 'Failed to submit ticket');
  } finally {
    if (btn) btn.disabled = false;
  }
}

async function fetchAdminSupportTickets(forceRender = false) {
  ADMIN_SUPPORT_LOADING = true;
  if (forceRender) renderAdminOSPage();
  try {
    const token = localStorage.getItem('evostudio_token');
    const headers = token ? { Authorization: `Bearer ${token}` } : {};
    const res = await fetch('/api/admin/support-tickets', { headers, credentials: 'same-origin' });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || 'Failed to load support tickets');
    ADMIN_SUPPORT_TICKETS = data.tickets || [];
  } catch (e) {
    showToast(e.message || 'Could not load support tickets');
  } finally {
    ADMIN_SUPPORT_LOADING = false;
    renderAdminOSPage();
  }
}

function renderAdminSupportTicketsTab() {
  const rows = ADMIN_SUPPORT_TICKETS || [];
  return `
    <div class="card-box">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:14px;">
        <div>
          <h2 style="font-size:1.05rem; font-weight:800;">Support Tickets Inbox (${rows.length})</h2>
          <p style="font-size:0.76rem; color:var(--text-secondary);">Disputes, No-Show claims, refunds, onboarding help, and bug reports from Creators, Studios, and Engineers.</p>
        </div>
        <button type="button" class="btn btn-ghost" onclick="fetchAdminSupportTickets(true)">↻ Refresh Inbox</button>
      </div>
      ${
        ADMIN_SUPPORT_LOADING && rows.length === 0
          ? `<p style="font-size:0.82rem; color:var(--text-secondary);">Loading support tickets...</p>`
          : rows.length === 0
          ? `<p style="font-size:0.82rem; color:var(--text-secondary);">No support tickets yet.</p>`
          : rows
              .map(
                (tk) => `
            <div class="row-item" style="flex-direction:column; align-items:stretch; gap:8px; padding:12px;">
              <div style="display:flex; justify-content:space-between; align-items:flex-start; flex-wrap:wrap; gap:8px;">
                <div>
                  <div style="display:flex; align-items:center; gap:6px; flex-wrap:wrap;">
                    <span class="mono-num" style="font-weight:800; font-size:0.8rem; color:var(--brand);">${escapeHtml(tk.ticket_code)}</span>
                    <strong style="font-size:0.9rem;">${escapeHtml(tk.subject)}</strong>
                    <span class="tag" style="text-transform:uppercase;">${escapeHtml(tk.category)}</span>
                    ${_supportStatusBadge(tk.status)}
                  </div>
                  <div style="font-size:0.74rem; color:var(--text-secondary); margin-top:3px;">
                    From: <strong>${escapeHtml(tk.user_name || 'User')}</strong> (${escapeHtml(tk.user_phone || '')}) · Role: <strong>${escapeHtml(tk.user_role || '')}</strong>
                    ${tk.studio_id ? ` · Studio: <span class="mono-num">${escapeHtml(tk.studio_id)}</span>` : ''}
                    ${tk.booking_code ? ` · Booking: <span class="mono-num">${escapeHtml(tk.booking_code)}</span>` : ''}
                    · ${escapeHtml(tk.created_at || '')}
                  </div>
                </div>
              </div>
              <div style="font-size:0.8rem; background:var(--surface-2, #f8fafc); border:1px solid var(--border); border-radius:8px; padding:8px 10px;">
                ${escapeHtml(tk.message)}
              </div>
              ${
                tk.proof_image_url
                  ? `<div style="margin-top:4px;">
                      <a href="${escapeHtml(tk.proof_image_url)}" target="_blank" rel="noopener" style="display:inline-flex; align-items:center; gap:8px; font-size:0.74rem; color:var(--brand); font-weight:700; text-decoration:none;">
                        <img src="${escapeHtml(tk.proof_image_url)}" alt="Dispute proof" style="width:64px; height:48px; object-fit:cover; border-radius:6px; border:1px solid var(--border);" />
                        <span>View Proof Photo ↗</span>
                      </a>
                    </div>`
                  : ''
              }
              <div style="display:grid; grid-template-columns:160px 1fr auto; gap:8px; align-items:center;">
                <select id="admSupStatus-${escapeHtml(tk.id)}" class="select-field" style="font-size:0.78rem;">
                  <option value="open" ${tk.status === 'open' ? 'selected' : ''}>Open</option>
                  <option value="in_progress" ${tk.status === 'in_progress' ? 'selected' : ''}>In Progress</option>
                  <option value="resolved" ${tk.status === 'resolved' ? 'selected' : ''}>Resolved</option>
                </select>
                <input type="text" id="admSupReply-${escapeHtml(tk.id)}" class="field" style="font-size:0.78rem;" placeholder="Write admin reply..." value="${escapeHtml(tk.admin_reply || '')}" />
                <button type="button" class="btn btn-emerald" style="font-size:0.76rem; padding:8px 12px;" onclick="adminUpdateSupportTicket('${escapeHtml(tk.id)}')">Save Reply</button>
              </div>
            </div>
          `
              )
              .join('')
      }
    </div>
  `;
}

async function adminUpdateSupportTicket(ticketId) {
  const statusEl = document.getElementById(`admSupStatus-${ticketId}`);
  const replyEl = document.getElementById(`admSupReply-${ticketId}`);
  const status = statusEl ? statusEl.value : 'open';
  const admin_reply = replyEl ? replyEl.value.trim() : '';
  try {
    const token = localStorage.getItem('evostudio_token');
    const headers = { 'Content-Type': 'application/json' };
    if (token) headers.Authorization = `Bearer ${token}`;
    const res = await fetch('/api/admin/support-tickets/update', {
      method: 'POST',
      headers,
      credentials: 'same-origin',
      body: JSON.stringify({ id: ticketId, status, admin_reply }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || 'Failed to update ticket');
    showToast(`Ticket ${data.ticket?.ticket_code || ''} updated to ${status}.`);
    await fetchAdminSupportTickets(true);
  } catch (e) {
    showToast(e.message || 'Failed to update ticket');
  }
}

// ============================================================================
// 9. CART, BOOKINGS, INVOICES & MODAL HELPERS
// ============================================================================
function addSelectedSlotsToCart(studioId, roomId, openCheckoutImmediately = false) {
  const studio = APP_STATE.studios.find((s) => s.id === studioId);
  const room = studio?.rooms.find((r) => r.id === roomId);
  if (!studio || !room) return;

  const mode = ROOM_BOOKING_MODE[roomId] || 'hourly';
  let hours = [];
  let subtotal = 0;
  let pricingLabel = '';
  let shiftId = null;
  let shiftName = null;

  if (mode === 'shift') {
    shiftId = SELECTED_SHIFT[roomId];
    if (!shiftId) {
      showToast('Please select a shift preset.');
      return;
    }
    const shift = (room.shifts || APP_STATE.shift_presets || []).find((s) => s.id === shiftId);
    if (!shift || !shift.available) {
      showToast('Selected shift is unavailable or already reserved.');
      return;
    }
    hours = shift.hours;
    subtotal = shift.rate;
    pricingLabel = shift.name;
    shiftName = shift.name;
  } else {
    hours = Array.from(SELECTED_SLOTS[roomId] || []).sort((a, b) => a - b);
    if (hours.length === 0) return;

    if (studio.subscription_tier === 'free' && hours.length > 1) {
      showToast('Online instant booking for this suite is 1 hour per session. Message studio on WhatsApp for multi-hour call sheets.');
      return;
    }

    const pricing = calculateSmartShiftPrice(room, hours.length);
    subtotal = pricing.subtotal;
    pricingLabel = pricing.label;
  }

  const engineerId = SELECTED_ENGINEER[roomId] || null;
  const engObj = (APP_STATE.engineers || []).find((e) => e.id === engineerId);
  const engineerName = engObj ? engObj.name : null;

  SESSION_CART = SESSION_CART.filter(
    (item) => !(item.room_id === room.id && item.slot_date === APP_STATE.selected_date)
  );

  SESSION_CART.push({
    id: `cart-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
    studio_id: studio.id,
    studio_name: studio.name,
    locality: studio.locality,
    room_id: room.id,
    room_name: room.name,
    category: room.category,
    slot_date: APP_STATE.selected_date,
    slot_hours: hours,
    booking_mode: mode,
    shift_id: shiftId,
    shift_name: shiftName,
    engineer_id: engineerId,
    engineer_name: engineerName,
    subtotal: subtotal,
    pricing_label: pricingLabel,
  });

  delete SELECTED_SLOTS[roomId];
  delete SELECTED_SHIFT[roomId];
  saveCartToStorage();
  renderAll();

  if (openCheckoutImmediately) {
    openCartModal();
  } else {
    showToast(`Added ${room.name} (${studio.name}) to Session Cart`);
  }
}

function removeFromCart(cartItemId) {
  SESSION_CART = SESSION_CART.filter((c) => c.id !== cartItemId);
  saveCartToStorage();
  renderHeaderNav();
  renderCartModal();
}

function openCartModal() {
  document.getElementById('cartCreatorName').value = APP_STATE.wallet?.full_name || 'Karthik Subbaraj';
  document.getElementById('cartCreatorPhone').value = APP_STATE.wallet?.phone || '+91 98401 22334';

  const perkSelect = document.getElementById('cartLoyaltyPerk');
  const walletPts = APP_STATE.wallet?.loyalty_points || 0;
  perkSelect.innerHTML = `<option value="">No Perk Pass (${walletPts} EvoPoints available)</option>`;
  APP_STATE.loyalty_perks_catalog.forEach((pk) => {
    const canAfford = walletPts >= pk.points_cost;
    perkSelect.innerHTML += `
      <option value="${pk.id}" ${!canAfford ? 'disabled' : ''}>
        ${pk.title} (${pk.points_cost} pts)
      </option>
    `;
  });

  renderCartModal();
  document.getElementById('cartModal').classList.add('open');
}

function renderCartModal() {
  const container = document.getElementById('cartItemsContainer');
  const formSection = document.getElementById('cartCheckoutFormSection');
  const summaryBox = document.getElementById('cartTokenSummaryBox');
  const payBtn = document.getElementById('cartPayTokenBtn');

  if (SESSION_CART.length === 0) {
    container.innerHTML = `
      <div class="card-box" style="text-align:center; padding:28px; box-shadow:none; background:var(--surface-2);">
        <div style="font-weight:700; font-size:0.96rem;">Your Multi-Studio Session Cart is empty</div>
        <p style="font-size:0.8rem; color:var(--text-secondary); margin:6px 0 14px;">
          Select green showtime slots across one or more studios to book them together.
        </p>
        <button class="btn btn-emerald" onclick="closeModal('cartModal'); navigateTo('explore');">
          Explore Studios
        </button>
      </div>
    `;
    formSection.style.display = 'none';
    return;
  }

  formSection.style.display = 'block';
  container.innerHTML = SESSION_CART.map(
    (it, idx) => `
      <div class="row-item" style="background:var(--surface-2); padding:10px 12px; border-radius:10px; margin-bottom:8px; border:1px solid var(--border);">
        <div>
          <div style="font-size:0.72rem; color:var(--text-secondary); font-weight:600;">
            Session ${idx + 1} · ${escapeHtml(it.locality)} · ${escapeHtml(it.category)}
          </div>
          <div style="font-weight:700; font-size:0.9rem;">
            ${escapeHtml(it.studio_name)} — ${escapeHtml(it.room_name)}
          </div>
          <div style="font-size:0.76rem; color:var(--text-secondary);">
            ${it.slot_date} · ${it.shift_name ? `<span class="tag" style="background:#ecfdf5; color:#047857; border-color:#a7f3d0; margin-right:4px;">${escapeHtml(it.shift_name)}</span>` : `${formatHourList(it.slot_hours)} (${it.slot_hours.length} hrs)`}
          </div>
          ${it.engineer_name ? `
            <div style="font-size:0.72rem; color:#0369a1; font-weight:600; margin-top:2px;">
              🎧 Assigned Engineer: ${escapeHtml(it.engineer_name)}
            </div>
          ` : ''}
        </div>
        <div style="text-align:right; display:flex; align-items:center; gap:10px;">
          <div>
            <div style="font-weight:700; font-size:0.9rem;">₹${it.subtotal.toLocaleString('en-IN')}</div>
            <div style="font-size:0.7rem; color:var(--brand); font-weight:700;">10% Token: ₹${Math.max(100, Math.round(it.subtotal * 0.1)).toLocaleString('en-IN')}</div>
          </div>
          <button class="btn btn-ghost" style="padding:4px 8px;" onclick="removeFromCart('${it.id}')">✕</button>
        </div>
      </div>
    `
  ).join('');

  const rawTotal = SESSION_CART.reduce((acc, c) => acc + c.subtotal, 0);
  const perkId = document.getElementById('cartLoyaltyPerk')?.value || '';
  let discount = 0;
  if (perkId === 'perk-discount-10') {
    discount = Math.min(1000, Math.round(SESSION_CART[0].subtotal * 0.1));
  }
  const netSessionTotal = Math.max(0, rawTotal - discount);
  const tokenDueNow = SESSION_CART.reduce((acc, c, idx) => {
    const itemDiscount = idx === 0 ? discount : 0;
    const itemNet = Math.max(0, c.subtotal - itemDiscount);
    return acc + Math.max(100, Math.round(itemNet * 0.1));
  }, 0);
  const balanceAtStudios = Math.max(0, netSessionTotal - tokenDueNow);

  summaryBox.innerHTML = `
    <div style="display:flex; justify-content:space-between; font-size:0.82rem; margin-bottom:4px;">
      <span style="color:var(--text-secondary);">Combined Session Value (${SESSION_CART.length} ${SESSION_CART.length === 1 ? 'Studio' : 'Studios'})</span>
      <strong>₹${netSessionTotal.toLocaleString('en-IN')} ${discount > 0 ? `(saved ₹${discount})` : ''}</strong>
    </div>
    <div style="display:flex; justify-content:space-between; font-size:0.92rem; font-weight:800; color:var(--brand); padding:6px 0; border-top:1px solid var(--border); border-bottom:1px solid var(--border); margin:6px 0;">
      <span>10% Booking Confirmation Token Due Now</span>
      <span>₹${tokenDueNow.toLocaleString('en-IN')}</span>
    </div>
    <div style="display:flex; justify-content:space-between; font-size:0.75rem; color:var(--text-secondary);">
      <span>Remaining 90% Balance (Payable in App After Work Done)</span>
      <span>₹${balanceAtStudios.toLocaleString('en-IN')}</span>
    </div>
  `;

  payBtn.textContent = `Pay 10% Token (₹${tokenDueNow.toLocaleString('en-IN')}) & Confirm →`;
}

async function submitCartCheckout() {
  if (SESSION_CART.length === 0) return;
  try {
    const data = await runCashfreeWebCheckout({
      purpose: 'token',
      selectedDate: APP_STATE.selected_date,
      payload: {
        creator_name: document.getElementById('cartCreatorName').value || 'Karthik Subbaraj',
        creator_phone: document.getElementById('cartCreatorPhone').value || '+91 98401 22334',
        creator_project: document.getElementById('cartCreatorProject').value || 'Multi-Studio Post Schedule',
        attendee_name: document.getElementById('cartAttendeeName')?.value.trim() || '',
        attendee_phone: document.getElementById('cartAttendeePhone')?.value.trim() || '',
        loyalty_perk_id: document.getElementById('cartLoyaltyPerk').value || null,
        notes: document.getElementById('cartNotes').value || '',
        selected_date: APP_STATE.selected_date,
        items: SESSION_CART,
      },
    });

    const count = SESSION_CART.length;
    SESSION_CART = [];
    saveCartToStorage();
    closeModal('cartModal');
    APP_STATE = data;
    navigateTo('creator-history');
    showToast(
      `10% Token (₹${(data.total_token_paid || 0).toLocaleString('en-IN')}) paid! You can pay the remaining 90% in-app once work is done.`
    );
  } catch (e) {
    alert(e.message || 'Could not complete cart checkout');
  }
}

async function adminSettlePayout(payoutId) {
  APP_STATE = await apiCall('/api/payouts/settle', {
    payout_id: payoutId,
    selected_date: APP_STATE.selected_date,
  });
  renderAll();
  showToast('Payout settled to Studio Bank Account (NEFT/IMPS)');
}

async function adminToggleVerifyStudio(studioId) {
  APP_STATE = await apiCall('/api/admin/toggle-verify', {
    studio_id: studioId,
    selected_date: APP_STATE.selected_date,
  });
  renderAll();
  showToast('Updated studio verification status');
}

async function adminToggleStudioSaaS(studioId, currentTier) {
  if (CURRENT_USER && CURRENT_USER.staff_role === 'engineer') {
    alert('Access Denied: Studio sound engineers cannot modify billing or subscription tiers. Please contact the studio owner.');
    return;
  }
  const nextTier = currentTier === 'pro_saas' ? 'free' : 'pro_saas';
  try {
    APP_STATE = await apiCall('/api/studios/upgrade-tier', {
      studio_id: studioId,
      tier: nextTier,
      selected_date: APP_STATE.selected_date,
    });
    renderAll();
    showToast(
      `Studio subscription switched to ${
        nextTier === 'pro_saas'
          ? 'Pro SaaS (₹1,499/mo · All Studio Management Tools & Unlimited Slots Unlocked)'
          : 'Free Plan (1-Hr Booking/Day · Max 10/Mo · Studio Management Tools Locked)'
      }`
    );
  } catch (err) {
    alert(err.message || 'Failed to update subscription tier');
  }
}

function openEditProfileModal() {
  const w = APP_STATE.wallet || {};
  document.getElementById('profFullName').value = w.full_name || '';
  document.getElementById('profRoleTitle').value = w.role_title || '';
  document.getElementById('profCompany').value = w.company_or_channel || '';
  document.getElementById('profBio').value = w.bio || '';
  document.getElementById('profImdb').value = w.imdb_url || '';
  document.getElementById('profShowreel').value = w.showreel_url || '';
  document.getElementById('editProfileModal').classList.add('open');
}

async function submitCreatorProfileUpdate() {
  APP_STATE = await apiCall('/api/creator/update-profile', {
    full_name: document.getElementById('profFullName').value,
    role_title: document.getElementById('profRoleTitle').value,
    company_or_channel: document.getElementById('profCompany').value,
    bio: document.getElementById('profBio').value,
    imdb_url: document.getElementById('profImdb').value,
    showreel_url: document.getElementById('profShowreel').value,
    selected_date: APP_STATE.selected_date,
  });
  closeModal('editProfileModal');
  renderAll();
  showToast('Creator profile updated');
}

function openAddProjectModal() {
  document.getElementById('addProjectModal').classList.add('open');
}

async function submitNewCreatorProject() {
  const title = document.getElementById('projTitle').value.trim();
  if (!title) return;
  APP_STATE = await apiCall('/api/creator/add-project', {
    title,
    format: document.getElementById('projFormat').value,
    stage: document.getElementById('projStage').value,
    budget_allocated: Number(document.getElementById('projBudget').value || 100000),
    delivery_date: document.getElementById('projDeliveryDate').value,
    selected_date: APP_STATE.selected_date,
  });
  document.getElementById('projTitle').value = '';
  closeModal('addProjectModal');
  renderAll();
  showToast(`Added "${title}" to your production slate`);
}

function calculateSmartShiftPrice(room, numHours) {
  if (numHours >= 8) {
    const extra = numHours - 8;
    return {
      type: 'full_day',
      label: extra > 0 ? `8-Hr Full Shift + ${extra} Extra Hr` : '8-Hr Full Shift Rate',
      subtotal: room.full_day_rate + extra * room.hourly_rate,
    };
  }
  if (numHours >= 4) {
    const extra = numHours - 4;
    return {
      type: 'half_day',
      label: extra > 0 ? `4-Hr Call Sheet + ${extra} Extra Hr` : '4-Hr Call Sheet Rate',
      subtotal: room.half_day_rate + extra * room.hourly_rate,
    };
  }
  return {
    type: 'hourly',
    label: 'Hourly Rate',
    subtotal: numHours * room.hourly_rate,
  };
}

function toggleCreatorSlot(studioId, roomId, hour) {
  const studio = APP_STATE.studios.find((s) => s.id === studioId);
  if (!SELECTED_SLOTS[roomId]) SELECTED_SLOTS[roomId] = new Set();

  if (SELECTED_SLOTS[roomId].has(hour)) {
    SELECTED_SLOTS[roomId].delete(hour);
  } else {
    if (studio && studio.subscription_tier === 'free' && SELECTED_SLOTS[roomId].size >= 1) {
      SELECTED_SLOTS[roomId].clear();
      SELECTED_SLOTS[roomId].add(hour);
      showToast('Online instant booking for this suite is 1 hour per session. Switched selection to this slot.');
      renderAll();
      return;
    }
    SELECTED_SLOTS[roomId].add(hour);
  }
  renderAll();
}

function clearRoomSelection(roomId) {
  delete SELECTED_SLOTS[roomId];
  delete SELECTED_SHIFT[roomId];
  renderAll();
}

async function studioToggleSlotBlock(studioId, roomId, hour) {
  try {
    const data = await apiCall('/api/slots/toggle-block', {
      studio_id: studioId,
      room_id: roomId,
      slot_date: APP_STATE.selected_date,
      slot_hour: hour,
      reason: `Blocked by Studio Owner (${APP_STATE.selected_date})`,
    });
    APP_STATE = data;
    renderAll();
    showToast(
      data.action_taken === 'blocked'
        ? `Slot ${hour}:00 blocked on ${APP_STATE.selected_date}`
        : `Slot ${hour}:00 re-opened on ${APP_STATE.selected_date}`
    );
  } catch (e) {
    showToast(e.message || 'Upgrade to Pro (₹1,499/mo) to unlock manual slot blocking');
  }
}

async function getOptionalStaffGps() {
  if (!navigator.geolocation) return {};
  return new Promise((resolve) => {
    const timer = setTimeout(() => resolve({}), 4000);
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        clearTimeout(timer);
        resolve({ staff_lat: pos.coords.latitude, staff_lng: pos.coords.longitude });
      },
      () => {
        clearTimeout(timer);
        resolve({});
      },
      { enableHighAccuracy: true, timeout: 3500, maximumAge: 60000 }
    );
  });
}

function openBookingDisputeModal(bookingId) {
  const bk = (APP_STATE?.bookings || []).find((b) => b.id === bookingId);
  if (!bk) return;
  const st = (APP_STATE?.studios || []).find((s) => s.id === bk.studio_id);
  const bodyHtml = `
    <div style="display:grid; gap:10px;">
      <div style="padding:10px 12px; border-radius:8px; background:var(--surface-2); border:1px solid var(--border); font-size:0.78rem;">
        <div><strong>Locked Booking:</strong> <span class="mono-num">#${escapeHtml(bk.booking_code)}</span> — ${escapeHtml(bk.creator_project)}</div>
        <div style="color:var(--text-secondary); margin-top:2px;">${escapeHtml(st?.name || '')}${bk.room_name ? ` · ${escapeHtml(bk.room_name)}` : ''} · ${escapeHtml(bk.booking_date)}</div>
      </div>
      <div class="form-row">
        <label>Dispute / Issue Reason</label>
        <select id="dspReason" class="select-field">
          <option value="No-Show Dispute">No-Show Dispute</option>
          <option value="Session Delay / Studio Unavailable">Session Delay / Studio Unavailable</option>
          <option value="Billing / Invoice Discrepancy">Billing / Invoice Discrepancy</option>
          <option value="Deliverable / Quality Issue">Deliverable / Quality Issue</option>
          <option value="Other Session Issue">Other Session Issue</option>
        </select>
      </div>
      <div class="form-row">
        <label>Describe what happened *</label>
        <textarea id="dspMessage" class="field" rows="3" placeholder="Provide exact details for Admin review..."></textarea>
      </div>
      <div class="form-row">
        <label>Proof Photo (Optional — JPG/PNG/WebP, max 5 MB)</label>
        <input type="file" id="dspProofFile" class="field" accept="image/jpeg,image/png,image/webp" />
      </div>
      <div style="display:flex; justify-content:flex-end; gap:8px;">
        <button type="button" class="btn btn-ghost" onclick="closeModal('bookingDisputeModal')">Cancel</button>
        <button type="button" id="dspSubmitBtn" class="btn btn-emerald" style="background:#dc2626; border-color:#dc2626;" onclick="submitBookingDispute('${bk.id}')">Submit Dispute &amp; Hold Payout</button>
      </div>
    </div>
  `;
  _ensureDynamicModal('bookingDisputeModal', `⚠ Report Issue / Dispute (#${bk.booking_code})`, bodyHtml);
}

async function submitBookingDispute(bookingId) {
  const reason = document.getElementById('dspReason')?.value || 'Session Issue';
  const message = (document.getElementById('dspMessage')?.value || '').trim();
  const fileEl = document.getElementById('dspProofFile');
  if (!message) {
    showToast('Please describe the issue or dispute.');
    return;
  }
  const btn = document.getElementById('dspSubmitBtn');
  if (btn) btn.disabled = true;
  let proof_image_base64 = '';
  let proof_filename = '';
  const file = fileEl?.files?.[0];
  if (file) {
    proof_filename = file.name || 'dispute_proof.jpg';
    proof_image_base64 = await new Promise((resolve) => {
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result || ''));
      reader.onerror = () => resolve('');
      reader.readAsDataURL(file);
    });
  }
  try {
    const res = await apiCall('/api/bookings/dispute', {
      booking_id: bookingId,
      reason,
      message,
      proof_image_base64,
      proof_filename,
    });
    if (!res.ok) throw new Error(res.error || 'Could not submit dispute.');
    closeModal('bookingDisputeModal');
    await refreshState();
    showToast(`Dispute submitted (${res.ticket?.ticket_code || 'OPEN'}). Payout held pending Admin review.`);
  } catch (e) {
    showToast(e.message || 'Could not submit dispute.');
  } finally {
    if (btn) btn.disabled = false;
  }
}

async function updateBookingStatus(bookingId, status) {
  try {
    const gps = status === 'no_show' ? await getOptionalStaffGps() : {};
    APP_STATE = await apiCall('/api/bookings/status', {
      booking_id: bookingId,
      status,
      ...gps,
      selected_date: APP_STATE.selected_date,
    });
    renderAll();
    if (status === 'confirmed') {
      showToast('Booking confirmed & slots locked');
    } else if (status === 'no_show') {
      const bk = (APP_STATE?.bookings || []).find((b) => b.id === bookingId);
      const gpsNote = bk?.noshow_gps_verified ? ' (✓ Studio GPS Verified)' : ' (⚠ GPS Unverified — Admin Review)';
      showToast(`Marked No-Show${gpsNote}`);
    } else {
      showToast('Slots released back to open');
    }
  } catch (e) {
    showToast(e.message || 'Upgrade to Pro (₹1,499/mo) to manage booking statuses');
  }
}

function openCreateInvoiceModal(preselectBookingId) {
  const studio = APP_STATE.studios.find((s) => s.id === ACTIVE_STUDIO_ID) || APP_STATE.studios[0];
  if (studio && studio.subscription_tier === 'free') {
    showToast('GST Invoicing is a Pro Studio OS tool. Upgrade to Pro (₹1,499/mo) to issue invoices.');
    return;
  }
  const studioBookings = APP_STATE.bookings.filter((b) => b.studio_id === studio.id);

  const select = document.getElementById('invBookingSelect');
  select.innerHTML = `<option value="">-- Custom / Walk-In Studio Invoice --</option>`;
  studioBookings.forEach((bk) => {
    select.innerHTML += `
      <option value="${bk.id}" ${bk.id === preselectBookingId ? 'selected' : ''}>
        #${bk.booking_code} — ${escapeHtml(bk.creator_project)} (Paid: ₹${bk.advance_paid})
      </option>
    `;
  });
  if (preselectBookingId) onSelectBookingForInvoice(preselectBookingId);
  document.getElementById('createInvoiceModal').classList.add('open');
}

function onSelectBookingForInvoice(bookingId) {
  const bk = APP_STATE.bookings.find((b) => b.id === bookingId);
  if (!bk) return;
  document.getElementById('invClientName').value = bk.creator_name;
  document.getElementById('invClientPhone').value = bk.creator_phone;
  document.getElementById('invProjectTitle').value = bk.creator_project;
  document.getElementById('invRoomName').value = bk.room_name;
  document.getElementById('invHoursText').value = `${bk.slot_hours.length} Hrs (${formatHourList(bk.slot_hours)})`;
  document.getElementById('invSubtotal').value = bk.subtotal_amount;
  document.getElementById('invDiscount').value = bk.discount_amount;
  document.getElementById('invAdvancePaid').value = bk.advance_paid || bk.token_amount || 0;
}

async function submitStudioInvoice() {
  try {
    const data = await apiCall('/api/invoices/create', {
      studio_id: ACTIVE_STUDIO_ID,
      booking_id: document.getElementById('invBookingSelect').value || null,
      client_name: document.getElementById('invClientName').value,
      client_phone: document.getElementById('invClientPhone').value,
      project_title: document.getElementById('invProjectTitle').value,
      room_name: document.getElementById('invRoomName').value,
      hours_or_shifts: document.getElementById('invHoursText').value,
      subtotal: Number(document.getElementById('invSubtotal').value || 0),
      discount_amount: Number(document.getElementById('invDiscount').value || 0),
      gst_percentage: Number(document.getElementById('invGstRate').value || 0),
      advance_paid: Number(document.getElementById('invAdvancePaid').value || 0),
      selected_date: APP_STATE.selected_date,
    });
    closeModal('createInvoiceModal');
    APP_STATE = data;
    renderAll();
    showToast(`Invoice ${data.created_invoice_number} created (10% token deducted)`);
  } catch (e) {
    alert(e.message || 'Upgrade to Pro (₹1,499/mo) to create GST invoices');
  }
}

async function markInvoicePaid(invoiceId) {
  try {
    const data = await apiCall('/api/invoices/mark-paid', {
      invoice_id: invoiceId,
      selected_date: APP_STATE.selected_date,
    });
    APP_STATE = data;
    renderAll();
    showToast(`Invoice marked Paid — credited +${data.points_just_awarded} EvoPoints to creator`);
  } catch (e) {
    showToast(e.message || 'Upgrade to Pro (₹1,499/mo) to manage invoices');
  }
}

function openPrintableInvoice(invoiceId) {
  const inv = APP_STATE.invoices.find((i) => i.id === invoiceId);
  if (!inv) return;

  const { finalSubtotal, gstAmount, grossTotal, tokenPaid, tdsAmount, netPayable, isPaid } = getInvoiceFinancials(inv);
  const isBillOfSupply = inv.is_bill_of_supply === 1 || gstAmount === 0;
  const docTitle = isBillOfSupply ? 'BILL OF SUPPLY (NON-GST)' : 'TAX INVOICE';
  const gstinDisplay = inv.studio_gstin ? escapeHtml(inv.studio_gstin) : (isBillOfSupply ? 'Unregistered Under GST Act' : '33AABCE1122K1Z5');

  document.getElementById('invoicePrintContent').innerHTML = `
    <div style="display:flex; align-items:center; justify-content:space-between; margin-bottom:12px;">
      <img src="logo-horizontal.svg" alt="Evostudio" style="height:34px; width:auto; object-fit:contain;" />
      <div style="font-size:0.7rem; font-weight:700; letter-spacing:0.06em; color:var(--text-secondary); text-transform:uppercase;">Powered by Evostudio</div>
    </div>
    <div style="border-bottom:1px solid var(--border); padding-bottom:14px; margin-bottom:16px; display:flex; justify-content:space-between;">
      <div>
        <div style="font-size:1.15rem; font-weight:700;">${escapeHtml(inv.studio_name)}</div>
        <div style="font-size:0.78rem; color:var(--text-secondary);">GSTIN: ${gstinDisplay}</div>
      </div>
      <div style="text-align:right;">
        <div style="font-size:0.95rem; font-weight:800; color:${isBillOfSupply ? 'var(--text-secondary)' : 'var(--brand)'};">${docTitle}</div>
        <div style="font-size:0.8rem; color:var(--text-secondary);">#${inv.invoice_number} · ${inv.issued_at}</div>
      </div>
    </div>

    <div style="margin-bottom:16px; font-size:0.86rem;">
      <div><strong>Client:</strong> ${escapeHtml(inv.client_name)} (${escapeHtml(inv.client_phone)})</div>
      <div><strong>Project:</strong> ${escapeHtml(inv.project_title)}</div>
      <div><strong>Suite:</strong> ${escapeHtml(inv.room_name)} (${escapeHtml(inv.hours_or_shifts)})</div>
      ${inv.tds_pan ? `<div><strong>Client TAN/PAN for TDS:</strong> ${escapeHtml(inv.tds_pan)}</div>` : ''}
    </div>

    <table style="width:100%; border-collapse:collapse; margin-bottom:16px; font-size:0.86rem;">
      <tr style="border-bottom:1px solid var(--border);">
        <td style="padding:8px 0;">Session Charges (Before Discount)</td>
        <td style="padding:8px 0; text-align:right;">₹${(inv.subtotal || 0).toLocaleString('en-IN')}</td>
      </tr>
      ${
        inv.discount_amount > 0
          ? `<tr style="border-bottom:1px solid var(--border); color:var(--brand);">
              <td style="padding:8px 0;">EvoPoints Partner Discount</td>
              <td style="padding:8px 0; text-align:right;">-₹${inv.discount_amount.toLocaleString('en-IN')}</td>
            </tr>`
          : ''
      }
      <tr style="border-bottom:1px solid var(--border); font-weight:600;">
        <td style="padding:8px 0;">Final Taxable Subtotal</td>
        <td style="padding:8px 0; text-align:right;">₹${finalSubtotal.toLocaleString('en-IN')}</td>
      </tr>
      <tr style="border-bottom:1px solid var(--border);">
        <td style="padding:8px 0;">${isBillOfSupply ? 'GST (0% — Non-GST Studio / Bill of Supply)' : `GST (${inv.gst_percentage || 18}%)`}</td>
        <td style="padding:8px 0; text-align:right;">₹${gstAmount.toLocaleString('en-IN')}</td>
      </tr>
      <tr style="border-bottom:1px solid var(--border); font-weight:700; font-size:0.98rem;">
        <td style="padding:10px 0;">Gross Total Session Amount</td>
        <td style="padding:10px 0; text-align:right;">₹${grossTotal.toLocaleString('en-IN')}</td>
      </tr>
      <tr>
        <td style="padding:6px 0; color:var(--text-secondary);">Less: 10% Confirmation Token Paid via Escrow</td>
        <td style="padding:6px 0; text-align:right;">-₹${tokenPaid.toLocaleString('en-IN')}</td>
      </tr>
      ${
        tdsAmount > 0
          ? `<tr style="color:#d97706;">
              <td style="padding:6px 0;">Less: Corporate TDS Withheld (${((inv.tds_rate || 0) * 100).toFixed(0)}% Sec 194C/J - PAN ${escapeHtml(inv.tds_pan || 'N/A')})</td>
              <td style="padding:6px 0; text-align:right;">-₹${tdsAmount.toLocaleString('en-IN')}</td>
            </tr>`
          : ''
      }
      <tr style="font-weight:700; border-top:1px solid var(--border);">
        <td style="padding:8px 0;">${isPaid ? 'Net Settled (Balance Due: ₹0)' : 'Net Payable Balance'}</td>
        <td style="padding:8px 0; text-align:right;">₹${netPayable.toLocaleString('en-IN')} (${inv.payment_status.toUpperCase()})</td>
      </tr>
    </table>

    ${
      inv.paid_net_of_tds
        ? `<div style="font-size:0.75rem; color:#475569; background:#f1f5f9; padding:8px 10px; border-radius:6px; margin-bottom:14px;">
            ✓ Settled Net of TDS per CBDT Circular No. 23/2017. Client deductor must deposit ₹${(inv.tds_amount || 0).toLocaleString('en-IN')} under Challan 281 and issue Form 16A TDS Certificate to the studio.
          </div>`
        : ''
    }

    <div class="no-print" style="display:flex; justify-content:flex-end; gap:10px; margin-top:16px;">
      <button class="btn btn-ghost" onclick="closeModal('invoicePrintModal')">Close</button>
      <button class="btn btn-emerald" onclick="window.print()">Print / Save PDF</button>
    </div>
  `;
  document.getElementById('invoicePrintModal').classList.add('open');
}

function openStudioTaxProfileModal(studioId) {
  const st = APP_STATE.studios.find((s) => s.id === studioId) || APP_STATE.studios[0];
  if (!st) return;

  const body = document.getElementById('taxProfileModalBody');
  if (!body) return;

  const isGst = st.gst_registered !== 0 && st.gst_registered !== false;
  const partnerType = (st.partner_type || 'studio') === 'solo' ? 'solo' : 'studio';
  const upiId = st.upi_id || '';
  const allowRemote = Boolean(Number(st.allow_remote_sessions || 0));
  body.innerHTML = `
    <div style="font-size:0.84rem; color:var(--text-secondary); margin-bottom:14px;">
      Manage legal tax registration, partner mode, and optional direct UPI details for <strong>${escapeHtml(st.name)}</strong>.
    </div>

    <div class="form-row" style="padding:10px 12px; border-radius:8px; background:${st.cashfree_vendor_status === 'active' ? '#ecfdf5' : '#f8fafc'}; border:1px solid ${st.cashfree_vendor_status === 'active' ? '#a7f3d0' : 'var(--border)'}; display:flex; align-items:center; justify-content:space-between; gap:8px;">
      <div>
        <div style="font-size:0.72rem; font-weight:700; text-transform:uppercase; color:var(--text-secondary);">Direct Payout Status</div>
        <div style="font-size:0.8rem; font-weight:800; color:${st.cashfree_vendor_status === 'active' ? '#047857' : 'var(--text-primary)'};">
          ${st.cashfree_vendor_status === 'active' ? 'Easy Split Active' : 'Direct UPI / Standard Payout'}
        </div>
      </div>
      <span class="tag" style="font-weight:700; background:${st.cashfree_vendor_status === 'active' ? '#d1fae5' : '#e2e8f0'}; color:${st.cashfree_vendor_status === 'active' ? '#065f46' : '#334155'}; border-color:transparent;">
        ${st.cashfree_vendor_status === 'active' ? '0% Fee Auto-Split' : 'Standard'}
      </span>
    </div>

    <div class="form-row">
      <label>Partner Type</label>
      <select id="editStudioPartnerType" class="select-field">
        <option value="studio" ${partnerType === 'studio' ? 'selected' : ''}>Studio Facility</option>
        <option value="solo" ${partnerType === 'solo' ? 'selected' : ''}>Solo Freelancer / Technician</option>
      </select>
    </div>

    <div class="form-row">
      <label>UPI ID (Personal or Business, Optional)</label>
      <input
        type="text"
        id="editStudioUpiId"
        class="field"
        value="${escapeHtml(upiId)}"
        placeholder="name@okaxis / phone@ybl"
        style="font-family:var(--font-mono);"
      />
      <div style="font-size:0.72rem; color:var(--text-secondary); margin-top:4px;">
        Shown as a 0% fee direct-pay option on client payment links (pay.html). No current account required.
      </div>
    </div>

    <div class="form-row">
      <label style="display:flex; align-items:center; gap:8px; cursor:pointer; font-weight:600;">
        <input type="checkbox" id="editStudioAllowRemote" ${allowRemote ? 'checked' : ''} />
        <span>Allow remote jobs without physical arrival PIN</span>
      </label>
    </div>

    <div class="form-row">
      <label>GST Registration Status</label>
      <select id="editStudioGstReg" class="select-field" onchange="document.getElementById('editGstinWrap').style.display = this.value === '1' ? 'block' : 'none'">
        <option value="1" ${isGst ? 'selected' : ''}>GST Registered (Issues 18% Tax Invoices)</option>
        <option value="0" ${!isGst ? 'selected' : ''}>Unregistered / Composition (Issues Bill of Supply 0% GST)</option>
      </select>
    </div>

    <div class="form-row" id="editGstinWrap" style="display:${isGst ? 'block' : 'none'};">
      <label>15-Character GSTIN</label>
      <input
        type="text"
        id="editStudioGstin"
        class="field"
        maxlength="15"
        value="${escapeHtml(st.gstin || '')}"
        placeholder="33AABCS8821M1Z5"
        style="text-transform:uppercase; font-family:var(--font-mono); font-variant-numeric:tabular-nums; font-weight:700;"
      />
      <div style="font-size:0.72rem; color:var(--text-secondary); margin-top:4px;">
        Must start with state code '33' for Tamil Nadu.
      </div>
    </div>

    <div class="form-row">
      <label>PAN Number (Optional — for Cashfree Easy Split KYC)</label>
      <input
        type="text"
        id="editStudioPan"
        class="field"
        maxlength="10"
        value="${escapeHtml(st.pan_number || '')}"
        placeholder="ABCDE1234F"
        style="text-transform:uppercase; font-family:var(--font-mono); font-weight:700;"
      />
      <div style="font-size:0.72rem; color:var(--text-secondary); margin-top:4px;">
        Kept private (Owner &amp; Founder Admin only). Never shown to Creators or public marketplace.
      </div>
    </div>

    <div style="display:flex; justify-content:flex-end; gap:8px; margin-top:16px;">
      <button class="btn btn-ghost" onclick="closeModal('taxProfileModal')">Cancel</button>
      <button class="btn btn-emerald" onclick="submitStudioTaxProfile('${st.id}')">Save Tax Profile</button>
    </div>
  `;

  document.getElementById('taxProfileModal').classList.add('open');
}

// ============================================================================
// TEAM / ENGINEERS MANAGEMENT (Owner-only)
// ============================================================================
async function loadStudioTeam(studioId, force = false) {
  if (!studioId || CURRENT_USER?.staff_role === 'engineer') return;
  if (!force && (TEAM_STATE.loading || TEAM_STATE.loadedFor === studioId)) return;
  TEAM_STATE.loading = true;
  TEAM_STATE.error = null;
  try {
    const data = await apiCall('/api/studio/team');
    TEAM_STATE.members = Array.isArray(data.members) ? data.members : [];
    TEAM_STATE.owner_works_as_engineer = !!data.owner_works_as_engineer;
    TEAM_STATE.loadedFor = studioId;
    TEAM_STATE.error = null;
  } catch (e) {
    TEAM_STATE.error = e.message || 'Could not load team members';
  } finally {
    TEAM_STATE.loading = false;
    const container = document.getElementById('teamEngineersCardBody');
    if (container && APP_STATE) {
      const st = APP_STATE.studios.find((s) => s.id === studioId) || APP_STATE.studios[0];
      if (st) {
        const wrapper = document.getElementById('teamEngineersCard');
        if (wrapper) wrapper.outerHTML = renderTeamEngineersSection(st);
      }
    }
  }
}

function renderTeamEngineersSection(studio) {
  if (!studio || CURRENT_USER?.staff_role === 'engineer') return '';
  if (TEAM_STATE.loadedFor !== studio.id && !TEAM_STATE.loading && !TEAM_STATE.error) {
    setTimeout(() => loadStudioTeam(studio.id), 0);
  }
  const members = TEAM_STATE.loadedFor === studio.id ? TEAM_STATE.members : [];
  const ownerAsEng =
    TEAM_STATE.loadedFor === studio.id
      ? TEAM_STATE.owner_works_as_engineer
      : !!studio.owner_works_as_engineer;

  return `
    <div id="teamEngineersCard" class="card-box" style="margin-top:18px;">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:10px;">
        <div>
          <h2 style="font-size:0.98rem; font-weight:700;">Team / Engineers</h2>
          <p style="font-size:0.74rem; color:var(--text-secondary); margin-top:2px;">
            Manage Engineer staff logins, reset PINs, or deactivate access anytime.
          </p>
        </div>
        <button class="btn btn-emerald" style="padding:5px 10px; font-size:0.74rem; font-weight:800;" onclick="toggleTeamAddForm()">
          ${TEAM_STATE.showAddForm ? 'Close Form' : '+ Add Engineer'}
        </button>
      </div>

      <label style="display:flex; align-items:center; justify-content:space-between; gap:10px; padding:10px 12px; border:1px solid var(--border); border-radius:10px; background:var(--surface-2, rgba(255,255,255,0.03)); margin-bottom:12px; cursor:pointer;">
        <div>
          <div style="font-size:0.82rem; font-weight:700;">I also work sessions as an Engineer</div>
          <div style="font-size:0.7rem; color:var(--text-secondary);">Include Studio Owner in the selectable Engineer dropdown with conflict checks.</div>
        </div>
        <input
          type="checkbox"
          id="ownerWorksAsEngToggle"
          ${ownerAsEng ? 'checked' : ''}
          onchange="toggleOwnerWorksAsEngineer('${studio.id}', this.checked)"
          style="width:18px; height:18px; accent-color:var(--brand); cursor:pointer;"
        />
      </label>

      ${
        TEAM_STATE.showAddForm
          ? `
            <div style="border:1px solid var(--border); border-radius:10px; padding:12px; margin-bottom:12px; background:var(--surface-2, rgba(255,255,255,0.02));">
              <div style="font-size:0.78rem; font-weight:800; margin-bottom:8px;">Add New Engineer Login</div>
              <div class="form-row" style="margin-bottom:8px;">
                <label style="font-size:0.72rem;">Full Name</label>
                <input type="text" id="newEngName" class="field" placeholder="e.g. Arun Kumar" />
              </div>
              <div style="display:grid; grid-template-columns:1fr 1fr; gap:8px; margin-bottom:10px;">
                <div class="form-row" style="margin-bottom:0;">
                  <label style="font-size:0.72rem;">10-Digit Mobile</label>
                  <input type="tel" id="newEngPhone" class="field" maxlength="10" placeholder="9876543210" />
                </div>
                <div class="form-row" style="margin-bottom:0;">
                  <label style="font-size:0.72rem;">6-Digit PIN</label>
                  <input type="password" id="newEngPin" class="field" maxlength="6" inputmode="numeric" placeholder="123456" />
                </div>
              </div>
              <div style="display:flex; justify-content:flex-end; gap:8px;">
                <button class="btn btn-ghost" style="padding:5px 10px; font-size:0.74rem;" onclick="toggleTeamAddForm()">Cancel</button>
                <button class="btn btn-emerald" style="padding:5px 12px; font-size:0.74rem; font-weight:800;" onclick="submitAddEngineer('${studio.id}')">Create Engineer</button>
              </div>
            </div>
          `
          : ''
      }

      <div id="teamEngineersCardBody">
        ${
          TEAM_STATE.loading
            ? `<div style="font-size:0.76rem; color:var(--text-secondary); padding:8px 0;">Loading team members...</div>`
            : TEAM_STATE.error
            ? `<div style="font-size:0.76rem; color:#ef4444; padding:8px 0;">${escapeHtml(TEAM_STATE.error)}</div>`
            : members.length === 0
            ? `<div style="font-size:0.76rem; color:var(--text-secondary); padding:10px 0;">No staff engineer logins yet. Click <strong>+ Add Engineer</strong> to add one.</div>`
            : members
                .map(
                  (m) => `
                  <div class="row-item" style="align-items:center; gap:8px;">
                    <div style="flex:1; min-width:0;">
                      <div style="display:flex; align-items:center; gap:6px; flex-wrap:wrap;">
                        <span style="font-weight:700; font-size:0.86rem;">${escapeHtml(m.name)}</span>
                        <span style="font-size:0.62rem; font-weight:800; padding:2px 6px; border-radius:999px; letter-spacing:0.04em; ${
                          m.is_active
                            ? 'background:rgba(16,185,129,0.14); color:#059669; border:1px solid rgba(16,185,129,0.35);'
                            : 'background:rgba(239,68,68,0.12); color:#dc2626; border:1px solid rgba(239,68,68,0.3);'
                        }">${m.is_active ? 'ACTIVE' : 'DEACTIVATED'}</span>
                      </div>
                      <div style="font-size:0.74rem; color:var(--text-secondary); font-family:var(--font-mono); margin-top:2px;">
                        ${escapeHtml(m.phone)}
                      </div>
                    </div>
                    <div style="display:flex; gap:6px; flex-wrap:wrap;">
                      <button class="btn btn-ghost" style="padding:4px 8px; font-size:0.7rem;" onclick="promptResetEngineerPin('${studio.id}', '${escapeHtml(m.id)}', '${escapeHtml(m.name).replace(/'/g, "\\'")}')">
                        Reset PIN
                      </button>
                      <button class="btn btn-ghost" style="padding:4px 8px; font-size:0.7rem; color:${m.is_active ? '#dc2626' : '#059669'};" onclick="toggleEngineerActive('${studio.id}', '${escapeHtml(m.id)}', ${m.is_active ? 'false' : 'true'})">
                        ${m.is_active ? 'Deactivate' : 'Reactivate'}
                      </button>
                    </div>
                  </div>
                `
                )
                .join('')
        }
      </div>
    </div>
  `;
}

function toggleTeamAddForm() {
  TEAM_STATE.showAddForm = !TEAM_STATE.showAddForm;
  const st = APP_STATE?.studios?.find((s) => s.id === ACTIVE_STUDIO_ID) || APP_STATE?.studios?.[0];
  const wrapper = document.getElementById('teamEngineersCard');
  if (wrapper && st) wrapper.outerHTML = renderTeamEngineersSection(st);
}

async function submitAddEngineer(studioId) {
  const name = (document.getElementById('newEngName')?.value || '').trim();
  const phone = (document.getElementById('newEngPhone')?.value || '').trim().replace(/\D/g, '').slice(-10);
  const pin = (document.getElementById('newEngPin')?.value || '').trim();
  if (!name) return alert('Please enter the engineer name.');
  if (phone.length !== 10) return alert('Please enter a valid 10-digit mobile number.');
  if (!/^\d{6}$/.test(pin)) return alert('PIN must be exactly 6 digits.');

  try {
    await apiCall('/api/studio/team/add', { studio_id: studioId, name, phone, pin });
    TEAM_STATE.showAddForm = false;
    await loadStudioTeam(studioId, true);
    try {
      APP_STATE = await apiCall('/api/state', null, APP_STATE?.selected_date || null);
      renderAll();
    } catch (_) {}
    showToast(`Added Engineer ${name}`);
  } catch (e) {
    alert(e.message || 'Could not add engineer');
  }
}

async function promptResetEngineerPin(studioId, userId, name) {
  const newPin = prompt(`Enter a new 6-digit PIN for ${name}:`);
  if (newPin === null) return;
  const pinTrim = String(newPin).trim();
  if (!/^\d{6}$/.test(pinTrim)) {
    alert('PIN must be exactly 6 digits.');
    return;
  }
  try {
    await apiCall('/api/studio/team/update', { studio_id: studioId, user_id: userId, new_pin: pinTrim });
    showToast(`PIN reset for ${name}`);
  } catch (e) {
    alert(e.message || 'Could not reset PIN');
  }
}

async function toggleEngineerActive(studioId, userId, nextActive) {
  try {
    await apiCall('/api/studio/team/update', {
      studio_id: studioId,
      user_id: userId,
      is_active: nextActive ? 1 : 0,
    });
    await loadStudioTeam(studioId, true);
    try {
      APP_STATE = await apiCall('/api/state', null, APP_STATE?.selected_date || null);
      renderAll();
    } catch (_) {}
    showToast(nextActive ? 'Engineer account reactivated' : 'Engineer account deactivated');
  } catch (e) {
    alert(e.message || 'Could not update engineer status');
  }
}

async function toggleOwnerWorksAsEngineer(studioId, checked) {
  try {
    const res = await apiCall('/api/studio/team/toggle-owner-engineer', {
      studio_id: studioId,
      owner_works_as_engineer: checked ? 1 : 0,
    });
    TEAM_STATE.owner_works_as_engineer = !!res.owner_works_as_engineer;
    try {
      APP_STATE = await apiCall('/api/state', null, APP_STATE?.selected_date || null);
      renderAll();
    } catch (_) {}
    showToast(checked ? 'You are now listed in the Engineer dropdown' : 'Removed Owner from the Engineer dropdown');
  } catch (e) {
    alert(e.message || 'Could not update owner-engineer setting');
    const toggle = document.getElementById('ownerWorksAsEngToggle');
    if (toggle) toggle.checked = !checked;
  }
}

async function submitStudioTaxProfile(studioId) {
  const gstRegistered = document.getElementById('editStudioGstReg').value === '1' ? 1 : 0;
  const gstin = document.getElementById('editStudioGstin').value.trim().toUpperCase();
  const partnerType = document.getElementById('editStudioPartnerType')?.value === 'solo' ? 'solo' : 'studio';
  const upiId = (document.getElementById('editStudioUpiId')?.value || '').trim();
  const allowRemoteSessions = document.getElementById('editStudioAllowRemote')?.checked ? 1 : 0;
  const panNumber = (document.getElementById('editStudioPan')?.value || '').trim().toUpperCase();

  if (gstRegistered && (!gstin || gstin.length < 15)) {
    alert('Please enter a valid 15-character GSTIN.');
    return;
  }
  if (panNumber && !/^[A-Z]{5}[0-9]{4}[A-Z]$/.test(panNumber)) {
    alert('PAN must be a valid 10-character alphanumeric PAN (e.g., ABCDE1234F).');
    return;
  }

  try {
    const data = await apiCall('/api/studios/update-tax-profile', {
      studio_id: studioId,
      gst_registered: gstRegistered,
      gstin: gstin,
      partner_type: partnerType,
      upi_id: upiId,
      allow_remote_sessions: allowRemoteSessions,
      pan_number: panNumber,
      selected_date: APP_STATE.selected_date,
    });
    closeModal('taxProfileModal');
    APP_STATE = data.state || APP_STATE;
    renderAll();
    showToast(`Profile updated: ${partnerType === 'solo' ? 'Solo Technician' : 'Studio Facility'} · ${gstRegistered ? 'GST (' + gstin + ')' : 'Bill of Supply'}`);
  } catch (e) {
    alert(e.message || 'Could not update tax profile');
  }
}

function openOnboardStudioModal() {
  document.getElementById('onboardStudioModal').classList.add('open');
}

async function submitNewStudio() {
  const name = document.getElementById('newStuName').value.trim();
  if (!name) return;
  const gstRegistered = document.getElementById('newStuGstRegistered') ? document.getElementById('newStuGstRegistered').value : '1';
  const gstin = document.getElementById('newStuGstin') ? document.getElementById('newStuGstin').value.trim() : '';

  const bankHolder = document.getElementById('newStuBankHolder')?.value.trim() || '';
  const bankName = document.getElementById('newStuBankName')?.value.trim() || '';
  const bankAcc = (document.getElementById('newStuBankAcc')?.value || '').replace(/\s+/g, '').trim();
  const bankIfsc = (document.getElementById('newStuBankIfsc')?.value || '').trim().toUpperCase();
  const upiId = document.getElementById('newStuUpi')?.value.trim() || '';

  APP_STATE = await apiCall('/api/studios/claim-or-create', {
    name,
    locality: document.getElementById('newStuLocality').value.trim(),
    primary_service: document.getElementById('newStuService').value,
    hourly_rate: Number(document.getElementById('newStuRate').value || 1200),
    phone: document.getElementById('newStuPhone').value.trim(),
    bank_holder_name: bankHolder,
    bank_name: bankName,
    bank_account_number: bankAcc,
    bank_ifsc: bankIfsc,
    upi_id: upiId,
    cover_photo: document.getElementById('newStuPhoto').value.trim(),
    gst_registered: Number(gstRegistered),
    gstin: gstin,
    selected_date: APP_STATE.selected_date,
  });
  closeModal('onboardStudioModal');
  ACTIVE_STUDIO_ID = APP_STATE.studios[0].id;
  renderAll();
  showToast(`${name} published with dedicated studio URL & T+1 bank payout routing`);
}

async function promptAddStudioPhoto(studioId) {
  const url = prompt(
    'Paste a high-resolution studio photo URL:',
    'https://images.unsplash.com/photo-1511671782779-c97d3d27a1d4?auto=format&fit=crop&w=1200&q=85'
  );
  if (!url) return;
  try {
    APP_STATE = await apiCall('/api/studios/add-photo', {
      studio_id: studioId,
      photo_url: url,
      selected_date: APP_STATE.selected_date,
    });
    renderAll();
    showToast('Studio cover & gallery photo updated');
  } catch (e) {
    showToast(e.message || 'Upgrade to Pro (₹1,499/mo) to update gallery photos');
  }
}

function closeModal(id) {
  document.getElementById(id)?.classList.remove('open');
}

function formatHourList(hours) {
  if (!hours || hours.length === 0) return '';
  return hours.map((h) => `${h > 12 ? h - 12 : h}${h >= 12 ? 'PM' : 'AM'}`).join(', ');
}

function showToast(msg) {
  const el = document.getElementById('toast');
  if (!el) return;
  el.textContent = msg;
  el.style.display = 'block';
  clearTimeout(window._toastTimer);
  window._toastTimer = setTimeout(() => {
    el.style.display = 'none';
  }, 3800);
}

function escapeHtml(str) {
  return String(str ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function _ensureDynamicModal(id, title, bodyHtml) {
  let backdrop = document.getElementById(id);
  if (!backdrop) {
    backdrop = document.createElement('div');
    backdrop.id = id;
    backdrop.className = 'modal-backdrop';
    backdrop.innerHTML = `
      <div class="modal" style="max-width:560px; width:95%; max-height:90vh; overflow-y:auto;">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:12px;">
          <h3 id="${id}Title" style="font-size:1rem; font-weight:800;"></h3>
          <button type="button" class="btn btn-ghost" style="padding:4px 8px;" onclick="closeModal('${id}')">✕</button>
        </div>
        <div id="${id}Body"></div>
      </div>
    `;
    document.body.appendChild(backdrop);
  }
  const titleEl = document.getElementById(`${id}Title`);
  const bodyEl = document.getElementById(`${id}Body`);
  if (titleEl) titleEl.textContent = title;
  if (bodyEl) bodyEl.innerHTML = bodyHtml;
  backdrop.classList.add('open');
}

function openDirectBookingModal(studioId, preselectedDate, prefillName, prefillPhone, prefillOpts = null) {
  if (!APP_STATE) return;
  const studio = APP_STATE.studios.find((s) => s.id === studioId) || APP_STATE.studios[0];
  if (!studio) return;
  ACTIVE_DIRECT_QUOTATION_ID = prefillOpts?.quotationId || null;
  const rooms = studio.rooms || [];
  const engineers = (APP_STATE.engineers || []).filter((e) => e.studio_id === studio.id);
  const shiftPresets = APP_STATE.shift_presets || [];
  const dateVal = preselectedDate || APP_STATE.selected_date || new Date().toISOString().slice(0, 10);
  const defaultRate = rooms[0] ? Number(rooms[0].hourly_rate || 1500) : 1500;
  const prefillRoomId = prefillOpts?.roomId || '';
  const prefillProject = prefillOpts?.projectTitle || '';
  const prefillRateMode = prefillOpts?.rateMode || 'hourly';
  const prefillNegAmt = prefillOpts?.negotiatedAmount !== undefined ? Number(prefillOpts.negotiatedAmount) : defaultRate;

  const hourCheckboxes = Array.from({ length: 12 }, (_, idx) => 9 + idx)
    .map((hr) => {
      const disp = `${hr <= 12 ? hr : hr - 12}${hr < 12 ? 'AM' : 'PM'}`;
      return `<label style="display:inline-flex; align-items:center; gap:4px; font-size:0.74rem; padding:4px 8px; border:1px solid var(--border); border-radius:6px; cursor:pointer; background:#fff;">
        <input type="checkbox" class="db-hour-cb" value="${hr}" ${hr === 10 ? 'checked' : ''} onchange="_onDirectHoursChanged('${studio.id}')"/>
        <span>${disp}</span>
      </label>`;
    })
    .join('');

  const bodyHtml = `
    <div style="display:grid; gap:10px;">
      <div id="dbInlineError" style="display:none; padding:8px 10px; border-radius:8px; background:#fef2f2; border:1px solid #fca5a5; color:#b91c1c; font-size:0.76rem; font-weight:700;"></div>
      <div style="display:grid; grid-template-columns:1fr 1fr; gap:8px;">
        <div>
          <label style="font-size:0.74rem; font-weight:700;">1. Client Name *</label>
          <input id="dbCreatorName" class="field" placeholder="e.g. Mani Ratnam" value="${escapeHtml(prefillName || '')}" />
        </div>
        <div>
          <label style="font-size:0.74rem; font-weight:700;">2. Mobile Number * (10-digit)</label>
          <input id="dbCreatorPhone" type="tel" maxlength="14" class="field" placeholder="e.g. 9840012345" value="${escapeHtml(prefillPhone || '')}" />
        </div>
      </div>
      <div>
        <label style="font-size:0.74rem; font-weight:700;">3. Project / Film Title *</label>
        <input id="dbProjectTitle" class="field" placeholder="e.g. Thug Life Trailer Mix" value="${escapeHtml(prefillProject)}" />
      </div>
      <div style="display:grid; grid-template-columns:1fr 1fr; gap:8px;">
        <div>
          <label style="font-size:0.74rem; font-weight:700;">4. Room *</label>
          <select id="dbRoomId" class="select-field" onchange="_recalcDirectBookingRate('${studio.id}')">
            ${rooms.map((r) => `<option value="${r.id}" ${prefillRoomId === r.id ? 'selected' : ''} data-rate="${r.hourly_rate}" data-half="${r.half_day_rate}" data-full="${r.full_day_rate}" data-overnight="${r.overnight_rate || r.full_day_rate}">${escapeHtml(r.name)} (₹${Number(r.hourly_rate).toLocaleString('en-IN')}/hr)</option>`).join('')}
          </select>
        </div>
        <div>
          <label style="font-size:0.74rem; font-weight:700;">5. Engineer (Optional)</label>
          <select id="dbEngineerId" class="select-field">
            <option value="">No Engineer Assigned</option>
            ${engineers.map((e) => `<option value="${e.id}">${escapeHtml(e.name)}</option>`).join('')}
          </select>
        </div>
      </div>
      <div style="display:grid; grid-template-columns:1fr 1fr; gap:8px;">
        <div>
          <label style="font-size:0.74rem; font-weight:700;">6. Session Date *</label>
          <input id="dbSlotDate" type="date" class="field" value="${dateVal}" />
        </div>
        <div>
          <label style="font-size:0.74rem; font-weight:700;">7a. Shift Preset (Optional)</label>
          <select id="dbShiftId" class="select-field" onchange="_onDirectShiftChanged('${studio.id}')">
            <option value="">Custom Hourly Slots</option>
            ${shiftPresets.map((sp) => `<option value="${sp.id}" data-hours="${(sp.hours || []).join(',')}" data-label="${escapeHtml(sp.name)}">${escapeHtml(sp.name)}</option>`).join('')}
          </select>
        </div>
      </div>
      <div>
        <label style="font-size:0.74rem; font-weight:700; display:block; margin-bottom:4px;">7b. Slot Hours *</label>
        <div style="display:flex; flex-wrap:wrap; gap:6px;">${hourCheckboxes}</div>
      </div>
      <div style="display:grid; grid-template-columns:1fr 1fr; gap:8px; align-items:end;">
        <div>
          <label style="font-size:0.74rem; font-weight:700;">8. Rate Mode</label>
          <select id="dbRateMode" class="select-field" onchange="_recalcDirectBookingRate('${studio.id}')">
            <option value="hourly" ${prefillRateMode === 'hourly' ? 'selected' : ''}>Hourly</option>
            <option value="package" ${prefillRateMode === 'package' ? 'selected' : ''}>Package</option>
            <option value="complimentary" ${prefillRateMode === 'complimentary' ? 'selected' : ''}>Complimentary</option>
          </select>
        </div>
        <div id="dbLiveTotalBox" style="padding:8px 10px; border-radius:8px; background:var(--surface-2); border:1px solid var(--border); font-size:0.8rem; font-weight:800; color:var(--brand);">
          Total Preview: ₹${prefillNegAmt.toLocaleString('en-IN')}
        </div>
      </div>
      <div id="dbNegotiatedBox" style="display:${prefillRateMode === 'package' ? 'block' : 'none'};">
        <label style="font-size:0.74rem; font-weight:700;">Negotiated Package Amount (₹) *</label>
        <input id="dbNegotiatedAmount" type="number" min="0" class="field" value="${prefillNegAmt}" oninput="_recalcDirectBookingRate('${studio.id}')" />
      </div>
      <div style="display:grid; grid-template-columns:1fr 1fr; gap:8px;">
        <div>
          <label style="font-size:0.74rem; font-weight:700;">9a. Advance Received (₹)</label>
          <input id="dbAdvanceAmount" type="number" min="0" class="field" value="0" oninput="_recalcDirectBookingRate('${studio.id}')" />
        </div>
        <div>
          <label style="font-size:0.74rem; font-weight:700;">9b. Payment Method</label>
          <select id="dbPaymentMethod" class="select-field" onchange="_onDirectPayMethodChanged()">
            <option value="cash">Cash</option>
            <option value="upi">UPI</option>
            <option value="bank_transfer">Bank Transfer</option>
            <option value="credit">Credit</option>
            <option value="complimentary">Complimentary</option>
          </select>
        </div>
      </div>
      <div style="display:grid; grid-template-columns:1fr 1fr; gap:8px; align-items:center;">
        <label style="display:flex; align-items:center; gap:6px; font-size:0.76rem; font-weight:700; cursor:pointer;">
          <input id="dbIsCredit" type="checkbox" onchange="_recalcDirectBookingRate('${studio.id}')" />
          <span>10. Credit Booking</span>
        </label>
        <div id="dbDueDateBox">
          <label style="font-size:0.74rem; font-weight:700;">Payment Due Date</label>
          <input id="dbDueDate" type="date" class="field" />
        </div>
      </div>
      <div>
        <label style="font-size:0.74rem; font-weight:700;">11. Internal Studio Notes <span style="color:var(--text-secondary); font-weight:500;">(Internal only — hidden from client)</span></label>
        <textarea id="dbNotes" class="field" rows="2" placeholder="Internal only — hidden from client..."></textarea>
      </div>
      <div style="display:grid; grid-template-columns:1fr 1fr; gap:8px;">
        <div>
          <label style="font-size:0.74rem; font-weight:700;">On-Site Attendee Name (Optional)</label>
          <input id="dbAttendeeName" type="text" class="field" placeholder="Director / AD Name" />
        </div>
        <div>
          <label style="font-size:0.74rem; font-weight:700;">On-Site Attendee Mobile (Optional)</label>
          <input id="dbAttendeePhone" type="tel" class="field" placeholder="10-digit mobile" />
        </div>
      </div>
      <div style="display:flex; justify-content:flex-end; gap:8px; margin-top:4px;">
        <button type="button" class="btn btn-ghost" onclick="closeModal('directBookingModal')">Cancel</button>
        <button type="button" id="dbSubmitBtn" class="btn btn-emerald" onclick="submitDirectBooking('${studio.id}')">Save Direct Booking →</button>
      </div>
    </div>
  `;
  _ensureDynamicModal('directBookingModal', '⚡ Add Direct Booking (0% Commission)', bodyHtml);
  _recalcDirectBookingRate(studio.id);
}

function _onDirectShiftChanged(studioId) {
  const shiftSel = document.getElementById('dbShiftId');
  const opt = shiftSel?.options[shiftSel.selectedIndex];
  const hrsStr = opt?.getAttribute('data-hours') || '';
  if (hrsStr) {
    const shiftHrs = hrsStr.split(',').map((s) => Number(s.trim())).filter((n) => !Number.isNaN(n));
    document.querySelectorAll('.db-hour-cb').forEach((cb) => {
      cb.checked = shiftHrs.includes(Number(cb.value));
    });
  }
  _recalcDirectBookingRate(studioId);
}

function _onDirectHoursChanged(studioId) {
  const shiftSel = document.getElementById('dbShiftId');
  if (shiftSel) shiftSel.value = '';
  _recalcDirectBookingRate(studioId);
}

function _onDirectPayMethodChanged() {
  const pm = document.getElementById('dbPaymentMethod')?.value || 'cash';
  const creditCb = document.getElementById('dbIsCredit');
  if (pm === 'credit' && creditCb) {
    creditCb.checked = true;
  }
}

function _recalcDirectBookingRate(studioId) {
  const rateMode = document.getElementById('dbRateMode')?.value || 'hourly';
  const negBox = document.getElementById('dbNegotiatedBox');
  const amtEl = document.getElementById('dbNegotiatedAmount');
  const advEl = document.getElementById('dbAdvanceAmount');
  const pmEl = document.getElementById('dbPaymentMethod');
  const liveBox = document.getElementById('dbLiveTotalBox');
  const dueBox = document.getElementById('dbDueDateBox');
  const isCredit = Boolean(document.getElementById('dbIsCredit')?.checked);

  if (negBox) negBox.style.display = rateMode === 'package' ? 'block' : 'none';

  let total = 0;
  if (rateMode === 'complimentary') {
    total = 0;
    if (amtEl) amtEl.value = 0;
    if (advEl) advEl.value = 0;
    if (pmEl) pmEl.value = 'complimentary';
  } else if (rateMode === 'package') {
    total = Math.max(0, Number(amtEl?.value || 0));
  } else {
    const roomSel = document.getElementById('dbRoomId');
    const opt = roomSel?.options[roomSel.selectedIndex];
    const shiftId = document.getElementById('dbShiftId')?.value || '';
    if (shiftId) {
      if (shiftId === 'overnight') total = Number(opt?.getAttribute('data-overnight') || 0);
      else if (shiftId === 'fullday') total = Number(opt?.getAttribute('data-full') || 0);
      else total = Number(opt?.getAttribute('data-half') || 0);
    } else {
      const hrRate = Number(opt?.getAttribute('data-rate') || 1500);
      const hrs = document.querySelectorAll('.db-hour-cb:checked').length || 0;
      total = hrRate * hrs;
    }
    if (amtEl) amtEl.value = total;
  }

  if (liveBox) {
    liveBox.textContent =
      rateMode === 'complimentary'
        ? 'Total Preview: ₹0 (Complimentary)'
        : `Total Preview: ₹${total.toLocaleString('en-IN')}`;
  }
  const adv = Math.max(0, Number(advEl?.value || 0));
  if (dueBox) {
    const showDue = rateMode !== 'complimentary' && (isCredit || adv < total);
    dueBox.style.opacity = showDue ? '1' : '0.45';
  }
}

async function submitDirectBooking(studioId) {
  const errEl = document.getElementById('dbInlineError');
  const showErr = (msg) => {
    if (errEl) {
      errEl.textContent = msg;
      errEl.style.display = 'block';
    } else {
      showToast(msg);
    }
  };
  if (errEl) errEl.style.display = 'none';

  const creator_name = (document.getElementById('dbCreatorName')?.value || '').trim();
  const rawPhone = (document.getElementById('dbCreatorPhone')?.value || '').replace(/\D/g, '');
  const creator_phone = rawPhone.length > 10 && rawPhone.startsWith('91') ? rawPhone.slice(-10) : rawPhone;
  const project_title = (document.getElementById('dbProjectTitle')?.value || '').trim();
  const room_id = document.getElementById('dbRoomId')?.value || '';
  const engineer_id = document.getElementById('dbEngineerId')?.value || '';
  const slot_date = document.getElementById('dbSlotDate')?.value || '';
  const shiftSel = document.getElementById('dbShiftId');
  const shift_id = shiftSel?.value || null;
  const shift_label = shift_id ? (shiftSel.options[shiftSel.selectedIndex]?.getAttribute('data-label') || null) : null;
  const session_mode = shift_id ? 'shift' : 'hourly';
  const rate_mode = document.getElementById('dbRateMode')?.value || 'hourly';
  const negotiated_amount = Number(document.getElementById('dbNegotiatedAmount')?.value || 0);
  const advance_amount = Number(document.getElementById('dbAdvanceAmount')?.value || 0);
  const advance_payment_method = document.getElementById('dbPaymentMethod')?.value || 'cash';
  const payment_due_date = document.getElementById('dbDueDate')?.value || '';
  const is_credit_booking = Boolean(document.getElementById('dbIsCredit')?.checked);
  const booking_notes = (document.getElementById('dbNotes')?.value || '').trim();
  const attendee_name = (document.getElementById('dbAttendeeName')?.value || '').trim();
  const attendee_phone = (document.getElementById('dbAttendeePhone')?.value || '').trim();
  let slot_hours = Array.from(document.querySelectorAll('.db-hour-cb:checked')).map((el) => Number(el.value));
  if (shift_id && slot_hours.length === 0) {
    const hrsStr = shiftSel.options[shiftSel.selectedIndex]?.getAttribute('data-hours') || '';
    if (hrsStr) slot_hours = hrsStr.split(',').map((s) => Number(s.trim())).filter((n) => !Number.isNaN(n));
  }

  if (!creator_name) return showErr('Client Name is required.');
  if (!/^[6-9]\d{9}$/.test(creator_phone)) return showErr('Enter a valid 10-digit Indian mobile number.');
  if (!project_title) return showErr('Project / Film Title is required.');
  if (!room_id) return showErr('Room selection is required.');
  if (!slot_date) return showErr('Session Date is required.');
  if (slot_hours.length === 0 && !shift_id) return showErr('Select at least one Slot Hour or Shift.');

  try {
    const res = await fetch('/api/bookings/create-direct', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        studio_id: studioId,
        creator_name,
        creator_phone,
        project_title,
        room_id,
        engineer_id: engineer_id || null,
        slot_date,
        slot_hours,
        session_mode,
        shift_id,
        shift_label,
        rate_mode,
        negotiated_amount,
        advance_amount,
        advance_payment_method,
        is_credit_booking,
        payment_due_date,
        booking_notes,
        attendee_name,
        attendee_phone,
        quotation_id: ACTIVE_DIRECT_QUOTATION_ID || undefined,
        selected_date: APP_STATE?.selected_date || slot_date,
        idempotency_key: `ui-dir-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
      }),
    });
    const data = await res.json();
    if (!res.ok) {
      return showErr(data.error || 'Failed to create direct booking.');
    }
    ACTIVE_DIRECT_QUOTATION_ID = null;
    APP_STATE = data;
    closeModal('directBookingModal');
    if (STUDIO_SUBTAB === 'quotes') {
      await fetchStudioQuotations(false);
    }
    renderAll();
    showToast(`Direct booking #${data.created_booking_code || ''} added!`);
  } catch (err) {
    showErr(`Network error: ${err.message}`);
  }
}

function openRecordPaymentModal(bookingId) {
  const bk = (APP_STATE?.bookings || []).find((b) => b.id === bookingId);
  if (!bk) return;
  const rem = Number(bk.remaining_balance || 0);
  const bodyHtml = `
    <div style="display:grid; gap:10px;">
      <div style="font-size:0.8rem; color:var(--text-secondary);">
        Booking <strong>#${escapeHtml(bk.booking_code)}</strong> · ${escapeHtml(bk.creator_project)}<br/>
        Remaining Balance: <strong style="color:var(--brand);">₹${rem.toLocaleString('en-IN')}</strong>
      </div>
      <div>
        <label style="font-size:0.74rem; font-weight:700;">Amount Received (₹) *</label>
        <input id="rpAmount" type="number" min="1" max="${rem}" class="field" value="${rem}" />
      </div>
      <div>
        <label style="font-size:0.74rem; font-weight:700;">Payment Method</label>
        <select id="rpMethod" class="select-field">
          <option value="upi">UPI</option>
          <option value="cash">Cash</option>
          <option value="bank_transfer">Bank Transfer</option>
        </select>
      </div>
      <div>
        <label style="font-size:0.74rem; font-weight:700;">Transaction / UTR Reference (Optional)</label>
        <input id="rpRef" class="field" placeholder="e.g. UPI-43219876" />
      </div>
      <div style="display:flex; justify-content:flex-end; gap:8px; margin-top:4px;">
        <button type="button" class="btn btn-ghost" onclick="closeModal('recordPaymentModal')">Cancel</button>
        <button type="button" class="btn btn-emerald" onclick="submitRecordPayment('${bk.id}')">Record Payment →</button>
      </div>
    </div>
  `;
  _ensureDynamicModal('recordPaymentModal', '💳 Record Offline Payment', bodyHtml);
}

async function submitRecordPayment(bookingId) {
  const payment_amount = Number(document.getElementById('rpAmount')?.value || 0);
  const payment_method = document.getElementById('rpMethod')?.value || 'upi';
  const transaction_reference = (document.getElementById('rpRef')?.value || '').trim();
  if (payment_amount <= 0) {
    showToast('Enter a valid positive payment amount.');
    return;
  }
  await updateBookingTracking(bookingId, {
    payment_amount,
    payment_method,
    transaction_reference,
    idempotency_key: `ui-pay-${bookingId}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
  });
  closeModal('recordPaymentModal');
}

async function updateBookingTracking(bookingId, patch) {
  try {
    const res = await fetch('/api/bookings/update-tracking', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        booking_id: bookingId,
        selected_date: APP_STATE?.selected_date,
        ...patch,
      }),
    });
    const data = await res.json();
    if (!res.ok) {
      showToast(data.error || 'Failed to update booking tracking.');
      return;
    }
    APP_STATE = data;
    if (STUDIO_SUBTAB === 'pending') {
      await fetchPendingPaymentsLedger(false);
    }
    renderAll();
    showToast('Booking tracking updated!');
  } catch (err) {
    showToast(`Network error: ${err.message}`);
  }
}

async function fetchPendingPaymentsLedger(shouldRender = true) {
  const studio = (APP_STATE?.studios || []).find((s) => s.id === ACTIVE_STUDIO_ID) || APP_STATE?.studios?.[0];
  if (!studio) return;
  try {
    const res = await fetch(`/api/studio/pending-payments?studio_id=${encodeURIComponent(studio.id)}`);
    if (!res.ok) return;
    PENDING_LEDGER_DATA = await res.json();
    if (shouldRender && CURRENT_PAGE === 'studio-os' && STUDIO_SUBTAB === 'pending') {
      renderStudioOSPage();
    }
  } catch (err) {
    console.warn('Failed to fetch pending payments ledger:', err);
  }
}

function setPendingLedgerFilter(filterKey) {
  PENDING_LEDGER_FILTER = filterKey;
  renderStudioOSPage();
}

function renderPendingPaymentsSection(studio) {
  if (studio.has_pro === false || studio.subscription_tier === 'free') {
    return renderProUpgradeCard('Pending Payments Ledger & 1-Click WhatsApp Reminders', studio.id);
  }
  if (!PENDING_LEDGER_DATA || PENDING_LEDGER_DATA.studio_id !== studio.id) {
    setTimeout(() => fetchPendingPaymentsLedger(true), 0);
  }
  const summary = PENDING_LEDGER_DATA?.summary || {
    total_outstanding_paise: 0,
    overdue_paise: 0,
    due_soon_paise: 0,
    collected_this_month_paise: 0,
    overdue_count: 0,
    unpaid_booking_count: 0,
  };
  const allItems = PENDING_LEDGER_DATA?.items || [];
  const filtered = allItems.filter((it) => {
    if (PENDING_LEDGER_FILTER === 'overdue') return it.days_overdue > 0 || it.payment_status === 'overdue';
    if (PENDING_LEDGER_FILTER === 'partially_paid') return it.payment_status === 'partially_paid' || it.payment_status === 'advance_received';
    if (PENDING_LEDGER_FILTER === 'credit') return Boolean(it.is_credit_booking);
    return true;
  });

  const fmtPaise = (p) => `₹${Math.round(Number(p || 0) / 100).toLocaleString('en-IN')}`;
  const filters = [
    { key: 'all', label: `All Pending (${allItems.length})` },
    { key: 'overdue', label: `Overdue (${allItems.filter((i) => i.days_overdue > 0 || i.payment_status === 'overdue').length})` },
    { key: 'partially_paid', label: 'Partially Paid' },
    { key: 'credit', label: 'Credit Bookings' },
  ];

  return `
    <div style="margin-bottom:18px;">
      <div class="grid-4" style="margin-bottom:14px;">
        <div class="card-box">
          <div style="font-size:0.7rem; color:var(--text-secondary);">Total Outstanding</div>
          <div class="mono-num" style="font-size:1.3rem; font-weight:800; color:var(--brand); margin-top:2px;">${fmtPaise(summary.total_outstanding_paise)}</div>
        </div>
        <div class="card-box">
          <div style="font-size:0.7rem; color:var(--text-secondary);">Overdue (${summary.overdue_count || 0})</div>
          <div class="mono-num" style="font-size:1.3rem; font-weight:800; color:#b91c1c; margin-top:2px;">${fmtPaise(summary.overdue_paise)}</div>
        </div>
        <div class="card-box">
          <div style="font-size:0.7rem; color:var(--text-secondary);">Due Within 7 Days</div>
          <div class="mono-num" style="font-size:1.3rem; font-weight:800; color:var(--gold); margin-top:2px;">${fmtPaise(summary.due_soon_paise)}</div>
        </div>
        <div class="card-box">
          <div style="font-size:0.7rem; color:var(--text-secondary);">Collected This Month</div>
          <div class="mono-num" style="font-size:1.3rem; font-weight:800; color:#047857; margin-top:2px;">${fmtPaise(summary.collected_this_month_paise)}</div>
        </div>
      </div>

      <div class="card-box">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:12px;">
          <h2 style="font-size:0.96rem; font-weight:700;">Pending Payments Ledger</h2>
          <div style="display:flex; gap:6px; flex-wrap:wrap;">
            ${filters
              .map(
                (f) => `<button type="button" class="btn ${PENDING_LEDGER_FILTER === f.key ? 'btn-emerald' : 'btn-ghost'}" style="padding:5px 10px; font-size:0.72rem;" onclick="setPendingLedgerFilter('${f.key}')">${f.label}</button>`
              )
              .join('')}
          </div>
        </div>
        ${
          filtered.length === 0
            ? `<p style="font-size:0.8rem; color:var(--text-secondary);">No pending payments matching this filter.</p>`
            : filtered
                .map((it) => {
                  const isOverdue = it.days_overdue > 0 || it.payment_status === 'overdue';
                  return `
                    <div class="row-item" style="flex-direction:column; align-items:stretch; gap:8px;">
                      <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:10px; flex-wrap:wrap;">
                        <div style="flex:1 1 240px;">
                          <div style="font-weight:700; font-size:0.86rem; display:flex; align-items:center; flex-wrap:wrap; gap:6px;">
                            <span>${escapeHtml(it.creator_name)} · ${escapeHtml(it.project_title)}</span>
                            <span class="tag mono-num">#${escapeHtml(it.booking_code)}</span>
                            <span class="tag" style="background:${it.booking_source === 'direct' ? '#dbeafe' : '#f1f5f9'}; color:${it.booking_source === 'direct' ? '#1d4ed8' : '#475569'}; font-weight:800; text-transform:uppercase;">${it.booking_source === 'direct' ? 'DIRECT' : 'MARKETPLACE'}</span>
                            ${
                              isOverdue
                                ? `<span class="tag" style="background:#fef2f2; color:#b91c1c; border-color:#fca5a5; font-weight:800;">${it.days_overdue > 0 ? `${it.days_overdue} days overdue` : 'OVERDUE'}</span>`
                                : it.payment_due_date
                                ? `<span class="tag">Due: ${escapeHtml(it.payment_due_date)}</span>`
                                : ''
                            }
                          </div>
                          <div class="mono-num" style="font-size:0.74rem; color:var(--brand); font-weight:700; margin-top:4px;">
                            Gross: ${fmtPaise(it.gross_total_paise)} · Paid: ${fmtPaise(it.paid_paise)} · Balance Due: ${fmtPaise(it.balance_due_paise)}
                          </div>
                          ${
                            it.last_reminded_at
                              ? `<div style="font-size:0.7rem; color:var(--text-secondary); margin-top:2px;">📲 Last reminded: ${escapeHtml(it.last_reminded_at)}</div>`
                              : ''
                          }
                          ${
                            (it.payments || []).length > 0
                              ? `<details style="margin-top:4px; font-size:0.72rem;">
                                  <summary style="cursor:pointer; color:#0369a1; font-weight:700;">💳 Payment History (${it.payments.length})</summary>
                                  <div style="margin-top:4px; padding:6px 8px; background:#f8fafc; border-radius:6px; border:1px solid #e2e8f0;">
                                    ${it.payments
                                      .map(
                                        (pm) => `<div style="display:flex; justify-content:space-between; padding:2px 0; border-bottom:1px dashed #e2e8f0;">
                                          <span><strong>₹${(Number(pm.amount_paise || 0) / 100).toLocaleString('en-IN')}</strong> · ${escapeHtml(String(pm.payment_method || '').toUpperCase())}</span>
                                          <span style="color:var(--text-secondary);">${escapeHtml(pm.created_at || '')}</span>
                                        </div>`
                                      )
                                      .join('')}
                                  </div>
                                </details>`
                              : ''
                          }
                        </div>
                        <div style="display:flex; gap:6px; flex-wrap:wrap; align-items:center;">
                          <button type="button" class="btn btn-emerald" style="padding:6px 10px; font-size:0.74rem;" onclick="openRecordPaymentModal('${it.booking_id}')">💳 Record Payment</button>
                          <button type="button" class="btn btn-ghost" style="padding:6px 10px; font-size:0.74rem; color:#047857; border-color:#a7f3d0; background:#f0fdf4; font-weight:700;" onclick="sendWhatsAppPaymentReminder('${it.booking_id}')">📲 WhatsApp Reminder</button>
                        </div>
                      </div>
                    </div>
                  `;
                })
                .join('')
        }
      </div>
    </div>
  `;
}

async function sendWhatsAppPaymentReminder(bookingId) {
  const studio = (APP_STATE?.studios || []).find((s) => s.id === ACTIVE_STUDIO_ID) || APP_STATE?.studios?.[0];
  const item = (PENDING_LEDGER_DATA?.items || []).find((i) => i.booking_id === bookingId);
  if (!item || !studio) return;

  const digits = String(item.creator_phone || '').replace(/\D/g, '');
  const phone10 = digits.length >= 10 ? digits.slice(-10) : digits;
  const balInr = Math.round(Number(item.balance_due_paise || 0) / 100).toLocaleString('en-IN');
  const duePart = item.payment_due_date ? `\nDue Date: ${item.payment_due_date}` : '';
  const payLinkPartEn = item.pay_link ? `\n\nPay securely here: ${item.pay_link}` : '';
  const payLinkPartTa = item.pay_link ? `\n\nபாதுகாப்பாக பணம் செலுத்த: ${item.pay_link}` : '';
  const isTa = typeof APP_LANG !== 'undefined' && APP_LANG === 'ta';
  const msg = isTa
    ? `வணக்கம் ${item.creator_name},\n\n${studio.name} சார்பாக நினைவூட்டல்:\nதிட்டம்: ${item.project_title}\nபதிவு எண்: #${item.booking_code}\nநிலுவைத் தொகை: ₹${balInr}${duePart}${payLinkPartTa}\n\nதயவுசெய்து நிலுவைத் தொகையை விரைவில் செலுத்தவும். நன்றி!`
    : `Hi ${item.creator_name},\n\nGentle payment reminder from ${studio.name}:\nProject: ${item.project_title}\nBooking: #${item.booking_code}\nBalance Due: ₹${balInr}${duePart}${payLinkPartEn}\n\nPlease settle the balance at your convenience. Thank you!`;

  window.open(`https://wa.me/91${phone10}?text=${encodeURIComponent(msg)}`, '_blank');

  try {
    const res = await fetch('/api/bookings/record-reminder', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ booking_id: bookingId, channel: 'whatsapp' }),
    });
    const data = await res.json();
    if (res.ok && data.last_reminded_at) {
      item.last_reminded_at = data.last_reminded_at;
      renderStudioOSPage();
      showToast('WhatsApp reminder logged!');
    }
  } catch (err) {
    console.warn('Reminder log failed:', err);
  }
}

async function fetchStudioCustomers(shouldRender = true) {
  const studio = (APP_STATE?.studios || []).find((s) => s.id === ACTIVE_STUDIO_ID) || APP_STATE?.studios?.[0];
  if (!studio) return;
  try {
    const q = encodeURIComponent(CUSTOMERS_DIR_QUERY || '');
    const f = encodeURIComponent(CUSTOMERS_DIR_FILTER || 'all');
    const res = await fetch(`/api/studio/customers?studio_id=${encodeURIComponent(studio.id)}&q=${q}&filter=${f}`);
    if (!res.ok) return;
    CUSTOMERS_DIR_DATA = await res.json();
    if (shouldRender && CURRENT_PAGE === 'studio-os' && STUDIO_SUBTAB === 'customers') {
      renderStudioOSPage();
    }
  } catch (err) {
    console.warn('Failed to fetch studio customers:', err);
  }
}

function setCustomersFilter(filterKey) {
  CUSTOMERS_DIR_FILTER = filterKey;
  fetchStudioCustomers(true);
}

function onCustomersSearchInput(val) {
  CUSTOMERS_DIR_QUERY = val || '';
  clearTimeout(window._custSearchTimer);
  window._custSearchTimer = setTimeout(() => fetchStudioCustomers(true), 220);
}

function renderCustomersDirectorySection(studio) {
  if (!CUSTOMERS_DIR_DATA || CUSTOMERS_DIR_DATA.studio_id !== studio.id) {
    setTimeout(() => fetchStudioCustomers(true), 0);
  }
  const customers = CUSTOMERS_DIR_DATA?.customers || [];
  const fmtPaise = (p) => `₹${Math.round(Number(p || 0) / 100).toLocaleString('en-IN')}`;
  const isOwner = CURRENT_USER?.staff_role !== 'engineer';
  const filters = isOwner
    ? [
        { key: 'all', label: 'All' },
        { key: 'with_balance', label: 'With Balance' },
        { key: 'overdue', label: 'Overdue' },
        { key: 'repeat', label: 'Repeat (2+)' },
      ]
    : [
        { key: 'all', label: 'All' },
        { key: 'repeat', label: 'Repeat (2+)' },
      ];

  return `
    <div class="card-box" style="margin-bottom:18px;">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:12px;">
        <h2 style="font-size:0.96rem; font-weight:700;">Customer Directory &amp; Credit History (${customers.length})</h2>
        <div style="display:flex; gap:6px; flex-wrap:wrap;">
          ${filters
            .map(
              (f) => `<button type="button" class="btn ${CUSTOMERS_DIR_FILTER === f.key ? 'btn-emerald' : 'btn-ghost'}" style="padding:5px 10px; font-size:0.72rem;" onclick="setCustomersFilter('${f.key}')">${f.label}</button>`
            )
            .join('')}
        </div>
      </div>
      <div style="margin-bottom:12px;">
        <input
          type="text"
          class="field"
          placeholder="Search client name, mobile, company, GSTIN, or project..."
          value="${escapeHtml(CUSTOMERS_DIR_QUERY)}"
          oninput="onCustomersSearchInput(this.value)"
        />
      </div>
      ${
        customers.length === 0
          ? `<p style="font-size:0.8rem; color:var(--text-secondary);">No customers found for this filter.</p>`
          : customers
              .map((c) => {
                return `
                  <div class="row-item" style="flex-direction:column; align-items:stretch; gap:8px;">
                    <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:10px; flex-wrap:wrap;">
                      <div style="flex:1 1 260px;">
                        <div style="font-weight:700; font-size:0.88rem; display:flex; align-items:center; flex-wrap:wrap; gap:6px;">
                          <span>${escapeHtml(c.display_name || c.phone_10)}</span>
                          <span class="tag mono-num">+91 ${escapeHtml(c.phone_10)}</span>
                          <span class="tag">${c.total_bookings} Booking${c.total_bookings === 1 ? '' : 's'}</span>
                          ${
                            c.overdue_paise > 0
                              ? `<span class="tag" style="background:#fef2f2; color:#b91c1c; border-color:#fca5a5; font-weight:800;">OVERDUE</span>`
                              : ''
                          }
                          ${
                            c.over_credit_limit
                              ? `<span class="tag" style="background:#fffbeb; color:#b45309; border-color:#fde68a; font-weight:800;">OVER CREDIT LIMIT</span>`
                              : ''
                          }
                        </div>
                        ${
                          c.company_name || c.gstin
                            ? `<div style="font-size:0.74rem; color:var(--text-secondary); margin-top:2px;">
                                ${c.company_name ? escapeHtml(c.company_name) : ''}${c.company_name && c.gstin ? ' · ' : ''}${c.gstin ? `GSTIN: <span class="mono-num">${escapeHtml(c.gstin)}</span>` : ''}
                              </div>`
                            : ''
                        }
                        <div class="mono-num" style="font-size:0.74rem; color:var(--brand); font-weight:700; margin-top:4px;">
                          ${
                            isOwner
                              ? `Total Billed: ${fmtPaise(c.total_billed_paise)} · Paid: ${fmtPaise(c.total_paid_paise)} · Outstanding: ${fmtPaise(c.outstanding_paise)}`
                              : `${c.last_session_date ? `Last Visit: ${escapeHtml(c.last_session_date)}` : 'Operational Profile'}`
                          }
                        </div>
                      </div>
                      <div style="display:flex; gap:6px; flex-wrap:wrap; align-items:center;">
                        <button type="button" class="btn btn-ghost" style="padding:6px 10px; font-size:0.74rem;" onclick="openCustomerDetailModal('${studio.id}', '${escapeHtml(c.phone_10)}')">View History</button>
                        <button type="button" class="btn btn-emerald" style="padding:6px 10px; font-size:0.74rem;" onclick="openDirectBookingModal('${studio.id}', null, '${escapeHtml(c.display_name || '')}', '${escapeHtml(c.phone_10)}')">+ Direct Booking</button>
                        <a href="https://wa.me/91${escapeHtml(c.phone_10)}" target="_blank" class="btn btn-ghost" style="padding:6px 10px; font-size:0.74rem; color:#047857; border-color:#a7f3d0; background:#f0fdf4; font-weight:700;">WhatsApp</a>
                      </div>
                    </div>
                  </div>
                `;
              })
              .join('')
      }
    </div>
  `;
}

async function openCustomerDetailModal(studioId, phone10) {
  try {
    const res = await fetch(`/api/studio/customer-detail?studio_id=${encodeURIComponent(studioId)}&phone=${encodeURIComponent(phone10)}`);
    const data = await res.json();
    if (!res.ok || !data.ok) {
      showToast(data.error || 'Failed to load customer history.');
      return;
    }
    const c = data.customer;
    const fmtPaise = (p) => `₹${Math.round(Number(p || 0) / 100).toLocaleString('en-IN')}`;
    const isOwner = CURRENT_USER?.staff_role !== 'engineer';

    const bodyHtml = `
      <div style="display:grid; gap:12px;">
        <div class="summary-box" style="padding:10px 12px; background:var(--surface-2); border:1px solid var(--border); border-radius:10px;">
          <div style="font-weight:800; font-size:0.95rem;">${escapeHtml(c.display_name || c.phone_10)} · +91 ${escapeHtml(c.phone_10)}</div>
          ${
            isOwner
              ? `<div class="mono-num" style="font-size:0.76rem; color:var(--brand); font-weight:700; margin-top:4px;">
                  Billed: ${fmtPaise(c.total_billed_paise)} · Paid: ${fmtPaise(c.total_paid_paise)} · Outstanding: ${fmtPaise(c.outstanding_paise)}
                </div>`
              : `<div style="font-size:0.76rem; color:var(--text-secondary); margin-top:4px;">
                  ${c.total_bookings || 0} Booking${c.total_bookings === 1 ? '' : 's'}${c.last_session_date ? ` · Last Visit: ${escapeHtml(c.last_session_date)}` : ''}
                </div>`
          }
        </div>
        <div style="display:grid; grid-template-columns:1fr 1fr; gap:8px;">
          <div>
            <label style="font-size:0.74rem; font-weight:700;">Company / Banner</label>
            <input id="cdCompany" class="field" value="${escapeHtml(c.company_name || '')}" placeholder="e.g. Madras Frame Works" />
          </div>
          <div>
            <label style="font-size:0.74rem; font-weight:700;">GSTIN</label>
            <input id="cdGstin" class="field" value="${escapeHtml(c.gstin || '')}" placeholder="33AAAAA0000A1Z5" />
          </div>
        </div>
        ${
          isOwner
            ? `<div style="display:grid; grid-template-columns:1fr 1fr; gap:8px;">
                <div>
                  <label style="font-size:0.74rem; font-weight:700;">Credit Limit (₹)</label>
                  <input id="cdCreditLimit" type="number" min="0" class="field" value="${Math.round(Number(c.credit_limit_paise || 0) / 100)}" />
                </div>
                <div>
                  <label style="font-size:0.74rem; font-weight:700;">Payment Terms (Days)</label>
                  <input id="cdTermsDays" type="number" min="0" class="field" value="${Number(c.default_payment_terms_days || 0)}" />
                </div>
              </div>`
            : ''
        }
        <div>
          <label style="font-size:0.74rem; font-weight:700;">Internal Studio Notes (Hidden from Client)</label>
          <textarea id="cdNotes" class="field" rows="2">${escapeHtml(c.internal_notes || '')}</textarea>
        </div>
        <div style="display:flex; justify-content:flex-end;">
          <button type="button" class="btn btn-emerald" style="padding:7px 14px; font-size:0.76rem;" onclick="saveCustomerProfile('${studioId}', '${escapeHtml(c.phone_10)}', '${escapeHtml(c.display_name || '')}')">Save Profile &amp; Credit Terms</button>
        </div>
        <div>
          <div style="font-size:0.78rem; font-weight:800; margin-bottom:6px;">Bookings (${(c.bookings || []).length})</div>
          ${(c.bookings || [])
            .map(
              (b) => `<div style="font-size:0.74rem; padding:6px 8px; border:1px solid var(--border); border-radius:8px; margin-bottom:4px; display:flex; justify-content:space-between; gap:8px;">
                <span><strong>#${escapeHtml(b.booking_code)}</strong> · ${escapeHtml(b.project_title)} (${escapeHtml(b.slot_date)})</span>
                ${isOwner ? `<span class="mono-num">Due ${fmtPaise(b.balance_due_paise)}</span>` : ''}
              </div>`
            )
            .join('')}
        </div>
        ${
          isOwner
            ? `<div>
          <div style="font-size:0.78rem; font-weight:800; margin-bottom:6px;">Payment Timeline (${(c.payments || []).length})</div>
          ${(c.payments || [])
            .map(
              (pm) => `<div style="font-size:0.74rem; padding:5px 8px; background:#f8fafc; border-radius:6px; margin-bottom:4px; display:flex; justify-content:space-between;">
                <span><strong>${fmtPaise(pm.amount_paise)}</strong> · ${escapeHtml(String(pm.payment_method || '').toUpperCase())} (#${escapeHtml(pm.booking_code || '')})</span>
                <span style="color:var(--text-secondary);">${escapeHtml(pm.created_at || '')}</span>
              </div>`
            )
            .join('')}
        </div>`
            : ''
        }
      </div>
    `;
    _ensureDynamicModal('customerDetailModal', '👤 Customer Profile & Credit History', bodyHtml);
  } catch (err) {
    showToast(`Failed to load customer: ${err.message}`);
  }
}

async function saveCustomerProfile(studioId, phone10, displayName) {
  const company_name = (document.getElementById('cdCompany')?.value || '').trim();
  const gstin = (document.getElementById('cdGstin')?.value || '').trim().toUpperCase();
  const internal_notes = (document.getElementById('cdNotes')?.value || '').trim();
  const creditEl = document.getElementById('cdCreditLimit');
  const termsEl = document.getElementById('cdTermsDays');
  const body = {
    studio_id: studioId,
    phone: phone10,
    display_name: displayName,
    company_name,
    gstin,
    internal_notes,
  };
  if (creditEl) body.credit_limit_paise = Math.max(0, Math.round(Number(creditEl.value || 0) * 100));
  if (termsEl) body.default_payment_terms_days = Math.max(0, Math.round(Number(termsEl.value || 0)));

  try {
    const res = await fetch('/api/studio/customers/update', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    const data = await res.json();
    if (!res.ok) {
      showToast(data.error || 'Failed to save customer profile.');
      return;
    }
    closeModal('customerDetailModal');
    await fetchStudioCustomers(true);
    showToast('Customer profile updated!');
  } catch (err) {
    showToast(`Network error: ${err.message}`);
  }
}

async function fetchStudioQuotations(shouldRender = true) {
  const studio = (APP_STATE?.studios || []).find((s) => s.id === ACTIVE_STUDIO_ID) || APP_STATE?.studios?.[0];
  if (!studio) return;
  try {
    const st = encodeURIComponent(QUOTES_STATUS_FILTER || 'all');
    const q = encodeURIComponent(QUOTES_SEARCH_QUERY || '');
    const res = await fetch(`/api/studio/quotations?studio_id=${encodeURIComponent(studio.id)}&status=${st}&q=${q}`);
    if (!res.ok) return;
    QUOTES_DATA = await res.json();
    if (shouldRender && CURRENT_PAGE === 'studio-os' && STUDIO_SUBTAB === 'quotes') {
      renderStudioOSPage();
    }
  } catch (err) {
    console.warn('Failed to fetch quotations:', err);
  }
}

function setQuotesStatusFilter(statusKey) {
  QUOTES_STATUS_FILTER = statusKey;
  fetchStudioQuotations(true);
}

function onQuotesSearchInput(val) {
  QUOTES_SEARCH_QUERY = val || '';
  clearTimeout(window._quoteSearchTimer);
  window._quoteSearchTimer = setTimeout(() => fetchStudioQuotations(true), 220);
}

function renderQuotationsSection(studio) {
  if (studio.has_pro === false || studio.subscription_tier === 'free') {
    return renderProUpgradeCard('Quotations & Estimates (PDF, WhatsApp & 1-Click Convert)', studio.id);
  }
  if (!QUOTES_DATA || QUOTES_DATA.studio_id !== studio.id) {
    setTimeout(() => fetchStudioQuotations(true), 0);
  }
  const quotes = QUOTES_DATA?.quotations || [];
  const fmtPaise = (p) => `₹${Math.round(Number(p || 0) / 100).toLocaleString('en-IN')}`;
  const filters = ['all', 'draft', 'sent', 'accepted', 'converted', 'declined'];

  return `
    <div class="card-box" style="margin-bottom:18px;">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:12px;">
        <h2 style="font-size:0.96rem; font-weight:700;">Quotations &amp; Estimates (${quotes.length})</h2>
        <button type="button" class="btn btn-emerald" style="padding:6px 12px; font-size:0.76rem; font-weight:800;" onclick="openNewQuotationModal('${studio.id}')">+ New Quotation</button>
      </div>
      <div style="display:flex; gap:6px; flex-wrap:wrap; margin-bottom:10px;">
        ${filters
          .map(
            (f) => `<button type="button" class="btn ${QUOTES_STATUS_FILTER === f ? 'btn-emerald' : 'btn-ghost'}" style="padding:4px 10px; font-size:0.72rem; text-transform:capitalize;" onclick="setQuotesStatusFilter('${f}')">${f}</button>`
          )
          .join('')}
      </div>
      <div style="margin-bottom:12px;">
        <input
          type="text"
          class="field"
          placeholder="Search QT-code, client name, mobile, company, or project..."
          value="${escapeHtml(QUOTES_SEARCH_QUERY)}"
          oninput="onQuotesSearchInput(this.value)"
        />
      </div>
      ${
        quotes.length === 0
          ? `<p style="font-size:0.8rem; color:var(--text-secondary);">No quotations found.</p>`
          : quotes
              .map((qt) => {
                const st = (qt.status || 'draft').toLowerCase();
                return `
                  <div class="row-item" style="flex-direction:column; align-items:stretch; gap:8px;">
                    <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:10px; flex-wrap:wrap;">
                      <div style="flex:1 1 240px;">
                        <div style="font-weight:700; font-size:0.86rem; display:flex; align-items:center; flex-wrap:wrap; gap:6px;">
                          <span class="mono-num">${escapeHtml(qt.quote_code)}</span>
                          <span class="tag" style="text-transform:uppercase;">${escapeHtml(st)}</span>
                          <span>${escapeHtml(qt.customer_name)} · ${escapeHtml(qt.project_title)}</span>
                        </div>
                        <div class="mono-num" style="font-size:0.76rem; color:var(--brand); font-weight:700; margin-top:4px;">
                          Grand Total: ${fmtPaise(qt.total_paise)}${qt.valid_until ? ` · Valid Until: ${escapeHtml(qt.valid_until)}` : ''}
                        </div>
                      </div>
                      <div style="display:flex; gap:6px; flex-wrap:wrap; align-items:center;">
                        <button type="button" class="btn btn-ghost" style="padding:5px 9px; font-size:0.72rem;" onclick="openPrintableQuotation('${qt.id}')">Print / PDF</button>
                        <button type="button" class="btn btn-ghost" style="padding:5px 9px; font-size:0.72rem; color:#047857; border-color:#a7f3d0; background:#f0fdf4; font-weight:700;" onclick="shareQuotationWhatsApp('${qt.id}')">WhatsApp</button>
                        ${
                          st !== 'converted' && st !== 'accepted'
                            ? `<button type="button" class="btn btn-ghost" style="padding:5px 9px; font-size:0.72rem;" onclick="updateQuotationStatus('${qt.id}', 'accepted')">Mark Accepted</button>`
                            : ''
                        }
                        ${
                          st !== 'converted' && st !== 'declined'
                            ? `<button type="button" class="btn btn-danger-ghost" style="padding:5px 9px; font-size:0.72rem;" onclick="updateQuotationStatus('${qt.id}', 'declined')">Decline</button>`
                            : ''
                        }
                        ${
                          st !== 'converted'
                            ? `<button type="button" class="btn btn-emerald" style="padding:5px 10px; font-size:0.72rem;" onclick="convertQuotationToDirectBooking('${studio.id}', '${qt.id}')">Convert to Direct Booking</button>`
                            : `<span class="pill-open" style="font-size:0.68rem;">✓ Converted</span>`
                        }
                      </div>
                    </div>
                  </div>
                `;
              })
              .join('')
      }
    </div>
  `;
}

function openNewQuotationModal(studioId) {
  const studio = (APP_STATE?.studios || []).find((s) => s.id === studioId) || APP_STATE?.studios?.[0];
  if (!studio) return;
  const rooms = studio.rooms || [];
  const defaultValid = new Date(Date.now() + 7 * 86400000).toISOString().slice(0, 10);

  const bodyHtml = `
    <div style="display:grid; gap:10px;">
      <div style="display:grid; grid-template-columns:1fr 1fr; gap:8px;">
        <div>
          <label style="font-size:0.74rem; font-weight:700;">Client Name *</label>
          <input id="qtCustName" class="field" placeholder="e.g. Lokesh Kanagaraj" />
        </div>
        <div>
          <label style="font-size:0.74rem; font-weight:700;">Client Phone *</label>
          <input id="qtCustPhone" class="field" placeholder="e.g. 9840012345" />
        </div>
      </div>
      <div style="display:grid; grid-template-columns:1fr 1fr; gap:8px;">
        <div>
          <label style="font-size:0.74rem; font-weight:700;">Company / Banner</label>
          <input id="qtCompany" class="field" placeholder="Optional" />
        </div>
        <div>
          <label style="font-size:0.74rem; font-weight:700;">GSTIN</label>
          <input id="qtGstin" class="field" placeholder="Optional" />
        </div>
      </div>
      <div style="display:grid; grid-template-columns:1fr 1fr; gap:8px;">
        <div>
          <label style="font-size:0.74rem; font-weight:700;">Project Title *</label>
          <input id="qtProject" class="field" placeholder="e.g. Coolie Atmos Final Mix" />
        </div>
        <div>
          <label style="font-size:0.74rem; font-weight:700;">Default Room (Optional)</label>
          <select id="qtRoomId" class="select-field">
            <option value="">No Specific Room</option>
            ${rooms.map((r) => `<option value="${r.id}">${escapeHtml(r.name)}</option>`).join('')}
          </select>
        </div>
      </div>
      <div>
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:4px;">
          <label style="font-size:0.74rem; font-weight:700;">Line Items *</label>
          <button type="button" class="btn btn-ghost" style="padding:3px 8px; font-size:0.7rem;" onclick="_addQuoteLineItem()">+ Add Item</button>
        </div>
        <div id="qtLineItemsBox" style="display:grid; gap:6px;"></div>
      </div>
      <div style="display:grid; grid-template-columns:1fr 1fr; gap:8px;">
        <div>
          <label style="font-size:0.74rem; font-weight:700;">Discount (₹)</label>
          <input id="qtDiscount" type="number" min="0" class="field" value="0" oninput="_recalcQuotePreview('${studio.id}')" />
        </div>
        <div>
          <label style="font-size:0.74rem; font-weight:700;">Valid Until</label>
          <input id="qtValidUntil" type="date" class="field" value="${defaultValid}" />
        </div>
      </div>
      <div id="qtTotalsPreview" class="mono-num" style="padding:8px 10px; border-radius:8px; background:var(--surface-2); border:1px solid var(--border); font-size:0.78rem; font-weight:700;"></div>
      <div>
        <label style="font-size:0.74rem; font-weight:700;">Client Notes / Terms (Visible on PDF &amp; WhatsApp)</label>
        <textarea id="qtClientNotes" class="field" rows="2" placeholder="50% advance to lock dates..."></textarea>
      </div>
      <div>
        <label style="font-size:0.74rem; font-weight:700;">Internal Notes (Studio Only)</label>
        <textarea id="qtInternalNotes" class="field" rows="2" placeholder="Internal margin notes..."></textarea>
      </div>
      <div style="display:flex; justify-content:flex-end; gap:8px;">
        <button type="button" class="btn btn-ghost" onclick="closeModal('newQuotationModal')">Cancel</button>
        <button type="button" class="btn btn-emerald" onclick="submitNewQuotation('${studio.id}')">Create Quotation →</button>
      </div>
    </div>
  `;
  _ensureDynamicModal('newQuotationModal', '📄 New Studio Quotation', bodyHtml);
  window._quoteStudioId = studio.id;
  _addQuoteLineItem('Studio Mix Package', 1, rooms[0]?.hourly_rate || 3000);
}

function _addQuoteLineItem(desc = '', qty = 1, rate = 1500) {
  const box = document.getElementById('qtLineItemsBox');
  if (!box) return;
  const row = document.createElement('div');
  row.className = 'qt-line-row';
  row.style.cssText = 'display:grid; grid-template-columns:2fr 60px 90px 32px; gap:6px; align-items:center;';
  row.innerHTML = `
    <input class="field qt-desc" placeholder="Description" value="${escapeHtml(desc)}" />
    <input type="number" min="1" class="field qt-qty" value="${qty}" oninput="_recalcQuotePreview(window._quoteStudioId)" />
    <input type="number" min="0" class="field qt-rate" value="${rate}" oninput="_recalcQuotePreview(window._quoteStudioId)" />
    <button type="button" class="btn btn-danger-ghost" style="padding:4px;" onclick="this.parentElement.remove(); _recalcQuotePreview(window._quoteStudioId)">✕</button>
  `;
  box.appendChild(row);
  _recalcQuotePreview(window._quoteStudioId);
}

function _recalcQuotePreview(studioId) {
  const studio = (APP_STATE?.studios || []).find((s) => s.id === studioId) || APP_STATE?.studios?.[0];
  const isGst = studio ? (studio.gst_registered !== 0 && studio.gst_registered !== false) : true;
  let sub = 0;
  document.querySelectorAll('.qt-line-row').forEach((r) => {
    const qty = Math.max(1, Number(r.querySelector('.qt-qty')?.value || 1));
    const rate = Math.max(0, Number(r.querySelector('.qt-rate')?.value || 0));
    sub += qty * rate;
  });
  const disc = Math.min(sub, Math.max(0, Number(document.getElementById('qtDiscount')?.value || 0)));
  const tax = sub - disc;
  const gst = isGst ? Math.round(tax * 0.18) : 0;
  const tot = tax + gst;
  const el = document.getElementById('qtTotalsPreview');
  if (el) {
    el.textContent = `Subtotal: ₹${sub.toLocaleString('en-IN')} - Discount: ₹${disc.toLocaleString('en-IN')} + GST (${isGst ? '18%' : '0%'}): ₹${gst.toLocaleString('en-IN')} = Grand Total: ₹${tot.toLocaleString('en-IN')}`;
  }
}

async function submitNewQuotation(studioId) {
  const customer_name = (document.getElementById('qtCustName')?.value || '').trim();
  const customer_phone = (document.getElementById('qtCustPhone')?.value || '').trim();
  const project_title = (document.getElementById('qtProject')?.value || '').trim();
  const line_items = [];
  document.querySelectorAll('.qt-line-row').forEach((r) => {
    const description = (r.querySelector('.qt-desc')?.value || '').trim();
    const qty = Math.max(1, Number(r.querySelector('.qt-qty')?.value || 1));
    const unit_rate = Math.max(0, Number(r.querySelector('.qt-rate')?.value || 0));
    if (description) line_items.push({ description, qty, unit_rate });
  });
  if (!customer_name || !customer_phone || !project_title || line_items.length === 0) {
    showToast('Client name, phone, project, and at least one line item are required.');
    return;
  }
  try {
    const res = await fetch('/api/studio/quotations/create', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        studio_id: studioId,
        customer_name,
        customer_phone,
        company_name: (document.getElementById('qtCompany')?.value || '').trim(),
        gstin: (document.getElementById('qtGstin')?.value || '').trim(),
        project_title,
        room_id: document.getElementById('qtRoomId')?.value || '',
        line_items,
        discount: Number(document.getElementById('qtDiscount')?.value || 0),
        valid_until: document.getElementById('qtValidUntil')?.value || '',
        client_notes: (document.getElementById('qtClientNotes')?.value || '').trim(),
        internal_notes: (document.getElementById('qtInternalNotes')?.value || '').trim(),
      }),
    });
    const data = await res.json();
    if (!res.ok) {
      showToast(data.error || 'Failed to create quotation.');
      return;
    }
    closeModal('newQuotationModal');
    await fetchStudioQuotations(true);
    showToast(`Quotation ${data.quotation?.quote_code || ''} created!`);
  } catch (err) {
    showToast(`Network error: ${err.message}`);
  }
}

async function updateQuotationStatus(quotationId, status) {
  try {
    const res = await fetch('/api/studio/quotations/update-status', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ quotation_id: quotationId, status }),
    });
    if (res.ok) {
      await fetchStudioQuotations(true);
      showToast(`Quotation marked ${status}.`);
    }
  } catch (err) {
    showToast(`Network error: ${err.message}`);
  }
}

function openPrintableQuotation(quotationId) {
  const qt = (QUOTES_DATA?.quotations || []).find((q) => q.id === quotationId);
  const studio = (APP_STATE?.studios || []).find((s) => s.id === ACTIVE_STUDIO_ID) || APP_STATE?.studios?.[0];
  if (!qt || !studio) return;
  const fmtPaise = (p) => `₹${Math.round(Number(p || 0) / 100).toLocaleString('en-IN')}`;
  const win = window.open('', '_blank', 'width=800,height=900');
  if (!win) return;
  win.document.write(`
    <html><head><title>${escapeHtml(qt.quote_code)} - ${escapeHtml(studio.name)}</title>
    <style>
      body { font-family: Inter, system-ui, sans-serif; padding: 32px; color: #1e1812; }
      h1 { margin: 0 0 4px; font-size: 22px; }
      table { width: 100%; border-collapse: collapse; margin: 18px 0; }
      th, td { border-bottom: 1px solid #e5e7eb; padding: 8px; text-align: left; font-size: 13px; }
      .right { text-align: right; font-variant-numeric: tabular-nums; }
      .tot { font-size: 16px; font-weight: 800; }
    </style></head><body>
    <div style="display:flex; align-items:center; justify-content:space-between; margin-bottom:14px;">
      <img src="${window.location.origin}/logo-horizontal.svg" alt="Evostudio" style="height:34px; width:auto; object-fit:contain;" />
      <div style="font-size:10px; font-weight:700; letter-spacing:0.06em; color:#6e6257; text-transform:uppercase;">Powered by Evostudio</div>
    </div>
    <h1>${escapeHtml(studio.name)}</h1>
    <div>${escapeHtml(studio.address || '')}${studio.gstin ? ` · GSTIN: ${escapeHtml(studio.gstin)}` : ''}</div>
    <hr style="margin:16px 0;" />
    <h2>QUOTATION ${escapeHtml(qt.quote_code)}</h2>
    <div><strong>Client:</strong> ${escapeHtml(qt.customer_name)} (${escapeHtml(qt.customer_phone)})${qt.company_name ? ` · ${escapeHtml(qt.company_name)}` : ''}</div>
    <div><strong>Project:</strong> ${escapeHtml(qt.project_title)}${qt.valid_until ? ` · <strong>Valid Until:</strong> ${escapeHtml(qt.valid_until)}` : ''}</div>
    <table>
      <thead><tr><th>Description</th><th class="right">Qty</th><th class="right">Rate</th><th class="right">Amount</th></tr></thead>
      <tbody>
        ${(qt.line_items || []).map((it) => `<tr><td>${escapeHtml(it.description)}</td><td class="right">${it.qty}</td><td class="right">${fmtPaise(it.unit_rate_paise)}</td><td class="right">${fmtPaise(it.amount_paise)}</td></tr>`).join('')}
      </tbody>
    </table>
    <div class="right">Subtotal: ${fmtPaise(qt.subtotal_paise)}</div>
    ${qt.discount_paise > 0 ? `<div class="right">Discount: -${fmtPaise(qt.discount_paise)}</div>` : ''}
    <div class="right">GST (${qt.gst_percentage || 0}%): ${fmtPaise(qt.gst_amount_paise)}</div>
    <div class="right tot" style="margin-top:6px;">Grand Total: ${fmtPaise(qt.total_paise)}</div>
    ${qt.client_notes ? `<p style="margin-top:20px; font-size:12px;"><strong>Terms / Notes:</strong> ${escapeHtml(qt.client_notes)}</p>` : ''}
    <script>window.print();</script>
    </body></html>
  `);
  win.document.close();
}

async function shareQuotationWhatsApp(quotationId) {
  const qt = (QUOTES_DATA?.quotations || []).find((q) => q.id === quotationId);
  const studio = (APP_STATE?.studios || []).find((s) => s.id === ACTIVE_STUDIO_ID) || APP_STATE?.studios?.[0];
  if (!qt || !studio) return;
  const digits = String(qt.customer_phone || '').replace(/\D/g, '');
  const phone10 = digits.length >= 10 ? digits.slice(-10) : digits;
  const tot = `₹${Math.round(Number(qt.total_paise || 0) / 100).toLocaleString('en-IN')}`;
  const isTa = typeof APP_LANG !== 'undefined' && APP_LANG === 'ta';
  const msg = isTa
    ? `வணக்கம் ${qt.customer_name},\n\n${studio.name} சார்பாக மதிப்பீடு (${qt.quote_code}):\nதிட்டம்: ${qt.project_title}\nமொத்த தொகை: ${tot}${qt.valid_until ? `\nசெல்லுபடியாகும் தேதி: ${qt.valid_until}` : ''}${qt.client_notes ? `\n\nகுறிப்பு: ${qt.client_notes}` : ''}`
    : `Hi ${qt.customer_name},\n\nQuotation ${qt.quote_code} from ${studio.name}:\nProject: ${qt.project_title}\nGrand Total: ${tot}${qt.valid_until ? `\nValid Until: ${qt.valid_until}` : ''}${qt.client_notes ? `\n\nNotes: ${qt.client_notes}` : ''}`;
  window.open(`https://wa.me/91${phone10}?text=${encodeURIComponent(msg)}`, '_blank');
  if (qt.status === 'draft') {
    await updateQuotationStatus(quotationId, 'sent');
  }
}

function convertQuotationToDirectBooking(studioId, quotationId) {
  const qt = (QUOTES_DATA?.quotations || []).find((q) => q.id === quotationId);
  if (!qt) return;
  const taxableInr = Math.round(Math.max(0, Number(qt.subtotal_paise || 0) - Number(qt.discount_paise || 0)) / 100);
  openDirectBookingModal(studioId, null, qt.customer_name, qt.customer_phone, {
    projectTitle: qt.project_title,
    roomId: qt.room_id || '',
    rateMode: 'package',
    negotiatedAmount: taxableInr,
    quotationId: qt.id,
  });
}

async function fetchStudioReports(shouldRender = true) {
  const studio = (APP_STATE?.studios || []).find((s) => s.id === ACTIVE_STUDIO_ID) || APP_STATE?.studios?.[0];
  if (!studio) return;
  try {
    const m = encodeURIComponent(REPORTS_MONTH || new Date().toISOString().slice(0, 7));
    const res = await fetch(`/api/studio/reports?studio_id=${encodeURIComponent(studio.id)}&month=${m}`);
    if (!res.ok) return;
    REPORTS_DATA = await res.json();
    if (shouldRender && CURRENT_PAGE === 'studio-os' && STUDIO_SUBTAB === 'reports') {
      renderStudioOSPage();
    }
  } catch (err) {
    console.warn('Failed to fetch studio reports:', err);
  }
}

function onReportsMonthChange(val) {
  REPORTS_MONTH = val || new Date().toISOString().slice(0, 7);
  fetchStudioReports(true);
}

function toggleReportsAllTime() {
  REPORTS_MONTH = REPORTS_MONTH === 'all' ? new Date().toISOString().slice(0, 7) : 'all';
  fetchStudioReports(true);
}

function downloadStudioCsv(studioId, type) {
  const m = encodeURIComponent(REPORTS_MONTH || new Date().toISOString().slice(0, 7));
  window.open(`/api/studio/exports/csv?studio_id=${encodeURIComponent(studioId)}&month=${m}&type=${encodeURIComponent(type)}`, '_blank');
}

function printStudioReportSummary(studioId) {
  const r = REPORTS_DATA;
  const studio = (APP_STATE?.studios || []).find((s) => s.id === studioId) || APP_STATE?.studios?.[0];
  if (!r || !studio) {
    window.print();
    return;
  }
  const s = r.summary || {};
  const fmtP = (p) => `₹${Math.round(Number(p || 0) / 100).toLocaleString('en-IN')}`;
  const win = window.open('', '_blank', 'width=840,height=900');
  if (!win) {
    window.print();
    return;
  }
  win.document.write(`
    <html><head><title>Business Report - ${escapeHtml(studio.name)} (${escapeHtml(r.month)})</title>
    <style>
      body { font-family: Inter, system-ui, sans-serif; padding: 28px; color: #1e1812; }
      h1 { margin: 0 0 4px; font-size: 20px; }
      .grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin: 16px 0; }
      .kpi { border: 1px solid #e5e7eb; border-radius: 10px; padding: 10px; }
      .val { font-size: 16px; font-weight: 800; font-variant-numeric: tabular-nums; }
      table { width: 100%; border-collapse: collapse; margin: 12px 0; }
      th, td { border-bottom: 1px solid #e5e7eb; padding: 6px 8px; text-align: left; font-size: 12px; }
    </style></head><body>
    <h1>${escapeHtml(studio.name)} — Business Report (${escapeHtml(r.month)})</h1>
    <div>${escapeHtml(studio.gstin ? `GSTIN: ${studio.gstin}` : 'Non-GST')}</div>
    <div class="grid">
      <div class="kpi"><div>Gross Billed</div><div class="val">${fmtP(s.gross_billed_paise)}</div></div>
      <div class="kpi"><div>GST Collected</div><div class="val">${fmtP(s.gst_collected_paise)}</div></div>
      <div class="kpi"><div>Collected</div><div class="val">${fmtP(s.collected_paise)}</div></div>
      <div class="kpi"><div>Outstanding</div><div class="val">${fmtP(s.outstanding_paise)}</div></div>
    </div>
    <h3>Room Utilization</h3>
    <table>
      <thead><tr><th>Room</th><th>Bookings</th><th>Hours</th><th>Billed</th></tr></thead>
      <tbody>${(r.room_utilization || []).map((rm) => `<tr><td>${escapeHtml(rm.room_name)}</td><td>${rm.bookings_count}</td><td>${rm.hours_booked}h</td><td>${fmtP(rm.gross_billed_paise)}</td></tr>`).join('')}</tbody>
    </table>
    <script>window.print();</script>
    </body></html>
  `);
  win.document.close();
}

function renderStudioReportsSection(studio) {
  if (!REPORTS_DATA || REPORTS_DATA.studio_id !== studio.id || REPORTS_DATA.month !== REPORTS_MONTH) {
    setTimeout(() => fetchStudioReports(true), 0);
  }
  const r = REPORTS_DATA || {};
  const s = r.summary || {};
  const src = r.source_breakdown || { direct: { count: 0, gross_billed_paise: 0 }, marketplace: { count: 0, gross_billed_paise: 0 } };
  const pm = r.payment_method_breakdown || {};
  const rooms = r.room_utilization || [];
  const clients = r.top_clients || [];
  const fmtPaise = (p) => `₹${Math.round(Number(p || 0) / 100).toLocaleString('en-IN')}`;
  const isOwner = CURRENT_USER?.staff_role !== 'engineer';
  const totalSrcPaise = Math.max(1, Number(src.direct?.gross_billed_paise || 0) + Number(src.marketplace?.gross_billed_paise || 0));
  const dirPct = Math.round((Number(src.direct?.gross_billed_paise || 0) / totalSrcPaise) * 100);

  return `
    <div style="margin-bottom:18px;">
      <div class="card-box" style="margin-bottom:14px; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;">
        <div>
          <h2 style="font-size:0.98rem; font-weight:800;">Monthly Business Reports</h2>
          <div style="font-size:0.74rem; color:var(--text-secondary);">
            ${s.total_bookings || 0} Active Bookings (${s.total_hours_booked || 0}h) · ${s.cancelled_bookings || 0} Cancelled
          </div>
        </div>
        <div style="display:flex; gap:8px; align-items:center; flex-wrap:wrap;">
          <input type="month" class="field" style="width:auto; padding:5px 8px; font-size:0.76rem;" value="${REPORTS_MONTH === 'all' ? '' : escapeHtml(REPORTS_MONTH)}" onchange="onReportsMonthChange(this.value)" />
          <button type="button" class="btn ${REPORTS_MONTH === 'all' ? 'btn-emerald' : 'btn-ghost'}" style="padding:6px 10px; font-size:0.74rem;" onclick="toggleReportsAllTime()">All Time</button>
          <button type="button" class="btn btn-ghost" style="padding:6px 10px; font-size:0.74rem;" onclick="printStudioReportSummary('${studio.id}')">Print Summary PDF</button>
        </div>
      </div>

      <div class="grid-4" style="margin-bottom:14px;">
        <div class="card-box">
          <div style="font-size:0.7rem; color:var(--text-secondary);">Gross Billed (incl. GST)</div>
          <div class="mono-num" style="font-size:1.25rem; font-weight:800; color:var(--brand); margin-top:2px;">${fmtPaise(s.gross_billed_paise)}</div>
        </div>
        <div class="card-box">
          <div style="font-size:0.7rem; color:var(--text-secondary);">GST Collected</div>
          <div class="mono-num" style="font-size:1.25rem; font-weight:800; margin-top:2px;">${fmtPaise(s.gst_collected_paise)}</div>
        </div>
        <div class="card-box">
          <div style="font-size:0.7rem; color:var(--text-secondary);">Cash / UPI / Bank Collected</div>
          <div class="mono-num" style="font-size:1.25rem; font-weight:800; color:#047857; margin-top:2px;">${fmtPaise(s.collected_paise)}</div>
        </div>
        <div class="card-box">
          <div style="font-size:0.7rem; color:var(--text-secondary);">Outstanding</div>
          <div class="mono-num" style="font-size:1.25rem; font-weight:800; color:var(--rose); margin-top:2px;">${fmtPaise(s.outstanding_paise)}</div>
        </div>
      </div>

      <div class="grid-2" style="margin-bottom:14px;">
        <div class="card-box">
          <h3 style="font-size:0.88rem; font-weight:700; margin-bottom:8px;">Direct vs. Marketplace</h3>
          <div class="mono-num" style="font-size:0.76rem; display:flex; justify-content:space-between; margin-bottom:6px;">
            <span>Direct (${src.direct?.count || 0}): <strong>${fmtPaise(src.direct?.gross_billed_paise)}</strong></span>
            <span>Marketplace (${src.marketplace?.count || 0}): <strong>${fmtPaise(src.marketplace?.gross_billed_paise)}</strong></span>
          </div>
          <div style="height:10px; border-radius:999px; background:#e2e8f0; overflow:hidden;">
            <div style="height:100%; width:${dirPct}%; background:var(--brand);"></div>
          </div>
        </div>
        <div class="card-box">
          <h3 style="font-size:0.88rem; font-weight:700; margin-bottom:8px;">Payment Methods</h3>
          <div class="mono-num" style="font-size:0.75rem; display:grid; grid-template-columns:1fr 1fr; gap:6px;">
            <div>Cash (${pm.cash?.count || 0}): <strong>${fmtPaise(pm.cash?.amount_paise)}</strong></div>
            <div>UPI (${pm.upi?.count || 0}): <strong>${fmtPaise(pm.upi?.amount_paise)}</strong></div>
            <div>Bank (${pm.bank_transfer?.count || 0}): <strong>${fmtPaise(pm.bank_transfer?.amount_paise)}</strong></div>
            <div>Cashfree (${pm.cashfree?.count || 0}): <strong>${fmtPaise(pm.cashfree?.amount_paise)}</strong></div>
          </div>
        </div>
      </div>

      <div class="grid-2" style="margin-bottom:14px;">
        <div class="card-box">
          <h3 style="font-size:0.88rem; font-weight:700; margin-bottom:8px;">Room Utilization</h3>
          ${rooms.length === 0 ? `<p style="font-size:0.78rem; color:var(--text-secondary);">No room bookings in this period.</p>` : `
            <table style="width:100%; border-collapse:collapse; font-size:0.76rem;">
              <thead><tr style="border-bottom:1px solid var(--border); text-align:left;"><th>Room</th><th>Bookings</th><th>Hours</th><th>Billed</th></tr></thead>
              <tbody>
                ${rooms.map((rm) => `<tr style="border-bottom:1px dashed var(--border);"><td>${escapeHtml(rm.room_name)}</td><td class="mono-num">${rm.bookings_count}</td><td class="mono-num">${rm.hours_booked}h</td><td class="mono-num">${fmtPaise(rm.gross_billed_paise)}</td></tr>`).join('')}
              </tbody>
            </table>
          `}
        </div>
        <div class="card-box">
          <h3 style="font-size:0.88rem; font-weight:700; margin-bottom:8px;">Top Clients</h3>
          ${clients.length === 0 ? `<p style="font-size:0.78rem; color:var(--text-secondary);">No client bookings in this period.</p>` : clients.map((cl) => `
            <div style="display:flex; justify-content:space-between; font-size:0.76rem; padding:4px 0; border-bottom:1px dashed var(--border);">
              <span>${escapeHtml(cl.client_name)} (${cl.bookings_count}x)</span>
              <span class="mono-num" style="font-weight:700;">${fmtPaise(cl.gross_billed_paise)}</span>
            </div>
          `).join('')}
        </div>
      </div>

      ${
        isOwner
          ? studio.has_pro === false || studio.subscription_tier === 'free'
            ? renderProUpgradeCard('CA-Ready CSV Exports (Invoices, Payments, Bookings)', studio.id)
            : `<div class="card-box" style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;">
              <div>
                <div style="font-weight:800; font-size:0.88rem;">CA-Ready CSV Exports (Owner Only)</div>
                <div style="font-size:0.72rem; color:var(--text-secondary);">UTF-8 BOM CSV with GST, TDS, and transaction references</div>
              </div>
              <div style="display:flex; gap:8px; flex-wrap:wrap;">
                <button type="button" class="btn btn-emerald" style="padding:6px 12px; font-size:0.74rem;" onclick="downloadStudioCsv('${studio.id}', 'invoices')">⬇ Invoices CSV</button>
                <button type="button" class="btn btn-ghost" style="padding:6px 12px; font-size:0.74rem;" onclick="downloadStudioCsv('${studio.id}', 'payments')">⬇ Payments CSV</button>
                <button type="button" class="btn btn-ghost" style="padding:6px 12px; font-size:0.74rem;" onclick="downloadStudioCsv('${studio.id}', 'bookings')">⬇ Bookings CSV</button>
              </div>
            </div>`
          : ''
      }
    </div>
  `;
}

function renderProUpgradeCard(featureName, studioId) {
  return `
    <div class="card-box" style="margin-bottom:16px; background:linear-gradient(135deg, #fffbeb 0%, #fef3c7 100%); border-color:#f59e0b;">
      <div style="font-size:0.72rem; font-weight:800; text-transform:uppercase; color:#92400e;">⚡ Evostudio Pro Feature</div>
      <h3 style="font-size:1rem; font-weight:800; margin:4px 0;">Unlock ${escapeHtml(featureName)}</h3>
      <p style="font-size:0.78rem; color:#78350f; margin-bottom:10px;">
        Your studio. Your clients. Your revenue. <strong>0% booking commission</strong> on both Free &amp; Pro.
        Upgrade to Pro (₹1,499/mo or ₹14,990/yr) or start your 30-day free trial.
      </p>
      <div style="display:flex; gap:8px; flex-wrap:wrap;">
        <button type="button" class="btn btn-emerald" style="padding:7px 14px; font-size:0.76rem;" onclick="switchStudioSubtab('plan')">View Plan &amp; Start 30-Day Free Trial →</button>
      </div>
    </div>
  `;
}

async function fetchStudioSubscription(shouldRender = true) {
  const studio = (APP_STATE?.studios || []).find((s) => s.id === ACTIVE_STUDIO_ID) || APP_STATE?.studios?.[0];
  if (!studio) return;
  try {
    const res = await fetch(`/api/studio/subscription?studio_id=${encodeURIComponent(studio.id)}`);
    if (!res.ok) return;
    STUDIO_SUBSCRIPTION_DATA = await res.json();
    if (shouldRender && CURRENT_PAGE === 'studio-os' && STUDIO_SUBTAB === 'plan') {
      renderStudioOSPage();
    }
  } catch (err) {
    console.warn('Failed to fetch subscription:', err);
  }
}

async function startStudioProTrial(studioId) {
  try {
    const res = await fetch('/api/studio/subscription/start-trial', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ studio_id: studioId }),
    });
    const data = await res.json();
    if (!res.ok) {
      showToast(data.error || 'Could not start trial.');
      return;
    }
    STUDIO_SUBSCRIPTION_DATA = data;
    await refreshState();
    showToast('30-Day Free Pro Trial activated!');
  } catch (err) {
    showToast(`Network error: ${err.message}`);
  }
}

async function adminSetStudioPlan(studioId, planTier, planStatus) {
  try {
    const res = await fetch('/api/admin/studios/set-plan', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        studio_id: studioId,
        plan_tier: planTier,
        plan_status: planStatus,
      }),
    });
    const data = await res.json();
    if (!res.ok) {
      showToast(data.error || 'Failed to update studio plan.');
      return;
    }
    await refreshState();
    showToast(`Updated plan to ${planTier.toUpperCase()} (${planStatus})`);
  } catch (err) {
    showToast(`Network error: ${err.message}`);
  }
}

async function adminLinkCashfreeVendor(studioId, currentVendorId, currentStatus) {
  const vendorInput = window.prompt(
    'Enter Cashfree Easy Split Vendor ID (leave blank to unlink):',
    currentVendorId || ''
  );
  if (vendorInput === null) return;
  const cashfree_vendor_id = vendorInput.trim();
  let cashfree_vendor_status = 'not_linked';
  if (cashfree_vendor_id) {
    const statusInput = window.prompt(
      'Vendor status: type "active" or "pending"',
      currentStatus === 'pending' ? 'pending' : 'active'
    );
    if (statusInput === null) return;
    cashfree_vendor_status = statusInput.trim().toLowerCase() === 'pending' ? 'pending' : 'active';
  }
  try {
    const res = await fetch('/api/admin/studios/set-cashfree-vendor', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        studio_id: studioId,
        cashfree_vendor_id,
        cashfree_vendor_status,
      }),
    });
    const data = await res.json();
    if (!res.ok) {
      showToast(data.error || 'Failed to update Easy Split vendor.');
      return;
    }
    await refreshState();
    showToast(
      cashfree_vendor_id
        ? `Easy Split Vendor linked: ${cashfree_vendor_id} (${cashfree_vendor_status})`
        : 'Easy Split Vendor unlinked.'
    );
  } catch (err) {
    showToast(`Network error: ${err.message}`);
  }
}

function renderStudioPlanBillingSection(studio) {
  if (!STUDIO_SUBSCRIPTION_DATA || STUDIO_SUBSCRIPTION_DATA.subscription?.studio_id !== studio.id) {
    setTimeout(() => fetchStudioSubscription(true), 0);
  }
  const sub = STUDIO_SUBSCRIPTION_DATA?.subscription || {
    plan_tier: studio.plan_tier || (studio.subscription_tier === 'pro_saas' ? 'pro' : 'free'),
    plan_status: studio.plan_status || 'active',
    trial_ends_at: studio.trial_ends_at || '',
    trial_days_left: 0,
    trial_eligible: studio.has_pro === false && !studio.trial_ends_at,
    has_pro: studio.has_pro !== undefined ? studio.has_pro : studio.subscription_tier === 'pro_saas',
  };
  const isOwner = CURRENT_USER?.staff_role !== 'engineer';

  return `
    <div style="margin-bottom:18px;">
      <div class="card-box" style="margin-bottom:14px; background:linear-gradient(135deg, #fff8f1 0%, #fef3c7 100%); border-color:#f59e0b;">
        <div style="font-size:0.74rem; font-weight:800; text-transform:uppercase; color:#92400e;">Evostudio Partner Plans</div>
        <h2 style="font-size:1.15rem; font-weight:800; margin:4px 0;">Your studio. Your clients. Your revenue. Zero booking commission.</h2>
        <div style="font-size:0.8rem; color:#78350f;">
          Current Plan: <strong style="text-transform:uppercase;">${escapeHtml(sub.plan_tier)} (${escapeHtml(sub.plan_status)})</strong>
          ${sub.plan_status === 'trialing' ? ` · <strong>${sub.trial_days_left} days left</strong> (ends ${escapeHtml(sub.trial_ends_at)})` : ''}
        </div>
        <div style="margin-top:8px; display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
          <span style="font-size:0.74rem; color:#78350f; font-weight:700;">Direct Payout Status:</span>
          <span class="tag" style="font-weight:700; background:${studio.cashfree_vendor_status === 'active' ? '#ecfdf5' : '#ffffff'}; color:${studio.cashfree_vendor_status === 'active' ? '#047857' : '#334155'}; border-color:${studio.cashfree_vendor_status === 'active' ? '#a7f3d0' : '#fcd34d'};">
            ${studio.cashfree_vendor_status === 'active' ? 'Easy Split Active' : 'Direct UPI / Standard Payout'}
          </span>
        </div>
      </div>

      <div class="grid-2">
        <div class="card-box">
          <div style="font-size:0.72rem; font-weight:800; color:var(--text-secondary); text-transform:uppercase;">Free Forever</div>
          <div class="mono-num" style="font-size:1.4rem; font-weight:800; margin:4px 0;">₹0 <span style="font-size:0.76rem; font-weight:500;">/ month · 0% commission</span></div>
          <ul style="font-size:0.78rem; padding-left:18px; line-height:1.7; color:var(--text-secondary);">
            <li>✓ Marketplace listing &amp; discovery</li>
            <li>✓ Unlimited Direct Bookings &amp; Calendar Slot Blocker</li>
            <li>✓ Check-In PIN &amp; Counter Pay handover</li>
            <li>✓ Basic booking list, customer history &amp; reports</li>
          </ul>
        </div>

        <div class="card-box" style="border-color:var(--brand);">
          <div style="font-size:0.72rem; font-weight:800; color:var(--brand); text-transform:uppercase;">Evostudio Pro</div>
          <div class="mono-num" style="font-size:1.4rem; font-weight:800; margin:4px 0;">₹1,499 <span style="font-size:0.76rem; font-weight:500;">/ month · or ₹14,990/yr (2 months free)</span></div>
          <ul style="font-size:0.78rem; padding-left:18px; line-height:1.7;">
            <li>✓ Everything in Free + <strong>0% booking commission</strong></li>
            <li>✓ Pending Payments Ledger &amp; 1-Click WhatsApp Reminders</li>
            <li>✓ Quotations &amp; Estimates (PDF + Convert to Booking)</li>
            <li>✓ CA-Ready CSV Exports (Invoices, Payments, Bookings)</li>
            <li>✓ EvoTrap AES-256-GCM Lock &amp; Cloud Link Pay-to-Release</li>
            <li>✓ Full Customer Credit Limit Controls</li>
          </ul>
          <div style="display:flex; gap:8px; flex-wrap:wrap; margin-top:12px;">
            ${
              isOwner && sub.trial_eligible
                ? `<button type="button" class="btn btn-emerald" style="padding:8px 14px; font-size:0.78rem;" onclick="startStudioProTrial('${studio.id}')">Start 30-Day Free Pro Trial →</button>`
                : ''
            }
            ${
              isOwner
                ? `<button type="button" class="btn btn-primary" style="padding:8px 14px; font-size:0.78rem;" onclick="startProSubscriptionCheckout('${studio.id}', 'monthly')">Upgrade Monthly (₹1,499/mo)</button>
                   <button type="button" class="btn btn-emerald" style="padding:8px 14px; font-size:0.78rem;" onclick="startProSubscriptionCheckout('${studio.id}', 'annual')">Upgrade Annual (₹14,990/yr · Save 2 Months)</button>`
                : ''
            }
            ${
              sub.has_pro
                ? `<span class="pill-open" style="align-self:center;">✓ Pro Active${sub.plan_expires_at ? ` · Until ${escapeHtml(sub.plan_expires_at)}` : ''}</span>`
                : ''
            }
          </div>
        </div>
      </div>
      ${
        isOwner
          ? (() => {
              const subInvs = Array.isArray(STUDIO_SUBSCRIPTION_DATA?.subscription_invoices)
                ? STUDIO_SUBSCRIPTION_DATA.subscription_invoices
                : [];
              return `
        <div class="card-box" style="margin-top:16px;">
          <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:10px;">
            <div>
              <div style="font-size:0.7rem; font-weight:800; color:var(--text-secondary); text-transform:uppercase; letter-spacing:0.04em;">Evolution Entertainment · SAC 998314</div>
              <div style="font-weight:800; font-size:0.95rem; margin-top:2px;">Subscription Billing History</div>
            </div>
            <span class="tag">${subInvs.length} Invoice${subInvs.length === 1 ? '' : 's'}</span>
          </div>
          ${
            subInvs.length === 0
              ? `<div style="font-size:0.8rem; color:var(--text-secondary); padding:10px 0;">No paid subscription invoices yet. Upgrade to Pro above to generate your first Evolution Entertainment invoice.</div>`
              : `<div style="display:flex; flex-direction:column; gap:8px;">
                  ${subInvs
                    .map(
                      (inv) => `
                    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; padding:10px 12px; border:1px solid var(--border); border-radius:10px; background:rgba(255,255,255,0.7);">
                      <div>
                        <div style="font-weight:800; font-size:0.84rem;" class="mono-num">${escapeHtml(inv.invoice_code)} · ${escapeHtml(inv.billing_cycle === 'annual' ? 'Pro Annual' : 'Pro Monthly')}</div>
                        <div style="font-size:0.73rem; color:var(--text-secondary);">Period: ${escapeHtml(inv.period_start)} to ${escapeHtml(inv.period_end)} · ${inv.gst_percentage > 0 ? `Tax Invoice (${inv.gst_percentage}% GST)` : 'Bill of Supply (Non-GST)'}</div>
                      </div>
                      <div style="display:flex; align-items:center; gap:10px;">
                        <strong class="mono-num" style="font-size:0.9rem;">₹${Number((inv.total_paise || 0) / 100).toLocaleString('en-IN')}</strong>
                        <button type="button" class="btn btn-ghost" style="padding:6px 10px; font-size:0.74rem;" onclick="printSubscriptionInvoice('${escapeHtml(inv.id)}')">Print / PDF Invoice</button>
                      </div>
                    </div>`
                    )
                    .join('')}
                </div>`
          }
        </div>`;
            })()
          : ''
      }
      ${
        isOwner
          ? `
        <div class="card-box" style="margin-top:16px; border-color:#fca5a5; background:linear-gradient(135deg, #fff5f5 0%, #fef2f2 100%);">
          <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px;">
            <div>
              <div style="font-size:0.7rem; font-weight:800; color:#b91c1c; text-transform:uppercase; letter-spacing:0.04em;">Danger Zone · Owner Only</div>
              <div style="font-weight:800; font-size:0.95rem; color:#7f1d1d; margin-top:2px;">Delete Studio Account Permanently</div>
              <div style="font-size:0.75rem; color:#991b1b; margin-top:2px;">
                Permanently delete <strong>${escapeHtml(studio.name)}</strong>, all rooms, photos, engineer logins, bookings, invoices, quotations, customers, and payment records.
              </div>
            </div>
            <button type="button" class="btn" style="background:#dc2626; color:#fff; border:1px solid #b91c1c; font-weight:800;" onclick="openDeleteAccountModal('studio')">
              Delete Studio Account
            </button>
          </div>
        </div>`
          : ''
      }
    </div>
  `;
}

async function startProSubscriptionCheckout(studioId, billingCycle) {
  try {
    showToast(`Preparing ${billingCycle === 'annual' ? 'Annual' : 'Monthly'} Pro checkout...`);
    const orderRes = await apiCall('/api/studio/subscription/create-order', {
      studio_id: studioId,
      billing_cycle: billingCycle,
    });
    const { order_id, payment_session_id, cf_env } = orderRes;
    if (!order_id || !payment_session_id) {
      throw new Error('Invalid subscription order response from server.');
    }

    if (String(payment_session_id).startsWith('session_mock_')) {
      await apiCall('/api/payments/verify-order', { order_id });
    } else {
      if (typeof Cashfree !== 'function') {
        throw new Error('Cashfree Web SDK failed to load. Please refresh and try again.');
      }
      const cashfree = Cashfree({ mode: cf_env === 'production' ? 'production' : 'sandbox' });
      const result = await cashfree.checkout({
        paymentSessionId: payment_session_id,
        redirectTarget: '_modal',
      });
      if (result && result.error) {
        throw new Error(result.error.message || 'Payment cancelled or failed.');
      }
      await apiCall('/api/payments/verify-order', { order_id });
    }

    await fetchStudioSubscription(true);
    await loadState();
    showToast('Evostudio Pro activated! Invoice issued under Evolution Entertainment.');
  } catch (err) {
    showToast(err.message || 'Subscription checkout failed.');
  }
}

function printSubscriptionInvoice(invoiceId) {
  const list = Array.isArray(STUDIO_SUBSCRIPTION_DATA?.subscription_invoices)
    ? STUDIO_SUBSCRIPTION_DATA.subscription_invoices
    : [];
  const inv = list.find((x) => x.id === invoiceId);
  if (!inv) {
    showToast('Subscription invoice not found.');
    return;
  }
  const pb = STUDIO_SUBSCRIPTION_DATA?.platform_billing || {
    legal_name: 'Evolution Entertainment',
    address: 'Chennai, Tamil Nadu, India',
    gstin: '',
    sac_code: '998314',
    is_gst_registered: false,
  };
  const isTax = Number(inv.gst_percentage || 0) > 0;
  const docTitle = isTax ? 'TAX INVOICE' : 'BILL OF SUPPLY';
  const fmtInr = (paise) => `₹${Number((paise || 0) / 100).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
  const html = `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>${escapeHtml(inv.invoice_code)} — ${escapeHtml(pb.legal_name)}</title>
  <style>
    body { font-family: Inter, -apple-system, BlinkMacSystemFont, sans-serif; color: #0f172a; background: #f8fafc; margin: 0; padding: 32px; }
    .inv-card { max-width: 720px; margin: 0 auto; background: #ffffff; border: 1px solid #e2e8f0; border-radius: 16px; padding: 32px; box-shadow: 0 10px 30px rgba(15,23,42,0.06); }
    .top { display: flex; justify-content: space-between; align-items: flex-start; border-bottom: 2px solid #dc2626; padding-bottom: 18px; margin-bottom: 22px; }
    .brand { font-size: 1.4rem; font-weight: 900; color: #dc2626; letter-spacing: -0.02em; }
    .kicker { font-size: 0.72rem; font-weight: 800; letter-spacing: 0.08em; text-transform: uppercase; color: #64748b; }
    .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; margin-bottom: 24px; font-size: 0.85rem; }
    table { width: 100%; border-collapse: collapse; margin-top: 10px; font-size: 0.86rem; }
    th, td { text-align: left; padding: 10px 12px; border-bottom: 1px solid #e2e8f0; }
    th { background: #f8fafc; font-size: 0.74rem; text-transform: uppercase; letter-spacing: 0.04em; color: #475569; }
    .right { text-align: right; font-variant-numeric: tabular-nums; }
    .total-row td { font-weight: 900; font-size: 1rem; border-top: 2px solid #0f172a; border-bottom: none; }
    .foot { margin-top: 28px; font-size: 0.76rem; color: #64748b; border-top: 1px solid #e2e8f0; padding-top: 14px; display: flex; justify-content: space-between; }
    @media print { body { background: #fff; padding: 0; } .inv-card { border: none; box-shadow: none; } .no-print { display: none; } }
  </style>
</head>
<body>
  <div class="inv-card">
    <div class="top">
      <div>
        <div class="brand">evostudio</div>
        <div style="font-weight:800; font-size:0.95rem; margin-top:4px;">${escapeHtml(pb.legal_name)}</div>
        <div style="font-size:0.8rem; color:#475569;">${escapeHtml(pb.address)}</div>
        ${pb.gstin ? `<div style="font-size:0.78rem; color:#334155; margin-top:2px;">GSTIN: <strong>${escapeHtml(pb.gstin)}</strong></div>` : `<div style="font-size:0.75rem; color:#64748b; margin-top:2px;">Non-GST Bill of Supply</div>`}
      </div>
      <div style="text-align:right;">
        <div class="kicker">${docTitle}</div>
        <div style="font-size:1.15rem; font-weight:900; margin-top:4px;">${escapeHtml(inv.invoice_code)}</div>
        <div style="font-size:0.78rem; color:#475569; margin-top:4px;">Issued: ${escapeHtml((inv.created_at || '').slice(0, 10))}</div>
        <div style="font-size:0.74rem; color:#059669; font-weight:800; margin-top:4px;">STATUS: PAID</div>
      </div>
    </div>
    <div class="grid">
      <div>
        <div class="kicker">Billed To</div>
        <div style="font-weight:800; margin-top:4px;">${escapeHtml(inv.studio_name)}</div>
        ${inv.studio_gstin ? `<div style="color:#334155;">GSTIN: ${escapeHtml(inv.studio_gstin)}</div>` : `<div style="color:#64748b;">GSTIN: Not Provided</div>`}
      </div>
      <div style="text-align:right;">
        <div class="kicker">Service Details</div>
        <div style="margin-top:4px;">SAC Code: <strong>${escapeHtml(pb.sac_code || '998314')}</strong></div>
        <div>Period: <strong>${escapeHtml(inv.period_start)}</strong> to <strong>${escapeHtml(inv.period_end)}</strong></div>
        <div style="font-size:0.75rem; color:#64748b;">Order: ${escapeHtml(inv.cashfree_order_id || '-')}</div>
      </div>
    </div>
    <table>
      <thead>
        <tr>
          <th>Description</th>
          <th>SAC</th>
          <th>Billing Cycle</th>
          <th class="right">Amount</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td>Evostudio Pro Studio OS Subscription</td>
          <td>${escapeHtml(pb.sac_code || '998314')}</td>
          <td>${escapeHtml(inv.billing_cycle === 'annual' ? 'Annual (365 days)' : 'Monthly (30 days)')}</td>
          <td class="right">${fmtInr(inv.amount_paise)}</td>
        </tr>
        ${
          isTax
            ? `<tr>
                <td colspan="3" class="right">GST (${inv.gst_percentage}%)</td>
                <td class="right">${fmtInr(inv.gst_amount_paise)}</td>
              </tr>`
            : ''
        }
        <tr class="total-row">
          <td colspan="3" class="right">Total Paid</td>
          <td class="right">${fmtInr(inv.total_paise)}</td>
        </tr>
      </tbody>
    </table>
    <div class="foot">
      <span>Computer-generated invoice issued by ${escapeHtml(pb.legal_name)}.</span>
      <button class="no-print" onclick="window.print()" style="padding:6px 14px; border-radius:8px; background:#dc2626; color:#fff; border:none; font-weight:700; cursor:pointer;">Print / Save PDF</button>
    </div>
  </div>
</body>
</html>`;
  const w = window.open('', '_blank', 'width=820,height=760');
  if (!w) {
    showToast('Please allow popups to print the invoice.');
    return;
  }
  w.document.open();
  w.document.write(html);
  w.document.close();
}

// ============================================================================
// PROMPT #54: RATING "NEW" BADGE, NEUTRAL PHOTO PLACEHOLDERS & EDIT PROFILE MODAL
// ============================================================================
function formatStudioRatingHtml(st, verbose = false) {
  const count = Number(st?.review_count || 0);
  if (count === 0) {
    return `<span style="display:inline-flex; align-items:center; background:rgba(245,158,11,0.14); color:#b45309; border:1px solid rgba(245,158,11,0.35); border-radius:999px; padding:1px 7px; font-size:0.68rem; font-weight:800; letter-spacing:0.02em;">New</span>`;
  }
  const r = Number(st?.rating || 0).toFixed(1).replace(/\.0$/, '');
  return `<strong style="color:var(--rose);">★</strong> <strong>${r}</strong> (${count}${verbose ? ' reviews' : ''})`;
}

function renderStudioPlaceholderHtml(name, label = 'Photos coming soon', styleAttr = 'width:100%; height:100%;') {
  const initial = escapeHtml((name || 'S').trim().charAt(0).toUpperCase() || 'S');
  return `
    <div style="${styleAttr} min-height:108px; display:flex; flex-direction:column; align-items:center; justify-content:center; gap:6px; background:linear-gradient(135deg, rgba(15,23,42,0.06) 0%, rgba(234,88,12,0.09) 52%, rgba(15,23,42,0.05) 100%); border:1px solid var(--border); color:var(--text-secondary); text-align:center; padding:12px; box-sizing:border-box;">
      <div style="width:40px; height:40px; border-radius:12px; background:rgba(255,255,255,0.82); backdrop-filter:blur(8px); border:1px solid var(--border); display:flex; align-items:center; justify-content:center; font-weight:800; font-size:1.05rem; color:var(--text);">${initial}</div>
      <div style="font-size:0.74rem; font-weight:700; color:var(--text);">${escapeHtml(label)}</div>
      <div style="font-size:0.66rem; color:var(--text-secondary);">${escapeHtml(name || 'Studio Facility')}</div>
    </div>
  `;
}

let PROFILE_MODAL_STATE = {
  studioId: null,
  tab: 'profile',
  coverPhoto: '',
  gallery: [],
  rooms: [],
  removeRoomIds: [],
  form: {},
};

function openStudioProfileModal(studioId, tab = 'profile') {
  const st = (APP_STATE.studios || []).find((s) => s.id === studioId) || (APP_STATE.studios || [])[0];
  if (!st) return;
  PROFILE_MODAL_STATE = {
    studioId: st.id,
    tab,
    coverPhoto: st.cover_photo || '',
    gallery: Array.isArray(st.gallery) ? [...st.gallery] : [],
    removeRoomIds: [],
    rooms: (st.rooms || []).map((rm) => ({
      id: rm.id,
      name: rm.name || 'Studio Suite',
      category: rm.category || 'Dubbing',
      capacity: rm.capacity || 6,
      hourly_rate: rm.hourly_rate || 0,
      half_day_rate: rm.half_day_rate || (rm.hourly_rate || 0) * 4,
      full_day_rate: rm.full_day_rate || (rm.hourly_rate || 0) * 8,
      overnight_rate: rm.overnight_rate || (rm.hourly_rate || 0) * 9,
      description: rm.description || '',
    })),
    form: {
      name: st.name || '',
      locality: st.locality || '',
      address: st.address || '',
      tagline: st.tagline || '',
      description: st.description || '',
      equipment: Array.isArray(st.equipment) ? st.equipment.join(', ') : '',
      open_hour: st.open_hour ?? 9,
      close_hour: st.close_hour ?? 21,
      latitude: st.latitude ?? '',
      longitude: st.longitude ?? '',
    },
  };
  renderStudioProfileModal();
  const el = document.getElementById('studioProfileModal');
  if (el) el.classList.add('open');
}

function syncStudioProfileDraftFromDom() {
  const f = PROFILE_MODAL_STATE.form;
  const map = {
    epName: 'name',
    epLocality: 'locality',
    epAddress: 'address',
    epTagline: 'tagline',
    epDescription: 'description',
    epEquipment: 'equipment',
    epOpenHour: 'open_hour',
    epCloseHour: 'close_hour',
    epLatitude: 'latitude',
    epLongitude: 'longitude',
  };
  Object.entries(map).forEach(([domId, key]) => {
    const el = document.getElementById(domId);
    if (el) f[key] = el.value;
  });
  PROFILE_MODAL_STATE.rooms.forEach((rm, idx) => {
    const nm = document.getElementById(`epRmName_${idx}`);
    const cat = document.getElementById(`epRmCat_${idx}`);
    const cap = document.getElementById(`epRmCap_${idx}`);
    const hr = document.getElementById(`epRmHr_${idx}`);
    const h4 = document.getElementById(`epRm4h_${idx}`);
    const h8 = document.getElementById(`epRm8h_${idx}`);
    const ov = document.getElementById(`epRmOv_${idx}`);
    const ds = document.getElementById(`epRmDesc_${idx}`);
    if (nm) rm.name = nm.value;
    if (cat) rm.category = cat.value;
    if (cap) rm.capacity = Number(cap.value || 6);
    if (hr) rm.hourly_rate = Number(hr.value || 0);
    if (h4) rm.half_day_rate = Number(h4.value || 0);
    if (h8) rm.full_day_rate = Number(h8.value || 0);
    if (ov) rm.overnight_rate = Number(ov.value || 0);
    if (ds) rm.description = ds.value;
  });
}

function switchStudioProfileTab(tab) {
  syncStudioProfileDraftFromDom();
  PROFILE_MODAL_STATE.tab = tab;
  renderStudioProfileModal();
}

function addStudioProfileRoomRow() {
  syncStudioProfileDraftFromDom();
  PROFILE_MODAL_STATE.rooms.push({
    id: '',
    name: `Suite ${PROFILE_MODAL_STATE.rooms.length + 1}`,
    category: 'Dubbing',
    capacity: 6,
    hourly_rate: 1500,
    half_day_rate: 6000,
    full_day_rate: 12000,
    overnight_rate: 13500,
    description: '',
  });
  renderStudioProfileModal();
}

function removeStudioProfileRoomRow(idx) {
  syncStudioProfileDraftFromDom();
  const rm = PROFILE_MODAL_STATE.rooms[idx];
  if (rm && rm.id) PROFILE_MODAL_STATE.removeRoomIds.push(rm.id);
  PROFILE_MODAL_STATE.rooms.splice(idx, 1);
  renderStudioProfileModal();
}

function setStudioCoverPhoto(url) {
  syncStudioProfileDraftFromDom();
  PROFILE_MODAL_STATE.coverPhoto = url;
  if (url && !PROFILE_MODAL_STATE.gallery.includes(url)) {
    PROFILE_MODAL_STATE.gallery.unshift(url);
  }
  renderStudioProfileModal();
}

function removeStudioGalleryPhoto(url) {
  syncStudioProfileDraftFromDom();
  PROFILE_MODAL_STATE.gallery = PROFILE_MODAL_STATE.gallery.filter((u) => u !== url);
  if (PROFILE_MODAL_STATE.coverPhoto === url) {
    PROFILE_MODAL_STATE.coverPhoto = PROFILE_MODAL_STATE.gallery[0] || '';
  }
  renderStudioProfileModal();
}

async function uploadStudioProfilePhoto(inputEl, isCover = false) {
  const file = inputEl?.files?.[0];
  if (!file) return;
  syncStudioProfileDraftFromDom();
  const studioId = PROFILE_MODAL_STATE.studioId;
  const formData = new FormData();
  formData.append('studio_id', studioId);
  formData.append('is_cover', isCover ? '1' : '0');
  formData.append('selected_date', APP_STATE.selected_date || '');
  formData.append('photo', file, file.name);
  try {
    showToast(isCover ? 'Uploading cover photo...' : 'Uploading gallery photo...');
    const headers = {};
    if (AUTH_TOKEN) headers['Authorization'] = `Bearer ${AUTH_TOKEN}`;
    const res = await fetch('/api/studios/upload-photo', {
      method: 'POST',
      headers,
      credentials: 'include',
      body: formData,
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || 'Upload failed');
    APP_STATE = data;
    const uploadedUrl = data.uploaded_photo_url;
    if (uploadedUrl) {
      if (isCover) {
        PROFILE_MODAL_STATE.coverPhoto = uploadedUrl;
        if (!PROFILE_MODAL_STATE.gallery.includes(uploadedUrl)) {
          PROFILE_MODAL_STATE.gallery.unshift(uploadedUrl);
        }
      } else {
        PROFILE_MODAL_STATE.gallery.push(uploadedUrl);
        if (!PROFILE_MODAL_STATE.coverPhoto) PROFILE_MODAL_STATE.coverPhoto = uploadedUrl;
      }
    }
    renderAll();
    renderStudioProfileModal();
    showToast(isCover ? 'Cover photo uploaded!' : 'Gallery photo uploaded!');
  } catch (e) {
    showToast(e.message || 'Could not upload photo');
  } finally {
    if (inputEl) inputEl.value = '';
  }
}

function pinStudioGpsLocation() {
  if (!navigator.geolocation) {
    showToast('Geolocation is not supported in this browser.');
    return;
  }
  showToast('Fetching studio GPS coordinates...');
  navigator.geolocation.getCurrentPosition(
    (pos) => {
      const lat = Number(pos.coords.latitude.toFixed(6));
      const lng = Number(pos.coords.longitude.toFixed(6));
      PROFILE_MODAL_STATE.form.latitude = lat;
      PROFILE_MODAL_STATE.form.longitude = lng;
      const latEl = document.getElementById('epLatitude');
      const lngEl = document.getElementById('epLongitude');
      if (latEl) latEl.value = String(lat);
      if (lngEl) lngEl.value = String(lng);
      showToast(`Pinned studio GPS: ${lat}, ${lng}`);
    },
    (err) => {
      showToast(`Could not get GPS location: ${err.message || 'Permission denied'}`);
    },
    { enableHighAccuracy: true, timeout: 8000 }
  );
}

async function submitStudioProfile() {
  syncStudioProfileDraftFromDom();
  const f = PROFILE_MODAL_STATE.form;
  try {
    const res = await apiCall('/api/studios/update-profile', {
      studio_id: PROFILE_MODAL_STATE.studioId,
      name: f.name,
      locality: f.locality,
      address: f.address,
      tagline: f.tagline,
      description: f.description,
      equipment: f.equipment,
      open_hour: Number(f.open_hour ?? 9),
      close_hour: Number(f.close_hour ?? 21),
      latitude: f.latitude !== '' && f.latitude != null ? Number(f.latitude) : null,
      longitude: f.longitude !== '' && f.longitude != null ? Number(f.longitude) : null,
      cover_photo: PROFILE_MODAL_STATE.coverPhoto,
      gallery: PROFILE_MODAL_STATE.gallery,
      rooms: PROFILE_MODAL_STATE.rooms,
      remove_room_ids: PROFILE_MODAL_STATE.removeRoomIds,
      selected_date: APP_STATE.selected_date,
    });
    APP_STATE = res.state || res;
    closeModal('studioProfileModal');
    renderAll();
    showToast('Studio profile, photos & rooms saved!');
  } catch (e) {
    showToast(e.message || 'Failed to save studio profile');
  }
}

function renderStudioProfileModal() {
  const body = document.getElementById('studioProfileModalBody');
  if (!body) return;
  const { tab, form, coverPhoto, gallery, rooms } = PROFILE_MODAL_STATE;

  const tabsHtml = `
    <div style="display:flex; gap:6px; margin-bottom:14px; border-bottom:1px solid var(--border); padding-bottom:10px; flex-wrap:wrap;">
      <button type="button" class="btn ${tab === 'profile' ? 'btn-emerald' : 'btn-ghost'}" style="padding:6px 12px; font-size:0.78rem;" onclick="switchStudioProfileTab('profile')">Profile &amp; Address</button>
      <button type="button" class="btn ${tab === 'photos' ? 'btn-emerald' : 'btn-ghost'}" style="padding:6px 12px; font-size:0.78rem;" onclick="switchStudioProfileTab('photos')">Studio Photos (${gallery.length})</button>
      <button type="button" class="btn ${tab === 'rooms' ? 'btn-emerald' : 'btn-ghost'}" style="padding:6px 12px; font-size:0.78rem;" onclick="switchStudioProfileTab('rooms')">Rooms &amp; Rates (${rooms.length})</button>
    </div>
  `;

  let contentHtml = '';
  if (tab === 'profile') {
    contentHtml = `
      <div class="modal-form-grid-2" style="display:grid; grid-template-columns:1fr 1fr; gap:10px;">
        <div class="form-row">
          <label>Studio Name</label>
          <input type="text" id="epName" class="field" value="${escapeHtml(form.name)}" />
        </div>
        <div class="form-row">
          <label>Locality / Area</label>
          <input type="text" id="epLocality" class="field" value="${escapeHtml(form.locality)}" placeholder="e.g., Kodambakkam" />
        </div>
      </div>
      <div class="form-row">
        <label>Full Street Address</label>
        <input type="text" id="epAddress" class="field" value="${escapeHtml(form.address)}" placeholder="Door No., Street Name, Landmark, Chennai - 600024" />
      </div>
      <div class="form-row" style="padding:10px 12px; border-radius:8px; background:var(--surface-2); border:1px solid var(--border);">
        <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap; margin-bottom:6px;">
          <label style="margin:0; font-weight:700;">Studio GPS Location Pin (For Maps &amp; No-Show Verification)</label>
          <button type="button" class="btn btn-ghost" style="padding:5px 10px; font-size:0.74rem; color:#047857; border-color:#a7f3d0; background:#f0fdf4; font-weight:700;" onclick="pinStudioGpsLocation()">
            📍 Pin My Studio Location (GPS)
          </button>
        </div>
        <div style="display:grid; grid-template-columns:1fr 1fr; gap:8px;">
          <input type="number" step="0.000001" id="epLatitude" class="field mono-num" value="${escapeHtml(form.latitude ?? '')}" placeholder="Latitude (e.g., 13.052400)" />
          <input type="number" step="0.000001" id="epLongitude" class="field mono-num" value="${escapeHtml(form.longitude ?? '')}" placeholder="Longitude (e.g., 80.212100)" />
        </div>
      </div>
      <div class="form-row">
        <label>Tagline</label>
        <input type="text" id="epTagline" class="field" value="${escapeHtml(form.tagline)}" placeholder="e.g., Boutique Dubbing, ADR & Sound Design Suite" />
      </div>
      <div class="form-row">
        <label>Description</label>
        <textarea id="epDescription" class="field" rows="3" style="resize:vertical;" placeholder="Describe your acoustic rooms, console, and session workflow...">${escapeHtml(form.description)}</textarea>
      </div>
      <div class="form-row">
        <label>Amenities / Installed Hardware (comma-separated)</label>
        <input type="text" id="epEquipment" class="field" value="${escapeHtml(form.equipment)}" placeholder="Neumann U87 Ai, Pro Tools HDX, Acoustic Vocal Booth, Client Lounge" />
      </div>
      <div class="modal-form-grid-2" style="display:grid; grid-template-columns:1fr 1fr; gap:10px;">
        <div class="form-row">
          <label>Open Hour (24h)</label>
          <input type="number" id="epOpenHour" class="field" min="0" max="23" value="${escapeHtml(String(form.open_hour ?? 9))}" />
        </div>
        <div class="form-row">
          <label>Close Hour (24h)</label>
          <input type="number" id="epCloseHour" class="field" min="1" max="24" value="${escapeHtml(String(form.close_hour ?? 21))}" />
        </div>
      </div>
    `;
  } else if (tab === 'photos') {
    contentHtml = `
      <div style="margin-bottom:14px; padding:12px; border-radius:12px; background:var(--surface-2); border:1px solid var(--border);">
        <div style="font-size:0.78rem; font-weight:800; margin-bottom:6px;">Cover Photo</div>
        <div style="display:flex; gap:12px; align-items:center; flex-wrap:wrap;">
          <div style="width:160px; height:96px; border-radius:10px; overflow:hidden; border:1px solid var(--border); flex-shrink:0;">
            ${coverPhoto ? `<img src="${escapeHtml(coverPhoto)}" style="width:100%; height:100%; object-fit:cover;" />` : renderStudioPlaceholderHtml(form.name, 'No cover photo', 'width:100%; height:100%;')}
          </div>
          <div style="display:flex; flex-direction:column; gap:6px;">
            <label class="btn btn-emerald" style="cursor:pointer; font-size:0.76rem; padding:7px 12px;">
              Upload Cover Photo
              <input type="file" accept="image/jpeg,image/png,image/webp" style="display:none;" onchange="uploadStudioProfilePhoto(this, true)" />
            </label>
            ${coverPhoto ? `<button type="button" class="btn btn-danger-ghost" style="font-size:0.72rem; padding:4px 10px;" onclick="removeStudioGalleryPhoto('${escapeHtml(coverPhoto)}')">Remove Cover</button>` : ''}
            <span style="font-size:0.68rem; color:var(--text-secondary);">JPG, PNG, or WebP · max 5 MB</span>
          </div>
        </div>
      </div>

      <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px; flex-wrap:wrap; gap:8px;">
        <div style="font-size:0.78rem; font-weight:800;">Gallery Photos (${gallery.length})</div>
        <label class="btn btn-ghost" style="cursor:pointer; font-size:0.74rem; padding:6px 10px;">
          + Upload Gallery Photo
          <input type="file" accept="image/jpeg,image/png,image/webp" style="display:none;" onchange="uploadStudioProfilePhoto(this, false)" />
        </label>
      </div>

      ${
        gallery.length === 0
          ? `<div style="padding:18px; border-radius:12px; border:1px dashed var(--border); text-align:center; font-size:0.78rem; color:var(--text-secondary);">No studio photos uploaded yet. Upload your real room photos to build trust with filmmakers.</div>`
          : `<div style="display:grid; grid-template-columns:repeat(auto-fill, minmax(140px, 1fr)); gap:10px;">
              ${gallery
                .map(
                  (url) => `
                  <div style="border:1px solid ${url === coverPhoto ? 'var(--brand)' : 'var(--border)'}; border-radius:10px; overflow:hidden; background:#fff;">
                    <img src="${escapeHtml(url)}" style="width:100%; height:90px; object-fit:cover; display:block;" />
                    <div style="padding:6px; display:flex; gap:4px; justify-content:space-between;">
                      ${url === coverPhoto ? `<span style="font-size:0.65rem; font-weight:800; color:var(--brand);">★ Cover</span>` : `<button type="button" class="btn btn-ghost" style="padding:2px 6px; font-size:0.64rem;" onclick="setStudioCoverPhoto('${escapeHtml(url)}')">Set Cover</button>`}
                      <button type="button" class="btn btn-danger-ghost" style="padding:2px 6px; font-size:0.64rem;" onclick="removeStudioGalleryPhoto('${escapeHtml(url)}')">Remove</button>
                    </div>
                  </div>
                `
                )
                .join('')}
            </div>`
      }
    `;
  } else {
    contentHtml = `
      <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
        <div style="font-size:0.76rem; color:var(--text-secondary);">Edit suite names, rates (Hourly / 4h / 8h / Overnight), and add more rooms.</div>
        <button type="button" class="btn btn-emerald" style="padding:6px 10px; font-size:0.74rem;" onclick="addStudioProfileRoomRow()">+ Add Room</button>
      </div>
      <div style="max-height:360px; overflow-y:auto; display:flex; flex-direction:column; gap:10px;">
        ${rooms
          .map(
            (rm, idx) => `
            <div style="padding:12px; border-radius:12px; border:1px solid var(--border); background:var(--surface-2);">
              <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; margin-bottom:8px;">
                <input type="text" id="epRmName_${idx}" class="field" value="${escapeHtml(rm.name)}" placeholder="Room Name" style="font-weight:700;" />
                <button type="button" class="btn btn-danger-ghost" style="padding:5px 9px; font-size:0.72rem;" onclick="removeStudioProfileRoomRow(${idx})">Remove</button>
              </div>
              <div style="display:grid; grid-template-columns:1fr 1fr; gap:8px; margin-bottom:8px;">
                <div>
                  <label style="font-size:0.68rem; color:var(--text-secondary);">Category</label>
                  <input type="text" id="epRmCat_${idx}" class="field" value="${escapeHtml(rm.category)}" />
                </div>
                <div>
                  <label style="font-size:0.68rem; color:var(--text-secondary);">Capacity (people)</label>
                  <input type="number" id="epRmCap_${idx}" class="field" min="1" value="${escapeHtml(String(rm.capacity || 6))}" />
                </div>
              </div>
              <div style="display:grid; grid-template-columns:repeat(4, 1fr); gap:6px; margin-bottom:8px;">
                <div>
                  <label style="font-size:0.66rem; color:var(--text-secondary);">Hourly (₹)</label>
                  <input type="number" id="epRmHr_${idx}" class="field" min="0" value="${escapeHtml(String(rm.hourly_rate || 0))}" />
                </div>
                <div>
                  <label style="font-size:0.66rem; color:var(--text-secondary);">4h Shift (₹)</label>
                  <input type="number" id="epRm4h_${idx}" class="field" min="0" value="${escapeHtml(String(rm.half_day_rate || 0))}" />
                </div>
                <div>
                  <label style="font-size:0.66rem; color:var(--text-secondary);">8h Shift (₹)</label>
                  <input type="number" id="epRm8h_${idx}" class="field" min="0" value="${escapeHtml(String(rm.full_day_rate || 0))}" />
                </div>
                <div>
                  <label style="font-size:0.66rem; color:var(--text-secondary);">Overnight (₹)</label>
                  <input type="number" id="epRmOv_${idx}" class="field" min="0" value="${escapeHtml(String(rm.overnight_rate || 0))}" />
                </div>
              </div>
              <input type="text" id="epRmDesc_${idx}" class="field" value="${escapeHtml(rm.description || '')}" placeholder="Room description (optional)" />
            </div>
          `
          )
          .join('')}
      </div>
    `;
  }

  body.innerHTML = `
    ${tabsHtml}
    ${contentHtml}
    <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; margin-top:16px; padding-top:12px; border-top:1px solid var(--border); flex-wrap:wrap;">
      ${
        CURRENT_USER?.role === 'studio' && CURRENT_USER?.staff_role !== 'engineer'
          ? `<button type="button" class="btn btn-danger-ghost" style="color:#b91c1c; border-color:#fca5a5; font-size:0.74rem;" onclick="closeModal('studioProfileModal'); openDeleteAccountModal('studio');">Delete Studio Account</button>`
          : `<span></span>`
      }
      <div style="display:flex; gap:8px;">
        <button type="button" class="btn btn-ghost" onclick="closeModal('studioProfileModal')">Cancel</button>
        <button type="button" class="btn btn-emerald" onclick="submitStudioProfile()">Save Studio Profile</button>
      </div>
    </div>
  `;
}

// ============================================================================
// PROMPT #55: SELF-SERVICE ACCOUNT / STUDIO DELETION & ADMIN STUDIO DELETE
// ============================================================================
function openDeleteAccountModal(mode = 'creator') {
  const modal = document.getElementById('deleteAccountModal');
  const title = document.getElementById('delAcctTitle');
  const body = document.getElementById('delAcctBody');
  if (!modal || !body) return;

  const isStudio = mode === 'studio' || CURRENT_USER?.role === 'studio';
  if (title) {
    title.textContent = isStudio ? 'Delete Studio Account Permanently' : 'Delete Account Permanently';
  }
  const items = isStudio
    ? [
        'Studio profile, public showcase URL &amp; contact details',
        'All rooms, suites, rates &amp; uploaded studio photos',
        'All engineer &amp; owner staff logins for this studio',
        'All bookings, calendar slot blocks &amp; check-in records',
        'All invoices, payment ledger entries, quotations &amp; customer records',
        'All studio reviews, tasks &amp; support tickets',
      ]
    : [
        'Your creator profile, login &amp; saved studio shortlist',
        'All bookings (future held slots will be released immediately)',
        'All EvoPoints &amp; loyalty ledger history',
        'All reviews you submitted &amp; your support tickets',
      ];

  body.innerHTML = `
    <div style="background:#fef2f2; border:1px solid #fecaca; border-radius:10px; padding:12px; margin-bottom:14px;">
      <div style="font-size:0.8rem; font-weight:800; color:#991b1b; margin-bottom:6px;">
        This action is permanent and cannot be undone.
      </div>
      <div style="font-size:0.74rem; color:#7f1d1d; margin-bottom:6px;">Everything below will be permanently deleted:</div>
      <ul style="margin:0; padding-left:18px; font-size:0.74rem; color:#7f1d1d; line-height:1.55;">
        ${items.map((x) => `<li>${x}</li>`).join('')}
      </ul>
    </div>
    <div class="form-row">
      <label style="color:#7f1d1d; font-weight:700;">Current PIN</label>
      <input type="password" id="delAcctPin" class="field" inputmode="numeric" maxlength="6" placeholder="Enter your PIN" oninput="updateDeleteAccountConfirmState()" />
    </div>
    <div class="form-row">
      <label style="color:#7f1d1d; font-weight:700;">Type <strong>DELETE</strong> to confirm</label>
      <input type="text" id="delAcctConfirmText" class="field" placeholder="DELETE" autocomplete="off" oninput="updateDeleteAccountConfirmState()" />
    </div>
    <div id="delAcctErr" style="font-size:0.74rem; color:#dc2626; font-weight:700; min-height:16px; margin-bottom:8px;"></div>
    <div style="display:flex; justify-content:flex-end; gap:8px;">
      <button type="button" class="btn btn-ghost" onclick="closeModal('deleteAccountModal')">Cancel</button>
      <button type="button" id="delAcctSubmitBtn" class="btn" disabled style="background:#dc2626; color:#fff; border:1px solid #b91c1c; opacity:0.45; font-weight:800;" onclick="submitDeleteAccount()">
        Permanently Delete Everything
      </button>
    </div>
  `;
  modal.classList.add('open');
}

function updateDeleteAccountConfirmState() {
  const pin = (document.getElementById('delAcctPin')?.value || '').trim();
  const txt = (document.getElementById('delAcctConfirmText')?.value || '').trim().toUpperCase();
  const btn = document.getElementById('delAcctSubmitBtn');
  if (!btn) return;
  const ok = pin.length >= 4 && txt === 'DELETE';
  btn.disabled = !ok;
  btn.style.opacity = ok ? '1' : '0.45';
}

async function submitDeleteAccount() {
  const pin = (document.getElementById('delAcctPin')?.value || '').trim();
  const confirmText = (document.getElementById('delAcctConfirmText')?.value || '').trim();
  const errEl = document.getElementById('delAcctErr');
  const btn = document.getElementById('delAcctSubmitBtn');
  if (errEl) errEl.textContent = '';
  if (btn) btn.disabled = true;
  try {
    await apiCall('/api/account/delete', {
      pin,
      confirm_text: confirmText,
    });
    closeModal('deleteAccountModal');
    if (typeof logoutToLoginScreen === 'function') {
      await logoutToLoginScreen();
    } else {
      AUTH_TOKEN = null;
      CURRENT_USER = null;
      localStorage.removeItem('evostudio_auth_token');
      renderAll();
    }
    showToast('Account and all associated data permanently deleted.');
  } catch (e) {
    if (errEl) errEl.textContent = e.message || 'Deletion failed. Please check your PIN.';
    if (btn) updateDeleteAccountConfirmState();
  }
}

async function adminDeleteStudio(studioId, studioName) {
  const typed = window.prompt(
    `PERMANENT DELETION WARNING\n\nDelete "${studioName}" and ALL rooms, staff logins, bookings, invoices, payments, quotations, and reviews?\n\nType DELETE to confirm:`
  );
  if (typed === null) return;
  if (typed.trim().toUpperCase() !== 'DELETE') {
    showToast('Deletion cancelled — you must type DELETE to confirm.');
    return;
  }
  try {
    const res = await apiCall('/api/admin/studios/delete', {
      studio_id: studioId,
      selected_date: APP_STATE.selected_date,
    });
    APP_STATE = res;
    renderAll();
    showToast(`Studio "${studioName}" permanently deleted.`);
  } catch (e) {
    showToast(e.message || 'Failed to delete studio.');
  }
}
