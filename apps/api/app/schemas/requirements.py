from datetime import date, datetime
from typing import Any, Dict, List, Optional
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field


class RequirementConditionSchema(BaseModel):
    id: UUID
    condition_type: str
    condition_field: str
    condition_operator: str
    condition_value: Any
    result_importance: str
    explanation: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class RequirementSourceSchema(BaseModel):
    id: UUID
    institution_id: Optional[UUID] = None
    country_code: Optional[str] = None
    source_title: str
    official_source_url: str
    publishing_institution: str
    evidence_summary: Optional[str] = None
    source_type: str = "official_website"
    verification_status: str
    retrieved_at: Optional[datetime] = None
    verified_at: Optional[datetime] = None
    reviewer_name: Optional[str] = None
    reviewer_notes: Optional[str] = None
    expires_at: Optional[datetime] = None
    supported_requirements_count: int = 0

    model_config = ConfigDict(from_attributes=True)


class InstitutionApplicationFeeSchema(BaseModel):
    id: UUID
    institution_id: UUID
    country_code: Optional[str] = None
    applicant_pathway: str
    applicant_classification: str = "all"
    degree_level: str = "undergraduate"
    program_name_filter: Optional[str] = None
    academic_year: str
    intake_term: Optional[str] = None
    application_cycle: Optional[str] = None
    fee_amount: Optional[float] = None
    fee_currency: Optional[str] = None
    is_free_application: bool = False
    fee_waiver_available: Optional[bool] = None
    fee_waiver_eligibility_notes: Optional[str] = None
    payment_notes: Optional[str] = None
    source_id: Optional[UUID] = None
    official_source_url: str
    source_title: str
    publishing_institution: str
    verification_status: str
    retrieved_at: Optional[datetime] = None
    verified_at: Optional[datetime] = None
    reviewer_name: Optional[str] = None
    expires_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class InstitutionRequirementSchema(BaseModel):
    id: UUID
    institution_id: UUID
    country_code: Optional[str] = None
    program_id: Optional[UUID] = None
    program_name_filter: Optional[str] = None
    cip_code: Optional[str] = None
    requirement_category: str = "additional_institution_specific"
    degree_level: str = "undergraduate"
    degree_name: Optional[str] = None
    applicant_type: str
    applicant_classification: str = "all"
    importance: str
    requirement_type: str
    requirement_subtype: Optional[str] = None
    category: str
    title: str
    description: Optional[str] = None
    institution_specific_notes: Optional[str] = None
    evidence_summary: Optional[str] = None
    quantity: Optional[int] = 1
    minimum_value: Optional[str] = None
    maximum_value: Optional[str] = None
    fee_amount: Optional[float] = None
    fee_currency: Optional[str] = None
    fee_waiver_available: Optional[bool] = None
    fee_waiver_eligibility_notes: Optional[str] = None
    academic_year: str
    intake_term: Optional[str] = None
    application_cycle: Optional[str] = None
    rule_config: Dict[str, Any] = Field(default_factory=dict)
    source_id: Optional[UUID] = None
    source_name: str
    source_type: str
    source_url: str
    retrieved_at: Optional[datetime] = None
    verified_at: Optional[datetime] = None
    reviewer_name: Optional[str] = None
    expires_at: Optional[datetime] = None
    confidence_level: str
    verification_status: str
    conditions: List[RequirementConditionSchema] = Field(default_factory=list)


class DeadlineSchema(BaseModel):
    id: UUID
    institution_id: UUID
    program_name_filter: Optional[str] = None
    applicant_type: str
    applicant_classification: str = "all"
    degree_level: str = "undergraduate"
    deadline_type: str
    intake_term: str
    intake_date: Optional[date] = None
    application_cycle: Optional[str] = None
    is_rolling: bool = False
    deadline_date: Optional[date] = None
    deadline_time: Optional[str] = None
    timezone: Optional[str] = None
    is_firm: bool
    notification_date: Optional[date] = None
    academic_year: str
    notes: Optional[str] = None
    days_remaining: Optional[int] = None
    is_past: Optional[bool] = None
    source_id: Optional[UUID] = None
    source_name: str
    source_url: str
    retrieved_at: Optional[datetime] = None
    verified_at: Optional[datetime] = None
    reviewer_name: Optional[str] = None
    expires_at: Optional[datetime] = None
    verification_status: str
    confidence_level: str

    model_config = ConfigDict(from_attributes=True)


