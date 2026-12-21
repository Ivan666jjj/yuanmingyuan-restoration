#!/usr/bin/env python3
"""
中和堂（zhonghetang）Blender 5.3.1 参数化建模脚本。

依据 `sceneEvidence.json` / 108 景条目公开说明：
- 位于绮春园宫门区迎晖殿之北、寿山之前，为绮春园中轴核心厅堂；
- 方案为面阔五间灰瓦绿剪边主殿（悬繁体右起「堂和中」匾），后倚叠石土山寿山，
  配东西配殿、抄手连廊、南侧宫门庭院与苍松银杏。

Usage:
  /snap/bin/blender --background --python scripts/3d/zhonghetang.py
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


def build_scene(mats):
    # 1. Ceremonial courtyard backed by Shoushan hill (寿山) to the north
    env = MeshGroup("ZHT_Site_Shoushan", mats)
    env.add_box((0.0, 0.0, -0.36), (72.0, 68.0, 0.52), "stone_bank")
    env.add_box((0.0, 0.0, 0.04), (68.0, 64.0, 0.72), "grass")
    env.add_box((0.0, -3.5, 0.42), (38.0, 32.0, 0.09), "paving_court")
    env.add_box((0.0, -14.5, 0.44), (6.0, 18.0, 0.08), "paving_path")

    # Perimeter red palace walls framing the courtyard
    for sx in (-20.5, 20.5):
        env.add_box((sx, -2.5, 2.05), (0.72, 34.0, 3.25), "wall_palace_red")
        env.add_box((sx, -2.5, 3.74), (1.12, 34.4, 0.28), "roof_gray")
    for sx in (-12.5, 12.5):
        env.add_box((sx, -18.8, 2.05), (16.6, 0.72, 3.25), "wall_palace_red")
        env.add_box((sx, -18.8, 3.74), (17.0, 1.12, 0.28), "roof_gray")

    # Layered Shoushan earthen-rockery hill rising north behind Zhonghe Tang
    for hx, hy, hz, hr, sx, sy, sz in [
        (0.0, 18.2, 3.8, 8.2, 1.85, 1.05, 0.86),
        (-13.5, 16.5, 2.8, 6.4, 1.45, 1.05, 0.78),
        (13.5, 16.5, 2.9, 6.6, 1.45, 1.05, 0.80),
        (0.0, 23.0, 5.2, 7.2, 1.65, 1.0, 0.90),
    ]:
        env.add_sphere((hx, hy, hz), hr, (sx, sy, sz), "rock_taihu", seg=9, ring=7)
    env.finalize()

    # 2. Five-bay Zhonghe Tang Main Hall, side halls, corridors & hilltop pavilion
    arch = MeshGroup("ZHT_Architecture", mats)
    zm = arch.add_xumizuo_platform(0.0, 1.5, 0.42, 21.8, 13.0, h=1.08, balustrades=True)
    arch.add_column_grid(0.0, 1.5, zm, 18.2, 8.4, bays=5, col_h=4.15, col_r=0.19)
    arch.add_eave_bracket_band(0.0, 1.5, zm + 4.15, 18.2, 8.4, bays=5)
    arch.add_qing_roof(0.0, 1.5, zm + 4.15, 19.0, 9.0, ridge_h=3.25, tile_mk="roof_gray", trim_mk="glaze_green")
    add_plaque_board("ZHT_Plaque_Main", (0.0, -2.92, zm + 3.22), 3.2, 0.88, mats, mat_key="plaque_main")

    # East & west side halls
    for sx in (-13.6, 13.6):
        arch.add_courtyard_hall(
            sx, -4.5, z0=0.42, bays=3, bay_w=3.1, depth=5.2, col_h=3.20,
            tile_mk="roof_gray", trim_mk="glaze_green", rolled=True, rot_z=math.pi * 0.5,
        )
    # South gatehouse (垂花门/二门)
    arch.add_courtyard_hall(
        0.0, -18.8, z0=0.42, bays=3, bay_w=2.8, depth=4.6, col_h=3.15,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True,
    )
    # Connecting covered corridors
    arch.add_corridor((-12.2, 1.5), (-9.8, 1.5), z0=0.42, width=2.2, height=3.1)
    arch.add_corridor((9.8, 1.5), (12.2, 1.5), z0=0.42, width=2.2, height=3.1)
    arch.add_corridor((-12.2, -10.0), (-12.2, -16.5), z0=0.42, width=2.1, height=3.0)
    arch.add_corridor((12.2, -10.0), (12.2, -16.5), z0=0.42, width=2.1, height=3.0)

    # Small square viewing pavilion perched solidly atop Shoushan summit
    pz = arch.add_xumizuo_platform(0.0, 21.5, 8.6, 5.6, 5.6, h=1.65, balustrades=False)
    for sx in (-1.8, 1.8):
        for sy in (-1.8, 1.8):
            arch.add_cylinder((sx, 21.5 + sy, pz + 1.55), 0.13, 3.1, "timber_red", segments=10)
    arch.add_box((0.0, 21.5, pz + 3.0), (4.0, 4.0, 0.26), "eave_painted")
    arch.add_pyramid_roof(0.0, 21.5, pz + 3.12, 4.4, ridge_h=2.15, tile_mk="roof_gray", trim_mk="glaze_green")
    arch.finalize()

    # 3. Courtyard pines & autumn ginkgos (keeping front axial view wide open)
    nat = MeshGroup("ZHT_Landscape", mats)
    nat.add_tree_cluster(
        [
            (-16.5, 13.5, 0.36), (16.5, 13.5, 0.36),
            (-24.0, 8.0, 0.36), (24.0, 8.0, 0.36),
            (-24.0, -10.0, 0.36), (24.0, -10.0, 0.36),
            (-17.8, 12.2, 0.36), (17.8, 12.2, 0.36),
        ],
        style="pine", seed=1805,
    )
    nat.add_tree_cluster([(-14.5, -22.5, 0.36), (14.5, -22.5, 0.36), (-8.8, -14.2, 0.36), (8.8, -14.2, 0.36)], style="ginkgo", seed=1860)
    nat.finalize()


def main():
    clear_scene()
    tmp_dir = SCRIPT_DIR / "_tmp_plaques"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    plaque_png = generate_plaque_texture(
        tmp_dir / "plaque_zhonghetang.png",
        ["堂", "和", "中"],
        size=(840, 270),
    )
    mats = build_standard_palette(plaque_path=plaque_png)
    build_scene(mats)
    export_glb(REPO_ROOT / "public" / "models" / "zhonghetang.glb")

    if plaque_png.exists():
        plaque_png.unlink()
    if tmp_dir.exists() and not any(tmp_dir.iterdir()):
        tmp_dir.rmdir()

    hero = add_camera("Cam_Hero", (-32.0, -48.0, 20.0), (0.0, 2.0, 3.6), lens=32.0)
    front = add_camera("Cam_Front", (0.0, -98.0, 9.0), (0.0, 2.0, 4.4), ortho_scale=88.0)
    side = add_camera("Cam_Side", (-98.0, 2.0, 9.0), (0.0, 2.0, 4.4), ortho_scale=88.0)
    oblique = add_camera("Cam_Oblique", (-56.0, -64.0, 48.0), (0.0, 2.0, 3.6), ortho_scale=96.0)
    render_standard_views(REPO_ROOT / "public" / "images" / "3d", "zhonghetang", hero, front, side, oblique)


if __name__ == "__main__":
    main()
