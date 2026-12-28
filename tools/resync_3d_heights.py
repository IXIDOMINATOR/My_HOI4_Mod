#!/usr/bin/env python3
"""
Resyncs ambient_object.txt and all baked 3D house/barn/road/railway .mesh chunks
after heightmap.bmp changes, shifting Y coordinates by delta_y = (new_h - old_h) * 0.1.

- Mines, oil pumpjacks, and chunk anchors in ambient_object.txt are updated at (x, z).
- House/barn chunks (42 vertices per item) are shifted rigidly per house centroid so
  roofs never tilt or shear on steep mountain slopes.
- Road/railway chunks (18 vertices per item) are shifted per vertex so segments
  smoothly hug valleys, slopes, and ridges.
- AABB min/max Y bounds in every modified .mesh are updated accordingly.
"""

import argparse
import glob
import os
import re
import struct
from pathlib import Path
import numpy as np
from PIL import Image

PROJECT_DIR = Path("/home/ivan/ImportantFiles/My HOI4 Mod")
MAP_DIR = PROJECT_DIR / "mod" / "map"
AMBIENT_PATH = MAP_DIR / "ambient_object.txt"
HOUSES_BAKED_DIR = PROJECT_DIR / "mod" / "gfx" / "models" / "houses" / "baked"
ROADS_BAKED_DIR = PROJECT_DIR / "mod" / "gfx" / "models" / "roads" / "baked"


def sample_bilinear(arr: np.ndarray, wx: np.ndarray, wz: np.ndarray) -> np.ndarray:
    H, W = arr.shape
    cx = np.clip(wx, 0.0, W - 1.001)
    ry = np.clip((H - 1.0) - wz, 0.0, H - 1.001)
    x0 = np.floor(cx).astype(np.int32)
    y0 = np.floor(ry).astype(np.int32)
    dx = cx - x0
    dy = ry - y0
    v00 = arr[y0, x0]
    v10 = arr[y0, x0 + 1]
    v01 = arr[y0 + 1, x0]
    v11 = arr[y0 + 1, x0 + 1]
    return (
        v00 * (1.0 - dx) * (1.0 - dy)
        + v10 * dx * (1.0 - dy)
        + v01 * (1.0 - dx) * dy
        + v11 * dx * dy
    )


def update_mesh_file(path: Path, delta_h: np.ndarray, old_anchor, new_anchor, rigid_item_verts: int = 0):
    data = bytearray(path.read_bytes())
    p_pos = data.find(b"!\x01pf")
    if p_pos == -1:
        raise ValueError(f"Missing !\\x01pf vertex block in {path}")
    cnt = struct.unpack_from("<I", data, p_pos + 4)[0]
    verts = np.frombuffer(data, dtype=np.float32, count=cnt, offset=p_pos + 8).copy().reshape(-1, 3)

    cx, old_cy, cz = old_anchor
    _, new_cy, _ = new_anchor
    anchor_dy = float(new_cy - old_cy)

    wx = cx + verts[:, 0]
    wz = cz + verts[:, 2]

    if rigid_item_verts > 0:
        n_items = len(verts) // rigid_item_verts
        assert n_items * rigid_item_verts == len(verts), f"{path}: {len(verts)} not divisible by {rigid_item_verts}"
        wx_items = wx.reshape(n_items, rigid_item_verts).mean(axis=1)
        wz_items = wz.reshape(n_items, rigid_item_verts).mean(axis=1)
        item_dy = sample_bilinear(delta_h, wx_items, wz_items) * 0.1
        verts[:, 1] += np.repeat(item_dy, rigid_item_verts).astype(np.float32) - anchor_dy
    else:
        vert_dy = sample_bilinear(delta_h, wx, wz) * 0.1
        verts[:, 1] += vert_dy.astype(np.float32) - anchor_dy

    data[p_pos + 8 : p_pos + 8 + cnt * 4] = verts.reshape(-1).astype(np.float32).tobytes()

    min_pos = data.find(b"!\x03minf")
    max_pos = data.find(b"!\x03maxf")
    if min_pos != -1 and struct.unpack_from("<I", data, min_pos + 6)[0] == 3:
        mn = verts.min(axis=0).astype(np.float32)
        data[min_pos + 10 : min_pos + 22] = mn.tobytes()
    if max_pos != -1 and struct.unpack_from("<I", data, max_pos + 6)[0] == 3:
        mx = verts.max(axis=0).astype(np.float32)
        data[max_pos + 10 : max_pos + 22] = mx.tobytes()

    path.write_bytes(data)
    return float(verts[:, 1].min()), float(verts[:, 1].max())


