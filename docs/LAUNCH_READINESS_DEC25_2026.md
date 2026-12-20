# UniGlobe — Final Production Release Audit & Launch Package (Dec 25, 2026)

**Audit Completed:** December 20, 2026 (Final Pre-Release Verification)  
**Target Public Launch:** December 25, 2026  
**Priority Audience:** Haitian students (Haiti-based and diaspora) applying internationally  
**Priority Languages:** French (`fr-FR`), Haitian Creole (`ht-HT`), English (`en-US`)  
**Git Baseline:** branch `main`, HEAD `d19d483` (`origin/main`) — **uncommitted & unpushed** (stopped cleanly before Git/cloud operations)  
**Database Head:** Alembic `b8d4f2e91c05 (head)` (upgrade & downgrade SQL verified; idempotent across re-runs)

---

## 1. Final Release Audit Results (Dec 20, 2026)

| Verification Gate | Result | Details |
|---|---|---|
| **1. Backend Test Suite (`pytest -q`)** | **117 / 117 PASS** | `0` failed, `0` skipped (`21.67s`). Re-verified `test_mvp_dec25_launch.py` after final dependency & initial-migration hardening. |
| **2. Frontend Unit Tests (`pnpm test`)** | **13 / 13 PASS** | `0` failed, `0` skipped (`220ms`). |
| **3. Frontend Production Build (`pnpm build`)** | **20 / 20 PASS** | Next.js 15.5.29 production compilation, TypeScript check, and ESLint check all clean (`0` errors). |
| **4. Live Browser E2E (`fr-FR`, `ht-HT`, `en-US`)** | **10 / 10 PASS** | Full journey verified on freshly built `next start`: `LanguageModal` dark-on-white contrast fix confirmed in `fr-FR` & `ht-HT`; registration (`Mireille Laurent`, `HT`, `fr-FR`); logout/login round-trip; `/profile` (`Automne 2027`, all `161` countries incl. `FR`/`CH`/`HT`, `16.5 / 20` Haitian Baccalauréat enrollment, `Déclaré par l'étudiant`, legible credential card); `/universities` (`7 411` institutions, `EURECOM` amber `À VÉRIFIER`, `McGill` green `VÉRIFIÉ`); `/applications` (empty `Rentrée visée` input with `Automne 2027` placeholder, 12-status stepper in `fr-FR` & `ht-HT`, verified `https://www.mcgill.ca/applying/` URL); **`0` console errors and `0` HTTP `>= 400` responses**. |
| **5. Git Working-Tree & Ignore Audit** | **PASS (`47` entries)** | `31` modified tracked files + `16` untracked files/directories (`16` expanded files). Zero temp/backup/build/data artifacts will enter Git. |
| **6. Secret & `.env` Leak Scan** | **PASS (`0` secrets)** | `.env`, `.env.*` (including local `.env.production.example` and `infra/pilot/.env.pilot`), `*.pem`, `*.key`, and `/data/vault/` are strictly excluded by `.gitignore`. Regex scan across all modified & untracked files returned `0` credentials or keys. |
| **7. Migration & Seed Idempotency** | **PASS** | Re-running `alembic upgrade head`, `global_mvp_seed`, `user_catalog_seed`, and `priority8_enrichment_seed` inserted `0` duplicates and preserved exact counts (`7,411` institutions, `161` countries). Added `CREATE EXTENSION IF NOT EXISTS vector;` to `f957cf5e4815_initial_schema.py` so fresh PostgreSQL instances bootstrap unattended. |
| **8. Render & Vercel Config Audit** | **PASS** | Added missing `email-validator>=2.1.0` to `apps/api/requirements.txt` (required by Pydantic `EmailStr` in clean Render containers). Verified `render.yaml`, `apps/api/Procfile`, `vercel.json`, and `apps/web/next.config.ts`. |

---

## 2. Complete Git Working-Tree Inventory vs Baseline `d19d483`

