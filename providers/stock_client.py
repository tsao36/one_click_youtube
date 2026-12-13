"""Stock photo and video clips client supporting Wikimedia Commons, Pexels, Pixabay, and Pinterest."""
from __future__ import annotations

import json
import logging
import os
import re
import urllib.parse
from pathlib import Path
from typing import Any

import requests
from PIL import Image

from core.config import ROOT, get_secret
from core.taiwan_mandarin import normalize_to_taiwan_mandarin
from rendering.ffmpeg_utils import ffmpeg_bin, run_ffmpeg

log = logging.getLogger(__name__)

USER_AGENT = "OneClickYouTube/1.0 (https://github.com/tsao36/one_click_youtube; contact@tsao36.ai) python-requests/2.31"


# ---------------- Wikipedia Biographical Infobox Resolver ----------------
def resolve_wikipedia_portrait(entity_name: str) -> dict[str, Any] | None:
    """Fetch high-resolution biographical portrait from Wikipedia infobox for real figures."""
    if not entity_name or not entity_name.strip():
        return None

    clean_name = re.sub(
        r"\s*(?:interview|keynote|speech|speechs|lecture|portrait|photo|photos|demo|meeting)\b",
        "",
        entity_name,
        flags=re.IGNORECASE,
    ).strip()
    if not clean_name:
        return None

    headers = {
        "User-Agent": USER_AGENT,
        "Accept-Language": "zh-tw, zh-hant;q=0.9, en;q=0.8"
    }
    endpoints = [
        f"https://en.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(clean_name)}",
        f"https://zh.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(clean_name)}",
        f"https://ja.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(clean_name)}"
    ]

    for ep in endpoints:
        try:
            r = requests.get(ep, headers=headers, timeout=10)
            if r.status_code != 200:
                continue
            data = r.json()
            if data.get("type") == "disambiguation":
                continue

            orig = data.get("originalimage") or {}
            thumb = data.get("thumbnail") or {}
            img_url = orig.get("source") or thumb.get("source")
            if not img_url:
                continue

            width = orig.get("width") or thumb.get("width") or 1920
            height = orig.get("height") or thumb.get("height") or 1080

            if width < 300 or height < 300:
                continue

            return {
                "id": f"wikipedia_{data.get('pageid', clean_name)}",
                "title": normalize_to_taiwan_mandarin(data.get("title", clean_name)),
                "type": "image",
                "source": "wikipedia",
                "thumbnail_url": thumb.get("source") or img_url,
                "media_url": img_url,
                "width": width,
                "height": height,
                "duration": None,
                "author": "Wikipedia Contributors",
                "license": "Public Domain / CC-BY-SA",
                "description": normalize_to_taiwan_mandarin(data.get("description", ""))
            }
        except Exception as e:
            log.debug("Wikipedia infobox resolve error for '%s' on %s: %s", clean_name, ep, e)

    return None


