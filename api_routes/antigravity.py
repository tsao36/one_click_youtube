"""API routes for launching Antigravity conversations from the webapp control center."""
from __future__ import annotations

import json
import re
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from core.config import PROJECTS_DIR
from generators.antigravity_bridge import (
    build_antigravity_prompt,
    create_antigravity_conversation,
    get_antigravity_connection_info,
    resolve_project_id,
    save_video_spec,
)

router = APIRouter(prefix="/api/antigravity", tags=["antigravity"])


class CreateAntigravityVideoRequest(BaseModel):
    mode: str = Field(..., description="documentary_creator | documentary_creator_antigravity | shorts_studio_antigravity | short_from_project_antigravity | remotion_data_journalism | remotion_dual_host | explainer_video")
    title: str = Field(..., min_length=1)
    spec: dict[str, Any] = Field(default_factory=dict)
    model: str = "pro"
    tags: list[str] = Field(default_factory=list)


class CreateShortFromProjectRequest(BaseModel):
    short_purpose: str = Field(default="lure_for_long", description="lure_for_long | standalone")
    privacy_status: str = Field(default="", description="public | unlisted | private (auto when empty)")
    max_duration_seconds: int = Field(default=58, ge=15, le=180)
    auto_upload_youtube: bool = Field(default=True)
    custom_instructions: str = Field(default="")
    model: str = Field(default="pro")


@router.get("/status")
def antigravity_status() -> dict[str, Any]:
    """Return whether Antigravity LS environment variables are present (never exposes CSRF token)."""
    info = get_antigravity_connection_info()
    return {
        "connected": info["connected"],
        "has_address": bool(info["address"]),
        "has_token": bool(info["csrf_token"]),
        "has_project_id": bool(info["project_id"]),
    }


@router.post("/create-video-conversation")
def create_video_conversation(req: CreateAntigravityVideoRequest) -> dict[str, Any]:
    """Persist structured spec JSON and open a new Antigravity conversation (or fallback prompt)."""
    clean_title = req.title.strip() or "Antigravity Video Project"
    spec_copy = dict(req.spec or {})
    spec_path = save_video_spec(mode=req.mode, title=clean_title, spec=spec_copy)
    project_id = resolve_project_id(req.mode, clean_title, spec_copy, spec_path)
    spec_copy["project_id"] = project_id
    prompt = build_antigravity_prompt(
        mode=req.mode,
        title=clean_title,
        spec_path=spec_path,
        spec=spec_copy,
    )
    tags = req.tags or ["remotion-studio", req.mode]
    res = create_antigravity_conversation(
        title=clean_title,
        prompt=prompt,
        tags=tags,
        model=req.model,
    )
    return {
        **res,
        "project_id": project_id,
        "spec_path": str(spec_path),
    }


@router.post("/projects/{project_id}/create-short-prompt")
def create_short_prompt_from_project(project_id: str, req: CreateShortFromProjectRequest) -> dict[str, Any]:
    """Create an Antigravity prompt/conversation to adapt an existing project into a YouTube Short and auto-upload it."""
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

    settings = project_data.get("settings") if isinstance(project_data.get("settings"), dict) else {}
    outputs = project_data.get("outputs") if isinstance(project_data.get("outputs"), dict) else {}

    source_title = str(project_data.get("title") or project_data.get("topic") or clean_pid).strip()
    short_title = f"{source_title} — YouTube Shorts"

    short_purpose = (req.short_purpose or "lure_for_long").strip().lower()
    if short_purpose not in ("standalone", "lure_for_long"):
        short_purpose = "lure_for_long"

    privacy_status = (req.privacy_status or "").strip().lower()
    if privacy_status not in ("public", "unlisted", "private"):
        privacy_status = "unlisted" if short_purpose == "lure_for_long" else "public"

    final_rel = str(outputs.get("external_archive_path") or outputs.get("final") or "").strip()
    if final_rel and not (":" in final_rel or final_rel.startswith("\\\\") or final_rel.startswith("projects/")):
        source_video_path = f"projects/{clean_pid}/{final_rel}"
    else:
        source_video_path = final_rel

    voice_profile = str(
        settings.get("voice_profile")
        or (settings.get("voice") or {}).get("profile")
        or ""
    ).strip()
    language = str(settings.get("language") or "Traditional Chinese").strip()
    source_project_mode = str(
        project_data.get("project_mode")
        or settings.get("project_mode")
        or ""
    ).strip()

    linked_video_id = str(outputs.get("youtube_video_id") or "").strip()
    linked_video_url = str(outputs.get("youtube_url") or "").strip()
    if linked_video_id and not linked_video_url:
        linked_video_url = f"https://www.youtube.com/watch?v={linked_video_id}"

    spec: dict[str, Any] = {
        "source_project_id": clean_pid,
        "source_project_dir": f"projects/{clean_pid}",
        "source_title": source_title,
        "source_video_path": source_video_path,
        "source_project_mode": source_project_mode,
        "topic": source_title,
        "language": language,
        "voice_profile": voice_profile,
        "aspect_ratio": "9:16",
        "resolution": "1080x1920",
        "max_duration_seconds": int(req.max_duration_seconds),
        "project_mode": "shorts_via_antigravity",
        "short_purpose": short_purpose,
        "linked_long_project_id": clean_pid if short_purpose == "lure_for_long" else "",
        "linked_long_video_id": linked_video_id if short_purpose == "lure_for_long" else "",
        "linked_long_video_title": source_title if short_purpose == "lure_for_long" else "",
        "linked_long_video_url": linked_video_url if short_purpose == "lure_for_long" else "",
        "auto_upload_youtube": bool(req.auto_upload_youtube),
        "privacy_status": privacy_status,
        "custom_instructions": (req.custom_instructions or "").strip(),
        "mobile_first_design": True,
    }

    spec_path = save_video_spec(mode="short_from_project_antigravity", title=short_title, spec=spec)
    short_project_id = resolve_project_id("short_from_project_antigravity", short_title, spec, spec_path)
    spec["project_id"] = short_project_id
    prompt = build_antigravity_prompt(
        mode="short_from_project_antigravity",
        title=short_title,
        spec_path=spec_path,
        spec=spec,
    )
    res = create_antigravity_conversation(
        title=short_title,
        prompt=prompt,
        tags=["antigravity-studio", "short_from_project_antigravity", "youtube-shorts"],
        model=req.model or "pro",
    )
    return {
        **res,
        "project_id": short_project_id,
        "source_project_id": clean_pid,
        "short_purpose": short_purpose,
        "privacy_status": privacy_status,
        "auto_upload_youtube": bool(req.auto_upload_youtube),
        "spec_path": str(spec_path),
    }
