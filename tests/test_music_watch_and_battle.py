"""Tests for tech_futuristic removal, battle music category, and Lofi watch-folder auto-detect sync."""
from __future__ import annotations

import json
import struct
import wave
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import api_server
from api_routes.video_summary import Draft
from generators import antigravity_bridge as bridge
from generators.dual_host_remotion import list_ambient_music_tracks
from generators.music import (
    MUSIC_MOODS,
    auto_categorize_track,
    list_tracks,
    load_catalog,
    normalize_track_key,
    pick_track,
    sync_watch_folder,
)
from providers.typesafe_client import TypeSafeClient


def _write_tiny_wav(path: Path, duration_sec: float = 0.25, sr: int = 8000) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    n_samples = int(duration_sec * sr)
    data = struct.pack("<" + "h" * n_samples, *([0] * n_samples))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(data)


def test_tech_futuristic_removed_from_library_and_apis():
    assert not (Path("data/music/tech_futuristic")).exists()

    catalog = load_catalog("data/music")
    for track in catalog.get("tracks", []):
        assert "tech_futuristic" not in str(track.get("filename", "")).lower()
        assert str(track.get("category", "")).lower() != "tech_futuristic"

    for p in list_tracks("data/music"):
        assert "tech_futuristic" not in p.as_posix().lower()

    client = TestClient(api_server.app)
    res_tracks = client.get("/api/music/tracks")
    assert res_tracks.status_code == 200
    body = res_tracks.json()
    assert "battle" in body["categories"]
    for track in body["tracks"]:
        assert "tech_futuristic" not in str(track.get("filename", "")).lower()
        assert str(track.get("category", "")).lower() != "tech_futuristic"

    res_rc = client.get("/api/remotion-console/music-tracks")
    assert res_rc.status_code == 200
    rc_body = res_rc.json()
    assert "battle" in rc_body["categories"]
    for track in rc_body["tracks"]:
        assert "tech_futuristic" not in str(track.get("filename", "")).lower()
        assert str(track.get("category", "")).lower() != "tech_futuristic"

    dh_body = list_ambient_music_tracks()
    assert "battle" in dh_body["categories"]
    assert all("tech_futuristic" not in str(t.get("filename", "")).lower() for t in dh_body["tracks"])


def test_battle_category_and_auto_selection():
    assert "battle" in MUSIC_MOODS

    battle_tracks = list_tracks("data/music", category="battle")
    assert len(battle_tracks) >= 2
    assert all(p.parent.name == "battle" for p in battle_tracks)

    # Explicit preferred="battle" selects from battle/
    chosen_explicit = pick_track("data/music", key="t_exp", preferred="battle")
    assert chosen_explicit is not None
    assert chosen_explicit.parent.name == "battle"

    # Historical battle topics auto-select from battle/
    chosen_zh = pick_track("data/music", key="t_zh", topic="1600年關原之戰：家康如何翻盤")
    assert chosen_zh is not None
    assert chosen_zh.parent.name == "battle"

    chosen_en = pick_track("data/music", key="t_en", topic="Battle of Waterloo tactical summary")
    assert chosen_en is not None
    assert chosen_en.parent.name == "battle"

    # Non-battle metaphor topics must NOT auto-select battle/
    chosen_nonbattle = pick_track("data/music", key="t_non", topic="電動車價格戰解析")
    assert chosen_nonbattle is not None
    assert chosen_nonbattle.parent.name != "battle"


def test_typesafe_classifier_supports_battle():
    client = TypeSafeClient(api_key="test-key")
    with patch.object(client, "system_one", return_value={"category": {"choice": "battle"}}) as mock_s1:
        mood = client.classify_music_mood("Iron Siege March", "Epic war drums for battle video summary")
        assert mood == "battle"
        call_questions = mock_s1.call_args.kwargs["questions"]
        assert "battle" in call_questions["category"]["criteria"]


