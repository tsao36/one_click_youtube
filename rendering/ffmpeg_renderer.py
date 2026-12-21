"""Final assembly with FFmpeg: per-scene clips -> transitions -> narration + ducked music -> subtitles -> MP4."""
from __future__ import annotations

import hashlib
import math
import os
import random
import threading
import uuid
from pathlib import Path
from typing import Callable
import json

from core.config import ROOT
from core.logging_setup import log
from core.models import Scene, Status
from core.project_manager import Project
import re
import subprocess
from generators.music import (
    pick_track,
    plan_music_timeline,
    calculate_calibrated_bgm_level,
    calculate_minimum_ambient_bgm_level,
    STARTING_BGM_LEVEL_DBFS,
)
from providers.images import ImageRequest, PlaceholderImageProvider
from rendering import ken_burns
from rendering.ffmpeg_utils import FFmpegError, duration, run_ffmpeg, video_encoder_args
from rendering.transitions import Slot, build_timeline, total_length, xfade_join

from agents.scene_planner import extract_phase_turn_text
from generators.sfx import ensure_drum_hit_sfx

INTERMEDIATE = [
    "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
    "-threads", "4", "-x264-params", "rc-lookahead=6:threads=4:sync-lookahead=2",
    "-pix_fmt", "yuv420p",
]


