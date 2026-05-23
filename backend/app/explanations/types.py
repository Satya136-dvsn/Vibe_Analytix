from __future__ import annotations

from dataclasses import dataclass, field

from app.interfaces import Diagram, DiagramType


@dataclass(frozen=True)
class ExplanationLimits:
    """
    Hard bounds for prompt/context generation.
    These limits exist to enforce:
    - token control
    - privacy (no raw source)
    - deterministic behavior
    - API/frontend efficiency
    """

    max_prompt_chars: int = 14_000
    max_list_items: int = 50
    max_files_per_module: int = 20
    max_modules_explained: int = 50
    mermaid_preview_max_lines: int = 80
    mermaid_preview_max_chars: int = 6_000


@dataclass(frozen=True)
class RepoFacts:
    total_files: int
    languages: dict[str, int]
    entry_points: list[str]
    external_dependencies: list[str]
    circular_dependency_count: int
    repo_tier: str | None = None
    total_loc: int | None = None


@dataclass(frozen=True)
class ModuleFacts:
    module_path: str
    files: list[str] = field(default_factory=list)
    outgoing_module_deps: list[str] = field(default_factory=list)
    incoming_module_deps: list[str] = field(default_factory=list)
    external_deps_used: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class DiagramFacts:
    diagram_type: DiagramType
    title: str
    mermaid_preview: str


@dataclass(frozen=True)
class ExplanationContext:
    repo: RepoFacts
    modules: list[ModuleFacts]
    diagrams: list[DiagramFacts]
    warnings: list[str] = field(default_factory=list)

