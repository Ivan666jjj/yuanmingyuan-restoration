#!/usr/bin/env python3
"""
方壶胜境（fanghu）—— 圆明园数字复原计划 · 全环境三维底稿
2026-12-28 依《圆明园四十景图咏》绢本《方壶胜境》绘本重制（替换旧的低模体块）。

绘本格局（自南向北）：
  福海 → 三座汉白玉须弥石台伸入湖中（中：黄琉璃重檐方亭；左右：蓝琉璃黄剪边重檐方亭，各有石桥接岸）
  → 湖北岸台上绿琉璃瓦黄剪边五间正殿与左右三间配殿（朱红栏杆回廊相接）
  → 中层院落（汉白玉台、铜鼎、白花玉兰）与后殿五间、两侧绿瓦配殿
  → 高台蓝琉璃瓦黄剪边三层重檐高楼（迎薰阁意象），左右紫灰瓦配殿
  → 正北巨大绿色土山（松林）；东侧黄琉璃瓦红墙院落与绿瓦小屋；西侧山涧、单孔石拱桥、临水曲廊与亭榭
  → 土山背后北湖与东北岸灰瓦院落；外围远山淡黛。

运行：
  blender --background --python scripts/3d/fanghu.py -- --glb-only --out /tmp/ymy_rework/fanghu/models/fanghu.glb
  blender --background --python scripts/3d/fanghu.py -- --out /tmp/ymy_rework/fanghu/models/fanghu.glb --renders /tmp/ymy_rework/fanghu/images/3d --samples 20
"""
import argparse
import math
import random
import sys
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
    export_glb,
    generate_plaque_texture,
    render_standard_views,
)
from ymy_kit.materials import make_image_mat, make_pbr_mat

REPO_ROOT = SCRIPT_DIR.parents[1]
PUBLIC_DIR = REPO_ROOT / "public"
WATER_TOP = -0.02


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description="方壶胜境 三维复原底稿")
    ap.add_argument("--glb-only", action="store_true", help="只导出 GLB，不渲染")
    ap.add_argument("--out", default=str(PUBLIC_DIR / "models" / "fanghu.glb"), help="GLB 输出路径")
    ap.add_argument("--renders", default=str(PUBLIC_DIR / "images" / "3d"), help="渲染输出目录")
    ap.add_argument("--samples", type=int, default=24, help="hero 渲染采样")
    return ap.parse_args(argv)


# ----------------------------------------------------------------------------
# 材质扩展（紫灰琉璃、白花玉兰、粉花山桃、土山）
# ----------------------------------------------------------------------------
def add_extra_mats(mats):
    mats["glaze_purple"] = make_pbr_mat("Glaze_Aubergine", (0.30, 0.24, 0.37), roughness=0.24, coat_weight=0.62, coat_roughness=0.10)
    mats["glaze_purple_rib"] = make_pbr_mat("Glaze_Aubergine_Rib", (0.17, 0.13, 0.22), roughness=0.36)
    mats["blossom_white"] = make_pbr_mat("Blossom_White", (0.90, 0.88, 0.83), roughness=0.80, noise_scale=3.0, noise_strength=0.08)
    mats["blossom_pink"] = make_pbr_mat("Blossom_Pink", (0.86, 0.56, 0.60), roughness=0.80, noise_scale=3.0, noise_strength=0.10)
    mats["hill_grass"] = make_pbr_mat("Hill_Grass", (0.20, 0.40, 0.15), roughness=0.90, noise_scale=1.4, noise_strength=0.30)
    return mats


# ----------------------------------------------------------------------------
# 小构件助手
# ----------------------------------------------------------------------------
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


