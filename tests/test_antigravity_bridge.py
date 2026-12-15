"""Tests for Antigravity Conversations API bridge and spec generator."""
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


def test_antigravity_status_does_not_leak_token(monkeypatch):
    monkeypatch.setenv("ANTIGRAVITY_LS_ADDRESS", "127.0.0.1:43123")
    monkeypatch.setenv("ANTIGRAVITY_CSRF_TOKEN", "super-secret-csrf-token")
    monkeypatch.setenv("ANTIGRAVITY_PROJECT_ID", "proj-123")

    client = TestClient(app)
    resp = client.get("/api/antigravity/status")
    assert resp.status_code == 200
    data = resp.json()
    assert data == {
        "connected": True,
        "has_address": True,
        "has_token": True,
        "has_project_id": True,
    }
    assert "super-secret-csrf-token" not in resp.text


def test_antigravity_status_disconnected(monkeypatch):
    monkeypatch.delenv("ANTIGRAVITY_LS_ADDRESS", raising=False)
    monkeypatch.delenv("ANTIGRAVITY_CSRF_TOKEN", raising=False)
    monkeypatch.delenv("ANTIGRAVITY_PROJECT_ID", raising=False)

    client = TestClient(app)
    resp = client.get("/api/antigravity/status")
    assert resp.status_code == 200
    data = resp.json()
    assert data["connected"] is False
    assert data["has_address"] is False
    assert data["has_token"] is False


def test_create_video_conversation_connected_mocks_connect_api(monkeypatch, tmp_path):
    monkeypatch.setattr(bridge, "SPECS_DIR", tmp_path / "specs")
    monkeypatch.setenv("ANTIGRAVITY_LS_ADDRESS", "127.0.0.1:51234")
    monkeypatch.setenv("ANTIGRAVITY_CSRF_TOKEN", "csrf-xyz")
    monkeypatch.setenv("ANTIGRAVITY_PROJECT_ID", "proj-abc")

    captured = {}

    def fake_urlopen(req, timeout=15):
        captured["url"] = req.full_url
        captured["method"] = req.get_method()
        captured["headers"] = {k.lower(): v for k, v in req.header_items()}
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return _FakeHttpResponse({"conversationId": "conv-test-999"})

    client = TestClient(app)
    payload = {
        "mode": "remotion_dual_host",
        "title": "顏社《K21 Cypher》測試導覽",
        "spec": {
            "source_url": "https://www.youtube.com/watch?v=jFrJtmakn-M",
            "host_a": {"name": "嘻哈小曹", "voice_profile": "voai_明達", "avatar_name": "nerd_tsao"},
            "host_b": {"name": "Kelly", "voice_profile": "voai_若帆", "avatar_name": "colllege_girl", "still_sec": 3.5},
            "lipsync": {"scope": "intro_outro", "engine": "kling_pro", "idle_mode": "still_photo"},
            "cuts": {"mode": "razor_hard", "mv_volume": 0.95},
            "soundtrack": {"bgm_mode": "ambient_library", "bgm_track": "ambient/Calm_Ambient_Pad.mp3", "bgm_volume": 0.14},
            "sections": [{"id": "intro", "turns": []}],
        },
        "model": "pro",
        "tags": ["remotion-studio", "k21"],
    }

    with patch("urllib.request.urlopen", side_effect=fake_urlopen):
        resp = client.post("/api/antigravity/create-video-conversation", json=payload)

    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "created"
    assert data["connected"] is True
    assert data["conversation_id"] == "conv-test-999"

    spec_file = Path(data["spec_path"])
    assert spec_file.exists()
    saved = json.loads(spec_file.read_text(encoding="utf-8"))
    assert saved["mode"] == "remotion_dual_host"
    assert saved["spec"]["host_a"]["name"] == "嘻哈小曹"

    assert captured["url"] == "http://127.0.0.1:51234/product.v1.ConversationService/CreateConversation"
    assert captured["method"] == "POST"
    assert captured["headers"]["connect-protocol-version"] == "1"
    assert captured["headers"]["x-antigravity-csrf-token"] == "csrf-xyz"
    assert captured["body"]["projectId"] == "proj-abc"
    assert captured["body"]["model"] == "pro"
    assert ".agents/skills/dual-host-mv-video/SKILL.md" in captured["body"]["prompt"][0]["text"]


