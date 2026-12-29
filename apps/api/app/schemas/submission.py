"""
Pydantic Schemas for Native Application Builder, Dynamic Question Engine,
Confidential Recommender Portal, University Submission Integration Registry,
and Provider-Independent Application Submission Lifecycle (Parts B–G).
"""

from datetime import date, datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ConditionalRuleSchema(BaseModel):
    depends_on_key: str
    operator: str = "equals"  # equals | not_equals | in | truthy
    value: Any = None


class BuilderDynamicQuestionSchema(BaseModel):
    prompt_id: UUID
    institution_id: Optional[UUID] = None
    question_key: str
    scope: str
    section_key: str = "university_questions"
    applicant_type: str
    category: str
    input_type: str
    # text | short_answer | long_text | long_essay | single_choice | multiple_choice | yes_no | multi_select | date | number | file_attachment
    prompt_text: str
    prompt_translations: Dict[str, str] = {}
    help_text: Optional[str] = None
    options_json: List[Any] = []
    word_limit: Optional[int] = None
    char_limit: Optional[int] = None
    is_required: bool = True
    allow_reuse: bool = True
    conditional_rule: Optional[Dict[str, Any]] = None
    is_currently_visible: bool = True
    verification_status: str = "general_guideline"
    source_url: Optional[str] = None

    effective_response_text: Optional[str] = None
    effective_response_json: Optional[Any] = None
    document_record_id: Optional[UUID] = None
    has_shared_saved_answer: bool = False
    shared_answer_preview: Optional[str] = None
    is_reused_from_shared: bool = False
    response_status: str = "empty"  # empty | draft | completed


class UniversityIntegrationSchema(BaseModel):
    id: Optional[UUID] = None
    institution_id: UUID
    official_institution_name: str
    country_code: Optional[str] = None
    supported_applicant_pathways: List[str] = ["first_year", "transfer"]
    submission_method: str = "external_portal"
    integration_provider: str = "external_portal"
    integration_status: str = "not_integrated"
    official_source_name: Optional[str] = None
    official_source_url: Optional[str] = None
    authorization_status: str = "none"
    authorization_reference: Optional[str] = None
    has_configured_credentials: bool = False
    direct_native_submission_enabled: bool = False
    last_verified_at: Optional[datetime] = None
    supported_application_fields: List[str] = []
    supported_attachments: List[str] = []
    supports_status_tracking: bool = False
    supports_cancellation: bool = False
    notes: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class UniversityIntegrationAdminUpsertRequest(BaseModel):
    supported_applicant_pathways: List[str] = Field(default_factory=lambda: ["first_year", "transfer"])
    submission_method: str = "external_portal"
    integration_provider: str = "external_portal"
    integration_status: str = "not_integrated"
    official_source_name: Optional[str] = None
    official_source_url: Optional[str] = None
    authorization_status: str = "none"
    authorization_reference: Optional[str] = None
    credential_env_key: Optional[str] = None
    endpoint_url: Optional[str] = None
    supported_application_fields: List[str] = Field(default_factory=list)
    supported_attachments: List[str] = Field(default_factory=list)
    supports_status_tracking: bool = False
    supports_cancellation: bool = False
    notes: Optional[str] = None


class BuilderValidationIssue(BaseModel):
    section: str
    field: str
    severity: str = "blocking"  # blocking | warning
    message: str


class BuilderValidationReport(BaseModel):
    application_id: UUID
    applicant_type: str
    is_valid_for_review: bool
    is_ready_to_submit: bool
    student_confirmed_review: bool
    completion_pct: int
    section_status: Dict[str, str]  # completed | incomplete | attention
    blocking_issues: List[BuilderValidationIssue] = []
    warnings: List[BuilderValidationIssue] = []


class BuilderQuestionAnswerInput(BaseModel):
    prompt_id: Optional[UUID] = None
    question_key: str
    response_text: Optional[str] = None
    response_json: Optional[Any] = None
    document_record_id: Optional[UUID] = None
    save_to_shared_profile: bool = False
    reuse_shared_answer: bool = False


