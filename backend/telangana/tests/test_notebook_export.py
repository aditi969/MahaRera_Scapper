import asyncio
import csv
import io
import json
from datetime import date
from types import SimpleNamespace

from openpyxl import load_workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from .conftest import create_telanganaproject_table
from telangana.models.models import TelanganaProject, TelanganaWorkbookRecord
from telangana.services.projects import upsert_telangana_project
from telangana.routes.telangana import export_telangana_projects
from telangana.services.notebook_export import (
    NOTEBOOK_EXPORT_COLUMNS,
    build_notebook_record,
    project_export_values,
    serialize_export_value,
)
from telangana.services.projects import find_duplicate_project
from telangana.routes.telangana import _xlsx_payload
from telangana.schemas.workbook import NOTEBOOK_COLUMN_ATTRIBUTES


def test_notebook_record_preserves_workbook_fields_and_nested_structure() -> None:
    project = {
        "rera_id": "P02500000001",
        "project_name": "River View",
        "project_type": "Residential",
        "district": "Hyderabad",
        "registration_date": date(2024, 6, 1),
        "certificate_url": "https://rera.telangana.gov.in/certificate.pdf",
        "certificate_commencement_date": date(2024, 6, 1),
        "promoter_details": {"Promoter Name": "Example Estates"},
        "bhk_saleable_area": [{"3bhk": ["144.3", "149.8"]}],
        "building_details": [
            {
                "building_name": "Tower A",
                "floors": "6",
                "basements": "1",
                "apartment_types": [
                    {
                        "apartment type": "3 BHK",
                        "saleable area (in sqmts)": "144.3",
                        "number of apartment": "10",
                        "number of booked apartment": "2",
                    },
                    {
                        "apartment type": "3 BHK",
                        "saleable area (in sqmts)": "149.8",
                        "number of apartment": "4",
                        "number of booked apartment": "1",
                    },
                ],
            }
        ],
        "raw_data": {
            "Project - Authority Name": "GHMC",
            "Project - Sy.No/TS No.": "83/1",
            "building_wise_total_sold": [["Tower A", 14, 3]],
            "listing": {
                "serial_number": "1",
                "last_modified_date": "31/08/2018 00:00:00",
            },
        },
    }

    record = build_notebook_record(project)

    assert tuple(record) == NOTEBOOK_EXPORT_COLUMNS
    assert len(NOTEBOOK_EXPORT_COLUMNS) == 62
    assert record["Project - Authority Name"] == "GHMC"
    assert record["Project - Sy.No/TS No."] == "83/1"
    assert record["Serial_Number"] == "1"
    assert record["RERA_ID"] == "P02500000001"
    assert record["Project - Approved Date"] == "01/06/2024"
    json.dumps(record)
    assert record["Building Names"] == ["Tower A"]
    assert record["Number of Slab of Super Structure"] == ["6"]
    assert record["BHK Summary 1"] == [
        {"3BHK": {"total": 14, "sold": 3, "avg_area": 147.05}}
    ]


def test_notebook_record_uses_listing_name_and_compact_building_rows() -> None:
    record = build_notebook_record(
        {
            "project_name": "Promoter Name",
            "building_details": [
                {
                    "apartment_types": [
                        {
                            "sr.no.": "1",
                            "floor id": "2",
                            "mortgage area": "False",
                            "apartment type": "3 BHK",
                            "saleable area (in sqmts)": "144.3",
                            "number of apartment": "1",
                        }
                    ]
                }
            ],
            "raw_data": {
                "Project Name": "Promoter Name",
                "listing": {"project_name": "River View"},
            },
        }
    )

    assert record["Project Name"] == "River View"
    assert record["Building_Wise_Full_Details_1"] == [
        {"1": [2, "False", "3 BHK", 144.3, 1]}
    ]


def test_export_values_are_not_truncated() -> None:
    assert len(serialize_export_value({"details": "x" * 30001})) > 30000
    assert len(serialize_export_value("x" * 30001)) == 30001


