from __future__ import annotations

import json
import re
from pathlib import Path


_DIGITS = "零一二三四五六七八九"


def _under_10000(value: int) -> str:
    if value == 0:
        return _DIGITS[0]
    units = ("", "十", "百", "千")
    out, zero_pending = [], False
    for pos in range(3, -1, -1):
        digit = value // (10 ** pos) % 10
        if digit:
            if zero_pending and out:
                out.append("零")
            if not (pos == 1 and digit == 1 and not out):
                out.append("兩" if digit == 2 and pos >= 2 else _DIGITS[digit])
            out.append(units[pos])
            zero_pending = False
        elif out and value % (10 ** pos) and pos:
            zero_pending = True
    return "".join(out)


def _number_to_zh(value: int) -> str:
    if value < 10000:
        return _under_10000(value)
    if value < 100000000:
        high, low = divmod(value, 10000)
        return _under_10000(high) + "萬" + (("零" if low < 1000 else "") + _under_10000(low) if low else "")
    high, low = divmod(value, 100000000)
    return _number_to_zh(high) + "億" + (("零" if low < 10000000 else "") + _number_to_zh(low) if low else "")


def _number(match: re.Match[str]) -> str:
    raw, suffix = match.group(1).replace(",", ""), match.group(2) or ""
    if "." in raw:
        whole, decimal = raw.split(".", 1)
        spoken = _number_to_zh(int(whole)) + "點" + "".join(_DIGITS[int(d)] for d in decimal)
    else:
        spoken = _number_to_zh(int(raw))
    if suffix == "%":
        return "百分之" + spoken
    if suffix and suffix in "萬億兆":
        return spoken + suffix
    return spoken


def normalize(text: str, pronunciation_map: dict[str, str] | None = None) -> str:
    text = re.sub(r"(?<![A-Za-z])([A-Z]{2,})(?![A-Za-z])", lambda m: " ".join(m.group(1)), text)
    text = re.sub(r"(?<=[\u3400-\u9fff])([A-Za-z][A-Za-z0-9.+#-]*)(?=[\u3400-\u9fff])", r" \1 ", text)
    text = re.sub(r"([A-Za-z])(?=[\u3400-\u9fff])", r"\1 ", text)
    text = re.sub(r"(?<!\d)(\d[\d,]*(?:\.\d+)?)(%|[萬億兆])?", _number, text)
    for source, replacement in sorted((pronunciation_map or {}).items(), key=lambda item: -len(item[0])):
        if source:
            text = text.replace(source, replacement)
    return re.sub(r"[ \t]+", " ", text).strip()


def load_pronunciation_map(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in data.items()):
        raise ValueError(f"Pronunciation map must be a JSON string-to-string object: {path}")
    return data
