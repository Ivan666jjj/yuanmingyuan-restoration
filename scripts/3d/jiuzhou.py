#!/usr/bin/env python3
"""
圆明园数字复原计划 — 圆明园 · 九洲清晏（jiuzhou）全环境参数化三维建模脚本
Blender 5.3.1 · 零外部贴图依赖 · 零本机私有路径 · 输出无压缩 Y-up GLB + 四视图 WebP

历史依据与空间格局（《圆明园四十景图咏·九洲清晏》1744 乾隆盛期绢本彩绘 + 样式雷图档 + 遗址考古）：
- 选址：圆明园前湖以北、后湖以南的九洲核心主岛，南临前湖与考古出土汉白玉「如意桥」，北枕浩渺后湖与水码头。
- 中轴三进帝王寝宫序列（史载乾隆盛期追求「不施丹雘」「林泉之趣」，三进主殿皆覆素雅官式青灰筒瓦卷棚歇山顶）：
  1. 第一进「圆明园殿」（面阔五间，悬康熙御书右起「園明圓」匾额），坐于汉白玉须弥座高台；
  2. 第二进「奉三无私殿」（面阔七间，悬右起「私無三奉」匾额），东西抄手游廊合围一进庭院；
  3. 第三进「九洲清晏殿」（乾隆盛期面阔七间带北向三间后抱厦，悬雍正御书右起「晏清洲九」匾额），
     东西三间配殿合围二进寝宫庭院，殿后直出后湖亲水白玉月台与龙舟水码头。
- 东西两路配景：西路建两层「清晖阁」配太湖叠石与古松群，东路建东厢院落与朱红宫墙，环以初秋古松、垂柳与微金银杏。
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

GLB_PATH = SCRIPT_DIR / "jiuzhou.glb"
BLEND_PATH = SCRIPT_DIR / "圆明园九洲清晏_全环境_v01.blend"

random.seed(1744)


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
# 自绘御书匾额贴图（右起繁体金字 + 朱红御印，调用系统 Python Pillow）
# ---------------------------------------------------------------------------
def make_plaque_texture(filename, chars, bg=(18, 22, 36), border=(192, 158, 90)):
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
draw.rectangle([32, 32, w - 33, h - 33], outline=(142, 114, 62), width=4)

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

n = len(chars)
xs = [220, 512, 804] if n == 3 else [165, 390, 634, 859]
cy = 186
gold = (238, 208, 128)
for ch, cx in zip(chars, xs):
    bbox = draw.textbbox((0, 0), ch, font=font, stroke_width=2)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx = cx - tw / 2 - bbox[0]
    ty = cy - th / 2 - bbox[1]
    draw.text((tx + 3, ty + 4), ch, font=font, fill=(8, 10, 16), stroke_width=2, stroke_fill=(8, 10, 16))
    draw.text((tx, ty), ch, font=font, fill=gold, stroke_width=2, stroke_fill=gold)

# 顶部正中朱红御印
draw.rectangle([490, 38, 534, 88], fill=(176, 36, 28), outline=(218, 78, 62), width=2)
img.save(cfg["out"], "PNG")
"""
    payload = json.dumps({"chars": chars, "bg": bg, "border": border, "out": str(out_path)})
    subprocess.run(["python3", "-c", code, payload], check=True)
    return out_path


# ---------------------------------------------------------------------------
# PBR 材质库（沉稳北京初秋暖阳配色：青灰筒瓦、栗红檐柱、汉白玉台基、翡翠湖水）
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
    make_mat("RoofGray", (0.145, 0.152, 0.168), roughness=0.62)           # 素雅官式青灰筒瓦（布瓦）
    make_mat("RoofRidge", (0.115, 0.122, 0.135), roughness=0.56)          # 青灰瓦正脊与垂脊
    make_mat("RoofGoldTrim", (0.76, 0.56, 0.16), roughness=0.28, metallic=0.72)  # 鎏金宝顶/吻兽小饰
    make_mat("WoodRed", (0.30, 0.068, 0.046), roughness=0.44, coat=0.18)  # 皇家栗红/朱红柱梁
    make_mat("EaveTeal", (0.052, 0.180, 0.165), roughness=0.52)           # 苏式/旋子青绿彩画额枋
    make_mat("EaveBlue", (0.052, 0.092, 0.195), roughness=0.52)           # 石青彩画平板枋
    make_mat("GoldTrim", (0.78, 0.58, 0.18), roughness=0.28, metallic=0.76)  # 鎏金匾框与雀替
    make_mat("WallRed", (0.37, 0.102, 0.078), roughness=0.78)             # 皇家朱红宫墙
    make_mat("WallGray", (0.33, 0.325, 0.315), roughness=0.82)            # 青砖槛墙与山墙
    make_mat("WindowPaper", (0.82, 0.775, 0.685), roughness=0.68)         # 暖白隔扇窗纸
    make_mat("MarbleWhite", (0.76, 0.725, 0.66), roughness=0.54)          # 汉白玉栏杆/如意桥/丹陛
    make_mat("StoneGray", (0.41, 0.395, 0.37), roughness=0.76)            # 青白石台基/驳岸
    make_mat("BrickCourt", (0.335, 0.325, 0.305), roughness=0.82)         # 庭院青砖墁地
    make_mat("PathStone", (0.57, 0.545, 0.49), roughness=0.72)            # 中轴御道方石
    make_mat("RockTaihu", (0.33, 0.318, 0.30), roughness=0.86)            # 太湖/房山叠石
    make_mat("LakeWater", (0.048, 0.168, 0.158), roughness=0.07, coat=0.65)  # 前湖/后湖碧水
    make_mat("LakeBed", (0.042, 0.088, 0.078), roughness=0.92)            # 湖底
    make_mat("GrassEarlyAutumn", (0.165, 0.235, 0.088), roughness=0.88)   # 初秋润绿草坪
    make_mat("SoilBase", (0.19, 0.165, 0.135), roughness=0.92)            # 底座土层
    make_mat("Bark", (0.175, 0.12, 0.082), roughness=0.86)                # 树干
    make_mat("PineFoliage", (0.052, 0.142, 0.050), roughness=0.78)        # 古松深绿
    make_mat("WillowFoliage", (0.145, 0.265, 0.082), roughness=0.76)      # 临水垂柳
    make_mat("AutumnGold", (0.64, 0.42, 0.075), roughness=0.74)           # 初秋金黄银杏点缀

    p_ymy = make_plaque_texture("plaque_yuanmingyuan.png", ["園", "明", "圓"])
    p_fsws = make_plaque_texture("plaque_fengsanwusi.png", ["私", "無", "三", "奉"])
    p_jzqy = make_plaque_texture("plaque_jiuzhouqingyan.png", ["晏", "清", "洲", "九"])
    make_plaque_mat("PlaqueYMY", p_ymy)
    make_plaque_mat("PlaqueFSWS", p_fsws)
    make_plaque_mat("PlaqueJZQY", p_jzqy)