# ---------------- Wikimedia Commons (100% Free, No Key Required) ----------------
def search_wikimedia(query: str, media_type: str = "all", limit: int = 15) -> list[dict[str, Any]]:
    """Search Wikimedia Commons for public domain & Creative Commons images and video clips."""
    type_filter = "filetype:bitmap" if media_type == "image" else ("filetype:video" if media_type == "video" else "")
    search_term = f"{query.strip()} {type_filter}".strip()

    url = "https://commons.wikimedia.org/w/api.php"
    params = {
        "action": "query",
        "generator": "search",
        "gsrsearch": search_term,
        "gsrnamespace": 6,
        "iiurlwidth": 960,
        "gsrlimit": min(limit * 2, 40),
        "prop": "imageinfo",
        "iiprop": "url|size|mime|extmetadata",
        "format": "json"
    }
    headers = {
        "User-Agent": USER_AGENT,
        "Accept-Language": "zh-tw, zh-hant;q=0.9, en;q=0.8"
    }

    query_tokens = [t.lower() for t in re.findall(r"\w+", search_term) if len(t) >= 2]
    query_years = set(re.findall(r"\b(19\d\d|20\d\d)\b", search_term))

    candidates: list[tuple[float, dict[str, Any]]] = []
    try:
        r = requests.get(url, params=params, headers=headers, timeout=12)
        if r.status_code != 200:
            return []
        data = r.json()
        pages = data.get("query", {}).get("pages", {})

        for pid, page in pages.items():
            infos = page.get("imageinfo", [])
            if not infos:
                continue
            info = infos[0]
            mime = info.get("mime", "").lower()
            media_url = info.get("url")
            if not media_url:
                continue

            # Classify media type
            is_vid = mime.startswith("video/") or media_url.lower().endswith((".mp4", ".webm", ".ogv"))
            is_img = mime.startswith("image/") or media_url.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))

            if media_type == "image" and not is_img:
                continue
            if media_type == "video" and not is_vid:
                continue
            if not (is_img or is_vid):
                continue

            width = int(info.get("width") or 0)
            height = int(info.get("height") or 0)
            # Filter out tiny icons
            if width > 0 and height > 0 and (width < 320 or height < 240):
                continue

            title = page.get("title", "").replace("File:", "").replace("_", " ")
            # Generate clean thumbnail url (Wikimedia thumb API)
            thumb_url = info.get("thumburl")
            if not thumb_url:
                if is_img and width > 640:
                    # Construct 640px preview thumbnail
                    encoded_name = urllib.parse.quote(page.get("title", "").replace("File:", ""))
                    thumb_url = f"https://commons.wikimedia.org/wiki/Special:FilePath/{encoded_name}?width=640"
                else:
                    thumb_url = media_url

            ext = info.get("extmetadata", {})
            author = ext.get("Artist", {}).get("value", "")
            license_name = ext.get("LicenseShortName", {}).get("value", "Public Domain / CC")
            clean_author = re.sub(r"<[^>]+>", "", author)[:40] if author else "Wikimedia Contributor"

            # Multi-factor relevance scoring & year consistency guard
            idx = int(page.get("index") or 50)
            score = 100.0 - idx
            title_lower = title.lower()

            for tok in query_tokens:
                if tok in title_lower:
                    score += 15.0

            title_years = set(re.findall(r"\b(19\d\d|20\d\d)\b", title))
            if query_years:
                if title_years & query_years:
                    score += 40.0
                elif title_years and not (title_years & query_years):
                    score -= 60.0  # severely penalize conflicting historical years (e.g. 1921 vs 1943)

            if width >= 1200:
                score += 10.0
            if width > height:
                score += 5.0  # 16:9 / landscape orientation preference

            # Deprioritize philatelic stamps, coins, envelopes for historical scene queries
            if any(bad in title_lower for bad in ["stamp", "coin", "postage", "banknote", "envelope", "cover"]):
                score -= 25.0

            item = {
                "id": f"wikimedia_{pid}",
                "source_url": info.get("descriptionurl") or f"https://commons.wikimedia.org/?curid={pid}",
                "title": title[:60],
                "type": "video" if is_vid else "image",
                "source": "wikimedia",
                "thumbnail_url": thumb_url,
                "media_url": media_url,
                "width": width or 1920,
                "height": height or 1080,
                "duration": None,
                "author": clean_author,
                "license": license_name
            }
            candidates.append((score, item))

        candidates.sort(key=lambda x: x[0], reverse=True)
        return [c[1] for c in candidates[:limit]]
    except Exception as e:
        log.warning("Wikimedia search failed for '%s': %s", query, e)

    return []


