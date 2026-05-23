from __future__ import annotations

import os
from dataclasses import dataclass

from app.interfaces import FileTreeNode, ParsedFile
from app.analysis.types import RepoStatistics


@dataclass
class Pass1Result:
    file_tree: FileTreeNode
    stats: RepoStatistics
    entry_points: list[str]


_ENTRYPOINT_BASENAMES: dict[str, set[str]] = {
    "python": {"main.py", "__main__.py", "app.py", "manage.py"},
    "javascript": {"index.js", "main.js", "app.js", "server.js"},
    "typescript": {"index.ts", "main.ts", "app.ts", "server.ts"},
    "tsx": {"app.tsx", "index.tsx", "main.tsx"},
    "go": {"main.go"},
    "java": {"Main.java", "App.java"},
    "c": {"main.c"},
    "cpp": {"main.cpp", "main.cc", "main.cxx"},
}


def _norm_path(path: str) -> str:
    return path.replace("\\", "/").lstrip("./")


def _insert_path(root: FileTreeNode, rel_path: str, *, language: str) -> None:
    rel_path = _norm_path(rel_path)
    parts = [p for p in rel_path.split("/") if p]
    node = root
    current_path = ""

    for i, part in enumerate(parts):
        is_last = i == len(parts) - 1
        current_path = f"{current_path}/{part}" if current_path else part

        if is_last:
            node.children.append(
                FileTreeNode(
                    name=part,
                    path=current_path,
                    is_directory=False,
                    language=language,
                    children=[],
                    size_bytes=0,
                )
            )
            return

        # find/create directory node
        found = None
        for child in node.children:
            if child.is_directory and child.name == part:
                found = child
                break
        if found is None:
            found = FileTreeNode(
                name=part,
                path=current_path,
                is_directory=True,
                language=None,
                children=[],
                size_bytes=0,
            )
            node.children.append(found)
        node = found


def _sort_tree(node: FileTreeNode) -> None:
    # Directories first, then files; stable alphabetical for determinism.
    node.children.sort(key=lambda c: (not c.is_directory, c.name.lower()))
    for c in node.children:
        if c.is_directory:
            _sort_tree(c)


def _is_entry_point(pf: ParsedFile) -> bool:
    base = os.path.basename(pf.file_path)
    candidates = _ENTRYPOINT_BASENAMES.get(pf.language, set())
    if base in candidates:
        return True
    # heuristic: "main.*" even if extension mismatched language (kept conservative)
    if base.lower().startswith("main.") and pf.language in _ENTRYPOINT_BASENAMES:
        return True
    return False


def run_pass1_structure(parsed_files: list[ParsedFile]) -> Pass1Result:
    """
    Deterministic structure analysis consuming ParsedFile objects only.
    Does not touch the filesystem.
    """
    stats = RepoStatistics()
    root = FileTreeNode(name="", path="", is_directory=True, language=None, children=[], size_bytes=0)

    entry_points: list[str] = []

    for pf in parsed_files:
        stats.total_files += 1

        ext = os.path.splitext(pf.file_path)[1].lower()
        if ext:
            stats.file_extensions[ext] = stats.file_extensions.get(ext, 0) + 1

        stats.language_distribution[pf.language] = stats.language_distribution.get(pf.language, 0) + 1
        stats.total_functions += len(pf.functions or [])
        stats.total_classes += len(pf.classes or [])
        stats.total_imports += len(pf.imports or [])
        stats.total_parse_errors += len(pf.parse_errors or [])

        _insert_path(root, pf.file_path, language=pf.language)

        if _is_entry_point(pf):
            pf.is_entry_point = True
            entry_points.append(_norm_path(pf.file_path))

    _sort_tree(root)
    entry_points = sorted(set(entry_points))

    return Pass1Result(file_tree=root, stats=stats, entry_points=entry_points)

