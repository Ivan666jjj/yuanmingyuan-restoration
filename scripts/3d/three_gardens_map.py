#!/usr/bin/env python3
"""
圆明园数字复原计划 — 圆明三园博物馆级三维全景沙盘（Three Gardens 3D Museum Sandbox）
Blender 5.3.1 · 零外部贴图依赖 · 数据驱动（直接读取 scenes.json）· 输出无压缩 Y-up GLB + 热点坐标 JSON + 渲染图

设计理念（「一块一块拼回来」的成长式 3D 拼图沙盘）：
- 采用博物馆展陈微缩沙盘美学（胡桃木斜边展台 + 汉白玉台缘 + 宣纸米白等高线微缩山体 + 翡翠碧水）。
- 三园「品」字形水系格局与 77 景坐标严格与站点 scenes.json 对齐：
  - 已复原景点（status == "done"）：按各自标志性形制生成低面数彩色微缩地标建筑（如西洋楼白石巴洛克建筑带、
    法慧寺五彩八角琉璃塔、正觉寺八角金顶文殊亭、蓬岛瑶台一池三山、正大光明/安佑宫黄瓦大殿、文源阁黑瓦绿柱、
    澹泊宁静田字殿、万方安和卍字殿、舍卫城佛城、狮子林假山、水木明瑟、展诗应律戏台等）。
  - 待认领/认领中景点（status == "open"）：呈现素白凹陷遗址台基空位，随着社区不断复原持续“长出”新建筑。
- 同时导出所有 77 景精确的 glTF Y-up 3D 热点坐标（sandboxHotspots.json），供首页 <model-viewer> 交互锚点联动右侧面板。
"""

import json
import math
import random
import subprocess
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

SCRIPT_DIR = Path(__file__).resolve().parent
RENDER_DIR = SCRIPT_DIR / "renders"
RENDER_DIR.mkdir(parents=True, exist_ok=True)

# 自动寻找仓库中的 scenes.json（兼容 scripts/3d/ 或独立工作目录）
def find_scenes_json():
    candidates = [
        SCRIPT_DIR / "../../src/data/scenes.json",
        SCRIPT_DIR / "../../yuanmingyuan-restoration/src/data/scenes.json",
        SCRIPT_DIR / "../src/data/scenes.json",
    ]
    for c in candidates:
        p = c.resolve()
        if p.exists():
            return p
    raise FileNotFoundError("Cannot locate src/data/scenes.json")


SCENES_JSON = find_scenes_json()
GLB_PATH = SCRIPT_DIR / "yuanmingyuan-sandbox.glb"
HOTSPOTS_JSON = SCRIPT_DIR / "sandboxHotspots.json"
BLEND_PATH = SCRIPT_DIR / "圆明三园全景沙盘_v01.blend"

random.seed(1744)


# ---------------------------------------------------------------------------
# 坐标映射：scenes.json (x ∈ [60,950], y ∈ [100,720]) -> 沙盘 Blender 坐标 (X ∈ [-44,44], Y ∈ [-32,32])
# ---------------------------------------------------------------------------
def map_xy(sx, sy):
    wx = (sx - 505.0) * 0.096
    wy = (410.0 - sy) * 0.098
    return wx, wy


# ---------------------------------------------------------------------------
# 场景初始化与材质库（博物馆微缩沙盘美学，与 #F2EFE9 宣纸官网站点完美统一）
# ---------------------------------------------------------------------------
MATS = {}


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0


def make_mat(name, color, roughness=0.65, metallic=0.0, coat=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
    MATS[name] = mat
    return mat


def init_materials():
    make_mat("WalnutBase", (0.125, 0.065, 0.032), roughness=0.38, coat=0.22)    # 博物馆深胡桃木斜边展台
    make_mat("StoneRim", (0.74, 0.70, 0.63), roughness=0.56)                    # 汉白玉/石灰岩内框
    make_mat("IvoryLand", (0.84, 0.805, 0.74), roughness=0.82)                  # 宣纸象牙白微缩地貌
    make_mat("ContourHill", (0.895, 0.865, 0.805), roughness=0.78)              # 叠层等高线微缩山丘
    make_mat("LawnSoft", (0.58, 0.62, 0.50), roughness=0.88)                    # 极淡雅青绿微缩草坪
    make_mat("WaterJade", (0.075, 0.315, 0.280), roughness=0.08, coat=0.80)     # 温润翡翠碧玉树脂水体
    make_mat("WaterDeep", (0.045, 0.215, 0.195), roughness=0.22, coat=0.45)     # 深水底影
    make_mat("TreeSage", (0.135, 0.265, 0.135), roughness=0.84)                 # 博物馆雕塑感深灰绿松林
    make_mat("TreeOlive", (0.215, 0.345, 0.165), roughness=0.84)                # 浅翠柳林
    make_mat("PlinthOpen", (0.76, 0.725, 0.655), roughness=0.76)                # 待认领素白凹陷基址
    make_mat("PlinthBorder", (0.60, 0.56, 0.49), roughness=0.72)                # 基址外框
    make_mat("RoofGold", (0.78, 0.52, 0.09), roughness=0.28, metallic=0.22, coat=0.40)   # 明黄琉璃瓦
    make_mat("RoofGray", (0.18, 0.195, 0.215), roughness=0.62)                  # 青灰筒瓦
    make_mat("RoofGreen", (0.055, 0.275, 0.155), roughness=0.28, coat=0.40)     # 绿琉璃瓦/剪边
    make_mat("RoofBlue", (0.065, 0.145, 0.305), roughness=0.28, coat=0.40)      # 蓝/黑琉璃瓦
    make_mat("WallRed", (0.42, 0.095, 0.068), roughness=0.62)                   # 宫殿朱红墙柱
    make_mat("MarbleWhite", (0.88, 0.855, 0.805), roughness=0.46)               # 西洋楼汉白玉/白石拱桥
    make_mat("StoneGray", (0.46, 0.445, 0.415), roughness=0.74)                 # 青石城墙/假山/台基
    make_mat("GardenWall", (0.62, 0.57, 0.50), roughness=0.80)                  # 三园外围宫墙


# ---------------------------------------------------------------------------
# BMesh 高效建模原语
# ---------------------------------------------------------------------------
def new_mesh_obj(name, col):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    return obj, mesh


def add_box(bm, center, size, mat_idx=0, rot_z=0.0):
    mat = Matrix.Translation(center) @ Matrix.Rotation(rot_z, 4, "Z") @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
    verts = set(ret["verts"])
    for f in bm.faces:
        if all(v in verts for v in f.verts):
            f.material_index = mat_idx


def add_prism(bm, pts_2d, z0, z1, mat_idx=0):
    """由闭合 2D 多边形拉伸出干净实心体（用于不规则湖岸、岛屿与等高线叠层山体）。"""
    n = len(pts_2d)
    if n < 3:
        return
    vb = [bm.verts.new((x, y, z0)) for (x, y) in pts_2d]
    vt = [bm.verts.new((x, y, z1)) for (x, y) in pts_2d]
    # 确保顶面朝上（计算有向面积）
    area = 0.0
    for i in range(n):
        x0, y0 = pts_2d[i]
        x1, y1 = pts_2d[(i + 1) % n]
        area += x0 * y1 - x1 * y0
    if area < 0:
        vb.reverse()
        vt.reverse()
    f_top = bm.faces.new(vt)
    f_top.material_index = mat_idx
    f_bot = bm.faces.new(list(reversed(vb)))
    f_bot.material_index = mat_idx
    for i in range(n):
        j = (i + 1) % n
        fs = bm.faces.new((vb[i], vb[j], vt[j], vt[i]))
        fs.material_index = mat_idx


def add_cyl(bm, p0, p1, r0, r1=None, segs=8, mat_idx=0):
    if r1 is None:
        r1 = r0
    v0, v1 = Vector(p0), Vector(p1)
    dv = v1 - v0
    if dv.length < 1e-5:
        return
    mid = (v0 + v1) * 0.5
    q = Vector((0, 0, 1)).rotation_difference(dv.normalized())
    mat = Matrix.Translation(mid) @ q.to_matrix().to_4x4()
    ret = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r0, radius2=r1, depth=dv.length, matrix=mat)
    verts = set(ret["verts"])
    for f in bm.faces:
        if all(v in verts for v in f.verts):
            f.material_index = mat_idx