def test_long_notebook_fields_are_split_without_losing_json_data() -> None:
    buildings = [
        {
            "building_name": f"Tower {index}",
            "apartment_types": [
                {
                    "sr.no.": "1",
                    "floor id": "1",
                    "mortgage area": "No",
                    "apartment type": "3 BHK",
                    "saleable area (in sqmts)": "100",
                    "number of apartment": "1",
                }
            ],
        }
        for index in range(1100)
    ]
    past_experience = [
        {"Project Name": f"Past project {index}", "Details": "x" * 80}
        for index in range(350)
    ]

    record = build_notebook_record(
        {"building_details": buildings, "past_experience": past_experience}
    )
    bhk_chunks = [record["BHK Summary 1"], record["BHK Summary 2"]]
    detail_chunks = [
        record["Building_Wise_Full_Details_1"],
        record["Building_Wise_Full_Details_2"],
        record["Building_Wise_Full_Details_3"],
    ]

    assert all(isinstance(chunk, str) and len(chunk) <= 30000 for chunk in bhk_chunks)
    assert len(json.loads("".join(bhk_chunks))) == len(buildings)
    assert all(isinstance(chunk, str) and len(chunk) <= 30000 for chunk in detail_chunks if chunk)
    assert len(json.loads("".join(chunk or "" for chunk in detail_chunks))) == len(buildings)
    experience_chunks = [
        record["Past Experience Table 1"],
        record["Past Experience Table 2"],
    ]
    assert len(json.loads("".join(experience_chunks))) == len(past_experience)


def test_xlsx_moves_oversized_cells_to_lossless_overflow_sheet() -> None:
    row = [None] * len(NOTEBOOK_EXPORT_COLUMNS)
    row[NOTEBOOK_EXPORT_COLUMNS.index("RERA_ID")] = "P02500000001"
    long_value = "x" * 40001
    row[NOTEBOOK_EXPORT_COLUMNS.index("Plot_Details")] = long_value

    workbook = load_workbook(io.BytesIO(_xlsx_payload([row])), data_only=True)
    sheet = workbook["Telangana Projects"]
    overflow = workbook["Long Values"]
    chunks = [overflow.cell(row=index, column=4).value for index in (2, 3)]

    assert sheet.max_column == 62
    assert sheet.cell(row=2, column=NOTEBOOK_EXPORT_COLUMNS.index("Plot_Details") + 1).value.startswith(
        "Full value in Long Values sheet"
    )
    assert "".join(chunks) == long_value
    assert all(len(chunk) <= 30000 for chunk in chunks)


def test_duplicate_detection_ignores_header_text_as_project_name() -> None:
    engine = create_engine("sqlite://")
    create_telanganaproject_table(engine)
    with Session(engine) as db:
        db.add(
            TelanganaProject(
                rera_id="P02500000001",
                project_name="Promoter Name",
                project_type="Residential",
            )
        )
        db.commit()

        assert (
            find_duplicate_project(
                db,
                {
                    "rera_id": "P02500000002",
                    "project_name": "Promoter Name",
                    "project_type": "Residential",
                },
                smart_check=True,
            )
            is None
        )


def test_export_serializes_nested_values_and_maps_older_project_rows() -> None:
    project = SimpleNamespace(
        notebook_record=None,
        rera_id="P02500000001",
        project_name="River View",
        project_type="Residential",
        registration_status="New Project",
        proposed_completion_date=None,
        district="Hyderabad",
        mandal=None,
        village=None,
        bhk_saleable_area=[{"3bhk": ["144.3"]}],
        building_details=[],
        plot_details=None,
        certificate_url=None,
        certificate_commencement_date=None,
        certificate_end_date=None,
        certificate_date=None,
        promoter_details={"Promoter Name": "Example Estates"},
        registration_date=None,
        past_experience=[],
        raw_data={},
    )

    values = project_export_values(project)
    row = dict(zip(NOTEBOOK_EXPORT_COLUMNS, values))

    assert len(values) == 62
    assert row["Project Name"] == "River View"
    assert row["Project - District"] == "Hyderabad"
    assert json.loads(row["BHK-wise Saleable Area"]) == [{"3bhk": ["144.3"]}]
    assert json.loads(row["Promoter Details"]) == {
        "Promoter Name": "Example Estates"
    }


