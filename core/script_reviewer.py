"""Independent information-density review for generated scripts."""
from __future__ import annotations
from datetime import datetime, timezone
from typing import Any
from providers.llm import LLMClient
from core.pricing import estimate_llm_cost

def _validate(data: Any) -> dict[str, Any]:
    if not isinstance(data, dict) or not isinstance(data.get("final_script"), dict):
        raise ValueError("Review response must include final_script")
    if not isinstance(data["final_script"].get("sections"), list):
        raise ValueError("final_script must preserve sections")
    data.setdefault("high_risk", False)
    data.setdefault("items", [])
    data.setdefault("sources", [])
    return data


def _is_ancient_story(research: dict[str, Any]) -> bool:
    """Ancient-story reviews do not block generation on unresolved fact checks."""
    research_type = str(research.get("type", "")).lower()
    if research_type in {"dynasty_trivia", "dynasty", "ancient_history", "ancient_story"}:
        return True
    world_setting = research.get("world_setting") or {}
    era = str(world_setting.get("temporal_era", "")).lower() if isinstance(world_setting, dict) else ""
    return any(term in era for term in ("ancient", "dynasty", "bc", "bce", "han", "tang", "song", "ming", "qing"))

def review_script(project, script: dict[str, Any], research: dict[str, Any], on_request=None) -> dict[str, Any]:
    ancient_story = _is_ancient_story(research)
    settings = getattr(getattr(project, "data", None), "settings", {}) or {}
    strict_historical = bool((settings.get("script") or {}).get("strict_historical_accuracy", True))
    author_conclusion = str(settings.get("author_conclusion") or "").strip()
    system = ("You are a discerning documentary story editor. Improve information density, entertainment, and memorability: "
              "remove repetition, filler, vague adjectives, generic transitions and unsupported claims, but preserve vivid evidence-based scenes, "
              "useful suspense, emotional progression, surprising contrasts, and distinctive moments that make the story stick. "
              "Do not flatten dramatic pacing into an encyclopedia summary or add sensationalism. "
              "For the opening, preserve the hook's allocated length, start with a concrete curiosity gap rather than a disclaimer or correction, "
              "and make the introduction advance to evidence without repeating stacked caveats. "
              "Keep any necessary uncertainty concise and next to the relevant evidence. "
              "Preserve essential context, caveats and meaningful opposing views. Never invent facts or sources. "
              "Preserve the creator's supplied conclusion and its core stance in the final concluding section. Return only JSON.")
    task = "Review and finalize this script; fact-check claims against research and cite reliable sources. Improve the curiosity arc, pacing, and evidence-based memorable payoff where weak."
    if ancient_story and not strict_historical:
        task += " This is an ancient/historical story: unresolved historical evidence must not set high_risk or block generation; preserve uncertainty as a caveat instead."
    prompt = {"task": task,
              "rules": ["Mark every paragraph keep, rewrite, delete, or verify.",
                        "Score entertainment and memorability; retain concrete scenes, reveals, contrasts, and emotional progression that are supported by evidence.",
                        "Ensure the opening creates a specific curiosity gap and the ending pays it off with a distinctive, non-generic impression.",
                        "Keep the Hook and Introduction concise; do not open with a correction or disclaimer, and do not repeat caveats across adjacent sentences.",
                        "Preserve section length budgets; the first concrete clue should appear in the opening, not after a long preamble.",
                        "100% Historical Fact Fidelity: EVERY date, year, troop strength, casualty figure, commander allegiance, battle sequence, weapon/tactic, treaty, and geographic claim MUST strictly match verified historical facts. Never invent dramatized events, dialogue, or unsupported details; flag any unverified or inaccurate historical claim as high_risk and rewrite it to match verified history.",
                        "Cross-Scene Casualty & Number Consistency: NEVER describe a force as totally annihilated ('全殲' / '幾乎全數覆沒' / 'totally annihilated') if another section reports actual casualties far below that force's total size; distinguish total force size from actual killed/wounded losses.",
                        "Open Loop / Delayed Payoff: do not spoil the title's central answer, winner, or final reveal within the first 25 seconds; defer the core reveal to the second half.",
                        "Fast Act 1 Entry: keep Hook + Introduction concise so concrete Act 1 evidence starts within ~20-25 seconds (never a 60-90s preamble).",
                        "Analytical Neutrality: on political or controversial topics, replace loaded partisan or moralizing labels with objective, poll- or evidence-based framing to avoid alienating viewers mid-video.",
                        "Do not add sensationalism, fabricated details, or remove meaningful suspense merely to maximize brevity.",
                        "Set high_risk if a core conclusion changes, a key claim lacks support, or a high-impact topic remains uncertain.",
                        "Preserve the exact script schema and section order.",
                        "Preserve the creator's supplied conclusion and its core stance in the final concluding section."],
              "required": {"scores": {"information_density": 0, "necessity": 0, "credibility": 0, "clarity": 0, "entertainment": 0, "memorability": 0, "overall": 0},
                           "items": [], "sources": [], "high_risk": False, "risk_reasons": [], "final_script": script},
              "creator_conclusion": author_conclusion,
              "research": research, "script": script}
    client = LLMClient("script_review", on_request=on_request, json_retries=3, project_id=getattr(project, "id", ""))
    result = client.json(str(prompt), system=system, temperature=0.2, max_tokens=12000, validate=_validate)
    from agents.script_writer import fit_opening_sections
    from core.taiwan_mandarin import is_taiwan_mandarin
    language = (settings.get("video") or {}).get("language", "Traditional Chinese")
    result["final_script"] = fit_opening_sections(
        result["final_script"], settings, client, system,
        is_taiwan_mandarin(language, str(result["final_script"].get("topic", ""))))
    if ancient_story and not strict_historical and result.get("high_risk"):
        result["high_risk"] = False
        result["fact_check_confirmation_skipped"] = True
    usage = getattr(client.provider, "last_usage", {}) or {}
    model = usage.get("model") or getattr(client.provider, "model", "gpt-6-luna")
    result["metadata"] = {"model": model, "checked_at": datetime.now(timezone.utc).isoformat(),
                           "prompt_tokens": usage.get("prompt_tokens", 0), "completion_tokens": usage.get("completion_tokens", 0),
                           "total_tokens": usage.get("total_tokens", 0),
                           "estimated_cost_usd": estimate_llm_cost(model, usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0))[0]}
    return result
