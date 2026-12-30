"""API routes for unified Video Asset & Scene Review tab with per-item comments and batch edit prompt generation."""
from __future__ import annotations

import json
import math
import random
import re
import shutil
import struct
import subprocess
import wave
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from api_routes.media import resolve_under
from core.battle_sfx import BATTLE_SFX_CATALOG
from core.config import DATA_DIR, PROJECTS_DIR, ROOT
from core.logging_setup import log
from core.project_manager import atomic_write_json

router = APIRouter(prefix="/api/asset-review", tags=["asset-review"])

EXPLAINER_ROOT = ROOT / "explainer-video"
SFX_PREVIEW_CACHE_DIR = ROOT / "cache" / "sfx_preview"
SR = 48000

_PROJECT_ID_RE = re.compile(r"^[A-Za-z0-9_\-]+$")
_SFX_NAME_RE = re.compile(r"^[a-z0-9_]+$")

FOLEY_LABELS: dict[str, str] = {
    "whoosh": "轉場呼嘯 (Whoosh)",
    "pop": "彈出提示 (Pop)",
    "click": "點擊音效 (Click)",
    "keystroke": "按鍵敲擊 (Keystroke)",
    "marker": "標記劃線 (Marker)",
    "riser": "張力漸強 (Riser)",
    "sub_drop": "低音重擊 (Sub Drop)",
    "chime": "清脆提示音 (Chime)",
    "radar_ping": "雷達掃描 (Radar Ping)",
    "paper_flip": "紙張翻頁 (Paper Flip)",
    "data_tick": "數據跳動 (Data Tick)",
    "glitch": "訊號干擾 (Glitch)",
    "shutter": "快門切換 (Shutter)",
    "stamp": "蓋印重音 (Stamp)",
    "impact": "衝擊重音 (Impact)",
    "stomp": "踏地重音 (Stomp)",
}

# Known Sengoku commander/clan display labels for compact army keys
KNOWN_UNIT_LABELS: dict[str, str] = {
    "ishida": "石田三成 (Ishida)",
    "sakon": "島左近 (Shima Sakon)",
    "konishi": "小西行長 (Konishi)",
    "ukita": "宇喜多秀家 (Ukita)",
    "otani": "大谷吉繼 (Otani)",
    "shimazu": "島津義弘 (Shimazu)",
    "kobayakawa": "小早川秀秋 (Kobayakawa)",
    "wakizaka": "脇坂安治 (Wakizaka)",
    "ogawa": "小川祐忠 (Ogawa)",
    "mori": "毛利秀元 (Mori)",
    "kikkawa": "吉川廣家 (Kikkawa)",
    "natsuka": "長束正家 (Natsuka)",
    "chosokabe": "長宗我部盛親 (Chosokabe)",
    "ieyasu": "德川家康 (Ieyasu)",
    "ii": "井伊直政・赤備 (Ii Red Devils)",
    "fukushima": "福島正則 (Fukushima)",
    "kuroda": "黑田長政 (Kuroda)",
    "todo": "藤堂高虎 (Todo)",
    "hosokawa": "細川忠興 (Hosokawa)",
    "kyogoku": "京極高知 (Kyogoku)",
}

# Fallback Kanji metadata for portrait files not directly referenced in index.html
KNOWN_PORTRAIT_META: dict[str, tuple[str, str, str, str]] = {
    "nagamasa": ("黑田長政", "東軍核心猛將・外交樞紐", "效力：德川東軍", "#d62e34"),
    "mitsunari": ("石田三成", "五奉行・主導舉兵", "效力：石田西軍", "#2457a8"),
    "terumoto": ("毛利輝元", "西軍名義總大將", "效力：石田西軍", "#2457a8"),
    "hiroie": ("吉川廣家", "毛利前線重臣", "密約：按兵不動", "#a86b18"),
    "yoshihiro": ("島津義弘", "薩摩猛將・鋒矢陣", "效力：石田西軍", "#6f2530"),
    "yoshitsugu": ("大谷吉繼", "西軍中堅名將", "效力：石田西軍", "#2457a8"),
    "hideie": ("宇喜多秀家", "西軍副大將", "效力：石田西軍", "#2457a8"),
    "hideaki": ("小早川秀秋", "松尾山", "密約：倒戈東軍", "#d95826"),
    "masanori": ("福島正則", "東軍先鋒大將", "效力：德川東軍", "#d62e34"),
    "naomasa": ("井伊直政", "德川四天王・赤備", "效力：德川東軍", "#d62e34"),
    "ieyasu": ("德川家康", "五大老之首", "效力：德川東軍", "#d62e34"),
    "sakon": ("島左近", "石田軍猛將", "效力：石田西軍", "#2457a8"),
    "masayuki": ("真田昌幸", "上田城守將", "牽制秀忠主力", "#2457a8"),
    "hideyoshi": ("豐臣秀吉", "前任天下人", "1598年逝世", "#7b5a1e"),
}

FACTION_META: dict[str, tuple[str, str]] = {
    "east": ("東軍 (Eastern Army)", "#d62e34"),
    "west": ("西軍 (Western Army)", "#2457a8"),
    "shimazu": ("薩摩・西軍 (Shimazu)", "#6f2530"),
    "tok": ("德川軍 (Tokugawa)", "#246be0"),
    "has": ("羽柴軍 (Hashiba)", "#d42038"),
    "oda": ("織田・德川聯軍 (Oda)", "#e5a624"),
    "neutral": ("中立 / 關鍵要衝", "#f7cb67"),
}


class ReviewCommentsPayload(BaseModel):
    overall: str = ""
    items: dict[str, str] = Field(default_factory=dict)


class BuildPromptPayload(BaseModel):
    overall: str | None = None
    items: dict[str, str] | None = None


def _validate_project_id(project_id: str) -> tuple[str, Path]:
    clean_pid = (project_id or "").strip()
    if not clean_pid or not _PROJECT_ID_RE.fullmatch(clean_pid):
        raise HTTPException(status_code=400, detail="Invalid project_id")
    pdir = PROJECTS_DIR / clean_pid
    if not pdir.is_dir():
        raise HTTPException(status_code=404, detail=f"Project '{clean_pid}' not found")
    return clean_pid, pdir


def _safe_id(raw: str) -> str:
    s = re.sub(r"[^A-Za-z0-9_\-]+", "_", str(raw or "").strip())
    return s.strip("_") or "item"


