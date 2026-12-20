#!/usr/bin/env python3
"""
紫碧山房（zibishanfang）Blender 5.3.1 参数化精修重建脚本（替换 Auto-15 低模体量）。

依据 `sceneEvidence.json` / 《圆明园百景图志》条目摘要：
- 位于圆明园最西北隅，俗称“寒山”，为全园“山起西北”之首的人工山地风景园林；
- 西北群峰叠石，主殿倚山层台而建，配爬山廊、东侧顺不天大亭及临水二层楼阁；
- 西侧清溪引自三孔闸，垂柳苍松环映，外檐悬繁体右起匾「房山碧紫」。

Usage:
  /snap/bin/blender --background --python scripts/3d/zibishanfang.py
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
    # 1. Winding western stream, central terraced plateau & rising NW "Hanshan" mountain ridges
    env = MeshGroup("ZBSF_Mountain_Water", mats)
    env.add_box((0.0, 0.0, -0.36), (74.0, 68.0, 0.52), "water_lake")
    # Main land peninsula with stone revetments
    env.add_box((5.0, 3.0, 0.06), (44.0, 40.0, 0.72), "grass")
    for cx, cy, sx, sy in [
        (5.0, -17.2, 44.8, 1.0), (-17.2, 3.0, 1.0, 40.8),
        (27.2, 3.0, 1.0, 40.8), (5.0, 23.2, 44.8, 1.0),
    ]:
        env.add_box((cx, cy, 0.10), (sx, sy, 0.76), "stone_bank")
    # Western islet for the lakeside two-story pavilion
    env.add_box((-23.5, 4.0, 0.04), (10.5, 11.5, 0.66), "grass")
    env.add_box((-23.5, -1.9, 0.08), (11.1, 0.8, 0.72), "stone_bank")
    env.add_box((-18.1, 4.0, 0.08), (0.8, 12.1, 0.72), "stone_bank")

    # Stepped terraces ascending into the northeast/northwest artificial mountain
    env.add_box((-1.5, -3.5, 0.42), (18.0, 14.0, 0.09), "paving_court")
    env.add_box((3.0, 4.5, 1.45), (17.5, 12.0, 2.1), "grass")
    env.add_box((3.0, 4.5, 2.52), (15.5, 10.5, 0.12), "paving_court")
    # High Hanshan rockery hillside on the east/northeast rear
    for mx, my, mz, mr, sx, sy, sz in [
        (16.5, 12.5, 4.2, 7.6, 1.35, 1.15, 0.95),
        (12.0, 16.2, 5.2, 6.8, 1.25, 1.10, 1.05),
        (20.5, 5.5, 3.4, 6.2, 1.20, 1.30, 0.88),
        (16.8, 1.2, 2.2, 4.8, 1.30, 1.10, 0.78),
        (4.5, 16.8, 3.8, 6.5, 1.40, 1.05, 0.85),
    ]:
        env.add_sphere((mx, my, mz), mr, (sx, sy, sz), "rock_taihu", seg=9, ring=7)
    # Summit grass terrace for upper mountain pavilion (raised cleanly above rock peaks)
    env.add_box((15.5, 13.5, 8.8), (9.5, 8.2, 1.4), "grass")
    env.add_box((15.5, 13.5, 9.52), (7.8, 6.6, 0.12), "paving_court")
    env.finalize()

    # 2. Terraced halls, summit study pavilion, waterside 2-story pavilion, boat gate & climbing corridors
    arch = MeshGroup("ZBSF_Architecture", mats)

    # Lower front courtyard main hall
    arch.add_courtyard_hall(
        -5.5, -3.5, z0=0.46, bays=3, bay_w=3.0, depth=5.6, col_h=3.15,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True,
    )
    # Upper terrace main hall: 紫碧山房 (5-bay hall perched at terrace z=2.58)
    z1 = arch.add_xumizuo_platform(2.6, 5.0, 2.58, 14.4, 8.6, h=0.80, balustrades=True)
    arch.add_column_grid(2.6, 5.0, z1, 12.2, 5.8, bays=5, col_h=3.55, col_r=0.17)
    arch.add_eave_bracket_band(2.6, 5.0, z1 + 3.55, 12.2, 5.8, bays=5)
    arch.add_qing_roof(2.6, 5.0, z1 + 3.55, 12.8, 6.2, ridge_h=2.55, tile_mk="roof_gray", trim_mk="glaze_green", rolled=True)
    add_plaque_board("ZBSF_Plaque_Main", (2.6, 1.82, z1 + 2.78), 2.9, 0.70, mats, mat_key="plaque_main")

    # Hilltop double-hall perched cleanly on Hanshan peak (z=9.58)
    arch.add_courtyard_hall(
        15.5, 13.8, z0=9.58, bays=3, bay_w=2.6, depth=4.6, col_h=2.85,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True, rot_z=math.radians(-14.0),
    )
    # Mid-slope side pavilion hall on east terrace
    arch.add_courtyard_hall(
        18.2, -3.5, z0=0.42, bays=3, bay_w=2.8, depth=4.8, col_h=3.05,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True, rot_z=math.radians(-85.0),
    )
    # South garden entrance gatehouse with stepped boat landing
    arch.add_courtyard_hall(
        -9.5, -14.2, z0=0.42, bays=3, bay_w=2.7, depth=4.4, col_h=2.85,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True,
    )
    # Middle-courtyard square viewing pavilion (顺不天大亭意象)
    px, py = 3.2, -8.8
    pz = arch.add_xumizuo_platform(px, py, 0.42, 4.8, 4.8, h=0.52, balustrades=False)
    for sx in (-1.55, 1.55):
        for sy in (-1.55, 1.55):
            arch.add_cylinder((px + sx, py + sy, pz + 1.45), 0.12, 2.9, "timber_red", segments=10)
            arch.add_cylinder((px + sx, py + sy, pz + 0.08), 0.19, 0.16, "marble_white", segments=10)
    arch.add_box((px, py, pz + 2.8), (3.6, 3.6, 0.25), "eave_painted")
    arch.add_pyramid_roof(px, py, pz + 2.92, 3.9, ridge_h=2.05, tile_mk="roof_gray", trim_mk="glaze_green")

    # Iconic lakeside two-story pavilion on the western islet
    wx, wy = -23.5, 4.2
    zw = arch.add_xumizuo_platform(wx, wy, 0.38, 8.6, 6.8, h=0.65, balustrades=True)
    arch.add_column_grid(wx, wy, zw, 6.8, 4.8, bays=3, col_h=3.15, col_r=0.15)
    arch.add_qing_roof(wx, wy, zw + 3.15, 7.4, 5.2, ridge_h=1.75, tile_mk="roof_gray", trim_mk="glaze_green", skip_ridge=True)
    zw2 = zw + 4.10
    arch.add_box((wx, wy, zw2 + 0.28), (6.2, 4.4, 0.56), "marble_white")
    arch.add_column_grid(wx, wy, zw2 + 0.56, 5.8, 4.0, bays=3, col_h=2.75, col_r=0.13)
    arch.add_qing_roof(wx, wy, zw2 + 3.31, 6.6, 4.8, ridge_h=2.15, tile_mk="roof_gray", trim_mk="glaze_green")

    # Covered corridors linking lower & upper courts
    arch.add_corridor((-1.0, -3.5), (3.2, -5.8), z0=0.42, width=1.9, height=2.65)
    arch.add_corridor((9.2, -8.8), (15.8, -6.2), z0=0.42, width=1.9, height=2.65)
    # Marble footbridge spanning west stream to the 2-story lakeside islet
    arch.add_marble_bridge(-17.8, 4.0, z_water=-0.02, span=6.0, width=2.4, arch_rise=0.95, rot_z=0.0)
    arch.finalize()

    # 3. Craggy lower accent rocks, riverside willows & mountain pines
    nat = MeshGroup("ZBSF_Landscape", mats)
    rng = random.Random(1760)
    for rx, ry, rz, rs in [
        (-13.5, -1.5, 1.15, 1.4), (-11.0, 9.5, 1.35, 1.65),
        (11.5, -1.5, 1.45, 1.75), (8.5, 9.5, 3.1, 1.5),
    ]:
        nat.add_sphere((rx, ry, rz), 1.1 * rs, (1.35, 1.15, 0.85), "rock_taihu", seg=8, ring=6)

    for _ in range(28):
        lx = rng.uniform(-28.0, -18.5)
        ly = rng.uniform(-18.0, -3.5)
        nat.add_cylinder((lx, ly, -0.07), rng.uniform(0.35, 0.62), 0.04, "willow_leaf", segments=10)

    for wx, wy, wh in [
        (-15.5, -12.5, 6.0), (-4.0, -16.2, 5.8), (6.5, -15.8, 6.2),
        (18.5, -15.2, 6.0), (-26.5, -0.8, 5.8), (-19.2, 10.5, 6.2),
    ]:
        add_soft_willow(nat, wx, wy, 0.34, h=wh, r=1.9)

    nat.add_tree_cluster(
        [(10.2, 17.8, 7.6), (18.8, 17.2, 7.8), (22.0, 9.5, 5.8), (3.5, 18.2, 5.4), (-8.5, 15.8, 0.38)],
        style="pine", seed=1760,
    )
    nat.add_tree_cluster([(22.8, -8.5, 0.38), (-12.8, 12.2, 0.38)], style="ginkgo", seed=1860)
    nat.finalize()


def main():
    clear_scene()
    tmp_dir = SCRIPT_DIR / "_tmp_plaques"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    plaque_png = generate_plaque_texture(
        tmp_dir / "plaque_zibishanfang.png",
        ["房", "山", "碧", "紫"],
        size=(1080, 270),
    )
    mats = build_standard_palette(plaque_path=plaque_png)
    build_scene(mats)
    export_glb(REPO_ROOT / "public" / "models" / "zibishanfang.glb")

    if plaque_png.exists():
        plaque_png.unlink()
    if tmp_dir.exists() and not any(tmp_dir.iterdir()):
        tmp_dir.rmdir()

    hero = add_camera("Cam_Hero", (-36.0, -46.0, 21.0), (2.0, 3.0, 4.0), lens=34.0)
    front = add_camera("Cam_Front", (2.0, -98.0, 9.0), (2.0, 3.0, 4.5), ortho_scale=86.0)
    side = add_camera("Cam_Side", (-98.0, 3.0, 9.0), (2.0, 3.0, 4.5), ortho_scale=86.0)
    oblique = add_camera("Cam_Oblique", (-58.0, -62.0, 48.0), (2.0, 3.0, 3.5), ortho_scale=96.0)
    render_standard_views(REPO_ROOT / "public" / "images" / "3d", "zibishanfang", hero, front, side, oblique)


if __name__ == "__main__":
    main()
