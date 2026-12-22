from datetime import date, datetime
from typing import Any, Dict, List, Optional
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field


# --- Stage 3: Saved Universities ---
class SavedInstitutionCreate(BaseModel):
    institution_id: UUID
    priority_tier: str = "interested"  # interested | reach | target | likely
    notes: Optional[str] = None


class SavedInstitutionResponse(BaseModel):
    id: UUID
    institution_id: UUID
    official_name: str
    country_code: str
    city: Optional[str] = None
    state_province: Optional[str] = None
    institution_type: str
    is_verified: bool = True
    priority_tier: str
    notes: Optional[str] = None
    created_at: datetime


# --- Stage 6: Reusable & University-Specific Questions ---
class QuestionPromptWithResponseSchema(BaseModel):
    prompt_id: UUID
    institution_id: Optional[UUID] = None
    institution_name: Optional[str] = None
    question_key: str
    scope: str  # shared | institution_specific
    applicant_type: str
    category: str
    input_type: str
    prompt_text: str
    prompt_translations: Dict[str, str] = {}
    options_json: List[Any] = []
    word_limit: Optional[int] = None
    char_limit: Optional[int] = None
    is_required: bool = True
    verification_status: str
    shared_response_text: Optional[str] = None
    shared_response_json: Optional[Any] = None
    application_response_text: Optional[str] = None
    application_response_json: Optional[Any] = None
    effective_response_text: Optional[str] = None
    effective_response_json: Optional[Any] = None
    is_reused_from_shared: bool = False
    has_application_override: bool = False
    status: str = "pending"  # pending | draft | completed


class SaveQuestionResponseRequest(BaseModel):
    question_key: str
    prompt_id: Optional[UUID] = None
    application_id: Optional[UUID] = None
    response_text: Optional[str] = None
    response_json: Optional[Any] = None
    save_as_shared: bool = False
    status: str = "completed"


# --- Stage 7: Dedicated Essay Workspace ---
class EssayCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=300)
    essay_type: str = "personal_statement"
    prompt_text: Optional[str] = None
    body_text: str = ""
    application_id: Optional[UUID] = None
    word_limit: Optional[int] = None
    char_limit: Optional[int] = None
    status: str = "draft"


class EssayUpdateRequest(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=300)
    essay_type: Optional[str] = None
    prompt_text: Optional[str] = None
    body_text: Optional[str] = None
    application_id: Optional[UUID] = None
    word_limit: Optional[int] = None
    char_limit: Optional[int] = None
    status: Optional[str] = None


class EssayDuplicateRequest(BaseModel):
    target_application_id: Optional[UUID] = None
    new_title: Optional[str] = None


class EssayResponseSchema(BaseModel):
    id: UUID
    profile_id: UUID
    application_id: Optional[UUID] = None
    institution_name: Optional[str] = None
    parent_essay_id: Optional[UUID] = None
    essay_type: str
    title: str
    prompt_text: Optional[str] = None
    body_text: str
    word_count: int
    char_count: int
    word_limit: Optional[int] = None
    char_limit: Optional[int] = None
    over_word_limit: bool = False
    over_char_limit: bool = False
    status: str
    required_by_applications: List[Dict[str, str]] = []
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# --- Stage 8: Honest Recommendation Management ---
class RecommenderCreateRequest(BaseModel):
    recommender_type: str = "teacher"
    full_name: str = Field(..., min_length=1, max_length=200)
    title_or_subject: Optional[str] = None
    institution_or_organization: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    relationship_description: Optional[str] = None
    years_known: Optional[int] = None
    notes: Optional[str] = None


class RecommenderUpdateRequest(BaseModel):
    recommender_type: Optional[str] = None
    full_name: Optional[str] = None
    title_or_subject: Optional[str] = None
    institution_or_organization: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    relationship_description: Optional[str] = None
    years_known: Optional[int] = None
    notes: Optional[str] = None


class RecommenderResponseSchema(BaseModel):
    id: UUID
    recommender_type: str
    full_name: str
    title_or_subject: Optional[str] = None
    institution_or_organization: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    relationship_description: Optional[str] = None
    years_known: Optional[int] = None
    notes: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ApplicationRecommendationCreateRequest(BaseModel):
    application_id: UUID
    recommender_id: UUID
    requirement_role: str = "academic_teacher"
    status: str = "planned"  # planned | invited_externally | in_progress | submitted_to_portal | waived
    submission_instructions: Optional[str] = None
    notes: Optional[str] = None


