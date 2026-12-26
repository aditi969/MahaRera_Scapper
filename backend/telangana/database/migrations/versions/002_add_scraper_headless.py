"""Persist Telangana scraper headless setting.

Revision ID: ts002
Revises: ts001
"""
from alembic import op

revision = "ts002"
down_revision = "ts001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE ts_scrape_jobs "
        "ADD COLUMN IF NOT EXISTS headless BOOLEAN NOT NULL DEFAULT TRUE"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE ts_scrape_jobs DROP COLUMN IF EXISTS headless")
