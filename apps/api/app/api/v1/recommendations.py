from datetime import date, datetime, timedelta, timezone
import hashlib
import secrets
import uuid
from typing import Any, Dict, List, Optional
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Response,
    UploadFile,
    status,
)
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_effective_student_pathway
from app.core.security_logging import log_security_event
from app.database import get_db
from app.models.application import Application, ApplicationRequirementStatus
from app.models.institution import Institution
from app.models.profile import StudentProfile
from app.models.requirements import InstitutionRequirement
from app.models.user import User
from app.models.workspace import (
    ApplicationRecommendation,
    RecommendationStatusHistory,
    RecommendationSubmission,
    RecommenderInvitation,
    StudentRecommender,
)
from app.schemas.recommendation import (
    EmailProviderStatusSchema,
    RecommendationAssignRequest,
    RecommendationAssignmentSummarySchema,
    RecommendationDashboardOverviewResponse,
    RecommendationInvitationCreateRequest,
    RecommendationInvitationItemSchema,
    RecommendationStatusHistorySchema,
    RecommenderDirectoryCreateRequest,
    RecommenderDirectoryItemSchema,
    RecommenderPortalAcceptRequest,
    RecommenderPortalDraftSaveRequest,
    RecommenderPortalScopedViewSchema,
    RecommenderPortalWrittenSubmitRequest,
    RecommenderTypeDescriptorSchema,
)
from app.services.document_vault import (
    DocumentVaultService,
    is_production_document_vault_ready,
)
from app.services.email_service import (
    inspect_email_provider_status,
    send_recommender_invitation_email,
)
from app.services.profile_completion_engine import is_application_snapshot_locked

router = APIRouter()

RECOMMENDATION_TYPES_CATALOG = [
    {
        "id": "counselor",
        "label_key": "rec.type.counselor",
        "default_label": "High School Counselor Recommendation",
        "priority_for": ["first_year"],
        "allowed_pathways": ["first_year"],
    },
    {
        "id": "academic_teacher",
        "label_key": "rec.type.academic_teacher",
        "default_label": "Secondary School Teacher Recommendation",
        "priority_for": ["first_year"],
        "allowed_pathways": ["first_year", "transfer"],
    },
    {
        "id": "professor",
        "label_key": "rec.type.professor",
        "default_label": "College / University Professor Recommendation",
        "priority_for": ["transfer"],
        "allowed_pathways": ["transfer", "first_year"],
    },
    {
        "id": "academic_advisor",
        "label_key": "rec.type.academic_advisor",
        "default_label": "College Academic Advisor / Dean Recommendation",
        "priority_for": ["transfer"],
        "allowed_pathways": ["transfer"],
    },
    {
        "id": "employer",
        "label_key": "rec.type.employer",
        "default_label": "Employer / Internship Supervisor Recommendation",
        "priority_for": ["transfer"],
        "allowed_pathways": ["first_year", "transfer"],
    },
    {
        "id": "mentor",
        "label_key": "rec.type.mentor",
        "default_label": "Research / Community Mentor Recommendation",
        "priority_for": [],
        "allowed_pathways": ["first_year", "transfer"],
    },
    {
        "id": "personal",
        "label_key": "rec.type.personal",
        "default_label": "Personal or Character Recommendation",
        "priority_for": [],
        "allowed_pathways": ["first_year", "transfer"],
    },
]


def _hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _require_owned_profile(db: Session, current_user: User) -> tuple[StudentProfile, str]:
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == current_user.id).first()
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Student profile must be created before managing recommendations.",
        )
    pathway = get_effective_student_pathway(db, current_user, persist_if_deterministic=False) or (
        profile.applicant_type if profile.applicant_type in ("first_year", "transfer") else "first_year"
    )
    return profile, pathway


def _record_rec_status_change(
    db: Session,
    inv: RecommenderInvitation,
    to_status: str,
    actor_type: str,
    note: Optional[str] = None,
) -> None:
    prev = inv.status
    inv.status = to_status
    inv.updated_at = datetime.now(timezone.utc)
    db.add(
        RecommendationStatusHistory(
            invitation_id=inv.id,
            from_status=prev,
            to_status=to_status,
            actor_type=actor_type,
            note=(note or "")[:500] or None,
        )
    )
    if inv.recommender:
        inv.recommender.invitation_status = to_status


def _check_auto_expire(db: Session, inv: RecommenderInvitation) -> bool:
    """Marks active pending/accepted/in_progress invitations expired once `expires_at` passes."""
    now = datetime.now(timezone.utc)
    exp = inv.expires_at
    if exp and exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if (
        exp
        and exp < now
        and inv.status in ("invitation_pending", "invitation_accepted", "in_progress")
    ):
        _record_rec_status_change(
            db,
            inv,
            "expired",
            "system",
            "Invitation link passed its expiration timestamp.",
        )
        db.commit()
        return True
    return inv.status == "expired"


def _serialize_assignment(ar: ApplicationRecommendation, today: date) -> RecommendationAssignmentSummarySchema:
    app = ar.application
    inst = app.institution if app else None
    dl = ar.deadline_date
    days = (dl - today).days if dl else None
    return RecommendationAssignmentSummarySchema(
        assignment_id=ar.id,
        application_id=ar.application_id,
        institution_id=app.institution_id if app else UUID(int=0),
        institution_name=inst.official_name if inst else "University",
        applicant_type=app.applicant_type if app else "first_year",
        requirement_role=ar.requirement_role,
        status=ar.status,
        deadline_date=dl,
        days_until_deadline=days,
        is_confidential=bool(ar.is_confidential),
        allow_reuse=bool(ar.allow_reuse),
        submitted_at=ar.completed_at,
    )


def _is_effectively_confidential(
    inv: RecommenderInvitation,
    assignments: List[ApplicationRecommendation],
) -> bool:
    if bool(inv.is_confidential) or bool(inv.student_waived_right_of_access):
        return True
    return any(bool(a.is_confidential) for a in assignments if a.invitation_id == inv.id)


