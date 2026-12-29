"""Reusable Modern Google Maps Battlefield Travel & Transit Guide Epilogue builder.

Generates a 35-55s 1920x1080 30fps animated epilogue for ANY historical battle,
siege, or military campaign worldwide, using strict 1:1 Web Mercator aspect-ratio
locking via ``core.map_tiles`` (zero hardcoded regional data, zero NumPy dependency).

CLI usage::

    .venv/Scripts/python.exe -m core.travel_epilogue \
        --spec projects/<id>/travel_epilogue.json \
        --project-dir projects/<id> \
        --step all
"""

from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import urllib.request
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from core.ffmpeg import ffmpeg_bin, ffprobe_bin
from core.map_tiles import compute_aspect_locked_tile_grid, project_latlon_to_panel

ROOT = Path(__file__).resolve().parent.parent

CANVAS_W = 1920
CANVAS_H = 1080
PANEL_BOX: tuple[int, int, int, int] = (64, 128, 1192, 922)  # 1128 x 794 (ar ≈ 1.4207)
CARD_BOX: tuple[int, int, int, int] = (1222, 128, 1856, 922)

DEFAULT_VOICE_PROFILE = "voai_明達"
DEFAULT_BGM_REL = "data/music/chill/Chord Progression Variation.wav"
DEFAULT_BGM_VOLUME = 0.14
DEFAULT_BGM_LOWPASS_HZ = 2200
DEFAULT_TARGET_LUFS = -14
DEFAULT_FPS = 30
DEFAULT_TILE_SIZE = 512
DEFAULT_PAD_FRAC = 0.08
DEFAULT_MAP_LANG = "zh-TW"
DEFAULT_ERA_LABEL = "歷史戰役定位"
DEFAULT_CHAPTER_TITLE = "古戰場現代巡禮與交通指南"
GOOGLE_ROAD_TILE_URL = "https://mt1.google.com/vt/lyrs=m&hl={lang}&scale=2&x={x}&y={y}&z={z}"
_UA = {"User-Agent": "Mozilla/5.0"}

_MIN_SPAN_DEG = 0.02

_BATTLE_CJK_PATTERNS = (
    "之戰",
    "之战",
    "戰役",
    "战役",
    "會戰",
    "会战",
    "合戰",
    "合战",
    "圍城",
    "围城",
    "攻防戰",
    "攻防战",
    "登陸戰",
    "登陆战",
    "海戰",
    "海战",
    "空戰",
    "空战",
    "古戰場",
    "古战场",
    "突襲戰",
    "突袭战",
    "防衛戰",
    "防卫战",
    "反擊戰",
    "反击战",
    "奇襲",
    "奇袭",
)

_BATTLE_EN_RE = re.compile(
    r"(?i)(?:"
    r"\bbattle of\b|"
    r"\bsiege of\b|"
    r"\bbattlefield\b|"
    r"\bmilitary campaign\b|"
    r"\bnaval battle\b|"
    r"\btactical battle\b|"
    r"\bwaterloo\b|"
    r"\bgettysburg\b|"
    r"\bthermopylae\b|"
    r"\bnormandy\b|"
    r"\bstalingrad\b|"
    r"\bsekigahara\b"
    r")"
)

_TRAVEL_METADATA_MARKERS = (
    "古戰場現代巡禮",
    "古戰場巡禮",
    "旅遊資訊",
    "交通指南",
)


def is_historical_battle_topic(
    topic: str = "",
    *,
    title: str = "",
    style_id: str = "",
    spec: dict[str, Any] | None = None,
) -> bool:
    """Return True when the project represents a historical battle/siege/campaign."""
    effective_style = str(
        style_id or (spec.get("style_id") if isinstance(spec, dict) else "") or ""
    ).strip().lower()
    if effective_style == "battle-map-tactics":
        return True

    combined = f"{topic or ''} {title or ''}".strip()
    if not combined:
        return False
    if any(tok in combined for tok in _BATTLE_CJK_PATTERNS):
        return True
    if _BATTLE_EN_RE.search(combined):
        return True
    return False


def _panel_aspect_ratio() -> float:
    return (PANEL_BOX[2] - PANEL_BOX[0]) / (PANEL_BOX[3] - PANEL_BOX[1])


def select_auto_zoom(
    min_lat: float,
    max_lat: float,
    min_lon: float,
    max_lon: float,
    target_aspect_ratio: float,
    *,
    tile_size: int = DEFAULT_TILE_SIZE,
    pad_frac: float = DEFAULT_PAD_FRAC,
    max_cols: int = 6,
    max_rows: int = 6,
    min_zoom: int = 5,
    max_zoom: int = 15,
) -> int:
    """Pick the highest zoom level whose aspect-locked tile grid fits ``max_cols x max_rows``."""
    for z in range(int(max_zoom), int(min_zoom) - 1, -1):
        grid = compute_aspect_locked_tile_grid(
            min_lat=min_lat,
            max_lat=max_lat,
            min_lon=min_lon,
            max_lon=max_lon,
            zoom=z,
            target_aspect_ratio=target_aspect_ratio,
            tile_size=tile_size,
            pad_frac=pad_frac,
        )
        if grid["cols"] <= max_cols and grid["rows"] <= max_rows:
            return z
    return int(min_zoom)


def _is_ascii_text(text: str) -> bool:
    return all(ord(ch) < 128 for ch in text)


def _make_short_label(idx: int, title: str) -> str:
    clean = str(title or "").strip()
    if not clean:
        return str(idx)
    if _is_ascii_text(clean):
        return f"{idx} {clean[:6].strip()}"
    return f"{idx} {clean[:2]}"


