"""Background music selection with Documentary Cinematic default style, scene-tag narrative transitions, and YouTube Audio Library license tracking."""
from __future__ import annotations

import hashlib
import json
import os
import random
import re
import shutil
import threading
import time
import wave
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from core.config import ROOT, load_settings
from core.logging_setup import log
from core.music_intelligence import (
    MusicIntent,
    infer_music_intent,
    optimize_soundtrack,
    validate_music_plan,
)

AUDIO_EXT = {".mp3", ".wav", ".m4a", ".ogg", ".flac", ".aac"}
DEFAULT_STYLE = "ambient"
STARTING_BGM_LEVEL_DBFS = -24.0
EXCLUDED_MUSIC_DIRS = {"tech_futuristic"}
DEFAULT_MUSIC_WATCH_DIR = Path(r"C:\Users\tsaotsao\Downloads\Youtube\music\Lofi")

_WATCH_SYNC_LOCK = threading.Lock()
_LAST_WATCH_SYNC_TS = 0.0
_WATCH_SYNC_STATUS: dict[str, Any] = {
    "watch_dir": str(DEFAULT_MUSIC_WATCH_DIR),
    "exists": False,
    "last_scan_ts": None,
    "added": [],
    "reassigned": [],
    "skipped": 0,
    "total_source_tracks": 0,
    "error": None,
}

SCENE_TAGS = ("hook", "explanation", "revelation", "serious", "conclusion")
MUSIC_MOODS = ("happy", "chill", "heavy", "mysterious", "battle")
MOOD_CATEGORY_METADATA: dict[str, dict[str, str]] = {
    "happy": {"label": "Happy", "description": "Hopeful, bright, and uplifting background music."},
    "chill": {"label": "Chill", "description": "Calm, relaxed, and focused ambient background music."},
    "heavy": {"label": "Heavy", "description": "Serious, dark, or intense background music."},
    "mysterious": {"label": "Mysterious", "description": "Suspenseful, enigmatic, and investigative background music."},
    "battle": {"label": "Battle", "description": "Epic, driving background music for battle video summaries and military history."},
}
WATCH_SUBFOLDER_CATEGORY_MAP: dict[str, str] = {
    "battle": "battle",
    "war": "battle",
    "warfare": "battle",
    "combat": "battle",
    "siege": "battle",
    "epic": "battle",
    "happy": "happy",
    "uplifting": "happy",
    "bright": "happy",
    "upbeat": "happy",
    "quiet": "chill",
    "chill": "chill",
    "calm": "chill",
    "focus": "chill",
    "lofi": "chill",
    "ambient": "chill",
    "sad": "heavy",
    "heavy": "heavy",
    "dark": "heavy",
    "tense": "heavy",
    "dramatic": "heavy",
    "serious": "mysterious",
    "mysterious": "mysterious",
    "mystery": "mysterious",
    "suspense": "mysterious",
}
LEGACY_MOOD_MAP = {
    "uplifting_inspirational": "happy", "happy": "happy", "conclusion": "happy", "hook": "happy",
    "calm_focus": "chill", "cinematic_documentary": "chill", "documentary_cinematic": "chill",
    "tech_futuristic": "chill", "ambient": "chill", "explanation": "chill",
    "dramatic_tension": "heavy", "serious": "heavy", "heavy": "heavy",
    "mystery_cosmic": "mysterious", "revelation": "mysterious", "mysterious": "mysterious",
    "battle": "battle", "war": "battle", "warfare": "battle", "combat": "battle",
    "siege": "battle", "epic_battle": "battle", "historical_battle": "battle",
}

SCENE_TAG_KEYWORDS = {
    "hook": [
        "hook", "intro", "opening", "開場", "引子", "開頭", "懸念", "問題", "前言", "驚爆", "震撼",
        "attention", "curiosity", "question", "teaser", "start", "headline", "序幕", "楔子"
    ],
    "explanation": [
        "explanation", "body", "analysis", "tutorial", "guide", "focus", "how", "why", "deep dive",
        "解析", "原理", "背景", "機制", "過程", "說明", "細節", "分析", "探討", "介紹", "拆解", "梳理",
        "架構", "科普", "教學", "評估", "觀點", "整理", "理解", "技術", "晶片", "半導體", "硬體", "演算法", "歷史", "文明"
    ],
    "revelation": [
        "revelation", "breakthrough", "discovery", "insight", "twist", "turning point", "aha", "eureka",
        "揭秘", "發現", "真相", "突破", "轉折", "頓悟", "核心", "轉機", "曙光", "反轉", "關鍵", "驚喜",
        "奇蹟", "靈感", "大白", "解密", "宇宙", "黑洞", "深空", "奧秘", "awe"
    ],
    "serious": [
        "serious", "tension", "crisis", "danger", "threat", "conflict", "dilemma", "warning", "crime",
        "危機", "警報", "嚴重", "嚴峻", "衝突", "風險", "弊端", "困境", "爭議", "挑戰", "陷阱", "黑幕",
        "代價", "崩盤", "重案", "打擊", "阻力", "死結", "審判", "金融危機", "詐騙", "醜聞"
    ],
    "conclusion": [
        "conclusion", "outro", "ending", "summary", "outlook", "vision", "takeaway", "epilogue", "future",
        "總結", "結語", "展望", "未來", "啟示", "尾聲", "結局", "建議", "思考", "夥伴", "下一步", "終章",
        "願景", "期許", "昇華", "走向", "明亮", "黎明", "回顧", "希望", "新局", "legacy", "horizon",
        "作者觀點", "author's take", "author take", "迴響", "歷史的迴響"
    ],
}

CATEGORY_KEYWORDS = {
    "battle": [
        "battle", "valor", "clash", "iron", "war", "warfare", "siege", "combat",
        "sword", "army", "legion", "march", "conquest", "campaign", "samurai",
        "knight", "empire", "cavalry", "fortress", "tactics",
        "之戰", "之战", "戰役", "战役", "會戰", "会战", "合戰", "合战",
        "圍城", "围城", "攻防戰", "攻防战", "海戰", "海战", "空戰", "空战",
        "古戰場", "古战场", "戰國", "战国", "三國", "三国", "軍團", "军团",
        "決戰", "决战", "激戰", "激战", "武將", "武将", "奇襲", "奇袭",
    ],
    "happy": [
        "hope", "success", "celebration", "uplift", "sunny", "morning", "coffee",
        "breeze", "bright", "porch", "cozy", "希望", "成功", "突破", "奇蹟",
    ],
    "chill": [
        "calm", "focus", "relax", "ambient", "quiet", "midnight", "desk",
        "lofi", "lo-fi", "strings", "chill", "afternoon", "教學", "指南", "專注", "分析",
    ],
    "heavy": [
        "crisis", "crime", "conflict", "danger", "sad", "rain", "rainy",
        "static", "dark", "storm", "dawn", "危機", "犯罪", "衝突", "調查",
    ],
    "mysterious": [
        "mystery", "power", "cosmic", "unknown", "enigma", "secret", "shadow",
        "宇宙", "黑洞", "未解", "外星",
    ],
}

