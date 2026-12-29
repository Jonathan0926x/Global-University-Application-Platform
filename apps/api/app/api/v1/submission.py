"""
Native University Application Builder, Confidential Recommender Portal,
Provider-Independent Submission Lifecycle, and University Integration Directory API
(Parts B, C, D, E, F, G).
"""

from datetime import date, datetime, timedelta, timezone
import hashlib
import secrets
import uuid
from typing import Any, Dict, List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.api.deps import (
    VALID_STUDENT_PATHWAYS,
    ensure_pathway_subprofile,
    get_current_user,
    get_effective_student_pathway,
    require_admin_claims,
)
from app.config import settings
from app.core.auth_provider import UserClaims
from app.core.security_logging import log_security_event
from app.database import get_db
from app.models.application import Application
from app.models.institution import Institution
from app.models.profile import FirstYearProfile, StudentProfile, TransferProfile
from app.models.submission import (
    ApplicationSubmissionAttempt,
    ApplicationSubmissionReceipt,
    UniversitySubmissionIntegration,
    VALID_INTEGRATION_STATUSES,
    VALID_PROVIDER_CATEGORIES,
)
from app.models.user import User
from app.models.workspace import (
    ApplicationDocumentLink,
    ApplicationQuestionPrompt,
    ApplicationRecommendation,
    StudentDocumentRecord,
    StudentEssay,
    StudentQuestionResponse,
    StudentRecommender,
)
from app.schemas.submission import (
    ApplicationSubmitRequest,
    ApplicationSubmitResponse,
    BuilderConfirmReviewRequest,
    BuilderDraftPatchRequest,
    BuilderValidationReport,
    ExternalSelfReportSubmitRequest,
    RecommenderInviteRequest,
    RecommenderInviteResponse,
    RecommenderPortalPublicView,
    RecommenderPortalSubmitRequest,
    SubmissionAttemptSchema,
    SubmissionReceiptSchema,
    UniversityIntegrationAdminUpsertRequest,
    UniversityIntegrationSchema,
)
from app.schemas.profile import (
    ApplicationProfileSnapshotResponse,
    ApproveApplicationProfileSnapshotRequest,
)
from app.services.document_vault import is_production_document_vault_ready
from app.services.profile_completion_engine import (
    build_master_profile_snapshot,
    freeze_application_snapshot_on_submit,
    is_application_snapshot_locked,
)
from app.services.routing_engine import record_status_transition, resolve_institution_routing
from app.services.submission_engine import (
    SubmissionContext,
    build_dynamic_questions_for_application,
    ensure_integration_registry_seeded,
    get_status_display_label,
    get_submission_provider,
    is_direct_native_submission_authorized,
    serialize_integration_record,
    validate_application_builder_state,
)

router = APIRouter()


def _hash_invite_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _load_owned_pathway_application(
    db: Session,
    current_user: User,
    application_id: UUID,
) -> tuple[StudentProfile, Application, Institution]:
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == current_user.id).first()
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student profile not found.",
        )

    app = (
        db.query(Application)
        .filter(Application.id == application_id, Application.profile_id == profile.id)
        .first()
    )
    if not app:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Application workspace not found.",
        )

    if current_user.role == "student":
        account_pathway = get_effective_student_pathway(db, current_user)
        if account_pathway not in VALID_STUDENT_PATHWAYS or account_pathway != app.applicant_type:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"Pathway isolation enforced: your '{account_pathway}' account cannot open or submit "
                    f"a '{app.applicant_type}' application builder."
                ),
            )

    inst = db.query(Institution).filter(Institution.id == app.institution_id).first()
    if not inst:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Target institution not found.",
        )

    ensure_pathway_subprofile(db, profile, app.applicant_type)
    return profile, app, inst


def _serialize_receipt(receipt: ApplicationSubmissionReceipt, inst_name: Optional[str] = None) -> SubmissionReceiptSchema:
    return SubmissionReceiptSchema(
        id=receipt.id,
        application_id=receipt.application_id,
        attempt_id=receipt.attempt_id,
        institution_id=receipt.institution_id,
        institution_name=inst_name,
        applicant_type=receipt.applicant_type,
        receipt_number=receipt.receipt_number,
        submission_channel=receipt.submission_channel,
        status_label=receipt.status_label,
        provider_category=receipt.provider_category,
        provider_reference=receipt.provider_reference,
        external_portal_url=receipt.external_portal_url,
        reentry_fields_required=receipt.reentry_fields_required or [],
        sections_summary=receipt.sections_summary or {},
        issued_at=receipt.issued_at,
    )


# ============================================================================
# PART B — UNIFIED 9-SECTION PATHWAY-SEPARATED APPLICATION BUILDER
# ============================================================================

