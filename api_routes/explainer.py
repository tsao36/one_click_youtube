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
]

_jobs_lock = threading.Lock()
_render_jobs: dict[str, dict[str, Any]] = {}


class ExplainerRenderDemoRequest(BaseModel):
    style_id: str = Field(..., min_length=1)
    aspect_ratio: str = "16:9"
    fps: int = Field(default=30, ge=12, le=60)
    duration_seconds: float | None = Field(default=None, gt=0, le=300)
    bgm_style: str = "auto"
    with_voice: bool = True
    skip_qa: bool = False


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
            elif req.bgm_style == "none":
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
