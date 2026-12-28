"""Milestone 1: Complete Student Onboarding, Pathway-Specific Profile Records, Awards, and Controlled Application Profile Snapshots.

Revision ID: c7f4a2d91e30
Revises: b3e9d4c18a22
Create Date: 2026-12-27 18:15:00.000000
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "c7f4a2d91e30"
down_revision = "b3e9d4c18a22"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. Extend student_profiles with onboarding state, concurrency version, and academic/testing fields
    op.add_column(
        "student_profiles",
        sa.Column("is_major_undecided", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.add_column(
        "student_profiles",
        sa.Column("preferred_universities", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'[]'::jsonb")),
    )
    op.add_column(
        "student_profiles",
        sa.Column("preferred_instruction_language", sa.String(length=30), nullable=True),
    )
    op.add_column(
        "student_profiles",
        sa.Column("additional_information", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
    )
    op.add_column(
        "student_profiles",
        sa.Column("testing_status", sa.String(length=30), nullable=False, server_default="not_specified"),
    )
    op.add_column(
        "student_profiles",
        sa.Column("onboarding_status", sa.String(length=30), nullable=False, server_default="not_started"),
    )
    op.add_column(
        "student_profiles",
        sa.Column("onboarding_current_step", sa.SmallInteger(), nullable=False, server_default="1"),
    )
    op.add_column(
        "student_profiles",
        sa.Column("onboarding_completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "student_profiles",
        sa.Column("section_timestamps", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
    )
    op.add_column(
        "student_profiles",
        sa.Column("profile_version", sa.Integer(), nullable=False, server_default="1"),
    )
    op.create_index(
        "ix_student_profiles_onboarding_status",
        "student_profiles",
        ["onboarding_status"],
    )

    # 2. Extend first_year_profiles for international grading scales & secondary school details
    op.add_column(
        "first_year_profiles",
        sa.Column("graduation_status", sa.String(length=40), nullable=True, server_default="currently_enrolled"),
    )
    op.add_column(
        "first_year_profiles",
        sa.Column("actual_graduation_date", sa.Date(), nullable=True),
    )
    op.add_column(
        "first_year_profiles",
        sa.Column("grading_scale_type", sa.String(length=40), nullable=True, server_default="scale_20"),
    )
    op.add_column(
        "first_year_profiles",
        sa.Column("grading_scale_label", sa.String(length=100), nullable=True),
    )
    op.add_column(
        "first_year_profiles",
        sa.Column("reported_grade_value", sa.String(length=60), nullable=True),
    )
    op.add_column(
        "first_year_profiles",
        sa.Column("class_rank", sa.Integer(), nullable=True),
    )
    op.add_column(
        "first_year_profiles",
        sa.Column("class_size", sa.Integer(), nullable=True),
    )
    op.add_column(
        "first_year_profiles",
        sa.Column("transcript_availability", sa.String(length=40), nullable=True, server_default="unofficial_ready"),
    )
    op.alter_column(
        "first_year_profiles",
        "secondary_gpa",
        existing_type=sa.Numeric(5, 2),
        type_=sa.Numeric(6, 2),
        existing_nullable=True,
    )
    op.alter_column(
        "first_year_profiles",
        "secondary_gpa_scale",
        existing_type=sa.Numeric(5, 2),
        type_=sa.Numeric(6, 2),
        existing_nullable=True,
    )

    # 3. Extend transfer_profiles for academic performance, credits, honors, and transfer goals
    op.add_column(
        "transfer_profiles",
        sa.Column("grading_scale_type", sa.String(length=40), nullable=True, server_default="scale_4"),
    )
    op.add_column(
        "transfer_profiles",
        sa.Column("grading_scale_label", sa.String(length=100), nullable=True),
    )
    op.add_column(
        "transfer_profiles",
        sa.Column("reported_gpa_value", sa.String(length=60), nullable=True),
    )
    op.add_column(
        "transfer_profiles",
        sa.Column("credits_in_progress", sa.Numeric(6, 1), nullable=True),
    )
    op.add_column(
        "transfer_profiles",
        sa.Column("credits_attempted", sa.Numeric(6, 1), nullable=True),
    )
    op.add_column(
        "transfer_profiles",
        sa.Column("academic_honors", sa.Text(), nullable=True),
    )
    op.add_column(
        "transfer_profiles",
        sa.Column("probation_disclosed", sa.Boolean(), nullable=True),
    )
    op.add_column(
        "transfer_profiles",
        sa.Column("probation_explanation", sa.Text(), nullable=True),
    )
    op.add_column(
        "transfer_profiles",
        sa.Column("expected_graduation_date", sa.Date(), nullable=True),
    )
    op.add_column(
        "transfer_profiles",
        sa.Column("most_recent_term", sa.String(length=40), nullable=True),
    )
    op.add_column(
        "transfer_profiles",
        sa.Column("desired_transferable_credits", sa.Numeric(6, 1), nullable=True),
    )
    op.add_column(
        "transfer_profiles",
        sa.Column("import_coursework_later", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.alter_column(
        "transfer_profiles",
        "cumulative_college_gpa",
        existing_type=sa.Numeric(4, 2),
        type_=sa.Numeric(6, 2),
        existing_nullable=True,
    )
    op.alter_column(
        "transfer_profiles",
        "gpa_scale",
        existing_type=sa.Numeric(4, 2),
        type_=sa.Numeric(6, 2),
        existing_nullable=True,
    )

    # 4. Extend enrollment_records & courses for 100-point scales and syllabus availability
    op.alter_column(
        "enrollment_records",
        "cumulative_gpa",
        existing_type=sa.Numeric(4, 2),
        type_=sa.Numeric(6, 2),
        existing_nullable=True,
    )
    op.alter_column(
        "enrollment_records",
        "gpa_scale",
        existing_type=sa.Numeric(4, 2),
        type_=sa.Numeric(6, 2),
        existing_nullable=True,
    )
    op.add_column(
        "enrollment_records",
        sa.Column("grading_scale_type", sa.String(length=40), nullable=True),
    )
    op.add_column(
        "enrollment_records",
        sa.Column("reported_gpa_value", sa.String(length=60), nullable=True),
    )
    op.add_column(
        "courses",
        sa.Column("syllabus_availability", sa.String(length=40), nullable=False, server_default="not_available"),
    )

    # 5. Extend standardized_tests & extracurricular_activities
    op.add_column(
        "standardized_tests",
        sa.Column("planned_test_date", sa.Date(), nullable=True),
    )
    op.add_column(
        "standardized_tests",
        sa.Column("is_planned", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.alter_column(
        "standardized_tests",
        "total_score",
        existing_type=sa.String(length=20),
        type_=sa.String(length=40),
        existing_nullable=True,
    )

    op.add_column(
        "extracurricular_activities",
        sa.Column("start_date", sa.Date(), nullable=True),
    )
    op.add_column(
        "extracurricular_activities",
        sa.Column("end_date", sa.Date(), nullable=True),
    )
    op.add_column(
        "extracurricular_activities",
        sa.Column("is_current", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.add_column(
        "extracurricular_activities",
        sa.Column("achievements", sa.Text(), nullable=True),
    )
    op.add_column(
        "extracurricular_activities",
        sa.Column("leadership_responsibilities", sa.Text(), nullable=True),
    )

    # 6. Create student_awards table
    op.create_table(
        "student_awards",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "profile_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("student_profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("award_name", sa.String(length=300), nullable=False),
        sa.Column("issuing_organization", sa.String(length=300), nullable=True),
        sa.Column("date_received", sa.Date(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("recognition_level", sa.String(length=40), nullable=False, server_default="school"),
        sa.Column("supporting_document_reference", sa.String(length=300), nullable=True),
        sa.Column("display_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_student_awards_profile_id", "student_awards", ["profile_id"])

    # 7. Extend applications with controlled profile snapshot & submission lock
    op.add_column(
        "applications",
        sa.Column("profile_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column(
        "applications",
        sa.Column("profile_snapshot_version", sa.Integer(), nullable=True),
    )
    op.add_column(
        "applications",
        sa.Column("profile_snapshot_approved_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "applications",
        sa.Column("profile_snapshot_locked", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )


def downgrade() -> None:
    op.drop_column("applications", "profile_snapshot_locked")
    op.drop_column("applications", "profile_snapshot_approved_at")
    op.drop_column("applications", "profile_snapshot_version")
    op.drop_column("applications", "profile_snapshot")

    op.drop_index("ix_student_awards_profile_id", table_name="student_awards")
    op.drop_table("student_awards")

    op.drop_column("extracurricular_activities", "leadership_responsibilities")
    op.drop_column("extracurricular_activities", "achievements")
    op.drop_column("extracurricular_activities", "is_current")
    op.drop_column("extracurricular_activities", "end_date")
    op.drop_column("extracurricular_activities", "start_date")

    op.alter_column(
        "standardized_tests",
        "total_score",
        existing_type=sa.String(length=40),
        type_=sa.String(length=20),
        existing_nullable=True,
    )
    op.drop_column("standardized_tests", "is_planned")
    op.drop_column("standardized_tests", "planned_test_date")

    op.drop_column("courses", "syllabus_availability")
    op.drop_column("enrollment_records", "reported_gpa_value")
    op.drop_column("enrollment_records", "grading_scale_type")
    op.alter_column(
        "enrollment_records",
        "gpa_scale",
        existing_type=sa.Numeric(6, 2),
        type_=sa.Numeric(4, 2),
        existing_nullable=True,
    )
    op.alter_column(
        "enrollment_records",
        "cumulative_gpa",
        existing_type=sa.Numeric(6, 2),
        type_=sa.Numeric(4, 2),
        existing_nullable=True,
    )

    op.alter_column(
        "transfer_profiles",
        "gpa_scale",
        existing_type=sa.Numeric(6, 2),
        type_=sa.Numeric(4, 2),
        existing_nullable=True,
    )
    op.alter_column(
        "transfer_profiles",
        "cumulative_college_gpa",
        existing_type=sa.Numeric(6, 2),
        type_=sa.Numeric(4, 2),
        existing_nullable=True,
    )
    op.drop_column("transfer_profiles", "import_coursework_later")
    op.drop_column("transfer_profiles", "desired_transferable_credits")
    op.drop_column("transfer_profiles", "most_recent_term")
    op.drop_column("transfer_profiles", "expected_graduation_date")
    op.drop_column("transfer_profiles", "probation_explanation")
    op.drop_column("transfer_profiles", "probation_disclosed")
    op.drop_column("transfer_profiles", "academic_honors")
    op.drop_column("transfer_profiles", "credits_attempted")
    op.drop_column("transfer_profiles", "credits_in_progress")
    op.drop_column("transfer_profiles", "reported_gpa_value")
    op.drop_column("transfer_profiles", "grading_scale_label")
    op.drop_column("transfer_profiles", "grading_scale_type")

    op.alter_column(
        "first_year_profiles",
        "secondary_gpa_scale",
        existing_type=sa.Numeric(6, 2),
        type_=sa.Numeric(5, 2),
        existing_nullable=True,
    )
    op.alter_column(
        "first_year_profiles",
        "secondary_gpa",
        existing_type=sa.Numeric(6, 2),
        type_=sa.Numeric(5, 2),
        existing_nullable=True,
    )
    op.drop_column("first_year_profiles", "transcript_availability")
    op.drop_column("first_year_profiles", "class_size")
    op.drop_column("first_year_profiles", "class_rank")
    op.drop_column("first_year_profiles", "reported_grade_value")
    op.drop_column("first_year_profiles", "grading_scale_label")
    op.drop_column("first_year_profiles", "grading_scale_type")
    op.drop_column("first_year_profiles", "actual_graduation_date")
    op.drop_column("first_year_profiles", "graduation_status")

    op.drop_index("ix_student_profiles_onboarding_status", table_name="student_profiles")
    op.drop_column("student_profiles", "profile_version")
    op.drop_column("student_profiles", "section_timestamps")
    op.drop_column("student_profiles", "onboarding_completed_at")
    op.drop_column("student_profiles", "onboarding_current_step")
    op.drop_column("student_profiles", "onboarding_status")
    op.drop_column("student_profiles", "testing_status")
    op.drop_column("student_profiles", "additional_information")
    op.drop_column("student_profiles", "preferred_instruction_language")
    op.drop_column("student_profiles", "preferred_universities")
    op.drop_column("student_profiles", "is_major_undecided")
