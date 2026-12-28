from datetime import date, datetime
from typing import Any, Dict, List, Optional
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field


class DocumentExtractionSchema(BaseModel):
    id: UUID
    document_id: UUID
    extracted_text: str
    detected_institution: Optional[str] = None
    detected_qualification: Optional[str] = None
    detected_grading_scale: Optional[str] = None
    extracted_data_json: Dict[str, Any] = {}
    extraction_confidence: str
    extraction_warnings: List[str] = []
    extracted_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DocumentTranslationSchema(BaseModel):
    id: UUID
    document_id: UUID
    target_language: str
    translated_text: str
    translated_data_json: Dict[str, Any] = {}
    translation_engine: str
    translation_confidence: str
    translation_disclaimer: str
    is_human_reviewed: bool
    human_reviewer_notes: Optional[str] = None
    translated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DocumentVersionSchema(BaseModel):
    id: UUID
    document_id: UUID
    version_number: int
    original_filename: str
    file_type: str
    mime_type: str
    file_size_bytes: int
    file_sha256: str
    storage_backend: str
    is_encrypted: bool
    scan_status: str
    scan_engine: Optional[str] = None
    scan_details: Optional[str] = None
    scanned_at: Optional[datetime] = None
    change_notes: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DocumentScanResultSchema(BaseModel):
    id: UUID
    document_id: UUID
    version_number: int
    scan_status: str
    scan_engine: Optional[str] = None
    scan_details: Optional[str] = None
    file_sha256: str
    scanned_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AttachedApplicationUsageSchema(BaseModel):
    attachment_id: UUID
    application_id: UUID
    institution_id: Optional[UUID] = None
    institution_name: str
    applicant_type: str
    approved_version_number: int
    approved_filename: str
    is_locked_on_submit: bool
    has_newer_master_version: bool = False
    status: str = "attached"
    student_confirmed_at: datetime


class DocumentSummarySchema(BaseModel):
    id: UUID
    profile_id: UUID
    owner_user_id: Optional[UUID] = None
    original_filename: str
    display_name: Optional[str] = None
    file_type: str
    mime_type: str = "application/octet-stream"
    file_size_bytes: int
    file_sha256: str
    storage_backend: str = "local"
    is_encrypted: bool = False
    scan_status: str = "uploaded"
    scan_engine: Optional[str] = None
    scan_details: Optional[str] = None
    scanned_at: Optional[datetime] = None
    quarantined_at: Optional[datetime] = None
    detected_language: str = "en-US"
    document_category: str
    category_group: str = "academic"
    verification_status: str = "self_uploaded"
    expires_at: Optional[date] = None
    institution_id: Optional[UUID] = None
    institution_name: Optional[str] = None
    current_version_number: int = 1
    uploaded_at: datetime
    updated_at: Optional[datetime] = None
    has_extraction: bool = False
    has_translation: bool = False
    is_usable_in_applications: bool = False
    attached_applications: List[AttachedApplicationUsageSchema] = []

    model_config = ConfigDict(from_attributes=True)


class DocumentDetailSchema(DocumentSummarySchema):
    storage_path: str
    storage_key: Optional[str] = None
    extraction: Optional[DocumentExtractionSchema] = None
    translations: List[DocumentTranslationSchema] = []
    versions: List[DocumentVersionSchema] = []
    scan_results: List[DocumentScanResultSchema] = []

    model_config = ConfigDict(from_attributes=True)


class PaginatedDocumentsResponse(BaseModel):
    items: List[DocumentSummarySchema]
    total: int
    page: int
    page_size: int
    total_pages: int


class VaultCategoryDescriptorSchema(BaseModel):
    id: str
    group: str
    label_key: str
    default_label: str
    pathways: List[str]
    is_pathway_priority: bool = False


