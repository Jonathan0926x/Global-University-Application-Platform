"""harden_search_vector_trigger_and_country_trim

Revision ID: d4e8b2c71a09
Revises: c9f1a8e3d409_placeholder
Create Date: 2026-12-22 12:40:00.000000
"""
from typing import Sequence, Union

from alembic import op


revision: str = "d4e8b2c71a09"
down_revision: Union[str, None] = "c9f1a8e3d402"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Clean any legacy non-array or bracket-artifact alternative_names JSONB values
    op.execute(
        """
        UPDATE institutions
        SET alternative_names = '[]'::jsonb
        WHERE alternative_names IS NULL
           OR jsonb_typeof(alternative_names) <> 'array'
           OR alternative_names = '["[", "]"]'::jsonb;
        """
    )

    # 2. Harden BEFORE INSERT/UPDATE trigger so scalar JSONB can never crash catalog ingestion
    #    and accent-stripped tokens (official_name, local_name, abbreviation, city) are indexed.
    op.execute(
        """
        CREATE OR REPLACE FUNCTION institutions_search_vector_update() RETURNS trigger AS $$
        DECLARE
            alt_text text := '';
        BEGIN
            IF NEW.alternative_names IS NOT NULL AND jsonb_typeof(NEW.alternative_names) = 'array' THEN
                SELECT COALESCE(string_agg(elem, ' '), '')
                  INTO alt_text
                  FROM jsonb_array_elements_text(NEW.alternative_names) AS elem;
            END IF;

            NEW.search_vector :=
                setweight(to_tsvector('simple', uniglobe_unaccent(COALESCE(NEW.official_name, '') || ' ' || COALESCE(NEW.local_name, '') || ' ' || COALESCE(NEW.abbreviation, ''))), 'A') ||
                setweight(to_tsvector('simple', uniglobe_unaccent(alt_text || ' ' || COALESCE(NEW.campus_name, '') || ' ' || COALESCE(NEW.city, '') || ' ' || COALESCE(NEW.state_province, '') || ' ' || COALESCE(trim(NEW.country_code), ''))), 'B') ||
                setweight(to_tsvector('english', COALESCE(NEW.official_name, '') || ' ' || COALESCE(NEW.carnegie_classification, '')), 'C');
            RETURN NEW;
        END
        $$ LANGUAGE plpgsql;
        """
    )

    # 3. Functional composite index for trimmed uppercase ISO country filtering
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_institutions_pub_upper_trim_country
        ON institutions (is_published, upper(trim(country_code)));
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_institutions_pub_upper_trim_country;")
    op.execute(
        """
        CREATE OR REPLACE FUNCTION institutions_search_vector_update() RETURNS trigger AS $$
        BEGIN
            NEW.search_vector :=
                setweight(to_tsvector('english', COALESCE(NEW.official_name, '')), 'A') ||
                setweight(to_tsvector('english', COALESCE(NEW.abbreviation, '')), 'A') ||
                setweight(to_tsvector('english', COALESCE(NEW.campus_name, '')), 'B') ||
                setweight(to_tsvector('english', COALESCE(NEW.city, '')), 'B') ||
                setweight(to_tsvector('english', COALESCE(NEW.state_province, '')), 'B') ||
                setweight(to_tsvector('english', COALESCE(NEW.country_code, '')), 'B') ||
                setweight(to_tsvector('english',
                    COALESCE((SELECT string_agg(elem, ' ') FROM jsonb_array_elements_text(
                        CASE WHEN jsonb_typeof(COALESCE(NEW.alternative_names, '[]'::jsonb)) = 'array'
                             THEN COALESCE(NEW.alternative_names, '[]'::jsonb)
                             ELSE '[]'::jsonb
                        END
                    ) AS elem), '')), 'A');
            RETURN NEW;
        END
        $$ LANGUAGE plpgsql;
        """
    )
