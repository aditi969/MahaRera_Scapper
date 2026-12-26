"""Telangana-only APIs mounted at /api/telangana."""
from __future__ import annotations

import csv
import io
import uuid
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional

import requests
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from pydantic import BaseModel, Field
from sqlalchemy import func, or_
from sqlalchemy.orm import Query as SQLQuery
from sqlalchemy.orm import Session

from shared.database.session import get_db
from telangana.models.models import (
    TelanganaCaptchaEvent,
    TelanganaDataQualityCheck,
    TelanganaProject,
    TelanganaScrapeJob,
    TelanganaScrapeJobProject,
    TelanganaScrapeLog,
)
from telangana.scraper.extractor import (
    TELANGANA_DISTRICTS,
    TELANGANA_PROJECT_TYPES,
    TELANGANA_SEARCH_URL,
    normalize_telanganadistrict,
)
from telangana.scraper.runner import telangana_scrape_manager
from telangana.services.projects import persist_project_quality_checks
from telangana.services.notebook_export import (
    NOTEBOOK_EXPORT_COLUMNS,
    project_export_values,
)

router = APIRouter(prefix="/telangana", tags=["Telangana RERA"])
PROJECT_EXPORT_COLUMNS = list(NOTEBOOK_EXPORT_COLUMNS)
_EXCEL_CELL_CHAR_LIMIT = 32767
_EXCEL_OVERFLOW_CHUNK_SIZE = 30000
SORT_COLUMNS = {
    "project_name": TelanganaProject.project_name,
    "promoter_name": TelanganaProject.promoter_name,
    "rera_id": TelanganaProject.rera_id,
    "district": TelanganaProject.district,
    "registration_date": TelanganaProject.registration_date,
    "proposed_completion_date": TelanganaProject.proposed_completion_date,
    "scraped_at": TelanganaProject.scraped_at,
}


def _xlsx_payload(rows: List[List[Any]]) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Telangana Projects"
    sheet.append(PROJECT_EXPORT_COLUMNS)
    overflow_sheet = None
    rera_id_index = PROJECT_EXPORT_COLUMNS.index("RERA_ID")

    for row in rows:
        safe_row = list(row)
        rera_id = row[rera_id_index] or ""
        for index, value in enumerate(row):
            if not isinstance(value, str) or len(value) <= _EXCEL_CELL_CHAR_LIMIT:
                continue
            column = PROJECT_EXPORT_COLUMNS[index]
            if overflow_sheet is None:
                overflow_sheet = workbook.create_sheet("Long Values")
                overflow_sheet.append(["RERA_ID", "Column", "Part", "Value"])
            for part, start in enumerate(
                range(0, len(value), _EXCEL_OVERFLOW_CHUNK_SIZE), start=1
            ):
                overflow_sheet.append(
                    [
                        rera_id,
                        column,
                        part,
                        value[start : start + _EXCEL_OVERFLOW_CHUNK_SIZE],
                    ]
                )
            safe_row[index] = (
                f"Full value in Long Values sheet ({rera_id} / {column})"
            )
        sheet.append(safe_row)

    payload = io.BytesIO()
    workbook.save(payload)
    return payload.getvalue()


class StartTelanganaScrapeRequest(BaseModel):
    district: Optional[str] = None
    project_name: Optional[str] = Field(default=None, max_length=100)
    skip_duplicates: bool = True
    smart_check: bool = True
    promoter_name: Optional[str] = Field(default=None, max_length=50)
    registration_number: Optional[str] = Field(default=None, max_length=15)
    taluka: Optional[str] = Field(default=None, max_length=100)
    village: Optional[str] = Field(default=None, max_length=100)
    completion_date_from: Optional[date] = None
    completion_date_to: Optional[date] = None
    project_type: Optional[str] = None
    plot_bearing: Optional[str] = Field(default=None, max_length=100)
    workers: int = Field(default=1, ge=1, le=4)
    headless: bool = True


class TelanganaCaptchaAnswerRequest(BaseModel):
    answer: str = Field(min_length=1, max_length=6, pattern=r"^[A-Za-z0-9]+$")


