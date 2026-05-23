from __future__ import annotations

import threading
import time
import uuid
from dataclasses import dataclass, field

from app.interfaces import Diagram, ExplanationArtifacts, JobState, SourceType


def _now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


@dataclass
class TenantRecord:
    tenant_id: str
    email: str
    password_hash: str
    created_at: str = field(default_factory=_now_iso)


@dataclass
class TokenRecord:
    token: str
    tenant_id: str
    created_at: str = field(default_factory=_now_iso)


@dataclass
class JobRecord:
    job_id: str
    tenant_id: str
    source_type: SourceType
    state: JobState = JobState.QUEUED
    created_at: str = field(default_factory=_now_iso)
    updated_at: str = field(default_factory=_now_iso)
    error_message: str | None = None
    has_partial_results: bool = False

    # Results (populated when ready)
    explanation_artifacts: ExplanationArtifacts | None = None
    diagrams: list[Diagram] = field(default_factory=list)


class InMemoryStore:
    """
    MVP persistence for API layer + tests.

    Notes:
    - This intentionally avoids DB wiring in Wave 9 to keep the API layer thin
      and to keep unit tests deterministic/offline.
    - A DB-backed store can replace this via dependency injection in later waves.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._tenants_by_email: dict[str, TenantRecord] = {}
        self._tenants_by_id: dict[str, TenantRecord] = {}
        self._tokens: dict[str, TokenRecord] = {}
        self._jobs: dict[str, JobRecord] = {}

    def reset_for_tests(self) -> None:
        """
        Clear all stored state.
        Intended for unit tests only.
        """
        with self._lock:
            self._tenants_by_email.clear()
            self._tenants_by_id.clear()
            self._tokens.clear()
            self._jobs.clear()

    # ── Tenants / Auth ────────────────────────────────────────────────────────
    def create_tenant(self, *, email: str, password_hash: str) -> TenantRecord:
        with self._lock:
            if email.lower() in self._tenants_by_email:
                raise ValueError("email_exists")
            tenant_id = str(uuid.uuid4())
            rec = TenantRecord(tenant_id=tenant_id, email=email.lower(), password_hash=password_hash)
            self._tenants_by_email[rec.email] = rec
            self._tenants_by_id[rec.tenant_id] = rec
            return rec

    def get_tenant_by_email(self, email: str) -> TenantRecord | None:
        with self._lock:
            return self._tenants_by_email.get(email.lower())

    def get_tenant_by_id(self, tenant_id: str) -> TenantRecord | None:
        with self._lock:
            return self._tenants_by_id.get(tenant_id)

    def issue_token(self, *, tenant_id: str) -> TokenRecord:
        with self._lock:
            token = str(uuid.uuid4())
            rec = TokenRecord(token=token, tenant_id=tenant_id)
            self._tokens[token] = rec
            return rec

    def get_token(self, token: str) -> TokenRecord | None:
        with self._lock:
            return self._tokens.get(token)

    # ── Jobs ─────────────────────────────────────────────────────────────────
    def create_job(self, *, tenant_id: str, source_type: SourceType) -> JobRecord:
        with self._lock:
            job_id = str(uuid.uuid4())
            job = JobRecord(job_id=job_id, tenant_id=tenant_id, source_type=source_type)
            self._jobs[job_id] = job
            return job

    def get_job(self, job_id: str) -> JobRecord | None:
        with self._lock:
            return self._jobs.get(job_id)

    def list_jobs_for_tenant(self, tenant_id: str) -> list[JobRecord]:
        with self._lock:
            jobs = [j for j in self._jobs.values() if j.tenant_id == tenant_id]
            jobs.sort(key=lambda j: (j.created_at, j.job_id))
            return jobs

    def update_job_state(self, job_id: str, *, state: JobState, error_message: str | None = None) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return
            job.state = state
            job.error_message = error_message
            job.updated_at = _now_iso()

    def set_job_results(
        self,
        job_id: str,
        *,
        diagrams: list[Diagram],
        explanation: ExplanationArtifacts,
    ) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return
            job.diagrams = diagrams
            job.explanation_artifacts = explanation
            job.has_partial_results = True
            job.updated_at = _now_iso()


# Singleton instance used by routers (MVP).
store = InMemoryStore()