def add_hip_roof(bm, cx, cy, z0, w, d, h, mat_idx=0, rot_z=0.0):
    """精致低面数歇山/庑殿微缩屋顶。"""
    hw, hd = w * 0.5, d * 0.5
    rl = max(0.08, hw * 0.58)
    rot_m = Matrix.Rotation(rot_z, 4, "Z")
    tr = Matrix.Translation((cx, cy, 0.0)) @ rot_m

    def tw(lx, ly, lz):
        return tr @ Vector((lx, ly, lz))

    v0 = bm.verts.new(tw(-hw, -hd, z0))
    v1 = bm.verts.new(tw(hw, -hd, z0))
    v2 = bm.verts.new(tw(hw, hd, z0))
    v3 = bm.verts.new(tw(-hw, hd, z0))
    r0 = bm.verts.new(tw(-rl, 0.0, z0 + h))
    r1 = bm.verts.new(tw(rl, 0.0, z0 + h))
    for verts in [(v0, v1, r1, r0), (v2, v3, r0, r1), (v1, v2, r1), (v3, v0, r0), (v3, v2, v1, v0)]:
        f = bm.faces.new(verts)
        f.material_index = mat_idx


def ellipse_pts(cx, cy, rx, ry, n=20, wobble=0.0, seed=1):
    rng = random.Random(seed)
    pts = []
    for i in range(n):
        a = 2.0 * math.pi * i / n
        w = 1.0 + wobble * (math.sin(a * 3.0 + seed) * 0.6 + rng.uniform(-0.4, 0.4))
        pts.append((cx + rx * w * math.cos(a), cy + ry * w * math.sin(a)))
    return pts


def point_in_poly(x, y, poly):
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi + 1e-9) + xi):
            inside = not inside
        j = i
    return inside