def main():
    parser = argparse.ArgumentParser(description="Resync ambient_object.txt and baked meshes to a new heightmap")
    parser.add_argument("--old-heightmap", required=True, help="Path to previous heightmap.bmp")
    parser.add_argument("--new-heightmap", default=str(MAP_DIR / "heightmap.bmp"), help="Path to new heightmap.bmp")
    args = parser.parse_args()

    old_h = np.array(Image.open(args.old_heightmap), dtype=np.float32)
    new_h = np.array(Image.open(args.new_heightmap), dtype=np.float32)
    assert old_h.shape == new_h.shape, f"Shape mismatch: {old_h.shape} vs {new_h.shape}"
    delta_h = new_h - old_h
    print(f"Loaded heightmaps {old_h.shape}: delta_h min={delta_h.min():.1f}, max={delta_h.max():.1f}, mean={delta_h.mean():.2f}")

    text = AMBIENT_PATH.read_text(encoding="utf-8")
    old_anchors = {}
    new_anchors = {}

    # Update every object's position.y inside each type={ type="..." ... } block
    block_re = re.compile(r'(type="([^"]+)".*?)((?=\ntype=\{)|\Z)', re.S)
    pos_re = re.compile(r'(position=\{\s*)([-\d.]+)(\s+)([-\d.]+)(\s+)([-\d.]+)')

    updated_objs = 0

    def repl_block(m):
        nonlocal updated_objs
        body = m.group(1)
        ent_type = m.group(2)

        def repl_pos(pm):
            nonlocal updated_objs
            x = float(pm.group(2))
            old_y = float(pm.group(4))
            z = float(pm.group(6))
            dy = float(sample_bilinear(delta_h, np.array([x]), np.array([z]))[0]) * 0.1
            new_y = old_y + dy
            if ent_type.startswith("baked_"):
                old_anchors[ent_type] = (x, old_y, z)
                new_anchors[ent_type] = (x, new_y, z)
            updated_objs += 1
            fmt = "{:.2f}" if ent_type.startswith("baked_") else "{:.3f}"
            return f"{pm.group(1)}{pm.group(2)}{pm.group(3)}{fmt.format(new_y)}{pm.group(5)}{pm.group(6)}"

        return pos_re.sub(repl_pos, body) + m.group(3)

    new_text = block_re.sub(repl_block, text)
    AMBIENT_PATH.write_text(new_text, encoding="utf-8")
    print(f"Updated {updated_objs} object positions in {AMBIENT_PATH}")

    house_files = sorted(Path(p) for p in glob.glob(str(HOUSES_BAKED_DIR / "*.mesh")))
    for fp in house_files:
        ent = fp.stem + "_entity"
        update_mesh_file(fp, delta_h, old_anchors[ent], new_anchors[ent], rigid_item_verts=30)
    print(f"Resynced {len(house_files)} house/barn baked .mesh chunks (rigid 30-vert shift)")

    road_files = sorted(Path(p) for p in glob.glob(str(ROADS_BAKED_DIR / "*.mesh")))
    for fp in road_files:
        ent = fp.stem + "_entity"
        update_mesh_file(fp, delta_h, old_anchors[ent], new_anchors[ent], rigid_item_verts=0)
    print(f"Resynced {len(road_files)} road/railway baked .mesh chunks (per-vertex terrain hug)")


if __name__ == "__main__":
    main()