@router.get("/applications/{application_id}/builder", tags=["Native Application Builder"])
def get_application_builder_state(
    application_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    ensure_integration_registry_seeded(db)
    profile, app, inst = _load_owned_pathway_application(db, current_user, application_id)
    pathway = app.applicant_type
    bdata = app.builder_data if isinstance(app.builder_data, dict) else {}
    snap = app.profile_snapshot if isinstance(app.profile_snapshot, dict) else None
    snap_locked = is_application_snapshot_locked(app)

    # When an application has a locked/approved profile_snapshot, serve from that snapshot
    # so subsequent master-profile edits never rewrite submitted or explicitly snapshotted applications.
    snap_pi = (snap.get("personal_info") if snap else None) or {}
    personal_override = ({} if snap_locked else (bdata.get("personal_info") or {}))
    personal_info = {
        "first_name": personal_override.get("first_name")
        or (snap_pi.get("first_name") if snap else None)
        or ("" if snap_locked and snap else (profile.first_name or "")),
        "middle_name": personal_override.get("middle_name")
        or (snap_pi.get("middle_name") if snap else None)
        or ("" if snap_locked and snap else (profile.middle_name or "")),
        "last_name": personal_override.get("last_name")
        or (snap_pi.get("last_name") if snap else None)
        or ("" if snap_locked and snap else (profile.last_name or "")),
        "preferred_first_name": personal_override.get("preferred_first_name")
        or (snap_pi.get("preferred_first_name") if snap else None)
        or ("" if snap_locked and snap else (profile.preferred_first_name or "")),
        "date_of_birth": personal_override.get("date_of_birth")
        or (snap_pi.get("date_of_birth") if snap else None)
        or ("" if snap_locked and snap else (profile.date_of_birth.isoformat() if profile.date_of_birth else "")),
        "email": (snap_pi.get("email") if (snap_locked and snap and snap_pi.get("email")) else current_user.email),
        "phone_number": personal_override.get("phone_number")
        or (snap_pi.get("phone_number") if snap else None)
        or ("" if snap_locked and snap else (profile.phone_number or "")),
        "country_code": (
            personal_override.get("country_code")
            or (snap_pi.get("country_code") if snap else None)
            or ("" if snap_locked and snap else (profile.country_code or ""))
        ).strip(),
        "country_of_residence": (
            personal_override.get("country_of_residence")
            or (snap_pi.get("country_of_residence") if snap else None)
            or ("" if snap_locked and snap else (profile.country_of_residence or ""))
        ).strip(),
        "address_line_1": personal_override.get("address_line_1")
        or (snap_pi.get("address_line_1") if snap else None)
        or ("" if snap_locked and snap else (profile.address_line_1 or "")),
        "city": personal_override.get("city")
        or (snap_pi.get("city") if snap else None)
        or ("" if snap_locked and snap else (profile.city or "")),
        "state_province": personal_override.get("state_province")
        or (snap_pi.get("state_province") if snap else None)
        or ("" if snap_locked and snap else (profile.state_province or "")),
        "postal_code": personal_override.get("postal_code")
        or (snap_pi.get("postal_code") if snap else None)
        or ("" if snap_locked and snap else (profile.postal_code or "")),
        "emergency_contact_name": (bdata.get("personal_info") or {}).get("emergency_contact_name") or "",
        "emergency_contact_relationship": (bdata.get("personal_info") or {}).get("emergency_contact_relationship") or "",
        "emergency_contact_phone": (bdata.get("personal_info") or {}).get("emergency_contact_phone") or "",
    }

    # Section 2: Pathway-Separated Educational History (strictly First-Year OR Transfer, never mixed)
    first_year_education: Optional[Dict[str, Any]] = None
    transfer_education: Optional[Dict[str, Any]] = None

    if pathway == "first_year":
        fy = db.query(FirstYearProfile).filter(FirstYearProfile.profile_id == profile.id).first()
        fy_over = bdata.get("first_year_education") or {}
        sec_enrollments = [
            {
                "id": str(e.id),
                "school_name": e.institution_name_manual,
                "country": (e.institution_country or "").strip(),
                "curriculum": e.degree_type,
                "gpa": float(e.cumulative_gpa) if e.cumulative_gpa is not None else None,
                "gpa_scale": float(e.gpa_scale) if e.gpa_scale is not None else 20.0,
            }
            for e in (profile.enrollments or [])
            if e.enrollment_type in ("secondary", "high_school")
        ]
        first_year_education = {
            "secondary_school_name": fy_over.get("secondary_school_name")
            or (fy.secondary_school_name if fy else "")
            or "",
            "secondary_school_country": (
                fy_over.get("secondary_school_country")
                or (fy.secondary_school_country if fy else profile.country_of_residence)
                or ""
            ).strip(),
            "secondary_school_city": fy_over.get("secondary_school_city")
            or (fy.secondary_school_city if fy else "")
            or "",
            "graduation_date": fy_over.get("graduation_date")
            or (fy.graduation_date.isoformat() if (fy and fy.graduation_date) else ""),
            "high_school_curriculum": fy_over.get("high_school_curriculum")
            or (fy.high_school_curriculum if fy else "")
            or "",
            "examination_system": fy_over.get("examination_system")
            or (fy.examination_system if fy else "")
            or "",
            "predicted_or_final_results": fy_over.get("predicted_or_final_results")
            or (fy.predicted_or_final_results if fy else "")
            or "",
            "secondary_gpa": fy_over.get("secondary_gpa")
            if fy_over.get("secondary_gpa") is not None
            else (float(fy.secondary_gpa) if (fy and fy.secondary_gpa is not None) else None),
            "secondary_gpa_scale": fy_over.get("secondary_gpa_scale")
            if fy_over.get("secondary_gpa_scale") is not None
            else (float(fy.secondary_gpa_scale) if (fy and fy.secondary_gpa_scale is not None) else 20.0),
            "counselor_name": fy_over.get("counselor_name") or (fy.counselor_name if fy else "") or "",
            "counselor_email": fy_over.get("counselor_email") or (fy.counselor_email if fy else "") or "",
            "secondary_enrollments": sec_enrollments,
            "standardized_tests": [
                {
                    "id": str(t.id),
                    "test_type": t.test_type,
                    "total_score": t.total_score,
                    "test_date": t.test_date.isoformat() if t.test_date else None,
                }
                for t in (profile.standardized_tests or [])
            ],
        }
    else:
        tp = db.query(TransferProfile).filter(TransferProfile.profile_id == profile.id).first()
        tr_over = bdata.get("transfer_education") or {}
        col_enrollments = [
            {
                "id": str(e.id),
                "institution_name": e.institution_name_manual,
                "country": (e.institution_country or "").strip(),
                "enrollment_type": e.enrollment_type,
                "gpa": float(e.cumulative_gpa) if e.cumulative_gpa is not None else None,
                "gpa_scale": float(e.gpa_scale) if e.gpa_scale is not None else 4.0,
                "credits_earned": float(e.total_credits_earned) if e.total_credits_earned is not None else 0.0,
                "courses": [
                    {
                        "id": str(c.id),
                        "course_code": c.course_code,
                        "course_name": c.course_name,
                        "credit_hours": float(c.credit_hours) if c.credit_hours is not None else None,
                        "grade": c.grade,
                        "has_syllabus": bool(c.syllabus_document_id or c.description),
                    }
                    for c in (e.courses or [])
                ],
            }
            for e in (profile.enrollments or [])
            if e.enrollment_type in ("community_college", "undergraduate")
        ]
        transfer_education = {
            "current_institution_name": tr_over.get("current_institution_name")
            or (tp.current_institution_name if tp else "")
            or "",
            "current_institution_country": (
                tr_over.get("current_institution_country")
                or (tp.current_institution_country if tp else profile.country_of_residence)
                or ""
            ).strip(),
            "previous_institutions": tr_over.get("previous_institutions")
            if tr_over.get("previous_institutions") is not None
            else (tp.previous_institutions if tp else []),
            "academic_standing": tr_over.get("academic_standing")
            or (tp.academic_standing if tp else "good_standing"),
            "cumulative_college_gpa": tr_over.get("cumulative_college_gpa")
            if tr_over.get("cumulative_college_gpa") is not None
            else (float(tp.cumulative_college_gpa) if (tp and tp.cumulative_college_gpa is not None) else None),
            "gpa_scale": tr_over.get("gpa_scale")
            if tr_over.get("gpa_scale") is not None
            else (float(tp.gpa_scale) if (tp and tp.gpa_scale is not None) else 4.0),
            "earned_credits": tr_over.get("earned_credits")
            if tr_over.get("earned_credits") is not None
            else (float(tp.earned_credits) if (tp and tp.earned_credits is not None) else 0.0),
            "credit_system": tr_over.get("credit_system")
            or (tp.credit_system if tp else "semester_hours"),
            "transcript_status": tr_over.get("transcript_status")
            or (tp.transcript_status if tp else "pending"),
            "syllabus_status": tr_over.get("syllabus_status")
            or (tp.syllabus_status if tp else "not_started"),
            "college_enrollments": col_enrollments,
        }

    if snap and snap.get("first_year_education") and pathway == "first_year":
        first_year_education = dict(snap["first_year_education"])
        if not snap_locked and bdata.get("first_year_education"):
            first_year_education.update(bdata["first_year_education"])
    if snap and snap.get("transfer_education") and pathway != "first_year":
        transfer_education = dict(snap["transfer_education"])
        if not snap_locked and bdata.get("transfer_education"):
            transfer_education.update(bdata["transfer_education"])

    # Section 3: Academic Interests
    ac_over = bdata.get("academic_interests") or {}
    snap_ac = (snap.get("academic_interests") if snap else None) or {}
    academic_interests = {
        "intended_major": (
            (snap_ac.get("intended_major") if (snap_locked and snap) else None)
            or ac_over.get("intended_major")
            or (snap_ac.get("intended_major") if snap else None)
            or app.intended_major
            or profile.intended_major
            or ""
        ),
        "secondary_major_or_interest": ac_over.get("secondary_major_or_interest")
        or (", ".join(snap_ac.get("secondary_interests") or []) if snap else "")
        or (", ".join(profile.secondary_interests) if profile.secondary_interests else ""),
        "degree_type": ac_over.get("degree_type")
        or (snap_ac.get("intended_degree_level") if snap else None)
        or profile.intended_degree_level
        or "bachelors",
        "intended_term": ac_over.get("intended_term")
        or (snap_ac.get("intended_enrollment_term") if snap else None)
        or app.intended_term
        or profile.intended_enrollment_term
        or "Fall 2027",
        "campus_preference": ac_over.get("campus_preference") or inst.campus_name or "Main Campus",
        "program_notes": ac_over.get("program_notes") or "",
    }

    # Section 4: Activities & Awards (served from frozen snapshot once approved/submitted)
    if snap and isinstance(snap.get("activities"), list):
        activities = list(snap["activities"])
    else:
        activities = [
            {
                "id": str(a.id),
                "category": a.category,
                "activity_name": a.activity_name,
                "organization": a.organization,
                "role_title": a.role_title,
                "description": a.description,
                "hours_per_week": a.hours_per_week,
                "weeks_per_year": a.weeks_per_year,
                "achievements": a.achievements,
                "leadership_responsibilities": a.leadership_responsibilities,
            }
            for a in (profile.extracurriculars or [])
        ]

    if snap and isinstance(snap.get("awards"), list):
        awards_section = list(snap["awards"])
    else:
        awards_section = [
            {
                "id": str(aw.id),
                "award_name": aw.award_name,
                "issuing_organization": aw.issuing_organization,
                "date_received": aw.date_received.isoformat() if aw.date_received else None,
                "recognition_level": aw.recognition_level,
                "description": aw.description,
            }
            for aw in (profile.awards or [])
        ]

    # Section 5: Essays & Reusable Library
    all_essays = (
        db.query(StudentEssay)
        .filter(StudentEssay.profile_id == profile.id)
        .order_by(StudentEssay.updated_at.desc())
        .all()
    )
    application_essays = [
        {
            "id": str(e.id),
            "application_id": str(e.application_id) if e.application_id else None,
            "essay_type": e.essay_type,
            "title": e.title,
            "prompt_text": e.prompt_text,
            "body_text": e.body_text,
            "word_count": e.word_count,
            "char_count": e.char_count,
            "word_limit": e.word_limit,
            "char_limit": e.char_limit,
            "status": e.status,
            "scope": "application_specific" if e.application_id == app.id else "shared_library",
        }
        for e in all_essays
        if e.application_id == app.id or e.application_id is None
    ]
    other_reusable_essays = [
        {
            "id": str(e.id),
            "title": e.title,
            "essay_type": e.essay_type,
            "word_count": e.word_count,
            "status": e.status,
        }
        for e in all_essays
        if e.application_id is not None and e.application_id != app.id
    ]

    # Section 6: Recommendations (confidential content strictly masked from students!)
    app_recs = (
        db.query(ApplicationRecommendation)
        .filter(ApplicationRecommendation.application_id == app.id)
        .all()
    )
    saved_recommenders = (
        db.query(StudentRecommender)
        .filter(StudentRecommender.profile_id == profile.id)
        .order_by(StudentRecommender.created_at.desc())
        .all()
    )
    recommendations = [
        {
            "id": str(r.id),
            "recommender_id": str(r.recommender_id),
            "recommender_name": r.recommender.full_name if r.recommender else "Recommender",
            "recommender_email": r.recommender.email if r.recommender else None,
            "recommender_type": r.recommender.recommender_type if r.recommender else "teacher",
            "requirement_role": r.requirement_role,
            "status": r.status,
            "is_confidential": bool(r.is_confidential),
            "student_waived_right_of_access": bool(r.student_waived_right_of_access),
            "has_active_invite": bool(r.invite_token_hash and not r.submitted_via_uniglobe),
            "invite_expires_at": r.invite_expires_at.isoformat() if r.invite_expires_at else None,
            "submitted_via_uniglobe": bool(r.submitted_via_uniglobe),
            "completed_at": r.completed_at.isoformat() if r.completed_at else None,
            # Confidential letter content is NEVER exposed to students when is_confidential == True!
            "letter_content_visible_to_student": False if r.is_confidential else bool(r.confidential_letter_text),
        }
        for r in app_recs
    ]

    # Section 7: Documents (preserving fail-closed ENABLE_DOCUMENT_UPLOADS security guard)
    uploads_ready, upload_guard_reason = is_production_document_vault_ready()
    uploads_enabled = bool(settings.ENABLE_DOCUMENT_UPLOADS and uploads_ready)
    doc_records = (
        db.query(StudentDocumentRecord)
        .filter(StudentDocumentRecord.profile_id == profile.id)
        .order_by(StudentDocumentRecord.created_at.desc())
        .all()
    )
    linked_doc_ids = {
        lk.document_record_id
        for lk in db.query(ApplicationDocumentLink)
        .filter(ApplicationDocumentLink.application_id == app.id)
        .all()
    }
    documents_section = {
        "uploads_enabled": uploads_enabled,
        "upload_security_notice": (
            None
            if uploads_enabled
            else (
                upload_guard_reason
                or "Binary file uploads remain disabled until private encrypted storage and ClamAV scanning are verified in production. Track and link required credential records safely below."
            )
        ),
        "items": [
            {
                "id": str(dr.id),
                "document_category": dr.document_category,
                "title": dr.title,
                "issuing_institution": dr.issuing_institution,
                "readiness_status": dr.readiness_status,
                "needs_certified_translation": bool(dr.needs_certified_translation),
                "needs_credential_evaluation": bool(dr.needs_credential_evaluation),
                "linked_to_this_application": dr.id in linked_doc_ids,
            }
            for dr in doc_records
        ],
    }

    # Section 8: Dynamic Conditional Questions
    dynamic_questions = build_dynamic_questions_for_application(db, profile, app)

    # Integration & External Routing Info
    integration_row = (
        db.query(UniversitySubmissionIntegration)
        .filter(UniversitySubmissionIntegration.institution_id == inst.id)
        .first()
    )
    integration_schema = serialize_integration_record(inst, integration_row)
    routing_info = resolve_institution_routing(db, inst, pathway)
    external_portal_url = (
        routing_info["verified_routes"][0].official_url
        if routing_info.get("verified_routes")
        else (routing_info.get("admissions_website") or routing_info.get("official_website"))
    )

    # Section 9: Validation & Audit History
    validation = validate_application_builder_state(db, profile, app)
    attempts = (
        db.query(ApplicationSubmissionAttempt)
        .filter(ApplicationSubmissionAttempt.application_id == app.id)
        .order_by(ApplicationSubmissionAttempt.attempted_at.desc())
        .limit(15)
        .all()
    )
    receipts = (
        db.query(ApplicationSubmissionReceipt)
        .filter(ApplicationSubmissionReceipt.application_id == app.id)
        .order_by(ApplicationSubmissionReceipt.issued_at.desc())
        .limit(10)
        .all()
    )

    return {
        "application": {
            "id": str(app.id),
            "institution_id": str(inst.id),
            "institution_name": inst.official_name,
            "country_code": (inst.country_code or "").strip(),
            "city": inst.city,
            "applicant_type": pathway,
            "status": app.status,
            "status_display_label": get_status_display_label(app.status),
            "readiness_pct": validation.completion_pct,
            "student_confirmed_review_at": (
                app.student_confirmed_review_at.isoformat() if app.student_confirmed_review_at else None
            ),
            "submission_method": app.submission_method,
            "submission_reference_id": app.submission_reference_id,
            "external_portal_url": external_portal_url,
            "notes": app.notes,
        },
        "profile_snapshot_meta": {
            "has_approved_snapshot": snap is not None,
            "is_locked": snap_locked,
            "profile_snapshot_version": app.profile_snapshot_version,
            "profile_snapshot_approved_at": (
                app.profile_snapshot_approved_at.isoformat() if app.profile_snapshot_approved_at else None
            ),
            "current_master_profile_version": int(profile.profile_version or 1),
            "has_unapproved_master_changes": (
                not snap_locked
                and (
                    snap is None
                    or int(app.profile_snapshot_version or 0) < int(profile.profile_version or 1)
                )
            ),
        },
        "sections": {
            "personal_info": personal_info,
            "first_year_education": first_year_education,
            "transfer_education": transfer_education,
            "academic_interests": academic_interests,
            "activities": activities,
            "awards": awards_section,
            "essays": {
                "active_and_shared": application_essays,
                "other_application_essays": other_reusable_essays,
            },
            "recommendations": {
                "assigned": recommendations,
                "directory": [
                    {
                        "id": str(sr.id),
                        "full_name": sr.full_name,
                        "email": sr.email,
                        "recommender_type": sr.recommender_type,
                        "title_or_subject": sr.title_or_subject,
                    }
                    for sr in saved_recommenders
                ],
            },
            "documents": documents_section,
            "university_questions": [q.model_dump(mode="json") for q in dynamic_questions],
        },
        "integration": integration_schema.model_dump(mode="json"),
        "validation": validation.model_dump(mode="json"),
        "attempts": [SubmissionAttemptSchema.model_validate(a).model_dump(mode="json") for a in attempts],
        "receipts": [_serialize_receipt(r, inst.official_name).model_dump(mode="json") for r in receipts],
    }


@router.patch("/applications/{application_id}/builder", tags=["Native Application Builder"])
def save_application_builder_draft(
    application_id: UUID,
    payload: BuilderDraftPatchRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    profile, app, inst = _load_owned_pathway_application(db, current_user, application_id)
    pathway = app.applicant_type

    if is_application_snapshot_locked(app) or app.status in ("submitted_through_uniglobe", "submission_confirmed"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Submitted applications are locked and cannot be modified.",
        )

    # Reject cross-pathway educational history mutations
    if pathway == "first_year" and payload.transfer_education is not None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-pathway violation: First-Year applications cannot save Transfer college education sections.",
        )
    if pathway == "transfer" and payload.first_year_education is not None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-pathway violation: Transfer applications cannot save First-Year secondary education sections.",
        )

    bdata = dict(app.builder_data) if isinstance(app.builder_data, dict) else {}

    # Section 1: Sync Personal Info to reusable StudentProfile + per-app builder_data
    if payload.personal_info is not None:
        pi = payload.personal_info
        merged_pi = dict(bdata.get("personal_info") or {})
        merged_pi.update(pi)
        bdata["personal_info"] = merged_pi

        if pi.get("first_name"):
            profile.first_name = str(pi["first_name"]).strip()[:100]
        if pi.get("last_name"):
            profile.last_name = str(pi["last_name"]).strip()[:100]
        if "preferred_first_name" in pi:
            profile.preferred_first_name = (str(pi["preferred_first_name"]).strip()[:100] or None) if pi["preferred_first_name"] else None
        if pi.get("date_of_birth"):
            try:
                profile.date_of_birth = date.fromisoformat(str(pi["date_of_birth"])[:10])
            except ValueError:
                pass
        if "phone_number" in pi:
            profile.phone_number = str(pi["phone_number"] or "").strip()[:30] or None
        if pi.get("country_code"):
            profile.country_code = str(pi["country_code"]).strip().upper()[:2]
        if pi.get("country_of_residence"):
            profile.country_of_residence = str(pi["country_of_residence"]).strip().upper()[:2]
        if "address_line_1" in pi:
            profile.address_line_1 = str(pi["address_line_1"] or "").strip()[:200] or None
        if "city" in pi:
            profile.city = str(pi["city"] or "").strip()[:100] or None
        if "state_province" in pi:
            profile.state_province = str(pi["state_province"] or "").strip()[:100] or None
        if "postal_code" in pi:
            profile.postal_code = str(pi["postal_code"] or "").strip()[:20] or None

    # Section 2A: First-Year Education
    if pathway == "first_year" and payload.first_year_education is not None:
        fye = payload.first_year_education
        merged_fy = dict(bdata.get("first_year_education") or {})
        merged_fy.update(fye)
        bdata["first_year_education"] = merged_fy

        fy = db.query(FirstYearProfile).filter(FirstYearProfile.profile_id == profile.id).first()
        if fy:
            if "secondary_school_name" in fye:
                fy.secondary_school_name = str(fye["secondary_school_name"] or "").strip() or None
            if "secondary_school_country" in fye and fye["secondary_school_country"]:
                fy.secondary_school_country = str(fye["secondary_school_country"]).strip().upper()[:2]
            if "secondary_school_city" in fye:
                fy.secondary_school_city = str(fye["secondary_school_city"] or "").strip() or None
            if fye.get("graduation_date"):
                try:
                    fy.graduation_date = date.fromisoformat(str(fye["graduation_date"])[:10])
                except ValueError:
                    pass
            if "high_school_curriculum" in fye:
                fy.high_school_curriculum = str(fye["high_school_curriculum"] or "").strip() or None
            if "examination_system" in fye:
                fy.examination_system = str(fye["examination_system"] or "").strip() or None
            if "predicted_or_final_results" in fye:
                fy.predicted_or_final_results = str(fye["predicted_or_final_results"] or "").strip() or None
            if fye.get("secondary_gpa") not in (None, ""):
                try:
                    fy.secondary_gpa = float(fye["secondary_gpa"])
                except (TypeError, ValueError):
                    pass
            if fye.get("secondary_gpa_scale") not in (None, ""):
                try:
                    fy.secondary_gpa_scale = float(fye["secondary_gpa_scale"])
                except (TypeError, ValueError):
                    pass
            if "counselor_name" in fye:
                fy.counselor_name = str(fye["counselor_name"] or "").strip() or None
            if "counselor_email" in fye:
                fy.counselor_email = str(fye["counselor_email"] or "").strip() or None

    # Section 2B: Transfer Education
    if pathway == "transfer" and payload.transfer_education is not None:
        tre = payload.transfer_education
        merged_tr = dict(bdata.get("transfer_education") or {})
        merged_tr.update(tre)
        bdata["transfer_education"] = merged_tr

        tp = db.query(TransferProfile).filter(TransferProfile.profile_id == profile.id).first()
        if tp:
            if "current_institution_name" in tre:
                tp.current_institution_name = str(tre["current_institution_name"] or "").strip() or None
            if "current_institution_country" in tre and tre["current_institution_country"]:
                tp.current_institution_country = str(tre["current_institution_country"]).strip().upper()[:2]
            if "academic_standing" in tre and tre["academic_standing"]:
                tp.academic_standing = str(tre["academic_standing"]).strip()
            if tre.get("cumulative_college_gpa") not in (None, ""):
                try:
                    tp.cumulative_college_gpa = float(tre["cumulative_college_gpa"])
                except (TypeError, ValueError):
                    pass
            if tre.get("gpa_scale") not in (None, ""):
                try:
                    tp.gpa_scale = float(tre["gpa_scale"])
                except (TypeError, ValueError):
                    pass
            if tre.get("earned_credits") not in (None, ""):
                try:
                    tp.earned_credits = float(tre["earned_credits"])
                except (TypeError, ValueError):
                    pass
            if "credit_system" in tre and tre["credit_system"]:
                tp.credit_system = str(tre["credit_system"]).strip()
            if "transcript_status" in tre and tre["transcript_status"]:
                tp.transcript_status = str(tre["transcript_status"]).strip()
            if "syllabus_status" in tre and tre["syllabus_status"]:
                tp.syllabus_status = str(tre["syllabus_status"]).strip()

    # Section 3: Academic Interests
    if payload.academic_interests is not None:
        aci = payload.academic_interests
        merged_ac = dict(bdata.get("academic_interests") or {})
        merged_ac.update(aci)
        bdata["academic_interests"] = merged_ac
        if "intended_major" in aci:
            app.intended_major = str(aci["intended_major"] or "").strip() or None
            if app.intended_major and not profile.intended_major:
                profile.intended_major = app.intended_major
        if "intended_term" in aci:
            app.intended_term = str(aci["intended_term"] or "").strip() or None
        if "degree_type" in aci and aci["degree_type"]:
            profile.intended_degree_level = str(aci["degree_type"]).strip()

    # Section 8: Dynamic Question Answers (enforcing allow_reuse!)
    if payload.question_answers:
        for ans in payload.question_answers:
            prompt = None
            if ans.prompt_id:
                prompt = db.query(ApplicationQuestionPrompt).filter(ApplicationQuestionPrompt.id == ans.prompt_id).first()
            if not prompt:
                prompt = (
                    db.query(ApplicationQuestionPrompt)
                    .filter(
                        ApplicationQuestionPrompt.question_key == ans.question_key,
                        or_(
                            ApplicationQuestionPrompt.institution_id == app.institution_id,
                            ApplicationQuestionPrompt.institution_id.is_(None),
                        ),
                    )
                    .order_by(ApplicationQuestionPrompt.institution_id.nullslast())
                    .first()
                )
            can_reuse = bool(prompt and prompt.allow_reuse and prompt.scope == "shared")

            if ans.reuse_shared_answer and not can_reuse:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        f"Automatic answer reuse is not permitted for university-specific prompt '{ans.question_key}'. "
                        "Please enter a response tailored to this institution."
                    ),
                )

            app_resp = (
                db.query(StudentQuestionResponse)
                .filter(
                    StudentQuestionResponse.profile_id == profile.id,
                    StudentQuestionResponse.application_id == app.id,
                    StudentQuestionResponse.question_key == ans.question_key,
                )
                .first()
            )
            if ans.reuse_shared_answer and can_reuse:
                shared_r = (
                    db.query(StudentQuestionResponse)
                    .filter(
                        StudentQuestionResponse.profile_id == profile.id,
                        StudentQuestionResponse.application_id.is_(None),
                        StudentQuestionResponse.question_key == ans.question_key,
                    )
                    .first()
                )
                txt_val = shared_r.response_text if shared_r else ans.response_text
                json_val = shared_r.response_json if shared_r else ans.response_json
                doc_id = shared_r.document_record_id if shared_r else ans.document_record_id
                reused_flag = True
            else:
                txt_val = ans.response_text
                json_val = ans.response_json
                doc_id = ans.document_record_id
                reused_flag = False

            done = bool(
                (txt_val is not None and str(txt_val).strip() != "")
                or (json_val is not None and json_val != [] and json_val != {})
                or doc_id is not None
            )
            if app_resp:
                app_resp.response_text = txt_val
                app_resp.response_json = json_val
                app_resp.document_record_id = doc_id
                app_resp.is_reused_from_shared = reused_flag
                app_resp.status = "completed" if done else "draft"
            else:
                db.add(
                    StudentQuestionResponse(
                        profile_id=profile.id,
                        application_id=app.id,
                        prompt_id=prompt.id if prompt else None,
                        question_key=ans.question_key,
                        response_text=txt_val,
                        response_json=json_val,
                        document_record_id=doc_id,
                        is_reused_from_shared=reused_flag,
                        status="completed" if done else "draft",
                    )
                )

            if ans.save_to_shared_profile and can_reuse and not reused_flag:
                shared_r = (
                    db.query(StudentQuestionResponse)
                    .filter(
                        StudentQuestionResponse.profile_id == profile.id,
                        StudentQuestionResponse.application_id.is_(None),
                        StudentQuestionResponse.question_key == ans.question_key,
                    )
                    .first()
                )
                if shared_r:
                    shared_r.response_text = txt_val
                    shared_r.response_json = json_val
                    shared_r.document_record_id = doc_id
                    shared_r.status = "completed" if done else "draft"
                else:
                    db.add(
                        StudentQuestionResponse(
                            profile_id=profile.id,
                            application_id=None,
                            prompt_id=prompt.id if prompt else None,
                            question_key=ans.question_key,
                            response_text=txt_val,
                            response_json=json_val,
                            document_record_id=doc_id,
                            is_reused_from_shared=False,
                            status="completed" if done else "draft",
                        )
                    )

    if payload.notes is not None:
        app.notes = payload.notes

    app.builder_data = bdata
    # Editing answers resets review confirmation so student re-confirms updated draft before submission
    app.student_confirmed_review_at = None
    if app.status in ("not_started", "draft", "ready_to_submit", "ready_to_apply", "awaiting_student_confirmation"):
        record_status_transition(
            db=db,
            app=app,
            to_status="in_progress",
            actor_user_id=current_user.id,
            actor_role=current_user.role or "student",
            reason="Draft updated in Native Application Builder",
        )

    db.flush()
    validation = validate_application_builder_state(db, profile, app)
    app.readiness_pct = validation.completion_pct
    db.commit()

    return get_application_builder_state(application_id=app.id, current_user=current_user, db=db)


