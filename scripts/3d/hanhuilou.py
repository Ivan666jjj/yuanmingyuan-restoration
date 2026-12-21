#!/usr/bin/env python3
"""
含晖楼（hanhuilou）Blender 5.3.1 参数化重建脚本（绮春园西路 108 景）。

依据两份新核实档案史料重构：
- 同治十三年（1874）样式雷《圆明三园河道地盘全图》（故宫博物院刊第 96 页考释）：
  「湖北过桥为撒马道，又北为含晖楼，再北延英论道，其西为西爽村门，东为清夏斋」。
- 《圆明园大宫门区历史文脉调查研究》（2017，pp. 161–163 / 图 6-5）：
  - 主体含晖楼坐北朝南，上下各七间重檐歇山顶（檐下悬繁体右起「樓暉含」匾）；
  - 楼前设宽阔月台及撒马道/射圃（嘉庆、道光、咸丰三朝骑射与元宵观灯之地）；
  - 后院设东、西配殿各五间（卷棚顶）；
  - 四周设围墙，东门为「环翠门」，南门为城关一座（北面石匾「排青幌」、南面石匾「护松扉」，皆嘉庆御书）；
  - 城关南经单孔石桥跨越清池，池岸疏柳垂影。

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
    make_image_mat,
    render_standard_views,
)


def add_plaque_board(name, center, width, height, mats, mat_key="plaque_main", facing="-Y"):
    """Mount a framed plaque facing either south (-Y) or north (+Y)."""
    cx, cy, cz = center
    hw, hh = width * 0.5, height * 0.5
    thick = 0.08
    frame = MeshGroup(f"{name}_Frame", mats)
    frame.add_box((cx, cy, cz), (width + 0.16, thick, height + 0.14), "bronze_gold")
    frame.finalize()

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    if facing == "-Y":
        y_front = -thick * 0.5 - 0.014
        v0 = bm.verts.new(Vector((cx - hw, cy + y_front, cz - hh)))
        v1 = bm.verts.new(Vector((cx + hw, cy + y_front, cz - hh)))
        v2 = bm.verts.new(Vector((cx + hw, cy + y_front, cz + hh)))
        v3 = bm.verts.new(Vector((cx - hw, cy + y_front, cz + hh)))
    else:
        y_front = thick * 0.5 + 0.014
        v0 = bm.verts.new(Vector((cx + hw, cy + y_front, cz - hh)))
        v1 = bm.verts.new(Vector((cx - hw, cy + y_front, cz - hh)))
        v2 = bm.verts.new(Vector((cx - hw, cy + y_front, cz + hh)))
        v3 = bm.verts.new(Vector((cx + hw, cy + y_front, cz + hh)))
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


def add_soft_willow(grp, x, y, z0, h=6.4, r=1.85):
    grp.add_cylinder((x, y, z0 + h * 0.28), 0.16, h * 0.56, "bark_brown", segments=7)
    grp.add_sphere((x, y, z0 + h * 0.72), r * 0.88, (1.10, 1.02, 0.72), "willow_leaf", seg=10, ring=7)
    for k in range(5):
        ang = k * (math.pi * 2.0 / 5.0) + 0.35
        grp.add_sphere(
            (x + math.cos(ang) * r * 0.54, y + math.sin(ang) * r * 0.54, z0 + h * 0.62),
            r * 0.48, (0.94, 0.94, 0.85), "willow_leaf", seg=8, ring=6,
        )


def add_wall_segment(grp, p0, p1, z0=0.44, h=2.85, thick=0.62):
    dx = p1[0] - p0[0]
    dy = p1[1] - p0[1]
    length = math.hypot(dx, dy)
    if length < 0.2:
        return
    ang = math.atan2(dy, dx)
    cx = (p0[0] + p1[0]) * 0.5
    cy = (p0[1] + p1[1]) * 0.5
    grp.add_box((cx, cy, z0 + h * 0.5), (length, thick, h), "wall_white", rot_z=ang)
    grp.add_box((cx, cy, z0 + h + 0.12), (length + 0.2, thick + 0.34, 0.26), "roof_gray", rot_z=ang)


def build_scene(mats):
    z0 = 0.44

    # 1. Main walled precinct, open front archery ground (撒马道), rear courtyard & south pond
    env = MeshGroup("HHL_Terrain_Water", mats)
    env.add_box((0.0, 0.0, -0.36), (104.0, 100.0, 0.52), "water_lake")

    # Main compound land (x in [-30, 30], y in [-12.6, 32.0], top z = 0.44)
    env.add_box((0.0, 9.7, 0.06), (60.0, 44.6, 0.76), "grass")
    env.add_box((0.0, -12.75, 0.09), (60.8, 0.9, 0.80), "stone_bank")
    env.add_box((0.0, 32.15, 0.09), (60.8, 0.9, 0.80), "stone_bank")
    env.add_box((-30.15, 9.7, 0.09), (0.9, 45.4, 0.80), "stone_bank")
    env.add_box((30.15, 9.7, 0.09), (0.9, 45.4, 0.80), "stone_bank")

    # South bank across Qingchi lotus pond (y in [-31.0, -22.6])
    env.add_box((0.0, -26.8, 0.06), (52.0, 8.4, 0.74), "grass")
    env.add_box((0.0, -22.45, 0.09), (52.6, 0.85, 0.78), "stone_bank")

    # Broad front archery terrace / 撒马道 between south pass gate and moon terrace
    env.add_box((0.0, -6.2, z0 + 0.015), (44.0, 9.4, 0.07), "paving_path")
    # Paved central avenue through south pass gate to bridge
    env.add_box((0.0, -11.4, z0 + 0.02), (4.6, 3.0, 0.08), "paving_court")
    # Rear courtyard paving (后院)
    env.add_box((0.0, 21.6, z0 + 0.015), (38.0, 14.8, 0.07), "paving_court")

    # Precinct enclosure walls (围墙)
    # North wall
    add_wall_segment(env, (-24.5, 29.8), (24.5, 29.8), z0=z0, h=2.9)
    # West wall
    add_wall_segment(env, (-24.5, -10.8), (-24.5, 29.8), z0=z0, h=2.8)
    # East wall split for 环翠门 at y = 11.0
    add_wall_segment(env, (24.5, -10.8), (24.5, 9.2), z0=z0, h=2.8)
    add_wall_segment(env, (24.5, 12.8), (24.5, 29.8), z0=z0, h=2.8)
    # South wall split for central 城关 pass gate at x = 0.0 (gap [-4.2, 4.2])
    add_wall_segment(env, (-24.5, -10.8), (-4.2, -10.8), z0=z0, h=2.55)
    add_wall_segment(env, (4.2, -10.8), (24.5, -10.8), z0=z0, h=2.55)
    env.finalize()

    # 2. Architecture: 7-bay two-story main tower, moon terrace, rear 5-bay wings, south pass gate & east gate
    arch = MeshGroup("HHL_Architecture", mats)

    # Front moon terrace (月台) flush in front of the main tower platform
    arch.add_xumizuo_platform(0.0, -0.1, z0, 27.6, 5.4, h=0.68, balustrades=True)

    # Main 7-bay two-story Hanhui Lou (含晖楼, 坐北朝南上下各七间)
    zm = arch.add_xumizuo_platform(0.0, 8.6, z0, 29.6, 12.4, h=1.05, balustrades=True)
    # Lower story (7 bays)
    arch.add_column_grid(0.0, 8.6, zm, 24.8, 8.6, bays=7, col_h=3.65, col_r=0.19)
    arch.add_eave_bracket_band(0.0, 8.6, zm + 3.65, 24.8, 8.6, bays=7)
    arch.add_qing_roof(0.0, 8.6, zm + 3.65, 26.8, 10.6, ridge_h=1.65, tile_mk="roof_gray", trim_mk="glaze_green", skip_ridge=True)
    # Plaque「樓暉含」centered on south ground-floor eaves
    add_plaque_board("HHL_Plaque_Main", (0.0, 4.14, zm + 2.95), 3.5, 0.88, mats, mat_key="plaque_main", facing="-Y")

    # Upper story (7 bays, stepped in cleanly)
    z2 = zm + 4.75
    arch.add_box((0.0, 8.6, z2 - 0.14), (24.2, 8.2, 0.28), "timber_lattice")
    arch.add_column_grid(0.0, 8.6, z2, 22.4, 7.2, bays=7, col_h=3.20, col_r=0.17)
    arch.add_eave_bracket_band(0.0, 8.6, z2 + 3.20, 22.4, 7.2, bays=7)
    arch.add_qing_roof(0.0, 8.6, z2 + 3.20, 24.0, 8.4, ridge_h=3.05, tile_mk="roof_gray", trim_mk="glaze_green")

    # Rear courtyard 5-bay east & west side halls (后院东、西配殿各五间)
    for sx in (-16.8, 16.8):
        arch.add_courtyard_hall(
            sx, 22.0, z0=z0, bays=5, bay_w=2.45, depth=5.0, col_h=3.10,
            tile_mk="roof_gray", trim_mk="glaze_green", rolled=True, rot_z=math.pi * 0.5,
        )
    # Short covered corridors joining main tower north flanks to rear wings
    arch.add_corridor((-12.8, 12.2), (-16.8, 12.2), z0=z0, width=2.2, height=3.05)
    arch.add_corridor((-16.8, 12.2), (-16.8, 15.0), z0=z0, width=2.2, height=3.05)
    arch.add_corridor((12.8, 12.2), (16.8, 12.2), z0=z0, width=2.2, height=3.05)
    arch.add_corridor((16.8, 12.2), (16.8, 15.0), z0=z0, width=2.2, height=3.05)

    # South pass gate (城关): masonry piers + arch portal + parapet + 3-bay gate pavilion
    gy = -10.8
    arch.add_box((-3.0, gy, z0 + 1.85), (2.6, 3.8, 3.7), "stone_bank")
    arch.add_box((3.0, gy, z0 + 1.85), (2.6, 3.8, 3.7), "stone_bank")
    # Portal soffit lintel & top terrace deck
    arch.add_box((0.0, gy, z0 + 3.25), (3.6, 3.8, 0.90), "stone_bank")
    arch.add_box((0.0, gy, z0 + 3.78), (8.9, 4.1, 0.22), "paving_court")
    # Subtle red timber gate leaves recessed inside the portal
    arch.add_box((0.0, gy, z0 + 1.35), (3.2, 0.22, 2.7), "timber_red")
    # Parapet battlements (垛口)
    for mx in (-3.6, -2.2, -0.7, 0.7, 2.2, 3.6):
        arch.add_box((mx, gy - 1.85, z0 + 4.18), (0.85, 0.28, 0.62), "stone_bank")
        arch.add_box((mx, gy + 1.85, z0 + 4.18), (0.85, 0.28, 0.62), "stone_bank")
    # 3-bay pavilion atop the pass gate
    gz = z0 + 3.88
    arch.add_column_grid(0.0, gy, gz, 6.8, 3.0, bays=3, col_h=2.35, col_r=0.14)
    arch.add_eave_bracket_band(0.0, gy, gz + 2.35, 6.8, 3.0, bays=3)
    arch.add_qing_roof(0.0, gy, gz + 2.35, 7.6, 3.6, ridge_h=1.45, tile_mk="roof_gray", trim_mk="glaze_green")
    # Stone plaques on south (护松扉) and north (排青幌) faces of the pass gate
    add_plaque_board("HHL_Plaque_Husongfei", (0.0, gy - 1.94, z0 + 3.25), 2.1, 0.58, mats, mat_key="plaque_husongfei", facing="-Y")
    add_plaque_board("HHL_Plaque_Paiqinghuang", (0.0, gy + 1.94, z0 + 3.25), 2.1, 0.58, mats, mat_key="plaque_paiqinghuang", facing="+Y")

    # East gate (环翠门) piercing east enclosure wall at (24.5, 11.0)
    arch.add_box((24.5, 9.45, z0 + 1.65), (1.3, 0.65, 3.3), "wall_white")
    arch.add_box((24.5, 12.55, z0 + 1.65), (1.3, 0.65, 3.3), "wall_white")
    arch.add_box((24.5, 11.0, z0 + 1.45), (0.24, 2.5, 2.9), "timber_red")
    arch.add_box((24.5, 11.0, z0 + 3.12), (1.4, 3.6, 0.55), "eave_painted")
    arch.add_qing_roof(24.5, 11.0, z0 + 3.40, 3.8, 2.0, ridge_h=1.25, tile_mk="roof_gray", trim_mk="glaze_green", rot_z=math.pi * 0.5)

    # Single-arch white-marble bridge spanning south pond (湖北过桥为撒马道)
    arch.add_marble_bridge(0.0, -17.6, z_water=-0.02, span=10.6, width=3.4, arch_rise=1.35, rot_z=math.pi * 0.5)
    arch.finalize()

    # 3. Sparse weeping willows (疏柳), lotus pads (清池), rear courtyard pines & Taihu rocks
    nat = MeshGroup("HHL_Landscape", mats)
    rng = random.Random(1811)
    for rx, ry, rs in [(-21.2, 26.5, 2.1), (21.2, 26.5, 2.1), (-20.8, -4.5, 1.7), (20.8, -4.5, 1.7)]:
        nat.add_sphere((rx, ry, z0 + 0.62 * rs), 1.05 * rs, (1.36, 1.12, 0.84), "rock_taihu", seg=8, ring=6)
    for _ in range(58):
        lx = rng.uniform(-38.0, 38.0)
        ly = rng.uniform(-21.6, -13.6)
        if abs(lx) < 3.4:
            continue
        nat.add_cylinder((lx, ly, -0.07), rng.uniform(0.38, 0.72), 0.04, "willow_leaf", segments=10)
    # Sparse willows framing the south pond bank without obscuring the 7-bay facade or pass gate
    for wx, wy, wh in [
        (-16.5, -11.8, 6.4), (16.5, -11.8, 6.4),
        (-25.5, -9.8, 6.1), (25.5, -9.8, 6.1),
        (-11.5, -24.8, 6.0), (11.5, -24.8, 6.0),
    ]:
        add_soft_willow(nat, wx, wy, 0.42, h=wh, r=1.85)
    nat.add_tree_cluster(
        [(-21.5, 16.5, 0.42), (21.5, 16.5, 0.42), (-14.0, 27.6, 0.42), (14.0, 27.6, 0.42)],
        style="pine", seed=1811,
    )
    nat.add_tree_cluster([(-12.2, 22.8, 0.42), (12.2, 22.8, 0.42)], style="ginkgo", seed=1823)
    nat.finalize()


def main():
    clear_scene()
    tmp_dir = SCRIPT_DIR / "_tmp_plaques"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    p_main = generate_plaque_texture(tmp_dir / "plaque_hanhuilou.png", ["樓", "暉", "含"], size=(960, 270))
    p_south = generate_plaque_texture(tmp_dir / "plaque_husongfei.png", ["扉", "松", "護"], size=(720, 220))
    p_north = generate_plaque_texture(tmp_dir / "plaque_paiqinghuang.png", ["幌", "青", "排"], size=(720, 220))

    mats = build_standard_palette(plaque_path=p_main)
    mats["plaque_husongfei"] = make_image_mat("Plaque_Husongfei", p_south)
    mats["plaque_paiqinghuang"] = make_image_mat("Plaque_Paiqinghuang", p_north)

    build_scene(mats)
    export_glb(REPO_ROOT / "public" / "models" / "hanhuilou.glb")

    for fp in (p_main, p_south, p_north):
        if fp.exists():
            fp.unlink()
    if tmp_dir.exists() and not any(tmp_dir.iterdir()):
        tmp_dir.rmdir()

    hero = add_camera("Cam_Hero", (-40.0, -48.0, 24.0), (1.0, 7.0, 4.6), lens=28.0)
    front = add_camera("Cam_Front", (0.0, -118.0, 12.0), (0.0, 6.0, 5.2), ortho_scale=108.0)
    side = add_camera("Cam_Side", (-118.0, 6.0, 12.0), (0.0, 6.0, 5.2), ortho_scale=108.0)
    oblique = add_camera("Cam_Oblique", (-66.0, -68.0, 56.0), (0.0, 6.0, 3.8), ortho_scale=118.0)
    render_standard_views(REPO_ROOT / "public" / "images" / "3d", "hanhuilou", hero, front, side, oblique)


if __name__ == "__main__":
    main()
