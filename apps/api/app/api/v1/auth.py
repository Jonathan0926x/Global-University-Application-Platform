from datetime import datetime, timedelta, timezone
import re
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.deps import (
    VALID_STUDENT_PATHWAYS,
    ensure_pathway_subprofile,
    get_current_user,
    get_effective_student_pathway,
    portal_route_for_pathway,
)
from app.config import settings
from app.core.password_auth import (
    create_access_token,
    generate_reset_token,
    hash_password,
    hash_reset_token,
    verify_password,
)
from app.core.security_logging import log_security_event
from app.database import get_db
from app.models.application import Application
from app.models.profile import CitizenshipRecord, StudentProfile
from app.models.user import PathwayChangeLog, User
from app.schemas.auth import (
    AuthSessionResponse,
    AuthTokenResponse,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginRequest,
    PathwayChangeRequest,
    PathwayChangeResponse,
    PathwaySelectRequest,
    RegisterRequest,
    ResetPasswordRequest,
    UserResponse,
)
from app.services.country_normalization import normalize_single_country_input

router = APIRouter()

_WEAK_PASSWORDS = {
    "password",
    "password1",
    "password123",
    "12345678",
    "123456789",
    "qwerty123",
    "uniglobe1",
    "abcdefgh",
}


def _dev_or_test() -> bool:
    return (settings.ENVIRONMENT or "development").strip().lower() in (
        "development",
        "dev",
        "test",
        "testing",
        "local",
    )


def _validate_password_strength(password: str) -> None:
    if len(password) < 8:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must be at least 8 characters long.",
        )
    if password.strip().lower() in _WEAK_PASSWORDS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password is too weak. Choose a stronger password with letters and numbers or symbols.",
        )
    has_letter = bool(re.search(r"[A-Za-z]", password))
    has_digit_or_symbol = bool(re.search(r"[0-9\W_]", password))
    if not (has_letter and has_digit_or_symbol):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must contain at least one letter and at least one number or special character.",
        )


def _normalize_country_iso2(raw: str | None) -> str | None:
    if not raw or not raw.strip():
        return None
    norm = normalize_single_country_input(raw)
    if norm:
        return norm
    clean = raw.strip().upper()
    return clean[:2] if len(clean) == 2 and clean.isalpha() else None


@router.get("/session", response_model=AuthSessionResponse, tags=["Auth"])
def get_auth_session(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == current_user.id).first()
    pathway = (
        get_effective_student_pathway(db, current_user)
        if current_user.role == "student"
        else current_user.applicant_type
    )
    needs_selection = current_user.role == "student" and pathway not in VALID_STUDENT_PATHWAYS
    user_resp = UserResponse.model_validate(current_user)
    if profile is not None:
        user_resp.first_name = profile.first_name
        user_resp.last_name = profile.last_name
    return AuthSessionResponse(
        authenticated=True,
        user=user_resp,
        has_profile=profile is not None,
        applicant_type=pathway,
        requires_pathway_selection=needs_selection,
        portal_route=portal_route_for_pathway(pathway) if current_user.role == "student" else "/operations",
    )