def _fmt_time(sec: float | int | None) -> str:
    if sec is None:
        return "00:00.0"
    val = max(0.0, float(sec))
    mins = int(val // 60)
    rem = val - mins * 60
    return f"{mins:02d}:{rem:04.1f}"


def _read_json_if_exists(path: Path, default: Any) -> Any:
    if not path.is_file():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        log.warning("Failed to parse %s: %s", path, exc)
        return default


def _media_url(pid: str, rel_path: str, file_path: Path | None = None) -> str:
    rel = rel_path.replace("\\", "/").lstrip("/")
    if file_path is not None and file_path.is_file():
        ver = int(file_path.stat().st_mtime)
        return f"/media/{pid}/{rel}?v={ver}"
    return f"/media/{pid}/{rel}"


def _normalize_camera(cam: Any) -> str:
    if isinstance(cam, str):
        return cam.strip()
    if isinstance(cam, dict):
        parts: list[str] = []
        mv = str(cam.get("movement") or "").strip()
        if mv:
            parts.append(mv)
        if cam.get("fov") is not None:
            parts.append(f"FOV {cam['fov']}°")
        pos = cam.get("position")
        if isinstance(pos, list) and len(pos) == 3:
            try:
                parts.append(f"pos({pos[0]:.1f}, {pos[1]:.1f}, {pos[2]:.1f})")
            except Exception:
                pass
        return " · ".join(parts)
    return ""


def _line_number_at(text: str, pos: int) -> int:
    return text.count("\n", 0, max(0, pos)) + 1


def _extract_color_consts(html: str) -> dict[str, str]:
    consts: dict[str, str] = {}
    for m in re.finditer(r'const\s+([A-Z][A-Z0-9_]+)\s*=\s*["\'](#[0-9a-fA-F]{3,8})["\']', html):
        consts[m.group(1)] = m.group(2)
    return consts


def _resolve_color_token(token: str, color_consts: dict[str, str]) -> str:
    tok = (token or "").strip().strip('"\'')
    if tok.startswith("#"):
        return tok
    if tok in color_consts:
        return color_consts[tok]
    low = tok.lower()
    if low in FACTION_META:
        return FACTION_META[low][1]
    return "#f7cb67"


def _faction_from_token(token: str, color_hex: str) -> tuple[str, str]:
    tok = (token or "").strip().strip('"\'')
    if tok in ("EAST_COL", "east", "tok", "has"):
        if tok == "EAST_COL":
            return "east", FACTION_META["east"][0]
        return tok, FACTION_META.get(tok, (tok, color_hex))[0]
    if tok in ("WEST_COL", "west"):
        return "west", FACTION_META["west"][0]
    if tok == "shimazu":
        return "shimazu", FACTION_META["shimazu"][0]
    if tok == "oda":
        return "oda", FACTION_META["oda"][0]
    if tok in ("GOLD", "neutral"):
        return "neutral", FACTION_META["neutral"][0]
    if color_hex.lower() in ("#d62e34", "#d42038"):
        return "east", FACTION_META["east"][0]
    if color_hex.lower() in ("#2457a8",):
        return "west", FACTION_META["west"][0]
    return "neutral", FACTION_META["neutral"][0]


def _sfx_label_and_category(sfx_name: str) -> tuple[str, str]:
    k = (sfx_name or "").strip().lower()
    if k in BATTLE_SFX_CATALOG:
        return str(BATTLE_SFX_CATALOG[k].get("label") or k), "battle_sfx"
    if k in FOLEY_LABELS:
        return FOLEY_LABELS[k], "foley"
    return k.replace("_", " ").title(), "foley"


def _find_beat(beats: list[dict[str, Any]], beat_id: str) -> dict[str, Any] | None:
    for b in beats:
        if str(b.get("id") or "") == beat_id:
            return b
    return None


def _extract_scenes(
    pid: str,
    pdir: Path,
    storyboard: dict[str, Any],
    timeline: dict[str, Any],
    scenes_json: list[Any],
) -> list[dict[str, Any]]:
    chapters = timeline.get("chapters") or []
    beats = timeline.get("beats") or []
    chapter_by_id = {str(ch.get("id") or ""): ch for ch in chapters}
    chapter_by_idx = {int(ch.get("index") or (i + 1)): ch for i, ch in enumerate(chapters)}

    def _beats_for_scene(scene_id: str, start: float, end: float) -> list[dict[str, Any]]:
        matched = [b for b in beats if str(b.get("sceneId") or "") == scene_id]
        if not matched and end > start:
            matched = [
                b for b in beats
                if float(b.get("start") or 0.0) >= start - 0.5 and float(b.get("start") or 0.0) < end + 0.1
            ]
        return [
            {
                "id": str(b.get("id") or ""),
                "start": round(float(b.get("start") or 0.0), 2),
                "end": round(float(b.get("end") or 0.0), 2),
                "duration": round(float(b.get("duration") or max(0.0, float(b.get("end") or 0.0) - float(b.get("start") or 0.0))), 2),
                "timecode": _fmt_time(float(b.get("start") or 0.0)),
                "text": str(b.get("text") or ""),
            }
            for b in matched
        ]

    out: list[dict[str, Any]] = []
    sb_scenes = storyboard.get("scenes") or []

    if sb_scenes:
        for idx, sc in enumerate(sb_scenes, 1):
            s_idx = int(sc.get("sceneIndex") or idx)
            s_id = str(sc.get("id") or f"s{s_idx:02d}")
            ch = chapter_by_id.get(s_id) or chapter_by_idx.get(s_idx) or {}
            start = float(sc.get("start") if sc.get("start") is not None else (ch.get("start") or 0.0))
            end = float(sc.get("end") if sc.get("end") is not None else (ch.get("end") or start))
            duration = round(max(0.0, end - start), 2) if end > start else round(float(ch.get("duration") or 0.0), 2)
            preview_rel = str(sc.get("previewImage") or f"storyboard/scene_{s_idx:02d}.png").replace("\\", "/")
            img_file = pdir / preview_rel
            if not img_file.is_file():
                alt = pdir / "storyboard" / f"scene_{s_idx:02d}.png"
                if alt.is_file():
                    preview_rel = f"storyboard/scene_{s_idx:02d}.png"
                    img_file = alt
            sc_beats = _beats_for_scene(s_id, start, end)
            narration_preview = " ".join(b["text"] for b in sc_beats[:2]).strip()
            out.append({
                "id": s_id,
                "sceneIndex": s_idx,
                "title": str(sc.get("title") or ch.get("title") or f"Scene {s_idx}"),
                "enTitle": str(ch.get("enTitle") or ""),
                "start": round(start, 2),
                "end": round(end, 2),
                "duration": duration,
                "timeRange": f"{_fmt_time(start)} – {_fmt_time(end)}",
                "previewTime": round(float(sc.get("previewTime") if sc.get("previewTime") is not None else (start + duration * 0.4)), 2),
                "imageUrl": _media_url(pid, preview_rel, img_file) if img_file.is_file() else None,
                "imagePath": preview_rel if img_file.is_file() else "",
                "camera": _normalize_camera(sc.get("camera")),
                "visualMetaphor": str(sc.get("visualMetaphor") or ""),
                "revisionNote": str(sc.get("revisionNote") or ""),
                "beatCount": len(sc_beats),
                "beats": sc_beats,
                "narrationPreview": narration_preview[:200],
                "isBonus": False,
                "portraitsInScene": [],
                "sfxInScene": [],
            })
    elif chapters:
        for idx, ch in enumerate(chapters, 1):
            s_idx = int(ch.get("index") or idx)
            s_id = str(ch.get("id") or f"s{s_idx:02d}")
            start = float(ch.get("start") or 0.0)
            end = float(ch.get("end") or start)
            duration = round(max(0.0, end - start), 2)
            preview_rel = f"storyboard/scene_{s_idx:02d}.png"
            img_file = pdir / preview_rel
            sc_beats = _beats_for_scene(s_id, start, end)
            out.append({
                "id": s_id,
                "sceneIndex": s_idx,
                "title": str(ch.get("title") or f"Scene {s_idx}"),
                "enTitle": str(ch.get("enTitle") or ""),
                "start": round(start, 2),
                "end": round(end, 2),
                "duration": duration,
                "timeRange": f"{_fmt_time(start)} – {_fmt_time(end)}",
                "previewTime": round(start + duration * 0.4, 2),
                "imageUrl": _media_url(pid, preview_rel, img_file) if img_file.is_file() else None,
                "imagePath": preview_rel if img_file.is_file() else "",
                "camera": "",
                "visualMetaphor": "",
                "revisionNote": "",
                "beatCount": len(sc_beats),
                "beats": sc_beats,
                "narrationPreview": " ".join(b["text"] for b in sc_beats[:2])[:200],
                "isBonus": False,
                "portraitsInScene": [],
                "sfxInScene": [],
            })
    elif isinstance(scenes_json, list) and scenes_json:
        cursor = 0.0
        for idx, sc in enumerate(scenes_json, 1):
            if not isinstance(sc, dict):
                continue
            dur = float(sc.get("audio_duration") or sc.get("estimated_duration") or 4.0)
            start = cursor
            end = cursor + dur
            cursor = end
            img_rel = ""
            img_obj = sc.get("image") if isinstance(sc.get("image"), dict) else {}
            cand_rel = str(img_obj.get("path") or sc.get("image_path") or "").replace("\\", "/")
            img_file = pdir / cand_rel if cand_rel else None
            if img_file and img_file.is_file():
                img_rel = cand_rel
            out.append({
                "id": f"scene_{int(sc.get('scene_id') or idx):02d}",
                "sceneIndex": int(sc.get("scene_id") or idx),
                "title": str(sc.get("section") or f"Scene {idx}"),
                "enTitle": "",
                "start": round(start, 2),
                "end": round(end, 2),
                "duration": round(dur, 2),
                "timeRange": f"{_fmt_time(start)} – {_fmt_time(end)}",
                "previewTime": round(start + dur * 0.5, 2),
                "imageUrl": _media_url(pid, img_rel, img_file) if img_rel and img_file is not None else None,
                "imagePath": img_rel,
                "camera": str(sc.get("camera_motion") or ""),
                "visualMetaphor": str(sc.get("visual_description") or ""),
                "revisionNote": "",
                "beatCount": 1,
                "beats": [],
                "narrationPreview": str(sc.get("narration") or "")[:200],
                "isBonus": False,
                "portraitsInScene": [],
                "sfxInScene": [],
            })

    # Bonus epilogue / end message scenes if present
    travel_preview = pdir / "work" / "travel_epilogue_preview.png"
    travel_json_path = pdir / "travel_epilogue.json"
    if travel_preview.is_file() or travel_json_path.is_file():
        tj = _read_json_if_exists(travel_json_path, {})
        travel_tl = _read_json_if_exists(pdir / "audio" / "travel_beats" / "travel_timeline.json", {})
        t_dur = float(travel_tl.get("duration") or travel_tl.get("total_duration") or 0.0)
        stops = tj.get("stops") if isinstance(tj, dict) else []
        ep_start = round(float(timeline.get("duration") or 0.0), 2)
        ep_end = round(ep_start + t_dur, 2) if t_dur > 0 else ep_start
        ep_range = f"{_fmt_time(ep_start)} – {_fmt_time(ep_end)}" if t_dur > 0 else "Epilogue"
        out.append({
            "id": "epilogue_travel",
            "sceneIndex": len(out) + 1,
            "title": str((tj or {}).get("title") or "古戰場現代巡禮 (Travel Epilogue)"),
            "enTitle": "Travel Guide Epilogue",
            "start": ep_start,
            "end": ep_end,
            "duration": round(t_dur, 2),
            "timeRange": ep_range,
            "previewTime": 0.0,
            "imageUrl": _media_url(pid, "work/travel_epilogue_preview.png", travel_preview) if travel_preview.is_file() else None,
            "imagePath": "work/travel_epilogue_preview.png" if travel_preview.is_file() else "",
            "camera": "Modern Google Map 1:1 epilogue",
            "visualMetaphor": f"{len(stops)} stops: " + ", ".join(str(s.get("short_label") or s.get("title") or "") for s in stops[:6]),
            "revisionNote": "",
            "beatCount": len(stops),
            "beats": [],
            "narrationPreview": str((stops[0].get("narration") if stops else "") or "")[:200],
            "isBonus": True,
            "portraitsInScene": [],
            "sfxInScene": [],
        })

    end_msg_img = pdir / "work" / "end_message.png"
    if end_msg_img.is_file():
        proj = _read_json_if_exists(pdir / "project.json", {})
        em_text = str(((proj.get("settings") or {}).get("end_message") or {}).get("text") or "").replace("\n", " / ")
        prev_end = max((float(s.get("end") or 0.0) for s in out), default=float(timeline.get("duration") or 0.0))
        proj_total = float(proj.get("total_duration_seconds") or 0.0)
        if proj_total > prev_end + 0.5:
            em_start = round(prev_end, 2)
            em_end = round(proj_total, 2)
            em_dur = round(proj_total - prev_end, 2)
            em_range = f"{_fmt_time(em_start)} – {_fmt_time(em_end)}"
        else:
            em_start = 0.0
            em_end = 0.0
            em_dur = 0.0
            em_range = "Outro Card"
        out.append({
            "id": "outro_end_message",
            "sceneIndex": len(out) + 1,
            "title": "片尾預告 / End Message",
            "enTitle": "Outro End Card",
            "start": em_start,
            "end": em_end,
            "duration": em_dur,
            "timeRange": em_range,
            "previewTime": 0.0,
            "imageUrl": _media_url(pid, "work/end_message.png", end_msg_img),
            "imagePath": "work/end_message.png",
            "camera": "Static backdrop outro card",
            "visualMetaphor": em_text,
            "revisionNote": "",
            "beatCount": 0,
            "beats": [],
            "narrationPreview": em_text[:200],
            "isBonus": True,
            "portraitsInScene": [],
            "sfxInScene": [],
        })

    return out


def _extract_portraits(
    pid: str,
    pdir: Path,
    html: str,
    timeline: dict[str, Any],
    color_consts: dict[str, str],
) -> list[dict[str, Any]]:
    beats = timeline.get("beats") or []
    meta_by_key: dict[str, dict[str, Any]] = {}

    # Pattern A: activePortraitForTime tuple specs: ["b05", "hideyoshi", "豐臣秀吉", "前任天下人", "1598年逝世", "#7b5a1e" or EAST_COL]
    pat_a = re.compile(
        r'\[\s*["\'](b\d+[a-z]?)["\']\s*,\s*["\']([a-zA-Z0-9_\-]+)["\']\s*,\s*["\']([^"\']*)["\']\s*,\s*["\']([^"\']*)["\']\s*,\s*["\']([^"\']*)["\']\s*,\s*([^\]\n]+)\]',
    )
    for m in pat_a.finditer(html):
        beat_id, key, name, role, allegiance, col_tok = m.groups()
        color_hex = _resolve_color_token(col_tok, color_consts)
        beat = _find_beat(beats, beat_id)
        appearance = None
        if beat:
            b_start = round(float(beat.get("start") or 0.0), 2)
            b_end = round(float(beat.get("end") or 0.0), 2)
            appearance = {
                "beatId": beat_id,
                "sceneId": str(beat.get("sceneId") or ""),
                "start": b_start,
                "end": b_end,
                "timecode": _fmt_time(b_start),
                "timeRange": f"{_fmt_time(b_start)} – {_fmt_time(b_end)}",
            }
        entry = meta_by_key.setdefault(key, {
            "key": key,
            "name": name or key,
            "role": role,
            "allegiance": allegiance,
            "color": color_hex,
            "beatId": beat_id,
            "appearances": [],
            "lineNumber": _line_number_at(html, m.start()),
        })
        if appearance:
            entry["appearances"].append(appearance)

    # Pattern B: COMMANDERS = { key: { name, role, allegiance, faction, clan } } + COMMANDER_CUES
    cmd_block = re.search(r'const\s+COMMANDERS\s*=\s*\{([\s\S]*?)\n\};', html)
    if cmd_block:
        block_start = cmd_block.start(1)
        for m in re.finditer(r'([a-zA-Z0-9_]+)\s*:\s*\{([^}]+)\}', cmd_block.group(1)):
            key, body = m.group(1), m.group(2)
            def _field(fname: str) -> str:
                fm = re.search(rf'{fname}\s*:\s*["\']([^"\']*)["\']', body)
                return fm.group(1) if fm else ""
            fac = _field("faction")
            color_hex = _resolve_color_token(fac, color_consts)
            meta_by_key.setdefault(key, {
                "key": key,
                "name": _field("name") or key,
                "role": _field("role"),
                "allegiance": _field("allegiance"),
                "faction": fac,
                "clan": _field("clan"),
                "color": color_hex,
                "beatId": "",
                "appearances": [],
                "lineNumber": _line_number_at(html, block_start + m.start()),
            })
        cue_block = re.search(r'const\s+COMMANDER_CUES\s*=\s*\[([\s\S]*?)\];', html)
        if cue_block:
            for cm in re.finditer(r'id\s*:\s*["\']([^"\']+)["\']\s*,\s*start\s*:\s*([0-9.]+)\s*,\s*end\s*:\s*([0-9.]+)', cue_block.group(1)):
                cid, st, en = cm.group(1), float(cm.group(2)), float(cm.group(3))
                if cid in meta_by_key:
                    meta_by_key[cid]["appearances"].append({
                        "beatId": "",
                        "sceneId": "",
                        "start": round(st, 2),
                        "end": round(en, 2),
                        "timecode": _fmt_time(st),
                        "timeRange": f"{_fmt_time(st)} – {_fmt_time(en)}",
                    })

    # Scan portrait image directories
    img_files_by_key: dict[str, tuple[str, Path]] = {}
    for sub in ("assets/portraits", "assets/characters", "images/characters"):
        d = pdir / sub
        if not d.is_dir():
            continue
        for f in sorted(d.iterdir()):
            if f.is_file() and f.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
                rel = f"{sub}/{f.name}"
                img_files_by_key.setdefault(f.stem.lower(), (rel, f))

    portraits: list[dict[str, Any]] = []
    seen_keys: set[str] = set()

    # First emit in metadata order (usually narrative chronological order)
    for key, info in meta_by_key.items():
        low = key.lower()
        seen_keys.add(low)
        rel_path, fpath = img_files_by_key.get(low, ("", None))
        first_app = info["appearances"][0] if info["appearances"] else None
        portraits.append({
            "id": key,
            "key": key,
            "name": info.get("name") or key,
            "role": info.get("role") or "",
            "allegiance": info.get("allegiance") or "",
            "color": info.get("color") or "#C19D49",
            "clan": info.get("clan") or "",
            "beatId": info.get("beatId") or "",
            "timecode": first_app["timecode"] if first_app else "",
            "appearances": info.get("appearances") or [],
            "imageUrl": _media_url(pid, rel_path, fpath) if fpath else None,
            "filePath": rel_path or f"assets/portraits/{key}.png",
            "exists": bool(fpath),
            "lineNumber": info.get("lineNumber"),
        })

    # Append any portrait image files that weren't referenced in JS metadata
    for low, (rel_path, fpath) in img_files_by_key.items():
        if low in seen_keys:
            continue
        key = fpath.stem
        known = KNOWN_PORTRAIT_META.get(low)
        portraits.append({
            "id": key,
            "key": key,
            "name": known[0] if known else key.replace("_", " ").title(),
            "role": known[1] if known else "",
            "allegiance": known[2] if known else "",
            "color": known[3] if known else "#7C91B6",
            "clan": "",
            "beatId": "",
            "timecode": "",
            "appearances": [],
            "imageUrl": _media_url(pid, rel_path, fpath),
            "filePath": rel_path,
            "exists": True,
            "lineNumber": None,
        })

    return portraits


def _extract_castles(
    pid: str,
    pdir: Path,
    html: str,
    scenes: list[dict[str, Any]],
    color_consts: dict[str, str],
) -> list[dict[str, Any]]:
    castles: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    previews_dir = pdir / "review_previews"

    # Helper to pick a nice fallback scene preview image before 3D close-up capture
    def _fallback_scene_img(world_hint: str) -> str | None:
        wh = (world_hint or "").lower()
        if "mino" in wh and len(scenes) >= 3 and scenes[2].get("imageUrl"):
            return scenes[2]["imageUrl"]
        if "japan" in wh and scenes and scenes[0].get("imageUrl"):
            return scenes[0]["imageUrl"]
        for sc in scenes:
            if sc.get("imageUrl"):
                return sc["imageUrl"]
        return None

    # Static castle image assets if any
    castles_dir = pdir / "assets" / "castles"
    if castles_dir.is_dir():
        for f in sorted(castles_dir.iterdir()):
            if f.is_file() and f.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
                cid = _safe_id(f.stem)
                seen_ids.add(cid)
                rel = f"assets/castles/{f.name}"
                castles.append({
                    "id": cid,
                    "varName": "",
                    "name": f.stem.replace("_", " ").title(),
                    "world": "asset",
                    "faction": "neutral",
                    "factionLabel": "Castle Asset",
                    "color": "#f7cb67",
                    "scale": 1.0,
                    "tiers": None,
                    "lineNumber": None,
                    "previewUrl": _media_url(pid, rel, f),
                    "has3dPreview": True,
                    "fallbackImageUrl": None,
                    "filePath": rel,
                    "source": "image_asset",
                })

    # Pattern A: const jOsaka = placeJapanCastle("大坂城", WEST_COL, 0.68);
    pat_a = re.compile(
        r'const\s+(\w+)\s*=\s*place(\w*)Castle\(\s*["\']([^"\']+)["\']\s*,\s*([^,\)]+)(?:\s*,\s*([0-9.]+))?'
    )
    for m in pat_a.finditer(html):
        var_name, world_tag, name, col_tok, scale_str = m.groups()
        cid = _safe_id(var_name)
        if cid in seen_ids:
            continue
        seen_ids.add(cid)
        color_hex = _resolve_color_token(col_tok, color_consts)
        fac_key, fac_label = _faction_from_token(col_tok, color_hex)
        world = world_tag or "World"
        prev_file = previews_dir / f"castle_{cid}.png"
        line_end = html.find("\n", m.start())
        call_line = html[m.start():line_end if line_end != -1 else len(html)]
        tiers = 5 if ("grandOsaka" in call_line or "大坂城" in name) else 3
        castles.append({
            "id": cid,
            "varName": var_name,
            "name": name,
            "world": f"{world} Map",
            "worldTag": world,
            "faction": fac_key,
            "factionLabel": fac_label,
            "color": color_hex,
            "scale": float(scale_str) if scale_str else 1.0,
            "tiers": tiers,
            "lineNumber": _line_number_at(html, m.start()),
            "previewUrl": _media_url(pid, f"review_previews/castle_{cid}.png", prev_file) if prev_file.is_file() else None,
            "has3dPreview": prev_file.is_file(),
            "fallbackImageUrl": _fallback_scene_img(world),
            "filePath": "index.html",
            "source": "3d_mesh",
        })

    # Pattern B: const jpOsaka = buildCastle({ x: ..., faction: "has", scale: 0.72, tiers: 3 });
    pat_b = re.compile(r'const\s+(\w+)\s*=\s*buildCastle\(\s*\{([^}]+)\}\s*\)')
    # Map castle variable prefixes to nearby readable labels if possible
    for m in pat_b.finditer(html):
        var_name, body = m.group(1), m.group(2)
        cid = _safe_id(var_name)
        if cid in seen_ids:
            continue
        seen_ids.add(cid)
        fac_m = re.search(r'faction\s*:\s*["\']([^"\']+)["\']', body)
        sc_m = re.search(r'scale\s*:\s*([0-9.]+)', body)
        tr_m = re.search(r'tiers\s*:\s*(\d+)', body)
        fac_tok = fac_m.group(1) if fac_m else "neutral"
        color_hex = _resolve_color_token(fac_tok, color_consts)
        fac_key, fac_label = _faction_from_token(fac_tok, color_hex)
        # Humanize var_name like jpOsaka -> Osaka, s1Inuyama -> Inuyama
        human = re.sub(r'^(jp|s\d+[a-z]?|m|b)', '', var_name)
        if not human:
            human = var_name
        prefix_match = re.match(r'^(jp|s\d+)', var_name)
        world_tag = prefix_match.group(1).upper() if prefix_match else "Scene"
        prev_file = previews_dir / f"castle_{cid}.png"
        castles.append({
            "id": cid,
            "varName": var_name,
            "name": f"{human} Castle" if "castle" not in human.lower() else human,
            "world": world_tag,
            "worldTag": world_tag,
            "faction": fac_key,
            "factionLabel": fac_label,
            "color": color_hex,
            "scale": float(sc_m.group(1)) if sc_m else 1.0,
            "tiers": int(tr_m.group(1)) if tr_m else 2,
            "lineNumber": _line_number_at(html, m.start()),
            "previewUrl": _media_url(pid, f"review_previews/castle_{cid}.png", prev_file) if prev_file.is_file() else None,
            "has3dPreview": prev_file.is_file(),
            "fallbackImageUrl": _fallback_scene_img("japan" if world_tag == "JP" else ""),
            "filePath": "index.html",
            "source": "3d_mesh",
        })

    return castles


def _extract_armies(
    pid: str,
    pdir: Path,
    html: str,
    portraits: list[dict[str, Any]],
    color_consts: dict[str, str],
) -> list[dict[str, Any]]:
    armies: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    previews_dir = pdir / "review_previews"
    portrait_names = {p["key"].lower(): p["name"] for p in portraits if p.get("name")}

    # Pattern A: UNITS = { ishida: buildFormationCluster({ id: "ishida", count: 34, side: "west", clan: "ishida", spread: 0.72, seed: 11 }) }
    pat_a = re.compile(r'([a-zA-Z0-9_]+)\s*:\s*buildFormationCluster\(\s*\{([^}]+)\}')
    for m in pat_a.finditer(html):
        unit_key, body = m.group(1), m.group(2)
        cid = _safe_id(unit_key)
        if cid in seen_ids:
            continue
        seen_ids.add(cid)
        def _num(fname: str, default: float) -> float:
            fm = re.search(rf'{fname}\s*:\s*([0-9.]+)', body)
            return float(fm.group(1)) if fm else default
        def _str(fname: str, default: str = "") -> str:
            fm = re.search(rf'{fname}\s*:\s*["\']([^"\']*)["\']', body)
            return fm.group(1) if fm else default
        cavalry = bool(re.search(r'cavalry\s*:\s*true', body))
        side = _str("side", "neutral")
        clan = _str("clan", "other")
        count = int(_num("count", 0))
        spread = _num("spread", 0.5)
        fac_key, fac_label = _faction_from_token(side, _resolve_color_token(side, color_consts))
        color_hex = FACTION_META.get(fac_key, ("", "#7C91B6"))[1]
        display_name = KNOWN_UNIT_LABELS.get(unit_key.lower()) or portrait_names.get(unit_key.lower()) or unit_key.replace("_", " ").title()
        prev_file = previews_dir / f"army_{cid}.png"
        armies.append({
            "id": cid,
            "unitKey": unit_key,
            "varName": unit_key,
            "isUnitsDict": True,
            "name": display_name,
            "side": fac_key,
            "factionLabel": fac_label,
            "color": color_hex,
            "clan": clan,
            "count": count,
            "cavalry": cavalry,
            "gunners": False,
            "unitType": "Cavalry" if cavalry else "Infantry + Matchlock",
            "spread": spread,
            "lineNumber": _line_number_at(html, m.start()),
            "previewUrl": _media_url(pid, f"review_previews/army_{cid}.png", prev_file) if prev_file.is_file() else None,
            "has3dPreview": prev_file.is_file(),
            "filePath": "index.html",
            "source": "units_dict",
        })

    # Pattern B: buildUnitTray arrays/singles (Komaki style)
    pat_b = re.compile(
        r'const\s+(\w+)\s*=\s*(?:Array\.from\(\s*\{\s*length\s*:\s*(\d+)\s*\}[\s\S]{0,180}?)?buildUnitTray\(\s*\{([^}]+)\}\s*\)'
    )
    for m in pat_b.finditer(html):
        var_name, arr_len, body = m.group(1), m.group(2), m.group(3)
        cid = _safe_id(var_name)
        if cid in seen_ids:
            continue
        seen_ids.add(cid)
        fac_m = re.search(r'faction\s*:\s*["\']([^"\']+)["\']', body)
        clan_m = re.search(r'clan\s*:\s*["\']([^"\']+)["\']', body)
        fac_tok = fac_m.group(1) if fac_m else "neutral"
        fac_key, fac_label = _faction_from_token(fac_tok, _resolve_color_token(fac_tok, color_consts))
        color_hex = FACTION_META.get(fac_key, ("", "#7C91B6"))[1]
        cavalry = bool(re.search(r'cavalry\s*:\s*(?:true|i\s*===)', body))
        gunners = bool(re.search(r'gunners\s*:\s*(?:true|i\s*===)', body))
        unit_count = int(arr_len) if arr_len else 1
        prev_file = previews_dir / f"army_{cid}.png"
        utype = "Cavalry" if cavalry else ("Matchlock Gunners" if gunners else "Infantry Tray")
        armies.append({
            "id": cid,
            "unitKey": var_name,
            "varName": var_name,
            "isUnitsDict": False,
            "name": var_name,
            "side": fac_key,
            "factionLabel": fac_label,
            "color": color_hex,
            "clan": clan_m.group(1) if clan_m else fac_key,
            "count": unit_count,
            "cavalry": cavalry,
            "gunners": gunners,
            "unitType": utype,
            "spread": 1.0,
            "lineNumber": _line_number_at(html, m.start()),
            "previewUrl": _media_url(pid, f"review_previews/army_{cid}.png", prev_file) if prev_file.is_file() else None,
            "has3dPreview": prev_file.is_file(),
            "filePath": "index.html",
            "source": "unit_tray",
        })

    return armies


def _extract_sfx(
    pid: str,
    pdir: Path,
    timeline: dict[str, Any],
    scenes: list[dict[str, Any]],
    project_data: dict[str, Any],
) -> dict[str, Any]:
    events = timeline.get("events") or []
    beats = timeline.get("beats") or []

    def _scene_for_time(t: float) -> tuple[int | None, str]:
        for sc in scenes:
            if sc.get("isBonus"):
                continue
            if float(sc["start"]) <= t <= float(sc["end"]) + 0.05:
                return int(sc["sceneIndex"]), str(sc["title"])
        return None, ""

    def _beat_text_for_time(t: float) -> str:
        for b in beats:
            if float(b.get("start") or 0.0) <= t <= float(b.get("end") or 0.0) + 0.15:
                return str(b.get("text") or "")
        return ""

    cue_timeline: list[dict[str, Any]] = []
    by_sfx: dict[str, dict[str, Any]] = {}

    for idx, ev in enumerate(sorted(events, key=lambda x: float(x.get("t") or 0.0)), 1):
        sfx_name = str(ev.get("sfx") or ev.get("type") or "").strip().lower()
        if not sfx_name:
            continue
        t = round(float(ev.get("t") or 0.0), 2)
        gain = round(float(ev.get("gain") if ev.get("gain") is not None else 0.45), 2)
        pan = round(float(ev.get("pan") if ev.get("pan") is not None else 0.0), 2)
        label, category = _sfx_label_and_category(sfx_name)
        sc_idx, sc_title = _scene_for_time(t)
        beat_text = _beat_text_for_time(t)
        preview_url = f"/api/asset-review/sfx-audio/{sfx_name}"
        cue_id = f"{sfx_name}@{t:.2f}"
        cue = {
            "cueIndex": idx,
            "id": cue_id,
            "t": t,
            "timecode": _fmt_time(t),
            "sfx": sfx_name,
            "label": label,
            "category": category,
            "gain": gain,
            "pan": pan,
            "sceneIndex": sc_idx,
            "sceneTitle": sc_title,
            "beatText": beat_text[:100],
            "previewUrl": preview_url,
        }
        cue_timeline.append(cue)

        entry = by_sfx.setdefault(sfx_name, {
            "id": sfx_name,
            "label": label,
            "category": category,
            "count": 0,
            "gains": [],
            "occurrences": [],
            "previewUrl": preview_url,
        })
        entry["count"] += 1
        entry["gains"].append(gain)
        entry["occurrences"].append({
            "t": t,
            "timecode": _fmt_time(t),
            "sceneIndex": sc_idx,
            "sceneTitle": sc_title,
            "gain": gain,
            "pan": pan,
            "beatText": beat_text[:100],
        })

    catalog: list[dict[str, Any]] = []
    for entry in by_sfx.values():
        gains = entry.pop("gains")
        entry["avgGain"] = round(sum(gains) / len(gains), 2) if gains else 0.0
        catalog.append(entry)
    catalog.sort(key=lambda c: (0 if c["category"] == "battle_sfx" else 1, -c["count"], c["id"]))

    # Audio tracks (voiceover, master mix, foley, BGM)
    audio_tracks: list[dict[str, Any]] = []
    for tid, rel, label in (
        ("master_mix", "audio/master_mix.wav", "Master Mix (-14 LUFS)"),
        ("voice", "audio/voice.wav", "Narration Voiceover"),
        ("foley", "audio/foley.wav", "Combined SFX / Foley Track"),
    ):
        fp = pdir / rel
        if fp.is_file():
            audio_tracks.append({
                "id": tid,
                "label": label,
                "filePath": rel,
                "sizeMb": round(fp.stat().st_size / (1024 * 1024), 2),
                "url": _media_url(pid, rel, fp),
            })

    music_cfg = ((project_data.get("settings") or {}).get("music") or {})
    bgm_rel = str(music_cfg.get("path") or "").replace("\\", "/").strip()
    if bgm_rel:
        bgm_abs = ROOT / bgm_rel
        if bgm_abs.is_file():
            audio_tracks.append({
                "id": "bgm",
                "label": f"BGM: {bgm_abs.name}",
                "filePath": bgm_rel,
                "sizeMb": round(bgm_abs.stat().st_size / (1024 * 1024), 2),
                "url": f"/api/asset-review/projects/{pid}/bgm",
                "meta": f"vol={music_cfg.get('volume', 0.14)}, lowpass={music_cfg.get('lowpass_hz', 2200)} Hz",
            })

    return {
        "audioTracks": audio_tracks,
        "catalog": catalog,
        "timeline": cue_timeline,
        "totalCues": len(cue_timeline),
    }


def _extract_other_assets(pid: str, pdir: Path) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    broll_manifest = _read_json_if_exists(pdir / "assets" / "broll" / "broll_manifest.json", [])
    broll_meta = {str(x.get("id") or ""): x for x in broll_manifest if isinstance(x, dict)}

    def _add_file(rel: str, label: str, kind: str, media_type: str = "image", meta: str = "") -> None:
        fp = pdir / rel
        if fp.is_file():
            items.append({
                "id": rel.replace("\\", "/"),
                "label": label,
                "kind": kind,
                "mediaType": media_type,
                "filePath": rel.replace("\\", "/"),
                "meta": meta,
                "url": _media_url(pid, rel, fp),
            })

    # Thumbnails & posters
    _add_file("output/thumbnail.png", "Primary Thumbnail", "thumbnail")
    _add_file("thumbnail.png", "Project Thumbnail", "thumbnail")
    _add_file("output/poster.webp", "Poster Image", "thumbnail")
    thumbs_dir = pdir / "output" / "thumbnails"
    if thumbs_dir.is_dir():
        for f in sorted(thumbs_dir.iterdir()):
            if f.is_file() and f.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
                _add_file(f"output/thumbnails/{f.name}", f"Thumbnail: {f.stem}", "thumbnail")

    # Contact sheets & motion strips
    _add_file("storyboard/contact_sheet.png", "Storyboard Contact Sheet", "qa")
    _add_file("storyboard/motion_strip.png", "Motion Verification Strip", "qa")

    # Maps
    maps_dir = pdir / "assets" / "maps"
    if maps_dir.is_dir():
        for f in sorted(maps_dir.iterdir()):
            if f.is_file() and f.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
                _add_file(f"assets/maps/{f.name}", f"Map: {f.stem}", "map")

    # Satellite terrains
    terr_dir = pdir / "assets" / "terrain"
    if terr_dir.is_dir():
        for f in sorted(terr_dir.iterdir()):
            if f.is_file() and "_sat_raw" in f.name and f.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
                _add_file(f"assets/terrain/{f.name}", f"Terrain: {f.stem.replace('_sat_raw', '')}", "terrain")

    # AI B-Roll clips & keyframes
    broll_dir = pdir / "assets" / "broll"
    if broll_dir.is_dir():
        for f in sorted(broll_dir.iterdir()):
            if not f.is_file():
                continue
            ext = f.suffix.lower()
            if ext == ".mp4":
                bm = broll_meta.get(f.stem, {})
                mtxt = f"{bm.get('scene', '')} · {bm.get('start', '')}s–{bm.get('end', '')}s".strip(" ·")
                _add_file(f"assets/broll/{f.name}", f"B-Roll Clip: {f.stem}", "broll", media_type="video", meta=mtxt)
            elif ext in (".png", ".jpg", ".jpeg", ".webp") and "_key" in f.name:
                _add_file(f"assets/broll/{f.name}", f"B-Roll Keyframe: {f.stem}", "broll", media_type="image")

    return items


def _load_comments(pdir: Path) -> dict[str, Any]:
    raw = _read_json_if_exists(pdir / "review_comments.json", {})
    if not isinstance(raw, dict):
        return {"overall": "", "items": {}, "updatedAt": ""}
    items = raw.get("items") if isinstance(raw.get("items"), dict) else {}
    clean_items = {str(k): str(v).strip() for k, v in items.items() if str(v or "").strip()}
    return {
        "overall": str(raw.get("overall") or "").strip(),
        "items": clean_items,
        "updatedAt": str(raw.get("updatedAt") or ""),
    }


def _save_comments(pdir: Path, overall: str, items: dict[str, str]) -> dict[str, Any]:
    clean_items = {str(k): str(v).strip() for k, v in (items or {}).items() if str(v or "").strip()}
    payload = {
        "overall": str(overall or "").strip(),
        "items": clean_items,
        "updatedAt": datetime.now().isoformat(timespec="seconds"),
    }
    atomic_write_json(pdir / "review_comments.json", payload)
    return payload


def _build_project_inventory(clean_pid: str, pdir: Path) -> dict[str, Any]:
    pj = _read_json_if_exists(pdir / "project.json", {})
    sb = _read_json_if_exists(pdir / "storyboard.json", {})
    tl = _read_json_if_exists(pdir / "audio" / "timeline.json", {})
    if not tl:
        tl = _read_json_if_exists(pdir / "timeline.json", {})
    scenes_json = _read_json_if_exists(pdir / "scenes" / "scenes.json", [])
    html_path = pdir / "index.html"
    html = html_path.read_text(encoding="utf-8", errors="replace") if html_path.is_file() else ""
    color_consts = _extract_color_consts(html) if html else {}

    scenes = _extract_scenes(clean_pid, pdir, sb, tl, scenes_json)
    portraits = _extract_portraits(clean_pid, pdir, html, tl, color_consts)
    castles = _extract_castles(clean_pid, pdir, html, scenes, color_consts) if html or (pdir / "assets" / "castles").is_dir() else []
    armies = _extract_armies(clean_pid, pdir, html, portraits, color_consts) if html else []
    sfx = _extract_sfx(clean_pid, pdir, tl, scenes, pj)
    other_assets = _extract_other_assets(clean_pid, pdir)
    comments = _load_comments(pdir)

    # Cross-link portraits & SFX counts into each scene
    scene_by_id = {sc["id"]: sc for sc in scenes}
    scene_by_idx = {int(sc["sceneIndex"]): sc for sc in scenes}
    for pr in portraits:
        seen_sc: set[str] = set()
        for app in pr.get("appearances") or []:
            sid = str(app.get("sceneId") or "")
            target = scene_by_id.get(sid)
            if not target:
                st = float(app.get("start") or 0.0)
                target = next((s for s in scenes if not s["isBonus"] and float(s["start"]) <= st <= float(s["end"]) + 0.2), None)
            if target and target["id"] not in seen_sc:
                seen_sc.add(target["id"])
                target["portraitsInScene"].append({"key": pr["key"], "name": pr["name"]})

    for cue in sfx.get("timeline") or []:
        sidx = cue.get("sceneIndex")
        if sidx is not None and int(sidx) in scene_by_idx:
            sc_list = scene_by_idx[int(sidx)]["sfxInScene"]
            if cue["sfx"] not in sc_list:
                sc_list.append(cue["sfx"])

    settings = pj.get("settings") if isinstance(pj.get("settings"), dict) else {}
    vid_settings = settings.get("video") if isinstance(settings.get("video"), dict) else {}
    voice_settings = settings.get("voice") if isinstance(settings.get("voice"), dict) else {}
    final_mp4 = pdir / "final" / f"{clean_pid}.mp4"
    duration = float(tl.get("duration") or sb.get("duration") or pj.get("total_duration_seconds") or 0.0)

    return {
        "project": {
            "id": clean_pid,
            "title": str(pj.get("title") or sb.get("title") or tl.get("title") or clean_pid),
            "topic": str(pj.get("topic") or ""),
            "mode": str(settings.get("project_mode") or pj.get("project_mode") or ""),
            "styleId": str(settings.get("explainer_style") or sb.get("styleId") or vid_settings.get("visual_style") or ""),
            "duration": round(duration, 2),
            "durationFormatted": _fmt_time(duration),
            "fps": int(vid_settings.get("fps") or 30),
            "aspect": str(vid_settings.get("aspect_ratio") or sb.get("aspect") or "16:9"),
            "voiceProfile": str(tl.get("voiceProfile") or voice_settings.get("profile") or ""),
            "hasIndexHtml": html_path.is_file(),
            "hasFinalMp4": final_mp4.is_file(),
            "finalMp4Url": _media_url(clean_pid, f"final/{clean_pid}.mp4", final_mp4) if final_mp4.is_file() else None,
        },
        "portraits": portraits,
        "castles": castles,
        "scenes": scenes,
        "armies": armies,
        "sfx": sfx,
        "otherAssets": other_assets,
        "comments": comments,
    }


@router.get("/projects")
def list_review_projects() -> dict[str, Any]:
    """List video projects available for Asset & Scene Review."""
    items: list[dict[str, Any]] = []
    if not PROJECTS_DIR.is_dir():
        return {"projects": []}

    for entry in sorted(PROJECTS_DIR.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
        if not entry.is_dir() or entry.name.startswith(".") or entry.name == "explainer_demos" or entry.name == "specs":
            continue
        pj_path = entry / "project.json"
        if not pj_path.is_file():
            continue
        pj = _read_json_if_exists(pj_path, {})
        sb = _read_json_if_exists(entry / "storyboard.json", {})
        tl = _read_json_if_exists(entry / "audio" / "timeline.json", {})
        portraits_dir = entry / "assets" / "portraits"
        portrait_count = (
            sum(1 for f in portraits_dir.iterdir() if f.is_file() and f.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"))
            if portraits_dir.is_dir() else 0
        )
        scene_count = len(sb.get("scenes") or []) or len(tl.get("chapters") or [])
        comments = _load_comments(entry)
        comment_count = len(comments["items"]) + (1 if comments["overall"] else 0)
        settings = pj.get("settings") if isinstance(pj.get("settings"), dict) else {}
        vid_settings = settings.get("video") if isinstance(settings.get("video"), dict) else {}
        has_index = (entry / "index.html").is_file()
        has_tl = (entry / "audio" / "timeline.json").is_file()
        has_final = (entry / "final" / f"{entry.name}.mp4").is_file()
        duration = float(tl.get("duration") or sb.get("duration") or pj.get("total_duration_seconds") or 0.0)
        items.append({
            "id": entry.name,
            "title": str(pj.get("title") or sb.get("title") or entry.name),
            "style_id": str(settings.get("explainer_style") or sb.get("styleId") or vid_settings.get("visual_style") or ""),
            "mode": str(settings.get("project_mode") or pj.get("project_mode") or ""),
            "duration": round(duration, 2),
            "scene_count": scene_count,
            "portrait_count": portrait_count,
            "has_index_html": has_index,
            "has_timeline": has_tl,
            "has_final_mp4": has_final,
            "comment_count": comment_count,
            "updated_at": str(pj.get("updated_at") or ""),
        })

    # Prioritize explainer/asset-rich projects softly by keeping mtime sort (newest first)
    return {"projects": items}


@router.get("/projects/{project_id}")
def get_project_asset_review(project_id: str) -> dict[str, Any]:
    """Return full asset review inventory (portraits, castles, scenes, armies, SFX, outputs, comments)."""
    clean_pid, pdir = _validate_project_id(project_id)
    return _build_project_inventory(clean_pid, pdir)


@router.put("/projects/{project_id}/comments")
def save_project_review_comments(project_id: str, req: ReviewCommentsPayload) -> dict[str, Any]:
    """Persist per-item review comments to projects/<id>/review_comments.json."""
    clean_pid, pdir = _validate_project_id(project_id)
    saved = _save_comments(pdir, req.overall, req.items)
    count = len(saved["items"]) + (1 if saved["overall"] else 0)
    return {"ok": True, "projectId": clean_pid, "comment_count": count, "comments": saved}


@router.post("/projects/{project_id}/build-edit-prompt")
def build_review_edit_prompt(project_id: str, req: BuildPromptPayload) -> dict[str, Any]:
    """Save comments and compile all non-empty review comments into a ready-to-paste batch edit prompt."""
    clean_pid, pdir = _validate_project_id(project_id)
    existing = _load_comments(pdir)
    overall = existing["overall"] if req.overall is None else req.overall
    items = existing["items"] if req.items is None else req.items
    saved = _save_comments(pdir, overall, items)

    inv = _build_project_inventory(clean_pid, pdir)
    proj = inv["project"]
    clean_items = saved["items"]
    comment_count = len(clean_items) + (1 if saved["overall"] else 0)

    if comment_count == 0:
        return {"ok": True, "projectId": clean_pid, "comment_count": 0, "prompt": ""}

    portrait_map = {f"portrait:{p['id']}": p for p in inv["portraits"]}
    castle_map = {f"castle:{c['id']}": c for c in inv["castles"]}
    scene_map = {f"scene:{s['id']}": s for s in inv["scenes"]}
    army_map = {f"army:{a['id']}": a for a in inv["armies"]}
    sfx_map = {f"sfx:{s['id']}": s for s in inv["sfx"]["catalog"]}
    sfxcue_map = {f"sfxcue:{c['id']}": c for c in inv["sfx"]["timeline"]}
    audio_map = {f"audio:{t['id']}": t for t in inv["sfx"]["audioTracks"]}
    asset_map = {f"asset:{o['id']}": o for o in inv["otherAssets"]}

    lines: list[str] = [
        f"# Video Edit Request — `{clean_pid}`",
        f"**Title**: {proj['title']}",
        f"**Project Directory**: `projects/{clean_pid}/`",
        f"**Style**: `{proj['styleId'] or 'default'}` · **Duration**: {proj['durationFormatted']} ({proj['duration']}s) · **Voice**: `{proj['voiceProfile'] or 'default'}`",
        "",
        "Please apply **ALL** of the following requested edits in one batch, then rebuild affected previews/audio and verify before final render:",
        "",
    ]

    if saved["overall"]:
        lines.extend([
            "## Overall Notes",
            saved["overall"],
            "",
        ])

    def _emit_group(heading: str, prefix: str, meta_map: dict[str, dict[str, Any]], fmt_fn) -> None:
        matched = [(k, v) for k, v in clean_items.items() if k.startswith(prefix)]
        if not matched:
            return
        lines.append(f"## {heading}")
        for k, comment in matched:
            meta = meta_map.get(k)
            lines.append(fmt_fn(k, meta, comment))
        lines.append("")

    _emit_group(
        "Portraits",
        "portrait:",
        portrait_map,
        lambda k, m, c: (
            f"- **{m['name']}** (`{m['id']}`, file: `projects/{clean_pid}/{m['filePath']}`"
            + (f", appears: {m['timecode']}" if m.get("timecode") else "")
            + (f", `index.html:{m['lineNumber']}`" if m.get("lineNumber") else "")
            + f"): {c}"
            if m else f"- **`{k}`**: {c}"
        ),
    )

    _emit_group(
        "Castles",
        "castle:",
        castle_map,
        lambda k, m, c: (
            f"- **{m['name']}** (`{m['varName'] or m['id']}`, {m['world']}, faction: {m['factionLabel']}, scale: {m['scale']}"
            + (f", `projects/{clean_pid}/{m['filePath']}:{m['lineNumber']}`" if m.get("lineNumber") else "")
            + f"): {c}"
            if m else f"- **`{k}`**: {c}"
        ),
    )

    _emit_group(
        "Scenes & Duration",
        "scene:",
        scene_map,
        lambda k, m, c: (
            f"- **Scene {m['sceneIndex']}: {m['title']}** (`{m['id']}`, {m['timeRange']}, duration: **{m['duration']}s**"
            + (f", img: `projects/{clean_pid}/{m['imagePath']}`" if m.get("imagePath") else "")
            + f"): {c}"
            if m else f"- **`{k}`**: {c}"
        ),
    )

    _emit_group(
        "Armies & Formations",
        "army:",
        army_map,
        lambda k, m, c: (
            f"- **{m['name']}** (`{m['unitKey']}`, {m['factionLabel']}, clan: `{m['clan']}`, count: {m['count']}, type: {m['unitType']}"
            + (f", `projects/{clean_pid}/{m['filePath']}:{m['lineNumber']}`" if m.get("lineNumber") else "")
            + f"): {c}"
            if m else f"- **`{k}`**: {c}"
        ),
    )

    _emit_group(
        "Audio Tracks",
        "audio:",
        audio_map,
        lambda k, m, c: (
            f"- **{m['label']}** (`{m['filePath']}`): {c}"
            if m else f"- **`{k}`**: {c}"
        ),
    )

    _emit_group(
        "SFX Catalog",
        "sfx:",
        sfx_map,
        lambda k, m, c: (
            f"- **`{m['id']}`** ({m['label']}, used ×{m['count']}, avg gain: {m['avgGain']}, times: "
            + ", ".join(o["timecode"] for o in m["occurrences"][:6])
            + (f" +{len(m['occurrences']) - 6} more" if len(m["occurrences"]) > 6 else "")
            + f"): {c}"
            if m else f"- **`{k}`**: {c}"
        ),
    )

    _emit_group(
        "SFX Timeline Cues",
        "sfxcue:",
        sfxcue_map,
        lambda k, m, c: (
            f"- **@{m['timecode']}** `{m['sfx']}` ({m['label']}, Scene {m['sceneIndex'] or '?'}, gain: {m['gain']}, pan: {m['pan']}): {c}"
            if m else f"- **`{k}`**: {c}"
        ),
    )

    _emit_group(
        "Maps, Terrains, B-Roll & Outputs",
        "asset:",
        asset_map,
        lambda k, m, c: (
            f"- **{m['label']}** (`projects/{clean_pid}/{m['filePath']}`): {c}"
            if m else f"- **`{k}`**: {c}"
        ),
    )

    known_prefixes = ("portrait:", "castle:", "scene:", "army:", "audio:", "sfx:", "sfxcue:", "asset:")
    other_comments = [(k, v) for k, v in clean_items.items() if not k.startswith(known_prefixes)]
    if other_comments:
        lines.append("## Other Comments")
        for k, v in other_comments:
            lines.append(f"- **`{k}`**: {v}")
        lines.append("")

    lines.extend([
        "---",
        "### Verification Checklist",
        f"1. Apply all requested edits cleanly inside `projects/{clean_pid}/` (and regenerate `audio/master_mix.wav` at -14 LUFS if audio/SFX/timing changed).",
        "2. Re-capture affected storyboard previews (and 3D close-ups if castles/armies changed).",
        "3. Run `readcheck.mjs` if `index.html` visuals or labels changed.",
        "4. Report a concise summary of each edit made so I can review again.",
    ])

    return {
        "ok": True,
        "projectId": clean_pid,
        "comment_count": comment_count,
        "prompt": "\n".join(lines),
    }


def _onepole_bp(samples: list[float], low_hz: float, high_hz: float) -> list[float]:
    # Lightweight pure-stdlib bandpass (1-pole HP + 1-pole LP) for Foley preview synthesis
    hp_rc = 1.0 / (2.0 * math.pi * max(20.0, low_hz))
    lp_rc = 1.0 / (2.0 * math.pi * max(low_hz + 40.0, high_hz))
    dt = 1.0 / SR
    hp_a = hp_rc / (hp_rc + dt)
    lp_a = dt / (lp_rc + dt)
    out = [0.0] * len(samples)
    prev_x = 0.0
    prev_hp = 0.0
    prev_lp = 0.0
    for i, x in enumerate(samples):
        hp = hp_a * (prev_hp + x - prev_x)
        prev_x = x
        prev_hp = hp
        lp = prev_lp + lp_a * (hp - prev_lp)
        prev_lp = lp
        out[i] = lp
    return out


def _synth_foley_wav(kind: str, out_path: Path) -> None:
    rng = random.Random(42)
    k = kind.lower().strip()
    left: list[float]
    right: list[float]

    def _noise(n: int) -> list[float]:
        return [rng.gauss(0.0, 0.7) for _ in range(n)]

    if k == "whoosh":
        n = int(0.42 * SR)
        swept = _onepole_bp(_noise(n), 220.0, 2200.0)
        left = [swept[i] * (math.sin(math.pi * i / n) ** 1.8) * (1.0 - 0.55 * i / n) * 0.65 for i in range(n)]
        right = [swept[i] * (math.sin(math.pi * i / n) ** 1.8) * (0.45 + 0.55 * i / n) * 0.65 for i in range(n)]
    elif k == "paper_flip":
        n = int(0.32 * SR)
        crinkle = _onepole_bp(_noise(n), 1100.0, 5200.0)
        mono = [
            crinkle[i] * (math.sin(math.pi * i / n) ** 0.9) * (0.65 + 0.35 * math.sin(2 * math.pi * 12.0 * i / SR)) * 0.6
            for i in range(n)
        ]
        left = right = mono
    elif k in ("click", "ui_click"):
        n = int(0.06 * SR)
        mono = [
            (math.sin(2 * math.pi * 1850.0 * (i / SR)) * 0.65 + math.sin(2 * math.pi * 3400.0 * (i / SR)) * 0.35)
            * math.exp(-(i / SR) * 120.0) * 0.48
            for i in range(n)
        ]
        left = right = mono
    elif k == "keystroke":
        n = int(0.05 * SR)
        nz = _onepole_bp(_noise(n), 900.0, 4200.0)
        mono = [nz[i] * math.exp(-(i / SR) * 140.0) * 0.7 for i in range(n)]
        left = right = mono
    elif k == "marker":
        n = int(0.30 * SR)
        nz = _onepole_bp(_noise(n), 1400.0, 4800.0)
        mono = [nz[i] * (math.sin(math.pi * i / n) ** 0.7) * 0.55 for i in range(n)]
        left = right = mono
    elif k == "radar_ping":
        n = int(0.55 * SR)
        mono = [math.sin(2 * math.pi * 1120.0 * (i / SR)) * math.exp(-(i / SR) * 7.5) * 0.42 for i in range(n)]
        left = right = mono
    elif k == "data_tick":
        n = int(0.04 * SR)
        mono = [math.sin(2 * math.pi * 2400.0 * (i / SR)) * math.exp(-(i / SR) * 140.0) * 0.36 for i in range(n)]
        left = right = mono
    elif k == "glitch":
        n = int(0.18 * SR)
        nz = _onepole_bp(_noise(n), 600.0, 6200.0)
        mono = [nz[i] * (0.55 if math.sin(24.0 * i / n) > 0 else 0.0) for i in range(n)]
        left = right = mono
    elif k == "shutter":
        n = int(0.10 * SR)
        nz = _onepole_bp(_noise(n), 1200.0, 6500.0)
        mono = []
        for i in range(n):
            t = i / SR
            env = math.exp(-t * 110.0) + (0.6 * math.exp(-(t - 0.035) * 120.0) if t >= 0.035 else 0.0)
            mono.append(nz[i] * env * 0.65)
        left = right = mono
    elif k == "riser":
        n = int(0.85 * SR)
        shimmer = _onepole_bp(_noise(n), 450.0, 4200.0)
        phase = 0.0
        mono = []
        for i in range(n):
            u = i / n
            freq = 130.0 * (4.0 ** (u ** 1.7))
            phase += 2.0 * math.pi * freq / SR
            env = (u ** 1.5) * ((1.0 - u) ** 0.14)
            mono.append((math.sin(phase) * 0.55 + shimmer[i] * (u ** 2.2) * 0.35) * env * 0.46)
        left = right = mono
    elif k in ("sub_drop", "impact", "stomp"):
        n = int(0.55 * SR)
        thump = _onepole_bp(_noise(n), 60.0, 260.0)
        phase = 0.0
        mono = []
        for i in range(n):
            t = i / SR
            freq = 44.0 + 110.0 * math.exp(-t * 14.0)
            phase += 2.0 * math.pi * freq / SR
            sig = math.sin(phase) * math.exp(-t * 5.2) + thump[i] * math.exp(-t * 18.0) * 0.45
            mono.append(math.tanh(sig * 1.35) * 0.55)
        left = right = mono
    elif k == "stamp":
        n = int(0.24 * SR)
        slap = _onepole_bp(_noise(n), 300.0, 2800.0)
        mono = [
            (math.sin(2 * math.pi * (120.0 * math.exp(-(i / SR) * 10.0)) * (i / SR)) * math.exp(-(i / SR) * 24.0) * 0.7
             + slap[i] * math.exp(-(i / SR) * 48.0) * 0.55) * 0.55
            for i in range(n)
        ]
        left = right = mono
    elif k == "pop":
        n = int(0.14 * SR)
        phase = 0.0
        mono = []
        for i in range(n):
            t = i / SR
            freq = 160.0 + 460.0 * math.exp(-t * 42.0)
            phase += 2.0 * math.pi * freq / SR
            mono.append(math.sin(phase) * math.exp(-t * 32.0) * 0.52)
        left = right = mono
    else:
        n = int(0.45 * SR)
        mono = [
            (math.sin(2 * math.pi * 880.0 * (i / SR)) + 0.5 * math.sin(2 * math.pi * 1320.0 * (i / SR)))
            * math.exp(-(i / SR) * 8.0) * 0.38
            for i in range(n)
        ]
        left = right = mono

    out_path.parent.mkdir(parents=True, exist_ok=True)
    frames = bytearray()
    for l_val, r_val in zip(left, right):
        lv = max(-32767, min(32767, int(max(-0.99, min(0.99, l_val)) * 32767.0)))
        rv = max(-32767, min(32767, int(max(-0.99, min(0.99, r_val)) * 32767.0)))
        frames.extend(struct.pack("<hh", lv, rv))
    with wave.open(str(out_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(bytes(frames))


@router.get("/sfx-audio/{sfx_name}")
def get_sfx_preview_audio(sfx_name: str) -> FileResponse:
    """Serve cached or synthesized 48 kHz WAV audio preview for an SFX cue."""
    clean = (sfx_name or "").strip().lower()
    if not clean or not _SFX_NAME_RE.fullmatch(clean):
        raise HTTPException(status_code=400, detail="Invalid sfx_name")

    candidates = [
        DATA_DIR / "sfx" / "battle" / f"{clean}.wav",
        DATA_DIR / "sfx" / f"{clean}.wav",
        SFX_PREVIEW_CACHE_DIR / f"{clean}.wav",
    ]
    for cand in candidates:
        if cand.is_file():
            return FileResponse(str(cand), media_type="audio/wav")

    if clean in FOLEY_LABELS:
        out_wav = SFX_PREVIEW_CACHE_DIR / f"{clean}.wav"
        _synth_foley_wav(clean, out_wav)
        return FileResponse(str(out_wav), media_type="audio/wav")

    raise HTTPException(status_code=404, detail=f"SFX audio not found for '{clean}'")


@router.get("/projects/{project_id}/bgm")
def get_project_bgm_audio(project_id: str) -> FileResponse:
    """Serve the project's configured BGM track safely from data/music."""
    clean_pid, pdir = _validate_project_id(project_id)
    pj = _read_json_if_exists(pdir / "project.json", {})
    bgm_rel = str(((pj.get("settings") or {}).get("music") or {}).get("path") or "").replace("\\", "/").strip()
    if not bgm_rel:
        raise HTTPException(status_code=404, detail="No BGM configured for this project")
    if bgm_rel.startswith("data/music/"):
        sub = bgm_rel[len("data/music/"):]
    else:
        sub = Path(bgm_rel).name
    target = resolve_under(DATA_DIR / "music", sub)
    if not target.is_file():
        raise HTTPException(status_code=404, detail="BGM audio file not found")
    ext = target.suffix.lower()
    mt = "audio/wav" if ext == ".wav" else "audio/mpeg"
    return FileResponse(str(target), media_type=mt)


@router.post("/projects/{project_id}/capture-3d-assets")
def capture_3d_asset_previews(project_id: str) -> dict[str, Any]:
    """Capture crisp 3D studio close-up PNGs of castles and army formations without touching index.html on disk."""
    clean_pid, pdir = _validate_project_id(project_id)
    html_path = pdir / "index.html"
    if not html_path.is_file():
        raise HTTPException(status_code=400, detail="Project has no index.html for 3D preview capture.")
    if not shutil.which("node"):
        raise HTTPException(status_code=503, detail="Node.js is not available on PATH.")

    html = html_path.read_text(encoding="utf-8", errors="replace")
    sb = _read_json_if_exists(pdir / "storyboard.json", {})
    tl = _read_json_if_exists(pdir / "audio" / "timeline.json", {})
    color_consts = _extract_color_consts(html)
    scenes = _extract_scenes(clean_pid, pdir, sb, tl, [])
    portraits = _extract_portraits(clean_pid, pdir, html, tl, color_consts)
    castles = [c for c in _extract_castles(clean_pid, pdir, html, scenes, color_consts) if c.get("varName")]
    armies = [a for a in _extract_armies(clean_pid, pdir, html, portraits, color_consts) if a.get("varName")]

    if not castles and not armies:
        return {"ok": True, "captured_castles": 0, "captured_armies": 0, "errors": [], "message": "No 3D castles or armies detected in index.html."}

    out_dir = pdir / "review_previews"
    out_dir.mkdir(parents=True, exist_ok=True)

    # Choose a battle preview timestamp where army matrices are actively populated
    battle_time = 210.0
    if scenes:
        # Pick scene ~4 (battlefield deployment) or midpoint of video
        mid_scene = scenes[min(3, len(scenes) - 1)]
        if mid_scene.get("previewTime"):
            battle_time = float(mid_scene["previewTime"])
        elif tl.get("duration"):
            battle_time = float(tl["duration"]) * 0.5

    castle_spec = [{"id": c["id"], "varName": c["varName"], "out": str((out_dir / f"castle_{c['id']}.png").resolve())} for c in castles]
    army_spec = [{"id": a["id"], "varName": a["varName"], "isUnitsDict": bool(a.get("isUnitsDict")), "out": str((out_dir / f"army_{a['id']}.png").resolve())} for a in armies]

    castle_entries_js = ", ".join(
        f"{json.dumps(c['id'])}: (typeof {c['varName']} !== 'undefined' ? {c['varName']} : null)"
        for c in castles if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", c["varName"])
    )
    army_array_entries_js = ", ".join(
        f"{json.dumps(a['id'])}: (typeof {a['varName']} !== 'undefined' ? {a['varName']} : null)"
        for a in armies if not a.get("isUnitsDict") and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", a["varName"])
    )

    hook_js = f"""
window.__AR_CAPTURE__ = {{
  THREE: typeof THREE !== 'undefined' ? THREE : null,
  renderer: typeof renderer !== 'undefined' ? renderer : null,
  scene: typeof scene !== 'undefined' ? scene : null,
  castles: {{ {castle_entries_js} }},
  units: typeof UNITS !== 'undefined' ? UNITS : null,
  armyArrays: {{ {army_array_entries_js} }},
}};
"""

    node_script = f"""
import fs from "node:fs";
import {{ startStaticServer, REPO_ROOT }} from {json.dumps((EXPLAINER_ROOT / "core/render/server.mjs").as_uri())};
import {{ launchHeadlessBrowser }} from {json.dumps((EXPLAINER_ROOT / "core/render/browser.mjs").as_uri())};

const castles = {json.dumps(castle_spec)};
const armies = {json.dumps(army_spec)};
const hookSnippet = {json.dumps(hook_js)};
const battleTime = {json.dumps(battle_time)};

const srv = await startStaticServer({{ rootDir: REPO_ROOT, extraMount: {json.dumps(str(pdir))} }});
const browser = await launchHeadlessBrowser();
const summary = {{ captured_castles: 0, captured_armies: 0, errors: [] }};

try {{
  const ctx = await browser.newContext({{ viewport: {{ width: 960, height: 540 }}, deviceScaleFactor: 1 }});
  const page = await ctx.newPage();

  await page.route("**/external/index.html*", async (route) => {{
    const resp = await route.fetch();
    let body = await resp.text();
    if (body.includes("stage.start(")) {{
      body = body.replace("stage.start(", hookSnippet + "\\nstage.start(");
    }} else {{
      summary.errors.push("Could not locate stage.start( anchor in index.html");
    }}
    await route.fulfill({{ response: resp, body, headers: {{ ...resp.headers(), "content-type": "text/html; charset=utf-8" }} }});
  }});

  await page.goto(`${{srv.baseUrl}}/external/index.html?aspect=16:9&capture=1`, {{ waitUntil: "networkidle" }});
  await page.waitForFunction(() => window.READY === true && typeof window.seekTo === "function", null, {{ timeout: 30000 }});
  await page.evaluate((t) => window.seekTo(t), battleTime);

  const okHook = await page.evaluate(() => Boolean(window.__AR_CAPTURE__ && window.__AR_CAPTURE__.THREE && window.__AR_CAPTURE__.renderer));
  if (!okHook) {{
    throw new Error("Capture hook did not expose THREE/renderer");
  }}

  // Prepare dedicated studio scene inside the page reusing the SAME WebGLRenderer
  await page.evaluate(() => {{
    const cap = window.__AR_CAPTURE__;
    const THREE = cap.THREE;
    const renderer = cap.renderer;
    cap.origSize = renderer.getSize(new THREE.Vector2());
    cap.origPixelRatio = renderer.getPixelRatio();
    renderer.setPixelRatio(1);
    renderer.setSize(512, 320, false);

    const studioScene = new THREE.Scene();
    studioScene.background = new THREE.Color("#111a2c");
    const hemi = new THREE.HemisphereLight(0xdce8ff, 0x263248, 1.35);
    const key = new THREE.DirectionalLight(0xfff1d6, 2.2);
    key.position.set(4, 6, 5);
    const rim = new THREE.DirectionalLight(0x7cc4ff, 0.95);
    rim.position.set(-5, 3, -4);
    studioScene.add(hemi, key, rim);

    const ped = new THREE.Mesh(
      new THREE.CylinderGeometry(1.0, 1.08, 0.06, 40),
      new THREE.MeshStandardMaterial({{ color: 0x1e293b, roughness: 0.85, metalness: 0.08 }})
    );
    ped.position.y = -0.03;
    studioScene.add(ped);

    const studioCam = new THREE.PerspectiveCamera(34, 512 / 320, 0.02, 100);
    cap.studioScene = studioScene;
    cap.studioCam = studioCam;
    cap.pedestal = ped;

    cap.computeAccurateBox = (obj) => {{
      const box = new THREE.Box3();
      const tmpBox = new THREE.Box3();
      const m4 = new THREE.Matrix4();
      const pos = new THREE.Vector3();
      const quat = new THREE.Quaternion();
      const scl = new THREE.Vector3();
      const localBox = new THREE.Box3();
      let found = false;

      obj.updateMatrixWorld(true);
      obj.traverse((child) => {{
        if (!child.visible) return;
        if (child.isInstancedMesh && child.geometry) {{
          if (!child.geometry.boundingBox) child.geometry.computeBoundingBox();
          const gb = child.geometry.boundingBox;
          if (!gb) return;
          for (let i = 0; i < child.count; i++) {{
            child.getMatrixAt(i, m4);
            m4.decompose(pos, quat, scl);
            if (scl.x < 0.01 && scl.y < 0.01 && scl.z < 0.01) continue;
            if (pos.y < -1.5) continue;
            localBox.copy(gb).applyMatrix4(m4).applyMatrix4(child.matrixWorld);
            if (!found) {{ box.copy(localBox); found = true; }} else {{ box.union(localBox); }}
          }}
        }} else if (child.isMesh && child.geometry) {{
          tmpBox.setFromObject(child);
          if (!tmpBox.isEmpty()) {{
            if (!found) {{ box.copy(tmpBox); found = true; }} else {{ box.union(tmpBox); }}
          }}
        }}
      }});
      return found ? box : null;
    }};

    cap.snapshotObject = (targetObj, isArmy) => {{
      if (!targetObj) return null;
      const origParent = targetObj.parent;
      const origPos = targetObj.position.clone();
      const origRot = targetObj.rotation.clone();
      const origScale = targetObj.scale.clone();
      const origVis = targetObj.visible;
      const origCull = new Map();

      cap.studioScene.add(targetObj);
      targetObj.visible = true;
      targetObj.traverse((child) => {{
        if (child.isMesh || child.isInstancedMesh) {{
          origCull.set(child, child.frustumCulled);
          child.frustumCulled = false;
        }}
      }});
      targetObj.position.set(0, 0, 0);
      targetObj.rotation.set(0, 0, 0);
      targetObj.updateMatrixWorld(true);

      let box = cap.computeAccurateBox(targetObj);
      if (!box || box.isEmpty()) {{
        for (const [child, val] of origCull.entries()) child.frustumCulled = val;
        if (origParent) origParent.add(targetObj);
        targetObj.position.copy(origPos);
        targetObj.rotation.copy(origRot);
        targetObj.scale.copy(origScale);
        targetObj.visible = origVis;
        return null;
      }}

      const center = box.getCenter(new THREE.Vector3());
      const size = box.getSize(new THREE.Vector3());
      const maxDim = Math.max(size.x, size.y, size.z, 0.25);

      // Re-center horizontally and ground cleanly onto pedestal
      targetObj.position.set(-center.x, -box.min.y, -center.z);
      targetObj.updateMatrixWorld(true);

      const pedRad = Math.max(0.55, Math.max(size.x, size.z) * 0.72);
      cap.pedestal.scale.set(pedRad, 1, pedRad);
      cap.pedestal.position.y = -0.03;

      const dist = maxDim * (isArmy ? 1.55 : 1.75);
      cap.studioCam.position.set(dist * 0.78, Math.max(size.y * 0.85, dist * 0.56), dist * 0.88);
      cap.studioCam.lookAt(0, Math.max(0.05, size.y * 0.42), 0);
      cap.studioCam.updateProjectionMatrix();

      renderer.render(cap.studioScene, cap.studioCam);
      const dataUrl = renderer.domElement.toDataURL("image/png");

      for (const [child, val] of origCull.entries()) child.frustumCulled = val;
      cap.studioScene.remove(targetObj);
      if (origParent) origParent.add(targetObj);
      targetObj.position.copy(origPos);
      targetObj.rotation.copy(origRot);
      targetObj.scale.copy(origScale);
      targetObj.visible = origVis;
      return dataUrl;
    }};
  }});

  for (const c of castles) {{
    try {{
      const dataUrl = await page.evaluate((id) => {{
        const cap = window.__AR_CAPTURE__;
        return cap.snapshotObject(cap.castles[id], false);
      }}, c.id);
      if (dataUrl && dataUrl.startsWith("data:image/png;base64,")) {{
        fs.writeFileSync(c.out, Buffer.from(dataUrl.slice(22), "base64"));
        summary.captured_castles++;
      }} else {{
        summary.errors.push(`castle:${{c.id}} empty snapshot`);
      }}
    }} catch (e) {{
      summary.errors.push(`castle:${{c.id}} ${{e.message}}`);
    }}
  }}

  for (const a of armies) {{
    try {{
      const dataUrl = await page.evaluate((spec) => {{
        const cap = window.__AR_CAPTURE__;
        const THREE = cap.THREE;
        if (spec.isUnitsDict && cap.units && cap.units[spec.varName]) {{
          const u = cap.units[spec.varName];
          if (typeof u.setPose === "function") {{
            try {{ u.setPose(0, 0, 0.35, 1.0, {{ bobAmt: 0.01, aliveFrac: 1, tintDefect: 0 }}); }} catch {{}}
          }}
          return cap.snapshotObject(u.grp || u, true);
        }}
        const arr = cap.armyArrays ? cap.armyArrays[spec.id] : null;
        if (!arr) return null;
        if (Array.isArray(arr)) {{
          const grp = new THREE.Group();
          const take = arr.slice(0, Math.min(4, arr.length));
          const saved = take.map(o => ({{ o, p: o.parent, pos: o.position.clone(), rot: o.rotation.clone(), vis: o.visible }}));
          take.forEach((o, i) => {{
            o.visible = true;
            o.position.set((i % 2 - 0.5) * 1.15, 0, (Math.floor(i / 2) - 0.5) * 0.95);
            o.rotation.set(0, 0.25, 0);
            grp.add(o);
          }});
          const url = cap.snapshotObject(grp, true);
          saved.forEach(s => {{
            if (s.p) s.p.add(s.o);
            s.o.position.copy(s.pos);
            s.o.rotation.copy(s.rot);
            s.o.visible = s.vis;
          }});
          return url;
        }}
        return cap.snapshotObject(arr.grp || arr, true);
      }}, a);
      if (dataUrl && dataUrl.startsWith("data:image/png;base64,")) {{
        fs.writeFileSync(a.out, Buffer.from(dataUrl.slice(22), "base64"));
        summary.captured_armies++;
      }} else {{
        summary.errors.push(`army:${{a.id}} empty snapshot`);
      }}
    }} catch (e) {{
      summary.errors.push(`army:${{a.id}} ${{e.message}}`);
    }}
  }}

  await ctx.close();
}} finally {{
  await browser.close();
  await srv.close();
}}
console.log(JSON.stringify(summary));
"""

    try:
        res = subprocess.run(
            ["node", "--input-type=module", "-e", node_script],
            cwd=str(EXPLAINER_ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=90,
        )
    except subprocess.TimeoutExpired as exc:
        raise HTTPException(status_code=504, detail="3D asset capture timed out after 90s") from exc

    if res.returncode != 0:
        raise HTTPException(status_code=500, detail=f"3D asset capture failed: {(res.stderr or res.stdout)[-800:]}")

    summary: dict[str, Any] = {"captured_castles": 0, "captured_armies": 0, "errors": []}
    for line in reversed((res.stdout or "").splitlines()):
        line = line.strip()
        if line.startswith("{") and line.endswith("}"):
            try:
                summary = json.loads(line)
                break
            except Exception:
                pass
    return {"ok": True, "projectId": clean_pid, **summary}