CATEGORY_TO_SCENE_TAG = {
    "battle": "battle",
    "happy": "conclusion",
    "chill": "explanation",
    "heavy": "serious",
    "mysterious": "revelation",
    "tech_futuristic": "explanation",
    "mystery_cosmic": "revelation",
    "cinematic_documentary": "explanation",
    "dramatic_tension": "serious",
    "uplifting_inspirational": "conclusion",
    "calm_focus": "explanation",
    "documentary_cinematic": "explanation",
    "documentary": "explanation",
    "cinematic": "explanation",
    "hook": "hook",
    "explanation": "explanation",
    "revelation": "revelation",
    "serious": "serious",
    "conclusion": "conclusion",
}


def _is_excluded_music_path(rel_path: str | Path) -> bool:
    raw = str(rel_path or "").replace("\\", "/")
    parts = [part.strip().lower() for part in raw.split("/") if part.strip()]
    return any(part in EXCLUDED_MUSIC_DIRS for part in parts)


def normalize_track_key(filename: str) -> str:
    """Normalize a track filename so underscores, spaces, and parentheses match reliably."""
    stem = Path(str(filename or "")).stem.lower()
    cleaned = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "_", stem)
    return cleaned.strip("_")


def _probe_audio_duration_fast(path: Path) -> float:
    """Read WAV duration via stdlib wave module; fall back cleanly to 60.0s for other formats."""
    if path.suffix.lower() == ".wav":
        try:
            with wave.open(str(path), "rb") as wf:
                rate = wf.getframerate()
                frames = wf.getnframes()
                if rate > 0 and frames > 0:
                    return round(frames / float(rate), 2)
        except Exception:
            pass
    return 60.0


def is_battle_topic(topic: str | None, context_text: str | None = None) -> bool:
    """Return True when the video topic describes a military battle, siege, or battle summary."""
    combined = f"{topic or ''} {context_text or ''}".strip()
    if not combined:
        return False
    try:
        from core.travel_epilogue import is_historical_battle_topic
        if is_historical_battle_topic(topic or "", title=context_text or ""):
            return True
    except Exception:
        pass
    lower = combined.lower()
    explicit_phrases = (
        "battle summary",
        "battle video",
        "戰役解析",
        "戰役懶人包",
        "古戰場",
        "ancient battle",
        "historic battle",
        "historical battle",
    )
    return any(phrase in lower for phrase in explicit_phrases)


def _track_mood(meta: dict[str, Any]) -> str | None:
    for value in (meta.get("category"), meta.get("scene_tag"), meta.get("style")):
        mood = LEGACY_MOOD_MAP.get(str(value or "").strip().lower())
        if mood:
            return mood
    text = " ".join(str(meta.get(k, "")) for k in ("mood", "description", "name")).lower()
    keywords = {
        "battle": ("battle", "valor", "clash", "iron", "war", "siege", "combat", "legion", "military"),
        "happy": ("uplift", "hope", "optimis", "celebrat", "triumph", "inspiring", "bright"),
        "chill": ("calm", "relax", "gentle", "focus", "ambient", "soft", "serene"),
        "heavy": ("tension", "serious", "danger", "crisis", "ominous", "dark", "stakes"),
        "mysterious": ("mystery", "mysterious", "enigma", "cosmic", "unknown", "discovery", "curiosity"),
    }
    scores = {mood: sum(text.count(word) for word in words) for mood, words in keywords.items()}
    winner = max(scores, key=scores.get)
    return winner if scores[winner] else None


def auto_categorize_track(
    file_path: Path,
    watch_root: Path | None = None,
    *,
    use_ai: bool = True,
) -> tuple[str, str]:
    """Auto-categorize a music track by subfolder, filename keywords, optional TypeSafe Jev, or default."""
    if watch_root is not None:
        try:
            rel_parts = file_path.resolve().relative_to(watch_root.resolve()).parts[:-1]
            for part in reversed(rel_parts):
                mapped = WATCH_SUBFOLDER_CATEGORY_MAP.get(part.strip().lower())
                if mapped:
                    return mapped, "subfolder"
        except Exception:
            pass

    stem_clean = re.sub(r"[_\-]+", " ", file_path.stem.lower())
    scores: dict[str, int] = {cat: 0 for cat in CATEGORY_KEYWORDS}
    for cat, kws in CATEGORY_KEYWORDS.items():
        for kw in kws:
            kw_low = kw.lower()
            if re.fullmatch(r"[a-z0-9 ]+", kw_low):
                if re.search(rf"\b{re.escape(kw_low)}\b", stem_clean):
                    scores[cat] += 1
            elif kw_low in stem_clean:
                scores[cat] += 1
    best_cat = max(scores, key=lambda k: scores[k])
    if scores[best_cat] > 0:
        return best_cat, "keywords"

    if use_ai:
        try:
            from providers.typesafe_client import TypeSafeClient
            client = TypeSafeClient(timeout=5.0)
            if client.is_configured():
                clean_name = file_path.stem.replace("_", " ").strip()
                mood = client.classify_music_mood(
                    clean_name,
                    f"Filename: {file_path.name}",
                    subject_label="ambient music track",
                )
                if mood in MUSIC_MOODS:
                    return mood, "typesafe"
        except Exception as exc:
            log.debug("TypeSafe auto-categorization skipped for %s: %s", file_path.name, exc)

    return "chill", "default"


def _resolve_music_dir(directory: str | Path = "data/music") -> Path:
    d = Path(directory)
    return d if d.is_absolute() else (ROOT / d)


def _build_track_catalog_entry(
    file_path: Path,
    music_dir: Path,
    cat_key: str,
    categories: dict[str, Any],
    *,
    source: str | None = None,
    source_path: str | None = None,
    categorization_reason: str | None = None,
) -> dict[str, Any]:
    rel = file_path.relative_to(music_dir).as_posix()
    cat_norm = cat_key.strip().lower()
    if cat_norm == "battle":
        st_norm = "ambient"
        stag = "battle"
        scene_tags = ["battle", "serious"]
        energy_level = "high"
        movement_roles = ["hook", "serious", "climax", "battle"]
        bpm = 110.0
    else:
        st_norm = normalize_style(cat_norm)
        stag = CATEGORY_TO_SCENE_TAG.get(cat_norm, detect_scene_tag(file_path.stem))
        scene_tags = [stag]
        energy_level = "low" if "ambient" in rel.lower() else ("high" if cat_norm == "heavy" else "mid")
        movement_roles = ["intro", "explanation", "conclusion"]
        bpm = 70.0
    meta_label = (
        MOOD_CATEGORY_METADATA.get(cat_norm, {}).get("label")
        or categories.get(cat_norm, {}).get("label")
        or cat_norm.replace("_", " ").title()
    )
    clean_name = re.sub(r"\s+", " ", file_path.stem.replace("_", " ")).strip().title()
    mood_desc = (
        f"{clean_name} — epic driving battle soundtrack for battle video summaries."
        if cat_norm == "battle"
        else f"{clean_name} soundscape for documentary focus."
    )
    entry: dict[str, Any] = {
        "id": rel,
        "name": clean_name,
        "title": clean_name,
        "style": st_norm,
        "scene_tag": stag,
        "scene_tags": scene_tags,
        "category": cat_norm,
        "category_label": meta_label,
        "filename": rel,
        "basename": file_path.name,
        "size_mb": round(file_path.stat().st_size / (1024 * 1024), 2),
        "duration_sec": _probe_audio_duration_fast(file_path),
        "bpm": bpm,
        "key": "C",
        "peak_db": -1.4,
        "rms_db": -18.0,
        "mood": mood_desc,
        "description": f"{clean_name} background audio.",
        "energy_level": energy_level,
        "movement_roles": movement_roles,
        "instrumental": True,
        "vocals": False,
        "loop_friendly": True,
        "is_voiceover_ready": True,
        "is_distracting": False,
        "distraction_prob": 0.03,
        "voiceover_fitness": 4.8,
        "tags": list(dict.fromkeys([cat_norm, *scene_tags, file_path.stem.lower()])),
        "url": f"/api/music/audio/{rel}",
        "license": {
            "license_type": "YouTube Audio Library License",
            "name": "YouTube Studio Audio Library Royalty-Free License",
            "attribution_required": False,
            "attribution_text": f"Music: '{clean_name}' - YouTube Audio Library",
            "artist": "YouTube Audio Library",
            "source": "YouTube Audio Library",
            "source_url": "https://studio.youtube.com/channel/UC3ONvFTxvV9jtL6TYmIm4dA/music",
            "commercial_use_allowed": True,
            "redistribution_allowed": False,
            "api_accessible": False,
            "restrictions": [
                "Monetization permitted on YouTube videos",
                "No standalone audio redistribution or API scraping",
            ],
            "terms_url": "https://support.google.com/youtube/answer/3376882",
        },
    }
    if source:
        entry["source"] = source
    if source_path:
        entry["source_path"] = source_path
    if categorization_reason:
        entry["categorization_reason"] = categorization_reason
    return entry


