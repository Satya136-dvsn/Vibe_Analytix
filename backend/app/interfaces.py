"""
app/interfaces.py — VibeAnalytix v2 Shared Data Interfaces
===========================================================
All shared Python dataclasses used across every pipeline stage.
These are the canonical data contracts — no stage may define its own
parallel structures; it must use or extend these.

Mapping:
  IngestionResult    ← design §2.2 (Ingestion Service)
  ParsedFile         ← design §2.3 (Parser)
  FunctionDef        ← design §2.3
  ClassDef           ← design §2.3
  ImportDef          ← design §2.3
  VarDef             ← design §2.3
  FileTreeNode       ← design §2.3
  AnalysisResult     ← design §2.4 (Analysis Engine)
  KnowledgeGraph     ← design §2.5 (Knowledge Builder)
  FunctionSummary    ← design §2.5
  FileSummary        ← design §2.5
  ModuleSummary      ← design §2.5
  ProjectSummary     ← design §2.5
  Diagram            ← design §2.6 (Diagram Generator)
  DiagramNode        ← design §2.6
  DiagramEdge        ← design §2.6
  ExplanationSet     ← design §2.7 (Explanation Engine)
  JobStatus          ← design §2.8 (Job Status)
  TenantUsage        ← design §3.2 (Multi-tenancy)
  ModelConfig        ← design §2.9 (LLM Backend)
  Repository_Tier    ← design §2.10 (Adaptive Analysis)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


# ═══════════════════════════════════════════════════════════════════════════════
# Enumerations
# ═══════════════════════════════════════════════════════════════════════════════

class Repository_Tier(str, Enum):
    """
    Tier classification based on total lines of code.
    Drives chunking strategy, diagram generation, and queue priority.
    Requirement: 28.1, 28.4, 28.5, 28.7
    """
    SMALL = "small"       # < 10k LOC  — function-level summarisation
    MEDIUM = "medium"     # 10k–50k    — file-level summarisation
    LARGE = "large"       # 50k–200k   — module-level summarisation
    OVERSIZED = "oversized"  # > 200k  — top-level only; user notified before processing


class SourceType(str, Enum):
    """Input modality for a job. Requirement: 1.1, 2.1, 14.1"""
    GITHUB = "github"
    ZIP = "zip"
    FILE = "file"


class JobState(str, Enum):
    """
    FSM states for a pipeline job.
    Terminal states: COMPLETED, FAILED, CANCELLED.
    Requirement: design §2.8, Property 15
    """
    QUEUED = "queued"
    INGESTING = "ingesting"
    PARSING = "parsing"
    ANALYSING = "analysing"
    BUILDING_KNOWLEDGE = "building_knowledge"
    GENERATING_DIAGRAMS = "generating_diagrams"
    EXPLAINING = "explaining"
    CLEANING_UP = "cleaning_up"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class DiagramType(str, Enum):
    """
    Mermaid diagram varieties (Wave 6 MVP = deterministic only).

    Notes:
    - These are stored as strings in the DB (no enum constraint), so adding new
      values is backward compatible.
    - Diagram generation MUST be deterministic and MUST NOT re-read source code
      or invoke LLMs (Wave 6 constraints).
    """

    # Wave 6 (deterministic MVP)
    MODULE_DEPENDENCY = "module_dependency"
    FILE_HIERARCHY = "file_hierarchy"
    EXTERNAL_DEPENDENCY = "external_dependency"
    ENTRYPOINT_RELATIONSHIPS = "entrypoint_relationships"
    SEMANTIC_GRAPH = "semantic_graph"

    # Legacy / reserved for later waves (kept to avoid churn in downstream docs)
    ARCHITECTURE = "architecture"
    DEPENDENCY = "dependency"
    CALL_FLOW = "call_flow"
    CLASS_RELATIONSHIPS = "class_relationships"


class TenantTier(str, Enum):
    """Billing tier. Requirement: 21.x, 23.x"""
    GUEST = "guest"
    FREE = "free"
    PREMIUM = "premium"


# ═══════════════════════════════════════════════════════════════════════════════
# Ingestion Layer
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class IngestionResult:
    """
    Metadata produced after successfully ingesting a repository.
    Stored in job metadata; never stored as raw source code in the DB.
    Requirement: 1.5, 33.1
    """
    source_type: SourceType
    temp_dir: str                          # absolute path to isolated temp dir
    fingerprint: str                       # SHA-256 (ZIP/file) or HEAD commit SHA (GitHub)
    total_size_bytes: int
    file_count: int
    repo_tier: Repository_Tier
    total_loc: int
    repo_url: Optional[str] = None         # set for GITHUB source
    original_filename: Optional[str] = None  # set for ZIP / FILE source


# ═══════════════════════════════════════════════════════════════════════════════
# Parser Layer
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class ImportDef:
    """A single import / require statement extracted from an AST."""
    module: str
    alias: Optional[str] = None
    is_external: bool = False
    line_number: int = 0


@dataclass
class VarDef:
    """A top-level variable / constant declaration."""
    name: str
    type_annotation: Optional[str] = None
    line_number: int = 0


@dataclass
class FunctionDef:
    """
    A function or method extracted from a file's AST.
    Requirement: 4.1, 4.2
    """
    name: str
    qualified_name: str                    # e.g. "MyClass.my_method"
    start_line: int
    end_line: int
    parameters: list[str] = field(default_factory=list)
    return_type: Optional[str] = None
    docstring: Optional[str] = None
    is_async: bool = False
    is_method: bool = False
    decorators: list[str] = field(default_factory=list)

    @property
    def line_count(self) -> int:
        return max(0, self.end_line - self.start_line + 1)


@dataclass
class ClassDef:
    """A class definition extracted from a file's AST. Requirement: 4.2"""
    name: str
    qualified_name: str
    start_line: int
    end_line: int
    bases: list[str] = field(default_factory=list)
    methods: list[FunctionDef] = field(default_factory=list)
    docstring: Optional[str] = None
    decorators: list[str] = field(default_factory=list)


