import csv
from datetime import date, datetime, timedelta, timezone
import io
import re
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import PlainTextResponse
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from app.api.deps import (
    VALID_STUDENT_PATHWAYS,
    get_current_user,
    get_effective_student_pathway,
    require_admin_claims,
)
from app.core.auth_provider import UserClaims
from app.core.security_logging import log_security_event
from app.database import get_db
from app.models.application import Application
from app.models.institution import Institution
from app.models.profile import StudentProfile
from app.models.requirements import (
    CountryQualification,
    Deadline,
    InstitutionApplicationFee,
    InstitutionRequirement,
    REQUIREMENT_CATEGORIES_26,
    REQUIREMENT_VERIFICATION_STATUSES_7,
    RequirementChangeAudit,
    RequirementCondition,
    RequirementIssueReport,
    RequirementSource,
    RequirementTemplate,
    normalize_requirement_verification_status,
)
from app.models.user import User
from app.schemas.requirements import (
    AdminBulkRequirementImportRequest,
    AdminCountryCoverageMetricSchema,
    AdminRequirementCreateRequest,
    AdminRequirementDecisionRequest,
    AdminRequirementPatchRequest,
    AdminRequirementRowSchema,
    AdminRequirementsDashboardResponseSchema,
    AdminResolveIssueReportRequest,
    ApplicationReadinessReportSchema,
    ApplicationRequirementsEvaluationResponseSchema,
    CountryQualificationSchema,
    DeadlineSchema,
    DynamicChecklistResponseSchema,
    InstitutionAdmissionsSummarySchema,
    InstitutionApplicationFeeSchema,
    InstitutionRequirementsOverviewSummarySchema,
    RequirementChangeAuditSchema,
    RequirementIssueReportCreateRequest,
    RequirementIssueReportSchema,
    RequirementSourceSchema,
)
from app.services.application_requirements_engine import (
    _is_effectively_verified_official,
    _serialize_deadline_item,
    evaluate_application_requirements,
    infer_canonical_requirement_category,
    sync_mutable_application_readiness,
)
from app.services.profile_completion_engine import assert_application_mutable
from app.services.requirements_engine import (
    _serialize_deadline,
    evaluate_dynamic_checklist,
    get_institution_admissions_summary,
)

router = APIRouter()

VALID_IMPORTANCE_VALUES = (
    "required",
    "optional",
    "conditional",
    "unknown",
    "recommended",
    "strongly_recommended",
    "not_accepted",
)

VALID_APPLICANT_PATHWAY_VALUES = (
    "first_year",
    "transfer",
    "international_first_year",
    "international_transfer",
    "all",
)

VALID_CLASSIFICATION_VALUES = ("domestic", "international", "all")

VALID_ISSUE_TYPES = (
    "outdated_requirement",
    "incorrect_threshold",
    "wrong_deadline_or_fee",
    "broken_source_link",
    "missing_requirement",
    "other",
)

CATEGORY_TO_DEFAULT_TEMPLATE: Dict[str, Dict[str, Any]] = {
    "academic_qualifications": {
        "template_key": "secondary_qualification:national_diploma",
        "requirement_type": "secondary_qualification",
        "requirement_subtype": "national_diploma",
        "display_name": "Academic Qualification Requirement",
        "category": "academic",
    },
    "high_school_transcripts": {
        "template_key": "official_transcript:high_school",
        "requirement_type": "official_transcript",
        "requirement_subtype": "high_school",
        "display_name": "Official High School Transcript",
        "category": "document",
    },
    "college_transcripts": {
        "template_key": "official_transcript:college_all",
        "requirement_type": "official_transcript",
        "requirement_subtype": "college_all",
        "display_name": "Official College / University Transcript(s)",
        "category": "document",
    },
    "standardized_examinations": {
        "template_key": "standardized_test:sat_act",
        "requirement_type": "standardized_test",
        "requirement_subtype": "sat_act",
        "display_name": "Standardized Examination Requirement",
        "category": "exam",
    },
    "english_proficiency": {
        "template_key": "english_proficiency:toefl_ielts_det",
        "requirement_type": "english_proficiency",
        "requirement_subtype": "toefl_ielts_det",
        "display_name": "English Language Proficiency",
        "category": "exam",
    },
    "french_proficiency": {
        "template_key": "language_proficiency:french_b2",
        "requirement_type": "language_proficiency",
        "requirement_subtype": "french_b2",
        "display_name": "French Language Proficiency",
        "category": "exam",
    },
    "other_language_qualifications": {
        "template_key": "language_proficiency:german_c1",
        "requirement_type": "language_proficiency",
        "requirement_subtype": "other_language",
        "display_name": "Additional Language Proficiency",
        "category": "exam",
    },
    "personal_statements": {
        "template_key": "personal_statement:essay",
        "requirement_type": "personal_statement",
        "requirement_subtype": "essay",
        "display_name": "Personal Statement",
        "category": "document",
    },
    "supplemental_essays": {
        "template_key": "supplemental_essay:short_questions",
        "requirement_type": "personal_statement",
        "requirement_subtype": "supplemental_essay",
        "display_name": "Supplemental Essays",
        "category": "document",
    },
    "recommendations": {
        "template_key": "recommendation_letter:academic_ref",
        "requirement_type": "recommendation_letter",
        "requirement_subtype": "academic_ref",
        "display_name": "Letters of Recommendation",
        "category": "document",
    },
    "counselor_recommendations": {
        "template_key": "counselor_recommendation:school_report",
        "requirement_type": "recommendation_letter",
        "requirement_subtype": "counselor",
        "display_name": "Counselor Recommendation & School Report",
        "category": "document",
    },
    "teacher_recommendations": {
        "template_key": "teacher_recommendation:academic_eval",
        "requirement_type": "recommendation_letter",
        "requirement_subtype": "teacher",
        "display_name": "Teacher Recommendation(s)",
        "category": "document",
    },
    "academic_references": {
        "template_key": "recommendation_letter:academic_ref",
        "requirement_type": "recommendation_letter",
        "requirement_subtype": "academic_ref",
        "display_name": "Academic Reference(s)",
        "category": "document",
    },
    "extracurricular_activities": {
        "template_key": "extracurricular_activities:holistic_list",
        "requirement_type": "extracurricular_activities",
        "requirement_subtype": "activities_list",
        "display_name": "Extracurricular Activities Profile",
        "category": "academic",
    },
    "resume_or_cv": {
        "template_key": "resume_cv:academic_resume",
        "requirement_type": "resume_or_cv",
        "requirement_subtype": "cv",
        "display_name": "Résumé or Curriculum Vitae",
        "category": "document",
    },
    "portfolio": {
        "template_key": "portfolio:creative_audition",
        "requirement_type": "portfolio",
        "requirement_subtype": "creative_portfolio",
        "display_name": "Portfolio / Creative Submission",
        "category": "document",
    },
    "interviews": {
        "template_key": "interview:admissions_interview",
        "requirement_type": "interview",
        "requirement_subtype": "shortlisted_interview",
        "display_name": "Admissions Interview",
        "category": "exam",
    },
    "application_fees": {
        "template_key": "application_fee:undergrad_fee",
        "requirement_type": "application_fee",
        "requirement_subtype": "undergrad_fee",
        "display_name": "Application Processing Fee",
        "category": "administrative",
    },
    "financial_documentation": {
        "template_key": "financial_documentation:intl_sponsor_bank",
        "requirement_type": "financial_documentation",
        "requirement_subtype": "intl_sponsor_bank",
        "display_name": "Financial Support Documentation",
        "category": "financial",
    },
    "scholarship_documentation": {
        "template_key": "scholarship_documentation:aid_dossier",
        "requirement_type": "scholarship_documentation",
        "requirement_subtype": "scholarship_dossier",
        "display_name": "Scholarship Supporting Documentation",
        "category": "financial",
    },
    "international_applicant_documents": {
        "template_key": "credential_evaluation:foreign_eval",
        "requirement_type": "credential_evaluation",
        "requirement_subtype": "foreign_eval",
        "display_name": "International Applicant Credential & Translation Documents",
        "category": "document",
    },
    "course_descriptions": {
        "template_key": "course_descriptions:syllabi_intl",
        "requirement_type": "course_descriptions",
        "requirement_subtype": "syllabi_intl",
        "display_name": "Course Descriptions / Syllabi",
        "category": "document",
    },
    "transfer_credits": {
        "template_key": "minimum_credits:transfer_min_credits",
        "requirement_type": "minimum_credits",
        "requirement_subtype": "transfer_min_credits",
        "display_name": "Transfer Credits Requirement",
        "category": "academic",
    },
    "program_prerequisites": {
        "template_key": "prerequisite_courses:major_specific",
        "requirement_type": "prerequisite_courses",
        "requirement_subtype": "major_specific",
        "display_name": "Program Prerequisite Coursework",
        "category": "academic",
    },
    "application_deadlines": {
        "template_key": "application_form:portal",
        "requirement_type": "application_form",
        "requirement_subtype": "portal",
        "display_name": "Application Deadline & Submission Window",
        "category": "administrative",
    },
    "additional_institution_specific": {
        "template_key": "application_form:portal",
        "requirement_type": "additional_requirement",
        "requirement_subtype": "institution_specific",
        "display_name": "Institution-Specific Requirement",
        "category": "administrative",
    },
}

