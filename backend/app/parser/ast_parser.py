"""
app/parser/ast_parser.py
=======================
Wave 2 (MVP): synchronous, resilient structural parser based on tree-sitter.

Constraints:
- MVP language support only: python, javascript, typescript, tsx, java, go, c, cpp
- Unsupported languages MUST be handled gracefully (no AST parsing attempt)
- Never execute repository code; treat all content as untrusted input
- Never follow symlinks outside repository boundaries
"""

from __future__ import annotations

import os
from dataclasses import replace
from typing import Callable, Iterable, Optional

from tree_sitter import Language, Parser

from app.interfaces import (
    ClassDef,
    FunctionDef,
    ImportDef,
    ParsedFile,
    VarDef,
)
from app.parser.detector import detect_language


MVP_LANGUAGES: frozenset[str] = frozenset(
    {"python", "javascript", "typescript", "tsx", "java", "go", "c", "cpp"}
)


def _safe_realpath(path: str) -> str:
    # realpath + normcase makes prefix checks reliable on Windows
    return os.path.normcase(os.path.realpath(path))


def _is_within_root(child_path: str, root_path: str) -> bool:
    child = _safe_realpath(child_path)
    root = _safe_realpath(root_path)
    try:
        common = os.path.commonpath([child, root])
    except ValueError:
        # Different drives on Windows, etc.
        return False
    return common == root


def iter_repo_files(repo_root: str) -> Iterable[str]:
    """
    Yield absolute paths for files in repo_root.
    Security:
    - does not follow symlink dirs (os.walk(..., followlinks=False))
    - skips symlinked files whose resolved targets escape repo_root
    """
    repo_root = os.path.abspath(repo_root)
    for dirpath, dirnames, filenames in os.walk(repo_root, followlinks=False):
        # Filter out symlinked directories explicitly to avoid any OS quirks
        pruned: list[str] = []
        for d in dirnames:
            full = os.path.join(dirpath, d)
            try:
                if os.path.islink(full):
                    continue
            except OSError:
                continue
            pruned.append(d)
        dirnames[:] = pruned

        for name in filenames:
            path = os.path.join(dirpath, name)
            try:
                if os.path.islink(path):
                    # Skip links that escape repo_root
                    if not _is_within_root(path, repo_root):
                        continue
            except OSError:
                continue
            yield path


def _load_language(language: str) -> Optional[Language]:
    """
    Map MVP language string to a tree-sitter Language instance.

    Notes:
    - We rely on the PyPI grammar packages already pinned in backend/requirements.txt.
    - Those packages expose a `language()` function (or language_* variants).
    """
    try:
        if language == "python":
            from tree_sitter_python import language as _lang

            return Language(_lang())
        if language == "javascript":
            from tree_sitter_javascript import language as _lang

            return Language(_lang())
        if language == "typescript":
            from tree_sitter_typescript import language_typescript as _lang

            return Language(_lang())
        if language == "tsx":
            from tree_sitter_typescript import language_tsx as _lang

            return Language(_lang())
        if language == "java":
            from tree_sitter_java import language as _lang

            return Language(_lang())
        if language == "go":
            from tree_sitter_go import language as _lang

            return Language(_lang())
        if language == "c":
            from tree_sitter_c import language as _lang

            return Language(_lang())
        if language == "cpp":
            from tree_sitter_cpp import language as _lang

            return Language(_lang())
    except Exception:
        # Missing grammar package, incompatible version, etc.
        return None
    return None


def _build_parser(language: str) -> Optional[Parser]:
    ts_language = _load_language(language)
    if ts_language is None:
        return None
    parser = Parser()
    parser.language = ts_language
    return parser


def _to_line(point: tuple[int, int]) -> int:
    # tree-sitter points are 0-based (row, column)
    return int(point[0]) + 1


def _node_text(source: bytes, node) -> str:
    try:
        return source[node.start_byte : node.end_byte].decode("utf-8", errors="ignore")
    except Exception:
        return ""


