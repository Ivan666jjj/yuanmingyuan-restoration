#!/usr/bin/env python3
"""
小有天园（xiaoyoutianyuan）Blender 5.3.1 参数化建模脚本。

考据依据（公开史料与仓库条目摘要，不上传版权图版）：
- 长春园思永斋景区内的一处园中园，见《日下旧闻考》与思永斋平面图标注；
- 方案为环水围墙小岛院落：白墙宫门围合，内叠高峻太湖石假山，配三间卷棚顶书斋（悬繁体右起「園天有小」匾）、
  西北观景方亭、曲折游廊与南向单孔汉白玉石拱桥。

Usage:
  /snap/bin/blender --background --python scripts/3d/xiaoyoutianyuan.py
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


def add_soft_willow(grp, x, y, z0, h=6.2, r=1.9):
    grp.add_cylinder((x, y, z0 + h * 0.28), 0.16, h * 0.56, "bark_brown", segments=7)
    grp.add_sphere((x, y, z0 + h * 0.72), r * 0.90, (1.12, 1.04, 0.72), "willow_leaf", seg=10, ring=7)
    for k in range(5):
        ang = k * (math.pi * 2.0 / 5.0) + 0.35
        grp.add_sphere(
            (x + math.cos(ang) * r * 0.56, y + math.sin(ang) * r * 0.56, z0 + h * 0.62),
            r * 0.50, (0.95, 0.95, 0.86), "willow_leaf", seg=8, ring=6,
        )


def build_scene(mats):
    # 1. Encircling pond & walled rectangular garden-within-a-garden islet
    env = MeshGroup("XYTY_Islet_Wall", mats)
    env.add_box((0.0, 0.0, -0.36), (66.0, 62.0, 0.52), "water_lake")
    env.add_box((0.0, 2.5, 0.04), (34.0, 28.0, 0.68), "grass")
    for cx, cy, sx, sy in [
        (0.0, -11.7, 34.8, 0.95), (0.0, 16.7, 34.8, 0.95),
        (-17.2, 2.5, 0.95, 28.8), (17.2, 2.5, 0.95, 28.8),
    ]:
        env.add_box((cx, cy, 0.08), (sx, sy, 0.74), "stone_bank")
    env.add_box((0.0, 1.5, 0.40), (24.0, 18.5, 0.08), "paving_court")
    # South opposite bank receiving bridge
    env.add_box((0.0, -21.0, 0.00), (34.0, 8.0, 0.58), "grass")
    env.add_box((0.0, -16.8, 0.04), (34.4, 0.9, 0.64), "stone_bank")
    env.add_box((0.0, -18.8, 0.30), (6.0, 4.2, 0.07), "paving_path")

    # Courtyard enclosure wall (whitewashed lower garden wall with grey tile coping)
    for cx, cy, sx, sy in [
        (-8.6, -9.2, 12.2, 0.58), (8.6, -9.2, 12.2, 0.58),
        (0.0, 14.5, 29.8, 0.58), (-14.8, 2.6, 0.58, 24.0), (14.8, 2.6, 0.58, 24.0),
    ]:
        env.add_box((cx, cy, 1.55), (sx, sy, 2.3), "marble_white")
        env.add_box((cx, cy, 2.78), (sx + 0.25, sy + 0.25, 0.24), "roof_gray")
    env.finalize()

    # 2. Central 3-bay rolled-ridge study hall, entrance gate, corner pavilion, rockery & corridors
    arch = MeshGroup("XYTY_Architecture", mats)
    # South garden gate opening at (0, -9.2)
    arch.add_box((0.0, -9.2, 1.75), (4.8, 0.85, 3.0), "wall_palace_red")
    arch.add_box((0.0, -9.2, 1.25), (2.2, 1.0, 2.0), "timber_red")
    arch.add_qing_roof(0.0, -9.2, 3.25, 5.4, 2.4, ridge_h=1.22, tile_mk="roof_gray", trim_mk="glaze_green")

    # Main 3-bay rolled-ridge study hall (卷棚顶)
    z1 = arch.add_xumizuo_platform(0.0, 3.8, 0.42, 14.4, 9.2, h=0.80, balustrades=True)
    arch.add_column_grid(0.0, 3.8, z1, 11.4, 5.8, bays=3, col_h=3.55, col_r=0.17)
    arch.add_eave_bracket_band(0.0, 3.8, z1 + 3.55, 11.4, 5.8, bays=3)
    arch.add_qing_roof(0.0, 3.8, z1 + 3.55, 12.2, 6.4, ridge_h=2.45, tile_mk="roof_gray", trim_mk="glaze_green", rolled=True)
    add_plaque_board("XYTY_Plaque_Main", (0.0, 0.58, z1 + 2.92), 2.8, 0.68, mats, mat_key="plaque_main")

    # East side annex hall + covered corridors
    arch.add_courtyard_hall(
        10.2, -1.5, z0=0.42, bays=3, bay_w=2.4, depth=4.4, col_h=2.85,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True, rot_z=-math.pi * 0.5,
    )
    arch.add_corridor((6.5, 3.5), (10.2, 2.6), z0=0.42, width=1.8, height=2.60)
    arch.add_corridor((-10.2, -1.5), (-10.2, 8.2), z0=0.42, width=1.8, height=2.60)

    # Raised northwest rockery viewing square pavilion ("小有天")
    px, py = -9.6, 8.6
    arch.add_box((px, py, 1.35), (6.4, 6.4, 1.9), "rock_taihu")
    pz = arch.add_xumizuo_platform(px, py, 2.30, 4.8, 4.8, h=0.46, balustrades=False)
    for sx in (-1.52, 1.52):
        for sy in (-1.52, 1.52):
            arch.add_cylinder((px + sx, py + sy, pz + 1.42), 0.12, 2.84, "timber_red", segments=10)
            arch.add_cylinder((px + sx, py + sy, pz + 0.08), 0.18, 0.16, "marble_white", segments=10)
    arch.add_box((px, py, pz + 2.74), (3.5, 3.5, 0.24), "eave_painted")
    arch.add_pyramid_roof(px, py, pz + 2.86, 3.8, ridge_h=1.95, tile_mk="roof_gray", trim_mk="glaze_green")

    # Single-arch white-marble entrance bridge spanning the south channel
    arch.add_marble_bridge(0.0, -14.2, z_water=-0.04, span=6.4, width=3.0, arch_rise=1.18, rot_z=math.pi * 0.5)
    arch.finalize()

    # 3. Dramatic Taihu rockery peaks, lotus pads, willows & pines
    nat = MeshGroup("XYTY_Landscape", mats)
    rng = random.Random(1755)
    for rx, ry, rz, rs in [
        (-8.8, -1.8, 1.65, 1.8), (8.2, 8.8, 2.15, 2.2), (1.5, 11.2, 2.0, 2.1),
        (-2.2, 11.5, 2.45, 2.4), (10.8, 5.2, 1.45, 1.5), (-11.8, 4.2, 1.5, 1.6),
    ]:
        nat.add_sphere((rx, ry, rz), 1.05 * rs, (1.15, 1.05, 1.25), "rock_taihu", seg=8, ring=6)
        nat.add_sphere((rx + 0.9, ry - 0.5, rz - 0.45), 0.72 * rs, (1.2, 1.0, 0.85), "rock_taihu", seg=8, ring=6)

    for _ in range(30):
        lx = rng.uniform(-16.0, 16.0)
        ly = rng.uniform(-16.2, -12.4)
        if abs(lx) < 3.2:
            continue
        nat.add_cylinder((lx, ly, -0.07), rng.uniform(0.32, 0.58), 0.04, "willow_leaf", segments=10)

    for wx, wy, wh in [(-11.5, -18.8, 6.0), (11.2, -18.5, 6.0), (-15.8, -7.8, 5.8), (15.8, -7.5, 5.8)]:
        add_soft_willow(nat, wx, wy, 0.34, h=wh, r=1.85)

    nat.add_tree_cluster([(-12.2, 12.2, 0.36), (11.8, 12.0, 0.36), (4.8, 12.6, 0.36)], style="pine", seed=1755)
    nat.add_tree_cluster([(-10.8, -6.2, 0.36), (8.2, -5.8, 0.36)], style="ginkgo", seed=1860)
    nat.finalize()


def main():
    clear_scene()
    tmp_dir = SCRIPT_DIR / "_tmp_plaques"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    plaque_png = generate_plaque_texture(
        tmp_dir / "plaque_xiaoyoutianyuan.png",
        ["園", "天", "有", "小"],
        size=(1080, 270),
    )
    mats = build_standard_palette(plaque_path=plaque_png)
    build_scene(mats)
    export_glb(REPO_ROOT / "public" / "models" / "xiaoyoutianyuan.glb")

    if plaque_png.exists():
        plaque_png.unlink()
    if tmp_dir.exists() and not any(tmp_dir.iterdir()):
        tmp_dir.rmdir()

    hero = add_camera("Cam_Hero", (-25.0, -37.0, 18.0), (0.0, 2.0, 2.6), lens=34.0)
    front = add_camera("Cam_Front", (0.0, -86.0, 6.5), (0.0, 2.0, 3.8), ortho_scale=74.0)
    side = add_camera("Cam_Side", (-86.0, 2.0, 6.5), (0.0, 2.0, 3.8), ortho_scale=74.0)
    oblique = add_camera("Cam_Oblique", (-48.0, -52.0, 42.0), (0.0, 2.0, 2.4), ortho_scale=84.0)
    render_standard_views(REPO_ROOT / "public" / "images" / "3d", "xiaoyoutianyuan", hero, front, side, oblique)


if __name__ == "__main__":
    main()
