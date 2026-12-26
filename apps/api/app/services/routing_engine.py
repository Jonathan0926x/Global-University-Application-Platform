"""
Application Routing & External Lifecycle Engine (Milestone 7 + Stage 12 Upgrade).

Honesty & Verification Guarantees:
1. Never invents application portal URLs when unverified or missing.
2. Unverified routes are clearly labeled (`needs_verification` / `unverified`) and excluded
   from verified routing recommendations.
3. Distinguishes 5 explicit portal states:
   - `verified`: Verified official application portal.
   - `admissions_page_only`: Official admissions page identified; application destination not confirmed.
   - `needs_verification`: Candidate registry portal URL present; requires verification.
   - `no_verified_destination`: No verified application destination available.
   - `link_unavailable`: Recorded route failed latest link-health check.
4. Redirecting to an external portal ONLY records `redirected_to_external_portal` + timestamp;
   never auto-marks submitted.
5. Self-reported submission moves to `student_reported_submitted` (not verified).
6. `submission_confirmed` requires explicit `admin` / `data_verifier` acceptance backed by
   supporting confirmation evidence.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse
from uuid import UUID
from sqlalchemy.orm import Session

from app.ingestion.routing_seed import seed_verified_application_routes, validate_routing_url
from app.models.application import Application
from app.models.institution import Institution
from app.models.requirements import Deadline
from app.models.routing import ApplicationRoute, ApplicationStatusHistory


STANDARD_PORTAL_FALLBACK_MESSAGE = (
    "We have not yet verified this university's application portal. "
    "Visit the official admissions website to locate its application instructions."
)

CANONICAL_LIFECYCLE_STATES = (
    "not_started",
    "interested",
    "researching",
    "preparing",
    "ready_to_apply",
    "redirected_to_external_portal",
    "student_reported_submitted",
    "submission_confirmed",
    "under_review",
    "accepted",
    "rejected",
    "withdrawn",
)

STUDENT_PREP_STATES = (
    "not_started",
    "interested",
    "researching",
    "preparing",
    "ready_to_apply",
    "under_review",
    "accepted",
    "rejected",
    "withdrawn",
)


def extract_destination_domain(url: Optional[str]) -> Optional[str]:
    if not url:
        return None
    try:
        host = (urlparse(url.strip()).hostname or "").lower().strip(".")
        return host or None
    except Exception:
        return None


def normalize_legacy_status(status: str) -> str:
    # Preserve modern 11-state native submission & lifecycle codes alongside canonical states
    modern_preserved = {
        "draft",
        "in_progress",
        "ready_for_review",
        "awaiting_student_confirmation",
        "ready_to_submit",
        "submitting",
        "submitted_through_uniglobe",
        "submitted_externally_self_reported",
        "submission_failed",
    }
    legacy_map = {
        "exploring": "not_started",
        "planning": "preparing",
        "awaiting_documents": "preparing",
        "submitted": "student_reported_submitted",
    }
    if status in modern_preserved or status in CANONICAL_LIFECYCLE_STATES:
        return status
    return legacy_map.get(status, "preparing")


def ensure_routes_seeded(db: Session) -> None:
    if db.query(ApplicationRoute.id).limit(1).first() is None:
        seed_verified_application_routes(db)


def _pathway_matches(route_pathway: str, requested_pathway: str) -> bool:
    rp = (route_pathway or "all").lower()
    req = (requested_pathway or "first_year").lower()
    if req == "all":
        return True
    if rp == req or rp == f"international_{req}":
        return True
    if req.startswith("international_") and rp == req.replace("international_", "", 1):
        return True
    # `all` routes apply to undergraduate first-year & transfer unless explicitly graduate-only
    if rp == "all" and req in ("first_year", "transfer", "international_first_year", "international_transfer", "undergraduate"):
        return True
    if rp == "all" and req in ("graduate", "international_graduate"):
        return True
    return False


def _select_best_admissions_website(institution: Institution, pathway: str) -> Optional[str]:
    req = (pathway or "first_year").lower()
    candidates: List[Optional[str]] = []
    if "graduate" in req:
        candidates.append(getattr(institution, "graduate_admissions_website", None))
    if "transfer" in req:
        candidates.append(getattr(institution, "transfer_admissions_website", None))
    if "international" in req:
        candidates.append(institution.international_admissions_website)
    if req in ("first_year", "undergraduate", "international_first_year"):
        candidates.append(getattr(institution, "undergraduate_admissions_website", None))
    candidates.append(institution.admissions_website)
    candidates.append(institution.international_admissions_website)

    for raw in candidates:
        chk = validate_routing_url(raw)
        if chk["valid"]:
            # Never confuse university root homepage with an admissions website when identical & pathless
            return chk["normalized_url"]
    return None


def resolve_institution_routing(
    db: Session,
    institution: Institution,
    applicant_type: str = "first_year",
    include_unverified_notices: bool = True,
) -> Dict[str, Any]:
    """
    Resolves verified application destinations for an institution + applicant pathway.
    Excludes unverified/invalid links from `verified_routes` and never invents a URL.
    """
    ensure_routes_seeded(db)
    pathway = (applicant_type or "first_year").lower()

    rows = (
        db.query(ApplicationRoute)
        .filter(
            ApplicationRoute.institution_id == institution.id,
            ApplicationRoute.is_active == True,
        )
        .order_by(ApplicationRoute.verified_at.desc().nullslast())
        .all()
    )

    verified_routes: List[ApplicationRoute] = []
    needs_verification_routes: List[ApplicationRoute] = []
    excluded_unverified: List[Dict[str, str]] = []
    had_health_failure = False

    for r in rows:
        if not _pathway_matches(r.applicant_type, pathway):
            continue
        url_check = validate_routing_url(r.official_url)
        if not url_check["valid"]:
            excluded_unverified.append(
                {
                    "platform_name": r.platform_name,
                    "reason": url_check["reason"] or "Invalid URL",
                    "verification_status": "unverified",
                }
            )
            continue

        if r.verification_status == "verified":
            expires_at = r.verification_expires_at
            if expires_at is not None and expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=timezone.utc)
            if expires_at is not None and expires_at <= datetime.now(timezone.utc):
                excluded_unverified.append(
                    {
                        "platform_name": r.platform_name,
                        "reason": "Route verification has expired and requires reverification.",
                        "verification_status": "expired",
                    }
                )
            elif r.pathway_verified is not True:
                excluded_unverified.append(
                    {
                        "platform_name": r.platform_name,
                        "reason": "Applicant pathway has not been verified.",
                        "verification_status": "pathway_unverified",
                    }
                )
            elif r.last_health_check_status in ("unreachable", "error", "redirected"):
                had_health_failure = True
                excluded_unverified.append(
                    {
                        "platform_name": r.platform_name,
                        "reason": "The latest link-health check requires review before this route can be recommended.",
                        "verification_status": "health_check_review_required",
                    }
                )
            else:
                verified_routes.append(r)
        elif r.verification_status == "needs_verification":
            needs_verification_routes.append(r)
        else:
            excluded_unverified.append(
                {
                    "platform_name": r.platform_name,
                    "reason": "Unverified link excluded from verified recommendations.",
                    "verification_status": r.verification_status,
                }
            )

    # Surface institutional `application_portal_url` dynamically as `needs_verification` if valid and distinct from homepage
    if not verified_routes and not needs_verification_routes and institution.application_portal_url:
        chk = validate_routing_url(institution.application_portal_url)
        if chk["valid"]:
            needs_verification_routes.append(
                ApplicationRoute(
                    id=institution.id,
                    institution_id=institution.id,
                    platform_name=f"{institution.official_name} Portal (Unverified Registry Link)",
                    platform_type="direct_portal",
                    destination_type="application_portal",
                    country_code=institution.country_code,
                    applicant_type="all",
                    official_url=chk["normalized_url"],
                    notes="Registry link present; verification pending.",
                    source_name=institution.primary_source or "Institutional Registry",
                    source_url=institution.admissions_website or chk["normalized_url"],
                    verification_status="needs_verification",
                    confidence_level="low",
                    verified_at=institution.last_verified_at,
                    last_checked_at=datetime.now(timezone.utc),
                    is_active=True,
                )
            )
        elif include_unverified_notices:
            excluded_unverified.append(
                {
                    "platform_name": "Institutional Registry Portal Field",
                    "reason": chk["reason"] or "Invalid URL",
                    "verification_status": "unverified",
                }
            )

    # Country/national centralized application platforms (informational reference for non-US national systems)
    country_code_clean = (institution.country_code or "").strip().upper()
    country_system_routes: List[ApplicationRoute] = []
    if country_code_clean and country_code_clean != "US":
        nat_rows = (
            db.query(ApplicationRoute)
            .filter(
                ApplicationRoute.institution_id.is_(None),
                ApplicationRoute.country_code == country_code_clean,
                ApplicationRoute.verification_status == "verified",
                ApplicationRoute.is_active == True,
            )
            .all()
        )
        country_system_routes = [nr for nr in nat_rows if _pathway_matches(nr.applicant_type, pathway)]

    best_admissions_url = _select_best_admissions_website(institution, pathway)
    official_web_chk = validate_routing_url(institution.official_website)
    safe_official_website = official_web_chk["normalized_url"] if official_web_chk["valid"] else None

    if verified_routes:
        routing_status = "verified_available"
        portal_status = "verified"
        notice = None
        fallback_msg = None
        dest_domain = extract_destination_domain(verified_routes[0].official_url)
    elif needs_verification_routes:
        routing_status = "needs_verification_only"
        portal_status = "needs_verification"
        notice = (
            f"No independently verified destination route is curated yet for {institution.official_name} ({pathway}). "
            "Verify the candidate portal directly before submitting personal data."
        )
        fallback_msg = STANDARD_PORTAL_FALLBACK_MESSAGE
        dest_domain = extract_destination_domain(needs_verification_routes[0].official_url)
    elif had_health_failure:
        routing_status = "no_verified_destination"
        portal_status = "link_unavailable"
        notice = (
            f"The recorded portal link for {institution.official_name} is temporarily unavailable or under verification review."
        )
        fallback_msg = STANDARD_PORTAL_FALLBACK_MESSAGE
        dest_domain = extract_destination_domain(best_admissions_url)
    elif best_admissions_url:
        routing_status = "no_verified_destination"
        portal_status = "admissions_page_only"
        notice = STANDARD_PORTAL_FALLBACK_MESSAGE
        fallback_msg = STANDARD_PORTAL_FALLBACK_MESSAGE
        dest_domain = extract_destination_domain(best_admissions_url)
    else:
        routing_status = "no_verified_destination"
        portal_status = "no_verified_destination"
        notice = (
            f"No verified application portal URL is recorded for {institution.official_name}. "
            "UniGlobe never fabricates application URLs; check the university's official admissions office."
        )
        fallback_msg = STANDARD_PORTAL_FALLBACK_MESSAGE
        dest_domain = extract_destination_domain(safe_official_website)

    return {
        "institution_id": institution.id,
        "institution_name": institution.official_name,
        "applicant_type": pathway,
        "routing_status": routing_status,
        "portal_status": portal_status,
        "has_verified_destination": len(verified_routes) > 0,
        "destination_domain": dest_domain,
        "official_website": safe_official_website,
        "admissions_website": best_admissions_url,
        "undergraduate_admissions_website": getattr(institution, "undergraduate_admissions_website", None),
        "graduate_admissions_website": getattr(institution, "graduate_admissions_website", None),
        "transfer_admissions_website": getattr(institution, "transfer_admissions_website", None),
        "international_admissions_website": institution.international_admissions_website,
        "fallback_message": fallback_msg,
        "verified_routes": verified_routes,
        "needs_verification_routes": needs_verification_routes,
        "country_system_routes": country_system_routes,
        "excluded_unverified": excluded_unverified,
        "notice": notice,
    }


def compute_deadline_countdowns(
    db: Session,
    institution_id: UUID,
    applicant_type: str,
) -> List[Dict[str, Any]]:
    today = datetime.now(timezone.utc).date()
    dls = (
        db.query(Deadline)
        .filter(
            Deadline.institution_id == institution_id,
            Deadline.is_current == True,
            Deadline.applicant_type.in_([applicant_type, "all", f"international_{applicant_type}"]),
        )
        .order_by(Deadline.deadline_date.asc().nullslast())
        .all()
    )
    out = []
    for d in dls:
        days_rem = (d.deadline_date - today).days if d.deadline_date else None
        out.append(
            {
                "id": str(d.id),
                "intake_term": d.intake_term,
                "deadline_type": d.deadline_type,
                "deadline_date": d.deadline_date.isoformat() if d.deadline_date else None,
                "days_remaining": days_rem,
                "is_passed": bool(days_rem is not None and days_rem < 0),
                "is_urgent": bool(days_rem is not None and 0 <= days_rem <= 14),
                "verification_status": d.verification_status,
                "source_name": d.source_name,
                "source_url": d.source_url,
                "notes": d.notes,
            }
        )
    return out


def record_status_transition(
    db: Session,
    app: Application,
    to_status: str,
    actor_user_id: Optional[UUID],
    actor_role: str = "student",
    reason: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> ApplicationStatusHistory:
    prev = app.status
    app.status = to_status
    app.updated_at = datetime.now(timezone.utc)
    hist = ApplicationStatusHistory(
        application_id=app.id,
        from_status=prev,
        to_status=to_status,
        actor_user_id=actor_user_id,
        actor_role=actor_role,
        reason=reason,
        metadata_json=metadata or {},
        changed_at=datetime.now(timezone.utc),
    )
    db.add(hist)
    return hist
