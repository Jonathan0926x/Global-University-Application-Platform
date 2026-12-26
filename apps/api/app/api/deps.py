from datetime import datetime, timezone
from typing import Callable, Optional

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.config import settings
from app.core.auth_provider import (
    SecurityConfigurationError,
    UserClaims,
    get_auth_provider,
)
from app.database import get_db
from app.models.application import Application
from app.models.enrollment import EnrollmentRecord
from app.models.profile import FirstYearProfile, StudentProfile, TransferProfile
from app.models.user import User

VALID_STUDENT_PATHWAYS = ("first_year", "transfer")


def portal_route_for_pathway(pathway: Optional[str]) -> str:
    if pathway == "first_year":
        return "/first-year"
    if pathway == "transfer":
        return "/transfer"
    return "/select-pathway"


def ensure_pathway_subprofile(db: Session, profile: StudentProfile, pathway: str) -> None:
    """Idempotently initializes FirstYearProfile or TransferProfile without deleting existing records."""
    if pathway == "first_year":
        existing_fy = (
            db.query(FirstYearProfile).filter(FirstYearProfile.profile_id == profile.id).first()
        )
        if not existing_fy:
            sec = (
                db.query(EnrollmentRecord)
                .filter(
                    EnrollmentRecord.profile_id == profile.id,
                    EnrollmentRecord.enrollment_type == "secondary",
                )
                .order_by(
                    EnrollmentRecord.is_current_institution.desc(),
                    EnrollmentRecord.created_at.desc(),
                )
                .first()
            )
            db.add(
                FirstYearProfile(
                    profile_id=profile.id,
                    secondary_school_name=sec.institution_name_manual if sec else None,
                    secondary_school_country=sec.institution_country if sec else profile.country_of_residence,
                    secondary_school_city=sec.institution_city if sec else profile.city,
                    graduation_date=(sec.expected_graduation or sec.end_date) if sec else None,
                    high_school_curriculum=sec.degree_type if sec else None,
                    secondary_gpa=sec.cumulative_gpa if sec else None,
                    secondary_gpa_scale=sec.gpa_scale if (sec and sec.gpa_scale) else 20.0,
                )
            )
            db.flush()
    elif pathway == "transfer":
        existing_tr = (
            db.query(TransferProfile).filter(TransferProfile.profile_id == profile.id).first()
        )
        if not existing_tr:
            col = (
                db.query(EnrollmentRecord)
                .filter(
                    EnrollmentRecord.profile_id == profile.id,
                    EnrollmentRecord.enrollment_type.in_(["community_college", "undergraduate"]),
                )
                .order_by(
                    EnrollmentRecord.is_current_institution.desc(),
                    EnrollmentRecord.created_at.desc(),
                )
                .first()
            )
            db.add(
                TransferProfile(
                    profile_id=profile.id,
                    current_institution_id=col.institution_id if col else None,
                    current_institution_name=col.institution_name_manual if col else None,
                    current_institution_country=col.institution_country if col else profile.country_of_residence,
                    previous_institutions=[],
                    academic_standing=(col.academic_standing if col and col.academic_standing else "good_standing"),
                    cumulative_college_gpa=col.cumulative_gpa if col else None,
                    gpa_scale=col.gpa_scale if (col and col.gpa_scale) else 4.0,
                    earned_credits=col.total_credits_earned if (col and col.total_credits_earned is not None) else 0,
                    credit_system="semester_hours",
                    intended_transfer_major=profile.intended_major,
                    transcript_status="pending",
                    syllabus_status="not_started",
                )
            )
            db.flush()


def get_effective_student_pathway(db: Session, user: User, persist_if_deterministic: bool = True) -> Optional[str]:
    """
    Resolves a student's permanent applicant pathway ('first_year' | 'transfer') or None when
    an existing migrated account's pathway cannot be determined confidently (never guesses).
    """
    if user.applicant_type in VALID_STUDENT_PATHWAYS:
        return user.applicant_type

    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
    if not profile:
        return None

    active_app_types = {
        r[0]
        for r in db.query(Application.applicant_type)
        .filter(Application.profile_id == profile.id, Application.status != "withdrawn")
        .distinct()
        .all()
        if r[0]
    }

    inferred: Optional[str] = None
    prof_type = (profile.applicant_type or "").strip().lower()
    if prof_type == "first_year" and "transfer" not in active_app_types:
        inferred = "first_year"
    elif prof_type == "transfer" and "first_year" not in active_app_types:
        inferred = "transfer"
    elif active_app_types == {"transfer"}:
        inferred = "transfer"
    elif active_app_types == {"first_year"}:
        has_college = (
            db.query(EnrollmentRecord.id)
            .filter(
                EnrollmentRecord.profile_id == profile.id,
                EnrollmentRecord.enrollment_type.in_(["community_college", "undergraduate"]),
            )
            .first()
            is not None
        )
        if not has_college:
            inferred = "first_year"

    if inferred and persist_if_deterministic:
        user.applicant_type = inferred
        user.pathway_confirmed_at = user.pathway_confirmed_at or datetime.now(timezone.utc)
        profile.applicant_type = inferred
        ensure_pathway_subprofile(db, profile, inferred)
        db.commit()
        db.refresh(user)

    return inferred


