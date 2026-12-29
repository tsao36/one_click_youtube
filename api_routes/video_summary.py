"""Source-driven video summary projects."""
import json
import math
import re
import shutil
import subprocess
import time
from threading import Lock
import uuid
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from core.config import PROJECTS_DIR, ROOT
from core.logging_setup import log
from core.project_manager import atomic_write_json, read_json
from core.real_asset_pipeline import _gemini_json, _jpeg_b64
from generators.youtube_music import find_yt_dlp_binary

router = APIRouter(prefix="/api/video-summary")
STUDIO = PROJECTS_DIR / "video_summary_studio"
REMOTION = ROOT / "remotion-video"
FPS = 24
JOB_LOCK = Lock()
BULLET_MAX_CJK_CHARS = 14
FrameworkId = Literal[
    "editorial_split",
    "broadcast_studio",
    "cinema_lower_deck",
    "paper_editorial",
    "mint_pop",
    "sky_social",
    "gallery_red",
    "poster_yellow",
]
MusicCategory = Literal["auto", "battle", "happy", "chill", "heavy", "mysterious"]


def count_cjk_units(text: str) -> float:
    """Count visual width units (CJK/fullwidth = 1.0, whitespace = 0.35, ASCII = 0.55)."""
    units = 0.0
    for ch in str(text or ""):
        if ord(ch) > 0x2E7F:
            units += 1.0
        elif ch.isspace():
            units += 0.35
        else:
            units += 0.55
    return round(units, 2)


def compact_bullet_text(text: str, max_units: int = BULLET_MAX_CJK_CHARS) -> str:
    """Trim a summary bullet card string to stay within the mobile-safe CJK character cap."""
    clean = re.sub(r"\s+", " ", str(text or "")).strip()
    if not clean or count_cjk_units(clean) <= max_units:
        return clean
    out: list[str] = []
    acc = 0.0
    for ch in clean:
        w = 1.0 if ord(ch) > 0x2E7F else (0.35 if ch.isspace() else 0.55)
        if acc + w > max_units:
            break
        out.append(ch)
        acc += w
    return "".join(out).rstrip("，、。；：,:;.- ")


class SummaryScene(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    narration: str = Field(default="", max_length=2500)
    kind: Literal["clip", "interview", "photo", "diagram", "presenter"] = "clip"
    start: float = Field(default=0, ge=0, allow_inf_nan=False)
    end: float = Field(default=1, gt=0, allow_inf_nan=False)
    credit: str = Field(default="", max_length=250)
    framing: Literal["contain", "cover"] = "contain"
    steps: list[str] = Field(default_factory=list, max_length=6)


class Draft(BaseModel):
    scenes: list[SummaryScene] = Field(min_length=1, max_length=100)
    avatar: str = ""
    presenter_enabled: bool = False
    presenter_seconds: float = Field(default=10.0, ge=0, le=120)
    voice: str = ""
    speed: float = Field(default=1, ge=.5, le=2)
    music_mode: Literal["auto", "manual", "none"] = "auto"
    music_category: MusicCategory = "auto"
    music: str = ""
    music_db: float = Field(default=-21, ge=-60, le=-18)
    music_lowpass_hz: int = Field(default=2200, ge=0, le=20000)
    framework: FrameworkId = "editorial_split"


def run(args, timeout=3600, cwd=None):
    return subprocess.run(list(map(str, args)), check=True, capture_output=True,
                          timeout=timeout, cwd=cwd).stdout


def ffmpeg(*args):
    run(["ffmpeg", "-nostdin", "-v", "error", "-y", *args])


_PROGRESS_KEYS = {
    "frame", "fps", "bitrate", "total_size",
    "out_time_us", "out_time_ms", "out_time", "dup_frames",
    "drop_frames", "speed", "progress",
}


def probe_media(path):
    raw = run(["ffprobe", "-v", "error", "-print_format", "json",
               "-show_format", "-show_streams", path])
    info = json.loads(raw.decode("utf-8", errors="replace"))
    duration = float((info.get("format") or {}).get("duration") or 0)
    streams = info.get("streams") or []
    video = next((s for s in streams if s.get("codec_type") == "video"), {})
    audio = next((s for s in streams if s.get("codec_type") == "audio"), {})
    return {
        "duration": duration if math.isfinite(duration) and duration > 0 else 0.0,
        "vcodec": (video.get("codec_name") or "").lower(),
        "height": int(video.get("height") or 0),
        "pix_fmt": (video.get("pix_fmt") or "").lower(),
        "acodec": (audio.get("codec_name") or "").lower(),
    }


def ffmpeg_progress(args, total_seconds, on_progress, timeout=3600):
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-progress", "pipe:1", "-nostats", *map(str, args)]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8", errors="replace")
    errors = []
    last_emit = 0.0
    deadline = time.monotonic() + timeout
    try:
        assert proc.stdout is not None
        for line in proc.stdout:
            if time.monotonic() > deadline:
                proc.kill()
                raise subprocess.TimeoutExpired(cmd, timeout)
            line = line.strip()
            if not line:
                continue
            key, sep, val = line.partition("=")
            if sep and (key in _PROGRESS_KEYS or key.startswith("stream_")):
                if key == "out_time_us":
                    try:
                        out_sec = max(0.0, int(val) / 1_000_000.0)
                    except ValueError:
                        continue
                    now = time.monotonic()
                    if now - last_emit >= 1.5:
                        last_emit = now
                        on_progress(out_sec)
            else:
                errors.append(line)
                if len(errors) > 50:
                    errors.pop(0)
        rc = proc.wait(timeout=max(1.0, deadline - time.monotonic()))
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
    if rc != 0:
        raise RuntimeError("\n".join(errors) or f"ffmpeg exited with code {rc}")


