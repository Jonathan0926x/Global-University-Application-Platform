"""
Pydantic Schemas for Clean Student Destination Actions & Internal Administrative
University Destination Verification Management (Sections 3, 5, 6).
"""

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field


class StudentDestinationActionSchema(BaseModel):
    """
    Clean student-facing destination contract (Section 5).
    Contains ZERO internal verification warnings, domain debug badges, or raw verifier jargon.
    """
    institution_id: UUID
    applicant_type: str
    action_kind: str
    # direct_uniglobe | verified_external_portal | official_admissions_website | none
    button_label_key: str
    button_label_default: str
    # Submit Application | Open University Application Portal | Official Admissions Website | ""
    target_url: Optional[str] = None
    submission_channel_type: str
    # direct_uniglobe | external_portal | admissions_website_reference | pending_verification
    opens_external_site: bool = True
    route_id: Optional[UUID] = None


class InstitutionDestinationAuditSchema(BaseModel):
    id: UUID
    destination_id: Optional[UUID] = None
    institution_id: UUID
    from_status: Optional[str] = None
    to_status: str
    action: str
    actor_role: str
    actor_email: Optional[str] = None
    previous_destinations_json: Dict[str, Any] = {}
    updated_destinations_json: Dict[str, Any] = {}
    verification_source_name: Optional[str] = None
    verification_source_url: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class InstitutionDestinationRecordSchema(BaseModel):
    id: UUID
    institution_id: UUID
    official_institution_name: str
    country_code: str
    official_website: Optional[str] = None
    official_admissions_website: Optional[str] = None
    admissions_website_verified: bool = False
    actual_application_destination: Optional[str] = None
    first_year_application_destination: Optional[str] = None
    transfer_application_destination: Optional[str] = None
    supported_applicant_pathways: List[str] = ["first_year", "transfer"]
    submission_method: str
    platform_name: Optional[str] = None
    verification_status: str
    first_year_verified: bool = False
    transfer_verified: bool = False
    source_tier: Optional[str] = None
    verification_source_name: Optional[str] = None
    verification_source_url: Optional[str] = None
    last_verified_at: Optional[datetime] = None
    verification_notes: Optional[str] = None
    audits: List[InstitutionDestinationAuditSchema] = []

    model_config = ConfigDict(from_attributes=True)


class AdminDestinationUpdateRequest(BaseModel):
    verification_status: str = Field(
        ...,
        description="verified | pending_verification | temporarily_unavailable",
    )
    official_admissions_website: Optional[str] = None
    admissions_website_verified: Optional[bool] = None
    actual_application_destination: Optional[str] = None
    first_year_application_destination: Optional[str] = None
    transfer_application_destination: Optional[str] = None
    first_year_verified: Optional[bool] = None
    transfer_verified: Optional[bool] = None
    supported_applicant_pathways: Optional[List[str]] = None
    submission_method: Optional[str] = None
    platform_name: Optional[str] = None
    source_tier: Optional[str] = None
    verification_source_name: Optional[str] = None
    verification_source_url: Optional[str] = None
    verified_date: Optional[datetime] = None
    notes: Optional[str] = None
    reverify: bool = False


class AdminDestinationSummarySchema(BaseModel):
    total_institutions: int
    verified_institutions: int
    awaiting_verification_institutions: int
    temporarily_unavailable_institutions: int
    first_year_verified_count: int
    transfer_verified_count: int
    distinct_first_year_and_transfer_count: int
    verified_admissions_website_count: int
    by_submission_method: Dict[str, int] = {}
    by_source_tier: Dict[str, int] = {}


class AdminDestinationQueueResponse(BaseModel):
    items: List[InstitutionDestinationRecordSchema]
    total: int
    page: int
    page_size: int
    summary: AdminDestinationSummarySchema
