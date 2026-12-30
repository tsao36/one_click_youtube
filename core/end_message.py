"""End message scene configuration, typography, phrase splitting, asset resolution, TTS synthesis, and universal MP4 append."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import time
import urllib.request
from pathlib import Path
from typing import Any, Callable

from core.config import ROOT, load_providers
from core.logging_setup import log
from core.project_manager import Project, atomic_write_json
from generators.voice_generator import (
    default_profile_name,
    list_profiles,
    load_profile,
    narration_fingerprint,
    synthesize,
    voice_fingerprint,
)
from rendering.ffmpeg_utils import duration as media_duration, probe as media_probe, run_ffmpeg

END_MESSAGE_SCENE_ID = 20000
END_MESSAGE_AUDIO_REL = "audio/end_message.wav"
END_MESSAGE_META_REL = "audio/end_message_meta.json"
DEFAULT_BACKDROP_REL = "data/end_message/default_backdrop.jpg"
DEFAULT_BACKDROP_PATH = ROOT / "data" / "end_message" / "default_backdrop.jpg"
CHANNEL_AVATAR_CACHE_PATH = ROOT / "data" / "youtube" / "channel_avatar.png"
END_MESSAGE_BASE_BACKUP_SUFFIX = ".__base_no_end_message.mp4"
END_MESSAGE_STYLES = ("template_backdrop", "minimal")
DEFAULT_CHANNEL_TITLE = "曹曹瞭事"
DEFAULT_CHANNEL_HANDLE = "@tsaotsao64"
DEFAULT_CHANNEL_URL = "https://www.youtube.com/@tsaotsao64"

DEFAULT_END_MESSAGE_ZH = (
    "感謝您的收看\n"
    "如果這支影片對您有所啟發\n"
    "歡迎按讚、分享支持\n"
    "您的支持是我們持續創作的最大動力\n"
    "也請記得訂閱頻道並開啟小鈴鐺\n"
    "第一時間獲取後續的精彩更新"
)

DEFAULT_END_MESSAGE_EN = (
    "Thank you for watching\n"
    "If this video inspired you\n"
    "Please like and share to support the channel\n"
    "Your support keeps us creating\n"
    "Remember to subscribe and turn on the bell\n"
    "To catch our next updates first"
)

FONTS_DIR = ROOT / "data" / "fonts"

END_MESSAGE_FONT_PRESETS: list[dict[str, str]] = [
    {"id": "jf-openhuninn-2.1", "label": "jf open 粉圓 (Open Huninn)", "css_family": "'jf-openhuninn-2.1', sans-serif"},
    {"id": "Iansui", "label": "芫荽 (Iansui)", "css_family": "'Iansui', serif"},
    {"id": "LXGW WenKai TC", "label": "霞鶩文楷 TC (LXGW WenKai TC)", "css_family": "'LXGW WenKai TC', serif"},
    {"id": "Xiaolai", "label": "小瀨字體 (Xiaolai)", "css_family": "'Xiaolai', cursive"},
    {"id": "GenYoMin2 TW", "label": "源樣明體 (GenYoMin2 TW)", "css_family": "'GenYoMin2 TW', serif"},
    {"id": "Noto Serif TC", "label": "思源宋體 (Noto Serif TC)", "css_family": "'Noto Serif TC', serif"},
    {"id": "Microsoft JhengHei UI", "label": "微軟正黑體 (Microsoft JhengHei UI)", "css_family": "'Microsoft JhengHei UI', sans-serif"},
    {"id": "Segoe UI", "label": "Segoe UI", "css_family": "'Segoe UI', sans-serif"},
    {"id": "Arial", "label": "Arial", "css_family": "Arial, sans-serif"},
]

END_MESSAGE_FONT_FILES: dict[str, Path] = {
    "jf-openhuninn-2.1": FONTS_DIR / "jf-openhuninn-2.1.ttf",
    "open_huninn": FONTS_DIR / "jf-openhuninn-2.1.ttf",
    "huninn": FONTS_DIR / "jf-openhuninn-2.1.ttf",
    "粉圓": FONTS_DIR / "jf-openhuninn-2.1.ttf",
    "iansui": FONTS_DIR / "Iansui-Regular.ttf",
    "芫荽": FONTS_DIR / "Iansui-Regular.ttf",
    "lxgw wenkai tc": FONTS_DIR / "LXGWWenKaiTC-Medium.ttf",
    "lxgw_wenkai_tc": FONTS_DIR / "LXGWWenKaiTC-Medium.ttf",
    "lxgwwenkaitc": FONTS_DIR / "LXGWWenKaiTC-Medium.ttf",
    "lxgw": FONTS_DIR / "LXGWWenKaiTC-Medium.ttf",
    "wenkai": FONTS_DIR / "LXGWWenKaiTC-Medium.ttf",
    "霞鶩文楷": FONTS_DIR / "LXGWWenKaiTC-Medium.ttf",
    "xiaolai": FONTS_DIR / "Xiaolai-Regular.ttf",
    "kose_font": FONTS_DIR / "Xiaolai-Regular.ttf",
    "kose": FONTS_DIR / "Xiaolai-Regular.ttf",
    "小瀨字體": FONTS_DIR / "Xiaolai-Regular.ttf",
    "genyomin2 tw": FONTS_DIR / "GenYoMin2TW-B.otf",
    "genyo_min": FONTS_DIR / "GenYoMin2TW-B.otf",
    "genyomin": FONTS_DIR / "GenYoMin2TW-B.otf",
    "genyo": FONTS_DIR / "GenYoMin2TW-B.otf",
    "源樣明體": FONTS_DIR / "GenYoMin2TW-B.otf",
    "noto serif tc": FONTS_DIR / "NotoSerifTC-Regular.ttf",
    "noto_serif_tc": FONTS_DIR / "NotoSerifTC-Regular.ttf",
    "noto_serif": FONTS_DIR / "NotoSerifTC-Regular.ttf",
    "思源宋體": FONTS_DIR / "NotoSerifTC-Regular.ttf",
    "microsoft jhenghei ui": Path(r"C:\Windows\Fonts\msjhbd.ttc"),
    "jhenghei": Path(r"C:\Windows\Fonts\msjhbd.ttc"),
    "微軟正黑體": Path(r"C:\Windows\Fonts\msjhbd.ttc"),
    "segoe ui": Path(r"C:\Windows\Fonts\segoeuib.ttf"),
    "arial": Path(r"C:\Windows\Fonts\arialbd.ttf"),
}

_PROVIDER_NAMES = {
    "bluemagpie",
    "cosyvoice",
    "cozyvoice",
    "moss_tts",
    "ming_tts",
    "http_clone",
    "elevenlabs",
    "voai",
    "edge",
    "sapi",
    "openai_tts",
}


def sanitize_hex_color(value: str | None, default: str) -> str:
    """Validate #RGB or #RRGGBB hex strings and normalize to uppercase #RRGGBB."""
    if not value or not isinstance(value, str):
        return default
    raw = value.strip()
    if not raw.startswith("#"):
        raw = f"#{raw}"
    m3 = re.fullmatch(r"#([0-9a-fA-F]{3})", raw)
    if m3:
        r, g, b = m3.group(1)
        return f"#{r}{r}{g}{g}{b}{b}".upper()
    m6 = re.fullmatch(r"#([0-9a-fA-F]{6})", raw)
    if m6:
        return f"#{m6.group(1).upper()}"
    return default


