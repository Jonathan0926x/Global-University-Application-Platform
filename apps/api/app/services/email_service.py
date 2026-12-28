"""
Transactional Email Service Abstraction (Password Recovery & Recommender Invitations).

Supports:
- EMAIL_PROVIDER="none"   : fail-closed / unconfigured (never claims delivery; never logs tokens or secrets).
- EMAIL_PROVIDER="resend" : sends HTTPS request to Resend API using RESEND_API_KEY + EMAIL_FROM.
- EMAIL_PROVIDER="smtp"   : sends email via SMTP (with optional STARTTLS) using SMTP_* env vars.

Never logs raw reset/invitation tokens, API keys, SMTP passwords, or full token URLs.
"""

from datetime import datetime
from email.message import EmailMessage
import logging
import smtplib
import ssl
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote

import httpx

from app.config import settings
from app.core.security_logging import log_security_event

logger = logging.getLogger("uniglobe.email")


def inspect_email_provider_status() -> Dict[str, Any]:
    """
    Inspects transactional email configuration without exposing secret values.
    """
    provider = (settings.EMAIL_PROVIDER or "none").strip().lower()
    from_addr = (settings.EMAIL_FROM or "").strip()
    missing: List[str] = []

    if provider in ("", "none", "disabled"):
        missing.append("EMAIL_PROVIDER ('resend' or 'smtp')")
        if not from_addr:
            missing.append("EMAIL_FROM")
        return {
            "configured": False,
            "provider": "none",
            "missing_configuration": missing,
            "reason": (
                "Transactional email delivery is unavailable (EMAIL_PROVIDER='none'). "
                "Configure EMAIL_PROVIDER ('resend' or 'smtp'), EMAIL_FROM, and provider credentials "
                "before sending recommender invitation emails."
            ),
        }

    if not from_addr:
        missing.append("EMAIL_FROM")

    if provider == "resend":
        if not (settings.RESEND_API_KEY or "").strip():
            missing.append("RESEND_API_KEY")
    elif provider == "smtp":
        if not (settings.SMTP_HOST or "").strip():
            missing.append("SMTP_HOST")
    else:
        return {
            "configured": False,
            "provider": provider,
            "missing_configuration": [f"Unsupported EMAIL_PROVIDER='{provider}'"],
            "reason": f"Unsupported EMAIL_PROVIDER='{provider}'. Supported providers are 'resend' and 'smtp'.",
        }

    if missing:
        return {
            "configured": False,
            "provider": provider,
            "missing_configuration": missing,
            "reason": f"Email provider '{provider}' is missing required configuration: {', '.join(missing)}.",
        }

    return {
        "configured": True,
        "provider": provider,
        "missing_configuration": [],
        "reason": "ok",
    }


def _dispatch_transactional_email(
    *,
    event_name: str,
    to_email: str,
    subject: str,
    body: str,
    actor_user_id: Optional[str] = None,
) -> Tuple[bool, str, Optional[str]]:
    """
    Low-level email dispatch returning `(dispatched_ok, delivery_status, error_reason)`.
    `delivery_status` is one of: `'sent' | 'unconfigured' | 'delivery_failed'`.
    """
    diag = inspect_email_provider_status()
    provider = diag["provider"]
    if not diag["configured"]:
        log_security_event(
            event_name,
            "skipped_unconfigured",
            actor_user_id=actor_user_id,
            details={"provider": provider, "missing": diag["missing_configuration"]},
        )
        return False, "unconfigured", str(diag["reason"])

    from_addr = (settings.EMAIL_FROM or "").strip()

    if provider == "resend":
        api_key = (settings.RESEND_API_KEY or "").strip()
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
                event_name,
                "sent" if ok else "failed",
                actor_user_id=actor_user_id,
                details={"provider": "resend", "http_status": resp.status_code},
            )
            if ok:
                return True, "sent", None
            return False, "delivery_failed", f"Email provider Resend returned HTTP {resp.status_code}."
        except Exception as exc:
            logger.error("Resend email delivery failed: %s", exc.__class__.__name__)
            log_security_event(
                event_name,
                "failed",
                actor_user_id=actor_user_id,
                details={"provider": "resend", "error": exc.__class__.__name__},
            )
            return False, "delivery_failed", f"Email provider Resend connection failed ({exc.__class__.__name__})."

    if provider == "smtp":
        host = (settings.SMTP_HOST or "").strip()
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
                event_name,
                "sent",
                actor_user_id=actor_user_id,
                details={"provider": "smtp"},
            )
            return True, "sent", None
        except Exception as exc:
            logger.error("SMTP email delivery failed: %s", exc.__class__.__name__)
            log_security_event(
                event_name,
                "failed",
                actor_user_id=actor_user_id,
                details={"provider": "smtp", "error": exc.__class__.__name__},
            )
            return False, "delivery_failed", f"SMTP email delivery failed ({exc.__class__.__name__})."

    return False, "unconfigured", f"Unsupported EMAIL_PROVIDER='{provider}'."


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
    base_url = (settings.FRONTEND_APP_URL or "http://localhost:3000").rstrip("/")
    reset_url = f"{base_url}/reset-password?token={quote(raw_token, safe='')}"
    subject, body = _reset_email_copy(preferred_language, reset_url)
    ok, _, _ = _dispatch_transactional_email(
        event_name="email_password_reset",
        to_email=to_email,
        subject=subject,
        body=body,
        actor_user_id=actor_user_id,
    )
    return ok


