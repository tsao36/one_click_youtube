"""Dual-Host YouTube Footage Commentary & Ambient Music Engine for Remotion Stage Studio."""
from __future__ import annotations

import array
import hashlib
import json
import math
import re
import shutil
import subprocess
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Callable, Optional

from core.config import PROJECTS_DIR, ROOT
from core.logging_setup import log
from core.models import Asset, Scene, Status
from core.project_manager import Project

FFMPEG = str(ROOT / "tools" / "ffmpeg" / "bin" / "ffmpeg.exe")
FFPROBE = str(ROOT / "tools" / "ffmpeg" / "bin" / "ffprobe.exe")
REMOTION_DIR = ROOT / "remotion-video"
PUBLIC_DIR = REMOTION_DIR / "public"
MUSIC_DIR = ROOT / "data" / "music"
AVATARS_DIR = ROOT / "data" / "avatars"
K21_PROPS_PATH = REMOTION_DIR / "src" / "k21-cypher" / "k21Props.json"
K21_SOURCE_VIDEO = ROOT / "projects" / "k21_cypher" / "source" / "k21_full.mp4"

SR = 48000
FPS = 30.0
CHANNELS = 2
AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".ogg", ".flac", ".aac"}

# Exact K21 clip timing defaults matching build_assets.py
K21_CLIP_DEFAULTS: dict[str, dict[str, Any]] = {
    "00_intro":      {"start": 19.0,  "dur": 9.0,  "photo_sec": None},
    "01_leo":        {"start": 42.5,  "dur": 6.0,  "photo_sec": 45.2},
    "02_chunyan":    {"start": 63.5,  "dur": 6.0,  "photo_sec": 66.5},
    "03_jerry":      {"start": 87.5,  "dur": 6.5,  "photo_sec": 96.5},
    "04_mrgin":      {"start": 109.5, "dur": 6.5,  "photo_sec": 116.0},
    "05_puzzleman":  {"start": 131.5, "dur": 6.5,  "photo_sec": 144.0},
    "06_didilong":   {"start": 152.5, "dur": 6.5,  "photo_sec": 160.0},
    "07_pearl":      {"start": 174.5, "dur": 6.5,  "photo_sec": 188.0},
    "08_zhaoyifan":  {"start": 197.5, "dur": 6.5,  "photo_sec": 199.0},
    "09_missko":     {"start": 219.5, "dur": 6.5,  "photo_sec": 224.0},
    "10_hsienching": {"start": 242.0, "dur": 6.5,  "photo_sec": 248.0},
    "11_softlipa":   {"start": 263.5, "dur": 6.5,  "photo_sec": 272.0},
    "12_gordon":     {"start": 283.5, "dur": 6.5,  "photo_sec": 292.0},
    "13_outro":      {"start": 355.0, "dur": 12.0, "photo_sec": 366.0},
}


def _run_cmd(cmd: list[str]) -> str:
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        raise RuntimeError(f"Command failed ({res.returncode}): {' '.join(cmd)}\n{res.stderr[-1000:]}")
    return res.stdout


def probe_duration(path: Path) -> float:
    out = _run_cmd([
        FFPROBE, "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(path),
    ])
    return float(out.strip())


# ---------------- Ambient Music Library Integration ----------------

def list_ambient_music_tracks() -> dict[str, Any]:
    """Scan data/music/ recursively and return cataloged ambient/BGM tracks."""
    from generators.music import (
        EXCLUDED_MUSIC_DIRS,
        MOOD_CATEGORY_METADATA,
        _is_excluded_music_path,
        maybe_sync_watch_folder,
    )

    if not MUSIC_DIR.exists():
        return {"tracks": [], "categories": dict(MOOD_CATEGORY_METADATA), "has_generated_ambient": False}

    try:
        if MUSIC_DIR.resolve() == (ROOT / "data" / "music").resolve():
            maybe_sync_watch_folder("data/music")
    except Exception as exc:
        log.warning("Watch folder auto-sync skipped in list_ambient_music_tracks: %s", exc)

    catalog_path = MUSIC_DIR / "catalog.json"
    catalog_data: dict[str, Any] = {}
    if catalog_path.exists():
        try:
            catalog_data = json.loads(catalog_path.read_text(encoding="utf-8"))
        except Exception as exc:
            log.warning("Could not read data/music/catalog.json: %s", exc)

    categories = dict(catalog_data.get("categories", {}))
    for mood_key, mood_meta in MOOD_CATEGORY_METADATA.items():
        categories.setdefault(mood_key, dict(mood_meta))

    by_rel = {t.get("filename"): t for t in catalog_data.get("tracks", [])}
    by_base = {t.get("basename"): t for t in catalog_data.get("tracks", [])}

    tracks: list[dict[str, Any]] = []
    has_ambient = False
    for p in sorted(MUSIC_DIR.rglob("*")):
        if not (p.is_file() and p.suffix.lower() in AUDIO_EXTS):
            continue
        rel = p.relative_to(MUSIC_DIR).as_posix()
        if _is_excluded_music_path(rel):
            continue
        if rel.startswith("ambient/"):
            has_ambient = True
        cat_entry = by_rel.get(rel) or by_base.get(p.name)
        if cat_entry and str(cat_entry.get("category", "")).strip().lower() in EXCLUDED_MUSIC_DIRS:
            continue
        if cat_entry:
            entry = dict(cat_entry)
            entry["id"] = rel
            entry["filename"] = rel
            entry["size_mb"] = round(p.stat().st_size / (1024 * 1024), 2)
            entry["url"] = f"/api/music/audio/{rel}"
            tracks.append(entry)
        else:
            cat_key = p.parent.name if p.parent != MUSIC_DIR else "custom"
            cat_label = categories.get(cat_key, {}).get("label", cat_key.replace("_", " ").title())
            tracks.append({
                "id": rel,
                "name": p.stem.replace("_", " ").title(),
                "category": cat_key,
                "category_label": cat_label,
                "filename": rel,
                "basename": p.name,
                "size_mb": round(p.stat().st_size / (1024 * 1024), 2),
                "mood": "Ambient",
                "description": "Local ambient or custom soundtrack.",
                "url": f"/api/music/audio/{rel}",
            })

    return {
        "tracks": tracks,
        "categories": categories,
        "total": len(tracks),
        "has_generated_ambient": has_ambient,
    }


