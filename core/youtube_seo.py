"""YouTube SEO keyword research, autocomplete mining, tag packing, and hashtag optimization.

Designed to maximize organic search discovery and suggested-video clustering for
Traditional Chinese (Taiwan) knowledge/explainer YouTube channels (e.g. @tsao36).
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import re
import urllib.parse
import urllib.request
from typing import Any, Iterable, Optional

from core.logging_setup import log
from core.taiwan_mandarin import normalize_to_taiwan_mandarin

SEO_CACHE_VERSION = 3
YOUTUBE_MAX_TAGS_CHARS = 500
YOUTUBE_SAFE_TAGS_CHARS = 480
YOUTUBE_MAX_TAGS_COUNT = 30
YOUTUBE_MAX_HASHTAGS = 5
YOUTUBE_RECOMMENDED_HASHTAGS = 3

# Low-value or spammy generic tags that should not be injected by default
# (unless the video topic itself is explicitly about AI video generation).
_GENERIC_PENALTY_TAGS = {
    "ai影片",
    "ai视频",
    "ai生成",
    "ai製作",
    "ai制作",
    "youtube",
    "video",
    "shorts",
    "影片",
    "視頻",
}

_PUNCT_SPLIT_RE = re.compile(r"[:：？?！!，,、。；;|\-—–/\\（）()「」『』《》【】\[\]\"'#*]+")
_ENGLISH_ENTITY_RE = re.compile(r"\b[A-Za-z][A-Za-z0-9\-\.\+]{1,24}(?:\s+[A-Za-z0-9\-\.\+]{1,20})?\b")
_TAG_STRIP_RE = re.compile(r"[<>\"#]+")


def _normalize_search_zh_tw(text: str) -> str:
    """Normalize to Taiwan Traditional Chinese using everyday YouTube search orthography (台 instead of 臺)."""
    return normalize_to_taiwan_mandarin(str(text or "")).replace("臺", "台")


def clean_youtube_tag(tag: str) -> str:
    """Normalize a single YouTube tag to Taiwan Traditional Chinese and remove disallowed characters."""
    text = _normalize_search_zh_tw(tag)
    text = _TAG_STRIP_RE.sub("", text)
    text = re.sub(r"\s+", " ", text).strip(" ,.;:!?，。；：！？、|/\\-_~")
    if len(text) > 40:
        return ""
    return text


def youtube_tag_serialized_length(tag: str) -> int:
    """Estimate YouTube Data API v3 character cost of a single tag.

    YouTube counts multi-word tags (containing spaces) as wrapped in double quotes.
    """
    return len(tag) + (2 if " " in tag else 0)


def youtube_tags_total_length(tags: Iterable[str]) -> int:
    """Compute YouTube's serialized character length for a list of tags (including commas)."""
    items = [t for t in tags if t]
    if not items:
        return 0
    return sum(youtube_tag_serialized_length(t) for t in items) + max(0, len(items) - 1)


def _topic_is_about_ai_video(topic_or_title: str) -> bool:
    low = (topic_or_title or "").lower()
    return any(k in low for k in ("ai影片", "ai video", "sora", "runway", "kling", "veo", "影片生成", "ai生成影片"))


def pack_youtube_tags(
    tags: Iterable[str],
    *,
    max_chars: int = YOUTUBE_SAFE_TAGS_CHARS,
    max_count: int = YOUTUBE_MAX_TAGS_COUNT,
    topic_context: str = "",
) -> list[str]:
    """Deduplicate, sanitize, and pack tags in priority order within YouTube's 500-char limit."""
    allow_ai_video_tag = _topic_is_about_ai_video(topic_context)
    seen: set[str] = set()
    packed: list[str] = []
    total_chars = 0

    for raw in tags or []:
        t = clean_youtube_tag(raw)
        if len(t) < 2:
            continue
        key = re.sub(r"\s+", "", t).casefold()
        if not key or key in seen:
            continue
        if not allow_ai_video_tag and key in _GENERIC_PENALTY_TAGS:
            continue

        cost = youtube_tag_serialized_length(t) + (1 if packed else 0)
        if total_chars + cost > max_chars:
            continue
        seen.add(key)
        packed.append(t)
        total_chars += cost
        if len(packed) >= max_count:
            break

    return packed


