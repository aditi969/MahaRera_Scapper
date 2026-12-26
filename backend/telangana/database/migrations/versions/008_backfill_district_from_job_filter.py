"""Backfill missing project districts from unambiguous scrape-job filters.

Revision ID: ts008
Revises: ts007
"""
from alembic import op
import sqlalchemy as sa

revision = "ts008"
down_revision = "ts007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        sa.text(
            """
            WITH linked_districts AS (
                SELECT link.rera_id,
                       MIN(NULLIF(BTRIM(job.district_filter), '')) AS district
                FROM ts_scrape_job_projects AS link
                JOIN ts_scrape_jobs AS job ON job.job_id = link.job_id
                GROUP BY link.rera_id
                HAVING COUNT(
                    DISTINCT NULLIF(BTRIM(job.district_filter), '')
                ) = 1
            )
            UPDATE ts_project_metadata AS project
            SET district = linked_districts.district
            FROM linked_districts
            WHERE linked_districts.rera_id = project.rera_id
              AND NULLIF(BTRIM(project.district), '') IS NULL
            """
        )
    )
    quote = op.get_bind().dialect.identifier_preparer.quote
    op.execute(
        sa.text(
            f"""
            UPDATE ts_projects AS workbook
            SET {quote('Project - District')} = metadata.district
            FROM ts_project_metadata AS metadata
            WHERE metadata.rera_id = workbook.{quote('RERA_ID')}
              AND NULLIF(BTRIM(workbook.{quote('Project - District')}), '') IS NULL
              AND NULLIF(BTRIM(metadata.district), '') IS NOT NULL
            """
        )
    )


def downgrade() -> None:
    pass