def _walk(node) -> Iterable:
    stack = [node]
    while stack:
        n = stack.pop()
        yield n
        # Iterate children in reverse for stable-ish order
        try:
            children = list(getattr(n, "children", []))
        except Exception:
            children = []
        for c in reversed(children):
            stack.append(c)


def _extract_python(source: bytes, tree) -> tuple[list[ImportDef], list[ClassDef], list[FunctionDef], list[VarDef]]:
    imports: list[ImportDef] = []
    classes: list[ClassDef] = []
    functions: list[FunctionDef] = []
    vars_: list[VarDef] = []

    root = tree.root_node

    # First collect class names and function definitions with basic qualification.
    # We do not attempt deep symbol resolution; this is structural only.
    for node in _walk(root):
        t = node.type

        if t in ("import_statement", "import_from_statement"):
            text = _node_text(source, node).strip()
            if text:
                imports.append(
                    ImportDef(module=text, alias=None, is_external=False, line_number=_to_line(node.start_point))
                )

        elif t == "class_definition":
            name_node = node.child_by_field_name("name")
            name = _node_text(source, name_node).strip() if name_node else "unknown_class"
            classes.append(
                ClassDef(
                    name=name,
                    qualified_name=name,
                    start_line=_to_line(node.start_point),
                    end_line=_to_line(node.end_point),
                    bases=[],
                    methods=[],
                    docstring=None,
                    decorators=[],
                )
            )

        elif t == "function_definition":
            name_node = node.child_by_field_name("name")
            name = _node_text(source, name_node).strip() if name_node else "unknown_function"
            # Determine if this is inside a class by checking ancestors for class_definition.
            qualified = name
            p = node.parent
            while p is not None:
                if p.type == "class_definition":
                    cls_name_node = p.child_by_field_name("name")
                    cls_name = _node_text(source, cls_name_node).strip() if cls_name_node else "unknown_class"
                    qualified = f"{cls_name}.{name}"
                    break
                p = p.parent
            functions.append(
                FunctionDef(
                    name=name,
                    qualified_name=qualified,
                    start_line=_to_line(node.start_point),
                    end_line=_to_line(node.end_point),
                    parameters=[],
                    return_type=None,
                    docstring=None,
                    is_async=False,
                    is_method="." in qualified,
                    decorators=[],
                )
            )

        elif t == "assignment":
            # Extremely minimal: record "x =" at module top-level as a VarDef
            # (skip assignments nested inside functions/classes)
            p = node.parent
            is_top_level = False
            while p is not None:
                if p.type in ("function_definition", "class_definition"):
                    is_top_level = False
                    break
                if p.type == "module":
                    is_top_level = True
                    break
                p = p.parent
            if not is_top_level:
                continue
            left = node.child_by_field_name("left")
            candidate = left
            if candidate is None:
                # tree-sitter-python doesn't always expose a "left" field name here.
                # Best-effort: pick the first identifier-like named child.
                for c in getattr(node, "named_children", []):
                    if c.type in ("identifier", "attribute"):
                        candidate = c
                        break
            if candidate is not None:
                name = _node_text(source, candidate).strip().split()[0]
                if name:
                    vars_.append(
                        VarDef(name=name, type_annotation=None, line_number=_to_line(node.start_point))
                    )

    # Populate methods into classes (best-effort match by qualified name prefix).
    if classes and functions:
        by_class: dict[str, list[FunctionDef]] = {}
        for fn in functions:
            if "." in fn.qualified_name:
                cls, _ = fn.qualified_name.split(".", 1)
                by_class.setdefault(cls, []).append(fn)
        if by_class:
            new_classes: list[ClassDef] = []
            for c in classes:
                new_classes.append(replace(c, methods=by_class.get(c.name, [])))
            classes = new_classes

    return imports, classes, functions, vars_


