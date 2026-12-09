#!/usr/bin/env python3
"""
圆明园数字复原计划 — 长春园 · 含经堂（hanjingtang）全环境参数化三维建模脚本
Blender 5.3.1 · 零外部贴图依赖 · 零本机私有路径 · 输出无压缩 Y-up GLB + 四视图 WebP

历史与考古依据（2001–2003 北京市文物研究所全面考古发掘 + 样式雷图档 +《钦定日下旧闻考》）：
- 选址：长春园中心大岛，系乾隆晚年为退位太上皇所建长春园最大寝宫建筑群，整体仿紫禁城宁寿宫（乾隆花园）呈三路纵向并列格局。
- 中路核心轴线（由南向北）：
  1. 长春园南湖道与汉白玉单孔拱桥 → 含经堂南广场与三间四柱黄绿「琉璃牌楼」；
  2. 五间明黄琉璃瓦歇山顶「含经堂宫门」与朱红宫墙；
  3. 汉白玉须弥座与丹陛御路之上、面阔七间明黄琉璃瓦歇山顶主殿「含经堂」（南檐悬乾隆右起御书「堂經含」匾额），
     东西五间绿琉璃剪边配殿与游廊合围正院；
  4. 北接七间后寝「淳化轩」（悬右起「軒化淳」匾额）及北侧假山叠石。
- 东西两路配楼：西路两层重檐黄琉璃瓦佛楼「梵香楼」，东路两层重檐绿剪边藏书楼「霞翥楼（味腴书屋）」，配深秋苍松、丹枫与金黄银杏。
"""

import json
import math
import os
import random
import subprocess
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

SCRIPT_DIR = Path(__file__).resolve().parent
RENDER_DIR = SCRIPT_DIR / "renders"
TEX_DIR = SCRIPT_DIR / "textures"
RENDER_DIR.mkdir(parents=True, exist_ok=True)
TEX_DIR.mkdir(parents=True, exist_ok=True)

GLB_PATH = SCRIPT_DIR / "hanjingtang.glb"
BLEND_PATH = SCRIPT_DIR / "长春园含经堂_全环境_v01.blend"

random.seed(1772)


# ---------------------------------------------------------------------------
# 场景初始化与渲染配置
# ---------------------------------------------------------------------------
def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0


def configure_render(samples=96, res_x=2940, res_y=1912, transparent=False):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = transparent
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.0
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.02
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 4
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


# ---------------------------------------------------------------------------
# 自绘御书匾额贴图（右起繁体金字 + 朱红御印）
# ---------------------------------------------------------------------------
def make_plaque_texture(filename, chars, bg=(18, 22, 36), border=(196, 160, 92)):
    out_path = TEX_DIR / filename
    code = r"""
import json, os, sys
from PIL import Image, ImageDraw, ImageFont

cfg = json.loads(sys.argv[1])
chars = cfg["chars"]
w, h = 1024, 360
img = Image.new("RGB", (w, h), tuple(cfg["bg"]))
draw = ImageDraw.Draw(img)
draw.rectangle([10, 10, w - 11, h - 11], outline=tuple(cfg["border"]), width=16)
draw.rectangle([32, 32, w - 33, h - 33], outline=(144, 114, 62), width=4)

font = None
for fp in [
    "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc",
    "/usr/share/fonts/noto-cjk/NotoSerifCJK-Bold.ttc",
    "/usr/share/fonts/truetype/noto/NotoSerifCJK-Bold.ttc",
]:
    if os.path.exists(fp):
        try:
            font = ImageFont.truetype(fp, 200 if len(chars) == 3 else 178, index=3)
            break
        except Exception:
            try:
                font = ImageFont.truetype(fp, 190)
                break
            except Exception:
                pass
if font is None:
    font = ImageFont.load_default()

xs = [220, 512, 804] if len(chars) == 3 else [165, 390, 634, 859]
cy = 186
gold = (240, 210, 128)
for ch, cx in zip(chars, xs):
    bb = draw.textbbox((0, 0), ch, font=font, stroke_width=2)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    tx, ty = cx - tw / 2 - bb[0], cy - th / 2 - bb[1]
    draw.text((tx + 3, ty + 4), ch, font=font, fill=(8, 10, 16), stroke_width=2, stroke_fill=(8, 10, 16))
    draw.text((tx, ty), ch, font=font, fill=gold, stroke_width=2, stroke_fill=gold)

draw.rectangle([490, 38, 534, 88], fill=(176, 36, 28), outline=(218, 78, 62), width=2)
img.save(cfg["out"], "PNG")
"""
    subprocess.run(["python3", "-c", code, json.dumps({"chars": chars, "bg": bg, "border": border, "out": str(out_path)})], check=True)
    return out_path


# ---------------------------------------------------------------------------
# PBR 材质库（皇家宁寿宫规制：明黄琉璃瓦 + 绿琉璃剪边 + 朱红宫墙 + 汉白玉 + 深秋金红林木）
# ---------------------------------------------------------------------------
MATS = {}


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


def make_plaque_mat(name, img_path):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex = nt.nodes.new("ShaderNodeTexImage")
    im = bpy.data.images.load(str(img_path))
    im.pack()
    tex.image = im
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.34
    bsdf.inputs["Metallic"].default_value = 0.14
    MATS[name] = mat
    return mat


def init_materials():
    make_mat("RoofYellow", (0.64, 0.39, 0.048), roughness=0.24, metallic=0.12, coat=0.55)  # 皇家明黄琉璃瓦
    make_mat("RoofGreen", (0.045, 0.215, 0.115), roughness=0.26, coat=0.48)                # 翠绿琉璃瓦/剪边
    make_mat("RoofGray", (0.145, 0.152, 0.168), roughness=0.62)                            # 青灰筒瓦
    make_mat("GoldTrim", (0.78, 0.58, 0.16), roughness=0.26, metallic=0.78)                # 鎏金吻兽/匾框/斗拱
    make_mat("WoodRed", (0.31, 0.068, 0.045), roughness=0.44, coat=0.18)                   # 栗红/朱红宫殿柱梁
    make_mat("EaveTeal", (0.050, 0.178, 0.162), roughness=0.50)                            # 和玺/旋子青绿彩画
    make_mat("EaveBlue", (0.052, 0.090, 0.195), roughness=0.50)                            # 石青平板枋
    make_mat("WallRed", (0.38, 0.102, 0.076), roughness=0.78)                              # 皇家朱红宫墙
    make_mat("WallGray", (0.33, 0.325, 0.315), roughness=0.82)                             # 青砖墙面
    make_mat("WindowPaper", (0.82, 0.775, 0.685), roughness=0.68)                          # 暖白隔扇窗纸
    make_mat("MarbleWhite", (0.77, 0.735, 0.67), roughness=0.52)                           # 汉白玉须弥座/拱桥/栏板
    make_mat("StoneGray", (0.41, 0.395, 0.37), roughness=0.76)                             # 青白石台基/驳岸
    make_mat("BrickCourt", (0.34, 0.33, 0.31), roughness=0.82)                             # 庭院青砖墁地
    make_mat("PathStone", (0.58, 0.555, 0.50), roughness=0.72)                             # 中轴御道方石
    make_mat("RockTaihu", (0.33, 0.32, 0.302), roughness=0.86)                             # 太湖叠石假山
    make_mat("LakeWater", (0.046, 0.165, 0.155), roughness=0.07, coat=0.65)                # 长春园碧水湖道
    make_mat("LakeBed", (0.042, 0.088, 0.078), roughness=0.92)                             # 湖底
    make_mat("GrassAutumn", (0.175, 0.215, 0.082), roughness=0.88)                         # 深秋暖绿草坡
    make_mat("SoilBase", (0.19, 0.165, 0.135), roughness=0.92)                             # 基底土层
    make_mat("Bark", (0.175, 0.12, 0.082), roughness=0.86)                                 # 树干
    make_mat("PineFoliage", (0.050, 0.138, 0.048), roughness=0.78)                         # 苍松深绿
    make_mat("AutumnGold", (0.68, 0.44, 0.068), roughness=0.74)                            # 金秋银杏灿黄
    make_mat("AutumnCrimson", (0.46, 0.095, 0.055), roughness=0.74)                        # 深秋丹枫赤红

    p_hjt = make_plaque_texture("plaque_hanjingtang.png", ["堂", "經", "含"])
    p_chx = make_plaque_texture("plaque_chunhuaxuan.png", ["軒", "化", "淳"])
    make_plaque_mat("PlaqueHJT", p_hjt)
    make_plaque_mat("PlaqueCHX", p_chx)


