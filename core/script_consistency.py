"""Deterministic cross-scene numerical & casualty consistency checks.

Catches self-contradictions BEFORE video rendering — such as claiming a 20,000-man
force was "全殲 / 幾乎全數覆沒" in one scene while reporting "折損約2500至3000人"
in another, or quoting wildly different casualty counts for the same entity.

Pure Python stdlib (zero external dependencies).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

# Match Arabic/Chinese numbers with optional 萬/千/百/k/m multipliers.
_CN_DIGITS = {"零": 0, "〇": 0, "一": 1, "二": 2, "兩": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
_NUM_TOKEN_RE = re.compile(
    r"(?P<val>(?:\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?|[一二兩两三四五六七八九]))"
    r"\s*(?P<unit>萬|千|百|k|K|m|M)?"
    r"(?:\s*(?P<tail_val>\d{1,4})(?:\s*(?P<tail_unit>千|百))?)?"
)

_SENTENCE_SPLIT_RE = re.compile(r"[。！？!?;\n]+")

_WIPEOUT_PHRASE_RE = re.compile(
    r"(?:幾乎全數覆沒|全數覆沒|全軍覆沒|幾乎全滅|全數陣亡|全數殲滅|盡數殲滅|悉數殲滅|全數被殲|無一生還|全殲|全滅"
    r"|almost\s+completely\s+wiped\s+out|entire\s+force\s+wiped\s+out|completely\s+wiped\s+out|totally\s+annihilated)",
    re.IGNORECASE,
)

# Force count in the same sentence as a wipeout phrase (e.g., "2萬精銳", "2萬中入奇襲軍", "20,000 troops").
_FORCE_NUM_RE = re.compile(
    r"(?P<num>(?:\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?|[一二兩两三四五六七八九])\s*(?:萬|千|百|k|K|m|M)?(?:\s*\d{1,4})?)"
    r"\s*(?:名|位|人|餘人|多名)?\s*(?:[\u4e00-\u9fff]{0,6}(?:軍|精銳|奇襲軍|先鋒|部隊|兵力|主力|大軍|兵|人)|troops|soldiers|men)?",
    re.IGNORECASE,
)

# Explicit casualty/loss claim with optional range (takes upper bound for range like "2500至3000人").
_CASUALTY_ZH_RE = re.compile(
    r"(?:(?P<entity>[\u4e00-\u9fff]{2,6}(?:聯軍|奇襲軍|主力|兵團|軍|師))\s*)?"
    r"(?P<verb>折損|僅損|損失|陣亡|傷亡|死傷|戰死|喪生)"
    r"\s*(?:約|將近|近|大約|超過|不到|至少|高達)?\s*"
    r"(?P<lo>(?:\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?|[一二兩两三四五六七八九])\s*(?:萬|千|百)?(?:\s*\d{1,4})?)"
    r"(?:\s*(?:至|到|~|～|-|–|—)\s*(?P<hi>(?:\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?|[一二兩两三四五六七八九])\s*(?:萬|千|百)?(?:\s*\d{1,4})?))?"
    r"\s*(?:名|位|餘人|多人|人)"
)

_CASUALTY_EN_RE = re.compile(
    r"(?:(?P<entity>[A-Za-z][A-Za-z\s]{1,20}(?:army|force|corps|division))\s+)?"
    r"(?P<verb>casualties|killed|lost|dead)"
    r"\s*(?:about|around|roughly|nearly|approx\.?)?\s*"
    r"(?P<lo>(?:\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s*(?:k|K|m|M)?)"
    r"(?:\s*(?:to|-|–|—)\s*(?P<hi>(?:\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s*(?:k|K|m|M)?))?",
    re.IGNORECASE,
)

_UNIT_MULT = {
    "萬": 10000.0,
    "千": 1000.0,
    "百": 100.0,
    "k": 1000.0,
    "K": 1000.0,
    "m": 1000000.0,
    "M": 1000000.0,
}

# Stopword prefixes that shouldn't merge into entity names (e.g. "震驚全日本羽柴軍").
_ENTITY_STOP_PREFIXES = ("但", "而", "卻", "然而", "與此同時", "其中", "當", "這", "那", "在", "被", "讓", "令", "使", "和", "與", "及", "與其", "於是", "接著", "隨後", "最終", "結果", "相比", "同時", "此外", "而且", "如果", "若", "則", "：")


def parse_cn_or_arabic_number(raw: str) -> float | None:
    """Parse Arabic, Chinese-unit (e.g. '2萬', '1萬5000', '兩萬'), or English-suffix numbers."""
    if not raw:
        return None
    cleaned = str(raw).strip().replace(",", "").replace(" ", "")
    if not cleaned:
        return None
    m = _NUM_TOKEN_RE.fullmatch(cleaned)
    if not m:
        m = _NUM_TOKEN_RE.search(cleaned)
        if not m:
            return None
    val_s = m.group("val")
    if val_s in _CN_DIGITS:
        base = float(_CN_DIGITS[val_s])
    else:
        try:
            base = float(val_s)
        except ValueError:
            return None
    unit = m.group("unit")
    total = base * _UNIT_MULT[unit] if unit else base
    tail_s = m.group("tail_val")
    if tail_s and unit == "萬":
        tail_val = float(tail_s)
        tail_unit = m.group("tail_unit")
        if tail_unit:
            tail_val *= _UNIT_MULT[tail_unit]
        elif tail_val < 10:
            # e.g. "1萬5" shorthand means 15,000
            tail_val *= 1000.0
        total += tail_val
    return total


# Match canonical army/entity names cleanly right before the casualty verb.
_CANONICAL_ENTITY_RE = re.compile(r"([\u4e00-\u9fff]{2}(?:聯軍|奇襲軍|主力|兵團|軍|師))$")


def _clean_entity_name(raw: str | None) -> str:
    if not raw:
        return ""
    name = raw.strip()
    changed = True
    while changed and name:
        changed = False
        for pref in _ENTITY_STOP_PREFIXES:
            if name.startswith(pref) and len(name) > len(pref) + 1:
                name = name[len(pref):].strip()
                changed = True
    # Prefer the compact trailing army name (e.g. "這一戰羽柴軍" -> "羽柴軍", "史料統計羽柴軍" -> "羽柴軍")
    cm = _CANONICAL_ENTITY_RE.search(name)
    if cm:
        return cm.group(1)
    return name


def _format_num(n: float) -> str:
    if abs(n - round(n)) < 1e-6:
        return f"{int(round(n)):,}"
    return f"{n:,.1f}"


def audit_script_consistency(segments: list[dict[str, Any]]) -> dict[str, Any]:
    """Audit ordered script/narration segments for numerical & casualty contradictions."""
    wipeout_claims: list[dict[str, Any]] = []
    casualty_claims: list[dict[str, Any]] = []

    for idx, seg in enumerate(segments or []):
        text = str(seg.get("text") or "").strip()
        if not text:
            continue
        seg_id = str(seg.get("id") or f"seg_{idx + 1}")
        label = str(seg.get("label") or seg_id)
        ts = seg.get("timestamp_seconds")

        for sent in _SENTENCE_SPLIT_RE.split(text):
            sent = sent.strip()
            if not sent:
                continue

            # Collect force counts paired with absolute total-wipeout phrasing.
            wm = _WIPEOUT_PHRASE_RE.search(sent)
            if wm:
                candidates: list[float] = []
                for fm in _FORCE_NUM_RE.finditer(sent):
                    # Ignore dates/years immediately followed by 年/月/日/世紀.
                    after = sent[fm.end():fm.end() + 2]
                    if after.startswith(("年", "月", "日", "點", "時", "分", "秒", "倍", "比", "%", "％", "公", "天", "週", "個")):
                        continue
                    val = parse_cn_or_arabic_number(fm.group("num"))
                    if val is not None and val >= 500:
                        candidates.append(val)
                if candidates:
                    wipeout_claims.append({
                        "seg_id": seg_id,
                        "label": label,
                        "timestamp_seconds": ts,
                        "phrase": wm.group(0),
                        "force_count": max(candidates),
                        "sentence": sent,
                    })

            # Collect explicit casualty figures (Chinese & English).
            for cm in _CASUALTY_ZH_RE.finditer(sent):
                lo = parse_cn_or_arabic_number(cm.group("lo"))
                hi = parse_cn_or_arabic_number(cm.group("hi")) if cm.group("hi") else lo
                val = max(x for x in (lo, hi) if x is not None) if (lo is not None or hi is not None) else None
                if val is not None and val > 0:
                    casualty_claims.append({
                        "seg_id": seg_id,
                        "label": label,
                        "timestamp_seconds": ts,
                        "entity": _clean_entity_name(cm.group("entity")),
                        "verb": cm.group("verb"),
                        "count": val,
                        "raw": cm.group(0).strip(),
                        "sentence": sent,
                    })
            for cm in _CASUALTY_EN_RE.finditer(sent):
                lo = parse_cn_or_arabic_number(cm.group("lo"))
                hi = parse_cn_or_arabic_number(cm.group("hi")) if cm.group("hi") else lo
                val = max(x for x in (lo, hi) if x is not None) if (lo is not None or hi is not None) else None
                if val is not None and val > 0:
                    casualty_claims.append({
                        "seg_id": seg_id,
                        "label": label,
                        "timestamp_seconds": ts,
                        "entity": _clean_entity_name(cm.group("entity")).lower(),
                        "verb": cm.group("verb"),
                        "count": val,
                        "raw": cm.group(0).strip(),
                        "sentence": sent,
                    })

    contradictions: list[dict[str, Any]] = []

    # Rule A: absolute wipeout wording vs much smaller explicit casualty count.
    if wipeout_claims and casualty_claims:
        max_cas = max(casualty_claims, key=lambda c: c["count"])
        for wc in wipeout_claims:
            if max_cas["count"] < 0.65 * wc["force_count"]:
                ratio_pct = (max_cas["count"] / wc["force_count"]) * 100.0
                contradictions.append({
                    "code": "annihilation_vs_casualties",
                    "severity": "critical",
                    "segment_id": wc["seg_id"],
                    "label": wc["label"],
                    "timestamp_seconds": wc["timestamp_seconds"],
                    "conflicting_segment_id": max_cas["seg_id"],
                    "conflicting_label": max_cas["label"],
                    "force_count": wc["force_count"],
                    "casualty_count": max_cas["count"],
                    "message": (
                        f"[{wc['label']}] 使用「{wc['phrase']}」形容 {_format_num(wc['force_count'])} 人部隊，"
                        f"但 [{max_cas['label']}] 明確記載最大折損僅 {_format_num(max_cas['count'])} 人（約 {ratio_pct:.1f}%），前後自相矛盾。"
                    ),
                    "suggestion": "改用「慘敗擊潰／徹底崩潰瓦解」描述部隊潰散，或核對並統一實際傷亡數字。",
                    "sentence": wc["sentence"],
                    "conflicting_sentence": max_cas["sentence"],
                })

    # Rule B: same named entity with conflicting explicit casualty counts (>= 2.5x gap).
    by_entity: dict[str, list[dict[str, Any]]] = {}
    for cc in casualty_claims:
        if cc["entity"]:
            by_entity.setdefault(cc["entity"], []).append(cc)
    for entity, items in by_entity.items():
        if len(items) < 2:
            continue
        low_item = min(items, key=lambda c: c["count"])
        high_item = max(items, key=lambda c: c["count"])
        if low_item["count"] > 0 and (high_item["count"] / low_item["count"]) >= 2.5:
            contradictions.append({
                "code": "conflicting_casualty_figure",
                "severity": "critical",
                "segment_id": high_item["seg_id"],
                "label": high_item["label"],
                "timestamp_seconds": high_item["timestamp_seconds"],
                "conflicting_segment_id": low_item["seg_id"],
                "conflicting_label": low_item["label"],
                "entity": entity,
                "high_count": high_item["count"],
                "low_count": low_item["count"],
                "message": (
                    f"同一部隊「{entity}」在 [{high_item['label']}] 稱折損 {_format_num(high_item['count'])} 人，"
                    f"在 [{low_item['label']}] 卻稱折損 {_format_num(low_item['count'])} 人（相差 "
                    f"{high_item['count'] / low_item['count']:.1f} 倍）。"
                ),
                "suggestion": "統一同一部隊在不同章節的傷亡數字，或明確區分總兵力與實際折損人數。",
                "sentence": high_item["sentence"],
                "conflicting_sentence": low_item["sentence"],
            })

    passed = len(contradictions) == 0
    checks = [
        {
            "title": "Cross-scene casualty & number consistency",
            "status": "pass" if passed else "fail",
            "detail": (
                "No self-contradicting wipeout or casualty figures detected."
                if passed
                else f"Detected {len(contradictions)} numerical/casualty contradiction(s)."
            ),
        }
    ]
    findings = [
        {
            "title": f"腳本數據前後矛盾：{c['label']}",
            "severity": "critical",
            "detail": f"{c['message']} 建議：{c['suggestion']}",
            "timestamp_seconds": c.get("timestamp_seconds"),
            "category": "script_quality",
        }
        for c in contradictions
    ]
    return {
        "passed": passed,
        "status": "pass" if passed else "fail",
        "contradictions": contradictions,
        "checks": checks,
        "findings": findings,
    }


def _segments_from_project(project: Any) -> list[dict[str, Any]]:
    """Extract ordered narration segments from explainer timeline, scenes, or script.json."""
    # 1. Explainer audio/timeline.json beats (most granular & timestamp-accurate)
    try:
        tl_path = project.path("audio", "timeline.json")
        if tl_path.exists():
            tl = json.loads(tl_path.read_text(encoding="utf-8"))
            beats = tl.get("beats") or []
            if beats:
                return [
                    {
                        "id": str(b.get("id") or f"b{i + 1}"),
                        "label": str(b.get("id") or f"b{i + 1}"),
                        "text": str(b.get("text") or ""),
                        "timestamp_seconds": float(b.get("start")) if b.get("start") is not None else None,
                    }
                    for i, b in enumerate(beats)
                ]
    except Exception:
        pass

    # 2. Project scenes
    scenes = getattr(project, "scenes", None) or []
    if scenes:
        segs = []
        t = 0.0
        for sc in scenes:
            sid = getattr(sc, "scene_id", 0)
            nar = str(getattr(sc, "narration", "") or "")
            segs.append({
                "id": f"scene_{sid}",
                "label": f"Scene #{sid}",
                "text": nar,
                "timestamp_seconds": round(t, 1),
            })
            t += max(0.5, float(getattr(sc, "audio_duration", 0) or getattr(sc, "duration", 0) or 4.0))
        return segs

    # 3. Fallback to scenes/scenes.json
    try:
        sc_path = project.path("scenes", "scenes.json")
        if sc_path.exists():
            raw = json.loads(sc_path.read_text(encoding="utf-8"))
            items = raw if isinstance(raw, list) else (raw.get("scenes") or [])
            if items:
                return [
                    {
                        "id": f"scene_{it.get('scene_id', i + 1)}",
                        "label": f"Scene #{it.get('scene_id', i + 1)}",
                        "text": str(it.get("narration") or ""),
                        "timestamp_seconds": None,
                    }
                    for i, it in enumerate(items)
                ]
    except Exception:
        pass

    # 4. Fallback to script/script.json sections
    try:
        scr_path = project.path("script", "script.json")
        if scr_path.exists():
            scr = json.loads(scr_path.read_text(encoding="utf-8"))
            sections = scr.get("sections") or []
            return [
                {
                    "id": str(sec.get("name") or f"sec_{i + 1}"),
                    "label": str(sec.get("name") or f"Section {i + 1}"),
                    "text": str(sec.get("text") or ""),
                    "timestamp_seconds": None,
                }
                for i, sec in enumerate(sections)
            ]
    except Exception:
        pass

    return []


def audit_project_script_consistency(project: Any) -> dict[str, Any]:
    """Run ``audit_script_consistency`` on the best available narration source for ``project``."""
    segments = _segments_from_project(project)
    return audit_script_consistency(segments)