def test_export_reads_workbook_columns_when_notebook_record_is_missing() -> None:
    project = SimpleNamespace(
        notebook_record=None,
        **{
            NOTEBOOK_COLUMN_ATTRIBUTES["Project Name"]: "River View",
            NOTEBOOK_COLUMN_ATTRIBUTES["RERA_ID"]: "P02500000001",
            NOTEBOOK_COLUMN_ATTRIBUTES["BHK-wise Saleable Area"]: [
                {"3bhk": ["144.3"]}
            ],
        },
    )

    values = project_export_values(project)
    row = dict(zip(NOTEBOOK_EXPORT_COLUMNS, values))

    assert row["Project Name"] == "River View"
    assert row["RERA_ID"] == "P02500000001"
    assert json.loads(row["BHK-wise Saleable Area"]) == [{"3bhk": ["144.3"]}]


def test_download_routes_use_the_workbook_header_and_field_order() -> None:
    engine = create_engine("sqlite://")
    create_telanganaproject_table(engine)
    with Session(engine) as db:
        record = build_notebook_record(
            {
                "rera_id": "P02500000001",
                "project_name": "River View",
                "district": "Hyderabad",
                "bhk_saleable_area": [{"3bhk": ["144.3"]}],
            }
        )
        db.add(
            TelanganaProject(
                rera_id="P02500000001",
                project_name="River View",
            )
        )
        db.add(
            TelanganaWorkbookRecord(
                workbook_rera_id="P02500000001",
                **{
                    NOTEBOOK_COLUMN_ATTRIBUTES[column]: value
                    for column, value in record.items()
                    if column != "RERA_ID"
                },
            )
        )
        db.commit()

        csv_response = export_telangana_projects(format="csv", db=db)
        csv_body = asyncio.run(_read_streaming_response(csv_response))
        csv_rows = list(csv.reader(io.StringIO(csv_body.decode("utf-8"))))
        assert tuple(csv_rows[0]) == NOTEBOOK_EXPORT_COLUMNS
        assert csv_rows[1][NOTEBOOK_EXPORT_COLUMNS.index("Project Name")] == "River View"

        xlsx_response = export_telangana_projects(format="xlsx", db=db)
        xlsx_body = asyncio.run(_read_streaming_response(xlsx_response))
        workbook = load_workbook(io.BytesIO(xlsx_body), read_only=True, data_only=True)
        rows = workbook.active.iter_rows(values_only=True)
        assert tuple(next(rows)) == NOTEBOOK_EXPORT_COLUMNS
        assert tuple(next(rows))[NOTEBOOK_EXPORT_COLUMNS.index("RERA_ID")] == "P02500000001"


def test_upsert_persists_exact_workbook_columns_and_keeps_existing_values() -> None:
    engine = create_engine("sqlite://")
    create_telanganaproject_table(engine)
    with Session(engine) as db:
        project = upsert_telangana_project(
            db,
            {
                "rera_id": "P02500000001",
                "project_name": "River View",
                "district": "Hyderabad",
                "raw_data": {
                    "Project - Authority Name": "GHMC",
                    "listing": {"serial_number": "1"},
                },
                "building_details": [
                    {"building_name": "Tower A", "apartment_types": []}
                ],
            },
        )
        db.commit()
        db.expire_all()

        workbook_record = (
            db.query(TelanganaWorkbookRecord)
            .filter_by(workbook_rera_id=project.rera_id)
            .one()
        )
        assert workbook_record.workbook_project_name == "River View"
        assert workbook_record.workbook_project_authority_name == "GHMC"
        assert workbook_record.workbook_building_names == ["Tower A"]
        assert len(TelanganaWorkbookRecord.__table__.columns) == 62
        assert {
            column.name for column in TelanganaWorkbookRecord.__table__.columns
        } == set(NOTEBOOK_EXPORT_COLUMNS)

        upsert_telangana_project(
            db,
            {
                "rera_id": "P02500000001",
                "project_name": "River View",
                "raw_data": {},
            },
        )
        db.commit()
        db.expire_all()
        workbook_record = (
            db.query(TelanganaWorkbookRecord)
            .filter_by(workbook_rera_id="P02500000001")
            .one()
        )
        assert workbook_record.workbook_project_authority_name == "GHMC"


async def _read_streaming_response(response) -> bytes:
    chunks = []
    async for chunk in response.body_iterator:
        chunks.append(chunk.encode() if isinstance(chunk, str) else chunk)
    return b"".join(chunks)