### A. Modified Tracked Files (`31`)
- **Backend Auth, Security & Config (`10`):**
  - `apps/api/app/config.py` — `local_jwt`, email adapter settings, `ENABLE_DOCUMENT_UPLOADS`, JSON/comma `CORS_ORIGINS` parser
  - `apps/api/app/core/auth_provider.py` — `LocalJWTAuthProvider` (`>= 32`-char `JWT_SECRET_KEY` required in staging/prod; `mock` blocked)
  - `apps/api/app/api/deps.py` — allows real `local_jwt` Bearer tokens alongside dev mock tokens in dev/test only
  - `apps/api/app/api/v1/auth.py` — register, login, logout, forgot-password (wired to `email_service.py`, hides `dev_reset_token` in staging/prod), reset-password
  - `apps/api/app/api/v1/health.py` — sanitizes DB failure details outside dev/test
  - `apps/api/app/main.py` — structured ISO logging, per-IP rate limiting, security response headers
  - `apps/api/app/models/user.py` — `role`, `password_hash`, `password_reset_token_hash`, `password_reset_expires_at`
  - `apps/api/app/schemas/auth.py` — auth request/response Pydantic schemas
  - `apps/api/requirements.txt` — added `email-validator>=2.1.0` for Pydantic `EmailStr` in clean Render builds
  - `apps/api/alembic/versions/f957cf5e4815_initial_schema.py` — added `CREATE EXTENSION IF NOT EXISTS vector;` for unattended fresh PostgreSQL migration
- **Backend Upload Guards, Routing & Discovery (`5`):**
  - `apps/api/app/services/document_vault.py` — `is_production_document_vault_ready()` and fail-closed `get_vault_storage_provider()`
  - `apps/api/app/api/v1/documents.py` — HTTP `503` fail-closed guard on `/api/v1/documents/upload`
  - `apps/api/app/api/v1/applications.py` — HTTP `503` fail-closed guard on `/api/v1/applications/{id}/submission-evidence`
  - `apps/api/app/services/routing_engine.py` — expanded 12-state application lifecycle (`submission_confirmed` remains `403` for students)
  - `apps/api/app/api/v1/institutions.py` & `apps/api/app/ingestion/countries_seed.py` —*(6th file below)* `region`, `language`, `degree_level` search filters + `MC`, `TW`, `IL`, `MO` country metadata
- **Backend Existing Tests (`3`):**
  - `apps/api/tests/test_phase4_global_scholarship_expansion.py` — date-aware Dec 2026 deadline assertion & US-scoped Yale lookup
  - `apps/api/tests/test_phase4_student_eligibility_intelligence.py` — date-aware actionable coverage bounds
  - `apps/api/tests/test_phase4_4_staging_validation_and_adversarial.py` — explicit synthetic storage stub in staging ClamAV socket test
- **Frontend Auth, Localization & UI (`12`):**
  - `apps/web/next.config.ts` — security response headers & `INTERNAL_API_URL` rewrite
  - `apps/web/src/lib/auth/index.ts` — `localStorage` JWT session manager; `isDevMockAllowed()` unconditionally `false` when `NODE_ENV === "production"`
  - `apps/web/src/lib/api-client.ts` — `gpa_scale` field on enrollments
  - `apps/web/src/lib/i18n/translations.ts` — spreads `MVP_TRANSLATIONS`; `"Connecté"` in `fr-FR`
  - `apps/web/src/components/navigation/Header.tsx` — auth-aware user chip / `Sign Out`, `2xl` nav breakpoint preventing horizontal clipping
  - `apps/web/src/components/i18n/LanguageModal.tsx` — localized `fr-FR` / `ht-HT` / `en-US` labels & crisp light-surface contrast fix
  - `apps/web/src/components/universities/AdmissionsIntelligenceSection.tsx` — localized tabs, eligibility badges, deadlines, and checklist headers
  - `apps/web/src/app/dashboard/page.tsx` — removed fake metrics/fallbacks; localized `fr-FR` / `ht-HT` / `en-US`
  - `apps/web/src/app/profile/page.tsx` — Haitian `0–20` Baccalauréat scale, dynamic `161`-country selects, honest `Self-Reported` badge, fixed bottom card contrast
  - `apps/web/src/app/universities/page.tsx` — localized filters/regions/countries/cards, honest verification badges
  - `apps/web/src/app/universities/[id]/page.tsx` — localized detail views; fixed hardcoded `Verified` badge to respect `inst.is_verified`
  - `apps/web/src/app/applications/page.tsx` — localized 12-state tracker & routing directory; cleared pre-filled `"Fall 2027"` input default

