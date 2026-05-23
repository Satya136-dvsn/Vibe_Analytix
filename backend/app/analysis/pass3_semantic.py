from __future__ import annotations

from dataclasses import dataclass

from app.analysis.pass1_structure import Pass1Result
from app.analysis.pass2_dependencies import Pass2Result
from app.analysis.types import AnalysisSummary, RepoStatistics


@dataclass
class Pass3Result:
    summary: AnalysisSummary


def _sorted_stats(stats: RepoStatistics) -> RepoStatistics:
    stats.file_extensions = {k: stats.file_extensions[k] for k in sorted(stats.file_extensions)}
    stats.language_distribution = {
        k: stats.language_distribution[k] for k in sorted(stats.language_distribution)
    }
    return stats


def run_pass3_semantic(pass1: Pass1Result, pass2: Pass2Result) -> Pass3Result:
    """
    Intentionally lightweight (MVP):
    - normalize/dedupe/sort
    - prepare a compact analysis summary for downstream components
    No deep semantic inference.
    """
    stats = _sorted_stats(pass1.stats)
    entry_points = sorted(set(pass1.entry_points))
    external_pkgs = sorted(pass2.external_dependencies.keys())

    summary = AnalysisSummary(
        stats=stats,
        entry_points=entry_points,
        external_dependencies=external_pkgs,
        circular_dependency_count=len(pass2.circular_dependencies),
        module_dependency_graph=pass2.module_dependency_graph,
    )
    return Pass3Result(summary=summary)