def _recommender_invite_email_copy(
    *,
    language: str,
    student_name: str,
    recommender_name: str,
    purpose_description: str,
    portal_url: str,
    expires_at_iso: str,
    custom_note: Optional[str],
) -> tuple[str, str]:
    lang = (language or "en-US").lower()
    note_block = f"\nNote from {student_name}:\n\"{custom_note.strip()}\"\n" if (custom_note and custom_note.strip()) else ""
    if lang.startswith("ht"):
        return (
            f"UniGlobe — Demann Lèt Rekòmandasyon pou {student_name}",
            (
                f"Bonjou {recommender_name},\n\n"
                f"{student_name} envite ou soumèt yon lèt rekòmandasyon ofisyèl sou UniGlobe.\n"
                f"Objektif demann lan: {purpose_description}\n"
                f"{note_block}\n"
                "Enstriksyon:\n"
                "1. Louvri lyen sekirize pèsonèl sa a (ou pa bezwen kreye yon kont etidyan):\n"
                f"   {portal_url}\n"
                "2. Konfime idantite ou ak relasyon akademik ou ak etidyan an.\n"
                "3. Ekri rekòmandasyon ou dirèkteman oswa telechaje yon lèt PDF ofisyèl, epi soumèt li.\n\n"
                f"Dat ekspirasyon lyen sa a: {expires_at_iso}\n"
            ),
        )
    if lang.startswith("fr"):
        return (
            f"UniGlobe — Demande de lettre de recommandation pour {student_name}",
            (
                f"Bonjour {recommender_name},\n\n"
                f"{student_name} vous invite à soumettre une lettre de recommandation officielle via UniGlobe.\n"
                f"Objet de la demande : {purpose_description}\n"
                f"{note_block}\n"
                "Instructions :\n"
                "1. Ouvrez ce lien sécurisé à usage dédié (aucun mot de passe étudiant requis) :\n"
                f"   {portal_url}\n"
                "2. Vérifiez votre identité et confirmez votre relation avec l'étudiant(e).\n"
                "3. Rédigez votre évaluation ou téléversez une lettre PDF officielle, puis validez l'envoi.\n\n"
                f"Date d'expiration du lien : {expires_at_iso}\n"
            ),
        )
    return (
        f"UniGlobe — Recommendation Request for {student_name}",
        (
            f"Dear {recommender_name},\n\n"
            f"{student_name} has requested an official letter of recommendation from you through UniGlobe.\n"
            f"Purpose of request: {purpose_description}\n"
            f"{note_block}\n"
            "Instructions for completing your recommendation:\n"
            "1. Open your secure, scoped Recommender Portal link below (no student account required):\n"
            f"   {portal_url}\n"
            "2. Confirm your identity and relationship with the student.\n"
            "3. Complete the structured written recommendation or upload a signed PDF/DOCX letter, then submit.\n\n"
            f"Invitation link expiration date: {expires_at_iso}\n"
        ),
    )


def send_recommender_invitation_email(
    *,
    to_email: str,
    raw_token: str,
    student_name: str,
    recommender_name: str,
    purpose_description: str,
    expires_at: datetime,
    preferred_language: str = "en-US",
    custom_note: Optional[str] = None,
    actor_user_id: Optional[str] = None,
) -> Tuple[bool, str, Optional[str]]:
    """
    Sends a localized recommender invitation email via the configured provider.
    Returns `(dispatched_ok, delivery_status, error_reason)`.
    NEVER claims an invitation was sent when `EMAIL_PROVIDER` is unconfigured or delivery fails.
    """
    base_url = (settings.FRONTEND_APP_URL or "http://127.0.0.1:3000").rstrip("/")
    portal_url = f"{base_url}/recommend/{quote(raw_token, safe='')}"
    expires_iso = expires_at.strftime("%Y-%m-%d %H:%M UTC")
    subject, body = _recommender_invite_email_copy(
        language=preferred_language,
        student_name=student_name,
        recommender_name=recommender_name,
        purpose_description=purpose_description,
        portal_url=portal_url,
        expires_at_iso=expires_iso,
        custom_note=custom_note,
    )
    return _dispatch_transactional_email(
        event_name="email_recommender_invitation",
        to_email=to_email,
        subject=subject,
        body=body,
        actor_user_id=actor_user_id,
    )
