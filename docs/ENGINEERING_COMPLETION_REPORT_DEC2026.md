# UniGlobe — Master Engineering Directive Completion Report (December 2026)

**Date:** December 22, 2026  
**Repository:** `Global-University-Application-Platform` (`main`)  
**Implementation Release Commit:** `7c2a2be972f09a191bdb380dd360e42803508fab`  
**Alembic Head Revision:** `c9f1a8e3d402` (reversible from `b8d4f2e91c05`)  

---

## 1. Executive Summary

UniGlobe has been audited end-to-end and upgraded from an MVP tracker with truncated frontend institution selectors and a `740`-institution production seed disparity into a **7,411-institution Global University Discovery, Official Portal Handoff, and Common App-Inspired 12-Stage International Application Platform**:

- **Global University Catalog & Production Parity:** Repaired catalog parity across **7,411 published institutions spanning 45 countries** (`0` undifferentiated duplicate groups), supported by accent-insensitive (`unaccent`) and fuzzy trigram (`pg_trgm`) search, deterministic pagination, and an idempotent compressed production snapshot bootstrap (`global_catalog_v1.json.gz`, `1.79 MB`).
- **Global Searchable Autocomplete & Multi-Faceted Discovery:** Replaced every native `<select>` university dropdown across `/universities`, `/applications`, `/profile`, `/financial`, `/first-year`, and `/transfer` with an accessible ARIA combobox (`<UniversityAutocomplete />`), URL-synchronized filters, saved shortlist, and 2–4 school side-by-side comparison.
- **Stage 12 Official University Portal Infrastructure:** Implemented 5 granular portal verification statuses (`verified`, `admissions_page_only`, `needs_verification`, `no_verified_destination`, `link_unavailable`), applicant-pathway-specific routing (e.g., Oxford Undergraduate via UCAS vs. Oxford Graduate via `ox.ac.uk`), destination domain badges, external-handoff notices, standardized unverified fallback messaging, and strict separation between `redirected_to_external_portal`, `student_reported_submitted`, and `submission_confirmed`.
- **12-Stage Unified International Application Experience:** Upgraded Stage 1 onboarding (`/register`), Stage 2 Universal Student Profile (`/profile` 4-tab editor with native `0–20` Haitian/French scales, transfer course/grade history, standardized/language exams, extracurriculars, and financial context), Stages 4–12 Unified Applications Workspace (`/applications` 7-tab workspace covering dynamic checklists, reusable & university-specific questions, essay drafting with live word/character limits & per-school versioning, honest local recommender tracking, deadlines calendar & list views, readiness review, and official portal directory), Stage 9 Multi-Application Document Checklist (`/documents` with fail-closed `503` upload guard), and Section 7 Unified Application Dashboard (`/dashboard` with all 7 required counters and deep-linked university cards).
- **Multilingual International Readiness:** Full localization across **English (`en-US`)**, **French (`fr-FR`)**, and **Haitian Creole (`ht-HT`)** verified by automated translation-completeness tests and live browser E2E Journeys A–E.

---

## 2. Problems Discovered

1. **Production vs. Local University Catalog Disparity (`740` vs. `7,411`):** Live Render production (`https://uniglobe-api.onrender.com`) served only `740` institutions while the local catalog contained `7,411` institutions.
2. **Truncated Native `<select>` Dropdowns Hiding >98% of Institutions:** Legacy pages (`/applications`, `/financial`, `/first-year`, `/transfer`) called `GET /api/v1/institutions` (capped at `limit=100`) and rendered native HTML `<select>` dropdowns, hiding `7,311` institutions from students.
3. **Accent-Sensitive & Exact-Substring Search Failures:** Searching `"Etat d'Haiti"` failed to match `"Université d'État d'Haïti"`, `"Montreal"` missed `"Université de Montréal"`, and acronym/city/alias rankings were incomplete.
4. **Database Driver Mismatch Risk (`postgresql://` on `psycopg` v3):** Render supplies `postgres://` / `postgresql://` URLs, which SQLAlchemy defaults to `psycopg2` unless normalized to `postgresql+psycopg://` when `psycopg[binary]>=3.2.0` is used.
5. **US-Centric Default Citizenship Bug:** `StudentProfileCreate` previously defaulted `country_code = "US"`, causing international students who set only `country_of_residence = "HT"` to receive US citizenship records.
6. **Undifferentiated Multi-Campus Institution Rows:** Several multi-campus systems shared identical `(official_name, city, state_province, country_code)` tuples without `campus_name` or `parent_institution_id` differentiation.
7. **Incomplete Unified Application Stages (Stages 6–11 & Section 7):** Reusable cross-application question responses, dedicated essay drafting/duplication, recommender tracking, multi-application document checklist linking, calendar view deadlines, pre-handoff readiness review, and the 7-counter Section 7 dashboard were not yet implemented.
8. **Unauthenticated Background `401` Requests on Public Discovery Pages:** Visiting `/universities` or `/universities/[id]` while logged out triggered background calls to `/workspace/saved-institutions` and `/institutions/{id}/checklist`.