# ---------------------------------------------------------------------------
# 1. 博物馆展台 + 三园水系地形 + 等高线叠层山丘
# ---------------------------------------------------------------------------
def build_museum_base_and_waters(col):
    obj, mesh = new_mesh_obj("ThreeGardens_MuseumBase", col)
    mat_list = [
        MATS["WalnutBase"],   # 0
        MATS["StoneRim"],     # 1
        MATS["IvoryLand"],    # 2
        MATS["ContourHill"],  # 3
        MATS["LawnSoft"],     # 4
        MATS["WaterJade"],    # 5
        MATS["WaterDeep"],    # 6
        MATS["GardenWall"],   # 7
        MATS["MarbleWhite"],  # 8
    ]
    for m in mat_list:
        mesh.materials.append(m)
    bm = bmesh.new()

    # 1) 博物馆实木展台与汉白玉内框（底面绝对平齐 z = -3.8，无侧边水线渗出！）
    add_box(bm, (0.0, 0.0, -2.55), (97.5, 74.5, 2.50), mat_idx=0)  # 胡桃木厚底座 z: -3.8 .. -1.3
    add_box(bm, (0.0, 0.0, -0.90), (94.4, 71.4, 0.80), mat_idx=1)  # 汉白玉斜缘内框 z: -1.3 .. -0.5
    # 宣纸象牙白主展板面（z: -0.5 .. +0.08）
    add_box(bm, (0.0, 0.0, -0.21), (92.2, 69.2, 0.58), mat_idx=2)

    # --- 用抬升一层（z = +0.06 .. +0.34）的「三园陆地与岛屿」叠加在湖面之上 ---
    # 做法：把水体面放在 z = +0.26，所有陆地放在 z = +0.46，湖泊区域直接镂空或用凹陷水体叠加！
    # 更干净无 Z-fighting 的做法：
    # 全域陆地底面 z = +0.06 .. +0.44，湖泊作为精确嵌于表面的深色+翡翠玻璃薄层（带岸线石驳岸框），
    # 湖中岛屿则从 z = +0.10 抬升至 z = +0.52 高出湖面！
    # 下面按三园真实「品」字形轮廓构筑：

    # 三园外缘主陆地（圆明园 + 长春园 + 绮春园「品」字大轮廓，顶面 z = 0.40）
    ymy_land = [
        (-42.5, -18.5), (14.5, -18.5), (14.5, 29.5), (-42.5, 29.5),
    ]
    ccy_land = [
        (13.5, -1.0), (43.8, -1.0), (43.8, 31.2), (13.5, 31.2),
    ]
    qcy_land = [
        (9.5, -31.0), (40.5, -31.0), (40.5, -1.2), (9.5, -1.2),
    ]
    add_prism(bm, ymy_land, 0.06, 0.42, mat_idx=2)
    add_prism(bm, ccy_land, 0.06, 0.42, mat_idx=2)
    add_prism(bm, qcy_land, 0.06, 0.42, mat_idx=2)

    # 淡雅微缩绿地草坪带（微抬 0.03 m，勾勒三园园林绿洲）
    for poly in [
        [(-41.2, -17.2), (13.2, -17.2), (13.2, 28.2), (-41.2, 28.2)],
        [(14.6, 0.2), (42.5, 0.2), (42.5, 30.0), (14.6, 30.0)],
        [(10.8, -29.8), (39.2, -29.8), (39.2, -2.2), (10.8, -2.2)],
    ]:
        add_prism(bm, poly, 0.41, 0.46, mat_idx=4)

    # 3) 三园核心湖泊水系（翡翠碧水 z = 0.49，外围一圈 0.35 m 浅白驳岸线 z = 0.47，清透高级！）
    lakes = []

    # (a) 福海（圆明园核心大湖，对应 SVG x∈[430,620], y∈[200,400] -> X∈[-7.2,+11.0], Y∈[+1.0,+20.6]）
    fuhai_pts = [
        (-6.8, 1.5), (10.2, 1.2), (11.2, 6.5), (10.8, 16.5),
        (8.8, 20.4), (-4.5, 20.6), (-7.4, 17.5), (-7.6, 6.0),
    ]
    lakes.append(("fuhai", fuhai_pts))

    # (b) 后湖（九洲清晏环湖，x∈[245,405], y∈[255,365] -> X∈[-25.0,-9.6], Y∈[+4.4,+15.2]）
    houhu_pts = ellipse_pts(-17.4, 9.8, 8.2, 5.4, n=22, wobble=0.07, seed=11)
    lakes.append(("houhu", houhu_pts))

    # (c) 前湖（位于正大光明正北侧，确保正大光明稳立于南岸陆地！）
    qianhu_pts = ellipse_pts(-18.2, -5.8, 7.2, 2.35, n=18, wobble=0.06, seed=12)
    lakes.append(("qianhu", qianhu_pts))

    # (d) 长春园西湖（海岳开襟环湖，x=700, y=260 -> X=+18.7, Y=+14.7）
    cc_west_pts = ellipse_pts(18.7, 14.7, 4.4, 4.2, n=20, wobble=0.05, seed=13)
    lakes.append(("cc_west", cc_west_pts))

    # (e) 长春园东大湖（狮子林/玉玲珑馆/法慧寺环水，x∈[765,930], y∈[205,380] -> X∈[+25.0,+40.8], Y∈[+2.9,+20.1]）
    cc_east_pts = [
        (25.2, 11.2), (28.0, 11.2), (28.4, 3.2), (40.5, 3.4),
        (41.2, 12.5), (40.4, 19.6), (31.5, 20.2), (24.8, 19.4),
    ]
    lakes.append(("cc_east", cc_east_pts))

    # (f) 西洋楼北侧规则巴洛克喷泉水渠（x∈[648,930], y∈[112,150] -> X∈[+13.7,+40.8], Y∈[+25.5,+29.2]）
    xy_canal = [(15.2, 26.2), (39.5, 26.2), (39.5, 27.6), (15.2, 27.6)]
    lakes.append(("xy_canal", xy_canal))

    # (g) 绮春园西大湖（天地一家春/涵秋馆，x=700, y=560 -> X=+18.7, Y=-14.7）
    qc_west_pts = ellipse_pts(19.0, -14.5, 7.4, 5.2, n=22, wobble=0.09, seed=15)
    lakes.append(("qc_west", qc_west_pts))

    # (h) 绮春园东湖（凤麟洲/展诗应律，x=820, y=500 -> X=+30.2, Y=-8.8）
    qc_east_pts = ellipse_pts(30.4, -9.4, 6.2, 4.6, n=20, wobble=0.09, seed=16)
    lakes.append(("qc_east", qc_east_pts))

    # 连通水脉细河道（连接福海-后湖-长春园-绮春园）
    canals = [
        [(-10.0, 10.2), (-6.8, 10.2), (-6.8, 11.6), (-10.0, 11.6)],
        [(10.4, 13.8), (15.0, 13.8), (15.0, 15.2), (10.4, 15.2)],
        [(22.2, 14.0), (26.0, 14.0), (26.0, 15.2), (22.2, 15.2)],
        [(24.8, -12.2), (27.6, -10.8), (28.2, -12.0), (25.4, -13.4)],
        [(5.0, -12.5), (12.8, -12.5), (12.8, -11.3), (5.0, -11.3)],
        [(-19.2, -6.2), (-17.8, -6.2), (-17.8, 5.2), (-19.2, 5.2)],
        [(-16.0, 14.5), (-14.6, 14.5), (-14.6, 23.0), (-16.0, 23.0)],
    ]

    for _, pts in lakes:
        # 汉白玉淡岸边线 + 翡翠水体
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        rim = [(cx + (px - cx) * 1.035, cy + (py - cy) * 1.035) for (px, py) in pts]
        add_prism(bm, rim, 0.43, 0.475, mat_idx=1)
        add_prism(bm, pts, 0.45, 0.505, mat_idx=5)

    for cpts in canals:
        add_prism(bm, cpts, 0.45, 0.50, mat_idx=5)

    # 4) 湖中仙岛（高于翡翠湖面 z = 0.505 -> z = 0.72，一眼认出蓬岛瑶台、海岳开襟、展诗应律等！）
    islands = [
        # 蓬岛瑶台（福海中心主岛 + 东西二小岛）
        (ellipse_pts(1.9, 10.8, 2.35, 1.75, n=16, wobble=0.08, seed=31), 0.78),
        (ellipse_pts(-1.5, 11.4, 1.15, 0.95, n=12, wobble=0.06, seed=32), 0.70),
        (ellipse_pts(5.0, 10.1, 1.10, 0.90, n=12, wobble=0.06, seed=33), 0.70),
        # 海岳开襟（长春园西湖中心圆形仙岛）
        (ellipse_pts(18.7, 14.7, 2.05, 1.85, n=16, wobble=0.04, seed=34), 0.76),
        # 万方安和（后湖湖心方岛）
        (ellipse_pts(-19.7, 9.8, 2.25, 1.95, n=14, wobble=0.05, seed=35), 0.74),
        # 绮春园天地一家春/涵秋馆岛
        (ellipse_pts(18.7, -12.7, 2.65, 2.05, n=16, wobble=0.08, seed=36), 0.72),
        # 绮春园展诗应律水岛 + 凤麟洲岛
        (ellipse_pts(30.2, -12.7, 2.65, 2.05, n=16, wobble=0.08, seed=37), 0.74),
        (ellipse_pts(30.2, -6.9, 2.10, 1.55, n=14, wobble=0.08, seed=38), 0.70),
        # 长春园玉玲珑馆/狮子林半岛
        (ellipse_pts(31.2, 17.6, 2.95, 2.15, n=16, wobble=0.09, seed=39), 0.74),
    ]
    for ipts, iz in islands:
        add_prism(bm, ipts, 0.44, iz, mat_idx=2)

    # 湖面精致汉白玉微缩拱桥（跨接蓬岛瑶台、后湖、长春园、绮春园）
    bridges = [
        ((-0.2, 11.1), (0.3, 11.1), 1.6, 0.45, 0.0),
        ((3.6, 10.4), (4.1, 10.4), 1.6, 0.45, -0.2),
        ((16.1, 14.7), (16.1, 14.7), 2.1, 0.42, 0.0),
        ((26.2, -11.4), (26.2, -11.4), 2.4, 0.45, 0.35),
        ((-17.4, 5.2), (-17.4, 5.2), 2.2, 0.42, math.pi * 0.5),
    ]
    for (bx, by), _, blen, bw, bang in bridges:
        add_box(bm, (bx, by, 0.62), (blen, bw, 0.22), mat_idx=8, rot_z=bang)

    # 5) 博物馆标志性「等高线叠层微缩山丘」（位于西缘、北缘、长春园东北线法山、绮春园东缘，绝不盖住任何景点！）
    hill_specs = [
        # 西北山峦（圆明园外缘）
        (-39.0, 26.8, 4.6, 3.0, 6, 0.26, 41),
        (-39.5, 8.5, 3.4, 4.4, 5, 0.24, 42),
        (-39.2, -14.2, 4.2, 3.2, 5, 0.24, 43),
        # 北缘微缩叠山（西峰秀色/北远山村外侧）
        (-6.0, 27.2, 5.2, 2.2, 5, 0.25, 44),
        (8.5, 27.4, 4.4, 2.0, 5, 0.24, 45),
        # 线法山（长春园东北部历史标志性人造盘旋假山！）
        (38.4, 27.4, 3.1, 2.2, 6, 0.28, 46),
        # 绮春园东南与西南微缩土山
        (37.2, -26.5, 4.0, 2.8, 5, 0.24, 47),
        (13.0, -27.2, 3.6, 2.4, 5, 0.22, 48),
        # 圆明园东南角过渡丘陵（福海南侧与绮春园交界）
        (12.2, -3.5, 2.6, 2.8, 4, 0.22, 49),
    ]
    for hx, hy, rx, ry, layers, dz, seed in hill_specs:
        for k in range(layers):
            scale = 1.0 - (k / layers) * 0.72
            pts = ellipse_pts(hx, hy, rx * scale, ry * scale, n=18, wobble=0.12, seed=seed + k)
            add_prism(bm, pts, 0.44 + k * dz, 0.44 + (k + 1) * dz, mat_idx=3)

    # 6) 三园外围极简矮宫墙边界线（勾勒清晰的「品」字形三园版图！）
    wall_segs = [
        ((-42.2, -18.2), (10.0, -18.2)),
        ((-42.2, -18.2), (-42.2, 29.2)),
        ((-42.2, 29.2), (14.2, 29.2)),
        ((14.2, 29.2), (14.2, 30.8)),
        ((14.2, 30.8), (43.4, 30.8)),
        ((43.4, 30.8), (43.4, -0.8)),
        ((43.4, -0.8), (40.2, -0.8)),
        ((40.2, -0.8), (40.2, -30.6)),
        ((40.2, -30.6), (9.8, -30.6)),
        ((9.8, -30.6), (9.8, -18.2)),
    ]
    for (x0, y0), (x1, y1) in wall_segs:
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy)
        ang = math.atan2(dy, dx)
        add_box(bm, ((x0 + x1) * 0.5, (y0 + y1) * 0.5, 0.62), (length + 0.35, 0.38, 0.42), mat_idx=7, rot_z=ang)

    bm.to_mesh(mesh)
    bm.free()
    return obj, lakes, hill_specs