_XSS_PATTERN = re.compile(
    r"(<\s*/?\s*(script|iframe|object|embed|svg|img|style|link|meta)\b|javascript\s*:|vbscript\s*:|on\w+\s*=)",
    re.IGNORECASE,
)


def _sanitize_plain_text(value: Optional[str], field_label: str) -> Optional[str]:
    if value is None:
        return None
    cleaned = value.replace("\x00", "").strip()
    if not cleaned:
        return None
    if _XSS_PATTERN.search(cleaned) or ("<" in cleaned and ">" in cleaned and re.search(r"<[a-zA-Z!/]", cleaned)):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid HTML/script markup rejected in '{field_label}'. Plain text only.",
        )
    return cleaned


def _validate_official_https_url(url_val: str, field_label: str = "official_source_url") -> str:
    clean = (url_val or "").strip()
    if _XSS_PATTERN.search(clean):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsafe URL rejected in '{field_label}'.",
        )
    parsed = urlparse(clean)
    if parsed.scheme != "https" or not parsed.netloc or "." not in parsed.netloc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"'{field_label}' must be a valid HTTPS official source URL.",
        )
    host_low = parsed.netloc.lower()
    if host_low in ("localhost", "127.0.0.1", "0.0.0.0") or host_low.endswith(".internal"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Private or local hostnames are prohibited in '{field_label}'.",
        )
    return clean


def _csv_safe_cell(val: Any) -> str:
    txt = "" if val is None else str(val)
    if txt and txt[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{txt}"
    return txt


def _resolve_admin_actor(db: Session, claims: UserClaims) -> Tuple[Optional[User], Optional[UUID], str, str]:
    user = db.query(User).filter(User.external_auth_id == claims.user_id).first()
    uid = user.id if user else None
    email = (user.email if user and user.email else claims.email) or "admin@uniglobe.edu"
    role = claims.role or (user.role if user else "admin")
    return user, uid, email, role


def _resolve_template_for_category(
    db: Session,
    category: str,
    minimum_value: Optional[str] = None,
    pathway: str = "first_year",
) -> RequirementTemplate:
    # Specialize academic_qualifications to minimum_gpa when a numeric/GPA threshold is specified
    if category == "academic_qualifications" and minimum_value and any(ch.isdigit() for ch in minimum_value):
        tkey = "minimum_gpa:transfer_cumulative" if "transfer" in pathway else "minimum_gpa:high_school"
        tpl = db.query(RequirementTemplate).filter(RequirementTemplate.template_key == tkey).first()
        if tpl:
            return tpl

    spec = CATEGORY_TO_DEFAULT_TEMPLATE.get(category) or CATEGORY_TO_DEFAULT_TEMPLATE["additional_institution_specific"]
    tpl = db.query(RequirementTemplate).filter(RequirementTemplate.template_key == spec["template_key"]).first()
    if tpl:
        return tpl
    tpl = RequirementTemplate(
        template_key=spec["template_key"],
        requirement_type=spec["requirement_type"],
        requirement_subtype=spec["requirement_subtype"],
        display_name=spec["display_name"],
        category=spec["category"],
        default_importance="required",
        can_be_satisfied_from_profile=True,
    )
    db.add(tpl)
    db.flush()
    return tpl


def _get_owned_application_with_pathway_guard(
    db: Session,
    current_user: User,
    application_id: UUID,
) -> Tuple[StudentProfile, Application, Institution]:
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == current_user.id).first()
    app_row = (
        db.query(Application)
        .options(joinedload(Application.institution))
        .filter(Application.id == application_id)
        .first()
    )
    if not app_row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application workspace not found.")

    if not profile or app_row.profile_id != profile.id:
        log_security_event(
            "application_requirements_cross_user_blocked",
            "blocked",
            actor_user_id=str(current_user.id),
            resource_type="application",
            resource_id=str(application_id),
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied to another student's application requirements.",
        )

    if current_user.role == "student":
        account_pathway = get_effective_student_pathway(db, current_user, persist_if_deterministic=False)
        if (
            account_pathway in VALID_STUDENT_PATHWAYS
            and app_row.applicant_type in VALID_STUDENT_PATHWAYS
            and app_row.applicant_type != account_pathway
        ):
            log_security_event(
                "application_requirements_cross_pathway_blocked",
                "blocked",
                actor_user_id=str(current_user.id),
                resource_type="application",
                resource_id=str(application_id),
                details={"account_pathway": account_pathway, "app_pathway": app_row.applicant_type},
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"Cross-pathway access denied: a '{account_pathway}' student account cannot access "
                    f"'{app_row.applicant_type}' application requirements."
                ),
            )

    inst = app_row.institution or db.query(Institution).filter(Institution.id == app_row.institution_id).first()
    if not inst:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target institution not found.")
    return profile, app_row, inst


def _serialize_admin_requirement_row(req: InstitutionRequirement) -> AdminRequirementRowSchema:
    inst = req.institution
    tpl = req.template
    norm_status, _ = _is_effectively_verified_official(req.verification_status, req.expires_at)
    return AdminRequirementRowSchema(
        id=req.id,
        institution_id=req.institution_id,
        institution_name=inst.official_name if inst else "Institution",
        country_code=((req.country_code or (inst.country_code if inst else "US")) or "US").strip(),
        requirement_category=infer_canonical_requirement_category(req, tpl),
        title=req.title_override or (tpl.display_name if tpl else "Admission Requirement"),
        description=req.description_override or (tpl.description if tpl else None),
        institution_specific_notes=req.institution_specific_notes,
        applicant_type=req.applicant_type,
        applicant_classification=req.applicant_classification or "all",
        degree_level=req.degree_level or "undergraduate",
        degree_name=req.degree_name,
        program_name_filter=req.program_name_filter,
        academic_year=req.academic_year,
        intake_term=req.intake_term,
        application_cycle=req.application_cycle,
        importance=req.importance,
        quantity=req.quantity or 1,
        minimum_value=req.minimum_value,
        maximum_value=req.maximum_value,
        fee_amount=float(req.fee_amount) if req.fee_amount is not None else None,
        fee_currency=req.fee_currency.strip() if req.fee_currency else None,
        fee_waiver_available=req.fee_waiver_available,
        verification_status=norm_status,
        source_id=req.source_id,
        source_name=req.source_name,
        source_url=req.source_url,
        evidence_summary=req.evidence_summary or (req.source.evidence_summary if req.source else None),
        retrieved_at=req.retrieved_at,
        verified_at=req.verified_at,
        reviewer_name=req.reviewer_name,
        reviewer_notes=req.reviewer_notes,
        expires_at=req.expires_at,
        updated_at=req.updated_at,
    )


# ============================================================================
# 1. PUBLIC INSTITUTION REQUIREMENTS, SUMMARIES, SOURCES, QUALIFICATIONS
#    (Strictly zero private student information exposed!)
# ============================================================================
@router.get(
    "/institutions/{institution_id}/requirements",
    response_model=InstitutionAdmissionsSummarySchema,
    tags=["Admissions Requirements"],
)
def get_institution_requirements(
    institution_id: UUID,
    applicant_type: Optional[str] = Query(
        None,
        description="Filter by pathway: first_year, transfer, international_first_year, international_transfer, all",
    ),
    major: Optional[str] = Query(None, description="Optional intended major filter"),
    academic_year: str = Query("2026-2027", description="Target admissions cycle"),
    db: Session = Depends(get_db),
):
    """
    Public endpoint returning source-verified admission requirements, deadlines, application fees,
    sources, and country qualifications for an institution. Never fabricates requirements when unverified.
    """
    institution = db.query(Institution).filter(Institution.id == institution_id).first()
    if not institution:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Institution not found.")

    return get_institution_admissions_summary(
        db=db,
        institution=institution,
        applicant_type=applicant_type,
        intended_major=major,
        academic_year=academic_year,
    )