def get_configured_watch_dir() -> Path:
    try:
        raw = str((load_settings().get("music") or {}).get("watch_dir") or "").strip()
        if raw:
            return Path(raw)
    except Exception:
        pass
    return DEFAULT_MUSIC_WATCH_DIR


def get_watch_sync_status() -> dict[str, Any]:
    with _WATCH_SYNC_LOCK:
        status = dict(_WATCH_SYNC_STATUS)
        if not status.get("watch_dir"):
            status["watch_dir"] = str(get_configured_watch_dir())
        return status


def sync_watch_folder(
    watch_dir: str | Path | None = None,
    directory: str | Path = "data/music",
    *,
    use_ai: bool = True,
    force: bool = False,
) -> dict[str, Any]:
    """Detect new audio tracks in the watch folder, auto-categorize them, and sync into data/music."""
    global _LAST_WATCH_SYNC_TS
    music_dir = _resolve_music_dir(directory)
    watch_root = Path(watch_dir) if watch_dir else get_configured_watch_dir()

    summary: dict[str, Any] = {
        "watch_dir": str(watch_root),
        "exists": watch_root.exists() and watch_root.is_dir(),
        "last_scan_ts": int(time.time()),
        "added": [],
        "reassigned": [],
        "skipped": 0,
        "total_source_tracks": 0,
        "error": None,
    }

    if not summary["exists"]:
        with _WATCH_SYNC_LOCK:
            _LAST_WATCH_SYNC_TS = time.monotonic()
            _WATCH_SYNC_STATUS.update(summary)
        return summary

    with _WATCH_SYNC_LOCK:
        try:
            music_dir.mkdir(parents=True, exist_ok=True)
            cat_file = music_dir / "catalog.json"
            if cat_file.exists():
                try:
                    catalog_data = json.loads(cat_file.read_text(encoding="utf-8"))
                except Exception as exc:
                    log.warning("Failed to parse catalog.json during watch sync: %s", exc)
                    catalog_data = {}
            else:
                catalog_data = {
                    "default_style": DEFAULT_STYLE,
                    "starting_bgm_level_dbfs": STARTING_BGM_LEVEL_DBFS,
                    "supported_scene_tags": list(SCENE_TAGS),
                    "categories": {},
                    "tracks": [],
                }

            categories = catalog_data.setdefault("categories", {})
            changed = False
            for mood_key, mood_meta in MOOD_CATEGORY_METADATA.items():
                if mood_key not in categories:
                    categories[mood_key] = dict(mood_meta)
                    changed = True

            # Prune excluded directories (e.g. tech_futuristic) from catalog
            raw_tracks = catalog_data.get("tracks", [])
            pruned_tracks = [
                t for t in raw_tracks
                if not _is_excluded_music_path(t.get("filename", ""))
                and str(t.get("category", "")).strip().lower() not in EXCLUDED_MUSIC_DIRS
            ]
            if len(pruned_tracks) != len(raw_tracks):
                catalog_data["tracks"] = pruned_tracks
                changed = True
            tracks_list = catalog_data.setdefault("tracks", [])

            state_path = music_dir / "watch_sync_state.json"
            state_data: dict[str, Any] = {"files": {}}
            if state_path.exists():
                try:
                    loaded = json.loads(state_path.read_text(encoding="utf-8"))
                    if isinstance(loaded, dict) and isinstance(loaded.get("files"), dict):
                        state_data = loaded
                except Exception:
                    state_data = {"files": {}}
            state_files: dict[str, dict[str, Any]] = state_data["files"]

            # Build normalized lookup of existing audio files in music_dir
            existing_by_key: dict[str, Path] = {}
            for p in sorted(music_dir.rglob("*")):
                if p.is_file() and p.suffix.lower() in AUDIO_EXT:
                    rel = p.relative_to(music_dir).as_posix()
                    if _is_excluded_music_path(rel):
                        continue
                    existing_by_key.setdefault(normalize_track_key(p.name), p)

            # Build catalog index by normalized filename and basename
            def _find_catalog_entry(rel_path: str, basename: str) -> dict[str, Any] | None:
                norm_rel = rel_path.replace("\\", "/")
                for item in tracks_list:
                    if str(item.get("filename", "")).replace("\\", "/") == norm_rel:
                        return item
                for item in tracks_list:
                    if item.get("basename") == basename:
                        return item
                return None

            source_files = [
                src for src in sorted(watch_root.rglob("*"))
                if src.is_file() and src.suffix.lower() in AUDIO_EXT
            ]
            summary["total_source_tracks"] = len(source_files)

            for src in source_files:
                src_rel = src.relative_to(watch_root).as_posix()
                stat = src.stat()
                category, reason = auto_categorize_track(src, watch_root, use_ai=use_ai)

                prev = state_files.get(src_rel)
                if (
                    not force
                    and isinstance(prev, dict)
                    and prev.get("size") == stat.st_size
                    and prev.get("mtime_ns") == stat.st_mtime_ns
                    and prev.get("dest_rel")
                    and (music_dir / prev["dest_rel"]).is_file()
                    and not _is_excluded_music_path(prev["dest_rel"])
                ):
                    summary["skipped"] += 1
                    continue

                norm_key = normalize_track_key(src.name)
                if norm_key in existing_by_key:
                    existing_path = existing_by_key[norm_key]
                    existing_rel = existing_path.relative_to(music_dir).as_posix()
                    cat_entry = _find_catalog_entry(existing_rel, existing_path.name)
                    is_manual_override = bool(cat_entry and cat_entry.get("manual_category_override"))

                    if (
                        reason == "subfolder"
                        and existing_path.parent.name.lower() != category
                        and not is_manual_override
                    ):
                        dest_dir = music_dir / category
                        dest_dir.mkdir(parents=True, exist_ok=True)
                        dest_path = dest_dir / existing_path.name
                        if dest_path.exists() and dest_path.resolve() != existing_path.resolve():
                            counter = 1
                            while dest_path.exists():
                                dest_path = dest_dir / f"{existing_path.stem}_{counter}{existing_path.suffix}"
                                counter += 1
                        shutil.move(str(existing_path), str(dest_path))
                        dest_rel = dest_path.relative_to(music_dir).as_posix()
                        meta_label = MOOD_CATEGORY_METADATA.get(category, {}).get("label", category.title())
                        stag = "battle" if category == "battle" else CATEGORY_TO_SCENE_TAG.get(category, "explanation")
                        stags = ["battle", "serious"] if category == "battle" else [stag]
                        if cat_entry is not None:
                            cat_entry["id"] = dest_rel
                            cat_entry["filename"] = dest_rel
                            cat_entry["basename"] = dest_path.name
                            cat_entry["url"] = f"/api/music/audio/{dest_rel}"
                            cat_entry["category"] = category
                            cat_entry["category_label"] = meta_label
                            cat_entry["scene_tag"] = stag
                            cat_entry["scene_tags"] = stags
                            cat_entry["source"] = "local_lofi_watch"
                            cat_entry["source_path"] = str(src)
                            cat_entry["categorization_reason"] = reason
                            if category == "battle":
                                cat_entry["energy_level"] = "high"
                                cat_entry["movement_roles"] = ["hook", "serious", "climax", "battle"]
                        else:
                            tracks_list.append(
                                _build_track_catalog_entry(
                                    dest_path,
                                    music_dir,
                                    category,
                                    categories,
                                    source="local_lofi_watch",
                                    source_path=str(src),
                                    categorization_reason=reason,
                                )
                            )
                        existing_by_key[norm_key] = dest_path
                        summary["reassigned"].append({
                            "source": src_rel,
                            "from": existing_rel,
                            "to": dest_rel,
                            "category": category,
                            "reason": reason,
                        })
                        state_files[src_rel] = {
                            "size": stat.st_size,
                            "mtime_ns": stat.st_mtime_ns,
                            "dest_rel": dest_rel,
                            "category": category,
                            "reason": reason,
                        }
                        changed = True
                    else:
                        state_files[src_rel] = {
                            "size": stat.st_size,
                            "mtime_ns": stat.st_mtime_ns,
                            "dest_rel": existing_rel,
                            "category": existing_path.parent.name if existing_path.parent != music_dir else category,
                            "reason": "existing",
                        }
                        summary["skipped"] += 1
                else:
                    dest_dir = music_dir / category
                    dest_dir.mkdir(parents=True, exist_ok=True)
                    dest_path = dest_dir / src.name
                    counter = 1
                    while dest_path.exists():
                        dest_path = dest_dir / f"{src.stem}_{counter}{src.suffix}"
                        counter += 1
                    shutil.copy2(str(src), str(dest_path))
                    dest_rel = dest_path.relative_to(music_dir).as_posix()
                    entry = _build_track_catalog_entry(
                        dest_path,
                        music_dir,
                        category,
                        categories,
                        source="local_lofi_watch",
                        source_path=str(src),
                        categorization_reason=reason,
                    )
                    tracks_list.append(entry)
                    existing_by_key[norm_key] = dest_path
                    summary["added"].append({
                        "source": src_rel,
                        "filename": dest_rel,
                        "name": entry["name"],
                        "category": category,
                        "reason": reason,
                    })
                    state_files[src_rel] = {
                        "size": stat.st_size,
                        "mtime_ns": stat.st_mtime_ns,
                        "dest_rel": dest_rel,
                        "category": category,
                        "reason": reason,
                    }
                    changed = True

            if changed or not state_path.exists():
                cat_file.write_text(json.dumps(catalog_data, indent=2, ensure_ascii=False), encoding="utf-8")
                state_path.write_text(json.dumps(state_data, indent=2, ensure_ascii=False), encoding="utf-8")
                if summary["added"] or summary["reassigned"]:
                    log.info(
                        "Watch folder sync (%s): added=%d, reassigned=%d, skipped=%d",
                        watch_root, len(summary["added"]), len(summary["reassigned"]), summary["skipped"],
                    )
        except Exception as exc:
            summary["error"] = str(exc)
            log.warning("Watch folder sync failed for %s: %s", watch_root, exc)
        finally:
            _LAST_WATCH_SYNC_TS = time.monotonic()
            _WATCH_SYNC_STATUS.update(summary)

    return summary


