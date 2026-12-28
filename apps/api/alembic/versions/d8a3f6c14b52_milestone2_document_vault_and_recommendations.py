"""Milestone 2: Secure Document Vault, Versioning, Application Document Attachments, & Recommendation Lifecycle

Revision ID: d8a3f6c14b52
Revises: c7f4a2d91e30
Create Date: 2026-12-27 23:05:00.000000
"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "d8a3f6c14b52"
down_revision: Union[str, None] = "c7f4a2d91e30"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Extend existing `documents` table
    op.add_column(
        "documents",
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column("documents", sa.Column("display_name", sa.String(length=300), nullable=True))
    op.add_column(
        "documents",
        sa.Column("verification_status", sa.String(length=40), server_default="self_uploaded", nullable=False),
    )
    op.add_column("documents", sa.Column("expires_at", sa.Date(), nullable=True))
    op.add_column(
        "documents",
        sa.Column("institution_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "documents",
        sa.Column("current_version_number", sa.Integer(), server_default="1", nullable=False),
    )
    op.add_column(
        "documents",
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
    )
    op.alter_column(
        "documents",
        "document_category",
        existing_type=sa.String(length=50),
        type_=sa.String(length=60),
        existing_nullable=True,
    )
    op.create_index("ix_documents_owner_user_id", "documents", ["owner_user_id"], unique=False)
    op.create_index("ix_documents_institution_id", "documents", ["institution_id"], unique=False)
    op.create_index("ix_documents_document_category", "documents", ["document_category"], unique=False)
    op.create_foreign_key(
        "fk_documents_owner_user_id_users",
        "documents",
        "users",
        ["owner_user_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_documents_institution_id_institutions",
        "documents",
        "institutions",
        ["institution_id"],
        ["id"],
        ondelete="SET NULL",
    )

    # Backfill owner_user_id & display_name on any pre-existing documents
    op.execute(
        """
        UPDATE documents d
        SET owner_user_id = sp.user_id,
            display_name = COALESCE(d.display_name, d.original_filename),
            updated_at = COALESCE(d.updated_at, d.uploaded_at)
        FROM student_profiles sp
        WHERE d.profile_id = sp.id
        """
    )

    # 2. Create `document_versions`
    op.create_table(
        "document_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "document_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version_number", sa.Integer(), server_default="1", nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("file_type", sa.String(length=50), nullable=False),
        sa.Column("mime_type", sa.String(length=100), server_default="application/octet-stream", nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("file_sha256", sa.String(length=64), nullable=False),
        sa.Column("storage_backend", sa.String(length=32), server_default="local", nullable=False),
        sa.Column("storage_key", sa.String(length=500), nullable=True),
        sa.Column("storage_path", sa.String(length=500), nullable=False),
        sa.Column("is_encrypted", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("scan_status", sa.String(length=32), server_default="uploaded", nullable=False),
        sa.Column("scan_engine", sa.String(length=64), nullable=True),
        sa.Column("scan_details", sa.Text(), nullable=True),
        sa.Column("scanned_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "uploaded_by_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("change_notes", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("document_id", "version_number", name="uq_doc_version_doc_num"),
    )
    op.create_index("ix_document_versions_document_id", "document_versions", ["document_id"], unique=False)
    op.create_index("ix_document_versions_file_sha256", "document_versions", ["file_sha256"], unique=False)

    # Backfill initial version 1 rows for existing documents
    op.execute(
        """
        INSERT INTO document_versions (
            id, document_id, version_number, original_filename, file_type, mime_type,
            file_size_bytes, file_sha256, storage_backend, storage_key, storage_path,
            is_encrypted, scan_status, scan_engine, scan_details, scanned_at,
            uploaded_by_user_id, change_notes, created_at
        )
        SELECT
            d.id, d.id, 1, d.original_filename, d.file_type, COALESCE(d.mime_type, 'application/octet-stream'),
            d.file_size_bytes, d.file_sha256, COALESCE(d.storage_backend, 'local'), d.storage_key, d.storage_path,
            COALESCE(d.is_encrypted, false), COALESCE(d.scan_status, 'uploaded'), d.scan_engine, d.scan_details, d.scanned_at,
            d.owner_user_id, 'Initial uploaded version', d.uploaded_at
        FROM documents d
        ON CONFLICT (document_id, version_number) DO NOTHING
        """
    )

    # 3. Create `document_scan_results`
    op.create_table(
        "document_scan_results",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "document_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version_number", sa.Integer(), server_default="1", nullable=False),
        sa.Column("scan_status", sa.String(length=32), nullable=False),
        sa.Column("scan_engine", sa.String(length=64), nullable=True),
        sa.Column("scan_details", sa.Text(), nullable=True),
        sa.Column("file_sha256", sa.String(length=64), nullable=False),
        sa.Column("scanned_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_document_scan_results_document_id", "document_scan_results", ["document_id"], unique=False)

    # 4. Create `document_upload_sessions`
    op.create_table(
        "document_upload_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "profile_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("student_profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "owner_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("expected_filename", sa.String(length=255), nullable=False),
        sa.Column("display_name", sa.String(length=300), nullable=True),
        sa.Column("document_category", sa.String(length=60), nullable=False),
        sa.Column("expected_mime_type", sa.String(length=100), nullable=False),
        sa.Column("expected_size_bytes", sa.Integer(), nullable=False),
        sa.Column(
            "institution_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("institutions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("upload_token_hash", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=32), server_default="authorized", nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "completed_document_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("documents.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("failure_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_document_upload_sessions_profile_id", "document_upload_sessions", ["profile_id"], unique=False)
    op.create_index("ix_document_upload_sessions_owner_user_id", "document_upload_sessions", ["owner_user_id"], unique=False)
    op.create_index("ix_document_upload_sessions_upload_token_hash", "document_upload_sessions", ["upload_token_hash"], unique=True)
    op.create_index("ix_document_upload_sessions_status", "document_upload_sessions", ["status"], unique=False)

    # 5. Create `application_vault_documents`
    op.create_table(
        "application_vault_documents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "profile_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("student_profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "application_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("applications.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "document_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "approved_version_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("document_versions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("approved_version_number", sa.Integer(), server_default="1", nullable=False),
        sa.Column("approved_filename", sa.String(length=255), nullable=False),
        sa.Column("approved_display_name", sa.String(length=300), nullable=True),
        sa.Column("approved_file_sha256", sa.String(length=64), nullable=False),
        sa.Column("approved_storage_key", sa.String(length=500), nullable=True),
        sa.Column("approved_storage_path", sa.String(length=500), nullable=False),
        sa.Column("document_category", sa.String(length=60), nullable=False),
        sa.Column(
            "requirement_status_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("application_requirement_status.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("requirement_label", sa.String(length=300), nullable=True),
        sa.Column("is_required", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("status", sa.String(length=40), server_default="attached", nullable=False),
        sa.Column("is_locked_on_submit", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("student_confirmed_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("application_id", "document_id", name="uq_app_vault_doc_app_doc"),
    )
    op.create_index("ix_app_vault_docs_profile_id", "application_vault_documents", ["profile_id"], unique=False)
    op.create_index("ix_app_vault_docs_application_id", "application_vault_documents", ["application_id"], unique=False)
    op.create_index("ix_app_vault_docs_document_id", "application_vault_documents", ["document_id"], unique=False)
    op.create_index("ix_app_vault_docs_category", "application_vault_documents", ["document_category"], unique=False)

    # 6. Extend `student_recommenders`
    op.add_column(
        "student_recommenders",
        sa.Column("institution_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "student_recommenders",
        sa.Column("invitation_status", sa.String(length=40), server_default="not_requested", nullable=False),
    )
    op.add_column(
        "student_recommenders",
        sa.Column("last_invited_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_student_recommenders_institution_id",
        "student_recommenders",
        "institutions",
        ["institution_id"],
        ["id"],
        ondelete="SET NULL",
    )

    # 7. Create `recommender_invitations`, `recommendation_submissions`, `recommendation_status_history`
    op.create_table(
        "recommender_invitations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "profile_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("student_profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "owner_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "recommender_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("student_recommenders.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "application_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("applications.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("applicant_pathway", sa.String(length=30), server_default="first_year", nullable=False),
        sa.Column("recommendation_type", sa.String(length=80), server_default="academic_teacher", nullable=False),
        sa.Column("purpose_note", sa.Text(), nullable=True),
        sa.Column("allow_reuse", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("is_confidential", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("student_waived_right_of_access", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("token_hash", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=40), server_default="not_requested", nullable=False),
        sa.Column("email_provider", sa.String(length=40), nullable=True),
        sa.Column("email_delivery_status", sa.String(length=40), server_default="not_attempted", nullable=False),
        sa.Column("email_delivery_error", sa.Text(), nullable=True),
        sa.Column("deadline_date", sa.Date(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("draft_relationship_confirmed", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("draft_relationship_details", sa.String(length=400), nullable=True),
        sa.Column("draft_letter_text", sa.Text(), nullable=True),
        sa.Column("draft_recommender_signature", sa.String(length=200), nullable=True),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_resent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_rec_invitations_profile_id", "recommender_invitations", ["profile_id"], unique=False)
    op.create_index("ix_rec_invitations_owner_user_id", "recommender_invitations", ["owner_user_id"], unique=False)
    op.create_index("ix_rec_invitations_recommender_id", "recommender_invitations", ["recommender_id"], unique=False)
    op.create_index("ix_rec_invitations_application_id", "recommender_invitations", ["application_id"], unique=False)
    op.create_index("ix_rec_invitations_pathway", "recommender_invitations", ["applicant_pathway"], unique=False)
    op.create_index("ix_rec_invitations_token_hash", "recommender_invitations", ["token_hash"], unique=True)
    op.create_index("ix_rec_invitations_status", "recommender_invitations", ["status"], unique=False)

    op.create_table(
        "recommendation_submissions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "invitation_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("recommender_invitations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "recommender_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("student_recommenders.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "profile_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("student_profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("submission_method", sa.String(length=40), nullable=False),
        sa.Column("confirmed_relationship", sa.String(length=400), nullable=False),
        sa.Column("recommender_name", sa.String(length=200), nullable=False),
        sa.Column("recommender_title", sa.String(length=200), nullable=True),
        sa.Column("recommender_organization", sa.String(length=300), nullable=True),
        sa.Column("recommender_signature", sa.String(length=200), nullable=False),
        sa.Column("letter_text", sa.Text(), nullable=True),
        sa.Column("uploaded_original_filename", sa.String(length=255), nullable=True),
        sa.Column("uploaded_mime_type", sa.String(length=100), nullable=True),
        sa.Column("uploaded_size_bytes", sa.Integer(), nullable=True),
        sa.Column("uploaded_sha256", sa.String(length=64), nullable=True),
        sa.Column("uploaded_storage_backend", sa.String(length=32), nullable=True),
        sa.Column("uploaded_storage_key", sa.String(length=500), nullable=True),
        sa.Column("uploaded_storage_path", sa.String(length=500), nullable=True),
        sa.Column("uploaded_is_encrypted", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("uploaded_scan_status", sa.String(length=32), nullable=True),
        sa.Column("uploaded_scan_engine", sa.String(length=64), nullable=True),
        sa.Column("is_confidential", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("confirmation_code", sa.String(length=64), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("invitation_id", name="uq_rec_submission_invitation"),
        sa.UniqueConstraint("confirmation_code", name="uq_rec_submission_confirmation_code"),
    )
    op.create_index("ix_rec_submissions_invitation_id", "recommendation_submissions", ["invitation_id"], unique=True)
    op.create_index("ix_rec_submissions_recommender_id", "recommendation_submissions", ["recommender_id"], unique=False)
    op.create_index("ix_rec_submissions_profile_id", "recommendation_submissions", ["profile_id"], unique=False)

    op.create_table(
        "recommendation_status_history",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "invitation_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("recommender_invitations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("from_status", sa.String(length=40), nullable=True),
        sa.Column("to_status", sa.String(length=40), nullable=False),
        sa.Column("actor_type", sa.String(length=30), nullable=False),
        sa.Column("note", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_rec_status_history_invitation_id", "recommendation_status_history", ["invitation_id"], unique=False)

    # 8. Extend `application_recommendations`
    op.add_column(
        "application_recommendations",
        sa.Column("invitation_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "application_recommendations",
        sa.Column("submission_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column("application_recommendations", sa.Column("deadline_date", sa.Date(), nullable=True))
    op.add_column(
        "application_recommendations",
        sa.Column("allow_reuse", sa.Boolean(), server_default=sa.text("true"), nullable=False),
    )
    op.create_index("ix_app_rec_invitation_id", "application_recommendations", ["invitation_id"], unique=False)
    op.create_index("ix_app_rec_submission_id", "application_recommendations", ["submission_id"], unique=False)
    op.create_foreign_key(
        "fk_app_rec_invitation_id",
        "application_recommendations",
        "recommender_invitations",
        ["invitation_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_app_rec_submission_id",
        "application_recommendations",
        "recommendation_submissions",
        ["submission_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint("fk_app_rec_submission_id", "application_recommendations", type_="foreignkey")
    op.drop_constraint("fk_app_rec_invitation_id", "application_recommendations", type_="foreignkey")
    op.drop_index("ix_app_rec_submission_id", table_name="application_recommendations")
    op.drop_index("ix_app_rec_invitation_id", table_name="application_recommendations")
    op.drop_column("application_recommendations", "allow_reuse")
    op.drop_column("application_recommendations", "deadline_date")
    op.drop_column("application_recommendations", "submission_id")
    op.drop_column("application_recommendations", "invitation_id")

    op.drop_index("ix_rec_status_history_invitation_id", table_name="recommendation_status_history")
    op.drop_table("recommendation_status_history")

    op.drop_index("ix_rec_submissions_profile_id", table_name="recommendation_submissions")
    op.drop_index("ix_rec_submissions_recommender_id", table_name="recommendation_submissions")
    op.drop_index("ix_rec_submissions_invitation_id", table_name="recommendation_submissions")
    op.drop_table("recommendation_submissions")

    op.drop_index("ix_rec_invitations_status", table_name="recommender_invitations")
    op.drop_index("ix_rec_invitations_token_hash", table_name="recommender_invitations")
    op.drop_index("ix_rec_invitations_pathway", table_name="recommender_invitations")
    op.drop_index("ix_rec_invitations_application_id", table_name="recommender_invitations")
    op.drop_index("ix_rec_invitations_recommender_id", table_name="recommender_invitations")
    op.drop_index("ix_rec_invitations_owner_user_id", table_name="recommender_invitations")
    op.drop_index("ix_rec_invitations_profile_id", table_name="recommender_invitations")
    op.drop_table("recommender_invitations")

    op.drop_constraint("fk_student_recommenders_institution_id", "student_recommenders", type_="foreignkey")
    op.drop_column("student_recommenders", "last_invited_at")
    op.drop_column("student_recommenders", "invitation_status")
    op.drop_column("student_recommenders", "institution_id")

    op.drop_index("ix_app_vault_docs_category", table_name="application_vault_documents")
    op.drop_index("ix_app_vault_docs_document_id", table_name="application_vault_documents")
    op.drop_index("ix_app_vault_docs_application_id", table_name="application_vault_documents")
    op.drop_index("ix_app_vault_docs_profile_id", table_name="application_vault_documents")
    op.drop_table("application_vault_documents")

    op.drop_index("ix_document_upload_sessions_status", table_name="document_upload_sessions")
    op.drop_index("ix_document_upload_sessions_upload_token_hash", table_name="document_upload_sessions")
    op.drop_index("ix_document_upload_sessions_owner_user_id", table_name="document_upload_sessions")
    op.drop_index("ix_document_upload_sessions_profile_id", table_name="document_upload_sessions")
    op.drop_table("document_upload_sessions")

    op.drop_index("ix_document_scan_results_document_id", table_name="document_scan_results")
    op.drop_table("document_scan_results")

    op.drop_index("ix_document_versions_file_sha256", table_name="document_versions")
    op.drop_index("ix_document_versions_document_id", table_name="document_versions")
    op.drop_table("document_versions")

    op.drop_constraint("fk_documents_institution_id_institutions", "documents", type_="foreignkey")
    op.drop_constraint("fk_documents_owner_user_id_users", "documents", type_="foreignkey")
    op.drop_index("ix_documents_document_category", table_name="documents")
    op.drop_index("ix_documents_institution_id", table_name="documents")
    op.drop_index("ix_documents_owner_user_id", table_name="documents")
    op.alter_column(
        "documents",
        "document_category",
        existing_type=sa.String(length=60),
        type_=sa.String(length=50),
        existing_nullable=True,
    )
    op.drop_column("documents", "updated_at")
    op.drop_column("documents", "current_version_number")
    op.drop_column("documents", "institution_id")
    op.drop_column("documents", "expires_at")
    op.drop_column("documents", "verification_status")
    op.drop_column("documents", "display_name")
    op.drop_column("documents", "owner_user_id")