@router.get(
    "/institutions/{institution_id}/requirements/summary",
    response_model=InstitutionRequirementsOverviewSummarySchema,
    tags=["Admissions Requirements"],
)
def get_institution_requirements_overview_summary(
    institution_id: UUID,
    academic_year: str = Query("2026-2027"),
    db: Session = Depends(get_db),
):
    """
    Section 12: Compact overview summary of an institution's First-Year vs. Transfer requirement
    coverage, verification states, categories covered, deadlines, native-currency application fees,
    and official supporting sources. Never exposes private student data.
    """
    institution = db.query(Institution).filter(Institution.id == institution_id).first()
    if not institution:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Institution not found.")

    reqs = (
        db.query(InstitutionRequirement)
        .options(joinedload(InstitutionRequirement.template), joinedload(InstitutionRequirement.source))
        .filter(
            InstitutionRequirement.institution_id == institution.id,
            InstitutionRequirement.is_current == True,
            InstitutionRequirement.academic_year == academic_year,
            InstitutionRequirement.verification_status != "rejected",
        )
        .all()
    )

    verified_cnt = 0
    awaiting_cnt = 0
    exp_conf_cnt = 0
    fy_cnt = 0
    tr_cnt = 0
    cats = set()
    verif_dates: List[datetime] = []

    for r in reqs:
        norm_st, is_ver = _is_effectively_verified_official(r.verification_status, r.expires_at)
        cats.add(infer_canonical_requirement_category(r, r.template))
        if is_ver:
            verified_cnt += 1
            if r.verified_at:
                verif_dates.append(r.verified_at)
        elif norm_st in ("expired", "conflicting_information"):
            exp_conf_cnt += 1
        else:
            awaiting_cnt += 1

        if r.applicant_type in ("first_year", "international_first_year", "all"):
            fy_cnt += 1
        if r.applicant_type in ("transfer", "international_transfer", "all"):
            tr_cnt += 1

    dls = (
        db.query(Deadline)
        .filter(
            Deadline.institution_id == institution.id,
            Deadline.is_current == True,
            Deadline.academic_year == academic_year,
            Deadline.verification_status != "rejected",
        )
        .order_by(Deadline.deadline_date.asc().nulls_last())
        .all()
    )
    fees = (
        db.query(InstitutionApplicationFee)
        .filter(
            InstitutionApplicationFee.institution_id == institution.id,
            InstitutionApplicationFee.is_current == True,
            InstitutionApplicationFee.academic_year == academic_year,
            InstitutionApplicationFee.verification_status != "rejected",
        )
        .all()
    )
    sources = (
        db.query(RequirementSource)
        .filter(RequirementSource.institution_id == institution.id, RequirementSource.is_active == True)
        .order_by(RequirementSource.verified_at.desc().nulls_last())
        .all()
    )

    has_researched = len(reqs) > 0
    has_verified = verified_cnt > 0
    notice = None
    if not has_verified:
        notice = (
            f"Officially verified admission requirements are not yet confirmed for {institution.official_name}."
            if not has_researched
            else f"{len(reqs)} researched requirement(s) exist for {institution.official_name} and await administrative verification."
        )

    return InstitutionRequirementsOverviewSummarySchema(
        institution_id=institution.id,
        official_name=institution.official_name,
        country_code=(institution.country_code or "US").strip(),
        academic_year=academic_year,
        has_researched_requirements=has_researched,
        has_verified_requirements=has_verified,
        total_requirements=len(reqs),
        verified_official_count=verified_cnt,
        awaiting_review_count=awaiting_cnt,
        expired_or_conflicting_count=exp_conf_cnt,
        first_year_requirements_count=fy_cnt,
        transfer_requirements_count=tr_cnt,
        categories_covered=sorted(cats),
        most_recent_verification_at=max(verif_dates) if verif_dates else None,
        coverage_notice=notice,
        deadlines=[_serialize_deadline_item(d) for d in dls],
        application_fees=[
            InstitutionApplicationFeeSchema(
                id=f.id,
                institution_id=f.institution_id,
                country_code=f.country_code,
                applicant_pathway=f.applicant_pathway,
                applicant_classification=f.applicant_classification,
                degree_level=f.degree_level,
                program_name_filter=f.program_name_filter,
                academic_year=f.academic_year,
                intake_term=f.intake_term,
                application_cycle=f.application_cycle,
                fee_amount=float(f.fee_amount) if f.fee_amount is not None else None,
                fee_currency=f.fee_currency.strip() if f.fee_currency else None,
                is_free_application=f.is_free_application,
                fee_waiver_available=f.fee_waiver_available,
                fee_waiver_eligibility_notes=f.fee_waiver_eligibility_notes,
                payment_notes=f.payment_notes,
                source_id=f.source_id,
                official_source_url=f.official_source_url,
                source_title=f.source_title,
                publishing_institution=f.publishing_institution,
                verification_status=normalize_requirement_verification_status(f.verification_status),
                retrieved_at=f.retrieved_at,
                verified_at=f.verified_at,
                reviewer_name=f.reviewer_name,
                expires_at=f.expires_at,
            )
            for f in fees
        ],
        sources=[
            RequirementSourceSchema(
                id=s.id,
                institution_id=s.institution_id,
                country_code=s.country_code,
                source_title=s.source_title,
                official_source_url=s.official_source_url,
                publishing_institution=s.publishing_institution,
                evidence_summary=s.evidence_summary,
                source_type=s.source_type,
                verification_status=normalize_requirement_verification_status(s.verification_status),
                retrieved_at=s.retrieved_at,
                verified_at=s.verified_at,
                reviewer_name=s.reviewer_name,
                reviewer_notes=s.reviewer_notes,
                expires_at=s.expires_at,
                supported_requirements_count=sum(1 for r in reqs if r.source_id == s.id),
            )
            for s in sources
        ],
    )


@router.get(
    "/institutions/{institution_id}/requirements/sources",
    response_model=List[RequirementSourceSchema],
    tags=["Admissions Requirements"],
)
def list_institution_requirement_sources(
    institution_id: UUID,
    db: Session = Depends(get_db),
):
    institution = db.query(Institution).filter(Institution.id == institution_id).first()
    if not institution:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Institution not found.")

    sources = (
        db.query(RequirementSource)
        .filter(RequirementSource.institution_id == institution.id, RequirementSource.is_active == True)
        .order_by(RequirementSource.verified_at.desc().nulls_last(), RequirementSource.created_at.desc())
        .all()
    )
    req_counts = dict(
        db.query(InstitutionRequirement.source_id, func.count(InstitutionRequirement.id))
        .filter(
            InstitutionRequirement.institution_id == institution.id,
            InstitutionRequirement.is_current == True,
            InstitutionRequirement.source_id.isnot(None),
        )
        .group_by(InstitutionRequirement.source_id)
        .all()
    )
    return [
        RequirementSourceSchema(
            id=s.id,
            institution_id=s.institution_id,
            country_code=s.country_code,
            source_title=s.source_title,
            official_source_url=s.official_source_url,
            publishing_institution=s.publishing_institution,
            evidence_summary=s.evidence_summary,
            source_type=s.source_type,
            verification_status=normalize_requirement_verification_status(s.verification_status),
            retrieved_at=s.retrieved_at,
            verified_at=s.verified_at,
            reviewer_name=s.reviewer_name,
            reviewer_notes=s.reviewer_notes,
            expires_at=s.expires_at,
            supported_requirements_count=int(req_counts.get(s.id, 0)),
        )
        for s in sources
    ]


