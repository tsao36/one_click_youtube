"""AI helpers for focused scene photo search and visual relevance checks."""
from __future__ import annotations

from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlparse

import re
import requests


def search_scene_photo_pages(
    query: str,
    narration: str,
    visual_description: str,
    topic: str = "",
    limit: int = 8,
) -> list[dict[str, Any]]:
    """Use Gemini's grounded web search to discover sources, without a fixed photo provider."""
    from providers.llm.base import extract_json
    from core.real_asset_pipeline import _gemini

    prompt = (
        "Search the web for real online photographs that directly depict the documentary scene. "
        "Search broadly across the web; do not restrict results to any named image provider or domain. "
        "The narration's named subject is the priority; location words are context only. "
        "Prefer historically relevant, clearly identified pages that contain an actual photograph. "
        "Return JSON only: {\"sources\":[{\"url\":\"exact source page URL\",\"title\":\"page title\","
        "\"why_relevant\":\"short reason\"}]}. Include up to " + str(limit) + " sources. "
        "Only use URLs found through this web search; do not invent URLs.\n"
        f"Search query: {query}\nDocumentary topic: {topic}\nNarration: {narration}\n"
        f"Scene description: {visual_description}"
    )
    system = (
        "Use grounded Google Search to find current web pages. Do not limit results to a particular photo site. "
        "Return concise JSON, and include only source pages you actually found in search results."
    )
    g = _gemini()
    body = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "tools": [{"google_search": {}}],
        "systemInstruction": {"parts": [{"text": system}]},
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 8192, "responseMimeType": "application/json"},
    }
    data = g._call(body)
    text = g._text(data)
    g._record_tokens(data, prompt, text, grounded_search=True)
    parsed = extract_json(text)
    # Gemini may wrap JSON in a one-item array when grounded search is enabled.
    if isinstance(parsed, list) and len(parsed) == 1 and isinstance(parsed[0], dict):
        parsed = parsed[0]
    rows = parsed.get("sources", []) if isinstance(parsed, dict) else []
    grounded = {}
    for chunk in (data.get("candidates", [{}])[0].get("groundingMetadata", {}) or {}).get("groundingChunks", []):
        web = chunk.get("web") or {}
        uri = web.get("uri")
        if uri:
            grounded[uri] = str(web.get("title") or "")
    results = []
    seen = set()
    for row in rows:
        if not isinstance(row, dict):
            continue
        url = str(row.get("url") or "").strip()
        parsed_url = urlparse(url)
        is_grounding_redirect = (
            parsed_url.scheme == "https"
            and parsed_url.hostname == "vertexaisearch.cloud.google.com"
            and parsed_url.path.startswith("/grounding-api-redirect/")
        )
        if (url not in grounded and not is_grounding_redirect) or url in seen or parsed_url.scheme != "https":
            continue
        seen.add(url)
        results.append({
            "source": "grounded_web_search",
            "title": str(row.get("title") or grounded[url])[:240],
            "page_url": url,
            "why_relevant": str(row.get("why_relevant") or "")[:500],
            "query": query,
        })
        if len(results) >= limit:
            break
    return results


def resolve_scene_photo_urls(pages: list[dict[str, Any]], timeout: int = 15) -> list[dict[str, Any]]:
    """Read actual image URLs from grounded pages' HTML metadata; never trust model-invented media URLs."""
    found = []
    headers = {"User-Agent": "Mozilla/5.0 (compatible; DocumentaryStudio/1.0)"}
    for page in pages:
        try:
            response = requests.get(page["page_url"], headers=headers, timeout=timeout)
            response.raise_for_status()
            content_type = response.headers.get("content-type", "").lower()
            if content_type.startswith("image/"):
                image_urls = [response.url]
            else:
                html = response.text[:2_000_000]
                image_urls = []
                # Extract Open Graph / Twitter preview images from the real page HTML.
                for tag in re.findall(r"<meta\b[^>]*>", html, flags=re.I):
                    prop = re.search(r"(?:property|name)=[\"'](?:og:image|og:image:url|twitter:image)[\"']", tag, flags=re.I)
                    content = re.search(r"content=[\"']([^\"']+)[\"']", tag, flags=re.I)
                    if prop and content:
                        image_urls.append(urljoin(response.url, content.group(1)))
                # Schema.org image fields are a useful fallback for publisher pages.
                image_urls.extend(urljoin(response.url, u) for u in re.findall(r"[\"']image[\"']\s*:\s*[\"'](https?://[^\"']+|/[^\"']+)[\"']", html, flags=re.I))
            for image_url in dict.fromkeys(image_urls):
                if urlparse(image_url).scheme == "https":
                    found.append({
                        **page, "media_url": image_url, "thumbnail_url": image_url,
                        "source_url": page["page_url"], "license": "Unknown; check source page terms",
                    })
                    break
        except Exception:
            continue
    return found