# ---------------------------------------------------------------------------
# 几何建模原语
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


def add_cyl(bm, p0, p1, r0, r1=None, segs=9, mat_idx=0):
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
    mat_ridge,
    mat_gold,
    juanpeng=True,
    ribs_x=20,
    rot_z=0.0,
):
    """清式举折卷棚歇山顶 / 歇山顶（内嵌山花零穿模 + 立体筒瓦瓦垄 + 起翘飞檐）。"""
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
        curve = (math.cos(u * math.pi * 0.5) ** 1.14) if juanpeng else ((1.0 - u) ** 1.48)
        corner = (abs(lx) / hx) ** 2.6 * (abs(ly) / hy) ** 2.6
        return eave_z + ridge_h * curve + 0.32 * corner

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
            f = bm.faces.new((grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix]))
            f.material_index = mat_tile
            f.smooth = True
            fb = bm.faces.new((bot_grid[iy][ix], bot_grid[iy + 1][ix], bot_grid[iy + 1][ix + 1], bot_grid[iy][ix + 1]))
            fb.material_index = mat_tile

    for ix in range(nx):
        for iy_e, flip in ((0, False), (ny, True)):
            vs = (grid[iy_e][ix], bot_grid[iy_e][ix], bot_grid[iy_e][ix + 1], grid[iy_e][ix + 1])
            f = bm.faces.new(vs if not flip else tuple(reversed(vs)))
            f.material_index = mat_ridge
    for iy in range(ny):
        for ix_e, flip in ((0, True), (nx, False)):
            vs = (grid[iy][ix_e], bot_grid[iy][ix_e], bot_grid[iy + 1][ix_e], grid[iy + 1][ix_e])
            f = bm.faces.new(vs if not flip else tuple(reversed(vs)))
            f.material_index = mat_ridge

    # 筒瓦瓦垄（南北两坡立体棱线）
    for i in range(1, ribs_x):
        lx = -hx * 0.92 + (1.84 * hx) * (i / ribs_x)
        if abs(lx) > rl + (hx - rl) * 0.55:
            continue
        for sy in (-1.0, 1.0):
            p0 = to_world(lx, sy * 0.25, roof_z(lx, sy * 0.25) + 0.03)
            p1 = to_world(lx, sy * hy * 0.52, roof_z(lx, sy * hy * 0.52) + 0.03)
            p2 = to_world(lx, sy * hy * 0.98, roof_z(lx, sy * hy * 0.98) + 0.03)
            add_cyl(bm, p0, p1, 0.042, 0.042, segs=4, mat_idx=mat_tile)
            add_cyl(bm, p1, p2, 0.042, 0.042, segs=4, mat_idx=mat_tile)

    # 卷棚柔和双圆脊 或 普通歇山正脊
    if juanpeng:
        for sy in (-0.34, 0.34):
            add_cyl(bm, to_world(-rl, sy, roof_z(-rl, sy) + 0.06), to_world(rl, sy, roof_z(rl, sy) + 0.06), 0.085, 0.085, segs=5, mat_idx=mat_ridge)
    else:
        rz = eave_z + ridge_h + 0.14
        add_box(bm, to_world(0, 0, rz), (ridge_len_x + 0.35, 0.30, 0.32), mat_idx=mat_ridge, rot_z=rot_z)
        for sx in (-1.0, 1.0):
            add_box(bm, to_world(sx * (rl + 0.04), 0, rz + 0.22), (0.30, 0.24, 0.38), mat_idx=mat_gold, rot_z=rot_z)

    # 四条戗脊与檐角走兽
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            p_start = to_world(sx * rl, sy * (0.34 if juanpeng else 0.0), roof_z(sx * rl, sy * 0.34) + 0.11)
            p_mid = to_world(sx * (rl + (hx - rl) * 0.55), sy * hy * 0.55, roof_z(sx * (rl + (hx - rl) * 0.55), sy * hy * 0.55) + 0.09)
            p_end = to_world(sx * hx * 0.99, sy * hy * 0.99, roof_z(sx * hx * 0.99, sy * hy * 0.99) + 0.11)
            add_cyl(bm, p_start, p_mid, 0.10, 0.09, segs=5, mat_idx=mat_ridge)
            add_cyl(bm, p_mid, p_end, 0.09, 0.085, segs=5, mat_idx=mat_ridge)
            add_box(bm, p_end + Vector((0, 0, 0.10)), (0.13, 0.13, 0.20), mat_idx=mat_gold, rot_z=rot_z)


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
    if facing_y < 0:
        v_bl = bm.verts.new((cx - hw, fy, cz - hh))
        v_br = bm.verts.new((cx + hw, fy, cz - hh))
        v_tr = bm.verts.new((cx + hw, fy + tilt, cz + hh))
        v_tl = bm.verts.new((cx - hw, fy + tilt, cz + hh))
    else:
        v_bl = bm.verts.new((cx + hw, fy, cz - hh))
        v_br = bm.verts.new((cx - hw, fy, cz - hh))
        v_tr = bm.verts.new((cx - hw, fy + tilt, cz + hh))
        v_tl = bm.verts.new((cx + hw, fy + tilt, cz + hh))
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
            @ Matrix.Diagonal((width * 0.34, slab_len, 0.18, 1.0))
        )
        ret = bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
        verts = set(ret["verts"])
        for f in bm.faces:
            if all(v in verts for v in f.verts):
                f.material_index = mat_rail