# ---------------- Pexels API (Cinematic HD Stock Videos & Photos) ----------------
def search_pexels(query: str, media_type: str = "all", limit: int = 15) -> list[dict[str, Any]]:
    """Search Pexels for royalty-free stock photos and videos if PEXELS_API_KEY is configured."""
    key = get_secret("PEXELS_API_KEY")
    if not key:
        return []

    headers = {"Authorization": key, "User-Agent": USER_AGENT}
    results: list[dict[str, Any]] = []

    # 1. Search Videos if requested
    if media_type in ("all", "video"):
        try:
            v_url = f"https://api.pexels.com/videos/search?query={urllib.parse.quote(query)}&per_page={limit}&orientation=landscape"
            r = requests.get(v_url, headers=headers, timeout=10)
            if r.status_code == 200:
                for v in r.json().get("videos", []):
                    # Pick highest quality HD MP4 file
                    files = v.get("video_files", [])
                    hd_files = [f for f in files if f.get("quality") == "hd" and f.get("file_type") == "video/mp4"]
                    best_file = hd_files[0] if hd_files else (files[0] if files else None)
                    if not best_file:
                        continue

                    results.append({
                        "id": f"pexels_v_{v.get('id')}",
                        "title": f"Pexels Video: {query.title()}",
                        "type": "video",
                        "source": "pexels",
                        "thumbnail_url": v.get("image"),
                        "media_url": best_file.get("link"),
                        "width": best_file.get("width") or 1920,
                        "height": best_file.get("height") or 1080,
                        "duration": float(v.get("duration") or 0.0),
                        "author": v.get("user", {}).get("name", "Pexels Creator"),
                        "license": "Pexels Free Commercial License"
                    })
        except Exception as e:
            log.warning("Pexels video search error: %s", e)

    # 2. Search Photos if requested
    if media_type in ("all", "image"):
        try:
            p_url = f"https://api.pexels.com/v1/search?query={urllib.parse.quote(query)}&per_page={limit}&orientation=landscape"
            r = requests.get(p_url, headers=headers, timeout=10)
            if r.status_code == 200:
                for p in r.json().get("photos", []):
                    src = p.get("src", {})
                    results.append({
                        "id": f"pexels_p_{p.get('id')}",
                        "title": p.get("alt") or f"Pexels Photo: {query.title()}",
                        "type": "image",
                        "source": "pexels",
                        "thumbnail_url": src.get("medium") or src.get("small"),
                        "media_url": src.get("large2x") or src.get("large") or src.get("original"),
                        "width": p.get("width") or 1920,
                        "height": p.get("height") or 1080,
                        "duration": None,
                        "author": p.get("photographer", "Pexels Photographer"),
                        "license": "Pexels Free Commercial License"
                    })
        except Exception as e:
            log.warning("Pexels photo search error: %s", e)

    return results[:limit]


# ---------------- Pixabay API (Photos & Videos) ----------------
def search_pixabay(query: str, media_type: str = "all", limit: int = 15) -> list[dict[str, Any]]:
    """Search Pixabay for royalty-free stock photos and videos if PIXABAY_API_KEY is configured."""
    key = get_secret("PIXABAY_API_KEY")
    if not key:
        return []

    results: list[dict[str, Any]] = []

    # 1. Videos
    if media_type in ("all", "video"):
        try:
            url = f"https://pixabay.com/api/videos/?key={key}&q={urllib.parse.quote(query)}&per_page={limit}&orientation=horizontal"
            r = requests.get(url, timeout=10)
            if r.status_code == 200:
                for hit in r.json().get("hits", []):
                    vids = hit.get("videos", {})
                    chosen = vids.get("large") or vids.get("medium") or vids.get("small") or {}
                    if not chosen.get("url"):
                        continue
                    results.append({
                        "id": f"pixabay_v_{hit.get('id')}",
                        "title": hit.get("tags") or f"Pixabay Video: {query}",
                        "type": "video",
                        "source": "pixabay",
                        "thumbnail_url": hit.get("userImageURL") or chosen.get("thumbnail"),
                        "media_url": chosen.get("url"),
                        "width": chosen.get("width") or 1920,
                        "height": chosen.get("height") or 1080,
                        "duration": float(hit.get("duration") or 0.0),
                        "author": hit.get("user", "Pixabay Contributor"),
                        "license": "Pixabay Free License"
                    })
        except Exception as e:
            log.warning("Pixabay video search error: %s", e)

    # 2. Photos
    if media_type in ("all", "image"):
        try:
            url = f"https://pixabay.com/api/?key={key}&q={urllib.parse.quote(query)}&image_type=photo&per_page={limit}&orientation=horizontal"
            r = requests.get(url, timeout=10)
            if r.status_code == 200:
                for hit in r.json().get("hits", []):
                    results.append({
                        "id": f"pixabay_p_{hit.get('id')}",
                        "title": hit.get("tags") or f"Pixabay Photo: {query}",
                        "type": "image",
                        "source": "pixabay",
                        "thumbnail_url": hit.get("webformatURL"),
                        "media_url": hit.get("largeImageURL") or hit.get("webformatURL"),
                        "width": hit.get("imageWidth") or 1920,
                        "height": hit.get("imageHeight") or 1080,
                        "duration": None,
                        "author": hit.get("user", "Pixabay Photographer"),
                        "license": "Pixabay Free License"
                    })
        except Exception as e:
            log.warning("Pixabay photo search error: %s", e)

    return results[:limit]


# ---------------- Pinterest Public Pin Search (Optional Cookie for Signed-in Session) ----------------
_PINTEREST_BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
_PINTEREST_DEFAULT_APP_VERSION = "49a8d45"