def default_end_message_text(language: str | None = None) -> str:
    """Return default end message copy matching the project's primary language."""
    lang = str(language or "").strip().lower()
    if "english" in lang or lang == "en":
        if not any(tok in lang for tok in ("chinese", "mandarin", "taiwan", "中文", "繁體")):
            return DEFAULT_END_MESSAGE_EN
    return DEFAULT_END_MESSAGE_ZH


def normalize_end_message_config(
    raw: dict[str, Any] | None,
    language: str | None = None,
) -> dict[str, Any]:
    """Normalize and validate an end_message config dict."""
    src = dict(raw or {})
    enabled = bool(src.get("enabled", False))
    text_raw = src.get("text")
    text = str(text_raw).strip() if isinstance(text_raw, str) else ""
    if not text:
        text = default_end_message_text(language)
    font_raw = src.get("font")
    font = str(font_raw).strip() if isinstance(font_raw, str) and font_raw.strip() else "jf-openhuninn-2.1"
    style_raw = str(src.get("style") or "template_backdrop").strip().lower()
    style = style_raw if style_raw in END_MESSAGE_STYLES else "template_backdrop"
    backdrop_raw = src.get("backdrop_image")
    if isinstance(backdrop_raw, str) and backdrop_raw.strip():
        backdrop_image = backdrop_raw.strip()
    else:
        backdrop_image = DEFAULT_BACKDROP_REL if style == "template_backdrop" else ""
    text_color = sanitize_hex_color(src.get("text_color"), "#111111")
    bg_color = sanitize_hex_color(src.get("bg_color"), "#FFFFFF")
    accent_color = sanitize_hex_color(src.get("accent_color"), "#F3D34A")
    try:
        font_size = int(src.get("font_size", 54))
    except (TypeError, ValueError):
        font_size = 54
    font_size = max(24, min(120, font_size))
    recommended_project_id = str(src.get("recommended_project_id") or "").strip()
    recommended_video_title = str(src.get("recommended_video_title") or "").strip()
    recommended_video_url = str(src.get("recommended_video_url") or "").strip()
    return {
        "enabled": enabled,
        "style": style,
        "backdrop_image": backdrop_image,
        "text": text,
        "font": font,
        "text_color": text_color,
        "bg_color": bg_color,
        "accent_color": accent_color,
        "font_size": font_size,
        "recommended_project_id": recommended_project_id,
        "recommended_video_title": recommended_video_title,
        "recommended_video_url": recommended_video_url,
    }


def get_end_message_config(project: Any) -> dict[str, Any]:
    """Read and normalize end_message configuration from a project."""
    settings = getattr(project, "settings", None)
    if not isinstance(settings, dict):
        settings = {}
    data = getattr(project, "data", None)
    data_settings = getattr(data, "settings", None) if data is not None else None
    if isinstance(data_settings, dict) and data_settings.get("end_message") is not None:
        raw = data_settings.get("end_message")
    else:
        raw = settings.get("end_message")
    lang = (
        (data_settings or {}).get("video", {}).get("language")
        if isinstance(data_settings, dict)
        else None
    ) or (settings.get("video", {}) or {}).get("language")
    return normalize_end_message_config(raw if isinstance(raw, dict) else None, language=lang)


def resolve_end_message_font_path(font_name: str | None) -> Path | None:
    """Resolve a font display name or ID to an existing font file on disk."""
    candidates: list[Path] = []
    if font_name and str(font_name).strip():
        key = str(font_name).strip().lower()
        exact = END_MESSAGE_FONT_FILES.get(key)
        if exact is not None:
            candidates.append(exact)
        for alias, path in END_MESSAGE_FONT_FILES.items():
            if alias in key or key in alias:
                candidates.append(path)
        maybe_path = Path(str(font_name).strip())
        if maybe_path.is_file():
            candidates.insert(0, maybe_path)

    candidates.extend([
        FONTS_DIR / "jf-openhuninn-2.1.ttf",
        Path(r"C:\Windows\Fonts\msjhbd.ttc"),
        Path(r"C:\Windows\Fonts\msjh.ttc"),
        Path(r"C:\Windows\Fonts\segoeuib.ttf"),
        Path(r"C:\Windows\Fonts\arialbd.ttf"),
    ])
    for cand in candidates:
        try:
            if cand and cand.is_file():
                return cand
        except OSError:
            continue
    return None


def _text_display_units(text: str) -> float:
    units = 0.0
    for ch in text:
        if ch.isspace():
            units += 0.35
        elif ord(ch) > 127:
            units += 1.0
        else:
            units += 0.55
    return units


def split_end_message_phrases(text: str) -> list[str]:
    """Split end message text into concise sequential on-screen phrases."""
    lines = [ln.strip() for ln in str(text or "").splitlines() if ln.strip()]
    if not lines:
        return []
    phrases: list[str] = []
    for line in lines:
        if _text_display_units(line) <= 22.0 and len(line) <= 48:
            phrases.append(line)
            continue
        clauses = [c.strip() for c in re.split(r"(?<=[。！？；，,!?;])\s*|[。！？；,!?;]+", line) if c.strip()]
        if not clauses:
            phrases.append(line)
            continue
        buf = ""
        for clause in clauses:
            candidate = f"{buf} {clause}".strip() if buf and re.search(r"[A-Za-z0-9]$", buf) else f"{buf}{clause}"
            if buf and (_text_display_units(candidate) > 22.0 or len(candidate) > 48):
                phrases.append(buf)
                buf = clause
            else:
                buf = candidate
        if buf:
            phrases.append(buf)
    return phrases


def spoken_end_message_text(text: str) -> str:
    """Format multi-line end message text for natural TTS clause pacing."""
    phrases = split_end_message_phrases(text)
    if not phrases:
        return ""
    joined_parts: list[str] = []
    for i, phrase in enumerate(phrases):
        clean = phrase.strip()
        if not clean:
            continue
        if i < len(phrases) - 1 and clean[-1] not in "。！？；，,!?;:.…":
            has_cjk = bool(re.search(r"[\u4e00-\u9fff]", clean))
            clean += "，" if has_cjk else ". "
        elif i < len(phrases) - 1 and not clean.endswith(" ") and not re.search(r"[\u4e00-\u9fff]", clean):
            clean += " "
        joined_parts.append(clean)
    return "".join(joined_parts).strip()