# ---------------------------------------------------------------------------
# 几何构造原语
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


def add_curved_xieshan_roof(
    bm,
    cx,
    cy,
    eave_z,
    span_x,
    span_y,
    ridge_h,
    ridge_len_x,
    mat_tile,
    mat_trim,
    mat_gold,
    ribs_x=20,
    rot_z=0.0,
):
    """清式官式琉璃瓦举折歇山顶（无穿模山花、正脊、垂脊、鎏金吻兽与起翘飞檐）。"""
    hx, hy = span_x * 0.5, span_y * 0.5
    rl = ridge_len_x * 0.5
    rot_m = Matrix.Rotation(rot_z, 4, "Z")
    trans_m = Matrix.Translation((cx, cy, 0.0)) @ rot_m

    def to_world(lx, ly, lz):
        return trans_m @ Vector((lx, ly, lz))

    def roof_z(lx, ly):
        ax = max(0.0, abs(lx) - rl)
        dx_norm = ax / max(0.001, (hx - rl))
        dy_norm = abs(ly) / max(0.001, hy)
        u = min(1.0, max(dx_norm, dy_norm))
        curve = (1.0 - u) ** 1.48
        corner = (abs(lx) / hx) ** 2.6 * (abs(ly) / hy) ** 2.6
        return eave_z + ridge_h * curve + 0.34 * corner

    nx, ny = 12, 8
    grid, bot_grid = [], []
    for iy in range(ny + 1):
        row, brow = [], []
        ly = -hy + (2.0 * hy) * (iy / ny)
        for ix in range(nx + 1):
            lx = -hx + (2.0 * hx) * (ix / nx)
            z = roof_z(lx, ly)
            row.append(bm.verts.new(to_world(lx, ly, z)))
            brow.append(bm.verts.new(to_world(lx, ly, z - 0.16)))
        grid.append(row)
        bot_grid.append(brow)

    for iy in range(ny):
        for ix in range(nx):
            is_border = (iy == 0 or iy == ny - 1 or ix == 0 or ix == nx - 1)
            f = bm.faces.new((grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix]))
            f.material_index = mat_trim if is_border else mat_tile
            f.smooth = True
            fb = bm.faces.new((bot_grid[iy][ix], bot_grid[iy + 1][ix], bot_grid[iy + 1][ix + 1], bot_grid[iy][ix + 1]))
            fb.material_index = mat_tile

    for ix in range(nx):
        for iy_e, flip in ((0, False), (ny, True)):
            vs = (grid[iy_e][ix], bot_grid[iy_e][ix], bot_grid[iy_e][ix + 1], grid[iy_e][ix + 1])
            f = bm.faces.new(vs if not flip else tuple(reversed(vs)))
            f.material_index = mat_trim
    for iy in range(ny):
        for ix_e, flip in ((0, True), (nx, False)):
            vs = (grid[iy][ix_e], bot_grid[iy][ix_e], bot_grid[iy + 1][ix_e], grid[iy + 1][ix_e])
            f = bm.faces.new(vs if not flip else tuple(reversed(vs)))
            f.material_index = mat_trim

    # 筒瓦瓦垄
    for i in range(1, ribs_x):
        lx = -hx * 0.92 + (1.84 * hx) * (i / ribs_x)
        if abs(lx) > rl + (hx - rl) * 0.55:
            continue
        for sy in (-1.0, 1.0):
            p0 = to_world(lx, sy * 0.25, roof_z(lx, sy * 0.25) + 0.03)
            p1 = to_world(lx, sy * hy * 0.52, roof_z(lx, sy * hy * 0.52) + 0.03)
            p2 = to_world(lx, sy * hy * 0.98, roof_z(lx, sy * hy * 0.98) + 0.03)
            add_cyl(bm, p0, p1, 0.044, 0.044, segs=4, mat_idx=mat_tile)
            add_cyl(bm, p1, p2, 0.044, 0.044, segs=4, mat_idx=mat_tile)

    # 正脊 + 鎏金吻兽
    rz = eave_z + ridge_h + 0.14
    add_box(bm, to_world(0, 0, rz), (ridge_len_x + 0.36, 0.32, 0.34), mat_idx=mat_trim, rot_z=rot_z)
    for sx in (-1.0, 1.0):
        add_box(bm, to_world(sx * (rl + 0.04), 0, rz + 0.24), (0.34, 0.26, 0.42), mat_idx=mat_gold, rot_z=rot_z)

    # 四条戗脊与檐角走兽
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            p_start = to_world(sx * rl, 0.0, roof_z(sx * rl, 0.0) + 0.12)
            p_mid = to_world(sx * (rl + (hx - rl) * 0.55), sy * hy * 0.55, roof_z(sx * (rl + (hx - rl) * 0.55), sy * hy * 0.55) + 0.10)
            p_end = to_world(sx * hx * 0.99, sy * hy * 0.99, roof_z(sx * hx * 0.99, sy * hy * 0.99) + 0.12)
            add_cyl(bm, p_start, p_mid, 0.10, 0.095, segs=5, mat_idx=mat_trim)
            add_cyl(bm, p_mid, p_end, 0.095, 0.09, segs=5, mat_idx=mat_trim)
            add_box(bm, p_end + Vector((0, 0, 0.12)), (0.14, 0.14, 0.22), mat_idx=mat_gold, rot_z=rot_z)