def test_create_video_conversation_fallback_when_disconnected(monkeypatch, tmp_path):
    monkeypatch.setattr(bridge, "SPECS_DIR", tmp_path / "specs")
    monkeypatch.delenv("ANTIGRAVITY_LS_ADDRESS", raising=False)
    monkeypatch.delenv("ANTIGRAVITY_CSRF_TOKEN", raising=False)
    monkeypatch.delenv("ANTIGRAVITY_PROJECT_ID", raising=False)

    client = TestClient(app)
    resp = client.post(
        "/api/antigravity/create-video-conversation",
        json={
            "mode": "remotion_dual_host",
            "title": "Fallback Spec Test",
            "spec": {"sections": [{"id": "intro"}]},
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "fallback_prompt"
    assert data["connected"] is False
    assert data["conversation_id"] is None
    assert Path(data["spec_path"]).exists()
    assert "dual-host-mv-video/SKILL.md" in data["prompt"]


def test_documentary_creator_verbatim_script_lock_in_prompt(monkeypatch, tmp_path):
    monkeypatch.setattr(bridge, "SPECS_DIR", tmp_path / "specs")
    monkeypatch.delenv("ANTIGRAVITY_LS_ADDRESS", raising=False)
    monkeypatch.delenv("ANTIGRAVITY_CSRF_TOKEN", raising=False)

    client = TestClient(app)
    resp = client.post(
        "/api/antigravity/create-video-conversation",
        json={
            "mode": "documentary_creator",
            "title": "年賺一萬六卻幫飛彈指路？揭密全台 47 座神秘屋頂天線",
            "spec": {
                "duration_minutes": 5,
                "language": "Traditional Chinese",
                "voice_profile": "voai_于廷",
                "research_mode": "user_only",
                "user_research": "## 逐字旁白腳本 (Script)\n### Hook\n截至二零二六年十二月...",
            },
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "逐字稿鎖定（已定稿）" in data["prompt"]
    assert "嚴禁重寫、刪減或改寫任何旁白句子" in data["prompt"]
    assert "世界觀與視覺設定" in data["prompt"]
    assert "禁止出現的時代錯置" in data["prompt"]
    saved = json.loads(Path(data["spec_path"]).read_text(encoding="utf-8"))
    assert saved["spec"]["research_mode"] == "user_only"


def test_documentary_creator_visual_route_and_footage_in_prompt(monkeypatch, tmp_path):
    monkeypatch.setattr(bridge, "SPECS_DIR", tmp_path / "specs")
    monkeypatch.delenv("ANTIGRAVITY_LS_ADDRESS", raising=False)
    monkeypatch.delenv("ANTIGRAVITY_CSRF_TOKEN", raising=False)

    client = TestClient(app)
    resp = client.post(
        "/api/antigravity/create-video-conversation",
        json={
            "mode": "documentary_creator",
            "title": "全台 47 座神秘屋頂天線",
            "spec": {
                "duration_minutes": 5,
                "language": "Traditional Chinese",
                "voice_profile": "voai_于廷",
                "visual_route": "hybrid_all",
                "visual_route_label": "🔥 全混合：Remotion 戰情 HUD + 真實新聞原片 + AI 寫實補鏡",
                "footage_url": "https://youtu.be/VAPpaY9ajGI",
                "footage_range": "00:00-02:41",
                "visual_directives": "台灣 47 紅點地圖、RTK 公分收斂動畫",
            },
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "hybrid_all" in data["prompt"]
    assert "https://youtu.be/VAPpaY9ajGI" in data["prompt"]
    assert "00:00-02:41" in data["prompt"]
    assert "台灣 47 紅點地圖、RTK 公分收斂動畫" in data["prompt"]
    saved = json.loads(Path(data["spec_path"]).read_text(encoding="utf-8"))
    assert saved["spec"]["visual_route"] == "hybrid_all"
    assert saved["spec"]["footage_url"] == "https://youtu.be/VAPpaY9ajGI"


def test_documentary_creator_visual_route_llm_auto_extracts_when_blank(monkeypatch, tmp_path):
    monkeypatch.setattr(bridge, "SPECS_DIR", tmp_path / "specs")
    monkeypatch.delenv("ANTIGRAVITY_LS_ADDRESS", raising=False)
    monkeypatch.delenv("ANTIGRAVITY_CSRF_TOKEN", raising=False)

    client = TestClient(app)
    resp = client.post(
        "/api/antigravity/create-video-conversation",
        json={
            "mode": "documentary_creator",
            "title": "全台 47 座神秘屋頂天線",
            "spec": {
                "duration_minutes": 5,
                "language": "Traditional Chinese",
                "voice_profile": "voai_于廷",
                "visual_route": "hybrid_all",
                "visual_route_label": "🔥 全混合：Remotion 戰情 HUD + 真實新聞原片 + AI 寫實補鏡",
                "footage_url": None,
                "footage_range": None,
                "visual_directives": None,
                "user_research": "## 逐字旁白腳本\n### Hook\n...\n## 資料來源\n- 三立新聞LIVE：https://youtu.be/VAPpaY9ajGI",
            },
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "由 LLM 自動從 `user_research`" in data["prompt"]
    assert "https://youtu.be/VAPpaY9ajGI" in data["prompt"]
    assert "由 LLM 自動從 `user_research` 腳本、世界觀與硬事實中萃取" in data["prompt"]
