from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0001_create_validation_job_tables"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "validation_jobs",
        sa.Column("job_id", sa.String(length=36), primary_key=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("current_stage", sa.String(length=20), nullable=True),
        sa.Column("blob_uri", sa.Text(), nullable=False),
        sa.Column("market_profile", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("result", sa.Text(), nullable=True),
        sa.Column("pipeline_version", sa.String(length=20), nullable=False, server_default="0.1.0"),
        sa.Column("model_id", sa.String(length=255), nullable=True),
        sa.Column("prompt_hash", sa.String(length=255), nullable=True),
        sa.Column("taxonomy_version", sa.String(length=255), nullable=True),
        sa.Column("stage_timings", sa.Text(), nullable=True),
        sa.Column("fallback_used", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("cost_usd", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
    )
    op.create_index("ix_validation_jobs_status", "validation_jobs", ["status"], unique=False)

    op.create_table(
        "job_artifacts",
        sa.Column("artifact_id", sa.String(length=36), primary_key=True),
        sa.Column("job_id", sa.String(length=36), nullable=False),
        sa.Column("artifact_type", sa.String(length=100), nullable=True),
        sa.Column("blob_uri", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["job_id"], ["validation_jobs.job_id"]),
    )


def downgrade() -> None:
    op.drop_table("job_artifacts")
    op.drop_index("ix_validation_jobs_status", table_name="validation_jobs")
    op.drop_table("validation_jobs")