### B. Untracked Files / Directories (`16` entries -> `16` files)
1. `apps/api/Procfile`
2. `apps/api/alembic/versions/b8d4f2e91c05_mvp_auth_password_fields.py`
3. `apps/api/app/core/password_auth.py`
4. `apps/api/app/ingestion/global_mvp_seed.py`
5. `apps/api/app/ingestion/priority8_enrichment_seed.py`
6. `apps/api/app/ingestion/user_catalog_seed.py`
7. `apps/api/app/services/email_service.py`
8. `apps/api/tests/test_mvp_dec25_launch.py`
9. `apps/web/src/app/forgot-password/page.tsx`
10. `apps/web/src/app/login/page.tsx`
11. `apps/web/src/app/register/page.tsx`
12. `apps/web/src/app/reset-password/page.tsx`
13. `apps/web/src/lib/i18n/mvp-translations.ts`
14. `docs/LAUNCH_READINESS_DEC25_2026.md`
15. `render.yaml`
16. `vercel.json`

### C. Generated, Temporary & Local Environment Files Verified Excluded by `.gitignore`
- `apps/web/.next/`, `.turbo/`, `apps/web/.turbo/`, `apps/api/.turbo/`
- `node_modules/`, `apps/web/node_modules/`
- `apps/api/**/__pycache__/`, `infra/pilot/__pycache__/`, `apps/api/.pytest_cache/`
- `data/` (including local `data/vault/` test uploads)
- `.env.production.example` (matched by `.env.*` in `.gitignore`, preventing accidental commit if populated locally)

---

## 3. Launch Checklist (A–F)

### A. Completed Locally
- `7,411` discoverable institutions across `45` countries (`40/40` requested countries, `0` normalized non-US duplicates, `471/500 = 94.2%` priority-8 official website coverage, `0` missing priority-8 cities, UPMC historical merger flagged).
- Self-hosted PBKDF2 + HS256 JWT auth (`local_jwt`) + Clerk RS256/JWKS support + `/login`, `/register`, `/forgot-password`, `/reset-password`.
- Complete `fr-FR`, `ht-HT`, and `en-US` localization across primary student flows, `LanguageModal`, and `/universities/[id]`.
- Fail-closed production guards for mock auth, document uploads (both upload endpoints + storage provider), reset tokens, and sanitized health errors.
- Transactional email service adapter (`none` | `resend` | `smtp`).
- `117 / 117` backend tests, `13 / 13` frontend tests, `20 / 20` production build routes, and `10 / 10` browser E2E steps passing (`0` console/HTTP errors).

### B. Ready for Production
- `vercel.json` + `apps/web/next.config.ts`
- `render.yaml` + `apps/api/Procfile` + `apps/api/requirements.txt`
- Reversible migration `b8d4f2e91c05` + fresh-DB `pgvector` extension creation + idempotent seed modules

### C. Requires Owner Account Authorization
- Reviewing and approving the Git commit + `git push origin main`
- Connecting GitHub to **Vercel** (setting Project Root Directory to `apps/web`)
- Connecting GitHub to **Render** (Web Service + Managed PostgreSQL)
- Entering production secret values in Render and Vercel dashboards

### D. Requires External Services or Payment
- Hosting plan selection (Free tier `$0/mo` with idle spin-down & 30-day Postgres expiry vs Starter `$13–$14/mo` always-on + persistent Postgres)
- Transactional email provider (`Resend` free tier `3,000 emails/mo` + custom sender domain, or SMTP) for live password-reset email delivery
- Private Cloudflare R2 / AWS S3 bucket + running ClamAV daemon **before** flipping `ENABLE_DOCUMENT_UPLOADS=true`

### E. Must Be Completed Before Public Launch (Dec 25)
1. Commit and push the verified release to GitHub.
2. Provision Render PostgreSQL + Render FastAPI Web Service + Vercel Next.js Project (`Root Directory = apps/web`).
3. Populate required environment variables (`ENVIRONMENT=production`, `ALLOW_DEV_MOCK_DEFAULT_USER=false`, `ENABLE_DOCUMENT_UPLOADS=false`, strong `JWT_SECRET_KEY` & `VAULT_SIGNING_SECRET`, exact `CORS_ORIGINS` & `FRONTEND_APP_URL`).
4. Run `alembic upgrade head` and seed scripts (plus reference catalog dump/seed chain on a brand-new DB — Section 6).
5. Configure `EMAIL_PROVIDER=resend` (or `smtp`) so password recovery emails deliver in production.
6. Execute the Final Production Smoke-Test Checklist (Section 8).