# ---------------------------------------------------------------------------
# 2. 77 景数据驱动微缩建筑（已复原=彩色精致微缩地标；待认领=素白凹陷基座）
# ---------------------------------------------------------------------------
def build_77_scenes(col, scenes):
    obj, mesh = new_mesh_obj("ThreeGardens_77_Scenes", col)
    mat_list = [
        MATS["PlinthOpen"],    # 0 待认领素白凹陷基址
        MATS["PlinthBorder"],  # 1 基址外框
        MATS["MarbleWhite"],   # 2 汉白玉/西洋楼白石
        MATS["StoneGray"],     # 3 青石台基/城墙
        MATS["WallRed"],       # 4 宫殿朱红墙柱
        MATS["RoofGold"],      # 5 明黄琉璃瓦
        MATS["RoofGray"],      # 6 青灰筒瓦
        MATS["RoofGreen"],     # 7 绿琉璃瓦/剪边
        MATS["RoofBlue"],      # 8 蓝/黑琉璃瓦
        MATS["WaterJade"],     # 9 喷泉水池
        MATS["IvoryLand"],     # 10 白墙粉壁
    ]
    for m in mat_list:
        mesh.materials.append(m)
    bm = bmesh.new()

    hotspots = {}
    occupied = []  # (wx, wy, radius) 用于防止后续微缩树木穿插进景点！

    # 判断某个点是否在湖心岛上，决定基准高程 z0
    island_centers = [
        (1.9, 10.8, 2.6, 0.78),
        (18.7, 14.7, 2.3, 0.76),
        (-19.7, 9.8, 2.5, 0.74),
        (18.7, -12.7, 2.8, 0.72),
        (30.2, -12.7, 2.8, 0.74),
        (30.2, -6.9, 2.3, 0.70),
        (31.2, 17.6, 3.1, 0.74),
    ]

    def base_z_for(wx, wy):
        for ix, iy, ir, iz in island_centers:
            if math.hypot(wx - ix, wy - iy) < ir:
                return iz
        return 0.46

    def build_mini_courtyard(wx, wy, z0, w, d, h_wall, roof_mat, wall_mat=4, double_eave=False, side_halls=True):
        # 台基
        add_box(bm, (wx, wy, z0 + 0.16), (w + 0.75, d + 0.65, 0.32), mat_idx=2)
        zb = z0 + 0.32
        # 主殿身
        add_box(bm, (wx, wy, zb + h_wall * 0.5), (w, d, h_wall), mat_idx=wall_mat)
        # 主殿屋顶
        add_hip_roof(bm, wx, wy, zb + h_wall, w + 0.42, d + 0.38, h_wall * 0.85, mat_idx=roof_mat)
        top_z = zb + h_wall + h_wall * 0.85
        if double_eave:
            add_box(bm, (wx, wy, zb + h_wall + 0.32), (w * 0.72, d * 0.68, 0.45), mat_idx=wall_mat)
            add_hip_roof(bm, wx, wy, zb + h_wall + 0.54, w * 0.84, d * 0.80, h_wall * 0.70, mat_idx=roof_mat)
            top_z = zb + h_wall + 0.54 + h_wall * 0.70
        if side_halls:
            for sx in (-1.0, 1.0):
                sw, sd = 0.55, d * 0.9
                sh = h_wall * 0.65
                add_box(bm, (wx + sx * (w * 0.5 + 0.62), wy - 0.55, zb + sh * 0.5), (sw, sd, sh), mat_idx=wall_mat)
                add_hip_roof(bm, wx + sx * (w * 0.5 + 0.62), wy - 0.55, zb + sh, sw + 0.22, sd + 0.22, 0.38, mat_idx=6, rot_z=math.pi * 0.5)
        return top_z

    for s in scenes:
        sid = s["id"]
        wx, wy = map_xy(s["x"], s["y"])
        z0 = base_z_for(wx, wy)
        is_done = (s["status"] == "done")

        if not is_done:
            # 待认领/认领中景点：博物馆级「待补拼图凹槽基座」（四边凸框 + 凹陷底盘 + 居中浅刻十字定位线）
            # 让人一眼识别为“待补拼图槽位”而非“模型缺失”！
            pw, pd = (1.72, 1.32) if s["category"] != "西洋楼" else (1.42, 1.10)
            rim_t = 0.14
            # 凹陷底板
            add_box(bm, (wx, wy, z0 + 0.04), (pw, pd, 0.08), mat_idx=0)
            # 四边抬升围框（构成真正的凹槽拼图位）
            add_box(bm, (wx, wy + pd * 0.5, z0 + 0.10), (pw + rim_t, rim_t, 0.20), mat_idx=1)
            add_box(bm, (wx, wy - pd * 0.5, z0 + 0.10), (pw + rim_t, rim_t, 0.20), mat_idx=1)
            add_box(bm, (wx + pw * 0.5, wy, z0 + 0.10), (rim_t, pd - rim_t, 0.20), mat_idx=1)
            add_box(bm, (wx - pw * 0.5, wy, z0 + 0.10), (rim_t, pd - rim_t, 0.20), mat_idx=1)
            # 槽内极浅十字定位榫线（建筑模型预留安装位风格）
            add_box(bm, (wx, wy, z0 + 0.095), (pw * 0.52, 0.07, 0.03), mat_idx=1)
            add_box(bm, (wx, wy, z0 + 0.095), (0.07, pd * 0.52, 0.03), mat_idx=1)
            top_z = z0 + 0.24
            occupied.append((wx, wy, 1.50))
        else:
            # 已复原景点：按真实历史标志形制生成精致微缩地标！
            if sid == "zhengdaguangming":
                top_z = build_mini_courtyard(wx, wy, z0, 3.0, 1.65, 0.82, roof_mat=5, double_eave=False, side_halls=True)
                # 大宫门南前导
                add_box(bm, (wx, wy - 1.95, z0 + 0.35), (1.8, 0.75, 0.52), mat_idx=4)
                add_hip_roof(bm, wx, wy - 1.95, z0 + 0.60, 2.05, 0.95, 0.45, mat_idx=6)
                occupied.append((wx, wy, 3.1))

            elif sid == "anyougong":
                top_z = build_mini_courtyard(wx, wy, z0, 2.75, 1.55, 0.85, roof_mat=5, double_eave=True, side_halls=True)
                # 两根微型汉白玉华表
                for sx in (-0.85, 0.85):
                    add_cyl(bm, (wx + sx, wy - 1.65, z0), (wx + sx, wy - 1.65, z0 + 1.35), 0.10, 0.08, segs=6, mat_idx=2)
                occupied.append((wx, wy, 2.8))

            elif sid == "fahuisi":
                # 标志性多宝五彩八角琉璃塔（全园最高微缩地标之一！）
                add_box(bm, (wx, wy, z0 + 0.16), (2.4, 2.6, 0.32), mat_idx=3)
                # 塔身（五层收分八角塔，黄/绿/蓝彩釉交替）
                tz = z0 + 0.32
                for k, r_mat in enumerate([5, 7, 8, 5, 7]):
                    rad = 0.72 * (1.0 - k * 0.11)
                    hh = 0.56 * (1.0 - k * 0.06)
                    add_cyl(bm, (wx, wy, tz), (wx, wy, tz + hh), rad * 0.82, rad * 0.78, segs=8, mat_idx=4 if k % 2 == 0 else 10)
                    add_cyl(bm, (wx, wy, tz + hh - 0.04), (wx, wy, tz + hh + 0.16), rad * 1.18, rad * 0.78, segs=8, mat_idx=r_mat)
                    tz += hh + 0.10
                add_cyl(bm, (wx, wy, tz), (wx, wy, tz + 0.55), 0.12, 0.02, segs=6, mat_idx=5)  # 鎏金塔刹
                top_z = tz + 0.55
                occupied.append((wx, wy, 2.4))

            elif sid == "zhengjuesi":
                # 四进寺庙轴线 + 标志性八角明黄琉璃瓦文殊亭！
                add_box(bm, (wx, wy, z0 + 0.14), (2.3, 3.3, 0.28), mat_idx=3)
                # 三圣殿
                add_box(bm, (wx, wy - 0.45, z0 + 0.55), (1.85, 0.95, 0.56), mat_idx=4)
                add_hip_roof(bm, wx, wy - 0.45, z0 + 0.83, 2.1, 1.15, 0.52, mat_idx=5)
                # 文殊亭（八角重檐金顶）
                add_cyl(bm, (wx, wy + 0.82, z0 + 0.28), (wx, wy + 0.82, z0 + 1.05), 0.68, 0.66, segs=8, mat_idx=4)
                add_cyl(bm, (wx, wy + 0.82, z0 + 1.02), (wx, wy + 0.82, z0 + 1.38), 0.96, 0.52, segs=8, mat_idx=5)
                add_cyl(bm, (wx, wy + 0.82, z0 + 1.38), (wx, wy + 0.82, z0 + 2.08), 0.68, 0.05, segs=8, mat_idx=5)
                top_z = z0 + 2.15
                occupied.append((wx, wy, 2.5))

            elif sid == "wenyuange":
                # 仿天一阁「黑/蓝琉璃瓦绿剪边 + 深绿柱」两层藏书楼
                top_z = build_mini_courtyard(wx, wy, z0, 2.35, 1.30, 0.72, roof_mat=8, wall_mat=7, double_eave=True, side_halls=False)
                occupied.append((wx, wy, 2.3))

            elif sid == "danbohingjing":
                # 标志性「田」字大殿（十字正交四向屋脊！）
                add_box(bm, (wx, wy, z0 + 0.16), (2.7, 2.7, 0.32), mat_idx=2)
                zb = z0 + 0.32
                add_box(bm, (wx, wy, zb + 0.38), (2.3, 0.95, 0.76), mat_idx=4)
                add_box(bm, (wx, wy, zb + 0.38), (0.95, 2.3, 0.76), mat_idx=4)
                add_hip_roof(bm, wx, wy, zb + 0.76, 2.6, 1.25, 0.68, mat_idx=6)
                add_hip_roof(bm, wx, wy, zb + 0.76, 2.6, 1.25, 0.68, mat_idx=6, rot_z=math.pi * 0.5)
                top_z = zb + 1.52
                occupied.append((wx, wy, 2.4))

            elif sid == "wanfang":
                # 标志性「卍」字水上殿宇
                add_box(bm, (wx, wy, z0 + 0.14), (2.4, 2.4, 0.28), mat_idx=2)
                zb = z0 + 0.28
                for ang in (0.0, math.pi * 0.5):
                    add_box(bm, (wx, wy, zb + 0.32), (2.1, 0.58, 0.64), mat_idx=4, rot_z=ang)
                    add_hip_roof(bm, wx, wy, zb + 0.64, 2.3, 0.78, 0.48, mat_idx=5, rot_z=ang)
                top_z = zb + 1.20
                occupied.append((wx, wy, 2.3))

            elif sid == "sheweicheng":
                # 城墙合围的皇家佛城（灰砖城垣 + 南瓮城 + 城内佛殿）
                add_box(bm, (wx, wy, z0 + 0.35), (2.75, 2.35, 0.70), mat_idx=3)
                add_box(bm, (wx, wy, z0 + 0.42), (2.15, 1.75, 0.66), mat_idx=10)
                add_box(bm, (wx, wy + 0.15, z0 + 0.85), (1.45, 0.85, 0.52), mat_idx=4)
                add_hip_roof(bm, wx, wy + 0.15, z0 + 1.11, 1.68, 1.05, 0.48, mat_idx=5)
                # 南门城楼
                add_box(bm, (wx, wy - 1.12, z0 + 0.82), (0.95, 0.52, 0.42), mat_idx=4)
                add_hip_roof(bm, wx, wy - 1.12, z0 + 1.03, 1.18, 0.68, 0.36, mat_idx=6)
                top_z = z0 + 1.65
                occupied.append((wx, wy, 2.4))

            elif sid in ("pengdao", "fanghu", "haiyuekaijin"):
                # 一池三山仙山琼阁（明黄重檐主阁 + 对称配亭）
                top_z = build_mini_courtyard(wx, wy, z0, 2.25, 1.35, 0.74, roof_mat=5, double_eave=True, side_halls=False)
                for sx in (-1.45, 1.45):
                    add_cyl(bm, (wx + sx, wy - 0.15, z0 + 0.20), (wx + sx, wy - 0.15, z0 + 0.85), 0.38, 0.36, segs=6, mat_idx=4)
                    add_cyl(bm, (wx + sx, wy - 0.15, z0 + 0.85), (wx + sx, wy - 0.15, z0 + 1.38), 0.56, 0.04, segs=6, mat_idx=5)
                occupied.append((wx, wy, 2.5))

            elif sid in ("shangaoshuichang", "tongleyuan"):
                # 高耸两层/三层皇家楼阁（山高水长 / 清音阁大戏楼）
                top_z = build_mini_courtyard(wx, wy, z0, 2.45, 1.35, 0.85, roof_mat=7 if sid == "tongleyuan" else 6, double_eave=True, side_halls=False)
                occupied.append((wx, wy, 2.4))

            elif sid == "shizilin":
                # 粉墙黛瓦江南水石名园 + 太湖假山峰 + 占峰亭
                add_box(bm, (wx, wy, z0 + 0.14), (2.6, 2.2, 0.28), mat_idx=10)
                add_box(bm, (wx - 0.45, wy + 0.35, z0 + 0.52), (1.35, 0.75, 0.50), mat_idx=10)
                add_hip_roof(bm, wx - 0.45, wy + 0.35, z0 + 0.77, 1.55, 0.92, 0.42, mat_idx=6)
                # 假山与占峰亭
                add_cyl(bm, (wx + 0.65, wy - 0.25, z0 + 0.20), (wx + 0.65, wy - 0.25, z0 + 1.05), 0.68, 0.42, segs=7, mat_idx=3)
                add_cyl(bm, (wx + 0.65, wy - 0.25, z0 + 1.05), (wx + 0.65, wy - 0.25, z0 + 1.52), 0.38, 0.04, segs=6, mat_idx=6)
                top_z = z0 + 1.58
                occupied.append((wx, wy, 2.4))

            elif sid == "zhanshiyinglv":
                # 展诗应律殿 + 相对重檐卷棚戏台（绿琉璃剪边！）
                add_box(bm, (wx, wy + 0.68, z0 + 0.48), (2.15, 0.88, 0.56), mat_idx=4)
                add_hip_roof(bm, wx, wy + 0.68, z0 + 0.76, 2.40, 1.08, 0.48, mat_idx=7)
                # 对面重檐戏台
                add_box(bm, (wx, wy - 0.75, z0 + 0.62), (1.20, 0.95, 0.78), mat_idx=4)
                add_hip_roof(bm, wx, wy - 0.75, z0 + 1.01, 1.48, 1.18, 0.42, mat_idx=7)
                add_box(bm, (wx, wy - 0.75, z0 + 1.30), (0.85, 0.70, 0.32), mat_idx=4)
                add_hip_roof(bm, wx, wy - 0.75, z0 + 1.46, 1.15, 0.94, 0.42, mat_idx=7)
                top_z = z0 + 1.92
                occupied.append((wx, wy, 2.4))

            elif s["category"] == "西洋楼":
                # 西洋楼汉白玉巴洛克建筑群（与中式宫殿形成一眼惊艳的材质对比！）
                if sid == "wanhuazhen":
                    # 标志性圆形迷宫与中心亭
                    add_cyl(bm, (wx, wy, z0), (wx, wy, z0 + 0.36), 1.05, 1.05, segs=12, mat_idx=2)
                    add_cyl(bm, (wx, wy, z0 + 0.36), (wx, wy, z0 + 0.95), 0.32, 0.04, segs=8, mat_idx=8)
                    top_z = z0 + 1.02
                elif sid in ("haiyantang", "dashuifa", "xieqiqu", "yuanyingguan"):
                    # 巴洛克白石主楼 + 蓝色/金色穹顶 + 喷泉池
                    bw, bd, bh = (2.15, 1.10, 0.95) if sid in ("haiyantang", "xieqiqu") else (1.75, 0.95, 0.92)
                    add_box(bm, (wx, wy, z0 + 0.14), (bw + 0.45, bd + 0.45, 0.28), mat_idx=2)
                    add_box(bm, (wx, wy, z0 + 0.28 + bh * 0.5), (bw, bd, bh), mat_idx=2)
                    add_hip_roof(bm, wx, wy, z0 + 0.28 + bh, bw + 0.18, bd + 0.18, 0.46, mat_idx=8 if sid != "dashuifa" else 2)
                    top_z = z0 + 0.28 + bh + 0.52
                else:
                    add_box(bm, (wx, wy, z0 + 0.42), (1.30, 0.85, 0.72), mat_idx=2)
                    add_hip_roof(bm, wx, wy, z0 + 0.78, 1.48, 0.98, 0.36, mat_idx=8)
                    top_z = z0 + 1.18
                occupied.append((wx, wy, 1.75))

            else:
                # 其余已复原园林/水法/亭台景点（水木明瑟、坐石临流、上下天光、坦坦荡荡等）
                top_z = build_mini_courtyard(wx, wy, z0, 1.95, 1.25, 0.62, roof_mat=6, wall_mat=4, double_eave=False, side_halls=False)
                occupied.append((wx, wy, 2.0))

        # 写入 glTF Y-up 精确 3D 热点坐标（X_gltf = X_bl, Y_gltf = Z_bl, Z_gltf = -Y_bl）
        hotspots[sid] = {
            "pos": [round(wx, 2), round(top_z + 0.38, 2), round(-wy, 2)],
            "norm": [0.0, 1.0, 0.0],
        }

    bm.to_mesh(mesh)
    bm.free()
    return obj, hotspots, occupied


