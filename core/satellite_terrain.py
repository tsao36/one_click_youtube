"""Real Google Maps Satellite + Real 3D DEM terrain asset builder.

Uses strict Web Mercator aspect-ratio locking via ``core.map_tiles`` so every
battlefield texture and heightfield preserves exact geographic proportions.
Caches downloaded tiles locally and defaults to **clean, label-free, natural
true-color Google Maps Satellite imagery** (``lyrs=s``, matching
``data/terrain/battle_terrain_reference_google_satellite.jpg``) paired with
real AWS Terrarium DEM elevation:
  - ``<name>_sat_raw.jpg``      (default: clean label-free Google Satellite imagery)
  - ``<name>_sat_natural.jpg``  (optional ``grading="natural"``: subtle DEM hillshade, true hues)
  - ``<name>_sat_graded.jpg``   (optional legacy ``grading="mild"|"strong"`` parchment grading)
  - ``<name>_dem.png``          (normalized grayscale elevation map)
  - ``<name>_meta.json``        (elevation range, real meters span, default texture, landmark coords)

Run with a Python environment that has Pillow + NumPy, e.g.::

    py -m core.satellite_terrain \\
      --name nobi_intro --min-lat 35.0 --max-lat 35.4 \\
      --min-lon 136.6 --max-lon 137.2 --zoom 11 --aspect 16:9 \\
      --out-dir projects/<id>/assets/terrain
"""

from __future__ import annotations

import argparse
import json
import math
import urllib.request
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from core.map_tiles import compute_aspect_locked_tile_grid, project_latlon_to_panel

GOOGLE_SAT_URL = "https://mt1.google.com/vt/lyrs=s&scale=2&x={x}&y={y}&z={z}"
TERRARIUM_DEM_URL = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"
_UA = {"User-Agent": "Mozilla/5.0"}


def _download_cached(url: str, cache_path: Path) -> Path:
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    if cache_path.exists() and cache_path.stat().st_size > 200:
        return cache_path
    req = urllib.request.Request(url, headers=_UA)
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = resp.read()
    cache_path.write_bytes(data)
    return cache_path


def _smooth3x3(arr: np.ndarray, passes: int = 2) -> np.ndarray:
    """Pure-NumPy 3x3 box blur to remove DEM quantization stair-stepping."""
    out = arr.astype(np.float32, copy=True)
    for _ in range(passes):
        p = np.pad(out, 1, mode="edge")
        out = (
            p[:-2, :-2] + p[:-2, 1:-1] + p[:-2, 2:]
            + p[1:-1, :-2] + p[1:-1, 1:-1] + p[1:-1, 2:]
            + p[2:, :-2] + p[2:, 1:-1] + p[2:, 2:]
        ) / 9.0
    return out


def _compute_hillshade(elev_m: np.ndarray, pixel_m: float, azimuth_deg: float = 315.0, altitude_deg: float = 38.0) -> np.ndarray:
    """Return directional hillshade in [0, 1] from a metric DEM array."""
    gy, gx = np.gradient(elev_m, pixel_m)
    slope = np.arctan(np.hypot(gx, gy) * 1.45)
    aspect = np.arctan2(-gy, gx)
    az = math.radians(azimuth_deg)
    alt = math.radians(altitude_deg)
    hs = (
        math.sin(alt) * np.cos(slope)
        + math.cos(alt) * np.sin(slope) * np.cos(az - aspect)
    )
    return np.clip(hs, 0.0, 1.0)


