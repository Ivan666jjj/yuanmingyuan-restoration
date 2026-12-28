#!/usr/bin/env python3
"""
万方安和（wanfang）—— 圆明园数字复原计划 · 拟真全环境三维精模 v0.6
依据《圆明园四十景图咏·万方安和》（1744）与遗址实地河湖布局重构：
- 真实连续「卍」字形三十三间水上殿宇（青灰筒瓦卷棚顶 + 翠绿琉璃剪边 + 和玺彩画额枋 + 隔扇棂花与糊窗素纸）
- 同形「卍」字汉白玉须弥座水上台基 + 环池汉白玉望柱栏杆 + 阶梯青石驳岸入水
- 南向明间悬传统右起金字「和安方萬」匾额
- 东南单孔白石拱桥连通环湖低缓岗阜与垂柳古松岸线
- 接入 ymy_kit 共享 glTF-native PBR 贴图 + 世界空间盒状 UV + BVH 顶点 AO + RGBA 羽状松柳银杏树冠
  （彻底修复旧版把 520m Scene_Far_Env 导出进 GLB 导致 WebGL 视口被灰盒遮蔽的问题！）

Usage:
  blender --background --python scripts/3d/wanfang.py
  blender --background --python scripts/3d/wanfang.py -- --glb-only --out /tmp/wanfang.glb
"""

import argparse
import math
import random
import sys
import tempfile
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from ymy_kit import (
    MeshGroup,
    add_camera,
    build_standard_palette,
    clear_scene,
    export_photoreal_glb,
    generate_plaque_texture,
    render_standard_views,
)

REPO_ROOT = SCRIPT_DIR.parent.parent
PUBLIC_DIR = REPO_ROOT / "public"
TEX_TMP = Path(tempfile.gettempdir()) / "ymy_plaques" / "wanfang_plaque.png"


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description="万方安和 拟真三维精模")
    ap.add_argument("--glb-only", action="store_true", help="只导出 GLB，不渲染")
    ap.add_argument("--out", default=str(PUBLIC_DIR / "models" / "wanfang.glb"), help="GLB 输出路径")
    ap.add_argument("--renders", default=str(PUBLIC_DIR / "images" / "3d"), help="渲染输出目录")
    return ap.parse_args(argv)


def add_plaque_board(name, center, width, height, mats, mat_key="plaque_main", facing="-Y"):
    cx, cy, cz = center
    hw, hh = width * 0.5, height * 0.5
    thick = 0.08
    frame = MeshGroup(f"{name}_Frame", mats)
    frame.add_box((cx, cy, cz), (width + 0.16, thick, height + 0.14), "bronze_gold")
    frame.finalize()

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    if facing == "-Y":
        yf = -thick * 0.5 - 0.014
        pts = [(cx - hw, cy + yf, cz - hh), (cx + hw, cy + yf, cz - hh), (cx + hw, cy + yf, cz + hh), (cx - hw, cy + yf, cz + hh)]
    else:
        yf = thick * 0.5 + 0.014
        pts = [(cx + hw, cy + yf, cz - hh), (cx - hw, cy + yf, cz - hh), (cx - hw, cy + yf, cz + hh), (cx + hw, cy + yf, cz + hh)]
    f = bm.faces.new([bm.verts.new(Vector(p)) for p in pts])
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


def add_rail_segment(g, p0, p1, z_top):
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    ln = math.hypot(dx, dy)
    if ln < 0.45:
        return
    ang = math.atan2(dy, dx)
    mx, my = (p0[0] + p1[0]) * 0.5, (p0[1] + p1[1]) * 0.5
    g.add_box((mx, my, z_top + 0.34), (ln, 0.12, 0.50), "marble_white", rot_z=ang)
    g.add_box((mx, my, z_top + 0.66), (ln + 0.08, 0.18, 0.10), "marble_white", rot_z=ang)
    n_p = max(1, int(round(ln / 2.2)))
    for i in range(n_p + 1):
        t = i / n_p
        px, py = p0[0] + dx * t, p0[1] + dy * t
        g.add_box((px, py, z_top + 0.48), (0.20, 0.20, 0.96), "marble_white", rot_z=ang)
        g.add_box((px, py, z_top + 1.02), (0.24, 0.24, 0.14), "marble_aged", rot_z=ang)


