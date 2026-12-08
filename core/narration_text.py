"""Small text normalizations shared by narration writing and TTS input."""
from __future__ import annotations

import re


# Editorial ranges often arrive from pasted scripts in several formats, for example
# `[00:00 - 00:35] Hook`, `[00 00–00 35]`, or `00:00-00:35 Introduction`.
_TIME_TOKEN = r"\d{1,2}(?:\s*[:.]\s*\d{1,2}|\s+\d{2})(?:(?:\s*[:.]\s*|\s+)\d{2})?"
_SECTION_LABEL = (
    r"(?:hook|intro|introduction|background|body|conclusion|outro|summary|"
    r"開場鉤子|開場引言|開場|背景導引|背景介紹|前言|核心觀點探討|總結啟發|總結與展望|總結|結尾|尾聲)"
)
_NARRATION_TIMING_HEADER_RE = re.compile(
    rf"(?im)^[ \t]*(?:"
    rf"\[?[ \t]*{_TIME_TOKEN}[ \t]*[-–—][ \t]*{_TIME_TOKEN}[ \t]*\]?"
    rf"|\[[ \t]*\d{{1,2}}\s+\d{{2}}\s+\d{{1,2}}\s+\d{{2}}[ \t]*\])"
    rf"[ \t]*(?:{_SECTION_LABEL}[ \t]*[:：|｜-]?[ \t]*)?"
)

# Structural script/beat markers that occasionally leak into scene narration from LLM outlines,
# e.g. `Act 1 Milestone`, `Act 2:`, `Milestone 1 -`, `[Scene 3]`, `Chapter 2 |`.
_EDITORIAL_STRUCTURAL_HEADER_RE = re.compile(
    r"(?im)^[ \t]*(?:"
    r"\[?[ \t]*(?:act|milestone|beat|scene|chapter|part|segment)[ \t]+\d+"
    r"(?:[ \t]+(?:milestone|beat|hook|intro|outro|climax|turning[ \t]+point|summary|conclusion))?"
    r"[ \t]*\]?"
    r"|\[[ \t]*(?:hook|intro|introduction|outro|conclusion|milestone)[ \t]*\]"
    r")[ \t]*(?:[:：|｜\-–—][ \t]*|[ \t]+(?=\S))"
)


def strip_narration_timing_headers(text: str) -> str:
    """Remove line-leading editorial time ranges and structural section/milestone labels."""
    if not text:
        return text
    cleaned = _NARRATION_TIMING_HEADER_RE.sub("", text)
    # Strip repeatedly in case a line has both a timing range and an editorial label.
    prev = None
    while prev != cleaned:
        prev = cleaned
        cleaned = _EDITORIAL_STRUCTURAL_HEADER_RE.sub("", cleaned)
    return cleaned.strip()


def is_editorial_only_narration_change(previous: str | None, current: str | None) -> bool:
    """Return True when a change only removes an editorial timing/section header."""
    previous = previous or ""
    current = current or ""
    return previous != current and strip_narration_timing_headers(previous) == normalize_spoken_narration(current)


def normalize_spoken_narration(text: str) -> str:
    """Clean editorial headers, then normalize spoken text for narration and TTS."""
    if not text:
        return text
    text = strip_narration_timing_headers(text)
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
