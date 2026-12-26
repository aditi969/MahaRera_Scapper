import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from .conftest import create_telanganaproject_table
from telangana.models.models import (
    TelanganaCaptchaEvent,
    TelanganaProject,
    TelanganaScrapeJob,
    TelanganaScrapeJobProject,
    TelanganaScrapeLog,
)
from telangana.routes import telangana as telangana_routes
from telangana.scraper import runner


@pytest.fixture
def job_db():
    engine = create_engine("sqlite://")
    create_telanganaproject_table(engine)
    for table in (
        TelanganaScrapeJob.__table__,
        TelanganaScrapeJobProject.__table__,
        TelanganaScrapeLog.__table__,
        TelanganaCaptchaEvent.__table__,
    ):
        table.create(engine)
    db = Session(engine)
    try:
        yield db
    finally:
        db.close()
        engine.dispose()


def test_delete_job_history_keeps_saved_projects(job_db, monkeypatch) -> None:
    job_db.add_all(
        [
            TelanganaProject(rera_id="TS/001", project_name="River View"),
            TelanganaScrapeJob(job_id="job-1", status="Completed"),
        ]
    )
    job_db.flush()
    job_db.add_all(
        [
            TelanganaScrapeJobProject(job_id="job-1", rera_id="TS/001"),
            TelanganaScrapeLog(job_id="job-1", level="INFO", message="done"),
            TelanganaCaptchaEvent(job_id="job-1", status="success"),
        ]
    )
    job_db.commit()
    monkeypatch.setattr(
        telangana_routes.telangana_scrape_manager,
        "is_running",
        lambda job_id: False,
    )

    result = telangana_routes.delete_telangana_scrape_job("job-1", job_db)

    assert result == {"job_id": "job-1", "status": "deleted"}
    assert job_db.query(TelanganaScrapeJob).count() == 0
    assert job_db.query(TelanganaScrapeJobProject).count() == 0
    assert job_db.query(TelanganaScrapeLog).count() == 0
    assert job_db.query(TelanganaCaptchaEvent).count() == 0
    assert job_db.query(TelanganaProject).filter_by(rera_id="TS/001").count() == 1


def test_delete_active_job_is_rejected(job_db, monkeypatch) -> None:
    job_db.add(TelanganaScrapeJob(job_id="job-1", status="In Progress"))
    job_db.commit()
    monkeypatch.setattr(
        telangana_routes.telangana_scrape_manager,
        "is_running",
        lambda job_id: True,
    )

    with pytest.raises(HTTPException) as exc_info:
        telangana_routes.delete_telangana_scrape_job("job-1", job_db)

    assert exc_info.value.status_code == 409
    assert job_db.query(TelanganaScrapeJob).filter_by(job_id="job-1").count() == 1


def test_job_details_include_per_project_failure_reasons(job_db) -> None:
    job_db.add(TelanganaScrapeJob(job_id="job-1", status="Completed"))
    job_db.add(
        TelanganaScrapeLog(
            job_id="job-1",
            level="ERROR",
            message="Project River View: No registration ID was extracted.",
        )
    )
    job_db.commit()

    details = telangana_routes.get_telangana_scrape_job("job-1", job_db)

    assert details["logs"][0]["level"] == "ERROR"
    assert "No registration ID" in details["logs"][0]["message"]


def test_repeated_project_is_linked_to_job_only_once(job_db) -> None:
    job_db.add_all(
        [
            TelanganaProject(rera_id="TS/001", project_name="River View"),
            TelanganaScrapeJob(job_id="job-1", status="In Progress"),
        ]
    )
    job_db.flush()

    assert runner._add_job_project_if_missing(job_db, "job-1", "TS/001") is True
    job_db.commit()
    assert runner._add_job_project_if_missing(job_db, "job-1", "TS/001") is False
    job_db.commit()

    assert job_db.query(TelanganaScrapeJobProject).count() == 1


def test_backend_restart_marks_active_jobs_interrupted(job_db, monkeypatch) -> None:
    job_db.add(TelanganaScrapeJob(job_id="job-1", status="In Progress"))
    job_db.commit()
    monkeypatch.setattr(
        runner,
        "SessionLocal",
        sessionmaker(bind=job_db.get_bind(), expire_on_commit=False),
    )

    runner.TelanganaScrapeManager.recover_interrupted_jobs()
    job_db.expire_all()

    job = job_db.query(TelanganaScrapeJob).filter_by(job_id="job-1").one()
    assert job.status == "Interrupted"
    assert job.completed_at is not None
    assert "backend restarted" in job.error_message.lower()
