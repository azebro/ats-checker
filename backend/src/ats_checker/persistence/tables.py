from __future__ import annotations

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    MetaData,
    String,
    Table,
    Text,
)

metadata = MetaData()

validation_jobs = Table(
    "validation_jobs",
    metadata,
    Column("job_id", String(36), primary_key=True),
    Column("access_token_hash", String(64), nullable=True),
    Column("status", String(20), nullable=False, index=True),
    Column("current_stage", String(20), nullable=True),
    Column("blob_uri", Text, nullable=False),
    Column("market_profile", Text, nullable=False),
    Column("created_at", DateTime, nullable=False),
    Column("updated_at", DateTime, nullable=False),
    Column("completed_at", DateTime, nullable=True),
    Column("retry_count", Integer, default=0),
    Column("error", Text, nullable=True),
    Column("result", Text, nullable=True),
    Column("pipeline_version", String(20), default="0.1.0"),
    Column("model_id", String(255), nullable=True),
    Column("prompt_hash", String(255), nullable=True),
    Column("taxonomy_version", String(255), nullable=True),
    Column("stage_timings", Text, nullable=True),
    Column("fallback_used", Boolean, default=False),
    Column("cost_usd", Float, default=0.0),
    Column("version", Integer, default=1),
)

job_artifacts = Table(
    "job_artifacts",
    metadata,
    Column("artifact_id", String(36), primary_key=True),
    Column("job_id", String(36), ForeignKey("validation_jobs.job_id"), nullable=False),
    Column("artifact_type", String(100)),
    Column("blob_uri", Text),
    Column("created_at", DateTime, nullable=False),
    Column("expires_at", DateTime, nullable=True),
)
