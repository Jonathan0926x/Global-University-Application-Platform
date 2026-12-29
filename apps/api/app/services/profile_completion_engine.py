"""
Pathway-Specific Student Profile Completion, International Grading Scale Validator,
& Controlled Application Snapshot Engine.

Guarantees:
1. Calculates completion strictly from persisted, validated profile records in PostgreSQL —
   never from page visits or step navigation.
2. Evaluates First-Year and Transfer pathways independently with pathway-specific sections,
   required fields, optional fields, validation errors, section completion percentages,
   server-side section timestamps, and actionable next-step recommendations.
3. Optional sections (Standardized Testing, Awards, Additional Information, and First-Year
   Extracurricular Activities when explicitly marked none/undisclosed or upon completion)
   NEVER force students to fabricate data and NEVER block reaching 100% profile completion.
4. Eliminates the Transfer deferred-coursework contradiction: distinguishes 5 explicit
   coursework states (`not_entered`, `intentionally_deferred`, `partially_entered`, `completed`,
   `unavailable`) so general Transfer profile onboarding reaches 100% when legitimately deferred
   while keeping credit-evaluation and course-dependent application readiness explicitly distinct.
5. Validates and preserves 8 international grading systems (Haitian Baccalauréat 0–20, French
   Baccalauréat 0–20, IB 1–7 subject vs 0–45 Diploma, A-Levels A*–U, Canadian provincial
   percentage/letter/GPA, percentage 0–100, letter grades, and institution-defined scales with
   mandatory scale metadata) with full 4-decimal precision and zero silent US 4.0 conversions.
6. Builds deep-copied, version-audited application snapshots and enforces strict server-side
   `HTTP 409 Conflict` immutability once an application is submitted.
"""

import copy
from datetime import date, datetime, timezone
import re
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.application import Application
from app.models.course import Course
from app.models.enrollment import EnrollmentRecord
from app.models.profile import FirstYearProfile, StudentProfile, TransferProfile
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
    "ib_subject_1_7",
    "ib_diploma_45",
    "alevel",
    "canadian_provincial",
    "percentage",
    "letter",
    "other",
)

VALID_ACTIVITIES_STATUSES = (
    "not_specified",
    "has_activities",
    "no_activities",
    "prefer_not_to_disclose",
)

VALID_COURSEWORK_ENTRY_STATUSES = (
    "not_entered",
    "intentionally_deferred",
    "partially_entered",
    "completed",
    "unavailable",
)

NUMERIC_SCALE_BOUNDS: Dict[str, Tuple[float, float]] = {
    "scale_4": (0.0, 5.0),         # allows weighted 4.0 GPAs up to 5.0
    "scale_5": (0.0, 5.0),
    "scale_10": (0.0, 10.0),
    "scale_20": (0.0, 20.0),       # Haitian Baccalauréat & French Baccalauréat
    "ib_subject_1_7": (1.0, 7.0),  # IB individual subject grade (integer 1–7)
    "ib_diploma_45": (0.0, 45.0),  # IB overall Diploma total score (integer 0–45)
    "percentage": (0.0, 100.0),
}

INTEGER_ONLY_SCALES = {"ib_subject_1_7", "ib_diploma_45"}

SCALE_NUMERIC_DEFAULT: Dict[str, float] = {
    "scale_4": 4.0,
    "scale_5": 5.0,
    "scale_10": 10.0,
    "scale_20": 20.0,
    "ib_subject_1_7": 7.0,
    "ib_diploma_45": 45.0,
    "percentage": 100.0,
}

VALID_ALEVEL_TOKENS = {"A*", "A", "B", "C", "D", "E", "U"}

VALID_LETTER_GRADE_TOKENS = {
    "A*",
    "A+",
    "A",
    "A-",
    "B+",
    "B",
    "B-",
    "C+",
    "C",
    "C-",
    "D+",
    "D",
    "D-",
    "E",
    "F",
    "U",
    "P",
    "PASS",
    "S",
    "SATISFACTORY",
    "CR",
    "CREDIT",
    "DISTINCTION",
    "HIGH DISTINCTION",
    "HD",
    "MERIT",
    "FIRST CLASS",
    "FIRST CLASS HONOURS",
    "FIRST CLASS HONORS",
    "1ST",
    "UPPER SECOND",
    "UPPER SECOND CLASS",
    "2:1",
    "2.1",
    "LOWER SECOND",
    "LOWER SECOND CLASS",
    "2:2",
    "2.2",
    "THIRD",
    "THIRD CLASS",
    "3RD",
    "TRÈS BIEN",
    "TRES BIEN",
    "BIEN",
    "ASSEZ BIEN",
    "PASSABLE",
    "EXCELLENT",
    "VERY GOOD",
    "GOOD",
}