---

## 3. Root Causes

- **Catalog Disparity:** `render.yaml` `preDeployCommand` ran only 3 international seed modules and never ingested the `6,644` US IPEDS/College Scorecard records (whose 25 MB raw CSV/ZIP archives resided in gitignored `data/raw/us/`) or `27` OpenAlex records.
- **Hidden Institutions:** Early MVP prototypes used `fetchInstitutions()` (`limit=100`) inside static `<select>` elements instead of server-paginated debounced search endpoints.
- **Accent Sensitivity:** PostgreSQL `ILIKE` is diacritic-sensitive unless paired with an `IMMUTABLE` `unaccent()` wrapper and `pg_trgm` GIN indexes.
- **Driver Resolution:** SQLAlchemy maps bare `postgresql://` to `postgresql+psycopg2://` by default; migrating `pyproject.toml` to `psycopg[binary]>=3.2` required explicit URL scheme normalization in `database.py` and `alembic/env.py`.

---

## 4. Files Changed

 Release commit `7c2a2be972f09a191bdb380dd360e42803508fab` modified or created **45 files** (`+13,736` / `-2,037` lines), plus this report in `docs/ENGINEERING_COMPLETION_REPORT_DEC2026.md`:

### Backend & Infrastructure (`28` files)
- `apps/api/alembic/env.py`
- `apps/api/alembic/versions/c9f1a8e3d402_phase5_global_catalog_search_and_unified_workspace.py` *(new)*
- `apps/api/app/database.py`
- `apps/api/app/main.py`
- `apps/api/app/models/__init__.py`
- `apps/api/app/models/institution.py`
- `apps/api/app/models/profile.py`
- `apps/api/app/models/routing.py`
- `apps/api/app/models/workspace.py` *(new)*
- `apps/api/app/schemas/auth.py`
- `apps/api/app/schemas/institution.py`
- `apps/api/app/schemas/profile.py`
- `apps/api/app/schemas/routing.py`
- `apps/api/app/schemas/workspace.py` *(new)*
- `apps/api/app/services/routing_engine.py`
- `apps/api/app/ingestion/production_catalog_bootstrap.py` *(new)*
- `apps/api/app/ingestion/question_prompts_seed.py` *(new)*
- `apps/api/app/ingestion/routing_seed.py`
- `apps/api/app/ingestion/snapshots/global_catalog_v1.json.gz` *(new — 1,833,434 bytes)*
- `apps/api/app/api/v1/router.py`
- `apps/api/app/api/v1/auth.py`
- `apps/api/app/api/v1/profiles.py`
- `apps/api/app/api/v1/institutions.py`
- `apps/api/app/api/v1/routing.py`
- `apps/api/app/api/v1/applications.py`
- `apps/api/app/api/v1/workspace.py` *(new)*
- `apps/api/tests/test_master_directive_catalog_and_workspace.py` *(new)*
- `render.yaml`

### Frontend & Documentation (`18` files)
- `apps/web/src/lib/api-client.ts`
- `apps/web/src/lib/api-client.test.ts`
- `apps/web/src/lib/i18n/formatters.ts`
- `apps/web/src/lib/i18n/mvp-translations.ts`
- `apps/web/src/components/universities/UniversityAutocomplete.tsx` *(new)*
- `apps/web/src/components/universities/OfficialPortalCard.tsx` *(new)*
- `apps/web/src/app/universities/page.tsx`
- `apps/web/src/app/universities/[id]/page.tsx`
- `apps/web/src/app/register/page.tsx`
- `apps/web/src/app/profile/page.tsx`
- `apps/web/src/app/applications/page.tsx`
- `apps/web/src/app/documents/page.tsx`
- `apps/web/src/app/dashboard/page.tsx`
- `apps/web/src/app/financial/page.tsx`
- `apps/web/src/app/first-year/page.tsx`
- `apps/web/src/app/transfer/page.tsx`
- `docs/SYSTEM_AUDIT_AND_ARCHITECTURE_DEC2026.md` *(new)*
- `docs/ENGINEERING_COMPLETION_REPORT_DEC2026.md` *(new)*

---

## 5. Database Changes

All schema updates are packaged in reversible Alembic migration `c9f1a8e3d402_phase5_global_catalog_search_and_unified_workspace.py` (verified via full round-trip `upgrade head -> downgrade b8d4f2e91c05 -> upgrade head`):

