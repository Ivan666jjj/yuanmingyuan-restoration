#!/usr/bin/env python3
"""
春泽斋（chunzezhai）Blender 5.3.1 参数化精修重建脚本（替换 Auto-15 低模）。

依据《圆明园百景图志》（第 452–455 页）与仓库 `sceneEvidence.json`：
- 位于展诗应律紧西侧，北临后湖、南俯清池；
- 西侧主院正殿面阔七间，接三间前抱厦、五间后抱厦，外檐悬「春泽斋」匾（繁体右起「齋澤春」）；
- 配水心榭、四方亭、六方亭、十字亭意象与游廊院落、荷池驳岸、垂柳古松。

Usage:
  /snap/bin/blender --background --python scripts/3d/chunzezhai.py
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


def add_hex_pavilion(arch, cx, cy, z0, radius=2.6, col_h=3.0):
    arch.add_cylinder((cx, cy, z0 + 0.28), radius + 0.9, 0.56, "marble_white", segments=6)
    pz = z0 + 0.56
    for k in range(6):
        ang = k * math.pi / 3.0
        px, py = cx + math.cos(ang) * radius, cy + math.sin(ang) * radius
        arch.add_cylinder((px, py, pz + col_h * 0.5), 0.12, col_h, "timber_red", segments=8)
        arch.add_cylinder((px, py, pz + 0.08), 0.19, 0.16, "marble_white", segments=8)
    arch.add_cylinder((cx, cy, pz + col_h - 0.10), radius + 0.35, 0.26, "eave_painted", segments=6)
    arch.add_cone((cx, cy, pz + col_h + 1.15), radius + 1.05, 0.12, 2.35, "roof_gray", segments=6)
    arch.add_sphere((cx, cy, pz + col_h + 2.45), 0.18, (1.0, 1.0, 1.2), "bronze_gold", seg=8, ring=6)


def build_scene(mats):
    # 1. Main island between north rear lake & south clear pond
    env = MeshGroup("CZZ_Terrain_Water", mats)
    env.add_box((0.0, 0.0, -0.36), (92.0, 78.0, 0.52), "water_lake")
    # Main east-west peninsula terrace (z_top = 0.44)
    env.add_box((0.0, 2.0, 0.06), (60.0, 32.0, 0.76), "grass")
    env.add_box((0.0, -14.2, 0.09), (60.8, 0.9, 0.80), "stone_bank")
    env.add_box((0.0, 18.2, 0.09), (60.8, 0.9, 0.80), "stone_bank")
    env.add_box((-30.2, 2.0, 0.09), (0.9, 32.8, 0.80), "stone_bank")
    env.add_box((30.2, 2.0, 0.09), (0.9, 32.8, 0.80), "stone_bank")
    # Paved main court
    env.add_box((-8.0, 2.0, 0.46), (29.0, 20.0, 0.08), "paving_court")
    # South garden bank across clear pond
    env.add_box((12.0, -28.0, 0.06), (34.0, 10.0, 0.74), "grass")
    env.add_box((12.0, -22.8, 0.09), (34.6, 0.85, 0.78), "stone_bank")
    # Low whitewashed courtyard walls on north & west sides of main hall
    env.add_box((-23.5, 11.5, 1.85), (10.5, 0.58, 2.8), "wall_white")
    env.add_box((-23.5, 11.5, 3.32), (10.9, 0.95, 0.22), "roof_gray")
    env.add_box((-25.5, 1.5, 1.85), (0.58, 20.0, 2.8), "wall_white")
    env.add_box((-25.5, 1.5, 3.32), (0.95, 20.4, 0.22), "roof_gray")
    env.finalize()

    # 2. Seven-bay main hall (春泽斋) with 3-bay front & 5-bay rear porches + east waterside pavilions
    arch = MeshGroup("CZZ_Architecture", mats)
    z0 = 0.46
    zm = arch.add_xumizuo_platform(-8.0, 2.5, z0, 25.0, 14.5, h=0.92, balustrades=True)
    # 7-bay main hall
    arch.add_column_grid(-8.0, 2.5, zm, 21.8, 8.2, bays=7, col_h=3.85, col_r=0.17)
    arch.add_eave_bracket_band(-8.0, 2.5, zm + 3.85, 21.8, 8.2, bays=7)
    arch.add_qing_roof(-8.0, 2.5, zm + 3.85, 22.8, 9.0, ridge_h=3.15, tile_mk="roof_gray", trim_mk="glaze_green")
    # 3-bay front porch (抱厦)
    arch.add_column_grid(-8.0, -3.5, zm, 9.6, 3.8, bays=3, col_h=3.25, col_r=0.15)
    arch.add_eave_bracket_band(-8.0, -3.5, zm + 3.25, 9.6, 3.8, bays=3)
    arch.add_qing_roof(-8.0, -3.5, zm + 3.25, 10.4, 4.4, ridge_h=2.05, tile_mk="roof_gray", trim_mk="glaze_green", rolled=True)
    # Plaque「齋澤春」on front porch eave
    add_plaque_board("CZZ_Plaque_Main", (-8.0, -5.65, zm + 2.65), 3.1, 0.80, mats, mat_key="plaque_main")
    # 5-bay rear porch facing north rear lake
    arch.add_column_grid(-8.0, 8.6, zm, 15.6, 4.0, bays=5, col_h=3.25, col_r=0.15)
    arch.add_eave_bracket_band(-8.0, 8.6, zm + 3.25, 15.6, 4.0, bays=5)
    arch.add_qing_roof(-8.0, 8.6, zm + 3.25, 16.4, 4.6, ridge_h=2.10, tile_mk="roof_gray", trim_mk="glaze_green", rolled=True)

    # Side wing corridors & waterside Shuixin Xie (水心榭) on the east
    arch.add_corridor((3.5, 2.5), (12.0, 2.5), z0=z0, width=2.2, height=3.0)
    arch.add_corridor((12.0, 2.5), (12.0, -7.8), z0=z0, width=2.2, height=3.0)
    arch.add_courtyard_hall(
        14.8, -8.5, z0=z0, bays=3, bay_w=3.0, depth=5.2, col_h=3.20,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True,
    )
    # West square pavilion overlooking south clear pond
    px, py = -20.5, -9.2
    pz = arch.add_xumizuo_platform(px, py, z0, 5.6, 5.6, h=0.56, balustrades=False)
    for sx in (-1.8, 1.8):
        for sy in (-1.8, 1.8):
            arch.add_cylinder((px + sx, py + sy, pz + 1.50), 0.13, 3.0, "timber_red", segments=10)
    arch.add_box((px, py, pz + 2.95), (4.0, 4.0, 0.26), "eave_painted")
    arch.add_pyramid_roof(px, py, pz + 3.07, 4.3, ridge_h=2.05, tile_mk="roof_gray", trim_mk="glaze_green")
    arch.add_corridor((-20.5, -6.2), (-20.5, 2.5), z0=z0, width=2.1, height=3.0)

    # East hexagonal pavilion (六方亭) near lake edge
    add_hex_pavilion(arch, 22.8, 5.5, z0, radius=2.5, col_h=3.0)
    arch.add_corridor((12.0, 2.5), (19.6, 5.0), z0=z0, width=2.0, height=2.95)

    # Rear east courtyard annex (畅惠轩示意)
    arch.add_courtyard_hall(
        13.5, 11.2, z0=z0, bays=3, bay_w=2.9, depth=4.8, col_h=3.15,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True,
    )
    # Single-arch white-marble bridge connecting south bank
    arch.add_marble_bridge(14.8, -18.6, z_water=-0.02, span=8.4, width=3.0, arch_rise=1.25, rot_z=math.pi * 0.5)
    arch.finalize()

    # 3. Rockeries, lotus pads, weeping willows & pines (all trees strictly on solid land)
    nat = MeshGroup("CZZ_Landscape", mats)
    rng = random.Random(1801)
    for rx, ry, rs in [(-24.0, 12.2, 2.2), (24.5, 12.8, 2.3), (24.5, -9.8, 2.0), (-12.5, -11.5, 1.5)]:
        nat.add_sphere((rx, ry, z0 + 0.65 * rs), 1.08 * rs, (1.38, 1.12, 0.85), "rock_taihu", seg=8, ring=6)
    for _ in range(56):
        lx = rng.uniform(-38.0, 38.0)
        ly = rng.uniform(-21.5, -15.6) if rng.random() < 0.72 else rng.uniform(19.8, 28.5)
        if abs(lx - 14.8) < 3.0 and -22.5 < ly < -14.0:
            continue
        nat.add_cylinder((lx, ly, -0.07), rng.uniform(0.38, 0.72), 0.04, "willow_leaf", segments=10)
    for wx, wy, wh in [
        (-26.8, -11.0, 6.4), (27.0, -11.0, 6.3), (-27.0, 13.5, 6.2),
        (27.0, 13.5, 6.2), (3.0, -25.8, 5.9), (25.0, -25.8, 6.0),
    ]:
        add_soft_willow(nat, wx, wy, 0.42, h=wh, r=1.95)
    nat.add_tree_cluster(
        [(-21.5, 14.2, 0.42), (-2.0, 14.8, 0.42), (7.5, 14.5, 0.42), (21.5, 14.5, 0.42)],
        style="pine", seed=1801,
    )
    nat.add_tree_cluster([(-15.5, -11.2, 0.42), (4.5, -11.2, 0.42)], style="ginkgo", seed=1860)
    nat.finalize()


def main():
    clear_scene()
    tmp_dir = SCRIPT_DIR / "_tmp_plaques"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    plaque_png = generate_plaque_texture(
        tmp_dir / "plaque_chunzezhai.png",
        ["齋", "澤", "春"],
        size=(960, 270),
    )
    mats = build_standard_palette(plaque_path=plaque_png)
    build_scene(mats)
    export_glb(REPO_ROOT / "public" / "models" / "chunzezhai.glb")

    if plaque_png.exists():
        plaque_png.unlink()
    if tmp_dir.exists() and not any(tmp_dir.iterdir()):
        tmp_dir.rmdir()

    hero = add_camera("Cam_Hero", (-42.0, -52.0, 22.0), (0.0, 0.0, 3.2), lens=30.0)
    front = add_camera("Cam_Front", (0.0, -112.0, 10.0), (0.0, 0.0, 4.0), ortho_scale=96.0)
    side = add_camera("Cam_Side", (-112.0, 0.0, 10.0), (0.0, 0.0, 4.0), ortho_scale=96.0)
    oblique = add_camera("Cam_Oblique", (-64.0, -68.0, 52.0), (0.0, 0.0, 3.0), ortho_scale=106.0)
    render_standard_views(REPO_ROOT / "public" / "images" / "3d", "chunzezhai", hero, front, side, oblique)


if __name__ == "__main__":
    main()
