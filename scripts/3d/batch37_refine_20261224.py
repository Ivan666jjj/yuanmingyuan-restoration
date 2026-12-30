#!/usr/bin/env python3
"""
早期 37 景三维模型精修重建（替换初期参数化简模）。

背景：baoxiangsi 等 37 景最初由通用参数化模板批量生成，只含台基、柱网、屋面、
围墙、简桥与球状树，缺少匾额、隔扇门窗、丹陛、栏杆、桥栏板、墙面石基、层次化
园林与远景山形。本脚本复用每个旧脚本中已考据的 SCENE_SPEC（院落布局、建筑尺寸、
朝向、相机机位均保持不变），用增强后的 ymy_kit 构件重建并补足上述细节。

用法：
  blender --background --python scripts/3d/batch37_refine_20261224.py -- --all
  blender --background --python scripts/3d/batch37_refine_20261224.py -- --id baoxiangsi
  blender --background --python scripts/3d/batch37_refine_20261224.py -- --id baoxiangsi --glb-only --out /tmp/x.glb

输出：public/models/<id>.glb、public/images/3d/<id>-{hero,front,side,oblique}.webp
（与旧脚本默认路径一致；已升级为独立拟真生成器的场景如 wanfang 会自动转调对应脚本，不再读取旧 SCENE_SPEC；fanghu / ruguhanjin 已移出 IDS 以避免覆盖独立脚本；LOD 由 scripts/3d/make_lod.py 另行生成。）
"""

import argparse
import ast
import json
import math
import random
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import bpy
import bmesh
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
    make_pbr_mat,
    render_standard_views,
)

IDS = [
    "baoxiangsi", "bieyoudongtian", "bitongshuyuan", "chengxintang", "ciyunpuhu",
    "dongtianshenchu", "duojiaruyun", "fenglinzhou", "fuchuntang",
    "haiyuekaijin", "hanqiuguan", "hanxulangjian", "hongciyonghu", "jiexiushanfang",
    "lingxuge", "pengdao", "pinghuqiuyue", "qianyuan", "qingxiazhai", "ritianlinyu",
    "shangxiatiantian", "siyishuwu", "tantandangdang", "tianrantuhua",
    "tongleyuan", "wanfang", "wulingchunse", "xifengxiuse", "xinghuachunguan",
    "yinghuidian", "yingshuilanxiang", "yuediyunju", "yulinglongguan", "zaoshenyude",
    "zelantang",
]

# Scenes upgraded from legacy SCENE_SPEC templates to standalone photoreal generators.
STANDALONE_SCRIPTS = {
    "wanfang": SCRIPT_DIR / "wanfang.py",
}

TRAD = {
    "宝": "寶", "园": "園", "阁": "閣", "斋": "齋", "馆": "館", "书": "書", "处": "處",
    "云": "雲", "护": "護", "壶": "壺", "胜": "勝", "凤": "鳳", "虚": "虛", "鉴": "鑒",
    "鸿": "鴻", "岛": "島", "瑶": "瑤", "台": "臺", "蒨": "蒨", "画": "畫", "乐": "樂",
    "万": "萬", "晖": "暉", "兰": "蘭", "珑": "瓏", "泽": "澤", "开": "開", "别": "別",
    "广": "廣", "庆": "慶", "丰": "豐", "凤": "鳳", "灵": "靈", "龙": "龍", "华": "華",
    "兴": "興", "国": "國", "宁": "寧", "寿": "壽", "长春": "長春", "长": "長",
}


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description="早期 37 景三维精修重建")
    ap.add_argument("--id", default=None, help="单个场景 ID")
    ap.add_argument("--ids", default=None, help="逗号分隔的多个场景 ID")
    ap.add_argument("--all", action="store_true", help="顺序跑全部 37 景")
    ap.add_argument("--glb-only", action="store_true", help="只导出 GLB，不渲染")
    ap.add_argument("--out", default=str(REPO_ROOT / "public" / "models"), help="GLB 输出目录")
    ap.add_argument("--renders", default=str(REPO_ROOT / "public" / "images" / "3d"), help="渲染输出目录")
    ap.add_argument("--hero-samples", type=int, default=20)
    ap.add_argument("--studio-samples", type=int, default=12)
    return ap.parse_args(argv)


def load_spec(sid):
    text = (SCRIPT_DIR / f"{sid}.py").read_text(encoding="utf-8")
    m_line = re.search(r"^SCENE_SPEC = (.+)$", text, re.M)
    if not m_line:
        raise ValueError(f"{sid}.py 不含 SCENE_SPEC（可能已升级为独立生成器，请直接运行该脚本）")
    m_lit = re.search(r"json\.loads\((.+)\)\s*$", m_line.group(1))
    if not m_lit:
        raise ValueError(f"{sid}.py 的 SCENE_SPEC 格式无法解析")
    return json.loads(ast.literal_eval(m_lit.group(1)))


def traditional_name(name):
    short = name.split("·")[0]
    return "".join(TRAD.get(ch, ch) for ch in short)


def make_plaque_png(sid, name, outdir):
    """Render a traditional right-to-left gold-on-indigo plaque PNG via system python3 + Pillow."""
    chars = list(reversed(traditional_name(name)))
    out_p = Path(outdir) / f"plaque_{sid}.png"
    code = f"""
from PIL import Image, ImageDraw, ImageFont
w, h = 1200, 300
im = Image.new('RGB', (w, h), (18, 24, 38))
d = ImageDraw.Draw(im)
d.rectangle([5, 5, w - 6, h - 6], outline=(214, 168, 66), width=22)
d.rectangle([30, 30, w - 31, h - 31], outline=(138, 104, 40), width=6)
chars = {chars!r}
fonts = [
    ('/System/Library/Fonts/Supplemental/Songti.ttc', 1),
    ('/System/Library/Fonts/Supplemental/Songti.ttc', 0),
    ('/System/Library/Fonts/Hiragino Sans GB.ttc', 0),
    ('/System/Library/Fonts/STHeiti Medium.ttc', 0),
    ('/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc', 3),
    ('/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc', 3),
]
font = None
for fp, idx in fonts:
    try:
        font = ImageFont.truetype(fp, 150, index=idx)
        break
    except Exception:
        continue
if font is None:
    font = ImageFont.load_default()
n = max(1, len(chars))
pad = 88
size = min(170, int((w - 2 * pad) / n * 0.92))
try:
    font = ImageFont.truetype(font.path, size, index=font.index)
except Exception:
    pass
span = max(1, w - 2 * pad)
cy = h // 2 + 4
for i, ch in enumerate(chars):
    cx = w // 2 if n == 1 else pad + span * i / (n - 1)
    bb = d.textbbox((0, 0), ch, font=font, stroke_width=3)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    d.text((cx - tw / 2 - bb[0], cy - th / 2 - bb[1]), ch, font=font,
           fill=(246, 208, 112), stroke_width=3, stroke_fill=(228, 184, 82))
im.save({str(out_p)!r})
"""
    subprocess.run(["python3", "-c", code], check=True)
    return out_p