def add_plaque_mesh(name, col, center, width, height, facing_y, mat_plaque, mat_frame):
    obj, mesh = new_mesh_obj(name, col)
    mesh.materials.append(mat_plaque)
    mesh.materials.append(mat_frame)
    bm = bmesh.new()
    cx, cy, cz = center
    hw, hh = width * 0.5, height * 0.5
    thick = 0.10
    add_box(bm, (cx, cy - facing_y * thick * 0.5, cz), (width + 0.18, thick, height + 0.16), mat_idx=1)

    fy = cy + facing_y * 0.02
    tilt = 0.09 * facing_y
    v_bl = bm.verts.new((cx - hw, fy, cz - hh))
    v_br = bm.verts.new((cx + hw, fy, cz - hh))
    v_tr = bm.verts.new((cx + hw, fy + tilt, cz + hh))
    v_tl = bm.verts.new((cx - hw, fy + tilt, cz + hh))
    face = bm.faces.new((v_bl, v_br, v_tr, v_tl))
    face.material_index = 0
    uv_layer = bm.loops.layers.uv.new("UVMap")
    for loop, uv in zip(face.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
        loop[uv_layer].uv = uv
    bm.to_mesh(mesh)
    bm.free()
    return obj


def add_balustrade_line(bm, p0, p1, z_base, h=0.90, mat_idx=0, post_step=2.0):
    v0 = Vector((p0[0], p0[1], z_base))
    v1 = Vector((p1[0], p1[1], z_base))
    dv = v1 - v0
    length = dv.length
    if length < 0.25:
        return
    ang = math.atan2(dv.y, dv.x)
    mid = (v0 + v1) * 0.5
    add_box(bm, (mid.x, mid.y, z_base + h * 0.42), (length, 0.14, h * 0.62), mat_idx=mat_idx, rot_z=ang)
    add_box(bm, (mid.x, mid.y, z_base + h * 0.85), (length, 0.18, 0.10), mat_idx=mat_idx, rot_z=ang)
    n_posts = max(2, int(round(length / post_step)) + 1)
    for i in range(n_posts):
        p = v0.lerp(v1, i / (n_posts - 1))
        add_box(bm, (p.x, p.y, z_base + h * 0.52), (0.20, 0.20, h + 0.14), mat_idx=mat_idx, rot_z=ang)


def add_stairs(bm, cx, cy, z0, z1, width, depth, steps=6, dir_y=-1.0, mat_step=0, mat_rail=1, danbi=False):
    dz = (z1 - z0) / steps
    dy = depth / steps
    for i in range(steps):
        sy = cy + dir_y * (i + 0.5) * dy
        sh = (i + 1) * dz
        add_box(bm, (cx, sy, z0 + sh * 0.5), (width, dy + 0.02, sh), mat_idx=mat_step)
    for sx in (-1.0, 1.0):
        rx = cx + sx * (width * 0.5 + 0.18)
        ry = cy + dir_y * depth * 0.5
        add_box(bm, (rx, ry, (z0 + z1) * 0.5), (0.34, depth + 0.20, (z1 - z0) + 0.34), mat_idx=mat_rail)
    if danbi:
        ry = cy + dir_y * depth * 0.5
        ang_x = math.atan2(z1 - z0, depth) * (-dir_y)
        slab_len = math.hypot(depth, z1 - z0)
        mat = (
            Matrix.Translation((cx, ry, (z0 + z1) * 0.5 + 0.06))
            @ Matrix.Rotation(ang_x, 4, "X")
            @ Matrix.Diagonal((width * 0.36, slab_len, 0.18, 1.0))
        )
        ret = bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
        verts = set(ret["verts"])
        for f in bm.faces:
            if all(v in verts for v in f.verts):
                f.material_index = mat_rail


# ---------------------------------------------------------------------------
# 1. 长春园中心大岛、南湖道、汉白玉单孔拱桥、南广场与中轴青砖御道
# ---------------------------------------------------------------------------
def build_island_canal_and_bridge(col):
    obj, mesh = new_mesh_obj("Hanjingtang_Island_And_Canal", col)
    mat_list = [
        MATS["SoilBase"],     # 0
        MATS["GrassAutumn"],  # 1
        MATS["LakeBed"],      # 2
        MATS["LakeWater"],    # 3
        MATS["StoneGray"],    # 4
        MATS["BrickCourt"],   # 5
        MATS["PathStone"],    # 6
        MATS["MarbleWhite"],  # 7
    ]
    for m in mat_list:
        mesh.materials.append(m)
    bm = bmesh.new()

    W, D = 98.0, 106.0
    add_box(bm, (0.0, 0.0, -1.40), (W, D, 0.80), mat_idx=0)  # z: -1.80 .. -1.00
    add_box(bm, (0.0, 0.0, -0.84), (W - 0.1, D - 0.1, 0.32), mat_idx=2)
    add_box(bm, (0.0, 0.0, -0.46), (W - 0.1, D - 0.1, 0.22), mat_idx=3)  # 长春园南湖道水面 z = -0.35

    # 主岛陆地（Y ∈ [-33.0, +52.5]，宽 94 m）
    add_box(bm, (0.0, 9.75, -0.32), (94.0, 85.5, 1.12), mat_idx=1)  # 顶面 z = +0.24
    add_box(bm, (0.0, -33.0, -0.24), (94.4, 0.78, 1.16), mat_idx=4)  # 南驳岸
    add_box(bm, (0.0, 52.5, -0.24), (94.4, 0.72, 1.16), mat_idx=4)   # 北缘
    add_box(bm, (-47.0, 9.75, -0.24), (0.72, 86.0, 1.16), mat_idx=4)
    add_box(bm, (47.0, 9.75, -0.24), (0.72, 86.0, 1.16), mat_idx=4)

    # 南岸对岸草坡（Y ∈ [-52.5, -44.2]）
    add_box(bm, (0.0, -48.35, -0.32), (96.0, 8.3, 1.12), mat_idx=1)
    add_box(bm, (0.0, -44.1, -0.24), (96.2, 0.72, 1.16), mat_idx=4)

    # 中路大广场与宫院青砖墁地（X ∈ [-22.5, +22.5], Y ∈ [-32.4, +34.0]）
    add_box(bm, (0.0, 0.8, 0.245), (45.0, 66.4, 0.08), mat_idx=5)  # 院面 z = +0.285
    # 东西两路院落青砖铺地
    add_box(bm, (-31.5, 6.0, 0.245), (17.5, 50.0, 0.08), mat_idx=5)
    add_box(bm, (31.5, 6.0, 0.245), (17.5, 50.0, 0.08), mat_idx=5)
    # 中轴汉白玉/青石御道
    add_box(bm, (0.0, 0.5, 0.29), (5.8, 66.0, 0.04), mat_idx=6)

    # 临水汉白玉栏杆（中央留拱桥引道口）
    add_balustrade_line(bm, (-24.0, -32.6), (-3.0, -32.6), 0.285, h=0.88, mat_idx=7, post_step=2.2)
    add_balustrade_line(bm, (3.0, -32.6), (24.0, -32.6), 0.285, h=0.88, mat_idx=7, post_step=2.2)

    # 南湖道中轴单孔汉白玉御桥（X = 0.0, Y = -44.1 .. -33.0）
    by0, by1, bw = -44.1, -33.0, 5.2
    b_segs, arch_h = 14, 1.75
    for i in range(b_segs):
        tm = (i + 0.5) / b_segs
        ym = by0 + (by1 - by0) * tm
        dy = (by1 - by0) / b_segs + 0.06
        z_top = 0.34 + arch_h * math.sin(tm * math.pi)
        ang_x = math.atan2(arch_h * math.pi * math.cos(tm * math.pi), by1 - by0)
        m = Matrix.Translation((0.0, ym, z_top - 0.22)) @ Matrix.Rotation(ang_x, 4, "X") @ Matrix.Diagonal((bw, dy, 0.44, 1.0))
        ret = bmesh.ops.create_cube(bm, size=1.0, matrix=m)
        verts = set(ret["verts"])
        for f in bm.faces:
            if all(v in verts for v in f.verts):
                f.material_index = 7
        for sx in (-1.0, 1.0):
            rx = sx * (bw * 0.5 - 0.14)
            mr = Matrix.Translation((rx, ym, z_top + 0.40)) @ Matrix.Rotation(ang_x, 4, "X") @ Matrix.Diagonal((0.16, dy, 0.78, 1.0))
            ret2 = bmesh.ops.create_cube(bm, size=1.0, matrix=mr)
            verts2 = set(ret2["verts"])
            for f in bm.faces:
                if all(v in verts2 for v in f.verts):
                    f.material_index = 7
            if i % 2 == 0 or i == b_segs - 1:
                add_box(bm, (rx, ym, z_top + 0.52), (0.24, 0.24, 1.04), mat_idx=7)
    for by_e in (by0 + 0.55, by1 - 0.55):
        add_box(bm, (0.0, by_e, -0.22), (bw + 0.36, 1.35, 1.25), mat_idx=4)
    add_box(bm, (0.0, -48.3, 0.26), (5.8, 8.4, 0.08), mat_idx=6)

    bm.to_mesh(mesh)
    bm.free()
    return obj


# ---------------------------------------------------------------------------
# 2. 中路核心轴线：琉璃牌楼 -> 五间含经堂宫门 -> 七间含经堂正殿 -> 七间淳化轩
# ---------------------------------------------------------------------------
def build_axial_palace_sequence(col):
    obj, mesh = new_mesh_obj("Hanjingtang_Axial_Palaces", col)
    mat_list = [
        MATS["StoneGray"],   # 0
        MATS["MarbleWhite"], # 1
        MATS["WoodRed"],     # 2
        MATS["EaveTeal"],    # 3
        MATS["EaveBlue"],    # 4
        MATS["GoldTrim"],    # 5
        MATS["WindowPaper"], # 6
        MATS["WallRed"],     # 7
        MATS["RoofYellow"],  # 8 明黄琉璃瓦
        MATS["RoofGreen"],   # 9 绿琉璃瓦/剪边
        MATS["RoofGray"],    # 10 青灰筒瓦
    ]
    for m in mat_list:
        mesh.materials.append(m)
    bm = bmesh.new()

    z_court = 0.285

    # ------------------------------------------------------------------
    # (1) 南广场三间四柱黄绿「琉璃牌楼」（Y = -27.2，迎宾地标！）
    # ------------------------------------------------------------------
    py = -27.2
    add_box(bm, (0.0, py, z_court + 0.14), (13.6, 2.4, 0.28), mat_idx=1)
    pxs = [-5.4, -2.0, 2.0, 5.4]
    for idx, px in enumerate(pxs):
        ph = 6.2 if idx in (1, 2) else 5.0
        # 汉白玉夹杆石座 + 朱红柱身
        add_box(bm, (px, py, z_court + 0.72), (0.68, 1.25, 1.05), mat_idx=1)
        add_cyl(bm, (px, py, z_court + 0.95), (px, py, z_court + ph), 0.24, 0.22, segs=8, mat_idx=2)
    # 三间明次间彩画额枋与黄绿琉璃楼顶
    for (x0, x1, h_top, r_w) in [(-2.0, 2.0, 6.2, 4.9), (-5.4, -2.0, 5.0, 4.1), (2.0, 5.4, 5.0, 4.1)]:
        mx = (x0 + x1) * 0.5
        span = x1 - x0
        add_box(bm, (mx, py, z_court + h_top - 0.55), (span, 0.42, 0.72), mat_idx=3)
        add_box(bm, (mx, py, z_court + h_top - 0.12), (span + 0.35, 0.55, 0.28), mat_idx=5)
        add_curved_xieshan_roof(bm, mx, py, z_court + h_top + 0.02, r_w, 1.85, 1.05 if span > 3.6 else 0.82, r_w * 0.62, 8, 9, 5, ribs_x=8)

    # ------------------------------------------------------------------
    # (2) 含经堂宫门（面阔五间，明黄琉璃瓦单檐歇山顶，Y = -17.8）
    # ------------------------------------------------------------------
    def add_palace_hall(cy, bays, bay_w, depth, plat_h, col_h, roof_h, mat_tile, mat_trim, is_gate=False, danbi=True):
        w = bays * bay_w
        pw, pd = w + 3.6, depth + 3.0
        z_p = z_court + plat_h
        z_e = z_p + col_h

        add_box(bm, (0.0, cy, (z_court + z_p) * 0.5), (pw, pd, plat_h), mat_idx=0)
        add_box(bm, (0.0, cy, z_p - 0.09), (pw + 0.28, pd + 0.28, 0.18), mat_idx=1)

        ys, yn = cy - pd * 0.5 + 0.18, cy + pd * 0.5 - 0.18
        add_balustrade_line(bm, (-pw * 0.5 + 0.2, ys), (-3.0, ys), z_p, h=0.90, mat_idx=1)
        add_balustrade_line(bm, (3.0, ys), (pw * 0.5 - 0.2, ys), z_p, h=0.90, mat_idx=1)
        add_balustrade_line(bm, (-pw * 0.5 + 0.2, yn), (-2.6, yn), z_p, h=0.90, mat_idx=1)
        add_balustrade_line(bm, (2.6, yn), (pw * 0.5 - 0.2, yn), z_p, h=0.90, mat_idx=1)
        add_stairs(bm, 0.0, ys - 0.18, z_court, z_p, 5.6, 2.15, steps=6, dir_y=-1.0, mat_step=0, mat_rail=1, danbi=danbi)
        add_stairs(bm, 0.0, yn + 0.18, z_court, z_p, 4.8, 1.85, steps=6, dir_y=1.0, mat_step=0, mat_rail=1, danbi=False)

        xs = [-w * 0.5 + i * bay_w for i in range(bays + 1)]
        for x in xs:
            for y in (cy - depth * 0.5, cy + depth * 0.5):
                add_cyl(bm, (x, y, z_p), (x, y, z_p + 0.16), 0.29, 0.25, segs=8, mat_idx=1)
                add_cyl(bm, (x, y, z_p + 0.14), (x, y, z_e), 0.22, 0.20, segs=9, mat_idx=2)

        core_w, core_d = w - 2.0, depth - 2.8
        if is_gate:
            # 宫门三扇朱红宫门 + 左右红墙
            add_box(bm, (-core_w * 0.35, cy, z_p + col_h * 0.5), (core_w * 0.30, core_d, col_h - 0.12), mat_idx=7)
            add_box(bm, (core_w * 0.35, cy, z_p + col_h * 0.5), (core_w * 0.30, core_d, col_h - 0.12), mat_idx=7)
            add_box(bm, (0.0, cy, z_p + col_h * 0.78), (core_w * 0.45, core_d, col_h * 0.40), mat_idx=7)
            add_box(bm, (0.0, cy, z_p + col_h * 0.34), (core_w * 0.42, 0.24, col_h * 0.66), mat_idx=2)
        else:
            add_box(bm, (0.0, cy, z_p + col_h * 0.5), (core_w, core_d, col_h - 0.12), mat_idx=7)
            for sy in (-1.0, 1.0):
                wy = cy + sy * (core_d * 0.5 + 0.04)
                for k in range(bays):
                    bx0 = -core_w * 0.5 + k * (core_w / bays)
                    bx1 = bx0 + (core_w / bays)
                    bcx = (bx0 + bx1) * 0.5
                    bw_in = (bx1 - bx0) - 0.28
                    add_box(bm, (bcx, wy, z_p + 0.65), (bw_in, 0.12, 1.25), mat_idx=2)
                    add_box(bm, (bcx, wy, z_p + 2.45), (bw_in, 0.10, 2.20), mat_idx=6)
                    add_box(bm, (bcx, wy + sy * 0.04, z_p + 3.80), (bw_in, 0.08, 0.36), mat_idx=5)

        add_box(bm, (0.0, cy - depth * 0.5, z_e - 0.30), (w + 0.35, 0.34, 0.54), mat_idx=3)
        add_box(bm, (0.0, cy + depth * 0.5, z_e - 0.30), (w + 0.35, 0.34, 0.54), mat_idx=3)
        add_box(bm, (-w * 0.5, cy, z_e - 0.30), (0.34, depth + 0.35, 0.54), mat_idx=3)
        add_box(bm, (w * 0.5, cy, z_e - 0.30), (0.34, depth + 0.35, 0.54), mat_idx=3)
        add_box(bm, (0.0, cy, z_e + 0.16), (w + 0.85, depth + 0.75, 0.34), mat_idx=4)
        for sy in (-1.0, 1.0):
            n_dg = bays * 3
            for i in range(n_dg):
                dx = -w * 0.46 + i * (w * 0.92 / max(1, n_dg - 1))
                add_box(bm, (dx, cy + sy * (depth * 0.5 + 0.28), z_e + 0.12), (0.28, 0.44, 0.28), mat_idx=5)

        add_curved_xieshan_roof(
            bm,
            cx=0.0,
            cy=cy,
            eave_z=z_e + 0.26,
            span_x=w + 3.8,
            span_y=depth + 3.4,
            ridge_h=roof_h,
            ridge_len_x=w * 0.66,
            mat_tile=mat_tile,
            mat_trim=mat_trim,
            mat_gold=5,
            ribs_x=bays * 5,
        )
        return z_e

    # 含经堂宫门（5 间，明黄琉璃瓦歇山顶）
    add_palace_hall(cy=-16.5, bays=5, bay_w=3.7, depth=7.8, plat_h=0.95, col_h=4.15, roof_h=3.65, mat_tile=8, mat_trim=8, is_gate=True, danbi=False)
    # 含经堂正殿（7 间，高台汉白玉须弥座 + 明黄琉璃瓦歇山顶！）
    ze_main = add_palace_hall(cy=4.0, bays=7, bay_w=3.9, depth=10.6, plat_h=1.42, col_h=4.85, roof_h=4.75, mat_tile=8, mat_trim=8, is_gate=False, danbi=True)
    # 北进：淳化轩（7 间，黄琉璃瓦歇山顶）
    ze_chx = add_palace_hall(cy=25.5, bays=7, bay_w=3.8, depth=10.0, plat_h=1.22, col_h=4.55, roof_h=4.35, mat_tile=8, mat_trim=9, is_gate=False, danbi=False)

    bm.to_mesh(mesh)
    bm.free()

    # 含经堂正殿南明间御书「堂經含」匾额 + 淳化轩「軒化淳」匾额（略低悬于额枋下沿确保高机位无遮挡！）
    add_plaque_mesh("Plaque_Hanjingtang", col, (0.0, 4.0 - 5.64, ze_main - 0.84), 3.35, 1.14, -1.0, MATS["PlaqueHJT"], MATS["GoldTrim"])
    add_plaque_mesh("Plaque_Chunhuaxuan", col, (0.0, 25.5 - 5.32, ze_chx - 0.80), 3.15, 1.06, -1.0, MATS["PlaqueCHX"], MATS["GoldTrim"])
    return obj


# ---------------------------------------------------------------------------
# 3. 东西配殿、游廊、西路两层佛楼「梵香楼」、东路两层藏书楼「霞翥楼」与朱红宫墙
# ---------------------------------------------------------------------------
def build_wings_towers_and_walls(col):
    obj, mesh = new_mesh_obj("Hanjingtang_Wings_And_Towers", col)
    mat_list = [
        MATS["StoneGray"],   # 0
        MATS["WoodRed"],     # 1
        MATS["EaveTeal"],    # 2
        MATS["WindowPaper"], # 3
        MATS["WallRed"],     # 4
        MATS["WallGray"],    # 5
        MATS["RoofYellow"],  # 6 黄琉璃瓦
        MATS["RoofGreen"],   # 7 绿琉璃瓦/剪边
        MATS["RoofGray"],    # 8 青灰筒瓦
        MATS["GoldTrim"],    # 9
    ]
    for m in mat_list:
        mesh.materials.append(m)
    bm = bmesh.new()

    z_court = 0.285

    def add_side_hall(cx, cy, span_len, depth, facing_x=1.0):
        z_p = 0.96
        h = 3.65
        z_e = z_p + h
        add_box(bm, (cx, cy, (z_court + z_p) * 0.5), (depth + 1.2, span_len + 1.2, z_p - z_court), mat_idx=0)
        add_box(bm, (cx - facing_x * 0.45, cy, z_p + h * 0.5), (depth - 1.0, span_len - 0.4, h), mat_idx=4)
        for k in range(6):
            yc = cy - span_len * 0.46 + k * (span_len * 0.92 / 5.0)
            add_cyl(bm, (cx + facing_x * (depth * 0.5 - 0.15), yc, z_p), (cx + facing_x * (depth * 0.5 - 0.15), yc, z_e), 0.16, 0.15, segs=7, mat_idx=1)
        add_box(bm, (cx + facing_x * (depth * 0.5 - 0.95), cy, z_p + 2.05), (0.12, span_len - 2.0, 2.0), mat_idx=3)
        add_box(bm, (cx + facing_x * (depth * 0.5 - 0.15), cy, z_e - 0.22), (0.28, span_len, 0.38), mat_idx=2)
        # 东西五间配殿：青灰筒瓦配绿琉璃剪边（与明黄主殿等级分明！）
        add_curved_xieshan_roof(bm, cx, cy, z_e + 0.08, span_len + 2.4, depth + 2.2, 2.65, span_len * 0.65, 8, 7, 9, ribs_x=16, rot_z=math.pi * 0.5)

    def add_two_story_tower(cx, cy, w, d, mat_tile, mat_trim):
        z_p = 1.08
        h1, h2 = 3.75, 3.25
        add_box(bm, (cx, cy, (z_court + z_p) * 0.5), (w + 2.2, d + 2.2, z_p - z_court), mat_idx=0)
        # 一层
        add_box(bm, (cx, cy, z_p + h1 * 0.5), (w - 1.4, d - 1.4, h1), mat_idx=4)
        for ix in range(6):
            xc = cx - w * 0.46 + ix * (w * 0.92 / 5.0)
            for sy in (-1.0, 1.0):
                add_cyl(bm, (xc, cy + sy * d * 0.46, z_p), (xc, cy + sy * d * 0.46, z_p + h1), 0.17, 0.16, segs=7, mat_idx=1)
        add_box(bm, (cx, cy - d * 0.46 + 0.65, z_p + 2.0), (w - 2.4, 0.12, 2.0), mat_idx=3)
        add_box(bm, (cx, cy - d * 0.46, z_p + h1 - 0.18), (w, 0.26, 0.36), mat_idx=2)
        add_curved_xieshan_roof(bm, cx, cy, z_p + h1 + 0.06, w + 2.6, d + 2.4, 1.38, w * 0.68, mat_tile, mat_trim, 9, ribs_x=18)
        # 二层
        z2 = z_p + h1 + 1.18
        uw, ud = w - 2.4, d - 2.0
        add_box(bm, (cx, cy, z2 + h2 * 0.5), (uw - 1.0, ud - 1.0, h2), mat_idx=4)
        for ix in range(6):
            xc = cx - uw * 0.46 + ix * (uw * 0.92 / 5.0)
            for sy in (-1.0, 1.0):
                add_cyl(bm, (xc, cy + sy * ud * 0.46, z2), (xc, cy + sy * ud * 0.46, z2 + h2), 0.15, 0.14, segs=7, mat_idx=1)
        add_box(bm, (cx, cy - ud * 0.46 + 0.45, z2 + 1.7), (uw - 1.8, 0.12, 1.7), mat_idx=3)
        add_box(bm, (cx, cy - ud * 0.46, z2 + h2 - 0.16), (uw, 0.24, 0.30), mat_idx=2)
        add_curved_xieshan_roof(bm, cx, cy, z2 + h2 + 0.06, uw + 2.8, ud + 2.6, 2.95, uw * 0.64, mat_tile, mat_trim, 9, ribs_x=16)

    def add_palace_wall(x0, y0, x1, y1, h=3.45, mat_cap=6):
        v0, v1 = Vector((x0, y0, 0.0)), Vector((x1, y1, 0.0))
        dv = v1 - v0
        length = dv.length
        ang = math.atan2(dv.y, dv.x)
        mid = (v0 + v1) * 0.5
        add_box(bm, (mid.x, mid.y, z_court + 0.28), (length + 0.3, 0.66, 0.60), mat_idx=0, rot_z=ang)
        add_box(bm, (mid.x, mid.y, z_court + 0.56 + (h - 0.56) * 0.5), (length, 0.50, h - 0.56), mat_idx=4, rot_z=ang)
        add_box(bm, (mid.x, mid.y, z_court + h + 0.15), (length + 0.3, 0.96, 0.32), mat_idx=mat_cap, rot_z=ang)

    # 中路正院东西五间配殿（Y = -6.0，位于宫门与含经堂正殿之间）
    add_side_hall(-18.8, -6.2, 14.2, 5.6, facing_x=1.0)
    add_side_hall(18.8, -6.2, 14.2, 5.6, facing_x=-1.0)
    # 二进东西配殿（Y = +15.0，位于含经堂与淳化轩之间）
    add_side_hall(-18.8, 15.0, 12.2, 5.4, facing_x=1.0)
    add_side_hall(18.8, 15.0, 12.2, 5.4, facing_x=-1.0)

    # 西路：两层重檐黄琉璃瓦佛楼「梵香楼」（X = -32.2, Y = +8.5）+ 南配殿（Y = -10.5）
    add_two_story_tower(-32.2, 8.5, 14.8, 8.2, mat_tile=6, mat_trim=6)
    add_box(bm, (-32.2, -10.5, 0.62), (12.4, 6.4, 0.68), mat_idx=0)
    add_box(bm, (-32.2, -10.5, 0.96 + 1.7), (10.8, 5.2, 3.4), mat_idx=4)
    add_box(bm, (-32.2, -13.12, 0.96 + 1.8), (8.6, 0.12, 1.8), mat_idx=3)
    add_curved_xieshan_roof(bm, -32.2, -10.5, 4.42, 13.2, 7.4, 2.45, 7.6, 8, 7, 9, ribs_x=14)

    # 东路：两层重檐绿剪边藏书楼「霞翥楼（味腴书屋）」（X = +32.2, Y = +8.5）+ 东戏台/南殿（Y = -10.5）
    add_two_story_tower(32.2, 8.5, 14.8, 8.2, mat_tile=8, mat_trim=7)
    add_box(bm, (32.2, -10.5, 0.62), (12.4, 6.4, 0.68), mat_idx=0)
    add_box(bm, (32.2, -10.5, 0.96 + 1.7), (10.8, 5.2, 3.4), mat_idx=4)
    add_box(bm, (32.2, -13.12, 0.96 + 1.8), (8.6, 0.12, 1.8), mat_idx=3)
    add_curved_xieshan_roof(bm, 32.2, -10.5, 4.42, 13.2, 7.4, 2.45, 7.6, 8, 7, 9, ribs_x=14)

    # 皇家红墙黄琉璃瓦顶宫墙（合围三路宫殿，宫门左右对称展开）
    add_palace_wall(-22.8, -16.5, -10.6, -16.5, mat_cap=6)  # 宫门西翼红墙
    add_palace_wall(10.6, -16.5, 22.8, -16.5, mat_cap=6)    # 宫门东翼红墙
    add_palace_wall(-22.8, -16.5, -22.8, 32.0, mat_cap=6)   # 中路西红墙
    add_palace_wall(22.8, -16.5, 22.8, 32.0, mat_cap=6)     # 中路东红墙
    add_palace_wall(-41.5, -18.5, -22.8, -18.5, mat_cap=7)  # 西路南墙
    add_palace_wall(22.8, -18.5, 41.5, -18.5, mat_cap=7)    # 东路南墙
    add_palace_wall(-41.5, -18.5, -41.5, 32.0, mat_cap=7)   # 西外红墙
    add_palace_wall(41.5, -18.5, 41.5, 32.0, mat_cap=7)     # 东外红墙
    add_palace_wall(-41.5, 32.0, 41.5, 32.0, mat_cap=6)     # 北外后墙

    bm.to_mesh(mesh)
    bm.free()
    return obj


# ---------------------------------------------------------------------------
# 4. 北侧假山叠石与深秋苍松、丹枫、金黄银杏
# ---------------------------------------------------------------------------
def build_landscape_and_autumn_trees(col):
    obj, mesh = new_mesh_obj("Hanjingtang_Landscape_Autumn", col)
    mat_list = [
        MATS["RockTaihu"],     # 0
        MATS["Bark"],          # 1
        MATS["PineFoliage"],   # 2
        MATS["AutumnGold"],    # 3
        MATS["AutumnCrimson"], # 4
    ]
    for m in mat_list:
        mesh.materials.append(m)
    bm = bmesh.new()

    def add_rock(cx, cy, cz, sx, sy, sz, seed_v):
        rng = random.Random(seed_v)
        ret = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
        verts = set(ret["verts"])
        for v in verts:
            n = 0.78 + 0.42 * math.sin(v.co.x * 3.0 + seed_v) * math.cos(v.co.y * 2.8 - seed_v)
            v.co.x = cx + v.co.x * sx * n
            v.co.y = cy + v.co.y * sy * n
            v.co.z = cz + v.co.z * sz * (0.85 + 0.30 * rng.random())
        for f in bm.faces:
            if all(v in verts for v in f.verts):
                f.material_index = 0

    def add_pine(cx, cy, z0, h=11.0, r=3.4, seed_v=1):
        rng = random.Random(seed_v)
        lx, ly = rng.uniform(-0.7, 0.7), rng.uniform(-0.7, 0.7)
        add_cyl(bm, (cx, cy, z0 - 0.25), (cx + lx * 0.5, cy + ly * 0.5, z0 + h * 0.5), 0.35, 0.24, segs=6, mat_idx=1)
        add_cyl(bm, (cx + lx * 0.5, cy + ly * 0.5, z0 + h * 0.5), (cx + lx, cy + ly, z0 + h * 0.88), 0.24, 0.14, segs=6, mat_idx=1)
        for ox, oy, hz, rs, hs in [(0, 0, 0.94, 1.0, 0.40), (0.55, 0.25, 0.75, 0.82, 0.34), (-0.52, -0.32, 0.68, 0.78, 0.34)]:
            ret = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
            verts = set(ret["verts"])
            tx, ty, tz = cx + lx + ox * r, cy + ly + oy * r, z0 + h * hz
            for v in verts:
                v.co.x = tx + v.co.x * r * rs
                v.co.y = ty + v.co.y * r * rs
                v.co.z = tz + v.co.z * r * hs
            for f in bm.faces:
                if all(v in verts for v in f.verts):
                    f.material_index = 2

    def add_autumn_tree(cx, cy, z0, h=8.8, r=3.1, mat_leaf=3, seed_v=1):
        rng = random.Random(seed_v)
        lx, ly = rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5)
        add_cyl(bm, (cx, cy, z0 - 0.25), (cx + lx, cy + ly, z0 + h * 0.55), 0.30, 0.18, segs=6, mat_idx=1)
        for k in range(4):
            ang = k * 1.57 + seed_v * 0.3
            dist = r * (0.0 if k == 0 else 0.45)
            rad = r * (0.68 if k == 0 else 0.56)
            ret = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
            verts = set(ret["verts"])
            tx, ty, tz = cx + lx + math.cos(ang) * dist, cy + ly + math.sin(ang) * dist, z0 + h * (0.78 if k == 0 else 0.60)
            for v in verts:
                v.co.x = tx + v.co.x * rad
                v.co.y = ty + v.co.y * rad
                v.co.z = tz + v.co.z * rad * 1.05
            for f in bm.faces:
                if all(v in verts for v in f.verts):
                    f.material_index = mat_leaf

    # 北侧「得胜概」假山叠石群 + 庭院赏石
    for r in [
        (-16.0, 41.0, 1.8, 6.2, 4.2, 3.6, 11),
        (0.0, 43.0, 2.2, 8.5, 5.2, 4.4, 12),
        (16.0, 41.0, 1.8, 6.2, 4.2, 3.5, 13),
        (-28.0, -2.5, 0.72, 2.2, 1.6, 1.45, 14),
        (28.0, -2.5, 0.72, 2.2, 1.6, 1.45, 15),
        (-14.5, -30.5, 0.65, 2.0, 1.5, 1.35, 16),
        (14.5, -30.5, 0.65, 2.0, 1.5, 1.35, 17),
    ]:
        add_rock(*r)

    # 苍松群（避开中轴琉璃牌楼、宫门及含经堂「堂經含」御匾视线！）
    for p in [
        (-36.5, -24.5, 0.24, 11.2, 3.5, 101),
        (-25.5, -26.0, 0.24, 10.6, 3.3, 102),
        (25.5, -26.0, 0.24, 10.6, 3.3, 103),
        (37.0, -24.0, 0.24, 11.2, 3.5, 104),
        (-37.0, 22.0, 0.24, 11.6, 3.6, 105),
        (37.0, 22.0, 0.24, 11.6, 3.6, 106),
        (-11.5, -9.8, 0.285, 8.8, 2.6, 107),
        (11.5, -9.8, 0.285, 8.8, 2.6, 108),
        (-24.0, 40.5, 0.24, 12.0, 3.8, 109),
        (24.0, 40.5, 0.24, 12.0, 3.8, 110),
        (-32.0, -48.0, 0.24, 10.4, 3.3, 111),
        (32.0, -48.0, 0.24, 10.4, 3.3, 112),
    ]:
        add_pine(*p)

    # 深秋金黄银杏与丹枫（点亮皇家黄瓦红墙秋韵！）
    for t in [
        (-36.5, -1.5, 0.24, 9.2, 3.1, 3, 201),   # 银杏金黄
        (36.5, -1.5, 0.24, 9.2, 3.1, 3, 202),    # 银杏金黄
        (-26.0, 21.0, 0.24, 8.8, 3.0, 4, 203),   # 丹枫
        (26.0, 21.0, 0.24, 8.8, 3.0, 4, 204),    # 丹枫
        (-11.8, 14.8, 0.285, 8.4, 2.7, 3, 205),  # 内院银杏
        (11.8, 14.8, 0.285, 8.4, 2.7, 3, 206),   # 内院银杏
        (-17.5, -48.0, 0.24, 8.2, 3.0, 4, 207),  # 南岸丹枫
        (18.5, -47.8, 0.24, 8.0, 2.9, 3, 208),   # 南岸银杏
    ]:
        add_autumn_tree(*t)

    bm.to_mesh(mesh)
    bm.free()
    return obj


