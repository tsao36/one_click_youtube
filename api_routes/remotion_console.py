"""Remotion Studio Console (控制台) API endpoints.

Provides end-to-end customization for data-journalism Remotion videos:
- Reference YouTube video style analysis (yt-dlp + Gemini 4 Neon)
- Gemini 4 Neon structured script + visual storyboard generation
- Workspace TTS voice-over synthesis with frame-accurate subtitle timeline
- Avatar presenter integration (portrait / base video PiP overlay)
- Remotion 1080p background rendering with live progress polling
- Seamless registration as a workspace Project for YouTube Creator Studio upload
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from core.config import PROJECTS_DIR, ROOT
from core.logging_setup import log
from core.models import Asset, Scene, Status
from core.project_manager import Project

router = APIRouter(prefix="/api/remotion-console", tags=["remotion-console"])

REMOTION_DIR = ROOT / "remotion-video"
CONSOLE_PUBLIC_DIR = REMOTION_DIR / "public" / "console-jobs"
CONSOLE_PUBLIC_DIR.mkdir(parents=True, exist_ok=True)
AVATARS_DIR = ROOT / "data" / "avatars"

_RENDER_JOBS: dict[str, dict[str, Any]] = {}
_JOBS_LOCK = threading.Lock()

STYLE_PRESETS = [
    {
        "id": "jinleidian_dark",
        "name": "進壘點・暗黑數據戰情室 (y3WGs8btCMY)",
        "reference_url": "https://youtu.be/y3WGs8btCMY?si=tYp01daVBW_YM2AL",
        "description": "極致克制的深黑岩灰畫布、高對比白色洞察標題、橘紅訊號色標記異常值、151 筆斷崖圖與步驟架構卡。",
        "style": {
            "bg": "#080B10",
            "surface": "#111722",
            "primaryAccent": "#F97316",
            "secondaryAccent": "#3B82F6",
            "dangerAccent": "#EF4444",
            "emeraldAccent": "#10B981",
            "referenceLabel": "進壘點・暗黑數據戰情室",
        },
    },
    {
        "id": "vox_editorial",
        "name": "Vox・高對比編輯解說",
        "reference_url": "",
        "description": "深炭底色搭配鮮明芥末黃與鈷藍重點，節奏明快、強調關鍵數據反轉與拆解卡片。",
        "style": {
            "bg": "#0D0F12",
            "surface": "#171B22",
            "primaryAccent": "#FACC15",
            "secondaryAccent": "#38BDF8",
            "dangerAccent": "#F43F5E",
            "emeraldAccent": "#34D399",
            "referenceLabel": "Vox・高對比編輯解說",
        },
    },
    {
        "id": "visual_capitalist",
        "name": "Visual Capitalist・地緣熱力地圖",
        "reference_url": "",
        "description": "深藍戰情室風格，強化世界等值區域地圖、人均與佔比雙視角對比、清晰來源標註。",
        "style": {
            "bg": "#060D1A",
            "surface": "#0E1A2E",
            "primaryAccent": "#06B6D4",
            "secondaryAccent": "#F59E0B",
            "dangerAccent": "#EF4444",
            "emeraldAccent": "#10B981",
            "referenceLabel": "Visual Capitalist・地緣熱力地圖",
        },
    },
    {
        "id": "finance_terminal",
        "name": "宏觀財經・冷冽終端機",
        "reference_url": "",
        "description": "Bloomberg / 智庫終端美學，冷冽深黑底色與翠綠／琥珀雙訊號色，適合總經與市場解析。",
        "style": {
            "bg": "#07090D",
            "surface": "#10141C",
            "primaryAccent": "#10B981",
            "secondaryAccent": "#F59E0B",
            "dangerAccent": "#EF4444",
            "emeraldAccent": "#38BDF8",
            "referenceLabel": "宏觀財經・冷冽終端機",
        },
    },
]

SAMPLE_MILITARY_PROJECT = {
    "topic": "全球軍費真相：為什麼只看「總金額」會完全誤判世界局勢？",
    "title": "全球軍費真相：為什麼只看「總金額」會完全誤判世界局勢？",
    "duration_minutes": 5,
    "language": "Traditional Chinese",
    "reference_url": "https://youtu.be/y3WGs8btCMY?si=tYp01daVBW_YM2AL",
    "style_preset_id": "jinleidian_dark",
    "sample_video_url": "/remotion-out/global-military-spending-2025.mp4",
    "scenes": [
        {
            "id": "scene_1",
            "chapterLabel": "PROLOGUE // 三個世界第一",
            "eyebrow": "2025 全球軍費真相（資料：SIPRI 2026-04）",
            "title": "同一份報告，為什麼跑出三個完全不同的「世界第一」？",
            "badgeText": "濾鏡切換",
            "accentColor": "#F97316",
            "archetype": "world_map",
            "mapMode": "total",
            "focusIso": "840",
            "narration": "如果我問你，全世界最花錢養軍隊的國家是哪一個，你大概會毫不猶豫地回答美國。這沒錯，但如果換個算法，世界第一會瞬間變成烏克蘭；再換一個算法，冠軍又會變成以色列。同一份 2025 年全球軍費報告，為什麼會跑出三個完全不同的霸主？因為你選擇的統計尺規，會徹底改寫你看到的世界地圖。",
            "kpis": [
                {"value": "$9,544 億", "label": "#1 美國（總金額）", "sub": "全球近三分之一軍費", "color": "#F97316"},
                {"value": "39.6%", "label": "#1 烏克蘭（GDP 佔比）", "sub": "極限戰時經濟負擔", "color": "#EF4444"},
                {"value": "$5,108", "label": "#1 以色列（人均）", "sub": "平均每位國民年度成本", "color": "#06B6D4"},
            ],
        },
        {
            "id": "scene_2",
            "chapterLabel": "01 // 2.887 兆全球總覽",
            "eyebrow": "SIPRI 2025 全球軍費資料庫（涵蓋 151 國）",
            "title": "2.887 兆美元創歷史新高，但前五強就吃掉 58%",
            "badgeText": "全球總覽",
            "accentColor": "#F97316",
            "archetype": "kpi_dashboard",
            "narration": "根據斯德哥爾摩國際和平研究所 SIPRI 公布的 2025 年最新數據，全球軍費總額已經衝上 2.887 兆美元，這不只是有紀錄以來的歷史新高，更是連續第十一年成長，相當於全人類把全球 GDP 的百分之 2.5，都投入了國防。光是最會花錢的前五個國家——美國、中國、俄羅斯、德國和印度，就吃掉了全球百分之 58 的軍費。",
            "kpis": [
                {"value": "$2.887 兆", "label": "2025 全球軍費總額", "sub": "SIPRI 有紀錄以來歷史新高", "color": "#F97316"},
                {"value": "連續 11 年", "label": "全球軍費不間斷成長", "sub": "冷戰結束後最長擴張週期", "color": "#EF4444"},
                {"value": "2.5%", "label": "佔全球 GDP 總量比例", "sub": "前五強合計 $1.686 兆（58%）", "color": "#3B82F6"},
            ],
            "calloutTitle": "前五大軍費國佔全球 58%・北約 32 國合計 $1.581 兆（55%）",
            "calloutBody": "只盯著總金額排行榜看，往往會漏掉背後最關鍵的地緣真相。",
        },
        {
            "id": "scene_3",
            "chapterLabel": "02 // 第一把尺：總金額規模",
            "eyebrow": "第一把尺｜絕對軍費規模（2025 SIPRI）",
            "title": "美國 9,544 億美元獨走全球，但只佔其 GDP 的 3.1%",
            "badgeText": "總金額排行",
            "accentColor": "#F97316",
            "archetype": "bar_ranking",
            "narration": "先看大家最熟悉的總金額榜單。美國依然是無法撼動的絕對霸主，2025 年花費高達 9,544 億美元，一家就佔了全球將近三分之一；排名第二的中國則是 3,355 億美元，不到美國的四成。但錢花得多不代表國家快被拖垮，美國軍費其實只佔 GDP 的百分之 3.1，中國更只佔了百分之 1.7。",
            "bars": [
                {"label": "美國", "value": 954.4, "displayValue": "$954.4 億", "note": "僅佔 GDP 3.1%", "highlight": True},
                {"label": "中國", "value": 335.5, "displayValue": "$335.5 億", "note": "僅佔 GDP 1.7%"},
                {"label": "俄羅斯", "value": 168.0, "displayValue": "$168.0 億", "note": "佔 GDP 7.5%"},
                {"label": "德國", "value": 116.0, "displayValue": "$116.0 億", "note": "佔 GDP 2.3%"},
                {"label": "印度", "value": 112.1, "displayValue": "$112.1 億", "note": "佔 GDP 2.3%"},
            ],
            "calloutTitle": "官方數字只是冰山一角：POGO 廣義帳本高達 $1.5 兆–$1.8 兆",
            "calloutBody": "計入退伍軍人照護、核武系統維護與情報國安撥款後，美國實際軍事相關開銷遠高於官方口徑。",
        },
        {
            "id": "scene_4",
            "chapterLabel": "03 // 第二把尺：GDP 佔比斷崖",
            "eyebrow": "第二把尺｜國防經濟負擔（151 國 GDP 佔比）",
            "title": "151 國裡的極端斷崖：除烏克蘭外無一國破 10%",
            "badgeText": "GDP 佔比 (%)",
            "accentColor": "#EF4444",
            "archetype": "cliff_distribution",
            "narration": "現在把濾鏡切換成 GDP 佔比，在 151 個被統計的國家裡，除了烏克蘭之外，沒有任何一個國家的軍費超過 GDP 的百分之 10。但烏克蘭在 2025 年高達驚人的百分之 39.6，比第二名阿爾及利亞的 8.8% 高出四倍以上，反觀英國 2.4%、德國 2.3%、法國 2.0%，戰時與和平時期差距一覽無遺。",
            "bars": [
                {"label": "烏克蘭", "value": 39.6, "displayValue": "39.6%", "note": "2026/6 再追加 1.56 兆赫里夫納", "highlight": True},
                {"label": "阿爾及利亞", "value": 8.8, "displayValue": "8.8%", "note": "全球第 2 名"},
                {"label": "以色列", "value": 7.8, "displayValue": "7.8%", "note": "全球第 3 名"},
                {"label": "俄羅斯", "value": 7.5, "displayValue": "7.5%", "note": "全球第 4 名"},
                {"label": "英國 / 德 / 法", "value": 2.4, "displayValue": "2.0%–2.4%", "note": "歐洲三大傳統經濟體"},
            ],
            "calloutTitle": "將近四成全國經濟產出直接投入戰場",
            "calloutBody": "151 個追蹤國家中，除烏克蘭外其餘 150 國全數低於 10% 警戒線。",
        },
        {
            "id": "scene_5",
            "chapterLabel": "04 // 第三把尺：人均軍費洗牌",
            "eyebrow": "第三把尺｜人均軍費支出（2025 SIPRI）",
            "title": "排行榜大洗牌：以色列每人 5,108 美元奪冠，中俄跌出前十",
            "badgeText": "人均支出 (USD)",
            "accentColor": "#06B6D4",
            "archetype": "bar_ranking",
            "narration": "再切換第三個濾鏡改看人均軍費，排行榜再次大洗牌。高居全球第一的是以色列，平均每人高達 5,108 美元；第二名是能源富裕的挪威 3,040 美元；第三名是新加坡 2,980 美元；美國反而退居第四，每人 2,755 美元。至於中國與俄羅斯，因為人口基數龐大，甚至連前十名都擠不進去。",
            "bars": [
                {"label": "以色列", "value": 5108, "displayValue": "$5,108", "note": "全球第 1・高強度區域威脅", "highlight": True},
                {"label": "挪威", "value": 3040, "displayValue": "$3,040", "note": "全球第 2・能源富裕高所得"},
                {"label": "新加坡", "value": 2980, "displayValue": "$2,980", "note": "全球第 3・領土狹小高度警戒"},
                {"label": "美國", "value": 2755, "displayValue": "$2,755", "note": "退居第 4・總額霸主"},
            ],
            "calloutTitle": "人口基數稀釋效應：中國與俄羅斯雙雙跌出人均前十名",
            "calloutBody": "高所得、低人口或面臨高強度區域威脅的小國，人均國防成本遠高於超大型國家。",
        },
        {
            "id": "scene_6",
            "chapterLabel": "05 // 光譜另一端：21 個無軍隊國家",
            "eyebrow": "光譜另一端｜無常備軍主權國家（康乃爾大學研究）",
            "title": "全球 21 國完全不設常備軍：安全未必等於軍隊規模",
            "badgeText": "21 個無軍隊國家",
            "accentColor": "#10B981",
            "archetype": "step_architecture",
            "narration": "在光譜的最另一端，根據康乃爾大學的研究整理，全世界有 21 個主權國家根本沒有常備軍。最經典的例子就是哥斯大黎加，早在 1948 年廢除軍隊並在隔年寫入憲法，把預算轉去投資教育與醫療。這些國家靠的不是運氣，而是地理屏障、完善的國內警政體系，以及雙邊防禦條約與區域同盟。",
            "steps": [
                {"step": "STEP 01", "title": "地理屏障", "desc": "島嶼、海洋或天然地形降低外部入侵風險", "color": "#06B6D4"},
                {"step": "STEP 02", "title": "國內警政體系", "desc": "以專業警察與海巡維持內部秩序與邊境安全", "color": "#3B82F6"},
                {"step": "STEP 03", "title": "雙邊條約與同盟", "desc": "透過外交協議與區域安全架構獲得外部防禦保障", "color": "#10B981"},
            ],
            "calloutTitle": "哥斯大黎加 1948 廢軍 → 1949 入憲：軍費 0% 轉向教育與醫療",
            "calloutBody": "透過結構化安全設計，超過 75 年維持長期和平與民主穩定。",
        },
        {
            "id": "scene_7",
            "chapterLabel": "06 // 三把尺觀察框架",
            "eyebrow": "三把尺整合框架｜如何正確解讀全球軍費地圖",
            "title": "把三把尺疊在一起看，才真正讀懂世界局勢",
            "badgeText": "結論框架",
            "accentColor": "#F97316",
            "archetype": "synthesis_matrix",
            "narration": "所以看總金額，你看到的是美中的全球投射能力；看 GDP 佔比，你看到的是烏克蘭與俄羅斯的經濟極限消耗；看人均支出，你看到的是以色列、挪威與新加坡的精銳防衛成本。下次看到某國軍費創下新高時，先問三個問題：它佔了多少 GDP、平均每人分攤多少、以及它的安全架構靠自己還是靠盟友？",
            "steps": [
                {"step": "尺規 01｜總金額", "title": "全球投射能力", "desc": "美國 $9,544 億・中國 $3,355 億，衡量硬體與跨洲投射規模", "color": "#F97316"},
                {"step": "尺規 02｜GDP 佔比", "title": "經濟極限消耗", "desc": "烏克蘭 39.6%・俄羅斯 7.5%，衡量備戰對經濟體質的擠壓", "color": "#EF4444"},
                {"step": "尺規 03｜人均支出", "title": "精銳防衛成本", "desc": "以色列 $5,108・挪威 $3,040・新加坡 $2,980，還原國民負擔", "color": "#06B6D4"},
            ],
            "calloutTitle": "資料來源：SIPRI (2026-04) ・ Visual Capitalist (2026-12-07) ・ POGO ・ Cornell University",
            "calloutBody": "把這三把尺疊在一起看，你才真正讀懂了這張全球軍費地圖。",
        },
    ],
}


def _ffprobe_duration(path: Path) -> float:
    res = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True, check=True,
    )
    return float(res.stdout.strip())


SUBTITLE_CJK_TARGET_MAX_CHARS = 24
SUBTITLE_CJK_HARD_MAX_CHARS = 26
_PROTECTED_SUB_TOKEN_RE = re.compile(r"[A-Za-z0-9]+(?:[.\-:%+][A-Za-z0-9]+)*")


def _split_long_cjk_clause(clause: str, max_chars: int = SUBTITLE_CJK_TARGET_MAX_CHARS) -> list[str]:
    """Recursively split an overlong CJK clause without cutting digits or English tokens."""
    clean = str(clause or "").strip()
    if not clean or len(clean) <= max_chars or not re.search(r"[\u4e00-\u9fff]", clean):
        return [clean] if clean else []

    protected_spans = [m.span() for m in _PROTECTED_SUB_TOKEN_RE.finditer(clean)]

    def _is_safe_pos(pos: int) -> bool:
        return not any(start < pos < end for start, end in protected_spans)

    mid = len(clean) // 2
    min_pos = max(4, len(clean) - max_chars)
    max_pos = min(len(clean) - 3, max_chars)
    if min_pos > max_pos:
        min_pos, max_pos = 2, len(clean) - 2

    # Prefer natural secondary breaks (、：；—–… or spaces) nearest to midpoint
    break_candidates = [
        i + 1
        for i, ch in enumerate(clean[:-1])
        if ch in "、：；—–…" or ch.isspace()
    ]
    safe_breaks = [p for p in break_candidates if min_pos <= p <= max_pos and _is_safe_pos(p)]
    if safe_breaks:
        split_at = min(safe_breaks, key=lambda p: abs(p - mid))
    else:
        # Balanced midpoint adjusted away from protected English/numeric tokens and trailing punctuation
        safe_positions = [
            p for p in range(min_pos, max_pos + 1)
            if _is_safe_pos(p) and clean[p] not in "，。！？；、：,.!?;:）」』】"
        ]
        if safe_positions:
            split_at = min(safe_positions, key=lambda p: abs(p - mid))
        else:
            all_safe = [p for p in range(1, len(clean)) if _is_safe_pos(p)]
            if not all_safe:
                return [clean]
            split_at = min(all_safe, key=lambda p: abs(p - mid))

    left = clean[:split_at].strip()
    right = clean[split_at:].strip()
    if not left or not right:
        return [clean]
    return _split_long_cjk_clause(left, max_chars) + _split_long_cjk_clause(right, max_chars)


def validate_subtitle_captions(
    captions: list[dict[str, Any]],
    max_cjk_chars: int = SUBTITLE_CJK_HARD_MAX_CHARS,
) -> list[str]:
    """Return human-readable violations for CJK subtitle lines exceeding max_cjk_chars or splitting digits."""
    violations: list[str] = []
    for idx, cap in enumerate(captions or []):
        txt = str((cap or {}).get("text") or "")
        if re.search(r"\d\s*\n\s*\d", txt):
            violations.append(f"cue #{idx + 1}: splits digits across lines ({txt!r})")
        for ln in txt.splitlines():
            s = ln.strip()
            if re.search(r"[\u4e00-\u9fff]", s) and len(s) > max_cjk_chars:
                violations.append(f"cue #{idx + 1}: CJK line len {len(s)} > {max_cjk_chars} ({s})")
    return violations


def _split_subtitles(
    text: str,
    start_sec: float,
    speech_dur: float,
    fps: int = 30,
    max_chars: int = SUBTITLE_CJK_TARGET_MAX_CHARS,
) -> list[dict[str, Any]]:
    """Split a scene's narration into crisp, readable 1-line subtitle chunks strictly <= max_chars."""
    raw_parts = [p.strip() for p in re.split(r"(?<=[。！？；，])", text.strip()) if p.strip()]
    expanded: list[str] = []
    for part in raw_parts:
        expanded.extend(_split_long_cjk_clause(part, max_chars=max_chars))
    # Merge consecutive short fragments only while strictly within max_chars (never exceed QA's 26-char limit)
    merged: list[str] = []
    for part in expanded:
        if merged and len(merged[-1]) + len(part) <= max_chars:
            merged[-1] += part
        else:
            merged.append(part)
    if not merged:
        return []
    total_chars = max(1, sum(len(m) for m in merged))
    total_frames = max(len(merged), int(round(speech_dur * fps)))
    start_frame_base = int(round(start_sec * fps))
    out = []
    cursor_f = 0
    for i, m in enumerate(merged):
        if i == len(merged) - 1:
            dur_f = max(1, total_frames - cursor_f)
        else:
            remaining = len(merged) - i - 1
            raw_dur = max(1, int(round(total_frames * (len(m) / total_chars))))
            dur_f = max(1, min(raw_dur, total_frames - cursor_f - remaining))
        out.append({
            "text": m,
            "startFrame": start_frame_base + cursor_f,
            "endFrame": start_frame_base + cursor_f + dur_f,
        })
        cursor_f += dur_f
    return out


