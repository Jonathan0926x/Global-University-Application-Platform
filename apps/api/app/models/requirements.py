import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    CHAR,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship
from app.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


# Section 3: All 26 Canonical University Admission Requirement Categories
REQUIREMENT_CATEGORIES_26 = (
    "academic_qualifications",
    "high_school_transcripts",
    "college_transcripts",
    "standardized_examinations",
    "english_proficiency",
    "french_proficiency",
    "other_language_qualifications",
    "personal_statements",
    "supplemental_essays",
    "recommendations",
    "counselor_recommendations",
    "teacher_recommendations",
    "academic_references",
    "extracurricular_activities",
    "resume_or_cv",
    "portfolio",
    "interviews",
    "application_fees",
    "financial_documentation",
    "scholarship_documentation",
    "international_applicant_documents",
    "course_descriptions",
    "transfer_credits",
    "program_prerequisites",
    "application_deadlines",
    "additional_institution_specific",
)

# Section 4: All 7 Canonical Source & Requirement Verification Statuses
REQUIREMENT_VERIFICATION_STATUSES_7 = (
    "verified_official",
    "official_source_unreviewed",
    "secondary_source",
    "unverified",
    "conflicting_information",
    "expired",
    "rejected",
)

VERIFIED_OFFICIAL_EQUIVALENT_STATUSES = ("verified_official", "verified")


def normalize_requirement_verification_status(status_val: str | None) -> str:
    raw = (status_val or "").strip().lower()
    if raw in ("verified_official", "verified"):
        return "verified_official"
    if raw in REQUIREMENT_VERIFICATION_STATUSES_7:
        return raw
    if raw in ("pending", "pending_review", "needs_verification"):
        return "official_source_unreviewed"
    return "unverified"