VALID_CANADIAN_PROVINCES = {
    "AB", "BC", "MB", "NB", "NL", "NS", "NT", "NU", "ON", "PE", "QC", "SK", "YT",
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

UNVERIFIED_SELF_REPORTED_STATUSES = {
    "student_reported_submitted",
    "submitted_externally_self_reported",
}

PERMANENT_INSTITUTIONAL_LOCK_STATUSES = {
    "submitted_through_uniglobe",
    "submission_confirmed",
}

_EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]{2,}$")
_ALEVEL_COMBO_RE = re.compile(r"^(?:A\*|[ABCDEU])+$")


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


def _parse_numeric_grade_token(raw_str: str) -> Optional[float]:
    if not raw_str:
        return None
    cleaned = raw_str.split("/")[0].replace("%", "").strip()
    if not cleaned:
        return None
    try:
        val = float(cleaned)
    except ValueError:
        return None
    if val != val or val in (float("inf"), float("-inf")):
        return None
    return val


def _is_valid_alevel_grade_string(raw_str: str) -> bool:
    if not raw_str:
        return False
    upper = raw_str.strip().upper()
    if upper in VALID_ALEVEL_TOKENS:
        return True
    # Support compact combinations like "A*A*A", "A*AA", "AAB"
    compact = upper.replace(" ", "")
    if len(compact) <= 12 and _ALEVEL_COMBO_RE.match(compact):
        return True
    # Support comma/slash/hyphen separated lists like "A*, A, B" or "A* / A / A"
    parts = [p.strip() for p in re.split(r"[,;/|\s]+", upper) if p.strip()]
    if 1 <= len(parts) <= 8 and all(p in VALID_ALEVEL_TOKENS for p in parts):
        return True
    return False


def _is_valid_letter_grade_string(raw_str: str) -> bool:
    if not raw_str:
        return False
    upper = re.sub(r"\s+", " ", raw_str.strip().upper())
    if upper in VALID_LETTER_GRADE_TOKENS:
        return True
    # Allow multi-letter summary like "A, A-, B+"
    parts = [p.strip() for p in re.split(r"[,;/]+", upper) if p.strip()]
    if 1 < len(parts) <= 10 and all(p in VALID_LETTER_GRADE_TOKENS for p in parts):
        return True
    return False


def validate_subject_grades(
    grading_scale_type: Optional[str],
    subject_grades: Optional[List[Dict[str, Any]]],
) -> Tuple[bool, Optional[str], List[Dict[str, Any]]]:
    """
    Validates optional subject-level grades (e.g. IB HL/SL 1–7 subject scores, A-Level A*–U
    subjects, Baccalauréat 0–20 subject exams) while keeping them strictly separate from
    cumulative GPA / overall diploma scores.
    """
    if subject_grades is None:
        return True, None, []
    if not isinstance(subject_grades, list):
        return False, "subject_grades must be a list of subject grade entries.", []

    parent_scale = (grading_scale_type or "").strip().lower()
    cleaned_list: List[Dict[str, Any]] = []
    for idx, item in enumerate(subject_grades[:25]):
        if not isinstance(item, dict):
            return False, f"Subject grade entry #{idx + 1} must be an object.", []
        subj = str(item.get("subject") or "").strip()[:160]
        grade_raw = str(item.get("grade") or "").strip()[:40]
        level = str(item.get("level") or "").strip()[:40] or None
        sub_scale = str(item.get("scale") or "").strip().lower() or (
            "ib_subject_1_7"
            if parent_scale in ("ib_diploma_45", "ib_subject_1_7")
            else ("alevel" if parent_scale == "alevel" else parent_scale)
        )
        if not subj or not grade_raw:
            return False, f"Subject grade entry #{idx + 1} requires both 'subject' and 'grade'.", []

        if sub_scale == "ib_subject_1_7":
            num = _parse_numeric_grade_token(grade_raw)
            if num is None or not float(num).is_integer() or int(num) < 1 or int(num) > 7:
                return (
                    False,
                    f"IB subject grade for '{subj}' ('{grade_raw}') must be an integer from 1 to 7.",
                    [],
                )
        elif sub_scale == "alevel":
            if grade_raw.upper() not in VALID_ALEVEL_TOKENS:
                return (
                    False,
                    f"A-Level subject grade for '{subj}' ('{grade_raw}') must be one of A*, A, B, C, D, E, or U.",
                    [],
                )
            grade_raw = grade_raw.upper()
        elif sub_scale in NUMERIC_SCALE_BOUNDS:
            lo, hi = NUMERIC_SCALE_BOUNDS[sub_scale]
            num = _parse_numeric_grade_token(grade_raw)
            if num is None or num < lo or num > hi:
                return (
                    False,
                    f"Subject grade for '{subj}' ('{grade_raw}') must be between {lo:g} and {hi:g} for {sub_scale}.",
                    [],
                )
        entry: Dict[str, Any] = {"subject": subj, "grade": grade_raw}
        if level:
            entry["level"] = level
        if sub_scale:
            entry["scale"] = sub_scale
        cleaned_list.append(entry)

    return True, None, cleaned_list


