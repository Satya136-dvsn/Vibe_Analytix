from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class RepoStatistics:
    total_files: int = 0
    total_functions: int = 0
    total_classes: int = 0
    total_imports: int = 0
    total_parse_errors: int = 0
    file_extensions: dict[str, int] = field(default_factory=dict)
    language_distribution: dict[str, int] = field(default_factory=dict)


@dataclass
class AnalysisSummary:
    """
    Compact, deterministic summary of analysis outputs.
    Kept separate from app.interfaces.AnalysisResult to avoid churn.
    """

    stats: RepoStatistics
    entry_points: list[str]
    external_dependencies: list[str]
    circular_dependency_count: int
    module_dependency_graph: dict[str, list[str]] = field(default_factory=dict)

