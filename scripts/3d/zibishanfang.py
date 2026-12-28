#!/usr/bin/env python3
"""
紫碧山房（zibishanfang）—— 圆明园数字复原计划 · 全环境三维底稿
2026-12-28 依《圆明园百景图志》本景条目（第 118–123 页）乾隆中期平面图与张宝成复原图格局重制。

格局（图二平面图，上北下南）：
  南面河池，宫门三间南向、前临河池设码头 → 过山石磴道为内宫门「紫碧山房」三间
  → 中庭东西叠落游廊 → 横云堂（前殿三间，歇山顶）→ 乐在人和（后大殿五间两层，居全园中轴最高处）
  西池：澄素楼（南向三间二层楼，四围出廊，居池中石台，东有石桥通岸，岸边牌楼）；含余清（西南角三间敞厅，临河池）
  西北角山脊西端：引溪亭（四方单檐，引溪入园处）；东北山脊：霁华楼、坐霄汉、六方亭
  东侧山坡：翼翠亭（八角）、纳翠轩、石帆室（三面峭壁）、景晖楼（东西向两层高台楼）、学圃、丰乐轩（东南隅）
  西北两面倚园墙，土山、太湖石峰、松、垂柳、粉墙。

运行：
  blender --background --python scripts/3d/zibishanfang.py -- --glb-only --out /tmp/ymy_rework/zibishanfang/models/zibishanfang.glb
  blender --background --python scripts/3d/zibishanfang.py -- --out /tmp/ymy_rework/zibishanfang/models/zibishanfang.glb --renders /tmp/ymy_rework/zibishanfang/images/3d --samples 20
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
from ymy_kit.materials import make_pbr_mat

REPO_ROOT = SCRIPT_DIR.parents[1]
PUBLIC_DIR = REPO_ROOT / "public"
WATER_TOP = -0.02


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description="紫碧山房 三维复原底稿")
    ap.add_argument("--glb-only", action="store_true", help="只导出 GLB，不渲染")
    ap.add_argument("--out", default=str(PUBLIC_DIR / "models" / "zibishanfang.glb"), help="GLB 输出路径")
    ap.add_argument("--renders", default=str(PUBLIC_DIR / "images" / "3d"), help="渲染输出目录")
    ap.add_argument("--samples", type=int, default=24, help="hero 渲染采样")
    return ap.parse_args(argv)


def add_extra_mats(mats):
    mats["hill_grass"] = make_pbr_mat("Hill_Grass", (0.20, 0.40, 0.15), roughness=0.90, noise_scale=1.4, noise_strength=0.30)
    mats["field_crop"] = make_pbr_mat("Field_Crop", (0.36, 0.46, 0.16), roughness=0.85, noise_scale=4.0, noise_strength=0.22)
    mats["field_soil"] = make_pbr_mat("Field_Soil", (0.46, 0.38, 0.26), roughness=0.90, noise_scale=3.0, noise_strength=0.15)
    mats["blossom_white"] = make_pbr_mat("Blossom_White", (0.90, 0.88, 0.84), roughness=0.80, noise_scale=3.0, noise_strength=0.08)
    return mats


# ----------------------------------------------------------------------------
# 助手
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


def add_two_storey(g, cx, cy, z0=0.0, bays=3, bay_w=3.2, depth=6.0, col_h=3.3,
                   tile_mk="roof_gray", trim_mk=None, rolled=True, rot_z=0.0, upper_scale=0.84):
    """两层楼：下层柱网 + 腰檐 + 上层收进 + 顶檐（卷棚/歇山）。"""
    span_w = bays * bay_w
    top = g.add_xumizuo_platform(cx, cy, z0, span_w + 3.0, depth + 2.6, h=1.05, balustrades=(bays >= 5))
    g.add_column_grid(cx, cy, top, span_w, depth, bays, col_h=col_h, rot_z=rot_z)
    g.add_eave_bracket_band(cx, cy, top + col_h, span_w, depth, bays, rot_z=rot_z)
    g.add_qing_roof(cx, cy, top + col_h, span_w, depth, ridge_h=1.05, tile_mk=tile_mk, trim_mk=trim_mk,
                    rolled=True, rot_z=rot_z, skip_ridge=True)
    z2 = top + col_h + 0.55
    w2, d2 = span_w * upper_scale, depth * upper_scale
    h2 = col_h * 0.78
    g.add_column_grid(cx, cy, z2, w2, d2, bays, col_h=h2, rot_z=rot_z)
    g.add_eave_bracket_band(cx, cy, z2 + h2, w2, d2, bays, rot_z=rot_z)
    g.add_qing_roof(cx, cy, z2 + h2, w2, d2, ridge_h=max(1.4, d2 * 0.32), tile_mk=tile_mk, trim_mk=trim_mk,
                    rolled=rolled, rot_z=rot_z)
    return top, z2 + h2


def add_poly_pavilion(g, cx, cy, z0=0.0, sides=8, radius=2.4, col_h=3.0, tile_mk="roof_gray", trim_mk="glaze_green"):
    """八角 / 六角亭：多边形须弥台基 + 周圈柱 + 攒尖檐 + 宝顶。"""
    g.add_cylinder((cx, cy, z0 + 0.26), radius + 1.15, 0.52, "marble_white", segments=sides)
    pz = z0 + 0.52
    for k in range(sides):
        a = k * 2.0 * math.pi / sides + math.pi / sides
        g.add_cylinder((cx + math.cos(a) * radius, cy + math.sin(a) * radius, pz + col_h * 0.5), 0.13, col_h,
                       "timber_red", segments=8)
    g.add_cylinder((cx, cy, pz + col_h - 0.10), radius + 0.42, 0.28, "eave_painted", segments=sides)
    g.add_cone((cx, cy, pz + col_h + 1.20), radius + 1.25, 0.14, 2.45, tile_mk, segments=sides)
    g.add_cylinder((cx, cy, pz + col_h + 2.70), 0.20, 0.60, "bronze_gold", segments=8)
    g.add_sphere((cx, cy, pz + col_h + 3.10), 0.26, (1.0, 1.0, 1.15), "bronze_gold", seg=9, ring=6)


def add_square_pavilion(g, cx, cy, z0=0.0, size=4.0, col_h=3.1, tile_mk="roof_gray", trim_mk="glaze_green", rot_z=0.0):
    g.add_xumizuo_platform(cx, cy, z0, size + 1.9, size + 1.9, h=0.55, balustrades=False)
    base = z0 + 0.55
    g.add_column_grid(cx, cy, base, size, size, 1, col_h=col_h, col_r=0.15, rot_z=rot_z)
    g.add_eave_bracket_band(cx, cy, base + col_h, size, size, 1, rot_z=rot_z)
    g.add_pyramid_roof(cx, cy, base + col_h, size, ridge_h=size * 0.62, tile_mk=tile_mk, trim_mk=trim_mk, rot_z=rot_z)
    return base


def add_wall_line(g, x1, y1, x2, y2, z0=0.5, h=3.0, thick=0.7, mat="wall_white", cap="roof_gray"):
    """宫墙/粉墙：墙身 + 瓦顶墙帽。"""
    dx, dy = x2 - x1, y2 - y1
    length = math.hypot(dx, dy)
    if length < 0.3:
        return
    ang = math.atan2(dy, dx)
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    g.add_box((cx, cy, z0 + h / 2), (length, thick, h), mat, rot_z=ang)
    g.add_box((cx, cy, z0 + h + 0.13), (length + 0.5, thick + 0.7, 0.28), cap, rot_z=ang)


def pine_tree(g, x, y, z0, h=6.5, r=2.0, seed=0):
    rng = random.Random(seed)
    g.add_cylinder((x, y, z0 + h * 0.30), 0.18, h * 0.60, "bark_brown", segments=7)
    for i in range(3):
        zz = z0 + h * (0.52 + 0.15 * i)
        rr = r * (1.0 - 0.22 * i)
        g.add_sphere((x + rng.uniform(-0.4, 0.4), y + rng.uniform(-0.4, 0.4), zz), rr,
                     (1.16, 1.05, 0.55), "pine_leaf", seg=10, ring=6)


def willow_tree(g, x, y, z0, h=6.2, r=2.1, seed=0):
    rng = random.Random(seed)
    g.add_cylinder((x, y, z0 + h * 0.30), 0.17, h * 0.60, "bark_brown", segments=7)
    g.add_sphere((x, y, z0 + h * 0.72), r * 0.92, (1.12, 1.05, 0.72), "willow_leaf", seg=10, ring=7)
    for k in range(5):
        ang = k * (math.pi * 2.0 / 5.0) + rng.uniform(-0.2, 0.2)
        g.add_sphere((x + math.cos(ang) * r * 0.56, y + math.sin(ang) * r * 0.56, z0 + h * 0.60),
                     r * 0.48, (0.95, 0.95, 0.92), "willow_leaf", seg=8, ring=6)


def taihu_rock(g, x, y, z0, w, h, seed=0):
    """太湖石峰：上下两叠的瘦长球体。"""
    rng = random.Random(seed)
    g.add_sphere((x, y, z0 + h * 0.34), w * 0.5, (1.0, 0.82, h * 0.68 / (w * 0.5)), "rock_taihu", seg=9, ring=6)
    g.add_sphere((x + rng.uniform(-0.22, 0.22) * w, y + rng.uniform(-0.18, 0.18) * w, z0 + h * 0.76),
                 w * 0.30, (1.0, 0.82, h * 0.48 / (w * 0.30)), "rock_taihu", seg=8, ring=6)


def land(g, cx, cy, w, d, top=0.5, mk="grass"):
    g.add_box((cx, cy, top - 0.43), (w, d, 0.86), mk)


def water(g, cx, cy, w, d, top=WATER_TOP, rot_z=0.0):
    g.add_box((cx, cy, top - 0.25), (w, d, 0.5), "water_lake", rot_z=rot_z)


def add_field_patch(g, cx, cy, w, d, z0=0.5, rows=6, rot_z=0.0):
    g.add_box((cx, cy, z0 + 0.03), (w, d, 0.10), "field_soil", rot_z=rot_z)
    for i in range(rows):
        off = (i + 0.5) * d / rows - d / 2
        g.add_box((cx - off * math.sin(rot_z), cy + off * math.cos(rot_z), z0 + 0.11),
                  (w * 0.9, d / rows * 0.5, 0.10), "field_crop", rot_z=rot_z)


# ----------------------------------------------------------------------------
# 场景
# ----------------------------------------------------------------------------
HILLS = [  # (cx, cy, cz, r, sx, sy, sz) —— 东侧与东北人工土山
    (23.0, 20.0, 0.4, 13.0, 1.05, 0.95, 0.50),
    (31.0, 8.0, 0.4, 11.0, 1.05, 1.00, 0.46),
    (24.0, 32.0, 0.4, 12.0, 1.15, 0.90, 0.45),
    (14.0, 36.0, 0.4, 10.0, 1.10, 0.80, 0.42),
    (-28.0, 36.0, 0.4, 10.0, 1.10, 0.85, 0.36),
]


def hill_surface(x, y):
    best = 0.5
    for (mx, my, mz, mr, sx, sy, sz) in HILLS:
        q = 1.0 - ((x - mx) / (mr * sx)) ** 2 - ((y - my) / (mr * sy)) ** 2
        if q > 0:
            best = max(best, mz + mr * sz * math.sqrt(q))
    return best


def build(mats):
    env = MeshGroup("Terrain_Water", mats)
    trees = MeshGroup("Landscape_Trees", mats)
    rocks = MeshGroup("Landscape_Rocks", mats)

    # ---------- 1. 水体与台地 ----------
    water(env, 4, -42, 124, 20)                       # 南面河池：y -52..-32
    water(env, -31, -6, 22, 52)                       # 西池：x -42..-20, y -32..20
    water(env, -38.0, 26.0, 4.6, 18.0, rot_z=0.42)    # 引溪：自西北角入园入池
    land(env, 2, -25, 40, 16, 0.5)                    # 宫门区前庭：x -18..22, y -33..-17
    land(env, 0, -6, 40, 22, 1.6)                     # 中层台地：x -20..20, y -17..5
    land(env, 0, 12, 38, 16, 3.0)                     # 上层台地：x -19..19, y 4..20
    land(env, 0, 33, 104, 28, 0.5)                    # 北部山地：y 19..47
    land(env, -48, -6, 12, 54, 0.5)                   # 西岸：x -54..-42, y -33..21
    land(env, 35, 2, 26, 44, 0.5)                     # 东侧山坡地：x 22..48, y -20..24
    land(env, -45, 34, 16, 12, 0.5)                   # 西北角山脊（引溪亭、溪源）
    # 驳岸
    for cx, cy, sx, sy in [(0, -32.9, 40.4, 1.0), (22.0, -27, 1.0, 12), (-18.2, -8.5, 1.0, 17), (-42.2, -6, 1.0, 52)]:
        env.add_box((cx, cy, 0.20), (sx, sy, 0.72), "stone_bank")
    for (mx, my, mz, mr, sx, sy, sz) in HILLS:
        env.add_sphere((mx, my, mz), mr, (sx, sy, sz), "hill_grass", seg=18, ring=10)

    # ---------- 2. 中轴：宫门 → 紫碧山房（内宫门）→ 横云堂 → 乐在人和 ----------
    g = MeshGroup("Bldg_Gate", mats)
    g.add_courtyard_hall(0, -30.0, z0=0.5, bays=3, bay_w=3.4, depth=5.8, col_h=3.25,
                         tile_mk="roof_gray", trim_mk="roof_gray", rolled=False)
    for sx in (-6.9, 6.9):
        g.add_courtyard_hall(sx, -30.2, z0=0.5, bays=3, bay_w=2.5, depth=4.2, col_h=2.7,
                             tile_mk="roof_gray", trim_mk="roof_gray", rolled=True)
    # 码头石阶：自宫门前入水
    for i in range(6):
        g.add_box((0, -33.6 - i * 0.62, 0.42 - i * 0.09), (4.6, 0.66, 0.14), "marble_white")
    g.finalize()

    g = MeshGroup("Bldg_Neigongmen", mats)
    g.add_courtyard_hall(0, -13.4, z0=1.6, bays=3, bay_w=3.5, depth=5.8, col_h=3.45,
                         tile_mk="roof_gray", trim_mk="roof_gray", rolled=False)
    g.finalize()
    add_plaque_board("Plaque_Zibishanfang", (0, -13.4 - 2.95, 1.6 + 1.05 + 3.45 - 0.55), 3.1, 0.78, mats)

    g = MeshGroup("Bldg_Hengyuntang", mats)
    g.add_courtyard_hall(0, 0.4, z0=1.6, bays=3, bay_w=3.7, depth=7.6, col_h=3.55,
                         tile_mk="roof_gray", trim_mk="roof_gray", rolled=False)
    g.finalize()

    g = MeshGroup("Bldg_LezaiRenhe", mats)
    add_two_storey(g, 0, 13.6, z0=3.0, bays=5, bay_w=3.6, depth=8.6, col_h=3.8,
                   tile_mk="roof_gray", trim_mk="roof_gray", rolled=True, upper_scale=0.86)
    g.finalize()

    g = MeshGroup("Arch_Corridors_Axis", mats)
    for sx in (-8.3, 8.3):
        g.add_corridor((sx, -12.0), (sx, -4.6), z0=1.6, width=2.1, height=2.9)
        g.add_corridor((sx, 4.8), (sx, 9.6), z0=3.0, width=2.1, height=2.9)
    g.finalize()

    # 前庭山石磴道（宫门 → 内宫门之间）
    g = MeshGroup("Detail_StoneSteps", mats)
    for i in range(5):
        g.add_box((0.0, -27.0 + i * 0.9, 0.56 + i * 0.03), (3.2, 1.0, 0.16), "paving_path")
    g.finalize()
    for i, (rx, ry, rw, rh) in enumerate([(-5.5, -24.0, 2.8, 3.6), (5.5, -24.2, 2.6, 3.2), (-9.5, -22.6, 2.4, 2.8), (9.4, -22.8, 2.6, 3.0),
                                           (0.5, -25.4, 2.2, 2.6), (-3.6, -21.6, 2.0, 2.4), (3.8, -21.8, 2.2, 2.2)]):
        taihu_rock(rocks, rx, ry, 0.5, rw, rh, seed=810 + i)

    # ---------- 3. 西池：澄素楼 + 石桥 + 牌楼；含余清 ----------
    g = MeshGroup("Bldg_Chengsulou", mats)
    g.add_box((-32.0, -6.0, 0.02), (9.4, 9.4, 0.92), "marble_aged")       # 池中石台
    g.add_box((-32.0, -6.0, 0.50), (8.6, 8.6, 0.14), "paving_court")
    add_two_storey(g, -32.0, -6.2, z0=0.55, bays=3, bay_w=3.0, depth=5.6, col_h=3.1,
                   tile_mk="roof_gray", trim_mk="roof_gray", rolled=True, upper_scale=0.82)
    g.finalize()
    g = MeshGroup("Bldg_ChengsuBridge", mats)
    g.add_marble_bridge(-23.8, -6.0, z_water=WATER_TOP, span=8.6, width=2.8, arch_rise=1.25, rot_z=0.0)
    g.finalize()
    g = MeshGroup("Bldg_Pailou", mats)
    for sy in (-1.5, 1.5):
        g.add_cylinder((-20.6, -6.0 + sy, 2.25), 0.22, 3.7, "timber_red", segments=10)
        g.add_cylinder((-20.6, -6.0 + sy, 0.62), 0.34, 0.3, "marble_white", segments=10)
    g.add_box((-20.6, -6.0, 4.05), (0.5, 4.5, 0.5), "eave_painted")
    g.add_qing_roof(-20.6, -6.0, 4.30, 4.6, 1.0, ridge_h=0.55, tile_mk="roof_gray", trim_mk="roof_gray", rolled=True, rot_z=math.pi / 2)
    g.finalize()

    g = MeshGroup("Bldg_Hanyuqing", mats)
    g.add_courtyard_hall(-13.2, -19.6, z0=0.5, bays=3, bay_w=3.1, depth=5.2, col_h=3.05,
                         tile_mk="roof_gray", trim_mk="roof_gray", rolled=True)
    g.finalize()

    # ---------- 4. 东侧山坡：翼翠亭、纳翠轩、石帆室、霁华楼、坐霄汉、六方亭、景晖楼、学圃、丰乐轩 ----------
    g = MeshGroup("Bldg_Yicuiting", mats)
    add_poly_pavilion(g, 8.6, -18.6, z0=0.5, sides=8, radius=2.3, col_h=3.0, tile_mk="roof_gray", trim_mk="roof_gray")
    g.finalize()

    g = MeshGroup("Bldg_Nacuixuan", mats)
    g.add_courtyard_hall(8.6, -3.2, z0=1.6, bays=3, bay_w=3.0, depth=5.0, col_h=3.15,
                         tile_mk="roof_gray", trim_mk="roof_gray", rolled=True)
    g.finalize()

    g = MeshGroup("Bldg_Shifanshi", mats)
    g.add_courtyard_hall(13.8, 8.4, z0=3.0, bays=5, bay_w=2.7, depth=5.6, col_h=3.2,
                         tile_mk="roof_gray", trim_mk="roof_gray", rolled=True)
    g.finalize()

    g = MeshGroup("Bldg_Jihualou", mats)
    add_two_storey(g, 18.0, 28.5, z0=4.6, bays=3, bay_w=2.9, depth=5.2, col_h=3.05,
                   tile_mk="roof_gray", trim_mk="roof_gray", rolled=True, rot_z=math.pi, upper_scale=0.82)
    g.finalize()

    g = MeshGroup("Bldg_Zuoxiaohan", mats)
    g.add_courtyard_hall(13.0, 22.0, z0=4.8, bays=3, bay_w=2.9, depth=5.0, col_h=3.0,
                         tile_mk="roof_gray", trim_mk="roof_gray", rolled=True)
    g.finalize()

    g = MeshGroup("Bldg_Liufangting", mats)
    add_poly_pavilion(g, 31.5, 29.5, z0=5.2, sides=6, radius=2.5, col_h=3.1, tile_mk="roof_gray", trim_mk="roof_gray")
    g.finalize()

    g = MeshGroup("Bldg_Jinghuilou", mats)
    add_two_storey(g, 31.5, 5.5, z0=5.0, bays=3, bay_w=3.0, depth=5.8, col_h=3.3,
                   tile_mk="roof_gray", trim_mk="roof_gray", rolled=True, rot_z=math.pi / 2, upper_scale=0.84)
    g.finalize()

    g = MeshGroup("Landscape_Xuepu", mats)
    add_field_patch(g, 28.5, -8.0, 11.0, 15.0, z0=0.5, rows=7, rot_z=0.08)
    g.finalize()

    g = MeshGroup("Bldg_Fenglexuan", mats)
    g.add_courtyard_hall(12.6, -24.2, z0=0.5, bays=3, bay_w=3.2, depth=5.8, col_h=3.25, rot_z=math.pi,
                         tile_mk="roof_gray", trim_mk="roof_gray", rolled=True)
    g.finalize()
    g = MeshGroup("Arch_Corridors_East", mats)
    g.add_corridor((8.8, -21.4), (8.8, -15.0), z0=0.5, width=2.1, height=2.9)
    g.add_corridor((16.4, -20.4), (16.4, -14.0), z0=0.5, width=2.1, height=2.9)
    g.finalize()

    g = MeshGroup("Bldg_Yinxiting", mats)
    add_square_pavilion(g, -49.5, 26.0, z0=0.5, size=3.9, col_h=3.05, tile_mk="roof_gray", trim_mk="roof_gray")
    g.finalize()

    # ---------- 5. 园墙与粉墙 ----------
    g = MeshGroup("Arch_Walls", mats)
    add_wall_line(g, -53.0, 44.0, 51.0, 44.0, z0=0.5, h=3.4, thick=0.9, mat="wall_white", cap="roof_gray")
    add_wall_line(g, -53.0, 44.0, -53.0, -32.0, z0=0.5, h=3.4, thick=0.9, mat="wall_white", cap="roof_gray")
    add_wall_line(g, 19.6, 5.0, 19.6, 19.5, z0=1.0, h=2.8, thick=0.6, mat="wall_white", cap="roof_gray")
    add_wall_line(g, 17.6, -19.0, 17.6, -31.0, z0=0.5, h=2.6, thick=0.6, mat="wall_white", cap="roof_gray")
    add_wall_line(g, -19.5, 5.0, -19.5, 12.0, z0=1.4, h=2.6, thick=0.6, mat="wall_white", cap="roof_gray")
    add_wall_line(g, 21.5, -17.0, 21.5, -33.0, z0=0.5, h=2.8, thick=0.6, mat="wall_white", cap="roof_gray")
    g.finalize()

    # ---------- 6. 山石、花木 ----------
    # 石帆室三面峭壁 + 东北岩壑 + 景晖楼下叠石
    for i, (rx, ry, rw, rh, rz) in enumerate([
        (17.5, 11.5, 3.4, 7.4, 3.0), (10.5, 11.0, 3.0, 6.2, 3.0), (14.0, 13.0, 3.2, 8.2, 3.0),
        (20.5, 15.5, 3.6, 8.6, hill_surface(20.5, 15.5) - 0.8), (25.0, 23.0, 3.4, 7.2, hill_surface(25.0, 23.0) - 0.8),
        (16.0, 30.5, 3.4, 6.8, hill_surface(16, 30.5) - 0.8), (36.0, 14.0, 3.0, 5.4, hill_surface(36, 14) - 0.8),
        (26.5, -2.5, 3.0, 4.6, 0.5), (36.0, -3.0, 2.8, 4.2, 0.5), (11.0, 3.0, 2.6, 4.0, 1.6),
        (-20.8, -12.0, 2.2, 3.2, 0.7), (-20.8, -1.0, 2.4, 3.6, 0.7), (-43.5, 18.0, 2.8, 4.4, 0.5),
        (-46.5, 31.0, 2.6, 3.8, 0.5), (37.0, 30.0, 2.8, 4.4, hill_surface(37, 30) - 0.6), (9.0, 19.5, 2.4, 3.4, 1.8),
    ]):
        taihu_rock(rocks, rx, ry, rz, rw, rh, seed=900 + i)
    # 松（山脊、坡地）
    for i, (px, py) in enumerate([(26, 18), (28, 26), (20, 24), (33, 20), (22, 30), (14, 34), (34, 34), (38, 24),
                                   (26, 36), (18, 38), (-30, 38), (-20, 40), (42, 16), (43, 6), (8, 38), (-10, 42), (46, 30)]):
        z = hill_surface(px, py)
        pine_tree(trees, px, py, max(0.45, z - (0.55 if z > 0.6 else 0.0)), h=5.6 + (i % 3) * 0.8, r=1.9 + (i % 2) * 0.3, seed=1000 + i)
    # 垂柳（河池、西池岸）
    for i, (px, py) in enumerate([(-16, -33.6), (16, -33.6), (-22, -33.4), (26, -33.2), (36, -33.0), (-36, -33.0),
                                   (-44.5, -24), (-44.8, -14), (-44.6, -2), (-44.4, 8), (-44.2, 16), (-25, -32.6),
                                   (46, -30), (-50, -28), (2, -33.8)]):
        willow_tree(trees, px, py, 0.5, h=5.8 + (i % 3) * 0.5, r=2.0, seed=1100 + i)
    # 白玉兰点缀
    for i, (bx, by, bz) in enumerate([(-40.5, -9.5, 0.5), (-41.0, -2.5, 0.5), (3.0, -8.5, 1.6), (-3.5, 8.6, 3.0)]):
        trees.add_cylinder((bx, by, bz + 1.25), 0.13, 2.5, "bark_brown", segments=7)
        for k in range(3):
            trees.add_sphere((bx + (k - 1) * 0.7, by + (k % 2) * 0.5 - 0.25, bz + 3.1 + 0.3 * k), 1.05, (1.05, 1.0, 0.8), "blossom_white", seg=9, ring=6)

    for grp in (env, trees, rocks):
        grp.finalize()

    # ---------- 7. 远景环境（仅 hero，隐藏于 GLB 与 studio 视图） ----------
    far = MeshGroup("Scene_Far_Env", mats)
    far.add_box((0, 0, -0.75), (900, 900, 0.5), "grass")
    for (fx, fy, fr, fsx, fsy, fsz) in [(-120, 180, 62, 1.8, 0.5, 0.6), (80, 210, 70, 2.0, 0.5, 0.62), (230, 130, 54, 1.6, 0.5, 0.5)]:
        far.add_sphere((fx, fy, 0), fr, (fsx, fsy, fsz), "hill_grass", seg=18, ring=8)
    return far.finalize()


def main():
    args = parse_args()
    clear_scene()
    tmp_dir = Path("/tmp/ymy_plaque_zbsf")
    tmp_dir.mkdir(parents=True, exist_ok=True)
    plaque_png = generate_plaque_texture(tmp_dir / "plaque_zibishanfang.png", ["房", "山", "碧", "紫"], size=(1080, 270))
    mats = build_standard_palette(plaque_path=plaque_png)
    add_extra_mats(mats)
    far_obj = build(mats)
    far_obj.hide_render = True
    export_glb(args.out)
    if args.glb_only:
        return
    far_obj.hide_render = False
    hero = add_camera("Cam_Hero", (-44.0, -66.0, 32.0), (1.0, 1.0, 4.0), lens=31.0)
    front = add_camera("Cam_Front", (0.0, -135.0, 12.0), (0.0, 0.0, 5.0), ortho_scale=118.0)
    side = add_camera("Cam_Side", (-135.0, 0.0, 12.0), (0.0, 0.0, 5.0), ortho_scale=118.0)
    oblique = add_camera("Cam_Oblique", (-70.0, -84.0, 64.0), (0.0, 0.0, 4.0), ortho_scale=132.0)
    render_standard_views(args.renders, "zibishanfang", hero, front, side, oblique,
                          hero_samples=args.samples, studio_samples=max(10, args.samples // 2),
                          studio_hide=[far_obj])


if __name__ == "__main__":
    main()