@router.post(
    "/applications/{application_id}/builder/validate",
    response_model=BuilderValidationReport,
    tags=["Native Application Builder"],
)
def validate_application_builder_endpoint(
    application_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile, app, _ = _load_owned_pathway_application(db, current_user, application_id)
    from app.services.profile_completion_engine import assert_application_mutable

    assert_application_mutable(app, "confirm review on a submitted application")
    report = validate_application_builder_state(db, profile, app)
    app.readiness_pct = report.completion_pct
    if (
        report.is_valid_for_review
        and not report.student_confirmed_review
        and app.status in ("not_started", "draft", "preparing", "in_progress", "ready_for_review")
    ):
        record_status_transition(
            db=db,
            app=app,
            to_status="awaiting_student_confirmation",
            actor_user_id=current_user.id,
            actor_role=current_user.role or "student",
            reason="All required sections passed validation; awaiting student confirmation.",
        )
    db.commit()
    return report


@router.post("/applications/{application_id}/builder/confirm-review", tags=["Native Application Builder"])
def confirm_application_review(
    application_id: UUID,
    payload: BuilderConfirmReviewRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    if not payload.confirm_answers_accurate:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You must explicitly confirm that your application responses are accurate.",
        )
    profile, app, _ = _load_owned_pathway_application(db, current_user, application_id)
    from app.services.profile_completion_engine import assert_application_mutable

    assert_application_mutable(app, "confirm review on a submitted application")
    report = validate_application_builder_state(db, profile, app)
    if not report.is_valid_for_review:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot confirm review while {len(report.blocking_issues)} required item(s) remain incomplete.",
        )

    app.student_confirmed_review_at = datetime.now(timezone.utc)
    if app.status not in ("submitted_through_uniglobe", "submission_confirmed"):
        record_status_transition(
            db=db,
            app=app,
            to_status="ready_to_submit",
            actor_user_id=current_user.id,
            actor_role=current_user.role or "student",
            reason="Student reviewed and attested accuracy of application sections.",
        )
    db.commit()
    updated_report = validate_application_builder_state(db, profile, app)
    return {
        "application_id": str(app.id),
        "status": app.status,
        "status_display_label": get_status_display_label(app.status),
        "student_confirmed_review_at": app.student_confirmed_review_at.isoformat(),
        "validation": updated_report.model_dump(mode="json"),
    }


