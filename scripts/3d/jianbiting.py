#!/usr/bin/env python3
"""
鉴碧亭（jianbiting）Blender 5.3.1 参数化精修重建脚本（替换 Auto-15 简略圆盘白模）。

依据 `sceneEvidence.json` / 《圆明园百景图志》条目摘要：
- 位于绮春园宫门内西侧湖中，居巨池方形小岛上；
- 重檐方亭，四面各显三间、四围有廊，外檐悬“鉴碧亭”匾（繁体右起「亭碧鑑」）；
- 东北一孔汉白玉石券桥跨溪连岸，北岸点缀临水景致与荷叶垂柳。

Usage:
  /snap/bin/blender --background --python scripts/3d/jianbiting.py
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


def add_soft_willow(grp, x, y, z0, h=6.2, r=1.95):
    grp.add_cylinder((x, y, z0 + h * 0.28), 0.16, h * 0.56, "bark_brown", segments=7)
    grp.add_sphere((x, y, z0 + h * 0.72), r * 0.90, (1.12, 1.04, 0.72), "willow_leaf", seg=10, ring=7)
    for k in range(5):
        ang = k * (math.pi * 2.0 / 5.0) + 0.35
        grp.add_sphere(
            (x + math.cos(ang) * r * 0.56, y + math.sin(ang) * r * 0.56, z0 + h * 0.62),
            r * 0.50, (0.95, 0.95, 0.86), "willow_leaf", seg=8, ring=6,
        )


def build_scene(mats):
    # 1. Bounded lotus lake + square central islet + northeast & north banks
    env = MeshGroup("JBT_Lake_Islet", mats)
    env.add_box((0.0, 0.0, -0.36), (66.0, 62.0, 0.52), "water_lake")
    # Square islet with proper dressed stone revetments & paving
    env.add_box((0.0, -1.0, 0.02), (18.4, 18.4, 0.62), "grass")
    for cx, cy, sx, sy in [
        (0.0, -10.4, 19.2, 0.9), (0.0, 8.4, 19.2, 0.9),
        (-9.4, -1.0, 0.9, 19.2), (9.4, -1.0, 0.9, 19.2),
    ]:
        env.add_box((cx, cy, 0.05), (sx, sy, 0.68), "stone_bank")
    env.add_box((0.0, -1.0, 0.35), (14.4, 14.4, 0.08), "paving_court")
    # Northeast bank positioned with clear channel for the single-arch marble bridge
    env.add_box((22.5, 13.5, 0.02), (20.0, 22.0, 0.62), "grass")
    env.add_box((12.3, 13.5, 0.05), (0.9, 22.4, 0.68), "stone_bank")
    env.add_box((22.5, 2.3, 0.05), (20.4, 0.9, 0.68), "stone_bank")
    # Small shore terrace path receiving the bridge
    env.add_box((15.2, 7.2, 0.34), (6.0, 5.4, 0.07), "paving_path")
    # West rocky shore edge for balanced lakeside framing
    env.add_box((-23.5, 12.0, 0.00), (14.0, 28.0, 0.58), "grass")
    env.add_box((-16.3, 12.0, 0.03), (0.85, 28.4, 0.64), "stone_bank")
    env.finalize()

    # 2. Main double-eave square pavilion (鉴碧亭) + NE single-arch stone bridge
    arch = MeshGroup("JBT_Main_Pavilion", mats)
    # Multi-tier Sumeru stone terrace with marble balustrades
    z1 = arch.add_xumizuo_platform(0.0, -1.0, 0.35, 13.2, 13.2, h=0.95, balustrades=True)
    # Outer surrounding veranda (four sides × 3 bays)
    outer_w = 10.2
    xs = [-5.1, -1.7, 1.7, 5.1]
    ys = [-6.1, -2.7, 0.7, 4.1]
    for x in xs:
        for y in (ys[0], ys[-1]):
            arch.add_cylinder((x, y, z1 + 1.85), 0.16, 3.7, "timber_red", segments=10)
            arch.add_cylinder((x, y, z1 + 0.08), 0.24, 0.16, "marble_white", segments=10)
    for y in ys[1:-1]:
        for x in (xs[0], xs[-1]):
            arch.add_cylinder((x, y, z1 + 1.85), 0.16, 3.7, "timber_red", segments=10)
            arch.add_cylinder((x, y, z1 + 0.08), 0.24, 0.16, "marble_white", segments=10)
    # Core timber hall with carved lattice windows on all four faces
    arch.add_box((0.0, -1.0, z1 + 1.80), (6.6, 6.6, 3.60), "timber_lattice")
    arch.add_box((0.0, -1.0, z1 + 1.80), (6.1, 6.1, 3.50), "wall_palace_red")
    # Lower polychrome eave bracket band + skirted lower pyramid roof
    arch.add_eave_bracket_band(0.0, -1.0, z1 + 3.70, outer_w, outer_w, bays=3)
    arch.add_pyramid_roof(0.0, -1.0, z1 + 3.70, outer_w + 0.3, ridge_h=3.25, tile_mk="roof_gray", trim_mk="glaze_green")
    # Upper double-eave gallery story
    z2 = z1 + 5.15
    arch.add_box((0.0, -1.0, z2 - 0.15), (6.4, 6.4, 1.55), "wall_palace_red")
    arch.add_box((0.0, -1.0, z2 + 0.35), (6.8, 6.8, 0.55), "timber_lattice")
    for sx in (-3.25, 0.0, 3.25):
        for sy in (-4.25, 2.25):
            arch.add_cylinder((sx, sy, z2 + 0.90), 0.13, 1.9, "timber_red", segments=8)
    for sy in (-1.0,):
        for sx in (-3.25, 3.25):
            arch.add_cylinder((sx, sy, z2 + 0.90), 0.13, 1.9, "timber_red", segments=8)
    arch.add_eave_bracket_band(0.0, -1.0, z2 + 1.95, 6.6, 6.6, bays=2)
    arch.add_pyramid_roof(0.0, -1.0, z2 + 1.95, 7.0, ridge_h=3.35, tile_mk="roof_gray", trim_mk="glaze_green")
    # Gilded imperial roof finial
    arch.add_cylinder((0.0, -1.0, z2 + 5.55), 0.20, 0.65, "bronze_gold", segments=10)
    arch.add_sphere((0.0, -1.0, z2 + 6.02), 0.28, (1.0, 1.0, 1.25), "bronze_gold", seg=10, ring=8)

    # Plaque board on south lower eave facing hero camera ("亭碧鑑")
    add_plaque_board("JBT_Plaque_Main", (0.0, -6.42, z1 + 3.16), 2.2, 0.62, mats, mat_key="plaque_main")

    # East-northeast single-arch white-marble bridge clearly spanning the open channel
    arch.add_marble_bridge(10.8, 3.8, z_water=-0.05, span=6.8, width=3.0, arch_rise=1.25, rot_z=math.radians(32.0))

    # Small north-bank shoreline hall hinting at Tianxin Shuimian background
    arch.add_courtyard_hall(
        21.2, 13.5, z0=0.32, bays=3, bay_w=3.2, depth=5.6, col_h=3.0,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True, rot_z=math.radians(-18.0),
    )
    arch.finalize()

    # 3. Lotus pads, Taihu rockery mounds & weeping willows / pines
    nat = MeshGroup("JBT_Landscape", mats)
    rng = random.Random(1814)
    for _ in range(44):
        lx = rng.uniform(-16.0, 18.0)
        ly = rng.uniform(-22.0, 1.5)
        if abs(lx) < 10.6 and -11.4 < ly < 9.4:
            continue
        nat.add_cylinder((lx, ly, -0.07), rng.uniform(0.35, 0.68), 0.04, "willow_leaf", segments=10)

    # Corner rockeries seated safely above ground level
    for rx, ry, rs in [(-7.4, -8.2, 1.1), (7.6, -7.8, 1.0), (-7.2, 6.2, 1.15), (-20.0, 4.5, 1.45)]:
        nat.add_sphere((rx, ry, 0.92), 1.05 * rs, (1.35, 1.1, 0.85), "rock_taihu", seg=8, ring=6)
        nat.add_sphere((rx + 1.0, ry - 0.5, 0.72), 0.78 * rs, (1.1, 0.95, 0.78), "rock_taihu", seg=8, ring=6)

    for wx, wy, wh in [
        (-7.6, 5.2, 5.8), (11.2, 16.5, 6.2), (16.5, 5.0, 5.8),
        (-19.2, 9.5, 6.4), (-20.5, 18.0, 6.0), (24.5, 7.0, 6.2),
    ]:
        add_soft_willow(nat, wx, wy, 0.28, h=wh, r=1.9)

    nat.add_tree_cluster([(22.0, 20.5, 0.30), (13.0, 21.0, 0.30), (-22.0, 19.5, 0.28)], style="pine", seed=1744)
    nat.add_tree_cluster([(25.8, 15.0, 0.30), (-18.8, 1.8, 0.28)], style="ginkgo", seed=1860)
    nat.finalize()


def main():
    clear_scene()
    tmp_dir = SCRIPT_DIR / "_tmp_plaques"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    plaque_png = generate_plaque_texture(
        tmp_dir / "plaque_jianbiting.png",
        ["亭", "碧", "鑑"],
        size=(960, 270),
    )
    mats = build_standard_palette(plaque_path=plaque_png)
    build_scene(mats)
    export_glb(REPO_ROOT / "public" / "models" / "jianbiting.glb")

    if plaque_png.exists():
        plaque_png.unlink()
    if tmp_dir.exists() and not any(tmp_dir.iterdir()):
        tmp_dir.rmdir()

    hero = add_camera("Cam_Hero", (-24.0, -34.0, 15.0), (2.0, 1.5, 3.2), lens=35.0)
    front = add_camera("Cam_Front", (2.0, -80.0, 5.5), (2.0, 1.0, 4.0), ortho_scale=64.0)
    side = add_camera("Cam_Side", (-80.0, 1.0, 5.5), (2.0, 1.0, 4.0), ortho_scale=64.0)
    oblique = add_camera("Cam_Oblique", (-44.0, -50.0, 38.0), (2.0, 1.5, 2.8), ortho_scale=76.0)
    render_standard_views(REPO_ROOT / "public" / "images" / "3d", "jianbiting", hero, front, side, oblique)


if __name__ == "__main__":
    main()
