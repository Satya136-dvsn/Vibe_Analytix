from __future__ import annotations

import os

from app.interfaces import AnalysisResult, ParsedFile
from app.knowledge.types import (
    EdgeType,
    EntityIndex,
    EntityLocation,
    KnowledgePack,
    ModuleRelationships,
    NodeType,
    RepoOverview,
    SemanticEdge,
    SemanticGraph,
    SemanticNode,
)


def _norm_path(path: str) -> str:
    return path.replace("\\", "/").lstrip("./")


def _top_module(path: str) -> str:
    p = _norm_path(path)
    if not p or "/" not in p:
        return "."
    return p.split("/", 1)[0] or "."


def _node_id(prefix: str, value: str) -> str:
    # deterministic, stable id suitable for diagrams and UI references
    v = value.lower().replace("\\", "/")
    v = "".join(ch if ch.isalnum() or ch in ("_", "/") else "_" for ch in v)
    v = v.replace("/", "_")
    return f"{prefix}_{v}"


def build_knowledge(analysis: AnalysisResult) -> KnowledgePack:
    """
    Build deterministic, lightweight knowledge structures from AnalysisResult only.
    No file reads, no parsing, no LLM calls.
    """
    parsed_files: list[ParsedFile] = list(analysis.parsed_files or [])
    dep_graph = analysis.dependency_graph or {}
    external = analysis.external_dependencies or {}

    # Overview (language distribution from ParsedFiles)
    languages: dict[str, int] = {}
    files_by_language: dict[str, list[str]] = {}
    for pf in parsed_files:
        lang = pf.language or "unknown"
        languages[lang] = languages.get(lang, 0) + 1
        files_by_language.setdefault(lang, []).append(_norm_path(pf.file_path))

    for lang in files_by_language:
        files_by_language[lang] = sorted(set(files_by_language[lang]))

    entry_points = sorted(set(_norm_path(p) for p in (analysis.entry_points or [])))
    external_pkgs = sorted(external.keys())
    circular_count = len(analysis.circular_dependencies or [])

    overview = RepoOverview(
        total_files=len(parsed_files),
        languages={k: languages[k] for k in sorted(languages)},
        entry_points=entry_points,
        external_dependencies=external_pkgs,
        circular_dependency_count=circular_count,
    )

    # Entity index
    idx = EntityIndex(files_by_language=files_by_language)
    for pf in parsed_files:
        file_path = _norm_path(pf.file_path)
        for fn in pf.functions or []:
            qn = fn.qualified_name or fn.name
            if not qn:
                continue
            idx.functions_by_qualified_name.setdefault(
                qn,
                EntityLocation(file_path=file_path, start_line=getattr(fn, "start_line", None), end_line=getattr(fn, "end_line", None)),
            )
        for cl in pf.classes or []:
            qn = cl.qualified_name or cl.name
            if not qn:
                continue
            idx.classes_by_qualified_name.setdefault(
                qn,
                EntityLocation(file_path=file_path, start_line=getattr(cl, "start_line", None), end_line=getattr(cl, "end_line", None)),
            )

    # Module relationships
    module_to_files: dict[str, set[str]] = {}
    for pf in parsed_files:
        module_to_files.setdefault(_top_module(pf.file_path), set()).add(_norm_path(pf.file_path))
    module_to_files_sorted = {m: sorted(v) for m, v in sorted(module_to_files.items(), key=lambda kv: kv[0])}

    module_deps: dict[str, set[str]] = {}
    for src, tgts in dep_graph.items():
        src_mod = _top_module(src)
        for t in tgts or []:
            tgt_mod = _top_module(t)
            if src_mod == tgt_mod:
                continue
            module_deps.setdefault(src_mod, set()).add(tgt_mod)
    module_deps_sorted = {m: sorted(v) for m, v in sorted(module_deps.items(), key=lambda kv: kv[0])}

    module_relationships = ModuleRelationships(
        module_to_files=module_to_files_sorted,
        module_dependency_graph=module_deps_sorted,
    )

    # Semantic graph (lightweight, deterministic)
    g = SemanticGraph()

    # Module nodes
    for module_name in sorted(module_relationships.module_to_files.keys()):
        g.nodes.append(
            SemanticNode(
                id=_node_id("module", module_name),
                node_type=NodeType.MODULE,
                label=module_name,
            )
        )

    # File nodes + contains edges module->file
    for module_name, files in module_relationships.module_to_files.items():
        mod_id = _node_id("module", module_name)
        for f in files:
            file_id = _node_id("file", f)
            g.nodes.append(
                SemanticNode(
                    id=file_id,
                    node_type=NodeType.FILE,
                    label=os.path.basename(f) or f,
                    metadata={"path": f, "module": module_name},
                )
            )
            g.edges.append(SemanticEdge(source=mod_id, target=file_id, edge_type=EdgeType.CONTAINS))

    # File->file deps + module->module deps
    for src, tgts in dep_graph.items():
        src_n = _node_id("file", _norm_path(src))
        for t in tgts or []:
            tgt_n = _node_id("file", _norm_path(t))
            g.edges.append(SemanticEdge(source=src_n, target=tgt_n, edge_type=EdgeType.DEPENDS_ON))

    for src_mod, tgt_mods in module_relationships.module_dependency_graph.items():
        src_n = _node_id("module", src_mod)
        for tmod in tgt_mods:
            tgt_n = _node_id("module", tmod)
            g.edges.append(SemanticEdge(source=src_n, target=tgt_n, edge_type=EdgeType.DEPENDS_ON))

    # Entities: file contains function/class
    for qn, loc in sorted(idx.functions_by_qualified_name.items(), key=lambda kv: kv[0]):
        fn_id = _node_id("fn", qn)
        file_id = _node_id("file", loc.file_path)
        g.nodes.append(
            SemanticNode(
                id=fn_id,
                node_type=NodeType.FUNCTION,
                label=qn,
                metadata={"file_path": loc.file_path, "start_line": loc.start_line, "end_line": loc.end_line},
            )
        )
        g.edges.append(SemanticEdge(source=file_id, target=fn_id, edge_type=EdgeType.CONTAINS))

    for qn, loc in sorted(idx.classes_by_qualified_name.items(), key=lambda kv: kv[0]):
        cl_id = _node_id("class", qn)
        file_id = _node_id("file", loc.file_path)
        g.nodes.append(
            SemanticNode(
                id=cl_id,
                node_type=NodeType.CLASS,
                label=qn,
                metadata={"file_path": loc.file_path, "start_line": loc.start_line, "end_line": loc.end_line},
            )
        )
        g.edges.append(SemanticEdge(source=file_id, target=cl_id, edge_type=EdgeType.CONTAINS))

    # External deps nodes + edges file->external
    for pkg, files in sorted(external.items(), key=lambda kv: kv[0]):
        ext_id = _node_id("ext", pkg)
        g.nodes.append(SemanticNode(id=ext_id, node_type=NodeType.EXTERNAL, label=pkg))
        for f in sorted(set(_norm_path(x) for x in (files or []))):
            file_id = _node_id("file", f)
            g.edges.append(SemanticEdge(source=file_id, target=ext_id, edge_type=EdgeType.IMPORTS_EXTERNAL))

    g.sort_deterministic()

    return KnowledgePack(
        overview=overview,
        entity_index=idx,
        module_relationships=module_relationships,
        semantic_graph=g,
    )

