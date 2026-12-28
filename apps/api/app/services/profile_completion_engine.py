"""
Pathway-Specific Student Profile Completion & Controlled Application Snapshot Engine.

Guarantees:
1. Calculates completion strictly from persisted, validated profile records in PostgreSQL —
   never from page visits or step navigation.
2. Evaluates First-Year and Transfer pathways independently with pathway-specific sections,
   required fields, optional fields, validation errors, section completion percentages,
   server-side section timestamps, and actionable next-step recommendations.
3. Optional sections (Standardized Testing, Awards, Additional Information) NEVER block
   completing onboarding or reaching 100% profile completion.
4. Preserves original international grading scales (4.0, 5.0, 10-point, 20-point, percentage,
   letter grades, institution-defined) and credit systems without silent conversions.
5. Builds controlled, JSON-serializable application snapshots so editing a student's master
   profile never silently rewrites previously submitted applications.
"""

from datetime import date, datetime, timezone
import re
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.models.application import Application
from app.models.course import Course
from app.models.enrollment import EnrollmentRecord
from app.models.profile import FirstYearProfile, StudentAward, StudentProfile, TransferProfile
from app.models.user import User
from app.schemas.profile import (
    MissingRequiredFieldItem,
    ProfileCompletionReportSchema,
    ProfileSectionCompletionSchema,
)

VALID_GRADING_SCALE_TYPES = (
    "scale_4",
    "scale_5",
    "scale_10",
    "scale_20",
    "percentage",
    "letter",
    "other",
)

NUMERIC_SCALE_MAXIMA: Dict[str, float] = {
    "scale_4": 5.0,  # allows weighted 4.0 GPAs up to 5.0
    "scale_5": 5.0,
    "scale_10": 10.0,
    "scale_20": 20.0,
    "percentage": 100.0,
}

SUBMITTED_LOCK_STATUSES = {
    "submitted",
    "submitting",
    "submitted_through_uniglobe",
    "submission_confirmed",
    "student_reported_submitted",
    "submitted_externally_self_reported",
    "under_review",
    "accepted",
    "rejected",
}

_EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]{2,}$")


def validate_date_of_birth(dob: Optional[date]) -> Tuple[bool, Optional[str]]:
    if dob is None:
        return False, "Date of birth is required."
    today = datetime.now(timezone.utc).date()
    if dob >= today:
        return False, "Date of birth must be in the past."
    age_years = (today - dob).days / 365.25
    if age_years < 11 or dob.year < 1925:
        return False, "Please enter a valid date of birth."
    return True, None


def validate_grade_on_original_scale(
    grading_scale_type: Optional[str],
    reported_value: Optional[str],
    numeric_value: Optional[float],
) -> Tuple[bool, Optional[str]]:
    scale = (grading_scale_type or "").strip().lower()
    if not scale:
        return False, "Grading scale is required."
    if scale not in VALID_GRADING_SCALE_TYPES:
        return False, f"Unsupported grading scale '{scale}'."

    raw_str = (reported_value or "").strip()
    if not raw_str and numeric_value is None:
        return False, "GPA or academic average on your original grading scale is required."

    if scale in NUMERIC_SCALE_MAXIMA:
        candidate = numeric_value
        if candidate is None and raw_str:
            # Allow formats like "16.5" or "16.5/20" or "88%"
            cleaned = raw_str.split("/")[0].replace("%", "").strip()
            try:
                candidate = float(cleaned)
            except ValueError:
                return False, f"Reported result '{raw_str}' must be numeric for {scale}."
        if candidate is not None:
            max_allowed = NUMERIC_SCALE_MAXIMA[scale]
            if candidate < 0 or candidate > max_allowed:
                return (
                    False,
                    f"Reported grade ({candidate}) must be between 0 and {max_allowed:g} for {scale}.",
                )
    return True, None


def _is_iso2(code: Optional[str]) -> bool:
    if not code:
        return False
    clean = code.strip().upper()
    return len(clean) == 2 and clean.isalpha()


def _section_pct(completed_req: int, total_req: int) -> int:
    if total_req <= 0:
        return 100
    return int(round((completed_req / total_req) * 100))