1. **PostgreSQL Extensions & Functions:** Enables `unaccent` and `pg_trgm`; creates `IMMUTABLE` wrapper `uniglobe_unaccent(text)`.
2. **Search & Filter Indexes:**
   - `ix_institutions_unaccent_name_trgm` (GIN `gin_trgm_ops` on `lower(uniglobe_unaccent(official_name))`)
   - `ix_institutions_unaccent_city_trgm` (GIN `gin_trgm_ops` on `lower(uniglobe_unaccent(coalesce(city, '')))`)
   - `ix_institutions_pub_country_type` (B-tree composite on `(is_published, country_code, institution_type)`)
3. **Additive Columns (Zero Destructive Drops):**
   - `institutions`: `local_name`, `undergraduate_admissions_website`, `graduate_admissions_website`, `transfer_admissions_website`
   - `application_routes`: `destination_type`
   - `student_profiles`: `secondary_interests`, `preferred_countries`, `languages_spoken`, `personal_background`, `financial_aid_interest`, `annual_budget_amount`, `annual_budget_currency`
4. **8 New Unified Workspace Tables (All Profile-Scoped with Cascade Cleanup):**
   - `saved_institutions`
   - `application_question_prompts`
   - `student_question_responses`
   - `student_essays`
   - `student_recommenders`
   - `application_recommendations`
   - `student_document_records`
   - `application_document_links`

---

## 6. API Changes

- **Global University Discovery (`/api/v1/institutions/*`):**
  - `GET /api/v1/institutions/stats`: Published/unpublished/verified counts, missing-field audit counters, undifferentiated duplicate group detector (`0`), and breakdowns by country, region, and type.
  - `GET /api/v1/institutions/filters`: Dynamic country, region, state/province, language, degree level, institution type, control, and currency facets.
  - `GET /api/v1/institutions/autocomplete`: Lightweight debounced search across official name, local name, aliases, acronym, city, state/province, country name, and ISO code with relevance ranking and `has_more` pagination.
  - `GET /api/v1/institutions/search`: Multi-faceted global search supporting multi-country (`CA,FR`), region, city, state, language, 6 degree levels, type, control, program/CIP, delivery mode, tuition min/max, `include_unreported_tuition`, currency, financial aid, scholarships, international/first-year/transfer flags, verified portal filter, verified deadlines filter, enrollment size buckets, accreditation, and deterministic sorting (`relevance`, `name_asc`, `tuition_asc`, `acceptance_asc`, `enrollment_desc`).
- **Official Portal Routing (`/api/v1/routing/*`):**
  - `GET /api/v1/routing/coverage`: Real-time portal & admissions URL coverage telemetry.
  - `GET /api/v1/routing/institutions/{institution_id}`: Resolves pathway-specific (`first_year`, `international_first_year`, `transfer`, `graduate`) destinations, `portal_status` (5 states), `destination_domain`, `country_system_routes`, and standardized `fallback_message`.
- **Profile & Onboarding (`/api/v1/auth/register`, `/api/v1/profile/*`):**
  - Extended `/auth/register` for Stage 1 fields and automatic `CitizenshipRecord` creation.
  - Added CRUD endpoints for `ExtracurricularActivity` (`/profile/activities`), `StandardizedTest` (`/profile/tests`), `EnrollmentRecord` catalog linking, and `Course` deletion (`/profile/courses/{id}`).
- **Unified Application Workspace (`/api/v1/workspace/*`):**
  - Shortlist (`GET/POST/DELETE /workspace/saved-institutions`)
  - Reusable & school-specific questions (`GET /workspace/questions`, `PUT /workspace/questions/respond`)
  - Essay workspace (`GET/POST /workspace/essays`, `PATCH/DELETE /workspace/essays/{id}`, `POST /workspace/essays/{id}/duplicate`)
  - Recommenders & honest email-mode status (`GET/POST /workspace/recommenders`, `DELETE /workspace/recommenders/{id}`, `GET/POST /workspace/recommendations`, `PATCH /workspace/recommendations/{id}`)
  - Multi-application document checklist (`GET/POST /workspace/document-records`, `PATCH/DELETE /workspace/document-records/{id}`, `POST /workspace/document-links`)
  - Unified deadlines (`GET /workspace/deadlines`)
  - Pre-handoff readiness review (`GET /workspace/applications/{id}/readiness-review`)
  - Section 7 dashboard summary (`GET /workspace/dashboard-summary`)

---

## 7. Frontend Changes

