"""Create the initial ResearchMate schema.

Revision ID: 0001_initial_schema
Revises:
"""

from alembic import op

import app.models  # noqa: F401 - register all mapped tables
from app.db.base import Base

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    Base.metadata.drop_all(bind=op.get_bind())
