import logging

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db

logger = logging.getLogger("uniglobe.health")
router = APIRouter()


@router.get("/health", tags=["System"])
def health_check(db: Session = Depends(get_db)):
    # Verify DB connectivity without leaking internal error strings in staging/production
    env = (settings.ENVIRONMENT or "development").strip().lower()
    db_status = "connected"
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        logger.error("Health check DB failure: %s", exc.__class__.__name__)
        db_status = f"error: {exc.__class__.__name__}" if env in ("development", "test", "testing") else "error"

    return {
        "status": "healthy" if db_status == "connected" else "degraded",
        "service": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "database": db_status,
        "auth_provider": settings.AUTH_PROVIDER,
    }
