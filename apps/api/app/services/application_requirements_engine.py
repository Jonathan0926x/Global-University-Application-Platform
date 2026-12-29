"""
Milestone 3: Dedicated University Requirements Intelligence & Application Readiness Engine.

Evaluates a student's pathway-scoped profile, international academic records, standardized/language
examinations, Document Vault attachments, Recommendation Management submissions, and Application
Builder essays against source-verified university admission requirements.

Core Guarantees:
1. Strict First-Year vs. Transfer evaluation separation (never crosses pathway rules).
2. Respects Milestone 1 Transfer `coursework_entry_status` (`intentionally_deferred` /
   `partially_entered` / `unavailable`) — deferred coursework is NEVER treated as an academic
   failure, while honestly flagging pending prerequisite verification.
3. Preserves original international grades and education systems across Haiti (`Lycée`,
   `Première`, `Terminale`, `Baccalauréat`, subject grades 0–20), France (`Collège`, `Lycée`,
   `Seconde`, `Première`, `Terminale`, `Baccalauréat` 0–20), UK (`GCSE`, `AS-levels`, `A-levels`,
   `BTEC`), US (`High School Diploma`, `GPA`, `AP`, `Dual Enrollment`), Canada (`Ontario`,
   `Quebec`, `British Columbia`, `Alberta`, other provinces), and `International Baccalaureate`
   (`IB Diploma`, `HL`, `SL`, `1–7` subject scores, `EE`, `TOK`, `0–45` total score). Never
   manufactures unsupported GPA conversions; identifies when manual evaluation is required.
4. Transparent Readiness Formula:
   - Only mandatory officially verified requirements (`verified_official` / `verified`, non-expired)
     determine readiness percentage.
   - Optional items never reduce readiness.
   - Unknown requirements remain explicitly `unknown` with partial-evaluation warnings.
   - Unverified requirements (`official_source_unreviewed`, `secondary_source`, `unverified`,
     `conflicting_information`, `expired`) never silently become mandatory verified items.
   - Never displays 100% readiness when mandatory verified requirements are incomplete.
   - Never presents readiness as admission probability or implies checklist completion submits
     an application to a university.
5. Respects `ApplicationVaultDocument` version pinning and frozen `profile_snapshot` immutability
   on submitted applications.
"""

from datetime import date, datetime, timezone
import re
from typing import Any, Dict, List, Optional, Set, Tuple
from uuid import UUID

from sqlalchemy.orm import Session, joinedload

from app.models.application import (
    Application,
    ApplicationRequirementStatus,
    ExtracurricularActivity,
    StandardizedTest,
)
from app.models.course import Course
from app.models.credentials import CredentialRecognitionRule
from app.models.document import ApplicationVaultDocument, Document
from app.models.enrollment import EnrollmentRecord
from app.models.institution import Institution
from app.models.profile import (
    CitizenshipRecord,
    FirstYearProfile,
    StudentAward,
    StudentProfile,
    TransferProfile,
)
from app.models.requirements import (
    CountryQualification,
    Deadline,
    InstitutionApplicationFee,
    InstitutionRequirement,
    REQUIREMENT_CATEGORIES_26,
    REQUIREMENT_VERIFICATION_STATUSES_7,
    RequirementCondition,
    RequirementSource,
    RequirementTemplate,
    normalize_requirement_verification_status,
)
from app.models.workspace import (
    ApplicationDocumentLink,
    ApplicationRecommendation,
    RecommenderInvitation,
    StudentDocumentRecord,
    StudentEssay,
    StudentQuestionResponse,
    StudentRecommender,
)
from app.schemas.requirements import (
    ApplicationReadinessReportSchema,
    ApplicationRequirementsEvaluationResponseSchema,
    DeadlineSchema,
    EvaluatedRequirementItemSchema,
    InstitutionApplicationFeeSchema,
    InternationalQualificationEvaluationSchema,
    ReadinessDimensionProgressSchema,
    RequirementSourceSchema,
)
from app.services.profile_completion_engine import is_application_snapshot_locked

ENGLISH_MAJORITY_COUNTRIES = {"US", "GB", "CA", "AU", "NZ", "IE"}
FRENCH_OFFICIAL_COUNTRIES = {"FR", "HT", "BE", "CH", "CA", "SN", "CI", "CM", "LU"}

READINESS_DIMENSIONS_6 = (
    "academic_qualifications",
    "documents",
    "essays",
    "recommendations",
    "examinations",
    "program_prerequisites",
)

NON_ADMISSION_PROBABILITY_DISCLAIMER = (
    "Application readiness reflects documented preparation items only and is NEVER an admission "
    "probability, guarantee, or binding credential evaluation."
)

NON_SUBMISSION_DISCLAIMER = (
    "Completing this requirements checklist prepares your workspace inside UniGlobe — it does NOT "
    "submit an application to the university."
)

SUPPORTED_INTERNATIONAL_SYSTEM_STAGES: Dict[str, Dict[str, Any]] = {
    "HT": {
        "label": "Haiti National Secondary & MENFP Baccalauréat Framework",
        "stages": [
            "Lycée",
            "Première (NSIII / Rhéto)",
            "Terminale (NSIV / Philo)",
            "Baccalauréat (MENFP)",
            "Subject-level grades (0–20)",
        ],
        "native_scale": "scale_20",
    },
    "FR": {
        "label": "France National Secondary & Baccalauréat Framework",
        "stages": [
            "Collège",
            "Lycée",
            "Seconde",
            "Première",
            "Terminale",
            "Baccalauréat",
            "0–20 grading scale",
        ],
        "native_scale": "scale_20",
    },
    "GB": {
        "label": "United Kingdom Secondary & Further Education Qualifications",
        "stages": ["GCSE", "AS-levels", "A-levels", "BTEC"],
        "native_scale": "alevel",
    },
    "US": {
        "label": "United States Secondary & Post-Secondary Preparation Framework",
        "stages": ["High school diploma", "GPA (0.0–4.0 / weighted)", "AP courses", "Dual enrollment"],
        "native_scale": "scale_4",
    },
    "CA": {
        "label": "Canada Provincial Secondary & CEGEP Frameworks",
        "stages": [
            "Ontario (OSSD)",
            "Quebec (DES & CEGEP DEC / Cote R)",
            "British Columbia (Dogwood Diploma)",
            "Alberta (High School Diploma)",
            "Other Canadian provincial systems",
        ],
        "native_scale": "canadian_provincial",
    },
    "IB": {
        "label": "International Baccalaureate (IB) Diploma Programme",
        "stages": [
            "IB Diploma",
            "Higher Level (HL) subjects",
            "Standard Level (SL) subjects",
            "Individual subject scores (1–7)",
            "Extended Essay (EE)",
            "Theory of Knowledge (TOK)",
            "Total diploma score (0–45)",
        ],
        "native_scale": "ib_diploma_45",
    },
}


def _parse_first_float(text: Optional[str]) -> Optional[float]:
    if not text:
        return None
    m = re.search(r"(\d+(?:\.\d+)?)", str(text))
    return float(m.group(1)) if m else None


def infer_canonical_requirement_category(
    req: InstitutionRequirement,
    tpl: Optional[RequirementTemplate] = None,
) -> str:
    explicit = (req.requirement_category or "").strip().lower()
    if explicit in REQUIREMENT_CATEGORIES_26 and explicit != "additional_institution_specific":
        return explicit

    t = tpl or req.template
    if not t:
        return explicit if explicit in REQUIREMENT_CATEGORIES_26 else "additional_institution_specific"

    rtype = (t.requirement_type or "").lower()
    rsub = (t.requirement_subtype or "").lower()
    title_low = ((req.title_override or t.display_name) or "").lower()

    if rsub in ("high_school", "high_school_conditional") or ("high school" in title_low and "transcript" in title_low):
        return "high_school_transcripts"
    if rsub == "college_all" or ("college" in title_low and "transcript" in title_low) or ("university transcript" in title_low):
        return "college_transcripts"
    if rtype == "english_proficiency":
        return "english_proficiency"
    if "french" in rsub or "delf" in title_low or "tcf" in title_low or "dalf" in title_low:
        return "french_proficiency"
    if rtype == "language_proficiency":
        return "other_language_qualifications"
    if rtype in ("standardized_test", "national_exam", "aptitude_assessment"):
        if "interview" in title_low and "exam" not in title_low and "test" not in title_low:
            return "interviews"
        return "standardized_examinations"
    if rtype == "personal_statement":
        if "supplement" in title_low:
            return "supplemental_essays"
        return "personal_statements"
    if rtype == "recommendation_letter":
        if "counselor" in title_low:
            return "counselor_recommendations"
        if "teacher" in title_low:
            return "teacher_recommendations"
        if "reference" in title_low or "ucas" in title_low or "professor" in title_low:
            return "academic_references"
        return "recommendations"
    if rtype == "application_fee":
        return "application_fees"
    if rtype == "financial_documentation":
        return "financial_documentation"
    if rtype in ("credential_evaluation", "certified_translation"):
        return "international_applicant_documents"
    if rtype == "course_descriptions":
        return "course_descriptions"
    if rtype in ("minimum_credits", "maximum_credits", "associate_degree"):
        return "transfer_credits"
    if rtype in ("prerequisite_courses", "specific_coursework"):
        return "program_prerequisites"
    if rtype in ("secondary_qualification", "minimum_gpa", "academic_standing"):
        return "academic_qualifications"
    if explicit in REQUIREMENT_CATEGORIES_26:
        return explicit
    return "additional_institution_specific"


def map_category_to_readiness_dimension(category: str, tpl: Optional[RequirementTemplate] = None) -> str:
    if tpl and tpl.requirement_type == "application_form":
        return "administrative"
    if category in ("application_fees", "application_deadlines"):
        return "administrative"
    if category in ("academic_qualifications", "transfer_credits", "extracurricular_activities"):
        return "academic_qualifications"
    if category in (
        "high_school_transcripts",
        "college_transcripts",
        "resume_or_cv",
        "portfolio",
        "financial_documentation",
        "scholarship_documentation",
        "international_applicant_documents",
        "course_descriptions",
    ):
        return "documents"
    if category in ("personal_statements", "supplemental_essays"):
        return "essays"
    if category in (
        "recommendations",
        "counselor_recommendations",
        "teacher_recommendations",
        "academic_references",
    ):
        return "recommendations"
    if category in (
        "standardized_examinations",
        "english_proficiency",
        "french_proficiency",
        "other_language_qualifications",
        "interviews",
    ):
        return "examinations"
    if category == "program_prerequisites":
        return "program_prerequisites"
    return "academic_qualifications"


def _connected_feature_for_category(
    category: str,
    pathway: str,
    application_id: Optional[UUID],
) -> Tuple[str, str]:
    app_str = str(application_id) if application_id else ""
    if category in (
        "high_school_transcripts",
        "college_transcripts",
        "resume_or_cv",
        "portfolio",
        "financial_documentation",
        "scholarship_documentation",
        "international_applicant_documents",
        "course_descriptions",
    ):
        return "document_vault", "/documents"
    if category in (
        "recommendations",
        "counselor_recommendations",
        "teacher_recommendations",
        "academic_references",
    ):
        return "recommendations", "/recommendations"
    if category in ("personal_statements", "supplemental_essays"):
        href = f"/applications/{app_str}/builder?section=essays" if app_str else "/applications?tab=essays"
        return "application_builder", href
    if category in (
        "standardized_examinations",
        "english_proficiency",
        "french_proficiency",
        "other_language_qualifications",
    ):
        return "student_profile_testing", "/profile"
    if category in ("transfer_credits", "program_prerequisites"):
        href = "/onboarding/transfer?step=3" if pathway == "transfer" else "/profile"
        return "academic_history", href
    if category in ("application_fees", "application_deadlines"):
        href = f"/applications/{app_str}/requirements#deadlines-fees" if app_str else "/applications?tab=deadlines"
        return "deadlines_and_fees", href
    href = "/onboarding/transfer?step=2" if pathway == "transfer" else "/onboarding/first-year?step=2"
    return "academic_history", href


