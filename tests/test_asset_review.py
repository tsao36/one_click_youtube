"""API tests for the unified Asset & Scene Review tab."""
from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from api_server import app
from core.config import PROJECTS_DIR

client = TestClient(app)
SEKIGAHARA_ID = "18_20261229_a3851b6c"


def test_list_review_projects_includes_sekigahara():
    resp = client.get("/api/asset-review/projects")
    assert resp.status_code == 200
    data = resp.json()
    assert "projects" in data
    ids = [p["id"] for p in data["projects"]]
    assert SEKIGAHARA_ID in ids


def test_get_sekigahara_inventory():
    resp = client.get(f"/api/asset-review/projects/{SEKIGAHARA_ID}")
    assert resp.status_code == 200
    data = resp.json()

    # Portraits: 14 files in assets/portraits/
    portraits = data["portraits"]
    assert len(portraits) == 14
    p_by_id = {p["id"]: p for p in portraits}
    assert "ieyasu" in p_by_id and p_by_id["ieyasu"]["name"] == "德川家康"
    assert "mitsunari" in p_by_id and p_by_id["mitsunari"]["name"] == "石田三成"
    assert "hideaki" in p_by_id and p_by_id["hideaki"]["timecode"]

    # Castles: 9 castles parsed from index.html (4 Japan + 5 Mino)
    castles = data["castles"]
    castle_names = {c["name"] for c in castles}
    for expected in ("大坂城", "江戶", "關原", "小山", "伏見城", "佐和山城", "大垣城", "岐阜城", "清洲城"):
        assert expected in castle_names, f"Missing castle {expected} in {castle_names}"
    assert len(castles) == 9

    # Scenes: 8 main scenes (+ bonus epilogue/outro), valid durations, no [object Object]
    scenes = data["scenes"]
    assert len(scenes) >= 8
    for sc in scenes[:8]:
        assert sc["duration"] > 0
        assert "[object Object]" not in sc["camera"]
        assert sc["imageUrl"]

    # Armies: 20 units in UNITS dict
    armies = data["armies"]
    assert len(armies) == 20
    a_by_id = {a["id"]: a for a in armies}
    assert a_by_id["ishida"]["side"] == "west" and a_by_id["ishida"]["count"] == 34
    assert a_by_id["ieyasu"]["side"] == "east" and a_by_id["ieyasu"]["count"] == 38
    assert a_by_id["ii"]["cavalry"] is True
    assert "kobayakawa" in a_by_id

    # SFX: catalog + 71 timeline cues
    sfx = data["sfx"]
    assert sfx["totalCues"] == 71
    assert len(sfx["catalog"]) >= 5
    for item in sfx["catalog"]:
        assert item["previewUrl"].startswith("/api/asset-review/sfx-audio/")


def test_sfx_audio_preview_endpoints():
    # Cached battle SFX
    r1 = client.get("/api/asset-review/sfx-audio/war_drum_horn")
    assert r1.status_code == 200
    assert "audio/wav" in r1.headers.get("content-type", "")
    assert len(r1.content) > 1000

    # Procedural foley synthesized on demand
    r2 = client.get("/api/asset-review/sfx-audio/whoosh")
    assert r2.status_code == 200
    assert "audio/wav" in r2.headers.get("content-type", "")
    assert len(r2.content) > 1000

    # Invalid slug rejected
    r3 = client.get("/api/asset-review/sfx-audio/../../etc/passwd")
    assert r3.status_code in (400, 404)


def test_comments_persistence_and_prompt_builder():
    comments_file = PROJECTS_DIR / SEKIGAHARA_ID / "review_comments.json"
    orig_content = comments_file.read_text(encoding="utf-8") if comments_file.is_file() else None
    try:
        payload = {
            "overall": "Make overall pacing slightly tighter.",
            "items": {
                "portrait:ieyasu": "Make armor darker and crest crisper.",
                "castle:mGifu": "Increase scale slightly so it stands out.",
                "scene:s03": "Extend night march by 2 seconds.",
                "army:ii": "Boost vermilion brightness on cavalry.",
                "sfx:war_drum_horn": "Lower gain slightly under voiceover.",
            },
        }
        r_save = client.put(f"/api/asset-review/projects/{SEKIGAHARA_ID}/comments", json=payload)
        assert r_save.status_code == 200
        assert r_save.json()["comment_count"] == 6

        r_build = client.post(f"/api/asset-review/projects/{SEKIGAHARA_ID}/build-edit-prompt", json={})
        assert r_build.status_code == 200
        prompt = r_build.json()["prompt"]
        assert SEKIGAHARA_ID in prompt
        assert "Make overall pacing slightly tighter." in prompt
        assert "德川家康" in prompt and "Make armor darker and crest crisper." in prompt
        assert "岐阜城" in prompt and "Increase scale slightly" in prompt
        assert "Scene 3" in prompt and "Extend night march by 2 seconds." in prompt
        assert "井伊直政" in prompt and "Boost vermilion brightness" in prompt
        assert "war_drum_horn" in prompt and "Lower gain slightly" in prompt
        assert "index.html:" in prompt
    finally:
        if orig_content is None:
            if comments_file.is_file():
                comments_file.unlink()
        else:
            comments_file.write_text(orig_content, encoding="utf-8")