# ============================================================================
# SECTION 6.6 — SECURE CONFIDENTIAL RECOMMENDER INVITATION & ISOLATED PORTAL
# ============================================================================

@router.post(
    "/applications/{application_id}/recommendations/{recommendation_id}/invite",
    response_model=RecommenderInviteResponse,
    tags=["Confidential Recommendations"],
)
def create_recommender_portal_invitation(
    application_id: UUID,
    recommendation_id: UUID,
    payload: RecommenderInviteRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile, app, inst = _load_owned_pathway_application(db, current_user, application_id)
    rec = (
        db.query(ApplicationRecommendation)
        .filter(
            ApplicationRecommendation.id == recommendation_id,
            ApplicationRecommendation.application_id == app.id,
            ApplicationRecommendation.profile_id == profile.id,
        )
        .first()
    )
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recommendation assignment not found.")
    if rec.submitted_via_uniglobe:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This confidential recommendation has already been submitted and locked.",
        )

    raw_token = secrets.token_urlsafe(32)
    expires_at = datetime.now(timezone.utc) + timedelta(days=30)

    rec.is_confidential = bool(payload.is_confidential)
    rec.student_waived_right_of_access = bool(payload.student_waived_right_of_access)
    rec.invite_token_hash = _hash_invite_token(raw_token)
    rec.invite_expires_at = expires_at
    rec.requested_at = datetime.now(timezone.utc)
    rec.status = "invited"
    rec.delivery_mode = "uniglobe_recommender_portal"
    if payload.custom_note:
        rec.submission_instructions = payload.custom_note
    db.commit()

    email_configured = (settings.EMAIL_PROVIDER or "none").strip().lower() != "none"
    portal_path = f"/recommend/{raw_token}"
    log_security_event(
        "recommender_invite_created",
        "success",
        actor_user_id=str(current_user.id),
        resource_type="application_recommendation",
        resource_id=str(rec.id),
        details={"application_id": str(app.id), "is_confidential": rec.is_confidential},
    )
    return RecommenderInviteResponse(
        recommendation_id=rec.id,
        application_id=app.id,
        recommender_name=rec.recommender.full_name if rec.recommender else "Recommender",
        recommender_email=rec.recommender.email if rec.recommender else None,
        is_confidential=rec.is_confidential,
        student_waived_right_of_access=rec.student_waived_right_of_access,
        status=rec.status,
        portal_path=portal_path,
        expires_at=expires_at,
        email_dispatched=email_configured,
        delivery_notice=(
            f"Invitation dispatched to {rec.recommender.email}."
            if (email_configured and rec.recommender and rec.recommender.email)
            else "Transactional email is disabled in this environment; share this dedicated one-time recommender portal link directly with your recommender. They never need your password."
        ),
    )


