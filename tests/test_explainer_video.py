"""Tests for Explainer Video API routes and Antigravity explainer_video mode."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import generators.antigravity_bridge as bridge
from api_server import app


class _FakeHttpResponse:
    def __init__(self, payload: dict):
        self._raw = json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self._raw

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def test_explainer_catalog_returns_styles_stations_and_options():
    client = TestClient(app)
    resp = client.get("/api/explainer/catalog")
    assert resp.status_code == 200
    data = resp.json()
    assert data["installed"] is True
    assert data["node_modules_ready"] is True
    assert len(data["styles"]) == 132
    assert len(data["stations"]) == 8

    options = data["options"]
    assert any(b["id"] == "editorial_pulse" for b in options["bgm_presets"])
    assert any(b["id"] == "webapp_ambient" for b in options["bgm_presets"])
    assert any(c["id"] == "cinema_yellow" for c in options["caption_presets"])
    assert any(t["id"] == "shutter" for t in options["cut_transitions"])
    assert any(v["id"] == "zh-TW-HsiaoChenNeural" for v in options["edge_tts_voices"])
    assert len(options["foley_cues"]) == 14


def test_explainer_card_serves_webp_and_rejects_bad_slug():
    client = TestClient(app)
    ok = client.get("/api/explainer/cards/wealth-scale-skyscraper")
    assert ok.status_code == 200
    assert ok.headers["content-type"] == "image/webp"
    assert len(ok.content) > 100

    bad = client.get("/api/explainer/cards/../../etc/passwd")
    assert bad.status_code in (400, 404)

    invalid = client.get("/api/explainer/cards/INVALID_SLUG!")
    assert invalid.status_code == 400


def test_explainer_style_detail_returns_metadata_and_md():
    client = TestClient(app)
    resp = client.get("/api/explainer/styles/wealth-scale-skyscraper")
    assert resp.status_code == 200
    data = resp.json()
    assert data["style"]["id"] == "wealth-scale-skyscraper"
    assert data["has_demo"] is True
    assert isinstance(data["style_md"], str)
    assert len(data["style_md"]) > 50

    missing = client.get("/api/explainer/styles/does-not-exist-xyz")
    assert missing.status_code == 404


def test_explainer_video_fallback_prompt_and_saved_spec(monkeypatch, tmp_path):
    monkeypatch.setattr(bridge, "SPECS_DIR", tmp_path / "specs")
    monkeypatch.delenv("ANTIGRAVITY_LS_ADDRESS", raising=False)
    monkeypatch.delenv("ANTIGRAVITY_CSRF_TOKEN", raising=False)

    client = TestClient(app)
    resp = client.post(
        "/api/antigravity/create-video-conversation",
        json={
            "mode": "explainer_video",
            "title": "$1M vs $1B in Physical Scale",
            "spec": {
                "style_id": "wealth-scale-skyscraper",
                "style_title": "3D City-Scale Size Comparison",
                "station": "06-science-3d",
                "benchmark_channel": "MetaBallStudios (@MetaBallStudios)",
                "aspect_ratio": "16:9",
                "resolution": "1920x1080",
                "duration_seconds": 45,
                "fps": 30,
                "language": "English",
                "tts_engine": "webapp_voice_profile",
                "voice_profile": "voai_明達",
                "speech_rate": "+10%",
                "typography": {
                    "font_scale": 1.35,
                    "headline_font_px": 88,
                    "body_font_px": 40,
                    "subtitle_font_px": 62,
                },
                "caption_style": "cinema_yellow",
                "cut_transition": "shutter",
                "audio": {
                    "bgm_style": "finance_drive",
                    "bgm_gain": 0.3,
                    "foley_enabled": True,
                },
                "readcheck_qa": "both",
                "accent_color": "#ffea19",
                "outputs": {
                    "mp4": True,
                    "poster": True,
                    "srt": True,
                    "webp": True,
                },
                "script": "Imagine stacking one million dollars into a single cube. Now stack a thousand of them.",
                "lock_script": True,
                "director_notes": "Emphasize height jump at second 15.",
            },
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "fallback_prompt"
    spec_path = Path(data["spec_path"])
    assert spec_path.exists()

    saved = json.loads(spec_path.read_text(encoding="utf-8"))
    assert saved["mode"] == "explainer_video"
    assert saved["spec"]["style_id"] == "wealth-scale-skyscraper"
    assert saved["spec"]["typography"]["headline_font_px"] == 88
    assert saved["spec"]["mobile_readability"]["min_headline_font_px"] == 88
    assert saved["spec"]["mobile_readability"]["min_body_font_px"] == 40
    assert saved["spec"]["mobile_readability"]["min_subtitle_font_px"] == 62

    prompt = data["prompt"]
    assert ".agents/skills/explainer-video/SKILL.md" in prompt
    assert "visual-checks.json" in prompt
    assert "window.readVisualState()" in prompt
    assert "control、selected" in prompt
    assert "wealth-scale-skyscraper" in prompt
    assert "45" in prompt
    assert "voai_明達" in prompt
    assert "+10%" in prompt
    assert "88px" in prompt
    assert "40px" in prompt
    assert "62px" in prompt
    assert "cinema_yellow" in prompt
    assert "shutter" in prompt
    assert "finance_drive" in prompt
    assert "#ffea19" in prompt
    assert "嚴禁改寫、刪減或更動任何旁白句子" in prompt
    assert "Emphasize height jump at second 15." in prompt
    assert "output/thumbnail.png" in prompt
    assert "quality-review" in prompt


def test_explainer_video_connected_mode_edge_tts(monkeypatch, tmp_path):
    monkeypatch.setattr(bridge, "SPECS_DIR", tmp_path / "specs")
    monkeypatch.setenv("ANTIGRAVITY_LS_ADDRESS", "127.0.0.1:51240")
    monkeypatch.setenv("ANTIGRAVITY_CSRF_TOKEN", "csrf-ev-test")
    monkeypatch.setenv("ANTIGRAVITY_PROJECT_ID", "proj-ev")

    captured = {}

    def fake_urlopen(req, timeout=15):
        captured["url"] = req.full_url
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return _FakeHttpResponse({"conversationId": "conv-ev-001"})

    client = TestClient(app)
    with patch("urllib.request.urlopen", side_effect=fake_urlopen):
        resp = client.post(
            "/api/antigravity/create-video-conversation",
            json={
                "mode": "explainer_video",
                "title": "Edge TTS Explainer",
                "spec": {
                    "style_id": "kurzgesagt-cosmos",
                    "aspect_ratio": "9:16",
                    "duration_seconds": 30,
                    "tts_engine": "edge_tts",
                    "edge_voice": "zh-TW-HsiaoChenNeural",
                    "speech_rate": "-5%",
                    "typography": {
                        "font_scale": 1.0,
                        "headline_font_px": 64,
                        "body_font_px": 32,
                        "subtitle_font_px": 48,
                    },
                    "mobile_first_design": False,
                },
            },
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "created"
    assert data["conversation_id"] == "conv-ev-001"
    sent_prompt = captured["body"]["prompt"][0]["text"]
    assert "edge-tts" in sent_prompt
    assert "zh-TW-HsiaoChenNeural" in sent_prompt
    assert "-5%" in sent_prompt
    assert "kurzgesagt-cosmos" in sent_prompt
    assert "1080×1920" in sent_prompt
    assert "Mobile-First Large-Font Design" not in sent_prompt


def test_explainer_video_defaults_to_museum_grade_cinematic_craft(monkeypatch, tmp_path):
    monkeypatch.setattr(bridge, "SPECS_DIR", tmp_path / "specs")
    monkeypatch.delenv("ANTIGRAVITY_LS_ADDRESS", raising=False)
    monkeypatch.delenv("ANTIGRAVITY_CSRF_TOKEN", raising=False)

    client = TestClient(app)
    resp = client.post(
        "/api/antigravity/create-video-conversation",
        json={
            "mode": "explainer_video",
            "title": "Museum Grade Default Test",
            "spec": {"style_id": "battle-map-tactics"},
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    saved = json.loads(Path(data["spec_path"]).read_text(encoding="utf-8"))
    assert saved["spec"]["cinematic_craft"] is True
    assert saved["spec"]["animation_quality"] == "museum_grade"
    assert saved["spec"]["multi_phase_choreography"] is True
    assert saved["spec"]["macro_context_map_intro"] is True
    assert saved["spec"]["figure_portrait_namecards"] is True
    assert saved["spec"]["cinematic_craft_config"]["procedural_pbr_textures"] is True
    assert "博物館級寫實精緻 3D 與動畫工藝標準" in data["prompt"]
    assert "巨觀戰略地圖開場" in data["prompt"]
    assert "歷史人物／武將登場名牌卡" in data["prompt"]
    assert "非 100% 漢字地名括號標註原名" in data["prompt"]
    assert "嚴格 1:1 地圖比例鎖定" in data["prompt"]
    assert "core/map_tiles.py" in data["prompt"]
    assert "全視野連續戰場" in data["prompt"]
    assert "嚴禁孤立微型桌面切片方塊" in data["prompt"]
    assert "core/satellite_terrain.py" in data["prompt"]
    assert saved["spec"]["cinematic_craft_config"]["tier1_real_dem_terrain"] is True
    assert saved["spec"]["travel_guide_epilogue_historical"] is True
    assert saved["spec"]["cinematic_craft_config"]["travel_guide_epilogue_historical"] is True
    assert "core/travel_epilogue.py" in data["prompt"]
    assert "古戰場現代巡禮與交通指南" in data["prompt"]
    assert "intraSceneMotion" in data["prompt"]
    assert "museum_grade" in data["prompt"]


def test_explainer_video_travel_epilogue_opt_out(tmp_path):
    spec_path = tmp_path / "ag_20261227_010205_deadbeef.json"
    prompt = bridge.build_antigravity_prompt(
        "explainer_video",
        "Opt Out Travel Epilogue Test",
        spec_path,
        {"style_id": "battle-map-tactics", "travel_guide_epilogue_historical": False},
    )
    assert "博物館級寫實精緻 3D 與動畫工藝標準" in prompt
    assert "core/travel_epilogue.py" not in prompt


def test_explainer_video_restyle_includes_museum_grade_craft(tmp_path):
    spec_path = tmp_path / "ag_20261227_010203_deadbeef.json"
    prompt = bridge.build_antigravity_prompt(
        "explainer_video_restyle",
        "Restyle Craft Test",
        spec_path,
        {"project_id": "explainer_20261227_deadbeef", "style_id": "battle-map-tactics"},
    )
    assert "博物館級寫實精緻 3D 與動畫工藝標準" in prompt


def test_explainer_video_craft_opt_out(tmp_path):
    spec_path = tmp_path / "ag_20261227_010204_deadbeef.json"
    prompt = bridge.build_antigravity_prompt(
        "explainer_video",
        "Opt Out Craft Test",
        spec_path,
        {"style_id": "battle-map-tactics", "cinematic_craft": False},
    )
    assert "博物館級寫實精緻 3D 與動畫工藝標準" not in prompt
    assert "`standard`" in prompt