@router.post("/auth/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED, tags=["Auth"])
def register_student(payload: RegisterRequest, db: Session = Depends(get_db)):
    email_norm = payload.email.strip().lower()
    existing = db.query(User).filter(func.lower(User.email) == email_norm).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    raw_pathway = (payload.applicant_type or "").strip().lower()
    if raw_pathway not in VALID_STUDENT_PATHWAYS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Applicant pathway is required and must be 'first_year' or 'transfer'.",
        )

    if not payload.accept_terms:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You must accept the Terms of Service and Privacy Policy to create an account.",
        )

    if payload.confirm_password is not None and payload.confirm_password != payload.password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password and confirmation password do not match.",
        )

    _validate_password_strength(payload.password)

    now = datetime.now(timezone.utc)
    ext_id = f"local_{uuid.uuid4().hex}"
    lang = (payload.preferred_language or "fr-FR").strip()[:10]
    user = User(
        external_auth_id=ext_id,
        email=email_norm,
        email_verified=False,
        account_status="active",
        role="student",  # Strictly fixed server-side; never client-supplied
        applicant_type=raw_pathway,
        pathway_confirmed_at=now,
        terms_accepted_at=now,
        pathway_change_count=0,
        password_hash=hash_password(payload.password),
        preferred_language=lang,
        last_login_at=now,
    )
    db.add(user)
    db.flush()

    cit_code = _normalize_country_iso2(payload.citizenship_country)
    res_code = _normalize_country_iso2(payload.country_of_residence) or cit_code

    profile = StudentProfile(
        user_id=user.id,
        first_name=(payload.first_name or "").strip() or None,
        last_name=(payload.last_name or "").strip() or None,
        preferred_first_name=(payload.preferred_first_name or "").strip() or None,
        date_of_birth=payload.date_of_birth,
        phone_number=(payload.phone_number or "").strip() or None,
        country_code=cit_code,
        country_of_residence=res_code,
        address_line_1=(payload.address_line_1 or "").strip() or None,
        city=(payload.city or "").strip() or None,
        applicant_type=raw_pathway,
        profile_completion_pct=0,
    )
    completed_fields = sum(
        1
        for v in (
            profile.first_name,
            profile.last_name,
            profile.country_code,
            profile.country_of_residence,
            profile.date_of_birth,
            profile.phone_number,
            raw_pathway,
        )
        if v
    )
    profile.profile_completion_pct = min(100, int(round((completed_fields / 8) * 100)))
    db.add(profile)
    db.flush()

    if cit_code:
        db.add(
            CitizenshipRecord(
                profile_id=profile.id,
                country_code=cit_code,
                citizenship_type="citizen",
                is_primary="Y",
            )
        )

    ensure_pathway_subprofile(db, profile, raw_pathway)

    db.commit()
    db.refresh(user)
    db.refresh(profile)

    token = create_access_token(
        external_auth_id=user.external_auth_id,
        email=user.email,
        role=user.role,
    )
    log_security_event(
        "auth_register",
        "success",
        actor_user_id=str(user.id),
        resource_type="user",
        resource_id=str(user.id),
        details={"applicant_type": raw_pathway},
    )
    user_resp = UserResponse.model_validate(user)
    user_resp.first_name = profile.first_name
    user_resp.last_name = profile.last_name
    return AuthTokenResponse(
        access_token=token,
        token_type="bearer",
        authenticated=True,
        user=user_resp,
        has_profile=True,
        applicant_type=raw_pathway,
        requires_pathway_selection=False,
        portal_route=portal_route_for_pathway(raw_pathway),
    )


@router.post("/auth/login", response_model=AuthTokenResponse, tags=["Auth"])
def login_student(payload: LoginRequest, db: Session = Depends(get_db)):
    email_norm = (payload.email or "").strip().lower()
    if not email_norm or not payload.password:
        log_security_event("auth_login", "failed", details={"reason": "missing_credentials"})
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email and password are required.",
        )

    try:
        user = db.query(User).filter(func.lower(func.trim(User.email)) == email_norm).first()
        if not user or not verify_password(payload.password, user.password_hash):
            log_security_event("auth_login", "failed", details={"reason": "invalid_credentials"})
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        if user.account_status != "active":
            log_security_event(
                "auth_login",
                "blocked",
                actor_user_id=str(user.id),
                resource_type="user",
                resource_id=str(user.id),
                details={"reason": "account_inactive"},
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Account is inactive or suspended.",
            )

        user.last_login_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(user)

        profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
        pathway = (
            get_effective_student_pathway(db, user)
            if user.role == "student"
            else user.applicant_type
        )
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        db.rollback()
        log_security_event(
            "auth_login",
            "error",
            details={"reason": "database_error", "error_type": exc.__class__.__name__},
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service is temporarily unavailable. Please retry in a moment.",
        )

    needs_selection = user.role == "student" and pathway not in VALID_STUDENT_PATHWAYS

    try:
        token = create_access_token(
            external_auth_id=user.external_auth_id,
            email=user.email,
            role=user.role or "student",
        )
    except RuntimeError as exc:
        log_security_event(
            "auth_login",
            "error",
            actor_user_id=str(user.id),
            details={"reason": "jwt_configuration_error", "error_type": exc.__class__.__name__},
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service configuration error.",
        )

    log_security_event(
        "auth_login",
        "success",
        actor_user_id=str(user.id),
        resource_type="user",
        resource_id=str(user.id),
        details={"applicant_type": pathway},
    )
    user_resp = UserResponse.model_validate(user)
    if profile is not None:
        user_resp.first_name = profile.first_name
        user_resp.last_name = profile.last_name
    return AuthTokenResponse(
        access_token=token,
        token_type="bearer",
        authenticated=True,
        user=user_resp,
        has_profile=profile is not None,
        applicant_type=pathway,
        requires_pathway_selection=needs_selection,
        portal_route=portal_route_for_pathway(pathway) if user.role == "student" else "/operations",
    )