def _allow_implicit_dev_token() -> bool:
    env = (settings.ENVIRONMENT or "development").strip().lower()
    prov = (settings.AUTH_PROVIDER or "mock").strip().lower()
    return env in ("development", "dev", "test", "testing", "local") and prov == "mock" and bool(
        settings.ALLOW_DEV_MOCK_DEFAULT_USER
    )


async def get_current_user_claims(
    authorization: Optional[str] = Header(None),
) -> UserClaims:
    try:
        provider = get_auth_provider()
    except SecurityConfigurationError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service configuration error.",
        )

    if not authorization:
        if _allow_implicit_dev_token():
            claims = await provider.verify_token("Bearer dev_token")
            if claims:
                return claims
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    claims = await provider.verify_token(authorization)
    if not claims and (settings.AUTH_PROVIDER or "mock").strip().lower() == "mock":
        from app.core.auth_provider import LocalJWTAuthProvider

        claims = await LocalJWTAuthProvider().verify_token(authorization)
    if not claims:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return claims


def get_current_user(
    claims: UserClaims = Depends(get_current_user_claims),
    db: Session = Depends(get_db),
) -> User:
    user = db.query(User).filter(User.external_auth_id == claims.user_id).first()
    if not user:
        user = User(
            external_auth_id=claims.user_id,
            email=claims.email,
            email_verified=claims.email_verified,
            account_status="active",
            role=claims.role if claims.role in ("student", "data_verifier", "admin") else "student",
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    if user.account_status != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive or suspended.",
        )
    return user


def get_current_profile(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Optional[StudentProfile]:
    return db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()


def require_pathway(expected_pathway: str) -> Callable:
    if expected_pathway not in VALID_STUDENT_PATHWAYS:
        raise ValueError(f"Unsupported pathway guard: {expected_pathway}")

    def _pathway_guard(
        claims: UserClaims = Depends(get_current_user_claims),
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> User:
        if claims.role in ("admin", "data_verifier") or current_user.role in ("admin", "data_verifier"):
            return current_user
        pathway = get_effective_student_pathway(db, current_user)
        if pathway is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    "Account applicant pathway selection is required. "
                    "Please select First-Year or Transfer before accessing pathway tools."
                ),
            )
        if pathway != expected_pathway:
            label = "First-Year" if expected_pathway == "first_year" else "Transfer"
            actual_label = "First-Year" if pathway == "first_year" else "Transfer"
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"Pathway access denied: {label} Student OS endpoints are restricted to {label} accounts "
                    f"(current account pathway: {actual_label})."
                ),
            )
        return current_user

    return _pathway_guard


def optional_enforce_pathway_if_authenticated(expected_pathway: str) -> Callable:
    """
    For public catalog/equivalency endpoints: allows anonymous public browsing,
    but strictly rejects authenticated student accounts belonging to the opposite pathway with 403.
    """
    async def _optional_guard(
        authorization: Optional[str] = Header(None),
        db: Session = Depends(get_db),
    ) -> None:
        if not authorization:
            return
        try:
            provider = get_auth_provider()
        except SecurityConfigurationError:
            return
        claims = await provider.verify_token(authorization)
        if not claims and (settings.AUTH_PROVIDER or "mock").strip().lower() == "mock":
            from app.core.auth_provider import LocalJWTAuthProvider

            claims = await LocalJWTAuthProvider().verify_token(authorization)
        if not claims or claims.role in ("admin", "data_verifier"):
            return
        user = db.query(User).filter(User.external_auth_id == claims.user_id).first()
        if not user or user.role in ("admin", "data_verifier"):
            return
        pathway = get_effective_student_pathway(db, user, persist_if_deterministic=False)
        if pathway in VALID_STUDENT_PATHWAYS and pathway != expected_pathway:
            label = "First-Year" if expected_pathway == "first_year" else "Transfer"
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Pathway access denied: this endpoint is restricted to {label} student accounts.",
            )

    return _optional_guard


def require_admin_claims(
    claims: UserClaims = Depends(get_current_user_claims),
    db: Session = Depends(get_db),
) -> UserClaims:
    if claims.role not in ("admin", "data_verifier"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrative or data verifier privileges required.",
        )
    user = db.query(User).filter(User.external_auth_id == claims.user_id).first()
    if user and user.account_status != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator account is inactive or suspended.",
        )
    return claims


def require_strict_admin_claims(
    claims: UserClaims = Depends(require_admin_claims),
) -> UserClaims:
    if claims.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Strict system administrator privileges required.",
        )
    return claims
