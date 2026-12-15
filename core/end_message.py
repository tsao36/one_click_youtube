"""End message scene configuration, typography, phrase splitting, and TTS synthesis."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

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
from rendering.ffmpeg_utils import duration as media_duration

END_MESSAGE_SCENE_ID = 20000
END_MESSAGE_AUDIO_REL = "audio/end_message.wav"
END_MESSAGE_META_REL = "audio/end_message_meta.json"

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
    text_color = sanitize_hex_color(src.get("text_color"), "#111111")
    bg_color = sanitize_hex_color(src.get("bg_color"), "#FFFFFF")
    try:
        font_size = int(src.get("font_size", 54))
    except (TypeError, ValueError):
        font_size = 54
    font_size = max(24, min(120, font_size))
    return {
        "enabled": enabled,
        "text": text,
        "font": font,
        "text_color": text_color,
        "bg_color": bg_color,
        "font_size": font_size,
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

    # 2. Check explicit project voice_profile
    if not chosen_name:
        explicit = data_settings.get("voice_profile") or cfg.get("voice_profile")
        if explicit and explicit not in _PROVIDER_NAMES and (not vp_names or explicit in vp_names):
            chosen_name = str(explicit)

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
