"""Zero-token prompt handoff engine for Documentary Creator.

Builds ready-to-paste prompts for Antigravity or Codex instead of calling paid
cloud LLM APIs directly, and applies pasted (or workspace-written) JSON
results back into normal project artifacts.
"""
from __future__ import annotations

import datetime
import json
import re
import time
from typing import Any

from agents.prompt_generator import project_style
from agents.scene_planner import count_units, split_subtitle_chunks
from agents.script_writer import script_markdown, target_words, words
from core.base_pipeline import apply_presenter_placement
from core.config import load_settings
from core.models import Scene, Status
from core.project_manager import Project, atomic_write_json
from core.taiwan_mandarin import normalize_to_taiwan_mandarin
from core.visual_plan import VISUAL_PLAN_TREATMENTS
from providers.llm.base import extract_json

PROMPT_HANDOFF_PROVIDER = "antigravity_codex"
PROMPT_HANDOFF_ALIASES = frozenset({
    "antigravity_codex",
    "antigravity",
    "codex",
    "prompt_handoff",
})
PAID_LLM_PROVIDERS = frozenset({
    "gemini",
    "gemini_search",
    "gemini_4_carbon",
    "gemini-4-carbon",
    "gemini-4-hydrogen",
    "gemini_4_hydrogen",
    "gemini-4-neon",
    "gemini_4_neon",
    "openai_compat",
    "gpt-6.2-astra",
    "gpt-6.2-sol",
    "gpt-6-luna",
})

SUPPORTED_TASKS = frozenset({
    "stage14",
    "research",
    "world_setting",
    "fact_check",
    "script",
    "script_fact_check",
    "scenes",
    "prompts",
    "visual_plan",
    "scene_alignment",
    "youtube_metadata",
    "thumbnail_copy",
})

_TASK_TITLES = {
    "stage14": "Stages 1–4 Complete Plan (Research → Script → Scenes → Prompts)",
    "research": "Stage 1: Topic Research & World Setting",
    "world_setting": "Stage 1: World Setting Spec (English)",
    "fact_check": "Stage 1: Research Fact Check",
    "script": "Stage 2: Narration Script",
    "script_fact_check": "Stage 2: Script Fact Check",
    "scenes": "Stage 3: Storyboard & Visual Bible",
    "prompts": "Stage 4: Visual Image Prompts (English)",
    "visual_plan": "Stage 3/4: Per-Scene Visual Treatment Plan",
    "scene_alignment": "Scene Narration vs. Prompt Alignment Check",
    "youtube_metadata": "YouTube Title, 5-Tier SEO Tags, Growth Brief & Launch Kit",
    "thumbnail_copy": "High-CTR Thumbnail Copy (Traditional Chinese)",
}

_TASK_SCHEMA_HINTS = {
    "stage14": "documentary-stage1-4-v1 JSON with title, main_question, sources, script[].scenes[]",
    "research": "JSON with main_question, audience, narrative_angle, emotional_arc, key_concepts, misconceptions, interesting_facts, narrative_structure, sources, world_setting",
    "world_setting": "JSON with temporal_era, environment_reality, key_settings, ensemble_specs, negative_anachronisms[]",
    "fact_check": "JSON with overall_status, summary, claims[], prc_sources_removed[], taiwan_mandarin_notes",
    "script": "JSON with title, topic, sections[{name, text}]",
    "script_fact_check": "JSON with overall_status, summary, claims[], issues[]",
    "scenes": "JSON with visual_bible{} and scenes[{scene_id, section, narration, visual_description, camera_motion, transition, entities, search_keyword}]",
    "prompts": "JSON with prompts[{scene_id, prompt, negative}]",
    "visual_plan": "JSON with scenes[{scene_id, recommended, reason, reuse_scene_id}]",
    "scene_alignment": "JSON with scene_id, score (0-100), explanation, suggestion",
    "youtube_metadata": "JSON with best_title, title_candidates[], tags[], description, growth_brief{}, launch_kit{}",
    "thumbnail_copy": "JSON with top_kicker, main_title, left_line1, left_line2, right_line1, right_line2",
}


def is_prompt_handoff_provider(name: str | None) -> bool:
    """Return True when a configured LLM stage uses Antigravity/Codex prompt handoff."""
    if not name:
        return False
    return str(name).strip().lower() in PROMPT_HANDOFF_ALIASES


def is_paid_llm_provider(name: str | None) -> bool:
    """Return True when a provider ID refers to a paid/token-charged cloud LLM API."""
    if not name:
        return False
    low = str(name).strip().lower()
    if low in PAID_LLM_PROVIDERS:
        return True
    return low.startswith(("gemini", "gpt-", "openai", "claude", "anthropic"))


def normalize_agent_target(target: str | None) -> str:
    """Normalize target agent name to 'antigravity' or 'codex'."""
    return "codex" if str(target or "").strip().lower() == "codex" else "antigravity"


def _agent_label(agent_target: str) -> str:
    return "Codex" if normalize_agent_target(agent_target) == "codex" else "Antigravity"


def _parse_json_payload(raw_json: str) -> Any:
    """Parse pasted JSON from Antigravity/Codex, tolerating BOM, prose, or markdown fences."""
    cleaned = str(raw_json or "").lstrip("\ufeff").strip()
    if not cleaned:
        raise ValueError("JSON input is empty. Paste the JSON output from Antigravity or Codex.")
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        try:
            return extract_json(cleaned)
        except Exception as exc:
            raise ValueError(f"Could not parse valid JSON: {exc}") from exc


def _is_traditional_chinese(language: str) -> bool:
    low = (language or "").lower()
    return any(
        tok in low
        for tok in ("chinese", "mandarin", "traditional", "taiwan", "繁體", "正體", "中文", "國語", "華語")
    )


def _agent_preamble(
    agent_target: str,
    project_id: str | None,
    task: str,
    apply_endpoint: str,
) -> str:
    label = _agent_label(agent_target)
    if project_id:
        workspace_note = (
            f"1. **Workspace Mode ({label} with local repo access)**: Save your valid JSON output to a temporary file or pass it directly to the running Webapp API:\n"
            f"   - `POST http://127.0.0.1:8000{apply_endpoint}` with JSON body `{{\"task\": \"{task}\", \"raw_json\": \"<JSON string>\"}}`, **or**\n"
            f"   - In Python: `from core.project_manager import Project; from core.prompt_handoff import apply_handoff_result; apply_handoff_result(Project(\"{project_id}\"), \"{task}\", raw_json_str)`\n"
            f"2. **Chat / Copy-Paste Mode**: Return **ONLY** one valid UTF-8 JSON object (no Markdown fences, no extra commentary) so I can paste it back into the Webapp UI."
        )
    else:
        workspace_note = (
            f"1. **Workspace Mode ({label} with local repo access)**: Submit your JSON object to `POST http://127.0.0.1:8000{apply_endpoint}` with body `{{\"type\": \"{task}\", \"raw_json\": \"<JSON string>\"}}`.\n"
            f"2. **Chat / Copy-Paste Mode**: Return **ONLY** one valid UTF-8 JSON object (no Markdown fences, no extra commentary) so I can paste it back into the Webapp UI."
        )
    return (
        f"# {label} Prompt Handoff — Zero Paid LLM API Tokens\n"
        f"You are executing task **`{task}`** for the local Documentary Creator webapp using **{label}** (do NOT call any paid external LLM API keys or charged token endpoints).\n\n"
        f"### Completion Options\n{workspace_note}\n"
    )


def _get_visual_style_info(project: Project, override_style: str | None = None) -> tuple[str, str]:
    settings = project.settings or {}
    video_cfg = settings.get("video") or {}
    style_key = (override_style or video_cfg.get("visual_style") or "plastic_model_kit").strip()
    all_styles = (load_settings() or {}).get("visual_styles") or {}
    style_obj = all_styles.get(style_key)
    if isinstance(style_obj, dict):
        desc = " | ".join(
            str(style_obj.get(k) or "").strip()
            for k in ("label", "style", "lighting", "lens", "mood")
            if style_obj.get(k)
        )
        return style_key, desc or style_key
    if isinstance(style_obj, str) and style_obj.strip():
        return style_key, style_obj.strip()
    return style_key, style_key