# ---------------------------------------------------------------------------
# 世界光影、远景衬板与相机
# ---------------------------------------------------------------------------
def setup_world(mode="sky"):
    scene = bpy.context.scene
    world = bpy.data.worlds.new("World_" + mode)
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")

    if mode == "sky":
        sky = nt.nodes.new("ShaderNodeTexSky")
        try:
            sky.sky_type = "MULTIPLE_SCATTERING"
        except TypeError:
            sky.sky_type = "NISHITA"
        sky.sun_disc = True
        sky.sun_size = math.radians(0.65)
        sky.sun_intensity = 1.0
        sky.sun_elevation = math.radians(16.0)
        # 东南偏南暖金斜阳，照亮明黄琉璃瓦、琉璃牌楼与「堂經含」御匾！
        sky.sun_rotation = math.radians(312.0)
        sky.altitude = 55.0
        if hasattr(sky, "air_density"):
            sky.air_density = 1.45
        if hasattr(sky, "aerosol_density"):
            sky.aerosol_density = 1.85
        elif hasattr(sky, "dust_density"):
            sky.dust_density = 1.85
        if hasattr(sky, "ozone_density"):
            sky.ozone_density = 1.25
        bg.inputs["Strength"].default_value = 0.23
        nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    else:
        bg.inputs["Color"].default_value = (0.89, 0.865, 0.815, 1.0)
        bg.inputs["Strength"].default_value = 1.0
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    for o in list(bpy.data.objects):
        if o.type == "LIGHT":
            bpy.data.objects.remove(o, do_unlink=True)
    if mode != "sky":
        sd = bpy.data.lights.new("StudioSun", type="SUN")
        sd.energy = 2.6
        sd.color = (1.0, 0.94, 0.85)
        so = bpy.data.objects.new("StudioSun", sd)
        bpy.context.scene.collection.objects.link(so)
        so.rotation_euler = Euler((math.radians(56), math.radians(12), math.radians(-38)), "XYZ")


