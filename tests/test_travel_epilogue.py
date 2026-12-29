"""Tests for reusable historical battlefield travel guide epilogue builder."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.map_tiles import compute_aspect_locked_tile_grid, project_latlon_to_panel
from core.travel_epilogue import (
    CANVAS_H,
    CANVAS_W,
    PANEL_BOX,
    build_base_canvas,
    has_travel_epilogue_artifact,
    is_historical_battle_topic,
    load_epilogue_fonts,
    normalize_travel_epilogue_spec,
    render_travel_epilogue_frame,
)
from core.video_quality_review import _audit_packaging


def _sample_battle_stops(count: int = 6) -> list[dict]:
    stops = [
        {
            "id": "overview",
            "title": "戰場一日交通總覽",
            "subtitle": "現代交通對照",
            "battle_role": "從北至南涵蓋關鍵據點。",
            "station": "主要轉乘樞紐",
            "from_nagoya": "全區車程 30–45 分鐘內",
            "highlight": "建議先走主戰場核心。",
            "narration": "以下整理這場戰役的現代古戰場巡禮路線與交通方式。",
            "lat": None,
            "lon": None,
        }
    ]
    coords = [
        (35.38832, 136.93925, "犬山城"),
        (35.29250, 136.91360, "小牧山"),
        (35.20521, 136.96751, "小幡城跡"),
        (35.17345, 137.04792, "長久手古戰場"),
        (35.14508, 137.04256, "岩崎城"),
        (34.95633, 137.15878, "岡崎城"),
    ]
    for idx, (lat, lon, title) in enumerate(coords[:count], start=1):
        stops.append({
            "id": f"stop_{idx}",
            "title": title,
            "subtitle": f"站點 {idx} 副標",
            "battle_role": f"第 {idx} 號戰役要地。",
            "station": "示範車站步行 10 分",
            "from_hub": "特急約 30 分鐘",
            "highlight": "現存土壘與歷史館。",
            "narration": f"第{idx}站是{title}，交通方便。",
            "lat": lat,
            "lon": lon,
        })
    return stops


def test_is_historical_battle_topic_detection():
    # Positives
    assert is_historical_battle_topic("日本戰國時代 小牧・長久手之戰") is True
    assert is_historical_battle_topic("1600年關原之戰：家康如何翻盤") is True
    assert is_historical_battle_topic("三國赤壁之戰") is True
    assert is_historical_battle_topic("Battle of Waterloo tactical analysis") is True
    assert is_historical_battle_topic("Siege of Vienna 1683") is True
    assert is_historical_battle_topic("Generic Topic", style_id="battle-map-tactics") is True

    # Negatives (must not false-positive on tech/business "war" titles)
    assert is_historical_battle_topic("為何台灣半導體這麼強？") is False
    assert is_historical_battle_topic("陪伴25年的Suica企鵝為何退場？") is False
    assert is_historical_battle_topic("電動車價格戰解析") is False
    assert is_historical_battle_topic("美中晶片大戰與供應鏈重組") is False


def test_normalize_spec_auto_bounds_zoom_and_labels(tmp_path):
    raw = {
        "title": "關原之戰 1600 → 現代實景地圖",
        "hub": {"name": "名古屋駅", "lat": 35.1709, "lon": 136.8815},
        "stops": _sample_battle_stops(6),
    }
    spec = normalize_travel_epilogue_spec(raw, project_dir=tmp_path)

    pw = PANEL_BOX[2] - PANEL_BOX[0]
    ph = PANEL_BOX[3] - PANEL_BOX[1]
    grid = compute_aspect_locked_tile_grid(
        min_lat=spec["map"]["bounds"]["min_lat"],
        max_lat=spec["map"]["bounds"]["max_lat"],
        min_lon=spec["map"]["bounds"]["min_lon"],
        max_lon=spec["map"]["bounds"]["max_lon"],
        zoom=spec["map"]["zoom"],
        target_aspect_ratio=pw / ph,
        tile_size=spec["map"]["tile_size"],
        pad_frac=spec["map"]["pad_frac"],
    )
    assert grid["cols"] <= 6
    assert grid["rows"] <= 6
    assert abs(grid["crop_aspect_ratio"] - (pw / ph)) < 0.005

    # Legacy from_nagoya alias normalized into from_hub
    assert spec["stops"][0]["index"] == 0
    assert spec["stops"][0]["badge"] == "現代巡禮"
    assert spec["stops"][0]["from_hub"] == "全區車程 30–45 分鐘內"
    assert spec["stops"][1]["index"] == 1
    assert spec["stops"][1]["badge"] == "1 / 6"
    assert spec["stops"][1]["short_label"] == "1 犬山"
    assert spec["stops"][6]["badge"] == "6 / 6"

    # Single-site min-span guard + hub=None mode
    single_raw = {
        "title": "Single Site Battle",
        "hub": None,
        "stops": [
            {
                "id": "waterloo",
                "title": "Waterloo Battlefield",
                "battle_role": "Decisive 1815 clash.",
                "station": "Braine-l'Alleud Station",
                "highlight": "Lion's Mound.",
                "narration": "Visit Waterloo today.",
                "lat": 50.6801,
                "lon": 4.4121,
            }
        ],
    }
    single_spec = normalize_travel_epilogue_spec(single_raw)
    b = single_spec["map"]["bounds"]
    assert single_spec["hub"] is None
    assert (b["max_lat"] - b["min_lat"]) >= 0.0199
    assert (b["max_lon"] - b["min_lon"]) >= 0.0199
    assert single_spec["stops"][0]["short_label"] == "1 Waterl"


def test_render_travel_epilogue_frame_offline():
    pw = PANEL_BOX[2] - PANEL_BOX[0]
    ph = PANEL_BOX[3] - PANEL_BOX[1]
    target_ar = pw / ph
    fonts = load_epilogue_fonts()

    # Case 1: hub-enabled 6-stop spec
    spec_hub = normalize_travel_epilogue_spec({
        "title": "小牧・長久手之戰 現代交通",
        "hub": {"name": "名古屋駅", "lat": 35.1709, "lon": 136.8815},
        "stops": _sample_battle_stops(6),
    })
    b = spec_hub["map"]["bounds"]
    grid = compute_aspect_locked_tile_grid(
        b["min_lat"], b["max_lat"], b["min_lon"], b["max_lon"],
        spec_hub["map"]["zoom"], target_ar,
        tile_size=spec_hub["map"]["tile_size"], pad_frac=spec_hub["map"]["pad_frac"],
    )
    assert abs(grid["crop_aspect_ratio"] - target_ar) < 0.005

    synth_panel = Image.new("RGB", (pw, ph), (220, 218, 206))
    hub_px = project_latlon_to_panel(spec_hub["hub"]["lat"], spec_hub["hub"]["lon"], grid, PANEL_BOX)
    pin_pts = {
        st["id"]: project_latlon_to_panel(st["lat"], st["lon"], grid, PANEL_BOX)
        for st in spec_hub["stops"]
        if st["lat"] is not None
    }
    base_hub = build_base_canvas(synth_panel, spec_hub, hub_px, fonts)
    cur_stop = {**spec_hub["stops"][1], "slide_start": 0.0, "slide_end": 5.0, "voice_start": 0.2, "voice_end": 4.2}
    frame_hub = render_travel_epilogue_frame(base_hub, spec_hub, spec_hub["stops"], cur_stop, 1.5, hub_px, pin_pts, fonts)
    assert frame_hub.size == (CANVAS_W, CANVAS_H)
    assert frame_hub.mode == "RGB"

    # Case 2: hub=None 3-stop spec (consecutive trail route)
    spec_no_hub = normalize_travel_epilogue_spec({
        "title": "無樞紐路線測試",
        "hub": None,
        "stops": _sample_battle_stops(3)[1:],
    })
    b2 = spec_no_hub["map"]["bounds"]
    grid2 = compute_aspect_locked_tile_grid(
        b2["min_lat"], b2["max_lat"], b2["min_lon"], b2["max_lon"],
        spec_no_hub["map"]["zoom"], target_ar,
        tile_size=spec_no_hub["map"]["tile_size"], pad_frac=spec_no_hub["map"]["pad_frac"],
    )
    pin_pts2 = {
        st["id"]: project_latlon_to_panel(st["lat"], st["lon"], grid2, PANEL_BOX)
        for st in spec_no_hub["stops"]
    }
    base_no_hub = build_base_canvas(synth_panel, spec_no_hub, None, fonts)
    cur_stop2 = {**spec_no_hub["stops"][1], "slide_start": 0.0, "slide_end": 5.0, "voice_start": 0.2, "voice_end": 4.2}
    frame_no_hub = render_travel_epilogue_frame(base_no_hub, spec_no_hub, spec_no_hub["stops"], cur_stop2, 1.0, None, pin_pts2, fonts)
    assert frame_no_hub.size == (CANVAS_W, CANVAS_H)
    assert frame_no_hub.mode == "RGB"


def _make_fake_project(proj_dir: Path, *, topic: str, title: str, settings: dict) -> SimpleNamespace:
    proj_dir.mkdir(parents=True, exist_ok=True)
    # Create a tiny valid thumbnail so thumbnail check doesn't clutter results
    out_dir = proj_dir / "output"
    out_dir.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (1280, 720), (30, 30, 30)).save(out_dir / "thumbnail.png")

    data = SimpleNamespace(
        topic=topic,
        title=title,
        settings=settings,
        outputs={"thumbnail": "output/thumbnail.png"},
    )
    return SimpleNamespace(
        dir=proj_dir,
        data=data,
        path=lambda *parts: proj_dir.joinpath(*parts),
    )


def test_has_travel_epilogue_artifact_and_quality_review(tmp_path):
    empty_dir = tmp_path / "empty"
    empty_dir.mkdir()
    assert has_travel_epilogue_artifact(empty_dir)[0] is False

    # Artifact 1: travel_epilogue.json
    d1 = tmp_path / "p_json"
    d1.mkdir()
    (d1 / "travel_epilogue.json").write_text(json.dumps({"stops": []}), encoding="utf-8")
    assert has_travel_epilogue_artifact(d1)[0] is True

    # Artifact 2: work/travel_epilogue.mp4
    d2 = tmp_path / "p_mp4"
    (d2 / "work").mkdir(parents=True)
    (d2 / "work" / "travel_epilogue.mp4").write_bytes(b"mp4")
    assert has_travel_epilogue_artifact(d2)[0] is True

    # Artifact 3: youtube_metadata.md marker
    d3 = tmp_path / "p_md"
    d3.mkdir()
    (d3 / "youtube_metadata.md").write_text("09:38 古戰場現代巡禮與交通指南\n", encoding="utf-8")
    assert has_travel_epilogue_artifact(d3)[0] is True

    # Quality review: missing on battle project -> warning
    p_missing = _make_fake_project(
        tmp_path / "battle_missing",
        topic="1600年關原之戰",
        title="關原之戰為何一日決定天下？",
        settings={"aspect_ratio": "16:9"},
    )
    _, checks_m, findings_m = _audit_packaging(p_missing)
    ep_checks_m = [c for c in checks_m if c["title"] == "Historical battle travel guide epilogue"]
    assert len(ep_checks_m) == 1 and ep_checks_m[0]["status"] == "warning"
    assert any("古戰場現代巡禮與交通指南" in f["title"] for f in findings_m)

    # Quality review: present on battle project -> pass
    p_present = _make_fake_project(
        tmp_path / "battle_present",
        topic="1600年關原之戰",
        title="關原之戰為何一日決定天下？",
        settings={"aspect_ratio": "16:9"},
    )
    (p_present.dir / "travel_epilogue.json").write_text("{}", encoding="utf-8")
    _, checks_p, findings_p = _audit_packaging(p_present)
    ep_checks_p = [c for c in checks_p if c["title"] == "Historical battle travel guide epilogue"]
    assert len(ep_checks_p) == 1 and ep_checks_p[0]["status"] == "pass"
    assert not any("古戰場現代巡禮與交通指南" in f["title"] for f in findings_p)

    # Quality review: skipped when opted out
    p_optout = _make_fake_project(
        tmp_path / "battle_optout",
        topic="1600年關原之戰",
        title="關原之戰為何一日決定天下？",
        settings={"aspect_ratio": "16:9", "travel_guide_epilogue_historical": False},
    )
    _, checks_o, _ = _audit_packaging(p_optout)
    assert not any(c["title"] == "Historical battle travel guide epilogue" for c in checks_o)

    # Quality review: skipped on non-battle topic
    p_nonbattle = _make_fake_project(
        tmp_path / "nonbattle",
        topic="為何台灣半導體這麼強？",
        title="台灣半導體為何世界第一？",
        settings={"aspect_ratio": "16:9"},
    )
    _, checks_n, _ = _audit_packaging(p_nonbattle)
    assert not any(c["title"] == "Historical battle travel guide epilogue" for c in checks_n)
