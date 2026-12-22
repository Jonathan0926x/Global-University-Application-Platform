"""phase5_global_catalog_search_and_unified_workspace

Revision ID: c9f1a8e3d402
Revises: b8d4f2e91c05
Create Date: 2026-12-21 15:00:00.000000

Safe, additive, fully reversible migration introducing:
1. Immutable `uniglobe_unaccent(text)` wrapper + PostgreSQL GIN trigram & composite B-tree
   indexes for fast (<50ms) accent-insensitive and partial-word global university search.
2. Pathway-specific admissions website columns + `local_name` on `institutions`, and
   `destination_type` on `application_routes` (Stage 12 Official Portal Infrastructure).
3. Extended reusable `student_profiles` fields (languages, secondary interests, preferred
   countries, personal background, financial aid context).
4. Common App-inspired Unified Application Workspace tables:
   - `saved_institutions` (Stage 3 shortlist)
   - `application_question_prompts` & `student_question_responses` (Stage 6 reusable & school-specific Q&A)
   - `student_essays` (Stage 7 dedicated essay workspace)
   - `student_recommenders` & `application_recommendations` (Stage 8 honest recommendation tracking)
   - `student_document_records` & `application_document_links` (Stage 9 cross-application document checklist)
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "c9f1a8e3d402"
down_revision: Union[str, None] = "b8d4f2e91c05"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Extensions + Immutable unaccent wrapper + search/filter indexes
    op.execute("CREATE EXTENSION IF NOT EXISTS unaccent;")
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm;")
    op.execute(
        """
        CREATE OR REPLACE FUNCTION uniglobe_unaccent(text)
        RETURNS text
        LANGUAGE sql
        IMMUTABLE PARALLEL SAFE STRICT
        AS $func$
            SELECT public.unaccent('public.unaccent', $1)
        $func$;
        """
    )
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_institutions_unaccent_name_trgm
        ON institutions
        USING gin (uniglobe_unaccent(lower(official_name)) gin_trgm_ops);
        """
    )
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_institutions_unaccent_city_trgm
        ON institutions
        USING gin (uniglobe_unaccent(lower(coalesce(city, ''))) gin_trgm_ops);
        """
    )
    op.create_index(
        "ix_institutions_published_country_type",
        "institutions",
        ["is_published", "country_code", "institution_type"],
        unique=False,
    )

    # 2. Additive Institution & Portal Routing columns
    op.add_column("institutions", sa.Column("local_name", sa.String(length=500), nullable=True))
    op.add_column("institutions", sa.Column("undergraduate_admissions_website", sa.Text(), nullable=True))
    op.add_column("institutions", sa.Column("graduate_admissions_website", sa.Text(), nullable=True))
    op.add_column("institutions", sa.Column("transfer_admissions_website", sa.Text(), nullable=True))

    op.add_column(
        "application_routes",
        sa.Column(
            "destination_type",
            sa.String(length=40),
            nullable=False,
            server_default="application_portal",
        ),
    )

    # 3. Additive Universal Student Profile columns
    op.add_column(
        "student_profiles",
        sa.Column("secondary_interests", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column(
        "student_profiles",
        sa.Column("preferred_countries", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column(
        "student_profiles",
        sa.Column("languages_spoken", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column("student_profiles", sa.Column("personal_background", sa.Text(), nullable=True))
    op.add_column("student_profiles", sa.Column("financial_aid_interest", sa.String(length=40), nullable=True))
    op.add_column("student_profiles", sa.Column("annual_budget_amount", sa.Numeric(10, 2), nullable=True))
    op.add_column(
        "student_profiles",
        sa.Column("annual_budget_currency", sa.CHAR(length=3), nullable=True, server_default="USD"),
    )

    # 4. Stage 3: saved_institutions
    op.create_table(
        "saved_institutions",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("profile_id", sa.UUID(), nullable=False),
        sa.Column("institution_id", sa.UUID(), nullable=False),
        sa.Column("priority_tier", sa.String(length=30), nullable=False, server_default="interested"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["institution_id"], ["institutions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["profile_id"], ["student_profiles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("profile_id", "institution_id", name="uq_saved_inst_profile_institution"),
    )
    op.create_index("ix_saved_institutions_profile_id", "saved_institutions", ["profile_id"])
    op.create_index("ix_saved_institutions_institution_id", "saved_institutions", ["institution_id"])

    # 5. Stage 6: application_question_prompts & student_question_responses
    op.create_table(
        "application_question_prompts",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("institution_id", sa.UUID(), nullable=True),
        sa.Column("question_key", sa.String(length=120), nullable=False),
        sa.Column("scope", sa.String(length=30), nullable=False, server_default="shared"),
        sa.Column("applicant_type", sa.String(length=40), nullable=False, server_default="all"),
        sa.Column("category", sa.String(length=50), nullable=False, server_default="personal_background"),
        sa.Column("input_type", sa.String(length=30), nullable=False, server_default="short_answer"),
        sa.Column("prompt_text", sa.Text(), nullable=False),
        sa.Column("prompt_translations", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("options_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("word_limit", sa.Integer(), nullable=True),
        sa.Column("char_limit", sa.Integer(), nullable=True),
        sa.Column("is_required", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("academic_year", sa.String(length=9), nullable=False, server_default="2026-2027"),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("verification_status", sa.String(length=30), nullable=False, server_default="general_guideline"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["institution_id"], ["institutions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_app_question_prompts_institution_id", "application_question_prompts", ["institution_id"])
    op.create_index("ix_app_question_prompts_question_key", "application_question_prompts", ["question_key"])
    op.create_index("ix_app_question_prompts_scope", "application_question_prompts", ["scope"])
    op.create_index("ix_app_question_prompts_applicant_type", "application_question_prompts", ["applicant_type"])

    op.create_table(
        "student_question_responses",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("profile_id", sa.UUID(), nullable=False),
        sa.Column("application_id", sa.UUID(), nullable=True),
        sa.Column("prompt_id", sa.UUID(), nullable=True),
        sa.Column("question_key", sa.String(length=120), nullable=False),
        sa.Column("response_text", sa.Text(), nullable=True),
        sa.Column("response_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("is_reused_from_shared", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="draft"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["application_id"], ["applications.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["profile_id"], ["student_profiles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["prompt_id"], ["application_question_prompts.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_student_q_resp_profile_id", "student_question_responses", ["profile_id"])
    op.create_index("ix_student_q_resp_application_id", "student_question_responses", ["application_id"])
    op.create_index("ix_student_q_resp_question_key", "student_question_responses", ["question_key"])

    # 6. Stage 7: student_essays
    op.create_table(
        "student_essays",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("profile_id", sa.UUID(), nullable=False),
        sa.Column("application_id", sa.UUID(), nullable=True),
        sa.Column("parent_essay_id", sa.UUID(), nullable=True),
        sa.Column("essay_type", sa.String(length=50), nullable=False, server_default="personal_statement"),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("prompt_text", sa.Text(), nullable=True),
        sa.Column("body_text", sa.Text(), nullable=False, server_default=""),
        sa.Column("word_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("char_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("word_limit", sa.Integer(), nullable=True),
        sa.Column("char_limit", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="draft"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["application_id"], ["applications.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["parent_essay_id"], ["student_essays.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["profile_id"], ["student_profiles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_student_essays_profile_id", "student_essays", ["profile_id"])
    op.create_index("ix_student_essays_application_id", "student_essays", ["application_id"])

    # 7. Stage 8: student_recommenders & application_recommendations
    op.create_table(
        "student_recommenders",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("profile_id", sa.UUID(), nullable=False),
        sa.Column("recommender_type", sa.String(length=40), nullable=False, server_default="teacher"),
        sa.Column("full_name", sa.String(length=200), nullable=False),
        sa.Column("title_or_subject", sa.String(length=200), nullable=True),
        sa.Column("institution_or_organization", sa.String(length=300), nullable=True),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("phone", sa.String(length=40), nullable=True),
        sa.Column("relationship_description", sa.String(length=300), nullable=True),
        sa.Column("years_known", sa.SmallInteger(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["profile_id"], ["student_profiles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_student_recommenders_profile_id", "student_recommenders", ["profile_id"])

    op.create_table(
        "application_recommendations",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("profile_id", sa.UUID(), nullable=False),
        sa.Column("application_id", sa.UUID(), nullable=False),
        sa.Column("recommender_id", sa.UUID(), nullable=False),
        sa.Column("requirement_role", sa.String(length=80), nullable=False, server_default="academic_teacher"),
        sa.Column("status", sa.String(length=40), nullable=False, server_default="planned"),
        sa.Column("delivery_mode", sa.String(length=50), nullable=False, server_default="manual_external_portal"),
        sa.Column("submission_instructions", sa.Text(), nullable=True),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["application_id"], ["applications.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["profile_id"], ["student_profiles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["recommender_id"], ["student_recommenders.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("application_id", "recommender_id", name="uq_app_rec_application_recommender"),
    )
    op.create_index("ix_app_recs_profile_id", "application_recommendations", ["profile_id"])
    op.create_index("ix_app_recs_application_id", "application_recommendations", ["application_id"])
    op.create_index("ix_app_recs_recommender_id", "application_recommendations", ["recommender_id"])

    # 8. Stage 9: student_document_records & application_document_links
    op.create_table(
        "student_document_records",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("profile_id", sa.UUID(), nullable=False),
        sa.Column("vault_document_id", sa.UUID(), nullable=True),
        sa.Column("document_category", sa.String(length=50), nullable=False),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("issuing_institution", sa.String(length=300), nullable=True),
        sa.Column("country_code", sa.CHAR(length=2), nullable=True),
        sa.Column("document_language", sa.String(length=20), nullable=True),
        sa.Column("needs_certified_translation", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("needs_credential_evaluation", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("readiness_status", sa.String(length=40), nullable=False, server_default="needed"),
        sa.Column("expiration_or_due_date", sa.Date(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["profile_id"], ["student_profiles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["vault_document_id"], ["documents.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_student_doc_records_profile_id", "student_document_records", ["profile_id"])
    op.create_index("ix_student_doc_records_category", "student_document_records", ["document_category"])

    op.create_table(
        "application_document_links",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("profile_id", sa.UUID(), nullable=False),
        sa.Column("application_id", sa.UUID(), nullable=False),
        sa.Column("document_record_id", sa.UUID(), nullable=False),
        sa.Column("requirement_status_id", sa.UUID(), nullable=True),
        sa.Column("portal_submission_status", sa.String(length=40), nullable=False, server_default="pending"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["application_id"], ["applications.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["document_record_id"], ["student_document_records.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["profile_id"], ["student_profiles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["requirement_status_id"], ["application_requirement_status.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("application_id", "document_record_id", name="uq_app_doc_link_app_record"),
    )
    op.create_index("ix_app_doc_links_profile_id", "application_document_links", ["profile_id"])
    op.create_index("ix_app_doc_links_application_id", "application_document_links", ["application_id"])
    op.create_index("ix_app_doc_links_doc_record_id", "application_document_links", ["document_record_id"])


def downgrade() -> None:
    op.drop_index("ix_app_doc_links_doc_record_id", table_name="application_document_links")
    op.drop_index("ix_app_doc_links_application_id", table_name="application_document_links")
    op.drop_index("ix_app_doc_links_profile_id", table_name="application_document_links")
    op.drop_table("application_document_links")

    op.drop_index("ix_student_doc_records_category", table_name="student_document_records")
    op.drop_index("ix_student_doc_records_profile_id", table_name="student_document_records")
    op.drop_table("student_document_records")

    op.drop_index("ix_app_recs_recommender_id", table_name="application_recommendations")
    op.drop_index("ix_app_recs_application_id", table_name="application_recommendations")
    op.drop_index("ix_app_recs_profile_id", table_name="application_recommendations")
    op.drop_table("application_recommendations")

    op.drop_index("ix_student_recommenders_profile_id", table_name="student_recommenders")
    op.drop_table("student_recommenders")

    op.drop_index("ix_student_essays_application_id", table_name="student_essays")
    op.drop_index("ix_student_essays_profile_id", table_name="student_essays")
    op.drop_table("student_essays")

    op.drop_index("ix_student_q_resp_question_key", table_name="student_question_responses")
    op.drop_index("ix_student_q_resp_application_id", table_name="student_question_responses")
    op.drop_index("ix_student_q_resp_profile_id", table_name="student_question_responses")
    op.drop_table("student_question_responses")

    op.drop_index("ix_app_question_prompts_applicant_type", table_name="application_question_prompts")
    op.drop_index("ix_app_question_prompts_scope", table_name="application_question_prompts")
    op.drop_index("ix_app_question_prompts_question_key", table_name="application_question_prompts")
    op.drop_index("ix_app_question_prompts_institution_id", table_name="application_question_prompts")
    op.drop_table("application_question_prompts")

    op.drop_index("ix_saved_institutions_institution_id", table_name="saved_institutions")
    op.drop_index("ix_saved_institutions_profile_id", table_name="saved_institutions")
    op.drop_table("saved_institutions")

    op.drop_column("student_profiles", "annual_budget_currency")
    op.drop_column("student_profiles", "annual_budget_amount")
    op.drop_column("student_profiles", "financial_aid_interest")
    op.drop_column("student_profiles", "personal_background")
    op.drop_column("student_profiles", "languages_spoken")
    op.drop_column("student_profiles", "preferred_countries")
    op.drop_column("student_profiles", "secondary_interests")

    op.drop_column("application_routes", "destination_type")

    op.drop_column("institutions", "transfer_admissions_website")
    op.drop_column("institutions", "graduate_admissions_website")
    op.drop_column("institutions", "undergraduate_admissions_website")
    op.drop_column("institutions", "local_name")

    op.drop_index("ix_institutions_published_country_type", table_name="institutions")
    op.execute("DROP INDEX IF EXISTS ix_institutions_unaccent_city_trgm;")
    op.execute("DROP INDEX IF EXISTS ix_institutions_unaccent_name_trgm;")
    op.execute("DROP FUNCTION IF EXISTS uniglobe_unaccent(text);")