def _normalize_pinterest_cookie(raw_cookie: str) -> str:
    """Accept either a full Cookie header string or a bare _pinterest_sess token."""
    cleaned = raw_cookie.strip()
    if cleaned.lower().startswith("cookie:"):
        cleaned = cleaned.split(":", 1)[1].strip()
    if cleaned and "=" not in cleaned:
        cleaned = f"_pinterest_sess={cleaned}"
    return cleaned


def search_pinterest(query: str, media_type: str = "all", limit: int = 15) -> list[dict[str, Any]]:
    """Search Pinterest pins for photos.

    Works without sign-in via Pinterest's public search resource endpoint.
    If ``PINTEREST_COOKIE`` is configured in settings/.env, attaches it so the
    request runs under the user's signed-in session (useful if unauthenticated
    requests are ever rate-limited or gated).
    """
    if media_type == "video":
        return []

    cleaned_query = query.strip()
    if not cleaned_query:
        return []

    encoded_query = urllib.parse.quote(cleaned_query)
    search_page_url = f"https://www.pinterest.com/search/pins/?q={encoded_query}"

    session = requests.Session()
    session.headers.update({
        "User-Agent": _PINTEREST_BROWSER_UA,
        "Accept-Language": "en-US,en;q=0.9",
    })

    cookie_header = _normalize_pinterest_cookie(get_secret("PINTEREST_COOKIE") or "")
    if cookie_header:
        session.headers["Cookie"] = cookie_header

    app_version = _PINTEREST_DEFAULT_APP_VERSION
    try:
        # Prime guest/session cookies & extract current appVersion from search page HTML
        r_init = session.get(search_page_url, timeout=12)
        if r_init.status_code == 200:
            m = re.search(r'"appVersion"\s*:\s*"([^"]+)"', r_init.text)
            if m:
                app_version = m.group(1)
    except Exception as e:
        log.debug("Pinterest session prime warning for '%s': %s", cleaned_query, e)

    page_size = min(max(limit * 2, 15), 50)
    params = {
        "source_url": f"/search/pins/?q={encoded_query}",
        "data": json.dumps(
            {"options": {"query": cleaned_query, "scope": "pins", "page_size": page_size}, "context": {}},
            ensure_ascii=False,
        ),
    }
    api_headers = {
        "Accept": "application/json, text/javascript, */*; q=0.01",
        "X-Requested-With": "XMLHttpRequest",
        "X-APP-VERSION": app_version,
        "X-Pinterest-AppState": "active",
        "X-Pinterest-PWS-Handler": "www/search/[scope].js",
        "Referer": search_page_url,
    }

    results: list[dict[str, Any]] = []
    seen_urls: set[str] = set()
    try:
        r = session.get(
            "https://www.pinterest.com/resource/BaseSearchResource/get/",
            params=params,
            headers=api_headers,
            timeout=15,
        )
        if r.status_code != 200:
            log.warning("Pinterest search returned HTTP %d for '%s'", r.status_code, cleaned_query)
            return []

        payload = r.json()
        raw_items = (
            payload.get("resource_response", {})
            .get("data", {})
            .get("results", [])
        )
        if not isinstance(raw_items, list):
            return []

        for pin in raw_items:
            if not isinstance(pin, dict) or pin.get("is_promoted"):
                continue
            images = pin.get("images")
            if not isinstance(images, dict) or not images:
                continue

            orig = images.get("orig") or images.get("736x") or images.get("564x") or images.get("474x")
            if not isinstance(orig, dict) or not orig.get("url"):
                continue
            media_url = str(orig["url"])
            if media_url in seen_urls:
                continue

            width = int(orig.get("width") or 0)
            height = int(orig.get("height") or 0)
            if width > 0 and height > 0 and (width < 320 or height < 240):
                continue

            thumb_obj = images.get("474x") or images.get("736x") or images.get("236x") or orig
            thumb_url = str(thumb_obj.get("url") or media_url) if isinstance(thumb_obj, dict) else media_url

            raw_title = pin.get("grid_title") or pin.get("title") or pin.get("description") or ""
            title = raw_title.strip() if isinstance(raw_title, str) and raw_title.strip() else f"Pinterest: {cleaned_query}"
            title = re.sub(r"\s+", " ", title)[:60]

            pinner = pin.get("pinner") if isinstance(pin.get("pinner"), dict) else {}
            author = str(pinner.get("full_name") or pinner.get("username") or "Pinterest").strip()[:40]

            pid = str(pin.get("id") or len(results))
            seen_urls.add(media_url)
            results.append({
                "id": f"pinterest_{pid}",
                "title": title,
                "type": "image",
                "source": "pinterest",
                "thumbnail_url": thumb_url,
                "media_url": media_url,
                "width": width or 1080,
                "height": height or 1080,
                "duration": None,
                "author": author or "Pinterest",
                "license": "Pinterest (Verify Rights)",
            })
            if len(results) >= limit:
                break
    except Exception as e:
        log.warning("Pinterest search failed for '%s': %s", cleaned_query, e)

    return results