@router.post("/auth/pathway/select", response_model=AuthSessionResponse, tags=["Auth"])
def select_initial_pathway_for_migrated_account(
    payload: PathwaySelectRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Allows an existing migrated user whose applicant pathway could not be determined confidently
    (`user.applicant_type is None`) to select First-Year or Transfer on login without losing any data.
    """
    existing_pathway = get_effective_student_pathway(db, current_user)
    if existing_pathway in VALID_STUDENT_PATHWAYS:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Your account pathway is already configured. "
                "To switch pathways, submit an explicit confirmation request in Account Settings."
            ),
        )

    chosen = (payload.applicant_type or "").strip().lower()
    if chosen not in VALID_STUDENT_PATHWAYS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected pathway must be 'first_year' or 'transfer'.",
        )

    now = datetime.now(timezone.utc)
    current_user.applicant_type = chosen
    current_user.pathway_confirmed_at = now

    profile = db.query(StudentProfile).filter(StudentProfile.user_id == current_user.id).first()
    if not profile:
        profile = StudentProfile(
            user_id=current_user.id,
            first_name=current_user.email.split("@")[0].capitalize() if current_user.email else "Student",
            last_name="",
            applicant_type=chosen,
            profile_completion_pct=15,
        )
        db.add(profile)
        db.flush()
    else:
        profile.applicant_type = chosen

    ensure_pathway_subprofile(db, profile, chosen)
    preserved_apps = db.query(Application).filter(Application.profile_id == profile.id).count()
    db.add(
        PathwayChangeLog(
            user_id=current_user.id,
            from_pathway=None,
            to_pathway=chosen,
            reason="Initial pathway selection for migrated account",
            preserved_applications_count=preserved_apps,
            confirmed_impact=True,
        )
    )
    db.commit()
    db.refresh(current_user)

    log_security_event(
        "auth_pathway_selected",
        "success",
        actor_user_id=str(current_user.id),
        resource_type="user",
        resource_id=str(current_user.id),
        details={"applicant_type": chosen, "preserved_applications": preserved_apps},
    )
    return AuthSessionResponse(
        authenticated=True,
        user=UserResponse.model_validate(current_user),
        has_profile=True,
        applicant_type=chosen,
        requires_pathway_selection=False,
        portal_route=portal_route_for_pathway(chosen),
    )


@router.post("/auth/pathway/change", response_model=PathwayChangeResponse, tags=["Auth"])
def request_account_pathway_change(
    payload: PathwayChangeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Formal Account Settings pathway migration flow.
    Requires explicit impact confirmation and reason, preserves 100% of historical applications
    and academic records (never deletes data), initializes the target sub-profile, and audits the transition.
    """
    target = (payload.target_pathway or "").strip().lower()
    if target not in VALID_STUDENT_PATHWAYS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Target pathway must be 'first_year' or 'transfer'.",
        )
    if not payload.confirm_impact:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You must explicitly confirm the impact on your active workspaces before changing account pathway.",
        )
    reason_clean = (payload.reason or "").strip()
    if len(reason_clean) < 5:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please provide a brief reason (at least 5 characters) for changing your applicant pathway.",
        )

    previous = get_effective_student_pathway(db, current_user)
    if previous == target:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Your account is already set to '{target}'.",
        )

    now = datetime.now(timezone.utc)
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == current_user.id).first()
    if not profile:
        profile = StudentProfile(
            user_id=current_user.id,
            applicant_type=target,
            profile_completion_pct=15,
        )
        db.add(profile)
        db.flush()
    else:
        profile.applicant_type = target

    ensure_pathway_subprofile(db, profile, target)

    preserved_count = db.query(Application).filter(Application.profile_id == profile.id).count()
    current_user.applicant_type = target
    current_user.pathway_confirmed_at = now
    current_user.pathway_change_count = (current_user.pathway_change_count or 0) + 1

    db.add(
        PathwayChangeLog(
            user_id=current_user.id,
            from_pathway=previous,
            to_pathway=target,
            reason=reason_clean,
            preserved_applications_count=preserved_count,
            confirmed_impact=True,
        )
    )
    db.commit()
    db.refresh(current_user)

    log_security_event(
        "auth_pathway_changed",
        "success",
        actor_user_id=str(current_user.id),
        resource_type="user",
        resource_id=str(current_user.id),
        details={
            "from_pathway": previous,
            "to_pathway": target,
            "preserved_applications": preserved_count,
        },
    )

    label = "First-Year Student" if target == "first_year" else "Transfer Student"
    return PathwayChangeResponse(
        user=UserResponse.model_validate(current_user),
        previous_pathway=previous,
        active_pathway=target,
        portal_route=portal_route_for_pathway(target),
        preserved_applications_count=preserved_count,
        message=(
            f"Account pathway migrated to {label}. "
            f"All {preserved_count} historical application workspace(s) and academic records have been preserved."
        ),
    )


