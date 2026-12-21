#!/usr/bin/env python3
"""
转香帆（zhuanxiangfan，一作转湘帆）Blender 5.3.1 参数化精修重建脚本（替换 Auto-15 低模）。

依据 `sceneEvidence.json` / 《圆明园百景图志》条目摘要：
- 位于长春园泽兰堂东侧高台地上，前俯巨湖，直北即为西洋楼线法山；
- 乾隆十二年（1747）基本建成，主殿挂乾隆御笔「平畴交远风」匾（繁体右起「風遠交疇平」）；
- 含高台三间歇山顶殿宇、临湖轩榭、角隅方亭、回廊粉墙、石阶码头及垂柳古松。

Usage:
  /snap/bin/blender --background --python scripts/3d/zhuanxiangfan.py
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
    # 1. Elevated brick-stone terrace overlooking expansive lake & stepped quay
    env = MeshGroup("ZXF_Terrace_Lake", mats)
    env.add_box((0.0, 0.0, -0.36), (72.0, 68.0, 0.52), "water_lake")
    # High terrace plateau (z_top = 1.65)
    env.add_box((0.0, -2.5, 0.55), (38.0, 28.0, 2.20), "stone_bank")
    env.add_box((0.0, -2.5, 1.66), (36.8, 26.8, 0.08), "grass")
    env.add_box((0.0, -1.5, 1.72), (24.0, 16.0, 0.08), "paving_court")
    # Low perimeter retaining coping along terrace edge
    for cx, cy, sx, sy in [
        (0.0, -16.2, 37.6, 0.8), (0.0, 11.2, 37.6, 0.8),
        (-18.6, -2.5, 0.8, 27.6), (18.6, -2.5, 0.8, 27.6),
    ]:
        env.add_box((cx, cy, 1.88), (sx, sy, 0.42), "marble_white")
    # Stepped stone stair descending to the north/front lakeside quay
    for i in range(6):
        sy = -16.5 - i * 0.72
        sz = 1.65 - i * 0.28
        env.add_box((0.0, sy, sz * 0.5), (5.2, 0.82, max(0.25, sz)), "marble_white")
    # Whitewashed low enclosing garden walls on east & west rear
    env.add_box((-14.2, 7.5, 3.05), (9.0, 0.62, 2.65), "wall_white")
    env.add_box((-14.2, 7.5, 4.45), (9.4, 1.0, 0.24), "roof_gray")
    env.add_box((14.2, 7.5, 3.05), (9.0, 0.62, 2.65), "wall_white")
    env.add_box((14.2, 7.5, 4.45), (9.4, 1.0, 0.24), "roof_gray")
    env.finalize()

    # 2. Main 3-bay xieshan hall, waterside veranda wing, corner square pavilion & corridors
    arch = MeshGroup("ZXF_Architecture", mats)
    z_ter = 1.72
    zm = arch.add_xumizuo_platform(-1.5, 1.8, z_ter, 14.8, 10.2, h=0.86, balustrades=True)
    arch.add_column_grid(-1.5, 1.8, zm, 11.8, 6.4, bays=3, col_h=3.65, col_r=0.17)
    arch.add_eave_bracket_band(-1.5, 1.8, zm + 3.65, 11.8, 6.4, bays=3)
    arch.add_qing_roof(-1.5, 1.8, zm + 3.65, 12.6, 7.0, ridge_h=2.85, tile_mk="roof_gray", trim_mk="glaze_green")
    # Plaque「風遠交疇平」
    add_plaque_board("ZXF_Plaque_Main", (-1.5, -1.62, zm + 2.86), 3.4, 0.78, mats, mat_key="plaque_main")

    # Waterside viewing wing on east terrace
    arch.add_courtyard_hall(
        11.2, -3.5, z0=z_ter, bays=3, bay_w=2.7, depth=4.8, col_h=3.05,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True, rot_z=math.pi * 0.5,
    )
    # West corner square pyramid pavilion overlooking the lake
    px, py = -12.6, -9.2
    pz = arch.add_xumizuo_platform(px, py, z_ter, 5.4, 5.4, h=0.56, balustrades=False)
    for sx in (-1.75, 1.75):
        for sy in (-1.75, 1.75):
            arch.add_cylinder((px + sx, py + sy, pz + 1.55), 0.13, 3.1, "timber_red", segments=10)
            arch.add_cylinder((px + sx, py + sy, pz + 0.08), 0.21, 0.16, "marble_white", segments=10)
    arch.add_box((px, py, pz + 3.00), (3.9, 3.9, 0.26), "eave_painted")
    arch.add_pyramid_roof(px, py, pz + 3.12, 4.2, ridge_h=2.10, tile_mk="roof_gray", trim_mk="glaze_green")

    # Covered corridors linking main hall to square pavilion & east wing
    arch.add_corridor((-12.6, -5.8), (-12.6, 1.8), z0=z_ter, width=2.0, height=2.95)
    arch.add_corridor((-12.0, 1.8), (-8.8, 1.8), z0=z_ter, width=2.0, height=2.95)
    arch.add_corridor((5.4, 1.8), (11.2, 1.8), z0=z_ter, width=2.0, height=2.95)
    arch.finalize()

    # 3. Lakeside lotus pads, rockeries, weeping willows & pines
    nat = MeshGroup("ZXF_Landscape", mats)
    rng = random.Random(1747)
    for rx, ry, rs in [(-15.5, 8.8, 2.0), (15.5, 8.8, 1.9), (14.5, -13.0, 1.5)]:
        nat.add_sphere((rx, ry, z_ter + 0.65 * rs), 1.05 * rs, (1.35, 1.1, 0.82), "rock_taihu", seg=8, ring=6)
    for _ in range(38):
        lx = rng.uniform(-30.0, 30.0)
        ly = rng.uniform(-28.0, -18.5) if rng.random() < 0.65 else rng.uniform(14.0, 26.0)
        nat.add_cylinder((lx, ly, -0.07), rng.uniform(0.36, 0.68), 0.04, "willow_leaf", segments=10)
    for wx, wy, wh in [(-17.0, -14.2, 6.2), (17.0, -14.2, 6.0), (-16.5, 4.8, 6.2), (16.5, 4.8, 6.0)]:
        add_soft_willow(nat, wx, wy, z_ter, h=wh, r=1.85)
    nat.add_tree_cluster([(-10.5, 9.2, z_ter), (0.0, 9.8, z_ter), (10.5, 9.2, z_ter)], style="pine", seed=1747)
    nat.add_tree_cluster([(-8.5, -13.5, z_ter), (9.2, -13.5, z_ter)], style="ginkgo", seed=1860)
    nat.finalize()


def main():
    clear_scene()
    tmp_dir = SCRIPT_DIR / "_tmp_plaques"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    plaque_png = generate_plaque_texture(
        tmp_dir / "plaque_zhuanxiangfan.png",
        ["風", "遠", "交", "疇", "平"],
        size=(1080, 270),
    )
    mats = build_standard_palette(plaque_path=plaque_png)
    build_scene(mats)
    export_glb(REPO_ROOT / "public" / "models" / "zhuanxiangfan.glb")

    if plaque_png.exists():
        plaque_png.unlink()
    if tmp_dir.exists() and not any(tmp_dir.iterdir()):
        tmp_dir.rmdir()

    hero = add_camera("Cam_Hero", (-28.0, -40.0, 17.5), (0.0, -1.5, 3.6), lens=32.0)
    front = add_camera("Cam_Front", (0.0, -88.0, 8.5), (0.0, -1.5, 4.2), ortho_scale=72.0)
    side = add_camera("Cam_Side", (-88.0, -1.5, 8.5), (0.0, -1.5, 4.2), ortho_scale=72.0)
    oblique = add_camera("Cam_Oblique", (-48.0, -52.0, 42.0), (0.0, -1.5, 3.0), ortho_scale=84.0)
    render_standard_views(REPO_ROOT / "public" / "images" / "3d", "zhuanxiangfan", hero, front, side, oblique)


if __name__ == "__main__":
    main()