def evaluate_profile_completion(
    db: Session,
    profile: StudentProfile,
    user: Optional[User] = None,
) -> ProfileCompletionReportSchema:
    owner = user or profile.user
    pathway = (
        (owner.applicant_type if owner and owner.applicant_type in ("first_year", "transfer") else None)
        or (profile.applicant_type if profile.applicant_type in ("first_year", "transfer") else None)
        or "first_year"
    )
    ts_map = profile.section_timestamps if isinstance(profile.section_timestamps, dict) else {}
    default_ts = profile.updated_at.isoformat() if profile.updated_at else None

    sections: List[ProfileSectionCompletionSchema] = []
    missing_items: List[MissingRequiredFieldItem] = []

    def add_missing(sec_key: str, step_num: int, field_name: str, msg_key: str, msg_default: str):
        missing_items.append(
            MissingRequiredFieldItem(
                section_key=sec_key,
                step_number=step_num,
                field=field_name,
                message_key=msg_key,
                message_default=msg_default,
            )
        )

    # ------------------------------------------------------------------------
    # STEP 1 (Shared Infrastructure) — PERSONAL INFORMATION
    # ------------------------------------------------------------------------
    p_req = [
        "first_name",
        "last_name",
        "date_of_birth",
        "email",
        "country_code",
        "country_of_residence",
        "city",
    ]
    p_opt = ["middle_name", "preferred_first_name", "phone_number", "preferred_language"]
    p_done: List[str] = []
    p_miss: List[str] = []
    p_errs: List[str] = []

    if (profile.first_name or "").strip():
        p_done.append("first_name")
    else:
        p_miss.append("first_name")
        add_missing("personal_info", 1, "first_name", "onb.err.first_name_req", "Legal first name is required.")

    if (profile.last_name or "").strip():
        p_done.append("last_name")
    else:
        p_miss.append("last_name")
        add_missing("personal_info", 1, "last_name", "onb.err.last_name_req", "Legal last name is required.")

    dob_ok, dob_err = validate_date_of_birth(profile.date_of_birth)
    if dob_ok:
        p_done.append("date_of_birth")
    else:
        p_miss.append("date_of_birth")
        if profile.date_of_birth is not None and dob_err:
            p_errs.append(dob_err)
        add_missing(
            "personal_info",
            1,
            "date_of_birth",
            "onb.err.dob_req",
            dob_err or "Valid date of birth is required.",
        )

    email_val = ((owner.email if owner else "") or "").strip()
    if email_val and _EMAIL_RE.match(email_val):
        p_done.append("email")
    else:
        p_miss.append("email")
        add_missing("personal_info", 1, "email", "onb.err.email_req", "Valid email address is required.")

    if _is_iso2(profile.country_code):
        p_done.append("country_code")
    else:
        p_miss.append("country_code")
        add_missing("personal_info", 1, "country_code", "onb.err.citizenship_req", "Country of citizenship is required.")

    if _is_iso2(profile.country_of_residence):
        p_done.append("country_of_residence")
    else:
        p_miss.append("country_of_residence")
        add_missing("personal_info", 1, "country_of_residence", "onb.err.residence_req", "Country of residence is required.")

    if (profile.city or "").strip():
        p_done.append("city")
    else:
        p_miss.append("city")
        add_missing("personal_info", 1, "city", "onb.err.city_req", "Current city is required.")

    p_opt_done = [
        f
        for f, val in (
            ("middle_name", profile.middle_name),
            ("preferred_first_name", profile.preferred_first_name),
            ("phone_number", profile.phone_number),
            ("preferred_language", owner.preferred_language if owner else None),
        )
        if val and str(val).strip()
    ]

    sections.append(
        ProfileSectionCompletionSchema(
            section_key="personal_info",
            title_key="onb.sec.personal_info",
            title_default="Personal Information",
            step_number=1,
            status="complete" if len(p_miss) == 0 else "incomplete",
            is_mandatory_for_onboarding=True,
            completion_percentage=_section_pct(len(p_done), len(p_req)),
            required_fields=p_req,
            completed_required_fields=p_done,
            missing_required_fields=p_miss,
            optional_fields=p_opt,
            completed_optional_fields=p_opt_done,
            validation_errors=p_errs,
            last_updated_at=ts_map.get("personal_info") or default_ts,
        )
    )

    tests = list(profile.standardized_tests or [])
    activities = list(profile.extracurriculars or [])
    awards = list(profile.awards or [])
    add_info = profile.additional_information if isinstance(profile.additional_information, dict) else {}

    if pathway == "first_year":
        fy = profile.first_year_profile or (
            db.query(FirstYearProfile).filter(FirstYearProfile.profile_id == profile.id).first()
        )
        sec_enrs = [
            e for e in (profile.enrollments or []) if e.enrollment_type in ("secondary", "high_school")
        ]

        # STEP 2 (First-Year) — EDUCATIONAL BACKGROUND
        e_req = [
            "secondary_school_name",
            "secondary_school_country",
            "graduation_status",
            "graduation_date",
            "high_school_curriculum",
            "grading_scale_type",
            "reported_grade_value",
        ]
        e_opt = [
            "secondary_school_city",
            "examination_system",
            "class_rank",
            "transcript_availability",
        ]
        e_done: List[str] = []
        e_miss: List[str] = []
        e_errs: List[str] = []

        school_name = (
            (fy.secondary_school_name if fy else None)
            or (sec_enrs[0].institution_name_manual if sec_enrs else None)
            or ""
        ).strip()
        if school_name:
            e_done.append("secondary_school_name")
        else:
            e_miss.append("secondary_school_name")
            add_missing("education", 2, "secondary_school_name", "onb.err.school_name_req", "High school / secondary school name is required.")

        school_cc = (
            (fy.secondary_school_country if fy else None)
            or (sec_enrs[0].institution_country if sec_enrs else None)
            or ""
        ).strip()
        if _is_iso2(school_cc):
            e_done.append("secondary_school_country")
        else:
            e_miss.append("secondary_school_country")
            add_missing("education", 2, "secondary_school_country", "onb.err.school_country_req", "High school country is required.")

        grad_status = ((fy.graduation_status if fy else None) or "").strip()
        if grad_status:
            e_done.append("graduation_status")
        else:
            e_miss.append("graduation_status")
            add_missing("education", 2, "graduation_status", "onb.err.grad_status_req", "Graduation status is required.")

        has_grad_date = bool(
            (fy and (fy.graduation_date or fy.actual_graduation_date))
            or (sec_enrs and (sec_enrs[0].expected_graduation or sec_enrs[0].end_date))
        )
        if has_grad_date:
            e_done.append("graduation_date")
        else:
            e_miss.append("graduation_date")
            add_missing("education", 2, "graduation_date", "onb.err.grad_date_req", "Expected or actual graduation date is required.")

        curriculum = (
            (fy.high_school_curriculum if fy else None)
            or (fy.examination_system if fy else None)
            or (sec_enrs[0].degree_type if sec_enrs else None)
            or ""
        ).strip()
        if curriculum:
            e_done.append("high_school_curriculum")
        else:
            e_miss.append("high_school_curriculum")
            add_missing("education", 2, "high_school_curriculum", "onb.err.curriculum_req", "Education system or curriculum is required.")

        scale_type = ((fy.grading_scale_type if fy else None) or "").strip()
        num_gpa = (
            float(fy.secondary_gpa)
            if (fy and fy.secondary_gpa is not None)
            else (float(sec_enrs[0].cumulative_gpa) if (sec_enrs and sec_enrs[0].cumulative_gpa is not None) else None)
        )
        rep_grade = ((fy.reported_grade_value if fy else None) or "").strip()
        if not scale_type and num_gpa is not None:
            raw_sc = float(fy.secondary_gpa_scale) if (fy and fy.secondary_gpa_scale) else 20.0
            scale_type = "scale_4" if raw_sc <= 4.0 else ("scale_20" if raw_sc == 20.0 else "percentage" if raw_sc == 100.0 else "other")

        if scale_type:
            e_done.append("grading_scale_type")
        else:
            e_miss.append("grading_scale_type")
            add_missing("education", 2, "grading_scale_type", "onb.err.scale_req", "Grading scale is required.")

        grade_ok, grade_err = validate_grade_on_original_scale(scale_type, rep_grade, num_gpa)
        if grade_ok:
            e_done.append("reported_grade_value")
        else:
            e_miss.append("reported_grade_value")
            if (rep_grade or num_gpa is not None) and grade_err:
                e_errs.append(grade_err)
            add_missing(
                "education",
                2,
                "reported_grade_value",
                "onb.err.grade_req",
                grade_err or "GPA or academic average on your original grading scale is required.",
            )

        e_opt_done = [
            f
            for f, ok in (
                ("secondary_school_city", bool(fy and fy.secondary_school_city)),
                ("examination_system", bool(fy and fy.examination_system)),
                ("class_rank", bool(fy and fy.class_rank is not None)),
                ("transcript_availability", bool(fy and fy.transcript_availability)),
            )
            if ok
        ]

        sections.append(
            ProfileSectionCompletionSchema(
                section_key="education",
                title_key="onb.sec.fy_education",
                title_default="Educational Background",
                step_number=2,
                status="complete" if len(e_miss) == 0 else "incomplete",
                is_mandatory_for_onboarding=True,
                completion_percentage=_section_pct(len(e_done), len(e_req)),
                required_fields=e_req,
                completed_required_fields=e_done,
                missing_required_fields=e_miss,
                optional_fields=e_opt,
                completed_optional_fields=e_opt_done,
                validation_errors=e_errs,
                last_updated_at=ts_map.get("education") or default_ts,
            )
        )

        # STEP 3 (First-Year) — ACADEMIC INTERESTS
        a_req = [
            "intended_major_or_undecided",
            "intended_degree_level",
            "intended_enrollment_year",
            "intended_enrollment_term",
            "preferred_countries",
        ]
        a_opt = ["secondary_interests", "preferred_universities", "preferred_instruction_language"]
        a_done: List[str] = []
        a_miss: List[str] = []

        if bool(profile.is_major_undecided) or bool((profile.intended_major or "").strip()):
            a_done.append("intended_major_or_undecided")
        else:
            a_miss.append("intended_major_or_undecided")
            add_missing("academic_interests", 3, "intended_major", "onb.err.major_req", "Select an intended major or mark Undecided.")

        if (profile.intended_degree_level or "").strip():
            a_done.append("intended_degree_level")
        else:
            a_miss.append("intended_degree_level")
            add_missing("academic_interests", 3, "intended_degree_level", "onb.err.degree_req", "Intended degree level is required.")

        if profile.intended_enrollment_year and profile.intended_enrollment_year >= 2025:
            a_done.append("intended_enrollment_year")
        else:
            a_miss.append("intended_enrollment_year")
            add_missing("academic_interests", 3, "intended_enrollment_year", "onb.err.entry_year_req", "Intended entry year is required.")

        if (profile.intended_enrollment_term or "").strip():
            a_done.append("intended_enrollment_term")
        else:
            a_miss.append("intended_enrollment_term")
            add_missing("academic_interests", 3, "intended_enrollment_term", "onb.err.entry_term_req", "Intended entry term is required.")

        pref_countries = profile.preferred_countries if isinstance(profile.preferred_countries, list) else []
        if len(pref_countries) > 0:
            a_done.append("preferred_countries")
        else:
            a_miss.append("preferred_countries")
            add_missing("academic_interests", 3, "preferred_countries", "onb.err.pref_countries_req", "Select at least one preferred destination country.")

        a_opt_done = [
            f
            for f, ok in (
                ("secondary_interests", bool(profile.secondary_interests)),
                ("preferred_universities", bool(profile.preferred_universities)),
                ("preferred_instruction_language", bool(profile.preferred_instruction_language)),
            )
            if ok
        ]

        sections.append(
            ProfileSectionCompletionSchema(
                section_key="academic_interests",
                title_key="onb.sec.academic_interests",
                title_default="Academic Interests",
                step_number=3,
                status="complete" if len(a_miss) == 0 else "incomplete",
                is_mandatory_for_onboarding=True,
                completion_percentage=_section_pct(len(a_done), len(a_req)),
                required_fields=a_req,
                completed_required_fields=a_done,
                missing_required_fields=a_miss,
                optional_fields=a_opt,
                completed_optional_fields=a_opt_done,
                validation_errors=[],
                last_updated_at=ts_map.get("academic_interests") or default_ts,
            )
        )

        # STEP 4 (First-Year) — STANDARDIZED TESTING (Strictly Optional)
        has_test_choice = len(tests) > 0 or (profile.testing_status or "not_specified") != "not_specified"
        sections.append(
            ProfileSectionCompletionSchema(
                section_key="testing",
                title_key="onb.sec.testing",
                title_default="Standardized Testing",
                step_number=4,
                status="complete" if len(tests) > 0 else "optional",
                is_mandatory_for_onboarding=False,
                completion_percentage=100 if has_test_choice else 0,
                required_fields=[],
                completed_required_fields=[],
                missing_required_fields=[],
                optional_fields=["standardized_tests", "testing_status"],
                completed_optional_fields=(
                    (["standardized_tests"] if len(tests) > 0 else [])
                    + (["testing_status"] if (profile.testing_status or "not_specified") != "not_specified" else [])
                ),
                validation_errors=[],
                last_updated_at=ts_map.get("testing"),
            )
        )

        # STEP 5 (First-Year) — EXTRACURRICULAR ACTIVITIES (Tracked enrichment; optional for onboarding gate)
        sections.append(
            ProfileSectionCompletionSchema(
                section_key="activities",
                title_key="onb.sec.activities",
                title_default="Extracurricular Activities",
                step_number=5,
                status="complete" if len(activities) > 0 else "incomplete",
                is_mandatory_for_onboarding=False,
                completion_percentage=100 if len(activities) > 0 else 0,
                required_fields=[],
                completed_required_fields=[],
                missing_required_fields=[],
                optional_fields=["extracurricular_activities"],
                completed_optional_fields=["extracurricular_activities"] if len(activities) > 0 else [],
                validation_errors=[],
                last_updated_at=ts_map.get("activities"),
            )
        )

        # STEP 6 (First-Year) — AWARDS AND ACHIEVEMENTS (Optional)
        sections.append(
            ProfileSectionCompletionSchema(
                section_key="awards",
                title_key="onb.sec.awards",
                title_default="Awards & Achievements",
                step_number=6,
                status="complete" if len(awards) > 0 else "optional",
                is_mandatory_for_onboarding=False,
                completion_percentage=100 if len(awards) > 0 else 0,
                required_fields=[],
                completed_required_fields=[],
                missing_required_fields=[],
                optional_fields=["awards"],
                completed_optional_fields=["awards"] if len(awards) > 0 else [],
                validation_errors=[],
                last_updated_at=ts_map.get("awards"),
            )
        )

        # STEP 7 (First-Year) — ADDITIONAL INFORMATION (Optional)
        has_add_info = any(bool(str(v).strip()) for v in add_info.values() if v is not None) or bool(
            (profile.personal_background or "").strip()
        )
        sections.append(
            ProfileSectionCompletionSchema(
                section_key="additional_info",
                title_key="onb.sec.additional_info",
                title_default="Additional Information",
                step_number=7,
                status="complete" if has_add_info else "optional",
                is_mandatory_for_onboarding=False,
                completion_percentage=100 if has_add_info else 0,
                required_fields=[],
                completed_required_fields=[],
                missing_required_fields=[],
                optional_fields=["personal_circumstances", "educational_interruptions", "academic_context"],
                completed_optional_fields=["additional_context"] if has_add_info else [],
                validation_errors=[],
                last_updated_at=ts_map.get("additional_info"),
            )
        )

        # Overall First-Year percentage:
        # Mandatory core (personal_info 30% + education 35% + academic_interests 25% = 90%) + activities (10%).
        # Optional sections (testing, awards, additional_info) NEVER prevent reaching 100%!
        sec_by_key = {s.section_key: s for s in sections}
        overall_pct = int(
            round(
                0.30 * sec_by_key["personal_info"].completion_percentage
                + 0.35 * sec_by_key["education"].completion_percentage
                + 0.25 * sec_by_key["academic_interests"].completion_percentage
                + 0.10 * sec_by_key["activities"].completion_percentage
            )
        )
        can_complete = len(missing_items) == 0

        if missing_items:
            first_m = missing_items[0]
            next_key = f"onb.next.complete_{first_m.section_key}"
            next_default = f"Your next step: Complete required fields in {sec_by_key[first_m.section_key].title_default}."
            next_step = first_m.step_number
        elif len(activities) == 0:
            next_key = "onb.next.fy_add_activities"
            next_default = "Your next step: Add your extracurricular activities to strengthen your application profile."
            next_step = 5
        elif profile.onboarding_status != "completed":
            next_key = "onb.next.fy_review_complete"
            next_default = "Your next step: Review and complete your First-Year Student Profile."
            next_step = 8
        else:
            next_key = "onb.next.fy_explore_universities"
            next_default = "Your First-Year Student Profile is complete and ready to reuse across university applications."
            next_step = 8

    else:
        # ====================================================================
        # TRANSFER PATHWAY (Steps 1–8 + Step 9 Review & Complete)
        # ====================================================================
        tp = profile.transfer_profile or (
            db.query(TransferProfile).filter(TransferProfile.profile_id == profile.id).first()
        )
        col_enrs = [
            e
            for e in (profile.enrollments or [])
            if e.enrollment_type in ("community_college", "undergraduate", "technical_college", "university")
        ]
        all_courses: List[Course] = []
        for enr in col_enrs:
            all_courses.extend(enr.courses or [])

        # STEP 2 (Transfer) — CURRENT AND PREVIOUS INSTITUTIONS
        i_req = ["institution_records", "institution_country", "enrollment_status"]
        i_opt = ["attendance_dates", "degree_pursued", "field_of_study", "catalog_match"]
        i_done: List[str] = []
        i_miss: List[str] = []

        has_inst_record = len(col_enrs) > 0 or bool(tp and (tp.current_institution_name or "").strip())
        if has_inst_record:
            i_done.append("institution_records")
        else:
            i_miss.append("institution_records")
            add_missing("institutions", 2, "institution_records", "onb.err.tr_inst_req", "Add at least one current or previous college/university.")

        has_inst_cc = (
            any(_is_iso2(e.institution_country) for e in col_enrs)
            or bool(tp and _is_iso2(tp.current_institution_country))
        )
        if has_inst_cc:
            i_done.append("institution_country")
        else:
            i_miss.append("institution_country")
            add_missing("institutions", 2, "institution_country", "onb.err.tr_inst_country_req", "Institution country is required.")

        has_inst_status = (
            any(bool((e.enrollment_status or "").strip()) for e in col_enrs)
            or bool(has_inst_record)
        )
        if has_inst_status and has_inst_record:
            i_done.append("enrollment_status")
        else:
            i_miss.append("enrollment_status")

        i_opt_done = [
            f
            for f, ok in (
                ("attendance_dates", any(e.start_date is not None for e in col_enrs)),
                ("degree_pursued", any(bool(e.degree_type) for e in col_enrs)),
                ("field_of_study", any(bool(e.major) for e in col_enrs)),
                ("catalog_match", any(e.institution_id is not None for e in col_enrs)),
            )
            if ok
        ]

        sections.append(
            ProfileSectionCompletionSchema(
                section_key="institutions",
                title_key="onb.sec.tr_institutions",
                title_default="Current & Previous Institutions",
                step_number=2,
                status="complete" if len(i_miss) == 0 else "incomplete",
                is_mandatory_for_onboarding=True,
                completion_percentage=_section_pct(len(i_done), len(i_req)),
                required_fields=i_req,
                completed_required_fields=i_done,
                missing_required_fields=i_miss,
                optional_fields=i_opt,
                completed_optional_fields=i_opt_done,
                validation_errors=[],
                last_updated_at=ts_map.get("institutions") or default_ts,
            )
        )

        # STEP 3 (Transfer) — ACADEMIC PERFORMANCE
        ap_req = ["grading_scale_type", "reported_gpa_value", "earned_credits", "credit_system", "academic_standing"]
        ap_opt = [
            "credits_in_progress",
            "credits_attempted",
            "academic_honors",
            "expected_graduation_date",
            "most_recent_term",
        ]
        ap_done: List[str] = []
        ap_miss: List[str] = []
        ap_errs: List[str] = []

        tr_scale = ((tp.grading_scale_type if tp else None) or "").strip()
        tr_num_gpa = (
            float(tp.cumulative_college_gpa)
            if (tp and tp.cumulative_college_gpa is not None)
            else (float(col_enrs[0].cumulative_gpa) if (col_enrs and col_enrs[0].cumulative_gpa is not None) else None)
        )
        tr_rep_gpa = ((tp.reported_gpa_value if tp else None) or "").strip()
        if not tr_scale and tr_num_gpa is not None:
            raw_sc = float(tp.gpa_scale) if (tp and tp.gpa_scale) else 4.0
            tr_scale = "scale_4" if raw_sc <= 4.0 else ("scale_20" if raw_sc == 20.0 else "percentage" if raw_sc == 100.0 else "other")

        if tr_scale:
            ap_done.append("grading_scale_type")
        else:
            ap_miss.append("grading_scale_type")
            add_missing("academic_performance", 3, "grading_scale_type", "onb.err.scale_req", "Original grading scale is required.")

        tr_gpa_ok, tr_gpa_err = validate_grade_on_original_scale(tr_scale, tr_rep_gpa, tr_num_gpa)
        if tr_gpa_ok:
            ap_done.append("reported_gpa_value")
        else:
            ap_miss.append("reported_gpa_value")
            if (tr_rep_gpa or tr_num_gpa is not None) and tr_gpa_err:
                ap_errs.append(tr_gpa_err)
            add_missing(
                "academic_performance",
                3,
                "reported_gpa_value",
                "onb.err.tr_gpa_req",
                tr_gpa_err or "Current college GPA or average on your original grading scale is required.",
            )

        has_credits = bool(
            (tp and tp.earned_credits is not None and (tr_gpa_ok or ts_map.get("academic_performance")))
            or any(e.total_credits_earned is not None for e in col_enrs)
        )
        if has_credits:
            ap_done.append("earned_credits")
        else:
            ap_miss.append("earned_credits")
            add_missing("academic_performance", 3, "earned_credits", "onb.err.tr_credits_req", "Total completed credits are required.")

        if tp and (tp.credit_system or "").strip():
            ap_done.append("credit_system")
        else:
            ap_miss.append("credit_system")
            add_missing("academic_performance", 3, "credit_system", "onb.err.tr_credit_sys_req", "Credit system is required.")

        if tp and (tp.academic_standing or "").strip():
            ap_done.append("academic_standing")
        else:
            ap_miss.append("academic_standing")
            add_missing("academic_performance", 3, "academic_standing", "onb.err.tr_standing_req", "Academic standing is required.")

        ap_opt_done = [
            f
            for f, ok in (
                ("credits_in_progress", bool(tp and tp.credits_in_progress is not None)),
                ("credits_attempted", bool(tp and tp.credits_attempted is not None)),
                ("academic_honors", bool(tp and tp.academic_honors)),
                ("expected_graduation_date", bool(tp and tp.expected_graduation_date)),
                ("most_recent_term", bool(tp and tp.most_recent_term)),
            )
            if ok
        ]

        sections.append(
            ProfileSectionCompletionSchema(
                section_key="academic_performance",
                title_key="onb.sec.tr_performance",
                title_default="Academic Performance",
                step_number=3,
                status="complete" if len(ap_miss) == 0 else "incomplete",
                is_mandatory_for_onboarding=True,
                completion_percentage=_section_pct(len(ap_done), len(ap_req)),
                required_fields=ap_req,
                completed_required_fields=ap_done,
                missing_required_fields=ap_miss,
                optional_fields=ap_opt,
                completed_optional_fields=ap_opt_done,
                validation_errors=ap_errs,
                last_updated_at=ts_map.get("academic_performance") or default_ts,
            )
        )

        # STEP 4 (Transfer) — COURSEWORK AND CREDIT HISTORY
        import_later = bool(tp and tp.import_coursework_later)
        has_courses = len(all_courses) > 0
        cw_miss: List[str] = []
        if not has_courses and not import_later:
            cw_miss.append("courses_or_import_later")
            add_missing(
                "coursework",
                4,
                "courses",
                "onb.err.tr_courses_req",
                "Add at least one completed/in-progress course or select 'Import coursework later'.",
            )

        sections.append(
            ProfileSectionCompletionSchema(
                section_key="coursework",
                title_key="onb.sec.tr_coursework",
                title_default="Coursework & Credit History",
                step_number=4,
                status="complete" if has_courses else "incomplete",
                is_mandatory_for_onboarding=not import_later,
                completion_percentage=100 if has_courses else 0,
                required_fields=["courses"],
                completed_required_fields=["courses"] if has_courses else [],
                missing_required_fields=[] if has_courses else ["courses"],
                optional_fields=["syllabus_availability", "course_description"],
                completed_optional_fields=(
                    ["syllabus_availability"]
                    if any(c.syllabus_availability == "ready" or bool(c.description) for c in all_courses)
                    else []
                ),
                validation_errors=[],
                last_updated_at=ts_map.get("coursework"),
            )
        )

        # STEP 5 (Transfer) — INTENDED TRANSFER
        it_req = [
            "intended_major_or_undecided",
            "intended_degree_level",
            "intended_enrollment_year",
            "intended_enrollment_term",
            "preferred_countries",
        ]
        it_opt = ["preferred_universities", "desired_transferable_credits", "secondary_interests"]
        it_done: List[str] = []
        it_miss: List[str] = []

        tr_major = ((tp.intended_transfer_major if tp else None) or profile.intended_major or "").strip()
        if bool(profile.is_major_undecided) or bool(tr_major):
            it_done.append("intended_major_or_undecided")
        else:
            it_miss.append("intended_major_or_undecided")
            add_missing("intended_transfer", 5, "intended_major", "onb.err.major_req", "Intended transfer major (or Undecided) is required.")

        if (profile.intended_degree_level or "").strip():
            it_done.append("intended_degree_level")
        else:
            it_miss.append("intended_degree_level")
            add_missing("intended_transfer", 5, "intended_degree_level", "onb.err.degree_req", "Intended degree is required.")

        if profile.intended_enrollment_year and profile.intended_enrollment_year >= 2025:
            it_done.append("intended_enrollment_year")
        else:
            it_miss.append("intended_enrollment_year")
            add_missing("intended_transfer", 5, "intended_enrollment_year", "onb.err.entry_year_req", "Desired transfer entry year is required.")

        if (profile.intended_enrollment_term or "").strip():
            it_done.append("intended_enrollment_term")
        else:
            it_miss.append("intended_enrollment_term")
            add_missing("intended_transfer", 5, "intended_enrollment_term", "onb.err.entry_term_req", "Desired transfer entry term is required.")

        pref_countries = profile.preferred_countries if isinstance(profile.preferred_countries, list) else []
        if len(pref_countries) > 0:
            it_done.append("preferred_countries")
        else:
            it_miss.append("preferred_countries")
            add_missing("intended_transfer", 5, "preferred_countries", "onb.err.pref_countries_req", "Select at least one preferred destination country.")

        it_opt_done = [
            f
            for f, ok in (
                ("preferred_universities", bool(profile.preferred_universities)),
                ("desired_transferable_credits", bool(tp and tp.desired_transferable_credits is not None)),
                ("secondary_interests", bool(profile.secondary_interests)),
            )
            if ok
        ]

        sections.append(
            ProfileSectionCompletionSchema(
                section_key="intended_transfer",
                title_key="onb.sec.tr_intended",
                title_default="Intended Transfer",
                step_number=5,
                status="complete" if len(it_miss) == 0 else "incomplete",
                is_mandatory_for_onboarding=True,
                completion_percentage=_section_pct(len(it_done), len(it_req)),
                required_fields=it_req,
                completed_required_fields=it_done,
                missing_required_fields=it_miss,
                optional_fields=it_opt,
                completed_optional_fields=it_opt_done,
                validation_errors=[],
                last_updated_at=ts_map.get("intended_transfer") or default_ts,
            )
        )

        # STEP 6 (Transfer) — STANDARDIZED TESTING (Optional)
        has_test_choice = len(tests) > 0 or (profile.testing_status or "not_specified") != "not_specified"
        sections.append(
            ProfileSectionCompletionSchema(
                section_key="testing",
                title_key="onb.sec.testing",
                title_default="Standardized Testing",
                step_number=6,
                status="complete" if len(tests) > 0 else "optional",
                is_mandatory_for_onboarding=False,
                completion_percentage=100 if has_test_choice else 0,
                required_fields=[],
                completed_required_fields=[],
                missing_required_fields=[],
                optional_fields=["standardized_tests", "testing_status"],
                completed_optional_fields=["standardized_tests"] if len(tests) > 0 else [],
                validation_errors=[],
                last_updated_at=ts_map.get("testing"),
            )
        )

        # STEP 7 (Transfer) — EXTRACURRICULAR ACTIVITIES AND EXPERIENCE (Optional for Transfer)
        sections.append(
            ProfileSectionCompletionSchema(
                section_key="activities",
                title_key="onb.sec.tr_activities",
                title_default="Activities & Experience",
                step_number=7,
                status="complete" if len(activities) > 0 else "incomplete",
                is_mandatory_for_onboarding=False,
                completion_percentage=100 if len(activities) > 0 else 0,
                required_fields=[],
                completed_required_fields=[],
                missing_required_fields=[],
                optional_fields=["activities_and_experience"],
                completed_optional_fields=["activities_and_experience"] if len(activities) > 0 else [],
                validation_errors=[],
                last_updated_at=ts_map.get("activities"),
            )
        )

        # STEP 8 (Transfer) — AWARDS AND ACHIEVEMENTS (Optional)
        sections.append(
            ProfileSectionCompletionSchema(
                section_key="awards",
                title_key="onb.sec.awards",
                title_default="Awards & Achievements",
                step_number=8,
                status="complete" if len(awards) > 0 else "optional",
                is_mandatory_for_onboarding=False,
                completion_percentage=100 if len(awards) > 0 else 0,
                required_fields=[],
                completed_required_fields=[],
                missing_required_fields=[],
                optional_fields=["awards"],
                completed_optional_fields=["awards"] if len(awards) > 0 else [],
                validation_errors=[],
                last_updated_at=ts_map.get("awards"),
            )
        )

        # Overall Transfer percentage:
        # personal_info (20%) + institutions (25%) + academic_performance (25%) + coursework (15%) + intended_transfer (15%) = 100%.
        # Optional sections (testing, activities, awards) NEVER block 100%!
        sec_by_key = {s.section_key: s for s in sections}
        overall_pct = int(
            round(
                0.20 * sec_by_key["personal_info"].completion_percentage
                + 0.25 * sec_by_key["institutions"].completion_percentage
                + 0.25 * sec_by_key["academic_performance"].completion_percentage
                + 0.15 * sec_by_key["coursework"].completion_percentage
                + 0.15 * sec_by_key["intended_transfer"].completion_percentage
            )
        )
        can_complete = len(missing_items) == 0

        if missing_items:
            first_m = missing_items[0]
            next_key = f"onb.next.complete_{first_m.section_key}"
            next_default = f"Your next step: Complete required fields in {sec_by_key[first_m.section_key].title_default}."
            next_step = first_m.step_number
        elif not has_courses:
            next_key = "onb.next.tr_add_coursework"
            next_default = "Your next step: Add your completed coursework to prepare for credit evaluation."
            next_step = 4
        elif len(activities) == 0:
            next_key = "onb.next.tr_add_activities"
            next_default = "Your next step: Add employment, research, or leadership experience to strengthen your transfer application."
            next_step = 7
        elif profile.onboarding_status != "completed":
            next_key = "onb.next.tr_review_complete"
            next_default = "Your next step: Review and complete your Transfer Student Profile."
            next_step = 9
        else:
            next_key = "onb.next.tr_explore_universities"
            next_default = "Your Transfer Student Profile is complete and ready for credit evaluation and university applications."
            next_step = 9

    return ProfileCompletionReportSchema(
        pathway=pathway,
        overall_percentage=max(0, min(100, overall_pct)),
        onboarding_status=profile.onboarding_status or "not_started",
        onboarding_current_step=int(profile.onboarding_current_step or 1),
        onboarding_completed_at=profile.onboarding_completed_at,
        can_complete_onboarding=can_complete,
        mandatory_missing_count=len(missing_items),
        missing_required_fields=missing_items,
        sections=sections,
        recommended_next_action_key=next_key,
        recommended_next_action_default=next_default,
        recommended_next_step_number=next_step,
        profile_version=int(profile.profile_version or 1),
        last_saved_at=profile.updated_at,
    )