@router.post("/auth/logout", tags=["Auth"])
def logout_student(current_user: User = Depends(get_current_user)):
    log_security_event(
        "auth_logout",
        "success",
        actor_user_id=str(current_user.id),
        resource_type="user",
        resource_id=str(current_user.id),
    )
    return {"logged_out": True}


@router.post("/auth/forgot-password", response_model=ForgotPasswordResponse, tags=["Auth"])
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    email_norm = payload.email.strip().lower()
    user = db.query(User).filter(func.lower(User.email) == email_norm).first()
    dev_token = None

    if user and user.account_status == "active" and user.password_hash:
        raw_token, token_hash = generate_reset_token()
        user.password_reset_token_hash = token_hash
        user.password_reset_expires_at = datetime.now(timezone.utc) + timedelta(minutes=30)
        db.commit()
        log_security_event(
            "auth_password_reset_requested",
            "issued",
            actor_user_id=str(user.id),
            resource_type="user",
            resource_id=str(user.id),
        )
        if _dev_or_test():
            dev_token = raw_token
        else:
            from app.services.email_service import send_password_reset_email

            send_password_reset_email(
                to_email=user.email,
                raw_token=raw_token,
                preferred_language=user.preferred_language or "fr-FR",
                actor_user_id=str(user.id),
            )

    return ForgotPasswordResponse(
        message="If an account with that email exists, password recovery instructions have been prepared.",
        dev_reset_token=dev_token,
    )


@router.post("/auth/reset-password", tags=["Auth"])
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    _validate_password_strength(payload.new_password)
    token_hash = hash_reset_token(payload.token)
    user = db.query(User).filter(User.password_reset_token_hash == token_hash).first()
    now = datetime.now(timezone.utc)
    expires_at = user.password_reset_expires_at if user else None
    if expires_at is not None and expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if not user or not expires_at or expires_at < now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset token.",
        )

    user.password_hash = hash_password(payload.new_password)
    user.password_reset_token_hash = None
    user.password_reset_expires_at = None
    db.commit()
    log_security_event(
        "auth_password_reset_completed",
        "success",
        actor_user_id=str(user.id),
        resource_type="user",
        resource_id=str(user.id),
    )
    return {"password_reset": True}
