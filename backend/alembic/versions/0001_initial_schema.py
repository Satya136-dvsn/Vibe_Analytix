"""Initial schema — VibeAnalytix v2

Creates all 10 tables:
  tenants, jobs, parsed_files, function_summaries, file_summaries,
  module_summaries, project_results, diagrams, rate_limit_events, llm_inference_log

Also enables the pgvector extension for future semantic search.

Revision ID: 0001
Revises: (none)
Create Date: 2026-05-08
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Enable pgvector extension (needed for function_summaries.embedding in Advanced Phase)
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("CREATE EXTENSION IF NOT EXISTS \"uuid-ossp\"")

    # ── tenants ────────────────────────────────────────────────────────────────
    op.create_table(
        "tenants",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column("email", sa.String(255), unique=True, nullable=True),
        sa.Column("password_hash", sa.String(255), nullable=True),
        sa.Column("tier", sa.String(20), nullable=False, server_default="guest"),
        sa.Column("storage_used_bytes", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("jobs_submitted_today", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_job_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_tenants_email", "tenants", ["email"])
    op.create_index("ix_tenants_tier", "tenants", ["tier"])

    # ── jobs ───────────────────────────────────────────────────────────────────
    op.create_table(
        "jobs",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=False),
                  sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_type", sa.String(20), nullable=False),
        sa.Column("state", sa.String(30), nullable=False, server_default="queued"),
        sa.Column("fingerprint", sa.String(64), nullable=True),
        sa.Column("repo_url", sa.Text(), nullable=True),
        sa.Column("original_filename", sa.String(512), nullable=True),
        sa.Column("repo_tier", sa.String(20), nullable=True),
        sa.Column("total_loc", sa.Integer(), nullable=True),
        sa.Column("total_files", sa.Integer(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("celery_task_id", sa.String(64), nullable=True),
        sa.Column("has_partial_results", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("idempotency_key", sa.String(128), nullable=True, unique=True),
        sa.Column("stage_progress", postgresql.JSONB(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_jobs_tenant_id", "jobs", ["tenant_id"])
    op.create_index("ix_jobs_state", "jobs", ["state"])
    op.create_index("ix_jobs_fingerprint", "jobs", ["fingerprint"])
    op.create_index("ix_jobs_created_at", "jobs", ["created_at"])
    op.create_index("ix_jobs_idempotency_key", "jobs", ["idempotency_key"])

    # ── parsed_files ──────────────────────────────────────────────────────────
    op.create_table(
        "parsed_files",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("job_id", postgresql.UUID(as_uuid=False),
                  sa.ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("file_path", sa.Text(), nullable=False),
        sa.Column("language", sa.String(50), nullable=False),
        sa.Column("total_lines", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("function_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("class_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("import_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("parse_errors", postgresql.JSONB(), nullable=True),
        sa.Column("is_entry_point", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_parsed_files_job_id", "parsed_files", ["job_id"])
    op.create_index("ix_parsed_files_language", "parsed_files", ["language"])

    # ── function_summaries ────────────────────────────────────────────────────
    op.create_table(
        "function_summaries",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("job_id", postgresql.UUID(as_uuid=False),
                  sa.ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("file_path", sa.Text(), nullable=False),
        sa.Column("function_qualified_name", sa.Text(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        # embedding VECTOR(768) — added separately after pgvector is confirmed available
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_function_summaries_job_id", "function_summaries", ["job_id"])
    op.create_index("ix_function_summaries_file_path", "function_summaries", ["file_path"])

    # Add pgvector embedding column (gracefully skip if extension unavailable)
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'vector') THEN
                ALTER TABLE function_summaries ADD COLUMN embedding vector(768);
                CREATE INDEX ix_function_summaries_embedding
                    ON function_summaries USING ivfflat (embedding vector_l2_ops)
                    WITH (lists = 100);
            END IF;
        END $$;
        """
    )

    # ── file_summaries ────────────────────────────────────────────────────────
    op.create_table(
        "file_summaries",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("job_id", postgresql.UUID(as_uuid=False),
                  sa.ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("file_path", sa.Text(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("key_concepts", postgresql.JSONB(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_file_summaries_job_id", "file_summaries", ["job_id"])

    # ── module_summaries ──────────────────────────────────────────────────────
    op.create_table(
        "module_summaries",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("job_id", postgresql.UUID(as_uuid=False),
                  sa.ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("module_path", sa.Text(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_module_summaries_job_id", "module_summaries", ["job_id"])

    # ── project_results ───────────────────────────────────────────────────────
    op.create_table(
        "project_results",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("job_id", postgresql.UUID(as_uuid=False),
                  sa.ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("overview", sa.Text(), nullable=False),
        sa.Column("execution_flow_narrative", sa.Text(), nullable=False),
        sa.Column("tech_stack", postgresql.JSONB(), nullable=True),
        sa.Column("key_patterns", postgresql.JSONB(), nullable=True),
        sa.Column("architecture_description", sa.Text(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_project_results_job_id", "project_results", ["job_id"])
    op.create_index("ix_project_results_expires_at", "project_results", ["expires_at"])

    # ── diagrams ──────────────────────────────────────────────────────────────
    op.create_table(
        "diagrams",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("job_id", postgresql.UUID(as_uuid=False),
                  sa.ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("diagram_type", sa.String(40), nullable=False),
        sa.Column("mermaid_source", sa.Text(), nullable=False),
        sa.Column("title", sa.String(255), nullable=True),
        sa.Column("node_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("edge_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_diagrams_job_id", "diagrams", ["job_id"])
    op.create_index("ix_diagrams_diagram_type", "diagrams", ["diagram_type"])

    # ── rate_limit_events ─────────────────────────────────────────────────────
    op.create_table(
        "rate_limit_events",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=False),
                  sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=True),
        sa.Column("ip_address", sa.String(45), nullable=True),
        sa.Column("event_type", sa.String(30), nullable=False, server_default="job_submit"),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_rate_limit_events_tenant_id", "rate_limit_events", ["tenant_id"])
    op.create_index("ix_rate_limit_events_ip_address", "rate_limit_events", ["ip_address"])
    op.create_index("ix_rate_limit_events_occurred_at", "rate_limit_events", ["occurred_at"])

    # ── llm_inference_log ─────────────────────────────────────────────────────
    op.create_table(
        "llm_inference_log",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("job_id", postgresql.UUID(as_uuid=False),
                  sa.ForeignKey("jobs.id", ondelete="SET NULL"), nullable=True),
        sa.Column("provider", sa.String(30), nullable=False),
        sa.Column("model_name", sa.String(100), nullable=False),
        sa.Column("task_type", sa.String(50), nullable=False),
        sa.Column("prompt_tokens", sa.Integer(), nullable=True),
        sa.Column("completion_tokens", sa.Integer(), nullable=True),
        sa.Column("latency_ms", sa.Integer(), nullable=False),
        sa.Column("succeeded", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_llm_inference_log_job_id", "llm_inference_log", ["job_id"])
    op.create_index("ix_llm_inference_log_provider", "llm_inference_log", ["provider"])
    op.create_index("ix_llm_inference_log_occurred_at", "llm_inference_log", ["occurred_at"])


def downgrade() -> None:
    op.drop_table("llm_inference_log")
    op.drop_table("rate_limit_events")
    op.drop_table("diagrams")
    op.drop_table("project_results")
    op.drop_table("module_summaries")
    op.drop_table("file_summaries")
    op.drop_table("function_summaries")
    op.drop_table("parsed_files")
    op.drop_table("jobs")
    op.drop_table("tenants")