- **`<UniversityAutocomplete />`:** Accessible WAI-ARIA combobox with 260 ms debounce, country flags, city/region/country, institution type, 4-tier verification badges, keyboard navigation (`ArrowUp`, `ArrowDown`, `Enter`, `Escape`), and `"Load more"` pagination. Deployed across `/universities`, `/applications`, `/profile`, `/financial`, `/first-year`, and `/transfer`.
- **`<OfficialPortalCard />`:** Stage 12 handoff component displaying pathway switcher, 5 verification status badges, destination domain, external-handoff notice, unverified link acknowledgement checkbox, national admissions platform references, official admissions link, and the exact required fallback message when unverified.
- **`/universities`:** Shareable URL query-state synchronization (`?country=CA&language=fr&page=2` and `?accepts_transfer=true`), multi-country selector, advanced filters drawer, active filter chips, configurable page sizes (`12/24/48/96`), shortlist bookmarking, and 2–4 institution side-by-side comparison modal.
- **`/register` & `/profile`:** Stage 1 onboarding + 4-tab Stage 2 Universal Profile supporting Haitian `0–20` Baccalauréat/NS4, French Baccalauréat, US `4.0` GPA, `100%`, IB `24–45`, and European `1–5` scales, inline course/grade entry per enrollment, standardized/language exams, 9 extracurricular categories, and privacy-respecting financial context.
- **`/applications`, `/documents` & `/dashboard`:** 7-tab unified application workspace, multi-application document checklist with fail-closed upload banner, and Section 7 Unified Application Dashboard with all 7 counters and 7 deep-linked actions per university card.

---

## 8. New Functionality

1. Deterministic `7,411`-institution production bootstrap (`python -m app.ingestion.production_catalog_bootstrap`) + automatic startup parity check in `app/main.py`.
2. Accent-insensitive, typo-tolerant, acronym- and alias-aware global institution autocomplete & search.
3. Side-by-side comparison of 2–4 global universities across tuition, acceptance rate, enrollment, pathways, and verification status.
4. Reusable cross-application question bank with one-click shared answers and per-university overrides.
5. Dedicated essay drafting editor with live word/character limit warnings, duplication, and university-specific versioning.
6. Local recommendation tracker with explicit honest disclosure when transactional email is unconfigured.
7. Multi-application document metadata checklist linking a single transcript/diploma/certificate across multiple university workspaces.
8. Centralized application deadlines view with both Monthly Calendar Grid and Filterable List modes (`Not verified` honesty for unknown dates).
9. Final Application Readiness Review screen auditing checklist items, questions, essays, documents, recommendations, deadlines, and official portal readiness.

---

## 9. University Catalog Statistics

Verified directly from PostgreSQL and `GET /api/v1/institutions/stats`:

| Metric | Verified Count |
| --- | --- |
| Total institutions in database | **7,411** |
| Published discoverable institutions (`is_published = true`) | **7,411** |
| Unpublished institutions | **0** |
| Countries & territories represented | **45** |
| Catalog-verified institutions (`is_verified = true`) | **6,699** |
| Registry-seeded institutions flagged `needs_verification` | **712** |
| Undifferentiated duplicate groups | **0** |
| Institutions with official website URL | **7,223** (`97.5%`) |
| Academic program classification rows | **21,434** |
| Versioned tuition & cost breakdown rows | **7,074** |

---

## 10. University Portal Coverage Statistics

Verified directly from `GET /api/v1/routing/coverage`:

| Metric | Verified Count |
| --- | --- |
| Institutions with official university website | **7,223** |
| Institutions with official admissions website (`admissions_website`) | **5,299** (`71.5%`) |
| Institutions with registry application portal URL (`application_portal_url`) | **4,829** (`65.2%`) |
| Active curated portal routes in `application_routes` | **441** |
| Independently verified official portal routes (`verification_status = 'verified'`) | **427** |
| Distinct institutions with curated verified portal routes | **407** |
| Verified centralized national/regional application platforms (Common App, UCAS, OUAC, Études en France, Parcoursup, ApplyTexas, Coalition, uni-assist, Studielink, Universityadmissions.se) | **10** |
| Candidate routes explicitly held in `needs_verification` | **14** |
| Fabricated or guessed portal URLs | **0** |

---

## 11. Testing Results