class CountryQualificationSchema(BaseModel):
    id: UUID
    country_code: str
    system_code: Optional[str] = None
    qualification_name: str
    qualification_type: str
    grading_scale: Optional[str] = None
    passing_threshold: Optional[str] = None
    equivalency_notes: Optional[str] = None
    recognition_rules: Dict[str, Any] = Field(default_factory=dict)
    education_stages: List[str] = Field(default_factory=list)
    grading_details: Dict[str, Any] = Field(default_factory=dict)
    requires_manual_institutional_evaluation: bool = False
    source_name: str
    source_url: str
    verified_at: Optional[datetime] = None
    verification_status: str

    model_config = ConfigDict(from_attributes=True)


class InstitutionAdmissionsSummarySchema(BaseModel):
    institution_id: UUID
    official_name: str
    country_code: str
    academic_year: str
    has_verified_requirements: bool
    has_researched_requirements: bool = False
    most_recent_verification_at: Optional[datetime] = None
    coverage_notice: Optional[str] = None
    admissions_website: Optional[str] = None
    application_portal_url: Optional[str] = None
    net_price_calculator_url: Optional[str] = None
    open_admissions: Optional[bool] = None
    undergrad_application_fee: Optional[float] = None
    requirements: List[InstitutionRequirementSchema] = Field(default_factory=list)
    deadlines: List[DeadlineSchema] = Field(default_factory=list)
    application_fees: List[InstitutionApplicationFeeSchema] = Field(default_factory=list)
    sources: List[RequirementSourceSchema] = Field(default_factory=list)
    country_qualifications: List[CountryQualificationSchema] = Field(default_factory=list)


class InstitutionRequirementsOverviewSummarySchema(BaseModel):
    institution_id: UUID
    official_name: str
    country_code: str
    academic_year: str
    has_researched_requirements: bool
    has_verified_requirements: bool
    total_requirements: int
    verified_official_count: int
    awaiting_review_count: int
    expired_or_conflicting_count: int
    first_year_requirements_count: int
    transfer_requirements_count: int
    categories_covered: List[str] = Field(default_factory=list)
    most_recent_verification_at: Optional[datetime] = None
    coverage_notice: Optional[str] = None
    deadlines: List[DeadlineSchema] = Field(default_factory=list)
    application_fees: List[InstitutionApplicationFeeSchema] = Field(default_factory=list)
    sources: List[RequirementSourceSchema] = Field(default_factory=list)


class ChecklistItemEvaluationSchema(BaseModel):
    requirement_id: UUID
    title: str
    category: str
    requirement_category: str = "additional_institution_specific"
    requirement_type: str
    program_name_filter: Optional[str] = None
    original_importance: str
    effective_importance: str
    status: str  # completed, in_progress, pending, not_applicable, waived, needs_verification, missing
    explanation: Optional[str] = None
    minimum_value: Optional[str] = None
    maximum_value: Optional[str] = None
    satisfied_by_document_id: Optional[UUID] = None
    satisfied_by_profile_field: Optional[str] = None
    matched_evidence: List[str] = Field(default_factory=list)
    missing_items: List[str] = Field(default_factory=list)
    auto_matched: bool = False
    source_name: str
    source_url: str
    verified_at: Optional[datetime] = None
    verification_status: str


class DynamicChecklistResponseSchema(BaseModel):
    institution_id: UUID
    official_name: str
    country_code: str
    applicant_type: str
    is_international_for_target: Optional[bool] = None
    intended_major: Optional[str] = None
    academic_year: str
    has_verified_requirements: bool
    eligibility_status: str  # eligible_preliminary, in_progress, needs_information, concerns_identified, requirements_unverified
    readiness_pct: int
    summary_notice: Optional[str] = None
    completed_requirements: List[ChecklistItemEvaluationSchema] = Field(default_factory=list)
    missing_documents: List[ChecklistItemEvaluationSchema] = Field(default_factory=list)
    outstanding_prerequisites: List[ChecklistItemEvaluationSchema] = Field(default_factory=list)
    other_requirements: List[ChecklistItemEvaluationSchema] = Field(default_factory=list)
    not_applicable_requirements: List[ChecklistItemEvaluationSchema] = Field(default_factory=list)
    eligibility_concerns: List[str] = Field(default_factory=list)
    upcoming_deadlines: List[DeadlineSchema] = Field(default_factory=list)
    next_actions: List[str] = Field(default_factory=list)
    applicable_qualifications: List[CountryQualificationSchema] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Milestone 3 Student Application Requirements & Readiness Engine Schemas