def sync_profile_completion_pct(
    db: Session,
    profile: StudentProfile,
    user: Optional[User] = None,
) -> ProfileCompletionReportSchema:
    report = evaluate_profile_completion(db, profile, user=user)
    profile.profile_completion_pct = report.overall_percentage
    if profile.onboarding_status == "completed" and not report.can_complete_onboarding:
        # Never claim completed onboarding if mandatory fields were subsequently deleted
        profile.onboarding_status = "in_progress"
    return report


def build_master_profile_snapshot(
    db: Session,
    profile: StudentProfile,
    user: Optional[User] = None,
) -> Dict[str, Any]:
    """
    Constructs a self-contained, JSON-serializable snapshot of the student's master profile
    suitable for controlled per-application approval and post-submission immutability.
    """
    owner = user or profile.user
    pathway = (
        (owner.applicant_type if owner and owner.applicant_type in ("first_year", "transfer") else None)
        or (profile.applicant_type if profile.applicant_type in ("first_year", "transfer") else None)
        or "first_year"
    )
    fy = profile.first_year_profile or (
        db.query(FirstYearProfile).filter(FirstYearProfile.profile_id == profile.id).first()
    )
    tp = profile.transfer_profile or (
        db.query(TransferProfile).filter(TransferProfile.profile_id == profile.id).first()
    )

    personal_info = {
        "first_name": profile.first_name or "",
        "middle_name": profile.middle_name or "",
        "last_name": profile.last_name or "",
        "preferred_first_name": profile.preferred_first_name or "",
        "date_of_birth": profile.date_of_birth.isoformat() if profile.date_of_birth else "",
        "email": owner.email if owner else "",
        "phone_number": profile.phone_number or "",
        "country_code": (profile.country_code or "").strip(),
        "country_of_residence": (profile.country_of_residence or "").strip(),
        "address_line_1": profile.address_line_1 or "",
        "city": profile.city or "",
        "state_province": profile.state_province or "",
        "postal_code": profile.postal_code or "",
        "preferred_language": owner.preferred_language if owner else "en-US",
    }

    academic_interests = {
        "intended_major": (
            (tp.intended_transfer_major if (pathway == "transfer" and tp and tp.intended_transfer_major) else None)
            or profile.intended_major
            or ""
        ),
        "is_major_undecided": bool(profile.is_major_undecided),
        "intended_degree_level": profile.intended_degree_level or "bachelors",
        "intended_enrollment_term": profile.intended_enrollment_term or "",
        "intended_enrollment_year": profile.intended_enrollment_year,
        "secondary_interests": list(profile.secondary_interests or []),
        "preferred_countries": list(profile.preferred_countries or []),
        "preferred_universities": list(profile.preferred_universities or []),
        "preferred_instruction_language": profile.preferred_instruction_language or "",
    }

    testing = {
        "testing_status": profile.testing_status or "not_specified",
        "standardized_tests": [
            {
                "id": str(t.id),
                "test_type": t.test_type,
                "test_name": t.test_name,
                "test_date": t.test_date.isoformat() if t.test_date else None,
                "planned_test_date": t.planned_test_date.isoformat() if t.planned_test_date else None,
                "is_planned": bool(t.is_planned),
                "total_score": t.total_score,
                "section_scores": t.section_scores or {},
                "score_reporting_status": t.score_reporting_status,
            }
            for t in (profile.standardized_tests or [])
        ],
    }

    activities = [
        {
            "id": str(a.id),
            "category": a.category,
            "activity_name": a.activity_name,
            "organization": a.organization,
            "role_title": a.role_title,
            "description": a.description,
            "start_date": a.start_date.isoformat() if a.start_date else None,
            "end_date": a.end_date.isoformat() if a.end_date else None,
            "is_current": bool(a.is_current),
            "hours_per_week": a.hours_per_week,
            "weeks_per_year": a.weeks_per_year,
            "achievements": a.achievements,
            "leadership_responsibilities": a.leadership_responsibilities,
            "display_order": a.display_order,
        }
        for a in (profile.extracurriculars or [])
    ]

    awards = [
        {
            "id": str(aw.id),
            "award_name": aw.award_name,
            "issuing_organization": aw.issuing_organization,
            "date_received": aw.date_received.isoformat() if aw.date_received else None,
            "description": aw.description,
            "recognition_level": aw.recognition_level,
            "supporting_document_reference": aw.supporting_document_reference,
            "display_order": aw.display_order,
        }
        for aw in (profile.awards or [])
    ]

    snapshot: Dict[str, Any] = {
        "pathway": pathway,
        "source_profile_id": str(profile.id),
        "source_profile_version": int(profile.profile_version or 1),
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "personal_info": personal_info,
        "academic_interests": academic_interests,
        "testing": testing,
        "activities": activities,
        "awards": awards,
        "additional_information": dict(profile.additional_information or {}),
    }

    if pathway == "first_year":
        sec_enrollments = [
            {
                "id": str(e.id),
                "school_name": e.institution_name_manual,
                "country": (e.institution_country or "").strip(),
                "city": e.institution_city,
                "curriculum": e.degree_type,
                "gpa": float(e.cumulative_gpa) if e.cumulative_gpa is not None else None,
                "gpa_scale": float(e.gpa_scale) if e.gpa_scale is not None else 20.0,
                "grading_scale_type": e.grading_scale_type,
                "reported_gpa_value": e.reported_gpa_value,
            }
            for e in (profile.enrollments or [])
            if e.enrollment_type in ("secondary", "high_school")
        ]
        snapshot["first_year_education"] = {
            "secondary_school_name": (fy.secondary_school_name if fy else "") or "",
            "secondary_school_country": ((fy.secondary_school_country if fy else "") or "").strip(),
            "secondary_school_city": (fy.secondary_school_city if fy else "") or "",
            "graduation_status": (fy.graduation_status if fy else "currently_enrolled") or "currently_enrolled",
            "graduation_date": fy.graduation_date.isoformat() if (fy and fy.graduation_date) else "",
            "actual_graduation_date": fy.actual_graduation_date.isoformat() if (fy and fy.actual_graduation_date) else "",
            "high_school_curriculum": (fy.high_school_curriculum if fy else "") or "",
            "examination_system": (fy.examination_system if fy else "") or "",
            "grading_scale_type": (fy.grading_scale_type if fy else "scale_20") or "scale_20",
            "grading_scale_label": (fy.grading_scale_label if fy else "") or "",
            "reported_grade_value": (fy.reported_grade_value if fy else "") or "",
            "predicted_or_final_results": (fy.predicted_or_final_results if fy else "") or "",
            "secondary_gpa": float(fy.secondary_gpa) if (fy and fy.secondary_gpa is not None) else None,
            "secondary_gpa_scale": float(fy.secondary_gpa_scale) if (fy and fy.secondary_gpa_scale is not None) else 20.0,
            "class_rank": fy.class_rank if fy else None,
            "class_size": fy.class_size if fy else None,
            "transcript_availability": (fy.transcript_availability if fy else "") or "",
            "counselor_name": (fy.counselor_name if fy else "") or "",
            "counselor_email": (fy.counselor_email if fy else "") or "",
            "secondary_enrollments": sec_enrollments,
            "standardized_tests": testing["standardized_tests"],
        }
    else:
        col_enrollments = [
            {
                "id": str(e.id),
                "institution_id": str(e.institution_id) if e.institution_id else None,
                "is_verified_catalog_institution": e.institution_id is not None,
                "institution_name": e.institution_name_manual,
                "country": (e.institution_country or "").strip(),
                "city": e.institution_city,
                "enrollment_type": e.enrollment_type,
                "enrollment_status": e.enrollment_status,
                "start_date": e.start_date.isoformat() if e.start_date else None,
                "end_date": e.end_date.isoformat() if e.end_date else None,
                "is_current_institution": bool(e.is_current_institution),
                "degree_type": e.degree_type,
                "major": e.major,
                "gpa": float(e.cumulative_gpa) if e.cumulative_gpa is not None else None,
                "gpa_scale": float(e.gpa_scale) if e.gpa_scale is not None else 4.0,
                "grading_scale_type": e.grading_scale_type,
                "reported_gpa_value": e.reported_gpa_value,
                "credits_earned": float(e.total_credits_earned) if e.total_credits_earned is not None else 0.0,
                "credits_attempted": float(e.total_credits_attempted) if e.total_credits_attempted is not None else None,
                "courses": [
                    {
                        "id": str(c.id),
                        "course_code": c.course_code,
                        "course_name": c.course_name,
                        "department": c.department,
                        "description": c.description,
                        "credit_hours": float(c.credit_hours) if c.credit_hours is not None else None,
                        "credit_type": c.credit_type,
                        "grade": c.grade,
                        "academic_term": c.academic_term,
                        "status": c.status,
                        "syllabus_availability": c.syllabus_availability,
                        "has_syllabus": bool(c.syllabus_document_id or c.description or c.syllabus_availability == "ready"),
                    }
                    for c in (e.courses or [])
                ],
            }
            for e in (profile.enrollments or [])
            if e.enrollment_type in ("community_college", "undergraduate", "technical_college", "university")
        ]
        snapshot["transfer_education"] = {
            "current_institution_name": (tp.current_institution_name if tp else "") or "",
            "current_institution_country": ((tp.current_institution_country if tp else "") or "").strip(),
            "previous_institutions": list(tp.previous_institutions or []) if tp else [],
            "academic_standing": (tp.academic_standing if tp else "good_standing") or "good_standing",
            "grading_scale_type": (tp.grading_scale_type if tp else "scale_4") or "scale_4",
            "grading_scale_label": (tp.grading_scale_label if tp else "") or "",
            "reported_gpa_value": (tp.reported_gpa_value if tp else "") or "",
            "cumulative_college_gpa": float(tp.cumulative_college_gpa) if (tp and tp.cumulative_college_gpa is not None) else None,
            "gpa_scale": float(tp.gpa_scale) if (tp and tp.gpa_scale is not None) else 4.0,
            "earned_credits": float(tp.earned_credits) if (tp and tp.earned_credits is not None) else 0.0,
            "credits_in_progress": float(tp.credits_in_progress) if (tp and tp.credits_in_progress is not None) else None,
            "credits_attempted": float(tp.credits_attempted) if (tp and tp.credits_attempted is not None) else None,
            "credit_system": (tp.credit_system if tp else "semester_hours") or "semester_hours",
            "academic_honors": (tp.academic_honors if tp else "") or "",
            "probation_disclosed": tp.probation_disclosed if tp else None,
            "expected_graduation_date": tp.expected_graduation_date.isoformat() if (tp and tp.expected_graduation_date) else None,
            "most_recent_term": (tp.most_recent_term if tp else "") or "",
            "desired_transferable_credits": float(tp.desired_transferable_credits) if (tp and tp.desired_transferable_credits is not None) else None,
            "transcript_status": (tp.transcript_status if tp else "pending") or "pending",
            "syllabus_status": (tp.syllabus_status if tp else "not_started") or "not_started",
            "college_enrollments": col_enrollments,
        }

    return snapshot


