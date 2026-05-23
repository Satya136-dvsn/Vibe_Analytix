from __future__ import annotations

from app.analysis.pass1_structure import run_pass1_structure
from app.analysis.pass2_dependencies import run_pass2_dependencies
from app.analysis.pass3_semantic import run_pass3_semantic
from app.analysis.types import AnalysisSummary
from app.interfaces import AnalysisResult, ParsedFile


def run_analysis(parsed_files: list[ParsedFile]) -> AnalysisResult:
    """
    Orchestrate the 3-pass MVP analysis.
    Consumes ParsedFile objects ONLY (no source reads).
    """
    pass1 = run_pass1_structure(parsed_files)
    pass2 = run_pass2_dependencies(parsed_files)
    # pass3 prepares an analysis summary, not required for AnalysisResult
    _ = run_pass3_semantic(pass1, pass2)

    return AnalysisResult(
        file_tree=pass1.file_tree,
        parsed_files=parsed_files,
        dependency_graph=pass2.dependency_graph,
        circular_dependencies=pass2.circular_dependencies,
        external_dependencies=pass2.external_dependencies,
        entry_points=pass1.entry_points,
        cross_file_callees={},  # intentionally empty in MVP
    )


def run_analysis_with_summary(parsed_files: list[ParsedFile]) -> tuple[AnalysisResult, AnalysisSummary]:
    pass1 = run_pass1_structure(parsed_files)
    pass2 = run_pass2_dependencies(parsed_files)
    pass3 = run_pass3_semantic(pass1, pass2)
    return (
        AnalysisResult(
            file_tree=pass1.file_tree,
            parsed_files=parsed_files,
            dependency_graph=pass2.dependency_graph,
            circular_dependencies=pass2.circular_dependencies,
            external_dependencies=pass2.external_dependencies,
            entry_points=pass1.entry_points,
            cross_file_callees={},
        ),
        pass3.summary,
    )

