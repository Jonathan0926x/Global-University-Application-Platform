from datetime import date, datetime
from typing import Any, Dict, List, Optional
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, field_validator


class CitizenshipSchema(BaseModel):
    country_code: str
    citizenship_type: str = "citizen"
    is_primary: str = "Y"

    model_config = ConfigDict(from_attributes=True)


class CourseSchema(BaseModel):
    id: Optional[UUID] = None
    enrollment_id: Optional[UUID] = None
    course_code: Optional[str] = None
    course_name: str
    department: Optional[str] = None
    description: Optional[str] = None
    credit_hours: Optional[float] = None
    credit_type: str = "semester_hour"
    grade: Optional[str] = None
    grade_points: Optional[float] = None
    status: str = "completed"
    academic_term: Optional[str] = None
    academic_year: Optional[str] = None
    is_transferable: Optional[bool] = None
    syllabus_availability: str = "not_available"

    @field_validator("credit_hours", "grade_points", mode="before")
    @classmethod
    def coerce_course_floats(cls, v):
        return float(v) if v is not None else None

    model_config = ConfigDict(from_attributes=True)


class CourseUpdateSchema(BaseModel):
    course_code: Optional[str] = None
    course_name: Optional[str] = None
    department: Optional[str] = None
    description: Optional[str] = None
    credit_hours: Optional[float] = None
    credit_type: Optional[str] = None
    grade: Optional[str] = None
    grade_points: Optional[float] = None
    status: Optional[str] = None
    academic_term: Optional[str] = None
    academic_year: Optional[str] = None
    is_transferable: Optional[bool] = None
    syllabus_availability: Optional[str] = None


class EnrollmentSchema(BaseModel):
    id: Optional[UUID] = None
    institution_id: Optional[UUID] = None
    institution_name_manual: Optional[str] = None
    institution_country: Optional[str] = "US"
    institution_city: Optional[str] = None
    enrollment_type: str  # secondary, community_college, undergraduate, technical_college, university, graduate
    enrollment_status: str = "current"
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    expected_graduation: Optional[date] = None
    degree_type: Optional[str] = None
    major: Optional[str] = None
    academic_standing: Optional[str] = None
    cumulative_gpa: Optional[float] = None
    gpa_scale: Optional[float] = None
    grading_scale_type: Optional[str] = None
    reported_gpa_value: Optional[str] = None
    total_credits_attempted: Optional[float] = None
    total_credits_earned: Optional[float] = None
    class_rank: Optional[int] = None
    class_size: Optional[int] = None
    is_current_institution: bool = False
    display_order: int = 0
    courses: List[CourseSchema] = []

    @field_validator(
        "cumulative_gpa",
        "gpa_scale",
        "total_credits_attempted",
        "total_credits_earned",
        mode="before",
    )
    @classmethod
    def coerce_enr_floats(cls, v):
        return float(v) if v is not None else None

    model_config = ConfigDict(from_attributes=True)


class EnrollmentUpdateSchema(BaseModel):
    institution_id: Optional[UUID] = None
    institution_name_manual: Optional[str] = None
    institution_country: Optional[str] = None
    institution_city: Optional[str] = None
    enrollment_type: Optional[str] = None
    enrollment_status: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    expected_graduation: Optional[date] = None
    degree_type: Optional[str] = None
    major: Optional[str] = None
    academic_standing: Optional[str] = None
    cumulative_gpa: Optional[float] = None
    gpa_scale: Optional[float] = None
    grading_scale_type: Optional[str] = None
    reported_gpa_value: Optional[str] = None
    total_credits_attempted: Optional[float] = None
    total_credits_earned: Optional[float] = None
    class_rank: Optional[int] = None
    class_size: Optional[int] = None
    is_current_institution: Optional[bool] = None
    display_order: Optional[int] = None


class ExtracurricularActivitySchema(BaseModel):
    id: Optional[UUID] = None
    category: str  # clubs, volunteering, employment, research, sports, entrepreneurship, community_service, independent_projects, leadership
    activity_name: str
    organization: Optional[str] = None
    role_title: Optional[str] = None
    description: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    is_current: bool = False
    hours_per_week: Optional[int] = None
    weeks_per_year: Optional[int] = None
    achievements: Optional[str] = None
    leadership_responsibilities: Optional[str] = None
    display_order: int = 0

    model_config = ConfigDict(from_attributes=True)