### F. Can Be Completed After Launch
- Verify official tuition, deadlines, and portal URLs for the `712` `NEEDS VERIFICATION` international institutions.
- Provision private R2/S3 + ClamAV, verify EICAR quarantine, and enable `ENABLE_DOCUMENT_UPLOADS=true`.
- Localize DB-authored requirement text, `/register` country labels, and remaining 7 secondary locales across full pages.

---

## 4. Exact Git Commands (Run Only After Your Approval)

```bash
cd <path-to-Global-University-Application-Platform>

# 1. Final pre-stage sanity check (confirm no .env or data/ files appear)
git status --short

# 2. Stage tracked modifications and the 16 verified new paths explicitly
git add \
  apps/api/Procfile \
  apps/api/requirements.txt \
  apps/api/alembic/versions/f957cf5e4815_initial_schema.py \
  apps/api/alembic/versions/b8d4f2e91c05_mvp_auth_password_fields.py \
  apps/api/app \
  apps/api/tests \
  apps/web/next.config.ts \
  apps/web/src \
  docs/LAUNCH_READINESS_DEC25_2026.md \
  render.yaml \
  vercel.json

# 3. Inspect staged file list before committing
git diff --cached --stat

# 4. Commit and push to main
git commit -m "feat(release): Dec 25 MVP auth, 45-country catalog, FR/HT localization, and prod hardening"
git push origin main
```

---

## 5. Exact Render & Vercel Setup Steps + Required Environment Variable Names

### Backend (`apps/api` on Render)
1. In Render Dashboard -> **New +** -> **Blueprint** (select repo to use `render.yaml`) **OR** create **PostgreSQL** (`uniglobe-db`, PostgreSQL 16) + **Web Service** (`uniglobe-api`, Root Directory: `apps/api`, Runtime: `Python 3`, Build Command: `pip install -r requirements.txt`, Start Command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, Health Check Path: `/api/v1/health`).
2. On Render **Starter** Web plan (`$7/mo`), `preDeployCommand` runs automatically. On **Free** Web plan (`$0/mo`), run the migration & seed commands manually once via Render Shell (Section 6).
3. Set these **Backend Environment Variable Names** in Render Dashboard:
   - Required core: `ENVIRONMENT` (`production`), `DATABASE_URL`, `AUTH_PROVIDER` (`local_jwt`), `ALLOW_DEV_MOCK_DEFAULT_USER` (`false`), `JWT_SECRET_KEY` (`>= 32` random chars), `VAULT_SIGNING_SECRET` (`>= 32` random chars), `CORS_ORIGINS` (exact Vercel origin, e.g. `https://uniglobe.vercel.app`), `FRONTEND_APP_URL` (same Vercel URL), `ENABLE_DOCUMENT_UPLOADS` (`false`), `SCANNER_BACKEND` (`clamav`).
   - Recommended / tuning: `JWT_ISSUER` (`uniglobe-auth`), `JWT_EXPIRE_MINUTES` (`1440`), `RATE_LIMIT_AUTH_PER_MIN` (`30`), `RATE_LIMIT_GENERAL_PER_MIN` (`240`), `LOG_LEVEL` (`INFO`), `ENABLE_AUTOMATED_EXPIRY_SWEEPS` (`false`), `ALLOW_EXTERNAL_AI_DOCUMENT_EGRESS` (`false`).
   - Password-reset email (`EMAIL_PROVIDER` = `resend` or `smtp`): `EMAIL_FROM`, `RESEND_API_KEY` *(or `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_USE_TLS`)*.
   - Later when enabling document uploads: `STORAGE_PROVIDER` (`cloudflare_r2` or `s3`), `STORAGE_BUCKET_NAME`, `STORAGE_ENDPOINT`, `STORAGE_REGION`, `STORAGE_ACCESS_KEY_ID`, `STORAGE_SECRET_ACCESS_KEY`, `CLAMAV_HOST`, `CLAMAV_PORT`.

