"""TTS-only spoken pronunciation normalization backed by config/tts_pronunciation.json.

Applies overrides strictly to text sent into TTS engines so visible captions,
scripts, and subtitles continue showing compact standard notation (e.g. `2.4 GHz`,
`社會性理毛`). Also provides static polyphone risk scanning and optional Gemini Audio
pronunciation/tone verification.
"""
from __future__ import annotations

import base64
import json
import os
import re
from pathlib import Path
from typing import Any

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

# Known neural-TTS Taiwan Mandarin tone-drift / polyphone risk patterns
_POLYPHONE_RISKS: list[tuple[str, str, str]] = [
    ("理毛", "lǐ máo（三聲二聲，易誤讀為離毛 lí máo）", "社會性理毛"),
    ("社會性理毛", "lǐ máo（三聲二聲，建議覆寫為「社會性裡毛」）", "社會性理毛"),
    ("調用", "diào yòng（易誤讀為 tiáo）", "調用"),
    ("調整", "tiáo zhěng（易誤讀為 diào）", "調整"),
    ("重新", "chóng xīn（易誤讀為 zhòng）", "重新"),
    ("重覆", "chóng fù（易誤讀為 zhòng）", "重覆"),
    ("重複", "chóng fù（易誤讀為 zhòng）", "重複"),
    ("血管", "xuè guǎn（台灣常用 xiě / xuè）", "血管"),
    ("血壓", "xuè yā（台灣常用 xuè / xiě）", "血壓"),
    ("處理", "chǔ lǐ（易誤讀為 chù）", "處理"),
    ("角色", "jué sè（台灣正音 jué，易誤讀為 jiǎo）", "角色"),
]


def _is_cjk_char(ch: str) -> bool:
    return bool(ch and re.match(r"[\u3400-\u9fff\uf900-\ufaff]", ch))


def _build_pattern(rules: dict[str, str]) -> re.Pattern[str] | None:
    if not rules:
        return None
    ordered = sorted(rules.keys(), key=len, reverse=True)
    alt = "|".join(re.escape(k) for k in ordered)
    return re.compile(rf"(?<![A-Za-z])(?:{alt})(?![A-Za-z])")


def load_pronunciation_rules(config_path: Path | None = None) -> dict[str, str]:
    """Load merged TTS pronunciation rules (units + custom_replacements + cjk_pronunciation), cached by mtime."""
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
                for section in ("units", "custom_replacements", "cjk_pronunciation"):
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
    """Replace technical units, custom tokens, and CJK tone overrides for TTS only."""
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
        need_prefix = bool(
            prev_ch
            and re.match(r"[\dA-Za-z\u3400-\u9fff\uf900-\ufaff]", prev_ch)
            and not (_is_cjk_char(prev_ch) and _is_cjk_char(spoken[0]))
        )
        need_suffix = bool(
            next_ch
            and re.match(r"[\dA-Za-z\u3400-\u9fff\uf900-\ufaff]", next_ch)
            and not (_is_cjk_char(next_ch) and _is_cjk_char(spoken[-1]))
        )
        prefix = " " if need_prefix else ""
        suffix = " " if need_suffix else ""
        return f"{prefix}{spoken}{suffix}"

    out = pattern.sub(_repl, text)
    return re.sub(r"[ \t]{2,}", " ", out).strip()


def audit_script_pronunciation_risks(
    text: str,
    *,
    config_path: Path | None = None,
) -> list[dict[str, Any]]:
    """Scan Traditional Chinese text for known TTS tone-drift / polyphone risk terms."""
    if not text:
        return []
    rules = load_pronunciation_rules(config_path)
    findings: list[dict[str, Any]] = []
    seen: set[str] = set()
    for term, note, suggested_key in _POLYPHONE_RISKS:
        if term in text and term not in seen:
            seen.add(term)
            covered = (term in rules) or (suggested_key in rules)
            findings.append({
                "term": term,
                "covered": covered,
                "override": rules.get(term) or rules.get(suggested_key),
                "note": note,
            })
    return findings


def audit_audio_pronunciation_with_gemini(
    audio_path: Path,
    intended_text: str,
    *,
    api_key: str | None = None,
    model: str = "gemini-2.5-flash",
    timeout: int = 60,
) -> list[dict[str, Any]]:
    """Verify actual spoken Mandarin pronunciation and tones in a synthesized audio file via Gemini Audio.

    Returns a list of finding dicts (`word`, `heard`, `expected`, `severity`, `detail`).
    Returns `[]` if audio pronunciation matches or if GEMINI_API_KEY is unavailable.
    """
    p = Path(audio_path)
    if not p.is_file() or not intended_text.strip():
        return []

    key = api_key or os.environ.get("GEMINI_API_KEY") or ""
    if not key:
        try:
            from core.config import get_secret
            key = get_secret("gemini") or get_secret("GEMINI_API_KEY") or ""
        except Exception:
            key = ""
    if not key:
        return []

    ext = p.suffix.lower()
    mime = "audio/wav" if ext == ".wav" else ("audio/mpeg" if ext == ".mp3" else "audio/wav")
    b64_audio = base64.b64encode(p.read_bytes()).decode("ascii")

    prompt = (
        "You are a strict Taiwan Mandarin (繁體中文 / 國語) phonetic & tone QA auditor.\n"
        f"Intended script:\n{intended_text}\n\n"
        "Listen carefully to the actual audio recording, syllable by syllable, paying close attention "
        "to Mandarin tones (especially 2nd tone vs 3rd tone sandhi/drift, e.g., 理毛 lǐ máo vs 離毛 lí máo, "
        "and rare biological/scientific compounds, polyphones like 重/調/血/處/角).\n"
        "Remember: in natural Mandarin 3rd-tone sandhi, two adjacent 3rd tones (e.g., 3+3 -> 2+3) is NORMAL "
        "and must NOT be reported as an error. However, a 3rd tone followed by a 2nd tone (e.g., 理毛 lǐ máo) "
        "pronounced as 2nd+2nd (離毛 lí máo) IS a genuine tone error.\n"
        "Return strict JSON: {\"findings\": [{\"word\": \"...\", \"heard\": \"pinyin/char heard\", "
        "\"expected\": \"expected pinyin/tone\", \"severity\": \"critical|warning|info\", "
        "\"detail\": \"short explanation\"}]}. Return an empty findings list if every word is pronounced accurately."
    )

    import requests

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key or key}"
    try:
        resp = requests.post(
            url,
            json={
                "contents": [
                    {
                        "parts": [
                            {"inline_data": {"mime_type": mime, "data": b64_audio}},
                            {"text": prompt},
                        ]
                    }
                ],
                "generationConfig": {"temperature": 0.0, "responseMimeType": "application/json"},
            },
            timeout=timeout,
        )
        if resp.status_code != 200:
            return []
        data = resp.json()
        raw_text = data["candidates"][0]["content"]["parts"][0]["text"]
        parsed = json.loads(raw_text)
        findings = parsed.get("findings") if isinstance(parsed, dict) else []
        return findings if isinstance(findings, list) else []
    except Exception:
        return []
