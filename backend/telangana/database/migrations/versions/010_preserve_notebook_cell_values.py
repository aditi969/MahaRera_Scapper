"""Split oversized notebook values across their existing continuation columns.

Revision ID: ts010
Revises: ts009
"""
import json

from alembic import op
import sqlalchemy as sa

revision = "ts010"
down_revision = "ts009"
branch_labels = None
depends_on = None

_CELL_LIMIT = 30000
_COLUMN_GROUPS = (
    ("BHK Summary 1", "BHK Summary 2"),
    (
        "Building_Wise_Full_Details_1",
        "Building_Wise_Full_Details_2",
        "Building_Wise_Full_Details_3",
    ),
    ("Past Experience Table 1", "Past Experience Table 2"),
)


def _text(value):
    if isinstance(value, str):
        return value
    return json.dumps(
        value,
        ensure_ascii=False,
        default=str,
        separators=(",", ":"),
    )


def upgrade() -> None:
    bind = op.get_bind()
    metadata = sa.MetaData()
    workbook = sa.Table("ts_projects", metadata, autoload_with=bind)
    columns = [
        workbook.c["RERA_ID"],
        *(
            workbook.c[column]
            for group in _COLUMN_GROUPS
            for column in group
        ),
    ]
    rows = bind.execute(sa.select(*columns)).mappings().all()

    for row in rows:
        updates = {}
        for group in _COLUMN_GROUPS:
            values = [row[column] for column in group]
            if not any(value is not None for value in values):
                continue
            if any(value is not None for value in values[1:]) and all(
                value is None or isinstance(value, str) for value in values
            ):
                text = "".join(value or "" for value in values)
            else:
                if values[0] is None:
                    continue
                text = _text(values[0])

            if len(text) <= _CELL_LIMIT:
                if any(value is not None for value in values[1:]) and all(
                    value is None or isinstance(value, str) for value in values
                ):
                    updates[group[0]] = text or None
                    updates.update({column: None for column in group[1:]})
                continue
            if len(text) > _CELL_LIMIT * len(group):
                raise RuntimeError(
                    f"{row['RERA_ID']} {group[0]} exceeds available continuation columns."
                )
            for index, column in enumerate(group):
                start = index * _CELL_LIMIT
                updates[column] = text[start : start + _CELL_LIMIT] or None

        if updates:
            bind.execute(
                workbook.update()
                .where(workbook.c["RERA_ID"] == row["RERA_ID"])
                .values(**updates)
            )


def downgrade() -> None:
    bind = op.get_bind()
    metadata = sa.MetaData()
    workbook = sa.Table("ts_projects", metadata, autoload_with=bind)
    columns = [
        workbook.c["RERA_ID"],
        *(
            workbook.c[column]
            for group in _COLUMN_GROUPS
            for column in group
        ),
    ]
    rows = bind.execute(sa.select(*columns)).mappings().all()

    for row in rows:
        updates = {}
        for group in _COLUMN_GROUPS:
            values = [row[column] for column in group]
            if not any(value is not None for value in values[1:]):
                continue
            if not all(value is None or isinstance(value, str) for value in values):
                continue
            updates[group[0]] = "".join(value or "" for value in values) or None
            updates.update({column: None for column in group[1:]})
        if updates:
            bind.execute(
                workbook.update()
                .where(workbook.c["RERA_ID"] == row["RERA_ID"])
                .values(**updates)
            )