def search_reference_photos(query, narration, description, topic):
    """Search Commons for several concrete subjects from one documentary beat."""
    from core.real_asset_pipeline import _gemini_json
    from providers.stock_client import search_wikimedia

    prompt = (
        "Plan three short Wikimedia Commons photo searches for this narration. "
        "Search for the named entity, a specific storefront or artifact, and a native-language "
        "name or historical brand alias. Include the branch when relevant. "
        "Use words likely to occur in file titles. Avoid isolated place names. "
        "Return a JSON object with a queries array of strings.\n"
        f"Topic: {topic}\nNarration: {narration}\nSubject: {query}\nVisual: {description}"
    )
    plan = _gemini_json([{"text": prompt}])
    variants = plan.get("queries") if isinstance(plan, dict) else []
    queries = [query]
    if isinstance(variants, list):
        queries.extend(q.strip() for q in variants[:3] if isinstance(q, str) and q.strip())
    groups = [search_wikimedia(q, media_type="image", limit=4) for q in dict.fromkeys(queries)]
    # Interleave the searches so each subject can reach visual review.
    return [group[i] for i in range(4) for group in groups if i < len(group)]


def refine_scene_search_keyword(
    narration: str,
    visual_description: str,
    existing_keyword: str,
    topic: str = "",
) -> str:
    """Return a concise query led by the scene's named subject, not nearby geography."""
    from core.real_asset_pipeline import _gemini_json

    prompt = (
        "Identify the central searchable subject for a web-image search from the scene below. "
        "Use the spoken narration to identify the main named subject: a company, store, brand, "
        "product, person, or event. Put that subject first. Add only useful country and era terms. "
        "Treat a nearby city, station, or district as secondary context; never let it replace the "
        "named subject. If the narration mentions a store founded in Shinjuku, search for the store, "
        "not Shinjuku Station. Use the visual description to identify the concrete subject and era. "
        "Return JSON only with these fields: {\"subject\":\"named company/store/product/event or central concrete subject\","
        "\"country\":\"country if known, else empty\",\"era\":\"period/year if supported, else empty\"}. "
        "Do not include a nearby city, station, or district in any field. The existing keyword is only a hint.\n"
        f"Documentary topic: {topic}\n"
        f"Narration: {narration}\n"
        f"Scene visual description: {visual_description}\n"
        f"Existing search keyword: {existing_keyword}"
    )
    result = _gemini_json([{"text": prompt}], max_tokens=8192)
    if not isinstance(result, dict):
        return existing_keyword.strip()
    subject = str(result.get("subject", "")).strip().strip('"')
    if not subject:
        return existing_keyword.strip()
    query = " ".join(str(result.get(key, "")).strip().strip('"') for key in ("subject", "country", "era") if result.get(key))
    query = " ".join(query.split())
    if not query or len(query) > 120:
        return existing_keyword.strip()
    return query


def verify_scene_photo_candidates(
    candidates: list[dict[str, Any]],
    narration: str,
    visual_description: str,
    topic: str = "",
    minimum_score: int = 8,
) -> list[dict[str, Any]]:
    """Ask Gemini vision which downloaded candidate photos directly depict a scene."""
    if not candidates:
        return []

    from core.real_asset_pipeline import _gemini_json, _jpeg_b64

    parts: list[dict[str, Any]] = [{"text": (
        "Visually verify candidate photos for a documentary scene. Judge the image itself; the "
        "filename or title is not proof that its subject is present. The photo must directly show "
        "the scene's main subject and requested setting. A photo of a nearby city, station, street, "
        "or era does not match a named store, company, product, or event unless the described "
        "subject is visibly there. Reject generic contextual photos. Return a JSON array with one "
        "object for every numbered candidate: {\"index\":int,\"direct_match\":bool,\"score\":0-10,"
        "\"visible_subject\":\"brief description of what is actually visible\",\"reason\":\"brief reason\"}. "
        f"Only mark direct_match=true when the central scene subject is visibly supported; score must be at least {minimum_score}.\n"
        f"Documentary topic: {topic}\nNarration: {narration}\n"
        f"Required scene description: {visual_description}"
    )}]
    for index, candidate in enumerate(candidates):
        parts.append({"text": f"Candidate {index}: title={candidate.get('title', '')}; source={candidate.get('source', '')}"})
        parts.append({"inline_data": {
            "mime_type": "image/jpeg",
            "data": _jpeg_b64(Path(candidate["path"]), edge=640),
        }})

    result = _gemini_json(parts, max_tokens=8192)
    rows = result if isinstance(result, list) else result.get("results", []) if isinstance(result, dict) else []
    verified: list[dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        try:
            index = int(row.get("index", -1))
            score = max(0, min(10, int(row.get("score", 0))))
        except (TypeError, ValueError):
            continue
        if index < 0 or index >= len(candidates):
            continue
        verified.append({
            "index": index,
            "direct_match": row.get("direct_match") is True and score >= minimum_score,
            "score": score,
            "visible_subject": str(row.get("visible_subject", ""))[:240],
            "reason": str(row.get("reason", ""))[:500],
        })
    return verified
