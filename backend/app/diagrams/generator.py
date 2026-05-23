from __future__ import annotations

from collections.abc import Iterable

from app.interfaces import AnalysisResult, Diagram, DiagramEdge, DiagramNode, DiagramType, FileTreeNode
from app.knowledge.types import EdgeType, KnowledgePack, NodeType, SemanticEdge, SemanticNode


def _norm_path(path: str) -> str:
    return (path or "").replace("\\", "/").lstrip("./")


def _mermaid_id(prefix: str, value: str) -> str:
    """
    Generate deterministic Mermaid-safe IDs.

    Mermaid IDs must be alphanumeric / underscore for maximum compatibility
    across Mermaid renderers.
    """
    v = (value or "").lower().replace("\\", "/")
    v = "".join(ch if ch.isalnum() or ch in ("_", "/") else "_" for ch in v)
    v = v.replace("/", "_")
    v = v.strip("_") or "root"
    return f"{prefix}_{v}"


def _escape_label(label: str) -> str:
    """
    Escape label for Mermaid node text.

    Mermaid is tolerant, but quotes/brackets can break parsing. We keep labels
    readable and deterministic.
    """
    s = (label or "").strip()
    s = s.replace('"', "'")
    s = s.replace("[", "(").replace("]", ")")
    s = s.replace("{", "(").replace("}", ")")
    return s


def _edge_line(src_id: str, tgt_id: str, label: str | None = None) -> str:
    if label:
        lbl = _escape_label(label)
        return f"    {src_id} -->|{lbl}| {tgt_id}"
    return f"    {src_id} --> {tgt_id}"


def _node_line(node_id: str, label: str, *, shape: str = "box") -> str:
    lbl = _escape_label(label)
    if shape == "box":
        return f'    {node_id}["{lbl}"]'
    if shape == "round":
        return f'    {node_id}("{lbl}")'
    if shape == "subroutine":
        return f'    {node_id}[["{lbl}"]]'
    # fallback
    return f'    {node_id}["{lbl}"]'


def _iter_tree_edges(root: FileTreeNode) -> Iterable[tuple[FileTreeNode, FileTreeNode]]:
    stack: list[FileTreeNode] = [root]
    while stack:
        node = stack.pop()
        for child in node.children or []:
            yield node, child
            if child.is_directory:
                stack.append(child)


def _diagram_empty(diagram_type: DiagramType, title: str) -> Diagram:
    mermaid = "flowchart TB\n    %% empty\n"
    return Diagram(diagram_type=diagram_type, mermaid_source=mermaid, title=title, nodes=[], edges=[])


def _module_dependency_diagram(kp: KnowledgePack) -> Diagram:
    graph = kp.module_relationships.module_dependency_graph or {}
    modules = sorted(set(graph.keys()) | {m for tgts in graph.values() for m in (tgts or [])})

    if not modules:
        return _diagram_empty(DiagramType.MODULE_DEPENDENCY, "Module dependency")

    nodes: list[DiagramNode] = []
    edges: list[DiagramEdge] = []
    lines: list[str] = ["flowchart LR"]

    # nodes
    for m in modules:
        nid = _mermaid_id("module", m)
        nodes.append(DiagramNode(id=nid, label=m, node_type="module", metadata={"module": m}))
        lines.append(_node_line(nid, m, shape="box"))

    # edges
    for src in sorted(graph.keys()):
        for tgt in sorted(set(graph.get(src) or [])):
            if src == tgt:
                continue
            src_id = _mermaid_id("module", src)
            tgt_id = _mermaid_id("module", tgt)
            edges.append(DiagramEdge(source_id=src_id, target_id=tgt_id, label=None, edge_type="depends_on"))
            lines.append(_edge_line(src_id, tgt_id, "depends on"))

    mermaid = "\n".join(lines).rstrip() + "\n"
    return Diagram(
        diagram_type=DiagramType.MODULE_DEPENDENCY,
        mermaid_source=mermaid,
        title="Module dependency",
        nodes=sorted(nodes, key=lambda n: n.id),
        edges=sorted(edges, key=lambda e: (e.source_id, e.target_id, e.label or "")),
    )


