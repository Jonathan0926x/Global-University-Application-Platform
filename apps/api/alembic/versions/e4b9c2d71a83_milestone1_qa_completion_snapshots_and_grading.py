"""Milestone 1 QA Remediation: Profile Completion States, Snapshot Version History, & International Grade Precision

Revision ID: e4b9c2d71a83
Revises: d8a3f6c14b52
Create Date: 2026-12-28 16:35:00.000000
"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "e4b9c2d71a83"
down_revision: Union[str, None] = "d8a3f6c14b52"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. StudentProfile explicit activities_status (not_specified | has_activities | no_activities | prefer_not_to_disclose)
    op.add_column(
        "student_profiles",
        sa.Column("activities_status", sa.String(length=40), server_default="not_specified", nullable=False),
    )
    op.execute(
        """
        UPDATE student_profiles sp
        SET activities_status = 'has_activities'
        WHERE EXISTS (
            SELECT 1 FROM extracurricular_activities ea WHERE ea.profile_id = sp.id
        )
        """
    )

    # 2. FirstYearProfile precision & international education system metadata
    op.alter_column(
        "first_year_profiles",
        "secondary_gpa",
        existing_type=sa.Numeric(precision=6, scale=2),
        type_=sa.Numeric(precision=8, scale=4),
        existing_nullable=True,
    )
    op.alter_column(
        "first_year_profiles",
        "secondary_gpa_scale",
        existing_type=sa.Numeric(precision=6, scale=2),
        type_=sa.Numeric(precision=8, scale=4),
        existing_nullable=True,
    )
    op.add_column(
        "first_year_profiles",
        sa.Column(
            "subject_grades",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
    )
    op.add_column(
        "first_year_profiles",
        sa.Column(
            "education_system_details",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
    )
    op.add_column(
        "first_year_profiles",
        sa.Column(
            "grade_verification_status",
            sa.String(length=40),
            server_default="self_reported",
            nullable=False,
        ),
    )

    # 3. TransferProfile explicit coursework_entry_status, precision, & international grading metadata
    op.add_column(
        "transfer_profiles",
        sa.Column("coursework_entry_status", sa.String(length=40), server_default="not_entered", nullable=False),
    )
    op.alter_column(
        "transfer_profiles",
        "cumulative_college_gpa",
        existing_type=sa.Numeric(precision=6, scale=2),
        type_=sa.Numeric(precision=8, scale=4),
        existing_nullable=True,
    )
    op.alter_column(
        "transfer_profiles",
        "gpa_scale",
        existing_type=sa.Numeric(precision=6, scale=2),
        type_=sa.Numeric(precision=8, scale=4),
        existing_nullable=True,
    )
    op.add_column(
        "transfer_profiles",
        sa.Column(
            "subject_grades",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
    )
    op.add_column(
        "transfer_profiles",
        sa.Column(
            "education_system_details",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
    )
    op.add_column(
        "transfer_profiles",
        sa.Column(
            "grade_verification_status",
            sa.String(length=40),
            server_default="self_reported",
            nullable=False,
        ),
    )
    # Backfill coursework_entry_status deterministically from existing coursework & import_coursework_later
    op.execute(
        """
        UPDATE transfer_profiles tp
        SET coursework_entry_status = CASE
            WHEN EXISTS (
                SELECT 1
                FROM enrollment_records er
                JOIN courses c ON c.enrollment_id = er.id
                WHERE er.profile_id = tp.profile_id
                  AND er.enrollment_type IN ('community_college', 'undergraduate', 'technical_college', 'university')
            ) AND tp.import_coursework_later = TRUE THEN 'partially_entered'
            WHEN EXISTS (
                SELECT 1
                FROM enrollment_records er
                JOIN courses c ON c.enrollment_id = er.id
                WHERE er.profile_id = tp.profile_id
                  AND er.enrollment_type IN ('community_college', 'undergraduate', 'technical_college', 'university')
            ) THEN 'completed'
            WHEN tp.import_coursework_later = TRUE THEN 'intentionally_deferred'
            ELSE 'not_entered'
        END
        """
    )

    # 4. EnrollmentRecord decimal precision & curriculum string length
    op.alter_column(
        "enrollment_records",
        "degree_type",
        existing_type=sa.String(length=50),
        type_=sa.String(length=120),
        existing_nullable=True,
    )
    op.alter_column(
        "enrollment_records",
        "cumulative_gpa",
        existing_type=sa.Numeric(precision=6, scale=2),
        type_=sa.Numeric(precision=8, scale=4),
        existing_nullable=True,
    )
    op.alter_column(
        "enrollment_records",
        "gpa_scale",
        existing_type=sa.Numeric(precision=6, scale=2),
        type_=sa.Numeric(precision=8, scale=4),
        existing_nullable=True,
    )

    # 5. Application draft/reopen snapshot audit history
    op.add_column(
        "applications",
        sa.Column(
            "profile_snapshot_history",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column("applications", "profile_snapshot_history")

    op.alter_column(
        "enrollment_records",
        "gpa_scale",
        existing_type=sa.Numeric(precision=8, scale=4),
        type_=sa.Numeric(precision=6, scale=2),
        existing_nullable=True,
    )
    op.alter_column(
        "enrollment_records",
        "cumulative_gpa",
        existing_type=sa.Numeric(precision=8, scale=4),
        type_=sa.Numeric(precision=6, scale=2),
        existing_nullable=True,
    )
    op.alter_column(
        "enrollment_records",
        "degree_type",
        existing_type=sa.String(length=120),
        type_=sa.String(length=50),
        existing_nullable=True,
    )

    op.drop_column("transfer_profiles", "grade_verification_status")
    op.drop_column("transfer_profiles", "education_system_details")
    op.drop_column("transfer_profiles", "subject_grades")
    op.alter_column(
        "transfer_profiles",
        "gpa_scale",
        existing_type=sa.Numeric(precision=8, scale=4),
        type_=sa.Numeric(precision=6, scale=2),
        existing_nullable=True,
    )
    op.alter_column(
        "transfer_profiles",
        "cumulative_college_gpa",
        existing_type=sa.Numeric(precision=8, scale=4),
        type_=sa.Numeric(precision=6, scale=2),
        existing_nullable=True,
    )
    op.drop_column("transfer_profiles", "coursework_entry_status")

    op.drop_column("first_year_profiles", "grade_verification_status")
    op.drop_column("first_year_profiles", "education_system_details")
    op.drop_column("first_year_profiles", "subject_grades")
    op.alter_column(
        "first_year_profiles",
        "secondary_gpa_scale",
        existing_type=sa.Numeric(precision=8, scale=4),
        type_=sa.Numeric(precision=6, scale=2),
        existing_nullable=True,
    )
    op.alter_column(
        "first_year_profiles",
        "secondary_gpa",
        existing_type=sa.Numeric(precision=8, scale=4),
        type_=sa.Numeric(precision=6, scale=2),
        existing_nullable=True,
    )

    op.drop_column("student_profiles", "activities_status")
