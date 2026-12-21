#!/usr/bin/env python3
"""
延寿寺（yanshousi）Blender 5.3.1 参数化重建脚本（绮春园西路 108 景）。

依据仓库 108 景条目记载：
- 位于绮春园西路，亦称竹林院，与清夏斋东西并列；
- 红墙围合的清代皇家寺庙园林：南向三间山门、中庭青铜香炉、五间歇山顶大殿（悬繁体右起「寺壽延」匾）、
  东西三间配殿与对称钟鼓方亭，环绕苍翠竹林感绿植与古松。

Usage:
  /snap/bin/blender --background --python scripts/3d/yanshousi.py
"""

import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[1]
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from ymy_kit import (
    MeshGroup,
    add_camera,
    build_standard_palette,
    clear_scene,
    export_glb,
    generate_plaque_texture,
    render_standard_views,
)


def add_plaque_board(name, center, width, height, mats, mat_key="plaque_main"):
    cx, cy, cz = center
    hw, hh = width * 0.5, height * 0.5
    thick = 0.08
    frame = MeshGroup(f"{name}_Frame", mats)
    frame.add_box((cx, cy, cz), (width + 0.16, thick, height + 0.14), "bronze_gold")
    frame.finalize()

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    y_front = -thick * 0.5 - 0.014
    v0 = bm.verts.new(Vector((cx - hw, cy + y_front, cz - hh)))
    v1 = bm.verts.new(Vector((cx + hw, cy + y_front, cz - hh)))
    v2 = bm.verts.new(Vector((cx + hw, cy + y_front, cz + hh)))
    v3 = bm.verts.new(Vector((cx - hw, cy + y_front, cz + hh)))
    f = bm.faces.new([v0, v1, v2, v3])
    for loop, uv in zip(f.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
        loop[uv_layer].uv = uv
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mats[mat_key])
    return obj


def add_bamboo_grove(grp, cx, cy, z0, count=14, spread=3.2, seed=42):
    rng = random.Random(seed)
    for _ in range(count):
        ox = cx + rng.uniform(-spread, spread)
        oy = cy + rng.uniform(-spread, spread)
        h = rng.uniform(4.8, 7.6)
        grp.add_cylinder((ox, oy, z0 + h * 0.5), 0.08, h, "willow_leaf", segments=6)
        grp.add_sphere((ox, oy, z0 + h * 0.88), rng.uniform(0.95, 1.35), (1.05, 1.05, 0.80), "willow_leaf", seg=7, ring=5)