class ExtracurricularActivityUpdateSchema(BaseModel):
    category: Optional[str] = None
    activity_name: Optional[str] = None
    organization: Optional[str] = None
    role_title: Optional[str] = None
    description: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    is_current: Optional[bool] = None
    hours_per_week: Optional[int] = None
    weeks_per_year: Optional[int] = None
    achievements: Optional[str] = None
    leadership_responsibilities: Optional[str] = None
    display_order: Optional[int] = None


class ActivityReorderRequest(BaseModel):
    ordered_ids: List[UUID] = Field(..., min_length=1)


class StandardizedTestSchema(BaseModel):
    id: Optional[UUID] = None
    test_type: str  # SAT, ACT, TOEFL, IELTS, Duolingo, DELF, DALF, TFI, IB, AP, Baccalaureat, Other
    test_name: Optional[str] = None
    test_date: Optional[date] = None
    planned_test_date: Optional[date] = None
    is_planned: bool = False
    total_score: Optional[str] = None
    section_scores: Optional[Dict[str, Any]] = None
    score_reporting_status: str = "self_reported"

    model_config = ConfigDict(from_attributes=True)


class StandardizedTestUpdateSchema(BaseModel):
    test_type: Optional[str] = None
    test_name: Optional[str] = None
    test_date: Optional[date] = None
    planned_test_date: Optional[date] = None
    is_planned: Optional[bool] = None
    total_score: Optional[str] = None
    section_scores: Optional[Dict[str, Any]] = None
    score_reporting_status: Optional[str] = None


class StudentAwardSchema(BaseModel):
    id: Optional[UUID] = None
    award_name: str = Field(..., min_length=1, max_length=300)
    issuing_organization: Optional[str] = None
    date_received: Optional[date] = None
    description: Optional[str] = None
    recognition_level: str = "school"  # school | regional | national | international | institutional
    supporting_document_reference: Optional[str] = None
    display_order: int = 0

    model_config = ConfigDict(from_attributes=True)


class StudentAwardUpdateSchema(BaseModel):
    award_name: Optional[str] = Field(None, min_length=1, max_length=300)
    issuing_organization: Optional[str] = None
    date_received: Optional[date] = None
    description: Optional[str] = None
    recognition_level: Optional[str] = None
    supporting_document_reference: Optional[str] = None
    display_order: Optional[int] = None