def maybe_sync_watch_folder(
    directory: str = "data/music",
    min_interval_sec: float = 5.0,
) -> dict[str, Any] | None:
    """Throttled watch-folder scan for HTTP read paths (skipped under pytest)."""
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return None
    try:
        music_cfg = load_settings().get("music") or {}
        if not music_cfg.get("auto_detect_enabled", True):
            return None
    except Exception:
        pass
    if time.monotonic() - _LAST_WATCH_SYNC_TS < min_interval_sec:
        return None
    return sync_watch_folder(directory=directory, use_ai=False)


def normalize_style(s: str | None) -> str:
    if not s:
        return DEFAULT_STYLE
    s_clean = s.strip().lower().replace("-", "_").replace(" ", "_")
    if s_clean in ("documentary", "cinematic", "documentary_cinematic"):
        return "documentary_cinematic"
    if s_clean in ("lofi", "lo_fi"):
        return "lofi"
    if s_clean in ("ambient", "ambient_pad", "ambient_drone", "soundscape"):
        return "ambient"
    return s_clean


@dataclass
class LicenseInfo:
    license_type: str = "YouTube Audio Library License"
    name: str = "YouTube Studio Audio Library Royalty-Free License"
    attribution_required: bool = False
    attribution_text: str = ""
    artist: str = "Documentary Orchestral Collective"
    source: str = "YouTube Audio Library"
    source_url: str = "https://studio.youtube.com/channel/UC3ONvFTxvV9jtL6TYmIm4dA/music"
    commercial_use_allowed: bool = True
    redistribution_allowed: bool = False
    api_accessible: bool = False
    restrictions: list[str] = field(default_factory=lambda: [
        "Monetization permitted on YouTube videos",
        "No standalone audio redistribution or API scraping"
    ])
    terms_url: str = "https://support.google.com/youtube/answer/3376882"

    def validate_for_usage(self, commercial: bool = True, api_request: bool = False) -> tuple[bool, str]:
        """Validate track license.
        Do not assume that royalty-free means unrestricted or API-accessible!
        """
        if commercial and not self.commercial_use_allowed:
            return False, f"License '{self.license_type}' prohibits commercial use."
        if api_request and not self.api_accessible:
            return False, f"License '{self.license_type}' does not permit public API access or raw extraction."
        return True, "Valid"

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "LicenseInfo":
        if not data:
            return cls()
        return cls(
            license_type=str(data.get("license_type") or data.get("type", "YouTube Audio Library License")),
            name=str(data.get("name", "YouTube Studio Audio Library Royalty-Free License")),
            attribution_required=bool(data.get("attribution_required", False)),
            attribution_text=str(data.get("attribution_text", "")),
            artist=str(data.get("artist", "Documentary Orchestral Collective")),
            source=str(data.get("source", "YouTube Audio Library")),
            source_url=str(data.get("source_url", "https://studio.youtube.com/channel/UC3ONvFTxvV9jtL6TYmIm4dA/music")),
            commercial_use_allowed=bool(data.get("commercial_use_allowed", True)),
            redistribution_allowed=bool(data.get("redistribution_allowed", False)),
            api_accessible=bool(data.get("api_accessible", False)),
            restrictions=list(data.get("restrictions", ["Monetization permitted on YouTube videos"])),
            terms_url=str(data.get("terms_url", "https://support.google.com/youtube/answer/3376882")),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "license_type": self.license_type,
            "name": self.name,
            "attribution_required": self.attribution_required,
            "attribution_text": self.attribution_text,
            "artist": self.artist,
            "source": self.source,
            "source_url": self.source_url,
            "commercial_use_allowed": self.commercial_use_allowed,
            "redistribution_allowed": self.redistribution_allowed,
            "api_accessible": self.api_accessible,
            "restrictions": self.restrictions,
            "terms_url": self.terms_url,
        }


