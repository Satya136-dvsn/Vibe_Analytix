from __future__ import annotations

from app.analysis.engine import run_analysis_with_summary
from app.interfaces import FunctionDef, ImportDef, ParsedFile


def test_pass1_structure_entrypoints_and_stats() -> None:
    parsed_files = [
        ParsedFile(file_path="main.py", language="python", imports=[], functions=[], classes=[]),
        ParsedFile(
            file_path="pkg/mod.py",
            language="python",
            imports=[],
            functions=[FunctionDef(name="f", qualified_name="f", start_line=1, end_line=1)],
            classes=[],
        ),
        ParsedFile(file_path="web/index.ts", language="typescript", imports=[], functions=[], classes=[]),
    ]

    analysis, summary = run_analysis_with_summary(parsed_files)
    assert "main.py" in analysis.entry_points
    assert summary.stats.total_files == 3
    assert summary.stats.language_distribution["python"] == 2


def test_pass2_dependencies_python_internal_and_external() -> None:
    a = ParsedFile(
        file_path="pkg/a.py",
        language="python",
        imports=[ImportDef(module="from pkg import b")],
    )
    b = ParsedFile(
        file_path="pkg/b.py",
        language="python",
        imports=[ImportDef(module="import requests")],
    )

    analysis, summary = run_analysis_with_summary([a, b])
    assert analysis.dependency_graph["pkg/a.py"] == ["pkg/b.py"]
    assert "requests" in analysis.external_dependencies
    assert "requests" in summary.external_dependencies


def test_cycle_detection_is_resilient() -> None:
    a = ParsedFile(file_path="a.py", language="python", imports=[ImportDef(module="import b")])
    b = ParsedFile(file_path="b.py", language="python", imports=[ImportDef(module="import a")])
    analysis, summary = run_analysis_with_summary([a, b])
    assert summary.circular_dependency_count >= 1
    assert len(analysis.circular_dependencies) >= 1

