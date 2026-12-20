"""
Transactional Email Service Abstraction (Password Recovery Readiness).

Supports:
- EMAIL_PROVIDER="none"   : safe no-op (logs delivery_skipped, never logs tokens or secrets).
- EMAIL_PROVIDER="resend" : sends HTTPS request to Resend API using RESEND_API_KEY + EMAIL_FROM.
- EMAIL_PROVIDER="smtp"   : sends email via SMTP with STARTTLS using SMTP_* env vars.

Never logs raw reset tokens, API keys, SMTP passwords, or full reset URLs.
"""

from email.message import EmailMessage
import logging
import smtplib
import ssl
from typing import Optional
from urllib.parse import quote

import httpx

from app.config import settings
from app.core.security_logging import log_security_event

logger = logging.getLogger("uniglobe.email")


def _reset_email_copy(language: str, reset_url: str) -> tuple[str, str]:
    lang = (language or "fr-FR").lower()
    if lang.startswith("ht"):
        return (
            "UniGlobe — Reyinisyalize modpas ou",
            (
                "Ou te mande pou reyinisyalize modpas kont UniGlobe ou a.\n\n"
                f"Louvri lyen sa a (valab pou 30 minit):\n{reset_url}\n\n"
                "Si ou pa t fè demann sa a, ou ka inyore imèl sa a san pwoblèm."
            ),
        )
    if lang.startswith("en"):
        return (
            "UniGlobe — Reset your password",
            (
                "You requested a password reset for your UniGlobe account.\n\n"
                f"Open this link within 30 minutes to choose a new password:\n{reset_url}\n\n"
                "If you did not request this, you can safely ignore this email."
            ),
        )
    return (
        "UniGlobe — Réinitialisez votre mot de passe",
        (
            "Vous avez demandé la réinitialisation du mot de passe de votre compte UniGlobe.\n\n"
            f"Ouvrez ce lien (valable 30 minutes) pour choisir un nouveau mot de passe :\n{reset_url}\n\n"
            "Si vous n'êtes pas à l'origine de cette demande, ignorez simplement cet e-mail."
        ),
    )


def send_password_reset_email(
    *,
    to_email: str,
    raw_token: str,
    preferred_language: str = "fr-FR",
    actor_user_id: Optional[str] = None,
) -> bool:
    """
    Dispatch a password-reset email using the configured transactional email provider.
    Returns True if accepted by the provider, False if disabled/unconfigured or failed.
    """
    provider = (settings.EMAIL_PROVIDER or "none").strip().lower()
    from_addr = (settings.EMAIL_FROM or "").strip()
    base_url = (settings.FRONTEND_APP_URL or "http://localhost:3000").rstrip("/")
    reset_url = f"{base_url}/reset-password?token={quote(raw_token, safe='')}"
    subject, body = _reset_email_copy(preferred_language, reset_url)

    if provider in ("", "none", "disabled"):
        log_security_event(
            "email_password_reset",
            "skipped_unconfigured",
            actor_user_id=actor_user_id,
            details={"provider": "none"},
        )
        return False

    if not from_addr:
        logger.error("EMAIL_FROM is required when EMAIL_PROVIDER='%s'", provider)
        return False

    if provider == "resend":
        api_key = (settings.RESEND_API_KEY or "").strip()
        if not api_key:
            logger.error("RESEND_API_KEY missing while EMAIL_PROVIDER='resend'")
            return False
        try:
            with httpx.Client(timeout=8.0, follow_redirects=False, trust_env=False) as client:
                resp = client.post(
                    "https://api.resend.com/emails",
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "from": from_addr,
                        "to": [to_email],
                        "subject": subject,
                        "text": body,
                    },
                )
            ok = 200 <= resp.status_code < 300
            log_security_event(
                "email_password_reset",
                "sent" if ok else "failed",
                actor_user_id=actor_user_id,
                details={"provider": "resend", "http_status": resp.status_code},
            )
            return ok
        except Exception as exc:
            logger.error("Resend email delivery failed: %s", exc.__class__.__name__)
            return False

    if provider == "smtp":
        host = (settings.SMTP_HOST or "").strip()
        if not host:
            logger.error("SMTP_HOST missing while EMAIL_PROVIDER='smtp'")
            return False
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = from_addr
        msg["To"] = to_email
        msg.set_content(body)
        try:
            context = ssl.create_default_context()
            with smtplib.SMTP(host, int(settings.SMTP_PORT), timeout=8) as server:
                if settings.SMTP_USE_TLS:
                    server.starttls(context=context)
                if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
                    server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
                server.send_message(msg)
            log_security_event(
                "email_password_reset",
                "sent",
                actor_user_id=actor_user_id,
                details={"provider": "smtp"},
            )
            return True
        except Exception as exc:
            logger.error("SMTP email delivery failed: %s", exc.__class__.__name__)
            return False

    logger.error("Unsupported EMAIL_PROVIDER='%s'", provider)
    return False