def _load_project_audio_defaults(project_dir: Path | None) -> tuple[str, str, float, int, int]:
    voice_profile = DEFAULT_VOICE_PROFILE
    bgm_path = DEFAULT_BGM_REL
    bgm_volume = DEFAULT_BGM_VOLUME
    bgm_lowpass_hz = DEFAULT_BGM_LOWPASS_HZ
    target_lufs = DEFAULT_TARGET_LUFS

    if project_dir is None:
        return voice_profile, bgm_path, bgm_volume, bgm_lowpass_hz, target_lufs

    pj = Path(project_dir) / "project.json"
    if not pj.is_file():
        return voice_profile, bgm_path, bgm_volume, bgm_lowpass_hz, target_lufs

    try:
        data = json.loads(pj.read_text(encoding="utf-8"))
    except Exception:
        return voice_profile, bgm_path, bgm_volume, bgm_lowpass_hz, target_lufs

    settings = data.get("settings") if isinstance(data, dict) else {}
    if not isinstance(settings, dict):
        return voice_profile, bgm_path, bgm_volume, bgm_lowpass_hz, target_lufs

    voice_cfg = settings.get("voice") or {}
    vp = str(settings.get("voice_profile") or voice_cfg.get("profile") or "").strip()
    if vp:
        voice_profile = vp
    if voice_cfg.get("target_lufs") is not None:
        try:
            target_lufs = int(voice_cfg["target_lufs"])
        except (TypeError, ValueError):
            pass

    music_cfg = settings.get("music") or {}
    track = str(music_cfg.get("track") or "").strip()
    music_dir = str(music_cfg.get("directory") or "data/music").strip()
    if track:
        tp = Path(track)
        if tp.is_absolute() or track.replace("\\", "/").startswith("data/"):
            bgm_path = track
        else:
            bgm_path = str(Path(music_dir) / track).replace("\\", "/")
    if music_cfg.get("volume") is not None:
        try:
            bgm_volume = float(music_cfg["volume"])
        except (TypeError, ValueError):
            pass
    if music_cfg.get("lowpass_hz") is not None:
        try:
            bgm_lowpass_hz = int(music_cfg["lowpass_hz"])
        except (TypeError, ValueError):
            pass

    return voice_profile, bgm_path, bgm_volume, bgm_lowpass_hz, target_lufs


def _ensure_min_span(lo: float, hi: float, min_span: float = _MIN_SPAN_DEG) -> tuple[float, float]:
    if hi - lo < min_span:
        mid = (lo + hi) / 2.0
        half = min_span / 2.0
        return mid - half, mid + half
    return lo, hi


def normalize_travel_epilogue_spec(
    raw: dict[str, Any],
    *,
    project_dir: Path | None = None,
) -> dict[str, Any]:
    """Validate and normalize a generic battlefield travel epilogue JSON specification."""
    if not isinstance(raw, dict):
        raise ValueError("travel epilogue spec must be a JSON object")

    raw_stops = raw.get("stops")
    if not isinstance(raw_stops, list) or not raw_stops:
        raise ValueError("travel epilogue spec must contain a non-empty 'stops' list")

    title = str(raw.get("title") or "古戰場現代巡禮與交通指南").strip()
    region_label = str(raw.get("region_label") or "Google Maps 實景對照 · 1:1 等比例").strip()
    era_label = str(raw.get("era_label") or DEFAULT_ERA_LABEL).strip()
    chapter_title = str(raw.get("chapter_title") or DEFAULT_CHAPTER_TITLE).strip()
    fps = int(raw.get("fps") or DEFAULT_FPS)

    # Hub (optional)
    raw_hub = raw.get("hub")
    hub: dict[str, Any] | None = None
    if isinstance(raw_hub, dict) and raw_hub.get("lat") is not None and raw_hub.get("lon") is not None:
        hub_name = str(raw_hub.get("name") or "交通樞紐").strip()
        hub = {
            "name": hub_name,
            "lat": float(raw_hub["lat"]),
            "lon": float(raw_hub["lon"]),
            "from_hub_label": str(raw_hub.get("from_hub_label") or f"從{hub_name}出發").strip(),
        }

    # First pass: classify overview vs geo stops to count N
    classified: list[tuple[bool, dict[str, Any]]] = []
    for entry in raw_stops:
        if not isinstance(entry, dict):
            raise ValueError("Each stop in 'stops' must be an object")
        sid = str(entry.get("id") or "").strip()
        lat = entry.get("lat")
        lon = entry.get("lon")
        is_overview = lat is None or lon is None or sid == "overview"
        classified.append((is_overview, entry))

    geo_count = sum(1 for is_ov, _ in classified if not is_ov)
    stops: list[dict[str, Any]] = []
    geo_idx = 0
    for seq, (is_overview, entry) in enumerate(classified):
        stop_title = str(entry.get("title") or "").strip()
        if is_overview:
            idx = 0
            sid = str(entry.get("id") or "overview").strip()
            badge = str(entry.get("badge") or "現代巡禮").strip()
            short_label = str(entry.get("short_label") or "總覽").strip()
            lat_f: float | None = None
            lon_f: float | None = None
        else:
            geo_idx += 1
            idx = geo_idx
            sid = str(entry.get("id") or f"stop_{idx:02d}").strip()
            badge = str(entry.get("badge") or f"{idx} / {geo_count}").strip()
            short_label = str(entry.get("short_label") or _make_short_label(idx, stop_title)).strip()
            lat_f = float(entry["lat"])
            lon_f = float(entry["lon"])

        from_hub = str(
            entry.get("from_hub")
            if entry.get("from_hub") is not None
            else (entry.get("from_nagoya") or "")
        ).strip()

        stops.append({
            "id": sid or f"stop_{seq:02d}",
            "index": idx,
            "badge": badge,
            "short_label": short_label,
            "title": stop_title,
            "subtitle": str(entry.get("subtitle") or "").strip(),
            "battle_role": str(entry.get("battle_role") or "").strip(),
            "station": str(entry.get("station") or "").strip(),
            "from_hub": from_hub,
            "highlight": str(entry.get("highlight") or "").strip(),
            "narration": str(entry.get("narration") or "").strip(),
            "lat": lat_f,
            "lon": lon_f,
        })

    # Map settings
    raw_map = raw.get("map") if isinstance(raw.get("map"), dict) else {}
    provider = str(raw_map.get("provider") or "google_road").strip()
    tile_size = int(raw_map.get("tile_size") or DEFAULT_TILE_SIZE)
    pad_frac = float(raw_map.get("pad_frac") if raw_map.get("pad_frac") is not None else DEFAULT_PAD_FRAC)
    lang = str(raw_map.get("lang") or DEFAULT_MAP_LANG).strip()

    raw_bounds = raw_map.get("bounds")
    if isinstance(raw_bounds, dict) and all(
        raw_bounds.get(k) is not None for k in ("min_lat", "max_lat", "min_lon", "max_lon")
    ):
        min_lat = float(raw_bounds["min_lat"])
        max_lat = float(raw_bounds["max_lat"])
        min_lon = float(raw_bounds["min_lon"])
        max_lon = float(raw_bounds["max_lon"])
    else:
        lats = [st["lat"] for st in stops if st["lat"] is not None]
        lons = [st["lon"] for st in stops if st["lon"] is not None]
        if hub is not None:
            lats.append(hub["lat"])
            lons.append(hub["lon"])
        if not lats or not lons:
            raise ValueError("travel epilogue spec requires at least one stop with lat/lon or explicit map.bounds")
        min_lat, max_lat = min(lats), max(lats)
        min_lon, max_lon = min(lons), max(lons)

    min_lat, max_lat = _ensure_min_span(min_lat, max_lat)
    min_lon, max_lon = _ensure_min_span(min_lon, max_lon)

    target_ar = _panel_aspect_ratio()
    raw_zoom = raw_map.get("zoom")
    if raw_zoom is None or str(raw_zoom).strip().lower() == "auto":
        zoom = select_auto_zoom(
            min_lat=min_lat,
            max_lat=max_lat,
            min_lon=min_lon,
            max_lon=max_lon,
            target_aspect_ratio=target_ar,
            tile_size=tile_size,
            pad_frac=pad_frac,
        )
    else:
        zoom = int(raw_zoom)

    # Audio settings (auto-inherit from project.json when available)
    d_vp, d_bgm, d_vol, d_lp, d_lufs = _load_project_audio_defaults(project_dir)
    raw_audio = raw.get("audio") if isinstance(raw.get("audio"), dict) else {}
    audio = {
        "voice_profile": str(raw_audio.get("voice_profile") or d_vp).strip(),
        "bgm_path": str(raw_audio.get("bgm_path") if raw_audio.get("bgm_path") is not None else d_bgm).strip(),
        "bgm_volume": float(raw_audio.get("bgm_volume") if raw_audio.get("bgm_volume") is not None else d_vol),
        "bgm_lowpass_hz": int(raw_audio.get("bgm_lowpass_hz") if raw_audio.get("bgm_lowpass_hz") is not None else d_lp),
        "target_lufs": int(raw_audio.get("target_lufs") if raw_audio.get("target_lufs") is not None else d_lufs),
    }

    return {
        "title": title,
        "region_label": region_label,
        "era_label": era_label,
        "chapter_title": chapter_title,
        "fps": fps,
        "hub": hub,
        "map": {
            "provider": provider,
            "zoom": zoom,
            "tile_size": tile_size,
            "pad_frac": pad_frac,
            "lang": lang,
            "bounds": {
                "min_lat": min_lat,
                "max_lat": max_lat,
                "min_lon": min_lon,
                "max_lon": max_lon,
            },
        },
        "audio": audio,
        "stops": stops,
    }


