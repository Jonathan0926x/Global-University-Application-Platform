# UniGlobe — Complete System & Production Architecture Audit (December 2026)

**Audit Timestamp:** 2026-12-21  
**Audited Baseline Commit:** `02e4b69725fd5e7d0c9aed5a7633d566be13b197` (`main`, synced with `origin/main`)  
**Live Production Backend:** `https://uniglobe-api.onrender.com` (`status: healthy`, `auth_provider: local_jwt`)  
**Live Production Frontend:** `https://global-university-application-platf.vercel.app` (Vercel Project `prj_jVUl7zI77Sb3pTF0iEHP0Cw2Eb9t`)  
**Local Automated Baseline:** Backend `117 / 117` passing (`pytest`), Frontend `13 / 13` passing (`vitest`), `20` Next.js routes building cleanly.

---

## 1. Executive Architecture & Feature Status Classification

### 1.1 Fully Implemented & Operational
- **Authentication & Production Hardening (`apps/api/app/core/password_auth.py`, `auth_provider.py`, `api/v1/auth.py`):**
  - PBKDF2-HMAC-SHA256 (`310,000` iterations) password hashing, HS256 `local_jwt` issuance & verification, Clerk RS256/JWKS verification support, SHA-256 hashed single-use password-reset tokens, optional transactional email adapter (`none` | `resend` | `smtp`), sliding-window per-IP rate limiting, strict security headers, and fail-closed startup blocking `mock` auth in `staging`/`production`.
- **Fail-Closed Document Vault (`apps/api/app/services/document_vault.py`, `api/v1/documents.py`, `api/v1/applications.py`):**
  - Returns HTTP `503` whenever `ENABLE_DOCUMENT_UPLOADS=false` (active in production) or when private S3/R2 storage and ClamAV scanning are not operational.
- **Global Scholarship & Net Price Engine (`apps/api/app/services/financial_engine.py`, `scholarship_eligibility.py`):**
  - `69` audited global scholarships with 15-field provenance, 5-state student eligibility classification, 7-way international transfer classification, variable vs. fixed aid separation, and localized structured reason codes across 10 locales.
- **Specialized Intelligence Engines:**
  - Milestone 3 conditional admissions requirement evaluator (`requirements_engine.py`), Milestone 4 3-tier transfer credit articulation engine (`transfer_engine.py`), Milestone 5 4-dimensional explainable matching engine (`matching_engine.py`), Milestone 6 `pgvector` epistemic RAG counselor (`counselor.py`), and Milestone 7 append-only submission evidence & audit retention triggers (`evidence_ops.py`).

### 1.2 Partially Implemented
- **Global University Discovery (`/universities` & `GET /api/v1/institutions/search`):**
  - Supports basic faceted filtering and 24-per-page offset pagination, **but lacks** accent-insensitive search (`unaccent`), `alternative_names` / country-name / country-code search in `q`, `pg_trgm` fuzzy matching, deterministic pagination tie-breaking (`id ASC`), URL query-state synchronization (shareable search URLs), configurable page sizes, active filter chips, mobile filter drawer, saved/bookmarked shortlist actions, side-by-side comparison on `/universities`, city/major/program/currency/min-tuition/portal-availability/deadline/accreditation filters, and honest `"Include unreported tuition"` control.
- **Universal Student Profile (`/profile` & `apps/api/app/api/v1/profiles.py`):**
  - Stores legal/preferred names, citizenship, residency, intended major/term, and basic academic enrollments, **but omits** UI and API wiring for contact/address fields, date of birth, languages spoken, personal background, secondary academic interests, preferred destination countries, financial aid context, extracurricular activities, and adding individual courses/grades to enrollments.
- **Official University Portal Routing (`Stage 12` — `routing_engine.py`, `/universities/[id]`, `/applications`):**
  - `ApplicationRoute` exists, **but** `/universities/[id]` renders an unverified raw anchor link instead of a prominent `"Open Official Application Portal"` handoff component with domain display, verification badge, leaving-UniGlobe notice, unverified warning, and standardized fallback notice. Country-level centralized platforms (`Études en France`, `Parcoursup`, `UCAS`, `OUAC`, `uni-assist`) are not resolved as pathway-aware institutional routes when an institution has `institution_id = NULL` national platform coverage, and `admissions_page_only` is not distinguished from `verified` portals.

