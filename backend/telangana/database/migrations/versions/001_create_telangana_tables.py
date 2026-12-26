"""Create platform-isolated Telangana RERA tables.

Revision ID: ts001
Revises:
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from sqlalchemy import inspect

revision = "ts001"
down_revision = None
branch_labels = None
depends_on = None

json_type = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    existing_tables = set(inspect(op.get_bind()).get_table_names())
    base_tables = {
        "ts_projects",
        "ts_scrape_jobs",
        "ts_scrape_logs",
        "ts_captcha_events",
        "ts_data_quality_checks",
    }
    if "ts_projects" in existing_tables:
        missing_tables = base_tables - existing_tables
        if missing_tables:
            missing = ", ".join(sorted(missing_tables))
            raise RuntimeError(
                "Existing Telangana schema is incomplete; missing tables: "
                f"{missing}. Create or restore them before upgrading."
            )
        return

    op.create_table(
        "ts_projects",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("rera_id", sa.String(100), nullable=False, unique=True),
        sa.Column("project_name", sa.String(500)),
        sa.Column("promoter_name", sa.String(500)),
        sa.Column("registration_status", sa.String(120)),
        sa.Column("registration_date", sa.Date()),
        sa.Column("commencement_date", sa.Date()),
        sa.Column("proposed_completion_date", sa.Date()),
        sa.Column("district", sa.String(150)),
        sa.Column("mandal", sa.String(150)),
        sa.Column("village", sa.String(150)),
        sa.Column("address", sa.Text()),
        sa.Column("pincode", sa.String(20)),
        sa.Column("latitude", sa.Float()),
        sa.Column("longitude", sa.Float()),
        sa.Column("certificate_registration_id", sa.String(100)),
        sa.Column("certificate_commencement_date", sa.Date()),
        sa.Column("certificate_end_date", sa.Date()),
        sa.Column("certificate_date", sa.Date()),
        sa.Column("certificate_url", sa.Text()),
        sa.Column("source_url", sa.Text()),
        sa.Column("total_buildings", sa.Integer()),
        sa.Column("total_apartments", sa.Integer()),
        sa.Column("booked_apartments", sa.Integer()),
        sa.Column("total_saleable_area_sqft", sa.Float()),
        sa.Column("promoter_details", json_type),
        sa.Column("building_details", json_type),
        sa.Column("plot_details", json_type),
        sa.Column("bhk_saleable_area", json_type),
        sa.Column("past_experience", json_type),
        sa.Column("raw_data", json_type),
        sa.Column("data_quality_status", sa.String(50), nullable=False, server_default="Pending"),
        sa.Column("extraction_error", sa.Text()),
        sa.Column("scraped_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_ts_projects_project_name", "ts_projects", ["project_name"])
    op.create_index("ix_ts_projects_promoter_name", "ts_projects", ["promoter_name"])
    op.create_index("ix_ts_projects_registration_status", "ts_projects", ["registration_status"])
    op.create_index("ix_ts_projects_district", "ts_projects", ["district"])
    op.create_index("ix_ts_projects_proposed_completion_date", "ts_projects", ["proposed_completion_date"])
    op.create_index("ix_ts_projects_data_quality_status", "ts_projects", ["data_quality_status"])
    op.create_index("ix_ts_projects_scraped_at", "ts_projects", ["scraped_at"])
    op.create_index(
        "ix_ts_projects_district_status", "ts_projects", ["district", "registration_status"]
    )

    op.create_table(
        "ts_scrape_jobs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("job_id", sa.String(64), nullable=False, unique=True),
        sa.Column("district_filter", sa.String(150)),
        sa.Column("status", sa.String(50), nullable=False, server_default="Not Started"),
        sa.Column("workers_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("headless", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("current_page", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_pages", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("projects_discovered", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("projects_extracted", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("projects_failed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("projects_pending", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_message", sa.Text()),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_ts_scrape_jobs_status", "ts_scrape_jobs", ["status"])

    op.create_table(
        "ts_scrape_logs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "job_id",
            sa.String(64),
            sa.ForeignKey("ts_scrape_jobs.job_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("level", sa.String(20), nullable=False, server_default="INFO"),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_ts_scrape_logs_job_id", "ts_scrape_logs", ["job_id"])

    op.create_table(
        "ts_captcha_events",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "job_id",
            sa.String(64),
            sa.ForeignKey("ts_scrape_jobs.job_id", ondelete="CASCADE"),
        ),
        sa.Column("status", sa.String(50), nullable=False),
        sa.Column("error_message", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_ts_captcha_events_job_id", "ts_captcha_events", ["job_id"])
    op.create_index("ix_ts_captcha_events_status", "ts_captcha_events", ["status"])

    op.create_table(
        "ts_data_quality_checks",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "rera_id",
            sa.String(100),
            sa.ForeignKey("ts_projects.rera_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("issue_type", sa.String(100), nullable=False),
        sa.Column("severity", sa.String(20), nullable=False, server_default="warning"),
        sa.Column("details", sa.Text()),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_ts_data_quality_checks_rera_id", "ts_data_quality_checks", ["rera_id"])


def downgrade() -> None:
    op.drop_table("ts_data_quality_checks")
    op.drop_table("ts_captcha_events")
    op.drop_table("ts_scrape_logs")
    op.drop_table("ts_scrape_jobs")
    op.drop_table("ts_projects")