def add_pavilion(g, cx, cy, z0=0.0, size=5.0, col_h=3.2, tile_mk="glaze_yellow", trim_mk=None,
                 rot_z=0.0, raised=0.0, double_eave=False):
    """重檐/单檐攒尖方亭（立于台面 z0 之上）。"""
    base = z0 + raised
    g.add_column_grid(cx, cy, base, size, size, 1, col_h=col_h, col_r=0.18, rot_z=rot_z)
    g.add_eave_bracket_band(cx, cy, base + col_h, size, size, 1, rot_z=rot_z)
    g.add_pyramid_roof(cx, cy, base + col_h, size, ridge_h=size * 0.62, tile_mk=tile_mk, trim_mk=trim_mk, rot_z=rot_z)
    if double_eave:
        u = size * 0.74
        z2 = base + col_h + 0.42
        g.add_column_grid(cx, cy, z2, u, u, 1, col_h=col_h * 0.56, col_r=0.14, rot_z=rot_z)
        g.add_pyramid_roof(cx, cy, z2 + col_h * 0.56, u, ridge_h=size * 0.54, tile_mk=tile_mk, trim_mk=trim_mk, rot_z=rot_z)
    return base


def add_wall_line(g, x1, y1, x2, y2, z0=0.5, h=2.9, thick=0.7, mat="wall_palace_red", cap="glaze_yellow"):
    dx, dy = x2 - x1, y2 - y1
    length = math.hypot(dx, dy)
    if length < 0.3:
        return
    ang = math.atan2(dy, dx)
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    g.add_box((cx, cy, z0 + h / 2), (length, thick, h), mat, rot_z=ang)
    g.add_box((cx, cy, z0 + h + 0.12), (length + 0.5, thick + 0.6, 0.26), cap, rot_z=ang)


def add_tower(g, cx, cy, z0=0.0, bays=5, bay_w=3.1, depth=7.8, col_h=4.0,
              tile_mk="glaze_blue", trim_mk="glaze_yellow"):
    """三层重檐高楼：下檐收分 0.86，上檐收分 0.62，顶层歇山。"""
    span_w = bays * bay_w
    top_z = g.add_xumizuo_platform(cx, cy, z0, span_w + 3.4, depth + 3.0, h=1.15, balustrades=True)
    g.add_column_grid(cx, cy, top_z, span_w, depth, bays, col_h=col_h, rot_z=0.0)
    g.add_eave_bracket_band(cx, cy, top_z + col_h, span_w, depth, bays, rot_z=0.0)
    g.add_qing_roof(cx, cy, top_z + col_h, span_w, depth, ridge_h=1.25, tile_mk=tile_mk, trim_mk=trim_mk, rolled=False, skip_ridge=True)
    z2 = top_z + col_h + 0.95
    w2, d2 = span_w * 0.86, depth * 0.86
    h2 = col_h * 0.78
    g.add_column_grid(cx, cy, z2, w2, d2, bays, col_h=h2, rot_z=0.0)
    g.add_eave_bracket_band(cx, cy, z2 + h2, w2, d2, bays, rot_z=0.0)
    g.add_qing_roof(cx, cy, z2 + h2, w2, d2, ridge_h=1.15, tile_mk=tile_mk, trim_mk=trim_mk, rolled=False, skip_ridge=True)
    z3 = z2 + h2 + 0.9
    w3, d3 = span_w * 0.62, depth * 0.62
    h3 = col_h * 0.62
    g.add_column_grid(cx, cy, z3, w3, d3, 3, col_h=h3, rot_z=0.0)
    g.add_eave_bracket_band(cx, cy, z3 + h3, w3, d3, 3, rot_z=0.0)
    g.add_qing_roof(cx, cy, z3 + h3, w3, d3, ridge_h=max(1.7, d3 * 0.36), tile_mk=tile_mk, trim_mk=trim_mk, rolled=False)
    return top_z + col_h + 1.2, z3 + h3


def pine_tree(g, x, y, z0, h=6.8, r=2.1, seed=0):
    rng = random.Random(seed)
    g.add_cylinder((x, y, z0 + h * 0.30), 0.18, h * 0.60, "bark_brown", segments=7)
    for i in range(3):
        zz = z0 + h * (0.52 + 0.15 * i)
        rr = r * (1.0 - 0.22 * i)
        g.add_sphere((x + rng.uniform(-0.4, 0.4), y + rng.uniform(-0.4, 0.4), zz), rr,
                     (1.18, 1.05, 0.52), "pine_leaf", seg=10, ring=6)