def resolve_project_tts_profile(project: Any) -> tuple[str, dict[str, Any], str]:
    """Resolve the exact TTS voice profile and provider used for the project's video."""
    cfg = getattr(project, "settings", None) or {}
    data = getattr(project, "data", None)
    data_settings = getattr(data, "settings", None) if data is not None else None
    if not isinstance(data_settings, dict):
        data_settings = {}

    all_vps = list_profiles()
    vp_names = {vp["name"] for vp in all_vps if vp.get("name")}
    stage_models = data_settings.get("stage_models") or cfg.get("stage_models") or {}
    stage_provider = stage_models.get("voice") or (cfg.get("voice") or {}).get("provider") or "bluemagpie"
    is_drama = (data_settings.get("project_mode") or cfg.get("project_mode")) == "short_drama"

    try:
        scenes = project.active_scenes() if hasattr(project, "active_scenes") else (getattr(project, "scenes", None) or [])
    except Exception:
        scenes = getattr(project, "scenes", None) or []

    # 1. Check avatar presenter voice if avatar is enabled in non-drama mode (mirrors BasePipeline._run_voice)
    avatar_enabled = False
    if not is_drama:
        if hasattr(project, "is_avatar_enabled"):
            try:
                avatar_enabled = bool(project.is_avatar_enabled())
            except Exception:
                avatar_enabled = False
        else:
            placement = data_settings.get("presenter_placement", cfg.get("presenter_placement", "none"))
            avatar_enabled = placement not in ("none", "off", "disabled", False, None, "")
        if not avatar_enabled:
            avatar_enabled = any(
                getattr(sc, "is_presenter", False) or getattr(sc, "visual_type", "") == "talking_head"
                for sc in scenes
            )

    chosen_name: str | None = None
    chosen_provider: str | None = None

    if avatar_enabled and not is_drama:
        av_name = data_settings.get("default_avatar") or cfg.get("default_avatar")
        if not av_name:
            for sc in scenes:
                if (getattr(sc, "is_presenter", False) or getattr(sc, "visual_type", "") == "talking_head") and getattr(sc, "avatar_profile", None):
                    av_name = sc.avatar_profile
                    break
        if av_name:
            try:
                from generators.avatar_generator import load_avatar
                av_obj = load_avatar(av_name)
                if av_obj and av_obj.get("voice_profile"):
                    chosen_name = str(av_obj["voice_profile"])
            except Exception as exc:
                log.debug("End message avatar voice lookup note: %s", exc)

    # 2. Check explicit project voice_profile (top-level or nested under settings["voice"]["profile"])
    if not chosen_name:
        voice_dict_data = data_settings.get("voice") if isinstance(data_settings.get("voice"), dict) else {}
        voice_dict_cfg = cfg.get("voice") if isinstance(cfg.get("voice"), dict) else {}
        for explicit in (
            data_settings.get("voice_profile"),
            cfg.get("voice_profile"),
            voice_dict_data.get("profile"),
            voice_dict_cfg.get("profile"),
        ):
            if explicit and explicit not in _PROVIDER_NAMES and (not vp_names or explicit in vp_names):
                chosen_name = str(explicit)
                break

    # 3. Check actual completed scene audio metadata if project setting wasn't specific
    if not chosen_name:
        for sc in scenes:
            aud = getattr(sc, "audio", None)
            meta = (getattr(aud, "meta", None) or {}) if aud else {}
            cand = meta.get("voice") or meta.get("profile") or getattr(sc, "voice_profile", None)
            if cand and cand not in _PROVIDER_NAMES and (not vp_names or cand in vp_names):
                chosen_name = str(cand)
                if meta.get("provider"):
                    chosen_provider = str(meta["provider"])
                break

    # 4. Match against provider name if still unresolved
    if not chosen_name or chosen_name in _PROVIDER_NAMES or (vp_names and chosen_name not in vp_names):
        target_prov = "cosyvoice" if stage_provider in ("cosyvoice", "cozyvoice") else stage_provider
        for vp in all_vps:
            if vp.get("provider") == target_prov:
                if target_prov == "elevenlabs" and not (vp.get("voice_id") or vp.get("voice")):
                    continue
                chosen_name = vp["name"]
                break

    if not chosen_name or (vp_names and chosen_name not in vp_names):
        chosen_name = default_profile_name(cfg)

    profile = load_profile(chosen_name)
    resolved_name = profile.get("name") or chosen_name
    provider = chosen_provider or profile.get("provider") or stage_provider or "bluemagpie"
    return resolved_name, profile, provider


