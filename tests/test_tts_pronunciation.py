"""Unit tests for TTS-only pronunciation normalization (Hz -> hertz, etc.)."""
from __future__ import annotations

import json
from pathlib import Path

from core.narration_text import normalize_spoken_narration
from core.tts_pronunciation import apply_tts_pronunciation
from generators.voice_generator import prepare_text


def test_frequency_units_expanded_with_clean_spacing():
    assert apply_tts_pronunciation("2.4 GHz") == "2.4 gigahertz"
    assert apply_tts_pronunciation("2.4GHz") == "2.4 gigahertz"
    assert apply_tts_pronunciation("八十幾 MHz，") == "八十幾 megahertz，"
    assert apply_tts_pronunciation("2.4GHz頻段") == "2.4 gigahertz 頻段"
    assert apply_tts_pronunciation("5 GHz 或 6 GHz") == "5 gigahertz 或 6 gigahertz"
    assert apply_tts_pronunciation("48 kHz") == "48 kilohertz"
    assert apply_tts_pronunciation("48 KHz") == "48 kilohertz"
    assert apply_tts_pronunciation("2200Hz") == "2200 hertz"
    assert apply_tts_pronunciation("1.5 THz") == "1.5 terahertz"
    assert apply_tts_pronunciation("5GHz/6GHz") == "5 gigahertz/6 gigahertz"


def test_english_sentences_and_no_false_positives():
    assert (
        apply_tts_pronunciation("Operating at 2.4 GHz and 440 Hz cleanly.")
        == "Operating at 2.4 gigahertz and 440 hertz cleanly."
    )
    # Must not corrupt ordinary English words that merely contain the substring
    assert apply_tts_pronunciation("showbiz haze blizzard Hz.") == "showbiz haze blizzard hertz."


def test_prepare_text_converts_while_subtitles_stay_compact():
    raw = "全都擠在 2.4 GHz 這條免費公車道上，總寬度只有八十幾 MHz。"
    sub_text = normalize_spoken_narration(raw)
    tts_text = prepare_text(raw)

    assert "2.4 GHz" in sub_text
    assert "MHz" in sub_text
    assert "gigahertz" not in sub_text

    assert "2.4 gigahertz" in tts_text
    assert "megahertz" in tts_text
    assert "GHz" not in tts_text
    assert "MHz" not in tts_text


def test_custom_replacements_from_json_config(tmp_path: Path):
    cfg = tmp_path / "tts_pronunciation.json"
    cfg.write_text(
        json.dumps(
            {
                "units": {"Hz": "hertz", "GHz": "gigahertz"},
                "custom_replacements": {"BLE": "B L E", "LDAC": "L-DAC"},
            }
        ),
        encoding="utf-8",
    )
    assert apply_tts_pronunciation("BLE 與 LDAC 在 2.4GHz 運作。", config_path=cfg) == (
        "B L E 與 L-DAC 在 2.4 gigahertz 運作。"
    )
