"""API routes for browsing and rendering doorlessai/explainer-video templates."""
from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from core.config import PROJECTS_DIR, ROOT
from core.logging_setup import log
from core.project_manager import atomic_write_json
from generators.antigravity_bridge import (
    EXPLAINER_VISUAL_QA,
    build_antigravity_prompt,
    create_antigravity_conversation,
    save_video_spec,
)

router = APIRouter(prefix="/api/explainer", tags=["explainer"])

EXPLAINER_ROOT = ROOT / "explainer-video"
STYLES_DIR = EXPLAINER_ROOT / "styles"
CARDS_DIR = EXPLAINER_ROOT / "docs" / "cards"
DEMOS_OUT_DIR = PROJECTS_DIR / "explainer_demos"

SLUG_RE = re.compile(r"^[a-z0-9-]+$")
PROCEDURAL_BGM_IDS = {
    "editorial_pulse",
    "minimal_pad",
    "cyber_grid",
    "docu_drone",
    "bento_warm",
    "finance_drive",
}

BGM_PRESETS: list[dict[str, str]] = [
    {"id": "auto", "label": "Auto (Match Style Default)", "description": "Use the selected template's default procedural BGM bed."},
    {"id": "editorial_pulse", "label": "Editorial Pulse", "description": "Warm rhythmic pluck + chords (Vox / NYT / Swiss)."},
    {"id": "minimal_pad", "label": "Minimal Pad", "description": "Contemplative ambient fifths (Dan Koe / Zen / Math)."},
    {"id": "cyber_grid", "label": "Cyber Grid", "description": "Crisp synth pulse (AI pipelines / CLI / Blueprint / 3D Globe)."},
    {"id": "docu_drone", "label": "Documentary Drone", "description": "Cinematic investigative tension (Dossiers / Maps / Chronicles)."},
    {"id": "bento_warm", "label": "Bento Warm", "description": "Bright modern product chords (Bento / Kurzgesagt / SaaS UI)."},
    {"id": "finance_drive", "label": "Finance Drive", "description": "Propulsive minor-seventh pulse (Bloomberg / Wealth / Leaderboards)."},
    {"id": "webapp_ambient", "label": "Webapp Ambient Music Library", "description": "Pick a track from data/music/ in the webapp library."},
    {"id": "none", "label": "None (No BGM)", "description": "Voiceover and/or Foley SFX only."},
]

CAPTION_PRESETS: list[dict[str, str]] = [
    {"id": "auto", "label": "Auto (Match Style)", "description": "Let the template pick the best medium-matched caption style."},
    {"id": "cinema_yellow", "label": "Cinema Yellow", "description": "Criterion / Netflix documentary yellow subtitle bar."},
    {"id": "vox_paper", "label": "Vox Paper", "description": "Editorial highlight strip on crisp paper card."},
    {"id": "kinetic_pop", "label": "Kinetic Pop", "description": "Bold high-energy Shorts/Reels karaoke word pop."},
    {"id": "terminal_cli", "label": "Terminal CLI", "description": "Monospace console readout captions."},
    {"id": "chalk_dust", "label": "Chalk Dust", "description": "MIT / 3Blue1Brown blackboard hand-drawn style."},
    {"id": "swiss_brutal", "label": "Swiss Brutal", "description": "High-contrast Swiss typographic block."},
    {"id": "vhs_osd", "label": "VHS OSD", "description": "Retro camcorder on-screen display typography."},
    {"id": "rpg_pixel", "label": "RPG Pixel", "description": "Retro game dialogue box captions."},
    {"id": "minimal_whisper", "label": "Minimal Whisper", "description": "Ultra-clean subtle cinema subtitle."},
    {"id": "none", "label": "None (No Burned Captions)", "description": "Skip on-screen captions (still export .srt if selected)."},
]

CUT_TRANSITIONS: list[dict[str, str]] = [
    {"id": "auto", "label": "Auto (Match Style)"},
    {"id": "flash", "label": "Warm Flash"},
    {"id": "shutter", "label": "Diagonal Shutter"},
    {"id": "glitch", "label": "RGB Glitch"},
    {"id": "iris", "label": "Cinema Iris"},
    {"id": "paper", "label": "Paper Wipe"},
]

EDGE_TTS_VOICES: list[dict[str, str]] = [
    {"id": "zh-TW-HsiaoChenNeural", "label": "zh-TW-HsiaoChenNeural (台灣女聲 · 曉臻)", "lang": "zh-TW"},
    {"id": "zh-TW-YunJheNeural", "label": "zh-TW-YunJheNeural (台灣男聲 · 雲哲)", "lang": "zh-TW"},
    {"id": "zh-CN-YunxiNeural", "label": "zh-CN-YunxiNeural (中文男聲 · 云希)", "lang": "zh-CN"},
    {"id": "zh-CN-XiaoxiaoNeural", "label": "zh-CN-XiaoxiaoNeural (中文女聲 · 晓晓)", "lang": "zh-CN"},
    {"id": "en-US-ChristopherNeural", "label": "en-US-ChristopherNeural (EN Male · Christopher)", "lang": "en"},
    {"id": "en-US-AriaNeural", "label": "en-US-AriaNeural (EN Female · Aria)", "lang": "en"},
]

