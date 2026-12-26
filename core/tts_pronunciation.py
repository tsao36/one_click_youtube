"""TTS-only spoken pronunciation normalization backed by config/tts_pronunciation.json.

Applies overrides strictly to text sent into TTS engines so visible captions,
scripts, and subtitles continue showing compact standard notation (e.g. `2.4 GHz`).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from core.config import ROOT

DEFAULT_CONFIG_PATH = ROOT / "config" / "tts_pronunciation.json"

_BUILTIN_UNITS: dict[str, str] = {
    "THz": "terahertz",
    "GHz": "gigahertz",
    "MHz": "megahertz",
    "kHz": "kilohertz",
    "KHz": "kilohertz",
    "Hz": "hertz",
}

_CACHE: dict[Path, tuple[int | None, dict[str, str], re.Pattern[str] | None]] = {}


def _build_pattern(rules: dict[str, str]) -> re.Pattern[str] | None:
    if not rules:
        return None
    ordered = sorted(rules.keys(), key=len, reverse=True)
    alt = "|".join(re.escape(k) for k in ordered)
    return re.compile(rf"(?<![A-Za-z])(?:{alt})(?![A-Za-z])")


def load_pronunciation_rules(config_path: Path | None = None) -> dict[str, str]:
    """Load merged TTS pronunciation rules (units + custom_replacements), cached by mtime."""
    path = Path(config_path) if config_path else DEFAULT_CONFIG_PATH
    try:
        stamp: int | None = path.stat().st_mtime_ns
    except OSError:
        stamp = None

    cached = _CACHE.get(path)
    if cached is not None and cached[0] == stamp:
        return dict(cached[1])

    rules: dict[str, str] = dict(_BUILTIN_UNITS)
    if stamp is not None:
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                for section in ("units", "custom_replacements"):
                    block = raw.get(section)
                    if isinstance(block, dict):
                        for k, v in block.items():
                            ks = str(k).strip()
                            vs = str(v).strip()
                            if ks and vs:
                                rules[ks] = vs
        except Exception:
            # Keep built-in unit fallbacks if config JSON is temporarily malformed
            pass

    pattern = _build_pattern(rules)
    _CACHE[path] = (stamp, rules, pattern)
    return dict(rules)


def apply_tts_pronunciation(text: str, *, config_path: Path | None = None) -> str:
    """Replace technical units / custom tokens with spoken forms for TTS only."""
    if not text:
        return text

    path = Path(config_path) if config_path else DEFAULT_CONFIG_PATH
    rules = load_pronunciation_rules(path)
    pattern = _CACHE[path][2]
    if pattern is None:
        return text

    def _repl(match: re.Match[str]) -> str:
        token = match.group(0)
        spoken = rules.get(token, token)
        start, end = match.span()
        prev_ch = text[start - 1] if start > 0 else ""
        next_ch = text[end] if end < len(text) else ""
        prefix = " " if prev_ch and re.match(r"[\dA-Za-z\u4e00-\u9fff]", prev_ch) else ""
        suffix = " " if next_ch and re.match(r"[\dA-Za-z\u4e00-\u9fff]", next_ch) else ""
        return f"{prefix}{spoken}{suffix}"

    out = pattern.sub(_repl, text)
    return re.sub(r"[ \t]{2,}", " ", out).strip()