def _is_effectively_verified_official(
    verification_status: Optional[str],
    expires_at: Optional[datetime],
    now: Optional[datetime] = None,
) -> Tuple[str, bool]:
    norm = normalize_requirement_verification_status(verification_status)
    ref_now = now or datetime.now(timezone.utc)
    if expires_at is not None:
        exp_utc = expires_at if expires_at.tzinfo else expires_at.replace(tzinfo=timezone.utc)
        if exp_utc <= ref_now and norm == "verified_official":
            return "expired", False
    return norm, (norm == "verified_official")


def _serialize_deadline_item(dl: Deadline, today: Optional[date] = None) -> DeadlineSchema:
    ref = today or date.today()
    days_remaining = (dl.deadline_date - ref).days if dl.deadline_date else None
    norm_status, _ = _is_effectively_verified_official(dl.verification_status, dl.expires_at)
    # Section 9: Do not reuse expired past-cycle deadlines as current verified deadlines
    if days_remaining is not None and days_remaining < -180 and norm_status == "verified_official":
        norm_status = "expired"
    return DeadlineSchema(
        id=dl.id,
        institution_id=dl.institution_id,
        program_name_filter=dl.program_name_filter,
        applicant_type=dl.applicant_type,
        applicant_classification=dl.applicant_classification or "all",
        degree_level=dl.degree_level or "undergraduate",
        deadline_type=dl.deadline_type,
        intake_term=dl.intake_term,
        intake_date=dl.intake_date,
        application_cycle=dl.application_cycle,
        is_rolling=bool(dl.is_rolling or dl.deadline_type == "rolling"),
        deadline_date=dl.deadline_date,
        deadline_time=dl.deadline_time,
        timezone=dl.timezone,
        is_firm=dl.is_firm,
        notification_date=dl.notification_date,
        academic_year=dl.academic_year,
        notes=dl.notes,
        days_remaining=days_remaining,
        is_past=(days_remaining < 0) if days_remaining is not None else None,
        source_id=dl.source_id,
        source_name=dl.source_name,
        source_url=dl.source_url,
        retrieved_at=dl.retrieved_at,
        verified_at=dl.verified_at,
        reviewer_name=dl.reviewer_name,
        expires_at=dl.expires_at,
        verification_status=norm_status,
        confidence_level=dl.confidence_level,
    )


def _build_evaluation_context(
    db: Session,
    *,
    profile: Optional[StudentProfile],
    application: Optional[Application],
    institution: Institution,
    pathway: str,
) -> Dict[str, Any]:
    target_cc = (institution.country_code or "US").strip().upper()[:2]
    locked = is_application_snapshot_locked(application) if application else False
    snap = (application.profile_snapshot or {}) if (application and locked and application.profile_snapshot) else None

    if not profile and not snap:
        return {
            "has_profile": False,
            "is_snapshot_locked": locked,
            "evaluated_from_frozen_snapshot": False,
            "applicant_classification": "international",
            "is_international_for_target": True,
            "requires_english_proficiency": True,
            "requires_french_proficiency": target_cc == "FR",
            "citizenship_codes": set(),
            "secondary_country": None,
            "secondary_school_name": None,
            "high_school_curriculum": None,
            "examination_system": None,
            "grading_scale_type": None,
            "reported_grade_value": None,
            "secondary_gpa": None,
            "secondary_gpa_scale": None,
            "subject_grades": [],
            "education_system_details": {},
            "college_gpa": None,
            "college_gpa_scale": None,
            "college_grading_scale_type": None,
            "earned_college_credits": None,
            "completed_college_terms": None,
            "credit_system": "semester_hours",
            "academic_standing": None,
            "coursework_entry_status": "not_entered",
            "previous_institutions": [],
            "enrollments": [],
            "courses": [],
            "tests": [],
            "activities": [],
            "activities_status": "not_specified",
            "awards": [],
            "clean_vault_docs": [],
            "pinned_app_docs": [],
            "doc_records": [],
            "essays": [],
            "question_responses": [],
            "recommendations": [],
            "recommender_invitations": [],
        }

    # Load application-scoped artifacts
    pinned_app_docs: List[ApplicationVaultDocument] = []
    app_recs: List[ApplicationRecommendation] = []
    app_essays: List[StudentEssay] = []
    app_q_resps: List[StudentQuestionResponse] = []
    app_doc_links: List[ApplicationDocumentLink] = []

    if application:
        pinned_app_docs = (
            db.query(ApplicationVaultDocument)
            .options(joinedload(ApplicationVaultDocument.document))
            .filter(
                ApplicationVaultDocument.application_id == application.id,
                ApplicationVaultDocument.status == "attached",
            )
            .all()
        )
        app_recs = (
            db.query(ApplicationRecommendation)
            .options(
                joinedload(ApplicationRecommendation.recommender),
                joinedload(ApplicationRecommendation.invitation),
                joinedload(ApplicationRecommendation.submission),
            )
            .filter(ApplicationRecommendation.application_id == application.id)
            .all()
        )
        app_doc_links = (
            db.query(ApplicationDocumentLink)
            .options(joinedload(ApplicationDocumentLink.document_record))
            .filter(ApplicationDocumentLink.application_id == application.id)
            .all()
        )

    if profile:
        essay_q = db.query(StudentEssay).filter(StudentEssay.profile_id == profile.id)
        if application:
            app_essays = [
                e for e in essay_q.all()
                if e.application_id in (None, application.id) and len((e.body_text or "").strip()) >= 25
            ]
        else:
            app_essays = [e for e in essay_q.all() if len((e.body_text or "").strip()) >= 25]

        q_resp_q = db.query(StudentQuestionResponse).filter(StudentQuestionResponse.profile_id == profile.id)
        if application:
            app_q_resps = [
                r for r in q_resp_q.all()
                if r.application_id in (None, application.id) and ((r.response_text or "").strip() or r.response_json)
            ]

    # When application snapshot is locked on submit, evaluate student academic/profile attributes
    # strictly from the frozen `profile_snapshot` to preserve post-submission immutability!
    if snap is not None:
        personal = snap.get("personal_information") or snap.get("personal") or {}
        fy_snap = snap.get("first_year_profile") or {}
        tr_snap = snap.get("transfer_profile") or {}
        cits = set(
            str(c).strip().upper()[:2]
            for c in (snap.get("citizenships") or [personal.get("country_code")])
            if c
        )
        res_cc = str(personal.get("country_of_residence") or "").strip().upper()[:2] or None
        is_intl = target_cc not in cits
        sec_cc = (fy_snap.get("secondary_school_country") or res_cc or "").strip().upper()[:2] or None

        snap_enrollments = snap.get("enrollments") or []
        snap_courses = snap.get("courses") or []
        snap_tests = snap.get("standardized_tests") or []
        snap_activities = snap.get("extracurricular_activities") or snap.get("activities") or []
        snap_awards = snap.get("awards") or []

        return {
            "has_profile": True,
            "is_snapshot_locked": True,
            "evaluated_from_frozen_snapshot": True,
            "applicant_classification": "international" if is_intl else "domestic",
            "is_international_for_target": is_intl,
            "requires_english_proficiency": is_intl and (sec_cc not in ENGLISH_MAJORITY_COUNTRIES),
            "requires_french_proficiency": target_cc == "FR" and (sec_cc not in {"FR", "HT", "BE", "CH"}),
            "citizenship_codes": cits,
            "residence_country": res_cc,
            "secondary_country": sec_cc,
            "secondary_school_name": fy_snap.get("secondary_school_name"),
            "high_school_curriculum": fy_snap.get("high_school_curriculum"),
            "examination_system": fy_snap.get("examination_system"),
            "grading_scale_type": fy_snap.get("grading_scale_type"),
            "reported_grade_value": fy_snap.get("reported_grade_value"),
            "secondary_gpa": float(fy_snap["secondary_gpa"]) if fy_snap.get("secondary_gpa") is not None else None,
            "secondary_gpa_scale": float(fy_snap["secondary_gpa_scale"]) if fy_snap.get("secondary_gpa_scale") is not None else None,
            "subject_grades": fy_snap.get("subject_grades") or tr_snap.get("subject_grades") or [],
            "education_system_details": fy_snap.get("education_system_details") or tr_snap.get("education_system_details") or {},
            "college_gpa": float(tr_snap["cumulative_college_gpa"]) if tr_snap.get("cumulative_college_gpa") is not None else None,
            "college_gpa_scale": float(tr_snap["gpa_scale"]) if tr_snap.get("gpa_scale") is not None else 4.0,
            "college_grading_scale_type": tr_snap.get("grading_scale_type") or "scale_4",
            "earned_college_credits": float(tr_snap["earned_credits"]) if tr_snap.get("earned_credits") is not None else None,
            "completed_college_terms": None,
            "credit_system": tr_snap.get("credit_system") or "semester_hours",
            "academic_standing": tr_snap.get("academic_standing"),
            "coursework_entry_status": tr_snap.get("coursework_entry_status") or "not_entered",
            "previous_institutions": tr_snap.get("previous_institutions") or [],
            "current_institution_name": tr_snap.get("current_institution_name"),
            "enrollments": snap_enrollments,
            "courses": snap_courses,
            "tests": snap_tests,
            "activities": snap_activities,
            "activities_status": personal.get("activities_status") or snap.get("activities_status") or "not_specified",
            "awards": snap_awards,
            "clean_vault_docs": [att.document for att in pinned_app_docs if att.document],
            "pinned_app_docs": pinned_app_docs,
            "doc_records": [lnk.document_record for lnk in app_doc_links if lnk.document_record],
            "essays": app_essays,
            "question_responses": app_q_resps,
            "recommendations": app_recs,
            "recommender_invitations": [],
        }

    # Live mutable profile evaluation
    assert profile is not None
    enrollments: List[EnrollmentRecord] = list(profile.enrollments or [])
    citizenships: List[CitizenshipRecord] = list(profile.citizenships or [])
    tests: List[StandardizedTest] = list(profile.standardized_tests or [])
    activities: List[ExtracurricularActivity] = list(profile.extracurriculars or [])
    awards: List[StudentAward] = list(profile.awards or [])
    fy: Optional[FirstYearProfile] = profile.first_year_profile
    tr: Optional[TransferProfile] = profile.transfer_profile

    clean_vault_docs: List[Document] = [
        d for d in (profile.documents or [])
        if not d.is_archived and getattr(d, "scan_status", "scan_clean") == "scan_clean"
    ]
    doc_records = (
        db.query(StudentDocumentRecord)
        .filter(StudentDocumentRecord.profile_id == profile.id)
        .all()
    )
    invitations = (
        db.query(RecommenderInvitation)
        .options(joinedload(RecommenderInvitation.recommender), joinedload(RecommenderInvitation.submission))
        .filter(RecommenderInvitation.profile_id == profile.id)
        .all()
    )
    if application:
        invitations = [
            inv for inv in invitations
            if inv.application_id in (None, application.id)
        ]

    courses: List[Course] = []
    for enr in enrollments:
        courses.extend(enr.courses or [])

    cits: Set[str] = {c.country_code.strip().upper()[:2] for c in citizenships if c.country_code}
    if profile.country_code:
        cits.add(profile.country_code.strip().upper()[:2])
    res_status_low = (profile.residency_status or "").lower()
    res_cc = (profile.country_of_residence or "").strip().upper()[:2] or None

    is_domestic = (target_cc in cits) or (
        res_cc == target_cc and any(k in res_status_low for k in ("citizen", "permanent", "domestic"))
    )
    is_intl = not is_domestic

    sec_enrs = [e for e in enrollments if e.enrollment_type == "secondary"]
    col_enrs = [
        e for e in enrollments
        if e.enrollment_type in ("community_college", "undergraduate", "university", "technical_college")
    ]

    sec_cc = (
        (fy.secondary_school_country if fy and fy.secondary_school_country else None)
        or (sec_enrs[0].institution_country if sec_enrs and sec_enrs[0].institution_country else None)
        or res_cc
    )
    if sec_cc:
        sec_cc = sec_cc.strip().upper()[:2]

    all_edu_countries = {
        (e.institution_country or "").strip().upper()[:2]
        for e in enrollments
        if e.institution_country
    }
    if sec_cc:
        all_edu_countries.add(sec_cc)
    if tr and tr.current_institution_country:
        all_edu_countries.add(tr.current_institution_country.strip().upper()[:2])

    langs = {str(x).lower() for x in (profile.languages_spoken or [])}
    pref_instr = (profile.preferred_instruction_language or "").lower()

    requires_english = not (
        not is_intl
        or (all_edu_countries and all_edu_countries.issubset(ENGLISH_MAJORITY_COUNTRIES))
        or ("english" in pref_instr and (all_edu_countries & ENGLISH_MAJORITY_COUNTRIES))
    )
    requires_french = target_cc == "FR" and not (
        bool(all_edu_countries & {"FR", "HT", "BE", "CH"})
        or any(tok in langs for tok in ("fr", "fr-fr", "french", "français"))
    )

    sec_gpa: Optional[float] = None
    sec_scale: Optional[float] = None
    if fy and fy.secondary_gpa is not None:
        sec_gpa = float(fy.secondary_gpa)
        sec_scale = float(fy.secondary_gpa_scale) if fy.secondary_gpa_scale is not None else 20.0
    elif sec_enrs and sec_enrs[0].cumulative_gpa is not None:
        sec_gpa = float(sec_enrs[0].cumulative_gpa)
        sec_scale = float(sec_enrs[0].gpa_scale) if sec_enrs[0].gpa_scale is not None else 4.0

    col_gpa: Optional[float] = None
    col_scale: Optional[float] = 4.0
    col_scale_type = (tr.grading_scale_type if tr and tr.grading_scale_type else None) or "scale_4"
    if tr and tr.cumulative_college_gpa is not None:
        col_gpa = float(tr.cumulative_college_gpa)
        col_scale = float(tr.gpa_scale) if tr.gpa_scale is not None else 4.0
    else:
        col_gpas = [float(e.cumulative_gpa) for e in col_enrs if e.cumulative_gpa is not None]
        if col_gpas:
            col_gpa = round(sum(col_gpas) / len(col_gpas), 4)
            if col_enrs[0].gpa_scale is not None:
                col_scale = float(col_enrs[0].gpa_scale)
            if col_enrs[0].grading_scale_type:
                col_scale_type = col_enrs[0].grading_scale_type

    earned_credits: Optional[float] = None
    if tr and tr.earned_credits is not None and float(tr.earned_credits) > 0:
        earned_credits = float(tr.earned_credits)
    elif col_enrs:
        tot = sum(float(e.total_credits_earned or 0) for e in col_enrs)
        earned_credits = tot if tot > 0 or any(e.total_credits_earned is not None for e in col_enrs) else None

    completed_terms = (
        round((earned_credits or 0.0) / 15.0, 1)
        if (earned_credits is not None and earned_credits > 0)
        else None
    )

    cw_status = tr.coursework_entry_status if tr and tr.coursework_entry_status else "not_entered"
    if tr and tr.import_coursework_later and cw_status == "not_entered":
        cw_status = "intentionally_deferred"
    if courses and cw_status == "not_entered":
        cw_status = "completed"

    return {
        "has_profile": True,
        "is_snapshot_locked": locked,
        "evaluated_from_frozen_snapshot": False,
        "applicant_classification": "international" if is_intl else "domestic",
        "is_international_for_target": is_intl,
        "requires_english_proficiency": requires_english,
        "requires_french_proficiency": requires_french,
        "citizenship_codes": cits,
        "residence_country": res_cc,
        "secondary_country": sec_cc,
        "secondary_school_name": (fy.secondary_school_name if fy else None)
        or (sec_enrs[0].institution_name_manual if sec_enrs else None),
        "high_school_curriculum": (fy.high_school_curriculum if fy else None)
        or (sec_enrs[0].degree_type if sec_enrs else None),
        "examination_system": fy.examination_system if fy else None,
        "grading_scale_type": (fy.grading_scale_type if fy else None)
        or (sec_enrs[0].grading_scale_type if sec_enrs else None),
        "reported_grade_value": (fy.reported_grade_value if fy else None)
        or (sec_enrs[0].reported_gpa_value if sec_enrs else None),
        "secondary_gpa": sec_gpa,
        "secondary_gpa_scale": sec_scale,
        "subject_grades": (fy.subject_grades if fy and fy.subject_grades else None)
        or (tr.subject_grades if tr and tr.subject_grades else []),
        "education_system_details": (fy.education_system_details if fy and fy.education_system_details else None)
        or (tr.education_system_details if tr and tr.education_system_details else {}),
        "college_gpa": col_gpa,
        "college_gpa_scale": col_scale,
        "college_grading_scale_type": col_scale_type,
        "earned_college_credits": earned_credits,
        "completed_college_terms": completed_terms,
        "credit_system": (tr.credit_system if tr and tr.credit_system else "semester_hours"),
        "academic_standing": (tr.academic_standing if tr and tr.academic_standing else None)
        or (col_enrs[0].academic_standing if col_enrs else None),
        "coursework_entry_status": cw_status,
        "previous_institutions": (tr.previous_institutions if tr and tr.previous_institutions else []),
        "current_institution_name": (tr.current_institution_name if tr else None)
        or (col_enrs[0].institution_name_manual if col_enrs else None),
        "enrollments": enrollments,
        "courses": courses,
        "tests": tests,
        "activities": activities,
        "activities_status": profile.activities_status or "not_specified",
        "awards": awards,
        "clean_vault_docs": clean_vault_docs,
        "pinned_app_docs": pinned_app_docs,
        "doc_records": doc_records,
        "essays": app_essays,
        "question_responses": app_q_resps,
        "recommendations": app_recs,
        "recommender_invitations": invitations,
    }


