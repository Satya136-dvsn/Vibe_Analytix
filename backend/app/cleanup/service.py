import os
import shutil
import time
from datetime import datetime, timezone, timedelta

from app.celery_app import celery_app
from app.api.store import store
from app.interfaces import JobState
from app.config import settings
from app.logger import get_logger

logger = get_logger(__name__)

@celery_app.task(name="app.cleanup.service.watchdog_stuck_jobs")
def watchdog_stuck_jobs() -> None:
    """
    Fail jobs stuck in QUEUED or INGESTING or PARSING or ANALYSING state for too long.
    """
    log = logger.bind(task="watchdog_stuck_jobs")
    log.info("Running stuck jobs watchdog")
    
    cutoff_time = datetime.now(timezone.utc) - timedelta(seconds=settings.job_timeout_seconds)
    stuck_count = 0
    
    # Store operates in-memory for MVP
    for job_id, job in store._jobs.items():
        if job.state in [JobState.QUEUED, JobState.INGESTING, JobState.PARSING, JobState.ANALYSING, JobState.BUILDING_KNOWLEDGE, JobState.GENERATING_DIAGRAMS, JobState.EXPLAINING]:
            if job.created_at < cutoff_time:
                store.update_job_state(job_id, state=JobState.FAILED, error_message="Job timed out and was killed by watchdog.")
                stuck_count += 1
                log.warning("Killed stuck job", job_id=job_id)
                
    # Also clean up orphaned temp files
    temp_dir = settings.temp_dir
    cleaned_files = 0
    if os.path.exists(temp_dir):
        now = time.time()
        # Clean files older than 2 hours
        for filename in os.listdir(temp_dir):
            file_path = os.path.join(temp_dir, filename)
            try:
                if os.path.isfile(file_path):
                    if os.stat(file_path).st_mtime < now - 7200:
                        os.remove(file_path)
                        cleaned_files += 1
                elif os.path.isdir(file_path):
                    if os.stat(file_path).st_mtime < now - 7200:
                        shutil.rmtree(file_path, ignore_errors=True)
                        cleaned_files += 1
            except Exception as e:
                log.error("Failed to clean temp file", path=file_path, error=str(e))
                
    log.info("Watchdog complete", stuck_killed=stuck_count, temp_files_cleaned=cleaned_files)


@celery_app.task(name="app.cleanup.service.reset_daily_job_counters")
def reset_daily_job_counters() -> None:
    """Reset daily counters for all tenants."""
    log = logger.bind(task="reset_daily_job_counters")
    log.info("Resetting daily job counters")
    # MVP: Tenant accounts aren't fully persisted yet.
    # In a full DB setup, we'd do: UPDATE tenants SET jobs_submitted_today = 0
    pass


@celery_app.task(name="app.cleanup.service.expire_old_results")
def expire_old_results() -> None:
    """Clean up old job results based on retention policies."""
    log = logger.bind(task="expire_old_results")
    log.info("Running result expiry cleanup")
    
    # MVP: In-memory store naturally clears on restart.
    # For a persistent DB, we would query and DELETE jobs older than N days based on tenant tier.
    pass


@celery_app.task(name="app.cleanup.service.cleanup_job")
def cleanup_job(job_id: str) -> None:
    """Explicitly clean up a single job's resources."""
    log = logger.bind(task="cleanup_job", job_id=job_id)
    log.info("Cleaning up job resources")
    # MVP: No specific external resources to free beyond temp files,
    # which are handled by the pipeline itself.
    pass
