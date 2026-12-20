#!/usr/bin/env python3
"""
丛芳榭（congfangxie）Blender 5.3.1 参数化建模脚本。

考据依据（公开史料与仓库条目摘要，不上传版权图版）：
- 长春园早期景群之一，约建于乾隆十年前后；列入 108 景名录；
- 方案为临水赏花水榭群：探入湖中的块石水台、五间开敞临水花榭（悬繁体右起「榭芳叢」匾）、
  东西曲廊翼屋、汉白玉望柱栏板、单孔石桥与牡丹花台、太湖石松柳。

Usage:
  /snap/bin/blender --background --python scripts/3d/congfangxie.py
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
    # 1. Broad eastern Changchun lake + projecting stone terrace + flanking banks
    env = MeshGroup("CFX_Terrace_Lake", mats)
    env.add_box((0.0, 0.0, -0.36), (68.0, 62.0, 0.52), "water_lake")
    # Main lakeside garden land behind the water pavilion
    env.add_box((0.0, 10.5, 0.04), (48.0, 22.0, 0.68), "grass")
    env.add_box((0.0, -0.7, 0.08), (48.8, 0.95, 0.74), "stone_bank")
    env.add_box((-24.2, 10.5, 0.08), (0.95, 22.8, 0.74), "stone_bank")
    env.add_box((24.2, 10.5, 0.08), (0.95, 22.8, 0.74), "stone_bank")
    # Projecting dressed-stone platform terrace stepping over the lake
    env.add_box((0.0, -4.5, 0.16), (22.0, 9.5, 0.82), "stone_bank")
    env.add_box((0.0, -4.5, 0.58), (20.8, 8.6, 0.09), "paving_court")
    # Small foreground western flower islet linked by marble bridge
    env.add_box((-18.5, -13.5, 0.02), (12.0, 9.5, 0.62), "grass")
    env.add_box((-18.5, -8.6, 0.06), (12.4, 0.85, 0.68), "stone_bank")
    env.add_box((-12.3, -13.5, 0.06), (0.85, 9.9, 0.68), "stone_bank")
    # Raised rear floral beds / gentle garden mounds
    for bx in (-13.5, 13.5):
        env.add_box((bx, 4.5, 0.56), (8.2, 4.2, 0.42), "stone_bank")
        env.add_box((bx, 4.5, 0.80), (7.6, 3.6, 0.14), "grass")
    env.finalize()

    # 2. 5-bay open water pavilion (水榭), flanking covered wings, rear flower hall & bridge
    arch = MeshGroup("CFX_Architecture", mats)
    z1 = arch.add_xumizuo_platform(0.0, -2.5, 0.62, 18.8, 8.8, h=0.72, balustrades=True)
    # 5-bay open-sided lakeside pavilion
    arch.add_column_grid(0.0, -2.5, z1, 15.8, 5.6, bays=5, col_h=3.65, col_r=0.17)
    arch.add_eave_bracket_band(0.0, -2.5, z1 + 3.65, 15.8, 5.6, bays=5)
    arch.add_qing_roof(0.0, -2.5, z1 + 3.65, 16.6, 6.2, ridge_h=2.45, tile_mk="roof_gray", trim_mk="glaze_green", rolled=True)
    add_plaque_board("CFX_Plaque_Main", (0.0, -5.62, z1 + 2.95), 2.5, 0.68, mats, mat_key="plaque_main")

    # East & west flanking covered wings curving along the water terrace (clear roof separation)
    arch.add_courtyard_hall(
        -15.6, 2.2, z0=0.40, bays=3, bay_w=2.8, depth=4.6, col_h=2.95,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True, rot_z=math.radians(24.0),
    )
    arch.add_courtyard_hall(
        15.6, 2.2, z0=0.40, bays=3, bay_w=2.8, depth=4.6, col_h=2.95,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True, rot_z=math.radians(-24.0),
    )
    arch.add_corridor((-8.5, -1.2), (-13.0, 1.0), z0=0.40, width=1.9, height=2.65)
    arch.add_corridor((8.5, -1.2), (13.0, 1.0), z0=0.40, width=1.9, height=2.65)

    # Rear garden main hall framing the peony courtyard behind the water pavilion
    arch.add_courtyard_hall(
        0.0, 11.2, z0=0.40, bays=5, bay_w=2.9, depth=5.6, col_h=3.25,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True,
    )

    # Low marble balustrade on outer water-terrace corners
    for bx in (-9.6, 9.6):
        arch.add_box((bx, -8.5, 1.05), (3.4, 0.14, 0.72), "marble_white")
        for dx in (-1.6, 1.6):
            arch.add_box((bx + dx, -8.5, 1.18), (0.20, 0.20, 1.02), "marble_white")

    # Small square viewing pavilion on the foreground western flower islet
    px, py = -18.5, -13.5
    pz = arch.add_xumizuo_platform(px, py, 0.34, 4.8, 4.8, h=0.48, balustrades=False)
    for sx in (-1.55, 1.55):
        for sy in (-1.55, 1.55):
            arch.add_cylinder((px + sx, py + sy, pz + 1.44), 0.12, 2.88, "timber_red", segments=10)
            arch.add_cylinder((px + sx, py + sy, pz + 0.08), 0.19, 0.16, "marble_white", segments=10)
    arch.add_box((px, py, pz + 2.76), (3.5, 3.5, 0.25), "eave_painted")
    arch.add_pyramid_roof(px, py, pz + 2.88, 3.8, ridge_h=1.95, tile_mk="roof_gray", trim_mk="glaze_green")

    # Single-arch white-marble bridge connecting the west flower islet to the terrace shore
    arch.add_marble_bridge(-14.5, -6.2, z_water=-0.04, span=6.8, width=2.8, arch_rise=1.18, rot_z=math.radians(52.0))
    arch.finalize()

    # 3. Rockery mounds, lotus pads, willows, pines & flowering shrubs
    nat = MeshGroup("CFX_Landscape", mats)
    rng = random.Random(1745)
    for rx, ry, rs in [(-18.5, 7.5, 1.45), (18.8, 7.2, 1.45), (19.5, -1.8, 1.25), (-13.2, 12.2, 1.3)]:
        nat.add_sphere((rx, ry, 1.05), 1.05 * rs, (1.35, 1.15, 0.85), "rock_taihu", seg=8, ring=6)
        nat.add_sphere((rx + 0.9, ry - 0.4, 0.82), 0.78 * rs, (1.1, 0.92, 0.78), "rock_taihu", seg=8, ring=6)

    for _ in range(44):
        lx = rng.uniform(-22.0, 22.0)
        ly = rng.uniform(-20.0, -9.8)
        if lx < -11.5 and ly < -8.0:
            continue
        nat.add_cylinder((lx, ly, -0.07), rng.uniform(0.35, 0.68), 0.04, "willow_leaf", segments=10)

    for wx, wy, wh in [
        (16.8, -1.8, 6.0), (-21.8, -1.5, 6.0), (-22.5, -10.5, 5.6), (21.5, 11.2, 6.2),
    ]:
        add_soft_willow(nat, wx, wy, 0.34, h=wh, r=1.9)

    nat.add_tree_cluster(
        [(-12.8, 16.5, 0.36), (-4.5, 17.5, 0.36), (5.5, 17.5, 0.36), (13.8, 16.5, 0.36)],
        style="pine", seed=1745,
    )
    nat.add_tree_cluster([(-11.2, 4.8, 0.88), (11.2, 4.8, 0.88), (18.2, 3.2, 0.36)], style="ginkgo", seed=1860)
    nat.finalize()


def main():
    clear_scene()
    tmp_dir = SCRIPT_DIR / "_tmp_plaques"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    plaque_png = generate_plaque_texture(
        tmp_dir / "plaque_congfangxie.png",
        ["榭", "芳", "叢"],
        size=(960, 270),
    )
    mats = build_standard_palette(plaque_path=plaque_png)
    build_scene(mats)
    export_glb(REPO_ROOT / "public" / "models" / "congfangxie.glb")

    if plaque_png.exists():
        plaque_png.unlink()
    if tmp_dir.exists() and not any(tmp_dir.iterdir()):
        tmp_dir.rmdir()

    hero = add_camera("Cam_Hero", (-28.0, -39.0, 17.5), (0.0, 0.5, 2.6), lens=34.0)
    front = add_camera("Cam_Front", (0.0, -88.0, 6.5), (0.0, 0.5, 3.8), ortho_scale=78.0)
    side = add_camera("Cam_Side", (-88.0, 0.5, 6.5), (0.0, 0.5, 3.8), ortho_scale=78.0)
    oblique = add_camera("Cam_Oblique", (-52.0, -56.0, 42.0), (0.0, 0.5, 2.4), ortho_scale=88.0)
    render_standard_views(REPO_ROOT / "public" / "images" / "3d", "congfangxie", hero, front, side, oblique)


if __name__ == "__main__":
    main()