class FirstYearProfileSchema(BaseModel):
    id: Optional[UUID] = None
    profile_id: Optional[UUID] = None
    secondary_school_name: Optional[str] = None
    secondary_school_country: Optional[str] = None
    secondary_school_city: Optional[str] = None
    graduation_status: Optional[str] = "currently_enrolled"
    graduation_date: Optional[date] = None
    actual_graduation_date: Optional[date] = None
    high_school_curriculum: Optional[str] = None
    examination_system: Optional[str] = None
    grading_scale_type: Optional[str] = "scale_20"
    grading_scale_label: Optional[str] = None
    reported_grade_value: Optional[str] = None
    predicted_or_final_results: Optional[str] = None
    secondary_gpa: Optional[float] = None
    secondary_gpa_scale: Optional[float] = None
    subject_grades: List[Dict[str, Any]] = []
    education_system_details: Dict[str, Any] = Field(default_factory=dict)
    grade_verification_status: str = "self_reported"
    class_rank: Optional[int] = None
    class_size: Optional[int] = None
    transcript_availability: Optional[str] = "unofficial_ready"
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
    graduation_status: Optional[str] = None
    graduation_date: Optional[date] = None
    actual_graduation_date: Optional[date] = None
    high_school_curriculum: Optional[str] = None
    examination_system: Optional[str] = None
    grading_scale_type: Optional[str] = None
    grading_scale_label: Optional[str] = None
    reported_grade_value: Optional[str] = None
    predicted_or_final_results: Optional[str] = None
    secondary_gpa: Optional[float] = None
    secondary_gpa_scale: Optional[float] = None
    subject_grades: Optional[List[Dict[str, Any]]] = None
    education_system_details: Optional[Dict[str, Any]] = None
    grade_verification_status: Optional[str] = None
    class_rank: Optional[int] = None
    class_size: Optional[int] = None
    transcript_availability: Optional[str] = None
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
    grading_scale_type: Optional[str] = "scale_4"
    grading_scale_label: Optional[str] = None
    reported_gpa_value: Optional[str] = None
    cumulative_college_gpa: Optional[float] = None
    gpa_scale: Optional[float] = None
    subject_grades: List[Dict[str, Any]] = []
    education_system_details: Dict[str, Any] = Field(default_factory=dict)
    grade_verification_status: str = "self_reported"
    earned_credits: Optional[float] = 0.0
    credits_in_progress: Optional[float] = None
    credits_attempted: Optional[float] = None
    credit_system: Optional[str] = "semester_hours"
    academic_honors: Optional[str] = None
    probation_disclosed: Optional[bool] = None
    probation_explanation: Optional[str] = None
    expected_graduation_date: Optional[date] = None
    most_recent_term: Optional[str] = None
    desired_transferable_credits: Optional[float] = None
    import_coursework_later: bool = False
    coursework_entry_status: str = "not_entered"
    intended_transfer_major: Optional[str] = None
    transcript_status: Optional[str] = "pending"
    syllabus_status: Optional[str] = "not_started"

    @field_validator("previous_institutions", mode="before")
    @classmethod
    def coerce_prev_insts(cls, v):
        return v if isinstance(v, list) else []

    @field_validator(
        "cumulative_college_gpa",
        "gpa_scale",
        "earned_credits",
        "credits_in_progress",
        "credits_attempted",
        "desired_transferable_credits",
        mode="before",
    )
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
    grading_scale_type: Optional[str] = None
    grading_scale_label: Optional[str] = None
    reported_gpa_value: Optional[str] = None
    cumulative_college_gpa: Optional[float] = None
    gpa_scale: Optional[float] = None
    subject_grades: Optional[List[Dict[str, Any]]] = None
    education_system_details: Optional[Dict[str, Any]] = None
    grade_verification_status: Optional[str] = None
    earned_credits: Optional[float] = None
    credits_in_progress: Optional[float] = None
    credits_attempted: Optional[float] = None
    credit_system: Optional[str] = None
    academic_honors: Optional[str] = None
    probation_disclosed: Optional[bool] = None
    probation_explanation: Optional[str] = None
    expected_graduation_date: Optional[date] = None
    most_recent_term: Optional[str] = None
    desired_transferable_credits: Optional[float] = None
    import_coursework_later: Optional[bool] = None
    coursework_entry_status: Optional[str] = None
    intended_transfer_major: Optional[str] = None
    transcript_status: Optional[str] = None
    syllabus_status: Optional[str] = None


class ProfileSectionCompletionSchema(BaseModel):
    section_key: str
    title_key: str
    title_default: str
    step_number: int
    status: str  # complete | incomplete | optional
    is_mandatory_for_onboarding: bool
    completion_percentage: int
    required_fields: List[str] = []
    completed_required_fields: List[str] = []
    missing_required_fields: List[str] = []
    optional_fields: List[str] = []
    completed_optional_fields: List[str] = []
    validation_errors: List[str] = []
    last_updated_at: Optional[str] = None


class MissingRequiredFieldItem(BaseModel):
    section_key: str
    step_number: int
    field: str
    message_key: str
    message_default: str


class ProfileCompletionReportSchema(BaseModel):
    pathway: str
    overall_percentage: int
    onboarding_status: str
    onboarding_current_step: int
    onboarding_completed_at: Optional[datetime] = None
    can_complete_onboarding: bool
    mandatory_missing_count: int
    missing_required_fields: List[MissingRequiredFieldItem] = []
    sections: List[ProfileSectionCompletionSchema] = []
    recommended_next_action_key: str
    recommended_next_action_default: str
    recommended_next_step_number: int
    profile_version: int = 1
    last_saved_at: Optional[datetime] = None
    activities_status: str = "not_specified"
    coursework_entry_status: Optional[str] = None
    credit_evaluation_ready: Optional[bool] = None
    credit_evaluation_readiness_note: Optional[str] = None


class OnboardingSectionAutosaveRequest(BaseModel):
    expected_version: Optional[int] = None
    current_step: Optional[int] = None
    data: Dict[str, Any] = Field(default_factory=dict)


class OnboardingCompleteRequest(BaseModel):
    expected_version: Optional[int] = None


class ApproveApplicationProfileSnapshotRequest(BaseModel):
    sections: Optional[List[str]] = None
    confirm_approval: bool = True