def _file_hierarchy_diagram(analysis: AnalysisResult) -> Diagram:
    root = analysis.file_tree
    if root is None:
        return _diagram_empty(DiagramType.FILE_HIERARCHY, "File hierarchy")

    # Collect nodes via traversal to keep output stable even if children are unsorted
    all_nodes: dict[str, DiagramNode] = {}
    edges: list[DiagramEdge] = []
    lines: list[str] = ["flowchart TB"]

    def node_id_for(n: FileTreeNode) -> str:
        p = _norm_path(n.path)
        if n.is_directory:
            return _mermaid_id("dir", p or ".")
        return _mermaid_id("file", p or n.name)

    # include root explicitly
    root_id = node_id_for(root)
    all_nodes[root_id] = DiagramNode(
        id=root_id,
        label=_norm_path(root.path) or ".",
        node_type="directory",
        metadata={"path": _norm_path(root.path) or "."},
    )

    for parent, child in sorted(
        _iter_tree_edges(root),
        key=lambda pc: (_norm_path(pc[0].path), _norm_path(pc[1].path), pc[1].name.lower()),
    ):
        p_id = node_id_for(parent)
        c_id = node_id_for(child)

        if p_id not in all_nodes:
            all_nodes[p_id] = DiagramNode(
                id=p_id,
                label=_norm_path(parent.path) or ".",
                node_type="directory" if parent.is_directory else "file",
                metadata={"path": _norm_path(parent.path)},
            )

        if c_id not in all_nodes:
            all_nodes[c_id] = DiagramNode(
                id=c_id,
                label=child.name + ("/" if child.is_directory else ""),
                node_type="directory" if child.is_directory else "file",
                metadata={"path": _norm_path(child.path), "language": child.language},
            )

        edges.append(DiagramEdge(source_id=p_id, target_id=c_id, label=None, edge_type="contains"))

    for node in sorted(all_nodes.values(), key=lambda n: n.id):
        shape = "box"
        if node.node_type == "file":
            shape = "round"
        label = node.label
        lines.append(_node_line(node.id, label, shape=shape))

    for e in sorted(edges, key=lambda x: (x.source_id, x.target_id)):
        lines.append(_edge_line(e.source_id, e.target_id, "contains"))

    mermaid = "\n".join(lines).rstrip() + "\n"
    return Diagram(
        diagram_type=DiagramType.FILE_HIERARCHY,
        mermaid_source=mermaid,
        title="File hierarchy",
        nodes=sorted(all_nodes.values(), key=lambda n: n.id),
        edges=sorted(edges, key=lambda e: (e.source_id, e.target_id)),
    )


def _external_dependency_diagram(analysis: AnalysisResult) -> Diagram:
    external = analysis.external_dependencies or {}
    if not external:
        return _diagram_empty(DiagramType.EXTERNAL_DEPENDENCY, "External dependencies")

    file_paths = sorted({f for files in external.values() for f in (files or [])})
    pkgs = sorted(external.keys())

    nodes: dict[str, DiagramNode] = {}
    edges: list[DiagramEdge] = []
    lines: list[str] = ["flowchart LR"]

    for fp in file_paths:
        p = _norm_path(fp)
        nid = _mermaid_id("file", p)
        nodes[nid] = DiagramNode(id=nid, label=p, node_type="file", metadata={"file_path": p})

    for pkg in pkgs:
        nid = _mermaid_id("ext", pkg)
        nodes[nid] = DiagramNode(id=nid, label=pkg, node_type="external", metadata={"package": pkg})

    for pkg in pkgs:
        tgt_id = _mermaid_id("ext", pkg)
        for fp in sorted(set(external.get(pkg) or [])):
            src_id = _mermaid_id("file", _norm_path(fp))
            edges.append(DiagramEdge(source_id=src_id, target_id=tgt_id, label=None, edge_type="imports_external"))

    for n in sorted(nodes.values(), key=lambda n: n.id):
        shape = "subroutine" if n.node_type == "external" else "round"
        lines.append(_node_line(n.id, n.label, shape=shape))
    for e in sorted(edges, key=lambda e: (e.target_id, e.source_id)):
        lines.append(_edge_line(e.source_id, e.target_id, "imports"))

    mermaid = "\n".join(lines).rstrip() + "\n"
    return Diagram(
        diagram_type=DiagramType.EXTERNAL_DEPENDENCY,
        mermaid_source=mermaid,
        title="External dependencies",
        nodes=sorted(nodes.values(), key=lambda n: n.id),
        edges=sorted(edges, key=lambda e: (e.source_id, e.target_id)),
    )


