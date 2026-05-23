"""
app/diagrams package
====================
Wave 6 (MVP): deterministic Mermaid diagram generation.

This layer:
- consumes KnowledgePack + AnalysisResult ONLY
- produces reusable Mermaid strings + diagram metadata for UI navigation

This layer does NOT:
- read repository files
- re-parse source code
- call the LLM
"""

from .generator import generate_diagrams

__all__ = ["generate_diagrams"]