def _taiwan_mandarin_rules(language: str) -> str:
    if not _is_traditional_chinese(language):
        return f"- Write narration and headings in natural **{language}**."
    return (
        "- Use natural **Taiwan Traditional Chinese (台灣繁體中文與台灣慣用語)** only.\n"
        "- Avoid PRC terms (no 視頻, 軟件, 芯片, 特朗普, 網絡, 數據庫, etc. — use 影片, 軟體, 晶片, 川普, 網路, 資料庫).\n"
        "- Avoid filler phrases (其實呢, 值得一提的是, 也就是說).\n"
        "- Do NOT put thousands-separator commas inside spoken narration numbers (write `1000`, not `1,000`).\n"
        "- Omit inline stage directions, `[00:00-00:30]` timecodes, `Act 1` markers, and inline citations from spoken narration."
    )


def _user_research_block(project: Project) -> str:
    settings = project.settings or {}
    research_mode = str(settings.get("research_mode") or "auto").strip()
    user_research = str(settings.get("user_research") or "").strip()
    user_file = project.path("research", "user_research.md")
    if not user_research and user_file.exists():
        try:
            user_research = user_file.read_text(encoding="utf-8").strip()
        except Exception:
            pass
    if not user_research:
        return ""
    snippet = user_research[:8000]
    ref_note = (
        f" (full file at `projects/{project.id}/research/user_research.md`)"
        if len(user_research) > 8000 and user_file.exists()
        else ""
    )
    mode_note = (
        "Use ONLY this user-provided dossier as ground truth (do not contradict it)."
        if research_mode == "user_only"
        else "Prioritize this user-provided dossier and supplement with verified facts."
    )
    return f"\n### User Research Dossier (mode: `{research_mode}`){ref_note}\n{mode_note}\n```text\n{snippet}\n```\n"


def _author_take_block(project: Project) -> str:
    settings = project.settings or {}
    if not settings.get("include_author_take", True):
        return ""
    conclusion = str(settings.get("author_conclusion") or "").strip()
    if conclusion:
        return f"\n### Author's Take (What's My Take — include in final section)\n{conclusion}\n"
    return "\n### Author's Take (What's My Take)\nInclude a thoughtful first-person analytical closing reflection (no generic '總結來說' exit cues).\n"


def _travel_epilogue_rule_block(project: Project) -> str:
    settings = project.settings or {}
    video_cfg = settings.get("video") or {}
    aspect = str(settings.get("aspect_ratio") or video_cfg.get("aspect_ratio") or "16:9").strip()
    if aspect == "9:16":
        return ""
    raw_travel = settings.get("travel_guide_epilogue_historical")
    if raw_travel is None:
        raw_travel = (settings.get("animation") or {}).get("travel_guide_epilogue_historical", True)
    if not bool(raw_travel):
        return ""
    return (
        f"- **Famous Historical Battle Travel Guide Epilogue (Default Mandatory)**: Whenever the topic explains a famous historical battle, siege, or military campaign (long-form 16:9), you MUST append a 35–55s Modern Google Maps Battlefield Travel & Transit Guide Epilogue (`古戰場現代巡禮與交通指南` / 旅遊資訊) before `end_message` by authoring `projects/{project.id}/travel_epilogue.json` (3–6 real modern sites with nearest station, walking time, regional hub transit time, on-site landmarks, and non-100%-Kanji native names in `()`) and running `core/travel_epilogue.py` (`.venv/Scripts/python.exe -m core.travel_epilogue --spec projects/{project.id}/travel_epilogue.json --project-dir projects/{project.id} --step all`), plus adding the `MM:SS 古戰場現代巡禮與交通指南` chapter in `youtube_metadata.md`.\n"
    )


def _strip_title_prefix(title: str) -> str:
    return re.sub(r"^(?:\d+\s*分鐘[瞭了]解\s*[:：]\s*)+", "", title.strip(), flags=re.IGNORECASE).strip()