def _apply_project_filters(
    query: SQLQuery,
    *,
    q: Optional[str] = None,
    project_name: Optional[str] = None,
    promoter_name: Optional[str] = None,
    rera_id: Optional[str] = None,
    district: Optional[str] = None,
    status: Optional[str] = None,
) -> SQLQuery:
    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(
            or_(
                TelanganaProject.project_name.ilike(term),
                TelanganaProject.promoter_name.ilike(term),
                TelanganaProject.rera_id.ilike(term),
            )
        )
    if project_name and project_name.strip():
        query = query.filter(TelanganaProject.project_name.ilike(f"%{project_name.strip()}%"))
    if promoter_name and promoter_name.strip():
        query = query.filter(TelanganaProject.promoter_name.ilike(f"%{promoter_name.strip()}%"))
    if rera_id and rera_id.strip():
        query = query.filter(TelanganaProject.rera_id.ilike(f"%{rera_id.strip()}%"))
    if district and district.strip():
        query = query.filter(TelanganaProject.district.ilike(district.strip()))
    if status and status.strip():
        query = query.filter(TelanganaProject.registration_status.ilike(status.strip()))
    return query


def _project_summary(project: TelanganaProject) -> Dict[str, Any]:
    return {
        "rera_id": project.rera_id,
        "project_name": project.project_name,
        "project_type": project.project_type,
        "promoter_name": project.promoter_name,
        "district": project.district,
        "mandal": project.mandal,
        "village": project.village,
        "registration_status": project.registration_status,
        "registration_date": project.registration_date,
        "proposed_completion_date": project.proposed_completion_date,
        "total_buildings": project.total_buildings,
        "total_apartments": project.total_apartments,
        "booked_apartments": project.booked_apartments,
        "total_saleable_area_sqft": project.total_saleable_area_sqft,
        "data_quality_status": project.data_quality_status,
        "scraped_at": project.scraped_at,
    }


def _project_detail(project: TelanganaProject) -> Dict[str, Any]:
    data = _project_summary(project)
    data.update(
        {
            "commencement_date": project.commencement_date,
            "address": project.address,
            "pincode": project.pincode,
            "latitude": project.latitude,
            "longitude": project.longitude,
            "certificate_registration_id": project.certificate_registration_id,
            "certificate_commencement_date": project.certificate_commencement_date,
            "certificate_end_date": project.certificate_end_date,
            "certificate_date": project.certificate_date,
            "certificate_url": project.certificate_url,
            "source_url": project.source_url,
            "promoter_details": project.promoter_details,
            "building_details": project.building_details,
            "plot_details": project.plot_details,
            "bhk_saleable_area": project.bhk_saleable_area,
            "past_experience": project.past_experience,
            "raw_data": project.raw_data,
            "extraction_error": project.extraction_error,
            "created_at": project.created_at,
            "updated_at": project.updated_at,
        }
    )
    return data


@router.get("/overview")
def get_telangana_overview(db: Session = Depends(get_db)) -> Dict[str, Any]:
    total_projects = db.query(func.count(TelanganaProject.id)).scalar() or 0
    scraped_projects = (
        db.query(func.count(TelanganaProject.id))
        .filter(TelanganaProject.scraped_at.isnot(None))
        .scalar()
        or 0
    )
    by_district = (
        db.query(TelanganaProject.district, func.count(TelanganaProject.id))
        .group_by(TelanganaProject.district)
        .order_by(func.count(TelanganaProject.id).desc())
        .all()
    )
    by_status = (
        db.query(TelanganaProject.registration_status, func.count(TelanganaProject.id))
        .group_by(TelanganaProject.registration_status)
        .order_by(func.count(TelanganaProject.id).desc())
        .all()
    )
    jobs = db.query(TelanganaScrapeJob)
    latest_jobs = jobs.order_by(TelanganaScrapeJob.created_at.desc()).limit(5).all()
    in_progress = jobs.filter(TelanganaScrapeJob.status == "In Progress").count()
    failed_projects = (
        db.query(func.coalesce(func.sum(TelanganaScrapeJob.projects_failed), 0)).scalar() or 0
    )
    pending_projects = (
        db.query(func.coalesce(func.sum(TelanganaScrapeJob.projects_pending), 0)).scalar() or 0
    )
    latest_logs = (
        db.query(TelanganaScrapeLog)
        .order_by(TelanganaScrapeLog.created_at.desc())
        .limit(10)
        .all()
    )
    years = (
        db.query(
            func.extract("year", TelanganaProject.registration_date).label("year"),
            func.count(TelanganaProject.id),
        )
        .filter(TelanganaProject.registration_date.isnot(None))
        .group_by("year")
        .order_by("year")
        .all()
    )
    return {
        "total_projects": total_projects,
        "successfully_scraped_projects": scraped_projects,
        "projects_in_progress": in_progress,
        "failed_projects": int(failed_projects),
        "pending_projects": int(pending_projects),
        "by_district": [
            {"district": district or "Unknown", "count": count}
            for district, count in by_district
        ],
        "by_status": [
            {"status": status or "Unknown", "count": count}
            for status, count in by_status
        ],
        "registration_trends": [
            {"year": int(year), "count": count} for year, count in years if year is not None
        ],
        "latest_jobs": [
            {
                "job_id": job.job_id,
                "district_filter": job.district_filter,
                "status": job.status,
                "projects_discovered": job.projects_discovered,
                "projects_extracted": job.projects_extracted,
                "projects_failed": job.projects_failed,
                "projects_pending": job.projects_pending,
                "started_at": job.started_at,
                "completed_at": job.completed_at,
            }
            for job in latest_jobs
        ],
        "latest_activity": [
            {
                "job_id": log.job_id,
                "level": log.level,
                "message": log.message,
                "created_at": log.created_at,
            }
            for log in latest_logs
        ],
    }