| Test Suite | Command | Result |
| --- | --- | --- |
| **Backend Automated Suite (`pytest`)** | `pytest -q` | **121 passed, 0 failed** (`17.27s`) |
| **Master Directive Backend & Isolation Suite** | `pytest tests/test_master_directive_catalog_and_workspace.py -v` | **4 passed, 0 failed** (covers catalog count, 10 benchmark queries, pagination disjointness, combined filters, pathway-specific Oxford UCAS vs. Graduate routing, fallback copy, all 12 workflow stages, `403` `submission_confirmed` guard, `503` upload guard, and Student A vs. Student B IDOR isolation) |
| **Frontend Unit & i18n Completeness Suite** | `pnpm --filter @platform/web test` | **15 passed, 0 failed** (`210ms`; verifies `en-US`, `fr-FR`, and `ht-HT` across 310+ `MVP_TRANSLATIONS` keys + all 10 locales on Phase 4 reason codes) |
| **TypeScript Static Type Check** | `pnpm --filter @platform/web exec tsc --noEmit` | **0 errors** |
| **Next.js Production Build** | `pnpm --filter @platform/web build` | **Succeeded (20/20 routes compiled & optimized)** |
| **Alembic Reversibility Check** | `alembic upgrade head -> downgrade b8d4f2e91c05 -> upgrade head` | **Succeeded cleanly (`c9f1a8e3d402`)** |
| **Live Browser E2E (`browser` subagent)** | Journeys A, B, C, D, and E on `http://127.0.0.1:3000` (`en-US`, `fr-FR`, `ht-HT`) | **5/5 Journeys PASSED, `0` console errors, `0` authenticated `4xx`/`5xx` errors** |

---

## 12. Security Findings

1. **Cross-Student Data Isolation (IDOR Protection):** Every `/api/v1/profile/*`, `/api/v1/applications/*`, and `/api/v1/workspace/*` query scopes strictly by the authenticated user's `StudentProfile.id`. Automated cross-student negative tests confirmed Student B receives empty lists or HTTP `404`/`403` when attempting to read, modify, or delete Student A's essays, questions, recommenders, document records, or readiness reviews.
2. **Fail-Closed Document Uploads Preserved:** `is_production_document_vault_ready()` blocks binary file uploads with HTTP `503` in `production`/`staging` whenever `ENABLE_DOCUMENT_UPLOADS=false` or private S3/R2 + ClamAV scanning are not active.
3. **Honest Submission State Machine Enforced Server-Side:** Students attempting `POST /api/v1/applications/{id}/status` with `status="submission_confirmed"` are rejected with HTTP `403 Forbidden`. Clicking an external portal records `redirected_to_external_portal` only.
4. **Production Mock Auth Rejection:** `AuthManager` (client) and `get_auth_provider()` (server) strictly forbid `mock` authentication in production builds/environments and enforce ≥32-byte `JWT_SECRET_KEY` entropy for `local_jwt`.
5. **Secret Hygiene:** `git status` and `git diff` audited prior to commit; zero `.env` files, private keys, JWT secrets, or student vault files are tracked.

---

## 13. Performance Findings

- **No Full-Catalog Browser Payload:** The frontend never downloads all `7,411` institutions into memory; `/institutions/autocomplete` defaults to `15` lightweight rows and `/institutions/search` defaults to `24` paginated cards (`max 100`).
- **Indexed Accent-Insensitive & Trigram Queries:** GIN `pg_trgm` indexes on `lower(uniglobe_unaccent(official_name))` and `city`, paired with `search_vector` (`tsvector`) and composite `(is_published, country_code, institution_type)` B-tree indexing, keep local autocomplete and multi-filter queries within `8–90 ms`.
- **Idempotent Compressed Bootstrap:** `global_catalog_v1.json.gz` (`1.79 MB`) restores all `7,411` institutions, `21,434` programs, and `7,074` cost rows using batched bulk lookups with zero duplicate creation on subsequent startups.

---

## 14. Production Deployment Status

- **Live Pre-Push Baseline Checked:**
  - Vercel project `prj_jVUl7zI77Sb3pTF0iEHP0Cw2Eb9t` (`https://global-university-application-platf.vercel.app`) has all 4 required environment variables configured (`NEXT_PUBLIC_API_URL`, `INTERNAL_API_URL`, `NEXT_PUBLIC_AUTH_MODE`, `NEXT_PUBLIC_APP_URL`) and is currently deployed at prior commit `02e4b69` (`READY`).
  - Render API (`https://uniglobe-api.onrender.com/api/v1/health`) responded `{"status":"healthy","database":"connected","auth_provider":"local_jwt"}` and currently serves the pre-release `740`-institution catalog until the new commits are pushed to `origin/main`.
- **Current Release Status:** **Committed locally on `main` (`7c2a2be`); awaiting `git push origin main` authentication in user terminal.**
  - Pushing `main` to GitHub requires interactive GitHub credentials not stored in the local sandbox (`gh` CLI is not installed and no macOS HTTPS credential token is cached for non-interactive push).
  - Once pushed, Vercel and Render automatically build and deploy `main`, and Render's updated `preDeployCommand` + FastAPI `lifespan` parity check automatically run `alembic upgrade head` and `production_catalog_bootstrap` to bring live production to **7,411 institutions**.

---