@router.patch(
    "/applications/{application_id}/recommendations/{recommendation_id}/confidential-letter",
    tags=["Confidential Recommendations"],
)
def reject_student_confidential_letter_tampering(
    application_id: UUID,
    recommendation_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Explicitly forbids students from viewing or altering confidential recommendation content."""
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Students are strictly prohibited from accessing or modifying confidential recommendation letters.",
    )


@router.get(
    "/recommender-portal/{token}",
    response_model=RecommenderPortalPublicView,
    tags=["Confidential Recommendations"],
)
def inspect_recommender_portal_invitation(
    token: str,
    db: Session = Depends(get_db),
):
    if not token or len(token) < 20:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invalid or expired recommender link.")

    token_hash = _hash_invite_token(token.strip())
    rec = (
        db.query(ApplicationRecommendation)
        .filter(ApplicationRecommendation.invite_token_hash == token_hash)
        .first()
    )
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invalid or expired recommender link.")
    if rec.invite_expires_at and rec.invite_expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="This recommender invitation link has expired.")

    profile = db.query(StudentProfile).filter(StudentProfile.id == rec.profile_id).first()
    app = db.query(Application).filter(Application.id == rec.application_id).first()
    inst = db.query(Institution).filter(Institution.id == app.institution_id).first() if app else None

    student_name = f"{(profile.first_name or '').strip()} {(profile.last_name or '').strip()}".strip() if profile else "Applicant"
    return RecommenderPortalPublicView(
        recommendation_id=rec.id,
        student_display_name=student_name or "Applicant",
        institution_name=inst.official_name if inst else "University",
        applicant_pathway=app.applicant_type if app else "first_year",
        requirement_role=rec.requirement_role,
        recommender_name=rec.recommender.full_name if rec.recommender else "Recommender",
        recommender_title=rec.recommender.title_or_subject if rec.recommender else None,
        is_confidential=bool(rec.is_confidential),
        student_waived_right_of_access=bool(rec.student_waived_right_of_access),
        already_submitted=bool(rec.submitted_via_uniglobe),
        submitted_at=rec.completed_at,
        submission_instructions=rec.submission_instructions,
    )


@router.post("/recommender-portal/{token}/submit", tags=["Confidential Recommendations"])
def submit_confidential_recommendation_via_portal(
    token: str,
    payload: RecommenderPortalSubmitRequest,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    if not payload.confirm_original_authorship:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Recommender must confirm original authorship before submitting.",
        )

    token_hash = _hash_invite_token((token or "").strip())
    rec = (
        db.query(ApplicationRecommendation)
        .filter(ApplicationRecommendation.invite_token_hash == token_hash)
        .first()
    )
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invalid or expired recommender link.")
    if rec.invite_expires_at and rec.invite_expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="This recommender invitation link has expired.")
    if rec.submitted_via_uniglobe:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Recommendation has already been submitted and sealed.",
        )

    now = datetime.now(timezone.utc)
    rec.confidential_letter_text = payload.letter_text.strip()
    rec.recommender_signature = payload.recommender_signature.strip()
    rec.submitted_via_uniglobe = True
    rec.completed_at = now
    rec.status = "submitted_to_portal"
    db.commit()

    log_security_event(
        "recommender_letter_submitted",
        "success",
        resource_type="application_recommendation",
        resource_id=str(rec.id),
        details={"is_confidential": rec.is_confidential},
    )
    return {
        "recommendation_id": str(rec.id),
        "status": rec.status,
        "is_confidential": rec.is_confidential,
        "submitted_at": now.isoformat(),
        "message": "Confidential recommendation sealed and attached to the applicant's university submission file.",
    }


# ============================================================================
# PARTS C & E — APPLICATION SUBMISSION ENGINE, RECEIPTS & LIFECYCLE
# ============================================================================

@router.post(
    "/applications/{application_id}/submit",
    response_model=ApplicationSubmitResponse,
    tags=["Application Submission Engine"],
)
def submit_application_endpoint(
    application_id: UUID,
    payload: ApplicationSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_integration_registry_seeded(db)
    profile, app, inst = _load_owned_pathway_application(db, current_user, application_id)

    # Reject payload pathway spoofing (Part F)
    if (
        payload.applicant_pathway_assertion
        and payload.applicant_pathway_assertion.strip().lower() != app.applicant_type
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-pathway submission payload rejected.",
        )

    if not payload.confirm_submission_consent:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit student submission consent is required before submitting or generating a handoff package.",
        )

    idem_key = payload.idempotency_key.strip()

    # 1. Idempotent replay check: return previous attempt & receipt if same idempotency_key already succeeded
    existing_attempt = (
        db.query(ApplicationSubmissionAttempt)
        .filter(
            ApplicationSubmissionAttempt.application_id == app.id,
            ApplicationSubmissionAttempt.idempotency_key == idem_key,
        )
        .first()
    )
    if existing_attempt and existing_attempt.result_status in ("succeeded", "external_handoff_ready"):
        existing_receipt = (
            db.query(ApplicationSubmissionReceipt)
            .filter(ApplicationSubmissionReceipt.attempt_id == existing_attempt.id)
            .first()
        )
        return ApplicationSubmitResponse(
            application_id=app.id,
            application_status=app.status,
            status_display_label=get_status_display_label(app.status),
            submitted_natively=(existing_attempt.result_status == "succeeded"),
            external_handoff_only=(existing_attempt.result_status == "external_handoff_ready"),
            idempotent_replay=True,
            attempt=SubmissionAttemptSchema.model_validate(existing_attempt),
            receipt=_serialize_receipt(existing_receipt, inst.official_name) if existing_receipt else None,
            message="Idempotent replay: returning existing recorded submission outcome without duplicate transmission.",
        )

    # 2. Prevent duplicate submissions if already submitted or awaiting timeout reconciliation
    if app.status in ("submitted_through_uniglobe", "submission_confirmed", "submitting"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Duplicate submission prevented: this application is already submitted or awaiting institutional "
                "reconciliation after a prior transmission."
            ),
        )

    # 3. Validate all 9 sections + explicit student review confirmation
    validation = validate_application_builder_state(db, profile, app)
    if not validation.is_valid_for_review:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Application validation failed with {len(validation.blocking_issues)} blocking issue(s).",
        )
    if not validation.student_confirmed_review:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please review and confirm your application answers in Section 9 before submitting.",
        )

    integration = (
        db.query(UniversitySubmissionIntegration)
        .filter(UniversitySubmissionIntegration.institution_id == inst.id)
        .first()
    )

    mode = (payload.submission_mode or "auto").strip().lower()
    if mode not in ("auto", "native", "external_handoff"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="submission_mode must be 'auto', 'native', or 'external_handoff'.",
        )

    native_authorized, _, _ = is_direct_native_submission_authorized(integration, app.applicant_type)

    if mode == "external_handoff":
        provider = get_submission_provider("external_portal")
        provider_name = "external_official_portal"
    elif mode == "native":
        # Caller explicitly requested direct native transmission -> use institution's configured provider
        # (or native_api so missing_authorization / provider_unavailable is audited & enforced honestly!)
        chosen_cat = (
            integration.submission_method
            if (integration and integration.submission_method != "external_portal")
            else "native_api"
        )
        provider = get_submission_provider(chosen_cat)
        provider_name = integration.integration_provider if integration else "unauthorized_native_request"
    else:
        # 'auto': only use direct provider when approved, active, and fully authorized; otherwise external fallback
        if native_authorized and integration is not None:
            provider = get_submission_provider(integration.submission_method)
            provider_name = integration.integration_provider
        else:
            provider = get_submission_provider("external_portal")
            provider_name = integration.integration_provider if integration else "external_official_portal"

    ctx = SubmissionContext(
        db=db,
        user=current_user,
        profile=profile,
        application=app,
        institution=inst,
        integration=integration,
        idempotency_key=idem_key,
        consent_confirmed=True,
    )
    prepared = provider.prepare_submission(ctx)
    outcome = provider.submit_application(ctx, prepared)

    now = datetime.now(timezone.utc)
    app.student_submission_consent_at = now
    app.submission_method = provider.provider_category

    if existing_attempt:
        attempt = existing_attempt
        attempt.provider_category = provider.provider_category
        attempt.provider_name = provider_name
        attempt.result_status = outcome.result_status
        attempt.provider_reference = outcome.provider_reference
        attempt.error_classification = outcome.error_classification
        attempt.error_message = outcome.error_message
        attempt.payload_sha256 = prepared.payload_sha256
        attempt.submitted_payload_snapshot = prepared.payload
        attempt.confirmation_details = outcome.confirmation_details
        attempt.consent_confirmed = True
        attempt.completed_at = now
    else:
        attempt = ApplicationSubmissionAttempt(
            application_id=app.id,
            student_user_id=current_user.id,
            profile_id=profile.id,
            institution_id=inst.id,
            applicant_type=app.applicant_type,
            provider_category=provider.provider_category,
            provider_name=provider_name,
            idempotency_key=idem_key,
            result_status=outcome.result_status,
            provider_reference=outcome.provider_reference,
            error_classification=outcome.error_classification,
            error_message=outcome.error_message,
            payload_sha256=prepared.payload_sha256,
            submitted_payload_snapshot=prepared.payload,
            confirmation_details=outcome.confirmation_details,
            consent_confirmed=True,
            attempted_at=now,
            completed_at=now,
        )
        db.add(attempt)
    db.flush()

    receipt: Optional[ApplicationSubmissionReceipt] = None
    if outcome.submitted_natively:
        freeze_application_snapshot_on_submit(db, app, profile, user=current_user)
        app.submitted_at = now
        app.submitted_via = f"UniGlobe ({provider_name})"
        app.submission_reference_id = outcome.provider_reference
        app.last_submission_error = None
        if outcome.application_status == "submission_confirmed":
            app.submission_confirmed_at = now
        record_status_transition(
            db=db,
            app=app,
            to_status=outcome.application_status,
            actor_user_id=current_user.id,
            actor_role=current_user.role or "student",
            reason=f"Submitted directly through UniGlobe via authorized provider ({provider_name}).",
            metadata={"attempt_id": str(attempt.id), "provider_reference": outcome.provider_reference},
        )
        receipt = ApplicationSubmissionReceipt(
            application_id=app.id,
            attempt_id=attempt.id,
            profile_id=profile.id,
            institution_id=inst.id,
            applicant_type=app.applicant_type,
            receipt_number=f"UG-NATIVE-{uuid.uuid4().hex[:10].upper()}",
            submission_channel=(
                "institution_confirmed"
                if outcome.application_status == "submission_confirmed"
                else "uniglobe_native"
            ),
            status_label=get_status_display_label(outcome.application_status),
            provider_category=provider.provider_category,
            provider_reference=outcome.provider_reference,
            external_portal_url=None,
            reentry_fields_required=[],
            sections_summary=prepared.sections_summary,
            issued_at=now,
        )
        db.add(receipt)
        msg = (
            f"Application transmitted to {inst.official_name} via authorized integration. "
            f"Reference ID: {outcome.provider_reference}."
        )
    elif outcome.external_handoff_only:
        app.external_portal_url = prepared.external_portal_url
        app.last_submission_error = None
        if app.status != "ready_to_submit":
            record_status_transition(
                db=db,
                app=app,
                to_status="ready_to_submit",
                actor_user_id=current_user.id,
                actor_role=current_user.role or "student",
                reason="Prepared completed application package for official external university portal handoff.",
                metadata={"attempt_id": str(attempt.id)},
            )
        receipt = ApplicationSubmissionReceipt(
            application_id=app.id,
            attempt_id=attempt.id,
            profile_id=profile.id,
            institution_id=inst.id,
            applicant_type=app.applicant_type,
            receipt_number=f"UG-HANDOFF-{uuid.uuid4().hex[:10].upper()}",
            submission_channel="external_portal_handoff",
            status_label="External Portal Handoff Prepared (Not Yet Submitted to University)",
            provider_category="external_portal",
            provider_reference=None,
            external_portal_url=prepared.external_portal_url,
            reentry_fields_required=prepared.reentry_fields_required,
            sections_summary=prepared.sections_summary,
            issued_at=now,
        )
        db.add(receipt)
        msg = (
            f"{inst.official_name} does not yet have an active direct UniGlobe submission integration. "
            "Your completed UniGlobe application package has been preserved and an Official External Portal "
            "Handoff summary has been generated — opening the external link does NOT submit your application automatically."
        )
    else:
        app.last_submission_error = outcome.error_message
        record_status_transition(
            db=db,
            app=app,
            to_status=outcome.application_status,
            actor_user_id=current_user.id,
            actor_role=current_user.role or "student",
            reason=outcome.error_message or "Direct submission attempt did not complete.",
            metadata={
                "attempt_id": str(attempt.id),
                "error_classification": outcome.error_classification,
            },
        )
        msg = outcome.error_message or "Direct submission failed."

    db.commit()
    db.refresh(attempt)
    if receipt:
        db.refresh(receipt)

    log_security_event(
        "application_submission_attempt",
        outcome.result_status,
        actor_user_id=str(current_user.id),
        resource_type="application",
        resource_id=str(app.id),
        details={
            "provider_category": provider.provider_category,
            "error_classification": outcome.error_classification,
        },
    )

    return ApplicationSubmitResponse(
        application_id=app.id,
        application_status=app.status,
        status_display_label=get_status_display_label(app.status),
        submitted_natively=outcome.submitted_natively,
        external_handoff_only=outcome.external_handoff_only,
        idempotent_replay=False,
        attempt=SubmissionAttemptSchema.model_validate(attempt),
        receipt=_serialize_receipt(receipt, inst.official_name) if receipt else None,
        message=msg,
    )


@router.post(
    "/applications/{application_id}/submit/report-external",
    response_model=SubmissionReceiptSchema,
    tags=["Application Submission Engine"],
)
def report_external_portal_submission(
    application_id: UUID,
    payload: ExternalSelfReportSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Section 9 — Records a student's self-reported external submission distinctly from
    UniGlobe native submission and institutional confirmation.
    """
    profile, app, inst = _load_owned_pathway_application(db, current_user, application_id)
    from app.services.profile_completion_engine import (
        PERMANENT_INSTITUTIONAL_LOCK_STATUSES,
        UNVERIFIED_SELF_REPORTED_STATUSES,
        is_application_snapshot_locked,
    )

    cur_status = (app.status or "").strip().lower()
    if cur_status in PERMANENT_INSTITUTIONAL_LOCK_STATUSES or cur_status == "withdrawn":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot record external self-report because this application is already in status '{app.status}'.",
        )
    if payload.confirm_snapshot_lock is False:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit confirmation (`confirm_snapshot_lock=true`) is required before locking your application snapshot as externally submitted.",
        )
    has_any_detail = bool(
        (payload.external_confirmation_number or "").strip()
        or (payload.submitted_via or "").strip()
        or (payload.note or "").strip()
    )
    if payload.confirm_snapshot_lock is not True and not has_any_detail:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Reporting an external submission freezes your application snapshot. "
                "Confirm snapshot locking (`confirm_snapshot_lock=true`) or provide your external portal name, confirmation reference, or submission note."
            ),
        )

    # Idempotent handling when already externally self-reported: return existing receipt without duplicating
    if cur_status in UNVERIFIED_SELF_REPORTED_STATUSES and is_application_snapshot_locked(app):
        existing_receipt = (
            db.query(ApplicationSubmissionReceipt)
            .filter(
                ApplicationSubmissionReceipt.application_id == app.id,
                ApplicationSubmissionReceipt.submission_channel == "external_self_reported",
            )
            .order_by(ApplicationSubmissionReceipt.issued_at.desc())
            .first()
        )
        if existing_receipt is not None:
            return _serialize_receipt(existing_receipt, inst.official_name)

    now = datetime.now(timezone.utc)

    app.student_reported_submitted_at = now
    app.external_confirmation_number = (payload.external_confirmation_number or "").strip() or None
    app.submitted_via = (payload.submitted_via or "Official External University Portal").strip()
    freeze_application_snapshot_on_submit(db, app, profile, user=current_user)

    record_status_transition(
        db=db,
        app=app,
        to_status="submitted_externally_self_reported",
        actor_user_id=current_user.id,
        actor_role=current_user.role or "student",
        reason=payload.note or "Student reported completing submission on the official external university portal.",
        metadata={"external_confirmation_number": app.external_confirmation_number},
    )

    receipt = ApplicationSubmissionReceipt(
        application_id=app.id,
        attempt_id=None,
        profile_id=profile.id,
        institution_id=inst.id,
        applicant_type=app.applicant_type,
        receipt_number=f"UG-EXTSELF-{uuid.uuid4().hex[:10].upper()}",
        submission_channel="external_self_reported",
        status_label="Submitted externally — student reported (Unverified by institution)",
        provider_category="external_portal",
        provider_reference=app.external_confirmation_number,
        external_portal_url=app.external_portal_url,
        reentry_fields_required=[],
        sections_summary={
            "submitted_via": app.submitted_via,
            "student_note": payload.note,
            "verified_by_institution": False,
        },
        issued_at=now,
    )
    db.add(receipt)
    db.commit()
    db.refresh(receipt)
    return _serialize_receipt(receipt, inst.official_name)


