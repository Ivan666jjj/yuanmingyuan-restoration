#!/usr/bin/env python3
"""
万花阵（wanhuazhen）—— 圆明园数字复原计划 · 全环境三维底稿
使用 scripts/3d/ymy_kit 公共库生成：须弥座台基、官式殿堂、游廊、石桥、树木与统一金秋/暖光渲染。
运行：
  blender --background --python scripts/3d/wanhuazhen.py -- --glb-only --out /tmp/wanhuazhen.glb
  blender --background --python scripts/3d/wanhuazhen.py
输出（默认路径相对本脚本）：
  ../../../public/models/wanhuazhen.glb
  ../../../public/images/3d/wanhuazhen-hero.webp / -front.webp / -side.webp / -oblique.webp
"""
import argparse
import json
import bpy
import math
import random
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from ymy_kit import (
    MeshGroup,
    add_camera,
    build_standard_palette,
    clear_scene,
    export_glb,
    render_standard_views,
)

REPO_ROOT = SCRIPT_DIR.parent.parent
PUBLIC_DIR = REPO_ROOT / "public"


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description="万花阵 三维复原底稿")
    ap.add_argument("--glb-only", action="store_true", help="只导出 GLB，不渲染")
    ap.add_argument("--out", default=str(PUBLIC_DIR / "models" / "wanhuazhen.glb"), help="GLB 输出路径")
    ap.add_argument("--renders", default=str(PUBLIC_DIR / "images" / "3d"), help="渲染输出目录")
    ap.add_argument("--samples", type=int, default=0, help="渲染采样覆盖（0 用默认）")
    return ap.parse_args(argv)


def add_double_eave_hall(g, cx, cy, z0=0.0, bays=5, bay_w=3.8, depth=9.0, col_h=3.6,
                         tile_mk="glaze_yellow", trim_mk=None, rolled=False, rot_z=0.0,
                         upper_scale=0.62):
    """重檐殿：下层柱网 + 下层檐 + 上层收进（按 upper_scale 缩放）+ 上层檐。"""
    span_w = bays * bay_w
    top_z = g.add_xumizuo_platform(cx, cy, z0, span_w + 3.2, depth + 2.8, h=1.05, balustrades=(bays >= 5))
    g.add_column_grid(cx, cy, top_z, span_w, depth, bays, col_h=col_h, rot_z=rot_z)
    g.add_eave_bracket_band(cx, cy, top_z + col_h, span_w, depth, bays, rot_z=rot_z)
    # 下层檐：只做一圈较矮的坡檐（ridge_h 小；skip_ridge 去掉正脊与吻兽，避免穿进上层墙体）
    g.add_qing_roof(cx, cy, top_z + col_h, span_w, depth, ridge_h=1.1, tile_mk=tile_mk,
                    trim_mk=trim_mk, rolled=rolled, rot_z=rot_z, skip_ridge=True)
    # 上层：收进一圈
    up_w = span_w * upper_scale
    up_d = depth * upper_scale
    up_z = top_z + col_h + 1.05
    up_h = col_h * 0.72
    g.add_column_grid(cx, cy, up_z, up_w, up_d, bays, col_h=up_h, rot_z=rot_z)
    g.add_eave_bracket_band(cx, cy, up_z + up_h, up_w, up_d, bays, rot_z=rot_z)
    g.add_qing_roof(cx, cy, up_z + up_h, up_w, up_d, ridge_h=max(1.6, up_d * 0.28),
                    tile_mk=tile_mk, trim_mk=trim_mk, rolled=rolled, rot_z=rot_z)
    return top_z