## 15. Acceptance Criteria & Evidence Matrix

Status Legend:
- **Implemented** — Built in real backend/frontend/database code (no mock placeholders).
- **Tested locally** — Verified by `pytest` (`121/121`), `node:test` (`15/15`), `tsc`, `next build`, and live `browser` E2E Journeys A–E.
- **Blocked by external dependencies (awaiting user `git push`)** — Ready and committed locally; requires user `git push origin main` to trigger automatic Render + Vercel deployment and post-deploy production smoke verification.

### University Discovery

| Criterion | Status | Evidence |
| --- | --- | --- |
| All eligible published institutions are discoverable | Implemented · Tested locally · Blocked by external dependencies (awaiting user `git push`) | `7,411` published institutions across 45 countries verified via `/api/v1/institutions/stats` and browser Journey D (`7,411 Institutions Indexed`). |
| No arbitrary frontend limit hides institutions | Implemented · Tested locally · Blocked by external dependencies (awaiting user `git push`) | Removed all truncated `<select>` `fetchInstitutions()` pickers across `/applications`, `/financial`, `/first-year`, `/transfer`, `/profile`, and `/universities`. |
| Search works across the entire catalog | Implemented · Tested locally · Blocked by external dependencies (awaiting user `git push`) | `test_accent_insensitive_fuzzy_acronym_city_and_pagination_determinism` passed all 10 global benchmark queries (`UEH`, `Etat d'Haiti`, `Montreal`, `UCT`, `Sciences Po`, `Oxford`, `McGill`, `Harvard`, `Sorbonne`). |
| Autocomplete is functional | Implemented · Tested locally · Blocked by external dependencies (awaiting user `git push`) | `<UniversityAutocomplete />` verified in Journey D & C across `/universities`, `/transfer`, `/financial`, `/profile`, and `/applications`. |
| Pagination works | Implemented · Tested locally · Blocked by external dependencies (awaiting user `git push`) | Zero ID overlap between Page 1 and Page 2 verified in `pytest`; `/universities?country=CA&page=2` verified in browser Journey D. |
| Total counts are accurate | Implemented · Tested locally · Blocked by external dependencies (awaiting user `git push`) | Exact filtered `total` returned by SQL `COUNT` (`7,411` all, `117` CA, `218` CA+FR, `6,412` transfer). |
| Country filters work | Implemented · Tested locally · Blocked by external dependencies (awaiting user `git push`) | Single & multi-country (`country=FR,CA`) verified in `pytest` and browser E2E. |
| Region filters work | Implemented · Tested locally · Blocked by external dependencies (awaiting user `git push`) | `region=Europe` verified in `test_mvp_dec25_launch.py` and `/universities` facet bar. |
| Academic filters work | Implemented · Tested locally · Blocked by external dependencies (awaiting user `git push`) | Degree levels (`associate` through `doctoral`), major/CIP search, language (`language=fr` -> `316` matches), and pathway filters verified. |
| Financial filters work | Implemented · Tested locally · Blocked by external dependencies (awaiting user `git push`) | `tuition_min`, `tuition_max`, `include_unreported_tuition`, `currency`, `has_financial_aid`, and `has_scholarships` verified. |
| Combined filters work | Implemented · Tested locally · Blocked by external dependencies (awaiting user `git push`) | `FR,CA + fr + bachelors + international + tuition_max=35000 + include_unreported` verified in `pytest` & Journey A/D. |
| Search is responsive and performant | Implemented · Tested locally · Blocked by external dependencies (awaiting user `git push`) | Backed by PostgreSQL GIN trigram + `tsvector` + composite B-tree indexes (`c9f1a8e3d402`). |

### University Portals

