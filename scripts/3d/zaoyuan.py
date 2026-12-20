#!/usr/bin/env python3
"""
藻园（zaoyuan）Blender 5.3.1 参数化精修重建脚本（替换 Auto-15 低模体量）。

依据 `sceneEvidence.json` / 《圆明园百景图志》条目摘要：
- 位于圆明园最西南隅，西、南两面倚园墙，东望山高水长，摹写江南园林；
- 含主院正殿（自远轩）、东侧长廊与二层楼阁（粹藻楼）、临水角亭、留清书屋与船坞水池；
- 南侧粉墙宫门与太湖石叠山环抱，外檐悬繁体右起匾「園藻」。

Usage:
  /snap/bin/blender --background --python scripts/3d/zaoyuan.py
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
    # 1. Bounded Jiangnan garden lake, dressed-stone island terrace, and perimeter garden walls
    env = MeshGroup("ZY_Site_Walls", mats)
    env.add_box((0.0, 0.0, -0.36), (72.0, 68.0, 0.52), "water_lake")
    # Main garden landmass
    env.add_box((0.0, 2.5, 0.04), (48.0, 38.0, 0.68), "grass")
    for cx, cy, sx, sy in [
        (0.0, -16.8, 48.8, 1.0), (0.0, 21.8, 48.8, 1.0),
        (-24.3, 2.5, 1.0, 38.8), (24.3, 2.5, 1.0, 38.8),
    ]:
        env.add_box((cx, cy, 0.08), (sx, sy, 0.74), "stone_bank")
    # Inner courtyard paving
    env.add_box((-2.5, -1.5, 0.40), (30.0, 21.0, 0.09), "paving_court")
    # East water-court pocket cut visually with raised stone rims
    env.add_box((15.8, -1.0, -0.10), (10.5, 16.0, 0.36), "water_lake")
    for cx, cy, sx, sy in [
        (15.8, -9.2, 11.2, 0.7), (15.8, 7.2, 11.2, 0.7),
        (10.5, -1.0, 0.7, 16.8), (21.1, -1.0, 0.7, 16.8),
    ]:
        env.add_box((cx, cy, 0.25), (sx, sy, 0.48), "stone_bank")

    # South & west palace garden walls (outer boundary of Yuanmingyuan SW corner)
    env.add_box((0.0, -14.8, 2.05), (44.0, 0.75, 3.3), "wall_palace_red")
    env.add_box((0.0, -14.8, 3.78), (44.4, 1.15, 0.28), "roof_gray")
    # Break visually at south gate (-11.5)
    env.add_box((-11.5, -14.8, 1.95), (4.6, 0.92, 3.5), "wall_palace_red")
    env.add_box((-11.5, -14.8, 1.35), (2.4, 1.08, 2.2), "timber_red")
    env.add_qing_roof(-11.5, -14.8, 3.75, 5.2, 2.4, ridge_h=1.25, tile_mk="roof_gray", trim_mk="glaze_green")

    env.add_box((-22.2, 3.0, 2.05), (0.75, 35.0, 3.3), "wall_palace_red")
    env.add_box((-22.2, 3.0, 3.78), (1.15, 35.4, 0.28), "roof_gray")
    env.finalize()

    # 2. Ziyuan Xuan main hall, Cuizao Lou 2-story pavilion, long gallery & Jiangnan wings
    arch = MeshGroup("ZY_Architecture", mats)
    # West-center main hall: 自远轩 (5-bay courtyard hall on Sumeru plinth)
    z1 = arch.add_xumizuo_platform(-9.0, 0.5, 0.42, 16.4, 10.6, h=0.82, balustrades=True)
    arch.add_column_grid(-9.0, 0.5, z1, 13.8, 6.8, bays=5, col_h=3.65, col_r=0.17)
    arch.add_eave_bracket_band(-9.0, 0.5, z1 + 3.65, 13.8, 6.8, bays=5)
    arch.add_qing_roof(-9.0, 0.5, z1 + 3.65, 14.4, 7.2, ridge_h=2.75, tile_mk="roof_gray", trim_mk="glaze_green", rolled=True)
    add_plaque_board("ZY_Plaque_Main", (-9.0, -3.12, z1 + 2.86), 2.4, 0.70, mats, mat_key="plaque_main")

    # Center-east 2-story hall: 粹藻楼 (3-bay double-eave gallery overlooking the pool)
    zc = arch.add_xumizuo_platform(4.2, 1.5, 0.42, 10.8, 8.6, h=0.80, balustrades=True)
    arch.add_column_grid(4.2, 1.5, zc, 8.4, 5.8, bays=3, col_h=3.3, col_r=0.16)
    arch.add_eave_bracket_band(4.2, 1.5, zc + 3.3, 8.4, 5.8, bays=3)
    arch.add_qing_roof(4.2, 1.5, zc + 3.3, 9.0, 6.2, ridge_h=1.95, tile_mk="roof_gray", trim_mk="glaze_green", skip_ridge=True)
    z2 = zc + 4.35
    arch.add_box((4.2, 1.5, z2 + 0.30), (7.6, 5.2, 0.64), "marble_white")
    arch.add_column_grid(4.2, 1.5, z2 + 0.62, 7.2, 4.6, bays=3, col_h=2.95, col_r=0.14)
    arch.add_eave_bracket_band(4.2, 1.5, z2 + 3.57, 7.2, 4.6, bays=3)
    arch.add_qing_roof(4.2, 1.5, z2 + 3.57, 8.0, 5.4, ridge_h=2.45, tile_mk="roof_gray", trim_mk="glaze_green")

    # Long east-west gallery linking front & rear wings (characteristic of Zaoyuan's 2D view)
    arch.add_corridor((1.5, -5.5), (1.5, 13.5), z0=0.42, width=2.3, height=3.15)
    # Rear upper hall: 留清书屋
    arch.add_courtyard_hall(
        -5.5, 13.2, z0=0.42, bays=5, bay_w=2.9, depth=5.6, col_h=3.35,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True,
    )
    # West courtyard side wing: 怀新馆
    arch.add_courtyard_hall(
        -15.2, 8.2, z0=0.42, bays=3, bay_w=2.8, depth=4.8, col_h=3.05,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True, rot_z=math.pi * 0.5,
    )
    # East waterside pavilion halls across the pond
    arch.add_courtyard_hall(
        16.2, 10.6, z0=0.42, bays=3, bay_w=2.9, depth=5.0, col_h=3.05,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True,
    )
    arch.add_courtyard_hall(
        16.2, -10.8, z0=0.42, bays=3, bay_w=2.7, depth=4.6, col_h=2.95,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True,
    )

    # Courtyard viewing square pavilion near south-center terrace
    px, py = -2.2, -9.0
    pz = arch.add_xumizuo_platform(px, py, 0.42, 4.8, 4.8, h=0.48, balustrades=False)
    for sx in (-1.55, 1.55):
        for sy in (-1.55, 1.55):
            arch.add_cylinder((px + sx, py + sy, pz + 1.45), 0.12, 2.9, "timber_red", segments=10)
            arch.add_cylinder((px + sx, py + sy, pz + 0.08), 0.19, 0.16, "marble_white", segments=10)
    arch.add_box((px, py, pz + 2.8), (3.5, 3.5, 0.25), "eave_painted")
    arch.add_pyramid_roof(px, py, pz + 2.92, 3.8, ridge_h=1.95, tile_mk="roof_gray", trim_mk="glaze_green")

    # Small arched stone bridge across the east water court
    arch.add_marble_bridge(15.6, -1.0, z_water=-0.02, span=6.8, width=2.4, arch_rise=0.95, rot_z=0.0)
    # Courtyard low whitewashed screen wall framing the approach without clipping hall stairs
    arch.add_corridor((-17.2, -7.8), (-11.8, -7.8), z0=0.42, width=1.8, height=2.65)
    arch.finalize()

    # 3. Rockery mounds backing the north edge, lotus pads, willows & pines
    nat = MeshGroup("ZY_Landscape", mats)
    rng = random.Random(1752)
    for rx, ry, rs in [
        (-16.5, 16.5, 2.4), (-6.5, 18.8, 2.8), (8.5, 18.2, 2.5),
        (19.5, 17.5, 2.1), (-20.2, -9.8, 1.5), (21.5, -5.5, 1.6),
    ]:
        nat.add_sphere((rx, ry, 0.4 + 0.9 * rs), 1.2 * rs, (1.45, 1.15, 0.92), "rock_taihu", seg=8, ring=6)
        nat.add_sphere((rx + 1.6 * rs * 0.6, ry - 0.8, 0.4 + 0.55 * rs), 0.82 * rs, (1.2, 1.0, 0.82), "rock_taihu", seg=8, ring=6)

    for _ in range(32):
        lx = rng.uniform(-32.0, -25.5) if rng.random() < 0.5 else rng.uniform(25.5, 32.0)
        ly = rng.uniform(-22.0, 22.0)
        nat.add_cylinder((lx, ly, -0.07), rng.uniform(0.35, 0.65), 0.04, "willow_leaf", segments=10)

    for wx, wy, wh in [
        (-20.0, 12.0, 6.4), (-18.5, -1.8, 6.0), (11.2, -12.0, 5.8),
        (21.5, 4.0, 6.2), (11.5, 14.5, 6.2), (-2.0, -19.2, 6.0), (16.5, -19.0, 5.8),
    ]:
        add_soft_willow(nat, wx, wy, 0.34, h=wh, r=1.9)

    nat.add_tree_cluster(
        [(-14.0, 19.5, 0.36), (-1.5, 19.8, 0.36), (11.0, 19.6, 0.36), (20.2, 16.0, 0.36), (-18.2, -17.5, 0.34)],
        style="pine", seed=1752,
    )
    nat.add_tree_cluster([(-17.8, -10.8, 0.36), (6.5, -12.2, 0.36), (20.0, -13.0, 0.36)], style="ginkgo", seed=1860)
    nat.finalize()


def main():
    clear_scene()
    tmp_dir = SCRIPT_DIR / "_tmp_plaques"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    plaque_png = generate_plaque_texture(
        tmp_dir / "plaque_zaoyuan.png",
        ["園", "藻"],
        size=(760, 270),
    )
    mats = build_standard_palette(plaque_path=plaque_png)
    build_scene(mats)
    export_glb(REPO_ROOT / "public" / "models" / "zaoyuan.glb")

    if plaque_png.exists():
        plaque_png.unlink()
    if tmp_dir.exists() and not any(tmp_dir.iterdir()):
        tmp_dir.rmdir()

    hero = add_camera("Cam_Hero", (-34.0, -44.0, 20.0), (0.0, 2.0, 2.8), lens=34.0)
    front = add_camera("Cam_Front", (0.0, -96.0, 8.0), (0.0, 2.0, 3.8), ortho_scale=84.0)
    side = add_camera("Cam_Side", (-96.0, 2.0, 8.0), (0.0, 2.0, 3.8), ortho_scale=84.0)
    oblique = add_camera("Cam_Oblique", (-56.0, -60.0, 46.0), (0.0, 2.0, 2.5), ortho_scale=94.0)
    render_standard_views(REPO_ROOT / "public" / "images" / "3d", "zaoyuan", hero, front, side, oblique)


if __name__ == "__main__":
    main()