FOLEY_CUES: list[str] = [
    "whoosh",
    "pop",
    "click",
    "keystroke",
    "marker",
    "riser",
    "sub_drop",
    "chime",
    "radar_ping",
    "paper_flip",
    "data_tick",
    "glitch",
    "shutter",
    "stamp",
    # Historical Battle Combat Foley SFX (cached studio WAVs in data/sfx/battle/)
    "war_drum_horn",
    "cavalry_charge",
    "musket_volley",
    "melee_clash",
    "army_march_rout",
    "arrow_barrage",
    "army_war_roar_unison",
    "samurai_kiai_torya",
    "army_crowd_roar_swell",
    "army_charge_roar_fierce",
    "toki_no_koe_eieio",
]

_jobs_lock = threading.Lock()
_render_jobs: dict[str, dict[str, Any]] = {}


class ExplainerRenderDemoRequest(BaseModel):
    style_id: str = Field(..., min_length=1)
    aspect_ratio: str = "16:9"
    fps: int = Field(default=30, ge=12, le=60)
    duration_seconds: float | None = Field(default=None, gt=0, le=600)
    bgm_style: str = "ambient_library"
    bgm_track: str | None = None
    bgm_volume: float = Field(default=0.14, ge=0.0, le=1.0)
    bgm_lowpass_hz: int = Field(default=2200, ge=0, le=20000)
    with_voice: bool = True
    skip_qa: bool = False


class ExplainerRestyleProjectRequest(BaseModel):
    style_id: str = Field(..., min_length=1)
    model: str = "pro"


class StoryboardSceneUpdate(BaseModel):
    sceneIndex: int
    id: str = ""
    actIndex: int = 0
    title: str = ""
    beatRange: list[str] = Field(default_factory=list)
    previewTime: float = 0.0
    camera: str = ""
    visualMetaphor: str = ""
    previewImage: str = ""
    revisionNote: str = ""


class StoryboardSaveRequest(BaseModel):
    status: str = "draft_for_review"
    directorNotes: str = ""
    scenes: list[StoryboardSceneUpdate] = Field(default_factory=list)


class StoryboardCaptureRequest(BaseModel):
    scene_index: int | None = None
    aspect: str = "16:9"


class StoryboardReviseRequest(BaseModel):
    feedback: str = Field(..., min_length=2)
    scene_notes: dict[str, str] = Field(default_factory=dict)
    model: str = "pro"


class StoryboardApproveRenderRequest(BaseModel):
    aspect: str = "16:9"
    fps: int = Field(default=30, ge=12, le=60)


def _is_explainer_project(project_data: dict[str, Any]) -> bool:
    if not isinstance(project_data, dict):
        return False
    settings = project_data.get("settings") if isinstance(project_data.get("settings"), dict) else {}
    return bool(
        project_data.get("project_mode") == "explainer_video"
        or settings.get("project_mode") == "explainer_video"
        or settings.get("explainer_style")
    )


def _validate_slug(style_id: str) -> str:
    clean = (style_id or "").strip().lower()
    if not clean or not SLUG_RE.fullmatch(clean):
        raise HTTPException(status_code=400, detail="Invalid style_id slug")
    return clean


