"""Catalog-Wide Institution Application Destination Verification Registry and Audit Log.

Revision ID: b3e9d4c18a22
Revises: a8d2f4b91c05
Create Date: 2026-12-26 13:35:00.000000
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "b3e9d4c18a22"
down_revision = "a8d2f4b91c05"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "institution_application_destinations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "institution_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("institutions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("official_institution_name", sa.String(length=500), nullable=False),
        sa.Column("country_code", sa.String(length=2), nullable=False),
        sa.Column("official_admissions_website", sa.Text(), nullable=True),
        sa.Column(
            "admissions_website_verified",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("actual_application_destination", sa.Text(), nullable=True),
        sa.Column("first_year_application_destination", sa.Text(), nullable=True),
        sa.Column("transfer_application_destination", sa.Text(), nullable=True),
        sa.Column(
            "supported_applicant_pathways",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[\"first_year\", \"transfer\"]'::jsonb"),
        ),
        sa.Column(
            "submission_method",
            sa.String(length=60),
            nullable=False,
            server_default="pending_verification",
        ),
        sa.Column("platform_name", sa.String(length=200), nullable=True),
        sa.Column(
            "verification_status",
            sa.String(length=40),
            nullable=False,
            server_default="pending_verification",
        ),
        sa.Column(
            "first_year_verified",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "transfer_verified",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("source_tier", sa.String(length=60), nullable=True),
        sa.Column("verification_source_name", sa.String(length=240), nullable=True),
        sa.Column("verification_source_url", sa.Text(), nullable=True),
        sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "verified_by_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("verification_notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index(
        "ix_inst_app_dest_institution_id",
        "institution_application_destinations",
        ["institution_id"],
        unique=True,
    )
    op.create_index(
        "ix_inst_app_dest_verification_status",
        "institution_application_destinations",
        ["verification_status"],
    )
    op.create_index(
        "ix_inst_app_dest_country_code",
        "institution_application_destinations",
        ["country_code"],
    )
    op.create_index(
        "ix_inst_app_dest_submission_method",
        "institution_application_destinations",
        ["submission_method"],
    )
    op.create_index(
        "ix_inst_app_dest_fy_verified",
        "institution_application_destinations",
        ["first_year_verified"],
    )
    op.create_index(
        "ix_inst_app_dest_tr_verified",
        "institution_application_destinations",
        ["transfer_verified"],
    )

    op.create_table(
        "institution_destination_audits",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "destination_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("institution_application_destinations.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "institution_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("institutions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("from_status", sa.String(length=40), nullable=True),
        sa.Column("to_status", sa.String(length=40), nullable=False),
        sa.Column("action", sa.String(length=60), nullable=False),
        sa.Column(
            "actor_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("actor_role", sa.String(length=40), nullable=False, server_default="system"),
        sa.Column("actor_email", sa.String(length=255), nullable=True),
        sa.Column(
            "previous_destinations_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "updated_destinations_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("verification_source_name", sa.String(length=240), nullable=True),
        sa.Column("verification_source_url", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index(
        "ix_inst_dest_audits_destination_id",
        "institution_destination_audits",
        ["destination_id"],
    )
    op.create_index(
        "ix_inst_dest_audits_institution_id",
        "institution_destination_audits",
        ["institution_id"],
    )
    op.create_index(
        "ix_inst_dest_audits_to_status",
        "institution_destination_audits",
        ["to_status"],
    )


def downgrade() -> None:
    op.drop_index("ix_inst_dest_audits_to_status", table_name="institution_destination_audits")
    op.drop_index("ix_inst_dest_audits_institution_id", table_name="institution_destination_audits")
    op.drop_index("ix_inst_dest_audits_destination_id", table_name="institution_destination_audits")
    op.drop_table("institution_destination_audits")

    op.drop_index("ix_inst_app_dest_tr_verified", table_name="institution_application_destinations")
    op.drop_index("ix_inst_app_dest_fy_verified", table_name="institution_application_destinations")
    op.drop_index("ix_inst_app_dest_submission_method", table_name="institution_application_destinations")
    op.drop_index("ix_inst_app_dest_country_code", table_name="institution_application_destinations")
    op.drop_index("ix_inst_app_dest_verification_status", table_name="institution_application_destinations")
    op.drop_index("ix_inst_app_dest_institution_id", table_name="institution_application_destinations")
    op.drop_table("institution_application_destinations")
