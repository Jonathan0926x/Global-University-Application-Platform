import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    CHAR,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship

from app.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class SavedInstitution(Base):
    """Student shortlist / bookmarked universities in Stage 3 Discovery."""
    __tablename__ = "saved_institutions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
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
    priority_tier = Column(String(30), default="interested", nullable=False)
    # interested | reach | target | likely
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    institution = relationship("Institution")

    __table_args__ = (
        UniqueConstraint("profile_id", "institution_id", name="uq_saved_inst_profile_institution"),
    )


class ApplicationQuestionPrompt(Base):
    """
    Stage 6 Question Bank:
    - `institution_id = NULL` (`scope = 'shared'`): universal questions whose answers can be
      reused across multiple applications sharing the same `question_key`.
    - `institution_id != NULL` (`scope = 'institution_specific'`): university-specific prompts
      whose wording or constraints apply only to that university.
    """
    __tablename__ = "application_question_prompts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    institution_id = Column(
        UUID(as_uuid=True),
        ForeignKey("institutions.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    question_key = Column(String(120), nullable=False, index=True)
    scope = Column(String(30), default="shared", nullable=False, index=True)
    # shared | institution_specific
    applicant_type = Column(String(40), default="all", nullable=False, index=True)
    category = Column(String(50), default="personal_background", nullable=False)
    # personal_background | academic_history | activities | employment | short_answer | long_essay | program_choice
    input_type = Column(String(30), default="short_answer", nullable=False)
    # short_answer | long_essay | multiple_choice | yes_no | date
    prompt_text = Column(Text, nullable=False)
    prompt_translations = Column(JSONB, default=dict)
    options_json = Column(JSONB, default=list)
    word_limit = Column(Integer, nullable=True)
    char_limit = Column(Integer, nullable=True)
    is_required = Column(Boolean, default=True, nullable=False)
    section_key = Column(String(50), default="university_questions", nullable=False)
    conditional_rule = Column(JSONB, nullable=True)
    allow_reuse = Column(Boolean, default=True, nullable=False)
    help_text = Column(Text, nullable=True)
    sort_order = Column(Integer, default=0, nullable=False)
    academic_year = Column(String(9), default="2026-2027", nullable=False)
    source_url = Column(Text, nullable=True)
    verification_status = Column(String(30), default="general_guideline", nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    institution = relationship("Institution")


class StudentQuestionResponse(Base):
    """
    Stage 6 Student Answers:
    - `application_id = NULL`: canonical reusable shared answer for `question_key`.
    - `application_id != NULL`: per-application response (either reused from shared or
      edited independently for that university without mutating other applications).
    """
    __tablename__ = "student_question_responses"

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
        nullable=True,
        index=True,
    )
    prompt_id = Column(
        UUID(as_uuid=True),
        ForeignKey("application_question_prompts.id", ondelete="SET NULL"),
        nullable=True,
    )
    question_key = Column(String(120), nullable=False, index=True)
    response_text = Column(Text, nullable=True)
    response_json = Column(JSONB, nullable=True)
    document_record_id = Column(
        UUID(as_uuid=True),
        ForeignKey("student_document_records.id", ondelete="SET NULL"),
        nullable=True,
    )
    is_reused_from_shared = Column(Boolean, default=False, nullable=False)
    status = Column(String(20), default="draft", nullable=False)  # draft | completed
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)