# ---------------- Keyword Extraction & Fallback Helpers ----------------
def extract_stock_search_keywords(text: str) -> list[str]:
    """
    Extract high-precision search keywords from an AI prompt or visual description,
    ordered from specific subject phrases to broader fallback search terms.
    """
    if not text or not text.strip():
        return ["technology", "modern vehicle", "city skyline", "nature landscape"]

    # Keep the user's/native-language query intact.  This is a retrieval query,
    # not an image-model prompt: translating Chinese to English can change
    # names and historical terms enough to return unrelated media.
    cleaned = text.strip()

    # Strip camera angles, AI formatting boilerplate and diffusion jargon
    cleaned = re.sub(
        r"\b(16:9|widescreen|composition|high detail|cinematic|photorealistic|hyperrealistic|realistic|detailed|ultra|high quality|4k|8k|hd|sharp focus|film|photo of|rendering of|shot of|extreme close-up|close-up|wide shot|medium shot|bird's-eye view|macro view|blur effect|dramatic lighting|studio lighting|award winning|masterpiece|artstation|lines|glowing|radiating|emphasizing)\b",
        " ", cleaned, flags=re.IGNORECASE
    )

    stop_words = (
        r"\b(a|an|the|of|with|and|in|on|at|by|for|from|to|is|are|was|were|be|been|being|"
        r"showing|shown|shows|depicting|features|featuring|view|angle|"
        r"that|this|those|these|day|days|today|yesterday|time|times|moment|point|beginning|start|end|"
        r"what|which|who|whom|whose|when|where|why|how|whether|either|neither|"
        r"true|truly|real|really|actual|actually|another|other|each|every|some|any|all)\b"
    )
    candidates: list[str] = []

    # Chinese search indexes work best with the original phrase.  Preserve
    # CJK clauses before the English-token fallback below; never manufacture
    # an English query by translating the Chinese input.
    for clause in re.split(r"[,.;，。；：:\n]", cleaned):
        clause = clause.strip()
        if re.search(r"[\u4e00-\u9fff]", clause) and clause:
            candidates.append(clause[:80])

    # 1. First clause before punctuation (usually contains the main subject)
    first_clause = re.split(r"[,.;\n]", cleaned)[0].strip()
    words_first = [w for w in re.findall(r"[a-zA-Z]{3,}", re.sub(stop_words, " ", first_clause, flags=re.IGNORECASE))]
    if words_first:
        candidates.append(" ".join(words_first[:3]))
        if len(words_first) >= 2:
            candidates.append(" ".join(words_first[:2]))

    # 2. Key words across the whole prompt
    words_all = [w for w in re.findall(r"[a-zA-Z]{3,}", re.sub(stop_words, " ", cleaned, flags=re.IGNORECASE))]
    if words_all:
        kw3 = " ".join(words_all[:3])
        if kw3 not in candidates:
            candidates.append(kw3)
        if len(words_all) >= 4:
            kw_mid = " ".join(words_all[1:3])
            if kw_mid not in candidates:
                candidates.append(kw_mid)
        if words_all[0] not in candidates:
            candidates.append(words_all[0])

    # 3. High-availability fallback terms
    for fb in ["modern technology", "transportation vehicle", "clean energy", "city skyline", "nature landscape"]:
        if fb not in candidates:
            candidates.append(fb)

    # Deduplicate while preserving order
    return list(dict.fromkeys(c.strip() for c in candidates if c.strip()))