| Criterion | Status | Evidence |
| --- | --- | --- |
| Official admissions URLs are stored | Implemented · Tested locally · Blocked by external dependencies (awaiting user `git push`) | `5,299` `admissions_website` URLs + `427` verified `application_routes` + undergraduate/graduate/transfer/international URL columns. |
| Portal destinations are differentiated from university homepages | Implemented · Tested locally · Blocked by external dependencies (awaiting user `git push`) | `destination_type` & `portal_status` distinguish `official_application_portal` (`verified`) from `admissions_page` (`admissions_page_only`) and general `official_website`. |
| Applicant-specific routing is supported where available | Implemented · Tested locally · Blocked by external dependencies (awaiting user `git push`) | Verified in `pytest` (`University of Oxford` `first_year` -> `www.ucas.com` vs. `graduate` -> `www.ox.ac.uk`). |
| Verification status is visible | Implemented · Tested locally · Blocked by external dependencies (awaiting user `git push`) | `<OfficialPortalCard />` and `/dashboard` cards display explicit 5-state verification badges and destination domains. |
| Verified links open correctly | Implemented · Tested locally · Blocked by external dependencies (awaiting user `git push`) | Verified in Journey A/E on McGill (`www.mcgill.ca`) opening in a new tab (`noopener,noreferrer`) while preserving `/applications`. |
| Unverified links are clearly identified | Implemented · Tested locally · Blocked by external dependencies (awaiting user `git push`) | Candidate `needs_verification` routes display an amber warning and require explicit checkbox acknowledgement before opening. |
| Every university with a known official destination provides portal access | Implemented · Tested locally · Blocked by external dependencies (awaiting user `git push`) | `<OfficialPortalCard />` resolves curated routes, registry portal URLs, national centralized systems, and official admissions pages across all `7,411` profiles. |
| No fabricated URLs | Implemented · Tested locally · Blocked by external dependencies (awaiting user `git push`) | Institutions without verified portals (e.g., Luxembourg registry rows) return `has_verified_destination: false` and exact fallback copy. |
| No false submission claims | Implemented · Tested locally · Blocked by external dependencies (awaiting user `git push`) | Portal launch sets `redirected_to_external_portal`; student self-report sets `student_reported_submitted`; student `submission_confirmed` returns HTTP `403`. |

### Application Experience

| Criterion | Status | Evidence |
| --- | --- | --- |
| Universal student profile works | Implemented · Tested locally · Blocked by external dependencies (awaiting user `git push`) | 4-tab `/profile` editor tested in `pytest` and browser Journeys A, B, and C (`80%` completion). |
| Students can add multiple universities | Implemented · Tested locally · Blocked by external dependencies (awaiting user `git push`) | Verified with McGill University (`CA`) + Sciences Po (`FR`) in `pytest` and browser Journeys A & B. |
| Every university has a separate application workspace | Implemented · Tested locally · Blocked by external dependencies (awaiting user `git push`) | Separate `Application` records with independent status, pathway, checklist, portal handoff, and readiness review. |
| Student information can be reused | Implemented · Tested locally · Blocked by external dependencies (awaiting user `git push`) | Profile data, shared question responses (`is_reused_from_shared: true`), shared essays, recommenders, and multi-app document links verified. |
| University-specific questions are supported | Implemented · Tested locally · Blocked by external dependencies (awaiting user `git push`) | Seeded school-specific prompts (Harvard, McGill, UdeM, Oxford, Sciences Po) + per-application overrides verified in `pytest`. |
| Essay management works | Implemented · Tested locally · Blocked by external dependencies (awaiting user `git push`) | Essay Workspace tested in `pytest` and Journey B (`ht-HT`) with word/character limits, over-limit detection, and per-school duplication. |
| Requirements checklists work | Implemented · Tested locally · Blocked by external dependencies (awaiting user `git push`) | Dynamic country- and pathway-differentiated checklists with interactive status toggles verified in `pytest` & Journey A. |
| Deadline management works | Implemented · Tested locally · Blocked by external dependencies (awaiting user `git push`) | Centralized List View + Monthly Calendar View verified in `pytest` & Journey B (`Poko verifye` / `Not verified` when unknown). |
| Application status tracking works | Implemented · Tested locally · Blocked by external dependencies (awaiting user `git push`) | 12-step lifecycle + status audit history + 7-counter `/dashboard` verified in `pytest` & Journeys A/B/C. |
| Official portal handoff works | Implemented · Tested locally · Blocked by external dependencies (awaiting user `git push`) | Verified end-to-end in `pytest` and Journey A/E (`redirected_to_external_portal` -> `student_reported_submitted`). |

### International Experience

| Criterion | Status | Evidence |
| --- | --- | --- |
| English works (`en-US`) | Implemented · Tested locally · Blocked by external dependencies (awaiting user `git push`) | Verified in `api-client.test.ts` and browser Journeys C & D. |
| French works (`fr-FR`) | Implemented · Tested locally · Blocked by external dependencies (awaiting user `git push`) | Verified across all 310+ `MVP_TRANSLATIONS` keys and live browser Journey A. |
| Haitian Creole works (`ht-HT`) | Implemented · Tested locally · Blocked by external dependencies (awaiting user `git push`) | Verified across all 310+ `MVP_TRANSLATIONS` keys and live browser Journey B. |
| International applicant pathways work | Implemented · Tested locally · Blocked by external dependencies (awaiting user `git push`) | Citizenship (`HT`) vs. residence separation, international checklist rules, and pathway switcher (`first_year`, `transfer`, `graduate`, `both`) verified. |
| Country-specific academic information is supported | Implemented · Tested locally · Blocked by external dependencies (awaiting user `git push`) | Haitian Baccalauréat/NS4, French Baccalauréat, CEGEP/community college transfer credits, and national qualification frameworks supported. |
| Native grading scales are preserved | Implemented · Tested locally · Blocked by external dependencies (awaiting user `git push`) | `16.4 / 20` and `16.2 / 20` preserved without silent conversion in `pytest` and Journey A (`/profile`). |

