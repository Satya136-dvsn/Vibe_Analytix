from __future__ import annotations

from app.diagrams import generate_diagrams
from app.explanations import generate_explanations
from app.explanations.context import build_explanation_context
from app.explanations.context import truncate_mermaid_preview
from app.explanations.prompts import build_repository_overview_prompt
from app.explanations.types import ExplanationLimits
from app.interfaces import AnalysisResult, FileTreeNode, FunctionDef, ImportDef, ParsedFile
from app.knowledge import build_knowledge
from app.llm.backend import LLMBackend
from app.llm.providers import MockLLMProvider


def _empty_tree() -> FileTreeNode:
    return FileTreeNode(name="", path="", is_directory=True, children=[])


def test_prompt_never_includes_full_mermaid_by_default() -> None:
    long_mermaid = "flowchart TB\n" + "\n".join([f"A{i}-->B{i}" for i in range(500)])
    preview = truncate_mermaid_preview(long_mermaid, max_lines=20, max_chars=500)
    assert "truncated" in preview.lower()
    assert len(preview.splitlines()) <= 25  # includes truncation comment


def test_explanation_prompt_is_deterministic_and_bounded() -> None:
    pf = ParsedFile(
        file_path="main.py",
        language="python",
        functions=[FunctionDef(name="f", qualified_name="f", start_line=1, end_line=2)],
        imports=[ImportDef(module="import requests")],
    )
    analysis = AnalysisResult(
        file_tree=_empty_tree(),
        parsed_files=[pf],
        dependency_graph={"main.py": []},
        circular_dependencies=[],
        external_dependencies={"requests": ["main.py"]},
        entry_points=["main.py"],
        cross_file_callees={},
    )
    kp = build_knowledge(analysis)
    diagrams = generate_diagrams(kp, analysis)

    limits = ExplanationLimits(max_prompt_chars=3000, mermaid_preview_max_lines=20, mermaid_preview_max_chars=500)
    ctx = build_explanation_context(kp, analysis, diagrams, limits=limits)
    ctx_prompt_1 = build_repository_overview_prompt(ctx, limits=limits)
    ctx_prompt_2 = build_repository_overview_prompt(ctx, limits=limits)
    assert ctx_prompt_1 == ctx_prompt_2
    assert len(ctx_prompt_1) <= limits.max_prompt_chars + 64  # allow truncation marker


def test_explanation_engine_integrates_with_mock_provider_deterministically() -> None:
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
    diagrams = generate_diagrams(kp, analysis)

    backend = LLMBackend(provider=MockLLMProvider())
    out1 = generate_explanations(kp, analysis, diagrams, llm_backend=backend)
    out2 = generate_explanations(kp, analysis, diagrams, llm_backend=backend)

    assert out1.repository_summary == out2.repository_summary
    assert out1.architecture_summary == out2.architecture_summary
    assert out1.dependency_explanation == out2.dependency_explanation
    assert out1.entrypoint_explanation == out2.entrypoint_explanation
    assert out1.module_explanations == out2.module_explanations
    assert [d.diagram_type for d in out1.diagram_references] == [d.diagram_type for d in out2.diagram_references]


def test_explanation_engine_handles_malformed_inputs_gracefully() -> None:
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
    backend = LLMBackend(provider=MockLLMProvider())
    out = generate_explanations(kp, analysis, diagrams=[], llm_backend=backend)
    assert out.repository_summary
    assert out.warnings  # should mention missing modules/diagrams