@router.get(
    "/institutions/{institution_id}/checklist",
    response_model=DynamicChecklistResponseSchema,
    tags=["Admissions Requirements"],
)
def get_personalized_checklist(
    institution_id: UUID,
    applicant_type: Optional[str] = Query(None, description="Override pathway: first_year or transfer"),
    major: Optional[str] = Query(None, description="Override intended major"),
    academic_year: str = Query("2026-2027"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Authenticated endpoint evaluating the logged-in student's Universal Student Profile
    against an institution's verified admission requirements.
    """
    institution = db.query(Institution).filter(Institution.id == institution_id).first()
    if not institution:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Institution not found.")

    profile = db.query(StudentProfile).filter(StudentProfile.user_id == current_user.id).first()
    return evaluate_dynamic_checklist(
        db=db,
        institution=institution,
        profile=profile,
        applicant_type=applicant_type,
        intended_major=major,
        academic_year=academic_year,
    )


@router.get(
    "/qualifications",
    response_model=List[CountryQualificationSchema],
    tags=["Admissions Requirements"],
)
def list_country_qualifications(
    country: Optional[str] = Query(None, description="ISO 3166-1 alpha-2 country code or system code (e.g. IB)"),
    db: Session = Depends(get_db),
):
    """Lists verified national examinations, secondary diplomas, and international qualification systems."""
    query = db.query(CountryQualification)
    if country:
        tok = country.strip().upper()
        query = query.filter(
            or_(
                CountryQualification.country_code == tok[:2],
                CountryQualification.system_code == tok,
            )
        )
    return query.order_by(CountryQualification.country_code.asc(), CountryQualification.qualification_type.asc()).all()


@router.get(
    "/deadlines/upcoming",
    response_model=List[DeadlineSchema],
    tags=["Admissions Requirements"],
)
def list_upcoming_deadlines(
    country: Optional[str] = Query(None, description="ISO 3166-1 alpha-2 country code"),
    applicant_type: Optional[str] = Query(None),
    days: int = Query(180, ge=1, le=730),
    db: Session = Depends(get_db),
):
    """Lists upcoming verified institutional application deadlines ordered chronologically."""
    today = date.today()
    cutoff = today + timedelta(days=days)
    query = (
        db.query(Deadline)
        .join(Institution, Institution.id == Deadline.institution_id)
        .filter(
            Deadline.is_current == True,
            Deadline.verification_status != "rejected",
            Deadline.deadline_date.isnot(None),
            Deadline.deadline_date >= today,
            Deadline.deadline_date <= cutoff,
        )
    )
    if country:
        query = query.filter(Institution.country_code == country.strip().upper()[:2])
    if applicant_type:
        query = query.filter(Deadline.applicant_type.in_([applicant_type, "all"]))
    rows = query.order_by(Deadline.deadline_date.asc()).limit(100).all()
    return [_serialize_deadline(d, today=today) for d in rows]


# ============================================================================
# 2. AUTHENTICATED STUDENT APPLICATION REQUIREMENTS & READINESS ENDPOINTS
#    (Sections 6, 7, 8, 12 — Ownership, Pathway Isolation & Snapshot Safety)
# ============================================================================
@router.get(
    "/applications/{application_id}/requirements",
    response_model=ApplicationRequirementsEvaluationResponseSchema,
    tags=["Application Requirements & Readiness"],
)
def get_application_requirements_evaluation(
    application_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile, app_row, inst = _get_owned_application_with_pathway_guard(db, current_user, application_id)
    return evaluate_application_requirements(
        db,
        institution=inst,
        profile=profile,
        applicant_pathway=app_row.applicant_type,
        application=app_row,
        program_name=app_row.intended_major,
        academic_year=app_row.academic_year or "2026-2027",
        intake_term=app_row.intended_term,
    )


@router.get(
    "/applications/{application_id}/requirements/readiness",
    response_model=ApplicationReadinessReportSchema,
    tags=["Application Requirements & Readiness"],
)
def get_application_requirements_readiness(
    application_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile, app_row, inst = _get_owned_application_with_pathway_guard(db, current_user, application_id)
    evaluation = evaluate_application_requirements(
        db,
        institution=inst,
        profile=profile,
        applicant_pathway=app_row.applicant_type,
        application=app_row,
        program_name=app_row.intended_major,
        academic_year=app_row.academic_year or "2026-2027",
        intake_term=app_row.intended_term,
    )
    return evaluation.readiness


@router.post(
    "/applications/{application_id}/requirements/refresh",
    response_model=ApplicationRequirementsEvaluationResponseSchema,
    tags=["Application Requirements & Readiness"],
)
def refresh_application_requirements_readiness(
    application_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile, app_row, _ = _get_owned_application_with_pathway_guard(db, current_user, application_id)
    assert_application_mutable(app_row, "refresh requirements readiness on a submitted application")
    return sync_mutable_application_readiness(db, app_row, profile)


@router.post(
    "/applications/{application_id}/requirements/report-issue",
    response_model=RequirementIssueReportSchema,
    status_code=status.HTTP_201_CREATED,
    tags=["Application Requirements & Readiness"],
)
def report_application_requirement_issue(
    application_id: UUID,
    payload: RequirementIssueReportCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _, app_row, inst = _get_owned_application_with_pathway_guard(db, current_user, application_id)
    issue_type = (payload.issue_type or "outdated_requirement").strip().lower()
    if issue_type not in VALID_ISSUE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid issue_type. Must be one of: {', '.join(VALID_ISSUE_TYPES)}.",
        )
    desc = _sanitize_plain_text(payload.description, "description")
    if not desc or len(desc) < 10:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please provide a clear description (at least 10 characters).",
        )
    suggested_url: Optional[str] = None
    if payload.suggested_official_url and payload.suggested_official_url.strip():
        suggested_url = _validate_official_https_url(
            payload.suggested_official_url,
            field_label="suggested_official_url",
        )

    req_row: Optional[InstitutionRequirement] = None
    if payload.requirement_id:
        req_row = (
            db.query(InstitutionRequirement)
            .options(joinedload(InstitutionRequirement.template))
            .filter(
                InstitutionRequirement.id == payload.requirement_id,
                InstitutionRequirement.institution_id == inst.id,
            )
            .first()
        )
        if not req_row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Specified requirement does not belong to this application's institution.",
            )

    report = RequirementIssueReport(
        application_id=app_row.id,
        institution_id=inst.id,
        requirement_id=req_row.id if req_row else None,
        reporter_user_id=current_user.id,
        applicant_pathway=app_row.applicant_type,
        issue_type=issue_type,
        description=desc,
        suggested_official_url=suggested_url,
        status="open",
    )
    db.add(report)
    db.flush()

    db.add(
        RequirementChangeAudit(
            entity_type="issue_report",
            requirement_id=req_row.id if req_row else None,
            institution_id=inst.id,
            action="issue_reported",
            actor_user_id=current_user.id,
            actor_email=current_user.email,
            actor_role=current_user.role or "student",
            reason_or_notes=desc,
            change_diff={
                "issue_report_id": str(report.id),
                "issue_type": issue_type,
                "suggested_official_url": suggested_url,
            },
        )
    )
    db.commit()
    db.refresh(report)

    req_title = (
        (req_row.title_override or (req_row.template.display_name if req_row.template else None))
        if req_row
        else None
    )
    return RequirementIssueReportSchema(
        id=report.id,
        application_id=report.application_id,
        institution_id=report.institution_id,
        institution_name=inst.official_name,
        requirement_id=report.requirement_id,
        requirement_title=req_title,
        applicant_pathway=report.applicant_pathway,
        issue_type=report.issue_type,
        description=report.description,
        suggested_official_url=report.suggested_official_url,
        status=report.status,
        admin_resolution_notes=report.admin_resolution_notes,
        reviewed_at=report.reviewed_at,
        created_at=report.created_at,
    )


# ============================================================================
# 3. ADMINISTRATIVE UNIVERSITY REQUIREMENTS DASHBOARD & REVIEW WORKFLOW
#    (Sections 4, 10, 11, 12, 14 — Strict RBAC `require_admin_claims`)
# ============================================================================
def _create_admin_requirement_internal(
    db: Session,
    item: AdminRequirementCreateRequest,
    actor_uid: Optional[UUID],
    actor_email: str,
    actor_role: str,
    action_label: str = "created",
) -> InstitutionRequirement:
    inst = db.query(Institution).filter(Institution.id == item.institution_id).first()
    if not inst:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target institution not found.")

    cat = item.requirement_category.strip().lower()
    if cat not in REQUIREMENT_CATEGORIES_26:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid requirement_category '{cat}'. Must be one of the 26 supported categories.",
        )

    pathway = item.applicant_pathway.strip().lower()
    if pathway not in VALID_APPLICANT_PATHWAY_VALUES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid applicant_pathway '{pathway}'.",
        )

    classification = item.applicant_classification.strip().lower()
    if classification not in VALID_CLASSIFICATION_VALUES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid applicant_classification '{classification}'.",
        )

    imp = item.importance.strip().lower()
    if imp not in VALID_IMPORTANCE_VALUES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid importance '{imp}'.",
        )

    verif = item.verification_status.strip().lower()
    if verif not in REQUIREMENT_VERIFICATION_STATUSES_7:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid verification_status '{verif}'. Must be one of: {', '.join(REQUIREMENT_VERIFICATION_STATUSES_7)}.",
        )

    clean_title = _sanitize_plain_text(item.title, "title")
    if not clean_title:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Requirement title is required.")
    clean_desc = _sanitize_plain_text(item.description, "description")
    clean_notes = _sanitize_plain_text(item.institution_specific_notes, "institution_specific_notes")
    clean_min = _sanitize_plain_text(item.minimum_value, "minimum_value")
    clean_max = _sanitize_plain_text(item.maximum_value, "maximum_value")
    clean_waiver_notes = _sanitize_plain_text(item.fee_waiver_eligibility_notes, "fee_waiver_eligibility_notes")

    src_title = _sanitize_plain_text(item.source.source_title, "source.source_title")
    src_pub = _sanitize_plain_text(item.source.publishing_institution, "source.publishing_institution")
    src_ev = _sanitize_plain_text(item.source.evidence_summary, "source.evidence_summary")
    src_url = _validate_official_https_url(item.source.official_source_url, "source.official_source_url")
    if not src_title or not src_pub:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Official source title and publishing institution are required.",
        )

    fee_curr: Optional[str] = None
    if item.fee_currency:
        fee_curr = item.fee_currency.strip().upper()
        if len(fee_curr) != 3 or not fee_curr.isalpha():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="fee_currency must be a 3-letter ISO 4217 currency code (e.g. USD, CAD, EUR, GBP, HTG).",
            )

    now = datetime.now(timezone.utc)
    is_verified = verif == "verified_official"

    src_row = RequirementSource(
        institution_id=inst.id,
        country_code=(inst.country_code or "").strip()[:2] or None,
        source_title=src_title,
        official_source_url=src_url,
        publishing_institution=src_pub,
        evidence_summary=src_ev,
        source_type=(item.source.source_type or "official_website").strip()[:50],
        verification_status=verif,
        retrieved_at=item.source.retrieved_at or now,
        verified_at=now if is_verified else None,
        verified_by_user_id=actor_uid if is_verified else None,
        reviewer_name=actor_email if is_verified else None,
        expires_at=item.source.expires_at,
        is_active=True,
    )
    db.add(src_row)
    db.flush()

    tpl = _resolve_template_for_category(db, cat, clean_min, pathway)
    req_row = InstitutionRequirement(
        institution_id=inst.id,
        country_code=(inst.country_code or "").strip()[:2] or None,
        program_name_filter=_sanitize_plain_text(item.program_name_filter, "program_name_filter"),
        requirement_template_id=tpl.id,
        requirement_category=cat,
        degree_level=(item.degree_level or "undergraduate").strip().lower()[:40],
        degree_name=_sanitize_plain_text(item.degree_name, "degree_name"),
        applicant_type=pathway,
        applicant_classification=classification,
        importance=imp,
        title_override=clean_title,
        description_override=clean_desc,
        institution_specific_notes=clean_notes,
        evidence_summary=src_ev,
        quantity=item.quantity,
        minimum_value=clean_min,
        maximum_value=clean_max,
        fee_amount=item.fee_amount,
        fee_currency=fee_curr,
        fee_waiver_available=item.fee_waiver_available,
        fee_waiver_eligibility_notes=clean_waiver_notes,
        academic_year=item.academic_year.strip(),
        intake_term=_sanitize_plain_text(item.intake_term, "intake_term"),
        application_cycle=_sanitize_plain_text(item.application_cycle, "application_cycle"),
        is_current=True,
        rule_config=item.rule_config or {},
        source_id=src_row.id,
        source_name=src_title[:200],
        source_type=src_row.source_type,
        source_url=src_url,
        retrieved_at=src_row.retrieved_at,
        verified_at=now if is_verified else None,
        verified_by_user_id=actor_uid if is_verified else None,
        reviewer_name=actor_email if is_verified else None,
        expires_at=item.source.expires_at,
        confidence_level="verified" if is_verified else "pending_review",
        verification_status=verif,
    )
    db.add(req_row)
    db.flush()

    for cond in item.conditions:
        db.add(
            RequirementCondition(
                requirement_id=req_row.id,
                condition_type=_sanitize_plain_text(cond.condition_type, "condition_type") or "custom",
                condition_field=_sanitize_plain_text(cond.condition_field, "condition_field") or "has_profile",
                condition_operator=_sanitize_plain_text(cond.condition_operator, "condition_operator") or "equals",
                condition_value=cond.condition_value,
                result_importance=_sanitize_plain_text(cond.result_importance, "result_importance") or "required",
                explanation=_sanitize_plain_text(cond.explanation, "explanation"),
            )
        )

    if item.fee_amount is not None and fee_curr:
        db.add(
            InstitutionApplicationFee(
                institution_id=inst.id,
                country_code=(inst.country_code or "").strip()[:2] or None,
                applicant_pathway=pathway,
                applicant_classification=classification,
                degree_level=req_row.degree_level,
                program_name_filter=req_row.program_name_filter,
                academic_year=req_row.academic_year,
                intake_term=req_row.intake_term,
                application_cycle=req_row.application_cycle,
                fee_amount=item.fee_amount,
                fee_currency=fee_curr,
                is_free_application=(float(item.fee_amount) == 0.0),
                fee_waiver_available=item.fee_waiver_available,
                fee_waiver_eligibility_notes=clean_waiver_notes,
                source_id=src_row.id,
                official_source_url=src_url,
                source_title=src_title,
                publishing_institution=src_pub,
                verification_status=verif,
                retrieved_at=src_row.retrieved_at,
                verified_at=now if is_verified else None,
                verified_by_user_id=actor_uid if is_verified else None,
                reviewer_name=actor_email if is_verified else None,
                is_current=True,
            )
        )

    db.add(
        RequirementChangeAudit(
            entity_type="requirement",
            requirement_id=req_row.id,
            source_id=src_row.id,
            institution_id=inst.id,
            action=action_label,
            from_verification_status=None,
            to_verification_status=verif,
            actor_user_id=actor_uid,
            actor_email=actor_email,
            actor_role=actor_role,
            reason_or_notes=f"Requirement '{clean_title}' ({cat}) {action_label}.",
            change_diff={
                "title": clean_title,
                "requirement_category": cat,
                "applicant_pathway": pathway,
                "importance": imp,
                "verification_status": verif,
                "official_source_url": src_url,
            },
        )
    )
    return req_row


@router.get(
    "/admin/university-requirements",
    response_model=AdminRequirementsDashboardResponseSchema,
    tags=["Admin University Requirements"],
)
def get_admin_university_requirements_dashboard(
    q: Optional[str] = Query(None, description="Search by institution name, requirement title, or source"),
    country: Optional[str] = Query(None, description="ISO-2 country filter"),
    applicant_pathway: Optional[str] = Query(None, description="first_year | transfer | all"),
    verification_status: Optional[str] = Query(None, description="Filter by 7-state verification status"),
    category: Optional[str] = Query(None, description="Filter by 26-category taxonomy"),
    limit: int = Query(200, ge=1, le=500),
    claims: UserClaims = Depends(require_admin_claims),
    db: Session = Depends(get_db),
):
    total_catalog = (
        db.query(func.count(Institution.id)).filter(Institution.is_published == True).scalar() or 0
    )

    active_reqs = (
        db.query(InstitutionRequirement)
        .options(
            joinedload(InstitutionRequirement.institution),
            joinedload(InstitutionRequirement.template),
            joinedload(InstitutionRequirement.source),
        )
        .filter(InstitutionRequirement.is_current == True)
        .order_by(InstitutionRequirement.updated_at.desc(), InstitutionRequirement.created_at.desc())
        .all()
    )

    researched_inst_ids = set()
    verified_inst_ids = set()
    fy_researched_ids = set()
    fy_verified_ids = set()
    tr_researched_ids = set()
    tr_verified_ids = set()

    verified_req_cnt = 0
    awaiting_cnt = 0
    expired_cnt = 0
    conflicting_cnt = 0
    rejected_cnt = 0
    missing_evidence_cnt = 0

    by_cc_researched: Dict[str, set] = {}
    by_cc_verified: Dict[str, set] = {}
    by_cc_fy_ver: Dict[str, set] = {}
    by_cc_tr_ver: Dict[str, set] = {}

    for r in active_reqs:
        norm_st, is_ver = _is_effectively_verified_official(r.verification_status, r.expires_at)
        cc = ((r.country_code or (r.institution.country_code if r.institution else "US")) or "US").strip().upper()[:2]

        if not r.source_url or not (r.evidence_summary or r.institution_specific_notes or (r.source and r.source.evidence_summary)):
            missing_evidence_cnt += 1

        if norm_st == "rejected":
            rejected_cnt += 1
            continue

        researched_inst_ids.add(r.institution_id)
        by_cc_researched.setdefault(cc, set()).add(r.institution_id)
        is_fy = r.applicant_type in ("first_year", "international_first_year", "all")
        is_tr = r.applicant_type in ("transfer", "international_transfer", "all")
        if is_fy:
            fy_researched_ids.add(r.institution_id)
        if is_tr:
            tr_researched_ids.add(r.institution_id)

        if is_ver:
            verified_req_cnt += 1
            verified_inst_ids.add(r.institution_id)
            by_cc_verified.setdefault(cc, set()).add(r.institution_id)
            if is_fy:
                fy_verified_ids.add(r.institution_id)
                by_cc_fy_ver.setdefault(cc, set()).add(r.institution_id)
            if is_tr:
                tr_verified_ids.add(r.institution_id)
                by_cc_tr_ver.setdefault(cc, set()).add(r.institution_id)
        elif norm_st == "expired":
            expired_cnt += 1
        elif norm_st == "conflicting_information":
            conflicting_cnt += 1
        else:
            awaiting_cnt += 1

    catalog_by_cc = dict(
        db.query(func.trim(Institution.country_code), func.count(Institution.id))
        .filter(Institution.is_published == True)
        .group_by(func.trim(Institution.country_code))
        .all()
    )
    relevant_ccs = sorted(
        set(by_cc_researched.keys()) | {"US", "CA", "HT", "FR", "GB"},
        key=lambda c: (-len(by_cc_verified.get(c, set())), -int(catalog_by_cc.get(c, 0)), c),
    )
    country_metrics = [
        AdminCountryCoverageMetricSchema(
            country_code=cc,
            total_catalog_institutions=int(catalog_by_cc.get(cc, 0)),
            researched_institutions=len(by_cc_researched.get(cc, set())),
            verified_institutions=len(by_cc_verified.get(cc, set())),
            first_year_verified_institutions=len(by_cc_fy_ver.get(cc, set())),
            transfer_verified_institutions=len(by_cc_tr_ver.get(cc, set())),
        )
        for cc in relevant_ccs
    ]

    # Apply dashboard list filters
    filtered_rows: List[AdminRequirementRowSchema] = []
    q_low = q.strip().lower() if q and q.strip() else None
    cc_filter = country.strip().upper()[:2] if country and country.strip() else None
    pw_filter = applicant_pathway.strip().lower() if applicant_pathway and applicant_pathway.strip() else None
    vs_filter = verification_status.strip().lower() if verification_status and verification_status.strip() else None
    cat_filter = category.strip().lower() if category and category.strip() else None

    for r in active_reqs:
        ser = _serialize_admin_requirement_row(r)
        if cc_filter and ser.country_code != cc_filter:
            continue
        if pw_filter and pw_filter != "all":
            if ser.applicant_type not in (pw_filter, f"international_{pw_filter}", "all"):
                continue
        if vs_filter and vs_filter != "all" and ser.verification_status != vs_filter:
            continue
        if cat_filter and cat_filter != "all" and ser.requirement_category != cat_filter:
            continue
        if q_low:
            hay = f"{ser.institution_name} {ser.title} {ser.source_name} {ser.requirement_category} {ser.country_code}".lower()
            if q_low not in hay:
                continue
        filtered_rows.append(ser)
        if len(filtered_rows) >= limit:
            break

    sources = (
        db.query(RequirementSource)
        .filter(RequirementSource.is_active == True)
        .order_by(RequirementSource.updated_at.desc())
        .limit(80)
        .all()
    )
    issue_rows = (
        db.query(RequirementIssueReport)
        .options(
            joinedload(RequirementIssueReport.institution),
            joinedload(RequirementIssueReport.requirement).joinedload(InstitutionRequirement.template),
        )
        .order_by(RequirementIssueReport.created_at.desc())
        .limit(50)
        .all()
    )
    open_issues_cnt = (
        db.query(func.count(RequirementIssueReport.id))
        .filter(RequirementIssueReport.status.in_(["open", "under_review"]))
        .scalar()
        or 0
    )

    return AdminRequirementsDashboardResponseSchema(
        total_catalog_institutions=total_catalog,
        institutions_with_researched_requirements=len(researched_inst_ids),
        institutions_with_verified_requirements=len(verified_inst_ids),
        first_year_researched_institutions=len(fy_researched_ids),
        first_year_verified_institutions=len(fy_verified_ids),
        transfer_researched_institutions=len(tr_researched_ids),
        transfer_verified_institutions=len(tr_verified_ids),
        total_requirement_records=len(active_reqs),
        verified_official_requirements=verified_req_cnt,
        requirements_awaiting_review=awaiting_cnt,
        expired_requirements=expired_cnt,
        conflicting_requirements=conflicting_cnt,
        rejected_requirements=rejected_cnt,
        missing_source_evidence_count=missing_evidence_cnt,
        open_student_issue_reports=open_issues_cnt,
        supported_categories=list(REQUIREMENT_CATEGORIES_26),
        supported_verification_statuses=list(REQUIREMENT_VERIFICATION_STATUSES_7),
        coverage_by_country=country_metrics,
        requirements=filtered_rows,
        sources=[
            RequirementSourceSchema(
                id=s.id,
                institution_id=s.institution_id,
                country_code=s.country_code,
                source_title=s.source_title,
                official_source_url=s.official_source_url,
                publishing_institution=s.publishing_institution,
                evidence_summary=s.evidence_summary,
                source_type=s.source_type,
                verification_status=normalize_requirement_verification_status(s.verification_status),
                retrieved_at=s.retrieved_at,
                verified_at=s.verified_at,
                reviewer_name=s.reviewer_name,
                reviewer_notes=s.reviewer_notes,
                expires_at=s.expires_at,
                supported_requirements_count=0,
            )
            for s in sources
        ],
        issue_reports=[
            RequirementIssueReportSchema(
                id=ir.id,
                application_id=ir.application_id,
                institution_id=ir.institution_id,
                institution_name=ir.institution.official_name if ir.institution else None,
                requirement_id=ir.requirement_id,
                requirement_title=(
                    ir.requirement.title_override
                    or (ir.requirement.template.display_name if ir.requirement and ir.requirement.template else None)
                )
                if ir.requirement
                else None,
                applicant_pathway=ir.applicant_pathway,
                issue_type=ir.issue_type,
                description=ir.description,
                suggested_official_url=ir.suggested_official_url,
                status=ir.status,
                admin_resolution_notes=ir.admin_resolution_notes,
                reviewed_at=ir.reviewed_at,
                created_at=ir.created_at,
            )
            for ir in issue_rows
        ],
    )


@router.post(
    "/admin/university-requirements",
    response_model=AdminRequirementRowSchema,
    status_code=status.HTTP_201_CREATED,
    tags=["Admin University Requirements"],
)
def admin_create_university_requirement(
    payload: AdminRequirementCreateRequest,
    claims: UserClaims = Depends(require_admin_claims),
    db: Session = Depends(get_db),
):
    _, actor_uid, actor_email, actor_role = _resolve_admin_actor(db, claims)
    req_row = _create_admin_requirement_internal(
        db=db,
        item=payload,
        actor_uid=actor_uid,
        actor_email=actor_email,
        actor_role=actor_role,
        action_label="created",
    )
    db.commit()
    db.refresh(req_row)
    log_security_event(
        "admin_university_requirement_created",
        "created",
        actor_user_id=str(actor_uid or claims.user_id),
        resource_type="institution_requirement",
        resource_id=str(req_row.id),
    )
    return _serialize_admin_requirement_row(req_row)


@router.patch(
    "/admin/university-requirements/{requirement_id}",
    response_model=AdminRequirementRowSchema,
    tags=["Admin University Requirements"],
)
def admin_update_university_requirement(
    requirement_id: UUID,
    payload: AdminRequirementPatchRequest,
    claims: UserClaims = Depends(require_admin_claims),
    db: Session = Depends(get_db),
):
    _, actor_uid, actor_email, actor_role = _resolve_admin_actor(db, claims)
    req_row = (
        db.query(InstitutionRequirement)
        .options(
            joinedload(InstitutionRequirement.institution),
            joinedload(InstitutionRequirement.template),
            joinedload(InstitutionRequirement.source),
        )
        .filter(InstitutionRequirement.id == requirement_id)
        .first()
    )
    if not req_row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Requirement not found.")

    prev_status = normalize_requirement_verification_status(req_row.verification_status)
    diff: Dict[str, Any] = {}

    if payload.requirement_category is not None:
        cat = payload.requirement_category.strip().lower()
        if cat not in REQUIREMENT_CATEGORIES_26:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid requirement_category.")
        diff["requirement_category"] = [req_row.requirement_category, cat]
        req_row.requirement_category = cat

    if payload.title is not None:
        clean_title = _sanitize_plain_text(payload.title, "title")
        if not clean_title:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Title cannot be empty.")
        diff["title"] = [req_row.title_override, clean_title]
        req_row.title_override = clean_title

    if payload.description is not None:
        clean_desc = _sanitize_plain_text(payload.description, "description")
        diff["description"] = [req_row.description_override, clean_desc]
        req_row.description_override = clean_desc

    if payload.institution_specific_notes is not None:
        clean_notes = _sanitize_plain_text(payload.institution_specific_notes, "institution_specific_notes")
        diff["institution_specific_notes"] = [req_row.institution_specific_notes, clean_notes]
        req_row.institution_specific_notes = clean_notes

    if payload.applicant_pathway is not None:
        pw = payload.applicant_pathway.strip().lower()
        if pw not in VALID_APPLICANT_PATHWAY_VALUES:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid applicant_pathway.")
        diff["applicant_type"] = [req_row.applicant_type, pw]
        req_row.applicant_type = pw

    if payload.applicant_classification is not None:
        cl = payload.applicant_classification.strip().lower()
        if cl not in VALID_CLASSIFICATION_VALUES:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid applicant_classification.")
        diff["applicant_classification"] = [req_row.applicant_classification, cl]
        req_row.applicant_classification = cl

    if payload.degree_level is not None:
        req_row.degree_level = payload.degree_level.strip().lower()[:40]
    if payload.degree_name is not None:
        req_row.degree_name = _sanitize_plain_text(payload.degree_name, "degree_name")
    if payload.program_name_filter is not None:
        req_row.program_name_filter = _sanitize_plain_text(payload.program_name_filter, "program_name_filter")
    if payload.academic_year is not None:
        req_row.academic_year = payload.academic_year.strip()
    if payload.intake_term is not None:
        req_row.intake_term = _sanitize_plain_text(payload.intake_term, "intake_term")
    if payload.application_cycle is not None:
        req_row.application_cycle = _sanitize_plain_text(payload.application_cycle, "application_cycle")

    if payload.importance is not None:
        imp = payload.importance.strip().lower()
        if imp not in VALID_IMPORTANCE_VALUES:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid importance.")
        diff["importance"] = [req_row.importance, imp]
        req_row.importance = imp

    if payload.quantity is not None:
        req_row.quantity = payload.quantity
    if payload.minimum_value is not None:
        req_row.minimum_value = _sanitize_plain_text(payload.minimum_value, "minimum_value")
    if payload.maximum_value is not None:
        req_row.maximum_value = _sanitize_plain_text(payload.maximum_value, "maximum_value")
    if payload.fee_amount is not None:
        req_row.fee_amount = payload.fee_amount
    if payload.fee_currency is not None:
        fc = payload.fee_currency.strip().upper()
        if len(fc) != 3 or not fc.isalpha():
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid 3-letter currency code.")
        req_row.fee_currency = fc
    if payload.fee_waiver_available is not None:
        req_row.fee_waiver_available = payload.fee_waiver_available
    if payload.fee_waiver_eligibility_notes is not None:
        req_row.fee_waiver_eligibility_notes = _sanitize_plain_text(
            payload.fee_waiver_eligibility_notes,
            "fee_waiver_eligibility_notes",
        )
    if payload.rule_config is not None:
        req_row.rule_config = payload.rule_config

    if payload.verification_status is not None:
        vs = payload.verification_status.strip().lower()
        if vs not in REQUIREMENT_VERIFICATION_STATUSES_7:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid verification_status.")
        diff["verification_status"] = [prev_status, vs]
        req_row.verification_status = vs
        if vs == "verified_official":
            req_row.verified_at = datetime.now(timezone.utc)
            req_row.verified_by_user_id = actor_uid
            req_row.reviewer_name = actor_email

    if payload.source is not None:
        src_title = _sanitize_plain_text(payload.source.source_title, "source.source_title")
        src_pub = _sanitize_plain_text(payload.source.publishing_institution, "source.publishing_institution")
        src_ev = _sanitize_plain_text(payload.source.evidence_summary, "source.evidence_summary")
        src_url = _validate_official_https_url(payload.source.official_source_url, "source.official_source_url")
        if req_row.source:
            req_row.source.source_title = src_title or req_row.source.source_title
            req_row.source.publishing_institution = src_pub or req_row.source.publishing_institution
            req_row.source.evidence_summary = src_ev
            req_row.source.official_source_url = src_url
        req_row.source_name = (src_title or req_row.source_name)[:200]
        req_row.source_url = src_url
        req_row.evidence_summary = src_ev
        diff["official_source_url"] = src_url

    notes = _sanitize_plain_text(payload.reason_or_notes, "reason_or_notes") or "Administrative requirement edit."
    db.add(
        RequirementChangeAudit(
            entity_type="requirement",
            requirement_id=req_row.id,
            source_id=req_row.source_id,
            institution_id=req_row.institution_id,
            action="updated",
            from_verification_status=prev_status,
            to_verification_status=normalize_requirement_verification_status(req_row.verification_status),
            actor_user_id=actor_uid,
            actor_email=actor_email,
            actor_role=actor_role,
            reason_or_notes=notes,
            change_diff=diff,
        )
    )
    db.commit()
    db.refresh(req_row)
    return _serialize_admin_requirement_row(req_row)


def _apply_admin_verification_decision(
    *,
    db: Session,
    requirement_id: UUID,
    target_status: str,
    action_name: str,
    decision: AdminRequirementDecisionRequest,
    claims: UserClaims,
) -> AdminRequirementRowSchema:
    _, actor_uid, actor_email, actor_role = _resolve_admin_actor(db, claims)
    req_row = (
        db.query(InstitutionRequirement)
        .options(
            joinedload(InstitutionRequirement.institution),
            joinedload(InstitutionRequirement.template),
            joinedload(InstitutionRequirement.source),
        )
        .filter(InstitutionRequirement.id == requirement_id)
        .first()
    )
    if not req_row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Requirement not found.")

    notes = _sanitize_plain_text(decision.reviewer_notes, "reviewer_notes")
    if not notes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Reviewer notes are required.")

    if target_status == "verified_official":
        _validate_official_https_url(req_row.source_url, "source_url")

    prev_status = normalize_requirement_verification_status(req_row.verification_status)
    now = datetime.now(timezone.utc)
    req_row.verification_status = target_status
    req_row.reviewer_name = actor_email
    req_row.reviewer_notes = notes
    req_row.verified_by_user_id = actor_uid
    if target_status == "verified_official":
        req_row.verified_at = now
        req_row.confidence_level = "verified"
        req_row.expires_at = decision.expires_at
    elif target_status == "expired":
        req_row.expires_at = decision.expires_at or now
        req_row.confidence_level = "expired"
    elif target_status == "rejected":
        req_row.confidence_level = "rejected"

    if req_row.source:
        req_row.source.verification_status = target_status
        req_row.source.reviewer_name = actor_email
        req_row.source.reviewer_notes = notes
        req_row.source.verified_by_user_id = actor_uid
        if target_status == "verified_official":
            req_row.source.verified_at = now
            req_row.source.expires_at = decision.expires_at

    db.add(
        RequirementChangeAudit(
            entity_type="requirement",
            requirement_id=req_row.id,
            source_id=req_row.source_id,
            institution_id=req_row.institution_id,
            action=action_name,
            from_verification_status=prev_status,
            to_verification_status=target_status,
            actor_user_id=actor_uid,
            actor_email=actor_email,
            actor_role=actor_role,
            reason_or_notes=notes,
            change_diff={"from": prev_status, "to": target_status},
        )
    )
    db.commit()
    db.refresh(req_row)
    log_security_event(
        f"admin_university_requirement_{action_name}",
        action_name,
        actor_user_id=str(actor_uid or claims.user_id),
        resource_type="institution_requirement",
        resource_id=str(req_row.id),
        details={"from": prev_status, "to": target_status},
    )
    return _serialize_admin_requirement_row(req_row)


@router.post(
    "/admin/university-requirements/{requirement_id}/verify",
    response_model=AdminRequirementRowSchema,
    tags=["Admin University Requirements"],
)
def admin_verify_university_requirement(
    requirement_id: UUID,
    decision: AdminRequirementDecisionRequest,
    claims: UserClaims = Depends(require_admin_claims),
    db: Session = Depends(get_db),
):
    return _apply_admin_verification_decision(
        db=db,
        requirement_id=requirement_id,
        target_status="verified_official",
        action_name="verified",
        decision=decision,
        claims=claims,
    )


@router.post(
    "/admin/university-requirements/{requirement_id}/reject",
    response_model=AdminRequirementRowSchema,
    tags=["Admin University Requirements"],
)
def admin_reject_university_requirement(
    requirement_id: UUID,
    decision: AdminRequirementDecisionRequest,
    claims: UserClaims = Depends(require_admin_claims),
    db: Session = Depends(get_db),
):
    return _apply_admin_verification_decision(
        db=db,
        requirement_id=requirement_id,
        target_status="rejected",
        action_name="rejected",
        decision=decision,
        claims=claims,
    )


@router.post(
    "/admin/university-requirements/{requirement_id}/expire",
    response_model=AdminRequirementRowSchema,
    tags=["Admin University Requirements"],
)
def admin_expire_university_requirement(
    requirement_id: UUID,
    decision: AdminRequirementDecisionRequest,
    claims: UserClaims = Depends(require_admin_claims),
    db: Session = Depends(get_db),
):
    return _apply_admin_verification_decision(
        db=db,
        requirement_id=requirement_id,
        target_status="expired",
        action_name="expired",
        decision=decision,
        claims=claims,
    )


@router.get(
    "/admin/university-requirements/{requirement_id}/history",
    response_model=List[RequirementChangeAuditSchema],
    tags=["Admin University Requirements"],
)
def admin_get_requirement_change_history(
    requirement_id: UUID,
    claims: UserClaims = Depends(require_admin_claims),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(RequirementChangeAudit)
        .filter(RequirementChangeAudit.requirement_id == requirement_id)
        .order_by(RequirementChangeAudit.created_at.desc())
        .all()
    )
    return [RequirementChangeAuditSchema.model_validate(r) for r in rows]


@router.post(
    "/admin/university-requirements/bulk-import",
    tags=["Admin University Requirements"],
)
def admin_bulk_import_university_requirements(
    payload: AdminBulkRequirementImportRequest,
    claims: UserClaims = Depends(require_admin_claims),
    db: Session = Depends(get_db),
):
    _, actor_uid, actor_email, actor_role = _resolve_admin_actor(db, claims)
    created_rows: List[AdminRequirementRowSchema] = []
    try:
        for item in payload.items:
            req_row = _create_admin_requirement_internal(
                db=db,
                item=item,
                actor_uid=actor_uid,
                actor_email=actor_email,
                actor_role=actor_role,
                action_label="bulk_imported",
            )
            created_rows.append(_serialize_admin_requirement_row(req_row))
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    return {
        "imported_count": len(created_rows),
        "items": [r.model_dump(mode="json") for r in created_rows],
    }


@router.get(
    "/admin/university-requirements/export",
    tags=["Admin University Requirements"],
)
def admin_export_university_requirements(
    format: str = Query("json", description="json | csv"),
    country: Optional[str] = Query(None),
    verification_status: Optional[str] = Query(None),
    claims: UserClaims = Depends(require_admin_claims),
    db: Session = Depends(get_db),
):
    qry = (
        db.query(InstitutionRequirement)
        .options(
            joinedload(InstitutionRequirement.institution),
            joinedload(InstitutionRequirement.template),
            joinedload(InstitutionRequirement.source),
        )
        .filter(InstitutionRequirement.is_current == True)
        .order_by(InstitutionRequirement.country_code.asc(), InstitutionRequirement.created_at.asc())
    )
    if country and country.strip():
        qry = qry.filter(InstitutionRequirement.country_code == country.strip().upper()[:2])
    rows = [_serialize_admin_requirement_row(r) for r in qry.all()]
    if verification_status and verification_status.strip() and verification_status.strip().lower() != "all":
        vs = verification_status.strip().lower()
        rows = [r for r in rows if r.verification_status == vs]

    fmt = (format or "json").strip().lower()
    if fmt == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(
            [
                "requirement_id",
                "institution_id",
                "institution_name",
                "country_code",
                "requirement_category",
                "applicant_type",
                "applicant_classification",
                "degree_level",
                "program_name_filter",
                "academic_year",
                "importance",
                "title",
                "minimum_value",
                "fee_amount",
                "fee_currency",
                "verification_status",
                "source_name",
                "source_url",
                "verified_at",
                "reviewer_name",
            ]
        )
        for r in rows:
            writer.writerow(
                [
                    _csv_safe_cell(r.id),
                    _csv_safe_cell(r.institution_id),
                    _csv_safe_cell(r.institution_name),
                    _csv_safe_cell(r.country_code),
                    _csv_safe_cell(r.requirement_category),
                    _csv_safe_cell(r.applicant_type),
                    _csv_safe_cell(r.applicant_classification),
                    _csv_safe_cell(r.degree_level),
                    _csv_safe_cell(r.program_name_filter),
                    _csv_safe_cell(r.academic_year),
                    _csv_safe_cell(r.importance),
                    _csv_safe_cell(r.title),
                    _csv_safe_cell(r.minimum_value),
                    _csv_safe_cell(r.fee_amount),
                    _csv_safe_cell(r.fee_currency),
                    _csv_safe_cell(r.verification_status),
                    _csv_safe_cell(r.source_name),
                    _csv_safe_cell(r.source_url),
                    _csv_safe_cell(r.verified_at.isoformat() if r.verified_at else ""),
                    _csv_safe_cell(r.reviewer_name),
                ]
            )
        return PlainTextResponse(
            content=buf.getvalue(),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="uniglobe_university_requirements.csv"'},
        )

    return {
        "exported_count": len(rows),
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "items": [r.model_dump(mode="json") for r in rows],
    }


@router.post(
    "/admin/university-requirements/issues/{issue_id}/resolve",
    response_model=RequirementIssueReportSchema,
    tags=["Admin University Requirements"],
)
def admin_resolve_requirement_issue_report(
    issue_id: UUID,
    payload: AdminResolveIssueReportRequest,
    claims: UserClaims = Depends(require_admin_claims),
    db: Session = Depends(get_db),
):
    _, actor_uid, actor_email, actor_role = _resolve_admin_actor(db, claims)
    ir = (
        db.query(RequirementIssueReport)
        .options(
            joinedload(RequirementIssueReport.institution),
            joinedload(RequirementIssueReport.requirement).joinedload(InstitutionRequirement.template),
        )
        .filter(RequirementIssueReport.id == issue_id)
        .first()
    )
    if not ir:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Issue report not found.")

    st = payload.status.strip().lower()
    if st not in ("resolved", "dismissed", "under_review"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="status must be 'resolved', 'dismissed', or 'under_review'.",
        )
    notes = _sanitize_plain_text(payload.admin_resolution_notes, "admin_resolution_notes")
    if not notes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Resolution notes are required.")

    now = datetime.now(timezone.utc)
    ir.status = st
    ir.admin_resolution_notes = notes
    ir.reviewed_by_user_id = actor_uid
    ir.reviewed_at = now

    db.add(
        RequirementChangeAudit(
            entity_type="issue_report",
            requirement_id=ir.requirement_id,
            institution_id=ir.institution_id,
            action="issue_resolved",
            actor_user_id=actor_uid,
            actor_email=actor_email,
            actor_role=actor_role,
            reason_or_notes=notes,
            change_diff={"issue_id": str(ir.id), "new_status": st},
        )
    )
    db.commit()
    db.refresh(ir)

    return RequirementIssueReportSchema(
        id=ir.id,
        application_id=ir.application_id,
        institution_id=ir.institution_id,
        institution_name=ir.institution.official_name if ir.institution else None,
        requirement_id=ir.requirement_id,
        requirement_title=(
            ir.requirement.title_override
            or (ir.requirement.template.display_name if ir.requirement and ir.requirement.template else None)
        )
        if ir.requirement
        else None,
        applicant_pathway=ir.applicant_pathway,
        issue_type=ir.issue_type,
        description=ir.description,
        suggested_official_url=ir.suggested_official_url,
        status=ir.status,
        admin_resolution_notes=ir.admin_resolution_notes,
        reviewed_at=ir.reviewed_at,
        created_at=ir.created_at,
    )