def evaluate_international_qualification_context(
    db: Session,
    *,
    ctx: Dict[str, Any],
    institution: Institution,
    pathway: str,
) -> InternationalQualificationEvaluationSchema:
    """
    Section 5: Evaluates Haiti, France, UK, US, Canada (ON, QC, BC, AB, other), and IB
    qualifications while keeping original grades intact and refusing unsupported GPA conversions.
    """
    target_cc = (institution.country_code or "US").strip().upper()[:2]
    details = ctx.get("education_system_details") or {}
    curriculum = str(ctx.get("high_school_curriculum") or details.get("curriculum") or "").strip()
    exam_sys = str(ctx.get("examination_system") or details.get("examination_system") or "").strip()
    scale_type = str(
        (ctx.get("college_grading_scale_type") if pathway == "transfer" else ctx.get("grading_scale_type"))
        or ""
    ).strip()
    src_cc = (
        ctx.get("secondary_country")
        or ctx.get("residence_country")
        or (next(iter(ctx.get("citizenship_codes") or []), None))
        or "US"
    )

    cur_low = f"{curriculum} {exam_sys} {scale_type}".lower()
    if "ib" in cur_low or scale_type in ("ib_diploma_45", "ib_subject_1_7"):
        sys_code = "IB"
    elif src_cc == "HT" or "haït" in cur_low or "hait" in cur_low or "menfp" in cur_low or "ns4" in cur_low or "nsiv" in cur_low:
        sys_code = "HT"
    elif src_cc == "FR" or ("baccalaur" in cur_low and src_cc != "HT") or "lycée" in cur_low and src_cc == "FR":
        sys_code = "FR"
    elif src_cc == "GB" or "a-level" in cur_low or "gcse" in cur_low or "btec" in cur_low or scale_type == "alevel":
        sys_code = "GB"
    elif src_cc == "CA" or scale_type == "canadian_provincial" or any(p in cur_low for p in ("ossd", "cegep", "ontario", "quebec")):
        sys_code = "CA"
    elif src_cc == "US":
        sys_code = "US"
    else:
        sys_code = src_cc or "INTL"

    meta = SUPPORTED_INTERNATIONAL_SYSTEM_STAGES.get(
        sys_code,
        {
            "label": f"International Academic Credential ({sys_code})",
            "stages": ["Secondary / Post-Secondary Credential"],
            "native_scale": scale_type or "native",
        },
    )

    stage = (
        details.get("education_stage")
        or details.get("stage")
        or details.get("province")
        or curriculum
        or None
    )

    raw_val = ctx.get("reported_grade_value")
    if pathway == "transfer":
        gpa = ctx.get("college_gpa")
        g_scale = ctx.get("college_gpa_scale")
    else:
        gpa = ctx.get("secondary_gpa")
        g_scale = ctx.get("secondary_gpa_scale")

    orig_display: Optional[str] = None
    if raw_val and gpa is not None and g_scale:
        orig_display = f"{raw_val} ({gpa:g} / {g_scale:g})"
    elif raw_val:
        orig_display = str(raw_val)
    elif gpa is not None and g_scale:
        orig_display = f"{gpa:g} / {g_scale:g}"
    elif gpa is not None:
        orig_display = f"{gpa:g}"

    # Subject-level records (Haitian/French 0-20 subjects, IB HL/SL 1-7 + EE/TOK, UK A-Levels, US AP/Dual)
    subject_records: List[Dict[str, Any]] = list(ctx.get("subject_grades") or [])
    if details.get("extended_essay_grade") or details.get("tok_grade"):
        subject_records.append(
            {
                "component": "IB Core (EE / TOK)",
                "extended_essay": details.get("extended_essay_grade"),
                "theory_of_knowledge": details.get("tok_grade"),
                "total_diploma_score": details.get("total_diploma_score") or raw_val,
            }
        )

    quals = (
        db.query(CountryQualification)
        .filter(
            (CountryQualification.country_code.in_([src_cc, target_cc]))
            | (CountryQualification.system_code == sys_code)
        )
        .all()
    )
    rec_rules = (
        db.query(CredentialRecognitionRule)
        .filter(
            CredentialRecognitionRule.source_country_code == src_cc,
            CredentialRecognitionRule.destination_country_code == target_cc,
        )
        .all()
    )

    official_sources = [
        {"source_name": q.source_name, "source_url": q.source_url}
        for q in quals
        if q.source_url
    ]
    for rr in rec_rules:
        if rr.source_url:
            official_sources.append({"source_name": rr.source_name, "source_url": rr.source_url})

    if not ctx.get("has_profile") or (orig_display is None and not curriculum and not subject_records):
        return InternationalQualificationEvaluationSchema(
            system_code=sys_code,
            system_label=meta["label"],
            country_code=src_cc,
            education_stage=stage,
            curriculum_name=curriculum or None,
            examination_system=exam_sys or None,
            grading_scale_type=scale_type or None,
            original_grade_display=orig_display,
            subject_records=subject_records,
            supported_stages=meta["stages"],
            policy_status="profile_qualification_missing",
            requires_manual_evaluation=False,
            missing_equivalency_evidence=["Primary academic qualification and original grading scale record"],
            explanation=(
                "Academic qualification details are not yet complete on your profile. Enter your original "
                "curriculum, education stage, and native grades without converting them."
            ),
            official_sources=official_sources[:4],
        )

    # Check Vault documents for equivalency / certified translation evidence
    all_docs: List[Document] = list(ctx.get("clean_vault_docs") or [])
    doc_cats = {d.document_category for d in all_docs}
    missing_equiv: List[str] = []

    is_cross_border = src_cc != target_cc and sys_code != "IB"
    needs_ext_eval = any(r.requires_external_evaluation for r in rec_rules) or any(
        q.requires_manual_institutional_evaluation for q in quals if q.country_code == src_cc
    )
    needs_translation = any(r.requires_official_translation for r in rec_rules) or (
        src_cc in {"HT", "FR"} and target_cc in ENGLISH_MAJORITY_COUNTRIES and target_cc != "CA"
    )

    if is_cross_border:
        if needs_ext_eval and not ({"credential_evaluation", "diploma", "certificate"} & doc_cats):
            agencies = []
            for r in rec_rules:
                agencies.extend(r.accepted_evaluation_agencies or [])
            ag_txt = f" ({', '.join(dict.fromkeys(agencies[:3]))})" if agencies else ""
            missing_equiv.append(f"Official credential equivalency / national certificate{ag_txt}")
        if needs_translation and not ({"certified_translation"} & doc_cats):
            missing_equiv.append("Certified translation of non-English official academic transcripts/diplomas")
        if src_cc == "HT" and not ({"diploma", "certificate", "transcript", "high_school_transcript"} & doc_cats):
            missing_equiv.append("Official MENFP Baccalauréat (NSIV) certificate & Lycée/school transcripts")

    requires_manual = bool(is_cross_border and (needs_ext_eval or src_cc != target_cc))
    if missing_equiv:
        policy_status = "credential_equivalency_evidence_missing"
        explanation = (
            f"Original {meta['label']} record ({orig_display or curriculum}) preserved intact without "
            f"unsupported GPA conversion. Individual/manual credential evaluation applies for "
            f"{institution.official_name} ({target_cc}), and supporting equivalency evidence is still needed."
        )
    elif requires_manual:
        policy_status = "manual_institutional_evaluation_required"
        explanation = (
            f"Original {meta['label']} record ({orig_display or curriculum}) preserved intact. "
            f"{institution.official_name} reviews international qualifications individually in their native "
            f"scale rather than via automatic 4.0 GPA conversion."
        )
    else:
        policy_status = "documented_direct_recognition"
        explanation = (
            f"Original {meta['label']} record ({orig_display or curriculum}) matches documented "
            f"direct qualification recognition rules for {institution.official_name}."
        )

    return InternationalQualificationEvaluationSchema(
        system_code=sys_code,
        system_label=meta["label"],
        country_code=src_cc,
        education_stage=stage,
        curriculum_name=curriculum or None,
        examination_system=exam_sys or None,
        grading_scale_type=scale_type or None,
        original_grade_display=orig_display,
        subject_records=subject_records,
        supported_stages=meta["stages"],
        policy_status=policy_status,
        requires_manual_evaluation=requires_manual,
        missing_equivalency_evidence=missing_equiv,
        explanation=explanation,
        official_sources=official_sources[:5],
    )


