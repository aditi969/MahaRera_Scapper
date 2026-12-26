"""Remove workbook fields left behind in operational Telangana metadata.

Revision ID: ts007
Revises: ts006
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect
from sqlalchemy.dialects import postgresql

from telangana.schemas.workbook import (
    NOTEBOOK_EXPORT_COLUMNS,
    NOTEBOOK_JSON_COLUMNS,
)

revision = "ts007"
down_revision = "ts006"
branch_labels = None
depends_on = None

json_type = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def _database_identifier(value: str, max_length: int) -> str:
    encoded = value.encode("utf-8")
    if len(encoded) <= max_length:
        return value
    return encoded[:max_length].decode("utf-8", errors="ignore")


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    if not inspector.has_table("ts_project_metadata") or not inspector.has_table(
        "ts_projects"
    ):
        raise RuntimeError(
            "Cannot clean duplicate workbook fields: Telangana project tables are missing."
        )

    metadata_columns = {
        column["name"]
        for column in inspector.get_columns("ts_project_metadata")
    }
    project_columns = {
        column["name"] for column in inspector.get_columns("ts_projects")
    }
    quote = bind.dialect.identifier_preparer.quote

    for header in NOTEBOOK_EXPORT_COLUMNS:
        physical_header = _database_identifier(
            header, bind.dialect.max_identifier_length
        )
        if physical_header not in metadata_columns:
            continue
        if physical_header not in project_columns:
            raise RuntimeError(
                f"Workbook field {header!r} exists in metadata but not ts_projects."
            )
        op.execute(
            sa.text(
                f"UPDATE ts_projects AS project SET {quote(physical_header)} = "
                f"COALESCE(project.{quote(physical_header)}, "
                f"(SELECT metadata.{quote(physical_header)} "
                "FROM ts_project_metadata AS metadata "
                f"WHERE metadata.rera_id = project.{quote('RERA_ID')}))"
            )
        )
        op.drop_column("ts_project_metadata", physical_header)


def downgrade() -> None:
    bind = op.get_bind()
    max_length = bind.dialect.max_identifier_length
    quote = bind.dialect.identifier_preparer.quote
    for header in NOTEBOOK_EXPORT_COLUMNS:
        physical_header = _database_identifier(header, max_length)
        if physical_header == header:
            continue
        op.add_column(
            "ts_project_metadata",
            sa.Column(
                physical_header,
                json_type if header in NOTEBOOK_JSON_COLUMNS else sa.Text(),
                nullable=True,
            ),
        )
        op.execute(
            sa.text(
                f"UPDATE ts_project_metadata AS metadata SET "
                f"{quote(physical_header)} = "
                f"(SELECT project.{quote(physical_header)} FROM ts_projects AS project "
                f"WHERE project.{quote('RERA_ID')} = metadata.rera_id)"
            )
        )
