"""Draft and final video rendering endpoints."""
from __future__ import annotations

import os
from fastapi import APIRouter, BackgroundTasks, Body

from core.pipeline_jobs import get_project, queue_pipeline_job
from core.project_manager import Project
from rendering.ffmpeg_renderer import all_scenes_have_real_images, render_project, project_render_fingerprint, scene_has_real_image, missing_real_images_error, validate_active_scene_narration, RenderError


router = APIRouter()


@router.post("/api/projects/{project_id}/render_draft")
def render_draft(project_id: str, background_tasks: BackgroundTasks):
    project = get_project(project_id)

    def prepare(target: Project):
        target.data.activity = "Rendering low-resolution draft preview..."

    def do_render(pipeline):
        render_project(project, draft=True, cancel=pipeline.is_cancelled)
        project.data.activity = "Draft render ready"
        project.data.outputs["draft"] = "final/draft_preview.mp4"

    if not queue_pipeline_job(
        project,
        background_tasks,
        do_render,
        prepare=prepare,
        success_state="idle",
    ):
        return {"status": "already_running"}
    return {"status": "rendering_draft"}


@router.post("/api/projects/{project_id}/fast_rerender_video")
def fast_rerender_video_endpoint(
    project_id: str,
    background_tasks: BackgroundTasks,
    keep_image_scene_ids: list[int] = Body(default=[]),
):
    project = get_project(project_id)
    if project.data.state == "running":
        return {"status": "already_running"}
    previous_signature = project.data.outputs.get("fast_rerender_signature")
    final_video = project.abs(project.data.outputs.get("final"))
    if (
        previous_signature
        and final_video
        and final_video.is_file()
        and previous_signature == project_render_fingerprint(project)
    ):
        return {"status": "no_changes"}

    def prepare(target: Project):
        target.data.activity = "Fast re-render: Updating modified scenes & re-stitching 1080p video..."

    def do_render(pipeline):
        from core.models import Status
        # Fast re-render is also a recovery boundary for projects saved by an
        # older server/UI. Normalize scene text again before voice and subtitle
        # generation so stale editorial headers cannot be burned into the video.
        from core.narration_text import normalize_spoken_narration, strip_narration_timing_headers
        from core.base_pipeline import narration_fingerprint
        keep_image_ids = set(keep_image_scene_ids)
        for sc in pipeline.p.scenes:
            if sc.scene_id not in keep_image_ids:
                continue
            image_path = pipeline.p.abs(sc.image.path) if sc.image and sc.image.path else None
            image_meta = (sc.image.meta or {}) if sc.image else {}
            if (
                not image_path
                or not image_path.is_file()
                or image_path.stat().st_size == 0
                or image_meta.get("provider") == "placeholder"
                or image_meta.get("is_placeholder")
                or image_meta.get("fallback")
            ):
                raise RenderError(f"Cannot keep Scene {sc.scene_id}'s image: its existing image file is missing or is a placeholder.")
            sc.image.meta = dict(image_meta)
            sc.image.meta.pop("prompt_stale", None)
            sc.image.meta.pop("image_outdated", None)
            sc.image.status = Status.COMPLETED
            sc.image.error = None
        text_normalized = False
        editorial_only_scene_ids: set[int] = set()
        for sc in pipeline.p.scenes:
            original_narration = sc.narration or ""
            clean_narration = normalize_spoken_narration(original_narration)
            if clean_narration != original_narration:
                sc.narration = clean_narration
                text_normalized = True
                header_only = strip_narration_timing_headers(original_narration) == clean_narration
                if header_only:
                    editorial_only_scene_ids.add(sc.scene_id)
                    audio_path = pipeline.p.abs(sc.audio.path) if sc.audio and sc.audio.path else pipeline.p.path("audio", f"{sc.tag}.wav")
                    if sc.audio and audio_path.exists():
                        sc.audio.status = Status.COMPLETED
                        sc.audio.meta = dict(sc.audio.meta or {})
                        sc.audio.meta.pop("text_outdated", None)
                        sc.audio.meta["narration_hash"] = narration_fingerprint(clean_narration)
                    if sc.animation:
                        animation_path = pipeline.p.abs(sc.animation.path) if sc.animation.path else None
                        if animation_path and animation_path.exists():
                            sc.animation.status = Status.COMPLETED
                        sc.animation.meta = dict(sc.animation.meta or {})
                        sc.animation.meta.pop("audio_outdated", None)
                elif sc.audio:
                    sc.audio.meta = dict(sc.audio.meta or {})
                    sc.audio.meta["text_outdated"] = True
            clean_chunks = [normalize_spoken_narration(chunk or "") for chunk in (sc.subtitle_chunks or [])]
            if clean_chunks != (sc.subtitle_chunks or []):
                sc.subtitle_chunks = clean_chunks
                text_normalized = True
        if text_normalized:
            pipeline.p.save_scenes()

        missing_narration = validate_active_scene_narration(pipeline.p.active_scenes())
        if missing_narration:
            from core.models import Status
            err_msg = f"Cannot render video: every active scene requires dialogue/narration. Missing scenes: {missing_narration}. Please add 台詞/旁白 before rendering."
            pipeline.p.set_stage("render", Status.FAILED, error=err_msg)
            raise RenderError(err_msg)
        for sc in pipeline.p.scenes:
            img_p = pipeline.p.abs(sc.image.path) if (sc.image and sc.image.status == Status.COMPLETED) else None
            anim_p = pipeline.p.abs(sc.animation.path) if (sc.animation and sc.animation.status == Status.COMPLETED) else None
            if img_p and img_p.exists() and anim_p and anim_p.exists():
                if img_p.stat().st_mtime > anim_p.stat().st_mtime:
                    try:
                        anim_p.unlink(missing_ok=True)
                    except Exception:
                        pass
                    sc.animation.status = Status.PENDING
                    if getattr(sc, "media_source", "ai") in ("youtube_snippet", "youtube_screenshot"):
                        sc.media_source = "ai"

            # Check if presenter animation needs invalidation due to outdated audio/narration
            is_presenter_scene = getattr(sc, "is_presenter", False) or sc.visual_type in ("talking_head", "talking_actor")
            if is_presenter_scene and sc.scene_id not in editorial_only_scene_ids:
                aud_p = pipeline.p.abs(sc.audio.path) if (sc.audio and sc.audio.status == Status.COMPLETED) else pipeline.p.path("audio", f"{sc.tag}.wav")
                audio_outdated = bool(
                    (sc.audio and sc.audio.meta and sc.audio.meta.get("text_outdated"))
                    or (sc.animation and sc.animation.meta and sc.animation.meta.get("audio_outdated"))
                )
                if audio_outdated or (aud_p and aud_p.exists() and anim_p and anim_p.exists() and aud_p.stat().st_mtime > anim_p.stat().st_mtime):
                    try:
                        if anim_p and anim_p.exists():
                            anim_p.unlink(missing_ok=True)
                    except Exception:
                        pass
                    sc.animation.status = Status.PENDING
                    if sc.animation.meta is None:
                        sc.animation.meta = {}
                    sc.animation.meta["audio_outdated"] = True

        pipeline.p.save_scenes()
        pipeline.ensure_consistent_project_voice()

        # Re-check presenter scenes after voice consistency run in case new TTS audio was synthesized
        for sc in pipeline.p.scenes:
            if sc.scene_id in editorial_only_scene_ids:
                continue
            if getattr(sc, "is_presenter", False) or sc.visual_type in ("talking_head", "talking_actor"):
                aud_p = pipeline.p.abs(sc.audio.path) if (sc.audio and sc.audio.status == Status.COMPLETED) else pipeline.p.path("audio", f"{sc.tag}.wav")
                anim_p = pipeline.p.abs(sc.animation.path) if (sc.animation and sc.animation.status == Status.COMPLETED) else pipeline.p.path("animation", f"{sc.tag}.mp4")
                if (sc.animation and sc.animation.meta and sc.animation.meta.get("audio_outdated")) or (
                    aud_p and aud_p.exists() and anim_p and anim_p.exists() and aud_p.stat().st_mtime > anim_p.stat().st_mtime
                ):
                    try:
                        if anim_p and anim_p.exists():
                            anim_p.unlink(missing_ok=True)
                    except Exception:
                        pass
                    sc.animation.status = Status.PENDING
                    if sc.animation.meta is None:
                        sc.animation.meta = {}
                    sc.animation.meta["audio_outdated"] = True

        has_pending_anim = any(sc.animation.status == Status.PENDING for sc in pipeline.p.scenes)
        avatar_allowed = pipeline.p.is_avatar_enabled() if hasattr(pipeline.p, "is_avatar_enabled") else (pipeline.p.settings.get("presenter_placement") not in ("none", "off", "disabled", False))
        has_pending_presenter = avatar_allowed and any(
            (getattr(sc, "is_presenter", False) or sc.visual_type in ("talking_head", "talking_actor")) and (
                sc.animation.status != Status.COMPLETED
                or not (pipeline.p.abs(sc.animation.path) if sc.animation and sc.animation.path else None)
                or not os.path.exists(pipeline.p.abs(sc.animation.path))
                or (sc.animation.meta and sc.animation.meta.get("audio_outdated"))
            )
            for sc in pipeline.p.scenes
        )
        # Scene-level state is authoritative here. A stale global PENDING stage
        # must not force every presenter/avatar clip to be regenerated.
        if has_pending_anim or has_pending_presenter:
            pipeline._run_animation()
        pipeline._run_subtitles()
        pipeline._run_render()
        if all_scenes_have_real_images(pipeline.p):
            total_active = len(pipeline.p.active_scenes())
            for st_key in ("prompts", "images"):
                if pipeline.p.stage(st_key).status == Status.PENDING:
                    pipeline.p.set_stage(st_key, Status.COMPLETED, done=total_active, total=total_active)
        project.data.activity = "Final 1080p video successfully updated! Replaced modified scenes."

    if not queue_pipeline_job(project, background_tasks, do_render, prepare=prepare):
        return {"status": "already_running"}
    return {"status": "started", "project_id": project_id}


