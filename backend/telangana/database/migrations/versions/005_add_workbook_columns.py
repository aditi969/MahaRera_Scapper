"""Add physical columns matching the Telangana workbook.

Revision ID: ts005
Revises: ts004
"""
from alembic import op
from sqlalchemy import inspect

from telangana.schemas.workbook import NOTEBOOK_EXPORT_COLUMNS, NOTEBOOK_JSON_COLUMNS

revision = "ts005"
down_revision = "ts004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    preparer = bind.dialect.identifier_preparer
    has_notebook_record = any(
        column["name"] == "notebook_record"
        for column in inspect(bind).get_columns("ts_projects")
    )
    for column in NOTEBOOK_EXPORT_COLUMNS:
        quoted_column = preparer.quote(column)
        column_type = "JSONB" if column in NOTEBOOK_JSON_COLUMNS else "TEXT"
        op.execute(
            f"ALTER TABLE ts_projects ADD COLUMN IF NOT EXISTS "
            f"{quoted_column} {column_type}"
        )
        if has_notebook_record:
            value = (
                f"notebook_record -> '{column}'"
                if column in NOTEBOOK_JSON_COLUMNS
                else f"notebook_record ->> '{column}'"
            )
            op.execute(
                f"UPDATE ts_projects SET {quoted_column} = {value} "
                f"WHERE {quoted_column} IS NULL AND notebook_record IS NOT NULL"
            )


def downgrade() -> None:
    preparer = op.get_bind().dialect.identifier_preparer
    for column in reversed(NOTEBOOK_EXPORT_COLUMNS):
        quoted_column = preparer.quote(column)
        op.execute(f"ALTER TABLE ts_projects DROP COLUMN IF EXISTS {quoted_column}")
