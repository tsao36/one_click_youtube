"""Small text normalizations shared by narration writing and TTS input."""
from __future__ import annotations

import re


def normalize_spoken_narration(text: str) -> str:
    """Replace ambiguous Chinese zero forms and remove decorative title punctuation."""
    if not text:
        return text
    if not re.search(r"[\u4e00-\u9fff]", text):
        return text.replace("〇", "零")
    text = text.replace("二〇〇〇年代", "兩千年代").replace("二〇〇〇年", "兩千年")
    text = re.sub(r"(?<![一二三四五六七八九])([一二三四五六七八九])〇年代", r"\1十年代", text)
    text = text.replace("〇", "零")
    text = re.sub(r"[《》「」『』“”‘’\"'（）()【】]", "", text)
    return re.sub(r"[：:]", " ", text)


def normalize_script_narration(script: dict) -> dict:
    """Normalize spoken text in common Stage 2 and scene script structures."""
    for section in script.get("sections", []):
        if not isinstance(section, dict):
            continue
        for field in ("text", "dialogue", "narration"):
            if isinstance(section.get(field), str):
                section[field] = normalize_spoken_narration(section[field])
    for field in ("scenes", "shots", "segments"):
        for item in script.get(field, []):
            if isinstance(item, dict) and isinstance(item.get("narration"), str):
                item["narration"] = normalize_spoken_narration(item["narration"])
    for field in ("final_script", "script"):
        nested = script.get(field)
        if isinstance(nested, dict):
            normalize_script_narration(nested)
    return script