# ---------------------------------------------------------------------------
# 1. 九洲主岛、前湖、后湖、如意桥、水码头与中轴青砖御道
# ---------------------------------------------------------------------------
def build_island_lakes_and_bridge(col):
    obj, mesh = new_mesh_obj("Jiuzhou_Island_And_Lakes", col)
    mat_list = [
        MATS["SoilBase"],         # 0
        MATS["GrassEarlyAutumn"], # 1
        MATS["LakeBed"],          # 2
        MATS["LakeWater"],        # 3
        MATS["StoneGray"],        # 4
        MATS["BrickCourt"],       # 5
        MATS["PathStone"],        # 6
        MATS["MarbleWhite"],      # 7
    ]
    for m in mat_list:
        mesh.materials.append(m)
    bm = bmesh.new()

    # 统一平整有界底座（底面平齐 z = -1.80，绝无底面穿模）
    W, D = 96.0, 104.0
    add_box(bm, (0.0, 0.0, -1.40), (W, D, 0.80), mat_idx=0)  # z: -1.80 .. -1.00
    add_box(bm, (0.0, 0.0, -0.84), (W - 0.1, D - 0.1, 0.32), mat_idx=2)
    add_box(bm, (0.0, 0.0, -0.46), (W - 0.1, D - 0.1, 0.22), mat_idx=3)  # 前湖/后湖水面 z = -0.35

    # 九洲清晏主岛陆地（Y ∈ [-30.8, +32.0]，东西通宽 92 m，南北临前湖与后湖！）
    add_box(bm, (0.0, 0.6, -0.32), (92.0, 62.8, 1.12), mat_idx=1)  # 岛面 z = +0.24
    # 前湖南岸对岸草坡（Y ∈ [-51.5, -42.5]，与如意桥南端相接）
    add_box(bm, (0.0, -47.0, -0.32), (94.0, 9.0, 1.12), mat_idx=1)
    add_box(bm, (0.0, -42.4, -0.24), (94.2, 0.72, 1.16), mat_idx=4)  # 前湖南驳岸
    # 主岛南北东西青石驳岸
    add_box(bm, (0.0, -30.8, -0.24), (92.4, 0.78, 1.16), mat_idx=4)  # 南临前湖驳岸 z_top = +0.34
    add_box(bm, (0.0, 32.0, -0.24), (92.4, 0.78, 1.16), mat_idx=4)   # 北临后湖驳岸
    add_box(bm, (-46.0, 0.6, -0.24), (0.72, 63.4, 1.16), mat_idx=4)
    add_box(bm, (46.0, 0.6, -0.24), (0.72, 63.4, 1.16), mat_idx=4)

    # 后湖西北/东北邻近九洲小岛边角（暗示「九洲环湖」格局！）
    for sx in (-1.0, 1.0):
        add_box(bm, (sx * 39.0, 46.8, -0.32), (16.5, 9.5, 1.12), mat_idx=1)
        add_box(bm, (sx * 39.0, 42.0, -0.24), (16.8, 0.65, 1.14), mat_idx=4)

    # 中路三进宫殿青砖墁地院落（X ∈ [-22.5, +22.5], Y ∈ [-30.2, +31.4]）
    add_box(bm, (0.0, 0.6, 0.245), (45.0, 61.6, 0.08), mat_idx=5)  # 院面 z = +0.285
    # 中轴御道方石（贯通前湖临水广场—圆明园殿—奉三无私殿—九洲清晏殿—后湖月台）
    add_box(bm, (0.0, 0.6, 0.29), (5.6, 60.8, 0.04), mat_idx=6)
    # 东西横向连道（通向东侧如意桥与西路清晖阁）
    add_box(bm, (0.0, -28.0, 0.288), (44.0, 4.2, 0.04), mat_idx=6)

    # 前湖南岸临水汉白玉石栏（圆明园殿前临水御广场，东侧留如意桥桥口！）
    add_balustrade_line(bm, (-22.0, -30.4), (13.6, -30.4), 0.285, h=0.88, mat_idx=7, post_step=2.2)
    add_balustrade_line(bm, (19.4, -30.4), (24.0, -30.4), 0.285, h=0.88, mat_idx=7, post_step=2.2)

    # 考古出土「如意桥」（东南前湖上三孔/单孔优雅汉白玉拱桥：X = +16.5, Y = -42.4 .. -30.8）
    bx = 16.5
    by0, by1 = -42.4, -30.8
    bw = 4.2
    b_segs = 14
    arch_h = 1.65
    for i in range(b_segs):
        t0, t1 = i / b_segs, (i + 1) / b_segs
        tm = (t0 + t1) * 0.5
        ym = by0 + (by1 - by0) * tm
        dy = (by1 - by0) / b_segs + 0.06
        z_top = 0.34 + arch_h * math.sin(tm * math.pi)
        ang_x = math.atan2(arch_h * math.pi * math.cos(tm * math.pi), by1 - by0)
        m = Matrix.Translation((bx, ym, z_top - 0.20)) @ Matrix.Rotation(ang_x, 4, "X") @ Matrix.Diagonal((bw, dy, 0.40, 1.0))
        ret = bmesh.ops.create_cube(bm, size=1.0, matrix=m)
        verts = set(ret["verts"])
        for f in bm.faces:
            if all(v in verts for v in f.verts):
                f.material_index = 7
        for sx in (-1.0, 1.0):
            rx = bx + sx * (bw * 0.5 - 0.14)
            mr = Matrix.Translation((rx, ym, z_top + 0.40)) @ Matrix.Rotation(ang_x, 4, "X") @ Matrix.Diagonal((0.16, dy, 0.76, 1.0))
            ret2 = bmesh.ops.create_cube(bm, size=1.0, matrix=mr)
            verts2 = set(ret2["verts"])
            for f in bm.faces:
                if all(v in verts2 for v in f.verts):
                    f.material_index = 7
            if i % 2 == 0 or i == b_segs - 1:
                add_box(bm, (rx, ym, z_top + 0.50), (0.22, 0.22, 1.00), mat_idx=7)
    for by_e in (by0 + 0.55, by1 - 0.55):
        add_box(bm, (bx, by_e, -0.22), (bw + 0.30, 1.25, 1.25), mat_idx=4)
    # 南岸桥头御路引道
    add_box(bm, (bx, -47.0, 0.26), (4.8, 9.0, 0.08), mat_idx=6)

    # 前湖西侧南大桥（对称西侧引桥，位于 X = -28.0，丰富画面层次）
    bx_w = -28.0
    for i in range(10):
        tm = (i + 0.5) / 10.0
        ym = by0 + (by1 - by0) * tm
        dy = (by1 - by0) / 10.0 + 0.06
        z_top = 0.34 + 1.25 * math.sin(tm * math.pi)
        ang_x = math.atan2(1.25 * math.pi * math.cos(tm * math.pi), by1 - by0)
        m = Matrix.Translation((bx_w, ym, z_top - 0.18)) @ Matrix.Rotation(ang_x, 4, "X") @ Matrix.Diagonal((3.2, dy, 0.36, 1.0))
        ret = bmesh.ops.create_cube(bm, size=1.0, matrix=m)
        verts = set(ret["verts"])
        for f in bm.faces:
            if all(v in verts for v in f.verts):
                f.material_index = 7
        for sx in (-1.0, 1.0):
            add_box(bm, (bx_w + sx * 1.48, ym, z_top + 0.38), (0.14, dy, 0.72), mat_idx=7)
    for by_e in (by0 + 0.5, by1 - 0.5):
        add_box(bm, (bx_w, by_e, -0.22), (3.4, 1.15, 1.22), mat_idx=4)

    # 北岸后湖「亲水白玉月台与龙舟水码头」（正对九洲清晏殿北后抱厦，Y = +32.0 .. +39.0）
    add_box(bm, (0.0, 34.4, 0.02), (12.0, 5.2, 0.74), mat_idx=4)
    add_box(bm, (0.0, 37.6, -0.20), (8.2, 1.8, 0.44), mat_idx=4)
    add_box(bm, (0.0, 38.8, -0.34), (7.4, 1.1, 0.28), mat_idx=4)
    add_balustrade_line(bm, (-5.8, 32.2), (-5.8, 36.8), 0.38, h=0.88, mat_idx=7, post_step=1.8)
    add_balustrade_line(bm, (5.8, 32.2), (5.8, 36.8), 0.38, h=0.88, mat_idx=7, post_step=1.8)
    for sx in (-3.6, 3.6):
        add_cyl(bm, (sx, 38.2, -0.20), (sx, 38.2, 0.92), 0.16, 0.14, segs=8, mat_idx=7)

    bm.to_mesh(mesh)
    bm.free()
    return obj


