from __future__ import annotations

from app.explanations.types import DiagramFacts, ExplanationContext, ExplanationLimits, ModuleFacts, RepoFacts
from app.interfaces import AnalysisResult, Diagram, DiagramType
from app.knowledge.types import KnowledgePack


def _norm_path(path: str) -> str:
    return (path or "").replace("\\", "/").lstrip("./")


def _truncate_list(items: list[str], *, limit: int) -> list[str]:
    # deterministic: preserve first N in sorted order
    return sorted(dict.fromkeys(items))[: max(0, limit)]


def truncate_mermaid_preview(
    mermaid_source: str,
    *,
    max_lines: int,
    max_chars: int,
) -> str:
    """
    Deterministically truncate Mermaid source for prompts/UI previews.
    Never include the full diagram by default.
    """
    src = (mermaid_source or "").strip("\n")
    lines = src.splitlines()
    truncated = False

    if len(lines) > max_lines:
        lines = lines[:max_lines]
        truncated = True

    preview = "\n".join(lines)
    if len(preview) > max_chars:
        preview = preview[:max_chars]
        truncated = True

    if truncated:
        preview = preview.rstrip() + "\n%% ... truncated for size limits\n"
    return preview + ("\n" if not preview.endswith("\n") else "")


def build_explanation_context(
    knowledge: KnowledgePack,
    analysis: AnalysisResult,
    diagrams: list[Diagram],
    *,
    limits: ExplanationLimits,
    repo_tier: str | None = None,
    total_loc: int | None = None,
) -> ExplanationContext:
    warnings: list[str] = []

    # Repo facts
    overview = knowledge.overview
    repo = RepoFacts(
        total_files=int(getattr(overview, "total_files", 0) or 0),
        languages=dict(getattr(overview, "languages", {}) or {}),
        entry_points=_truncate_list(list(getattr(overview, "entry_points", []) or []), limit=limits.max_list_items),
        external_dependencies=_truncate_list(
            list(getattr(overview, "external_dependencies", []) or []), limit=limits.max_list_items
        ),
        circular_dependency_count=int(getattr(overview, "circular_dependency_count", 0) or 0),
        repo_tier=repo_tier,
        total_loc=total_loc,
    )

    # Module facts
    mr = knowledge.module_relationships
    module_to_files = dict(getattr(mr, "module_to_files", {}) or {})
    module_dep_graph = dict(getattr(mr, "module_dependency_graph", {}) or {})

    # Incoming deps (invert)
    incoming: dict[str, set[str]] = {}
    for src, tgts in module_dep_graph.items():
        for t in tgts or []:
            incoming.setdefault(t, set()).add(src)

    # External deps used per module (via analysis.external_dependencies package->files)
    external_map = analysis.external_dependencies or {}
    file_to_pkgs: dict[str, set[str]] = {}
    for pkg, files in external_map.items():
        for f in files or []:
            file_to_pkgs.setdefault(_norm_path(f), set()).add(pkg)

    modules_sorted = sorted(module_to_files.keys())
    if len(modules_sorted) > limits.max_modules_explained:
        warnings.append(
            f"Module explanations truncated: showing {limits.max_modules_explained} of {len(modules_sorted)} modules."
        )
        modules_sorted = modules_sorted[: limits.max_modules_explained]

    module_facts: list[ModuleFacts] = []
    for m in modules_sorted:
        files = [_norm_path(p) for p in (module_to_files.get(m) or [])]
        files = _truncate_list(files, limit=limits.max_files_per_module)

        outgoing = _truncate_list(list(module_dep_graph.get(m, []) or []), limit=limits.max_list_items)
        inc = _truncate_list(list(incoming.get(m, set()) or []), limit=limits.max_list_items)

        ext_pkgs: set[str] = set()
        for f in files:
            ext_pkgs |= file_to_pkgs.get(f, set())
        ext_used = _truncate_list(list(ext_pkgs), limit=limits.max_list_items)

        module_facts.append(
            ModuleFacts(
                module_path=m,
                files=files,
                outgoing_module_deps=outgoing,
                incoming_module_deps=inc,
                external_deps_used=ext_used,
            )
        )

    # Diagram facts (preview only)
    diagram_facts: list[DiagramFacts] = []
    for d in sorted(diagrams or [], key=lambda x: (str(x.diagram_type), x.title or "")):
        try:
            dt = d.diagram_type if isinstance(d.diagram_type, DiagramType) else DiagramType(str(d.diagram_type))
        except Exception:
            warnings.append(f"Unknown diagram_type encountered: {d.diagram_type!r}")
            continue

        preview = truncate_mermaid_preview(
            d.mermaid_source or "",
            max_lines=limits.mermaid_preview_max_lines,
            max_chars=limits.mermaid_preview_max_chars,
        )
        diagram_facts.append(DiagramFacts(diagram_type=dt, title=d.title or dt.value, mermaid_preview=preview))

    # Malformed data resilience
    if not module_facts:
        warnings.append("No modules were detected in deterministic module relationships.")
    if not diagram_facts:
        warnings.append("No diagrams provided to the Explanation Engine.")

    return ExplanationContext(repo=repo, modules=module_facts, diagrams=diagram_facts, warnings=warnings)
