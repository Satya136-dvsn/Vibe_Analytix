"""
app/celery_app.py — Celery Application and Task Signatures
==========================================================
Defines the Celery app wired to Redis, queue definitions, beat schedule
(watchdog), and the pipeline task chain signature.

Design:
  - Four queues by tier: small, medium, large, default (oversized)
  - Pipeline chain: ingest → parse → analyse → build_knowledge
                    → generate_diagrams → explain → cleanup
  - Celery Beat watchdog runs every 5 minutes to kill stuck jobs (> 30 min)
  - Token bucket throttle: 503 when queue depth > 20 (checked in API layer)

Requirement: 19.2 (pipeline stages), 20.5 (queue throttle), 24.1 (watchdog)
"""

from celery import Celery
from celery.schedules import crontab

from app.config import settings

# ── App instantiation ────────────────────────────────────────────────────────
celery_app = Celery(
    "vibeanalytix",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=[
        "app.pipeline.tasks",
        "app.cleanup.service",
    ],
)

# ── Configuration ────────────────────────────────────────────────────────────
celery_app.conf.update(
    # Serialisation
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,

    # Task routing (tier-based queues)
    task_routes={
        "app.pipeline.tasks.run_pipeline": {
            "queue": "default",  # overridden per-call based on repo_tier
        },
        "app.cleanup.service.cleanup_job": {
            "queue": "default",
        },
        "app.cleanup.service.watchdog_stuck_jobs": {
            "queue": "default",
        },
    },

    # Worker settings
    worker_prefetch_multiplier=1,   # one task at a time per worker (fair scheduling)
    task_acks_late=True,            # ack after processing, not before
    task_reject_on_worker_lost=True,

    # Result TTL (results expire, hard results live in Postgres)
    result_expires=3600,

    # Job soft + hard time limits (seconds)
    task_soft_time_limit=settings.job_timeout_seconds - 60,
    task_time_limit=settings.job_timeout_seconds,
)

# ── Queue definitions ─────────────────────────────────────────────────────────
# Consume priority: small → medium → large → default (oversized)
celery_app.conf.task_queues = {
    "small": {"routing_key": "small"},
    "medium": {"routing_key": "medium"},
    "large": {"routing_key": "large"},
    "default": {"routing_key": "default"},
}

# ── Beat schedule (periodic tasks) ───────────────────────────────────────────
celery_app.conf.beat_schedule = {
    # Watchdog: kill jobs stuck > 30 min; runs every 5 minutes.
    # Requirement: 24.1; Property 18: Cleanup Timeout Watchdog
    "watchdog-stuck-jobs": {
        "task": "app.cleanup.service.watchdog_stuck_jobs",
        "schedule": settings.cleanup_interval_seconds,
        "options": {"queue": "default"},
    },
    # Daily counter reset: reset jobs_submitted_today for all tenants at midnight UTC
    "reset-daily-job-counters": {
        "task": "app.cleanup.service.reset_daily_job_counters",
        "schedule": crontab(hour=0, minute=0),
        "options": {"queue": "default"},
    },
    # Result expiry: delete results past retention period; runs hourly.
    # Requirement: 23.5 (7-day free / 90-day premium)
    "expire-old-results": {
        "task": "app.cleanup.service.expire_old_results",
        "schedule": crontab(minute=0),
        "options": {"queue": "default"},
    },
}


def get_queue_for_tier(repo_tier: str) -> str:
    """Map a Repository_Tier value to its Celery queue name."""
    return {
        "small": "small",
        "medium": "medium",
        "large": "large",
        "oversized": "default",
    }.get(repo_tier, "default")
