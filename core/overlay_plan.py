"""Scene-level visual roles chosen before image prompts are generated."""
from __future__ import annotations

import re

ROLES = ("narrative", "metric", "comparison", "evidence", "conclusion")
_METRIC = re.compile(r"\d[\d,.]*\s*(?:%|％|倍|億|萬|元|美元|秒|年|GB|GHz|Mbps|Gbps)", re.I)
_COMPARISON = re.compile(r"比較|對比|相較|差異|優缺點|vs\.?| versus |分工", re.I)
_EVIDENCE = re.compile(r"根據|報告|研究|資料顯示|文件|原始畫面|證據|來源")
_CONCLUSION = re.compile(r"結論|總結|因此|所以|換句話說|關鍵在於")


def recommend_overlay(scene) -> dict:
    narration = (scene.narration or "").strip()
    section = (scene.section or "").strip()
    if scene.is_presenter or scene.visual_type in ("talking_head", "talking_actor"):
        role = "narrative"
    elif _EVIDENCE.search(narration) or scene.media_source in ("youtube_snippet", "youtube_screenshot", "wikimedia", "upload"):
        role = "evidence"
    elif _COMPARISON.search(narration):
        role = "comparison"
    elif _METRIC.search(narration):
        role = "metric"
    elif _CONCLUSION.search(narration) or _CONCLUSION.search(section):
        role = "conclusion"
    else:
        role = "narrative"
    title = re.split(r"[，。！？；;\n]", narration)[0].strip()[:28]
    return {"version": 1, "recommended": role, "selected": role, "title": title,
            "reason": "依旁白功能建議；請在產生影像提示詞前確認。"}
