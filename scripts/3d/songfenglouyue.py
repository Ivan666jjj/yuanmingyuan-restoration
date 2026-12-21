#!/usr/bin/env python3
"""
松风萝月（songfenglouyue）Blender 5.3.1 参数化精修重建脚本（替换 Auto-15 低模）。

依据《圆明园百景图志》（第 460–463 页）与仓库 `sceneEvidence.json`：
- 位于绮春园后湖北岸西部，为临湖屋宇三间（悬繁体右起「月蘿風松」匾）；
- 含临湖二层小楼眺吟楼、连廊、石驳岸码头与跨水单孔汉白玉石拱桥；
- 背倚古松湖石，前临开阔后湖与垂柳荷蒲。

Usage:
  /snap/bin/blender --background --python scripts/3d/songfenglouyue.py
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
    grp.add_sphere((x, y, z0 + h * 0.72), r * 0.90, (1.12, 1.04, 0.72), "willow_leaf", seg=10, ring=7)
    for k in range(5):
        ang = k * (math.pi * 2.0 / 5.0) + 0.35
        grp.add_sphere(
            (x + math.cos(ang) * r * 0.56, y + math.sin(ang) * r * 0.56, z0 + h * 0.62),
            r * 0.50, (0.95, 0.95, 0.86), "willow_leaf", seg=8, ring=6,
        )


def add_timber_dock(arch, cx, cy, z_water=-0.04, width=4.6, depth=3.4):
    for i in range(3):
        dz = z_water + 0.42 - i * 0.16
        dy = cy + depth * 0.5 - (i + 0.5) * (depth / 3.0)
        arch.add_box((cx, dy, dz), (width, depth / 3.0 + 0.08, 0.14), "timber_lattice")
    for sx in (-width * 0.42, width * 0.42):
        arch.add_cylinder((cx + sx, cy - depth * 0.42, z_water + 0.25), 0.11, 0.95, "timber_lattice", segments=8)


def build_scene(mats):
    # 1. Expansive rear lake with north-bank gently terraced shore & west spit
    env = MeshGroup("SFL_Shore_Lake", mats)
    env.add_box((0.0, 0.0, -0.36), (86.0, 74.0, 0.52), "water_lake")
    # North bank landmass (z_top = 0.44)
    env.add_box((0.0, 10.5, 0.06), (62.0, 26.0, 0.76), "grass")
    env.add_box((0.0, -2.7, 0.09), (62.8, 0.9, 0.80), "stone_bank")
    env.add_box((-31.2, 10.5, 0.09), (0.9, 26.8, 0.80), "stone_bank")
    env.add_box((31.2, 10.5, 0.09), (0.9, 26.8, 0.80), "stone_bank")
    # Gentle knoll behind 松风萝月
    env.add_sphere((-6.0, 18.5, -0.5), 7.5, (2.2, 1.0, 0.34), "grass", seg=12, ring=8)
    # West rock-bank islet connected by single-arch marble bridge
    env.add_box((-24.0, -10.0, 0.06), (14.0, 10.5, 0.74), "grass")
    env.add_box((-24.0, -4.5, 0.09), (14.6, 0.85, 0.78), "stone_bank")
    env.add_box((-16.8, -10.0, 0.09), (0.85, 11.2, 0.78), "stone_bank")
    # Paved lakeside promenade terrace
    env.add_box((-1.0, 3.0, 0.46), (26.0, 12.0, 0.08), "paving_court")
    env.finalize()

    # 2. Lakeside 3-bay rolled-ridge hall (松风萝月), 2-story Tiaoyin Lou (眺吟楼), veranda & bridge
    arch = MeshGroup("SFL_Architecture", mats)
    z0 = 0.46
    zm = arch.add_xumizuo_platform(-5.5, 3.2, z0, 15.6, 9.8, h=0.88, balustrades=True)
    arch.add_column_grid(-5.5, 3.2, zm, 12.4, 6.2, bays=3, col_h=3.65, col_r=0.17)
    arch.add_eave_bracket_band(-5.5, 3.2, zm + 3.65, 12.4, 6.2, bays=3)
    arch.add_qing_roof(-5.5, 3.2, zm + 3.65, 13.2, 6.8, ridge_h=2.65, tile_mk="roof_gray", trim_mk="glaze_green", rolled=True)
    add_plaque_board("SFL_Plaque_Main", (-5.5, -0.10, zm + 2.86), 3.2, 0.78, mats, mat_key="plaque_main")

    # Stepped wooden boat dock extending into rear lake
    add_timber_dock(arch, -5.5, -4.8, z_water=-0.04, width=4.6, depth=3.4)

    # Two-story Tiaoyin Lou (眺吟楼) on the east flank
    tx, ty = 11.5, 5.2
    tz = arch.add_xumizuo_platform(tx, ty, z0, 13.6, 9.8, h=0.84, balustrades=True)
    # Lower story
    arch.add_column_grid(tx, ty, tz, 10.8, 6.6, bays=3, col_h=3.20, col_r=0.17)
    arch.add_eave_bracket_band(tx, ty, tz + 3.20, 10.8, 6.6, bays=3)
    arch.add_qing_roof(tx, ty, tz + 3.20, 12.4, 8.2, ridge_h=1.45, tile_mk="roof_gray", trim_mk="glaze_green", skip_ridge=True)
    # Upper story
    z2 = tz + 4.10
    arch.add_box((tx, ty, z2 - 0.14), (10.6, 6.4, 0.28), "timber_lattice")
    arch.add_column_grid(tx, ty, z2, 9.6, 5.6, bays=3, col_h=2.95, col_r=0.15)
    arch.add_eave_bracket_band(tx, ty, z2 + 2.95, 9.6, 5.6, bays=3)
    arch.add_qing_roof(tx, ty, z2 + 2.95, 10.6, 6.4, ridge_h=2.50, tile_mk="roof_gray", trim_mk="glaze_green")

    # Covered veranda linking 松风萝月 to 眺吟楼
    arch.add_corridor((1.4, 3.2), (6.0, 3.8), z0=z0, width=2.1, height=2.95)

    # Small square viewing pavilion on west bank islet
    px, py = -23.5, -9.8
    pz = arch.add_xumizuo_platform(px, py, z0, 5.2, 5.2, h=0.52, balustrades=False)
    for sx in (-1.7, 1.7):
        for sy in (-1.7, 1.7):
            arch.add_cylinder((px + sx, py + sy, pz + 1.48), 0.13, 2.96, "timber_red", segments=10)
    arch.add_box((px, py, pz + 2.88), (3.8, 3.8, 0.24), "eave_painted")
    arch.add_pyramid_roof(px, py, pz + 3.00, 4.1, ridge_h=1.95, tile_mk="roof_gray", trim_mk="glaze_green")

    # Single-arch white-marble bridge joining north bank to west islet
    arch.add_marble_bridge(-15.5, -4.0, z_water=-0.02, span=7.4, width=2.6, arch_rise=1.10, rot_z=0.35)
    arch.finalize()

    # 3. Tall lakeside pines (松风), weeping willows, Taihu lake rocks & lotus pads
    nat = MeshGroup("SFL_Landscape", mats)
    rng = random.Random(1799)
    for rx, ry, rs in [(-15.8, 12.2, 2.2), (2.5, 13.5, 2.4), (21.0, 12.0, 2.0), (-26.5, -6.5, 1.6)]:
        nat.add_sphere((rx, ry, z0 + 0.65 * rs), 1.10 * rs, (1.40, 1.12, 0.86), "rock_taihu", seg=8, ring=6)
    for _ in range(52):
        lx = rng.uniform(-34.0, 34.0)
        ly = rng.uniform(-28.0, -7.5)
        if lx < -15.5 and ly > -16.0:
            continue
        if abs(lx + 5.5) < 4.5 and ly > -9.5:
            continue
        nat.add_cylinder((lx, ly, -0.07), rng.uniform(0.38, 0.72), 0.04, "willow_leaf", segments=10)
    for wx, wy, wh in [
        (-18.5, 2.2, 6.4), (22.5, 1.2, 6.4), (26.5, 12.5, 6.0), (-27.8, -12.5, 5.8),
    ]:
        add_soft_willow(nat, wx, wy, 0.42, h=wh, r=1.95)
    def knoll_z(px, py):
        dx = (px + 6.0) / (7.5 * 2.2)
        dy = (py - 18.5) / (7.5 * 1.0)
        d2 = dx * dx + dy * dy
        return max(0.42, -0.5 + 7.5 * 0.34 * math.sqrt(max(0.0, 1.0 - d2)))

    nat.add_tree_cluster(
        [
            (-13.5, 15.8, knoll_z(-13.5, 15.8) - 0.12),
            (-6.5, 17.5, knoll_z(-6.5, 17.5) - 0.12),
            (0.5, 16.5, knoll_z(0.5, 16.5) - 0.12),
            (18.5, 15.5, 0.42),
            (-22.0, 13.5, 0.42),
        ],
        style="pine", seed=1799,
    )
    nat.finalize()


def main():
    clear_scene()
    tmp_dir = SCRIPT_DIR / "_tmp_plaques"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    plaque_png = generate_plaque_texture(
        tmp_dir / "plaque_songfenglouyue.png",
        ["月", "蘿", "風", "松"],
        size=(1024, 260),
    )
    mats = build_standard_palette(plaque_path=plaque_png)
    build_scene(mats)
    export_glb(REPO_ROOT / "public" / "models" / "songfenglouyue.glb")

    if plaque_png.exists():
        plaque_png.unlink()
    if tmp_dir.exists() and not any(tmp_dir.iterdir()):
        tmp_dir.rmdir()

    hero = add_camera("Cam_Hero", (-34.0, -48.0, 19.5), (0.0, 2.0, 3.2), lens=30.0)
    front = add_camera("Cam_Front", (0.0, -102.0, 9.5), (0.0, 2.0, 4.0), ortho_scale=90.0)
    side = add_camera("Cam_Side", (-102.0, 2.0, 9.5), (0.0, 2.0, 4.0), ortho_scale=90.0)
    oblique = add_camera("Cam_Oblique", (-56.0, -60.0, 46.0), (0.0, 2.0, 3.0), ortho_scale=98.0)
    render_standard_views(REPO_ROOT / "public" / "images" / "3d", "songfenglouyue", hero, front, side, oblique)


if __name__ == "__main__":
    main()