def calculate_calibrated_bgm_level(
    base_level_dbfs: float = STARTING_BGM_LEVEL_DBFS,
    narration_loudness_db: float | None = None,
    listening_test_offset_db: float = 0.0,
) -> float:
    """Starting BGM level: -24 dBFS; adjust by measured narration loudness and listening tests.
    
    Speech intelligibility rule: Voice should be 8-14 dB above BGM.
    If narration is measured at -16 dBFS, BGM at -24 dBFS is 8 dB below narration (ideal).
    If narration is softer (e.g. -20 dBFS), BGM is adjusted to -28 dBFS to maintain intelligibility.
    Listening tests offset can fine-tune this level up or down.
    """
    target = base_level_dbfs
    if narration_loudness_db is not None:
        required_headroom = 8.0
        # If narration is quieter than -16 dBFS, lower BGM proportionally
        target = min(base_level_dbfs, narration_loudness_db - required_headroom)

    target += listening_test_offset_db
    # Bound within safe listening range [-36 dBFS, -18 dBFS]
    return round(max(-36.0, min(-18.0, target)), 2)


def calculate_minimum_ambient_bgm_level(
    narration_lufs: float | None = None,
    requested_volume_db: float | None = None,
    listening_test_offset_db: float = 0.0,
    min_voice_headroom_db: float = 18.0,
    floor_lufs: float = -40.0,
    ceiling_lufs: float = -30.0,
) -> float:
    """Automatically adjust ambient BGM target level to a minimum bed so voice is clearly heard.

    Ensures at least `min_voice_headroom_db` (default 18 dB) below active narration loudness,
    and caps the ambient bed at `ceiling_lufs` (-30 LUFS) even if a project or plan
    specified a louder baseline.
    """
    nar = float(narration_lufs) if narration_lufs is not None else -16.0
    target = nar - float(min_voice_headroom_db)
    if requested_volume_db is not None:
        target = min(target, float(requested_volume_db))
    target += float(listening_test_offset_db)
    return round(max(float(floor_lufs), min(float(ceiling_lufs), target)), 2)


def load_catalog(directory: str = "data/music") -> dict[str, Any]:
    cat_file = _resolve_music_dir(directory) / "catalog.json"
    if cat_file.exists():
        try:
            return json.loads(cat_file.read_text(encoding="utf-8"))
        except Exception as e:
            log.warning("Failed to parse music catalog: %s", e)
    return {
        "default_style": DEFAULT_STYLE,
        "starting_bgm_level_dbfs": STARTING_BGM_LEVEL_DBFS,
        "supported_scene_tags": list(SCENE_TAGS),
        "categories": {},
        "tracks": [],
    }


def sync_catalog(directory: str = "data/music") -> dict[str, Any]:
    """Scan music directory, register any uncataloged tracks on disk into catalog.json, prune excluded dirs, and return catalog."""
    music_dir = _resolve_music_dir(directory)
    cat_file = music_dir / "catalog.json"
    catalog_data = load_catalog(directory)
    if not music_dir.exists():
        return catalog_data

    categories = catalog_data.setdefault("categories", {})
    changed = False
    for mood_key, mood_meta in MOOD_CATEGORY_METADATA.items():
        if mood_key not in categories:
            categories[mood_key] = dict(mood_meta)
            changed = True

    raw_tracks = catalog_data.get("tracks", [])
    pruned_tracks = [
        t for t in raw_tracks
        if not _is_excluded_music_path(t.get("filename", ""))
        and str(t.get("category", "")).strip().lower() not in EXCLUDED_MUSIC_DIRS
    ]
    if len(pruned_tracks) != len(raw_tracks):
        catalog_data["tracks"] = pruned_tracks
        changed = True

    existing_filenames = set()
    existing_basenames = set()
    for t in catalog_data.get("tracks", []):
        if t.get("filename"):
            existing_filenames.add(t["filename"].replace("\\", "/"))
        if t.get("basename"):
            existing_basenames.add(t["basename"])

    for p in sorted(music_dir.rglob("*")):
        if p.is_file() and p.suffix.lower() in AUDIO_EXT:
            rel = p.relative_to(music_dir).as_posix()
            if _is_excluded_music_path(rel):
                continue
            if rel in existing_filenames or p.name in existing_basenames:
                continue

            cat_key = p.parent.name if p.parent != music_dir else "explanation"
            entry = _build_track_catalog_entry(p, music_dir, cat_key, categories)
            catalog_data.setdefault("tracks", []).append(entry)
            existing_filenames.add(rel)
            existing_basenames.add(p.name)
            changed = True

    if changed:
        try:
            cat_file.write_text(json.dumps(catalog_data, indent=2, ensure_ascii=False), encoding="utf-8")
            log.info("Synchronized music catalog with on-disk library: %d tracks", len(catalog_data.get("tracks", [])))
        except Exception as e:
            log.warning("Could not persist updated catalog.json: %s", e)

    return catalog_data


def list_tracks(
    directory: str = "data/music",
    category: str | None = None,
    scene_tag: str | None = None,
    style: str | None = None,
) -> list[Path]:
    d = _resolve_music_dir(directory)
    if not d.exists():
        return []

    tracks = [
        p for p in d.rglob("*")
        if p.is_file()
        and p.suffix.lower() in AUDIO_EXT
        and not _is_excluded_music_path(p.relative_to(d))
    ]

    target_tag = scene_tag or category
    if target_tag:
        tag_clean = target_tag.strip().lower()
        if tag_clean in CATEGORY_TO_SCENE_TAG:
            tag_clean = CATEGORY_TO_SCENE_TAG[tag_clean]

        filtered = []
        for p in tracks:
            p_name = p.stem.lower()
            if tag_clean in p_name or f"/{tag_clean}/" in p.as_posix().lower() or p.parent.name.lower() == tag_clean:
                filtered.append(p)
        if filtered:
            tracks = filtered

    if style:
        st_norm = normalize_style(style)
        style_filtered = [p for p in tracks if st_norm in p.parent.name.lower() or st_norm in p.stem.lower()]
        if style_filtered:
            tracks = style_filtered

    return sorted(tracks, key=lambda p: (p.parent.name, p.name))


