from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import get_current_tenant_id
from app.api.errors import api_error
from app.api.schemas import ProjectListItem, ProjectListResponse
from app.api.store import store


router = APIRouter()


@router.get("", response_model=ProjectListResponse)
def list_projects(tenant_id: str = Depends(get_current_tenant_id)) -> ProjectListResponse:
    """
    MVP placeholder: 1 job == 1 project.
    """
    jobs = store.list_jobs_for_tenant(tenant_id)
    items = [
        ProjectListItem(project_id=j.job_id, created_at=j.created_at, state=j.state.value, source_type=j.source_type.value)
        for j in jobs
    ]
    return ProjectListResponse(items=items)


@router.get("/{project_id}")
def get_project(project_id: str, tenant_id: str = Depends(get_current_tenant_id)) -> dict:
    """
    MVP placeholder: returns the same high-level metadata as job status.
    """
    job = store.get_job(project_id)
    if job is None:
        raise api_error(code="NOT_FOUND", message="Project not found.", http_status=404)
    if job.tenant_id != tenant_id:
        raise api_error(code="FORBIDDEN", message="You do not have access to this project.", http_status=403)

    return {
        "project_id": job.job_id,
        "state": job.state.value,
        "created_at": job.created_at,
        "updated_at": job.updated_at,
        "source_type": job.source_type.value,
        "has_partial_results": job.has_partial_results,
    }