def willow_tree(g, x, y, z0, h=6.2, r=2.1, seed=0):
    rng = random.Random(seed)
    g.add_cylinder((x, y, z0 + h * 0.30), 0.17, h * 0.60, "bark_brown", segments=7)
    g.add_sphere((x, y, z0 + h * 0.72), r * 0.92, (1.12, 1.05, 0.70), "willow_leaf", seg=10, ring=7)
    for k in range(5):
        ang = k * (math.pi * 2.0 / 5.0) + rng.uniform(-0.2, 0.2)
        g.add_sphere((x + math.cos(ang) * r * 0.56, y + math.sin(ang) * r * 0.56, z0 + h * 0.60),
                     r * 0.48, (0.95, 0.95, 0.90), "willow_leaf", seg=8, ring=6)


def blossom_tree(g, x, y, z0, h=4.4, r=1.7, mk="blossom_white", seed=0):
    rng = random.Random(seed)
    g.add_cylinder((x, y, z0 + h * 0.28), 0.13, h * 0.56, "bark_brown", segments=7)
    for _ in range(3):
        g.add_sphere((x + rng.uniform(-0.55, 0.55), y + rng.uniform(-0.55, 0.55), z0 + h * rng.uniform(0.62, 0.86)),
                     r * rng.uniform(0.62, 0.85), (1.05, 1.0, 0.78), mk, seg=9, ring=6)


def taihu_rock(g, x, y, z0, w, h, seed=0, mk="rock_taihu"):
    rng = random.Random(seed)
    g.add_sphere((x, y, z0 + h * 0.34), w * 0.5, (1.0, 0.82, h * 0.68 / (w * 0.5)), mk, seg=9, ring=6)
    g.add_sphere((x + rng.uniform(-0.22, 0.22) * w, y + rng.uniform(-0.18, 0.18) * w, z0 + h * 0.76),
                 w * 0.30, (1.0, 0.82, h * 0.48 / (w * 0.30)), mk, seg=8, ring=6)


def land(g, cx, cy, w, d, top=0.5, mk="grass"):
    g.add_box((cx, cy, top - 0.43), (w, d, 0.86), mk)


def water(g, cx, cy, w, d, top=WATER_TOP, rot_z=0.0):
    g.add_box((cx, cy, top - 0.25), (w, d, 0.5), "water_lake", rot_z=rot_z)


# ----------------------------------------------------------------------------
# 场景
# ----------------------------------------------------------------------------
HILLS = [  # (cx, cy, cz, r, sx, sy, sz)：正北土山 + 西侧山坡
    (2.0, 47.0, 0.4, 24.0, 1.20, 0.60, 0.52),
    (-22.0, 44.0, 0.4, 15.0, 1.15, 0.85, 0.46),
    (24.0, 48.0, 0.4, 14.0, 1.15, 0.80, 0.44),
    (4.0, 55.0, 0.4, 15.0, 1.25, 0.70, 0.52),
    (-52.0, 10.0, 0.4, 14.0, 1.15, 0.95, 0.62),
    (-42.0, 18.0, 0.4, 12.0, 1.10, 1.00, 0.60),
    (-56.0, -4.0, 0.4, 12.0, 1.05, 0.95, 0.48),
]