def add_three_eave_hall(g, cx, cy, z0=0.0, bays=5, bay_w=3.8, depth=9.0, col_h=3.4,
                        tile_mk="roof_gray", trim_mk=None, rolled=False, rot_z=0.0):
    """三层重檐楼阁（戏楼/楼阁通用）：下两层重檐 + 顶层小重檐。"""
    span_w = bays * bay_w
    top_z = g.add_xumizuo_platform(cx, cy, z0, span_w + 3.2, depth + 2.8, h=1.05, balustrades=(bays >= 5))
    g.add_column_grid(cx, cy, top_z, span_w, depth, bays, col_h=col_h, rot_z=rot_z)
    g.add_eave_bracket_band(cx, cy, top_z + col_h, span_w, depth, bays, rot_z=rot_z)
    g.add_qing_roof(cx, cy, top_z + col_h, span_w, depth, ridge_h=1.0, tile_mk=tile_mk, trim_mk=trim_mk, rolled=rolled, rot_z=rot_z, skip_ridge=True)
    z2 = top_z + col_h + 0.95
    w2, d2 = span_w * 0.86, depth * 0.86
    g.add_column_grid(cx, cy, z2, w2, d2, bays, col_h=col_h * 0.8, rot_z=rot_z)
    g.add_eave_bracket_band(cx, cy, z2 + col_h * 0.8, w2, d2, bays, rot_z=rot_z)
    g.add_qing_roof(cx, cy, z2 + col_h * 0.8, w2, d2, ridge_h=1.0, tile_mk=tile_mk, trim_mk=trim_mk, rolled=rolled, rot_z=rot_z, skip_ridge=True)
    z3 = z2 + col_h * 0.8 + 0.9
    w3, d3 = span_w * 0.62, depth * 0.62
    g.add_column_grid(cx, cy, z3, w3, d3, max(3, bays - 2), col_h=col_h * 0.66, rot_z=rot_z)
    g.add_eave_bracket_band(cx, cy, z3 + col_h * 0.66, w3, d3, max(3, bays - 2), rot_z=rot_z)
    g.add_qing_roof(cx, cy, z3 + col_h * 0.66, w3, d3, ridge_h=max(1.6, d3 * 0.34), tile_mk=tile_mk, trim_mk=trim_mk, rolled=rolled, rot_z=rot_z)
    return top_z


def add_pavilion(g, cx, cy, z0=0.0, size=5.0, col_h=3.2, tile_mk="roof_gray",
                 trim_mk=None, rot_z=0.0, raised=0.55, double_eave=False):
    """攒尖方亭：低台基 + 四柱 + 真四角攒尖顶（add_pyramid_roof，无正脊吻兽）。"""
    if raised > 0:
        g.add_xumizuo_platform(cx, cy, z0, size + 1.8, size + 1.8, h=raised, balustrades=False)
    base = z0 + raised
    g.add_column_grid(cx, cy, base, size, size, 1, col_h=col_h, col_r=0.14, rot_z=rot_z)
    g.add_eave_bracket_band(cx, cy, base + col_h, size, size, 1, rot_z=rot_z)
    g.add_pyramid_roof(cx, cy, base + col_h, size, ridge_h=size * 0.62,
                       tile_mk=tile_mk, trim_mk=trim_mk, rot_z=rot_z)
    if double_eave:
        u = size * 0.62
        g.add_column_grid(cx, cy, base + col_h + 0.55, u, u, 1, col_h=col_h * 0.55, col_r=0.12, rot_z=rot_z)
        g.add_pyramid_roof(cx, cy, base + col_h + 0.55 + col_h * 0.55, u, ridge_h=size * 0.42,
                           tile_mk=tile_mk, trim_mk=trim_mk, rot_z=rot_z)
    return base


def add_wall_line(g, x1, y1, x2, y2, z0=0.0, h=2.8, thick=0.7, mat="wall_palace_red",
                  cap="roof_gray"):
    """宫墙线段：红墙身 + 灰瓦墙帽。"""
    dx, dy = x2 - x1, y2 - y1
    length = math.hypot(dx, dy)
    if length < 0.3:
        return
    ang = math.atan2(dy, dx)
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    g.add_box((cx, cy, z0 + h / 2), (length, thick, h), mat, rot_z=ang)
    g.add_box((cx, cy, z0 + h + 0.12), (length + 0.5, thick + 0.7, 0.26), cap, rot_z=ang)


def add_enclosure_wall(g, cx, cy, w, d, z0=0.0, h=2.8, gap_south=0.0, gap_north=0.0,
                       gap_east=0.0, gap_west=0.0, mat="wall_palace_red", cap="roof_gray"):
    """四面围合宫墙，可在各面中部留出豁口（用于宫门/门洞）。"""
    x0, x1 = cx - w / 2, cx + w / 2
    y0, y1 = cy - d / 2, cy + d / 2
    # south (y0), north (y1)
    for yv, gap in ((y0, gap_south), (y1, gap_north)):
        if gap > 0:
            add_wall_line(g, x0, yv, cx - gap / 2, yv, z0, h, mat=mat, cap=cap)
            add_wall_line(g, cx + gap / 2, yv, x1, yv, z0, h, mat=mat, cap=cap)
        else:
            add_wall_line(g, x0, yv, x1, yv, z0, h, mat=mat, cap=cap)
    for xv, gap in ((x0, gap_west), (x1, gap_east)):
        if gap > 0:
            add_wall_line(g, xv, y0, xv, cy - gap / 2, z0, h, mat=mat, cap=cap)
            add_wall_line(g, xv, cy + gap / 2, xv, y1, z0, h, mat=mat, cap=cap)
        else:
            add_wall_line(g, xv, y0, xv, y1, z0, h, mat=mat, cap=cap)


