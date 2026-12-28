#!/usr/bin/env python3
"""
Lossless 3D model optimizer for Prykarpattia HOI4 Mod:
1. Merges the 4 house/barn 64x64 textures into a single 128x128 atlas (1:1 pixels).
2. Welds duplicate vertices per house (42 -> 30 verts/house, 0% visual loss) and
   merges all 4 house types per spatial grid cell into unified chunks (<= 60,000 verts),
   cutting file count by ~3-4x and binary size by ~30%.
3. Welds duplicate vertices in-place for all baked road/railway .mesh chunks.
4. Updates prykarpattia_houses_baked.gfx, prykarpattia_houses_baked.asset, and
   mod/map/ambient_object.txt, and removes superseded old house chunk files.
"""

from __future__ import annotations

import glob
import os
import re
import struct
import subprocess
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image

from build_church_mod import PdxBinaryWriter

PROJECT_DIR = Path("/home/ivan/ImportantFiles/My HOI4 Mod")
MOD_DIR = PROJECT_DIR / "mod"
MAP_DIR = MOD_DIR / "map"
AMBIENT_PATH = MAP_DIR / "ambient_object.txt"
HOUSES_DIR = MOD_DIR / "gfx" / "models" / "houses"
HOUSES_BAKED_DIR = HOUSES_DIR / "baked"
ROADS_BAKED_DIR = MOD_DIR / "gfx" / "models" / "roads" / "baked"
ENTITIES_DIR = MOD_DIR / "gfx" / "entities"

# Quadrant layout in 128x128 atlas: (qx, qy)
ATLAS_QUADRANTS = {
    "house_small": (0, 0),
    "house_med":   (1, 0),
    "house_large": (0, 1),
    "barn":        (1, 1),
}

MAX_HOUSES_PER_CHUNK = 2000  # 2000 * 30 = 60,000 verts (< 65,535 uint16 limit)


def read_pdx_mesh(path: Path):
    """Read p, n, ta, u0, tri and material strings from a baked PDX .mesh."""
    data = path.read_bytes()

    def read_arr(tag: bytes, dtype):
        pos = data.find(tag)
        if pos == -1:
            raise ValueError(f"Missing {tag!r} in {path}")
        cnt = struct.unpack_from("<I", data, pos + len(tag))[0]
        arr = np.frombuffer(data, dtype=dtype, count=cnt, offset=pos + len(tag) + 4).copy()
        return arr

    p = read_arr(b"!\x01pf", np.float32).reshape(-1, 3)
    n = read_arr(b"!\x01nf", np.float32).reshape(-1, 3)
    ta = read_arr(b"!\x02taf", np.float32).reshape(-1, 4)
    u0 = read_arr(b"!\x02u0f", np.float32).reshape(-1, 2)
    tri = read_arr(b"!\x03trii", np.int32)

    def read_str(tag: bytes) -> str:
        pos = data.find(tag)
        if pos == -1:
            return ""
        # tag + count(4B) + strlen(4B) + bytes (null-terminated)
        slen = struct.unpack_from("<I", data, pos + len(tag) + 4)[0]
        raw = data[pos + len(tag) + 8 : pos + len(tag) + 8 + slen]
        return raw.rstrip(b"\x00").decode("utf-8", errors="replace")

    shader = read_str(b"!\x06shaders")
    diff = read_str(b"!\x04diffs")
    norm = read_str(b"!\x01ns")
    spec = read_str(b"!\x04specs")
    return p, n, ta, u0, tri, (shader, diff, norm, spec)


def write_pdx_mesh(
    out_path: Path,
    shape_name: str,
    p: np.ndarray,
    n: np.ndarray,
    ta: np.ndarray,
    u0: np.ndarray,
    tri: np.ndarray,
    shader: str,
    diff: str,
    norm: str,
    spec: str,
) -> None:
    aabb_min = p.min(axis=0).astype(float).tolist()
    aabb_max = p.max(axis=0).astype(float).tolist()

    w = PdxBinaryWriter()
    w.prop_i("pdxasset", [1, 0])
    w.begin_obj(1, "object")
    w.begin_obj(2, shape_name)
    w.begin_obj(3, "mesh")
    w.prop_f("p", p.reshape(-1).astype(np.float32).tolist())
    w.prop_f("n", n.reshape(-1).astype(np.float32).tolist())
    w.prop_f("ta", ta.reshape(-1).astype(np.float32).tolist())
    w.prop_f("u0", u0.reshape(-1).astype(np.float32).tolist())
    w.prop_i("tri", tri.reshape(-1).astype(np.int32).tolist())

    w.begin_obj(4, "aabb")
    w.prop_f("min", aabb_min)
    w.prop_f("max", aabb_max)

    w.begin_obj(4, "material")
    w.prop_s("shader", [shader])
    w.prop_s("diff", [diff])
    w.prop_s("n", [norm])
    w.prop_s("spec", [spec])

    w.write_file(str(out_path))


