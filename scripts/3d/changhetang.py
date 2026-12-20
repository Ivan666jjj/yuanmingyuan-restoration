#!/usr/bin/env python3
"""
畅和堂（changhetang）Blender 5.3.1 参数化建模脚本。

考据依据（公开史料与仓库条目摘要，不上传版权图版）：
- 位于绮春园绿满轩之南岛，嘉庆十九年（1814）前后修葺改建；
- 南向正殿面阔五间、两卷悬山/卷棚式大殿（前后有廊），外檐悬“畅和堂”匾（繁体右起「堂和暢」）；
- 左右配东西厢房与游廊，南临清溪设单孔汉白玉石拱桥与临水方亭，点缀太湖石、垂柳与古松。

Usage:
  /snap/bin/blender --background --python scripts/3d/changhetang.py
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
    # 1. Bounded winding stream & southern garden islet
    env = MeshGroup("CHT_Island_Stream", mats)
    env.add_box((0.0, 0.0, -0.36), (68.0, 62.0, 0.52), "water_lake")
    # Main southern islet dressed with stone embankments
    env.add_box((0.0, 5.0, 0.02), (42.0, 30.0, 0.62), "grass")
    for cx, cy, sx, sy in [
        (0.0, -10.2, 42.8, 0.9), (0.0, 20.2, 42.8, 0.9),
        (-21.2, 5.0, 0.9, 30.8), (21.2, 5.0, 0.9, 30.8),
    ]:
        env.add_box((cx, cy, 0.05), (sx, sy, 0.68), "stone_bank")
    env.add_box((0.0, 3.0, 0.35), (26.0, 18.0, 0.07), "paving_court")
    # Opposite southern bank landing
    env.add_box((0.0, -19.5, 0.00), (42.0, 10.0, 0.58), "grass")
    env.add_box((0.0, -14.3, 0.04), (42.4, 0.9, 0.64), "stone_bank")
    env.add_box((0.0, -16.8, 0.30), (6.0, 5.4, 0.07), "paving_path")
    env.finalize()

    # 2. 5-bay double-rolled main hall (畅和堂), side wings, corridors, square pavilion & marble bridge
    arch = MeshGroup("CHT_Architecture", mats)
    z1 = arch.add_xumizuo_platform(0.0, 6.2, 0.35, 22.0, 12.6, h=0.92, balustrades=True)
    # Front roll (前卷 5 bays)
    arch.add_column_grid(0.0, 3.8, z1, 18.0, 5.6, bays=5, col_h=3.65, col_r=0.17)
    arch.add_eave_bracket_band(0.0, 3.8, z1 + 3.65, 18.0, 5.6, bays=5)
    arch.add_qing_roof(0.0, 3.8, z1 + 3.65, 18.6, 6.0, ridge_h=2.55, tile_mk="roof_gray", trim_mk="glaze_green", rolled=True)
    # Rear roll (后卷 5 bays forming iconic 两卷殿)
    arch.add_column_grid(0.0, 9.2, z1, 18.0, 5.2, bays=5, col_h=3.65, col_r=0.17)
    arch.add_eave_bracket_band(0.0, 9.2, z1 + 3.65, 18.0, 5.2, bays=5)
    arch.add_qing_roof(0.0, 9.2, z1 + 3.65, 18.6, 5.6, ridge_h=2.55, tile_mk="roof_gray", trim_mk="glaze_green", rolled=True)

    # Prominent plaque "堂和暢" (畅和堂) under south eave
    add_plaque_board("CHT_Plaque_Main", (0.0, 0.65, z1 + 3.12), 2.8, 0.72, mats, mat_key="plaque_main")

    # East & west side wings (澄霞宇 / 开襟馆意象, 3 bays each)
    arch.add_courtyard_hall(
        -12.5, -0.5, z0=0.35, bays=3, bay_w=2.8, depth=4.8, col_h=3.0,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True, rot_z=math.pi * 0.5,
    )
    arch.add_courtyard_hall(
        12.5, -0.5, z0=0.35, bays=3, bay_w=2.8, depth=4.8, col_h=3.0,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True, rot_z=-math.pi * 0.5,
    )
    arch.add_corridor((-8.5, 4.2), (-12.5, 3.8), z0=0.35, width=2.0, height=2.75)
    arch.add_corridor((8.5, 4.2), (12.5, 3.8), z0=0.35, width=2.0, height=2.75)

    # Small lakeside square pavilion on southwest promontory
    px, py = -16.8, -6.2
    pz = arch.add_xumizuo_platform(px, py, 0.35, 5.4, 5.4, h=0.55, balustrades=False)
    for sx in (-1.75, 1.75):
        for sy in (-1.75, 1.75):
            arch.add_cylinder((px + sx, py + sy, pz + 1.5), 0.13, 3.0, "timber_red", segments=10)
            arch.add_cylinder((px + sx, py + sy, pz + 0.08), 0.20, 0.16, "marble_white", segments=10)
    arch.add_box((px, py, pz + 2.86), (3.9, 3.9, 0.28), "eave_painted")
    arch.add_pyramid_roof(px, py, pz + 3.0, 4.1, ridge_h=2.05, tile_mk="roof_gray", trim_mk="glaze_green")

    # Single-arch white-marble entrance bridge spanning south creek
    arch.add_marble_bridge(0.0, -12.2, z_water=-0.05, span=6.8, width=3.4, arch_rise=1.20, rot_z=math.pi * 0.5)
    arch.finalize()

    # 3. Taihu rockeries, lotus pads, willows & pines
    nat = MeshGroup("CHT_Landscape", mats)
    rng = random.Random(1814)
    for _ in range(36):
        lx = rng.uniform(-22.0, 22.0)
        ly = rng.uniform(-13.8, -10.8)
        if abs(lx) < 3.2:
            continue
        nat.add_cylinder((lx, ly, -0.07), rng.uniform(0.32, 0.60), 0.04, "willow_leaf", segments=10)

    for rx, ry, rs in [(-16.5, 4.2, 1.3), (17.2, -5.2, 1.25), (17.5, 12.2, 1.35)]:
        nat.add_sphere((rx, ry, 1.00), 1.05 * rs, (1.35, 1.1, 0.85), "rock_taihu", seg=8, ring=6)
        nat.add_sphere((rx + 1.0, ry - 0.4, 0.78), 0.80 * rs, (1.1, 0.9, 0.76), "rock_taihu", seg=8, ring=6)

    for wx, wy, wh in [
        (-9.8, -8.5, 5.8), (10.2, -8.5, 6.0), (-13.5, -17.0, 6.2),
        (13.2, -16.8, 6.0), (-18.5, 10.2, 6.4), (18.8, 7.5, 6.2),
    ]:
        add_soft_willow(nat, wx, wy, 0.28, h=wh, r=1.9)

    nat.add_tree_cluster(
        [(-14.5, 16.5, 0.30), (-5.5, 17.2, 0.30), (6.5, 17.0, 0.30), (15.0, 16.2, 0.30)],
        style="pine", seed=1814,
    )
    nat.add_tree_cluster([(19.0, 1.2, 0.30), (-19.2, 1.5, 0.30)], style="ginkgo", seed=1860)
    nat.finalize()


def main():
    clear_scene()
    tmp_dir = SCRIPT_DIR / "_tmp_plaques"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    plaque_png = generate_plaque_texture(
        tmp_dir / "plaque_changhetang.png",
        ["堂", "和", "暢"],
        size=(960, 270),
    )
    mats = build_standard_palette(plaque_path=plaque_png)
    build_scene(mats)
    export_glb(REPO_ROOT / "public" / "models" / "changhetang.glb")

    if plaque_png.exists():
        plaque_png.unlink()
    if tmp_dir.exists() and not any(tmp_dir.iterdir()):
        tmp_dir.rmdir()

    hero = add_camera("Cam_Hero", (-26.0, -37.0, 17.0), (0.0, 2.0, 2.6), lens=34.0)
    front = add_camera("Cam_Front", (0.0, -86.0, 6.0), (0.0, 2.5, 3.6), ortho_scale=72.0)
    side = add_camera("Cam_Side", (-86.0, 2.5, 6.0), (0.0, 2.5, 3.6), ortho_scale=72.0)
    oblique = add_camera("Cam_Oblique", (-48.0, -54.0, 40.0), (0.0, 2.0, 2.4), ortho_scale=82.0)
    render_standard_views(REPO_ROOT / "public" / "images" / "3d", "changhetang", hero, front, side, oblique)


if __name__ == "__main__":
    main()