def add_horizon_backdrop(col):
    obj, mesh = new_mesh_obj("Hero_Horizon_Backdrop", col)
    mat_land = make_mat("HorizonLand", (0.145, 0.185, 0.088), roughness=0.95)
    mat_hill = make_mat("HorizonHill", (0.24, 0.295, 0.285), roughness=0.95)
    mesh.materials.append(mat_land)
    mesh.materials.append(mat_hill)
    bm = bmesh.new()
    add_box(bm, (0.0, 40.0, -1.75), (1400.0, 1400.0, 0.4), mat_idx=0)
    n_seg = 48
    r_hill = 420.0
    for i in range(n_seg):
        a0 = math.radians(-10.0 + i * (200.0 / n_seg))
        a1 = math.radians(-10.0 + (i + 1) * (200.0 / n_seg))
        h0 = 22.0 + 16.0 * math.sin(i * 0.42) + 8.0 * math.cos(i * 0.88)
        h1 = 22.0 + 16.0 * math.sin((i + 1) * 0.42) + 8.0 * math.cos((i + 1) * 0.88)
        f = bm.faces.new((
            bm.verts.new((r_hill * math.cos(a0), r_hill * math.sin(a0), -2.0)),
            bm.verts.new((r_hill * math.cos(a1), r_hill * math.sin(a1), -2.0)),
            bm.verts.new((r_hill * math.cos(a1), r_hill * math.sin(a1), h1)),
            bm.verts.new((r_hill * math.cos(a0), r_hill * math.sin(a0), h0)),
        ))
        f.material_index = 1
    bm.to_mesh(mesh)
    bm.free()
    return obj