@dataclass
class ParsedFile:
    """
    All structural information extracted from a single source file.
    Requirement: 4.1–4.5
    Property 5: FileTree completeness; Property 7: AST Extraction Completeness.
    """
    file_path: str                         # relative to repo root
    language: str                          # e.g. "python", "typescript"
    functions: list[FunctionDef] = field(default_factory=list)
    classes: list[ClassDef] = field(default_factory=list)
    imports: list[ImportDef] = field(default_factory=list)
    top_level_vars: list[VarDef] = field(default_factory=list)
    parse_errors: list[str] = field(default_factory=list)
    total_lines: int = 0
    is_entry_point: bool = False

    @property
    def parsed_successfully(self) -> bool:
        return len(self.parse_errors) == 0


@dataclass
class FileTreeNode:
    """
    A node in the hierarchical file/directory tree.
    Requirement: 3.2; Property 5: File Tree Completeness.
    """
    name: str
    path: str                              # relative to repo root
    is_directory: bool
    language: Optional[str] = None         # only for files
    children: list["FileTreeNode"] = field(default_factory=list)
    size_bytes: int = 0


# ═══════════════════════════════════════════════════════════════════════════════
# Analysis Layer
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class AnalysisResult:
    """
    Output of the 3-pass analysis engine.
    Requirement: 5.1–5.5
    Property 9: Dependency Graph Completeness; Property 10: Circular Deps.
    """
    file_tree: FileTreeNode
    parsed_files: list[ParsedFile]
    dependency_graph: dict[str, list[str]]     # file_path → [imported_file_paths]
    circular_dependencies: list[list[str]]      # list of cycles (each cycle is a list of paths)
    external_dependencies: dict[str, list[str]] # package_name → [files that import it]
    entry_points: list[str]                     # file paths of detected entry points
    cross_file_callees: dict[str, list[str]] = field(default_factory=dict)
    # function qualified_name → [callee qualified_names across files]

    @property
    def total_files(self) -> int:
        return len(self.parsed_files)

    @property
    def successfully_parsed_files(self) -> int:
        return sum(1 for f in self.parsed_files if f.parsed_successfully)

    @property
    def parse_failure_rate(self) -> float:
        if self.total_files == 0:
            return 0.0
        return 1.0 - (self.successfully_parsed_files / self.total_files)


# ═══════════════════════════════════════════════════════════════════════════════
# Knowledge Builder Layer
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class FunctionSummary:
    """
    LLM-generated summary for a single function.
    Requirement: 6.2; Property 13: Knowledge Hierarchy Completeness.
    """
    function_qualified_name: str
    file_path: str
    summary: str
    embedding: Optional[list[float]] = None   # pgvector (Advanced Phase)


@dataclass
class FileSummary:
    """LLM-generated summary for a single file. Requirement: 6.3"""
    file_path: str
    summary: str
    function_summaries: list[FunctionSummary] = field(default_factory=list)
    key_concepts: list[str] = field(default_factory=list)


@dataclass
class ModuleSummary:
    """LLM-generated summary for a directory/module. Requirement: 6.4"""
    module_path: str
    summary: str
    file_summaries: list[FileSummary] = field(default_factory=list)


@dataclass
class ProjectSummary:
    """
    Top-level project understanding.
    Includes execution flow narrative and architecture overview.
    Requirement: 6.5
    """
    overview: str
    tech_stack: list[str]
    architecture_description: str
    key_patterns: list[str]
    module_summaries: list[ModuleSummary] = field(default_factory=list)


@dataclass
class KnowledgeGraph:
    """
    Hierarchical knowledge structure: function → file → module → project.
    Requirement: 6.1–6.5; Property 13: Hierarchy Completeness.
    """
    repo_tier: Repository_Tier
    project_summary: ProjectSummary
    module_summaries: list[ModuleSummary] = field(default_factory=list)
    file_summaries: list[FileSummary] = field(default_factory=list)
    function_summaries: list[FunctionSummary] = field(default_factory=list)