def _serialize_invitation_for_student(
    inv: RecommenderInvitation,
    all_assignments: List[ApplicationRecommendation],
    today: date,
) -> RecommendationInvitationItemSchema:
    """
    Student-safe serializer: NEVER includes `draft_letter_text`, `submission.letter_text`,
    or `submission.uploaded_storage_key` so confidential letters can never leak to the student.
    """
    rec = inv.recommender
    app = inv.application
    inst = app.institution if app else None
    linked_assigns = [
        _serialize_assignment(a, today) for a in all_assignments if a.invitation_id == inv.id
    ]
    confidential = _is_effectively_confidential(inv, all_assignments)
    sub = inv.submission
    days = (inv.deadline_date - today).days if inv.deadline_date else None

    return RecommendationInvitationItemSchema(
        id=inv.id,
        recommender_id=inv.recommender_id,
        recommender_name=rec.full_name if rec else "Recommender",
        recommender_email=rec.email if rec else None,
        recommender_organization=rec.institution_or_organization if rec else None,
        recommender_title=rec.title_or_subject if rec else None,
        recommender_relationship=rec.relationship_description if rec else None,
        application_id=inv.application_id,
        institution_name=inst.official_name if inst else None,
        applicant_pathway=inv.applicant_pathway,
        recommendation_type=inv.recommendation_type,
        purpose_note=inv.purpose_note,
        allow_reuse=bool(inv.allow_reuse),
        is_confidential=confidential,
        student_waived_right_of_access=bool(inv.student_waived_right_of_access),
        status=inv.status,
        email_provider=inv.email_provider,
        email_delivery_status=inv.email_delivery_status,
        email_delivery_error=inv.email_delivery_error,
        email_dispatched=(inv.email_delivery_status == "sent"),
        deadline_date=inv.deadline_date,
        days_until_deadline=days,
        expires_at=inv.expires_at,
        sent_at=inv.sent_at,
        last_resent_at=inv.last_resent_at,
        accepted_at=inv.accepted_at,
        cancelled_at=inv.cancelled_at,
        submitted_at=inv.submitted_at,
        created_at=inv.created_at,
        has_submission=(sub is not None),
        submission_method=sub.submission_method if sub else None,
        confirmation_code=sub.confirmation_code if sub else None,
        can_student_view_content=bool(sub is not None and not confidential and sub.letter_text),
        assigned_applications=linked_assigns,
        status_history=[
            RecommendationStatusHistorySchema.model_validate(h) for h in (inv.status_history or [])
        ],
    )


def _serialize_recommender_item(
    db: Session,
    rec: StudentRecommender,
) -> RecommenderDirectoryItemSchema:
    inst_name = None
    if rec.institution_id:
        inst = db.query(Institution).filter(Institution.id == rec.institution_id).first()
        if inst:
            inst_name = inst.official_name
    return RecommenderDirectoryItemSchema(
        id=rec.id,
        recommender_type=rec.recommender_type,
        full_name=rec.full_name,
        email=rec.email,
        institution_or_organization=rec.institution_or_organization,
        title_or_subject=rec.title_or_subject,
        relationship_description=rec.relationship_description,
        institution_id=rec.institution_id,
        institution_name=inst_name,
        invitation_status=rec.invitation_status or "not_requested",
        created_at=rec.created_at,
        last_invited_at=rec.last_invited_at,
    )