def _has_module(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except Exception:
        return False


def _get_engine_capabilities() -> dict[str, bool]:
    return {
        "node": shutil.which("node") is not None,
        "ffmpeg": shutil.which("ffmpeg") is not None,
        "edge_tts": _has_module("edge_tts"),
        "scipy": _has_module("scipy"),
    }


def _scan_catalog() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    if not STYLES_DIR.exists():
        return [], []
    styles: list[dict[str, Any]] = []
    stations_map: dict[str, dict[str, Any]] = {}

    for entry in sorted(STYLES_DIR.iterdir()):
        if not entry.is_dir():
            continue
        json_path = entry / "style.json"
        if not json_path.exists():
            continue
        try:
            data = json.loads(json_path.read_text(encoding="utf-8"))
        except Exception as exc:
            log.warning("Failed to parse %s: %s", json_path, exc)
            continue

        style_id = str(data.get("id") or entry.name).strip()
        station_id = str(data.get("station") or "other").strip()
        station_en = str(data.get("stationTitleEn") or station_id)
        station_zh = str(data.get("stationTitleZh") or station_en)

        if station_id not in stations_map:
            stations_map[station_id] = {
                "id": station_id,
                "titleEn": station_en,
                "titleZh": station_zh,
                "count": 0,
            }
        stations_map[station_id]["count"] += 1

        card_path = CARDS_DIR / f"{style_id}.webp"
        item = {
            **data,
            "id": style_id,
            "cardUrl": f"/api/explainer/cards/{style_id}" if card_path.exists() else None,
            "hasDemo": (entry / "demo" / "index.html").exists(),
        }
        styles.append(item)

    styles.sort(key=lambda s: (int(s.get("order") or 9999), str(s.get("id") or "")))
    stations = [stations_map[k] for k in sorted(stations_map.keys())]
    return stations, styles


@router.get("/catalog")
def get_explainer_catalog() -> dict[str, Any]:
    """Return all installed explainer-video styles, station categories, capabilities, and options."""
    installed = (EXPLAINER_ROOT / "core" / "runtime" / "stage.js").exists() and STYLES_DIR.exists()
    node_modules_ready = (EXPLAINER_ROOT / "node_modules" / "three").exists() and (
        EXPLAINER_ROOT / "node_modules" / "playwright-core"
    ).exists()
    stations, styles = _scan_catalog() if installed else ([], [])
    return {
        "installed": installed,
        "node_modules_ready": node_modules_ready,
        "engine_capabilities": _get_engine_capabilities(),
        "stations": stations,
        "styles": styles,
        "options": {
            "bgm_presets": BGM_PRESETS,
            "caption_presets": CAPTION_PRESETS,
            "cut_transitions": CUT_TRANSITIONS,
            "edge_tts_voices": EDGE_TTS_VOICES,
            "foley_cues": FOLEY_CUES,
        },
    }


@router.get("/cards/{style_id}")
def get_explainer_card(style_id: str) -> FileResponse:
    """Serve the animated WebP preview card for an explainer-video style."""
    clean = _validate_slug(style_id)
    card_path = CARDS_DIR / f"{clean}.webp"
    if not card_path.exists() or not card_path.is_file():
        raise HTTPException(status_code=404, detail=f"Card preview not found for style '{clean}'")
    return FileResponse(str(card_path), media_type="image/webp")


@router.get("/styles/{style_id}")
def get_explainer_style_detail(style_id: str) -> dict[str, Any]:
    """Return full style.json metadata and STYLE.md director guide for a style."""
    clean = _validate_slug(style_id)
    style_dir = STYLES_DIR / clean
    json_path = style_dir / "style.json"
    if not json_path.exists():
        raise HTTPException(status_code=404, detail=f"Style '{clean}' not found")
    try:
        meta = json.loads(json_path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to read style metadata: {exc}") from exc

    md_path = style_dir / "STYLE.md"
    style_md = ""
    if md_path.exists():
        style_md = md_path.read_text(encoding="utf-8", errors="replace")[:24000]

    card_path = CARDS_DIR / f"{clean}.webp"
    return {
        "style": {
            **meta,
            "id": clean,
            "cardUrl": f"/api/explainer/cards/{clean}" if card_path.exists() else None,
        },
        "style_md": style_md,
        "has_demo": (style_dir / "demo" / "index.html").exists(),
    }


def _update_job(job_id: str, **fields: Any) -> None:
    with _jobs_lock:
        if job_id in _render_jobs:
            _render_jobs[job_id].update(fields)


def _run_subprocess(cmd: list[str], cwd: Path, env: dict[str, str], log_lines: list[str], job_id: str) -> None:
    log_lines.append(f"$ {' '.join(cmd)}")
    _update_job(job_id, logs="\n".join(log_lines[-80:]))
    proc = subprocess.Popen(
        cmd,
        cwd=str(cwd),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert proc.stdout is not None
    for line in proc.stdout:
        stripped = line.rstrip()
        if stripped:
            log_lines.append(stripped)
            _update_job(job_id, logs="\n".join(log_lines[-80:]))
    rc = proc.wait()
    if rc != 0:
        tail = "\n".join(log_lines[-15:])
        raise RuntimeError(f"Command exited with code {rc}:\n{tail}")


def _render_demo_worker(job_id: str, req: ExplainerRenderDemoRequest, style_id: str) -> None:
    out_dir = DEMOS_OUT_DIR / job_id
    out_dir.mkdir(parents=True, exist_ok=True)
    out_mp4 = out_dir / "demo.mp4"
    out_poster = out_dir / "poster.webp"
    aspect = "9:16" if str(req.aspect_ratio).replace("x", ":") == "9:16" else "16:9"
    node_bin = shutil.which("node") or "node"
    env = {**os.environ, "EXPLAINER_PYTHON": sys.executable}
    log_lines: list[str] = []
    note: str | None = None

    try:
        _update_job(job_id, status="running", started_at=datetime.now(timezone.utc).isoformat())
        has_scipy = _has_module("scipy")

        if has_scipy:
            cmd = [
                node_bin,
                "core/build-film.mjs",
                style_id,
                "--aspect",
                aspect,
                "--fps",
                str(req.fps),
                "--out",
                str(out_mp4),
                "--poster",
                str(out_poster),
            ]
            if req.bgm_style in PROCEDURAL_BGM_IDS:
                cmd.extend(["--bgm", req.bgm_style])
            elif req.bgm_style in ("none", "ambient_library", "webapp_ambient"):
                cmd.extend(["--bgm", "none"])
            if not req.with_voice:
                cmd.append("--no-voice")
            if req.skip_qa:
                cmd.append("--skip-qa")
            _run_subprocess(cmd, EXPLAINER_ROOT, env, log_lines, job_id)
        else:
            note = (
                "Rendered visual MP4 & poster via render-video.mjs without procedural BGM/Foley mix "
                "because 'scipy' is not installed in the current Python environment."
            )
            log_lines.append(f"[info] {note}")
            if not req.skip_qa:
                qa_cmd = [node_bin, "core/render/readcheck.mjs", style_id, "--aspect", aspect]
                _run_subprocess(qa_cmd, EXPLAINER_ROOT, env, log_lines, job_id)
            render_cmd = [
                node_bin,
                "core/render/render-video.mjs",
                style_id,
                "--aspect",
                aspect,
                "--fps",
                str(req.fps),
                "--out",
                str(out_mp4),
                "--poster",
                str(out_poster),
            ]
            if req.duration_seconds is not None:
                render_cmd.extend(["--duration", str(req.duration_seconds)])
            _run_subprocess(render_cmd, EXPLAINER_ROOT, env, log_lines, job_id)

        if not out_mp4.exists():
            raise RuntimeError("Render completed without producing demo.mp4")

        _update_job(
            job_id,
            status="completed",
            finished_at=datetime.now(timezone.utc).isoformat(),
            video_url=f"/api/explainer/jobs/{job_id}/video",
            poster_url=f"/api/explainer/jobs/{job_id}/poster" if out_poster.exists() else None,
            note=note,
            logs="\n".join(log_lines[-80:]),
        )
    except Exception as exc:
        log.error("Explainer demo render job %s failed: %s", job_id, exc)
        _update_job(
            job_id,
            status="failed",
            finished_at=datetime.now(timezone.utc).isoformat(),
            error=str(exc),
            note=note,
            logs="\n".join(log_lines[-80:]),
        )


@router.post("/render-demo")
def start_explainer_demo_render(req: ExplainerRenderDemoRequest) -> dict[str, Any]:
    """Queue a local MP4 + poster render for an explainer-video style demo."""
    style_id = _validate_slug(req.style_id)
    demo_html = STYLES_DIR / style_id / "demo" / "index.html"
    if not demo_html.exists():
        raise HTTPException(status_code=404, detail=f"Demo scene not found for style '{style_id}'")
    if not shutil.which("node"):
        raise HTTPException(status_code=503, detail="Node.js is not available on PATH")

    job_id = f"ev_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}"
    with _jobs_lock:
        _render_jobs[job_id] = {
            "job_id": job_id,
            "style_id": style_id,
            "aspect_ratio": "9:16" if str(req.aspect_ratio).replace("x", ":") == "9:16" else "16:9",
            "fps": req.fps,
            "status": "queued",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "started_at": None,
            "finished_at": None,
            "video_url": None,
            "poster_url": None,
            "note": None,
            "error": None,
            "logs": "",
        }

    thread = threading.Thread(
        target=_render_demo_worker,
        args=(job_id, req, style_id),
        daemon=True,
        name=f"explainer-demo-{job_id}",
    )
    thread.start()
    return {"job_id": job_id, "status": "queued"}


@router.get("/jobs/{job_id}")
def get_explainer_job_status(job_id: str) -> dict[str, Any]:
    """Return status, logs, note, error, and media URLs for a demo render job."""
    clean = _validate_slug(job_id.replace("_", "-"))
    _ = clean  # satisfy lint; exact lookup uses job_id
    with _jobs_lock:
        job = _render_jobs.get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found")
        return dict(job)


@router.get("/jobs/{job_id}/video")
def get_explainer_job_video(job_id: str) -> FileResponse:
    """Serve rendered demo MP4 for a completed job."""
    if not re.fullmatch(r"ev_[0-9_a-f]+", job_id):
        raise HTTPException(status_code=400, detail="Invalid job_id")
    video_path = DEMOS_OUT_DIR / job_id / "demo.mp4"
    if not video_path.exists():
        raise HTTPException(status_code=404, detail="Rendered video not found")
    return FileResponse(str(video_path), media_type="video/mp4")


@router.get("/jobs/{job_id}/poster")
def get_explainer_job_poster(job_id: str) -> FileResponse:
    """Serve rendered poster WebP for a completed job."""
    if not re.fullmatch(r"ev_[0-9_a-f]+", job_id):
        raise HTTPException(status_code=400, detail="Invalid job_id")
    poster_path = DEMOS_OUT_DIR / job_id / "poster.webp"
    if not poster_path.exists():
        raise HTTPException(status_code=404, detail="Rendered poster not found")
    return FileResponse(str(poster_path), media_type="image/webp")


@router.post("/projects/{project_id}/rerender-style")
def rerender_explainer_project_style(project_id: str, req: ExplainerRestyleProjectRequest) -> dict[str, Any]:
    """Change ONLY the explainer visual style of an existing explainer_video project and trigger re-render."""
    clean_pid = (project_id or "").strip()
    if not clean_pid or not re.fullmatch(r"[A-Za-z0-9_\-]+", clean_pid):
        raise HTTPException(status_code=400, detail="Invalid project_id")

    project_dir = PROJECTS_DIR / clean_pid
    pj_path = project_dir / "project.json"
    if not pj_path.is_file():
        raise HTTPException(status_code=404, detail=f"Project '{clean_pid}' not found")

    try:
        project_data = json.loads(pj_path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to read project.json: {exc}") from exc

    if not _is_explainer_project(project_data):
        raise HTTPException(
            status_code=400,
            detail="Only explainer_video projects support changing the explainer style.",
        )

    new_style_id = _validate_slug(req.style_id)
    style_json_path = STYLES_DIR / new_style_id / "style.json"
    if not style_json_path.is_file():
        raise HTTPException(status_code=404, detail=f"Explainer style '{new_style_id}' not found")

    try:
        style_meta = json.loads(style_json_path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to read style metadata: {exc}") from exc

    settings = project_data.setdefault("settings", {})
    video_settings = settings.setdefault("video", {})
    prev_style = str(settings.get("explainer_style") or video_settings.get("visual_style") or "").strip()

    style_title = str(style_meta.get("titleEn") or style_meta.get("title") or new_style_id)
    station = str(style_meta.get("station") or "")
    benchmark = str(style_meta.get("benchmark") or style_meta.get("channel") or "")
    if not benchmark and style_meta.get("channelName"):
        handle = style_meta.get("channelHandle") or ""
        benchmark = f"{style_meta['channelName']} ({handle})" if handle else str(style_meta["channelName"])

    settings["project_mode"] = "explainer_video"
    settings["explainer_style"] = new_style_id
    video_settings["visual_style"] = new_style_id
    if benchmark:
        settings["benchmark_channel"] = benchmark
    project_data["updated_at"] = datetime.now().isoformat(timespec="seconds")
    atomic_write_json(pj_path, project_data)

    title = str(project_data.get("title") or project_data.get("topic") or clean_pid)
    aspect_ratio = str(settings.get("aspect_ratio") or video_settings.get("aspect_ratio") or "16:9")
    fps = int(video_settings.get("fps") or 30)
    typography = settings.get("typography") if isinstance(settings.get("typography"), dict) else {}

    spec = {
        "project_id": clean_pid,
        "restyle_only": True,
        "previous_style_id": prev_style,
        "style_id": new_style_id,
        "style_title": style_title,
        "station": station,
        "benchmark_channel": benchmark,
        "aspect_ratio": aspect_ratio,
        "fps": fps,
        "typography": typography,
        "mobile_first_design": bool(settings.get("mobile_first_design", True)),
        "cinematic_craft": bool(settings.get("cinematic_craft", True)),
        "animation_quality": str(settings.get("animation_quality") or "museum_grade"),
    }
    spec_path = save_video_spec(mode="explainer_video_restyle", title=title, spec=spec)
    prompt = build_antigravity_prompt(
        mode="explainer_video_restyle",
        title=title,
        spec_path=spec_path,
        spec=spec,
    )
    conv_res = create_antigravity_conversation(
        title=f"[Restyle → {new_style_id}] {title}",
        prompt=prompt,
        tags=["explainer-video", "restyle", new_style_id],
        model=req.model or "pro",
    )

    return {
        "ok": True,
        "project_id": clean_pid,
        "previous_style": prev_style,
        "new_style": new_style_id,
        "style_title": style_title,
        "benchmark_channel": benchmark,
        "spec_path": str(spec_path),
        **conv_res,
    }


# =========================================================================
# Explainer Stage Studio: Storyboard Review Gate & Full Render Endpoints
# =========================================================================
def _validate_project_id(project_id: str) -> tuple[str, Path]:
    clean_pid = (project_id or "").strip()
    if not clean_pid or not re.fullmatch(r"[A-Za-z0-9_\-]+", clean_pid):
        raise HTTPException(status_code=400, detail="Invalid project_id")
    pdir = PROJECTS_DIR / clean_pid
    if not pdir.is_dir():
        raise HTTPException(status_code=404, detail=f"Project '{clean_pid}' not found")
    return clean_pid, pdir


def _load_or_synthesize_storyboard(clean_pid: str, pdir: Path) -> dict[str, Any]:
    sb_path = pdir / "storyboard.json"
    if sb_path.is_file():
        try:
            return json.loads(sb_path.read_text(encoding="utf-8"))
        except Exception as exc:
            log.warning("Failed to parse %s: %s", sb_path, exc)

    pj_path = pdir / "project.json"
    pj = json.loads(pj_path.read_text(encoding="utf-8")) if pj_path.is_file() else {}
    tl_path = pdir / "timeline.json"
    tl = json.loads(tl_path.read_text(encoding="utf-8")) if tl_path.is_file() else {}

    scenes: list[dict[str, Any]] = []
    chapters = tl.get("chapters") or []
    for idx, ch in enumerate(chapters, 1):
        st = float(ch.get("start") or 0.0)
        en = float(ch.get("end") or (st + 10.0))
        mid = round(st + (en - st) * 0.35, 2)
        scenes.append({
            "sceneIndex": idx,
            "id": str(ch.get("id") or f"scene_{idx:02d}"),
            "actIndex": int(ch.get("index") or (idx - 1)),
            "title": f"Scene {idx} · {ch.get('title') or ch.get('short') or f'Act {idx}'}",
            "beatRange": [],
            "previewTime": mid,
            "camera": "Dynamic 3D camera choreography",
            "visualMetaphor": str(ch.get("title") or ""),
            "previewImage": f"storyboard/scene_{idx:02d}.png",
            "revisionNote": "",
        })
    return {
        "projectId": clean_pid,
        "title": str(pj.get("title") or pj.get("topic") or clean_pid),
        "styleId": str((pj.get("settings") or {}).get("explainer_style") or ""),
        "aspect": str((pj.get("settings") or {}).get("aspect_ratio") or "16:9"),
        "directorNotes": "",
        "status": "draft_for_review",
        "scenes": scenes,
    }


@router.get("/studio/projects")
def list_explainer_studio_projects() -> dict[str, Any]:
    """List all explainer_video projects for the Explainer Stage Studio."""
    items: list[dict[str, Any]] = []
    if PROJECTS_DIR.is_dir():
        for entry in sorted(PROJECTS_DIR.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
            if not entry.is_dir() or entry.name.startswith(".") or entry.name == "explainer_demos":
                continue
            pj_path = entry / "project.json"
            if not pj_path.is_file():
                continue
            try:
                pdata = json.loads(pj_path.read_text(encoding="utf-8"))
            except Exception:
                continue
            if not _is_explainer_project(pdata) and not (entry / "index.html").is_file():
                continue
            sb_path = entry / "storyboard.json"
            sb_status = "none"
            scene_count = 0
            if sb_path.is_file():
                try:
                    sb = json.loads(sb_path.read_text(encoding="utf-8"))
                    sb_status = str(sb.get("status") or "draft_for_review")
                    scene_count = len(sb.get("scenes") or [])
                except Exception:
                    sb_status = "draft_for_review"
            settings = pdata.get("settings") if isinstance(pdata.get("settings"), dict) else {}
            items.append({
                "id": entry.name,
                "title": str(pdata.get("title") or pdata.get("topic") or entry.name),
                "style_id": str(settings.get("explainer_style") or (settings.get("video") or {}).get("visual_style") or ""),
                "state": str(pdata.get("state") or "draft"),
                "duration": float(pdata.get("total_duration_seconds") or 0.0),
                "updated_at": str(pdata.get("updated_at") or ""),
                "has_index_html": (entry / "index.html").is_file(),
                "has_storyboard": sb_path.is_file(),
                "storyboard_status": sb_status,
                "scene_count": scene_count,
                "has_final_mp4": (entry / "final" / f"{entry.name}.mp4").is_file(),
            })
    return {"projects": items}


def _fmt_tc(sec: float | int | None) -> str:
    """Format seconds as MM:SS.d timecode string."""
    val = max(0.0, float(sec or 0.0))
    mins = int(val // 60)
    rem = val - mins * 60
    return f"{mins:02d}:{rem:04.1f}"


def _load_json_safe(path: Path, default: Any) -> Any:
    if not path.is_file():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


@router.get("/studio/projects/{project_id}/storyboard")
def get_explainer_storyboard(project_id: str) -> dict[str, Any]:
    """Return storyboard.json + resolved preview image URLs, scene timestamps, and final MP4 URL."""
    clean_pid, pdir = _validate_project_id(project_id)
    sb = _load_or_synthesize_storyboard(clean_pid, pdir)
    tl = _load_json_safe(pdir / "audio" / "timeline.json", {})
    if not tl:
        tl = _load_json_safe(pdir / "timeline.json", {})
    pj = _load_json_safe(pdir / "project.json", {})

    chapters = tl.get("chapters") if isinstance(tl.get("chapters"), list) else []
    chapter_by_id: dict[str, dict[str, Any]] = {}
    chapter_by_idx: dict[int, dict[str, Any]] = {}
    for i, ch in enumerate(chapters, 1):
        if not isinstance(ch, dict):
            continue
        cid = str(ch.get("id") or "")
        if cid:
            chapter_by_id[cid] = ch
        cidx = int(ch.get("index") or i)
        chapter_by_idx[cidx] = ch

    raw_beats = tl.get("beats") if isinstance(tl.get("beats"), list) else []
    beat_by_id: dict[str, dict[str, Any]] = {}
    for b in raw_beats:
        if isinstance(b, dict) and b.get("id"):
            beat_by_id[str(b["id"])] = b

    scenes_out = []
    for idx, sc in enumerate(sb.get("scenes") or [], 1):
        s_idx = int(sc.get("sceneIndex") or idx)
        s_id = str(sc.get("id") or f"s{s_idx:02d}")
        rel = str(sc.get("previewImage") or f"storyboard/scene_{s_idx:02d}.png").replace("\\", "/")
        fname = Path(rel).name
        img_file = pdir / rel
        exists = img_file.is_file()
        mtime = int(img_file.stat().st_mtime) if exists else 0

        ch = chapter_by_id.get(s_id) or chapter_by_idx.get(s_idx) or {}
        beat_range = sc.get("beatRange") if isinstance(sc.get("beatRange"), list) else []
        matched_range_beats = [beat_by_id[str(bid)] for bid in beat_range if str(bid) in beat_by_id]

        start: float | None = float(sc["start"]) if sc.get("start") is not None else None
        end: float | None = float(sc["end"]) if sc.get("end") is not None else None
        if start is None and ch.get("start") is not None:
            start = float(ch["start"])
        if end is None and ch.get("end") is not None:
            end = float(ch["end"])
        if (start is None or end is None) and matched_range_beats:
            r_starts = [float(b.get("start") or 0.0) for b in matched_range_beats]
            r_ends = [
                float(b["end"]) if b.get("end") is not None else (float(b.get("start") or 0.0) + float(b.get("duration") or 0.0))
                for b in matched_range_beats
            ]
            if start is None:
                start = min(r_starts)
            if end is None:
                end = max(r_ends)
        if start is None:
            start = float(sc.get("previewTime") or 0.0)
        if end is None:
            end = start

        duration = round(max(0.0, end - start), 2)
        sc_beats = []
        source_beats = matched_range_beats if matched_range_beats else [
            b for b in raw_beats
            if isinstance(b, dict)
            and (
                str(b.get("chapterId") or b.get("sceneId") or "") == s_id
                or (end > start and start - 0.15 <= float(b.get("start") or -1.0) < end - 0.05)
            )
        ]
        for b in source_beats:
            b_start = round(float(b.get("start") or 0.0), 2)
            b_dur = round(float(b.get("duration") or max(0.0, float(b.get("end") or b_start) - b_start)), 2)
            b_end = round(float(b["end"]) if b.get("end") is not None else (b_start + b_dur), 2)
            sc_beats.append({
                "id": str(b.get("id") or ""),
                "start": b_start,
                "end": b_end,
                "duration": b_dur,
                "timecode": _fmt_tc(b_start),
                "text": str(b.get("text") or b.get("narration") or "").strip(),
            })

        scenes_out.append({
            **sc,
            "start": round(start, 2),
            "end": round(end, 2),
            "duration": duration,
            "timeRange": f"{_fmt_tc(start)} – {_fmt_tc(end)}",
            "beats": sc_beats,
            "previewImage": rel,
            "previewExists": exists,
            "previewUrl": f"/api/explainer/studio/projects/{clean_pid}/storyboard/image/{fname}?v={mtime}" if exists else None,
        })

    final_mp4 = pdir / "final" / f"{clean_pid}.mp4"
    has_final = final_mp4.is_file()
    final_url = f"/api/projects/{clean_pid}/video?v={int(final_mp4.stat().st_mtime)}" if has_final else None
    total_dur = round(float(tl.get("duration") or pj.get("total_duration_seconds") or 0.0), 2)

    return {
        "projectId": clean_pid,
        "hasIndexHtml": (pdir / "index.html").is_file(),
        "hasMasterAudio": (pdir / "audio" / "master_mix.wav").is_file(),
        "hasFinalMp4": has_final,
        "finalMp4Url": final_url,
        "totalDuration": total_dur,
        "storyboard": {**sb, "scenes": scenes_out},
    }


@router.get("/studio/projects/{project_id}/storyboard/image/{filename}")
def get_explainer_storyboard_image(project_id: str, filename: str) -> FileResponse:
    """Serve a captured storyboard PNG/WebP frame for visual review in the Webapp."""
    clean_pid, pdir = _validate_project_id(project_id)
    if not re.fullmatch(r"[A-Za-z0-9_\-]+\.(png|webp|jpg|jpeg)", filename or "", re.IGNORECASE):
        raise HTTPException(status_code=400, detail="Invalid storyboard image filename")
    img_path = pdir / "storyboard" / filename
    if not img_path.is_file():
        raise HTTPException(status_code=404, detail="Storyboard preview image not found")
    ext = img_path.suffix.lower()
    mt = "image/webp" if ext == ".webp" else ("image/jpeg" if ext in (".jpg", ".jpeg") else "image/png")
    return FileResponse(str(img_path), media_type=mt)


@router.put("/studio/projects/{project_id}/storyboard")
def save_explainer_storyboard(project_id: str, req: StoryboardSaveRequest) -> dict[str, Any]:
    """Save user edits to storyboard.json (camera, visual metaphor, previewTime, notes, status)."""
    clean_pid, pdir = _validate_project_id(project_id)
    sb = _load_or_synthesize_storyboard(clean_pid, pdir)
    sb["status"] = req.status or sb.get("status") or "draft_for_review"
    sb["directorNotes"] = req.directorNotes
    sb["scenes"] = [s.model_dump() for s in req.scenes]
    sb["updatedAt"] = datetime.now().isoformat(timespec="seconds")
    atomic_write_json(pdir / "storyboard.json", sb)
    return {"ok": True, "projectId": clean_pid, "status": sb["status"], "sceneCount": len(sb["scenes"])}


@router.post("/studio/projects/{project_id}/storyboard/capture")
def capture_explainer_storyboard_frames(project_id: str, req: StoryboardCaptureRequest) -> dict[str, Any]:
    """Rapidly capture 1920x1080 storyboard preview PNGs from projects/<id>/index.html (~5s)."""
    clean_pid, pdir = _validate_project_id(project_id)
    html_path = pdir / "index.html"
    if not html_path.is_file():
        raise HTTPException(status_code=400, detail="Project index.html not found; build 3D scene first.")

    sb = _load_or_synthesize_storyboard(clean_pid, pdir)
    scenes = sb.get("scenes") or []
    if not scenes:
        raise HTTPException(status_code=400, detail="Storyboard has no scenes to capture.")

    target_scenes = [s for s in scenes if req.scene_index is None or int(s.get("sceneIndex") or 0) == req.scene_index]
    if not target_scenes:
        raise HTTPException(status_code=404, detail=f"Scene {req.scene_index} not found in storyboard.")

    (pdir / "storyboard").mkdir(parents=True, exist_ok=True)
    # Persist storyboard.json if it was synthesized
    if not (pdir / "storyboard.json").is_file():
        atomic_write_json(pdir / "storyboard.json", sb)

    aspect = "9:16" if (req.aspect or "").strip() == "9:16" else "16:9"
    width, height = (1080, 1920) if aspect == "9:16" else (1920, 1080)
    shots_payload = [
        {"t": float(s.get("previewTime") or 0.5), "out": str((pdir / str(s.get("previewImage") or f"storyboard/scene_{int(s.get('sceneIndex') or 1):02d}.png")).resolve())}
        for s in target_scenes
    ]
    node_script = f"""
import {{ startStaticServer, REPO_ROOT }} from {json.dumps((EXPLAINER_ROOT / "core/render/server.mjs").as_uri())};
import {{ launchHeadlessBrowser }} from {json.dumps((EXPLAINER_ROOT / "core/render/browser.mjs").as_uri())};
const srv = await startStaticServer({{ rootDir: REPO_ROOT, extraMount: {json.dumps(str(pdir))} }});
const browser = await launchHeadlessBrowser();
try {{
  const ctx = await browser.newContext({{ viewport: {{ width: {width}, height: {height} }}, deviceScaleFactor: 1 }});
  const page = await ctx.newPage();
  await page.goto(`${{srv.baseUrl}}/external/index.html?aspect={aspect}&capture=1`, {{ waitUntil: "networkidle" }});
  await page.waitForFunction(() => window.READY === true && typeof window.seekTo === "function", null, {{ timeout: 25000 }});
  for (const shot of {json.dumps(shots_payload)}) {{
    await page.evaluate((sec) => window.seekTo(sec), shot.t);
    await page.screenshot({{ path: shot.out, type: "png" }});
  }}
  await ctx.close();
}} finally {{
  await browser.close();
  await srv.close();
}}
"""
    res = subprocess.run(
        ["node", "--input-type=module", "-e", node_script],
        cwd=str(EXPLAINER_ROOT),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=90,
    )
    if res.returncode != 0:
        raise HTTPException(status_code=500, detail=f"Storyboard capture failed: {res.stderr[-600:]}")
    return {"ok": True, "captured": len(target_scenes), "projectId": clean_pid}


@router.post("/studio/projects/{project_id}/storyboard/revise")
def revise_explainer_storyboard(project_id: str, req: StoryboardReviseRequest) -> dict[str, Any]:
    """Send storyboard review feedback to Antigravity to refine specific 3D scenes & regenerate previews."""
    clean_pid, pdir = _validate_project_id(project_id)
    sb = _load_or_synthesize_storyboard(clean_pid, pdir)
    lines = [
        f"請針對 Explainer Video 專案 `projects/{clean_pid}/` 的分鏡圖與 3D 場景 (`index.html` 與 `storyboard.json`) 進行以下修改：",
        "",
        f"### 整體修改意見",
        req.feedback.strip(),
    ]
    if req.scene_notes:
        lines.append("\n### 各分鏡指定調整")
        for k, v in req.scene_notes.items():
            if str(v or "").strip():
                lines.append(f"- **Scene {k}**：{str(v).strip()}")
    lines.extend([
        "",
        "### 完成標準",
        EXPLAINER_VISUAL_QA,
        f"1. 修改 `projects/{clean_pid}/index.html` 對應 3D 場景並同步更新 `projects/{clean_pid}/storyboard.json`；全程維持**博物館級寫實精緻 3D 與動畫工藝標準**（多部件雕塑模型與人物、共享程序化 PBR/bump 紋理、完整高程貼合零沉陷、鮮活二次動態與煙硝／揚塵特效，嚴禁退回粗糙方塊或單一球體）。",
        f"2. 執行 `node explainer-video/core/render/readcheck.mjs projects/{clean_pid}/index.html --aspect both` 確保通過 QA。",
        f"3. 重新擷取更新後的分鏡預覽圖至 `projects/{clean_pid}/storyboard/`，等待使用者在 Webapp Explainer Stage Studio 審核通過後再渲染全片 MP4。",
    ])
    conv_res = create_antigravity_conversation(
        title=f"[Storyboard Revise] {sb.get('title') or clean_pid}",
        prompt="\n".join(lines),
        tags=["explainer-video", "storyboard-revise", clean_pid],
        model=req.model or "pro",
    )
    return {"ok": True, "projectId": clean_pid, **conv_res}


def _studio_full_render_worker(job_id: str, clean_pid: str, pdir: Path, aspect: str, fps: int) -> None:
    def _upd(**kw: Any) -> None:
        with _jobs_lock:
            if job_id in _render_jobs:
                _render_jobs[job_id].update(kw)

    _upd(status="running", note="Checking visual cues, then rendering the approved storyboard...")
    try:
        out_mp4 = pdir / "final" / f"{clean_pid}.mp4"
        out_poster = pdir / "output" / "poster.webp"
        audio_wav = pdir / "audio" / "master_mix.wav"
        cmd = [
            "node",
            str(EXPLAINER_ROOT / "core/render/render-video.mjs"),
            str(pdir / "index.html"),
            "--aspect", aspect,
            "--fps", str(fps),
            "--out", str(out_mp4),
            "--poster", str(out_poster),
        ]
        if audio_wav.is_file():
            cmd.extend(["--audio", str(audio_wav)])
        proc = subprocess.run(cmd, cwd=str(EXPLAINER_ROOT), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              text=True, encoding="utf-8", errors="replace")
        if proc.returncode != 0:
            _upd(status="failed", error=(proc.stderr or proc.stdout)[-800:])
            return
        # Update project.json timestamp
        pj_path = pdir / "project.json"
        if pj_path.is_file():
            pdata = json.loads(pj_path.read_text(encoding="utf-8"))
            ts = datetime.now().isoformat(timespec="seconds")
            pdata["updated_at"] = ts
            pdata["completed_at"] = ts
            pdata["state"] = "completed"
            atomic_write_json(pj_path, pdata)
        _upd(status="completed", note="Full 1080p MP4 render completed!", video_url=f"/api/projects/{clean_pid}/video")
    except Exception as exc:
        _upd(status="failed", error=str(exc))


@router.post("/studio/projects/{project_id}/storyboard/approve-render")
def approve_and_render_explainer_storyboard(project_id: str, req: StoryboardApproveRenderRequest) -> dict[str, Any]:
    """Approve storyboard.json and launch background full 1080p MP4 render."""
    clean_pid, pdir = _validate_project_id(project_id)
    if not (pdir / "index.html").is_file():
        raise HTTPException(status_code=400, detail="Missing index.html")
    sb = _load_or_synthesize_storyboard(clean_pid, pdir)
    sb["status"] = "approved"
    sb["approvedAt"] = datetime.now().isoformat(timespec="seconds")
    atomic_write_json(pdir / "storyboard.json", sb)

    job_id = f"ev_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
    with _jobs_lock:
        _render_jobs[job_id] = {
            "job_id": job_id,
            "project_id": clean_pid,
            "status": "queued",
            "note": "Storyboard approved. Queued for 1080p MP4 render...",
            "error": None,
            "video_url": None,
        }
    th = threading.Thread(
        target=_studio_full_render_worker,
        args=(job_id, clean_pid, pdir, req.aspect, req.fps),
        daemon=True,
        name=f"explainer-studio-render-{job_id}",
    )
    th.start()
    return {"ok": True, "job_id": job_id, "status": "queued", "projectId": clean_pid}