def media_duration(path):
    return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                      "-of", "csv=p=0", path]))


def directory(project_id):
    path = STUDIO / project_id
    if not re.fullmatch(r"[a-f0-9]{32}", project_id) or not (path / "state.json").is_file():
        raise HTTPException(404, "Summary project not found")
    return path


def state(path, **updates):
    current = read_json(path / "state.json", {})
    if updates:
        current.update(updates)
        atomic_write_json(path / "state.json", current)
    return current


def youtube_url(value):
    try:
        url = urlsplit(value)
        return (url.scheme == "https" and url.netloc.lower() in
                {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"})
    except ValueError:
        return False


def prepare(path, url, language, minutes):
    try:
        if url:
            state(path, detail="Downloading YouTube video")
            run([find_yt_dlp_binary(), "--ignore-config", "--no-playlist", "--restrict-filenames",
                 "-f", "bv*[height<=720][vcodec^=avc1]+ba[acodec^=mp4a]/bv*[height<=720][vcodec^=avc1]+ba/bv*[height<=720]+ba/b",
                 "--merge-output-format", "mp4",
                 "-o", path / "download.%(ext)s", "--", url])
            incoming = next(p for p in path.glob("download.*") if p.suffix in {".mp4", ".webm", ".mkv"})
        else:
            incoming = path / "upload"
        source = path / "source.mp4"
        info = probe_media(incoming)
        total_sec = info["duration"]
        video_ok = (info["vcodec"] == "h264" and 0 < info["height"] <= 720
                    and info["pix_fmt"] == "yuv420p")
        audio_ok = info["acodec"] == "aac"
        if video_ok and audio_ok:
            state(path, detail="Preparing video (fast copy)")
            ffmpeg("-i", incoming, "-map", "0:v:0", "-map", "0:a:0",
                   "-c", "copy", "-movflags", "+faststart", source)
        elif video_ok:
            state(path, detail="Preparing audio (fast video copy)")
            ffmpeg_progress(
                ["-i", incoming, "-map", "0:v:0", "-map", "0:a:0",
                 "-c:v", "copy", "-c:a", "aac", "-movflags", "+faststart", source],
                total_sec,
                lambda s: state(path, detail=(
                    f"Preparing audio ({min(99, int(s / total_sec * 100))}% · {s:.0f} / {total_sec:.0f}s)"
                    if total_sec > 0 else f"Preparing audio ({s:.0f}s)"
                )),
            )
        else:
            state(path, detail=(
                f"Transcoding video (0% · 0 / {total_sec:.0f}s)"
                if total_sec > 0 else "Transcoding video"
            ))
            ffmpeg_progress(
                ["-i", incoming, "-map", "0:v:0", "-map", "0:a:0", "-vf",
                 "scale=-2:min(720\\,ih)", "-c:v", "libx264", "-preset", "veryfast",
                 "-pix_fmt", "yuv420p", "-c:a", "aac", "-movflags", "+faststart", source],
                total_sec,
                lambda s: state(path, detail=(
                    f"Transcoding video ({min(99, int(s / total_sec * 100))}% · {s:.0f} / {total_sec:.0f}s)"
                    if total_sec > 0 else f"Transcoding video ({s:.0f}s)"
                )),
            )
        seconds = media_duration(source)
        if not math.isfinite(seconds) or seconds <= 0:
            raise ValueError("Invalid source duration")
        transcript = []
        from providers.tts import CosyVoiceTTS
        chunk = path / "transcription.wav"
        cursor = 0
        window = 30
        while cursor < seconds:
            start = cursor
            end = min(start + window, seconds)
            state(path, detail=f"Transcribing {start:.0f} / {seconds:.0f} seconds")
            ffmpeg("-ss", start, "-i", source, "-t", end-start, "-vn", "-ac", 1, "-ar", 16000, chunk)
            result = CosyVoiceTTS.transcribe_result(str(chunk), language=language)
            segments = result.get("segments") or [
                {"start": 0, "end": end - start, "text": result.get("text", "")}
            ]
            transcript.extend(
                {"start": start + clip["start"], "end": min(end, start + clip["end"]), "text": clip["text"]}
                for clip in segments if clip["text"].strip()
            )
            cursor = end
            if result.get("segments") is not None:
                window = 60
        atomic_write_json(path / "transcript.json", transcript)
        state(path, detail="Drafting scenes", duration=seconds)
        evidence = [{"text": json.dumps(transcript, ensure_ascii=False)}]
        for index in range(12):
            sample = seconds * (index + .5) / 12
            frame = path / "analysis-frame.jpg"
            ffmpeg("-ss", sample, "-i", source, "-frames:v", 1, frame)
            if frame.exists():
                evidence.extend([
                    {"text": f"Source frame at {sample:.2f} seconds"},
                    {"inline_data": {"mime_type": "image/jpeg", "data": _jpeg_b64(frame)}},
                ])
                frame.unlink()
        result = _gemini_json(evidence,
            f"""Summarize this source for an educated audience in {language} (traditional Chinese if zh).
Aim for {minutes} minutes including clips. Return an object with a scenes array.
Scene fields: title, narration, kind (clip/interview/photo/diagram), start and end in source seconds,
credit, framing (contain/cover), steps (2–3 ultra-concise keyword bullets shown outside the video frame, or diagram labels).
STRICT MOBILE CARD RULES:
- Each bullet in steps MUST be strictly 10–14 Traditional Chinese characters (keywords only, NO full sentences, NO filler).
- Do NOT generate micro-labels such as 原片子母畫面播, 原片子母框續播, or tiny timestamp tags inside steps or subtitles.
Use a dynamic Hook + 30s Speaker Intro + Chapter Highlight rhythm:
1) Cold-open with an original highlight clip (kind="interview", 6–12s, original audio + translated narration subtitle text) from the hook topic.
2) Immediately follow with a ~30-second opening narration (kind="clip") that introduces the speaker's credentials, background, and why their perspective carries weight before framing the episode's key themes.
3) Before each chapter's summary, first play that chapter's best original highlight clip (kind="interview", 8–15s, original audio + translated subtitle text), then follow with the narrator's summary (kind="clip", 20–40s) while the source video continues playing seamlessly in the picture-in-picture frame from where the highlight clip ended.
Always include 2–3 short, punchy keyword bullets (10–14 chars each) in steps for every scene. Pick source windows supported by the transcript and use transcript segment boundaries where available. Attribute allegations and avoid inventing facts, quotations, photographs or source labels.""", max_tokens=16000)
        draft = Draft(scenes=result["scenes"])
        for scene in draft.scenes:
            scene.start = min(scene.start, max(0, seconds - 1 / FPS))
            scene.end = min(seconds, max(scene.end, scene.start + 1 / FPS))
            scene.steps = [compact_bullet_text(s, BULLET_MAX_CJK_CHARS) for s in scene.steps if s.strip()][:3]
        atomic_write_json(path / "draft.json", draft.model_dump())
        state(path, status="ready", detail="Review source cuts before rendering")
    except Exception as error:
        log.exception("Summary import failed")
        state(path, status="error", detail=str(error))


@router.post("/antigravity-spec")
def create_antigravity_spec(
    url: str = Form(""),
    file: UploadFile | None = File(None),
    language: Literal["zh", "en", "ja"] = Form("zh"),
    minutes: float = Form(10, ge=1, le=30),
    presenter_enabled: bool = Form(False),
    presenter_seconds: float = Form(10.0, ge=0, le=120),
    avatar: str = Form(""),
    voice: str = Form(""),
    speed: float = Form(1.0, ge=0.5, le=2.0),
    music_mode: Literal["auto", "manual", "none"] = Form("auto"),
    music_category: MusicCategory = Form("auto"),
    music: str = Form(""),
    music_db: float = Form(-21.0, ge=-60.0, le=-18.0),
    music_lowpass_hz: int = Form(2200, ge=0, le=20000),
    framework: FrameworkId = Form("editorial_split"),
    framework_label: str = Form(""),
    notes: str = Form(""),
):
    from generators.antigravity_bridge import build_antigravity_prompt, resolve_project_id, save_video_spec

    url = url.strip()
    if not url and not file:
        raise HTTPException(400, "Provide a YouTube URL or upload a source video")
    if url and not youtube_url(url):
        raise HTTPException(400, "Provide a valid HTTPS YouTube URL")
    if presenter_enabled and presenter_seconds > 0 and not avatar.strip():
        raise HTTPException(400, "Select an avatar when Virtual Presenter is enabled")

    source_file = ""
    if file and file.filename:
        uploads = STUDIO / "uploads"
        uploads.mkdir(parents=True, exist_ok=True)
        safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(file.filename).name) or "upload.mp4"
        dest = uploads / f"{uuid.uuid4().hex[:8]}_{safe_name}"
        with dest.open("wb") as out:
            shutil.copyfileobj(file.file, out)
        source_file = str(dest)

    title = url or (Path(source_file).name if source_file else "Video Summary")
    spec = {
        "source_url": url,
        "source_file": source_file,
        "language": language,
        "minutes": minutes,
        "presenter": {
            "enabled": presenter_enabled,
            "avatar": avatar.strip(),
            "seconds": presenter_seconds,
        },
        "voice": {
            "profile": voice.strip(),
            "speed": speed,
        },
        "music": {
            "mode": music_mode,
            "category": music_category,
            "track": music.strip() if music_mode == "manual" else "",
            "db": music_db,
            "lowpass_hz": music_lowpass_hz,
        },
        "framework": framework,
        "framework_label": framework_label.strip() or framework,
        "narrative_structure": "hook_clip_then_chapter_highlights",
        "notes": notes.strip(),
    }
    spec_path = save_video_spec("video_summary_studio", title, spec)
    project_id = resolve_project_id("video_summary_studio", title, spec, spec_path)
    spec["project_id"] = project_id
    prompt = build_antigravity_prompt("video_summary_studio", title, spec_path, spec)
    try:
        spec_rel = str(spec_path.relative_to(ROOT)).replace("\\", "/")
    except ValueError:
        spec_rel = str(spec_path)
    return {
        "project_id": project_id,
        "spec_path": str(spec_path),
        "spec_rel": spec_rel,
        "prompt": prompt,
    }


@router.post("")
def create(background: BackgroundTasks, url: str = Form(""), file: UploadFile | None = File(None),
           language: Literal["zh", "en", "ja"] = Form("zh"), minutes: float = Form(10, ge=1, le=30)):
    url = url.strip()
    if bool(url) == bool(file) or (url and not youtube_url(url)):
        raise HTTPException(400, "Provide one HTTPS YouTube URL or upload one video")
    path = STUDIO / uuid.uuid4().hex
    path.mkdir(parents=True)
    if file:
        with (path / "upload").open("wb") as dest:
            shutil.copyfileobj(file.file, dest)
    state(path, status="processing", detail="Importing source", credit=url or Path(file.filename or "Uploaded video").name)
    background.add_task(prepare, path, url, language, minutes)
    return {"id": path.name}


@router.get("/{project_id}")
def get(project_id: str):
    path = directory(project_id)
    return {**state(path), "draft": read_json(path / "draft.json", None)}


@router.get("/{project_id}/media/{name}")
def get_media(project_id: str, name: Literal["source.mp4", "summary.mp4"]):
    path = directory(project_id)
    if not (path / name).exists():
        raise HTTPException(404, "Video is not ready")
    return FileResponse(path / name, media_type="video/mp4")


@router.put("/{project_id}/draft")
def save(project_id: str, draft: Draft):
    path = directory(project_id)
    atomic_write_json(path / "draft.json", draft.model_dump())
    return {"saved": True}




def render_summary(path, draft):
    try:
        from api_routes.remotion_console import (
            SUBTITLE_CJK_TARGET_MAX_CHARS,
            _split_long_cjk_clause,
            _split_subtitles,
            validate_subtitle_captions,
        )
        from generators.avatar_generator import generate_talking_avatar, load_avatar
        from generators.voice_generator import load_profile
        from providers.tts import get_tts_provider

        assets = path / "render_assets"
        assets.mkdir(exist_ok=True)
        avatar = load_avatar(draft.avatar) if draft.avatar else {}
        voice = draft.voice or avatar.get("voice_profile")
        profile = load_profile(voice)
        profile["speech_rate"] = 1.0
        provider = get_tts_provider(profile.get("provider") or "voai")
        source = path / "source.mp4"
        duration = media_duration(source)
        scenes = []
        for index, scene in enumerate(draft.scenes):
            state(path, detail=f"Preparing scene {index + 1} of {len(draft.scenes)}")
            item = scene.model_dump()
            frames = max(1, round((scene.end - scene.start) * FPS))
            stem = f"scene-{index}"
            if scene.narration.strip() and scene.kind != "interview":
                raw = assets / f"{stem}-raw.wav"
                audio = assets / f"{stem}.wav"
                provider.generate_speech(scene.narration, profile, raw)
                ffmpeg("-i", raw, "-af", f"atempo={draft.speed},loudnorm=I=-16:TP=-1.5:LRA=9",
                       "-ar", 48000, audio)
                frames = max(1, math.ceil(media_duration(audio) * FPS))
                item["audio"] = audio.name
                item["captions"] = [{"start": c["startFrame"], "frames": max(1, c["endFrame"] - c["startFrame"]),
                                     "text": c["text"]}
                                    for c in _split_subtitles(scene.narration, 0, frames / FPS, FPS)]
            if scene.kind in {"clip", "photo", "interview"}:
                item["credit"] = scene.credit or f'{state(path)["credit"]} · {int(scene.start)//60:02}:{int(scene.start)%60:02}'
                if scene.start >= duration or scene.end > duration + .001 or scene.start >= scene.end:
                    raise ValueError(f"Scene {index + 1}: source range is outside the video")
            if scene.kind == "photo":
                picture = assets / f"{stem}.jpg"
                ffmpeg("-ss", scene.start, "-i", source, "-frames:v", 1, picture)
            elif scene.kind in {"clip", "interview"}:
                picture = assets / f"{stem}.mp4"
                take = min(frames / FPS, scene.end - scene.start)
                ffmpeg("-ss", scene.start, "-i", source, "-t", take, "-c:v", "libx264",
                       "-preset", "veryfast", "-c:a", "aac", picture)
                if scene.kind == "clip" and take < frames / FPS:
                    padded = assets / f"{stem}-padded.mp4"
                    ffmpeg("-i", picture, "-an", "-vf", "tpad=stop_mode=clone:stop_duration=1000",
                           "-t", frames / FPS, "-c:v", "libx264", "-preset", "veryfast", padded)
                    picture = padded
            elif scene.kind == "presenter":
                if not avatar or not item.get("audio"):
                    raise ValueError("Presenter scenes need an avatar and narration")
                picture = assets / f"{stem}.mp4"
                generated = assets / f"{stem}-avatar.mp4"
                generate_talking_avatar(audio, avatar, generated, fps=FPS, strict=True)
                ffmpeg("-i", generated, "-an", "-vf", "fps=24,tpad=stop_mode=clone:stop_duration=1",
                       "-frames:v", frames, "-c:v", "libx264", "-preset", "veryfast", picture)
            else:
                picture = None
            item.update(frames=frames, picture=picture.name if picture else "",
                        chapterNum=f"{index + 1:02d}/{len(draft.scenes):02d}")
            scenes.append(item)

        total = sum(s["frames"] for s in scenes)
        presenter_intro = None
        if draft.presenter_enabled and draft.presenter_seconds > 0:
            if not avatar:
                raise ValueError("Select an avatar when Virtual Presenter is enabled")
            target_sec = min(float(draft.presenter_seconds), total / FPS)
            intro_frames = max(1, round(target_sec * FPS))
            state(path, detail=f"Generating virtual presenter intro ({target_sec:.0f}s)")
            intro_parts = []
            remaining = target_sec
            for idx, sc in enumerate(scenes):
                if remaining <= 0.05:
                    break
                seg_dur = min(remaining, sc["frames"] / FPS)
                part_wav = assets / f"presenter-part-{idx}.wav"
                if sc.get("audio"):
                    ffmpeg("-i", assets / sc["audio"], "-t", seg_dur, "-ac", 1, "-ar", 48000, part_wav)
                elif sc.get("kind") == "interview" and sc.get("picture"):
                    ffmpeg("-i", assets / sc["picture"], "-vn", "-t", seg_dur, "-ac", 1, "-ar", 48000, part_wav)
                else:
                    ffmpeg("-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono", "-t", seg_dur, part_wav)
                intro_parts.append(part_wav)
                remaining -= seg_dur
            intro_audio = assets / "presenter-intro.wav"
            if len(intro_parts) == 1:
                shutil.copy2(intro_parts[0], intro_audio)
            else:
                inputs = []
                for p in intro_parts:
                    inputs.extend(["-i", p])
                fc = "".join(f"[{i}:a]" for i in range(len(intro_parts))) + f"concat=n={len(intro_parts)}:v=0:a=1[a]"
                ffmpeg(*inputs, "-filter_complex", fc, "-map", "[a]", "-t", target_sec, "-ar", 48000, intro_audio)
            intro_generated = assets / "presenter-intro-raw.mp4"
            intro_video = assets / "presenter-intro.mp4"
            generate_talking_avatar(intro_audio, avatar, intro_generated, fps=FPS, strict=True)
            ffmpeg("-i", intro_generated, "-an", "-vf", f"fps={FPS},tpad=stop_mode=clone:stop_duration=1",
                   "-frames:v", intro_frames, "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", intro_video)
            presenter_intro = {
                "video": intro_video.name,
                "frames": intro_frames,
                "title": draft.scenes[0].title,
            }

        music = ""
        selected_music = ""
        track = None
        if draft.music_mode == "auto":
            from generators.music import pick_track
            context_text = " ".join(f"{s.title} {s.narration}" for s in draft.scenes[:6])
            preferred_mood = draft.music_category if draft.music_category != "auto" else "auto"
            track = pick_track(
                directory=str(ROOT / "data" / "music"),
                key=path.name,
                preferred=preferred_mood,
                topic=draft.scenes[0].title,
                context_text=context_text,
            )
        elif draft.music_mode == "manual" and draft.music:
            library = (ROOT / "data" / "music").resolve()
            candidate = (library / draft.music).resolve()
            if not candidate.is_relative_to(library) or not candidate.is_file():
                raise ValueError("Music track not found")
            track = candidate
        if track is not None:
            music = "ambient.m4a"
            selected_music = track.name
            af_parts = []
            if draft.music_lowpass_hz and draft.music_lowpass_hz > 0:
                af_parts.append(f"lowpass=f={int(draft.music_lowpass_hz)}")
            af_parts.append("equalizer=f=1600:t=q:w=1.2:g=-4")
            af_parts.append("loudnorm=I=-16:TP=-1.5:LRA=11")
            ffmpeg("-stream_loop", -1, "-i", track, "-vn", "-t", total / FPS,
                   "-af", ",".join(af_parts), "-c:a", "aac", assets / music)
            state(path, selected_music=selected_music)
        # Pre-render caption line-length gate: auto-resplit any overlong CJK cues before Remotion renders
        for s_idx, sc_item in enumerate(scenes):
            caps = sc_item.get("captions") or []
            if caps and validate_subtitle_captions(caps):
                fixed_caps = []
                for cap in caps:
                    txt = str(cap.get("text") or "").strip()
                    chunks = _split_long_cjk_clause(txt, max_chars=SUBTITLE_CJK_TARGET_MAX_CHARS)
                    if len(chunks) <= 1:
                        fixed_caps.append(cap)
                        continue
                    c_start = int(cap.get("start") or 0)
                    c_frames = max(len(chunks), int(cap.get("frames") or 1))
                    tot_ch = max(1, sum(len(ch) for ch in chunks))
                    cur_off = 0
                    for ci, ch in enumerate(chunks):
                        if ci == len(chunks) - 1:
                            cf = max(1, c_frames - cur_off)
                        else:
                            rem = len(chunks) - ci - 1
                            cf = max(1, min(int(round(c_frames * (len(ch) / tot_ch))), c_frames - cur_off - rem))
                        fixed_caps.append({"start": c_start + cur_off, "frames": cf, "text": ch})
                        cur_off += cf
                sc_item["captions"] = fixed_caps
            rem_violations = validate_subtitle_captions(sc_item.get("captions") or [])
            if rem_violations:
                log.warning("Pre-render subtitle warning in scene %d: %s", s_idx + 1, "; ".join(rem_violations[:3]))

        from generators.antigravity_bridge import get_mobile_readability_config

        mob_cfg = get_mobile_readability_config()
        props = path / "render.json"
        atomic_write_json(props, {
            "scenes": scenes,
            "frames": total,
            "music": music,
            "gain": min(10 ** (draft.music_db / 20), 10 ** (-18.0 / 20)),
            "fps": FPS,
            "width": 1920,
            "height": 1080,
            "framework": draft.framework,
            "presenterIntro": presenter_intro,
            "showProgressBar": True,
            "showSourceCredit": False,
            "mobileReadability": {
                "enabled": mob_cfg["enabled"],
                "fontScale": mob_cfg["font_scale"],
                "minHeadlinePx": mob_cfg["min_headline_font_px"],
                "minBodyPx": mob_cfg["min_body_font_px"],
                "minBulletPx": mob_cfg["min_bullet_font_px"],
                "maxBulletChars": mob_cfg["max_bullet_chars"],
                "minSubtitlePx": mob_cfg["min_subtitle_font_px"],
                "subtitleBottomPx": mob_cfg["subtitle_bottom_margin_px"],
            },
        })
        entry = REMOTION / "src" / "summary-entry.tsx"
        cli = REMOTION / "node_modules" / "@remotion" / "cli" / "remotion-cli.js"
        state(path, detail="Rendering with Remotion")
        pending = path / "pending.mp4"
        try:
            run(["node", cli, "render", entry, "VideoSummaryStudio", pending,
                 f"--public-dir={assets}", f"--props={props}", "--overwrite", "--concurrency=4"], cwd=REMOTION)
        except subprocess.CalledProcessError as error:
            raise RuntimeError(error.stderr.decode("utf-8", errors="replace")[-4000:]) from error
        pending.replace(path / "summary.mp4")
        state(path, status="complete", detail="Render complete", rendered_duration_seconds=round(total / FPS, 1))
    except Exception as error:
        log.exception("Summary render failed")
        state(path, status="error", detail=str(error))


@router.post("/{project_id}/render")
def render(project_id: str, draft: Draft, background: BackgroundTasks):
    with JOB_LOCK:
        path = directory(project_id)
        if state(path)["status"] in {"processing", "rendering"}:
            raise HTTPException(409, "The project already has an active job")
        if not (path / "source.mp4").is_file():
            raise HTTPException(409, "Import a source first")
        if any("/" in name or "\\" in name or name in {".", ".."} for name in (draft.avatar, draft.voice)):
            raise HTTPException(400, "Invalid avatar or voice name")
        if draft.presenter_enabled and draft.presenter_seconds > 0 and not draft.avatar:
            raise HTTPException(400, "Select an avatar when Virtual Presenter is enabled")
        atomic_write_json(path / "draft.json", draft.model_dump())
        state(path, status="rendering", detail="Preparing render")
    background.add_task(render_summary, path, draft)
    return {"started": True}