def make_camera(name, loc, target, lens=34.0, ortho=False, ortho_scale=116.0):
    cd = bpy.data.cameras.new(name)
    co = bpy.data.objects.new(name, cd)
    bpy.context.scene.collection.objects.link(co)
    co.location = Vector(loc)
    co.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    if ortho:
        cd.type = "ORTHO"
        cd.ortho_scale = ortho_scale
    else:
        cd.type = "PERSP"
        cd.lens = lens
    cd.clip_start = 0.2
    cd.clip_end = 1500.0
    return co


def save_webp(png_path, webp_path, quality=90, bg_hex=None):
    code = r"""
import json, sys
from PIL import Image
cfg = json.loads(sys.argv[1])
im = Image.open(cfg["src"])
if cfg["bg"] is not None:
    bg = Image.new("RGB", im.size, tuple(cfg["bg"]))
    bg.paste(im, mask=im.split()[3] if im.mode == "RGBA" else None)
    bg.save(cfg["dst"], "WEBP", quality=cfg["q"], method=6)
else:
    im.convert("RGB").save(cfg["dst"], "WEBP", quality=cfg["q"], method=6)
"""
    subprocess.run(["python3", "-c", code, json.dumps({"src": str(png_path), "dst": str(webp_path), "q": quality, "bg": bg_hex})], check=True)


