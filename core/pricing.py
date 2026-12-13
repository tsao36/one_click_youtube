"""Cloud and local AI pricing catalog and per-stage cost calculation engine."""
from __future__ import annotations

import datetime
import logging
from typing import Any
from core.models import Status

DEFAULT_USD_TO_TWD = 32.0
TIER_MULTIPLIERS: dict[str, float] = {
    "batch": 0.5,
    "flex": 0.5,
    "standard": 1.0,
    "priority": 1.8,
}
GEMINI_38_FLASH_HIKE_DATE = datetime.date(2027, 1, 1)

log = logging.getLogger(__name__)

# Standard stages
STAGES = ["research", "script", "scenes", "prompts", "images", "voice", "music", "animation", "subtitles", "render"]

STAGE_META = {
    "research": {"title": "Stage 1: Research", "icon": "🔬", "category": "LLM & Search"},
    "script": {"title": "Stage 2: Narration Script", "icon": "📜", "category": "LLM Narration"},
    "scenes": {"title": "Stage 3: Scene Storyboard", "icon": "🎬", "category": "LLM Directing"},
    "prompts": {"title": "Stage 4: Visual Prompts", "icon": "🎨", "category": "LLM Prompting"},
    "images": {"title": "Stage 5: Image Generation", "icon": "🖼️", "category": "Image Diffusion"},
    "voice": {"title": "Stage 6: Voice Synthesis (TTS)", "icon": "🎙️", "category": "Audio & Speech"},
    "music": {"title": "Stage 7: Ambient Music", "icon": "🎶", "category": "Audio Atmosphere"},
    "animation": {"title": "Stage 8: Animation & Clips", "icon": "✨", "category": "Motion & Video"},
    "presenter": {"title": "Stage 7 (Avatar): Virtual Presenter", "icon": "🎭", "category": "Talking Avatar (Lip-Sync)"},
    "subtitles": {"title": "Stage 8: Subtitle Generation", "icon": "📝", "category": "Transcription"},
    "render": {"title": "Stage 9: Video Rendering", "icon": "⚡", "category": "FFmpeg Encoding"},
}

