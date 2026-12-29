from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import (
    VALID_STUDENT_PATHWAYS,
    ensure_pathway_subprofile,
    get_current_user,
    get_effective_student_pathway,
)
from app.core.security_logging import log_security_event
from app.database import get_db
from app.models.application import ExtracurricularActivity, StandardizedTest
from app.models.course import Course
from app.models.enrollment import EnrollmentRecord
from app.models.institution import Institution
from app.models.profile import (
    CitizenshipRecord,
    FirstYearProfile,
    StudentAward,
    StudentProfile,
    TransferProfile,
)
from app.models.user import User
from app.schemas.profile import (
    ActivityReorderRequest,
    CourseSchema,
    CourseUpdateSchema,
    EnrollmentSchema,
    EnrollmentUpdateSchema,
    ExtracurricularActivitySchema,
    ExtracurricularActivityUpdateSchema,
    OnboardingCompleteRequest,
    OnboardingSectionAutosaveRequest,
    ProfileCompletionReportSchema,
    StandardizedTestSchema,
    StandardizedTestUpdateSchema,
    StudentAwardSchema,
    StudentAwardUpdateSchema,
    StudentProfileCreate,
    StudentProfileResponse,
    StudentProfileUpdate,
)
from app.services.country_normalization import normalize_single_country_input
from app.services.profile_completion_engine import (
    SCALE_NUMERIC_DEFAULT,
    VALID_ACTIVITIES_STATUSES,
    VALID_COURSEWORK_ENTRY_STATUSES,
    VALID_GRADING_SCALE_TYPES,
    evaluate_profile_completion,
    extract_numeric_grade_and_scale_for_storage,
    sync_profile_completion_pct,
    validate_date_of_birth,
    validate_grade_on_original_scale,
    validate_subject_grades,
)

router = APIRouter()

FIRST_YEAR_ONLY_SECTIONS = {"education", "academic_interests", "additional_info"}
TRANSFER_ONLY_SECTIONS = {"institutions", "academic_performance", "coursework", "intended_transfer"}
SHARED_SECTIONS = {"personal_info", "testing", "activities", "awards"}
ALL_ONBOARDING_SECTIONS = FIRST_YEAR_ONLY_SECTIONS | TRANSFER_ONLY_SECTIONS | SHARED_SECTIONS


def calculate_profile_completion(profile: StudentProfile, db: Optional[Session] = None) -> int:
    """Backward-compatible helper backed by the pathway-specific completion engine."""
    if db is not None:
        return evaluate_profile_completion(db, profile, user=profile.user).overall_percentage
    score = 0
    if profile.first_name and profile.last_name:
        score += 20
    if profile.country_code and profile.country_of_residence:
        score += 15
    if profile.date_of_birth or profile.city:
        score += 10
    if profile.intended_major or profile.is_major_undecided:
        score += 20
    if profile.enrollments and len(profile.enrollments) > 0:
        score += 25
    if profile.extracurriculars and len(profile.extracurriculars) > 0:
        score += 10
    return min(100, score)


def _normalize_iso2_country(raw: Optional[str]) -> Optional[str]:
    if raw is None:
        return None
    clean = str(raw).strip()
    if not clean:
        return None
    norm = normalize_single_country_input(clean)
    if norm and len(norm) == 2 and norm.isalpha():
        return norm.upper()
    if len(clean) == 2 and clean.isalpha():
        return clean.upper()
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=f"Invalid country identifier '{clean}'. Use a valid country name or ISO-2 code.",
    )


def _parse_iso_date_field(raw: Any, field_label: str) -> Optional[date]:
    if raw is None or raw == "":
        return None
    if isinstance(raw, date):
        return raw
    try:
        return date.fromisoformat(str(raw).strip()[:10])
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid date format for {field_label}. Expected YYYY-MM-DD.",
        )


def _sync_primary_citizenship(db: Session, profile: StudentProfile) -> None:
    cc = (profile.country_code or "").strip().upper()[:2]
    if not cc:
        return
    primary = (
        db.query(CitizenshipRecord)
        .filter(CitizenshipRecord.profile_id == profile.id, CitizenshipRecord.is_primary == "Y")
        .first()
    )
    if primary:
        primary.country_code = cc
    else:
        db.add(
            CitizenshipRecord(
                profile_id=profile.id,
                country_code=cc,
                citizenship_type="citizen",
                is_primary="Y",
            )
        )


def _require_owned_profile(db: Session, current_user: User) -> StudentProfile:
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == current_user.id).first()
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student profile not found. Please initialize your profile.",
        )
    return profile


def _require_owned_profile_by_id(
    db: Session,
    current_user: User,
    profile_id: UUID,
) -> StudentProfile:
    profile = db.query(StudentProfile).filter(StudentProfile.id == profile_id).first()
    if not profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student profile not found.")
    if profile.user_id != current_user.id:
        log_security_event(
            "cross_user_profile_access_blocked",
            "denied",
            actor_user_id=str(current_user.id),
            resource_type="student_profile",
            resource_id=str(profile_id),
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: you cannot view or modify another student's profile.",
        )
    return profile


def _bump_section_and_version(profile: StudentProfile, section_key: Optional[str] = None) -> None:
    now = datetime.now(timezone.utc)
    profile.profile_version = int(profile.profile_version or 1) + 1
    profile.updated_at = now
    if section_key:
        ts = dict(profile.section_timestamps) if isinstance(profile.section_timestamps, dict) else {}
        ts[section_key] = now.isoformat()
        profile.section_timestamps = ts
    if (profile.onboarding_status or "not_started") == "not_started":
        profile.onboarding_status = "in_progress"


def _enforce_expected_version(profile: StudentProfile, expected_version: Optional[int]) -> None:
    if expected_version is None:
        return
    current_ver = int(profile.profile_version or 1)
    if int(expected_version) != current_ver:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Concurrent update detected (client version {expected_version}, server version {current_ver}). "
                "Reloaded latest saved profile to prevent overwriting newer changes."
            ),
        )


def _serialize_profile_response(
    db: Session,
    profile: StudentProfile,
    user: User,
) -> StudentProfileResponse:
    pw = get_effective_student_pathway(db, user, persist_if_deterministic=False)
    if pw in VALID_STUDENT_PATHWAYS:
        ensure_pathway_subprofile(db, profile, pw)
        db.flush()
    report = sync_profile_completion_pct(db, profile, user=user)
    resp = StudentProfileResponse.model_validate(profile)
    resp.user_email = user.email
    resp.preferred_language = user.preferred_language
    resp.completion_report = report
    return resp


