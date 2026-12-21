#!/usr/bin/env python3
"""
映清斋（yingqingzhai）Blender 5.3.1 参数化精修重建脚本（替换 Auto-15 低模）。

依据 `sceneEvidence.json` / 《圆明园百景图志》条目摘要：
- 位于长春园玉玲珑馆之南，乾隆三十一年（1766）新添建，三面临池；
- 主建筑为面阔九间书斋（悬繁体右起「齋清映」匾），左右弓形游廊面水，
  配临池重檐四方亭（昭旷亭）、二层晴望楼、益思堂与跨池单孔石拱桥。

Usage:
  /snap/bin/blender --background --python scripts/3d/yingqingzhai.py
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
    # 1. Three-sided water-surrounded peninsula overlooking southern lotus lake
    env = MeshGroup("YQZ_Peninsula_Lake", mats)
    env.add_box((0.0, 0.0, -0.36), (76.0, 72.0, 0.52), "water_lake")
    env.add_box((0.0, 4.0, 0.06), (48.0, 36.0, 0.72), "grass")
    for cx, cy, sx, sy in [
        (0.0, -14.2, 48.8, 1.0), (0.0, 22.2, 48.8, 1.0),
        (-24.2, 4.0, 1.0, 36.8), (24.2, 4.0, 1.0, 36.8),
    ]:
        env.add_box((cx, cy, 0.10), (sx, sy, 0.76), "stone_bank")
    env.add_box((0.0, 1.0, 0.42), (32.0, 22.0, 0.09), "paving_court")
    # Small foreground south shore landing for the stone arch bridge
    env.add_box((0.0, -25.8, 0.04), (24.0, 8.5, 0.66), "grass")
    env.add_box((0.0, -21.4, 0.08), (24.4, 0.8, 0.72), "stone_bank")
    env.finalize()

    # 2. Nine-bay study hall, bow corridors, Zhaokuang double-eave square pavilion & Qingwang Lou
    arch = MeshGroup("YQZ_Architecture", mats)

    # Main 9-bay scholar study hall: 映清斋
    zm = arch.add_xumizuo_platform(0.0, 3.8, 0.42, 27.6, 10.6, h=0.92, balustrades=True)
    arch.add_column_grid(0.0, 3.8, zm, 24.2, 6.6, bays=9, col_h=3.65, col_r=0.17)
    arch.add_eave_bracket_band(0.0, 3.8, zm + 3.65, 24.2, 6.6, bays=9)
    arch.add_qing_roof(0.0, 3.8, zm + 3.65, 25.0, 7.2, ridge_h=2.85, tile_mk="roof_gray", trim_mk="glaze_green", rolled=True)
    add_plaque_board("YQZ_Plaque_Main", (0.0, 0.25, zm + 2.86), 3.1, 0.82, mats, mat_key="plaque_main")

    # Bow-shaped waterside galleries sweeping south along west & east edges of the pond
    arch.add_corridor((-12.2, 3.8), (-15.5, -5.2), z0=0.42, width=2.2, height=3.0)
    arch.add_corridor((-15.5, -5.2), (-9.8, -10.8), z0=0.42, width=2.2, height=3.0)
    arch.add_corridor((12.2, 3.8), (15.5, -5.2), z0=0.42, width=2.2, height=3.0)
    arch.add_corridor((15.5, -5.2), (9.8, -10.8), z0=0.42, width=2.2, height=3.0)

    # Double-eave lakeside square pavilion: 昭旷亭 (west foreground projecting toward water)
    px, py = -8.6, -11.4
    pz = arch.add_xumizuo_platform(px, py, 0.42, 6.0, 6.0, h=0.65, balustrades=False)
    for sx in (-1.95, 1.95):
        for sy in (-1.95, 1.95):
            arch.add_cylinder((px + sx, py + sy, pz + 1.60), 0.14, 3.2, "timber_red", segments=10)
            arch.add_cylinder((px + sx, py + sy, pz + 0.08), 0.22, 0.16, "marble_white", segments=10)
    arch.add_box((px, py, pz + 3.05), (4.3, 4.3, 0.26), "eave_painted")
    arch.add_pyramid_roof(px, py, pz + 3.18, 4.6, ridge_h=1.30, tile_mk="roof_gray", trim_mk="glaze_green")
    arch.add_pyramid_roof(px, py, pz + 4.35, 2.8, ridge_h=1.78, tile_mk="roof_gray", trim_mk="glaze_green")

    # 2-story rear tower: 晴望楼 (northeast backing the study hall)
    zq = arch.add_xumizuo_platform(12.2, 14.5, 0.42, 11.4, 8.6, h=0.84, balustrades=True)
    arch.add_column_grid(12.2, 14.5, zq, 9.0, 5.8, bays=3, col_h=3.20, col_r=0.16)
    arch.add_eave_bracket_band(12.2, 14.5, zq + 3.20, 9.0, 5.8, bays=3)
    arch.add_qing_roof(12.2, 14.5, zq + 3.20, 9.8, 6.4, ridge_h=1.90, tile_mk="roof_gray", trim_mk="glaze_green", skip_ridge=True)
    zq2 = zq + 4.25
    arch.add_box((12.2, 14.5, zq2 + 0.30), (8.2, 5.2, 0.60), "marble_white")
    arch.add_column_grid(12.2, 14.5, zq2 + 0.58, 7.6, 4.8, bays=3, col_h=2.90, col_r=0.14)
    arch.add_eave_bracket_band(12.2, 14.5, zq2 + 3.48, 7.6, 4.8, bays=3)
    arch.add_qing_roof(12.2, 14.5, zq2 + 3.48, 8.4, 5.6, ridge_h=2.45, tile_mk="roof_gray", trim_mk="glaze_green")

    # Rear west side hall: 益思堂
    arch.add_courtyard_hall(
        -10.2, 14.8, z0=0.42, bays=5, bay_w=2.8, depth=5.4, col_h=3.20,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True,
    )
    # Single-arch white-marble bridge spanning the southern channel
    arch.add_marble_bridge(0.0, -17.8, z_water=-0.02, span=7.8, width=3.0, arch_rise=1.18, rot_z=math.pi * 0.5)
    arch.finalize()

    # 3. Rockeries, lotus pads, weeping willows & pines
    nat = MeshGroup("YQZ_Landscape", mats)
    rng = random.Random(1766)
    for rx, ry, rs in [(-20.2, 14.0, 2.2), (20.2, 12.2, 2.0), (19.5, -10.5, 1.7)]:
        nat.add_sphere((rx, ry, 0.4 + 0.80 * rs), 1.15 * rs, (1.38, 1.12, 0.86), "rock_taihu", seg=8, ring=6)
    for _ in range(44):
        lx = rng.uniform(-32.0, 32.0)
        ly = rng.uniform(-20.5, -15.5) if rng.random() < 0.7 else rng.uniform(-12.0, 12.0)
        if abs(lx) < 2.8 and -21.0 < ly < -14.0:
            continue
        if abs(lx) < 24.5 and ly > -14.5:
            continue
        nat.add_cylinder((lx, ly, -0.07), rng.uniform(0.36, 0.66), 0.04, "willow_leaf", segments=10)
    for wx, wy, wh in [
        (-20.5, -4.5, 6.2), (20.5, -4.5, 6.2), (-17.5, -12.8, 5.8),
        (17.5, -12.8, 5.8), (-20.8, 6.5, 6.4), (20.8, 6.5, 6.4),
    ]:
        add_soft_willow(nat, wx, wy, 0.36, h=wh, r=1.9)
    nat.add_tree_cluster([(-16.0, 20.0, 0.36), (-1.5, 20.2, 0.36), (17.5, 19.5, 0.36)], style="pine", seed=1766)
    nat.add_tree_cluster([(8.5, -12.2, 0.38), (-19.0, 18.5, 0.36)], style="ginkgo", seed=1860)
    nat.finalize()


def main():
    clear_scene()
    tmp_dir = SCRIPT_DIR / "_tmp_plaques"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    plaque_png = generate_plaque_texture(
        tmp_dir / "plaque_yingqingzhai.png",
        ["齋", "清", "映"],
        size=(840, 270),
    )
    mats = build_standard_palette(plaque_path=plaque_png)
    build_scene(mats)
    export_glb(REPO_ROOT / "public" / "models" / "yingqingzhai.glb")

    if plaque_png.exists():
        plaque_png.unlink()
    if tmp_dir.exists() and not any(tmp_dir.iterdir()):
        tmp_dir.rmdir()

    hero = add_camera("Cam_Hero", (-34.0, -48.0, 21.0), (0.0, 1.5, 3.0), lens=32.0)
    front = add_camera("Cam_Front", (0.0, -100.0, 9.0), (0.0, 1.5, 3.8), ortho_scale=88.0)
    side = add_camera("Cam_Side", (-100.0, 1.5, 9.0), (0.0, 1.5, 3.8), ortho_scale=88.0)
    oblique = add_camera("Cam_Oblique", (-56.0, -62.0, 48.0), (0.0, 1.5, 2.8), ortho_scale=96.0)
    render_standard_views(REPO_ROOT / "public" / "images" / "3d", "yingqingzhai", hero, front, side, oblique)


if __name__ == "__main__":
    main()
