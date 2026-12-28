"""
Dedicated Pathway Student Operating Systems & Account Settings API:
  1. First-Year Student OS (`/api/v1/first-year/*`) — strictly guarded by `require_pathway('first_year')`
  2. Transfer Student OS (`/api/v1/transfer/dashboard`, `/api/v1/transfer/profile`) — strictly guarded by `require_pathway('transfer')`
  3. Account Pathway Status & Migration Context (`/api/v1/account/pathway-status`)
"""

from typing import Any, Dict, List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import (
    VALID_STUDENT_PATHWAYS,
    ensure_pathway_subprofile,
    get_current_user,
    get_effective_student_pathway,
    portal_route_for_pathway,
    require_pathway,
)
from app.database import get_db
from app.models.application import Application, ApplicationRequirementStatus
from app.models.course import Course
from app.models.enrollment import EnrollmentRecord
from app.models.institution import Institution
from app.models.matching import MatchingPreference
from app.models.profile import FirstYearProfile, StudentProfile, TransferProfile
from app.models.user import PathwayChangeLog, User
from app.models.workspace import (
    ApplicationRecommendation,
    SavedInstitution,
    StudentDocumentRecord,
    StudentEssay,
    StudentRecommender,
)
from app.schemas.profile import (
    FirstYearProfileSchema,
    FirstYearProfileUpdate,
    TransferProfileSchema,
    TransferProfileUpdate,
)
from app.services.articulation_engine import evaluate_student_transfer_profile
from app.services.matching_engine import run_matching_discovery
from app.services.profile_completion_engine import sync_profile_completion_pct
from app.services.routing_engine import compute_deadline_countdowns, normalize_legacy_status

router = APIRouter()


def _get_or_create_student_profile(db: Session, user: User, pathway: str) -> StudentProfile:
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
    if not profile:
        profile = StudentProfile(
            user_id=user.id,
            first_name=user.email.split("@")[0].capitalize() if user.email else "Student",
            last_name="",
            applicant_type=pathway,
            profile_completion_pct=15,
        )
        db.add(profile)
        db.flush()
    ensure_pathway_subprofile(db, profile, pathway)
    db.commit()
    db.refresh(profile)
    return profile


# ============================================================================
# FIRST-YEAR STUDENT OS (`/api/v1/first-year/*`)
# ============================================================================

@router.get("/first-year/profile", response_model=FirstYearProfileSchema, tags=["First-Year Student OS"])
def get_first_year_profile(
    current_user: User = Depends(require_pathway("first_year")),
    db: Session = Depends(get_db),
):
    profile = _get_or_create_student_profile(db, current_user, "first_year")
    fy = db.query(FirstYearProfile).filter(FirstYearProfile.profile_id == profile.id).first()
    return fy


@router.put("/first-year/profile", response_model=FirstYearProfileSchema, tags=["First-Year Student OS"])
def update_first_year_profile(
    payload: FirstYearProfileUpdate,
    current_user: User = Depends(require_pathway("first_year")),
    db: Session = Depends(get_db),
):
    profile = _get_or_create_student_profile(db, current_user, "first_year")
    fy = db.query(FirstYearProfile).filter(FirstYearProfile.profile_id == profile.id).first()
    updates = payload.model_dump(exclude_unset=True)
    if updates.get("secondary_school_country"):
        updates["secondary_school_country"] = updates["secondary_school_country"].strip().upper()[:2]

    for key, val in updates.items():
        setattr(fy, key, val)

    # Synchronize secondary EnrollmentRecord so requirements & matching engines reflect updates immediately
    if fy.secondary_school_name:
        sec_enr = (
            db.query(EnrollmentRecord)
            .filter(
                EnrollmentRecord.profile_id == profile.id,
                EnrollmentRecord.enrollment_type == "secondary",
            )
            .order_by(EnrollmentRecord.is_current_institution.desc(), EnrollmentRecord.created_at.desc())
            .first()
        )
        if not sec_enr:
            sec_enr = EnrollmentRecord(
                profile_id=profile.id,
                enrollment_type="secondary",
                enrollment_status="current",
                is_current_institution=True,
            )
            db.add(sec_enr)
        sec_enr.institution_name_manual = fy.secondary_school_name
        sec_enr.institution_country = fy.secondary_school_country or profile.country_of_residence or "HT"
        sec_enr.institution_city = fy.secondary_school_city
        sec_enr.expected_graduation = fy.graduation_date
        sec_enr.degree_type = fy.high_school_curriculum
        if fy.secondary_gpa is not None:
            sec_enr.cumulative_gpa = fy.secondary_gpa
        if fy.secondary_gpa_scale is not None:
            sec_enr.gpa_scale = fy.secondary_gpa_scale

    db.commit()
    db.refresh(fy)
    return fy