def _free_idle_gpu_services() -> None:
    """Release cached ComfyUI models/VRAM and run GC so FFmpeg has ample virtual memory."""
    import gc
    gc.collect()
    try:
        import urllib.request
        req = urllib.request.Request(
            "http://127.0.0.1:8188/free",
            data=b'{"unload_models": true, "free_memory": true}',
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        urllib.request.urlopen(req, timeout=2.0).close()
    except Exception:
        pass


def _ensure_disk_space(current_project: Project) -> None:
    """Clean up temporary render artifacts from other inactive projects when disk space is tight."""
    import shutil
    try:
        projects_root = current_project.dir.parent
        # Always remove stale *.tmp.mp4 or *_chunks in current project temp
        cur_temp = current_project.path("temp")
        if cur_temp.exists():
            for p in cur_temp.rglob("*.tmp.mp4"):
                p.unlink(missing_ok=True)
            for p in cur_temp.glob("*_chunks"):
                shutil.rmtree(p, ignore_errors=True)

        usage = shutil.disk_usage(projects_root)
        free_gb = usage.free / (1024 ** 3)
        if free_gb < 8.0 and projects_root.exists():
            for proj_dir in projects_root.iterdir():
                if not proj_dir.is_dir() or proj_dir.name == current_project.id:
                    continue
                other_temp = proj_dir / "temp"
                if other_temp.exists():
                    shutil.rmtree(other_temp, ignore_errors=True)
                    other_temp.mkdir(exist_ok=True)
            for root_temp in (ROOT / "temp", ROOT / "tmp", ROOT / "remotion-video" / "out" / "renders"):
                if root_temp.exists():
                    shutil.rmtree(root_temp, ignore_errors=True)
                    root_temp.mkdir(parents=True, exist_ok=True)
    except Exception as e:
        log.debug("Disk space cleanup note: %s", e)


class RenderError(RuntimeError):
    pass


def scene_has_real_image(project: Project, sc: Scene) -> bool:
    """Check whether a scene has a real, valid image on disk (not missing, not empty, and not a placeholder fallback)."""
    is_manual_upload = sc.is_manual_upload or (sc.image.meta or {}).get("is_manual_upload") or (sc.image.meta or {}).get("source") == "manual_upload"
    if is_manual_upload and sc.image.path:
        manual_path = project.abs(sc.image.path)
        if manual_path and manual_path.is_file() and manual_path.stat().st_size > 0:
            return True
    if sc.image and (sc.image.meta or {}).get("prompt_stale"):
        return False

    if getattr(sc, "visual_type", "") in ("phase_turn_card", "end_message"):
        return True

    # If the scene is a completed Remotion composition clip, a static image is not expected
    if (
        sc.animation
        and sc.animation.status == Status.COMPLETED
        and sc.animation.path
        and (sc.animation.meta or {}).get("provider") == "remotion"
    ):
        vid_p = project.abs(sc.animation.path)
        if vid_p and vid_p.exists() and vid_p.is_file() and vid_p.stat().st_size > 0:
            return True

    # Resolve image path
    img: Path | None = None
    if sc.image and sc.image.status == Status.COMPLETED and sc.image.path:
        p = project.abs(sc.image.path)
        if p and p.exists() and p.is_file() and p.stat().st_size > 0:
            img = p
    elif sc.image and sc.image.path and sc.image.status != Status.FAILED:
        p = project.abs(sc.image.path)
        if p and p.exists() and p.is_file() and p.stat().st_size > 0:
            img = p
    else:
        def_p = project.path("images", f"{sc.tag}.png")
        if def_p.exists() and def_p.is_file() and def_p.stat().st_size > 0:
            if not sc.image or sc.image.status != Status.FAILED:
                img = def_p

    # For presenter avatar scenes, fallback to avatar portrait image if available
    if not img or not img.exists() or img.stat().st_size == 0:
        s = project.settings
        avatar_allowed = project.is_avatar_enabled() if hasattr(project, "is_avatar_enabled") else bool(
            s.get("avatar_enabled", True) and s.get("presenter_placement") not in ("none", "off", "disabled", False)
        )
        if avatar_allowed and (getattr(sc, "is_presenter", False) or getattr(sc, "visual_type", "") in ("talking_head", "talking_actor")):
            from generators.avatar_generator import AVATARS_DIR, load_avatar
            av = load_avatar(getattr(sc, "avatar_profile", None))
            if av and av.get("name"):
                av_img = AVATARS_DIR / av["name"] / av.get("image_filename", "portrait.png")
                if av_img.exists() and av_img.is_file() and av_img.stat().st_size > 0:
                    img = av_img

    if not img or not img.exists() or not img.is_file() or img.stat().st_size == 0:
        return False

    # Check for placeholder / fallback indicators
    meta = (sc.image.meta or {}) if sc.image else {}
    if meta.get("provider") == "placeholder":
        return False
    if meta.get("is_placeholder") is True or meta.get("fallback") is True:
        return False
    if img.name.endswith("_fallback.png") or "_fallback" in img.stem.lower():
        return False

    return True


def all_scenes_have_real_images(project: Project) -> bool:
    """Return True if project has active scenes and every active scene has a valid real image."""
    scenes = project.active_scenes()
    return bool(scenes) and all(scene_has_real_image(project, sc) for sc in scenes)


def missing_real_images_error(project: Project, scenes: list[Scene]) -> str:
    """Describe missing scene images and surface any recorded generation failure."""
    missing = [sc for sc in scenes if not scene_has_real_image(project, sc)]
    missing_ids = [sc.scene_id for sc in missing]
    message = f"Cannot render video: Scene(s) {missing_ids} do not have a real image."
    errors = list(dict.fromkeys((sc.image.error or "").strip() for sc in missing if sc.image and sc.image.error))
    if errors:
        error = errors[0]
        if "prepayment credits are depleted" in error.lower():
            message += " Image generation failed because Google AI Studio prepaid credits are depleted (402 RESOURCE_EXHAUSTED)."
        else:
            message += f" Image generation failure: {error[:300]}"
    else:
        message += " Please ensure all scenes have real images before rendering."
    return message


def validate_active_scene_narration(scenes: list[Scene]) -> list[int]:
    """Return active scene IDs that have no dialogue/narration."""
    return [sc.scene_id for sc in scenes if getattr(sc, "enabled", True) and not (sc.narration or "").strip()]


def project_timeline(project: Project) -> tuple[list[Scene], list[Slot]]:
    scenes = project.active_scenes()
    missing_narration = validate_active_scene_narration(scenes)
    if missing_narration:
        raise RenderError(
            f"Dialogue/narration is required for every active scene; missing scenes: {missing_narration}. "
            "Please add 台詞/旁白 before rendering."
        )
    missing = [sc.scene_id for sc in scenes if sc.audio.status != Status.COMPLETED or not sc.audio_duration]
    if missing:
        raise RenderError(f"Narration missing for scenes {missing}; run the voice stage first")

    from core.chapter_framework import build_chapter_timeline
    expanded_scenes, slots, _ = build_chapter_timeline(project, scenes=scenes)
    return expanded_scenes, slots


def _shared_image_motion_contexts(scenes: list[Scene], slots: list[Slot], fps: int,
                                 animation_settings: dict | None = None) -> dict[int, dict]:
    """Give adjacent reused stills one shared Ken Burns timeline, including xfade overlap."""
    contexts: dict[int, dict] = {}
    if len(scenes) != len(slots):
        return contexts
    start = 0
    while start < len(scenes):
        end = start + 1
        while end < len(scenes):
            current = scenes[end]
            previous = scenes[end - 1]
            meta = current.image.meta or {}
            if not (
                meta.get("provider") == "reused_image"
                and meta.get("source_scene_id") == previous.scene_id
                and current.image.path
                and current.image.path == previous.image.path
            ):
                break
            end += 1
        if end - start > 1:
            group_start = slots[start].start
            group_end = slots[end - 1].start + slots[end - 1].clip_length
            total_frames = max(2, int(math.ceil(max(0.0, group_end - group_start) * fps)) + 1)
            seed_scene_id = scenes[start].scene_id
            animation_settings = animation_settings or {}
            zoom = random.Random(seed_scene_id * 7919).uniform(
                float(animation_settings.get("min_motion_zoom", 1.06)),
                float(animation_settings.get("max_motion_zoom", 1.14)),
            )
            for index in range(start, end):
                contexts[index] = {
                    "group_start_scene_id": seed_scene_id,
                    "motion": scenes[start].camera_motion,
                    "zoom": zoom,
                    "frame_offset": max(0, int(round((slots[index].start - group_start) * fps))),
                    "total_frames": total_frames,
                }
        start = end
    return contexts


def _clip_key(sc: Scene, slot: Slot, w: int, h: int, fps: int, project: Project,
              settings: dict | None = None, draft: bool = False, motion_context: dict | None = None) -> str:
    settings = settings if settings is not None else project.settings
    animation = settings.get("animation", {})
    motion_key = json.dumps({"animation": animation, "draft": draft,
                             "intermediate": INTERMEDIATE}, sort_keys=True)
    if sc.visual_type == "phase_turn_card":
        txt = getattr(sc, "phase_turn_text", None) or sc.section
        bg = project.abs(sc.image.path) if sc.image and sc.image.path else None
        bg_stamp = bg.stat().st_mtime_ns if bg and bg.exists() else 0
        return hashlib.md5(f"phase_turn_layout_v8|{txt}|{bg}|{bg_stamp}|{slot.clip_length:.3f}|{w}x{h}@{fps}|{motion_key}".encode()).hexdigest()[:10]
    if sc.visual_type == "end_message":
        from core.end_message import end_message_config_fingerprint, get_end_message_config, resolve_end_message_assets
        em_cfg = (getattr(sc, "meta", None) or {}).get("end_message") or get_end_message_config(project)
        em_assets = resolve_end_message_assets(project, em_cfg)
        asset_fp = end_message_config_fingerprint(em_cfg, em_assets)
        lead_s = max(0.0, float(slot.audio_start - slot.start))
        adur_s = float(sc.audio_duration or slot.audio_length or 0.0)
        em_payload = json.dumps(
            {
                "text": em_cfg.get("text", ""),
                "font": em_cfg.get("font", ""),
                "text_color": em_cfg.get("text_color", ""),
                "bg_color": em_cfg.get("bg_color", ""),
                "accent_color": em_cfg.get("accent_color", ""),
                "style": em_cfg.get("style", "template_backdrop"),
                "font_size": em_cfg.get("font_size", 54),
                "asset_fp": asset_fp,
                "clip_length": round(slot.clip_length, 3),
                "lead": round(lead_s, 3),
                "adur": round(adur_s, 3),
                "size": f"{w}x{h}@{fps}",
                "motion_key": motion_key,
            },
            sort_keys=True,
            ensure_ascii=False,
        )
        return hashlib.md5(f"end_message_v2|{em_payload}".encode("utf-8")).hexdigest()[:10]
    is_drama = bool(
        settings.get("project_mode") == "short_drama"
        or (hasattr(project, "data") and project.data and project.data.settings.get("project_mode") == "short_drama")
    )
    avatar_allowed = project.is_avatar_enabled() if hasattr(project, "is_avatar_enabled") else bool(
        settings.get("avatar_enabled", True) and settings.get("presenter_placement") not in ("none", "off", "disabled", False)
    )
    is_manual_img = bool(
        getattr(sc, "media_source", "") == "upload"
        or getattr(sc, "is_manual_upload", False)
        or (sc.image and sc.image.meta and (sc.image.meta.get("is_manual_upload") or sc.image.meta.get("source") == "manual_upload"))
    )
    prov = str((sc.animation.meta or {}).get("provider", ""))
    is_avatar = (
        not is_manual_img and (
            is_drama or ("hedra" in prov) or (avatar_allowed and (getattr(sc, "is_presenter", False) or sc.visual_type in ("talking_head", "talking_actor")))
        )
    )
    lead_s = max(0.0, float(slot.audio_start - slot.start)) if is_avatar else 0.0
    v_type = "image" if (is_manual_img or (not avatar_allowed and not is_drama and sc.visual_type in ("talking_head", "talking_actor"))) else sc.visual_type
    parts = [v_type, sc.camera_motion, f"{slot.clip_length:.3f}", f"lead={lead_s:.3f}", f"{w}x{h}@{fps}", f"av_allowed={avatar_allowed}", f"is_drama={is_drama}", motion_key,
             str((sc.animation.meta or {}).get("provider", ""))]
    if motion_context:
        parts.append(f"shared_motion:{json.dumps(motion_context, sort_keys=True)}")
    for asset in (sc.image, sc.animation):
        p = project.abs(asset.path) if asset.status == Status.COMPLETED else None
        parts.append(f"{asset.path}:{p.stat().st_mtime_ns if p and p.exists() else 0}")
    # Invalidate cache if image was updated after the animation clip or if image is manual upload
    img_chk = project.abs(sc.image.path) if sc.image.status == Status.COMPLETED else None
    anim_chk = project.abs(sc.animation.path) if sc.animation.status == Status.COMPLETED else None
    if is_manual_img and img_chk and img_chk.exists():
        parts.append(f"manual_img:{img_chk.stat().st_mtime_ns}")
    elif img_chk and img_chk.exists() and anim_chk and anim_chk.exists() and img_chk.stat().st_mtime > anim_chk.stat().st_mtime:
        parts.append(f"image_override_newer:{img_chk.stat().st_mtime_ns}")
    # Invalidate avatar cache if audio was updated after the avatar animation clip
    if is_avatar:
        aud_chk = project.abs(sc.audio.path) if (sc.audio and sc.audio.status == Status.COMPLETED) else project.path("audio", f"{sc.tag}.wav")
        if aud_chk and aud_chk.exists():
            parts.append(f"audio:{aud_chk}:{aud_chk.stat().st_mtime_ns}")
            if anim_chk and anim_chk.exists() and aud_chk.stat().st_mtime > anim_chk.stat().st_mtime:
                parts.append(f"audio_override_newer:{aud_chk.stat().st_mtime_ns}")
    if sc.visual_type == "title":
        parts.append(sc.visual_description or project.data.title or project.data.topic)
    return hashlib.md5("|".join(parts).encode()).hexdigest()[:10]


def render_scene_clip(project: Project, sc: Scene, slot: Slot, w: int, h: int, fps: int, draft: bool,
                      settings: dict | None = None, motion_context: dict | None = None) -> Path:
    s = settings if settings is not None else project.settings
    clips_dir = project.path("temp", f"clips_{w}x{h}")
    tag = getattr(sc, "_phase_tag", None) or sc.tag
    out = clips_dir / f"{tag}_{_clip_key(sc, slot, w, h, fps, project, s, draft, motion_context)}.mp4"
    if out.exists() and out.stat().st_size > 8192:
        return out
    for old in clips_dir.glob(f"{tag}_*.mp4"):
        old.unlink(missing_ok=True)
    clips_dir.mkdir(parents=True, exist_ok=True)
    seconds = slot.clip_length
    tmp_out = out.with_suffix(".tmp.mp4")
    tmp_out.unlink(missing_ok=True)

    try:
        if sc.visual_type == "phase_turn_card":
            card_text = getattr(sc, "phase_turn_text", None) or sc.section
            bg = project.abs(sc.image.path) if sc.image and sc.image.path else None
            ken_burns.render_phase_turn_card(card_text, tmp_out, seconds, w, h, fps, INTERMEDIATE, bg)
            tmp_out.replace(out)
            return out

        if sc.visual_type == "end_message":
            from core.end_message import get_end_message_config, resolve_end_message_assets
            em_cfg = (getattr(sc, "meta", None) or {}).get("end_message") or get_end_message_config(project)
            em_assets = resolve_end_message_assets(project, em_cfg)
            ken_burns.render_end_message_card(
                em_cfg.get("text") or sc.narration,
                tmp_out,
                seconds,
                w,
                h,
                fps,
                font_name=em_cfg.get("font", "jf-openhuninn-2.1"),
                text_color=em_cfg.get("text_color", "#FFFFFF"),
                bg_color=em_cfg.get("bg_color", "#4B9D91"),
                accent_color=em_cfg.get("accent_color", "#F3D34A"),
                font_size=int(em_cfg.get("font_size", 54)),
                audio_lead_in=max(0.0, float(slot.audio_start - slot.start)),
                audio_duration=float(sc.audio_duration or slot.audio_length or 0.0),
                style=em_cfg.get("style", "template_backdrop"),
                backdrop_image=em_assets["backdrop_path"],
                recommended_video=em_assets["recommended_video"],
                channel_info=em_assets["channel"],
                encoder_args=INTERMEDIATE,
            )
            tmp_out.replace(out)
            return out

        anim = s["animation"]
        rnd = random.Random(sc.scene_id * 7919)
        zoom = motion_context["zoom"] if motion_context else rnd.uniform(float(anim.get("min_motion_zoom", 1.06)), float(anim.get("max_motion_zoom", 1.14)))
        motion = motion_context["motion"] if motion_context else sc.camera_motion
        oversample = 1 if draft else int(anim.get("oversample", 2))
        img = project.abs(sc.image.path) if sc.image.status == Status.COMPLETED else None

        is_drama = bool(
            s.get("project_mode") == "short_drama"
            or (hasattr(project, "data") and project.data and project.data.settings.get("project_mode") == "short_drama")
        )
        avatar_allowed = project.is_avatar_enabled() if hasattr(project, "is_avatar_enabled") else bool(
            s.get("avatar_enabled", True) and s.get("presenter_placement") not in ("none", "off", "disabled", False)
        )
        is_manual_img = bool(
            getattr(sc, "media_source", "") == "upload"
            or getattr(sc, "is_manual_upload", False)
            or (sc.image and sc.image.meta and (sc.image.meta.get("is_manual_upload") or sc.image.meta.get("source") == "manual_upload"))
        )

        vid = project.abs(sc.animation.path) if sc.animation.status == Status.COMPLETED else None
        prov = str((sc.animation.meta or {}).get("provider", "")) if (vid and vid.exists()) else ""
        if sc.image and (sc.image.meta or {}).get("provider") == "reused_image":
            # A reviewed reuse treatment deliberately holds a still across this
            # narration beat; ignore any older scene-specific video animation.
            vid = None
            prov = ""
        if motion_context:
            # A shared-image group uses the source still for every clip so each
            # crossfade shows the same continuous crop instead of a stale AI clip.
            vid = None
            prov = ""

        if vid and vid.exists():
            is_avatar_clip = is_drama or ("hedra" in prov) or prov in (
                "fal-ai/latentsync", "fal-ai/sadtalker",
                "fal-ai/kling-video/v1/standard/ai-avatar",
                "fal-ai/kling-video/v1/pro/ai-avatar",
                "local_fallback", "masked_speaker"
            ) or getattr(sc, "is_presenter", False) or sc.visual_type in ("talking_head", "talking_actor")

            if is_manual_img and is_avatar_clip and not is_drama:
                log.info("Scene %d has manually uploaded image; skipping avatar clip %s in favor of manual image", sc.scene_id, vid)
                vid = None
            elif not avatar_allowed and is_avatar_clip and not is_drama:
                log.info("Avatar is disabled: skipping avatar clip for scene %d, using full-bleed visual image with Ken Burns", sc.scene_id)
                vid = None

        # If user generated or updated a new image AFTER the animation clip was produced,
        # or if user uploaded a manual image, prioritize the image with Ken Burns rather than playing the obsolete video clip.
        if vid and vid.exists() and img and img.exists():
            if is_manual_img or img.stat().st_mtime > vid.stat().st_mtime:
                log.info(
                    "Scene %d: newly updated/manual image is prioritized over animation clip (%s); using image with Ken Burns",
                    sc.scene_id, vid.stat().st_mtime
                )
                vid = None

        if vid and vid.exists():
            try:
                is_avatar = is_drama or ("hedra" in prov) or (avatar_allowed and (getattr(sc, "is_presenter", False) or sc.visual_type in ("talking_head", "talking_actor")))
                if is_avatar:
                    lead_in = max(0.0, float(slot.audio_start - slot.start))
                    adur = float(sc.audio_duration) if sc.audio_duration else None
                    ken_burns.render_talking_avatar_clip(vid, tmp_out, seconds, lead_in, w, h, fps, INTERMEDIATE, speech_duration=adur)
                else:
                    ken_burns.render_video_clip(vid, tmp_out, seconds, w, h, fps, duration(vid), INTERMEDIATE)
                tmp_out.replace(out)
                return out
            except FFmpegError as e:
                tmp_out.unlink(missing_ok=True)
                log.warning("AI clip for scene %d unusable (%s); falling back to Ken Burns", sc.scene_id, str(e)[:120])

        if sc.visual_type == "title":
            tf = project.path("temp", f"{sc.tag}_title.txt")
            tf.write_text(sc.visual_description or project.data.title or project.data.topic, encoding="utf-8")
            ken_burns.render_title_card(tf, tmp_out, seconds, w, h, fps, img if img and img.exists() else None, INTERMEDIATE)
            tmp_out.replace(out)
            return out

        if not img or not img.exists():
            if avatar_allowed and (getattr(sc, "is_presenter", False) or getattr(sc, "visual_type", "") in ("talking_head", "talking_actor")):
                from generators.avatar_generator import AVATARS_DIR, load_avatar
                av = load_avatar(getattr(sc, "avatar_profile", None))
                if av and av.get("name"):
                    av_img = AVATARS_DIR / av["name"] / av.get("image_filename", "portrait.png")
                    if av_img.exists():
                        img = av_img
            if not img or not img.exists():
                raise RenderError(f"Cannot render clip: Scene {sc.scene_id} does not have a real image.")
        if (sc.image and sc.image.meta and sc.image.meta.get("provider") == "placeholder") or (img and img.name.endswith("_fallback.png")):
            raise RenderError(f"Cannot render clip: Scene {sc.scene_id} has a placeholder image instead of a real image.")
        try:
            ken_burns.render_ken_burns(
                img, tmp_out, seconds, motion, w, h, fps, zoom, oversample, INTERMEDIATE,
                **({"frame_offset": motion_context["frame_offset"], "total_frames": motion_context["total_frames"]} if motion_context else {}),
            )
        except FFmpegError as e:
            tmp_out.unlink(missing_ok=True)
            if oversample > 1:
                log.warning("Ken Burns oversample=%d failed for scene %d (%s); retrying with oversample=1", oversample, sc.scene_id, str(e)[:120])
                _free_idle_gpu_services()
                ken_burns.render_ken_burns(
                    img, tmp_out, seconds, motion, w, h, fps, zoom, 1, INTERMEDIATE,
                    **({"frame_offset": motion_context["frame_offset"], "total_frames": motion_context["total_frames"]} if motion_context else {}),
                )
            else:
                raise
        tmp_out.replace(out)
        return out
    except Exception:
        tmp_out.unlink(missing_ok=True)
        out.unlink(missing_ok=True)
        raise


def build_narration(project: Project, scenes: list[Scene], slots: list[Slot], out: Path, cancel: Callable[[], bool] | None = None) -> None:
    settings = project.settings
    is_drama = bool(
        settings.get("project_mode") == "short_drama"
        or (hasattr(project, "data") and project.data and project.data.settings.get("project_mode") == "short_drama")
    )
    avatar_allowed = project.is_avatar_enabled() if hasattr(project, "is_avatar_enabled") else bool(
        settings.get("avatar_enabled", True) and settings.get("presenter_placement") not in ("none", "off", "disabled", False)
    )
    sr = int(project.settings["voice"].get("sample_rate", 48000))
    args: list[str] = []
    parts = []
    in_idx = 0
    audio_manifest: Path | None = None
    audio_files: list[Path] = []
    audio_cursor = 0.0

    def _concat_manifest_path(path: Path) -> str:
        """Quote a path for an FFmpeg concat-demuxer manifest."""
        # The concat demuxer accepts POSIX separators on Windows.  Its single
        # quote escaping is intentionally different from shell quoting.
        value = str(path.resolve()).replace("\\", "/")
        return "'" + value.replace("'", "'\\''") + "'"

    for i, (sc, sl) in enumerate(zip(scenes, slots)):
        if sc.visual_type == "phase_turn_card":
            parts.append(f"anullsrc=r={sr}:cl=mono,atrim=0:{sl.length:.4f}[a{i}]")
        else:
            wav_file = project.abs(sc.audio.path) if (sc.audio and sc.audio.path) else project.path("audio", f"{sc.tag}.wav")
            audio_files.append(wav_file)
            lead_ms = int(round((sl.audio_start - sl.start) * 1000))
            is_avatar = is_drama or (avatar_allowed and (getattr(sc, "is_presenter", False) or sc.visual_type in ("talking_head", "talking_actor")))
            if is_avatar:
                lead_ms += 133  # -133ms visual lead calibration: mouth shape begins 133ms before audio
            delay = f"adelay={lead_ms}:all=1," if lead_ms > 0 else ""
            adur = float(sc.audio_duration) if sc.audio_duration else (sl.length - (sl.audio_start - sl.start))
            fade_out_st = max(0.0, adur - 0.045)
            # Anti-pop: remove DC offset, soft half-sine onset & offset envelopes, and boundary micro-fade
            anti_pop = f"highpass=f=35,afade=t=in:st=0:d=0.040:curve=hsin,afade=t=out:st={fade_out_st:.3f}:d=0.045:curve=hsin,"
            slot_fade_st = max(0.0, sl.length - 0.010)
            # Use one concatenated input instead of one `-i` per scene.  A
            # long Remotion project can have hundreds of scenes; on Windows
            # the old argument list exceeded CreateProcess's command limit
            # and surfaced as WinError 206.
            start = audio_cursor
            end = start + max(0.0, adur)
            parts.append(f"[0:a]atrim=start={start:.4f}:end={end:.4f},asetpts=PTS-STARTPTS,"
                         f"aresample={sr},aformat=channel_layouts=mono,{anti_pop}{delay}apad=whole_dur={sl.length:.4f},"
                         f"afade=t=out:st={slot_fade_st:.3f}:d=0.010:curve=hsin,atrim=0:{sl.length:.4f}[a{i}]")
            audio_cursor = end
            in_idx += 1
    parts.append("".join(f"[a{i}]" for i in range(len(scenes))) + f"concat=n={len(scenes)}:v=0:a=1[out]")
    filter_script = project.path("temp", f"narration_filter_{uuid.uuid4().hex[:10]}.txt")
    if audio_files:
        audio_manifest = project.path("temp", f"narration_audio_{uuid.uuid4().hex[:10]}.ffconcat")
    filter_script.parent.mkdir(parents=True, exist_ok=True)
    try:
        if audio_manifest:
            audio_manifest.write_text(
                "ffconcat version 1.0\n"
                + "\n".join(f"file {_concat_manifest_path(path)}" for path in audio_files)
                + "\n",
                encoding="utf-8",
            )
        filter_script.write_text(";".join(parts), encoding="utf-8")
        if audio_manifest:
            args += ["-f", "concat", "-safe", "0", "-i", str(audio_manifest)]
        # FFmpeg 9 removed -filter_complex_script.  The slash-prefixed form
        # reads the filter graph from a file and also avoids putting a large
        # 151-scene graph on Windows' command line.
        args += ["-/filter_complex", str(filter_script), "-map", "[out]", "-ar", str(sr), "-ac", "1", "-c:a", "pcm_s16le", str(out)]
        run_ffmpeg(args, cancel=cancel)
    finally:
        filter_script.unlink(missing_ok=True)
        if audio_manifest:
            audio_manifest.unlink(missing_ok=True)


def measure_audio_loudness(audio_path: Path) -> dict[str, float]:
    """Measure RMS/mean and max volume in dBFS for narration audio using FFmpeg volumedetect."""
    if not audio_path.exists():
        return {"mean_volume": -16.0, "max_volume": -1.0}
    try:
        from rendering.ffmpeg_utils import ffmpeg_bin
        cmd = [ffmpeg_bin(), "-nostdin", "-i", str(audio_path), "-filter:a", "volumedetect", "-f", "null", "-"]
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False)
        out = proc.stderr
        mean_vol = -16.0
        max_vol = -1.0
        for line in out.splitlines():
            if "mean_volume:" in line:
                m = re.search(r"mean_volume:\s*([-0-9\.]+)\s*dB", line)
                if m:
                    mean_vol = float(m.group(1))
            elif "max_volume:" in line:
                m = re.search(r"max_volume:\s*([-0-9\.]+)\s*dB", line)
                if m:
                    max_vol = float(m.group(1))
        return {"mean_volume": mean_vol, "max_volume": max_vol}
    except Exception as e:
        log.warning("Could not measure audio loudness for %s: %s", audio_path, e)
        return {"mean_volume": -16.0, "max_volume": -1.0}


