"""Tests for strict 1:1 aspect-ratio-locked Web Mercator tile grids."""

from __future__ import annotations

import pytest

from core.map_tiles import (
    compute_aspect_locked_tile_grid,
    latlon_to_tile_xy,
    project_latlon_to_panel,
)


def test_inuyama_to_okazaki_landscape_panel_unclamped_and_true_proportion():
    panel_w, panel_h = 1128, 898
    target_ar = panel_w / panel_h

    grid = compute_aspect_locked_tile_grid(
        min_lat=34.95633,
        max_lat=35.38832,
        min_lon=136.8815,
        max_lon=137.15878,
        zoom=11,
        target_aspect_ratio=target_ar,
        tile_size=512,
        pad_frac=0.06,
    )

    assert grid["tx_max"] - grid["tx_min"] + 1 >= 5
    assert abs(grid["crop_aspect_ratio"] - target_ar) < 0.005

    x0, y0, x1, y1 = grid["crop_box"]
    assert 0.0 <= x0 < x1 <= grid["mosaic_w"]
    assert 0.0 <= y0 < y1 <= grid["mosaic_h"]

    # Equal pixel distances in x and y should map identically to panel pixels.
    ratio_mosaic = (x1 - x0) / (y1 - y0)
    assert abs(ratio_mosaic - target_ar) < 0.005


def test_osaka_to_tokyo_portrait_panel_expands_vertically():
    target_ar = 9.0 / 16.0

    grid = compute_aspect_locked_tile_grid(
        min_lat=34.6937,
        max_lat=35.6762,
        min_lon=135.5023,
        max_lon=139.6503,
        zoom=8,
        target_aspect_ratio=target_ar,
        tile_size=512,
        pad_frac=0.06,
    )

    assert grid["rows"] > grid["cols"]
    assert abs(grid["crop_aspect_ratio"] - target_ar) < 0.005

    x0, y0, x1, y1 = grid["crop_box"]
    assert 0.0 <= x0 < x1 <= grid["mosaic_w"]
    assert 0.0 <= y0 < y1 <= grid["mosaic_h"]


def test_project_latlon_to_panel_keeps_points_inside_bounds_and_ordered():
    panel_box = (100.0, 120.0, 1228.0, 1018.0)
    target_ar = (panel_box[2] - panel_box[0]) / (panel_box[3] - panel_box[1])

    points = {
        "inuyama": (35.38832, 136.93925),
        "komaki": (35.29250, 136.91360),
        "obata": (35.20521, 136.96751),
        "nagakute": (35.17345, 137.04792),
        "iwasaki": (35.14508, 137.04256),
        "okazaki": (34.95633, 137.15878),
        "nagoya": (35.17090, 136.88150),
    }

    grid = compute_aspect_locked_tile_grid(
        min_lat=min(lat for lat, _ in points.values()),
        max_lat=max(lat for lat, _ in points.values()),
        min_lon=min(lon for _, lon in points.values()),
        max_lon=max(lon for _, lon in points.values()),
        zoom=11,
        target_aspect_ratio=target_ar,
        tile_size=512,
        pad_frac=0.06,
    )

    projected = {
        name: project_latlon_to_panel(lat, lon, grid, panel_box)
        for name, (lat, lon) in points.items()
    }

    px0, py0, px1, py1 = panel_box
    for name, (px, py) in projected.items():
        assert px0 < px < px1, f"{name} x={px} outside ({px0}, {px1})"
        assert py0 < py < py1, f"{name} y={py} outside ({py0}, {py1})"

    # North-to-south and west-to-east ordering preserved.
    assert projected["inuyama"][1] < projected["okazaki"][1]
    assert projected["nagoya"][0] < projected["okazaki"][0]


def test_latlon_to_tile_xy_validation():
    with pytest.raises(ValueError):
        latlon_to_tile_xy(35.0, 137.0, -1)
    with pytest.raises(ValueError):
        compute_aspect_locked_tile_grid(35.5, 35.0, 136.0, 137.0, 10, 1.0)
    with pytest.raises(ValueError):
        compute_aspect_locked_tile_grid(35.0, 35.5, 137.0, 136.0, 10, 1.0)
    with pytest.raises(ValueError):
        compute_aspect_locked_tile_grid(35.0, 35.5, 136.0, 137.0, 10, 0.0)