### Frontend (`apps/web` on Vercel)
1. In Vercel Dashboard -> **Add New... -> Project** -> Import GitHub repository.
2. Set **Root Directory** to **`apps/web`** (Framework Preset: **Next.js**; Vercel automatically detects the workspace root `pnpm-lock.yaml` and `pnpm@12.23.0`).
3. Set these **Frontend Environment Variable Names** in Vercel Project Settings:
   - `NEXT_PUBLIC_API_URL` (`https://<your-render-service>.onrender.com/api/v1`)
   - `INTERNAL_API_URL` (`https://<your-render-service>.onrender.com/api/v1`)
   - `NEXT_PUBLIC_APP_URL` (`https://<your-vercel-domain>.vercel.app`)
   - `NEXT_PUBLIC_AUTH_MODE` (`local_jwt`)
4. Deploy Vercel, then copy the live `https://<your-vercel-domain>.vercel.app` URL into Render's `CORS_ORIGINS` and `FRONTEND_APP_URL` and trigger a Render restart/redeploy.

---

## 6. Database Setup, Migration & Seed Instructions

### Option A — Fresh Managed PostgreSQL Bootstrap (Via Render Pre-Deploy / Shell)
`f957cf5e4815_initial_schema.py` now automatically runs `CREATE EXTENSION IF NOT EXISTS vector;` (and `5f3c21a2d902` enables `pg_trgm` and `unaccent`). Run inside `apps/api`:

```bash
# 1. Schema migrations to head (b8d4f2e91c05)
alembic upgrade head

# 2. Countries + International MVP & User-Supplied Institutions + Priority-8 ROR Enrichment
python -m app.ingestion.global_mvp_seed
python -m app.ingestion.user_catalog_seed
python -m app.ingestion.priority8_enrichment_seed

# 3. Verified Requirements, Articulation, Official Routing, Scholarships (69), and RAG Chunks
python -m app.ingestion.cli seed-requirements
python -m app.ingestion.cli seed-articulation
python -m app.ingestion.routing_seed
python -m app.ingestion.phase4_seed
python -m app.ingestion.phase4_batch1_seed
python -m app.ingestion.phase4_batch2_seed
python -m app.ingestion.phase4_batch3_seed
python -m app.ingestion.phase4_batch4_seed
python -m app.ingestion.phase4_catalog_audit_remediation
python -m app.ingestion.rag_indexer

# (Optional) Full 6,644 US IPEDS + Scorecard catalog ingestion (or restore reference tables from local DB):
# python -m app.ingestion.cli ingest-ipeds
# python -m app.ingestion.cli ingest-scorecard
```

### Option B — Fast Reference Catalog Transfer from Local DB (Zero Synthetic Test Users)
To transfer all `7,411` institutions, scholarships, routes, requirements, and RAG embeddings in ~30 seconds **without** copying any local synthetic test users/profiles:
```bash
# 1. Run `alembic upgrade head` on Render PostgreSQL first, then dump/restore reference tables only:
pg_dump --data-only --no-owner --no-privileges \
  --exclude-table-data='users' \
  --exclude-table-data='student_*' \
  --exclude-table-data='enrollment_records' \
  --exclude-table-data='courses' \
  --exclude-table-data='applications' \
  --exclude-table-data='application_status_history' \
  --exclude-table-data='application_submission_evidence*' \
  --exclude-table-data='documents' \
  --exclude-table-data='document_*' \
  --exclude-table-data='counselor_*' \
  --exclude-table-data='alembic_version' \
  "$LOCAL_DATABASE_URL" > /tmp/uniglobe_reference_catalog.sql

psql "$RENDER_EXTERNAL_DATABASE_URL" -f /tmp/uniglobe_reference_catalog.sql
rm -f /tmp/uniglobe_reference_catalog.sql
```

### Migration Rollback Procedure
- Snapshot Render PostgreSQL before future schema changes.
- To roll back `b8d4f2e91c05`: `alembic downgrade a3c7e9f1b420` (drops `password_hash`, `role`, `password_reset_token_hash`, `password_reset_expires_at`).

---

## 7. Estimated Monthly Infrastructure Costs

