"""initial tables

Revision ID: 0001_initial
Revises:
Create Date: 2025-12-25
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0001_initial"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS recordings (
            id VARCHAR(32) NOT NULL,
            file_name VARCHAR(255) NOT NULL,
            file_path VARCHAR(512) NOT NULL,
            file_size BIGINT NOT NULL,
            extension VARCHAR(16) NOT NULL,
            created_at DATETIME NOT NULL,
            PRIMARY KEY (id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """
    )
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS tasks (
            id VARCHAR(32) NOT NULL,
            recording_id VARCHAR(32) NOT NULL,
            status VARCHAR(20) NOT NULL,
            stage VARCHAR(20) NULL,
            transcript TEXT NULL,
            summary_json JSON NULL,
            error_message VARCHAR(512) NULL,
            retry_count INTEGER NOT NULL,
            created_at DATETIME NOT NULL,
            updated_at DATETIME NOT NULL,
            started_at DATETIME NULL,
            finished_at DATETIME NULL,
            PRIMARY KEY (id),
            CONSTRAINT fk_tasks_recording FOREIGN KEY (recording_id)
                REFERENCES recordings (id) ON DELETE CASCADE,
            INDEX ix_tasks_recording_id (recording_id),
            INDEX ix_tasks_status (status)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS tasks")
    op.execute("DROP TABLE IF EXISTS recordings")

