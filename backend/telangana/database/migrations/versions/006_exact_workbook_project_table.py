"""Split operational metadata from the canonical 62-column project table.

Revision ID: ts006
Revises: ts005
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect
from sqlalchemy.dialects import postgresql

from telangana.schemas.workbook import NOTEBOOK_EXPORT_COLUMNS, NOTEBOOK_JSON_COLUMNS

revision = "ts006"
down_revision = "ts005"
branch_labels = None
depends_on = None

json_type = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def _database_identifier(value: str, max_length: int) -> str:
    encoded = value.encode("utf-8")
    if len(encoded) <= max_length:
        return value
    return encoded[:max_length].decode("utf-8", errors="ignore")


_TEXT_FALLBACKS = {
    "Project Name": "project_name",
    "Project - Project Status": "registration_status",
    "Project - Project Type": "project_type",
    "Project - District": "district",
    "Project - Mandal": "mandal",
    "Project - Village/City/Town": "village",
    "Project - Approved Date": "registration_date",
    "Project - Proposed Date of Completion": "proposed_completion_date",
    "Commencing_From": "certificate_commencement_date",
    "Ending_With": "certificate_end_date",
    "Certificate_BottomLeft_Date": "certificate_date",
    "Certificate_File": "certificate_url",
    "RERA_ID": "rera_id",
}
_DATE_FALLBACKS = {
    "Project - Approved Date",
    "Project - Proposed Date of Completion",
    "Commencing_From",
    "Ending_With",
    "Certificate_BottomLeft_Date",
}
_JSON_FALLBACKS = {
    "Promoter Details": ("promoter_details", None),
    "BHK-wise Saleable Area": ("bhk_saleable_area", None),
    "Plot_Details": ("plot_details", None),
    "Building_Wise_Full_Details_1": ("building_details", None),
    "Past Experience Table 1": ("past_experience", None),
    "Building_wise_total_sold": (None, "building_wise_total_sold"),
    "Saleable-wise Total/Sold 1": (None, "saleable_wise_total_sold"),
}


def _column_type(header: str):
    return json_type if header in NOTEBOOK_JSON_COLUMNS else sa.Text()


def _copy_expression(header: str, old_columns: set[str], preparer) -> str:
    quote = preparer.quote
    physical_header = _database_identifier(
        header, preparer.dialect.max_identifier_length
    )
    expressions = []
    if physical_header in old_columns:
        expressions.append(quote(physical_header))
    if "notebook_record" in old_columns:
        operator = "->" if header in NOTEBOOK_JSON_COLUMNS else "->>"
        expressions.append(f"notebook_record {operator} '{header}'")
    if "raw_data" in old_columns:
        operator = "->" if header in NOTEBOOK_JSON_COLUMNS else "->>"
        expressions.append(f"{preparer.quote('raw_data')} {operator} '{header}'")
        if header == "Serial_Number":
            expressions.append(
                f"{preparer.quote('raw_data')} -> 'listing' ->> 'serial_number'"
            )
        elif header == "Last_Modified_Date":
            expressions.append(
                f"{preparer.quote('raw_data')} -> 'listing' ->> 'last_modified_date'"
            )

    if header in _TEXT_FALLBACKS:
        source = _TEXT_FALLBACKS[header]
        source_sql = quote(source)
        if header in _DATE_FALLBACKS:
            source_sql = f"to_char({source_sql}, 'DD/MM/YYYY')"
        expressions.append(source_sql)
    if header == "Project - State":
        expressions.append("'Telangana'")
    if header in _JSON_FALLBACKS:
        source, raw_key = _JSON_FALLBACKS[header]
        if source:
            expressions.append(quote(source))
        elif raw_key:
            expressions.append(f"{quote('raw_data')} -> '{raw_key}'")

    if not expressions:
        return "NULL"
    return f"COALESCE({', '.join(expressions)})"


def _rename_primary_key(bind, table: str, new_name: str) -> None:
    constraint = inspect(bind).get_pk_constraint(table_name=table)
    old_name = constraint.get("name")
    if not old_name:
        raise RuntimeError(f"Cannot identify the primary key constraint for {table}.")
    if old_name != new_name:
        quote = bind.dialect.identifier_preparer.quote
        op.execute(
            f"ALTER TABLE {quote(table)} RENAME CONSTRAINT "
            f"{quote(old_name)} TO {quote(new_name)}"
        )


def upgrade() -> None:
    bind = op.get_bind()
    tables = set(inspect(bind).get_table_names())
    if "ts_project_metadata" in tables:
        if "ts_projects" not in tables:
            raise RuntimeError(
                "The Telangana workbook table is missing after the metadata split."
            )
        return
    if "ts_projects" not in tables:
        raise RuntimeError("Cannot migrate Telangana projects: ts_projects is missing.")

    old_columns = {
        column["name"] for column in inspect(bind).get_columns("ts_projects")
    }
    op.rename_table("ts_projects", "ts_project_metadata")
    _rename_primary_key(bind, "ts_project_metadata", "ts_project_metadata_pkey")

    columns = [
        sa.Column(
            header,
            _column_type(header),
            primary_key=header == "RERA_ID",
        )
        for header in NOTEBOOK_EXPORT_COLUMNS
    ]
    op.create_table(
        "ts_projects",
        *columns,
        sa.ForeignKeyConstraint(
            ["RERA_ID"],
            ["ts_project_metadata.rera_id"],
            name="fk_ts_projects_rera_id_metadata",
            ondelete="CASCADE",
        ),
    )

    preparer = bind.dialect.identifier_preparer
    quoted_headers = ", ".join(preparer.quote(header) for header in NOTEBOOK_EXPORT_COLUMNS)
    select_values = ", ".join(
        _copy_expression(header, old_columns, preparer)
        for header in NOTEBOOK_EXPORT_COLUMNS
    )
    op.execute(
        sa.text(
            f"INSERT INTO ts_projects ({quoted_headers}) "
            f"SELECT {select_values} FROM ts_project_metadata "
            "WHERE rera_id IS NOT NULL"
        )
    )

    for header in reversed(NOTEBOOK_EXPORT_COLUMNS):
        physical_header = _database_identifier(header, bind.dialect.max_identifier_length)
        if physical_header in old_columns:
            op.drop_column("ts_project_metadata", physical_header)
    if "notebook_record" in old_columns:
        op.drop_column("ts_project_metadata", "notebook_record")


def downgrade() -> None:
    bind = op.get_bind()
    preparer = bind.dialect.identifier_preparer
    quote = preparer.quote
    op.rename_table("ts_projects", "ts_project_workbook_backup")
    op.rename_table("ts_project_metadata", "ts_projects")

    for header in NOTEBOOK_EXPORT_COLUMNS:
        op.add_column(
            "ts_projects",
            sa.Column(header, _column_type(header), nullable=True),
        )
    op.add_column("ts_projects", sa.Column("notebook_record", json_type, nullable=True))

    for header in NOTEBOOK_EXPORT_COLUMNS:
        op.execute(
            sa.text(
                f"UPDATE ts_projects SET {quote(header)} = "
                f"(SELECT {quote(header)} FROM ts_project_workbook_backup "
                f"WHERE {quote('RERA_ID')} = ts_projects.rera_id)"
            )
        )

    json_fields = ", ".join(
        f"'{header}', to_jsonb(p.{quote(header)})"
        for header in NOTEBOOK_EXPORT_COLUMNS
    )
    op.execute(
        sa.text(
            f"UPDATE ts_projects AS p SET notebook_record = "
            f"jsonb_build_object({json_fields})"
        )
    )
    op.drop_table("ts_project_workbook_backup")
    _rename_primary_key(bind, "ts_projects", "ts_projects_pkey")
