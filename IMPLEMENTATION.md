# Eternally Yours — Production Implementation Specification

**Stack:** Angular 21 (`@angular/build:application`) · Django 5.2.14 · Django REST Framework · SimpleJWT + django-allauth/dj-rest-auth · SQLite (WAL) / MySQL · Chart.js 4.5 · Leaflet + OpenStreetMap + Nominatim · Pure-Python Vector PDF 1.4

---

## 1. Visual Design System & Frontend Architecture

- **Theme Aesthetic (`frontend/src/styles.css`):** Warm ivory background (`#FBF8F3`), deep plum headings and primary navigation (`#4A2545`), muted mauve accents (`#9E7B90`), champagne gold highlights (`#C9A962`), sage green positive statuses (`#5E8B71`), and dark-mode toggle support (`color-scheme: dark`).
- **Standardized Typography:** `Cormorant Garamond` display headings + `Montserrat` body text, loaded non-blocking via `frontend/src/index.html` (`media="print" onload="this.media='all'"`).
- **Custom Scrollbars:** Ultra-slim `4px` theme-aware scrollbars across viewports and studio panels (`@supports not selector(::-webkit-scrollbar)` fallback).
- **Performance & Lighthouse Optimizations:**
  - All 28 routes lazy-loaded (`loadComponent`) with per-route SEO titles in `frontend/src/app/app.routes.ts`.
  - Dynamic `import('leaflet')` in `WorldLocationPickerComponent` so map libraries load only when opened.
  - `loading="lazy" decoding="async"` with explicit dimensions on discovery cards.
  - `frontend/public/robots.txt`, `icon.svg`, and `manifest.webmanifest`.

---

## 2. Backend Apps & Database Models

### A. `users` (`backend/users/`)
- **Models:** `User` (roles `USER`, `CLIENT`, `ADMIN`; MFA secret & flag; OTP hash & expiry; `session_version` for session revocation; email/mobile verification; marketing/analytics privacy consents; currency & theme prefs), `Subscription`, `VendorVerification` (GSTIN & KYC doc metadata), `VendorBankAccount`, `AuditLog`.
- **Database Indexes:** `idx_user_role`, `idx_user_email`.
- **Endpoints:**
  - `POST /api/auth/login/`, `/api/auth/registration/`, `/api/auth/google/`
  - `GET/PATCH /api/auth/user/`
  - `POST /api/users/verify-contact/` (OTP issue & verification)
  - `GET/POST /api/users/mfa/` (TOTP secret + verification + session revocation)
  - `GET/DELETE /api/users/privacy/` (GDPR data export & account anonymization)
  - `GET /api/admin/overview/` (O(1) SQL-aggregated KPIs & category metrics)
  - `/api/admin/users/`, `/api/admin/audit-logs/`, `/api/users/subscriptions/`, `/api/users/verifications/`, `/api/users/bank-accounts/`

### B. `events` (`backend/events/`)
- **Models:** `Venue` (country, state, district, address, capacity), `Event` (category, price, lat/lng, coverage_radius, verified/flagged badges), `EventGalleryImage`, `VendorAvailability`, `Booking`, `Enquiry` (package tier, quote breakdown, contract terms, validity, 20% deposit, reschedule & cancel tracking), `PaymentOrder`, `PaymentTransaction`, `Dispute`, `PayoutRequest`, `Invoice` (18% GST calculation), `WeddingCard` (UUID primary key, 66 template identifiers, custom venue & coordinates), `RSVP` (unique QR/pass check-in code & check-in timestamp).
- **Database Indexes (10L+ Scale):**
  - `Event`: `idx_event_cat_created`, `idx_event_client_created`, `idx_event_lat_lng`, `idx_event_price`, `idx_event_verified_created`.
  - `Booking`: `idx_booking_user_created`, `idx_booking_status_created`, `idx_booking_event_date`.
  - `Enquiry`: `idx_enq_user_created`, `idx_enq_evt_status`, `idx_enq_date_status`.
  - `PaymentTransaction`: `idx_pay_payer_created`, `idx_pay_evt_kind_st`.