# ---------------------------------------------------------------------------
# 2. 中轴三进帝王寝宫大殿：圆明园殿（5间）-> 奉三无私殿（7间）-> 九洲清晏殿（7间+3间后抱厦）
# ---------------------------------------------------------------------------
def build_axial_three_halls(col):
    obj, mesh = new_mesh_obj("Jiuzhou_Axial_ThreeHalls", col)
    mat_list = [
        MATS["StoneGray"],    # 0
        MATS["MarbleWhite"],  # 1
        MATS["WoodRed"],      # 2
        MATS["EaveTeal"],     # 3
        MATS["EaveBlue"],     # 4
        MATS["GoldTrim"],     # 5
        MATS["WindowPaper"],  # 6
        MATS["WallRed"],      # 7
        MATS["RoofGray"],     # 8
        MATS["RoofRidge"],    # 9
        MATS["RoofGoldTrim"], # 10
    ]
    for m in mat_list:
        mesh.materials.append(m)
    bm = bmesh.new()

    z_court = 0.285

    def add_imperial_hall(cy, bays, bay_w, depth, plat_h, col_h, roof_h, danbi_south=True, rear_baosha=False):
        w = bays * bay_w
        pw, pd = w + 3.6, depth + 3.0
        z_p = z_court + plat_h
        z_e = z_p + col_h

        # 须弥座台基 + 汉白玉压顶
        add_box(bm, (0.0, cy, (z_court + z_p) * 0.5), (pw, pd, plat_h), mat_idx=0)
        add_box(bm, (0.0, cy, z_p - 0.08), (pw + 0.28, pd + 0.28, 0.16), mat_idx=1)

        # 南北汉白玉栏杆（中央留御路踏跺口）
        ys, yn = cy - pd * 0.5 + 0.18, cy + pd * 0.5 - 0.18
        add_balustrade_line(bm, (-pw * 0.5 + 0.2, ys), (-2.8, ys), z_p, h=0.90, mat_idx=1)
        add_balustrade_line(bm, (2.8, ys), (pw * 0.5 - 0.2, ys), z_p, h=0.90, mat_idx=1)
        if not rear_baosha:
            add_balustrade_line(bm, (-pw * 0.5 + 0.2, yn), (-2.4, yn), z_p, h=0.90, mat_idx=1)
            add_balustrade_line(bm, (2.4, yn), (pw * 0.5 - 0.2, yn), z_p, h=0.90, mat_idx=1)
        add_stairs(bm, 0.0, ys - 0.18, z_court, z_p, 5.2, 2.05, steps=6, dir_y=-1.0, mat_step=0, mat_rail=1, danbi=danbi_south)
        if not rear_baosha:
            add_stairs(bm, 0.0, yn + 0.18, z_court, z_p, 4.4, 1.80, steps=6, dir_y=1.0, mat_step=0, mat_rail=1, danbi=False)

        # 柱网（外檐朱红圆柱 + 柱础）
        xs = [-w * 0.5 + i * bay_w for i in range(bays + 1)]
        for x in xs:
            for y in (cy - depth * 0.5, cy + depth * 0.5):
                add_cyl(bm, (x, y, z_p), (x, y, z_p + 0.16), 0.29, 0.25, segs=8, mat_idx=1)
                add_cyl(bm, (x, y, z_p + 0.14), (x, y, z_e), 0.21, 0.20, segs=9, mat_idx=2)

        # 殿身与南北隔扇亮窗
        core_w, core_d = w - 2.2, depth - 2.8
        add_box(bm, (0.0, cy, z_p + col_h * 0.5), (core_w, core_d, col_h - 0.12), mat_idx=7)
        for sy in (-1.0, 1.0):
            wy = cy + sy * (core_d * 0.5 + 0.04)
            for k in range(bays):
                bx0 = -core_w * 0.5 + k * (core_w / bays)
                bx1 = bx0 + (core_w / bays)
                bcx = (bx0 + bx1) * 0.5
                bw_in = (bx1 - bx0) - 0.28
                add_box(bm, (bcx, wy, z_p + 0.65), (bw_in, 0.12, 1.25), mat_idx=2)
                add_box(bm, (bcx, wy, z_p + 2.40), (bw_in, 0.10, 2.15), mat_idx=6)
                add_box(bm, (bcx, wy + sy * 0.04, z_p + 3.72), (bw_in, 0.08, 0.34), mat_idx=5)

        # 四面彩画额枋与斗拱
        add_box(bm, (0.0, cy - depth * 0.5, z_e - 0.28), (w + 0.35, 0.34, 0.52), mat_idx=3)
        add_box(bm, (0.0, cy + depth * 0.5, z_e - 0.28), (w + 0.35, 0.34, 0.52), mat_idx=3)
        add_box(bm, (-w * 0.5, cy, z_e - 0.28), (0.34, depth + 0.35, 0.52), mat_idx=3)
        add_box(bm, (w * 0.5, cy, z_e - 0.28), (0.34, depth + 0.35, 0.52), mat_idx=3)
        add_box(bm, (0.0, cy, z_e + 0.16), (w + 0.85, depth + 0.75, 0.34), mat_idx=4)
        for sy in (-1.0, 1.0):
            n_dg = bays * 3
            for i in range(n_dg):
                dx = -w * 0.46 + i * (w * 0.92 / max(1, n_dg - 1))
                add_box(bm, (dx, cy + sy * (depth * 0.5 + 0.28), z_e + 0.12), (0.26, 0.42, 0.28), mat_idx=5)

        # 素雅官式青灰筒瓦卷棚歇山大屋顶（史实：乾隆盛期九洲清晏中轴主殿皆灰瓦卷棚歇山）
        add_curved_xieshan_roof(
            bm,
            cx=0.0,
            cy=cy,
            eave_z=z_e + 0.26,
            span_x=w + 3.8,
            span_y=depth + 3.4,
            ridge_h=roof_h,
            ridge_len_x=w * 0.68,
            mat_tile=8,
            mat_ridge=9,
            mat_gold=10,
            juanpeng=True,
            ribs_x=bays * 5,
        )

        # 九洲清晏殿北向三间「后抱厦」（直面后湖水色与龙舟码头！）
        if rear_baosha:
            by_b = cy + depth * 0.5 + 2.45
            bw_b, bd_b = 11.8, 5.2
            add_box(bm, (0.0, by_b, (z_court + z_p) * 0.5), (bw_b + 2.6, bd_b + 2.2, plat_h), mat_idx=0)
            add_box(bm, (0.0, by_b, z_p - 0.08), (bw_b + 2.8, bd_b + 2.4, 0.16), mat_idx=1)
            add_stairs(bm, 0.0, by_b + bd_b * 0.5 + 1.1, z_court, z_p, 4.8, 1.85, steps=6, dir_y=1.0, mat_step=0, mat_rail=1, danbi=False)
            for bx in [-5.6, -1.9, 1.9, 5.6]:
                add_cyl(bm, (bx, by_b + bd_b * 0.5 - 0.15, z_p), (bx, by_b + bd_b * 0.5 - 0.15, z_e - 0.35), 0.19, 0.18, segs=8, mat_idx=2)
            add_box(bm, (0.0, by_b - 0.4, z_p + (col_h - 0.35) * 0.5), (bw_b - 1.2, bd_b - 1.2, col_h - 0.45), mat_idx=7)
            add_box(bm, (0.0, by_b + bd_b * 0.5 - 0.9, z_p + 2.25), (bw_b - 2.0, 0.12, 2.0), mat_idx=6)
            add_box(bm, (0.0, by_b + bd_b * 0.5 - 0.15, z_e - 0.55), (bw_b + 0.3, 0.30, 0.44), mat_idx=3)
            add_curved_xieshan_roof(
                bm,
                cx=0.0,
                cy=by_b,
                eave_z=z_e - 0.22,
                span_x=bw_b + 2.6,
                span_y=bd_b + 2.2,
                ridge_h=2.75,
                ridge_len_x=7.2,
                mat_tile=8,
                mat_ridge=9,
                mat_gold=10,
                juanpeng=True,
                ribs_x=14,
            )
        return z_e

    # 第一进：圆明园殿（面阔 5 间，总阔 19.5 m）
    ze1 = add_imperial_hall(cy=-19.5, bays=5, bay_w=3.9, depth=9.2, plat_h=1.10, col_h=4.45, roof_h=4.15, danbi_south=True)
    # 第二进：奉三无私殿（面阔 7 间，总阔 26.6 m）
    ze2 = add_imperial_hall(cy=1.0, bays=7, bay_w=3.8, depth=10.2, plat_h=1.20, col_h=4.65, roof_h=4.55, danbi_south=True)
    # 第三进：九洲清晏殿（面阔 7 间 + 北向三间后抱厦，总阔 26.6 m）
    ze3 = add_imperial_hall(cy=21.2, bays=7, bay_w=3.8, depth=10.2, plat_h=1.26, col_h=4.75, roof_h=4.65, danbi_south=True, rear_baosha=True)

    bm.to_mesh(mesh)
    bm.free()

    # 三道御书匾额（略低悬于南檐额枋下沿，确保西南高机位 100% 无遮挡！）
    add_plaque_mesh("Plaque_Yuanmingyuan", col, (0.0, -19.5 - 4.92, ze1 - 0.78), 3.15, 1.08, -1.0, MATS["PlaqueYMY"], MATS["GoldTrim"])
    add_plaque_mesh("Plaque_Fengsanwusi", col, (0.0, 1.0 - 5.42, ze2 - 0.80), 3.05, 1.02, -1.0, MATS["PlaqueFSWS"], MATS["GoldTrim"])
    add_plaque_mesh("Plaque_Jiuzhouqingyan", col, (0.0, 21.2 - 5.42, ze3 - 0.80), 3.05, 1.02, -1.0, MATS["PlaqueJZQY"], MATS["GoldTrim"])
    return obj