# Unit rates in USD
PRICING = {
    # LLM pricing per 1M tokens
    "llm": {
        "gemini-4-carbon": {"input_1m": 2.00, "output_1m": 10.00, "default_req": 0.0080, "is_cloud": True},
        "gemini_4_carbon": {"input_1m": 2.00, "output_1m": 10.00, "default_req": 0.0080, "is_cloud": True},
        "gemini-4-hydrogen": {"input_1m": 1.50, "output_1m": 7.50, "default_req": 0.0040, "is_cloud": True},
        "gemini_4_hydrogen": {"input_1m": 1.50, "output_1m": 7.50, "default_req": 0.0040, "is_cloud": True},
        "gemini-4-neon": {"input_1m": 3.00, "output_1m": 15.00, "cached_input_1m": 0.15, "default_req": 0.0180, "is_cloud": True},
        "gemini_4_neon": {"input_1m": 3.00, "output_1m": 15.00, "cached_input_1m": 0.15, "default_req": 0.0180, "is_cloud": True},
        # Gemini 3.8 Flash promo ($0.75/$3.75) expires Dec 31, 2026; doubles to $1.50/$7.50 on Jan 1, 2027.
        "gemini-3.8-flash": {"input_1m": 0.75, "output_1m": 3.75, "cached_input_1m": 0.075, "post_2027_input_1m": 1.50, "post_2027_output_1m": 7.50, "post_2027_cached_input_1m": 0.15, "default_req": 0.0045, "is_cloud": True},
        "gemini-flash-latest": {"input_1m": 0.75, "output_1m": 3.75, "cached_input_1m": 0.075, "post_2027_input_1m": 1.50, "post_2027_output_1m": 7.50, "post_2027_cached_input_1m": 0.15, "default_req": 0.0045, "is_cloud": True},
        "gemini-3.5-flash-lite": {"input_1m": 0.30, "output_1m": 2.50, "cached_input_1m": 0.03, "default_req": 0.0028, "is_cloud": True},
        "gemini-flash-lite-latest": {"input_1m": 0.30, "output_1m": 2.50, "cached_input_1m": 0.03, "default_req": 0.0028, "is_cloud": True},
        "gemini-3.5-flash": {"input_1m": 0.30, "output_1m": 2.50, "cached_input_1m": 0.03, "default_req": 0.0028, "is_cloud": True},
        "gemini-2.5-flash": {"input_1m": 0.15, "output_1m": 0.60, "cached_input_1m": 0.0375, "default_req": 0.0008, "is_cloud": True},
        "gemini-1.5-flash": {"input_1m": 0.075, "output_1m": 0.30, "default_req": 0.0006, "is_cloud": True},
        "gemini-1.5-pro": {"input_1m": 1.25, "output_1m": 5.00, "default_req": 0.0040, "is_cloud": True},
        "gemini": {"input_1m": 0.75, "output_1m": 3.75, "cached_input_1m": 0.075, "post_2027_input_1m": 1.50, "post_2027_output_1m": 7.50, "post_2027_cached_input_1m": 0.15, "default_req": 0.0045, "is_cloud": True},
        "gpt-4-hydrogen": {"input_1m": 1.50, "output_1m": 7.50, "default_req": 0.0040, "is_cloud": True},
        "gpt-4o": {"input_1m": 2.50, "output_1m": 10.00, "default_req": 0.0150, "is_cloud": True},
        # Default request estimates assume 1K input + 1K output tokens.
        "gpt-6.2-astra": {"input_1m": 8.00, "output_1m": 40.00, "default_req": 0.0480, "is_cloud": True},
        "gpt-6.2-sol": {"input_1m": 2.00, "output_1m": 10.00, "default_req": 0.0120, "is_cloud": True},
        "gpt-6-luna": {"input_1m": 0.0, "output_1m": 0.0, "default_req": 0.0, "is_cloud": True},
        "openai_compat": {"input_1m": 0.15, "output_1m": 0.60, "default_req": 0.0012, "is_cloud": True},
        "ollama": {"input_1m": 0.0, "output_1m": 0.0, "default_req": 0.0, "is_cloud": False},
        "local": {"input_1m": 0.0, "output_1m": 0.0, "default_req": 0.0, "is_cloud": False},
    },
    # Search grounding cost ($14.00 per 1,000 requests after 5,000/mo free quota)
    "search": {
        "gemini_search": 0.0140,
        "google_search": 0.0140,
    },
    # Image providers (per image generated)
    "images": {
        "gemini-2.5-flash-image": 0.039,    # Gemini 2.5 Flash Image (1,290 output tokens @ $30/1M)
        "minimax_video_01": 0.25,           # MiniMax Video-01 Dynamic Scene (~$0.05/sec, 5s clip)
        "minimax": 0.25,
        "canonical_character_portrait": 0.0, # Pre-existing local character anchor portrait (Free)
        "nano-banana-2.1": 0.0336,          # Backward-compatible alias for Nano Banana 2 Lite standard output
        "nano-banana-2": 0.067,             # Gemini 3.1 Flash Image, standard 1K output image
        "nano-banana-pro": 0.134,           # Gemini 3 Pro Image, standard 1K/2K output image
        "gemini-nano-banana-2.1": 0.0336,
        "gemini-3.1-flash-image": 0.067,
        "gemini-3.1-flash-lite-image": 0.0336,
        "nano-banana-2-lite": 0.0336,
        "nano-banana": 0.039,
        "banana": 0.039,
        "gpt-image-1": 0.080,               # OpenAI gpt-image-1 1536x1024 ($0.080)
        "gpt_image_1": 0.080,
        "imagen-3.0-generate-002": 0.040,   # Google Imagen 3.0 Generate 002 ($0.040)
        "imagen-30.0-generate-002": 0.040,
        "imagen_3_0_generate_002": 0.040,
        "dalle3": 0.040,                    # DALL-E 3 Standard ($0.040)
        "dall-e-3": 0.040,
        "openai": 0.040,
        "imagen3": 0.030,                   # Google Imagen 3 / Gemini Flash Image ($0.030)
        "imagen-3": 0.030,
        "gemini_image": 0.030,
        "fal-ai/flux-1/schnell": 0.003,     # Fal.ai FLUX.1 [schnell] ($0.003)
        "fal-ai/flux/schnell": 0.003,
        "flux-schnell": 0.003,
        "fal-flux-schnell": 0.003,
        "flux-1-schnell": 0.003,
        "stock": 0.0,                       # Online Stock Photos (Free)
        "comfyui": 0.0,                     # Local AMD GPU DirectML (Free)
        "placeholder": 0.0,
    },
    # Gemini image output rates for Batch API requests (per generated image).
    # Gemini Batch API is asynchronous; these rates must only be used when the
    # request was submitted through Batch API.
    "images_batch": {
        "gemini-2.5-flash-image": 0.0195,       # Deprecated Nano Banana, 1K output
        "gemini-3.1-flash-image": 0.034,        # Nano Banana 2, 1K output
        "gemini-3.1-flash-lite-image": 0.0168,  # Nano Banana 2 Lite, 1K output
        "gemini-3-pro-image": 0.067,            # Nano Banana Pro, 1K/2K output
    },
    # Gemini image prompt input rates per 1M tokens, for estimated prompt cost.
    "images_input_per_1m": {
        "gemini-2.5-flash-image": 0.15,
        "gemini-3.1-flash-image": 0.25,
        "gemini-3.1-flash-lite-image": 0.125,
        "gemini-3-pro-image": 1.0,
    },
    # TTS providers (per 1,000 characters)
    "tts": {
        "elevenlabs": 0.30,      # $0.30 per 1,000 characters
        "voai": 0.030,           # ~$0.03 per 1,000 characters (1 char = 1 point)
        "openai": 0.015,         # $0.015 per 1,000 characters (tts-1)
        "edge": 0.0,             # Microsoft Edge TTS (Free cloud)
        "edge_tts": 0.0,
        "bluemagpie": 0.0,       # Local TTS (Free)
        "moss_tts": 0.0,         # Local OpenMOSS MOSS-TTS (Free)
        "sapi": 0.0,             # Local Windows SAPI (Free)
    },
    # AI Video / Animation providers (per clip)
    "animation": {
        "veo": 0.20,             # Google Veo ($0.20/clip)
        "kling": 0.20,            # Kling AI ($0.20/clip)
        "runway": 0.25,          # Runway Gen-3 ($0.25/clip)
        "luma": 0.20,
        "kenburns": 0.0,         # Hardware AMF / CPU Ken Burns (Free)
        "comfyui_video": 0.0,    # Local GPU (Free)
    },
    # Virtual Presenter / Talking Avatar providers (per clip)
    "presenter": {
        "hedra_v3": 0.025,                                # Hedra Character-3 ($0.025/sec)
        "hedra": 0.025,
        "hedra-character-3": 0.025,
        "fal-ai/latentsync": 0.050,                       # Fal.ai LatentSync ($0.05/clip)
        "latentsync": 0.050,
        "fal-ai/kling-video/v1/standard/ai-avatar": 0.100,# Kling AI Avatar Standard ($0.10/clip)
        "kling_std": 0.100,
        "kling-video": 0.100,
        "fal-ai/kling-video/v1/pro/ai-avatar": 0.150,     # Kling AI Avatar Pro ($0.15/clip)
        "kling_pro": 0.150,
        "fal-ai/sadtalker": 0.020,                        # SadTalker ($0.02/clip)
        "sadtalker": 0.020,
        "local_fallback": 0.0,                            # Local FFmpeg / Ken Burns (Free)
        "local": 0.0,
    },
    # Subtitles
    "subtitles": {
        "openai_whisper": 0.006, # $0.006 per audio minute
        "local": 0.0,            # Local faster-whisper (Free)
    },
    # Render
    "render": {
        "h264_amf": 0.0,         # Local AMD AMF (Free)
        "libx264": 0.0,          # Local CPU (Free)
    }
}


