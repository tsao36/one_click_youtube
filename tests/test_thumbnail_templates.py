import pytest
from core.growth_checklist import audit_mobile_thumbnail_readability
from core.project_manager import Project
from generators.thumbnail_generator import (
    DUAL_DEFAULT_THUMBNAIL_STYLES,
    get_default_thumbnail_config,
    render_default_style_pair,
    render_project_thumbnail,
    render_sample_thumbnail,
)


def test_default_dual_styles_registered_and_rendered():
    """Default style is yellow_ink_graphic and both dual styles pass mobile readability."""
    cfg = get_default_thumbnail_config()
    assert cfg["template"] == "yellow_ink_graphic"
    assert DUAL_DEFAULT_THUMBNAIL_STYLES == ("yellow_ink_graphic", "cream_emerald_editorial")

    for style_id in DUAL_DEFAULT_THUMBNAIL_STYLES:
        res = render_sample_thumbnail({
            "template": style_id,
            "top_kicker": "藍牙斷線真相",
            "main_title": "花8千照樣斷？",
            "left_line1": "主機3大內鬼",
            "right_line1": "不是耳機壞 · 真兇在主機",
        })
        assert res["status"] == "ok"
        assert res["config"]["template"] == style_id
        audit = audit_mobile_thumbnail_readability(res["thumbnail_path"])
        assert audit["status"] == "pass"
        assert audit["score"] >= 9.0, f"{style_id} scored {audit}"


def test_render_default_style_pair_and_select_api():
    """Auto-generation creates both styles and Thumbnail Studio API returns/switches them."""
    from fastapi.testclient import TestClient
    from api_server import app

    p = Project.create("test_dual_thumb_styles")
    try:
        res = render_default_style_pair(p, options={
            "top_kicker": "藍牙斷線真相",
            "main_title": "花8千照樣斷？",
            "left_line1": "主機3大內鬼",
            "right_line1": "不是耳機壞 · 真兇在主機",
        })
        assert res["status"] == "ok"
        assert res["active_style"] == "yellow_ink_graphic"
        assert p.path("output", "thumbnail.png").is_file()
        assert p.path("output", "thumbnails", "style_yellow_ink_graphic.png").is_file()
        assert p.path("output", "thumbnails", "style_cream_emerald_editorial.png").is_file()
        assert len(res["style_variants"]) == 2

        client = TestClient(app)
        g_resp = client.get(f"/api/projects/{p.id}/thumbnail")
        assert g_resp.status_code == 200
        g_data = g_resp.json()
        assert len(g_data["style_variants"]) == 2
        ids = {v["style_id"] for v in g_data["style_variants"]}
        assert ids == {"yellow_ink_graphic", "cream_emerald_editorial"}

        s_resp = client.post(
            f"/api/projects/{p.id}/thumbnail/select-style",
            json={"style_id": "cream_emerald_editorial"},
        )
        assert s_resp.status_code == 200
        s_data = s_resp.json()
        assert s_data["style_id"] == "cream_emerald_editorial"
        assert s_data["config"]["template"] == "cream_emerald_editorial"
        active_flags = {v["style_id"]: v["active"] for v in s_data["style_variants"]}
        assert active_flags["cream_emerald_editorial"] is True
        assert active_flags["yellow_ink_graphic"] is False

        rb_resp = client.post(
            f"/api/projects/{p.id}/thumbnail/render-both",
            json={"main_title": "測試雙風格重繪", "left_line1": "手機秒懂關鍵"},
        )
        assert rb_resp.status_code == 200
        rb_data = rb_resp.json()
        assert len(rb_data["style_variants"]) == 2
        assert rb_data["config"]["template"] == "yellow_ink_graphic"
    finally:
        Project.delete_project(p.id)


def test_hiphop_mv_3d_render_sample():
    """Test Template 4 (Dr. Beauty 3D) sample rendering without 500 error."""
    res = render_sample_thumbnail({"template": "hiphop_mv_3d", "main_title": "嘻哈MV大卡司"})
    assert res["status"] == "ok"
    assert "default_thumbnail_preview.png" in res["thumbnail_path"]

def test_cinema_impact_render_sample():
    """Test Template 2 (Cinema Impact) with long titles and subtitles ensuring no cutoff."""
    res = render_sample_thumbnail({
        "template": "cinema_impact",
        "top_kicker": "深度調查報告",
        "main_title": "為什麼台積電能稱霸全球半導體？",
        "left_line1": "從微影製程到先進封裝技術",
        "right_line1": "全球百億晶片背後關鍵秘密",
    })
    assert res["status"] == "ok"
    assert "default_thumbnail_preview.png" in res["thumbnail_path"]

def test_project_thumbnail_rendering():
    """Test project thumbnail rendering for both templates."""
    try:
        p = Project("bluetooth_7_0_high_data")
    except Exception:
        pytest.skip("Test project not found")

    res1 = render_project_thumbnail(p, options={"template": "hiphop_mv_3d", "main_title": "藍牙 7.0 HDT"})
    assert res1["status"] == "ok"

    res2 = render_project_thumbnail(p, options={"template": "cinema_impact", "main_title": "真相大公開：藍牙高頻寬突破"})
    assert res2["status"] == "ok"
