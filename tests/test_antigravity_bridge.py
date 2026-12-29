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


def test_documentary_creator_antigravity_mode_with_background_music(monkeypatch, tmp_path):
    monkeypatch.setattr(bridge, "SPECS_DIR", tmp_path / "specs")
    monkeypatch.delenv("ANTIGRAVITY_LS_ADDRESS", raising=False)
    monkeypatch.delenv("ANTIGRAVITY_CSRF_TOKEN", raising=False)

    client = TestClient(app)
    resp = client.post(
        "/api/antigravity/create-video-conversation",
        json={
            "mode": "documentary_creator_antigravity",
            "title": "全台 47 座神秘屋頂天線",
            "spec": {
                "duration_minutes": 5,
                "language": "Traditional Chinese",
                "voice_profile": "voai_于廷",
                "presenter_placement": "none",
                "soundtrack": {
                    "bgm_mode": "ambient_library",
                    "bgm_track": "ambient/Calm_Ambient_Pad.mp3",
                    "bgm_volume": 0.14,
                    "bgm_lowpass_hz": 2200,
                },
                "visual_route": "hybrid_all",
                "visual_route_label": "🔥 全混合：Remotion 戰情 HUD + 真實新聞原片 + AI 寫實補鏡",
                "user_research": "## 逐字旁白腳本\n### Hook\n截至二零二六年十二月...\n## 資料來源\n- 三立新聞LIVE：https://youtu.be/VAPpaY9ajGI",
            },
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "data/music/ambient/Calm_Ambient_Pad.mp3" in data["prompt"]
    assert "14%" in data["prompt"]
    assert "2200 Hz" in data["prompt"]
    assert "master_mix.mp3" in data["prompt"]
    assert "逐字稿鎖定（已定稿）" in data["prompt"]
    assert "https://youtu.be/VAPpaY9ajGI" in data["prompt"]
    assert "output/thumbnail.png" in data["prompt"]
    assert "1280×720" in data["prompt"]
    assert "quality-review" in data["prompt"]
    assert "Video is now ready for upload to YouTube" in data["prompt"]
    saved = json.loads(Path(data["spec_path"]).read_text(encoding="utf-8"))
    assert saved["mode"] == "documentary_creator_antigravity"
    assert saved["spec"]["soundtrack"]["bgm_track"] == "ambient/Calm_Ambient_Pad.mp3"


def test_post_render_instructions_included_in_remotion_modes():
    prompt_dh = bridge.build_antigravity_prompt(
        "remotion_dual_host",
        "Dual Host Test",
        Path("projects/specs/dh.json"),
        {"sections": [{"title": "Intro"}]},
    )
    assert "output/thumbnail.png" in prompt_dh
    assert "quality-review" in prompt_dh
    assert "Video is now ready for upload to YouTube" in prompt_dh

    prompt_dj = bridge.build_antigravity_prompt(
        "remotion_data_journalism",
        "Data Test",
        Path("projects/specs/dj.json"),
        {"scenes": [{"scene": 1}]},
    )
    assert "output/thumbnail.png" in prompt_dj
    assert "quality-review" in prompt_dj
    assert "ready for YouTube upload" in prompt_dj


def test_settings_yaml_includes_mobile_first_large_font_defaults():
    from core.config import load_settings

    rem = load_settings().get("remotion", {})
    assert rem.get("mobile_first_design") is True
    assert rem.get("min_headline_font_px") == 64
    assert rem.get("min_body_font_px") == 34
    assert rem.get("min_subtitle_font_px") == 58


def test_mobile_first_large_font_directives_injected_and_saved_by_default(monkeypatch, tmp_path):
    monkeypatch.setattr(bridge, "SPECS_DIR", tmp_path / "specs")
    monkeypatch.delenv("ANTIGRAVITY_LS_ADDRESS", raising=False)
    monkeypatch.delenv("ANTIGRAVITY_CSRF_TOKEN", raising=False)

    client = TestClient(app)
    resp = client.post(
        "/api/antigravity/create-video-conversation",
        json={
            "mode": "documentary_creator_antigravity",
            "title": "手機閱讀大字體預設測試",
            "spec": {
                "duration_minutes": 5,
                "language": "Traditional Chinese",
                "voice_profile": "voai_于廷",
                "visual_route": "hybrid_all",
            },
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "Mobile-First Large-Font Design" in data["prompt"]
    assert ">= 64px" in data["prompt"]
    assert ">= 34px" in data["prompt"]
    assert ">= 58px" in data["prompt"]

    saved = json.loads(Path(data["spec_path"]).read_text(encoding="utf-8"))
    assert saved["spec"]["mobile_first_design"] is True
    assert saved["spec"]["mobile_readability"]["min_headline_font_px"] == 64

    prompt_dh = bridge.build_antigravity_prompt(
        "remotion_dual_host",
        "Dual Host Mobile",
        Path("projects/specs/dh_m.json"),
        {"sections": [{"title": "Intro"}]},
    )
    assert "Mobile-First Large-Font Design" in prompt_dh

    prompt_dj = bridge.build_antigravity_prompt(
        "remotion_data_journalism",
        "Data Mobile",
        Path("projects/specs/dj_m.json"),
        {"scenes": [{"scene": 1}]},
    )
    assert "Mobile-First Large-Font Design" in prompt_dj


def test_mobile_first_directive_can_be_disabled_explicitly():
    prompt_off = bridge.build_antigravity_prompt(
        "documentary_creator_antigravity",
        "Desktop Only Test",
        Path("projects/specs/desktop.json"),
        {"mobile_first_design": False, "duration_minutes": 5},
    )
    assert "Mobile-First Large-Font Design" not in prompt_off


def test_shorts_studio_antigravity_fallback_prompt(monkeypatch, tmp_path):
    monkeypatch.setattr(bridge, "SPECS_DIR", tmp_path / "specs")
    monkeypatch.delenv("ANTIGRAVITY_LS_ADDRESS", raising=False)
    monkeypatch.delenv("ANTIGRAVITY_CSRF_TOKEN", raising=False)

    script_text = "你知道台灣其實有一座世界級的海底資料中心嗎？這三分鐘其實用 45 秒就能講完。"
    client = TestClient(app)
    resp = client.post(
        "/api/antigravity/create-video-conversation",
        json={
            "mode": "shorts_studio_antigravity",
            "title": "台灣海底資料中心 Shorts",
            "spec": {
                "topic": "台灣海底資料中心 Shorts",
                "script": script_text,
                "user_research": script_text,
                "voice_profile": "voai_于廷",
                "aspect_ratio": "9:16",
                "resolution": "1080x1920",
                "max_duration_seconds": 60,
                "project_mode": "shorts_via_antigravity",
            },
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "fallback_prompt"
    assert data["connected"] is False

    spec_path = Path(data["spec_path"])
    assert spec_path.exists()
    saved = json.loads(spec_path.read_text(encoding="utf-8"))
    assert saved["mode"] == "shorts_studio_antigravity"
    assert saved["spec"]["script"] == script_text
    assert saved["spec"]["voice_profile"] == "voai_于廷"
    assert saved["spec"]["aspect_ratio"] == "9:16"

    prompt = data["prompt"]
    assert str(spec_path.name) in prompt
    assert "voai_于廷" in prompt
    assert "嚴禁改寫、刪減或更動任何旁白句子" in prompt
    assert "9:16" in prompt
    assert "1080×1920" in prompt
    assert "#Shorts" in prompt
    assert "output/thumbnail.png" in prompt
    assert "quality-review" in prompt
    assert "completed" in prompt
    assert "Mobile-First Large-Font Design" in prompt


def test_shorts_studio_antigravity_connected(monkeypatch, tmp_path):
    monkeypatch.setattr(bridge, "SPECS_DIR", tmp_path / "specs")
    monkeypatch.setenv("ANTIGRAVITY_LS_ADDRESS", "127.0.0.1:51235")
    monkeypatch.setenv("ANTIGRAVITY_CSRF_TOKEN", "csrf-shorts-test")
    monkeypatch.setenv("ANTIGRAVITY_PROJECT_ID", "proj-shorts")

    captured = {}

    def fake_urlopen(req, timeout=15):
        captured["url"] = req.full_url
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return _FakeHttpResponse({"conversationId": "conv-shorts-001"})

    client = TestClient(app)
    with patch("urllib.request.urlopen", side_effect=fake_urlopen):
        resp = client.post(
            "/api/antigravity/create-video-conversation",
            json={
                "mode": "shorts_studio_antigravity",
                "title": "AI 晶片 45 秒重點",
                "spec": {
                    "script": "今天 45 秒帶你看懂 AI 晶片為什麼這麼缺。",
                    "voice_profile": "voai_明達",
                    "aspect_ratio": "9:16",
                    "resolution": "1080x1920",
                    "max_duration_seconds": 60,
                },
                "model": "pro",
                "tags": ["antigravity-studio", "shorts_studio_antigravity"],
            },
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "created"
    assert data["connected"] is True
    assert data["conversation_id"] == "conv-shorts-001"
    assert data["prompt"]
    assert captured["url"] == "http://127.0.0.1:51235/product.v1.ConversationService/CreateConversation"
    sent_prompt = captured["body"]["prompt"][0]["text"]
    assert sent_prompt == data["prompt"]
    assert "voai_明達" in sent_prompt
    assert "YouTube Shorts" in sent_prompt


def test_create_short_prompt_from_project_lure_and_auto_upload(monkeypatch, tmp_path):
    import api_routes.antigravity as ag_routes

    projects_dir = tmp_path / "projects"
    proj_dir = projects_dir / "proj_long_001"
    proj_dir.mkdir(parents=True, exist_ok=True)
    (proj_dir / "project.json").write_text(
        json.dumps(
            {
                "id": "proj_long_001",
                "title": "為什麼台灣成為全球 AI 晶片核心",
                "settings": {
                    "voice_profile": "voai_于廷",
                    "language": "Traditional Chinese",
                    "project_mode": "documentary_creator_antigravity",
                },
                "outputs": {
                    "final": "final/proj_long_001.mp4",
                    "youtube_video_id": "dQw4w9WgXcQ",
                    "youtube_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    monkeypatch.setattr(ag_routes, "PROJECTS_DIR", projects_dir)
    monkeypatch.setattr(bridge, "SPECS_DIR", tmp_path / "specs")
    monkeypatch.delenv("ANTIGRAVITY_LS_ADDRESS", raising=False)
    monkeypatch.delenv("ANTIGRAVITY_CSRF_TOKEN", raising=False)

    client = TestClient(app)
    resp = client.post(
        "/api/antigravity/projects/proj_long_001/create-short-prompt",
        json={
            "short_purpose": "lure_for_long",
            "max_duration_seconds": 55,
            "auto_upload_youtube": True,
            "custom_instructions": "開場 2 秒直接講 90% 晶片市佔率數據",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "fallback_prompt"
    assert data["source_project_id"] == "proj_long_001"
    assert data["short_purpose"] == "lure_for_long"
    assert data["privacy_status"] == "unlisted"
    assert data["auto_upload_youtube"] is True

    spec_path = Path(data["spec_path"])
    assert spec_path.exists()
    saved = json.loads(spec_path.read_text(encoding="utf-8"))
    assert saved["mode"] == "short_from_project_antigravity"
    assert saved["spec"]["linked_long_project_id"] == "proj_long_001"
    assert saved["spec"]["linked_long_video_id"] == "dQw4w9WgXcQ"
    assert saved["spec"]["auto_upload_youtube"] is True

    prompt = data["prompt"]
    assert "projects/proj_long_001/" in prompt
    assert "voai_于廷" in prompt
    assert "https://www.youtube.com/watch?v=dQw4w9WgXcQ" in prompt
    assert "開場 2 秒直接講 90% 晶片市佔率數據" in prompt
    assert "youtube_upload" in prompt
    assert "start_video_upload" in prompt
    assert "youtube_upload_status" in prompt
    assert "unlisted" in prompt
    assert "lure_for_long" in prompt


def test_create_short_prompt_from_project_standalone_connected_and_not_found(monkeypatch, tmp_path):
    import api_routes.antigravity as ag_routes

    projects_dir = tmp_path / "projects"
    proj_dir = projects_dir / "proj_long_002"
    proj_dir.mkdir(parents=True, exist_ok=True)
    (proj_dir / "project.json").write_text(
        json.dumps({"id": "proj_long_002", "title": "海底電纜秘密"}, ensure_ascii=False),
        encoding="utf-8",
    )

    monkeypatch.setattr(ag_routes, "PROJECTS_DIR", projects_dir)
    monkeypatch.setattr(bridge, "SPECS_DIR", tmp_path / "specs")
    monkeypatch.setenv("ANTIGRAVITY_LS_ADDRESS", "127.0.0.1:51236")
    monkeypatch.setenv("ANTIGRAVITY_CSRF_TOKEN", "csrf-short-proj")

    client = TestClient(app)

    resp_404 = client.post("/api/antigravity/projects/nonexistent_proj/create-short-prompt", json={})
    assert resp_404.status_code == 404

    with patch("urllib.request.urlopen", return_value=_FakeHttpResponse({"conversationId": "conv-short-from-proj"})):
        resp = client.post(
            "/api/antigravity/projects/proj_long_002/create-short-prompt",
            json={
                "short_purpose": "standalone",
                "auto_upload_youtube": False,
                "max_duration_seconds": 45,
            },
        )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "created"
    assert data["conversation_id"] == "conv-short-from-proj"
    assert data["privacy_status"] == "public"
    assert data["auto_upload_youtube"] is False
    assert "手動上傳模式" in data["prompt"]
    assert "standalone" in data["prompt"]


def test_settings_yaml_includes_max_bait_retention_title_defaults():
    from core.config import load_settings

    yt = load_settings().get("youtube", {})
    assert yt.get("title_strategy") == "max_bait_and_retention"
    assert yt.get("title_max_bait_retention") is True


def test_max_bait_retention_title_directives_injected_across_all_modes(monkeypatch, tmp_path):
    monkeypatch.setattr(bridge, "SPECS_DIR", tmp_path / "specs")
    monkeypatch.delenv("ANTIGRAVITY_LS_ADDRESS", raising=False)
    monkeypatch.delenv("ANTIGRAVITY_CSRF_TOKEN", raising=False)

    client = TestClient(app)
    resp = client.post(
        "/api/antigravity/create-video-conversation",
        json={
            "mode": "documentary_creator_antigravity",
            "title": "極致誘餌標題測試",
            "spec": {"duration_minutes": 5, "language": "Traditional Chinese"},
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "Max Bait & Retention Focus" in data["prompt"]
    assert "Retention Focus" in data["prompt"]
    assert "Open Loop" in data["prompt"]
    assert "`20–28`" in data["prompt"]

    saved = json.loads(Path(data["spec_path"]).read_text(encoding="utf-8"))
    assert saved["spec"]["title_max_bait_retention"] is True
    assert saved["spec"]["youtube_title_strategy"]["strategy"] == "max_bait_and_retention"

    for mode, extra_spec, expect_short_len in [
        ("video_summary_studio", {"source_url": "https://youtu.be/abc"}, False),
        ("remotion_dual_host", {"sections": [{"title": "Intro"}]}, False),
        ("remotion_data_journalism", {"scenes": [{"scene": 1}]}, False),
        ("explainer_video", {"style_id": "wealth-scale-skyscraper"}, False),
        ("explainer_video_restyle", {"project_id": "p1", "style_id": "wealth-scale-skyscraper"}, False),
        ("shorts_studio_antigravity", {"script": "短片測試", "aspect_ratio": "9:16"}, True),
        ("short_from_project_antigravity", {"source_project_id": "p1", "aspect_ratio": "9:16"}, True),
    ]:
        p_text = bridge.build_antigravity_prompt(mode, "測試標題", Path(f"projects/specs/{mode}.json"), extra_spec)
        assert "Max Bait & Retention Focus" in p_text, f"Missing title directive in mode={mode}"
        if expect_short_len:
            assert "`15–20`" in p_text
            assert "<= 25" in p_text
        else:
            assert "`20–28`" in p_text


def test_max_bait_retention_title_directive_can_be_disabled_explicitly():
    prompt_off = bridge.build_antigravity_prompt(
        "documentary_creator_antigravity",
        "Plain Title Test",
        Path("projects/specs/plain.json"),
        {"title_max_bait_retention": False, "duration_minutes": 5},
    )
    assert "Max Bait & Retention Focus" not in prompt_off


def test_save_video_spec_and_prompts_include_concrete_project_id_and_player_block(monkeypatch, tmp_path):
    import re

    monkeypatch.setattr(bridge, "SPECS_DIR", tmp_path / "specs")
    monkeypatch.setattr(bridge, "PROJECTS_DIR", tmp_path / "projects")
    (tmp_path / "projects").mkdir(parents=True, exist_ok=True)
    monkeypatch.delenv("ANTIGRAVITY_LS_ADDRESS", raising=False)
    monkeypatch.delenv("ANTIGRAVITY_CSRF_TOKEN", raising=False)

    id_re = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_\-]{1,63}$")
    forbidden_placeholders = (
        "<project_id>",
        "<new_short_project_id>",
        "<short_project_id>",
        "{id}",
        "<id>",
    )

    all_modes = [
        ("video_summary_studio", {"source_url": "https://youtu.be/abc"}),
        ("remotion_dual_host", {"sections": [{"title": "Intro"}]}),
        ("remotion_data_journalism", {"scenes": [{"scene": 1}]}),
        ("shorts_studio_antigravity", {"script": "短片測試", "aspect_ratio": "9:16"}),
        ("short_from_project_antigravity", {"source_project_id": "proj_src_001", "aspect_ratio": "9:16"}),
        ("explainer_video", {"style_id": "bluetooth-ecosystem-lab"}),
        ("explainer_video_restyle", {"project_id": "existing_explainer_01", "style_id": "bluetooth-ecosystem-lab"}),
        ("documentary_creator", {"duration_minutes": 5}),
        ("documentary_creator_antigravity", {"duration_minutes": 5}),
    ]

    for mode, base_spec in all_modes:
        spec = dict(base_spec)
        spec_path = bridge.save_video_spec(mode=mode, title="test_cleanup 藍牙耳機斷線真兇", spec=spec)
        saved = json.loads(spec_path.read_text(encoding="utf-8"))
        pid = saved.get("project_id", "")
        assert id_re.fullmatch(pid), f"Invalid project_id={pid!r} for mode={mode}"
        assert not pid.lower().startswith("test_"), f"Must not start with test_: {pid!r}"
        assert "cleanup" not in pid.lower(), f"Must not contain cleanup: {pid!r}"
        assert saved["spec"]["project_id"] == pid
        assert spec["project_id"] == pid

        if mode == "explainer_video_restyle":
            assert pid == "existing_explainer_01"
        if mode == "short_from_project_antigravity":
            assert pid != "proj_src_001"

        prompt = bridge.build_antigravity_prompt(mode, "test_cleanup 藍牙耳機斷線真兇", spec_path, spec)
        assert pid in prompt, f"Concrete project_id missing from prompt for mode={mode}"
        assert f"projects/{pid}/project.json" in prompt
        assert f"final/{pid}.mp4" in prompt
        assert 'outputs["final"]' in prompt
        assert "Player & YouTube" in prompt
        for ph in forbidden_placeholders:
            assert ph not in prompt, f"Leftover placeholder {ph!r} found in mode={mode}"


def test_api_routes_return_consistent_project_id(monkeypatch, tmp_path):
    import api_routes.antigravity as ag_routes

    projects_dir = tmp_path / "projects"
    src_dir = projects_dir / "source_long_proj"
    src_dir.mkdir(parents=True, exist_ok=True)
    (src_dir / "project.json").write_text(
        json.dumps({"id": "source_long_proj", "title": "來源長片"}, ensure_ascii=False),
        encoding="utf-8",
    )

    monkeypatch.setattr(ag_routes, "PROJECTS_DIR", projects_dir)
    monkeypatch.setattr(bridge, "PROJECTS_DIR", projects_dir)
    monkeypatch.setattr(bridge, "SPECS_DIR", tmp_path / "specs")
    monkeypatch.delenv("ANTIGRAVITY_LS_ADDRESS", raising=False)
    monkeypatch.delenv("ANTIGRAVITY_CSRF_TOKEN", raising=False)

    client = TestClient(app)

    r1 = client.post(
        "/api/antigravity/create-video-conversation",
        json={
            "mode": "explainer_video",
            "title": "藍牙耳機斷線測試",
            "spec": {"style_id": "bluetooth-ecosystem-lab"},
        },
    )
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["project_id"]
    s1 = json.loads(Path(d1["spec_path"]).read_text(encoding="utf-8"))
    assert s1["project_id"] == d1["project_id"]
    assert s1["spec"]["project_id"] == d1["project_id"]
    assert f"projects/{d1['project_id']}/project.json" in d1["prompt"]

    r2 = client.post(
        "/api/antigravity/projects/source_long_proj/create-short-prompt",
        json={"short_purpose": "lure_for_long", "auto_upload_youtube": False},
    )
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["project_id"]
    assert d2["project_id"] != "source_long_proj"
    s2 = json.loads(Path(d2["spec_path"]).read_text(encoding="utf-8"))
    assert s2["project_id"] == d2["project_id"]
    assert s2["spec"]["project_id"] == d2["project_id"]
    assert f"projects/{d2['project_id']}/project.json" in d2["prompt"]


def test_resolve_project_id_avoids_existing_folder_collision(monkeypatch, tmp_path):
    projects_dir = tmp_path / "projects"
    projects_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(bridge, "PROJECTS_DIR", projects_dir)

    spec_path = tmp_path / "ag_20261226_120000_deadbeef.json"
    p1 = bridge.resolve_project_id("explainer_video", "WiFi 7 MLO", {}, spec_path)
    (projects_dir / p1).mkdir()
    p2 = bridge.resolve_project_id("explainer_video", "WiFi 7 MLO", {}, spec_path)
    assert p2 != p1
    assert p2 == f"{p1}_2"


def test_prompts_include_creation_time_pacing_and_english_prompt_hygiene():
    prompt = bridge.build_antigravity_prompt(
        "explainer_video",
        "Bluetooth Host Culprit",
        Path("projects/specs/bt_test.json"),
        {"style_id": "bluetooth-ecosystem-lab", "duration_seconds": 300},
    )
    assert "3–7 秒" in prompt
    assert "開頭第一句強鉤子" in prompt
    assert "純英文" in prompt
    assert "Image prompt text hygiene" in prompt


def test_explainer_prompts_include_visual_metaphor_selection_and_director_review():
    for mode in ("explainer_video", "explainer_video_restyle"):
        prompt = bridge.build_antigravity_prompt(
            mode,
            "Bluetooth Host Culprit",
            Path("projects/specs/bt_test.json"),
            {
                "project_id": "bt_test_proj",
                "style_id": "bluetooth-ecosystem-lab",
                "previous_style_id": "tech-dark",
                "duration_seconds": 300,
            },
        )
        assert "視覺隱喻評選" in prompt
        assert "3 組競爭方案" in prompt
        assert "5 層優先序" in prompt
        assert "獨立視覺導演" in prompt
        assert "metaphor-check.mjs" in prompt
        assert "--strict" in prompt


def test_long_video_prompts_include_thumbnail_style_reference_and_shorts_omit_it():
    for mode, extra in (
        ("explainer_video", {"style_id": "bluetooth-ecosystem-lab", "duration_seconds": 300}),
        ("documentary_creator_antigravity", {"duration_minutes": 5}),
        ("video_summary_studio", {"source_url": "https://youtu.be/abc"}),
    ):
        p_long = bridge.build_antigravity_prompt(
            mode, "測試長片縮圖", Path(f"projects/specs/{mode}.json"), extra
        )
        assert "data/thumbnails/long_video_reference_style.jpg" in p_long
        assert "data/thumbnails/long_video_reference_style_cream_emerald.jpg" in p_long
        assert "#FDB800" in p_long
        assert "#FAF5E4" in p_long
        assert "style_yellow_ink_graphic.png" in p_long
        assert "style_cream_emerald_editorial.png" in p_long

    for mode, extra in (
        ("short_from_project_antigravity", {"source_project_id": "p1", "aspect_ratio": "9:16"}),
        ("shorts_studio_antigravity", {"script": "短片測試", "aspect_ratio": "9:16"}),
    ):
        p_short = bridge.build_antigravity_prompt(
            mode, "測試短片", Path(f"projects/specs/{mode}.json"), extra
        )
        assert "data/thumbnails/long_video_reference_style.jpg" not in p_short
        assert "data/thumbnails/long_video_reference_style_cream_emerald.jpg" not in p_short


def test_video_summary_resolves_30s_bio_conflict_and_includes_growth_conversion_rules():
    p_vs = bridge.build_antigravity_prompt(
        "video_summary_studio",
        "原片摘要成長規則測試",
        Path("projects/specs/vs_test.json"),
        {
            "source_url": "https://youtu.be/L8HdlknRkA4",
            "framework": "poster_yellow",
            "project_id": "vs_growth_test_01",
        },
    )
    # Conflict removed
    assert "30 秒講者" not in p_vs
    assert "約 30 秒" not in p_vs
    assert "約 6–12 秒" not in p_vs
    # Resolved pacing & retention rules present
    for token in (
        "5–7 秒",
        "12–15 秒",
        "Hook + 講者介紹 <= 22 秒",
        "-14 LUFS",
        "mobile_preview_390w.png",
        "end_message",
        "sub_confirmation=1",
        "lure_for_long",
        "growth_brief",
        "unlisted",
        "置頂留言",
        "反問",
        ">= 45 秒",
        "<= 480",
    ):
        assert token in p_vs, f"Missing {token!r} in video_summary_studio prompt"

    # Other long-form modes also get the growth conversion block
    for mode, extra in (
        ("explainer_video", {"style_id": "bluetooth-ecosystem-lab", "duration_seconds": 300}),
        ("documentary_creator_antigravity", {"duration_minutes": 5}),
        ("remotion_dual_host", {"sections": [{"title": "Intro"}]}),
    ):
        p_long = bridge.build_antigravity_prompt(mode, "長片成長規則測試", Path(f"projects/specs/{mode}.json"), extra)
        for token in ("-14 LUFS", "growth_brief", "置頂留言", "sub_confirmation=1"):
            assert token in p_long, f"Missing {token!r} in mode={mode}"

    # Short modes must NOT receive the long-form growth conversion block
    for mode, extra in (
        ("short_from_project_antigravity", {"source_project_id": "p1", "aspect_ratio": "9:16"}),
        ("shorts_studio_antigravity", {"script": "短片測試", "aspect_ratio": "9:16"}),
    ):
        p_short = bridge.build_antigravity_prompt(mode, "短片測試", Path(f"projects/specs/{mode}.json"), extra)
        assert "growth_brief" not in p_short, f"Unexpected growth_brief in short mode={mode}"
        assert "end_message" not in p_short, f"Unexpected end_message in short mode={mode}"
        assert ">= 45 秒" not in p_short, f"Unexpected >= 45 秒 chapters in short mode={mode}"

    # Explicit disable via retention_guardrails=False
    p_off = bridge.build_antigravity_prompt(
        "video_summary_studio",
        "關閉成長護欄測試",
        Path("projects/specs/vs_off.json"),
        {"source_url": "https://youtu.be/abc", "retention_guardrails": False},
    )
    assert "Max Subscription & Retention Launch Kit" not in p_off
    assert "growth_brief" not in p_off


def test_lure_for_long_same_question_open_loop_rules():
    for mode, extra in (
        (
            "short_from_project_antigravity",
            {"source_project_id": "p_long", "aspect_ratio": "9:16", "short_purpose": "lure_for_long"},
        ),
        (
            "shorts_studio_antigravity",
            {"script": "導流短片測試", "aspect_ratio": "9:16", "short_purpose": "lure_for_long"},
        ),
    ):
        prompt = bridge.build_antigravity_prompt(
            mode,
            "導流反劇透測試",
            Path(f"projects/specs/{mode}_lure.json"),
            extra,
        )
        for token in (
            "頭尾同一個懸念",
            "Same-Question Open Loop",
            "嚴禁中段把標題鉤子講完",
            "Topic Pivot",
            "Credibility Cue Only",
            "Withhold 1 Core Payoff Only",
            "30–40",
            ">= 20 dB",
            "1600 Hz",
        ):
            assert token in prompt, f"Missing {token!r} in lure_for_long prompt for mode={mode}"


def test_regular_video_modes_enable_dynamic_choreography_by_default(monkeypatch, tmp_path):
    monkeypatch.setattr(bridge, "SPECS_DIR", tmp_path / "specs")
    monkeypatch.delenv("ANTIGRAVITY_LS_ADDRESS", raising=False)
    monkeypatch.delenv("ANTIGRAVITY_CSRF_TOKEN", raising=False)

    client = TestClient(app)
    cases = [
        ("documentary_creator", {"duration_minutes": 5, "language": "Traditional Chinese"}),
        ("remotion_data_journalism", {"topic": "半導體封裝演進", "scenes": [{"id": "s1"}]}),
        ("shorts_studio_antigravity", {"script": "測試短片腳本", "aspect_ratio": "9:16"}),
        ("short_from_project_antigravity", {"source_project_id": "src_proj", "aspect_ratio": "9:16"}),
    ]
    for mode, spec in cases:
        resp = client.post(
            "/api/antigravity/create-video-conversation",
            json={"mode": mode, "title": f"Dynamic Craft {mode}", "spec": spec},
        )
        assert resp.status_code == 200, f"Failed for mode={mode}"
        data = resp.json()
        saved = json.loads(Path(data["spec_path"]).read_text(encoding="utf-8"))
        assert saved["spec"]["cinematic_craft"] is True, f"cinematic_craft missing for {mode}"
        assert saved["spec"]["animation_quality"] == "museum_grade", f"tier mismatch for {mode}"
        assert saved["spec"]["multi_phase_choreography"] is True, f"multi_phase_choreography missing for {mode}"
        assert saved["spec"]["macro_context_map_intro"] is True, f"macro_context_map_intro missing for {mode}"
        assert saved["spec"]["figure_portrait_namecards"] is True, f"figure_portrait_namecards missing for {mode}"
        assert "動態多階段視覺編排與寫實工藝標準" in data["prompt"], f"craft block missing in prompt for {mode}"
        if mode in ("shorts_studio_antigravity", "short_from_project_antigravity"):
            assert "Frame-0 Peak-Action Shock" in data["prompt"], f"frame-0 shock missing in prompt for {mode}"
            assert "Shorts 禁第 0 秒放巨觀大地圖" in data["prompt"], f"macro-map defer rule missing in prompt for {mode}"
            assert saved["spec"]["travel_guide_epilogue_historical"] is False, f"travel epilogue should default False for short mode {mode}"
            assert "core/travel_epilogue.py" not in data["prompt"], f"travel epilogue should be omitted for short mode {mode}"
        else:
            assert "巨觀地理背景開場與關鍵人物陣營名牌卡" in data["prompt"], f"macro/card rule missing in prompt for {mode}"
            assert saved["spec"]["travel_guide_epilogue_historical"] is True, f"travel epilogue should default True for {mode}"
            assert "core/travel_epilogue.py" in data["prompt"], f"travel epilogue missing in prompt for {mode}"
        assert "core/map_tiles.py" in data["prompt"], f"1:1 map proportion rule missing in prompt for {mode}"
        assert "嚴格 1:1 地圖比例鎖定" in data["prompt"], f"1:1 map heading missing in prompt for {mode}"
        assert "延伸至地平線" in data["prompt"], f"horizon-scale rule missing in prompt for {mode}"


def test_shorts_high_bait_four_guardrails(monkeypatch, tmp_path):
    monkeypatch.setattr(bridge, "SPECS_DIR", tmp_path / "specs")
    monkeypatch.delenv("ANTIGRAVITY_LS_ADDRESS", raising=False)
    monkeypatch.delenv("ANTIGRAVITY_CSRF_TOKEN", raising=False)
    client = TestClient(app)

    for mode, spec in (
        ("short_from_project_antigravity", {"source_project_id": "src_lure", "aspect_ratio": "9:16", "short_purpose": "lure_for_long", "max_duration_seconds": 58}),
        ("shorts_studio_antigravity", {"script": "測試高誘餌導流短片", "aspect_ratio": "9:16", "short_purpose": "lure_for_long", "max_duration_seconds": 58}),
    ):
        resp = client.post(
            "/api/antigravity/create-video-conversation",
            json={"mode": mode, "title": f"High Bait {mode}", "spec": spec},
        )
        assert resp.status_code == 200, f"Failed for {mode}"
        prompt = resp.json()["prompt"]
        # 1. Frame-0 Peak-Action Shock + ban macro map at t=0
        assert "Frame-0 Peak-Action Shock" in prompt, mode
        assert "Shorts 禁第 0 秒放巨觀大地圖" in prompt, mode
        # 2. Zero textbook date opening + 0-5s title keyword echo
        assert "0–4 秒冷開場鐵律" in prompt, mode
        assert "嚴禁以編年教科書句式開場" in prompt, mode
        assert "標題與前 15 秒期望兌現" in prompt, mode
        # 3. Hard <= 40s cap (28-38s)
        assert "28–38" in prompt, mode
        assert "硬上限 `<= 40` 秒" in prompt, mode
        # 4. Tighter title budget including #Shorts
        assert "`15–20` 個中文字" in prompt, mode
        assert "<= 25" in prompt, mode


def test_regular_video_modes_respect_cinematic_craft_opt_out(monkeypatch, tmp_path):
    monkeypatch.setattr(bridge, "SPECS_DIR", tmp_path / "specs")
    monkeypatch.delenv("ANTIGRAVITY_LS_ADDRESS", raising=False)
    monkeypatch.delenv("ANTIGRAVITY_CSRF_TOKEN", raising=False)

    client = TestClient(app)
    resp = client.post(
        "/api/antigravity/create-video-conversation",
        json={
            "mode": "documentary_creator",
            "title": "Opt Out Craft Documentary",
            "spec": {"duration_minutes": 5, "cinematic_craft": False},
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    saved = json.loads(Path(data["spec_path"]).read_text(encoding="utf-8"))
    assert saved["spec"]["cinematic_craft"] is False
    assert saved["spec"]["animation_quality"] == "standard"
    assert saved["spec"]["multi_phase_choreography"] is False
    assert "動態多階段視覺編排與寫實工藝標準" not in data["prompt"]


def test_shorts_studio_antigravity_preset_art_style_resolved_from_settings(monkeypatch, tmp_path):
    monkeypatch.setattr(bridge, "SPECS_DIR", tmp_path / "specs")
    monkeypatch.delenv("ANTIGRAVITY_LS_ADDRESS", raising=False)
    monkeypatch.delenv("ANTIGRAVITY_CSRF_TOKEN", raising=False)

    client = TestClient(app)
    resp = client.post(
        "/api/antigravity/create-video-conversation",
        json={
            "mode": "shorts_studio_antigravity",
            "title": "Squibble Art Shorts",
            "spec": {
                "script": "你知道為什麼一坐上剪髮椅就想睡覺嗎？",
                "visual_style": "squibble_art",
                "aspect_ratio": "9:16",
            },
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    saved = json.loads(Path(data["spec_path"]).read_text(encoding="utf-8"))
    assert saved["spec"]["visual_style"] == "squibble_art"

    prompt = data["prompt"]
    assert "squibble_art" in prompt
    assert "Squibble Art / Hand-Drawn Colored Pencil & Ink" in prompt
    assert "hand-drawn squibble folk-art illustration" in prompt
    assert "**Negative**" in prompt
    assert "settings.video.visual_style" in prompt


def test_shorts_studio_antigravity_custom_art_style():
    prompt = bridge.build_antigravity_prompt(
        mode="shorts_studio_antigravity",
        title="Custom Style Shorts",
        spec_path=Path("projects/specs/ag_test.json"),
        spec={
            "script": "測試自訂畫風短片",
            "visual_style": "custom",
            "art_style_prompt": "warm gouache storybook illustration",
            "aspect_ratio": "9:16",
        },
    )
    assert "AI 圖像畫風指定" in prompt
    assert "warm gouache storybook illustration" in prompt
    assert '"visual_style": "custom"' in prompt
    assert "必須嚴格遵循上述自訂畫風" in prompt


def test_shorts_studio_antigravity_auto_art_style_omits_locked_block():
    prompt = bridge.build_antigravity_prompt(
        mode="shorts_studio_antigravity",
        title="Auto Style Shorts",
        spec_path=Path("projects/specs/ag_test_auto.json"),
        spec={
            "script": "測試自動畫風短片",
            "visual_style": "auto",
            "aspect_ratio": "9:16",
        },
    )
    assert "AI 圖像畫風（Art Style）" in prompt
    assert "自動依腳本主題搭配（Auto）" in prompt
    assert "AI 圖像畫風指定" not in prompt


def test_documentary_creator_antigravity_preset_art_style_resolved_from_settings(monkeypatch, tmp_path):
    monkeypatch.setattr(bridge, "SPECS_DIR", tmp_path / "specs")
    monkeypatch.delenv("ANTIGRAVITY_LS_ADDRESS", raising=False)
    monkeypatch.delenv("ANTIGRAVITY_CSRF_TOKEN", raising=False)

    client = TestClient(app)
    resp = client.post(
        "/api/antigravity/create-video-conversation",
        json={
            "mode": "documentary_creator_antigravity",
            "title": "Squibble Art Documentary",
            "spec": {
                "duration_minutes": 5,
                "visual_style": "squibble_art",
            },
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    saved = json.loads(Path(data["spec_path"]).read_text(encoding="utf-8"))
    assert saved["spec"]["visual_style"] == "squibble_art"

    prompt = data["prompt"]
    assert "AI 圖像畫風（Art Style）" in prompt
    assert "AI 圖像畫風指定" in prompt
    assert "squibble_art" in prompt
    assert "Squibble Art / Hand-Drawn Colored Pencil & Ink" in prompt
    assert "hand-drawn squibble folk-art illustration" in prompt
    assert "**Negative**" in prompt
    assert "settings.video.visual_style" in prompt


def test_documentary_creator_antigravity_custom_art_style():
    prompt = bridge.build_antigravity_prompt(
        mode="documentary_creator_antigravity",
        title="Custom Style Documentary",
        spec_path=Path("projects/specs/ag_doc_custom.json"),
        spec={
            "duration_minutes": 5,
            "visual_style": "custom",
            "art_style_prompt": "warm gouache editorial illustration",
        },
    )
    assert "AI 圖像畫風指定" in prompt
    assert "warm gouache editorial illustration" in prompt
    assert '"visual_style": "custom"' in prompt
    assert "必須嚴格遵循上述自訂畫風" in prompt


def test_documentary_creator_antigravity_auto_art_style_omits_locked_block():
    prompt = bridge.build_antigravity_prompt(
        mode="documentary_creator_antigravity",
        title="Auto Style Documentary",
        spec_path=Path("projects/specs/ag_doc_auto.json"),
        spec={
            "duration_minutes": 5,
            "visual_style": "auto",
        },
    )
    assert "AI 圖像畫風（Art Style）" in prompt
    assert "自動依腳本主題搭配（Auto）" in prompt
    assert "AI 圖像畫風指定" not in prompt


def test_shorts_and_documentary_narration_speed_override(monkeypatch, tmp_path):
    monkeypatch.setattr(bridge, "SPECS_DIR", tmp_path / "specs")
    monkeypatch.delenv("ANTIGRAVITY_LS_ADDRESS", raising=False)
    monkeypatch.delenv("ANTIGRAVITY_CSRF_TOKEN", raising=False)

    client = TestClient(app)
    for mode, spec in (
        ("shorts_studio_antigravity", {"script": "測試語速覆寫短片", "speech_rate": 1.2, "aspect_ratio": "9:16"}),
        ("documentary_creator_antigravity", {"duration_minutes": 5, "speech_rate": 1.2}),
    ):
        resp = client.post(
            "/api/antigravity/create-video-conversation",
            json={"mode": mode, "title": f"Speed Test {mode}", "spec": spec},
        )
        assert resp.status_code == 200, mode
        data = resp.json()
        saved = json.loads(Path(data["spec_path"]).read_text(encoding="utf-8"))
        assert saved["spec"]["speech_rate"] == 1.2, mode
        prompt = data["prompt"]
        assert "1.20x" in prompt, mode
        assert "Narration Speed Override" in prompt, mode
        assert "settings.voice.speech_rate = 1.20" in prompt, mode
        assert "重複疊加倍率" in prompt, mode


def test_shorts_and_documentary_narration_speed_auto_omits_override():
    for mode, spec in (
        ("shorts_studio_antigravity", {"script": "測試預設語速短片", "speech_rate": None, "aspect_ratio": "9:16"}),
        ("shorts_studio_antigravity", {"script": "測試自動語速短片", "speech_rate": "auto", "aspect_ratio": "9:16"}),
        ("documentary_creator_antigravity", {"duration_minutes": 5, "speech_rate": None}),
        ("documentary_creator_antigravity", {"duration_minutes": 5, "speech_rate": "auto"}),
    ):
        prompt = bridge.build_antigravity_prompt(
            mode=mode,
            title="Auto Speed Test",
            spec_path=Path("projects/specs/ag_speed_auto.json"),
            spec=spec,
        )
        assert "Narration Speed Override" not in prompt, (mode, spec)





