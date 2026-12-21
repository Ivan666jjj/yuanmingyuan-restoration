#!/usr/bin/env python3
"""
鉴园（jianyuan）Blender 5.3.1 参数化精修重建脚本（替换 Auto-15 低模）。

依据 `sceneEvidence.json` / 《圆明园百景图志》条目摘要：
- 位于如园东北，西临长湖、东倚园墙，乾隆三十二年（1767）建成，略仿扬州趣园；
- 临湖敞宇五间（悬繁体右起「園鑑」匾），园内有乐性斋、师善堂、二层芳晖楼、
  曲廊粉墙、临湖石平台、单孔石拱桥及太湖石假山松柳。

Usage:
  /snap/bin/blender --background --python scripts/3d/jianyuan.py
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
    # 1. Lakeside garden-within-a-garden bordering Changhu lake (south/west) & palace wall (east)
    env = MeshGroup("JY_Site_Lake", mats)
    env.add_box((0.0, 0.0, -0.36), (72.0, 68.0, 0.52), "water_lake")
    env.add_box((3.0, 2.5, 0.06), (44.0, 40.0, 0.72), "grass")
    for cx, cy, sx, sy in [
        (3.0, -17.7, 44.8, 1.0), (3.0, 22.7, 44.8, 1.0),
        (-19.2, 2.5, 1.0, 40.8), (25.2, 2.5, 1.0, 40.8),
    ]:
        env.add_box((cx, cy, 0.10), (sx, sy, 0.76), "stone_bank")
    # Lakeside viewing terrace quay projecting onto south/west lake edge
    env.add_box((-3.0, -13.0, 0.42), (18.0, 9.0, 0.10), "paving_court")
    env.add_box((4.5, 3.0, 0.42), (24.0, 22.0, 0.09), "paving_court")
    # Small outer western abutment receiving arched marble bridge
    env.add_box((-27.8, -5.0, 0.04), (8.0, 14.0, 0.66), "grass")
    env.add_box((-23.6, -5.0, 0.08), (0.8, 14.4, 0.72), "stone_bank")

    # East palace boundary wall & whitewashed north/south garden walls
    env.add_box((23.6, 2.5, 2.15), (0.76, 38.0, 3.45), "wall_palace_red")
    env.add_box((23.6, 2.5, 3.95), (1.16, 38.4, 0.28), "roof_gray")
    env.add_box((4.0, 20.8, 1.95), (39.0, 0.65, 3.05), "wall_white")
    env.add_box((4.0, 20.8, 3.55), (39.4, 1.05, 0.25), "roof_gray")
    env.finalize()

    # 2. Five-bay open lakeside hall (鉴园), 2-story Fanghui Lou, Lexing Zhai & Shishan Tang
    arch = MeshGroup("JY_Architecture", mats)
    # Main 5-bay open hall overlooking the lake
    zm = arch.add_xumizuo_platform(-3.0, -3.2, 0.42, 18.8, 11.4, h=0.90, balustrades=True)
    arch.add_column_grid(-3.0, -3.2, zm, 15.8, 7.2, bays=5, col_h=3.70, col_r=0.17)
    arch.add_eave_bracket_band(-3.0, -3.2, zm + 3.70, 15.8, 7.2, bays=5)
    arch.add_qing_roof(-3.0, -3.2, zm + 3.70, 16.6, 7.8, ridge_h=2.90, tile_mk="roof_gray", trim_mk="glaze_green")
    add_plaque_board("JY_Plaque_Main", (-3.0, -6.98, zm + 2.92), 2.5, 0.74, mats, mat_key="plaque_main")

    # 2-story Fanghui Lou (芳晖楼) at northeast corner
    zf = arch.add_xumizuo_platform(13.8, 11.2, 0.42, 11.2, 8.6, h=0.84, balustrades=True)
    arch.add_column_grid(13.8, 11.2, zf, 8.8, 5.8, bays=3, col_h=3.20, col_r=0.16)
    arch.add_eave_bracket_band(13.8, 11.2, zf + 3.20, 8.8, 5.8, bays=3)
    arch.add_qing_roof(13.8, 11.2, zf + 3.20, 9.6, 6.4, ridge_h=1.90, tile_mk="roof_gray", trim_mk="glaze_green", skip_ridge=True)
    zf2 = zf + 4.25
    arch.add_box((13.8, 11.2, zf2 + 0.30), (8.0, 5.0, 0.60), "marble_white")
    arch.add_column_grid(13.8, 11.2, zf2 + 0.58, 7.4, 4.6, bays=3, col_h=2.90, col_r=0.14)
    arch.add_eave_bracket_band(13.8, 11.2, zf2 + 3.48, 7.4, 4.6, bays=3)
    arch.add_qing_roof(13.8, 11.2, zf2 + 3.48, 8.2, 5.4, ridge_h=2.45, tile_mk="roof_gray", trim_mk="glaze_green")

    # Inner courtyard halls: 乐性斋 & 师善堂
    arch.add_courtyard_hall(
        -5.8, 12.6, z0=0.42, bays=5, bay_w=2.8, depth=5.4, col_h=3.20,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True,
    )
    arch.add_courtyard_hall(
        14.2, -5.8, z0=0.42, bays=3, bay_w=2.9, depth=5.0, col_h=3.05,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True, rot_z=math.pi * 0.5,
    )
    # Linking covered corridors & corner square pavilion
    arch.add_corridor((4.8, -3.2), (10.8, -3.2), z0=0.42, width=2.1, height=3.0)
    arch.add_corridor((10.8, -1.0), (10.8, 6.2), z0=0.42, width=2.1, height=3.0)
    arch.add_corridor((-12.5, 1.5), (-12.5, 10.0), z0=0.42, width=2.1, height=3.0)

    px, py = -12.8, -12.2
    pz = arch.add_xumizuo_platform(px, py, 0.42, 5.2, 5.2, h=0.52, balustrades=False)
    for sx in (-1.65, 1.65):
        for sy in (-1.65, 1.65):
            arch.add_cylinder((px + sx, py + sy, pz + 1.50), 0.12, 3.0, "timber_red", segments=10)
            arch.add_cylinder((px + sx, py + sy, pz + 0.08), 0.20, 0.16, "marble_white", segments=10)
    arch.add_box((px, py, pz + 2.90), (3.7, 3.7, 0.25), "eave_painted")
    arch.add_pyramid_roof(px, py, pz + 3.02, 4.0, ridge_h=1.95, tile_mk="roof_gray", trim_mk="glaze_green")

    # Western arched marble bridge across Changhu inlet
    arch.add_marble_bridge(-21.4, -5.0, z_water=-0.02, span=7.4, width=2.8, arch_rise=1.10, rot_z=0.0)
    arch.finalize()

    # 3. Taihu rockeries, lotus pads, weeping willows & pines
    nat = MeshGroup("JY_Landscape", mats)
    rng = random.Random(1767)
    for rx, ry, rs in [(-15.5, 16.5, 2.2), (6.5, 15.8, 1.8), (19.5, -14.0, 1.9)]:
        nat.add_sphere((rx, ry, 0.4 + 0.80 * rs), 1.15 * rs, (1.38, 1.12, 0.86), "rock_taihu", seg=8, ring=6)
    for _ in range(36):
        lx = rng.uniform(-32.0, -21.5) if rng.random() < 0.55 else rng.uniform(-16.0, 20.0)
        ly = rng.uniform(-20.0, 16.0) if lx < -21.0 else rng.uniform(-29.0, -19.5)
        nat.add_cylinder((lx, ly, -0.07), rng.uniform(0.36, 0.65), 0.04, "willow_leaf", segments=10)
    for wx, wy, wh in [
        (-16.2, 4.2, 6.2), (18.8, 2.5, 6.0), (10.5, -15.5, 5.8), (-16.8, -15.8, 5.8),
    ]:
        add_soft_willow(nat, wx, wy, 0.36, h=wh, r=1.85)
    nat.add_tree_cluster([(-12.5, 18.0, 0.36), (3.5, 18.2, 0.36), (19.2, 16.5, 0.36)], style="pine", seed=1767)
    nat.add_tree_cluster([(6.8, -15.2, 0.36), (-14.5, 11.2, 0.36)], style="ginkgo", seed=1860)
    nat.finalize()


def main():
    clear_scene()
    tmp_dir = SCRIPT_DIR / "_tmp_plaques"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    plaque_png = generate_plaque_texture(
        tmp_dir / "plaque_jianyuan.png",
        ["園", "鑑"],
        size=(760, 270),
    )
    mats = build_standard_palette(plaque_path=plaque_png)
    build_scene(mats)
    export_glb(REPO_ROOT / "public" / "models" / "jianyuan.glb")

    if plaque_png.exists():
        plaque_png.unlink()
    if tmp_dir.exists() and not any(tmp_dir.iterdir()):
        tmp_dir.rmdir()

    hero = add_camera("Cam_Hero", (-34.0, -48.0, 22.0), (1.0, 1.5, 3.0), lens=32.0)
    front = add_camera("Cam_Front", (1.0, -98.0, 9.0), (1.0, 1.5, 3.8), ortho_scale=88.0)
    side = add_camera("Cam_Side", (-98.0, 1.5, 9.0), (1.0, 1.5, 3.8), ortho_scale=88.0)
    oblique = add_camera("Cam_Oblique", (-56.0, -62.0, 48.0), (1.0, 1.5, 2.8), ortho_scale=96.0)
    render_standard_views(REPO_ROOT / "public" / "images" / "3d", "jianyuan", hero, front, side, oblique)


if __name__ == "__main__":
    main()