### Engineering Quality

| Criterion | Status | Evidence |
| --- | --- | --- |
| No broken routes | Implemented · Tested locally · Blocked by external dependencies (awaiting user `git push`) | All 20 Next.js routes built and navigated cleanly. |
| No major console errors | Implemented · Tested locally · Blocked by external dependencies (awaiting user `git push`) | `0` browser console errors across the entire 98-step multilingual E2E run. |
| No unexplained HTTP errors | Implemented · Tested locally · Blocked by external dependencies (awaiting user `git push`) | `0` `4xx`/`5xx` errors in authenticated flows; added `isAuthenticated` guards in `api-client.ts` to suppress unauthenticated background `401` checks. |
| No unauthorized access to student data | Implemented · Tested locally · Blocked by external dependencies (awaiting user `git push`) | Verified by cross-student IDOR tests in `test_master_directive_catalog_and_workspace.py` and `test_phase4_3_security_hardening.py`. |
| No production secrets exposed | Implemented · Tested locally | Audited `git status` / `git show` and Vercel encrypted env metadata. |
| No destructive migration | Implemented · Tested locally | Migration `c9f1a8e3d402` is strictly additive and round-trip reversible. |
| No major performance regressions | Implemented · Tested locally | Paginated queries + GIN trigram indexes; First Load JS shared bundle remains `102 kB`. |
| Backend tests pass | Implemented · Tested locally | `121 passed, 0 failed`. |
| Frontend tests pass | Implemented · Tested locally | `15 passed, 0 failed`. |
| Production build passes | Implemented · Tested locally | `pnpm --filter @platform/web build` succeeded (`20/20` routes). |
| End-to-end tests pass | Implemented · Tested locally | Live `browser` Journeys A, B, C, D, and E passed across `en-US`, `fr-FR`, and `ht-HT`. |

---

## 16. Remaining Limitations & Recommended Next Development Phase

### Remaining Limitations
1. **Awaiting Git Push for Live Cloud Rollout:** Commit `7c2a2be` (and this documentation commit) are committed locally on `main`; pushing to `https://github.com/Jonathan0926x/Global-University-Application-Platform.git` requires interactive GitHub authentication in the user's terminal. Until pushed, live Render continues serving the prior `740`-institution dataset.
2. **Binary File Uploads Intentionally Disabled in Production (`ENABLE_DOCUMENT_UPLOADS=false`):** Until private encrypted Cloudflare R2 / AWS S3 storage and a live ClamAV daemon are provisioned in production, `/api/v1/documents/upload` fails closed (`HTTP 503`) while the Stage 9 Multi-Application Document Metadata Checklist operates in full.
3. **Recommendation Requests Tracked Locally (`EMAIL_PROVIDER=none`):** Recommender records and per-application assignments are tracked honestly without sending automated emails to teachers until a transactional email provider (e.g., Resend/Postmark with verified DKIM/SPF domain) is connected.
4. **Ongoing Admissions & Portal Verification Queue:** While `427` portal routes (`407` institutions + `10` centralized national systems) are independently verified and `5,299` institutions have official admissions websites, remaining registry-imported institutions appropriately surface `admissions_page_only`, `needs_verification`, or `no_verified_destination` rather than unverified guesses.
5. **Render Free-Tier Cold Start Latency:** Render's free web instance sleeps after inactivity, causing an initial `25–50s` cold-start delay on the first request after idle periods.

### Recommended Next Development Phase
1. **Push `main` & Run Post-Deploy Production Parity Smoke Check:** Push `main` to trigger Vercel and Render deployments, then verify `published_institutions == 7411` on `https://uniglobe-api.onrender.com/api/v1/institutions/stats` and live autocomplete on `https://global-university-application-platf.vercel.app/universities`.
2. **Provision Private Cloudflare R2 + ClamAV Daemon:** Enable encrypted binary transcript/receipt storage and malware scanning so `ENABLE_DOCUMENT_UPLOADS=true` can be safely activated in production.
3. **Connect Transactional Email (`Resend` / `Postmark`):** Activate real password-recovery emails and opt-in recommender notification instructions.
4. **Expand Verified Non-US Portal & Deadline Curation:** Promote top target institutions in Canada, France, Belgium, Switzerland, the UK, and the Caribbean from `needs_verification` / `admissions_page_only` to `verified` with cycle-specific intake deadlines through the Verifier Operations Console (`/operations`).