def measure_integrated_lufs(audio_path: Path) -> float | None:
    """Measure gated integrated loudness (LUFS) via FFmpeg ebur128 (ignores silence gaps)."""
    if not audio_path.exists():
        return None
    try:
        from rendering.ffmpeg_utils import ffmpeg_bin
        cmd = [ffmpeg_bin(), "-nostdin", "-i", str(audio_path), "-af", "ebur128", "-f", "null", "-"]
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False)
        # Look for the final Summary Integrated loudness line: "I: -15.2 LUFS"
        matches = re.findall(r"^\s*I:\s*([-0-9\.]+)\s*LUFS", proc.stderr, flags=re.MULTILINE)
        if matches:
            val = float(matches[-1])
            if -70.0 < val <= 0.0:
                return val
    except Exception as e:
        log.warning("Could not measure integrated LUFS for %s: %s", audio_path, e)
    return None


def build_audio_mix(project: Project, narration: Path, total: float, out: Path,
                    scenes: list[Scene] | None = None, slots: list[Slot] | None = None,
                    cancel: Callable[[], bool] | None = None) -> dict:
    s = project.settings
    m = s.get("music", {})
    r = s.get("rendering", {})
    info: dict = {"music": None}

    # Detect drum SFX triggers for phase turn cards
    drum_triggers: list[float] = []
    drum_path = None
    if scenes and slots:
        drum_triggers = [
            sl.start for sc, sl in zip(scenes, slots)
            if getattr(sc, "visual_type", "") == "phase_turn_card" or getattr(sc, "has_impact_hit", False)
        ]
        if drum_triggers:
            try:
                drum_path = ensure_drum_hit_sfx()
            except Exception as e:
                log.warning("Could not load drum SFX: %s", e)
                drum_triggers = []

    preferred = (
        m.get("track")
        or project.settings.get("music_track")
        or project.data.settings.get("music_track")
    )
    is_explicit_none = preferred and str(preferred).strip().lower() in ("none", "off", "disabled", "false", "no_music")
    is_enabled = m.get("enabled", True) and not is_explicit_none
    topic = getattr(project, "topic", None) or (project.data.topic if hasattr(project, "data") and project.data else None)

    # Load chapters if available for narrative-aware music timeline planning
    chapters = None
    chap_file = project.path("scenes/chapters.json")
    if chap_file.exists():
        try:
            chapters = json.loads(chap_file.read_text(encoding="utf-8"))
        except Exception as e:
            log.warning("Could not load chapters for music timeline: %s", e)

    # Check if pre-planned music timeline exists in project (from Stage 7: Ambient Music)
    music_plan_file = project.path("music/music_plan.json")
    music_plan = []
    if is_enabled:
        if music_plan_file.exists():
            try:
                plan_data = json.loads(music_plan_file.read_text(encoding="utf-8"))
                from generators.music import MusicSegment, pick_track, DEFAULT_STYLE
                loaded_plan = []
                plan_repaired = False
                for seg_item in plan_data:
                    seg = MusicSegment.from_dict(seg_item)
                    trk_p = Path(seg.track)
                    if not trk_p.is_absolute():
                        trk_p = ROOT / trk_p
                    if not trk_p.exists():
                        log.warning("Music track file missing on disk: %s. Resolving replacement from current library...", seg.track)
                        rep = pick_track(
                            directory=m.get("directory", "data/music"),
                            scene_tag=getattr(seg, "scene_tag", None) or getattr(seg, "category", None) or "explanation",
                            topic=topic,
                            style=m.get("style") or DEFAULT_STYLE,
                        )
                        if rep and rep.exists():
                            seg.track = str(rep).replace("\\", "/")
                            seg.name = rep.name
                            plan_repaired = True
                            log.info("Auto-repaired missing music track with %s (%s)", seg.name, seg.track)
                    if Path(seg.track).exists():
                        loaded_plan.append(seg)
                if len(loaded_plan) == len(plan_data) and len(loaded_plan) > 0:
                    music_plan = loaded_plan
                    # Stage 7 can run before presenter/audio conforming changes the
                    # final timeline.  A continuous plan is still valid in that
                    # case because the renderer loops each track; reconcile only
                    # the terminal boundary instead of dropping the soundtrack.
                    if (
                        abs(float(music_plan[0].start_time)) <= 0.05
                        and all(
                            abs(float(music_plan[i - 1].end_time) - float(music_plan[i].start_time)) <= 0.05
                            for i in range(1, len(music_plan))
                        )
                        and abs(float(music_plan[-1].end_time) - float(total)) > 0.10
                    ):
                        old_end = music_plan[-1].end_time
                        music_plan[-1].end_time = float(total)
                        log.info(
                            "Reconciled music plan endpoint from %.3fs to final timeline %.3fs",
                            old_end, total,
                        )
                    from core.music_intelligence import validate_music_plan
                    loaded_qa = validate_music_plan(music_plan, total)
                    try:
                        project.path("music", "music_plan_qa.json").write_text(
                            json.dumps(loaded_qa, indent=2, ensure_ascii=False), encoding="utf-8"
                        )
                    except Exception as qa_exc:
                        log.warning("Could not persist music plan QA report: %s", qa_exc)
                    if loaded_qa["status"] != "pass":
                        log.warning("Pre-planned music timeline failed QA (%s); re-planning", loaded_qa["errors"])
                        music_plan = []
                    log.info("Loaded pre-planned music timeline with %d segments from %s", len(music_plan), music_plan_file)
                    if plan_repaired:
                        try:
                            music_plan_file.write_text(json.dumps([s.to_dict() for s in music_plan], indent=2, ensure_ascii=False), encoding="utf-8")
                        except Exception as e:
                            log.warning("Could not persist repaired music_plan: %s", e)
                else:
                    log.warning("Pre-planned music timeline has missing tracks that could not be resolved. Re-planning timeline dynamically...")
                    music_plan = []
            except Exception as e:
                log.warning("Could not load pre-planned music timeline: %s, falling back to dynamic plan", e)
                music_plan = []

        # Measure narration loudness (prefer gated ebur128 integrated LUFS for active speech)
        measured_nar = measure_audio_loudness(narration)
        nar_mean = measured_nar.get("mean_volume", -16.0)
        nar_lufs = measure_integrated_lufs(narration)
        effective_nar_lufs = nar_lufs if nar_lufs is not None else nar_mean
        log.info(
            "Measured narration loudness: integrated=%s LUFS, mean=%.1f dBFS, max=%.1f dBFS",
            f"{nar_lufs:.1f}" if nar_lufs is not None else "n/a",
            nar_mean,
            measured_nar.get("max_volume", -1.0),
        )

        auto_adjust = bool(m.get("auto_adjust_volume", True))
        min_headroom = float(m.get("min_voice_headroom_db", 18.0))
        listening_offset = float(m.get("listening_test_offset_db", 0.0))

        if not music_plan:
            music_plan = plan_music_timeline(
                directory=m.get("directory", "data/music"),
                key=project.id,
                preferred=preferred,
                topic=topic,
                total_duration=total,
                scenes=scenes,
                slots=slots,
                chapters=chapters,
                music_settings=m,
                measured_narration_lufs=effective_nar_lufs,
            )

        if auto_adjust:
            for seg in music_plan:
                old_vol = getattr(seg, "volume_db", STARTING_BGM_LEVEL_DBFS)
                seg.volume_db = calculate_minimum_ambient_bgm_level(
                    narration_lufs=effective_nar_lufs,
                    requested_volume_db=old_vol,
                    listening_test_offset_db=listening_offset,
                    min_voice_headroom_db=min_headroom,
                )
            if music_plan:
                log.info(
                    "Auto-adjusted ambient music target to %.1f LUFS (narration=%.1f LUFS, headroom=%.1f dB)",
                    music_plan[0].volume_db,
                    effective_nar_lufs,
                    min_headroom,
                )
        else:
            for seg in music_plan:
                if seg.volume_db == -16.0 or not hasattr(seg, "volume_db"):
                    seg.volume_db = calculate_calibrated_bgm_level(
                        base_level_dbfs=m.get("volume_db", STARTING_BGM_LEVEL_DBFS),
                        narration_loudness_db=effective_nar_lufs,
                        listening_test_offset_db=listening_offset,
                    )
    final_norm = f"loudnorm=I={r.get('final_lufs', -14)}:TP=-1.5:LRA=11"

    if not music_plan:
        if not drum_triggers or not drum_path:
            run_ffmpeg(["-i", str(narration), "-af", final_norm, "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(out)], cancel=cancel)
            return info
        args = ["-i", str(narration), "-i", str(drum_path)]
        parts = ["[0:a]aresample=48000,aformat=channel_layouts=stereo[nar];"]
        mix_inputs = ["[nar]"]
        for k, t_trig in enumerate(drum_triggers):
            delay_ms = max(0, int(round(t_trig * 1000)))
            parts.append(f"[1:a]aresample=48000,aformat=channel_layouts=stereo,afade=t=in:st=0:d=0.008:curve=hsin,adelay={delay_ms}:all=1,volume=1.4[d{k}];")
            mix_inputs.append(f"[d{k}]")
        fc = "".join(parts) + f"{''.join(mix_inputs)}amix=inputs={len(mix_inputs)}:duration=first:normalize=0,{final_norm}[out]"
        run_ffmpeg([*args, "-filter_complex", fc, "-map", "[out]", "-t", f"{total:.3f}", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(out)], cancel=cancel)
        return info

    # ADR 0017: Voice-Carving Notch EQ (-3.5dB at 1.8kHz) + Real-time DSP Sidechain Ducking
    duck_filter = (
        "[mus_bed]equalizer=f=1800:t=q:w=1.2:g=-3.5[mus_eq];"
        "[nsc]highpass=f=120,lowpass=f=4000[sc_ctrl];"
        "[mus_eq][sc_ctrl]sidechaincompress=threshold=0.03:ratio=4.0:attack=25:release=450:makeup=1[md];"
        if m.get("ducking", True)
        else "[mus_bed]equalizer=f=1800:t=q:w=1.2:g=-3.5[md];[nsc]anullsink;"
    )

    track_lufs_cache: dict[str, float | None] = {}

    def _bgm_gain_filter(track_path: Path, target_lufs: float) -> str:
        """Compute deterministic volume gain from measured track LUFS to reach target_lufs."""
        key = str(track_path)
        if key not in track_lufs_cache:
            track_lufs_cache[key] = measure_integrated_lufs(track_path)
        track_lufs = track_lufs_cache[key]
        if track_lufs is not None:
            gain_db = max(-48.0, min(12.0, float(target_lufs) - track_lufs))
            log.info("BGM track %s measured %.1f LUFS -> applying %.2f dB gain (target %.1f LUFS)", track_path.name, track_lufs, gain_db, target_lufs)
            return f"volume={gain_db:.2f}dB"
        norm_target = int(round(target_lufs)) if target_lufs <= -10 else -32
        return f"loudnorm=I={max(-70, norm_target)}:TP=-2"

    if len(music_plan) == 1:
        # Single-track background music (classic)
        seg = music_plan[0]
        track = seg.track
        vol = seg.volume_db
        fi, fo = seg.crossfade_in, seg.crossfade_out
        so = float(getattr(seg, "start_offset", 0.0) or 0.0)
        args = ["-i", str(narration), "-stream_loop", "-1", "-i", str(track)]
        drum_in_idx = 2
        if drum_triggers and drum_path:
            args += ["-i", str(drum_path)]

        gain_expr = _bgm_gain_filter(Path(track), vol)
        fc_parts = [
            f"[0:a]aresample=48000,aformat=channel_layouts=stereo,asplit=2[nar][nsc];",
            f"[1:a]aresample=48000,aformat=channel_layouts=stereo,{gain_expr},"
            f"atrim={so:.3f}:{so + total:.3f},asetpts=PTS-STARTPTS,afade=t=in:d={fi},afade=t=out:st={max(0, total - fo):.3f}:d={fo}[mus_bed];",
            duck_filter,
        ]
        mix_inputs = ["[nar]", "[md]"]
        if drum_triggers and drum_path:
            for k, t_trig in enumerate(drum_triggers):
                delay_ms = max(0, int(round(t_trig * 1000)))
                fc_parts.append(f"[{drum_in_idx}:a]aresample=48000,aformat=channel_layouts=stereo,afade=t=in:st=0:d=0.008:curve=hsin,adelay={delay_ms}:all=1,volume=1.4[d{k}];")
                mix_inputs.append(f"[d{k}]")

        fc_parts.append(f"{''.join(mix_inputs)}amix=inputs={len(mix_inputs)}:duration=first:normalize=0,{final_norm}[out]")
        fc = "".join(fc_parts)
        run_ffmpeg([*args, "-filter_complex", fc,
                    "-map", "[out]", "-t", f"{total:.3f}", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(out)], cancel=cancel)
        info["music"] = seg.name or Path(track).name
        return info

    # Multi-track narrative-adaptive background music (e.g. M1 Context -> M2 Investigation/Tension -> M3 Resolution)
    # Final pre-flight sanity check: ensure every audio input file actually exists before calling ffmpeg
    verified_plan = []
    for seg in music_plan:
        if Path(seg.track).exists():
            verified_plan.append(seg)
        else:
            log.warning("Dropping non-existent music track from ffmpeg inputs: %s", seg.track)
    music_plan = verified_plan

    args = ["-i", str(narration)]
    for seg in music_plan:
        args += ["-stream_loop", "-1", "-i", str(seg.track)]

    drum_in_idx = 1 + len(music_plan)
    if drum_triggers and drum_path:
        args += ["-i", str(drum_path)]

    fc_parts = [
        f"[0:a]aresample=48000,aformat=channel_layouts=stereo,asplit=2[nar][nsc];"
    ]
    bed_labels = []
    for i, seg in enumerate(music_plan):
        in_idx = i + 1
        dur_i = seg.end_time - seg.start_time
        start_ms = max(0, int(round(seg.start_time * 1000)))
        fi_i = seg.crossfade_in
        fo_i = seg.crossfade_out
        vol_i = seg.volume_db
        so_i = float(getattr(seg, "start_offset", 0.0) or 0.0)
        overlap = fo_i if i < len(music_plan) - 1 else 0.0
        trim_len = dur_i + overlap

        gain_expr_i = _bgm_gain_filter(Path(seg.track), vol_i)
        fc_parts.append(
            f"[{in_idx}:a]aresample=48000,aformat=channel_layouts=stereo,{gain_expr_i},"
            f"atrim={so_i:.3f}:{so_i + trim_len:.3f},asetpts=PTS-STARTPTS,afade=t=in:d={fi_i}:curve=qsin,afade=t=out:st={dur_i:.3f}:d={fo_i}:curve=iqsin,"
            f"adelay={start_ms}:all=1[m{i}];"
        )
        bed_labels.append(f"[m{i}]")

    fc_parts.append(f"{''.join(bed_labels)}amix=inputs={len(bed_labels)}:duration=longest:normalize=0[mus_bed];")
    fc_parts.append(duck_filter)

    mix_inputs = ["[nar]", "[md]"]
    if drum_triggers and drum_path:
        for k, t_trig in enumerate(drum_triggers):
            delay_ms = max(0, int(round(t_trig * 1000)))
            fc_parts.append(f"[{drum_in_idx}:a]aresample=48000,aformat=channel_layouts=stereo,afade=t=in:st=0:d=0.008:curve=hsin,adelay={delay_ms}:all=1,volume=1.4[d{k}];")
            mix_inputs.append(f"[d{k}]")

    fc_parts.append(f"{''.join(mix_inputs)}amix=inputs={len(mix_inputs)}:duration=first:normalize=0,{final_norm}[out]")
    fc = "".join(fc_parts)
    run_ffmpeg([*args, "-filter_complex", fc,
                "-map", "[out]", "-t", f"{total:.3f}", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(out)], cancel=cancel)
    info["music"] = " -> ".join([s.name for s in music_plan])
    log.info("Audio mix rendered with %d-movement narrative music: %s", len(music_plan), info["music"])
    return info


def render_project(project: Project, draft: bool = False, progress: Callable[[int, int, str], None] | None = None,
                   cancel: Callable[[], bool] | None = None) -> Path:
    _free_idle_gpu_services()
    _ensure_disk_space(project)
    s = project.settings
    fps = int(s["video"]["fps"])
    r = s["rendering"]
    w, h = (int(r.get("draft_width", 854)), int(r.get("draft_height", 480))) if draft else \
        (int(s["video"]["width"]), int(s["video"]["height"]))
    from core.end_message import ensure_end_message_audio, get_end_message_config
    if get_end_message_config(project).get("enabled"):
        ensure_end_message_audio(project)
    scenes, slots = project_timeline(project)
    shared_motion_contexts = _shared_image_motion_contexts(scenes, slots, fps, s.get("animation", {}))

    # Check that all scenes have a real image before rendering; stop rendering if any scene lacks a real image
    missing_images = [sc.scene_id for sc in scenes if not scene_has_real_image(project, sc)]
    if missing_images:
        msg = missing_real_images_error(project, scenes)
        log.error(msg)
        raise RenderError(msg)
    total = total_length(slots)
    steps = len(scenes) + 4
    say = progress or (lambda d, t, m: None)

    # Parallel scene clip rendering using thread pool
    max_workers = int(r.get("clip_concurrency", 0))
    if max_workers <= 0:
        cpu_cnt = os.cpu_count() or 4
        # Scale concurrency with CPU cores (up to 12 parallel workers on 16-24+ thread CPUs)
        max_workers = min(12, max(2, cpu_cnt // 2))

    clips: list[Path | None] = [None] * len(scenes)
    done_count = 0
    prog_lock = threading.Lock()

    def _render_worker(idx: int, sc: Scene, sl: Slot) -> tuple[int, Path]:
        if cancel and cancel():
            raise RenderError("Render cancelled by user")
        clip_p = render_scene_clip(project, sc, sl, w, h, fps, draft, settings=s,
                                  motion_context=shared_motion_contexts.get(idx))
        nonlocal done_count
        with prog_lock:
            done_count += 1
            say(done_count, steps, f"Rendering clips ({done_count}/{len(scenes)})")
        return idx, clip_p

    if max_workers > 1 and len(scenes) > 1:
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as pool:
            futures = [pool.submit(_render_worker, i, sc, sl) for i, (sc, sl) in enumerate(zip(scenes, slots))]
            try:
                for fut in concurrent.futures.as_completed(futures):
                    if cancel and cancel():
                        pool.shutdown(wait=False, cancel_futures=True)
                        raise RenderError("Render cancelled by user")
                    idx, clip_p = fut.result()
                    clips[idx] = clip_p
            except Exception:
                pool.shutdown(wait=False, cancel_futures=True)
                raise
    else:
        for i, (sc, sl) in enumerate(zip(scenes, slots)):
            if cancel and cancel():
                raise RenderError("Render cancelled by user")
            say(i, steps, f"Rendering clip {i + 1}/{len(scenes)}")
            clips[i] = render_scene_clip(project, sc, sl, w, h, fps, draft, settings=s,
                                         motion_context=shared_motion_contexts.get(i))

    if cancel and cancel():
        raise RenderError("Render cancelled by user")

    tag = f"{w}x{h}"
    temp = project.path("temp")
    spillover_temp: Path | None = None
    try:
        import shutil
        if shutil.disk_usage(project.dir).free < 2 * (1024 ** 3):
            for cand_drive in (Path("D:/"), Path("E:/")):
                if cand_drive.exists() and shutil.disk_usage(cand_drive).free > 2 * (1024 ** 3):
                    spillover_temp = cand_drive / "temp_yt_render" / project.id
                    spillover_temp.mkdir(parents=True, exist_ok=True)
                    temp = spillover_temp
                    break
    except Exception:
        pass
    video_track = temp / f"video_track_{tag}.mp4"
    say(len(scenes), steps, "Joining scenes with transitions")
    _free_idle_gpu_services()
    xfade_join(clips, slots, video_track, INTERMEDIATE, fps)

    if cancel and cancel():
        raise RenderError("Render cancelled by user")

    say(len(scenes) + 1, steps, "Building narration track")
    narration = temp / "narration.wav"
    build_narration(project, scenes, slots, narration, cancel=cancel)

    if cancel and cancel():
        raise RenderError("Render cancelled by user")

    say(len(scenes) + 2, steps, "Mixing music and loudness")
    mix = temp / "audio_mix.wav"
    info = build_audio_mix(project, narration, total, mix, scenes=scenes, slots=slots, cancel=cancel)

    if cancel and cancel():
        raise RenderError("Render cancelled by user")

    say(len(scenes) + 3, steps, "Encoding final MP4")
    final_dir = project.path("final")
    final_dir.mkdir(exist_ok=True)
    out = final_dir / ("draft_preview.mp4" if draft else f"{project.id}.mp4")
    sub = s["subtitles"]
    ass = project.path("subtitles", "subtitles.ass")
    srt = project.path("subtitles", "subtitles.srt")
    vt_arg = video_track.relative_to(project.dir).as_posix() if video_track.is_relative_to(project.dir) else str(video_track)
    mix_arg = mix.relative_to(project.dir).as_posix() if mix.is_relative_to(project.dir) else str(mix)
    args = ["-i", vt_arg, "-i", mix_arg]
    burn = sub.get("enabled", True) and sub.get("burn_in", True) and ass.exists()
    soft = sub.get("enabled", True) and not burn and srt.exists()
    if soft:
        args += ["-i", "subtitles/subtitles.srt"]
    if burn:
        fonts_dir = (ROOT / "data" / "fonts").resolve()
        if fonts_dir.exists():
            f_dir_esc = str(fonts_dir).replace("\\", "/").replace(":", "\\:")
            args += ["-vf", f"subtitles=subtitles/subtitles.ass:fontsdir='{f_dir_esc}'"]
        else:
            args += ["-vf", "subtitles=subtitles/subtitles.ass"]
    args += ["-map", "0:v", "-map", "1:a"]
    if soft:
        args += ["-map", "2:s", "-c:s", "mov_text"]
    encoder_start = len(args)
    encoder_args = video_encoder_args(s, draft)
    args += encoder_args + ["-r", str(fps), "-c:a", "aac", "-b:a", r.get("audio_bitrate", "192k"),
                                            "-t", f"{total:.3f}", "-movflags", "+faststart",
                                            out.relative_to(project.dir).as_posix()]
    try:
        run_ffmpeg(args, cwd=project.dir, cancel=cancel)
    except FFmpegError:
        if cancel and cancel():
            raise RenderError("Render cancelled by user")
        is_hw = any(enc_cand in args for enc_cand in ("h264_amf", "h264_nvenc", "h264_qsv"))
        if is_hw:
            log.warning("Hardware encode failed; retrying with libx264 (all CPU threads)")
            args[encoder_start:encoder_start + len(encoder_args)] = [
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-threads", "0",
                "-pix_fmt", "yuv420p",
            ]
            run_ffmpeg(args, cwd=project.dir, cancel=cancel)
        else:
            raise
    finally:
        # Remove bulky intermediate tracks once final encode finishes or aborts to keep disk free
        for f in (video_track, narration, mix):
            try:
                f.unlink(missing_ok=True)
            except OSError:
                pass
        if spillover_temp and spillover_temp.exists():
            import shutil
            shutil.rmtree(spillover_temp.parent, ignore_errors=True)
    say(steps, steps, "Done")
    try:
        from core.chapter_framework import sync_project_chapters
        sync_project_chapters(project)
    except Exception as cs_err:
        log.debug("Chapter sync note: %s", cs_err)
    if not draft:
        project.data.outputs["fast_rerender_signature"] = project_render_fingerprint(project)
        project.save()
    log.info("Rendered %s (%.1fs, %d scenes, music=%s)", out.name, total, len(scenes), info.get("music"))
    return out


def project_render_fingerprint(project: Project) -> str:
    """Fingerprint all persisted scene data, project settings, and referenced scene assets."""
    scenes = []
    for scene in project.scenes:
        scene_data = scene.model_dump(mode="json")
        assets = {}
        for name in ("image", "audio", "animation"):
            asset = getattr(scene, name)
            path = project.abs(asset.path) if asset.path else None
            try:
                stat = path.stat() if path else None
                assets[name] = {
                    "exists": bool(stat),
                    "size": stat.st_size if stat else None,
                    "mtime_ns": stat.st_mtime_ns if stat else None,
                }
            except OSError:
                assets[name] = {"exists": False}
        scenes.append({"data": scene_data, "asset_files": assets})
    em_audio_stat: dict[str, Any] = {"exists": False}
    try:
        em_wav = project.path("audio", "end_message.wav")
        if em_wav.is_file():
            st = em_wav.stat()
            em_audio_stat = {"exists": True, "size": st.st_size, "mtime_ns": st.st_mtime_ns}
    except OSError:
        pass
    payload = json.dumps(
        {"settings": project.settings, "scenes": scenes, "end_message_audio": em_audio_stat},
        sort_keys=True,
        ensure_ascii=False,
        default=str,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
