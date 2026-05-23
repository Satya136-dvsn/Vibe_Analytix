from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, HttpUrl


# ── Auth ─────────────────────────────────────────────────────────────────────


class RegisterRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=6, max_length=200)


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=6, max_length=200)


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"


# ── Jobs ─────────────────────────────────────────────────────────────────────


class GitHubJobSubmitRequest(BaseModel):
    source_type: Literal["github"] = "github"
    repo_url: str = Field(min_length=10, max_length=2048)


class JobSubmitResponse(BaseModel):
    job_id: str
    state: str


class JobStatusResponse(BaseModel):
    job_id: str
    state: str
    created_at: str
    updated_at: str
    has_partial_results: bool = False
    error_message: Optional[str] = None


class DiagramResponse(BaseModel):
    diagram_type: str
    title: Optional[str] = None
    mermaid_source: str
    node_count: int = 0
    edge_count: int = 0


class ExplanationArtifactsResponse(BaseModel):
    repository_summary: str
    architecture_summary: str
    dependency_explanation: str
    entrypoint_explanation: str
    module_explanations: dict[str, str] = Field(default_factory=dict)
    diagram_references: list[dict[str, Any]] = Field(default_factory=list)
    learning_notes: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    provider: Optional[str] = None
    model: Optional[str] = None


# ── Projects (MVP placeholder: 1 job == 1 project) ───────────────────────────


class ProjectListItem(BaseModel):
    project_id: str
    created_at: str
    state: str
    source_type: str


class ProjectListResponse(BaseModel):
    items: list[ProjectListItem]