@router.get("/applications/{application_id}/submission-status", tags=["Application Submission Engine"])
def get_application_submission_status(
    application_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    _, app, inst = _load_owned_pathway_application(db, current_user, application_id)
    attempts = (
        db.query(ApplicationSubmissionAttempt)
        .filter(ApplicationSubmissionAttempt.application_id == app.id)
        .order_by(ApplicationSubmissionAttempt.attempted_at.desc())
        .all()
    )
    provider = get_submission_provider(app.submission_method)
    status_info = provider.get_submission_status(db, app, attempts[0] if attempts else None)
    status_info["institution_name"] = inst.official_name
    status_info["attempts"] = [
        SubmissionAttemptSchema.model_validate(a).model_dump(mode="json") for a in attempts
    ]
    return status_info


@router.get(
    "/applications/{application_id}/receipts",
    response_model=List[SubmissionReceiptSchema],
    tags=["Application Submission Engine"],
)
def list_application_submission_receipts(
    application_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _, app, inst = _load_owned_pathway_application(db, current_user, application_id)
    rows = (
        db.query(ApplicationSubmissionReceipt)
        .filter(ApplicationSubmissionReceipt.application_id == app.id)
        .order_by(ApplicationSubmissionReceipt.issued_at.desc())
        .all()
    )
    return [_serialize_receipt(r, inst.official_name) for r in rows]


@router.post("/applications/{application_id}/withdraw", tags=["Application Submission Engine"])
def withdraw_application_endpoint(
    application_id: UUID,
    reason: Optional[str] = Query(None, max_length=400),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    _, app, _ = _load_owned_pathway_application(db, current_user, application_id)
    provider = get_submission_provider(app.submission_method)
    return provider.cancel_submission(db, app, current_user, reason=reason)


# ============================================================================
# PART D — UNIVERSITY APPLICATION INTEGRATION DIRECTORY
# ============================================================================

@router.get("/integrations/directory", tags=["University Integration Directory"])
def list_university_submission_integrations(
    q: Optional[str] = Query(None),
    integration_status: Optional[str] = Query(None),
    submission_method: Optional[str] = Query(None),
    pathway: Optional[str] = Query(None),
    country_code: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    ensure_integration_registry_seeded(db)

    qry = (
        db.query(Institution, UniversitySubmissionIntegration)
        .outerjoin(
            UniversitySubmissionIntegration,
            UniversitySubmissionIntegration.institution_id == Institution.id,
        )
        .filter(Institution.is_published == True)
    )

    if q and q.strip():
        pat = f"%{q.strip().lower()}%"
        qry = qry.filter(
            or_(
                func.lower(Institution.official_name).like(pat),
                func.lower(func.coalesce(Institution.abbreviation, "")).like(pat),
                func.lower(func.coalesce(Institution.city, "")).like(pat),
            )
        )
    if country_code and country_code.strip():
        qry = qry.filter(func.upper(func.trim(Institution.country_code)) == country_code.strip().upper()[:2])

    if integration_status and integration_status.strip():
        st = integration_status.strip().lower()
        if st == "not_integrated":
            qry = qry.filter(
                or_(
                    UniversitySubmissionIntegration.id.is_(None),
                    UniversitySubmissionIntegration.integration_status == "not_integrated",
                )
            )
        else:
            qry = qry.filter(UniversitySubmissionIntegration.integration_status == st)

    if submission_method and submission_method.strip():
        sm = submission_method.strip().lower()
        if sm == "external_portal":
            qry = qry.filter(
                or_(
                    UniversitySubmissionIntegration.id.is_(None),
                    UniversitySubmissionIntegration.submission_method == "external_portal",
                )
            )
        else:
            qry = qry.filter(UniversitySubmissionIntegration.submission_method == sm)

    if pathway in ("first_year", "transfer"):
        if pathway == "first_year":
            qry = qry.filter(Institution.accepts_first_year == True)
        else:
            qry = qry.filter(Institution.accepts_transfer == True)

    total = qry.count()
    has_reg_order = UniversitySubmissionIntegration.id.is_(None).asc()
    rows = (
        qry.order_by(has_reg_order, Institution.is_verified.desc(), Institution.official_name.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    # Compute exact counts across all 8 statuses
    total_published = db.query(func.count(Institution.id)).filter(Institution.is_published == True).scalar() or 0
    explicit_counts = dict(
        db.query(
            UniversitySubmissionIntegration.integration_status,
            func.count(UniversitySubmissionIntegration.id),
        )
        .group_by(UniversitySubmissionIntegration.integration_status)
        .all()
    )
    registered_non_default = sum(cnt for st, cnt in explicit_counts.items() if st != "not_integrated")
    status_counts = {st: int(explicit_counts.get(st, 0)) for st in VALID_INTEGRATION_STATUSES}
    status_counts["not_integrated"] = max(0, int(total_published) - int(registered_non_default))

    items = [serialize_integration_record(inst, reg).model_dump(mode="json") for inst, reg in rows]
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "status_counts": status_counts,
        "policy_notice": (
            "Only institutional integrations with status 'approved' or 'active', documented institutional "
            "authorization, and verified production credentials may enable direct native application transmission."
        ),
    }


@router.get(
    "/integrations/institutions/{institution_id}",
    response_model=UniversityIntegrationSchema,
    tags=["University Integration Directory"],
)
def get_institution_integration_detail(
    institution_id: UUID,
    db: Session = Depends(get_db),
):
    ensure_integration_registry_seeded(db)
    inst = (
        db.query(Institution)
        .filter(Institution.id == institution_id, Institution.is_published == True)
        .first()
    )
    if not inst:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Institution not found.")
    reg = (
        db.query(UniversitySubmissionIntegration)
        .filter(UniversitySubmissionIntegration.institution_id == inst.id)
        .first()
    )
    return serialize_integration_record(inst, reg)


@router.put(
    "/admin/integrations/institutions/{institution_id}",
    response_model=UniversityIntegrationSchema,
    tags=["University Integration Directory"],
)
def admin_upsert_university_integration(
    institution_id: UUID,
    payload: UniversityIntegrationAdminUpsertRequest,
    admin_claims: UserClaims = Depends(require_admin_claims),
    db: Session = Depends(get_db),
):
    if payload.integration_status not in VALID_INTEGRATION_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid integration_status. Allowed: {', '.join(VALID_INTEGRATION_STATUSES)}",
        )
    if payload.submission_method not in VALID_PROVIDER_CATEGORIES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid submission_method. Allowed: {', '.join(VALID_PROVIDER_CATEGORIES)}",
        )

    inst = db.query(Institution).filter(Institution.id == institution_id).first()
    if not inst:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Institution not found.")

    reg = (
        db.query(UniversitySubmissionIntegration)
        .filter(UniversitySubmissionIntegration.institution_id == inst.id)
        .first()
    )
    now = datetime.now(timezone.utc)
    if not reg:
        reg = UniversitySubmissionIntegration(
            institution_id=inst.id,
            official_institution_name=inst.official_name,
        )
        db.add(reg)

    reg.official_institution_name = inst.official_name
    reg.supported_applicant_pathways = payload.supported_applicant_pathways
    reg.submission_method = payload.submission_method
    reg.integration_provider = payload.integration_provider
    reg.integration_status = payload.integration_status
    reg.official_source_name = payload.official_source_name
    reg.official_source_url = payload.official_source_url
    reg.authorization_status = payload.authorization_status
    reg.authorization_reference = payload.authorization_reference
    reg.credential_env_key = payload.credential_env_key
    reg.endpoint_url = payload.endpoint_url
    reg.supported_application_fields = payload.supported_application_fields
    reg.supported_attachments = payload.supported_attachments
    reg.supports_status_tracking = payload.supports_status_tracking
    reg.supports_cancellation = payload.supports_cancellation
    reg.notes = payload.notes
    reg.last_verified_at = now

    db.commit()
    db.refresh(reg)

    log_security_event(
        "admin_integration_upserted",
        "success",
        actor_user_id=admin_claims.sub,
        resource_type="university_submission_integration",
        resource_id=str(reg.id),
        details={
            "institution_id": str(inst.id),
            "integration_status": reg.integration_status,
            "submission_method": reg.submission_method,
            "authorization_status": reg.authorization_status,
        },
    )
    return serialize_integration_record(inst, reg)