class AnalyzeRefRequest(BaseModel):
    url: str


class GenerateScriptRequest(BaseModel):
    topic: str
    title: str = ""
    duration_minutes: float = 3.0
    language: str = "Traditional Chinese"
    user_notes: str = ""
    reference_style: dict[str, Any] = Field(default_factory=dict)
    llm_provider: str = "gemini-4-neon"


class GenerateVoiceRequest(BaseModel):
    scenes: list[dict[str, Any]]
    voice_profile: str = "voai_于廷"
    speech_rate: float = 1.05
    include_bgm: bool = True
    bgm_volume: float = 0.16
    bgm_track: Optional[str] = None
    bgm_lowpass_hz: int = 0


class DualHostRenderRequest(BaseModel):
    source_url: str
    title: str = "顏社《K21 Cypher：饒舌歌》全陣容導覽"
    subtitle: str = ""
    cta_headline: str = "這 12 段裡面，哪一位最讓你驚豔？"
    cta_subline: str = ""
    host_a: dict[str, Any] = Field(default_factory=dict)
    host_b: dict[str, Any] = Field(default_factory=dict)
    lipsync: dict[str, Any] = Field(default_factory=dict)
    cuts: dict[str, Any] = Field(default_factory=dict)
    soundtrack: dict[str, Any] = Field(default_factory=dict)
    sections: list[dict[str, Any]] = Field(default_factory=list)


