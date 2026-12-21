#!/usr/bin/env python3
"""
绿满轩（lvmanxuan）Blender 5.3.1 参数化建模脚本。

依据 `sceneEvidence.json` / 108 景条目公开说明：
- 位于绮春园含辉楼南侧曲溪南岛，与畅和堂南北相对；
- 方案为环水小岛上的五间卷棚顶主轩（悬繁体右起「軒滿綠」匾），
  配东西配廊、四角攒尖方亭、单孔汉白玉石拱桥及垂柳苍松。

Usage:
  /snap/bin/blender --background --python scripts/3d/lvmanxuan.py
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


def add_soft_willow(grp, x, y, z0, h=6.4, r=1.95):
    grp.add_cylinder((x, y, z0 + h * 0.28), 0.16, h * 0.56, "bark_brown", segments=7)
    grp.add_sphere((x, y, z0 + h * 0.72), r * 0.92, (1.14, 1.06, 0.72), "willow_leaf", seg=10, ring=7)
    for k in range(5):
        ang = k * (math.pi * 2.0 / 5.0) + 0.35
        grp.add_sphere(
            (x + math.cos(ang) * r * 0.56, y + math.sin(ang) * r * 0.56, z0 + h * 0.62),
            r * 0.50, (0.95, 0.95, 0.86), "willow_leaf", seg=8, ring=6,
        )


def build_scene(mats):
    # 1. Winding-stream south islet surrounded by lush water & stone revetments
    env = MeshGroup("LMX_Islet_Stream", mats)
    env.add_box((0.0, 0.0, -0.36), (72.0, 68.0, 0.52), "water_lake")
    env.add_box((0.0, 2.0, 0.06), (42.0, 32.0, 0.72), "grass")
    for cx, cy, sx, sy in [
        (0.0, -14.2, 42.8, 1.0), (0.0, 18.2, 42.8, 1.0),
        (-21.2, 2.0, 1.0, 32.8), (21.2, 2.0, 1.0, 32.8),
    ]:
        env.add_box((cx, cy, 0.10), (sx, sy, 0.76), "stone_bank")
    env.add_box((0.0, 1.0, 0.42), (28.0, 18.0, 0.09), "paving_court")
    # South bank receiving single-arch marble bridge
    env.add_box((0.0, -25.4, 0.04), (24.0, 8.2, 0.66), "grass")
    env.add_box((0.0, -21.1, 0.08), (24.4, 0.8, 0.72), "stone_bank")
    env.finalize()

    # 2. Five-bay rolled-ridge hall (绿满轩), flanking corridors, twin pavilions & marble arch bridge
    arch = MeshGroup("LMX_Architecture", mats)
    zm = arch.add_xumizuo_platform(-1.0, 2.0, 0.42, 18.6, 11.2, h=0.90, balustrades=True)
    arch.add_column_grid(-1.0, 2.0, zm, 15.6, 7.0, bays=5, col_h=3.65, col_r=0.17)
    arch.add_eave_bracket_band(-1.0, 2.0, zm + 3.65, 15.6, 7.0, bays=5)
    arch.add_qing_roof(-1.0, 2.0, zm + 3.65, 16.4, 7.6, ridge_h=2.75, tile_mk="roof_gray", trim_mk="glaze_green", rolled=True)
    add_plaque_board("LMX_Plaque_Main", (-1.0, -1.72, zm + 2.86), 3.0, 0.80, mats, mat_key="plaque_main")

    # Side covered corridors sweeping toward waterfront pavilions
    arch.add_corridor((-12.5, -7.2), (-12.5, 2.0), z0=0.42, width=2.2, height=3.0)
    arch.add_corridor((-12.0, 2.0), (-9.2, 2.0), z0=0.42, width=2.2, height=3.0)
    arch.add_corridor((7.2, 2.0), (11.5, 2.0), z0=0.42, width=2.2, height=3.0)
    arch.add_corridor((11.5, 2.0), (11.5, -7.2), z0=0.42, width=2.2, height=3.0)

    # Southwest square pavilion (四方亭)
    px, py = -12.5, -9.2
    pz = arch.add_xumizuo_platform(px, py, 0.42, 5.4, 5.4, h=0.56, balustrades=False)
    for sx in (-1.75, 1.75):
        for sy in (-1.75, 1.75):
            arch.add_cylinder((px + sx, py + sy, pz + 1.50), 0.13, 3.0, "timber_red", segments=10)
    arch.add_box((px, py, pz + 2.90), (3.9, 3.9, 0.25), "eave_painted")
    arch.add_pyramid_roof(px, py, pz + 3.02, 4.2, ridge_h=1.95, tile_mk="roof_gray", trim_mk="glaze_green")

    # Southeast double-eave lozenge-echo pavilion (方胜亭示意)
    px2, py2 = 11.5, -9.2
    pz2 = arch.add_xumizuo_platform(px2, py2, 0.42, 5.8, 5.8, h=0.60, balustrades=False)
    for sx in (-1.85, 1.85):
        for sy in (-1.85, 1.85):
            arch.add_cylinder((px2 + sx, py2 + sy, pz2 + 1.55), 0.13, 3.1, "timber_red", segments=10)
    arch.add_box((px2, py2, pz2 + 3.00), (4.1, 4.1, 0.26), "eave_painted")
    arch.add_pyramid_roof(px2, py2, pz2 + 3.12, 4.4, ridge_h=1.25, tile_mk="roof_gray", trim_mk="glaze_green")
    arch.add_pyramid_roof(px2, py2, pz2 + 4.25, 2.8, ridge_h=1.75, tile_mk="roof_gray", trim_mk="glaze_green")

    # Rear study hall
    arch.add_courtyard_hall(
        -1.0, 12.8, z0=0.42, bays=3, bay_w=3.0, depth=4.8, col_h=3.05,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True,
    )
    # Marble arch bridge connecting to south bank
    arch.add_marble_bridge(0.0, -17.6, z_water=-0.02, span=7.6, width=2.8, arch_rise=1.12, rot_z=math.pi * 0.5)
    arch.finalize()

    # 3. Lush verdant willows (echoing "绿满"), lotus pads, pines & Taihu rockeries
    nat = MeshGroup("LMX_Landscape", mats)
    rng = random.Random(1810)
    for rx, ry, rs in [(-16.5, 12.2, 2.1), (15.5, 12.8, 2.2), (17.5, -3.5, 1.6)]:
        nat.add_sphere((rx, ry, 0.4 + 0.78 * rs), 1.12 * rs, (1.38, 1.12, 0.86), "rock_taihu", seg=8, ring=6)
    for _ in range(44):
        lx = rng.uniform(-28.0, 28.0)
        ly = rng.uniform(-20.2, -15.5) if rng.random() < 0.72 else rng.uniform(19.5, 26.5)
        if abs(lx) < 2.8 and -21.0 < ly < -14.0:
            continue
        nat.add_cylinder((lx, ly, -0.07), rng.uniform(0.36, 0.66), 0.04, "willow_leaf", segments=10)
    for wx, wy, wh in [
        (-17.8, -5.0, 6.4), (17.8, -10.5, 6.2), (-17.5, 6.5, 6.5),
        (16.5, 7.5, 6.4), (-9.5, -23.5, 5.8), (9.5, -23.5, 5.8),
    ]:
        add_soft_willow(nat, wx, wy, 0.36, h=wh, r=1.95)
    nat.add_tree_cluster([(-12.5, 14.5, 0.36), (9.5, 14.8, 0.36)], style="pine", seed=1810)
    nat.finalize()


def main():
    clear_scene()
    tmp_dir = SCRIPT_DIR / "_tmp_plaques"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    plaque_png = generate_plaque_texture(
        tmp_dir / "plaque_lvmanxuan.png",
        ["軒", "滿", "綠"],
        size=(840, 270),
    )
    mats = build_standard_palette(plaque_path=plaque_png)
    build_scene(mats)
    export_glb(REPO_ROOT / "public" / "models" / "lvmanxuan.glb")

    if plaque_png.exists():
        plaque_png.unlink()
    if tmp_dir.exists() and not any(tmp_dir.iterdir()):
        tmp_dir.rmdir()

    hero = add_camera("Cam_Hero", (-30.0, -44.0, 19.5), (0.0, 1.0, 2.8), lens=32.0)
    front = add_camera("Cam_Front", (0.0, -96.0, 9.0), (0.0, 1.0, 3.8), ortho_scale=84.0)
    side = add_camera("Cam_Side", (-96.0, 1.0, 9.0), (0.0, 1.0, 3.8), ortho_scale=84.0)
    oblique = add_camera("Cam_Oblique", (-52.0, -58.0, 44.0), (0.0, 1.0, 2.6), ortho_scale=92.0)
    render_standard_views(REPO_ROOT / "public" / "images" / "3d", "lvmanxuan", hero, front, side, oblique)


if __name__ == "__main__":
    main()