# ---------------- Unified Search Engine ----------------
def search_stock_media(query: str, media_type: str = "all", source: str = "auto", limit: int = 20) -> list[dict[str, Any]]:
    """
    Search online stock imagery & video clips across available sources.
    Source options: 'auto' | 'wikimedia' | 'pexels' | 'pixabay' | 'pinterest'
    Media types: 'all' | 'image' | 'video'
    """
    cleaned_query = query.strip()
    if not cleaned_query:
        return []

    # Retrieval must use the supplied language.  In particular, never
    # translate Chinese into English before querying Wikimedia/Pexels/Pixabay/Pinterest.

    def _execute_search(q: str) -> list[dict[str, Any]]:
        if source == "pexels":
            return search_pexels(q, media_type, limit)
        elif source == "pixabay":
            return search_pixabay(q, media_type, limit)
        elif source == "wikimedia":
            return search_wikimedia(q, media_type, limit)
        elif source == "pinterest":
            return search_pinterest(q, media_type, limit)

        # AUTO MODE: Check Pexels & Pixabay (if keys configured), then combine with Wikimedia Commons
        pexels_res = search_pexels(q, media_type, limit=limit // 2)
        pixabay_res = search_pixabay(q, media_type, limit=limit // 2)
        wiki_res = search_wikimedia(q, media_type, limit=limit)

        combined = []
        if media_type == "video":
            combined.extend(pexels_res + pixabay_res + wiki_res)
        else:
            combined.extend(pexels_res + wiki_res + pixabay_res)

        seen = set()
        unique_results = []
        for item in combined:
            if item["media_url"] not in seen:
                seen.add(item["media_url"])
                unique_results.append(item)
                if len(unique_results) >= limit:
                    break
        return unique_results

    # 1. Try search directly
    results = _execute_search(cleaned_query)
    if results:
        return results

    # 2. If long query or zero results, extract concise subject keywords and try sequentially
    candidate_queries = extract_stock_search_keywords(cleaned_query)
    for cand in candidate_queries:
        if cand.lower() == cleaned_query.lower():
            continue
        results = _execute_search(cand)
        if results:
            return results

    return []


# ---------------- Downloader & Formatter ----------------
def download_media_file(media_url: str, target_path: Path) -> Path:
    """Download a remote media URL into a local file with proper headers."""
    target_path.parent.mkdir(parents=True, exist_ok=True)
    headers = {
        "User-Agent": USER_AGENT,
        "Accept-Language": "zh-tw, zh-hant;q=0.9, en;q=0.8"
    }
    with requests.get(media_url, headers=headers, stream=True, timeout=60) as r:
        r.raise_for_status()
        with open(target_path, "wb") as f:
            for chunk in r.iter_content(chunk_size=128 * 1024):
                if chunk:
                    f.write(chunk)
    return target_path


def format_stock_image(
    input_path: Path,
    output_path: Path,
    target_w: int = 1920,
    target_h: int = 1080,
    auto_detect_orientation: bool = True,
) -> Path:
    """Detect if image is 9:16 or 16:9 and adjust the orientation automatically.

    Corrects EXIF camera orientation, detects 9:16 vertical portrait vs 16:9 widescreen,
    and automatically upscales low-resolution images (< 1280x720) to 1920x1080 via AI super-resolution.
    """
    from core.image_upscaler import is_image_low_resolution, upscale_image_to_1080p
    from core.image_utils import adjust_image_orientation

    is_low, w, h = is_image_low_resolution(input_path)
    if is_low and target_w >= 1280 and target_h >= 720 and not (auto_detect_orientation and h > w):
        # Automatically upscale low-resolution image to 1920x1080
        try:
            upscale_image_to_1080p(
                input_path,
                output_path,
                target_w=target_w,
                target_h=target_h,
                face_enhance=True,
                allow_blur_backdrop=True,
            )
            return output_path
        except Exception:
            pass

    target_aspect = "auto" if auto_detect_orientation else ("9:16" if target_h > target_w else "16:9")
    adjust_image_orientation(
        input_image=input_path,
        output_path=output_path,
        target_aspect_ratio=target_aspect,
        target_w=target_w,
        target_h=target_h,
        allow_blur_backdrop=True,
    )
    return output_path


def format_stock_video(input_path: Path, output_path: Path, target_w: int = 1920, target_h: int = 1080, fps: int = 30) -> Path:
    """Transcode a downloaded video clip into 16:9 1080p MP4 compatible with the rendering engine."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    vf = f"scale={target_w}:{target_h}:force_original_aspect_ratio=increase,crop={target_w}:{target_h},format=yuv420p"
    cmd = [
        "-i", str(input_path),
        "-vf", vf,
        "-r", str(fps),
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "20",
        "-an",
        str(output_path)
    ]
    run_ffmpeg(cmd)
    return output_path
