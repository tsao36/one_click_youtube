"""Offline regression tests for clean Google Maps Satellite terrain defaults."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml
from PIL import Image

from generators.antigravity_bridge import (
    _build_dynamic_animation_craft_block,
    _build_explainer_cinematic_craft_block,
    get_cinematic_craft_config,
)

ROOT = Path(__file__).resolve().parent.parent
REF_REL = "data/terrain/battle_terrain_reference_google_satellite.jpg"


def _require_satellite_terrain():
    np = pytest.importorskip("numpy")
    from core import satellite_terrain

    return np, satellite_terrain


def _make_fake_downloader(np):
    """Return a deterministic offline stub for ``_download_cached``."""

    def _fake_download_cached(url: str, cache_path: Path) -> Path:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        if "lyrs=s" in url:
            # Vivid forested green left, urban neutral gray middle, river blue-teal right
            arr = np.zeros((512, 512, 3), dtype=np.uint8)
            arr[:, :170] = [28, 76, 36]       # mountain forest
            arr[:, 170:360] = [132, 130, 126] # urban plain
            arr[:, 360:] = [24, 92, 128]      # river / water
            Image.fromarray(arr, mode="RGB").save(cache_path, "JPEG", quality=98)
        elif "terrarium" in url:
            # Smooth elevation ramp in AWS Terrarium encoding: (R*256 + G + B/256) - 32768
            y = np.linspace(0.0, 420.0, 256, dtype=np.float32)[:, None]
            x = np.linspace(0.0, 180.0, 256, dtype=np.float32)[None, :]
            elev = np.broadcast_to(y + x + 32768.0, (256, 256))
            r = np.floor(elev / 256.0).astype(np.uint8)
            g = np.floor(elev - r.astype(np.float32) * 256.0).astype(np.uint8)
            b = np.zeros_like(r)
            rgb = np.stack([r, g, b], axis=-1)
            Image.fromarray(rgb, mode="RGB").save(cache_path, "PNG")
        else:
            raise AssertionError(f"Unexpected URL: {url}")
        return cache_path

    return _fake_download_cached


def test_battle_terrain_reference_image_exists_and_is_valid():
    ref_path = ROOT / REF_REL
    assert ref_path.is_file(), f"Missing reference image: {ref_path}"
    with Image.open(ref_path) as im:
        width, height = im.size
        assert im.mode == "RGB"
        assert width >= 1000
        assert height >= 500


def test_fetch_satellite_and_dem_defaults_to_clean_raw_true_color(monkeypatch, tmp_path):
    np, satellite_terrain = _require_satellite_terrain()
    monkeypatch.setattr(satellite_terrain, "_download_cached", _make_fake_downloader(np))
    meta = satellite_terrain.fetch_satellite_and_dem(
        name="nobi_test",
        min_lat=35.0,
        max_lat=35.4,
        min_lon=136.6,
        max_lon=137.2,
        zoom=10,
        out_dir=tmp_path,
        out_size=640,
        dem_size=128,
    )
    assert meta["grading"] == "raw"
    assert meta["default_texture"] == "nobi_test_sat_raw.jpg"
    assert "sat_raw" in meta["files"]
    assert "dem" in meta["files"]
    assert "sat_graded" not in meta["files"]
    assert not (tmp_path / "nobi_test_sat_graded.jpg").exists()
    assert (tmp_path / "nobi_test_sat_raw.jpg").is_file()
    assert (tmp_path / "nobi_test_dem.png").is_file()
    assert (tmp_path / "nobi_test_meta.json").is_file()

    with Image.open(tmp_path / "nobi_test_sat_raw.jpg") as im:
        arr = np.asarray(im, dtype=np.float32)
    # Green and blue channels remain strongly distinguishable (no sepia/parchment wash)
    assert np.mean(arr[..., 1] - arr[..., 0]) > -20.0
    assert np.percentile(arr[..., 2] - arr[..., 0], 90) > 40.0
    assert np.percentile(arr[..., 1] - arr[..., 0], 90) > 20.0


def test_fetch_satellite_and_dem_widescreen_16_9_and_landmarks(monkeypatch, tmp_path):
    np, satellite_terrain = _require_satellite_terrain()
    monkeypatch.setattr(satellite_terrain, "_download_cached", _make_fake_downloader(np))
    meta = satellite_terrain.fetch_satellite_and_dem(
        name="wide_battle",
        min_lat=35.0,
        max_lat=35.4,
        min_lon=136.6,
        max_lon=137.2,
        zoom=10,
        out_dir=tmp_path,
        out_size=1280,
        dem_size=256,
        world_span=32.0,
        target_aspect_ratio=16 / 9,
        landmarks={"center_castle": (35.2, 136.9)},
    )
    assert meta["out_width"] == 1280
    assert meta["out_height"] == 720
    assert abs((meta["world_span_x"] / meta["world_span_z"]) - (16 / 9)) < 0.01
    with Image.open(tmp_path / "wide_battle_sat_raw.jpg") as im:
        assert im.size == (1280, 720)
    with Image.open(tmp_path / "wide_battle_dem.png") as dm:
        assert dm.size == (256, 144)
    lm = meta["landmarks"]["center_castle"]
    assert 0.0 <= lm["u"] <= 1.0
    assert 0.0 <= lm["v"] <= 1.0


def test_fetch_satellite_and_dem_natural_and_legacy_strong_modes(monkeypatch, tmp_path):
    np, satellite_terrain = _require_satellite_terrain()
    monkeypatch.setattr(satellite_terrain, "_download_cached", _make_fake_downloader(np))
    nat = satellite_terrain.fetch_satellite_and_dem(
        name="nat_test",
        min_lat=35.0,
        max_lat=35.4,
        min_lon=136.6,
        max_lon=137.2,
        zoom=10,
        out_dir=tmp_path / "nat",
        out_size=320,
        dem_size=64,
        grading="natural",
    )
    assert nat["grading"] == "natural"
    assert nat["default_texture"] == "nat_test_sat_natural.jpg"
    assert (tmp_path / "nat" / "nat_test_sat_natural.jpg").is_file()
    with Image.open(tmp_path / "nat" / "nat_test_sat_natural.jpg") as im:
        arr = np.asarray(im, dtype=np.float32)
    assert np.percentile(arr[..., 2] - arr[..., 0], 90) > 40.0
    assert np.percentile(arr[..., 1] - arr[..., 0], 90) > 20.0

    legacy = satellite_terrain.fetch_satellite_and_dem(
        name="legacy_test",
        min_lat=35.0,
        max_lat=35.4,
        min_lon=136.6,
        max_lon=137.2,
        zoom=10,
        out_dir=tmp_path / "legacy",
        out_size=320,
        dem_size=64,
        grading="strong",
    )
    assert legacy["grading"] == "strong"
    assert legacy["default_texture"] == "legacy_test_sat_graded.jpg"
    assert (tmp_path / "legacy" / "legacy_test_sat_graded.jpg").is_file()


def test_satellite_terrain_cli_single_region_16_9(monkeypatch, tmp_path, capsys):
    np, satellite_terrain = _require_satellite_terrain()
    monkeypatch.setattr(satellite_terrain, "_download_cached", _make_fake_downloader(np))
    rc = satellite_terrain.main([
        "--name", "nobi_intro",
        "--min-lat", "35.0",
        "--max-lat", "35.4",
        "--min-lon", "136.6",
        "--max-lon", "137.2",
        "--zoom", "10",
        "--aspect", "16:9",
        "--out-dir", str(tmp_path),
        "--out-size", "640",
        "--dem-size", "128",
    ])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["default_texture"] == "nobi_intro_sat_raw.jpg"
    with Image.open(tmp_path / "nobi_intro_sat_raw.jpg") as im:
        assert im.size == (640, 360)


def test_settings_bridge_and_docs_mandate_clean_google_satellite_terrain():
    cfg = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))
    anim = cfg["animation"]
    assert anim["battle_terrain_style"] == "google_satellite_clean"
    assert anim["battle_terrain_reference_image"] == REF_REL
    assert anim["strong_historical_sat_grading"] is False
    assert anim["tier1_real_dem_terrain"] is True

    craft = get_cinematic_craft_config({})
    assert craft["battle_terrain_style"] == "google_satellite_clean"
    assert craft["battle_terrain_reference_image"] == REF_REL
    assert craft["strong_historical_sat_grading"] is False
    assert craft["tier1_real_dem_terrain"] is True

    for blk in (
        _build_explainer_cinematic_craft_block(),
        _build_dynamic_animation_craft_block(is_short=False),
        _build_dynamic_animation_craft_block(is_short=True),
    ):
        assert REF_REL in blk
        assert "sat_raw.jpg" in blk
        assert "core/satellite_terrain.py" in blk
        assert "強歷史校色" not in blk

    for rel in (
        "explainer-video/skills/explainer-video/SKILL.md",
        "explainer-video/skills/explainer-video/references/director-playbook.md",
        "explainer-video/styles/battle-map-tactics/STYLE.md",
    ):
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert REF_REL in text, rel
        assert "sat_raw.jpg" in text, rel
        assert "core/satellite_terrain.py" in text, rel
        assert 'strength="strong"' not in text, rel
