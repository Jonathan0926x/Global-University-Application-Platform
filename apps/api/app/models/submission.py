"""
Models for University Submission Integration Registry, Submission Attempts, and Submission Receipts
(Parts C, D, E, G).

Security & Honesty Invariants:
1. Only integrations with `integration_status in ('approved', 'active')` AND documented institutional
   authorization (`authorization_status in ('authorized_production', 'authorized_sandbox')` +
   `authorization_reference`) may execute direct native submission.
2. Sensitive credentials or raw API keys/tokens are NEVER stored in database rows or audit logs;
   integrations reference environment variable names (`credential_env_key`) only.
3. Every submission attempt is append-only and idempotent (`idempotency_key`).
"""

import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship

from app.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


VALID_INTEGRATION_STATUSES = (
    "not_integrated",
    "researching",
    "in_development",
    "pending_authorization",
    "approved",
    "active",
    "temporarily_unavailable",
    "deprecated",
)

VALID_PROVIDER_CATEGORIES = (
    "native_api",
    "authorized_institution_integration",
    "approved_application_network",
    "institution_approved_secure_handoff",
    "external_portal",
)


class UniversitySubmissionIntegration(Base):
    """
    Part D — University Application Integration Directory.
    Explicitly tracks each institution's submission method, provider, integration status,
    official source, documented authorization status, and supported fields/attachments.
    """
    __tablename__ = "university_submission_integrations"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    institution_id = Column(
        UUID(as_uuid=True),
        ForeignKey("institutions.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    official_institution_name = Column(String(500), nullable=False)
    supported_applicant_pathways = Column(JSONB, default=lambda: ["first_year", "transfer"], nullable=False)

    submission_method = Column(String(60), default="external_portal", nullable=False, index=True)
    # native_api | authorized_institution_integration | approved_application_network | institution_approved_secure_handoff | external_portal
    integration_provider = Column(String(120), default="external_portal", nullable=False, index=True)
    integration_status = Column(String(40), default="not_integrated", nullable=False, index=True)
    # not_integrated | researching | in_development | pending_authorization | approved | active | temporarily_unavailable | deprecated

    official_source_name = Column(String(200), nullable=True)
    official_source_url = Column(Text, nullable=True)

    authorization_status = Column(String(50), default="none", nullable=False, index=True)
    # none | partnership_inquiry | mou_pending | authorized_sandbox | authorized_production | revoked
    authorization_reference = Column(String(200), nullable=True)
    credential_env_key = Column(String(120), nullable=True)
    endpoint_url = Column(Text, nullable=True)

    last_verified_at = Column(DateTime(timezone=True), nullable=True)
    supported_application_fields = Column(JSONB, default=list, nullable=False)
    supported_attachments = Column(JSONB, default=list, nullable=False)
    supports_status_tracking = Column(Boolean, default=False, nullable=False)
    supports_cancellation = Column(Boolean, default=False, nullable=False)
    notes = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    institution = relationship("Institution")


class ApplicationSubmissionAttempt(Base):
    """
    Part E — Immutable Audit Trail of Application Submission Attempts.
    Never stores credentials, API keys, or raw JWTs.
    """
    __tablename__ = "application_submission_attempts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    application_id = Column(
        UUID(as_uuid=True),
        ForeignKey("applications.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    profile_id = Column(
        UUID(as_uuid=True),
        ForeignKey("student_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    institution_id = Column(
        UUID(as_uuid=True),
        ForeignKey("institutions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    applicant_type = Column(String(30), nullable=False, index=True)

    provider_category = Column(String(60), nullable=False)
    provider_name = Column(String(120), nullable=False)
    idempotency_key = Column(String(128), nullable=False, index=True)

    result_status = Column(String(50), nullable=False, index=True)
    # succeeded | external_handoff_ready | timed_out_pending_verification | failed | cancelled
    provider_reference = Column(String(160), nullable=True)
    error_classification = Column(String(80), nullable=True)
    # missing_authorization | provider_unavailable | validation_error | timeout_status_unknown | duplicate_prevented | upstream_error | cross_pathway_denied
    error_message = Column(Text, nullable=True)

    payload_sha256 = Column(String(64), nullable=True)
    submitted_payload_snapshot = Column(JSONB, default=dict, nullable=False)
    confirmation_details = Column(JSONB, default=dict, nullable=False)
    consent_confirmed = Column(Boolean, default=False, nullable=False)

    attempted_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        UniqueConstraint("application_id", "idempotency_key", name="uq_submission_attempt_app_idempotency"),
    )


class ApplicationSubmissionReceipt(Base):
    """
    Part E — Official Submission / External Handoff / Self-Reported Confirmation Receipt.
    Clearly distinguishes `submitted_through_uniglobe`, `submitted_externally_student_reported`,
    `submission_confirmed_by_institution`, and `external_handoff_package`.
    """
    __tablename__ = "application_submission_receipts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    application_id = Column(
        UUID(as_uuid=True),
        ForeignKey("applications.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    attempt_id = Column(
        UUID(as_uuid=True),
        ForeignKey("application_submission_attempts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    profile_id = Column(
        UUID(as_uuid=True),
        ForeignKey("student_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    institution_id = Column(
        UUID(as_uuid=True),
        ForeignKey("institutions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    applicant_type = Column(String(30), nullable=False)

    receipt_number = Column(String(100), nullable=False, unique=True, index=True)
    submission_channel = Column(String(80), nullable=False)
    # uniglobe_native | external_portal_handoff | external_self_reported | institution_confirmed
    status_label = Column(String(180), nullable=False)
    # Submitted through UniGlobe | External Portal Handoff Prepared | Submitted externally — student reported | Submission confirmed by institution

    provider_category = Column(String(60), nullable=False)
    provider_reference = Column(String(160), nullable=True)
    external_portal_url = Column(Text, nullable=True)
    reentry_fields_required = Column(JSONB, default=list, nullable=False)
    sections_summary = Column(JSONB, default=dict, nullable=False)

    issued_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