def select_youtube_hashtags(
    candidates: Iterable[str],
    fallback_tags: Iterable[str] = (),
    *,
    max_hashtags: int = YOUTUBE_MAX_HASHTAGS,
    topic_context: str = "",
) -> list[str]:
    """Select 3-5 clean, high-signal hashtags complying with YouTube's <=15 hashtag policy."""
    allow_ai_video_tag = _topic_is_about_ai_video(topic_context)
    seen: set[str] = set()
    result: list[str] = []

    def _to_hashtag_token(raw: str) -> str:
        t = _normalize_search_zh_tw(str(raw or "").strip().lstrip("#"))
        token = "".join(ch for ch in t if ch.isalnum() or ch == "_")
        return token

    for source in (candidates or (), fallback_tags or ()):
        for raw in source:
            token = _to_hashtag_token(raw)
            if len(token) < 2 or len(token) > 20:
                continue
            low = token.casefold()
            if not allow_ai_video_tag and low in _GENERIC_PENALTY_TAGS:
                continue
            if low in seen:
                continue
            seen.add(low)
            result.append(f"#{token}")
            if len(result) >= max_hashtags:
                return result
    return result


def extract_seed_queries(topic: str, title: str = "", script_excerpt: str = "") -> list[str]:
    """Extract 2-4 concise seed queries for YouTube Autocomplete mining."""
    seeds: list[str] = []
    seen: set[str] = set()

    def _add(q: str) -> None:
        cleaned = _normalize_search_zh_tw(q).strip()
        cleaned = re.sub(r"^(?:\d+\s*分鐘瞭解\s*[:：]\s*)+", "", cleaned, flags=re.IGNORECASE).strip()
        if len(cleaned) < 2 or len(cleaned) > 18:
            return
        k = cleaned.casefold()
        if k not in seen:
            seen.add(k)
            seeds.append(cleaned)

    for text in (topic, title):
        if not text:
            continue
        clean_text = re.sub(r"^(?:\d+\s*分鐘瞭解\s*[:：]\s*)+", "", text, flags=re.IGNORECASE)
        for seg in _PUNCT_SPLIT_RE.split(clean_text):
            seg = seg.strip()
            if 2 <= len(seg) <= 14:
                _add(seg)
            elif len(seg) > 14:
                # Take concise leading clause as a search seed
                _add(seg[:10].strip())

    # Also extract prominent English/acronym entities (e.g., TSMC, NVIDIA, NATO, Wi-Fi 7)
    combined = f"{topic} {title} {script_excerpt[:400]}"
    for m in _ENGLISH_ENTITY_RE.finditer(combined):
        ent = m.group(0).strip()
        if len(ent) >= 2 and ent.lower() not in {"the", "and", "for", "with", "from", "this", "that", "youtube"}:
            _add(ent)
        if len(seeds) >= 5:
            break

    return seeds[:4]


def _query_youtube_autocomplete_single(query: str, timeout: float = 2.5) -> list[str]:
    """Query YouTube's public search autocomplete API for Taiwan (zh-TW) suggestions."""
    if not query or len(query.strip()) < 2:
        return []
    params = urllib.parse.urlencode({
        "client": "firefox",
        "ds": "yt",
        "hl": "zh-TW",
        "gl": "TW",
        "q": query.strip(),
    })
    url = f"https://suggestqueries.google.com/complete/search?{params}"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="ignore")
        parsed = json.loads(raw)
        if isinstance(parsed, list) and len(parsed) >= 2 and isinstance(parsed[1], list):
            return [
                clean_youtube_tag(str(item))
                for item in parsed[1]
                if isinstance(item, str) and clean_youtube_tag(item)
            ]
    except Exception as exc:
        log.debug("YouTube autocomplete lookup skipped for %r: %s", query, exc)
    return []


def fetch_youtube_autocomplete_suggestions(
    seeds: list[str],
    *,
    timeout: float = 2.5,
    max_results: int = 18,
) -> list[str]:
    """Fetch real-time Taiwan YouTube search autocomplete suggestions in parallel."""
    valid_seeds = [s.strip() for s in (seeds or []) if s and len(s.strip()) >= 2][:3]
    if not valid_seeds:
        return []

    suggestions: list[str] = []
    seen: set[str] = set()

    with ThreadPoolExecutor(max_workers=len(valid_seeds)) as pool:
        futures = {pool.submit(_query_youtube_autocomplete_single, seed, timeout): seed for seed in valid_seeds}
        for fut in as_completed(futures, timeout=timeout + 1.0):
            try:
                items = fut.result() or []
            except Exception:
                items = []
            for item in items:
                k = re.sub(r"\s+", "", item).casefold()
                if k and k not in seen:
                    seen.add(k)
                    suggestions.append(item)
                    if len(suggestions) >= max_results:
                        return suggestions
    return suggestions