def _download_cached_tile(url: str, cache_path: Path) -> Path:
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    if cache_path.is_file() and cache_path.stat().st_size > 200:
        return cache_path
    req = urllib.request.Request(url, headers=_UA)
    with urllib.request.urlopen(req, timeout=20) as resp:
        cache_path.write_bytes(resp.read())
    return cache_path


def fetch_modern_map_mosaic(
    spec: dict[str, Any],
    out_dir: Path,
    *,
    cache_dir: Path | None = None,
) -> tuple[Path, Path]:
    """Fetch aspect-locked Google Maps road/transit tiles and stitch a mosaic PNG + metadata JSON."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    t_cache = Path(cache_dir) if cache_dir is not None else (ROOT / "cache" / "map_tiles")

    map_cfg = spec["map"]
    b = map_cfg["bounds"]
    zoom = int(map_cfg["zoom"])
    tile_size = int(map_cfg["tile_size"])
    pad_frac = float(map_cfg["pad_frac"])
    lang = str(map_cfg.get("lang") or DEFAULT_MAP_LANG)
    provider = str(map_cfg.get("provider") or "google_road")

    grid = compute_aspect_locked_tile_grid(
        min_lat=b["min_lat"],
        max_lat=b["max_lat"],
        min_lon=b["min_lon"],
        max_lon=b["max_lon"],
        zoom=zoom,
        target_aspect_ratio=_panel_aspect_ratio(),
        tile_size=tile_size,
        pad_frac=pad_frac,
    )

    mosaic = Image.new("RGB", (grid["mosaic_w"], grid["mosaic_h"]), (235, 232, 224))
    for ty in range(grid["ty_min"], grid["ty_max"] + 1):
        for tx in range(grid["tx_min"], grid["tx_max"] + 1):
            url = GOOGLE_ROAD_TILE_URL.format(lang=lang, x=tx, y=ty, z=zoom)
            cpath = t_cache / f"road_{lang}" / str(zoom) / f"{tx}_{ty}.png"
            _download_cached_tile(url, cpath)
            tile_img = Image.open(cpath).convert("RGB")
            if tile_img.size != (tile_size, tile_size):
                tile_img = tile_img.resize((tile_size, tile_size), Image.Resampling.LANCZOS)
            ox = (tx - grid["tx_min"]) * tile_size
            oy = (ty - grid["ty_min"]) * tile_size
            mosaic.paste(tile_img, (ox, oy))

    img_path = out_dir / "modern_travel_map.png"
    meta_path = out_dir / "modern_travel_map.json"
    mosaic.save(img_path)

    meta = {
        "provider": provider,
        "lang": lang,
        "zoom": zoom,
        "tileSize": tile_size,
        "minTileX": grid["tx_min"],
        "minTileY": grid["ty_min"],
        "maxTileX": grid["tx_max"],
        "maxTileY": grid["ty_max"],
        "width": grid["mosaic_w"],
        "height": grid["mosaic_h"],
        "bounds": b,
        "crop_box": list(grid["crop_box"]),
        "crop_aspect_ratio": grid["crop_aspect_ratio"],
    }
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return img_path, meta_path


def _ffprobe_duration(path: Path) -> float:
    return float(
        subprocess.check_output(
            [
                ffprobe_bin(),
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(path),
            ],
            text=True,
        ).strip()
    )


def _resolve_bgm_path(bgm_raw: str) -> Path | None:
    if not bgm_raw:
        return None
    p = Path(bgm_raw)
    if p.is_file():
        return p
    if not p.is_absolute():
        cand = ROOT / bgm_raw
        if cand.is_file():
            return cand
    return None


def run_tts(spec: dict[str, Any], project_dir: Path) -> Path:
    """Synthesize narration for every stop, concatenate, mix with BGM, and loudnorm to target LUFS."""
    import yaml
    from generators.voice_generator import load_profile, synthesize

    project_dir = Path(project_dir)
    audio_dir = project_dir / "audio"
    beats_dir = audio_dir / "travel_beats"
    beats_dir.mkdir(parents=True, exist_ok=True)

    settings_path = ROOT / "config" / "settings.yaml"
    settings = yaml.safe_load(settings_path.read_text(encoding="utf-8")) if settings_path.is_file() else {}
    audio_cfg = spec["audio"]
    profile = load_profile(audio_cfg["voice_profile"])
    ff = ffmpeg_bin()

    lead_s, gap_s, tail_s = 0.25, 0.30, 0.90
    sil_lead = beats_dir / "_lead.wav"
    sil_gap = beats_dir / "_gap.wav"
    sil_tail = beats_dir / "_tail.wav"
    for sp, sd in [(sil_lead, lead_s), (sil_gap, gap_s), (sil_tail, tail_s)]:
        subprocess.run(
            [
                ff,
                "-y",
                "-f",
                "lavfi",
                "-i",
                "anullsrc=r=48000:cl=mono",
                "-t",
                f"{sd:.3f}",
                "-c:a",
                "pcm_s16le",
                str(sp),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    stops = spec["stops"]
    timings: list[dict[str, Any]] = []
    concat_lines = [f"file '{sil_lead.as_posix()}'"]
    cur_t = lead_s

    for idx, stop in enumerate(stops):
        wav = beats_dir / f"{stop['id']}.wav"
        if not (wav.is_file() and wav.stat().st_size > 2000):
            narration = stop["narration"] or stop["title"]
            synthesize(narration, profile, wav, settings)
        norm_wav = beats_dir / f"{stop['id']}_48k.wav"
        subprocess.run(
            [
                ff,
                "-y",
                "-i",
                str(wav),
                "-ar",
                "48000",
                "-ac",
                "1",
                "-c:a",
                "pcm_s16le",
                str(norm_wav),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        dur = _ffprobe_duration(norm_wav)
        t_start = round(cur_t, 3)
        pad_after = gap_s if idx < len(stops) - 1 else tail_s
        t_end = round(cur_t + dur + pad_after, 3)
        timings.append(
            {
                **stop,
                "voice_start": t_start,
                "voice_end": round(cur_t + dur, 3),
                "slide_start": 0.0 if idx == 0 else t_start,
                "slide_end": t_end,
                "duration": round(t_end - (0.0 if idx == 0 else t_start), 3),
            }
        )
        concat_lines.append(f"file '{norm_wav.as_posix()}'")
        cur_t += dur
        concat_lines.append(f"file '{(sil_gap if idx < len(stops) - 1 else sil_tail).as_posix()}'")
        cur_t += pad_after

    concat_txt = beats_dir / "_concat.txt"
    concat_txt.write_text("\n".join(concat_lines) + "\n", encoding="utf-8")
    voice_wav = audio_dir / "travel_voice.wav"
    subprocess.run(
        [
            ff,
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_txt),
            "-ar",
            "48000",
            "-ac",
            "1",
            "-c:a",
            "pcm_s16le",
            str(voice_wav),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    total_dur = _ffprobe_duration(voice_wav)
    timings[-1]["slide_end"] = round(total_dur, 3)

    mix_wav = audio_dir / "travel_mix.wav"
    bgm_file = _resolve_bgm_path(str(audio_cfg.get("bgm_path") or ""))
    lufs = int(audio_cfg.get("target_lufs") or DEFAULT_TARGET_LUFS)
    if bgm_file is not None:
        lp = int(audio_cfg.get("bgm_lowpass_hz") or DEFAULT_BGM_LOWPASS_HZ)
        vol = float(audio_cfg.get("bgm_volume") if audio_cfg.get("bgm_volume") is not None else DEFAULT_BGM_VOLUME)
        af = (
            f"[1:a]aloop=loop=-1:size=2e+09,atrim=0:{total_dur:.3f},lowpass=f={lp},"
            f"volume={vol:.3f},afade=t=in:st=0:d=1.0,afade=t=out:st={max(0.0, total_dur - 1.8):.3f}:d=1.8[bgm];"
            f"[0:a]pan=stereo|c0=c0|c1=c0[vo];"
            f"[vo][bgm]amix=inputs=2:duration=first:normalize=0,"
            f"loudnorm=I={lufs}:TP=-1.5:LRA=11[out]"
        )
        subprocess.run(
            [
                ff,
                "-y",
                "-i",
                str(voice_wav),
                "-i",
                str(bgm_file),
                "-filter_complex",
                af,
                "-map",
                "[out]",
                "-ar",
                "48000",
                "-ac",
                "2",
                "-c:a",
                "pcm_s16le",
                str(mix_wav),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    else:
        af = f"[0:a]pan=stereo|c0=c0|c1=c0,loudnorm=I={lufs}:TP=-1.5:LRA=11[out]"
        subprocess.run(
            [
                ff,
                "-y",
                "-i",
                str(voice_wav),
                "-filter_complex",
                af,
                "-map",
                "[out]",
                "-ar",
                "48000",
                "-ac",
                "2",
                "-c:a",
                "pcm_s16le",
                str(mix_wav),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    tl_path = beats_dir / "travel_timeline.json"
    tl_path.write_text(
        json.dumps({"duration": round(total_dur, 3), "stops": timings}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return mix_wav


def _load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        r"C:\Windows\Fonts\msjhbd.ttc" if bold else r"C:\Windows\Fonts\msjh.ttc",
        r"C:\Windows\Fonts\mingliub.ttc",
        "arial.ttf",
    ]
    for fp in candidates:
        if Path(fp).exists():
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                pass
    return ImageFont.load_default()


def load_epilogue_fonts() -> dict[str, Any]:
    """Load the standard typography set for the travel guide epilogue canvas."""
    return {
        "title": _load_font(38, True),
        "sub": _load_font(22, False),
        "card_title": _load_font(48, True),
        "card_sub": _load_font(25, False),
        "label": _load_font(23, True),
        "body": _load_font(25, True),
        "badge": _load_font(23, True),
        "pin": _load_font(21, True),
        "cap": _load_font(34, True),
    }


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: Any, max_w: int) -> list[str]:
    lines: list[str] = []
    cur = ""
    for ch in str(text or ""):
        if ch == "\n":
            lines.append(cur)
            cur = ""
            continue
        if draw.textlength(cur + ch, font=font) > max_w and cur:
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    return lines or [""]


def build_base_canvas(
    map_panel_img: Image.Image,
    spec: dict[str, Any],
    hub_px: tuple[float, float] | None,
    fonts: dict[str, Any],
) -> Image.Image:
    """Build the static 1920x1080 base canvas with frame, header, map panel, hub badge, and legend."""
    pw = PANEL_BOX[2] - PANEL_BOX[0]
    ph = PANEL_BOX[3] - PANEL_BOX[1]
    if map_panel_img.size != (pw, ph):
        map_panel_img = map_panel_img.resize((pw, ph), Image.Resampling.LANCZOS)

    base = Image.new("RGB", (CANVAS_W, CANVAS_H), (22, 19, 16))
    bd = ImageDraw.Draw(base)

    # Outer gold frame
    bd.rectangle((22, 22, CANVAS_W - 22, CANVAS_H - 22), outline=(232, 192, 102), width=2)

    # Top header banner + right region badge
    bd.rounded_rectangle((64, 40, 1260, 114), radius=14, fill=(38, 30, 22), outline=(232, 192, 102), width=2)
    bd.text((90, 56), str(spec.get("title") or ""), fill=(248, 220, 148), font=fonts["title"])
    bd.rounded_rectangle((1288, 48, CANVAS_W - 64, 106), radius=12, fill=(28, 34, 42), outline=(140, 168, 196), width=2)
    bd.text((1318, 63), str(spec.get("region_label") or ""), fill=(214, 232, 248), font=fonts["sub"])

    # Map panel + gold border
    base.paste(map_panel_img, (PANEL_BOX[0], PANEL_BOX[1]))
    bd.rectangle(
        (PANEL_BOX[0] - 2, PANEL_BOX[1] - 2, PANEL_BOX[2] + 2, PANEL_BOX[3] + 2),
        outline=(232, 192, 102),
        width=3,
    )

    # Optional transit hub badge
    hub = spec.get("hub")
    if hub is not None and hub_px is not None:
        hx, hy = hub_px
        hub_name = str(hub.get("name") or "HUB")
        hw = max(62, int(bd.textlength(hub_name, font=fonts["pin"]) / 2) + 18)
        bd.rounded_rectangle(
            (hx - hw, hy - 18, hx + hw, hy + 18),
            radius=8,
            fill=(28, 52, 92),
            outline=(246, 206, 118),
            width=2,
        )
        bd.text((hx, hy), hub_name, fill=(255, 250, 235), font=fonts["pin"], anchor="mm")

    # Legend pill at bottom-left of map
    bd.rounded_rectangle(
        (PANEL_BOX[0] + 16, PANEL_BOX[3] - 58, PANEL_BOX[0] + 572, PANEL_BOX[3] - 14),
        radius=10,
        fill=(20, 18, 16),
        outline=(224, 186, 106),
        width=2,
    )
    bd.ellipse((PANEL_BOX[0] + 32, PANEL_BOX[3] - 46, PANEL_BOX[0] + 52, PANEL_BOX[3] - 26), fill=(36, 102, 196), outline=(255, 255, 255), width=2)
    bd.text((PANEL_BOX[0] + 62, PANEL_BOX[3] - 36), "古戰場位置", fill=(242, 236, 220), font=fonts["pin"], anchor="lm")
    bd.ellipse((PANEL_BOX[0] + 190, PANEL_BOX[3] - 46, PANEL_BOX[0] + 210, PANEL_BOX[3] - 26), fill=(212, 46, 36), outline=(255, 224, 128), width=2)
    bd.text((PANEL_BOX[0] + 220, PANEL_BOX[3] - 36), "焦點站點", fill=(242, 236, 220), font=fonts["pin"], anchor="lm")
    bd.line((PANEL_BOX[0] + 332, PANEL_BOX[3] - 36, PANEL_BOX[0] + 382, PANEL_BOX[3] - 36), fill=(244, 202, 94), width=5)
    bd.text((PANEL_BOX[0] + 394, PANEL_BOX[3] - 36), "鐵道／巴士動線", fill=(242, 236, 220), font=fonts["pin"], anchor="lm")

    return base


def _draw_dashed_segment(
    d: ImageDraw.ImageDraw,
    p0: tuple[float, float],
    p1: tuple[float, float],
    progress: float,
    *,
    color: tuple[int, int, int, int] = (252, 212, 92, 235),
    width: int = 6,
    steps: int = 28,
) -> None:
    x_start, y_start = p0
    x_end, y_end = p1
    prog = max(0.0, min(1.0, progress))
    for k in range(steps):
        u0 = k / steps
        if u0 > prog:
            break
        u1 = min((k + 0.55) / steps, prog)
        d.line(
            (
                x_start + (x_end - x_start) * u0,
                y_start + (y_end - y_start) * u0,
                x_start + (x_end - x_start) * u1,
                y_start + (y_end - y_start) * u1,
            ),
            fill=color,
            width=width,
        )


def render_travel_epilogue_frame(
    base: Image.Image,
    spec: dict[str, Any],
    stops: list[dict[str, Any]],
    cur: dict[str, Any],
    t: float,
    hub_px: tuple[float, float] | None,
    pin_pts: dict[str, tuple[float, float]],
    fonts: dict[str, Any],
) -> Image.Image:
    """Render a single 1920x1080 RGB frame at timestamp ``t``."""
    slide_start = float(cur.get("slide_start", 0.0))
    local_t = max(0.0, t - slide_start)

    frame = base.copy()
    d = ImageDraw.Draw(frame, "RGBA")

    geo_stops = [st for st in stops if st.get("index", 0) > 0 and st["id"] in pin_pts]

    # Route animation: hub -> active stop when hub exists, else consecutive trail up to active stop
    if hub_px is not None and cur["id"] in pin_pts:
        _draw_dashed_segment(d, hub_px, pin_pts[cur["id"]], local_t / 1.1)
    elif hub_px is None and len(geo_stops) >= 2:
        active_idx = int(cur.get("index", 0))
        trail_target = active_idx if active_idx > 0 else len(geo_stops)
        for i in range(len(geo_stops) - 1):
            st_a, st_b = geo_stops[i], geo_stops[i + 1]
            if st_b["index"] < trail_target:
                _draw_dashed_segment(d, pin_pts[st_a["id"]], pin_pts[st_b["id"]], 1.0, width=5)
            elif st_b["index"] == trail_target:
                _draw_dashed_segment(d, pin_pts[st_a["id"]], pin_pts[st_b["id"]], local_t / 1.1, width=6)

    # Numbered pins
    for st in geo_stops:
        px, py = pin_pts[st["id"]]
        is_act = st["id"] == cur["id"]
        if is_act:
            pulse = math.sin(t * 5.2) * 0.5 + 0.5
            pr = 26 + pulse * 22
            d.ellipse(
                (px - pr, py - pr, px + pr, py + pr),
                outline=(228, 52, 38, int(220 * (1 - pulse * 0.65))),
                width=4,
            )
            r = 21
            d.ellipse((px - r, py - r, px + r, py + r), fill=(214, 42, 34, 255), outline=(255, 228, 128, 255), width=4)
            d.text((px, py), str(st["index"]), fill=(255, 255, 255), font=fonts["badge"], anchor="mm")
            lbl = f"{st['index']}. {st['title']}"
            lw = int(d.textlength(lbl, font=fonts["pin"])) + 26
            lx = px + 30 if px + 30 + lw < PANEL_BOX[2] - 10 else px - 30 - lw
            d.rounded_rectangle(
                (lx, py - 18, lx + lw, py + 18),
                radius=8,
                fill=(196, 36, 30, 240),
                outline=(255, 228, 130, 255),
                width=2,
            )
            d.text((lx + lw / 2, py), lbl, fill=(255, 248, 230), font=fonts["pin"], anchor="mm")
        else:
            r = 16
            d.ellipse((px - r, py - r, px + r, py + r), fill=(36, 102, 196, 240), outline=(255, 255, 255, 240), width=2)
            d.text((px, py), str(st["index"]), fill=(255, 255, 255), font=fonts["pin"], anchor="mm")

    # Right Info Card
    x0, y0, x1, y1 = CARD_BOX
    d.rounded_rectangle((x0, y0, x1, y1), radius=20, fill=(28, 24, 20, 252), outline=(232, 192, 102, 230), width=3)
    d.rounded_rectangle((x0 + 30, y0 + 28, x0 + 162, y0 + 70), radius=10, fill=(196, 44, 34, 255))
    d.text((x0 + 96, y0 + 49), str(cur.get("badge") or ""), fill=(255, 248, 230), font=fonts["badge"], anchor="mm")
    if cur.get("lat") is not None and cur.get("lon") is not None:
        lat_v = float(cur["lat"])
        lon_v = float(cur["lon"])
        ns = "N" if lat_v >= 0 else "S"
        ew = "E" if lon_v >= 0 else "W"
        d.text(
            (x0 + 182, y0 + 49),
            f"{abs(lat_v):.4f}°{ns}, {abs(lon_v):.4f}°{ew}",
            fill=(186, 178, 160),
            font=fonts["sub"],
            anchor="lm",
        )

    d.text((x0 + 32, y0 + 88), str(cur.get("title") or ""), fill=(255, 244, 214), font=fonts["card_title"])
    d.text((x0 + 32, y0 + 152), str(cur.get("subtitle") or ""), fill=(214, 198, 164), font=fonts["card_sub"])

    cy = y0 + 198
    era_label = str(spec.get("era_label") or DEFAULT_ERA_LABEL)
    hub = spec.get("hub")
    from_hub_label = str(hub.get("from_hub_label")) if isinstance(hub, dict) and hub.get("from_hub_label") else "從主要樞紐出發"

    sections: list[tuple[str, str, tuple[int, int, int, int], tuple[int, int, int, int]]] = [
        (era_label, str(cur.get("battle_role") or ""), (68, 28, 28, 245), (218, 106, 98, 220)),
        ("最近車站與步行時間", str(cur.get("station") or ""), (22, 62, 48, 245), (86, 204, 158, 220)),
    ]
    from_hub_val = str(cur.get("from_hub") or "").strip()
    if from_hub_val:
        sections.append((from_hub_label, from_hub_val, (26, 46, 76, 245), (108, 162, 232, 220)))
    sections.append(("現場看點", str(cur.get("highlight") or ""), (48, 42, 34, 245), (218, 186, 108, 200)))

    for heading, val, bg_c, bd_c in sections:
        if not val:
            continue
        lines = _wrap_text(d, val, fonts["body"], (x1 - x0) - 92)
        bh = 46 + len(lines) * 34 + 18
        d.rounded_rectangle((x0 + 30, cy, x1 - 30, cy + bh), radius=14, fill=bg_c, outline=bd_c, width=2)
        d.text((x0 + 52, cy + 16), heading, fill=bd_c[:3], font=fonts["label"])
        for li, ln in enumerate(lines):
            d.text((x0 + 52, cy + 48 + li * 34), ln, fill=(252, 248, 236), font=fonts["body"])
        cy += bh + 14

    # Dynamic progress pills for all numbered stops (1..N)
    if geo_stops:
        pill_y = y1 - 62
        gap_px = 8
        count = len(geo_stops)
        pw_each = ((x1 - x0) - 60 - (count - 1) * gap_px) / count
        for pi, st in enumerate(geo_stops):
            px0 = x0 + 30 + pi * (pw_each + gap_px)
            active = cur.get("index") == st["index"]
            d.rounded_rectangle(
                (px0, pill_y, px0 + pw_each, pill_y + 38),
                radius=8,
                fill=(206, 46, 36, 255) if active else (46, 42, 36, 255),
                outline=(248, 212, 118, 255) if active else (112, 104, 92, 200),
                width=2,
            )
            d.text(
                (px0 + pw_each / 2, pill_y + 19),
                str(st.get("short_label") or st["index"]),
                fill=(255, 250, 235),
                font=fonts["pin"],
                anchor="mm",
            )

    # Bottom subtitle pill in dedicated clean strip (y=942..1038)
    voice_start = float(cur.get("voice_start", slide_start))
    voice_end = float(cur.get("voice_end", cur.get("slide_end", t)))
    sub_txt = str(cur.get("narration") or "").strip()
    if sub_txt and voice_start <= t <= voice_end + 0.15:
        max_w = CANVAS_W - 220
        sub_lines = _wrap_text(d, sub_txt, fonts["cap"], max_w)
        if len(sub_lines) > 1 and "，" in sub_txt:
            parts = sub_txt.split("，")
            mid = (len(parts) + 1) // 2
            cand = ["，".join(parts[:mid]), "，".join(parts[mid:])]
            if all(d.textlength(s, font=fonts["cap"]) <= max_w for s in cand):
                sub_lines = cand
        sub_lines = sub_lines[:2]
        max_lw = max(d.textlength(s, font=fonts["cap"]) for s in sub_lines)
        sw = int(max_lw) + 72
        sh = len(sub_lines) * 44 + 22
        sx0 = int(CANVAS_W / 2 - sw / 2)
        sy0 = 942 + int((96 - sh) / 2)
        d.rounded_rectangle(
            (sx0, sy0, sx0 + sw, sy0 + sh),
            radius=14,
            fill=(14, 12, 10, 242),
            outline=(232, 192, 102, 225),
            width=2,
        )
        for si, ln in enumerate(sub_lines):
            d.text((CANVAS_W / 2, sy0 + 11 + si * 44 + 22), ln, fill=(255, 248, 228), font=fonts["cap"], anchor="mm")

    return frame


def _crop_mosaic_to_panel(
    map_img: Image.Image,
    map_meta: dict[str, Any],
    spec: dict[str, Any],
) -> tuple[Image.Image, dict[str, Any]]:
    pw = PANEL_BOX[2] - PANEL_BOX[0]
    ph = PANEL_BOX[3] - PANEL_BOX[1]
    target_ar = pw / ph

    b = spec["map"]["bounds"]
    tile_size = int(map_meta["tileSize"])
    zoom = int(map_meta["zoom"])
    pad_frac = float(spec["map"].get("pad_frac", DEFAULT_PAD_FRAC))

    grid = compute_aspect_locked_tile_grid(
        min_lat=b["min_lat"],
        max_lat=b["max_lat"],
        min_lon=b["min_lon"],
        max_lon=b["max_lon"],
        zoom=zoom,
        target_aspect_ratio=target_ar,
        tile_size=tile_size,
        pad_frac=pad_frac,
    )

    ox = (grid["tx_min"] - int(map_meta["minTileX"])) * tile_size
    oy = (grid["ty_min"] - int(map_meta["minTileY"])) * tile_size
    cx0, cy0, cx1, cy1 = grid["crop_box"]
    crop_box = (
        int(round(ox + cx0)),
        int(round(oy + cy0)),
        int(round(ox + cx1)),
        int(round(oy + cy1)),
    )
    if not (0 <= crop_box[0] < crop_box[2] <= map_img.width and 0 <= crop_box[1] < crop_box[3] <= map_img.height):
        # Fall back to exact meta crop_box when available (e.g., reused mosaic with smaller pad)
        raw_cb = map_meta.get("crop_box")
        if raw_cb and len(raw_cb) == 4:
            crop_box = tuple(int(round(float(v))) for v in raw_cb)
        assert 0 <= crop_box[0] < crop_box[2] <= map_img.width and 0 <= crop_box[1] < crop_box[3] <= map_img.height, crop_box

    crop_ar = (crop_box[2] - crop_box[0]) / (crop_box[3] - crop_box[1])
    assert abs(crop_ar - target_ar) < 0.005, f"crop_ar={crop_ar:.6f} diverges from target_ar={target_ar:.6f}"

    panel_img = map_img.crop(crop_box).resize((pw, ph), Image.Resampling.LANCZOS)
    adj_grid = {
        **grid,
        "tx_min": int(map_meta["minTileX"]),
        "ty_min": int(map_meta["minTileY"]),
        "crop_box": crop_box,
    }
    return panel_img, adj_grid


def run_render(
    spec: dict[str, Any],
    project_dir: Path,
    *,
    map_image: Path | None = None,
    map_meta: Path | None = None,
) -> Path:
    """Render the animated 1920x1080 travel guide epilogue MP4 and a preview PNG."""
    project_dir = Path(project_dir)
    work_dir = project_dir / "work"
    work_dir.mkdir(parents=True, exist_ok=True)
    audio_dir = project_dir / "audio"
    tl_path = audio_dir / "travel_beats" / "travel_timeline.json"
    if not tl_path.is_file():
        raise FileNotFoundError(f"Missing travel timeline: {tl_path} (run --step tts first)")

    tl = json.loads(tl_path.read_text(encoding="utf-8"))
    stops = tl["stops"]
    total_dur = float(tl["duration"])
    fps = int(spec.get("fps") or DEFAULT_FPS)
    total_frames = max(1, int(round(total_dur * fps)))

    resolved_img = Path(map_image) if map_image else (project_dir / "assets" / "maps" / "modern_travel_map.png")
    resolved_meta = Path(map_meta) if map_meta else (project_dir / "assets" / "maps" / "modern_travel_map.json")
    map_img = Image.open(resolved_img).convert("RGB")
    meta_obj = json.loads(resolved_meta.read_text(encoding="utf-8"))

    map_panel_img, adj_grid = _crop_mosaic_to_panel(map_img, meta_obj, spec)
    hub = spec.get("hub")
    hub_px = project_latlon_to_panel(hub["lat"], hub["lon"], adj_grid, PANEL_BOX) if hub else None
    pin_pts = {
        st["id"]: project_latlon_to_panel(float(st["lat"]), float(st["lon"]), adj_grid, PANEL_BOX)
        for st in stops
        if st.get("lat") is not None and st.get("lon") is not None
    }

    fonts = load_epilogue_fonts()
    base = build_base_canvas(map_panel_img, spec, hub_px, fonts)

    # Save quick verification preview on the first geo stop (or overview if none)
    preview_stop = next((st for st in stops if st.get("index", 0) == 1), stops[0])
    preview_t = float(preview_stop.get("voice_start", 0.0)) + 1.0
    preview_img = render_travel_epilogue_frame(base, spec, stops, preview_stop, preview_t, hub_px, pin_pts, fonts)
    preview_path = work_dir / "travel_epilogue_preview.png"
    preview_img.save(preview_path)

    out_mp4 = work_dir / "travel_epilogue.mp4"
    mix_wav = audio_dir / "travel_mix.wav"
    ff = ffmpeg_bin()
    proc = subprocess.Popen(
        [
            ff,
            "-y",
            "-f",
            "rawvideo",
            "-vcodec",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            f"{CANVAS_W}x{CANVAS_H}",
            "-r",
            str(fps),
            "-i",
            "-",
            "-i",
            str(mix_wav),
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "18",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-shortest",
            "-movflags",
            "+faststart",
            str(out_mp4),
        ],
        stdin=subprocess.PIPE,
    )

    assert proc.stdin is not None
    for f in range(total_frames):
        t = f / fps
        cur = stops[-1]
        for st in stops:
            if float(st["slide_start"]) <= t <= float(st["slide_end"]):
                cur = st
                break
        frame = render_travel_epilogue_frame(base, spec, stops, cur, t, hub_px, pin_pts, fonts)
        proc.stdin.write(frame.tobytes())
        if f % 300 == 0:
            print(f"Travel frame {f}/{total_frames}", flush=True)

    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg failed with exit {rc}")
    return out_mp4


def append_travel_epilogue_to_video(
    main_mp4: Path,
    epilogue_mp4: Path,
    out_mp4: Path,
    *,
    chapter_title: str = DEFAULT_CHAPTER_TITLE,
) -> dict[str, Any]:
    """Concatenate ``main_mp4`` and ``epilogue_mp4`` safely with normalized stream parameters."""
    main_mp4 = Path(main_mp4)
    epilogue_mp4 = Path(epilogue_mp4)
    out_mp4 = Path(out_mp4)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    epilogue_start = _ffprobe_duration(main_mp4)
    sec_int = max(0, int(round(epilogue_start)))
    mm, ss = divmod(sec_int, 60)
    chapter_ts = f"{mm:02d}:{ss:02d}"

    ff = ffmpeg_bin()
    fc = (
        "[0:v]scale=1920:1080:force_original_aspect_ratio=decrease,"
        "pad=1920:1080:(ow-iw)/2:(oh-ih)/2,fps=30,format=yuv420p,setsar=1[v0];"
        "[1:v]scale=1920:1080:force_original_aspect_ratio=decrease,"
        "pad=1920:1080:(ow-iw)/2:(oh-ih)/2,fps=30,format=yuv420p,setsar=1[v1];"
        "[0:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo[a0];"
        "[1:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo[a1];"
        "[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]"
    )
    subprocess.run(
        [
            ff,
            "-y",
            "-i",
            str(main_mp4),
            "-i",
            str(epilogue_mp4),
            "-filter_complex",
            fc,
            "-map",
            "[v]",
            "-map",
            "[a]",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "18",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
            str(out_mp4),
        ],
        check=True,
    )
    return {
        "output_mp4": str(out_mp4),
        "epilogue_start_seconds": round(epilogue_start, 3),
        "chapter_timestamp": chapter_ts,
        "chapter_line": f"{chapter_ts} {chapter_title}",
    }


def has_travel_epilogue_artifact(project_dir: Path) -> tuple[bool, str]:
    """Check whether a project directory contains a travel guide epilogue artifact or chapter."""
    project_dir = Path(project_dir)
    if (project_dir / "travel_epilogue.json").is_file():
        return True, "Found travel_epilogue.json specification."
    if (project_dir / "work" / "travel_epilogue.mp4").is_file():
        return True, "Found rendered work/travel_epilogue.mp4."
    if (project_dir / "audio" / "travel_beats" / "travel_timeline.json").is_file():
        return True, "Found audio/travel_beats/travel_timeline.json."
    meta_md = project_dir / "youtube_metadata.md"
    if meta_md.is_file():
        try:
            text = meta_md.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            text = ""
        for marker in _TRAVEL_METADATA_MARKERS:
            if marker in text:
                return True, f"Found '{marker}' chapter/reference in youtube_metadata.md."
    return False, "No travel_epilogue.json, rendered travel_epilogue.mp4, or travel chapter found."


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build a reusable 1:1 Google Maps historical battlefield travel guide epilogue."
    )
    parser.add_argument("--spec", required=True, help="Path to travel_epilogue.json")
    parser.add_argument("--project-dir", default=None, help="Project directory (defaults to spec parent)")
    parser.add_argument("--step", choices=["fetch-map", "tts", "render", "all"], default="all")
    parser.add_argument("--map-image", default=None, help="Optional existing map mosaic PNG")
    parser.add_argument("--map-meta", default=None, help="Optional existing map mosaic JSON metadata")
    parser.add_argument("--append-to", default=None, help="Optional main MP4 to append epilogue to")
    parser.add_argument("--out-mp4", default=None, help="Optional output path when --append-to is set")
    args = parser.parse_args()

    spec_path = Path(args.spec).resolve()
    project_dir = Path(args.project_dir).resolve() if args.project_dir else spec_path.parent
    raw = json.loads(spec_path.read_text(encoding="utf-8"))
    spec = normalize_travel_epilogue_spec(raw, project_dir=project_dir)

    map_img_path = Path(args.map_image).resolve() if args.map_image else None
    map_meta_path = Path(args.map_meta).resolve() if args.map_meta else None
    epilogue_mp4: Path | None = None

    if args.step in ("fetch-map", "all") and map_img_path is None:
        map_img_path, map_meta_path = fetch_modern_map_mosaic(spec, project_dir / "assets" / "maps")
        print(f"TRAVEL_MAP_READY {map_img_path}")

    if args.step in ("tts", "all"):
        mix_wav = run_tts(spec, project_dir)
        print(f"TRAVEL_TTS_READY {mix_wav}")

    if args.step in ("render", "all"):
        epilogue_mp4 = run_render(spec, project_dir, map_image=map_img_path, map_meta=map_meta_path)
        print(f"TRAVEL_MP4_READY {epilogue_mp4}")

    if args.append_to:
        target_ep = epilogue_mp4 or (project_dir / "work" / "travel_epilogue.mp4")
        main_mp4 = Path(args.append_to).resolve()
        out_mp4 = Path(args.out_mp4).resolve() if args.out_mp4 else main_mp4.with_name(f"{main_mp4.stem}_with_travel.mp4")
        info = append_travel_epilogue_to_video(
            main_mp4,
            target_ep,
            out_mp4,
            chapter_title=str(spec.get("chapter_title") or DEFAULT_CHAPTER_TITLE),
        )
        print(f"TRAVEL_APPENDED {json.dumps(info, ensure_ascii=False)}")


if __name__ == "__main__":
    main()