def _evaluate_condition_rule(cond: RequirementCondition, ctx: Dict[str, Any]) -> Tuple[Optional[bool], Optional[str]]:
    val = ctx.get(cond.condition_field)
    if val is None:
        return None, f"Profile field '{cond.condition_field}' is missing to resolve conditional applicability."
    op = (cond.condition_operator or "equals").lower()
    target = cond.condition_value
    matched = False
    if op == "equals":
        matched = val == target
    elif op == "not_equals":
        matched = val != target
    elif op == "in" and isinstance(target, list):
        matched = val in target
    elif op == "not_in" and isinstance(target, list):
        matched = val not in target
    elif op == "greater_than":
        matched = float(val) > float(target)
    elif op == "less_than":
        matched = float(val) < float(target)
    elif op == "between" and isinstance(target, list) and len(target) == 2:
        matched = float(target[0]) <= float(val) <= float(target[1])
    return matched, (cond.explanation if matched else None)


def _match_vault_documents_for_category(
    category: str,
    tpl: Optional[RequirementTemplate],
    ctx: Dict[str, Any],
) -> Tuple[List[str], int]:
    """
    Matches application-pinned Vault documents first (`ApplicationVaultDocument`), then reusable
    clean Vault documents (`Document`), strictly distinguishing high school vs college transcripts.
    """
    category_map: Dict[str, Set[str]] = {
        "high_school_transcripts": {"high_school_transcript", "transcript", "diploma", "certificate"},
        "college_transcripts": {"college_transcript", "university_transcript", "transcript"},
        "resume_or_cv": {"resume", "cv", "curriculum_vitae"},
        "portfolio": {"portfolio", "writing_sample"},
        "financial_documentation": {"financial_statement", "financial_documentation", "bank_statement"},
        "scholarship_documentation": {"scholarship_document", "financial_documentation"},
        "international_applicant_documents": {
            "credential_evaluation",
            "certified_translation",
            "passport",
            "visa_document",
            "national_id",
            "diploma",
        },
        "course_descriptions": {"course_description", "course_syllabus", "syllabus"},
        "personal_statements": {"personal_statement", "essay"},
        "supplemental_essays": {"essay", "writing_sample"},
    }
    allowed = set(category_map.get(category, set()))
    if tpl and tpl.profile_source_filter:
        for c in (tpl.profile_source_filter.get("document_category") or []):
            allowed.add(str(c).lower())

    def _is_secondary_only(filename: str, doc_cat: str) -> bool:
        if doc_cat == "high_school_transcript":
            return True
        if doc_cat in ("college_transcript", "university_transcript"):
            return False
        low = filename.lower()
        sec = any(k in low for k in ("baccalaureat", "baccalauréat", "high_school", "high school", "lycee", "lycée", "ns4", "nsiv"))
        col = any(k in low for k in ("college", "university", "université", "deanza", "de anza", "undergraduate", "associate"))
        return sec and not col

    def _is_college_only(filename: str, doc_cat: str) -> bool:
        if doc_cat in ("college_transcript", "university_transcript"):
            return True
        if doc_cat == "high_school_transcript":
            return False
        low = filename.lower()
        col = any(k in low for k in ("college", "university", "université", "deanza", "de anza", "undergraduate", "associate"))
        sec = any(k in low for k in ("baccalaureat", "baccalauréat", "high_school", "high school", "lycee", "lycée", "ns4", "nsiv"))
        return col and not sec

    evidence: List[str] = []
    seen_doc_ids: Set[UUID] = set()

    # 1. Pinned ApplicationVaultDocument rows (preserves version pinning!)
    for att in (ctx.get("pinned_app_docs") or []):
        dcat = (att.document_category or "").lower()
        fname = att.approved_display_name or att.approved_filename
        if allowed and dcat not in allowed:
            continue
        if category == "college_transcripts" and _is_secondary_only(fname, dcat):
            continue
        if category == "high_school_transcripts" and _is_college_only(fname, dcat):
            continue
        seen_doc_ids.add(att.document_id)
        evidence.append(f"{fname} (Pinned Vault v{att.approved_version_number})")

    # 2. Clean reusable Vault documents (when not locked to frozen snapshot)
    if not ctx.get("is_snapshot_locked"):
        for doc in (ctx.get("clean_vault_docs") or []):
            if doc.id in seen_doc_ids:
                continue
            dcat = (doc.document_category or "").lower()
            fname = doc.display_name or doc.original_filename
            if allowed and dcat not in allowed:
                continue
            if category == "college_transcripts" and _is_secondary_only(fname, dcat):
                continue
            if category == "high_school_transcripts" and _is_college_only(fname, dcat):
                continue
            seen_doc_ids.add(doc.id)
            evidence.append(f"{fname} (Vault v{doc.current_version_number or 1})")

    return evidence, len(evidence)


def _match_prerequisites_deterministic(
    req: InstitutionRequirement,
    courses: List[Any],
    intended_major: Optional[str],
) -> Tuple[str, List[str], List[str], str]:
    labels: List[str] = []
    pretty: List[str] = []
    for c in courses:
        if isinstance(c, dict):
            code = c.get("course_code") or ""
            name = c.get("course_name") or ""
            dept = c.get("department") or ""
        else:
            code = c.course_code or ""
            name = c.course_name or ""
            dept = c.department or ""
        labels.append(f"{code} {name} {dept}".lower())
        pretty.append(f"{code} {name}".strip())

    rule_cfg = req.rule_config or {}
    custom_subjects: List[Dict[str, Any]] = rule_cfg.get("required_subjects") or []

    def _find_pat(pats: List[str]) -> Optional[str]:
        for idx, lbl in enumerate(labels):
            if any(p.lower() in lbl for p in pats):
                return pretty[idx]
        return None

    matched: List[str] = []
    missing: List[str] = []

    if custom_subjects:
        for subj in custom_subjects:
            s_label = str(subj.get("label") or "Required Subject")
            s_pats = [str(p) for p in (subj.get("keywords") or [s_label])]
            hit = _find_pat(s_pats)
            if hit:
                matched.append(hit)
            else:
                missing.append(s_label)
    else:
        tpl_sub = (req.template.requirement_subtype if req.template else "") or ""
        major_low = (req.program_name_filter or intended_major or "").lower()
        min_low = (req.minimum_value or "").lower()
        if tpl_sub == "uc_seven_course_pattern":
            eng = [pretty[i] for i, l in enumerate(labels) if any(p in l for p in ("engl", "writing", "composition", "rhetoric"))]
            math = [pretty[i] for i, l in enumerate(labels) if any(p in l for p in ("math", "calc", "stat", "algebra", "quant"))]
            breadth = [
                pretty[i]
                for i, l in enumerate(labels)
                if any(p in l for p in ("econ", "psych", "soc", "hist", "bio", "chem", "phys", "art", "phil", "pol", "anth", "cs", "comp"))
            ]
            matched.extend(eng[:2] + math[:1] + breadth[:4])
            if len(eng) < 2:
                missing.append(f"English Composition ({len(eng)}/2)")
            if len(math) < 1:
                missing.append("Quantitative / Mathematical Reasoning (0/1)")
            if len(breadth) < 4:
                missing.append(f"Arts/Humanities/Social/Science Breadth ({len(breadth)}/4)")
        elif "econ" in major_low or "econ" in min_low:
            for lbl, pats in [
                ("Microeconomics", ["microecon", "econ 1", "econ1"]),
                ("Macroeconomics", ["macroecon", "econ 2", "econ2"]),
                ("Calculus I", ["calculus i", "calculus 1", "calc 1", "math 1a", "math 16a", "math 31a"]),
                ("Calculus II", ["calculus ii", "calculus 2", "calc 2", "math 1b", "math 16b", "math 31b"]),
            ]:
                hit = _find_pat(pats)
                (matched if hit else missing).append(hit or lbl)
        elif "computer" in major_low or "cs " in min_low:
            for lbl, pats in [
                ("Intro Programming", ["cs 61a", "intro to programming", "computer science i", "python"]),
                ("Data Structures", ["data structures", "cs 61b", "algorithms"]),
                ("Calculus I–II", ["calculus", "math 1a", "math 1b"]),
                ("Linear Algebra / Discrete Math", ["linear algebra", "discrete", "math 54"]),
            ]:
                hit = _find_pat(pats)
                (matched if hit else missing).append(hit or lbl)
        else:
            for lbl, pats in [
                ("Calculus / Quantitative Foundation", ["calculus", "math"]),
                ("Natural / Physical Science", ["physics", "chem", "bio"]),
            ]:
                hit = _find_pat(pats)
                (matched if hit else missing).append(hit or lbl)

    if not missing:
        return "completed", matched, [], "All documented program prerequisite areas matched recorded coursework."
    if matched:
        return (
            "in_progress",
            matched,
            missing,
            f"Matched {len(matched)} prerequisite course(s); {len(missing)} prerequisite area(s) still outstanding.",
        )
    return "missing", [], missing, "Required program prerequisite coursework is not yet recorded."


