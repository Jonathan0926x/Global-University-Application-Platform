import json
import os
import secrets
from typing import Any, Optional
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


_EPHEMERAL_DEV_VAULT_SECRET = secrets.token_urlsafe(32)
_EPHEMERAL_DEV_JWT_SECRET = secrets.token_urlsafe(48)


class Settings(BaseSettings):
    PROJECT_NAME: str = "Global University Application Platform API"
    VERSION: str = "0.1.0"
    API_V1_STR: str = "/api/v1"

    # Environment: development | test | staging | production
    ENVIRONMENT: str = os.getenv("ENVIRONMENT", "development")

    # Database
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        "postgresql://jonathangermain@localhost:5432/uniglobe",
    )

    # Auth configuration ("clerk", "local_jwt", or dev-only "mock")
    AUTH_PROVIDER: str = os.getenv("AUTH_PROVIDER", "mock")
    ALLOW_DEV_MOCK_DEFAULT_USER: bool = (
        os.getenv("ALLOW_DEV_MOCK_DEFAULT_USER", "true").lower() in ("1", "true", "yes")
    )
    JWT_SECRET_KEY: Optional[str] = os.getenv("JWT_SECRET_KEY", None)
    JWT_ISSUER: str = os.getenv("JWT_ISSUER", "uniglobe-auth")
    JWT_EXPIRE_MINUTES: int = int(os.getenv("JWT_EXPIRE_MINUTES", "1440"))
    FRONTEND_APP_URL: str = os.getenv("FRONTEND_APP_URL", "http://localhost:3000")
    RATE_LIMIT_AUTH_PER_MIN: int = int(os.getenv("RATE_LIMIT_AUTH_PER_MIN", "30"))
    RATE_LIMIT_GENERAL_PER_MIN: int = int(os.getenv("RATE_LIMIT_GENERAL_PER_MIN", "240"))
    CLERK_SECRET_KEY: Optional[str] = os.getenv("CLERK_SECRET_KEY", None)
    CLERK_PUBLISHABLE_KEY: Optional[str] = os.getenv("CLERK_PUBLISHABLE_KEY", None)
    CLERK_ISSUER: Optional[str] = os.getenv("CLERK_ISSUER", None)
    CLERK_JWKS_URL: Optional[str] = os.getenv("CLERK_JWKS_URL", None)
    CLERK_AUDIENCE: Optional[str] = os.getenv("CLERK_AUDIENCE", None)
    CLERK_ACCEPTED_ALGORITHMS: str = os.getenv("CLERK_ACCEPTED_ALGORITHMS", "RS256")
    CLERK_JWKS_CACHE_TTL_SECONDS: int = int(os.getenv("CLERK_JWKS_CACHE_TTL_SECONDS", "3600"))
    CLERK_CLOCK_SKEW_SECONDS: int = int(os.getenv("CLERK_CLOCK_SKEW_SECONDS", "30"))
    CLERK_MAX_IAT_AGE_SECONDS: int = int(os.getenv("CLERK_MAX_IAT_AGE_SECONDS", "86400"))

    # CORS (accepts JSON array or comma-separated origins in env vars)
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, v: Any) -> list[str]:
        if isinstance(v, list):
            return [str(o).strip() for o in v if str(o).strip()]
        if isinstance(v, str):
            raw = v.strip()
            if not raw:
                return []
            if raw.startswith("["):
                parsed = json.loads(raw)
                return [str(o).strip() for o in parsed if str(o).strip()]
            return [o.strip() for o in raw.split(",") if o.strip()]
        return ["http://localhost:3000", "http://127.0.0.1:3000"]

    # Transactional Email (Password Recovery)
    EMAIL_PROVIDER: str = os.getenv("EMAIL_PROVIDER", "none")  # none | resend | smtp
    EMAIL_FROM: Optional[str] = os.getenv("EMAIL_FROM", None)
    RESEND_API_KEY: Optional[str] = os.getenv("RESEND_API_KEY", None)
    SMTP_HOST: Optional[str] = os.getenv("SMTP_HOST", None)
    SMTP_PORT: int = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USERNAME: Optional[str] = os.getenv("SMTP_USERNAME", None)
    SMTP_PASSWORD: Optional[str] = os.getenv("SMTP_PASSWORD", None)
    SMTP_USE_TLS: bool = os.getenv("SMTP_USE_TLS", "true").lower() in ("1", "true", "yes")

    # Document Vault & Malware Scanning
    ENABLE_DOCUMENT_UPLOADS: bool = (
        os.getenv("ENABLE_DOCUMENT_UPLOADS", "true").lower() in ("1", "true", "yes")
    )
    STORAGE_PROVIDER: str = os.getenv("STORAGE_PROVIDER", "local")  # local | s3 | cloudflare_r2
    STORAGE_BUCKET_NAME: Optional[str] = os.getenv("STORAGE_BUCKET_NAME", None)
    STORAGE_ENDPOINT: Optional[str] = os.getenv("STORAGE_ENDPOINT", None)
    STORAGE_REGION: str = os.getenv("STORAGE_REGION", "auto")
    STORAGE_ACCESS_KEY_ID: Optional[str] = os.getenv("STORAGE_ACCESS_KEY_ID", None)
    STORAGE_SECRET_ACCESS_KEY: Optional[str] = os.getenv("STORAGE_SECRET_ACCESS_KEY", None)
    STORAGE_KMS_KEY_ID: Optional[str] = os.getenv("STORAGE_KMS_KEY_ID", None)
    VAULT_SIGNING_SECRET: str = os.getenv("VAULT_SIGNING_SECRET", _EPHEMERAL_DEV_VAULT_SECRET)
    VAULT_PRESIGNED_TTL_SECONDS: int = int(os.getenv("VAULT_PRESIGNED_TTL_SECONDS", "300"))
    VAULT_MAX_UPLOAD_SIZE_BYTES: int = int(os.getenv("VAULT_MAX_UPLOAD_SIZE_BYTES", str(25 * 1024 * 1024)))
    VAULT_ENCRYPTION_KEY: Optional[str] = os.getenv("VAULT_ENCRYPTION_KEY", None)

    SCANNER_BACKEND: str = os.getenv("SCANNER_BACKEND", "heuristic")  # heuristic | clamav
    CLAMAV_HOST: str = os.getenv("CLAMAV_HOST", "127.0.0.1")
    CLAMAV_PORT: int = int(os.getenv("CLAMAV_PORT", "3310"))
    CLAMAV_TIMEOUT_SECONDS: int = int(os.getenv("CLAMAV_TIMEOUT_SECONDS", "10"))
    DOCUMENT_ASYNC_SCAN: bool = os.getenv("DOCUMENT_ASYNC_SCAN", "false").lower() in ("1", "true", "yes")
    ALLOW_EXTERNAL_AI_DOCUMENT_EGRESS: bool = (
        os.getenv("ALLOW_EXTERNAL_AI_DOCUMENT_EGRESS", "false").lower() in ("1", "true", "yes")
    )

    # Automated Route Governance Scheduler
    ENABLE_AUTOMATED_EXPIRY_SWEEPS: bool = (
        os.getenv("ENABLE_AUTOMATED_EXPIRY_SWEEPS", "true").lower() in ("1", "true", "yes")
    )
    ROUTE_EXPIRY_SWEEP_INTERVAL_SECONDS: int = int(
        os.getenv("ROUTE_EXPIRY_SWEEP_INTERVAL_SECONDS", "3600")
    )

    model_config = SettingsConfigDict(env_file=".env", case_sensitive=True)


settings = Settings()
