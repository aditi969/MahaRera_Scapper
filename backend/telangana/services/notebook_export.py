"""Canonical Telangana workbook-shaped project records and serialization."""
from __future__ import annotations

import json
import re
from datetime import date, datetime
from typing import Any, Dict, Mapping

from telangana.schemas.workbook import (
    NOTEBOOK_COLUMN_ATTRIBUTES,
    NOTEBOOK_EXPORT_COLUMNS,
)

# Leave room below Excel's 32,767-character cell limit.
NOTEBOOK_CHUNK_CHAR_LIMIT = 30000
_PLACEHOLDER_VALUES = {
    "completion date",
    "district",
    "mandal",
    "name of project",
    "name of promoter",
    "not recorded",
    "project name",
    "project status",
    "project type",
    "proposed date of completion",
    "promoter name",
    "registration status",
    "status",
    "taluka",
    "village",
    "village city town",
}


def _first_value(source: Mapping[str, Any], *keys: str) -> Any:
    for key in keys:
        value = source.get(key)
        if value is not None and (not isinstance(value, str) or value.strip()):
            normalized = (
                re.sub(r"[^a-z0-9]+", " ", value.casefold()).strip()
                if isinstance(value, str)
                else ""
            )
            if normalized in _PLACEHOLDER_VALUES:
                continue
            return value
    return None


def _number(value: Any) -> float | None:
    try:
        return float(str(value).replace(",", "").strip())
    except (TypeError, ValueError):
        return None


def _workbook_number(value: Any) -> Any:
    number = _number(value)
    if number is None:
        return value
    return int(number) if number.is_integer() else number


def _building_wise_full_details(
    buildings: list[Dict[str, Any]],
) -> list[Dict[str, list[Any]]]:
    result: list[Dict[str, list[Any]]] = []
    for building in buildings:
        apartment_rows: Dict[str, list[Any]] = {}
        for apartment in building.get("apartment_types") or []:
            serial = _first_value(apartment, "sr.no.", "sr. no.", "serial number")
            if serial is None:
                continue
            apartment_rows[str(serial)] = [
                _workbook_number(_first_value(apartment, "floor id")),
                _first_value(apartment, "mortgage area"),
                _first_value(apartment, "apartment type"),
                _workbook_number(_first_value(apartment, "saleable area (in sqmts)")),
                _workbook_number(_first_value(apartment, "number of apartment")),
            ]
        if apartment_rows:
            result.append(apartment_rows)
    return result


def _json_safe(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.strftime("%d/%m/%Y %H:%M:%S")
    if isinstance(value, date):
        return value.strftime("%d/%m/%Y")
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_json_safe(item) for item in value]
    return value


def _building_summary(buildings: list[Dict[str, Any]]) -> list[Dict[str, Any]]:
    summaries: list[Dict[str, Any]] = []
    for building in buildings:
        by_type: Dict[str, Dict[str, Any]] = {}
        for apartment in building.get("apartment_types") or []:
            label = " ".join(
                str(apartment.get("apartment type") or "").upper().split()
            ).replace(" ", "")
            if not label:
                continue
            summary = by_type.setdefault(
                label, {"total": 0, "sold": 0, "_areas": []}
            )
            total = _number(apartment.get("number of apartment"))
            sold = _number(apartment.get("number of booked apartment"))
            area = _number(apartment.get("saleable area (in sqmts)"))
            if total is not None:
                summary["total"] += int(total)
            if sold is not None:
                summary["sold"] += int(sold)
            if area is not None:
                summary["_areas"].append(area)

        result: Dict[str, Any] = {}
        for label, summary in by_type.items():
            areas = summary.pop("_areas")
            result[label] = {
                **summary,
                "avg_area": round(sum(areas) / len(areas), 2) if areas else None,
            }
        summaries.append(result)
    return summaries