# ---------------------------------------------------------------------------
class EvaluatedRequirementItemSchema(BaseModel):
    requirement_id: UUID
    institution_id: UUID
    requirement_category: str
    readiness_dimension: str
    title: str
    description: Optional[str] = None
    applicant_pathway: str
    applicant_classification: str = "all"
    degree_level: str = "undergraduate"
    degree_name: Optional[str] = None
    program_name_filter: Optional[str] = None
    academic_year: str
    intake_term: Optional[str] = None
    application_cycle: Optional[str] = None

    criticality: str  # required | optional | conditional | unknown | not_applicable
    evaluation_state: str
    # completed | missing | in_progress | awaiting_verification | manual_review_required |
    # deferred_coursework_pending | unknown | not_applicable
    reason: str
    matched_evidence: List[str] = Field(default_factory=list)
    missing_items: List[str] = Field(default_factory=list)
    minimum_value: Optional[str] = None
    maximum_value: Optional[str] = None
    quantity_required: int = 1
    quantity_satisfied: int = 0

    connected_feature: str
    connected_feature_href: str

    verification_status: str
    is_verified_official: bool
    counts_toward_readiness: bool
    source_id: Optional[UUID] = None
    source_title: str
    publishing_institution: str
    official_source_url: str
    evidence_summary: Optional[str] = None
    retrieved_at: Optional[datetime] = None
    verified_at: Optional[datetime] = None
    reviewer_name: Optional[str] = None


class InternationalQualificationEvaluationSchema(BaseModel):
    system_code: str
    system_label: str
    country_code: Optional[str] = None
    education_stage: Optional[str] = None
    curriculum_name: Optional[str] = None
    examination_system: Optional[str] = None
    grading_scale_type: Optional[str] = None
    original_grade_display: Optional[str] = None
    subject_records: List[Dict[str, Any]] = Field(default_factory=list)
    supported_stages: List[str] = Field(default_factory=list)
    policy_status: str
    # documented_direct_recognition | manual_institutional_evaluation_required |
    # credential_equivalency_evidence_missing | profile_qualification_missing
    requires_manual_evaluation: bool = False
    missing_equivalency_evidence: List[str] = Field(default_factory=list)
    explanation: str
    official_sources: List[Dict[str, str]] = Field(default_factory=list)


class ReadinessDimensionProgressSchema(BaseModel):
    dimension: str
    # academic_qualifications | documents | essays | recommendations | examinations | program_prerequisites
    mandatory_verified_total: int = 0
    mandatory_verified_completed: int = 0
    optional_total: int = 0
    unknown_or_unverified_total: int = 0
    manual_review_total: int = 0
    progress_pct: Optional[int] = None
    status: str  # completed | in_progress | missing | needs_attention | no_mandatory_items


class ApplicationReadinessReportSchema(BaseModel):
    application_id: UUID
    institution_id: UUID
    institution_name: str
    country_code: str
    program_name: Optional[str] = None
    degree_level: str = "undergraduate"
    applicant_pathway: str
    applicant_classification: str
    academic_year: str
    intake_term: Optional[str] = None

    readiness_status: str
    # not_started | needs_attention | in_progress | nearly_ready | ready_for_review | requirements_unavailable
    readiness_percentage: int = 0
    mandatory_verified_total: int = 0
    mandatory_verified_completed: int = 0
    mandatory_verified_missing: int = 0
    optional_total: int = 0
    conditional_total: int = 0
    unknown_total: int = 0
    awaiting_verification_total: int = 0
    manual_review_total: int = 0

    has_verified_requirements: bool = False
    partial_evaluation_warning: Optional[str] = None
    deferred_coursework_notice: Optional[str] = None
    is_snapshot_locked: bool = False
    evaluated_from_frozen_snapshot: bool = False
    most_recent_verification_at: Optional[datetime] = None

    non_admission_probability_disclaimer: str
    non_submission_disclaimer: str
    dimensions: List[ReadinessDimensionProgressSchema] = Field(default_factory=list)


class ApplicationRequirementsEvaluationResponseSchema(BaseModel):
    readiness: ApplicationReadinessReportSchema
    international_qualification: InternationalQualificationEvaluationSchema
    applicable_requirements: List[EvaluatedRequirementItemSchema] = Field(default_factory=list)
    mandatory_requirements: List[EvaluatedRequirementItemSchema] = Field(default_factory=list)
    optional_requirements: List[EvaluatedRequirementItemSchema] = Field(default_factory=list)
    conditional_requirements: List[EvaluatedRequirementItemSchema] = Field(default_factory=list)
    unknown_requirements: List[EvaluatedRequirementItemSchema] = Field(default_factory=list)
    completed_requirements: List[EvaluatedRequirementItemSchema] = Field(default_factory=list)
    missing_requirements: List[EvaluatedRequirementItemSchema] = Field(default_factory=list)
    awaiting_verification_requirements: List[EvaluatedRequirementItemSchema] = Field(default_factory=list)
    manual_review_requirements: List[EvaluatedRequirementItemSchema] = Field(default_factory=list)
    deadlines: List[DeadlineSchema] = Field(default_factory=list)
    application_fees: List[InstitutionApplicationFeeSchema] = Field(default_factory=list)
    sources: List[RequirementSourceSchema] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Student Issue Reporting & Admin Dashboard Schemas
