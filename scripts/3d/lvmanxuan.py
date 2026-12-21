#!/usr/bin/env python3
"""
绿满轩（lvmanxuan）Blender 5.3.1 参数化建模脚本（绮春园西路 108 景）。

依据两份新核实档案史料重构：
- 同治十三年（1874）样式雷《圆明三园河道地盘全图》（故宫博物院刊第 96 页考释）：
  「湖中有二岛，南岛上为畅和堂……北岛上为皎镜涵空，其西袭炬亭，亭南为绿满轩」。
- 《圆明园大宫门区历史文脉调查研究》（2017，pp. 163–164）：
  - 绿满轩位于含晖楼南湖之北岛（与南岛畅和堂隔水相对）；
  - 正殿绿满轩殿为转角殿五间（曲尺/L 形卷棚顶，悬繁体右起「軒滿綠」匾）；
  - 东北为坐北朝南敞厅三间，外檐悬「皎镜涵空」匾（「空涵鏡皎」）；
  - 西北建双连亭「袭矩亭」（样式雷图作「袭炬亭」）；
  - 袭矩亭西北有木桥与北岸相接，过木桥可望含晖楼「排青幌」城关。

Usage:
  /snap/bin/blender --background --python scripts/3d/lvmanxuan.py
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


def add_soft_willow(grp, x, y, z0, h=6.4, r=1.95):
    grp.add_cylinder((x, y, z0 + h * 0.28), 0.16, h * 0.56, "bark_brown", segments=7)
    grp.add_sphere((x, y, z0 + h * 0.72), r * 0.90, (1.12, 1.05, 0.72), "willow_leaf", seg=10, ring=7)
    for k in range(5):
        ang = k * (math.pi * 2.0 / 5.0) + 0.35
        grp.add_sphere(
            (x + math.cos(ang) * r * 0.54, y + math.sin(ang) * r * 0.54, z0 + h * 0.62),
            r * 0.48, (0.95, 0.95, 0.86), "willow_leaf", seg=8, ring=6,
        )


def add_plinth_slab(grp, cx, cy, z0, w, d, h=0.86):
    """Build a three-part marble Sumeru slab without balustrades (for joined L/double bases)."""
    lower_h = h * 0.42
    waist_h = h * 0.24
    upper_h = h - lower_h - waist_h
    grp.add_box((cx, cy, z0 + lower_h * 0.5), (w, d, lower_h), "marble_aged")
    grp.add_box((cx, cy, z0 + lower_h + waist_h * 0.5), (w - 0.32, d - 0.32, waist_h), "marble_white")
    grp.add_box((cx, cy, z0 + lower_h + waist_h + upper_h * 0.5), (w - 0.12, d - 0.12, upper_h), "marble_white")
    grp.add_box((cx, cy, z0 + h - 0.04), (w - 0.36, d - 0.36, 0.08), "paving_court")
    return z0 + h


def add_steps(grp, cx, cy, z0, h, w=3.0, d=1.3, dir_vec=(0, -1), steps=4):
    dx, dy = dir_vec
    rot_z = math.atan2(dy, dx) + math.pi * 0.5
    for i in range(steps):
        sh = h * (1.0 - i / steps)
        dist = (i + 0.5) * (d / steps)
        grp.add_box((cx + dx * dist, cy + dy * dist, z0 + sh * 0.5), (w, d / steps + 0.02, sh), "marble_white", rot_z=rot_z)


def add_open_hall_columns(grp, cx, cy, z_base, span_w, depth, bays=3, col_h=3.45, col_r=0.15):
    """Open 3-bay pavilion hall (敞厅三间): red columns + architraves + low seat rails, no opaque wall."""
    bay_w = span_w / max(1, bays)
    for i in range(bays + 1):
        lx = -span_w * 0.5 + i * bay_w
        for ly in (-depth * 0.5, depth * 0.5):
            grp.add_cylinder((cx + lx, cy + ly, z_base + col_h * 0.5), col_r, col_h, "timber_red", segments=10)
            grp.add_cylinder((cx + lx, cy + ly, z_base + 0.08), col_r * 1.45, 0.16, "marble_white", segments=10)
    # Architrave beams
    for ly in (-depth * 0.5, depth * 0.5):
        grp.add_box((cx, cy + ly, z_base + col_h - 0.15), (span_w + 0.5, 0.30, 0.34), "eave_painted")
    for lx in (-span_w * 0.5, span_w * 0.5):
        grp.add_box((cx + lx, cy, z_base + col_h - 0.15), (0.30, depth + 0.3, 0.34), "eave_painted")
    # Low airy red railings (美人靠) on north/east/west edges, open south entrance bay
    grp.add_box((cx, cy + depth * 0.5, z_base + 0.38), (span_w - 0.2, 0.12, 0.56), "timber_red")
    grp.add_box((cx - span_w * 0.5, cy, z_base + 0.38), (0.12, depth - 0.2, 0.56), "timber_red")
    grp.add_box((cx + span_w * 0.5, cy, z_base + 0.38), (0.12, depth - 0.2, 0.56), "timber_red")
    # Open lattice frieze band beneath eaves (leaving full interior sightlines open)
    grp.add_box((cx, cy - depth * 0.5, z_base + col_h - 0.42), (span_w - 0.3, 0.14, 0.22), "timber_lattice")
    grp.add_box((cx, cy + depth * 0.5, z_base + col_h - 0.42), (span_w - 0.3, 0.14, 0.22), "timber_lattice")


def add_timber_bridge(grp, p0, p1, z_water=-0.02, deck_z=1.18, width=2.6):
    """Build a dark-timber garden bridge with pier bents and vermilion railings."""
    dx = p1[0] - p0[0]
    dy = p1[1] - p0[1]
    length = math.hypot(dx, dy)
    ang = math.atan2(dy, dx)
    cos_r, sin_r = math.cos(ang), math.sin(ang)

    def to_w(lx, ly):
        return (
            (p0[0] + p1[0]) * 0.5 + lx * cos_r - ly * sin_r,
            (p0[1] + p1[1]) * 0.5 + lx * sin_r + ly * cos_r,
        )

    n_segs = 7
    seg_len = length / n_segs
    for i in range(n_segs):
        t = (i + 0.5) / n_segs - 0.5
        lx = t * length
        camber = 0.28 * (1.0 - (2.0 * t) ** 2)
        wx, wy = to_w(lx, 0.0)
        grp.add_box((wx, wy, deck_z + camber), (seg_len + 0.06, width, 0.18), "bark_brown", rot_z=ang)
        for sy in (-width * 0.46, width * 0.46):
            rx, ry = to_w(lx, sy)
            grp.add_box((rx, ry, deck_z + camber + 0.86), (seg_len + 0.06, 0.10, 0.10), "timber_red", rot_z=ang)
            grp.add_box((rx, ry, deck_z + camber + 0.44), (seg_len + 0.06, 0.08, 0.08), "timber_red", rot_z=ang)
    # Posts & intermediate timber pier bents down into the lake
    for i in range(n_segs + 1):
        t = i / n_segs - 0.5
        lx = t * length
        camber = 0.28 * (1.0 - (2.0 * t) ** 2)
        for sy in (-width * 0.46, width * 0.46):
            px, py = to_w(lx, sy)
            grp.add_box((px, py, deck_z + camber + 0.48), (0.14, 0.14, 0.96), "timber_red", rot_z=ang)
        if i in (2, 3, 5):
            # Pier bent support piles + cross-beam
            for sy in (-width * 0.36, 0.0, width * 0.36):
                px, py = to_w(lx, sy)
                ph = deck_z + camber - (z_water - 0.35)
                grp.add_cylinder((px, py, z_water - 0.35 + ph * 0.5), 0.12, ph, "bark_brown", segments=8)
            bx, by = to_w(lx, 0.0)
            grp.add_box((bx, by, deck_z + camber - 0.20), (0.24, width + 0.18, 0.22), "bark_brown", rot_z=ang)


def build_scene(mats):
    z0 = 0.42

    # 1. North Island (北岛) in lake south of Hanhui Lou + North Bank receiving NW timber bridge
    env = MeshGroup("LMX_North_Islet", mats)
    env.add_box((0.0, 0.0, -0.36), (92.0, 88.0, 0.52), "water_lake")

    # Main island body (x in [-19, 19], y in [-13, 11])
    env.add_box((0.0, -1.0, 0.06), (38.0, 24.0, 0.72), "grass")
    # NE lobe for 皎镜涵空 (x in [1, 19], y in [3.5, 15.5])
    env.add_box((10.0, 9.5, 0.06), (18.0, 12.0, 0.72), "grass")
    # NW peninsula lobe for 袭矩亭 (x in [-18.5, -3.5], y in [4.0, 15.0])
    env.add_box((-11.0, 9.5, 0.06), (15.0, 11.0, 0.72), "grass")

    # Stone revetments around outer water-facing shorelines
    for cx, cy, sx, sy in [
        (0.0, -13.15, 38.8, 0.9),
        (-19.15, -1.0, 0.9, 24.8),
        (19.15, 1.25, 0.9, 28.8),
        (10.0, 15.65, 18.8, 0.9),
        (-11.0, 15.15, 15.8, 0.9),
        (-18.65, 9.5, 0.9, 11.8),
        (-1.25, 11.15, 5.2, 0.9),
        (-3.35, 13.1, 0.9, 4.4),
        (0.85, 13.3, 0.9, 4.8),
    ]:
        env.add_box((cx, cy, 0.10), (sx, sy, 0.76), "stone_bank")

    # Courtyard brick paving connecting the L-shaped main hall, NE hall & NW twin pavilion
    env.add_box((1.5, -2.5, z0 + 0.015), (26.0, 14.0, 0.06), "paving_court")
    env.add_box((9.8, 7.6, z0 + 0.015), (14.2, 10.2, 0.06), "paving_court")
    env.add_box((-10.8, 8.8, z0 + 0.015), (12.0, 9.2, 0.06), "paving_court")

    # North bank across northern channel (leading toward Hanhui Lou's 排青幌 pass gate)
    env.add_box((-12.0, 28.5, 0.04), (44.0, 9.0, 0.68), "grass")
    env.add_box((-12.0, 23.85, 0.08), (44.6, 0.85, 0.74), "stone_bank")
    env.finalize()

    # 2. Archival North Island architecture
    arch = MeshGroup("LMX_Architecture", mats)

    # A. Main hall: 绿满轩 · 转角殿五间 (L-shaped corner-turning 5-bay rolled-ridge hall)
    h_main = 0.86
    zm = add_plinth_slab(arch, -0.2, -5.0, z0, 13.8, 8.4, h=h_main)
    add_plinth_slab(arch, -5.9, -0.2, z0, 8.0, 10.4, h=h_main)
    add_steps(arch, -0.5, -9.2, z0, h_main, w=3.2, d=1.35, dir_vec=(0, -1))
    add_steps(arch, -1.9, 0.2, z0, h_main, w=2.8, d=1.20, dir_vec=(1, 0))

    # South-facing 3-bay E-W wing
    arch.add_column_grid(-0.5, -5.0, zm, 10.8, 6.0, bays=3, col_h=3.55, col_r=0.16)
    arch.add_eave_bracket_band(-0.5, -5.0, zm + 3.55, 10.8, 6.0, bays=3)
    arch.add_qing_roof(-0.5, -5.0, zm + 3.55, 11.4, 6.4, ridge_h=2.35, tile_mk="roof_gray", trim_mk="glaze_green", rolled=True)
    add_plaque_board("LMX_Plaque_Main", (-0.5, -8.25, zm + 2.58), 3.1, 0.80, mats, mat_key="plaque_main")

    # Connected 2-bay N-S corner-turning wing
    arch.add_column_grid(-5.9, -0.2, zm, 7.6, 5.6, bays=2, col_h=3.55, col_r=0.16, rot_z=math.pi * 0.5)
    arch.add_eave_bracket_band(-5.9, -0.2, zm + 3.55, 7.6, 5.6, bays=2, rot_z=math.pi * 0.5)
    arch.add_qing_roof(-5.9, -0.2, zm + 3.55 + 0.01, 8.6, 6.0, ridge_h=2.35, tile_mk="roof_gray", trim_mk="glaze_green", rolled=True, rot_z=math.pi * 0.5)

    # B. Northeast 3-bay open hall: 皎镜涵空 (坐北朝南敞厅三间)
    zj = add_plinth_slab(arch, 9.8, 8.2, z0, 12.6, 7.6, h=0.68)
    add_steps(arch, 9.8, 4.4, z0, 0.68, w=3.0, d=1.2, dir_vec=(0, -1))
    add_open_hall_columns(arch, 9.8, 8.2, zj, 9.6, 5.0, bays=3, col_h=3.45, col_r=0.15)
    arch.add_eave_bracket_band(9.8, 8.2, zj + 3.45, 9.6, 5.0, bays=3)
    arch.add_qing_roof(9.8, 8.2, zj + 3.45, 10.2, 5.4, ridge_h=2.15, tile_mk="roof_gray", trim_mk="glaze_green", rolled=True)
    add_plaque_board("LMX_Plaque_Jiaojing", (9.8, 5.45, zj + 2.55), 3.3, 0.78, mats, mat_key="plaque_jiaojing")

    # C. Northwest twin-linked pavilion: 袭矩亭 (双连亭)
    zp = add_plinth_slab(arch, -12.8, 8.8, z0, 4.6, 4.6, h=0.62)
    add_plinth_slab(arch, -8.8, 8.8, z0, 4.6, 4.6, h=0.62)
    add_steps(arch, -12.8, 11.1, z0, 0.62, w=2.2, d=1.0, dir_vec=(0, 1))
    for p_idx, px in enumerate((-12.8, -8.8)):
        py = 8.8
        for sx in (-1.65, 1.65):
            for sy in (-1.65, 1.65):
                arch.add_cylinder((px + sx, py + sy, zp + 1.50), 0.13, 3.0, "timber_red", segments=10)
                arch.add_cylinder((px + sx, py + sy, zp + 0.08), 0.19, 0.16, "marble_white", segments=10)
        arch.add_box((px, py, zp + 2.90), (3.7, 3.7, 0.25), "eave_painted")
        # Low outer red railings leaving middle opening linked
        arch.add_box((px, py + 1.65, zp + 0.36), (3.1, 0.12, 0.54), "timber_red")
        arch.add_box((px, py - 1.65, zp + 0.36), (3.1, 0.12, 0.54), "timber_red")
        outer_x = px - 1.65 if p_idx == 0 else px + 1.65
        arch.add_box((outer_x, py, zp + 0.36), (0.12, 3.1, 0.54), "timber_red")
        arch.add_pyramid_roof(px, py, zp + 3.02 + p_idx * 0.015, 4.1, ridge_h=2.05, tile_mk="roof_gray", trim_mk="glaze_green")

    # D. Winding covered corridors (游廊)
    arch.add_corridor((5.4, -5.0), (14.2, -5.0), z0=z0, width=2.1, height=3.0)
    arch.add_corridor((14.2, -5.0), (14.2, 4.6), z0=z0, width=2.1, height=3.0)
    arch.add_corridor((-5.9, 4.0), (-8.8, 4.0), z0=z0, width=2.1, height=3.0)
    arch.add_corridor((-8.8, 4.0), (-8.8, 6.4), z0=z0, width=2.1, height=3.0)

    # E. Northwest timber bridge connecting 袭矩亭 NW bank to North Bank (toward Hanhui Lou 排青幌)
    add_timber_bridge(arch, (-12.8, 14.5), (-16.2, 24.4), z_water=-0.02, deck_z=1.18, width=2.6)
    arch.finalize()

    # 3. Lush verdant willows (绿满), lotus pads, pines & Taihu rockeries
    nat = MeshGroup("LMX_Landscape", mats)
    rng = random.Random(1810)
    for rx, ry, rs in [(14.0, -10.5, 1.35), (3.4, 9.6, 1.15), (-14.8, -3.5, 1.15)]:
        nat.add_sphere((rx, ry, 0.4 + 0.62 * rs), 1.04 * rs, (1.36, 1.12, 0.84), "rock_taihu", seg=8, ring=6)
    for _ in range(52):
        lx = rng.uniform(-32.0, 32.0)
        ly = rng.uniform(-22.0, -14.8) if rng.random() < 0.68 else rng.uniform(16.8, 22.8)
        if -18.5 < lx < -10.5 and 14.5 < ly < 24.5:
            continue
        nat.add_cylinder((lx, ly, -0.07), rng.uniform(0.36, 0.66), 0.04, "willow_leaf", segments=10)
    # Lush willows around outer flanks & north bank while keeping SW hero sightline & NW bridge clear
    for wx, wy, wh in [
        (16.8, -10.0, 6.6), (17.2, 12.8, 6.4),
        (-17.8, 4.6, 6.0), (-26.5, 26.8, 6.4),
        (-6.5, 26.8, 6.2), (4.5, 26.8, 6.0),
    ]:
        add_soft_willow(nat, wx, wy, 0.36, h=wh, r=1.95)
    nat.add_tree_cluster([(-15.5, -9.8, 0.36), (16.2, 2.0, 0.36), (-18.5, 28.0, 0.36)], style="pine", seed=1810)
    nat.finalize()


def main():
    clear_scene()
    tmp_dir = SCRIPT_DIR / "_tmp_plaques"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    p_main = generate_plaque_texture(tmp_dir / "plaque_lvmanxuan.png", ["軒", "滿", "綠"], size=(840, 270))
    p_jj = generate_plaque_texture(tmp_dir / "plaque_jiaojing.png", ["空", "涵", "鏡", "皎"], size=(1080, 270))

    mats = build_standard_palette(plaque_path=p_main)
    mats["plaque_jiaojing"] = make_image_mat("Plaque_Jiaojing", p_jj)

    build_scene(mats)
    export_glb(REPO_ROOT / "public" / "models" / "lvmanxuan.glb")

    for fp in (p_main, p_jj):
        if fp.exists():
            fp.unlink()
    if tmp_dir.exists() and not any(tmp_dir.iterdir()):
        tmp_dir.rmdir()

    hero = add_camera("Cam_Hero", (-34.0, -44.0, 22.0), (0.0, 2.5, 2.8), lens=29.0)
    front = add_camera("Cam_Front", (0.0, -108.0, 10.0), (0.0, 2.5, 3.8), ortho_scale=96.0)
    side = add_camera("Cam_Side", (-108.0, 2.5, 10.0), (0.0, 2.5, 3.8), ortho_scale=96.0)
    oblique = add_camera("Cam_Oblique", (-58.0, -58.0, 50.0), (-1.0, 4.0, 2.6), ortho_scale=104.0)
    render_standard_views(REPO_ROOT / "public" / "images" / "3d", "lvmanxuan", hero, front, side, oblique)


if __name__ == "__main__":
    main()
