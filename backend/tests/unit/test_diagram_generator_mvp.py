from __future__ import annotations

from app.diagrams import generate_diagrams
from app.interfaces import AnalysisResult, DiagramType, FileTreeNode, FunctionDef, ImportDef, ParsedFile
from app.knowledge import build_knowledge


def _empty_tree() -> FileTreeNode:
    return FileTreeNode(name="", path="", is_directory=True, children=[])


def test_wave6_diagram_generation_is_deterministic() -> None:
    pf1 = ParsedFile(
        file_path="main.py",
        language="python",
        functions=[FunctionDef(name="f", qualified_name="f", start_line=1, end_line=2)],
        imports=[ImportDef(module="import requests")],
    )
    pf2 = ParsedFile(file_path="pkg/a.py", language="python", imports=[ImportDef(module="import pkg.b")])

    analysis = AnalysisResult(
        file_tree=_empty_tree(),
        parsed_files=[pf1, pf2],
        dependency_graph={"pkg/a.py": ["pkg/b.py"], "main.py": ["pkg/a.py"]},
        circular_dependencies=[],
        external_dependencies={"requests": ["main.py"]},
        entry_points=["main.py"],
        cross_file_callees={},
    )
    kp = build_knowledge(analysis)

    d1 = generate_diagrams(kp, analysis)
    d2 = generate_diagrams(kp, analysis)

    assert [d.diagram_type for d in d1] == [d.diagram_type for d in d2]
    assert [d.mermaid_source for d in d1] == [d.mermaid_source for d in d2]

    types = {d.diagram_type for d in d1}
    assert DiagramType.MODULE_DEPENDENCY in types
    assert DiagramType.FILE_HIERARCHY in types
    assert DiagramType.EXTERNAL_DEPENDENCY in types
    assert DiagramType.ENTRYPOINT_RELATIONSHIPS in types
    assert DiagramType.SEMANTIC_GRAPH in types

    for d in d1:
        assert d.mermaid_source.strip().startswith("flowchart ")
        assert d.is_valid_mermaid()


def test_wave6_diagram_generation_handles_empty_inputs_gracefully() -> None:
    analysis = AnalysisResult(
        file_tree=_empty_tree(),
        parsed_files=[],
        dependency_graph={},
        circular_dependencies=[],
        external_dependencies={},
        entry_points=[],
        cross_file_callees={},
    )
    kp = build_knowledge(analysis)

    diagrams = generate_diagrams(kp, analysis)
    assert len(diagrams) == 5
    for d in diagrams:
        assert d.is_valid_mermaid()