# ---------------------------------------------------------------------------
# 3. 东西配殿、抄手游廊、西路两层「清晖阁」、东路院落与朱红宫墙
# ---------------------------------------------------------------------------
def build_flanking_compounds_and_walls(col):
    obj, mesh = new_mesh_obj("Jiuzhou_Wings_And_Walls", col)
    mat_list = [
        MATS["StoneGray"],    # 0
        MATS["WoodRed"],      # 1
        MATS["EaveTeal"],     # 2
        MATS["WindowPaper"],  # 3
        MATS["WallRed"],      # 4
        MATS["WallGray"],     # 5
        MATS["RoofGray"],     # 6
        MATS["RoofRidge"],    # 7
        MATS["RoofGoldTrim"], # 8
    ]
    for m in mat_list:
        mesh.materials.append(m)
    bm = bmesh.new()

    z_court = 0.285

    def add_corridor(x0, y0, x1, y1, width=2.45):
        v0, v1 = Vector((x0, y0, 0.0)), Vector((x1, y1, 0.0))
        dv = v1 - v0
        length = dv.length
        if length < 0.6:
            return
        ang = math.atan2(dv.y, dv.x)
        mid = (v0 + v1) * 0.5
        z_cp = 0.64
        ch = 2.75
        z_ce = z_cp + ch
        add_box(bm, (mid.x, mid.y, (z_court + z_cp) * 0.5), (length + 0.3, width + 0.3, z_cp - z_court), mat_idx=0, rot_z=ang)
        n_bays = max(2, int(round(length / 3.2)))
        perp = Vector((-math.sin(ang), math.cos(ang), 0.0))
        for i in range(n_bays + 1):
            p = v0.lerp(v1, i / n_bays)
            for side in (-1.0, 1.0):
                cp = p + perp * (side * (width * 0.5 - 0.16))
                add_cyl(bm, (cp.x, cp.y, z_cp), (cp.x, cp.y, z_ce), 0.12, 0.11, segs=6, mat_idx=1)
        for side in (-1.0, 1.0):
            ep = mid + perp * (side * (width * 0.5 - 0.16))
            add_box(bm, (ep.x, ep.y, z_ce - 0.16), (length, 0.18, 0.28), mat_idx=2, rot_z=ang)
        add_curved_xieshan_roof(bm, mid.x, mid.y, z_ce + 0.02, length + 0.7, width + 1.15, 0.90, length + 0.3, 6, 7, 8, juanpeng=True, ribs_x=max(6, int(length)), rot_z=ang)

    def add_side_hall(cx, cy, span_len, depth, facing_x=1.0):
        z_p = 0.96
        h = 3.55
        z_e = z_p + h
        add_box(bm, (cx, cy, (z_court + z_p) * 0.5), (depth + 1.2, span_len + 1.2, z_p - z_court), mat_idx=0)
        add_box(bm, (cx - facing_x * 0.45, cy, z_p + h * 0.5), (depth - 1.0, span_len - 0.4, h), mat_idx=5)
        for k in range(4):
            yc = cy - span_len * 0.46 + k * (span_len * 0.92 / 3.0)
            add_cyl(bm, (cx + facing_x * (depth * 0.5 - 0.15), yc, z_p), (cx + facing_x * (depth * 0.5 - 0.15), yc, z_e), 0.16, 0.15, segs=7, mat_idx=1)
        add_box(bm, (cx + facing_x * (depth * 0.5 - 0.95), cy, z_p + 2.0), (0.12, span_len - 1.8, 1.95), mat_idx=3)
        add_box(bm, (cx + facing_x * (depth * 0.5 - 0.15), cy, z_e - 0.22), (0.28, span_len, 0.38), mat_idx=2)
        add_curved_xieshan_roof(bm, cx, cy, z_e + 0.08, span_len + 2.2, depth + 2.2, 2.55, span_len * 0.62, 6, 7, 8, juanpeng=True, ribs_x=14, rot_z=math.pi * 0.5)

    def add_palace_wall(x0, y0, x1, y1, h=3.2):
        v0, v1 = Vector((x0, y0, 0.0)), Vector((x1, y1, 0.0))
        dv = v1 - v0
        length = dv.length
        ang = math.atan2(dv.y, dv.x)
        mid = (v0 + v1) * 0.5
        add_box(bm, (mid.x, mid.y, z_court + 0.26), (length + 0.3, 0.62, 0.56), mat_idx=0, rot_z=ang)
        add_box(bm, (mid.x, mid.y, z_court + 0.52 + (h - 0.52) * 0.5), (length, 0.48, h - 0.52), mat_idx=4, rot_z=ang)
        add_box(bm, (mid.x, mid.y, z_court + h + 0.14), (length + 0.3, 0.92, 0.30), mat_idx=6, rot_z=ang)

    # 中路一进东西抄手游廊（连接圆明园殿与奉三无私殿）
    for sx in (-1.0, 1.0):
        add_corridor(sx * 18.0, -19.5, sx * 18.0, 1.0)
        add_corridor(sx * 11.8, -19.5, sx * 18.0, -19.5)
        add_corridor(sx * 15.6, 1.0, sx * 18.0, 1.0)

    # 中路二进东西配殿（面向二进庭院，各面阔 3 间 11.2 m）+ 游廊连接奉三无私殿与九洲清晏殿
    add_side_hall(-19.2, 11.2, 11.2, 5.8, facing_x=1.0)
    add_side_hall(19.2, 11.2, 11.2, 5.8, facing_x=-1.0)
    for sx in (-1.0, 1.0):
        add_corridor(sx * 18.0, 1.0, sx * 18.0, 5.6)
        add_corridor(sx * 18.0, 16.8, sx * 18.0, 21.2)
        add_corridor(sx * 15.6, 21.2, sx * 18.0, 21.2)

    # 西路：乾隆盛期两层「清晖阁」（X = -33.2, Y = +10.5，双檐灰瓦歇山顶，高耸入画！）
    qx, qy = -33.2, 10.5
    qw, qd = 13.8, 8.0
    z_qp = 1.05
    qh1, qh2 = 3.65, 3.10
    add_box(bm, (qx, qy, (z_court + z_qp) * 0.5), (qw + 2.2, qd + 2.2, z_qp - z_court), mat_idx=0)
    # 下层
    add_box(bm, (qx, qy, z_qp + qh1 * 0.5), (qw - 1.4, qd - 1.4, qh1), mat_idx=4)
    for ix in range(5):
        xc = qx - qw * 0.46 + ix * (qw * 0.92 / 4.0)
        for sy in (-1.0, 1.0):
            add_cyl(bm, (xc, qy + sy * qd * 0.46, z_qp), (xc, qy + sy * qd * 0.46, z_qp + qh1), 0.17, 0.16, segs=7, mat_idx=1)
    add_box(bm, (qx, qy - qd * 0.46 + 0.65, z_qp + 1.95), (qw - 2.4, 0.12, 1.95), mat_idx=3)
    add_box(bm, (qx, qy - qd * 0.46, z_qp + qh1 - 0.18), (qw, 0.26, 0.34), mat_idx=2)
    # 下檐腰檐
    add_curved_xieshan_roof(bm, qx, qy, z_qp + qh1 + 0.05, qw + 2.6, qd + 2.4, 1.35, qw * 0.68, 6, 7, 8, juanpeng=False, ribs_x=16)
    # 上层楼阁
    z_q2 = z_qp + qh1 + 1.15
    uw, ud = qw - 2.4, qd - 2.0
    add_box(bm, (qx, qy, z_q2 + qh2 * 0.5), (uw - 1.0, ud - 1.0, qh2), mat_idx=4)
    for ix in range(5):
        xc = qx - uw * 0.46 + ix * (uw * 0.92 / 4.0)
        for sy in (-1.0, 1.0):
            add_cyl(bm, (xc, qy + sy * ud * 0.46, z_q2), (xc, qy + sy * ud * 0.46, z_q2 + qh2), 0.15, 0.14, segs=7, mat_idx=1)
    add_box(bm, (qx, qy - ud * 0.46 + 0.45, z_q2 + 1.65), (uw - 1.8, 0.12, 1.65), mat_idx=3)
    add_box(bm, (qx, qy - ud * 0.46, z_q2 + qh2 - 0.16), (uw, 0.24, 0.30), mat_idx=2)
    add_curved_xieshan_roof(bm, qx, qy, z_q2 + qh2 + 0.06, uw + 2.8, ud + 2.6, 2.85, uw * 0.62, 6, 7, 8, juanpeng=False, ribs_x=14)

    # 西路南侧三间偏殿（X = -33.2, Y = -11.5）
    ex_w, ey_w = -33.2, -11.5
    add_box(bm, (ex_w, ey_w, 0.62), (12.8, 6.8, 0.68), mat_idx=0)
    add_box(bm, (ex_w, ey_w, 0.96 + 1.7), (11.2, 5.4, 3.4), mat_idx=5)
    add_box(bm, (ex_w, ey_w - 2.72, 0.96 + 1.8), (9.0, 0.12, 1.8), mat_idx=3)
    add_curved_xieshan_roof(bm, ex_w, ey_w, 4.42, 13.6, 7.6, 2.45, 7.8, 6, 7, 8, juanpeng=True, ribs_x=14)

    # 东路皇室后宫院落（对称五间正殿 X = +33.2, Y = +10.0 + 三间南殿 Y = -11.5）
    for ey_e, bw_e in [(10.0, 15.2), (-11.5, 11.4)]:
        ex_e = 33.2
        add_box(bm, (ex_e, ey_e, 0.64), (bw_e + 1.6, 7.2, 0.72), mat_idx=0)
        add_box(bm, (ex_e, ey_e, 1.00 + 1.8), (bw_e, 5.8, 3.6), mat_idx=4)
        add_box(bm, (ex_e, ey_e - 2.92, 1.00 + 1.9), (bw_e - 1.8, 0.12, 1.9), mat_idx=3)
        add_curved_xieshan_roof(bm, ex_e, ey_e, 4.66, bw_e + 2.4, 8.2, 2.75, bw_e * 0.65, 6, 7, 8, juanpeng=True, ribs_x=16)

    # 东西两路朱红灰瓦宫墙（合围严谨皇家内廷秩序，南侧留开敞临前湖视野不挡圆明园殿！）
    add_palace_wall(-23.2, -23.5, -23.2, 26.5)  # 中路西隔墙
    add_palace_wall(23.2, -23.5, 23.2, 26.5)    # 中路东隔墙
    add_palace_wall(-42.5, -23.5, -42.5, 26.5)  # 西外院墙
    add_palace_wall(42.5, -23.5, 42.5, 26.5)    # 东外院墙
    add_palace_wall(-42.5, -23.5, -23.2, -23.5) # 西院南墙
    add_palace_wall(23.2, -23.5, 42.5, -23.5)   # 东院南墙

    bm.to_mesh(mesh)
    bm.free()
    return obj