def build_fast_fallback_tags(
    topic: str,
    title: str = "",
    script_text: str = "",
    channel_handle: str = "@tsao36",
) -> list[str]:
    """Deterministic, zero-latency fallback tags (used when defer_slow=True before AI enrichment)."""
    raw_candidates: list[str] = []
    seeds = extract_seed_queries(topic, title, script_text)
    raw_candidates.extend(seeds)

    # Add natural Taiwanese search modifiers for the primary seed
    if seeds:
        primary = seeds[0]
        if len(primary) <= 10:
            raw_candidates.extend([
                f"{primary}解析",
                f"{primary}懶人包",
                f"{primary}是什麼",
            ])

    # Extract English / proper noun entities
    for m in _ENGLISH_ENTITY_RE.finditer(f"{topic} {title} {(script_text or '')[:800]}"):
        ent = m.group(0).strip()
        if len(ent) >= 2 and ent.lower() not in {"the", "and", "for", "with", "from", "this", "that", "youtube"}:
            raw_candidates.append(ent)

    # High-signal Taiwan knowledge-explainer cluster + channel anchors
    clean_handle = channel_handle.lstrip("@").strip()
    raw_candidates.extend([
        "5分鐘瞭解",
        "知識科普",
        "深度解析",
        "冷知識",
        "時事分析",
    ])
    if clean_handle:
        raw_candidates.append(clean_handle)

    return pack_youtube_tags(raw_candidates, topic_context=f"{topic} {title}")


def get_cached_youtube_seo(project: Any, source_key: str) -> Optional[dict[str, Any]]:
    """Return cached SEO tags bundle if it matches the current topic/title and cache version."""
    cached = (project.data.settings or {}).get("youtube_seo_tags_cache") or {}
    if (
        isinstance(cached, dict)
        and cached.get("version") == SEO_CACHE_VERSION
        and cached.get("source_key") == source_key
        and isinstance(cached.get("tags"), list)
        and len(cached.get("tags")) >= 5
    ):
        return {
            "tags": list(cached.get("tags") or []),
            "hashtags": list(cached.get("hashtags") or []),
            "seo_hook": str(cached.get("seo_hook") or ""),
            "autocomplete_hits": list(cached.get("autocomplete_hits") or []),
            "tiers": dict(cached.get("tiers") or {}),
            "char_count": youtube_tags_total_length(cached.get("tags") or []),
        }
    return None