# ---------------------------------------------------------------------------
# geometry helpers (local coordinate rotation conventions match ymy_kit)
# ---------------------------------------------------------------------------

def l2w(cx, cy, rot, lx, ly):
    c, s = math.cos(rot), math.sin(rot)
    return cx + lx * c - ly * s, cy + lx * s + ly * c


def add_double_eave_hall(g, cx, cy, z0=0.0, bays=5, bay_w=3.8, depth=9.0, col_h=3.6,
                         tile_mk="glaze_yellow", trim_mk=None, rolled=False, rot_z=0.0,
                         upper_scale=0.62):
    span_w = bays * bay_w
    top_z = g.add_xumizuo_platform(cx, cy, z0, span_w + 3.2, depth + 2.8, h=1.05, balustrades=(bays >= 5))
    g.add_column_grid(cx, cy, top_z, span_w, depth, bays, col_h=col_h, rot_z=rot_z)
    g.add_eave_bracket_band(cx, cy, top_z + col_h, span_w, depth, bays, rot_z=rot_z)
    g.add_qing_roof(cx, cy, top_z + col_h, span_w, depth, ridge_h=1.1, tile_mk=tile_mk,
                    trim_mk=trim_mk, rolled=rolled, rot_z=rot_z, skip_ridge=True)
    up_w = span_w * upper_scale
    up_d = depth * upper_scale
    up_z = top_z + col_h + 1.05
    up_h = col_h * 0.72
    g.add_column_grid(cx, cy, up_z, up_w, up_d, bays, col_h=up_h, rot_z=rot_z)
    g.add_eave_bracket_band(cx, cy, up_z + up_h, up_w, up_d, bays, rot_z=rot_z)
    g.add_qing_roof(cx, cy, up_z + up_h, up_w, up_d, ridge_h=max(1.6, up_d * 0.28),
                    tile_mk=tile_mk, trim_mk=trim_mk, rolled=rolled, rot_z=rot_z)
    return top_z, up_z, up_w, up_d, up_h


def add_three_eave_hall(g, cx, cy, z0=0.0, bays=5, bay_w=3.8, depth=9.0, col_h=3.4,
                        tile_mk="roof_gray", trim_mk=None, rolled=False, rot_z=0.0):
    span_w = bays * bay_w
    top_z = g.add_xumizuo_platform(cx, cy, z0, span_w + 3.2, depth + 2.8, h=1.05, balustrades=(bays >= 5))
    g.add_column_grid(cx, cy, top_z, span_w, depth, bays, col_h=col_h, rot_z=rot_z)
    g.add_eave_bracket_band(cx, cy, top_z + col_h, span_w, depth, bays, rot_z=rot_z)
    g.add_qing_roof(cx, cy, top_z + col_h, span_w, depth, ridge_h=1.0, tile_mk=tile_mk, trim_mk=trim_mk, rolled=rolled, rot_z=rot_z, skip_ridge=True)
    z2 = top_z + col_h + 0.95
    w2, d2 = span_w * 0.86, depth * 0.86
    h2 = col_h * 0.8
    g.add_column_grid(cx, cy, z2, w2, d2, bays, col_h=h2, rot_z=rot_z)
    g.add_eave_bracket_band(cx, cy, z2 + h2, w2, d2, bays, rot_z=rot_z)
    g.add_qing_roof(cx, cy, z2 + h2, w2, d2, ridge_h=1.0, tile_mk=tile_mk, trim_mk=trim_mk, rolled=rolled, rot_z=rot_z, skip_ridge=True)
    z3 = z2 + h2 + 0.9
    w3, d3 = span_w * 0.62, depth * 0.62
    h3 = col_h * 0.66
    b3 = max(3, bays - 2)
    g.add_column_grid(cx, cy, z3, w3, d3, b3, col_h=h3, rot_z=rot_z)
    g.add_eave_bracket_band(cx, cy, z3 + h3, w3, d3, b3, rot_z=rot_z)
    g.add_qing_roof(cx, cy, z3 + h3, w3, d3, ridge_h=max(1.6, d3 * 0.34), tile_mk=tile_mk, trim_mk=trim_mk, rolled=rolled, rot_z=rot_z)
    return top_z, z2, w2, d2, h2, z3, w3, d3, h3, b3


def add_facade_detail(g, cx, cy, z_base, span_w, depth, bays, col_h, rot_z):
    """Front door/window mullions + transom rail on the lattice wall."""
    bay_w = span_w / max(1, bays)
    yf = -(depth * 0.5) + 0.25
    for i in range(bays):
        bx = -span_w * 0.5 + (i + 0.5) * bay_w
        for sx in (-1.0, 1.0):
            lx = bx + sx * bay_w * 0.22
            wx, wy = l2w(cx, cy, rot_z, lx, yf)
            g.add_box((wx, wy, z_base + col_h * 0.43), (0.09, 0.10, col_h * 0.62), "timber_red", rot_z=rot_z)
        wx, wy = l2w(cx, cy, rot_z, bx, yf)
        g.add_box((wx, wy, z_base + col_h * 0.74), (bay_w * 0.58, 0.11, 0.12), "timber_red", rot_z=rot_z)
    wx, wy = l2w(cx, cy, rot_z, 0.0, yf)
    g.add_box((wx, wy, z_base + col_h * 0.74), (span_w - 0.75, 0.12, 0.11), "timber_red", rot_z=rot_z)


