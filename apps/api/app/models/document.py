import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship
from app.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Document(Base):
    """
    Original Academic Document Record (Student Document Vault)
    MANDATORY PRESERVATION: Original uploaded files are NEVER overwritten,
    mutated, or substituted by machine translations. Replacements create new
    immutable `DocumentVersion` rows so submitted applications retain their
    exact approved document version.
    """
    __tablename__ = "documents"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    profile_id = Column(
        UUID(as_uuid=True),
        ForeignKey("student_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    owner_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    original_filename = Column(String(255), nullable=False)
    display_name = Column(String(300), nullable=True)
    file_type = Column(String(50), nullable=False)  # pdf, docx, txt, jpg, png, csv, md
    mime_type = Column(String(100), nullable=False, default="application/octet-stream")
    file_size_bytes = Column(Integer, nullable=False)
    file_sha256 = Column(String(64), nullable=False, index=True)  # Cryptographic integrity checksum
    storage_path = Column(String(500), nullable=False)
    storage_backend = Column(String(32), nullable=False, default="local")  # local | s3 | cloudflare_r2
    storage_key = Column(String(500), nullable=True)
    is_encrypted = Column(Boolean, default=False, nullable=False)
    scan_status = Column(
        String(32),
        nullable=False,
        default="uploaded",
        index=True,
    )  # uploaded | pending_scan | scan_clean | scan_infected | scan_failed | quarantined
    scan_engine = Column(String(64), nullable=True)
    scan_details = Column(Text, nullable=True)
    scanned_at = Column(DateTime(timezone=True), nullable=True)
    quarantined_at = Column(DateTime(timezone=True), nullable=True)
    detected_language = Column(String(20), default="en-US", nullable=False)
    document_category = Column(String(60), default="transcript", nullable=False, index=True)
    verification_status = Column(String(40), default="self_uploaded", nullable=False)
    expires_at = Column(Date, nullable=True)
    institution_id = Column(
        UUID(as_uuid=True),
        ForeignKey("institutions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    current_version_number = Column(Integer, default=1, nullable=False)
    is_archived = Column(Boolean, default=False, nullable=False)
    uploaded_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=True)

    profile = relationship("StudentProfile", back_populates="documents")
    institution = relationship("Institution")
    extraction = relationship(
        "DocumentExtraction",
        back_populates="document",
        uselist=False,
        cascade="all, delete-orphan",
    )
    translations = relationship(
        "DocumentTranslation",
        back_populates="document",
        cascade="all, delete-orphan",
    )
    versions = relationship(
        "DocumentVersion",
        back_populates="document",
        cascade="all, delete-orphan",
        order_by="DocumentVersion.version_number.desc()",
    )
    scan_results = relationship(
        "DocumentScanResult",
        back_populates="document",
        cascade="all, delete-orphan",
        order_by="DocumentScanResult.scanned_at.desc()",
    )
    application_attachments = relationship(
        "ApplicationVaultDocument",
        back_populates="document",
    )


class DocumentVersion(Base):
    """
    Immutable Version History for a Vault Document.
    Ensures replacing an outdated master document never mutates or invalidates
    the version already approved for a submitted university application.
    """
    __tablename__ = "document_versions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id = Column(
        UUID(as_uuid=True),
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version_number = Column(Integer, nullable=False, default=1)
    original_filename = Column(String(255), nullable=False)
    file_type = Column(String(50), nullable=False)
    mime_type = Column(String(100), nullable=False, default="application/octet-stream")
    file_size_bytes = Column(Integer, nullable=False)
    file_sha256 = Column(String(64), nullable=False, index=True)
    storage_backend = Column(String(32), nullable=False, default="local")
    storage_key = Column(String(500), nullable=True)
    storage_path = Column(String(500), nullable=False)
    is_encrypted = Column(Boolean, default=False, nullable=False)
    scan_status = Column(String(32), nullable=False, default="uploaded")
    scan_engine = Column(String(64), nullable=True)
    scan_details = Column(Text, nullable=True)
    scanned_at = Column(DateTime(timezone=True), nullable=True)
    uploaded_by_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    change_notes = Column(String(500), nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    document = relationship("Document", back_populates="versions")

    __table_args__ = (
        UniqueConstraint("document_id", "version_number", name="uq_doc_version_doc_num"),
    )


class DocumentScanResult(Base):
    """Audit Record of Malware Scan / Rescan Executions."""
    __tablename__ = "document_scan_results"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id = Column(
        UUID(as_uuid=True),
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version_number = Column(Integer, default=1, nullable=False)
    scan_status = Column(String(32), nullable=False)
    scan_engine = Column(String(64), nullable=True)
    scan_details = Column(Text, nullable=True)
    file_sha256 = Column(String(64), nullable=False)
    scanned_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    document = relationship("Document", back_populates="scan_results")


class DocumentUploadSession(Base):
    """
    Short-Lived Authenticated Upload Authorization Session.
    Supports pre-validated upload authorization and automatic expiration/cleanup
    of abandoned upload sessions.
    """
    __tablename__ = "document_upload_sessions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    profile_id = Column(
        UUID(as_uuid=True),
        ForeignKey("student_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    owner_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    expected_filename = Column(String(255), nullable=False)
    display_name = Column(String(300), nullable=True)
    document_category = Column(String(60), nullable=False)
    expected_mime_type = Column(String(100), nullable=False)
    expected_size_bytes = Column(Integer, nullable=False)
    institution_id = Column(
        UUID(as_uuid=True),
        ForeignKey("institutions.id", ondelete="SET NULL"),
        nullable=True,
    )
    upload_token_hash = Column(String(128), nullable=False, unique=True, index=True)
    status = Column(String(32), default="authorized", nullable=False, index=True)
    # authorized | completed | expired | failed | cancelled
    expires_at = Column(DateTime(timezone=True), nullable=False)
    completed_document_id = Column(
        UUID(as_uuid=True),
        ForeignKey("documents.id", ondelete="SET NULL"),
        nullable=True,
    )
    failure_reason = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)


class ApplicationVaultDocument(Base):
    """
    Reusable Application-to-Vault Document Attachment with Approved Version Pinning.
    Records the exact `approved_version_number`, `approved_file_sha256`, and storage pointer
    confirmed by the student for an application so replacing the master document never
    silently alters submitted applications.
    """
    __tablename__ = "application_vault_documents"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    profile_id = Column(
        UUID(as_uuid=True),
        ForeignKey("student_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    application_id = Column(
        UUID(as_uuid=True),
        ForeignKey("applications.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    document_id = Column(
        UUID(as_uuid=True),
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    approved_version_id = Column(
        UUID(as_uuid=True),
        ForeignKey("document_versions.id", ondelete="SET NULL"),
        nullable=True,
    )
    approved_version_number = Column(Integer, default=1, nullable=False)
    approved_filename = Column(String(255), nullable=False)
    approved_display_name = Column(String(300), nullable=True)
    approved_file_sha256 = Column(String(64), nullable=False)
    approved_storage_key = Column(String(500), nullable=True)
    approved_storage_path = Column(String(500), nullable=False)
    document_category = Column(String(60), nullable=False, index=True)
    requirement_status_id = Column(
        UUID(as_uuid=True),
        ForeignKey("application_requirement_status.id", ondelete="SET NULL"),
        nullable=True,
    )
    requirement_label = Column(String(300), nullable=True)
    is_required = Column(Boolean, default=True, nullable=False)
    status = Column(String(40), default="attached", nullable=False)
    # attached | needs_replacement
    is_locked_on_submit = Column(Boolean, default=False, nullable=False)
    student_confirmed_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    document = relationship("Document", back_populates="application_attachments")
    approved_version = relationship("DocumentVersion")
    application = relationship("Application")

    __table_args__ = (
        UniqueConstraint("application_id", "document_id", name="uq_app_vault_doc_app_doc"),
    )


class DocumentExtraction(Base):
    """
    Extracted Document Data & OCR Metadata
    """
    __tablename__ = "document_extractions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id = Column(
        UUID(as_uuid=True),
        ForeignKey("documents.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    extracted_text = Column(Text, nullable=False)
    detected_institution = Column(String(255), nullable=True)
    detected_qualification = Column(String(255), nullable=True)  # e.g., Baccalauréat haïtien, Associate Degree
    detected_grading_scale = Column(String(100), nullable=True)  # e.g., 20-point scale, 4.0 scale
    extracted_data_json = Column(JSONB, default=dict)  # courses, credits, grades, terms
    extraction_confidence = Column(String(50), default="high_confidence")  # high_confidence, needs_review, uncertain_extraction
    extraction_warnings = Column(JSONB, default=list)  # warnings for human verification
    extracted_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)

    document = relationship("Document", back_populates="extraction")


class DocumentTranslation(Base):
    """
    Translated Academic Content with Provenance Disclaimers
    Maintained as a strictly isolated representation from original files.
    """
    __tablename__ = "document_translations"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id = Column(
        UUID(as_uuid=True),
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    target_language = Column(String(20), nullable=False)  # BCP 47 code (e.g. en-US)
    translated_text = Column(Text, nullable=False)
    translated_data_json = Column(JSONB, default=dict)
    translation_engine = Column(String(100), default="UniGlobe Academic Intelligence v1")
    translation_confidence = Column(String(50), default="high_confidence")  # high_confidence, needs_review
    translation_disclaimer = Column(
        String(255),
        default="Machine Translation — Not Certified as an Official University Document",
        nullable=False,
    )
    is_human_reviewed = Column(Boolean, default=False, nullable=False)
    human_reviewer_notes = Column(Text, nullable=True)
    translated_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)

    document = relationship("Document", back_populates="translations")
