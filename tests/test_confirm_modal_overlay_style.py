import re
from pathlib import Path
from fastapi.testclient import TestClient
from api_server import app
from core.project_manager import Project


def test_index_html_removed_scene_message_overlay_controls():
    index_html = Path("ui/index.html").read_text(encoding="utf-8")

    # Confirm modal and WHAT'S MY TAKE section remain intact
    assert 'id="create-video-confirm-modal"' in index_html
    assert "WHAT'S MY TAKE💡 作者獨家觀點與結語 (What's My Take · 賦予影片靈魂與個人風格)" in index_html
    assert "請記得在上方輸入您的獨家觀點" in index_html

    # Scene Message Overlay controls must be removed from the webapp UI
    for removed in (
        "場景重點訊息風格",
        "Scene Message Overlay",
        "Centered Message Overlay",
        "creator-callout-style",
        "set-callout-banner-style",
        "confirm-modal-callout-style",
        "confirm-modal-overlay-row",
        "confirm-modal-callout-badge",
        "overlay-style-customizer-card",
        "ro-callout-style",
    ):
        assert removed not in index_html


def test_app_js_removed_scene_message_overlay_logic():
    app_js = Path("ui/app.js").read_text(encoding="utf-8")

    for removed in (
        "onConfirmCalloutStyleChange",
        "creator-callout-style",
        "set-callout-banner-style",
        "confirm-modal-callout-style",
        "overlay-style-customizer",
        "ro-callout-style",
        "insp-callout-style",
        "studio-callout-style",
        "CALLOUT_STYLES_INFO",
        "initCalloutStyleWidget",
    ):
        assert removed not in app_js


def test_api_create_project_with_corner_metric_callout_style(tmp_path, monkeypatch):
    import core.project_manager as pm
    monkeypatch.setattr(pm, "PROJECTS_DIR", tmp_path)

    client = TestClient(app)
    resp = client.post("/api/projects", json={
        "topic": "Test Overlay Style in Confirm Modal",
        "callout_style": "corner_metric",
        "start_now": False
    })
    assert resp.status_code == 200
    data = resp.json()
    proj_id = data["project_id"]
    proj = Project(proj_id)
    assert proj.settings.get("subtitles", {}).get("callout_style") == "corner_metric"
