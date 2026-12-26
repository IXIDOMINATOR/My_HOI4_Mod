#!/usr/bin/env python3
"""
Downloads real-world elevation data (Mapzen Terrarium DEM tiles via AWS S3)
for the Prykarpattia / Otyniia map bounding box and generates:
  - tools/dem_cache.npy (raw float32 elevation in meters, aligned to RX0..RX1, RY0..RY1)
  - mod/map/heightmap.bmp (2048x1024 grayscale 'L')
  - mod/map/world_normal.bmp (1024x512 RGB normal map)
"""

import argparse
import io
import math
import os
import urllib.request
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image, ImageFilter

PROJECT_DIR = "/home/ivan/ImportantFiles/My HOI4 Mod"
MAP_DIR = os.path.join(PROJECT_DIR, "mod", "map")
DEM_CACHE_PATH = os.path.join(PROJECT_DIR, "tools", "dem_cache.npy")

LON_MIN, LAT_MIN = 24.515, 48.490
LON_MAX, LAT_MAX = 25.105, 48.802

W, H = 3072, 2048
HALF_W, HALF_H = W // 2, H // 2
RX0, RY0, RX1, RY1 = 546, 236, 2526, 1812

ZOOM = 13
TILE_URL = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"


def lonlat_to_tile_xy(lon: float, lat: float, z: int):
    n = 2.0 ** z
    x = (lon + 180.0) / 360.0 * n
    lat_rad = math.radians(lat)
    y = (1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n
    return x, y


def fetch_tile(args):
    z, tx, ty = args
    url = TILE_URL.format(z=z, x=tx, y=ty)
    req = urllib.request.Request(url, headers={"User-Agent": "HOI4-Map-Generator/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = resp.read()
    img = Image.open(io.BytesIO(data)).convert("RGB")
    arr = np.asarray(img, dtype=np.float32)
    elev = (arr[:, :, 0] * 256.0 + arr[:, :, 1] + arr[:, :, 2] / 256.0) - 32768.0
    return tx, ty, elev


def download_dem(zoom: int = ZOOM, out_path: str = DEM_CACHE_PATH) -> np.ndarray:
    tx_min_f, ty_min_f = lonlat_to_tile_xy(LON_MIN, LAT_MAX, zoom)
    tx_max_f, ty_max_f = lonlat_to_tile_xy(LON_MAX, LAT_MIN, zoom)

    tx0, tx1 = int(math.floor(tx_min_f)), int(math.floor(tx_max_f))
    ty0, ty1 = int(math.floor(ty_min_f)), int(math.floor(ty_max_f))

    tiles = [(zoom, tx, ty) for ty in range(ty0, ty1 + 1) for tx in range(tx0, tx1 + 1)]
    print(f"Downloading {len(tiles)} Terrarium DEM tiles at zoom {zoom} ({tx0}..{tx1}, {ty0}..{ty1})...")

    mosaic_w = (tx1 - tx0 + 1) * 256
    mosaic_h = (ty1 - ty0 + 1) * 256
    mosaic = np.zeros((mosaic_h, mosaic_w), dtype=np.float32)

    with ThreadPoolExecutor(max_workers=8) as pool:
        for tx, ty, elev in pool.map(fetch_tile, tiles):
            ox = (tx - tx0) * 256
            oy = (ty - ty0) * 256
            mosaic[oy:oy + 256, ox:ox + 256] = elev

    # Sample mosaic at exact linear (lon, lat) pixel coordinates of the HOI4 land rectangle
    land_w = RX1 - RX0
    land_h = RY1 - RY0

    px = np.arange(land_w, dtype=np.float64) + 0.5
    py = np.arange(land_h, dtype=np.float64) + 0.5
    lons = LON_MIN + (px / land_w) * (LON_MAX - LON_MIN)
    lats = LAT_MAX - (py / land_h) * (LAT_MAX - LAT_MIN)

    n = 2.0 ** zoom
    mx = ((lons + 180.0) / 360.0 * n - tx0) * 256.0 - 0.5
    lat_rad = np.radians(lats)
    my = ((1.0 - np.arcsinh(np.tan(lat_rad)) / math.pi) / 2.0 * n - ty0) * 256.0 - 0.5

    mx = np.clip(mx, 0.0, mosaic_w - 1.001)
    my = np.clip(my, 0.0, mosaic_h - 1.001)

    x0 = np.floor(mx).astype(np.int32)
    y0 = np.floor(my).astype(np.int32)
    dx = (mx - x0)[None, :]
    dy = (my - y0)[:, None]

    v00 = mosaic[y0[:, None], x0[None, :]]
    v10 = mosaic[y0[:, None], x0[None, :] + 1]
    v01 = mosaic[y0[:, None] + 1, x0[None, :]]
    v11 = mosaic[y0[:, None] + 1, x0[None, :] + 1]

    dem = (
        v00 * (1.0 - dx) * (1.0 - dy)
        + v10 * dx * (1.0 - dy)
        + v01 * (1.0 - dx) * dy
        + v11 * dx * dy
    ).astype(np.float32)

    np.save(out_path, dem)
    print(f"Saved DEM cache to {out_path}: shape={dem.shape}, min={dem.min():.1f}m, max={dem.max():.1f}m")
    return dem


def smooth_2d(arr: np.ndarray, passes: int = 2) -> np.ndarray:
    """Fast 3x3 separable [1, 2, 1]/4 Gaussian-like smoothing with edge replication."""
    out = arr.astype(np.float32, copy=True)
    for _ in range(passes):
        p = np.pad(out, 1, mode="edge")
        out = (p[1:-1, :-2] + 2.0 * p[1:-1, 1:-1] + p[1:-1, 2:]) * 0.25
        p = np.pad(out, 1, mode="edge")
        out = (p[:-2, 1:-1] + 2.0 * p[1:-1, 1:-1] + p[2:, 1:-1]) * 0.25
    return out


def dilate_mask(mask: np.ndarray, radius: int = 2) -> np.ndarray:
    out = mask.copy()
    for _ in range(radius):
        p = np.pad(out, 1, mode="edge")
        out = (
            p[1:-1, 1:-1]
            | p[:-2, 1:-1] | p[2:, 1:-1]
            | p[1:-1, :-2] | p[1:-1, 2:]
            | p[:-2, :-2] | p[:-2, 2:] | p[2:, :-2] | p[2:, 2:]
        )
    return out


def compute_shore_taper(water_mask: np.ndarray, land_height: np.ndarray, radius: int = 6, bank_h: float = 97.0) -> np.ndarray:
    """Smoothly lowers only the narrow shoreline apron around lakes/Prut toward bank_h
    so HOI4's fixed water plane (85) does not create jarring vertical cliff walls.
    Land at distance >= radius pixels from water is 100% untouched."""
    dist = np.full(water_mask.shape, radius + 1, dtype=np.int16)
    dist[water_mask] = 0
    frontier = water_mask
    for d in range(1, radius + 1):
        p = np.pad(frontier, 1, mode="constant", constant_values=False)
        dil = (
            p[1:-1, 1:-1]
            | p[:-2, 1:-1] | p[2:, 1:-1]
            | p[1:-1, :-2] | p[1:-1, 2:]
        )
        new_ring = dil & (dist > d)
        dist[new_ring] = d
        frontier = dil
    t = np.clip((dist.astype(np.float32) - 1.0) / max(float(radius - 1), 1.0), 0.0, 1.0)
    w = t * t * (3.0 - 2.0 * t)
    target = np.minimum(land_height, bank_h)
    out = target * (1.0 - w) + land_height * w
    return np.where(dist <= radius, out, land_height)


def elev_to_hoi4_height(norm_elev: np.ndarray) -> np.ndarray:
    """Strictly monotonic C1 curve: keeps river valleys/lowlands low near 96..109
    while strongly amplifying hills (500m+), foothills, ridges, and Carpathian peaks up to 242."""
    low_part = np.clip(norm_elev / 0.20, 0.0, 1.0)
    high_part = np.clip((norm_elev - 0.16) / 0.84, 0.0, 1.0)
    t = np.clip((norm_elev - 0.14) / (0.26 - 0.14), 0.0, 1.0)
    blend = t * t * (3.0 - 2.0 * t)
    valley_h = 96.0 + low_part * 10.0
    mtn_h = 105.0 + (high_part ** 0.88) * 137.0
    return valley_h * (1.0 - blend) + mtn_h * blend


def build_heightmap_and_normals(dem_path: str = DEM_CACHE_PATH) -> None:
    dem = smooth_2d(np.load(dem_path), passes=1)
    terrain_path = os.path.join(MAP_DIR, "terrain.bmp")
    terrain_arr = np.array(Image.open(terrain_path))

    sea_mask = terrain_arr == 15
    water_mask = terrain_arr == 14
    land_mask = (~sea_mask) & (~water_mask)

    # Place DEM into full (H, W) array
    elev_full = np.zeros((H, W), dtype=np.float32)
    elev_full[RY0:RY1, RX0:RX1] = dem

    land_elevs = elev_full[land_mask]
    e_min = float(land_elevs.min())
    e_max = float(land_elevs.max())
    print(f"Land elevation range (full unclipped): {e_min:.1f}m .. {e_max:.1f}m")

    norm_elev = np.clip((elev_full - e_min) / max(e_max - e_min, 1.0), 0.0, 1.0)
    land_height_smooth = elev_to_hoi4_height(norm_elev)
    land_height_tapered = compute_shore_taper(water_mask, land_height_smooth, radius=6, bank_h=97.0)

    height_arr = np.full((H, W), 85, dtype=np.uint8)
    height_arr[land_mask] = np.rint(land_height_tapered[land_mask]).astype(np.uint8)

    height_path = os.path.join(MAP_DIR, "heightmap.bmp")
    Image.fromarray(height_arr, mode="L").save(height_path, format="BMP")
    print(f"Saved {height_path}: land min={height_arr[land_mask].min()}, max={height_arr[land_mask].max()}")

    # Generate world_normal.bmp purely from smooth land elevation (no black shoreline cliff halos)
    land_elev_half = np.array(
        Image.fromarray(land_height_tapered.astype(np.float32), mode="F").resize((HALF_W, HALF_H), Image.BILINEAR)
    )
    land_elev_half = smooth_2d(land_elev_half, passes=1)
    # Central differences
    dz_dx = np.zeros_like(land_elev_half)
    dz_dy = np.zeros_like(land_elev_half)
    dz_dx[:, 1:-1] = (land_elev_half[:, 2:] - land_elev_half[:, :-2]) * 0.5
    dz_dy[1:-1, :] = (land_elev_half[2:, :] - land_elev_half[:-2, :]) * 0.5

    # Zero out steep artificial cliff normals on sea, lakes, and a 2px shoreline buffer
    non_land_half = np.array(
        Image.fromarray(((sea_mask | water_mask).astype(np.uint8) * 255), mode="L").resize((HALF_W, HALF_H), Image.NEAREST)
    ) > 0
    flat_zone = dilate_mask(non_land_half, radius=2)
    dz_dx[flat_zone] = 0.0
    dz_dy[flat_zone] = 0.0

    # HOI4 world_normal.bmp convention (verified against vanilla map/world_normal.bmp):
    #   R (nx) = -dz_dx * strength  (corr -0.761 with dz_dx)
    #   G (ny) = +dz_dy * strength  (corr +0.756 with dz_dy; image Y is flipped vs world +Z)
    strength = 0.26
    nx = -dz_dx * strength
    ny = dz_dy * strength
    nz = np.ones_like(land_elev_half)
    length = np.sqrt(nx * nx + ny * ny + nz * nz)
    nx /= length
    ny /= length
    nz /= length

    normal_rgb = np.zeros((HALF_H, HALF_W, 3), dtype=np.uint8)
    normal_rgb[:, :, 0] = np.clip((nx * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    normal_rgb[:, :, 1] = np.clip((ny * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    normal_rgb[:, :, 2] = np.clip((nz * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)

    normal_path = os.path.join(MAP_DIR, "world_normal.bmp")
    Image.fromarray(normal_rgb, mode="RGB").save(normal_path, format="BMP")
    print(f"Saved {normal_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Fetch DEM via API and build HOI4 heightmap + world_normal")
    parser.add_argument("--download", action="store_true", help="Download elevation tiles from API to dem_cache.npy")
    parser.add_argument("--apply", action="store_true", help="Build heightmap.bmp and world_normal.bmp from dem_cache.npy")
    args = parser.parse_args()

    if not args.download and not args.apply:
        args.download = True
        args.apply = True

    if args.download:
        download_dem()
    if args.apply:
        build_heightmap_and_normals()