@router.get("/api/projects/{project_id}/fast_rerender_preview")
def fast_rerender_preview(project_id: str):
    from core.models import Status

    project = get_project(project_id)
    scenes = []
    for sc in project.active_scenes():
        diff = (sc.meta or {}).get("import_diff") or {}
        image_meta = (sc.image.meta or {}) if sc.image else {}
        image_path = project.abs(sc.image.path) if sc.image and sc.image.path else None
        image_is_manual = bool(
            getattr(sc, "is_manual_upload", False)
            or image_meta.get("is_manual_upload")
            or image_meta.get("source") == "manual_upload"
            or image_meta.get("provider") == "manual_upload"
        )
        audio_meta = (sc.audio.meta or {}) if sc.audio else {}
        animation_meta = (sc.animation.meta or {}) if sc.animation else {}
        stages = []
        if image_meta.get("prompt_stale") or image_meta.get("image_outdated") or (sc.image and sc.image.status in (Status.PENDING, Status.FAILED)):
            stages.extend(["Image prompts", "Images"])
        if audio_meta.get("text_outdated") or (sc.audio and sc.audio.status in (Status.PENDING, Status.FAILED)):
            stages.append("Voice")
        if animation_meta.get("audio_outdated") or (sc.animation and sc.animation.status in (Status.PENDING, Status.FAILED)):
            stages.append("Animation / Presenter")
        narration_changed = diff.get("old_narration") != diff.get("new_narration") and diff.get("old_narration") is not None
        if narration_changed:
            stages.append("Subtitles")
        if diff or stages or image_is_manual:
            stages.append("Final render")
            image_meta = (sc.image.meta or {}) if sc.image else {}
            can_keep_image = bool(
                image_path and image_path.is_file() and image_path.stat().st_size > 0
                and image_meta.get("provider") != "placeholder"
                and not image_meta.get("is_placeholder") and not image_meta.get("fallback")
            )
            scenes.append({
                "scene_id": sc.scene_id,
                "narration": sc.narration or "",
                "changed": bool(diff),
                "stages": stages,
                "can_keep_image": can_keep_image,
                "image_needs_update": "Images" in stages,
                "image_is_manual": image_is_manual,
                "image_filename": image_meta.get("filename") or image_meta.get("title") or "Manual upload",
                "image_url": f"/media/{project_id}/{sc.image.path}?t={image_path.stat().st_mtime_ns}" if can_keep_image and image_path else None,
            })
    return {"state": project.data.state, "scenes": scenes}


