"""YouTube Data API v3 uploader and OAuth manager for local-first video generation.

Supports one-click uploads to user's YouTube channel (e.g. @tsaotsao64),
automatic chapter timestamp generation, OAuth credentials flow, and progress tracking.
"""
from __future__ import annotations

import gc
import hashlib
import json
import os
import shutil
import socket
import stat
import threading
import time
import urllib.parse
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, Optional

from google.auth.transport.requests import Request
from google_auth_httplib2 import AuthorizedHttp
from google.oauth2.credentials import Credentials
import httplib2
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import Resource, build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

from core.config import DATA_DIR, ROOT, YOUTUBE_DIR, load_settings
from core.end_message import END_MESSAGE_BASE_BACKUP_SUFFIX
from core.growth_checklist import (
    MOBILE_TITLE_SAFE_UNITS,
    audit_mobile_title,
    compute_mobile_display_units,
)
from core.logging_setup import log
from core.project_manager import Project
from core.taiwan_mandarin import normalize_to_taiwan_mandarin
from core.youtube_seo import (
    YOUTUBE_MAX_HASHTAGS,
    YOUTUBE_SAFE_TAGS_CHARS,
    build_fast_fallback_tags,
    generate_youtube_seo_bundle,
    get_cached_youtube_seo,
    pack_youtube_tags,
    select_youtube_hashtags,
    youtube_tags_total_length,
)
import re

# X分鐘瞭解: prefix removed from YouTube titles to save characters for mobile viewers.
YOUTUBE_TITLE_PREFIX = ""
MINUTES_PREFIX_RE = re.compile(r"^(?:\d+\s*分鐘[瞭了]解\s*[:：]\s*)+", flags=re.IGNORECASE)
EXPLICIT_MINUTES_PREFIX_RE = re.compile(r"^(\d+)\s*分鐘[瞭了]解\s*[:：]\s*", flags=re.IGNORECASE)
TEMPLATE_DURATION_MENTION_PATTERNS = (
    (re.compile(r"(用\s*)\d+(\s*分鐘)"), r"\g<1>{m}\g<2>"),
    (re.compile(r"(濃縮[成為]\s*)\d+(\s*分鐘)"), r"\g<1>{m}\g<2>"),
    (re.compile(r"(\d+\s*)(分鐘(?:帶你|幫你|一次看懂|重點整理|瞭解|了解|精華|拆解|搞懂))"), r"{m}\g<2>"),
)


def _resolve_actual_duration_seconds(project: Project, fallback_seconds: float = 0.0) -> float:
    """Resolve rendered MP4 duration in seconds when available, falling back to project/scene total."""
    try:
        final_abs = _resolve_final_video_path(project)
        if final_abs and final_abs.exists():
            from core.ffmpeg import probe as ffprobe_media

            info = ffprobe_media(final_abs)
            dur = float((info.get("format") or {}).get("duration") or 0.0)
            if dur > 0.0:
                return dur
    except Exception as exc:
        log.debug("Duration probe fallback for %s: %s", getattr(project, "id", "?"), exc)
    try:
        proj_dur = float(getattr(project.data, "total_duration_seconds", 0.0) or 0.0)
        if proj_dur > 0.0:
            return proj_dur
    except Exception:
        pass
    return max(0.0, float(fallback_seconds or 0.0))


def resolve_duration_minutes_prefix(
    duration_seconds: Optional[float],
    *,
    template_minutes: int = 5,
    drift_threshold_minutes: float = 1.5,
) -> tuple[str, int, bool]:
    """Return ('', actual_minutes, drifted) synced to rendered video duration.

    The title prefix is always empty to save characters for mobile viewers;
    actual_minutes and drifted are still returned for description duration sync.
    """
    if duration_seconds is None or duration_seconds < 60.0:
        return YOUTUBE_TITLE_PREFIX, template_minutes, False
    exact_minutes = duration_seconds / 60.0
    actual_minutes = max(1, int(round(exact_minutes)))
    drifted = abs(exact_minutes - template_minutes) >= drift_threshold_minutes
    return "", actual_minutes, drifted


def sync_duration_mentions_in_description(description: str, target_minutes: int) -> str:
    """Rewrite template duration phrasing (e.g. '用 5 分鐘', '濃縮成 5 分鐘') without altering source durations."""
    out = str(description or "")
    if not out or target_minutes <= 0:
        return out
    m_str = str(int(target_minutes))
    # Only rewrite occurrences that match template duration phrases containing 5 (avoid touching '81 分鐘《60 Minutes》')
    out = re.sub(r"(用\s*)5(\s*分鐘)", rf"\g<1>{m_str}\g<2>", out)
    out = re.sub(r"(濃縮[成為]\s*)5(\s*分鐘)", rf"\g<1>{m_str}\g<2>", out)
    out = re.sub(r"(?<!\d)5(\s*分鐘(?:帶你|幫你|一次看懂|重點整理|瞭解|了解|精華|拆解|搞懂))", rf"{m_str}\g<1>", out)
    out = re.sub(r"(《\s*)5(\s*分鐘瞭解\s*》)", rf"\g<1>{m_str}\g<2>", out)
    return out


def compute_duration_label_sync(
    duration_seconds: float,
    *,
    title: str = "",
    description: str = "",
    template_minutes: int = 5,
    drift_threshold_minutes: float = 1.5,
) -> dict[str, Any]:
    """Compute duration-label drift status and recommended synced prefix."""
    prefix, actual_minutes, drifted = resolve_duration_minutes_prefix(
        duration_seconds,
        template_minutes=template_minutes,
        drift_threshold_minutes=drift_threshold_minutes,
    )
    raw_title = str(title or "").strip()
    title_has_legacy_prefix = bool(MINUTES_PREFIX_RE.match(raw_title))
    m = EXPLICIT_MINUTES_PREFIX_RE.match(raw_title)
    stated_minutes = int(m.group(1)) if m else None
    title_drifted = title_has_legacy_prefix
    has_template_5_in_desc = bool(
        drifted
        and re.search(
            r"(?:用\s*5\s*分鐘|濃縮[成為]\s*5\s*分鐘|(?<!\d)5\s*分鐘(?:帶你|幫你|一次看懂|重點整理|瞭解|了解|精華|拆解|搞懂))",
            str(description or ""),
        )
    )
    exact_minutes = round(duration_seconds / 60.0, 2) if duration_seconds > 0 else 0.0
    total_sec_int = max(0, int(round(duration_seconds)))
    formatted = f"{total_sec_int // 60}:{total_sec_int % 60:02d}"
    return {
        "duration_seconds": round(duration_seconds, 1),
        "duration_formatted": formatted,
        "exact_minutes": exact_minutes,
        "template_minutes": template_minutes,
        "actual_minutes": actual_minutes,
        "stated_minutes": stated_minutes,
        "drift_threshold_minutes": drift_threshold_minutes,
        "prefix": prefix,
        "auto_synced": bool(drifted),
        "title_has_legacy_prefix": title_has_legacy_prefix,
        "title_drifted": title_drifted,
        "description_drifted": has_template_5_in_desc,
    }


def _ensure_youtube_title_prefix(
    title: str,
    *,
    duration_seconds: Optional[float] = None,
    preserve_explicit_minutes: bool = False,
) -> str:
    """Normalize title and strip any leading X分鐘瞭解:/X分鐘了解: prefix to save mobile characters."""
    del duration_seconds, preserve_explicit_minutes
    title = normalize_to_taiwan_mandarin(str(title or "").strip())
    title = MINUTES_PREFIX_RE.sub("", title).strip()
    if len(title) > 100:
        title = title[:97].rstrip() + "..."
    return title


def _is_short_project(project: Project) -> bool:
    """Return True when a project is a vertical YouTube Short (9:16)."""
    settings = getattr(project, "settings", None) or getattr(project.data, "settings", None) or {}
    if settings.get("project_mode") == "shorts_via_antigravity":
        return True
    short_purpose = str(settings.get("short_purpose") or "").strip().lower()
    if short_purpose in ("standalone", "lure_for_long"):
        return True
    vid = settings.get("video") or {}
    ar = str(settings.get("aspect_ratio") or vid.get("aspect_ratio") or "").strip()
    if ar == "9:16":
        return True
    explicit_landscape = ar == "16:9"
    try:
        w = int(vid.get("width") or 0)
        h = int(vid.get("height") or 0)
        if w > 0 and h > w:
            return True
        if w > h > 0:
            explicit_landscape = True
    except (TypeError, ValueError):
        pass

    # Fallback: probe rendered MP4 dimensions/duration when metadata didn't explicitly declare 16:9
    if not explicit_landscape:
        try:
            final_abs = _resolve_final_video_path(project)
            if final_abs and final_abs.exists():
                from core.ffmpeg import probe as ffprobe_media

                info = ffprobe_media(final_abs)
                dur = float((info.get("format") or {}).get("duration") or 0.0)
                for st in info.get("streams") or []:
                    if st.get("codec_type") == "video":
                        sw = int(st.get("width") or 0)
                        sh = int(st.get("height") or 0)
                        if sw > 0 and sh > sw and (dur <= 0.0 or dur <= 185.0):
                            return True
                        break
        except Exception as exc:
            log.debug("Short probe fallback skipped for %s: %s", getattr(project, "id", "?"), exc)
    return False


def _format_youtube_title(
    title: str,
    *,
    is_short: bool = False,
    duration_seconds: Optional[float] = None,
    preserve_explicit_minutes: bool = False,
) -> str:
    """Format title cleanly for long-form documentaries vs. vertical Shorts."""
    if not is_short:
        return _ensure_youtube_title_prefix(
            title,
            duration_seconds=duration_seconds,
            preserve_explicit_minutes=preserve_explicit_minutes,
        )
    clean = normalize_to_taiwan_mandarin(str(title or "").strip())
    clean = MINUTES_PREFIX_RE.sub("", clean).strip()
    if not re.search(r"#shorts\b", clean, flags=re.IGNORECASE):
        if len(clean) + 8 <= 100:
            clean = f"{clean} #Shorts".strip()
        else:
            clean = f"{clean[:90].rstrip()} #Shorts"
    if len(clean) > 100:
        if re.search(r"#shorts\b", clean, flags=re.IGNORECASE):
            base = re.sub(r"\s*#shorts\b", "", clean, flags=re.IGNORECASE).strip()
            clean = f"{base[:91].rstrip()} #Shorts"
        else:
            clean = clean[:97].rstrip() + "..."
    return clean


def parse_youtube_video_id(value: str) -> str:
    """Extract an 11-character YouTube video ID from a URL or raw ID."""
    raw = str(value or "").strip()
    if not raw:
        return ""
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", raw):
        return raw
    patterns = [
        r"(?:youtube\.com/watch\?.*?v=)([A-Za-z0-9_-]{11})",
        r"(?:youtu\.be/)([A-Za-z0-9_-]{11})",
        r"(?:youtube\.com/shorts/)([A-Za-z0-9_-]{11})",
        r"(?:studio\.youtube\.com/video/)([A-Za-z0-9_-]{11})",
        r"(?:youtube\.com/embed/)([A-Za-z0-9_-]{11})",
    ]
    for pat in patterns:
        m = re.search(pat, raw)
        if m:
            return m.group(1)
    return ""


_SHORT_MATCH_STOPWORDS_ZH = {
    "台灣", "中國", "美國", "為何", "為什麼", "什麼", "如何", "怎麼",
    "揭密", "揭開", "真相", "解析", "完整", "分鐘", "瞭解", "了解",
    "上集", "下集", "短片", "影片", "故事", "傳說", "背後", "其實",
    "竟然", "這個", "這些", "我們", "他們", "真的", "不是", "只是",
    "可以", "就是", "因為", "所以", "如果", "沒有", "自己", "問題",
    "世界", "歷史", "可能", "需要", "發現", "大家", "到底", "怎麼樣",
}

_SHORT_MATCH_STOPWORDS_EN = {
    "project", "short", "short1", "short2", "short3", "shorts",
    "video", "youtube", "ep1", "ep2", "ep3", "test", "final", "temp",
    "the", "and", "for", "with", "from", "that", "this", "what", "why",
    "how", "into", "over", "about", "part", "new", "old", "via",
}


def _extract_title_match_features(text: str, project_id: str = "") -> dict[str, set[str]]:
    """Extract normalized quoted phrases, CJK n-grams, and ASCII/slug keywords for title matching."""
    raw = str(text or "").replace("臺", "台")
    raw = re.sub(r"#shorts\b", " ", raw, flags=re.IGNORECASE)

    quoted: set[str] = set()
    for grp in re.findall(r"[「『《]([^」』》]{2,16})[」』》]", raw):
        q = re.sub(r"[\s\W_]+", "", grp).lower()
        if len(q) >= 2 and q not in _SHORT_MATCH_STOPWORDS_ZH and q not in _SHORT_MATCH_STOPWORDS_EN:
            quoted.add(q)

    # CJK contiguous runs -> 3-grams and filtered 2-grams
    ngrams3: set[str] = set()
    ngrams2: set[str] = set()
    for run in re.findall(r"[\u4e00-\u9fff]+", raw):
        if len(run) >= 3:
            for i in range(len(run) - 2):
                g3 = run[i : i + 3]
                if g3 not in _SHORT_MATCH_STOPWORDS_ZH:
                    ngrams3.add(g3)
        if len(run) >= 2:
            for i in range(len(run) - 1):
                g2 = run[i : i + 2]
                if g2 not in _SHORT_MATCH_STOPWORDS_ZH:
                    ngrams2.add(g2)

    # ASCII / alphanumeric tokens from title + project_id slug
    ascii_tokens: set[str] = set()
    for src in (raw.lower(), str(project_id or "").lower().replace("_", " ").replace("-", " ")):
        for tok in re.findall(r"[a-z][a-z0-9]{2,}", src):
            if tok not in _SHORT_MATCH_STOPWORDS_EN and not re.fullmatch(r"ep\d+", tok) and not re.fullmatch(r"short\d*", tok):
                ascii_tokens.add(tok)

    return {
        "quoted": quoted,
        "ngrams3": ngrams3,
        "ngrams2": ngrams2,
        "ascii": ascii_tokens,
    }