# ---------------------------------------------------------------------------
# 3. 博物馆微缩雕塑感绿林（避开湖面与全部 77 景占地，层次细腻丰富）
# ---------------------------------------------------------------------------
def build_miniature_forest(col, lakes, occupied, hill_specs):
    obj, mesh = new_mesh_obj("ThreeGardens_MiniForest", col)
    mesh.materials.append(MATS["TreeSage"])   # 0
    mesh.materials.append(MATS["TreeOlive"])  # 1
    bm = bmesh.new()

    rng = random.Random(2026)

    garden_polys = [
        [(-41.5, -17.5), (13.2, -17.5), (13.2, 28.5), (-41.5, 28.5)],
        [(14.5, 0.0), (42.8, 0.0), (42.8, 30.0), (14.5, 30.0)],
        [(10.6, -29.8), (39.4, -29.8), (39.4, -2.0), (10.6, -2.0)],
    ]
    lake_polys = [pts for _, pts in lakes]

    def is_valid_tree(tx, ty):
        if not any(point_in_poly(tx, ty, gp) for gp in garden_polys):
            return False
        if any(point_in_poly(tx, ty, lp) for lp in lake_polys):
            return False
        if any(math.hypot(tx - ox, ty - oy) < orad for (ox, oy, orad) in occupied):
            return False
        # 严格避开洁白等高线山丘，让叠层山脊线条清透高级！
        if any(((tx - hx) / (rx + 0.6)) ** 2 + ((ty - hy) / (ry + 0.6)) ** 2 < 1.0 for (hx, hy, rx, ry, _, _, _) in hill_specs):
            return False
        return True

    # 有机成簇种植（3~5 棵成林簇，呈现博物馆手工微缩植绒树的疏密节奏！）
    placed = []
    for _ in range(900):
        cx = rng.uniform(-40.8, 42.0)
        cy = rng.uniform(-29.0, 29.2)
        if not is_valid_tree(cx, cy):
            continue
        if any(math.hypot(cx - px, cy - py) < 2.2 for (px, py) in placed):
            continue
        cluster_n = rng.randint(2, 5)
        for k in range(cluster_n):
            tx = cx + (0.0 if k == 0 else rng.uniform(-1.15, 1.15))
            ty = cy + (0.0 if k == 0 else rng.uniform(-1.15, 1.15))
            if not is_valid_tree(tx, ty):
                continue
            if any(math.hypot(tx - px, ty - py) < 0.72 for (px, py) in placed):
                continue
            placed.append((tx, ty))
            rad = rng.uniform(0.46, 0.78)
            tz = 0.46 + rad * 0.76
            ret = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=rad)
            verts = set(ret["verts"])
            mat_i = 0 if rng.random() < 0.68 else 1
            squash = rng.uniform(0.84, 1.12)
            for v in verts:
                v.co.x += tx
                v.co.y += ty
                v.co.z = tz + v.co.z * squash
            for f in bm.faces:
                if all(v in verts for v in f.verts):
                    f.material_index = mat_i
        if len(placed) >= 620:
            break

    bm.to_mesh(mesh)
    bm.free()
    print(f"[FOREST] Placed {len(placed)} miniature sculpted tree clusters")
    return obj