def ensure_generated_ambient_tracks(duration_sec: float = 45.0) -> dict[str, Any]:
    """Synthesize local royalty-free ambient soundtracks into data/music/ambient/ via tools/generate_ambient_music.py."""
    import tools.generate_ambient_music as gam

    ambient_dir = MUSIC_DIR / "ambient"
    ambient_dir.mkdir(parents=True, exist_ok=True)
    gam.MUSIC_DIR = ambient_dir
    gam.FFMPEG = Path(FFMPEG)

    targets = [
        ("Calm_Ambient_Pad.mp3", gam.generate_calm_pad),
        ("Deep_Documentary_Drone.mp3", gam.generate_documentary_drone),
        ("Ocean_Breeze_Soundscape.mp3", gam.generate_ocean_breeze),
        ("LoFi_Warmth_Chills.mp3", gam.generate_lofi_warmth),
        ("Cinematic_Inspiration.mp3", gam.generate_cinematic_inspiration),
    ]
    generated: list[str] = []
    for fname, fn in targets:
        target = ambient_dir / fname
        if not target.exists() or target.stat().st_size < 10_000:
            fn(duration_sec)
            generated.append(f"ambient/{fname}")

    listing = list_ambient_music_tracks()
    listing["generated"] = generated
    return listing


def _safe_resolve_music_file(track_rel: str) -> Path | None:
    if not track_rel:
        return None
    music_root = MUSIC_DIR.resolve()
    candidate = (music_root / track_rel.replace("\\", "/").lstrip("/")).resolve()
    if not (candidate == music_root or music_root in candidate.parents):
        raise ValueError("Forbidden music track path")
    if candidate.is_file():
        return candidate
    # Fallback search by basename
    target_name = Path(track_rel).name.lower()
    for p in music_root.rglob("*"):
        if p.is_file() and p.name.lower() == target_name:
            return p
    return None


def prepare_bgm_track(
    bgm_mode: str,
    bgm_track_rel: Optional[str],
    out_mp3: Path,
    src_video: Optional[Path] = None,
    mv_bgm_start: float = 22.0,
    mv_bgm_dur: float = 18.0,
    lowpass_hz: int = 2200,
) -> Path | None:
    """Build a normalized, loop-ready 48kHz stereo MP3 soundtrack from either the ambient library or MV clip."""
    mode = (bgm_mode or "ambient_library").strip().lower()
    if mode == "none":
        return None

    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    lp_filter = f"lowpass=f={int(lowpass_hz)}," if lowpass_hz and int(lowpass_hz) > 0 else ""

    if mode == "mv_instrumental":
        if not src_video or not src_video.exists():
            raise FileNotFoundError("Source video not found for MV instrumental BGM mode")
        dur = max(4.0, float(mv_bgm_dur or 18.0))
        fade_out_st = max(0.2, dur - 0.5)
        af = (
            f"{lp_filter}"
            "loudnorm=I=-16:TP=-1.5:LRA=11,"
            f"afade=t=in:st=0:d=0.5,afade=t=out:st={fade_out_st:.3f}:d=0.5"
        )
        _run_cmd([
            FFMPEG, "-y",
            "-ss", f"{float(mv_bgm_start or 0.0):.3f}", "-t", f"{dur:.3f}",
            "-i", str(src_video),
            "-vn", "-af", af,
            "-c:a", "libmp3lame", "-b:a", "192k", "-ar", str(SR), "-ac", "2",
            str(out_mp3),
        ])
        return out_mp3

    # Default: ambient_library
    src_track = _safe_resolve_music_file(bgm_track_rel or "")
    if not src_track:
        return None
    dur = min(60.0, probe_duration(src_track))
    fade_out_st = max(0.2, dur - 0.5)
    af = (
        f"{lp_filter}"
        "loudnorm=I=-16:TP=-1.5:LRA=11,"
        f"afade=t=in:st=0:d=0.5,afade=t=out:st={fade_out_st:.3f}:d=0.5"
    )
    _run_cmd([
        FFMPEG, "-y",
        "-i", str(src_track),
        "-t", f"{dur:.3f}",
        "-vn", "-af", af,
        "-c:a", "libmp3lame", "-b:a", "192k", "-ar", str(SR), "-ac", "2",
        str(out_mp3),
    ])
    return out_mp3


# ---------------- Frame-Accurate Dual-Host Audio Mixer ----------------

def _decode_pcm_f32(path: Path) -> array.array:
    res = subprocess.run(
        [FFMPEG, "-v", "error", "-i", str(path), "-vn", "-ac", "2", "-ar", str(SR), "-f", "f32le", "pipe:1"],
        capture_output=True,
    )
    if res.returncode != 0:
        raise RuntimeError(f"Failed decoding {path}: {res.stderr.decode(errors='replace')}")
    arr = array.array("f")
    arr.frombytes(res.stdout)
    return arr


def _frame_to_sample(frame: float) -> int:
    return int(round((frame / FPS) * SR))


def _add_pcm(
    mix: array.array,
    src: array.array,
    start_sample: int,
    gain: float = 1.0,
    src_offset_samples: int = 0,
    max_samples: int | None = None,
    head_fade_samples: int = 0,
    tail_fade_samples: int = 0,
) -> None:
    total_samples = len(mix) // CHANNELS
    if start_sample >= total_samples:
        return
    src_total = len(src) // CHANNELS
    avail = max(0, src_total - src_offset_samples)
    if max_samples is not None:
        avail = min(avail, max_samples)
    count = min(avail, total_samples - start_sample)
    if count <= 0:
        return

    base = start_sample * CHANNELS
    src_base = src_offset_samples * CHANNELS
    fade_start = max(0, count - tail_fade_samples) if tail_fade_samples > 0 else count
    for s in range(count):
        g = gain
        if head_fade_samples > 0 and s < head_fade_samples:
            g *= s / head_fade_samples
        if tail_fade_samples > 0 and s >= fade_start:
            g *= max(0.0, 1.0 - (s - fade_start) / tail_fade_samples)
        si = src_base + s * CHANNELS
        mi = base + s * CHANNELS
        mix[mi] += src[si] * g
        mix[mi + 1] += src[si + 1] * g


