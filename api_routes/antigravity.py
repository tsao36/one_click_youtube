"""API routes for launching Antigravity conversations from the webapp control center."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, Field

from generators.antigravity_bridge import (
    build_antigravity_prompt,
    create_antigravity_conversation,
    get_antigravity_connection_info,
    save_video_spec,
)

router = APIRouter(prefix="/api/antigravity", tags=["antigravity"])


class CreateAntigravityVideoRequest(BaseModel):
    mode: str = Field(..., description="documentary_creator | documentary_creator_antigravity | shorts_studio_antigravity | remotion_data_journalism | remotion_dual_host | explainer_video")
    title: str = Field(..., min_length=1)
    spec: dict[str, Any] = Field(default_factory=dict)
    model: str = "pro"
    tags: list[str] = Field(default_factory=list)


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
    spec_path = save_video_spec(mode=req.mode, title=clean_title, spec=req.spec)
    prompt = build_antigravity_prompt(
        mode=req.mode,
        title=clean_title,
        spec_path=spec_path,
        spec=req.spec,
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
        "spec_path": str(spec_path),
    }
