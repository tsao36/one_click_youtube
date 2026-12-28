"""YouTube SEO keyword research, autocomplete mining, tag packing, and hashtag optimization.

Designed to maximize organic search discovery and suggested-video clustering for
Traditional Chinese (Taiwan) knowledge/explainer YouTube channels (e.g. @tsaotsao64).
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

SEO_CACHE_VERSION = 5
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

_PUNCT_SPLIT_RE = re.compile(r"(?:[:：？?！!，,、。；;|—–/\\（）()「」『』《》【】\[\]\"'#*]|(?<![A-Za-z0-9])-(?![A-Za-z0-9]))+")
_ENGLISH_ENTITY_RE = re.compile(r"\b[A-Za-z][A-Za-z0-9\-\.\+]{1,24}(?:\s+[A-Za-z0-9\-\.\+]{1,20})?\b")
_TAG_STRIP_RE = re.compile(r"[<>\"#]+")

# Bare clickbait verbs / filler nouns that must never become standalone YouTube
# autocomplete seeds or count as topical overlap when filtering suggestions.
_GENERIC_SEED_STOPWORDS = {
    "揭開", "揭密", "揭秘", "揭露", "看懂", "瞭解", "了解", "解析", "深度",
    "真相", "秘密", "硬傷", "為何", "為什麼", "什麼", "如何", "怎麼", "原來",
    "竟然", "其實", "到底", "真的", "不要", "別被", "炮灰", "陷阱", "危機",
    "黑幕", "內幕", "背後", "問題", "關鍵", "核心", "全面", "徹底", "故事",
    "傳說", "介紹", "實測", "評測", "推薦", "比較", "差異", "差別", "缺點",
    "優點", "原理", "方法", "教學", "攻略", "指南", "懶人包", "分鐘", "影片",
    "視頻", "這個", "這些", "我們", "他們", "自己", "可能", "需要", "發現",
    "大家", "一定", "覺得", "沒變", "變快", "沒有", "不是", "只是", "因為",
    "所以", "如果", "可以", "就是", "已經", "開始", "成為", "背後真相",
    "廠商", "絕口不提", "不提", "台灣", "中國", "美國", "日本", "韓國",
    "全球", "世界", "市場", "企業", "公司", "技術", "產品", "系統", "功能",
    "模式", "方案", "結果", "原因", "影響", "發展", "現況", "趨勢", "未來",
    "時代", "歷史", "世紀", "今年", "去年", "明年", "工程", "妥協", "底層",
    "極速", "規格", "騙了", "王牌", "真正", "最大", "最強", "最新", "頂級",
    "買了", "換了", "升級", "值得", "這硬傷", "這件事", "一個", "一套",
    "兩種", "三種", "五種", "三大", "五大", "七大", "十大",
}

_DANGLING_EDGE_CHARS = "的了嗎呢吧與和跟及或但卻竟才就也都把被從於為是有沒很太最更"
_SEED_PUNCT_EDGE_CHARS = " \t\r\n・·•—–-:/|，、。；：！？（）()「」『』《》【】[]\"'#*~"
_ENGLISH_STOPWORDS = {
    "the", "and", "for", "with", "from", "this", "that", "youtube", "what",
    "why", "how", "are", "was", "were", "have", "has", "had", "not", "but",
    "your", "our", "their", "into", "over", "about", "will", "can", "all",
    "new", "old", "get", "use", "via", "shorts", "video",
    "of", "on", "in", "at", "to", "by", "is", "as", "an", "or", "vs",
    "summary", "risks", "part", "episode", "interview", "live",
    "pronunciation", "lyrics", "official", "music", "song", "movie",
    "trailer", "reaction", "cover", "karaoke", "bgm", "ost",
    "man", "who", "sold", "world", "godfather",
}
_ALLOWED_SHORT_ACRONYMS = {
    "ai", "5g", "6g", "7g", "mlo", "nsa", "gdp", "ceo", "ipo", "b300", "f35", "wifi", "str",
}
_AUTOCOMPLETE_OFFTOPIC_PHRASES = (
    "pronunciation", "ipo live", "lyrics", "karaoke", "david bowie",
    "cover", "reaction", "full movie", "ost", "bgm", "mv",
)


def _clean_english_entity(raw: str) -> str:
    """Trim leading/trailing English stopwords from a multi-word match."""
    tokens = [tok for tok in re.split(r"\s+", str(raw or "").strip()) if tok]
    while tokens and tokens[0].casefold() in _ENGLISH_STOPWORDS:
        tokens.pop(0)
    while tokens and tokens[-1].casefold() in _ENGLISH_STOPWORDS:
        tokens.pop()
    if not tokens:
        return ""
    cleaned = " ".join(tokens).strip(" ,.;:!?-—–/\\()[]{}\"'")
    if len(cleaned) < 2:
        return ""
    compact = _normalize_alnum_compact(cleaned)
    if not compact or compact in _ENGLISH_STOPWORDS:
        return ""
    return cleaned


def _trim_seed_cleanly(seg: str, max_len: int = 12) -> str:
    """Trim a seed clause without slicing mid-ASCII-word or leaving dangling punctuation."""
    s = _strip_dangling_edges(str(seg or "")).strip(_SEED_PUNCT_EDGE_CHARS)
    if not s:
        return ""
    if len(s) <= max_len:
        return s
    # If the clause contains ASCII tokens, avoid slicing in the middle of an English/numeric word.
    if re.search(r"[A-Za-z0-9]", s):
        prefix = s[:max_len]
        # If the cut splits an ASCII token (char at max_len-1 and max_len are both alnum/hyphen),
        # walk back to the nearest whitespace/separator/CJK boundary.
        if re.match(r"[A-Za-z0-9\-]", s[max_len - 1]) and re.match(r"[A-Za-z0-9\-]", s[max_len]):
            m = re.search(r"[\s・·•—–:/|，、\u4e00-\u9fff](?!.*[\s・·•—–:/|，、\u4e00-\u9fff])", prefix)
            if m:
                cut = m.end() if "\u4e00" <= m.group(0) <= "\u9fff" else m.start()
                trimmed = _strip_dangling_edges(prefix[:cut]).strip(_SEED_PUNCT_EDGE_CHARS)
                if len(trimmed) >= 2:
                    return trimmed
            # Single long ASCII token: keep whole if <= 18 chars, otherwise skip.
            m_full = re.match(r"^[A-Za-z0-9][A-Za-z0-9\-\.\+ ]{1,17}(?=$|[\s・·•—–:/|，、])", s)
            if m_full and len(m_full.group(0).strip()) <= 18:
                return _strip_dangling_edges(m_full.group(0)).strip(_SEED_PUNCT_EDGE_CHARS)
            return ""
        return _strip_dangling_edges(prefix).strip(_SEED_PUNCT_EDGE_CHARS)
    return _strip_dangling_edges(s[:max_len]).strip(_SEED_PUNCT_EDGE_CHARS)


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


def _strip_dangling_edges(text: str) -> str:
    return text.strip(_DANGLING_EDGE_CHARS + " \t\r\n")


def _normalize_alnum_compact(text: str) -> str:
    return re.sub(r"[\s\-_\.]+", "", str(text or "").casefold())


def _is_generic_seed(text: str) -> bool:
    t = _normalize_search_zh_tw(text).strip()
    if not t:
        return True
    if t in _GENERIC_SEED_STOPWORDS:
        return True
    compact = _normalize_alnum_compact(t)
    if compact in _ENGLISH_STOPWORDS:
        return True
    return False


def _extract_topical_anchors(topic: str, title: str = "", script_excerpt: str = "") -> tuple[set[str], set[str]]:
    """Build normalized alphanumeric tokens and non-stopword CJK n-grams for relevance filtering."""
    primary = _normalize_search_zh_tw(f"{topic or ''} {title or ''}")
    primary = re.sub(r"^(?:\d+\s*分鐘瞭解\s*[:：]?\s*)+", "", primary, flags=re.IGNORECASE)
    primary = re.sub(r"\d+\s*分鐘瞭解", " ", primary)
    combined_en = f"{primary} {_normalize_search_zh_tw((script_excerpt or '')[:400])}"

    alnum_tokens: set[str] = set()
    for m in _ENGLISH_ENTITY_RE.finditer(combined_en):
        ent = _clean_english_entity(m.group(0))
        if not ent:
            continue
        low = ent.casefold()
        if low in _ENGLISH_STOPWORDS:
            continue
        compact = _normalize_alnum_compact(ent)
        if (len(compact) >= 3 or compact in _ALLOWED_SHORT_ACRONYMS) and compact not in _ENGLISH_STOPWORDS:
            alnum_tokens.add(compact)
        # Also add individual word/base parts (e.g., "Wi-Fi 7" -> "wifi7", "wifi")
        for part in re.findall(r"[A-Za-z0-9]{2,}", ent):
            pl = part.casefold()
            if pl in _ENGLISH_STOPWORDS:
                continue
            if len(pl) >= 3 or pl in _ALLOWED_SHORT_ACRONYMS or part.isupper():
                alnum_tokens.add(pl)
        # Handle hyphenated tokens like "Wi-Fi" -> "wifi", "F-35" -> "f35"
        for hyph in re.findall(r"[A-Za-z][A-Za-z0-9\-]{1,}", ent):
            hc = _normalize_alnum_compact(hyph)
            if (len(hc) >= 3 or hc in _ALLOWED_SHORT_ACRONYMS) and hc not in _ENGLISH_STOPWORDS:
                alnum_tokens.add(hc)

    cjk_ngrams: set[str] = set()
    for run in re.findall(r"[\u4e00-\u9fff]+", primary):
        if len(run) >= 3:
            for i in range(len(run) - 2):
                g3 = run[i : i + 3]
                if g3 in _GENERIC_SEED_STOPWORDS:
                    continue
                if any(ch in _DANGLING_EDGE_CHARS for ch in (g3[0], g3[-1])):
                    continue
                cjk_ngrams.add(g3)
        if len(run) >= 2:
            for i in range(len(run) - 1):
                g2 = run[i : i + 2]
                if g2 in _GENERIC_SEED_STOPWORDS:
                    continue
                if any(ch in _DANGLING_EDGE_CHARS for ch in g2):
                    continue
                cjk_ngrams.add(g2)

    return alnum_tokens, cjk_ngrams


def filter_relevant_autocomplete_hits(
    suggestions: Iterable[str],
    topic: str,
    title: str = "",
    script_excerpt: str = "",
) -> list[str]:
    """Keep only autocomplete suggestions that share a real topical anchor with the video."""
    alnum_tokens, cjk_ngrams = _extract_topical_anchors(topic, title, script_excerpt)
    if not alnum_tokens and not cjk_ngrams:
        return [clean_youtube_tag(s) for s in (suggestions or []) if clean_youtube_tag(s) and not _is_generic_seed(s)]

    source_low = f"{topic or ''} {title or ''}".casefold()
    filtered: list[str] = []
    seen: set[str] = set()
    for raw in suggestions or []:
        cleaned = clean_youtube_tag(str(raw or ""))
        if len(cleaned) < 2 or _is_generic_seed(cleaned):
            continue
        cleaned_low = cleaned.casefold()
        # Reject off-topic music/movie/pronunciation/IPO-live suggestions unless explicitly in topic/title
        if any(
            re.search(rf"(?<![a-z]){re.escape(phrase)}(?![a-z])", cleaned_low)
            and phrase not in source_low
            for phrase in _AUTOCOMPLETE_OFFTOPIC_PHRASES
        ):
            continue
        key = _normalize_alnum_compact(cleaned)
        if not key or key in seen:
            continue

        matched = False
        # 1. Check alphanumeric / technical entity match (e.g., wifi7, wifi, mlo, nvidia, b300, ai)
        cand_compact = _normalize_alnum_compact(cleaned)
        for tok in alnum_tokens:
            if not tok:
                continue
            if len(tok) <= 2:
                # For 2-char acronyms (e.g. "ai"), require word boundary in original string
                if re.search(rf"(?<![A-Za-z0-9]){re.escape(tok)}(?![A-Za-z0-9])", cleaned_low):
                    matched = True
                    break
            elif tok in cand_compact:
                matched = True
                break

        # 2. Check non-stopword CJK 2-gram / 3-gram overlap
        if not matched:
            cand_cjk = "".join(re.findall(r"[\u4e00-\u9fff]+", cleaned))
            for ng in cjk_ngrams:
                if ng and ng in cand_cjk:
                    matched = True
                    break

        if matched:
            seen.add(key)
            filtered.append(cleaned)

    return filtered


def extract_seed_queries(topic: str, title: str = "", script_excerpt: str = "") -> list[str]:
    """Extract 2-4 concise, topic-specific seed queries for YouTube Autocomplete mining."""
    seeds: list[str] = []
    seen: set[str] = set()

    def _add(q: str) -> None:
        cleaned = _normalize_search_zh_tw(q).strip()
        cleaned = re.sub(r"^(?:\d+\s*分鐘瞭解\s*[:：]\s*)+", "", cleaned, flags=re.IGNORECASE).strip()
        cleaned = _strip_dangling_edges(cleaned).strip(_SEED_PUNCT_EDGE_CHARS)
        if len(cleaned) < 2 or len(cleaned) > 18:
            return
        if _is_generic_seed(cleaned):
            return
        # Reject bare 2-char pure-CJK fragments that lack noun specificity when better seeds exist
        if re.fullmatch(r"[\u4e00-\u9fff]{2}", cleaned) and any(ch in _DANGLING_EDGE_CHARS for ch in cleaned):
            return
        k = _normalize_alnum_compact(cleaned)
        if k and k not in seen:
            seen.add(k)
            seeds.append(cleaned)

    # First prioritize prominent English/alphanumeric technical entities (e.g., Wi-Fi 7, MLO, TSMC, NVIDIA B300)
    combined = f"{topic} {title} {script_excerpt[:400]}"
    entity_candidates: list[str] = []
    for m in _ENGLISH_ENTITY_RE.finditer(combined):
        ent = _clean_english_entity(m.group(0))
        if ent and ent.casefold() not in _ENGLISH_STOPWORDS and not _is_generic_seed(ent):
            entity_candidates.append(ent)

    # Next extract meaningful quoted phrases and non-generic clauses from topic/title
    clause_candidates: list[str] = []
    for text in (topic, title):
        if not text:
            continue
        clean_text = re.sub(r"^(?:\d+\s*分鐘瞭解\s*[:：]\s*)+", "", text, flags=re.IGNORECASE)
        for seg in _PUNCT_SPLIT_RE.split(clean_text):
            seg = _strip_dangling_edges(seg).strip(_SEED_PUNCT_EDGE_CHARS)
            if not seg or _is_generic_seed(seg):
                continue
            if 2 <= len(seg) <= 14:
                cleaned_seg = _clean_english_entity(seg) if re.fullmatch(r"[A-Za-z0-9\s\-\.\+]+", seg) else seg
                if cleaned_seg and not _is_generic_seed(cleaned_seg):
                    clause_candidates.append(cleaned_seg)
            elif len(seg) > 14:
                # Take concise leading clause on a clean word/punctuation boundary (no mid-word slicing)
                for sub_seg in re.split(r"[・·•]+", seg):
                    sub_seg = _strip_dangling_edges(sub_seg).strip(_SEED_PUNCT_EDGE_CHARS)
                    if not sub_seg or _is_generic_seed(sub_seg):
                        continue
                    lead = _trim_seed_cleanly(sub_seg, max_len=12)
                    if lead and re.fullmatch(r"[A-Za-z0-9\s\-\.\+]+", lead):
                        lead = _clean_english_entity(lead)
                    if lead and not _is_generic_seed(lead):
                        clause_candidates.append(lead)

    # Prefer clause candidates that contain an entity or are longer/more specific,
    # while ensuring top technical entities are always included in the first 4 seeds.
    def _is_entity_bearing(s: str) -> bool:
        return bool(re.search(r"[A-Za-z0-9]", s))

    specific_clauses = [c for c in clause_candidates if _is_entity_bearing(c)]
    other_clauses = [c for c in clause_candidates if not _is_entity_bearing(c)]

    for cand in entity_candidates[:2]:
        _add(cand)
        if len(seeds) >= 4:
            return seeds[:4]

    for cand in specific_clauses:
        _add(cand)
        if len(seeds) >= 4:
            return seeds[:4]

    for cand in other_clauses:
        _add(cand)
        if len(seeds) >= 4:
            return seeds[:4]

    for cand in entity_candidates[2:]:
        _add(cand)
        if len(seeds) >= 4:
            return seeds[:4]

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
    channel_handle: str = "@tsaotsao64",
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
        ent = _clean_english_entity(m.group(0))
        if ent and ent.lower() not in _ENGLISH_STOPWORDS:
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
    channel_handle: str = "@tsaotsao64",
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
            raw_ac = fetch_youtube_autocomplete_suggestions(seeds)
            autocomplete_hits = filter_relevant_autocomplete_hits(
                raw_ac,
                clean_topic,
                clean_title,
                excerpt,
            )
        except Exception as exc:
            log.debug("Autocomplete fetch failed for %s: %s", getattr(project, "id", "?"), exc)

    clean_handle = channel_handle.lstrip("@").strip() or "tsaotsao64"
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
