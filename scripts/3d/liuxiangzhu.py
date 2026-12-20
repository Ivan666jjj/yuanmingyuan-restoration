#!/usr/bin/env python3
"""
榴香渚（liuxiangzhu）Blender 5.3.1 参数化建模脚本。

考据依据（公开史料与仓库条目摘要，不上传版权图版）：
- 长春园早期临水景点之一，亦作「流香渚」，与思永斋一带水景相望；
- 道光帝《泠然阁》诗有「解缆流香渚，青岚林在望」句；
- 方案为块石驳岸半岛/水渚：三间临水泊岸轩榭（外悬繁体右起「渚香榴」匾）、阶梯木船码头、单孔汉白玉石拱桥及太湖石松柳。

Usage:
  /snap/bin/blender --background --python scripts/3d/liuxiangzhu.py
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


def add_timber_dock(grp, cx, cy, z_water=-0.05, width=4.8, depth=3.6):
    for i in range(4):
        t = i / 3.0
        sy = cy - depth * 0.5 * t
        sz = z_water + 0.42 - t * 0.36
        grp.add_box((cx, sy, sz), (width, depth * 0.32, 0.14), "bark_brown")
    for sx in (-width * 0.44, width * 0.44):
        grp.add_cylinder((cx + sx, cy - depth * 0.46, z_water + 0.24), 0.12, 0.85, "bark_brown", segments=8)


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
    # 1. Open Changchun Yuan lake & stone-revetted islet + east shore receiving marble bridge
    env = MeshGroup("LXZ_Islet_Lake", mats)
    env.add_box((0.0, 0.0, -0.36), (68.0, 62.0, 0.52), "water_lake")
    # Main waterside islet (渚)
    env.add_box((-3.0, 2.5, 0.04), (30.0, 22.0, 0.68), "grass")
    for cx, cy, sx, sy in [
        (-3.0, -8.7, 30.8, 0.95), (-3.0, 13.7, 30.8, 0.95),
        (-18.2, 2.5, 0.95, 22.8), (12.2, 2.5, 0.95, 22.8),
    ]:
        env.add_box((cx, cy, 0.08), (sx, sy, 0.74), "stone_bank")
    env.add_box((-3.0, 0.5, 0.40), (20.0, 13.5, 0.08), "paving_court")
    # Stepped timber boat landing dock ("解缆流香渚")
    add_timber_dock(env, -4.5, -9.2, z_water=-0.04, width=5.2, depth=3.8)
    # East shore bank separated by clear water channel
    env.add_box((24.5, 5.5, 0.02), (12.0, 28.0, 0.62), "grass")
    env.add_box((18.3, 5.5, 0.05), (0.9, 28.4, 0.68), "stone_bank")
    env.add_box((20.8, 2.0, 0.34), (4.6, 5.0, 0.07), "paving_path")
    # Gentle backing hill behind the islet
    env.add_sphere((-4.5, 11.2, 1.8), 6.2, (1.7, 0.9, 0.62), "rock_taihu", seg=9, ring=7)
    env.finalize()

    # 2. Waterside 3-bay landing hall, flanking veranda wing, square pier pavilion & marble bridge
    arch = MeshGroup("LXZ_Architecture", mats)
    z1 = arch.add_xumizuo_platform(-3.5, 1.8, 0.42, 14.8, 9.6, h=0.82, balustrades=True)
    arch.add_column_grid(-3.5, 1.8, z1, 11.8, 6.2, bays=3, col_h=3.65, col_r=0.17)
    arch.add_eave_bracket_band(-3.5, 1.8, z1 + 3.65, 11.8, 6.2, bays=3)
    arch.add_qing_roof(-3.5, 1.8, z1 + 3.65, 12.6, 6.8, ridge_h=2.55, tile_mk="roof_gray", trim_mk="glaze_green", rolled=True)
    add_plaque_board("LXZ_Plaque_Main", (-3.5, -1.62, z1 + 2.95), 2.5, 0.68, mats, mat_key="plaque_main")

    # West side study wing
    arch.add_courtyard_hall(
        -12.8, 3.8, z0=0.42, bays=3, bay_w=2.6, depth=4.6, col_h=2.95,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True, rot_z=math.radians(78.0),
    )
    arch.add_corridor((-9.8, 2.2), (-11.6, 2.8), z0=0.42, width=1.9, height=2.65)

    # Small square lakeside viewing pavilion on southeast promontory
    px, py = 7.2, -3.6
    pz = arch.add_xumizuo_platform(px, py, 0.42, 5.2, 5.2, h=0.52, balustrades=False)
    for sx in (-1.68, 1.68):
        for sy in (-1.68, 1.68):
            arch.add_cylinder((px + sx, py + sy, pz + 1.48), 0.13, 2.95, "timber_red", segments=10)
            arch.add_cylinder((px + sx, py + sy, pz + 0.08), 0.20, 0.16, "marble_white", segments=10)
    arch.add_box((px, py, pz + 2.82), (3.8, 3.8, 0.26), "eave_painted")
    arch.add_pyramid_roof(px, py, pz + 2.95, 4.1, ridge_h=2.05, tile_mk="roof_gray", trim_mk="glaze_green")

    # Curved single-arch white-marble bridge spanning the east channel cleanly
    arch.add_marble_bridge(15.2, 2.0, z_water=-0.04, span=6.8, width=2.8, arch_rise=1.22, rot_z=0.0)
    arch.finalize()

    # 3. Rockery accents, lotus pads, willows, pines & autumn pomegranate canopy accents
    nat = MeshGroup("LXZ_Landscape", mats)
    rng = random.Random(1750)
    for rx, ry, rs in [(4.2, 6.2, 1.35), (-14.5, -5.2, 1.3), (8.8, 7.2, 1.25), (22.0, -3.5, 1.35)]:
        nat.add_sphere((rx, ry, 1.05), 1.05 * rs, (1.35, 1.15, 0.85), "rock_taihu", seg=8, ring=6)
        nat.add_sphere((rx + 0.9, ry - 0.5, 0.82), 0.78 * rs, (1.1, 0.92, 0.78), "rock_taihu", seg=8, ring=6)

    for _ in range(42):
        lx = rng.uniform(-22.0, 17.0)
        ly = rng.uniform(-22.0, -10.5)
        if abs(lx + 4.5) < 3.6 and ly > -13.5:
            continue
        nat.add_cylinder((lx, ly, -0.07), rng.uniform(0.35, 0.68), 0.04, "willow_leaf", segments=10)

    for wx, wy, wh in [
        (-13.2, -7.2, 6.0), (2.2, -7.0, 5.8), (20.8, 8.8, 6.2),
        (21.5, -7.0, 5.8), (-16.2, 9.8, 6.2),
    ]:
        add_soft_willow(nat, wx, wy, 0.34, h=wh, r=1.9)

    nat.add_tree_cluster([(-8.8, 11.2, 2.2), (1.8, 11.0, 1.8), (23.8, 12.8, 0.34)], style="pine", seed=1750)
    # Warm ginkgo/autumn trees echoing pomegranate foliage beside the islet shore
    nat.add_tree_cluster([(6.0, 3.8, 0.36), (-10.2, -3.2, 0.36)], style="ginkgo", seed=1860)
    nat.finalize()


def main():
    clear_scene()
    tmp_dir = SCRIPT_DIR / "_tmp_plaques"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    plaque_png = generate_plaque_texture(
        tmp_dir / "plaque_liuxiangzhu.png",
        ["渚", "香", "榴"],
        size=(960, 270),
    )
    mats = build_standard_palette(plaque_path=plaque_png)
    build_scene(mats)
    export_glb(REPO_ROOT / "public" / "models" / "liuxiangzhu.glb")

    if plaque_png.exists():
        plaque_png.unlink()
    if tmp_dir.exists() and not any(tmp_dir.iterdir()):
        tmp_dir.rmdir()

    hero = add_camera("Cam_Hero", (-22.0, -35.0, 16.0), (1.0, 1.5, 2.6), lens=34.0)
    front = add_camera("Cam_Front", (1.0, -84.0, 6.0), (1.0, 1.5, 3.6), ortho_scale=72.0)
    side = add_camera("Cam_Side", (-84.0, 1.5, 6.0), (1.0, 1.5, 3.6), ortho_scale=72.0)
    oblique = add_camera("Cam_Oblique", (-46.0, -50.0, 38.0), (1.0, 1.5, 2.5), ortho_scale=84.0)
    render_standard_views(REPO_ROOT / "public" / "images" / "3d", "liuxiangzhu", hero, front, side, oblique)


if __name__ == "__main__":
    main()
