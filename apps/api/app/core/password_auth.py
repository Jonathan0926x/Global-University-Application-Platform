"""
Self-hosted Password Hashing & Signed JWT Utilities (Zero External Dependencies).

- Password hashing: PBKDF2-HMAC-SHA256 with 310,000 iterations + 16-byte random salt.
- Token signing: PyJWT HS256 using `settings.JWT_SECRET_KEY` (explicit secret >= 32 chars
  required in staging/production; ephemeral per-process dev key allowed only in dev/test).
- Reset tokens: 32-byte cryptographically random URL-safe tokens stored solely as SHA-256 hashes.
"""

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import os
import secrets
from typing import Any, Dict, Optional, Tuple

import jwt
from jwt.exceptions import InvalidTokenError

from app.config import _EPHEMERAL_DEV_JWT_SECRET, settings

_PBKDF2_ITERATIONS = 310_000
_LOCAL_JWT_TYP = "uniglobe_access"
_PRODUCTION_ENVS = {"production", "prod", "staging"}


def _get_jwt_secret() -> str:
    env = (settings.ENVIRONMENT or "development").strip().lower()
    configured = (settings.JWT_SECRET_KEY or "").strip()
    if configured:
        if env in _PRODUCTION_ENVS and len(configured) < 32:
            raise RuntimeError("JWT_SECRET_KEY must be at least 32 characters in staging/production.")
        return configured
    if env in _PRODUCTION_ENVS:
        raise RuntimeError("JWT_SECRET_KEY must be explicitly set in staging/production.")
    return _EPHEMERAL_DEV_JWT_SECRET


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${_PBKDF2_ITERATIONS}${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored_hash: Optional[str]) -> bool:
    if not password or not stored_hash:
        return False
    try:
        scheme, iter_str, salt_hex, hash_hex = stored_hash.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(hash_hex)
    except (ValueError, TypeError):
        return False
    derived = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(derived, expected)


def create_access_token(
    *,
    external_auth_id: str,
    email: str,
    role: str = "student",
    expires_minutes: Optional[int] = None,
) -> str:
    now = datetime.now(timezone.utc)
    ttl = int(expires_minutes if expires_minutes is not None else settings.JWT_EXPIRE_MINUTES)
    payload: Dict[str, Any] = {
        "sub": external_auth_id,
        "email": email,
        "role": role,
        "typ": _LOCAL_JWT_TYP,
        "iss": settings.JWT_ISSUER,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=max(5, ttl))).timestamp()),
    }
    return jwt.encode(payload, _get_jwt_secret(), algorithm="HS256")


def verify_access_token(token: str) -> Optional[Dict[str, Any]]:
    if not token or token.count(".") != 2:
        return None
    stripped = token.strip()
    if stripped.lower().startswith("bearer "):
        stripped = stripped[7:].strip()
    try:
        secret = _get_jwt_secret()
        payload = jwt.decode(
            stripped,
            secret,
            algorithms=["HS256"],
            issuer=settings.JWT_ISSUER,
            options={
                "require": ["sub", "exp", "iss", "iat"],
                "verify_signature": True,
                "verify_exp": True,
                "verify_iss": True,
                "verify_iat": True,
            },
        )
    except (InvalidTokenError, RuntimeError):
        return None
    if payload.get("typ") != _LOCAL_JWT_TYP:
        return None
    return payload


def generate_reset_token() -> Tuple[str, str]:
    """Returns `(raw_token_for_email, sha256_hash_for_db)`."""
    raw = secrets.token_urlsafe(32)
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    return raw, digest


def hash_reset_token(raw_token: str) -> str:
    return hashlib.sha256((raw_token or "").strip().encode("utf-8")).hexdigest()