class ApplicationRecommendationUpdateRequest(BaseModel):
    requirement_role: Optional[str] = None
    status: Optional[str] = None
    submission_instructions: Optional[str] = None
    notes: Optional[str] = None


class ApplicationRecommendationResponseSchema(BaseModel):
    id: UUID
    application_id: UUID
    institution_name: Optional[str] = None
    recommender_id: UUID
    recommender_name: str
    recommender_type: str
    recommender_email: Optional[str] = None
    requirement_role: str
    status: str
    delivery_mode: str
    submission_instructions: Optional[str] = None
    notes: Optional[str] = None
    updated_at: datetime


# --- Stage 9: Cross-Application Document Metadata Checklist ---
class DocumentRecordCreateRequest(BaseModel):
    document_category: str
    title: str = Field(..., min_length=1, max_length=300)
    issuing_institution: Optional[str] = None
    country_code: Optional[str] = None
    document_language: Optional[str] = None
    needs_certified_translation: bool = False
    needs_credential_evaluation: bool = False
    readiness_status: str = "needed"  # needed | requested_from_school | ready_offline | uploaded_to_portal
    expiration_or_due_date: Optional[date] = None
    notes: Optional[str] = None
    link_application_ids: List[UUID] = []


class DocumentRecordUpdateRequest(BaseModel):
    document_category: Optional[str] = None
    title: Optional[str] = None
    issuing_institution: Optional[str] = None
    country_code: Optional[str] = None
    document_language: Optional[str] = None
    needs_certified_translation: Optional[bool] = None
    needs_credential_evaluation: Optional[bool] = None
    readiness_status: Optional[str] = None
    expiration_or_due_date: Optional[date] = None
    notes: Optional[str] = None


class DocumentLinkCreateRequest(BaseModel):
    document_record_id: UUID
    application_id: UUID
    requirement_status_id: Optional[UUID] = None
    portal_submission_status: str = "pending"


class DocumentRecordResponseSchema(BaseModel):
    id: UUID
    document_category: str
    title: str
    issuing_institution: Optional[str] = None
    country_code: Optional[str] = None
    document_language: Optional[str] = None
    needs_certified_translation: bool
    needs_credential_evaluation: bool
    readiness_status: str
    expiration_or_due_date: Optional[date] = None
    notes: Optional[str] = None
    linked_applications: List[Dict[str, Any]] = []
    updated_at: datetime


# --- Stage 10: Centralized Deadlines Calendar & List ---
class UnifiedDeadlineEventSchema(BaseModel):
    id: str
    source_kind: str  # university_deadline | scholarship_deadline | document_deadline | unverified_placeholder
    application_id: Optional[str] = None
    institution_id: Optional[str] = None
    institution_name: str
    country_code: Optional[str] = None
    title: str
    deadline_type: str
    intake_term: Optional[str] = None
    deadline_date: Optional[str] = None
    timezone: Optional[str] = None
    days_remaining: Optional[int] = None
    status_bucket: str  # upcoming | urgent | overdue | rolling | not_verified
    verification_status: str  # verified | student_tracked | not_verified
    source_name: Optional[str] = None
    source_url: Optional[str] = None
    notes: Optional[str] = None


# --- Stage 11: Application Readiness Review ---
class ApplicationReadinessReviewSchema(BaseModel):
    application_id: UUID
    institution_id: UUID
    institution_name: str
    country_code: str
    applicant_type: str
    intended_major: Optional[str] = None
    intended_term: Optional[str] = None
    status: str
    overall_readiness_pct: int
    is_ready_for_portal_handoff: bool
    completed_requirements: List[Dict[str, Any]] = []
    missing_requirements: List[Dict[str, Any]] = []
    questions_completed: int = 0
    questions_total: int = 0
    incomplete_questions: List[str] = []
    essays_linked: int = 0
    incomplete_essays: List[Dict[str, Any]] = []
    documents_linked: int = 0
    missing_documents: List[str] = []
    recommendations_summary: List[Dict[str, Any]] = []
    deadlines: List[Dict[str, Any]] = []
    portal_status: str
    destination_domain: Optional[str] = None
    portal_url: Optional[str] = None
    admissions_website: Optional[str] = None
    fallback_message: Optional[str] = None
    warnings: List[str] = []