def suggest_linked_long_video_for_short(
    project: Project,
    title_override: Optional[str] = None,
    min_score: float = 6.0,
) -> Optional[dict[str, Any]]:
    """Suggest the best matching long-form video project for a Short based on title/topic/ID similarity."""
    from core.project_manager import PROJECTS_DIR

    if not PROJECTS_DIR.is_dir():
        return None

    short_title = str(
        title_override
        or getattr(project.data, "title", None)
        or getattr(project.data, "topic", None)
        or project.id
    ).strip()
    raw_topic = str(getattr(project.data, "topic", None) or "").strip()
    short_text = f"{short_title} {raw_topic}" if raw_topic and raw_topic not in short_title else short_title
    src_feat = _extract_title_match_features(short_text, project.id)
    if not any(src_feat.values()):
        return None

    best: Optional[dict[str, Any]] = None
    for pdir in PROJECTS_DIR.iterdir():
        if not pdir.is_dir() or pdir.name.startswith(".deleted_") or pdir.name == "specs":
            continue
        if pdir.name == project.id:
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

        s = data.get("settings") if isinstance(data.get("settings"), dict) else {}
        out = data.get("outputs") if isinstance(data.get("outputs"), dict) else {}
        if not (out.get("final") or out.get("youtube_video_id")):
            continue

        mode = str(s.get("project_mode") or "").strip().lower()
        aspect = str(s.get("aspect_ratio") or (s.get("video") or {}).get("aspect_ratio") or "").strip()
        if aspect == "9:16" or mode in ("shorts_via_antigravity", "short_drama"):
            continue

        cand_title = str(data.get("title") or data.get("topic") or pdir.name).strip()
        cand_topic = str(data.get("topic") or "").strip()
        cand_text = f"{cand_title} {cand_topic}" if cand_topic and cand_topic not in cand_title else cand_title
        cand_feat = _extract_title_match_features(cand_text, pdir.name)

        shared_quoted = sorted(src_feat["quoted"] & cand_feat["quoted"])
        shared_g3 = sorted(src_feat["ngrams3"] & cand_feat["ngrams3"])
        shared_g2 = sorted(src_feat["ngrams2"] & cand_feat["ngrams2"])
        shared_ascii = sorted(src_feat["ascii"] & cand_feat["ascii"])

        # Drop 2-grams already covered inside a matched 3-gram or quoted phrase
        covered_by_longer = set(shared_quoted) | set(shared_g3)
        novel_g2 = [g for g in shared_g2 if not any(g in longer for longer in covered_by_longer)]

        score = (
            min(3, len(shared_quoted)) * 6.0
            + min(3, len(shared_g3)) * 6.0
            + min(4, len(novel_g2)) * 2.5
            + min(3, len(shared_ascii)) * 5.0
        )
        if score < min_score:
            continue

        yt_vid = parse_youtube_video_id(str(out.get("youtube_video_id") or out.get("youtube_url") or ""))
        if yt_vid:
            score += 0.5
        yt_url = str(out.get("youtube_url") or (f"https://www.youtube.com/watch?v={yt_vid}" if yt_vid else "")).strip()

        matched_terms: list[str] = []
        for term in (*shared_quoted, *shared_g3, *shared_ascii, *novel_g2):
            if term not in matched_terms:
                matched_terms.append(term)
            if len(matched_terms) >= 5:
                break

        candidate = {
            "project_id": pdir.name,
            "title": cand_title,
            "youtube_video_id": yt_vid,
            "youtube_url": yt_url,
            "score": round(score, 2),
            "matched_terms": matched_terms,
        }
        if best is None or candidate["score"] > best["score"]:
            best = candidate

    return best


def get_short_funnel_info(project: Project) -> dict[str, Any]:
    """Return resolved Short purpose and linked long-form video metadata."""
    settings = getattr(project.data, "settings", None) or {}
    raw_purpose = str(settings.get("short_purpose") or "").strip().lower()
    short_purpose = raw_purpose if raw_purpose in ("standalone", "lure_for_long") else ""
    linked_pid = str(settings.get("linked_long_project_id") or "").strip()
    linked_url = str(settings.get("linked_long_video_url") or "").strip()
    linked_vid = parse_youtube_video_id(str(settings.get("linked_long_video_id") or "") or linked_url)
    linked_title = str(settings.get("linked_long_video_title") or "").strip()

    if linked_pid:
        try:
            target = Project(linked_pid)
            t_out = target.data.outputs or {}
            if not linked_vid:
                linked_vid = parse_youtube_video_id(
                    str(t_out.get("youtube_video_id") or t_out.get("youtube_url") or "")
                )
            if not linked_url:
                linked_url = str(t_out.get("youtube_url") or "").strip()
            if not linked_title:
                linked_title = str(target.data.title or target.data.topic or target.id).strip()
        except Exception:
            pass

    if linked_vid and not linked_url:
        linked_url = f"https://www.youtube.com/watch?v={linked_vid}"

    return {
        "short_purpose": short_purpose,
        "linked_long_project_id": linked_pid,
        "linked_long_video_id": linked_vid,
        "linked_long_video_title": linked_title,
        "linked_long_video_url": linked_url,
    }


def _read_project_script_text(project: Project) -> str:
    for cand_path in [
        project.path("script", "script.txt"),
        project.path("script", "script.md"),
        project.path("script", "narration.txt"),
    ]:
        if cand_path.exists():
            try:
                return cand_path.read_text(encoding="utf-8").strip()
            except Exception:
                pass
    return ""


def _raw_project_title(project: Project) -> str:
    pdata = project.data
    raw_title = pdata.title.strip() if pdata.title else pdata.topic.strip()
    return raw_title.strip('"\'#*')


def _mobile_safe_body_limit(is_short: bool) -> float:
    """Max display-unit budget for the title body before optional #Shorts suffix."""
    return 19.5 if is_short else MOBILE_TITLE_SAFE_UNITS


def _get_cached_luring_title(project: Project, raw_title: str) -> Optional[tuple[str, list[str]]]:
    clean_raw = normalize_to_taiwan_mandarin(str(raw_title or "").strip().strip("\"'#*"))
    cached = project.data.settings.get("youtube_luring_title_cache") or {}
    if (
        isinstance(cached, dict)
        and cached.get("source_title") == clean_raw
        and cached.get("best_title")
    ):
        best_title = str(cached["best_title"])
        limit = _mobile_safe_body_limit(_is_short_project(project))
        if compute_mobile_display_units(best_title) > limit and not cached.get("mobile_safe_v2"):
            return None
        return best_title, list(cached.get("candidates") or [best_title])
    return None


def generate_luring_youtube_title(
    project: Project,
    raw_title: str,
    script_text: str = "",
    force_refresh: bool = False,
) -> tuple[str, list[str]]:
    """Use Gemini 4 Neon to craft a max-bait, retention-focused YouTube title in Taiwan Traditional Chinese.

    Optimizes simultaneously for maximum CTR (curiosity gap / open loop) and audience retention
    (payoff alignment with the opening hook and video climax). Caches the generated title on the
    project settings keyed by raw_title so reopening the upload modal is instant.
    """
    clean_raw = normalize_to_taiwan_mandarin(str(raw_title or "").strip().strip("\"'#*"))
    if not force_refresh:
        cached_pair = _get_cached_luring_title(project, clean_raw)
        if cached_pair is not None:
            return cached_pair

    excerpt = (script_text or "").strip()[:1800]
    if not excerpt:
        try:
            scenes = project.active_scenes()
            excerpt = "\n".join((s.narration or s.visual_description or "")[:200] for s in scenes[:8])
        except Exception:
            excerpt = ""

    is_short = _is_short_project(project)
    body_limit = _mobile_safe_body_limit(is_short)
    prompt_max_chars = 20 if is_short else 26
    length_rule = (
        "每個標題長度嚴格控制在 14～20 個全形中文字之間（不含 #Shorts，加上 #Shorts 後總寬度 <= 24 寬度單位；嚴禁加上 #Shorts 或任何「5分鐘瞭解:」「X分鐘瞭解:」前綴），確保手機 Shorts 滑動時一眼看完不截斷。"
        if is_short
        else "每個標題長度嚴格控制在 18～26 個全形中文字之間（<= 26 寬度單位；嚴禁加上任何「5分鐘瞭解:」或「X分鐘瞭解:」前綴，節省手機版標題字數），確保手機版列表頁完全不截斷。"
    )

    try:
        from providers.llm import LLMClient
        llm = LLMClient("script", provider_override="gemini-4-neon")
        prompt = f"""你是台灣百萬訂閱知識型 YouTube 頻道的「極致誘餌 × 高留存率」爆款標題總監（Max Bait & Retention Strategist，專精把 CTR 點擊率與平均觀看時長 AVD 同時拉到極限）。
請根據以下影片主題與腳本內容，產出 3 個不同切角、具備最強點擊誘餌（Max Bait）與高留存懸念（Retention Focus）的繁體中文 YouTube 標題，並選出綜合「點擊率 × 完播率」最強的 1 個作為 best_title。

原始主題：{clean_raw}
腳本內容摘要：
{excerpt or clean_raw}

【極致誘餌 × 高留存率標題鐵則（Max Bait & Retention Focus）】
1. **Max Bait（前 10～14 字瞬間開鉤）**：開頭必須直接引爆「極端反差數字」「顛覆常識衝突」「隱藏真相／不願曝光的漏洞」或「高利害關係疑問」（例如：`花1兆美元竟造不出船？美軍最怕曝光的致命死穴`、`這21國根本沒軍隊，為何敵國反而不敢動手？`、`你以為的贏家其實快崩盤？背後代價有多恐怖`）。
2. **絕不在標題爆雷答案（Open Loop 懸念鎖定）**：把最關鍵的結果、原因、人名或最終反轉「藏起來」，用未解懸念逼迫觀眾非點不可（例如寫「最大贏家竟是『沒人提的他』？」而不是直接爆雷姓名）；並確保標題在手機端 `<= {prompt_max_chars}` 寬度單位內完整呈現核心鉤子，點進來後為了知道答案，自然一路看到中後段高潮。
3. **Retention Focus（留存率與完播率綁定，拒絕空殼假標題黨）**：所有高張力誘餌都必須精準錨定腳本裡**真實存在的核心衝突、反轉或震撼數據**，讓觀眾在開場前 5～15 秒立刻感到「點對影片了」而不秒退，並在中後段獲得完整解答（Delayed Payoff），最大化 30 秒留存率與完播率。
4. **全面封殺平淡教科書句型**：嚴禁使用「深度解析」「全面了解」「帶你認識」「真相揭秘」「探討」「介紹」「整理」「總結」「懶人包」「為什麼只看…會誤判」等無聊字眼。
5. **3 組候選必須走 3 種不同高誘餌切角**：
   - 選項 1：極端數字反差／震撼規模切角
   - 選項 2：反直覺顛覆／「原來我們都想錯了」切角
   - 選項 3：高張力危機／隱藏代價／未解懸念切角
6. {length_rule}
7. 全部使用台灣繁體中文與台灣慣用語。

請只回傳嚴格 JSON：
{{
  "best_title": "點擊誘餌與留存張力最強的首選標題",
  "candidates": ["選項1", "選項2", "選項3"]
}}"""
        def _clean_pair(resp: Any) -> tuple[str, list[str]]:
            b = normalize_to_taiwan_mandarin(str((resp or {}).get("best_title") or "").strip().strip("\"'#*"))
            cs = [
                normalize_to_taiwan_mandarin(str(c).strip().strip("\"'#*"))
                for c in ((resp or {}).get("candidates") or [])
                if str(c).strip()
            ]
            if b and b not in cs:
                cs.insert(0, b)
            return b, cs

        def _fits(t: str) -> bool:
            return bool(t) and compute_mobile_display_units(t) <= body_limit

        data = llm.json(
            prompt,
            system="You are an elite Taiwanese YouTube title strategist specializing in maximum-bait CTR and high-retention open-loop framing. Output strict JSON only.",
            temperature=0.8,
            max_tokens=1024,
        )
        best, cands = _clean_pair(data)

        # Post-generation mobile-width gate
        if best and not _fits(best):
            fitting_cand = next((c for c in cands if _fits(c)), None)
            if fitting_cand:
                best = fitting_cand
            else:
                retry_prompt = f"""剛才產出的標題超過手機顯示寬度上限（必須 <= {prompt_max_chars} 個全形中文字／{body_limit:.1f} 寬度單位），在手機上會被截斷！
超長標題：「{best}」（目前 {compute_mobile_display_units(best):.1f} 寬度單位）
請在保留最強點擊誘餌與未解懸念的前提下，直接精簡改寫為 3 個手機完全不會截斷的繁體中文標題（每個嚴格 <= {prompt_max_chars} 個全形中文字，禁加片長前綴）。

請只回傳嚴格 JSON：
{{
  "best_title": "精簡後最強標題",
  "candidates": ["選項1", "選項2", "選項3"]
}}"""
                try:
                    retry_data = llm.json(
                        retry_prompt,
                        system="You are an elite Taiwanese YouTube title editor enforcing strict mobile title width limits. Output strict JSON only.",
                        temperature=0.5,
                        max_tokens=512,
                    )
                    r_best, r_cands = _clean_pair(retry_data)
                    all_pool = [t for t in [r_best, *r_cands, best, *cands] if t]
                    dedup_pool = list(dict.fromkeys(all_pool))
                    fit_pool = [t for t in dedup_pool if _fits(t)]
                    if fit_pool:
                        best = fit_pool[0]
                        cands = fit_pool[:3] + [t for t in dedup_pool if t not in fit_pool][: max(0, 3 - len(fit_pool))]
                    else:
                        cands = sorted(dedup_pool, key=compute_mobile_display_units)[:3]
                        best = cands[0]
                except Exception as retry_exc:
                    log.warning("Mobile-width retry failed for %s (%s)", project.id, retry_exc)

                if not _fits(best) and _fits(clean_raw) and re.search(r"[\u4e00-\u9fff]", clean_raw):
                    best = clean_raw
                    cands = [clean_raw, *[t for t in cands if t != clean_raw]][:3]

        if best:
            if best not in cands:
                cands.insert(0, best)
            cands = cands[:3]
            try:
                with project.lock:
                    project.data.settings["youtube_luring_title_cache"] = {
                        "source_title": clean_raw,
                        "best_title": best,
                        "candidates": cands,
                        "strategy": "max_bait_and_retention",
                        "mobile_safe_v2": True,
                    }
                    project.save()
            except Exception:
                pass
            return best, cands
    except Exception as exc:
        log.warning("Luring YouTube title generation failed for %s (%s); using raw title", project.id, exc)

    return clean_raw, [clean_raw] if clean_raw else []