def usd_to_twd(usd: float, fx_rate: float = DEFAULT_USD_TO_TWD) -> float:
    """Convert USD cost to TWD using the configured FX rate."""
    return round(float(usd) * float(fx_rate), 2)


def estimate_llm_cost(
    model_name: str,
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
    requests: int = 1,
    cached_tokens: int = 0,
    tier: str = "standard",
    as_of: datetime.date | None = None,
) -> tuple[float, str]:
    """Estimate cost for an LLM call or stage (including cached input, tier multiplier, and 2027 rate hikes)."""
    m_key = model_name.lower().strip()
    rate_info = PRICING["llm"].get(m_key)
    if not rate_info:
        # Longest-key match first so specific models (e.g. gemini-3.5-flash-lite) beat generic keys (gemini)
        for k, v in sorted(PRICING["llm"].items(), key=lambda kv: len(kv[0]), reverse=True):
            if k in m_key:
                rate_info = v
                break
    if not rate_info:
        rate_info = PRICING["llm"]["gemini-3.8-flash"] if ("gemini" in m_key or "flash" in m_key) else PRICING["llm"]["ollama"]

    if not rate_info.get("is_cloud", False):
        return 0.0, f"{model_name} (Local Free)"

    eff_date = as_of or datetime.date.today()
    post_2027 = eff_date >= GEMINI_38_FLASH_HIKE_DATE
    in_rate = rate_info["post_2027_input_1m"] if (post_2027 and "post_2027_input_1m" in rate_info) else rate_info["input_1m"]
    out_rate = rate_info["post_2027_output_1m"] if (post_2027 and "post_2027_output_1m" in rate_info) else rate_info["output_1m"]
    cached_rate = (
        rate_info["post_2027_cached_input_1m"]
        if (post_2027 and "post_2027_cached_input_1m" in rate_info)
        else rate_info.get("cached_input_1m", in_rate)
    )
    tier_mult = TIER_MULTIPLIERS.get((tier or "standard").lower().strip(), 1.0)

    if prompt_tokens > 0 or completion_tokens > 0:
        eff_cached = min(max(0, int(cached_tokens or 0)), max(0, int(prompt_tokens)))
        uncached_in = max(0, int(prompt_tokens) - eff_cached)
        cost = (
            (uncached_in * in_rate / 1_000_000.0)
            + (eff_cached * cached_rate / 1_000_000.0)
            + (completion_tokens * out_rate / 1_000_000.0)
        ) * tier_mult
        desc = f"{model_name} ({prompt_tokens:,} in, {completion_tokens:,} out)"
    else:
        cost = requests * rate_info.get("default_req", 0.0045) * tier_mult
        desc = f"{model_name} ({requests} req)"
    return cost, desc


def _presenter_rate_and_label(
    provider_name: str,
    dur: float,
    custom_rate: float = 0.0,
    is_cloud: bool = False,
) -> tuple[float, str, bool]:
    """Return (rate_usd, display_name, is_cloud_provider) for a virtual presenter provider."""
    p_key = (provider_name or "").lower().strip()
    if p_key in ("masked_speaker", "masked_video", "local_masked_speaker", "masked", "local_fallback", "local"):
        return 0.0, "Local FFmpeg (Free)", False

    rate = custom_rate
    if rate <= 0.0:
        if "hedra" in p_key:
            rate = round(0.025 * max(dur, 1.0), 4)
        elif p_key in PRICING["presenter"]:
            rate = PRICING["presenter"][p_key]
        else:
            for k, v in PRICING["presenter"].items():
                if k in p_key:
                    rate = v
                    break
        if rate == 0.0 and is_cloud:
            rate = 0.050

    cloud_flag = is_cloud or rate > 0.0
    if not cloud_flag:
        return 0.0, "Local FFmpeg (Free)", False

    disp_name = provider_name
    if "hedra" in p_key:
        disp_name = "Hedra Character-3"
    elif "latentsync" in p_key:
        disp_name = "LatentSync (fal.ai)"
    elif "kling" in p_key:
        disp_name = "Kling AI Avatar (fal.ai)"
    elif "sadtalker" in p_key:
        disp_name = "SadTalker (fal.ai)"
    return rate, disp_name, True


def _resolve_pending_presenter_provider(scene: Any, settings: dict, avatar_cache: dict[str, dict]) -> str:
    """Resolve the configured avatar provider for a pending presenter scene."""
    av_name = getattr(scene, "avatar_profile", None) or settings.get("default_avatar") or ""
    cache_key = str(av_name).strip().lower()
    if cache_key not in avatar_cache:
        prof = {}
        try:
            from generators.avatar_generator import load_avatar
            prof = load_avatar(av_name or None) or {}
        except Exception:
            prof = {}
        avatar_cache[cache_key] = prof
    prof = avatar_cache[cache_key]
    if prof:
        prov = prof.get("provider")
        if prov:
            return str(prov)
        return "masked_speaker" if prof.get("is_masked") else "fal-ai/sadtalker"
    return "fal-ai/latentsync"