def load_end_message_audio_meta(project: Project) -> dict[str, Any]:
    """Load persisted end-message audio metadata if available."""
    meta_path = project.path("audio", "end_message_meta.json")
    if meta_path.is_file():
        try:
            data = json.loads(meta_path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception as exc:
            log.debug("Could not read end_message_meta.json: %s", exc)
    return {}


def ensure_end_message_audio(project: Project, force: bool = False) -> dict[str, Any] | None:
    """Synthesize or reuse cached TTS audio for the end message using the video's TTS profile."""
    cfg = get_end_message_config(project)
    if not cfg["enabled"]:
        return None

    spoken = spoken_end_message_text(cfg["text"])
    if not spoken:
        return None

    voice_name, profile, provider = resolve_project_tts_profile(project)
    voice_cfg = (getattr(project, "settings", None) or {}).get("voice", {}) or {}
    nar_hash = narration_fingerprint(spoken)
    cfg_hash = voice_fingerprint(profile, voice_cfg)

    wav_path = project.path("audio", "end_message.wav")
    meta_path = project.path("audio", "end_message_meta.json")
    cached = load_end_message_audio_meta(project)

    if (
        not force
        and wav_path.is_file()
        and wav_path.stat().st_size > 1000
        and cached.get("narration_hash") == nar_hash
        and cached.get("voice") == voice_name
        and cached.get("provider") == provider
        and cached.get("voice_config_hash") == cfg_hash
        and float(cached.get("duration") or 0.0) > 0.0
    ):
        return cached

    wav_path.parent.mkdir(parents=True, exist_ok=True)
    res = synthesize(spoken, profile, wav_path, project.settings, provider_override=provider)
    dur = float(res.get("duration") or 0.0)
    if dur <= 0.0 and wav_path.is_file():
        dur = float(media_duration(wav_path) or 0.0)

    meta = {
        "duration": round(dur, 4),
        "voice": voice_name,
        "provider": res.get("provider", provider),
        "narration_hash": nar_hash,
        "voice_config_hash": cfg_hash,
        "text": cfg["text"],
        "spoken_text": spoken,
        "is_cloud": bool(res.get("is_cloud", False)),
    }
    atomic_write_json(meta_path, meta)

    if res.get("is_cloud") and getattr(project, "data", None) is not None and getattr(project.data, "usage", None) is not None:
        try:
            chars = int(res.get("cloud_chars", len(spoken)))
            rate = float(load_providers().get("pricing", {}).get("tts_cloud_per_1k_chars_usd", 0.0)) / 1000.0
            with project.lock:
                project.data.usage.tts_cloud_chars += chars
                project.data.usage.estimated_cost_usd += chars * rate
                project.save()
        except Exception as exc:
            log.debug("Could not record end message TTS usage: %s", exc)

    log.info(
        "Synthesized end message TTS audio (%.2fs, voice=%s, provider=%s)",
        dur, voice_name, meta["provider"],
    )
    return meta



def _build_subscribe_url(channel_url: str | None, channel_handle: str | None = None) -> str:
    """Ensure subscribe URL includes ?sub_confirmation=1 so clicking prompts subscription."""
    raw = str(channel_url or "").strip()
    if not raw and channel_handle:
        handle = str(channel_handle).strip()
        if not handle.startswith("@"):
            handle = f"@{handle}"
        raw = f"https://www.youtube.com/{handle}"
    if not raw:
        raw = DEFAULT_CHANNEL_URL
    if "sub_confirmation=" in raw:
        return raw
    sep = "&" if "?" in raw else "?"
    return f"{raw}{sep}sub_confirmation=1"


def _find_project_thumbnail(proj_dir: Path) -> tuple[Path | None, str]:
    """Find best thumbnail image inside a project directory."""
    candidates = [
        ("output/thumbnail.png", proj_dir / "output" / "thumbnail.png"),
        ("thumbnail.png", proj_dir / "thumbnail.png"),
    ]
    for rel, path in candidates:
        try:
            if path.is_file() and path.stat().st_size > 1000:
                return path, rel
        except OSError:
            continue
    images_dir = proj_dir / "images"
    if images_dir.is_dir():
        for ext in ("*.png", "*.jpg", "*.jpeg", "*.webp"):
            for path in sorted(images_dir.glob(ext)):
                try:
                    if path.is_file() and path.stat().st_size > 1000:
                        return path, f"images/{path.name}"
                except OSError:
                    continue
    return None, ""


def list_recommended_video_candidates(exclude_project_id: str | None = None) -> list[dict[str, Any]]:
    """List candidate projects to populate the Recommended Video end-screen slot."""
    from core.project_manager import PROJECTS_DIR

    items: list[dict[str, Any]] = []
    if not PROJECTS_DIR.is_dir():
        return items

    for pdir in PROJECTS_DIR.iterdir():
        if not pdir.is_dir() or pdir.name.startswith(".deleted_") or pdir.name == "specs":
            continue
        if exclude_project_id and pdir.name == exclude_project_id:
            continue
        pj = pdir / "project.json"
        if not pj.is_file():
            continue
        try:
            data = json.loads(pj.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(data, dict):
            continue
        outputs = data.get("outputs") if isinstance(data.get("outputs"), dict) else {}
        settings = data.get("settings") if isinstance(data.get("settings"), dict) else {}
        vid_cfg = settings.get("video") if isinstance(settings.get("video"), dict) else {}
        yt_vid = str(outputs.get("youtube_video_id") or "").strip()
        yt_url = str(outputs.get("youtube_url") or (f"https://www.youtube.com/watch?v={yt_vid}" if yt_vid else "")).strip()
        thumb_path, thumb_rel = _find_project_thumbnail(pdir)
        if not thumb_path and not yt_vid:
            continue
        title = str(data.get("title") or data.get("topic") or pdir.name).strip()
        topic = str(data.get("topic") or "").strip()
        mode = str(settings.get("project_mode") or "").strip().lower()
        short_purpose = str(settings.get("short_purpose") or "").strip().lower()
        aspect = str(settings.get("aspect_ratio") or vid_cfg.get("aspect_ratio") or "").strip()
        try:
            vw = int(vid_cfg.get("width") or 0)
            vh = int(vid_cfg.get("height") or 0)
        except (TypeError, ValueError):
            vw, vh = 0, 0
        is_short = (
            aspect == "9:16"
            or mode in ("shorts_via_antigravity", "short_drama")
            or short_purpose in ("standalone", "lure_for_long")
            or (vw > 0 and vh > vw)
            or ("#shorts" in title.lower())
        )
        seo_cache = settings.get("youtube_seo_tags_cache") if isinstance(settings.get("youtube_seo_tags_cache"), dict) else {}
        tags = [str(t) for t in (seo_cache.get("tags") or [])[:15] if str(t).strip()]
        uploaded_at = str(outputs.get("youtube_uploaded_at") or "").strip()
        updated_at = str(data.get("updated_at") or data.get("created_at") or "").strip()
        items.append({
            "project_id": pdir.name,
            "title": title,
            "topic": topic,
            "tags": tags,
            "is_short": is_short,
            "thumbnail_path": str(thumb_path) if thumb_path else "",
            "thumbnail_rel": thumb_rel,
            "youtube_video_id": yt_vid,
            "youtube_url": yt_url,
            "uploaded_at": uploaded_at,
            "updated_at": updated_at,
            "_has_yt": 1 if yt_vid else 0,
            "_has_thumb": 1 if thumb_path else 0,
        })

    items.sort(
        key=lambda x: (x["_has_yt"], x["_has_thumb"], x["uploaded_at"] or x["updated_at"]),
        reverse=True,
    )
    for row in items:
        row.pop("_has_yt", None)
        row.pop("_has_thumb", None)
    return items


def _resolve_backdrop_path(cfg: dict[str, Any]) -> Path | None:
    if cfg.get("style", "template_backdrop") == "minimal":
        return None
    raw = str(cfg.get("backdrop_image") or DEFAULT_BACKDROP_REL).strip()
    if raw:
        cand = Path(raw)
        if not cand.is_absolute():
            cand = ROOT / raw
        try:
            if cand.is_file():
                return cand
        except OSError:
            pass
    if DEFAULT_BACKDROP_PATH.is_file():
        return DEFAULT_BACKDROP_PATH
    return None


def _resolve_channel_info_and_avatar(project: Any) -> dict[str, Any]:
    """Resolve non-empty channel branding & local avatar path without blocking on OAuth/network."""
    settings = getattr(project, "settings", None) if isinstance(getattr(project, "settings", None), dict) else {}
    data = getattr(project, "data", None)
    data_settings = getattr(data, "settings", None) if data is not None and isinstance(getattr(data, "settings", None), dict) else {}
    yt_cfg = data_settings.get("youtube") or settings.get("youtube") or {}

    cached_ch: dict[str, Any] = {}
    try:
        import core.youtube_uploader as ytu
        with ytu._channel_info_lock:
            cd = ytu._channel_info_cache.get("data")
            if isinstance(cd, dict):
                cached_ch = dict(cd)
    except Exception:
        cached_ch = {}

    title = str(cached_ch.get("title") or yt_cfg.get("channel_title") or DEFAULT_CHANNEL_TITLE).strip() or DEFAULT_CHANNEL_TITLE
    handle = str(cached_ch.get("handle") or yt_cfg.get("channel_handle") or DEFAULT_CHANNEL_HANDLE).strip() or DEFAULT_CHANNEL_HANDLE
    if handle and not handle.startswith("@"):
        handle = f"@{handle}"
    raw_url = str(yt_cfg.get("channel_url") or "").strip()
    if cached_ch.get("handle"):
        ch_handle = str(cached_ch["handle"]).strip()
        if not ch_handle.startswith("@"):
            ch_handle = f"@{ch_handle}"
        channel_url = f"https://www.youtube.com/{ch_handle}"
    elif raw_url:
        channel_url = raw_url
    else:
        channel_url = f"https://www.youtube.com/{handle}"
    subscribe_url = _build_subscribe_url(channel_url, handle)

    avatar_path: Path | None = None
    # 1. Cached YouTube channel avatar file
    if CHANNEL_AVATAR_CACHE_PATH.is_file() and CHANNEL_AVATAR_CACHE_PATH.stat().st_size > 500:
        avatar_path = CHANNEL_AVATAR_CACHE_PATH
    elif cached_ch.get("avatar_url"):
        try:
            CHANNEL_AVATAR_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
            req = urllib.request.Request(
                str(cached_ch["avatar_url"]),
                headers={"User-Agent": "Mozilla/5.0"},
            )
            with urllib.request.urlopen(req, timeout=3) as resp:
                img_bytes = resp.read()
                if len(img_bytes) > 500:
                    CHANNEL_AVATAR_CACHE_PATH.write_bytes(img_bytes)
                    avatar_path = CHANNEL_AVATAR_CACHE_PATH
        except Exception as exc:
            log.debug("Could not cache YouTube channel avatar: %s", exc)

    # 2. Project default_avatar portrait
    if avatar_path is None:
        av_name = str(data_settings.get("default_avatar") or settings.get("default_avatar") or "").strip()
        if av_name:
            cand = ROOT / "data" / "avatars" / av_name / "portrait.png"
            if cand.is_file():
                avatar_path = cand

    # 3. Well-known channel owner portraits in data/avatars/
    if avatar_path is None:
        for preferred in ("tsaotsao", "newtsao", "nerd_tsao"):
            cand = ROOT / "data" / "avatars" / preferred / "portrait.png"
            if cand.is_file():
                avatar_path = cand
                break

    # 4. Any portrait.png inside data/avatars/
    if avatar_path is None:
        av_root = ROOT / "data" / "avatars"
        if av_root.is_dir():
            for cand in sorted(av_root.glob("*/portrait.png")):
                if cand.is_file():
                    avatar_path = cand
                    break

    return {
        "title": title,
        "handle": handle,
        "channel_url": channel_url,
        "subscribe_url": subscribe_url,
        "avatar_path": avatar_path,
    }


_GENERIC_RECOMMEND_TAGS = {
    "5分鐘瞭解", "深度解析", "知識科普", "科技趨勢", "硬體科普", "冷知識",
    "時事分析", "國際局勢", "商業思維", "新聞", "科普", "懶人包",
}

_NICHE_CLUSTER_KEYWORDS: dict[str, tuple[str, ...]] = {
    "tech_ai": (
        "ai", "artificial intelligence", "人工智慧", "超智慧", "辛頓", "geoffrey hinton",
        "anthropic", "openai", "claude", "chatgpt", "llm", "輝達", "nvidia", "黃仁勳",
        "b300", "gpu", "晶片", "半導體", "tsmc", "台積電", "wi-fi", "wifi", "mlo",
        "be200", "intel", "藍芽", "藍牙", "bluetooth", "airtag", "airpods", "路由器",
        "後量子密碼", "加密", "密碼學", "資安", "漏洞", "演算法", "算力", "網卡", "伺服器",
    ),
    "politics_geopolitics": (
        "中共", "中國", "民進黨", "國民黨", "民眾黨", "總統", "大選", "立委", "補選",
        "驗票", "投開票", "國安", "軍費", "軍隊", "軍事", "f-35", "美軍", "川普",
        "古巴", "伊朗", "戰爭", "地緣政治", "中美", "中日", "兩岸", "民主陣營",
        "石油美元", "美國金融", "911", "江學勤", "國企", "鐵飯碗", "叛國", "貝當",
        "盧秀燕", "蔣萬安", "侯友宜", "鄭麗文", "黃國昌", "沈伯洋", "2028", "2026",
    ),
    "history_culture": (
        "布農族", "伊庫倫", "傳說", "神話", "戰國", "德川家康", "豐臣秀吉", "小牧",
        "長久手", "朝鮮", "甲午戰爭", "百日謊言", "二戰", "鴉片", "三菱", "三井",
        "北宋", "古籍", "女巫", "山手線", "關東大地震", "yodobashi", "bic camera",
        "友都八喜", "suica", "企鵝", "米高・肯恩", "米高肯恩", "michael caine",
        "黃金小戰士", "鋼彈", "顏社", "饒舌", "cypher", "剪髮", "生理陷阱", "大腦",
        "歷史", "民俗", "考古",
    ),
}


def _detect_niche_cluster(text: str, tags: list[str] | None = None) -> str:
    """Classify a video into one of the channel's topical clusters."""
    combined = f"{text or ''} {' '.join(tags or [])}".replace("臺", "台").casefold()
    if not combined.strip():
        return ""
    scores: dict[str, int] = {}
    for cluster, keywords in _NICHE_CLUSTER_KEYWORDS.items():
        score = 0
        for kw in keywords:
            if kw in combined:
                score += 2 if len(kw) >= 3 else 1
        if score > 0:
            scores[cluster] = score
    if not scores:
        return ""
    return max(scores, key=lambda k: scores[k])


def _project_is_short(project: Any) -> bool:
    data = getattr(project, "data", None)
    ds = getattr(data, "settings", None) if data is not None and isinstance(getattr(data, "settings", None), dict) else {}
    ps = getattr(project, "settings", None) if isinstance(getattr(project, "settings", None), dict) else {}
    cfg = ds or ps
    vid = cfg.get("video") if isinstance(cfg.get("video"), dict) else {}
    mode = str(cfg.get("project_mode") or "").strip().lower()
    short_purpose = str(cfg.get("short_purpose") or "").strip().lower()
    aspect = str(cfg.get("aspect_ratio") or vid.get("aspect_ratio") or "").strip()
    try:
        vw = int(vid.get("width") or 0)
        vh = int(vid.get("height") or 0)
    except (TypeError, ValueError):
        vw, vh = 0, 0
    return (
        aspect == "9:16"
        or mode == "shorts_via_antigravity"
        or short_purpose in ("standalone", "lure_for_long")
        or (vw > 0 and vh > vw)
    )


def _norm_ascii_variants(tokens: set[str]) -> set[str]:
    out: set[str] = set()
    for t in tokens:
        low = str(t or "").casefold()
        compact = re.sub(r"[\s\-_\.]+", "", low)
        if len(compact) >= 2:
            out.add(compact)
        # Split trailing digits so wifi7 and wifi8 still share "wifi"
        base = re.sub(r"\d+$", "", compact)
        if len(base) >= 3:
            out.add(base)
    return out


def _score_recommended_candidate(project: Any, candidate: dict[str, Any]) -> float:
    """Score topical similarity between the current project and a recommended end-card candidate."""
    from core.youtube_uploader import _extract_title_match_features

    data = getattr(project, "data", None)
    ds = getattr(data, "settings", None) if data is not None and isinstance(getattr(data, "settings", None), dict) else {}
    pid = str(getattr(project, "id", "") or "")
    src_title = str(getattr(data, "title", None) or "").strip()
    src_topic = str(getattr(data, "topic", None) or "").strip()
    src_text = f"{src_title} {src_topic}" if src_topic and src_topic not in src_title else (src_title or src_topic or pid)

    cand_pid = str(candidate.get("project_id") or "")
    cand_title = str(candidate.get("title") or "").strip()
    cand_topic = str(candidate.get("topic") or "").strip()
    cand_text = f"{cand_title} {cand_topic}" if cand_topic and cand_topic not in cand_title else (cand_title or cand_topic or cand_pid)

    src_feat = _extract_title_match_features(src_text, pid)
    cand_feat = _extract_title_match_features(cand_text, cand_pid)

    # Also capture hyphenated tokens like "Wi-Fi" -> "wifi" from raw text
    for txt, feat in ((src_text, src_feat), (cand_text, cand_feat)):
        for hyph in re.findall(r"[A-Za-z][A-Za-z0-9\-]{1,}", txt):
            compact = re.sub(r"[\-]+", "", hyph.casefold())
            if len(compact) >= 2:
                feat["ascii"].add(compact)

    shared_quoted = src_feat["quoted"] & cand_feat["quoted"]
    shared_g3 = src_feat["ngrams3"] & cand_feat["ngrams3"]
    shared_g2 = src_feat["ngrams2"] & cand_feat["ngrams2"]
    covered_by_longer = shared_quoted | shared_g3
    novel_g2 = [g for g in shared_g2 if not any(g in longer for longer in covered_by_longer)]

    src_ascii = _norm_ascii_variants(src_feat["ascii"])
    cand_ascii = _norm_ascii_variants(cand_feat["ascii"])
    shared_ascii = src_ascii & cand_ascii

    # Shared non-generic SEO tags
    yt_cfg = ds.get("youtube") if isinstance(ds.get("youtube"), dict) else {}
    own_handle = str(yt_cfg.get("channel_handle") or DEFAULT_CHANNEL_HANDLE).lstrip("@").casefold()
    seo_cache = ds.get("youtube_seo_tags_cache") if isinstance(ds.get("youtube_seo_tags_cache"), dict) else {}

    def _clean_tag_set(raw_tags: Any) -> set[str]:
        res: set[str] = set()
        for t in (raw_tags or []):
            s = str(t or "").strip().replace("臺", "台")
            if not s or s in _GENERIC_RECOMMEND_TAGS:
                continue
            low = s.casefold().lstrip("@")
            if low == own_handle or low in {"tsao36", "tsaotsao64"}:
                continue
            res.add(low)
        return res

    shared_tags = _clean_tag_set(seo_cache.get("tags")) & _clean_tag_set(candidate.get("tags"))

    src_cluster = _detect_niche_cluster(src_text, list(seo_cache.get("tags") or []))
    cand_cluster = _detect_niche_cluster(cand_text, list(candidate.get("tags") or []))
    cluster_adj = 0.0
    if src_cluster and cand_cluster:
        cluster_adj = 4.0 if src_cluster == cand_cluster else -2.0

    score = (
        min(3, len(shared_quoted)) * 6.0
        + min(3, len(shared_g3)) * 6.0
        + min(4, len(novel_g2)) * 2.5
        + min(4, len(shared_ascii)) * 5.0
        + min(4, len(shared_tags)) * 3.0
        + cluster_adj
    )
    return round(max(0.0, score), 2)


def resolve_end_message_assets(
    project: Any,
    cfg: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Resolve backdrop, recommended video, and subscribe channel assets so slots are never empty."""
    em_cfg = cfg if isinstance(cfg, dict) else get_end_message_config(project)
    pid = getattr(project, "id", None)
    data = getattr(project, "data", None)
    data_settings = getattr(data, "settings", None) if data is not None and isinstance(getattr(data, "settings", None), dict) else {}
    settings = getattr(project, "settings", None) if isinstance(getattr(project, "settings", None), dict) else {}

    backdrop_path = _resolve_backdrop_path(em_cfg)
    candidates = list_recommended_video_candidates(exclude_project_id=pid)

    chosen: dict[str, Any] | None = None
    wanted_pid = str(em_cfg.get("recommended_project_id") or "").strip()
    if wanted_pid:
        chosen = next((c for c in candidates if c["project_id"] == wanted_pid), None)

    if chosen is None:
        linked_pid = str(data_settings.get("linked_long_project_id") or settings.get("linked_long_project_id") or "").strip()
        if linked_pid:
            chosen = next((c for c in candidates if c["project_id"] == linked_pid), None)

    if chosen is None and candidates:
        if not _project_is_short(project):
            non_shorts = [c for c in candidates if not c.get("is_short")]
            pool = non_shorts if non_shorts else candidates
        else:
            pool = candidates
        pool_with_thumb = [c for c in pool if c.get("thumbnail_path")] or pool
        scored_pool = [(c, _score_recommended_candidate(project, c)) for c in pool_with_thumb]
        chosen, _ = max(
            scored_pool,
            key=lambda item: (
                1 if item[0].get("youtube_video_id") else 0,
                1 if item[1] >= 3.0 else 0,
                item[1] if item[1] >= 3.0 else 0.0,
                item[0].get("uploaded_at") or item[0].get("updated_at") or "",
            ),
        )

    rec_title = str(em_cfg.get("recommended_video_title") or "").strip()
    rec_url = str(em_cfg.get("recommended_video_url") or "").strip()
    rec_thumb: Path | None = None
    rec_pid = ""
    rec_vid = ""

    if chosen:
        rec_pid = chosen["project_id"]
        rec_vid = chosen.get("youtube_video_id") or ""
        if not rec_title:
            rec_title = chosen.get("title") or rec_pid
        if not rec_url:
            rec_url = chosen.get("youtube_url") or ""
        tp = chosen.get("thumbnail_path")
        if tp and Path(tp).is_file():
            rec_thumb = Path(tp)

    # Final fallback: never leave recommended video card empty
    if rec_thumb is None and hasattr(project, "dir") and project.dir:
        own_thumb, _ = _find_project_thumbnail(Path(project.dir))
        if own_thumb is not None:
            rec_thumb = own_thumb
    if not rec_title:
        rec_title = "精選推薦影片"

    channel = _resolve_channel_info_and_avatar(project)
    if not rec_url:
        rec_url = channel["channel_url"]

    return {
        "backdrop_path": backdrop_path,
        "recommended_video": {
            "project_id": rec_pid,
            "title": rec_title,
            "youtube_video_id": rec_vid,
            "youtube_url": rec_url,
            "thumbnail_path": rec_thumb,
        },
        "channel": channel,
    }


def _file_stamp(path: Path | str | None) -> str:
    if not path:
        return ""
    p = Path(path)
    try:
        if p.is_file():
            st = p.stat()
            return f"{p.resolve()}:{st.st_size}:{int(st.st_mtime)}"
    except OSError:
        pass
    return ""


def end_message_config_fingerprint(
    cfg: dict[str, Any],
    assets: dict[str, Any],
    audio_meta: dict[str, Any] | None = None,
) -> str:
    """Compute a stable SHA-256 fingerprint for end message config + resolved assets + audio."""
    rec = (assets or {}).get("recommended_video") or {}
    ch = (assets or {}).get("channel") or {}
    payload = {
        "v": 2,
        "cfg": cfg,
        "backdrop": _file_stamp((assets or {}).get("backdrop_path")),
        "rec_pid": rec.get("project_id", ""),
        "rec_title": rec.get("title", ""),
        "rec_thumb": _file_stamp(rec.get("thumbnail_path")),
        "ch_title": ch.get("title", ""),
        "ch_handle": ch.get("handle", ""),
        "ch_avatar": _file_stamp(ch.get("avatar_path")),
        "audio_hash": (audio_meta or {}).get("narration_hash", ""),
        "audio_voice": (audio_meta or {}).get("voice", ""),
        "audio_dur": round(float((audio_meta or {}).get("duration") or 0.0), 3),
    }
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:24]


def resolve_project_final_mp4(project: Project) -> Path | None:
    """Resolve the active final MP4 path for a project."""
    outputs = getattr(project.data, "outputs", None) or {}
    final_rel = outputs.get("final") or f"final/{project.id}.mp4"
    cand = Path(str(final_rel))
    if not cand.is_absolute():
        cand = project.abs(str(final_rel)) or (project.dir / str(final_rel))
    if cand and cand.is_file():
        return cand
    ext = outputs.get("external_archive_path")
    if ext:
        ext_p = Path(str(ext))
        if ext_p.is_file():
            return ext_p
    fallback = project.path("final", f"{project.id}.mp4")
    if fallback.is_file():
        return fallback
    return None


def should_use_mp4_append_mode(project: Project) -> bool:
    """Return True when end message should be appended directly to the rendered final MP4."""
    final_mp4 = resolve_project_final_mp4(project)
    if final_mp4 is None or not final_mp4.is_file():
        return False
    data_settings = project.data.settings if isinstance(project.data.settings, dict) else {}
    mode = str(data_settings.get("project_mode") or "documentary").strip().lower()
    if mode not in ("documentary", "short_drama"):
        return True
    scenes = project.active_scenes() if hasattr(project, "active_scenes") else []
    if not scenes:
        return True
    try:
        from rendering.ffmpeg_renderer import scene_has_real_image
        if any(not scene_has_real_image(project, sc) for sc in scenes):
            return True
    except Exception:
        return True
    return False


def _parse_fps(rate_str: str | None, default: int = 30) -> int:
    if not rate_str:
        return default
    s = str(rate_str).strip()
    if "/" in s:
        try:
            num, den = s.split("/", 1)
            fnum, fden = float(num), float(den)
            if fden > 0 and fnum > 0:
                return max(15, min(60, int(round(fnum / fden))))
        except Exception:
            return default
    try:
        val = float(s)
        if val > 0:
            return max(15, min(60, int(round(val))))
    except Exception:
        pass
    return default


def _probe_video_specs(video_path: Path) -> dict[str, Any]:
    info = media_probe(video_path)
    streams = info.get("streams") or []
    fmt = info.get("format") or {}
    vstream = next((s for s in streams if s.get("codec_type") == "video"), {})
    astream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    w = int(vstream.get("width") or 1920)
    h = int(vstream.get("height") or 1080)
    fps = _parse_fps(vstream.get("r_frame_rate") or vstream.get("avg_frame_rate"), default=30)
    dur = float(fmt.get("duration") or vstream.get("duration") or 0.0)
    return {
        "width": w - (w % 2),
        "height": h - (h % 2),
        "fps": fps,
        "duration": dur,
        "has_audio": astream is not None,
    }


def _bump_thumbnail_if_newer(project: Project, final_mp4: Path, was_newer: bool) -> None:
    if not was_newer:
        return
    thumb = project.path("output", "thumbnail.png")
    if thumb.is_file():
        try:
            target_t = max(time.time(), final_mp4.stat().st_mtime + 1.0)
            os.utime(thumb, (target_t, target_t))
        except OSError:
            pass


def restore_base_video_without_end_message(project: Project) -> Path | None:
    """Restore the clean pre-end-message base MP4 if a backup exists."""
    outputs = project.data.outputs if isinstance(project.data.outputs, dict) else {}
    prev = outputs.get("end_message_applied") if isinstance(outputs.get("end_message_applied"), dict) else {}
    backup_raw = prev.get("base_backup_path")
    backup_path = Path(str(backup_raw)) if backup_raw else project.path("final", f"{project.id}{END_MESSAGE_BASE_BACKUP_SUFFIX}")
    if not backup_path.is_file():
        if "end_message_applied" in outputs:
            with project.lock:
                project.data.outputs.pop("end_message_applied", None)
                project.save()
        return None

    final_mp4 = resolve_project_final_mp4(project) or project.path("final", f"{project.id}.mp4")
    thumb = project.path("output", "thumbnail.png")
    thumb_was_newer = bool(
        thumb.is_file() and final_mp4.is_file() and thumb.stat().st_mtime >= final_mp4.stat().st_mtime - 1.0
    )

    final_mp4.parent.mkdir(parents=True, exist_ok=True)
    tmp_restore = final_mp4.with_name(f".restore_{project.id}_{int(time.time())}.mp4")
    try:
        shutil.copy2(str(backup_path), str(tmp_restore))
        os.replace(str(tmp_restore), str(final_mp4))
    except Exception:
        try:
            if tmp_restore.exists():
                tmp_restore.unlink()
        except OSError:
            pass
        raise
    _bump_thumbnail_if_newer(project, final_mp4, thumb_was_newer)

    try:
        base_dur = float(media_duration(final_mp4) or 0.0)
    except Exception:
        base_dur = 0.0

    with project.lock:
        project.data.outputs.pop("end_message_applied", None)
        if base_dur > 0:
            project.data.total_duration_seconds = round(base_dur, 2)
        project.save()

    log.info("Restored base video without end message for project '%s'", project.id)
    return final_mp4


def append_end_message_to_final_video(
    project: Project,
    force: bool = False,
    progress_cb: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Append the rendered End Message video card directly onto any finished MP4 (idempotent)."""
    say = progress_cb or (lambda msg: None)
    final_mp4 = resolve_project_final_mp4(project)
    if final_mp4 is None or not final_mp4.is_file():
        raise FileNotFoundError(f"Final video not found for project '{project.id}'")

    cfg = get_end_message_config(project)
    if not cfg["enabled"]:
        restored = restore_base_video_without_end_message(project)
        return {"applied": False, "restored": bool(restored), "final_path": str(final_mp4)}

    thumb = project.path("output", "thumbnail.png")
    thumb_was_newer = bool(thumb.is_file() and thumb.stat().st_mtime >= final_mp4.stat().st_mtime - 1.0)

    # Probe source video FIRST before spending time synthesizing TTS (fails fast on corrupt/dummy files)
    specs = _probe_video_specs(final_mp4)
    w, h, fps = specs["width"], specs["height"], specs["fps"]

    say("Synthesizing end message voice narration...")
    audio_meta: dict[str, Any] | None = None
    try:
        audio_meta = ensure_end_message_audio(project)
    except Exception as tts_err:
        log.warning("End message TTS synthesis failed for '%s' (%s); falling back to silent end screen hold", project.id, tts_err)

    assets = resolve_end_message_assets(project, cfg)
    sig = end_message_config_fingerprint(cfg, assets, audio_meta)

    prev = project.data.outputs.get("end_message_applied") if isinstance(project.data.outputs.get("end_message_applied"), dict) else {}
    base_backup = project.path("final", f"{project.id}{END_MESSAGE_BASE_BACKUP_SUFFIX}")
    st = final_mp4.stat()
    already_modified = bool(
        prev.get("enabled")
        and prev.get("final_size") == st.st_size
        and abs(float(prev.get("final_mtime") or 0.0) - st.st_mtime) < 2.0
        and base_backup.is_file()
    )

    if already_modified and prev.get("config_hash") == sig and not force:
        return {
            "applied": True,
            "cached": True,
            "final_path": str(final_mp4),
            "config_hash": sig,
            "recommended_video_title": assets["recommended_video"]["title"],
            "channel_handle": assets["channel"]["handle"],
        }

    # Ensure we always concatenate onto the clean base video (never double-append!)
    created_fresh_backup = False
    if not already_modified:
        base_backup.parent.mkdir(parents=True, exist_ok=True)
        tmp_bak = base_backup.with_suffix(".tmp.mp4")
        try:
            shutil.copy2(str(final_mp4), str(tmp_bak))
            os.replace(str(tmp_bak), str(base_backup))
            created_fresh_backup = True
        except Exception:
            try:
                if tmp_bak.exists():
                    tmp_bak.unlink()
            except OSError:
                pass
            raise
    else:
        specs = _probe_video_specs(base_backup)
        w, h, fps = specs["width"], specs["height"], specs["fps"]

    wav_path = project.path("audio", "end_message.wav")
    has_em_audio = wav_path.is_file() and wav_path.stat().st_size > 1000
    audio_dur = float((audio_meta or {}).get("duration") or 0.0)
    if audio_dur <= 0.0 and has_em_audio:
        try:
            audio_dur = float(media_duration(wav_path) or 0.0)
        except Exception:
            audio_dur = 0.0
    lead_in = 0.35
    tail_hold = 1.5
    card_seconds = max(5.5, (audio_dur if audio_dur > 0 else 4.0) + lead_in + tail_hold)

    temp_dir = project.path("temp")
    temp_dir.mkdir(parents=True, exist_ok=True)
    silent_clip = temp_dir / "end_message_video.mp4"
    seg_mp4 = temp_dir / "end_message_segment.mp4"

    # Best-effort cleanup of stale .em_join_<pid>_*.mp4 files older than 600s
    stale_join_cutoff = time.time() - 600.0
    for stale_join in final_mp4.parent.glob(f".em_join_{project.id}_*.mp4"):
        try:
            if stale_join.is_file() and stale_join.stat().st_mtime < stale_join_cutoff:
                stale_join.unlink()
        except OSError:
            pass

    joined_tmp = final_mp4.with_name(f".em_join_{project.id}_{int(time.time())}.mp4")

    replaced_final = False
    try:
        from rendering import ken_burns
        say("Rendering styled end message scene...")
        ken_burns.render_end_message_card(
            text=cfg["text"],
            output=silent_clip,
            seconds=card_seconds,
            width=w,
            height=h,
            fps=fps,
            font_name=cfg["font"],
            text_color=cfg["text_color"],
            bg_color=cfg["bg_color"],
            accent_color=cfg["accent_color"],
            font_size=int(cfg["font_size"]),
            audio_lead_in=lead_in,
            audio_duration=audio_dur if audio_dur > 0 else None,
            style=cfg["style"],
            backdrop_image=assets["backdrop_path"],
            recommended_video=assets["recommended_video"],
            channel_info=assets["channel"],
        )

        say("Mixing end message audio...")
        if has_em_audio:
            delay_ms = int(round(lead_in * 1000))
            af = (
                f"adelay={delay_ms}|{delay_ms},"
                f"apad=whole_dur={card_seconds:.4f},"
                f"atrim=0:{card_seconds:.4f},"
                f"loudnorm=I=-14:TP=-1.5:LRA=11,"
                f"aresample=48000,"
                f"aformat=sample_fmts=fltp:channel_layouts=stereo"
            )
            run_ffmpeg([
                "-i", str(silent_clip),
                "-i", str(wav_path),
                "-map", "0:v:0",
                "-map", "1:a:0",
                "-af", af,
                "-c:v", "copy",
                "-c:a", "aac",
                "-b:a", "192k",
                "-ar", "48000",
                "-ac", "2",
                "-t", f"{card_seconds:.4f}",
                str(seg_mp4),
            ])
        else:
            run_ffmpeg([
                "-i", str(silent_clip),
                "-f", "lavfi",
                "-i", "anullsrc=r=48000:cl=stereo",
                "-map", "0:v:0",
                "-map", "1:a:0",
                "-c:v", "copy",
                "-c:a", "aac",
                "-b:a", "192k",
                "-ar", "48000",
                "-ac", "2",
                "-shortest",
                str(seg_mp4),
            ])

        say("Appending end message scene to final video...")
        v_norm = f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={fps},format=yuv420p"
        a_norm = "aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,asetpts=PTS-STARTPTS"

        if specs["has_audio"]:
            fc = (
                f"[0:v]{v_norm},setpts=PTS-STARTPTS[v0];"
                f"[0:a]{a_norm}[a0];"
                f"[1:v]{v_norm},setpts=PTS-STARTPTS[v1];"
                f"[1:a]{a_norm}[a1];"
                f"[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]"
            )
            run_ffmpeg([
                "-i", str(base_backup),
                "-i", str(seg_mp4),
                "-filter_complex", fc,
                "-map", "[v]",
                "-map", "[a]",
                "-c:v", "libx264",
                "-preset", "medium",
                "-crf", "19",
                "-pix_fmt", "yuv420p",
                "-c:a", "aac",
                "-b:a", "192k",
                "-movflags", "+faststart",
                str(joined_tmp),
            ])
        else:
            base_dur_s = max(0.1, float(specs["duration"] or 0.1))
            fc = (
                f"[0:v]{v_norm},setpts=PTS-STARTPTS[v0];"
                f"[2:a]{a_norm},atrim=0:{base_dur_s:.4f}[a0];"
                f"[1:v]{v_norm},setpts=PTS-STARTPTS[v1];"
                f"[1:a]{a_norm}[a1];"
                f"[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]"
            )
            run_ffmpeg([
                "-i", str(base_backup),
                "-i", str(seg_mp4),
                "-f", "lavfi",
                "-i", "anullsrc=r=48000:cl=stereo",
                "-filter_complex", fc,
                "-map", "[v]",
                "-map", "[a]",
                "-c:v", "libx264",
                "-preset", "medium",
                "-crf", "19",
                "-pix_fmt", "yuv420p",
                "-c:a", "aac",
                "-b:a", "192k",
                "-movflags", "+faststart",
                str(joined_tmp),
            ])

        os.replace(str(joined_tmp), str(final_mp4))
        replaced_final = True
    except Exception:
        try:
            if joined_tmp.exists():
                joined_tmp.unlink()
        except OSError:
            pass
        if created_fresh_backup and not replaced_final:
            try:
                if base_backup.exists():
                    base_backup.unlink()
            except OSError:
                pass
        raise
    _bump_thumbnail_if_newer(project, final_mp4, thumb_was_newer)

    new_st = final_mp4.stat()
    try:
        new_dur = float(media_duration(final_mp4) or (specs["duration"] + card_seconds))
    except Exception:
        new_dur = float(specs["duration"] + card_seconds)

    applied_meta = {
        "enabled": True,
        "config_hash": sig,
        "base_backup_path": str(base_backup),
        "final_size": new_st.st_size,
        "final_mtime": new_st.st_mtime,
        "card_seconds": round(card_seconds, 2),
        "total_duration_seconds": round(new_dur, 2),
        "recommended_project_id": assets["recommended_video"]["project_id"],
        "recommended_video_title": assets["recommended_video"]["title"],
        "channel_handle": assets["channel"]["handle"],
        "applied_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    with project.lock:
        project.data.outputs["end_message_applied"] = applied_meta
        project.data.total_duration_seconds = round(new_dur, 2)
        project.save()

    log.info(
        "Appended styled end message (%.2fs) to final video for '%s' (total=%.2fs, rec='%s')",
        card_seconds, project.id, new_dur, assets["recommended_video"]["title"],
    )
    return {
        "applied": True,
        "cached": False,
        "final_path": str(final_mp4),
        **applied_meta,
    }
