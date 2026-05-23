"""
app/parser package
==================
Wave 2 (MVP): tree-sitter based structural parsing.

Public entrypoint:
  - parse_repository(repo_root: str) -> list[ParsedFile]
"""

from .ast_parser import parse_repository, parse_file_bytes

__all__ = ["parse_repository", "parse_file_bytes"]

