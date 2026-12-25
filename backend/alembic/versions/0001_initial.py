"""Initial LABLYTICS schema.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-25
"""
from typing import Sequence, Union

from alembic import op
from app.db.base import Base
from app.db import models  # noqa: F401

revision: str = "0001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind)
