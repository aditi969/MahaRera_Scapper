
"""Synchronize data quality checks schema.

Revision ID: 004_sync_data_quality_schema
Revises: 003_sync_scrape_jobs_schema
"""

from alembic import op
import sqlalchemy as sa


revision = "004_sync_data_quality_schema"
down_revision = "003_sync_scrape_jobs_schema"
branch_labels = None
depends_on = None


def upgrade():
    # Timestamp of the quality check
    op.add_column(
        "data_quality_checks",
        sa.Column(
            "checked_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
    )

    # Integer quality metrics
    integer_fields = [
        "total_records",
        "valid_rera_ids",
        "records_with_coordinates",
        "records_missing_district",
        "records_missing_completion_date",
        "records_with_cert_dates",
        "duplicate_count",
        "validation_pass_count",
        "validation_fail_count",
    ]

    for field in integer_fields:
        op.add_column(
            "data_quality_checks",
            sa.Column(
                field,
                sa.Integer(),
                nullable=False,
                server_default=sa.text("0"),
            ),
        )

    # Percentage and score metrics
    for field in [
        "cert_extraction_rate",
        "completeness_score",
    ]:
        op.add_column(
            "data_quality_checks",
            sa.Column(
                field,
                sa.Float(),
                nullable=False,
                server_default=sa.text("0"),
            ),
        )

    # Detailed metrics
    op.add_column(
        "data_quality_checks",
        sa.Column(
            "metrics_json",
            sa.JSON(),
            nullable=True,
        ),
    )

    # Legacy fields are not supplied by the current ORM.
    # Make them optional without deleting historical fields.
    op.alter_column(
        "data_quality_checks",
        "check_name",
        existing_type=sa.String(length=128),
        nullable=True,
    )

    op.alter_column(
        "data_quality_checks",
        "status",
        existing_type=sa.String(length=32),
        nullable=True,
    )


def downgrade():
    # A downgrade is intentionally blocked because it
    # would remove quality metrics and could lose data.
    raise RuntimeError(
        "Downgrade requires a reviewed data-preservation plan."
    )