@router.get("/projects")
def list_telangana_projects(
    q: Optional[str] = None,
    project_name: Optional[str] = None,
    promoter_name: Optional[str] = None,
    rera_id: Optional[str] = None,
    district: Optional[str] = None,
    status: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    sort_by: str = "scraped_at",
    sort_dir: str = Query("desc", pattern="^(asc|desc)$"),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    if sort_by not in SORT_COLUMNS:
        raise HTTPException(
            status_code=422,
            detail=f"Unsupported sort field '{sort_by}'.",
        )
    query = _apply_project_filters(
        db.query(TelanganaProject),
        q=q,
        project_name=project_name,
        promoter_name=promoter_name,
        rera_id=rera_id,
        district=district,
        status=status,
    )
    total = query.count()
    sort_column = SORT_COLUMNS[sort_by]
    sort_expression = sort_column.desc() if sort_dir == "desc" else sort_column.asc()
    items = (
        query.order_by(sort_expression, TelanganaProject.rera_id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size,
        "columns": [
            "rera_id",
            "project_name",
            "promoter_name",
            "district",
            "mandal",
            "village",
            "registration_status",
            "registration_date",
            "proposed_completion_date",
            "total_buildings",
            "total_apartments",
            "booked_apartments",
            "total_saleable_area_sqft",
            "data_quality_status",
        ],
        "items": [_project_summary(project) for project in items],
    }


@router.get("/projects/export")
def export_telangana_projects(
    format: str = Query("csv", pattern="^(csv|xlsx)$"),
    q: Optional[str] = None,
    district: Optional[str] = None,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
):
    rows = _apply_project_filters(
        db.query(TelanganaProject),
        q=q,
        district=district,
        status=status,
    ).order_by(TelanganaProject.rera_id.asc()).all()
    values = [project_export_values(project) for project in rows]
    filename = f"telangana_rera_projects.{ 'xlsx' if format == 'xlsx' else 'csv' }"
    if format == "xlsx":
        return StreamingResponse(
            iter([_xlsx_payload(values)]),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    payload = io.StringIO()
    writer = csv.writer(payload)
    writer.writerow(PROJECT_EXPORT_COLUMNS)
    writer.writerows(values)
    return StreamingResponse(
        iter([payload.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/scraper/jobs/{job_id}/export")
def export_telangana_job_projects(
    job_id: str,
    format: str = Query("csv", pattern="^(csv|xlsx)$"),
    db: Session = Depends(get_db),
):
    job = db.query(TelanganaScrapeJob).filter_by(job_id=job_id).first()
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
    rows = (
        db.query(TelanganaProject)
        .join(
            TelanganaScrapeJobProject,
            TelanganaScrapeJobProject.rera_id == TelanganaProject.rera_id,
        )
        .filter(TelanganaScrapeJobProject.job_id == job_id)
        .order_by(TelanganaProject.rera_id.asc())
        .all()
    )
    values = [project_export_values(project) for project in rows]
    extension = "xlsx" if format == "xlsx" else "csv"
    filename = f"telangana_rera_job_{job_id}.{extension}"
    if format == "xlsx":
        return StreamingResponse(
            iter([_xlsx_payload(values)]),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    payload = io.StringIO()
    writer = csv.writer(payload)
    writer.writerow(PROJECT_EXPORT_COLUMNS)
    writer.writerows(values)
    return StreamingResponse(
        iter([payload.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/projects/{rera_id}")
def get_telangana_project_detail(
    rera_id: str, db: Session = Depends(get_db)
) -> Dict[str, Any]:
    project = db.query(TelanganaProject).filter_by(rera_id=rera_id).first()
    if project is None:
        raise HTTPException(status_code=404, detail=f"Telangana project '{rera_id}' not found.")
    return _project_detail(project)


@router.get("/analytics")
def get_telangana_analytics(db: Session = Depends(get_db)) -> Dict[str, Any]:
    overview = get_telangana_overview(db)
    promoters = (
        db.query(TelanganaProject.promoter_name, func.count(TelanganaProject.id).label("count"))
        .filter(TelanganaProject.promoter_name.isnot(None))
        .group_by(TelanganaProject.promoter_name)
        .order_by(func.count(TelanganaProject.id).desc())
        .limit(10)
        .all()
    )
    overview["top_promoters"] = [
        {"promoter_name": name, "projects": count} for name, count in promoters
    ]
    overview["building_statistics"] = {
        "projects_with_buildings": db.query(func.count(TelanganaProject.id))
        .filter(TelanganaProject.total_buildings.isnot(None))
        .scalar()
        or 0,
        "total_buildings": db.query(
            func.coalesce(func.sum(TelanganaProject.total_buildings), 0)
        ).scalar()
        or 0,
        "total_apartments": db.query(
            func.coalesce(func.sum(TelanganaProject.total_apartments), 0)
        ).scalar()
        or 0,
        "booked_apartments": db.query(
            func.coalesce(func.sum(TelanganaProject.booked_apartments), 0)
        ).scalar()
        or 0,
    }
    return overview


@router.get("/map")
def get_telangana_map_projects(
    district: Optional[str] = None,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    query = _apply_project_filters(
        db.query(TelanganaProject).filter(
            TelanganaProject.latitude.isnot(None),
            TelanganaProject.longitude.isnot(None),
        ),
        district=district,
        status=status,
    )
    total = query.count()
    items = query.order_by(TelanganaProject.rera_id.asc()).limit(2000).all()
    return {
        "total_projects_with_coordinates": total,
        "plotted_projects": len(items),
        "projects": [
            {
                "rera_id": project.rera_id,
                "project_name": project.project_name,
                "district": project.district,
                "registration_status": project.registration_status,
                "latitude": project.latitude,
                "longitude": project.longitude,
            }
            for project in items
        ],
    }


@router.post("/scraper/start")
def start_telangana_scrape(
    req: StartTelanganaScrapeRequest,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    if telangana_scrape_manager.has_active_job():
        raise HTTPException(status_code=409, detail="A Telangana scrape job is already running.")
    district = normalize_telanganadistrict(req.district)
    if req.district and req.district.strip() and district is None:
        raise HTTPException(
            status_code=422,
            detail=f"Unknown Telangana district '{req.district.strip()}'. Choose a district from the portal list.",
        )
    if req.project_type and req.project_type not in TELANGANA_PROJECT_TYPES:
        raise HTTPException(status_code=422, detail="Unknown Telangana project type.")
    if (
        req.completion_date_from
        and req.completion_date_to
        and req.completion_date_from > req.completion_date_to
    ):
        raise HTTPException(
            status_code=422,
            detail="Completion start date must be on or before completion end date.",
        )
    filters = req.model_dump(exclude={"workers", "headless"}, exclude_none=True)
    filters["district"] = district
    job = TelanganaScrapeJob(
        job_id=str(uuid.uuid4()),
        district_filter=district,
        status="Queued",
        workers_count=req.workers,
        headless=req.headless,
    )
    db.add(job)
    db.commit()
    try:
        telangana_scrape_manager.start(job.job_id, filters, req.workers, req.headless)
    except RuntimeError as exc:
        job.status = "Failed"
        job.completed_at = datetime.now(timezone.utc)
        job.error_message = str(exc)
        db.commit()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as exc:
        job.status = "Failed"
        job.completed_at = datetime.now(timezone.utc)
        job.error_message = f"{type(exc).__name__}: {exc}"
        db.commit()
        raise HTTPException(status_code=500, detail="Could not start the Telangana scraper.") from exc
    return _job_response(job)


@router.get("/scraper/options")
def get_telangana_scraper_options() -> Dict[str, List[str]]:
    return {
        "districts": list(TELANGANA_DISTRICTS),
        "project_types": list(TELANGANA_PROJECT_TYPES),
    }


@router.post("/scraper/stop/{job_id}")
def stop_telangana_scrape(job_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    job = db.query(TelanganaScrapeJob).filter_by(job_id=job_id).first()
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
    if job.status != "In Progress":
        raise HTTPException(
            status_code=409,
            detail=f"Job '{job_id}' is {job.status} and cannot be stopped.",
        )
    telangana_scrape_manager.stop(job_id)
    job.status = "Stopped"
    job.completed_at = datetime.now(timezone.utc)
    db.add(TelanganaScrapeLog(job_id=job_id, level="WARNING", message="Stop requested by user."))
    db.commit()
    return {"job_id": job_id, "status": job.status}


@router.get("/scraper/captcha/{job_id}")
def get_telangana_job_captcha(
    job_id: str, db: Session = Depends(get_db)
) -> Dict[str, Any]:
    try:
        return telangana_scrape_manager.challenge(job_id)
    except KeyError:
        job = db.query(TelanganaScrapeJob).filter_by(job_id=job_id).first()
        if job is None:
            raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
        return {"status": job.status.lower().replace(" ", "_"), "version": 0, "image": None}


@router.post("/scraper/captcha/{job_id}")
def submit_telangana_job_captcha(
    job_id: str,
    req: TelanganaCaptchaAnswerRequest,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    if db.query(TelanganaScrapeJob.id).filter_by(job_id=job_id).first() is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
    try:
        telangana_scrape_manager.submit_answer(job_id, req.answer.strip())
    except KeyError as exc:
        raise HTTPException(status_code=409, detail="This job has no active CAPTCHA session.") from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"job_id": job_id, "status": "submitting_captcha"}


@router.post("/scraper/captcha/{job_id}/refresh")
def refresh_telangana_job_captcha(
    job_id: str, db: Session = Depends(get_db)
) -> Dict[str, Any]:
    if db.query(TelanganaScrapeJob.id).filter_by(job_id=job_id).first() is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
    try:
        telangana_scrape_manager.refresh_challenge(job_id)
    except KeyError as exc:
        raise HTTPException(status_code=409, detail="This job has no active CAPTCHA session.") from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"job_id": job_id, "status": "refreshing_captcha"}


def _job_response(job: TelanganaScrapeJob) -> Dict[str, Any]:
    return {
        "job_id": job.job_id,
        "district_filter": job.district_filter,
        "status": job.status,
        "workers_count": job.workers_count,
        "headless": job.headless,
        "current_page": job.current_page,
        "total_pages": job.total_pages,
        "projects_discovered": job.projects_discovered,
        "projects_extracted": job.projects_extracted,
        "projects_skipped": job.projects_skipped,
        "projects_failed": job.projects_failed,
        "projects_pending": job.projects_pending,
        "error_message": job.error_message,
        "started_at": job.started_at,
        "completed_at": job.completed_at,
        "created_at": job.created_at,
    }


@router.get("/scraper/status")
def list_telangana_scrape_jobs(db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    jobs = (
        db.query(TelanganaScrapeJob)
        .order_by(TelanganaScrapeJob.created_at.desc())
        .limit(50)
        .all()
    )
    return [_job_response(job) for job in jobs]


@router.get("/scraper/status/{job_id}")
def get_telangana_scrape_job(
    job_id: str, db: Session = Depends(get_db)
) -> Dict[str, Any]:
    job = db.query(TelanganaScrapeJob).filter_by(job_id=job_id).first()
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
    data = _job_response(job)
    data["logs"] = [
        {"level": log.level, "message": log.message, "created_at": log.created_at}
        for log in sorted(job.logs, key=lambda row: row.created_at)
    ]
    return data


@router.delete("/scraper/jobs/{job_id}")
def delete_telangana_scrape_job(
    job_id: str, db: Session = Depends(get_db)
) -> Dict[str, str]:
    job = db.query(TelanganaScrapeJob).filter_by(job_id=job_id).first()
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
    if telangana_scrape_manager.is_running(job_id):
        raise HTTPException(
            status_code=409,
            detail="Stop the active scrape before deleting its history.",
        )

    db.query(TelanganaScrapeLog).filter_by(job_id=job_id).delete(
        synchronize_session=False
    )
    db.query(TelanganaCaptchaEvent).filter_by(job_id=job_id).delete(
        synchronize_session=False
    )
    db.query(TelanganaScrapeJobProject).filter_by(job_id=job_id).delete(
        synchronize_session=False
    )
    db.delete(job)
    db.commit()
    return {"job_id": job_id, "status": "deleted"}


@router.get("/captcha")
def get_telangana_captcha_health(db: Session = Depends(get_db)) -> Dict[str, Any]:
    events = (
        db.query(TelanganaCaptchaEvent)
        .order_by(TelanganaCaptchaEvent.created_at.desc())
        .limit(100)
        .all()
    )
    totals = dict(
        db.query(TelanganaCaptchaEvent.status, func.count(TelanganaCaptchaEvent.id))
        .group_by(TelanganaCaptchaEvent.status)
        .all()
    )
    event_counts = {
        status: totals.get(status, 0)
        for status in ("success", "failed", "retry", "manual_required")
    }
    website_event = next(
        (
            event
            for event in events
            if event.status in {"website_accessible", "website_unavailable"}
        ),
        None,
    )
    return {
        "success_count": event_counts["success"],
        "failure_count": event_counts["failed"],
        "retry_count": event_counts["retry"],
        "manual_required_count": event_counts["manual_required"],
        "website_accessibility_status": (
            "Accessible"
            if website_event and website_event.status == "website_accessible"
            else "Unavailable"
            if website_event
            else "Not checked"
        ),
        "last_website_check_at": website_event.created_at if website_event else None,
        "recent_events": [
            {
                "id": event.id,
                "job_id": event.job_id,
                "status": event.status,
                "error_message": event.error_message,
                "created_at": event.created_at,
            }
            for event in events[:20]
        ],
    }


@router.post("/captcha/website-check")
def check_telangana_website(db: Session = Depends(get_db)) -> Dict[str, Any]:
    try:
        response = requests.get(TELANGANA_SEARCH_URL, timeout=10)
        status = "website_accessible" if response.status_code < 500 else "website_unavailable"
        error_message = None if response.status_code < 500 else f"HTTP {response.status_code}"
    except requests.RequestException as exc:
        status = "website_unavailable"
        error_message = f"{type(exc).__name__}: {exc}"
    db.add(TelanganaCaptchaEvent(status=status, error_message=error_message))
    db.commit()
    return {
        "website_accessibility_status": (
            "Accessible" if status == "website_accessible" else "Unavailable"
        ),
        "error_message": error_message,
        "checked_at": datetime.now(timezone.utc),
    }


@router.get("/data-quality")
def get_telangana_data_quality(db: Session = Depends(get_db)) -> Dict[str, Any]:
    total = db.query(func.count(TelanganaProject.id)).scalar() or 0
    missing_name = (
        db.query(func.count(TelanganaProject.id))
        .filter(
            or_(
                TelanganaProject.project_name.is_(None),
                func.trim(TelanganaProject.project_name) == "",
            )
        )
        .scalar()
        or 0
    )
    missing_promoter = (
        db.query(func.count(TelanganaProject.id))
        .filter(
            or_(
                TelanganaProject.promoter_name.is_(None),
                func.trim(TelanganaProject.promoter_name) == "",
            )
        )
        .scalar()
        or 0
    )
    issues = (
        db.query(TelanganaDataQualityCheck)
        .order_by(TelanganaDataQualityCheck.checked_at.desc())
        .limit(100)
        .all()
    )
    issue_counts = dict(
        db.query(
            TelanganaDataQualityCheck.issue_type,
            func.count(TelanganaDataQualityCheck.id),
        )
        .group_by(TelanganaDataQualityCheck.issue_type)
        .all()
    )
    return {
        "total_projects": total,
        "missing_project_name": missing_name,
        "missing_promoter_name": missing_promoter,
        "duplicate_registration_ids": issue_counts.get("duplicate_registration_id", 0),
        "invalid_registration_numbers": issue_counts.get("invalid_registration_number", 0),
        "recent_checks": [
            {
                "rera_id": issue.rera_id,
                "issue_type": issue.issue_type,
                "severity": issue.severity,
                "details": issue.details,
                "checked_at": issue.checked_at,
            }
            for issue in issues
        ],
    }


@router.post("/data-quality/run")
def run_telangana_data_quality(db: Session = Depends(get_db)) -> Dict[str, Any]:
    projects = db.query(TelanganaProject).all()
    checked = 0
    invalid = 0
    for project in projects:
        checks = persist_project_quality_checks(db, project)
        checked += 1
        invalid += len(checks)
    db.commit()
    return {"projects_checked": checked, "issues_found": invalid}
