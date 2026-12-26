from shared.database.session import Base
import app.models.models  # Register the existing MahaRERA metadata.
from telangana.models.models import TelanganaProject, TelanganaWorkbookRecord
from telangana.schemas.workbook import (
    NOTEBOOK_COLUMN_ATTRIBUTES,
    NOTEBOOK_EXPORT_COLUMNS,
    NOTEBOOK_JSON_COLUMNS,
)


def test_telanganaproject_uses_only_telangananamespaced_table() -> None:
    columns = set(TelanganaProject.__table__.columns.keys())

    workbook_columns = set(TelanganaWorkbookRecord.__table__.columns.keys())

    assert TelanganaProject.__tablename__ == "ts_project_metadata"
    assert TelanganaWorkbookRecord.__tablename__ == "ts_projects"
    assert "ts_project_metadata" in Base.metadata.tables
    assert "ts_projects" in Base.metadata.tables
    assert "projects" in Base.metadata.tables
    assert "project_completion_date_original" not in columns | workbook_columns
    assert {
        "building_details",
        "plot_details",
        "certificate_end_date",
    } <= columns


def test_telanganaproject_has_all_workbook_headers_as_database_columns() -> None:
    table_columns = {
        column.name: column for column in TelanganaWorkbookRecord.__table__.columns
    }

    assert len(NOTEBOOK_EXPORT_COLUMNS) == 62
    assert set(NOTEBOOK_EXPORT_COLUMNS) == set(table_columns)
    for header, attribute in NOTEBOOK_COLUMN_ATTRIBUTES.items():
        assert getattr(TelanganaWorkbookRecord, attribute).property.columns[0].name == header
    assert all(
        table_columns[header].type.__class__.__name__ in {"JSON", "JSONB"}
        for header in NOTEBOOK_JSON_COLUMNS
    )
