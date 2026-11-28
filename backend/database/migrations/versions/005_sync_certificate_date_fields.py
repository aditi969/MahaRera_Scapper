
"""Align certificate date storage with SQLAlchemy model.

Revision ID: 005_sync_certificate_dates
Revises: 004_sync_data_quality_schema
"""

from alembic import op
import sqlalchemy as sa

revision = "005_sync_certificate_dates"
down_revision = "004_sync_data_quality_schema"
branch_labels = None
depends_on = None


def upgrade():
    # Certificate fields contain original scraped source text.
    for column in (
        "commencing_from",
        "leftmost_date",
        "ending_with",
    ):
        op.alter_column(
            "projects",
            column,
            existing_type=sa.Date(),
            type_=sa.String(length=100),
            existing_nullable=True,
            postgresql_using=f"{column}::text",
        )

    # Keep last_modified consistent with the ORM.
    op.alter_column(
        "projects",
        "last_modified",
        existing_type=sa.String(length=64),
        type_=sa.String(length=100),
        existing_nullable=True,
    )


def downgrade():
    raise RuntimeError(
        "Downgrade requires reviewed date parsing and data preservation."
    )