def _evaluate_single_requirement(
    req: InstitutionRequirement,
    ctx: Dict[str, Any],
    intl_qual: InternationalQualificationEvaluationSchema,
    pathway: str,
    intended_major: Optional[str],
    application_id: Optional[UUID],
) -> EvaluatedRequirementItemSchema:
    tpl = req.template
    cat = infer_canonical_requirement_category(req, tpl)
    dim = map_category_to_readiness_dimension(cat, tpl)
    feat_name, feat_href = _connected_feature_for_category(cat, pathway, application_id)

    title = req.title_override or (tpl.display_name if tpl else cat.replace("_", " ").title())
    desc = req.description_override or req.institution_specific_notes or (tpl.description if tpl else None)
    verif_status, is_verified_official = _is_effectively_verified_official(
        req.verification_status,
        req.expires_at,
    )

    src: Optional[RequirementSource] = req.source
    src_title = (src.source_title if src else None) or req.source_name
    pub_inst = (src.publishing_institution if src else None) or req.source_name
    src_url = (src.official_source_url if src else None) or req.source_url
    ev_summary = req.evidence_summary or (src.evidence_summary if src else None)

    raw_imp = (req.importance or "required").lower()

    # 1. Resolve conditional rules deterministically
    eff_imp = raw_imp
    cond_explanations: List[str] = []
    missing_cond_fields = False
    if req.conditions:
        if not ctx["has_profile"]:
            missing_cond_fields = True
            cond_explanations.append("Complete your Student Profile to resolve conditional applicability.")
        else:
            for cond in req.conditions:
                matched, c_note = _evaluate_condition_rule(cond, ctx)
                if matched is None:
                    missing_cond_fields = True
                    if c_note:
                        cond_explanations.append(c_note)
                elif matched:
                    eff_imp = (cond.result_importance or eff_imp).lower()
                    if c_note:
                        cond_explanations.append(c_note)

    # Normalize criticality into canonical buckets: required | optional | conditional | unknown | not_applicable
    if eff_imp in ("not_applicable", "not_accepted", "waived"):
        criticality = "not_applicable"
    elif eff_imp == "unknown":
        criticality = "unknown"
    elif eff_imp in ("optional", "recommended", "strongly_recommended"):
        criticality = "optional"
    elif eff_imp == "conditional" or missing_cond_fields:
        criticality = "conditional"
    else:
        criticality = "required"

    qty_req = max(1, int(req.quantity or 1))
    qty_sat = 0
    matched_ev: List[str] = []
    missing_items: List[str] = []
    eval_state = "missing"
    reason = desc or "Requirement evaluation pending."

    # 2. Check verification governance first (unverified/unknown items NEVER silently become mandatory verified!)
    if criticality == "not_applicable":
        eval_state = "not_applicable"
        reason = (
            " | ".join(cond_explanations)
            if cond_explanations
            else (desc or "Not applicable or not accepted for your applicant profile.")
        )
    elif criticality == "unknown":
        eval_state = "unknown"
        reason = desc or "Official requirement details for this item are currently unknown and require official confirmation."
    elif not is_verified_official:
        eval_state = "awaiting_verification"
        reason = (
            f"Requirement record has verification status '{verif_status}' and awaits official administrative "
            f"verification before counting as a mandatory readiness blocker."
        )
    elif missing_cond_fields or not ctx["has_profile"]:
        eval_state = "manual_review_required"
        reason = " | ".join(cond_explanations) if cond_explanations else "Complete your Student Profile to evaluate this requirement."
    else:
        # 3. Deterministic student-level evaluation across all 26 categories
        rtype = (tpl.requirement_type if tpl else "").lower()

        # Administrative submission portal / fee items
        if rtype == "application_form":
            eval_state = "not_applicable"
            criticality = "optional"
            reason = f"Official application submission channel: {title}. Review requirements here before submitting."

        elif cat == "application_fees":
            criticality = "optional"
            fee_str = (
                f"{float(req.fee_amount):g} {(req.fee_currency or '').strip()}"
                if req.fee_amount is not None
                else "See official fee schedule"
            )
            waiver_str = (
                "Fee waiver available for eligible applicants."
                if req.fee_waiver_available
                else "Check official source for waiver policy."
            )
            eval_state = "completed"
            qty_sat = 1
            matched_ev = [f"Published application fee: {fee_str}"]
            reason = f"Application fee: {fee_str}. {waiver_str}"

        # Document Vault-backed categories
        elif cat in (
            "high_school_transcripts",
            "college_transcripts",
            "resume_or_cv",
            "portfolio",
            "financial_documentation",
            "scholarship_documentation",
            "international_applicant_documents",
            "course_descriptions",
        ):
            ev_list, count = _match_vault_documents_for_category(cat, tpl, ctx)
            qty_sat = count
            matched_ev = ev_list
            if count >= qty_req:
                eval_state = "completed"
                reason = f"Matched {count} verified Document Vault file(s): {', '.join(ev_list[:qty_req])}."
            elif count > 0:
                eval_state = "in_progress"
                missing_items = [f"{qty_req - count} additional {title} file(s)"]
                reason = f"Matched {count} of {qty_req} required Document Vault file(s)."
            else:
                # For Transfer deferred coursework with course descriptions, note deferral clearly
                if (
                    pathway == "transfer"
                    and cat == "course_descriptions"
                    and ctx.get("coursework_entry_status") in ("intentionally_deferred", "partially_entered")
                ):
                    eval_state = "deferred_coursework_pending"
                    missing_items = [title]
                    reason = (
                        "Coursework entry was intentionally deferred during Transfer onboarding. Upload course "
                        "descriptions/syllabi in Document Vault once you finalize your coursework list."
                    )
                else:
                    eval_state = "missing"
                    missing_items = [title]
                    if cat == "college_transcripts" and any(
                        "high_school" in (d.document_category or "") or "baccalaur" in (d.original_filename or "").lower()
                        for d in (ctx.get("clean_vault_docs") or [])
                    ):
                        reason = (
                            "Only secondary/high school transcript(s) found in Document Vault; official "
                            "post-secondary college/university transcript(s) are required for Transfer admission."
                        )
                    else:
                        reason = f"No verified {title} attached from Document Vault yet."

        # Essays & Personal Statements (Application Builder + Vault fallback)
        elif cat in ("personal_statements", "supplemental_essays"):
            essays: List[StudentEssay] = list(ctx.get("essays") or [])
            if cat == "supplemental_essays":
                rel_essays = [e for e in essays if e.essay_type in ("supplemental", "why_major", "why_university")]
            else:
                rel_essays = essays
            vault_essay_ev, vault_essay_cnt = _match_vault_documents_for_category(cat, tpl, ctx)
            total_found = len(rel_essays) + vault_essay_cnt
            qty_sat = total_found
            matched_ev = [f"Essay '{e.title}' ({e.word_count} words)" for e in rel_essays] + vault_essay_ev
            if total_found >= qty_req:
                eval_state = "completed"
                reason = f"Completed {total_found} of {qty_req} required essay response(s) in Application Builder."
            elif total_found > 0:
                eval_state = "in_progress"
                missing_items = [f"{qty_req - total_found} additional essay prompt(s) (need {qty_req} total)"]
                reason = f"Drafted {total_found} of {qty_req} required essay response(s)."
            else:
                eval_state = "missing"
                missing_items = [f"{title} ({qty_req} required)"]
                reason = f"No completed {title.lower()} found in Application Builder or Document Vault."

        # Recommendations (Counselor / Teacher / Academic References / General)
        elif cat in (
            "recommendations",
            "counselor_recommendations",
            "teacher_recommendations",
            "academic_references",
        ):
            recs: List[ApplicationRecommendation] = list(ctx.get("recommendations") or [])
            invs: List[RecommenderInvitation] = list(ctx.get("recommender_invitations") or [])

            def _role_matches(role_txt: str, rec_type_txt: str) -> bool:
                combined = f"{role_txt} {rec_type_txt}".lower()
                if cat == "counselor_recommendations":
                    return "counselor" in combined or "advisor" in combined
                if cat == "teacher_recommendations":
                    return "teacher" in combined or "instructor" in combined
                if cat == "academic_references":
                    return any(k in combined for k in ("professor", "teacher", "academic", "counselor", "faculty"))
                return True

            submitted_labels: List[str] = []
            pending_labels: List[str] = []
            seen_rec_ids: Set[UUID] = set()

            for ar in recs:
                rtype_lbl = ar.recommender.recommender_type if ar.recommender else ""
                if not _role_matches(ar.requirement_role or "", rtype_lbl):
                    continue
                seen_rec_ids.add(ar.recommender_id)
                rname = ar.recommender.full_name if ar.recommender else "Recommender"
                is_done = (
                    ar.status == "submitted_to_portal"
                    or ar.submission_id is not None
                    or (ar.invitation and ar.invitation.status == "submitted")
                )
                if is_done:
                    submitted_labels.append(f"{rname} ({ar.requirement_role or rtype_lbl or 'Submitted'})")
                else:
                    pending_labels.append(f"{rname} ({ar.status})")

            for inv in invs:
                if inv.recommender_id in seen_rec_ids:
                    continue
                rtype_lbl = inv.recommender.recommender_type if inv.recommender else ""
                if not _role_matches(inv.recommendation_type or "", rtype_lbl):
                    continue
                rname = inv.recommender.full_name if inv.recommender else "Recommender"
                if inv.status == "submitted" or inv.submission is not None:
                    submitted_labels.append(f"{rname} (Submitted via Recommender Portal)")
                elif inv.status in ("invitation_pending", "invitation_accepted", "in_progress"):
                    pending_labels.append(f"{rname} ({inv.status})")

            # Also check clean Vault recommendation documents if uploaded directly where permitted
            vault_rec_ev, vault_rec_cnt = _match_vault_documents_for_category("recommendations", tpl, ctx)
            total_submitted = len(submitted_labels) + vault_rec_cnt
            qty_sat = total_submitted
            matched_ev = submitted_labels + vault_rec_ev

            if total_submitted >= qty_req:
                eval_state = "completed"
                reason = f"Received {total_submitted} of {qty_req} required recommendation(s)."
            elif total_submitted > 0 or pending_labels:
                eval_state = "in_progress"
                missing_items = [
                    f"{max(0, qty_req - total_submitted)} recommendation submission(s) pending"
                    + (f" (invited: {', '.join(pending_labels)})" if pending_labels else "")
                ]
                reason = (
                    f"{total_submitted}/{qty_req} recommendation(s) submitted; "
                    f"{len(pending_labels)} invitation(s) currently in progress."
                )
            else:
                eval_state = "missing"
                missing_items = [f"{qty_req} {title}"]
                reason = f"No recommender assigned or submitted for {title} ({qty_req} required)."

        # Examinations & Language Proficiency
        elif cat in (
            "standardized_examinations",
            "english_proficiency",
            "french_proficiency",
            "other_language_qualifications",
            "interviews",
        ):
            if cat == "interviews" or rtype == "aptitude_assessment":
                # Institutional post-application interviews / shortlisted assessments require manual tracking
                eval_state = "manual_review_required"
                reason = desc or "Shortlisted interview or faculty aptitude assessment scheduled directly by the university after initial review."
            else:
                allowed_tests = {
                    str(t).upper()
                    for t in ((tpl.profile_source_filter or {}).get("test_type") or [])
                } if tpl else set()
                if not allowed_tests:
                    if cat == "english_proficiency":
                        allowed_tests = {"TOEFL", "IELTS", "DET", "DUOLINGO", "PTE", "CAE", "MET"}
                    elif cat == "french_proficiency":
                        allowed_tests = {"DELF", "DALF", "TCF", "TEF"}
                    else:
                        allowed_tests = {"SAT", "ACT", "AP", "IB", "CUET", "JEE_MAIN", "JEE_ADVANCED", "CONCOURS", "BACCALAUREAT"}

                tests_list = ctx.get("tests") or []
                completed_tests = []
                planned_tests = []
                for t in tests_list:
                    ttype = (t.get("test_type") if isinstance(t, dict) else t.test_type or "").upper()
                    is_pl = bool(t.get("is_planned") if isinstance(t, dict) else getattr(t, "is_planned", False))
                    tscore = t.get("total_score") if isinstance(t, dict) else t.total_score
                    if ttype in allowed_tests:
                        if is_pl and not tscore:
                            planned_tests.append(f"{ttype} (Planned)")
                        else:
                            completed_tests.append(f"{ttype}: {tscore or 'Recorded'}")

                if completed_tests:
                    eval_state = "completed"
                    qty_sat = len(completed_tests)
                    matched_ev = completed_tests
                    reason = f"Recorded qualifying examination score(s): {', '.join(completed_tests)}."
                elif planned_tests:
                    eval_state = "in_progress"
                    matched_ev = planned_tests
                    missing_items = [f"Official score report for {', '.join(planned_tests)}"]
                    reason = f"Planned test date recorded ({', '.join(planned_tests)}); official score still needed."
                else:
                    eval_state = "missing"
                    missing_items = [f"{title} ({req.minimum_value or 'Official score'})"]
                    reason = f"No qualifying score recorded on Student Profile for {title}."

        # Extracurricular Activities (First-Year holistic review — respects Milestone 1 `activities_status`!)
        elif cat == "extracurricular_activities":
            acts = ctx.get("activities") or []
            act_status = ctx.get("activities_status") or "not_specified"
            if acts:
                eval_state = "completed"
                qty_sat = len(acts)
                matched_ev = [f"{len(acts)} activity record(s) on Student Profile"]
                reason = f"Recorded {len(acts)} extracurricular/community/work activity record(s)."
            elif act_status in ("no_activities", "prefer_not_to_disclose"):
                eval_state = "completed"
                qty_sat = 1
                matched_ev = [f"Explicit profile declaration: {act_status}"]
                reason = "Student explicitly confirmed no extracurricular activities to report (never forced to fabricate activities)."
            else:
                eval_state = "missing"
                missing_items = ["Activities declaration or activity entries"]
                reason = "Add extracurricular/work/family responsibilities or confirm none to report on your profile."

        # Transfer Credits (Minimum / Maximum Credits & Credit System Compatibility)
        elif cat == "transfer_credits":
            if rtype == "associate_degree":
                enrs = ctx.get("enrollments") or []
                has_cc = any(
                    (e.get("enrollment_type") if isinstance(e, dict) else e.enrollment_type) == "community_college"
                    for e in enrs
                )
                eval_state = "completed" if has_cc else "in_progress"
                qty_sat = 1 if has_cc else 0
                matched_ev = ["Community college / associate transfer pathway recorded"] if has_cc else []
                reason = "Associate / lower-division transfer preparation pathway evaluated."
            else:
                is_terms = bool(req.minimum_value and "term" in req.minimum_value.lower())
                req_num = _parse_first_float(req.minimum_value)
                max_num = _parse_first_float(req.maximum_value)
                credit_sys = (ctx.get("credit_system") or "semester_hours").lower()
                val = ctx.get("completed_college_terms") if is_terms else ctx.get("earned_college_credits")
                unit_lbl = "term(s)" if is_terms else credit_sys.replace("_", " ")

                if val is None:
                    if ctx.get("coursework_entry_status") in ("intentionally_deferred", "partially_entered"):
                        eval_state = "deferred_coursework_pending"
                        missing_items = [f"Earned credit total ({req.minimum_value})"]
                        reason = (
                            "Transfer coursework/credits were deferred during onboarding; record earned college "
                            f"credits to verify the {req.minimum_value} threshold."
                        )
                    else:
                        eval_state = "missing"
                        missing_items = [f"Minimum transfer credits ({req.minimum_value})"]
                        reason = f"No earned post-secondary credits recorded on Transfer Profile (required: {req.minimum_value})."
                elif not is_terms and "semester" in (req.minimum_value or "").lower() and credit_sys not in ("semester_hours", "semester_hour"):
                    # Do NOT silently fabricate ECTS/quarter/local-unit conversion without institutional rule!
                    eval_state = "manual_review_required"
                    matched_ev = [f"{val:g} {unit_lbl} recorded ({credit_sys})"]
                    reason = (
                        f"Recorded {val:g} {unit_lbl}, whereas {title} specifies '{req.minimum_value}' in semester "
                        f"units. Official credit-system articulation review is required rather than automatic conversion."
                    )
                elif max_num is not None and rtype == "maximum_credits" and val > max_num:
                    eval_state = "manual_review_required"
                    matched_ev = [f"{val:g} {unit_lbl} recorded"]
                    missing_items = [f"Exceeds {req.maximum_value} cap"]
                    reason = f"Recorded {val:g} {unit_lbl} exceeds published maximum cap ({req.maximum_value})."
                elif req_num is not None and val >= req_num:
                    eval_state = "completed"
                    qty_sat = 1
                    matched_ev = [f"{val:g} {unit_lbl} verified (meets {req.minimum_value})"]
                    reason = f"Earned {val:g} {unit_lbl} satisfies minimum {req.minimum_value}."
                elif req_num is not None:
                    eval_state = "in_progress"
                    matched_ev = [f"{val:g} {unit_lbl} recorded"]
                    missing_items = [f"{req_num - val:.1f} additional {unit_lbl} before matriculation"]
                    reason = f"Recorded {val:g} {unit_lbl} toward {req.minimum_value} required prior to entry."
                else:
                    eval_state = "completed"
                    qty_sat = 1

        # Program Prerequisites (Respects Milestone 1 Transfer Deferred Coursework!)
        elif cat == "program_prerequisites":
            courses = ctx.get("courses") or []
            cw_status = ctx.get("coursework_entry_status") or "not_entered"
            if pathway == "transfer" and not courses and cw_status in ("intentionally_deferred", "partially_entered", "unavailable"):
                eval_state = "deferred_coursework_pending"
                missing_items = [f"Coursework verification for {title}"]
                reason = (
                    f"Coursework entry is marked '{cw_status}' from Transfer onboarding. This is NOT an academic "
                    f"failure — add your completed/in-progress college courses in Academic History when ready so "
                    f"UniGlobe can verify {title}."
                )
            elif pathway == "first_year" and not courses and ctx.get("subject_grades"):
                # Evaluate First-Year subject-level records (Haitian/French 0-20 subjects, IB HL/SL, A-Levels, AP)
                pseudo_courses = [
                    {
                        "course_code": sg.get("level") or "",
                        "course_name": sg.get("subject") or sg.get("name") or "",
                        "department": sg.get("category") or "",
                    }
                    for sg in (ctx.get("subject_grades") or [])
                    if isinstance(sg, dict)
                ]
                p_state, p_ev, p_miss, p_reason = _match_prerequisites_deterministic(req, pseudo_courses, intended_major)
                eval_state = p_state
                qty_sat = 1 if p_state == "completed" else 0
                matched_ev = p_ev
                missing_items = p_miss
                reason = p_reason
            else:
                p_state, p_ev, p_miss, p_reason = _match_prerequisites_deterministic(req, courses, intended_major)
                if (
                    pathway == "transfer"
                    and p_state != "completed"
                    and cw_status in ("intentionally_deferred", "partially_entered")
                ):
                    eval_state = "deferred_coursework_pending"
                    matched_ev = p_ev
                    missing_items = p_miss
                    reason = (
                        f"{p_reason} Because your Transfer coursework is marked '{cw_status}', remaining courses "
                        f"are tracked as pending entry rather than academic failure."
                    )
                else:
                    eval_state = p_state
                    qty_sat = 1 if p_state == "completed" else 0
                    matched_ev = p_ev
                    missing_items = p_miss
                    reason = p_reason

        # Academic Qualifications (Secondary Diplomas, Minimum GPA, Academic Standing — Zero Fake GPA Conversions!)
        else:
            if rtype == "academic_standing":
                st = (ctx.get("academic_standing") or "").lower()
                if st and ("good" in st or "honor" in st):
                    eval_state = "completed"
                    qty_sat = 1
                    matched_ev = [f"Academic standing: {ctx.get('academic_standing')}"]
                    reason = "Confirmed good academic standing at current/previous institution."
                elif st:
                    eval_state = "manual_review_required"
                    matched_ev = [f"Academic standing: {ctx.get('academic_standing')}"]
                    reason = f"Reported academic standing ('{ctx.get('academic_standing')}') requires institutional review."
                else:
                    eval_state = "missing"
                    missing_items = ["Academic standing confirmation"]
                    reason = "Confirm academic standing in your Student Profile."

            elif rtype == "minimum_gpa":
                min_gpa = _parse_first_float(req.minimum_value)
                is_pct_rule = bool(req.minimum_value and "%" in req.minimum_value)
                is_20_rule = bool(req.minimum_value and "/20" in req.minimum_value)
                student_gpa = ctx.get("college_gpa") if pathway == "transfer" else ctx.get("secondary_gpa")
                student_scale = ctx.get("college_gpa_scale") if pathway == "transfer" else ctx.get("secondary_gpa_scale")
                student_scale_type = (
                    ctx.get("college_grading_scale_type")
                    if pathway == "transfer"
                    else ctx.get("grading_scale_type")
                ) or ""

                if student_gpa is None and not ctx.get("reported_grade_value"):
                    eval_state = "missing"
                    missing_items = [f"Academic grade/GPA record ({req.minimum_value})"]
                    reason = f"No {'college' if pathway == 'transfer' else 'secondary'} grade/GPA recorded on profile."
                else:
                    # Determine whether the student's native grading scale matches the requirement's scale!
                    rule_expect_scale = 100.0 if is_pct_rule else (20.0 if is_20_rule else 4.0)
                    same_scale = (
                        student_gpa is not None
                        and student_scale is not None
                        and (
                            abs(float(student_scale) - rule_expect_scale) < 0.51
                            or (rule_expect_scale == 4.0 and student_scale_type == "scale_4")
                            or (rule_expect_scale == 20.0 and student_scale_type == "scale_20")
                            or (rule_expect_scale == 100.0 and student_scale_type == "percentage")
                        )
                    )
                    if not same_scale:
                        # Section 5: NEVER manufacture unsupported GPA conversions!
                        eval_state = "manual_review_required"
                        orig_lbl = intl_qual.original_grade_display or str(ctx.get("reported_grade_value") or student_gpa)
                        matched_ev = [f"Original grade preserved: {orig_lbl} ({intl_qual.system_label})"]
                        if intl_qual.missing_equivalency_evidence:
                            missing_items = list(intl_qual.missing_equivalency_evidence)
                        reason = (
                            f"Original academic record ({orig_lbl}) is on a different native grading system than "
                            f"the published '{req.minimum_value}' benchmark. UniGlobe preserves your original "
                            f"grades without fabricating a 4.0 GPA conversion; manual/official credential "
                            f"evaluation applies."
                        )
                    elif min_gpa is not None and student_gpa is not None and student_gpa >= min_gpa:
                        eval_state = "completed"
                        qty_sat = 1
                        matched_ev = [f"Recorded grade: {student_gpa:g}/{student_scale:g} (meets {req.minimum_value})"]
                        reason = f"Recorded grade ({student_gpa:g}/{student_scale:g}) satisfies published minimum ({req.minimum_value})."
                    else:
                        eval_state = "missing"
                        missing_items = [f"Recorded {student_gpa:g} is below {req.minimum_value} minimum"]
                        reason = f"Recorded grade ({student_gpa:g}) is below published minimum ({req.minimum_value})."

            else:
                # Secondary qualification / national diploma
                has_sec = bool(
                    ctx.get("high_school_curriculum")
                    or ctx.get("secondary_school_name")
                    or any(
                        (e.get("enrollment_type") if isinstance(e, dict) else e.enrollment_type) == "secondary"
                        for e in (ctx.get("enrollments") or [])
                    )
                )
                if not has_sec:
                    eval_state = "missing"
                    missing_items = ["Secondary qualification / diploma record"]
                    reason = "Secondary school qualification is not yet recorded on your First-Year Profile."
                elif intl_qual.policy_status == "credential_equivalency_evidence_missing":
                    eval_state = "manual_review_required"
                    matched_ev = [
                        intl_qual.curriculum_name or intl_qual.system_label,
                        *(
                            [f"Original grade: {intl_qual.original_grade_display}"]
                            if intl_qual.original_grade_display
                            else []
                        ),
                    ]
                    missing_items = list(intl_qual.missing_equivalency_evidence)
                    reason = intl_qual.explanation
                elif (req.rule_config or {}).get("requires_manual_international_evaluation") and ctx.get("is_international_for_target"):
                    eval_state = "manual_review_required"
                    matched_ev = [intl_qual.curriculum_name or intl_qual.system_label]
                    reason = (
                        f"Your {intl_qual.system_label} qualification is recorded in its original scale; "
                        f"individual institutional admissions evaluation is required."
                    )
                else:
                    eval_state = "completed"
                    qty_sat = 1
                    matched_ev = [
                        f"{intl_qual.curriculum_name or intl_qual.system_label}"
                        + (f" ({intl_qual.original_grade_display})" if intl_qual.original_grade_display else "")
                    ]
                    reason = f"Recognized secondary qualification recorded ({matched_ev[0]})."

    counts_toward_readiness = bool(
        criticality == "required"
        and is_verified_official
        and dim in READINESS_DIMENSIONS_6
    )

    return EvaluatedRequirementItemSchema(
        requirement_id=req.id,
        institution_id=req.institution_id,
        requirement_category=cat,
        readiness_dimension=dim,
        title=title,
        description=desc,
        applicant_pathway=pathway,
        applicant_classification=req.applicant_classification or "all",
        degree_level=req.degree_level or "undergraduate",
        degree_name=req.degree_name,
        program_name_filter=req.program_name_filter,
        academic_year=req.academic_year,
        intake_term=req.intake_term,
        application_cycle=req.application_cycle,
        criticality=criticality,
        evaluation_state=eval_state,
        reason=reason,
        matched_evidence=matched_ev,
        missing_items=missing_items,
        minimum_value=req.minimum_value,
        maximum_value=req.maximum_value,
        quantity_required=qty_req,
        quantity_satisfied=qty_sat,
        connected_feature=feat_name,
        connected_feature_href=feat_href,
        verification_status=verif_status,
        is_verified_official=is_verified_official,
        counts_toward_readiness=counts_toward_readiness,
        source_id=req.source_id,
        source_title=src_title,
        publishing_institution=pub_inst,
        official_source_url=src_url,
        evidence_summary=ev_summary,
        retrieved_at=req.retrieved_at,
        verified_at=req.verified_at,
        reviewer_name=req.reviewer_name,
    )


