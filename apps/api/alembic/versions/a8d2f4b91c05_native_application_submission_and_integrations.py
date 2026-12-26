"""Native Application Builder, Dynamic Conditional Questions, Confidential Recommender Access, University Integration Registry, and Submission Lifecycle.

Revision ID: a8d2f4b91c05
Revises: f4a9c2e81b37
Create Date: 2026-12-26 00:55:00.000000
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "a8d2f4b91c05"
down_revision = "f4a9c2e81b37"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. Extend applications for Native Application Builder & Submission Engine
    op.add_column(
        "applications",
        sa.Column("builder_data", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
    )
    op.add_column("applications", sa.Column("student_confirmed_review_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("applications", sa.Column("student_submission_consent_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("applications", sa.Column("submission_method", sa.String(length=60), nullable=True))
    op.add_column("applications", sa.Column("submission_reference_id", sa.String(length=160), nullable=True))
    op.add_column("applications", sa.Column("last_submission_error", sa.Text(), nullable=True))

    # 2. Extend application_question_prompts & student_question_responses for Dynamic Conditional Question Engine
    op.add_column(
        "application_question_prompts",
        sa.Column("section_key", sa.String(length=50), nullable=False, server_default="university_questions"),
    )
    op.add_column(
        "application_question_prompts",
        sa.Column("conditional_rule", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column(
        "application_question_prompts",
        sa.Column("allow_reuse", sa.Boolean(), nullable=False, server_default=sa.text("true")),
    )
    op.add_column("application_question_prompts", sa.Column("help_text", sa.Text(), nullable=True))
    op.add_column(
        "application_question_prompts",
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
    )

    op.add_column(
        "student_question_responses",
        sa.Column(
            "document_record_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("student_document_records.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )

    # 3. Extend application_recommendations for Secure Confidential Recommender Portal
    op.add_column(
        "application_recommendations",
        sa.Column("is_confidential", sa.Boolean(), nullable=False, server_default=sa.text("true")),
    )
    op.add_column(
        "application_recommendations",
        sa.Column("student_waived_right_of_access", sa.Boolean(), nullable=False, server_default=sa.text("true")),
    )
    op.add_column("application_recommendations", sa.Column("invite_token_hash", sa.String(length=128), nullable=True))
    op.add_column("application_recommendations", sa.Column("invite_expires_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("application_recommendations", sa.Column("confidential_letter_text", sa.Text(), nullable=True))
    op.add_column("application_recommendations", sa.Column("recommender_signature", sa.String(length=200), nullable=True))
    op.add_column(
        "application_recommendations",
        sa.Column("submitted_via_uniglobe", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.create_index(
        "ix_application_recommendations_invite_token_hash",
        "application_recommendations",
        ["invite_token_hash"],
        unique=True,
    )

    # 4. University Submission Integration Directory (Part D)
    op.create_table(
        "university_submission_integrations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "institution_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("institutions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("official_institution_name", sa.String(length=500), nullable=False),
        sa.Column(
            "supported_applicant_pathways",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[\"first_year\", \"transfer\"]'::jsonb"),
        ),
        sa.Column("submission_method", sa.String(length=60), nullable=False, server_default="external_portal"),
        sa.Column("integration_provider", sa.String(length=120), nullable=False, server_default="external_portal"),
        sa.Column("integration_status", sa.String(length=40), nullable=False, server_default="not_integrated"),
        sa.Column("official_source_name", sa.String(length=200), nullable=True),
        sa.Column("official_source_url", sa.Text(), nullable=True),
        sa.Column("authorization_status", sa.String(length=50), nullable=False, server_default="none"),
        sa.Column("authorization_reference", sa.String(length=200), nullable=True),
        sa.Column("credential_env_key", sa.String(length=120), nullable=True),
        sa.Column("endpoint_url", sa.Text(), nullable=True),
        sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "supported_application_fields",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "supported_attachments",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("supports_status_tracking", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("supports_cancellation", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index(
        "ix_univ_sub_integrations_institution_id",
        "university_submission_integrations",
        ["institution_id"],
        unique=True,
    )
    op.create_index(
        "ix_univ_sub_integrations_status",
        "university_submission_integrations",
        ["integration_status"],
    )
    op.create_index(
        "ix_univ_sub_integrations_method",
        "university_submission_integrations",
        ["submission_method"],
    )

    # 5. Application Submission Attempts Audit Table (Part E)
    op.create_table(
        "application_submission_attempts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "application_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("applications.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "student_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "profile_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("student_profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "institution_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("institutions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("applicant_type", sa.String(length=30), nullable=False),
        sa.Column("provider_category", sa.String(length=60), nullable=False),
        sa.Column("provider_name", sa.String(length=120), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("result_status", sa.String(length=50), nullable=False),
        sa.Column("provider_reference", sa.String(length=160), nullable=True),
        sa.Column("error_classification", sa.String(length=80), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("payload_sha256", sa.String(length=64), nullable=True),
        sa.Column(
            "submitted_payload_snapshot",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "confirmation_details",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("consent_confirmed", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("attempted_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("application_id", "idempotency_key", name="uq_submission_attempt_app_idempotency"),
    )
    op.create_index("ix_app_sub_attempts_application_id", "application_submission_attempts", ["application_id"])
    op.create_index("ix_app_sub_attempts_profile_id", "application_submission_attempts", ["profile_id"])
    op.create_index("ix_app_sub_attempts_result_status", "application_submission_attempts", ["result_status"])

    # 6. Application Submission Receipts Table (Part E)
    op.create_table(
        "application_submission_receipts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "application_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("applications.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "attempt_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("application_submission_attempts.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "profile_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("student_profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "institution_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("institutions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("applicant_type", sa.String(length=30), nullable=False),
        sa.Column("receipt_number", sa.String(length=100), nullable=False),
        sa.Column("submission_channel", sa.String(length=80), nullable=False),
        sa.Column("status_label", sa.String(length=180), nullable=False),
        sa.Column("provider_category", sa.String(length=60), nullable=False),
        sa.Column("provider_reference", sa.String(length=160), nullable=True),
        sa.Column("external_portal_url", sa.Text(), nullable=True),
        sa.Column(
            "reentry_fields_required",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "sections_summary",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_app_sub_receipts_application_id", "application_submission_receipts", ["application_id"])
    op.create_index("ix_app_sub_receipts_receipt_number", "application_submission_receipts", ["receipt_number"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_app_sub_receipts_receipt_number", table_name="application_submission_receipts")
    op.drop_index("ix_app_sub_receipts_application_id", table_name="application_submission_receipts")
    op.drop_table("application_submission_receipts")

    op.drop_index("ix_app_sub_attempts_result_status", table_name="application_submission_attempts")
    op.drop_index("ix_app_sub_attempts_profile_id", table_name="application_submission_attempts")
    op.drop_index("ix_app_sub_attempts_application_id", table_name="application_submission_attempts")
    op.drop_table("application_submission_attempts")

    op.drop_index("ix_univ_sub_integrations_method", table_name="university_submission_integrations")
    op.drop_index("ix_univ_sub_integrations_status", table_name="university_submission_integrations")
    op.drop_index("ix_univ_sub_integrations_institution_id", table_name="university_submission_integrations")
    op.drop_table("university_submission_integrations")

    op.drop_index("ix_application_recommendations_invite_token_hash", table_name="application_recommendations")
    op.drop_column("application_recommendations", "submitted_via_uniglobe")
    op.drop_column("application_recommendations", "recommender_signature")
    op.drop_column("application_recommendations", "confidential_letter_text")
    op.drop_column("application_recommendations", "invite_expires_at")
    op.drop_column("application_recommendations", "invite_token_hash")
    op.drop_column("application_recommendations", "student_waived_right_of_access")
    op.drop_column("application_recommendations", "is_confidential")

    op.drop_column("student_question_responses", "document_record_id")
    op.drop_column("application_question_prompts", "sort_order")
    op.drop_column("application_question_prompts", "help_text")
    op.drop_column("application_question_prompts", "allow_reuse")
    op.drop_column("application_question_prompts", "conditional_rule")
    op.drop_column("application_question_prompts", "section_key")

    op.drop_column("applications", "last_submission_error")
    op.drop_column("applications", "submission_reference_id")
    op.drop_column("applications", "submission_method")
    op.drop_column("applications", "student_submission_consent_at")
    op.drop_column("applications", "student_confirmed_review_at")
    op.drop_column("applications", "builder_data")