# ---------------------------------------------------------------------------
class RequirementIssueReportCreateRequest(BaseModel):
    requirement_id: Optional[UUID] = None
    issue_type: str = Field(default="outdated_requirement", min_length=3, max_length=50)
    description: str = Field(..., min_length=10, max_length=3000)
    suggested_official_url: Optional[str] = Field(default=None, max_length=1000)


class RequirementIssueReportSchema(BaseModel):
    id: UUID
    application_id: Optional[UUID] = None
    institution_id: UUID
    institution_name: Optional[str] = None
    requirement_id: Optional[UUID] = None
    requirement_title: Optional[str] = None
    applicant_pathway: str
    issue_type: str
    description: str
    suggested_official_url: Optional[str] = None
    status: str
    admin_resolution_notes: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    created_at: datetime


class AdminResolveIssueReportRequest(BaseModel):
    status: str = Field(..., description="resolved | dismissed | under_review")
    admin_resolution_notes: str = Field(..., min_length=4, max_length=2000)


class RequirementChangeAuditSchema(BaseModel):
    id: UUID
    entity_type: str
    requirement_id: Optional[UUID] = None
    source_id: Optional[UUID] = None
    institution_id: Optional[UUID] = None
    action: str
    from_verification_status: Optional[str] = None
    to_verification_status: Optional[str] = None
    actor_user_id: Optional[UUID] = None
    actor_email: Optional[str] = None
    actor_role: str
    reason_or_notes: Optional[str] = None
    change_diff: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AdminSourceInputSchema(BaseModel):
    source_title: str = Field(..., min_length=3, max_length=400)
    official_source_url: str = Field(..., min_length=8, max_length=2000)
    publishing_institution: str = Field(..., min_length=2, max_length=300)
    evidence_summary: Optional[str] = Field(default=None, max_length=4000)
    source_type: str = Field(default="official_website", max_length=50)
    retrieved_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None


class AdminConditionInputSchema(BaseModel):
    condition_type: str = Field(..., min_length=2, max_length=50)
    condition_field: str = Field(..., min_length=2, max_length=100)
    condition_operator: str = Field(..., min_length=2, max_length=20)
    condition_value: Any
    result_importance: str = Field(..., min_length=2, max_length=30)
    explanation: Optional[str] = Field(default=None, max_length=1000)


class AdminRequirementCreateRequest(BaseModel):
    institution_id: UUID
    requirement_category: str = Field(..., min_length=3, max_length=60)
    title: str = Field(..., min_length=3, max_length=300)
    description: Optional[str] = Field(default=None, max_length=4000)
    institution_specific_notes: Optional[str] = Field(default=None, max_length=4000)
    applicant_pathway: str = Field(default="first_year", max_length=30)
    applicant_classification: str = Field(default="all", max_length=30)
    degree_level: str = Field(default="undergraduate", max_length=40)
    degree_name: Optional[str] = Field(default=None, max_length=120)
    program_name_filter: Optional[str] = Field(default=None, max_length=200)
    academic_year: str = Field(default="2026-2027", max_length=9)
    intake_term: Optional[str] = Field(default=None, max_length=40)
    application_cycle: Optional[str] = Field(default=None, max_length=40)
    importance: str = Field(default="required", max_length=30)  # required | optional | conditional | unknown
    quantity: int = Field(default=1, ge=1, le=20)
    minimum_value: Optional[str] = Field(default=None, max_length=120)
    maximum_value: Optional[str] = Field(default=None, max_length=120)
    fee_amount: Optional[float] = Field(default=None, ge=0)
    fee_currency: Optional[str] = Field(default=None, max_length=3)
    fee_waiver_available: Optional[bool] = None
    fee_waiver_eligibility_notes: Optional[str] = Field(default=None, max_length=1000)
    rule_config: Dict[str, Any] = Field(default_factory=dict)
    verification_status: str = Field(default="official_source_unreviewed", max_length=40)
    source: AdminSourceInputSchema
    conditions: List[AdminConditionInputSchema] = Field(default_factory=list)


