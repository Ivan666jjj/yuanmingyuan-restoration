#!/usr/bin/env python3
"""
含晖楼（hanhuilou）Blender 5.3.1 参数化重建脚本（绮春园西路 108 景）。

依据仓库 108 景条目记载：
- 位于绮春园西路、北邻延英论道，嘉庆十六年（1811）建楼；
- 主建筑为二层五间重檐歇山顶含晖楼（檐下悬繁体右起「樓暉含」匾）；
- 两侧翼殿游廊、南向临水石台与单孔汉白玉石拱桥、环岸荷池古松垂柳。

Usage:
  /snap/bin/blender --background --python scripts/3d/hanhuilou.py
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
    # 1. Lakeside island courtyard & south lotus pond bank
    env = MeshGroup("HHL_Terrain_Water", mats)
    env.add_box((0.0, 0.0, -0.36), (88.0, 76.0, 0.52), "water_lake")
    # Main land terrace (z_top = 0.44)
    env.add_box((0.0, 4.5, 0.06), (52.0, 30.0, 0.76), "grass")
    env.add_box((0.0, -10.7, 0.09), (52.8, 0.9, 0.80), "stone_bank")
    env.add_box((0.0, 19.7, 0.09), (52.8, 0.9, 0.80), "stone_bank")
    env.add_box((-26.2, 4.5, 0.09), (0.9, 30.8, 0.80), "stone_bank")
    env.add_box((26.2, 4.5, 0.09), (0.9, 30.8, 0.80), "stone_bank")
    # Courtyard stone paving
    env.add_box((0.0, 2.5, 0.46), (32.0, 20.0, 0.08), "paving_court")
    # South bank across lotus pond
    env.add_box((0.0, -25.0, 0.06), (30.0, 9.6, 0.74), "grass")
    env.add_box((0.0, -20.0, 0.09), (30.6, 0.85, 0.78), "stone_bank")
    # Low whitewashed north garden wall framing the tower
    env.add_box((0.0, 15.8, 1.85), (38.0, 0.62, 2.8), "wall_white")
    env.add_box((0.0, 15.8, 3.32), (38.4, 1.0, 0.24), "roof_gray")
    env.finalize()

    # 2. Two-story 5-bay double-eave Hanhui Lou tower, flanking wings, corridors & marble bridge
    arch = MeshGroup("HHL_Architecture", mats)
    z0 = 0.46
    zm = arch.add_xumizuo_platform(0.0, 3.2, z0, 22.0, 13.4, h=1.05, balustrades=True)
    # Lower story (5 bays)
    arch.add_column_grid(0.0, 3.2, zm, 18.2, 8.6, bays=5, col_h=3.65, col_r=0.19)
    arch.add_eave_bracket_band(0.0, 3.2, zm + 3.65, 18.2, 8.6, bays=5)
    arch.add_qing_roof(0.0, 3.2, zm + 3.65, 20.2, 10.6, ridge_h=1.65, tile_mk="roof_gray", trim_mk="glaze_green", skip_ridge=True)
    # Plaque「樓暉含」centered on prominent ground-floor eaves
    add_plaque_board("HHL_Plaque_Main", (0.0, -1.32, zm + 2.95), 3.2, 0.84, mats, mat_key="plaque_main")
    # Upper story (5 bays, slightly stepped in)
    z2 = zm + 4.75
    arch.add_box((0.0, 3.2, z2 - 0.14), (17.6, 8.2, 0.28), "timber_lattice")
    arch.add_column_grid(0.0, 3.2, z2, 16.0, 7.2, bays=5, col_h=3.20, col_r=0.17)
    arch.add_eave_bracket_band(0.0, 3.2, z2 + 3.20, 16.0, 7.2, bays=5)
    arch.add_qing_roof(0.0, 3.2, z2 + 3.20, 17.4, 8.4, ridge_h=2.95, tile_mk="roof_gray", trim_mk="glaze_green")

    # Flanking 3-bay rolled-ridge side halls
    for sx in (-15.5, 15.5):
        arch.add_courtyard_hall(
            sx, -2.5, z0=z0, bays=3, bay_w=3.0, depth=5.0, col_h=3.15,
            tile_mk="roof_gray", trim_mk="glaze_green", rolled=True, rot_z=math.pi * 0.5,
        )
    # Covered corridors linking main tower to side wings
    arch.add_corridor((-15.5, 3.2), (-10.8, 3.2), z0=z0, width=2.2, height=3.05)
    arch.add_corridor((10.8, 3.2), (15.5, 3.2), z0=z0, width=2.2, height=3.05)

    # Single-arch white-marble bridge spanning south lotus pond
    arch.add_marble_bridge(0.0, -15.4, z_water=-0.02, span=8.8, width=3.2, arch_rise=1.30, rot_z=math.pi * 0.5)
    arch.finalize()

    # 3. Rockeries, lotus pads, weeping willows, pines & autumn ginkgos (strictly on solid land)
    nat = MeshGroup("HHL_Landscape", mats)
    rng = random.Random(1811)
    for rx, ry, rs in [(-20.5, 12.2, 2.2), (20.5, 12.2, 2.2), (-20.0, -7.8, 1.8), (20.0, -7.8, 1.8)]:
        nat.add_sphere((rx, ry, z0 + 0.65 * rs), 1.08 * rs, (1.38, 1.12, 0.85), "rock_taihu", seg=8, ring=6)
    for _ in range(52):
        lx = rng.uniform(-34.0, 34.0)
        ly = rng.uniform(-19.0, -12.0)
        if abs(lx) < 3.2:
            continue
        nat.add_cylinder((lx, ly, -0.07), rng.uniform(0.38, 0.72), 0.04, "willow_leaf", segments=10)
    for wx, wy, wh in [
        (-22.5, -6.5, 6.4), (22.5, -6.5, 6.4), (-10.5, -23.5, 5.9), (10.5, -23.5, 5.9),
    ]:
        add_soft_willow(nat, wx, wy, 0.42, h=wh, r=1.95)
    nat.add_tree_cluster(
        [(-19.5, 6.8, 0.42), (19.5, 6.8, 0.42), (-14.5, 17.8, 0.42), (14.5, 17.8, 0.42)],
        style="pine", seed=1811,
    )
    nat.add_tree_cluster([(-10.2, -6.8, 0.42), (10.2, -6.8, 0.42)], style="ginkgo", seed=1860)
    nat.finalize()


def main():
    clear_scene()
    tmp_dir = SCRIPT_DIR / "_tmp_plaques"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    plaque_png = generate_plaque_texture(
        tmp_dir / "plaque_hanhuilou.png",
        ["樓", "暉", "含"],
        size=(960, 270),
    )
    mats = build_standard_palette(plaque_path=plaque_png)
    build_scene(mats)
    export_glb(REPO_ROOT / "public" / "models" / "hanhuilou.glb")

    if plaque_png.exists():
        plaque_png.unlink()
    if tmp_dir.exists() and not any(tmp_dir.iterdir()):
        tmp_dir.rmdir()

    hero = add_camera("Cam_Hero", (-36.0, -48.0, 20.5), (0.0, 2.0, 4.4), lens=30.0)
    front = add_camera("Cam_Front", (0.0, -104.0, 10.5), (0.0, 2.0, 5.0), ortho_scale=92.0)
    side = add_camera("Cam_Side", (-104.0, 2.0, 10.5), (0.0, 2.0, 5.0), ortho_scale=92.0)
    oblique = add_camera("Cam_Oblique", (-58.0, -64.0, 48.0), (0.0, 2.0, 3.8), ortho_scale=102.0)
    render_standard_views(REPO_ROOT / "public" / "images" / "3d", "hanhuilou", hero, front, side, oblique)


if __name__ == "__main__":
    main()