def main():
    clear_scene()
    init_materials()

    col = bpy.data.collections.new("Hanjingtang")
    bpy.context.scene.collection.children.link(col)

    build_island_canal_and_bridge(col)
    build_axial_palace_sequence(col)
    build_wings_towers_and_walls(col)
    build_landscape_and_autumn_trees(col)

    # 1. 导出纯净无压缩 Y-up GLB
    bpy.ops.export_scene.gltf(
        filepath=str(GLB_PATH),
        export_format="GLB",
        export_yup=True,
        export_apply=True,
        export_draco_mesh_compression_enable=False,
        export_image_format="JPEG",
        export_image_quality=88,
        export_lights=False,
        export_cameras=False,
    )
    glb_mb = GLB_PATH.stat().st_size / (1024 * 1024)
    tris = sum(len(o.data.polygons) * 2 for o in col.objects if o.type == "MESH")
    print(f"[EXPORT] {GLB_PATH.name}: {glb_mb:.2f} MB (~{tris} tris)")

    # 2. 渲染东南偏南三四分英雄视图（完整囊括南湖御桥、三间琉璃牌楼、含经堂宫门、明黄七间含经堂正殿「堂經含」、西梵香楼与东霞翥楼！）
    horizon_obj = add_horizon_backdrop(col)
    setup_world("sky")
    cam_hero = make_camera("Cam_Hero", loc=(48.0, -78.0, 35.0), target=(-1.0, 2.5, 4.8), lens=34.0)
    bpy.context.scene.camera = cam_hero
    configure_render(samples=96, res_x=2940, res_y=1912, transparent=False)
    tmp_hero = RENDER_DIR / "_tmp_hero.png"
    bpy.context.scene.render.filepath = str(tmp_hero)
    bpy.ops.render.render(write_still=True)
    save_webp(tmp_hero, RENDER_DIR / "hanjingtang-hero.webp", quality=90)
    tmp_hero.unlink(missing_ok=True)

    bpy.data.objects.remove(horizon_obj, do_unlink=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))

    # 3. 渲染博物馆三视图（正立面、侧面、斜俯视，统一 #F2EFE9 背景）
    setup_world("studio")
    configure_render(samples=64, res_x=1920, res_y=1200, transparent=True)
    studio_bg = (242, 239, 233)

    views = [
        ("front", (0.0, -138.0, 11.5), (0.0, 0.0, 5.0), True, 114.0),
        ("side", (138.0, 0.0, 11.5), (0.0, 0.0, 5.0), True, 120.0),
        ("oblique", (76.0, -84.0, 60.0), (0.0, 1.0, 4.0), False, 38.0),
    ]
    for tag, loc, tgt, is_ortho, val in views:
        cam = make_camera(f"Cam_{tag}", loc=loc, target=tgt, lens=val if not is_ortho else 50.0, ortho=is_ortho, ortho_scale=val)
        bpy.context.scene.camera = cam
        tmp_png = RENDER_DIR / f"_tmp_{tag}.png"
        bpy.context.scene.render.filepath = str(tmp_png)
        bpy.ops.render.render(write_still=True)
        save_webp(tmp_png, RENDER_DIR / f"hanjingtang-{tag}.webp", quality=90, bg_hex=studio_bg)
        tmp_png.unlink(missing_ok=True)

    print("[DONE] Hanjingtang 3D assets rendered successfully!")


if __name__ == "__main__":
    main()