@router.post("/api/projects/{project_id}/render_final")
def render_final(project_id: str, background_tasks: BackgroundTasks):
    project = get_project(project_id)

    def prepare(target: Project):
        target.data.activity = "Starting final video assembly & rendering..."

    def do_render(pipeline):
        missing_narration = validate_active_scene_narration(pipeline.p.active_scenes())
        if missing_narration:
            from core.models import Status
            err_msg = f"Cannot render video: every active scene requires dialogue/narration. Missing scenes: {missing_narration}. Please add 台詞/旁白 before rendering."
            pipeline.p.set_stage("render", Status.FAILED, error=err_msg)
            raise RenderError(err_msg)
        missing_images = [sc.scene_id for sc in pipeline.p.active_scenes() if not scene_has_real_image(pipeline.p, sc)]
        if missing_images:
            from core.models import Status
            err_msg = missing_real_images_error(pipeline.p, pipeline.p.active_scenes())
            pipeline.p.set_stage("render", Status.FAILED, error=err_msg)
            raise RenderError(err_msg)
        pipeline._run_subtitles()
        pipeline._run_render()
        project.data.activity = "Final 1080p video render complete!"

    if not queue_pipeline_job(project, background_tasks, do_render, prepare=prepare):
        return {"status": "already_running"}
    return {"status": "rendering_final"}
