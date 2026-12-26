"""Optimize global institution search with pre-normalized search_text, GIN pg_trgm index, and covering sort index.

Revision ID: f4a9c2e81b37
Revises: e7b3c9a41d08
Create Date: 2026-12-25 22:45:00.000000
"""

from alembic import op
import sqlalchemy as sa


revision = "f4a9c2e81b37"
down_revision = "e7b3c9a41d08"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.execute("CREATE EXTENSION IF NOT EXISTS unaccent")

    # Ensure immutable unaccent wrapper exists
    op.execute(
        """
        CREATE OR REPLACE FUNCTION public.uniglobe_unaccent(text)
        RETURNS text
        LANGUAGE sql
        IMMUTABLE PARALLEL SAFE STRICT
        AS $func$
            SELECT public.unaccent('public.unaccent', $1)
        $func$;
        """
    )

    op.add_column("institutions", sa.Column("search_text", sa.Text(), nullable=True))

    # Populate pre-normalized accent-insensitive search_text across all institutions
    op.execute(
        """
        UPDATE institutions
        SET search_text = public.uniglobe_unaccent(
            lower(
                concat_ws(
                    ' ',
                    coalesce(official_name, ''),
                    coalesce(local_name, ''),
                    coalesce(abbreviation, ''),
                    coalesce(campus_name, ''),
                    coalesce(alternative_names::text, ''),
                    coalesce(city, ''),
                    coalesce(state_province, ''),
                    coalesce(trim(country_code), '')
                )
            )
        );
        """
    )

    # Keep search_text automatically synchronized on INSERT or UPDATE of searchable columns
    op.execute(
        """
        CREATE OR REPLACE FUNCTION public.uniglobe_sync_institution_search_text()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $trg$
        BEGIN
            NEW.search_text := public.uniglobe_unaccent(
                lower(
                    concat_ws(
                        ' ',
                        coalesce(NEW.official_name, ''),
                        coalesce(NEW.local_name, ''),
                        coalesce(NEW.abbreviation, ''),
                        coalesce(NEW.campus_name, ''),
                        coalesce(NEW.alternative_names::text, ''),
                        coalesce(NEW.city, ''),
                        coalesce(NEW.state_province, ''),
                        coalesce(trim(NEW.country_code), '')
                    )
                )
            );
            RETURN NEW;
        END;
        $trg$;
        """
    )

    op.execute(
        """
        DROP TRIGGER IF EXISTS trg_institutions_sync_search_text ON institutions;
        CREATE TRIGGER trg_institutions_sync_search_text
        BEFORE INSERT OR UPDATE OF
            official_name, local_name, abbreviation, campus_name,
            alternative_names, city, state_province, country_code
        ON institutions
        FOR EACH ROW
        EXECUTE FUNCTION public.uniglobe_sync_institution_search_text();
        """
    )

    # Partial GIN trigram index on search_text for published institutions (<2 ms LIKE '%token%' & <% scans)
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_institutions_search_text_trgm
        ON institutions USING gin (search_text gin_trgm_ops)
        WHERE is_published = true;
        """
    )

    # Exact acronym / abbreviation index (handles 2-3 letter acronyms like UEH, MIT, UBC, PSL)
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_institutions_unaccent_abbr
        ON institutions (public.uniglobe_unaccent(lower(coalesce(abbreviation, ''))))
        WHERE is_published = true;
        """
    )

    # Covering B-tree index for fast empty-query / country-filtered top rankings
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_institutions_pub_default_rank
        ON institutions (
            is_verified DESC,
            data_completeness_score DESC,
            total_enrollment DESC NULLS LAST,
            official_name ASC,
            id ASC
        )
        WHERE is_published = true;
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_institutions_pub_default_rank")
    op.execute("DROP INDEX IF EXISTS ix_institutions_unaccent_abbr")
    op.execute("DROP INDEX IF EXISTS ix_institutions_search_text_trgm")
    op.execute("DROP TRIGGER IF EXISTS trg_institutions_sync_search_text ON institutions")
    op.execute("DROP FUNCTION IF EXISTS public.uniglobe_sync_institution_search_text()")
    op.drop_column("institutions", "search_text")