def test_categorize_endpoint_supports_battle(tmp_path, monkeypatch):
    data_dir = tmp_path / "data"
    music_dir = data_dir / "music"
    track_path = music_dir / "chill" / "Test_Track.wav"
    _write_tiny_wav(track_path)
    (music_dir / "catalog.json").write_text(json.dumps({
        "categories": {},
        "tracks": [{
            "id": "chill/Test_Track.wav",
            "filename": "chill/Test_Track.wav",
            "basename": "Test_Track.wav",
            "name": "Test Track",
            "category": "chill",
            "category_label": "Chill",
        }],
    }), encoding="utf-8")

    monkeypatch.setattr(api_server, "DATA_DIR", data_dir)
    client = TestClient(api_server.app)
    res = client.post("/api/music/categorize", json={
        "filename": "chill/Test_Track.wav",
        "mode": "manual",
        "mood": "battle",
    })
    assert res.status_code == 200
    assert res.json()["mood"] == "battle"

    updated_cat = json.loads((music_dir / "catalog.json").read_text(encoding="utf-8"))
    entry = updated_cat["tracks"][0]
    assert entry["category"] == "battle"
    assert entry["scene_tag"] == "battle"
    assert entry["manual_category_override"] is True


def test_watch_folder_auto_detect_categorize_dedup_and_idempotency(tmp_path):
    watch_dir = tmp_path / "Lofi"
    music_dir = tmp_path / "data_music"

    # Existing library tracks (underscore naming, one misfiled under chill, one manually overridden)
    _write_tiny_wav(music_dir / "chill" / "Ancient_Valor.wav")
    _write_tiny_wav(music_dir / "mysterious" / "National_Mystery__1.wav")
    _write_tiny_wav(music_dir / "chill" / "Manual_Keep.wav")
    (music_dir / "catalog.json").write_text(json.dumps({
        "categories": {},
        "tracks": [
            {
                "id": "chill/Ancient_Valor.wav",
                "filename": "chill/Ancient_Valor.wav",
                "basename": "Ancient_Valor.wav",
                "name": "Ancient Valor",
                "category": "chill",
                "category_label": "Chill",
            },
            {
                "id": "mysterious/National_Mystery__1.wav",
                "filename": "mysterious/National_Mystery__1.wav",
                "basename": "National_Mystery__1.wav",
                "name": "National Mystery 1",
                "category": "mysterious",
                "category_label": "Mysterious",
            },
            {
                "id": "chill/Manual_Keep.wav",
                "filename": "chill/Manual_Keep.wav",
                "basename": "Manual_Keep.wav",
                "name": "Manual Keep",
                "category": "chill",
                "category_label": "Chill",
                "manual_category_override": True,
            },
            {
                "id": "tech_futuristic/Stale_Track.mp3",
                "filename": "tech_futuristic/Stale_Track.mp3",
                "basename": "Stale_Track.mp3",
                "name": "Stale Track",
                "category": "tech_futuristic",
            },
        ],
    }), encoding="utf-8")

    # Watch folder contents
    _write_tiny_wav(watch_dir / "battle" / "Ancient Valor.wav")         # should reassign chill -> battle
    _write_tiny_wav(watch_dir / "battle" / "Manual Keep.wav")           # must respect manual override
    _write_tiny_wav(watch_dir / "serious" / "National Mystery (1).wav") # already present -> dedup
    _write_tiny_wav(watch_dir / "happy" / "Sunny Island.wav")           # new -> happy
    _write_tiny_wav(watch_dir / "quiet" / "Calm Desk.wav")              # new -> chill
    _write_tiny_wav(watch_dir / "sad" / "Rainy Alley.wav")              # new -> heavy
    _write_tiny_wav(watch_dir / "serious" / "Secret Pulse.wav")         # new -> mysterious
    _write_tiny_wav(watch_dir / "Iron Siege Battle.wav")                # root keyword -> battle
    (watch_dir / "battle" / "說明書.odt").write_bytes(b"ignored")

    assert normalize_track_key("National Mystery (1).wav") == normalize_track_key("National_Mystery__1.wav")
    assert auto_categorize_track(watch_dir / "Iron Siege Battle.wav", watch_dir, use_ai=False) == ("battle", "keywords")
    assert auto_categorize_track(watch_dir / "happy" / "Sunny Island.wav", watch_dir, use_ai=False) == ("happy", "subfolder")
    assert auto_categorize_track(watch_dir / "quiet" / "Calm Desk.wav", watch_dir, use_ai=False) == ("chill", "subfolder")
    assert auto_categorize_track(watch_dir / "sad" / "Rainy Alley.wav", watch_dir, use_ai=False) == ("heavy", "subfolder")
    assert auto_categorize_track(watch_dir / "serious" / "Secret Pulse.wav", watch_dir, use_ai=False) == ("mysterious", "subfolder")

    res1 = sync_watch_folder(watch_dir=watch_dir, directory=music_dir, use_ai=False)
    assert res1["error"] is None
    assert res1["total_source_tracks"] == 8  # .odt ignored

    added_map = {Path(item["filename"]).name: item["category"] for item in res1["added"]}
    assert added_map == {
        "Sunny Island.wav": "happy",
        "Calm Desk.wav": "chill",
        "Rainy Alley.wav": "heavy",
        "Secret Pulse.wav": "mysterious",
        "Iron Siege Battle.wav": "battle",
    }
    assert len(res1["reassigned"]) == 1
    assert res1["reassigned"][0]["from"] == "chill/Ancient_Valor.wav"
    assert res1["reassigned"][0]["to"] == "battle/Ancient_Valor.wav"

    assert (music_dir / "battle" / "Ancient_Valor.wav").is_file()
    assert not (music_dir / "chill" / "Ancient_Valor.wav").exists()
    assert (music_dir / "chill" / "Manual_Keep.wav").is_file()
    assert not (music_dir / "battle" / "Manual_Keep.wav").exists()

    cat_after = json.loads((music_dir / "catalog.json").read_text(encoding="utf-8"))
    assert all("tech_futuristic" not in t.get("filename", "") for t in cat_after["tracks"])
    assert "battle" in cat_after["categories"]
    for t in cat_after["tracks"]:
        if t.get("source") == "local_lofi_watch" and t.get("basename") != "Ancient_Valor.wav":
            assert t["instrumental"] is True
            assert t["vocals"] is False
            assert t["is_voiceover_ready"] is True
            assert t["is_distracting"] is False
            assert t["distraction_prob"] <= 0.20
            assert t["loop_friendly"] is True

    # Repeat sync must be fully idempotent
    res2 = sync_watch_folder(watch_dir=watch_dir, directory=music_dir, use_ai=False)
    assert res2["added"] == []
    assert res2["reassigned"] == []
    assert res2["skipped"] == 8