# ---------------------------------------------------------------------------
# 4. 初秋园林绿化：古松群（含清晖阁前古松）、临水垂柳、微金银杏与太湖叠石
# ---------------------------------------------------------------------------
def build_landscape_and_trees(col):
    obj, mesh = new_mesh_obj("Jiuzhou_Landscape_Trees", col)
    mat_list = [
        MATS["RockTaihu"],      # 0
        MATS["Bark"],           # 1
        MATS["PineFoliage"],    # 2
        MATS["WillowFoliage"],  # 3
        MATS["AutumnGold"],     # 4
    ]
    for m in mat_list:
        mesh.materials.append(m)
    bm = bmesh.new()

    def add_rock(cx, cy, cz, sx, sy, sz, seed_v):
        rng = random.Random(seed_v)
        ret = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
        verts = set(ret["verts"])
        for v in verts:
            n = 0.78 + 0.40 * math.sin(v.co.x * 3.0 + seed_v) * math.cos(v.co.y * 2.8 - seed_v)
            v.co.x = cx + v.co.x * sx * n
            v.co.y = cy + v.co.y * sy * n
            v.co.z = cz + v.co.z * sz * (0.85 + 0.28 * rng.random())
        for f in bm.faces:
            if all(v in verts for v in f.verts):
                f.material_index = 0

    def add_pine(cx, cy, z0, h=10.5, r=3.3, seed_v=1):
        rng = random.Random(seed_v)
        lx, ly = rng.uniform(-0.7, 0.7), rng.uniform(-0.7, 0.7)
        add_cyl(bm, (cx, cy, z0 - 0.25), (cx + lx * 0.5, cy + ly * 0.5, z0 + h * 0.5), 0.34, 0.24, segs=6, mat_idx=1)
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

    def add_deciduous(cx, cy, z0, h=8.6, r=3.2, mat_leaf=3, seed_v=1):
        rng = random.Random(seed_v)
        lx, ly = rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5)
        add_cyl(bm, (cx, cy, z0 - 0.25), (cx + lx, cy + ly, z0 + h * 0.55), 0.30, 0.18, segs=6, mat_idx=1)
        for k in range(4):
            ang = k * 1.57 + seed_v * 0.3
            dist = r * (0.0 if k == 0 else 0.46)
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

    # 湖岸太湖叠石群（前湖两岸、清晖阁前与后湖水码头两侧）
    for r in [
        (-18.5, -29.2, 0.65, 2.2, 1.5, 1.35, 11),
        (11.0, -29.2, 0.62, 1.9, 1.4, 1.25, 12),
        (22.5, -29.0, 0.70, 2.3, 1.6, 1.45, 13),
        (-31.0, 1.5, 0.72, 2.4, 1.8, 1.55, 14),
        (-28.5, 2.6, 0.58, 1.6, 1.4, 1.20, 15),
        (-13.5, 30.8, 0.68, 2.2, 1.6, 1.40, 16),
        (13.5, 30.8, 0.68, 2.2, 1.6, 1.40, 17),
    ]:
        add_rock(*r)

    # 古松群（含西路清晖阁院中著名的古松与庭院苍松，严格避开三道御匾视线！）
    for p in [
        (-36.5, -1.5, 0.24, 11.2, 3.4, 101),
        (-28.0, -2.2, 0.24, 10.6, 3.2, 102),
        (-38.0, 21.0, 0.24, 11.8, 3.6, 103),
        (-26.8, 22.5, 0.24, 10.8, 3.3, 104),
        (-11.8, -9.2, 0.285, 9.2, 2.8, 105),
        (11.8, -9.2, 0.285, 9.2, 2.8, 106),
        (27.5, -2.5, 0.24, 10.5, 3.2, 107),
        (38.0, 22.0, 0.24, 11.4, 3.5, 108),
        (27.0, 23.0, 0.24, 10.6, 3.2, 109),
        (-38.0, -47.2, 0.24, 10.2, 3.3, 110),
        (36.0, -47.0, 0.24, 10.5, 3.3, 111),
    ]:
        add_pine(*p)

    # 临水垂柳（前湖与后湖两岸、邻近九洲小岛）
    for w in [
        (-40.5, -27.5, 0.24, 8.6, 3.3, 3, 201),
        (39.5, -27.5, 0.24, 8.4, 3.2, 3, 202),
        (-17.5, 30.2, 0.24, 8.2, 3.1, 3, 203),
        (17.5, 30.2, 0.24, 8.2, 3.1, 3, 204),
        (-38.0, 45.8, 0.24, 8.8, 3.4, 3, 205),
        (38.0, 45.8, 0.24, 8.8, 3.4, 3, 206),
        (26.5, -45.5, 0.24, 8.2, 3.1, 3, 207),
        (-12.0, -46.8, 0.24, 7.6, 2.9, 3, 208),
    ]:
        add_deciduous(*w)

    # 初秋微金银杏点缀（东路院落与西路深处，呼应北京初秋暖金光照！）
    for g in [
        (38.5, -2.0, 0.24, 9.4, 3.2, 4, 301),
        (-39.0, -19.5, 0.24, 9.0, 3.1, 4, 302),
        (26.5, -20.0, 0.24, 8.8, 3.0, 4, 303),
        (-11.5, 11.2, 0.285, 8.6, 2.7, 4, 304),
        (11.5, 11.2, 0.285, 8.6, 2.7, 4, 305),
    ]:
        add_deciduous(*g)

    bm.to_mesh(mesh)
    bm.free()
    return obj