def add_bamboo_grove(g, spots, z0=0.0, seed=7, height=6.5):
    """竹林：细竹竿 + 小团竹叶（用 willow_leaf 材质）。"""
    rng = random.Random(seed)
    for (x, y) in spots:
        for _ in range(4):
            ox, oy = rng.uniform(-0.8, 0.8), rng.uniform(-0.8, 0.8)
            h = height + rng.uniform(-1.0, 1.4)
            g.add_cylinder((x + ox, y + oy, z0 + h / 2), 0.07, h, "bark_brown", segments=6)
            for k in range(3):
                zz = z0 + h * (0.62 + 0.13 * k)
                g.add_sphere((x + ox + rng.uniform(-0.3, 0.3), y + oy + rng.uniform(-0.3, 0.3), zz),
                             0.55, (1.0, 1.0, 0.7), "willow_leaf", seg=7, ring=5)


def add_rockery(g, cx, cy, z0=0.0, spread=4.0, height=3.2, seed=11):
    """太湖石叠石假山。"""
    rng = random.Random(seed)
    for i in range(9):
        ox = rng.uniform(-spread, spread)
        oy = rng.uniform(-spread * 0.6, spread * 0.6)
        r = rng.uniform(0.7, 1.6)
        hh = rng.uniform(0.7, 1.5) * (height / 3.2)
        g.add_box((cx + ox, cy + oy, z0 + hh / 2 + rng.uniform(0, height * 0.35)),
                  (r * 1.6, r * 1.3, hh), "rock_taihu", rot_z=rng.uniform(0, 3.14))


def add_field_patch(g, cx, cy, w, d, z0=0.0, rows=7):
    """稻田/菜圃：浅黄绿条带（用 ginkgo/lime 之外的绿色块近似）。"""
    g.add_box((cx, cy, z0 + 0.03), (w, d, 0.08), "grass")
    for i in range(rows):
        yy = cy - d / 2 + (i + 0.5) * d / rows
        g.add_box((cx, yy, z0 + 0.09), (w * 0.94, d / rows * 0.42, 0.08), "willow_leaf")


def add_ground_and_sky_env(g, cx, cy, radius=260.0, z=-0.6):
    """远山与大地（仅主图 hero 背景用）。"""
    g.add_box((cx, cy, z), (radius * 2.2, radius * 2.2, 0.5), "grass")