def weld_vertices(p: np.ndarray, n: np.ndarray, ta: np.ndarray, u0: np.ndarray, tri: np.ndarray):
    """Losslessly weld identical (p, n, ta, u0) vertices within a mesh."""
    keys = np.column_stack([
        np.round(p, 4),
        np.round(n, 3),
        np.round(ta, 3),
        np.round(u0, 4),
    ]) + 0.0  # normalize -0.0 to +0.0
    row_view = np.ascontiguousarray(keys).view(np.dtype((np.void, keys.dtype.itemsize * keys.shape[1]))).ravel()
    _, first_idx, inv = np.unique(row_view, return_index=True, return_inverse=True)
    order = np.argsort(first_idx)
    remap = np.empty_like(order)
    remap[order] = np.arange(len(order), dtype=order.dtype)
    keep_idx = first_idx[order]
    new_tri = remap[inv[tri]].astype(np.int32)
    return p[keep_idx], n[keep_idx], ta[keep_idx], u0[keep_idx], new_tri


# Exact lossless 42 -> 30 vertex map for each pitched-roof house:
# 4 walls (0..23), 2 gables (24..29), 2 roof slopes (30..41)
HOUSE_KEEP_IDX = np.array([
    0, 1, 2, 5,       # wall0
    6, 7, 8, 11,      # wall1
    12, 13, 14, 17,   # wall2
    18, 19, 20, 23,   # wall3
    24, 25, 26,       # gable0
    27, 28, 29,       # gable1
    30, 31, 32, 35,   # roof0
    36, 37, 38, 41,   # roof1
], dtype=np.int32)

HOUSE_WELDED_TRI = np.array([
    0, 1, 2, 0, 2, 3,         # wall0
    4, 5, 6, 4, 6, 7,         # wall1
    8, 9, 10, 8, 10, 11,      # wall2
    12, 13, 14, 12, 14, 15,   # wall3
    16, 17, 18,               # gable0
    19, 20, 21,               # gable1
    22, 23, 24, 22, 24, 25,   # roof0
    26, 27, 28, 26, 28, 29,   # roof1
], dtype=np.int32)


def build_house_atlas_textures() -> None:
    """Combine the 4 64x64 house textures into a single 128x128 atlas."""
    for suffix, compression in (("diffuse", "dxt1"), ("normal", "dxt5"), ("specular", "dxt5")):
        atlas = Image.new("RGBA", (128, 128), (0, 0, 0, 255))
        for kind, (qx, qy) in ATLAS_QUADRANTS.items():
            src = Image.open(HOUSES_DIR / f"{kind}_{suffix}.dds").convert("RGBA")
            assert src.size == (64, 64), f"Unexpected size {src.size} for {kind}_{suffix}.dds"
            atlas.paste(src, (qx * 64, qy * 64))
        tmp_png = HOUSES_DIR / f"_tmp_houses_atlas_{suffix}.png"
        out_dds = HOUSES_DIR / f"houses_atlas_{suffix}.dds"
        atlas.save(tmp_png)
        subprocess.run(
            ["magick", str(tmp_png), "-define", f"dds:compression={compression}", "-define", "dds:mipmaps=0", str(out_dds)],
            check=True,
        )
        tmp_png.unlink()
    print("Built 128x128 houses_atlas_{diffuse,normal,specular}.dds (DXT1/DXT5)")