- **Key Features:**
  - Indexed SQL bounding-box pre-filter (`latitude__range`, `longitude__range`, `[:500]`) before Haversine distance filtering + universal keyword search (`?q=...`) across title, description, category, venue, country/state/district, and vendor name.
  - Pure-Python Quotation PDF generator (`backend/events/pdf_utils.py`, `/api/events/enquiries/<id>/quotation_pdf/`).
  - Double-booking prevention across vendor blocked dates and confirmed bookings.

### C. `planning` (`backend/planning/`)
- **Models:**
  - `EventGroup` & `Collaborator`: Shared wedding workspace (`couple_names`, `wedding_date`, `wedding_location`) with RBAC (`OWNER`, `CO_PLANNER`, `PLANNER`, `FAMILY`, `VIEWER`) and strict unauthorized workspace isolation.
  - `WeddingCeremony`: Multi-event support (`ENGAGEMENT`, `MEHNDI`, `HALDI`, `SANGEET`, `WEDDING`, `RECEPTION`, `CUSTOM`) with per-event date/time, venue, guest estimate, budget allocation, and assigned vendor enquiries — auto-synced to `TimelineMilestone`.
  - `PlanningChecklist` & `ChecklistItem`: Default & custom categories, starter checklist seeding (`seed_defaults`), descriptions, due dates, priority (`HIGH`/`MEDIUM`/`LOW`), assignees, inline JSON subtasks, sort order (`reorder`), bulk actions (`bulk_action`).
  - `TimelineMilestone`: Chronological, monthly Calendar, and List views, reminder lead days (`3/7/14/30d`), and suggested timeline generator (`generate_from_date`).
  - `PlanningDocument`: Workspace-isolated records (`QUOTATION`, `AGREEMENT`, `CONTRACT`, `RECEIPT`, `INVOICE`, `PAYMENT_PROOF`, `OTHER`) linked to enquiries/ceremonies.
  - `PlanningComment` & `PlanningActivity`: Entity/workspace discussions and live activity log.
  - Connected models: `Collection`, `CollectionItem`, `BudgetCategory`, `SeatingTable`, `SeatingAssignment`.
- **Overview Endpoint:** `GET /api/planning/overview/` aggregates real completion %, countdown, priorities, upcoming deadlines, budget commitments, confirmed bookings, RSVP/seating counts, ceremonies, documents, and recent activity.

### D. `payments` — Option B Integrated Platform Payments (`backend/payments/`, `/api/v1/`)
Eternally Yours acts strictly as marketplace & booking orchestration software; regulated fund collection and vendor settlements are executed by an approved marketplace split provider (**Razorpay Route** or **Cashfree Easy Split**) isolated behind `PaymentProviderAdapter`.
- **Provider Adapters (`backend/payments/providers/`):** `PaymentProviderAdapter` (`base.py`), `RazorpayRouteAdapter` (`razorpay_route.py`), `CashfreeEasySplitAdapter` (`cashfree_easy_split.py`) with raw-body HMAC-SHA256 webhook signature verification.
- **Models:**
  - `PaymentProviderAccount`: Vendor linked merchant KYC state machine (`NOT_STARTED`, `SUBMITTED`, `PENDING_REVIEW`, `ACTION_REQUIRED`, `APPROVED`, `RESTRICTED`, `REJECTED`). Checkout blocks non-`APPROVED` vendors.
  - `CommissionRule`, `BookingPaymentPlan`, `PaymentMilestone`: Configurable **4% (`400` bps)** commission stored as an immutable acceptance snapshot (`terms_accepted_at`); all currency split arithmetic runs strictly in **integer paise** (`to_paise`, `calculate_split_paise`). Default split: 30% booking advance, 50% pre-wedding, 20% final.
  - `CommissionEntry`: Per-payment gross basis, platform commission, gateway fee, GST on fee, and vendor net share.
  - `VendorTransfer`: Separate settlement lifecycle (`NOT_ELIGIBLE`, `PENDING`, `TRANSFER_INITIATED`, `TRANSFER_PROCESSED`, `SETTLED`, `FAILED`, `REVERSED`, `ON_HOLD`).
  - `RefundRecord` & `RefundAllocation`: Capped full/partial refunds, proportional commission reversal, `VendorReceivable` recovery if vendor already `SETTLED`.
  - **Immutable Double-Entry Ledger:** `LedgerAccount`, `LedgerTransaction` (`external_event_ref` unique idempotency), `LedgerEntry` (`DEBIT == CREDIT` enforced atomically).
  - `PaymentWebhookEvent` & `PaymentReconciliation`: Idempotent replay protection (`IGNORED_DUPLICATE`) and automated daily exception detection.
