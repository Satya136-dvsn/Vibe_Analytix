"""
app/models.py — SQLAlchemy ORM Models
======================================
Full PostgreSQL schema for VibeAnalytix v2.
Matches the design document §3.1 exactly.

Tables:
  tenants              — multi-tenant isolation
  jobs                 — pipeline job tracking
  parsed_files         — AST extraction results per file
  function_summaries   — per-function LLM summaries (+ pgvector embedding)
  file_summaries       — per-file LLM summaries
  module_summaries     — per-module LLM summaries
  project_results      — top-level project overview
  diagrams             — generated Mermaid diagrams
  rate_limit_events    — sliding-window rate limit tracking
  llm_inference_log    — every LLM call logged for observability

Design note: no raw source code is stored in any of these tables.
Requirement: 12.2; Security invariant.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger, Boolean, DateTime, ForeignKey, Index, Integer,
    String, Text, Float, JSON, func,
)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.utcnow()


# ═══════════════════════════════════════════════════════════════════════════════
# tenants
# ═══════════════════════════════════════════════════════════════════════════════

class Tenant(Base):
    """
    One row per registered user (or ephemeral guest session).
    Multi-tenant isolation: every other table has a tenant_id FK.
    Requirement: 21.1, 23.1
    """
    __tablename__ = "tenants"

    id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), primary_key=True, default=_uuid
    )
    email: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True)
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    tier: Mapped[str] = mapped_column(String(20), nullable=False, default="guest")
    # "guest" | "free" | "premium"
    storage_used_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    jobs_submitted_today: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_job_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    # Relationships
    jobs: Mapped[list["Job"]] = relationship("Job", back_populates="tenant", cascade="all, delete-orphan")
    rate_limit_events: Mapped[list["RateLimitEvent"]] = relationship(
        "RateLimitEvent", back_populates="tenant", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_tenants_email", "email"),
        Index("ix_tenants_tier", "tier"),
    )


# ═══════════════════════════════════════════════════════════════════════════════
# jobs
# ═══════════════════════════════════════════════════════════════════════════════

class Job(Base):
    """
    One row per analysis job.
    The `state` column drives the pipeline FSM.
    Requirement: 19.1; Property 15: Job Status Shape.
    """
    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    source_type: Mapped[str] = mapped_column(String(20), nullable=False)
    # "github" | "zip" | "file"
    state: Mapped[str] = mapped_column(String(30), nullable=False, default="queued")
    # See JobState enum in interfaces.py
    fingerprint: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # SHA-256 or HEAD commit SHA — used for cache lookup
    repo_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    original_filename: Mapped[str | None] = mapped_column(String(512), nullable=True)
    repo_tier: Mapped[str | None] = mapped_column(String(20), nullable=True)
    total_loc: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_files: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    celery_task_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    has_partial_results: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True, unique=True)
    stage_progress: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    # JSON array of StageProgress dicts
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    tenant: Mapped["Tenant"] = relationship("Tenant", back_populates="jobs")
    parsed_files: Mapped[list["ParsedFileModel"]] = relationship(
        "ParsedFileModel", back_populates="job", cascade="all, delete-orphan"
    )
    function_summaries: Mapped[list["FunctionSummaryModel"]] = relationship(
        "FunctionSummaryModel", back_populates="job", cascade="all, delete-orphan"
    )
    file_summaries: Mapped[list["FileSummaryModel"]] = relationship(
        "FileSummaryModel", back_populates="job", cascade="all, delete-orphan"
    )
    module_summaries: Mapped[list["ModuleSummaryModel"]] = relationship(
        "ModuleSummaryModel", back_populates="job", cascade="all, delete-orphan"
    )
    project_result: Mapped["ProjectResultModel | None"] = relationship(
        "ProjectResultModel", back_populates="job", uselist=False, cascade="all, delete-orphan"
    )
    diagrams: Mapped[list["DiagramModel"]] = relationship(
        "DiagramModel", back_populates="job", cascade="all, delete-orphan"
    )
    llm_inference_logs: Mapped[list["LLMInferenceLog"]] = relationship(
        "LLMInferenceLog", back_populates="job", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_jobs_tenant_id", "tenant_id"),
        Index("ix_jobs_state", "state"),
        Index("ix_jobs_fingerprint", "fingerprint"),
        Index("ix_jobs_created_at", "created_at"),
        Index("ix_jobs_idempotency_key", "idempotency_key"),
    )


# ═══════════════════════════════════════════════════════════════════════════════
# parsed_files
# ═══════════════════════════════════════════════════════════════════════════════

class ParsedFileModel(Base):
    """
    One row per file successfully (or partially) parsed in a job.
    Stores structural metadata only — NOT raw source code.
    Requirement: 12.2 (no raw source in DB)
    """
    __tablename__ = "parsed_files"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False
    )
    file_path: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str] = mapped_column(String(50), nullable=False)
    total_lines: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    function_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    class_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    import_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    parse_errors: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    is_entry_point: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    job: Mapped["Job"] = relationship("Job", back_populates="parsed_files")

    __table_args__ = (
        Index("ix_parsed_files_job_id", "job_id"),
        Index("ix_parsed_files_language", "language"),
    )


# ═══════════════════════════════════════════════════════════════════════════════
# function_summaries
# ═══════════════════════════════════════════════════════════════════════════════

class FunctionSummaryModel(Base):
    """
    LLM-generated summary for each function, with optional pgvector embedding
    for the Advanced Phase semantic search feature.
    Requirement: 6.2; Advanced Phase: pgvector semantic retrieval.
    """
    __tablename__ = "function_summaries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False
    )
    file_path: Mapped[str] = mapped_column(Text, nullable=False)
    function_qualified_name: Mapped[str] = mapped_column(Text, nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    # embedding VECTOR(768) added via migration when pgvector extension is enabled
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    job: Mapped["Job"] = relationship("Job", back_populates="function_summaries")

    __table_args__ = (
        Index("ix_function_summaries_job_id", "job_id"),
        Index("ix_function_summaries_file_path", "file_path"),
    )


# ═══════════════════════════════════════════════════════════════════════════════
# file_summaries
# ═══════════════════════════════════════════════════════════════════════════════

class FileSummaryModel(Base):
    """LLM-generated summary for each file. Requirement: 6.3"""
    __tablename__ = "file_summaries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False
    )
    file_path: Mapped[str] = mapped_column(Text, nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    key_concepts: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    job: Mapped["Job"] = relationship("Job", back_populates="file_summaries")

    __table_args__ = (
        Index("ix_file_summaries_job_id", "job_id"),
    )


# ═══════════════════════════════════════════════════════════════════════════════
# module_summaries
# ═══════════════════════════════════════════════════════════════════════════════

class ModuleSummaryModel(Base):
    """LLM-generated summary for each directory/module. Requirement: 6.4"""
    __tablename__ = "module_summaries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False
    )
    module_path: Mapped[str] = mapped_column(Text, nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    job: Mapped["Job"] = relationship("Job", back_populates="module_summaries")

    __table_args__ = (
        Index("ix_module_summaries_job_id", "job_id"),
    )


# ═══════════════════════════════════════════════════════════════════════════════
# project_results
# ═══════════════════════════════════════════════════════════════════════════════

class ProjectResultModel(Base):
    """
    Top-level project understanding result. One row per completed job.
    Requirement: 6.5, 8.1
    """
    __tablename__ = "project_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    overview: Mapped[str] = mapped_column(Text, nullable=False)
    execution_flow_narrative: Mapped[str] = mapped_column(Text, nullable=False)
    tech_stack: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    key_patterns: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    architecture_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    job: Mapped["Job"] = relationship("Job", back_populates="project_result")

    __table_args__ = (
        Index("ix_project_results_job_id", "job_id"),
        Index("ix_project_results_expires_at", "expires_at"),
    )


# ═══════════════════════════════════════════════════════════════════════════════
# diagrams
# ═══════════════════════════════════════════════════════════════════════════════

class DiagramModel(Base):
    """
    A generated Mermaid diagram. Up to 4 per job depending on tier.
    Requirement: 7.1–7.5
    """
    __tablename__ = "diagrams"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False
    )
    diagram_type: Mapped[str] = mapped_column(String(40), nullable=False)
    # Wave 6+ (stored as string; no DB enum constraint):
    # - "module_dependency" | "file_hierarchy" | "external_dependency"
    # - "entrypoint_relationships" | "semantic_graph"
    mermaid_source: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    node_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    edge_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    job: Mapped["Job"] = relationship("Job", back_populates="diagrams")

    __table_args__ = (
        Index("ix_diagrams_job_id", "job_id"),
        Index("ix_diagrams_diagram_type", "diagram_type"),
    )


# ═══════════════════════════════════════════════════════════════════════════════
# rate_limit_events
# ═══════════════════════════════════════════════════════════════════════════════

class RateLimitEvent(Base):
    """
    Sliding-window rate limit tracking.
    Guest users identified by IP; registered users by tenant_id.
    Requirement: 21.1–21.3
    """
    __tablename__ = "rate_limit_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[str | None] = mapped_column(
        UUID(as_uuid=False), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=True
    )
    ip_address: Mapped[str | None] = mapped_column(String(45), nullable=True)
    # Guest users only tracked by IP
    event_type: Mapped[str] = mapped_column(String(30), nullable=False, default="job_submit")
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    tenant: Mapped["Tenant | None"] = relationship("Tenant", back_populates="rate_limit_events")

    __table_args__ = (
        Index("ix_rate_limit_events_tenant_id", "tenant_id"),
        Index("ix_rate_limit_events_ip_address", "ip_address"),
        Index("ix_rate_limit_events_occurred_at", "occurred_at"),
    )


# ═══════════════════════════════════════════════════════════════════════════════
# llm_inference_log
# ═══════════════════════════════════════════════════════════════════════════════

class LLMInferenceLog(Base):
    """
    Every LLM call logged for observability and debugging.
    Requirement: 15.7, 15.8
    """
    __tablename__ = "llm_inference_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[str | None] = mapped_column(
        UUID(as_uuid=False), ForeignKey("jobs.id", ondelete="SET NULL"), nullable=True
    )
    provider: Mapped[str] = mapped_column(String(30), nullable=False)
    # "ollama" | "huggingface" | "mock"
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    task_type: Mapped[str] = mapped_column(String(50), nullable=False)
    # "summarize" | "explain" | "diagram" | "general"
    prompt_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    completion_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    latency_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    succeeded: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    job: Mapped["Job | None"] = relationship("Job", back_populates="llm_inference_logs")

    __table_args__ = (
        Index("ix_llm_inference_log_job_id", "job_id"),
        Index("ix_llm_inference_log_provider", "provider"),
        Index("ix_llm_inference_log_occurred_at", "occurred_at"),
    )
