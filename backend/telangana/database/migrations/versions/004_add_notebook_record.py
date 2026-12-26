"""Persist workbook-shaped Telangana project records.

Revision ID: ts004
Revises: ts003
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect
from sqlalchemy.dialects import postgresql

revision = "ts004"
down_revision = "ts003"
branch_labels = None
depends_on = None


notebook_record_type = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    project_columns = {
        column["name"] for column in inspect(op.get_bind()).get_columns("ts_projects")
    }
    if "notebook_record" not in project_columns:
        op.add_column(
            "ts_projects",
            sa.Column("notebook_record", notebook_record_type, nullable=True),
        )


def downgrade() -> None:
    op.drop_column("ts_projects", "notebook_record")
