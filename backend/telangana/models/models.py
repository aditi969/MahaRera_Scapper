"""Telangana-specific persistence models; no MahaRERA tables are reused."""
from __future__ import annotations

from sqlalchemy import (
    Column,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship

from shared.database.session import Base
from telangana.schemas.workbook import (
    NOTEBOOK_COLUMN_ATTRIBUTES,
    NOTEBOOK_JSON_COLUMNS,
)

TELANGANA_JSON = JSON().with_variant(JSONB, "postgresql")


class TelanganaProject(Base):
    """Operational fields used by the Telangana scraper and application."""

    __tablename__ = "ts_project_metadata"

    id = Column(Integer, primary_key=True, autoincrement=True)
    rera_id = Column(String(100), nullable=False, unique=True)
    project_name = Column(String(500), nullable=True, index=True)
    project_type = Column(String(200), nullable=True, index=True)
    promoter_name = Column(String(500), nullable=True, index=True)
    registration_status = Column(String(120), nullable=True, index=True)
    registration_date = Column(Date, nullable=True)
    commencement_date = Column(Date, nullable=True)
    proposed_completion_date = Column(Date, nullable=True, index=True)

    district = Column(String(150), nullable=True, index=True)
    mandal = Column(String(150), nullable=True)
    village = Column(String(150), nullable=True)
    address = Column(Text, nullable=True)
    pincode = Column(String(20), nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)

    certificate_registration_id = Column(String(100), nullable=True)
    certificate_commencement_date = Column(Date, nullable=True)
    certificate_end_date = Column(Date, nullable=True)
    certificate_date = Column(Date, nullable=True)
    certificate_url = Column(Text, nullable=True)
    source_url = Column(Text, nullable=True)

    total_buildings = Column(Integer, nullable=True)
    total_apartments = Column(Integer, nullable=True)
    booked_apartments = Column(Integer, nullable=True)
    total_saleable_area_sqft = Column(Float, nullable=True)

    promoter_details = Column(TELANGANA_JSON, nullable=True)
    building_details = Column(TELANGANA_JSON, nullable=True)
    plot_details = Column(TELANGANA_JSON, nullable=True)
    bhk_saleable_area = Column(TELANGANA_JSON, nullable=True)
    past_experience = Column(TELANGANA_JSON, nullable=True)
    raw_data = Column(TELANGANA_JSON, nullable=True)
    data_quality_status = Column(String(50), nullable=False, default="Pending", index=True)
    extraction_error = Column(Text, nullable=True)
    scraped_at = Column(DateTime(timezone=True), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        Index("ix_ts_projects_district_status", "district", "registration_status"),
    )

    workbook_record = relationship(
        "TelanganaWorkbookRecord",
        back_populates="project",
        uselist=False,
        cascade="all, delete-orphan",
    )


class TelanganaWorkbookRecord(Base):
    """The canonical 62-column project table matching the supplied workbook."""

    __tablename__ = "ts_projects"

    workbook_rera_id = Column(
        "RERA_ID",
        String(100),
        ForeignKey("ts_project_metadata.rera_id", ondelete="CASCADE"),
        primary_key=True,
    )
    project = relationship("TelanganaProject", back_populates="workbook_record")


for workbook_column, attribute_name in NOTEBOOK_COLUMN_ATTRIBUTES.items():
    if workbook_column == "RERA_ID":
        continue
    setattr(
        TelanganaWorkbookRecord,
        attribute_name,
        Column(
            workbook_column,
            TELANGANA_JSON if workbook_column in NOTEBOOK_JSON_COLUMNS else Text,
            key=attribute_name,
            nullable=True,
        ),
    )


class TelanganaScrapeJob(Base):
    """Persisted lifecycle and progress for one Telangana scraping run."""

    __tablename__ = "ts_scrape_jobs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    job_id = Column(String(64), nullable=False, unique=True)
    district_filter = Column(String(150), nullable=True)
    status = Column(String(50), nullable=False, default="Not Started", index=True)
    workers_count = Column(Integer, nullable=False, default=1)
    headless = Column(Boolean, nullable=False, default=True, server_default="true")
    current_page = Column(Integer, nullable=False, default=0)
    total_pages = Column(Integer, nullable=False, default=0)
    projects_discovered = Column(Integer, nullable=False, default=0)
    projects_extracted = Column(Integer, nullable=False, default=0)
    projects_skipped = Column(Integer, nullable=False, default=0)
    projects_failed = Column(Integer, nullable=False, default=0)
    projects_pending = Column(Integer, nullable=False, default=0)
    error_message = Column(Text, nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    logs = relationship(
        "TelanganaScrapeLog", back_populates="job", cascade="all, delete-orphan"
    )
    captcha_events = relationship(
        "TelanganaCaptchaEvent", back_populates="job", cascade="all, delete-orphan"
    )


class TelanganaScrapeJobProject(Base):
    """Projects included in one job's downloadable result set."""

    __tablename__ = "ts_scrape_job_projects"

    job_id = Column(
        String(64),
        ForeignKey("ts_scrape_jobs.job_id", ondelete="CASCADE"),
        primary_key=True,
    )
    rera_id = Column(
        String(100),
        ForeignKey("ts_project_metadata.rera_id", ondelete="CASCADE"),
        primary_key=True,
    )


class TelanganaScrapeLog(Base):
    __tablename__ = "ts_scrape_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    job_id = Column(
        String(64),
        ForeignKey("ts_scrape_jobs.job_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    level = Column(String(20), nullable=False, default="INFO")
    message = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    job = relationship("TelanganaScrapeJob", back_populates="logs")


class TelanganaCaptchaEvent(Base):
    __tablename__ = "ts_captcha_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    job_id = Column(
        String(64),
        ForeignKey("ts_scrape_jobs.job_id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    status = Column(String(50), nullable=False, index=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    job = relationship("TelanganaScrapeJob", back_populates="captcha_events")


class TelanganaDataQualityCheck(Base):
    __tablename__ = "ts_data_quality_checks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    rera_id = Column(
        String(100),
        ForeignKey("ts_project_metadata.rera_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    issue_type = Column(String(100), nullable=False)
    severity = Column(String(20), nullable=False, default="warning")
    details = Column(Text, nullable=True)
    checked_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())


TelanganaProjectMetadata = TelanganaProject
