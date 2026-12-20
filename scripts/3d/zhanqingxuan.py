#!/usr/bin/env python3
"""
湛清轩（zhanqingxuan）Blender 5.3.1 参数化精修重建脚本（替换 Auto-15 简略圆盘白模）。

依据 `sceneEvidence.json` / 《圆明园百景图志》条目摘要：
- 位于澄心堂东北小岛上，嘉庆十九年（1814）修建；
- 主体为三间敞厅、四围廊，外檐悬“湛清轩”匾（繁体右起「軒清湛」）；
- 岛东侧建三间过河厅，南接院门与石桥，四周叠太湖石、植古松垂柳与荷叶。

Usage:
  /snap/bin/blender --background --python scripts/3d/zhanqingxuan.py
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


def add_soft_willow(grp, x, y, z0, h=6.0, r=1.85):
    grp.add_cylinder((x, y, z0 + h * 0.28), 0.15, h * 0.56, "bark_brown", segments=7)
    grp.add_sphere((x, y, z0 + h * 0.72), r * 0.90, (1.12, 1.04, 0.72), "willow_leaf", seg=10, ring=7)
    for k in range(5):
        ang = k * (math.pi * 2.0 / 5.0) + 0.35
        grp.add_sphere(
            (x + math.cos(ang) * r * 0.56, y + math.sin(ang) * r * 0.56, z0 + h * 0.62),
            r * 0.50, (0.95, 0.95, 0.86), "willow_leaf", seg=8, ring=6,
        )


def build_scene(mats):
    # 1. Bounded pond + central rockery island + east shore + south bridge landing
    env = MeshGroup("ZQX_Island_Pool", mats)
    env.add_box((0.0, 0.0, -0.36), (68.0, 62.0, 0.52), "water_lake")
    # Main rectangular dressed-stone islet (replaces bare green circular disc)
    env.add_box((-3.0, 3.0, 0.02), (28.0, 22.0, 0.62), "grass")
    for cx, cy, sx, sy in [
        (-3.0, -8.2, 28.8, 0.9), (-3.0, 14.2, 28.8, 0.9),
        (-17.2, 3.0, 0.9, 22.8), (11.2, 3.0, 0.9, 22.8),
    ]:
        env.add_box((cx, cy, 0.05), (sx, sy, 0.68), "stone_bank")
    env.add_box((-3.0, 2.8, 0.35), (18.6, 14.8, 0.07), "paving_court")
    # East shore beyond narrow channel
    env.add_box((22.5, 4.0, 0.02), (14.0, 32.0, 0.62), "grass")
    env.add_box((15.3, 4.0, 0.05), (0.9, 32.4, 0.68), "stone_bank")
    # South entrance shore across creek
    env.add_box((-3.0, -18.5, 0.00), (30.0, 11.0, 0.58), "grass")
    env.add_box((-3.0, -12.8, 0.04), (30.4, 0.9, 0.64), "stone_bank")
    env.add_box((-3.0, -15.5, 0.31), (5.4, 5.2, 0.07), "paving_path")
    env.finalize()

    # 2. Main 3-bay 4-side-veranda open hall (湛清轩) + east 3-bay over-water hall (过河厅) + bridge
    arch = MeshGroup("ZQX_Architecture", mats)
    # Main hall (yellow-glazed or imperial grey? Chengxin Tang imperial branch — grey tile w/ yellow/green trim looks faithful)
    z1 = arch.add_xumizuo_platform(-4.0, 3.8, 0.35, 14.6, 10.6, h=0.88, balustrades=True)
    # Outer 4-side veranda column grid (3 bays × 9.6 m, deep 7.3 m)
    arch.add_column_grid(-4.0, 3.8, z1, 10.2, 6.2, bays=3, col_h=3.65, col_r=0.17)
    for ly in (-3.9, 3.9):
        for lx in (-5.1, -1.7, 1.7, 5.1):
            arch.add_cylinder((-4.0 + lx, 3.8 + ly, z1 + 1.65), 0.14, 3.3, "timber_red", segments=10)
            arch.add_cylinder((-4.0 + lx, 3.8 + ly, z1 + 0.08), 0.22, 0.16, "marble_white", segments=10)
        arch.add_box((-4.0, 3.8 + ly, z1 + 3.28), (10.6, 0.26, 0.28), "eave_painted")
    arch.add_eave_bracket_band(-4.0, 3.8, z1 + 3.65, 10.2, 7.8, bays=3)
    arch.add_qing_roof(-4.0, 3.8, z1 + 3.65, 10.8, 8.2, ridge_h=3.25, tile_mk="glaze_yellow", trim_mk="glaze_green")

    add_plaque_board("ZQX_Plaque_Main", (-4.0, -0.34, z1 + 3.12), 2.4, 0.66, mats, mat_key="plaque_main")

    # Southern courtyard wall with Diyanmen-inspired gate pavilion
    arch.add_box((-8.2, -5.2, 0.35 + 1.2), (6.4, 0.48, 2.4), "wall_palace_red")
    arch.add_box((0.2, -5.2, 0.35 + 1.2), (6.4, 0.48, 2.4), "wall_palace_red")
    arch.add_box((-4.0, -5.2, 0.35 + 2.85), (3.4, 1.4, 0.50), "eave_painted")
    arch.add_qing_roof(-4.0, -5.2, 0.35 + 3.10, 3.8, 2.1, ridge_h=1.15, tile_mk="roof_gray", trim_mk="glaze_green")
    # Enclosing side palace walls
    arch.add_box((-11.6, 1.8, 0.35 + 1.2), (0.48, 14.2, 2.4), "wall_palace_red")
    arch.add_box((-11.6, 1.8, 0.35 + 2.52), (0.86, 14.5, 0.24), "roof_gray")
    arch.add_box((3.6, 1.8, 0.35 + 1.2), (0.48, 14.2, 2.4), "wall_palace_red")
    arch.add_box((3.6, 1.8, 0.35 + 2.52), (0.86, 14.5, 0.24), "roof_gray")

    # Covered side gallery & corner square pavilion inside courtyard
    arch.add_corridor((-10.2, 3.8), (-10.2, -3.5), z0=0.35, width=2.0, height=2.75)
    px, py = 7.4, -3.8
    pz = arch.add_xumizuo_platform(px, py, 0.35, 5.2, 5.2, h=0.52, balustrades=False)
    for sx in (-1.65, 1.65):
        for sy in (-1.65, 1.65):
            arch.add_cylinder((px + sx, py + sy, pz + 1.45), 0.12, 2.9, "timber_red", segments=10)
            arch.add_cylinder((px + sx, py + sy, pz + 0.08), 0.19, 0.16, "marble_white", segments=10)
    arch.add_box((px, py, pz + 2.76), (3.7, 3.7, 0.26), "eave_painted")
    arch.add_pyramid_roof(px, py, pz + 2.90, 4.0, ridge_h=1.95, tile_mk="roof_gray", trim_mk="glaze_green")

    # East 3-bay over-water hall (过河厅) spanning channel between islet & east bank
    arch.add_box((13.3, 3.8, -0.02), (6.4, 9.6, 0.68), "stone_bank")
    arch.add_courtyard_hall(
        13.3, 3.8, z0=0.32, bays=3, bay_w=2.8, depth=5.4, col_h=3.0,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True, rot_z=math.pi * 0.5,
    )

    # Single-arch white-marble bridge connecting south entrance to gate
    arch.add_marble_bridge(-4.0, -10.5, z_water=-0.05, span=6.8, width=3.1, arch_rise=1.18, rot_z=math.pi * 0.5)
    arch.finalize()

    # 3. Taihu rockeries, lotus pads, weeping willows & pines
    nat = MeshGroup("ZQX_Landscape", mats)
    rng = random.Random(1815)
    for _ in range(36):
        lx = rng.uniform(-22.0, 12.0)
        ly = rng.uniform(-12.2, -8.8)
        if abs(lx + 4.0) < 3.0:
            continue
        nat.add_cylinder((lx, ly, -0.07), rng.uniform(0.32, 0.60), 0.04, "willow_leaf", segments=10)

    # Layered Taihu rockeries seated safely above ground level
    for rx, ry, rs in [(-14.6, 7.6, 1.35), (-14.2, -3.5, 1.15), (7.6, 10.6, 1.25), (19.5, -5.0, 1.15)]:
        nat.add_sphere((rx, ry, 1.00), 1.08 * rs, (1.4, 1.1, 0.85), "rock_taihu", seg=8, ring=6)
        nat.add_sphere((rx + 1.1, ry + 0.5, 0.78), 0.82 * rs, (1.1, 0.9, 0.76), "rock_taihu", seg=8, ring=6)

    for wx, wy, wh in [
        (-13.8, -6.5, 5.8), (4.8, -6.2, 5.6), (-12.5, -15.8, 6.0),
        (5.5, -16.2, 6.2), (19.5, 12.5, 6.2), (20.8, -9.8, 5.8),
    ]:
        add_soft_willow(nat, wx, wy, 0.28, h=wh, r=1.85)

    nat.add_tree_cluster([(-12.0, 11.8, 0.30), (-4.0, 12.5, 0.30), (6.5, 11.8, 0.30), (22.5, 4.0, 0.30)], style="pine", seed=1814)
    nat.add_tree_cluster([(21.5, 16.0, 0.30), (-15.0, 2.2, 0.30)], style="ginkgo", seed=1860)
    nat.finalize()


def main():
    clear_scene()
    tmp_dir = SCRIPT_DIR / "_tmp_plaques"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    plaque_png = generate_plaque_texture(
        tmp_dir / "plaque_zhanqingxuan.png",
        ["軒", "清", "湛"],
        size=(960, 270),
    )
    mats = build_standard_palette(plaque_path=plaque_png)
    build_scene(mats)
    export_glb(REPO_ROOT / "public" / "models" / "zhanqingxuan.glb")

    if plaque_png.exists():
        plaque_png.unlink()
    if tmp_dir.exists() and not any(tmp_dir.iterdir()):
        tmp_dir.rmdir()

    hero = add_camera("Cam_Hero", (-26.0, -34.0, 16.0), (1.0, 1.5, 2.5), lens=34.0)
    front = add_camera("Cam_Front", (1.0, -82.0, 5.5), (1.0, 1.5, 3.4), ortho_scale=68.0)
    side = add_camera("Cam_Side", (-82.0, 1.5, 5.5), (1.0, 1.5, 3.4), ortho_scale=68.0)
    oblique = add_camera("Cam_Oblique", (-46.0, -52.0, 39.0), (1.0, 1.5, 2.2), ortho_scale=80.0)
    render_standard_views(REPO_ROOT / "public" / "images" / "3d", "zhanqingxuan", hero, front, side, oblique)


if __name__ == "__main__":
    main()
