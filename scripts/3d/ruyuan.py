#!/usr/bin/env python3
"""
如园（ruyuan）Blender 5.3.1 参数化精修重建脚本（替换 Auto-15 低模体量）。

依据 `sceneEvidence.json` / 《圆明园百景图志》条目摘要：
- 位于长春园宫门区东侧，乾隆三十二年（1767）基本建成，仿江宁瞻园；
- 粉墙环绕的园中园格局：主殿如园（悬繁体右起「園如」匾）、中央曲池与层叠太湖石假山为骨；
- 配观云榭临水轩、写镜亭、二层冠霞阁、折转游廊、曲桥及松柳竹景。

Usage:
  /snap/bin/blender --background --python scripts/3d/ruyuan.py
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
    # 1. White-plaster-walled Jiangnan garden with central pond & Taihu rockery bone
    env = MeshGroup("RY_Site_Pond", mats)
    env.add_box((0.0, 0.0, -0.36), (68.0, 64.0, 0.52), "water_lake")
    # Outer garden ground surrounding central pond basin (built as 4 banks around pond)
    env.add_box((0.0, 14.5, 0.06), (52.0, 18.0, 0.72), "grass")      # North bank
    env.add_box((0.0, -16.0, 0.06), (52.0, 17.0, 0.72), "grass")     # South bank (supports gate apron)
    env.add_box((-18.5, -1.0, 0.06), (15.0, 16.0, 0.72), "grass")    # West bank
    env.add_box((18.5, -1.0, 0.06), (15.0, 16.0, 0.72), "grass")     # East bank

    # Stone revetments around outer perimeter & inner pond edge
    for cx, cy, sx, sy in [
        (0.0, -24.7, 52.8, 0.9), (0.0, 23.7, 52.8, 0.9),
        (-26.2, -0.5, 0.9, 48.6), (26.2, -0.5, 0.9, 48.6),
        (0.0, 5.7, 22.8, 0.7), (0.0, -7.7, 22.8, 0.7),
        (-11.2, -1.0, 0.7, 13.8), (11.2, -1.0, 0.7, 13.8),
    ]:
        env.add_box((cx, cy, 0.12), (sx, sy, 0.74), "stone_bank")

    # Small courtyard paving pads
    env.add_box((-2.5, 11.8, 0.42), (24.0, 10.5, 0.09), "paving_court")
    env.add_box((0.0, -13.2, 0.42), (18.0, 8.2, 0.09), "paving_court")
    env.add_box((0.0, -21.8, 0.42), (14.0, 5.2, 0.09), "paving_path")

    # White-plaster enclosing Jiangnan garden walls (north, east, west, south with gate break)
    env.add_box((0.0, 21.8, 1.95), (49.6, 0.65, 3.05), "wall_white")
    env.add_box((0.0, 21.8, 3.55), (50.0, 1.05, 0.25), "roof_gray")
    for sx in (-24.6, 24.6):
        env.add_box((sx, 1.0, 1.95), (0.65, 42.0, 3.05), "wall_white")
        env.add_box((sx, 1.0, 3.55), (1.05, 42.4, 0.25), "roof_gray")
    for sx in (-14.5, 14.5):
        env.add_box((sx, -19.6, 1.95), (20.4, 0.65, 3.05), "wall_white")
        env.add_box((sx, -19.6, 3.55), (20.8, 1.05, 0.25), "roof_gray")
    env.finalize()

    # 2. Main Hall (如园), Guanxia Ge 2-story tower, Guanyun Xie, Xiejing Ting & zig-zag corridors
    arch = MeshGroup("RY_Architecture", mats)

    # South entry gatehouse
    arch.add_courtyard_hall(
        0.0, -19.4, z0=0.42, bays=3, bay_w=2.8, depth=4.6, col_h=3.05,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True,
    )

    # Main hall: 如园正殿 (5-bay grey-tile hall facing south across the winding pond)
    zm = arch.add_xumizuo_platform(-2.5, 11.4, 0.42, 18.0, 10.6, h=0.88, balustrades=True)
    arch.add_column_grid(-2.5, 11.4, zm, 15.0, 6.8, bays=5, col_h=3.65, col_r=0.17)
    arch.add_eave_bracket_band(-2.5, 11.4, zm + 3.65, 15.0, 6.8, bays=5)
    arch.add_qing_roof(-2.5, 11.4, zm + 3.65, 15.8, 7.4, ridge_h=2.80, tile_mk="roof_gray", trim_mk="glaze_green", rolled=True)
    add_plaque_board("RY_Plaque_Main", (-2.5, 7.72, zm + 2.86), 2.5, 0.72, mats, mat_key="plaque_main")

    # Northeast 2-story tower: 冠霞阁 (overlooking pond and rockery mountain)
    zg = arch.add_xumizuo_platform(16.8, 11.2, 0.42, 10.6, 8.6, h=0.82, balustrades=True)
    arch.add_column_grid(16.8, 11.2, zg, 8.2, 5.6, bays=3, col_h=3.20, col_r=0.16)
    arch.add_eave_bracket_band(16.8, 11.2, zg + 3.20, 8.2, 5.6, bays=3)
    arch.add_qing_roof(16.8, 11.2, zg + 3.20, 8.8, 6.2, ridge_h=1.90, tile_mk="roof_gray", trim_mk="glaze_green", skip_ridge=True)
    zg2 = zg + 4.22
    arch.add_box((16.8, 11.2, zg2 + 0.30), (7.4, 4.9, 0.60), "marble_white")
    arch.add_column_grid(16.8, 11.2, zg2 + 0.58, 7.0, 4.5, bays=3, col_h=2.85, col_r=0.14)
    arch.add_eave_bracket_band(16.8, 11.2, zg2 + 3.43, 7.0, 4.5, bays=3)
    arch.add_qing_roof(16.8, 11.2, zg2 + 3.43, 7.8, 5.2, ridge_h=2.35, tile_mk="roof_gray", trim_mk="glaze_green")

    # West waterside wing: 观云榭
    arch.add_courtyard_hall(
        -16.8, -1.0, z0=0.42, bays=3, bay_w=2.9, depth=5.0, col_h=3.05,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True, rot_z=math.pi * 0.5,
    )
    # East study wing: 含芳书屋
    arch.add_courtyard_hall(
        17.2, -1.5, z0=0.42, bays=3, bay_w=2.8, depth=4.8, col_h=2.95,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True, rot_z=math.pi * 0.5,
    )

    # Waterside viewing square pavilion on south bank: 写镜亭
    px, py = -5.6, -10.8
    pz = arch.add_xumizuo_platform(px, py, 0.42, 5.2, 5.2, h=0.52, balustrades=False)
    for sx in (-1.65, 1.65):
        for sy in (-1.65, 1.65):
            arch.add_cylinder((px + sx, py + sy, pz + 1.50), 0.12, 3.0, "timber_red", segments=10)
            arch.add_cylinder((px + sx, py + sy, pz + 0.08), 0.19, 0.16, "marble_white", segments=10)
    arch.add_box((px, py, pz + 2.90), (3.7, 3.7, 0.25), "eave_painted")
    arch.add_pyramid_roof(px, py, pz + 3.00, 4.0, ridge_h=1.95, tile_mk="roof_gray", trim_mk="glaze_green")

    # Zig-zag covered corridors linking Jiangnan garden halls
    arch.add_corridor((-14.2, 6.2), (-14.2, 11.4), z0=0.42, width=2.1, height=2.95)
    arch.add_corridor((-14.2, -8.2), (-14.2, -13.0), z0=0.42, width=2.1, height=2.95)
    arch.add_corridor((-14.2, -13.0), (-8.5, -13.0), z0=0.42, width=2.1, height=2.95)
    arch.add_corridor((6.8, 11.4), (11.6, 11.4), z0=0.42, width=2.1, height=2.95)
    arch.add_corridor((15.0, -8.5), (15.0, -13.2), z0=0.42, width=2.1, height=2.95)
    arch.add_corridor((6.0, -13.2), (15.0, -13.2), z0=0.42, width=2.1, height=2.95)

    # Low stone arch bridge spanning the central pond
    arch.add_marble_bridge(1.5, -1.0, z_water=-0.02, span=14.2, width=2.4, arch_rise=1.15, rot_z=math.pi * 0.5)
    arch.finalize()

    # 3. Signature Zhan Yuan Taihu rockery peaks, lotus pads, weeping willows & pines
    nat = MeshGroup("RY_Landscape", mats)
    rng = random.Random(1767)
    # Layered Taihu rockery clusters along the pond banks so central bridge & water read cleanly
    for rx, ry, rz, rs, sx, sy, sz in [
        (-8.8, 0.2, 0.85, 1.7, 1.35, 1.05, 0.85),
        (-7.6, -3.2, 0.65, 1.35, 1.25, 1.00, 0.72),
        (-19.0, 14.8, 2.15, 2.6, 1.45, 1.15, 0.85),
        (19.2, -13.5, 1.65, 2.2, 1.30, 1.10, 0.88),
        (8.4, -2.2, 0.68, 1.35, 1.35, 0.95, 0.70),
    ]:
        nat.add_sphere((rx, ry, rz), rs, (sx, sy, sz), "rock_taihu", seg=8, ring=6)
        nat.add_sphere((rx + 1.0, ry - 0.6, rz * 0.65), rs * 0.65, (1.15, 1.05, 0.78), "rock_taihu", seg=8, ring=6)

    for _ in range(28):
        lx = rng.uniform(-9.5, 9.5)
        ly = rng.uniform(-6.2, 4.2)
        if abs(lx - 1.5) < 2.2:
            continue
        nat.add_cylinder((lx, ly, -0.07), rng.uniform(0.32, 0.58), 0.04, "willow_leaf", segments=10)

    for wx, wy, wh in [
        (-12.2, 18.2, 6.2), (8.5, 18.2, 6.0), (21.5, 5.2, 6.2),
        (-21.2, -13.2, 5.8), (11.5, -15.8, 5.6), (-18.5, 8.2, 6.0),
    ]:
        add_soft_willow(nat, wx, wy, 0.36, h=wh, r=1.85)

    nat.add_tree_cluster(
        [(-19.5, 19.2, 0.36), (-6.0, 19.5, 0.36), (13.0, 19.2, 0.36), (22.0, -7.8, 0.36), (-22.0, -7.8, 0.36)],
        style="pine", seed=1767,
    )
    nat.add_tree_cluster([(-18.2, -16.8, 0.36), (21.2, 16.5, 0.36), (9.5, 6.8, 0.36)], style="ginkgo", seed=1860)
    nat.finalize()


def main():
    clear_scene()
    tmp_dir = SCRIPT_DIR / "_tmp_plaques"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    plaque_png = generate_plaque_texture(
        tmp_dir / "plaque_ruyuan.png",
        ["園", "如"],
        size=(760, 270),
    )
    mats = build_standard_palette(plaque_path=plaque_png)
    build_scene(mats)
    export_glb(REPO_ROOT / "public" / "models" / "ruyuan.glb")

    if plaque_png.exists():
        plaque_png.unlink()
    if tmp_dir.exists() and not any(tmp_dir.iterdir()):
        tmp_dir.rmdir()

    hero = add_camera("Cam_Hero", (-36.0, -46.0, 22.0), (0.0, 1.0, 2.8), lens=32.0)
    front = add_camera("Cam_Front", (0.0, -98.0, 9.0), (0.0, 1.0, 3.8), ortho_scale=84.0)
    side = add_camera("Cam_Side", (-98.0, 1.0, 9.0), (0.0, 1.0, 3.8), ortho_scale=84.0)
    oblique = add_camera("Cam_Oblique", (-56.0, -60.0, 46.0), (0.0, 1.0, 2.6), ortho_scale=94.0)
    render_standard_views(REPO_ROOT / "public" / "images" / "3d", "ruyuan", hero, front, side, oblique)


if __name__ == "__main__":
    main()
