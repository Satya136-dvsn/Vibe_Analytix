from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class NodeType(str, Enum):
    MODULE = "module"
    FILE = "file"
    FUNCTION = "function"
    CLASS = "class"
    EXTERNAL = "external"


class EdgeType(str, Enum):
    CONTAINS = "contains"          # module->file, file->function/class
    DEPENDS_ON = "depends_on"      # file->file, module->module
    IMPORTS_EXTERNAL = "imports_external"  # file->external


@dataclass(frozen=True)
class SemanticNode:
    id: str
    node_type: NodeType
    label: str
    metadata: dict[str, object] = field(default_factory=dict)


@dataclass(frozen=True)
class SemanticEdge:
    source: str
    target: str
    edge_type: EdgeType
    metadata: dict[str, object] = field(default_factory=dict)


@dataclass
class SemanticGraph:
    """
    Lightweight, deterministic graph representation.
    No traversal algorithms; downstream components can render or query via indexes.
    """

    nodes: list[SemanticNode] = field(default_factory=list)
    edges: list[SemanticEdge] = field(default_factory=list)

    def sort_deterministic(self) -> None:
        self.nodes.sort(key=lambda n: (n.node_type.value, n.id))
        self.edges.sort(key=lambda e: (e.edge_type.value, e.source, e.target))


@dataclass
class RepoOverview:
    total_files: int
    languages: dict[str, int]
    entry_points: list[str]
    external_dependencies: list[str]
    circular_dependency_count: int


@dataclass
class EntityLocation:
    file_path: str
    start_line: int | None = None
    end_line: int | None = None


@dataclass
class EntityIndex:
    """
    Deterministic entity index for future prompts/diagrams/UI.
    """

    functions_by_qualified_name: dict[str, EntityLocation] = field(default_factory=dict)
    classes_by_qualified_name: dict[str, EntityLocation] = field(default_factory=dict)
    files_by_language: dict[str, list[str]] = field(default_factory=dict)


@dataclass
class ModuleRelationships:
    module_to_files: dict[str, list[str]] = field(default_factory=dict)
    module_dependency_graph: dict[str, list[str]] = field(default_factory=dict)


@dataclass
class KnowledgePack:
    overview: RepoOverview
    entity_index: EntityIndex
    module_relationships: ModuleRelationships
    semantic_graph: SemanticGraph