def build(mats):
    env = MeshGroup("Terrain_Water", mats)
    pine_nat = MeshGroup("Landscape_Pines", mats)
    willow_nat = MeshGroup("Landscape_Willows", mats)
    rock_nat = MeshGroup("Landscape_Rocks", mats)
    blossom_nat = MeshGroup("Landscape_Blossoms", mats)

    # ---------- 1. 水面与地块 ----------
    water(env, 0, -32, 240, 96)                     # 南面福海：y -80..16
    water(env, 0, 76, 220, 32)                      # 北面湖面：y 60..92
    env.add_box((0, 38, -6.8), (240, 44, 14.6), "grass")          # 北岸大陆块（含土山基座，厚板避免山体穿出水下）
    land(env, 0, 1.0, 46, 30, 0.5)                  # 中央台地：x -23..23, y -14..16
    env.add_box((-56.5, 6, -4.2), (31, 56, 9.4), "grass")         # 西侧山地陆块（溪西，厚板）
    land(env, -28.5, -3, 13, 38, 0.5)               # 溪东窄岸：x -35..-22, y -22..16
    land(env, 38, -2, 32, 46, 0.5)                  # 东侧院落台地：x 22..54, y -25..21
    land(env, 44, 80, 70, 16, 0.5)                  # 东北远岸（灰瓦院落）
    # 岸线石驳
    for cx, cy, sx, sy in [(0, -14.4, 46.4, 1.2), (23.1, 1, 1.0, 30), (-23.1, 1, 1.0, 30),
                           (38, -25.2, 32.4, 1.2), (-56.5, -22.2, 31.4, 1.2), (-28.5, -22.2, 13.4, 1.2),
                           (-41.2, -3, 1.0, 38), (-34.8, -3, 1.0, 38)]:
        env.add_box((cx, cy, 0.14), (sx, sy, 0.80), "stone_bank")

    # 正北巨大绿色土山（重叠椭球）+ 西侧山坡
    for (mx, my, mz, mr, sx, sy, sz) in HILLS:
        env.add_sphere((mx, my, mz), mr, (sx, sy, sz), "hill_grass", seg=20, ring=12)

    def hill_surface(x, y):
        """土山表面近似高度（用于种松）。"""
        best = 0.5
        for (mx, my, mz, mr, sx, sy, sz) in HILLS:
            q = 1.0 - ((x - mx) / (mr * sx)) ** 2 - ((y - my) / (mr * sy)) ** 2
            if q > 0:
                best = max(best, mz + mr * sz * math.sqrt(q))
        return best

    # ---------- 2. 前部三座水中石台（伸入福海） ----------
    g = MeshGroup("Bldg_Terrace_Center", mats)
    top = g.add_xumizuo_platform(0, -25.5, WATER_TOP, 13.0, 13.0, h=1.55, balustrades=True)
    add_pavilion(g, 0, -25.5, z0=top, size=5.8, col_h=3.5, tile_mk="glaze_yellow", trim_mk="glaze_green", double_eave=True)
    g.finalize()
    plaque = add_plaque_board("Plaque_Fanghu", (0, -25.5 - 3.05, top + 3.05), 3.4, 0.86, mats)

    g = MeshGroup("Bldg_Terrace_West", mats)
    top_w = g.add_xumizuo_platform(-17.5, -21.0, WATER_TOP, 8.6, 8.6, h=1.35, balustrades=True)
    add_pavilion(g, -17.5, -21.0, z0=top_w, size=4.3, col_h=3.1, tile_mk="glaze_blue", trim_mk="glaze_yellow", double_eave=True)
    g.finalize()

    g = MeshGroup("Bldg_Terrace_East", mats)
    top_e = g.add_xumizuo_platform(17.5, -21.0, WATER_TOP, 8.6, 8.6, h=1.35, balustrades=True)
    add_pavilion(g, 17.5, -21.0, z0=top_e, size=4.3, col_h=3.1, tile_mk="glaze_blue", trim_mk="glaze_yellow", double_eave=True)
    g.finalize()

    g = MeshGroup("Bldg_Bridges_Front", mats)
    g.add_marble_bridge(0.0, -16.3, z_water=WATER_TOP, span=7.6, width=3.8, arch_rise=1.15, rot_z=math.pi / 2)
    g.add_marble_bridge(-17.5, -17.0, z_water=WATER_TOP, span=6.2, width=2.8, arch_rise=0.95, rot_z=math.pi / 2)
    g.add_marble_bridge(17.5, -17.0, z_water=WATER_TOP, span=6.2, width=2.8, arch_rise=0.95, rot_z=math.pi / 2)
    g.finalize()

    # ---------- 3. 湖北岸第一进：正殿五间 + 左右配殿（绿瓦黄剪边） ----------
    g = MeshGroup("Bldg_Terrace_Front", mats)
    t1 = g.add_xumizuo_platform(0, -8.0, 0.5, 42.0, 11.6, h=1.1, balustrades=True)
    g.finalize()
    g = MeshGroup("Bldg_MainHall", mats)
    g.add_courtyard_hall(0, -8.6, z0=t1, bays=5, bay_w=3.8, depth=8.8, col_h=3.85,
                         tile_mk="glaze_green", trim_mk="glaze_yellow", rolled=False)
    g.finalize()
    g = MeshGroup("Bldg_SideHall_W", mats)
    g.add_courtyard_hall(-15.6, -8.2, z0=t1, bays=3, bay_w=3.2, depth=6.8, col_h=3.6,
                         tile_mk="glaze_green", trim_mk="glaze_yellow", rolled=False)
    g.finalize()
    g = MeshGroup("Bldg_SideHall_E", mats)
    g.add_courtyard_hall(15.6, -8.2, z0=t1, bays=3, bay_w=3.2, depth=6.8, col_h=3.6,
                         tile_mk="glaze_green", trim_mk="glaze_yellow", rolled=False)
    g.finalize()
    g = MeshGroup("Arch_Corridors_Front", mats)
    g.add_corridor((-10.8, -12.4), (-19.0, -12.4), z0=t1, width=2.2, height=3.0, tile_mk="glaze_green", trim_mk="glaze_yellow")
    g.add_corridor((10.8, -12.4), (19.0, -12.4), z0=t1, width=2.2, height=3.0, tile_mk="glaze_green", trim_mk="glaze_yellow")
    g.add_corridor((-21.0, -11.0), (-21.0, -1.0), z0=t1 - 0.4, width=2.2, height=3.0, tile_mk="glaze_yellow", trim_mk="glaze_green")
    g.add_corridor((21.0, -11.0), (21.0, -1.0), z0=t1 - 0.4, width=2.2, height=3.0, tile_mk="glaze_yellow", trim_mk="glaze_green")
    g.finalize()

    # ---------- 4. 第二进院落：白台 + 铜鼎 + 白花玉兰 + 后殿五间 + 配殿 ----------
    g = MeshGroup("Bldg_Terrace_Mid", mats)
    t2 = g.add_xumizuo_platform(0, 3.4, t1, 34.0, 15.0, h=1.25, balustrades=True)
    g.finalize()
    g = MeshGroup("Bldg_RearHall", mats)
    g.add_courtyard_hall(0, 6.2, z0=t2, bays=5, bay_w=3.6, depth=8.4, col_h=3.7,
                         tile_mk="glaze_green", trim_mk="glaze_yellow", rolled=False)
    g.finalize()
    g = MeshGroup("Bldg_MidSide_W", mats)
    g.add_courtyard_hall(-13.2, 1.6, z0=t2, bays=3, bay_w=3.1, depth=6.4, col_h=3.5,
                         tile_mk="glaze_green", trim_mk="glaze_yellow", rolled=False)
    g.finalize()
    g = MeshGroup("Bldg_MidSide_E", mats)
    g.add_courtyard_hall(13.2, 1.6, z0=t2, bays=3, bay_w=3.1, depth=6.4, col_h=3.5,
                         tile_mk="glaze_green", trim_mk="glaze_yellow", rolled=False)
    g.finalize()
    g = MeshGroup("Detail_Courtyard_Dings", mats)
    for dx in (-3.2, 3.2):
        g.add_cylinder((dx, 0.4, t2 + 0.42), 0.55, 0.84, "bronze_gold", segments=12)
        g.add_cylinder((dx, 0.4, t2 + 0.90), 0.38, 0.22, "bronze_gold", segments=12)
    g.add_box((0, 0.4, t2 + 0.06), (4.4, 2.6, 0.12), "marble_white")
    g.finalize()
    # 白花玉兰（院中）
    for i, (bx, by) in enumerate([(-6.0, 1.2), (6.0, 1.2), (-9.6, -0.4), (9.6, -0.4), (-3.6, -1.6), (3.6, -1.6)]):
        blossom_tree(blossom_nat, bx, by, t2 + 0.02, h=4.6, r=1.9, mk="blossom_white", seed=310 + i)

    # ---------- 5. 第三进高台：蓝琉璃三层重檐高楼 + 左右紫灰瓦配殿 ----------
    g = MeshGroup("Bldg_Terrace_High", mats)
    t3 = g.add_xumizuo_platform(0, 19.0, t2, 31.0, 15.6, h=1.5, balustrades=True)
    g.finalize()
    g = MeshGroup("Bldg_Tower", mats)
    add_tower(g, 0, 20.0, z0=t3, bays=5, bay_w=3.1, depth=7.8, col_h=4.0,
              tile_mk="glaze_blue", trim_mk="glaze_yellow")
    g.finalize()
    g = MeshGroup("Bldg_TowerSide_W", mats)
    g.add_courtyard_hall(-12.6, 19.0, z0=t3, bays=3, bay_w=3.1, depth=6.4, col_h=3.7,
                         tile_mk="glaze_purple", trim_mk="roof_gray", rolled=False)
    g.finalize()
    g = MeshGroup("Bldg_TowerSide_E", mats)
    g.add_courtyard_hall(12.6, 19.0, z0=t3, bays=3, bay_w=3.1, depth=6.4, col_h=3.7,
                         tile_mk="glaze_purple", trim_mk="roof_gray", rolled=False)
    g.finalize()
    # 高楼之后（山脚步道两侧）三座小殿
    g = MeshGroup("Bldg_BackRow", mats)
    g.add_courtyard_hall(0, 29.5, z0=0.5, bays=3, bay_w=2.8, depth=5.4, col_h=3.2,
                         tile_mk="roof_gray", trim_mk="glaze_green", rolled=True)
    g.add_courtyard_hall(-8.5, 28.5, z0=0.5, bays=3, bay_w=2.6, depth=5.0, col_h=3.0,
                         tile_mk="glaze_green", trim_mk="glaze_yellow", rolled=False)
    g.add_courtyard_hall(8.5, 28.5, z0=0.5, bays=3, bay_w=2.6, depth=5.0, col_h=3.0,
                         tile_mk="glaze_green", trim_mk="glaze_yellow", rolled=False)
    g.finalize()

    # ---------- 6. 东侧黄琉璃瓦红墙院落 + 绿瓦小屋 ----------
    g = MeshGroup("Arch_Walls_East", mats)
    add_wall_line(g, 26, -12, 50, -12, z0=0.5, h=3.0)
    add_wall_line(g, 26, -12, 26, 12, z0=0.5, h=3.0)
    add_wall_line(g, 50, -12, 50, 12, z0=0.5, h=3.0)
    add_wall_line(g, 26, 12, 50, 12, z0=0.5, h=3.0)
    g.finalize()
    g = MeshGroup("Bldg_EastHall", mats)
    g.add_courtyard_hall(38.5, 3.0, z0=0.5, bays=5, bay_w=3.4, depth=8.6, col_h=3.7,
                         tile_mk="glaze_yellow", trim_mk="glaze_green", rolled=False)
    g.finalize()
    g = MeshGroup("Bldg_EastSide_W", mats)
    g.add_courtyard_hall(30.2, 1.0, z0=0.5, bays=3, bay_w=3.1, depth=6.2, col_h=3.4, rot_z=math.pi / 2,
                         tile_mk="glaze_yellow", trim_mk="glaze_green", rolled=False)
    g.finalize()
    g = MeshGroup("Bldg_EastSide_E", mats)
    g.add_courtyard_hall(46.6, 1.0, z0=0.5, bays=3, bay_w=3.1, depth=6.2, col_h=3.4, rot_z=math.pi / 2,
                         tile_mk="glaze_yellow", trim_mk="glaze_green", rolled=False)
    g.finalize()
    g = MeshGroup("Bldg_EastGate", mats)
    g.add_courtyard_hall(38.5, -9.4, z0=0.5, bays=3, bay_w=3.2, depth=5.2, col_h=3.3,
                         tile_mk="glaze_yellow", trim_mk="glaze_green", rolled=False)
    g.finalize()
    g = MeshGroup("Bldg_EastCottages", mats)
    g.add_courtyard_hall(30.5, -18.5, z0=0.5, bays=3, bay_w=3.0, depth=5.4, col_h=3.0, rot_z=0.18,
                         tile_mk="glaze_green", trim_mk="glaze_yellow", rolled=True)
    g.add_courtyard_hall(43.5, -18.0, z0=0.5, bays=3, bay_w=3.0, depth=5.4, col_h=3.0, rot_z=-0.15,
                         tile_mk="roof_gray", trim_mk="glaze_green", rolled=True)
    g.finalize()
    g = MeshGroup("Arch_Walls_EastInner", mats)
    add_wall_line(g, 26, 12, 38, 14.5, z0=0.5, h=2.8, cap="glaze_yellow")
    add_wall_line(g, 39, 14.5, 50, 12, z0=0.5, h=2.8, cap="glaze_yellow")
    g.finalize()

    # ---------- 7. 西侧山涧、石拱桥、临水曲廊与亭榭 ----------
    g = MeshGroup("Bldg_WestBridge", mats)
    g.add_marble_bridge(-38.0, -9.5, z_water=WATER_TOP, span=10.8, width=3.4, arch_rise=2.1, rot_z=0.0)
    g.finalize()
    g = MeshGroup("Bldg_WestPavilion_S", mats)
    g.add_courtyard_hall(-29.5, -19.0, z0=0.5, bays=3, bay_w=3.0, depth=5.6, col_h=3.2,
                         tile_mk="roof_gray", trim_mk="glaze_green", rolled=True)
    g.finalize()
    g = MeshGroup("Bldg_WestPavilion_W", mats)
    g.add_courtyard_hall(-47.0, -16.0, z0=0.5, bays=3, bay_w=2.9, depth=5.2, col_h=3.1,
                         tile_mk="roof_gray", trim_mk="glaze_green", rolled=True)
    g.finalize()
    g = MeshGroup("Bldg_WestHillHall", mats)
    g.add_courtyard_hall(-50.0, 9.0, z0=max(0.5, hill_surface(-50.0, 9.0) - 1.4), bays=3, bay_w=2.9, depth=5.4, col_h=3.2,
                         tile_mk="roof_gray", trim_mk="glaze_green", rolled=True)
    g.finalize()
    g = MeshGroup("Bldg_WestHillPavilion", mats)
    top_p = g.add_xumizuo_platform(-41.0, 15.0, max(0.5, hill_surface(-41.0, 15.0) - 0.9), 6.0, 6.0, h=0.7, balustrades=False)
    add_pavilion(g, -41.0, 15.0, z0=top_p, size=3.8, col_h=3.0, tile_mk="roof_gray", trim_mk="glaze_green")
    g.finalize()
    g = MeshGroup("Arch_Corridors_West", mats)
    g.add_corridor((-23.0, -19.5), (-27.0, -19.5), z0=0.5, width=2.2, height=3.0)
    g.add_corridor((-32.2, -19.5), (-42.0, -18.0), z0=0.5, width=2.2, height=3.0)
    g.add_corridor((-46.0, -13.0), (-46.0, -4.0), z0=0.5, width=2.2, height=3.0)
    g.finalize()

    # ---------- 8. 土山背后东北岸灰瓦院落（远景） ----------
    g = MeshGroup("Bldg_FarCompound", mats)
    g.add_xumizuo_platform(44, 80, 0.5, 40.0, 12.0, h=0.8, balustrades=False)
    for fx, fb, fw in [(36, 81, 3), (44, 81.5, 5), (52, 81, 3)]:
        g.add_courtyard_hall(fx, fb, z0=1.3, bays=fw, bay_w=2.8, depth=5.0, col_h=2.9,
                             tile_mk="roof_gray", trim_mk="glaze_green", rolled=True)
    add_wall_line(g, 27, 73.5, 61, 73.5, z0=1.3, h=2.4, mat="wall_white", cap="roof_gray")
    g.finalize()

    # ---------- 9. 花木与山石 ----------
    # 土山松林
    for i, (px, py) in enumerate([(-4, 44), (6, 42), (14, 46), (-12, 48), (2, 54), (-20, 42), (-30, 46),
                                   (22, 46), (30, 50), (10, 50), (-6, 52), (18, 54), (36, 45), (-16, 52),
                                   (-36, 40), (44, 42), (-46, 30), (-44, -2), (-50, 4), (-54, 14)]):
        pz = hill_surface(px, py) - 0.4
        pine_tree(pine_nat, px, py, pz, h=6.2 + (i % 3) * 1.1, r=2.0 + (i % 2) * 0.35, seed=500 + i)
    # 西坡与东院后松树
    for i, (px, py) in enumerate([(-28, -2), (-26, 10), (30, 16), (44, 16), (24, 26), (-40, -20)]):
        pine_tree(pine_nat, px, py, 0.5 if py < 22 else hill_surface(px, py) - 0.4, h=5.6 + (i % 2), r=1.9, seed=560 + i)
    # 岸柳
    for i, (px, py) in enumerate([(-20.5, -12.5), (23.5, -14.0), (-30, -13.5), (29, -13.0), (49, -14), (26, 15),
                                   (-21.5, 4), (-21.5, 11), (-62, -19.5), (-60, -10), (-44, -21.5), (24, -15.0),
                                   (50, -22), (51, 11), (-66, 0)]):
        willow_tree(willow_nat, px, py, 0.5, h=5.8 + (i % 3) * 0.5, r=2.0, seed=600 + i)
    # 山桃（粉花）点缀
    for i, (px, py) in enumerate([(-30, 6), (-44, 20), (16, 34), (-18, 36), (34, 34), (-58, 8)]):
        zyg = hill_surface(px, py) - 0.3 if hill_surface(px, py) > 0.6 else 0.5
        blossom_tree(blossom_nat, px, py, zyg, h=4.0, r=1.7, mk="blossom_pink", seed=650 + i)
    # 太湖石（山脚、岸线、院角）
    for i, (rx, ry, rw, rh) in enumerate([(-21.5, -11.5, 2.6, 3.4), (24.0, -12.2, 2.4, 2.8), (-21.2, 13.5, 2.2, 2.6),
                                           (23.5, 14.0, 2.4, 3.0), (-33.0, 13.0, 3.0, 4.6), (-29.0, 12.0, 3.2, 5.0),
                                           (-49.0, 2.0, 3.4, 5.4), (28.0, 17.5, 2.6, 3.2), (12.0, 26.5, 2.4, 3.0),
                                           (-6.0, 26.8, 2.2, 2.8), (-30.0, -16.5, 2.0, 2.2), (30.0, -20.5, 2.2, 2.4)]):
        taihu_rock(rock_nat, rx, ry, 0.5, rw, rh, seed=700 + i)

    for grp in (env, pine_nat, willow_nat, rock_nat, blossom_nat):
        grp.finalize()

    # ---------- 10. 远景环境（仅 hero 渲染，不进 GLB） ----------
    far = MeshGroup("Scene_Far_Env", mats)
    far.add_box((0, -10, -0.75), (900, 900, 0.5), "grass")
    for (fx, fy, fr, fsx, fsy, fsz) in [(-150, 150, 60, 1.8, 0.5, 0.55), (60, 190, 70, 2.0, 0.5, 0.6), (220, 140, 55, 1.6, 0.5, 0.5)]:
        far.add_sphere((fx, fy, 0), fr, (fsx, fsy, fsz), "hill_grass", seg=18, ring=8)
    far_obj = far.finalize()
    return far_obj


