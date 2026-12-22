from datetime import datetime, timedelta, timezone
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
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
from app.models.profile import StudentProfile
from app.models.user import User
from app.schemas.auth import (
    AuthSessionResponse,
    AuthTokenResponse,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    UserResponse,
)

router = APIRouter()


def _dev_or_test() -> bool:
    return (settings.ENVIRONMENT or "development").strip().lower() in (
        "development",
        "dev",
        "test",
        "testing",
        "local",
    )


@router.get("/session", response_model=AuthSessionResponse, tags=["Auth"])
def get_auth_session(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == current_user.id).first()
    return AuthSessionResponse(
        authenticated=True,
        user=UserResponse.model_validate(current_user),
        has_profile=profile is not None,
        applicant_type=profile.applicant_type if profile else None,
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

    ext_id = f"local_{uuid.uuid4().hex}"
    lang = (payload.preferred_language or "fr-FR").strip()[:10]
    user = User(
        external_auth_id=ext_id,
        email=email_norm,
        email_verified=False,
        account_status="active",
        role="student",  # Strictly fixed server-side; never client-supplied
        password_hash=hash_password(payload.password),
        preferred_language=lang,
        last_login_at=datetime.now(timezone.utc),
    )
    db.add(user)
    db.flush()

    cit_code = payload.citizenship_country.strip().upper()[:2] if payload.citizenship_country else None
    res_code = (
        payload.country_of_residence.strip().upper()[:2]
        if payload.country_of_residence
        else cit_code
    )
    app_type = (
        payload.applicant_type.strip().lower()
        if payload.applicant_type in ("first_year", "transfer", "graduate", "both", "undecided")
        else "undecided"
    )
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
        applicant_type=app_type,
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
            profile.applicant_type if profile.applicant_type != "undecided" else None,
        )
        if v
    )
    profile.profile_completion_pct = min(100, int(round((completed_fields / 8) * 100)))
    db.add(profile)
    db.flush()
    if cit_code:
        from app.models.profile import CitizenshipRecord
        db.add(
            CitizenshipRecord(
                profile_id=profile.id,
                country_code=cit_code,
                citizenship_type="citizen",
                is_primary="Y",
            )
        )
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
    )
    return AuthTokenResponse(
        access_token=token,
        token_type="bearer",
        authenticated=True,
        user=UserResponse.model_validate(user),
        has_profile=True,
        applicant_type=profile.applicant_type,
    )


@router.post("/auth/login", response_model=AuthTokenResponse, tags=["Auth"])
def login_student(payload: LoginRequest, db: Session = Depends(get_db)):
    email_norm = payload.email.strip().lower()
    user = db.query(User).filter(func.lower(User.email) == email_norm).first()
    if not user or not verify_password(payload.password, user.password_hash):
        log_security_event("auth_login", "failed", details={"reason": "invalid_credentials"})
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if user.account_status != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive or suspended.",
        )

    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(user)

    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
    token = create_access_token(
        external_auth_id=user.external_auth_id,
        email=user.email,
        role=user.role or "student",
    )
    log_security_event(
        "auth_login",
        "success",
        actor_user_id=str(user.id),
        resource_type="user",
        resource_id=str(user.id),
    )
    return AuthTokenResponse(
        access_token=token,
        token_type="bearer",
        authenticated=True,
        user=UserResponse.model_validate(user),
        has_profile=profile is not None,
        applicant_type=profile.applicant_type if profile else None,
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
        # Never expose reset tokens outside local development / test environments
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