def build_stage_prompt(
    project: Project,
    task: str,
    *,
    agent_target: str = "antigravity",
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a complete prompt for a Documentary Creator LLM task and save it in the project."""
    clean_task = str(task or "").strip().lower()
    if clean_task not in SUPPORTED_TASKS:
        raise ValueError(f"Unsupported prompt handoff task '{task}'. Valid tasks: {sorted(SUPPORTED_TASKS)}")

    target = normalize_agent_target(agent_target)
    ext = extra if isinstance(extra, dict) else {}
    settings = project.settings or {}
    video_cfg = settings.get("video") or {}
    script_cfg = settings.get("script") or {}
    topic = str(project.data.topic or project.data.title or project.id).strip()
    title = str(project.data.title or topic).strip()
    language = str(video_cfg.get("language") or "Traditional Chinese").strip()
    duration_min = float(video_cfg.get("duration_minutes") or 5.0)
    wpm = float(script_cfg.get("speech_rate_wpm") or 250.0)
    budget = target_words(duration_min, wpm, language)
    style_key, style_desc = _get_visual_style_info(project, ext.get("visual_style"))
    apply_endpoint = f"/api/projects/{project.id}/prompt-handoff/apply"

    preamble = _agent_preamble(target, project.id, clean_task, apply_endpoint)
    lang_rules = _taiwan_mandarin_rules(language)

    if clean_task == "stage14":
        body = (
            f"\n## Task: Complete Documentary Stages 1–4 (`documentary-stage1-4-v1`)\n"
            f"- **Project ID**: `{project.id}`\n"
            f"- **Topic**: {topic}\n"
            f"- **Target Duration**: `{duration_min:g}` minutes\n"
            f"- **Target Spoken Budget**: ~**{budget}** spoken units (count each section's `text` once)\n"
            f"- **Language**: `{language}`\n"
            f"- **Visual Style**: `{style_key}` — {style_desc}\n"
            f"{_user_research_block(project)}"
            f"{_author_take_block(project)}\n"
            f"### Mandatory Quality Rules\n"
            f"{lang_rules}\n"
            f"- **Opening Hook (0–5s)**: ZERO greetings or filler; open immediately with a sharp question (`?`/`？`), concrete number contrast, or high-tension conflict hook.\n"
            f"- **First 30s Pacing**: Every scene starting within the first 30 seconds must be **3–7 seconds long** (never > 8s); split long paragraphs at natural clause boundaries into multiple scenes.\n"
            f"- **Multi-Phase Visual Progression & Dynamic Camera Variety**: Break battles, confrontations, and complex mechanisms into multi-phase action beats (staging → advance → clash/impact → turning point → aftermath) rather than static establishing shots; vary framing and camera motion purposefully across consecutive scenes (avoid repeating static or identical slow zoom shots across 3+ consecutive scenes).\n"
            f"- **Macro Context Map Intro & Figure Allegiance Cards**: For historical, battle, or geopolitical topics, open background context on a **macro national/regional strategic map** before cutting into local battlefields, and note each key historical figure's **name, role, and contemporary faction allegiance** at the time of the event whenever introduced.\n"
            f"- **Non-100%-Kanji Place-Name Rule**: If a Japanese/foreign location name lacks a 100% exact Kanji translation (e.g., contains kana like `ヶ`/`が`/`ノ`), append the original name in parentheses `()` (e.g., `佛根（仏ヶ根）`, `藤之丘（藤が丘）`, `星丘（星ヶ丘）`).\n"
            f"- **Strict 1:1 Map Proportion Rule**: Any 2D/tile map overlay or epilogue MUST use `core/map_tiles.py` (`compute_aspect_locked_tile_grid()`) to expand tile bounds to match the target panel aspect ratio BEFORE fetching (`|crop_ar - target_ar| < 0.005`, zero clamped stretching); 3D geographic maps must scale longitude by `cos(lat)`.\n"
            f"{_travel_epilogue_rule_block(project)}"
            f"- **Cross-Scene Casualty & Number Consistency**: NEVER claim a large force was totally annihilated (`全殲` / `幾乎全數覆沒` / `totally annihilated`) in one scene while citing much smaller actual losses (e.g., `折損約2500至3000人`) elsewhere — use `慘敗擊潰` / `徹底崩潰瓦解` when describing a rout rather than literal total annihilation.\n"
            f"- **100% Historical Fact Accuracy (Zero Fabrication & Zero Anachronisms)**: Every historical scene must explicitly define all 3 visual pillars in context of the narration: (1) **character costume & rank variety** (exact century armor/garment, headgear, plain foot-soldiers vs. officers — no clone horned generals or cross-culture hybrids), (2) **literal physical construction of period weapons/banners/props** (e.g., thin wooden cheek-stock matchlock tanegashima with no buttstock/magazine/scope, tall vertical rectangular nobori/sashimono banners with zero text, no flaming fantasy spears or European pennants), and (3) **background view matching the scene description** (exact terrain, fortifications, native architecture/foliage, time-of-day, troop orientation — e.g., standing bamboo take-taba shields on an earthwork rampart, NOT a WWI trench; Sengoku cloth jinmaku camp curtains, NOT a modern glass-window cabin).\n"
            f"- **Full-Horizon Battlefield Scale & Grounded Construction**: Never depict major trenches, walls, or fortifications as isolated miniature floating tabletop slabs surrounded by empty void; slice ONLY the foreground cross-section edge while extending terrain, earthworks, and armies continuously to the horizon with atmospheric fade, keep fortifications taller than troop trays, and grow constructed elements upward from their grounded base (never drop/float from mid-air).\n"
            f"- **Exact Narration Matching**: Each scene's `narration` MUST be copied consecutively from its section's `text`, keeping EVERY character, number, and punctuation mark so that concatenating all `scenes[].narration` in order equals `section.text`.\n"
            f"- **Pure English `image_prompt` (ZERO CJK)**: Every scene's `image_prompt` MUST be written strictly in ENGLISH describing subject, action, setting, composition, lighting, and visual style (`{style_key}`), landscape 16:9.\n"
            f"- **Verified Sources**: Include publisher, title, and URL for sources you actually consult; exclude unverified PRC propaganda sources.\n\n"
            f"### Required JSON Schema\n"
            f"Return exactly ONE valid UTF-8 JSON object matching:\n"
            f"{json.dumps({'format': 'documentary-stage1-4-v1', 'title': '影片標題', 'main_question': '核心疑問？', 'audience': '目標受眾', 'narrative_angle': '敘事角度', 'emotional_arc': '情緒曲線', 'key_concepts': ['概念1'], 'misconceptions': ['常見迷思1'], 'interesting_facts': ['硬事實1'], 'sources': [{'publisher': '來源媒體', 'title': '文章標題', 'url': 'https://example.com'}], 'world_setting': {'temporal_era': 'Contemporary', 'environment_reality': 'Realistic authentic setting', 'key_settings': 'Primary locations', 'ensemble_specs': 'Key people and attire', 'negative_anachronisms': []}, 'script': [{'name': 'Hook', 'text': '第一句？第二句。', 'scenes': [{'narration': '第一句？', 'image_prompt': 'Wide cinematic shot in the selected visual style, landscape 16:9.'}, {'narration': '第二句。', 'image_prompt': 'Close-up shot in the selected visual style, landscape 16:9.'}]}]}, ensure_ascii=False, indent=2)}\n"
        )
    elif clean_task == "research":
        body = (
            f"\n## Task: Stage 1 Research & World Setting\n"
            f"- **Project ID**: `{project.id}`\n"
            f"- **Topic**: {topic}\n"
            f"- **Duration / Language**: `{duration_min:g}` min / `{language}`\n"
            f"{_user_research_block(project)}\n"
            f"### Requirements\n"
            f"{lang_rules}\n"
            f"- All fields inside `world_setting` MUST be written strictly in **English** for image generation.\n"
            f"- Include verified, non-PRC primary/authoritative sources with publisher, title, and URL.\n\n"
            f"### Required JSON Schema\n"
            f"{json.dumps({'title': topic, 'main_question': '核心問題？', 'audience': '目標觀眾', 'narrative_angle': '切入視角', 'emotional_arc': '情緒起伏', 'memorable_moments': ['記憶點1'], 'key_concepts': ['核心概念1'], 'misconceptions': ['迷思1'], 'interesting_facts': ['關鍵事實1'], 'narrative_structure': [{'section': 'Hook', 'goal': '前5秒鉤子'}], 'sources': [{'publisher': 'Publisher', 'title': 'Title', 'url': 'https://example.com'}], 'world_setting': {'temporal_era': 'Exact era', 'environment_reality': 'Physical condition', 'key_settings': 'Primary indoor/outdoor settings', 'ensemble_specs': 'Demographics, numbers, attire', 'negative_anachronisms': ['forbidden modern elements']}}, ensure_ascii=False, indent=2)}\n"
        )
    elif clean_task == "world_setting":
        res_data = project.read_json("research/research.json", {})
        context = {
            "main_question": res_data.get("main_question", ""),
            "interesting_facts": (res_data.get("interesting_facts") or [])[:6],
            "existing_world_setting": res_data.get("world_setting") or {},
        }
        body = (
            f"\n## Task: Stage 1 World Setting Spec (Strict English)\n"
            f"- **Project ID**: `{project.id}`\n"
            f"- **Topic**: {topic}\n"
            f"- **Context**:\n```json\n{json.dumps(context, ensure_ascii=False, indent=2)}\n```\n\n"
            f"### Requirements\n"
            f"- Write ALL fields strictly in vivid **ENGLISH** descriptors for SDXL/FLUX/Gemini image generation (zero CJK).\n"
            f"- Be historically and physically exact: accurate era, destruction/condition state, architecture, demographics/attire, and explicit negative anachronisms.\n\n"
            f"### Required JSON Schema\n"
            f"{json.dumps({'temporal_era': '1945-1946 Post-WWII or Contemporary', 'environment_reality': 'Authentic physical environment condition', 'key_settings': 'Indoor/outdoor architectural locations', 'ensemble_specs': 'Exact demographics, count, gender, nationality, attire', 'negative_anachronisms': ['forbidden anachronism 1']}, ensure_ascii=False, indent=2)}\n"
        )
    elif clean_task == "fact_check":
        res_data = project.read_json("research/research.json", {})
        body = (
            f"\n## Task: Stage 1 Research Fact Check\n"
            f"- **Project ID**: `{project.id}` (also saved at `projects/{project.id}/research/research.json`)\n"
            f"- **Topic**: {topic}\n"
            f"- **Research Dossier**:\n```json\n{json.dumps(res_data, ensure_ascii=False, indent=2)[:10000]}\n```\n\n"
            f"### Requirements\n"
            f"- Verify every factual claim, number, date, and multiplier against authoritative non-PRC sources.\n"
            f"- Flag PRC state-media or unreliable sources in `prc_sources_removed`.\n"
            f"- Note any non-Taiwan Mandarin wording in `taiwan_mandarin_notes`.\n\n"
            f"### Required JSON Schema\n"
            f"{json.dumps({'overall_status': 'pass | warn | fail', 'summary': '查核總結', 'claims': [{'claim': '待查陳述', 'status': 'verified | questionable | inaccurate', 'evidence': '查證依據', 'correction': '修正建議', 'source_url': 'https://example.com'}], 'prc_sources_removed': [], 'taiwan_mandarin_notes': ''}, ensure_ascii=False, indent=2)}\n"
        )
    elif clean_task == "script":
        res_data = project.read_json("research/research.json", {})
        body = (
            f"\n## Task: Stage 2 Narration Script\n"
            f"- **Project ID**: `{project.id}`\n"
            f"- **Topic**: {topic}\n"
            f"- **Target Duration / Budget**: `{duration_min:g}` min / ~**{budget}** spoken units\n"
            f"- **Language**: `{language}`\n"
            f"- **Research Summary** (`projects/{project.id}/research/research.json`):\n```json\n{json.dumps(res_data, ensure_ascii=False, indent=2)[:9000]}\n```\n"
            f"{_author_take_block(project)}\n"
            f"### Mandatory Script Rules\n"
            f"{lang_rules}\n"
            f"- First sentence (0–5s): sharp question, number contrast, or high-tension conflict hook; ZERO greetings.\n"
            f"- **100% Historical Fact Accuracy (Zero Fabrication & Zero Anachronisms)**: Every historical date, year, battle chronology, troop size, casualty figure, commander allegiance, weapon/tactic, treaty, and geographic claim MUST strictly match verified historical consensus (zero invented events/dialogue/wipeout exaggerations; label scholarly ranges explicitly).\n"
            f"{_travel_epilogue_rule_block(project)}"
            f"- Keep Act 1 / Hook compact (<= 25 seconds), reveal the core payoff in the second half (Open Loop → Delayed Payoff).\n"
            f"- Do not end with abrupt exit cues like '總結來說' or '以上就是'.\n\n"
            f"### Required JSON Schema\n"
            f"{json.dumps({'title': title, 'topic': topic, 'sections': [{'name': 'Hook', 'text': '開場第一句？'}, {'name': 'Main Point 1', 'text': '完整旁白內容。'}]}, ensure_ascii=False, indent=2)}\n"
        )
    elif clean_task == "script_fact_check":
        scr_data = project.read_json("script/script.json", {})
        res_data = project.read_json("research/research.json", {})
        body = (
            f"\n## Task: Stage 2 Script Fact Check\n"
            f"- **Project ID**: `{project.id}`\n"
            f"- **Topic**: {topic}\n"
            f"- **Script** (`projects/{project.id}/script/script.json`):\n```json\n{json.dumps(scr_data, ensure_ascii=False, indent=2)[:8000]}\n```\n"
            f"- **Research Baseline** (`projects/{project.id}/research/research.json`):\n```json\n{json.dumps(res_data, ensure_ascii=False, indent=2)[:4000]}\n```\n\n"
            f"### Requirements\n"
            f"- **100% Historical Fact Accuracy (Zero Fabrication & Zero Anachronisms)**: Audit EVERY date, year, battle order, troop count, casualty figure, commander role & contemporary faction allegiance, weapon/tactic, treaty, and geographic relationship against verified non-PRC historical consensus. Flag ANY fabricated detail, wrong affiliation, timeline inversion, or anachronism as `inaccurate` with an exact `correction`.\n\n"
            f"### Required JSON Schema\n"
            f"{json.dumps({'overall_status': 'pass | warn | fail', 'summary': '腳本查核總結', 'claims': [{'claim': '腳本中的陳述', 'status': 'verified | questionable | inaccurate', 'evidence': '依據', 'correction': '修正建議'}], 'issues': []}, ensure_ascii=False, indent=2)}\n"
        )
    elif clean_task == "scenes":
        scr_data = project.read_json("script/script.json", {})
        res_data = project.read_json("research/research.json", {})
        body = (
            f"\n## Task: Stage 3 Storyboard & Visual Bible\n"
            f"- **Project ID**: `{project.id}`\n"
            f"- **Topic**: {topic}\n"
            f"- **Visual Style**: `{style_key}` — {style_desc}\n"
            f"- **World Setting**:\n```json\n{json.dumps(res_data.get('world_setting') or {}, ensure_ascii=False, indent=2)}\n```\n"
            f"- **Script** (`projects/{project.id}/script/script.json`):\n```json\n{json.dumps(scr_data, ensure_ascii=False, indent=2)[:10000]}\n```\n\n"
            f"### Requirements\n"
            f"- Split narration strictly at natural sentence/clause boundaries, preserving exact wording.\n"
            f"- Scenes starting in the first 30 seconds MUST be 3–7 seconds long (never > 8s).\n"
            f"- **Multi-Phase Visual Progression & Dynamic Camera Variety**: Break battles, confrontations, and complex mechanisms into multi-phase action beats (staging → advance → clash/impact → turning point → aftermath) rather than static establishing shots; vary `camera_motion` purposefully across consecutive scenes (do NOT repeat `static` or identical `slow_zoom_in` across 3+ consecutive scenes).\n"
            f"- **Macro Context Map Intro & Figure Allegiance Cards**: For historical, battle, or geopolitical topics, open background context on a **macro national/regional strategic map** before cutting into local battlefields, and note each key historical figure's **name, role, and contemporary faction allegiance** at the time of the event whenever introduced.\n"
            f"- **Non-100%-Kanji Place-Name Rule**: If a Japanese/foreign location name lacks a 100% exact Kanji translation (e.g., contains kana like `ヶ`/`が`/`ノ`), append the original name in parentheses `()` (e.g., `佛根（仏ヶ根）`, `藤之丘（藤が丘）`, `星丘（星ヶ丘）`).\n"
            f"- **Strict 1:1 Map Proportion Rule**: Any 2D/tile map overlay or epilogue MUST use `core/map_tiles.py` (`compute_aspect_locked_tile_grid()`) to expand tile bounds to match the target panel aspect ratio BEFORE fetching (`|crop_ar - target_ar| < 0.005`, zero clamped stretching); 3D geographic maps must scale longitude by `cos(lat)`.\n"
            f"{_travel_epilogue_rule_block(project)}"
            f"- **Cross-Scene Casualty & Number Consistency**: NEVER claim a large force was totally annihilated (`全殲` / `幾乎全數覆沒` / `totally annihilated`) in one scene while citing much smaller actual losses (e.g., `折損約2500至3000人`) elsewhere — use `慘敗擊潰` / `徹底崩潰瓦解` when describing a rout rather than literal total annihilation.\n"
            f"- **100% Historical Fact Accuracy (Zero Fabrication & Zero Anachronisms)**: Every historical scene must explicitly define all 3 visual pillars in context of the narration: (1) **character costume & rank variety** (exact century armor/garment, headgear, plain foot-soldiers vs. officers — no clone horned generals or cross-culture hybrids), (2) **literal physical construction of period weapons/banners/props** (e.g., thin wooden cheek-stock matchlock tanegashima with no buttstock/magazine/scope, tall vertical rectangular nobori/sashimono banners with zero text, no flaming fantasy spears or European pennants), and (3) **background view matching the scene description** (exact terrain, fortifications, native architecture/foliage, time-of-day, troop orientation — e.g., standing bamboo take-taba shields on an earthwork rampart, NOT a WWI trench; Sengoku cloth jinmaku camp curtains, NOT a modern glass-window cabin).\n"
            f"- **Full-Horizon Battlefield Scale & Grounded Construction**: Never depict major trenches, walls, or fortifications as isolated miniature floating tabletop slabs surrounded by empty void; slice ONLY the foreground cross-section edge while extending terrain, earthworks, and armies continuously to the horizon with atmospheric fade, keep fortifications taller than troop trays, and grow constructed elements upward from their grounded base (never drop/float from mid-air).\n"
            f"- Write `visual_description` and `visual_bible` entities strictly in **English**.\n"
            f"- Allowed `camera_motion`: `slow_zoom_in`, `slow_zoom_out`, `pan_left`, `pan_right`, `pan_up`, `pan_down`, `push_in`, `pull_out`, `static`.\n"
            f"- Allowed `transition`: `crossfade`, `fadeblack`, `dissolve`, `wipeleft`, `slideleft`, `cut`.\n\n"
            f"### Required JSON Schema\n"
            f"{json.dumps({'visual_bible': {'entities': [{'name': 'Recurring Entity', 'description': 'English consistent appearance description'}]}, 'scenes': [{'scene_id': 1, 'section': 'Hook', 'narration': '逐字旁白片段', 'visual_description': 'English visual description of the scene', 'camera_motion': 'slow_zoom_in', 'transition': 'crossfade', 'entities': ['Recurring Entity'], 'search_keyword': None}]}, ensure_ascii=False, indent=2)}\n"
        )
    elif clean_task == "prompts":
        bible = project.read_json("scenes/visual_bible.json", {"entities": []})
        res_data = project.read_json("research/research.json", {})
        scenes_summary = [
            {
                "scene_id": s.scene_id,
                "section": s.section,
                "narration": s.narration,
                "visual_description": s.visual_description,
                "entities": s.entities,
            }
            for s in project.scenes
        ]
        body = (
            f"\n## Task: Stage 4 Visual Image Prompts (Strict English, ZERO CJK)\n"
            f"- **Project ID**: `{project.id}`\n"
            f"- **Topic**: {topic}\n"
            f"- **Target Visual Style**: `{style_key}` — {style_desc}\n"
            f"- **World Setting**:\n```json\n{json.dumps(res_data.get('world_setting') or {}, ensure_ascii=False, indent=2)}\n```\n"
            f"- **Visual Bible**:\n```json\n{json.dumps(bible, ensure_ascii=False, indent=2)[:3000]}\n```\n"
            f"- **Scenes** (`projects/{project.id}/scenes/scenes.json`):\n```json\n{json.dumps(scenes_summary, ensure_ascii=False, indent=2)[:12000]}\n```\n\n"
            f"### Requirements\n"
            f"- Produce ONE finished **pure English** `prompt` per scene (ZERO CJK/Chinese characters).\n"
            f"- Depict exactly what the scene's narration describes, honoring `world_setting`, recurring entities, lighting, lens, composition, and `{style_key}` style, landscape 16:9.\n"
            f"- **Active Motion, Scale & Atmospheric Depth**: Depict live mid-action momentum, convincing crowd/unit/environmental scale, layered foreground/midground/background depth, and atmospheric cues (dust, smoke, sparks, dynamic lighting) matching the exact narrative beat rather than static centered portraits.\n"
            f"- **100% Historical Fact Accuracy (Zero Fabrication & Zero Anachronisms)**: Specify all 3 visual pillars in context of the scene description: (1) **character costume & rank variety** (exact century armor/clothing, plain troops vs. officers, no clone horned helmets or cross-culture hybrids), (2) **literal physical construction of period weapons/banners/props** (e.g., wooden cheek-stock matchlock tanegashima arquebus with brass bands & slow-match cord, NO shoulder buttstock/box magazine/scope; tall vertical rectangular nobori/sashimono banners with zero gibberish text, NO European triangular pennants or flaming fantasy spears), and (3) **background view matching the narration** (exact terrain, fortifications, native foliage, time-of-day, troop direction — NO WWI trenches or modern glass-window cabins). For historical hero keyframes, do NOT use fast 4-step `flux/schnell`; use high-fidelity models (`nano-banana-2.1`, `fal-ai/flux-pro/v1.1`, or `fal-ai/flux/dev`) and visually audit every keyframe against all 3 pillars before animating.\n"
            f"- Include forbidden anachronisms and quality exclusions in `negative`.\n\n"
            f"### Required JSON Schema\n"
            f"{json.dumps({'prompts': [{'scene_id': 1, 'prompt': 'Wide eye-level view in the target style, landscape 16:9.', 'negative': 'text, watermark, blurry, anachronisms'}]}, ensure_ascii=False, indent=2)}\n"
        )
    elif clean_task == "visual_plan":
        scenes_summary = [
            {
                "scene_id": s.scene_id,
                "section": s.section,
                "narration": s.narration,
                "visual_description": s.visual_description,
                "media_source": s.media_source,
                "is_presenter": s.is_presenter,
            }
            for s in project.scenes
        ]
        body = (
            f"\n## Task: Per-Scene Visual Treatment Plan\n"
            f"- **Project ID**: `{project.id}`\n"
            f"- **Topic**: {topic}\n"
            f"- **Allowed Treatments**: `generated`, `authentic`, `reuse`, `graphic`, `presenter`\n"
            f"- **Scenes**:\n```json\n{json.dumps(scenes_summary, ensure_ascii=False, indent=2)[:12000]}\n```\n\n"
            f"### Required JSON Schema\n"
            f"{json.dumps({'scenes': [{'scene_id': 1, 'recommended': 'generated', 'reason': 'Concise reason', 'reuse_scene_id': None}]}, ensure_ascii=False, indent=2)}\n"
        )
    elif clean_task == "scene_alignment":
        scene_id = ext.get("scene_id")
        narration = str(ext.get("narration") or "").strip()
        image_prompt = str(ext.get("image_prompt") or "").strip()
        body = (
            f"\n## Task: Scene Narration vs. Image Prompt Alignment Audit\n"
            f"- **Project ID**: `{project.id}`\n"
            f"- **Scene ID**: `{scene_id}`\n"
            f"- **Narration**: {narration}\n"
            f"- **Image Prompt**: {image_prompt}\n\n"
            f"### Requirements\n"
            f"- Judge strictly whether the image prompt depicts the specific events, subjects, and meaning in the narration (ignore generic style words).\n"
            f"- Score 0–100 (100 = direct, specific match).\n\n"
            f"### Required JSON Schema\n"
            f"{json.dumps({'scene_id': scene_id, 'score': 85, 'explanation': 'One concise sentence identifying concrete matches or gaps.', 'suggestion': 'Concise English prompt correction, or empty string.'}, ensure_ascii=False, indent=2)}\n"
        )
    elif clean_task == "youtube_metadata":
        scr_excerpt = ""
        try:
            scr = project.read_json("script/script.json", {})
            if isinstance(scr, dict) and scr.get("sections"):
                scr_excerpt = "\n".join(
                    f"[{s.get('name', '')}] {s.get('text', '')}" for s in scr["sections"]
                )[:2600]
            if not scr_excerpt and project.scenes:
                scr_excerpt = "\n".join((s.narration or "") for s in project.scenes[:12])[:2600]
        except Exception:
            scr_excerpt = ""
        actual_min = max(1, round((project.data.total_duration_seconds or duration_min * 60) / 60))
        body = (
            f"\n## Task: YouTube Metadata, 5-Tier SEO Tags, Growth Brief & First-Hour Launch Kit\n"
            f"- **Project ID**: `{project.id}`\n"
            f"- **Topic / Current Title**: {title}\n"
            f"- **Approx Duration**: ~`{actual_min}` minutes\n"
            f"- **Script Excerpt**:\n```text\n{scr_excerpt or topic}\n```\n\n"
            f"### Requirements (Max Bait & Retention Focus)\n"
            f"{lang_rules}\n"
            f"- **Titles**: Produce 3 distinct high-CTR open-loop angles (number contrast / counter-intuitive twist / high-tension crisis). Length 20–30 Traditional Chinese chars. NO `5分鐘瞭解:` prefix. Never spoil the final answer. Ban textbook words (深度解析, 全面了解, 帶你認識, 介紹, 探討, 懶人包).\n"
            f"- **Tags**: 5-tier Taiwan SEO tags (core, long-tail questions, EN+ZH entities, topic cluster, channel brand), total <= 480 chars.\n"
            f"- **Description**: First paragraph in first-person (80–150 chars) with natural Taiwan search keywords in sentence 1; include 00:00 chapters (>= 45s each) and 3–5 hashtags.\n"
            f"- **Growth Brief**: Concrete audience, <1s click reason, recommended next video + specific benefit.\n"
            f"- **Launch Kit**: Task-driven pinned comment, 3 reply-with-a-question templates, and 1 community post draft.\n\n"
            f"### Required JSON Schema\n"
            f"{json.dumps({'best_title': '最強點擊誘餌標題？', 'title_candidates': ['標題1', '標題2', '標題3'], 'tags': ['核心詞', '長尾問句'], 'description': '第一人稱搜尋友善簡介...\\n\\n00:00 開場\\n#標籤1 #標籤2 #標籤3', 'growth_brief': {'target_audience': '目標受眾', 'click_reason': '<1秒點擊理由', 'next_step_video_title': '下一支推薦影片', 'next_step_video_url': '', 'next_step_benefit': '具體收穫'}, 'launch_kit': {'pinned_comment': '任務型置頂留言', 'reply_question_templates': ['反問1', '反問2', '反問3'], 'community_post': '社群貼文草稿'}}, ensure_ascii=False, indent=2)}\n"
        )
    else:  # thumbnail_copy
        scr_excerpt = ""
        try:
            scr = project.read_json("script/script.json", {})
            if isinstance(scr, dict) and scr.get("sections"):
                scr_excerpt = " ".join(s.get("text", "") for s in scr["sections"][:3])[:1200]
            if not scr_excerpt and project.scenes:
                scr_excerpt = " ".join(s.narration for s in project.scenes[:8])[:1200]
        except Exception:
            scr_excerpt = ""
        body = (
            f"\n## Task: High-CTR YouTube Thumbnail Copy (Mobile 168×94 Optimized)\n"
            f"- **Project ID**: `{project.id}`\n"
            f"- **Title / Topic**: {title}\n"
            f"- **Script Excerpt**:\n```text\n{scr_excerpt or topic}\n```\n\n"
            f"### Requirements\n"
            f"{lang_rules}\n"
            f"- Complement the video title (do NOT repeat the exact title).\n"
            f"- Keep `main_title` punchy (4–7 Chinese chars) and each subtitle line ultra-short (<= 8 chars) for mobile 168×94 legibility.\n\n"
            f"### Required JSON Schema\n"
            f"{json.dumps({'top_kicker': '短標籤', 'main_title': '4到7字大標', 'left_line1': '左副標1', 'left_line2': '左副標2', 'right_line1': '右副標1', 'right_line2': '右副標2'}, ensure_ascii=False, indent=2)}\n"
        )

    prompt = preamble + body
    prompt_file = project.path("prompts", f"handoff_{clean_task}.md")
    prompt_file.parent.mkdir(parents=True, exist_ok=True)
    prompt_file.write_text(prompt, encoding="utf-8")

    return {
        "status": "prompt_ready",
        "project_id": project.id,
        "task": clean_task,
        "agent_target": target,
        "title": _TASK_TITLES[clean_task],
        "prompt": prompt,
        "prompt_path": project.rel(prompt_file),
        "apply_endpoint": apply_endpoint,
        "schema_hint": _TASK_SCHEMA_HINTS[clean_task],
    }


def build_topic_discover_prompt(
    topic_type: str,
    existing_topics: list[str] | None = None,
    *,
    agent_target: str = "antigravity",
) -> dict[str, Any]:
    """Build a zero-token Antigravity/Codex prompt for discovering a trending, AI, or history topic."""
    raw_type = str(topic_type or "trend").strip().lower()
    if raw_type in ("ai", "ai_news", "ai_tech", "ai_technology"):
        norm_type = "ai"
        label = "Global AI Technology Frontier (全球 AI 科技前沿)"
        focus = (
            "Propose ONE viral, technically rigorous topic about recent global AI breakthroughs "
            "(reasoning models, AI agents, robotics, AI chips/TSMC CoWoS/HBM4, world models, on-device SLMs, or scientific AI)."
        )
    elif raw_type in ("history", "dynasty", "dynasty_trivia", "chinese_dynasty"):
        norm_type = "history"
        label = "Chinese Dynasty Trivia & History (朝代冷知識歷史)"
        focus = (
            "Propose ONE captivating, curiosity-driven topic about Chinese dynasty trivia, imperial daily life, "
            "ancient military/engineering tech, or debunking famous historical myths, backed by real historical texts."
        )
    else:
        norm_type = "trend"
        label = "Live Trending Topic (時事科技熱搜)"
        focus = (
            "Pick or synthesize ONE high-interest, viral educational documentary or tech explainer topic "
            "grounded in the live Google Trends signals below."
        )

    target = normalize_agent_target(agent_target)
    exclude = [str(t).strip() for t in (existing_topics or []) if str(t).strip()][:15]
    raw_trends: list[dict[str, Any]] = []
    trends_block = ""
    if norm_type == "trend":
        try:
            from agents.trend_researcher import fetch_online_trends
            raw_trends = fetch_online_trends() or []
        except Exception:
            raw_trends = []
        if raw_trends:
            compact = [
                {
                    "query": t.get("query"),
                    "traffic": t.get("traffic"),
                    "headline": t.get("headline"),
                    "url": t.get("url"),
                    "source": t.get("source"),
                    "geo": t.get("geo"),
                }
                for t in raw_trends[:10]
            ]
            trends_block = (
                f"\n### Live Google Trends Signals (fetched free via RSS)\n"
                f"```json\n{json.dumps(compact, ensure_ascii=False, indent=2)}\n```\n"
            )

    preamble = _agent_preamble(target, None, norm_type, "/api/topics/queue/import")
    exclude_block = (
        f"\n### Already Queued Topics to Exclude\n{json.dumps(exclude, ensure_ascii=False)}\n"
        if exclude
        else ""
    )
    schema = {
        "topic": "高點擊率台灣繁體中文標題（禁用「5分鐘瞭解:」前綴）",
        "logline": "1-2 句吸引人的核心解說摘要。",
        "category": "分類標籤",
        "recommended_duration": 5.0,
        "recommended_style": "tech_schematic",
        "proof": {
            "platform": "來源平台",
            "metrics": "熱度或佐證指標",
            "headline": "引述新聞標題或典籍記載",
            "url": "https://example.com",
            "source_name": "媒體或文獻名稱",
            "why_popular": "為何觀眾會忍不住點進來觀看",
        },
    }
    prompt = (
        f"{preamble}\n"
        f"## Task: Topic Discovery — {label}\n"
        f"{focus}\n"
        f"{trends_block}"
        f"{exclude_block}\n"
        f"### Requirements\n"
        f"- All Chinese fields MUST use **Taiwan Traditional Chinese (台灣繁體中文)**.\n"
        f"- Do NOT add `5分鐘瞭解:` or `X分鐘瞭解:` prefix to `topic`.\n"
        f"- `recommended_style`: one of `plastic_model_kit`, `tech_schematic`, `photorealistic_cinema`, `cinematic_documentary`, `hyperreal_3d`.\n"
        f"- Include real, verifiable source URLs in `proof.url`.\n\n"
        f"### Required JSON Schema\n"
        f"{json.dumps(schema, ensure_ascii=False, indent=2)}\n"
    )
    return {
        "status": "prompt_ready",
        "topic_type": norm_type,
        "agent_target": target,
        "title": f"Topic Discovery: {label}",
        "prompt": prompt,
        "raw_trends_count": len(raw_trends),
        "apply_endpoint": "/api/topics/queue/import",
    }


def _clear_pending_handoff(project: Project, task: str | None = None) -> None:
    pending = project.data.settings.get("pending_prompt_handoff")
    if isinstance(pending, dict):
        if task is None or pending.get("task") in (task, "stage14") or pending.get("stage") == task:
            project.data.settings.pop("pending_prompt_handoff", None)


def apply_handoff_result(
    project: Project,
    task: str,
    raw_json: str,
    *,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Validate and apply an Antigravity/Codex JSON response into project artifacts."""
    clean_task = str(task or "").strip().lower()
    if clean_task not in SUPPORTED_TASKS:
        raise ValueError(f"Unsupported prompt handoff task '{task}'.")

    ext = extra if isinstance(extra, dict) else {}
    settings = project.settings or {}
    video_cfg = settings.get("video") or {}
    script_cfg = settings.get("script") or {}
    language = str(video_cfg.get("language") or "Traditional Chinese")
    wpm = float(script_cfg.get("speech_rate_wpm") or 250.0)

    if clean_task == "stage14":
        from core.documentary_pipeline import _creator_json_dossier
        from core.stage14_import import parse_stage14, save_stage14

        parsed_obj = _parse_json_payload(raw_json)
        canonical_raw = json.dumps(parsed_obj, ensure_ascii=False)
        package, scenes = parse_stage14(canonical_raw, language, wpm)
        imported = _creator_json_dossier(canonical_raw, preserve_narration=True)
        if not imported:
            raise ValueError("Stage 1–4 package is missing valid main_question or script sections.")
        save_stage14(project, package, scenes, *imported)
        _clear_pending_handoff(project, "stage14")
        project.data.state = "paused"
        project.save()
        return {
            "stage": "prompts",
            "scenes_count": len(scenes),
            "word_count": imported[1].get("word_count", 0),
            "title": project.data.title,
        }

    data = _parse_json_payload(raw_json)

    if clean_task == "research":
        if not isinstance(data, dict):
            raise ValueError("Research JSON must be an object.")
        if data.get("title"):
            project.data.title = str(data["title"]).strip()
        ws = data.get("world_setting")
        if isinstance(ws, dict) and not isinstance(ws.get("negative_anachronisms"), list):
            ws["negative_anachronisms"] = []
        project.write_json("research/research.json", data)
        project.set_stage("research", Status.COMPLETED, done=1, total=1, duration_override=0.1)
        _clear_pending_handoff(project, "research")
        project.activity("Applied Stage 1 research from Antigravity/Codex prompt handoff.")
        project.save()
        return {"research": data}

    if clean_task == "world_setting":
        if not isinstance(data, dict):
            raise ValueError("World setting JSON must be an object.")
        ws = {
            "temporal_era": str(data.get("temporal_era") or "Contemporary").strip(),
            "environment_reality": str(data.get("environment_reality") or "Realistic authentic environment").strip(),
            "key_settings": str(data.get("key_settings") or "").strip(),
            "ensemble_specs": str(data.get("ensemble_specs") or "").strip(),
            "negative_anachronisms": (
                [str(x).strip() for x in data["negative_anachronisms"] if str(x).strip()]
                if isinstance(data.get("negative_anachronisms"), list)
                else [s.strip() for s in str(data.get("negative_anachronisms") or "").splitlines() if s.strip()]
            ),
        }
        res_data = project.read_json("research/research.json", {})
        if not isinstance(res_data, dict):
            res_data = {}
        res_data["world_setting"] = ws
        project.write_json("research/research.json", res_data)
        project.save()
        return {"world_setting": ws}

    if clean_task == "fact_check":
        if not isinstance(data, dict):
            raise ValueError("Fact check JSON must be an object.")
        project.write_json("research/fact_check_report.json", data)
        project.save()
        return {"report": data}

    if clean_task == "script":
        if not isinstance(data, dict) or not isinstance(data.get("sections"), list) or not data["sections"]:
            raise ValueError("Script JSON must contain a non-empty 'sections' array.")
        cleaned_sections = []
        for idx, sec in enumerate(data["sections"], 1):
            if not isinstance(sec, dict) or not str(sec.get("text") or "").strip():
                raise ValueError(f"Section {idx} must include non-empty 'text'.")
            cleaned_sections.append({
                "name": str(sec.get("name") or f"Section {idx}").strip(),
                "text": str(sec["text"]).strip(),
            })
        wc = sum(words(s["text"]) for s in cleaned_sections)
        dur_min = float(video_cfg.get("duration_minutes") or 5.0)
        script_obj = {
            "topic": str(data.get("topic") or project.data.topic).strip(),
            "title": str(data.get("title") or project.data.title or project.data.topic).strip(),
            "sections": cleaned_sections,
            "word_count": wc,
            "target_words": int(data.get("target_words") or target_words(dur_min, wpm, language)),
            "taiwan_mandarin_verified": _is_traditional_chinese(language),
        }
        project.data.title = script_obj["title"]
        for fname in ("script", "script_original", "script_final"):
            atomic_write_json(project.path("script", f"{fname}.json"), script_obj)
        md = script_markdown(script_obj)
        for fname in ("script", "script_original", "script_final"):
            project.write_text(f"script/{fname}.md", md)
        project.set_stage("script", Status.COMPLETED, done=wc, total=script_obj["target_words"], duration_override=0.1)
        _clear_pending_handoff(project, "script")
        project.activity("Applied Stage 2 script from Antigravity/Codex prompt handoff.")
        project.save()
        return {"script": script_obj}

    if clean_task == "script_fact_check":
        if not isinstance(data, dict):
            raise ValueError("Script fact check JSON must be an object.")
        project.write_json("script/script_fact_check_report.json", data)
        project.save()
        return {"report": data}

    if clean_task == "scenes":
        raw_scenes = data.get("scenes") if isinstance(data, dict) else data
        if not isinstance(raw_scenes, list) or not raw_scenes:
            raise ValueError("Scenes JSON must be an array or an object with a non-empty 'scenes' array.")
        if isinstance(data, dict) and isinstance(data.get("visual_bible"), dict):
            project.write_json("scenes/visual_bible.json", data["visual_bible"])
        rate = max(0.5, target_words(1, wpm, language) / 60.0)
        prev_by_id = {s.scene_id: s for s in project.scenes}
        built: list[Scene] = []
        for idx, row in enumerate(raw_scenes, 1):
            if not isinstance(row, dict) or not str(row.get("narration") or "").strip():
                raise ValueError(f"Scene {idx} must include non-empty 'narration'.")
            sid = int(row.get("scene_id") or idx)
            narration = str(row["narration"]).strip()
            vdesc = str(row.get("visual_description") or row.get("visual_prompt") or row.get("prompt") or "").strip()
            sc = Scene(
                scene_id=sid,
                section=str(row.get("section") or "").strip(),
                narration=narration,
                estimated_duration=float(row.get("estimated_duration") or max(1.0, round(count_units(narration) / rate, 2))),
                subtitle_chunks=split_subtitle_chunks(narration),
                visual_description=vdesc,
                visual_prompt=str(row.get("visual_prompt") or row.get("prompt") or vdesc).strip(),
                prompt=str(row.get("prompt") or "").strip(),
                camera_motion=str(row.get("camera_motion") or "slow_zoom_in").strip(),
                transition=str(row.get("transition") or "crossfade").strip(),
                entities=[str(e).strip() for e in (row.get("entities") or []) if str(e).strip()],
                search_keyword=str(row["search_keyword"]).strip() if row.get("search_keyword") else None,
            )
            prev = prev_by_id.get(sid)
            if prev and prev.narration.strip() == narration:
                sc.voice_profile = prev.voice_profile
                sc.audio = prev.audio.model_copy(deep=True)
                sc.audio_duration = prev.audio_duration
            built.append(sc)
        built = apply_presenter_placement(
            built,
            settings.get("presenter_placement"),
            settings.get("default_avatar"),
            project_voice_profile=settings.get("voice_profile"),
        )
        project.set_scenes(built)
        project.set_stage("scenes", Status.COMPLETED, done=len(built), total=len(built), duration_override=0.1)
        _clear_pending_handoff(project, "scenes")
        project.activity("Applied Stage 3 scenes from Antigravity/Codex prompt handoff.")
        project.save()
        return {"scenes_count": len(built)}

    if clean_task == "prompts":
        rows = data.get("prompts") if isinstance(data, dict) else data
        if not isinstance(rows, list) or not rows:
            raise ValueError("Prompts JSON must be an array or an object with a non-empty 'prompts' array.")
        seed = int(settings.get("seed", 12345))
        style_key_override = ext.get("visual_style")
        style_settings = {**settings, "visual_styles": (load_settings() or {}).get("visual_styles", {})}
        if style_key_override:
            style_settings = {
                **style_settings,
                "video": {**(style_settings.get("video") or {}), "visual_style": style_key_override},
            }
        style = project_style(style_settings, seed)
        project.data.style = style
        by_id: dict[int, dict[str, Any]] = {}
        for item in rows:
            if isinstance(item, dict) and item.get("scene_id") is not None and str(item.get("prompt") or "").strip():
                by_id[int(item["scene_id"])] = item
        if not by_id:
            raise ValueError("No valid prompt entries found (each needs 'scene_id' and non-empty 'prompt').")

        out_prompts = []
        updated = 0
        for sc in project.scenes:
            entry = by_id.get(sc.scene_id)
            if entry:
                prompt_text = str(entry["prompt"]).strip()
                neg_text = str(entry.get("negative") or "").strip()
                sc.prompt = prompt_text
                sc.visual_prompt = prompt_text
                sc.negative_prompt = neg_text
                sc.visual_style = style["key"]
                sc.seed = sc.seed or (seed + sc.scene_id)
                sc.image.meta = dict(sc.image.meta or {})
                sc.image.meta.pop("prompt_stale", None)
                updated += 1
            out_prompts.append({
                "scene_id": sc.scene_id,
                "prompt": sc.prompt or "",
                "visual_prompt": sc.visual_prompt or sc.prompt or "",
                "negative": sc.negative_prompt or "",
                "seed": sc.seed or (seed + sc.scene_id),
                "style_key": style["key"],
            })
        project.save_scenes()
        project.write_json("prompts/image_prompts.json", out_prompts)
        project.set_stage("prompts", Status.COMPLETED, done=len(out_prompts), total=len(out_prompts), duration_override=0.1)
        _clear_pending_handoff(project, "prompts")
        project.activity("Applied Stage 4 visual prompts from Antigravity/Codex prompt handoff.")
        project.save()
        return {"prompts_updated": updated, "style_key": style["key"]}

    if clean_task == "visual_plan":
        rows = data.get("scenes") if isinstance(data, dict) else data
        if not isinstance(rows, list):
            raise ValueError("Visual plan JSON must contain a 'scenes' array.")
        scenes_by_id = {s.scene_id: s for s in project.scenes}
        plans = []
        for row in rows:
            if not isinstance(row, dict) or row.get("scene_id") is None:
                continue
            sid = int(row["scene_id"])
            sc = scenes_by_id.get(sid)
            if sc is None:
                continue
            rec = str(row.get("recommended") or "generated").strip().lower()
            if rec not in VISUAL_PLAN_TREATMENTS:
                rec = "generated"
            plan = {
                "version": 1,
                "scene_id": sid,
                "recommended": rec,
                "selected": rec,
                "reason": str(row.get("reason") or "").strip(),
                "reuse_scene_id": row.get("reuse_scene_id"),
                "ai_reviewed": True,
            }
            sc.meta = dict(sc.meta or {})
            sc.meta["visual_plan"] = plan
            plans.append(plan)
        project.save_scenes()
        project.save()
        return {"plans": plans}

    if clean_task == "scene_alignment":
        if not isinstance(data, dict) or not isinstance(data.get("score"), (int, float)):
            raise ValueError("Scene alignment JSON must include numeric 'score' and 'explanation'.")
        score = max(0, min(100, int(data["score"])))
        return {
            "scene_id": data.get("scene_id", ext.get("scene_id")),
            "score": score,
            "explanation": str(data.get("explanation") or "").strip(),
            "suggestion": str(data.get("suggestion") or "").strip(),
        }

    if clean_task == "youtube_metadata":
        if not isinstance(data, dict):
            raise ValueError("YouTube metadata JSON must be an object.")
        raw_title = normalize_to_taiwan_mandarin(str(project.data.title or project.data.topic or "").strip())
        best_title = _strip_title_prefix(normalize_to_taiwan_mandarin(str(data.get("best_title") or data.get("title") or "").strip()))
        cands = [
            _strip_title_prefix(normalize_to_taiwan_mandarin(str(c).strip()))
            for c in (data.get("title_candidates") or data.get("candidates") or [])
            if str(c).strip()
        ]
        if best_title and best_title not in cands:
            cands.insert(0, best_title)
        tags = [
            normalize_to_taiwan_mandarin(str(t).strip())
            for t in (data.get("tags") or [])
            if str(t).strip()
        ]
        description = normalize_to_taiwan_mandarin(str(data.get("description") or "").strip())
        if best_title:
            project.data.settings["youtube_luring_title_cache"] = {
                "raw_title": raw_title,
                "best_title": best_title,
                "candidates": cands,
            }
        if tags:
            project.data.settings["youtube_seo_tags_cache"] = {
                "tags": tags,
                "source": "prompt_handoff",
            }
        growth_brief = None
        if isinstance(data.get("growth_brief"), dict):
            from core.growth_checklist import save_growth_brief
            growth_brief = save_growth_brief(project, data["growth_brief"])
        launch_kit = None
        if isinstance(data.get("launch_kit"), dict):
            lk = data["launch_kit"]
            launch_kit = {
                "pinned_comment": normalize_to_taiwan_mandarin(str(lk.get("pinned_comment") or "").strip()),
                "reply_question_templates": [
                    normalize_to_taiwan_mandarin(str(q).strip())
                    for q in (lk.get("reply_question_templates") or [])
                    if str(q).strip()
                ],
                "community_post": normalize_to_taiwan_mandarin(str(lk.get("community_post") or "").strip()),
            }
            project.data.settings["youtube_launch_kit_cache"] = launch_kit
        project.save()
        return {
            "best_title": best_title,
            "title_candidates": cands,
            "tags": tags,
            "description": description,
            "growth_brief": growth_brief,
            "launch_kit": launch_kit,
        }

    # thumbnail_copy
    if not isinstance(data, dict):
        raise ValueError("Thumbnail copy JSON must be an object.")
    keys = ("top_kicker", "main_title", "left_line1", "left_line2", "right_line1", "right_line2")
    copy_dict = {k: normalize_to_taiwan_mandarin(str(data.get(k) or "").strip()) for k in keys}
    if not any(copy_dict.values()):
        raise ValueError("Thumbnail copy JSON must include at least one non-empty copy field.")
    thumb_cfg = dict(project.data.settings.get("thumbnail_config") or {})
    thumb_cfg.update(copy_dict)
    thumb_cfg["clear_text"] = False
    project.data.settings["thumbnail_config"] = thumb_cfg
    project.save()
    return {"copy": copy_dict}


def import_topic_queue_item(raw_json: str, topic_type: str = "trend") -> dict[str, Any]:
    """Import one or more topic objects from Antigravity/Codex JSON into data/topic_queue.json."""
    from agents.trend_researcher import load_topic_queue, save_topic_queue

    parsed = _parse_json_payload(raw_json)
    items = parsed if isinstance(parsed, list) else [parsed]
    if not items:
        raise ValueError("Topic JSON must contain at least one topic object.")

    raw_type = str(topic_type or "trend").strip().lower()
    norm_type = (
        "ai_technology" if raw_type in ("ai", "ai_news", "ai_tech", "ai_technology")
        else ("dynasty_trivia" if raw_type in ("history", "dynasty", "dynasty_trivia", "chinese_dynasty") else "trending")
    )
    queue = load_topic_queue()
    imported: list[dict[str, Any]] = []
    now_iso = datetime.datetime.now().isoformat()
    base_ms = int(time.time() * 1000)

    for idx, entry in enumerate(items):
        if not isinstance(entry, dict):
            raise ValueError(f"Topic item {idx + 1} must be a JSON object.")
        topic_text = _strip_title_prefix(normalize_to_taiwan_mandarin(str(entry.get("topic") or "").strip()))
        if not topic_text:
            raise ValueError(f"Topic item {idx + 1} is missing non-empty 'topic'.")
        proof = entry.get("proof") if isinstance(entry.get("proof"), dict) else {}
        if proof.get("why_popular"):
            proof = {**proof, "why_popular": normalize_to_taiwan_mandarin(str(proof["why_popular"]))}
        rec = {
            "id": str(entry.get("id") or f"tq_{base_ms + idx}"),
            "type": str(entry.get("type") or norm_type),
            "topic": topic_text,
            "logline": normalize_to_taiwan_mandarin(str(entry.get("logline") or "").strip()),
            "category": normalize_to_taiwan_mandarin(str(entry.get("category") or "深度專題").strip()),
            "recommended_duration": float(entry.get("recommended_duration") or 5.0),
            "recommended_style": str(entry.get("recommended_style") or "tech_schematic").strip(),
            "proof": proof,
            "created_at": now_iso,
        }
        queue.insert(0, rec)
        imported.append(rec)

    save_topic_queue(queue)
    return {
        "topic": imported[0],
        "imported_count": len(imported),
        "queue": queue,
    }