class RequirementSource(Base):
    """
    Section 4: Structured Official Source Evidence & Verification Record.
    Traces university admission requirements, deadlines, and fees to their supporting
    official admissions web pages, national portals, or institutional publications.
    """
    __tablename__ = "requirement_sources"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    institution_id = Column(
        UUID(as_uuid=True),
        ForeignKey("institutions.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    country_code = Column(CHAR(2), nullable=True, index=True)
    source_title = Column(String(400), nullable=False)
    official_source_url = Column(Text, nullable=False)
    publishing_institution = Column(String(300), nullable=False)
    evidence_summary = Column(Text, nullable=True)
    source_type = Column(String(50), nullable=False, default="official_website")
    verification_status = Column(
        String(40),
        nullable=False,
        default="official_source_unreviewed",
        index=True,
    )
    retrieved_at = Column(DateTime(timezone=True), nullable=True)
    verified_at = Column(DateTime(timezone=True), nullable=True)
    verified_by_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reviewer_name = Column(String(200), nullable=True)
    reviewer_notes = Column(Text, nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=True, index=True)
    is_active = Column(Boolean, default=True, nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    institution = relationship("Institution")
    requirements = relationship("InstitutionRequirement", back_populates="source")
    deadlines = relationship("Deadline", back_populates="source")
    application_fees = relationship("InstitutionApplicationFee", back_populates="source")


class RequirementTemplate(Base):
    """
    Canonical reusable admission requirement definition across first-year, transfer,
    international, financial, and examination categories.
    """
    __tablename__ = "requirement_templates"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    template_key = Column(String(160), unique=True, nullable=False, index=True)
    requirement_type = Column(String(60), nullable=False, index=True)
    requirement_subtype = Column(String(100), nullable=True)
    display_name = Column(String(300), nullable=False)
    description = Column(Text, nullable=True)
    category = Column(String(50), nullable=False, index=True)  # document, academic, administrative, exam, financial
    default_importance = Column(String(30), default="required", nullable=False)
    can_be_satisfied_from_profile = Column(Boolean, default=False, nullable=False)
    profile_source_table = Column(String(100), nullable=True)
    profile_source_filter = Column(JSONB, default=dict)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    institution_requirements = relationship(
        "InstitutionRequirement",
        back_populates="template",
        cascade="all, delete-orphan",
    )


class InstitutionRequirement(Base):
    """
    Normalized institution- and program-specific admission requirement with full
    26-category taxonomy, 7-state source verification, applicant-pathway/classification
    scoping, academic-year/intake/cycle configurability, and immutable audit history.
    """
    __tablename__ = "institution_requirements"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    institution_id = Column(
        UUID(as_uuid=True),
        ForeignKey("institutions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    country_code = Column(CHAR(2), nullable=True, index=True)
    program_id = Column(
        UUID(as_uuid=True),
        ForeignKey("academic_programs.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    program_name_filter = Column(String(200), nullable=True, index=True)
    cip_code = Column(String(20), nullable=True, index=True)

    requirement_template_id = Column(
        UUID(as_uuid=True),
        ForeignKey("requirement_templates.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Canonical 26-category taxonomy (Section 3)
    requirement_category = Column(
        String(60),
        nullable=False,
        default="additional_institution_specific",
        index=True,
    )
    # Level & Degree scoping: undergraduate | graduate; Bachelor of Science, Licence, etc.
    degree_level = Column(String(40), nullable=False, default="undergraduate", index=True)
    degree_name = Column(String(120), nullable=True)

    # Applicant scoping: first_year, transfer, international_first_year, international_transfer, all
    applicant_type = Column(String(30), nullable=False, index=True)
    # Domestic / international classification: domestic | international | all
    applicant_classification = Column(String(30), nullable=False, default="all", index=True)

    # Importance / Criticality: required, optional, conditional, unknown, strongly_recommended, recommended, not_accepted
    importance = Column(String(30), nullable=False, default="required", index=True)

    title_override = Column(String(300), nullable=True)
    description_override = Column(Text, nullable=True)
    institution_specific_notes = Column(Text, nullable=True)
    evidence_summary = Column(Text, nullable=True)
    quantity = Column(Integer, default=1, nullable=True)
    minimum_value = Column(String(120), nullable=True)
    maximum_value = Column(String(120), nullable=True)

    fee_amount = Column(Numeric(10, 2), nullable=True)
    fee_currency = Column(CHAR(3), nullable=True)
    fee_waiver_available = Column(Boolean, nullable=True)
    fee_waiver_eligibility_notes = Column(Text, nullable=True)

    academic_year = Column(String(9), nullable=False, index=True)
    intake_term = Column(String(40), nullable=True, index=True)
    application_cycle = Column(String(40), nullable=True, index=True)
    is_current = Column(Boolean, default=True, nullable=False, index=True)
    rule_config = Column(JSONB, default=dict, nullable=False)

    # Verification & Provenance (Section 4 — 7-state verification & linked source evidence)
    source_id = Column(
        UUID(as_uuid=True),
        ForeignKey("requirement_sources.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    source_name = Column(String(200), nullable=False)
    source_type = Column(String(50), nullable=False, default="official_website")
    source_url = Column(Text, nullable=False)
    retrieved_at = Column(DateTime(timezone=True), nullable=True)
    verified_at = Column(DateTime(timezone=True), nullable=True)
    verified_by_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reviewer_name = Column(String(200), nullable=True)
    reviewer_notes = Column(Text, nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=True, index=True)
    confidence_level = Column(String(30), nullable=False, default="verified", index=True)
    verification_status = Column(String(40), nullable=False, default="verified_official", index=True)

    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    institution = relationship("Institution")
    program = relationship("AcademicProgram")
    template = relationship("RequirementTemplate", back_populates="institution_requirements")
    source = relationship("RequirementSource", back_populates="requirements")
    conditions = relationship(
        "RequirementCondition",
        back_populates="requirement",
        cascade="all, delete-orphan",
    )
    change_audits = relationship(
        "RequirementChangeAudit",
        back_populates="requirement",
        order_by="RequirementChangeAudit.created_at.desc()",
    )

    __table_args__ = (
        Index(
            "ix_inst_req_lookup",
            "institution_id",
            "applicant_type",
            "academic_year",
            "is_current",
        ),
        Index(
            "ix_inst_req_cat_verif",
            "requirement_category",
            "verification_status",
            "country_code",
        ),
    )


class RequirementCondition(Base):
    """
    Conditional rule modifying requirement applicability/importance based on student profile attributes
    (e.g., English proficiency required if non-English country; HS transcript needed if credits < 30).
    """
    __tablename__ = "requirement_conditions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    requirement_id = Column(
        UUID(as_uuid=True),
        ForeignKey("institution_requirements.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    condition_type = Column(String(50), nullable=False)  # language, citizenship, residency, credits, gpa, education_country
    condition_field = Column(String(100), nullable=False)
    condition_operator = Column(String(20), nullable=False)  # equals, not_equals, in, not_in, greater_than, less_than, between
    condition_value = Column(JSONB, nullable=False)
    result_importance = Column(String(30), nullable=False)  # required, not_applicable, waived, optional, conditional
    explanation = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    requirement = relationship("InstitutionRequirement", back_populates="conditions")


class Deadline(Base):
    """
    Section 9: Official institutional or program-specific application, priority, transfer,
    scholarship, international, exam, document, rolling, and intake deadlines.
    Never reuses expired deadlines as current deadlines without official verification.
    """
    __tablename__ = "deadlines"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    institution_id = Column(
        UUID(as_uuid=True),
        ForeignKey("institutions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    program_id = Column(
        UUID(as_uuid=True),
        ForeignKey("academic_programs.id", ondelete="SET NULL"),
        nullable=True,
    )
    program_name_filter = Column(String(200), nullable=True)

    applicant_type = Column(String(30), nullable=False, index=True)
    applicant_classification = Column(String(30), nullable=False, default="all", index=True)
    degree_level = Column(String(40), nullable=False, default="undergraduate")
    deadline_type = Column(String(50), nullable=False, index=True)
    # early_action, early_decision, regular_decision, priority, transfer_fall, transfer_spring,
    # scholarship, international, program_specific, rolling, ucas_oxbridge, ucas_equal_consideration,
    # supporting_documents, financial_aid, entrance_exam
    intake_term = Column(String(40), nullable=False)
    intake_date = Column(Date, nullable=True)
    application_cycle = Column(String(40), nullable=True)
    is_rolling = Column(Boolean, default=False, nullable=False)
    deadline_date = Column(Date, nullable=True, index=True)
    deadline_time = Column(String(40), nullable=True)
    timezone = Column(String(50), nullable=True)
    is_firm = Column(Boolean, default=True, nullable=False)
    notification_date = Column(Date, nullable=True)
    enrollment_deposit_deadline = Column(Date, nullable=True)

    academic_year = Column(String(9), nullable=False, index=True)
    is_current = Column(Boolean, default=True, nullable=False, index=True)
    notes = Column(Text, nullable=True)

    source_id = Column(
        UUID(as_uuid=True),
        ForeignKey("requirement_sources.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    source_name = Column(String(200), nullable=False)
    source_url = Column(Text, nullable=False)
    retrieved_at = Column(DateTime(timezone=True), nullable=True)
    verified_at = Column(DateTime(timezone=True), nullable=True)
    reviewer_name = Column(String(200), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=True, index=True)
    verification_status = Column(String(40), nullable=False, default="verified_official", index=True)
    confidence_level = Column(String(30), nullable=False, default="verified")

    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    institution = relationship("Institution")
    source = relationship("RequirementSource", back_populates="deadlines")

    __table_args__ = (
        Index(
            "ix_deadlines_lookup",
            "institution_id",
            "applicant_type",
            "academic_year",
            "is_current",
        ),
    )


class InstitutionApplicationFee(Base):
    """
    Section 9: Official University / Centralized Portal Application Fees & Waiver Eligibility.
    Preserves native currency codes (USD, CAD, EUR, GBP, HTG, CHF, etc.) without fabricated
    USD conversion, linked directly to an official source.
    """
    __tablename__ = "institution_application_fees"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    institution_id = Column(
        UUID(as_uuid=True),
        ForeignKey("institutions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    country_code = Column(CHAR(2), nullable=True, index=True)
    applicant_pathway = Column(String(30), nullable=False, default="all", index=True)
    applicant_classification = Column(String(30), nullable=False, default="all", index=True)
    degree_level = Column(String(40), nullable=False, default="undergraduate")
    program_name_filter = Column(String(200), nullable=True)
    academic_year = Column(String(9), nullable=False, index=True)
    intake_term = Column(String(40), nullable=True)
    application_cycle = Column(String(40), nullable=True)

    fee_amount = Column(Numeric(10, 2), nullable=True)
    fee_currency = Column(CHAR(3), nullable=True)
    is_free_application = Column(Boolean, default=False, nullable=False)
    fee_waiver_available = Column(Boolean, nullable=True)
    fee_waiver_eligibility_notes = Column(Text, nullable=True)
    payment_notes = Column(Text, nullable=True)

    source_id = Column(
        UUID(as_uuid=True),
        ForeignKey("requirement_sources.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    official_source_url = Column(Text, nullable=False)
    source_title = Column(String(400), nullable=False)
    publishing_institution = Column(String(300), nullable=False)
    verification_status = Column(String(40), nullable=False, default="verified_official", index=True)
    retrieved_at = Column(DateTime(timezone=True), nullable=True)
    verified_at = Column(DateTime(timezone=True), nullable=True)
    verified_by_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reviewer_name = Column(String(200), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=True, index=True)
    is_current = Column(Boolean, default=True, nullable=False, index=True)

    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    institution = relationship("Institution")
    source = relationship("RequirementSource", back_populates="application_fees")


class CountryQualification(Base):
    """
    Section 5: Normalized country-level and international secondary diplomas, national
    examinations, provincial frameworks, and IB/UK/French/Haitian credentials.
    Preserves original grading scales without manufacturing unsupported GPA conversions.
    """
    __tablename__ = "country_qualifications"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    country_code = Column(
        CHAR(2),
        ForeignKey("countries.code", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    system_code = Column(String(40), nullable=True, index=True)  # HT, FR, GB, US, CA-ON, CA-QC, CA-BC, CA-AB, IB
    qualification_name = Column(String(200), nullable=False)
    qualification_type = Column(String(50), nullable=False, index=True)
    # secondary_diploma, national_exam, university_entrance_exam, transfer_credential, international_diploma
    grading_scale = Column(String(120), nullable=True)
    passing_threshold = Column(String(120), nullable=True)
    equivalency_notes = Column(Text, nullable=True)
    recognition_rules = Column(JSONB, default=dict)
    education_stages = Column(JSONB, default=list, nullable=False)
    grading_details = Column(JSONB, default=dict, nullable=False)
    requires_manual_institutional_evaluation = Column(Boolean, default=False, nullable=False)

    source_name = Column(String(200), nullable=False)
    source_url = Column(Text, nullable=False)
    verified_at = Column(DateTime(timezone=True), nullable=True)
    verification_status = Column(String(40), nullable=False, default="verified_official")
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    # Step 1 Qualification Structure & Freshness Governance
    issuing_authority = Column(String(255), nullable=True)
    education_level = Column(String(40), nullable=False, default="secondary")
    highest_grade = Column(String(60), nullable=True)
    subject_structure = Column(Text, nullable=True)
    exam_structure = Column(Text, nullable=True)
    academic_duration = Column(String(60), nullable=True)
    framework_version = Column(String(64), nullable=True)
    equivalency_classification = Column(String(40), nullable=False, default="reference_benchmark")
    verified_by = Column(String(255), nullable=True)
    verification_expires_at = Column(DateTime(timezone=True), nullable=True)
    freshness_status = Column(String(40), nullable=False, default="requires_manual_review", index=True)

    country = relationship("Country")


class RequirementChangeAudit(Base):
    """
    Sections 3, 4, 11, 12, 14: Immutable Administrative Change & Verification Audit Trail.
    Records every creation, edit, approval (verification), rejection, expiration, bulk import,
    and student-issue resolution on university requirements and sources.
    """
    __tablename__ = "requirement_change_audits"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    entity_type = Column(String(40), nullable=False, default="requirement", index=True)
    requirement_id = Column(
        UUID(as_uuid=True),
        ForeignKey("institution_requirements.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    source_id = Column(
        UUID(as_uuid=True),
        ForeignKey("requirement_sources.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    institution_id = Column(
        UUID(as_uuid=True),
        ForeignKey("institutions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    action = Column(String(50), nullable=False, index=True)
    # created | updated | verified | rejected | expired | bulk_imported | issue_reported | issue_resolved
    from_verification_status = Column(String(40), nullable=True)
    to_verification_status = Column(String(40), nullable=True)
    actor_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    actor_email = Column(String(255), nullable=True)
    actor_role = Column(String(40), nullable=False, default="admin")
    reason_or_notes = Column(Text, nullable=True)
    change_diff = Column(JSONB, default=dict, nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False, index=True)

    requirement = relationship("InstitutionRequirement", back_populates="change_audits")


class RequirementIssueReport(Base):
    """
    Section 12: Authenticated Student Report of Inaccurate / Outdated University Requirement.
    Allows students to flag suspected discrepancies with a suggested official source URL for
    administrative review — students never modify or approve official requirements directly.
    """
    __tablename__ = "requirement_issue_reports"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    application_id = Column(
        UUID(as_uuid=True),
        ForeignKey("applications.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    institution_id = Column(
        UUID(as_uuid=True),
        ForeignKey("institutions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    requirement_id = Column(
        UUID(as_uuid=True),
        ForeignKey("institution_requirements.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    reporter_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    applicant_pathway = Column(String(30), nullable=False)
    issue_type = Column(String(50), nullable=False, default="outdated_requirement")
    description = Column(Text, nullable=False)
    suggested_official_url = Column(Text, nullable=True)
    status = Column(String(30), nullable=False, default="open", index=True)
    # open | under_review | resolved | dismissed
    admin_resolution_notes = Column(Text, nullable=True)
    reviewed_by_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False, index=True)

    institution = relationship("Institution")
    requirement = relationship("InstitutionRequirement")
