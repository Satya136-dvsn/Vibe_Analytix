from __future__ import annotations

import re

from app.config import settings
from app.explanations.context import build_explanation_context
from app.explanations.prompts import build_module_prompt, build_repository_overview_prompt
from app.explanations.types import ExplanationLimits
from app.interfaces import (
    AnalysisResult,
    Diagram,
    DiagramReference,
    ExplanationArtifacts,
    ModelConfig,
)
from app.llm.backend import LLMBackend
from app.llm.errors import LLMProviderResponseError, LLMProviderUnavailableError, LLMTimeoutError
from app.knowledge.types import KnowledgePack


_SECTION_ORDER: list[str] = [
    "Repository Summary",
    "Architecture Summary",
    "Dependency Explanation",
    "Entrypoint Explanation",
    "Diagram References",
    "Beginner Learning Notes",
]


def _split_sections(markdown: str) -> dict[str, str]:
    """
    Best-effort section splitter.

    We keep parsing deliberately light: the Explanation Engine is responsible for
    orchestration; it should not introduce fragile NLP parsing logic in MVP.
    """
    text = (markdown or "").strip()
    if not text:
        return {}

    # Match either markdown headings or numbered headings.
    pattern = re.compile(r"^(?:#{1,6}\s*|\d+\.\s+)(.+?)\s*$", re.IGNORECASE | re.MULTILINE)
    hits = [(m.start(), m.end(), m.group(1).strip()) for m in pattern.finditer(text)]
    if not hits:
        return {}

    # Normalize hit titles by mapping to the canonical section list if possible.
    def norm_title(t: str) -> str:
        t_clean = re.sub(r"\s+", " ", t).strip()
        for canon in _SECTION_ORDER:
            if t_clean.lower() == canon.lower():
                return canon
        return t_clean

    hits_norm = [(s, e, norm_title(t)) for (s, e, t) in hits]
    sections: dict[str, str] = {}
    for idx, (start, end, title) in enumerate(hits_norm):
        next_start = hits_norm[idx + 1][0] if idx + 1 < len(hits_norm) else len(text)
        body = text[end:next_start].strip()
        sections[title] = body
    return sections


def _extract_bullets(text: str, *, max_items: int) -> list[str]:
    bullets: list[str] = []
    for line in (text or "").splitlines():
        line = line.strip()
        if line.startswith("- "):
            bullets.append(line[2:].strip())
        if len(bullets) >= max_items:
            break
    return bullets


def _fallback_repo_artifacts(*, warnings: list[str]) -> ExplanationArtifacts:
    return ExplanationArtifacts(
        repository_summary="Not enough deterministic data to generate a repository summary.",
        architecture_summary="Not enough deterministic data to generate an architecture summary.",
        dependency_explanation="Not enough deterministic data to generate a dependency explanation.",
        entrypoint_explanation="Not enough deterministic data to generate an entrypoint explanation.",
        module_explanations={},
        diagram_references=[],
        learning_notes=[],
        warnings=warnings,
        provider=None,
        model=None,
    )


def generate_explanations(
    knowledge: KnowledgePack,
    analysis: AnalysisResult,
    diagrams: list[Diagram],
    llm_backend: LLMBackend | None = None,
    *,
    limits: ExplanationLimits | None = None,
    model_name: str | None = None,
) -> ExplanationArtifacts:
    """
    Wave 7 (MVP): explanation orchestration.

    Constraints (enforced by design):
    - consumes KnowledgePack + AnalysisResult + generated diagrams + LLMBackend only
    - no filesystem reads, no re-parsing, no additional repository analysis
    - prompts never include raw repository file contents by default
    """
    backend = llm_backend or LLMBackend()
    limits = limits or ExplanationLimits()

    ctx = build_explanation_context(
        knowledge,
        analysis,
        diagrams,
        limits=limits,
        repo_tier=str(getattr(getattr(analysis, "repo_tier", None), "value", None) or ""),
        total_loc=getattr(analysis, "total_loc", None),
    )
    warnings = list(ctx.warnings)

    config = ModelConfig(
        model_name=model_name or settings.ollama_model,
        max_tokens=min(settings.llm_max_tokens, 2048),
        temperature=0.2,
        task_type="explain",
        provider=settings.llm_provider,
        timeout_seconds=settings.ollama_timeout_seconds,
    )

    # Repository-level explanation (single prompt)
    repo_prompt = build_repository_overview_prompt(ctx, limits=limits)
    try:
        repo_resp = backend.generate(repo_prompt, config)
        repo_text = repo_resp.text
    except (LLMProviderUnavailableError, LLMTimeoutError, LLMProviderResponseError) as e:
        warnings.append(f"LLM backend unavailable; returning deterministic fallback. ({type(e).__name__})")
        return _fallback_repo_artifacts(warnings=warnings)

    sections = _split_sections(repo_text)

    repo_summary = sections.get("Repository Summary", repo_text.strip())
    architecture_summary = sections.get("Architecture Summary", "").strip() or "Not enough deterministic data."
    dependency_explanation = sections.get("Dependency Explanation", "").strip() or "Not enough deterministic data."
    entrypoint_explanation = sections.get("Entrypoint Explanation", "").strip() or "Not enough deterministic data."

    diagram_notes = sections.get("Diagram References", "").strip()
    learning_notes = _extract_bullets(sections.get("Beginner Learning Notes", ""), max_items=7)

    diagram_refs: list[DiagramReference] = []
    for d in ctx.diagrams:
        diagram_refs.append(
            DiagramReference(
                diagram_type=d.diagram_type,
                title=d.title,
                mermaid_preview=d.mermaid_preview,
                notes=diagram_notes,
            )
        )

    # Module explanations (bounded, per-module prompt to keep parsing robust)
    module_explanations: dict[str, str] = {}
    for m in ctx.modules:
        module_prompt = build_module_prompt(ctx, m, limits=limits)
        try:
            resp = backend.generate(module_prompt, config)
            module_explanations[m.module_path] = resp.text.strip()
        except (LLMProviderUnavailableError, LLMTimeoutError, LLMProviderResponseError) as e:
            warnings.append(f"Module explanation failed for {m.module_path!r}. ({type(e).__name__})")
            module_explanations[m.module_path] = (
                "Not enough deterministic data to generate this module explanation (LLM unavailable)."
            )

    return ExplanationArtifacts(
        repository_summary=repo_summary,
        architecture_summary=architecture_summary,
        dependency_explanation=dependency_explanation,
        entrypoint_explanation=entrypoint_explanation,
        module_explanations=module_explanations,
        diagram_references=diagram_refs,
        learning_notes=learning_notes,
        warnings=warnings,
        provider=getattr(repo_resp, "provider", None),
        model=getattr(repo_resp, "model", None),
    )