# ═══════════════════════════════════════════════════════════════════════════════
# Diagram Generator Layer
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class DiagramNode:
    """A node in a Mermaid diagram. Requirement: 7.1"""
    id: str
    label: str
    node_type: str = "default"             # "module", "file", "function", "class", "external"
    metadata: dict = field(default_factory=dict)


@dataclass
class DiagramEdge:
    """A directed edge in a Mermaid diagram. Requirement: 7.1"""
    source_id: str
    target_id: str
    label: Optional[str] = None
    edge_type: str = "default"             # "imports", "calls", "inherits", "composes"


@dataclass
class Diagram:
    """
    A single Mermaid diagram with its raw source and metadata.
    Requirement: 7.1–7.5; Property 19: Mermaid Serialization Validity.
    """
    diagram_type: DiagramType
    mermaid_source: str
    nodes: list[DiagramNode] = field(default_factory=list)
    edges: list[DiagramEdge] = field(default_factory=list)
    title: Optional[str] = None

    def is_valid_mermaid(self) -> bool:
        """Basic structural validation — starts with a graph/diagram declaration."""
        stripped = self.mermaid_source.strip()
        valid_starts = ("graph ", "flowchart ", "classDiagram", "sequenceDiagram", "erDiagram")
        return any(stripped.startswith(s) for s in valid_starts)


# ═══════════════════════════════════════════════════════════════════════════════
# Explanation Engine Layer
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class DiagramReference:
    """
    A lightweight, frontend-friendly reference to an already-generated diagram.

    The preview is intentionally truncated to enforce token/privacy limits and to
    keep API payloads bounded.
    """

    diagram_type: DiagramType
    title: str
    mermaid_preview: str
    notes: str = ""


@dataclass
class ExplanationArtifacts:
    """
    Structured, reusable explanation outputs (Wave 7 MVP).

    Design goals:
    - Suitable for frontend rendering (sectioned strings)
    - Suitable for markdown export (already markdown-ish)
    - Suitable for API responses (JSON-serializable dataclass)
    - Deterministic orchestration (content grounded in deterministic inputs)

    Note: the exact text is produced by the LLM backend (mock/ollama), but the
    orchestration and included facts are deterministic.
    """

    repository_summary: str
    architecture_summary: str
    dependency_explanation: str
    entrypoint_explanation: str
    module_explanations: dict[str, str] = field(default_factory=dict)  # module_path -> markdown
    diagram_references: list[DiagramReference] = field(default_factory=list)
    learning_notes: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    provider: str | None = None
    model: str | None = None


@dataclass
class ExplanationSet:
    """
    The full output of the Explanation Engine for a job.
    Requirement: 8.1–8.5; Property 23: Per-File Explanation Completeness.
    """
    project_overview: str
    execution_flow_narrative: str
    file_explanations: dict[str, str]      # file_path → explanation text
    diagrams: list[Diagram] = field(default_factory=list)


# ═══════════════════════════════════════════════════════════════════════════════
# Job Status Layer
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class StageProgress:
    """Progress of a single pipeline stage."""
    stage: str
    state: str                             # "pending", "running", "completed", "failed"
    started_at: Optional[str] = None       # ISO 8601
    completed_at: Optional[str] = None
    error_message: Optional[str] = None


@dataclass
class JobStatus:
    """
    Real-time job progress; returned by GET /api/v1/jobs/{id}/status.
    Requirement: 19.1–19.5; Property 15: Job Status Shape.
    """
    job_id: str
    state: JobState
    tenant_id: str
    source_type: SourceType
    created_at: str                        # ISO 8601
    updated_at: str
    stages: list[StageProgress] = field(default_factory=list)
    repo_tier: Optional[Repository_Tier] = None
    total_loc: Optional[int] = None
    error_message: Optional[str] = None
    has_partial_results: bool = False


# ═══════════════════════════════════════════════════════════════════════════════
# Multi-Tenancy Layer
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class TenantUsage:
    """
    Current usage stats for a tenant.
    Requirement: 21.x, 23.x; Property 26: Tenant Isolation.
    """
    tenant_id: str
    tier: TenantTier
    jobs_today: int
    daily_limit: int
    storage_used_bytes: int
    storage_quota_bytes: int

    @property
    def jobs_remaining_today(self) -> int:
        return max(0, self.daily_limit - self.jobs_today)

    @property
    def storage_used_percent(self) -> float:
        if self.storage_quota_bytes == 0:
            return 100.0
        return (self.storage_used_bytes / self.storage_quota_bytes) * 100.0


# ═══════════════════════════════════════════════════════════════════════════════
# LLM Backend Layer
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class ModelConfig:
    """
    Configuration for a single LLM inference call.
    Requirement: 15.1–15.8
    """
    model_name: str
    max_tokens: int
    temperature: float = 0.2
    task_type: str = "general"             # "summarize", "explain", "diagram", "general"
    provider: str = "ollama"               # "ollama", "huggingface", "mock"
    timeout_seconds: int = 60
