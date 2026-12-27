"""API routes for zero-token Antigravity / Codex prompt handoff."""
from __future__ import annotations

import re
from typing import Any

from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import BaseModel, Field

from agents.trend_researcher import load_topic_queue
from core.config import PROJECTS_DIR
from core.prompt_handoff import (
    apply_handoff_result,
    build_stage_prompt,
    build_topic_discover_prompt,
    import_topic_queue_item,
)
from core.project_manager import Project

router = APIRouter(tags=["prompt_handoff"])

_PROJECT_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_\-]{0,127}$")


def _load_project_or_404(project_id: str) -> Project:
    clean = (project_id or "").strip()
    if not clean or not _PROJECT_ID_RE.fullmatch(clean):
        raise HTTPException(status_code=400, detail="Invalid project_id")
    if not (PROJECTS_DIR / clean / "project.json").is_file():
        raise HTTPException(status_code=404, detail=f"Project '{clean}' not found")
    return Project(clean)


class PromptHandoffRequest(BaseModel):
    task: str = Field(..., description="stage14 | research | world_setting | fact_check | script | script_fact_check | scenes | prompts | visual_plan | scene_alignment | youtube_metadata | thumbnail_copy")
    agent_target: str = Field(default="antigravity", description="antigravity | codex")
    extra: dict[str, Any] = Field(default_factory=dict)


class ApplyPromptHandoffRequest(BaseModel):
    task: str
    raw_json: str = Field(..., min_length=1)
    start_stage5: bool = False
    extra: dict[str, Any] = Field(default_factory=dict)


class DiscoverTopicPromptRequest(BaseModel):
    type: str = Field(default="trend", description="trend | ai | history")
    agent_target: str = Field(default="antigravity", description="antigravity | codex")


class ImportTopicQueueRequest(BaseModel):
    raw_json: str = Field(..., min_length=1)
    type: str = Field(default="trend", description="trend | ai | history")


@router.post("/api/projects/{project_id}/prompt-handoff")
def generate_project_prompt_handoff(project_id: str, req: PromptHandoffRequest) -> dict[str, Any]:
    """Generate a ready-to-paste Antigravity or Codex prompt for a Documentary Creator LLM task."""
    p = _load_project_or_404(project_id)
    try:
        return build_stage_prompt(p, req.task, agent_target=req.agent_target, extra=req.extra)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/api/projects/{project_id}/prompt-handoff/apply")
def apply_project_prompt_handoff(
    project_id: str,
    req: ApplyPromptHandoffRequest,
    background_tasks: BackgroundTasks,
) -> dict[str, Any]:
    """Parse and apply JSON returned by Antigravity or Codex back into the project."""
    p = _load_project_or_404(project_id)
    try:
        result = apply_handoff_result(p, req.task, req.raw_json, extra=req.extra)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    started = False
    if req.start_stage5 and req.task.strip().lower() in ("stage14", "prompts"):
        from api_server import queue_pipeline_run
        started = bool(queue_pipeline_run(p, background_tasks))

    return {
        "status": "applied",
        "project_id": p.id,
        "task": req.task.strip().lower(),
        "started_stage5": started,
        **result,
    }


@router.post("/api/topics/discover-prompt")
def discover_topic_prompt(req: DiscoverTopicPromptRequest) -> dict[str, Any]:
    """Return a zero-token Antigravity/Codex prompt for Trend Scout topic discovery."""
    existing = [str(item.get("topic") or "") for item in load_topic_queue() if isinstance(item, dict)]
    return build_topic_discover_prompt(req.type, existing, agent_target=req.agent_target)


@router.post("/api/topics/queue/import")
def import_topic_queue(req: ImportTopicQueueRequest) -> dict[str, Any]:
    """Import topic JSON returned by Antigravity or Codex into the Trend Scout queue."""
    try:
        res = import_topic_queue_item(req.raw_json, topic_type=req.type)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"status": "imported", **res}
