"""
app/explanations package
========================
Wave 7 (MVP): deterministic explanation orchestration.

This layer:
- consumes KnowledgePack + AnalysisResult + generated diagrams
- prepares bounded deterministic context (no raw source)
- assembles deterministic prompt templates
- calls LLMBackend (mock/ollama) for language generation only
- returns structured ExplanationArtifacts suitable for UI and export

This layer does NOT:
- read repository files
- re-parse source code
- perform additional repository analysis or semantic inference
"""

from .engine import generate_explanations

__all__ = ["generate_explanations"]