def add_plaque(g, plane_specs, cx, cy, top_z, depth, col_h, span_w, rot_z, is_main, name=""):
    w = min(3.0, max(1.8, span_w * 0.36))
    h_pl = w * 0.24
    y_local = -(depth * 0.5 + 0.70)
    z = top_z + col_h - 0.50
    px, py = l2w(cx, cy, rot_z, 0.0, y_local)
    g.add_box((px, py, z), (w + 0.18, 0.12, h_pl + 0.16), "bronze_gold", rot_z=rot_z)
    px2, py2 = l2w(cx, cy, rot_z, 0.0, y_local - 0.07)
    g.add_box((px2, py2, z), (w, 0.07, h_pl), "timber_lattice", rot_z=rot_z)
    if is_main:
        px3, py3 = l2w(cx, cy, rot_z, 0.0, y_local - 0.115)
        plane_specs.append((f"Plaque_{name or 'main'}", (px3, py3, z), w - 0.06, h_pl - 0.05, rot_z))


def add_balcony(g, cx, cy, z, w, d, rot_z):
    """Balcony balustrade around an upper storey."""
    hw, hd = w * 0.5 + 0.45, d * 0.5 + 0.45
    for sy in (-1.0, 1.0):
        wx, wy = l2w(cx, cy, rot_z, 0.0, sy * hd)
        g.add_box((wx, wy, z + 0.08), (w + 1.2, 0.22, 0.16), "marble_white", rot_z=rot_z)
        g.add_box((wx, wy, z + 0.88), (w + 1.2, 0.11, 0.11), "timber_red", rot_z=rot_z)
        g.add_box((wx, wy, z + 0.52), (w + 1.2, 0.07, 0.07), "timber_red", rot_z=rot_z)
        n = max(3, int(round(w / 1.5)))
        for i in range(n + 1):
            lx = -w * 0.5 + w * i / n
            px, py = l2w(cx, cy, rot_z, lx, sy * hd)
            g.add_box((px, py, z + 0.48), (0.10, 0.10, 0.86), "timber_red", rot_z=rot_z)
    for sx in (-1.0, 1.0):
        wx, wy = l2w(cx, cy, rot_z, sx * hw, 0.0)
        g.add_box((wx, wy, z + 0.08), (0.22, d + 1.2, 0.16), "marble_white", rot_z=rot_z)
        g.add_box((wx, wy, z + 0.88), (0.11, d + 1.2, 0.11), "timber_red", rot_z=rot_z)
        g.add_box((wx, wy, z + 0.52), (0.07, d + 1.2, 0.07), "timber_red", rot_z=rot_z)
        n = max(2, int(round(d / 1.5)))
        for i in range(n + 1):
            ly = -d * 0.5 + d * i / n
            px, py = l2w(cx, cy, rot_z, sx * hw, ly)
            g.add_box((px, py, z + 0.48), (0.10, 0.10, 0.86), "timber_red", rot_z=rot_z)


def add_steps_ramp(g, cx, cy, z0, span_w, depth, bay_w):
    """Central carved ramp (丹陛) over the front steps of a 1.05m Sumeru platform."""
    step_w = min(3.6, (span_w + 3.2) * 0.34)
    steps = 4
    step_d = 1.4
    d_p = depth + 2.8
    for i in range(steps):
        sh = 1.05 * (1.0 - i / steps)
        sy = cy - d_p * 0.5 - (i + 0.5) * (step_d / steps) - 0.02
        g.add_box((cx, sy, z0 + sh * 0.5 + 0.03), (1.12, step_d / steps + 0.02, sh + 0.02), "marble_aged")
    return step_w


def add_stone_lantern(g, x, y, z0):
    g.add_box((x, y, z0 + 0.13), (0.64, 0.64, 0.26), "marble_white")
    g.add_cylinder((x, y, z0 + 0.26 + 0.52), 0.14, 1.04, "marble_white", segments=8)
    g.add_box((x, y, z0 + 1.42), (0.80, 0.80, 0.14), "marble_aged")
    g.add_box((x, y, z0 + 1.74), (0.50, 0.50, 0.48), "marble_white")
    g.add_cone((x, y, z0 + 2.14), 0.56, 0.12, 0.34, "roof_gray", segments=4)
    g.add_sphere((x, y, z0 + 2.36), 0.11, (1.0, 1.0, 1.25), "bronze_gold", seg=8, ring=5)


def add_pavilion(g, cx, cy, z0=0.0, size=5.0, col_h=3.2, tile_mk="roof_gray",
                 trim_mk=None, rot_z=0.0, raised=0.55, double_eave=False):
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
    # stone bench rails on the four sides (坐凳栏杆)
    edge = size * 0.5 - 0.15
    for sx, sy, w_, d_ in ((0, -edge, size - 0.35, 0.30), (0, edge, size - 0.35, 0.30),
                           (-edge, 0, 0.30, size - 0.35), (edge, 0, 0.30, size - 0.35)):
        wx, wy = l2w(cx, cy, rot_z, sx, sy)
        g.add_box((wx, wy, base + 0.40), (w_, d_, 0.10), "timber_red", rot_z=rot_z)
        g.add_box((wx, wy, base + 0.16), (w_ * 0.96, d_ * 0.9, 0.08), "timber_red", rot_z=rot_z)
        for t in (-0.42, 0.0, 0.42):
            wx2, wy2 = l2w(cx, cy, rot_z, sx + (t * size if d_ < w_ else 0.0), sy + (t * size if w_ <= d_ else 0.0))
            g.add_box((wx2, wy2, base + 0.22), (0.09, 0.09, 0.44), "timber_red", rot_z=rot_z)
    return base


