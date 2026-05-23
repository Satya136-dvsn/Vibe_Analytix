from __future__ import annotations

from app.explanations.types import ExplanationContext, ExplanationLimits, ModuleFacts


def _truncate_prompt(prompt: str, *, max_chars: int) -> str:
    p = prompt.strip()
    if len(p) <= max_chars:
        return p + "\n"
    return p[:max_chars].rstrip() + "\n\n[TRUNCATED: prompt exceeded size limits]\n"


def _render_repo_facts(ctx: ExplanationContext, limits: ExplanationLimits) -> str:
    repo = ctx.repo
    langs = ", ".join(f"{k}={repo.languages[k]}" for k in sorted(repo.languages)) or "none"
    entry = "\n".join(f"- {p}" for p in (repo.entry_points[: limits.max_list_items] or [])) or "- none"
    externals = "\n".join(f"- {p}" for p in (repo.external_dependencies[: limits.max_list_items] or [])) or "- none"

    tier_line = ""
    if repo.repo_tier:
        tier_line += f"\nRepository tier: {repo.repo_tier}"
    if repo.total_loc is not None:
        tier_line += f"\nTotal LOC: {repo.total_loc}"

    return (
        "Deterministic repository facts (source of truth):\n"
        f"- Total files: {repo.total_files}\n"
        f"- Languages: {langs}\n"
        f"- Circular dependency count: {repo.circular_dependency_count}\n"
        f"{tier_line}\n\n"
        "Entrypoints (detected):\n"
        f"{entry}\n\n"
        "External dependencies (detected):\n"
        f"{externals}\n"
    )


def _render_diagram_previews(ctx: ExplanationContext, limits: ExplanationLimits) -> str:
    if not ctx.diagrams:
        return "Diagrams: none provided.\n"

    blocks: list[str] = ["Diagrams (Mermaid previews, truncated):"]
    for d in ctx.diagrams[: limits.max_list_items]:
        blocks.append(f"\n[{d.diagram_type.value}] {d.title}\n```mermaid\n{d.mermaid_preview}```\n")
    return "\n".join(blocks).rstrip() + "\n"


def build_repository_overview_prompt(ctx: ExplanationContext, *, limits: ExplanationLimits) -> str:
    """
    Produce a repository-level explanation grounded ONLY in deterministic facts.
    """
    prompt = f"""
You are the VibeAnalytix Explanation Engine (MVP).

Rules (MANDATORY):
- You MUST explain only the facts provided below.
- You MUST NOT invent architecture, modules, or relationships not present in the facts.
- If information is missing, say "Not enough deterministic data to conclude X."
- DO NOT include or request raw repository file contents.
- Keep the output beginner-friendly and concise.

Output format (Markdown) with these headings in order:
1. Repository Summary
2. Architecture Summary
3. Dependency Explanation
4. Entrypoint Explanation
5. Diagram References (how to read each preview)
6. Beginner Learning Notes (3-7 bullets)

{_render_repo_facts(ctx, limits)}

{_render_diagram_previews(ctx, limits)}
""".strip(
        "\n"
    )
    return _truncate_prompt(prompt, max_chars=limits.max_prompt_chars)


def _render_module_facts(m: ModuleFacts, limits: ExplanationLimits) -> str:
    files = "\n".join(f"- {p}" for p in (m.files[: limits.max_files_per_module] or [])) or "- none"
    out_deps = "\n".join(f"- {x}" for x in (m.outgoing_module_deps[: limits.max_list_items] or [])) or "- none"
    in_deps = "\n".join(f"- {x}" for x in (m.incoming_module_deps[: limits.max_list_items] or [])) or "- none"
    ext = "\n".join(f"- {x}" for x in (m.external_deps_used[: limits.max_list_items] or [])) or "- none"

    return (
        f"Module: {m.module_path}\n\n"
        "Deterministic facts:\n"
        "Files in module (paths only):\n"
        f"{files}\n\n"
        "Depends on modules:\n"
        f"{out_deps}\n\n"
        "Depended on by modules:\n"
        f"{in_deps}\n\n"
        "External packages used by this module (from import analysis):\n"
        f"{ext}\n"
    )


def build_module_prompt(ctx: ExplanationContext, module: ModuleFacts, *, limits: ExplanationLimits) -> str:
    prompt = f"""
You are the VibeAnalytix Explanation Engine (MVP).

Rules (MANDATORY):
- You MUST explain only the module facts provided below.
- You MUST NOT invent functions/classes or internal logic (no raw source is provided).
- DO NOT include raw file contents.
- If unsure, say "Not enough deterministic data to conclude X."
- Keep the explanation beginner-friendly.

Output format (Markdown) with these headings in order:
1. Module Purpose (plain-language)
2. How It Fits In The Project
3. Key Files (paths + what they likely represent; avoid guessing beyond names)
4. Dependencies (modules + external packages)
5. What To Explore Next (3 bullets)

{_render_module_facts(module, limits)}
""".strip(
        "\n"
    )
    return _truncate_prompt(prompt, max_chars=limits.max_prompt_chars)

