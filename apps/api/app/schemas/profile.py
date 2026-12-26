from pydantic import BaseModel, ConfigDict, field_validator
from typing import Any, Dict, Optional, List
from datetime import date, datetime
from uuid import UUID


class CitizenshipSchema(BaseModel):
    country_code: str
    citizenship_type: str = "citizen"
    is_primary: str = "Y"

    model_config = ConfigDict(from_attributes=True)


class CourseSchema(BaseModel):
    id: Optional[UUID] = None
    course_code: Optional[str] = None
    course_name: str
    department: Optional[str] = None
    credit_hours: Optional[float] = None
    credit_type: str = "semester_hour"
    grade: Optional[str] = None
    grade_points: Optional[float] = None
    status: str = "completed"
    academic_term: Optional[str] = None
    academic_year: Optional[str] = None
    is_transferable: Optional[bool] = None

    model_config = ConfigDict(from_attributes=True)


class EnrollmentSchema(BaseModel):
    id: Optional[UUID] = None
    institution_id: Optional[UUID] = None
    institution_name_manual: Optional[str] = None
    institution_country: Optional[str] = "US"
    institution_city: Optional[str] = None
    enrollment_type: str  # secondary, community_college, undergraduate, graduate
    enrollment_status: str = "current"
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    expected_graduation: Optional[date] = None
    degree_type: Optional[str] = None
    major: Optional[str] = None
    cumulative_gpa: Optional[float] = None
    gpa_scale: Optional[float] = 4.0
    total_credits_earned: Optional[float] = None
    is_current_institution: bool = False
    courses: List[CourseSchema] = []

    model_config = ConfigDict(from_attributes=True)


class ExtracurricularActivitySchema(BaseModel):
    id: Optional[UUID] = None
    category: str  # leadership, athletics, volunteer, research, work, club, award, project, community
    activity_name: str
    organization: Optional[str] = None
    role_title: Optional[str] = None
    description: Optional[str] = None
    hours_per_week: Optional[int] = None
    weeks_per_year: Optional[int] = None
    display_order: int = 0

    model_config = ConfigDict(from_attributes=True)


class ExtracurricularActivityUpdateSchema(BaseModel):
    category: Optional[str] = None
    activity_name: Optional[str] = None
    organization: Optional[str] = None
    role_title: Optional[str] = None
    description: Optional[str] = None
    hours_per_week: Optional[int] = None
    weeks_per_year: Optional[int] = None
    display_order: Optional[int] = None


class StandardizedTestSchema(BaseModel):
    id: Optional[UUID] = None
    test_type: str  # SAT, ACT, TOEFL, IELTS, DELF, DALF, TFI, Duolingo, IB, AP, Baccalaureat
    test_name: Optional[str] = None
    test_date: Optional[date] = None
    total_score: Optional[str] = None
    section_scores: Optional[Dict[str, Any]] = None
    score_reporting_status: str = "self_reported"

    model_config = ConfigDict(from_attributes=True)


class FirstYearProfileSchema(BaseModel):
    id: Optional[UUID] = None
    profile_id: Optional[UUID] = None
    secondary_school_name: Optional[str] = None
    secondary_school_country: Optional[str] = None
    secondary_school_city: Optional[str] = None
    graduation_date: Optional[date] = None
    high_school_curriculum: Optional[str] = None
    examination_system: Optional[str] = None
    predicted_or_final_results: Optional[str] = None
    secondary_gpa: Optional[float] = None
    secondary_gpa_scale: Optional[float] = 20.0
    counselor_name: Optional[str] = None
    counselor_email: Optional[str] = None

    @field_validator("secondary_gpa", "secondary_gpa_scale", mode="before")
    @classmethod
    def coerce_numeric_fy(cls, v):
        return float(v) if v is not None else None

    model_config = ConfigDict(from_attributes=True)


class FirstYearProfileUpdate(BaseModel):
    secondary_school_name: Optional[str] = None
    secondary_school_country: Optional[str] = None
    secondary_school_city: Optional[str] = None
    graduation_date: Optional[date] = None
    high_school_curriculum: Optional[str] = None
    examination_system: Optional[str] = None
    predicted_or_final_results: Optional[str] = None
    secondary_gpa: Optional[float] = None
    secondary_gpa_scale: Optional[float] = None
    counselor_name: Optional[str] = None
    counselor_email: Optional[str] = None


class TransferProfileSchema(BaseModel):
    id: Optional[UUID] = None
    profile_id: Optional[UUID] = None
    current_institution_id: Optional[UUID] = None
    current_institution_name: Optional[str] = None
    current_institution_country: Optional[str] = None
    previous_institutions: List[Dict[str, Any]] = []
    academic_standing: Optional[str] = "good_standing"
    cumulative_college_gpa: Optional[float] = None
    gpa_scale: Optional[float] = 4.0
    earned_credits: Optional[float] = 0.0
    credit_system: Optional[str] = "semester_hours"
    intended_transfer_major: Optional[str] = None
    transcript_status: Optional[str] = "pending"
    syllabus_status: Optional[str] = "not_started"

    @field_validator("previous_institutions", mode="before")
    @classmethod
    def coerce_prev_insts(cls, v):
        return v if isinstance(v, list) else []

    @field_validator("cumulative_college_gpa", "gpa_scale", "earned_credits", mode="before")
    @classmethod
    def coerce_numeric_tr(cls, v):
        return float(v) if v is not None else None

    model_config = ConfigDict(from_attributes=True)


