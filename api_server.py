"""FastAPI backend application providing REST APIs and static dashboard."""
from __future__ import annotations

import asyncio
import json
import os
import random
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Optional, Union

from fastapi import BackgroundTasks, Body, FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from typing import List
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from core.config import DATA_DIR, LOGS_DIR, PROJECTS_DIR, ROOT, deep_merge, get_secret, load_providers, load_settings, save_yaml, set_secret
from core.logging_setup import log, setup_logging
from core.models import STAGES, Scene, Status
from core.pipeline import get_pipeline
from core.pipeline_jobs import (
    active_pipelines,
    get_project as _get_project,
    queue_pipeline_job as _queue_pipeline_job,
    queue_pipeline_run as _queue_pipeline_run,
)
from core.project_manager import Project
from rendering.ffmpeg_utils import kill_all_ffmpeg_processes
from core.hook_module import (
    HookConfig,
    apply_hook_module_to_project,
    compare_hook_versions,
    get_hook_versions,
    record_hook_version,
    switch_hook_version,
    update_hook_retention_rate,
)
from core.versioning import (
    get_stage_versions,
    record_stage_version,
    switch_stage_version,
    record_scene_image_take,
    switch_scene_image_take,
    delete_scene_image_take,
    record_scene_voice_take,
    switch_scene_voice_take,
    delete_scene_voice_take,
    ensure_initial_image_take,
    ensure_initial_voice_take,
)
from generators.voice_generator import batch_generate_missing_samples, delete_profile, generate_voice_sample, list_profiles, load_profile, save_profile, synthesize
from providers.comfy_client import ComfyClient
from providers.images import ImageRequest, get_image_provider
from api_routes.media import (
    router as media_router,
    serve_project_file_from,
    serve_voice_file_from,
)
from api_routes.antigravity import router as antigravity_router
from api_routes.explainer import router as explainer_router
from api_routes.remotion import router as remotion_router
from api_routes.remotion_console import router as remotion_console_router
from api_routes.remotion_projects import router as remotion_projects_router
from api_routes.rendering import router as rendering_router
from api_routes.storage import router as storage_router
from api_routes.system import router as system_router
from core.youtube_uploader import (
    get_youtube_status,
    save_client_secrets_data,
    start_oauth_flow,
    submit_auth_code,
    disconnect_youtube,
    generate_youtube_metadata,
    ensure_luring_youtube_title,
    ensure_youtube_seo_tags,
    ensure_project_youtube_thumbnail,
    start_video_upload,
    get_upload_status,
    cancel_video_upload,
    get_short_funnel_info,
    parse_youtube_video_id,
)
from agents.trend_researcher import discover_trending_topic, load_topic_queue, save_topic_queue
from agents.history_researcher import discover_dynasty_topic
from agents.ai_researcher import discover_ai_topic

setup_logging()

app = FastAPI(title="Local-First AI Video Creator", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1|[a-zA-Z0-9-]+\.local)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
from api_routes.video_summary import router as video_summary_router
from api_routes.prompt_handoff import router as prompt_handoff_router
from api_routes.asset_review import router as asset_review_router

app.include_router(system_router)
app.include_router(media_router)
app.include_router(remotion_router)
app.include_router(remotion_console_router)
app.include_router(antigravity_router)
app.include_router(prompt_handoff_router)
app.include_router(remotion_projects_router)
app.include_router(rendering_router)
app.include_router(storage_router)
app.include_router(video_summary_router)
app.include_router(explainer_router)
app.include_router(asset_review_router)


def get_project(project_id: str) -> Project:
    """Compatibility facade using this module's configurable project registry."""
    return _get_project(project_id, projects_dir=PROJECTS_DIR, pipelines=active_pipelines)


def queue_pipeline_job(project, background_tasks, work, **kwargs):
    return _queue_pipeline_job(
        project,
        background_tasks,
        work,
        pipelines=active_pipelines,
        **kwargs,
    )


def queue_pipeline_run(project, background_tasks, **kwargs):
    return _queue_pipeline_run(
        project,
        background_tasks,
        pipelines=active_pipelines,
        **kwargs,
    )


def serve_voice_file(voice_name: str, file_name: str):
    """Compatibility facade retained for callers and focused tests."""
    return serve_voice_file_from(voice_name, file_name, DATA_DIR)


def serve_project_file(project_id: str, file_path: str):
    """Compatibility facade retained for callers and focused tests."""
    return serve_project_file_from(project_id, file_path, PROJECTS_DIR)

# ---------------- Models ----------------
class CreateProjectRequest(BaseModel):
    topic: str
    title: Optional[str] = None
    duration_minutes: float = 10.0
    language: str = "Traditional Chinese"
    voice_profile: str = "default_local"
    visual_style: str = "cinematic_documentary"
    checkpoint: Optional[str] = None
    ai_video_percentage: float = 10.0
    cloud_enabled: bool = False
    start_now: bool = True
    stage_models: Optional[dict[str, str]] = None
    music_track: Optional[str] = "auto"
    music_category: Optional[str] = "auto"
    music_progression: Optional[str] = "narrative_evolving"
    music_volume_db: Optional[float] = -24.0
    auto_presenter: bool = False
    presenter_placement: Optional[str] = "none"
    default_avatar: Optional[str] = None
    user_research: Optional[str] = None
    import_stage14: bool = False
    research_mode: Optional[str] = "auto"
    pause_after_research: bool = False
    pause_after_scenes: bool = False
    pause_after_stage3: bool = False
    reduce_image_generation: bool = False
    auto_stock_mode: Optional[str] = "balanced"
    enforce_character_real_ratio: bool = True
    character_real_ratio: float = 0.9
    project_mode: Optional[str] = "documentary"
    aspect_ratio: Optional[str] = "16:9"
    drama_formula: Optional[str] = "workplace_revenge"
    drama_duration_seconds: Optional[int] = 50
    callout_style: Optional[str] = None
    motion_graphics_callouts: Optional[bool] = None
    author_conclusion: Optional[str] = None
    include_author_take: bool = True
    pause_for_conclusion: bool = False
    drama_characters: Optional[list[dict[str, Any]]] = None
    drama_script: Optional[str] = None
    remotion_style: Optional[str] = None
    remotion_density: Optional[str] = None
    remotion_theme: Optional[str] = None
    remotion: Optional[dict[str, Any]] = None
    end_message: Optional[dict[str, Any]] = None


class UpdateSettingsRequest(BaseModel):
    settings: Optional[dict[str, Any]] = None
    providers: Optional[dict[str, Any]] = None
    secrets: Optional[dict[str, str]] = None


class VoiceTestRequest(BaseModel):
    text: str
    voice_name: str
    force: Optional[bool] = False


class RegenVoiceRequest(BaseModel):
    voice_profile: Optional[str] = None
    narration: Optional[str] = None


class RegenImageRequest(BaseModel):
    model: Optional[str] = None
    visual_style: Optional[str] = None
    prompt: Optional[str] = None
    use_current_image: Optional[bool] = False
    negative: Optional[str] = None
    steps: Optional[int] = None
    cfg: Optional[float] = None
    seed: Optional[int] = None


class ProjectImageSettingsRequest(BaseModel):
    visual_style: Optional[str] = None
    checkpoint: Optional[str] = None
    steps: Optional[int] = None
    cfg: Optional[float] = None
    apply_to_prompts: Optional[bool] = False


class ProjectSubtitleSettingsRequest(BaseModel):
    motion_graphics_callouts: Optional[bool] = None
    style: Optional[str] = None
    font: Optional[str] = None
    callout_style: Optional[str] = None
    font_size: Optional[int] = None
    font_size_scale: Optional[float] = None


class YouTubeUploadRequest(BaseModel):
    title: str
    description: str
    tags: list[str] = []
    privacy_status: str = "unlisted"
    category_id: str = "28"
    upload_thumbnail: bool = True
    thumbnail_path: Optional[str] = None
    allow_comments: bool = True
    apply_end_message: Optional[bool] = None
    publish_at: Optional[str] = None
    auto_add_to_playlist: Optional[bool] = None
    playlist_name: Optional[str] = None


class YouTubeAuthCodeRequest(BaseModel):
    code: str


class TextReplaceRequest(BaseModel):
    find: str
    replace: str
    match_case: bool = False
    stages: Optional[list[str]] = None  # None or empty = all stages (research, script, scenes, prompts, subtitles, project)
    auto_invalidate_voice: bool = True


class ApplyStockMediaRequest(BaseModel):
    media_url: str
    media_type: str = "image"
    source: Optional[str] = "stock"
    title: Optional[str] = ""
    author: Optional[str] = ""
    license: Optional[str] = ""


class TogglePresenterRequest(BaseModel):
    is_presenter: Optional[bool] = None
    avatar_profile: Optional[str] = None


def get_available_checkpoints() -> list[str]:
    ckpt_names = set()
    try:
        url = load_providers().get("images", {}).get("comfyui", {}).get("base_url", "http://127.0.0.1:8188")
        client = ComfyClient(url)
        for c in client.list_checkpoints():
            if c:
                ckpt_names.add(c)
    except Exception:
        pass
    for p in [Path("C:/ComfyUI/models/checkpoints"), DATA_DIR / "models"]:
        if p.exists():
            for f in p.glob("*"):
                if f.suffix.lower() in (".safetensors", ".ckpt", ".pt", ".bin"):
                    ckpt_names.add(f.name)
    if not ckpt_names:
        ckpt_names.add("sd_xl_base_1.0.safetensors")
    return sorted(list(ckpt_names))


# ---------------- Project Endpoints ----------------
class AutocompleteFormulaRequest(BaseModel):
    basic_plot: str
    character_count: int = 2
    formula_name: Optional[str] = ""


class SaveFormulaRequest(BaseModel):
    id: Optional[str] = None
    name: str
    hook_premise: str
    aesthetic_profile: Optional[str] = None
    default_primary_setting: Optional[str] = None
    character_count: Optional[int] = None
    beats: Optional[list[str]] = None
    default_characters: list[dict[str, Any]]
    default_script: Optional[str] = ""


@app.get("/api/drama/formulas")
def get_drama_formulas():
    from agents.drama_agent import load_all_formulas
    return {"formulas": list(load_all_formulas().values())}


@app.post("/api/drama/formulas/autocomplete")
def autocomplete_drama_formula(req: AutocompleteFormulaRequest):
    from agents.drama_agent import autocomplete_custom_formula
    from providers.llm import LLMClient
    from core.config import get_secret
    client = None
    try:
        prov = "gemini" if get_secret("GEMINI_API_KEY") else None
        client = LLMClient("research", provider_override=prov)
    except Exception as ex:
        log.warning("Could not instantiate LLMClient for autocomplete: %s", ex)
    res = autocomplete_custom_formula(
        basic_plot=req.basic_plot,
        character_count=req.character_count,
        formula_name=req.formula_name or "",
        client=client
    )
    return res


@app.post("/api/drama/formulas")
def save_drama_formula(req: SaveFormulaRequest):
    from agents.drama_agent import save_custom_formula
    try:
        saved = save_custom_formula(req.model_dump())
        return {"status": "ok", "formula": saved}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.delete("/api/drama/formulas/{formula_id}")
def delete_drama_formula(formula_id: str):
    from agents.drama_agent import delete_custom_formula
    try:
        ok = delete_custom_formula(formula_id)
        if not ok:
            raise HTTPException(status_code=404, detail="Formula not found or cannot be deleted")
        return {"status": "ok", "deleted": formula_id}
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/projects")
def list_projects():
    items = Project.list_all()
    for item in items:
        pid = item.get("id")
        if item.get("state") == "running" and pid not in active_pipelines:
            item["state"] = "paused"
            item["activity"] = "Interrupted (click Resume to continue)"
    return items


KNOWN_VOICE_PROVIDERS = (
    "bluemagpie", "cosyvoice", "cozyvoice", "moss_tts", "ming_tts", "http_clone", "elevenlabs",
    "voai", "edge", "sapi", "openai_tts",
)
REMOTE_IMAGE_MODELS = {
    "nano-banana-2.1", "nano-banana-2", "nano-banana-pro", "dalle3", "imagen3", "gpt-image-1",
    "imagen-3.0-generate-002", "imagen-30.0-generate-002",
    "fal-ai/flux-1/schnell", "fal-ai/flux/schnell", "stock",
}


def _normalise_drama_characters(characters: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    if not characters:
        return []
    from generators.character_manager import slugify_character

    normalised = []
    used_ids = set()
    for idx, source in enumerate(characters):
        character = dict(source)
        raw_id = (character.get("id") or "").strip()
        if raw_id and raw_id != "None" and not raw_id.startswith("char_None"):
            character_id = slugify_character(raw_id)
        else:
            character_id = slugify_character(character.get("name") or f"actor_{idx + 1}")
        if character_id in used_ids:
            character_id = f"{character_id}_{idx + 1}"
        used_ids.add(character_id)
        character["id"] = character_id
        normalised.append(character)
    return normalised


def build_project_settings(
    req: CreateProjectRequest,
    voice_profiles: list[dict[str, Any]],
    resolved_voice_profile: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build all persisted project settings once, without mutating the request."""
    settings: dict[str, Any] = {
        "video": {
            "duration_minutes": req.duration_minutes,
            "language": req.language,
            "visual_style": req.visual_style,
        },
        "animation": {"ai_video_percentage": req.ai_video_percentage},
        "voice_profile": req.voice_profile,
        "cloud": {"enabled": req.cloud_enabled},
        "stage_models": (
            {
                "research": "antigravity_codex",
                "script": "antigravity_codex",
                "scenes": "antigravity_codex",
                "prompts": "antigravity_codex",
                "fact_check": "antigravity_codex",
            }
            if (req.project_mode or "documentary") == "documentary"
            else {
                "research": "gemini-4-neon",
                "script": "gemini-4-neon",
                "scenes": "gemini-4-neon",
                "prompts": "gemini-4-neon",
                "fact_check": "gemini-4-neon",
            }
        ),
    }
    if req.stage_models:
        settings["stage_models"].update(req.stage_models)
        if req.stage_models.get("images") == "stock":
            settings.setdefault("images", {})["provider"] = "stock"
    if req.visual_style in ("plastic_model_kit", "handcrafted_miniature") and not (req.stage_models or {}).get("images"):
        settings["stage_models"]["images"] = "nano-banana-2.1"

    selected_voice = req.voice_profile
    stage_voice_provider = req.stage_models.get("voice") if req.stage_models else None
    if selected_voice in KNOWN_VOICE_PROVIDERS or (
        stage_voice_provider and (not selected_voice or selected_voice in KNOWN_VOICE_PROVIDERS)
    ):
        target_provider = stage_voice_provider or selected_voice
        if target_provider == "cozyvoice":
            target_provider = "cosyvoice"
        matched = next(
            (profile for profile in voice_profiles if profile.get("provider") == target_provider),
            None,
        )
        if matched:
            settings["voice_profile"] = matched["name"]
            settings.setdefault("stage_models", {})["voice"] = target_provider
    elif selected_voice and resolved_voice_profile:
        settings["voice_profile"] = resolved_voice_profile["name"]
        if resolved_voice_profile.get("provider"):
            settings.setdefault("stage_models", {})["voice"] = resolved_voice_profile["provider"]

    auto_stock = req.auto_stock_mode or "balanced"
    settings.setdefault("images", {})["auto_stock_mode"] = auto_stock
    settings["images"]["enforce_character_real_ratio"] = req.enforce_character_real_ratio
    settings["images"]["character_real_ratio"] = max(0.0, min(1.0, req.character_real_ratio))
    if (
        req.checkpoint
        and req.checkpoint not in REMOTE_IMAGE_MODELS
        and (not req.stage_models or req.stage_models.get("images") != "stock")
    ):
        settings["images"]["checkpoint"] = req.checkpoint

    if req.music_track:
        settings.setdefault("music", {})["track"] = req.music_track
        settings["music"]["enabled"] = req.music_track.lower() not in (
            "none", "off", "disabled", "false", "no_music",
        )
        if req.music_volume_db is not None:
            settings["music"]["volume_db"] = req.music_volume_db
    if req.music_category:
        settings.setdefault("music", {})["category"] = req.music_category
    if req.music_progression:
        settings.setdefault("music", {})["progression"] = req.music_progression
        settings["music"]["dynamic_music"] = req.music_progression == "narrative_evolving"

    if req.user_research:
        settings["user_research"] = req.user_research.strip()
    if req.research_mode:
        settings["research_mode"] = req.research_mode
    if req.pause_after_research:
        settings["pause_after_research"] = True
    if req.pause_after_scenes or req.pause_after_stage3:
        settings["pause_after_scenes"] = True
    if req.reduce_image_generation and (req.project_mode or "documentary") == "documentary":
        settings["images"]["reuse_adjacent_scenes"] = True

    project_mode = req.project_mode or "documentary"
    aspect_ratio = req.aspect_ratio or ("9:16" if project_mode == "short_drama" else "16:9")
    duration_seconds = int(req.drama_duration_seconds or 50)
    settings["project_mode"] = project_mode
    settings["aspect_ratio"] = aspect_ratio
    settings["drama_formula"] = req.drama_formula or "workplace_revenge"

    drama_characters = _normalise_drama_characters(req.drama_characters)
    if drama_characters:
        settings["drama_characters"] = drama_characters
    if req.drama_script:
        settings["drama_script"] = req.drama_script
        settings["user_research"] = req.drama_script

    if req.callout_style:
        settings.setdefault("subtitles", {})["callout_style"] = req.callout_style
    if req.motion_graphics_callouts is not None:
        settings.setdefault("subtitles", {})["motion_graphics_callouts"] = req.motion_graphics_callouts
        settings["subtitles"]["callouts_enabled"] = req.motion_graphics_callouts
    if req.author_conclusion:
        settings["author_conclusion"] = req.author_conclusion.strip()
    settings["include_author_take"] = req.include_author_take
    settings["pause_for_conclusion"] = req.pause_for_conclusion
    if req.end_message is not None:
        from core.end_message import normalize_end_message_config
        settings["end_message"] = normalize_end_message_config(req.end_message, language=req.language)

    if project_mode == "short_drama":
        width, height = (1080, 1920) if aspect_ratio == "9:16" else (1920, 1080)
        settings["video"].update({
            "duration_minutes": round(duration_seconds / 60.0, 2),
            "duration_seconds": duration_seconds,
            "aspect_ratio": aspect_ratio,
            "width": width,
            "height": height,
        })
        settings["images"].update({"width": width, "height": height})
        settings.setdefault("subtitles", {}).update({
            "ai_watermark": True,
            "motion_graphics_callouts": False,
            "callouts_enabled": False,
        })

    if project_mode == "remotion":
        settings["animation"].update({"ai_video_percentage": req.ai_video_percentage, "provider": "remotion", "motion_graphics_density": "full"})
        settings.setdefault("stage_models", {})["animation"] = "remotion"
        settings["remotion"] = {"density": "full", "style": req.remotion_style or "modern_tech_explainer", "theme": req.remotion_theme or "dark_obsidian", **dict(req.remotion or {})}
        settings["presenter_placement"] = "none"
        settings["auto_presenter"] = False
        settings["video"]["aspect_ratio"] = aspect_ratio

    supplied_remotion = dict(req.remotion or {})
    remotion_density = req.remotion_density or supplied_remotion.get("density")
    remotion_style = req.remotion_style or supplied_remotion.get("style")
    remotion_theme = req.remotion_theme or supplied_remotion.get("theme")
    if remotion_density or remotion_style or remotion_theme or supplied_remotion:
        remotion = dict(settings.get("remotion") or {})
        if remotion_style:
            remotion["style"] = remotion_style
        if remotion_density:
            remotion["density"] = remotion_density
            settings["animation"]["motion_graphics_density"] = remotion_density
        if remotion_theme:
            remotion["theme"] = remotion_theme
        remotion.update(supplied_remotion)
        settings["remotion"] = remotion
        if remotion_density == "full" or remotion_style == "modern_tech_explainer":
            settings["presenter_placement"] = "none"
            settings["auto_presenter"] = False

    if req.presenter_placement and req.presenter_placement != "none":
        settings["presenter_placement"] = req.presenter_placement
        settings["auto_presenter"] = True
    elif req.auto_presenter:
        settings["presenter_placement"] = "intro"
        settings["auto_presenter"] = True
    else:
        settings["presenter_placement"] = "none"
        settings["auto_presenter"] = False
    if req.default_avatar:
        settings["default_avatar"] = req.default_avatar

    # When avatar presenter is used in the video, always use the voice profile of the avatar presenter
    if settings.get("presenter_placement") != "none" or settings.get("auto_presenter"):
        try:
            from generators.avatar_generator import load_avatar
            target_av = req.default_avatar or settings.get("default_avatar")
            av_obj = load_avatar(target_av)
            if av_obj:
                if not req.default_avatar:
                    settings["default_avatar"] = av_obj.get("name")
                av_voice = av_obj.get("voice_profile")
                if av_voice:
                    settings["voice_profile"] = av_voice
                    from generators.voice_generator import load_profile
                    vp_obj = load_profile(av_voice)
                    if vp_obj and vp_obj.get("provider"):
                        settings.setdefault("stage_models", {})["voice"] = vp_obj["provider"]
        except Exception as av_err:
            log.warning("Could not sync avatar voice profile on project creation: %s", av_err)
    return settings


def persist_project_inputs(p: Project, req: CreateProjectRequest) -> None:
    """Persist uploaded project inputs that cannot live in project.json."""
    drama_characters = p.data.settings.get("drama_characters") or []
    if p.data.settings.get("project_mode") == "short_drama" and drama_characters:
        import base64
        from generators.character_manager import CHARACTERS_DIR

        project_characters_dir = p.path("characters")
        project_characters_dir.mkdir(parents=True, exist_ok=True)
        for character in drama_characters:
            character_id = character.get("id") or "actor"
            uri = character.get("image_data_uri") or ""
            image_bytes = None
            if uri.startswith("data:image"):
                try:
                    _, encoded = uri.split(",", 1)
                    image_bytes = base64.b64decode(encoded)
                except Exception as exc:
                    log.warning("Could not decode base64 for %s: %s", character_id, exc)

            character_dir = CHARACTERS_DIR / character_id
            character_dir.mkdir(parents=True, exist_ok=True)
            project_image = project_characters_dir / f"{character_id}.png"
            if image_bytes:
                (character_dir / "portrait.png").write_bytes(image_bytes)
                project_image.write_bytes(image_bytes)
                character["image_filename"] = f"{character_id}.png"
                character["image_url"] = f"/api/characters/image/{character_id}"
                log.info("Persisted uploaded portrait for %s (%d bytes)", character_id, len(image_bytes))
            elif not project_image.exists():
                portrait = character_dir / "portrait.png"
                if portrait.exists():
                    shutil.copy2(str(portrait), str(project_image))
                    character["image_filename"] = f"{character_id}.png"
                    character["image_url"] = f"/api/characters/image/{character_id}"

            try:
                character_data = {
                    "id": character_id,
                    "name": character.get("name") or character_id,
                    "role": character.get("role", "角色"),
                    "gender": character.get("gender", "female"),
                    "age": character.get("age", 28),
                    "appearance": character.get("appearance", ""),
                    "voice_persona": character.get("voice_persona", ""),
                    "voice_profile": character.get("voice_profile", "ichiehchieh"),
                    "has_portrait": (character_dir / "portrait.png").exists(),
                }
                (character_dir / "character.json").write_text(
                    json.dumps(character_data, ensure_ascii=False, indent=2), encoding="utf-8"
                )
            except Exception:
                pass
        try:
            p.write_json("research/character_roster.json", drama_characters)
        except Exception:
            pass

    if req.user_research:
        research_text = req.user_research.strip()
        try:
            research_file = p.path("research", "user_research.md")
            research_file.parent.mkdir(parents=True, exist_ok=True)
            research_file.write_text(research_text, encoding="utf-8")
            raw_notes_file = p.path("research", "research_notes.txt")
            if not raw_notes_file.exists():
                raw_notes_file.write_text(research_text, encoding="utf-8")
        except Exception as exc:
            log.warning("Could not pre-write user research files: %s", exc)


@app.post("/api/projects")
def create_project(req: CreateProjectRequest, background_tasks: BackgroundTasks):
    if not req.topic or not req.topic.strip():
        raise HTTPException(status_code=400, detail="Topic cannot be blank. Please enter a video topic.")
    req.topic = req.topic.strip()

    package = None
    if req.import_stage14 and req.project_mode not in (None, "documentary"):
        raise HTTPException(422, "Stage 1–4 import requires documentary mode.")
    if req.project_mode in (None, "documentary") and (req.user_research or req.import_stage14):
        from core.documentary_pipeline import _creator_json_dossier
        raw = req.user_research or ""
        speech_rate = float(load_settings().get("script", {}).get("speech_rate_wpm", 150))
        if req.import_stage14:
            from core.stage14_import import parse_stage14, save_stage14
            try:
                package, scenes = parse_stage14(raw, req.language, speech_rate)
            except ValueError as exc:
                raise HTTPException(422, str(exc)) from exc
        elif '"documentary-stage1-4-v1"' in raw:
            raise HTTPException(422, "Select Stage 1–4 JSON import and supply the JSON package by itself.")
        imported = _creator_json_dossier(raw, preserve_narration=req.import_stage14)
        if imported:
            imported_script = imported[1]
            script_units = int(imported_script.get("word_count") or 0)
            from agents.script_writer import target_words
            allowed_duration_minutes = (
                req.duration_minutes + 1.0 if req.duration_minutes >= 5.0 else req.duration_minutes
            )
            max_units = target_words(allowed_duration_minutes, speech_rate, req.language)
            is_cjk_language = any(token in req.language.lower() for token in (
                "chinese", "mandarin", "cantonese", "traditional", "simplified", "taiwan", "中文", "國語", "普通話", "華語",
            ))
            effective_rate = max(speech_rate, 220.0) if is_cjk_language else speech_rate
            if script_units > max_units:
                estimated_minutes = script_units / max(1.0, effective_rate)
                limit_desc = (
                    f"up to {allowed_duration_minutes:g} minutes (about {max_units:,} spoken units)"
                    if allowed_duration_minutes > req.duration_minutes
                    else f"about {max_units:,} spoken units"
                )
                raise HTTPException(
                    status_code=422,
                    detail=(
                        f"⚠️ Creation stopped: your Creator JSON script exceeds the selected "
                        f"{req.duration_minutes:g}-minute target limit. It contains {script_units:,} spoken units "
                        f"(about {estimated_minutes:.1f} minutes at the configured narration rate; this setting "
                        f"allows {limit_desc}). Shorten the script or choose a longer duration. "
                        "No project was created."
                    ),
                )

    profiles = list_profiles()
    resolved_voice_profile = None
    if req.voice_profile and req.voice_profile not in KNOWN_VOICE_PROVIDERS:
        try:
            resolved_voice_profile = load_profile(req.voice_profile)
        except Exception:
            pass
    settings = build_project_settings(req, profiles, resolved_voice_profile)
    if package is not None:
        settings.update(pause_after_research=False, pause_after_scenes=False, pause_after_stage3=False)
    p = Project.create(topic=req.topic, overrides=settings)
    p.data.title = (req.title or req.topic).strip()
    persist_project_inputs(p, req)
    if package is not None:
        save_stage14(p, package, scenes, *imported)
    p.save()

    if req.start_now:
        queue_pipeline_run(p, background_tasks)

    return {"project_id": p.id, "status": "created"}


@app.post("/api/projects/parse_research_file")
async def parse_research_file(file: UploadFile = File(...)):
    """Parse an uploaded document (.txt, .md, .pdf, .json, .csv) and return extracted research text."""
    filename = file.filename or "unknown.txt"
    ext = Path(filename).suffix.lower()
    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    text = ""
    if ext in (".txt", ".md", ".markdown"):
        for enc in ("utf-8", "utf-8-sig", "big5", "gbk", "cp950", "latin1"):
            try:
                text = raw_bytes.decode(enc)
                break
            except UnicodeDecodeError:
                continue
    elif ext == ".pdf":
        try:
            import io
            from pypdf import PdfReader
            reader = PdfReader(io.BytesIO(raw_bytes))
            pages_text = []
            for i, page in enumerate(reader.pages):
                pt = page.extract_text()
                if pt and pt.strip():
                    pages_text.append(f"--- Page {i+1} ---\n{pt.strip()}")
            text = "\n\n".join(pages_text)
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"PDF parsing error: {str(e)}")
    elif ext == ".json":
        for enc in ("utf-8", "utf-8-sig", "big5", "gbk", "latin1"):
            try:
                decoded = raw_bytes.decode(enc)
                import json
                obj = json.loads(decoded)
                text = json.dumps(obj, ensure_ascii=False, indent=2)
                break
            except Exception:
                continue
    elif ext == ".csv":
        for enc in ("utf-8", "utf-8-sig", "big5", "gbk", "latin1"):
            try:
                import io, csv
                decoded = raw_bytes.decode(enc)
                reader = csv.reader(io.StringIO(decoded))
                rows = list(reader)
                if rows:
                    lines = []
                    header = " | ".join(rows[0])
                    lines.append(f"| {header} |")
                    lines.append("| " + " | ".join(["---"] * len(rows[0])) + " |")
                    for row in rows[1:100]:
                        lines.append("| " + " | ".join(row) + " |")
                    text = "\n".join(lines)
                break
            except Exception:
                continue
    else:
        # Fallback text decoder
        for enc in ("utf-8", "utf-8-sig", "big5", "gbk", "cp950", "latin1"):
            try:
                text = raw_bytes.decode(enc)
                break
            except UnicodeDecodeError:
                continue

    cleaned = text.strip()
    if not cleaned:
        raise HTTPException(status_code=400, detail="Could not extract readable text from the uploaded file.")

    return {
        "filename": filename,
        "text": cleaned,
        "char_count": len(cleaned),
        "word_count": len(cleaned.split()),
    }


class UpdateStageModelsRequest(BaseModel):
    stage_models: dict[str, str]
    voice_profile: Optional[str] = None


@app.get("/api/stage-models")
def get_stage_models_catalogue():
    from core.config import get_secret
    has_gemini = bool(get_secret("GEMINI_API_KEY"))
    has_openai = bool(get_secret("OPENAI_API_KEY"))
    has_fal = bool(get_secret("FAL_KEY") or get_secret("FAL_API_KEY"))
    has_elevenlabs = bool(get_secret("ELEVENLABS_API_KEY"))
    has_voai = bool(get_secret("VOAI_API_KEY") or get_secret("VOAI_KEY"))
    has_kling = bool(get_secret("KLING_API_KEY"))
    has_runway = bool(get_secret("RUNWAY_API_KEY"))
    has_hedra = bool(get_secret("HEDRA_API_KEY") or get_secret("HEDRA_KEY"))
    has_minimax = bool(get_secret("MINIMAX_API_KEY") or get_secret("MINIMAX_KEY"))

    try:
        url = load_providers().get("images", {}).get("comfyui", {}).get("base_url", "http://127.0.0.1:8188")
        comfy_ok, _ = ComfyClient(url).available()
    except Exception:
        comfy_ok = False

    return {
        "stages": {
            "research": [
                {"id": "antigravity_codex", "name": "Antigravity / Codex Prompt Handoff ($0 API Tokens)", "type": "prompt_handoff", "available": True, "desc": "Output ready-to-paste prompt in Webapp UI for Antigravity or Codex (zero charged tokens)"},
                {"id": "gemini_search", "name": "Google Gemini (Search Grounding)", "type": "cloud", "available": has_gemini, "desc": "Live web grounding via Google Search"},
                {"id": "gemini_4_carbon", "name": "Google Gemini 4 Carbon (Search Grounding & Reasoning)", "type": "cloud", "available": has_gemini, "desc": "Frontier long-horizon reasoning & web research"},
                {"id": "gemini-4-hydrogen", "name": "Google Gemini 4 Hydrogen (Search Grounding)", "type": "cloud", "available": has_gemini, "desc": "High-throughput web research & grounding"},
                {"id": "gemini-4-neon", "name": "Google Gemini 4 Neon (Search Grounding)", "type": "cloud", "available": has_gemini, "desc": "Flagship Gemini 4 reasoning & web research"},
                {"id": "ollama", "name": "Ollama (qwen3:8b Local GPU)", "type": "local", "available": True, "desc": "Local offline LLM synthesis"},
                {"id": "none", "name": "Disabled", "type": "local", "available": True, "desc": "Skip research phase"},
            ],
            "script": [
                {"id": "antigravity_codex", "name": "Antigravity / Codex Prompt Handoff ($0 API Tokens)", "type": "prompt_handoff", "available": True, "desc": "Output ready-to-paste prompt in Webapp UI for Antigravity or Codex (zero charged tokens)"},
                {"id": "ollama", "name": "Ollama (qwen3:8b Local GPU)", "type": "local", "available": True, "desc": "Local GPU/CPU scriptwriter"},
                {"id": "gemini", "name": "Google Gemini 3.8 Flash", "type": "cloud", "available": has_gemini, "desc": "Fast, high-quality script generation"},
                {"id": "gemini-4-hydrogen", "name": "Google Gemini 4 Hydrogen", "type": "cloud", "available": has_gemini, "desc": "High-throughput, fast script generation"},
                {"id": "gemini-4-neon", "name": "Google Gemini 4 Neon", "type": "cloud", "available": has_gemini, "desc": "Flagship Gemini 4 script generation"},
                {"id": "openai_compat", "name": "OpenAI-compatible (configured model)", "type": "cloud", "available": has_openai, "desc": "Use the configured OpenAI-compatible model"},
                {"id": "gpt-6.2-astra", "name": "OpenAI GPT-6.2 Astra", "type": "cloud", "available": has_openai, "desc": "Highest-capability script writer"},
                {"id": "gpt-6.2-sol", "name": "OpenAI GPT-6.2 Sol", "type": "cloud", "available": has_openai, "desc": "Strong script quality at lower cost"},
                {"id": "gpt-6-luna", "name": "OpenAI GPT-6 Luna", "type": "cloud", "available": has_openai, "desc": "Efficient high-volume writing and review"},
            ],
            "scenes": [
                {"id": "antigravity_codex", "name": "Antigravity / Codex Prompt Handoff ($0 API Tokens)", "type": "prompt_handoff", "available": True, "desc": "Output ready-to-paste prompt in Webapp UI for Antigravity or Codex (zero charged tokens)"},
                {"id": "ollama", "name": "Ollama (qwen3:8b Local GPU)", "type": "local", "available": True, "desc": "Local scene segmentation and visual bible"},
                {"id": "gemini", "name": "Google Gemini 3.8 Flash", "type": "cloud", "available": has_gemini, "desc": "Cinematic visual storytelling breakdown"},
                {"id": "gemini-4-hydrogen", "name": "Google Gemini 4 Hydrogen", "type": "cloud", "available": has_gemini, "desc": "High-efficiency cinematic scene breakdown"},
                {"id": "gemini-4-neon", "name": "Google Gemini 4 Neon", "type": "cloud", "available": has_gemini, "desc": "Flagship Gemini 4 cinematic scene breakdown"},
                {"id": "openai_compat", "name": "OpenAI-compatible (configured model)", "type": "cloud", "available": has_openai, "desc": "Precise cinematic scene planning"},
                {"id": "gpt-6.2-astra", "name": "OpenAI GPT-6.2 Astra", "type": "cloud", "available": has_openai, "desc": "High-capability storyboard planning"},
                {"id": "gpt-6.2-sol", "name": "OpenAI GPT-6.2 Sol", "type": "cloud", "available": has_openai, "desc": "Cost-efficient storyboard planning"},
            ],
            "prompts": [
                {"id": "antigravity_codex", "name": "Antigravity / Codex Prompt Handoff ($0 API Tokens)", "type": "prompt_handoff", "available": True, "desc": "Output ready-to-paste prompt in Webapp UI for Antigravity or Codex (zero charged tokens)"},
                {"id": "ollama", "name": "Ollama (qwen3:8b Local GPU)", "type": "local", "available": True, "desc": "Local SDXL prompt generator"},
                {"id": "gemini", "name": "Google Gemini 3.8 Flash", "type": "cloud", "available": has_gemini, "desc": "Cinematic photorealistic prompt composer"},
                {"id": "gemini-4-hydrogen", "name": "Google Gemini 4 Hydrogen", "type": "cloud", "available": has_gemini, "desc": "Fast, high-efficiency visual prompt composer"},
                {"id": "gemini-4-neon", "name": "Google Gemini 4 Neon", "type": "cloud", "available": has_gemini, "desc": "Flagship Gemini 4 visual prompt composer"},
                {"id": "openai_compat", "name": "OpenAI-compatible (configured model)", "type": "cloud", "available": has_openai, "desc": "Detailed photographic lighting & lens prompts"},
                {"id": "gpt-6.2-astra", "name": "OpenAI GPT-6.2 Astra", "type": "cloud", "available": has_openai, "desc": "High-capability visual prompt writing"},
                {"id": "gpt-6.2-sol", "name": "OpenAI GPT-6.2 Sol", "type": "cloud", "available": has_openai, "desc": "Cost-efficient visual prompt writing"},
            ],
            "images": [
                {"id": "comfyui", "name": "ComfyUI (Local AMD GPU - SDXL) — $0.00", "type": "local", "available": comfy_ok, "desc": "DirectML Juggernaut XL / SDXL on your RX 9060 XT (Free)"},
                {"id": "stock", "name": "Online Stock Photos & Footage — $0.00", "type": "free", "available": True, "desc": "Royalty-free online stock footage & photos from Wikimedia & Pexels (Free)"},
                {"id": "fal-ai/flux-1/schnell", "name": "Fal.ai fal-ai/flux-1/schnell (Cloud API) — $0.003/img", "type": "cloud", "available": has_fal, "desc": "Ultra-fast 4-step FLUX.1 [schnell] 16:9 generation (~$0.003/img, ~$0.12 per 40 scenes)"},
                {"id": "nano-banana-2.1", "name": "Google Nano Banana 2 Lite (Batch API) — $0.0168/img + input", "type": "cloud", "available": has_gemini, "desc": "Gemini 3.1 Flash Lite Image Batch API; 1K image output $0.0168 plus prompt input tokens; asynchronous batch stage"},
                {"id": "nano-banana-2", "name": "Google Nano Banana 2 (Batch API) — $0.034/img + input", "type": "cloud", "available": has_gemini, "desc": "Gemini 3.1 Flash Image Batch API; 1K image output $0.034 plus prompt input tokens; asynchronous batch stage"},
                {"id": "nano-banana-pro", "name": "Google Nano Banana Pro (Batch API) — $0.067/img + input", "type": "cloud", "available": has_gemini, "desc": "Gemini 3 Pro Image Batch API; 1K/2K image output $0.067 plus prompt input tokens; asynchronous batch stage"},
                {"id": "gpt-image-1", "name": "OpenAI gpt-image-1 (Cloud API) — $0.08/img", "type": "cloud", "available": has_openai, "desc": "1536x1024 High-Detail Multimodal Image Generation (~$0.08/img, ~$3.20 per 40 scenes)"},
                {"id": "imagen-3.0-generate-002", "name": "Google imagen-3.0-generate-002 (Cloud API) — $0.04/img", "type": "cloud", "available": has_gemini, "desc": "Native 16:9 Google Imagen 3.0 Generate 002 (~$0.04/img, ~$1.60 per 40 scenes)"},
                {"id": "dalle3", "name": "OpenAI DALL-E 3 (Cloud API) — $0.04/img", "type": "cloud", "available": has_openai, "desc": "1792x1024 widescreen photorealism (~$0.04/img, ~$1.60 per 40 scenes)"},
                {"id": "imagen3", "name": "Google Gemini Flash Image (Cloud API) — $0.03/img", "type": "cloud", "available": has_gemini, "desc": "Fast cinematic image generation via Gemini Cloud (~$0.03/img, ~$1.20 per 40 scenes)"},
            ],
            "voice": [
                {"id": "bluemagpie", "name": "BlueMagpie-TTS (Local Voice Clone)", "type": "local", "available": True, "desc": "Zero-shot local voice cloning"},
                {"id": "moss_tts", "name": "MOSS-TTS (OpenMOSS Local Voice Clone)", "type": "local", "available": (ROOT / ".venv_moss_tts" / "Scripts" / "python.exe").exists(), "desc": "OpenMOSS MOSS-TTS multilingual zero-shot cloning & long-form narration (https://github.com/OpenMOSS/MOSS-TTS)"},
                {"id": "cosyvoice", "name": "CosyVoice 2 (Local Voice Clone)", "type": "local", "available": (ROOT / ".venv_cosyvoice" / "Scripts" / "python.exe").exists(), "desc": "FunAudioLLM CosyVoice2-0.5B zero-shot cloning from your uploaded clip (AMD GPU via ROCm)"},
                {"id": "voai", "name": "VoAI 絕好聲創 (Taiwan Mandarin Cloud TTS)", "type": "cloud", "available": has_voai, "desc": "Natural Taiwanese Mandarin voices (Sota+ / Neo / Classic)"},
                {"id": "elevenlabs", "name": "ElevenLabs (Cloud API)", "type": "cloud", "available": has_elevenlabs, "desc": "Expressive multilingual studio voice models"},
                {"id": "edge", "name": "Microsoft Edge TTS (Free Cloud)", "type": "cloud", "available": True, "desc": "Free cloud neural voices"},
                {"id": "sapi", "name": "Windows SAPI (Local Built-in)", "type": "local", "available": True, "desc": "Built-in offline Windows speech"},
            ],
            "animation": [
                {"id": "remotion", "name": "Remotion Motion-Graphic Cards (Local)", "type": "local", "available": (ROOT / "remotion-video").exists(), "desc": "Cards over the dimmed scene image, critical scenes only; other scenes use Ken Burns"},
                {"id": "kenburns", "name": "Ken Burns 2.5D Motion (Local Fast)", "type": "local", "available": True, "desc": "Smooth cinematic 2.5D camera moves (0 VRAM)"},
                {"id": "comfyui_video", "name": "ComfyUI Video (Local GPU)", "type": "local", "available": comfy_ok, "desc": "Local video diffusion workflow"},
                {"id": "veo", "name": "Google Veo (Cloud API)", "type": "cloud", "available": has_gemini, "desc": "Google generative video clips"},
                {"id": "kling", "name": "Kling Video AI (Cloud API)", "type": "cloud", "available": has_kling, "desc": "High dynamic video generation"},
                {"id": "runway", "name": "Runway Gen-3 (Cloud API)", "type": "cloud", "available": has_runway, "desc": "Hollywood-grade video diffusion"},
                {"id": "minimax", "name": "MiniMax Video-01 / H3 (Cloud API)", "type": "cloud", "available": has_minimax or has_fal, "desc": "MiniMax (海螺 AI) dynamic physical actions & new scene generation"},
                {"id": "hedra", "name": "Hedra Character Video (Cloud API)", "type": "cloud", "available": has_hedra, "desc": "Hedra AI talking character animation and expression generation"},
            ],
            "subtitles": [
                {"id": "local", "name": "Built-in Subtitle Engine (Local)", "type": "local", "available": True, "desc": "Burn-in styled captions"},
            ],
            "render": [
                {"id": "h264_amf", "name": "AMD Hardware Accelerated (h264_amf)", "type": "local", "available": True, "desc": "AMD RX 9060 XT video engine"},
                {"id": "libx264", "name": "FFmpeg libx264 (CPU Master Preset)", "type": "local", "available": True, "desc": "High-compatibility CPU encoder"},
            ]
        }
    }


@app.post("/api/projects/{project_id}/stage-models")
def update_project_stage_models(project_id: str, req: UpdateStageModelsRequest):
    if not (PROJECTS_DIR / project_id).exists():
        raise HTTPException(status_code=404, detail="Project not found")
    if project_id in active_pipelines:
        active_pipelines[project_id].update_stage_models(req.stage_models)
        p = active_pipelines[project_id].p
    else:
        p = get_project(project_id)
        p.data.settings.setdefault("stage_models", {}).update(req.stage_models)
        if req.voice_profile:
            vp_name = req.voice_profile.strip()
            p.data.settings["voice_profile"] = vp_name
            p.data.settings.setdefault("voice", {})["profile"] = vp_name
            for sc in p.scenes:
                sc.voice_profile = vp_name
            p.save_scenes()
        if "images" in req.stage_models:
            model_val = req.stage_models["images"]
            if model_val not in ("stock", "stock_photos", "placeholder"):
                p.data.settings.setdefault("images", {})["checkpoint"] = model_val
            else:
                p.data.settings.setdefault("images", {})["provider"] = model_val
        if "voice" in req.stage_models:
            v_val = req.stage_models["voice"]
            if v_val not in ("bluemagpie", "cosyvoice", "moss_tts", "ming_tts", "elevenlabs", "voai", "edge", "sapi", "openai_tts", "http_clone"):
                p.data.settings["voice_profile"] = v_val
                p.data.settings.setdefault("voice", {})["profile"] = v_val
                try:
                    prof_obj = load_profile(v_val)
                    prof_prov = prof_obj.get("provider")
                    if prof_prov:
                        p.data.settings.setdefault("stage_models", {})["voice"] = prof_prov
                except Exception:
                    pass
                for sc in p.scenes:
                    sc.voice_profile = v_val
                p.save_scenes()
            else:
                p.data.settings.setdefault("stage_models", {})["voice"] = v_val
                cur_prof = p.data.settings.get("voice_profile")
                cur_prov = None
                if cur_prof:
                    try:
                        cur_prov = load_profile(cur_prof).get("provider")
                    except Exception:
                        pass
                if cur_prov != v_val:
                    for vp in list_profiles():
                        if vp.get("provider") == v_val:
                            p.data.settings["voice_profile"] = vp["name"]
                            for sc in p.scenes:
                                sc.voice_profile = vp["name"]
                            p.save_scenes()
                            break
        if "render" in req.stage_models:
            p.data.settings.setdefault("rendering", {})["encoder"] = req.stage_models["render"]
        if "animation" in req.stage_models:
            anim_m = req.stage_models["animation"]
            model_to_style = {
                "remotion_coordinate_scale": ("coordinate_zero", "green_cutting_mat", "#0D9488"),
                "remotion_archival_doc": ("archival_history", "parchment_paper", "#C2410C"),
                "remotion_vox_split": ("vox_journalism", "vox_charcoal", "#FACC15"),
                "remotion_finance_candlestick": ("finance_market", "finance_grid", "#10B981"),
                "remotion_blueprint": ("tactile_blueprint", "blueprint_grid", "#00F5FF"),
                "remotion_fox": ("fox_documentary", "translucent_overlay", "#38BDF8"),
                "remotion": ("modern_tech_explainer", "dark_obsidian", "#A855F7"),
            }
            if anim_m in model_to_style:
                st, th, ac = model_to_style[anim_m]
                rem = p.data.settings.setdefault("remotion", {})
                rem["style"] = st
                rem["theme"] = th
                rem["accentColor"] = ac
                p.data.settings["remotion_style"] = st
        p.save()
    return {"status": "updated", "stage_models": p.settings.get("stage_models", {}), "voice_profile": p.settings.get("voice_profile")}


@app.get("/api/projects/{project_id}/status")
def get_project_status(project_id: str):
    """Return the small, frequently-polled project status payload."""
    if not (PROJECTS_DIR / project_id).exists():
        raise HTTPException(status_code=404, detail="Project not found")
    p = get_project(project_id)
    return {
        "project": p.data.model_dump(mode="json"),
        "outputs": p.data.outputs,
        "scene_count": len(p.active_scenes()),
    }


@app.get("/api/projects/{project_id}")
def get_project_details(project_id: str):
    if not (PROJECTS_DIR / project_id).exists():
        raise HTTPException(status_code=404, detail="Project not found")
    p = get_project(project_id)
    if p.data.state == "running" and project_id not in active_pipelines:
        p.data.state = "paused"
        if not p.data.activity or "interrupted" not in p.data.activity.lower():
            p.data.activity = "Interrupted (click Resume to continue)"
        p.save()
    img_details = (p.data.usage.stage_details or {}).get("images") or {}
    if not p.data.usage.stage_costs or "breakdown" not in img_details:
        try:
            from core.pricing import calculate_and_update_project_costs
            calculate_and_update_project_costs(p)
        except Exception:
            pass
    final_file = None
    final_rel = (p.data.outputs.get("final") if p.data.outputs else None) or f"final/{project_id}.mp4"
    final_abs = p.path(final_rel)
    if (not final_abs.exists() or not final_abs.is_file()) and p.data.outputs and p.data.outputs.get("external_archive_path"):
        ext_candidate = Path(p.data.outputs["external_archive_path"])
        if ext_candidate.exists() and ext_candidate.is_file():
            final_abs = ext_candidate
            if p.data.outputs.get("final") != str(ext_candidate.resolve()):
                p.data.outputs["final"] = str(ext_candidate.resolve())
                p.save()
    if not final_abs.exists() or not final_abs.is_file():
        default_candidate = p.path(f"final/{project_id}.mp4")
        if default_candidate.exists() and default_candidate.is_file():
            final_abs = default_candidate
        else:
            final_folder = p.path("final")
            if final_folder.exists() and final_folder.is_dir():
                mp4s = sorted(final_folder.glob("*.mp4"), key=lambda f: f.stat().st_mtime, reverse=True)
                if mp4s:
                    final_abs = mp4s[0]

    final_dir = final_abs.parent if final_abs.exists() else p.path("final").resolve()

    if final_abs.exists() and final_abs.is_file():
        try:
            st = final_abs.stat()
            from datetime import datetime
            is_ext = bool(
                p.data.outputs.get("archived_to_external")
                or (p.data.outputs.get("external_archive_path") and Path(p.data.outputs["external_archive_path"]).resolve() == final_abs.resolve())
                or (final_abs.is_absolute() and final_abs.drive and final_abs.drive.upper() != PROJECTS_DIR.drive.upper())
            )
            rel_display = str(final_abs.resolve()) if (is_ext or final_abs.is_absolute()) else f"projects/{project_id}/{final_rel}".replace("\\", "/")
            final_file = {
                "exists": True,
                "filename": final_abs.name,
                "rel_path": rel_display,
                "abs_path": str(final_abs.resolve()),
                "dir_path": str(final_dir.resolve()),
                "size_bytes": st.st_size,
                "size_mb": round(st.st_size / (1024 * 1024), 2),
                "mtime": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
                "is_external": is_ext,
                "external_path": str(final_abs.resolve()) if is_ext else None,
            }
        except Exception:
            pass
    else:
        final_file = {
            "exists": False,
            "filename": f"{project_id}.mp4",
            "rel_path": f"projects/{project_id}/final/{project_id}.mp4",
            "abs_path": str(p.path("final", f"{project_id}.mp4").resolve()),
            "dir_path": str(final_dir.resolve()),
            "is_external": False,
            "external_path": None,
        }

    from core.base_pipeline import is_avatar_overlapping_scene
    scenes_res = []
    for i, s in enumerate(p.scenes):
        sd = s.model_dump(mode="json")
        sd["is_avatar_overlapping"] = is_avatar_overlapping_scene(p, s, i, p.scenes)
        scenes_res.append(sd)

    return {
        "project": p.data.model_dump(mode="json"),
        "scenes": scenes_res,
        "script": p.read_json("script/script.json"),
        "research": p.read_json("research/research.json"),
        "final_file": final_file,
    }


@app.get("/api/projects/{project_id}/video")
def get_project_video(project_id: str):
    """Stream final project video supporting both local and external archive locations."""
    if not (PROJECTS_DIR / project_id).exists():
        raise HTTPException(status_code=404, detail="Project not found")
    p = get_project(project_id)
    final_abs = None
    final_rel = (p.data.outputs.get("final") if p.data.outputs else None) or f"final/{project_id}.mp4"
    candidate = p.path(final_rel)
    if candidate.exists() and candidate.is_file():
        final_abs = candidate
    elif p.data.outputs and p.data.outputs.get("external_archive_path"):
        ext_candidate = Path(p.data.outputs["external_archive_path"])
        if ext_candidate.exists() and ext_candidate.is_file():
            final_abs = ext_candidate
            if p.data.outputs.get("final") != str(ext_candidate.resolve()):
                p.data.outputs["final"] = str(ext_candidate.resolve())
                p.save()
    if not final_abs:
        default_local = p.path(f"final/{project_id}.mp4")
        if default_local.exists() and default_local.is_file():
            final_abs = default_local

    if not final_abs or not final_abs.exists() or not final_abs.is_file():
        raise HTTPException(status_code=404, detail="Project video not found")

    no_cache = {
        "Cache-Control": "no-cache, no-store, must-revalidate",
        "Pragma": "no-cache",
        "Expires": "0",
    }
    return FileResponse(final_abs, media_type="video/mp4", headers=no_cache)


@app.post("/api/projects/{project_id}/quality-review")
def review_project_video_quality(project_id: str):
    """Inspect the rendered video and compare recognized speech with narration."""
    if not (PROJECTS_DIR / project_id).exists():
        raise HTTPException(status_code=404, detail="Project not found")
    project = get_project(project_id)
    try:
        from core.video_quality_review import review_rendered_video
        return review_rendered_video(project)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        log.exception("Rendered video quality review failed for %s", project_id)
        raise HTTPException(status_code=500, detail=f"Quality review failed: {exc}") from exc


@app.get("/api/projects/{project_id}/quality-review")
def get_project_video_quality_review(project_id: str):
    if not (PROJECTS_DIR / project_id).exists():
        raise HTTPException(status_code=404, detail="Project not found")
    return get_project(project_id).read_json("final/quality_review.json")


@app.post("/api/projects/{project_id}/open_folder")
def open_project_video_folder(project_id: str, select_file: bool = False):
    if not (PROJECTS_DIR / project_id).exists():
        raise HTTPException(status_code=404, detail="Project not found")
    p = get_project(project_id)
    final_rel = (p.data.outputs.get("final") if p.data.outputs else None) or f"final/{project_id}.mp4"
    final_abs = p.path(final_rel).resolve()
    if (not final_abs.exists() or not final_abs.is_file()) and p.data.outputs and p.data.outputs.get("external_archive_path"):
        ext_candidate = Path(p.data.outputs["external_archive_path"])
        if ext_candidate.exists() and ext_candidate.is_file():
            final_abs = ext_candidate.resolve()
            if p.data.outputs.get("final") != str(ext_candidate.resolve()):
                p.data.outputs["final"] = str(ext_candidate.resolve())
                p.save()
    if not final_abs.exists() or not final_abs.is_file():
        default_candidate = p.path(f"final/{project_id}.mp4").resolve()
        if default_candidate.exists() and default_candidate.is_file():
            final_abs = default_candidate
        else:
            final_folder = p.path("final")
            if final_folder.exists() and final_folder.is_dir():
                mp4s = sorted(final_folder.glob("*.mp4"), key=lambda f: f.stat().st_mtime, reverse=True)
                if mp4s:
                    final_abs = mp4s[0].resolve()

    final_dir = final_abs.parent if final_abs.exists() else p.path("final").resolve()
    if not final_dir.exists():
        try:
            final_dir.mkdir(parents=True, exist_ok=True)
        except Exception:
            final_dir = p.dir.resolve()

    try:
        if sys.platform == "win32":
            opened = False
            # When select_file is explicitly requested and the target video exists,
            # launch explorer with an unquoted /select flag and quoted path so Windows flag parsing works:
            # (Note: passing list ['explorer.exe', f'/select,{path}'] causes Python to quote '/select,C:\...'
            # which breaks explorer's command-line switch parsing and causes Windows to fall back to Documents).
            if select_file and final_abs.exists() and final_abs.is_file():
                try:
                    subprocess.Popen(f'explorer.exe /select,"{final_abs}"')
                    opened = True
                except Exception:
                    opened = False

            if not opened:
                # Open the exact auto-detected directory directly in Windows File Explorer
                try:
                    if hasattr(os, "startfile") and final_dir.exists():
                        os.startfile(str(final_dir))
                    else:
                        subprocess.Popen(f'explorer.exe "{final_dir}"')
                except Exception:
                    subprocess.Popen(["explorer.exe", str(final_dir)])
        elif sys.platform == "darwin":
            if select_file and final_abs.exists() and final_abs.is_file():
                subprocess.Popen(["open", "-R", str(final_abs)])
            else:
                subprocess.Popen(["open", str(final_dir)])
        else:
            subprocess.Popen(["xdg-open", str(final_dir)])
        return {"status": "ok", "folder_path": str(final_dir), "file_path": str(final_abs)}
    except Exception as e:
        return {"status": "error", "detail": str(e), "folder_path": str(final_dir), "file_path": str(final_abs)}


@app.get("/api/projects/{project_id}/costs")
def get_project_costs(project_id: str):
    if not (PROJECTS_DIR / project_id).exists():
        raise HTTPException(status_code=404, detail="Project not found")
    p = get_project(project_id)
    from core.pricing import calculate_and_update_project_costs
    return calculate_and_update_project_costs(p)


@app.get("/api/provider-balances")
def get_provider_balances():
    from core.provider_balance import get_provider_balances as lookup_balances
    return {"providers": lookup_balances(get_secret)}


@app.on_event("startup")
def _start_music_watch_poller():
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return
    try:
        music_cfg = (load_settings() or {}).get("music") or {}
        if not music_cfg.get("auto_detect_enabled", True):
            return
        interval = max(5, int(music_cfg.get("auto_detect_interval_sec", 15)))
    except Exception:
        interval = 15

    def _poll():
        from generators.music import sync_watch_folder
        while True:
            try:
                cfg = (load_settings() or {}).get("music") or {}
                if cfg.get("auto_detect_enabled", True):
                    sync_watch_folder(directory="data/music", use_ai=True)
            except Exception as exc:
                log.warning("Background music watch sync failed: %s", exc)
            time.sleep(interval)

    import threading
    threading.Thread(target=_poll, name="music-watch-poller", daemon=True).start()


# ---------------- Background Music Endpoints ----------------
@app.get("/api/music/tracks")
def get_music_tracks():
    from generators.music import (
        EXCLUDED_MUSIC_DIRS,
        MOOD_CATEGORY_METADATA,
        _is_excluded_music_path,
        maybe_sync_watch_folder,
    )

    music_dir = DATA_DIR / "music"
    if not music_dir.exists():
        return {"tracks": [], "categories": dict(MOOD_CATEGORY_METADATA), "total": 0}

    try:
        if music_dir.resolve() == (ROOT / "data" / "music").resolve():
            maybe_sync_watch_folder("data/music")
    except Exception as exc:
        log.warning("Watch folder auto-sync skipped in get_music_tracks: %s", exc)

    # Load catalog if present
    catalog_path = music_dir / "catalog.json"
    catalog_data = {}
    if catalog_path.exists():
        try:
            catalog_data = json.loads(catalog_path.read_text(encoding="utf-8"))
        except Exception as e:
            log.warning("Could not read music catalog: %s", e)

    categories = dict(catalog_data.get("categories", {}))
    for mood_key, mood_meta in MOOD_CATEGORY_METADATA.items():
        categories.setdefault(mood_key, dict(mood_meta))

    cataloged_tracks = {t.get("filename"): t for t in catalog_data.get("tracks", [])}
    cataloged_by_basename = {t.get("basename"): t for t in catalog_data.get("tracks", [])}

    audio_exts = {".mp3", ".wav", ".m4a", ".ogg", ".flac", ".aac"}
    tracks = []

    # Walk all audio files recursively
    for p in sorted(music_dir.rglob("*")):
        if p.is_file() and p.suffix.lower() in audio_exts:
            rel = p.relative_to(music_dir).as_posix()
            if _is_excluded_music_path(rel):
                continue
            
            # Check if this track is in the catalog
            cat_entry = cataloged_tracks.get(rel) or cataloged_by_basename.get(p.name)
            if cat_entry and str(cat_entry.get("category", "")).strip().lower() in EXCLUDED_MUSIC_DIRS:
                continue
            if cat_entry:
                entry = dict(cat_entry)
                entry["filename"] = rel
                entry["id"] = rel
                entry["size_mb"] = round(p.stat().st_size / (1024 * 1024), 2)
                entry["url"] = f"/api/music/audio/{rel}"
                tracks.append(entry)
            else:
                cat_key = p.parent.name if p.parent != music_dir else "custom"
                cat_label = categories.get(cat_key, {}).get("label", cat_key.replace("_", " ").title())
                clean_name = p.stem.replace("_", " ").title()
                tracks.append({
                    "id": rel,
                    "name": clean_name,
                    "category": cat_key,
                    "category_label": cat_label,
                    "filename": rel,
                    "basename": p.name,
                    "size_mb": round(p.stat().st_size / (1024 * 1024), 2),
                    "mood": "Ambient",
                    "description": "User uploaded or custom ambient music.",
                    "tags": [cat_key],
                    "url": f"/api/music/audio/{rel}"
                })

    return {
        "categories": categories,
        "tracks": tracks,
        "total": len(tracks)
    }


@app.get("/api/music/audio/{filepath:path}")
def stream_music_audio(filepath: str):
    music_dir = (DATA_DIR / "music").resolve()
    target = (music_dir / filepath).resolve()

    # Prevent directory traversal attacks
    if not (target == music_dir or music_dir in target.parents):
        raise HTTPException(status_code=403, detail="Forbidden path")

    # If direct relative path doesn't exist, search recursively by filename
    if not target.exists() or not target.is_file():
        fname = Path(filepath).name.lower()
        found = None
        for p in music_dir.rglob("*"):
            if p.is_file() and p.name.lower() == fname:
                found = p
                break
        if found:
            target = found
        else:
            raise HTTPException(status_code=404, detail="Music track not found")

    media_type = "audio/mpeg" if target.suffix.lower() == ".mp3" else "audio/wav"
    return FileResponse(target, media_type=media_type)


# ---------------- OpenOpus Classical Music Endpoints ----------------
import generators.openopus as openopus_module


class OpenOpusImportRequest(BaseModel):
    composer: str
    work: str
    audio_url: str
    epoch: Optional[str] = ""
    genre: Optional[str] = ""
    openopus_id: Optional[str] = ""


@app.get("/api/music/openopus/composers")
def get_openopus_composers(epoch: Optional[str] = None):
    try:
        if epoch and epoch.strip().lower() not in ("all", "popular", ""):
            comps = openopus_module.get_composers_by_epoch(epoch)
        else:
            comps = openopus_module.get_popular_composers()
        return {"composers": comps}
    except Exception as e:
        log.error("Failed to fetch OpenOpus composers: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/music/openopus/composers/search")
def search_openopus_composers(q: str = Query("")):
    try:
        comps = openopus_module.search_composers(q)
        return {"composers": comps}
    except Exception as e:
        log.error("Failed to search OpenOpus composers: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/music/openopus/works")
def get_openopus_works(composer_id: str = Query(...), genre: Optional[str] = None):
    try:
        works = openopus_module.get_composer_works(composer_id, genre)
        return {"works": works}
    except Exception as e:
        log.error("Failed to fetch OpenOpus works: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/music/openopus/works/search")
def search_openopus_works(q: str = Query("")):
    try:
        works = openopus_module.search_works(q)
        return {"works": works}
    except Exception as e:
        log.error("Failed to search OpenOpus works: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/music/openopus/resolve-audio")
def resolve_openopus_audio(composer: str = Query(...), work: str = Query(...)):
    try:
        candidates = openopus_module.resolve_public_domain_audio(composer, work)
        return {"candidates": candidates}
    except Exception as e:
        log.error("Failed to resolve public domain audio: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/music/openopus/import-work")
def import_openopus_work(req: OpenOpusImportRequest):
    try:
        entry = openopus_module.download_and_ingest_classical_track(
            composer_name=req.composer,
            work_title=req.work,
            audio_url=req.audio_url,
            epoch=req.epoch or "",
            genre=req.genre or "",
            openopus_id=req.openopus_id or "",
        )
        return {"status": "imported", "track": entry}
    except Exception as e:
        log.error("Failed to import OpenOpus work: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/music/openopus/upload-work")
async def upload_openopus_work(
    file: UploadFile = File(...),
    composer: str = Form(...),
    work: str = Form(...),
    epoch: str = Form(""),
    genre: str = Form(""),
    openopus_id: str = Form(""),
):
    try:
        comp_slug = openopus_module.slugify(composer) or "classical"
        work_slug = openopus_module.slugify(work) or "opus"
        target_dir = ROOT / "data" / "music" / "classical" / comp_slug
        target_dir.mkdir(parents=True, exist_ok=True)
        final_mp3 = target_dir / f"{work_slug}.mp3"
        tmp_raw = target_dir / f"upload_tmp_{work_slug}_{file.filename}"

        content = await file.read()
        tmp_raw.write_bytes(content)

        # Convert / normalize to mp3
        try:
            cmd = [
                "ffmpeg", "-y", "-i", str(tmp_raw),
                "-vn", "-ar", "44100", "-ac", "2", "-b:a", "192k",
                str(final_mp3)
            ]
            await asyncio.to_thread(
                subprocess.run, cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True
            )
        except Exception as conv_e:
            log.warning("FFmpeg convert uploaded track fallback: %s", conv_e)
            if tmp_raw.exists():
                tmp_raw.rename(final_mp3)
        finally:
            if tmp_raw.exists():
                try:
                    tmp_raw.unlink()
                except Exception:
                    pass

        # Ingest metadata and duration
        duration = 0.0
        try:
            probe_cmd = [
                "ffprobe", "-v", "error", "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1", str(final_mp3)
            ]
            raw_duration = await asyncio.to_thread(
                subprocess.check_output, probe_cmd, stderr=subprocess.STDOUT
            )
            duration = float(raw_duration.decode("utf-8").strip())
        except Exception:
            pass

        vibe_info = openopus_module.map_classical_to_vibe(epoch, genre, work)
        cat = vibe_info["category"]
        rel_path = final_mp3.relative_to(ROOT / "data" / "music").as_posix()
        size_mb = round(final_mp3.stat().st_size / (1024 * 1024), 2)

        entry = {
            "id": rel_path,
            "name": f"{composer}: {work}",
            "category": cat,
            "category_label": cat.replace("_", " ").title(),
            "filename": rel_path,
            "basename": final_mp3.name,
            "size_mb": size_mb,
            "duration": round(duration, 1),
            "mood": f"Classical {epoch.title()} ({genre.title()})",
            "description": f"Composed by {composer} ({epoch.title()}). Sourced via User Audio Upload & OpenOpus.",
            "energy_level": vibe_info["energy_level"],
            "movement_roles": vibe_info["movement_roles"],
            "tags": ["classical", openopus_module.slugify(composer), openopus_module.slugify(epoch), openopus_module.slugify(genre)],
            "source": "openopus",
            "composer": composer,
            "work": work,
            "epoch": epoch,
            "genre": genre,
            "openopus_id": openopus_id,
            "url": f"/api/music/audio/{rel_path}",
        }

        cat_file = ROOT / "data" / "music" / "catalog.json"
        catalog_data = {"categories": {}, "tracks": []}
        if cat_file.exists():
            try:
                catalog_data = json.loads(cat_file.read_text(encoding="utf-8"))
            except Exception:
                pass
        tracks = [t for t in catalog_data.get("tracks", []) if t.get("filename") != rel_path]
        tracks.append(entry)
        catalog_data["tracks"] = tracks
        cat_file.write_text(json.dumps(catalog_data, indent=2, ensure_ascii=False), encoding="utf-8")

        return {"status": "uploaded", "track": entry}
    except Exception as e:
        log.error("Failed to upload classical work: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/music/upload")
async def upload_music_track(
    file: UploadFile = File(...),
    category: Optional[str] = Form(None)
):
    music_dir = DATA_DIR / "music"
    if category and re.match(r"^[a-zA-Z0-9_\-]+$", category):
        target_dir = music_dir / category
    else:
        target_dir = music_dir
    target_dir.mkdir(parents=True, exist_ok=True)

    raw_name = file.filename or "ambient_track.mp3"
    clean_name = re.sub(r"[^a-zA-Z0-9_\-\.]", "_", raw_name)
    target = target_dir / clean_name
    content = await file.read()
    target.write_bytes(content)

    rel_path = target.relative_to(music_dir).as_posix()
    try:
        from generators.music import sync_catalog
        sync_catalog("data/music")
    except Exception as e:
        log.warning("Catalog sync after single upload failed: %s", e)
    return {"status": "uploaded", "filename": rel_path}

@app.post("/api/music/upload-multiple")
async def upload_multiple_music_tracks(
    files: List[UploadFile] = File(...),
    category: Optional[str] = Form(None)
):
    """Upload one or more music tracks (audio files) with auto-categorization and safe conflict resolution."""
    music_dir = DATA_DIR / "music"
    music_dir.mkdir(parents=True, exist_ok=True)
    audio_exts = {".mp3", ".wav", ".m4a", ".ogg", ".flac", ".aac"}

    from generators.music import CATEGORY_KEYWORDS, sync_catalog

    def detect_cat(name: str) -> str:
        stem_clean = Path(name).stem.lower().replace("_", " ").replace("-", " ")
        scores = {cat: 0 for cat in CATEGORY_KEYWORDS}
        for cat, kws in CATEGORY_KEYWORDS.items():
            for kw in kws:
                if kw.lower() in stem_clean:
                    scores[cat] += 1
        best_cat = max(scores, key=lambda k: scores[k])
        return best_cat if scores[best_cat] > 0 else "chill"

    is_auto = (category is None or category.strip().lower() in ("auto", "", "none"))
    uploaded = []

    for file in files:
        raw_name = file.filename or "ambient_track.mp3"
        ext = Path(raw_name).suffix.lower()
        if ext not in audio_exts:
            continue

        target_cat = detect_cat(raw_name) if is_auto else category.strip()
        if not re.match(r"^[a-zA-Z0-9_\-]+$", target_cat):
            target_cat = "chill"

        target_dir = music_dir / target_cat
        target_dir.mkdir(parents=True, exist_ok=True)

        clean_stem = re.sub(r"[^a-zA-Z0-9_\-]", "_", Path(raw_name).stem).strip("_") or "track"
        target = target_dir / f"{clean_stem}{ext}"

        # Safe conflict resolution: non-destructive de-duplication
        counter = 1
        while target.exists():
            target = target_dir / f"{clean_stem}_{counter}{ext}"
            counter += 1

        content = await file.read()
        target.write_bytes(content)
        rel_path = target.relative_to(music_dir).as_posix()
        uploaded.append({
            "filename": rel_path,
            "category": target_cat,
            "name": target.name
        })

    try:
        sync_catalog("data/music")
    except Exception as e:
        log.warning("Catalog sync after multiple upload failed: %s", e)

    return {"status": "uploaded", "count": len(uploaded), "files": uploaded}


class YouTubeMusicImportRequest(BaseModel):
    url: str
    name: Optional[str] = None
    category: Optional[str] = "chill"
    max_duration_seconds: Optional[int] = 1200


@app.post("/api/music/youtube-info")
async def get_youtube_music_info(req: YouTubeMusicImportRequest):
    """Retrieve video title and duration from a YouTube URL before full conversion."""
    try:
        import generators.youtube_music as ym
        if not ym.is_valid_youtube_url(req.url):
            raise HTTPException(status_code=400, detail="Invalid YouTube URL or video ID")
        info = await asyncio.to_thread(ym.get_youtube_video_info, req.url)
        return info
    except Exception as e:
        log.warning("Failed to retrieve YouTube video info: %s", e)
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/music/youtube-import")
async def import_youtube_ambient_track(req: YouTubeMusicImportRequest):
    """Extract audio from YouTube URL and convert to MP3 track for Ambient Music Library."""
    try:
        import generators.youtube_music as ym
        if not ym.is_valid_youtube_url(req.url):
            raise HTTPException(status_code=400, detail="Invalid YouTube video URL or ID")

        entry = await asyncio.to_thread(
            ym.download_and_convert_youtube_track,
            url=req.url,
            track_name=req.name,
            category=req.category or "custom",
            max_duration_seconds=req.max_duration_seconds or 1200,
        )
        return {"status": "success", "track": entry}
    except Exception as e:
        log.error("Failed to import YouTube track: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/api/music/tracks/{filepath:path}")
def delete_music_track(filepath: str):
    music_dir = (DATA_DIR / "music").resolve()
    target = (music_dir / filepath).resolve()

    if not (target == music_dir or music_dir in target.parents):
        raise HTTPException(status_code=403, detail="Forbidden path")

    if not target.exists() or not target.is_file():
        fname = Path(filepath).name.lower()
        for p in music_dir.rglob("*"):
            if p.is_file() and p.name.lower() == fname:
                target = p
                break

    if target.exists() and target.is_file():
        target.unlink()
        return {"status": "deleted", "filename": filepath}
    raise HTTPException(status_code=404, detail="Music track not found")


# --- TypeSafe AI Inventory Grading Endpoints (ADR 0017) ---
class CategorizeMusicTrackRequest(BaseModel):
    filename: str
    mode: str
    mood: Optional[str] = None


@app.post("/api/music/categorize")
def categorize_music_track(req: CategorizeMusicTrackRequest):
    from generators.music import CATEGORY_TO_SCENE_TAG, MUSIC_MOODS, sync_catalog

    valid_moods = set(MUSIC_MOODS)
    if req.mode not in {"manual", "typesafe"}:
        raise HTTPException(status_code=400, detail="mode must be manual or typesafe")
    if req.mode == "manual" and req.mood not in valid_moods:
        raise HTTPException(status_code=400, detail="mood must be happy, chill, heavy, mysterious, or battle")

    music_dir = (DATA_DIR / "music").resolve()
    target = (music_dir / req.filename).resolve()
    if music_dir not in target.parents or not target.is_file():
        raise HTTPException(status_code=404, detail="Music track not found")
    filename = target.relative_to(music_dir).as_posix()

    catalog = sync_catalog(str(music_dir))
    track = next(
        (item for item in catalog.get("tracks", [])
         if str(item.get("filename", "")).replace("\\", "/") == filename),
        None,
    )
    if track is None:
        raise HTTPException(status_code=404, detail="Track is missing from the music catalog")

    mood = req.mood
    if req.mode == "typesafe":
        from providers.typesafe_client import TypeSafeClient
        client = TypeSafeClient()
        if not client.is_configured():
            raise HTTPException(status_code=503, detail="TypeSafe Jev is not configured")
        context = " ".join(str(track.get(key) or "") for key in ("mood", "description", "tags", "category_label"))
        mood = client.classify_music_mood(
            str(track.get("name") or target.stem),
            context,
            subject_label="ambient music track",
        )
        if mood not in valid_moods:
            raise HTTPException(status_code=502, detail="TypeSafe Jev could not determine a music mood")

    track["category"] = mood
    track["category_label"] = mood.title()
    if mood == "battle":
        track["scene_tag"] = "battle"
        track["scene_tags"] = ["battle", "serious"]
    else:
        stag = CATEGORY_TO_SCENE_TAG.get(mood, "explanation")
        track["scene_tag"] = stag
        track["scene_tags"] = [stag]
    track["manual_category_override"] = (req.mode == "manual")
    catalog_path = music_dir / "catalog.json"
    catalog_path.write_text(json.dumps(catalog, indent=2, ensure_ascii=False), encoding="utf-8")
    return {"status": "categorized", "filename": filename, "mood": mood, "mode": req.mode}


class SyncWatchFolderRequest(BaseModel):
    watch_dir: Optional[str] = None
    use_ai: bool = True
    force: bool = False


@app.get("/api/music/watch-status")
def get_music_watch_status():
    from generators.music import get_watch_sync_status
    return get_watch_sync_status()


@app.post("/api/music/sync-watch-folder")
async def trigger_sync_watch_folder(req: Optional[SyncWatchFolderRequest] = None):
    from generators.music import sync_watch_folder
    body = req or SyncWatchFolderRequest()
    return await asyncio.to_thread(
        sync_watch_folder,
        body.watch_dir,
        str(DATA_DIR / "music"),
        use_ai=body.use_ai,
        force=body.force,
    )


_music_grade_state = {
    "running": False,
    "progress": 0,
    "total": 0,
    "current_track": "",
    "result": None,
    "error": None
}


@app.get("/api/music/grade-status")
def get_music_grade_status():
    return _music_grade_state


@app.post("/api/music/grade-inventory")
async def trigger_grade_inventory(background_tasks: BackgroundTasks, force: bool = False):
    global _music_grade_state
    if _music_grade_state["running"]:
        return {"status": "already_running", "detail": "Grading is already in progress"}

    from scripts.grade_music_catalog import grade_inventory

    def run_grading_task():
        global _music_grade_state
        _music_grade_state["running"] = True
        _music_grade_state["error"] = None
        _music_grade_state["progress"] = 0
        def on_prog(cur, tot, name):
            _music_grade_state["progress"] = cur
            _music_grade_state["total"] = tot
            _music_grade_state["current_track"] = name
        try:
            res = grade_inventory(force=force, progress_callback=on_prog)
            _music_grade_state["result"] = res
        except Exception as e:
            _music_grade_state["error"] = str(e)
        finally:
            _music_grade_state["running"] = False

    background_tasks.add_task(run_grading_task)
    return {"status": "started"}


class UpdateProjectMusicRequest(BaseModel):
    track: Optional[str] = None
    volume_db: Optional[float] = None
    enabled: Optional[bool] = None


@app.get("/api/tts/bluemagpie_status")
def get_bluemagpie_status(auto_start: bool = True):
    from providers.tts import ensure_bluemagpie_server
    import requests as _req
    try:
        r = _req.get("http://127.0.0.1:8008/health", timeout=2.5)
        if r.status_code == 200:
            d = r.json()
            return {"online": True, **d}
    except Exception:
        pass
    if auto_start:
        ensure_bluemagpie_server("http://127.0.0.1:8008", wait_seconds=4.0)
        try:
            r = _req.get("http://127.0.0.1:8008/health", timeout=2.0)
            if r.status_code == 200:
                d = r.json()
                return {"online": True, **d}
        except Exception:
            pass
    return {"online": False, "device": "offline", "gpu_name": None}


@app.get("/api/tts/moss_status")
def get_moss_status(auto_start: bool = False):
    from providers.tts import _moss_tts_health, ensure_moss_tts_server
    installed = (ROOT / ".venv_moss_tts" / "Scripts" / "python.exe").exists()
    d = _moss_tts_health("http://127.0.0.1:50050", timeout=2.0)
    if d:
        return {"online": True, "installed": installed, **d}
    if auto_start and installed:
        d = ensure_moss_tts_server("http://127.0.0.1:50050", wait_seconds=4.0)
        if d:
            return {"online": True, "installed": installed, **d}
    return {"online": False, "installed": installed, "device": "offline", "gpu_name": None}


@app.post("/api/projects/{project_id}/music")
def update_project_music(project_id: str, req: UpdateProjectMusicRequest):
    if not (PROJECTS_DIR / project_id).exists():
        raise HTTPException(status_code=404, detail="Project not found")
    p = get_project(project_id)
    with p.lock:
        m = p.data.settings.setdefault("music", {})
        if req.track is not None:
            m["track"] = req.track
            if req.track.lower() in ("none", "off", "disabled", "false", "no_music"):
                m["enabled"] = False
            else:
                m["enabled"] = True
        if req.volume_db is not None:
            m["volume_db"] = req.volume_db
        if req.enabled is not None:
            m["enabled"] = req.enabled
        p.save()
    return {"status": "updated", "music": p.settings.get("music", {})}


@app.post("/api/projects/{project_id}/start")
def start_project_pipeline(project_id: str, background_tasks: BackgroundTasks, stop_at: Optional[str] = None):
    p = get_project(project_id)
    if not queue_pipeline_run(p, background_tasks, stop_at=stop_at):
        return {"status": "already_running"}
    return {"status": "started", "stop_at": stop_at}


@app.post("/api/projects/{project_id}/run_stage/{stage_name}")
def run_stage_endpoint(project_id: str, stage_name: str, background_tasks: BackgroundTasks):
    p = get_project(project_id)
    if stage_name not in STAGES:
        raise HTTPException(status_code=400, detail=f"Invalid stage name '{stage_name}'")

    def prepare(project: Project):
        project.set_stage(stage_name, Status.PENDING)

    def run_requested_stage(pipeline):
        if stage_name == "images" and any((scene.image.meta or {}).get("prompt_stale") for scene in pipeline.p.scenes):
            pipeline.run_stage("prompts")
        pipeline.run_stage(stage_name)

    if not queue_pipeline_job(
        p, background_tasks, run_requested_stage, prepare=prepare
    ):
        return {"status": "already_running"}
    return {"status": "started_stage", "stage": stage_name}



@app.post("/api/projects/{project_id}/run_cascade/{from_stage}")
def run_cascade_endpoint(project_id: str, from_stage: str, background_tasks: BackgroundTasks):
    p = get_project(project_id)

    if from_stage == "script":
        cascade_stages = ["script", "scenes", "prompts", "images", "voice", "music", "animation", "subtitles", "render"]
    elif from_stage == "scenes":
        cascade_stages = ["scenes", "prompts", "images", "animation", "subtitles", "render"]
    else:
        raise HTTPException(status_code=400, detail=f"Unsupported cascade start stage '{from_stage}'")

    def prepare(project: Project):
        for stage in cascade_stages:
            project.set_stage(stage, Status.PENDING)
        project.data.activity = f"Cascading generation from {from_stage} through to final video..."

    if not queue_pipeline_run(p, background_tasks, prepare=prepare):
        return {"status": "already_running"}
    return {"status": "started_cascade", "from_stage": from_stage, "stages": cascade_stages}

@app.get("/api/projects/{project_id}/script-consistency")
def get_project_script_consistency(project_id: str):
    """Run deterministic cross-scene numerical & casualty contradiction checks."""
    p = get_project(project_id)
    from core.script_consistency import audit_project_script_consistency
    return audit_project_script_consistency(p)


@app.post("/api/projects/{project_id}/assemble")
def assemble_project_pipeline(project_id: str, background_tasks: BackgroundTasks, force: bool = False):
    p = get_project(project_id)
    if not force and not bool((p.data.settings or {}).get("allow_script_contradictions", False)):
        from core.script_consistency import audit_project_script_consistency
        consistency = audit_project_script_consistency(p)
        if not consistency["passed"]:
            raise HTTPException(
                status_code=409,
                detail={
                    "message": "Pre-render script consistency check found contradictions.",
                    "contradictions": consistency["contradictions"],
                },
            )

    def prepare(project: Project):
        project.set_stage("subtitles", Status.PENDING)
        project.set_stage("render", Status.PENDING)
        project.data.activity = "Stringing all stages together into final video..."

    if not queue_pipeline_run(p, background_tasks, prepare=prepare):
        return {"status": "already_running"}
    return {"status": "assembling"}


@app.get("/api/projects/{project_id}/stage_data/{stage_name}")
def get_stage_data_endpoint(project_id: str, stage_name: str):
    p = get_project(project_id)
    ret = {}
    if stage_name == "research":
        res_json = p.read_json("research/research.json", {})
        chars = p.read_json("research/characters.json", [])
        if not chars and res_json:
            try:
                from core.character_detector import scan_and_populate_project_characters
                chars = scan_and_populate_project_characters(p)
            except Exception as e:
                log.warning("Auto character discovery failed: %s", e)
        fact_check = p.read_json("research/fact_check_report.json", None)
        ret = {"research": res_json, "characters": chars, "fact_check": fact_check}
    elif stage_name == "script":
        ret = {
            "script_json": p.read_json("script/script.json", {}),
            "script_md": p.read_text("script/script.md", "")
        }
    elif stage_name in ("scenes", "prompts", "images", "voice", "animation", "presenter"):
        if stage_name == "images":
            for sc in p.scenes:
                ensure_initial_image_take(p, sc.scene_id)
        elif stage_name == "voice":
            for sc in p.scenes:
                ensure_initial_voice_take(p, sc.scene_id)
        voice_prof_name = p.settings.get("voice_profile") or p.settings.get("voice", {}).get("profile", "default_local")
        prof = None
        try:
            prof = load_profile(voice_prof_name)
        except Exception:
            pass
        models_list = get_available_checkpoints()
        for extra_m in ("nano-banana-pro", "nano-banana-2", "nano-banana-2.1", "imagen3", "dalle3", "imagen-3.0-generate-002", "gpt-image-1", "fal-ai/flux-1/schnell", "stock"):
            if extra_m not in models_list:
                models_list = [extra_m] + models_list
        scenes_data = []
        auto_mode = p.settings.get("images", {}).get("auto_stock_mode", "balanced")
        try:
            from agents.scene_planner import detect_real_world_footage_target
        except Exception:
            detect_real_world_footage_target = None

        from core.base_pipeline import is_avatar_overlapping_scene

        for idx, sc in enumerate(p.scenes):
            sd = sc.model_dump(mode="json")
            is_overlap = is_avatar_overlapping_scene(p, sc, idx, p.scenes)
            sd["is_avatar_overlapping"] = is_overlap
            if is_overlap:
                sd["avatar_overlap_reason"] = "Avatar Presenter Appearance"
                if not sd.get("avatar_profile"):
                    sd["avatar_profile"] = getattr(sc, "avatar_profile", None) or (p.data.settings or {}).get("default_avatar") or p.settings.get("default_avatar")

            target_kw = sc.search_keyword
            target_src = sc.media_source
            if not target_kw and detect_real_world_footage_target:
                auto_kw, auto_src = detect_real_world_footage_target(sc.narration, sc.visual_description, mode=auto_mode, topic=p.data.topic or "")
                if auto_kw:
                    target_kw = auto_kw
                    target_src = auto_src
            is_stock = bool(sc.image and sc.image.meta and (sc.image.meta.get("is_stock") or sc.image.meta.get("provider") == "stock"))
            is_manual_upload = bool(sc.image and sc.image.meta and (sc.image.meta.get("is_manual_upload") or sc.image.meta.get("provider") == "manual_upload" or sc.image.meta.get("source") == "manual_upload" or getattr(sc, "media_source", None) == "upload"))
            sd["quick_stock_available"] = bool(target_kw)
            sd["quick_stock_target"] = target_kw
            sd["quick_stock_source"] = target_src if target_kw else None
            sd["is_stock_active"] = is_stock
            sd["active_stock_source"] = sc.image.meta.get("source") if is_stock else None
            sd["active_stock_title"] = sc.image.meta.get("title") if is_stock else None
            sd["is_manual_upload"] = is_manual_upload
            sd["manual_upload_filename"] = (sc.image.meta.get("filename") or sc.image.meta.get("title")) if (is_manual_upload and sc.image and sc.image.meta) else None

            imp_diff = (sc.meta or {}).get("import_diff")
            sd["import_diff"] = imp_diff
            sd["has_diff"] = bool(imp_diff)

            img_path = sc.image.path if sc.image and sc.image.path else f"images/{sc.tag}.png"
            sd["image_url"] = f"/media/{p.id}/{img_path}" if p.path(img_path).exists() else None

            # Check if this scene's visual asset was enhanced / upscaled
            img_meta = (sc.image.meta or {}) if sc.image else {}
            sc_meta = sc.meta or {}
            is_enh = bool(
                img_meta.get("enhanced") or img_meta.get("upscaled") or
                sc_meta.get("enhanced") or sc_meta.get("upscaled")
            )
            enh_dict = img_meta.get("enhancement") or sc_meta.get("enhancement") or {}
            orig_sz = enh_dict.get("original_size") or (
                (img_meta.get("original_width"), img_meta.get("original_height")) if img_meta.get("original_width")
                else ((img_meta.get("width"), img_meta.get("height")) if (is_enh and img_meta.get("width") and img_meta.get("width") < 1280) else None)
            )
            sd["is_enhanced"] = is_enh
            sd["enhanced_engine"] = enh_dict.get("engine") or img_meta.get("engine") or ("RealESRGAN_x4plus" if is_enh else None)
            sd["original_resolution"] = orig_sz
            sd["target_resolution"] = enh_dict.get("target_size") or (1920, 1080)

            if stage_name in ("animation", "presenter"):
                anim_rel = f"animation/{sc.tag}.mp4"
                has_anim = p.path(anim_rel).exists()
                if not has_anim and sc.animation and sc.animation.path and p.path(sc.animation.path).exists():
                    has_anim = True
                    anim_rel = sc.animation.path
                sd["has_animation"] = has_anim
                sd["animation_url"] = f"/media/{p.id}/{anim_rel}" if has_anim else None

                anim_meta = (sc.animation.meta if sc.animation else {}) or {}
                comp = anim_meta.get("composition") or anim_meta.get("sceneType")
                sd["remotion_composition"] = comp
                sd["is_remotion"] = bool(comp or anim_meta.get("provider") == "remotion")
                sd["remotion_props"] = anim_meta.get("props", {})
                sd["remotion_provider"] = anim_meta.get("provider", "remotion" if comp else None)
                sd["remotion_reason"] = anim_meta.get("reason", "")

            scenes_data.append(sd)

        total_sc = len(scenes_data)
        stock_avail = sum(1 for sc in scenes_data if sc.get("quick_stock_available"))
        stock_active = sum(1 for sc in scenes_data if sc.get("is_stock_active"))
        diff_count = sum(1 for sc in scenes_data if sc.get("has_diff"))
        enhanced_count = sum(1 for sc in scenes_data if sc.get("is_enhanced"))

        avatar_overlap_scene_ids = [s.get("scene_id") for s in scenes_data if s.get("is_avatar_overlapping")]
        ret = {
            "scenes": scenes_data,
            "total_scenes": total_sc,
            "enhanced_scenes_count": enhanced_count,
            "avatar_enabled": p.is_avatar_enabled(),
            "presenter_placement": (p.data.settings or {}).get("presenter_placement") or p.settings.get("presenter_placement") or "none",
            "default_avatar": (p.data.settings or {}).get("default_avatar") or p.settings.get("default_avatar") or "",
            "avatar_overlapping_scene_ids": avatar_overlap_scene_ids,
            "avatar_overlapping_count": len(avatar_overlap_scene_ids),
            "stock_available_count": stock_avail,
            "stock_active_count": stock_active,
            "has_diff_markers": (diff_count > 0),
            "diff_scenes_count": diff_count,
            "prompts": p.read_json("prompts/image_prompts.json", []),
            "voice_profile": prof,
            "voice_name": voice_prof_name,
            "available_voices": list_profiles(),
            "available_styles": load_settings().get("visual_styles", {}),
            "available_models": models_list,
            "current_style": p.data.settings.get("video", {}).get("visual_style") or p.settings.get("video", {}).get("visual_style", "cinematic_documentary"),
            "current_model": (p.data.settings.get("stage_models", {}).get("images") or p.settings.get("stage_models", {}).get("images") or p.data.settings.get("images", {}).get("provider") or p.settings.get("images", {}).get("provider") or "nano-banana-2.1"),
            "current_steps": p.data.settings.get("images", {}).get("steps") or p.settings.get("images", {}).get("steps", 25),
            "current_cfg": p.data.settings.get("images", {}).get("cfg") or p.settings.get("images", {}).get("cfg", 6.5),
        }
        if stage_name == "presenter":
            ret["current_avatar"] = p.data.settings.get("default_avatar") or p.settings.get("default_avatar") or ""
            ret["presenter_scene_count"] = sum(1 for sc in scenes_data if sc.get("is_presenter") or sc.get("visual_type") == "talking_head")
            try:
                from generators.avatar_generator import list_avatars
                ret["available_avatars"] = list_avatars()
            except Exception:
                ret["available_avatars"] = []
        if stage_name in ("animation", "presenter"):
            global_rem = load_settings().get("remotion", {})
            proj_rem = (p.data.settings.get("remotion") or p.settings.get("remotion") or {})
            active_style = proj_rem.get("style") or p.data.settings.get("remotion_style") or global_rem.get("style", "modern_tech_explainer")
            active_theme = proj_rem.get("theme") or global_rem.get("theme", "dark_obsidian")
            active_density = proj_rem.get("density") or (p.data.settings.get("animation") or {}).get("motion_graphics_density") or global_rem.get("density", "full")
            active_accent = proj_rem.get("accentColor") or global_rem.get("accentColor", "#A855F7")
            active_default_style = proj_rem.get("default_style") or global_rem.get("default_style", "EvidenceHighlightScene")
            anim_model = (p.data.settings.get("stage_models", {}).get("animation") or p.settings.get("stage_models", {}).get("animation") or (p.data.settings.get("animation") or {}).get("provider") or "remotion")
            ret["remotion"] = {
                "style": active_style,
                "theme": active_theme,
                "density": active_density,
                "accentColor": active_accent,
                "default_style": active_default_style,
            }
            ret["animation_model"] = anim_model
            ret["total_rendered_animations"] = sum(1 for s in scenes_data if s.get("has_animation"))
            ret["total_remotion_scenes"] = sum(1 for s in scenes_data if s.get("is_remotion"))
    elif stage_name == "presenter":
        ret["current_avatar"] = p.data.settings.get("default_avatar") or p.settings.get("default_avatar") or ""
        ret["presenter_scene_count"] = sum(1 for sc in scenes_data if sc.get("is_presenter") or sc.get("visual_type") == "talking_head")
    elif stage_name == "subtitles":
        sub_s = p.data.settings.get("subtitles") or p.settings.get("subtitles", {})
        callouts_preview = []
        try:
            from rendering.ffmpeg_renderer import project_timeline
            from generators.motion_callout_generator import extract_motion_callouts
            scenes, slots = project_timeline(p)
            callouts_preview = extract_motion_callouts(
                scenes,
                slots,
                banner_style=sub_s.get("callout_style", "neutral_centered"),
            )
        except Exception:
            pass
        ret = {
            "srt": p.read_text("subtitles/subtitles.srt", ""),
            "ass": p.read_text("subtitles/subtitles.ass", ""),
            "motion_graphics_callouts": bool(sub_s.get("motion_graphics_callouts", sub_s.get("callouts_enabled", True))),
            "callouts_preview": callouts_preview,
            "style": sub_s.get("style", "youtube_standard"),
            "font": sub_s.get("font", "Microsoft JhengHei UI"),
            "callout_style": sub_s.get("callout_style", "neutral_centered"),
        }
    elif stage_name == "music":
        from generators.music import list_tracks, sync_catalog
        music_s = p.data.settings.get("music") or p.settings.get("music", {})
        music_dir = music_s.get("directory", "data/music")
        cat = sync_catalog(music_dir)
        raw_plan = p.read_json("music/music_plan.json", [])

        # Add direct audio playback URL for each segment
        plan_with_urls = []
        for seg in raw_plan:
            seg_copy = dict(seg)
            track_path = seg.get("track", "")
            try:
                p_trk = Path(track_path)
                parts = p_trk.parts
                if "music" in parts:
                    idx = parts.index("music")
                    rel_audio = "/".join(parts[idx+1:]).replace("\\", "/")
                else:
                    rel_audio = f"{p_trk.parent.name}/{p_trk.name}" if p_trk.parent.name else p_trk.name
                seg_copy["audio_url"] = f"/api/music/audio/{rel_audio}"
            except Exception:
                seg_copy["audio_url"] = ""
            plan_with_urls.append(seg_copy)

        # List all available tracks for dropdown selection with rich metadata
        tracks_meta = {t.get("filename"): t for t in cat.get("tracks", [])}
        all_tracks_list = []
        for t in list_tracks(music_dir):
            try:
                rel = t.relative_to(ROOT / music_dir).as_posix()
            except Exception:
                rel = f"{t.parent.name}/{t.name}"
            m_info = tracks_meta.get(rel) or {}
            all_tracks_list.append({
                "name": t.name,
                "category": t.parent.name,
                "path": str(t).replace("\\", "/"),
                "url": f"/api/music/audio/{t.parent.name}/{t.name}",
                "energy_level": m_info.get("energy_level", "mid"),
                "movement_roles": m_info.get("movement_roles", ["intro", "development"]),
                "mood": m_info.get("mood", ""),
                "description": m_info.get("description", ""),
            })

        ret = {
            "music_plan": plan_with_urls,
            "music_settings": music_s,
            "current_vibe": music_s.get("category", music_s.get("vibe", "auto")),
            "topic": p.data.topic or p.topic,
            "categories": list(cat.get("categories", {}).keys()),
            "catalog": cat,
            "available_tracks": all_tracks_list,
            "total_duration": p.data.total_duration_seconds or 0.0,
        }
    elif stage_name == "render":
        ret = {"outputs": p.data.outputs}

    ret["versioning"] = get_stage_versions(p, stage_name)
    return ret


@app.post("/api/projects/{project_id}/scene-prompt-alignment")
def check_scene_prompt_alignment(project_id: str, payload: dict[str, Any]):
    """Independently judge whether one scene's image prompt depicts its narration."""
    scene_id = payload.get("scene_id")
    narration = str(payload.get("narration") or "").strip()
    image_prompt = str(payload.get("image_prompt") or "").strip()
    if not scene_id or not narration or not image_prompt:
        raise HTTPException(status_code=400, detail="Scene ID, narration, and image prompt are required.")

    from providers.llm import LLMClient

    def validate_alignment(data: Any) -> dict[str, Any]:
        if not isinstance(data, dict) or not isinstance(data.get("score"), (int, float)) or not isinstance(data.get("explanation"), str):
            raise ValueError("Alignment response must include a numeric score and explanation")
        data["score"] = max(0, min(100, int(data["score"])))
        data.setdefault("suggestion", "")
        return data

    client = LLMClient("script_review", json_retries=2, project_id=project_id)
    result = client.json(
        json.dumps({"scene_id": scene_id, "narration": narration, "image_prompt": image_prompt}, ensure_ascii=False),
        system=("You are an independent visual relevance auditor. Compare the scene narration with the image prompt. "
                "Judge whether the prompt would create an image that clearly represents the specific events, subjects, "
                "and meaning in the narration. Ignore generic style and camera details. Do not reward vague thematic "
                "similarity as a strong match. Return only JSON with score (integer 0-100), explanation (one concise "
                "sentence identifying concrete matches or gaps), and suggestion (a concise prompt correction, or empty "
                "when none is needed). A score of 100 means a direct, specific match, not a guarantee about the generated image."),
        temperature=0.1,
        max_tokens=500,
        validate=validate_alignment,
    )
    result["scene_id"] = scene_id
    return result



@app.post("/api/projects/{project_id}/generate_world_setting")
def generate_world_setting_endpoint(project_id: str):
    p = get_project(project_id)
    topic = p.data.topic
    res_data = p.read_json("research/research.json", {})
    notes_parts = []
    if res_data.get("main_question"):
        notes_parts.append(f"Main Question: {res_data.get('main_question')}")
    if res_data.get("interesting_facts"):
        notes_parts.append("Facts: " + " | ".join(res_data.get("interesting_facts", [])[:5]))
    if res_data.get("raw_notes"):
        notes_parts.append(res_data.get("raw_notes")[:2000])
    notes = "\n".join(notes_parts)

    from providers.llm import LLMClient
    prov = p.settings.get("stage_models", {}).get("research")
    client = LLMClient("world_setting_generation", provider_override=prov)

    sys_msg = (
        "You are an expert historical and documentary world setting specialist. "
        "Extract or infer the authoritative World Setting Spec for image and scene generation. "
        "CRITICAL: All fields ('temporal_era', 'environment_reality', 'key_settings', 'ensemble_specs', 'negative_anachronisms') "
        "MUST be written strictly in vivid ENGLISH visual descriptors for text-to-image models (SDXL/FLUX). "
        "Ensure rigorous factual accuracy: accurate era, authentic environmental damage/condition, "
        "exact indoor/outdoor architectural locations, demographic ensemble rules (exact numbers, gender, nationality), "
        "and explicit negative anachronisms. Output ONLY valid JSON matching the schema."
    )
    prompt = (
        f"Video Topic: {topic}\n\n"
        f"Context / Notes:\n{notes}\n\n"
        "Return JSON with exact keys:\n"
        '{\n'
        '  "temporal_era": "exact historical era / time period (e.g. 1945-1946 Post-WWII or Contemporary)",\n'
        '  "environment_reality": "physical condition and destruction state of the environment (e.g. Post-firebombing Tokyo, extensive rubble, charred wooden debris, no modern skyscrapers)",\n'
        '  "key_settings": "primary physical locations, architectures, and indoors vs outdoors (e.g. War Ministry auditorium in Ichigaya, wooden bench dais, dark wood paneling, indoor fluorescent/tungsten lighting)",\n'
        '  "ensemble_specs": "strict demographic breakdown, numbers, gender, attire, and national composition of key groups (e.g. 11 Allied judges, all male, international bench including 1 Indian (Radhabinod Pal), 1 Filipino, 1 Chinese judge, dressed in formal mid-20th-century robes and suits)",\n'
        '  "negative_anachronisms": ["forbidden elements such as modern buildings, female judges on the 1946 bench, pristine sunny modern skyscrapers, particle colliders"]\n'
        '}'
    )

    def _val(d):
        if not isinstance(d, dict):
            raise ValueError("Expected dict")
        d.setdefault("temporal_era", "Contemporary")
        d.setdefault("environment_reality", "Realistic authentic environment")
        d.setdefault("key_settings", "")
        d.setdefault("ensemble_specs", "")
        if not isinstance(d.get("negative_anachronisms"), list):
            d["negative_anachronisms"] = []
        return d

    try:
        ws = client.json(prompt, sys_msg, temperature=0.4, validate=_val)
    except Exception as e:
        log.warning("World setting generation failed (%s), returning defaults", e)
        ws = {
            "temporal_era": "Contemporary",
            "environment_reality": "Realistic authentic environment",
            "key_settings": "",
            "ensemble_specs": "",
            "negative_anachronisms": []
        }

    from agents.researcher import translate_world_setting_to_english
    ws = translate_world_setting_to_english(ws, client)

    res_data["world_setting"] = ws
    p.write_json("research/research.json", res_data)
    return {"status": "ok", "world_setting": ws}


@app.post("/api/projects/{project_id}/fact-check")
async def run_fact_check_endpoint(project_id: str):
    """Run an on-demand fact-check and double-check validity on the project."""
    p = get_project(project_id)
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")

    from core.fact_checker import verify_project_facts
    try:
        report = verify_project_facts(p)
        return {"status": "ok", "report": report}
    except Exception as e:
        log.exception("Fact check failed for project %s", project_id)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/projects/{project_id}/fact-check")
async def get_fact_check_endpoint(project_id: str):
    """Get the latest fact check report for the project."""
    p = get_project(project_id)
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")

    report_file = p.path("research", "fact_check_report.json")
    if not report_file.exists():
        res_file = p.path("research", "research.json")
        if res_file.exists():
            try:
                from core.fact_checker import verify_project_facts
                report = verify_project_facts(p, client=False)
                return {"status": "ok", "report": report}
            except Exception:
                pass
        return {"status": "not_found", "report": None}

    try:
        with open(report_file, "r", encoding="utf-8") as f:
            report = json.load(f)
        return {"status": "ok", "report": report}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to load fact check report: {e}")


@app.post("/api/projects/{project_id}/script/fact-check")
async def run_script_fact_check_endpoint(project_id: str, auto_patch: bool = False):
    """Run an on-demand fact check; require explicit opt-in before patching script text."""
    p = get_project(project_id)
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")

    from core.fact_checker import verify_script_facts
    try:
        report = verify_script_facts(p, auto_patch=auto_patch)
        return {"status": "ok", "report": report}
    except Exception as e:
        log.exception("Script fact check failed for project %s", project_id)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/projects/{project_id}/script/fact-check")
async def get_script_fact_check_endpoint(project_id: str):
    """Get the latest script fact check report for the project."""
    p = get_project(project_id)
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")

    report_file = p.path("script", "script_fact_check_report.json")
    if not report_file.exists():
        scr_file = p.path("script", "script.json")
        if scr_file.exists():
            try:
                from core.fact_checker import verify_script_facts
                report = verify_script_facts(p, client=False, auto_patch=False)
                return {"status": "ok", "report": report}
            except Exception:
                pass
        return {"status": "not_found", "report": None}

    try:
        with open(report_file, "r", encoding="utf-8") as f:
            report = json.load(f)
        return {"status": "ok", "report": report}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to load script fact check report: {e}")


# ---------------- Hook Module API Endpoints ----------------

class HookGenerateRequest(BaseModel):
    video_duration: Optional[float] = 300.0
    duration: Optional[float] = 12.0
    mode: Optional[str] = "select_core_conflict"
    avoid_repeated_narration: Optional[bool] = True
    claim_window_seconds: Optional[float] = 5.0
    ban_greetings: Optional[bool] = True
    ban_logo_animation: Optional[bool] = True
    ban_clickbait: Optional[bool] = True
    include_in_total_duration: Optional[bool] = True


class HookRetentionPayload(BaseModel):
    retention_30s: float
    notes: Optional[str] = ""


@app.get("/api/projects/{project_id}/hook")
def get_project_hook_endpoint(project_id: str):
    p = get_project(project_id)
    hook_file = p.path("hook", "hook.json")
    if hook_file.exists():
        try:
            with open(hook_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return p.data.outputs.get("hook") or {"status": "not_generated"}


@app.post("/api/projects/{project_id}/hook/generate")
def generate_project_hook_endpoint(project_id: str, req: Optional[HookGenerateRequest] = None):
    p = get_project(project_id)
    overrides = req.model_dump(exclude_unset=True) if req else {}
    try:
        hook_res = apply_hook_module_to_project(p, config_override=overrides)
        return {"status": "ok", "hook": hook_res.to_dict()}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/projects/{project_id}/hook/versions")
def get_hook_versions_endpoint(project_id: str):
    p = get_project(project_id)
    return get_hook_versions(p)


@app.post("/api/projects/{project_id}/hook/versions/switch/{target_version}")
def switch_hook_version_endpoint(project_id: str, target_version: int):
    p = get_project(project_id)
    res = switch_hook_version(p, target_version)
    if res.get("status") == "error":
        raise HTTPException(status_code=404, detail=res.get("message"))
    return res


@app.post("/api/projects/{project_id}/hook/versions/{target_version}/retention")
def update_hook_retention_endpoint(project_id: str, target_version: int, payload: HookRetentionPayload):
    p = get_project(project_id)
    try:
        res = update_hook_retention_rate(p, target_version, payload.retention_30s, payload.notes or "")
        if res.get("status") == "error":
            raise HTTPException(status_code=404, detail=res.get("message"))
        return res
    except ValueError as ve:
        raise HTTPException(status_code=422, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/projects/{project_id}/hook/compare")
def compare_hook_versions_endpoint(project_id: str):
    p = get_project(project_id)
    return compare_hook_versions(p)

@app.get("/api/projects/{project_id}/stages/{stage_name}/versions")
def get_versions_endpoint(project_id: str, stage_name: str):
    p = get_project(project_id)
    return get_stage_versions(p, stage_name)


@app.post("/api/projects/{project_id}/stages/{stage_name}/versions/switch/{target_version}")
def switch_version_endpoint(project_id: str, stage_name: str, target_version: int):
    p = get_project(project_id)
    return switch_stage_version(p, stage_name, target_version)


@app.post("/api/projects/{project_id}/scenes/{scene_id}/reject_media")
def reject_scene_media_endpoint(project_id: str, scene_id: int, payload: Optional[dict[str, Any]] = None):
    """Reject irrelevant or noisy media clip/image in a scene, blacklist it, and apply authentic fallback."""
    p = get_project(project_id)
    reason = (payload or {}).get("reason", "Content is not relevant to scene")
    from core.character_detector import reject_scene_media
    try:
        res = reject_scene_media(p, scene_id, reason=reason)
        return res
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/projects/{project_id}/conclusion")
def update_project_conclusion_endpoint(project_id: str, payload: dict[str, Any]):
    """Update author conclusion / what's my take for a project."""
    p = get_project(project_id)
    author_conclusion = str(payload.get("author_conclusion", "")).strip()
    include_author_take = bool(payload.get("include_author_take", True))
    conclusion_changed = (
        str(p.data.settings.get("author_conclusion", "")).strip() != author_conclusion
        or bool(p.data.settings.get("include_author_take", True)) != include_author_take
    )
    p.data.settings["author_conclusion"] = author_conclusion
    p.data.settings["include_author_take"] = include_author_take
    if conclusion_changed:
        p.invalidate("script")
    p.save()
    return {
        "status": "saved",
        "author_conclusion": author_conclusion,
        "include_author_take": include_author_take,
        "script_invalidated": conclusion_changed,
    }


@app.post("/api/projects/{project_id}/scenes/{scene_id}/image_take/switch/{target_take}")
def switch_image_take_endpoint(project_id: str, scene_id: int, target_take: int):
    p = get_project(project_id)
    return switch_scene_image_take(p, scene_id, target_take)


@app.post("/api/projects/{project_id}/scenes/{scene_id}/voice_take/switch/{target_take}")
def switch_voice_take_endpoint(project_id: str, scene_id: int, target_take: int):
    p = get_project(project_id)
    return switch_scene_voice_take(p, scene_id, target_take)


@app.delete("/api/projects/{project_id}/scenes/{scene_id}/image")
def delete_scene_image_endpoint(project_id: str, scene_id: int):
    p = get_project(project_id)
    return delete_scene_image_take(p, scene_id, target_take=None)


@app.delete("/api/projects/{project_id}/scenes/{scene_id}/image_take/{target_take}")
def delete_image_take_endpoint(project_id: str, scene_id: int, target_take: int):
    p = get_project(project_id)
    return delete_scene_image_take(p, scene_id, target_take=target_take)


@app.delete("/api/projects/{project_id}/scenes/{scene_id}/voice")
def delete_scene_voice_endpoint(project_id: str, scene_id: int):
    p = get_project(project_id)
    return delete_scene_voice_take(p, scene_id, target_take=None)


@app.delete("/api/projects/{project_id}/scenes/{scene_id}/voice_take/{target_take}")
def delete_voice_take_endpoint(project_id: str, scene_id: int, target_take: int):
    p = get_project(project_id)
    return delete_scene_voice_take(p, scene_id, target_take=target_take)


def join_lines_smart(lines: list[str]) -> str:
    """Join script lines cleanly, avoiding unnatural spaces between Chinese characters."""
    if not lines:
        return ""
    res = lines[0]
    for nxt in lines[1:]:
        if res and nxt and ('\u4e00' <= res[-1] <= '\u9fff' or '\u4e00' <= nxt[0] <= '\u9fff'):
            res += nxt
        else:
            res += " " + nxt
    return res.strip()


def parse_script_markdown_to_sections(md_text: str) -> tuple[str, list[dict], int]:
    """Parse Markdown script into (title, sections, word_count) respecting section headers."""
    from agents.script_writer import strip_narration_citation_markers
    from core.narration_text import normalize_spoken_narration, is_editorial_only_narration_change

    title = ""
    sections = []
    cur_name = "Hook"
    cur_lines = []
    for line in md_text.splitlines():
        line_s = line.strip()
        if line.startswith("# "):
            title = line[2:].strip()
        elif line.startswith("## "):
            if cur_lines:
                sections.append({"name": cur_name, "text": join_lines_smart(cur_lines)})
                cur_lines = []
            cur_name = line[3:].strip()
        elif not line_s.startswith("*Topic:*") and not line_s.startswith("*Words:*") and line_s:
            cur_lines.append(strip_narration_citation_markers(line_s).strip())
    if cur_lines:
        sections.append({"name": cur_name, "text": join_lines_smart(cur_lines)})
    if not sections and md_text.strip():
        sections = [{"name": "Narration", "text": strip_narration_citation_markers(md_text.strip())}]
    for section in sections:
        section["text"] = normalize_spoken_narration(section.get("text", ""))
    from agents.script_writer import words
    word_count = sum(words(s["text"]) for s in sections)
    return title, sections, word_count


@app.put("/api/projects/{project_id}/stage_data/{stage_name}")
def update_stage_data_endpoint(project_id: str, stage_name: str, payload: dict[str, Any]):
    p = get_project(project_id)
    p.sync_avatar_disabled_state()
    if stage_name == "research":
        if "research" in payload:
            p.write_json("research/research.json", payload["research"])
            p.invalidate("script")
        if "characters" in payload:
            p.write_json("research/characters.json", payload["characters"])
            rj = p.read_json("research/research.json", {})
            rj["key_characters"] = payload["characters"]
            p.write_json("research/research.json", rj)
    elif stage_name == "script":
        is_drama = bool(p.settings.get("project_mode") == "short_drama" or p.data.settings.get("project_mode") == "short_drama")
        if "script_json" in payload:
            from core.narration_text import normalize_script_narration
            script_json = normalize_script_narration(payload["script_json"])
            p.write_json("script/script.json", script_json)
        if "script_md" in payload:
            md_text = payload["script_md"]
            p.write_text("script/script.md", md_text)
            if is_drama:
                from core.drama_pipeline import parse_drama_script_markdown
                title, sections = parse_drama_script_markdown(md_text)
                from core.narration_text import normalize_script_narration
                normalize_script_narration({"sections": sections})
                word_count = sum(len(s.get("dialogue", "")) for s in sections)
            else:
                title, sections, word_count = parse_script_markdown_to_sections(md_text)
            if title:
                p.data.title = title
            existing_scr = p.read_json("script/script.json", {})
            existing_scr["title"] = title or existing_scr.get("title", p.data.title or p.data.topic)
            existing_scr["sections"] = sections
            existing_scr["word_count"] = word_count
            existing_scr.setdefault("target_words", existing_scr.get("word_count", word_count))
            p.write_json("script/script.json", existing_scr)
            if not is_drama:
                from agents.script_writer import script_markdown
                p.write_text("script/script.md", script_markdown(existing_scr))
            p.save()
        p.invalidate("scenes")
    elif stage_name in ("scenes", "prompts", "images", "animation"):
        if "scenes" in payload:
            existing_scenes_map = {s.scene_id: s for s in p.scenes}
            modified_text_scenes = []
            audio_text_scenes = []
            changed_prompt_scenes = set()
            incoming_scenes = []
            has_avatar_narr_change = False
            for raw_s in payload["scenes"]:
                sc = Scene(**raw_s)
                from core.narration_text import normalize_spoken_narration, is_editorial_only_narration_change
                sc.narration = normalize_spoken_narration(sc.narration)
                old_sc = existing_scenes_map.get(sc.scene_id)
                # Stage 3 storyboard saves edit narration and shot planning. If
                # an older presenter scene arrives with default image fields and
                # no animation payload, retain its presenter identity and clip.
                # Presenter configuration belongs to the Presenter stage; a
                # narration correction must not silently erase lip-sync media.
                if (
                    stage_name == "scenes"
                    and old_sc
                    and (getattr(old_sc, "is_presenter", False) or old_sc.visual_type in ("talking_head", "talking_actor"))
                    and not raw_s.get("is_presenter", False)
                    and raw_s.get("visual_type") in (None, "image", "generated_video")
                    and not (raw_s.get("animation") or {}).get("path")
                ):
                    sc.is_presenter = old_sc.is_presenter
                    sc.visual_type = old_sc.visual_type
                    sc.avatar_profile = old_sc.avatar_profile
                    sc.animation = old_sc.animation.model_copy(deep=True)
                editorial_only = bool(old_sc and is_editorial_only_narration_change(old_sc.narration, sc.narration))
                if old_sc is None or any(
                    getattr(old_sc, field) != getattr(sc, field)
                    for field in (("visual_description", "entities", "visual_type", "prompt", "visual_prompt", "negative_prompt") if editorial_only else ("narration", "visual_description", "entities", "visual_type", "prompt", "visual_prompt", "negative_prompt"))
                ):
                    changed_prompt_scenes.add(sc.scene_id)
                if old_sc and old_sc.narration.strip() != sc.narration.strip():
                    modified_text_scenes.append(sc.scene_id)
                    if not is_editorial_only_narration_change(old_sc.narration, sc.narration):
                        audio_text_scenes.append(sc.scene_id)
                        # Real narration change: invalidate old audio and presenter animation.
                        sc.audio.status = Status.PENDING
                        sc.audio.error = None
                        if sc.audio.meta is None:
                            sc.audio.meta = {}
                        sc.audio.meta["text_outdated"] = True
                        sc.audio.meta["previous_narration"] = old_sc.narration
                        if getattr(sc, "is_presenter", False) or sc.visual_type in ("talking_head", "talking_actor"):
                            sc.animation.status = Status.PENDING
                            if sc.animation.meta is None:
                                sc.animation.meta = {}
                            sc.animation.meta["audio_outdated"] = True
                            try:
                                p.path("animation", f"{sc.tag}.mp4").unlink(missing_ok=True)
                            except Exception:
                                pass
                            has_avatar_narr_change = True
                incoming_scenes.append(sc)
            p.set_scenes(incoming_scenes)
            if stage_name == "scenes":
                if changed_prompt_scenes:
                    for sc in incoming_scenes:
                        if sc.scene_id in changed_prompt_scenes:
                            if sc.is_manual_upload or (sc.image.meta or {}).get("is_manual_upload") or (sc.image.meta or {}).get("source") == "manual_upload":
                                continue
                            sc.image.status = Status.PENDING
                            sc.image.error = None
                            sc.image.meta = dict(sc.image.meta or {})
                            sc.image.meta["prompt_stale"] = True
                    p.invalidate("prompts")
                    p.save_scenes()
                if modified_text_scenes:
                    log.info("Scenes %s narration text modified; invalidating voice, subtitles, and render stages", modified_text_scenes)
                    if audio_text_scenes:
                        p.invalidate("voice")
                        p.set_stage("voice", Status.PENDING)
                    p.set_stage("subtitles", Status.PENDING)
                    p.set_stage("render", Status.PENDING)
                    if has_avatar_narr_change:
                        p.invalidate("presenter")
                        p.invalidate("animation")
                        p.set_stage("presenter", Status.PENDING)
                        p.set_stage("animation", Status.PENDING)
            elif stage_name == "prompts":
                for sc in incoming_scenes:
                    if sc.is_manual_upload or (sc.image.meta or {}).get("is_manual_upload") or (sc.image.meta or {}).get("source") == "manual_upload":
                        continue
                    sc.image.status = Status.PENDING
                    sc.image.error = None
                    sc.image.meta = dict(sc.image.meta or {})
                    sc.image.meta["image_outdated"] = True
                p.invalidate("images")
                p.save_scenes()
        if stage_name == "animation":
            if "remotion" in payload and isinstance(payload["remotion"], dict):
                p.data.settings.setdefault("remotion", {}).update(payload["remotion"])
                if "style" in payload["remotion"]:
                    p.data.settings["remotion_style"] = payload["remotion"]["style"]
                p.save()
            if "remotion_style" in payload:
                p.data.settings.setdefault("remotion", {})["style"] = payload["remotion_style"]
                p.data.settings["remotion_style"] = payload["remotion_style"]
                p.save()
            if "animation_model" in payload:
                p.data.settings.setdefault("stage_models", {})["animation"] = payload["animation_model"]
                p.save()
            p.invalidate("render")
    elif stage_name == "music":
        if "music_plan" in payload:
            p.write_json("music/music_plan.json", payload["music_plan"])
            p.set_stage("music", Status.COMPLETED)
        if "music_settings" in payload:
            m_up = payload["music_settings"]
            p.data.settings.setdefault("music", {}).update(m_up)
            p.save()
        if "vibe" in payload:
            p.data.settings.setdefault("music", {})["vibe"] = payload["vibe"]
            p.save()
        p.invalidate("render")
    elif stage_name == "voice":
        if "voice_profile" in payload:
            vp = str(payload["voice_profile"]).strip()
            p.data.settings["voice_profile"] = vp
            p.data.settings.setdefault("voice", {})["profile"] = vp
            for sc in p.scenes:
                sc.voice_profile = vp
                sc.audio.status = Status.PENDING
            p.save_scenes()
        if "tts_provider" in payload:
            p.data.settings.setdefault("stage_models", {})["voice"] = payload["tts_provider"]
            p.data.settings.setdefault("voice", {})["provider"] = payload["tts_provider"]
        p.set_stage("voice", Status.PENDING)
        p.set_stage("render", Status.PENDING)
        p.save()
    elif stage_name == "presenter":
        if "avatar_profile" in payload:
            p.data.settings["default_avatar"] = payload["avatar_profile"]
            p.data.settings["avatar_enabled"] = True
        cur_placement = payload.get("placement") or p.data.settings.get("presenter_placement", "none")
        if cur_placement != "none":
            target_av = payload.get("avatar_profile") or p.data.settings.get("default_avatar")
            if target_av:
                try:
                    from generators.avatar_generator import load_avatar
                    av_obj = load_avatar(target_av)
                    if av_obj and av_obj.get("voice_profile"):
                        p.data.settings["voice_profile"] = av_obj["voice_profile"]
                except Exception:
                    pass
        if "placement" in payload:
            from core.base_pipeline import apply_presenter_placement
            placement = payload["placement"]
            p.data.settings["presenter_placement"] = placement
            p.data.settings["auto_presenter"] = (placement != "none")
            p.data.settings["avatar_enabled"] = (placement != "none")
            updated = apply_presenter_placement(
                p.scenes,
                placement,
                payload.get("avatar_profile") or p.data.settings.get("default_avatar"),
                project_voice_profile=p.data.settings.get("voice_profile")
            )
            for sc in updated:
                if getattr(sc, "is_presenter", False) or sc.visual_type == "talking_head":
                    sc.animation.status = Status.PENDING
            p.set_scenes(updated)
        p.set_stage("animation", Status.PENDING)
        p.set_stage("render", Status.PENDING)
        p.save()
    elif stage_name == "subtitles":
        if "srt" in payload:
            p.write_text("subtitles/subtitles.srt", payload["srt"])
        if "motion_graphics_callouts" in payload:
            val = bool(payload["motion_graphics_callouts"])
            p.data.settings.setdefault("subtitles", {})["motion_graphics_callouts"] = val
            p.data.settings.setdefault("subtitles", {})["callouts_enabled"] = val
            p.data.settings["motion_callouts"] = val
        if "callout_style" in payload:
            p.data.settings.setdefault("subtitles", {})["callout_style"] = str(payload["callout_style"])
            p.data.settings["callout_style"] = str(payload["callout_style"])
        if "subtitle_style" in payload and str(payload["subtitle_style"]).strip():
            p.data.settings.setdefault("subtitles", {})["style"] = str(payload["subtitle_style"]).strip()
        if "subtitle_font" in payload and str(payload["subtitle_font"]).strip():
            p.data.settings.setdefault("subtitles", {})["font"] = str(payload["subtitle_font"]).strip()
        if "remotion_theme" in payload and str(payload["remotion_theme"]).strip():
            p.data.settings.setdefault("remotion", {})["theme"] = str(payload["remotion_theme"]).strip()
            p.data.settings["remotion_theme"] = str(payload["remotion_theme"]).strip()
        p.invalidate("render")
    p.clear_clips_cache()
    p.set_stage("render", Status.PENDING)
    if not p.is_avatar_enabled():
        p.data.outputs.pop("final", None)
    p.save()
    return {"status": "saved", "stage": stage_name}

# ---------------- Key Character Media & Review Endpoints ----------------
@app.get("/api/projects/{project_id}/characters")
def get_project_characters_endpoint(project_id: str, rescan: bool = False):
    """Retrieve key characters and their online authentic images/clips for Stage 1 review."""
    p = get_project(project_id)
    chars = []
    if not rescan and p.path("research/characters.json").exists():
        chars = p.read_json("research/characters.json", [])
    if not chars:
        from core.character_detector import scan_and_populate_project_characters
        chars = scan_and_populate_project_characters(p, force=rescan)
    return {"project_id": project_id, "characters": chars}


@app.put("/api/projects/{project_id}/characters")
def update_project_characters_endpoint(project_id: str, payload: dict[str, Any]):
    """Update user audit decisions (approval status, selected media, target scenes) for characters."""
    p = get_project(project_id)
    characters = payload.get("characters", [])
    p.write_json("research/characters.json", characters)
    rj = p.read_json("research/research.json", {})
    rj["key_characters"] = characters
    p.write_json("research/research.json", rj)
    p.save()
    return {"status": "success", "count": len(characters)}


@app.post("/api/projects/{project_id}/characters/search")
def search_character_online_media_endpoint(project_id: str, payload: dict[str, Any]):
    """Query fresh authentic media online for a character by query term and extra foreign queries."""
    query = payload.get("query", "").strip()
    if not query:
        raise HTTPException(status_code=400, detail="Query keyword is required")
    extra_queries = payload.get("extra_queries") or []
    from core.character_detector import fetch_online_media_for_character
    char_obj = {
        "name": query,
        "original_name": payload.get("original_name") or query,
        "search_keywords": [query] + [q for q in extra_queries if q != query]
    }
    media = fetch_online_media_for_character(char_obj, extra_queries=extra_queries)
    return {"query": query, "media": media}


@app.post("/api/projects/{project_id}/characters/apply")
def apply_characters_to_scenes_endpoint(project_id: str, payload: dict[str, Any]):
    """Apply approved character real images or video clips directly into project scenes."""
    p = get_project(project_id)
    characters = payload.get("characters")
    if not characters:
        characters = p.read_json("research/characters.json", [])
    from core.character_detector import apply_character_media_to_scenes
    res = apply_character_media_to_scenes(p, characters)
    return res


@app.post("/api/projects/{project_id}/characters/boost_ratio")
def boost_character_ratio_endpoint(project_id: str, payload: dict[str, Any]):
    """Bulk replace scene visuals with authentic ~10s YouTube clips and real photos for a character."""
    p = get_project(project_id)
    character_name = payload.get("character_name") or payload.get("name")
    if not character_name:
        raise HTTPException(status_code=400, detail="character_name is required")
    target_scene_ids = payload.get("target_scenes")
    clip_ratio = float(payload.get("clip_ratio", 0.7))
    extra_queries = payload.get("extra_queries", [])
    from core.character_detector import bulk_boost_character_media
    res = bulk_boost_character_media(
        p,
        character_name=character_name,
        target_scene_ids=target_scene_ids,
        clip_ratio=clip_ratio,
        extra_queries=extra_queries,
    )
    return res


@app.post("/api/projects/{project_id}/characters/enforce_real_ratio")
def enforce_character_real_ratio_endpoint(project_id: str, payload: dict[str, Any]):
    """Ensure at least ratio (default 90%) of scenes mentioning the main character use authentic real visuals."""
    p = get_project(project_id)
    ratio = max(0.0, min(1.0, float(payload.get("ratio", 0.9))))
    clip_ratio = float(payload.get("clip_ratio", 0.7))
    extra_queries = payload.get("extra_queries", [])
    from core.character_detector import enforce_main_character_real_image_ratio
    res = enforce_main_character_real_image_ratio(
        p,
        ratio=ratio,
        clip_ratio=clip_ratio,
        extra_queries=extra_queries,
    )
    return res



@app.get("/api/projects/{project_id}/export_script")
def export_project_script_endpoint(project_id: str, format: str = "md"):
    """Export Stage 2 script in Markdown (.md), clean proofreading text (.txt), or structured JSON (.json)."""
    p = get_project(project_id)
    fmt = format.lower().strip()
    script_data = p.read_json("script/script.json", {})
    script_md = p.read_text("script/script.md", "")
    title = p.data.title or script_data.get("title") or p.data.topic or project_id

    # If script_md is empty but script_json exists, format into markdown
    if not script_md and script_data.get("sections"):
        from agents.script_writer import script_markdown
        script_md = script_markdown(script_data)

    if fmt == "json":
        content = json.dumps(script_data, indent=2, ensure_ascii=False)
        media_type = "application/json; charset=utf-8"
        filename = f"{project_id}_script.json"
    elif fmt == "txt":
        # Reader-friendly clean text with section headings and word counts (ideal for Word/Docs proofreading)
        lines = [f"【腳本校對稿】{title}", "=" * 50, f"主題 (Topic): {p.data.topic}", f"字數統計: {script_data.get('word_count', len(script_md))} words/chars", ""]
        sections = script_data.get("sections", [])
        if not sections and script_md:
            _, sections, _ = parse_script_markdown_to_sections(script_md)
        for s in sections:
            lines.append(f"▶ [{s.get('name', 'Section')}]")
            lines.append(s.get("text", "").strip())
            lines.append("")
        content = "\n".join(lines).strip()
        media_type = "text/plain; charset=utf-8"
        filename = f"{project_id}_script.txt"
    else:  # md (default)
        content = script_md
        media_type = "text/markdown; charset=utf-8"
        filename = f"{project_id}_script.md"

    from urllib.parse import quote
    encoded_fn = quote(filename)
    headers = {
        "Content-Disposition": f"attachment; filename*=UTF-8''{encoded_fn}",
        "Access-Control-Expose-Headers": "Content-Disposition",
    }
    return Response(content=content.encode("utf-8"), media_type=media_type, headers=headers)


def format_stage3_script_content(p: Project, scenes: list[Scene], fmt: str = "txt") -> tuple[str, str, str]:
    """Format Stage 3 segmented scenes into readable review manuscript (.txt),
    rich Markdown (.md), tabular review sheet (.csv with UTF-8 BOM),
    clean spoken narration only (.txt), or structured JSON (.json).
    Returns (content, media_type, filename).
    """
    from datetime import datetime
    import csv
    import io

    project_id = p.id
    title = p.data.title or p.data.topic or project_id
    topic = p.data.topic or title
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Accurate word/character counting
    def count_units_local(text: str) -> int:
        if not text:
            return 0
        cjk = len(re.findall(r"[\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]", text))
        latin_words = len(re.findall(r"[a-zA-Z0-9'-]+", re.sub(r"[\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]", " ", text)))
        return cjk + latin_words

    total_scenes = len(scenes)
    total_duration = 0.0
    total_words = 0
    for sc in scenes:
        dur = getattr(sc, "audio_duration", None) or getattr(sc, "estimated_duration", 5.0) or 5.0
        try:
            total_duration += float(dur)
        except (ValueError, TypeError):
            total_duration += 5.0
        total_words += count_units_local(sc.narration or "")

    dur_min = int(total_duration // 60)
    dur_sec = int(round(total_duration % 60))
    total_dur_str = f"{dur_min} 分 {dur_sec} 秒 ({total_duration:.1f}s)" if dur_min > 0 else f"{total_duration:.1f} 秒"

    fmt = fmt.lower().strip()

    if fmt == "json":
        data = {
            "project_id": project_id,
            "title": title,
            "topic": topic,
            "exported_at": now_str,
            "stage": "stage_3_scenes",
            "total_scenes": total_scenes,
            "total_duration_seconds": round(total_duration, 2),
            "total_duration_display": total_dur_str,
            "total_word_count": total_words,
            "scenes": [
                {
                    "scene_id": sc.scene_id,
                    "section": sc.section or "",
                    "speaker": getattr(sc, "speaker", None) or getattr(sc, "character", None),
                    "narration": sc.narration or "",
                    "estimated_duration": getattr(sc, "audio_duration", None) or sc.estimated_duration,
                    "camera_motion": sc.camera_motion or "slow_zoom_in",
                    "visual_type": sc.visual_type or "image",
                    "visual_description": sc.visual_description or "",
                    "callout_text": sc.callout_text or None,
                    "phase_turn_text": sc.phase_turn_text or None,
                    "is_presenter": getattr(sc, "is_presenter", False),
                    "avatar_profile": getattr(sc, "avatar_profile", None)
                }
                for sc in scenes
            ]
        }
        content = json.dumps(data, indent=2, ensure_ascii=False)
        return content, "application/json; charset=utf-8", f"{project_id}_stage3_scenes.json"

    elif fmt in ("html", "print", "pdf"):
        import html as py_html
        esc = py_html.escape
        scene_cards = []
        current_section = None
        for sc in scenes:
            sec = sc.section or ""
            sec_header = ""
            if sec and sec != current_section:
                current_section = sec
                sec_header = f"""
                <div style="margin: 28px 0 14px 0; padding-bottom: 6px; border-bottom: 2px solid #0284c7;">
                    <h2 style="margin: 0; font-size: 17px; color: #38bdf8; font-weight: 800;">📑 章節：{esc(sec)}</h2>
                </div>
                """
            dur = getattr(sc, "audio_duration", None) or getattr(sc, "estimated_duration", 5.0) or 5.0
            speaker = getattr(sc, "speaker", None) or getattr(sc, "character", None) or ("真人主播" if getattr(sc, "is_presenter", False) else "")
            spk_badge = f'<span class="pill" style="border-color:#f59e0b; color:#fbbf24; background:rgba(245,158,11,0.15);">👤 {esc(speaker)}</span>' if speaker else ""
            callout_badge = f'<div style="margin-top:6px; font-size:12px; color:#38bdf8;"><b>✨ 重點字卡 (Callout):</b> {esc(sc.callout_text)}</div>' if sc.callout_text else ""
            phase_turn_badge = f'<div style="margin-top:4px; font-size:12px; color:#c084fc;"><b>🥁 黑幕轉場 (Phase Turn):</b> {esc(sc.phase_turn_text)}</div>' if sc.phase_turn_text else ""
            vdesc = f'<div style="margin-top:6px; font-size:12.5px; color:#94a3b8;"><b>🎨 畫面規劃:</b> {esc(sc.visual_description)}</div>' if sc.visual_description else ""

            card = f"""
            {sec_header}
            <div class="scene-card">
                <div class="scene-header">
                    <div style="display:flex; align-items:center; gap:8px;">
                        <span class="scene-badge">Scene #{sc.scene_id}</span>
                        {spk_badge}
                    </div>
                    <div class="meta-pills">
                        <span class="pill">⏱️ {float(dur):.1f}s</span>
                        <span class="pill">🎥 {esc(sc.camera_motion or 'slow_zoom_in')}</span>
                        <span class="pill">🎬 {esc(sc.visual_type or 'image')}</span>
                    </div>
                </div>
                <div class="narration-box">
                    {esc(sc.narration or '')}
                </div>
                {vdesc}
                {callout_badge}
                {phase_turn_badge}
                <div class="review-box">
                    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:6px;">
                        <span style="font-weight:700; color:#cbd5e1;">【審核意見 (Reviewer Feedback)】</span>
                        <span style="font-size:11px;">[ ] 照案通過 (Approved) &nbsp;&nbsp;&nbsp;&nbsp; [ ] 需修改 (Needs Revision)</span>
                    </div>
                    <div style="border-bottom:1px solid #334155; height:24px; margin-bottom:4px;"></div>
                </div>
            </div>
            """
            scene_cards.append(card)

        cards_html = "\n".join(scene_cards)
        full_html = f"""<!DOCTYPE html>
<html lang="zh-TW">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>【Stage 3 分鏡腳本審閱稿】{esc(title)}</title>
<style>
  :root {{
    --bg-page: #070d18;
    --bg-card: #0d1726;
    --border-color: #1e293b;
    --text-primary: #f1f5f9;
    --text-muted: #94a3b8;
    --accent: #38bdf8;
    --accent-bg: rgba(56, 189, 248, 0.12);
  }}
  @media print {{
    :root {{
      --bg-page: #ffffff;
      --bg-card: #ffffff;
      --border-color: #cbd5e1;
      --text-primary: #0f172a;
      --text-muted: #475569;
      --accent: #0284c7;
      --accent-bg: #f0f9ff;
    }}
    body {{ background: #fff !important; color: #000 !important; font-size: 11pt !important; }}
    .no-print {{ display: none !important; }}
    .scene-card {{ page-break-inside: avoid; border: 1px solid #94a3b8 !important; margin-bottom: 14px !important; box-shadow: none !important; background: #fff !important; }}
    .narration-box {{ background: #f8fafc !important; color: #000 !important; border-left: 3px solid #0284c7 !important; }}
    .container {{ max-width: 100% !important; padding: 0 !important; }}
  }}
  body {{
    margin: 0; padding: 0; background: var(--bg-page); color: var(--text-primary);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "PingFang TC", "Microsoft JhengHei", sans-serif;
    line-height: 1.6;
  }}
  .control-bar {{
    position: sticky; top: 0; z-index: 100;
    background: rgba(13, 23, 38, 0.95); backdrop-filter: blur(8px);
    border-bottom: 1px solid #1e3a5f;
    padding: 12px 24px; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px;
  }}
  .container {{ max-width: 920px; margin: 0 auto; padding: 24px 20px; }}
  .doc-header {{
    background: var(--bg-card); border: 1px solid var(--border-color); border-radius: 10px;
    padding: 22px 24px; margin-bottom: 24px; box-shadow: 0 4px 16px rgba(0,0,0,0.4);
  }}
  .scene-card {{
    background: var(--bg-card); border: 1px solid var(--border-color); border-radius: 8px;
    padding: 16px 20px; margin-bottom: 16px;
  }}
  .scene-header {{
    display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px;
    border-bottom: 1px solid var(--border-color); padding-bottom: 8px; flex-wrap: wrap; gap: 8px;
  }}
  .scene-badge {{ font-size: 14.5px; font-weight: 800; color: var(--accent); }}
  .meta-pills {{ display: flex; gap: 6px; align-items: center; flex-wrap: wrap; }}
  .pill {{ font-size: 11px; padding: 2px 8px; border-radius: 12px; border: 1px solid var(--border-color); background: var(--accent-bg); color: var(--accent); font-weight: 600; }}
  .narration-box {{
    background: rgba(4, 7, 14, 0.6); border-left: 4px solid var(--accent);
    padding: 12px 16px; margin: 10px 0; border-radius: 0 6px 6px 0; font-size: 14.5px; font-weight: 500; line-height: 1.6;
  }}
  .review-box {{
    margin-top: 12px; padding-top: 10px; border-top: 1px dashed var(--border-color);
    font-size: 12px; color: var(--text-muted);
  }}
  .btn {{
    cursor: pointer; padding: 7px 14px; font-size: 12px; font-weight: 700; border-radius: 6px;
    border: 1px solid #38bdf8; background: #0284c7; color: #fff; text-decoration: none; display: inline-flex; align-items: center; gap: 6px;
  }}
  .btn-sec {{
    background: rgba(30, 41, 59, 0.7); border: 1px solid #334155; color: var(--text-primary);
  }}
  .btn-sec:hover {{ background: #1e293b; }}
</style>
</head>
<body>
<div class="control-bar no-print">
  <div style="display:flex; align-items:center; gap:10px;">
    <span style="font-weight:800; color:#38bdf8; font-size:14px;">🎬 Stage 3 分鏡腳本審閱包</span>
    <span style="font-size:11px; color:#94a3b8;">共 {total_scenes} 幕 · 預估時長: {esc(total_dur_str)}</span>
  </div>
  <div style="display:flex; gap:8px; align-items:center; flex-wrap:wrap;">
    <button class="btn" onclick="window.print()">🖨️ 列印 / 另存為 PDF</button>
    <a class="btn btn-sec" href="/api/projects/{esc(project_id)}/export_stage3_script?format=txt">📥 下載 .txt</a>
    <a class="btn btn-sec" href="/api/projects/{esc(project_id)}/export_stage3_script?format=csv">📊 下載 .csv</a>
    <a class="btn btn-sec" href="/api/projects/{esc(project_id)}/export_stage3_script?format=md">📝 下載 .md</a>
    <button class="btn btn-sec" onclick="window.close()">✕ 關閉</button>
  </div>
</div>

<div class="container">
  <div class="doc-header">
    <div style="font-size:11px; font-weight:700; color:#38bdf8; text-transform:uppercase; letter-spacing:0.05em; margin-bottom:4px;">
      STAGE 3 STORYBOARD & SCENES SCRIPT FOR REVIEW
    </div>
    <h1 style="margin:0 0 10px 0; font-size:22px; color:#fff; font-weight:800;">{esc(title)}</h1>
    <div style="display:flex; gap:16px; flex-wrap:wrap; font-size:12.5px; color:#94a3b8; border-top:1px solid #1e293b; padding-top:12px; margin-top:12px;">
      <div><b>專案 ID:</b> <code style="color:#7dd3fc;">{esc(project_id)}</code></div>
      <div><b>主題 (Topic):</b> {esc(topic)}</div>
      <div><b>分鏡總數:</b> <b style="color:#38bdf8;">{total_scenes}</b> 幕</div>
      <div><b>預估總時長:</b> <b style="color:#34d399;">~{esc(total_dur_str)}</b></div>
      <div><b>總字數:</b> ~{total_words} 字/詞</div>
      <div><b>導出時間:</b> {esc(now_str)}</div>
    </div>
    <div style="margin-top:12px; font-size:12px; color:#64748b; background:rgba(2,132,199,0.08); border-left:3px solid #0284c7; padding:8px 12px; border-radius:0 4px 4px 0;">
      💡 <b>說明</b>：本審閱稿匯出自 Stage 3（分鏡與台詞切分），已完成逐幕時長預估與畫面規劃。審閱者可直接在各幕下方填寫修改意見或勾選審批狀態。
    </div>
  </div>

  {cards_html}

  <div style="text-align:center; padding:30px 0; color:#64748b; font-size:12px; border-top:1px solid #1e293b; margin-top:30px;">
    【審閱完畢】共 {total_scenes} 幕 · 預估時長: ~{esc(total_dur_str)} · 專案 ID: {esc(project_id)}
  </div>
</div>
</body>
</html>"""
        return full_html, "text/html; charset=utf-8", f"{project_id}_stage3_review_packet.html"

    elif fmt == "csv":
        output = io.StringIO()
        # UTF-8 BOM so Excel opens with proper Chinese characters
        output.write("\ufeff")
        writer = csv.writer(output)
        writer.writerow([
            "分鏡編號 (Scene #)",
            "章節 (Section)",
            "講者/角色 (Speaker)",
            "旁白台詞 (Narration Text)",
            "預估時長(秒) (Duration)",
            "運鏡動態 (Camera Motion)",
            "畫面類型 (Visual Type)",
            "畫面設定 (Visual Description)",
            "動態字卡 (Callout Text)",
            "黑幕轉場 (Phase Turn)",
            "審核反饋 / 修改建議 (Review Feedback)"
        ])
        for sc in scenes:
            dur = getattr(sc, "audio_duration", None) or getattr(sc, "estimated_duration", 5.0) or 5.0
            speaker = getattr(sc, "speaker", None) or getattr(sc, "character", None) or ("真人主播" if getattr(sc, "is_presenter", False) else "")
            writer.writerow([
                f"Scene #{sc.scene_id}",
                sc.section or "",
                speaker,
                sc.narration or "",
                f"{float(dur):.1f}",
                sc.camera_motion or "",
                sc.visual_type or "",
                sc.visual_description or "",
                sc.callout_text or "",
                sc.phase_turn_text or "",
                ""  # Blank for reviewer feedback
            ])
        return output.getvalue(), "text/csv; charset=utf-8", f"{project_id}_stage3_script_review.csv"

    elif fmt in ("narration", "clean", "spoken"):
        lines = [
            f"【Stage 3 旁白純台詞朗讀稿】{title}",
            "=" * 70,
            f"主題 (Topic): {topic}",
            f"分鏡總數: {total_scenes} 幕 | 預估總時長: ~{total_dur_str} | 總字數: ~{total_words} 字/詞",
            f"導出時間: {now_str}",
            "=" * 70,
            ""
        ]
        current_section = None
        for sc in scenes:
            sec = sc.section or ""
            if sec and sec != current_section:
                current_section = sec
                lines.append(f"【{sec}】")
            dur = getattr(sc, "audio_duration", None) or getattr(sc, "estimated_duration", 5.0) or 5.0
            speaker = getattr(sc, "speaker", None) or getattr(sc, "character", None)
            spk_str = f"[{speaker}] " if speaker else ""
            lines.append(f"[Scene #{sc.scene_id}] ({float(dur):.1f}s) {spk_str}{sc.narration or ''}")
            lines.append("")
        content = "\n".join(lines).strip()
        return content, "text/plain; charset=utf-8", f"{project_id}_stage3_narration_only.txt"

    elif fmt == "md":
        lines = [
            f"# 🎬【Stage 3 分鏡腳本審閱稿】{title}",
            "",
            f"> **專案 ID**: `{project_id}`  ",
            f"> **主題 (Topic)**: {topic}  ",
            f"> **分鏡總數**: {total_scenes} 幕  ",
            f"> **預估總時長**: ~{total_dur_str}  ",
            f"> **總字數**: ~{total_words} 字/詞  ",
            f"> **導出時間**: {now_str}  ",
            "",
            "> 💡 **說明**：本審閱稿匯出自 Stage 3（分鏡與台詞切分），為配音 (Stage 6) 與字幕 (Stage 9) 製作依據。歡迎直接於各幕填寫修改意見。",
            "",
            "---",
            ""
        ]
        current_section = None
        for sc in scenes:
            sec = sc.section or ""
            if sec and sec != current_section:
                current_section = sec
                lines.append(f"## 📑 章節：{sec}")
                lines.append("")
            dur = getattr(sc, "audio_duration", None) or getattr(sc, "estimated_duration", 5.0) or 5.0
            speaker = getattr(sc, "speaker", None) or getattr(sc, "character", None)
            lines.append(f"### 📍 Scene #{sc.scene_id} ({float(dur):.1f}s)")
            if sec:
                lines.append(f"- **章節 (Section)**: {sec}")
            if speaker:
                lines.append(f"- **講者/角色 (Speaker)**: **{speaker}**")
            lines.append(f"- **畫面類型**: `{sc.visual_type or 'image'}` | **運鏡動態**: `{sc.camera_motion or 'slow_zoom_in'}`")
            lines.append(f"- **旁白台詞 (Narration)**:")
            lines.append(f"  > {sc.narration or ''}")
            if sc.visual_description:
                lines.append(f"- **畫面設定 (Visual Description)**: {sc.visual_description}")
            if sc.callout_text:
                lines.append(f"- **動態字卡 (Callout)**: `{sc.callout_text}`")
            if sc.phase_turn_text:
                lines.append(f"- **黑幕轉場 (Phase Turn)**: `{sc.phase_turn_text}`")
            lines.append(f"- **審核回饋 / 修改建議 (Review Feedback)**: ")
            lines.append("")
            lines.append("---")
            lines.append("")
        content = "\n".join(lines).strip()
        return content, "text/markdown; charset=utf-8", f"{project_id}_stage3_script.md"

    else:  # txt (default) - Review Manuscript
        lines = [
            f"【Stage 3 分鏡腳本審閱稿】{title}",
            "=" * 80,
            f"專案 ID: {project_id}",
            f"主題 (Topic): {topic}",
            f"分鏡總數: {total_scenes} 幕 | 預估總時長: ~{total_dur_str} | 總字數: ~{total_words} 字/詞",
            f"導出時間: {now_str}",
            "=" * 80,
            "說明：本審閱稿匯出自 Stage 3（分鏡與台詞切分），已完成逐幕時長預估與畫面規劃。",
            "請審閱者直接於各幕下方【審核意見】填註勘誤、語句修飾或畫面調整建議。",
            "=" * 80,
            ""
        ]
        current_section = None
        for sc in scenes:
            sec = sc.section or ""
            if sec and sec != current_section:
                current_section = sec
                lines.append(f"【章節：{sec}】")
                lines.append("-" * 80)
            dur = getattr(sc, "audio_duration", None) or getattr(sc, "estimated_duration", 5.0) or 5.0
            speaker = getattr(sc, "speaker", None) or getattr(sc, "character", None)
            spk_str = f" | 講者: {speaker}" if speaker else ""
            lines.append(f"[Scene #{sc.scene_id}] ⏱️ {float(dur):.1f}s | 🎥 運鏡: {sc.camera_motion or 'slow_zoom_in'}{spk_str}")
            if sec and sec == current_section:
                lines.append(f"所屬章節: {sec}")
            lines.append("-" * 40)
            lines.append("【旁白台詞 (Narration)】:")
            lines.append(sc.narration or "")
            lines.append("")
            if sc.visual_description:
                lines.append("【畫面規劃 (Visual Description)】:")
                lines.append(sc.visual_description)
                lines.append("")
            if sc.callout_text:
                lines.append(f"【動態重點字卡 (Callout)】: {sc.callout_text}")
                lines.append("")
            if sc.phase_turn_text:
                lines.append(f"【黑幕轉場字卡 (Phase Turn)】: {sc.phase_turn_text}")
                lines.append("")
            lines.append("【審核意見 / 修改建議 (Review Feedback)】:")
            lines.append("________________________________________________________________________________")
            lines.append("")
            lines.append("-" * 80)
            lines.append("")
        lines.append("=" * 80)
        lines.append(f"【審閱完畢 (End of Script)】共 {total_scenes} 幕 · 預估總時長: ~{total_dur_str}")
        lines.append("=" * 80)
        content = "\n".join(lines).strip()
        return content, "text/plain; charset=utf-8", f"{project_id}_stage3_script_review.txt"


@app.get("/api/projects/{project_id}/export_stage3_script")
@app.get("/api/projects/{project_id}/export_scenes_script")
def export_stage3_script_endpoint(project_id: str, format: str = "txt", inline: bool = False):
    """Export Stage 3 segmented scenes script in txt, md, csv, narration, html, print, or json."""
    p = get_project(project_id)
    scenes = p.scenes
    if not scenes:
        raw_scenes = p.read_json("scenes/scenes.json", [])
        if raw_scenes:
            scenes = [Scene(**s) for s in raw_scenes]
    if not scenes:
        raise HTTPException(
            status_code=400,
            detail="此專案尚未生成 Stage 3 分鏡與台詞切分 (No Stage 3 scenes found). 請先執行 Stage 3。"
        )
    content, media_type, filename = format_stage3_script_content(p, scenes, fmt=format)
    from urllib.parse import quote
    encoded_fn = quote(filename)
    is_inline = inline or (format.lower() in ("html", "print") and not format.lower().endswith("download"))
    disposition = "inline" if is_inline else "attachment"
    headers = {
        "Content-Disposition": f"{disposition}; filename*=UTF-8''{encoded_fn}",
        "Access-Control-Expose-Headers": "Content-Disposition",
    }
    return Response(content=content.encode("utf-8"), media_type=media_type, headers=headers)


@app.get("/api/projects/{project_id}/stage3_script_preview")
def get_stage3_script_preview_endpoint(project_id: str, format: str = "txt"):
    """Return Stage 3 script text directly as JSON for UI preview and clipboard copying."""
    p = get_project(project_id)
    scenes = p.scenes
    if not scenes:
        raw_scenes = p.read_json("scenes/scenes.json", [])
        if raw_scenes:
            scenes = [Scene(**s) for s in raw_scenes]
    if not scenes:
        raise HTTPException(
            status_code=400,
            detail="此專案尚未生成 Stage 3 分鏡與台詞切分 (No Stage 3 scenes found)."
        )
    content, _, filename = format_stage3_script_content(p, scenes, fmt=format)
    total_duration = sum([float(getattr(s, "audio_duration", None) or getattr(s, "estimated_duration", 5.0) or 5.0) for s in scenes])
    dur_min = int(total_duration // 60)
    dur_sec = int(round(total_duration % 60))
    total_dur_str = f"{dur_min} 分 {dur_sec} 秒 ({total_duration:.1f}s)" if dur_min > 0 else f"{total_duration:.1f} 秒"
    return {
        "status": "ok",
        "project_id": project_id,
        "title": p.data.title or p.data.topic or project_id,
        "format": format,
        "filename": filename,
        "content": content,
        "total_scenes": len(scenes),
        "total_duration_display": total_dur_str
    }


@app.post("/api/projects/{project_id}/stage3/diff_script")
async def diff_stage3_script_endpoint(
    project_id: str,
    request: Request
):
    """Compare an edited Stage 3 script against current project scenes using coded line-by-line diff.
    Zero LLM tokens consumed.
    """
    p = get_project(project_id)
    cur_scenes = p.scenes
    if not cur_scenes:
        raw_scenes = p.read_json("scenes/scenes.json", [])
        if raw_scenes:
            cur_scenes = [Scene(**s) for s in raw_scenes]
    if not cur_scenes:
        raise HTTPException(
            status_code=400,
            detail="此專案尚未生成 Stage 3 分鏡與台詞切分 (No Stage 3 scenes found)."
        )

    from core.stage3_importer import parse_stage3_script, compare_stage3_scenes

    content_type = request.headers.get("content-type", "")
    raw_text = ""
    filename = ""
    if "application/json" in content_type:
        body = await request.json()
        raw_text = body.get("content", "")
        filename = body.get("filename", "")
    else:
        form = await request.form()
        if "file" in form and form["file"]:
            f = form["file"]
            filename = getattr(f, "filename", "")
            bytes_data = await f.read()
            try:
                raw_text = bytes_data.decode("utf-8")
            except UnicodeDecodeError:
                raw_text = bytes_data.decode("utf-8-sig", errors="replace")
        elif "content" in form:
            raw_text = str(form["content"])
        if "filename" in form and not filename:
            filename = str(form["filename"])

    if not raw_text.strip():
        raise HTTPException(status_code=400, detail="未提供欲比對之腳本內容 (No script content provided)")

    imported_scenes = parse_stage3_script(raw_text, filename=filename)
    if not imported_scenes:
        raise HTTPException(status_code=400, detail="無法解析腳本內容，請確認格式是否為 .txt, .csv, .md, .json 或編號台詞。")

    cur_dict = [s.model_dump(mode="json") for s in cur_scenes]
    diff_result = compare_stage3_scenes(cur_dict, imported_scenes)
    diff_result["status"] = "ok"
    diff_result["filename"] = filename
    diff_result["imported_scenes"] = imported_scenes
    return diff_result


@app.post("/api/projects/{project_id}/stage3/import_script")
async def import_stage3_script_endpoint(
    project_id: str,
    request: Request
):
    """Import edited Stage 3 script, auto-detect differences with coded line diff,
    mark differences, and apply to project scenes.
    """
    p = get_project(project_id)
    cur_scenes = p.scenes
    if not cur_scenes:
        raw_scenes = p.read_json("scenes/scenes.json", [])
        if raw_scenes:
            cur_scenes = [Scene(**s) for s in raw_scenes]
    if not cur_scenes:
        raise HTTPException(
            status_code=400,
            detail="此專案尚未生成 Stage 3 分鏡與台詞切分 (No Stage 3 scenes found)."
        )

    from core.stage3_importer import parse_stage3_script, compare_stage3_scenes, apply_stage3_import

    content_type = request.headers.get("content-type", "")
    raw_text = ""
    filename = ""
    scenes_payload = None

    if "application/json" in content_type:
        body = await request.json()
        raw_text = body.get("content", "")
        filename = body.get("filename", "")
        scenes_payload = body.get("scenes")
    else:
        form = await request.form()
        if "file" in form and form["file"]:
            f = form["file"]
            filename = getattr(f, "filename", "")
            bytes_data = await f.read()
            try:
                raw_text = bytes_data.decode("utf-8")
            except UnicodeDecodeError:
                raw_text = bytes_data.decode("utf-8-sig", errors="replace")
        elif "content" in form:
            raw_text = str(form["content"])
        if "filename" in form and not filename:
            filename = str(form["filename"])

    if scenes_payload and isinstance(scenes_payload, list):
        imported_scenes = scenes_payload
    elif raw_text.strip():
        imported_scenes = parse_stage3_script(raw_text, filename=filename)
    else:
        raise HTTPException(status_code=400, detail="未提供欲匯入之腳本內容 (No script content provided)")

    if not imported_scenes:
        raise HTTPException(status_code=400, detail="無法解析腳本內容，請確認格式是否為 .txt, .csv, .md, .json 或編號台詞。")

    res = apply_stage3_import(p, imported_scenes)
    return res


@app.post("/api/projects/{project_id}/stage3/clear_diff_markers")
def clear_stage3_diff_markers_endpoint(project_id: str):
    """Clear all diff markers from Stage 3 scenes."""
    p = get_project(project_id)
    from core.stage3_importer import clear_stage3_diff_markers
    cleared = clear_stage3_diff_markers(p)
    return {"status": "ok", "cleared_count": cleared}


@app.post("/api/projects/{project_id}/import_script")
async def import_project_script_endpoint(
    project_id: str,
    file: Optional[UploadFile] = File(None),
    content: Optional[str] = Form(None),
    format: Optional[str] = Form("md")
):
    """Import an edited/proofread script (.md, .txt, .json, or raw text) into Stage 2."""
    p = get_project(project_id)

    raw_text = ""
    filename = ""
    if file:
        filename = file.filename or ""
        bytes_data = await file.read()
        try:
            raw_text = bytes_data.decode("utf-8")
        except UnicodeDecodeError:
            raw_text = bytes_data.decode("utf-8-sig", errors="replace")
    elif content is not None:
        raw_text = content

    if not raw_text.strip():
        raise HTTPException(status_code=400, detail="No script content provided")

    detected_format = "json" if (filename.endswith(".json") or (raw_text.strip().startswith("{") and raw_text.strip().endswith("}"))) else "md"
    if format:
        detected_format = format.lower()

    if detected_format == "json":
        try:
            parsed_json = json.loads(raw_text)
            if "sections" in parsed_json:
                md_text = ""
                title = parsed_json.get("title", p.data.title or p.data.topic)
                sections = parsed_json["sections"]
            elif "script_md" in parsed_json:
                md_text = parsed_json["script_md"]
                title, sections, _ = parse_script_markdown_to_sections(md_text)
            else:
                title, sections, _ = parse_script_markdown_to_sections(raw_text)
                md_text = raw_text
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Invalid JSON script: {e}")
    else:
        md_text = raw_text
        title, sections, _ = parse_script_markdown_to_sections(md_text)

    from core.narration_text import normalize_script_narration
    imported_script = normalize_script_narration({"sections": sections})
    sections = imported_script["sections"]
    from agents.script_writer import words
    word_count = sum(words(s.get("text", "")) for s in sections)

    if title:
        p.data.title = title
    script_obj = {
        "title": title or p.data.title or p.data.topic,
        "topic": p.data.topic,
        "language": p.settings.get("video", {}).get("language", "Traditional Chinese"),
        "word_count": word_count,
        "target_words": word_count,
        "sections": sections,
    }
    from agents.script_writer import script_markdown
    md_text = script_markdown(script_obj)
    p.write_text("script/script.md", md_text)
    p.write_json("script/script.json", script_obj)
    p.invalidate("scenes")
    p.save()

    return {
        "status": "ok",
        "title": p.data.title,
        "sections_count": len(sections),
        "word_count": word_count,
        "script_md": md_text,
    }


@app.post("/api/projects/{project_id}/regenerate_from_script")
def regenerate_from_script_endpoint(
    project_id: str,
    background_tasks: BackgroundTasks,
    payload: Optional[dict[str, Any]] = None
):
    """Save the proofread/edited script and automatically re-run the pipeline from Stage 3 (Scenes -> Video)."""
    p = get_project(project_id)

    def prepare(project: Project):
        if payload and "script_md" in payload:
            md_text = payload["script_md"]
            title, sections, word_count = parse_script_markdown_to_sections(md_text)
            if title:
                project.data.title = title
            existing_scr = project.read_json("script/script.json", {})
            existing_scr["title"] = title or existing_scr.get(
                "title", project.data.title or project.data.topic
            )
            existing_scr["sections"] = sections
            existing_scr["word_count"] = word_count
            existing_scr.setdefault("target_words", existing_scr.get("word_count", word_count))
            project.write_json("script/script.json", existing_scr)
            from agents.script_writer import script_markdown
            project.write_text("script/script.md", script_markdown(existing_scr))
        project.invalidate("scenes")
        project.data.activity = "Stage 3/9: Re-segmenting storyboard scenes from proofread script..."

    if not queue_pipeline_run(p, background_tasks, prepare=prepare):
        return {"status": "already_running"}

    return {"status": "started", "from_stage": "scenes"}


def replace_in_obj(obj: Any, pattern: re.Pattern, repl: str) -> tuple[Any, int]:
    """Recursively search and replace strings in nested dict/list/string structures."""
    count = 0
    if isinstance(obj, str):
        new_val, c = pattern.subn(repl, obj)
        return new_val, c
    elif isinstance(obj, dict):
        new_dict = {}
        for k, v in obj.items():
            new_k, c_k = pattern.subn(repl, k) if isinstance(k, str) else (k, 0)
            new_v, c_v = replace_in_obj(v, pattern, repl)
            new_dict[new_k] = new_v
            count += c_k + c_v
        return new_dict, count
    elif isinstance(obj, list):
        new_list = []
        for item in obj:
            new_item, c = replace_in_obj(item, pattern, repl)
            new_list.append(new_item)
            count += c
        return new_list, count
    else:
        return obj, 0


def perform_project_text_replace(
    p: Project,
    find_str: str,
    replace_str: str,
    match_case: bool = False,
    stages: Optional[list[str]] = None,
    auto_invalidate_voice: bool = True,
    dry_run: bool = False,
) -> dict[str, Any]:
    if not find_str:
        return {
            "status": "error",
            "message": "Search keyword cannot be empty.",
            "total_occurrences": 0,
            "stages_affected": {},
            "affected_scene_ids": [],
            "voice_invalidated": False,
        }

    flags = 0 if match_case else re.IGNORECASE
    pattern = re.compile(re.escape(find_str), flags)
    stages_to_check = set(stages) if stages else {"research", "script", "scenes", "prompts", "subtitles", "project"}

    counts_by_stage: dict[str, int] = {
        "research": 0,
        "script": 0,
        "scenes": 0,
        "prompts": 0,
        "subtitles": 0,
        "project": 0,
    }
    affected_scene_ids: list[int] = []

    # 1. Stage 1: Research
    if "research" in stages_to_check:
        res_json_path = p.path("research", "research.json")
        if res_json_path.exists():
            res_obj = p.read_json("research/research.json", {})
            new_res_obj, c = replace_in_obj(res_obj, pattern, replace_str)
            counts_by_stage["research"] = c
            if c > 0 and not dry_run:
                p.write_json("research/research.json", new_res_obj)

    # 2. Stage 2: Script
    if "script" in stages_to_check:
        script_md_path = p.path("script", "script.md")
        if script_md_path.exists():
            old_md = p.read_text("script/script.md", "")
            new_md, c_md = pattern.subn(replace_str, old_md)
            counts_by_stage["script"] += c_md
            if c_md > 0 and not dry_run:
                p.write_text("script/script.md", new_md)

        script_json_path = p.path("script", "script.json")
        if script_json_path.exists():
            old_json = p.read_json("script/script.json", {})
            new_json, c_json = replace_in_obj(old_json, pattern, replace_str)
            counts_by_stage["script"] += c_json
            if c_json > 0 and not dry_run:
                if "sections" in new_json and isinstance(new_json["sections"], list):
                    new_json["word_count"] = sum(len(s.get("text", "").split()) for s in new_json["sections"] if isinstance(s, dict))
                p.write_json("script/script.json", new_json)

    # 3. Stage 3: Scenes
    if "scenes" in stages_to_check:
        scenes_changed = False
        for sc in p.scenes:
            sc_changed = False
            # Check narration
            if sc.narration:
                new_nar, c_nar = pattern.subn(replace_str, sc.narration)
                if c_nar > 0:
                    counts_by_stage["scenes"] += c_nar
                    sc_changed = True
                    if not dry_run:
                        old_narration = sc.narration
                        sc.narration = new_nar
                        sc.audio.status = Status.PENDING
                        sc.audio.error = None
                        if sc.audio.meta is None:
                            sc.audio.meta = {}
                        sc.audio.meta["text_outdated"] = True
                        sc.audio.meta["previous_narration"] = old_narration
                    if sc.scene_id not in affected_scene_ids:
                        affected_scene_ids.append(sc.scene_id)

            # Check phase_turn_text
            if getattr(sc, "phase_turn_text", None):
                new_pt, c_pt = pattern.subn(replace_str, sc.phase_turn_text)
                if c_pt > 0:
                    counts_by_stage["scenes"] += c_pt
                    sc_changed = True
                    if not dry_run:
                        sc.phase_turn_text = new_pt

            # Check callout_text
            if getattr(sc, "callout_text", None):
                new_co, c_co = pattern.subn(replace_str, sc.callout_text)
                if c_co > 0:
                    counts_by_stage["scenes"] += c_co
                    sc_changed = True
                    if not dry_run:
                        sc.callout_text = new_co

            # Check visual_description
            if getattr(sc, "visual_description", None):
                new_vd, c_vd = pattern.subn(replace_str, sc.visual_description)
                if c_vd > 0:
                    counts_by_stage["scenes"] += c_vd
                    sc_changed = True
                    if not dry_run:
                        sc.visual_description = new_vd

            # Check prompt
            if getattr(sc, "prompt", None):
                new_pr, c_pr = pattern.subn(replace_str, sc.prompt)
                if c_pr > 0:
                    counts_by_stage["scenes"] += c_pr
                    sc_changed = True
                    if not dry_run:
                        sc.prompt = new_pr

            if sc_changed:
                scenes_changed = True

        if scenes_changed and not dry_run:
            p.save_scenes()

    # 4. Stage 4: Prompts
    if "prompts" in stages_to_check:
        prompts_json_path = p.path("prompts", "image_prompts.json")
        if prompts_json_path.exists():
            old_pr = p.read_json("prompts/image_prompts.json", [])
            new_pr, c_pr = replace_in_obj(old_pr, pattern, replace_str)
            counts_by_stage["prompts"] = c_pr
            if c_pr > 0 and not dry_run:
                p.write_json("prompts/image_prompts.json", new_pr)

    # 5. Subtitles
    if "subtitles" in stages_to_check:
        srt_path = p.path("subtitles", "subtitles.srt")
        if srt_path.exists():
            old_srt = p.read_text("subtitles/subtitles.srt", "")
            new_srt, c_srt = pattern.subn(replace_str, old_srt)
            counts_by_stage["subtitles"] += c_srt
            if c_srt > 0 and not dry_run:
                p.write_text("subtitles/subtitles.srt", new_srt)

        ass_path = p.path("subtitles", "subtitles.ass")
        if ass_path.exists():
            old_ass = p.read_text("subtitles/subtitles.ass", "")
            new_ass, c_ass = pattern.subn(replace_str, old_ass)
            counts_by_stage["subtitles"] += c_ass
            if c_ass > 0 and not dry_run:
                p.write_text("subtitles/subtitles.ass", new_ass)

    # 6. Project metadata (title, topic, thumbnail config)
    if "project" in stages_to_check or "scenes" in stages_to_check:
        proj_changed = False
        if p.data.title:
            new_t, c_t = pattern.subn(replace_str, p.data.title)
            if c_t > 0:
                counts_by_stage["project"] += c_t
                if not dry_run:
                    p.data.title = new_t
                    proj_changed = True

        if p.data.topic:
            new_top, c_top = pattern.subn(replace_str, p.data.topic)
            if c_top > 0:
                counts_by_stage["project"] += c_top
                if not dry_run:
                    p.data.topic = new_top
                    proj_changed = True

        thumb_cfg = p.data.settings.get("thumbnail_config")
        if isinstance(thumb_cfg, dict):
            new_th, c_th = replace_in_obj(thumb_cfg, pattern, replace_str)
            if c_th > 0:
                counts_by_stage["project"] += c_th
                if not dry_run:
                    p.data.settings["thumbnail_config"] = new_th
                    proj_changed = True

        if affected_scene_ids and auto_invalidate_voice and not dry_run:
            log.info("Text replaced in scenes %s; invalidating voice, subtitles, and render stages", affected_scene_ids)
            p.invalidate("voice")
            p.set_stage("voice", Status.PENDING)
            p.set_stage("subtitles", Status.PENDING)
            p.set_stage("render", Status.PENDING)
            proj_changed = True

        if proj_changed and not dry_run:
            p.save()

    total_occurrences = sum(counts_by_stage.values())
    return {
        "status": "success",
        "find": find_str,
        "replace": replace_str,
        "dry_run": dry_run,
        "total_occurrences": total_occurrences,
        "stages_affected": counts_by_stage,
        "affected_scene_ids": sorted(affected_scene_ids),
        "voice_invalidated": bool(affected_scene_ids and auto_invalidate_voice and not dry_run),
        "message": f"Replaced {total_occurrences} occurrence(s) across stages." if not dry_run else f"Found {total_occurrences} occurrence(s) across stages."
    }


@app.post("/api/projects/{project_id}/text_replace/preview")
def preview_text_replace_endpoint(project_id: str, req: TextReplaceRequest):
    """Preview occurrences of text across project stages (Stage 1, 2, 3, Prompts, Subtitles) without modifying files."""
    p = get_project(project_id)
    return perform_project_text_replace(
        p=p,
        find_str=req.find,
        replace_str=req.replace,
        match_case=req.match_case,
        stages=req.stages,
        auto_invalidate_voice=req.auto_invalidate_voice,
        dry_run=True,
    )


@app.post("/api/projects/{project_id}/text_replace")
def execute_text_replace_endpoint(project_id: str, req: TextReplaceRequest):
    """Atomically search and replace text across Stage 1 (Research), Stage 2 (Script), Stage 3 (Scenes),
    Stage 4 (Prompts), Subtitles, and Project metadata. Automatically marks affected scenes for voice re-synthesis.
    """
    p = get_project(project_id)
    result = perform_project_text_replace(
        p=p,
        find_str=req.find,
        replace_str=req.replace,
        match_case=req.match_case,
        stages=req.stages,
        auto_invalidate_voice=req.auto_invalidate_voice,
        dry_run=False,
    )
    return result


@app.put("/api/projects/{project_id}/subtitle_settings")
def update_project_subtitle_settings(project_id: str, req: ProjectSubtitleSettingsRequest):
    p = get_project(project_id)
    sub_s = p.data.settings.setdefault("subtitles", {})
    if req.motion_graphics_callouts is not None:
        sub_s["motion_graphics_callouts"] = req.motion_graphics_callouts
        sub_s["callouts_enabled"] = req.motion_graphics_callouts
    if req.style is not None:
        sub_s["style"] = req.style
    if req.font is not None:
        sub_s["font"] = req.font
    if req.callout_style is not None:
        sub_s["callout_style"] = req.callout_style
    if req.font_size is not None:
        sub_s["font_size"] = req.font_size
    if req.font_size_scale is not None:
        sub_s["font_size_scale"] = req.font_size_scale
    p.save()
    p.set_stage("subtitles", Status.PENDING)
    p.invalidate("render")
    return {"status": "updated", "subtitles": sub_s}


@app.post("/api/projects/{project_id}/cancel")
def cancel_project_pipeline(project_id: str):
    killed_ffmpeg = kill_all_ffmpeg_processes()
    if project_id in active_pipelines:
        try:
            active_pipelines[project_id].cancel()
        except Exception:
            pass
        return {"status": "cancelling", "killed_ffmpeg": killed_ffmpeg}
    p = get_project(project_id)
    p.data.state = "paused"
    p.data.activity = "Pipeline cancelled by user"
    p.save()
    return {"status": "stopped", "killed_ffmpeg": killed_ffmpeg}


@app.post("/api/projects/{project_id}/stop_render")
def stop_render_endpoint(project_id: str):
    killed_ffmpeg = kill_all_ffmpeg_processes()
    if project_id in active_pipelines:
        try:
            active_pipelines[project_id].cancel()
        except Exception:
            pass
    p = get_project(project_id)
    p.data.state = "paused"
    p.data.activity = "Rendering stopped by user"
    if p.data.stages.get("render", {}).status == Status.RUNNING:
        p.set_stage("render", Status.PENDING)
    p.save()
    log.info("Stopped rendering for project '%s' (killed %d active FFmpeg process(es))", project_id, killed_ffmpeg)
    return {"status": "stopped", "killed_ffmpeg": killed_ffmpeg, "project_id": project_id}


@app.post("/api/projects/{project_id}/clear_cache")
def clear_project_cache_endpoint(project_id: str):
    """Purge intermediate rendered video clips and temp files for a project without deleting assets."""
    pdir = PROJECTS_DIR / project_id
    if not pdir.exists():
        raise HTTPException(status_code=404, detail="Project not found")
    p = get_project(project_id)
    cleared = p.clear_video_cache()
    return {"status": "cleared", "project_id": project_id, "cleared_bytes": cleared, "cleared_mb": round(cleared / (1024 * 1024), 2)}


@app.delete("/api/projects/{project_id}")
def delete_project_endpoint(project_id: str):
    if project_id in active_pipelines:
        try:
            active_pipelines[project_id].cancel()
        except Exception:
            pass
        raise HTTPException(status_code=409, detail="Project is still stopping; delete it after the job exits.")

    # Stop any ffmpeg processes that may hold open file handles to clips
    try:
        kill_all_ffmpeg_processes()
    except Exception:
        pass

    pdir = PROJECTS_DIR / project_id
    if not pdir.exists():
        raise HTTPException(status_code=404, detail="Project not found")

    success = Project.delete_project(project_id)
    if not success and pdir.exists():
        raise HTTPException(status_code=500, detail="Failed to delete project directory")

    log.info("Project '%s' deleted successfully (including all cached video clips)", project_id)
    return {"status": "deleted", "project_id": project_id}


# ---------------- Scene Management ----------------
@app.put("/api/projects/{project_id}/scenes")
def update_scenes(project_id: str, scenes: list[Scene]):
    p = get_project(project_id)
    from core.narration_text import normalize_spoken_narration
    for scene in scenes:
        scene.narration = normalize_spoken_narration(scene.narration)
    from rendering.ffmpeg_renderer import validate_active_scene_narration
    missing_narration = validate_active_scene_narration(scenes)
    if missing_narration:
        raise HTTPException(
            status_code=400,
            detail=f"每一幕都必須填寫台詞/旁白；以下啟用中的分鏡沒有台詞：{missing_narration} (Every active scene requires narration.)"
        )
    existing_scenes = {scene.scene_id: scene for scene in p.scenes}
    narration_changed = False
    from core.base_pipeline import narration_fingerprint

    for scene in scenes:
        previous = existing_scenes.get(scene.scene_id)
        if previous and previous.narration.strip() != scene.narration.strip():
            from core.overlay_plan import recommend_overlay
            previous_plan = (previous.meta or {}).get("overlay_plan") or {}
            scene.meta = dict(scene.meta or {})
            current_plan = dict(scene.meta.get("overlay_plan") or previous_plan)
            if current_plan.get("title") == recommend_overlay(previous)["title"]:
                current_plan["title"] = recommend_overlay(scene)["title"]
                scene.meta["overlay_plan"] = current_plan
        previous_audio_meta = (previous.audio.meta or {}) if previous else {}
        audio_text_mismatch = bool(
            previous
            and previous_audio_meta.get("narration_hash")
            and previous_audio_meta["narration_hash"] != narration_fingerprint(scene.narration)
        )
        editorial_only = bool(previous and is_editorial_only_narration_change(previous.narration, scene.narration))
        if previous and (previous.narration.strip() != scene.narration.strip() or audio_text_mismatch) and not editorial_only:
            scene.audio.status = Status.PENDING
            scene.audio.error = None
            scene.audio.meta = scene.audio.meta or {}
            scene.audio.meta["text_outdated"] = True
            scene.audio.meta["previous_narration"] = previous.narration
            narration_changed = True
    p.set_scenes(scenes)
    p.sync_avatar_disabled_state()
    p.clear_clips_cache()
    if narration_changed:
        p.invalidate("voice")
    p.set_stage("subtitles", Status.PENDING)
    p.set_stage("render", Status.PENDING)
    if not p.is_avatar_enabled():
        p.data.outputs.pop("final", None)
    p.save()
    return {"status": "updated", "count": len(scenes)}


@app.get("/api/projects/{project_id}/overlay-plan")
def get_overlay_plan(project_id: str):
    from core.overlay_plan import ROLES, recommend_overlay
    p = get_project(project_id)
    plans = []
    for scene in p.scenes:
        plan = recommend_overlay(scene)
        saved = (scene.meta or {}).get("overlay_plan") or {}
        if saved.get("selected") in ROLES:
            plan["selected"] = saved["selected"]
        if saved.get("title") is not None:
            plan["title"] = str(saved["title"])[:80]
        plans.append({"scene_id": scene.scene_id, "narration": scene.narration or "", **plan})
    return {"plans": plans}


@app.put("/api/projects/{project_id}/overlay-plan")
def save_overlay_plan(project_id: str, payload: dict[str, Any]):
    from core.overlay_plan import ROLES, recommend_overlay
    p = get_project(project_id)
    entries = payload.get("scenes")
    if not isinstance(entries, list):
        raise HTTPException(status_code=400, detail="Overlay plan scenes must be a list.")
    by_id = {scene.scene_id: scene for scene in p.scenes}
    if len(entries) != len({item.get("scene_id") for item in entries if isinstance(item, dict)}):
        raise HTTPException(status_code=400, detail="Duplicate scene IDs in overlay plan.")
    for entry in entries:
        if not isinstance(entry, dict) or entry.get("scene_id") not in by_id or entry.get("selected") not in ROLES:
            raise HTTPException(status_code=400, detail="Invalid overlay plan scene or role.")
        if len(str(entry.get("title") or "")) > 80:
            raise HTTPException(status_code=400, detail="Overlay title exceeds 80 characters.")
    for entry in entries:
        scene = by_id[entry["scene_id"]]
        scene.meta = dict(scene.meta or {})
        new_plan = {**recommend_overlay(scene), "selected": entry["selected"],
                    "title": str(entry.get("title") or "").strip()}
        previous = scene.meta.get("overlay_plan") or {}
        if previous.get("selected") != new_plan["selected"] or previous.get("title") != new_plan["title"]:
            scene.animation.status = Status.PENDING
            p.set_stage("animation", Status.PENDING)
            p.set_stage("subtitles", Status.PENDING)
            p.set_stage("render", Status.PENDING)
        scene.meta["overlay_plan"] = new_plan
    p.save_scenes()
    p.save()
    return get_overlay_plan(project_id)


@app.get("/api/projects/{project_id}/visual-plan")
def get_visual_plan(project_id: str):
    p = get_project(project_id)
    from core.visual_plan import build_visual_plan, VISUAL_PLAN_TREATMENTS

    plans = build_visual_plan(p.scenes, topic=p.data.topic)
    scenes_by_id = {scene.scene_id: scene for scene in p.scenes}
    for plan in plans:
        saved = ((scenes_by_id[plan["scene_id"]].meta or {}).get("visual_plan") or {})
        if saved.get("recommended") in VISUAL_PLAN_TREATMENTS:
            plan["recommended"] = saved["recommended"]
        if saved.get("reason"):
            plan["reason"] = saved["reason"]
        if saved.get("reuse_scene_id") is not None:
            plan["reuse_scene_id"] = saved["reuse_scene_id"]
        selected = saved.get("selected")
        if selected in VISUAL_PLAN_TREATMENTS:
            plan["selected"] = selected
    return {"plans": plans}


@app.post("/api/projects/{project_id}/visual-plan/build")
def build_project_visual_plan(project_id: str):
    p = get_project(project_id)
    from core.visual_plan import build_visual_plan, VISUAL_PLAN_TREATMENTS
    from providers.llm import LLMClient

    scene_model = (p.settings.get("stage_models") or {}).get("scenes")
    try:
        client = LLMClient("scene_planning", provider_override=scene_model, project_id=p.id)
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"No scene-planning LLM is available: {exc}")
    plans = build_visual_plan(p.scenes, topic=p.data.topic, client=client)
    scenes_by_id = {scene.scene_id: scene for scene in p.scenes}
    for plan in plans:
        scene = scenes_by_id.get(plan["scene_id"])
        if scene is None:
            continue
        saved = (scene.meta or {}).get("visual_plan") or {}
        scene.meta = dict(scene.meta or {})
        scene.meta["visual_plan"] = {
            "version": 1,
            **plan,
            "selected": saved.get("selected") if saved.get("selected") in VISUAL_PLAN_TREATMENTS else plan["recommended"],
        }
        plan["selected"] = scene.meta["visual_plan"]["selected"]
    p.save_scenes()
    p.save()
    return {
        "plans": plans,
        "planner_model": getattr(client.provider, "model", client.provider.name),
        "ai_reviewed": bool(plans) and all(plan.get("ai_reviewed") for plan in plans),
    }


@app.put("/api/projects/{project_id}/visual-plan")
def save_visual_plan(project_id: str, payload: dict[str, Any]):
    p = get_project(project_id)
    from core.visual_plan import build_visual_plan, VISUAL_PLAN_TREATMENTS

    requested = payload.get("scenes")
    if not isinstance(requested, list):
        raise HTTPException(status_code=400, detail="Visual plan scenes must be a list.")

    scenes_by_id = {scene.scene_id: scene for scene in p.scenes}
    recommendations = {}
    for plan in build_visual_plan(p.scenes, topic=p.data.topic):
        saved = (scenes_by_id[plan["scene_id"]].meta or {}).get("visual_plan") or {}
        recommendations[plan["scene_id"]] = {
            **plan,
            "recommended": saved.get("recommended", plan["recommended"]),
            "reason": saved.get("reason", plan["reason"]),
            "reuse_scene_id": saved.get("reuse_scene_id", plan["reuse_scene_id"]),
        }
    for item in requested:
        if not isinstance(item, dict):
            raise HTTPException(status_code=400, detail="Each visual plan entry must be an object.")
        try:
            scene_id = int(item.get("scene_id"))
        except (TypeError, ValueError):
            raise HTTPException(status_code=400, detail="Each visual plan entry needs a valid scene_id.")
        if scene_id not in scenes_by_id:
            raise HTTPException(status_code=404, detail=f"Scene {scene_id} not found.")
        selected = item.get("selected")
        if selected not in VISUAL_PLAN_TREATMENTS:
            raise HTTPException(status_code=400, detail=f"Unsupported visual treatment: {selected}")

        scene = scenes_by_id[scene_id]
        scene.meta = dict(scene.meta or {})
        previous_plan = dict(scene.meta.get("visual_plan") or {})
        recommendation = recommendations[scene_id]
        requested_source_id = item.get("reuse_scene_id")
        if selected == "reuse" and requested_source_id is not None:
            try:
                requested_source_id = int(requested_source_id)
            except (TypeError, ValueError):
                raise HTTPException(status_code=400, detail="A reuse selection needs a valid previous scene id.")
            scene_order = {entry.scene_id: index for index, entry in enumerate(p.scenes)}
            if (requested_source_id not in scenes_by_id
                    or scene_order.get(requested_source_id, -10) != scene_order.get(scene_id, 0) - 1):
                raise HTTPException(status_code=400, detail=f"Scene {scene_id} can only share the image from its immediately previous scene.")
            recommendation = {**recommendation, "reuse_scene_id": requested_source_id,
                              "reason": f"User selected the same image as Scene #{requested_source_id}."}
        if previous_plan.get("applied") and selected != "reuse":
            scene.ai_video = bool(previous_plan.get("previous_ai_video", scene.ai_video))
            own_image = p.path("images", f"{scene.tag}.png")
            if own_image.is_file():
                scene.image.path = p.rel(own_image)
            scene.image.status = Status.PENDING
            scene.image.error = None
            scene.image.meta = {key: value for key, value in (scene.image.meta or {}).items()
                                if key not in ("source_scene_id", "source_image_path", "visual_plan_reuse", "cost_usd")}
        scene.meta["visual_plan"] = {
            "version": 1,
            "recommended": recommendation["recommended"],
            "selected": selected,
            "reason": recommendation["reason"],
            "reuse_scene_id": recommendation["reuse_scene_id"],
            "applied": bool(previous_plan.get("applied")) and selected == "reuse",
            "previous_ai_video": previous_plan.get("previous_ai_video", scene.ai_video),
        }

    p.save_scenes()
    p.save()
    return get_visual_plan(project_id)


@app.post("/api/projects/{project_id}/visual-plan/apply")
def apply_visual_plan(project_id: str):
    p = get_project(project_id)
    from core.base_pipeline import is_avatar_overlapping_scene

    scenes = p.scenes
    by_id = {scene.scene_id: scene for scene in scenes}
    position = {scene.scene_id: index for index, scene in enumerate(scenes)}
    reused = []
    for scene in scenes:
        plan = (scene.meta or {}).get("visual_plan") or {}
        if plan.get("selected") != "reuse":
            continue
        source_id = plan.get("reuse_scene_id")
        source = by_id.get(source_id)
        if source is None or position.get(source_id, -10) != position.get(scene.scene_id, 0) - 1:
            raise HTTPException(status_code=400, detail=f"Scene {scene.scene_id} must reuse its immediately previous scene.")
        if not getattr(source, "enabled", True):
            raise HTTPException(status_code=400, detail=f"Scene {scene.scene_id} cannot reuse a disabled source scene.")
        if getattr(scene, "is_presenter", False) or getattr(source, "is_presenter", False):
            raise HTTPException(status_code=400, detail=f"Presenter scenes cannot share generated stills (scene {scene.scene_id}).")
        source_index = position[source_id]
        scene_index = position[scene.scene_id]
        if is_avatar_overlapping_scene(p, source, source_index, scenes) or is_avatar_overlapping_scene(p, scene, scene_index, scenes):
            raise HTTPException(status_code=400, detail=f"Scene {scene.scene_id} overlaps presenter coverage and cannot reuse a still.")
        source_plan = (source.meta or {}).get("visual_plan") or {}
        if source_plan.get("selected") == "presenter":
            raise HTTPException(status_code=400, detail=f"Scene {scene.scene_id} cannot reuse a presenter scene.")
        scene.image.status = Status.PENDING
        scene.image.error = None
        plan["previous_ai_video"] = bool(plan.get("previous_ai_video", scene.ai_video))
        plan["applied"] = True
        scene.ai_video = False
        reused.append(scene.scene_id)
    if not reused:
        raise HTTPException(status_code=400, detail="The saved visual plan has no reuse scenes to apply.")
    p.save_scenes()
    p.invalidate("images")
    for scene_id in reused:
        p.clear_clips_cache(scene_id)
    return {"status": "applied", "reuse_scenes": reused, "message": "Run the Images stage to apply the reuse plan."}


@app.patch("/api/projects/{project_id}/scenes/{scene_id}")
def patch_scene(project_id: str, scene_id: int, payload: dict[str, Any]):
    p = get_project(project_id)
    for sc in p.scenes:
        if sc.scene_id == scene_id:
            if "narration" in payload:
                from core.narration_text import normalize_spoken_narration
                new_narr = normalize_spoken_narration(str(payload["narration"]))
                if getattr(sc, "enabled", True) and not new_narr.strip():
                    raise HTTPException(
                        status_code=400,
                        detail=f"Scene {scene_id} 必須填寫台詞/旁白；不可儲存空白台詞 (Narration is required.)"
                    )
                if sc.narration.strip() != new_narr.strip():
                    sc.narration = new_narr
                    sc.audio.status = Status.PENDING
                    sc.audio.error = None
                    if sc.audio.meta is None:
                        sc.audio.meta = {}
                    sc.audio.meta["text_outdated"] = True
                    p.invalidate("voice")
                    p.set_stage("voice", Status.PENDING)
                    p.set_stage("subtitles", Status.PENDING)
                    p.set_stage("render", Status.PENDING)
            if "prompt" in payload:
                sc.prompt = str(payload["prompt"])
            if "visual_description" in payload:
                sc.visual_description = str(payload["visual_description"])
            p.sync_avatar_disabled_state()
            p.clear_clips_cache()
            p.save_scenes()
            p.save()
            return {"status": "updated", "scene": sc.model_dump(mode="json")}
    raise HTTPException(status_code=404, detail=f"Scene {scene_id} not found")


@app.get("/api/images/styles")
def get_image_styles():
    return load_settings().get("visual_styles", {})


@app.get("/api/images/models")
def get_image_models():
    ckpts = get_available_checkpoints()
    for extra_m in ("nano-banana-pro", "nano-banana-2", "nano-banana-2.1", "imagen3", "dalle3", "imagen-3.0-generate-002", "gpt-image-1", "fal-ai/flux-1/schnell", "stock"):
        if extra_m not in ckpts:
            ckpts = [extra_m] + ckpts
    return {"models": ckpts}


# ---------------- Real-time GPU & Image Progress Monitoring ----------------
live_image_status = {
    "active": False,
    "project_id": None,
    "scene_id": None,
    "step": 0,
    "total_steps": 25,
    "percent": 0,
    "stage_text": "Idle",
    "updated_at": 0.0,
}


def get_live_gpu_metrics() -> dict[str, Any]:
    try:
        import win32pdh
        hq = win32pdh.OpenQuery()
        hc_util = win32pdh.AddCounter(hq, r"\GPU Engine(*)\Utilization Percentage")
        hc_mem = win32pdh.AddCounter(hq, r"\GPU Adapter Memory(*)\Dedicated Usage")
        win32pdh.CollectQueryData(hq)
        time.sleep(0.04)
        win32pdh.CollectQueryData(hq)
        res_u = win32pdh.GetFormattedCounterArray(hc_util, win32pdh.PDH_FMT_DOUBLE)
        res_m = win32pdh.GetFormattedCounterArray(hc_mem, win32pdh.PDH_FMT_DOUBLE)
        win32pdh.CloseQuery(hq)
        total_u = min(round(sum(v for v in res_u.values() if v > 0), 1), 100.0)
        mem_mb = round(sum(v for v in res_m.values() if v > 0) / (1024 * 1024), 1)
        return {
            "device": "AMD Radeon RX 9060 XT (8GB)",
            "util_percent": total_u,
            "vram_mb": mem_mb,
            "vram_gb": round(mem_mb / 1024, 2),
            "vram_total_gb": 8.0,
        }
    except Exception:
        return {
            "device": "AMD Radeon RX 9060 XT (8GB)",
            "util_percent": 0.0,
            "vram_mb": 0.0,
            "vram_gb": 0.0,
            "vram_total_gb": 8.0,
        }


def update_image_progress(project_id: str, scene_id: int, step: int, total_steps: int, text: str = ""):
    global live_image_status
    pct = round((step / total_steps) * 100) if total_steps > 0 else 0
    live_image_status["active"] = True
    live_image_status["project_id"] = project_id
    live_image_status["scene_id"] = scene_id
    live_image_status["step"] = step
    live_image_status["total_steps"] = total_steps
    live_image_status["percent"] = pct
    live_image_status["stage_text"] = text or f"Step {step}/{total_steps} ({pct}%)"
    live_image_status["updated_at"] = time.time()


def set_image_inactive():
    global live_image_status
    live_image_status["active"] = False


@app.get("/api/images/live_status")
def get_image_live_status():
    global live_image_status
    is_active = live_image_status.get("active", False)
    if is_active and (time.time() - live_image_status.get("updated_at", 0) > 90):
        live_image_status["active"] = False
        is_active = False

    gpu_info = get_live_gpu_metrics()
    return {
        **live_image_status,
        "gpu": gpu_info,
    }


@app.put("/api/projects/{project_id}/image_settings")
def update_project_image_settings(project_id: str, req: ProjectImageSettingsRequest):
    p = get_project(project_id)
    video_s = p.data.settings.setdefault("video", {})
    previous_visual_style = video_s.get("visual_style") or (p.data.style or {}).get("key")
    provider_used = None
    images_s = p.data.settings.setdefault("images", {})
    stage_models = p.data.settings.setdefault("stage_models", {})

    if req.visual_style:
        video_s["visual_style"] = req.visual_style
    if req.checkpoint:
        if req.checkpoint in ("stock", "stock_photos"):
            images_s["provider"] = "stock"
            images_s["checkpoint"] = "stock"
            stage_models["images"] = "stock"
        elif req.checkpoint in ("fal-ai/flux-1/schnell", "fal-ai/flux/schnell", "nano-banana-2.1", "nano-banana-2", "nano-banana-pro", "gpt-image-1", "imagen-3.0-generate-002", "dalle3", "imagen3"):
            images_s["provider"] = req.checkpoint
            images_s["checkpoint"] = req.checkpoint
            stage_models["images"] = req.checkpoint
        else:
            images_s["provider"] = "comfyui"
            images_s["checkpoint"] = req.checkpoint
            stage_models["images"] = req.checkpoint
    if req.steps:
        images_s["steps"] = req.steps
    if req.cfg:
        images_s["cfg"] = req.cfg

    if req.apply_to_prompts and req.visual_style:
        from core.prompt_handoff import is_prompt_handoff_provider
        prompt_provider_check = (p.settings.get("stage_models") or {}).get("prompts")
        if is_prompt_handoff_provider(prompt_provider_check):
            for s in p.scenes:
                if s.is_manual_upload or (s.image.meta or {}).get("is_manual_upload") or (s.image.meta or {}).get("source") == "manual_upload":
                    continue
                s.visual_style = req.visual_style
                s.image.meta = dict(s.image.meta or {})
                s.image.meta["prompt_stale"] = True
            p.save_scenes()
            p.save()
            return {
                "status": "prompt_handoff_required",
                "task": "prompts",
                "visual_style": req.visual_style,
                "project_id": p.id,
            }

        from agents.prompt_generator import generate_prompts, project_style
        from providers.llm import LLMClient

        global_settings = load_settings()
        prompt_settings = dict(global_settings)
        prompt_settings["video"] = {
            **global_settings.get("video", {}),
            **p.settings.get("video", {}),
            "visual_style": req.visual_style,
        }
        prompt_settings["visual_styles"] = global_settings.get("visual_styles", {})
        seed = int(p.settings.get("seed", 12345))
        style = project_style(prompt_settings, seed)
        scenes = p.scenes
        if scenes:
            bible = p.read_json("scenes/visual_bible.json", {"entities": []})
            research = p.read_json("research/research.json", {})
            world_setting = research.get("world_setting") if isinstance(research, dict) else None
            prompt_provider = (p.settings.get("stage_models") or {}).get("prompts")
            provider_config = load_providers().get("llm", {})
            default_provider = (provider_config.get("jobs", {}).get("prompt_generation") or {}).get("provider")
            fallback_order = provider_config.get("fallback_order", [])
            candidates = []
            for candidate in [prompt_provider, default_provider, *fallback_order]:
                if candidate and candidate not in candidates:
                    candidates.append(candidate)
            provider_candidates = candidates or [None]

            generated = None
            failures = []
            for candidate in provider_candidates:
                try:
                    client = LLMClient("prompt_generation", provider_override=candidate, project_id=p.id)
                    generated = generate_prompts(
                        scenes,
                        style,
                        bible,
                        client,
                        batch=int(p.settings.get("scenes", {}).get("llm_batch_size", 8)),
                        topic=p.data.topic,
                        world_setting=world_setting,
                    )
                    provider_used = client.provider.name
                    break
                except Exception as e:
                    failures.append(f"{candidate or 'default'}: {e}")
                    if candidate != provider_candidates[-1]:
                        log.warning("Prompt provider '%s' failed for style application; trying configured fallback: %s", candidate, e)
            if generated is None:
                detail = "; ".join(failures) or "No prompt provider is configured"
                raise HTTPException(status_code=502, detail=f"Could not regenerate scene-specific prompts: {detail}")

            p.write_json("prompts/image_prompts.json", generated)
            p.data.style = style
            p.set_stage("prompts", Status.COMPLETED, done=len(scenes), total=len(scenes))
            for s in scenes:
                s.visual_style = req.visual_style
                if s.is_manual_upload or (s.image.meta or {}).get("is_manual_upload") or (s.image.meta or {}).get("source") == "manual_upload":
                    continue
                s.image.status = Status.PENDING
                s.image.error = None
                s.image.meta = dict(s.image.meta or {})
                s.image.meta["image_outdated"] = True
            p.save_scenes()
            p.invalidate("images")

    if req.visual_style and not req.apply_to_prompts:
        from agents.prompt_generator import project_style

        global_settings = load_settings()
        style_settings = dict(global_settings)
        style_settings["video"] = {
            **global_settings.get("video", {}),
            **p.settings.get("video", {}),
            "visual_style": req.visual_style,
        }
        style_settings["visual_styles"] = global_settings.get("visual_styles", {})
        candidate_style = project_style(style_settings, int(p.settings.get("seed", 12345)))
        old_style = p.data.style or {}
        style_fields = ("key", "style", "lighting", "lens", "mood", "negative", "aspect_ratio")
        if previous_visual_style != req.visual_style or not old_style or any(old_style.get(field) != candidate_style.get(field) for field in style_fields):
            for s in p.scenes:
                if s.is_manual_upload or (s.image.meta or {}).get("is_manual_upload") or (s.image.meta or {}).get("source") == "manual_upload":
                    continue
                s.image.status = Status.PENDING
                s.image.error = None
                s.image.meta = dict(s.image.meta or {})
                s.image.meta["prompt_stale"] = True
            p.save_scenes()
            p.invalidate("prompts")

    p.save()
    return {
        "status": "updated",
        "visual_style": video_s.get("visual_style"),
        "prompt_generation_provider": provider_used,
        "checkpoint": images_s.get("checkpoint"),
        "steps": images_s.get("steps"),
        "cfg": images_s.get("cfg")
    }


@app.post("/api/projects/{project_id}/scenes/{scene_id}/regenerate_image")
def regenerate_scene_image(project_id: str, scene_id: int, req_body: Optional[RegenImageRequest] = None):
    p = get_project(project_id)
    s = p.scene(scene_id)

    from core.base_pipeline import is_avatar_overlapping_scene
    if is_avatar_overlapping_scene(p, s):
        raise HTTPException(
            status_code=400,
            detail=f"Scene #{scene_id} is an avatar presenter scene. Image generation is skipped to save tokens."
        )

    cfg = p.settings
    img_cfg = cfg.get("images", {})
    stage_models = cfg.get("stage_models", {})

    chosen_model = (req_body.model if req_body and req_body.model else None) or (s.image.meta.get("model") if s.image and s.image.meta else None) or stage_models.get("images") or img_cfg.get("provider") or img_cfg.get("checkpoint", "sd_xl_base_1.0.safetensors")

    if chosen_model in ("stock", "stock_photos", "wikimedia", "pexels", "pixabay"):
        prov_name = "stock"
    elif chosen_model in ("fal-ai/flux-1/schnell", "fal-ai/flux/schnell", "flux-schnell", "fal-flux-schnell", "flux-1-schnell"):
        prov_name = "fal-ai/flux-1/schnell"
    elif chosen_model in ("gpt-image-1", "gpt_image_1"):
        prov_name = "gpt-image-1"
    elif chosen_model in ("imagen-3.0-generate-002", "imagen-30.0-generate-002", "imagen_3_0_generate_002"):
        prov_name = "imagen-3.0-generate-002"
    elif chosen_model in ("dalle3", "dall-e-3"):
        prov_name = "dalle3"
    elif chosen_model in ("imagen3", "gemini_image"):
        prov_name = "imagen3"
    elif chosen_model in ("nano-banana-2.1", "nano_banana_21", "gemini-nano-banana-2.1", "banana"):
        prov_name = "nano-banana-2.1"
    elif chosen_model in ("nano-banana-2", "gemini-3.1-flash-image"):
        prov_name = "nano-banana-2"
    elif chosen_model in ("nano-banana-pro", "gemini-3-pro-image"):
        prov_name = "nano-banana-pro"
    elif chosen_model == "placeholder":
        prov_name = "placeholder"
    else:
        prov_name = "comfyui"

    provider = get_image_provider(prov_name, cfg)
    if not provider.available()[0]:
        provider = get_image_provider(img_cfg.get("fallback_provider", "placeholder"), cfg)
    if req_body and req_body.use_current_image and getattr(provider, "name", "") not in (
        "nano-banana-2.1", "nano-banana-2", "nano-banana-pro", "imagen3"
    ):
        raise HTTPException(status_code=400, detail="The selected image model is unavailable for reference editing. Choose an available Gemini image model.")

    current_image_reference = None
    if req_body and req_body.use_current_image:
        if prov_name not in ("nano-banana-2.1", "nano-banana-2", "nano-banana-pro", "imagen3"):
            raise HTTPException(status_code=400, detail="Continuing from the current image requires a Gemini image model (Nano Banana or Imagen 3).")
        current_image_reference = p.abs(s.image.path) if s.image and s.image.path else None
        if not current_image_reference or not current_image_reference.is_file():
            raise HTTPException(status_code=400, detail="This scene has no current image to use as an editing reference.")

    chosen_style = (req_body.visual_style if req_body and req_body.visual_style else None) or s.visual_style or p.data.settings.get("video", {}).get("visual_style") or p.settings.get("video", {}).get("visual_style", "cinematic_documentary")
    s.visual_style = chosen_style

    styles = load_settings().get("visual_styles", {})
    st = styles.get(chosen_style, {})
    if st and not (req_body and req_body.negative):
        s.negative_prompt = st.get("negative", s.negative_prompt)

    if req_body:
        if req_body.prompt:
            s.prompt = req_body.prompt
        if req_body.negative:
            s.negative_prompt = req_body.negative

    chosen_seed = (req_body.seed if req_body and req_body.seed else None) or random.randint(1, 9999999)
    chosen_steps = (req_body.steps if req_body and req_body.steps else None) or int(img_cfg.get("steps", 25))
    chosen_cfg = (req_body.cfg if req_body and req_body.cfg else None) or float(img_cfg.get("cfg", 6.5))

    def on_image_prog(step: int, total: int, text: str = ""):
        update_image_progress(project_id, scene_id, step, total, f"Sampling: Step {step}/{total}")
        p.activity(f"Scene #{scene_id} image: step {step}/{total} ({round(step / total * 100 if total else 0)}%)")

    if prov_name == "stock":
        update_image_progress(project_id, scene_id, 0, 1, "Sourcing online stock photo...")
    elif prov_name in ("fal-ai/flux-1/schnell", "dalle3", "imagen3", "gpt-image-1", "imagen-3.0-generate-002"):
        update_image_progress(project_id, scene_id, 0, 1, f"Calling {prov_name} cloud API...")
    else:
        update_image_progress(project_id, scene_id, 0, chosen_steps, "Queued in ComfyUI DirectML...")

    # Ensure prompt is translated to English for SDXL CLIP encoder if Chinese is detected
    raw_prompt = s.prompt or s.visual_description
    if raw_prompt and re.search(r"[\u4e00-\u9fff]", raw_prompt):
        try:
            from agents.prompt_generator import translate_to_english_for_sdxl
            raw_prompt = translate_to_english_for_sdxl(raw_prompt)
            s.prompt = raw_prompt
            p.save_scenes()
        except Exception as ex:
            log.warning("Failed to translate prompt to English: %s", ex)

    target_kw = s.search_keyword
    target_src = s.media_source
    if not target_kw:
        try:
            from agents.scene_planner import detect_real_world_footage_target
            auto_mode = img_cfg.get("auto_stock_mode", "balanced")
            auto_kw, auto_src = detect_real_world_footage_target(s.narration, s.visual_description, mode=auto_mode, topic=p.data.topic or "")
            if auto_kw:
                target_kw = auto_kw
                target_src = auto_src
        except Exception:
            pass

    from agents.prompts_common import UNIVERSAL_QUALITY_NEGATIVE, merge_negative_prompts
    curr_neg = merge_negative_prompts((s.negative_prompt or "").strip(), UNIVERSAL_QUALITY_NEGATIVE)

    used_stock_keys = set()
    for other_s in p.scenes:
        if other_s.scene_id != scene_id and other_s.image and other_s.image.meta:
            m = other_s.image.meta
            if m.get("is_stock") or m.get("provider") == "stock":
                if m.get("media_url"): used_stock_keys.add(m["media_url"])
                if m.get("title"): used_stock_keys.add(m["title"])
                if m.get("video_id"): used_stock_keys.add(m["video_id"])

    img_path = p.path("images", f"{s.tag}.png")

    ref_img_path, ref_char_name = None, None
    try:
        from core.character_detector import resolve_character_reference_image
        ref_img_path, ref_char_name = resolve_character_reference_image(p, s)
        if ref_img_path:
            log.info("Regen Scene %d: Grounded authentic stock portrait of '%s' as reference photo for AI image conditioning (%s)",
                     s.scene_id, ref_char_name, ref_img_path)
    except Exception as ref_err:
        log.debug("resolve_character_reference_image note: %s", ref_err)

    extra_dict = {
        "description": s.visual_description,
        "checkpoint": chosen_model,
        "progress_callback": on_image_prog,
        "search_keyword": target_kw,
        "media_source": target_src,
        "used_stock_keys": list(used_stock_keys),
        "fallback_ai_model": stage_models.get("images") or img_cfg.get("provider") or "nano-banana-2.1",
    }
    if ref_img_path:
        extra_dict["reference_image"] = str(ref_img_path)
        extra_dict["character_name"] = ref_char_name
    if current_image_reference:
        extra_dict["reference_image"] = str(current_image_reference)
        extra_dict["reference_image_instruction"] = (
            "Use the attached current scene image as the visual starting point. Preserve its subject, composition, and details "
            "unless the requested prompt explicitly changes them. Apply the requested edits while keeping continuity with this image."
        )

    req = ImageRequest(
        prompt=raw_prompt,
        negative=curr_neg,
        seed=chosen_seed,
        width=int(img_cfg.get("width", 1024)),
        height=int(img_cfg.get("height", 576)),
        steps=chosen_steps,
        cfg=chosen_cfg,
        output=img_path,
        extra=extra_dict
    )

    try:
        ensure_initial_image_take(p, scene_id)
    except Exception as ex:
        log.debug("ensure_initial_image_take note: %s", ex)

    existing_img_meta = dict(s.image.meta or {})
    prev_img_takes = list(existing_img_meta.get("takes", []))

    try:
        meta = provider.generate(req)
        merged_meta = dict(existing_img_meta)
        merged_meta.update(meta)
        from core.image_utils import is_ai_created_image
        if is_ai_created_image(merged_meta):
            merged_meta["is_ai"] = True
            merged_meta["ai_imprinted"] = True
        merged_meta["visual_style"] = chosen_style
        merged_meta["takes"] = prev_img_takes
        s.image.status = Status.COMPLETED
        s.image.path = p.rel(img_path)
        s.image.meta = merged_meta
        s.seed = chosen_seed
        if s.media_source in ("youtube_snippet", "youtube_screenshot"):
            s.media_source = "ai"
        if s.animation and s.animation.status == Status.COMPLETED:
            old_anim = p.path(s.animation.path)
            if old_anim.exists():
                try:
                    old_anim.unlink()
                except Exception:
                    pass
            s.animation.status = Status.PENDING
        p.save_scenes()
        try:
            record_scene_image_take(p, scene_id, p.rel(img_path), chosen_model, s.prompt or "", chosen_style)
        except Exception as ex:
            log.warning("Could not record scene image take: %s", ex)
        p.set_stage("render", Status.PENDING)
        return {"status": "regenerated", "meta": s.image.meta, "scene": s.model_dump(mode="json")}
    except Exception as e:
        log.error("Image generation failed for scene %d: %s", scene_id, e)
        from providers.images import is_gemini_credit_error, is_flux_credit_error
        if is_gemini_credit_error(e):
            log.warning("Scene %d Gemini API credit depleted, falling back to Flux API...", scene_id)
            flux_prov = get_image_provider("fal-ai/flux-1/schnell", cfg)
            flux_avail, flux_reason = flux_prov.available()
            if not flux_avail:
                raise HTTPException(status_code=402, detail=f"Gemini API credit depleted, and Flux API is unavailable ({flux_reason}). Please top up credits.")
            try:
                meta = flux_prov.generate(req)
                merged_meta = dict(existing_img_meta)
                merged_meta.update(meta)
                from core.image_utils import is_ai_created_image
                if is_ai_created_image(merged_meta):
                    merged_meta["is_ai"] = True
                    merged_meta["ai_imprinted"] = True
                merged_meta["visual_style"] = chosen_style
                merged_meta["takes"] = prev_img_takes
                s.image.status = Status.COMPLETED
                s.image.path = p.rel(img_path)
                s.image.meta = merged_meta
                s.seed = chosen_seed
                if s.media_source in ("youtube_snippet", "youtube_screenshot"):
                    s.media_source = "ai"
                if s.animation and s.animation.status == Status.COMPLETED:
                    old_anim = p.path(s.animation.path)
                    if old_anim.exists():
                        try:
                            old_anim.unlink()
                        except Exception:
                            pass
                    s.animation.status = Status.PENDING
                p.save_scenes()
                try:
                    record_scene_image_take(p, scene_id, p.rel(img_path), "fal-ai/flux-1/schnell", s.prompt or "", chosen_style)
                except Exception as ex:
                    log.warning("Could not record scene image take: %s", ex)
                p.set_stage("render", Status.PENDING)
                return {"status": "regenerated", "meta": s.image.meta, "scene": s.model_dump(mode="json")}
            except Exception as fe:
                if is_flux_credit_error(fe):
                    raise HTTPException(status_code=402, detail=f"Gemini API credit depleted, and Flux API credit also depleted ({fe}). Please top up credits.")
                raise HTTPException(status_code=500, detail=f"Gemini API credit depleted; Flux fallback failed: {fe}")
        elif is_flux_credit_error(e):
            raise HTTPException(status_code=402, detail=f"Flux API credit depleted ({e}). Please top up credits at https://fal.ai/dashboard/billing.")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        live_image_status["active"] = False


@app.post("/api/projects/{project_id}/scenes/{scene_id}/upload_image")
async def upload_scene_image_endpoint(
    project_id: str,
    scene_id: int,
    file: UploadFile = File(...),
):
    """Manually upload an image file to replace a scene's visual asset in Stage 5."""
    p = get_project(project_id)
    try:
        s = p.scene(scene_id)
    except KeyError:
        s = None
    if not s:
        raise HTTPException(status_code=404, detail="Scene not found")

    from providers.stock_client import format_stock_image

    suffix = Path(file.filename or "").suffix.lower()
    if not suffix or suffix not in (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".avif"):
        suffix = ".png"

    tmp_upload = p.path("temp", f"upload_img_{s.tag}_{int(time.time())}{suffix}")
    tmp_upload.parent.mkdir(parents=True, exist_ok=True)
    try:
        content_bytes = await file.read()
        with open(tmp_upload, "wb") as f:
            f.write(content_bytes)

        # Determine target resolution based on detected image orientation (9:16 vs 16:9)
        from core.image_utils import detect_image_orientation, adjust_image_orientation
        detected = detect_image_orientation(tmp_upload)
        detected_ratio = detected["aspect_ratio"]  # "9:16" or "16:9"
        orientation = detected["orientation"]      # "portrait" or "landscape"
        is_portrait = detected["is_portrait"]

        cfg = p.settings or {}
        img_cfg = cfg.get("images", {})

        if is_portrait:
            target_w = int(img_cfg.get("width_portrait") or 1080)
            target_h = int(img_cfg.get("height_portrait") or 1920)
        else:
            target_w = int(img_cfg.get("width_landscape") or 1920)
            target_h = int(img_cfg.get("height_landscape") or 1080)

        img_path = p.path("images", f"{s.tag}.png")

        # Archive pre-existing image into takes history before replacing
        try:
            ensure_initial_image_take(p, scene_id)
        except Exception as ex:
            log.debug("ensure_initial_image_take note: %s", ex)

        # Format and auto-adjust image orientation (auto-upscale low-res images to 1080p)
        from core.image_upscaler import is_image_low_resolution, upscale_image_to_1080p
        is_low, w_orig, h_orig = is_image_low_resolution(tmp_upload)
        enhance_info = None
        if is_low and target_w >= 1280 and target_h >= 720:
            is_face = (s.visual_type in ("authentic_portrait", "talking_head"))
            try:
                enhance_info = upscale_image_to_1080p(
                    tmp_upload,
                    output_path=img_path,
                    target_w=target_w,
                    target_h=target_h,
                    face_enhance=is_face,
                    allow_blur_backdrop=True,
                )
            except Exception as up_err:
                log.warning("Upload AI upscale fallback: %s", up_err)

        if not enhance_info:
            adjust_image_orientation(
                tmp_upload,
                output_path=img_path,
                target_aspect_ratio=detected_ratio,
                target_w=target_w,
                target_h=target_h,
                allow_blur_backdrop=True,
            )

        existing_img_meta = dict(s.image.meta or {})
        prev_img_takes = list(existing_img_meta.get("takes", []))

        upload_title = file.filename or f"Uploaded Image for Scene #{scene_id}"
        merged_meta = dict(existing_img_meta)
        merged_meta.update({
            "provider": "manual_upload",
            "source": "manual_upload",
            "title": upload_title,
            "filename": file.filename or "",
            "model": "Manual Upload",
            "visual_style": "manual_upload",
            "is_stock": False,
            "is_manual_upload": True,
            "is_ai": False,
            "takes": prev_img_takes,
            "detected_aspect_ratio": detected_ratio,
            "aspect_ratio": detected_ratio,
            "orientation": orientation,
            "original_width": detected["width"],
            "original_height": detected["height"],
            "width": target_w,
            "height": target_h,
        })
        if enhance_info:
            merged_meta["enhanced"] = True
            merged_meta["upscaled"] = True
            merged_meta["enhancement"] = enhance_info
            if not s.meta:
                s.meta = {}
            s.meta["enhanced"] = True
            s.meta["upscaled"] = True
            s.meta["enhancement"] = enhance_info

        s.image.status = Status.COMPLETED
        s.image.path = p.rel(img_path)
        s.image.error = None
        s.image.meta = merged_meta
        s.media_source = "upload"
        s.is_manual_upload = True

        # Invalidate old animation if it depended on old image or was an avatar clip
        if s.animation:
            if s.animation.path:
                old_anim = p.path(s.animation.path)
                if old_anim.exists():
                    try:
                        old_anim.unlink()
                    except Exception:
                        pass
            s.animation.status = Status.PENDING
            s.animation.path = None
            s.animation.meta = {}
            s.animation.error = None

        # When a manual image is uploaded, it is explicitly intended as the scene's visual asset.
        # It must not be overridden by a virtual presenter avatar talking head.
        if getattr(s, "is_presenter", False) or s.visual_type in ("talking_head", "talking_actor"):
            s.is_presenter = False
            s.visual_type = "image"
            s.avatar_profile = None

        s.ai_video = False

        # Clear clips cache so re-rendering doesn't reuse outdated cached clip
        p.clear_clips_cache(scene_id)

        p.save_scenes()

        try:
            record_scene_image_take(
                p,
                scene_id,
                p.rel(img_path),
                model_used="Manual Upload",
                prompt=upload_title,
                style_used="manual_upload",
            )
        except Exception as ex:
            log.warning("Could not record scene image take for manual upload: %s", ex)

        p.set_stage("render", Status.PENDING)
        return {
            "status": "uploaded",
            "image_url": f"/media/{project_id}/{s.image.path}",
            "filename": file.filename,
            "detected_aspect_ratio": detected_ratio,
            "orientation": orientation,
            "scene": s.model_dump(mode="json"),
        }
    except Exception as e:
        log.error("Failed to upload manual image for scene %d: %s", scene_id, e)
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if tmp_upload.exists():
            try:
                tmp_upload.unlink()
            except Exception:
                pass


@app.post("/api/images/detect_orientation")
async def detect_image_orientation_endpoint(file: UploadFile = File(...)):
    """Detect whether an uploaded image is 9:16 (portrait) or 16:9 (landscape) and return orientation info."""
    from core.image_utils import detect_image_orientation
    content = await file.read()
    det = detect_image_orientation(content)
    return {
        "status": "ok",
        "filename": file.filename,
        "aspect_ratio": det["aspect_ratio"],
        "orientation": det["orientation"],
        "width": det["width"],
        "height": det["height"],
        "ratio": det["ratio"],
        "is_portrait": det["is_portrait"],
        "is_landscape": det["is_landscape"],
        "recommended_target": det["recommended_target"],
    }


@app.post("/api/projects/{project_id}/scenes/{scene_id}/upscale_image")
def upscale_scene_image_endpoint(project_id: str, scene_id: int):
    """Upscale a specific scene image to 1920x1080 using AI Super-Resolution."""
    from core.image_upscaler import upscale_image_to_1080p
    p = get_project(project_id)
    s = p.scene(scene_id)
    img_path = p.path("images", f"{s.tag}.png")
    if not img_path.exists():
        raise HTTPException(status_code=404, detail="Scene image not found")

    is_face = (s.visual_type in ("authentic_portrait", "talking_head")) or any(
        k in (s.prompt or s.visual_description or "").lower() for k in ["portrait", "face", "actor", "shouting"]
    )
    # Check if there is an original clean asset in assets/real
    img_meta = s.image.meta or {}
    src_path = img_path
    if img_meta.get("provider") == "real_asset" and img_meta.get("asset_id"):
        real_dir = p.path("assets", "real")
        matches = list(real_dir.glob(f"*{img_meta['asset_id']}*"))
        if matches and matches[0].exists():
            src_path = matches[0]

    meta = upscale_image_to_1080p(src_path, img_path, target_w=1920, target_h=1080, face_enhance=is_face, force=True)

    if not s.image.meta:
        s.image.meta = {}
    s.image.meta.update({
        "enhanced": True,
        "upscaled": True,
        "enhancement": meta,
        "width": 1920,
        "height": 1080,
    })
    if not s.meta:
        s.meta = {}
    s.meta["enhanced"] = True
    s.meta["upscaled"] = True
    s.meta["enhancement"] = meta

    p.clear_clips_cache(scene_id)
    p.save_scenes()
    p.save()
    return {"status": "ok", "scene_id": scene_id, "enhancement": meta, "image_url": f"/media/{project_id}/{s.image.path}"}


@app.post("/api/projects/{project_id}/upscale_all_lowres_images")
def upscale_all_lowres_images_endpoint(project_id: str):
    """Scan and upscale all low-resolution images (<1280x720) in a project to 1920x1080."""
    from core.image_upscaler import upscale_image_to_1080p, is_image_low_resolution
    p = get_project(project_id)
    upscaled_scenes = []

    for s in p.scenes:
        img_path = p.path("images", f"{s.tag}.png")
        if not img_path.exists():
            continue
        is_low, orig_w, orig_h = is_image_low_resolution(img_path)
        img_meta = s.image.meta or {}
        # Also check if it's a real_asset with 640x480 source
        if not is_low and (img_meta.get("original_width") or 0) < 1280 and (img_meta.get("original_width") or 0) > 0:
            is_low = True

        # Check if native pixels were framed on 1080p canvas with black padding
        if is_low or (img_meta.get("width") or 1920) < 1280 or (img_meta.get("provider") == "real_asset" and not img_meta.get("enhanced")):
            is_face = (s.visual_type in ("authentic_portrait", "talking_head")) or any(
                k in (s.prompt or s.visual_description or "").lower() for k in ["portrait", "face", "actor", "shouting"]
            )
            try:
                src_path = img_path
                if img_meta.get("provider") == "real_asset" and img_meta.get("asset_id"):
                    real_dir = p.path("assets", "real")
                    matches = list(real_dir.glob(f"*{img_meta['asset_id']}*"))
                    if matches and matches[0].exists():
                        src_path = matches[0]

                meta = upscale_image_to_1080p(src_path, img_path, target_w=1920, target_h=1080, face_enhance=is_face, force=True)
                if not s.image.meta:
                    s.image.meta = {}
                s.image.meta.update({
                    "enhanced": True,
                    "upscaled": True,
                    "enhancement": meta,
                    "width": 1920,
                    "height": 1080,
                    "original_width": meta.get("original_size", (orig_w, orig_h))[0],
                    "original_height": meta.get("original_size", (orig_w, orig_h))[1],
                })
                if not s.meta:
                    s.meta = {}
                s.meta["enhanced"] = True
                s.meta["upscaled"] = True
                s.meta["enhancement"] = meta
                p.clear_clips_cache(s.scene_id)
                upscaled_scenes.append(s.scene_id)
            except Exception as e:
                log.warning("Failed to upscale scene %d: %s", s.scene_id, e)

    if upscaled_scenes:
        p.save_scenes()
        p.save()

    return {"status": "ok", "project_id": project_id, "upscaled_scenes": upscaled_scenes, "count": len(upscaled_scenes)}


@app.post("/api/projects/{project_id}/scenes/{scene_id}/regenerate_voice")
def regenerate_scene_voice(project_id: str, scene_id: int, req_body: Optional[RegenVoiceRequest] = None):
    p = get_project(project_id)
    s = p.scene(scene_id)
    if not s:
        raise HTTPException(status_code=404, detail=f"Scene {scene_id} not found")
    cfg = p.settings

    # If new narration text is supplied, update it first so new speech matches!
    if req_body and req_body.narration is not None and req_body.narration.strip():
        s.narration = req_body.narration.strip()
    chosen_profile = (req_body.voice_profile if req_body and req_body.voice_profile else None) or s.voice_profile or p.data.settings.get("voice_profile") or cfg.get("voice", {}).get("profile", "default_local")
    s.voice_profile = chosen_profile
    profile = load_profile(chosen_profile)
    audio_path = p.path("audio", f"{s.tag}.wav")

    try:
        ensure_initial_voice_take(p, scene_id)
    except Exception as ex:
        log.debug("ensure_initial_voice_take note: %s", ex)

    existing_audio_meta = dict(s.audio.meta or {})
    prev_audio_takes = list(existing_audio_meta.get("takes", []))

    prof_prov = profile.get("provider")
    stage_voice_prov = p.data.settings.get("stage_models", {}).get("voice") or cfg.get("stage_models", {}).get("voice")
    prov_override = prof_prov if prof_prov in ("bluemagpie", "cosyvoice", "moss_tts", "ming_tts", "elevenlabs", "voai", "edge", "sapi", "http_clone") else (stage_voice_prov or prof_prov)

    meta = synthesize(s.narration, profile, audio_path, cfg, provider_override=prov_override)
    merged_audio_meta = dict(existing_audio_meta)
    merged_audio_meta.update(meta)
    merged_audio_meta["voice"] = chosen_profile
    merged_audio_meta["takes"] = prev_audio_takes
    s.audio.status = Status.COMPLETED
    s.audio.path = p.rel(audio_path)
    s.audio.meta = merged_audio_meta
    s.audio_duration = meta.get("duration", 0.0)
    if s.audio.meta:
        s.audio.meta.pop("text_outdated", None)
    p.save_scenes()
    try:
        record_scene_voice_take(p, scene_id, p.rel(audio_path), chosen_profile)
    except Exception as ex:
        log.warning("Could not record scene voice take: %s", ex)

    # Immediately refresh project subtitles with new words and audio timings
    try:
        get_pipeline(p)._run_subtitles()
    except Exception as ex:
        log.warning("Could not auto-refresh subtitles after voice regen: %s", ex)

    p.set_stage("render", Status.PENDING)
    return {
        "status": "regenerated",
        "scene_id": scene_id,
        "narration": s.narration,
        "audio_duration": s.audio_duration,
        "audio_url": f"/media/{project_id}/{s.audio.path}",
        "meta": s.audio.meta,
        "scene": s.model_dump(mode="json")
    }


# ---------------- Save Configuration Without Re-rendering Endpoints ----------------
class SaveVoiceConfigRequest(BaseModel):
    voice_profile: str
    tts_provider: Optional[str] = None
    scope: str = "all"  # "all", "mismatched", or "custom"
    scene_ids: Optional[list[int]] = None


@app.post("/api/projects/{project_id}/save_voice_config")
def save_voice_config_endpoint(project_id: str, req: SaveVoiceConfigRequest):
    if not (PROJECTS_DIR / project_id).exists():
        raise HTTPException(status_code=404, detail="Project not found")
    p = get_project(project_id)
    vp = req.voice_profile.strip()
    tts_prov = req.tts_provider
    if not tts_prov:
        try:
            vp_obj = load_profile(vp)
            if vp_obj and vp_obj.get("provider"):
                tts_prov = vp_obj["provider"]
        except Exception:
            pass

    p.data.settings["voice_profile"] = vp
    p.data.settings.setdefault("voice", {})["profile"] = vp
    if tts_prov:
        p.data.settings.setdefault("stage_models", {})["voice"] = tts_prov
        p.data.settings.setdefault("voice", {})["provider"] = tts_prov

    scenes = p.scenes
    target_ids = set(req.scene_ids) if (req.scope == "custom" and req.scene_ids) else None
    for sc in scenes:
        if target_ids is None or sc.scene_id in target_ids:
            if sc.voice_profile != vp:
                sc.voice_profile = vp
                sc.audio.status = Status.PENDING
    p.set_scenes(scenes)
    p.set_stage("voice", Status.PENDING)
    p.set_stage("render", Status.PENDING)
    p.save()
    return {
        "status": "saved",
        "project_id": p.id,
        "voice_profile": vp,
        "tts_provider": tts_prov,
        "message": f"Voice profile saved as '{vp}'."
    }


class SaveOverlayConfigRequest(BaseModel):
    callout_style: Optional[str] = None
    motion_graphics_callouts: Optional[bool] = None
    subtitle_style: Optional[str] = None
    subtitle_font: Optional[str] = None
    remotion_theme: Optional[str] = None
    overlay_config: Optional[dict[str, Any]] = None


@app.post("/api/projects/{project_id}/save_overlay_config")
def save_overlay_config_endpoint(project_id: str, req: SaveOverlayConfigRequest):
    if not (PROJECTS_DIR / project_id).exists():
        raise HTTPException(status_code=404, detail="Project not found")
    p = get_project(project_id)
    sub_s = p.data.settings.setdefault("subtitles", {})
    if req.callout_style is not None:
        sub_s["callout_style"] = str(req.callout_style)
        p.data.settings["callout_style"] = str(req.callout_style)
    if req.motion_graphics_callouts is not None:
        val = bool(req.motion_graphics_callouts)
        sub_s["motion_graphics_callouts"] = val
        sub_s["callouts_enabled"] = val
        p.data.settings["motion_callouts"] = val
    if req.subtitle_style is not None and str(req.subtitle_style).strip():
        sub_s["style"] = str(req.subtitle_style).strip()
    if req.subtitle_font is not None and str(req.subtitle_font).strip():
        sub_s["font"] = str(req.subtitle_font).strip()
    if req.remotion_theme is not None and str(req.remotion_theme).strip():
        rem = p.data.settings.setdefault("remotion", {})
        rem["theme"] = str(req.remotion_theme).strip()
        p.data.settings["remotion_theme"] = str(req.remotion_theme).strip()
    if req.overlay_config is not None:
        sub_s["overlay"] = dict(req.overlay_config)
        p.data.settings["overlay_config"] = dict(req.overlay_config)

    p.path("subtitles", "subtitles.srt").unlink(missing_ok=True)
    p.path("subtitles", "subtitles.ass").unlink(missing_ok=True)
    p.set_stage("subtitles", Status.PENDING)
    p.set_stage("render", Status.PENDING)
    p.save()
    return {
        "status": "saved",
        "project_id": p.id,
        "callout_style": req.callout_style,
        "message": "Overlay and subtitle configuration saved."
    }


class SaveAvatarConfigRequest(BaseModel):
    avatar_profile: Optional[str] = None
    engine: Optional[str] = None
    scene_ids: Optional[list[int]] = None
    voice_profile: Optional[str] = None
    voice_scope: Optional[str] = "all"


@app.post("/api/projects/{project_id}/save_avatar_config")
def save_avatar_config_endpoint(project_id: str, req: SaveAvatarConfigRequest):
    if not (PROJECTS_DIR / project_id).exists():
        raise HTTPException(status_code=404, detail="Project not found")
    p = get_project(project_id)

    if req.avatar_profile:
        p.data.settings["default_avatar"] = req.avatar_profile
        p.data.settings["avatar_enabled"] = True
    if req.engine:
        p.data.settings["avatar_engine"] = req.engine
        p.data.settings.setdefault("stage_models", {})["avatar_engine"] = req.engine

    has_voice_update = bool(req.voice_profile and req.voice_profile.strip() and req.voice_profile != "keep")
    if has_voice_update:
        vp = req.voice_profile.strip()
        p.data.settings["voice_profile"] = vp
        p.data.settings.setdefault("voice", {})["profile"] = vp
        try:
            vp_obj = load_profile(vp)
            if vp_obj and vp_obj.get("provider"):
                p.data.settings.setdefault("stage_models", {})["voice"] = vp_obj["provider"]
        except Exception:
            pass

    scenes = p.scenes
    target_ids = set(req.scene_ids) if req.scene_ids else None

    for sc in scenes:
        is_targeted_presenter = False
        if target_ids is not None:
            if sc.scene_id in target_ids:
                sc.is_presenter = True
                sc.visual_type = "talking_head"
                is_targeted_presenter = True
        else:
            if getattr(sc, "is_presenter", False) or sc.visual_type == "talking_head":
                is_targeted_presenter = True

        if is_targeted_presenter and req.avatar_profile:
            sc.avatar_profile = req.avatar_profile
            sc.animation.status = Status.PENDING

        if has_voice_update:
            if req.voice_scope == "all" or (req.voice_scope == "presenter" and is_targeted_presenter):
                sc.voice_profile = req.voice_profile.strip()
                sc.audio.status = Status.PENDING

    p.set_scenes(scenes)
    p.set_stage("animation", Status.PENDING)
    p.set_stage("render", Status.PENDING)
    p.save()
    return {
        "status": "saved",
        "project_id": p.id,
        "avatar_profile": req.avatar_profile,
        "engine": req.engine,
        "message": "Avatar presenter configuration saved."
    }


class RerenderVoiceAndVideoRequest(BaseModel):
    voice_profile: Optional[str] = None
    tts_provider: Optional[str] = None
    scope: str = "all"  # "all", "mismatched", or "custom"
    scene_ids: Optional[list[int]] = None


@app.post("/api/projects/{project_id}/rerender_voice_and_video")
def rerender_voice_and_video_endpoint(
    project_id: str,
    req: RerenderVoiceAndVideoRequest,
    background_tasks: BackgroundTasks,
):
    if not (PROJECTS_DIR / project_id).exists():
        raise HTTPException(status_code=404, detail="Project not found")
    p = get_project(project_id)

    def do_work(pipeline: Pipeline):
        pipeline.rerender_voice_and_video(
                voice_profile=req.voice_profile,
                tts_provider=req.tts_provider,
                scope=req.scope,
                scene_ids=req.scene_ids,
            )

    if not queue_pipeline_job(p, background_tasks, do_work):
        return {"status": "already_running"}
    return {
        "status": "started",
        "project_id": p.id,
        "voice_profile": req.voice_profile,
        "tts_provider": req.tts_provider,
        "scope": req.scope,
    }


# ---------------- Overlay Style Update & Video Re-render Endpoints ----------------
class RerenderOverlayAndVideoRequest(BaseModel):
    callout_style: Optional[str] = None
    motion_graphics_callouts: Optional[bool] = None
    subtitle_style: Optional[str] = None
    subtitle_font: Optional[str] = None
    font_size: Optional[int] = None
    font_size_scale: Optional[float] = None
    remotion_theme: Optional[str] = None
    overlay_config: Optional[dict[str, Any]] = None


@app.post("/api/projects/{project_id}/rerender_overlay_and_video")
@app.post("/api/projects/{project_id}/rerender_overlay_and_video/")
def rerender_overlay_and_video_endpoint(
    project_id: str,
    req: RerenderOverlayAndVideoRequest,
    background_tasks: BackgroundTasks,
):
    if not (PROJECTS_DIR / project_id).exists():
        raise HTTPException(status_code=404, detail="Project not found")
    p = get_project(project_id)

    def do_work(pipeline: Pipeline):
        pipeline.rerender_overlay_and_video(
            callout_style=req.callout_style,
            motion_graphics_callouts=req.motion_graphics_callouts,
            subtitle_style=req.subtitle_style,
            subtitle_font=req.subtitle_font,
            font_size=req.font_size,
            font_size_scale=req.font_size_scale,
            remotion_theme=req.remotion_theme,
            overlay_config=req.overlay_config,
        )

    if not queue_pipeline_job(p, background_tasks, do_work):
        return {"status": "already_running"}
    return {
        "status": "started",
        "project_id": p.id,
        "callout_style": req.callout_style,
        "motion_graphics_callouts": req.motion_graphics_callouts,
    }


# ---------------- End Message Scene (Thanks & Subscribe) Endpoints ----------------
class EndMessageConfigRequest(BaseModel):
    enabled: bool = True
    text: Optional[str] = None
    font: Optional[str] = None
    text_color: Optional[str] = None
    bg_color: Optional[str] = None
    font_size: Optional[int] = None
    style: Optional[str] = None
    accent_color: Optional[str] = None
    backdrop_image: Optional[str] = None
    recommended_project_id: Optional[str] = None
    phrase_index: Optional[int] = 0


@app.get("/api/end_message/backdrop")
def get_end_message_default_backdrop():
    from core.end_message import DEFAULT_BACKDROP_PATH
    if not DEFAULT_BACKDROP_PATH.is_file():
        raise HTTPException(status_code=404, detail="Default end message backdrop not found")
    return FileResponse(str(DEFAULT_BACKDROP_PATH), media_type="image/jpeg")


@app.get("/api/projects/{project_id}/end_message")
def get_project_end_message_endpoint(project_id: str):
    if not (PROJECTS_DIR / project_id).exists():
        raise HTTPException(status_code=404, detail="Project not found")
    p = get_project(project_id)
    from core.end_message import (
        DEFAULT_BACKDROP_PATH,
        END_MESSAGE_FONT_PRESETS,
        get_end_message_config,
        list_recommended_video_candidates,
        load_end_message_audio_meta,
        resolve_end_message_assets,
        resolve_project_tts_profile,
        should_use_mp4_append_mode,
    )
    cfg = get_end_message_config(p)
    voice_name, _, provider = resolve_project_tts_profile(p)
    wav_path = p.path("audio", "end_message.wav")
    audio_meta = load_end_message_audio_meta(p)
    assets = resolve_end_message_assets(p, cfg)
    rec = assets["recommended_video"]
    ch = assets["channel"]
    candidates = list_recommended_video_candidates(exclude_project_id=p.id)
    return {
        "project_id": p.id,
        "end_message": cfg,
        "voice_profile": voice_name,
        "tts_provider": provider,
        "audio_ready": bool(wav_path.is_file() and wav_path.stat().st_size > 1000),
        "audio_duration": float(audio_meta.get("duration") or 0.0),
        "fonts": END_MESSAGE_FONT_PRESETS,
        "backdrop_ready": bool(assets["backdrop_path"] and Path(assets["backdrop_path"]).is_file()) or DEFAULT_BACKDROP_PATH.is_file(),
        "use_mp4_append_mode": should_use_mp4_append_mode(p),
        "applied_info": p.data.outputs.get("end_message_applied"),
        "assets": {
            "backdrop_ready": bool(assets["backdrop_path"]),
            "recommended_video": {
                "project_id": rec.get("project_id", ""),
                "title": rec.get("title", ""),
                "youtube_url": rec.get("youtube_url", ""),
                "has_thumbnail": bool(rec.get("thumbnail_path")),
            },
            "channel": {
                "title": ch.get("title", ""),
                "handle": ch.get("handle", ""),
                "subscribe_url": ch.get("subscribe_url", ""),
                "has_avatar": bool(ch.get("avatar_path")),
            },
        },
        "candidates": [
            {
                "project_id": c["project_id"],
                "title": c["title"],
                "youtube_url": c["youtube_url"],
                "has_youtube": bool(c.get("youtube_video_id")),
            }
            for c in candidates
        ],
    }


@app.post("/api/projects/{project_id}/end_message/preview")
def preview_project_end_message_endpoint(project_id: str, req: EndMessageConfigRequest):
    if not (PROJECTS_DIR / project_id).exists():
        raise HTTPException(status_code=404, detail="Project not found")
    p = get_project(project_id)
    import io
    from fastapi.responses import Response
    from core.end_message import (
        normalize_end_message_config,
        resolve_end_message_assets,
        split_end_message_phrases,
    )
    from rendering.ken_burns import render_end_message_frame

    existing = dict(p.data.settings.get("end_message") or {})
    existing["enabled"] = bool(req.enabled)
    if req.text is not None:
        existing["text"] = req.text
    if req.font is not None and str(req.font).strip():
        existing["font"] = str(req.font).strip()
    if req.text_color is not None and str(req.text_color).strip():
        existing["text_color"] = str(req.text_color).strip()
    if req.bg_color is not None and str(req.bg_color).strip():
        existing["bg_color"] = str(req.bg_color).strip()
    if req.accent_color is not None and str(req.accent_color).strip():
        existing["accent_color"] = str(req.accent_color).strip()
    if req.style is not None and str(req.style).strip():
        existing["style"] = str(req.style).strip()
    if req.backdrop_image is not None:
        existing["backdrop_image"] = str(req.backdrop_image).strip()
    if req.recommended_project_id is not None:
        existing["recommended_project_id"] = str(req.recommended_project_id).strip()
    if req.font_size is not None:
        existing["font_size"] = int(req.font_size)

    lang = (p.data.settings.get("video") or {}).get("language")
    cfg = normalize_end_message_config(existing, language=lang)
    assets = resolve_end_message_assets(p, cfg)
    phrases = split_end_message_phrases(cfg["text"])
    p_idx = int(req.phrase_index or 0)
    if phrases:
        p_idx = max(0, min(len(phrases), p_idx))

    # Match project orientation (9:16 portrait vs 16:9 landscape)
    aspect = str((p.data.settings.get("aspect_ratio") or (p.data.settings.get("video") or {}).get("aspect_ratio") or "16:9")).strip()
    if aspect == "9:16":
        pw, ph = 540, 960
    else:
        pw, ph = 960, 540

    img = render_end_message_frame(
        text=cfg["text"],
        width=pw,
        height=ph,
        phrase_index=p_idx,
        phrases=phrases,
        font_name=cfg["font"],
        text_color=cfg["text_color"],
        bg_color=cfg["bg_color"],
        accent_color=cfg["accent_color"],
        font_size=int(cfg["font_size"]),
        style=cfg["style"],
        backdrop_image=assets["backdrop_path"],
        recommended_video=assets["recommended_video"],
        channel_info=assets["channel"],
    )
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return Response(content=buf.getvalue(), media_type="image/png")


@app.post("/api/projects/{project_id}/save_end_message_config")
def save_end_message_config_endpoint(project_id: str, req: EndMessageConfigRequest):
    if not (PROJECTS_DIR / project_id).exists():
        raise HTTPException(status_code=404, detail="Project not found")
    p = get_project(project_id)
    from core.end_message import normalize_end_message_config

    existing = dict(p.data.settings.get("end_message") or {})
    existing["enabled"] = bool(req.enabled)
    if req.text is not None:
        existing["text"] = req.text
    if req.font is not None and str(req.font).strip():
        existing["font"] = str(req.font).strip()
    if req.text_color is not None and str(req.text_color).strip():
        existing["text_color"] = str(req.text_color).strip()
    if req.bg_color is not None and str(req.bg_color).strip():
        existing["bg_color"] = str(req.bg_color).strip()
    if req.accent_color is not None and str(req.accent_color).strip():
        existing["accent_color"] = str(req.accent_color).strip()
    if req.style is not None and str(req.style).strip():
        existing["style"] = str(req.style).strip()
    if req.backdrop_image is not None:
        existing["backdrop_image"] = str(req.backdrop_image).strip()
    if req.recommended_project_id is not None:
        existing["recommended_project_id"] = str(req.recommended_project_id).strip()
    if req.font_size is not None:
        existing["font_size"] = int(req.font_size)

    lang = (p.data.settings.get("video") or {}).get("language")
    normalized = normalize_end_message_config(existing, language=lang)
    p.data.settings["end_message"] = normalized

    p.path("subtitles", "subtitles.srt").unlink(missing_ok=True)
    p.path("subtitles", "subtitles.ass").unlink(missing_ok=True)
    p.set_stage("subtitles", Status.PENDING)
    p.set_stage("render", Status.PENDING)
    p.save()
    return {
        "status": "saved",
        "project_id": p.id,
        "end_message": normalized,
        "message": "End message configuration saved.",
    }


@app.post("/api/projects/{project_id}/rerender_end_message_and_video")
@app.post("/api/projects/{project_id}/rerender_end_message_and_video/")
def rerender_end_message_and_video_endpoint(
    project_id: str,
    req: EndMessageConfigRequest,
    background_tasks: BackgroundTasks,
):
    if not (PROJECTS_DIR / project_id).exists():
        raise HTTPException(status_code=404, detail="Project not found")
    p = get_project(project_id)
    from core.end_message import normalize_end_message_config

    preview_cfg = normalize_end_message_config(
        {
            **(p.data.settings.get("end_message") or {}),
            "enabled": bool(req.enabled),
            **({"text": req.text} if req.text is not None else {}),
            **({"font": req.font} if req.font is not None else {}),
            **({"text_color": req.text_color} if req.text_color is not None else {}),
            **({"bg_color": req.bg_color} if req.bg_color is not None else {}),
            **({"accent_color": req.accent_color} if req.accent_color is not None else {}),
            **({"style": req.style} if req.style is not None else {}),
            **({"backdrop_image": req.backdrop_image} if req.backdrop_image is not None else {}),
            **({"recommended_project_id": req.recommended_project_id} if req.recommended_project_id is not None else {}),
            **({"font_size": req.font_size} if req.font_size is not None else {}),
        },
        language=(p.data.settings.get("video") or {}).get("language"),
    )

    def do_work(pipeline: Pipeline):
        pipeline.rerender_end_message_and_video(
            enabled=req.enabled,
            text=req.text,
            font=req.font,
            text_color=req.text_color,
            bg_color=req.bg_color,
            font_size=req.font_size,
            style=req.style,
            accent_color=req.accent_color,
            backdrop_image=req.backdrop_image,
            recommended_project_id=req.recommended_project_id,
        )

    if not queue_pipeline_job(p, background_tasks, do_work):
        return {"status": "already_running"}
    return {
        "status": "started",
        "project_id": p.id,
        "end_message": preview_cfg,
    }


# ---------------- Human Avatar Replacement & Video Update Endpoints ----------------
class RerenderAvatarClipsRequest(BaseModel):
    avatar_profile: Optional[str] = None
    engine: Optional[str] = None
    scene_ids: Optional[list[int]] = None
    voice_profile: Optional[str] = None
    voice_scope: Optional[str] = "all" 


@app.post("/api/projects/{project_id}/rerender_avatar_clips")
def rerender_avatar_clips_endpoint(
    project_id: str,
    req: RerenderAvatarClipsRequest,
    background_tasks: BackgroundTasks,
):
    if not (PROJECTS_DIR / project_id).exists():
        raise HTTPException(status_code=404, detail="Project not found")
    p = get_project(project_id)

    def do_work(pipeline: Pipeline):
        pipeline.rerender_avatar_clips_and_video(
                avatar_profile=req.avatar_profile,
                scene_ids=req.scene_ids,
                engine=req.engine,
                voice_profile=req.voice_profile,
                voice_scope=req.voice_scope or "all",
            )

    if not queue_pipeline_job(p, background_tasks, do_work):
        return {"status": "already_running"}
    return {
        "status": "started",
        "project_id": p.id,
        "avatar_profile": req.avatar_profile,
        "engine": req.engine,
        "scene_ids": req.scene_ids,
        "voice_profile": req.voice_profile,
        "voice_scope": req.voice_scope,
    }


@app.post("/api/projects/{project_id}/scenes/{scene_id}/upload_avatar_clip")
async def upload_scene_avatar_clip(
    project_id: str,
    scene_id: int,
    file: UploadFile = File(...),
    update_video: bool = Form(True),
    background_tasks: BackgroundTasks = None,
):
    p = get_project(project_id)
    try:
        s = p.scene(scene_id)
    except KeyError:
        s = None
    if not s:
        raise HTTPException(status_code=404, detail="Scene not found")

    from providers.stock_client import format_stock_image, format_stock_video
    from rendering.ffmpeg_utils import run_ffmpeg

    tmp_upload = p.path("temp", f"upload_{s.tag}_{int(time.time())}.mp4")
    tmp_upload.parent.mkdir(parents=True, exist_ok=True)
    with open(tmp_upload, "wb") as f:
        content_bytes = await file.read()
        f.write(content_bytes)

    out_clip = p.path("animation", f"{s.tag}.mp4")
    format_stock_video(tmp_upload, out_clip, target_w=1920, target_h=1080, fps=30)
    try:
        tmp_upload.unlink()
    except Exception:
        pass

    out_img = p.path("images", f"{s.tag}.png")
    tmp_png = p.path("temp", f"{s.tag}_poster_tmp.png")
    try:
        run_ffmpeg(["-ss", "0.5", "-i", str(out_clip), "-vframes", "1", "-q:v", "2", "-y", str(tmp_png)])
        format_stock_image(tmp_png, out_img, target_w=1920, target_h=1080)
        s.image.status = Status.COMPLETED
        s.image.path = p.rel(out_img)
    except Exception as ex:
        log.warning("Poster frame extraction note: %s", ex)
    finally:
        if tmp_png.exists():
            try:
                tmp_png.unlink()
            except Exception:
                pass

    s.is_presenter = True
    s.visual_type = "talking_head"
    s.animation.status = Status.COMPLETED
    s.animation.path = p.rel(out_clip)
    s.animation.meta = {"provider": "custom_upload", "filename": file.filename}
    s.animation.error = None
    s.ai_video = True
    p.save_scenes()
    p.set_stage("render", Status.PENDING)

    video_updating = False
    if update_video:
        def do_render(pipeline: Pipeline):
            pipeline.ensure_consistent_project_voice()
            pipeline._run_render()
            p.data.activity = f"Scene {scene_id} avatar clip updated & 1080p video refreshed!"

        video_updating = queue_pipeline_job(p, background_tasks, do_render)

    return {
        "status": "ok",
        "scene_id": scene_id,
        "clip_url": f"/media/{project_id}/{s.animation.path}",
        "image_url": f"/media/{project_id}/{s.image.path}",
        "video_updating": video_updating
    }


@app.post("/api/projects/{project_id}/scenes/{scene_id}/rerender_avatar_clip")
def rerender_single_scene_avatar_clip(
    project_id: str,
    scene_id: int,
    avatar_profile: Optional[str] = None,
    engine: Optional[str] = None,
    voice_profile: Optional[str] = None,
    update_video: bool = True,
    background_tasks: BackgroundTasks = None,
):
    p = get_project(project_id)
    try:
        s = p.scene(scene_id)
    except KeyError:
        s = None
    if not s:
        raise HTTPException(status_code=404, detail="Scene not found")

    def do_work(pipeline: Pipeline):
        pipeline.rerender_avatar_clips_and_video(
                avatar_profile=avatar_profile,
                scene_ids=[scene_id],
                engine=engine,
                voice_profile=voice_profile,
                voice_scope="presenter",
            )

    if not queue_pipeline_job(p, background_tasks, do_work):
        return {"status": "already_running"}

    return {"status": "started", "scene_id": scene_id, "avatar_profile": avatar_profile}


# ---------------- Stock Footage & Photos ----------------
@app.get("/api/stock/search")
def search_stock_endpoint(
    q: str,
    type: str = "all",
    source: str = "auto",
    limit: int = 18
):
    from providers.stock_client import search_stock_media
    try:
        results = search_stock_media(query=q, media_type=type, source=source, limit=limit)
        return {"query": q, "count": len(results), "results": results}
    except Exception as e:
        log.error("Stock media search failed for query '%s': %s", q, e)
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/projects/{project_id}/scenes/{scene_id}/apply-stock")
def apply_stock_media(project_id: str, scene_id: int, req: ApplyStockMediaRequest):
    import tempfile
    from rendering.ffmpeg_utils import run_ffmpeg
    from providers.stock_client import download_media_file, format_stock_image, format_stock_video

    p = get_project(project_id)
    try:
        s = p.scene(scene_id)
    except KeyError:
        s = None
    if not s:
        raise HTTPException(status_code=404, detail="Scene not found")

    is_video = (req.media_type == "video")
    suffix = ".mp4" if is_video else ".tmp"

    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp_path = Path(tmp.name)

    try:
        download_media_file(req.media_url, tmp_path)
        img_path = p.path("images", f"{s.tag}.png")

        if is_video:
            out_clip = p.path("animation", f"{s.tag}.mp4")
            format_stock_video(tmp_path, out_clip, fps=30)

            # Extract poster thumbnail frame for scene card UI
            try:
                run_ffmpeg(["-i", str(out_clip), "-vframes", "1", "-q:v", "2", "-y", str(img_path)])
            except Exception as e:
                log.warning("Could not extract poster frame from stock video: %s", e)

            s.animation.status = Status.COMPLETED
            s.animation.path = p.rel(out_clip)
            s.animation.meta = {
                "provider": "stock_video",
                "source": req.source,
                "title": req.title,
                "author": req.author,
                "license": req.license,
                "media_url": req.media_url,
                "is_stock": True,
            }
            s.animation.error = None
            s.ai_video = True

            if img_path.exists():
                s.image.status = Status.COMPLETED
                s.image.path = p.rel(img_path)
                s.image.error = None
        else:
            format_stock_image(tmp_path, img_path, target_w=1920, target_h=1080)
            s.image.status = Status.COMPLETED
            s.image.path = p.rel(img_path)
            s.image.error = None
            s.image.meta = {
                "provider": "stock",
                "source": req.source,
                "title": req.title,
                "author": req.author,
                "license": req.license,
                "media_url": req.media_url,
                "is_stock": True,
            }
            try:
                record_scene_image_take(p, scene_id, p.rel(img_path), f"Stock ({req.source})", req.title or s.prompt or "", "stock")
            except Exception as ex:
                log.debug("Record image take note: %s", ex)

        p.save_scenes()
        p.set_stage("render", Status.PENDING)
        return {"status": "applied", "media_type": req.media_type, "scene": s.model_dump(mode="json")}
    except Exception as e:
        log.error("Failed to apply stock media to scene %d: %s", scene_id, e)
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except Exception:
                pass


# ---------------- Batch Quick Stock Replacement ----------------
class BatchQuickStockRequest(BaseModel):
    scope: str = "all"  # "all" | "matched_only"
    source: str = "auto"  # "auto" | "wikimedia" | "youtube"


batch_quick_stock_state: dict[str, Any] = {
    "is_running": False,
    "project_id": None,
    "scope": "all",
    "current_index": 0,
    "total_scenes": 0,
    "current_scene_id": None,
    "current_target": "",
    "current_source": "",
    "replaced_count": 0,
    "percent": 0,
    "status": "idle",  # "idle" | "running" | "completed" | "error"
    "message": "",
    "errors": [],
    "updated_at": 0.0,
}


def run_batch_quick_stock_job(project_id: str, scope: str = "all", source: str = "auto"):
    """Background worker for batch Quick Stock replacement."""
    global batch_quick_stock_state
    import tempfile
    from agents.scene_planner import detect_real_world_footage_target
    from providers.stock_client import search_stock_media, download_media_file, format_stock_image, extract_stock_search_keywords
    from providers.youtube_snippet_client import search_youtube_videos, download_youtube_thumbnail
    from core.models import Status

    p = get_project(project_id)
    cfg = p.settings
    auto_mode = cfg.get("images", {}).get("auto_stock_mode", "balanced")
    w = int(cfg.get("video", {}).get("width") or cfg.get("images", {}).get("width") or 1920)
    h = int(cfg.get("video", {}).get("height") or cfg.get("images", {}).get("height") or 1080)

    scenes = p.active_scenes()
    total = len(scenes)

    batch_quick_stock_state.update({
        "is_running": True,
        "project_id": project_id,
        "scope": scope,
        "current_index": 0,
        "total_scenes": total,
        "current_scene_id": None,
        "current_target": "",
        "current_source": "",
        "replaced_count": 0,
        "percent": 0,
        "status": "running",
        "message": f"準備分析全片 {total} 個鏡頭...",
        "errors": [],
        "updated_at": time.time(),
    })

    replaced_count = 0
    errors: list[str] = []
    query_cache: dict[str, Any] = {}
    used_stock_keys: set[str] = set()

    # Pre-populate with stock media from scenes that will not be touched in this run
    for existing_s in scenes:
        meta = (existing_s.image and existing_s.image.meta) or {}
        if meta.get("is_stock") or meta.get("provider") == "stock":
            auto_kw, _ = detect_real_world_footage_target(existing_s.narration, existing_s.visual_description, mode=auto_mode)
            if not existing_s.search_keyword and not auto_kw:
                if meta.get("media_url"): used_stock_keys.add(meta["media_url"])
                if meta.get("title"): used_stock_keys.add(meta["title"])
                if meta.get("video_id"): used_stock_keys.add(meta["video_id"])

    try:
        for i, s in enumerate(scenes):
            from core.base_pipeline import is_avatar_overlapping_scene
            if is_avatar_overlapping_scene(p, s, i, scenes):
                batch_quick_stock_state["current_index"] = i + 1
                batch_quick_stock_state["percent"] = round(((i + 1) / total) * 100)
                continue

            target_kw = s.search_keyword
            pref_src = s.media_source or "wikimedia"
            if not target_kw:
                auto_kw, auto_src = detect_real_world_footage_target(s.narration, s.visual_description, mode=auto_mode, topic=p.data.topic or "")
                if auto_kw:
                    target_kw = auto_kw
                    pref_src = auto_src

            # Only replace scenes with verified real-world entities, tech hardware, or user keywords.
            # Never force stock searches on narrative scenes, character portraits, or abstract hooks!
            if not target_kw:
                batch_quick_stock_state["current_index"] = i + 1
                batch_quick_stock_state["percent"] = round(((i + 1) / total) * 100)
                continue

            batch_quick_stock_state.update({
                "current_index": i + 1,
                "current_scene_id": s.scene_id,
                "current_target": target_kw,
                "current_source": pref_src,
                "percent": round(((i + 1) / total) * 100),
                "message": f"鏡頭 #{s.scene_id} ({i+1}/{total})：正在抓取「{target_kw}」...",
                "updated_at": time.time(),
            })
            p.activity(f"Quick Stock [{i+1}/{total}]: Sourcing '{target_kw}'...")
            img_path = p.path("images", f"{s.tag}.png")
            downloaded = False
            meta_info: dict[str, Any] = {}

            # 1. If preferred source is youtube_snippet, try YouTube first
            if (pref_src == "youtube_snippet" or source == "youtube") and target_kw:
                try:
                    cache_key = f"yt:{target_kw}"
                    vids = query_cache.get(cache_key)
                    if vids is None:
                        vids = search_youtube_videos(target_kw, limit=5)
                        query_cache[cache_key] = vids
                    if vids:
                        unused_vids = [
                            v for v in vids
                            if v.get("id") not in used_stock_keys and v.get("title") not in used_stock_keys and v.get("url") not in used_stock_keys
                        ]
                        if unused_vids:
                            vid = unused_vids[0]
                            download_youtube_thumbnail(vid["id"], img_path, target_w=w, target_h=h)
                            meta_info = {
                                "provider": "stock",
                                "source": "YouTube Snippet",
                                "title": vid.get("title"),
                                "video_id": vid.get("id"),
                                "channel": vid.get("channel"),
                                "url": vid.get("url"),
                                "is_stock": True,
                            }
                            if vid.get("id"): used_stock_keys.add(vid["id"])
                            if vid.get("title"): used_stock_keys.add(vid["title"])
                            if vid.get("url"): used_stock_keys.add(vid["url"])
                            downloaded = True
                except Exception as ey:
                    log.warning("Batch quick stock: YouTube thumbnail failed for '%s': %s", target_kw, ey)

            # 2. If not downloaded yet, search Wikimedia / Pexels / Pixabay
            if not downloaded:
                try:
                    stock_src = source if source in ("wikimedia", "pexels", "pixabay", "pinterest") else "auto"
                    cache_key = f"stock:{stock_src}:{target_kw}"
                    results = query_cache.get(cache_key)
                    if results is None:
                        results = search_stock_media(query=target_kw, media_type="image", source=stock_src, limit=15)
                        if not results and s.visual_description:
                            results = search_stock_media(query=s.visual_description[:80], media_type="image", source=stock_src, limit=15)
                        if not results:
                            results = search_stock_media(query="technology infrastructure modern", media_type="image", source="wikimedia", limit=5)
                        query_cache[cache_key] = results

                    if results:
                        # DEDUPLICATION: filter out stock photos already assigned to other scenes
                        unused_results = [
                            r for r in results
                            if r.get("media_url") not in used_stock_keys and r.get("title") not in used_stock_keys
                        ]
                        if unused_results:
                            chosen = unused_results[0]
                            with tempfile.NamedTemporaryFile(suffix=".tmp", delete=False) as tmp:
                                tmp_p = Path(tmp.name)
                            try:
                                download_media_file(chosen["media_url"], tmp_p)
                                format_stock_image(tmp_p, img_path, target_w=w, target_h=h)
                                meta_info = {
                                    "provider": "stock",
                                    "source": chosen.get("source", "Wikimedia"),
                                    "title": chosen.get("title"),
                                    "author": chosen.get("author"),
                                    "license": chosen.get("license"),
                                    "media_url": chosen.get("media_url"),
                                    "is_stock": True,
                                }
                                if chosen.get("media_url"): used_stock_keys.add(chosen["media_url"])
                                if chosen.get("title"): used_stock_keys.add(chosen["title"])
                                downloaded = True
                            finally:
                                if tmp_p.exists():
                                    try:
                                        tmp_p.unlink()
                                    except Exception:
                                        pass
                        else:
                            # All stock candidates for this query are already used! Fall back to AI generation
                            log.info("Batch quick stock: All stock candidates for '%s' already used. Preserving / generating AI visual for Scene #%d.", target_kw, s.scene_id)
                            takes = (s.image and s.image.meta and s.image.meta.get("takes")) or []
                            ai_takes = [t for t in takes if t.get("style") != "stock" and not str(t.get("model", "")).startswith("Quick Stock")]
                            if ai_takes:
                                switch_scene_image_take(p, s.scene_id, ai_takes[0]["take"])
                                log.info("Batch quick stock: Switched Scene #%d back to AI Take #%d.", s.scene_id, ai_takes[0]["take"])
                            else:
                                try:
                                    ai_model_name = p.settings.get("stage_models", {}).get("images") or "nano-banana-2.1"
                                    ai_prov = get_image_provider(ai_model_name, p.settings)
                                    if ai_prov.available()[0]:
                                        ai_req = ImageRequest(
                                            prompt=s.prompt or s.visual_description,
                                            negative=s.negative_prompt or "",
                                            seed=s.seed or random.randint(1, 999999),
                                            width=w, height=h,
                                            output=img_path,
                                            extra={"description": s.visual_description}
                                        )
                                        ai_meta = ai_prov.generate(ai_req)
                                        s.image.status = Status.COMPLETED
                                        s.image.path = p.rel(img_path)
                                        merged = dict(s.image.meta or {})
                                        merged.update(ai_meta)
                                        merged["is_stock"] = False
                                        s.image.meta = merged
                                        record_scene_image_take(p, s.scene_id, p.rel(img_path), ai_model_name, s.prompt or "", "ai")
                                        p.save_scenes()
                                except Exception as e_gen:
                                    log.warning("Batch quick stock: Fallback AI generation failed for Scene #%d: %s", s.scene_id, e_gen)
                except Exception as es:
                    log.warning("Batch quick stock: Stock search failed for '%s': %s", target_kw, es)
                    errors.append(f"Scene #{s.scene_id}: {es}")

            if downloaded:
                s.image.status = Status.COMPLETED
                s.image.path = p.rel(img_path)
                s.image.error = None
                merged_meta = dict(s.image.meta or {})
                merged_meta.update(meta_info)
                s.image.meta = merged_meta
                try:
                    record_scene_image_take(
                        p, s.scene_id, p.rel(img_path),
                        f"Quick Stock ({meta_info.get('source', 'Stock')})",
                        target_kw, "stock"
                    )
                except Exception as ex:
                    log.debug("record_scene_image_take note: %s", ex)
                replaced_count += 1
                batch_quick_stock_state["replaced_count"] = replaced_count
                p.save_scenes()

        p.save_scenes()
        p.set_stage("render", Status.PENDING)
        p.activity(f"Quick Stock complete: Replaced {replaced_count}/{total} images.")
        batch_quick_stock_state.update({
            "is_running": False,
            "status": "completed",
            "percent": 100,
            "replaced_count": replaced_count,
            "message": f"Quick Stock 完成！共替換 {replaced_count}/{total} 個鏡頭圖片。",
            "errors": errors,
            "updated_at": time.time(),
        })
    except Exception as exc:
        log.exception("Fatal error in run_batch_quick_stock_job: %s", exc)
        batch_quick_stock_state.update({
            "is_running": False,
            "status": "error",
            "message": f"Quick Stock 執行中斷: {str(exc)}",
            "updated_at": time.time(),
        })


@app.post("/api/projects/{project_id}/batch_quick_stock")
def batch_quick_stock_endpoint(project_id: str, req: BatchQuickStockRequest, background_tasks: BackgroundTasks):
    """Batch replace images with real-world Quick Stock footage & photos asynchronously in background."""
    global batch_quick_stock_state
    if batch_quick_stock_state.get("is_running") and batch_quick_stock_state.get("project_id") == project_id:
        return {
            "status": "already_running",
            "message": "Quick Stock 批次處理已在進行中，請稍候...",
            "state": batch_quick_stock_state
        }

    p = get_project(project_id)
    scenes = p.active_scenes()
    total = len(scenes)

    background_tasks.add_task(run_batch_quick_stock_job, project_id, req.scope, req.source)

    return {
        "status": "started",
        "message": "Quick Stock 批次處理已在背景啟動！",
        "project_id": project_id,
        "total": total,
        "scope": req.scope
    }


@app.get("/api/projects/{project_id}/batch_quick_stock/status")
def get_batch_quick_stock_status(project_id: str):
    """Get live progress of the batch quick stock background worker."""
    global batch_quick_stock_state
    return batch_quick_stock_state


# ---------------- YouTube Footage & Snippet Extraction ----------------
class YouTubeFootageRequest(BaseModel):
    query_or_url: str
    mode: str = "clip"  # "clip" (short 2-3s clip + screenshot) or "screenshot"
    start_sec: Optional[float] = None
    duration_sec: float = 3.0


@app.get("/api/youtube/search")
def search_youtube_endpoint(q: str = Query(..., description="Search query"), limit: int = Query(5, ge=1, le=10)):
    from providers.youtube_snippet_client import search_youtube_videos
    try:
        results = search_youtube_videos(query=q, limit=limit)
        return {"query": q, "results": results}
    except Exception as e:
        log.error("YouTube search endpoint failed for query '%s': %s", q, e)
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/projects/{project_id}/scenes/{scene_id}/youtube_footage")
def apply_youtube_footage(project_id: str, scene_id: int, req: YouTubeFootageRequest):
    p = get_project(project_id)
    s = p.scene(scene_id)
    if not s:
        raise HTTPException(status_code=404, detail=f"Scene {scene_id} not found")

    from providers.youtube_snippet_client import extract_youtube_snippet
    from core.versioning import record_scene_image_take

    as_clip = (req.mode == "clip")
    img_path = p.path("images", f"{s.tag}.png")
    clip_path = p.path("animation", f"{s.tag}.mp4") if as_clip else None
    dur = float(req.duration_sec or 3.0)

    try:
        res = extract_youtube_snippet(
            query_or_url=req.query_or_url,
            output_video_path=clip_path,
            output_image_path=img_path,
            duration_sec=dur,
            start_sec=req.start_sec,
            as_clip=as_clip
        )

        s.search_keyword = req.query_or_url
        s.media_source = res.get("media_source", "youtube_snippet" if as_clip else "youtube_screenshot")

        if img_path.exists():
            s.image.status = Status.COMPLETED
            s.image.path = p.rel(img_path)
            s.image.meta = {
                "provider": "youtube",
                "search_keyword": req.query_or_url,
                "video_id": res.get("video_id"),
                "title": res.get("title"),
                "url": res.get("url"),
                "media_source": s.media_source,
                "start_sec": res.get("start_sec"),
            }
            s.image.error = None
            try:
                record_scene_image_take(p, scene_id, p.rel(img_path), "YouTube Footage", res.get("title") or req.query_or_url, "youtube")
            except Exception as tk_err:
                log.debug("Record take note: %s", tk_err)

        if as_clip and clip_path and clip_path.exists():
            s.animation.status = Status.COMPLETED
            s.animation.path = p.rel(clip_path)
            s.animation.meta = {
                "provider": "youtube",
                "video_id": res.get("video_id"),
                "title": res.get("title"),
                "source_url": res.get("url"),
                "duration": dur,
                "start_sec": res.get("start_sec"),
            }
            s.animation.error = None
            s.ai_video = True

        p.save_scenes()
        p.set_stage("render", Status.PENDING)
        return {"status": "applied", "scene": s.model_dump(mode="json"), "footage": res}
    except Exception as e:
        log.error("Failed to extract YouTube footage for scene %d: %s", scene_id, e)
        raise HTTPException(status_code=500, detail=str(e))


# ---------------- Voice Management ----------------
@app.get("/api/voices")
def get_voices():
    return list_profiles()


def _extract_bluemagpie_centroid_if_needed(voice_name: str) -> None:
    """Extract 192-dim ECAPA speaker centroid for BlueMagpie-TTS voice profile to prevent gibberish."""
    try:
        clean_name = re.sub(r"[^a-zA-Z0-9_\-\u4e00-\u9fff]", "_", voice_name.strip())
        voice_dir = DATA_DIR / "voices" / clean_name
        ref_wav_p = voice_dir / "reference.wav"
        centroid_p = voice_dir / "speaker_centroid.pt"
        if ref_wav_p.exists():
            bm_py = ROOT / ".venv_bluemagpie" / "Scripts" / "python.exe"
            runner = bm_py if bm_py.exists() else Path(sys.executable)
            extract_script = ROOT / "scripts" / "extract_speaker_centroid.py"
            if extract_script.exists():
                res = subprocess.run(
                    [str(runner), str(extract_script), "--audio", str(ref_wav_p), "--out", str(centroid_p)],
                    capture_output=True,
                    text=True,
                    timeout=45,
                )
                if res.returncode == 0:
                    v_json_p = voice_dir / "voice.json"
                    if v_json_p.exists():
                        prof_data = json.loads(v_json_p.read_text(encoding="utf-8"))
                        prof_data["speaker_centroid"] = centroid_p.relative_to(ROOT).as_posix()
                        v_json_p.write_text(json.dumps(prof_data, indent=2), encoding="utf-8")
                    log.info("Centroid successfully extracted & linked for BlueMagpie profile '%s'", voice_name)
                else:
                    log.warning("Centroid extraction exit code %s for '%s': %s", res.returncode, voice_name, res.stderr)
    except Exception as e:
        log.warning("Centroid extraction exception for '%s': %s", voice_name, e)


@app.post("/api/voices")
async def create_voice(
    name: str = Form(...),
    display_name: str = Form(...),
    provider: str = Form("sapi"),
    voice: str = Form(""),
    voice_id: str = Form(""),
    model_id: str = Form("eleven_multilingual_v2"),
    voai_style: str = Form("預設"),
    pitch_shift: float = Form(0.0),
    breath_pause: float = Form(0.0),
    stability: float = Form(0.5),
    similarity_boost: float = Form(0.75),
    language: str = Form("English"),
    speech_rate: float = Form(1.0),
    is_default: bool = Form(False),
    reference_text: str = Form(""),
    reference_file: Optional[UploadFile] = File(None),
    cfg_value: Optional[float] = Form(2.8),
    inference_timesteps: Optional[int] = Form(18),
    chunk_sentences: Optional[bool] = Form(True),
    gender: Optional[str] = Form(None),
    age: Optional[str] = Form(None),
    moss_model: Optional[str] = Form(None),
    moss_language: Optional[str] = Form(None),
):
    ref_bytes = await reference_file.read() if reference_file else None
    data = {
        "display_name": display_name,
        "provider": provider,
        "voice": voice or voice_id,
        "voice_id": voice_id or voice,
        "model_id": model_id,
        "stability": stability,
        "similarity_boost": similarity_boost,
        "language": language,
        "speech_rate": speech_rate,
        "is_default": is_default,
    }
    if gender and gender.strip():
        g = gender.strip()
        data["gender"] = g
        data["gender_label"] = "女聲" if g == "female" else ("男聲" if g == "male" else g)
    if age and age.strip():
        try:
            num = float(age.strip())
            data["age"] = int(num) if num.is_integer() else num
        except Exception:
            data["age"] = age.strip()
    if reference_text.strip():
        data["reference_text"] = reference_text.strip()
    if provider == "bluemagpie":
        data["cfg_value"] = float(cfg_value) if cfg_value is not None else 2.8
        data["inference_timesteps"] = int(inference_timesteps) if inference_timesteps is not None else 18
        data["chunk_sentences"] = bool(chunk_sentences) if chunk_sentences is not None else True
    if provider == "moss_tts":
        chosen_moss_model = (moss_model or "").strip() or (model_id if model_id and "MOSS" in model_id else "OpenMOSS-Team/MOSS-TTS-Local-Transformer-v1.5")
        data["moss_model"] = chosen_moss_model
        data["model_id"] = chosen_moss_model
        data["moss_language"] = (moss_language or "").strip() or "auto"
    if provider == "voai":
        data["speaker"] = voice_id or voice or "佑希"
        data["version"] = model_id or "Sota+"
        data["voai_style"] = voai_style or "預設"
        data["pitch_shift"] = pitch_shift
        data["breath_pause"] = breath_pause
    if provider == "edge":
        chosen_edge_voice = voice or voice_id or "zh-TW-HsiaoChenNeural"
        data["voice"] = chosen_edge_voice
        data["voice_id"] = chosen_edge_voice
        data["model_id"] = chosen_edge_voice
        hz = int(round(float(pitch_shift or 0)))
        data["pitch_shift"] = hz
        data["pitch"] = f"{'+' if hz >= 0 else ''}{hz}Hz"
        data["gender"] = "male" if "YunJhe" in chosen_edge_voice or "WanLung" in chosen_edge_voice or "Yun" in chosen_edge_voice else "female" 
    if provider == "cosyvoice" and not ref_bytes:
        existing = DATA_DIR / "voices" / re.sub(r"[^a-zA-Z0-9_\-\u4e00-\u9fff]", "_", name.strip()) / "reference.wav"
        if not existing.exists():
            raise HTTPException(status_code=400, detail=f"{provider} needs a reference voice clip (3–15 s of clean speech)")
    prof = await asyncio.to_thread(
        save_profile,
        name,
        data,
        reference_wav=ref_bytes,
        ref_filename=reference_file.filename if reference_file else "ref.wav",
    )
    return prof


@app.post("/api/voices/sync_voai")
def sync_voai_voices():
    """Sync all official voice actors from VoAI Connect API (https://app.voai.ai/actors)."""
    from generators.voice_generator import sync_all_voai_voice_profiles
    try:
        profiles = sync_all_voai_voice_profiles(force=True)
        return {"status": "ok", "count": len(profiles), "profiles": profiles}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/voices/{name}/reference")
async def replace_voice_reference(
    name: str,
    reference_file: UploadFile = File(...),
    reference_text: str = Form(""),
    auto_transcribe: bool = Form(False),
):
    """Upload a new voice clip for an existing profile (customise the cloned voice)."""
    target_dir = DATA_DIR / "voices" / name
    if not (target_dir / "voice.json").exists():
        found = False
        for p in (DATA_DIR / "voices").iterdir():
            if p.is_dir() and p.name.lower() == name.lower() and (p / "voice.json").exists():
                name = p.name
                found = True
                break
        if not found:
            raise HTTPException(status_code=404, detail=f"Voice profile '{name}' not found")
    data: dict[str, Any] = {}
    if reference_text.strip():
        data["reference_text"] = reference_text.strip()
    ref_bytes = await reference_file.read()
    prof = await asyncio.to_thread(
        save_profile,
        name,
        data,
        reference_wav=ref_bytes,
        ref_filename=reference_file.filename or "ref.wav",
    )
    if auto_transcribe and not reference_text.strip():
        try:
            transcript = await asyncio.to_thread(_transcribe_reference, prof)
            prof = await asyncio.to_thread(save_profile, name, {"reference_text": transcript})
        except Exception as e:
            prof["transcribe_error"] = str(e)
    return prof


class VoiceProfileUpdate(BaseModel):
    display_name: Optional[str] = None
    provider: Optional[str] = None
    reference_text: Optional[str] = None
    speech_rate: Optional[float] = None
    language: Optional[str] = None
    is_default: Optional[bool] = None
    cosyvoice_mode: Optional[str] = None  # auto | zero_shot | cross_lingual
    cfg_value: Optional[float] = None
    inference_timesteps: Optional[int] = None
    chunk_sentences: Optional[bool] = None
    crossfade_ms: Optional[float] = None
    gender: Optional[str] = None
    gender_label: Optional[str] = None
    age: Optional[Union[int, float, str]] = None
    moss_model: Optional[str] = None
    moss_language: Optional[str] = None


@app.post("/api/voices/test")
def test_voice(req: VoiceTestRequest):
    vname = req.voice_name
    target_dir = DATA_DIR / "voices" / vname
    if not (target_dir / "voice.json").exists():
        for p in (DATA_DIR / "voices").iterdir():
            if p.is_dir() and p.name.lower() == vname.lower() and (p / "voice.json").exists():
                vname = p.name
                target_dir = p
                break
    prof = load_profile(vname)
    voice_dir = target_dir
    voice_dir.mkdir(parents=True, exist_ok=True)
    test_out = voice_dir / "test_sample.wav"

    # Return cached sample if available and not forced
    if test_out.exists() and test_out.stat().st_size > 0 and not req.force:
        return FileResponse(
            test_out,
            media_type="audio/wav",
            headers={"X-Sample-Cached": "true"}
        )

    cfg = load_settings()
    meta = synthesize(req.text, prof, test_out, cfg)
    return FileResponse(
        test_out,
        media_type="audio/wav",
        headers={"X-Sample-Cached": "false"}
    )


@app.get("/api/voices/{voice_name}/test_sample")
def get_voice_test_sample(voice_name: str):
    target_dir = DATA_DIR / "voices" / voice_name
    if not (target_dir / "voice.json").exists():
        for p in (DATA_DIR / "voices").iterdir():
            if p.is_dir() and p.name.lower() == voice_name.lower():
                voice_name = p.name
                target_dir = p
                break
    test_out = target_dir / "test_sample.wav"
    if not test_out.exists() or test_out.stat().st_size == 0:
        try:
            generate_voice_sample(voice_name)
        except Exception as e:
            log.warning("Auto-synthesizing voice sample for '%s' failed: %s", voice_name, e)
    if not test_out.exists() or test_out.stat().st_size == 0:
        raise HTTPException(status_code=404, detail="Test sample not found")
    return FileResponse(test_out, media_type="audio/wav")


@app.post("/api/voices/generate_missing_samples")
def generate_missing_voice_samples(provider: Optional[str] = "voai"):
    """Batch generate missing sample audio files for registered voice profiles."""
    try:
        res = batch_generate_missing_samples(provider=provider)
        return {"status": "ok", **res}
    except Exception as e:
        log.exception("Failed to batch generate missing voice samples: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/voices/{name}")
def get_voice_profile_detail(name: str):
    """Retrieve full detail for a single voice profile."""
    try:
        return load_profile(name)
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.post("/api/voices/{name}")
@app.put("/api/voices/{name}")
@app.patch("/api/voices/{name}")
def update_voice_profile(name: str, req: VoiceProfileUpdate):
    """Edit profile fields in place (keeps the provider and clip unless changed)."""
    # Case-insensitive directory lookup fallback
    target_dir = DATA_DIR / "voices" / name
    if not (target_dir / "voice.json").exists():
        found = False
        for p in (DATA_DIR / "voices").iterdir():
            if p.is_dir() and p.name.lower() == name.lower() and (p / "voice.json").exists():
                name = p.name
                found = True
                break
        if not found:
            raise HTTPException(status_code=404, detail=f"Voice profile '{name}' not found")
    changes = {k: v for k, v in req.model_dump().items() if v is not None}
    prof = save_profile(name, changes)
    if {"reference_text", "speech_rate", "provider", "cosyvoice_mode", "cfg_value", "inference_timesteps", "moss_model", "moss_language"} & changes.keys():
        (DATA_DIR / "voices" / name / "test_sample.wav").unlink(missing_ok=True)
    return prof


def _transcribe_reference(prof: dict) -> str:
    from providers.tts import CosyVoiceTTS
    ref = prof.get("reference_wav") or ""
    path = (ROOT / ref).resolve() if ref else None
    if not path or not path.exists():
        raise HTTPException(status_code=400, detail="Profile has no reference clip")
    lang = "zh" if "chinese" in (prof.get("language") or "").lower() or "中文" in (prof.get("language") or "") else \
        ("en" if (prof.get("language") or "").lower().startswith("en") else "zh")
    return CosyVoiceTTS.transcribe(str(path), language=lang)


@app.get("/api/voices/{name}/transcribe")
@app.post("/api/voices/{name}/transcribe")
def transcribe_voice_reference(name: str, save: bool = True):
    """Whisper-transcribe the profile's clip (runs inside the CosyVoice server)."""
    target_dir = DATA_DIR / "voices" / name
    if not (target_dir / "voice.json").exists():
        for p in (DATA_DIR / "voices").iterdir():
            if p.is_dir() and p.name.lower() == name.lower() and (p / "voice.json").exists():
                name = p.name
                break
    prof = load_profile(name)
    try:
        text = _transcribe_reference(prof)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=503, detail=str(e))
    if save:
        save_profile(name, {"reference_text": text})
        (DATA_DIR / "voices" / name / "test_sample.wav").unlink(missing_ok=True)
    return {"name": name, "reference_text": text}


@app.get("/api/tts/cosyvoice/status")
def cosyvoice_status():
    from providers.tts import _cosyvoice_health
    installed = (ROOT / ".venv_cosyvoice" / "Scripts" / "python.exe").exists()
    model = (ROOT / "tools" / "CosyVoice" / "pretrained_models" / "CosyVoice2-0.5B" / "cosyvoice2.yaml").exists()
    return {"installed": installed, "model_downloaded": model, "server": _cosyvoice_health("http://127.0.0.1:50000")}


@app.get("/api/tts/bluemagpie/status")
def bluemagpie_status():
    from providers.tts import BlueMagpieTTS
    installed = (ROOT / ".venv_bluemagpie" / "Scripts" / "python.exe").exists()
    hf_cache = Path.home() / ".cache" / "huggingface" / "hub" / "models--OpenFormosa--BlueMagpie-TTS" / "snapshots"
    snapshot_path = None
    if hf_cache.exists():
        snapshots = list(hf_cache.glob("*"))
        if snapshots:
            snapshot_path = str(snapshots[0])

    bm_cfg = load_providers().get("tts", {}).get("bluemagpie", {})
    p = BlueMagpieTTS(bm_cfg)
    avail, desc = p.available()
    return {
        "installed": installed,
        "available": avail,
        "desc": desc,
        "checkpoint": "step_0006000+ (2026-07 Verified)",
        "snapshot_path": snapshot_path,
        "reference_wav_supported": True,
        "speaker_centroid_supported": True,
        "official_guidance": "聲音複製需提供 3 秒以上乾淨人聲（背景無噪音）。請確認使用的是 step_0006000 之後的 checkpoint。https://github.com/OpenFormosa/BlueMagpie-TTS",
    }


class VoiceRenameRequest(BaseModel):
    new_name: Optional[str] = None
    new_display_name: Optional[str] = None
    gender: Optional[str] = None
    age: Optional[Union[int, float, str]] = None


@app.post("/api/voices/{name}/rename")
def rename_voice_profile_endpoint(name: str, req: VoiceRenameRequest):
    from generators.voice_generator import rename_profile
    try:
        prof = rename_profile(
            old_name=name,
            new_name=req.new_name or name,
            new_display_name=req.new_display_name,
            gender=req.gender,
            age=req.age,
        )
        return {"status": "ok", "profile": prof}
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/api/voices/{name}")
def remove_voice(name: str):
    delete_profile(name)
    return {"status": "deleted"}


# ---------------- Settings & Providers ----------------
@app.get("/api/settings")
def get_all_settings():
    s = load_settings()
    p = load_providers()
    return {
        "settings": s,
        "providers": p,
        "secrets_configured": {
            "GEMINI_API_KEY": bool(get_secret("GEMINI_API_KEY")),
            "OPENAI_API_KEY": bool(get_secret("OPENAI_API_KEY")),
            "FAL_KEY": bool(get_secret("FAL_KEY") or get_secret("FAL_API_KEY")),
            "KLING_API_KEY": bool(get_secret("KLING_API_KEY")),
            "RUNWAY_API_KEY": bool(get_secret("RUNWAY_API_KEY")),
            "ELEVENLABS_API_KEY": bool(get_secret("ELEVENLABS_API_KEY")),
            "VOAI_API_KEY": bool(get_secret("VOAI_API_KEY") or get_secret("VOAI_KEY")),
            "PEXELS_API_KEY": bool(get_secret("PEXELS_API_KEY")),
            "PIXABAY_API_KEY": bool(get_secret("PIXABAY_API_KEY")),
            "PINTEREST_COOKIE": bool(get_secret("PINTEREST_COOKIE")),
            "HEDRA_API_KEY": bool(get_secret("HEDRA_API_KEY") or get_secret("HEDRA_KEY")),
            "MINIMAX_API_KEY": bool(get_secret("MINIMAX_API_KEY") or get_secret("MINIMAX_KEY")),
            "TYPESAFE_API_KEY": bool(get_secret("TYPESAFE_API_KEY") or get_secret("TYPESAFE_KEY")),
        }
    }


@app.get("/api/elevenlabs/voices")
def get_elevenlabs_voices():
    from providers.tts import ElevenLabsTTS
    key = get_secret("ELEVENLABS_API_KEY")
    voices = ElevenLabsTTS.fetch_voices(key)
    return {
        "configured": bool(key),
        "voices": voices
    }


@app.get("/api/elevenlabs/models")
def get_elevenlabs_models():
    from providers.tts import ElevenLabsTTS
    return {
        "models": ElevenLabsTTS.MODELS
    }


@app.get("/api/voai/speakers")
def get_voai_speakers():
    from providers.tts import VoAITTS
    key = get_secret("VOAI_API_KEY") or get_secret("VOAI_KEY") or ""
    info = VoAITTS.fetch_speakers(key)
    return {
        "configured": bool(key),
        "models": info["models"],
        "speakers": info["speakers"],
        "live": info.get("live", False),
    }


@app.post("/api/settings")
def update_all_settings(req: UpdateSettingsRequest):
    if req.settings:
        merged = deep_merge(load_settings(), req.settings)
        save_yaml("settings.yaml", merged)
    if req.providers:
        merged_p = deep_merge(load_providers(), req.providers)
        save_yaml("providers.yaml", merged_p)
    validation_results = {}
    if req.secrets:
        from core.key_validator import validate_key
        for k, v in req.secrets.items():
            if v is not None:
                set_secret(k, v)
                if k == "FAL_KEY":
                    set_secret("FAL_API_KEY", v)
                elif k == "FAL_API_KEY":
                    set_secret("FAL_KEY", v)
                elif k == "VOAI_API_KEY":
                    set_secret("VOAI_KEY", v)
                elif k == "VOAI_KEY":
                    set_secret("VOAI_API_KEY", v)
                elif k == "HEDRA_API_KEY":
                    set_secret("HEDRA_KEY", v)
                elif k == "HEDRA_KEY":
                    set_secret("HEDRA_API_KEY", v)
                elif k == "MINIMAX_API_KEY":
                    set_secret("MINIMAX_KEY", v)
                elif k == "MINIMAX_KEY":
                    set_secret("MINIMAX_API_KEY", v)
                elif k == "TYPESAFE_API_KEY":
                    set_secret("TYPESAFE_KEY", v)
                elif k == "TYPESAFE_KEY":
                    set_secret("TYPESAFE_API_KEY", v)

                val_str = str(v).strip()
                if val_str:
                    validation_results[k] = validate_key(k, val_str)

    return {"status": "saved", "validation": validation_results}


@app.post("/api/settings/verify_key")
def verify_api_key(req: dict[str, Any]):
    key_name = req.get("name", "")
    key_val = req.get("value")
    if key_val is None or key_val == "":
        key_val = get_secret(key_name)
    from core.key_validator import validate_key
    return validate_key(key_name, str(key_val or "").strip())


# ---------------- YouTube Integration ----------------
@app.get("/api/youtube/status")
def youtube_status(refresh: bool = False):
    return get_youtube_status(force_refresh=refresh)


@app.post("/api/youtube/credentials")
async def youtube_upload_credentials(
    file: Optional[UploadFile] = File(None),
    credentials_json: Optional[str] = Form(None),
):
    try:
        if file:
            content = (await file.read()).decode("utf-8")
        elif credentials_json:
            content = credentials_json
        else:
            raise HTTPException(status_code=400, detail="No client_secrets file or JSON content provided")

        save_client_secrets_data(content)
        return {"status": "saved", "youtube": get_youtube_status()}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/youtube/credentials_json")
def youtube_save_credentials_json(body: dict[str, Any]):
    try:
        data = body.get("credentials") or body
        save_client_secrets_data(data)
        return {"status": "saved", "youtube": get_youtube_status()}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/youtube/auth")
def youtube_start_auth():
    return start_oauth_flow()


@app.post("/api/youtube/code")
def youtube_submit_code(req: YouTubeAuthCodeRequest):
    try:
        res = submit_auth_code(req.code)
        return res
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/youtube/disconnect")
def youtube_disconnect():
    ok = disconnect_youtube()
    return {"status": "disconnected" if ok else "error", "youtube": get_youtube_status()}


@app.get("/api/projects/{project_id}/youtube_metadata")
def youtube_metadata(project_id: str, fast: bool = False):
    p = get_project(project_id)
    return generate_youtube_metadata(p, defer_slow=fast)


@app.post("/api/projects/{project_id}/youtube_metadata/luring_title")
def youtube_metadata_luring_title(project_id: str, refresh: bool = False):
    p = get_project(project_id)
    return ensure_luring_youtube_title(p, force_refresh=refresh)


@app.post("/api/projects/{project_id}/youtube_metadata/seo_tags")
def youtube_metadata_seo_tags(project_id: str, refresh: bool = False):
    p = get_project(project_id)
    return ensure_youtube_seo_tags(p, force_refresh=refresh)


@app.post("/api/projects/{project_id}/youtube_metadata/thumbnail")
def youtube_metadata_thumbnail(project_id: str, refresh: bool = False):
    p = get_project(project_id)
    return ensure_project_youtube_thumbnail(p, force_refresh=refresh)


@app.post("/api/projects/{project_id}/youtube_upload")
def youtube_upload(project_id: str, req: YouTubeUploadRequest):
    p = get_project(project_id)
    return start_video_upload(
        project_id=p.id,
        title=req.title,
        description=req.description,
        tags=req.tags,
        privacy_status=req.privacy_status,
        category_id=req.category_id,
        upload_thumbnail=req.upload_thumbnail,
        thumbnail_path=req.thumbnail_path,
        allow_comments=req.allow_comments,
        apply_end_message=req.apply_end_message,
        publish_at=req.publish_at,
        auto_add_to_playlist=req.auto_add_to_playlist,
        playlist_name=req.playlist_name,
    )


@app.post("/api/projects/{project_id}/growth-brief")
def project_growth_brief(project_id: str, body: dict = Body(default={})):
    from core.growth_checklist import generate_growth_brief_ai, save_growth_brief

    p = get_project(project_id)
    if body.get("auto_generate"):
        return generate_growth_brief_ai(p, force_refresh=bool(body.get("force_refresh", False)))
    return save_growth_brief(p, body)


@app.post("/api/projects/{project_id}/youtube/launch-kit")
def project_youtube_launch_kit(project_id: str, body: dict = Body(default={})):
    from core.growth_checklist import generate_launch_kit

    p = get_project(project_id)
    return generate_launch_kit(
        p,
        title=str(body.get("title") or ""),
        video_url=str(body.get("video_url") or ""),
        next_video_title=str(body.get("next_video_title") or ""),
        next_video_url=str(body.get("next_video_url") or ""),
        force_refresh=bool(body.get("force_refresh", False)),
    )


@app.post("/api/projects/{project_id}/thumbnail/ab-pack")
def project_thumbnail_ab_pack(project_id: str):
    from generators.thumbnail_generator import render_ab_thumbnail_pack

    p = get_project(project_id)
    return render_ab_thumbnail_pack(p)


@app.get("/api/projects/{project_id}/post-upload-tracker")
def get_project_post_upload_tracker(project_id: str):
    from core.growth_checklist import get_post_upload_tracker

    p = get_project(project_id)
    return get_post_upload_tracker(p)


@app.post("/api/projects/{project_id}/post-upload-tracker")
def update_project_post_upload_tracker(project_id: str, body: dict = Body(default={})):
    from core.growth_checklist import update_post_upload_tracker

    p = get_project(project_id)
    try:
        return update_post_upload_tracker(p, body)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/projects/{project_id}/youtube_upload_status")
def youtube_upload_status(project_id: str):
    return get_upload_status(project_id)


@app.post("/api/projects/{project_id}/youtube_upload_cancel")
def youtube_upload_cancel(project_id: str):
    get_project(project_id)
    return cancel_video_upload(project_id)


class ShortFunnelConfigRequest(BaseModel):
    short_purpose: str = "standalone"
    linked_long_project_id: Optional[str] = ""
    linked_long_video_id: Optional[str] = ""
    linked_long_video_title: Optional[str] = ""
    linked_long_video_url: Optional[str] = ""


@app.post("/api/projects/{project_id}/short_funnel")
def update_short_funnel(project_id: str, req: ShortFunnelConfigRequest):
    """Configure whether a Short is standalone or lures viewers to a 5-min YouTube video."""
    p = get_project(project_id)
    raw_purpose = str(req.short_purpose or "").strip().lower()
    purpose = "lure_for_long" if raw_purpose == "lure_for_long" else "standalone"

    with p.lock:
        if p.data.settings is None:
            p.data.settings = {}
        p.data.settings["short_purpose"] = purpose
        if purpose == "standalone":
            p.data.settings["linked_long_project_id"] = ""
            p.data.settings["linked_long_video_id"] = ""
            p.data.settings["linked_long_video_title"] = ""
            p.data.settings["linked_long_video_url"] = ""
        else:
            linked_pid = str(req.linked_long_project_id or "").strip()
            linked_url = str(req.linked_long_video_url or "").strip()
            linked_vid = parse_youtube_video_id(str(req.linked_long_video_id or "") or linked_url)
            linked_title = str(req.linked_long_video_title or "").strip()

            if linked_pid:
                try:
                    target = get_project(linked_pid)
                    t_out = target.data.outputs or {}
                    if not linked_vid:
                        linked_vid = parse_youtube_video_id(
                            str(t_out.get("youtube_video_id") or t_out.get("youtube_url") or "")
                        )
                    if not linked_url:
                        linked_url = str(t_out.get("youtube_url") or "").strip()
                    if not linked_title:
                        linked_title = str(target.data.title or target.data.topic or target.id).strip()
                except Exception:
                    pass
            if linked_vid and not linked_url:
                linked_url = f"https://www.youtube.com/watch?v={linked_vid}"

            p.data.settings["linked_long_project_id"] = linked_pid
            p.data.settings["linked_long_video_id"] = linked_vid
            p.data.settings["linked_long_video_title"] = linked_title
            p.data.settings["linked_long_video_url"] = linked_url
        p.save()

    return {"ok": True, "project_id": p.id, **get_short_funnel_info(p)}


# ---------------- YouTube Thumbnail (縮圖) Studio ----------------
class ThumbnailRenderRequest(BaseModel):
    template: Optional[str] = None
    color_preset: Optional[str] = None
    primary_color: Optional[str] = None
    secondary_color: Optional[str] = None
    kicker_color: Optional[str] = None
    random_color: Optional[bool] = None
    font_family: Optional[str] = None
    font_weight: Optional[str] = None
    top_kicker: Optional[str] = None
    main_title: Optional[str] = None
    left_line1: Optional[str] = None
    left_line2: Optional[str] = None
    right_line1: Optional[str] = None
    right_line2: Optional[str] = None
    bg_source: Optional[str] = None
    subject_overlap: Optional[bool] = None
    title_backdrop_opacity: Optional[int] = None
    subtext_backdrop_opacity: Optional[int] = None
    overlap_strength: Optional[float] = None
    title_scale: Optional[float] = None
    darken: Optional[float] = None
    grain: Optional[float] = None
    duration_badge: Optional[str] = None
    auto_copy: Optional[bool] = False
    billing_credits: Optional[Any] = None
    left_lines: Optional[Any] = None
    right_lines: Optional[Any] = None
    stamp_text: Optional[str] = None
    show_avatar_badge: Optional[bool] = None
    default_top_kicker: Optional[str] = None
    use_llm_copy: Optional[bool] = None
    clear_text: Optional[bool] = None


class ThumbnailCandidatesRequest(BaseModel):
    template: Optional[str] = None
    provider: str = "fal-ai/flux-1/schnell"
    count: int = 3


class ThumbnailCandidateApplyRequest(BaseModel):
    index: int


class ThumbnailStyleSelectRequest(BaseModel):
    style_id: str


@app.get("/api/settings/thumbnail-defaults")
def get_thumbnail_default_settings():
    from generators.thumbnail_generator import (
        COLOR_PRESETS,
        FONT_PRESETS,
        TEMPLATES,
        get_default_thumbnail_config,
    )
    return {
        "config": get_default_thumbnail_config(),
        "templates": TEMPLATES,
        "color_presets": COLOR_PRESETS,
        "font_presets": FONT_PRESETS,
    }


@app.post("/api/settings/thumbnail-preview")
def preview_default_thumbnail(req: ThumbnailRenderRequest):
    from generators.thumbnail_generator import COLOR_PRESETS, render_sample_thumbnail
    opts = req.model_dump(exclude_none=True)
    if req.clear_text is not None:
        opts["clear_text"] = req.clear_text
    if req.random_color or req.color_preset == "random":
        opts["primary_color"] = None
        opts["secondary_color"] = None
        opts["kicker_color"] = None
        opts["color_preset"] = "random"
        opts["random_color"] = True
    elif req.color_preset == "custom" or (req.primary_color and req.color_preset not in COLOR_PRESETS):
        opts["color_preset"] = "custom"
        opts["random_color"] = False
        opts["primary_color"] = req.primary_color
        opts["secondary_color"] = req.secondary_color or req.primary_color
        opts["kicker_color"] = req.kicker_color or req.primary_color
    elif req.color_preset in COLOR_PRESETS:
        preset = COLOR_PRESETS[req.color_preset]
        opts["random_color"] = False
        opts["primary_color"] = preset["primary"]
        opts["secondary_color"] = preset["secondary"]
        opts["kicker_color"] = preset["kicker"]
    return render_sample_thumbnail(options=opts)


@app.get("/api/settings/thumbnail-preview-image")
def get_default_thumbnail_preview_image():
    from generators.thumbnail_generator import render_sample_thumbnail
    preview_path = DATA_DIR / "default_thumbnail_preview.png"
    if not preview_path.exists():
        render_sample_thumbnail()
    return FileResponse(str(preview_path), media_type="image/png")


@app.get("/api/projects/{project_id}/thumbnail")
def get_project_thumbnail(project_id: str):
    from generators.thumbnail_generator import (
        COLOR_PRESETS,
        DUAL_DEFAULT_THUMBNAIL_STYLES,
        FONT_PRESETS,
        TEMPLATES,
        get_default_thumbnail_config,
        list_project_style_variants,
        render_default_style_pair,
        get_scene_visual_path,
    )
    p = get_project(project_id)
    thumb_file = p.path("output", "thumbnail.png")
    final_rel = p.data.outputs.get("final") or f"final/{project_id}.mp4"
    final_file = p.abs(final_rel)
    if (not final_file or not final_file.exists()) and p.data.outputs and p.data.outputs.get("external_archive_path"):
        ext_candidate = Path(p.data.outputs["external_archive_path"])
        if ext_candidate.exists():
            final_file = ext_candidate
    missing_style = any(
        not p.path("output", "thumbnails", f"style_{sid}.png").is_file()
        for sid in DUAL_DEFAULT_THUMBNAIL_STYLES
    )
    # Re-render both styles if missing or if final video was rendered after thumbnail
    if not thumb_file.exists() or (final_file and final_file.exists() and final_file.stat().st_mtime > thumb_file.stat().st_mtime):
        render_default_style_pair(p)
    elif missing_style:
        render_default_style_pair(p, preserve_active_primary=True)
    cfg = dict(get_default_thumbnail_config())
    proj_cfg = p.data.settings.get("thumbnail_config") or {}
    if isinstance(proj_cfg, dict):
        if proj_cfg.get("backdrop_opacity_version", 0) < 1:
            migrated_cfg = dict(proj_cfg)
            for key in ("title_backdrop_opacity", "subtext_backdrop_opacity"):
                if int(migrated_cfg.get(key, 0) or 0) == 0:
                    migrated_cfg[key] = 30
            migrated_cfg["backdrop_opacity_version"] = 1
            with p.lock:
                p.data.settings["thumbnail_config"] = migrated_cfg
                p.save()
            proj_cfg = migrated_cfg
        cfg.update({k: v for k, v in proj_cfg.items() if v is not None})
    scenes_list = []
    for s in p.scenes:
        vis_path = get_scene_visual_path(p, s)
        if vis_path and vis_path.exists():
            scenes_list.append({
                "scene_id": s.scene_id,
                "label": f"Scene {s.scene_id}: {(s.narration or s.visual_description or '')[:32]}",
                "is_presenter": bool(getattr(s, "is_presenter", False) or s.visual_type in ("talking_head", "talking_actor")),
                "image_url": f"/media/{project_id}/{p.rel(vis_path)}",
            })
    has_custom_bg = p.path("output", "thumbnail_bg_custom.png").exists()
    return {
        "project_id": project_id,
        "thumbnail_url": f"/media/{project_id}/output/thumbnail.png?t={int(time.time() * 1000)}",
        "thumbnail_path": str(thumb_file),
        "config": cfg,
        "default_config": get_default_thumbnail_config(),
        "templates": TEMPLATES,
        "color_presets": COLOR_PRESETS,
        "font_presets": FONT_PRESETS,
        "scenes": scenes_list,
        "has_custom_bg": has_custom_bg,
        "style_variants": list_project_style_variants(p),
    }



@app.post("/api/projects/{project_id}/thumbnail/auto-copy")
def generate_project_thumbnail_copy(project_id: str):
    from generators.thumbnail_generator import generate_thumbnail_copy_zh_tw
    p = get_project(project_id)
    copy_zh = generate_thumbnail_copy_zh_tw(p, use_llm=True)
    return {"status": "ok", "copy": copy_zh}


@app.post("/api/projects/{project_id}/thumbnail/ai-candidates")
def generate_project_thumbnail_candidates(project_id: str, req: ThumbnailCandidatesRequest):
    from generators.thumbnail_generator import generate_ai_thumbnail_candidates
    p = get_project(project_id)
    try:
        candidates = generate_ai_thumbnail_candidates(p, req.provider, req.count, template=req.template)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        log.error("AI thumbnail candidate generation failed for %s: %s", project_id, exc)
        raise HTTPException(status_code=500, detail=f"AI 縮圖生成失敗：{exc}")
    return {"status": "ok", "provider": req.provider, "candidates": candidates}


@app.post("/api/projects/{project_id}/thumbnail/ai-candidates/apply")
def apply_project_thumbnail_candidate(project_id: str, req: ThumbnailCandidateApplyRequest):
    from shutil import copyfile
    p = get_project(project_id)
    if req.index not in (1, 2, 3):
        raise HTTPException(status_code=400, detail="縮圖候選版本必須是 1、2 或 3")
    source = p.path("output", "thumbnails", f"ai_thumbnail_{req.index}.png")
    if not source.exists():
        raise HTTPException(status_code=404, detail="找不到這個縮圖候選版本，請先生成三個版本")
    target = p.path("output", "thumbnail.png")
    target.parent.mkdir(parents=True, exist_ok=True)
    copyfile(source, target)
    return {"status": "ok", "index": req.index, "thumbnail_url": f"/media/{project_id}/output/thumbnail.png?t={int(time.time() * 1000)}"}


@app.post("/api/projects/{project_id}/thumbnail/render")
def render_custom_project_thumbnail(project_id: str, req: ThumbnailRenderRequest):
    from generators.thumbnail_generator import COLOR_PRESETS, list_project_style_variants, render_project_thumbnail
    p = get_project(project_id)
    opts = req.model_dump(exclude_none=True)
    if req.clear_text is not None:
        opts["clear_text"] = req.clear_text
    if req.random_color or req.color_preset == "random":
        opts["primary_color"] = None
        opts["secondary_color"] = None
        opts["kicker_color"] = None
        opts["color_preset"] = "random"
        opts["random_color"] = True
    elif req.color_preset == "custom" or (req.primary_color and req.color_preset not in COLOR_PRESETS):
        opts["color_preset"] = "custom"
        opts["random_color"] = False
        opts["primary_color"] = req.primary_color
        opts["secondary_color"] = req.secondary_color or req.primary_color
        opts["kicker_color"] = req.kicker_color or req.primary_color
    else:
        preset_key = opts.get("color_preset", "golden_ink")
        opts["random_color"] = False
        if preset_key in COLOR_PRESETS and preset_key != "custom":
            preset = COLOR_PRESETS[preset_key]
            opts["primary_color"] = req.primary_color or preset["primary"]
            opts["secondary_color"] = preset["secondary"]
            opts["kicker_color"] = preset["kicker"]
    res = render_project_thumbnail(p, options=opts)
    thumb_file = p.path("output", "thumbnail.png")
    return {
        "status": "ok",
        "thumbnail_url": f"/media/{project_id}/output/thumbnail.png?t={int(time.time() * 1000)}",
        "thumbnail_path": str(thumb_file),
        "config": res["config"],
        "style_variants": list_project_style_variants(p),
    }


@app.post("/api/projects/{project_id}/thumbnail/select-style")
def select_thumbnail_style_endpoint(project_id: str, req: ThumbnailStyleSelectRequest):
    from generators.thumbnail_generator import select_project_thumbnail_style
    p = get_project(project_id)
    try:
        return select_project_thumbnail_style(p, req.style_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/projects/{project_id}/thumbnail/render-both")
def render_both_thumbnail_styles_endpoint(project_id: str, req: Optional[ThumbnailRenderRequest] = None):
    from generators.thumbnail_generator import render_default_style_pair
    p = get_project(project_id)
    opts = req.model_dump(exclude_none=True) if req else {}
    res = render_default_style_pair(p, options=opts)
    thumb_file = p.path("output", "thumbnail.png")
    return {
        "status": "ok",
        "thumbnail_url": f"/media/{project_id}/output/thumbnail.png?t={int(time.time() * 1000)}",
        "thumbnail_path": str(thumb_file),
        "config": res["config"],
        "style_variants": res["style_variants"],
    }


@app.post("/api/projects/{project_id}/thumbnail/upload-bg")
async def upload_project_thumbnail_bg(project_id: str, file: UploadFile = File(...)):
    p = get_project(project_id)
    raw = await file.read()
    out_dir = p.path("output")
    out_dir.mkdir(parents=True, exist_ok=True)
    bg_path = out_dir / "thumbnail_bg_custom.png"

    from core.image_utils import detect_image_orientation, adjust_image_orientation
    from generators.thumbnail_generator import THUMB_W, THUMB_H

    # Determine orientation and dimensions from uploaded image
    detected = detect_image_orientation(raw)
    detected_ratio = detected["aspect_ratio"]  # "9:16" or "16:9"
    orientation = detected["orientation"]      # "portrait" or "landscape"
    is_portrait = detected["is_portrait"]

    # Target YouTube thumbnail resolution (16:9 1280x720)
    target_w = int(p.data.settings.get("thumbnail_width") or THUMB_W)
    target_h = int(p.data.settings.get("thumbnail_height") or THUMB_H)

    # Apply the same orientation fix mechanism:
    # 1. Automatically transposes smartphone/camera EXIF rotation tags (upright)
    # 2. If image is 9:16 portrait, allow_blur_backdrop=True generates an aesthetic blurred
    #    backdrop and centers the sharp upright photo to fit the 16:9 thumbnail canvas cleanly.
    # 3. If image is 16:9 landscape, crops/resizes proportionally without distortion.
    adjust_image_orientation(
        raw,
        output_path=bg_path,
        target_aspect_ratio="16:9",
        target_w=target_w,
        target_h=target_h,
        allow_blur_backdrop=True,
    )

    # Record custom background metadata in thumbnail settings
    cfg = dict(p.data.settings.get("thumbnail_config") or {})
    cfg["bg_source"] = "custom"
    cfg["custom_bg_orientation"] = orientation
    cfg["custom_bg_aspect_ratio"] = detected_ratio
    p.data.settings["thumbnail_config"] = cfg
    p.save()

    return {
        "status": "ok",
        "bg_source": "custom",
        "filename": file.filename,
        "detected_aspect_ratio": detected_ratio,
        "orientation": orientation,
        "is_portrait": is_portrait,
        "original_width": detected["width"],
        "original_height": detected["height"],
        "width": target_w,
        "height": target_h,
    }



# ---------------- Trending Topics & Queue ----------------
@app.get("/api/topics/queue")
def get_topic_queue():
    return {"queue": load_topic_queue()}


class DiscoverTopicRequest(BaseModel):
    type: str = "trend"  # "trend" | "dynasty" | "history" | "ai" | "ai_news" | "ai_tech"


@app.post("/api/topics/discover")
async def discover_popular_topic(req: Optional[DiscoverTopicRequest] = None, type: Optional[str] = None):
    query_type = type.lower() if type else None
    body_type = req.type.lower() if (req and req.type and req.type != "trend") else (req.type.lower() if req and req.type else None)
    chosen_type = query_type or body_type or "trend"
    queue = load_topic_queue()
    existing_topics = [t.get("topic", "") for t in queue]
    if chosen_type in ("ai", "ai_news", "ai_tech", "ai_technology"):
        new_topic = await asyncio.to_thread(discover_ai_topic, existing_topics)
    elif chosen_type in ("dynasty", "history", "dynasty_trivia", "chinese_dynasty"):
        new_topic = await asyncio.to_thread(discover_dynasty_topic, existing_topics)
    else:
        new_topic = await asyncio.to_thread(discover_trending_topic, existing_topics)
    queue.insert(0, new_topic)
    save_topic_queue(queue)
    return {"topic": new_topic, "queue": queue}


@app.post("/api/topics/discover/ai")
async def discover_ai_technology_topic():
    queue = load_topic_queue()
    existing_topics = [t.get("topic", "") for t in queue]
    new_topic = await asyncio.to_thread(discover_ai_topic, existing_topics)
    queue.insert(0, new_topic)
    save_topic_queue(queue)
    return {"topic": new_topic, "queue": queue}


@app.post("/api/topics/discover/history")
async def discover_dynasty_history_topic():
    queue = load_topic_queue()
    existing_topics = [t.get("topic", "") for t in queue]
    new_topic = await asyncio.to_thread(discover_dynasty_topic, existing_topics)
    queue.insert(0, new_topic)
    save_topic_queue(queue)
    return {"topic": new_topic, "queue": queue}


@app.delete("/api/topics/queue/{topic_id}")
def delete_queued_topic(topic_id: str):
    queue = load_topic_queue()
    queue = [t for t in queue if t.get("id") != topic_id]
    save_topic_queue(queue)
    return {"queue": queue}


@app.delete("/api/topics/queue")
def clear_topic_queue():
    save_topic_queue([])
    return {"queue": []}



# ---------------- AI Talking Avatar Endpoints ----------------
@app.get("/api/avatars")
def get_avatars():
    from generators.avatar_generator import list_avatars
    return {"avatars": list_avatars()}


class UpdateAvatarVoiceRequest(BaseModel):
    voice_profile: Optional[str] = None


@app.post("/api/avatars/{name}/voice_profile")
def set_avatar_voice_profile(name: str, req: UpdateAvatarVoiceRequest):
    import json as _json
    from generators.avatar_generator import AVATARS_DIR
    aj = AVATARS_DIR / name / "avatar.json"
    if not aj.exists():
        raise HTTPException(status_code=404, detail="Avatar not found")
    prof = _json.loads(aj.read_text(encoding="utf-8"))
    prof["voice_profile"] = req.voice_profile or None
    aj.write_text(_json.dumps(prof, indent=2, ensure_ascii=False), encoding="utf-8")
    for sp in (AVATARS_DIR / name).glob("test_sample*.mp4"):
        try:
            sp.unlink(missing_ok=True)
        except OSError:
            pass
    return {"status": "ok", "name": name, "voice_profile": prof.get("voice_profile")}


@app.post("/api/avatars")
async def create_or_update_avatar(
    name: str = Form(...),
    display_name: Optional[str] = Form(None),
    provider: Optional[str] = Form("fal-ai/latentsync"),
    layout: Optional[str] = Form("fullscreen"),
    voice_profile: Optional[str] = Form(None),
    is_default: Optional[bool] = Form(False),
    is_masked: Optional[bool] = Form(False),
    file: Optional[UploadFile] = File(None),
    video_file: Optional[UploadFile] = File(None),
):
    import asyncio
    from generators.avatar_generator import save_avatar, save_base_video, load_avatar, AVATARS_DIR
    img_bytes = await file.read() if file else None
    video_bytes = await video_file.read() if video_file else None

    # Determine if this is a masked speaker avatar
    masked = bool(is_masked) or provider == "masked_speaker"
    eff_provider = "masked_speaker" if masked else (provider or "fal-ai/latentsync")

    # If avatar doesn't exist yet, ensure either photo or video was supplied
    av_dir = AVATARS_DIR / name
    has_existing = av_dir.exists() and (av_dir / "avatar.json").exists()
    if not has_existing and (not img_bytes or len(img_bytes) == 0) and (not video_bytes or len(video_bytes) == 0):
        raise HTTPException(
            status_code=400,
            detail="請上傳肖像照片或戴口罩真人自錄影片 (Please upload a portrait photo or recorded video)"
        )

    data = {
        "display_name": display_name or name,
        "provider": eff_provider,
        "layout": layout or "fullscreen",
        "voice_profile": (voice_profile.strip() if voice_profile else None) or None,
        "is_default": bool(is_default),
        "is_masked": masked,
    }
    saved = save_avatar(name, data, image_bytes=img_bytes)

    if video_bytes and len(video_bytes) > 0:
        if len(video_bytes) > 300 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="Base video too large (max 300MB)")
        await asyncio.to_thread(save_base_video, name, video_bytes, video_file.filename or "upload.mp4")
        saved = load_avatar(name)

    return {"status": "ok", "avatar": saved}


@app.delete("/api/avatars/{name}")
def remove_avatar(name: str):
    from generators.avatar_generator import delete_avatar
    delete_avatar(name)
    return {"status": "deleted", "name": name}


@app.get("/api/avatars/image/{name}")
def get_avatar_image(name: str):
    from generators.avatar_generator import AVATARS_DIR
    target = AVATARS_DIR / name / "portrait.png"
    if not target.exists():
        raise HTTPException(status_code=404, detail="Avatar portrait not found")
    return FileResponse(target, media_type="image/png")


@app.get("/api/avatars/sample/{name}")
def get_avatar_sample(name: str, engine: Optional[str] = None):
    from generators.avatar_generator import AVATARS_DIR, ENGINES
    if engine and engine in ENGINES:
        target = AVATARS_DIR / name / f"test_sample__{engine}.mp4"
    else:
        target = AVATARS_DIR / name / "test_sample.mp4"
    if not target.exists():
        raise HTTPException(status_code=404, detail="Avatar test sample video not found")
    return FileResponse(target, media_type="video/mp4")


@app.get("/api/avatars/engines")
def get_avatar_engines():
    from generators.avatar_generator import ENGINES
    return {"engines": [{"key": k, **v} for k, v in ENGINES.items()]}


@app.post("/api/avatars/{name}/base_video")
async def upload_avatar_base_video(name: str, file: UploadFile = File(...)):
    """Upload a 10-30s silent clip of yourself talking/gesturing; used by LatentSync."""
    from generators.avatar_generator import save_base_video
    data = await file.read()
    if len(data) > 300 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Base video too large (max 300MB)")
    try:
        return await asyncio.to_thread(save_base_video, name, data, file.filename or "upload.mp4")
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Base video processing failed: {e}")


@app.get("/api/avatars/base_video/{name}")
def get_avatar_base_video(name: str):
    from generators.avatar_generator import AVATARS_DIR
    target = AVATARS_DIR / name / "base_video.mp4"
    if not target.exists():
        raise HTTPException(status_code=404, detail="Base video not found")
    return FileResponse(target, media_type="video/mp4")


@app.post("/api/avatars/{name}/provider")
def set_avatar_provider(name: str, engine: str):
    """Adopt a compared engine as this avatar's production lip-sync engine."""
    import json as _json
    from generators.avatar_generator import AVATARS_DIR, ENGINES
    if engine not in ENGINES:
        raise HTTPException(status_code=400, detail=f"Unknown engine {engine}")
    aj = AVATARS_DIR / name / "avatar.json"
    if not aj.exists():
        raise HTTPException(status_code=404, detail="Avatar not found")
    if ENGINES[engine]["needs"] == "video" and not (AVATARS_DIR / name / "base_video.mp4").exists():
        raise HTTPException(status_code=400, detail="請先上傳真人底片影片才能使用此引擎")
    prof = _json.loads(aj.read_text(encoding="utf-8"))
    prof["provider"] = ENGINES[engine]["provider"]
    prof["is_masked"] = (engine == "masked_speaker")
    aj.write_text(_json.dumps(prof, indent=2, ensure_ascii=False), encoding="utf-8")
    return {"status": "ok", "provider": prof["provider"]}


@app.post("/api/avatars/{name}/rotate")
def rotate_avatar_endpoint(name: str, degrees: int = 90):
    from generators.avatar_generator import rotate_avatar_image
    try:
        return rotate_avatar_image(name, degrees=degrees)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Avatar portrait not found")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/avatars/{name}/test")
async def test_avatar_generation(name: str, engine: Optional[str] = None):
    """Render a short lip-sync test clip. With ?engine=<key>, renders with that engine for side-by-side comparison."""
    from generators.avatar_generator import (
        load_avatar, generate_talking_avatar, AVATARS_DIR, ENGINES, get_avatar_test_speech_audio,
    )

    av = load_avatar(name)
    if not av:
        raise HTTPException(status_code=404, detail="Avatar not found")

    out_dir = AVATARS_DIR / name
    portrait = out_dir / "portrait.png"
    base_vid = out_dir / "base_video.mp4"
    if not portrait.exists() and base_vid.exists():
        from rendering.ffmpeg_utils import run_ffmpeg
        try:
            await asyncio.to_thread(
                run_ffmpeg,
                ["-ss", "0.5", "-i", str(base_vid), "-vframes", "1", "-q:v", "2", "-y", str(portrait)],
            )
        except Exception:
            pass

    if not portrait.exists() and not base_vid.exists():
        raise HTTPException(status_code=400, detail="Avatar profile requires a portrait photo or base video")
    if engine and engine not in ENGINES:
        raise HTTPException(status_code=400, detail=f"Unknown engine {engine}")

    out_dir = AVATARS_DIR / name
    out_dir.mkdir(parents=True, exist_ok=True)
    out_sample = out_dir / (f"test_sample__{engine}.mp4" if engine else "test_sample.mp4")

    # Use real speech audio for realistic lip-sync phoneme detection (preferring avatar's bound voice)
    speech_wav = await asyncio.to_thread(get_avatar_test_speech_audio, av.get("voice_profile"))
    if not speech_wav.exists():
        raise HTTPException(status_code=500, detail="Could not obtain speech audio for lip-sync test")

    try:
        meta = await asyncio.to_thread(
            generate_talking_avatar, speech_wav, av, out_sample, engine=engine, strict=bool(engine)
        )
    except Exception as e:
        out_sample.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail=str(e))
    url = f"/api/avatars/sample/{name}" + (f"?engine={engine}" if engine else "")
    return {"status": "ok", "sample_url": url, "meta": meta}


@app.post("/api/projects/{project_id}/scenes/{scene_id}/toggle_presenter")
def toggle_scene_presenter(project_id: str, scene_id: int, req: Optional[TogglePresenterRequest] = None):
    p = get_project(project_id)
    try:
        s = p.scene(scene_id)
    except KeyError:
        s = None
    if not s:
        raise HTTPException(status_code=404, detail="Scene not found")

    if req and req.is_presenter is not None:
        s.is_presenter = req.is_presenter
    else:
        s.is_presenter = not getattr(s, "is_presenter", False)

    if req and req.avatar_profile:
        s.avatar_profile = req.avatar_profile

    if s.is_presenter:
        s.visual_type = "talking_head"
    elif s.visual_type == "talking_head":
        s.visual_type = "image"

    p.save_scenes()
    p.set_stage("animation", Status.PENDING)
    p.set_stage("render", Status.PENDING)
    return {
        "scene_id": s.scene_id,
        "is_presenter": s.is_presenter,
        "visual_type": s.visual_type,
        "avatar_profile": s.avatar_profile
    }


class ApplyPresenterPlacementRequest(BaseModel):
    placement: str = "intro_middle_outro"
    avatar_profile: Optional[str] = None


@app.post("/api/projects/{project_id}/apply_presenter_placement")
def apply_project_presenter_placement(project_id: str, req: ApplyPresenterPlacementRequest):
    from core.pipeline import apply_presenter_placement
    p = get_project(project_id)
    scenes = p.scenes
    if not scenes:
        raise HTTPException(status_code=400, detail="No scenes found for this project")

    p.data.settings["presenter_placement"] = req.placement
    p.data.settings["auto_presenter"] = (req.placement != "none")
    p.data.settings["avatar_enabled"] = (req.placement != "none")
    if req.avatar_profile:
        p.data.settings["default_avatar"] = req.avatar_profile

    proj_vp = p.data.settings.get("voice_profile") or p.settings.get("voice_profile")
    updated_scenes = apply_presenter_placement(
        scenes,
        req.placement,
        req.avatar_profile or p.data.settings.get("default_avatar"),
        project_voice_profile=proj_vp,
    )
    for s in updated_scenes:
        if getattr(s, "is_presenter", False) or s.visual_type == "talking_head":
            s.animation.status = Status.PENDING
    p.set_scenes(updated_scenes)
    p.set_stage("animation", Status.PENDING)
    p.set_stage("render", Status.PENDING)
    p.save()

    presenter_ids = [s.scene_id for s in updated_scenes if getattr(s, "is_presenter", False)]
    return {
        "status": "ok",
        "placement": req.placement,
        "avatar_profile": req.avatar_profile or p.data.settings.get("default_avatar"),
        "presenter_scenes_count": len(presenter_ids),
        "presenter_scene_ids": presenter_ids,
    }


# ---------------- Drama Character Endpoints ----------------
@app.get("/api/characters")
def get_characters():
    from generators.character_manager import list_characters
    return {"characters": list_characters()}


@app.get("/api/characters/{char_id}")
def get_character_endpoint(char_id: str):
    from generators.character_manager import load_character
    c = load_character(char_id)
    if not c:
        raise HTTPException(status_code=404, detail="Character not found")
    return c


@app.get("/api/characters/image/{char_id}")
def get_character_image_endpoint(char_id: str):
    from generators.character_manager import CHARACTERS_DIR
    target = CHARACTERS_DIR / char_id / "portrait.png"
    if not target.exists():
        raise HTTPException(status_code=404, detail="Character portrait not found")
    return FileResponse(target, media_type="image/png")


@app.post("/api/characters")
async def create_or_update_character_endpoint(
    id: str = Form(...),
    name: str = Form(...),
    role: str = Form("關鍵人物"),
    gender: str = Form("male"),
    age: int = Form(30),
    appearance: str = Form(""),
    voice_persona: str = Form(""),
    voice_profile: str = Form("default_local"),
    file: Optional[UploadFile] = File(None)
):
    from generators.character_manager import save_character
    data = {
        "name": name,
        "role": role,
        "gender": gender,
        "age": age,
        "appearance": appearance,
        "voice_persona": voice_persona,
        "voice_profile": voice_profile,
    }
    img_bytes = await file.read() if file else None
    saved = save_character(id, data, img_bytes)
    return {"status": "ok", "character": saved}


@app.delete("/api/characters/{char_id}")
def delete_character_endpoint(char_id: str):
    from generators.character_manager import delete_character
    ok = delete_character(char_id)
    return {"status": "ok" if ok else "not_found", "id": char_id}


class GeneratePortraitRequest(BaseModel):
    prompt: str
    aspect_ratio: Optional[str] = "1:1"


@app.post("/api/characters/{char_id}/generate_portrait")
def generate_character_portrait_endpoint(char_id: str, req: GeneratePortraitRequest):
    from generators.character_manager import generate_character_portrait_ai
    res = generate_character_portrait_ai(char_id, req.prompt, req.aspect_ratio or "1:1")
    return res


# ---------------- Action & Gesture Registry API ----------------
@app.get("/api/actions/gestures")
def get_action_gestures():
    """List available dramatic action postures and gesture specifications."""
    from core.action_registry import list_all_gestures
    return list_all_gestures()


class SceneActionAssignRequest(BaseModel):
    gesture_tag: str


@app.post("/api/projects/{project_id}/scenes/{scene_id}/gesture")
def assign_scene_gesture(project_id: str, scene_id: int, req: SceneActionAssignRequest):
    """Assign or override specific gesture tag to a scene."""
    from core.action_registry import get_gesture_by_tag
    p = get_project(project_id)
    s = p.get_scene(scene_id)
    if not s:
        raise HTTPException(status_code=404, detail=f"Scene {scene_id} not found")
    g = get_gesture_by_tag(req.gesture_tag)
    if not g:
        raise HTTPException(status_code=400, detail=f"Gesture {req.gesture_tag} not found")
    s.action_gesture = g.tag
    s.action = f"[gesture: {g.tag}]"
    s.action_prompt = g.visual_prompt
    s.motion_prompt = g.motion_prompt
    p.save_scenes()
    return {"status": "ok", "scene_id": scene_id, "gesture": g}


class SceneVideoGenerateRequest(BaseModel):
    engine: Optional[str] = "minimax"
    motion_prompt: Optional[str] = None


@app.post("/api/projects/{project_id}/scenes/{scene_id}/generate_video")
def generate_scene_video_endpoint(project_id: str, scene_id: int, req: SceneVideoGenerateRequest):
    """Generate dynamic video clip for a scene using MiniMax Video-01 or Hedra."""
    p = get_project(project_id)
    s = p.get_scene(scene_id)
    if not s:
        raise HTTPException(status_code=404, detail=f"Scene {scene_id} not found")

    img_cand = p.abs(s.image.path) if s.image and s.image.path else p.path("images", f"{s.tag}.png")
    if not img_cand or not img_cand.exists():
        raise HTTPException(status_code=400, detail="Scene does not have an image yet. Run Stage 5 first.")

    aud_cand = p.abs(s.audio.path) if s.audio and s.audio.path else p.path("audio", f"{s.tag}.wav")
    out_clip = p.path("animation", f"{s.tag}.mp4")

    engine = (req.engine or "minimax").lower()
    if engine in ("minimax", "video-01", "hailuo"):
        from generators.minimax_client import generate_minimax_character_video
        m_prompt = req.motion_prompt or s.motion_prompt or (s.action_prompt and f"{s.action_prompt}, expressive facial acting and head turn") or "Natural expressive eye contact and hand gestures, vertical 9:16 video"
        meta = generate_minimax_character_video(portrait_path=img_cand, prompt=m_prompt, output_mp4=out_clip, audio_path=aud_cand)
        s.animation.status = Status.COMPLETED
        s.animation.path = p.rel(out_clip)
        s.animation.meta = meta
        p.save_scenes()
        return {"status": "ok", "provider": "minimax", "clip_url": f"/media/{project_id}/{s.animation.path}", "scene": s.model_dump(mode="json")}
    elif engine == "hedra":
        from generators.hedra_client import generate_hedra_character_video, get_hedra_key
        h_key = get_hedra_key()
        if not h_key:
            raise HTTPException(status_code=400, detail="HEDRA_API_KEY is not configured")
        meta = generate_hedra_character_video(img_cand, aud_cand, out_clip, h_key, text_prompt=s.narration)
        s.animation.status = Status.COMPLETED
        s.animation.path = p.rel(out_clip)
        s.animation.meta = meta
        p.save_scenes()
        return {"status": "ok", "provider": "hedra", "clip_url": f"/media/{project_id}/{s.animation.path}", "scene": s.model_dump(mode="json")}
    else:
        raise HTTPException(status_code=400, detail=f"Unsupported video engine: {engine}")


class GenerateDramaScriptRequest(BaseModel):
    topic: str
    formula: Optional[str] = "workplace_revenge"
    formula_key: Optional[str] = None
    duration_seconds: Optional[int] = 50
    duration_sec: Optional[int] = None
    characters: Optional[list[dict[str, Any]]] = None


@app.post("/api/drama/generate_script")
def api_generate_drama_script(req: GenerateDramaScriptRequest):
    """Generate structured screenplay script tailored to target duration (e.g. 50s or 90s)."""
    from agents.drama_agent import generate_drama_script_for_duration
    from providers.llm import LLMClient
    client = LLMClient("research")
    fk = req.formula_key or req.formula or "workplace_revenge"
    dur = int(req.duration_sec or req.duration_seconds or 50)
    res = generate_drama_script_for_duration(
        topic=req.topic,
        formula_key=fk,
        duration_sec=dur,
        characters=req.characters,
        client=client
    )
    return res


class ExtractCharactersRequest(BaseModel):
    script: str
    topic: Optional[str] = None


@app.post("/api/drama/extract_characters")
def extract_characters_from_script(req: ExtractCharactersRequest):
    """Analyze script and extract character roster with suggested vocal personas."""
    from providers.llm import LLMClient
    client = LLMClient("research")
    prompt = f"""請分析以下微短劇劇本，精確提取出場角色清單（約 2~4 位）。
劇本主題: {req.topic or '短劇劇本'}
劇本內容:
{req.script}

請為每位角色指派適合的設定，以嚴格的 JSON 陣列格式回傳：
[
  {{
    "id": "英文字母簡稱 (如 manager_wang, shen_director)",
    "name": "劇中名字 (如 王經理, 沈總監)",
    "role": "身份與人設 (如 反派主管 / 傲慢業務主管)",
    "gender": "male 或 female",
    "age": 45,
    "appearance": "高品質英文人像攝影 Prompt (包括性別、年齡、髮型、穿著、眼神神態、8k, photorealistic portrait)",
    "voice_persona": "中文聲音特色說明",
    "voice_profile": "建議音色 (如 mytsaovoicemagpie, ichiehchieh, aurora_mandarin 或 default_local)"
  }}
]
只回傳 JSON 陣列，不加任何 Markdown 標籤或無關文字。"""
    try:
        raw = client.text(prompt, temperature=0.3)
        match = re.search(r'\[.*\]', raw, re.DOTALL)
        if match:
            chars = json.loads(match.group(0))
            from generators.character_manager import slugify_character
            from generators.voice_generator import list_profiles
            avail_voice_names = {v["name"] for v in list_profiles()}
            used_ids = set()
            for idx, ch in enumerate(chars):
                cid = (ch.get("id") or "").strip()
                if not cid or cid == "None" or not str(cid).strip():
                    cid = slugify_character(ch.get("name") or f"actor_{idx+1}")
                else:
                    cid = slugify_character(cid)
                if cid in used_ids:
                    cid = f"{cid}_{idx+1}"
                used_ids.add(cid)
                ch["id"] = cid

                # Ensure valid and distinct voice profile assignment
                v_pref = ch.get("voice_profile", "").strip()
                g = ch.get("gender", "female").lower()
                age = int(ch.get("age", 30))
                if not v_pref or v_pref not in avail_voice_names:
                    if g == "female":
                        ch["voice_profile"] = "ichiehchieh" if "ichiehchieh" in avail_voice_names else "aurora_mandarin"
                    elif age >= 55:
                        ch["voice_profile"] = "aurora_mandarin" if "aurora_mandarin" in avail_voice_names else "mytsaovoicemagpie"
                    else:
                        ch["voice_profile"] = "mytsaovoicemagpie" if "mytsaovoicemagpie" in avail_voice_names else "hung_yi_lee"
            return {"status": "ok", "characters": chars}
    except Exception as e:
        log.warning("Extract characters failed: %s", e)
    from generators.character_manager import DEFAULT_STARTER_CHARACTERS
    return {"status": "fallback", "characters": DEFAULT_STARTER_CHARACTERS[:3]}


# Serve standalone Remotion renders (kept outside public/, which Remotion copies into every bundle)
REMOTION_OUT_DIR = ROOT / "remotion-video" / "out"
REMOTION_OUT_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/remotion-out", StaticFiles(directory=str(REMOTION_OUT_DIR)), name="remotion_out")
REMOTION_PUBLIC_DIR = ROOT / "remotion-video" / "public"
REMOTION_PUBLIC_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/remotion-public", StaticFiles(directory=str(REMOTION_PUBLIC_DIR)), name="remotion_public")

FONTS_DIR = ROOT / "data" / "fonts"
FONTS_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/fonts", StaticFiles(directory=str(FONTS_DIR)), name="fonts")

# Serve static web interface
UI_DIR = ROOT / "ui"
if UI_DIR.exists():
    _NO_CACHE_HEADERS = {
        "Cache-Control": "no-cache, no-store, must-revalidate",
        "Pragma": "no-cache",
        "Expires": "0",
    }

    def _no_cache_ui_file(filename: str, media_type: str) -> FileResponse:
        return FileResponse(str(UI_DIR / filename), media_type=media_type, headers=_NO_CACHE_HEADERS)

    @app.get("/")
    def serve_index_page():
        return _no_cache_ui_file("index.html", "text/html")

    @app.get("/app.js")
    def serve_app_js():
        return _no_cache_ui_file("app.js", "application/javascript")

    @app.get("/events.js")
    def serve_events_js():
        return _no_cache_ui_file("events.js", "application/javascript")

    @app.get("/api.js")
    def serve_api_js():
        return _no_cache_ui_file("api.js", "application/javascript")

    @app.get("/remotion_console.js")
    def serve_remotion_console_js():
        return _no_cache_ui_file("remotion_console.js", "application/javascript")

    @app.get("/storage_manager.js")
    def serve_storage_manager_js():
        return _no_cache_ui_file("storage_manager.js", "application/javascript")

    @app.get("/styles.css")
    def serve_styles_css():
        return _no_cache_ui_file("styles.css", "text/css")

    @app.get("/explainer_video.js")
    def serve_explainer_video_js():
        return _no_cache_ui_file("explainer_video.js", "application/javascript")

    @app.get("/explainer_studio.js")
    def serve_explainer_studio_js():
        return _no_cache_ui_file("explainer_studio.js", "application/javascript")

    @app.get("/video-summary.html")
    def serve_video_summary_html():
        return _no_cache_ui_file("video-summary.html", "text/html")

    @app.get("/video-summary.js")
    def serve_video_summary_js():
        return _no_cache_ui_file("video-summary.js", "application/javascript")

    app.mount("/", StaticFiles(directory=str(UI_DIR), html=True), name="ui")
