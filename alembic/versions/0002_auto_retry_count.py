"""add auto retry counter

Revision ID: 0002_auto_retry_count
Revises: 0001_initial
Create Date: 2025-12-25
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0002_auto_retry_count"
down_revision: str | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE tasks ADD COLUMN auto_retry_count INTEGER NOT NULL DEFAULT 0"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE tasks DROP COLUMN auto_retry_count")