def validate_grade_on_original_scale(
    grading_scale_type: Optional[str],
    reported_value: Optional[str],
    numeric_value: Optional[float],
    *,
    grading_scale_label: Optional[str] = None,
    education_system_details: Optional[Dict[str, Any]] = None,
) -> Tuple[bool, Optional[str]]:
    """
    Validates student-reported academic results on their authentic original international scale
    without ever converting to a US 4.0 GPA or assuming 4.0 defaults.
    """
    scale = (grading_scale_type or "").strip().lower()
    if not scale:
        return False, "Grading scale is required."
    if scale not in VALID_GRADING_SCALE_TYPES:
        return False, f"Unsupported grading scale '{scale}'."

    raw_str = (reported_value or "").strip()
    if not raw_str and numeric_value is None:
        return False, "GPA or academic average on your original grading scale is required."

    details = education_system_details if isinstance(education_system_details, dict) else {}
    label = (grading_scale_label or "").strip()

    # 1. Fixed numeric scales (4.0, 5.0, 10, 20 Haitian/French Bac, IB 1–7 subject, IB 0–45 Diploma, Percentage 0–100)
    if scale in NUMERIC_SCALE_BOUNDS:
        lo, hi = NUMERIC_SCALE_BOUNDS[scale]
        candidate = numeric_value
        if raw_str:
            parsed = _parse_numeric_grade_token(raw_str)
            if parsed is None:
                return False, f"Reported result '{raw_str}' must be numeric for {scale}."
            # Verify explicit "/denom" suffix does not contradict the selected scale (e.g. "38/45" under ib_subject_1_7)
            if "/" in raw_str:
                denom_part = raw_str.split("/", 1)[1].replace("%", "").strip()
                if denom_part:
                    try:
                        denom_val = float(denom_part)
                    except ValueError:
                        return False, f"Invalid scale denominator in '{raw_str}'."
                    expected_denoms = {
                        "scale_4": (4.0, 5.0),
                        "scale_5": (5.0,),
                        "scale_10": (10.0,),
                        "scale_20": (20.0,),
                        "ib_subject_1_7": (7.0,),
                        "ib_diploma_45": (45.0,),
                        "percentage": (100.0,),
                    }.get(scale, ())
                    if expected_denoms and all(abs(denom_val - ed) > 1e-6 for ed in expected_denoms):
                        return (
                            False,
                            f"Denominator '/{denom_part}' does not match selected scale '{scale}'.",
                        )
            candidate = parsed

        if candidate is None:
            return False, f"Reported result is required for {scale}."

        if scale in INTEGER_ONLY_SCALES:
            # IB 1–7 subject grades and IB 0–45 Diploma totals are strictly whole integers
            raw_head = raw_str.split("/")[0].strip() if raw_str else ""
            if not float(candidate).is_integer() or ("." in raw_head):
                scale_desc = "IB subject grade (1–7)" if scale == "ib_subject_1_7" else "IB Diploma total score (0–45)"
                return False, f"{scale_desc} must be a whole integer, got '{raw_str or candidate}'."

        if candidate < lo or candidate > hi:
            if scale == "ib_subject_1_7":
                return (
                    False,
                    f"IB subject grade ({candidate:g}) must be an integer from 1 to 7 (use 'ib_diploma_45' for 0–45 overall IB Diploma totals).",
                )
            if scale == "ib_diploma_45":
                return (
                    False,
                    f"IB Diploma total score ({candidate:g}) must be between 0 and 45.",
                )
            return (
                False,
                f"Reported grade ({candidate:g}) must be between {lo:g} and {hi:g} for {scale}.",
            )
        return True, None

    # 2. Cambridge / UK / International A-Levels (A*, A, B, C, D, E, U)
    if scale == "alevel":
        if not raw_str or not _is_valid_alevel_grade_string(raw_str):
            return (
                False,
                f"A-Level result '{raw_str}' must use official A-Level letter grades (A*, A, B, C, D, E, U — e.g. 'A*AA' or 'A*, A, B').",
            )
        return True, None

    # 3. Letter Grading Systems (A+..F, First Class, 2:1, Distinction, Mention Très Bien, etc.)
    if scale == "letter":
        if not raw_str or not _is_valid_letter_grade_string(raw_str):
            return (
                False,
                f"Letter grade '{raw_str}' is not a recognized letter or classification grade (examples: A, A-, B+, First Class, 2:1, Distinction).",
            )
        return True, None

    # 4. Canadian Provincial Education Systems (Percentage 0–100, Letter A+..F, 4.3/4.33/4.0/9.0/12.0 CGPA, or QC R-Score 0–50)
    if scale == "canadian_provincial":
        prov = str(details.get("province") or details.get("canadian_province") or "").strip().upper()
        if prov and prov not in VALID_CANADIAN_PROVINCES:
            return False, f"Unsupported Canadian province/territory code '{prov}'."
        if raw_str and _is_valid_letter_grade_string(raw_str):
            return True, None
        candidate = _parse_numeric_grade_token(raw_str) if raw_str else numeric_value
        if candidate is None:
            return (
                False,
                f"Canadian provincial result '{raw_str}' must be a valid percentage (0–100), Canadian GPA, R-Score, or provincial letter grade.",
            )
        sub_mode = str(details.get("reporting_mode") or "").strip().lower()
        max_bound = 100.0
        if sub_mode in ("gpa_4_33", "scale_4_33"):
            max_bound = 4.33
        elif sub_mode in ("gpa_4_3", "scale_4_3"):
            max_bound = 4.30
        elif sub_mode in ("gpa_12", "scale_12"):
            max_bound = 12.0
        elif sub_mode in ("gpa_9", "scale_9"):
            max_bound = 9.0
        elif sub_mode in ("r_score", "cote_r"):
            max_bound = 50.0
        elif details.get("scale_max") not in (None, ""):
            try:
                max_bound = float(details["scale_max"])
            except (TypeError, ValueError):
                return False, "Invalid scale_max in Canadian provincial education details."
        if candidate < 0.0 or candidate > max_bound:
            return (
                False,
                f"Canadian provincial result ({candidate:g}) must be between 0 and {max_bound:g}.",
            )
        return True, None

    # 5. Institution-Defined Scales ('other') — MUST provide scale descriptor metadata so value is interpretable!
    if scale == "other":
        if len(label) < 3:
            return (
                False,
                "Institution-defined grading scale ('other') requires a descriptive scale label (e.g., 'Swiss 1.0–6.0 Scale' or 'German Abitur 1.0–6.0').",
            )
        s_min_raw = details.get("scale_min")
        s_max_raw = details.get("scale_max")
        if s_min_raw not in (None, "") or s_max_raw not in (None, ""):
            try:
                b1 = float(s_min_raw) if s_min_raw not in (None, "") else 0.0
                b2 = float(s_max_raw) if s_max_raw not in (None, "") else None
            except (TypeError, ValueError):
                return False, "Custom scale_min / scale_max must be valid numbers."
            if b2 is not None:
                lo, hi = min(b1, b2), max(b1, b2)
                cand = _parse_numeric_grade_token(raw_str) if raw_str else numeric_value
                if cand is None:
                    return False, f"Reported result '{raw_str}' must be numeric when custom numeric scale bounds ({lo:g}–{hi:g}) are specified."
                if cand < lo or cand > hi:
                    return False, f"Reported grade ({cand:g}) is outside custom scale bounds ({lo:g} to {hi:g}) for '{label}'."
        return True, None

    return True, None