def test_video_summary_battle_category_and_ui_wiring():
    draft = Draft(
        scenes=[{"title": "Battle of Sekigahara", "start": 0, "end": 10}],
        music_mode="auto",
        music_category="battle",
    )
    assert draft.music_category == "battle"

    prompt = bridge.build_antigravity_prompt(
        "video_summary_studio",
        "關原之戰戰役總結",
        Path("projects/specs/test_battle.json"),
        {
            "source_url": "https://youtu.be/L8HdlknRkA4",
            "framework": "editorial_split",
            "music": {"mode": "auto", "category": "battle", "db": -21, "lowpass_hz": 2200},
        },
    )
    assert "data/music/battle/" in prompt
    assert "僅於旁白段落播放" in prompt

    client = TestClient(api_server.app)
    spec_res = client.post("/api/video-summary/antigravity-spec", data={
        "url": "https://youtu.be/L8HdlknRkA4",
        "music_mode": "auto",
        "music_category": "battle",
        "framework": "editorial_split",
    })
    assert spec_res.status_code == 200
    spec_path = Path(spec_res.json()["spec_path"])
    saved = json.loads(spec_path.read_text(encoding="utf-8"))
    saved_spec = saved.get("spec") if "spec" in saved else saved
    assert saved_spec["music"]["category"] == "battle"
    # Clean up generated test spec
    spec_path.unlink(missing_ok=True)

    vs_html = Path("ui/video-summary.html").read_text(encoding="utf-8")
    vs_js = Path("ui/video-summary.js").read_text(encoding="utf-8")
    index_html = Path("ui/index.html").read_text(encoding="utf-8")
    app_js = Path("ui/app.js").read_text(encoding="utf-8")
    events_js = Path("ui/events.js").read_text(encoding="utf-8")

    assert 'id="music_category"' in vs_html
    assert 'value="battle"' in vs_html
    assert "music_category" in vs_js
    assert 'value="battle"' in index_html
    assert 'sync_lofi_watch_folder' in index_html
    assert 'sync_lofi_watch_folder' in events_js
    assert "syncLofiWatchFolder" in app_js
    assert "Deliberate_Thought.mp3" not in app_js
    assert "'battle':" in app_js
