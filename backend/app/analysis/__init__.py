"""
app/analysis package
====================
Wave 3 (MVP): deterministic, resilient analysis engine.

Passes:
  - pass1_structure: file tree + repo stats + entry points
  - pass2_dependencies: internal/external dependencies + cycles
  - pass3_semantic: lightweight normalization/aggregation (no deep inference)

Entry points:
  - run_analysis(parsed_files) -> AnalysisResult
  - run_analysis_with_summary(parsed_files) -> tuple[AnalysisResult, AnalysisSummary]
"""

from .engine import run_analysis, run_analysis_with_summary
from .types import AnalysisSummary

__all__ = ["run_analysis", "run_analysis_with_summary", "AnalysisSummary"]