def _parse_aspect_ratio(value: str | float | int) -> float:
    """Parse an aspect ratio string (e.g. ``'16:9'``) or positive number."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        ratio = float(value)
    else:
        raw = str(value).strip()
        if not raw:
            raise ValueError("aspect ratio cannot be empty")
        if ":" in raw:
            parts = raw.split(":", 1)
            try:
                num = float(parts[0].strip())
                den = float(parts[1].strip())
            except ValueError as exc:
                raise ValueError(f"Invalid aspect ratio {value!r}") from exc
            if num <= 0 or den <= 0:
                raise ValueError(f"Aspect ratio components must be > 0, got {value!r}")
            ratio = num / den
        else:
            try:
                ratio = float(raw)
            except ValueError as exc:
                raise ValueError(f"Invalid aspect ratio {value!r}") from exc
    if not math.isfinite(ratio) or ratio <= 0:
        raise ValueError(f"Aspect ratio must be a positive finite number, got {value!r}")
    return ratio


def _grade_natural_satellite(
    sat_rgb: np.ndarray,
    elev_m: np.ndarray,
    pixel_m: float,
) -> np.ndarray:
    """Apply subtle DEM hillshade while preserving 100% true Google Satellite colors."""
    elev_up = np.asarray(
        Image.fromarray(elev_m.astype(np.float32), mode="F").resize(
            (sat_rgb.shape[1], sat_rgb.shape[0]),
            Image.Resampling.BILINEAR,
        ),
        dtype=np.float32,
    )
    hs = _compute_hillshade(elev_up, max(1.0, pixel_m))
    graded = (sat_rgb.astype(np.float32) / 255.0) * (0.92 + 0.14 * hs)[..., None]
    return np.clip(graded * 255.0, 0.0, 255.0).astype(np.uint8)


def _grade_historical_satellite(
    sat_rgb: np.ndarray,
    elev_m: np.ndarray,
    pixel_m: float,
    strength: str = "strong",
) -> np.ndarray:
    """Grade modern satellite imagery toward warm Sengoku parchment/olive earth tones.

    With ``strength="strong"`` (default), modern urban streets/rooftops are masked and
    gently smoothed into painterly olive-ochre earth tones while preserving real
    forested mountains, ridges, rivers, and DEM directional hillshade.
    """
    rgb = sat_rgb.astype(np.float32) / 255.0
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]

    max_c = np.maximum(np.maximum(r, g), b)
    min_c = np.minimum(np.minimum(r, g), b)
    sat = np.divide(max_c - min_c, max_c, out=np.zeros_like(max_c), where=max_c > 1e-4)
    lum = 0.299 * r + 0.587 * g + 0.114 * b

    # Protect blue-teal water channels and lush dark green forest canopy
    water_mask = np.clip((b - r - 0.018) / 0.10, 0.0, 1.0) * np.clip((b - g * 0.86) / 0.14, 0.0, 1.0)
    forest_mask = np.clip((g - r - 0.015) / 0.09, 0.0, 1.0) * np.clip((0.46 - lum) / 0.24, 0.0, 1.0)

    if strength == "strong":
        # Catch concrete/asphalt/suburban roofs & roads broadly (low saturation, neutral brightness)
        urban_raw = np.clip((0.32 - sat) / 0.22, 0.0, 1.0) * np.clip((lum - 0.22) / 0.26, 0.0, 1.0)
        urban_mask = urban_raw * (1.0 - water_mask) * (1.0 - forest_mask * 0.85)
        # Smooth modern high-frequency street/roof grain ONLY inside urban regions
        soft_rgb = np.stack([
            _smooth3x3(rgb[..., 0], passes=4),
            _smooth3x3(rgb[..., 1], passes=4),
            _smooth3x3(rgb[..., 2], passes=4),
        ], axis=-1)
        soft_lum = 0.299 * soft_rgb[..., 0] + 0.587 * soft_rgb[..., 1] + 0.114 * soft_rgb[..., 2]
        # Warm Sengoku olive-ochre-parchment plain replacement
        earth_tone = np.stack([
            0.54 + (soft_lum - 0.45) * 0.22,
            0.50 + (soft_lum - 0.45) * 0.20,
            0.31 + (soft_lum - 0.45) * 0.14,
        ], axis=-1)
        # Also blend raw pixels moderately with muted painterly base everywhere (except pure water)
        muted = np.stack([
            lum * 0.94 + 0.05,
            lum * 0.91 + 0.04,
            lum * 0.68 + 0.01,
        ], axis=-1)
        base = rgb * 0.44 + muted * 0.56
        # Deepen forested ridges softly
        forest_tone = np.stack([
            soft_rgb[..., 0] * 0.68 + 0.04,
            soft_rgb[..., 1] * 0.82 + 0.06,
            soft_rgb[..., 2] * 0.54 + 0.02,
        ], axis=-1)
        graded = base * (1.0 - 0.84 * urban_mask[..., None]) + earth_tone * (0.84 * urban_mask[..., None])
        graded = graded * (1.0 - 0.42 * forest_mask[..., None]) + forest_tone * (0.42 * forest_mask[..., None])
        hs_base, hs_gain = 0.68, 0.50
    else:
        urban_mask = np.clip((0.26 - sat) / 0.20, 0.0, 1.0) * np.clip((lum - 0.30) / 0.32, 0.0, 1.0) * (1.0 - water_mask)
        muted = np.stack([lum * 0.96 + 0.04, lum * 0.92 + 0.03, lum * 0.72 + 0.01], axis=-1)
        graded = rgb * 0.68 + muted * 0.32
        earth_tone = np.stack([0.50 + (lum - 0.5) * 0.28, 0.48 + (lum - 0.5) * 0.24, 0.30 + (lum - 0.5) * 0.16], axis=-1)
        graded = graded * (1.0 - 0.62 * urban_mask[..., None]) + earth_tone * (0.62 * urban_mask[..., None])
        hs_base, hs_gain = 0.72, 0.42

    # Directional DEM hillshade boost so hills & valleys pop cinematically
    elev_up = np.array(Image.fromarray(elev_m.astype(np.float32), mode="F").resize(
        (sat_rgb.shape[1], sat_rgb.shape[0]), Image.Resampling.BILINEAR
    ))
    hs = _compute_hillshade(elev_up, max(1.0, pixel_m))
    graded = graded * (hs_base + hs_gain * hs)[..., None]

    # Rich deep-teal river/water tint
    river_tint = np.array([0.14, 0.38, 0.46], dtype=np.float32)
    graded = graded * (1.0 - 0.48 * water_mask[..., None]) + river_tint * (0.48 * water_mask[..., None])

    return np.clip(graded * 255.0, 0.0, 255.0).astype(np.uint8)


def fetch_satellite_and_dem(
    name: str,
    min_lat: float,
    max_lat: float,
    min_lon: float,
    max_lon: float,
    zoom: int,
    out_dir: str | Path,
    *,
    out_size: int = 2048,
    out_width: int | None = None,
    out_height: int | None = None,
    dem_size: int = 512,
    world_span: float = 24.0,
    target_aspect_ratio: float = 1.0,
    pad_frac: float = 0.06,
    grading: str = "raw",
    landmarks: dict[str, tuple[float, float]] | None = None,
) -> dict[str, Any]:
    """Fetch aspect-locked Google Satellite + Terrarium DEM mosaics and emit terrain assets.

    Defaults to ``grading="raw"`` (clean, label-free, natural true-color Google Maps
    Satellite imagery matching ``data/terrain/battle_terrain_reference_google_satellite.jpg``).
    Use ``grading="natural"`` for subtle DEM relief shading preserving true hues, or
    ``grading="mild"|"strong"`` for explicit legacy parchment grading opt-in.
    """
    grading_key = str(grading).strip().lower()
    if grading_key not in ("raw", "natural", "mild", "strong"):
        raise ValueError(f"Unsupported grading {grading!r}; expected one of raw, natural, mild, strong")
    aspect = float(target_aspect_ratio)
    if not math.isfinite(aspect) or aspect <= 0:
        raise ValueError(f"target_aspect_ratio must be > 0, got {target_aspect_ratio}")
    if (out_width is None) != (out_height is None):
        raise ValueError("out_width and out_height must both be provided or both omitted")

    if out_width is not None and out_height is not None:
        out_w, out_h = int(out_width), int(out_height)
    elif aspect >= 1.0:
        out_w = int(out_size)
        out_h = max(64, int(round(out_size / aspect)))
    else:
        out_w = max(64, int(round(out_size * aspect)))
        out_h = int(out_size)

    if aspect >= 1.0:
        dem_w = int(dem_size)
        dem_h = max(32, int(round(dem_size / aspect)))
    else:
        dem_w = max(32, int(round(dem_size * aspect)))
        dem_h = int(dem_size)

    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    cache_dir = out_path / "_tiles"

    tile_size = 512
    grid = compute_aspect_locked_tile_grid(
        min_lat=min_lat,
        max_lat=max_lat,
        min_lon=min_lon,
        max_lon=max_lon,
        zoom=zoom,
        target_aspect_ratio=aspect,
        tile_size=tile_size,
        pad_frac=pad_frac,
    )

    mosaic_w, mosaic_h = grid["mosaic_w"], grid["mosaic_h"]
    sat_mosaic = Image.new("RGB", (mosaic_w, mosaic_h))
    dem_mosaic = np.zeros((mosaic_h, mosaic_w), dtype=np.float32)

    for ty in range(grid["ty_min"], grid["ty_max"] + 1):
        for tx in range(grid["tx_min"], grid["tx_max"] + 1):
            px = (tx - grid["tx_min"]) * tile_size
            py = (ty - grid["ty_min"]) * tile_size

            # Google Maps Satellite retina 512px tile (label-free lyrs=s)
            sat_cache = cache_dir / f"sat_z{zoom}_{tx}_{ty}.jpg"
            _download_cached(GOOGLE_SAT_URL.format(x=tx, y=ty, z=zoom), sat_cache)
            with Image.open(sat_cache) as im:
                im_rgb = im.convert("RGB")
                if im_rgb.size != (tile_size, tile_size):
                    im_rgb = im_rgb.resize((tile_size, tile_size), Image.Resampling.LANCZOS)
                sat_mosaic.paste(im_rgb, (px, py))

            # AWS Terrarium DEM 256px tile -> upsample 2x to pixel-align with 512px satellite
            dem_cache = cache_dir / f"dem_z{zoom}_{tx}_{ty}.png"
            _download_cached(TERRARIUM_DEM_URL.format(x=tx, y=ty, z=zoom), dem_cache)
            with Image.open(dem_cache) as dm:
                dm_up = dm.convert("RGB").resize((tile_size, tile_size), Image.Resampling.BILINEAR)
                arr = np.asarray(dm_up, dtype=np.float32)
                elev = (arr[..., 0] * 256.0 + arr[..., 1] + arr[..., 2] / 256.0) - 32768.0
                dem_mosaic[py:py + tile_size, px:px + tile_size] = elev

    cx0, cy0, cx1, cy1 = grid["crop_box"]
    crop_int = (int(round(cx0)), int(round(cy0)), int(round(cx1)), int(round(cy1)))
    sat_crop = sat_mosaic.crop(crop_int).resize((out_w, out_h), Image.Resampling.LANCZOS)

    dem_crop_raw = dem_mosaic[crop_int[1]:crop_int[3], crop_int[0]:crop_int[2]]
    dem_img_f = Image.fromarray(dem_crop_raw, mode="F").resize((dem_w, dem_h), Image.Resampling.BILINEAR)
    dem_arr = _smooth3x3(np.asarray(dem_img_f, dtype=np.float32), passes=2)

    min_elev = float(np.min(dem_arr))
    max_elev = float(np.max(dem_arr))
    elev_span = max(1.0, max_elev - min_elev)

    # Approximate real-world horizontal meters covered by the crop
    center_lat = (min_lat + max_lat) / 2.0
    meters_per_tile_px = 156543.03392 * math.cos(math.radians(center_lat)) / ((2 ** zoom) * (tile_size / 256.0))
    crop_span_x_px = max(1.0, cx1 - cx0)
    crop_span_y_px = max(1.0, cy1 - cy0)
    real_span_x_m = float(crop_span_x_px * meters_per_tile_px)
    real_span_y_m = float(crop_span_y_px * meters_per_tile_px)
    pixel_m_sat = real_span_x_m / float(out_w)

    # Save clean, label-free Google Maps Satellite image (default texture)
    raw_path = out_path / f"{name}_sat_raw.jpg"
    sat_crop.save(raw_path, "JPEG", quality=94)

    # Save normalized 8-bit grayscale DEM heightfield (also embeds exact bounds in meta JSON)
    dem_norm = np.clip((dem_arr - min_elev) / elev_span * 255.0, 0.0, 255.0).astype(np.uint8)
    dem_path = out_path / f"{name}_dem.png"
    Image.fromarray(dem_norm, mode="L").save(dem_path, "PNG")

    files: dict[str, str] = {
        "sat_raw": raw_path.name,
        "dem": dem_path.name,
    }
    if grading_key == "raw":
        default_texture = raw_path.name
    elif grading_key == "natural":
        natural_arr = _grade_natural_satellite(np.asarray(sat_crop), dem_arr, pixel_m_sat)
        natural_path = out_path / f"{name}_sat_natural.jpg"
        Image.fromarray(natural_arr, mode="RGB").save(natural_path, "JPEG", quality=94)
        files["sat_natural"] = natural_path.name
        default_texture = natural_path.name
    else:
        sat_graded_arr = _grade_historical_satellite(
            np.asarray(sat_crop), dem_arr, pixel_m_sat, strength=grading_key
        )
        graded_path = out_path / f"{name}_sat_graded.jpg"
        Image.fromarray(sat_graded_arr, mode="RGB").save(graded_path, "JPEG", quality=92)
        files["sat_graded"] = graded_path.name
        default_texture = graded_path.name

    # Project landmarks to normalized UV [0..1] and Three.js world (x, z)
    world_span_x = float(world_span)
    world_span_z = float(world_span) / aspect
    projected_landmarks: dict[str, dict[str, float]] = {}
    for l_name, (lat, lon) in (landmarks or {}).items():
        u, v = project_latlon_to_panel(lat, lon, grid, (0.0, 0.0, 1.0, 1.0))
        wx = (u - 0.5) * world_span_x
        wz = (v - 0.5) * world_span_z
        px_x = int(np.clip(round(u * (dem_w - 1)), 0, dem_w - 1))
        px_y = int(np.clip(round(v * (dem_h - 1)), 0, dem_h - 1))
        projected_landmarks[l_name] = {
            "lat": lat,
            "lon": lon,
            "u": round(float(u), 5),
            "v": round(float(v), 5),
            "x": round(float(wx), 3),
            "z": round(float(wz), 3),
            "elev_m": round(float(dem_arr[px_y, px_x]), 2),
        }

    meta = {
        "name": name,
        "zoom": zoom,
        "grading": grading_key,
        "default_texture": default_texture,
        "target_aspect_ratio": round(aspect, 6),
        "grid": {
            "tx_min": grid["tx_min"],
            "tx_max": grid["tx_max"],
            "ty_min": grid["ty_min"],
            "ty_max": grid["ty_max"],
            "cols": grid["cols"],
            "rows": grid["rows"],
            "crop_aspect_ratio": round(grid["crop_aspect_ratio"], 6),
        },
        "out_size": int(out_size),
        "out_width": out_w,
        "out_height": out_h,
        "dem_size": int(dem_size),
        "dem_width": dem_w,
        "dem_height": dem_h,
        "world_span": float(world_span),
        "world_span_x": round(world_span_x, 4),
        "world_span_z": round(world_span_z, 4),
        "real_span_m": round(real_span_x_m, 1),
        "real_span_x_m": round(real_span_x_m, 1),
        "real_span_y_m": round(real_span_y_m, 1),
        "min_elev_m": round(min_elev, 2),
        "max_elev_m": round(max_elev, 2),
        "elev_span_m": round(elev_span, 2),
        "files": files,
        "landmarks": projected_landmarks,
    }
    meta_path = out_path / f"{name}_meta.json"
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return meta


def _normalize_landmarks(raw: Any) -> dict[str, tuple[float, float]] | None:
    if not raw:
        return None
    if isinstance(raw, str):
        raw = json.loads(raw)
    if not isinstance(raw, dict):
        raise ValueError("landmarks must be a JSON object mapping name -> [lat, lon]")
    out: dict[str, tuple[float, float]] = {}
    for k, v in raw.items():
        if not isinstance(v, (list, tuple)) or len(v) != 2:
            raise ValueError(f"Landmark {k!r} must be a [lat, lon] pair, got {v!r}")
        out[str(k)] = (float(v[0]), float(v[1]))
    return out


def _run_demo(out_dir: Path, grading: str = "raw") -> dict[str, Any]:
    results: dict[str, Any] = {}
    komaki = fetch_satellite_and_dem(
        name="komaki_inuyama",
        min_lat=35.275,
        max_lat=35.398,
        min_lon=136.880,
        max_lon=136.995,
        zoom=12,
        out_dir=out_dir,
        grading=grading,
        landmarks={
            "小牧山": (35.29250, 136.91360),
            "犬山城": (35.38832, 136.93925),
            "羽黑": (35.34400, 136.94200),
            "樂田": (35.32400, 136.94800),
            "木曾川": (35.38950, 136.93500),
        },
    )
    results["komaki_inuyama"] = {
        "default_texture": komaki["default_texture"],
        "real_span_m": komaki["real_span_m"],
        "elev_m": [komaki["min_elev_m"], komaki["max_elev_m"]],
        "landmarks": komaki["landmarks"],
    }

    nagakute = fetch_satellite_and_dem(
        name="nagakute_bowl",
        min_lat=35.140,
        max_lat=35.202,
        min_lon=137.020,
        max_lon=137.080,
        zoom=13,
        out_dir=out_dir,
        grading=grading,
        landmarks={
            "色金山": (35.18628, 137.05469),
            "長久手・仏ヶ根": (35.17345, 137.04792),
            "岩崎城": (35.14508, 137.04256),
            "白山林": (35.19600, 137.06300),
        },
    )
    results["nagakute_bowl"] = {
        "default_texture": nagakute["default_texture"],
        "real_span_m": nagakute["real_span_m"],
        "elev_m": [nagakute["min_elev_m"], nagakute["max_elev_m"]],
        "landmarks": nagakute["landmarks"],
    }

    corridor = fetch_satellite_and_dem(
        name="owari_east_corridor",
        min_lat=34.940,
        max_lat=35.340,
        min_lon=136.880,
        max_lon=137.180,
        zoom=11,
        out_dir=out_dir,
        grading=grading,
        landmarks={
            "小牧山": (35.29250, 136.91360),
            "樂田": (35.32400, 136.94800),
            "小幡城跡": (35.20521, 136.96751),
            "長久手": (35.17345, 137.04792),
            "岩崎城": (35.14508, 137.04256),
            "岡崎城": (34.95633, 137.15878),
        },
    )
    results["owari_east_corridor"] = {
        "default_texture": corridor["default_texture"],
        "real_span_m": corridor["real_span_m"],
        "elev_m": [corridor["min_elev_m"], corridor["max_elev_m"]],
        "landmarks": corridor["landmarks"],
    }
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Fetch clean label-free Google Maps Satellite imagery + Terrarium DEM terrain assets."
    )
    parser.add_argument("--spec", type=str, help="JSON spec file containing 'regions' list and optional 'out_dir'.")
    parser.add_argument("--demo", action="store_true", help="Fetch Komaki-Nagakute demo regions.")
    parser.add_argument("--name", type=str, help="Output asset base name.")
    parser.add_argument("--min-lat", type=float, dest="min_lat")
    parser.add_argument("--max-lat", type=float, dest="max_lat")
    parser.add_argument("--min-lon", type=float, dest="min_lon")
    parser.add_argument("--max-lon", type=float, dest="max_lon")
    parser.add_argument("--zoom", type=int, default=11)
    parser.add_argument("--aspect", type=str, default="16:9", help="Target aspect ratio, e.g. 16:9, 1:1, 9:16.")
    parser.add_argument("--out-dir", type=str, dest="out_dir")
    parser.add_argument("--out-size", type=int, default=2048, dest="out_size")
    parser.add_argument("--dem-size", type=int, default=512, dest="dem_size")
    parser.add_argument("--world-span", type=float, default=24.0, dest="world_span")
    parser.add_argument("--pad-frac", type=float, default=0.06, dest="pad_frac")
    parser.add_argument(
        "--grading",
        choices=("raw", "natural", "mild", "strong"),
        default="raw",
        help="Color grading mode (default: raw clean Google Maps Satellite).",
    )
    parser.add_argument("--landmarks-json", type=str, dest="landmarks_json", help="JSON mapping name -> [lat, lon].")
    args = parser.parse_args(argv)

    root = Path(__file__).resolve().parents[1]

    if args.demo:
        out_dir = Path(args.out_dir) if args.out_dir else (root / "projects" / "explainer_20261227_3f8457de" / "assets" / "terrain")
        summary = _run_demo(out_dir, grading=args.grading)
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0

    if args.spec:
        spec_path = Path(args.spec)
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
        default_out = args.out_dir or spec.get("out_dir")
        if not default_out:
            parser.error("--out-dir or spec['out_dir'] is required with --spec")
        regions = spec.get("regions") or []
        if not isinstance(regions, list) or not regions:
            parser.error("spec JSON must contain a non-empty 'regions' list")
        summary = {}
        for region in regions:
            r_out = Path(region.get("out_dir") or default_out)
            r_aspect = _parse_aspect_ratio(region.get("aspect", region.get("target_aspect_ratio", args.aspect)))
            meta = fetch_satellite_and_dem(
                name=str(region["name"]),
                min_lat=float(region["min_lat"]),
                max_lat=float(region["max_lat"]),
                min_lon=float(region["min_lon"]),
                max_lon=float(region["max_lon"]),
                zoom=int(region.get("zoom", args.zoom)),
                out_dir=r_out,
                out_size=int(region.get("out_size", args.out_size)),
                out_width=region.get("out_width"),
                out_height=region.get("out_height"),
                dem_size=int(region.get("dem_size", args.dem_size)),
                world_span=float(region.get("world_span", args.world_span)),
                target_aspect_ratio=r_aspect,
                pad_frac=float(region.get("pad_frac", args.pad_frac)),
                grading=str(region.get("grading", args.grading)),
                landmarks=_normalize_landmarks(region.get("landmarks")),
            )
            summary[meta["name"]] = meta
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0

    required_single = (args.name, args.min_lat, args.max_lat, args.min_lon, args.max_lon, args.out_dir)
    if any(v is None for v in required_single):
        parser.error(
            "Provide --spec <json>, --demo, or all of --name, --min-lat, --max-lat, --min-lon, --max-lon, --out-dir"
        )

    aspect = _parse_aspect_ratio(args.aspect)
    meta = fetch_satellite_and_dem(
        name=args.name,
        min_lat=args.min_lat,
        max_lat=args.max_lat,
        min_lon=args.min_lon,
        max_lon=args.max_lon,
        zoom=args.zoom,
        out_dir=args.out_dir,
        out_size=args.out_size,
        dem_size=args.dem_size,
        world_span=args.world_span,
        target_aspect_ratio=aspect,
        pad_frac=args.pad_frac,
        grading=args.grading,
        landmarks=_normalize_landmarks(args.landmarks_json),
    )
    print(json.dumps(meta, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