def add_wan_terrace_bar(g, x0, x1, y0, y1, z_water=0.0, z_top=1.35):
    cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
    w, d = x1 - x0, y1 - y0
    # Submerged dark stone revetment base stepping down into lake
    g.add_box((cx, cy, z_water - 0.12), (w + 0.72, d + 0.72, 0.70), "stone_bank")
    # Carved marble Sumeru lower plinth + waist + coping
    g.add_box((cx, cy, z_water + 0.36), (w + 0.26, d + 0.26, 0.54), "marble_aged")
    g.add_box((cx, cy, z_water + 0.76), (w - 0.12, d - 0.12, 0.30), "marble_white")
    g.add_box((cx, cy, z_top - 0.19), (w + 0.14, d + 0.14, 0.38), "marble_white")
    # Courtyard gray-brick deck surface
    g.add_box((cx, cy, z_top - 0.03), (w - 0.24, d - 0.24, 0.08), "paving_court")


def add_wan_wing(g, cx, cy, z_base, length, width, bays, col_h=3.55, rot_z=0.0, tile_mk="roof_gray", trim_mk="glaze_green", raised_roof=0.0):
    """Add one interconnected wing of the 卍 water palace with columns, lattice & rolled-ridge roof."""
    g.add_column_grid(cx, cy, z_base, length, width, bays, col_h=col_h, col_r=0.16, rot_z=rot_z)
    g.add_eave_bracket_band(cx, cy, z_base + col_h, length, width, bays, rot_z=rot_z)
    g.add_qing_roof(
        cx, cy, z_base + col_h, length, width,
        ridge_h=width * 0.38 + raised_roof,
        tile_mk=tile_mk, trim_mk=trim_mk, rolled=True, rot_z=rot_z,
    )