def _extract_ecmascript_like(source: bytes, tree) -> tuple[list[ImportDef], list[ClassDef], list[FunctionDef], list[VarDef]]:
    """
    For javascript/typescript/tsx using tree-sitter grammars.
    Conservative extraction: import statements, class declarations, function declarations, method definitions.
    """
    imports: list[ImportDef] = []
    classes: list[ClassDef] = []
    functions: list[FunctionDef] = []
    vars_: list[VarDef] = []

    root = tree.root_node

    for node in _walk(root):
        t = node.type

        if t == "import_statement":
            text = _node_text(source, node).strip()
            if text:
                imports.append(
                    ImportDef(module=text, alias=None, is_external=False, line_number=_to_line(node.start_point))
                )

        elif t in ("class_declaration",):
            name_node = node.child_by_field_name("name")
            name = _node_text(source, name_node).strip() if name_node else "unknown_class"
            classes.append(
                ClassDef(
                    name=name,
                    qualified_name=name,
                    start_line=_to_line(node.start_point),
                    end_line=_to_line(node.end_point),
                    bases=[],
                    methods=[],
                    docstring=None,
                    decorators=[],
                )
            )

        elif t in ("function_declaration",):
            name_node = node.child_by_field_name("name")
            name = _node_text(source, name_node).strip() if name_node else "unknown_function"
            functions.append(
                FunctionDef(
                    name=name,
                    qualified_name=name,
                    start_line=_to_line(node.start_point),
                    end_line=_to_line(node.end_point),
                    parameters=[],
                    return_type=None,
                    docstring=None,
                    is_async=False,
                    is_method=False,
                    decorators=[],
                )
            )

        elif t in ("method_definition",) or (t == "public_field_definition"):
            # Best-effort for class methods; derive class by walking parents
            name_node = node.child_by_field_name("name")
            name = _node_text(source, name_node).strip() if name_node else "unknown_method"
            qualified = name
            p = node.parent
            while p is not None:
                if p.type in ("class_declaration", "class"):
                    cls_name_node = p.child_by_field_name("name")
                    cls_name = _node_text(source, cls_name_node).strip() if cls_name_node else "unknown_class"
                    qualified = f"{cls_name}.{name}"
                    break
                p = p.parent
            functions.append(
                FunctionDef(
                    name=name,
                    qualified_name=qualified,
                    start_line=_to_line(node.start_point),
                    end_line=_to_line(node.end_point),
                    parameters=[],
                    return_type=None,
                    docstring=None,
                    is_async=False,
                    is_method="." in qualified,
                    decorators=[],
                )
            )

        elif t == "lexical_declaration" and node.parent is not None and node.parent.type in ("program", "module"):
            # Minimal top-level var detection
            for c in getattr(node, "children", []):
                if c.type == "variable_declarator":
                    name_node = c.child_by_field_name("name")
                    name = _node_text(source, name_node).strip() if name_node else ""
                    if name:
                        vars_.append(VarDef(name=name, type_annotation=None, line_number=_to_line(c.start_point)))

    # Attach methods to classes (best-effort)
    if classes and functions:
        by_class: dict[str, list[FunctionDef]] = {}
        for fn in functions:
            if "." in fn.qualified_name:
                cls, _ = fn.qualified_name.split(".", 1)
                by_class.setdefault(cls, []).append(fn)
        if by_class:
            new_classes: list[ClassDef] = []
            for c in classes:
                new_classes.append(replace(c, methods=by_class.get(c.name, [])))
            classes = new_classes

    return imports, classes, functions, vars_


