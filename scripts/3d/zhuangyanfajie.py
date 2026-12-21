#!/usr/bin/env python3
"""
庄严法界（zhuangyanfajie）Blender 5.3.1 参数化重建脚本（绮春园 108 景）。

依据仓库 108 景条目记载：
- 位于展诗应律南侧，东、南、北三面临池，为一处小型寺庙园林；
- 标志性南向方亭式山门（门殿见方 3.52 米，悬繁体右起「界法嚴莊」匾）；
- 内院为三间佛殿、东西配厢与围合游廊，三面荷池环绕、垂柳古松。

Usage:
  /snap/bin/blender --background --python scripts/3d/zhuangyanfajie.py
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
    # 1. Peninsula surrounded on east, south, and north by lotus pond (东、南、北三面临池)
    env = MeshGroup("ZYFJ_Terrain_Water", mats)
    env.add_box((0.0, 0.0, -0.36), (82.0, 74.0, 0.52), "water_lake")
    # Temple peninsula extending eastward from the west land bank (z_top = 0.44)
    env.add_box((-6.5, 2.0, 0.06), (44.0, 29.0, 0.76), "grass")
    env.add_box((-6.5, -12.7, 0.09), (44.8, 0.9, 0.80), "stone_bank")
    env.add_box((-6.5, 16.7, 0.09), (44.8, 0.9, 0.80), "stone_bank")
    env.add_box((15.7, 2.0, 0.09), (0.9, 29.8, 0.80), "stone_bank")
    # Courtyard paving
    env.add_box((0.0, 2.5, 0.46), (22.0, 21.0, 0.08), "paving_court")
    # South bank across lotus pond receiving arched marble bridge
    env.add_box((0.0, -25.0, 0.06), (26.0, 9.2, 0.74), "grass")
    env.add_box((0.0, -20.2, 0.09), (26.6, 0.85, 0.78), "stone_bank")
    # Red temple courtyard enclosure walls (with opening at south square-pavilion gate)
    for cx, cy, sx, sy in [
        (-12.9, 2.5, 0.60, 23.0), (12.9, 2.5, 0.60, 23.0),
        (0.0, 14.0, 26.4, 0.60),
        (-7.75, -9.0, 10.5, 0.60), (7.75, -9.0, 10.5, 0.60),
    ]:
        env.add_box((cx, cy, 1.90), (sx, sy, 2.95), "wall_palace_red")
        env.add_box((cx, cy, 3.45), (sx + 0.34, sy + 0.34, 0.24), "roof_gray")
    env.finalize()

    # 2. Iconic square-pavilion mountain gate (方亭式山门, 3.52m square), 3-bay Buddhist main hall & side wings
    arch = MeshGroup("ZYFJ_Architecture", mats)
    z0 = 0.46

    # South square-pavilion mountain gate (方亭式山门)
    gz = arch.add_xumizuo_platform(0.0, -9.0, z0, 5.2, 5.2, h=0.62, balustrades=False)
    for sx in (-1.76, 1.76):
        for sy in (-1.76, 1.76):
            arch.add_cylinder((sx, -9.0 + sy, gz + 1.85), 0.16, 3.7, "timber_red", segments=10)
    # Flanking red brick gate jamb walls leaving open central doorway
    arch.add_box((-1.90, -9.0, gz + 1.45), (1.35, 0.62, 2.9), "wall_palace_red")
    arch.add_box((1.90, -9.0, gz + 1.45), (1.35, 0.62, 2.9), "wall_palace_red")
    arch.add_box((0.0, -9.0, gz + 3.55), (4.2, 4.2, 0.32), "eave_painted")
    arch.add_pyramid_roof(0.0, -9.0, gz + 3.71, 4.8, ridge_h=2.55, tile_mk="roof_gray", trim_mk="glaze_green")
    # Prominent gilded plaque「界法嚴莊」over the mountain gate entrance (clearly visible under eave)
    add_plaque_board("ZYFJ_Plaque_Main", (0.0, -11.35, gz + 2.86), 2.7, 0.72, mats, mat_key="plaque_main")

    # Inner courtyard 3-bay Buddhist main hall
    zm = arch.add_xumizuo_platform(0.0, 5.2, z0, 15.6, 10.6, h=0.96, balustrades=True)
    arch.add_column_grid(0.0, 5.2, zm, 12.6, 6.8, bays=3, col_h=3.85, col_r=0.18)
    arch.add_eave_bracket_band(0.0, 5.2, zm + 3.85, 12.6, 6.8, bays=3)
    arch.add_qing_roof(0.0, 5.2, zm + 3.85, 13.6, 7.6, ridge_h=2.95, tile_mk="roof_gray", trim_mk="glaze_green")

    # East & west side wings (explicit N-S Xumizuo plinth so zero wall protrusion!)
    for sx, rz in [(-8.8, -math.pi * 0.5), (8.8, math.pi * 0.5)]:
        wz = arch.add_xumizuo_platform(sx, -1.8, z0, 6.2, 9.6, h=0.82, balustrades=False)
        arch.add_column_grid(sx, -1.8, wz, 7.2, 4.0, bays=3, col_h=2.95, col_r=0.15, rot_z=rz)
        arch.add_eave_bracket_band(sx, -1.8, wz + 2.95, 7.2, 4.0, bays=3, rot_z=rz)
        arch.add_qing_roof(sx, -1.8, wz + 2.95, 7.8, 4.6, ridge_h=1.36, tile_mk="roof_gray", trim_mk="glaze_green", rolled=True, rot_z=rz)
    arch.add_box((0.0, -1.6, z0 + 0.35), (1.3, 1.0, 0.70), "marble_white")
    arch.add_box((0.0, -1.6, z0 + 1.05), (0.95, 0.72, 0.70), "bronze_gold")

    # South single-arch marble bridge leading directly to square-pavilion gate
    arch.add_marble_bridge(0.0, -16.4, z_water=-0.02, span=7.8, width=2.8, arch_rise=1.18, rot_z=math.pi * 0.5)
    arch.finalize()

    # 3. Three-sided lotus pond, weeping willows & pines strictly on solid land
    nat = MeshGroup("ZYFJ_Landscape", mats)
    rng = random.Random(1816)
    for rx, ry, rs in [(14.4, 12.8, 1.3), (14.4, -9.2, 1.3), (-18.5, 11.5, 2.2)]:
        nat.add_sphere((rx, ry, z0 + 0.65 * rs), 1.08 * rs, (1.38, 1.12, 0.85), "rock_taihu", seg=8, ring=6)
    for _ in range(56):
        r = rng.random()
        if r < 0.50:
            lx, ly = rng.uniform(-26.0, 28.0), rng.uniform(-19.2, -13.6)
            if abs(lx) < 2.8:
                continue
        elif r < 0.78:
            lx, ly = rng.uniform(17.2, 28.0), rng.uniform(-12.0, 18.0)
        else:
            lx, ly = rng.uniform(-20.0, 20.0), rng.uniform(18.0, 27.0)
        nat.add_cylinder((lx, ly, -0.07), rng.uniform(0.36, 0.70), 0.04, "willow_leaf", segments=10)
    for wx, wy, wh in [
        (-18.5, -8.5, 6.2), (14.2, -1.5, 6.0), (-8.5, -23.5, 5.8), (8.5, -23.5, 5.8),
    ]:
        add_soft_willow(nat, wx, wy, 0.42, h=wh, r=1.9)
    nat.add_tree_cluster(
        [(-19.5, 4.5, 0.42), (-16.0, 14.5, 0.42), (-6.0, 15.2, 0.42), (6.0, 15.2, 0.42)],
        style="pine", seed=1816,
    )
    nat.finalize()


def main():
    clear_scene()
    tmp_dir = SCRIPT_DIR / "_tmp_plaques"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    plaque_png = generate_plaque_texture(
        tmp_dir / "plaque_zhuangyanfajie.png",
        ["界", "法", "嚴", "莊"],
        size=(1024, 260),
    )
    mats = build_standard_palette(plaque_path=plaque_png)
    build_scene(mats)
    export_glb(REPO_ROOT / "public" / "models" / "zhuangyanfajie.glb")

    if plaque_png.exists():
        plaque_png.unlink()
    if tmp_dir.exists() and not any(tmp_dir.iterdir()):
        tmp_dir.rmdir()

    hero = add_camera("Cam_Hero", (-28.0, -44.0, 18.0), (0.0, -1.0, 3.6), lens=30.0)
    front = add_camera("Cam_Front", (0.0, -96.0, 9.5), (0.0, -1.0, 4.2), ortho_scale=84.0)
    side = add_camera("Cam_Side", (-96.0, -1.0, 9.5), (0.0, -1.0, 4.2), ortho_scale=84.0)
    oblique = add_camera("Cam_Oblique", (-52.0, -56.0, 46.0), (0.0, -1.0, 3.2), ortho_scale=94.0)
    render_standard_views(REPO_ROOT / "public" / "images" / "3d", "zhuangyanfajie", hero, front, side, oblique)


if __name__ == "__main__":
    main()