def extract_numeric_grade_and_scale_for_storage(
    grading_scale_type: Optional[str],
    reported_value: Optional[str],
    explicit_numeric_gpa: Optional[float] = None,
    explicit_numeric_scale: Optional[float] = None,
    education_system_details: Optional[Dict[str, Any]] = None,
) -> Tuple[Optional[float], Optional[float]]:
    """
    Determines the exact (numeric_gpa, numeric_scale) columns to store in PostgreSQL without
    EVER defaulting `other`, `letter`, `alevel`, or non-4.0 systems to 4.0.
    """
    scale = (grading_scale_type or "").strip().lower()
    raw_str = (reported_value or "").strip()
    details = education_system_details if isinstance(education_system_details, dict) else {}

    if scale in ("alevel", "letter"):
        return None, None

    if scale in SCALE_NUMERIC_DEFAULT:
        num = _parse_numeric_grade_token(raw_str) if raw_str else explicit_numeric_gpa
        return num, SCALE_NUMERIC_DEFAULT[scale]

    if scale == "canadian_provincial":
        if raw_str and _is_valid_letter_grade_string(raw_str):
            return None, None
        num = _parse_numeric_grade_token(raw_str) if raw_str else explicit_numeric_gpa
        sub_mode = str(details.get("reporting_mode") or "").strip().lower()
        mode_scales = {
            "percentage": 100.0,
            "gpa_4_33": 4.33,
            "scale_4_33": 4.33,
            "gpa_4_3": 4.30,
            "scale_4_3": 4.30,
            "gpa_12": 12.0,
            "scale_12": 12.0,
            "gpa_9": 9.0,
            "scale_9": 9.0,
            "r_score": 50.0,
            "cote_r": 50.0,
        }
        if details.get("scale_max") not in (None, ""):
            try:
                return num, float(details["scale_max"])
            except (TypeError, ValueError):
                pass
        if sub_mode in mode_scales:
            return num, mode_scales[sub_mode]
        if "/" in raw_str:
            try:
                return num, float(raw_str.split("/", 1)[1].replace("%", "").strip())
            except ValueError:
                pass
        if "%" in raw_str or (num is not None and num > 12.0):
            return num, 100.0
        return num, explicit_numeric_scale

    if scale == "other":
        num = _parse_numeric_grade_token(raw_str) if raw_str else explicit_numeric_gpa
        if details.get("scale_max") not in (None, ""):
            try:
                return num, float(details["scale_max"])
            except (TypeError, ValueError):
                return num, None
        if "/" in raw_str:
            try:
                return num, float(raw_str.split("/", 1)[1].strip())
            except ValueError:
                return num, None
        # NEVER default 'other' to 4.0!
        return num, explicit_numeric_scale

    return None, None


