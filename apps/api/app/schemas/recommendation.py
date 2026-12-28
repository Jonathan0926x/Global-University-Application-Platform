from datetime import date, datetime
from typing import List, Optional
from uuid import UUID
from pydantic import BaseModel, ConfigDict, EmailStr, Field


RECOMMENDATION_STATUSES = {
    "not_requested",
    "invitation_pending",
    "invitation_accepted",
    "in_progress",
    "submitted",
    "expired",
    "cancelled",
    "delivery_failed",
}


class EmailProviderStatusSchema(BaseModel):
    configured: bool
    provider: str
    missing_configuration: List[str]
    reason: str


class RecommenderTypeDescriptorSchema(BaseModel):
    id: str
    label_key: str
    default_label: str
    is_pathway_priority: bool = False


class RecommenderDirectoryCreateRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=200)
    email: EmailStr
    institution_or_organization: Optional[str] = Field(default=None, max_length=300)
    title_or_subject: Optional[str] = Field(default=None, max_length=200)
    recommender_type: str = Field(default="academic_teacher", max_length=40)
    relationship_description: Optional[str] = Field(default=None, max_length=300)
    institution_id: Optional[UUID] = None
    phone: Optional[str] = Field(default=None, max_length=40)
    years_known: Optional[int] = Field(default=None, ge=0, le=60)
    notes: Optional[str] = Field(default=None, max_length=2000)


class RecommenderDirectoryItemSchema(BaseModel):
    id: UUID
    recommender_type: str
    full_name: str
    email: Optional[str] = None
    institution_or_organization: Optional[str] = None
    title_or_subject: Optional[str] = None
    relationship_description: Optional[str] = None
    institution_id: Optional[UUID] = None
    institution_name: Optional[str] = None
    invitation_status: str = "not_requested"
    created_at: datetime
    last_invited_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class RecommendationStatusHistorySchema(BaseModel):
    id: UUID
    from_status: Optional[str] = None
    to_status: str
    actor_type: str
    note: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class RecommendationInvitationCreateRequest(BaseModel):
    recommender_id: UUID
    application_id: Optional[UUID] = None
    recommendation_type: str = Field(default="academic_teacher", max_length=80)
    purpose_note: Optional[str] = Field(default=None, max_length=2000)
    allow_reuse: bool = True
    is_confidential: bool = True
    student_waived_right_of_access: bool = True
    deadline_date: Optional[date] = None
    expires_in_days: int = Field(default=30, ge=1, le=90)
    send_now: bool = True


class RecommendationAssignmentSummarySchema(BaseModel):
    assignment_id: UUID
    application_id: UUID
    institution_id: UUID
    institution_name: str
    applicant_type: str
    requirement_role: str
    status: str
    deadline_date: Optional[date] = None
    days_until_deadline: Optional[int] = None
    is_confidential: bool
    allow_reuse: bool
    submitted_at: Optional[datetime] = None


class RecommendationInvitationItemSchema(BaseModel):
    id: UUID
    recommender_id: UUID
    recommender_name: str
    recommender_email: Optional[str] = None
    recommender_organization: Optional[str] = None
    recommender_title: Optional[str] = None
    recommender_relationship: Optional[str] = None
    application_id: Optional[UUID] = None
    institution_name: Optional[str] = None
    applicant_pathway: str
    recommendation_type: str
    purpose_note: Optional[str] = None
    allow_reuse: bool
    is_confidential: bool
    student_waived_right_of_access: bool
    status: str
    email_provider: Optional[str] = None
    email_delivery_status: str
    email_delivery_error: Optional[str] = None
    email_dispatched: bool = False
    deadline_date: Optional[date] = None
    days_until_deadline: Optional[int] = None
    expires_at: datetime
    sent_at: Optional[datetime] = None
    last_resent_at: Optional[datetime] = None
    accepted_at: Optional[datetime] = None
    cancelled_at: Optional[datetime] = None
    submitted_at: Optional[datetime] = None
    created_at: datetime
    has_submission: bool = False
    submission_method: Optional[str] = None
    confirmation_code: Optional[str] = None
    can_student_view_content: bool = False
    assigned_applications: List[RecommendationAssignmentSummarySchema] = []
    status_history: List[RecommendationStatusHistorySchema] = []


class RecommendationAssignRequest(BaseModel):
    invitation_id: UUID
    application_id: UUID
    requirement_role: str = Field(default="academic_teacher", max_length=80)
    deadline_date: Optional[date] = None
    require_confidential: bool = True


class RecommendationDashboardOverviewResponse(BaseModel):
    applicant_pathway: str
    email_status: EmailProviderStatusSchema
    recommendation_types: List[RecommenderTypeDescriptorSchema]
    recommenders: List[RecommenderDirectoryItemSchema]
    invitations: List[RecommendationInvitationItemSchema]
    assignments: List[RecommendationAssignmentSummarySchema]
    approaching_deadlines_count: int


# --- Scoped Recommender Portal Schemas (Strictly Isolated from Student Profile) ---

class RecommenderPortalScopedViewSchema(BaseModel):
    invitation_id: UUID
    student_display_name: str
    applicant_pathway: str
    target_institution_name: Optional[str] = None
    recommendation_type: str
    purpose_note: Optional[str] = None
    recommender_name: str
    recommender_title: Optional[str] = None
    recommender_organization: Optional[str] = None
    expected_relationship: Optional[str] = None
    is_confidential: bool
    student_waived_right_of_access: bool
    allow_reuse: bool
    status: str
    deadline_date: Optional[date] = None
    expires_at: datetime
    uploads_enabled: bool
    upload_guard_notice: Optional[str] = None
    already_submitted: bool
    submitted_at: Optional[datetime] = None
    confirmation_code: Optional[str] = None
    draft_relationship_confirmed: bool = False
    draft_relationship_details: Optional[str] = None
    draft_letter_text: Optional[str] = None
    draft_recommender_signature: Optional[str] = None


class RecommenderPortalAcceptRequest(BaseModel):
    confirm_identity: bool
    confirmed_relationship: str = Field(..., min_length=3, max_length=400)


class RecommenderPortalDraftSaveRequest(BaseModel):
    confirmed_relationship: Optional[str] = Field(default=None, max_length=400)
    letter_text: Optional[str] = Field(default=None, max_length=25000)
    recommender_signature: Optional[str] = Field(default=None, max_length=200)


class RecommenderPortalWrittenSubmitRequest(BaseModel):
    confirmed_relationship: str = Field(..., min_length=3, max_length=400)
    letter_text: str = Field(..., min_length=40, max_length=25000)
    recommender_title: Optional[str] = Field(default=None, max_length=200)
    recommender_organization: Optional[str] = Field(default=None, max_length=300)
    recommender_signature: str = Field(..., min_length=2, max_length=200)
    confirm_original_authorship: bool