class TransferProfileUpdate(BaseModel):
    current_institution_id: Optional[UUID] = None
    current_institution_name: Optional[str] = None
    current_institution_country: Optional[str] = None
    previous_institutions: Optional[List[Dict[str, Any]]] = None
    academic_standing: Optional[str] = None
    cumulative_college_gpa: Optional[float] = None
    gpa_scale: Optional[float] = None
    earned_credits: Optional[float] = None
    credit_system: Optional[str] = None
    intended_transfer_major: Optional[str] = None
    transcript_status: Optional[str] = None
    syllabus_status: Optional[str] = None


class StudentProfileCreate(BaseModel):
    first_name: str
    middle_name: Optional[str] = None
    last_name: str
    preferred_first_name: Optional[str] = None
    preferred_last_name: Optional[str] = None
    name_format: str = "western"
    full_name_native_script: Optional[str] = None
    date_of_birth: Optional[date] = None
    gender: Optional[str] = None
    pronouns: Optional[str] = None
    phone_country_code: Optional[str] = None
    phone_number: Optional[str] = None
    address_line_1: Optional[str] = None
    address_line_2: Optional[str] = None
    city: Optional[str] = None
    state_province: Optional[str] = None
    postal_code: Optional[str] = None
    country_code: Optional[str] = None
    country_of_residence: Optional[str] = None
    residency_status: Optional[str] = None
    applicant_type: str = "undecided"  # first_year, transfer, graduate, both
    intended_major: Optional[str] = None
    intended_degree_level: Optional[str] = "bachelors"
    intended_enrollment_term: Optional[str] = None
    intended_enrollment_year: Optional[int] = None
    secondary_interests: List[str] = []
    preferred_countries: List[str] = []
    languages_spoken: List[Dict[str, Any]] = []
    personal_background: Optional[str] = None
    financial_aid_interest: Optional[str] = None
    annual_budget_amount: Optional[float] = None
    annual_budget_currency: Optional[str] = "USD"


class StudentProfileUpdate(BaseModel):
    first_name: Optional[str] = None
    middle_name: Optional[str] = None
    last_name: Optional[str] = None
    preferred_first_name: Optional[str] = None
    preferred_last_name: Optional[str] = None
    name_format: Optional[str] = None
    full_name_native_script: Optional[str] = None
    date_of_birth: Optional[date] = None
    gender: Optional[str] = None
    pronouns: Optional[str] = None
    phone_country_code: Optional[str] = None
    phone_number: Optional[str] = None
    address_line_1: Optional[str] = None
    address_line_2: Optional[str] = None
    city: Optional[str] = None
    state_province: Optional[str] = None
    postal_code: Optional[str] = None
    country_code: Optional[str] = None
    country_of_residence: Optional[str] = None
    residency_status: Optional[str] = None
    applicant_type: Optional[str] = None
    intended_major: Optional[str] = None
    intended_degree_level: Optional[str] = None
    intended_enrollment_term: Optional[str] = None
    intended_enrollment_year: Optional[int] = None
    secondary_interests: Optional[List[str]] = None
    preferred_countries: Optional[List[str]] = None
    languages_spoken: Optional[List[Dict[str, Any]]] = None
    personal_background: Optional[str] = None
    financial_aid_interest: Optional[str] = None
    annual_budget_amount: Optional[float] = None
    annual_budget_currency: Optional[str] = None
    profile_completion_pct: Optional[int] = None


class StudentProfileResponse(BaseModel):
    id: UUID
    user_id: UUID
    first_name: Optional[str] = None
    middle_name: Optional[str] = None
    last_name: Optional[str] = None
    preferred_first_name: Optional[str] = None
    preferred_last_name: Optional[str] = None
    name_format: str = "western"
    full_name_native_script: Optional[str] = None
    date_of_birth: Optional[date] = None
    gender: Optional[str] = None
    pronouns: Optional[str] = None
    phone_country_code: Optional[str] = None
    phone_number: Optional[str] = None
    address_line_1: Optional[str] = None
    address_line_2: Optional[str] = None
    city: Optional[str] = None
    state_province: Optional[str] = None
    postal_code: Optional[str] = None
    country_code: Optional[str] = None
    country_of_residence: Optional[str] = None
    residency_status: Optional[str] = None
    applicant_type: str
    intended_major: Optional[str] = None
    intended_degree_level: Optional[str] = "bachelors"
    intended_enrollment_term: Optional[str] = None
    intended_enrollment_year: Optional[int] = None
    secondary_interests: List[str] = []
    preferred_countries: List[str] = []
    languages_spoken: List[Dict[str, Any]] = []
    personal_background: Optional[str] = None
    financial_aid_interest: Optional[str] = None
    annual_budget_amount: Optional[float] = None
    annual_budget_currency: Optional[str] = "USD"
    profile_completion_pct: int
    created_at: datetime
    updated_at: datetime
    citizenships: List[CitizenshipSchema] = []
    enrollments: List[EnrollmentSchema] = []
    extracurriculars: List[ExtracurricularActivitySchema] = []
    standardized_tests: List[StandardizedTestSchema] = []
    first_year_profile: Optional[FirstYearProfileSchema] = None
    transfer_profile: Optional[TransferProfileSchema] = None

    @field_validator("secondary_interests", "preferred_countries", "languages_spoken", mode="before")
    @classmethod
    def coerce_json_lists(cls, v):
        return v if isinstance(v, list) else []

    @field_validator("annual_budget_amount", mode="before")
    @classmethod
    def coerce_budget(cls, v):
        return float(v) if v is not None else None

    model_config = ConfigDict(from_attributes=True)
