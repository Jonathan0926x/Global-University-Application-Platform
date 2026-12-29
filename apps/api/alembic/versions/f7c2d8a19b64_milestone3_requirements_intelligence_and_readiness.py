"""Milestone 3: University Requirements Intelligence, Source Evidence, & Application Readiness Engine

Revision ID: f7c2d8a19b64
Revises: e4b9c2d71a83
Create Date: 2026-12-29 02:30:00.000000
"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "f7c2d8a19b64"
down_revision: Union[str, None] = "e4b9c2d71a83"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create `requirement_sources` table (Section 4)
    op.create_table(
        "requirement_sources",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "institution_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("institutions.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("country_code", sa.CHAR(length=2), nullable=True),
        sa.Column("source_title", sa.String(length=400), nullable=False),
        sa.Column("official_source_url", sa.Text(), nullable=False),
        sa.Column("publishing_institution", sa.String(length=300), nullable=False),
        sa.Column("evidence_summary", sa.Text(), nullable=True),
        sa.Column("source_type", sa.String(length=50), server_default="official_website", nullable=False),
        sa.Column(
            "verification_status",
            sa.String(length=40),
            server_default="official_source_unreviewed",
            nullable=False,
        ),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "verified_by_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("reviewer_name", sa.String(length=200), nullable=True),
        sa.Column("reviewer_notes", sa.Text(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_requirement_sources_institution_id", "requirement_sources", ["institution_id"])
    op.create_index("ix_requirement_sources_country_code", "requirement_sources", ["country_code"])
    op.create_index("ix_requirement_sources_verification_status", "requirement_sources", ["verification_status"])
    op.create_index("ix_requirement_sources_expires_at", "requirement_sources", ["expires_at"])
    op.create_index("ix_requirement_sources_is_active", "requirement_sources", ["is_active"])

    # 2. Extend `institution_requirements` (Sections 3 & 4)
    op.alter_column(
        "institution_requirements",
        "verification_status",
        existing_type=sa.String(length=30),
        type_=sa.String(length=40),
        existing_nullable=False,
    )
    op.add_column("institution_requirements", sa.Column("country_code", sa.CHAR(length=2), nullable=True))
    op.add_column(
        "institution_requirements",
        sa.Column(
            "requirement_category",
            sa.String(length=60),
            server_default="additional_institution_specific",
            nullable=False,
        ),
    )
    op.add_column(
        "institution_requirements",
        sa.Column("degree_level", sa.String(length=40), server_default="undergraduate", nullable=False),
    )
    op.add_column("institution_requirements", sa.Column("degree_name", sa.String(length=120), nullable=True))
    op.add_column(
        "institution_requirements",
        sa.Column("applicant_classification", sa.String(length=30), server_default="all", nullable=False),
    )
    op.add_column("institution_requirements", sa.Column("description_override", sa.Text(), nullable=True))
    op.add_column("institution_requirements", sa.Column("evidence_summary", sa.Text(), nullable=True))
    op.add_column("institution_requirements", sa.Column("fee_waiver_eligibility_notes", sa.Text(), nullable=True))
    op.add_column("institution_requirements", sa.Column("intake_term", sa.String(length=40), nullable=True))
    op.add_column("institution_requirements", sa.Column("application_cycle", sa.String(length=40), nullable=True))
    op.add_column(
        "institution_requirements",
        sa.Column(
            "rule_config",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
    )
    op.add_column(
        "institution_requirements",
        sa.Column(
            "source_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("requirement_sources.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column("institution_requirements", sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "institution_requirements",
        sa.Column(
            "verified_by_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column("institution_requirements", sa.Column("reviewer_name", sa.String(length=200), nullable=True))
    op.add_column("institution_requirements", sa.Column("reviewer_notes", sa.Text(), nullable=True))
    op.add_column("institution_requirements", sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True))

    op.create_index("ix_institution_requirements_country_code", "institution_requirements", ["country_code"])
    op.create_index(
        "ix_institution_requirements_requirement_category",
        "institution_requirements",
        ["requirement_category"],
    )
    op.create_index("ix_institution_requirements_degree_level", "institution_requirements", ["degree_level"])
    op.create_index(
        "ix_institution_requirements_applicant_classification",
        "institution_requirements",
        ["applicant_classification"],
    )
    op.create_index("ix_institution_requirements_intake_term", "institution_requirements", ["intake_term"])
    op.create_index(
        "ix_institution_requirements_application_cycle",
        "institution_requirements",
        ["application_cycle"],
    )
    op.create_index("ix_institution_requirements_source_id", "institution_requirements", ["source_id"])
    op.create_index("ix_institution_requirements_expires_at", "institution_requirements", ["expires_at"])
    op.create_index(
        "ix_inst_req_cat_verif",
        "institution_requirements",
        ["requirement_category", "verification_status", "country_code"],
    )

    # Backfill `country_code`, canonical `requirement_category`, `retrieved_at`, and 7-state `verification_status`
    op.execute(
        """
        UPDATE institution_requirements ir
        SET country_code = i.country_code,
            retrieved_at = COALESCE(ir.verified_at, ir.created_at),
            verification_status = CASE
                WHEN ir.verification_status = 'verified' THEN 'verified_official'
                ELSE ir.verification_status
            END
        FROM institutions i
        WHERE i.id = ir.institution_id
        """
    )
    op.execute(
        """
        UPDATE institution_requirements ir
        SET requirement_category = CASE
            WHEN rt.requirement_subtype IN ('high_school', 'high_school_conditional') THEN 'high_school_transcripts'
            WHEN rt.requirement_subtype = 'college_all' THEN 'college_transcripts'
            WHEN rt.requirement_type = 'english_proficiency' THEN 'english_proficiency'
            WHEN rt.requirement_subtype LIKE 'french%' THEN 'french_proficiency'
            WHEN rt.requirement_type = 'language_proficiency' THEN 'other_language_qualifications'
            WHEN rt.requirement_type IN ('standardized_test', 'national_exam', 'aptitude_assessment') THEN 'standardized_examinations'
            WHEN rt.requirement_type = 'personal_statement' THEN 'personal_statements'
            WHEN rt.requirement_type = 'recommendation_letter' THEN 'recommendations'
            WHEN rt.requirement_type = 'application_fee' THEN 'application_fees'
            WHEN rt.requirement_type = 'financial_documentation' THEN 'financial_documentation'
            WHEN rt.requirement_type IN ('credential_evaluation', 'certified_translation') THEN 'international_applicant_documents'
            WHEN rt.requirement_type = 'course_descriptions' THEN 'course_descriptions'
            WHEN rt.requirement_type IN ('minimum_credits', 'maximum_credits', 'associate_degree') THEN 'transfer_credits'
            WHEN rt.requirement_type IN ('prerequisite_courses', 'specific_coursework') THEN 'program_prerequisites'
            WHEN rt.requirement_type IN ('secondary_qualification', 'minimum_gpa', 'academic_standing') THEN 'academic_qualifications'
            ELSE 'additional_institution_specific'
        END
        FROM requirement_templates rt
        WHERE rt.id = ir.requirement_template_id
        """
    )

    # 3. Extend `deadlines` (Section 9)
    op.alter_column(
        "deadlines",
        "verification_status",
        existing_type=sa.String(length=30),
        type_=sa.String(length=40),
        existing_nullable=False,
    )
    op.add_column(
        "deadlines",
        sa.Column("applicant_classification", sa.String(length=30), server_default="all", nullable=False),
    )
    op.add_column(
        "deadlines",
        sa.Column("degree_level", sa.String(length=40), server_default="undergraduate", nullable=False),
    )
    op.add_column("deadlines", sa.Column("intake_date", sa.Date(), nullable=True))
    op.add_column("deadlines", sa.Column("application_cycle", sa.String(length=40), nullable=True))
    op.add_column(
        "deadlines",
        sa.Column("is_rolling", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )
    op.add_column(
        "deadlines",
        sa.Column(
            "source_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("requirement_sources.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column("deadlines", sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("deadlines", sa.Column("reviewer_name", sa.String(length=200), nullable=True))
    op.add_column("deadlines", sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True))

    op.create_index("ix_deadlines_applicant_classification", "deadlines", ["applicant_classification"])
    op.create_index("ix_deadlines_source_id", "deadlines", ["source_id"])
    op.create_index("ix_deadlines_expires_at", "deadlines", ["expires_at"])

    op.execute(
        """
        UPDATE deadlines
        SET retrieved_at = COALESCE(verified_at, created_at),
            is_rolling = CASE WHEN deadline_type = 'rolling' THEN TRUE ELSE FALSE END,
            verification_status = CASE
                WHEN verification_status = 'verified' THEN 'verified_official'
                ELSE verification_status
            END
        """
    )

    # 4. Create `institution_application_fees` (Section 9)
    op.create_table(
        "institution_application_fees",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "institution_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("institutions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("country_code", sa.CHAR(length=2), nullable=True),
        sa.Column("applicant_pathway", sa.String(length=30), server_default="all", nullable=False),
        sa.Column("applicant_classification", sa.String(length=30), server_default="all", nullable=False),
        sa.Column("degree_level", sa.String(length=40), server_default="undergraduate", nullable=False),
        sa.Column("program_name_filter", sa.String(length=200), nullable=True),
        sa.Column("academic_year", sa.String(length=9), nullable=False),
        sa.Column("intake_term", sa.String(length=40), nullable=True),
        sa.Column("application_cycle", sa.String(length=40), nullable=True),
        sa.Column("fee_amount", sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column("fee_currency", sa.CHAR(length=3), nullable=True),
        sa.Column("is_free_application", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("fee_waiver_available", sa.Boolean(), nullable=True),
        sa.Column("fee_waiver_eligibility_notes", sa.Text(), nullable=True),
        sa.Column("payment_notes", sa.Text(), nullable=True),
        sa.Column(
            "source_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("requirement_sources.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("official_source_url", sa.Text(), nullable=False),
        sa.Column("source_title", sa.String(length=400), nullable=False),
        sa.Column("publishing_institution", sa.String(length=300), nullable=False),
        sa.Column("verification_status", sa.String(length=40), server_default="verified_official", nullable=False),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "verified_by_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("reviewer_name", sa.String(length=200), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_current", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_inst_app_fees_institution_id", "institution_application_fees", ["institution_id"])
    op.create_index("ix_inst_app_fees_country_code", "institution_application_fees", ["country_code"])
    op.create_index("ix_inst_app_fees_applicant_pathway", "institution_application_fees", ["applicant_pathway"])
    op.create_index(
        "ix_inst_app_fees_applicant_classification",
        "institution_application_fees",
        ["applicant_classification"],
    )
    op.create_index("ix_inst_app_fees_academic_year", "institution_application_fees", ["academic_year"])
    op.create_index("ix_inst_app_fees_source_id", "institution_application_fees", ["source_id"])
    op.create_index(
        "ix_inst_app_fees_verification_status",
        "institution_application_fees",
        ["verification_status"],
    )
    op.create_index("ix_inst_app_fees_expires_at", "institution_application_fees", ["expires_at"])
    op.create_index("ix_inst_app_fees_is_current", "institution_application_fees", ["is_current"])

    # 5. Extend `country_qualifications` & `application_requirement_status` (Section 5)
    op.alter_column(
        "country_qualifications",
        "verification_status",
        existing_type=sa.String(length=30),
        type_=sa.String(length=40),
        existing_nullable=False,
    )
    op.add_column("country_qualifications", sa.Column("system_code", sa.String(length=40), nullable=True))
    op.add_column(
        "country_qualifications",
        sa.Column(
            "education_stages",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
    )
    op.add_column(
        "country_qualifications",
        sa.Column(
            "grading_details",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
    )
    op.add_column(
        "country_qualifications",
        sa.Column(
            "requires_manual_institutional_evaluation",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    )
    op.create_index("ix_country_qualifications_system_code", "country_qualifications", ["system_code"])
    op.execute(
        """
        UPDATE country_qualifications
        SET system_code = COALESCE(system_code, TRIM(country_code)),
            verification_status = CASE
                WHEN verification_status = 'verified' THEN 'verified_official'
                ELSE verification_status
            END
        """
    )

    op.alter_column(
        "application_requirement_status",
        "verification_status",
        existing_type=sa.String(length=30),
        type_=sa.String(length=40),
        existing_nullable=True,
    )

    # 6. Create `requirement_change_audits` (Sections 3, 4, 11, 12, 14)
    op.create_table(
        "requirement_change_audits",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("entity_type", sa.String(length=40), server_default="requirement", nullable=False),
        sa.Column(
            "requirement_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("institution_requirements.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "source_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("requirement_sources.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "institution_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("institutions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("action", sa.String(length=50), nullable=False),
        sa.Column("from_verification_status", sa.String(length=40), nullable=True),
        sa.Column("to_verification_status", sa.String(length=40), nullable=True),
        sa.Column(
            "actor_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("actor_email", sa.String(length=255), nullable=True),
        sa.Column("actor_role", sa.String(length=40), server_default="admin", nullable=False),
        sa.Column("reason_or_notes", sa.Text(), nullable=True),
        sa.Column(
            "change_diff",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_req_change_audits_entity_type", "requirement_change_audits", ["entity_type"])
    op.create_index("ix_req_change_audits_requirement_id", "requirement_change_audits", ["requirement_id"])
    op.create_index("ix_req_change_audits_source_id", "requirement_change_audits", ["source_id"])
    op.create_index("ix_req_change_audits_institution_id", "requirement_change_audits", ["institution_id"])
    op.create_index("ix_req_change_audits_action", "requirement_change_audits", ["action"])
    op.create_index("ix_req_change_audits_created_at", "requirement_change_audits", ["created_at"])

    # 7. Create `requirement_issue_reports` (Section 12)
    op.create_table(
        "requirement_issue_reports",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "application_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("applications.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "institution_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("institutions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "requirement_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("institution_requirements.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "reporter_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("applicant_pathway", sa.String(length=30), nullable=False),
        sa.Column("issue_type", sa.String(length=50), server_default="outdated_requirement", nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("suggested_official_url", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=30), server_default="open", nullable=False),
        sa.Column("admin_resolution_notes", sa.Text(), nullable=True),
        sa.Column(
            "reviewed_by_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_req_issue_reports_application_id", "requirement_issue_reports", ["application_id"])
    op.create_index("ix_req_issue_reports_institution_id", "requirement_issue_reports", ["institution_id"])
    op.create_index("ix_req_issue_reports_requirement_id", "requirement_issue_reports", ["requirement_id"])
    op.create_index("ix_req_issue_reports_reporter_user_id", "requirement_issue_reports", ["reporter_user_id"])
    op.create_index("ix_req_issue_reports_status", "requirement_issue_reports", ["status"])
    op.create_index("ix_req_issue_reports_created_at", "requirement_issue_reports", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_req_issue_reports_created_at", table_name="requirement_issue_reports")
    op.drop_index("ix_req_issue_reports_status", table_name="requirement_issue_reports")
    op.drop_index("ix_req_issue_reports_reporter_user_id", table_name="requirement_issue_reports")
    op.drop_index("ix_req_issue_reports_requirement_id", table_name="requirement_issue_reports")
    op.drop_index("ix_req_issue_reports_institution_id", table_name="requirement_issue_reports")
    op.drop_index("ix_req_issue_reports_application_id", table_name="requirement_issue_reports")
    op.drop_table("requirement_issue_reports")

    op.drop_index("ix_req_change_audits_created_at", table_name="requirement_change_audits")
    op.drop_index("ix_req_change_audits_action", table_name="requirement_change_audits")
    op.drop_index("ix_req_change_audits_institution_id", table_name="requirement_change_audits")
    op.drop_index("ix_req_change_audits_source_id", table_name="requirement_change_audits")
    op.drop_index("ix_req_change_audits_requirement_id", table_name="requirement_change_audits")
    op.drop_index("ix_req_change_audits_entity_type", table_name="requirement_change_audits")
    op.drop_table("requirement_change_audits")

    op.execute(
        """
        UPDATE application_requirement_status
        SET verification_status = SUBSTRING(verification_status FROM 1 FOR 30)
        WHERE verification_status IS NOT NULL AND LENGTH(verification_status) > 30
        """
    )
    op.alter_column(
        "application_requirement_status",
        "verification_status",
        existing_type=sa.String(length=40),
        type_=sa.String(length=30),
        existing_nullable=True,
    )

    op.execute(
        """
        UPDATE country_qualifications
        SET verification_status = CASE
            WHEN verification_status = 'verified_official' THEN 'verified'
            ELSE SUBSTRING(verification_status FROM 1 FOR 30)
        END
        """
    )
    op.drop_index("ix_country_qualifications_system_code", table_name="country_qualifications")
    op.drop_column("country_qualifications", "requires_manual_institutional_evaluation")
    op.drop_column("country_qualifications", "grading_details")
    op.drop_column("country_qualifications", "education_stages")
    op.drop_column("country_qualifications", "system_code")
    op.alter_column(
        "country_qualifications",
        "verification_status",
        existing_type=sa.String(length=40),
        type_=sa.String(length=30),
        existing_nullable=False,
    )

    op.drop_index("ix_inst_app_fees_is_current", table_name="institution_application_fees")
    op.drop_index("ix_inst_app_fees_expires_at", table_name="institution_application_fees")
    op.drop_index("ix_inst_app_fees_verification_status", table_name="institution_application_fees")
    op.drop_index("ix_inst_app_fees_source_id", table_name="institution_application_fees")
    op.drop_index("ix_inst_app_fees_academic_year", table_name="institution_application_fees")
    op.drop_index("ix_inst_app_fees_applicant_classification", table_name="institution_application_fees")
    op.drop_index("ix_inst_app_fees_applicant_pathway", table_name="institution_application_fees")
    op.drop_index("ix_inst_app_fees_country_code", table_name="institution_application_fees")
    op.drop_index("ix_inst_app_fees_institution_id", table_name="institution_application_fees")
    op.drop_table("institution_application_fees")

    op.execute(
        """
        UPDATE deadlines
        SET verification_status = CASE
            WHEN verification_status = 'verified_official' THEN 'verified'
            ELSE SUBSTRING(verification_status FROM 1 FOR 30)
        END
        """
    )
    op.drop_index("ix_deadlines_expires_at", table_name="deadlines")
    op.drop_index("ix_deadlines_source_id", table_name="deadlines")
    op.drop_index("ix_deadlines_applicant_classification", table_name="deadlines")
    op.drop_column("deadlines", "expires_at")
    op.drop_column("deadlines", "reviewer_name")
    op.drop_column("deadlines", "retrieved_at")
    op.drop_column("deadlines", "source_id")
    op.drop_column("deadlines", "is_rolling")
    op.drop_column("deadlines", "application_cycle")
    op.drop_column("deadlines", "intake_date")
    op.drop_column("deadlines", "degree_level")
    op.drop_column("deadlines", "applicant_classification")
    op.alter_column(
        "deadlines",
        "verification_status",
        existing_type=sa.String(length=40),
        type_=sa.String(length=30),
        existing_nullable=False,
    )

    op.execute(
        """
        UPDATE institution_requirements
        SET verification_status = CASE
            WHEN verification_status = 'verified_official' THEN 'verified'
            ELSE SUBSTRING(verification_status FROM 1 FOR 30)
        END
        """
    )
    op.drop_index("ix_inst_req_cat_verif", table_name="institution_requirements")
    op.drop_index("ix_institution_requirements_expires_at", table_name="institution_requirements")
    op.drop_index("ix_institution_requirements_source_id", table_name="institution_requirements")
    op.drop_index("ix_institution_requirements_application_cycle", table_name="institution_requirements")
    op.drop_index("ix_institution_requirements_intake_term", table_name="institution_requirements")
    op.drop_index("ix_institution_requirements_applicant_classification", table_name="institution_requirements")
    op.drop_index("ix_institution_requirements_degree_level", table_name="institution_requirements")
    op.drop_index("ix_institution_requirements_requirement_category", table_name="institution_requirements")
    op.drop_index("ix_institution_requirements_country_code", table_name="institution_requirements")

    op.drop_column("institution_requirements", "expires_at")
    op.drop_column("institution_requirements", "reviewer_notes")
    op.drop_column("institution_requirements", "reviewer_name")
    op.drop_column("institution_requirements", "verified_by_user_id")
    op.drop_column("institution_requirements", "retrieved_at")
    op.drop_column("institution_requirements", "source_id")
    op.drop_column("institution_requirements", "rule_config")
    op.drop_column("institution_requirements", "application_cycle")
    op.drop_column("institution_requirements", "intake_term")
    op.drop_column("institution_requirements", "fee_waiver_eligibility_notes")
    op.drop_column("institution_requirements", "evidence_summary")
    op.drop_column("institution_requirements", "description_override")
    op.drop_column("institution_requirements", "applicant_classification")
    op.drop_column("institution_requirements", "degree_name")
    op.drop_column("institution_requirements", "degree_level")
    op.drop_column("institution_requirements", "requirement_category")
    op.drop_column("institution_requirements", "country_code")

    op.alter_column(
        "institution_requirements",
        "verification_status",
        existing_type=sa.String(length=40),
        type_=sa.String(length=30),
        existing_nullable=False,
    )

    op.drop_index("ix_requirement_sources_is_active", table_name="requirement_sources")
    op.drop_index("ix_requirement_sources_expires_at", table_name="requirement_sources")
    op.drop_index("ix_requirement_sources_verification_status", table_name="requirement_sources")
    op.drop_index("ix_requirement_sources_country_code", table_name="requirement_sources")
    op.drop_index("ix_requirement_sources_institution_id", table_name="requirement_sources")
    op.drop_table("requirement_sources")