### 1.3 Present in Schema/Client Only (Disconnected from UI or API)
- **`ExtracurricularActivity` & `StandardizedTest` (`apps/api/app/models/application.py`):** Database tables exist in PostgreSQL, but no CRUD endpoints exist in `profiles.py` and no UI exists on `/profile`.
- **Course Creation on `/profile` (`addCourse` in `apps/web/src/lib/api-client.ts`):** Backend endpoint `POST /api/v1/profile/enrollments/{id}/courses` and client helper exist, but `/profile/page.tsx` provides no form to add courses and grades.

### 1.4 Missing Common App-Inspired Workflow Stages
- **Stage 3 Saved Shortlist & Side-by-Side Comparison on `/universities`:** Dedicated `saved_institutions` persistence and multi-institution comparison drawer directly inside discovery.
- **Stage 6 Reusable vs. University-Specific Application Questions:** Shared question bank (reusable answers across universities) paired with independent school-specific prompts and per-application overrides.
- **Stage 7 Dedicated Essay Workspace:** Essay drafting, live word count & character limit tracking, draft duplication, reusable templates, university-specific versions, and linked-application tracking.
- **Stage 8 Recommendation Management:** Teacher/counselor/other recommender registry, contact details, per-application requirement linking, submission instructions, and honest local tracking status (never claiming automated emails when `EMAIL_PROVIDER=none`).
- **Stage 9 Cross-Application Document Metadata Checklist:** Document planning & requirement mapping across 8 required categories (`transcripts`, `diplomas`, `test_scores`, `identification`, `essays`, `recommendation_letters`, `financial_documents`, `language_certificates`) where one document record can satisfy multiple applications while binary file uploads remain fail-closed (`503`).
- **Stage 10 Centralized Deadlines Calendar & List View:** Monthly calendar grid + filterable list view covering university, program, scholarship, document, and recommendation deadlines with timezone-aware upcoming/overdue states and `"Not verified"` honesty.
- **Stage 11 Pre-Handoff Application Readiness Review:** Per-application readiness audit displaying completed/missing requirements, incomplete essays, missing documents, recommendation status, deadline warnings, and official portal launch.
- **Section 7 Unified Application Dashboard Counters & Cards:** All 7 summary metrics (*Total selected, In progress, Awaiting documents, Ready for submission, Upcoming deadlines, Reported submitted, Requiring attention*) and rich per-university cards with deep links into every workspace tool.

---

## 2. Detailed Issue Register (Root Causes, Files, Severity & Verification)