# ---------------------------------------------------------------------------
# 渲染配置与相机
# ---------------------------------------------------------------------------
def configure_render(samples=80, res_x=2400, res_y=1600):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = True
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.0
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.use_denoising = True
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        gpu = False
        for d in prefs.devices:
            if d.type in ("OPTIX", "CUDA"):
                d.use = True
                gpu = True
        scene.cycles.device = "GPU" if gpu else "CPU"
    except Exception:
        scene.cycles.device = "CPU"


def setup_museum_lighting():
    scene = bpy.context.scene
    world = bpy.data.worlds.new("MuseumWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.94, 0.91, 0.86, 1.0)
    bg.inputs["Strength"].default_value = 0.42
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # 主展厅暖金侧顶光（塑造细腻等高线与微缩宫殿立体阴影！）
    sun_data = bpy.data.lights.new("GalleryKeySun", type="SUN")
    sun_data.energy = 4.2
    sun_data.color = (1.0, 0.93, 0.82)
    sun_data.angle = math.radians(2.2)
    sun_obj = bpy.data.objects.new("GalleryKeySun", sun_data)
    bpy.context.scene.collection.objects.link(sun_obj)
    sun_obj.rotation_euler = Euler((math.radians(58), math.radians(16), math.radians(-35)), "XYZ")


def make_camera(name, loc, target, lens=42.0):
    cam_data = bpy.data.cameras.new(name)
    cam_obj = bpy.data.objects.new(name, cam_data)
    bpy.context.scene.collection.objects.link(cam_obj)
    cam_obj.location = Vector(loc)
    cam_obj.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    cam_data.lens = lens
    cam_data.clip_start = 0.5
    cam_data.clip_end = 1500.0
    return cam_obj


def save_webp(png_path, webp_path, quality=90, bg_rgb=(242, 239, 233)):
    code = r"""
import json, sys
from PIL import Image
cfg = json.loads(sys.argv[1])
im = Image.open(cfg["src"])
bg = Image.new("RGB", im.size, tuple(cfg["bg"]))
if im.mode == "RGBA":
    bg.paste(im, mask=im.split()[3])
else:
    bg.paste(im)
bg.save(cfg["dst"], "WEBP", quality=cfg["q"], method=6)
"""
    subprocess.run(["python3", "-c", code, json.dumps({"src": str(png_path), "dst": str(webp_path), "q": quality, "bg": bg_rgb})], check=True)


def main():
    clear_scene()
    init_materials()

    with open(SCENES_JSON, "r", encoding="utf-8") as f:
        scenes = json.load(f)["scenes"]

    col = bpy.data.collections.new("ThreeGardensSandbox")
    bpy.context.scene.collection.children.link(col)

    _, lakes, hill_specs = build_museum_base_and_waters(col)
    _, hotspots, occupied = build_77_scenes(col, scenes)
    build_miniature_forest(col, lakes, occupied, hill_specs)

    # 导出 77 景精确 3D 热点 JSON
    with open(HOTSPOTS_JSON, "w", encoding="utf-8") as f:
        json.dump(hotspots, f, ensure_ascii=False, indent=2)
        f.write("\n")

    # 导出纯净无压缩 Y-up GLB
    bpy.ops.export_scene.gltf(
        filepath=str(GLB_PATH),
        export_format="GLB",
        export_yup=True,
        export_apply=True,
        export_draco_mesh_compression_enable=False,
        export_lights=False,
        export_cameras=False,
    )
    glb_mb = GLB_PATH.stat().st_size / (1024 * 1024)
    tris = sum(len(o.data.polygons) * 2 for o in col.objects if o.type == "MESH")
    print(f"[EXPORT] {GLB_PATH.name}: {glb_mb:.2f} MB (~{tris} tris), {len(hotspots)} hotspots")

    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))

    # 渲染同机位英雄俯视图（正南微偏西高位 3/4 视角，居中展示胡桃木展台与三园「品」字全境！）
    setup_museum_lighting()
    configure_render(samples=80, res_x=2400, res_y=1600)
    cam_hero = make_camera("Cam_Hero", loc=(0.0, -104.0, 74.0), target=(0.0, -2.5, -0.5), lens=38.0)
    bpy.context.scene.camera = cam_hero
    tmp_hero = RENDER_DIR / "_tmp_hero.png"
    bpy.context.scene.render.filepath = str(tmp_hero)
    bpy.ops.render.render(write_still=True)
    save_webp(tmp_hero, RENDER_DIR / "sandbox-hero.webp", quality=92)
    tmp_hero.unlink(missing_ok=True)

    # 渲染东南斜角展示图（检查立体感与胡桃木展台质感）
    configure_render(samples=64, res_x=1920, res_y=1200)
    cam_ob = make_camera("Cam_Oblique", loc=(64.0, -76.0, 56.0), target=(0.0, 1.0, 0.5), lens=38.0)
    bpy.context.scene.camera = cam_ob
    tmp_ob = RENDER_DIR / "_tmp_oblique.png"
    bpy.context.scene.render.filepath = str(tmp_ob)
    bpy.ops.render.render(write_still=True)
    save_webp(tmp_ob, RENDER_DIR / "sandbox-oblique.webp", quality=90)
    tmp_ob.unlink(missing_ok=True)

    print("[DONE] Three Gardens 3D Sandbox rendered successfully!")


if __name__ == "__main__":
    main()