SCENE_SPEC = json.loads('{"water": [], "land": [{"x": 0, "y": 0, "z": -0.12, "w": 120, "d": 140, "h": 0.5, "mat": "grass"}, {"x": 0, "y": 0, "z": 0.14, "w": 66, "d": 96, "h": 0.05, "mat": "paving_court"}], "bank": [], "paving": [], "halls": [{"kind": "pavilion", "x": 0.0, "y": 0.0, "size": 6.6, "col_h": 3.6, "tile": "marble_aged", "trim": null, "rot": 0.0, "z0": 0.2, "double_eave": true}], "corridors": [], "wall_lines": [], "bridges": [], "trees": [{"spots": [[-36.0, 40.0, 0.18], [36.0, 40.0, 0.18], [-36.0, -40.0, 0.18], [36.0, -40.0, 0.18]], "style": "pine", "seed": 1961}], "bamboo": [], "rockery": [], "fields": [], "boxes": [{"x": -16.05, "y": 44.5, "z": 0.72, "w": 26.9, "d": 0.55, "h": 1.2, "mat": "wall_white"}, {"x": 16.05, "y": 44.5, "z": 0.72, "w": 26.9, "d": 0.55, "h": 1.2, "mat": "wall_white"}, {"x": -16.05, "y": -44.5, "z": 0.72, "w": 26.9, "d": 0.55, "h": 1.2, "mat": "wall_white"}, {"x": 16.05, "y": -44.5, "z": 0.72, "w": 26.9, "d": 0.55, "h": 1.2, "mat": "wall_white"}, {"x": 29.5, "y": 22.95, "z": 0.72, "w": 0.55, "d": 43.1, "h": 1.2, "mat": "wall_white"}, {"x": 29.5, "y": -22.95, "z": 0.72, "w": 0.55, "d": 43.1, "h": 1.2, "mat": "wall_white"}, {"x": -29.5, "y": 22.95, "z": 0.72, "w": 0.55, "d": 43.1, "h": 1.2, "mat": "wall_white"}, {"x": -29.5, "y": -22.95, "z": 0.72, "w": 0.55, "d": 43.1, "h": 1.2, "mat": "wall_white"}, {"x": -13.05, "y": 38.5, "z": 0.72, "w": 20.9, "d": 0.55, "h": 1.2, "mat": "wall_white"}, {"x": 13.05, "y": 38.5, "z": 0.72, "w": 20.9, "d": 0.55, "h": 1.2, "mat": "wall_white"}, {"x": -13.05, "y": -38.5, "z": 0.72, "w": 20.9, "d": 0.55, "h": 1.2, "mat": "wall_white"}, {"x": 13.05, "y": -38.5, "z": 0.72, "w": 20.9, "d": 0.55, "h": 1.2, "mat": "wall_white"}, {"x": 23.5, "y": 19.95, "z": 0.72, "w": 0.55, "d": 37.1, "h": 1.2, "mat": "wall_white"}, {"x": 23.5, "y": -19.95, "z": 0.72, "w": 0.55, "d": 37.1, "h": 1.2, "mat": "wall_white"}, {"x": -23.5, "y": 19.95, "z": 0.72, "w": 0.55, "d": 37.1, "h": 1.2, "mat": "wall_white"}, {"x": -23.5, "y": -19.95, "z": 0.72, "w": 0.55, "d": 37.1, "h": 1.2, "mat": "wall_white"}, {"x": -10.05, "y": 32.5, "z": 0.72, "w": 14.9, "d": 0.55, "h": 1.2, "mat": "wall_white"}, {"x": 10.05, "y": 32.5, "z": 0.72, "w": 14.9, "d": 0.55, "h": 1.2, "mat": "wall_white"}, {"x": -10.05, "y": -32.5, "z": 0.72, "w": 14.9, "d": 0.55, "h": 1.2, "mat": "wall_white"}, {"x": 10.05, "y": -32.5, "z": 0.72, "w": 14.9, "d": 0.55, "h": 1.2, "mat": "wall_white"}, {"x": 17.5, "y": 16.95, "z": 0.72, "w": 0.55, "d": 31.1, "h": 1.2, "mat": "wall_white"}, {"x": 17.5, "y": -16.95, "z": 0.72, "w": 0.55, "d": 31.1, "h": 1.2, "mat": "wall_white"}, {"x": -17.5, "y": 16.95, "z": 0.72, "w": 0.55, "d": 31.1, "h": 1.2, "mat": "wall_white"}, {"x": -17.5, "y": -16.95, "z": 0.72, "w": 0.55, "d": 31.1, "h": 1.2, "mat": "wall_white"}, {"x": -7.05, "y": 26.5, "z": 0.72, "w": 8.9, "d": 0.55, "h": 1.2, "mat": "wall_white"}, {"x": 7.05, "y": 26.5, "z": 0.72, "w": 8.9, "d": 0.55, "h": 1.2, "mat": "wall_white"}, {"x": -7.05, "y": -26.5, "z": 0.72, "w": 8.9, "d": 0.55, "h": 1.2, "mat": "wall_white"}, {"x": 7.05, "y": -26.5, "z": 0.72, "w": 8.9, "d": 0.55, "h": 1.2, "mat": "wall_white"}, {"x": 11.5, "y": 13.95, "z": 0.72, "w": 0.55, "d": 25.1, "h": 1.2, "mat": "wall_white"}, {"x": 11.5, "y": -13.95, "z": 0.72, "w": 0.55, "d": 25.1, "h": 1.2, "mat": "wall_white"}, {"x": -11.5, "y": 13.95, "z": 0.72, "w": 0.55, "d": 25.1, "h": 1.2, "mat": "wall_white"}, {"x": -11.5, "y": -13.95, "z": 0.72, "w": 0.55, "d": 25.1, "h": 1.2, "mat": "wall_white"}, {"x": 0.0, "y": -5.2, "z": 0.5, "w": 4.0, "d": 4.0, "h": 1.0, "mat": "marble_white"}, {"x": 0.0, "y": -5.2, "z": 2.3, "w": 2.0, "d": 2.0, "h": 2.4, "mat": "marble_aged"}, {"x": 0.0, "y": -5.2, "z": 4.0, "w": 1.4, "d": 1.4, "h": 1.2, "mat": "bronze_gold"}], "cylinders": [{"x": 0.0, "y": -5.2, "z": 0.22, "r": 4.8, "h": 0.12, "mat": "water_lake", "seg": 24}], "env": [{"x": 0, "y": 0, "z": -0.62, "w": 520, "d": 520, "h": 0.5, "mat": "grass"}, {"x": 40, "y": 190, "z": -0.45, "w": 520, "d": 120, "h": 20.0, "mat": "pine_leaf"}], "camera": {"hero": [[-56.0, -66.0, 48.0], [0.0, 0.0, 2.0]], "lens": 35.0, "front": [[0.0, -84.0, 6.0], [0.0, 0.0, 2.0]], "front_ortho": 100.0, "side": [[-72.0, 0.0, 6.0], [0.0, 0.0, 2.0]], "side_ortho": 100.0, "oblique": [[-50.0, -58.0, 70.0], [0.0, 0.0, 2.0]], "oblique_ortho": 108.0}, "id": "wanhuazhen", "name": "万花阵"}')