| ID | Severity | Issue Description | Root Cause | Affected Files | Recommended Solution | Status | Verification Method |
|---|---|---|---|---|---|---|---|
| **ISS-01** | **P0 Critical** | Production Render catalog serves only **740** institutions (`0` US schools) vs. **7,411** locally. | `render.yaml` `preDeployCommand` runs only `global_mvp_seed`, `user_catalog_seed`, and `priority8_enrichment_seed`. Local US IPEDS/Scorecard ZIPs live in gitignored `data/raw/us/`, and `requirements_seed` / `articulation_seed` / full `routing_seed` were omitted from `preDeployCommand`. | `render.yaml`, `apps/api/app/ingestion/*` | Bundle a compact, deterministic compressed public-domain catalog snapshot (`global_institutions_catalog_v1.json.gz`) + idempotent `production_catalog_bootstrap.py` seeding all `7,411` institutions, programs, costs, verified requirements, deadlines, articulation rules, routes, and scholarships without touching user data. | In Progress (Phase 2) | Local fresh-DB test + live Render `/api/v1/institutions/filters` returning `7,411` post-deploy. |
| **ISS-02** | **P0 Critical** | University selectors hide **98.6%** of the catalog behind a 100-row native `<select>`. | `GET /api/v1/institutions` (`applications.py:195`) caps results at `limit=100` with hardcoded US IPEDS priority. `/applications`, `/first-year`, `/transfer`, and `/financial` call `fetchInstitutions()` and render native `<select>` dropdowns. | `apps/api/app/api/v1/applications.py`, `apps/web/src/app/applications/page.tsx`, `first-year/page.tsx`, `transfer/page.tsx`, `financial/page.tsx` | Build `/api/v1/institutions/autocomplete` (debounced, paginated, accent-insensitive) and reusable ARIA `<UniversityAutocomplete />`; replace every native institution `<select>` across the frontend. | Planned (Phases 2–3) | Unit tests + Playwright/Browser E2E Journey D searching non-top-100 universities globally. |
| **ISS-03** | **P0 Critical** | Search fails on unaccented international queries (`"Etat d'Haiti"` -> `0` hits; `"Montreal"` vs `"Montréal"` mismatch) and lacks pagination tie-breaker. | `search_institutions()` uses English `plainto_tsquery` + accented `ILIKE` without PostgreSQL `unaccent()`, omits `alternative_names`, country names, and ISO codes from `q`, omits `pg_trgm` similarity, and sorts without `Institution.id.asc()` tie-breaker. | `apps/api/app/api/v1/institutions.py`, `apps/api/alembic/versions/*` | Add immutable `f_unaccent` wrapper + GIN trigram & B-tree indexes via reversible migration; search across unaccented `official_name`, `alternative_names`, `abbreviation`, `city`, `state_province`, `Country.name`, `Country.name_local`, and `country_code`; add `Institution.id.asc()` tie-breaker. | Planned (Phase 2) | Pytest assertions for `"Oxford"`, `"McGill"`, `"Montreal"`/`"Montréal"`, `"Etat d'Haiti"`/`"État d'Haïti"`, `"Sorbonne"`, `"Cape Town"`, plus zero-overlap pagination test. |
| **ISS-04** | **P0 High** | Clean Render rebuild risk with `psycopg[binary]>=3.2.0` and `postgres://` / `postgresql://` URLs. | SQLAlchemy 2.0 maps bare `postgresql://` to `psycopg2` by default; commit `910b874` switched `requirements.txt` to `psycopg` v3 without URL dialect normalization in `database.py` / `alembic/env.py`. | `apps/api/app/config.py`, `apps/api/app/database.py`, `apps/api/alembic/env.py` | Normalize `postgres://` and `postgresql://` to `postgresql+psycopg://` automatically when `psycopg` v3 is installed and `psycopg2` is absent. | Planned (Phase 2) | Unit test verifying URL normalization across `postgres://`, `postgresql://`, and `postgresql+psycopg://`. |
| **ISS-05** | **P1 High** | 4 Scorecard 8-digit branch-campus records share identical `(official_name, city, state)` with main IPEDS rows without campus label. | College Scorecard rows (`10635101`, `12265801`, `19857001`, `49178301`) have `is_main_campus=false` but `campus_name=NULL`. | `apps/api/app/ingestion/*` | Populate explicit `campus_name` and `parent_institution_id` linkage on branch campuses during catalog normalization so multi-campus records are clearly differentiated. | Planned (Phase 2) | SQL & API audit confirming `0` undifferentiated duplicate `(official_name, city, state, country, campus_name)` tuples. |
| **ISS-06** | **P1 High** | `/universities` lacks URL query sync, shareable filter URLs, saved shortlist, side-by-side comparison, configurable page size, and excludes `NULL`-tuition schools when `tuition_max` is set. | Filter state is stored only in React `useState`; `tuition_max` SQL filter has no `include_unreported_tuition` toggle; missing city, major/program, currency, min-tuition, portal-verified, deadline, delivery-mode, and accreditation filters. | `apps/api/app/api/v1/institutions.py`, `apps/web/src/app/universities/page.tsx` | Expand backend filter parameters (preserving `"Not reported"` distinction) and upgrade `/universities` with URL `searchParams` sync, filter chips, mobile drawer, saved list, and 2–4 school comparison modal. | Planned (Phase 3) | Vitest URL state tests + Browser E2E Journeys A, B, C, D. |
| **ISS-07** | **P1 High** | Official Portal Infrastructure (`Stage 12`) conflates admissions pages with portals on `/universities/[id]` and under-resolves national portals (`Études en France`, `UCAS`, `OUAC`, `uni-assist`). | `/universities/[id]` links raw `application_portal_url \|\| admissions_website`; `resolve_institution_routing` ignores country/system routes and lacks explicit `admissions_page_only` vs `verified` vs `needs_verification` vs `no_verified_destination` states and pathway URLs (UG, transfer, grad, international). | `apps/api/app/models/routing.py`, `services/routing_engine.py`, `apps/web/src/components/universities/OfficialPortalCard.tsx`, `universities/[id]/page.tsx`, `applications/page.tsx` | Upgrade portal resolution & schema to support pathway-specific destinations, 5 explicit verification statuses, domain display, leaving-UniGlobe notice, unverified confirmation, and exact fallback copy via reusable `<OfficialPortalButton />`. | Planned (Phase 4) | Pytest portal routing matrix + Browser E2E Journey E. |
| **ISS-08** | **P1 High** | Common App-inspired unified stages (Profile extensions, Reusable Questions, Essay Workspace, Recommenders, Document Checklist Mapper, Centralized Deadlines Calendar, Readiness Review, 7-counter Dashboard) incomplete. | Earlier milestones focused on admissions/scholarship intelligence engines rather than end-to-end student workspace authoring tools. | Additive Alembic migration, `apps/api/app/models/workspace.py`, `api/v1/workspace.py`, `/profile`, `/applications`, `/dashboard`, `/documents` | Add reversible Alembic migration + strict profile-isolated APIs + integrated UI tabs across `/profile`, `/applications`, `/documents`, and `/dashboard`. | Planned (Phases 5–6) | Pytest CRUD + cross-student IDOR negative tests + Browser E2E Journeys A–E. |
| **ISS-09** | **P1 Medium** | Remaining hardcoded English strings on `/first-year`, `/transfer`, `/documents`, and newly added workflow views. | Initial Dec 20 localization pass focused on `/dashboard`, `/profile`, `/universities`, and `/applications`. | `apps/web/src/lib/i18n/mvp-translations.ts`, `first-year/page.tsx`, `transfer/page.tsx`, `documents/page.tsx` | Complete `en-US`, `fr-FR`, and `ht-HT` translation keys across all primary and secondary student views and add automated locale-completeness assertions. | Planned (Phase 6) | Vitest translation completeness suite + Browser E2E in EN, FR, and HT. |