def add_wall_line(g, x1, y1, x2, y2, z0=0.0, h=2.8, thick=0.7, mat="wall_palace_red", cap="roof_gray"):
    dx, dy = x2 - x1, y2 - y1
    length = math.hypot(dx, dy)
    if length < 0.3:
        return
    ang = math.atan2(dy, dx)
    cx, cy = (x1 + x2) * 0.5, (y1 + y2) * 0.5
    # stone plinth, red wall body, tile cap with ridge
    g.add_box((cx, cy, z0 + 0.21), (length + 0.08, thick + 0.24, 0.42), "stone_bank", rot_z=ang)
    g.add_box((cx, cy, z0 + 0.42 + (h - 0.42) * 0.5), (length, thick, h - 0.42), mat, rot_z=ang)
    g.add_box((cx, cy, z0 + h + 0.10), (length + 0.5, thick + 0.7, 0.22), cap, rot_z=ang)
    g.add_box((cx, cy, z0 + h + 0.25), (length + 0.58, 0.18, 0.12), cap, rot_z=ang)
    # pilasters
    n = max(2, int(length // 6.5))
    for i in range(1, n):
        t = i / n - 0.5
        px, py = cx + t * length * math.cos(ang), cy + t * length * math.sin(ang)
        g.add_box((px, py, z0 + 0.42 + (h - 0.42) * 0.5), (0.52, thick + 0.14, h - 0.42), mat, rot_z=ang)


def add_enclosure_wall(g, cx, cy, w, d, z0=0.0, h=2.8, gap_south=0.0, gap_north=0.0,
                       gap_east=0.0, gap_west=0.0, mat="wall_palace_red", cap="roof_gray"):
    x0, x1 = cx - w / 2, cx + w / 2
    y0, y1 = cy - d / 2, cy + d / 2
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


def add_corridor_rich(g, p0, p1, z0=0.0, width=2.4, height=3.1,
                      tile_mk="roof_gray", trim_mk="glaze_green"):
    g.add_corridor(p0, p1, z0=z0, width=width, height=height, tile_mk=tile_mk, trim_mk=trim_mk)
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    length = math.hypot(dx, dy)
    if length < 0.5:
        return
    ang = math.atan2(dy, dx)
    cx, cy = (p0[0] + p1[0]) * 0.5, (p0[1] + p1[1]) * 0.5
    zb = z0 + 0.32
    for sy in (-width * 0.42, width * 0.42):
        wx, wy = l2w(cx, cy, ang, 0.0, sy)
        # eave fascia beam and low bench rail
        g.add_box((wx, wy, zb + height - 0.16), (length - 0.5, 0.11, 0.17), "eave_painted", rot_z=ang)
        g.add_box((wx, wy, zb + 0.50), (length - 0.7, 0.10, 0.10), "timber_red", rot_z=ang)
        g.add_box((wx, wy, zb + 0.26), (length - 0.7, 0.08, 0.08), "timber_red", rot_z=ang)
        nb = max(2, int(round(length / 1.5)))
        for i in range(nb + 1):
            lx = -length * 0.42 + (length * 0.84) * i / nb
            px, py = l2w(cx, cy, ang, lx, sy)
            g.add_box((px, py, zb + 0.25), (0.09, 0.09, 0.50), "timber_red", rot_z=ang)


def add_marble_bridge_rich(g, br):
    g.add_marble_bridge(br["x"], br["y"], z_water=br.get("z_water", -0.1),
                        span=br.get("span", 9.0), width=br.get("width", 3.4),
                        arch_rise=br.get("arch_rise", 1.45), rot_z=br.get("rot", 0.0))
    span = br.get("span", 9.0)
    width = br.get("width", 3.4)
    arch_rise = br.get("arch_rise", 1.45)
    z_water = br.get("z_water", -0.1)
    rot = br.get("rot", 0.0)
    cos_r, sin_r = math.cos(rot), math.sin(rot)
    steps = 9
    seg_w = span / steps + 0.18
    for i in range(steps):
        u = i / (steps - 1) - 0.5
        lx = u * span
        arch_z = z_water + 0.35 + arch_rise * (1.0 - (2.0 * u) ** 2)
        wx = br["x"] + lx * cos_r
        wy = br["y"] + lx * sin_r
        for sy in (-width * 0.46, width * 0.46):
            px = wx - sy * sin_r
            py = wy + sy * cos_r
            # top handrail + stone panel between posts
            g.add_box((px, py, arch_z + 0.86), (seg_w, 0.16, 0.14), "marble_white", rot_z=rot)
            g.add_box((px, py, arch_z + 0.60), (seg_w * 0.86, 0.08, 0.40), "marble_aged", rot_z=rot)


def add_bamboo_grove(g, spots, z0=0.0, seed=7, height=6.5):
    rng = random.Random(seed)
    for (x, y) in spots:
        for _ in range(5):
            ox, oy = rng.uniform(-0.9, 0.9), rng.uniform(-0.9, 0.9)
            h = height + rng.uniform(-1.0, 1.5)
            g.add_cylinder((x + ox, y + oy, z0 + h / 2), 0.065, h, "bark_brown", segments=6)
            for k in range(4):
                zz = z0 + h * (0.58 + 0.12 * k)
                g.add_sphere((x + ox + rng.uniform(-0.35, 0.35), y + oy + rng.uniform(-0.35, 0.35), zz),
                             rng.uniform(0.48, 0.66), (1.0, 1.0, 0.68), "bamboo_leaf", seg=7, ring=5)


def add_tree_cluster_rich(g, spots, style="pine", seed=42):
    rng = random.Random(seed)
    for x, y, z0 in spots:
        if style == "willow":
            h = rng.uniform(4.6, 6.8)
            g.add_cylinder((x, y, z0 + h * 0.32), rng.uniform(0.15, 0.22), h * 0.64, "bark_brown", segments=8)
            r = rng.uniform(1.8, 2.5)
            g.add_sphere((x, y, z0 + h * 0.76), r, (1.15, 1.05, 0.70), "willow_leaf", seg=10, ring=7)
            for k in range(7):
                ang = k * (2 * math.pi / 7) + rng.uniform(-0.2, 0.2)
                rr = r * rng.uniform(0.42, 0.56)
                g.add_sphere((x + math.cos(ang) * r * 0.80, y + math.sin(ang) * r * 0.80, z0 + h * 0.60),
                             rr, (0.55, 0.55, 1.30), "willow_leaf", seg=8, ring=6)
        elif style == "ginkgo":
            h = rng.uniform(5.4, 7.6)
            g.add_cylinder((x, y, z0 + h * 0.34), rng.uniform(0.17, 0.25), h * 0.68, "bark_brown", segments=8)
            r = rng.uniform(1.8, 2.6)
            g.add_sphere((x, y, z0 + h * 0.78), r, (1.0, 1.0, 1.05), "ginkgo_autumn", seg=10, ring=7)
            for k in range(3):
                ang = k * 2.1 + rng.uniform(0, 0.8)
                g.add_sphere((x + math.cos(ang) * r * 0.64, y + math.sin(ang) * r * 0.64, z0 + h * 0.66),
                             r * 0.62, (1.0, 1.0, 0.95), "ginkgo_autumn", seg=8, ring=6)
        else:
            h = rng.uniform(4.8, 7.4)
            g.add_cylinder((x, y, z0 + h * 0.30), rng.uniform(0.16, 0.24), h * 0.60, "bark_brown", segments=8)
            base_r = rng.uniform(1.75, 2.55)
            for k in range(4):
                zz = z0 + h * (0.50 + 0.125 * k)
                rr = base_r * (1.0 - 0.16 * k) * rng.uniform(0.9, 1.1)
                g.add_sphere((x + rng.uniform(-0.35, 0.35), y + rng.uniform(-0.35, 0.35), zz),
                             rr, (1.25, 1.10, 0.52), "pine_leaf", seg=9, ring=6)
            g.add_sphere((x, y, z0 + h * 0.98), base_r * 0.32, (1.1, 1.1, 0.8), "pine_leaf", seg=8, ring=5)
        # low shrub companions
        leaf = "pine_leaf" if style == "pine" else ("ginkgo_autumn" if style == "ginkgo" else "willow_leaf")
        for _ in range(2):
            ang = rng.uniform(0, 2 * math.pi)
            d = rng.uniform(1.3, 2.5)
            s_r = rng.uniform(0.55, 0.95)
            g.add_sphere((x + math.cos(ang) * d, y + math.sin(ang) * d, z0 + s_r * 0.56),
                         s_r, (1.25, 1.15, 0.76), leaf, seg=8, ring=5)


def add_rockery_rich(g, cx, cy, z0=0.0, spread=4.0, height=3.2, seed=11):
    rng = random.Random(seed)
    g.add_sphere((cx, cy, z0 + height * 0.18), spread * 1.05, (1.0, 0.82, 0.36), "rock_taihu", seg=10, ring=6)
    for i in range(12):
        ang = rng.uniform(0, 2 * math.pi)
        rad = rng.uniform(0, spread * 0.78)
        rr = rng.uniform(height * 0.26, height * 0.52)
        zz = z0 + rng.uniform(0.36, 1.02) * height * 0.58
        g.add_sphere((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad * 0.72, zz),
                     rr, (1.0, 0.88, rng.uniform(1.05, 1.55)), "rock_taihu", seg=8, ring=6)


def add_field_patch_rich(g, x, y, w, d, z0=0.0):
    g.add_box((x, y, z0 + 0.03), (w, d, 0.08), "grass")
    rows = max(4, int(round(d / 1.5)))
    for i in range(rows):
        yy = y - d / 2 + (i + 0.5) * d / rows
        g.add_box((x, yy, z0 + 0.10), (w * 0.94, d / rows * 0.42, 0.10), "crop_green")
        if i % 2 == 0:
            g.add_box((x, yy, z0 + 0.13), (w * 0.90, d / rows * 0.16, 0.05), "crop_gold")


def rect_hit(px, py, r, pad=0.0):
    return abs(px - r["x"]) < r["w"] * 0.5 + pad and abs(py - r["y"]) < r["d"] * 0.5 + pad


def water_blocks(px, py, spec, water_top):
    for sec in ("land", "bank", "boxes", "fields", "paving"):
        for r in spec.get(sec, []):
            if rect_hit(px, py, r, 1.4):
                return True
    for h in spec.get("halls", []):
        if h.get("kind") == "pavilion":
            rad = h.get("size", 5.0) * 0.5 + 2.2
        else:
            sp = h.get("bays", 3) * h.get("bay_w", 3.5) + 3.2
            dp = h.get("depth", 8.0) + 2.8
            rad = 0.5 * math.hypot(sp, dp)
        if (px - h["x"]) ** 2 + (py - h["y"]) ** 2 < rad * rad:
            return True
    for b in spec.get("bridges", []):
        if (px - b["x"]) ** 2 + (py - b["y"]) ** 2 < (b.get("span", 9) * 0.5 + 2.0) ** 2:
            return True
    return False


def dress_water(g, spec):
    seed = 20261224 + sum(ord(c) for c in spec.get("id", ""))
    rng = random.Random(seed)
    for w in spec.get("water", []):
        wt = w["z"] + w["h"] * 0.5
        x0, x1 = w["x"] - w["w"] * 0.5 + 1.5, w["x"] + w["w"] * 0.5 - 1.5
        y0, y1 = w["y"] - w["d"] * 0.5 + 1.5, w["y"] + w["d"] * 0.5 - 1.5
        if x1 <= x0 or y1 <= y0:
            continue
        placed = 0
        tries = 0
        while placed < 12 and tries < 260:
            tries += 1
            px, py = rng.uniform(x0, x1), rng.uniform(y0, y1)
            if water_blocks(px, py, spec, wt):
                continue
            for _ in range(3):
                ox, oy = rng.uniform(-1.7, 1.7), rng.uniform(-1.7, 1.7)
                rr = rng.uniform(0.30, 0.62)
                g.add_cylinder((px + ox, py + oy, wt + 0.03), rr, 0.05, "lotus_leaf", segments=7)
            if placed % 3 == 0:
                for k in range(4):
                    ox, oy = rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5)
                    g.add_cylinder((px + ox, py + oy, wt + 0.55), 0.04, 1.1 + rng.uniform(0, 0.4), "lotus_leaf", segments=5)
            placed += 1


def build_far_env(env, spec):
    rng = random.Random(4099 + sum(ord(c) for c in spec.get("id", "")))
    env.add_box((0.0, 0.0, -0.64), (1300.0, 1300.0, 0.5), "grass")
    extent = 90.0
    for sec in ("water", "land"):
        for r in spec.get(sec, []):
            extent = max(extent, abs(r["x"]) + r["w"] * 0.5, abs(r["y"]) + r["d"] * 0.5)
    base_r = extent + 45.0
    layers = [
        (12, base_r, base_r + 65, 10, 18, "far_hill_near", 34, 58),
        (10, base_r + 120, base_r + 210, 22, 38, "far_hill_mid", 55, 92),
        (8, base_r + 280, base_r + 400, 40, 68, "far_hill_far", 90, 150),
    ]
    for count, rmin, rmax, hmin, hmax, mat, wmin, wmax in layers:
        for i in range(count):
            ang = (i + rng.uniform(-0.34, 0.34)) * 2.0 * math.pi / count
            rad = rng.uniform(rmin, rmax)
            hx, hy = math.cos(ang) * rad, math.sin(ang) * rad
            env.add_sphere((hx, hy, -5.0), 1.0,
                           (rng.uniform(wmin, wmax), rng.uniform(wmin, wmax) * rng.uniform(0.7, 0.95), rng.uniform(hmin, hmax)),
                           mat, seg=24, ring=12)


def build_far_env_mats(mats):
    mats["far_hill_near"] = make_pbr_mat("Far_Hill_Near", (0.20, 0.32, 0.22), roughness=0.92, noise_scale=1.4, noise_strength=0.14)
    mats["far_hill_mid"] = make_pbr_mat("Far_Hill_Mid", (0.30, 0.42, 0.34), roughness=0.94, noise_scale=1.0, noise_strength=0.10)
    mats["far_hill_far"] = make_pbr_mat("Far_Hill_Far", (0.45, 0.55, 0.52), roughness=0.96)


def add_plaque_plane(name, center, width, height, rot_z, mat):
    """Create a UV-mapped vertical plaque plane facing local -Y, textured with plaque_main."""
    cx, cy, cz = center
    c, s = math.cos(rot_z), math.sin(rot_z)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    hw, hh = width * 0.5, height * 0.5
    local = [(-hw, 0.0, -hh), (hw, 0.0, -hh), (hw, 0.0, hh), (-hw, 0.0, hh)]
    vs = [bm.verts.new(Vector((cx + lx * c - ly * s, cy + lx * s + ly * c, cz + lz))) for lx, ly, lz in local]
    f = bm.faces.new(vs)
    for loop, coord in zip(f.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
        loop[uv].uv = coord
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    return obj


# ---------------------------------------------------------------------------
# scene assembly
# ---------------------------------------------------------------------------

def finalize_nonempty(grp):
    """Finalize MeshGroup only if it contains geometry; otherwise free bmesh cleanly."""
    if len(grp.bm.verts) > 0:
        return grp.finalize()
    grp.bm.free()
    return None


def build_scene(spec, mats):
    # Opaque solid PBR foliage/crop mats avoid alpha-clip artifacts on primitive spheres/cylinders/boxes
    mats["bamboo_leaf"] = make_pbr_mat("Bamboo_Foliage", (0.14, 0.28, 0.11), roughness=0.78)
    mats["lotus_leaf"] = make_pbr_mat("Lotus_Pad", (0.11, 0.25, 0.10), roughness=0.68)
    mats["crop_green"] = make_pbr_mat("Field_Crop_Green", (0.18, 0.30, 0.10), roughness=0.86)
    mats["crop_gold"] = make_pbr_mat("Field_Crop_Gold", (0.48, 0.38, 0.12), roughness=0.84)

    # Semantic top-level MeshGroups aligned with src/utils/threeViewer.js growthKindOf()
    g_water = MeshGroup("Terrain_Water", mats)
    g_ground = MeshGroup("Terrain_Ground", mats)
    g_corridors = MeshGroup("Bldg_Corridors", mats)
    g_walls = MeshGroup("Bldg_Walls", mats)
    g_bridges = MeshGroup("Bldg_Bridges", mats)
    g_decor = MeshGroup("Bldg_Decor", mats)
    g_rockery = MeshGroup("Landscape_Rockery", mats)
    g_trees = MeshGroup("Landscape_Trees", mats)
    g_flora = MeshGroup("Landscape_WaterFlora", mats)

    plane_specs = []
    halls = spec.get("halls", [])

    # pick main hall for plaque + ramp/lanterns
    main_idx = None
    best = -1.0
    for idx, h in enumerate(halls):
        if h.get("kind") == "pavilion":
            score = h.get("size", 4.0) ** 2
        else:
            score = h.get("bays", 3) * h.get("bay_w", 3.5) * h.get("depth", 7.5)
            score *= 1.9 if h.get("kind") in ("double", "triple") else 1.0
        if score > best:
            best, main_idx = score, idx

    # Stage 0: terrain & water
    for w in spec.get("water", []):
        g_water.add_box((w["x"], w["y"], w["z"]), (w["w"], w["d"], w["h"]), w.get("mat", "water_lake"))
    for b in spec.get("land", []):
        g_ground.add_box((b["x"], b["y"], b["z"]), (b["w"], b["d"], b["h"]), b.get("mat", "grass"))
    for b in spec.get("bank", []):
        g_ground.add_box((b["x"], b["y"], b["z"]), (b["w"], b["d"], b["h"]), b.get("mat", "stone_bank"))
    for b in spec.get("paving", []):
        g_ground.add_box((b["x"], b["y"], b["z"]), (b["w"], b["d"], b["h"]), b.get("mat", "paving_court"))

    # Stage 1: halls (each structure in its own top-level node for staged assembly)
    hall_groups = []
    for idx, h in enumerate(halls):
        is_main = (idx == main_idx) and h.get("kind") != "pavilion"
        kind = h.get("kind", "hall")
        z0 = h.get("z0", 0.0)
        cx, cy = h["x"], h["y"]
        name = spec.get("name", "") if is_main else ""
        if is_main:
            g_name = "Bldg_Main_Hall"
        elif kind == "pavilion":
            g_name = f"Bldg_Pavilion_{idx + 1}"
        else:
            g_name = f"Bldg_Hall_{idx + 1}"
        g_hall = MeshGroup(g_name, mats)
        hall_groups.append(g_hall)

        if kind == "pavilion":
            add_pavilion(g_hall, cx, cy, z0=z0, size=h.get("size", 5.0), col_h=h.get("col_h", 3.2),
                         tile_mk=h.get("tile", "roof_gray"), trim_mk=h.get("trim"),
                         rot_z=h.get("rot", 0.0), raised=h.get("raised", 0.55),
                         double_eave=h.get("double_eave", False))
            continue
        bays = h.get("bays", 5)
        bay_w = h.get("bay_w", 3.8)
        depth = h.get("depth", 9.0)
        col_h = h.get("col_h", 3.6)
        span_w = bays * bay_w
        rot = h.get("rot", 0.0)
        tile = h.get("tile", "glaze_yellow")
        trim = h.get("trim")
        rolled = h.get("rolled", False)
        if kind == "double":
            top_z, up_z, up_w, up_d, up_h = add_double_eave_hall(
                g_hall, cx, cy, z0=z0, bays=bays, bay_w=bay_w, depth=depth, col_h=col_h,
                tile_mk=tile, trim_mk=trim, rolled=rolled, rot_z=rot,
                upper_scale=h.get("upper_scale", 0.62))
            add_facade_detail(g_hall, cx, cy, top_z, span_w, depth, bays, col_h, rot)
            add_facade_detail(g_hall, cx, cy, up_z, up_w, up_d, bays, up_h, rot)
            add_balcony(g_hall, cx, cy, up_z, up_w, up_d, rot)
            add_plaque(g_hall, plane_specs, cx, cy, top_z, depth, col_h, span_w, rot, is_main, name)
        elif kind == "triple":
            top_z, z2, w2, d2, h2, z3, w3, d3, h3, b3 = add_three_eave_hall(
                g_hall, cx, cy, z0=z0, bays=bays, bay_w=bay_w, depth=depth, col_h=col_h,
                tile_mk=tile, trim_mk=trim, rolled=rolled, rot_z=rot)
            add_facade_detail(g_hall, cx, cy, top_z, span_w, depth, bays, col_h, rot)
            add_facade_detail(g_hall, cx, cy, z2, w2, d2, bays, h2, rot)
            add_facade_detail(g_hall, cx, cy, z3, w3, d3, b3, h3, rot)
            add_balcony(g_hall, cx, cy, z2, w2, d2, rot)
            add_balcony(g_hall, cx, cy, z3, w3, d3, rot)
            add_plaque(g_hall, plane_specs, cx, cy, top_z, depth, col_h, span_w, rot, is_main, name)
        else:
            top_z = g_hall.add_courtyard_hall(cx, cy, z0=z0, bays=bays, bay_w=bay_w, depth=depth,
                                              col_h=col_h, tile_mk=tile, trim_mk=trim, rolled=rolled, rot_z=rot)
            add_facade_detail(g_hall, cx, cy, top_z, span_w, depth, bays, col_h, rot)
            add_plaque(g_hall, plane_specs, cx, cy, top_z, depth, col_h, span_w, rot, is_main, name)
        if is_main:
            step_w = add_steps_ramp(g_hall, cx, cy, z0, span_w, depth, bay_w)
            d_p = depth + 2.8
            for sx in ((-1.0, 1.0) if abs(rot) < 0.1 else ()):
                lxp, lyp = cx + sx * (step_w * 0.5 + 1.9), cy - d_p * 0.5 - 1.05
                clash = False
                for j, oh in enumerate(halls):
                    if j == idx:
                        continue
                    if oh.get("kind") == "pavilion":
                        rad = oh.get("size", 5.0) * 0.5 + 3.0
                    else:
                        rad = 0.5 * math.hypot(oh.get("bays", 3) * oh.get("bay_w", 3.5) + 3.2, oh.get("depth", 8.0) + 2.8) + 1.0
                    if (lxp - oh["x"]) ** 2 + (lyp - oh["y"]) ** 2 < rad * rad:
                        clash = True
                        break
                if not clash:
                    add_stone_lantern(g_hall, lxp, lyp, z0)

    # corridors
    for c in spec.get("corridors", []):
        add_corridor_rich(g_corridors, (c["p0"][0], c["p0"][1]), (c["p1"][0], c["p1"][1]), z0=c.get("z0", 0.0),
                          width=c.get("width", 2.4), height=c.get("height", 3.1),
                          tile_mk=c.get("tile", "roof_gray"), trim_mk=c.get("trim", "glaze_green"))

    # walls
    for wl in spec.get("wall_lines", []):
        add_wall_line(g_walls, wl[0], wl[1], wl[2], wl[3], z0=wl[4] if len(wl) > 4 else 0.0,
                      h=wl[5] if len(wl) > 5 else 2.8)
    for en in spec.get("enclosures", []):
        add_enclosure_wall(g_walls, en["x"], en["y"], en["w"], en["d"], z0=en.get("z0", 0.0),
                           h=en.get("h", 2.8), gap_south=en.get("gap_south", 0.0),
                           gap_north=en.get("gap_north", 0.0), gap_east=en.get("gap_east", 0.0),
                           gap_west=en.get("gap_west", 0.0))

    # bridges
    for br in spec.get("bridges", []):
        add_marble_bridge_rich(g_bridges, br)

    # Stage 2: planting & rocks (feathered trees via ymy_kit)
    for t in spec.get("trees", []):
        g_trees.add_tree_cluster([tuple(s) for s in t["spots"]], style=t.get("style", "pine"), seed=t.get("seed", 42))
    for bm in spec.get("bamboo", []):
        add_bamboo_grove(g_trees, [tuple(s) for s in bm["spots"]], z0=bm.get("z0", 0.0),
                         seed=bm.get("seed", 7), height=bm.get("height", 6.5))
    for rk in spec.get("rockery", []):
        add_rockery_rich(g_rockery, rk["x"], rk["y"], z0=rk.get("z0", 0.0), spread=rk.get("spread", 4.0),
                         height=rk.get("height", 3.2), seed=rk.get("seed", 11))

    # route extra primitives to terrain vs building decor by material
    terrain_mats = {"paving_court", "grass", "stone_bank", "water_lake"}
    for b in spec.get("boxes", []):
        tgt = g_ground if b.get("mat") in terrain_mats else g_decor
        tgt.add_box((b["x"], b["y"], b["z"]), (b["w"], b["d"], b["h"]), b["mat"], rot_z=b.get("rot", 0.0))
    for cy_ in spec.get("cylinders", []):
        tgt = g_ground if cy_.get("mat") in terrain_mats else g_decor
        tgt.add_cylinder((cy_["x"], cy_["y"], cy_["z"]), cy_["r"], cy_["h"], cy_["mat"],
                         segments=cy_.get("seg", 24), rot_x=cy_.get("rot_x", 0.0))
    for sp in spec.get("spheres", []):
        tgt = g_ground if sp.get("mat") in terrain_mats else g_decor
        tgt.add_sphere((sp["x"], sp["y"], sp["z"]), sp["r"], sp.get("scale", [1.0, 1.0, 1.0]),
                       sp["mat"], seg=sp.get("seg", 12), ring=sp.get("ring", 8))
    for cn in spec.get("cones", []):
        tgt = g_ground if cn.get("mat") in terrain_mats else g_decor
        tgt.add_cone((cn["x"], cn["y"], cn["z"]), cn["r1"], cn["r2"], cn["h"], cn["mat"], segments=cn.get("seg", 12))
    for fd in spec.get("fields", []):
        add_field_patch_rich(g_ground, fd["x"], fd["y"], fd["w"], fd["d"], z0=fd.get("z0", 0.0))
    dress_water(g_flora, spec)

    for grp in (g_water, g_ground, *hall_groups, g_corridors, g_walls, g_bridges, g_decor, g_rockery, g_trees, g_flora):
        finalize_nonempty(grp)

    # textured plaque planes
    if plane_specs and "plaque_main" in mats:
        for nm, center, w, hgt, rot in plane_specs:
            add_plaque_plane(nm, center, w, hgt, rot, mats["plaque_main"])

    # hero-only distant environment (excluded from GLB)
    env = MeshGroup("Scene_Far_Env", mats)
    build_far_env(env, spec)
    env_obj = env.finalize()
    env_obj.hide_render = True
    return env_obj


def run_one(sid, args):
    if sid in STANDALONE_SCRIPTS:
        standalone = STANDALONE_SCRIPTS[sid]
        out_p = Path(args.out)
        if out_p.suffix.lower() == ".glb":
            out_p.parent.mkdir(parents=True, exist_ok=True)
            glb_path = out_p
        else:
            out_p.mkdir(parents=True, exist_ok=True)
            glb_path = out_p / f"{sid}.glb"
        cmd = [
            bpy.app.binary_path,
            "--background",
            "--python",
            str(standalone),
            "--",
            "--out",
            str(glb_path),
            "--renders",
            str(args.renders),
        ]
        if args.glb_only:
            cmd.append("--glb-only")
        print(f"[REFINE37] delegate {sid} -> {standalone.name}", flush=True)
        subprocess.run(cmd, check=True)
        return

    spec = load_spec(sid)
    clear_scene()
    tmpdir = tempfile.mkdtemp(prefix=f"ymy37_{sid}_")
    plaque_png = make_plaque_png(sid, spec.get("name", sid), tmpdir)
    mats = build_standard_palette(plaque_path=plaque_png)
    build_far_env_mats(mats)
    env_obj = build_scene(spec, mats)

    out_p = Path(args.out)
    if out_p.suffix.lower() == ".glb":
        out_p.parent.mkdir(parents=True, exist_ok=True)
        glb_path = out_p
    else:
        out_p.mkdir(parents=True, exist_ok=True)
        glb_path = out_p / f"{sid}.glb"
    export_glb(glb_path)

    if not args.glb_only:
        env_obj.hide_render = False
        cam = spec["camera"]
        hero = add_camera("Cam_Hero", cam["hero"][0], cam["hero"][1], lens=cam.get("lens", 35.0))
        front = add_camera("Cam_Front", cam["front"][0], cam["front"][1], ortho_scale=cam.get("front_ortho", 80.0))
        side = add_camera("Cam_Side", cam["side"][0], cam["side"][1], ortho_scale=cam.get("side_ortho", 80.0))
        oblique = add_camera("Cam_Oblique", cam["oblique"][0], cam["oblique"][1], ortho_scale=cam.get("oblique_ortho", 90.0))
        render_standard_views(Path(args.renders), sid, hero, front, side, oblique,
                              hero_samples=args.hero_samples, studio_samples=args.studio_samples,
                              studio_hide=[env_obj])


def main():
    args = parse_args()
    if args.all:
        ids = IDS
    elif args.ids:
        ids = [s.strip() for s in args.ids.split(",") if s.strip()]
    elif args.id:
        ids = [args.id]
    else:
        raise SystemExit("请指定 --id / --ids / --all")
    for sid in ids:
        if sid not in IDS:
            raise SystemExit(f"未知场景：{sid}")
        print(f"[REFINE37] start {sid}", flush=True)
        run_one(sid, args)
        print(f"[REFINE37] done {sid}", flush=True)


if __name__ == "__main__":
    main()