def evaluate_application_requirements(
    db: Session,
    *,
    institution: Institution,
    profile: Optional[StudentProfile],
    applicant_pathway: str,
    application: Optional[Application] = None,
    program_name: Optional[str] = None,
    degree_level: str = "undergraduate",
    applicant_classification: Optional[str] = None,
    academic_year: str = "2026-2027",
    intake_term: Optional[str] = None,
) -> ApplicationRequirementsEvaluationResponseSchema:
    """
    Sections 6 & 7: Main deterministic evaluation entry point for an application or
    student-institution combination.
    """
    pathway = (applicant_pathway or "first_year").strip().lower()
    if pathway not in ("first_year", "transfer"):
        pathway = "first_year"

    eff_program = (
        program_name
        or (application.intended_major if application else None)
        or (profile.intended_major if profile else None)
    )
    eff_year = (application.academic_year if application and application.academic_year else None) or academic_year
    eff_intake = intake_term or (application.intended_term if application else None)

    ctx = _build_evaluation_context(
        db,
        profile=profile,
        application=application,
        institution=institution,
        pathway=pathway,
    )
    eff_class = (applicant_classification or ctx["applicant_classification"] or "international").lower()

    intl_qual = evaluate_international_qualification_context(
        db,
        ctx=ctx,
        institution=institution,
        pathway=pathway,
    )

    # Query non-rejected requirements matching institution, pathway, classification, level, year
    allowed_applicant_types = [pathway, "all"]
    if eff_class == "international":
        allowed_applicant_types.append(f"international_{pathway}")

    req_rows = (
        db.query(InstitutionRequirement)
        .options(
            joinedload(InstitutionRequirement.template),
            joinedload(InstitutionRequirement.conditions),
            joinedload(InstitutionRequirement.source),
        )
        .filter(
            InstitutionRequirement.institution_id == institution.id,
            InstitutionRequirement.is_current == True,
            InstitutionRequirement.academic_year == eff_year,
            InstitutionRequirement.applicant_type.in_(allowed_applicant_types),
            InstitutionRequirement.applicant_classification.in_([eff_class, "all"]),
            InstitutionRequirement.verification_status != "rejected",
        )
        .order_by(InstitutionRequirement.created_at.asc())
        .all()
    )

    if degree_level:
        dl_low = degree_level.strip().lower()
        req_rows = [
            r for r in req_rows
            if not r.degree_level or r.degree_level.lower() in (dl_low, "all", "bachelors" if dl_low == "undergraduate" else dl_low)
        ]

    if eff_program:
        p_low = eff_program.strip().lower()
        req_rows = [
            r for r in req_rows
            if not r.program_name_filter
            or r.program_name_filter.lower() in p_low
            or p_low in r.program_name_filter.lower()
        ]
    else:
        req_rows = [r for r in req_rows if not r.program_name_filter]

    if eff_intake:
        in_low = eff_intake.strip().lower()
        # Match general requirements (intake_term is None/'all') or matching season ('fall' in 'fall 2027')
        season = in_low.split()[0] if in_low.split() else in_low
        req_rows = [
            r for r in req_rows
            if not r.intake_term
            or r.intake_term.lower() == "all"
            or season in r.intake_term.lower()
            or r.intake_term.lower() in in_low
        ]

    evaluated_all: List[EvaluatedRequirementItemSchema] = [
        _evaluate_single_requirement(
            req=r,
            ctx=ctx,
            intl_qual=intl_qual,
            pathway=pathway,
            intended_major=eff_program,
            application_id=application.id if application else None,
        )
        for r in req_rows
    ]

    applicable = [e for e in evaluated_all if e.criticality != "not_applicable"]
    mandatory = [e for e in applicable if e.criticality == "required" and e.is_verified_official]
    optional = [e for e in applicable if e.criticality == "optional"]
    conditional = [
        e for e in applicable
        if e.criticality == "conditional" or any(r.id == e.requirement_id and r.conditions for r in req_rows)
    ]
    unknown = [e for e in applicable if e.criticality == "unknown" or e.evaluation_state == "unknown"]
    awaiting_verif = [e for e in applicable if not e.is_verified_official and e.criticality != "unknown"]
    manual_review = [
        e for e in applicable
        if e.evaluation_state in ("manual_review_required", "deferred_coursework_pending")
    ]
    completed = [e for e in applicable if e.evaluation_state == "completed"]
    missing = [
        e for e in applicable
        if e.evaluation_state in ("missing", "in_progress", "deferred_coursework_pending")
        and e.criticality in ("required", "conditional")
        and e.is_verified_official
    ]

    # Compute Section 7 Readiness Dimensions (6 canonical dimensions)
    dimensions: List[ReadinessDimensionProgressSchema] = []
    for dim_key in READINESS_DIMENSIONS_6:
        dim_items = [e for e in applicable if e.readiness_dimension == dim_key]
        dim_mand = [e for e in dim_items if e.counts_toward_readiness]
        dim_mand_done = [e for e in dim_mand if e.evaluation_state == "completed"]
        dim_opt = [e for e in dim_items if e.criticality == "optional"]
        dim_unk = [e for e in dim_items if not e.is_verified_official or e.criticality == "unknown"]
        dim_man = [
            e for e in dim_items
            if e.evaluation_state in ("manual_review_required", "deferred_coursework_pending")
        ]

        if not dim_mand:
            d_pct = None
            d_status = "needs_attention" if dim_man else "no_mandatory_items"
        else:
            raw_pct = int(round((len(dim_mand_done) / len(dim_mand)) * 100))
            if len(dim_mand_done) < len(dim_mand) and raw_pct >= 100:
                raw_pct = 99
            d_pct = raw_pct
            if len(dim_mand_done) == len(dim_mand):
                d_status = "completed"
            elif dim_man:
                d_status = "needs_attention"
            elif len(dim_mand_done) > 0 or any(e.evaluation_state == "in_progress" for e in dim_mand):
                d_status = "in_progress"
            else:
                d_status = "missing"

        dimensions.append(
            ReadinessDimensionProgressSchema(
                dimension=dim_key,
                mandatory_verified_total=len(dim_mand),
                mandatory_verified_completed=len(dim_mand_done),
                optional_total=len(dim_opt),
                unknown_or_unverified_total=len(dim_unk),
                manual_review_total=len(dim_man),
                progress_pct=d_pct,
                status=d_status,
            )
        )

    # Compute Overall Section 7 Readiness Percentage & 6-Way Status
    mand_eval = [e for e in applicable if e.counts_toward_readiness]
    mand_total = len(mand_eval)
    mand_done = sum(1 for e in mand_eval if e.evaluation_state == "completed")
    mand_in_prog = sum(1 for e in mand_eval if e.evaluation_state == "in_progress")
    mand_missing = mand_total - mand_done
    has_any_verified = any(e.is_verified_official for e in evaluated_all)

    if not has_any_verified or mand_total == 0:
        if not has_any_verified:
            readiness_status = "requirements_unavailable"
            readiness_pct = 0
        else:
            # Verified optional/informational rows exist, but 0 mandatory verified items
            readiness_status = "needs_attention" if (unknown or awaiting_verif or manual_review) else "ready_for_review"
            readiness_pct = 0 if (unknown or awaiting_verif) else 100
    else:
        raw_overall = int(round((mand_done / mand_total) * 100))
        # Section 7 strict rule: NEVER display 100% when mandatory verified requirements are incomplete!
        if mand_missing > 0 and raw_overall >= 100:
            raw_overall = 99
        readiness_pct = raw_overall

        has_manual_or_deferred_on_mand = any(
            e.evaluation_state in ("manual_review_required", "deferred_coursework_pending")
            for e in mand_eval
        )
        if mand_missing == 0:
            readiness_status = "ready_for_review"
        elif has_manual_or_deferred_on_mand or any(r.verification_status == "conflicting_information" for r in req_rows):
            readiness_status = "needs_attention"
        elif mand_done == 0 and mand_in_prog == 0:
            readiness_status = "not_started"
        elif readiness_pct >= 75:
            readiness_status = "nearly_ready"
        else:
            readiness_status = "in_progress"

    # Explicit partial evaluation & deferred coursework notices
    partial_warnings: List[str] = []
    if not has_any_verified:
        partial_warnings.append(
            f"Officially verified admission requirements are not yet available in UniGlobe for "
            f"{institution.official_name} ({pathway.replace('_', ' ')}). Your application cannot be "
            f"fully evaluated until official university requirements are verified."
        )
    if unknown:
        partial_warnings.append(
            f"{len(unknown)} requirement(s) remain explicitly unknown; this application has not been fully evaluated."
        )
    if awaiting_verif:
        partial_warnings.append(
            f"{len(awaiting_verif)} requirement(s) have unreviewed, secondary, or expired sources and "
            f"are excluded from mandatory readiness until verified by an administrator."
        )
    if manual_review:
        partial_warnings.append(
            f"{len(manual_review)} requirement(s) require manual credential, coursework, or institutional review."
        )

    deferred_notice: Optional[str] = None
    if pathway == "transfer" and ctx.get("coursework_entry_status") in ("intentionally_deferred", "partially_entered"):
        deferred_notice = (
            f"Transfer coursework entry is currently marked '{ctx.get('coursework_entry_status')}'. "
            f"Deferred coursework is never treated as an academic failure, and you can add your college "
            f"courses in Academic History at any time to complete prerequisite verification."
        )

    verif_dates = [e.verified_at for e in evaluated_all if e.verified_at is not None]
    most_recent_verif = max(verif_dates) if verif_dates else None

    # Deadlines, Native-Currency Application Fees, and Linked Sources (Section 9)
    dl_rows = (
        db.query(Deadline)
        .filter(
            Deadline.institution_id == institution.id,
            Deadline.is_current == True,
            Deadline.academic_year == eff_year,
            Deadline.applicant_type.in_(allowed_applicant_types),
            Deadline.verification_status != "rejected",
        )
        .order_by(Deadline.deadline_date.asc().nulls_last())
        .all()
    )
    deadlines_out = [_serialize_deadline_item(d) for d in dl_rows]

    fee_rows = (
        db.query(InstitutionApplicationFee)
        .filter(
            InstitutionApplicationFee.institution_id == institution.id,
            InstitutionApplicationFee.is_current == True,
            InstitutionApplicationFee.academic_year == eff_year,
            InstitutionApplicationFee.applicant_pathway.in_(allowed_applicant_types),
            InstitutionApplicationFee.applicant_classification.in_([eff_class, "all"]),
            InstitutionApplicationFee.verification_status != "rejected",
        )
        .order_by(InstitutionApplicationFee.created_at.asc())
        .all()
    )
    fees_out: List[InstitutionApplicationFeeSchema] = []
    for f in fee_rows:
        f_status, _ = _is_effectively_verified_official(f.verification_status, f.expires_at)
        fees_out.append(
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
                verification_status=f_status,
                retrieved_at=f.retrieved_at,
                verified_at=f.verified_at,
                reviewer_name=f.reviewer_name,
                expires_at=f.expires_at,
            )
        )

    # Collect unique supporting official sources
    source_ids = {r.source_id for r in req_rows if r.source_id} | {d.source_id for d in dl_rows if d.source_id} | {
        f.source_id for f in fee_rows if f.source_id
    }
    sources_out: List[RequirementSourceSchema] = []
    if source_ids:
        src_rows = (
            db.query(RequirementSource)
            .filter(RequirementSource.id.in_(list(source_ids)), RequirementSource.is_active == True)
            .order_by(RequirementSource.verified_at.desc().nulls_last())
            .all()
        )
        for s in src_rows:
            s_norm, _ = _is_effectively_verified_official(s.verification_status, s.expires_at)
            sup_cnt = sum(1 for r in req_rows if r.source_id == s.id)
            sources_out.append(
                RequirementSourceSchema(
                    id=s.id,
                    institution_id=s.institution_id,
                    country_code=s.country_code,
                    source_title=s.source_title,
                    official_source_url=s.official_source_url,
                    publishing_institution=s.publishing_institution,
                    evidence_summary=s.evidence_summary,
                    source_type=s.source_type,
                    verification_status=s_norm,
                    retrieved_at=s.retrieved_at,
                    verified_at=s.verified_at,
                    reviewer_name=s.reviewer_name,
                    reviewer_notes=s.reviewer_notes,
                    expires_at=s.expires_at,
                    supported_requirements_count=sup_cnt,
                )
            )

    app_id = application.id if application else UUID("00000000-0000-0000-0000-000000000000")
    readiness = ApplicationReadinessReportSchema(
        application_id=app_id,
        institution_id=institution.id,
        institution_name=institution.official_name,
        country_code=(institution.country_code or "US").strip(),
        program_name=eff_program,
        degree_level=degree_level or "undergraduate",
        applicant_pathway=pathway,
        applicant_classification=eff_class,
        academic_year=eff_year,
        intake_term=eff_intake,
        readiness_status=readiness_status,
        readiness_percentage=readiness_pct,
        mandatory_verified_total=mand_total,
        mandatory_verified_completed=mand_done,
        mandatory_verified_missing=mand_missing,
        optional_total=len(optional),
        conditional_total=len(conditional),
        unknown_total=len(unknown),
        awaiting_verification_total=len(awaiting_verif),
        manual_review_total=len(manual_review),
        has_verified_requirements=has_any_verified,
        partial_evaluation_warning=" ".join(partial_warnings) if partial_warnings else None,
        deferred_coursework_notice=deferred_notice,
        is_snapshot_locked=bool(ctx["is_snapshot_locked"]),
        evaluated_from_frozen_snapshot=bool(ctx["evaluated_from_frozen_snapshot"]),
        most_recent_verification_at=most_recent_verif,
        non_admission_probability_disclaimer=NON_ADMISSION_PROBABILITY_DISCLAIMER,
        non_submission_disclaimer=NON_SUBMISSION_DISCLAIMER,
        dimensions=dimensions,
    )

    return ApplicationRequirementsEvaluationResponseSchema(
        readiness=readiness,
        international_qualification=intl_qual,
        applicable_requirements=applicable,
        mandatory_requirements=mandatory,
        optional_requirements=optional,
        conditional_requirements=conditional,
        unknown_requirements=unknown,
        completed_requirements=completed,
        missing_requirements=missing,
        awaiting_verification_requirements=awaiting_verif,
        manual_review_requirements=manual_review,
        deadlines=deadlines_out,
        application_fees=fees_out,
        sources=sources_out,
    )