def build_scene(mats):
    # 1. Grounded imperial red-walled temple precinct surrounded by bamboo & pine forest
    env = MeshGroup("YSS_Precinct", mats)
    env.add_box((0.0, 0.0, -0.05), (84.0, 76.0, 0.84), "grass")
    # Paved central temple courtyard
    env.add_box((0.0, -1.0, 0.40), (34.0, 34.0, 0.08), "paving_court")
    # Axial imperial walkway from south gate to main hall
    env.add_box((0.0, -8.5, 0.43), (4.6, 21.0, 0.05), "marble_white")
    # Red temple enclosure walls (with opening at south gate)
    for cx, cy, sx, sy in [
        (-19.5, 0.0, 0.68, 40.0), (19.5, 0.0, 0.68, 40.0),
        (0.0, 20.0, 39.6, 0.68),
        (-12.2, -20.0, 15.2, 0.68), (12.2, -20.0, 15.2, 0.68),
    ]:
        env.add_box((cx, cy, 2.05), (sx, sy, 3.35), "wall_palace_red")
        env.add_box((cx, cy, 3.82), (sx + 0.36, sy + 0.36, 0.28), "roof_gray")
    env.finalize()

    # 2. Temple architecture: 5-bay main hall, flanking side halls, twin bell/drum pavilions, incense burner & south gate
    arch = MeshGroup("YSS_Architecture", mats)
    z0 = 0.44
    zm = arch.add_xumizuo_platform(0.0, 4.5, z0, 22.4, 13.0, h=1.08, balustrades=True)
    arch.add_column_grid(0.0, 4.5, zm, 18.6, 8.6, bays=5, col_h=4.20, col_r=0.19)
    arch.add_eave_bracket_band(0.0, 4.5, zm + 4.20, 18.6, 8.6, bays=5)
    arch.add_qing_roof(0.0, 4.5, zm + 4.20, 19.6, 9.4, ridge_h=3.35, tile_mk="roof_gray", trim_mk="glaze_green")
    add_plaque_board("YSS_Plaque_Main", (0.0, -0.02, zm + 3.25), 3.1, 0.86, mats, mat_key="plaque_main")

    # Central gilded bronze incense burner (香炉)
    arch.add_box((0.0, -5.8, z0 + 0.42), (1.85, 1.45, 0.84), "marble_white")
    arch.add_box((0.0, -5.8, z0 + 1.25), (1.35, 0.95, 0.82), "bronze_gold")
    arch.add_box((0.0, -5.8, z0 + 1.78), (1.55, 1.12, 0.22), "bronze_gold")

    # East & west side halls (配殿)
    for sx in (-13.6, 13.6):
        arch.add_courtyard_hall(
            sx, -4.5, z0=z0, bays=3, bay_w=3.1, depth=5.0, col_h=3.20,
            tile_mk="roof_gray", trim_mk="glaze_green", rolled=True, rot_z=math.pi * 0.5,
        )
    # Twin bell & drum square pavilions (钟鼓亭) flanking inner forecourt
    for px in (-10.2, 10.2):
        py = -12.6
        pz = arch.add_xumizuo_platform(px, py, z0, 5.0, 5.0, h=0.62, balustrades=False)
        for sx in (-1.65, 1.65):
            for sy in (-1.65, 1.65):
                arch.add_cylinder((px + sx, py + sy, pz + 1.65), 0.13, 3.3, "timber_red", segments=10)
        arch.add_box((px, py, pz + 3.20), (3.7, 3.7, 0.26), "eave_painted")
        arch.add_pyramid_roof(px, py, pz + 3.32, 4.1, ridge_h=2.15, tile_mk="roof_gray", trim_mk="glaze_green")

    # South 3-bay mountain gate (山门)
    arch.add_courtyard_hall(
        0.0, -20.0, z0=z0, bays=3, bay_w=3.1, depth=5.0, col_h=3.45,
        tile_mk="roof_gray", trim_mk="glaze_green",
    )
    arch.finalize()

    # 3. Signature bamboo groves (竹林院) & ancient pines outside the red walls
    nat = MeshGroup("YSS_Landscape", mats)
    for bx, by, sd in [(-24.5, 10.5, 11), (24.5, 10.5, 12), (-24.5, -8.5, 13), (24.5, -8.5, 14), (-11.0, 24.5, 15), (11.0, 24.5, 16)]:
        add_bamboo_grove(nat, bx, by, 0.36, count=12, spread=3.2, seed=sd)
    nat.add_tree_cluster(
        [
            (-26.0, 2.0, 0.36), (26.0, 2.0, 0.36), (0.0, 25.0, 0.36),
            (-16.0, -26.0, 0.36), (16.0, -26.0, 0.36),
        ],
        style="pine", seed=1802,
    )
    nat.add_tree_cluster([(-6.8, -1.8, 0.36), (6.8, -1.8, 0.36)], style="ginkgo", seed=1860)
    nat.finalize()


def main():
    clear_scene()
    tmp_dir = SCRIPT_DIR / "_tmp_plaques"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    plaque_png = generate_plaque_texture(
        tmp_dir / "plaque_yanshousi.png",
        ["寺", "壽", "延"],
        size=(960, 270),
    )
    mats = build_standard_palette(plaque_path=plaque_png)
    build_scene(mats)
    export_glb(REPO_ROOT / "public" / "models" / "yanshousi.glb")

    if plaque_png.exists():
        plaque_png.unlink()
    if tmp_dir.exists() and not any(tmp_dir.iterdir()):
        tmp_dir.rmdir()

    hero = add_camera("Cam_Hero", (-34.0, -48.0, 21.0), (0.0, 0.5, 3.8), lens=30.0)
    front = add_camera("Cam_Front", (0.0, -102.0, 10.0), (0.0, 0.5, 4.6), ortho_scale=92.0)
    side = add_camera("Cam_Side", (-102.0, 0.5, 10.0), (0.0, 0.5, 4.6), ortho_scale=92.0)
    oblique = add_camera("Cam_Oblique", (-58.0, -64.0, 50.0), (0.0, 0.5, 3.6), ortho_scale=102.0)
    render_standard_views(REPO_ROOT / "public" / "images" / "3d", "yanshousi", hero, front, side, oblique)


if __name__ == "__main__":
    main()
