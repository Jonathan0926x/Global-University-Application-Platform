"""applicant_pathway_accounts_and_subprofiles

Revision ID: e7b3c9a41d08
Revises: d4e8b2c71a09
Create Date: 2026-12-25 15:25:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "e7b3c9a41d08"
down_revision: Union[str, None] = "d4e8b2c71a09"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Extend users table with permanent pathway & audit metadata
    op.add_column("users", sa.Column("applicant_type", sa.String(length=20), nullable=True))
    op.add_column("users", sa.Column("pathway_confirmed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("terms_accepted_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "users",
        sa.Column("pathway_change_count", sa.Integer(), nullable=False, server_default="0"),
    )
    op.create_index("ix_users_applicant_type", "users", ["applicant_type"], unique=False)

    # 2. Create first_year_profiles table
    op.create_table(
        "first_year_profiles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "profile_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("student_profiles.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("secondary_school_name", sa.String(length=300), nullable=True),
        sa.Column("secondary_school_country", sa.CHAR(length=2), nullable=True),
        sa.Column("secondary_school_city", sa.String(length=100), nullable=True),
        sa.Column("graduation_date", sa.Date(), nullable=True),
        sa.Column("high_school_curriculum", sa.String(length=120), nullable=True),
        sa.Column("examination_system", sa.String(length=120), nullable=True),
        sa.Column("predicted_or_final_results", sa.Text(), nullable=True),
        sa.Column("secondary_gpa", sa.Numeric(5, 2), nullable=True),
        sa.Column("secondary_gpa_scale", sa.Numeric(5, 2), nullable=True),
        sa.Column("counselor_name", sa.String(length=200), nullable=True),
        sa.Column("counselor_email", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
    )
    op.create_index("ix_first_year_profiles_profile_id", "first_year_profiles", ["profile_id"], unique=True)

    # 3. Create transfer_profiles table
    op.create_table(
        "transfer_profiles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "profile_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("student_profiles.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "current_institution_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("institutions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("current_institution_name", sa.String(length=300), nullable=True),
        sa.Column("current_institution_country", sa.CHAR(length=2), nullable=True),
        sa.Column("previous_institutions", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("academic_standing", sa.String(length=50), nullable=True),
        sa.Column("cumulative_college_gpa", sa.Numeric(4, 2), nullable=True),
        sa.Column("gpa_scale", sa.Numeric(4, 2), nullable=True),
        sa.Column("earned_credits", sa.Numeric(6, 1), nullable=True),
        sa.Column("credit_system", sa.String(length=40), nullable=True),
        sa.Column("intended_transfer_major", sa.String(length=200), nullable=True),
        sa.Column("transcript_status", sa.String(length=40), nullable=True),
        sa.Column("syllabus_status", sa.String(length=40), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
    )
    op.create_index("ix_transfer_profiles_profile_id", "transfer_profiles", ["profile_id"], unique=True)

    # 4. Create pathway_change_logs audit table
    op.create_table(
        "pathway_change_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("from_pathway", sa.String(length=20), nullable=True),
        sa.Column("to_pathway", sa.String(length=20), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("preserved_applications_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("confirmed_impact", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_pathway_change_logs_user_id", "pathway_change_logs", ["user_id"], unique=False)

    # 5. Safe, Non-Guessing Migration of Existing Accounts:
    # 5a. Explicit first_year profiles with zero conflicting transfer applications
    op.execute(
        """
        UPDATE users u
        SET applicant_type = 'first_year',
            pathway_confirmed_at = COALESCE(sp.updated_at, sp.created_at, NOW())
        FROM student_profiles sp
        WHERE sp.user_id = u.id
          AND u.role = 'student'
          AND sp.applicant_type = 'first_year'
          AND NOT EXISTS (
              SELECT 1 FROM applications a
              WHERE a.profile_id = sp.id AND a.applicant_type = 'transfer' AND a.status != 'withdrawn'
          )
        """
    )

    # 5b. Explicit transfer profiles with zero conflicting first_year applications
    op.execute(
        """
        UPDATE users u
        SET applicant_type = 'transfer',
            pathway_confirmed_at = COALESCE(sp.updated_at, sp.created_at, NOW())
        FROM student_profiles sp
        WHERE sp.user_id = u.id
          AND u.role = 'student'
          AND sp.applicant_type = 'transfer'
          AND NOT EXISTS (
              SELECT 1 FROM applications a
              WHERE a.profile_id = sp.id AND a.applicant_type = 'first_year' AND a.status != 'withdrawn'
          )
        """
    )

    # 5c. Legacy 'undecided' / 'both' accounts that have ONLY transfer applications (and >= 1 transfer app)
    op.execute(
        """
        UPDATE users u
        SET applicant_type = 'transfer',
            pathway_confirmed_at = NOW()
        FROM student_profiles sp
        WHERE sp.user_id = u.id
          AND u.role = 'student'
          AND u.applicant_type IS NULL
          AND EXISTS (
              SELECT 1 FROM applications a
              WHERE a.profile_id = sp.id AND a.applicant_type = 'transfer' AND a.status != 'withdrawn'
          )
          AND NOT EXISTS (
              SELECT 1 FROM applications a
              WHERE a.profile_id = sp.id AND a.applicant_type != 'transfer' AND a.status != 'withdrawn'
          )
        """
    )

    # 5d. Legacy 'undecided' / 'both' accounts that have ONLY first_year applications (and >= 1 first_year app) and zero college enrollments
    op.execute(
        """
        UPDATE users u
        SET applicant_type = 'first_year',
            pathway_confirmed_at = NOW()
        FROM student_profiles sp
        WHERE sp.user_id = u.id
          AND u.role = 'student'
          AND u.applicant_type IS NULL
          AND EXISTS (
              SELECT 1 FROM applications a
              WHERE a.profile_id = sp.id AND a.applicant_type = 'first_year' AND a.status != 'withdrawn'
          )
          AND NOT EXISTS (
              SELECT 1 FROM applications a
              WHERE a.profile_id = sp.id AND a.applicant_type != 'first_year' AND a.status != 'withdrawn'
          )
          AND NOT EXISTS (
              SELECT 1 FROM enrollment_records er
              WHERE er.profile_id = sp.id AND er.enrollment_type IN ('community_college', 'undergraduate')
          )
        """
    )

    # Sync student_profiles.applicant_type where users.applicant_type was deterministically resolved
    op.execute(
        """
        UPDATE student_profiles sp
        SET applicant_type = u.applicant_type
        FROM users u
        WHERE sp.user_id = u.id
          AND u.applicant_type IN ('first_year', 'transfer')
          AND sp.applicant_type != u.applicant_type
        """
    )

    # 5e. Populate first_year_profiles for confirmed first_year accounts using existing secondary enrollments
    op.execute(
        """
        INSERT INTO first_year_profiles (
            id,
            profile_id,
            secondary_school_name,
            secondary_school_country,
            secondary_school_city,
            graduation_date,
            high_school_curriculum,
            secondary_gpa,
            secondary_gpa_scale,
            created_at,
            updated_at
        )
        SELECT
            gen_random_uuid(),
            sp.id,
            sec.institution_name_manual,
            sec.institution_country,
            sec.institution_city,
            COALESCE(sec.expected_graduation, sec.end_date),
            sec.degree_type,
            sec.cumulative_gpa,
            COALESCE(sec.gpa_scale, 20.0),
            NOW(),
            NOW()
        FROM student_profiles sp
        JOIN users u ON u.id = sp.user_id
        LEFT JOIN LATERAL (
            SELECT *
            FROM enrollment_records er
            WHERE er.profile_id = sp.id AND er.enrollment_type = 'secondary'
            ORDER BY er.is_current_institution DESC, er.created_at DESC
            LIMIT 1
        ) sec ON TRUE
        WHERE u.applicant_type = 'first_year'
        ON CONFLICT (profile_id) DO NOTHING
        """
    )

    # 5f. Populate transfer_profiles for confirmed transfer accounts using existing college enrollments
    op.execute(
        """
        INSERT INTO transfer_profiles (
            id,
            profile_id,
            current_institution_id,
            current_institution_name,
            current_institution_country,
            previous_institutions,
            academic_standing,
            cumulative_college_gpa,
            gpa_scale,
            earned_credits,
            credit_system,
            intended_transfer_major,
            transcript_status,
            syllabus_status,
            created_at,
            updated_at
        )
        SELECT
            gen_random_uuid(),
            sp.id,
            col.institution_id,
            col.institution_name_manual,
            col.institution_country,
            '[]'::jsonb,
            COALESCE(col.academic_standing, 'good_standing'),
            col.cumulative_gpa,
            COALESCE(col.gpa_scale, 4.0),
            COALESCE(col.total_credits_earned, 0),
            'semester_hours',
            sp.intended_major,
            'pending',
            'not_started',
            NOW(),
            NOW()
        FROM student_profiles sp
        JOIN users u ON u.id = sp.user_id
        LEFT JOIN LATERAL (
            SELECT *
            FROM enrollment_records er
            WHERE er.profile_id = sp.id AND er.enrollment_type IN ('community_college', 'undergraduate')
            ORDER BY er.is_current_institution DESC, er.created_at DESC
            LIMIT 1
        ) col ON TRUE
        WHERE u.applicant_type = 'transfer'
        ON CONFLICT (profile_id) DO NOTHING
        """
    )


def downgrade() -> None:
    op.drop_index("ix_pathway_change_logs_user_id", table_name="pathway_change_logs")
    op.drop_table("pathway_change_logs")
    op.drop_index("ix_transfer_profiles_profile_id", table_name="transfer_profiles")
    op.drop_table("transfer_profiles")
    op.drop_index("ix_first_year_profiles_profile_id", table_name="first_year_profiles")
    op.drop_table("first_year_profiles")
    op.drop_index("ix_users_applicant_type", table_name="users")
    op.drop_column("users", "pathway_change_count")
    op.drop_column("users", "terms_accepted_at")
    op.drop_column("users", "pathway_confirmed_at")
    op.drop_column("users", "applicant_type")