def resolve_effective_activities_status(
    profile: StudentProfile,
    activities_count: int,
) -> str:
    if activities_count > 0:
        return "has_activities"
    raw = (getattr(profile, "activities_status", None) or "not_specified").strip().lower()
    if raw in ("no_activities", "prefer_not_to_disclose"):
        return raw
    if profile.onboarding_status == "completed":
        return "no_activities"
    return "not_specified"


def resolve_transfer_coursework_status(
    tp: Optional[TransferProfile],
    courses_count: int,
) -> str:
    raw = (getattr(tp, "coursework_entry_status", None) or "not_entered").strip().lower() if tp else "not_entered"
    import_later = bool(tp and tp.import_coursework_later)

    if courses_count > 0:
        if raw == "partially_entered" or import_later:
            return "partially_entered"
        return "completed"

    # 0 courses currently recorded
    if raw in ("intentionally_deferred", "unavailable"):
        return raw
    if import_later:
        return "intentionally_deferred"
    return "not_entered"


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
    eff_act_status = resolve_effective_activities_status(profile, len(activities))
    eff_cw_status: Optional[str] = None
    credit_eval_ready: Optional[bool] = None
    credit_eval_note: Optional[str] = None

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
            "subject_grades",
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
        scale_label = ((fy.grading_scale_label if fy else None) or "").strip()
        edu_details = (fy.education_system_details if (fy and isinstance(fy.education_system_details, dict)) else {})
        if not scale_type and num_gpa is not None:
            raw_sc = float(fy.secondary_gpa_scale) if (fy and fy.secondary_gpa_scale) else 20.0
            scale_type = "scale_4" if raw_sc <= 4.0 else ("scale_20" if raw_sc == 20.0 else "percentage" if raw_sc == 100.0 else "other")

        if scale_type:
            e_done.append("grading_scale_type")
        else:
            e_miss.append("grading_scale_type")
            add_missing("education", 2, "grading_scale_type", "onb.err.scale_req", "Grading scale is required.")

        grade_ok, grade_err = validate_grade_on_original_scale(
            scale_type,
            rep_grade,
            num_gpa,
            grading_scale_label=scale_label,
            education_system_details=edu_details,
        )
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
                ("subject_grades", bool(fy and fy.subject_grades)),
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

        # STEP 5 (First-Year) — EXTRACURRICULAR ACTIVITIES
        # Optional for onboarding gate; legitimately satisfied (100%) when student either enters
        # activities, explicitly marks `no_activities` or `prefer_not_to_disclose`, or completes onboarding.
        activities_resolved = eff_act_status in ("has_activities", "no_activities", "prefer_not_to_disclose")
        sections.append(
            ProfileSectionCompletionSchema(
                section_key="activities",
                title_key="onb.sec.activities",
                title_default="Extracurricular Activities",
                step_number=5,
                status="complete" if activities_resolved else "optional",
                is_mandatory_for_onboarding=False,
                completion_percentage=100 if activities_resolved else 0,
                required_fields=[],
                completed_required_fields=[],
                missing_required_fields=[],
                optional_fields=["extracurricular_activities", "activities_status"],
                completed_optional_fields=(
                    (["extracurricular_activities"] if len(activities) > 0 else [])
                    + (["activities_status"] if activities_resolved else [])
                ),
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
        elif not activities_resolved:
            next_key = "onb.next.fy_add_activities"
            next_default = (
                "Your next step: Add extracurricular activities or confirm you have none to report."
            )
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
        tr_scale_label = ((tp.grading_scale_label if tp else None) or "").strip()
        tr_edu_details = (tp.education_system_details if (tp and isinstance(tp.education_system_details, dict)) else {})
        if not tr_scale and tr_num_gpa is not None:
            raw_sc = float(tp.gpa_scale) if (tp and tp.gpa_scale) else 4.0
            tr_scale = "scale_4" if raw_sc <= 4.0 else ("scale_20" if raw_sc == 20.0 else "percentage" if raw_sc == 100.0 else "other")

        if tr_scale:
            ap_done.append("grading_scale_type")
        else:
            ap_miss.append("grading_scale_type")
            add_missing("academic_performance", 3, "grading_scale_type", "onb.err.scale_req", "Original grading scale is required.")

        tr_gpa_ok, tr_gpa_err = validate_grade_on_original_scale(
            tr_scale,
            tr_rep_gpa,
            tr_num_gpa,
            grading_scale_label=tr_scale_label,
            education_system_details=tr_edu_details,
        )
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
        # 5 explicit states: not_entered | intentionally_deferred | partially_entered | completed | unavailable
        eff_cw_status = resolve_transfer_coursework_status(tp, len(all_courses))
        has_courses = len(all_courses) > 0
        cw_onboarding_satisfied = eff_cw_status in (
            "completed",
            "partially_entered",
            "intentionally_deferred",
            "unavailable",
        )
        if not cw_onboarding_satisfied:
            add_missing(
                "coursework",
                4,
                "courses",
                "onb.err.tr_courses_req",
                "Add at least one completed/in-progress course or select an explicit coursework deferral option.",
            )

        if eff_cw_status == "completed":
            cw_sec_status = "complete"
            credit_eval_ready = True
            credit_eval_note = "Coursework entered and ready for transfer credit evaluation."
        elif eff_cw_status == "partially_entered":
            cw_sec_status = "complete"
            credit_eval_ready = False
            credit_eval_note = (
                "Partial course list recorded. Add remaining courses before requesting full transfer credit evaluation."
            )
        elif eff_cw_status == "intentionally_deferred":
            cw_sec_status = "deferred"
            credit_eval_ready = False
            credit_eval_note = (
                "General Transfer profile is complete, but coursework entry was intentionally deferred. "
                "Enter your college courses before submitting course-dependent transfer applications."
            )
        elif eff_cw_status == "unavailable":
            cw_sec_status = "deferred"
            credit_eval_ready = False
            credit_eval_note = (
                "General Transfer profile is complete, but official course details are currently marked unavailable. "
                "Credit-transfer readiness requires transcript or coursework verification."
            )
        else:
            cw_sec_status = "incomplete"
            credit_eval_ready = False
            credit_eval_note = "No college coursework has been entered or deferred yet."

        sections.append(
            ProfileSectionCompletionSchema(
                section_key="coursework",
                title_key="onb.sec.tr_coursework",
                title_default="Coursework & Credit History",
                step_number=4,
                status=cw_sec_status,
                is_mandatory_for_onboarding=(eff_cw_status == "not_entered"),
                completion_percentage=100 if cw_onboarding_satisfied else 0,
                required_fields=["coursework_resolution"],
                completed_required_fields=["coursework_resolution"] if cw_onboarding_satisfied else [],
                missing_required_fields=[] if cw_onboarding_satisfied else ["courses"],
                optional_fields=["courses", "syllabus_availability", "course_description"],
                completed_optional_fields=(
                    (["courses"] if has_courses else [])
                    + (
                        ["syllabus_availability"]
                        if any(c.syllabus_availability == "ready" or bool(c.description) for c in all_courses)
                        else []
                    )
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
        tr_act_resolved = eff_act_status in ("has_activities", "no_activities", "prefer_not_to_disclose")
        sections.append(
            ProfileSectionCompletionSchema(
                section_key="activities",
                title_key="onb.sec.tr_activities",
                title_default="Activities & Experience",
                step_number=7,
                status="complete" if tr_act_resolved else "optional",
                is_mandatory_for_onboarding=False,
                completion_percentage=100 if tr_act_resolved else 0,
                required_fields=[],
                completed_required_fields=[],
                missing_required_fields=[],
                optional_fields=["activities_and_experience", "activities_status"],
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
        elif profile.onboarding_status != "completed":
            next_key = "onb.next.tr_review_complete"
            next_default = "Your next step: Review and complete your Transfer Student Profile."
            next_step = 9
        elif eff_cw_status in ("intentionally_deferred", "partially_entered", "unavailable"):
            next_key = "onb.next.tr_add_coursework"
            next_default = (
                "Your Transfer Student Profile is complete (100%). Add your full college course list whenever ready for transfer credit evaluation."
            )
            next_step = 4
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
        activities_status=eff_act_status,
        coursework_entry_status=eff_cw_status,
        credit_evaluation_ready=credit_eval_ready,
        credit_evaluation_readiness_note=credit_eval_note,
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
    Constructs a deep-copied, self-contained, JSON-serializable snapshot of the student's
    master profile suitable for controlled per-application approval and post-submission
    immutability. Never shares mutable dict/list references across applications and never
    invents 4.0 GPA scale defaults for non-numeric or custom scales.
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
        "secondary_interests": copy.deepcopy(list(profile.secondary_interests or [])),
        "preferred_countries": copy.deepcopy(list(profile.preferred_countries or [])),
        "preferred_universities": copy.deepcopy(list(profile.preferred_universities or [])),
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
                "section_scores": copy.deepcopy(t.section_scores or {}),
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
        "activities_status": resolve_effective_activities_status(profile, len(activities)),
        "personal_info": personal_info,
        "academic_interests": academic_interests,
        "testing": testing,
        "activities": activities,
        "awards": awards,
        "additional_information": copy.deepcopy(dict(profile.additional_information or {})),
    }

    if pathway == "first_year":
        fy_scale_type = ((fy.grading_scale_type if fy else None) or "scale_20").strip().lower()
        fy_num_scale = (
            float(fy.secondary_gpa_scale)
            if (fy and fy.secondary_gpa_scale is not None and fy_scale_type not in ("alevel", "letter"))
            else None
        )
        sec_enrollments = [
            {
                "id": str(e.id),
                "school_name": e.institution_name_manual,
                "country": (e.institution_country or "").strip(),
                "city": e.institution_city,
                "curriculum": e.degree_type,
                "gpa": float(e.cumulative_gpa) if e.cumulative_gpa is not None else None,
                "gpa_scale": (
                    float(e.gpa_scale)
                    if (e.gpa_scale is not None and (e.grading_scale_type or "").lower() not in ("alevel", "letter"))
                    else None
                ),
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
            "grading_scale_type": fy_scale_type,
            "grading_scale_label": (fy.grading_scale_label if fy else "") or "",
            "reported_grade_value": (fy.reported_grade_value if fy else "") or "",
            "predicted_or_final_results": (fy.predicted_or_final_results if fy else "") or "",
            "secondary_gpa": float(fy.secondary_gpa) if (fy and fy.secondary_gpa is not None) else None,
            "secondary_gpa_scale": fy_num_scale,
            "subject_grades": copy.deepcopy(list((fy.subject_grades if fy else None) or [])),
            "education_system_details": copy.deepcopy(dict((fy.education_system_details if fy else None) or {})),
            "grade_verification_status": (fy.grade_verification_status if fy else "self_reported") or "self_reported",
            "class_rank": fy.class_rank if fy else None,
            "class_size": fy.class_size if fy else None,
            "transcript_availability": (fy.transcript_availability if fy else "") or "",
            "counselor_name": (fy.counselor_name if fy else "") or "",
            "counselor_email": (fy.counselor_email if fy else "") or "",
            "secondary_enrollments": sec_enrollments,
            "standardized_tests": copy.deepcopy(testing["standardized_tests"]),
        }
    else:
        tr_scale_type = ((tp.grading_scale_type if tp else None) or "scale_4").strip().lower()
        tr_num_scale = (
            float(tp.gpa_scale)
            if (tp and tp.gpa_scale is not None and tr_scale_type not in ("alevel", "letter"))
            else None
        )
        col_enr_models = [
            e
            for e in (profile.enrollments or [])
            if e.enrollment_type in ("community_college", "undergraduate", "technical_college", "university")
        ]
        total_courses = sum(len(e.courses or []) for e in col_enr_models)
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
                "gpa_scale": (
                    float(e.gpa_scale)
                    if (e.gpa_scale is not None and (e.grading_scale_type or "").lower() not in ("alevel", "letter"))
                    else None
                ),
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
            for e in col_enr_models
        ]
        snapshot["transfer_education"] = {
            "current_institution_name": (tp.current_institution_name if tp else "") or "",
            "current_institution_country": ((tp.current_institution_country if tp else "") or "").strip(),
            "previous_institutions": copy.deepcopy(list(tp.previous_institutions or [])) if tp else [],
            "academic_standing": (tp.academic_standing if tp else "good_standing") or "good_standing",
            "grading_scale_type": tr_scale_type,
            "grading_scale_label": (tp.grading_scale_label if tp else "") or "",
            "reported_gpa_value": (tp.reported_gpa_value if tp else "") or "",
            "cumulative_college_gpa": float(tp.cumulative_college_gpa) if (tp and tp.cumulative_college_gpa is not None) else None,
            "gpa_scale": tr_num_scale,
            "subject_grades": copy.deepcopy(list((tp.subject_grades if tp else None) or [])),
            "education_system_details": copy.deepcopy(dict((tp.education_system_details if tp else None) or {})),
            "grade_verification_status": (tp.grade_verification_status if tp else "self_reported") or "self_reported",
            "earned_credits": float(tp.earned_credits) if (tp and tp.earned_credits is not None) else 0.0,
            "credits_in_progress": float(tp.credits_in_progress) if (tp and tp.credits_in_progress is not None) else None,
            "credits_attempted": float(tp.credits_attempted) if (tp and tp.credits_attempted is not None) else None,
            "credit_system": (tp.credit_system if tp else "semester_hours") or "semester_hours",
            "academic_honors": (tp.academic_honors if tp else "") or "",
            "probation_disclosed": tp.probation_disclosed if tp else None,
            "expected_graduation_date": tp.expected_graduation_date.isoformat() if (tp and tp.expected_graduation_date) else None,
            "most_recent_term": (tp.most_recent_term if tp else "") or "",
            "desired_transferable_credits": float(tp.desired_transferable_credits) if (tp and tp.desired_transferable_credits is not None) else None,
            "coursework_entry_status": resolve_transfer_coursework_status(tp, total_courses),
            "transcript_status": (tp.transcript_status if tp else "pending") or "pending",
            "syllabus_status": (tp.syllabus_status if tp else "not_started") or "not_started",
            "college_enrollments": col_enrollments,
        }

    return copy.deepcopy(snapshot)


def is_application_snapshot_locked(application: Application) -> bool:
    if bool(application.profile_snapshot_locked):
        return True
    return (application.status or "").strip().lower() in SUBMITTED_LOCK_STATUSES


def assert_application_mutable(
    application: Application,
    action_description: str = "modify this application",
) -> None:
    """
    Centralized server-side immutability guard enforcing HTTP 409 Conflict across all
    API routes and service methods once an application has been submitted.
    """
    if is_application_snapshot_locked(application):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Cannot {action_description}: this application has already been submitted "
                f"(status='{application.status}') and its profile snapshot and submitted package are permanently locked."
            ),
        )


def apply_approved_draft_profile_snapshot(
    db: Session,
    application: Application,
    profile: StudentProfile,
    user: Optional[User] = None,
    sections: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Applies a student-approved master profile snapshot to a draft application with:
    1. Mandatory server-side lock enforcement (`HTTP 409 Conflict` if submitted/locked).
    2. Deep-copied JSON data so no two applications ever share mutable dict/list references.
    3. Auditable snapshot version history (`profile_snapshot_history`, retaining up to 25 entries)
       whenever an existing draft snapshot is replaced or partially updated.
    """
    assert_application_mutable(application, "replace or update the profile snapshot")

    master_preview = build_master_profile_snapshot(db, profile, user=user)
    now = datetime.now(timezone.utc)
    master_ver = int(profile.profile_version or 1)

    if isinstance(application.profile_snapshot, dict) and application.profile_snapshot:
        history = copy.deepcopy(list(application.profile_snapshot_history or []))
        history.append(
            {
                "event": "draft_snapshot_replaced",
                "archived_at": now.isoformat(),
                "previous_snapshot_version": application.profile_snapshot_version,
                "previous_approved_at": (
                    application.profile_snapshot_approved_at.isoformat()
                    if application.profile_snapshot_approved_at
                    else None
                ),
                "sections_updated": list(sections) if sections else "all",
                "snapshot": copy.deepcopy(application.profile_snapshot),
            }
        )
        application.profile_snapshot_history = history[-25:]

    if sections:
        existing_snap = (
            copy.deepcopy(application.profile_snapshot)
            if isinstance(application.profile_snapshot, dict) and application.profile_snapshot
            else copy.deepcopy(master_preview)
        )
        for sec_k in sections:
            if sec_k in master_preview:
                existing_snap[sec_k] = copy.deepcopy(master_preview[sec_k])
        existing_snap["source_profile_version"] = master_ver
        existing_snap["captured_at"] = now.isoformat()
        application.profile_snapshot = existing_snap
    else:
        application.profile_snapshot = copy.deepcopy(master_preview)

    application.profile_snapshot_version = master_ver
    application.profile_snapshot_approved_at = now
    return master_preview


def freeze_application_snapshot_on_submit(
    db: Session,
    application: Application,
    profile: StudentProfile,
    user: Optional[User] = None,
) -> None:
    """
    Ensures an application has an immutable, deep-copied, frozen `profile_snapshot` and locks
    any attached `ApplicationVaultDocument` version pins at the exact moment of submission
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
        snap["attached_vault_documents"] = copy.deepcopy(locked_doc_manifest)
        snap["locked_at"] = now.isoformat()
        application.profile_snapshot = copy.deepcopy(snap)
        application.profile_snapshot_version = int(profile.profile_version or 1)
        application.profile_snapshot_approved_at = application.profile_snapshot_approved_at or now
    else:
        snap = copy.deepcopy(application.profile_snapshot)
        if "attached_vault_documents" not in snap:
            snap["attached_vault_documents"] = copy.deepcopy(locked_doc_manifest)
        snap["locked_at"] = snap.get("locked_at") or now.isoformat()
        application.profile_snapshot = snap

    application.profile_snapshot_locked = True
