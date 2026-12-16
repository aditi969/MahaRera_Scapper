
"""Add missing scrape job tracking fields.

Revision ID: 003_sync_scrape_jobs_schema
Revises: 002_sync_project_schema
"""

from alembic import op
import sqlalchemy as sa


revision = "003_sync_scrape_jobs_schema"
down_revision = "002_sync_project_schema"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "scrape_jobs",
        sa.Column(
            "current_page",
            sa.Integer(),
            nullable=False,
            server_default="1",
        ),
    )

    op.add_column(
        "scrape_jobs",
        sa.Column(
            "certificates_extracted",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
    )

    op.add_column(
        "scrape_jobs",
        sa.Column(
            "certificates_failed",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
    )

    op.add_column(
        "scrape_jobs",
        sa.Column(
            "filters_json",
            sa.JSON(),
            nullable=True,
        ),
    )

    op.add_column(
        "scrape_jobs",
        sa.Column(
            "summary_json",
            sa.JSON(),
            nullable=True,
        ),
    )


def downgrade():
    op.drop_column("scrape_jobs", "summary_json")
    op.drop_column("scrape_jobs", "filters_json")
    op.drop_column("scrape_jobs", "certificates_failed")
    op.drop_column("scrape_jobs", "certificates_extracted")
    op.drop_column("scrape_jobs", "current_page")
