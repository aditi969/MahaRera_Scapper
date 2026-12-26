"""Repair listing-derived project names and workbook building details.

Revision ID: ts009
Revises: ts008
"""
import json

from alembic import op
import sqlalchemy as sa

revision = "ts009"
down_revision = "ts008"
branch_labels = None
depends_on = None

_PLACEHOLDER_NAMES = {
    "name of project",
    "project name",
    "promoter name",
}


def _number(value):
    try:
        number = float(str(value).replace(",", "").strip())
    except (TypeError, ValueError):
        return value
    return int(number) if number.is_integer() else number


def _building_rows(buildings):
    if isinstance(buildings, str):
        try:
            buildings = json.loads(buildings)
        except ValueError:
            return []
    if not isinstance(buildings, list):
        return []

    result = []
    for building in buildings:
        if not isinstance(building, dict):
            continue
        apartment_rows = {}
        for apartment in building.get("apartment_types") or []:
            if not isinstance(apartment, dict):
                continue
            serial = next(
                (
                    apartment[key]
                    for key in ("sr.no.", "sr. no.", "serial number")
                    if apartment.get(key) is not None
                    and str(apartment[key]).strip()
                ),
                None,
            )
            if serial is None:
                continue
            apartment_rows[str(serial)] = [
                _number(apartment.get("floor id")),
                apartment.get("mortgage area"),
                apartment.get("apartment type"),
                _number(apartment.get("saleable area (in sqmts)")),
                _number(apartment.get("number of apartment")),
            ]
        if apartment_rows:
            result.append(apartment_rows)
    return result


def upgrade() -> None:
    bind = op.get_bind()
    metadata = sa.MetaData()
    projects = sa.Table("ts_project_metadata", metadata, autoload_with=bind)
    workbook = sa.Table("ts_projects", metadata, autoload_with=bind)
    rows = bind.execute(
        sa.select(
            projects.c.rera_id,
            projects.c.project_name,
            projects.c.raw_data,
            projects.c.building_details,
        )
    ).mappings().all()

    for row in rows:
        raw_data = row["raw_data"]
        if isinstance(raw_data, str):
            try:
                raw_data = json.loads(raw_data)
            except ValueError:
                raw_data = {}
        if not isinstance(raw_data, dict):
            raw_data = {}
        listing = raw_data.get("listing") or {}
        listing_name = (
            str(listing.get("project_name") or "").strip()
            if isinstance(listing, dict)
            else ""
        )
        current_name = str(row["project_name"] or "").strip()
        if (
            listing_name
            and listing_name.casefold() not in _PLACEHOLDER_NAMES
            and current_name.casefold() in _PLACEHOLDER_NAMES
        ):
            bind.execute(
                projects.update()
                .where(projects.c.rera_id == row["rera_id"])
                .values(project_name=listing_name)
            )
            bind.execute(
                workbook.update()
                .where(workbook.c["RERA_ID"] == row["rera_id"])
                .values(**{"Project Name": listing_name})
            )

        details = _building_rows(row["building_details"])
        if details:
            bind.execute(
                workbook.update()
                .where(workbook.c["RERA_ID"] == row["rera_id"])
                .values(**{"Building_Wise_Full_Details_1": details})
            )


def downgrade() -> None:
    pass