def _entrypoint_relationships_diagram(analysis: AnalysisResult) -> Diagram:
    entry_points = sorted(set(_norm_path(p) for p in (analysis.entry_points or [])))
    dep_graph = analysis.dependency_graph or {}

    if not entry_points:
        return _diagram_empty(DiagramType.ENTRYPOINT_RELATIONSHIPS, "Entrypoint relationships")

    nodes: dict[str, DiagramNode] = {}
    edges: list[DiagramEdge] = []
    lines: list[str] = ["flowchart LR"]

    def add_file_node(p: str) -> str:
        p = _norm_path(p)
        nid = _mermaid_id("file", p)
        nodes.setdefault(nid, DiagramNode(id=nid, label=p, node_type="file", metadata={"file_path": p}))
        return nid

    for ep in entry_points:
        ep_id = add_file_node(ep)
        for dep in sorted(set(dep_graph.get(ep) or [])):
            dep_id = add_file_node(dep)
            edges.append(DiagramEdge(source_id=ep_id, target_id=dep_id, label=None, edge_type="imports"))

    for n in sorted(nodes.values(), key=lambda n: n.id):
        lines.append(_node_line(n.id, n.label, shape="round"))
    for e in sorted(edges, key=lambda e: (e.source_id, e.target_id)):
        lines.append(_edge_line(e.source_id, e.target_id, "imports"))

    mermaid = "\n".join(lines).rstrip() + "\n"
    return Diagram(
        diagram_type=DiagramType.ENTRYPOINT_RELATIONSHIPS,
        mermaid_source=mermaid,
        title="Entrypoint relationships",
        nodes=sorted(nodes.values(), key=lambda n: n.id),
        edges=sorted(edges, key=lambda e: (e.source_id, e.target_id)),
    )


def _semantic_graph_diagram(
    kp: KnowledgePack,
    *,
    include_node_types: set[NodeType] | None = None,
    max_nodes: int = 200,
) -> Diagram:
    """
    Lightweight semantic graph visualization.

    We intentionally keep this MVP diagram bounded to avoid huge Mermaid sources.
    Truncation is deterministic: nodes are pre-sorted in KnowledgePack.semantic_graph.
    """
    g = kp.semantic_graph
    if not g.nodes:
        return _diagram_empty(DiagramType.SEMANTIC_GRAPH, "Semantic graph (lightweight)")

    include_node_types = include_node_types or {NodeType.MODULE, NodeType.FILE, NodeType.EXTERNAL}

    # Nodes are already deterministically sorted by KnowledgePack.sort_deterministic().
    kept_nodes: list[SemanticNode] = [n for n in g.nodes if n.node_type in include_node_types][:max_nodes]
    kept_ids = {n.id for n in kept_nodes}

    kept_edges: list[SemanticEdge] = [
        e
        for e in g.edges
        if e.source in kept_ids and e.target in kept_ids and e.edge_type in {EdgeType.CONTAINS, EdgeType.DEPENDS_ON, EdgeType.IMPORTS_EXTERNAL}
    ]

    if not kept_nodes:
        return _diagram_empty(DiagramType.SEMANTIC_GRAPH, "Semantic graph (lightweight)")

    nodes: list[DiagramNode] = []
    edges: list[DiagramEdge] = []
    lines: list[str] = ["flowchart LR"]

    def shape_for(nt: NodeType) -> str:
        if nt == NodeType.MODULE:
            return "box"
        if nt == NodeType.FILE:
            return "round"
        if nt == NodeType.EXTERNAL:
            return "subroutine"
        return "box"

    for n in kept_nodes:
        meta = dict(n.metadata or {})
        if n.node_type == NodeType.FILE and "path" in meta and "file_path" not in meta:
            meta["file_path"] = meta["path"]
        nodes.append(DiagramNode(id=n.id, label=n.label, node_type=n.node_type.value, metadata=meta))
        lines.append(_node_line(n.id, n.label, shape=shape_for(n.node_type)))

    for e in kept_edges:
        label = e.edge_type.value
        edges.append(DiagramEdge(source_id=e.source, target_id=e.target, label=label, edge_type=e.edge_type.value))
        lines.append(_edge_line(e.source, e.target, label))

    if len(kept_nodes) < len([n for n in g.nodes if n.node_type in include_node_types]):
        lines.append(f"    %% truncated to {max_nodes} nodes")

    mermaid = "\n".join(lines).rstrip() + "\n"
    return Diagram(
        diagram_type=DiagramType.SEMANTIC_GRAPH,
        mermaid_source=mermaid,
        title="Semantic graph (lightweight)",
        nodes=nodes,
        edges=edges,
    )


def generate_diagrams(knowledge: KnowledgePack, analysis: AnalysisResult) -> list[Diagram]:
    """
    Wave 6: deterministic Mermaid diagram generation.

    Contract:
    - MUST only consume KnowledgePack + AnalysisResult (no file IO, no LLM).
    - MUST be deterministic across runs for identical inputs.
    - MUST handle empty/malformed graphs gracefully (return valid Mermaid source).
    """
    return [
        _module_dependency_diagram(knowledge),
        _file_hierarchy_diagram(analysis),
        _external_dependency_diagram(analysis),
        _entrypoint_relationships_diagram(analysis),
        _semantic_graph_diagram(knowledge),
    ]