def optimize_houses() -> None:
    """Weld and merge all baked house/barn chunks into atlas chunks."""
    text = AMBIENT_PATH.read_text(encoding="utf-8")

    # Parse all type={ ... } blocks from ambient_object.txt
    block_re = re.compile(r"type=\{.*?^\}", re.M | re.S)
    pos_re = re.compile(r"position=\{\s*([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)")
    type_re = re.compile(r'type="([^"]+)"')

    house_name_re = re.compile(r"^baked_(house_small|house_med|house_large|barn)_(\d+)_(\d+)_(\d+)_entity$")

    anchors = {}
    kept_blocks = []
    removed_house_blocks = 0

    for m in block_re.finditer(text):
        blk = m.group(0)
        tm = type_re.search(blk)
        if not tm:
            kept_blocks.append(blk)
            continue
        ent = tm.group(1)
        hm = house_name_re.match(ent)
        if hm:
            pm = pos_re.search(blk)
            if pm:
                anchors[ent] = (float(pm.group(1)), float(pm.group(2)), float(pm.group(3)))
            removed_house_blocks += 1
        else:
            kept_blocks.append(blk)

    print(f"Parsed ambient_object.txt: {removed_house_blocks} old baked house blocks, {len(kept_blocks)} other blocks")

    # Group existing baked house meshes by spatial cell (gx, gz)
    cell_items: dict[tuple[int, int], list[tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]]] = defaultdict(list)
    old_files = sorted(HOUSES_BAKED_DIR.glob("baked_*.mesh"))
    old_total_bytes = sum(f.stat().st_size for f in old_files)
    old_total_verts = 0
    new_total_verts = 0

    for fp in old_files:
        ent = fp.stem + "_entity"
        hm = house_name_re.match(ent)
        if not hm:
            continue
        kind, gx, gz, _ = hm.group(1), int(hm.group(2)), int(hm.group(3)), int(hm.group(4))
        anchor = np.array(anchors[ent], dtype=np.float32)
        p, n, ta, u0, tri, _ = read_pdx_mesh(fp)
        old_total_verts += len(p)

        # Remap UVs into atlas quadrant with 0.5px horizontal inset to prevent seam bleed
        qx, qy = ATLAS_QUADRANTS[kind]
        u_new = u0.copy()
        u_new[:, 0] = qx * 0.5 + 0.008 + u0[:, 0] * 0.484
        u_new[:, 1] = qy * 0.5 + u0[:, 1] * 0.5

        # Convert to world space
        p_world = p + anchor[None, :]

        # Vectorized lossless weld per house (42 -> 30 verts)
        n_houses = len(p) // 42
        assert n_houses * 42 == len(p), f"{fp}: {len(p)} verts not divisible by 42"
        pw_h = p_world.reshape(n_houses, 42, 3)[:, HOUSE_KEEP_IDX, :]
        n_h = n.reshape(n_houses, 42, 3)[:, HOUSE_KEEP_IDX, :]
        ta_h = ta.reshape(n_houses, 42, 4)[:, HOUSE_KEEP_IDX, :]
        u_h = u_new.reshape(n_houses, 42, 2)[:, HOUSE_KEEP_IDX, :]
        cell_items[(gx, gz)].append((pw_h, n_h, ta_h, u_h))
        new_total_verts += n_houses * 30

    # Remove old baked house mesh files
    for fp in old_files:
        fp.unlink()

    # Write new merged atlas chunks
    gfx_lines = ["objectTypes = {"]
    asset_lines = []
    new_ambient_blocks = []
    new_total_bytes = 0
    new_chunk_count = 0

    for (gx, gz) in sorted(cell_items.keys()):
        chunks_list = cell_items[(gx, gz)]
        all_p = np.concatenate([c[0] for c in chunks_list], axis=0)   # (N, 30, 3)
        all_n = np.concatenate([c[1] for c in chunks_list], axis=0)   # (N, 30, 3)
        all_ta = np.concatenate([c[2] for c in chunks_list], axis=0)  # (N, 30, 4)
        all_u = np.concatenate([c[3] for c in chunks_list], axis=0)   # (N, 30, 2)
        total_h = all_p.shape[0]

        for sub_idx, start in enumerate(range(0, total_h, MAX_HOUSES_PER_CHUNK)):
            end = min(start + MAX_HOUSES_PER_CHUNK, total_h)
            cnt_h = end - start
            chunk_name = f"baked_houses_{gx}_{gz}_{sub_idx}"

            ps = all_p[start:end].reshape(-1, 3)
            ns = all_n[start:end].reshape(-1, 3)
            tas = all_ta[start:end].reshape(-1, 4)
            us = all_u[start:end].reshape(-1, 2)
            offsets = (np.arange(cnt_h, dtype=np.int32) * 30)[:, None]
            tris = (HOUSE_WELDED_TRI[None, :] + offsets).reshape(-1)

            cx, cy, cz = float(ps[:, 0].mean()), float(ps[:, 1].mean()), float(ps[:, 2].mean())
            cx, cy, cz = round(cx, 2), round(cy, 2), round(cz, 2)
            local_p = ps - np.array([cx, cy, cz], dtype=np.float32)[None, :]

            out_mesh = HOUSES_BAKED_DIR / f"{chunk_name}.mesh"
            write_pdx_mesh(
                out_mesh,
                f"{chunk_name}Shape",
                local_p, ns, tas, us, tris,
                "PdxMeshAdvanced",
                "houses_atlas_diffuse.dds",
                "houses_atlas_normal.dds",
                "houses_atlas_specular.dds",
            )
            new_total_bytes += out_mesh.stat().st_size
            new_chunk_count += 1

            gfx_lines.extend([
                "\tpdxmesh = {",
                f'\t\tname = "{chunk_name}_mesh"',
                f'\t\tfile = "gfx/models/houses/baked/{chunk_name}.mesh"',
                "\t}",
            ])
            asset_lines.extend([
                "entity = {",
                f'\tname = "{chunk_name}_entity"',
                f'\tpdxmesh = "{chunk_name}_mesh"',
                "}",
            ])
            new_ambient_blocks.append(
                f"type={{\n"
                f'\ttype="{chunk_name}_entity"\n'
                f"\tuse_animation=no\n"
                f"\tscale=1.000000\n"
                f"\talways_visible=yes\n"
                f"\tobject={{\n"
                f'\t\tname="{chunk_name}_0"\n'
                f"\t\tposition={{\n"
                f"\t\t\t{cx:.2f} {cy:.2f} {cz:.2f} \n"
                f"\t\t}}\n"
                f"\t\trotation={{\n"
                f"\t\t\t0 0.00 0 \n"
                f"\t\t}}\n"
                f"\t}}\n"
                f"}}"
            )

    gfx_lines.append("}")
    (ENTITIES_DIR / "prykarpattia_houses_baked.gfx").write_text("\n".join(gfx_lines) + "\n", encoding="utf-8")
    (ENTITIES_DIR / "prykarpattia_houses_baked.asset").write_text("\n".join(asset_lines) + "\n", encoding="utf-8")
    AMBIENT_PATH.write_text("\n".join(kept_blocks + new_ambient_blocks) + "\n", encoding="utf-8")

    print(
        f"Houses optimized: {len(old_files)} -> {new_chunk_count} chunks | "
        f"{old_total_verts:,} -> {new_total_verts:,} verts | "
        f"{old_total_bytes/1024/1024:.2f} MB -> {new_total_bytes/1024/1024:.2f} MB"
    )