class DualHostThumbnailRequest(BaseModel):
    source_url: str = "https://www.youtube.com/watch?v=jFrJtmakn-M"
    title: str = ""
    host_a: dict[str, Any] = Field(default_factory=dict)
    host_b: dict[str, Any] = Field(default_factory=dict)


class RenderConsoleRequest(BaseModel):
    title: str
    topic: str = ""
    style: dict[str, Any] = Field(default_factory=dict)
    scenes: list[dict[str, Any]]
    subtitles: list[dict[str, Any]] = Field(default_factory=list)
    audio: dict[str, Any] = Field(default_factory=dict)
    avatar: dict[str, Any] = Field(default_factory=dict)
    voice_profile: str = ""
    speech_rate: float = 1.05
    allow_silent: bool = False
    project_id: Optional[str] = None
    session_id: Optional[str] = None


@router.get("/presets")
def get_console_presets():
    return {
        "style_presets": STYLE_PRESETS,
        "sample_project": SAMPLE_MILITARY_PROJECT,
        "default_llm": "gemini-4-neon",
    }


@router.post("/analyze-reference")
def analyze_reference_video(req: AnalyzeRefRequest):
    url = (req.url or "").strip()
    if not url:
        raise HTTPException(status_code=400, detail="請輸入 YouTube 參考影片連結")

    meta: dict[str, Any] = {"title": "", "uploader": "", "duration": 0, "description": ""}
    try:
        proc = subprocess.run(
            ["yt-dlp", "--dump-json", "--no-download", url],
            capture_output=True, text=True, timeout=25,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            raw = json.loads(proc.stdout.strip().splitlines()[-1])
            meta = {
                "title": raw.get("title") or "",
                "uploader": raw.get("uploader") or raw.get("channel") or "",
                "duration": int(raw.get("duration") or 0),
                "description": (raw.get("description") or "")[:600],
                "thumbnail": raw.get("thumbnail") or "",
            }
    except Exception as exc:
        log.warning("yt-dlp metadata fetch warning: %s", exc)

    # Default style DNA (進壘點 dark data-journalism baseline)
    style_dna = dict(STYLE_PRESETS[0]["style"])
    style_dna["referenceLabel"] = f"{meta['uploader'] or '參考影片'}・數據解析風格"
    analysis_summary = "深色戰情室畫布、高對比白色洞察標題、橘紅訊號色標記異常值、圖表主導節奏與底部單行字幕。"

    try:
        from providers.llm import LLMClient
        llm = LLMClient("research", provider_override="gemini-4-neon")
        prompt = (
            f"Analyze this YouTube reference video for a Remotion data-journalism motion graphics style.\n"
            f"URL: {url}\nTitle: {meta.get('title')}\nChannel: {meta.get('uploader')}\n"
            f"Description excerpt: {meta.get('description')}\n\n"
            f"Return STRICT JSON with keys:\n"
            f"- referenceLabel (short Traditional Chinese style name, <=18 chars)\n"
            f"- summary (1-2 sentences in Traditional Chinese describing the visual style, pacing, and chart aesthetics)\n"
            f"- bg (dark hex like #080B10)\n"
            f"- surface (dark card hex like #111722)\n"
            f"- primaryAccent (hex)\n"
            f"- secondaryAccent (hex)\n"
            f"- dangerAccent (hex)\n"
            f"- emeraldAccent (hex)\n"
        )
        parsed = llm.json(prompt, system="You are a broadcast motion-graphics art director. Output valid JSON only.")
        if isinstance(parsed, dict):
            for k in ("bg", "surface", "primaryAccent", "secondaryAccent", "dangerAccent", "emeraldAccent", "referenceLabel"):
                if isinstance(parsed.get(k), str) and parsed[k].strip():
                    style_dna[k] = parsed[k].strip()
            if isinstance(parsed.get("summary"), str) and parsed["summary"].strip():
                analysis_summary = parsed["summary"].strip()
    except Exception as exc:
        log.warning("Gemini Neon reference analysis fallback: %s", exc)

    return {
        "status": "ok",
        "url": url,
        "meta": meta,
        "style": style_dna,
        "summary": analysis_summary,
    }


@router.post("/generate-script")
def generate_console_script(req: GenerateScriptRequest):
    topic = (req.topic or "").strip()
    if not topic:
        raise HTTPException(status_code=400, detail="請輸入影片主題")

    provider_name = (req.llm_provider or "gemini-4-neon").strip()
    scene_count = max(4, min(8, int(round(req.duration_minutes * 1.4)) + 2))
    style_label = (req.reference_style or {}).get("referenceLabel") or "進壘點・暗黑數據戰情室"

    from providers.llm import LLMClient

    system_prompt = (
        "You are an elite data-journalism YouTube scriptwriter and Remotion motion-graphics director "
        "(style: 進壘點 / Vox / Visual Capitalist). Return STRICT valid JSON only."
    )
    user_prompt = f"""
Create a high-density, data-driven Remotion video storyboard and narration script in {req.language}.

Topic: {topic}
Preferred Title: {req.title or '(auto-generate a compelling analytical title)'}
Target Duration: {req.duration_minutes} minutes (~{scene_count} distinct visual scenes)
Reference Visual Style: {style_label}
User Research Notes / Facts to include:
{req.user_notes or '(Use accurate, up-to-date verified statistics and real-world numbers)'}

Return STRICT JSON matching this exact schema:
{{
  "title": "High-CTR curiosity-gap YouTube title (22-34 chars, lead with a shocking number or counter-intuitive paradox like '進壘點' / Vox; NO dry textbook phrasing like '深度解析' or '帶你了解')",
  "summary": "1-sentence core thesis",
  "scenes": [
    {{
      "id": "scene_1",
      "chapterLabel": "01 // SHORT CHAPTER",
      "eyebrow": "SOURCE OR CONTEXT METADATA LINE",
      "title": "Insight-driven headline (max 24 chars)",
      "badgeText": "2-6 char filter badge",
      "accentColor": "#F97316",
      "archetype": "one of: world_map | kpi_dashboard | bar_ranking | iceberg_ledger | cliff_distribution | step_architecture | synthesis_matrix",
      "mapMode": "optional: total | gdp | perCapita | noArmy",
      "narration": "Natural spoken narration for this scene (60-130 words/chars, punchy and analytical)",
      "kpis": [{{"value": "$2.8T", "label": "KPI Title", "sub": "short sub", "color": "#F97316"}}],
      "bars": [{{"label": "Name", "value": 95.4, "displayValue": "95.4%", "note": "short callout", "highlight": true}}],
      "steps": [{{"step": "STEP 01", "title": "Title", "desc": "concise explanation", "color": "#06B6D4"}}],
      "calloutTitle": "Key takeaway callout line",
      "calloutBody": "Supporting detail sentence"
    }}
  ]
}}

Rules:
- Vary archetypes across scenes so every section looks visually distinct!
- For bar_ranking / cliff_distribution, always populate 4-6 realistic numeric items in `bars`.
- For kpi_dashboard / world_map, populate 3 items in `kpis`.
- For iceberg_ledger / step_architecture / synthesis_matrix, populate 3 items in `steps`.
- Make the narration crisp, engaging, and ready for TTS voiceover with zero stage directions or markdown asterisks.
"""

    try:
        llm = LLMClient("script", provider_override=provider_name)
        data = llm.json(user_prompt, system=system_prompt, temperature=0.55, max_tokens=16384)
    except Exception as exc:
        log.error("Gemini Neon script generation error: %s", exc)
        raise HTTPException(status_code=500, detail=f"Gemini Neon 生成腳本失敗：{exc}")

    scenes = data.get("scenes") if isinstance(data, dict) else None
    if not isinstance(scenes, list) or not scenes:
        raise HTTPException(status_code=500, detail="LLM 未回傳有效的分鏡陣列，請重試")

    valid_archetypes = {
        "world_map", "kpi_dashboard", "bar_ranking", "iceberg_ledger",
        "cliff_distribution", "step_architecture", "synthesis_matrix",
    }
    cleaned_scenes = []
    for idx, sc in enumerate(scenes):
        arch = sc.get("archetype") if sc.get("archetype") in valid_archetypes else "kpi_dashboard"
        cleaned_scenes.append({
            "id": sc.get("id") or f"scene_{idx + 1}",
            "chapterLabel": sc.get("chapterLabel") or f"0{idx + 1} // SECTION",
            "eyebrow": sc.get("eyebrow") or f"DATA BRIEFING 0{idx + 1}",
            "title": sc.get("title") or f"重點分析 {idx + 1}",
            "badgeText": sc.get("badgeText") or "數據視角",
            "accentColor": sc.get("accentColor") or "#F97316",
            "archetype": arch,
            "mapMode": sc.get("mapMode") or "total",
            "narration": (sc.get("narration") or "").strip(),
            "kpis": sc.get("kpis") if isinstance(sc.get("kpis"), list) else [],
            "bars": sc.get("bars") if isinstance(sc.get("bars"), list) else [],
            "steps": sc.get("steps") if isinstance(sc.get("steps"), list) else [],
            "calloutTitle": sc.get("calloutTitle") or "",
            "calloutBody": sc.get("calloutBody") or "",
        })

    return {
        "status": "ok",
        "provider": provider_name,
        "title": data.get("title") or req.title or topic,
        "summary": data.get("summary") or "",
        "scenes": cleaned_scenes,
    }


@router.post("/generate-voice")
def generate_console_voice(req: GenerateVoiceRequest):
    if not req.scenes:
        raise HTTPException(status_code=400, detail="請先建立或生成至少一個分鏡")

    from generators.voice_generator import load_profile
    from providers.tts import get_tts_provider

    session_id = f"rc_{int(time.time())}_{uuid.uuid4().hex[:6]}"
    sess_dir = CONSOLE_PUBLIC_DIR / session_id
    seg_dir = sess_dir / "segments"
    seg_dir.mkdir(parents=True, exist_ok=True)

    profile = load_profile(req.voice_profile or "voai_于廷")
    profile["speech_rate"] = float(req.speech_rate or 1.05)
    prov_name = (profile.get("provider") or "voai").lower()

    try:
        provider = get_tts_provider(prov_name)
    except Exception:
        provider = get_tts_provider("voai")

    fps = 30
    current_t = 0.4
    padded_files: list[Path] = []
    lead_wav = seg_dir / "00_lead.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono", "-t", f"{current_t:.3f}", "-c:a", "pcm_s16le", str(lead_wav)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    padded_files.append(lead_wav)

    timed_scenes: list[dict[str, Any]] = []
    subtitles: list[dict[str, Any]] = []

    for idx, sc in enumerate(req.scenes):
        narration = (sc.get("narration") or "").strip() or sc.get("title") or f"第 {idx + 1} 段"
        raw_wav = seg_dir / f"{idx:02d}_raw.wav"
        try:
            provider.generate_speech(narration, profile, raw_wav)
        except Exception as exc:
            log.warning("Primary TTS %s failed (%s), falling back to voai", prov_name, exc)
            fb = get_tts_provider("voai")
            fb_prof = load_profile("voai_于廷")
            fb_prof["speech_rate"] = float(req.speech_rate or 1.05)
            fb.generate_speech(narration, fb_prof, raw_wav)

        clean_wav = seg_dir / f"{idx:02d}_clean.wav"
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(raw_wav),
                "-af", "silenceremove=start_periods=1:start_silence=0.04:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_silence=0.04:start_threshold=-45dB,areverse,loudnorm=I=-16:TP=-1.5:LRA=11",
                "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(clean_wav),
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        speech_dur = _ffprobe_duration(clean_wav)
        pause = 0.55 if idx < len(req.scenes) - 1 else 1.2

        pad_wav = seg_dir / f"{idx:02d}_pad.wav"
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(clean_wav),
                "-af", f"apad=pad_dur={pause:.3f}",
                "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(pad_wav),
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        padded_files.append(pad_wav)

        start_frame = 0 if idx == 0 else int(round(current_t * fps))
        slot_end = current_t + speech_dur + pause
        end_frame = int(round(slot_end * fps))

        subtitles.extend(_split_subtitles(narration, current_t, speech_dur, fps=fps))

        sc_copy = dict(sc)
        sc_copy["startFrame"] = start_frame
        sc_copy["durationInFrames"] = max(60, end_frame - start_frame)
        timed_scenes.append(sc_copy)
        current_t = slot_end

    # Ensure contiguous frames
    for i in range(1, len(timed_scenes)):
        prev = timed_scenes[i - 1]
        timed_scenes[i]["startFrame"] = prev["startFrame"] + prev["durationInFrames"]

    concat_txt = seg_dir / "concat.txt"
    concat_txt.write_text("\n".join(f"file '{p.as_posix()}'" for p in padded_files) + "\n", encoding="utf-8")

    narration_mp3 = sess_dir / "narration.mp3"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c:a", "libmp3lame", "-b:a", "192k", str(narration_mp3)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    total_dur = _ffprobe_duration(narration_mp3)
    total_frames = timed_scenes[-1]["startFrame"] + timed_scenes[-1]["durationInFrames"]

    # Prepare selected ambient music track (or reuse default military-spending BGM) + whoosh SFX
    bgm_rel = "military-spending/bgm.mp3" if (REMOTION_DIR / "public" / "military-spending" / "bgm.mp3").exists() else None
    if req.include_bgm and req.bgm_track:
        try:
            from generators.dual_host_remotion import prepare_bgm_track
            prepared = prepare_bgm_track(
                bgm_mode="ambient_library",
                bgm_track_rel=req.bgm_track,
                out_mp3=sess_dir / "bgm.mp3",
                lowpass_hz=int(req.bgm_lowpass_hz or 0),
            )
            if prepared and prepared.exists():
                bgm_rel = f"console-jobs/{session_id}/bgm.mp3"
        except Exception as bgm_exc:
            log.warning("Could not prepare ambient track '%s': %s", req.bgm_track, bgm_exc)
    whoosh_rel = "military-spending/whoosh.mp3" if (REMOTION_DIR / "public" / "military-spending" / "whoosh.mp3").exists() else None

    return {
        "status": "ok",
        "session_id": session_id,
        "narration_public_path": f"console-jobs/{session_id}/narration.mp3",
        "narration_url": f"/remotion-public/console-jobs/{session_id}/narration.mp3",
        "bgm_public_path": bgm_rel if req.include_bgm else None,
        "whoosh_public_path": whoosh_rel,
        "total_duration_sec": round(total_dur, 2),
        "total_frames": total_frames,
        "scenes": timed_scenes,
        "subtitles": subtitles,
    }


def _extract_scene_thumbnail_frames(
    proj: Project,
    final_mp4: Path,
    scenes: list[dict[str, Any]],
    fps: int = 30,
    avatar_enabled: bool = False,
) -> list[Scene]:
    """Extract 1080p PNG frames per Remotion scene into projects/<id>/images/ and register proj.scenes
    so the Thumbnail Editor lists every scene and '自動選擇場景' always resolves a real frame."""
    if not final_mp4.exists():
        return []
    img_dir = PROJECTS_DIR / proj.id / "images"
    img_dir.mkdir(parents=True, exist_ok=True)
    total_dur = _ffprobe_duration(final_mp4)

    built_scenes: list[Scene] = []
    sid_counter = 1

    # If lip-synced avatar kicks off fullscreen, capture a dedicated presenter frame at t=2.5s first
    if avatar_enabled and total_dur > 3.0:
        out_png = img_dir / f"scene_{sid_counter:03d}.png"
        subprocess.run(
            ["ffmpeg", "-y", "-ss", "2.500", "-i", str(final_mp4), "-vframes", "1", str(out_png)],
            check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        if out_png.exists() and out_png.stat().st_size > 5000:
            built_scenes.append(
                Scene(
                    scene_id=sid_counter,
                    narration="開場主播全螢幕畫面",
                    visual_description="Avatar Presenter Fullscreen Kickoff",
                    visual_type="talking_head",
                    is_presenter=True,
                    duration_seconds=6.0,
                    image=Asset(path=f"images/{out_png.name}", status=Status.COMPLETED),
                )
            )
            sid_counter += 1

    for idx, sc in enumerate(scenes):
        start_f = int(sc.get("startFrame") or 0)
        dur_f = int(sc.get("durationInFrames") or 180)
        # Sample ~55% into scene (for scene 0 with avatar, sample after fullscreen morph so map is visible)
        sample_sec = (start_f + dur_f * 0.55) / max(1, fps)
        if idx == 0 and avatar_enabled:
            sample_sec = max(sample_sec, min(total_dur - 1.0, 9.0))
        sample_sec = max(0.5, min(max(0.5, total_dur - 0.5), sample_sec))

        out_png = img_dir / f"scene_{sid_counter:03d}.png"
        subprocess.run(
            ["ffmpeg", "-y", "-ss", f"{sample_sec:.3f}", "-i", str(final_mp4), "-vframes", "1", str(out_png)],
            check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        if out_png.exists() and out_png.stat().st_size > 5000:
            title_or_narr = (sc.get("title") or sc.get("narration") or f"Scene {sid_counter}").strip()
            built_scenes.append(
                Scene(
                    scene_id=sid_counter,
                    narration=(sc.get("narration") or title_or_narr).strip(),
                    visual_description=title_or_narr,
                    visual_type="image",
                    is_presenter=False,
                    duration_seconds=round(dur_f / max(1, fps), 2),
                    image=Asset(path=f"images/{out_png.name}", status=Status.COMPLETED),
                )
            )
            sid_counter += 1

    if built_scenes:
        if avatar_enabled:
            av_settings = dict(proj.data.settings.get("avatar") or {})
            av_settings["enabled"] = True
            proj.data.settings["avatar"] = av_settings
            proj.save()
        proj._scenes = built_scenes
        proj.save_scenes()
    return built_scenes


def _create_or_update_workspace_project(title: str, topic: str, voice_profile: str, scenes: list[dict[str, Any]], project_id: str | None = None) -> Project:
    if project_id and (PROJECTS_DIR / project_id / "project.json").exists():
        proj = Project(project_id)
    else:
        proj = Project.create(
            topic=topic or title or "Remotion Video",
            overrides={
                "project_mode": "remotion",
                "voice_profile": voice_profile,
                "language": "Traditional Chinese",
            },
        )
    proj.data.title = title or topic or proj.data.title
    proj.data.topic = topic or title or proj.data.topic
    proj.data.settings["project_mode"] = "remotion"
    if voice_profile:
        proj.data.settings["voice_profile"] = voice_profile
    script_text = "\n\n".join((s.get("narration") or "") for s in scenes if s.get("narration"))
    try:
        script_dir = PROJECTS_DIR / proj.id / "script"
        script_dir.mkdir(parents=True, exist_ok=True)
        (script_dir / "script.txt").write_text(script_text, encoding="utf-8")
    except Exception:
        pass
    proj.save()
    return proj


@router.post("/register-sample-project")
def register_sample_military_project():
    """Register the already-rendered global-military-spending-2025.mp4 as a workspace Project for YouTube upload."""
    sample_mp4 = REMOTION_DIR / "out" / "global-military-spending-2025.mp4"
    if not sample_mp4.exists():
        raise HTTPException(status_code=404, detail="找不到 global-military-spending-2025.mp4")

    proj = _create_or_update_workspace_project(
        title=SAMPLE_MILITARY_PROJECT["title"],
        topic=SAMPLE_MILITARY_PROJECT["topic"],
        voice_profile="voai_于廷",
        scenes=SAMPLE_MILITARY_PROJECT["scenes"],
    )
    final_dir = PROJECTS_DIR / proj.id / "final"
    final_dir.mkdir(parents=True, exist_ok=True)
    target_mp4 = final_dir / f"{proj.id}.mp4"
    shutil.copy2(sample_mp4, target_mp4)
    proj.data.outputs["final"] = f"final/{proj.id}.mp4"
    proj.data.state = "completed"
    proj.save()

    return {
        "status": "ok",
        "project_id": proj.id,
        "video_url": f"/api/projects/{proj.id}/video",
    }


def _resolve_avatar_dir(name_or_display: str) -> Path | None:
    """Resolve an avatar directory by folder slug OR display_name inside avatar.json."""
    target = (name_or_display or "").strip()
    if not target or not AVATARS_DIR.exists():
        return None
    direct = AVATARS_DIR / target
    if direct.is_dir():
        return direct
    target_lower = target.lower()
    for d in sorted(AVATARS_DIR.iterdir()):
        if not d.is_dir():
            continue
        if d.name.lower() == target_lower:
            return d
        aj = d / "avatar.json"
        if aj.exists():
            try:
                meta = json.loads(aj.read_text(encoding="utf-8"))
                disp = str(meta.get("display_name") or "").strip().lower()
                if disp and disp == target_lower:
                    return d
            except Exception:
                pass
    return None


@router.post("/render")
def start_console_render(req: RenderConsoleRequest):
    if not req.scenes:
        raise HTTPException(status_code=400, detail="請先準備分鏡內容")

    # Resolve Avatar profile early so its tied voice_profile is honored by auto-TTS
    avatar_cfg = dict(req.avatar or {})
    avatar_enabled = bool(avatar_cfg.get("enabled")) and bool(avatar_cfg.get("name") or avatar_cfg.get("display_name"))
    av_dir = _resolve_avatar_dir(str(avatar_cfg.get("name") or avatar_cfg.get("display_name") or "")) if avatar_enabled else None
    effective_voice_profile = (req.voice_profile or "").strip()
    if avatar_enabled and av_dir and not effective_voice_profile:
        try:
            from generators.avatar_generator import load_avatar
            effective_voice_profile = (load_avatar(av_dir.name).get("voice_profile") or "").strip()
        except Exception:
            pass

    # Systematic guard: if scenes have narration but no narrationSrc/subtitles were supplied,
    # synthesize voiceover + synced subtitles automatically so renders are never accidentally silent.
    has_narration_text = any((s.get("narration") or "").strip() for s in req.scenes)
    audio_cfg = dict(req.audio or {})
    scenes_to_render = list(req.scenes)
    subtitles_to_render = list(req.subtitles or [])
    if has_narration_text and not req.allow_silent and (not audio_cfg.get("narrationSrc") or not subtitles_to_render):
        voice_res = generate_console_voice(
            GenerateVoiceRequest(
                scenes=scenes_to_render,
                voice_profile=effective_voice_profile or "voai_于廷",
                speech_rate=float(req.speech_rate or 1.05),
                include_bgm=bool(audio_cfg.get("bgmSrc", True)),
                bgm_volume=float(audio_cfg.get("bgmVolume", 0.16)),
            )
        )
        scenes_to_render = voice_res["scenes"]
        subtitles_to_render = voice_res["subtitles"]
        audio_cfg["narrationSrc"] = voice_res["narration_public_path"]
        if voice_res.get("bgm_public_path"):
            audio_cfg["bgmSrc"] = voice_res["bgm_public_path"]
        if voice_res.get("whoosh_public_path"):
            audio_cfg["whooshSrc"] = voice_res["whoosh_public_path"]

    job_id = f"job_{int(time.time())}_{uuid.uuid4().hex[:6]}"
    job_dir = CONSOLE_PUBLIC_DIR / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    if audio_cfg.get("bgmTrack") and audio_cfg.get("bgmSrc") is not None:
        try:
            from generators.dual_host_remotion import prepare_bgm_track
            prepared_bgm = prepare_bgm_track(
                bgm_mode="ambient_library",
                bgm_track_rel=str(audio_cfg.get("bgmTrack")),
                out_mp3=job_dir / "bgm.mp3",
                lowpass_hz=int(audio_cfg.get("bgmLowpassHz") or 0),
            )
            if prepared_bgm and prepared_bgm.exists():
                audio_cfg["bgmSrc"] = f"console-jobs/{job_id}/bgm.mp3"
        except Exception as bgm_exc:
            log.warning("Failed to prepare DataJournalism ambient track: %s", bgm_exc)

    proj = _create_or_update_workspace_project(
        title=req.title,
        topic=req.topic or req.title,
        voice_profile=effective_voice_profile,
        scenes=scenes_to_render,
        project_id=req.project_id,
    )

    avatar_placement = avatar_cfg.get("placement") or "fullscreen_to_pip"
    fullscreen_sec = max(2.0, min(20.0, float(avatar_cfg.get("fullscreenSec") or 6.0)))
    pip_sec = max(2.0, min(25.0, float(avatar_cfg.get("pipSec") or 8.0)))

    # Ensure every scene has startFrame & durationInFrames
    fps = 30
    cursor = 0
    normalized_scenes = []
    for idx, sc in enumerate(scenes_to_render):
        sc_copy = dict(sc)
        dur = int(sc_copy.get("durationInFrames") or max(150, len((sc_copy.get("narration") or "")) * 5))
        sc_copy["id"] = sc_copy.get("id") or f"scene_{idx + 1}"
        sc_copy["startFrame"] = int(sc_copy.get("startFrame")) if sc_copy.get("startFrame") is not None else cursor
        sc_copy["durationInFrames"] = dur
        cursor = sc_copy["startFrame"] + dur
        normalized_scenes.append(sc_copy)

    props = {
        "title": req.title or req.topic or "Remotion 數據解析影片",
        "style": {
            "bg": req.style.get("bg", "#080B10"),
            "surface": req.style.get("surface", "#111722"),
            "primaryAccent": req.style.get("primaryAccent", "#F97316"),
            "secondaryAccent": req.style.get("secondaryAccent", "#3B82F6"),
            "dangerAccent": req.style.get("dangerAccent", "#EF4444"),
            "emeraldAccent": req.style.get("emeraldAccent", "#10B981"),
            "referenceLabel": req.style.get("referenceLabel", "進壘點・暗黑數據戰情室"),
        },
        "audio": {
            "narrationSrc": audio_cfg.get("narrationSrc") or None,
            "bgmSrc": audio_cfg.get("bgmSrc") or None,
            "bgmVolume": float(audio_cfg.get("bgmVolume", 0.16)),
            "whooshSrc": audio_cfg.get("whooshSrc") or None,
        },
        "avatar": {
            "enabled": False,
            "src": None,
            "isVideo": False,
            "lipSynced": False,
            "name": avatar_cfg.get("display_name") or avatar_cfg.get("name") or "",
            "placement": avatar_placement,
            "sizePct": int(avatar_cfg.get("sizePct") or 22),
            "shape": avatar_cfg.get("shape") or "circle",
            "fullscreenSec": fullscreen_sec,
            "pipSec": pip_sec,
            "clipDurationFrames": int(round((fullscreen_sec + pip_sec) * fps)),
        },
        "scenes": normalized_scenes,
        "subtitles": subtitles_to_render,
    }

    props_path = job_dir / "props.json"
    props_path.write_text(json.dumps(props, ensure_ascii=False, indent=2), encoding="utf-8")

    out_mp4 = REMOTION_DIR / "out" / f"{job_id}.mp4"
    final_dir = PROJECTS_DIR / proj.id / "final"
    final_dir.mkdir(parents=True, exist_ok=True)
    proj_final_mp4 = final_dir / f"{proj.id}.mp4"

    with _JOBS_LOCK:
        _RENDER_JOBS[job_id] = {
            "job_id": job_id,
            "project_id": proj.id,
            "status": "running",
            "progress": 2,
            "message": "正在準備口型同步講者與 Remotion 專案..." if (avatar_enabled and av_dir) else "正在打包 Remotion 專案並準備渲染...",
            "mp4_url": None,
            "error": None,
        }

    def _run_render():
        try:
            # Step A: Generate true lip-synced talking avatar clip using Documentary Creator's generate_talking_avatar
            if avatar_enabled and av_dir and av_dir.is_dir():
                narration_rel = audio_cfg.get("narrationSrc")
                narration_abs = (REMOTION_DIR / "public" / narration_rel) if narration_rel else None
                if narration_abs and narration_abs.exists():
                    with _JOBS_LOCK:
                        _RENDER_JOBS[job_id]["progress"] = 5
                        _RENDER_JOBS[job_id]["message"] = f"正在使用 Documentary 口型同步引擎生成「{props['avatar']['name'] or av_dir.name}」開場影片..."
                    total_audio_sec = _ffprobe_duration(narration_abs)
                    target_clip_sec = min(total_audio_sec, fullscreen_sec + pip_sec)
                    if avatar_placement not in ("fullscreen_to_pip", "intro_outro"):
                        # For continuous modes, cap cloud lip-sync clip to 20s to avoid excessive wait/cost
                        target_clip_sec = min(total_audio_sec, max(fullscreen_sec + pip_sec, 18.0))

                    intro_audio_wav = job_dir / "avatar_intro_audio.wav"
                    subprocess.run(
                        [
                            "ffmpeg", "-y", "-ss", "0", "-t", f"{target_clip_sec:.3f}",
                            "-i", str(narration_abs), "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le",
                            str(intro_audio_wav),
                        ],
                        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    )

                    from generators.avatar_generator import generate_talking_avatar, load_avatar
                    av_profile = load_avatar(av_dir.name)
                    avatar_mp4 = job_dir / "avatar_lipsync.mp4"
                    av_meta = generate_talking_avatar(
                        audio_path=intro_audio_wav,
                        avatar=av_profile,
                        output_mp4=avatar_mp4,
                        width=1920,
                        height=1080,
                        fps=fps,
                    )
                    if avatar_mp4.exists() and avatar_mp4.stat().st_size > 10_000:
                        clip_dur = _ffprobe_duration(avatar_mp4)
                        props["avatar"]["enabled"] = True
                        props["avatar"]["src"] = f"console-jobs/{job_id}/avatar_lipsync.mp4"
                        props["avatar"]["isVideo"] = True
                        props["avatar"]["lipSynced"] = True
                        props["avatar"]["clipDurationFrames"] = int(round(clip_dur * fps))
                        props_path.write_text(json.dumps(props, ensure_ascii=False, indent=2), encoding="utf-8")
                        log.info("Lip-synced avatar generated for %s via %s (%.2fs)", job_id, av_meta.get("provider"), clip_dur)
                        with _JOBS_LOCK:
                            _RENDER_JOBS[job_id]["progress"] = 12
                            _RENDER_JOBS[job_id]["message"] = f"口型同步講者影片完成（{clip_dur:.1f}s），開始渲染 Remotion 1080p..."
                else:
                    # Fallback if no narration audio exists
                    base_vid = av_dir / "base_video.mp4"
                    if base_vid.exists():
                        dst = job_dir / "avatar.mp4"
                        shutil.copy2(base_vid, dst)
                        props["avatar"]["enabled"] = True
                        props["avatar"]["src"] = f"console-jobs/{job_id}/avatar.mp4"
                        props["avatar"]["isVideo"] = True
                        props["avatar"]["lipSynced"] = False
                        props_path.write_text(json.dumps(props, ensure_ascii=False, indent=2), encoding="utf-8")

            npx_bin = "npx.cmd" if shutil.which("npx.cmd") else "npx"
            cmd = [
                npx_bin, "remotion", "render", "src/index.ts", "DataJournalismVideo",
                str(out_mp4), f"--props={props_path}", "--codec=h264", "--crf=18", "--concurrency=6",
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
                    pct = min(96, int(round((cur / tot) * 82)) + 14)
                    with _JOBS_LOCK:
                        _RENDER_JOBS[job_id]["progress"] = pct
                        _RENDER_JOBS[job_id]["message"] = f"正在渲染畫面 {cur} / {tot} ({pct}%)"
                elif "Encoded" in line:
                    with _JOBS_LOCK:
                        _RENDER_JOBS[job_id]["progress"] = 97
                        _RENDER_JOBS[job_id]["message"] = "正在封裝 H.264 MP4 影片..."
            rc = proc.wait()
            if rc != 0 or not out_mp4.exists():
                raise RuntimeError(f"Remotion render exited with code {rc}")

            shutil.copy2(out_mp4, proj_final_mp4)
            p_reload = Project(proj.id)
            p_reload.data.outputs["final"] = f"final/{proj.id}.mp4"
            p_reload.data.state = "completed"
            p_reload.save()
            try:
                _extract_scene_thumbnail_frames(
                    p_reload,
                    proj_final_mp4,
                    normalized_scenes,
                    fps=fps,
                    avatar_enabled=bool(props["avatar"].get("enabled")),
                )
            except Exception as thumb_exc:
                log.warning("Thumbnail frame extraction warning for %s: %s", proj.id, thumb_exc)

            with _JOBS_LOCK:
                _RENDER_JOBS[job_id].update({
                    "status": "completed",
                    "progress": 100,
                    "message": "1080p Remotion 影片渲染完成！可直接預覽或上傳至 YouTube。",
                    "mp4_url": f"/remotion-out/{out_mp4.name}",
                    "project_video_url": f"/api/projects/{proj.id}/video",
                })
        except Exception as exc:
            log.error("Remotion console render failed: %s", exc)
            with _JOBS_LOCK:
                _RENDER_JOBS[job_id].update({
                    "status": "failed",
                    "error": str(exc),
                    "message": f"渲染失敗：{exc}",
                })

    threading.Thread(target=_run_render, daemon=True).start()
    return {"status": "started", "job_id": job_id, "project_id": proj.id}


@router.get("/renders")
def list_console_renders():
    """List rendered MP4s in remotion-video/out newest-first so the monitor can load any previous render."""
    out_dir = REMOTION_DIR / "out"
    items = []
    if out_dir.exists():
        for p in sorted(out_dir.glob("*.mp4"), key=lambda f: f.stat().st_mtime, reverse=True):
            if p.stat().st_size < 10_000:
                continue
            items.append({
                "filename": p.name,
                "url": f"/remotion-out/{p.name}",
                "size_mb": round(p.stat().st_size / (1024 * 1024), 1),
                "mtime": int(p.stat().st_mtime),
            })
    return {"renders": items[:30]}


@router.get("/jobs/{job_id}")
def get_console_render_job(job_id: str):
    with _JOBS_LOCK:
        job = _RENDER_JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="找不到渲染任務")
    return job


# ---------------- Ambient Music Library & Dual-Host MV Studio ----------------

@router.get("/music-tracks")
def get_console_music_tracks():
    from generators.dual_host_remotion import list_ambient_music_tracks
    return list_ambient_music_tracks()


@router.post("/generate-ambient")
def generate_console_ambient_tracks():
    from generators.dual_host_remotion import ensure_generated_ambient_tracks
    return ensure_generated_ambient_tracks(duration_sec=45.0)


@router.get("/dual-host/sample-k21")
def get_dual_host_k21_sample():
    from generators.dual_host_remotion import load_k21_sample_config
    return load_k21_sample_config()


@router.post("/dual-host/render")
def start_dual_host_render(req: DualHostRenderRequest):
    if not req.sections:
        raise HTTPException(status_code=400, detail="請先載入或建立雙人導覽分鏡段落")
    if not (req.source_url or "").strip():
        raise HTTPException(status_code=400, detail="請輸入原片 YouTube 網址")

    job_id = f"dual_{int(time.time())}_{uuid.uuid4().hex[:6]}"
    with _JOBS_LOCK:
        _RENDER_JOBS[job_id] = {
            "job_id": job_id,
            "project_id": None,
            "status": "running",
            "progress": 2,
            "message": "正在初始化雙人原片導覽與環境配樂管線...",
            "mp4_url": None,
            "error": None,
        }

    def _update_prog(pct: int, msg: str) -> None:
        with _JOBS_LOCK:
            if job_id in _RENDER_JOBS:
                _RENDER_JOBS[job_id]["progress"] = pct
                _RENDER_JOBS[job_id]["message"] = msg

    req_dict = req.model_dump()

    def _worker() -> None:
        try:
            from generators.dual_host_remotion import run_dual_host_render_pipeline
            res = run_dual_host_render_pipeline(req_dict, job_id, _update_prog)
            with _JOBS_LOCK:
                _RENDER_JOBS[job_id].update({
                    "status": "completed",
                    "progress": 100,
                    "message": "雙人原片導覽 1080p 影片渲染完成！",
                    "project_id": res["project_id"],
                    "mp4_url": res["mp4_url"],
                    "project_video_url": res["project_video_url"],
                })
        except Exception as exc:
            log.error("Dual-host Remotion render failed: %s", exc)
            with _JOBS_LOCK:
                _RENDER_JOBS[job_id].update({
                    "status": "failed",
                    "error": str(exc),
                    "message": f"雙人導覽渲染失敗：{exc}",
                })

    threading.Thread(target=_worker, daemon=True).start()
    return {"status": "started", "job_id": job_id}


@router.post("/dual-host/thumbnail")
def create_dual_host_thumbnail(req: DualHostThumbnailRequest):
    from generators.dual_host_remotion import render_dual_host_thumbnail_and_metadata
    return render_dual_host_thumbnail_and_metadata(req.model_dump())
