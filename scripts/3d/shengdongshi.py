#!/usr/bin/env python3
"""
生冬室（shengdongshi）Blender 5.3.1 参数化精修重建脚本（替换 Auto-15 低模）。

依据《圆明园百景图志》与仓库 `sceneEvidence.json`：
- 位居春泽斋池南，连同南边卧云轩小岛，为绮春园四序景观之一；
- 景内含生冬室、明善堂、菡萏榭及重重院落游廊（悬繁体右起「室冬生」匾）；
- 北接冬景庭院，南临荷池与石拱桥通向南岸小岛。

Usage:
  /snap/bin/blender --background --python scripts/3d/shengdongshi.py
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
    # 1. Courtyard complex ground + south lotus pond + small islet
    env = MeshGroup("SDS_Terrain_Water", mats)
    env.add_box((0.0, 0.0, -0.36), (92.0, 82.0, 0.52), "water_lake")
    # Main northern multi-courtyard land (z_top = 0.44)
    env.add_box((0.0, 6.5, 0.06), (54.0, 34.0, 0.76), "grass")
    env.add_box((0.0, -10.7, 0.09), (54.8, 0.9, 0.80), "stone_bank")
    env.add_box((0.0, 23.7, 0.09), (54.8, 0.9, 0.80), "stone_bank")
    env.add_box((-27.2, 6.5, 0.09), (0.9, 34.8, 0.80), "stone_bank")
    env.add_box((27.2, 6.5, 0.09), (0.9, 34.8, 0.80), "stone_bank")
    # Paved interior courtyard
    env.add_box((0.0, 5.5, 0.46), (34.0, 24.0, 0.08), "paving_court")
    # South islet facing lotus pond
    env.add_box((0.0, -25.0, 0.06), (22.0, 11.0, 0.76), "grass")
    env.add_box((0.0, -19.3, 0.09), (22.8, 0.85, 0.80), "stone_bank")
    env.add_box((0.0, -30.7, 0.09), (22.8, 0.85, 0.80), "stone_bank")
    env.add_box((-11.2, -25.0, 0.09), (0.85, 11.8, 0.80), "stone_bank")
    env.add_box((11.2, -25.0, 0.09), (0.85, 11.8, 0.80), "stone_bank")
    # Enclosing courtyard walls on east, west, and north
    for cx, cy, sx, sy in [
        (-19.8, 7.2, 0.62, 26.0), (19.8, 7.2, 0.62, 26.0),
        (0.0, 20.2, 40.2, 0.62),
    ]:
        env.add_box((cx, cy, 1.85), (sx, sy, 2.8), "wall_white")
        env.add_box((cx, cy, 3.32), (sx + 0.36, sy + 0.36, 0.24), "roof_gray")
    env.finalize()

    # 2. Multi-courtyard winter palace: Shengdong Shi main hall, rear Mingshan Tang, side wings, waterside Handan Xie & marble bridge
    arch = MeshGroup("SDS_Architecture", mats)
    z0 = 0.46
    # Front main hall: 生冬室 (5 bays)
    zm = arch.add_xumizuo_platform(0.0, 0.8, z0, 19.6, 11.8, h=0.92, balustrades=True)
    arch.add_column_grid(0.0, 0.8, zm, 16.4, 7.4, bays=5, col_h=3.80, col_r=0.17)
    arch.add_eave_bracket_band(0.0, 0.8, zm + 3.80, 16.4, 7.4, bays=5)
    arch.add_qing_roof(0.0, 0.8, zm + 3.80, 17.2, 8.0, ridge_h=2.95, tile_mk="roof_gray", trim_mk="glaze_green")
    add_plaque_board("SDS_Plaque_Main", (0.0, -3.12, zm + 2.95), 3.1, 0.80, mats, mat_key="plaque_main")

    # Rear hall: 明善堂 (5 bays)
    arch.add_courtyard_hall(
        0.0, 13.8, z0=z0, bays=5, bay_w=3.2, depth=6.6, col_h=3.65,
        tile_mk="roof_gray", trim_mk="glaze_green",
    )
    # East & west side wing halls
    for sx in (-13.6, 13.6):
        arch.add_courtyard_hall(
            sx, 6.8, z0=z0, bays=3, bay_w=3.0, depth=5.0, col_h=3.15,
            tile_mk="roof_gray", trim_mk="glaze_green", rolled=True, rot_z=math.pi * 0.5,
        )
    # Perimeter corridors connecting main hall, wings & rear hall
    arch.add_corridor((-13.6, 0.8), (-9.8, 0.8), z0=z0, width=2.1, height=3.0)
    arch.add_corridor((9.8, 0.8), (13.6, 0.8), z0=z0, width=2.1, height=3.0)
    arch.add_corridor((-13.6, 12.0), (-13.6, 13.8), z0=z0, width=2.1, height=3.0)
    arch.add_corridor((-13.6, 13.8), (-8.2, 13.8), z0=z0, width=2.1, height=3.0)
    arch.add_corridor((13.6, 12.0), (13.6, 13.8), z0=z0, width=2.1, height=3.0)
    arch.add_corridor((8.2, 13.8), (13.6, 13.8), z0=z0, width=2.1, height=3.0)

    # Waterside viewing hall on west bank (菡萏榭)
    arch.add_courtyard_hall(
        -16.2, -7.2, z0=z0, bays=3, bay_w=2.8, depth=4.6, col_h=3.05,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True,
    )
    # East corner square viewing pavilion
    px, py = 16.5, -7.5
    pz = arch.add_xumizuo_platform(px, py, z0, 5.4, 5.4, h=0.56, balustrades=False)
    for sx in (-1.75, 1.75):
        for sy in (-1.75, 1.75):
            arch.add_cylinder((px + sx, py + sy, pz + 1.50), 0.13, 3.0, "timber_red", segments=10)
    arch.add_box((px, py, pz + 2.95), (3.9, 3.9, 0.25), "eave_painted")
    arch.add_pyramid_roof(px, py, pz + 3.07, 4.2, ridge_h=2.0, tile_mk="roof_gray", trim_mk="glaze_green")

    # Small south-islet viewing hall + single-arch marble bridge spanning lotus pond
    arch.add_courtyard_hall(
        0.0, -25.2, z0=z0, bays=3, bay_w=2.9, depth=4.8, col_h=3.05,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True,
    )
    arch.add_marble_bridge(0.0, -15.0, z_water=-0.02, span=8.4, width=3.0, arch_rise=1.25, rot_z=math.pi * 0.5)
    arch.finalize()

    # 3. Rockeries, lotus pads, weeping willows, pines & autumn ginkgos (strictly on solid land)
    nat = MeshGroup("SDS_Landscape", mats)
    rng = random.Random(1807)
    for rx, ry, rs in [(-23.5, 16.5, 2.2), (23.5, 16.5, 2.2), (-23.0, -6.5, 1.9), (23.0, -6.5, 1.8)]:
        nat.add_sphere((rx, ry, z0 + 0.65 * rs), 1.08 * rs, (1.38, 1.12, 0.86), "rock_taihu", seg=8, ring=6)
    for _ in range(54):
        lx = rng.uniform(-34.0, 34.0)
        ly = rng.uniform(-18.5, -11.8)
        if abs(lx) < 3.0:
            continue
        nat.add_cylinder((lx, ly, -0.07), rng.uniform(0.38, 0.72), 0.04, "willow_leaf", segments=10)
    for wx, wy, wh in [
        (-24.0, -8.5, 6.2), (24.0, -8.5, 6.2), (-8.5, -27.2, 5.8), (8.5, -27.2, 5.8),
    ]:
        add_soft_willow(nat, wx, wy, 0.42, h=wh, r=1.9)
    nat.add_tree_cluster(
        [(-23.5, 4.0, 0.42), (23.5, 4.0, 0.42), (-15.5, 21.8, 0.42), (15.5, 21.8, 0.42), (0.0, 22.0, 0.42)],
        style="pine", seed=1807,
    )
    nat.add_tree_cluster([(-7.2, 7.2, 0.42), (7.2, 7.2, 0.42)], style="ginkgo", seed=1860)
    nat.finalize()


def main():
    clear_scene()
    tmp_dir = SCRIPT_DIR / "_tmp_plaques"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    plaque_png = generate_plaque_texture(
        tmp_dir / "plaque_shengdongshi.png",
        ["室", "冬", "生"],
        size=(960, 270),
    )
    mats = build_standard_palette(plaque_path=plaque_png)
    build_scene(mats)
    export_glb(REPO_ROOT / "public" / "models" / "shengdongshi.glb")

    if plaque_png.exists():
        plaque_png.unlink()
    if tmp_dir.exists() and not any(tmp_dir.iterdir()):
        tmp_dir.rmdir()

    hero = add_camera("Cam_Hero", (-40.0, -54.0, 23.0), (0.0, 2.0, 3.4), lens=30.0)
    front = add_camera("Cam_Front", (0.0, -110.0, 10.0), (0.0, 2.0, 4.2), ortho_scale=96.0)
    side = add_camera("Cam_Side", (-110.0, 2.0, 10.0), (0.0, 2.0, 4.2), ortho_scale=96.0)
    oblique = add_camera("Cam_Oblique", (-62.0, -68.0, 52.0), (0.0, 2.0, 3.0), ortho_scale=106.0)
    render_standard_views(REPO_ROOT / "public" / "images" / "3d", "shengdongshi", hero, front, side, oblique)


if __name__ == "__main__":
    main()