def _append_upload_hashtags(description: str, tags: list[str], max_total: int = YOUTUBE_MAX_HASHTAGS) -> str:
    """Ensure the description ends with 3-5 focused hashtags (never >15, which YouTube ignores as spam)."""
    def hashtag_for(tag: str) -> str:
        normalized = normalize_to_taiwan_mandarin(str(tag or "").strip().lstrip("#"))
        token = "".join(char for char in normalized if char.isalnum() or char == "_")
        return f"#{token}" if token else ""

    existing_matches = [
        hashtag_for(match.group(1))
        for match in re.finditer(r"(?<!\w)#([^\s#]+)", description or "")
    ]
    existing_lower = {h.casefold() for h in existing_matches if h}
    remaining_slots = max(0, max_total - len(existing_lower))
    if remaining_slots <= 0:
        return description or ""

    chosen = select_youtube_hashtags(tags or [], max_hashtags=max_total)
    additions = []
    for hashtag in chosen:
        if hashtag.casefold() not in existing_lower:
            existing_lower.add(hashtag.casefold())
            additions.append(hashtag)
            if len(additions) >= remaining_slots:
                break
    if not additions:
        return description or ""

    suffix = "\n\n" + " ".join(additions)
    body = (description or "").rstrip()
    if len(body) + len(suffix) > 5000:
        body = body[:max(0, 5000 - len(suffix))].rstrip()
    return (body + suffix)[:5000]

# Standard scopes for uploading videos, setting thumbnails, reading channel info, and managing playlists.
PLAYLIST_WRITE_SCOPES = (
    "https://www.googleapis.com/auth/youtube",
    "https://www.googleapis.com/auth/youtube.force-ssl",
)

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/youtube",
    "https://www.googleapis.com/auth/youtube.force-ssl",
]

CLIENT_SECRETS_FILE = YOUTUBE_DIR / "client_secrets.json"
TOKEN_FILE = YOUTUBE_DIR / "token.json"

# In-memory tracking for OAuth flow and active uploads
_auth_lock = threading.Lock()
_auth_state: dict[str, Any] = {
    "status": "idle",  # idle | in_progress | success | error
    "message": "",
    "started_at": None,
    "completed_at": None,
}

_upload_lock = threading.Lock()
active_uploads: dict[str, dict[str, Any]] = {}
_upload_cancel_events: dict[str, threading.Event] = {}

_channel_info_lock = threading.Lock()
_CHANNEL_INFO_TTL_SECONDS = 600.0
_channel_info_cache: dict[str, Any] = {
    "data": None,
    "fetched_at": 0.0,
    "token_sig": None,
}

_music_catalog_cache: dict[str, Any] = {
    "mtime_ns": None,
    "by_basename": {},
}

_enrich_locks_guard = threading.Lock()
_luring_title_locks: dict[str, threading.Lock] = {}
_thumb_render_locks: dict[str, threading.Lock] = {}
_seo_tags_locks: dict[str, threading.Lock] = {}


def _get_project_enrich_lock(registry: dict[str, threading.Lock], project_id: str) -> threading.Lock:
    with _enrich_locks_guard:
        lock = registry.get(project_id)
        if lock is None:
            lock = threading.Lock()
            registry[project_id] = lock
        return lock


def _get_token_signature() -> Optional[tuple[int, int]]:
    if not TOKEN_FILE.exists():
        return None
    try:
        st = TOKEN_FILE.stat()
        return (st.st_mtime_ns, st.st_size)
    except OSError:
        return None


def invalidate_channel_info_cache() -> None:
    global _last_channel_error
    with _channel_info_lock:
        _channel_info_cache["data"] = None
        _channel_info_cache["fetched_at"] = 0.0
        _channel_info_cache["token_sig"] = None
    _last_channel_error = None


class UploadCancelled(Exception):
    """Raised when the user asks to stop an upload between transfer chunks."""


def _mark_upload_cancelled(project_id: str) -> None:
    with _upload_lock:
        state = active_uploads.get(project_id, {})
        state.update({
            "status": "cancelled",
            "completed_at": datetime.now().isoformat(),
            "error": None,
        })
        active_uploads[project_id] = state
    log.info("YouTube upload cancelled for project %s", project_id)


def ensure_youtube_dir() -> Path:
    """Ensure directory for youtube credentials exists."""
    YOUTUBE_DIR.mkdir(parents=True, exist_ok=True)
    return YOUTUBE_DIR


def get_client_secrets_path() -> Optional[Path]:
    """Return path to client_secrets.json if it exists."""
    if CLIENT_SECRETS_FILE.exists() and CLIENT_SECRETS_FILE.stat().st_size > 10:
        return CLIENT_SECRETS_FILE
    # Also check ROOT directory for client_secrets.json
    root_secrets = DATA_DIR.parent / "client_secrets.json"
    if root_secrets.exists() and root_secrets.stat().st_size > 10:
        return root_secrets
    return None


def save_client_secrets_data(data: dict | str) -> bool:
    """Save client secrets JSON to data/youtube/client_secrets.json."""
    ensure_youtube_dir()
    if isinstance(data, str):
        parsed = json.loads(data)
    else:
        parsed = data

    # Verify standard Google OAuth client structure
    if "installed" not in parsed and "web" not in parsed:
        raise ValueError("Invalid client secrets JSON: missing 'installed' or 'web' client configuration.")

    CLIENT_SECRETS_FILE.write_text(json.dumps(parsed, indent=2), encoding="utf-8")
    invalidate_channel_info_cache()
    log.info("Saved YouTube client_secrets.json to %s", CLIENT_SECRETS_FILE)
    return True


def get_credentials() -> Optional[Credentials]:
    """Load valid credentials or refresh them if expired (preserving legacy token scopes)."""
    ensure_youtube_dir()
    if not TOKEN_FILE.exists():
        return None

    try:
        # Do NOT pass expanded SCOPES here: tokens minted before playlist support only hold
        # upload+readonly, and forcing the new scope list triggers invalid_scope on refresh.
        creds = Credentials.from_authorized_user_file(str(TOKEN_FILE))
        if creds and creds.expired and creds.refresh_token:
            log.info("YouTube token expired. Refreshing token...")
            creds.refresh(Request())
            TOKEN_FILE.write_text(creds.to_json(), encoding="utf-8")
            log.info("YouTube token refreshed successfully.")
        return creds if creds and creds.valid else None
    except Exception as e:
        log.warning("Failed to load or refresh YouTube credentials: %s", e)
        return None


def has_playlist_write_scope(creds: Optional[Credentials] = None) -> bool:
    """Return True if the active YouTube OAuth token includes playlist write permission."""
    active_creds = creds if creds is not None else get_credentials()
    scopes: list[str] = []
    if active_creds is not None and getattr(active_creds, "scopes", None):
        scopes = [str(s) for s in active_creds.scopes if s]
    elif TOKEN_FILE.exists():
        try:
            raw = json.loads(TOKEN_FILE.read_text(encoding="utf-8"))
            if isinstance(raw, dict) and isinstance(raw.get("scopes"), list):
                scopes = [str(s) for s in raw["scopes"] if s]
        except Exception:
            scopes = []
    return any(s in PLAYLIST_WRITE_SCOPES for s in scopes)


def disconnect_youtube() -> bool:
    """Remove stored token.json to disconnect channel."""
    invalidate_channel_info_cache()
    if TOKEN_FILE.exists():
        try:
            TOKEN_FILE.unlink()
            log.info("Disconnected YouTube credentials (removed %s)", TOKEN_FILE)
            return True
        except Exception as e:
            log.error("Failed to remove token file: %s", e)
            return False
    return True


def get_youtube_service(timeout: int = 90) -> Optional[Resource]:
    """Build and return an authorized YouTube Resource object."""
    creds = get_credentials()
    if not creds:
        return None
    try:
        # Bound each API request so a stalled network cannot leave uploads pending forever.
        http = AuthorizedHttp(creds, http=httplib2.Http(timeout=timeout))
        # YouTube resumable uploads use 308 to mean "Resume Incomplete", not a redirect.
        http.http.redirect_codes = tuple(code for code in http.http.redirect_codes if code != 308)
        return build("youtube", "v3", http=http)
    except Exception as e:
        log.error("Failed to build YouTube service: %s", e)
        return None


_last_channel_error: Optional[dict[str, Any]] = None


def get_channel_info(force_refresh: bool = False) -> Optional[dict[str, Any]]:
    """Retrieve authenticated channel profile (title, handle, avatar, subscriber count).

    Caches successful lookups in memory for 10 minutes (keyed by token.json mtime/size)
    so opening the One-Click YouTube Upload modal does not block on a live Google API round-trip.
    """
    global _last_channel_error
    token_sig = _get_token_signature()
    if not force_refresh and token_sig is not None:
        with _channel_info_lock:
            cached_data = _channel_info_cache.get("data")
            if (
                cached_data is not None
                and _channel_info_cache.get("token_sig") == token_sig
                and (time.monotonic() - float(_channel_info_cache.get("fetched_at") or 0.0)) < _CHANNEL_INFO_TTL_SECONDS
            ):
                return dict(cached_data)

    service = get_youtube_service(timeout=15)
    if not service:
        return None

    try:
        response = service.channels().list(
            part="snippet,statistics,contentDetails",
            mine=True
        ).execute()

        _last_channel_error = None
        items = response.get("items", [])
        if not items:
            return None

        ch = items[0]
        snippet = ch.get("snippet", {})
        stats = ch.get("statistics", {})

        handle = snippet.get("customUrl", "")
        if handle and not handle.startswith("@"):
            handle = f"@{handle}"

        result = {
            "channel_id": ch.get("id"),
            "title": snippet.get("title", ""),
            "handle": handle,
            "description": snippet.get("description", ""),
            "avatar_url": snippet.get("thumbnails", {}).get("default", {}).get("url", ""),
            "subscriber_count": stats.get("subscriberCount", "0"),
            "video_count": stats.get("videoCount", "0"),
            "view_count": stats.get("viewCount", "0"),
        }
        with _channel_info_lock:
            _channel_info_cache["data"] = dict(result)
            _channel_info_cache["fetched_at"] = time.monotonic()
            _channel_info_cache["token_sig"] = _get_token_signature()
        return result
    except HttpError as e:
        err_str = str(e)
        log.warning("HttpError fetching YouTube channel info: %s", err_str)
        import re
        m = re.search(r"https://console\.developers\.google\.com/apis/api/youtube\.googleapis\.com/overview\?project=\d+", err_str)
        enable_url = m.group(0) if m else "https://console.cloud.google.com/apis/library/youtube.googleapis.com"
        _last_channel_error = {
            "type": "api_not_enabled" if ("accessNotConfigured" in err_str or "has not been used in project" in err_str or "is disabled" in err_str) else "http_error",
            "message": "YouTube Data API v3 has not been enabled in your Google Cloud Project." if ("accessNotConfigured" in err_str or "has not been used in project" in err_str or "is disabled" in err_str) else err_str,
            "enable_url": enable_url,
            "status_code": getattr(e.resp, 'status', 403),
            "details": err_str,
        }
        return None
    except Exception as e:
        log.warning("Failed to fetch YouTube channel info: %s", e)
        _last_channel_error = {
            "type": "general_error",
            "message": str(e),
            "enable_url": None,
        }
        return None


def get_youtube_status(force_refresh: bool = False) -> dict[str, Any]:
    """Get the aggregate YouTube connection status."""
    settings = load_settings().get("youtube", {})
    target_channel = settings.get("channel_handle", "@tsaotsao64")
    target_url = settings.get("channel_url", "https://www.youtube.com/@tsaotsao64")

    secrets_path = get_client_secrets_path()
    has_secrets = secrets_path is not None

    channel_info = None
    is_authenticated = False

    creds = get_credentials()
    if creds and creds.valid:
        is_authenticated = True
        channel_info = get_channel_info(force_refresh=force_refresh)

    with _auth_lock:
        auth_status = dict(_auth_state)

    is_matched_target = False
    if channel_info and channel_info.get("handle"):
        is_matched_target = channel_info["handle"].lower() == target_channel.lower()

    studio_url = (
        f"https://studio.youtube.com/channel/{channel_info['channel_id']}"
        if (channel_info and channel_info.get("channel_id"))
        else "https://studio.youtube.com/"
    )

    return {
        "is_configured": has_secrets,
        "is_authenticated": is_authenticated,
        "channel": channel_info,
        "channel_error": _last_channel_error,
        "target_channel": target_channel,
        "target_channel_url": target_url,
        "is_matched_target": is_matched_target,
        "auth_state": auth_status,
        "token_file_exists": TOKEN_FILE.exists(),
        "client_secrets_path": str(secrets_path) if secrets_path else None,
        "default_privacy": settings.get("default_privacy", "unlisted"),
        "default_category_id": settings.get("default_category_id", "28"),
        "default_allow_comments": bool(settings.get("allow_comments", True)),
        "default_auto_add_to_playlist": bool(settings.get("auto_add_to_playlist", True)),
        "has_playlist_scope": has_playlist_write_scope(creds) if is_authenticated else False,
        "studio_upload_defaults_url": studio_url,
    }


_active_flow: Optional[InstalledAppFlow] = None
_auth_server: Optional[HTTPServer] = None
_auth_redirect_uri: str = ""


def get_free_port(preferred: int = 8090) -> int:
    """Find an open TCP port on localhost for OAuth redirect."""
    for p in [preferred, 8091, 8092, 8095, 8888]:
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(("localhost", p))
                return s.getsockname()[1]
        except Exception:
            continue
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("localhost", 0))
        return s.getsockname()[1]


