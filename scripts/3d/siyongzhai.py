#!/usr/bin/env python3
"""
思永斋（siyongzhai）Blender 5.3.1 参数化精修重建脚本（替换 Auto-15 低模体量）。

依据 `sceneEvidence.json` / 《圆明园百景图志》条目摘要：
- 位于含经堂西侧偏南环岛上，为长春园重要园中园，四面环水；
- 乾隆十二年（1747）基本建成，主殿五间灰瓦歇山顶思永斋（悬繁体右起「齋永思」匾）；
- 含横秀亭、抱清楼（二层重檐楼阁）、迎步廊、东西配屋、跨水石桥及环岛太湖石松柳。

Usage:
  /snap/bin/blender --background --python scripts/3d/siyongzhai.py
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
    # 1. Ring-moated island surrounded by open Changchun Yuan lake & stone bridges
    env = MeshGroup("SYZ_Island_Lake", mats)
    env.add_box((0.0, 0.0, -0.36), (80.0, 76.0, 0.52), "water_lake")
    # Central island plateau with dressed bluestone revetment
    env.add_box((0.0, 1.0, 0.06), (48.0, 42.0, 0.72), "grass")
    for cx, cy, sx, sy in [
        (0.0, -20.2, 48.8, 1.0), (0.0, 22.2, 48.8, 1.0),
        (-24.2, 1.0, 1.0, 42.8), (24.2, 1.0, 1.0, 42.8),
    ]:
        env.add_box((cx, cy, 0.10), (sx, sy, 0.76), "stone_bank")
    # Paved central courtyard
    env.add_box((-1.0, -1.5, 0.42), (30.0, 24.0, 0.09), "paving_court")
    # Outer south & east shore abutments receiving marble bridges
    env.add_box((-2.0, -32.2, 0.04), (24.0, 9.0, 0.66), "grass")
    env.add_box((-2.0, -27.5, 0.08), (24.4, 0.8, 0.72), "stone_bank")
    env.add_box((34.2, 2.0, 0.04), (9.0, 20.0, 0.66), "grass")
    env.add_box((29.5, 2.0, 0.08), (0.8, 20.4, 0.72), "stone_bank")
    # Whitewashed Jiangnan-style garden walls framing the inner residence
    env.add_box((-1.0, 14.2, 1.85), (34.0, 0.65, 2.85), "wall_white")
    env.add_box((-1.0, 14.2, 3.35), (34.4, 1.05, 0.25), "roof_gray")
    env.add_box((-17.8, 2.0, 1.85), (0.65, 24.5, 2.85), "wall_white")
    env.add_box((-17.8, 2.0, 3.35), (1.05, 24.9, 0.25), "roof_gray")
    env.finalize()

    # 2. Siyong Zhai Main Hall, Baoqing Lou 2-story tower, Hengxiu Pavilion & Yingbu Lang corridors
    arch = MeshGroup("SYZ_Architecture", mats)
    # Main Hall: 思永斋 (5-bay grey-tile xieshan hall on Sumeru platform)
    zm = arch.add_xumizuo_platform(-2.0, 1.5, 0.42, 19.6, 12.2, h=0.98, balustrades=True)
    arch.add_column_grid(-2.0, 1.5, zm, 16.4, 7.6, bays=5, col_h=3.85, col_r=0.18)
    arch.add_eave_bracket_band(-2.0, 1.5, zm + 3.85, 16.4, 7.6, bays=5)
    arch.add_qing_roof(-2.0, 1.5, zm + 3.85, 17.2, 8.2, ridge_h=3.05, tile_mk="roof_gray", trim_mk="glaze_green")
    add_plaque_board("SYZ_Plaque_Main", (-2.0, -2.55, zm + 3.05), 3.1, 0.85, mats, mat_key="plaque_main")

    # 3-bay entry gatehouse facing south bridge
    arch.add_courtyard_hall(
        -2.0, -14.2, z0=0.42, bays=3, bay_w=3.2, depth=5.2, col_h=3.15,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True,
    )

    # Baoqing Lou (抱清楼: two-story lakeside building on the northeast quadrant)
    zb = arch.add_xumizuo_platform(13.2, 6.2, 0.42, 11.4, 8.8, h=0.86, balustrades=True)
    arch.add_column_grid(13.2, 6.2, zb, 9.0, 5.8, bays=3, col_h=3.25, col_r=0.16)
    arch.add_eave_bracket_band(13.2, 6.2, zb + 3.25, 9.0, 5.8, bays=3)
    arch.add_qing_roof(13.2, 6.2, zb + 3.25, 9.8, 6.4, ridge_h=1.95, tile_mk="roof_gray", trim_mk="glaze_green", skip_ridge=True)
    zb2 = zb + 4.30
    arch.add_box((13.2, 6.2, zb2 + 0.30), (8.2, 5.2, 0.62), "marble_white")
    arch.add_column_grid(13.2, 6.2, zb2 + 0.60, 7.6, 4.8, bays=3, col_h=2.95, col_r=0.14)
    arch.add_eave_bracket_band(13.2, 6.2, zb2 + 3.55, 7.6, 4.8, bays=3)
    arch.add_qing_roof(13.2, 6.2, zb2 + 3.55, 8.4, 5.6, ridge_h=2.55, tile_mk="roof_gray", trim_mk="glaze_green")

    # Hengxiu Ting (横秀亭: double-eave square waterside pavilion on SW corner)
    px, py = -12.6, -9.2
    pz = arch.add_xumizuo_platform(px, py, 0.42, 6.0, 6.0, h=0.62, balustrades=False)
    for sx in (-1.95, 1.95):
        for sy in (-1.95, 1.95):
            arch.add_cylinder((px + sx, py + sy, pz + 1.60), 0.13, 3.2, "timber_red", segments=10)
            arch.add_cylinder((px + sx, py + sy, pz + 0.08), 0.21, 0.16, "marble_white", segments=10)
    arch.add_box((px, py, pz + 3.05), (4.3, 4.3, 0.26), "eave_painted")
    arch.add_pyramid_roof(px, py, pz + 3.16, 4.6, ridge_h=1.30, tile_mk="roof_gray", trim_mk="glaze_green")
    arch.add_pyramid_roof(px, py, pz + 4.35, 2.8, ridge_h=1.75, tile_mk="roof_gray", trim_mk="glaze_green")

    # East-side study wing (结春芳) & west garden gallery (迎步廊)
    arch.add_courtyard_hall(
        13.6, -7.2, z0=0.42, bays=3, bay_w=2.9, depth=5.0, col_h=3.05,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True, rot_z=math.pi * 0.5,
    )
    arch.add_corridor((-12.6, -5.8), (-12.6, 10.5), z0=0.42, width=2.2, height=3.05)
    arch.add_corridor((-11.8, 10.5), (8.2, 10.5), z0=0.42, width=2.2, height=3.05)
    arch.add_corridor((4.0, -14.2), (12.2, -14.2), z0=0.42, width=2.1, height=2.95)
    # Rear lakeside pavilion tucked beyond north wall
    arch.add_courtyard_hall(
        -2.5, 18.2, z0=0.42, bays=3, bay_w=2.8, depth=4.6, col_h=3.0,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True,
    )

    # South & East white-marble arched bridges linking the island across the moat
    arch.add_marble_bridge(-2.0, -23.8, z_water=-0.02, span=8.4, width=3.0, arch_rise=1.20, rot_z=math.pi * 0.5)
    arch.add_marble_bridge(26.8, 2.0, z_water=-0.02, span=7.4, width=2.8, arch_rise=1.05, rot_z=0.0)
    arch.finalize()

    # 3. Taihu rockeries, lotus pads, weeping willows & ancient pines
    nat = MeshGroup("SYZ_Landscape", mats)
    rng = random.Random(1748)
    for rx, ry, rs in [
        (-19.8, 15.5, 2.3), (18.8, 16.5, 2.5), (-19.2, -15.2, 1.8), (20.2, -15.0, 2.0),
        (5.5, 18.0, 1.9), (-11.0, 18.2, 1.8),
    ]:
        nat.add_sphere((rx, ry, 0.4 + 0.85 * rs), 1.15 * rs, (1.42, 1.15, 0.90), "rock_taihu", seg=8, ring=6)
        nat.add_sphere((rx + 1.3 * rs * 0.5, ry - 0.7, 0.4 + 0.52 * rs), 0.78 * rs, (1.2, 1.0, 0.80), "rock_taihu", seg=8, ring=6)

    for _ in range(42):
        side = rng.choice(("w", "e", "s", "n"))
        if side == "w":
            lx, ly = rng.uniform(-35.0, -26.5), rng.uniform(-22.0, 22.0)
        elif side == "e":
            lx, ly = rng.uniform(25.8, 30.0), rng.uniform(-20.0, -4.0)
        elif side == "s":
            lx, ly = rng.uniform(-26.0, -10.0), rng.uniform(-26.0, -21.5)
        else:
            lx, ly = rng.uniform(-20.0, 20.0), rng.uniform(24.0, 32.0)
        nat.add_cylinder((lx, ly, -0.07), rng.uniform(0.38, 0.70), 0.04, "willow_leaf", segments=10)

    for wx, wy, wh in [
        (-21.2, 4.0, 6.4), (-21.0, -11.0, 6.0), (21.5, -10.8, 6.2),
        (21.5, 12.8, 6.4), (-11.5, -19.0, 5.8), (11.0, -19.0, 6.0),
        (14.5, 19.8, 6.2), (-14.5, 19.5, 6.0),
    ]:
        add_soft_willow(nat, wx, wy, 0.36, h=wh, r=1.95)

    nat.add_tree_cluster(
        [(-16.0, 17.5, 0.36), (-7.0, 20.0, 0.36), (6.5, 20.0, 0.36), (17.0, 18.0, 0.36), (-19.5, 10.5, 0.36)],
        style="pine", seed=1748,
    )
    nat.add_tree_cluster([(6.2, -17.6, 0.36), (-19.0, -2.5, 0.36), (32.0, -4.5, 0.34)], style="ginkgo", seed=1860)
    nat.finalize()


def main():
    clear_scene()
    tmp_dir = SCRIPT_DIR / "_tmp_plaques"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    plaque_png = generate_plaque_texture(
        tmp_dir / "plaque_siyongzhai.png",
        ["齋", "永", "思"],
        size=(840, 270),
    )
    mats = build_standard_palette(plaque_path=plaque_png)
    build_scene(mats)
    export_glb(REPO_ROOT / "public" / "models" / "siyongzhai.glb")

    if plaque_png.exists():
        plaque_png.unlink()
    if tmp_dir.exists() and not any(tmp_dir.iterdir()):
        tmp_dir.rmdir()

    hero = add_camera("Cam_Hero", (-36.0, -48.0, 22.0), (0.0, 0.0, 3.0), lens=32.0)
    front = add_camera("Cam_Front", (0.0, -104.0, 9.0), (0.0, 0.0, 3.8), ortho_scale=88.0)
    side = add_camera("Cam_Side", (-104.0, 0.0, 9.0), (0.0, 0.0, 3.8), ortho_scale=88.0)
    oblique = add_camera("Cam_Oblique", (-58.0, -64.0, 48.0), (0.0, 0.0, 2.8), ortho_scale=98.0)
    render_standard_views(REPO_ROOT / "public" / "images" / "3d", "siyongzhai", hero, front, side, oblique)


if __name__ == "__main__":
    main()