---

## 3. Verified Database Baseline Comparison (2026-12-21)

| Metric | Local PostgreSQL (`uniglobe`) | Live Production Render (`uniglobe-api`) | Target After Phase 2 & 8 |
|---|---:|---:|---:|
| **Total Institutions** | `7,411` | `740` | `7,411` |
| **Published Institutions** | `7,411` | `740` | `7,411` |
| **Unpublished Institutions** | `0` | `0` | `0` |
| **US Institutions (`country_code = 'US'`)** | `6,644` | `0` | `6,644` |
| **International (Non-US) Institutions** | `767` (44 countries) | `740` (40 countries) | `767` (44 countries) |
| **Total Countries Represented** | `45` | `40` | `45` |
| **Geographic Regions Represented** | `7` | `5` | `7` |
| **Verified Institutions (`is_verified = true`)** | `6,699` | `65` | `6,699` |
| **Needs Verification (`is_verified = false`)** | `712` | `675` | `712` |
| **Has Official Website** | `7,222` (`189` missing) | `551` | `7,222` |
| **Has Official Admissions URL** | `5,295` | `28` | `5,295+` |
| **Has Application Portal URL** | `4,829` | `18` | `4,829+` |
| **Missing `country_code`** | `0` | `0` | `0` |
| **Academic Program Classifications** | `21,434` | `0` | `21,434` |
| **Versioned Institution Cost Rows** | `7,074` | `0` | `7,074` |
| **Verified Admission Requirements** | `94` | `0` | `94+` |
| **Verified Institutional Deadlines** | `25` | `0` | `25+` |
| **Verified Global Scholarships** | `69` | `69` | `69` |
| **Application Routing Entries** | `428` | `21` | `500+` |