@router.get("/profile", response_model=StudentProfileResponse, tags=["Profile"])
def get_student_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_owned_profile(db, current_user)
    resp = _serialize_profile_response(db, profile, current_user)
    db.commit()
    return resp


@router.get("/profiles/{profile_id}", response_model=StudentProfileResponse, tags=["Profile"])
def get_student_profile_by_id(
    profile_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_owned_profile_by_id(db, current_user, profile_id)
    resp = _serialize_profile_response(db, profile, current_user)
    db.commit()
    return resp


@router.get("/profile/completion", response_model=ProfileCompletionReportSchema, tags=["Profile"])
def get_student_profile_completion(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_owned_profile(db, current_user)
    pw = get_effective_student_pathway(db, current_user, persist_if_deterministic=False)
    if pw in VALID_STUDENT_PATHWAYS:
        ensure_pathway_subprofile(db, profile, pw)
    report = sync_profile_completion_pct(db, profile, user=current_user)
    db.commit()
    return report


@router.post("/profile", response_model=StudentProfileResponse, status_code=status.HTTP_201_CREATED, tags=["Profile"])
def create_student_profile(
    profile_in: StudentProfileCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    existing = db.query(StudentProfile).filter(StudentProfile.user_id == current_user.id).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Student profile already exists for this user.",
        )

    data = profile_in.model_dump()
    if data.get("date_of_birth") is not None:
        dob_ok, dob_err = validate_date_of_birth(data["date_of_birth"])
        if not dob_ok:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=dob_err)

    if data.get("country_code"):
        data["country_code"] = _normalize_iso2_country(data["country_code"])
    if data.get("country_of_residence"):
        data["country_of_residence"] = _normalize_iso2_country(data["country_of_residence"])
    if data.get("preferred_countries"):
        data["preferred_countries"] = [
            c for c in (_normalize_iso2_country(x) for x in data["preferred_countries"]) if c
        ]
    if data.get("annual_budget_currency"):
        data["annual_budget_currency"] = data["annual_budget_currency"].strip().upper()[:3]

    existing_pathway = get_effective_student_pathway(db, current_user, persist_if_deterministic=False)
    req_pathway = (data.get("applicant_type") or "").strip().lower()
    if req_pathway and req_pathway not in ("first_year", "transfer", "graduate", "both", "undecided"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid applicant pathway.",
        )

    if existing_pathway in VALID_STUDENT_PATHWAYS:
        if req_pathway in VALID_STUDENT_PATHWAYS and req_pathway != existing_pathway:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"Account pathway is permanently set to '{existing_pathway}'. "
                    "Use Account Settings with explicit confirmation to request a pathway change."
                ),
            )
        data["applicant_type"] = existing_pathway
    elif req_pathway in VALID_STUDENT_PATHWAYS:
        current_user.applicant_type = req_pathway
        current_user.pathway_confirmed_at = datetime.now(timezone.utc)
        data["applicant_type"] = req_pathway

    profile = StudentProfile(
        user_id=current_user.id,
        onboarding_status="in_progress",
        onboarding_current_step=1,
        profile_version=1,
        section_timestamps={"personal_info": datetime.now(timezone.utc).isoformat()},
        **data,
    )
    db.add(profile)
    db.flush()
    _sync_primary_citizenship(db, profile)
    if profile.applicant_type in VALID_STUDENT_PATHWAYS:
        ensure_pathway_subprofile(db, profile, profile.applicant_type)
    resp = _serialize_profile_response(db, profile, current_user)
    db.commit()
    db.refresh(profile)
    log_security_event(
        "student_profile_created",
        "success",
        actor_user_id=str(current_user.id),
        resource_type="student_profile",
        resource_id=str(profile.id),
        details={"pathway": profile.applicant_type},
    )
    return resp


def _apply_profile_patch(
    db: Session,
    current_user: User,
    profile: StudentProfile,
    profile_update: StudentProfileUpdate,
) -> StudentProfileResponse:
    _enforce_expected_version(profile, profile_update.expected_version)
    update_data = profile_update.model_dump(
        exclude_unset=True,
        exclude={"profile_completion_pct", "expected_version"},
    )

    if "date_of_birth" in update_data and update_data["date_of_birth"] is not None:
        dob_ok, dob_err = validate_date_of_birth(update_data["date_of_birth"])
        if not dob_ok:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=dob_err)

    if "activities_status" in update_data and update_data["activities_status"] is not None:
        act_st = str(update_data["activities_status"]).strip().lower()
        if act_st not in VALID_ACTIVITIES_STATUSES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid activities_status '{act_st}'.",
            )
        if len(profile.extracurriculars or []) > 0 and act_st in ("no_activities", "not_specified"):
            act_st = "has_activities"
        update_data["activities_status"] = act_st

    existing_pathway = get_effective_student_pathway(db, current_user)
    if "applicant_type" in update_data and update_data["applicant_type"] is not None:
        attempted = update_data["applicant_type"].strip().lower()
        if attempted not in ("first_year", "transfer", "graduate", "both", "undecided"):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid applicant pathway.")
        if existing_pathway in VALID_STUDENT_PATHWAYS and attempted != existing_pathway:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    "Applicant pathway cannot be changed through ordinary profile edits. "
                    "Use Account Settings pathway migration with explicit confirmation."
                ),
            )
        if existing_pathway in VALID_STUDENT_PATHWAYS:
            update_data["applicant_type"] = existing_pathway

    for code_field in ("country_code", "country_of_residence"):
        if code_field in update_data and update_data[code_field]:
            update_data[code_field] = _normalize_iso2_country(update_data[code_field])
    if "preferred_countries" in update_data and update_data["preferred_countries"] is not None:
        update_data["preferred_countries"] = [
            c for c in (_normalize_iso2_country(x) for x in update_data["preferred_countries"]) if c
        ]
    if update_data.get("annual_budget_currency"):
        update_data["annual_budget_currency"] = update_data["annual_budget_currency"].strip().upper()[:3]

    for field, value in update_data.items():
        setattr(profile, field, value)

    _sync_primary_citizenship(db, profile)
    _bump_section_and_version(profile)
    resp = _serialize_profile_response(db, profile, current_user)
    db.commit()
    return resp