@router.get("/first-year/dashboard", tags=["First-Year Student OS"])
def get_first_year_dashboard(
    current_user: User = Depends(require_pathway("first_year")),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    profile = _get_or_create_student_profile(db, current_user, "first_year")
    fy = db.query(FirstYearProfile).filter(FirstYearProfile.profile_id == profile.id).first()

    completion_report = sync_profile_completion_pct(db, profile, user=current_user)
    db.commit()
    fy_completion_pct = completion_report.overall_percentage

    # Compute First-Year-specific profile completion breakdown
    has_identity = bool(profile.first_name and profile.last_name and profile.country_code)
    has_secondary_school = bool(fy and fy.secondary_school_name) or any(
        e.enrollment_type == "secondary" for e in (profile.enrollments or [])
    )
    has_curriculum_or_exams = bool(
        (fy and (fy.high_school_curriculum or fy.examination_system or fy.secondary_gpa is not None or fy.reported_grade_value))
        or any(e.cumulative_gpa is not None for e in (profile.enrollments or []))
    )
    has_tests = len(profile.standardized_tests or []) > 0
    has_activities = len(profile.extracurriculars or []) > 0
    has_financial = bool(profile.annual_budget_amount is not None or profile.financial_aid_interest)

    saved_rows = (
        db.query(SavedInstitution)
        .filter(SavedInstitution.profile_id == profile.id)
        .order_by(SavedInstitution.created_at.desc())
        .all()
    )
    saved_universities = [
        {
            "id": str(r.id),
            "institution_id": str(r.institution_id),
            "official_name": r.institution.official_name,
            "country_code": (r.institution.country_code or "").strip(),
            "city": r.institution.city,
            "accepts_first_year": bool(r.institution.accepts_first_year),
        }
        for r in saved_rows
        if r.institution and r.institution.accepts_first_year
    ]

    fy_apps = (
        db.query(Application)
        .filter(Application.profile_id == profile.id, Application.applicant_type == "first_year")
        .order_by(Application.updated_at.desc())
        .all()
    )

    upcoming_deadlines: List[Dict[str, Any]] = []
    missing_requirements: List[Dict[str, Any]] = []
    active_applications: List[Dict[str, Any]] = []

    for app in fy_apps:
        inst_name = app.institution.official_name if app.institution else "Institution"
        cc = (app.institution.country_code or "").strip() if app.institution else ""
        reqs = app.requirements_status or []
        completed_reqs = sum(1 for r in reqs if r.status == "completed")
        for r in reqs:
            if r.status not in ("completed", "not_applicable", "waived") and len(missing_requirements) < 12:
                missing_requirements.append(
                    {
                        "application_id": str(app.id),
                        "institution_name": inst_name,
                        "title": r.title,
                        "category": r.category,
                        "importance": r.importance,
                        "status": r.status,
                    }
                )
        dls = compute_deadline_countdowns(db, app.institution_id, "first_year") if app.institution_id else []
        for d in dls:
            is_passed = d.get("is_passed") if isinstance(d, dict) else getattr(d, "is_passed", False)
            if not is_passed and len(upcoming_deadlines) < 8:
                intake_term = d.get("intake_term") if isinstance(d, dict) else getattr(d, "intake_term", None)
                deadline_type = d.get("deadline_type") if isinstance(d, dict) else getattr(d, "deadline_type", None)
                deadline_date = d.get("deadline_date") if isinstance(d, dict) else getattr(d, "deadline_date", None)
                days_remaining = d.get("days_remaining") if isinstance(d, dict) else getattr(d, "days_remaining", None)
                verif_status = (
                    d.get("verification_status") if isinstance(d, dict) else getattr(d, "verification_status", None)
                )
                upcoming_deadlines.append(
                    {
                        "application_id": str(app.id),
                        "institution_name": inst_name,
                        "intake_term": intake_term,
                        "deadline_type": deadline_type,
                        "deadline_date": str(deadline_date) if deadline_date else None,
                        "days_remaining": days_remaining,
                        "verification_status": verif_status,
                    }
                )
        active_applications.append(
            {
                "id": str(app.id),
                "institution_id": str(app.institution_id),
                "institution_name": inst_name,
                "country_code": cc,
                "intended_major": app.intended_major,
                "intended_term": app.intended_term,
                "status": normalize_legacy_status(app.status),
                "readiness_pct": app.readiness_pct,
                "requirements_completed": completed_reqs,
                "requirements_total": len(reqs),
            }
        )

    essays = db.query(StudentEssay).filter(StudentEssay.profile_id == profile.id).all()
    completed_essays = sum(1 for e in essays if e.status in ("final", "completed", "ready"))

    recommenders_count = (
        db.query(func.count(StudentRecommender.id))
        .filter(StudentRecommender.profile_id == profile.id)
        .scalar()
        or 0
    )
    rec_links = (
        db.query(ApplicationRecommendation)
        .join(Application, Application.id == ApplicationRecommendation.application_id)
        .filter(Application.profile_id == profile.id, Application.applicant_type == "first_year")
        .all()
    )
    submitted_recs = sum(1 for rl in rec_links if rl.status in ("submitted", "completed"))

    pref = db.query(MatchingPreference).filter(MatchingPreference.profile_id == profile.id).first()
    match_res = run_matching_discovery(
        db=db,
        profile=profile,
        pref=pref,
        applicant_type="first_year",
        intended_major=profile.intended_major,
        countries=profile.preferred_countries if isinstance(profile.preferred_countries, list) and profile.preferred_countries else None,
        limit=4,
        persist=False,
    )

    return {
        "pathway": "first_year",
        "student_name": profile.preferred_first_name or profile.first_name or current_user.email.split("@")[0],
        "profile_completion_pct": fy_completion_pct,
        "onboarding_status": completion_report.onboarding_status,
        "onboarding_current_step": completion_report.onboarding_current_step,
        "recommended_next_action_key": completion_report.recommended_next_action_key,
        "recommended_next_action_default": completion_report.recommended_next_action_default,
        "completion_report": completion_report.model_dump(mode="json"),
        "completion_steps": {
            "identity": has_identity,
            "secondary_school": has_secondary_school,
            "curriculum_and_exams": has_curriculum_or_exams,
            "standardized_testing": has_tests,
            "extracurriculars": has_activities,
            "financial_plan": has_financial,
        },
        "first_year_profile": FirstYearProfileSchema.model_validate(fy).model_dump() if fy else None,
        "standardized_tests_count": len(profile.standardized_tests or []),
        "extracurriculars_count": len(profile.extracurriculars or []),
        "saved_universities_count": len(saved_universities),
        "saved_universities": saved_universities[:6],
        "active_applications_count": len(active_applications),
        "active_applications": active_applications,
        "upcoming_deadlines": upcoming_deadlines,
        "missing_requirements": missing_requirements,
        "essay_progress": {
            "total": len(essays),
            "completed": completed_essays,
            "in_progress": max(0, len(essays) - completed_essays),
        },
        "recommendation_progress": {
            "recommenders_saved": recommenders_count,
            "assigned_to_applications": len(rec_links),
            "completed": submitted_recs,
        },
        "financial_aid_progress": {
            "annual_budget_amount": float(profile.annual_budget_amount) if profile.annual_budget_amount is not None else None,
            "annual_budget_currency": (profile.annual_budget_currency or "USD").strip(),
            "financial_aid_interest": profile.financial_aid_interest or "not_specified",
            "configured": has_financial,
        },
        "personalized_recommendations": [
            {
                "institution_id": str(r.institution_id),
                "official_name": r.institution.official_name,
                "country_code": (r.institution.country_code or "").strip(),
                "city": r.institution.city,
                "match_category": r.match_category,
                "composite_score": r.composite_score,
            }
            for r in match_res.recommendations[:4]
        ],
    }


# ============================================================================
# TRANSFER STUDENT OS (`/api/v1/transfer/profile`, `/api/v1/transfer/dashboard`)
# ============================================================================

@router.get("/transfer/profile", response_model=TransferProfileSchema, tags=["Transfer Student OS"])
def get_transfer_profile(
    current_user: User = Depends(require_pathway("transfer")),
    db: Session = Depends(get_db),
):
    profile = _get_or_create_student_profile(db, current_user, "transfer")
    tp = db.query(TransferProfile).filter(TransferProfile.profile_id == profile.id).first()
    return tp


@router.put("/transfer/profile", response_model=TransferProfileSchema, tags=["Transfer Student OS"])
def update_transfer_profile(
    payload: TransferProfileUpdate,
    current_user: User = Depends(require_pathway("transfer")),
    db: Session = Depends(get_db),
):
    profile = _get_or_create_student_profile(db, current_user, "transfer")
    tp = db.query(TransferProfile).filter(TransferProfile.profile_id == profile.id).first()
    updates = payload.model_dump(exclude_unset=True)
    if updates.get("current_institution_country"):
        updates["current_institution_country"] = updates["current_institution_country"].strip().upper()[:2]

    if updates.get("current_institution_id"):
        inst = db.query(Institution).filter(Institution.id == updates["current_institution_id"]).first()
        if inst:
            updates.setdefault("current_institution_name", inst.official_name)
            updates.setdefault("current_institution_country", (inst.country_code or "US").strip()[:2])

    for key, val in updates.items():
        setattr(tp, key, val)

    if tp.intended_transfer_major:
        profile.intended_major = tp.intended_transfer_major

    # Synchronize college EnrollmentRecord so articulation & matching engines reflect updates immediately
    if tp.current_institution_name:
        col_enr = (
            db.query(EnrollmentRecord)
            .filter(
                EnrollmentRecord.profile_id == profile.id,
                EnrollmentRecord.enrollment_type.in_(["community_college", "undergraduate"]),
            )
            .order_by(EnrollmentRecord.is_current_institution.desc(), EnrollmentRecord.created_at.desc())
            .first()
        )
        if not col_enr:
            col_enr = EnrollmentRecord(
                profile_id=profile.id,
                enrollment_type="undergraduate",
                enrollment_status="current",
                is_current_institution=True,
            )
            db.add(col_enr)
        col_enr.institution_id = tp.current_institution_id
        col_enr.institution_name_manual = tp.current_institution_name
        col_enr.institution_country = tp.current_institution_country or profile.country_of_residence or "US"
        col_enr.academic_standing = tp.academic_standing
        col_enr.major = tp.intended_transfer_major
        if tp.cumulative_college_gpa is not None:
            col_enr.cumulative_gpa = tp.cumulative_college_gpa
        if tp.gpa_scale is not None:
            col_enr.gpa_scale = tp.gpa_scale
        if tp.earned_credits is not None:
            col_enr.total_credits_earned = tp.earned_credits

    db.commit()
    db.refresh(tp)
    return tp


@router.get("/transfer/dashboard", tags=["Transfer Student OS"])
def get_transfer_dashboard(
    current_user: User = Depends(require_pathway("transfer")),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    profile = _get_or_create_student_profile(db, current_user, "transfer")
    tp = db.query(TransferProfile).filter(TransferProfile.profile_id == profile.id).first()

    college_enrollments = [
        e for e in (profile.enrollments or []) if e.enrollment_type in ("community_college", "undergraduate")
    ]
    all_courses: List[Course] = []
    for enr in college_enrollments:
        all_courses.extend(enr.courses or [])

    courses_with_syllabi = sum(1 for c in all_courses if c.syllabus_document_id is not None or bool(c.description))
    total_earned_credits = (
        float(tp.earned_credits)
        if (tp and tp.earned_credits is not None and float(tp.earned_credits) > 0)
        else sum(float(e.total_credits_earned or 0) for e in college_enrollments)
        or sum(float(c.credit_hours or 0) for c in all_courses if c.status == "completed")
    )

    completion_report = sync_profile_completion_pct(db, profile, user=current_user)
    db.commit()
    tr_completion_pct = completion_report.overall_percentage

    has_identity = bool(profile.first_name and profile.last_name and profile.country_code)
    has_college = bool((tp and tp.current_institution_name) or len(college_enrollments) > 0)
    has_gpa_credits = bool(
        (tp and (tp.cumulative_college_gpa is not None or tp.reported_gpa_value))
        or any(e.cumulative_gpa is not None for e in college_enrollments)
    )
    has_courses = len(all_courses) > 0
    has_major = bool((tp and tp.intended_transfer_major) or profile.intended_major or profile.is_major_undecided)
    has_transcripts_ready = bool(tp and tp.transcript_status in ("unofficial_ready", "official_ready"))

    saved_rows = (
        db.query(SavedInstitution)
        .filter(SavedInstitution.profile_id == profile.id)
        .order_by(SavedInstitution.created_at.desc())
        .all()
    )
    saved_universities = [
        {
            "id": str(r.id),
            "institution_id": str(r.institution_id),
            "official_name": r.institution.official_name,
            "country_code": (r.institution.country_code or "").strip(),
            "city": r.institution.city,
            "accepts_transfer": bool(r.institution.accepts_transfer),
        }
        for r in saved_rows
        if r.institution and r.institution.accepts_transfer
    ]

    tr_apps = (
        db.query(Application)
        .filter(Application.profile_id == profile.id, Application.applicant_type == "transfer")
        .order_by(Application.updated_at.desc())
        .all()
    )

    upcoming_deadlines: List[Dict[str, Any]] = []
    missing_documents: List[Dict[str, Any]] = []
    active_applications: List[Dict[str, Any]] = []

    for app in tr_apps:
        inst_name = app.institution.official_name if app.institution else "Target Institution"
        cc = (app.institution.country_code or "").strip() if app.institution else ""
        reqs = app.requirements_status or []
        completed_reqs = sum(1 for r in reqs if r.status == "completed")
        for r in reqs:
            if r.status not in ("completed", "not_applicable", "waived") and len(missing_documents) < 12:
                missing_documents.append(
                    {
                        "application_id": str(app.id),
                        "institution_name": inst_name,
                        "title": r.title,
                        "category": r.category,
                        "importance": r.importance,
                        "status": r.status,
                    }
                )
        dls = compute_deadline_countdowns(db, app.institution_id, "transfer") if app.institution_id else []
        for d in dls:
            is_passed = d.get("is_passed") if isinstance(d, dict) else getattr(d, "is_passed", False)
            if not is_passed and len(upcoming_deadlines) < 8:
                intake_term = d.get("intake_term") if isinstance(d, dict) else getattr(d, "intake_term", None)
                deadline_type = d.get("deadline_type") if isinstance(d, dict) else getattr(d, "deadline_type", None)
                deadline_date = d.get("deadline_date") if isinstance(d, dict) else getattr(d, "deadline_date", None)
                days_remaining = d.get("days_remaining") if isinstance(d, dict) else getattr(d, "days_remaining", None)
                verif_status = (
                    d.get("verification_status") if isinstance(d, dict) else getattr(d, "verification_status", None)
                )
                upcoming_deadlines.append(
                    {
                        "application_id": str(app.id),
                        "institution_name": inst_name,
                        "intake_term": intake_term,
                        "deadline_type": deadline_type,
                        "deadline_date": str(deadline_date) if deadline_date else None,
                        "days_remaining": days_remaining,
                        "verification_status": verif_status,
                    }
                )
        active_applications.append(
            {
                "id": str(app.id),
                "institution_id": str(app.institution_id),
                "institution_name": inst_name,
                "country_code": cc,
                "intended_major": app.intended_major,
                "intended_term": app.intended_term,
                "status": normalize_legacy_status(app.status),
                "readiness_pct": app.readiness_pct,
                "requirements_completed": completed_reqs,
                "requirements_total": len(reqs),
            }
        )

    doc_records = (
        db.query(StudentDocumentRecord)
        .filter(
            StudentDocumentRecord.profile_id == profile.id,
            StudentDocumentRecord.document_category == "transcripts",
        )
        .all()
    )
    transcripts_completed = sum(1 for d in doc_records if d.readiness_status == "ready_for_portal")
    transcripts_pending = max(0, len(doc_records) - transcripts_completed)

    # Articulation & Prerequisite summary against top active transfer target (if any)
    articulation_status: Dict[str, Any] = {
        "target_institution_id": None,
        "target_institution_name": None,
        "tier1_officially_verified": 0,
        "tier2_historically_observed": 0,
        "tier3_ai_predicted": 0,
        "unverified_courses": len(all_courses),
        "officially_transferable_credits": 0.0,
        "major_applicable_credits": 0.0,
        "major_prerequisites_satisfied": [],
        "major_prerequisites_remaining": [],
    }
    primary_target = tr_apps[0].institution if (tr_apps and tr_apps[0].institution) else None
    if primary_target:
        art_eval = evaluate_student_transfer_profile(
            db=db,
            profile=profile,
            target_inst=primary_target,
            intended_major=(tr_apps[0].intended_major or (tp.intended_transfer_major if tp else None) or profile.intended_major),
        )
        articulation_status = {
            "target_institution_id": str(primary_target.id),
            "target_institution_name": primary_target.official_name,
            "tier1_officially_verified": art_eval.officially_verified_count,
            "tier2_historically_observed": art_eval.historically_observed_count,
            "tier3_ai_predicted": art_eval.ai_predicted_count,
            "unverified_courses": art_eval.unverified_course_count,
            "officially_transferable_credits": art_eval.officially_transferable_credits,
            "major_applicable_credits": art_eval.major_applicable_credits,
            "major_prerequisites_satisfied": art_eval.major_prerequisites_satisfied,
            "major_prerequisites_remaining": art_eval.major_prerequisites_remaining,
        }

    pref = db.query(MatchingPreference).filter(MatchingPreference.profile_id == profile.id).first()
    match_res = run_matching_discovery(
        db=db,
        profile=profile,
        pref=pref,
        applicant_type="transfer",
        intended_major=(tp.intended_transfer_major if tp and tp.intended_transfer_major else profile.intended_major),
        countries=profile.preferred_countries if isinstance(profile.preferred_countries, list) and profile.preferred_countries else None,
        limit=4,
        persist=False,
    )

    return {
        "pathway": "transfer",
        "student_name": profile.preferred_first_name or profile.first_name or current_user.email.split("@")[0],
        "profile_completion_pct": tr_completion_pct,
        "onboarding_status": completion_report.onboarding_status,
        "onboarding_current_step": completion_report.onboarding_current_step,
        "recommended_next_action_key": completion_report.recommended_next_action_key,
        "recommended_next_action_default": completion_report.recommended_next_action_default,
        "completion_report": completion_report.model_dump(mode="json"),
        "completion_steps": {
            "identity": has_identity,
            "college_enrollment": has_college,
            "gpa_and_standing": has_gpa_credits,
            "completed_courses": has_courses,
            "transfer_major": has_major,
            "transcript_readiness": has_transcripts_ready,
        },
        "transfer_profile": TransferProfileSchema.model_validate(tp).model_dump() if tp else None,
        "institutions_attended": [
            {
                "id": str(e.id),
                "name": e.institution_name_manual or (e.institution.official_name if e.institution else "College"),
                "country_code": (e.institution_country or "").strip(),
                "enrollment_type": e.enrollment_type,
                "is_current": bool(e.is_current_institution),
                "cumulative_gpa": float(e.cumulative_gpa) if e.cumulative_gpa is not None else None,
                "gpa_scale": float(e.gpa_scale) if e.gpa_scale is not None else 4.0,
                "credits_earned": float(e.total_credits_earned) if e.total_credits_earned is not None else 0.0,
                "courses_count": len(e.courses or []),
            }
            for e in college_enrollments
        ],
        "saved_universities_count": len(saved_universities),
        "saved_universities": saved_universities[:6],
        "active_applications_count": len(active_applications),
        "active_applications": active_applications,
        "transcript_progress": {
            "status": tp.transcript_status if tp else "pending",
            "completed_records": transcripts_completed,
            "pending_records": transcripts_pending,
            "colleges_reported": len(college_enrollments) or (1 if (tp and tp.current_institution_name) else 0),
        },
        "credit_evaluation_progress": {
            "earned_credits": round(total_earned_credits, 1),
            "credit_system": tp.credit_system if tp and tp.credit_system else "semester_hours",
            "completed_courses_count": len(all_courses),
            "courses_with_syllabi": courses_with_syllabi,
            "courses_missing_syllabi": max(0, len(all_courses) - courses_with_syllabi),
        },
        "articulation_status": articulation_status,
        "upcoming_deadlines": upcoming_deadlines,
        "missing_documents": missing_documents,
        "personalized_recommendations": [
            {
                "institution_id": str(r.institution_id),
                "official_name": r.institution.official_name,
                "country_code": (r.institution.country_code or "").strip(),
                "city": r.institution.city,
                "match_category": r.match_category,
                "composite_score": r.composite_score,
                "score_transfer": r.score_transfer,
            }
            for r in match_res.recommendations[:4]
        ],
    }


# ============================================================================
# ACCOUNT SETTINGS — PATHWAY STATUS & HISTORICAL WORKSPACE INVENTORY
# ============================================================================

@router.get("/account/pathway-status", tags=["Account Settings"])
def get_account_pathway_status(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    pathway = (
        get_effective_student_pathway(db, current_user)
        if current_user.role == "student"
        else current_user.applicant_type
    )
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == current_user.id).first()

    counts_by_pathway = {"first_year": 0, "transfer": 0, "graduate": 0}
    if profile:
        for pw, cnt in (
            db.query(Application.applicant_type, func.count(Application.id))
            .filter(Application.profile_id == profile.id)
            .group_by(Application.applicant_type)
            .all()
        ):
            if pw:
                counts_by_pathway[pw] = int(cnt)

    logs = (
        db.query(PathwayChangeLog)
        .filter(PathwayChangeLog.user_id == current_user.id)
        .order_by(PathwayChangeLog.created_at.desc())
        .limit(10)
        .all()
    )

    return {
        "email": current_user.email,
        "role": current_user.role,
        "applicant_type": pathway,
        "requires_pathway_selection": current_user.role == "student" and pathway not in VALID_STUDENT_PATHWAYS,
        "portal_route": portal_route_for_pathway(pathway),
        "pathway_confirmed_at": current_user.pathway_confirmed_at,
        "pathway_change_count": current_user.pathway_change_count or 0,
        "applications_by_pathway": counts_by_pathway,
        "change_history": [
            {
                "id": str(lg.id),
                "from_pathway": lg.from_pathway,
                "to_pathway": lg.to_pathway,
                "reason": lg.reason,
                "preserved_applications_count": lg.preserved_applications_count,
                "created_at": lg.created_at,
            }
            for lg in logs
        ],
    }