class OAuthCallbackHandler(BaseHTTPRequestHandler):
    """HTTP handler to receive Google OAuth 2.0 authorization code redirect."""

    def log_message(self, format, *args):
        # Suppress standard noisy access logs
        pass

    def do_GET(self):
        global _auth_state, _active_flow
        parsed = urllib.parse.urlparse(self.path)

        if parsed.path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return

        qs = urllib.parse.parse_qs(parsed.query)
        code = qs.get("code", [None])[0]
        error = qs.get("error", [None])[0]

        if error:
            with _auth_lock:
                _auth_state = {
                    "status": "error",
                    "message": f"Google authorization error: {error}",
                    "completed_at": datetime.now().isoformat(),
                }
            self.send_response(400)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(f"<h1>Authorization Failed</h1><p>{error}</p>".encode("utf-8"))
            return

        if code and _active_flow:
            try:
                _active_flow.fetch_token(code=code)
                TOKEN_FILE.write_text(_active_flow.credentials.to_json(), encoding="utf-8")
                invalidate_channel_info_cache()
                ch_info = get_channel_info(force_refresh=True)
                ch_handle = ch_info.get("handle", "@tsaotsao64") if ch_info else "@tsaotsao64"
                ch_title = ch_info.get("title", "曹曹瞭事") if ch_info else "曹曹瞭事"

                with _auth_lock:
                    _auth_state = {
                        "status": "success",
                        "message": f"Successfully authorized with channel: {ch_title} ({ch_handle})",
                        "completed_at": datetime.now().isoformat(),
                    }

                success_html = f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <title>YouTube Connected</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #080d16; color: #fff; text-align: center; padding: 60px 20px; }}
    .box {{ background: #0f172a; border: 1px solid #1e3a8a; border-radius: 12px; max-width: 500px; margin: 0 auto; padding: 36px 24px; box-shadow: 0 10px 40px rgba(0,0,0,0.8); }}
    h1 {{ color: #34d399; margin-bottom: 8px; font-size: 24px; }}
    p {{ color: #94a3b8; font-size: 14px; line-height: 1.6; margin: 8px 0; }}
    .badge {{ display: inline-block; background: #064e3b; color: #34d399; font-weight: 700; padding: 6px 14px; border-radius: 6px; margin: 16px 0; border: 1px solid #059669; }}
  </style>
</head>
<body>
  <div class="box">
    <div style="font-size: 52px; margin-bottom: 12px;">🎉</div>
    <h1>Authorization Successful!</h1>
    <div class="badge">Connected: {ch_title} ({ch_handle})</div>
    <p>Your Google YouTube credentials have been safely verified and stored.</p>
    <p style="color: #60a5fa; font-weight: 600; margin-top: 18px;">You can now close this tab and return to the AI Video Creator dashboard.</p>
  </div>
</body>
</html>"""
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(success_html.encode("utf-8"))
                log.info("YouTube OAuth callback successful for channel %s (%s)", ch_title, ch_handle)
            except Exception as e:
                log.error("Failed to exchange OAuth token: %s", e)
                with _auth_lock:
                    _auth_state = {
                        "status": "error",
                        "message": f"Token exchange failed: {str(e)}",
                        "completed_at": datetime.now().isoformat(),
                    }
                self.send_response(500)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(f"<h1>Authorization Error</h1><p>{str(e)}</p>".encode("utf-8"))
        else:
            self.send_response(400)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"<h1>No authorization code received</h1>")


def start_oauth_flow() -> dict[str, Any]:
    """Trigger the local OAuth login flow, start callback server, and return the auth URL."""
    global _active_flow, _auth_server, _auth_redirect_uri, _auth_state
    secrets_path = get_client_secrets_path()
    if not secrets_path:
        return {"status": "error", "message": "Missing client_secrets.json. Upload credentials first."}

    # If there's an existing listener running, close it
    if _auth_server:
        try:
            _auth_server.server_close()
        except Exception:
            pass

    port = get_free_port(8090)
    _auth_redirect_uri = f"http://localhost:{port}/"

    try:
        ensure_youtube_dir()
        flow = InstalledAppFlow.from_client_secrets_file(
            str(secrets_path),
            SCOPES,
            redirect_uri=_auth_redirect_uri
        )
        _active_flow = flow

        auth_url, _ = flow.authorization_url(
            access_type="offline",
            include_granted_scopes="true",
            prompt="consent"
        )

        with _auth_lock:
            _auth_state = {
                "status": "in_progress",
                "message": "Waiting for Google login...",
                "auth_url": auth_url,
                "port": port,
                "started_at": datetime.now().isoformat(),
                "completed_at": None,
            }

        server = HTTPServer(("localhost", port), OAuthCallbackHandler)
        _auth_server = server

        def _serve_worker():
            try:
                server.timeout = 300  # 5 minutes
                server.handle_request()
            except Exception as ex:
                log.warning("OAuth server listener error: %s", ex)
            finally:
                try:
                    server.server_close()
                except Exception:
                    pass

        thread = threading.Thread(target=_serve_worker, daemon=True)
        thread.start()

        # Attempt standard OS browser open
        try:
            webbrowser.open(auth_url, new=1)
        except Exception as e:
            log.warning("Could not auto-open browser via python: %s", e)

        return {
            "status": "started",
            "auth_url": auth_url,
            "port": port,
            "message": "Authorization started. Open the Google Sign-in URL to complete connection.",
        }

    except Exception as e:
        log.error("Failed to start OAuth flow: %s", e)
        with _auth_lock:
            _auth_state = {
                "status": "error",
                "message": f"Failed to start OAuth: {str(e)}",
                "completed_at": datetime.now().isoformat(),
            }
        return {"status": "error", "message": str(e)}


def submit_auth_code(code_or_url: str) -> dict[str, Any]:
    """Allow manually pasting redirected URL or authorization code if localhost callback is blocked."""
    global _active_flow, _auth_redirect_uri
    secrets_path = get_client_secrets_path()
    if not secrets_path:
        raise ValueError("Missing client_secrets.json")

    code = code_or_url.strip()
    if "code=" in code:
        parsed = urllib.parse.urlparse(code)
        qs = urllib.parse.parse_qs(parsed.query)
        code = qs.get("code", [code])[0]

    code = code.strip()
    if not code:
        raise ValueError("No valid authorization code provided.")

    flow = _active_flow
    if not flow:
        redirect_uri = _auth_redirect_uri or "http://localhost:8090/"
        flow = InstalledAppFlow.from_client_secrets_file(
            str(secrets_path), SCOPES, redirect_uri=redirect_uri
        )

    flow.fetch_token(code=code)
    TOKEN_FILE.write_text(flow.credentials.to_json(), encoding="utf-8")
    invalidate_channel_info_cache()
    ch_info = get_channel_info(force_refresh=True)
    ch_handle = ch_info.get("handle", "@tsaotsao64") if ch_info else "@tsaotsao64"
    ch_title = ch_info.get("title", "曹曹瞭事") if ch_info else "曹曹瞭事"

    with _auth_lock:
        _auth_state = {
            "status": "success",
            "message": f"Successfully authorized with channel: {ch_title} ({ch_handle})",
            "completed_at": datetime.now().isoformat(),
        }

    return {"status": "success", "channel": ch_info}


def build_youtube_chapters(
    scenes: list[Any],
    min_chunk_seconds: float = 15.0,
    max_chunk_seconds: float = 180.0,
) -> list[str]:
    """Combine many smaller scene segments into bigger, coherent narrative chapter chunks for YouTube."""
    from core.chapter_framework import plan_chapter_chunks
    chunks = plan_chapter_chunks(scenes, min_chunk_seconds=min_chunk_seconds, max_chunk_seconds=max_chunk_seconds)
    return [c.youtube_line for c in chunks]


def collect_project_asset_attributions(project: Project) -> list[str]:
    """Collect and format citations and attributions for YouTube footage, Wikimedia photos, and music assets used in the video."""
    lines: list[str] = []
    scenes = project.active_scenes()

    yt_items: dict[str, dict[str, Any]] = {}
    image_items: dict[str, dict[str, Any]] = {}

    for s in scenes:
        im = s.image.meta or {}
        an = s.animation.meta or {}
        ms = getattr(s, "media_source", "ai") or "ai"
        sk = (getattr(s, "search_keyword", "") or "").strip()

        # 1. YouTube Footage / Screenshots
        vid = im.get("video_id") or an.get("video_id")
        if not vid and sk:
            from providers.youtube_snippet_client import extract_video_id
            vid = extract_video_id(sk)

        yt_url = im.get("url") or an.get("source_url") or an.get("url")
        if vid:
            yt_url = f"https://www.youtube.com/watch?v={vid}"
        elif sk.startswith("http") and ("youtube.com" in sk or "youtu.be" in sk):
            yt_url = sk

        is_youtube = bool(
            (yt_url and ("youtube.com" in yt_url or "youtu.be" in yt_url)) or
            vid or
            ms in ("youtube_snippet", "youtube_screenshot") or
            im.get("provider") == "youtube" or
            an.get("provider") == "youtube"
        )

        if is_youtube and yt_url:
            raw_title = im.get("title") or an.get("title") or (sk if not sk.startswith("http") else "")
            channel = im.get("channel") or an.get("channel") or im.get("author") or an.get("author") or ""
            key = vid or yt_url
            if key not in yt_items:
                yt_items[key] = {
                    "title": raw_title,
                    "url": yt_url,
                    "channel": channel,
                    "scenes": [s.scene_id],
                }
            else:
                yt_items[key]["scenes"].append(s.scene_id)
            continue

        # 2. Online Stock / Wikimedia Commons Images
        raw_title_check = str(im.get("title") or an.get("title") or "")
        is_manual_or_generated = (
            ms == "manual"
            or im.get("provider") in ("manual", "upload", "gemini", "imagen3", "nano-banana", "nano-banana-2.1", "flux", "comfyui")
            or raw_title_check.startswith("Gemini_Generated_Image")
        )
        is_online_image = (not is_manual_or_generated) and bool(
            ms in ("wikimedia", "stock", "stock_portrait", "stock_photos") or
            im.get("provider") in ("stock", "wikimedia") or
            im.get("source") in ("wikimedia", "wikipedia") or
            an.get("provider") == "stock_video" or
            (im.get("url") and any(d in im.get("url") for d in ("wikimedia.org", "wikipedia.org", "pexels.com", "unsplash.com", "archive.org")))
        )

        img_url = im.get("url") or an.get("url") or ""
        if is_online_image and img_url:
            clean_url = img_url.split("?")[0] if "?" in img_url else img_url
            raw_title = im.get("title") or an.get("title") or sk or "線上素材"
            author = im.get("author") or an.get("author") or ""
            license_str = im.get("license") or an.get("license") or ""
            key = clean_url
            if key not in image_items:
                image_items[key] = {
                    "title": raw_title,
                    "author": author,
                    "license": license_str,
                    "url": clean_url,
                    "scenes": [s.scene_id],
                }
            else:
                image_items[key]["scenes"].append(s.scene_id)

    # 3. Background Music (Soundtrack)
    music_items: list[dict[str, Any]] = []
    music_plan_file = project.path("music", "music_plan.json")
    if music_plan_file.exists():
        try:
            plan_data = json.loads(music_plan_file.read_text(encoding="utf-8"))
            seen_tracks = set()
            catalog_file = DATA_DIR / "music" / "catalog.json"
            catalog_by_basename: dict[str, dict[str, Any]] = {}
            if catalog_file.exists():
                try:
                    cat_mtime = catalog_file.stat().st_mtime_ns
                    if _music_catalog_cache["mtime_ns"] == cat_mtime:
                        catalog_by_basename = _music_catalog_cache["by_basename"]
                    else:
                        cdata = json.loads(catalog_file.read_text(encoding="utf-8"))
                        parsed_map: dict[str, dict[str, Any]] = {}
                        for t in cdata.get("tracks", []):
                            bn = t.get("basename") or Path(t.get("filename", "")).name
                            if bn:
                                parsed_map[bn.lower()] = t
                        _music_catalog_cache["mtime_ns"] = cat_mtime
                        _music_catalog_cache["by_basename"] = parsed_map
                        catalog_by_basename = parsed_map
                except Exception:
                    pass

            for seg in plan_data:
                tr_name = seg.get("name") or Path(seg.get("track", "")).name
                if not tr_name or tr_name.lower() in seen_tracks:
                    continue
                seen_tracks.add(tr_name.lower())
                cat_entry = catalog_by_basename.get(tr_name.lower(), {})
                composer = cat_entry.get("composer") or cat_entry.get("license", {}).get("artist") or cat_entry.get("artist")
                work = cat_entry.get("work") or cat_entry.get("title") or tr_name
                desc = cat_entry.get("description")
                source = cat_entry.get("source")
                epoch = cat_entry.get("epoch")
                lic_info = seg.get("license") or cat_entry.get("license") or {}
                attr_text = seg.get("attribution_text") or lic_info.get("attribution_text")
                music_items.append({
                    "name": tr_name,
                    "composer": composer,
                    "work": work,
                    "epoch": epoch,
                    "description": desc,
                    "source": source,
                    "license": lic_info,
                    "attribution_text": attr_text,
                })
        except Exception as mex:
            log.warning("Could not read music plan for attributions: %s", mex)

    # 4. Research Citations
    research_sources: list[str] = []
    research_file = project.path("research", "research.json")
    if research_file.exists():
        try:
            rdata = json.loads(research_file.read_text(encoding="utf-8"))
            sources_list = rdata.get("sources", [])
            if isinstance(sources_list, list):
                for src in sources_list[:4]:
                    if src and isinstance(src, str):
                        research_sources.append(src.strip())
        except Exception:
            pass

    if not yt_items and not image_items and not music_items and not research_sources:
        return []

    lines.append("🌐 線上素材與引用來源（Online Asset Sources & Attributions）：")

    # Format YouTube Footage
    if yt_items:
        lines.append("🎬 YouTube 影片片段引用（Video Footage）：")
        for item in yt_items.values():
            title = item["title"]
            url = item["url"]
            channel = item["channel"]
            sids = item["scenes"]
            sid_str = f" [Scene #{sids[0]}]" if len(sids) == 1 else f" [Scenes #{sids[0]}-#{sids[-1]}]"
            if title and not title.startswith("http") and title.lower() != url.lower():
                ch_str = f"（頻道：{channel}）" if channel else ""
                lines.append(f"• {title}{ch_str}：{url}")
            else:
                lines.append(f"• YouTube 影像來源{sid_str}：{url}")

    # Format Images / Photography
    if image_items:
        if yt_items:
            lines.append("")
        lines.append("🖼️ 圖像與公眾授權照片（Images & Photography）：")
        for item in image_items.values():
            title = item["title"]
            if len(title) > 60:
                title = title[:57] + "..."
            author = item["author"]
            lic = item["license"]
            url = item["url"]
            meta_parts = []
            if author:
                meta_parts.append(f"by {author}")
            if lic:
                meta_parts.append(f"({lic})")
            meta_str = (" " + " ".join(meta_parts)) if meta_parts else ""
            lines.append(f'• "{title}"{meta_str}')
            lines.append(f"  {url}")

    # Format Music
    if music_items:
        if yt_items or image_items:
            lines.append("")
        lines.append("🎵 背景音樂引用（Soundtrack & Music - Lo-Fi Instrumental）：")
        for m in music_items:
            if m.get("attribution_text"):
                lines.append(f"• {m['attribution_text']}")
                lic_type = m.get("license", {}).get("license_type")
                if lic_type:
                    lines.append(f"  授權協議（License）：{lic_type}（商業許可，依協議註明出處）")
            elif m.get("composer") and m.get("work"):
                epoch_str = f" ({m['epoch']})" if m.get("epoch") else ""
                lines.append(f"• {m['composer']}：《{m['work']}》{epoch_str}（OpenOpus / 公共領域 Public Domain）")
            elif m.get("description"):
                clean_name = Path(m["name"]).stem.replace("_", " ")
                lines.append(f"• {clean_name} - {m['description']}")
            else:
                clean_name = Path(m["name"]).stem.replace("_", " ")
                lines.append(f"• {clean_name}（Royalty-Free Audio Library）")

    # Format Research Sources
    if research_sources:
        if yt_items or image_items or music_items:
            lines.append("")
        lines.append("📚 參考文獻與資料來源（References & Citations）：")
        for src in research_sources:
            lines.append(f"• {src}")

    return lines


def _resolve_final_video_path(project: Project) -> Optional[Path]:
    pdata = project.data
    final_rel = pdata.outputs.get("final") or f"final/{project.id}.mp4"
    final_abs = project.abs(final_rel)
    if (not final_abs or not final_abs.exists()) and pdata.outputs.get("external_archive_path"):
        ext_candidate = Path(pdata.outputs["external_archive_path"])
        if ext_candidate.exists():
            final_abs = ext_candidate
    return final_abs


def _thumbnail_needs_render(project: Project, final_abs: Optional[Path] = None) -> bool:
    styled_thumb = project.path("output", "thumbnail.png")
    if not styled_thumb.exists():
        return True
    if final_abs is None:
        final_abs = _resolve_final_video_path(project)
    if final_abs and final_abs.exists():
        try:
            if final_abs.stat().st_mtime > styled_thumb.stat().st_mtime:
                return True
        except OSError:
            pass
    return False


def ensure_luring_youtube_title(project: Project, force_refresh: bool = False) -> dict[str, Any]:
    """Generate (or return cached) high-CTR YouTube title for a project, deduplicated per project."""
    lock = _get_project_enrich_lock(_luring_title_locks, project.id)
    with lock:
        raw_title = _raw_project_title(project)
        script_text = _read_project_script_text(project)
        luring_title, title_candidates = generate_luring_youtube_title(
            project,
            raw_title,
            script_text=script_text,
            force_refresh=force_refresh,
        )
        if len(luring_title) > 95:
            title = luring_title[:92] + "..."
        else:
            title = luring_title or raw_title or f"Video: {project.id}"
        is_short = _is_short_project(project)
        actual_duration_sec = 0.0 if is_short else _resolve_actual_duration_seconds(project)
        title = _format_youtube_title(
            normalize_to_taiwan_mandarin(title),
            is_short=is_short,
            duration_seconds=actual_duration_sec if actual_duration_sec > 0 else None,
        )
        formatted_candidates = [
            _format_youtube_title(
                c,
                is_short=is_short,
                duration_seconds=actual_duration_sec if actual_duration_sec > 0 else None,
            )
            for c in title_candidates
        ]
        duration_label_sync = (
            None
            if is_short
            else compute_duration_label_sync(actual_duration_sec, title=title)
        )
        return {
            "project_id": project.id,
            "title": title,
            "title_candidates": formatted_candidates,
            "title_pending": False,
            "duration_label_sync": duration_label_sync,
            "mobile_title_check": audit_mobile_title(title, is_short=is_short),
        }


def sanitize_youtube_description(description: str, channel_handle: str = "@tsaotsao64") -> str:
    """Remove leaked prompt metadata, raw Markdown heading markers, and legacy handles."""
    handle = str(channel_handle or "@tsaotsao64").strip()
    if handle and not handle.startswith("@"):
        handle = f"@{handle}"
    text = str(description or "")
    if not text:
        return ""
    cleaned_lines: list[str] = []
    for line in text.splitlines():
        if re.match(r"^\s*\*?(?:Topic|Words)\*?\s*[:：].*$", line, flags=re.IGNORECASE):
            continue
        # Strip raw Markdown heading prefixes ("# Title", "## Section") without touching "#Hashtag".
        line = re.sub(r"^#{1,6}\s+", "", line)
        cleaned_lines.append(line)
    out = "\n".join(cleaned_lines)
    out = re.sub(r"https?://(?:www\.)?youtube\.com/@tsao36\b", f"https://www.youtube.com/{handle}", out, flags=re.IGNORECASE)
    out = re.sub(r"@tsao36\b", handle, out, flags=re.IGNORECASE)
    out = re.sub(r"\n{3,}", "\n\n", out).strip()
    return out


_DEFAULT_PLAYLIST_MAP = {
    "tech_ai": "科技與 AI 深度解析",
    "politics_geopolitics": "台灣政治與國際局勢",
    "history_culture": "歷史奇聞與冷知識",
}


def _get_playlist_map() -> dict[str, str]:
    """Return configured playlist title mapping from settings.yaml with defaults."""
    yt_cfg = (load_settings() or {}).get("youtube") or {}
    raw_map = yt_cfg.get("playlists") if isinstance(yt_cfg.get("playlists"), dict) else {}
    return {
        key: str(raw_map.get(key) or default_title).strip() or default_title
        for key, default_title in _DEFAULT_PLAYLIST_MAP.items()
    }


def get_configured_playlists() -> list[str]:
    """Return the deduplicated ordered list of configured YouTube playlist titles."""
    seen: set[str] = set()
    out: list[str] = []
    for title in _get_playlist_map().values():
        key = title.casefold()
        if title and key not in seen:
            seen.add(key)
            out.append(title)
    return out


def classify_youtube_playlist(title: str, topic: str = "", tags: Optional[list[str]] = None) -> str:
    """Classify a video into one of the channel's 3 topical YouTube playlists."""
    from core.end_message import _detect_niche_cluster

    mapping = _get_playlist_map()
    cluster = _detect_niche_cluster(f"{title or ''} {topic or ''}", tags=tags)
    return mapping.get(cluster, mapping["history_culture"])


def add_video_to_playlist_by_title(
    service: Resource,
    video_id: str,
    playlist_title: str,
    *,
    create_if_missing: bool = True,
    privacy_status: str = "public",
) -> dict[str, Any]:
    """Add an uploaded video to a YouTube playlist matched by title (creating it if missing)."""
    target = str(playlist_title or "").strip()
    if not video_id or not target:
        return {
            "status": "skipped",
            "playlist_id": None,
            "playlist_title": target or None,
            "playlist_url": None,
            "created_playlist": False,
            "error": None,
        }

    try:
        playlist_id: Optional[str] = None
        resolved_title = target
        created = False

        page_token: Optional[str] = None
        for _ in range(5):
            list_kwargs: dict[str, Any] = {
                "part": "snippet,status",
                "mine": True,
                "maxResults": 50,
            }
            if page_token:
                list_kwargs["pageToken"] = page_token
            resp = service.playlists().list(**list_kwargs).execute()
            for item in resp.get("items") or []:
                snip = item.get("snippet") or {}
                item_title = str(snip.get("title") or "").strip()
                if item_title.casefold() == target.casefold():
                    playlist_id = str(item.get("id") or "") or None
                    resolved_title = item_title
                    break
            if playlist_id:
                break
            page_token = resp.get("nextPageToken")
            if not page_token:
                break

        if not playlist_id and create_if_missing:
            created_resp = service.playlists().insert(
                part="snippet,status",
                body={
                    "snippet": {"title": target},
                    "status": {"privacyStatus": privacy_status},
                },
            ).execute()
            playlist_id = str(created_resp.get("id") or "") or None
            resolved_title = str((created_resp.get("snippet") or {}).get("title") or target).strip()
            created = bool(playlist_id)

        if not playlist_id:
            return {
                "status": "failed",
                "playlist_id": None,
                "playlist_title": target,
                "playlist_url": None,
                "created_playlist": False,
                "error": f"Playlist '{target}' was not found and could not be created.",
            }

        service.playlistItems().insert(
            part="snippet",
            body={
                "snippet": {
                    "playlistId": playlist_id,
                    "resourceId": {
                        "kind": "youtube#video",
                        "videoId": video_id,
                    },
                }
            },
        ).execute()

        playlist_url = f"https://www.youtube.com/playlist?list={playlist_id}"
        log.info("Added YouTube video %s to playlist '%s' (%s)", video_id, resolved_title, playlist_id)
        return {
            "status": "added",
            "playlist_id": playlist_id,
            "playlist_title": resolved_title,
            "playlist_url": playlist_url,
            "created_playlist": created,
            "error": None,
        }
    except HttpError as he:
        err_text = str(he)
        err_low = err_text.lower()
        status_code = getattr(getattr(he, "resp", None), "status", None)
        if status_code == 403 and any(
            tok in err_low for tok in ("insufficient", "insufficientpermissions", "scope", "forbidden")
        ):
            msg = "YouTube OAuth token lacks playlist write permission; re-authorize once to enable auto-playlist."
            log.warning("Auto-playlist skipped for %s (%s): %s", video_id, target, msg)
            return {
                "status": "needs_reauth",
                "playlist_id": None,
                "playlist_title": target,
                "playlist_url": None,
                "created_playlist": False,
                "error": msg,
            }
        log.warning("Auto-playlist HttpError for %s (%s): %s", video_id, target, err_text)
        return {
            "status": "failed",
            "playlist_id": None,
            "playlist_title": target,
            "playlist_url": None,
            "created_playlist": False,
            "error": err_text,
        }
    except Exception as exc:
        log.warning("Auto-playlist failed for %s (%s): %s", video_id, target, exc)
        return {
            "status": "failed",
            "playlist_id": None,
            "playlist_title": target,
            "playlist_url": None,
            "created_playlist": False,
            "error": str(exc),
        }


def ensure_youtube_seo_tags(project: Project, force_refresh: bool = False) -> dict[str, Any]:
    """Generate (or return cached) 5-tier high-discovery YouTube SEO tags, hashtags, and SEO hook."""
    lock = _get_project_enrich_lock(_seo_tags_locks, project.id)
    with lock:
        settings = load_settings().get("youtube", {})
        channel_handle = settings.get("channel_handle", "@tsaotsao64")
        raw_title = _raw_project_title(project)
        cached_title_pair = _get_cached_luring_title(project, raw_title)
        effective_title = cached_title_pair[0] if cached_title_pair else raw_title
        script_text = _read_project_script_text(project)
        topic = project.data.topic or raw_title

        bundle = generate_youtube_seo_bundle(
            project,
            topic=topic,
            title=effective_title,
            script_text=script_text,
            channel_handle=channel_handle,
            force_refresh=force_refresh,
        )
        return {
            "project_id": project.id,
            "tags": bundle["tags"],
            "hashtags": bundle["hashtags"],
            "seo_hook": bundle["seo_hook"],
            "autocomplete_hits": bundle["autocomplete_hits"],
            "tiers": bundle["tiers"],
            "tags_char_count": bundle["char_count"],
            "tags_pending": False,
        }


def ensure_project_youtube_thumbnail(project: Project, force_refresh: bool = False) -> dict[str, Any]:
    """Render the styled 1280x720 YouTube thumbnail if missing/stale, deduplicated per project."""
    lock = _get_project_enrich_lock(_thumb_render_locks, project.id)
    with lock:
        final_abs = _resolve_final_video_path(project)
        styled_thumb = project.path("output", "thumbnail.png")
        if force_refresh or _thumbnail_needs_render(project, final_abs=final_abs):
            try:
                from generators.thumbnail_generator import render_default_style_pair
                render_default_style_pair(project)
            except Exception as th_err:
                log.warning("Background thumbnail render for %s failed: %s", project.id, th_err)

        thumbnail_path = None
        thumbnail_rel = "output/thumbnail.png"
        if styled_thumb.exists():
            thumbnail_path = str(styled_thumb)
            thumbnail_rel = project.rel(styled_thumb)
        else:
            scenes = project.active_scenes()
            if scenes:
                from generators.thumbnail_generator import get_scene_visual_path
                vis = get_scene_visual_path(project, scenes[0])
                if vis and vis.exists():
                    thumbnail_path = str(vis)
                    thumbnail_rel = project.rel(vis)

        return {
            "project_id": project.id,
            "thumbnail_path": thumbnail_path,
            "thumbnail_rel": thumbnail_rel,
            "thumbnail_config": project.data.settings.get("thumbnail_config") or {},
            "thumbnail_pending": False,
        }


def generate_youtube_metadata(project: Project, defer_slow: bool = False) -> dict[str, Any]:
    """Generate professional, ready-to-upload YouTube metadata from project scenes and script.

    When defer_slow=True, skips blocking LLM luring-title generation and blocking thumbnail
    rendering if they are not already cached/up-to-date, returning immediately (<100ms) with
    title_pending / thumbnail_pending flags so the UI can open instantly and enrich asynchronously.
    """
    settings = load_settings().get("youtube", {})
    pdata = project.data

    # 3. Read Script Content if available (load early so luring title generator can mine the best hook/stats)
    script_text = _read_project_script_text(project)

    # 1. Craft Luring High-CTR Title (max 100 chars for YouTube)
    raw_title = _raw_project_title(project)
    title_pending = False
    if defer_slow:
        cached_pair = _get_cached_luring_title(project, raw_title)
        if cached_pair is not None:
            luring_title, title_candidates = cached_pair
        else:
            luring_title = normalize_to_taiwan_mandarin(raw_title)
            title_candidates = [luring_title] if luring_title else []
            title_pending = bool(raw_title)
    else:
        luring_title, title_candidates = generate_luring_youtube_title(project, raw_title, script_text=script_text)

    is_short = _is_short_project(project)
    funnel = get_short_funnel_info(project) if is_short else {
        "short_purpose": "",
        "linked_long_project_id": "",
        "linked_long_video_id": "",
        "linked_long_video_title": "",
        "linked_long_video_url": "",
    }
    # 2. Build Chapter Markers aligned with Video Black Frames (Universal Framework)
    # YouTube requires chapters to start at 00:00 and have at least 3 chapters.
    # Group smaller scene segments into bigger coherent narrative chunks synchronized to black frames and drum hits.
    scenes = project.active_scenes()
    from core.chapter_framework import build_chapter_timeline
    try:
        _, slots, chapter_chunks = build_chapter_timeline(project, scenes=scenes)
        chapters = [c.youtube_line for c in chapter_chunks]
        current_time_sec = (slots[-1].start + slots[-1].length) if slots else sum(
            float(getattr(sc, "audio_duration", None) or getattr(sc, "estimated_duration", None) or 8.0) for sc in scenes
        )
    except Exception as ex:
        log.warning("Could not calculate chapter timeline for project %s (%s); falling back", project.id, ex)
        min_chunk = float(settings.get("min_chapter_duration_seconds", 15.0))
        max_chunk = float(settings.get("max_chapter_duration_seconds", 180.0))
        chapters = build_youtube_chapters(scenes, min_chunk_seconds=min_chunk, max_chunk_seconds=max_chunk)
        current_time_sec = sum(float(getattr(sc, "audio_duration", None) or getattr(sc, "estimated_duration", None) or 8.0) for sc in scenes)

    actual_duration_sec = 0.0 if is_short else _resolve_actual_duration_seconds(project, fallback_seconds=current_time_sec)
    if actual_duration_sec > 0.0:
        current_time_sec = actual_duration_sec

    if len(luring_title) > 95:
        title = luring_title[:92] + "..."
    else:
        title = luring_title or raw_title or f"Video: {project.id}"
    title = normalize_to_taiwan_mandarin(title)
    title = _format_youtube_title(
        title,
        is_short=is_short,
        duration_seconds=actual_duration_sec if actual_duration_sec > 0 else None,
    )
    title_candidates = [
        _format_youtube_title(
            c,
            is_short=is_short,
            duration_seconds=actual_duration_sec if actual_duration_sec > 0 else None,
        )
        for c in title_candidates
    ]
    _, target_minutes_for_desc, duration_drifted = resolve_duration_minutes_prefix(
        actual_duration_sec if (not is_short and actual_duration_sec > 0) else None
    )

    # 4. Generate High-Discovery YouTube SEO Tags (5-tier Taiwan search + autocomplete + 500-char budget)
    channel_handle = settings.get("channel_handle", "@tsaotsao64")
    channel_url = settings.get("channel_url", "https://www.youtube.com/@tsaotsao64")
    topic_str = pdata.topic or raw_title
    clean_topic = normalize_to_taiwan_mandarin(str(topic_str or "").strip())
    clean_luring = normalize_to_taiwan_mandarin(str(luring_title or raw_title or "").strip())
    seo_source_key = f"{clean_topic}||{clean_luring}"

    tags_pending = False
    seo_hook = ""
    seo_hashtags: list[str] = []
    seo_tiers: dict[str, list[str]] = {}
    autocomplete_hits: list[str] = []

    if defer_slow:
        cached_seo = get_cached_youtube_seo(project, seo_source_key)
        if cached_seo is not None:
            cleaned_tags = list(cached_seo["tags"])
            seo_hashtags = list(cached_seo["hashtags"])
            seo_hook = str(cached_seo["seo_hook"] or "")
            seo_tiers = dict(cached_seo.get("tiers") or {})
            autocomplete_hits = list(cached_seo.get("autocomplete_hits") or [])
        else:
            cleaned_tags = build_fast_fallback_tags(
                clean_topic,
                clean_luring,
                script_text=script_text,
                channel_handle=channel_handle,
            )
            seo_hashtags = select_youtube_hashtags(cleaned_tags, max_hashtags=YOUTUBE_MAX_HASHTAGS, topic_context=f"{clean_topic} {clean_luring}")
            tags_pending = bool(clean_topic or clean_luring)
    else:
        bundle = generate_youtube_seo_bundle(
            project,
            topic=clean_topic,
            title=clean_luring,
            script_text=script_text,
            channel_handle=channel_handle,
        )
        cleaned_tags = list(bundle["tags"])
        seo_hashtags = list(bundle["hashtags"])
        seo_hook = str(bundle["seo_hook"] or "")
        seo_tiers = dict(bundle.get("tiers") or {})
        autocomplete_hits = list(bundle.get("autocomplete_hits") or [])

    # 5. Build Evergreen Description in Traditional Chinese (Check 6: First-person 1-paragraph opening with real search query; links after)
    desc_lines = []
    if seo_hook:
        hook_text = normalize_to_taiwan_mandarin(seo_hook)
        if not is_short and duration_drifted:
            hook_text = sync_duration_mentions_in_description(hook_text, target_minutes_for_desc)
        desc_lines.append(hook_text)
    else:
        raw_topic_tc = MINUTES_PREFIX_RE.sub("", normalize_to_taiwan_mandarin(pdata.topic or "")).strip()
        clean_title_tc = re.sub(r"\s*#shorts\b", "", MINUTES_PREFIX_RE.sub("", normalize_to_taiwan_mandarin(title or "")), flags=re.IGNORECASE).strip()
        if raw_topic_tc and re.search(r"[\u4e00-\u9fff]", raw_topic_tc):
            display_topic = raw_topic_tc
        elif clean_title_tc and re.search(r"[\u4e00-\u9fff]", clean_title_tc):
            display_topic = clean_title_tc
        else:
            display_topic = raw_topic_tc or clean_title_tc
        if is_short:
            desc_lines.append(f"這支短影音帶你快速看懂「{display_topic}」最關鍵的真相與重點。")
        else:
            desc_lines.append(
                f"這支影片我用 {target_minutes_for_desc} 分鐘帶你看懂「{display_topic}」背後最關鍵的脈絡、核心數據與實際影響。"
            )

    desc_lines.append("")
    if is_short and funnel["short_purpose"] == "lure_for_long" and funnel["linked_long_video_url"]:
        desc_lines.append(
            f"🎬 完整解析長片：{funnel['linked_long_video_title'] or '點擊觀看完整影片'}"
        )
        desc_lines.append(funnel["linked_long_video_url"])
        desc_lines.append("")

    if not is_short and len(chapters) >= 3 and settings.get("auto_generate_chapters", True):
        desc_lines.append("⏱️ 時間軸與章節導覽（Chapters）：")
        desc_lines.extend(chapters)
        desc_lines.append("")

    # 5b. Online Asset Sources & Attributions (YouTube, Wikimedia, Music, Citations)
    if settings.get("include_asset_sources", True):
        attributions = collect_project_asset_attributions(project)
        if attributions:
            desc_lines.extend(attributions)
            desc_lines.append("")

    allow_comments = bool(settings.get("allow_comments", True))
    include_comment_cta = bool(settings.get("include_comment_cta", True))
    if allow_comments and include_comment_cta:
        raw_cta = settings.get("comment_cta_text")
        comment_cta = (
            str(raw_cta).strip()
            if raw_cta is not None and str(raw_cta).strip()
            else "💬 你對這支影片有什麼想法？歡迎在下方留言區分享你的看法！"
        )
        desc_lines.append(comment_cta)
        desc_lines.append("")

    from core.end_message import get_end_message_config, resolve_end_message_assets
    em_cfg = get_end_message_config(project)
    em_assets = resolve_end_message_assets(project, em_cfg)
    rec_info = em_assets.get("recommended_video") or {}
    ch_info = em_assets.get("channel") or {}
    subscribe_url = ch_info.get("subscribe_url") or (
        f"{channel_url}&sub_confirmation=1" if "?" in channel_url else f"{channel_url}?sub_confirmation=1"
    )
    rec_url = str(rec_info.get("youtube_url") or "").strip()
    rec_title = str(rec_info.get("title") or "").strip()
    if rec_url and rec_url != channel_url and rec_url not in "\n".join(desc_lines):
        desc_lines.append(f"👉 推薦延伸觀看：{rec_title or '精選影片'}")
        desc_lines.append(rec_url)
        desc_lines.append("")

    desc_lines.append(f"🔔 歡迎訂閱頻道掌握最新深度影片：{subscribe_url}")
    desc_lines.append(f"頻道專屬製作：{ch_info.get('handle') or channel_handle}")
    desc_lines.append("")

    # Add 3-5 focused hashtags (YouTube displays top 3 above title and ignores all if >15)
    hashtags_list = list(seo_hashtags or select_youtube_hashtags(cleaned_tags, max_hashtags=YOUTUBE_MAX_HASHTAGS, topic_context=f"{clean_topic} {clean_luring}"))
    if is_short and not any(h.lower() == "#shorts" for h in hashtags_list):
        hashtags_list = ["#Shorts", *hashtags_list]
    hashtags = " ".join(hashtags_list[:YOUTUBE_MAX_HASHTAGS])
    if hashtags:
        desc_lines.append(hashtags)

    full_description = sanitize_youtube_description(
        normalize_to_taiwan_mandarin("\n".join(desc_lines)),
        channel_handle=channel_handle,
    )
    if len(full_description) > 4950:
        full_description = full_description[:4940] + "\n..."

    # 6. Locate Final MP4 Video
    final_abs = _resolve_final_video_path(project)
    has_video = final_abs is not None and final_abs.exists()
    file_size_mb = 0.0
    if has_video:
        file_size_mb = round(final_abs.stat().st_size / (1024 * 1024), 2)

    # 7. Locate or Auto-Generate Styled YouTube Thumbnail (縮圖 — skipped for Shorts)
    thumbnail_path = None
    thumbnail_rel = "output/thumbnail.png"
    styled_thumb = project.path("output", "thumbnail.png")
    needs_render = False if is_short else _thumbnail_needs_render(project, final_abs=final_abs)
    thumbnail_pending = False

    if needs_render:
        if defer_slow:
            thumbnail_pending = True
        else:
            try:
                from generators.thumbnail_generator import render_default_style_pair
                render_default_style_pair(project)
            except Exception as th_err:
                log.warning("Auto thumbnail render during youtube_metadata failed: %s", th_err)

    if styled_thumb.exists():
        thumbnail_path = str(styled_thumb)
        thumbnail_rel = project.rel(styled_thumb)
    elif not is_short and scenes:
        from generators.thumbnail_generator import get_scene_visual_path
        sc1 = scenes[0]
        vis = get_scene_visual_path(project, sc1)
        if vis and vis.exists():
            thumbnail_path = str(vis)
            thumbnail_rel = project.rel(vis)

    suggested_long: Optional[dict[str, Any]] = None
    if is_short and not funnel["linked_long_project_id"]:
        try:
            suggested_long = suggest_linked_long_video_for_short(project, title_override=title)
        except Exception as exc:
            log.debug("Auto long-video match note for %s: %s", project.id, exc)

    from core.growth_checklist import (
        audit_first_30s_retention,
        audit_mobile_thumbnail_readability,
        audit_mobile_title,
        get_growth_brief,
        get_post_upload_tracker,
    )
    mobile_title_check = audit_mobile_title(title, is_short=is_short)
    mobile_thumbnail_check = (
        {"status": "info", "score": 10.0, "message": "Shorts 使用影片畫面作為封面。"}
        if is_short
        else audit_mobile_thumbnail_readability(thumbnail_path)
    )
    first_30s_audit = audit_first_30s_retention(project, scenes=scenes)
    growth_brief = get_growth_brief(project)
    post_upload_tracker = get_post_upload_tracker(project)

    ab_thumbs: list[dict[str, str]] = []
    for variant in ("A", "B", "C"):
        vp = project.path("output", f"thumbnail_{variant}.png")
        if vp.is_file():
            ab_thumbs.append({"variant": variant, "rel": project.rel(vp)})

    duration_label_sync = (
        None
        if is_short
        else compute_duration_label_sync(
            actual_duration_sec,
            title=title,
            description=full_description,
        )
    )

    return {
        "project_id": project.id,
        "title": title,
        "title_candidates": title_candidates,
        "title_pending": title_pending,
        "duration_label_sync": duration_label_sync,
        "description": full_description,
        "tags": cleaned_tags,
        "tags_pending": tags_pending,
        "tags_char_count": youtube_tags_total_length(cleaned_tags),
        "hashtags": hashtags_list[:YOUTUBE_MAX_HASHTAGS],
        "seo_hook": seo_hook,
        "seo_tiers": seo_tiers,
        "autocomplete_hits": autocomplete_hits,
        "privacy_status": (
            "unlisted"
            if (is_short and funnel["short_purpose"] == "lure_for_long")
            else settings.get("default_privacy", "unlisted")
        ),
        "mobile_title_check": mobile_title_check,
        "mobile_thumbnail_check": mobile_thumbnail_check,
        "first_30s_retention_audit": first_30s_audit,
        "growth_brief": growth_brief,
        "post_upload_tracker": post_upload_tracker,
        "uploaded_video_id": str((project.data.outputs or {}).get("youtube_video_id") or ""),
        "uploaded_video_url": str((project.data.outputs or {}).get("youtube_url") or ""),
        "ab_thumbnails": ab_thumbs,
        "category_id": settings.get("default_category_id", "28"),
        "allow_comments": allow_comments,
        "self_declared_made_for_kids": not allow_comments,
        "is_short": is_short,
        "short_purpose": funnel["short_purpose"],
        "linked_long_project_id": funnel["linked_long_project_id"],
        "linked_long_video_id": funnel["linked_long_video_id"],
        "linked_long_video_title": funnel["linked_long_video_title"],
        "linked_long_video_url": funnel["linked_long_video_url"],
        "suggested_long_project_id": (suggested_long or {}).get("project_id", ""),
        "suggested_long_video_id": (suggested_long or {}).get("youtube_video_id", ""),
        "suggested_long_video_title": (suggested_long or {}).get("title", ""),
        "suggested_long_video_url": (suggested_long or {}).get("youtube_url", ""),
        "suggested_long_match_score": (suggested_long or {}).get("score", 0.0),
        "suggested_long_match_terms": (suggested_long or {}).get("matched_terms", []),
        "video_path": str(final_abs) if has_video else None,
        "video_exists": has_video,
        "file_size_mb": file_size_mb,
        "total_duration_seconds": round(current_time_sec, 1),
        "thumbnail_path": thumbnail_path,
        "thumbnail_rel": thumbnail_rel,
        "thumbnail_config": project.data.settings.get("thumbnail_config") or {},
        "thumbnail_pending": thumbnail_pending,
        "upload_thumbnail_default": not is_short,
        "target_channel": channel_handle,
        "target_channel_url": channel_url,
        "suggested_playlist": classify_youtube_playlist(title, topic=clean_topic, tags=cleaned_tags),
        "auto_add_to_playlist": (not is_short) and bool(settings.get("auto_add_to_playlist", True)),
        "playlist_options": get_configured_playlists(),
        "has_playlist_scope": has_playlist_write_scope(),
        "chapters_count": 0 if is_short else len(chapters),
        "end_message_enabled": False if is_short else bool(em_cfg.get("enabled")),
        "end_message_applied": bool((project.data.outputs.get("end_message_applied") or {}).get("enabled")),
        "end_message_recommended_title": rec_title,
        "end_message_recommended_project_id": rec_info.get("project_id", ""),
        "end_message_recommended_url": rec_url,
        "end_message_channel_handle": ch_info.get("handle") or channel_handle,
        "end_message_subscribe_url": subscribe_url,
    }


_ARCHIVE_VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v"}
_INTERMEDIATE_VIDEO_SUBDIRS = (
    "source",
    "output",
    "temp",
    "reference_cut",
    "animation",
    "media",
    "work",
    "lipsync_raw",
    "render_assets",
)


def _fast_file_signature(path: Path, size_bytes: int) -> Optional[tuple[int, str]]:
    """Compute a fast content fingerprint from file size + first 64 KB + last 64 KB."""
    if size_bytes <= 0:
        return None
    chunk_size = 65536
    try:
        h = hashlib.sha256()
        h.update(str(size_bytes).encode("ascii"))
        with open(path, "rb") as fh:
            h.update(fh.read(chunk_size))
            if size_bytes > chunk_size:
                fh.seek(size_bytes - chunk_size)
                h.update(fh.read(chunk_size))
        return (size_bytes, h.hexdigest())
    except OSError:
        return None


def _files_have_same_content(a: Path, b: Path) -> bool:
    """Return True if two existing files share identical size and fast content signature."""
    try:
        if not a.is_file() or not b.is_file():
            return False
        st_a = a.stat()
        st_b = b.stat()
        if st_a.st_size <= 0 or st_a.st_size != st_b.st_size:
            return False
        sig_a = _fast_file_signature(a, st_a.st_size)
        if sig_a is None:
            return False
        sig_b = _fast_file_signature(b, st_b.st_size)
        return sig_b is not None and sig_a == sig_b
    except OSError:
        return False


def _unlink_with_retry(target: Path, attempts: int = 4, delay_s: float = 0.25) -> None:
    """Attempt to remove a file on Windows with brief retries for transient handle release."""
    last_err: Optional[Exception] = None
    for idx in range(attempts):
        try:
            gc.collect()
            if target.exists():
                try:
                    os.chmod(target, stat.S_IWRITE)
                except Exception:
                    pass
                target.unlink()
            if not target.exists():
                return
        except Exception as exc:
            last_err = exc
            if idx < attempts - 1:
                time.sleep(delay_s)
    if last_err:
        raise last_err


def _archive_uploaded_video_to_external(
    project: Project,
    video_abs: Path,
    *,
    ext_dir: Optional[Path] = None,
    remotion_out_dir: Optional[Path] = None,
) -> dict[str, Any]:
    """Move an uploaded final video to D: and clean up all other local/superseded video copies."""
    settings_obj = getattr(project, "settings", {}) or {}
    target_ext_dir = ext_dir or Path(
        settings_obj.get("youtube", {}).get("external_drive_dir") or r"D:\youtube channel video"
    )
    target_ext_dir.mkdir(parents=True, exist_ok=True)
    ext_root_resolved = target_ext_dir.resolve()
    src_resolved = video_abs.resolve()
    src_size = video_abs.stat().st_size

    prev_ext_raw = project.data.outputs.get("external_archive_path")
    prev_ext_path: Optional[Path] = None
    if prev_ext_raw:
        try:
            prev_ext_path = Path(str(prev_ext_raw)).resolve()
        except Exception:
            prev_ext_path = None

    dest_video = target_ext_dir / video_abs.name
    reused_existing = False

    if dest_video.exists() and dest_video.resolve() != src_resolved:
        if _files_have_same_content(video_abs, dest_video):
            reused_existing = True
        elif (
            dest_video.stem.lower() == str(project.id).lower()
            or (prev_ext_path is not None and dest_video.resolve() == prev_ext_path)
        ):
            tmp_dest = target_ext_dir / f".{dest_video.stem}.tmp{dest_video.suffix}"
            try:
                shutil.copy2(str(video_abs), str(tmp_dest))
                if not tmp_dest.is_file() or tmp_dest.stat().st_size != src_size:
                    raise RuntimeError("Copied temp archive file size verification failed")
                os.replace(str(tmp_dest), str(dest_video))
            except Exception:
                try:
                    if tmp_dest.exists():
                        tmp_dest.unlink()
                except OSError:
                    pass
                raise
        else:
            dest_video = target_ext_dir / f"{video_abs.stem}_{int(time.time())}{video_abs.suffix}"
            shutil.copy2(str(video_abs), str(dest_video))
            if not dest_video.is_file() or dest_video.stat().st_size != src_size:
                raise RuntimeError("Copied archive file size verification failed")
    elif dest_video.resolve() != src_resolved:
        shutil.copy2(str(video_abs), str(dest_video))
        if not dest_video.is_file() or dest_video.stat().st_size != src_size:
            raise RuntimeError("Copied archive file size verification failed")

    if not dest_video.is_file() or dest_video.stat().st_size <= 0:
        raise RuntimeError(f"Archive verification failed for {dest_video}")

    dest_resolved = dest_video.resolve()
    dest_video_str = str(dest_resolved)

    project.data.outputs["external_archive_path"] = dest_video_str
    project.data.outputs["archived_to_external"] = True
    project.data.outputs["final"] = dest_video_str
    project.data.outputs["final_source_location"] = dest_video_str

    removed_files: list[str] = []
    freed_bytes = 0

    if src_resolved != dest_resolved:
        try:
            _unlink_with_retry(video_abs)
            removed_files.append(str(src_resolved))
            freed_bytes += src_size
            log.info(
                "%s uploaded final video %s -> %s",
                "Deduplicated" if reused_existing else "Moved",
                video_abs,
                dest_video,
            )
        except Exception as del_err:
            log.info(
                "Final video backed up to %s; local file retained (currently in use by player/browser): %s",
                dest_video,
                del_err,
            )

    # Collect companion local non-final videos to delete
    cleanup_candidates: list[Path] = []
    proj_dir_resolved = project.dir.resolve()
    final_dir = project.dir / "final"
    pid = str(project.id)

    cleanup_candidates.append(final_dir / f"{pid}{END_MESSAGE_BASE_BACKUP_SUFFIX}")
    cleanup_candidates.append(video_abs.with_name(f"{video_abs.stem}{END_MESSAGE_BASE_BACKUP_SUFFIX}"))

    em_applied = project.data.outputs.get("end_message_applied")
    em_backup_path: Optional[Path] = None
    if isinstance(em_applied, dict) and em_applied.get("base_backup_path"):
        try:
            bp = Path(str(em_applied["base_backup_path"])).resolve()
            bp.relative_to(proj_dir_resolved)
            em_backup_path = bp
            cleanup_candidates.append(bp)
        except Exception:
            pass

    if final_dir.is_dir():
        for pattern in (f".em_join_{pid}_*.mp4", f".restore_{pid}_*.mp4"):
            try:
                cleanup_candidates.extend(final_dir.glob(pattern))
            except OSError:
                pass

    cleanup_candidates.append(project.dir / "summary.mp4")
    cleanup_candidates.append(project.dir / "source.mp4")

    rem_out = remotion_out_dir or (ROOT / "remotion-video" / "out")
    cleanup_candidates.append(rem_out / f"{pid}.mp4")
    cleanup_candidates.append(rem_out / "renders" / f"{pid}.mp4")

    for sub in _INTERMEDIATE_VIDEO_SUBDIRS:
        sdir = project.dir / sub
        if sdir.is_dir():
            try:
                for cand in sdir.rglob("*"):
                    if cand.is_file() and cand.suffix.lower() in _ARCHIVE_VIDEO_EXTENSIONS:
                        cleanup_candidates.append(cand)
            except OSError:
                pass

    if prev_ext_path is not None and prev_ext_path != dest_resolved:
        try:
            prev_ext_path.relative_to(ext_root_resolved)
            if prev_ext_path.is_file():
                cleanup_candidates.append(prev_ext_path)
        except Exception:
            pass

    seen_cands: set[str] = set()
    cleared_em_backup = False
    for cand in cleanup_candidates:
        try:
            if not cand.is_file():
                continue
            cand_resolved = cand.resolve()
            cand_key = str(cand_resolved).lower()
            if cand_resolved == dest_resolved or cand_key in seen_cands:
                continue
            seen_cands.add(cand_key)
            cand_size = cand_resolved.stat().st_size
            _unlink_with_retry(cand_resolved, attempts=2, delay_s=0.1)
            removed_files.append(str(cand_resolved))
            freed_bytes += cand_size
            if em_backup_path is not None and cand_resolved == em_backup_path:
                cleared_em_backup = True
        except Exception as exc:
            log.debug("Could not remove post-upload artifact %s: %s", cand, exc)

    if cleared_em_backup and isinstance(em_applied, dict):
        em_applied.pop("base_backup_path", None)

    project.save()
    return {
        "dest_video": dest_video_str,
        "reused_existing": reused_existing,
        "removed_files": removed_files,
        "freed_bytes": freed_bytes,
    }


def _upload_video_worker(
    project_id: str,
    title: str,
    description: str,
    tags: list[str],
    privacy_status: str,
    category_id: str,
    upload_thumbnail: bool,
    thumbnail_path: Optional[str],
    allow_comments: bool,
    cancel_event: threading.Event,
    apply_end_message: Optional[bool] = None,
    publish_at: Optional[str] = None,
    auto_add_to_playlist: Optional[bool] = None,
    playlist_name: Optional[str] = None,
) -> None:
    """Background worker that performs the resumable video upload to YouTube."""
    global active_uploads

    if cancel_event.is_set():
        _mark_upload_cancelled(project_id)
        return

    try:
        project = Project(project_id)
    except Exception as pe:
        with _upload_lock:
            active_uploads[project_id] = {
                "status": "failed",
                "progress_percent": 0,
                "error": f"Failed to load project '{project_id}': {pe}",
                "completed_at": datetime.now().isoformat(),
            }
        return

    is_short = _is_short_project(project)
    funnel = get_short_funnel_info(project) if is_short else {
        "short_purpose": "",
        "linked_long_project_id": "",
        "linked_long_video_id": "",
        "linked_long_video_title": "",
        "linked_long_video_url": "",
    }

    # Ensure title, description (with chapters), and tags are converted to Taiwan Traditional Chinese
    # and strictly packed within YouTube's 500-char tag budget & <=5 hashtag policy.
    yt_settings = load_settings().get("youtube", {})
    upload_channel_handle = yt_settings.get("channel_handle", "@tsaotsao64")
    actual_duration_sec = 0.0 if is_short else _resolve_actual_duration_seconds(project)
    title = _format_youtube_title(
        title,
        is_short=is_short,
        duration_seconds=actual_duration_sec if actual_duration_sec > 0 else None,
        preserve_explicit_minutes=True,
    )
    description = normalize_to_taiwan_mandarin(description)
    if not is_short and actual_duration_sec > 0:
        _, target_minutes, duration_drifted = resolve_duration_minutes_prefix(actual_duration_sec)
        if duration_drifted:
            description = sync_duration_mentions_in_description(description, target_minutes)
    description = sanitize_youtube_description(description, channel_handle=upload_channel_handle)
    tags = pack_youtube_tags(
        tags or [],
        max_chars=YOUTUBE_SAFE_TAGS_CHARS,
        topic_context=title,
    )
    description = _append_upload_hashtags(description, tags)

    if cancel_event.is_set():
        _mark_upload_cancelled(project_id)
        return

    service = get_youtube_service()
    if cancel_event.is_set():
        _mark_upload_cancelled(project_id)
        return
    if not service:
        with _upload_lock:
            active_uploads[project_id] = {
                "status": "failed",
                "progress_percent": 0,
                "error": "YouTube service not authorized. Please connect your YouTube account first.",
                "completed_at": datetime.now().isoformat(),
            }
        return

    # Ensure styled End Message scene (底圖 + populated Recommended Video & Subscribe) is appended before upload
    # Never append an End Message outro scene to vertical YouTube Shorts.
    try:
        from core.end_message import (
            append_end_message_to_final_video,
            get_end_message_config,
            normalize_end_message_config,
        )
        em_cfg_cur = get_end_message_config(project)
        should_apply_em = (
            False
            if is_short
            else (bool(apply_end_message) if apply_end_message is not None else bool(em_cfg_cur.get("enabled")))
        )
        if is_short and apply_end_message:
            log.info("Skipping End Message scene append for YouTube Short %s", project_id)
        if should_apply_em:
            if not em_cfg_cur.get("enabled"):
                lang = (project.data.settings.get("video") or {}).get("language")
                with project.lock:
                    project.data.settings["end_message"] = normalize_end_message_config(
                        {**(project.data.settings.get("end_message") or {}), "enabled": True},
                        language=lang,
                    )
                    project.save()
            with _upload_lock:
                active_uploads[project_id] = {
                    "status": "preparing_end_message",
                    "progress_percent": 0,
                    "bytes_uploaded": 0,
                    "total_bytes": None,
                    "allow_comments": bool(allow_comments),
                    "started_at": datetime.now().isoformat(),
                    "completed_at": None,
                    "error": None,
                }
            if cancel_event.is_set():
                _mark_upload_cancelled(project_id)
                return
            append_end_message_to_final_video(project)
    except Exception as em_err:
        log.warning("Could not append end message before YouTube upload for '%s': %s", project_id, em_err)

    final_rel = project.data.outputs.get("final") or f"final/{project_id}.mp4"
    video_abs = project.abs(final_rel)
    if (not video_abs or not video_abs.exists()) and project.data.outputs.get("external_archive_path"):
        ext_candidate = Path(project.data.outputs["external_archive_path"])
        if ext_candidate.exists():
            video_abs = ext_candidate

    if not video_abs or not video_abs.exists():
        with _upload_lock:
            active_uploads[project_id] = {
                "status": "failed",
                "progress_percent": 0,
                "error": f"Final video file not found at {video_abs}",
                "completed_at": datetime.now().isoformat(),
            }
        return

    file_size = video_abs.stat().st_size
    channel_info = get_channel_info() or {}
    if cancel_event.is_set():
        _mark_upload_cancelled(project_id)
        return

    with _upload_lock:
        active_uploads[project_id] = {
            "status": "uploading",
            "progress_percent": 0,
            "bytes_uploaded": 0,
            "total_bytes": file_size,
            "video_id": None,
            "video_url": None,
            "channel_title": channel_info.get("title", ""),
            "channel_handle": channel_info.get("handle", ""),
            "allow_comments": bool(allow_comments),
            "started_at": datetime.now().isoformat(),
            "completed_at": None,
            "error": None,
        }

    log.info(
        "Starting YouTube upload for project '%s' (size: %.2f MB) to channel '%s'...",
        project_id, file_size / (1024 * 1024), channel_info.get("handle", "Unknown")
    )

    try:
        status_body: dict[str, Any] = {
            "privacyStatus": "private" if publish_at else privacy_status,
            "selfDeclaredMadeForKids": not bool(allow_comments),
        }
        if publish_at:
            status_body["publishAt"] = publish_at

        request_body = {
            "snippet": {
                "title": title[:100],
                "description": description[:5000],
                "tags": tags[:30],
                "categoryId": str(category_id),
                "defaultLanguage": "zh-Hant",
                "defaultAudioLanguage": "zh-TW",
            },
            "status": status_body,
        }

        # 4 MB chunk size for resilient, fast streaming
        chunk_size = 4 * 1024 * 1024
        media = MediaFileUpload(
            str(video_abs),
            mimetype="video/mp4",
            chunksize=chunk_size,
            resumable=True
        )

        try:
            insert_request = service.videos().insert(
                part="snippet,status",
                body=request_body,
                media_body=media
            )

            response = None
            next_progress_log = 5
            while response is None:
                if cancel_event.is_set():
                    raise UploadCancelled()
                transport_attempt = 0
                while True:
                    try:
                        upload_status, response = insert_request.next_chunk(num_retries=4)
                        break
                    except (httplib2.HttpLib2Error, OSError, TimeoutError) as ex:
                        if transport_attempt >= 3:
                            raise
                        transport_attempt += 1
                        delay = min(2 ** transport_attempt, 8)
                        log.warning(
                            "YouTube upload transport stalled for project %s; retry %d/3 in %ds: %s",
                            project_id, transport_attempt, delay, ex,
                        )
                        if cancel_event.wait(delay):
                            raise UploadCancelled()
                if upload_status:
                    bytes_uploaded = upload_status.resumable_progress
                    progress = int((bytes_uploaded / file_size) * 100)
                    with _upload_lock:
                        if project_id in active_uploads:
                            active_uploads[project_id]["progress_percent"] = min(99, progress)
                            active_uploads[project_id]["bytes_uploaded"] = bytes_uploaded
                    if progress >= next_progress_log:
                        log.info(
                            "YouTube upload progress for project %s: %d%% (%.1f / %.1f MB)",
                            project_id,
                            min(99, progress),
                            bytes_uploaded / (1024 * 1024),
                            file_size / (1024 * 1024),
                        )
                        next_progress_log = progress + 5
        finally:
            # Explicitly close file descriptor so Windows releases file lock immediately
            if hasattr(media, "_fd") and media._fd and not media._fd.closed:
                try:
                    media._fd.close()
                except Exception:
                    pass

        # Video upload completed!
        video_id = response.get("id")
        video_url = f"https://www.youtube.com/watch?v={video_id}"
        log.info("YouTube upload completed! Video ID: %s | URL: %s", video_id, video_url)

        # Upload thumbnail if requested (skipped for YouTube Shorts)
        effective_upload_thumbnail = bool(upload_thumbnail) and not is_short
        if is_short and upload_thumbnail:
            log.info("Skipping custom thumbnail upload for YouTube Short %s", project_id)
        if effective_upload_thumbnail and thumbnail_path and Path(thumbnail_path).exists():
            thumb_media = None
            try:
                log.info("Setting custom thumbnail for video %s from %s...", video_id, thumbnail_path)
                thumb_media = MediaFileUpload(thumbnail_path, mimetype="image/png")
                service.thumbnails().set(videoId=video_id, media_body=thumb_media).execute()
                log.info("Thumbnail updated successfully.")
            except Exception as e:
                log.warning("Could not set thumbnail (channel may lack custom thumbnail verification): %s", e)
            finally:
                if thumb_media and hasattr(thumb_media, "_fd") and thumb_media._fd and not thumb_media._fd.closed:
                    try:
                        thumb_media._fd.close()
                    except Exception:
                        pass

        # Record in project outputs
        project.data.outputs["youtube_video_id"] = video_id
        project.data.outputs["youtube_url"] = video_url
        project.data.outputs["youtube_privacy"] = privacy_status
        project.data.outputs["youtube_allow_comments"] = bool(allow_comments)
        project.data.outputs["youtube_uploaded_at"] = datetime.now().isoformat()

        # Optionally add uploaded video to its matching YouTube playlist
        suggested_playlist = classify_youtube_playlist(
            title,
            topic=str(project.data.topic or ""),
            tags=tags,
        )
        explicit_pl = str(playlist_name or "").strip()
        if explicit_pl.lower() in ("none", "__none__"):
            should_add_playlist = False
        elif auto_add_to_playlist is not None:
            should_add_playlist = bool(auto_add_to_playlist)
        else:
            should_add_playlist = (not is_short) and bool(yt_settings.get("auto_add_to_playlist", True))

        target_playlist = (
            explicit_pl
            if (explicit_pl and explicit_pl.lower() not in ("auto", "__auto__", "none", "__none__"))
            else suggested_playlist
        )
        if should_add_playlist and target_playlist:
            playlist_result = add_video_to_playlist_by_title(
                service,
                video_id,
                target_playlist,
                create_if_missing=True,
                privacy_status="public",
            )
        else:
            playlist_result = {
                "status": "skipped",
                "playlist_id": None,
                "playlist_title": None,
                "playlist_url": None,
                "created_playlist": False,
                "error": None,
            }

        project.data.outputs["youtube_playlist_status"] = playlist_result["status"]
        if playlist_result.get("playlist_id"):
            project.data.outputs["youtube_playlist_id"] = playlist_result["playlist_id"]
            project.data.outputs["youtube_playlist_title"] = playlist_result["playlist_title"]
            project.data.outputs["youtube_playlist_url"] = playlist_result["playlist_url"]
        project.save()

        # Move final video to external drive (D:\youtube channel video) and clean up all other copies
        try:
            if video_abs and video_abs.exists():
                archive_res = _archive_uploaded_video_to_external(project, video_abs)
                if archive_res.get("removed_files"):
                    log.info(
                        "Post-upload cleanup for %s removed %d file(s) (%.2f MB freed)",
                        project_id,
                        len(archive_res["removed_files"]),
                        archive_res["freed_bytes"] / (1024 * 1024),
                    )
        except Exception as me:
            log.warning("Could not move final video to external drive: %s", me)

        with _upload_lock:
            active_uploads[project_id] = {
                "status": "completed",
                "progress_percent": 100,
                "bytes_uploaded": file_size,
                "total_bytes": file_size,
                "video_id": video_id,
                "video_url": video_url,
                "studio_edit_url": f"https://studio.youtube.com/video/{video_id}/edit",
                "studio_editor_url": f"https://studio.youtube.com/video/{video_id}/editor",
                "end_message_applied": bool((project.data.outputs.get("end_message_applied") or {}).get("enabled")),
                "recommended_video_title": (project.data.outputs.get("end_message_applied") or {}).get("recommended_video_title", ""),
                "is_short": is_short,
                "short_purpose": funnel["short_purpose"],
                "linked_long_project_id": funnel["linked_long_project_id"],
                "linked_long_video_id": funnel["linked_long_video_id"],
                "linked_long_video_title": funnel["linked_long_video_title"],
                "linked_long_video_url": funnel["linked_long_video_url"],
                "channel_title": channel_info.get("title", ""),
                "channel_handle": channel_info.get("handle", ""),
                "suggested_playlist": suggested_playlist,
                "playlist_status": playlist_result["status"],
                "playlist_id": playlist_result.get("playlist_id"),
                "playlist_title": playlist_result.get("playlist_title"),
                "playlist_url": playlist_result.get("playlist_url"),
                "playlist_error": playlist_result.get("error"),
                "allow_comments": bool(allow_comments),
                "completed_at": datetime.now().isoformat(),
                "error": None,
            }

    except UploadCancelled:
        _mark_upload_cancelled(project_id)
    except HttpError as he:
        error_msg = f"YouTube API Error ({he.resp.status}): {he.error_details if hasattr(he, 'error_details') else str(he)}"
        log.error("YouTube upload failed for project %s: %s", project_id, error_msg)
        with _upload_lock:
            active_uploads[project_id] = {
                "status": "failed",
                "progress_percent": 0,
                "error": error_msg,
                "completed_at": datetime.now().isoformat(),
            }
    except Exception as e:
        error_msg = f"Upload error: {str(e)}"
        log.error("YouTube upload failed for project %s: %s", project_id, error_msg)
        with _upload_lock:
            active_uploads[project_id] = {
                "status": "failed",
                "progress_percent": 0,
                "error": error_msg,
                "completed_at": datetime.now().isoformat(),
            }


def start_video_upload(
    project_id: str,
    title: str,
    description: str,
    tags: list[str],
    privacy_status: str = "unlisted",
    category_id: str = "28",
    upload_thumbnail: bool = True,
    thumbnail_path: Optional[str] = None,
    allow_comments: bool = True,
    apply_end_message: Optional[bool] = None,
    publish_at: Optional[str] = None,
    auto_add_to_playlist: Optional[bool] = None,
    playlist_name: Optional[str] = None,
) -> dict[str, Any]:
    """Start asynchronous upload of final video to YouTube."""
    # Ensure title, description (with chapters), and tags are converted to Taiwan Traditional Chinese
    title = normalize_to_taiwan_mandarin(title)
    description = normalize_to_taiwan_mandarin(description)
    tags = [normalize_to_taiwan_mandarin(t) for t in (tags or [])]

    with _upload_lock:

        current = active_uploads.get(project_id)
        if current and current.get("status") in ("starting", "preparing_end_message", "uploading"):
            return {"status": "already_uploading", "details": current}

        active_uploads[project_id] = {
            "status": "starting",
            "progress_percent": 0,
            "bytes_uploaded": 0,
            "total_bytes": None,
            "allow_comments": bool(allow_comments),
            "started_at": datetime.now().isoformat(),
            "error": None,
        }
        cancel_event = threading.Event()
        _upload_cancel_events[project_id] = cancel_event

    thread = threading.Thread(
        target=_upload_video_worker,
        args=(
            project_id,
            title,
            description,
            tags,
            privacy_status,
            category_id,
            upload_thumbnail,
            thumbnail_path,
            bool(allow_comments),
            cancel_event,
            apply_end_message,
            publish_at,
            auto_add_to_playlist,
            playlist_name,
        ),
        daemon=True,
    )
    try:
        thread.start()
    except Exception as e:
        with _upload_lock:
            active_uploads[project_id] = {
                "status": "failed",
                "progress_percent": 0,
                "error": f"Could not start YouTube upload worker: {e}",
                "completed_at": datetime.now().isoformat(),
            }
        raise

    return {"status": "started", "project_id": project_id}


def cancel_video_upload(project_id: str) -> dict[str, Any]:
    """Request cancellation of an active upload; the current 4 MB chunk may finish first."""
    with _upload_lock:
        current = active_uploads.get(project_id)
        if not current:
            return {"status": "idle"}
        status = current.get("status")
        if status == "cancelling":
            return {"status": "cancelling"}
        if status not in ("starting", "uploading"):
            return {"status": status or "idle"}
        cancel_event = _upload_cancel_events.get(project_id)
        if not cancel_event:
            return {"status": "failed", "error": "Upload cancellation is unavailable for this worker."}
        cancel_event.set()
        current["status"] = "cancelling"
        current["cancel_requested_at"] = datetime.now().isoformat()
    log.info("YouTube upload cancellation requested for project %s", project_id)
    return {"status": "cancelling"}


def get_upload_status(project_id: str) -> dict[str, Any]:
    """Get real-time upload progress for a project."""
    with _upload_lock:
        if project_id in active_uploads:
            return dict(active_uploads[project_id])

    # Check if project already has a youtube_url saved
    try:
        project = Project(project_id)
        yt_url = project.data.outputs.get("youtube_url")
        yt_id = project.data.outputs.get("youtube_video_id")
        if yt_url:
            return {
                "status": "completed",
                "progress_percent": 100,
                "video_id": yt_id,
                "video_url": yt_url,
                "uploaded_at": project.data.outputs.get("youtube_uploaded_at"),
            }
    except Exception:
        pass

    return {"status": "idle", "progress_percent": 0}