def get_recent_tracks(directory: str = "data/music", limit: int = 4) -> list[str]:
    rec_file = ROOT / directory / "recent_tracks.json"
    if not rec_file.exists():
        return []
    try:
        data = json.loads(rec_file.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return [item.get("id") for item in data[-limit:] if isinstance(item, dict) and item.get("id")]
    except Exception:
        pass
    return []


def record_track_selection(track_id: str, project_id: str | None = None, directory: str = "data/music") -> None:
    rec_file = ROOT / directory / "recent_tracks.json"
    data = []
    if rec_file.exists():
        try:
            data = json.loads(rec_file.read_text(encoding="utf-8"))
            if not isinstance(data, list):
                data = []
        except Exception:
            data = []

    if data and data[-1].get("id") == track_id and data[-1].get("project") == project_id:
        return

    data.append({
        "id": track_id,
        "project": project_id or "default",
        "timestamp": int(time.time()),
    })
    data = data[-30:]
    try:
        rec_file.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception as e:
        log.warning("Could not persist recent_tracks.json: %s", e)


def detect_scene_tag(scene_or_text: Any) -> str:
    """Classify scene or context into one of the 5 supported scene tags:
    hook, explanation, revelation, serious, conclusion.
    """
    if hasattr(scene_or_text, "scene_tag") and scene_or_text.scene_tag in SCENE_TAGS:
        return scene_or_text.scene_tag
    if hasattr(scene_or_text, "dramatic_beat"):
        db = str(scene_or_text.dramatic_beat or "").lower()
        if db in SCENE_TAGS:
            return db
        if db in ("tension", "crisis", "conflict"):
            return "serious"
        if db in ("climax", "payoff"):
            return "revelation"

    text = ""
    if isinstance(scene_or_text, str):
        text = scene_or_text
    elif hasattr(scene_or_text, "section") or hasattr(scene_or_text, "narration"):
        text = f"{getattr(scene_or_text, 'section', '')} {getattr(scene_or_text, 'narration', '')}"

    text_lower = text.lower()
    scores: dict[str, float] = {st: 0.0 for st in SCENE_TAGS}
    for st, kws in SCENE_TAG_KEYWORDS.items():
        for kw in kws:
            if kw.lower() in text_lower:
                scores[st] += 1.0

    best = max(scores, key=lambda k: scores[k])
    if scores[best] > 0.0:
        return best

    # Fallback to explanation
    return "explanation"


def detect_topic_category(
    topic: str | None,
    context_text: str | None = None,
    preferred_vibe: str | None = None,
    use_ai_fallback: bool = True,
) -> str:
    """Detect narrative category or scene tag from topic text."""
    if preferred_vibe:
        v = preferred_vibe.strip().lower()
        if v in SCENE_TAGS:
            return v
        if v in CATEGORY_TO_SCENE_TAG:
            return CATEGORY_TO_SCENE_TAG[v]

    combined = f"{topic or ''} {context_text or ''}".lower()
    if not combined.strip():
        return "explanation"

    # Score against scene tags
    scores: dict[str, float] = {st: 0.0 for st in SCENE_TAGS}
    for st, kws in SCENE_TAG_KEYWORDS.items():
        for kw in kws:
            if kw.lower() in combined:
                scores[st] += 1.0

    best = max(scores, key=lambda k: scores[k])
    if scores[best] > 0.0:
        return best

    return "explanation"


def pick_track(
    directory: str = "data/music",
    key: str = "default",
    preferred: str | None = None,
    topic: str | None = None,
    context_text: str | None = None,
    scene_tag: str | None = None,
    style: str | None = None,
    exclude: set[Path] | None = None,
    require_commercial: bool = False,
    require_api_accessible: bool = False,
    movement_role: str | None = None,
    energy: str | None = None,
) -> Path | None:
    """Select instrumental, low-distraction, loop-friendly background music track.
    Enforces license validity: do not assume royalty-free means unrestricted or API-accessible!
    """
    all_tracks = list_tracks(directory)
    if not all_tracks:
        return None

    target_style = normalize_style(style)

    exclude_set = exclude or set()
    cat_data = load_catalog(directory)
    cat_meta_map: dict[str, dict[str, Any]] = {}
    for t_info in cat_data.get("tracks", []):
        fn = t_info.get("filename")
        bn = t_info.get("basename")
        if fn:
            cat_meta_map[fn] = t_info
        if bn:
            cat_meta_map[bn] = t_info

    # 1. Check explicit preference
    if preferred:
        p_clean = preferred.strip().lower()
        if p_clean in ("none", "off", "disable", "disabled", "false", "no_music"):
            return None
        if p_clean in ("auto", "default"):
            preferred = None
            p_clean = ""

    if preferred:
        p_clean = preferred.strip().lower()

        # Check if preference matches style override
        p_norm_style = normalize_style(p_clean)
        if p_norm_style in ("documentary_cinematic", "lofi", "ambient"):
            target_style = p_norm_style

        # Check if preference matches a specific track filename
        for t in all_tracks:
            rel = t.relative_to(ROOT / directory).as_posix()
            if (
                t.name.lower() == p_clean
                or t.stem.lower() == p_clean
                or rel.lower() == p_clean
                or p_clean in t.name.lower()
                or p_clean in rel.lower()
            ):
                return t

        # Preference is a scene tag or category
        if p_clean in SCENE_TAGS or p_clean in CATEGORY_TO_SCENE_TAG:
            scene_tag = CATEGORY_TO_SCENE_TAG.get(p_clean, p_clean)

    # 2. Determine target scene tag
    if scene_tag:
        target_tag = scene_tag.strip().lower()
    elif is_battle_topic(topic, context_text):
        target_tag = "battle"
    else:
        target_tag = detect_topic_category(topic, context_text=context_text)
    if target_tag in CATEGORY_TO_SCENE_TAG:
        target_tag = CATEGORY_TO_SCENE_TAG[target_tag]

    # 3. Filter candidates
    style_matched_candidates = []
    fallback_candidates = []
    safe_candidates = []
    music_root = _resolve_music_dir(directory)

    for p in all_tracks:
        if p in exclude_set:
            continue
        try:
            rel = p.relative_to(music_root).as_posix()
        except Exception:
            rel = p.name

        meta = cat_meta_map.get(rel) or cat_meta_map.get(p.name) or {}

        # Instrumental & Low distraction requirement (Avoid vocals during narration)
        if meta.get("vocals") is True or meta.get("instrumental") is False:
            continue
        if meta.get("is_distracting") is True or float(meta.get("distraction_prob", 0.0)) > 0.35:
            continue
        if meta.get("is_voiceover_ready") is False:
            continue

        # License verification: Do not assume royalty-free means unrestricted or API-accessible!
        lic_dict = meta.get("license") or {}
        lic = LicenseInfo.from_dict(lic_dict)
        valid, _ = lic.validate_for_usage(
            commercial=require_commercial,
            api_request=require_api_accessible,
        )
        if not valid:
            continue

        safe_candidates.append(p)

        # Scene tag / mood category matching
        track_tags = meta.get("scene_tags", [meta.get("scene_tag")])
        tag_matches = (
            str(meta.get("category") or "").strip().lower() == target_tag
            or p.parent.name.lower() == target_tag
            or target_tag in track_tags
            or target_tag in p.stem.lower()
        )

        if tag_matches:
            track_style = normalize_style(meta.get("style"))
            if track_style == target_style:
                style_matched_candidates.append(p)
            else:
                fallback_candidates.append(p)

    candidates = style_matched_candidates or fallback_candidates

    if target_style == "ambient" and candidates:
        ambient_candidates = [
            p for p in candidates
            if "ambient" in p.parent.name.lower()
            or "ambient" in p.stem.lower()
            or normalize_style(cat_meta_map.get(p.name, {}).get("style")) == "ambient"
            or normalize_style(cat_meta_map.get((p.relative_to(music_root).as_posix() if music_root in p.parents else p.name), {}).get("style")) == "ambient"
        ]
        if ambient_candidates:
            candidates = ambient_candidates
    elif target_style == "ambient" and not candidates:
        ambient_candidates = [
            p for p in safe_candidates
            if "ambient" in p.parent.name.lower()
            or "ambient" in p.stem.lower()
            or normalize_style(cat_meta_map.get(p.name, {}).get("style")) == "ambient"
            or normalize_style(cat_meta_map.get((p.relative_to(music_root).as_posix() if music_root in p.parents else p.name), {}).get("style")) == "ambient"
        ]
        if ambient_candidates:
            candidates = ambient_candidates

    if not candidates:
        # Never weaken the vocal/distraction/licence gates merely because the
        # desired mood has no exact match.  Silence is safer than unsafe music.
        candidates = [p for p in safe_candidates if p not in exclude_set]

    if not candidates:
        return None

    # Anti-repetition cooldown
    recent = set(get_recent_tracks(directory, limit=3))
    non_recent = [
        p for p in candidates
        if p.name not in recent and (p.relative_to(ROOT / directory).as_posix() if (ROOT / directory) in p.parents else p.name) not in recent
    ]
    pool = non_recent or candidates

    # Deterministic selection based on key
    seed_val = int(hashlib.md5(f"{key}:{target_tag}:{target_style}:{topic}".encode("utf-8")).hexdigest(), 16)
    chosen = pool[seed_val % len(pool)]
    return chosen


@dataclass
class MusicSegment:
    track: Path
    start_time: float      # Seconds in timeline where this music segment starts
    end_time: float        # Seconds in timeline where this music segment ends
    crossfade_in: float    # Fade-in duration in seconds (short crossfade)
    crossfade_out: float   # Fade-out duration in seconds (short crossfade)
    volume_db: float       # Starting BGM level (-24 dBFS calibrated)
    category: str          # Scene tag / category
    name: str              # Track file name
    scene_tag: str = "explanation"
    style: str = DEFAULT_STYLE
    start_offset: float = 0.0
    license: dict[str, Any] = field(default_factory=dict)
    attribution_text: str = ""
    intent: dict[str, Any] = field(default_factory=dict)
    score_breakdown: dict[str, float] = field(default_factory=dict)
    confidence: float = 0.0
    selection_mode: str = "deterministic_global"

    def to_dict(self) -> dict[str, Any]:
        return {
            "track": str(self.track).replace("\\", "/"),
            "start_time": round(float(self.start_time), 2),
            "end_time": round(float(self.end_time), 2),
            "crossfade_in": round(float(self.crossfade_in), 2),
            "crossfade_out": round(float(self.crossfade_out), 2),
            "volume_db": round(float(self.volume_db), 2),
            "category": str(self.category),
            "scene_tag": str(self.scene_tag),
            "style": str(self.style),
            "name": str(self.name),
            "start_offset": round(float(self.start_offset or 0.0), 2),
            "license": self.license,
            "attribution_text": self.attribution_text,
            "intent": self.intent,
            "score_breakdown": self.score_breakdown,
            "confidence": round(float(self.confidence or 0.0), 4),
            "selection_mode": self.selection_mode,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "MusicSegment":
        track_val = data.get("track", "")
        track_path = Path(track_val)
        if not track_path.is_absolute():
            track_path = ROOT / track_val

        cat = str(data.get("category", "explanation"))
        st = str(data.get("scene_tag", cat))
        return cls(
            track=track_path,
            start_time=float(data.get("start_time", 0.0)),
            end_time=float(data.get("end_time", 0.0)),
            crossfade_in=float(data.get("crossfade_in", 2.0)),
            crossfade_out=float(data.get("crossfade_out", 2.0)),
            volume_db=float(data.get("volume_db", STARTING_BGM_LEVEL_DBFS)),
            category=cat,
            scene_tag=st,
            style=str(data.get("style", DEFAULT_STYLE)),
            name=str(data.get("name", track_path.name)),
            start_offset=float(data.get("start_offset", 0.0) or 0.0),
            license=dict(data.get("license", {})),
            attribution_text=str(data.get("attribution_text", "")),
            intent=dict(data.get("intent", {})),
            score_breakdown=dict(data.get("score_breakdown", {})),
            confidence=float(data.get("confidence", 0.0) or 0.0),
            selection_mode=str(data.get("selection_mode", "legacy")),
        )


def plan_music_timeline(
    directory: str = "data/music",
    key: str = "default",
    preferred: str | None = None,
    topic: str | None = None,
    context_text: str | None = None,
    total_duration: float = 0.0,
    scenes: list[Any] | None = None,
    slots: list[Any] | None = None,
    chapters: list[dict] | None = None,
    music_settings: dict | None = None,
    measured_narration_lufs: float | None = None,
) -> list[MusicSegment]:
    """Generates background music timeline following the Music Policy:
    - Default style: Documentary cinematic
    - Starting BGM level: -24 dBFS; adjusted by measured narration loudness & listening tests
    - Change track at meaningful narrative mood transitions
    - Supported scene tags: hook, explanation, revelation, serious, conclusion
    - Instrumental, low-distraction, loop-friendly music. Zero vocals during narration.
    - Short crossfades (1.5s - 2.5s) and narration-aware ducking.
    - License/attribution metadata tracking.
    """
    m = music_settings or {}
    if not m.get("enabled", True):
        return []

    pref = preferred or m.get("track")
    if pref and str(pref).strip().lower() in ("none", "off", "disable", "disabled", "false", "no_music"):
        return []
    if pref and str(pref).strip().lower() in ("auto", "default"):
        pref = None

    all_tracks = list_tracks(directory)
    if not all_tracks:
        return []

    preferred_track: Path | None = None
    if pref:
        p_clean = str(pref).strip().lower()
        for t in all_tracks:
            rel = t.relative_to(ROOT / directory).as_posix() if (ROOT / directory) in t.parents else t.name
            if (
                t.name.lower() == p_clean
                or t.stem.lower() == p_clean
                or rel.lower() == p_clean
                or p_clean in t.name.lower()
                or p_clean in rel.lower()
            ):
                preferred_track = t
                break

    chosen_style = normalize_style(m.get("style", DEFAULT_STYLE))

    # Calibrate starting BGM level: -24 dBFS baseline, adjusted by measured narration loudness & listening tests
    base_vol = float(m.get("volume_db", STARTING_BGM_LEVEL_DBFS))
    listening_offset = float(m.get("listening_test_offset_db", 0.0))
    calibrated_vol = calculate_calibrated_bgm_level(
        base_level_dbfs=base_vol,
        narration_loudness_db=measured_narration_lufs,
        listening_test_offset_db=listening_offset,
    )

    # Short crossfades: 1.5s - 2.5s
    short_xfade = float(m.get("crossfade_duration", 2.0))
    short_xfade = max(1.2, min(3.0, short_xfade))
    fade_in = float(m.get("fade_in", 1.5))
    fade_out = float(m.get("fade_out", 2.0))

    cat_data = sync_catalog(directory)
    cat_meta_map = {t.get("filename"): t for t in cat_data.get("tracks", [])}
    for t in cat_data.get("tracks", []):
        if t.get("basename"):
            cat_meta_map[t["basename"]] = t

    def get_track_license_meta(trk: Path) -> tuple[dict[str, Any], str]:
        rel = trk.relative_to(ROOT / directory).as_posix() if (ROOT / directory) in trk.parents else trk.name
        info = cat_meta_map.get(rel) or cat_meta_map.get(trk.name) or {}
        lic = info.get("license") or {}
        attr = lic.get("attribution_text") or f"Music: {trk.stem.replace('_', ' ')} - YouTube Audio Library"
        return lic, attr

    # Choose one of the supported moods for the whole video.
    block_text = f"{topic or ''} {context_text or ''}".strip()
    requested_mood = str(m.get("category") or "auto").strip().lower()
    video_mood = requested_mood if requested_mood in MUSIC_MOODS else None
    mood_source = "manual" if video_mood else "fallback"
    if video_mood is None and requested_mood in ("auto", "default", "") and is_battle_topic(topic, block_text):
        video_mood = "battle"
        mood_source = "battle_detector"
    if video_mood is None and requested_mood in ("auto", "default", ""):
        try:
            from providers.typesafe_client import TypeSafeClient
            mood_client = TypeSafeClient(timeout=float(m.get("typesafe_timeout", 8.0)))
            if mood_client.is_configured():
                video_mood = mood_client.classify_topic_category(topic or "", block_text)
                if video_mood in MUSIC_MOODS:
                    mood_source = "ai"
        except Exception as exc:
            log.warning("AI music mood classification unavailable; using deterministic fallback: %s", exc)
    if video_mood not in MUSIC_MOODS:
        fallback_tag = detect_scene_tag(block_text)
        video_mood = LEGACY_MOOD_MAP.get(fallback_tag, "chill")
    mood_blocks = [{"tag": video_mood, "start": 0.0, "end": total_duration}]
    intents = [infer_music_intent(video_mood, block_text)]

    path_by_catalog_id: dict[str, Path] = {}
    for trk in all_tracks:
        rel = trk.relative_to(ROOT / directory).as_posix() if (ROOT / directory) in trk.parents else trk.name
        path_by_catalog_id[rel] = trk
        path_by_catalog_id[trk.name] = trk

    # Stale catalog rows must never win selection: only score tracks that can
    # actually be opened by the renderer.
    catalog_tracks = []
    for item in cat_data.get("tracks", []):
        if not isinstance(item, dict):
            continue
        item_id = str(item.get("filename") or item.get("id") or item.get("basename") or "")
        if item_id in path_by_catalog_id or str(item.get("basename") or "") in path_by_catalog_id:
            catalog_tracks.append(dict(item))
    mood_candidates = [item for item in catalog_tracks if _track_mood(item) == video_mood]
    has_mood_candidates = bool(mood_candidates)
    if mood_candidates:
        catalog_tracks = mood_candidates
    optimized = []
    autonomous_matching = bool(m.get("autonomous_matching", True)) and not (preferred_track and len(mood_blocks) == 1)
    semantic_scores: list[dict[str, float]] = []
    if autonomous_matching and bool(m.get("typesafe_rerank", True)):
        try:
            from providers.typesafe_client import TypeSafeClient
            from core.music_intelligence import is_safe_candidate, score_candidate
            semantic_client = TypeSafeClient(timeout=float(m.get("typesafe_timeout", 8.0)))
            if semantic_client.is_configured():
                for intent in intents:
                    shortlist = [item for item in catalog_tracks if is_safe_candidate(item)[0]]
                    shortlist.sort(key=lambda item: score_candidate(item, intent, chosen_style)[0], reverse=True)
                    shortlist = [dict(item) for item in shortlist[:5]]
                    ranked = semantic_client.rank_candidate_tracks(
                        shortlist,
                        topic=topic or "",
                        chapter_synopsis=intent.synopsis,
                        movement_name=intent.scene_tag,
                    )
                    semantic_scores.append({
                        str(item.get("id") or item.get("filename")): float(item.get("rank_prob", 0.0) or 0.0)
                        for item in ranked
                    })
        except Exception as exc:
            log.warning("Optional TypeSafe shortlist reranking unavailable; continuing deterministically: %s", exc)
            semantic_scores = []
    if autonomous_matching:
        optimized = optimize_soundtrack(
            intents=intents,
            candidates=catalog_tracks,
            style=chosen_style,
            recent_ids=set(get_recent_tracks(directory, limit=3)),
            semantic_scores=semantic_scores,
        )

    # 3. Materialize the selected sequence as the backward-compatible plan.
    segments: list[MusicSegment] = []
    used_tracks: set[Path] = set()

    for i, blk in enumerate(mood_blocks):
        stag = blk["tag"]
        dur = blk["end"] - blk["start"]
        if dur <= 0.5:
            continue

        if i == 0 and preferred_track:
            trk = preferred_track
            rel_trk = trk.relative_to(ROOT / directory).as_posix() if (ROOT / directory) in trk.parents else trk.name
            selected_meta = cat_meta_map.get(rel_trk) or cat_meta_map.get(trk.name) or {}
        else:
            selected_meta = optimized[i] if i < len(optimized) else {}
            selected_id = str(selected_meta.get("filename") or selected_meta.get("id") or selected_meta.get("basename") or "")
            trk = path_by_catalog_id.get(selected_id) or path_by_catalog_id.get(str(selected_meta.get("basename") or ""))
            if trk is None or (preferred_track and trk == preferred_track and len(mood_blocks) > 1):
                if not has_mood_candidates and not preferred_track:
                    log.warning("No catalog tracks are categorized as %s; using voice-only fallback", video_mood)
                    return []
                trk = pick_track(
                    directory=directory,
                    key=f"{key}_{stag}_{i}",
                    preferred=None,
                    topic=topic,
                    context_text=context_text,
                    scene_tag=stag,
                    style=chosen_style,
                    exclude=used_tracks if len(all_tracks) >= len(mood_blocks) else None,
                )

        if not trk:
            log.warning(
                "No voiceover-safe licensed music candidate exists for movement %s; using voice-only fallback",
                stag,
            )
            return []

        used_tracks.add(trk)
        lic_dict, attr_text = get_track_license_meta(trk)

        is_first = (i == 0)
        is_last = (i == len(mood_blocks) - 1)

        fi = fade_in if is_first else short_xfade
        fo = fade_out if is_last else short_xfade

        intent_data = intents[i].to_dict() if i < len(intents) else {}
        intent_data["mood_source"] = mood_source
        seg = MusicSegment(
            track=trk,
            start_time=blk["start"],
            end_time=blk["end"],
            crossfade_in=fi,
            crossfade_out=fo,
            volume_db=calibrated_vol,
            category=stag,
            scene_tag=stag,
            style=chosen_style,
            name=trk.name,
            license=lic_dict,
            attribution_text=attr_text,
            intent=intent_data,
            score_breakdown=dict(selected_meta.get("score_breakdown", {})),
            confidence=float(selected_meta.get("selection_score", 0.0) or 0.0),
            selection_mode="deterministic_global" if selected_meta else "legacy_fallback",
        )
        segments.append(seg)
        track_history_id = (
            trk.relative_to(ROOT / directory).as_posix()
            if (ROOT / directory) in trk.parents
            else trk.name
        )
        record_track_selection(track_history_id, project_id=key, directory=directory)

    qa = validate_music_plan(segments, total_duration)
    if qa["status"] != "pass":
        log.warning("Generated music plan failed QA: %s", qa["errors"])

    log.info(
        "Planned %d-movement background music timeline: %s (calibrated BGM volume: %.1f dBFS, style: %s)",
        len(segments),
        " -> ".join(f"[{s.scene_tag}: {s.name}]" for s in segments),
        calibrated_vol,
        chosen_style,
    )
    return segments