class BuilderDraftPatchRequest(BaseModel):
    # Section 1: Personal Information
    personal_info: Optional[Dict[str, Any]] = None
    # Section 2: Pathway-specific educational history
    first_year_education: Optional[Dict[str, Any]] = None
    transfer_education: Optional[Dict[str, Any]] = None
    # Section 3: Academic Interests & Program Options
    academic_interests: Optional[Dict[str, Any]] = None
    # Section 8: Dynamic question answers
    question_answers: Optional[List[BuilderQuestionAnswerInput]] = None
    # Optional application-level notes
    notes: Optional[str] = None


class BuilderConfirmReviewRequest(BaseModel):
    confirm_answers_accurate: bool = Field(..., description="Explicit student confirmation of reviewed answers")


class RecommenderInviteRequest(BaseModel):
    is_confidential: bool = True
    student_waived_right_of_access: bool = True
    custom_note: Optional[str] = Field(None, max_length=1000)


class RecommenderInviteResponse(BaseModel):
    recommendation_id: UUID
    application_id: UUID
    recommender_name: str
    recommender_email: Optional[str] = None
    is_confidential: bool
    student_waived_right_of_access: bool
    status: str
    portal_path: str
    expires_at: datetime
    email_dispatched: bool
    delivery_notice: str


class RecommenderPortalPublicView(BaseModel):
    recommendation_id: UUID
    student_display_name: str
    institution_name: str
    applicant_pathway: str
    requirement_role: str
    recommender_name: str
    recommender_title: Optional[str] = None
    is_confidential: bool
    student_waived_right_of_access: bool
    already_submitted: bool
    submitted_at: Optional[datetime] = None
    submission_instructions: Optional[str] = None


class RecommenderPortalSubmitRequest(BaseModel):
    letter_text: str = Field(..., min_length=40, max_length=25000)
    recommender_signature: str = Field(..., min_length=2, max_length=200)
    confirm_original_authorship: bool = True


class ApplicationSubmitRequest(BaseModel):
    idempotency_key: str = Field(..., min_length=8, max_length=128)
    submission_mode: str = Field(
        "auto",
        description="auto (uses active authorized integration or prepares external portal handoff) | native | external_handoff",
    )
    confirm_submission_consent: bool = False
    applicant_pathway_assertion: Optional[str] = None


class ExternalSelfReportSubmitRequest(BaseModel):
    external_confirmation_number: Optional[str] = Field(None, max_length=120)
    submitted_via: Optional[str] = Field(None, max_length=120)
    note: Optional[str] = Field(None, max_length=1000)
    confirm_snapshot_lock: Optional[bool] = None


class SubmissionAttemptSchema(BaseModel):
    id: UUID
    application_id: UUID
    institution_id: UUID
    applicant_type: str
    provider_category: str
    provider_name: str
    idempotency_key: str
    result_status: str
    provider_reference: Optional[str] = None
    error_classification: Optional[str] = None
    error_message: Optional[str] = None
    payload_sha256: Optional[str] = None
    confirmation_details: Dict[str, Any] = {}
    consent_confirmed: bool = False
    attempted_at: datetime
    completed_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class SubmissionReceiptSchema(BaseModel):
    id: UUID
    application_id: UUID
    attempt_id: Optional[UUID] = None
    institution_id: UUID
    institution_name: Optional[str] = None
    applicant_type: str
    receipt_number: str
    submission_channel: str
    status_label: str
    provider_category: str
    provider_reference: Optional[str] = None
    external_portal_url: Optional[str] = None
    reentry_fields_required: List[str] = []
    sections_summary: Dict[str, Any] = {}
    issued_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ApplicationSubmitResponse(BaseModel):
    application_id: UUID
    application_status: str
    status_display_label: str
    submitted_natively: bool
    external_handoff_only: bool
    idempotent_replay: bool = False
    attempt: SubmissionAttemptSchema
    receipt: Optional[SubmissionReceiptSchema] = None
    message: str
