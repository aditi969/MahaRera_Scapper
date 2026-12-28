"""Analytics API routes."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.models import ScrapeJob, ScrapeLog
from app.services.project_service import ProjectService

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/overview")
def get_overview(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Overview KPI metrics calculated strictly from stored database records."""
    service = ProjectService(db)
    return service.get_overview()


@router.get("/districts")
def get_districts(db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    """District-wise project distribution."""
    service = ProjectService(db)
    return service.get_districts()


@router.get("/status")
def get_status_breakdown(db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    """Project status distribution."""
    service = ProjectService(db)
    return service.get_status_breakdown()


@router.get("/project-types")
def get_project_types(db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    """Project type distribution (Residential, Commercial, Plotted, Mixed, etc.)."""
    service = ProjectService(db)
    return service.get_project_types()


@router.get("/registration-trend")
def get_registration_trend(
    district: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    granularity: str = Query(default="month", pattern="^(month|year)$"),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    """Monthly or yearly project registration trend, optionally filtered by district or status."""
    service = ProjectService(db)
    return service.get_registration_trend(
        district=district,
        status=status,
        granularity=granularity,
    )


@router.get("/completion-trend")
def get_completion_trend(db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    """Yearly project completion trend."""
    service = ProjectService(db)
    return service.get_completion_trend()


@router.get("/district-scrape-time")
def get_district_scrape_time(db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    """Aggregate scraping duration, job count, and extracted projects per district from scrape_jobs."""
    jobs = (
        db.query(ScrapeJob)
        .filter(ScrapeJob.started_at.isnot(None), ScrapeJob.completed_at.isnot(None))
        .all()
    )
    by_dist: Dict[str, Dict[str, Any]] = {}
    for job in jobs:
        dist = (job.district_name or "Unknown").strip()
        if dist.startswith("Query:") or dist.startswith("Pin:") or dist == "All Districts":
            continue
        sec = max(0.0, (job.completed_at - job.started_at).total_seconds())
        entry = by_dist.setdefault(
            dist,
            {
                "district": dist,
                "total_seconds": 0.0,
                "jobs_count": 0,
                "projects_extracted": 0,
            },
        )
        entry["total_seconds"] += sec
        entry["jobs_count"] += 1
        entry["projects_extracted"] += int(job.projects_extracted or 0)

    results = []
    for entry in by_dist.values():
        total_sec = round(entry["total_seconds"], 1)
        extracted = entry["projects_extracted"]
        results.append(
            {
                "district": entry["district"],
                "total_seconds": total_sec,
                "total_minutes": round(total_sec / 60.0, 2),
                "jobs_count": entry["jobs_count"],
                "projects_extracted": extracted,
                "avg_seconds_per_project": round(total_sec / extracted, 1) if extracted > 0 else None,
            }
        )
    results.sort(key=lambda r: r["total_seconds"], reverse=True)
    return results


@router.get("/district-scrape-progress")
def get_district_scrape_progress(db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    """Report unique completed pages, latest portal page totals, and stored projects by district."""
    jobs = db.query(ScrapeJob).all()
    by_dist: Dict[str, Dict[str, Any]] = {}
    job_districts: Dict[str, str] = {}

    def district_key(value: Optional[str]) -> str:
        return " ".join((value or "").split()).casefold()

    def as_nonnegative_int(value: Any) -> Optional[int]:
        if isinstance(value, bool):
            return None
        try:
            parsed = int(value)
        except (TypeError, ValueError):
            return None
        return parsed if parsed >= 0 else None

    def detected_page_total(message: str) -> Optional[int]:
        patterns = (
            r"\((\d+)\s+pages?\)",
            r"auto-detected total pages:\s*(\d+)",
            r"page selector:\s*(\d+)\s+pages?",
            r"at least\s+(\d+)\s+pages?",
        )
        for pattern in patterns:
            match = re.search(pattern, message, re.IGNORECASE)
            if match:
                return as_nonnegative_int(match.group(1))
        return None

    def completed_page_number(message: str) -> Optional[int]:
        patterns = (
            r"page\s+(\d+)\s+completed successfully",
            r"completed processing page\s+(\d+)",
            r"page\s+(\d+)\s+complete:\s+all projects are already up-to-date",
        )
        for pattern in patterns:
            match = re.search(pattern, message, re.IGNORECASE)
            if match:
                return as_nonnegative_int(match.group(1))
        return None

    for job in jobs:
        district = (job.district_name or "Unknown").strip()
        normalized_district = district_key(district)
        if (
            normalized_district == "all districts"
            or normalized_district.startswith("query:")
            or normalized_district.startswith("pin:")
        ):
            continue

        job_districts[job.job_id] = normalized_district
        summary = job.summary_json if isinstance(job.summary_json, dict) else {}
        successful_pages = summary.get("successful_pages")
        entry = by_dist.setdefault(
            normalized_district,
            {
                "district": district,
                "completed_page_numbers": set(),
                "total_pages": None,
                "latest_detection_at": None,
            },
        )

        if isinstance(successful_pages, list):
            entry["completed_page_numbers"].update(
                page
                for page in successful_pages
                if isinstance(page, int) and not isinstance(page, bool) and page >= 1
            )

        detected_total_pages = as_nonnegative_int(summary.get("detected_total_pages"))
        detected_at = job.created_at or job.started_at
        if detected_total_pages and detected_at:
            latest_detection_at = entry["latest_detection_at"]
            if latest_detection_at is None or detected_at > latest_detection_at:
                entry["total_pages"] = detected_total_pages
                entry["latest_detection_at"] = detected_at

    if job_districts:
        page_logs = (
            db.query(ScrapeLog.job_id, ScrapeLog.message, ScrapeLog.created_at)
            .filter(ScrapeLog.job_id.in_(job_districts))
            .filter(
                or_(
                    ScrapeLog.message.ilike("%detected pagination%"),
                    ScrapeLog.message.ilike("%auto-detected total pages%"),
                    ScrapeLog.message.ilike("%completed successfully%"),
                    ScrapeLog.message.ilike("%completed processing page%"),
                    ScrapeLog.message.ilike("%page complete:%"),
                )
            )
            .all()
        )
        for log in page_logs:
            normalized_district = job_districts.get(log.job_id)
            if normalized_district is None:
                continue
            entry = by_dist[normalized_district]

            page_total = detected_page_total(log.message or "")
            if page_total and log.created_at:
                latest_detection_at = entry["latest_detection_at"]
                if latest_detection_at is None or log.created_at > latest_detection_at:
                    entry["total_pages"] = page_total
                    entry["latest_detection_at"] = log.created_at

            completed_page = completed_page_number(log.message or "")
            if completed_page:
                entry["completed_page_numbers"].add(completed_page)

    project_counts: Dict[str, int] = {}
    for row in ProjectService(db).get_districts():
        district = row.get("district")
        if not district:
            continue
        key = district_key(district)
        project_counts[key] = int(row["count"])
        entry = by_dist.setdefault(
            key,
            {
                "district": district,
                "completed_page_numbers": set(),
                "total_pages": None,
                "latest_detection_at": None,
            },
        )
        entry["district"] = district

    results = [
        {
            "district": entry["district"],
            "completed_pages": len(entry["completed_page_numbers"]),
            "total_pages": entry["total_pages"],
            "projects_scraped": project_counts.get(normalized_district, 0),
        }
        for normalized_district, entry in by_dist.items()
    ]
    results.sort(key=lambda row: row["district"].casefold())
    return results

