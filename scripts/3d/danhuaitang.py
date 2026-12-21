#!/usr/bin/env python3
"""
澹怀堂（danhuaitang）Blender 5.3.1 参数化精修重建脚本（替换 Auto-15 低模体量）。

依据 `sceneEvidence.json` / 《圆明园百景图志》条目摘要：
- 位于长春园南向正宫门内，为长春园正殿及宫门区中轴建筑群；
- 南起大影壁，北至临河众乐亭，南北狭长中轴对称布局；
- 五间宫门（悬繁体右起「園春長」匾）前月台设铜麒麟一对，内有东西朝房、牌楼门、
  五间澹怀堂大殿（悬繁体右起「堂懷澹」匾）、东西配殿、重檐方亭、游廊与北端临河众乐亭。

Usage:
  /snap/bin/blender --background --python scripts/3d/danhuaitang.py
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
    make_image_mat,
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


def add_bronze_qilin(grp, x, y, z0):
    """Stylized bronze guardian Qilin on marble pedestal flanking the palace gate."""
    grp.add_box((x, y, z0 + 0.45), (1.35, 2.05, 0.90), "marble_white")
    grp.add_box((x, y, z0 + 0.96), (1.48, 2.18, 0.14), "marble_aged")
    # Body, chest, legs, neck & head
    grp.add_box((x, y, z0 + 1.48), (0.58, 1.18, 0.58), "bronze_gold")
    for sx in (-0.20, 0.20):
        for sy in (-0.42, 0.40):
            grp.add_cylinder((x + sx, y + sy, z0 + 1.18), 0.09, 0.42, "bronze_gold", segments=8)
    grp.add_box((x, y - 0.54, z0 + 1.88), (0.44, 0.46, 0.56), "bronze_gold")
    grp.add_sphere((x, y - 0.66, z0 + 2.24), 0.26, (1.0, 1.15, 0.92), "bronze_gold", seg=9, ring=6)
    grp.add_cone((x, y - 0.64, z0 + 2.52), 0.08, 0.02, 0.28, "bronze_gold", segments=7)


def add_soft_willow(grp, x, y, z0, h=6.4, r=1.95):
    grp.add_cylinder((x, y, z0 + h * 0.28), 0.16, h * 0.56, "bark_brown", segments=7)
    grp.add_sphere((x, y, z0 + h * 0.72), r * 0.90, (1.12, 1.04, 0.72), "willow_leaf", seg=10, ring=7)
    for k in range(5):
        ang = k * (math.pi * 2.0 / 5.0) + 0.4
        grp.add_sphere(
            (x + math.cos(ang) * r * 0.56, y + math.sin(ang) * r * 0.56, z0 + h * 0.62),
            r * 0.50, (0.95, 0.95, 0.86), "willow_leaf", seg=8, ring=6,
        )


def build_scene(mats):
    # 1. Bounded ceremonial precinct, northern river canal & stone-revetted grounds
    env = MeshGroup("DHT_Precinct_River", mats)
    env.add_box((0.0, 0.0, -0.36), (76.0, 96.0, 0.52), "water_lake")
    # Main rectangular palace compound landmass
    env.add_box((0.0, -3.0, 0.06), (52.0, 74.0, 0.72), "grass")
    for cx, cy, sx, sy in [
        (0.0, -40.2, 52.8, 1.0), (0.0, 34.2, 52.8, 1.0),
        (-26.2, -3.0, 1.0, 74.8), (26.2, -3.0, 1.0, 74.8),
    ]:
        env.add_box((cx, cy, 0.10), (sx, sy, 0.76), "stone_bank")
    # Central imperial axial court paving & approach plaza
    env.add_box((0.0, -2.5, 0.42), (34.0, 58.0, 0.09), "paving_court")
    env.add_box((0.0, -29.5, 0.44), (10.5, 16.0, 0.08), "paving_path")
    env.add_box((0.0, 4.0, 0.44), (6.0, 48.0, 0.08), "paving_path")

    # Enclosing courtyard walls (east, west, south flanks)
    for sx in (-20.5, 20.5):
        env.add_box((sx, 2.5, 2.05), (0.72, 46.0, 3.25), "wall_palace_red")
        env.add_box((sx, 2.5, 3.74), (1.12, 46.4, 0.28), "roof_gray")
    # South gate flanking palace walls
    for sx in (-15.0, 15.0):
        env.add_box((sx, -20.5, 2.05), (11.6, 0.76, 3.25), "wall_palace_red")
        env.add_box((sx, -20.5, 3.74), (12.0, 1.15, 0.28), "roof_gray")
    env.finalize()

    # 2. Axial sequence: Screen wall -> Main Gate (5 bays) -> Offices -> Archway -> Danhuai Tang -> Zhongle Pavilion
    arch = MeshGroup("DHT_Architecture", mats)

    # Great southern screen wall (大影壁)
    arch.add_box((0.0, -35.8, 0.78), (11.2, 1.65, 0.72), "marble_white")
    arch.add_box((0.0, -35.8, 2.95), (10.2, 0.92, 3.65), "wall_palace_red")
    arch.add_box((0.0, -35.8, 2.95), (8.6, 0.98, 2.65), "wall_white")
    arch.add_qing_roof(0.0, -35.8, 4.78, 10.6, 1.35, ridge_h=0.95, tile_mk="roof_gray", trim_mk="glaze_green")

    # Changchun Yuan Second Palace Gate (长春园五间正宫门, 17.28 m net width)
    zg = arch.add_xumizuo_platform(0.0, -20.5, 0.42, 20.6, 11.4, h=0.96, balustrades=True)
    arch.add_column_grid(0.0, -20.5, zg, 17.2, 7.6, bays=5, col_h=3.85, col_r=0.19)
    arch.add_eave_bracket_band(0.0, -20.5, zg + 3.85, 17.2, 7.6, bays=5)
    arch.add_qing_roof(0.0, -20.5, zg + 3.85, 18.0, 8.2, ridge_h=2.95, tile_mk="roof_gray", trim_mk="glaze_yellow")
    # Plaque「園春長」clearly placed below eave band
    add_plaque_board("DHT_Plaque_Gate", (0.0, -24.55, zg + 3.05), 3.1, 0.86, mats, mat_key="plaque_gate")

    # Bronze Qilin pair flanking gate apron
    add_bronze_qilin(arch, -4.6, -28.0, 0.42)
    add_bronze_qilin(arch, 4.6, -28.0, 0.42)

    # Outer & inner east/west court offices (东西朝房)
    for sx in (-13.6, 13.6):
        arch.add_courtyard_hall(
            sx, -11.5, z0=0.42, bays=5, bay_w=2.4, depth=4.6, col_h=2.95,
            tile_mk="roof_gray", trim_mk="glaze_green", rolled=True, rot_z=math.pi * 0.5,
        )

    # Three-bay ceremonial archway gate (牌楼门) dividing outer court & inner hall
    for px in (-4.4, -1.6, 1.6, 4.4):
        arch.add_cylinder((px, -3.5, 2.55), 0.16, 4.2, "timber_red", segments=10)
        arch.add_box((px, -3.5, 0.68), (0.65, 0.65, 0.52), "marble_white")
    arch.add_box((0.0, -3.5, 4.25), (9.8, 0.44, 0.58), "eave_painted")
    arch.add_qing_roof(0.0, -3.5, 4.55, 5.2, 1.4, ridge_h=1.05, tile_mk="roof_gray", trim_mk="glaze_green")
    for sx in (-3.2, 3.2):
        arch.add_qing_roof(sx, -3.5, 3.95, 2.8, 1.2, ridge_h=0.80, tile_mk="roof_gray", trim_mk="glaze_green")

    # Danhuai Tang Main Hall (澹怀堂五间正殿)
    zm = arch.add_xumizuo_platform(0.0, 8.2, 0.42, 22.8, 14.0, h=1.18, balustrades=True)
    arch.add_column_grid(0.0, 8.2, zm, 18.8, 9.2, bays=5, col_h=4.35, col_r=0.20)
    arch.add_eave_bracket_band(0.0, 8.2, zm + 4.35, 18.8, 9.2, bays=5)
    arch.add_qing_roof(0.0, 8.2, zm + 4.35, 19.6, 9.8, ridge_h=3.45, tile_mk="roof_gray", trim_mk="glaze_yellow")
    # Plaque「堂懷澹」
    add_plaque_board("DHT_Plaque_Main", (0.0, 3.35, zm + 3.22), 3.3, 0.90, mats, mat_key="plaque_main")

    # East & west side halls (东西配殿)
    for sx in (-14.2, 14.2):
        arch.add_courtyard_hall(
            sx, 8.2, z0=0.42, bays=3, bay_w=3.2, depth=5.4, col_h=3.30,
            tile_mk="roof_gray", trim_mk="glaze_green", rolled=True, rot_z=math.pi * 0.5,
        )

    # Linking corridors to rear garden court
    for sx in (-11.2, 11.2):
        arch.add_corridor((sx, 14.2), (sx, 23.0), z0=0.42, width=2.2, height=3.05)

    # Double-eave square pavilion (重檐方亭) flanking the north terrace
    for px in (-11.2, 11.2):
        pz = arch.add_xumizuo_platform(px, 24.5, 0.42, 6.2, 6.2, h=0.65, balustrades=False)
        for sx in (-2.0, 2.0):
            for sy in (-2.0, 2.0):
                arch.add_cylinder((px + sx, 24.5 + sy, pz + 1.65), 0.14, 3.3, "timber_red", segments=10)
                arch.add_cylinder((px + sx, 24.5 + sy, pz + 0.08), 0.22, 0.16, "marble_white", segments=10)
        arch.add_box((px, 24.5, pz + 3.15), (4.4, 4.4, 0.28), "eave_painted")
        arch.add_pyramid_roof(px, 24.5, pz + 3.25, 4.8, ridge_h=1.35, tile_mk="roof_gray", trim_mk="glaze_green")
        arch.add_pyramid_roof(px, 24.5, pz + 4.45, 3.0, ridge_h=1.85, tile_mk="roof_gray", trim_mk="glaze_green")

    # Rear riverside Zhongle Pavilion (北端临河众乐亭)
    zr = arch.add_xumizuo_platform(0.0, 29.8, 0.42, 10.6, 8.2, h=0.82, balustrades=True)
    arch.add_column_grid(0.0, 29.8, zr, 8.2, 5.4, bays=3, col_h=3.40, col_r=0.16)
    arch.add_eave_bracket_band(0.0, 29.8, zr + 3.40, 8.2, 5.4, bays=3)
    arch.add_qing_roof(0.0, 29.8, zr + 3.40, 8.8, 6.0, ridge_h=2.35, tile_mk="roof_gray", trim_mk="glaze_green", rolled=True)
    # Stone bridge connecting northern terrace across the canal edge
    arch.add_marble_bridge(0.0, 39.2, z_water=-0.04, span=8.4, width=3.2, arch_rise=1.15, rot_z=math.pi * 0.5)
    arch.finalize()

    # 3. Formal courtyard pines, ginkgos & riverside weeping willows
    nat = MeshGroup("DHT_Landscape", mats)
    rng = random.Random(1747)
    for _ in range(36):
        lx = rng.uniform(-32.0, 32.0)
        ly = rng.uniform(36.0, 44.5)
        nat.add_cylinder((lx, ly, -0.07), rng.uniform(0.35, 0.65), 0.04, "willow_leaf", segments=10)

    for wx, wy, wh in [
        (-21.0, 31.8, 6.4), (21.0, 31.8, 6.2), (-23.8, -32.0, 6.0), (23.8, -32.0, 6.0),
        (-16.0, 33.0, 5.8), (16.0, 33.0, 5.8),
    ]:
        add_soft_willow(nat, wx, wy, 0.36, h=wh, r=2.0)

    nat.add_tree_cluster(
        [
            (-23.2, -14.0, 0.36), (-23.2, 2.0, 0.36), (-23.2, 18.0, 0.36),
            (23.2, -14.0, 0.36), (23.2, 2.0, 0.36), (23.2, 18.0, 0.36),
            (-17.5, -28.0, 0.36), (17.5, -28.0, 0.36),
        ],
        style="pine", seed=1747,
    )
    nat.add_tree_cluster([(-15.8, -26.5, 0.36), (15.8, -26.5, 0.36), (-16.5, 22.0, 0.36), (16.5, 22.0, 0.36)], style="ginkgo", seed=1860)
    nat.finalize()


def main():
    clear_scene()
    tmp_dir = SCRIPT_DIR / "_tmp_plaques"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    plaque_main_png = generate_plaque_texture(
        tmp_dir / "plaque_danhuaitang.png",
        ["堂", "懷", "澹"],
        size=(840, 270),
    )
    plaque_gate_png = generate_plaque_texture(
        tmp_dir / "plaque_changchunyuan.png",
        ["園", "春", "長"],
        size=(840, 270),
    )
    mats = build_standard_palette(plaque_path=plaque_main_png)
    mats["plaque_gate"] = make_image_mat("Plaque_Changchun_Gate", plaque_gate_png, roughness=0.28)
    build_scene(mats)
    export_glb(REPO_ROOT / "public" / "models" / "danhuaitang.glb")

    for p in (plaque_main_png, plaque_gate_png):
        if p.exists():
            p.unlink()
    if tmp_dir.exists() and not any(tmp_dir.iterdir()):
        tmp_dir.rmdir()

    hero = add_camera("Cam_Hero", (-44.0, -70.0, 27.0), (0.0, -1.5, 3.0), lens=32.0)
    front = add_camera("Cam_Front", (0.0, -110.0, 9.0), (0.0, 0.0, 4.0), ortho_scale=96.0)
    side = add_camera("Cam_Side", (-110.0, 0.0, 9.0), (0.0, 0.0, 4.0), ortho_scale=106.0)
    oblique = add_camera("Cam_Oblique", (-62.0, -72.0, 52.0), (0.0, 0.0, 3.0), ortho_scale=112.0)
    render_standard_views(REPO_ROOT / "public" / "images" / "3d", "danhuaitang", hero, front, side, oblique)


if __name__ == "__main__":
    main()
