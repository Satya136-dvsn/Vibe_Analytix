from __future__ import annotations

import os
import re
from dataclasses import dataclass

from app.interfaces import ImportDef, ParsedFile


@dataclass
class Pass2Result:
    dependency_graph: dict[str, list[str]]  # file_path -> internal deps (file paths)
    external_dependencies: dict[str, list[str]]  # package -> files
    circular_dependencies: list[list[str]]
    module_dependency_graph: dict[str, list[str]]  # top-level module -> top-level module deps


def _norm_path(path: str) -> str:
    return path.replace("\\", "/").lstrip("./")


def _top_module(path: str) -> str:
    p = _norm_path(path)
    if not p or "/" not in p:
        return "."
    return p.split("/", 1)[0] or "."


def _dedupe_sorted(items: list[str]) -> list[str]:
    return sorted(set(items))


def _python_module_for_file(file_path: str) -> str:
    p = _norm_path(file_path)
    if p.endswith(".py"):
        p = p[: -len(".py")]
    parts = [x for x in p.split("/") if x]
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


_PY_IMPORT_RE = re.compile(r"^\s*import\s+([a-zA-Z0-9_\.]+)")
_PY_FROM_RE = re.compile(r"^\s*from\s+([a-zA-Z0-9_\.]+|\.+)\s+import\s+")


def _parse_python_import(text: str) -> str | None:
    # text is stored as raw statement by parser (e.g., "import os", "from x import y")
    m = _PY_IMPORT_RE.match(text)
    if m:
        return m.group(1)
    m = _PY_FROM_RE.match(text)
    if m:
        return m.group(1)
    return None


_JS_FROM_RE = re.compile(r"\bfrom\s+['\"]([^'\"]+)['\"]")
_JS_IMPORT_ONLY_RE = re.compile(r"^\s*import\s+['\"]([^'\"]+)['\"]\s*;?\s*$")


def _parse_js_import(text: str) -> str | None:
    m = _JS_FROM_RE.search(text)
    if m:
        return m.group(1)
    m = _JS_IMPORT_ONLY_RE.match(text)
    if m:
        return m.group(1)
    return None


def _resolve_relative_path(from_file: str, spec: str, *, candidates: list[str]) -> str | None:
    """
    Resolve a relative specifier against from_file.
    candidates are potential extensions/suffixes to try (deterministic order).
    """
    base_dir = os.path.dirname(_norm_path(from_file))
    joined = _norm_path(os.path.join(base_dir, spec))
    joined = joined.replace("\\", "/")

    # If spec already has an extension, just try it as-is.
    if os.path.splitext(joined)[1]:
        return joined

    for suffix in candidates:
        # allow suffix like ".ts" or "/index.ts"
        candidate = joined + suffix if suffix.startswith(".") else joined + suffix
        return candidate
    return None


def _classify_external(name: str) -> str:
    # conservative: package name is first segment
    name = name.strip()
    if not name:
        return "unknown"
    if name.startswith("@"):
        parts = name.split("/", 2)
        return "/".join(parts[:2]) if len(parts) >= 2 else name
    return name.split("/", 1)[0]


def _detect_cycles(graph: dict[str, list[str]]) -> list[list[str]]:
    """
    Deterministic DFS cycle detection on file-level dependency graph.
    Returns cycles as lists of file paths.
    """
    visited: set[str] = set()
    stack: list[str] = []
    on_stack: set[str] = set()
    cycles: set[tuple[str, ...]] = set()

    def dfs(n: str) -> None:
        visited.add(n)
        stack.append(n)
        on_stack.add(n)
        for m in graph.get(n, []):
            if m not in visited:
                dfs(m)
            elif m in on_stack:
                # capture cycle from first occurrence of m to end
                try:
                    idx = stack.index(m)
                except ValueError:
                    continue
                cyc = stack[idx:] + [m]
                cycles.add(tuple(cyc))
        stack.pop()
        on_stack.remove(n)

    for node in sorted(graph.keys()):
        if node not in visited:
            dfs(node)

    return [list(c) for c in sorted(cycles)]


