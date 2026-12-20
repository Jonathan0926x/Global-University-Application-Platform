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


@asynccontextmanager
async def lifespan(app: FastAPI):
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


# Set up CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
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