# ---------------------------------------------------------------------------
# 灯光、远景衬板与相机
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
        sky.sun_elevation = math.radians(16.5)
        # 西南偏西暖金斜阳，照亮圆明园殿「園明圓」与中轴三殿及前湖如意桥！
        sky.sun_rotation = math.radians(52.0)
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
        so.rotation_euler = Euler((math.radians(56), math.radians(12), math.radians(38)), "XYZ")


def add_horizon_backdrop(col):
    obj, mesh = new_mesh_obj("Hero_Horizon_Backdrop", col)
    mat_land = make_mat("HorizonLand", (0.14, 0.195, 0.095), roughness=0.95)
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


def make_camera(name, loc, target, lens=35.0, ortho=False, ortho_scale=116.0):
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

    col = bpy.data.collections.new("JiuzhouQingyan")
    bpy.context.scene.collection.children.link(col)

    build_island_lakes_and_bridge(col)
    build_axial_three_halls(col)
    build_flanking_compounds_and_walls(col)
    build_landscape_and_trees(col)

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

    # 2. 渲染西南偏南三四分英雄视图（完整囊括前湖、如意桥、圆明园殿「園明圓」、奉三无私殿、九洲清晏殿、西路清晖阁与远景后湖！）
    horizon_obj = add_horizon_backdrop(col)
    setup_world("sky")
    cam_hero = make_camera("Cam_Hero", loc=(-46.0, -76.0, 34.0), target=(1.5, 2.0, 4.5), lens=34.0)
    bpy.context.scene.camera = cam_hero
    configure_render(samples=96, res_x=2940, res_y=1912, transparent=False)
    tmp_hero = RENDER_DIR / "_tmp_hero.png"
    bpy.context.scene.render.filepath = str(tmp_hero)
    bpy.ops.render.render(write_still=True)
    save_webp(tmp_hero, RENDER_DIR / "jiuzhou-hero.webp", quality=90)
    tmp_hero.unlink(missing_ok=True)

    bpy.data.objects.remove(horizon_obj, do_unlink=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))

    # 3. 渲染博物馆三视图（正立面、侧面、斜俯视，统一 #F2EFE9 背景）
    setup_world("studio")
    configure_render(samples=64, res_x=1920, res_y=1200, transparent=True)
    studio_bg = (242, 239, 233)

    views = [
        ("front", (0.0, -135.0, 11.0), (0.0, 0.0, 4.8), True, 112.0),
        ("side", (-135.0, 0.0, 11.0), (0.0, 0.0, 4.8), True, 118.0),
        ("oblique", (-74.0, -82.0, 58.0), (0.0, 0.0, 3.8), False, 38.0),
    ]
    for tag, loc, tgt, is_ortho, val in views:
        cam = make_camera(f"Cam_{tag}", loc=loc, target=tgt, lens=val if not is_ortho else 50.0, ortho=is_ortho, ortho_scale=val)
        bpy.context.scene.camera = cam
        tmp_png = RENDER_DIR / f"_tmp_{tag}.png"
        bpy.context.scene.render.filepath = str(tmp_png)
        bpy.ops.render.render(write_still=True)
        save_webp(tmp_png, RENDER_DIR / f"jiuzhou-{tag}.webp", quality=90, bg_hex=studio_bg)
        tmp_png.unlink(missing_ok=True)

    print("[DONE] Jiuzhou Qingyan 3D assets rendered successfully!")


if __name__ == "__main__":
    main()