def run_pass2_dependencies(parsed_files: list[ParsedFile]) -> Pass2Result:
    """
    Conservative dependency analysis consuming ParsedFile objects only.
    No raw source reads; uses ParsedFile.imports (raw statements/specifiers).
    """
    by_path: dict[str, ParsedFile] = {_norm_path(p.file_path): p for p in parsed_files}
    python_module_index: dict[str, str] = {}
    for p in parsed_files:
        if p.language == "python":
            python_module_index[_python_module_for_file(p.file_path)] = _norm_path(p.file_path)

    dep_graph: dict[str, list[str]] = {p: [] for p in by_path.keys()}
    external: dict[str, list[str]] = {}

    for file_path, pf in sorted(by_path.items()):
        internal_deps: list[str] = []

        for imp in pf.imports or []:
            spec = _extract_import_spec(pf.language, imp)
            if not spec:
                continue

            # Python internal module resolution
            if pf.language == "python":
                raw = (imp.module or "").strip()
                mods_to_try: list[str] = []

                # Handle: "from pkg import b" -> try "pkg.b" then "pkg"
                m_from = _PY_FROM_RE.match(raw)
                if m_from and " import " in raw:
                    base = m_from.group(1)
                    if base.startswith("."):
                        continue
                    imported = raw.split(" import ", 1)[1].strip()
                    # only take the first imported symbol as a submodule guess
                    first = imported.split(",", 1)[0].strip().split(" ", 1)[0]
                    if first and first.isidentifier():
                        mods_to_try.append(f"{base}.{first}")
                    mods_to_try.append(base)
                else:
                    mod = spec
                    if mod.startswith("."):
                        continue
                    mods_to_try.append(mod)

                resolved = False
                for mod in mods_to_try:
                    target = python_module_index.get(mod)
                    if target and target in by_path:
                        internal_deps.append(target)
                        resolved = True
                        break
                if not resolved:
                    pkg = _classify_external(mods_to_try[0] if mods_to_try else spec)
                    external.setdefault(pkg, []).append(file_path)
                continue

            # JS/TS/TSX resolution: relative => internal, otherwise external
            if pf.language in ("javascript", "typescript", "tsx"):
                if spec.startswith("."):
                    # try extensions in deterministic order
                    candidates = [".ts", ".tsx", ".js", ".jsx", "/index.ts", "/index.tsx", "/index.js", "/index.jsx"]
                    rel = _resolve_relative_path(file_path, spec, candidates=candidates)
                    if rel and rel in by_path:
                        internal_deps.append(rel)
                    continue
                pkg = _classify_external(spec)
                external.setdefault(pkg, []).append(file_path)
                continue

            # C/C++: include "x.h" can be internal; <stdio.h> external
            if pf.language in ("c", "cpp"):
                if spec.startswith("<") and spec.endswith(">"):
                    pkg = _classify_external(spec.strip("<>"))
                    external.setdefault(pkg, []).append(file_path)
                    continue
                if spec.startswith('"') and spec.endswith('"'):
                    header = spec.strip('"')
                    rel = _resolve_relative_path(file_path, header, candidates=[""])
                    if rel and rel in by_path:
                        internal_deps.append(rel)
                    continue
                # unknown include form -> treat as external bucket
                pkg = _classify_external(spec)
                external.setdefault(pkg, []).append(file_path)
                continue

            # Go/Java: treat as external (MVP conservative) unless it looks relative (rare)
            if spec.startswith("."):
                continue
            pkg = _classify_external(spec.strip('"'))
            external.setdefault(pkg, []).append(file_path)

        dep_graph[file_path] = _dedupe_sorted(internal_deps)

    # External deps deterministic
    external = {k: _dedupe_sorted(v) for k, v in sorted(external.items(), key=lambda kv: kv[0])}

    cycles = _detect_cycles(dep_graph)

    # Aggregate module-level dependencies (top-level directories)
    module_graph: dict[str, set[str]] = {}
    for src, tgts in dep_graph.items():
        src_mod = _top_module(src)
        for t in tgts:
            tgt_mod = _top_module(t)
            if src_mod == tgt_mod:
                continue
            module_graph.setdefault(src_mod, set()).add(tgt_mod)
    module_graph_sorted = {k: sorted(v) for k, v in sorted(module_graph.items(), key=lambda kv: kv[0])}

    return Pass2Result(
        dependency_graph=dep_graph,
        external_dependencies=external,
        circular_dependencies=cycles,
        module_dependency_graph=module_graph_sorted,
    )


def _extract_import_spec(language: str, imp: ImportDef) -> str | None:
    text = (imp.module or "").strip()
    if not text:
        return None
    if language == "python":
        return _parse_python_import(text)
    if language in ("javascript", "typescript", "tsx"):
        return _parse_js_import(text)
    # For C/C++ we store the raw include node; keep it raw-ish
    if language in ("c", "cpp"):
        return text
    # Go/Java: stored as raw node text; attempt to extract quoted string
    m = re.search(r"['\"]([^'\"]+)['\"]", text)
    if m:
        return m.group(1)
    # fallback: strip keywords
    return text.replace("import", "").replace("package", "").strip()