def generate_youtube_seo_bundle(
    project: Any,
    topic: str,
    title: str = "",
    script_text: str = "",
    channel_handle: str = "@tsao36",
    force_refresh: bool = False,
    use_autocomplete: bool = True,
) -> dict[str, Any]:
    """Generate a high-discovery YouTube SEO tag bundle (5-tier tags + 3-5 hashtags + SEO hook).

    Combines live Taiwan YouTube Autocomplete search demand with Gemini 4 Neon SEO strategy,
    strictly packed within YouTube's 500-character tag budget and cached on project settings.
    """
    clean_topic = normalize_to_taiwan_mandarin(str(topic or "").strip())
    clean_title = normalize_to_taiwan_mandarin(str(title or "").strip())
    source_key = f"{clean_topic}||{clean_title}"

    if not force_refresh:
        cached = get_cached_youtube_seo(project, source_key)
        if cached is not None:
            return cached

    excerpt = (script_text or "").strip()[:2200]
    if not excerpt:
        try:
            scenes = project.active_scenes()
            excerpt = "\n".join(
                (getattr(s, "narration", "") or getattr(s, "visual_description", "") or "")[:220]
                for s in scenes[:10]
            )
        except Exception:
            excerpt = ""

    # Step 1: Mine live Taiwan YouTube search autocomplete suggestions
    seeds = extract_seed_queries(clean_topic, clean_title, excerpt)
    autocomplete_hits: list[str] = []
    if use_autocomplete and seeds:
        try:
            autocomplete_hits = fetch_youtube_autocomplete_suggestions(seeds)
        except Exception as exc:
            log.debug("Autocomplete fetch failed for %s: %s", getattr(project, "id", "?"), exc)

    clean_handle = channel_handle.lstrip("@").strip() or "tsao36"
    topic_ctx = f"{clean_topic} {clean_title}"

    # Step 2: Use Gemini 4 Neon to synthesize 5-tier high-CTR / high-search-volume SEO tags
    try:
        from providers.llm import LLMClient

        llm = LLMClient("script", provider_override="gemini-4-neon")
        ac_block = "\n".join(f"- {s}" for s in autocomplete_hits[:15]) if autocomplete_hits else "（無即時自動補全資料，請依台灣 YouTube 真實搜尋習慣推估）"

        prompt = f"""你是台灣百萬訂閱知識型 YouTube 頻道的頂尖 SEO 與演算法成長總監（目標：透過精準搜尋字詞與推薦影片關聯標籤，讓每支影片穩定突破 1,000～50,000+ 次觀看）。

請根據以下影片主題、標題、腳本摘要與台灣 YouTube 即時搜尋建議，產出「五層次高流量 YouTube 關鍵字標籤策略」與「高搜尋轉換率的 2 句開場摘要（seo_hook）」：

【影片主題】{clean_topic}
【影片標題】{clean_title or clean_topic}
【頻道品牌】5分鐘瞭解 / {clean_handle}
【腳本內容摘要】
{excerpt or clean_topic}

【台灣 YouTube 即時搜尋自動補全（真實高搜尋量詞彙）】
{ac_block}

【五層次關鍵字選詞規則（嚴格遵守）】
1. core_queries（核心主搜尋詞，4～5個）：台灣觀眾在 YouTube 搜尋框最常直接輸入的精準短詞（2～10字），務必包含標題核心主詞。
2. long_tail_queries（高意圖長尾問句詞，5～7個）：競爭較低、中小頻道最容易排上搜尋前3名並獲得1000+自然流量的長尾詞（例如「XXX是什麼」「XXX懶人包」「為什麼XXX」「XXX真相」「XXX怎麼運作」），優先融合上述即時搜尋補全詞。
3. entities_and_bilingual（專有名詞與中英雙語詞，4～6個）：腳本中出現的關鍵國家、人物、企業、技術、事件名稱與英文縮寫/原名（如 TSMC、NVIDIA、NATO、GDP、F-35），同時吃下中英文搜尋流量並幫助 YouTube 知識圖譜精準分類。
4. niche_clusters（演算法推薦關聯群組詞，3～5個）：依本片實際領域選擇能打入熱門知識型頻道「接下來播放」側邊欄的分類詞（如：地緣政治、商業思維、科技趨勢、歷史冷知識、經濟學、國際局勢、軍事科技、深度解析），嚴禁使用「AI影片」或無關的泛用垃圾詞。
5. hashtags（置頂精選 Hashtag，嚴格 3～5 個）：精短有力、高點擊的繁中標籤（不含 # 符號，每個 2～10 字），符合 YouTube 官方最多 3～5 個 Hashtag 的最佳實踐。
6. seo_hook（描述欄開頭第一段，80～150 字，嚴格遵守「第一人稱＋搜尋首句」法則）：
   - 絕對不要寫成「本影片將為您介紹…」的第三人稱長篇摘要（沒人會讀）。
   - 用**第一人稱（「我」「這支影片我帶你看…」）**寫精簡的一段即可。
   - **開頭第一句**必須自然包含觀眾真的會在 YouTube 搜尋欄輸入的那句完整搜尋詞（優先融合上述即時搜尋補全詞），讓 YouTube 與 Google 搜尋第一眼就精準判讀這支影片在講什麼。

【品質鐵則】
- 全部使用台灣繁體中文與台灣慣用語（英文專有名詞除外）。
- 每個 tag 長度控制在 2～18 字，絕不輸出整句話、標點符號或重複詞。
- 100% 忠於影片真實內容，禁止蹭無關熱度。

請只回傳嚴格 JSON：
{{
  "core_queries": ["詞1", "詞2", "詞3", "詞4"],
  "long_tail_queries": ["長尾1", "長尾2", "長尾3", "長尾4", "長尾5"],
  "entities_and_bilingual": ["實體1", "Entity2", "實體3", "實體4"],
  "niche_clusters": ["分類1", "分類2", "分類3", "分類4"],
  "hashtags": ["標籤1", "標籤2", "標籤3", "標籤4"],
  "seo_hook": "自然融入核心關鍵字的兩句話吸睛摘要。"
}}"""

        data = llm.json(
            prompt,
            system="You are a top Taiwanese YouTube SEO & discovery strategist. Output strict JSON only.",
            temperature=0.45,
            max_tokens=1536,
        )

        if isinstance(data, dict):
            core_q = [str(x) for x in (data.get("core_queries") or []) if str(x).strip()]
            long_tail = [str(x) for x in (data.get("long_tail_queries") or []) if str(x).strip()]
            entities = [str(x) for x in (data.get("entities_and_bilingual") or []) if str(x).strip()]
            clusters = [str(x) for x in (data.get("niche_clusters") or []) if str(x).strip()]
            raw_hashtags = [str(x) for x in (data.get("hashtags") or []) if str(x).strip()]
            seo_hook = normalize_to_taiwan_mandarin(str(data.get("seo_hook") or "").strip())

            # Priority order: Core -> Long-Tail -> Verified Autocomplete -> Entities -> Niche Clusters -> Channel Brand
            brand_tags = ["5分鐘瞭解", clean_handle]
            ordered_tags = (
                core_q
                + long_tail
                + autocomplete_hits[:6]
                + entities
                + clusters
                + brand_tags
            )
            packed_tags = pack_youtube_tags(
                ordered_tags,
                max_chars=YOUTUBE_SAFE_TAGS_CHARS,
                max_count=YOUTUBE_MAX_TAGS_COUNT,
                topic_context=topic_ctx,
            )

            if len(packed_tags) >= 5:
                hashtags = select_youtube_hashtags(
                    raw_hashtags,
                    fallback_tags=packed_tags,
                    max_hashtags=YOUTUBE_MAX_HASHTAGS,
                    topic_context=topic_ctx,
                )
                tiers = {
                    "core_queries": pack_youtube_tags(core_q, max_chars=200, max_count=6, topic_context=topic_ctx),
                    "long_tail_queries": pack_youtube_tags(long_tail, max_chars=240, max_count=8, topic_context=topic_ctx),
                    "entities_and_bilingual": pack_youtube_tags(entities, max_chars=200, max_count=8, topic_context=topic_ctx),
                    "niche_clusters": pack_youtube_tags(clusters, max_chars=160, max_count=6, topic_context=topic_ctx),
                }
                result = {
                    "tags": packed_tags,
                    "hashtags": hashtags,
                    "seo_hook": seo_hook,
                    "autocomplete_hits": autocomplete_hits[:10],
                    "tiers": tiers,
                    "char_count": youtube_tags_total_length(packed_tags),
                }
                try:
                    with project.lock:
                        project.data.settings["youtube_seo_tags_cache"] = {
                            "version": SEO_CACHE_VERSION,
                            "source_key": source_key,
                            **result,
                        }
                        project.save()
                except Exception:
                    pass
                return result
    except Exception as exc:
        log.warning("AI YouTube SEO tag generation failed for %s (%s); using autocomplete+fallback", getattr(project, "id", "?"), exc)

    # Graceful fallback combining live autocomplete hits + deterministic tags
    fallback_tags = pack_youtube_tags(
        autocomplete_hits[:10] + build_fast_fallback_tags(clean_topic, clean_title, excerpt, channel_handle=channel_handle),
        max_chars=YOUTUBE_SAFE_TAGS_CHARS,
        max_count=YOUTUBE_MAX_TAGS_COUNT,
        topic_context=topic_ctx,
    )
    hashtags = select_youtube_hashtags(fallback_tags, max_hashtags=YOUTUBE_MAX_HASHTAGS, topic_context=topic_ctx)
    return {
        "tags": fallback_tags,
        "hashtags": hashtags,
        "seo_hook": "",
        "autocomplete_hits": autocomplete_hits[:10],
        "tiers": {},
        "char_count": youtube_tags_total_length(fallback_tags),
    }