def calculate_project_costs(project: Any) -> dict[str, Any]:
    """
    Examines project configuration, scene assets, and telemetry to calculate
    exact per-stage cloud cost and total sum in USD.
    """
    settings = getattr(project, "settings", {}) or {}
    data = getattr(project, "data", None)
    stage_models = settings.get("stage_models", {})
    cloud_enabled = bool(settings.get("cloud", {}).get("enabled", False))

    stage_costs: dict[str, float] = {}
    stage_details: dict[str, dict[str, Any]] = {}

    scenes = getattr(project, "scenes", []) or []
    scene_count = len(scenes)

    # Load actual recorded per-project LLM token/cost telemetry when available
    proj_id = str(getattr(project, "id", "") or getattr(data, "id", "") or "").strip()
    proj_stages: dict[str, dict[str, Any]] = {}
    if proj_id:
        try:
            from core.token_tracker import get_project_usage
            proj_stages = (get_project_usage(proj_id) or {}).get("stages", {}) or {}
        except Exception:
            proj_stages = {}

    def _actual_llm_stage(stage_key: str) -> tuple[float, str, str, dict[str, Any]] | None:
        st = proj_stages.get(stage_key)
        if not isinstance(st, dict) or st.get("requests", 0) <= 0:
            return None
        cost_val = float(st.get("cost_usd", 0.0))
        p_tok = int(st.get("prompt_tokens", 0))
        c_tok = int(st.get("completion_tokens", 0))
        th_tok = int(st.get("thoughts_tokens", 0))
        reqs = int(st.get("requests", 0))
        models = list((st.get("models") or {}).keys())
        prov_label = ", ".join(models) if models else stage_models.get(stage_key, "llm")
        thoughts_note = f" incl. {th_tok:,} thoughts" if th_tok > 0 else ""
        desc = f"{prov_label} ({p_tok:,} in, {c_tok:,} out{thoughts_note}; {reqs} reqs)"
        return cost_val, prov_label, desc, {
            "source": "actual",
            "prompt_tokens": p_tok,
            "completion_tokens": c_tok,
            "thoughts_tokens": th_tok,
            "cached_tokens": int(st.get("cached_tokens", 0)),
            "requests": reqs,
        }

    # 1. RESEARCH
    res_model = stage_models.get("research") or ("gemini_search" if cloud_enabled else "gemini")
    res_data = project.read_json("research/research.json", {}) if hasattr(project, "read_json") else {}
    has_res = bool(res_data)
    res_cost = 0.0
    res_desc = "Local / Skipped"
    if has_res:
        mode = res_data.get("mode", "")
        if mode == "gemini_4_carbon" or res_model == "gemini_4_carbon":
            base_cost, _ = estimate_llm_cost("gemini-4-carbon", prompt_tokens=1500, completion_tokens=2000, requests=1)
            search_grounding = PRICING["search"]["gemini_search"]
            res_cost = base_cost + search_grounding
            res_desc = "Gemini 4 Carbon + Google Search Grounding"
        elif mode in ("gemini-4-hydrogen", "gemini_4_hydrogen") or res_model in ("gemini-4-hydrogen", "gemini_4_hydrogen"):
            base_cost, _ = estimate_llm_cost("gemini-4-hydrogen", prompt_tokens=1500, completion_tokens=2000, requests=1)
            search_grounding = PRICING["search"]["gemini_search"]
            res_cost = base_cost + search_grounding
            res_desc = "Gemini 4 Hydrogen + Google Search Grounding"
        elif mode in ("gemini-4-neon", "gemini_4_neon") or res_model in ("gemini-4-neon", "gemini_4_neon"):
            base_cost, _ = estimate_llm_cost("gemini-4-neon", prompt_tokens=1500, completion_tokens=2000, requests=1)
            search_grounding = PRICING["search"]["gemini_search"]
            res_cost = base_cost + search_grounding
            res_desc = "Gemini 4 Neon + Google Search Grounding"
        elif mode == "gemini_search" or res_model == "gemini_search" or cloud_enabled:
            # Gemini search grounding + LLM generation
            base_cost, _ = estimate_llm_cost("gemini-3.8-flash", prompt_tokens=1200, completion_tokens=1500, requests=1)
            search_grounding = PRICING["search"]["gemini_search"]
            res_cost = base_cost + search_grounding
            res_desc = "Gemini 3.8 Flash + Google Search Grounding"
        elif "gemini" in res_model.lower():
            res_cost, res_desc = estimate_llm_cost("gemini-3.8-flash", prompt_tokens=800, completion_tokens=1200, requests=1)
        elif "openai" in res_model.lower() or "gpt-4-hydrogen" in res_model.lower():
            res_cost, res_desc = estimate_llm_cost("gpt-4-hydrogen", prompt_tokens=800, completion_tokens=1200, requests=1)
        else:
            res_desc = f"{res_model} (Local Compute)"
    stage_costs["research"] = round(res_cost, 5)
    res_actual = _actual_llm_stage("research")
    if res_actual:
        act_cost, act_prov, act_desc, act_meta = res_actual
        stage_costs["research"] = round(act_cost, 5)
        stage_details["research"] = {
            "cost": round(act_cost, 5),
            "provider": act_prov,
            "description": act_desc,
            "units": f"{act_meta['requests']} API calls ({act_meta['prompt_tokens'] + act_meta['completion_tokens']:,} tokens)",
            **act_meta,
        }
    else:
        stage_details["research"] = {
            "cost": round(res_cost, 5),
            "provider": res_model,
            "description": res_desc,
            "units": f"{1 if has_res else 0} research run",
            "source": "estimated",
        }

    # 2. SCRIPT
    scr_model = stage_models.get("script") or ("gemini" if cloud_enabled else "ollama")
    scr_data = project.read_json("script/script.json", {}) if hasattr(project, "read_json") else {}
    word_count = scr_data.get("word_count", 0) or sum(len(s.narration.split()) for s in scenes)
    scr_cost = 0.0
    scr_desc = "Local Compute"
    if scr_data:
        # Script is typically 2-3 LLM calls (outline + expansion), with input context ~2k tokens and output ~1.5k tokens
        approx_in = max(1500, word_count * 5)
        approx_out = max(800, int(word_count * 1.6))
        scr_cost, scr_desc = estimate_llm_cost(scr_model, prompt_tokens=approx_in, completion_tokens=approx_out, requests=2)
    stage_costs["script"] = round(scr_cost, 5)
    scr_actual = _actual_llm_stage("script")
    if scr_actual:
        act_cost, act_prov, act_desc, act_meta = scr_actual
        stage_costs["script"] = round(act_cost, 5)
        stage_details["script"] = {
            "cost": round(act_cost, 5),
            "provider": act_prov,
            "description": act_desc,
            "units": f"{word_count} words ({act_meta['requests']} calls, {act_meta['prompt_tokens'] + act_meta['completion_tokens']:,} tok)",
            **act_meta,
        }
    else:
        stage_details["script"] = {
            "cost": round(scr_cost, 5),
            "provider": scr_model,
            "description": scr_desc,
            "units": f"{word_count} words ({len(scr_data.get('sections', []))} sections)",
            "source": "estimated",
        }

    # 3. SCENES
    scenes_model = stage_models.get("scenes") or ("gemini" if cloud_enabled else "ollama")
    scenes_cost = 0.0
    scenes_desc = "Local Compute"
    if scene_count > 0:
        # Scene director + Visual Bible (~2 LLM calls)
        approx_in = 1800 + (scene_count * 80)
        approx_out = max(600, scene_count * 150)
        scenes_cost, scenes_desc = estimate_llm_cost(scenes_model, prompt_tokens=approx_in, completion_tokens=approx_out, requests=2)
    stage_costs["scenes"] = round(scenes_cost, 5)
    scenes_actual = _actual_llm_stage("scenes")
    if scenes_actual:
        act_cost, act_prov, act_desc, act_meta = scenes_actual
        stage_costs["scenes"] = round(act_cost, 5)
        stage_details["scenes"] = {
            "cost": round(act_cost, 5),
            "provider": act_prov,
            "description": act_desc,
            "units": f"{scene_count} scenes ({act_meta['requests']} calls, {act_meta['prompt_tokens'] + act_meta['completion_tokens']:,} tok)",
            **act_meta,
        }
    else:
        stage_details["scenes"] = {
            "cost": round(scenes_cost, 5),
            "provider": scenes_model,
            "description": scenes_desc,
            "units": f"{scene_count} storyboard scenes",
            "source": "estimated",
        }

    # 4. PROMPTS
    prompts_model = stage_models.get("prompts") or ("gemini" if cloud_enabled else "ollama")
    prompts_cost = 0.0
    prompts_desc = "Local Compute"
    if scene_count > 0:
        # Prompt batching (~1-2 LLM calls)
        approx_in = 1200 + (scene_count * 100)
        approx_out = max(500, scene_count * 180)
        prompts_cost, prompts_desc = estimate_llm_cost(prompts_model, prompt_tokens=approx_in, completion_tokens=approx_out, requests=max(1, scene_count // 6))
    stage_costs["prompts"] = round(prompts_cost, 5)
    prompts_actual = _actual_llm_stage("prompts")
    if prompts_actual:
        act_cost, act_prov, act_desc, act_meta = prompts_actual
        stage_costs["prompts"] = round(act_cost, 5)
        stage_details["prompts"] = {
            "cost": round(act_cost, 5),
            "provider": act_prov,
            "description": act_desc,
            "units": f"{scene_count} prompts ({act_meta['requests']} calls, {act_meta['prompt_tokens'] + act_meta['completion_tokens']:,} tok)",
            **act_meta,
        }
    else:
        stage_details["prompts"] = {
            "cost": round(prompts_cost, 5),
            "provider": prompts_model,
            "description": prompts_desc,
            "units": f"{scene_count} image prompts",
            "source": "estimated",
        }

    # 5. IMAGES
    img_prov_default = stage_models.get("images") or settings.get("images", {}).get("provider", "comfyui")
    img_cost = 0.0
    cloud_img_count = 0
    batch_img_count = 0
    standard_img_count = 0
    local_img_count = 0
    reused_img_count = 0
    img_prov_summary = []
    # Bucket key: (provider, model, billing_mode)
    img_buckets: dict[tuple[str, str, str], dict[str, Any]] = {}

    _provider_to_batch_model = {
        "nano-banana-pro": "gemini-3-pro-image",
        "nano-banana-2": "gemini-3.1-flash-image",
        "nano-banana-2.1": "gemini-3.1-flash-lite-image",
        "nano-banana-2-lite": "gemini-3.1-flash-lite-image",
        "gemini-nano-banana-2.1": "gemini-3.1-flash-lite-image",
        "gemini-2.5-flash-image": "gemini-2.5-flash-image",
        "gemini-3.1-flash-image": "gemini-3.1-flash-image",
        "gemini-3.1-flash-lite-image": "gemini-3.1-flash-lite-image",
        "gemini-3-pro-image": "gemini-3-pro-image",
    }

    for s in scenes:
        img_st = getattr(s, "image", None)
        meta = getattr(img_st, "meta", {}) or {} if img_st else {}
        p_name = str(meta.get("provider") or img_prov_default)
        p_key = p_name.lower().strip()
        unit_rate = PRICING["images"].get(p_key, 0.0)
        image_model = str(meta.get("model") or "").lower().strip()
        is_batch = str(meta.get("billing_mode") or "").lower().strip() == "batch"
        if is_batch and image_model in PRICING["images_batch"]:
            unit_rate = PRICING["images_batch"][image_model]
        # Check if actually completed
        is_done = getattr(img_st, "status", None) in ("COMPLETED", Status.COMPLETED if "Status" in globals() else "COMPLETED")
        if is_done and unit_rate > 0:
            prompt_chars = len(getattr(s, "prompt", "") or "") + len(getattr(s, "visual_description", "") or "")
            input_rate = PRICING["images_input_per_1m"].get(image_model, 0.0) if is_batch else 0.0
            estimated_input_tokens = max(0, round((prompt_chars + 2000) / 4)) if input_rate else 0
            input_cost = estimated_input_tokens * input_rate / 1_000_000
            scene_img_cost = unit_rate + input_cost
            img_cost += scene_img_cost
            cloud_img_count += 1
            billing_mode = "batch" if is_batch else "standard"
            if is_batch:
                batch_img_count += 1
                display_provider = (
                    "Nano Banana 2 Lite Batch API"
                    if (image_model == "gemini-3.1-flash-lite-image" or p_key == "nano-banana-2.1")
                    else f"{p_name} (Batch API)"
                )
            else:
                standard_img_count += 1
                display_provider = p_name
            if display_provider not in img_prov_summary:
                img_prov_summary.append(display_provider)

            batch_model_key = image_model or _provider_to_batch_model.get(p_key, "")
            batch_avail_rate = (
                PRICING["images_batch"].get(batch_model_key)
                if (not is_batch and batch_model_key in PRICING["images_batch"])
                else None
            )
            b_key = (p_name, image_model, billing_mode)
            if b_key not in img_buckets:
                img_buckets[b_key] = {
                    "provider": p_name,
                    "model": image_model or None,
                    "billing_mode": billing_mode,
                    "is_batch": is_batch,
                    "is_cloud": True,
                    "count": 0,
                    "unit_rate": unit_rate,
                    "input_cost": 0.0,
                    "cost": 0.0,
                    "batch_available_rate": batch_avail_rate,
                }
            img_buckets[b_key]["count"] += 1
            img_buckets[b_key]["input_cost"] += input_cost
            img_buckets[b_key]["cost"] += scene_img_cost
        elif is_done and p_key == "reused_image":
            reused_img_count += 1
            if "Reused existing still" not in img_prov_summary:
                img_prov_summary.append("Reused existing still")
            b_key = ("Reused existing still", image_model, "reused")
            if b_key not in img_buckets:
                img_buckets[b_key] = {
                    "provider": "Reused existing still",
                    "model": image_model or None,
                    "billing_mode": "reused",
                    "is_batch": False,
                    "is_cloud": False,
                    "count": 0,
                    "unit_rate": 0.0,
                    "input_cost": 0.0,
                    "cost": 0.0,
                    "batch_available_rate": None,
                }
            img_buckets[b_key]["count"] += 1
        elif is_done:
            local_img_count += 1
            if p_name not in img_prov_summary:
                img_prov_summary.append(p_name)
            b_key = (p_name, image_model, "free")
            if b_key not in img_buckets:
                img_buckets[b_key] = {
                    "provider": p_name,
                    "model": image_model or None,
                    "billing_mode": "free",
                    "is_batch": False,
                    "is_cloud": False,
                    "count": 0,
                    "unit_rate": 0.0,
                    "input_cost": 0.0,
                    "cost": 0.0,
                    "batch_available_rate": None,
                }
            img_buckets[b_key]["count"] += 1

    img_breakdown: list[dict[str, Any]] = []
    for item in img_buckets.values():
        b_cost = round(item["cost"], 4)
        share_pct = round((item["cost"] / img_cost) * 100.0, 1) if img_cost > 0 else 0.0
        img_breakdown.append({
            "provider": item["provider"],
            "model": item["model"],
            "billing_mode": item["billing_mode"],
            "is_batch": item["is_batch"],
            "is_cloud": item["is_cloud"],
            "count": item["count"],
            "unit_rate": round(item["unit_rate"], 6),
            "input_cost": round(item["input_cost"], 6),
            "cost": b_cost,
            "share_pct": share_pct,
            "batch_available_rate": item["batch_available_rate"],
        })
    img_breakdown.sort(key=lambda x: (-x["cost"], -x["count"], x["provider"]))

    if batch_img_count > 0 and standard_img_count > 0:
        img_units = f"{scene_count} scenes ({batch_img_count} batch, {standard_img_count} standard, {local_img_count} local, {reused_img_count} reused)"
    elif batch_img_count > 0:
        img_units = f"{scene_count} scenes ({batch_img_count} cloud batch, {local_img_count} local, {reused_img_count} reused)"
    elif standard_img_count > 0:
        img_units = f"{scene_count} scenes ({standard_img_count} cloud standard, {local_img_count} local, {reused_img_count} reused)"
    else:
        img_units = f"{scene_count} scenes ({cloud_img_count} cloud, {local_img_count} local, {reused_img_count} reused)"

    prov_str = ", ".join(img_prov_summary) if img_prov_summary else img_prov_default
    stage_costs["images"] = round(img_cost, 4)
    stage_details["images"] = {
        "cost": round(img_cost, 4),
        "provider": prov_str,
        "description": (f"{cloud_img_count} Cloud images ({batch_img_count} batch, {standard_img_count} standard), {local_img_count} Local/Free images, {reused_img_count} reused stills" if cloud_img_count else (f"{local_img_count} Local/Free images, {reused_img_count} reused stills" if local_img_count else f"{reused_img_count} reused stills; no new image generation")),
        "units": img_units,
        "batch_count": batch_img_count,
        "standard_count": standard_img_count,
        "free_count": local_img_count,
        "breakdown": img_breakdown,
    }

    # 6. VOICE (TTS)
    tts_prov_default = stage_models.get("voice") or settings.get("voice_profile", "bluemagpie")
    voice_cost = 0.0
    total_chars = 0
    voice_prov_summary = []

    for s in scenes:
        aud_st = getattr(s, "audio", None)
        is_done = getattr(aud_st, "status", None) in ("COMPLETED", Status.COMPLETED if "Status" in globals() else "COMPLETED")
        if not is_done:
            continue
        meta = getattr(aud_st, "meta", {}) or {}
        p_name = meta.get("provider") or tts_prov_default
        p_key = p_name.lower().strip()
        chars = len(getattr(s, "narration", "") or "")
        total_chars += chars

        disp_voice = "BlueMagpie (Local)"
        if "eleven" in p_key:
            voice_cost += (chars / 1000.0) * PRICING["tts"]["elevenlabs"]
            disp_voice = "ElevenLabs"
        elif "voai" in p_key:
            voice_cost += (chars / 1000.0) * PRICING["tts"]["voai"]
            disp_voice = "VoAI (絕好聲創)"
        elif "openai" in p_key:
            voice_cost += (chars / 1000.0) * PRICING["tts"]["openai"]
            disp_voice = "OpenAI TTS"
        elif "edge" in p_key:
            disp_voice = "Edge TTS (Free Cloud)"
        elif "cosy" in p_key or "cozy" in p_key:
            disp_voice = "CosyVoice (Local)"
        elif "moss" in p_key:
            disp_voice = "MOSS-TTS (Local)"
        elif "sapi" in p_key:
            disp_voice = "Windows SAPI (Local)"
        elif "bluemagpie" in p_key or "magpie" in p_key:
            disp_voice = "BlueMagpie (Local)"
        else:
            disp_voice = f"{p_name} (Local)"

        if disp_voice not in voice_prov_summary:
            voice_prov_summary.append(disp_voice)

    v_str = ", ".join(voice_prov_summary) if voice_prov_summary else tts_prov_default
    stage_costs["voice"] = round(voice_cost, 4)
    stage_details["voice"] = {
        "cost": round(voice_cost, 4),
        "provider": v_str,
        "description": f"{total_chars:,} characters synthesized",
        "units": f"{total_chars:,} chars ({len(scenes)} clips)"
    }

    # 7. ANIMATION (Non-presenter AI Video & Motion Graphics)
    anim_prov = stage_models.get("animation") or "kenburns"
    anim_cost = 0.0
    cloud_clips = 0
    anim_prov_summary = []
    non_presenter_scenes = [s for s in scenes if not (getattr(s, "is_presenter", False) or getattr(s, "visual_type", "") == "talking_head")]
    presenter_scenes = [s for s in scenes if (getattr(s, "is_presenter", False) or getattr(s, "visual_type", "") == "talking_head")]

    for s in non_presenter_scenes:
        anim_st = getattr(s, "animation", None)
        if not anim_st or getattr(anim_st, "status", None) not in ("COMPLETED", "completed") or not getattr(anim_st, "path", None):
            continue
        meta = getattr(anim_st, "meta", {}) or {}
        p_name = meta.get("provider") or anim_prov
        p_key = p_name.lower().strip()
        dur = float(meta.get("duration") or getattr(s, "audio_duration", 0.0) or 0.0)
        if "hedra" in p_key:
            anim_cost += round(0.025 * max(dur, 1.0), 4)
            cloud_clips += 1
            if "Hedra Character-3" not in anim_prov_summary:
                anim_prov_summary.append("Hedra Character-3")
        elif p_key in PRICING["animation"] and PRICING["animation"][p_key] > 0:
            anim_cost += PRICING["animation"][p_key]
            cloud_clips += 1
            if p_name not in anim_prov_summary:
                anim_prov_summary.append(p_name)

    stage_costs["animation"] = round(anim_cost, 4)
    stage_details["animation"] = {
        "cost": round(anim_cost, 4),
        "provider": ", ".join(anim_prov_summary) if anim_prov_summary else anim_prov,
        "description": f"{cloud_clips} AI Video clips" if cloud_clips else "Ken Burns 2.5D Motion (Hardware AMF - Free)",
        "units": f"{cloud_clips} cloud clips" if cloud_clips else f"{len(non_presenter_scenes)} motion scenes"
    }

    # 7b. VIRTUAL PRESENTER (Talking Avatar Lipsync)
    avatar_enabled = (
        project.is_avatar_enabled()
        if hasattr(project, "is_avatar_enabled")
        else (
            settings.get("avatar_enabled") is not False
            and settings.get("presenter_placement") not in ("none", "off", "disabled", False)
        )
    )
    custom_presenter_rate = float((settings.get("pricing") or {}).get("presenter_clip_usd", 0.0))
    presenter_cost = 0.0
    cloud_presenter_clips = 0
    local_presenter_clips = 0
    pending_cloud_clips = 0
    pending_local_clips = 0
    presenter_prov_summary = []
    total_presenter_seconds = 0.0
    avatar_cache: dict[str, dict] = {}

    for s in presenter_scenes:
        anim_st = getattr(s, "animation", None)
        is_completed = bool(
            anim_st
            and getattr(anim_st, "status", None) in ("COMPLETED", "completed")
            and getattr(anim_st, "path", None)
        )
        if is_completed:
            meta = getattr(anim_st, "meta", {}) or {}
            p_name = meta.get("provider") or "fal-ai/latentsync"
            dur = float(meta.get("duration") or getattr(s, "audio_duration", 0.0) or 0.0)
            total_presenter_seconds += dur
            rate, disp_name, is_cloud = _presenter_rate_and_label(
                p_name, dur, custom_rate=custom_presenter_rate, is_cloud=bool(meta.get("is_cloud", False))
            )
            if is_cloud:
                presenter_cost += rate
                cloud_presenter_clips += 1
            else:
                local_presenter_clips += 1
            if disp_name not in presenter_prov_summary:
                presenter_prov_summary.append(disp_name)
        elif avatar_enabled:
            p_name = _resolve_pending_presenter_provider(s, settings, avatar_cache)
            est_dur = float(getattr(s, "audio_duration", 0.0) or 0.0)
            if est_dur <= 0.0:
                narration = getattr(s, "narration", "") or ""
                est_dur = max(3.0, round(len(narration) / 4.5, 1)) if narration else 5.0
            rate, disp_name, is_cloud = _presenter_rate_and_label(
                p_name, est_dur, custom_rate=custom_presenter_rate, is_cloud=False
            )
            if is_cloud:
                presenter_cost += rate
                pending_cloud_clips += 1
            else:
                pending_local_clips += 1
            if disp_name not in presenter_prov_summary:
                presenter_prov_summary.append(disp_name)

    pres_prov_str = ", ".join(presenter_prov_summary) if presenter_prov_summary else ("None (No avatar)" if not presenter_scenes else "fal-ai/latentsync")

    stage_costs["presenter"] = round(presenter_cost, 4)
    total_cloud_clips = cloud_presenter_clips + pending_cloud_clips
    total_local_clips = local_presenter_clips + pending_local_clips
    if cloud_presenter_clips > 0 and pending_cloud_clips > 0:
        pres_desc = f"{cloud_presenter_clips} completed + {pending_cloud_clips} pending Cloud lipsync clips ({total_presenter_seconds:.1f}s)"
        pres_units = f"{total_cloud_clips} cloud clips ({cloud_presenter_clips} done, {pending_cloud_clips} est.)"
    elif cloud_presenter_clips > 0:
        pres_desc = f"{cloud_presenter_clips} Cloud lipsync clips ({total_presenter_seconds:.1f}s)"
        pres_units = f"{cloud_presenter_clips} cloud clips ({total_presenter_seconds:.1f}s)"
    elif pending_cloud_clips > 0:
        pres_desc = f"{pending_cloud_clips} pending Cloud lipsync clips (est.)"
        pres_units = f"{pending_cloud_clips} cloud clips (est.)"
    elif total_local_clips > 0:
        pres_desc = f"{total_local_clips} Local lipsync clips ({total_presenter_seconds:.1f}s, Free)"
        pres_units = f"{total_local_clips} local clips"
    elif len(presenter_scenes) > 0:
        pres_desc = f"{len(presenter_scenes)} presenter scenes configured (Avatar disabled)"
        pres_units = "0 presenter clips (disabled)"
    else:
        pres_desc = "No virtual presenter in this project (Free)"
        pres_units = "0 presenter clips"

    stage_details["presenter"] = {
        "cost": round(presenter_cost, 4),
        "provider": pres_prov_str,
        "description": pres_desc,
        "units": pres_units
    }

    # 8. SUBTITLES
    sub_prov = stage_models.get("subtitles") or "local"
    sub_cost = 0.0
    if sub_prov == "openai_whisper":
        total_audio_mins = sum(getattr(s, "audio_duration", 0.0) for s in scenes) / 60.0
        sub_cost = total_audio_mins * PRICING["subtitles"]["openai_whisper"]
    stage_costs["subtitles"] = round(sub_cost, 4)
    stage_details["subtitles"] = {
        "cost": round(sub_cost, 4),
        "provider": sub_prov,
        "description": "Built-in ASS Subtitle Engine (Local - Free)",
        "units": f"{scene_count} subtitle tracks"
    }

    # 9. RENDER
    render_prov = stage_models.get("render") or "h264_amf"
    stage_costs["render"] = 0.0
    stage_details["render"] = {
        "cost": 0.0,
        "provider": render_prov,
        "description": "AMD Hardware Accelerated AMF H.264 (Local GPU - Free)",
        "units": "1 master 1080p video"
    }

    # TOTAL SUM
    total_sum = round(sum(stage_costs.values()), 4)

    return {
        "stage_costs": stage_costs,
        "stage_details": stage_details,
        "total_cost_usd": total_sum,
        "is_cloud_accelerated": cloud_enabled or any(c > 0.0 for c in stage_costs.values()),
    }


def calculate_and_update_project_costs(project: Any) -> dict[str, Any]:
    """Calculate and save cost breakdown directly to project data."""
    res = calculate_project_costs(project)
    if hasattr(project, "data") and hasattr(project.data, "usage"):
        with project.lock:
            u = project.data.usage
            u.stage_costs = res["stage_costs"]
            u.stage_details = res["stage_details"]
            u.estimated_cost_usd = res["total_cost_usd"]
            project.save()
    return res