@router.patch("/profile", response_model=StudentProfileResponse, tags=["Profile"])
def update_student_profile(
    profile_update: StudentProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_owned_profile(db, current_user)
    return _apply_profile_patch(db, current_user, profile, profile_update)


@router.patch("/profiles/{profile_id}", response_model=StudentProfileResponse, tags=["Profile"])
def update_student_profile_by_id(
    profile_id: UUID,
    profile_update: StudentProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_owned_profile_by_id(db, current_user, profile_id)
    return _apply_profile_patch(db, current_user, profile, profile_update)


@router.patch(
    "/profile/onboarding/{section_key}",
    response_model=StudentProfileResponse,
    tags=["Onboarding & Profile"],
)
def autosave_onboarding_section(
    section_key: str,
    payload: OnboardingSectionAutosaveRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Authenticated section-level autosave & step-save endpoint with:
    - Strict First-Year vs Transfer pathway enforcement.
    - Optimistic concurrency control (`expected_version` -> HTTP 409 on stale tab save).
    - Server-side section timestamps and real completion recalculation.
    """
    sec = (section_key or "").strip().lower()
    if sec not in ALL_ONBOARDING_SECTIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported onboarding section '{sec}'.",
        )

    profile = _require_owned_profile(db, current_user)
    _enforce_expected_version(profile, payload.expected_version)

    pathway = get_effective_student_pathway(db, current_user)
    if pathway not in VALID_STUDENT_PATHWAYS:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Applicant pathway ('first_year' or 'transfer') must be selected before onboarding.",
        )

    if pathway == "first_year" and sec in TRANSFER_ONLY_SECTIONS:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"First-Year students cannot save Transfer onboarding section '{sec}'.",
        )
    if pathway == "transfer" and sec in FIRST_YEAR_ONLY_SECTIONS:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Transfer students cannot save First-Year onboarding section '{sec}'.",
        )

    ensure_pathway_subprofile(db, profile, pathway)
    data = payload.data or {}

    if sec == "personal_info":
        for str_field, max_len in (
            ("first_name", 100),
            ("middle_name", 100),
            ("last_name", 100),
            ("preferred_first_name", 100),
            ("phone_number", 20),
            ("city", 100),
            ("address_line_1", 200),
            ("state_province", 100),
            ("postal_code", 20),
        ):
            if str_field in data:
                raw_v = data[str_field]
                setattr(profile, str_field, (str(raw_v).strip()[:max_len] or None) if raw_v is not None else None)

        if "date_of_birth" in data:
            parsed_dob = _parse_iso_date_field(data.get("date_of_birth"), "date_of_birth")
            if parsed_dob is not None:
                dob_ok, dob_err = validate_date_of_birth(parsed_dob)
                if not dob_ok:
                    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=dob_err)
            profile.date_of_birth = parsed_dob

        if "country_code" in data and data["country_code"]:
            profile.country_code = _normalize_iso2_country(data["country_code"])
        if "country_of_residence" in data and data["country_of_residence"]:
            profile.country_of_residence = _normalize_iso2_country(data["country_of_residence"])
        elif "current_country" in data and data["current_country"]:
            profile.country_of_residence = _normalize_iso2_country(data["current_country"])

        if "preferred_language" in data and data["preferred_language"]:
            current_user.preferred_language = str(data["preferred_language"]).strip()[:10]

        _sync_primary_citizenship(db, profile)

    elif sec == "education":
        fy = db.query(FirstYearProfile).filter(FirstYearProfile.profile_id == profile.id).first()
        if "secondary_school_name" in data:
            fy.secondary_school_name = (str(data["secondary_school_name"]).strip()[:300] or None) if data["secondary_school_name"] else None
        if "secondary_school_country" in data and data["secondary_school_country"]:
            fy.secondary_school_country = _normalize_iso2_country(data["secondary_school_country"])
        if "secondary_school_city" in data:
            fy.secondary_school_city = (str(data["secondary_school_city"]).strip()[:100] or None) if data["secondary_school_city"] else None
        if "graduation_status" in data:
            fy.graduation_status = (str(data["graduation_status"]).strip()[:40] or None) if data["graduation_status"] else None
        if "graduation_date" in data:
            fy.graduation_date = _parse_iso_date_field(data.get("graduation_date"), "graduation_date")
        if "actual_graduation_date" in data:
            fy.actual_graduation_date = _parse_iso_date_field(data.get("actual_graduation_date"), "actual_graduation_date")
        if "high_school_curriculum" in data:
            fy.high_school_curriculum = (str(data["high_school_curriculum"]).strip()[:120] or None) if data["high_school_curriculum"] else None
        if "examination_system" in data:
            fy.examination_system = (str(data["examination_system"]).strip()[:120] or None) if data["examination_system"] else None
        if "grading_scale_type" in data and data["grading_scale_type"]:
            st = str(data["grading_scale_type"]).strip().lower()
            if st not in VALID_GRADING_SCALE_TYPES:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid grading scale '{st}'.")
            fy.grading_scale_type = st
            if st in SCALE_NUMERIC_DEFAULT:
                fy.secondary_gpa_scale = SCALE_NUMERIC_DEFAULT[st]
            else:
                fy.secondary_gpa = None
                fy.secondary_gpa_scale = None
        if "grading_scale_label" in data:
            fy.grading_scale_label = (str(data["grading_scale_label"]).strip()[:100] or None) if data["grading_scale_label"] else None
        if "education_system_details" in data and isinstance(data["education_system_details"], dict):
            merged_details = dict(fy.education_system_details or {})
            for dk, dv in data["education_system_details"].items():
                merged_details[str(dk)[:60]] = dv
            fy.education_system_details = merged_details
        if "subject_grades" in data:
            ok_sg, err_sg, cleaned_sg = validate_subject_grades(fy.grading_scale_type, data.get("subject_grades"))
            if not ok_sg:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=err_sg)
            fy.subject_grades = cleaned_sg
        # Student self-entered grades are always recorded honestly as self_reported
        fy.grade_verification_status = "self_reported"

        if "reported_grade_value" in data:
            raw_grade = str(data["reported_grade_value"]).strip()[:60] if data["reported_grade_value"] is not None else ""
            fy.reported_grade_value = raw_grade or None
            if raw_grade:
                ok_g, err_g = validate_grade_on_original_scale(
                    fy.grading_scale_type,
                    raw_grade,
                    None,
                    grading_scale_label=fy.grading_scale_label,
                    education_system_details=fy.education_system_details,
                )
                if not ok_g:
                    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=err_g)
                num_val, num_scale = extract_numeric_grade_and_scale_for_storage(
                    fy.grading_scale_type,
                    raw_grade,
                    explicit_numeric_scale=(
                        float(data["secondary_gpa_scale"])
                        if data.get("secondary_gpa_scale") not in (None, "")
                        else None
                    ),
                    education_system_details=fy.education_system_details,
                )
                fy.secondary_gpa = num_val
                fy.secondary_gpa_scale = num_scale
            else:
                fy.secondary_gpa = None
        if "secondary_gpa" in data and data["secondary_gpa"] is not None and data["secondary_gpa"] != "":
            num_val = float(data["secondary_gpa"])
            ok_g, err_g = validate_grade_on_original_scale(
                fy.grading_scale_type or "scale_20",
                fy.reported_grade_value,
                num_val,
                grading_scale_label=fy.grading_scale_label,
                education_system_details=fy.education_system_details,
            )
            if not ok_g:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=err_g)
            fy.secondary_gpa = num_val
            if not fy.reported_grade_value:
                fy.reported_grade_value = str(data["secondary_gpa"])
        if "class_rank" in data:
            fy.class_rank = int(data["class_rank"]) if data["class_rank"] not in (None, "") else None
        if "class_size" in data:
            fy.class_size = int(data["class_size"]) if data["class_size"] not in (None, "") else None
        if "transcript_availability" in data:
            fy.transcript_availability = (str(data["transcript_availability"]).strip()[:40] or None) if data["transcript_availability"] else None
        if "counselor_name" in data:
            fy.counselor_name = (str(data["counselor_name"]).strip()[:200] or None) if data["counselor_name"] else None
        if "counselor_email" in data:
            fy.counselor_email = (str(data["counselor_email"]).strip()[:255] or None) if data["counselor_email"] else None

        # Keep primary secondary EnrollmentRecord synchronized without silent scale conversion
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
                    enrollment_status="completed" if fy.graduation_status == "graduated" else "current",
                    is_current_institution=fy.graduation_status != "graduated",
                )
                db.add(sec_enr)
            sec_enr.institution_name_manual = fy.secondary_school_name
            sec_enr.institution_country = fy.secondary_school_country or profile.country_of_residence or "HT"
            sec_enr.institution_city = fy.secondary_school_city
            sec_enr.expected_graduation = fy.graduation_date
            sec_enr.end_date = fy.actual_graduation_date
            sec_enr.degree_type = fy.high_school_curriculum
            sec_enr.grading_scale_type = fy.grading_scale_type
            sec_enr.reported_gpa_value = fy.reported_grade_value
            sec_enr.cumulative_gpa = fy.secondary_gpa
            sec_enr.gpa_scale = fy.secondary_gpa_scale
            sec_enr.class_rank = fy.class_rank
            sec_enr.class_size = fy.class_size

    elif sec in ("academic_interests", "intended_transfer"):
        if "is_major_undecided" in data:
            profile.is_major_undecided = bool(data["is_major_undecided"])
        if "intended_major" in data:
            maj = (str(data["intended_major"]).strip()[:200] or None) if data["intended_major"] else None
            profile.intended_major = maj
            if pathway == "transfer":
                tp = db.query(TransferProfile).filter(TransferProfile.profile_id == profile.id).first()
                if tp:
                    tp.intended_transfer_major = maj
        if "secondary_interests" in data and isinstance(data["secondary_interests"], list):
            profile.secondary_interests = [str(s).strip()[:120] for s in data["secondary_interests"] if str(s).strip()]
        if "intended_degree_level" in data and data["intended_degree_level"]:
            profile.intended_degree_level = str(data["intended_degree_level"]).strip()[:30]
        if "intended_enrollment_year" in data:
            profile.intended_enrollment_year = (
                int(data["intended_enrollment_year"])
                if data["intended_enrollment_year"] not in (None, "")
                else None
            )
        if "intended_enrollment_term" in data:
            profile.intended_enrollment_term = (
                str(data["intended_enrollment_term"]).strip()[:20] or None
                if data["intended_enrollment_term"]
                else None
            )
        if "preferred_countries" in data and isinstance(data["preferred_countries"], list):
            profile.preferred_countries = [
                c for c in (_normalize_iso2_country(x) for x in data["preferred_countries"]) if c
            ]
        if "preferred_universities" in data and isinstance(data["preferred_universities"], list):
            cleaned_univs = []
            for item in data["preferred_universities"][:25]:
                if isinstance(item, dict) and item.get("official_name"):
                    cleaned_univs.append(
                        {
                            "institution_id": str(item["institution_id"]) if item.get("institution_id") else None,
                            "official_name": str(item["official_name"]).strip()[:300],
                            "country_code": str(item.get("country_code") or "").strip().upper()[:2] or None,
                        }
                    )
            profile.preferred_universities = cleaned_univs
        if "preferred_instruction_language" in data:
            profile.preferred_instruction_language = (
                str(data["preferred_instruction_language"]).strip()[:30] or None
                if data["preferred_instruction_language"]
                else None
            )
        if pathway == "transfer" and "desired_transferable_credits" in data:
            tp = db.query(TransferProfile).filter(TransferProfile.profile_id == profile.id).first()
            if tp:
                tp.desired_transferable_credits = (
                    float(data["desired_transferable_credits"])
                    if data["desired_transferable_credits"] not in (None, "")
                    else None
                )

    elif sec == "academic_performance":
        tp = db.query(TransferProfile).filter(TransferProfile.profile_id == profile.id).first()
        if "grading_scale_type" in data and data["grading_scale_type"]:
            st = str(data["grading_scale_type"]).strip().lower()
            if st not in VALID_GRADING_SCALE_TYPES:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid grading scale '{st}'.")
            tp.grading_scale_type = st
            if st in SCALE_NUMERIC_DEFAULT:
                tp.gpa_scale = SCALE_NUMERIC_DEFAULT[st]
            else:
                tp.cumulative_college_gpa = None
                tp.gpa_scale = None
        if "grading_scale_label" in data:
            tp.grading_scale_label = (str(data["grading_scale_label"]).strip()[:100] or None) if data["grading_scale_label"] else None
        if "education_system_details" in data and isinstance(data["education_system_details"], dict):
            merged_tr_details = dict(tp.education_system_details or {})
            for dk, dv in data["education_system_details"].items():
                merged_tr_details[str(dk)[:60]] = dv
            tp.education_system_details = merged_tr_details
        if "subject_grades" in data:
            ok_sg, err_sg, cleaned_sg = validate_subject_grades(tp.grading_scale_type, data.get("subject_grades"))
            if not ok_sg:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=err_sg)
            tp.subject_grades = cleaned_sg
        tp.grade_verification_status = "self_reported"

        if "reported_gpa_value" in data:
            raw_gpa = str(data["reported_gpa_value"]).strip()[:60] if data["reported_gpa_value"] is not None else ""
            tp.reported_gpa_value = raw_gpa or None
            if raw_gpa:
                ok_g, err_g = validate_grade_on_original_scale(
                    tp.grading_scale_type,
                    raw_gpa,
                    None,
                    grading_scale_label=tp.grading_scale_label,
                    education_system_details=tp.education_system_details,
                )
                if not ok_g:
                    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=err_g)
                num_val, num_scale = extract_numeric_grade_and_scale_for_storage(
                    tp.grading_scale_type,
                    raw_gpa,
                    explicit_numeric_scale=(
                        float(data["gpa_scale"])
                        if data.get("gpa_scale") not in (None, "")
                        else None
                    ),
                    education_system_details=tp.education_system_details,
                )
                tp.cumulative_college_gpa = num_val
                tp.gpa_scale = num_scale
            else:
                tp.cumulative_college_gpa = None
        if "cumulative_college_gpa" in data and data["cumulative_college_gpa"] not in (None, ""):
            num_val = float(data["cumulative_college_gpa"])
            ok_g, err_g = validate_grade_on_original_scale(
                tp.grading_scale_type or "scale_4",
                tp.reported_gpa_value,
                num_val,
                grading_scale_label=tp.grading_scale_label,
                education_system_details=tp.education_system_details,
            )
            if not ok_g:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=err_g)
            tp.cumulative_college_gpa = num_val
            if not tp.reported_gpa_value:
                tp.reported_gpa_value = str(data["cumulative_college_gpa"])
        for num_field in ("earned_credits", "credits_in_progress", "credits_attempted"):
            if num_field in data:
                val = data[num_field]
                if val not in (None, ""):
                    fval = float(val)
                    if fval < 0:
                        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"{num_field} cannot be negative.")
                    setattr(tp, num_field, fval)
                else:
                    setattr(tp, num_field, None)
        if "credit_system" in data and data["credit_system"]:
            tp.credit_system = str(data["credit_system"]).strip()[:40]
        if "academic_standing" in data and data["academic_standing"]:
            tp.academic_standing = str(data["academic_standing"]).strip()[:50]
        if "academic_honors" in data:
            tp.academic_honors = (str(data["academic_honors"]).strip() or None) if data["academic_honors"] else None
        if "probation_disclosed" in data:
            tp.probation_disclosed = bool(data["probation_disclosed"]) if data["probation_disclosed"] is not None else None
        if "probation_explanation" in data:
            tp.probation_explanation = (str(data["probation_explanation"]).strip() or None) if data["probation_explanation"] else None
        if "expected_graduation_date" in data:
            tp.expected_graduation_date = _parse_iso_date_field(data.get("expected_graduation_date"), "expected_graduation_date")
        if "most_recent_term" in data:
            tp.most_recent_term = (str(data["most_recent_term"]).strip()[:40] or None) if data["most_recent_term"] else None
        if "transcript_status" in data and data["transcript_status"]:
            tp.transcript_status = str(data["transcript_status"]).strip()[:40]

    elif sec == "coursework":
        tp = db.query(TransferProfile).filter(TransferProfile.profile_id == profile.id).first()
        col_enrs = [
            e
            for e in (profile.enrollments or [])
            if e.enrollment_type in ("community_college", "undergraduate", "technical_college", "university")
        ]
        course_count = sum(len(e.courses or []) for e in col_enrs)

        if "coursework_entry_status" in data and data["coursework_entry_status"]:
            cws = str(data["coursework_entry_status"]).strip().lower()
            if cws not in VALID_COURSEWORK_ENTRY_STATUSES:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Invalid coursework_entry_status '{cws}'.",
                )
            if cws in ("completed", "partially_entered") and course_count == 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Add at least one course before marking coursework completed or partially entered, or choose deferred/unavailable.",
                )
            tp.coursework_entry_status = cws
            tp.import_coursework_later = cws in ("intentionally_deferred", "partially_entered")
        elif "import_coursework_later" in data:
            imp = bool(data["import_coursework_later"])
            tp.import_coursework_later = imp
            if imp:
                tp.coursework_entry_status = "partially_entered" if course_count > 0 else "intentionally_deferred"
            else:
                tp.coursework_entry_status = "completed" if course_count > 0 else "not_entered"

        if "syllabus_status" in data and data["syllabus_status"]:
            tp.syllabus_status = str(data["syllabus_status"]).strip()[:40]

    elif sec == "activities":
        if "activities_status" in data and data["activities_status"]:
            act_st = str(data["activities_status"]).strip().lower()
            if act_st not in VALID_ACTIVITIES_STATUSES:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Invalid activities_status '{act_st}'.",
                )
            if len(profile.extracurriculars or []) > 0 and act_st in ("no_activities", "not_specified"):
                act_st = "has_activities"
            profile.activities_status = act_st

    elif sec == "testing":
        if "testing_status" in data and data["testing_status"]:
            profile.testing_status = str(data["testing_status"]).strip()[:30]

    elif sec == "additional_info":
        existing_info = dict(profile.additional_information or {})
        for k in (
            "personal_circumstances",
            "educational_interruptions",
            "academic_context",
            "relevant_achievements",
            "application_notes",
        ):
            if k in data:
                existing_info[k] = str(data[k] or "").strip()[:4000]
        profile.additional_information = existing_info
        if "personal_background" in data:
            profile.personal_background = (str(data["personal_background"]).strip()[:4000] or None) if data["personal_background"] else None

    if payload.current_step is not None and 1 <= int(payload.current_step) <= 10:
        profile.onboarding_current_step = int(payload.current_step)

    _bump_section_and_version(profile, sec)
    resp = _serialize_profile_response(db, profile, current_user)
    db.commit()
    log_security_event(
        "profile_onboarding_section_saved",
        "success",
        actor_user_id=str(current_user.id),
        resource_type="student_profile",
        resource_id=str(profile.id),
        details={"section": sec, "version": profile.profile_version},
    )
    return resp


@router.post(
    "/profile/onboarding/complete",
    response_model=StudentProfileResponse,
    tags=["Onboarding & Profile"],
)
def complete_student_onboarding(
    payload: Optional[OnboardingCompleteRequest] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_owned_profile(db, current_user)
    if payload is not None:
        _enforce_expected_version(profile, payload.expected_version)

    pathway = get_effective_student_pathway(db, current_user)
    if pathway not in VALID_STUDENT_PATHWAYS:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Applicant pathway must be confirmed before completing onboarding.",
        )

    ensure_pathway_subprofile(db, profile, pathway)
    report = evaluate_profile_completion(db, profile, user=current_user)
    if not report.can_complete_onboarding:
        missing_summary = ", ".join(m.message_default for m in report.missing_required_fields[:5])
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot mark profile complete while mandatory fields are missing: {missing_summary}",
        )

    now = datetime.now(timezone.utc)
    if (
        pathway == "first_year"
        and len(profile.extracurriculars or []) == 0
        and (profile.activities_status or "not_specified") == "not_specified"
    ):
        # Never force a First-Year student without extracurricular activities to invent them
        profile.activities_status = "no_activities"
    profile.onboarding_status = "completed"
    profile.onboarding_completed_at = profile.onboarding_completed_at or now
    profile.onboarding_current_step = 8 if pathway == "first_year" else 9
    _bump_section_and_version(profile)
    resp = _serialize_profile_response(db, profile, current_user)
    db.commit()
    log_security_event(
        "profile_onboarding_completed",
        "success",
        actor_user_id=str(current_user.id),
        resource_type="student_profile",
        resource_id=str(profile.id),
        details={"pathway": pathway, "completion_pct": resp.profile_completion_pct},
    )
    return resp


# ============================================================================
# ENROLLMENT / INSTITUTION HISTORY CRUD (PER-USER OWNERSHIP ENFORCED)
# ============================================================================

def _sync_transfer_primary_institution(db: Session, profile: StudentProfile) -> None:
    tp = db.query(TransferProfile).filter(TransferProfile.profile_id == profile.id).first()
    if not tp:
        return
    col_enrs = (
        db.query(EnrollmentRecord)
        .filter(
            EnrollmentRecord.profile_id == profile.id,
            EnrollmentRecord.enrollment_type.in_(["community_college", "undergraduate", "technical_college", "university"]),
        )
        .order_by(EnrollmentRecord.is_current_institution.desc(), EnrollmentRecord.display_order.asc(), EnrollmentRecord.created_at.desc())
        .all()
    )
    if col_enrs:
        primary = col_enrs[0]
        tp.current_institution_id = primary.institution_id
        tp.current_institution_name = primary.institution_name_manual
        tp.current_institution_country = primary.institution_country
        tp.previous_institutions = [
            {
                "enrollment_id": str(e.id),
                "institution_id": str(e.institution_id) if e.institution_id else None,
                "name": e.institution_name_manual,
                "country": (e.institution_country or "").strip(),
                "city": e.institution_city,
                "is_verified": e.institution_id is not None,
            }
            for e in col_enrs[1:]
        ]


@router.post("/profile/enrollments", response_model=EnrollmentSchema, status_code=status.HTTP_201_CREATED, tags=["Profile"])
def add_enrollment_record(
    enrollment_in: EnrollmentSchema,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_owned_profile(db, current_user)

    manual_name = (enrollment_in.institution_name_manual or "").strip() or None
    inst_country = enrollment_in.institution_country
    inst_city = (enrollment_in.institution_city or "").strip() or None
    if enrollment_in.institution_id:
        linked_inst = db.query(Institution).filter(Institution.id == enrollment_in.institution_id).first()
        if linked_inst:
            manual_name = manual_name or linked_inst.official_name
            inst_country = inst_country or linked_inst.country_code
            inst_city = inst_city or linked_inst.city

    if not manual_name:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Institution name is required.",
        )

    norm_cc = _normalize_iso2_country(inst_country or "US") or "US"

    # Prevent accidental duplicate college enrollment entry with identical institution + start_date + type
    dup_q = db.query(EnrollmentRecord).filter(
        EnrollmentRecord.profile_id == profile.id,
        EnrollmentRecord.enrollment_type == enrollment_in.enrollment_type,
        EnrollmentRecord.institution_name_manual == manual_name,
    )
    if enrollment_in.start_date is not None:
        dup_q = dup_q.filter(EnrollmentRecord.start_date == enrollment_in.start_date)
    if dup_q.first() is not None and enrollment_in.enrollment_type != "secondary":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"An institution record for '{manual_name}' already exists in your academic history.",
        )

    if enrollment_in.grading_scale_type or enrollment_in.reported_gpa_value or enrollment_in.cumulative_gpa is not None:
        enr_scale = (enrollment_in.grading_scale_type or ("scale_4" if enrollment_in.gpa_scale == 4.0 else "scale_20" if enrollment_in.gpa_scale == 20.0 else "")).strip().lower()
        if enr_scale:
            ok_eg, err_eg = validate_grade_on_original_scale(
                enr_scale,
                enrollment_in.reported_gpa_value,
                enrollment_in.cumulative_gpa,
                grading_scale_label="Enrollment scale" if enr_scale == "other" and enrollment_in.gpa_scale is not None else None,
            )
            if not ok_eg and (enrollment_in.reported_gpa_value or enrollment_in.cumulative_gpa is not None):
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=err_eg)

    norm_gpa_scale = (
        None
        if (enrollment_in.grading_scale_type or "").strip().lower() in ("letter", "alevel", "other")
        and enrollment_in.gpa_scale is None
        else enrollment_in.gpa_scale
    )

    enrollment = EnrollmentRecord(
        profile_id=profile.id,
        institution_id=enrollment_in.institution_id,
        institution_name_manual=manual_name,
        institution_country=norm_cc,
        institution_city=inst_city,
        enrollment_type=enrollment_in.enrollment_type,
        enrollment_status=enrollment_in.enrollment_status,
        start_date=enrollment_in.start_date,
        end_date=enrollment_in.end_date,
        expected_graduation=enrollment_in.expected_graduation,
        degree_type=enrollment_in.degree_type,
        major=enrollment_in.major,
        academic_standing=enrollment_in.academic_standing,
        cumulative_gpa=enrollment_in.cumulative_gpa,
        gpa_scale=norm_gpa_scale,
        grading_scale_type=enrollment_in.grading_scale_type,
        reported_gpa_value=enrollment_in.reported_gpa_value,
        total_credits_attempted=enrollment_in.total_credits_attempted,
        total_credits_earned=enrollment_in.total_credits_earned,
        class_rank=enrollment_in.class_rank,
        class_size=enrollment_in.class_size,
        is_current_institution=enrollment_in.is_current_institution,
        display_order=enrollment_in.display_order,
    )
    db.add(enrollment)
    db.flush()
    _sync_transfer_primary_institution(db, profile)
    _bump_section_and_version(profile, "institutions" if enrollment_in.enrollment_type != "secondary" else "education")
    sync_profile_completion_pct(db, profile, user=current_user)
    db.commit()
    db.refresh(enrollment)
    return enrollment


@router.patch("/profile/enrollments/{enrollment_id}", response_model=EnrollmentSchema, tags=["Profile"])
def update_enrollment_record(
    enrollment_id: UUID,
    payload: EnrollmentUpdateSchema,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_owned_profile(db, current_user)
    enrollment = db.query(EnrollmentRecord).filter(EnrollmentRecord.id == enrollment_id).first()
    if not enrollment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Enrollment record not found.")
    if enrollment.profile_id != profile.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to another student's institution record.")

    updates = payload.model_dump(exclude_unset=True)
    if "institution_country" in updates and updates["institution_country"]:
        updates["institution_country"] = _normalize_iso2_country(updates["institution_country"])
    for k, v in updates.items():
        setattr(enrollment, k, v)

    db.flush()
    _sync_transfer_primary_institution(db, profile)
    _bump_section_and_version(profile, "institutions")
    sync_profile_completion_pct(db, profile, user=current_user)
    db.commit()
    db.refresh(enrollment)
    return enrollment


@router.delete("/profile/enrollments/{enrollment_id}", tags=["Profile"])
def delete_enrollment_record(
    enrollment_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_owned_profile(db, current_user)
    enrollment = db.query(EnrollmentRecord).filter(EnrollmentRecord.id == enrollment_id).first()
    if not enrollment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Enrollment record not found.")
    if enrollment.profile_id != profile.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to another student's institution record.")

    db.delete(enrollment)
    db.flush()
    _sync_transfer_primary_institution(db, profile)
    _bump_section_and_version(profile, "institutions")
    sync_profile_completion_pct(db, profile, user=current_user)
    db.commit()
    return {"deleted": True, "enrollment_id": str(enrollment_id)}


# ============================================================================
# COURSEWORK & CREDIT HISTORY CRUD
# ============================================================================

@router.post("/profile/enrollments/{enrollment_id}/courses", response_model=CourseSchema, status_code=status.HTTP_201_CREATED, tags=["Profile"])
def add_course_record(
    enrollment_id: UUID,
    course_in: CourseSchema,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_owned_profile(db, current_user)
    enrollment = (
        db.query(EnrollmentRecord)
        .filter(EnrollmentRecord.id == enrollment_id, EnrollmentRecord.profile_id == profile.id)
        .first()
    )
    if not enrollment:
        log_security_event(
            "enrollment_course_idor_blocked",
            "blocked",
            actor_user_id=str(current_user.id),
            resource_type="enrollment_record",
            resource_id=str(enrollment_id),
        )
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Enrollment record not found.")

    course = Course(
        enrollment_id=enrollment.id,
        course_code=(course_in.course_code or "").strip()[:50] or None,
        course_name=course_in.course_name.strip()[:300],
        department=(course_in.department or "").strip()[:200] or None,
        description=(course_in.description or "").strip() or None,
        credit_hours=course_in.credit_hours,
        credit_type=course_in.credit_type,
        grade=(course_in.grade or "").strip()[:20] or None,
        grade_points=course_in.grade_points,
        status=course_in.status,
        academic_term=(course_in.academic_term or "").strip()[:30] or None,
        academic_year=(course_in.academic_year or "").strip()[:9] or None,
        is_transferable=course_in.is_transferable,
        syllabus_availability=course_in.syllabus_availability or "not_available",
    )
    db.add(course)
    db.flush()
    tp = db.query(TransferProfile).filter(TransferProfile.profile_id == profile.id).first()
    if tp:
        tp.coursework_entry_status = "partially_entered" if tp.import_coursework_later else "completed"
    _bump_section_and_version(profile, "coursework")
    sync_profile_completion_pct(db, profile, user=current_user)
    db.commit()
    db.refresh(course)
    return course


@router.patch("/profile/courses/{course_id}", response_model=CourseSchema, tags=["Profile"])
def update_course_record(
    course_id: UUID,
    payload: CourseUpdateSchema,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_owned_profile(db, current_user)
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course record not found.")
    enr = db.query(EnrollmentRecord).filter(EnrollmentRecord.id == course.enrollment_id).first()
    if not enr or enr.profile_id != profile.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to another student's course record.")

    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(course, k, v)
    db.flush()
    _bump_section_and_version(profile, "coursework")
    sync_profile_completion_pct(db, profile, user=current_user)
    db.commit()
    db.refresh(course)
    return course


@router.delete("/profile/courses/{course_id}", tags=["Profile"])
def delete_course_record(
    course_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_owned_profile(db, current_user)
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course record not found.")
    enr = db.query(EnrollmentRecord).filter(EnrollmentRecord.id == course.enrollment_id).first()
    if not enr or enr.profile_id != profile.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to another student's course record.")

    db.delete(course)
    db.flush()
    tp = db.query(TransferProfile).filter(TransferProfile.profile_id == profile.id).first()
    if tp:
        rem_courses = (
            db.query(Course)
            .join(EnrollmentRecord, EnrollmentRecord.id == Course.enrollment_id)
            .filter(EnrollmentRecord.profile_id == profile.id)
            .count()
        )
        if rem_courses == 0 and tp.coursework_entry_status in ("completed", "partially_entered"):
            tp.coursework_entry_status = "intentionally_deferred" if tp.import_coursework_later else "not_entered"
    _bump_section_and_version(profile, "coursework")
    sync_profile_completion_pct(db, profile, user=current_user)
    db.commit()
    return {"deleted": True, "course_id": str(course_id)}


# ============================================================================
# EXTRACURRICULAR ACTIVITIES & EXPERIENCE CRUD + REORDERING
# ============================================================================

@router.get("/profile/activities", response_model=List[ExtracurricularActivitySchema], tags=["Profile"])
def list_extracurricular_activities(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_owned_profile(db, current_user)
    return profile.extracurriculars


@router.post("/profile/activities", response_model=ExtracurricularActivitySchema, status_code=status.HTTP_201_CREATED, tags=["Profile"])
def add_extracurricular_activity(
    activity_in: ExtracurricularActivitySchema,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_owned_profile(db, current_user)
    next_order = (
        activity_in.display_order
        if activity_in.display_order > 0
        else len(profile.extracurriculars or [])
    )
    act = ExtracurricularActivity(
        profile_id=profile.id,
        category=activity_in.category,
        activity_name=activity_in.activity_name.strip()[:300],
        organization=(activity_in.organization or "").strip()[:300] or None,
        role_title=(activity_in.role_title or "").strip()[:200] or None,
        description=(activity_in.description or "").strip() or None,
        start_date=activity_in.start_date,
        end_date=activity_in.end_date,
        is_current=bool(activity_in.is_current),
        hours_per_week=activity_in.hours_per_week,
        weeks_per_year=activity_in.weeks_per_year,
        achievements=(activity_in.achievements or "").strip() or None,
        leadership_responsibilities=(activity_in.leadership_responsibilities or "").strip() or None,
        display_order=next_order,
    )
    db.add(act)
    db.flush()
    profile.activities_status = "has_activities"
    _bump_section_and_version(profile, "activities")
    sync_profile_completion_pct(db, profile, user=current_user)
    db.commit()
    db.refresh(act)
    return act


@router.put("/profile/activities/reorder", response_model=List[ExtracurricularActivitySchema], tags=["Profile"])
def reorder_extracurricular_activities(
    payload: ActivityReorderRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_owned_profile(db, current_user)
    owned = {
        a.id: a
        for a in db.query(ExtracurricularActivity)
        .filter(ExtracurricularActivity.profile_id == profile.id)
        .all()
    }
    for idx, aid in enumerate(payload.ordered_ids):
        if aid not in owned:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot reorder activity that does not belong to your profile.",
            )
        owned[aid].display_order = idx

    _bump_section_and_version(profile, "activities")
    db.commit()
    db.refresh(profile)
    return profile.extracurriculars


@router.patch("/profile/activities/{activity_id}", response_model=ExtracurricularActivitySchema, tags=["Profile"])
def update_extracurricular_activity(
    activity_id: UUID,
    payload: ExtracurricularActivityUpdateSchema,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_owned_profile(db, current_user)
    act = db.query(ExtracurricularActivity).filter(ExtracurricularActivity.id == activity_id).first()
    if not act:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Activity not found.")
    if act.profile_id != profile.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to another student's activity.")

    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(act, k, v)
    _bump_section_and_version(profile, "activities")
    sync_profile_completion_pct(db, profile, user=current_user)
    db.commit()
    db.refresh(act)
    return act


@router.delete("/profile/activities/{activity_id}", tags=["Profile"])
def delete_extracurricular_activity(
    activity_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_owned_profile(db, current_user)
    act = db.query(ExtracurricularActivity).filter(ExtracurricularActivity.id == activity_id).first()
    if not act:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Activity not found.")
    if act.profile_id != profile.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to another student's activity.")

    db.delete(act)
    db.flush()
    rem_acts = db.query(ExtracurricularActivity).filter(ExtracurricularActivity.profile_id == profile.id).count()
    if rem_acts == 0 and profile.activities_status == "has_activities":
        profile.activities_status = "not_specified"
    _bump_section_and_version(profile, "activities")
    sync_profile_completion_pct(db, profile, user=current_user)
    db.commit()
    return {"deleted": True, "activity_id": str(activity_id)}


# ============================================================================
# STANDARDIZED & LANGUAGE TESTING CRUD (OPTIONAL)
# ============================================================================

@router.post("/profile/tests", response_model=StandardizedTestSchema, status_code=status.HTTP_201_CREATED, tags=["Profile"])
def add_standardized_test(
    test_in: StandardizedTestSchema,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_owned_profile(db, current_user)
    t = StandardizedTest(
        profile_id=profile.id,
        test_type=test_in.test_type.strip()[:50],
        test_name=(test_in.test_name or "").strip()[:200] or None,
        test_date=test_in.test_date,
        planned_test_date=test_in.planned_test_date,
        is_planned=bool(test_in.is_planned),
        total_score=(test_in.total_score or "").strip()[:40] or None,
        section_scores=test_in.section_scores,
        score_reporting_status=test_in.score_reporting_status,
    )
    db.add(t)
    profile.testing_status = "planned" if t.is_planned else "has_scores"
    _bump_section_and_version(profile, "testing")
    sync_profile_completion_pct(db, profile, user=current_user)
    db.commit()
    db.refresh(t)
    return t


@router.patch("/profile/tests/{test_id}", response_model=StandardizedTestSchema, tags=["Profile"])
def update_standardized_test(
    test_id: UUID,
    payload: StandardizedTestUpdateSchema,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_owned_profile(db, current_user)
    t = db.query(StandardizedTest).filter(StandardizedTest.id == test_id).first()
    if not t:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test record not found.")
    if t.profile_id != profile.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to another student's test record.")

    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(t, k, v)
    _bump_section_and_version(profile, "testing")
    db.commit()
    db.refresh(t)
    return t


@router.delete("/profile/tests/{test_id}", tags=["Profile"])
def delete_standardized_test(
    test_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_owned_profile(db, current_user)
    t = db.query(StandardizedTest).filter(StandardizedTest.id == test_id).first()
    if not t:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test record not found.")
    if t.profile_id != profile.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to another student's test record.")

    db.delete(t)
    _bump_section_and_version(profile, "testing")
    db.commit()
    return {"deleted": True, "test_id": str(test_id)}


# ============================================================================
# AWARDS & ACHIEVEMENTS CRUD (OPTIONAL)
# ============================================================================

@router.get("/profile/awards", response_model=List[StudentAwardSchema], tags=["Profile"])
def list_student_awards(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_owned_profile(db, current_user)
    return profile.awards


@router.post("/profile/awards", response_model=StudentAwardSchema, status_code=status.HTTP_201_CREATED, tags=["Profile"])
def add_student_award(
    award_in: StudentAwardSchema,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_owned_profile(db, current_user)
    next_order = (
        award_in.display_order
        if award_in.display_order > 0
        else len(profile.awards or [])
    )
    aw = StudentAward(
        profile_id=profile.id,
        award_name=award_in.award_name.strip()[:300],
        issuing_organization=(award_in.issuing_organization or "").strip()[:300] or None,
        date_received=award_in.date_received,
        description=(award_in.description or "").strip() or None,
        recognition_level=(award_in.recognition_level or "school").strip()[:40],
        supporting_document_reference=(award_in.supporting_document_reference or "").strip()[:300] or None,
        display_order=next_order,
    )
    db.add(aw)
    _bump_section_and_version(profile, "awards")
    db.commit()
    db.refresh(aw)
    return aw


@router.patch("/profile/awards/{award_id}", response_model=StudentAwardSchema, tags=["Profile"])
def update_student_award(
    award_id: UUID,
    payload: StudentAwardUpdateSchema,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_owned_profile(db, current_user)
    aw = db.query(StudentAward).filter(StudentAward.id == award_id).first()
    if not aw:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Award record not found.")
    if aw.profile_id != profile.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to another student's award record.")

    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(aw, k, v)
    _bump_section_and_version(profile, "awards")
    db.commit()
    db.refresh(aw)
    return aw


@router.delete("/profile/awards/{award_id}", tags=["Profile"])
def delete_student_award(
    award_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_owned_profile(db, current_user)
    aw = db.query(StudentAward).filter(StudentAward.id == award_id).first()
    if not aw:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Award record not found.")
    if aw.profile_id != profile.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to another student's award record.")

    db.delete(aw)
    _bump_section_and_version(profile, "awards")
    db.commit()
    return {"deleted": True, "award_id": str(award_id)}
