"""
app/knowledge package
=====================
Wave 5 (MVP): deterministic knowledge normalization from AnalysisResult.

This layer:
- consumes AnalysisResult ONLY (including parsed_files + dependency graphs)
- builds lightweight in-memory indices and semantic graph structures
- prepares reusable structured context for diagrams and explanations

This layer does NOT:
- read repository files
- re-parse source code
- call the LLM (LLM integration comes later)
"""

from .builder import build_knowledge
from .types import KnowledgePack, SemanticEdge, SemanticGraph, SemanticNode

__all__ = ["build_knowledge", "KnowledgePack", "SemanticGraph", "SemanticNode", "SemanticEdge"]