def main():
    args = parse_args()
    clear_scene()
    tmp_dir = Path("/tmp/ymy_plaque_fanghu")
    tmp_dir.mkdir(parents=True, exist_ok=True)
    plaque_png = generate_plaque_texture(tmp_dir / "plaque_fanghu.png", ["境", "胜", "壶", "方"], size=(1080, 270))
    mats = build_standard_palette(plaque_path=plaque_png)
    add_extra_mats(mats)
    far_obj = build(mats)
    far_obj.hide_render = True
    export_glb(args.out)
    if args.glb_only:
        return
    far_obj.hide_render = False
    hero = add_camera("Cam_Hero", (-38.0, -86.0, 45.0), (5.0, 2.0, 3.0), lens=31.0)
    front = add_camera("Cam_Front", (0.0, -125.0, 10.0), (0.0, 6.0, 4.0), ortho_scale=118.0)
    side = add_camera("Cam_Side", (-125.0, 6.0, 10.0), (0.0, 6.0, 4.0), ortho_scale=118.0)
    oblique = add_camera("Cam_Oblique", (-64.0, -78.0, 60.0), (0.0, 6.0, 3.0), ortho_scale=132.0)
    render_standard_views(args.renders, "fanghu", hero, front, side, oblique,
                          hero_samples=args.samples, studio_samples=max(10, args.samples // 2),
                          studio_hide=[far_obj])


if __name__ == "__main__":
    main()
