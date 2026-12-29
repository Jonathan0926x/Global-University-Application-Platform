import asyncio
from collections import defaultdict, deque
from contextlib import asynccontextmanager
import logging
import os
import time
from typing import Deque, Dict

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.applications import seed_sample_institutions_if_empty
from app.api.v1.router import api_router
from app.config import settings
from app.database import SessionLocal
from app.services.routing_health import automated_expiry_sweep_loop

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("uniglobe.api")


_RATE_LIMIT_BUCKETS: Dict[str, Deque[float]] = defaultdict(deque)

# Expected current Alembic head revision. If the database is already at this revision
# (e.g. migrated by Render preDeployCommand), lifespan skips importing Alembic's
# autogenerate plugin stack on routine restarts/cold starts while still running
# `alembic upgrade head` automatically whenever the DB revision differs or is missing.
EXPECTED_ALEMBIC_HEAD = "f7c2d8a19b64"


@asynccontextmanager
async def lifespan(app: FastAPI):
    env = (settings.ENVIRONMENT or "development").strip().lower()
    inst_count = 0
    if env not in ("test", "testing"):
        try:
            from sqlalchemy import func, text
            from app.models.institution import Institution
            from app.models.workspace import ApplicationQuestionPrompt

            db_boot = SessionLocal()
            current_rev = None
            try:
                try:
                    current_rev = db_boot.execute(
                        text("SELECT version_num FROM alembic_version LIMIT 1")
                    ).scalar()
                except Exception:
                    db_boot.rollback()
                    current_rev = None
            finally:
                db_boot.close()

            if current_rev != EXPECTED_ALEMBIC_HEAD:
                from alembic import command as alembic_command
                from alembic.config import Config as AlembicConfig

                logger.info(
                    "Applying Alembic migrations on startup (current=%s, target=%s)...",
                    current_rev,
                    EXPECTED_ALEMBIC_HEAD,
                )
                api_root = os.path.realpath(os.path.join(os.path.dirname(__file__), ".."))
                alembic_cfg = AlembicConfig(os.path.join(api_root, "alembic.ini"))
                alembic_cfg.set_main_option("script_location", os.path.join(api_root, "alembic"))
                alembic_command.upgrade(alembic_cfg, "head")

            db_boot = SessionLocal()
            try:
                from app.models.requirements import RequirementSource

                inst_count = (
                    db_boot.query(func.count(Institution.id))
                    .filter(Institution.is_published == True)
                    .scalar()
                    or 0
                )
                prompt_count = db_boot.query(func.count(ApplicationQuestionPrompt.id)).scalar() or 0
                req_source_count = db_boot.query(func.count(RequirementSource.id)).scalar() or 0
                if inst_count < 7400 or prompt_count == 0:
                    from app.ingestion.production_catalog_bootstrap import bootstrap_production_catalog

                    logger.info(
                        "Running idempotent production catalog bootstrap (current published=%d)...",
                        inst_count,
                    )
                    stats = bootstrap_production_catalog(db_boot)
                    inst_count = int(stats.get("published_institutions") or inst_count)
                    logger.info("Production catalog bootstrap complete: %s", stats)
                elif req_source_count == 0:
                    from app.ingestion.requirements_seed import seed_verified_requirements

                    logger.info("Running idempotent Milestone 3 verified requirements seed...")
                    seed_verified_requirements(db_boot)
            finally:
                db_boot.close()
        except Exception as exc:
            logger.exception("Production startup migration/catalog check warning: %s", exc)

    if inst_count == 0:
        db = SessionLocal()
        try:
            seed_sample_institutions_if_empty(db)
        finally:
            db.close()

    sweep_task = None
    if settings.ENABLE_AUTOMATED_EXPIRY_SWEEPS:
        sweep_task = asyncio.create_task(
            automated_expiry_sweep_loop(settings.ROUTE_EXPIRY_SWEEP_INTERVAL_SECONDS, SessionLocal)
        )
    try:
        yield
    finally:
        if sweep_task is not None:
            sweep_task.cancel()
            try:
                await sweep_task
            except asyncio.CancelledError:
                pass


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Backend API for Global University Application & Admissions Intelligence Platform",
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    lifespan=lifespan,
)


@app.middleware("http")
async def security_headers_and_rate_limit(request: Request, call_next):
    env = (settings.ENVIRONMENT or "development").strip().lower()
    path = request.url.path or ""

    # Sliding-window per-IP rate limiting (bypassed only for in-process Starlette TestClient / test env)
    forwarded = request.headers.get("x-forwarded-for", "")
    client_ip = (forwarded.split(",")[0].strip() if forwarded else None) or (
        request.client.host if request.client else "unknown"
    )
    if env not in ("test", "testing") and client_ip != "testclient" and not path.endswith("/health"):
        is_auth_path = path.startswith(f"{settings.API_V1_STR}/auth/")
        limit = settings.RATE_LIMIT_AUTH_PER_MIN if is_auth_path else settings.RATE_LIMIT_GENERAL_PER_MIN
        bucket_key = f"{'auth' if is_auth_path else 'gen'}:{client_ip}"
        now = time.monotonic()
        dq = _RATE_LIMIT_BUCKETS[bucket_key]
        while dq and now - dq[0] > 60.0:
            dq.popleft()
        if len(dq) >= max(5, limit):
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many requests. Please wait a moment and try again."},
                headers={"Retry-After": "60"},
            )
        dq.append(now)

    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    return response


# Set up CORS (explicit configured origins + official UniGlobe Vercel deployment aliases)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_origin_regex=r"^https://(global-university-application-platf(orm)?|uniglobe)(-[a-z0-9-]+)?\.vercel\.app$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API v1 router
app.include_router(api_router, prefix=settings.API_V1_STR)


@app.get("/")
def root():
    return {
        "platform": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "docs_url": "/docs",
        "api_v1": settings.API_V1_STR,
    }
