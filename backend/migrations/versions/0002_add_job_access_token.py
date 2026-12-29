from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0002_add_job_access_token"
down_revision = "0001_create_validation_job_tables"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "validation_jobs", sa.Column("access_token_hash", sa.String(length=64), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("validation_jobs", "access_token_hash")