def _extract_c_like(source: bytes, tree) -> tuple[list[ImportDef], list[ClassDef], list[FunctionDef], list[VarDef]]:
    """
    Minimal extraction for java/go/c/cpp:
    - imports/includes as raw statements where possible
    - function definitions best-effort based on common node types
    """
    imports: list[ImportDef] = []
    classes: list[ClassDef] = []
    functions: list[FunctionDef] = []
    vars_: list[VarDef] = []

    root = tree.root_node
    for node in _walk(root):
        t = node.type

        # C/C++ includes
        if t in ("preproc_include", "import_declaration", "package_clause", "import_spec"):
            text = _node_text(source, node).strip()
            if text:
                imports.append(
                    ImportDef(module=text, alias=None, is_external=False, line_number=_to_line(node.start_point))
                )

        # Java: class_declaration, interface_declaration
        if t in ("class_declaration", "interface_declaration", "struct_specifier"):
            name_node = node.child_by_field_name("name")
            name = _node_text(source, name_node).strip() if name_node else "unknown_type"
            classes.append(
                ClassDef(
                    name=name,
                    qualified_name=name,
                    start_line=_to_line(node.start_point),
                    end_line=_to_line(node.end_point),
                    bases=[],
                    methods=[],
                    docstring=None,
                    decorators=[],
                )
            )

        # Functions: common names across grammars
        if t in ("function_definition", "method_declaration", "function_declaration"):
            name_node = node.child_by_field_name("name")
            name = _node_text(source, name_node).strip() if name_node else "unknown_function"
            functions.append(
                FunctionDef(
                    name=name,
                    qualified_name=name,
                    start_line=_to_line(node.start_point),
                    end_line=_to_line(node.end_point),
                    parameters=[],
                    return_type=None,
                    docstring=None,
                    is_async=False,
                    is_method=False,
                    decorators=[],
                )
            )

    return imports, classes, functions, vars_


Extractor = Callable[[bytes, object], tuple[list[ImportDef], list[ClassDef], list[FunctionDef], list[VarDef]]]


def _get_extractor(language: str) -> Extractor:
    if language == "python":
        return _extract_python
    if language in ("javascript", "typescript", "tsx"):
        return _extract_ecmascript_like
    # java/go/c/cpp
    return _extract_c_like


def parse_file_bytes(*, file_path: str, rel_path: str, content: bytes) -> ParsedFile:
    """
    Parse a single file given its bytes. Never executes code.
    """
    language = detect_language(file_path, content=content)
    parsed = ParsedFile(file_path=rel_path, language=language)

    if language not in MVP_LANGUAGES:
        parsed.parse_errors.append(f"unsupported_language:{language}")
        return parsed

    parser = _build_parser(language)
    if parser is None:
        parsed.parse_errors.append(f"missing_tree_sitter_grammar:{language}")
        return parsed

    try:
        tree = parser.parse(content)
    except Exception as e:
        parsed.parse_errors.append(f"tree_sitter_parse_error:{type(e).__name__}")
        return parsed

    try:
        extractor = _get_extractor(language)
        imports, classes, functions, vars_ = extractor(content, tree)
        parsed.imports = imports
        parsed.classes = classes
        parsed.functions = functions
        parsed.top_level_vars = vars_
        # Best-effort total line count from bytes
        parsed.total_lines = int(content.count(b"\n") + (1 if content else 0))
    except Exception as e:
        parsed.parse_errors.append(f"extract_error:{type(e).__name__}")

    return parsed


def parse_repository(repo_root: str, *, max_bytes_per_file: int = 2 * 1024 * 1024) -> list[ParsedFile]:
    """
    Parse all files under repo_root and return ParsedFile objects.

    Resilience:
    - per-file failures are recorded in ParsedFile.parse_errors
    - unsupported languages are recorded and skipped
    - continues on errors

    Security:
    - refuses to follow symlinks outside repo_root
    """
    repo_root = os.path.abspath(repo_root)
    results: list[ParsedFile] = []

    for abs_path in iter_repo_files(repo_root):
        # Skip obviously huge files to avoid memory pressure (MVP guard).
        try:
            size = os.path.getsize(abs_path)
        except OSError:
            continue
        if size > max_bytes_per_file:
            rel = os.path.relpath(abs_path, repo_root)
            pf = ParsedFile(file_path=rel, language=detect_language(abs_path))
            pf.parse_errors.append(f"skipped_too_large:{size}")
            results.append(pf)
            continue

        try:
            with open(abs_path, "rb") as f:
                content = f.read()
        except OSError:
            rel = os.path.relpath(abs_path, repo_root)
            pf = ParsedFile(file_path=rel, language=detect_language(abs_path))
            pf.parse_errors.append("read_error")
            results.append(pf)
            continue

        rel = os.path.relpath(abs_path, repo_root)
        results.append(parse_file_bytes(file_path=abs_path, rel_path=rel, content=content))

    return results