class AdminRequirementPatchRequest(BaseModel):
    requirement_category: Optional[str] = Field(default=None, max_length=60)
    title: Optional[str] = Field(default=None, max_length=300)
    description: Optional[str] = Field(default=None, max_length=4000)
    institution_specific_notes: Optional[str] = Field(default=None, max_length=4000)
    applicant_pathway: Optional[str] = Field(default=None, max_length=30)
    applicant_classification: Optional[str] = Field(default=None, max_length=30)
    degree_level: Optional[str] = Field(default=None, max_length=40)
    degree_name: Optional[str] = Field(default=None, max_length=120)
    program_name_filter: Optional[str] = Field(default=None, max_length=200)
    academic_year: Optional[str] = Field(default=None, max_length=9)
    intake_term: Optional[str] = Field(default=None, max_length=40)
    application_cycle: Optional[str] = Field(default=None, max_length=40)
    importance: Optional[str] = Field(default=None, max_length=30)
    quantity: Optional[int] = Field(default=None, ge=1, le=20)
    minimum_value: Optional[str] = Field(default=None, max_length=120)
    maximum_value: Optional[str] = Field(default=None, max_length=120)
    fee_amount: Optional[float] = Field(default=None, ge=0)
    fee_currency: Optional[str] = Field(default=None, max_length=3)
    fee_waiver_available: Optional[bool] = None
    fee_waiver_eligibility_notes: Optional[str] = Field(default=None, max_length=1000)
    rule_config: Optional[Dict[str, Any]] = None
    verification_status: Optional[str] = Field(default=None, max_length=40)
    source: Optional[AdminSourceInputSchema] = None
    reason_or_notes: Optional[str] = Field(default=None, max_length=2000)


class AdminRequirementDecisionRequest(BaseModel):
    reviewer_notes: str = Field(..., min_length=3, max_length=2000)
    expires_at: Optional[datetime] = None


class AdminBulkRequirementImportRequest(BaseModel):
    items: List[AdminRequirementCreateRequest] = Field(..., min_length=1, max_length=200)
    import_notes: Optional[str] = Field(default=None, max_length=1000)


class AdminCountryCoverageMetricSchema(BaseModel):
    country_code: str
    total_catalog_institutions: int
    researched_institutions: int
    verified_institutions: int
    first_year_verified_institutions: int
    transfer_verified_institutions: int


class AdminRequirementRowSchema(BaseModel):
    id: UUID
    institution_id: UUID
    institution_name: str
    country_code: str
    requirement_category: str
    title: str
    description: Optional[str] = None
    institution_specific_notes: Optional[str] = None
    applicant_type: str
    applicant_classification: str
    degree_level: str
    degree_name: Optional[str] = None
    program_name_filter: Optional[str] = None
    academic_year: str
    intake_term: Optional[str] = None
    application_cycle: Optional[str] = None
    importance: str
    quantity: int = 1
    minimum_value: Optional[str] = None
    maximum_value: Optional[str] = None
    fee_amount: Optional[float] = None
    fee_currency: Optional[str] = None
    fee_waiver_available: Optional[bool] = None
    verification_status: str
    source_id: Optional[UUID] = None
    source_name: str
    source_url: str
    evidence_summary: Optional[str] = None
    retrieved_at: Optional[datetime] = None
    verified_at: Optional[datetime] = None
    reviewer_name: Optional[str] = None
    reviewer_notes: Optional[str] = None
    expires_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class AdminRequirementsDashboardResponseSchema(BaseModel):
    total_catalog_institutions: int
    institutions_with_researched_requirements: int
    institutions_with_verified_requirements: int
    first_year_researched_institutions: int
    first_year_verified_institutions: int
    transfer_researched_institutions: int
    transfer_verified_institutions: int
    total_requirement_records: int
    verified_official_requirements: int
    requirements_awaiting_review: int
    expired_requirements: int
    conflicting_requirements: int
    rejected_requirements: int
    missing_source_evidence_count: int
    open_student_issue_reports: int
    supported_categories: List[str] = Field(default_factory=list)
    supported_verification_statuses: List[str] = Field(default_factory=list)
    coverage_by_country: List[AdminCountryCoverageMetricSchema] = Field(default_factory=list)
    requirements: List[AdminRequirementRowSchema] = Field(default_factory=list)
    sources: List[RequirementSourceSchema] = Field(default_factory=list)
    issue_reports: List[RequirementIssueReportSchema] = Field(default_factory=list)