def sync_mutable_application_readiness(
    db: Session,
    application: Application,
    profile: StudentProfile,
) -> ApplicationRequirementsEvaluationResponseSchema:
    """
    Recalculates an application's requirements evaluation and persists updated
    `Application.readiness_pct` and `ApplicationRequirementStatus` rows ONLY when
    the application is still mutable (never mutates a locked submitted snapshot!).
    """
    institution = application.institution or (
        db.query(Institution).filter(Institution.id == application.institution_id).first()
    )
    evaluation = evaluate_application_requirements(
        db,
        institution=institution,
        profile=profile,
        applicant_pathway=application.applicant_type,
        application=application,
        program_name=application.intended_major,
        academic_year=application.academic_year or "2026-2027",
        intake_term=application.intended_term,
    )

    if is_application_snapshot_locked(application):
        return evaluation

    application.readiness_pct = evaluation.readiness.readiness_percentage
    if evaluation.readiness.has_verified_requirements:
        # Synchronize ApplicationRequirementStatus rows cleanly while keeping legacy compatibility
        existing_by_req_id = {
            rs.institution_requirement_id: rs
            for rs in (application.requirements_status or [])
            if rs.institution_requirement_id is not None
        }
        seen_ids: Set[UUID] = set()
        for item in evaluation.applicable_requirements:
            seen_ids.add(item.requirement_id)
            mapped_status = (
                "completed"
                if item.evaluation_state == "completed"
                else (
                    "in_progress"
                    if item.evaluation_state == "in_progress"
                    else (
                        "needs_verification"
                        if item.evaluation_state in ("manual_review_required", "awaiting_verification", "deferred_coursework_pending", "unknown")
                        else "missing"
                    )
                )
            )
            legacy_verif = "verified" if item.is_verified_official else item.verification_status
            existing_row = existing_by_req_id.get(item.requirement_id)
            if existing_row:
                existing_row.title = item.title
                existing_row.importance = item.criticality
                existing_row.status = mapped_status
                existing_row.notes = item.reason
                existing_row.verification_status = legacy_verif
                existing_row.source_url = item.official_source_url
                existing_row.auto_matched = item.evaluation_state == "completed"
            else:
                db.add(
                    ApplicationRequirementStatus(
                        application_id=application.id,
                        institution_requirement_id=item.requirement_id,
                        title=item.title,
                        category=item.readiness_dimension,
                        importance=item.criticality,
                        status=mapped_status,
                        notes=item.reason,
                        auto_matched=(item.evaluation_state == "completed"),
                        verification_status=legacy_verif,
                        source_url=item.official_source_url,
                    )
                )
        db.commit()
        db.refresh(application)

    return evaluation
