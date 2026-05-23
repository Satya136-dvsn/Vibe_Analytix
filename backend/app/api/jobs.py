from __future__ import annotations

import re
from typing import Any

from fastapi import APIRouter, Depends, Request, UploadFile
from starlette.datastructures import UploadFile as StarletteUploadFile
import os
import uuid

from app.celery_app import celery_app
from app.api.deps import get_current_tenant_id, check_rate_limit
from app.api.errors import api_error
from app.api.schemas import (
    ExplanationArtifactsResponse,
    GitHubJobSubmitRequest,
    JobStatusResponse,
    JobSubmitResponse,
    DiagramResponse,
)
from app.api.store import store
from app.config import settings
from app.interfaces import JobState, SourceType


router = APIRouter()


_GITHUB_HTTPS_RE = re.compile(r"^https://github\.com/[^/\s]+/[^/\s]+/?$")


def _validate_github_url(url: str) -> None:
    if not _GITHUB_HTTPS_RE.match(url.strip()):
        raise api_error(
            code="INVALID_URL",
            message="Only HTTPS github.com repository URLs are supported.",
            http_status=400,
            details={"provided_url": url, "supported_format": "https://github.com/{owner}/{repo}"},
        )


@router.post("", response_model=JobSubmitResponse)
async def submit_job(
    request: Request,
    tenant_id: str = Depends(check_rate_limit),
) -> JobSubmitResponse:
    """
    Submit a job (MVP):
    - JSON body: {source_type:'github', repo_url:'...'}
    - Multipart form: {file: <UploadFile>} (zip or single file inferred from extension)

    Heavy processing is executed in a background task (not inline).
    """
    content_type = (request.headers.get("content-type") or "").lower()

    # ── JSON (GitHub URL) ─────────────────────────────────────────────────────
    if content_type.startswith("application/json"):
        payload = await request.json()
        req = GitHubJobSubmitRequest.model_validate(payload)
        _validate_github_url(req.repo_url)

        job = store.create_job(tenant_id=tenant_id, source_type=SourceType.GITHUB)
        store.update_job_state(job.job_id, state=JobState.QUEUED)
        celery_app.send_task("app.pipeline.tasks.run_pipeline", args=[job.job_id], kwargs={"repo_url": req.repo_url})
        return JobSubmitResponse(job_id=job.job_id, state=job.state.value)

    # ── Multipart (ZIP or file upload) ────────────────────────────────────────
    if content_type.startswith("multipart/form-data"):
        form = await request.form()
        upload = form.get("file")
        # Starlette returns its own UploadFile type; accept any UploadFile-like.
        if not isinstance(upload, (UploadFile, StarletteUploadFile)):
            raise api_error(code="MISSING_FILE", message="Multipart upload requires a 'file' field.", http_status=400)

        filename = upload.filename or ""
        lower = filename.lower()
        if lower.endswith(".zip"):
            source_type = SourceType.ZIP
        else:
            # Enforce MVP supported extensions at the API boundary.
            ext = "." + lower.split(".")[-1] if "." in lower else ""
            if ext not in settings.supported_extensions:
                raise api_error(
                    code="UNSUPPORTED_EXTENSION",
                    message="Unsupported file extension.",
                    http_status=400,
                    details={"extension": ext, "supported": sorted(settings.supported_extensions)},
                )
            source_type = SourceType.FILE

        job = store.create_job(tenant_id=tenant_id, source_type=source_type)
        store.update_job_state(job.job_id, state=JobState.QUEUED)
        
        # Save to disk for Celery to read
        os.makedirs(settings.temp_dir, exist_ok=True)
        temp_path = os.path.join(settings.temp_dir, f"{uuid.uuid4()}_{filename}")
        with open(temp_path, "wb") as f:
            f.write(await upload.read())
            
        celery_app.send_task("app.pipeline.tasks.run_pipeline", args=[job.job_id], kwargs={"file_path": temp_path, "source_type": source_type.value, "filename": filename})
        return JobSubmitResponse(job_id=job.job_id, state=job.state.value)

    raise api_error(
        code="UNSUPPORTED_CONTENT_TYPE",
        message="Unsupported content type. Use application/json for GitHub or multipart/form-data for uploads.",
        http_status=415,
        details={"content_type": content_type},
    )


@router.get("/{job_id}/status", response_model=JobStatusResponse)
def job_status(job_id: str, tenant_id: str = Depends(get_current_tenant_id)) -> JobStatusResponse:
    job = store.get_job(job_id)
    if job is None:
        raise api_error(code="NOT_FOUND", message="Job not found.", http_status=404)
    if job.tenant_id != tenant_id:
        raise api_error(code="FORBIDDEN", message="You do not have access to this job.", http_status=403)

    return JobStatusResponse(
        job_id=job.job_id,
        state=job.state.value,
        created_at=job.created_at,
        updated_at=job.updated_at,
        has_partial_results=job.has_partial_results,
        error_message=job.error_message,
    )


@router.get("/{job_id}/explanations", response_model=ExplanationArtifactsResponse)
def get_explanations(job_id: str, tenant_id: str = Depends(get_current_tenant_id)) -> ExplanationArtifactsResponse:
    job = store.get_job(job_id)
    if job is None:
        raise api_error(code="NOT_FOUND", message="Job not found.", http_status=404)
    if job.tenant_id != tenant_id:
        raise api_error(code="FORBIDDEN", message="You do not have access to this job.", http_status=403)
    if job.explanation_artifacts is None:
        raise api_error(code="NOT_READY", message="Explanations are not ready yet.", http_status=409)

    ea = job.explanation_artifacts
    return ExplanationArtifactsResponse(
        repository_summary=ea.repository_summary,
        architecture_summary=ea.architecture_summary,
        dependency_explanation=ea.dependency_explanation,
        entrypoint_explanation=ea.entrypoint_explanation,
        module_explanations=dict(ea.module_explanations or {}),
        diagram_references=[  # already truncated previews
            {
                "diagram_type": dr.diagram_type.value,
                "title": dr.title,
                "mermaid_preview": dr.mermaid_preview,
                "notes": dr.notes,
            }
            for dr in (ea.diagram_references or [])
        ],
        learning_notes=list(ea.learning_notes or []),
        warnings=list(ea.warnings or []),
        provider=ea.provider,
        model=ea.model,
    )


@router.get("/{job_id}/diagrams", response_model=list[DiagramResponse])
def get_diagrams(job_id: str, tenant_id: str = Depends(get_current_tenant_id)) -> list[DiagramResponse]:
    job = store.get_job(job_id)
    if job is None:
        raise api_error(code="NOT_FOUND", message="Job not found.", http_status=404)
    if job.tenant_id != tenant_id:
        raise api_error(code="FORBIDDEN", message="You do not have access to this job.", http_status=403)
    if not job.diagrams:
        raise api_error(code="NOT_READY", message="Diagrams are not ready yet.", http_status=409)

    out: list[DiagramResponse] = []
    for d in job.diagrams:
        out.append(
            DiagramResponse(
                diagram_type=d.diagram_type.value,
                title=d.title,
                mermaid_source=d.mermaid_source,
                node_count=len(d.nodes or []),
                edge_count=len(d.edges or []),
            )
        )
    return out
