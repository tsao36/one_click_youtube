"""Aspect-ratio-locked Web Mercator slippy-map tile grid and projection helpers.

Prevents stretched or squashed map mosaics by expanding the bounding box around its
center to match ``target_aspect_ratio`` BEFORE computing integer tile indices, so
the final crop never clamps against mosaic edges.
"""

from __future__ import annotations

import math
from typing import Any

_MAX_MERCATOR_LAT = 85.05112878
_ASPECT_TOLERANCE = 0.005


def latlon_to_tile_xy(lat: float, lon: float, zoom: int) -> tuple[float, float]:
    """Convert WGS84 ``(lat, lon)`` degrees to fractional Web Mercator tile ``(x, y)``."""
    if zoom < 0:
        raise ValueError(f"zoom must be >= 0, got {zoom}")
    n = 1 << int(zoom)
    clamped_lat = max(-_MAX_MERCATOR_LAT, min(_MAX_MERCATOR_LAT, float(lat)))
    lat_rad = math.radians(clamped_lat)
    tx = (float(lon) + 180.0) / 360.0 * n
    ty = (1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n
    return tx, ty


def compute_aspect_locked_tile_grid(
    min_lat: float,
    max_lat: float,
    min_lon: float,
    max_lon: float,
    zoom: int,
    target_aspect_ratio: float,
    *,
    tile_size: int = 512,
    pad_frac: float = 0.06,
) -> dict[str, Any]:
    """Compute an un-clamped tile mosaic grid and exact crop matching ``target_aspect_ratio``.

    Expands the Mercator bounding box around its center along whichever axis is shorter
    BEFORE deriving integer ``tx_min..tx_max`` and ``ty_min..ty_max`` bounds, guaranteeing
    strict 1:1 map proportions when the crop is rendered into a panel of ratio
    ``target_aspect_ratio``.
    """
    if min_lat >= max_lat:
        raise ValueError(f"min_lat ({min_lat}) must be < max_lat ({max_lat})")
    if min_lon >= max_lon:
        raise ValueError(f"min_lon ({min_lon}) must be < max_lon ({max_lon})")
    if target_aspect_ratio <= 0:
        raise ValueError(f"target_aspect_ratio must be > 0, got {target_aspect_ratio}")
    if tile_size <= 0:
        raise ValueError(f"tile_size must be > 0, got {tile_size}")
    if pad_frac < 0:
        raise ValueError(f"pad_frac must be >= 0, got {pad_frac}")

    t_left_raw, t_top_raw = latlon_to_tile_xy(max_lat, min_lon, zoom)
    t_right_raw, t_bottom_raw = latlon_to_tile_xy(min_lat, max_lon, zoom)
    t_left = min(t_left_raw, t_right_raw)
    t_right = max(t_left_raw, t_right_raw)
    t_top = min(t_top_raw, t_bottom_raw)
    t_bottom = max(t_top_raw, t_bottom_raw)

    cx = (t_left + t_right) / 2.0
    cy = (t_top + t_bottom) / 2.0
    span_x = (t_right - t_left) * (1.0 + 2.0 * pad_frac)
    span_y = (t_bottom - t_top) * (1.0 + 2.0 * pad_frac)

    if span_x / span_y < target_aspect_ratio:
        span_x = span_y * target_aspect_ratio
    else:
        span_y = span_x / target_aspect_ratio

    crop_t_left = cx - span_x / 2.0
    crop_t_right = cx + span_x / 2.0
    crop_t_top = cy - span_y / 2.0
    crop_t_bottom = cy + span_y / 2.0

    tx_min = math.floor(crop_t_left)
    tx_max = max(tx_min, math.ceil(crop_t_right) - 1)
    ty_min = math.floor(crop_t_top)
    ty_max = max(ty_min, math.ceil(crop_t_bottom) - 1)

    cols = tx_max - tx_min + 1
    rows = ty_max - ty_min + 1
    mosaic_w = cols * tile_size
    mosaic_h = rows * tile_size

    x0 = (crop_t_left - tx_min) * tile_size
    y0 = (crop_t_top - ty_min) * tile_size
    x1 = (crop_t_right - tx_min) * tile_size
    y1 = (crop_t_bottom - ty_min) * tile_size

    assert -1e-6 <= x0 < x1 <= mosaic_w + 1e-6, (
        f"Horizontal crop out of mosaic bounds: ({x0}, {x1}) vs {mosaic_w}"
    )
    assert -1e-6 <= y0 < y1 <= mosaic_h + 1e-6, (
        f"Vertical crop out of mosaic bounds: ({y0}, {y1}) vs {mosaic_h}"
    )

    crop_aspect_ratio = (x1 - x0) / (y1 - y0)
    assert abs(crop_aspect_ratio - target_aspect_ratio) < _ASPECT_TOLERANCE, (
        f"Crop aspect ratio {crop_aspect_ratio:.6f} diverges from target "
        f"{target_aspect_ratio:.6f}"
    )

    return {
        "zoom": int(zoom),
        "tile_size": int(tile_size),
        "tx_min": int(tx_min),
        "tx_max": int(tx_max),
        "ty_min": int(ty_min),
        "ty_max": int(ty_max),
        "cols": int(cols),
        "rows": int(rows),
        "mosaic_w": int(mosaic_w),
        "mosaic_h": int(mosaic_h),
        "crop_box": (x0, y0, x1, y1),
        "crop_aspect_ratio": float(crop_aspect_ratio),
        "target_aspect_ratio": float(target_aspect_ratio),
    }


def project_latlon_to_panel(
    lat: float,
    lon: float,
    grid: dict[str, Any],
    panel_box: tuple[float, float, float, float],
) -> tuple[float, float]:
    """Project WGS84 ``(lat, lon)`` to exact pixel coordinates inside ``panel_box``."""
    tx, ty = latlon_to_tile_xy(lat, lon, int(grid["zoom"]))
    tile_size = float(grid["tile_size"])
    mx = (tx - float(grid["tx_min"])) * tile_size
    my = (ty - float(grid["ty_min"])) * tile_size

    cx0, cy0, cx1, cy1 = grid["crop_box"]
    px0, py0, px1, py1 = panel_box

    u = (mx - cx0) / (cx1 - cx0)
    v = (my - cy0) / (cy1 - cy0)
    return px0 + u * (px1 - px0), py0 + v * (py1 - py0)
