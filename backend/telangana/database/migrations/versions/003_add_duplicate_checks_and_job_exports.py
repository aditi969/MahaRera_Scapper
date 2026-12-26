"""Support Telangana duplicate checks and job-specific exports.

Revision ID: ts003
Revises: ts002
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "ts003"
down_revision = "ts002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    project_columns = {
        column["name"] for column in inspector.get_columns("ts_projects")
    }
    if "project_type" not in project_columns:
        op.add_column("ts_projects", sa.Column("project_type", sa.String(200)))
    project_indexes = {
        index["name"] for index in inspect(op.get_bind()).get_indexes("ts_projects")
    }
    if "ix_ts_projects_project_type" not in project_indexes:
        op.create_index("ix_ts_projects_project_type", "ts_projects", ["project_type"])

    job_columns = {
        column["name"] for column in inspector.get_columns("ts_scrape_jobs")
    }
    if "projects_skipped" not in job_columns:
        op.add_column(
            "ts_scrape_jobs",
            sa.Column("projects_skipped", sa.Integer(), nullable=False, server_default="0"),
        )
    if not inspector.has_table("ts_scrape_job_projects"):
        op.create_table(
            "ts_scrape_job_projects",
            sa.Column(
                "job_id",
                sa.String(64),
                sa.ForeignKey("ts_scrape_jobs.job_id", ondelete="CASCADE"),
                primary_key=True,
            ),
            sa.Column(
                "rera_id",
                sa.String(100),
                sa.ForeignKey("ts_projects.rera_id", ondelete="CASCADE"),
                primary_key=True,
            ),
        )


def downgrade() -> None:
    op.drop_table("ts_scrape_job_projects")
    op.drop_column("ts_scrape_jobs", "projects_skipped")
    op.drop_index("ix_ts_projects_project_type", table_name="ts_projects")
    op.drop_column("ts_projects", "project_type")
