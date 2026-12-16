"""Merge production and GitHub schema migrations

Revision ID: a52dc3bb15df
Revises: 005_sync_certificate_dates, 005_projects_raw
Create Date: 2026-12-16 11:26:30.631558

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a52dc3bb15df'
down_revision: Union[str, None] = ('005_sync_certificate_dates', '005_projects_raw')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
