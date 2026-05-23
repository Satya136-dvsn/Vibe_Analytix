from __future__ import annotations

from app.interfaces import AnalysisResult, FileTreeNode, FunctionDef, ImportDef, ParsedFile
from app.knowledge import build_knowledge


def _empty_tree() -> FileTreeNode:
    return FileTreeNode(name="", path="", is_directory=True, children=[])


def test_knowledge_overview_and_indexing_is_deterministic() -> None:
    pf1 = ParsedFile(
        file_path="main.py",
        language="python",
        functions=[FunctionDef(name="f", qualified_name="f", start_line=1, end_line=2)],
        imports=[ImportDef(module="import requests")],
    )
    pf2 = ParsedFile(file_path="pkg/a.py", language="python", functions=[], imports=[ImportDef(module="import pkg.b")])
    analysis = AnalysisResult(
        file_tree=_empty_tree(),
        parsed_files=[pf1, pf2],
        dependency_graph={"pkg/a.py": ["pkg/b.py"], "main.py": []},
        circular_dependencies=[],
        external_dependencies={"requests": ["main.py"]},
        entry_points=["main.py"],
        cross_file_callees={},
    )

    k1 = build_knowledge(analysis)
    k2 = build_knowledge(analysis)

    assert k1.overview.total_files == 2
    assert k1.overview.languages["python"] == 2
    assert k1.overview.entry_points == ["main.py"]
    assert "requests" in k1.overview.external_dependencies
    assert "f" in k1.entity_index.functions_by_qualified_name
    assert k1.semantic_graph.nodes == k2.semantic_graph.nodes
    assert k1.semantic_graph.edges == k2.semantic_graph.edges


def test_knowledge_builder_handles_malformed_analysis_gracefully() -> None:
    analysis = AnalysisResult(
        file_tree=_empty_tree(),
        parsed_files=[],
        dependency_graph={},
        circular_dependencies=[],
        external_dependencies={},
        entry_points=[],
        cross_file_callees={},
    )
    k = build_knowledge(analysis)
    assert k.overview.total_files == 0
    assert k.semantic_graph.nodes == []
    assert k.semantic_graph.edges == []

