
"""Add missing project area fields.

Revision ID: 002_sync_project_schema
Revises: 001_initial_schema
"""

from alembic import op
import sqlalchemy as sa

revision = "002_sync_project_schema"
down_revision = "001_initial_schema"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "projects",
        sa.Column(
            "aggregate_area",
            sa.String(length=200),
            nullable=True
        )
    )

    op.add_column(
        "projects",
        sa.Column(
            "land_area_applied",
            sa.String(length=200),
            nullable=True
        )
    )


def downgrade():
    op.drop_column("projects", "land_area_applied")
    op.drop_column("projects", "aggregate_area")

"""Add missing project area fields.

Revision ID: 002_sync_project_schema
Revises: 001_initial_schema
"""

from alembic import op
import sqlalchemy as sa

revision = "002_sync_project_schema"
down_revision = "001_initial_schema"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "projects",
        sa.Column(
            "aggregate_area",
            sa.String(length=200),
            nullable=True
        )
    )

    op.add_column(
        "projects",
        sa.Column(
            "land_area_applied",
            sa.String(length=200),
            nullable=True
        )
    )


def downgrade():
    op.drop_column("projects", "land_area_applied")
    op.drop_column("projects", "aggregate_area")