@router.get(
    "/recommendations/overview",
    response_model=RecommendationDashboardOverviewResponse,
    tags=["Recommendations"],
)
def get_recommendations_dashboard_overview(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile, pathway = _require_owned_profile(db, current_user)
    email_diag = inspect_email_provider_status()
    today = date.today()

    allowed_types = [
        t for t in RECOMMENDATION_TYPES_CATALOG if pathway in t["allowed_pathways"]
    ]
    ordered_types = sorted(
        allowed_types,
        key=lambda item: (0 if pathway in item["priority_for"] else 1),
    )

    rec_rows = (
        db.query(StudentRecommender)
        .filter(StudentRecommender.profile_id == profile.id)
        .order_by(StudentRecommender.created_at.desc())
        .all()
    )
    inv_rows = (
        db.query(RecommenderInvitation)
        .filter(
            RecommenderInvitation.profile_id == profile.id,
            RecommenderInvitation.applicant_pathway == pathway,
        )
        .order_by(RecommenderInvitation.created_at.desc())
        .all()
    )
    for inv in inv_rows:
        _check_auto_expire(db, inv)

    assign_rows = (
        db.query(ApplicationRecommendation)
        .join(Application, Application.id == ApplicationRecommendation.application_id)
        .filter(
            ApplicationRecommendation.profile_id == profile.id,
            Application.applicant_type == pathway,
        )
        .order_by(ApplicationRecommendation.updated_at.desc())
        .all()
    )

    serialized_invs = [_serialize_invitation_for_student(i, assign_rows, today) for i in inv_rows]
    serialized_assigns = [_serialize_assignment(a, today) for a in assign_rows]
    approaching = sum(
        1
        for inv in serialized_invs
        if inv.status not in ("submitted", "cancelled")
        and inv.days_until_deadline is not None
        and 0 <= inv.days_until_deadline <= 14
    )

    return RecommendationDashboardOverviewResponse(
        applicant_pathway=pathway,
        email_status=EmailProviderStatusSchema(**email_diag),
        recommendation_types=[
            RecommenderTypeDescriptorSchema(
                id=rt["id"],
                label_key=rt["label_key"],
                default_label=rt["default_label"],
                is_pathway_priority=(pathway in rt["priority_for"]),
            )
            for rt in ordered_types
        ],
        recommenders=[_serialize_recommender_item(db, r) for r in rec_rows],
        invitations=serialized_invs,
        assignments=serialized_assigns,
        approaching_deadlines_count=approaching,
    )


@router.post(
    "/recommendations/recommenders",
    response_model=RecommenderDirectoryItemSchema,
    status_code=status.HTTP_201_CREATED,
    tags=["Recommendations"],
)
def create_student_recommender_entry(
    payload: RecommenderDirectoryCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile, _ = _require_owned_profile(db, current_user)
    if payload.institution_id:
        inst = db.query(Institution).filter(Institution.id == payload.institution_id).first()
        if not inst:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Associated institution not found.")

    rec = StudentRecommender(
        profile_id=profile.id,
        recommender_type=payload.recommender_type.strip()[:40],
        full_name=payload.full_name.strip()[:200],
        email=str(payload.email).strip().lower(),
        institution_or_organization=(payload.institution_or_organization or "").strip()[:300] or None,
        title_or_subject=(payload.title_or_subject or "").strip()[:200] or None,
        relationship_description=(payload.relationship_description or "").strip()[:300] or None,
        institution_id=payload.institution_id,
        phone=(payload.phone or "").strip()[:40] or None,
        years_known=payload.years_known,
        invitation_status="not_requested",
        notes=(payload.notes or "").strip()[:2000] or None,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return _serialize_recommender_item(db, rec)


def _get_owned_recommender(db: Session, profile: StudentProfile, recommender_id: UUID) -> StudentRecommender:
    rec = db.query(StudentRecommender).filter(StudentRecommender.id == recommender_id).first()
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recommender not found.")
    if rec.profile_id != profile.id:
        log_security_event(
            "rec_cross_user_blocked",
            "blocked",
            actor_user_id=str(profile.user_id),
            resource_type="student_recommender",
            resource_id=str(recommender_id),
        )
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to another student's recommender.")
    return rec


def _get_owned_invitation(db: Session, profile: StudentProfile, invitation_id: UUID) -> RecommenderInvitation:
    inv = db.query(RecommenderInvitation).filter(RecommenderInvitation.id == invitation_id).first()
    if not inv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recommendation invitation not found.")
    if inv.profile_id != profile.id:
        log_security_event(
            "rec_invite_cross_user_blocked",
            "blocked",
            actor_user_id=str(profile.user_id),
            resource_type="recommender_invitation",
            resource_id=str(invitation_id),
        )
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to another student's invitation.")
    return inv


@router.post("/recommendations/invitations", tags=["Recommendations"])
def create_recommendation_invitation(
    payload: RecommendationInvitationCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Creates a scoped recommender invitation and dispatches an email via the configured
    transactional provider.
    IMPORTANT: If `EMAIL_PROVIDER` is unconfigured (`none`) or delivery fails, persists
    `status='delivery_failed'` and returns HTTP 503 with exact configuration diagnostics —
    NEVER falsely claiming an invitation email was sent!
    """
    profile, pathway = _require_owned_profile(db, current_user)
    rec = _get_owned_recommender(db, profile, payload.recommender_id)
    if not rec.email or "@" not in rec.email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A valid recommender email address is required before sending an invitation.",
        )

    allowed_type_ids = {
        rt["id"] for rt in RECOMMENDATION_TYPES_CATALOG if pathway in rt["allowed_pathways"]
    }
    rec_type = (payload.recommendation_type or "academic_teacher").strip().lower()
    if rec_type not in allowed_type_ids:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Recommendation type '{rec_type}' is not valid for the '{pathway}' applicant pathway.",
        )

    target_app: Optional[Application] = None
    target_inst: Optional[Institution] = None
    if payload.application_id:
        target_app = db.query(Application).filter(Application.id == payload.application_id).first()
        if not target_app:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target application not found.")
        if target_app.profile_id != profile.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to another student's application.")
        if target_app.applicant_type != pathway:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot create a cross-pathway recommendation.")
        if is_application_snapshot_locked(target_app):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Submitted applications are permanently locked; cannot create new recommendation invitations on a submitted application.",
            )
        target_inst = target_app.institution

    # Prevent duplicate active pending invitation to the same recommender for the same scope
    dup_q = db.query(RecommenderInvitation).filter(
        RecommenderInvitation.profile_id == profile.id,
        RecommenderInvitation.recommender_id == rec.id,
        RecommenderInvitation.recommendation_type == rec_type,
        RecommenderInvitation.status.in_(["invitation_pending", "invitation_accepted", "in_progress"]),
    )
    if target_app:
        dup_q = dup_q.filter(RecommenderInvitation.application_id == target_app.id)
    else:
        dup_q = dup_q.filter(RecommenderInvitation.application_id.is_(None))
    if dup_q.first() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An active recommendation invitation already exists for this recommender. Use Resend if needed.",
        )

    now = datetime.now(timezone.utc)
    raw_token = secrets.token_urlsafe(32)
    expires_at = now + timedelta(days=int(payload.expires_in_days))

    inv = RecommenderInvitation(
        profile_id=profile.id,
        owner_user_id=current_user.id,
        recommender_id=rec.id,
        application_id=target_app.id if target_app else None,
        applicant_pathway=pathway,
        recommendation_type=rec_type,
        purpose_note=(payload.purpose_note or "").strip()[:2000] or None,
        allow_reuse=bool(payload.allow_reuse),
        is_confidential=bool(payload.is_confidential),
        student_waived_right_of_access=bool(payload.student_waived_right_of_access or payload.is_confidential),
        token_hash=_hash_token(raw_token),
        status="not_requested",
        email_delivery_status="not_attempted",
        deadline_date=payload.deadline_date,
        expires_at=expires_at,
    )
    db.add(inv)
    db.flush()
    db.add(
        RecommendationStatusHistory(
            invitation_id=inv.id,
            from_status=None,
            to_status="not_requested",
            actor_type="student",
            note="Recommendation request initialized.",
        )
    )

    if target_app:
        existing_ar = (
            db.query(ApplicationRecommendation)
            .filter(
                ApplicationRecommendation.application_id == target_app.id,
                ApplicationRecommendation.recommender_id == rec.id,
            )
            .first()
        )
        if existing_ar:
            existing_ar.invitation_id = inv.id
            existing_ar.requirement_role = rec_type
            existing_ar.is_confidential = inv.is_confidential
            existing_ar.student_waived_right_of_access = inv.student_waived_right_of_access
            existing_ar.deadline_date = payload.deadline_date
            existing_ar.allow_reuse = inv.allow_reuse
        else:
            db.add(
                ApplicationRecommendation(
                    profile_id=profile.id,
                    application_id=target_app.id,
                    recommender_id=rec.id,
                    invitation_id=inv.id,
                    requirement_role=rec_type,
                    status="planned",
                    delivery_mode="uniglobe_recommender_portal",
                    is_confidential=inv.is_confidential,
                    student_waived_right_of_access=inv.student_waived_right_of_access,
                    deadline_date=payload.deadline_date,
                    allow_reuse=inv.allow_reuse,
                )
            )

    if not payload.send_now:
        db.commit()
        db.refresh(inv)
        return _serialize_invitation_for_student(inv, [], date.today())

    student_name = f"{(profile.first_name or '').strip()} {(profile.last_name or '').strip()}".strip() or current_user.email
    purpose_desc = (
        f"{rec_type.replace('_', ' ').title()} for {target_inst.official_name}"
        if target_inst
        else f"Reusable {rec_type.replace('_', ' ').title()} ({'Transfer' if pathway == 'transfer' else 'First-Year'} Applications)"
    )
    email_diag = inspect_email_provider_status()
    inv.email_provider = email_diag["provider"]

    dispatched, deliv_status, err_reason = send_recommender_invitation_email(
        to_email=rec.email,
        raw_token=raw_token,
        student_name=student_name,
        recommender_name=rec.full_name,
        purpose_description=purpose_desc,
        expires_at=expires_at,
        preferred_language=current_user.preferred_language or "en-US",
        custom_note=inv.purpose_note,
        actor_user_id=str(current_user.id),
    )

    inv.email_delivery_status = deliv_status
    inv.email_delivery_error = err_reason
    if dispatched:
        inv.sent_at = now
        rec.last_invited_at = now
        _record_rec_status_change(
            db,
            inv,
            "invitation_pending",
            "student",
            f"Invitation email dispatched via {inv.email_provider}.",
        )
        db.commit()
        db.refresh(inv)
        assigns = (
            db.query(ApplicationRecommendation)
            .filter(ApplicationRecommendation.invitation_id == inv.id)
            .all()
        )
        return JSONResponse(
            status_code=status.HTTP_201_CREATED,
            content=_serialize_invitation_for_student(inv, assigns, date.today()).model_dump(mode="json"),
        )

    # Delivery unavailable or failed: persist `delivery_failed` honestly and return HTTP 503!
    _record_rec_status_change(
        db,
        inv,
        "delivery_failed",
        "system",
        err_reason or "Transactional email provider unavailable; invitation email was NOT sent.",
    )
    db.commit()
    db.refresh(inv)
    assigns = (
        db.query(ApplicationRecommendation)
        .filter(ApplicationRecommendation.invitation_id == inv.id)
        .all()
    )
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={
            "detail": err_reason or "Email delivery is unavailable; invitation was not sent.",
            "code": "email_delivery_unavailable",
            "email_dispatched": False,
            "invitation": _serialize_invitation_for_student(inv, assigns, date.today()).model_dump(mode="json"),
        },
    )


@router.post("/recommendations/invitations/{invitation_id}/resend", tags=["Recommendations"])
def resend_recommendation_invitation(
    invitation_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile, pathway = _require_owned_profile(db, current_user)
    inv = _get_owned_invitation(db, profile, invitation_id)

    if inv.status == "submitted":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Recommendation has already been submitted and cannot be re-invited.",
        )
    if inv.status == "cancelled":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cancelled invitations cannot be resent; create a new invitation instead.",
        )

    rec = inv.recommender
    if not rec or not rec.email:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Recommender email is missing.")

    now = datetime.now(timezone.utc)
    if (
        inv.email_delivery_status == "sent"
        and inv.last_resent_at
        and (now - (inv.last_resent_at if inv.last_resent_at.tzinfo else inv.last_resent_at.replace(tzinfo=timezone.utc))).total_seconds() < 15
    ):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Invitation was just resent moments ago. Please wait a few seconds before resending again.",
        )

    raw_token = secrets.token_urlsafe(32)
    inv.token_hash = _hash_token(raw_token)
    inv.expires_at = now + timedelta(days=30)

    email_diag = inspect_email_provider_status()
    inv.email_provider = email_diag["provider"]
    student_name = f"{(profile.first_name or '').strip()} {(profile.last_name or '').strip()}".strip() or current_user.email
    target_inst = inv.application.institution if inv.application else None
    purpose_desc = (
        f"{inv.recommendation_type.replace('_', ' ').title()} for {target_inst.official_name}"
        if target_inst
        else f"Reusable {inv.recommendation_type.replace('_', ' ').title()} ({'Transfer' if pathway == 'transfer' else 'First-Year'} Applications)"
    )

    dispatched, deliv_status, err_reason = send_recommender_invitation_email(
        to_email=rec.email,
        raw_token=raw_token,
        student_name=student_name,
        recommender_name=rec.full_name,
        purpose_description=purpose_desc,
        expires_at=inv.expires_at,
        preferred_language=current_user.preferred_language or "en-US",
        custom_note=inv.purpose_note,
        actor_user_id=str(current_user.id),
    )

    inv.email_delivery_status = deliv_status
    inv.email_delivery_error = err_reason
    if dispatched:
        inv.sent_at = inv.sent_at or now
        inv.last_resent_at = now
        rec.last_invited_at = now
        next_state = inv.status if inv.status in ("invitation_accepted", "in_progress") else "invitation_pending"
        _record_rec_status_change(
            db,
            inv,
            next_state,
            "student",
            f"Invitation resent via {inv.email_provider} with rotated secure link.",
        )
        db.commit()
        db.refresh(inv)
        assigns = (
            db.query(ApplicationRecommendation)
            .filter(ApplicationRecommendation.invitation_id == inv.id)
            .all()
        )
        return _serialize_invitation_for_student(inv, assigns, date.today())

    _record_rec_status_change(
        db,
        inv,
        "delivery_failed",
        "system",
        err_reason or "Resend failed: email provider unavailable.",
    )
    db.commit()
    db.refresh(inv)
    assigns = (
        db.query(ApplicationRecommendation)
        .filter(ApplicationRecommendation.invitation_id == inv.id)
        .all()
    )
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={
            "detail": err_reason or "Email delivery is unavailable; invitation was not resent.",
            "code": "email_delivery_unavailable",
            "email_dispatched": False,
            "invitation": _serialize_invitation_for_student(inv, assigns, date.today()).model_dump(mode="json"),
        },
    )


@router.post(
    "/recommendations/invitations/{invitation_id}/cancel",
    response_model=RecommendationInvitationItemSchema,
    tags=["Recommendations"],
)
def cancel_recommendation_invitation(
    invitation_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile, _ = _require_owned_profile(db, current_user)
    inv = _get_owned_invitation(db, profile, invitation_id)
    if inv.status == "submitted":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Submitted recommendations are sealed and cannot be cancelled.",
        )
    if inv.status != "cancelled":
        inv.cancelled_at = datetime.now(timezone.utc)
        _record_rec_status_change(
            db,
            inv,
            "cancelled",
            "student",
            "Invitation revoked by student; portal token invalidated.",
        )
        db.commit()
        db.refresh(inv)

    assigns = (
        db.query(ApplicationRecommendation)
        .filter(ApplicationRecommendation.invitation_id == inv.id)
        .all()
    )
    return _serialize_invitation_for_student(inv, assigns, date.today())


@router.delete("/recommendations/invitations/{invitation_id}", tags=["Recommendations"])
def delete_unused_recommendation_invitation(
    invitation_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile, _ = _require_owned_profile(db, current_user)
    inv = _get_owned_invitation(db, profile, invitation_id)
    if inv.status == "submitted" or inv.submission is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Submitted recommendations cannot be deleted.",
        )
    db.delete(inv)
    db.commit()
    return {"deleted": True, "invitation_id": str(invitation_id)}


@router.get(
    "/recommendations/invitations/{invitation_id}",
    response_model=RecommendationInvitationItemSchema,
    tags=["Recommendations"],
)
def get_recommendation_invitation_status(
    invitation_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile, _ = _require_owned_profile(db, current_user)
    inv = _get_owned_invitation(db, profile, invitation_id)
    _check_auto_expire(db, inv)
    assigns = (
        db.query(ApplicationRecommendation)
        .filter(ApplicationRecommendation.invitation_id == inv.id)
        .all()
    )
    return _serialize_invitation_for_student(inv, assigns, date.today())


@router.get("/recommendations/invitations/{invitation_id}/submission-content", tags=["Recommendations"])
def get_recommendation_submission_content_guarded(
    invitation_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Strictly enforces confidentiality: whenever `is_confidential` is True or any assigned
    institution requires confidential recommendations, denies student read access (`HTTP 403`).
    """
    profile, _ = _require_owned_profile(db, current_user)
    inv = _get_owned_invitation(db, profile, invitation_id)
    assigns = (
        db.query(ApplicationRecommendation)
        .filter(ApplicationRecommendation.invitation_id == inv.id)
        .all()
    )
    if _is_effectively_confidential(inv, assigns) or (inv.submission and inv.submission.is_confidential):
        log_security_event(
            "confidential_recommendation_student_read_blocked",
            "blocked",
            actor_user_id=str(current_user.id),
            resource_type="recommender_invitation",
            resource_id=str(inv.id),
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: this recommendation is confidential and sealed from student inspection.",
        )
    if not inv.submission:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No recommendation has been submitted yet.")
    return {
        "invitation_id": str(inv.id),
        "is_confidential": False,
        "submission_method": inv.submission.submission_method,
        "recommender_name": inv.submission.recommender_name,
        "letter_text": inv.submission.letter_text,
        "submitted_at": inv.submission.submitted_at.isoformat(),
    }


@router.patch("/recommendations/invitations/{invitation_id}/submission-content", tags=["Recommendations"])
def reject_student_edit_of_recommendation(
    invitation_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    log_security_event(
        "recommendation_student_edit_blocked",
        "blocked",
        actor_user_id=str(current_user.id),
        resource_type="recommender_invitation",
        resource_id=str(invitation_id),
    )
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Students are strictly prohibited from editing recommender submissions.",
    )


@router.post(
    "/recommendations/assignments",
    response_model=RecommendationAssignmentSummarySchema,
    status_code=status.HTTP_201_CREATED,
    tags=["Recommendations"],
)
def assign_recommendation_to_application(
    payload: RecommendationAssignRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Assigns an invitation/recommendation to an eligible application workspace.
    Checks:
    - Student ownership of both invitation and application.
    - Pathway separation (`first_year` vs `transfer`).
    - Submission lock (`HTTP 409` if application is already submitted).
    - Reusability policy (`allow_reuse` + institutional `InstitutionRequirement` notes).
    - Confidentiality compatibility (a non-confidential letter cannot satisfy an institution
      requiring a confidential recommendation!).
    """
    profile, pathway = _require_owned_profile(db, current_user)
    inv = _get_owned_invitation(db, profile, payload.invitation_id)
    app = db.query(Application).filter(Application.id == payload.application_id).first()
    if not app:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application workspace not found.")
    if app.profile_id != profile.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to another student's application.")
    if app.applicant_type != inv.applicant_pathway or app.applicant_type != pathway:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-pathway recommendation assignment is prohibited.",
        )
    if is_application_snapshot_locked(app):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Submitted applications are permanently locked.",
        )
    if inv.status in ("cancelled", "expired"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot assign a {inv.status} recommendation invitation.",
        )

    # Check institutional requirement constraints (reusability & confidentiality)
    inst_reqs = (
        db.query(InstitutionRequirement)
        .filter(
            InstitutionRequirement.institution_id == app.institution_id,
            InstitutionRequirement.is_current == True,  # noqa: E712
            InstitutionRequirement.applicant_type.in_([app.applicant_type, "all"]),
        )
        .all()
    )
    inst_prohibits_reuse = any(
        "non-reusable" in ((r.institution_specific_notes or "").lower())
        or "institution-specific letter required" in ((r.institution_specific_notes or "").lower())
        for r in inst_reqs
    )
    inst_requires_confidential = payload.require_confidential or any(
        "confidential" in ((r.institution_specific_notes or "").lower())
        or "recommend" in ((r.title_override or "").lower())
        for r in inst_reqs
    )

    if inst_requires_confidential and not inv.is_confidential:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This university requires a confidential recommendation, so a non-confidential request cannot be assigned.",
        )

    other_assigns = (
        db.query(ApplicationRecommendation)
        .filter(
            ApplicationRecommendation.invitation_id == inv.id,
            ApplicationRecommendation.application_id != app.id,
        )
        .count()
    )
    if other_assigns > 0 and (not inv.allow_reuse or inst_prohibits_reuse):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This recommendation is restricted to a single university and cannot be reused across multiple applications.",
        )

    is_submitted = inv.status == "submitted" and inv.submission is not None
    mapped_status = "submitted_to_portal" if is_submitted else (
        "in_progress" if inv.status in ("invitation_accepted", "in_progress") else "invited"
    )
    now = datetime.now(timezone.utc)

    existing = (
        db.query(ApplicationRecommendation)
        .filter(
            ApplicationRecommendation.application_id == app.id,
            ApplicationRecommendation.recommender_id == inv.recommender_id,
        )
        .first()
    )
    if existing:
        existing.invitation_id = inv.id
        existing.submission_id = inv.submission.id if inv.submission else None
        existing.requirement_role = payload.requirement_role
        existing.status = mapped_status
        existing.delivery_mode = "uniglobe_recommender_portal"
        existing.is_confidential = bool(inv.is_confidential or inst_requires_confidential)
        existing.student_waived_right_of_access = bool(inv.student_waived_right_of_access or existing.is_confidential)
        existing.deadline_date = payload.deadline_date or inv.deadline_date
        existing.allow_reuse = bool(inv.allow_reuse and not inst_prohibits_reuse)
        if is_submitted:
            existing.submitted_via_uniglobe = True
            existing.completed_at = inv.submitted_at or now
        ar = existing
    else:
        ar = ApplicationRecommendation(
            profile_id=profile.id,
            application_id=app.id,
            recommender_id=inv.recommender_id,
            invitation_id=inv.id,
            submission_id=inv.submission.id if inv.submission else None,
            requirement_role=payload.requirement_role,
            status=mapped_status,
            delivery_mode="uniglobe_recommender_portal",
            requested_at=inv.sent_at or now,
            completed_at=(inv.submitted_at or now) if is_submitted else None,
            is_confidential=bool(inv.is_confidential or inst_requires_confidential),
            student_waived_right_of_access=bool(inv.student_waived_right_of_access or inst_requires_confidential),
            submitted_via_uniglobe=is_submitted,
            deadline_date=payload.deadline_date or inv.deadline_date,
            allow_reuse=bool(inv.allow_reuse and not inst_prohibits_reuse),
        )
        db.add(ar)

    if is_submitted:
        rec_reqs = (
            db.query(ApplicationRequirementStatus)
            .filter(ApplicationRequirementStatus.application_id == app.id)
            .all()
        )
        for rr in rec_reqs:
            if "recommend" in (rr.title or "").lower() and rr.status != "completed":
                rr.status = "completed"
                rr.updated_at = now
                break

    db.commit()
    from app.services.application_requirements_engine import sync_mutable_application_readiness

    sync_mutable_application_readiness(db, app, profile)
    db.refresh(ar)
    return _serialize_assignment(ar, date.today())


# ============================================================================
# SCOPED RECOMMENDER PORTAL ENDPOINTS (TOKEN-AUTHENTICATED, ZERO PROFILE LEAKAGE)
# ============================================================================

def _resolve_active_portal_invitation(
    db: Session,
    token: str,
    *,
    allow_already_submitted: bool = False,
) -> RecommenderInvitation:
    clean = (token or "").strip()
    if len(clean) < 20:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invalid recommendation invitation link.")

    th = _hash_token(clean)
    inv = db.query(RecommenderInvitation).filter(RecommenderInvitation.token_hash == th).first()
    if not inv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invalid recommendation invitation link.")

    if inv.status == "cancelled":
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="This recommendation invitation was cancelled by the applicant.",
        )

    if _check_auto_expire(db, inv):
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="This recommendation invitation link has expired.",
        )

    if not allow_already_submitted and (inv.status == "submitted" or inv.submission is not None):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This recommendation has already been submitted and sealed.",
        )
    return inv


def _build_portal_scoped_view(db: Session, inv: RecommenderInvitation) -> RecommenderPortalScopedViewSchema:
    profile = db.query(StudentProfile).filter(StudentProfile.id == inv.profile_id).first()
    student_name = (
        f"{(profile.first_name or '').strip()} {(profile.last_name or '').strip()}".strip()
        if profile
        else "Applicant"
    ) or "Applicant"
    rec = inv.recommender
    inst_name = (
        inv.application.institution.official_name
        if (inv.application and inv.application.institution)
        else None
    )
    vault_ready, vault_reason = is_production_document_vault_ready()
    already_sub = inv.status == "submitted" or inv.submission is not None

    return RecommenderPortalScopedViewSchema(
        invitation_id=inv.id,
        student_display_name=student_name,
        applicant_pathway=inv.applicant_pathway,
        target_institution_name=inst_name,
        recommendation_type=inv.recommendation_type,
        purpose_note=inv.purpose_note,
        recommender_name=rec.full_name if rec else "Recommender",
        recommender_title=rec.title_or_subject if rec else None,
        recommender_organization=rec.institution_or_organization if rec else None,
        expected_relationship=rec.relationship_description if rec else None,
        is_confidential=bool(inv.is_confidential),
        student_waived_right_of_access=bool(inv.student_waived_right_of_access),
        allow_reuse=bool(inv.allow_reuse),
        status=inv.status,
        deadline_date=inv.deadline_date,
        expires_at=inv.expires_at,
        uploads_enabled=vault_ready,
        upload_guard_notice=None if vault_ready else vault_reason,
        already_submitted=already_sub,
        submitted_at=inv.submitted_at,
        confirmation_code=inv.submission.confirmation_code if inv.submission else None,
        # Never re-expose letter text once sealed!
        draft_relationship_confirmed=False if already_sub else bool(inv.draft_relationship_confirmed),
        draft_relationship_details=None if already_sub else inv.draft_relationship_details,
        draft_letter_text=None if already_sub else inv.draft_letter_text,
        draft_recommender_signature=None if already_sub else inv.draft_recommender_signature,
    )


@router.get(
    "/recommendations/portal/{token}",
    response_model=RecommenderPortalScopedViewSchema,
    tags=["Recommender Portal"],
)
def inspect_scoped_recommendation_invitation(
    token: str,
    db: Session = Depends(get_db),
):
    """
    Scoped validation endpoint: opening the link NEVER marks the recommendation submitted
    or accepted, and exposes ONLY the minimal request details needed by this recommender.
    """
    inv = _resolve_active_portal_invitation(db, token, allow_already_submitted=True)
    return _build_portal_scoped_view(db, inv)


@router.post(
    "/recommendations/portal/{token}/accept",
    response_model=RecommenderPortalScopedViewSchema,
    tags=["Recommender Portal"],
)
def accept_scoped_recommendation_invitation(
    token: str,
    payload: RecommenderPortalAcceptRequest,
    db: Session = Depends(get_db),
):
    if not payload.confirm_identity:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please confirm your identity as the invited recommender.",
        )
    inv = _resolve_active_portal_invitation(db, token, allow_already_submitted=False)
    now = datetime.now(timezone.utc)
    inv.accepted_at = inv.accepted_at or now
    inv.draft_relationship_confirmed = True
    inv.draft_relationship_details = payload.confirmed_relationship.strip()[:400]
    if inv.status in ("not_requested", "invitation_pending", "delivery_failed"):
        _record_rec_status_change(
            db,
            inv,
            "invitation_accepted",
            "recommender",
            "Recommender verified identity and confirmed relationship with applicant.",
        )
    db.commit()
    db.refresh(inv)
    return _build_portal_scoped_view(db, inv)


@router.patch(
    "/recommendations/portal/{token}/draft",
    response_model=RecommenderPortalScopedViewSchema,
    tags=["Recommender Portal"],
)
def save_scoped_recommendation_draft(
    token: str,
    payload: RecommenderPortalDraftSaveRequest,
    db: Session = Depends(get_db),
):
    inv = _resolve_active_portal_invitation(db, token, allow_already_submitted=False)
    if payload.confirmed_relationship is not None:
        inv.draft_relationship_details = payload.confirmed_relationship.strip()[:400] or None
        if inv.draft_relationship_details:
            inv.draft_relationship_confirmed = True
    if payload.letter_text is not None:
        inv.draft_letter_text = payload.letter_text[:25000]
    if payload.recommender_signature is not None:
        inv.draft_recommender_signature = payload.recommender_signature.strip()[:200] or None

    if inv.status in ("not_requested", "invitation_pending", "invitation_accepted", "delivery_failed"):
        _record_rec_status_change(
            db,
            inv,
            "in_progress",
            "recommender",
            "Recommender saved recommendation draft.",
        )
    else:
        inv.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(inv)
    return _build_portal_scoped_view(db, inv)


def _finalize_recommendation_submission(
    *,
    db: Session,
    inv: RecommenderInvitation,
    submission_method: str,
    confirmed_relationship: str,
    recommender_title: Optional[str],
    recommender_organization: Optional[str],
    recommender_signature: str,
    letter_text: Optional[str],
    uploaded_meta: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    now = datetime.now(timezone.utc)
    rec = inv.recommender
    conf_code = f"UG-REC-{uuid.uuid4().hex[:10].upper()}"

    sub = RecommendationSubmission(
        invitation_id=inv.id,
        recommender_id=inv.recommender_id,
        profile_id=inv.profile_id,
        submission_method=submission_method,
        confirmed_relationship=confirmed_relationship.strip()[:400],
        recommender_name=(rec.full_name if rec else recommender_signature).strip()[:200],
        recommender_title=(recommender_title or (rec.title_or_subject if rec else "") or "").strip()[:200] or None,
        recommender_organization=(
            recommender_organization or (rec.institution_or_organization if rec else "") or ""
        ).strip()[:300]
        or None,
        recommender_signature=recommender_signature.strip()[:200],
        letter_text=letter_text.strip() if (letter_text and letter_text.strip()) else None,
        uploaded_original_filename=uploaded_meta.get("safe_filename") if uploaded_meta else None,
        uploaded_mime_type=uploaded_meta.get("mime_type") if uploaded_meta else None,
        uploaded_size_bytes=uploaded_meta.get("file_size_bytes") if uploaded_meta else None,
        uploaded_sha256=uploaded_meta.get("file_sha256") if uploaded_meta else None,
        uploaded_storage_backend=uploaded_meta.get("storage_backend") if uploaded_meta else None,
        uploaded_storage_key=uploaded_meta.get("storage_key") if uploaded_meta else None,
        uploaded_storage_path=uploaded_meta.get("storage_path") if uploaded_meta else None,
        uploaded_is_encrypted=bool(uploaded_meta.get("is_encrypted")) if uploaded_meta else False,
        uploaded_scan_status=uploaded_meta.get("scan_status") if uploaded_meta else None,
        uploaded_scan_engine=uploaded_meta.get("scan_engine") if uploaded_meta else None,
        is_confidential=bool(inv.is_confidential),
        confirmation_code=conf_code,
        submitted_at=now,
    )
    db.add(sub)
    db.flush()

    # Wipe pre-submission draft columns and seal invitation
    inv.accepted_at = inv.accepted_at or now
    inv.submitted_at = now
    inv.draft_letter_text = None
    _record_rec_status_change(
        db,
        inv,
        "submitted",
        "recommender",
        f"Recommendation submitted ({submission_method}) with confirmation {conf_code}.",
    )

    # Propagate sealed submission status to all linked ApplicationRecommendation rows
    linked_ars = (
        db.query(ApplicationRecommendation)
        .filter(ApplicationRecommendation.invitation_id == inv.id)
        .all()
    )
    for ar in linked_ars:
        ar.submission_id = sub.id
        ar.status = "submitted_to_portal"
        ar.submitted_via_uniglobe = True
        ar.completed_at = now
        ar.recommender_signature = sub.recommender_signature
        if sub.letter_text and not sub.is_confidential:
            ar.confidential_letter_text = sub.letter_text
        app_reqs = (
            db.query(ApplicationRequirementStatus)
            .filter(ApplicationRequirementStatus.application_id == ar.application_id)
            .all()
        )
        for rr in app_reqs:
            if "recommend" in (rr.title or "").lower() and rr.status != "completed":
                rr.status = "completed"
                rr.updated_at = now
                break

    db.commit()
    from app.services.application_requirements_engine import sync_mutable_application_readiness

    inv_profile = db.query(StudentProfile).filter(StudentProfile.id == inv.profile_id).first()
    if inv_profile:
        for ar in linked_ars:
            ar_app = db.query(Application).filter(Application.id == ar.application_id).first()
            if ar_app and not is_application_snapshot_locked(ar_app):
                sync_mutable_application_readiness(db, ar_app, inv_profile)
    log_security_event(
        "recommender_portal_submitted",
        "submitted",
        resource_type="recommender_invitation",
        resource_id=str(inv.id),
        details={"method": submission_method, "is_confidential": sub.is_confidential},
    )
    return {
        "invitation_id": str(inv.id),
        "status": "submitted",
        "submission_method": submission_method,
        "confirmation_code": conf_code,
        "submitted_at": now.isoformat(),
        "is_confidential": sub.is_confidential,
    }


@router.post("/recommendations/portal/{token}/submit", tags=["Recommender Portal"])
def submit_written_recommendation_via_portal(
    token: str,
    payload: RecommenderPortalWrittenSubmitRequest,
    db: Session = Depends(get_db),
):
    if not payload.confirm_original_authorship:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Recommender must confirm original authorship before submitting.",
        )
    inv = _resolve_active_portal_invitation(db, token, allow_already_submitted=False)
    return _finalize_recommendation_submission(
        db=db,
        inv=inv,
        submission_method="written",
        confirmed_relationship=payload.confirmed_relationship,
        recommender_title=payload.recommender_title,
        recommender_organization=payload.recommender_organization,
        recommender_signature=payload.recommender_signature,
        letter_text=payload.letter_text,
        uploaded_meta=None,
    )


@router.post("/recommendations/portal/{token}/submit-upload", tags=["Recommender Portal"])
async def submit_uploaded_recommendation_letter_via_portal(
    token: str,
    file: UploadFile = File(...),
    confirmed_relationship: str = Form(...),
    recommender_signature: str = Form(...),
    confirm_original_authorship: bool = Form(...),
    letter_text: Optional[str] = Form(None),
    recommender_title: Optional[str] = Form(None),
    recommender_organization: Optional[str] = Form(None),
    db: Session = Depends(get_db),
):
    """
    Method B: Uploaded Recommendation Letter (PDF / DOCX / TXT) with optional written text.
    Validates file signature, stores privately under isolated `recommender_letters/` namespace
    (never visible in the student's `Document` vault!), and scans for malware before accepting.
    """
    if not confirm_original_authorship:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Recommender must confirm original authorship before submitting.",
        )
    if len((confirmed_relationship or "").strip()) < 3:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please confirm your academic or professional relationship with the student.",
        )
    if len((recommender_signature or "").strip()) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Electronic signature is required.",
        )

    vault_ready, vault_reason = is_production_document_vault_ready()
    if not vault_ready:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=vault_reason)

    inv = _resolve_active_portal_invitation(db, token, allow_already_submitted=False)
    ingested = await DocumentVaultService.validate_and_ingest_file(
        f"recommender_letters_{inv.profile_id}",
        file,
        async_scan=False,
    )
    if ingested["scan_status"] != "scan_clean":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                "Uploaded recommendation file failed security scanning "
                f"(status='{ingested['scan_status']}') and was rejected."
            ),
        )

    method = "written_and_uploaded" if (letter_text and len(letter_text.strip()) >= 20) else "uploaded"
    return _finalize_recommendation_submission(
        db=db,
        inv=inv,
        submission_method=method,
        confirmed_relationship=confirmed_relationship,
        recommender_title=recommender_title,
        recommender_organization=recommender_organization,
        recommender_signature=recommender_signature,
        letter_text=letter_text,
        uploaded_meta=ingested,
    )