def mix_dual_host_master_audio(
    props: dict[str, Any],
    public_dir: Path,
    out_mp3: Path,
    bgm_volume: float = 0.14,
    mv_volume: float = 0.95,
    duck_ramp_frames: int = 2,
    mv_head_trim_frames: int = 7,
    include_whoosh: bool = False,
) -> dict[str, Any]:
    """Mix soundtrack (ambient/MV), trimmed MV clips, optional whoosh SFX, and TTS turns into one stereo MP3."""
    total_frames = int(props["totalFrames"])
    total_samples = max(1, _frame_to_sample(total_frames))
    mix = array.array("f", [0.0]) * (total_samples * CHANNELS)

    bgm_vol = max(0.0, min(0.6, float(bgm_volume)))
    bgm_rel = props.get("bgmSrc")
    if bgm_rel and bgm_vol > 0.0 and (public_dir / bgm_rel).exists():
        bgm = _decode_pcm_f32(public_dir / bgm_rel)
        bgm_samples = max(1, len(bgm) // CHANNELS)
        env = array.array("f", [bgm_vol]) * total_samples
        ramp_samples = _frame_to_sample(max(0, int(duck_ramp_frames)))

        for seg in props["segments"]:
            s_samp = max(0, _frame_to_sample(seg["startFrame"]))
            e_samp = min(total_samples, _frame_to_sample(seg["startFrame"] + seg["durationInFrames"]))
            if seg["kind"] == "mv_clip":
                for i in range(s_samp, e_samp):
                    env[i] = 0.0
                if ramp_samples > 0:
                    pre_s = max(0, s_samp - ramp_samples)
                    span_pre = s_samp - pre_s
                    for k in range(span_pre):
                        val = bgm_vol * (1.0 - k / span_pre)
                        if val < env[pre_s + k]:
                            env[pre_s + k] = val
                    post_e = min(total_samples, e_samp + ramp_samples)
                    span_post = post_e - e_samp
                    for k in range(span_post):
                        val = bgm_vol * (k / span_post)
                        if val < env[e_samp + k]:
                            env[e_samp + k] = val
            elif seg["kind"] == "outro_cta":
                outro_vol = min(0.45, bgm_vol * 1.35)
                for i in range(s_samp, e_samp):
                    env[i] = outro_vol

        tail_s = max(0, total_samples - _frame_to_sample(30))
        tail_span = total_samples - tail_s
        if tail_span > 0:
            start_g = env[tail_s]
            for k in range(tail_span):
                env[tail_s + k] = start_g * (1.0 - k / tail_span)

        for s in range(total_samples):
            g = env[s]
            if g != 0.0:
                b_idx = (s % bgm_samples) * CHANNELS
                m_idx = s * CHANNELS
                mix[m_idx] += bgm[b_idx] * g
                mix[m_idx + 1] += bgm[b_idx + 1] * g

    whoosh_rel = props.get("whooshSrc")
    whoosh = (
        _decode_pcm_f32(public_dir / whoosh_rel)
        if include_whoosh and whoosh_rel and (public_dir / whoosh_rel).exists()
        else None
    )

    mv_head_offset = _frame_to_sample(max(0, int(mv_head_trim_frames)))
    mv_gain = max(0.0, min(1.2, float(mv_volume)))
    for seg in props["segments"]:
        if seg["kind"] == "mv_clip" and seg.get("clipSrc"):
            s_samp = _frame_to_sample(seg["startFrame"])
            max_samp = _frame_to_sample(seg["durationInFrames"])
            clip_pcm = _decode_pcm_f32(public_dir / seg["clipSrc"])
            _add_pcm(
                mix,
                clip_pcm,
                s_samp,
                gain=mv_gain,
                src_offset_samples=mv_head_offset,
                max_samples=max_samp,
                head_fade_samples=480,
                tail_fade_samples=480,
            )
            if whoosh is not None:
                _add_pcm(mix, whoosh, s_samp, gain=0.12)

        for turn in seg.get("turns", []):
            t_samp = _frame_to_sample(seg["startFrame"] + turn["startOffsetFrames"])
            tts_pcm = _decode_pcm_f32(public_dir / turn["audioSrc"])
            _add_pcm(mix, tts_pcm, t_samp, gain=1.0)

    for i in range(len(mix)):
        v = mix[i]
        if v > 0.98:
            mix[i] = 0.98
        elif v < -0.98:
            mix[i] = -0.98

    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        [
            FFMPEG, "-y",
            "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "pipe:0",
            "-c:a", "libmp3lame", "-b:a", "192k",
            str(out_mp3),
        ],
        input=mix.tobytes(),
        capture_output=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg MP3 encode failed: {proc.stderr.decode(errors='replace')}")

    dur = probe_duration(out_mp3)
    vol = subprocess.run(
        [FFMPEG, "-i", str(out_mp3), "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    mean_db = None
    max_db = None
    for line in vol.stderr.splitlines():
        if "mean_volume:" in line:
            mean_db = line.split("mean_volume:", 1)[1].strip()
        elif "max_volume:" in line:
            max_db = line.split("max_volume:", 1)[1].strip()
    return {"duration_sec": round(dur, 3), "mean_volume": mean_db, "max_volume": max_db}


# ---------------- K21 Preset Loader & End-to-End Pipeline ----------------

def load_k21_sample_config() -> dict[str, Any]:
    """Build the editable Dual-Host preset from the verified K21 Cypher production."""
    sections: list[dict[str, Any]] = []
    title = "顏社《K21 Cypher：饒舌歌》全陣容導覽"
    subtitle = "嘻哈小曹 × Kelly 帶你看懂 12 位饒舌歌手一鏡到底接力"

    if K21_PROPS_PATH.exists():
        props = json.loads(K21_PROPS_PATH.read_text(encoding="utf-8"))
        title = props.get("title", title)
        subtitle = props.get("subtitle", subtitle)
        segs = props.get("segments", [])
        i = 0
        while i < len(segs):
            seg = segs[i]
            if seg["kind"] == "intro_chat":
                sections.append({
                    "id": "intro_chat",
                    "kind": "intro_chat",
                    "label": "開場對談 (Intro Chat)",
                    "turns": [
                        {"lineId": t["lineId"], "speaker": t["speaker"], "text": t["text"]}
                        for t in seg.get("turns", [])
                    ],
                })
                i += 1
            elif seg["kind"] == "mv_clip":
                clip_key = seg["id"].replace("mv_", "", 1)
                cdef = K21_CLIP_DEFAULTS.get(clip_key, {"start": 0.0, "dur": 6.5, "photo_sec": None})
                turns = []
                if i + 1 < len(segs) and segs[i + 1]["kind"] == "commentary":
                    turns = [
                        {"lineId": t["lineId"], "speaker": t["speaker"], "text": t["text"]}
                        for t in segs[i + 1].get("turns", [])
                    ]
                    i += 2
                else:
                    i += 1
                sections.append({
                    "id": clip_key,
                    "kind": "mv_and_commentary",
                    "label": seg.get("clipLabel") or clip_key,
                    "clip_start_sec": cdef["start"],
                    "clip_dur_sec": cdef["dur"],
                    "photo_sec": cdef["photo_sec"],
                    "artist": seg.get("artist"),
                    "turns": turns,
                })
            else:
                i += 1

    rendered_mp4 = REMOTION_DIR / "out" / "k21_cypher_intro.mp4"
    thumb_jpg = ROOT / "projects" / "k21_cypher" / "k21_thumbnail.jpg"
    return {
        "source_url": "https://www.youtube.com/watch?v=jFrJtmakn-M",
        "title": title,
        "subtitle": subtitle,
        "cta_headline": "這 12 段裡面，哪一位最讓你驚豔？",
        "cta_subline": "歡迎在留言區告訴嘻哈小曹和 Kelly！",
        "host_a": {
            "name": "嘻哈小曹",
            "subtitle": "資深嘻哈聽眾 · 廠牌導遊",
            "accent": "#F59E0B",
            "avatar_name": "nerd_tsao",
            "still_sec": None,
            "voice_profile": "voai_明達",
            "speech_rate": 1.08,
        },
        "host_b": {
            "name": "Kelly",
            "subtitle": "流行樂聽眾 · 好奇提問擔當",
            "accent": "#FB7185",
            "avatar_name": "colllege_girl",
            "still_sec": 3.5,
            "voice_profile": "voai_若帆",
            "speech_rate": 1.08,
        },
        "lipsync": {
            "scope": "intro_outro",
            "engine": "kling_pro",
            "idle_mode": "still_photo",
        },
        "cuts": {
            "mode": "razor_hard",
            "mv_head_trim_frames": 7,
            "mv_tail_trim_frames": 9,
            "commentary_lead_frames": 0,
            "inter_turn_gap_frames": 3,
            "mv_volume": 0.95,
            "include_whoosh": False,
        },
        "soundtrack": {
            "bgm_mode": "ambient_library",
            "bgm_track": "chill/Taipei Midnight.wav",
            "bgm_volume": 0.14,
            "bgm_lowpass_hz": 2200,
            "duck_ramp_frames": 2,
            "mv_bgm_start_sec": 22.0,
            "mv_bgm_dur_sec": 18.0,
        },
        "sections": sections,
        "sample_video_url": "/remotion-out/k21_cypher_intro.mp4" if rendered_mp4.exists() else None,
        "sample_thumbnail_exists": thumb_jpg.exists(),
    }


def _clean_for_tts(text: str) -> str:
    t = text.replace("**", "").replace("……", "，").replace("——", "，")
    t = re.sub(r"[「」『』《》〈〉（）()]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def _resolve_avatar_dir(name_or_display: str) -> Path:
    target = (name_or_display or "").strip()
    if target and (AVATARS_DIR / target).is_dir():
        return AVATARS_DIR / target
    t_low = target.lower()
    if AVATARS_DIR.exists():
        for d in sorted(AVATARS_DIR.iterdir()):
            if not d.is_dir():
                continue
            if d.name.lower() == t_low:
                return d
            aj = d / "avatar.json"
            if aj.exists():
                try:
                    disp = str(json.loads(aj.read_text(encoding="utf-8")).get("display_name") or "").strip().lower()
                    if disp == t_low:
                        return d
                except Exception:
                    pass
    raise FileNotFoundError(f"Avatar '{name_or_display}' not found in data/avatars")


def _prepare_host_visuals(
    host_cfg: dict[str, Any],
    key: str,
    job_avatars_dir: Path,
    idle_mode: str,
) -> tuple[str, str | None, int | None, dict[str, Any]]:
    av_dir = _resolve_avatar_dir(host_cfg.get("avatar_name") or ("nerd_tsao" if key == "tsao" else "colllege_girl"))
    av_meta = json.loads((av_dir / "avatar.json").read_text(encoding="utf-8"))
    av_meta["name"] = av_dir.name

    still_out = job_avatars_dir / f"{key}.png"
    still_sec = host_cfg.get("still_sec")
    base_vid = av_dir / "base_video.mp4"
    if still_sec is not None and str(still_sec).strip() != "" and base_vid.exists():
        _run_cmd([FFMPEG, "-y", "-ss", f"{float(still_sec):.3f}", "-i", str(base_vid), "-vframes", "1", str(still_out)])
    elif (av_dir / "portrait.png").exists():
        shutil.copy2(av_dir / "portrait.png", still_out)
    elif base_vid.exists():
        _run_cmd([FFMPEG, "-y", "-ss", "0.5", "-i", str(base_vid), "-vframes", "1", str(still_out)])

    loop_rel = None
    loop_frames = None
    if idle_mode == "base_video_loop" and base_vid.exists():
        loop_out = job_avatars_dir / f"{key}_loop.mp4"
        vf = "scale=960:540:force_original_aspect_ratio=increase,crop=960:540,fps=30,split[a][b];[b]reverse[r];[a][r]concat=n=2:v=1:a=0,format=yuv420p[v]"
        _run_cmd([
            FFMPEG, "-y", "-i", str(base_vid), "-filter_complex", vf,
            "-map", "[v]", "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p",
            str(loop_out),
        ])
        loop_rel = loop_out.relative_to(PUBLIC_DIR).as_posix()
        loop_frames = max(30, int(round(probe_duration(loop_out) * FPS)))

    return still_out.relative_to(PUBLIC_DIR).as_posix(), loop_rel, loop_frames, av_meta


def _download_or_reuse_source_video(source_url: str, job_dir: Path) -> Path:
    url = (source_url or "").strip()
    if "jFrJtmakn-M" in url and K21_SOURCE_VIDEO.exists() and K21_SOURCE_VIDEO.stat().st_size > 1_000_000:
        return K21_SOURCE_VIDEO
    url_hash = hashlib.sha1(url.encode("utf-8")).hexdigest()[:10]
    cache_mp4 = ROOT / "projects" / "k21_cypher" / "source" / f"yt_{url_hash}.mp4"
    cache_mp4.parent.mkdir(parents=True, exist_ok=True)
    if cache_mp4.exists() and cache_mp4.stat().st_size > 500_000:
        return cache_mp4

    import yt_dlp
    ydl_opts = {
        "format": "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[height<=1080][ext=mp4]/best",
        "merge_output_format": "mp4",
        "outtmpl": str(cache_mp4),
        "ffmpeg_location": str(ROOT / "tools" / "ffmpeg" / "bin"),
        "quiet": True,
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([url])
    if not cache_mp4.exists():
        raise RuntimeError(f"Failed to download source YouTube video: {url}")
    return cache_mp4


def run_dual_host_render_pipeline(
    req_dict: dict[str, Any],
    job_id: str,
    update_progress: Callable[[int, str], None],
) -> dict[str, Any]:
    """Full customizable pipeline: MV download/trim -> dual TTS -> lip-sync -> ambient/MV soundtrack -> 1080p Remotion."""
    from generators.avatar_generator import generate_talking_avatar
    from generators.voice_generator import load_profile
    from providers.tts import get_tts_provider

    job_dir = PUBLIC_DIR / "console-jobs" / job_id
    avatars_dir = job_dir / "avatars"
    clips_dir = job_dir / "clips"
    photos_dir = job_dir / "photos"
    tts_dir = job_dir / "tts"
    lipsync_dir = job_dir / "lipsync"
    audio_dir = job_dir / "audio"
    for d in (avatars_dir, clips_dir, photos_dir, tts_dir, lipsync_dir, audio_dir):
        d.mkdir(parents=True, exist_ok=True)

    # 1. Source YouTube Video
    update_progress(6, "正在準備原片 YouTube 影像素材...")
    src_video = _download_or_reuse_source_video(req_dict["source_url"], job_dir)

    host_a = req_dict["host_a"]
    host_b = req_dict["host_b"]
    lipsync_cfg = req_dict.get("lipsync") or {}
    cuts_cfg = req_dict.get("cuts") or {}
    sound_cfg = req_dict.get("soundtrack") or {}

    idle_mode = lipsync_cfg.get("idle_mode", "still_photo")
    lipsync_scope = lipsync_cfg.get("scope", "intro_outro")
    lipsync_engine = lipsync_cfg.get("engine", "kling_pro")

    cut_mode = cuts_cfg.get("mode", "razor_hard")
    mv_head_trim = max(0, int(cuts_cfg.get("mv_head_trim_frames", 7 if cut_mode == "razor_hard" else 0)))
    mv_tail_trim = max(0, int(cuts_cfg.get("mv_tail_trim_frames", 9 if cut_mode == "razor_hard" else 0)))
    comm_lead = max(0, int(cuts_cfg.get("commentary_lead_frames", 0)))
    gap_frames = max(0, int(cuts_cfg.get("inter_turn_gap_frames", 3)))
    mv_volume = float(cuts_cfg.get("mv_volume", 0.95))
    include_whoosh = bool(cuts_cfg.get("include_whoosh", False))

    # 2. Prepare host stills & optional idle loops
    update_progress(12, "正在準備雙主持頭像與靜態定格畫面...")
    tsao_rel, tsao_loop_rel, tsao_loop_frames, av_tsao = _prepare_host_visuals(host_a, "tsao", avatars_dir, idle_mode)
    girl_rel, girl_loop_rel, girl_loop_frames, av_girl = _prepare_host_visuals(host_b, "girl", avatars_dir, idle_mode)

    # 3. Trim MV clips & extract artist photos
    sections = req_dict.get("sections") or []
    mv_sections = [s for s in sections if s.get("kind") == "mv_and_commentary"]
    clip_durations: dict[str, float] = {}
    clip_rel_by_id: dict[str, str] = {}
    photo_rel_by_id: dict[str, str] = {}

    for idx, sec in enumerate(mv_sections):
        sid = sec["id"]
        st = float(sec.get("clip_start_sec", 0.0))
        dur = max(1.0, float(sec.get("clip_dur_sec", 6.0)))
        out_clip = clips_dir / f"clip_{sid}.mp4"
        pre = max(0.0, st - 1.5)
        offset = st - pre
        fade_out_st = max(0.0, dur - 0.25)
        af = f"loudnorm=I=-16:TP=-1.5:LRA=11,afade=t=in:st=0:d=0.22,afade=t=out:st={fade_out_st:.3f}:d=0.25"
        _run_cmd([
            FFMPEG, "-y",
            "-ss", f"{pre:.3f}", "-i", str(src_video),
            "-ss", f"{offset:.3f}", "-t", f"{dur:.3f}",
            "-vf", "scale=1920:1080:flags=lanczos,fps=30",
            "-af", af,
            "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ar", str(SR), "-ac", "2",
            "-movflags", "+faststart",
            str(out_clip),
        ])
        clip_durations[sid] = probe_duration(out_clip)
        clip_rel_by_id[sid] = out_clip.relative_to(PUBLIC_DIR).as_posix()

        p_sec = sec.get("photo_sec")
        if p_sec is not None and str(p_sec).strip() != "":
            out_photo = photos_dir / f"photo_{sid}.jpg"
            _run_cmd([
                FFMPEG, "-y", "-ss", f"{float(p_sec):.3f}", "-i", str(src_video),
                "-frames:v", "1", "-vf", "scale=1920:1080:flags=lanczos", "-q:v", "2",
                str(out_photo),
            ])
            photo_rel_by_id[sid] = out_photo.relative_to(PUBLIC_DIR).as_posix()

        update_progress(14 + int(round(((idx + 1) / max(1, len(mv_sections))) * 14)), f"已裁切原片片段 {idx + 1}/{len(mv_sections)}")

    # 4. Synthesize TTS for both hosts (reusing cached K21 TTS if text + voice + rate unchanged)
    update_progress(30, "正在使用 TTS 合成雙主持對話音軌...")
    tts_prov = get_tts_provider("voai")
    prof_a = dict(load_profile(host_a.get("voice_profile") or "voai_明達"))
    prof_a["speech_rate"] = float(host_a.get("speech_rate") or 1.08)
    prof_b = dict(load_profile(host_b.get("voice_profile") or "voai_若帆"))
    prof_b["speech_rate"] = float(host_b.get("speech_rate") or 1.08)

    k21_tts_cache: dict[str, dict[str, Any]] = {}
    if K21_PROPS_PATH.exists():
        try:
            old_p = json.loads(K21_PROPS_PATH.read_text(encoding="utf-8"))
            for seg in old_p.get("segments", []):
                for t in seg.get("turns", []):
                    k21_tts_cache[t["lineId"]] = t
        except Exception:
            pass

    all_turns_built: dict[str, dict[str, Any]] = {}
    for sec in sections:
        for turn in sec.get("turns", []):
            lid = turn["lineId"]
            sp = turn["speaker"]
            text = (turn.get("text") or "").strip()
            out_mp3 = tts_dir / f"line_{lid}_{sp}.mp3"

            # Reuse K21 pre-synthesized line if voice, rate, and text match
            cached = k21_tts_cache.get(lid)
            expected_prof = host_a.get("voice_profile") if sp == "tsao" else host_b.get("voice_profile")
            expected_rate = float(host_a.get("speech_rate", 1.08) if sp == "tsao" else host_b.get("speech_rate", 1.08))
            default_prof = "voai_明達" if sp == "tsao" else "voai_若帆"
            if (
                cached
                and cached.get("text") == text
                and cached.get("speaker") == sp
                and expected_prof == default_prof
                and abs(expected_rate - 1.08) < 0.01
                and (PUBLIC_DIR / cached["audioSrc"]).exists()
            ):
                shutil.copy2(PUBLIC_DIR / cached["audioSrc"], out_mp3)
            else:
                raw_wav = tts_dir / f"line_{lid}_{sp}_raw.wav"
                norm_wav = tts_dir / f"line_{lid}_{sp}_norm.wav"
                prof = prof_a if sp == "tsao" else prof_b
                prov = get_tts_provider(prof.get("provider") or "voai")
                prov.generate_speech(_clean_for_tts(text), prof, raw_wav)
                af1 = (
                    "highpass=f=45,silenceremove=start_periods=1:start_threshold=-48dB:start_silence=0.03,"
                    "areverse,silenceremove=start_periods=1:start_threshold=-48dB:start_silence=0.04,areverse,"
                    "loudnorm=I=-16:TP=-1.5:LRA=11,alimiter=limit=0.89"
                )
                _run_cmd([FFMPEG, "-y", "-i", str(raw_wav), "-af", af1, "-ac", "1", "-ar", str(SR), "-c:a", "pcm_s16le", str(norm_wav)])
                d1 = probe_duration(norm_wav)
                fst = max(0.0, d1 - 0.030)
                _run_cmd([
                    FFMPEG, "-y", "-i", str(norm_wav),
                    "-af", f"afade=t=in:st=0:d=0.025:curve=hsin,afade=t=out:st={fst:.3f}:d=0.030:curve=hsin,apad=pad_dur=0.04",
                    "-ac", "1", "-ar", str(SR), "-c:a", "libmp3lame", "-b:a", "192k", str(out_mp3),
                ])
                raw_wav.unlink(missing_ok=True)
                norm_wav.unlink(missing_ok=True)

            dur_s = probe_duration(out_mp3)
            all_turns_built[lid] = {
                "lineId": lid,
                "speaker": sp,
                "speakerName": host_a["name"] if sp == "tsao" else host_b["name"],
                "text": text,
                "audioSrc": out_mp3.relative_to(PUBLIC_DIR).as_posix(),
                "durationSec": round(dur_s, 3),
                "durationFrames": max(15, math.ceil(dur_s * FPS)),
                "_section_kind": sec.get("kind"),
                "_section_id": sec.get("id"),
            }

    # 5. Optional AI Lip-Sync generation (reusing existing K21 Kling Pro clips when matching!)
    lipsync_ids: set[str] = set()
    if lipsync_scope == "all":
        lipsync_ids = set(all_turns_built.keys())
    elif lipsync_scope == "intro_only":
        lipsync_ids = {lid for lid, info in all_turns_built.items() if info["_section_kind"] == "intro_chat"}
    elif lipsync_scope == "intro_outro":
        last_comm_id = mv_sections[-1]["id"] if mv_sections else ""
        lipsync_ids = {
            lid for lid, info in all_turns_built.items()
            if info["_section_kind"] == "intro_chat" or info["_section_id"] == last_comm_id
        }

    if lipsync_ids:
        update_progress(45, f"正在為 {len(lipsync_ids)} 段對話準備 AI 口型同步 ({lipsync_engine})...")

        def _do_lipsync(lid: str) -> tuple[str, str]:
            info = all_turns_built[lid]
            sp = info["speaker"]
            av = av_tsao if sp == "tsao" else av_girl
            out_ls = lipsync_dir / f"turn_{lid}_{sp}.mp4"
            cached = k21_tts_cache.get(lid)
            expected_av = "nerd_tsao" if sp == "tsao" else "colllege_girl"
            if (
                cached
                and cached.get("lipSyncVideoSrc")
                and (PUBLIC_DIR / cached["lipSyncVideoSrc"]).exists()
                and av["name"] == expected_av
                and cached.get("text") == info["text"]
                and lipsync_engine == "kling_pro"
            ):
                shutil.copy2(PUBLIC_DIR / cached["lipSyncVideoSrc"], out_ls)
            else:
                raw_ls = lipsync_dir / f"turn_{lid}_{sp}_raw.mp4"
                generate_talking_avatar(
                    audio_path=PUBLIC_DIR / info["audioSrc"],
                    avatar=av,
                    output_mp4=raw_ls,
                    engine=lipsync_engine,
                    strict=True,
                )
                _run_cmd([
                    FFMPEG, "-y", "-i", str(raw_ls), "-an",
                    "-vf", "scale=960:540:force_original_aspect_ratio=increase,crop=960:540,fps=30",
                    "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart", str(out_ls),
                ])
                raw_ls.unlink(missing_ok=True)
            return lid, out_ls.relative_to(PUBLIC_DIR).as_posix()

        with ThreadPoolExecutor(max_workers=4) as pool:
            futs = [pool.submit(_do_lipsync, lid) for lid in sorted(lipsync_ids)]
            for fut in as_completed(futs):
                lid, ls_rel = fut.result()
                all_turns_built[lid]["lipSyncVideoSrc"] = ls_rel

    # 6. Prepare Ambient / MV Soundtrack
    update_progress(62, "正在套用環境配樂與混音時間軸...")
    bgm_path = prepare_bgm_track(
        bgm_mode=sound_cfg.get("bgm_mode", "ambient_library"),
        bgm_track_rel=sound_cfg.get("bgm_track"),
        out_mp3=audio_dir / "bgm_bed.mp3",
        src_video=src_video,
        mv_bgm_start=float(sound_cfg.get("mv_bgm_start_sec", 22.0)),
        mv_bgm_dur=float(sound_cfg.get("mv_bgm_dur_sec", 18.0)),
        lowpass_hz=int(sound_cfg.get("bgm_lowpass_hz", 2200)),
    )
    whoosh_src = ROOT / "data" / "sfx" / "whoosh.wav"
    whoosh_rel = None
    if include_whoosh and whoosh_src.exists():
        shutil.copy2(whoosh_src, audio_dir / "whoosh.wav")
        whoosh_rel = (audio_dir / "whoosh.wav").relative_to(PUBLIC_DIR).as_posix()

    # 7. Assemble Timeline Props
    segments: list[dict[str, Any]] = []
    roster: list[dict[str, Any]] = []
    cursor = 0

    for sec in sections:
        if sec.get("kind") == "intro_chat":
            rel = 2
            turns_out = []
            sec_turns = sec.get("turns", [])
            for idx, t in enumerate(sec_turns):
                built = dict(all_turns_built[t["lineId"]])
                built.pop("_section_kind", None)
                built.pop("_section_id", None)
                built["startOffsetFrames"] = rel
                turns_out.append(built)
                rel += built["durationFrames"] + (gap_frames if idx < len(sec_turns) - 1 else 0)
            dur_f = rel + 2
            segments.append({
                "id": "intro_chat",
                "kind": "intro_chat",
                "startFrame": cursor,
                "durationInFrames": dur_f,
                "turns": turns_out,
            })
            cursor += dur_f
        elif sec.get("kind") == "mv_and_commentary":
            sid = sec["id"]
            artist_obj = dict(sec["artist"]) if sec.get("artist") else None
            if artist_obj and sid in photo_rel_by_id:
                artist_obj["photoSrc"] = photo_rel_by_id[sid]
            if artist_obj and sid != "13_outro":
                roster.append(artist_obj)

            mv_dur_f = max(30, math.floor(clip_durations[sid] * FPS) - mv_head_trim - mv_tail_trim)
            segments.append({
                "id": f"mv_{sid}",
                "kind": "mv_clip",
                "startFrame": cursor,
                "durationInFrames": mv_dur_f,
                "clipSrc": clip_rel_by_id[sid],
                "clipLabel": sec.get("label") or sid,
                "artist": artist_obj,
                "turns": [],
            })
            cursor += mv_dur_f

            sec_turns = sec.get("turns", [])
            if sec_turns:
                rel = comm_lead
                turns_out = []
                for idx, t in enumerate(sec_turns):
                    built = dict(all_turns_built[t["lineId"]])
                    built.pop("_section_kind", None)
                    built.pop("_section_id", None)
                    built["startOffsetFrames"] = rel
                    turns_out.append(built)
                    rel += built["durationFrames"] + (gap_frames if idx < len(sec_turns) - 1 else 0)
                c_dur = rel + 2
                segments.append({
                    "id": f"commentary_{sid}",
                    "kind": "commentary",
                    "startFrame": cursor,
                    "durationInFrames": c_dur,
                    "artist": artist_obj,
                    "turns": turns_out,
                })
                cursor += c_dur

    segments.append({
        "id": "outro_cta",
        "kind": "outro_cta",
        "startFrame": cursor,
        "durationInFrames": 120,
        "artist": None,
        "turns": [],
    })
    cursor += 120

    props = {
        "title": req_dict.get("title") or "顏社《K21 Cypher：饒舌歌》全陣容導覽",
        "subtitle": req_dict.get("subtitle") or f"{host_a['name']} × {host_b['name']} 導覽",
        "fps": 30,
        "totalFrames": cursor,
        "totalDurationSec": round(cursor / FPS, 2),
        "bgmSrc": bgm_path.relative_to(PUBLIC_DIR).as_posix() if bgm_path else "",
        "whooshSrc": whoosh_rel,
        "mvCutMode": cut_mode,
        "mvStartFromFrames": mv_head_trim,
        "idleAvatarMode": idle_mode,
        "sourceUrl": req_dict.get("source_url") or "",
        "ctaHeadline": req_dict.get("cta_headline") or "這 12 段裡面，哪一位最讓你驚豔？",
        "ctaSubline": req_dict.get("cta_subline") or f"歡迎在留言區告訴{host_a['name']}和 {host_b['name']}！",
        "hosts": {
            "tsao": {
                "name": host_a["name"],
                "subtitle": host_a.get("subtitle") or "導遊講解",
                "accent": host_a.get("accent") or "#F59E0B",
            },
            "girl": {
                "name": host_b["name"],
                "subtitle": host_b.get("subtitle") or "現場反應",
                "accent": host_b.get("accent") or "#FB7185",
            },
        },
        "avatars": {
            "tsao": tsao_rel,
            "girl": girl_rel,
            "tsaoLoop": tsao_loop_rel,
            "girlLoop": girl_loop_rel,
            "tsaoLoopFrames": tsao_loop_frames,
            "girlLoopFrames": girl_loop_frames,
        },
        "roster": roster,
        "segments": segments,
    }

    master_mp3 = audio_dir / "master_mix.mp3"
    mix_dual_host_master_audio(
        props=props,
        public_dir=PUBLIC_DIR,
        out_mp3=master_mp3,
        bgm_volume=float(sound_cfg.get("bgm_volume", 0.14)),
        mv_volume=mv_volume,
        duck_ramp_frames=int(sound_cfg.get("duck_ramp_frames", 2)),
        mv_head_trim_frames=mv_head_trim,
        include_whoosh=include_whoosh,
    )
    props["masterAudioSrc"] = master_mp3.relative_to(PUBLIC_DIR).as_posix()

    props_path = job_dir / "props.json"
    props_path.write_text(json.dumps(props, indent=2, ensure_ascii=False), encoding="utf-8")

    # 8. Render 1080p via Remotion
    update_progress(70, "正在啟動 Remotion 1080p 渲染...")
    out_mp4 = REMOTION_DIR / "out" / f"{job_id}.mp4"
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    npx_bin = "npx.cmd" if shutil.which("npx.cmd") else "npx"
    cmd = [
        npx_bin, "remotion", "render", "src/index.ts", "K21CypherVideo",
        str(out_mp4), f"--props={props_path}", "--codec=h264", "--concurrency=12",
    ]
    proc = subprocess.Popen(
        cmd, cwd=str(REMOTION_DIR),
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
    )
    assert proc.stdout is not None
    for line in proc.stdout:
        m = re.search(r"Rendered\s+(\d+)/(\d+)", line)
        if m:
            cur, tot = int(m.group(1)), max(1, int(m.group(2)))
            pct = min(96, int(round((cur / tot) * 26)) + 70)
            update_progress(pct, f"正在渲染雙人原片導覽 {cur} / {tot} ({pct}%)")
        elif "Encoded" in line:
            update_progress(98, "正在封裝 H.264 MP4...")
    rc = proc.wait()
    if rc != 0 or not out_mp4.exists():
        raise RuntimeError(f"Remotion render exited with code {rc}")

    # 9. Register workspace project
    proj = Project.create(
        topic=props["title"],
        overrides={"project_mode": "remotion", "voice_profile": host_a.get("voice_profile") or "voai_明達", "language": "Traditional Chinese"},
    )
    proj.data.title = props["title"]
    final_dir = PROJECTS_DIR / proj.id / "final"
    final_dir.mkdir(parents=True, exist_ok=True)
    proj_final = final_dir / f"{proj.id}.mp4"
    shutil.copy2(out_mp4, proj_final)
    proj.data.outputs["final"] = f"final/{proj.id}.mp4"
    proj.data.state = "completed"
    proj.save()

    return {
        "project_id": proj.id,
        "mp4_url": f"/remotion-out/{out_mp4.name}",
        "project_video_url": f"/api/projects/{proj.id}/video",
    }


def render_dual_host_thumbnail_and_metadata(req_dict: dict[str, Any]) -> dict[str, Any]:
    """Render K21CypherThumbnail and compute ready-to-paste YouTube title, description, and source credits."""
    out_dir = REMOTION_DIR / "out"
    out_dir.mkdir(parents=True, exist_ok=True)
    slug = f"thumb_{int(time.time())}_{uuid.uuid4().hex[:6]}"
    png_path = out_dir / f"{slug}.png"
    jpg_path = out_dir / f"{slug}.jpg"
    npx_bin = "npx.cmd" if shutil.which("npx.cmd") else "npx"
    _run_cmd([npx_bin, "remotion", "still", "src/index.ts", "K21CypherThumbnail", str(png_path)])
    _run_cmd([FFMPEG, "-y", "-i", str(png_path), "-q:v", "2", str(jpg_path)])

    host_a_name = (req_dict.get("host_a") or {}).get("name") or "嘻哈小曹"
    host_b_name = (req_dict.get("host_b") or {}).get("name") or "Kelly"
    title = req_dict.get("title") or f"一次認懂顏社 12 位饒舌歌手！《K21 Cypher：饒舌歌》一鏡到底全解析｜{host_a_name} × {host_b_name}"
    source_url = req_dict.get("source_url") or "https://www.youtube.com/watch?v=jFrJtmakn-M"

    chapters = []
    if K21_PROPS_PATH.exists():
        props = json.loads(K21_PROPS_PATH.read_text(encoding="utf-8"))
        for seg in props.get("segments", []):
            if seg["kind"] in ("intro_chat", "mv_clip"):
                sec = int(round(seg["startFrame"] / FPS))
                mm, ss = sec // 60, sec % 60
                lbl = "開場｜雙人介紹什麼是 Cypher" if seg["kind"] == "intro_chat" else (seg.get("clipLabel") or seg["id"])
                chapters.append(f"{mm:02d}:{ss:02d} {lbl}")

    description = (
        f"由「{host_a_name}」與「{host_b_name}」帶你邊看原片邊點名每一位登場歌手！\n\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"🎬 原片出處 / Source Video\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"▶ 原片連結：{source_url}\n\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"⏱ 影片章節 / Chapters\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        + "\n".join(chapters)
    )
    return {
        "status": "ok",
        "thumbnail_png_url": f"/remotion-out/{png_path.name}",
        "thumbnail_jpg_url": f"/remotion-out/{jpg_path.name}",
        "youtube_title": title,
        "youtube_description": description,
    }