def build_scene(mats):
    g = MeshGroup("Scene_Main", mats)
    spec = SCENE_SPEC
    # --- 地形与水面 ---
    for w in spec.get("water", []):
        g.add_box((w["x"], w["y"], w["z"]), (w["w"], w["d"], w["h"]), w.get("mat", "water_lake"))
    for b in spec.get("land", []):
        g.add_box((b["x"], b["y"], b["z"]), (b["w"], b["d"], b["h"]), b.get("mat", "grass"))
    for b in spec.get("bank", []):
        g.add_box((b["x"], b["y"], b["z"]), (b["w"], b["d"], b["h"]), b.get("mat", "stone_bank"))
    for b in spec.get("paving", []):
        g.add_box((b["x"], b["y"], b["z"]), (b["w"], b["d"], b["h"]), b.get("mat", "paving_court"))
    # --- 殿堂 ---
    for h in spec.get("halls", []):
        if h.get("kind") == "double":
            add_double_eave_hall(g, h["x"], h["y"], z0=h.get("z0", 0.0), bays=h.get("bays", 5),
                                 bay_w=h.get("bay_w", 3.8), depth=h.get("depth", 9.0),
                                 col_h=h.get("col_h", 3.6), tile_mk=h.get("tile", "glaze_yellow"),
                                 trim_mk=h.get("trim"), rolled=h.get("rolled", False),
                                 rot_z=h.get("rot", 0.0), upper_scale=h.get("upper_scale", 0.62))
        elif h.get("kind") == "triple":
            add_three_eave_hall(g, h["x"], h["y"], z0=h.get("z0", 0.0), bays=h.get("bays", 5),
                                bay_w=h.get("bay_w", 3.8), depth=h.get("depth", 9.0),
                                col_h=h.get("col_h", 3.4), tile_mk=h.get("tile", "glaze_yellow"),
                                trim_mk=h.get("trim"), rolled=h.get("rolled", False),
                                rot_z=h.get("rot", 0.0))
        elif h.get("kind") == "pavilion":
            add_pavilion(g, h["x"], h["y"], z0=h.get("z0", 0.0), size=h.get("size", 5.0),
                         col_h=h.get("col_h", 3.2), tile_mk=h.get("tile", "roof_gray"),
                         trim_mk=h.get("trim"), rot_z=h.get("rot", 0.0),
                         raised=h.get("raised", 0.55), double_eave=h.get("double_eave", False))
        else:
            g.add_courtyard_hall(h["x"], h["y"], z0=h.get("z0", 0.0), bays=h.get("bays", 5),
                                 bay_w=h.get("bay_w", 3.8), depth=h.get("depth", 9.5),
                                 col_h=h.get("col_h", 3.8), tile_mk=h.get("tile", "glaze_yellow"),
                                 trim_mk=h.get("trim"), rolled=h.get("rolled", False),
                                 rot_z=h.get("rot", 0.0))
    # --- 游廊 ---
    for c in spec.get("corridors", []):
        g.add_corridor((c["p0"][0], c["p0"][1]), (c["p1"][0], c["p1"][1]), z0=c.get("z0", 0.0),
                       width=c.get("width", 2.4), height=c.get("height", 3.1),
                       tile_mk=c.get("tile", "roof_gray"), trim_mk=c.get("trim", "glaze_green"))
    # --- 宫墙 ---
    for wl in spec.get("wall_lines", []):
        add_wall_line(g, wl[0], wl[1], wl[2], wl[3], z0=wl[4] if len(wl) > 4 else 0.0,
                      h=wl[5] if len(wl) > 5 else 2.8)
    for en in spec.get("enclosures", []):
        add_enclosure_wall(g, en["x"], en["y"], en["w"], en["d"], z0=en.get("z0", 0.0),
                           h=en.get("h", 2.8), gap_south=en.get("gap_south", 0.0),
                           gap_north=en.get("gap_north", 0.0), gap_east=en.get("gap_east", 0.0),
                           gap_west=en.get("gap_west", 0.0))
    # --- 桥 ---
    for br in spec.get("bridges", []):
        g.add_marble_bridge(br["x"], br["y"], z_water=br.get("z_water", -0.1),
                            span=br.get("span", 9.0), width=br.get("width", 3.4),
                            arch_rise=br.get("arch_rise", 1.45), rot_z=br.get("rot", 0.0))
    # --- 植物与山石 ---
    for t in spec.get("trees", []):
        g.add_tree_cluster([tuple(s) for s in t["spots"]], style=t.get("style", "pine"),
                           seed=t.get("seed", 42))
    for bm in spec.get("bamboo", []):
        add_bamboo_grove(g, [tuple(s) for s in bm["spots"]], z0=bm.get("z0", 0.0),
                         seed=bm.get("seed", 7), height=bm.get("height", 6.5))
    for rk in spec.get("rockery", []):
        add_rockery(g, rk["x"], rk["y"], z0=rk.get("z0", 0.0), spread=rk.get("spread", 4.0),
                    height=rk.get("height", 3.2), seed=rk.get("seed", 11))
    for b in spec.get("boxes", []):
        g.add_box((b["x"], b["y"], b["z"]), (b["w"], b["d"], b["h"]), b["mat"], rot_z=b.get("rot", 0.0))
    for cy in spec.get("cylinders", []):
        g.add_cylinder((cy["x"], cy["y"], cy["z"]), cy["r"], cy["h"], cy["mat"],
                       segments=cy.get("seg", 24), rot_x=cy.get("rot_x", 0.0))
    for sp in spec.get("spheres", []):
        g.add_sphere((sp["x"], sp["y"], sp["z"]), sp["r"], sp.get("scale", [1.0, 1.0, 1.0]),
                     sp["mat"], seg=sp.get("seg", 12), ring=sp.get("ring", 8))
    for cn in spec.get("cones", []):
        g.add_cone((cn["x"], cn["y"], cn["z"]), cn["r1"], cn["r2"], cn["h"], cn["mat"], segments=cn.get("seg", 12))
    for fd in spec.get("fields", []):
        add_field_patch(g, fd["x"], fd["y"], fd["w"], fd["d"], z0=fd.get("z0", 0.0))
    g.finalize()

    # 远景大地/远山（仅 hero 渲染可见，不进 GLB）
    env = MeshGroup("Scene_Far_Env", mats)
    for e in spec.get("env", []):
        env.add_box((e["x"], e["y"], e["z"]), (e["w"], e["d"], e["h"]), e.get("mat", "grass"))
    env.finalize()
    return bpy.data.objects.get("Scene_Far_Env")


def main():
    args = parse_args()
    clear_scene()
    mats = build_standard_palette()
    env_obj = build_scene(mats)
    if env_obj is not None:
        env_obj.hide_render = True
    spec = SCENE_SPEC
    export_glb(args.out)
    if args.glb_only:
        return
    if env_obj is not None:
        env_obj.hide_render = False
    cam = spec["camera"]
    hero = add_camera("Cam_Hero", cam["hero"][0], cam["hero"][1], lens=cam.get("lens", 35.0))
    front = add_camera("Cam_Front", cam["front"][0], cam["front"][1], ortho_scale=cam.get("front_ortho", 80.0))
    side = add_camera("Cam_Side", cam["side"][0], cam["side"][1], ortho_scale=cam.get("side_ortho", 80.0))
    oblique = add_camera("Cam_Oblique", cam["oblique"][0], cam["oblique"][1], ortho_scale=cam.get("oblique_ortho", 90.0))
    render_standard_views(args.renders, "wanhuazhen", hero, front, side, oblique)


if __name__ == "__main__":
    main()