| Component | Zero-Cost Evaluation Tier | Recommended Public Launch Tier (Dec 25) | Notes |
|---|---:|---:|---|
| **Vercel Frontend (`apps/web`)** | **$0 / mo** (Hobby) | **$0 / mo** (Hobby) or **$20 / mo** (Pro) | Hobby is $0 for non-commercial MVP; Pro required for commercial/team usage. |
| **Render FastAPI (`uniglobe-api`)** | **$0 / mo** (Free) | **$7 / mo** (Starter, 512 MB RAM, always-on) | Free tier spins down after 15 min idle (~30–50s cold start) and skips `preDeployCommand`. |
| **Render PostgreSQL (`pgvector`)** | **$0 / mo** (Free, 30-day limit) | **$6 / mo** (`basic-256mb`, persistent + backups) | **Warning:** Render Free Postgres is deleted after 30 days; use `$6/mo` Basic-256MB (or `$7/mo` Starter) for real student accounts. |
| **Transactional Email (Resend)** | **$0 / mo** (3,000 emails/mo) | **$0 / mo** (Free tier) + ~$1/mo domain DNS | Custom domain (~$10–$12/yr) needed to send password-reset emails to arbitrary addresses. |
| **Document Vault (Deferred Phase)** | **$0 / mo** (`ENABLE_DOCUMENT_UPLOADS=false`) | **+$5–$10 / mo** when enabled later | Cloudflare R2 free tier (`10 GB` storage `$0/mo`) + ~`$5–$7/mo` small container/VM for ClamAV (~2–3 GB RAM). |
| **Total Monthly Cost** | **$0 / mo** *(30-day DB expiry & cold starts)* | **$13 / mo** *(always-on API + persistent DB, Hobby Vercel)* | **$33 / mo** if using Vercel Pro; **~$20–$40 / mo** once live ClamAV + R2 uploads are enabled. |

---

## 8. Final Production Smoke-Test Checklist (Post-Deploy)

- [ ] **1. Health & Security Headers:** `curl -i https://<render-api>/api/v1/health` returns `200 OK`, `{"status":"healthy","database":"connected","auth_provider":"local_jwt"}`, and includes `X-Content-Type-Options: nosniff` and `X-Frame-Options: DENY`.
- [ ] **2. Mock Auth Blocked:** `curl -i -H "Authorization: Bearer dev_token" https://<render-api>/api/v1/profile` returns `401 Unauthorized` (and unauthenticated `GET /api/v1/profile` returns `401`).
- [ ] **3. Upload Gate Closed:** Authenticated `POST /api/v1/documents/upload` returns `503 Service Unavailable` while `ENABLE_DOCUMENT_UPLOADS=false`.
- [ ] **4. CORS Enforcement:** Browser requests from `https://<vercel-domain>` succeed with `0` CORS console errors; requests from unapproved origins receive no `Access-Control-Allow-Origin` header.
- [ ] **5. Registration, Logout & Login (`fr-FR` & `ht-HT`):** Register a test Haitian student (`HT`, `fr-FR`) on `https://<vercel-domain>/register`, sign out, and sign back in on `/login`.
- [ ] **6. Password Recovery Privacy:** Submit `/forgot-password`; confirm HTTP `200` response contains `"dev_reset_token": null` and (if `EMAIL_PROVIDER` is configured) reset email arrives without token exposure in server logs.
- [ ] **7. Haitian Profile & Isolation:** Save a `0–20` Haitian Baccalauréat enrollment on `/profile` (`Déclaré par l'étudiant`); register a second test account and confirm Account B sees `0` applications and cannot access Account A's profile or application IDs.
- [ ] **8. Catalog & Detail Honesty:** Open `/universities`, confirm total institutions (`7,411` if full catalog loaded; `712+` international if international-only seeds run), confirm `EURECOM` displays `À VÉRIFIER` + `https://www.eurecom.fr`, and confirm `McGill University` displays `VÉRIFIÉ` + `https://www.mcgill.ca/applying/`.
- [ ] **9. Honest Application Lifecycle:** Create an application workspace, verify the 12-status stepper in `fr-FR` and `ht-HT`, confirm clicking the external portal link records `redirected_to_external_portal` (never auto-submitted), and confirm `POST /api/v1/applications/{id}/status` with `{"status":"submission_confirmed"}` returns `403 Forbidden`.
