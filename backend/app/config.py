"""
app/config.py — VibeAnalytix v2 Configuration
==============================================
All runtime settings are read from environment variables (with defaults).
Uses Pydantic Settings for validation and type coercion.

Design note: every numeric limit defined here maps directly to a requirement
in the design document and must NOT be hardcoded elsewhere.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import AnyHttpUrl, field_validator
from typing import Literal


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Application ────────────────────────────────────────────────────────────
    app_name: str = "VibeAnalytix"
    app_version: str = "2.0.0"
    log_level: str = "INFO"
    enable_prometheus: bool = True

    # ── Database ───────────────────────────────────────────────────────────────
    database_url: str = (
        "postgresql+asyncpg://vibeanalytix:vibeanalytix_secret@localhost:5432/vibeanalytix"
    )

    # ── Redis / Celery ─────────────────────────────────────────────────────────
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/1"
    celery_worker_concurrency: int = 4

    # ── Auth / Security ────────────────────────────────────────────────────────
    secret_key: str = "CHANGE_ME_IN_PRODUCTION"
    jwt_algorithm: str = "HS256"
    jwt_expiry_seconds: int = 86_400  # 24 hours

    # ── Ingestion Limits (Requirement: 1.3, 2.2, 14.2) ────────────────────────
    max_github_repo_size_mb: int = 500
    max_zip_size_mb: int = 100
    max_file_size_mb: int = 5

    @property
    def max_github_repo_size_bytes(self) -> int:
        return self.max_github_repo_size_mb * 1024 * 1024

    @property
    def max_zip_size_bytes(self) -> int:
        return self.max_zip_size_mb * 1024 * 1024

    @property
    def max_file_size_bytes(self) -> int:
        return self.max_file_size_mb * 1024 * 1024

    # ── Repository Tier Thresholds (Requirement: 28.1) ────────────────────────
    tier_small_max_loc: int = 10_000
    tier_medium_max_loc: int = 50_000
    tier_large_max_loc: int = 200_000

    # ── Pipeline ───────────────────────────────────────────────────────────────
    pipeline_queue_depth_limit: int = 20
    job_timeout_seconds: int = 1_800  # 30 minutes
    cleanup_interval_seconds: int = 300  # 5 minutes
    temp_dir: str = "/tmp/vibeanalytix"

    # ── LLM Provider (Requirement: 15.1) ──────────────────────────────────────
    llm_provider: Literal["ollama", "huggingface", "mock"] = "ollama"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "codellama:7b"
    ollama_timeout_seconds: int = 60
    huggingface_api_url: str = ""
    huggingface_api_key: str = ""
    llm_max_tokens: int = 4_096
    llm_token_budget: int = 3_500

    # ── Rate Limiting (Requirement: 21.x) ─────────────────────────────────────
    rate_limit_guest_per_day: int = 3
    rate_limit_free_per_day: int = 10
    rate_limit_premium_per_day: int = 100

    # ── Storage Quotas (Requirement: 23.x) ────────────────────────────────────
    storage_quota_free_gb: int = 1
    storage_quota_premium_gb: int = 10
    result_retention_free_days: int = 7
    result_retention_premium_days: int = 90

    @property
    def storage_quota_free_bytes(self) -> int:
        return self.storage_quota_free_gb * 1024 ** 3

    @property
    def storage_quota_premium_bytes(self) -> int:
        return self.storage_quota_premium_gb * 1024 ** 3

    # ── Supported File Extensions (Requirement: 14.3) ─────────────────────────
    supported_extensions: frozenset[str] = frozenset({
        ".py", ".js", ".ts", ".java", ".go",
        ".c", ".cpp", ".h", ".hpp", ".jsx", ".tsx",
    })

    # ── Rejected Binary Extensions (Requirement: 2.4, 12.4) ──────────────────
    rejected_binary_extensions: frozenset[str] = frozenset({
        ".exe", ".dll", ".so", ".bin", ".obj", ".o",
        ".a", ".lib", ".dylib", ".class",
    })

    # ── Email (optional) ──────────────────────────────────────────────────────
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    from_email: str = "noreply@vibeanalytix.com"


# Singleton instance — import this everywhere
settings = Settings()