def _chunk_notebook_fields(record: Dict[str, Any]) -> None:
    column_groups = (
        ("BHK Summary 1", "BHK Summary 2"),
        (
            "Building_Wise_Full_Details_1",
            "Building_Wise_Full_Details_2",
            "Building_Wise_Full_Details_3",
        ),
        ("Past Experience Table 1", "Past Experience Table 2"),
    )
    for columns in column_groups:
        values = [record.get(column) for column in columns]
        if not any(value is not None for value in values):
            continue
        if any(value is not None for value in values[1:]) and all(
            value is None or isinstance(value, str) for value in values
        ):
            text = "".join(value or "" for value in values)
        else:
            value = values[0]
            if value is None:
                continue
            text = (
                value
                if isinstance(value, str)
                else json.dumps(
                    _json_safe(value),
                    ensure_ascii=False,
                    default=str,
                    separators=(",", ":"),
                )
            )
        if len(text) <= NOTEBOOK_CHUNK_CHAR_LIMIT:
            if any(value is not None for value in values[1:]) and all(
                value is None or isinstance(value, str) for value in values
            ):
                record[columns[0]] = text or None
                for column in columns[1:]:
                    record[column] = None
            continue
        if len(text) > NOTEBOOK_CHUNK_CHAR_LIMIT * len(columns):
            raise ValueError(
                f"{columns[0]} exceeds the available notebook chunk columns."
            )
        for index, column in enumerate(columns):
            start = index * NOTEBOOK_CHUNK_CHAR_LIMIT
            record[column] = text[start : start + NOTEBOOK_CHUNK_CHAR_LIMIT] or None


def build_notebook_record(project: Mapping[str, Any]) -> Dict[str, Any]:
    """Map normalized/extracted values to the supplied Telangana workbook layout."""
    raw = project.get("raw_data") or {}
    if not isinstance(raw, Mapping):
        raw = {}
    listing = raw.get("listing") or {}
    if not isinstance(listing, Mapping):
        listing = {}

    record: Dict[str, Any] = {column: raw.get(column) for column in NOTEBOOK_EXPORT_COLUMNS}
    aliases = {
        "Project Name": (
            _first_value(project, "project_name")
            or _first_value(listing, "project_name")
            or _first_value(raw, "Project Name")
        ),
        "Serial_Number": listing.get("serial_number"),
        "Last_Modified_Date": listing.get("last_modified_date"),
        "Project - Project Status": _first_value(
            raw, "Project - Project Status", "Project Status"
        ) or _first_value(project, "registration_status"),
        "Project - Proposed Date of Completion": _first_value(
            raw,
            "Project - Proposed Date of Completion",
            "Proposed Date of Completion",
        ) or _first_value(project, "proposed_completion_date"),
        "Project - Project Type": _first_value(
            raw, "Project - Project Type", "Project Type", "Type of Project"
        ) or _first_value(project, "project_type"),
        "Project - State": _first_value(raw, "Project - State", "State") or "Telangana",
        "Project - District": _first_value(
            raw, "Project - District", "District"
        ) or _first_value(project, "district"),
        "Project - Mandal": _first_value(raw, "Project - Mandal", "Mandal") or _first_value(
            project, "mandal"
        ),
        "Project - Village/City/Town": _first_value(
            raw, "Project - Village/City/Town", "Village/City/Town", "Village"
        ) or _first_value(project, "village"),
        "BHK-wise Saleable Area": _first_value(project, "bhk_saleable_area"),
        "Building_wise_total_sold": raw.get("building_wise_total_sold"),
        "Plot_Details": _first_value(project, "plot_details"),
        "Certificate_File": _first_value(project, "certificate_url"),
        "Commencing_From": _first_value(project, "certificate_commencement_date"),
        "Ending_With": _first_value(project, "certificate_end_date"),
        "Certificate_BottomLeft_Date": _first_value(project, "certificate_date"),
        "RERA_ID": _first_value(project, "rera_id"),
        "Promoter Details": _first_value(project, "promoter_details"),
        "Project - Approved Date": _first_value(
            raw, "Project - Approved Date", "Approved Date"
        ) or _first_value(project, "registration_date"),
    }
    for column, value in aliases.items():
        if value is not None:
            record[column] = value

    buildings = project.get("building_details") or []
    if not isinstance(buildings, list):
        buildings = []
    building_names = []
    for building in buildings:
        name = str(building.get("building_name") or "").strip()
        completion = str(building.get("completion_date_label") or "").strip()
        building_names.append(f"{name} - {completion}" if completion else name)
    building_columns = {
        "Building Names": "building_name",
        "Number of Slab of Super Structure": "floors",
        "Number of Basement": "basements",
        "Number of Plinth": "plinths",
        "Number of Podium": "podiums",
        "Number of Stilts": "stilts",
        "Number of Open Parking": "open_parkings",
    }
    for column, field in building_columns.items():
        if record.get(column) is None:
            record[column] = (
                building_names
                if column == "Building Names"
                else [building.get(field, "") for building in buildings]
            )
    if record.get("Building wise completion date") is None:
        record["Building wise completion date"] = building_names
    if record.get("Total Parking Area (In sqmts)") is None:
        record["Total Parking Area (In sqmts)"] = [
            building.get("closed_parkings", "") for building in buildings
        ]

    if record.get("BHK Summary 1") is None:
        record["BHK Summary 1"] = _building_summary(buildings)
    if record.get("Saleable-wise Total/Sold 1") is None:
        record["Saleable-wise Total/Sold 1"] = raw.get("saleable_wise_total_sold")
    if record.get("Building_Wise_Full_Details_1") is None:
        record["Building_Wise_Full_Details_1"] = (
            _building_wise_full_details(buildings)
            or raw.get("building_wise_full_details")
            or buildings
        )
    if record.get("Past Experience Table 1") is None:
        record["Past Experience Table 1"] = _first_value(project, "past_experience")
    _chunk_notebook_fields(record)
    return {column: _json_safe(record[column]) for column in NOTEBOOK_EXPORT_COLUMNS}


