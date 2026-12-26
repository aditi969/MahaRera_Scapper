"""Telangana-specific project persistence and field-quality rules."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List

from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert as postgresql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from telangana.models.models import (
    TelanganaDataQualityCheck,
    TelanganaProject,
    TelanganaWorkbookRecord,
)
from telangana.schemas.workbook import NOTEBOOK_COLUMN_ATTRIBUTES
from telangana.services.notebook_export import build_notebook_record


def _insert_for_dialect(db: Session, model):
    if db.bind is None:
        raise RuntimeError("The database session is not bound to an engine.")
    if db.bind.dialect.name == "postgresql":
        return postgresql_insert(model)
    if db.bind.dialect.name == "sqlite":
        return sqlite_insert(model)
    raise NotImplementedError(
        f"Project upserts are not supported for {db.bind.dialect.name}."
    )


def _normalize_duplicate_value(value: Any) -> str:
    normalized = " ".join(str(value or "").split()).casefold()
    if normalized in {
        "district",
        "mandal",
        "not recorded",
        "project name",
        "project status",
        "project type",
        "promoter name",
        "registration status",
        "status",
        "taluka",
        "village",
    }:
        return ""
    return normalized


def find_duplicate_project(
    db: Session, values: Dict[str, Any], *, smart_check: bool
) -> TelanganaProject | None:
    """Match saved records by registration ID, or by project name and type."""
    rera_id = _normalize_duplicate_value(values.get("rera_id"))
    if rera_id:
        existing = db.query(TelanganaProject).filter(
            func.lower(func.trim(TelanganaProject.rera_id)) == rera_id
        ).first()
        if existing is not None:
            return existing

    project_name = _normalize_duplicate_value(values.get("project_name"))
    project_type = _normalize_duplicate_value(values.get("project_type"))
    if not smart_check or not project_name or not project_type:
        return None

    candidates = (
        db.query(TelanganaProject)
        .filter(func.lower(func.trim(TelanganaProject.project_name)) == project_name)
        .all()
    )
    return next(
        (
            candidate
            for candidate in candidates
            if _normalize_duplicate_value(candidate.project_name) == project_name
            and _normalize_duplicate_value(
                candidate.project_type
                or (candidate.raw_data or {}).get("Project - Project Type")
            )
            == project_type
        ),
        None,
    )


def upsert_telangana_project(db: Session, values: Dict[str, Any]) -> TelanganaProject:
    """Insert or safely update a Telangana record without clearing absent values."""
    workbook_values = build_notebook_record(values)
    project_data = {
        key: value
        for key, value in values.items()
        if key in TelanganaProject.__table__.columns
        and key not in {"id", "created_at", "updated_at"}
        and value is not None
        and not (isinstance(value, str) and not value.strip())
    }
    rera_id = str(project_data.get("rera_id", "")).strip()
    if not rera_id:
        raise ValueError("A Telangana RERA registration ID is required.")
    project_data["rera_id"] = rera_id
    project_data.setdefault("scraped_at", datetime.now(timezone.utc))

    statement = _insert_for_dialect(db, TelanganaProject).values(**project_data)
    update_values = {
        key: getattr(statement.excluded, key)
        for key in project_data
        if key != "rera_id"
    }
    update_values["updated_at"] = func.now()
    statement = statement.on_conflict_do_update(
        index_elements=[TelanganaProject.rera_id],
        set_=update_values,
    )
    db.execute(statement)

    record_data = {
        attribute_name: workbook_values[column]
        for column, attribute_name in NOTEBOOK_COLUMN_ATTRIBUTES.items()
        if workbook_values[column] is not None
        and workbook_values[column] != []
        and workbook_values[column] != {}
        and workbook_values[column] != ""
    }
    record_data["workbook_rera_id"] = rera_id
    workbook_statement = _insert_for_dialect(db, TelanganaWorkbookRecord).values(
        **record_data
    )
    workbook_updates = {
        key: getattr(workbook_statement.excluded, key)
        for key in record_data
        if key != "workbook_rera_id"
    }
    if workbook_updates:
        workbook_statement = workbook_statement.on_conflict_do_update(
            index_elements=[TelanganaWorkbookRecord.workbook_rera_id],
            set_=workbook_updates,
        )
    else:
        workbook_statement = workbook_statement.on_conflict_do_nothing(
            index_elements=[TelanganaWorkbookRecord.workbook_rera_id]
        )
    db.execute(workbook_statement)
    db.flush()
    return db.query(TelanganaProject).filter_by(rera_id=rera_id).one()


def project_quality_issues(project: TelanganaProject) -> List[Dict[str, str]]:
    """Check fields expected from a usable project record without MahaRERA rules."""
    issues: List[Dict[str, str]] = []
    for field, value in (
        ("project_name", project.project_name),
        ("promoter_name", project.promoter_name),
        ("district", project.district),
    ):
        if value is None or not str(value).strip():
            issues.append(
                {
                    "issue_type": f"missing_{field}",
                    "severity": "warning",
                    "details": f"Telangana project is missing {field.replace('_', ' ')}.",
                }
            )
    return issues


def persist_project_quality_checks(
    db: Session, project: TelanganaProject
) -> List[TelanganaDataQualityCheck]:
    """Replace current checks for one project with the latest rule results."""
    db.query(TelanganaDataQualityCheck).filter_by(rera_id=project.rera_id).delete()
    checks = [
        TelanganaDataQualityCheck(rera_id=project.rera_id, **issue)
        for issue in project_quality_issues(project)
    ]
    db.add_all(checks)
    db.flush()
    project.data_quality_status = "Needs Review" if checks else "Valid"
    return checks