def build_scene(mats):
    z_water = 0.0
    z_top = 1.35

    # 1. Bounded lake water & natural landscaped surrounding shoreline embankments
    env = MeshGroup("Terrain_Lake_Shores", mats)
    # Lake sheet (118 x 118 m, top at z=0.0)
    env.add_box((0.0, 0.0, -0.35), (118.0, 118.0, 0.70), "water_lake")

    # Low grassy banks & gentle embankments on N, E, W, and SE (keep SW hero sightline open!)
    bank_specs = [
        # (cx, cy, w, d, h, rot_z)
        (0.0, 49.0, 114.0, 19.0, 1.35, 0.0),      # North bank
        (-49.0, 10.0, 19.0, 88.0, 1.25, 0.0),     # West bank
        (49.0, 6.0, 19.0, 96.0, 1.30, 0.0),       # East bank
        (24.0, -49.0, 68.0, 18.0, 1.20, 0.0),     # South-East bank (bridge landing)
        (-38.0, -47.0, 32.0, 16.0, 1.05, 0.18),   # Far SW bank corner
    ]
    for cx, cy, w, d, h, rot in bank_specs:
        env.add_box((cx, cy, -0.18 + h * 0.40), (w, d, h), "grass", rot_z=rot)
        env.add_box((cx, cy, 0.02), (w + 0.8, d + 0.8, 0.42), "stone_bank", rot_z=rot)

    # Low organic garden mounds (岗阜) framing the north, west & east horizon
    mound_specs = [
        (-34.0, 48.0, -0.4, 22.0, 13.0, 5.2),
        (-4.0, 52.0, -0.4, 26.0, 12.0, 4.6),
        (30.0, 48.0, -0.4, 24.0, 13.0, 5.6),
        (-50.0, 22.0, -0.4, 13.0, 20.0, 4.2),
        (50.0, 26.0, -0.4, 14.0, 22.0, 4.5),
        (48.0, -18.0, -0.4, 13.0, 18.0, 3.8),
        (34.0, -48.0, -0.4, 18.0, 11.0, 3.4),
    ]
    for mx, my, mz, rx, ry, rz in mound_specs:
        env.add_sphere((mx, my, mz), 1.0, (rx, ry, rz), "grass", seg=24, ring=12)

    # Natural Taihu karst shoreline rockeries
    rng_r = random.Random(1744)
    for rx, ry, rs in [
        (-28.0, 40.5, 1.3), (-12.0, 40.2, 1.1), (10.0, 40.2, 1.4), (32.0, 40.4, 1.3),
        (-40.2, 18.0, 1.2), (-40.2, -4.0, 1.1), (40.2, 14.0, 1.3), (40.2, -14.0, 1.2),
        (26.0, -40.5, 1.1), (6.5, -40.5, 1.2), (-29.0, -40.5, 1.2),
    ]:
        for k in range(3):
            ox = rng_r.uniform(-1.6, 1.6)
            oy = rng_r.uniform(-1.0, 1.0)
            env.add_sphere((rx + ox, ry + oy, 0.45 * rs), rs * rng_r.uniform(0.7, 1.2), (1.3, 1.0, 0.85), "rock_taihu", seg=8, ring=6)

    env_obj_shore = env.finalize()
    if env_obj_shore:
        grass_mi = env.mat_idx.get("grass", -1)
        for poly in env_obj_shore.data.polygons:
            if poly.material_index == grass_mi and poly.center.z > 1.05:
                poly.use_smooth = True

    # 2. Exact 卍-shaped white marble Sumeru water terrace (true swastika footprint!)
    ARM = 19.2
    HW = 4.95  # Terrace half-width (9.9 m wide)
    ter = MeshGroup("Terrain_Wan_Plinth", mats)
    # Central cross arms (N-S & E-W)
    add_wan_terrace_bar(ter, -HW, HW, -ARM, ARM, z_water, z_top)
    add_wan_terrace_bar(ter, -ARM, ARM, -HW, HW, z_water, z_top)
    # Four counterclockwise 卍 hooks: Top->West, Right->North, Bottom->East, Left->South
    add_wan_terrace_bar(ter, -ARM, HW, ARM - 2 * HW, ARM, z_water, z_top)      # Top -> West
    add_wan_terrace_bar(ter, ARM - 2 * HW, ARM, -HW, ARM, z_water, z_top)      # Right -> North
    add_wan_terrace_bar(ter, -HW, ARM, -ARM, -ARM + 2 * HW, z_water, z_top)    # Bottom -> East
    add_wan_terrace_bar(ter, -ARM, -ARM + 2 * HW, -ARM, HW, z_water, z_top)    # Left -> South

    # Crisp perimeter white-marble balustrades & 望柱 posts along outer water edges
    pad = 0.22
    bridge_x = 13.8
    # Top edge (north)
    add_rail_segment(ter, (-ARM + pad, ARM - pad), (ARM - pad, ARM - pad), z_top)
    # Bottom edge (south, with gap at SE bridge landing!)
    add_rail_segment(ter, (-ARM + pad, -ARM + pad), (-ARM + 2 * HW - pad, -ARM + pad), z_top)
    add_rail_segment(ter, (-HW + pad, -ARM + pad), (bridge_x - 2.0, -ARM + pad), z_top)
    add_rail_segment(ter, (bridge_x + 2.0, -ARM + pad), (ARM - pad, -ARM + pad), z_top)
    # Left & right outer vertical edges
    add_rail_segment(ter, (-ARM + pad, -ARM + pad), (-ARM + pad, HW - pad), z_top)
    add_rail_segment(ter, (-ARM + pad, ARM - 2 * HW + pad), (-ARM + pad, ARM - pad), z_top)
    add_rail_segment(ter, (ARM - pad, -HW + pad), (ARM - pad, ARM - pad), z_top)
    add_rail_segment(ter, (ARM - pad, -ARM + pad), (ARM - pad, -ARM + 2 * HW - pad), z_top)
    # Inner pocket edges (the 4 open water courtyards defining the 卍 silhouette!)
    add_rail_segment(ter, (-HW + pad, HW - pad), (-HW + pad, ARM - 2 * HW + pad), z_top)
    add_rail_segment(ter, (-ARM + pad, HW - pad), (-HW + pad, HW - pad), z_top)
    add_rail_segment(ter, (HW - pad, HW - pad), (ARM - 2 * HW + pad, HW - pad), z_top)
    add_rail_segment(ter, (HW - pad, HW - pad), (HW - pad, ARM - pad), z_top)
    add_rail_segment(ter, (HW - pad, -HW + pad), (HW - pad, -ARM + 2 * HW - pad), z_top)
    add_rail_segment(ter, (HW - pad, -HW + pad), (ARM - pad, -HW + pad), z_top)
    add_rail_segment(ter, (-HW + pad, -HW + pad), (-ARM + 2 * HW - pad, -HW + pad), z_top)
    add_rail_segment(ter, (-HW + pad, -HW + pad), (-HW + pad, -ARM + pad), z_top)
    # Note: extra inner lip rails for the 4 hook inner corners
    add_rail_segment(ter, (-ARM + pad, ARM - 2 * HW + pad), (-HW + pad, ARM - 2 * HW + pad), z_top)
    add_rail_segment(ter, (ARM - 2 * HW + pad, HW - pad), (ARM - 2 * HW + pad, ARM - pad), z_top)
    add_rail_segment(ter, (HW - pad, -ARM + 2 * HW - pad), (ARM - pad, -ARM + 2 * HW - pad), z_top)
    add_rail_segment(ter, (-ARM + 2 * HW - pad, -ARM + pad), (-ARM + 2 * HW - pad, -HW + pad), z_top)
    ter.finalize()

    # 3. Interconnected 33-bay 卍-shaped water palace halls (split per wing for staged assembly!)
    h_w = 5.6
    # Elevated central intersection hall
    pal_c = MeshGroup("Bldg_Wan_Center_Hall", mats)
    add_wan_wing(pal_c, 0.0, 0.0, z_top, 7.6, 7.6, 3, col_h=4.05, rot_z=0.0, tile_mk="roof_gray", trim_mk="glaze_green", raised_roof=0.55)
    pal_c.finalize()

    # Vertical (N-S) & Horizontal (E-W) main cross wings
    pal_ns = MeshGroup("Bldg_Wan_Cross_NS", mats)
    add_wan_wing(pal_ns, 0.0, 9.6, z_top, 14.0, h_w, 5, col_h=3.55, rot_z=math.pi * 0.5)
    add_wan_wing(pal_ns, 0.0, -9.6, z_top, 14.0, h_w, 5, col_h=3.55, rot_z=math.pi * 0.5)
    pal_ns.finalize()

    pal_ew = MeshGroup("Bldg_Wan_Cross_EW", mats)
    add_wan_wing(pal_ew, 9.6, 0.0, z_top, 14.0, h_w, 5, col_h=3.55, rot_z=0.0)
    add_wan_wing(pal_ew, -9.6, 0.0, z_top, 14.0, h_w, 5, col_h=3.55, rot_z=0.0)
    pal_ew.finalize()

    # 4 Counterclockwise 卍 hook wings (Top->West, Right->North, Bottom->East, Left->South)
    hook_c = ARM - HW  # 14.25 m
    pal_nw = MeshGroup("Bldg_Wan_Hook_NW", mats)
    add_wan_wing(pal_nw, -hook_c * 0.55, hook_c, z_top, 18.0, h_w, 6, col_h=3.45, rot_z=0.0)         # Top -> West
    pal_nw.finalize()

    pal_ne = MeshGroup("Bldg_Wan_Hook_NE", mats)
    add_wan_wing(pal_ne, hook_c, hook_c * 0.55, z_top, 18.0, h_w, 6, col_h=3.45, rot_z=math.pi * 0.5) # Right -> North
    pal_ne.finalize()

    pal_se = MeshGroup("Bldg_Wan_Hook_SE", mats)
    add_wan_wing(pal_se, hook_c * 0.55, -hook_c, z_top, 18.0, h_w, 6, col_h=3.45, rot_z=0.0)        # Bottom -> East
    pal_se.finalize()

    pal_sw = MeshGroup("Bldg_Wan_Hook_SW", mats)
    add_wan_wing(pal_sw, -hook_c, -hook_c * 0.55, z_top, 18.0, h_w, 6, col_h=3.45, rot_z=math.pi * 0.5) # Left -> South
    pal_sw.finalize()

    # Traditional right-to-left golden calligraphy plaque 「和安方萬」 on south-facing main hall
    add_plaque_board(
        "Wanfang_Plaque_Main",
        (0.0, -3.95, z_top + 3.45),
        2.7, 0.72, mats, mat_key="plaque_main", facing="-Y",
    )
    # Secondary south hook plaque facing the bridge approach
    add_plaque_board(
        "Wanfang_Plaque_SouthHook",
        (hook_c * 0.55, -hook_c - 2.95, z_top + 2.95),
        2.4, 0.64, mats, mat_key="plaque_main", facing="-Y",
    )

    # 4. South-East arched white-marble bridge connecting the 卍 terrace to the southern shore
    br = MeshGroup("Bldg_Marble_Bridge", mats)
    br.add_marble_bridge(bridge_x, -29.8, z_water=0.15, span=21.2, width=3.6, arch_rise=1.75, rot_z=math.pi * 0.5)
    # Stone bridge abutments at both ends
    br.add_box((bridge_x, -19.2, 0.68), (4.4, 2.2, 1.40), "marble_aged")
    br.add_box((bridge_x, -40.2, 0.62), (4.8, 2.6, 1.32), "marble_aged")
    # Shoreline stone landing path
    br.add_box((bridge_x, -44.2, 0.90), (4.0, 6.2, 0.14), "paving_path")
    br.finalize()

    # 5. Lakeside weeping willows, ancient oil-pines & early-autumn ginkgoes (RGBA feathered foliage cards)
    trees = MeshGroup("Foliage_Trees_Feathered", mats)
    trees.add_tree_cluster([
        (-42.5, 42.0, 0.85), (-22.0, 42.5, 0.95), (-2.0, 43.2, 1.00), (18.0, 42.5, 0.95), (39.0, 42.5, 0.90),
        (42.8, 20.0, 0.95), (43.0, -4.0, 0.90), (42.5, -24.0, 0.90),
        (24.0, -42.8, 0.95), (4.0, -42.5, 0.85), (-42.5, 12.0, 0.90), (-42.8, -14.0, 0.85),
    ], style="willow", seed=1744)
    trees.add_tree_cluster([
        (-34.0, 49.0, 2.6), (-8.0, 51.0, 2.4), (24.0, 49.5, 2.8), (36.0, 48.0, 2.6),
        (-49.0, 26.0, 2.2), (49.5, 28.0, 2.5), (48.0, -16.0, 2.0), (-38.0, -46.5, 0.8),
    ], style="pine", seed=1750)
    trees.add_tree_cluster([
        (-16.0, 48.5, 1.8), (12.0, 49.0, 2.0), (47.0, 8.0, 1.4), (34.0, -47.0, 1.6),
    ], style="ginkgo", seed=1760)
    trees.finalize()

    # 6. Far hero backdrop ONLY (never exported into GLB!)
    env_far = MeshGroup("Scene_Far_Env", mats)
    env_far.add_box((0.0, 0.0, -0.78), (620.0, 620.0, 0.30), "grass")
    for hx, hy, rx, ry, rz in [
        (-160.0, 185.0, 120.0, 58.0, 22.0),
        (40.0, 210.0, 145.0, 68.0, 26.0),
        (200.0, 170.0, 115.0, 52.0, 20.0),
    ]:
        env_far.add_sphere((hx, hy, -4.0), 1.0, (rx, ry, rz), "grass", seg=28, ring=14)
    env_far_obj = env_far.finalize()
    if env_far_obj:
        for poly in env_far_obj.data.polygons:
            if poly.material_index == env_far.mat_idx.get("grass", -1) and poly.center.z > 0.0:
                poly.use_smooth = True
    return env_far_obj


def main():
    args = parse_args()
    clear_scene()
    plaque_p = generate_plaque_texture(TEX_TMP, ["和", "安", "方", "萬"])
    mats = build_standard_palette(plaque_path=plaque_p)
    env_obj = build_scene(mats)

    if env_obj is not None:
        env_obj.hide_render = True
    export_photoreal_glb(args.out, exclude_names=("Scene_Far_Env",), image_quality=82, warn_mb=7.0)
    if args.glb_only:
        return

    if env_obj is not None:
        env_obj.hide_render = False
    hero = add_camera("Cam_Hero", (44.0, -64.0, 28.0), (0.0, -2.0, 3.0), lens=32.0)
    front = add_camera("Cam_Front", (0.0, -76.0, 10.0), (0.0, 0.0, 3.5), ortho_scale=68.0)
    side = add_camera("Cam_Side", (-76.0, 0.0, 10.0), (0.0, 0.0, 3.5), ortho_scale=68.0)
    oblique = add_camera("Cam_Oblique", (-52.0, -52.0, 62.0), (0.0, 0.0, 2.5), ortho_scale=78.0)
    render_standard_views(args.renders, "wanfang", hero, front, side, oblique, hero_samples=44, studio_samples=32)


if __name__ == "__main__":
    main()