class StudentEssay(Base):
    """
    Stage 7 Dedicated Essay Workspace:
    Supports reusable master drafts (`application_id = NULL`), duplicated drafts (`parent_essay_id`),
    university-specific versions (`application_id != NULL`), word counts, and character limits.
    """
    __tablename__ = "student_essays"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    profile_id = Column(
        UUID(as_uuid=True),
        ForeignKey("student_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    application_id = Column(
        UUID(as_uuid=True),
        ForeignKey("applications.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    parent_essay_id = Column(
        UUID(as_uuid=True),
        ForeignKey("student_essays.id", ondelete="SET NULL"),
        nullable=True,
    )
    essay_type = Column(String(50), default="personal_statement", nullable=False)
    # personal_statement | transfer_statement | why_major | why_university | supplemental | scholarship | activity_essay
    title = Column(String(300), nullable=False)
    prompt_text = Column(Text, nullable=True)
    body_text = Column(Text, default="", nullable=False)
    word_count = Column(Integer, default=0, nullable=False)
    char_count = Column(Integer, default=0, nullable=False)
    word_limit = Column(Integer, nullable=True)
    char_limit = Column(Integer, nullable=True)
    status = Column(String(20), default="draft", nullable=False)  # draft | in_review | final
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    application = relationship("Application")


class StudentRecommender(Base):
    """Stage 8 Recommender Directory (teachers, counselors, professors, mentors)."""
    __tablename__ = "student_recommenders"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    profile_id = Column(
        UUID(as_uuid=True),
        ForeignKey("student_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    recommender_type = Column(String(40), default="teacher", nullable=False)
    # teacher | counselor | professor | employer | mentor | other
    full_name = Column(String(200), nullable=False)
    title_or_subject = Column(String(200), nullable=True)
    institution_or_organization = Column(String(300), nullable=True)
    email = Column(String(255), nullable=True)
    phone = Column(String(40), nullable=True)
    relationship_description = Column(String(300), nullable=True)
    years_known = Column(SmallInteger, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)


class ApplicationRecommendation(Base):
    """
    Stage 8 Per-Application Recommendation Assignment & Honest Tracking.
    Never claims automated email dispatch when `EMAIL_PROVIDER == 'none'`.
    """
    __tablename__ = "application_recommendations"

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
    recommender_id = Column(
        UUID(as_uuid=True),
        ForeignKey("student_recommenders.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    requirement_role = Column(String(80), default="academic_teacher", nullable=False)
    status = Column(String(40), default="planned", nullable=False)
    # planned | invited_externally | in_progress | submitted_to_portal | waived
    delivery_mode = Column(String(50), default="manual_external_portal", nullable=False)
    submission_instructions = Column(Text, nullable=True)
    requested_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    notes = Column(Text, nullable=True)

    # Confidential Recommender Invitation & Isolated Portal Submission (Section 6.6)
    is_confidential = Column(Boolean, default=True, nullable=False)
    student_waived_right_of_access = Column(Boolean, default=True, nullable=False)
    invite_token_hash = Column(String(128), nullable=True, unique=True, index=True)
    invite_expires_at = Column(DateTime(timezone=True), nullable=True)
    confidential_letter_text = Column(Text, nullable=True)
    recommender_signature = Column(String(200), nullable=True)
    submitted_via_uniglobe = Column(Boolean, default=False, nullable=False)

    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    recommender = relationship("StudentRecommender")
    application = relationship("Application")

    __table_args__ = (
        UniqueConstraint("application_id", "recommender_id", name="uq_app_rec_application_recommender"),
    )


class StudentDocumentRecord(Base):
    """
    Stage 9 Metadata-First Document Checklist Record.
    Allows students to inventory required documents and map one document to multiple
    university requirements while binary file uploads remain fail-closed (HTTP 503) in production.
    """
    __tablename__ = "student_document_records"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    profile_id = Column(
        UUID(as_uuid=True),
        ForeignKey("student_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    vault_document_id = Column(
        UUID(as_uuid=True),
        ForeignKey("documents.id", ondelete="SET NULL"),
        nullable=True,
    )
    document_category = Column(String(50), nullable=False, index=True)
    # transcripts | diplomas | test_scores | identification | essays | recommendation_letters | financial_documents | language_certificates | portfolio
    title = Column(String(300), nullable=False)
    issuing_institution = Column(String(300), nullable=True)
    country_code = Column(CHAR(2), nullable=True)
    document_language = Column(String(20), nullable=True)
    needs_certified_translation = Column(Boolean, default=False, nullable=False)
    needs_credential_evaluation = Column(Boolean, default=False, nullable=False)
    readiness_status = Column(String(40), default="needed", nullable=False)
    # needed | requested_from_school | ready_offline | uploaded_to_portal
    expiration_or_due_date = Column(Date, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)


class ApplicationDocumentLink(Base):
    """Maps a single `StudentDocumentRecord` across one or more `Application` workspaces."""
    __tablename__ = "application_document_links"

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
    document_record_id = Column(
        UUID(as_uuid=True),
        ForeignKey("student_document_records.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    requirement_status_id = Column(
        UUID(as_uuid=True),
        ForeignKey("application_requirement_status.id", ondelete="SET NULL"),
        nullable=True,
    )
    portal_submission_status = Column(String(40), default="pending", nullable=False)
    # pending | ready_for_portal | submitted_in_portal
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    document_record = relationship("StudentDocumentRecord")
    application = relationship("Application")

    __table_args__ = (
        UniqueConstraint("application_id", "document_record_id", name="uq_app_doc_link_app_record"),
    )
