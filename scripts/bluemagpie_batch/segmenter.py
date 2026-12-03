from __future__ import annotations

import re
from pathlib import Path


_SENTENCE_END = re.compile(r"(?<=[。！？!?])")


def paragraphs_from_file(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8-sig")
    paragraphs = []
    for block in re.split(r"\n\s*\n", text):
        lines = [re.sub(r"^\s{0,3}(?:#{1,6}\s+|[-*+]\s+|\d+[.)]\s+)", "", line).strip() for line in block.splitlines()]
        value = "".join(line for line in lines if line)
        if value:
            paragraphs.append(value)
    return paragraphs


def sentences(paragraph: str) -> list[str]:
    return [part.strip() for part in _SENTENCE_END.split(paragraph) if part.strip()]