def serialize_export_value(value: Any) -> Any:
    if isinstance(value, (dict, list)):
        return json.dumps(
            value, ensure_ascii=False, default=str, separators=(",", ":")
        )
    if isinstance(value, datetime):
        value = value.strftime("%d/%m/%Y %H:%M:%S")
    elif isinstance(value, date):
        value = value.strftime("%d/%m/%Y")
    return value


def project_export_values(project: Any) -> list[Any]:
    """Return one workbook-compatible row, including a fallback for older records."""
    workbook = getattr(project, "workbook_record", None)
    saved_record = getattr(project, "notebook_record", None)
    if isinstance(saved_record, Mapping):
        record = dict(saved_record)
    else:
        record = build_notebook_record(
            {
                column: getattr(project, column, None)
                for column in (
                    "project_name",
                    "project_type",
                    "registration_status",
                    "proposed_completion_date",
                    "district",
                    "mandal",
                    "village",
                    "bhk_saleable_area",
                    "building_details",
                    "plot_details",
                    "certificate_url",
                    "certificate_commencement_date",
                    "certificate_end_date",
                    "certificate_date",
                    "rera_id",
                    "promoter_details",
                    "registration_date",
                    "past_experience",
                    "raw_data",
                )
            }
        )
    if workbook is not None:
        for column, attribute_name in NOTEBOOK_COLUMN_ATTRIBUTES.items():
            value = getattr(workbook, attribute_name, None)
            if value is not None:
                record[column] = value
    elif not isinstance(saved_record, Mapping):
        for column, attribute_name in NOTEBOOK_COLUMN_ATTRIBUTES.items():
            value = getattr(project, attribute_name, None)
            if value is not None:
                record[column] = value
    return [
        serialize_export_value(record.get(column))
        for column in NOTEBOOK_EXPORT_COLUMNS
    ]