def is_application_snapshot_locked(application: Application) -> bool:
    if bool(application.profile_snapshot_locked):
        return True
    return (application.status or "").strip().lower() in SUBMITTED_LOCK_STATUSES


def freeze_application_snapshot_on_submit(
    db: Session,
    application: Application,
    profile: StudentProfile,
    user: Optional[User] = None,
) -> None:
    """
    Ensures an application has an immutable, frozen `profile_snapshot` and locks any
    attached `ApplicationVaultDocument` version pins at the exact moment of submission
    so future master-profile or Document Vault edits never rewrite submitted applications.
    """
    from app.models.document import ApplicationVaultDocument

    now = datetime.now(timezone.utc)
    attached_rows = (
        db.query(ApplicationVaultDocument)
        .filter(ApplicationVaultDocument.application_id == application.id)
        .all()
    )
    locked_doc_manifest = []
    for att in attached_rows:
        att.is_locked_on_submit = True
        locked_doc_manifest.append(
            {
                "attachment_id": str(att.id),
                "document_id": str(att.document_id),
                "approved_version_id": str(att.approved_version_id) if att.approved_version_id else None,
                "approved_version_number": att.approved_version_number,
                "approved_filename": att.approved_filename,
                "approved_display_name": att.approved_display_name,
                "approved_file_sha256": att.approved_file_sha256,
                "document_category": att.document_category,
            }
        )

    if not isinstance(application.profile_snapshot, dict) or not application.profile_snapshot:
        snap = build_master_profile_snapshot(db, profile, user=user)
        snap["attached_vault_documents"] = locked_doc_manifest
        application.profile_snapshot = snap
        application.profile_snapshot_version = int(profile.profile_version or 1)
        application.profile_snapshot_approved_at = application.profile_snapshot_approved_at or now
    elif "attached_vault_documents" not in application.profile_snapshot:
        snap = dict(application.profile_snapshot)
        snap["attached_vault_documents"] = locked_doc_manifest
        application.profile_snapshot = snap
    application.profile_snapshot_locked = True