- **API Endpoints (`/api/v1/`):**
  - Couple: `/bookings/<id>/accept-quote/`, `/payment-summary/`, `/milestones/`, `/milestones/<id>/checkout/`, `/refund-requests/`, `/payments/<id>/status/`, `/payments/<id>/receipt/`
  - Vendor: `/vendor/payment-onboarding/`, `/payment-account/`, `/transactions/`, `/settlements/`, `/commission-summary/`, `/refunds/`
  - Admin & Webhooks: `/admin/payments/`, `/vendors/<id>/approve-onboarding/`, `/refunds/<id>/approve/`, `/reconciliation/`, `/ledger/`, `/disputes/`, `/webhooks/razorpay/`, `/webhooks/cashfree/`

### E. `interactions` & `tours`
- `interactions`: Reviews/ratings, comments, enquiry chat (`enq_<id>`), support chat (`support_<user_id>`), notifications (`mark_read`), saved/liked vendors, and AI Planning Agent (`ai_agent.py` + `AIPlanLog`).
- `tours`: Pilgrimage package catalogue & tour booking flows.

---

## 3. Global Scale & Security Configuration (`backend/config/`)
- **10+ Lakh Scale:** Global `StandardPagination` (`PAGE_SIZE = 50`, `max_page_size = 200`), `GZipMiddleware`, `CONN_MAX_AGE = 60`, SQLite WAL + 64MB cache pragmas, `select_related` / `prefetch_related` query bounds verified by `assertNumQueries(3)` on paginated discovery and SQL `EXPLAIN QUERY PLAN` index scans.
- **Security Controls:** JWT auth + session revocation (`session_version`), OTP & TOTP admin MFA, strict role-based & workspace-based permissions, signed webhook verification, idempotency keys, and zero secret exposure in frontend code.

---

## 4. Key Frontend Modules & Studio Capabilities
- **Discovery (`/`):** Universal `?q=...` search + compact worldwide location picker (`My Location` GPS reverse geocoding, curated world hubs, Nominatim search, dynamic Leaflet world-map pinning).
- **Planning Hub (`/planning`):** 7-tab workspace (Overview, Checklists, Timeline/Calendar, Vendors/Quotes + Chat History, Ceremonies, Documents Vault, Family Collaboration).
- **Wedding Card Studio (`/wedding-card/generate`) & RSVP Website (`/wedding-card/:id`):** **66 unique templates** across 7 categories (including **12 Premium** templates), Portrait/Landscape orientation, Zoom, live preview, 1200px PNG export (`downloadWeddingCardPng`), guest list CSV export, and QR pass check-in.
- **Three Payment Portals:**
  - Couple (`/budget`): Quote terms acceptance, milestone breakdown, split checkout, official payment receipt viewer.
  - Vendor (`/vendor/payouts`): Provider KYC onboarding, 4% commission breakdown, separate settlement table, refund adjustments.
  - Admin (`/admin/finance`): Onboarding approvals, refund approvals, daily reconciliation runs, and double-entry ledger inspector.

---

## 5. Verification Baseline
- Backend: `manage.py check` clean; `manage.py test users events interactions planning payments` passes **17 tests** covering pagination query bounds, SQLite index usage, QR check-in, multi-event sync, workspace authorization, collaborator isolation, and full Option B split-settlement/webhook/ledger/refund flows.
- Frontend: `npm run build` compiles cleanly with `182.13 kB` estimated initial transfer size.