class ApplicationProfileSnapshotResponse(BaseModel):
    application_id: UUID
    applicant_type: str
    has_approved_snapshot: bool
    is_locked: bool
    profile_snapshot_version: Optional[int] = None
    profile_snapshot_approved_at: Optional[datetime] = None
    current_master_profile_version: int
    has_unapproved_master_changes: bool
    approved_snapshot: Optional[Dict[str, Any]] = None
    snapshot_history_count: int = 0
    snapshot_history: List[Dict[str, Any]] = []
    master_preview: Dict[str, Any]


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
    applicant_type: str = "undecided"
    intended_major: Optional[str] = None
    is_major_undecided: bool = False
    intended_degree_level: Optional[str] = "bachelors"
    intended_enrollment_term: Optional[str] = None
    intended_enrollment_year: Optional[int] = None
    secondary_interests: List[str] = []
    preferred_countries: List[str] = []
    preferred_universities: List[Dict[str, Any]] = []
    preferred_instruction_language: Optional[str] = None
    languages_spoken: List[Dict[str, Any]] = []
    personal_background: Optional[str] = None
    additional_information: Dict[str, Any] = Field(default_factory=dict)
    testing_status: str = "not_specified"
    activities_status: str = "not_specified"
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
    is_major_undecided: Optional[bool] = None
    intended_degree_level: Optional[str] = None
    intended_enrollment_term: Optional[str] = None
    intended_enrollment_year: Optional[int] = None
    secondary_interests: Optional[List[str]] = None
    preferred_countries: Optional[List[str]] = None
    preferred_universities: Optional[List[Dict[str, Any]]] = None
    preferred_instruction_language: Optional[str] = None
    languages_spoken: Optional[List[Dict[str, Any]]] = None
    personal_background: Optional[str] = None
    additional_information: Optional[Dict[str, Any]] = None
    testing_status: Optional[str] = None
    activities_status: Optional[str] = None
    financial_aid_interest: Optional[str] = None
    annual_budget_amount: Optional[float] = None
    annual_budget_currency: Optional[str] = None
    onboarding_current_step: Optional[int] = None
    expected_version: Optional[int] = None
    profile_completion_pct: Optional[int] = None


class StudentProfileResponse(BaseModel):
    id: UUID
    user_id: UUID
    user_email: Optional[str] = None
    preferred_language: Optional[str] = None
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
    is_major_undecided: bool = False
    intended_degree_level: Optional[str] = "bachelors"
    intended_enrollment_term: Optional[str] = None
    intended_enrollment_year: Optional[int] = None
    secondary_interests: List[str] = []
    preferred_countries: List[str] = []
    preferred_universities: List[Dict[str, Any]] = []
    preferred_instruction_language: Optional[str] = None
    languages_spoken: List[Dict[str, Any]] = []
    personal_background: Optional[str] = None
    additional_information: Dict[str, Any] = Field(default_factory=dict)
    testing_status: str = "not_specified"
    activities_status: str = "not_specified"
    financial_aid_interest: Optional[str] = None
    annual_budget_amount: Optional[float] = None
    annual_budget_currency: Optional[str] = "USD"
    profile_completion_pct: int
    onboarding_status: str = "not_started"
    onboarding_current_step: int = 1
    onboarding_completed_at: Optional[datetime] = None
    section_timestamps: Dict[str, Any] = Field(default_factory=dict)
    profile_version: int = 1
    created_at: datetime
    updated_at: datetime
    citizenships: List[CitizenshipSchema] = []
    enrollments: List[EnrollmentSchema] = []
    extracurriculars: List[ExtracurricularActivitySchema] = []
    standardized_tests: List[StandardizedTestSchema] = []
    awards: List[StudentAwardSchema] = []
    first_year_profile: Optional[FirstYearProfileSchema] = None
    transfer_profile: Optional[TransferProfileSchema] = None
    completion_report: Optional[ProfileCompletionReportSchema] = None

    @field_validator(
        "secondary_interests",
        "preferred_countries",
        "preferred_universities",
        "languages_spoken",
        mode="before",
    )
    @classmethod
    def coerce_json_lists(cls, v):
        return v if isinstance(v, list) else []

    @field_validator("additional_information", "section_timestamps", mode="before")
    @classmethod
    def coerce_json_dicts(cls, v):
        return v if isinstance(v, dict) else {}

    @field_validator("annual_budget_amount", mode="before")
    @classmethod
    def coerce_budget(cls, v):
        return float(v) if v is not None else None

    model_config = ConfigDict(from_attributes=True)