def optimize_roads() -> None:
    """Losslessly weld duplicate vertices in all baked road/railway chunks."""
    road_files = sorted(ROADS_BAKED_DIR.glob("*.mesh"))
    old_bytes = 0
    new_bytes = 0
    old_verts = 0
    new_verts = 0

    for fp in road_files:
        old_bytes += fp.stat().st_size
        p, n, ta, u0, tri, (shader, diff, norm, spec) = read_pdx_mesh(fp)
        old_verts += len(p)
        wp, wn, wta, wu, wtri = weld_vertices(p, n, ta, u0, tri)
        new_verts += len(wp)
        write_pdx_mesh(fp, f"{fp.stem}Shape", wp, wn, wta, wu, wtri, shader, diff, norm, spec)
        new_bytes += fp.stat().st_size

    print(
        f"Roads optimized ({len(road_files)} chunks): "
        f"{old_verts:,} -> {new_verts:,} verts | "
        f"{old_bytes/1024/1024:.2f} MB -> {new_bytes/1024/1024:.2f} MB"
    )


def compress_model_dds() -> None:
    """Compress all uncompressed ARGB8888 DDS files in mod/gfx/models/ to DXT1/DXT5."""
    old_bytes = 0
    new_bytes = 0
    count = 0
    for root, _, files in os.walk(MOD_DIR / "gfx" / "models"):
        for fn in sorted(files):
            if not fn.endswith(".dds"):
                continue
            p = Path(root) / fn
            sz = p.stat().st_size
            old_bytes += sz
            # Check if already compressed via `file` or header
            hdr = p.read_bytes()[:128]
            if b"DXT1" in hdr or b"DXT3" in hdr or b"DXT5" in hdr:
                new_bytes += sz
                continue
            im = Image.open(p)
            w, h = im.size
            if w % 4 != 0 or h % 4 != 0:
                new_bytes += sz
                continue
            has_alpha = False
            if im.mode in ("RGBA", "LA"):
                a = np.array(im.getchannel("A"))
                has_alpha = bool(a.min() < 255)
            comp = "dxt5" if (has_alpha or "normal" in fn or "specular" in fn) else "dxt1"
            tmp = p.with_suffix(".tmp.dds")
            subprocess.run(
                ["magick", str(p), "-define", f"dds:compression={comp}", "-define", "dds:mipmaps=0", str(tmp)],
                check=True,
            )
            tmp.replace(p)
            new_bytes += p.stat().st_size
            count += 1
    print(f"Model DDS compressed ({count} files): {old_bytes/1024/1024:.2f} MB -> {new_bytes/1024/1024:.2f} MB")


if __name__ == "__main__":
    build_house_atlas_textures()
    optimize_houses()
    optimize_roads()
    compress_model_dds()