class VaultStatusResponseSchema(BaseModel):
    uploads_enabled: bool
    environment: str
    storage_provider: str
    scanner_backend: str
    max_upload_size_bytes: int
    allowed_extensions: List[str]
    missing_configuration: List[str]
    reason: str
    applicant_pathway: str
    categories: List[VaultCategoryDescriptorSchema]


class UploadAuthorizationRequest(BaseModel):
    filename: str = Field(..., min_length=1, max_length=255)
    content_type: str = Field(default="application/pdf", max_length=100)
    size_bytes: int = Field(..., gt=0)
    document_category: str = Field(default="high_school_transcript", max_length=60)
    display_name: Optional[str] = Field(default=None, max_length=300)
    institution_id: Optional[UUID] = None


class UploadAuthorizationResponse(BaseModel):
    upload_session_id: UUID
    upload_token: str
    complete_url: str
    expires_at: datetime
    max_size_bytes: int
    safe_filename: str
    document_category: str


class DocumentRenameUpdateRequest(BaseModel):
    display_name: Optional[str] = Field(default=None, min_length=1, max_length=300)
    document_category: Optional[str] = Field(default=None, max_length=60)
    expires_at: Optional[date] = None
    institution_id: Optional[UUID] = None


class DocumentScanStatusResponse(BaseModel):
    document_id: UUID
    current_version_number: int
    scan_status: str
    scan_engine: Optional[str] = None
    scan_details: Optional[str] = None
    scanned_at: Optional[datetime] = None
    quarantined_at: Optional[datetime] = None
    is_usable_in_applications: bool
    can_retry_scan: bool


class DocumentTranslateRequest(BaseModel):
    target_language: str = "en-US"
    allow_external_ai: bool = False


class DocumentPresignedUrlResponse(BaseModel):
    document_id: UUID
    version_number: int = 1
    download_url: str
    expires_at: datetime
    expires_in_seconds: int
    sha256: str
    scan_status: str


class ApplicationVaultAttachRequest(BaseModel):
    document_id: UUID
    requirement_status_id: Optional[UUID] = None
    requirement_label: Optional[str] = Field(default=None, max_length=300)
    is_required: bool = True
    confirm_attachment: bool = False
    version_number: Optional[int] = None


class ApplicationVaultAttachmentSchema(BaseModel):
    id: UUID
    application_id: UUID
    document_id: UUID
    approved_version_id: Optional[UUID] = None
    approved_version_number: int
    current_master_version_number: int
    has_newer_master_version: bool
    approved_filename: str
    approved_display_name: Optional[str] = None
    approved_file_sha256: str
    document_category: str
    requirement_status_id: Optional[UUID] = None
    requirement_label: Optional[str] = None
    is_required: bool
    status: str
    master_scan_status: str
    is_locked_on_submit: bool
    student_confirmed_at: datetime


class ApplicationDocumentChecklistItemSchema(BaseModel):
    requirement_id: Optional[UUID] = None
    requirement_status_id: Optional[UUID] = None
    title: str
    category: str
    importance: str
    is_required: bool
    verification_status: str
    source_url: Optional[str] = None
    checklist_state: str
    # attached | missing | awaiting_scan | rejected | needs_replacement
    satisfied_by_attachment_id: Optional[UUID] = None
    satisfied_by_document_id: Optional[UUID] = None
    satisfied_by_display_name: Optional[str] = None
    approved_version_number: Optional[int] = None


class ApplicationDocumentChecklistResponse(BaseModel):
    application_id: UUID
    institution_id: UUID
    institution_name: str
    applicant_type: str
    is_submitted_locked: bool
    uploads_enabled: bool
    upload_guard_notice: Optional[str] = None
    has_verified_institution_requirements: bool
    coverage_notice: Optional[str] = None
    readiness_pct: int
    required_items: List[ApplicationDocumentChecklistItemSchema]
    optional_items: List[ApplicationDocumentChecklistItemSchema]
    attached_documents: List[ApplicationVaultAttachmentSchema]
    missing_count: int
    awaiting_scan_count: int
    rejected_count: int
    needs_replacement_count: int
