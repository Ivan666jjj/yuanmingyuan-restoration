#!/usr/bin/env python3
"""
圆明园数字复原计划 — 绮春园 · 展诗应律（zhanshiyinglv）全环境参数化三维建模脚本
Blender 5.3.1 · 零外部贴图依赖 · 零本机私有路径 · 输出无压缩 Y-up GLB + 四视图 WebP

历史依据与空间布局（嘉庆六年 1801 建成，样式雷《展诗应律地盘样/平面图》及圆明园遗址考据）：
- 选址：绮春园后湖南岸水岛，北、东、东北环抱后湖碧水，建有石砌水码头与白石拱桥通岸。
- 中轴序列（坐北朝南与坐南朝北相对合围观戏庭院）：
  1. 北侧主殿「展诗应律殿」（看戏殿）：面阔五间、周环以廊、单檐青灰筒瓦绿琉璃剪边歇山顶，
     坐于汉白玉须弥座高台之上，南明间悬右起御书「律應詩展」匾额，北出后湖石砌「水码头」。
  2. 南侧核心「庆乐升平」重檐戏台：坐南朝北正对主殿，高台石基，敞开式鎏金彩绘北台口悬右起
     御书「平升樂慶」匾额，东西侧设传统玻璃风窗，台内绘藻井天花与「出将/入相」守旧屏墙，
     上覆青灰筒瓦绿琉璃剪边重檐卷棚歇山顶。
  3. 戏台南接五间灰瓦「扮戏房」（穿堂相连），供戏班化妆候场。
  4. 西侧三间「西看戏配殿」与东西临水游廊合围青砖墁地观戏庭院，东侧设临水石栏露台与单孔
     白石拱桥跨湖通岸，配以盛春海棠、垂柳、古松、太湖叠石与院中牡丹花坛。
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

# ---------------------------------------------------------------------------
# 路径配置（纯相对路径，可跨机复现）
# ---------------------------------------------------------------------------
SCRIPT_DIR = Path(__file__).resolve().parent
RENDER_DIR = SCRIPT_DIR / "renders"
TEX_DIR = SCRIPT_DIR / "textures"
RENDER_DIR.mkdir(parents=True, exist_ok=True)
TEX_DIR.mkdir(parents=True, exist_ok=True)

GLB_PATH = SCRIPT_DIR / "zhanshiyinglv.glb"
BLEND_PATH = SCRIPT_DIR / "绮春园展诗应律_全环境_v01.blend"

random.seed(1801)


# ---------------------------------------------------------------------------
# 场景初始化
# ---------------------------------------------------------------------------
def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0


def configure_render(engine="CYCLES", samples=96, res_x=2940, res_y=1912):
    scene = bpy.context.scene
    scene.render.engine = engine
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.0

    if engine == "CYCLES":
        scene.cycles.samples = samples
        scene.cycles.use_adaptive_sampling = True
        scene.cycles.adaptive_threshold = 0.02
        scene.cycles.use_denoising = True
        scene.cycles.max_bounces = 8
        scene.cycles.diffuse_bounces = 4
        scene.cycles.glossy_bounces = 4
        scene.cycles.transmission_bounces = 4
        scene.cycles.transparent_max_bounces = 4
        try:
            prefs = bpy.context.preferences.addons["cycles"].preferences
            prefs.compute_device_type = "OPTIX"
            prefs.get_devices()
            gpu_found = False
            for d in prefs.devices:
                if d.type in ("OPTIX", "CUDA"):
                    d.use = True
                    gpu_found = True
            scene.cycles.device = "GPU" if gpu_found else "CPU"
        except Exception:
            scene.cycles.device = "CPU"


# ---------------------------------------------------------------------------
# 自绘御书匾额贴图（右起繁体金字 + 朱红御印）
# ---------------------------------------------------------------------------
def make_plaque_texture(filename, chars, bg=(18, 22, 36), border=(186, 152, 86)):
    out_path = TEX_DIR / filename
    code = r"""
import json, os, sys
from PIL import Image, ImageDraw, ImageFont

cfg = json.loads(sys.argv[1])
w, h = 1024, 340
img = Image.new("RGB", (w, h), tuple(cfg["bg"]))
draw = ImageDraw.Draw(img)
draw.rectangle([10, 10, w - 11, h - 11], outline=tuple(cfg["border"]), width=14)
draw.rectangle([30, 30, w - 31, h - 31], outline=(140, 112, 62), width=4)

font = None
for fp in [
    "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc",
    "/usr/share/fonts/noto-cjk/NotoSerifCJK-Bold.ttc",
    "/usr/share/fonts/truetype/noto/NotoSerifCJK-Bold.ttc",
]:
    if os.path.exists(fp):
        try:
            font = ImageFont.truetype(fp, 178, index=3)
            break
        except Exception:
            try:
                font = ImageFont.truetype(fp, 178)
                break
            except Exception:
                pass
if font is None:
    font = ImageFont.load_default()

xs = [165, 390, 634, 859]
cy = 175
gold = (232, 200, 122)
for ch, cx in zip(cfg["chars"], xs):
    bbox = draw.textbbox((0, 0), ch, font=font, stroke_width=2)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx = cx - tw / 2 - bbox[0]
    ty = cy - th / 2 - bbox[1]
    draw.text((tx + 3, ty + 4), ch, font=font, fill=(8, 10, 16), stroke_width=2, stroke_fill=(8, 10, 16))
    draw.text((tx, ty), ch, font=font, fill=gold, stroke_width=2, stroke_fill=gold)

draw.rectangle([490, 42, 534, 92], fill=(176, 36, 28), outline=(218, 78, 62), width=2)
img.save(cfg["out"], "PNG")
"""
    payload = json.dumps({"chars": chars, "bg": bg, "border": border, "out": str(out_path)})
    subprocess.run(["python3", "-c", code, payload], check=True)
    return out_path


# ---------------------------------------------------------------------------
# PBR 材质库
# ---------------------------------------------------------------------------
MATS = {}


def make_mat(name, color, roughness=0.65, metallic=0.0, coat=0.0, alpha=1.0, emission=None):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
    if alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
    if emission:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = 0.25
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
    bsdf.inputs["Roughness"].default_value = 0.35
    bsdf.inputs["Metallic"].default_value = 0.12
    MATS[name] = mat
    return mat


def init_materials():
    # 宫殿与戏台建筑材质（沉稳克制、符合北京暮春午后自然光色）
    make_mat("RoofGray", (0.145, 0.155, 0.172), roughness=0.62)           # 官式青灰筒瓦
    make_mat("RoofGreenGlaze", (0.048, 0.215, 0.125), roughness=0.26, coat=0.45)  # 绿琉璃剪边与正脊
    make_mat("RoofRidgeGold", (0.76, 0.56, 0.16), roughness=0.28, metallic=0.72)  # 鎏金宝顶/吻兽
    make_mat("WoodRed", (0.31, 0.072, 0.048), roughness=0.44, coat=0.18)  # 栗红/朱红宫殿檐柱
    make_mat("WoodDark", (0.16, 0.082, 0.048), roughness=0.58)            # 深栗木框/斗拱底木
    make_mat("GoldTrim", (0.78, 0.58, 0.18), roughness=0.28, metallic=0.78)  # 鎏金雀替/花罩/匾框
    make_mat("EaveTeal", (0.055, 0.185, 0.175), roughness=0.52)           # 苏式/旋子青绿彩画额枋
    make_mat("EaveBlue", (0.055, 0.095, 0.205), roughness=0.52)           # 石青彩画额枋
    make_mat("WallRed", (0.38, 0.105, 0.082), roughness=0.78)             # 皇家宫墙朱红粉墙
    make_mat("WallGray", (0.34, 0.335, 0.325), roughness=0.82)            # 青砖墙面（扮戏房/山墙）
    make_mat("WindowPaper", (0.82, 0.78, 0.69), roughness=0.68)           # 暖白隔扇窗纸
    make_mat("GlassWind", (0.28, 0.42, 0.48), roughness=0.12, metallic=0.05, coat=0.65)  # 戏台东西玻璃风窗
    make_mat("StageFloor", (0.28, 0.165, 0.095), roughness=0.48)          # 戏台楠木地板
    make_mat("StageCurtain", (0.48, 0.09, 0.07), roughness=0.76)          # 出将/入相绣帷
    make_mat("MarbleWhite", (0.76, 0.73, 0.67), roughness=0.55)           # 汉白玉栏板/拱桥/丹陛
    make_mat("StoneGray", (0.42, 0.405, 0.38), roughness=0.76)            # 青白石台基/驳岸
    make_mat("BrickCourt", (0.33, 0.325, 0.31), roughness=0.82)           # 庭院青砖墁地
    make_mat("PathStone", (0.58, 0.555, 0.50), roughness=0.72)            # 中轴御道方石
    make_mat("RockTaihu", (0.34, 0.33, 0.315), roughness=0.86)            # 太湖/房山叠石假山
    make_mat("LakeWater", (0.048, 0.175, 0.165), roughness=0.08, coat=0.6)  # 后湖翡翠碧水
    make_mat("LakeBed", (0.045, 0.095, 0.082), roughness=0.92)            # 湖底深影
    make_mat("GrassSpring", (0.145, 0.255, 0.085), roughness=0.88)        # 绮春园暮春翠草
    make_mat("SoilBase", (0.19, 0.165, 0.135), roughness=0.92)            # 基底土层
    make_mat("Bark", (0.18, 0.125, 0.085), roughness=0.86)                # 树干
    make_mat("PineFoliage", (0.055, 0.145, 0.052), roughness=0.78)        # 古松深绿
    make_mat("WillowFoliage", (0.145, 0.285, 0.085), roughness=0.76)      # 垂柳嫩绿
    make_mat("BlossomPink", (0.78, 0.46, 0.52), roughness=0.72)           # 西府海棠粉花
    make_mat("PeonyRed", (0.64, 0.16, 0.24), roughness=0.72)              # 庭院牡丹红花

    p_stage = make_plaque_texture("plaque_qingleshengping.png", ["平", "升", "樂", "慶"])
    p_hall = make_plaque_texture("plaque_zhanshiyinglv.png", ["律", "應", "詩", "展"])
    make_plaque_mat("PlaqueStage", p_stage)
    make_plaque_mat("PlaqueHall", p_hall)


# ---------------------------------------------------------------------------
# 高效几何构造工具（直接写入 BMesh，保持低面数与精准无缝）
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


def add_cyl(bm, p0, p1, r0, r1=None, segs=10, mat_idx=0):
    if r1 is None:
        r1 = r0
    v0 = Vector(p0)
    v1 = Vector(p1)
    dv = v1 - v0
    length = dv.length
    if length < 1e-5:
        return
    mid = (v0 + v1) * 0.5
    z_axis = Vector((0, 0, 1))
    q = z_axis.rotation_difference(dv.normalized())
    mat = Matrix.Translation(mid) @ q.to_matrix().to_4x4()
    ret = bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segs,
        radius1=r0,
        radius2=r1,
        depth=length,
        matrix=mat,
    )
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
    juanpeng=False,
    ribs_x=18,
    rot_z=0.0,
):
    """
    构建清代官式举折歇山顶 / 卷棚歇山顶（带绿琉璃剪边、正脊、垂脊、吻兽与起翘飞檐）。
    局部坐标系：X 为面阔方向，Y 为进深方向。
    """
    hx = span_x * 0.5
    hy = span_y * 0.5
    rl = ridge_len_x * 0.5
    rot_m = Matrix.Rotation(rot_z, 4, "Z")
    trans_m = Matrix.Translation((cx, cy, 0.0)) @ rot_m

    def to_world(lx, ly, lz):
        return trans_m @ Vector((lx, ly, lz))

    def roof_z(lx, ly):
        # 计算到正脊线段的归一化水平距离 u ∈ [0, 1]
        ax = max(0.0, abs(lx) - rl)
        dx_norm = ax / max(0.001, (hx - rl))
        dy_norm = abs(ly) / max(0.001, hy)
        u = min(1.0, max(dx_norm, dy_norm))
        # 清式举折曲面（凹曲下垂）+ 檐角微翘
        if juanpeng:
            # 卷棚顶顶部柔和圆弧过渡
            curve = math.cos(u * math.pi * 0.5) ** 1.15
        else:
            curve = (1.0 - u) ** 1.48
        corner = (abs(lx) / hx) ** 2.6 * (abs(ly) / hy) ** 2.6
        return eave_z + ridge_h * curve + 0.34 * corner

    # 网格顶点（平滑举折坡面）
    nx = 14
    ny = 10
    grid = []
    for iy in range(ny + 1):
        row = []
        ly = -hy + (2.0 * hy) * (iy / ny)
        for ix in range(nx + 1):
            lx = -hx + (2.0 * hx) * (ix / nx)
            v = bm.verts.new(to_world(lx, ly, roof_z(lx, ly)))
            row.append((v, lx, ly))
        grid.append(row)

    # 檐口下缘厚边（防止薄纸片感）
    bot_grid = []
    for iy in range(ny + 1):
        row = []
        ly = -hy + (2.0 * hy) * (iy / ny)
        for ix in range(nx + 1):
            lx = -hx + (2.0 * hx) * (ix / nx)
            v = bm.verts.new(to_world(lx, ly, roof_z(lx, ly) - 0.16))
            row.append(v)
        bot_grid.append(row)

    for iy in range(ny):
        for ix in range(nx):
            v00, lx00, ly00 = grid[iy][ix]
            v10, lx10, ly10 = grid[iy][ix + 1]
            v11, lx11, ly11 = grid[iy + 1][ix + 1]
            v01, lx01, ly01 = grid[iy + 1][ix]
            # 绿琉璃剪边：四周最外圈与顶部正脊带
            is_border = (iy == 0 or iy == ny - 1 or ix == 0 or ix == nx - 1)
            f = bm.faces.new((v00, v10, v11, v01))
            f.material_index = mat_trim if is_border else mat_tile
            f.smooth = True

            # 屋檐底面
            b00 = bot_grid[iy][ix]
            b10 = bot_grid[iy][ix + 1]
            b11 = bot_grid[iy + 1][ix + 1]
            b01 = bot_grid[iy + 1][ix]
            fb = bm.faces.new((b00, b01, b11, b10))
            fb.material_index = mat_tile

    # 四周檐口封边
    for ix in range(nx):
        for iy_edge, flip in ((0, False), (ny, True)):
            t0 = grid[iy_edge][ix][0]
            t1 = grid[iy_edge][ix + 1][0]
            b0 = bot_grid[iy_edge][ix]
            b1 = bot_grid[iy_edge][ix + 1]
            f = bm.faces.new((t0, b0, b1, t1) if not flip else (t1, b1, b0, t0))
            f.material_index = mat_trim
    for iy in range(ny):
        for ix_edge, flip in ((0, True), (nx, False)):
            t0 = grid[iy][ix_edge][0]
            t1 = grid[iy + 1][ix_edge][0]
            b0 = bot_grid[iy][ix_edge]
            b1 = bot_grid[iy + 1][ix_edge]
            f = bm.faces.new((t0, b0, b1, t1) if not flip else (t1, b1, b0, t0))
            f.material_index = mat_trim

    # 筒瓦瓦垄（南北两坡立体棱条，增强高光节奏）
    for i in range(1, ribs_x):
        lx = -hx * 0.92 + (1.84 * hx) * (i / ribs_x)
        if abs(lx) > rl + (hx - rl) * 0.55:
            continue
        for sign_y in (-1.0, 1.0):
            p_top = to_world(lx, sign_y * 0.25, roof_z(lx, sign_y * 0.25) + 0.03)
            p_mid = to_world(lx, sign_y * hy * 0.52, roof_z(lx, sign_y * hy * 0.52) + 0.03)
            p_bot = to_world(lx, sign_y * hy * 0.98, roof_z(lx, sign_y * hy * 0.98) + 0.03)
            add_cyl(bm, p_top, p_mid, 0.045, 0.045, segs=5, mat_idx=mat_tile)
            add_cyl(bm, p_mid, p_bot, 0.045, 0.045, segs=5, mat_idx=mat_tile)

    # 正脊与垂脊（卷棚顶作柔和双脊，普通歇山顶作单正脊 + 鎏金吻兽）
    if not juanpeng:
        rz = eave_z + ridge_h + 0.14
        add_box(bm, to_world(0, 0, rz), (ridge_len_x + 0.35, 0.32, 0.34), mat_idx=mat_trim, rot_z=rot_z)
        # 两端鎏金吻兽
        for sx in (-1.0, 1.0):
            add_box(bm, to_world(sx * (rl + 0.05), 0, rz + 0.24), (0.34, 0.26, 0.42), mat_idx=mat_gold, rot_z=rot_z)
    else:
        # 卷棚顶柔和双圆脊（绿琉璃圆筒脊）
        for sy in (-0.36, 0.36):
            p0 = to_world(-rl, sy, roof_z(-rl, sy) + 0.06)
            p1 = to_world(rl, sy, roof_z(rl, sy) + 0.06)
            add_cyl(bm, p0, p1, 0.09, 0.09, segs=6, mat_idx=mat_trim)

    # 四条戗脊（从正脊端点直达四角飞檐 + 檐角仙人走兽点缀）
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            p_start = to_world(sx * rl, sy * (0.35 if juanpeng else 0.0), roof_z(sx * rl, sy * 0.35) + 0.12)
            p_mid = to_world(sx * (rl + (hx - rl) * 0.55), sy * hy * 0.55, roof_z(sx * (rl + (hx - rl) * 0.55), sy * hy * 0.55) + 0.10)
            p_end = to_world(sx * hx * 0.99, sy * hy * 0.99, roof_z(sx * hx * 0.99, sy * hy * 0.99) + 0.12)
            add_cyl(bm, p_start, p_mid, 0.11, 0.10, segs=6, mat_idx=mat_trim)
            add_cyl(bm, p_mid, p_end, 0.10, 0.09, segs=6, mat_idx=mat_trim)
            # 檐角鎏金走兽小饰
            add_box(bm, p_end + Vector((0, 0, 0.12)), (0.14, 0.14, 0.24), mat_idx=mat_gold, rot_z=rot_z)

    # 歇山山花板（严格内嵌于两坡之间的三角形山花，绝不穿出屋面！）
    if not juanpeng:
        for sx in (-1.0, 1.0):
            gx = sx * (rl + 0.04)
            z_peak = roof_z(gx, 0.0) - 0.04
            y_half = hy * 0.48
            z_base = roof_z(gx, y_half) - 0.06
            # 薄三角形棱柱（沿 X 厚度 0.14 m，内缩于屋脊端面之内）
            dx_in = -sx * 0.14
            v0 = bm.verts.new(to_world(gx, -y_half, z_base))
            v1 = bm.verts.new(to_world(gx, y_half, z_base))
            v2 = bm.verts.new(to_world(gx, 0.0, z_peak))
            v3 = bm.verts.new(to_world(gx + dx_in, -y_half, z_base))
            v4 = bm.verts.new(to_world(gx + dx_in, y_half, z_base))
            v5 = bm.verts.new(to_world(gx + dx_in, 0.0, z_peak))
            f_out = bm.faces.new((v0, v1, v2) if sx > 0 else (v1, v0, v2))
            f_in = bm.faces.new((v4, v3, v5) if sx > 0 else (v3, v4, v5))
            f_out.material_index = mat_trim
            f_in.material_index = mat_trim


def add_plaque_mesh(name, col, center, width, height, facing_y, mat_plaque, mat_frame):
    """创建独立带正确 UV 映射的匾额（facing_y = +1 面朝北，-1 面朝南）。"""
    obj, mesh = new_mesh_obj(name, col)
    mesh.materials.append(mat_plaque)
    mesh.materials.append(mat_frame)
    bm = bmesh.new()

    cx, cy, cz = center
    hw, hh = width * 0.5, height * 0.5
    thick = 0.09

    # 背框与外框
    add_box(bm, (cx, cy - facing_y * thick * 0.5, cz), (width + 0.16, thick, height + 0.14), mat_idx=1)

    # 正面带 UV 的显示面（轻微仰挂倾角，与清代宫殿匾额一致）
    fy = cy + facing_y * 0.02
    tilt = 0.08 * facing_y
    if facing_y > 0:
        # 面朝北 (+Y)：从北往南看，左端为 +X，右端为 -X（确保贴图左右不镜像）
        v_bl = bm.verts.new((cx + hw, fy, cz - hh))
        v_br = bm.verts.new((cx - hw, fy, cz - hh))
        v_tr = bm.verts.new((cx - hw, fy + tilt, cz + hh))
        v_tl = bm.verts.new((cx + hw, fy + tilt, cz + hh))
    else:
        # 面朝南 (-Y)：从南往北看，左端为 -X，右端为 +X
        v_bl = bm.verts.new((cx - hw, fy, cz - hh))
        v_br = bm.verts.new((cx + hw, fy, cz - hh))
        v_tr = bm.verts.new((cx + hw, fy + tilt, cz + hh))
        v_tl = bm.verts.new((cx - hw, fy + tilt, cz + hh))

    face = bm.faces.new((v_bl, v_br, v_tr, v_tl))
    face.material_index = 0
    uv_layer = bm.loops.layers.uv.new("UVMap")
    uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for loop, uv in zip(face.loops, uvs):
        loop[uv_layer].uv = uv

    bm.to_mesh(mesh)
    bm.free()
    return obj


def add_balustrade_line(bm, p0, p1, z_base, h=0.92, mat_idx=0, post_step=1.8):
    v0 = Vector((p0[0], p0[1], z_base))
    v1 = Vector((p1[0], p1[1], z_base))
    dv = v1 - v0
    length = dv.length
    if length < 0.2:
        return
    ang = math.atan2(dv.y, dv.x)
    mid = (v0 + v1) * 0.5
    # 栏板与寻杖
    add_box(bm, (mid.x, mid.y, z_base + h * 0.42), (length, 0.14, h * 0.62), mat_idx=mat_idx, rot_z=ang)
    add_box(bm, (mid.x, mid.y, z_base + h * 0.85), (length, 0.18, 0.11), mat_idx=mat_idx, rot_z=ang)
    n_posts = max(2, int(round(length / post_step)) + 1)
    for i in range(n_posts):
        p = v0.lerp(v1, i / (n_posts - 1))
        add_box(bm, (p.x, p.y, z_base + h * 0.52), (0.20, 0.20, h + 0.16), mat_idx=mat_idx, rot_z=ang)
        add_cyl(bm, (p.x, p.y, z_base + h + 0.08), (p.x, p.y, z_base + h + 0.22), 0.10, 0.05, segs=6, mat_idx=mat_idx)


def add_stairs(bm, cx, cy, z0, z1, width, depth, steps=6, dir_y=-1.0, mat_step=0, mat_rail=1, danbi=False):
    dz = (z1 - z0) / steps
    dy = depth / steps
    for i in range(steps):
        sy = cy + dir_y * (i + 0.5) * dy
        sh = z0 + (i + 1) * dz - z0
        add_box(bm, (cx, sy, z0 + sh * 0.5), (width, dy + 0.02, sh), mat_idx=mat_step)
    # 两侧垂带石
    for sx in (-1.0, 1.0):
        rx = cx + sx * (width * 0.5 + 0.18)
        ry = cy + dir_y * depth * 0.5
        add_box(bm, (rx, ry, (z0 + z1) * 0.5), (0.34, depth + 0.2, (z1 - z0) + 0.35), mat_idx=mat_rail)
    if danbi:
        # 御路丹陛斜石（正中浮雕坡面）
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
# 1. 有界岛屿地形、后湖碧水、青石驳岸与观戏庭院
# ---------------------------------------------------------------------------
def build_island_and_lake(col):
    obj, mesh = new_mesh_obj("Island_And_Lake", col)
    mat_list = [
        MATS["SoilBase"],     # 0
        MATS["GrassSpring"],  # 1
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

    # 统一厚实有界底座（底面平齐 z = -1.60，绝无底面穿模）
    W, D = 76.0, 68.0
    add_box(bm, (0.0, 0.0, -1.25), (W, D, 0.70), mat_idx=0)  # z: -1.60 .. -0.90
    # 湖底与水体（覆盖整个有界范围，高出陆地部分被岛屿地台自然覆盖）
    add_box(bm, (0.0, 0.0, -0.78), (W - 0.1, D - 0.1, 0.24), mat_idx=2)  # z: -0.90 .. -0.66
    add_box(bm, (0.0, 0.0, -0.45), (W - 0.1, D - 0.1, 0.20), mat_idx=3)  # 水面 z = -0.35

    # 主岛陆地台地（展诗应律主岛：X ∈ [-35, +19.5], Y ∈ [-31.5, +21.5]，北、东面环后湖碧水）
    add_box(bm, (-7.8, -5.0, -0.35), (54.4, 53.0, 1.10), mat_idx=1)  # 顶面 z = +0.20
    # 青石驳岸（北岸沿后湖 + 东岸沿湖道）
    add_box(bm, (-7.8, 21.55, -0.25), (55.0, 0.75, 1.12), mat_idx=4)  # 北驳岸 z_top = +0.31
    add_box(bm, (19.55, -5.0, -0.25), (0.75, 53.8, 1.12), mat_idx=4)  # 东驳岸
    add_box(bm, (-35.0, -5.0, -0.25), (0.65, 53.6, 1.12), mat_idx=4)  # 西缘护岸
    add_box(bm, (-7.8, -31.5, -0.25), (55.0, 0.65, 1.12), mat_idx=4)  # 南缘护岸

    # 东岸对岸小半岛（与白石拱桥相连，X ∈ [+28.5, +37.5], Y ∈ [-22, +14]）
    add_box(bm, (33.0, -4.0, -0.35), (9.2, 36.0, 1.10), mat_idx=1)
    add_box(bm, (28.35, -4.0, -0.25), (0.65, 36.4, 1.12), mat_idx=4)
    # 东岸园路
    add_box(bm, (32.5, 1.5, 0.22), (8.2, 3.6, 0.08), mat_idx=6)

    # 核心观戏庭院青砖墁地（X ∈ [-16.8, +18.2], Y ∈ [-21.0, +20.2]）
    add_box(bm, (0.7, -0.4, 0.21), (35.0, 41.2, 0.10), mat_idx=5)  # 院面 z = +0.26

    # 中轴汉白玉/青石御道（连接展诗应律正殿与庆乐升平戏台）
    add_box(bm, (0.0, 1.8, 0.265), (4.2, 16.5, 0.06), mat_idx=6)
    # 东西向过道（通向东临水观景台与白石拱桥、西看戏配殿）
    add_box(bm, (1.5, 1.8, 0.262), (34.0, 3.4, 0.05), mat_idx=6)

    # 东侧临水汉白玉石栏观景平台（不遮挡视线！低栏杆让主殿与戏台一览无遗）
    add_balustrade_line(bm, (18.8, -5.8), (18.8, -0.2), 0.26, h=0.88, mat_idx=7, post_step=1.85)
    add_balustrade_line(bm, (18.8, 3.8), (18.8, 9.6), 0.26, h=0.88, mat_idx=7, post_step=1.85)

    # 北岸后湖「石砌水码头」（正对展诗应律殿后月台，Y = +21.5 .. +27.2）
    add_box(bm, (0.0, 23.6, -0.02), (7.6, 4.4, 0.68), mat_idx=4)      # 码头主平台 z_top = +0.32
    add_box(bm, (0.0, 26.3, -0.22), (6.4, 1.6, 0.42), mat_idx=4)      # 临水一级踏步
    add_box(bm, (0.0, 27.3, -0.34), (5.8, 1.0, 0.28), mat_idx=4)      # 贴水登船石阶
    add_balustrade_line(bm, (-3.6, 21.8), (-3.6, 25.5), 0.32, h=0.86, mat_idx=7, post_step=1.8)
    add_balustrade_line(bm, (3.6, 21.8), (3.6, 25.5), 0.32, h=0.86, mat_idx=7, post_step=1.8)
    # 码头系缆汉白玉望柱
    for sx in (-2.7, 2.7):
        add_cyl(bm, (sx, 26.7, -0.2), (sx, 26.7, 0.85), 0.16, 0.14, segs=8, mat_idx=7)

    # 东湖道单孔汉白玉拱桥（X = +19.2 .. +28.6, Y = +1.8）
    bx0, bx1, by = 19.2, 28.6, 1.8
    bw = 3.4
    b_segs = 14
    arch_h = 1.45
    for i in range(b_segs):
        t0 = i / b_segs
        t1 = (i + 1) / b_segs
        tm = (t0 + t1) * 0.5
        xm = bx0 + (bx1 - bx0) * tm
        dx = (bx1 - bx0) / b_segs + 0.06
        z_top = 0.28 + arch_h * math.sin(tm * math.pi)
        ang_y = -math.atan2(arch_h * math.pi * math.cos(tm * math.pi), bx1 - bx0)
        # 桥面石板（带拱券厚度）
        m = (
            Matrix.Translation((xm, by, z_top - 0.18))
            @ Matrix.Rotation(ang_y, 4, "Y")
            @ Matrix.Diagonal((dx, bw, 0.36, 1.0))
        )
        ret = bmesh.ops.create_cube(bm, size=1.0, matrix=m)
        verts = set(ret["verts"])
        for f in bm.faces:
            if all(v in verts for v in f.verts):
                f.material_index = 7
        # 两侧汉白玉栏板与望柱
        for sy in (-1.0, 1.0):
            ry = by + sy * (bw * 0.5 - 0.12)
            mr = (
                Matrix.Translation((xm, ry, z_top + 0.38))
                @ Matrix.Rotation(ang_y, 4, "Y")
                @ Matrix.Diagonal((dx, 0.14, 0.72, 1.0))
            )
            ret2 = bmesh.ops.create_cube(bm, size=1.0, matrix=mr)
            verts2 = set(ret2["verts"])
            for f in bm.faces:
                if all(v in verts2 for v in f.verts):
                    f.material_index = 7
            if i % 2 == 0 or i == b_segs - 1:
                add_box(bm, (xm, ry, z_top + 0.48), (0.20, 0.20, 0.96), mat_idx=7)
    # 拱桥两端桥台石墩（沉入湖底确保零悬空）
    for bx_end in (bx0 + 0.45, bx1 - 0.45):
        add_box(bm, (bx_end, by, -0.25), (1.1, bw + 0.25, 1.15), mat_idx=4)

    bm.to_mesh(mesh)
    bm.free()
    return obj


# ---------------------------------------------------------------------------
# 2. 北侧主殿：展诗应律殿（五间周环以廊、灰瓦绿剪边歇山顶、须弥座台基）
# ---------------------------------------------------------------------------
def build_main_viewing_hall(col):
    obj, mesh = new_mesh_obj("Zhanshi_Yinglv_MainHall", col)
    mat_list = [
        MATS["StoneGray"],       # 0
        MATS["MarbleWhite"],     # 1
        MATS["WoodRed"],         # 2
        MATS["WoodDark"],        # 3
        MATS["EaveTeal"],        # 4
        MATS["EaveBlue"],        # 5
        MATS["GoldTrim"],        # 6
        MATS["WindowPaper"],     # 7
        MATS["WallRed"],         # 8
        MATS["RoofGray"],        # 9
        MATS["RoofGreenGlaze"],  # 10
        MATS["RoofRidgeGold"],   # 11
    ]
    for m in mat_list:
        mesh.materials.append(m)
    bm = bmesh.new()

    cy = 14.8
    plat_w, plat_d = 23.6, 12.2
    z_court = 0.26
    z_plat = 1.38

    # 须弥座台基（三层收分：下枋 + 束腰 + 汉白玉上枋）
    add_box(bm, (0.0, cy, (z_court + z_plat) * 0.5), (plat_w, plat_d, z_plat - z_court), mat_idx=0)
    add_box(bm, (0.0, cy, z_plat - 0.08), (plat_w + 0.26, plat_d + 0.26, 0.16), mat_idx=1)

    # 汉白玉栏杆（南北前后台明，中留踏跺出口）
    y_south = cy - plat_d * 0.5 + 0.18
    y_north = cy + plat_d * 0.5 - 0.18
    add_balustrade_line(bm, (-plat_w * 0.5 + 0.2, y_south), (-2.6, y_south), z_plat, h=0.92, mat_idx=1)
    add_balustrade_line(bm, (2.6, y_south), (plat_w * 0.5 - 0.2, y_south), z_plat, h=0.92, mat_idx=1)
    add_balustrade_line(bm, (-plat_w * 0.5 + 0.2, y_north), (-2.2, y_north), z_plat, h=0.92, mat_idx=1)
    add_balustrade_line(bm, (2.2, y_north), (plat_w * 0.5 - 0.2, y_north), z_plat, h=0.92, mat_idx=1)
    add_balustrade_line(bm, (-plat_w * 0.5 + 0.18, y_south), (-plat_w * 0.5 + 0.18, y_north), z_plat, h=0.92, mat_idx=1)
    add_balustrade_line(bm, (plat_w * 0.5 - 0.18, y_south), (plat_w * 0.5 - 0.18, y_north), z_plat, h=0.92, mat_idx=1)

    # 南面中央御路踏跺（带丹陛石，面向戏台）+ 北面通往后湖水码头踏跺
    add_stairs(bm, 0.0, y_south - 0.18, z_court, z_plat, 4.8, 1.95, steps=6, dir_y=-1.0, mat_step=0, mat_rail=1, danbi=True)
    add_stairs(bm, 0.0, y_north + 0.18, z_court, z_plat, 4.0, 1.65, steps=6, dir_y=1.0, mat_step=0, mat_rail=1, danbi=False)

    # 五间周环以廊主体柱网（X 轴 6 柱 5 开间，通面阔 19.6 m，进深 9.0 m）
    xs_col = [-9.8, -6.2, -2.4, 2.4, 6.2, 9.8]
    ys_col = [cy - 4.5, cy - 2.6, cy + 2.6, cy + 4.5]
    col_h = 4.45
    z_eave = z_plat + col_h

    # 外圈檐柱（周环以廊）
    for ix, x in enumerate(xs_col):
        for iy, y in enumerate(ys_col):
            if ix in (0, 5) or iy in (0, 3):
                # 石柱础 + 朱红圆柱
                add_cyl(bm, (x, y, z_plat), (x, y, z_plat + 0.16), 0.28, 0.24, segs=8, mat_idx=1)
                add_cyl(bm, (x, y, z_plat + 0.14), (x, y, z_eave), 0.20, 0.19, segs=10, mat_idx=2)

    # 内室殿身（五间隔扇窗墙，南北两面均开亮窗便于观戏与赏后湖水景）
    core_w, core_d = 16.4, 5.4
    add_box(bm, (0.0, cy, z_plat + col_h * 0.5), (core_w, core_d, col_h - 0.12), mat_idx=8)
    # 南北隔扇门窗带（暖白窗纸 + 朱红槛框 + 鎏金棂格横条）
    for sy in (-1.0, 1.0):
        wy = cy + sy * (core_d * 0.5 + 0.03)
        for bx0, bx1 in [(-8.0, -5.2), (-5.0, -2.4), (-2.2, 2.2), (2.4, 5.0), (5.2, 8.0)]:
            bcx = (bx0 + bx1) * 0.5
            bw = bx1 - bx0 - 0.25
            # 下槛裙板（朱红）
            add_box(bm, (bcx, wy, z_plat + 0.65), (bw, 0.12, 1.25), mat_idx=2)
            # 上格心（暖白窗纸 + 木棂）
            add_box(bm, (bcx, wy, z_plat + 2.35), (bw, 0.10, 2.10), mat_idx=7)
            for k in range(3):
                lx = bx0 + 0.25 + (k + 0.5) * (bw / 3.0)
                add_box(bm, (lx, wy + sy * 0.04, z_plat + 2.35), (0.07, 0.06, 2.15), mat_idx=2)
            # 鎏金横披花格
            add_box(bm, (bcx, wy + sy * 0.03, z_plat + 3.65), (bw, 0.08, 0.36), mat_idx=6)

    # 彩画额枋与斗拱挑檐层（周环四面）
    add_box(bm, (0.0, cy - 4.5, z_eave - 0.28), (19.9, 0.34, 0.52), mat_idx=4)
    add_box(bm, (0.0, cy + 4.5, z_eave - 0.28), (19.9, 0.34, 0.52), mat_idx=4)
    add_box(bm, (-9.8, cy, z_eave - 0.28), (0.34, 9.2, 0.52), mat_idx=4)
    add_box(bm, (9.8, cy, z_eave - 0.28), (0.34, 9.2, 0.52), mat_idx=4)
    # 上层石青平板枋与檐椽托梁
    add_box(bm, (0.0, cy, z_eave + 0.16), (20.4, 9.6, 0.34), mat_idx=5)
    # 鎏金斗拱攒当点缀（南北檐下）
    for sy in (-1.0, 1.0):
        for i in range(15):
            dx = -9.1 + i * (18.2 / 14.0)
            add_box(bm, (dx, cy + sy * 4.78, z_eave + 0.12), (0.28, 0.42, 0.28), mat_idx=6)

    # 单檐青灰筒瓦绿琉璃剪边歇山大屋顶
    add_curved_xieshan_roof(
        bm,
        cx=0.0,
        cy=cy,
        eave_z=z_eave + 0.26,
        span_x=23.2,
        span_y=12.4,
        ridge_h=4.35,
        ridge_len_x=13.2,
        mat_tile=9,
        mat_trim=10,
        mat_gold=11,
        juanpeng=False,
        ribs_x=24,
    )

    bm.to_mesh(mesh)
    bm.free()

    # 南明间檐下「律應詩展」匾额（面朝南 -Y）
    add_plaque_mesh(
        "Plaque_ZhanshiYinglv",
        col,
        center=(0.0, cy - 4.62, z_eave - 0.42),
        width=2.65,
        height=0.88,
        facing_y=-1.0,
        mat_plaque=MATS["PlaqueHall"],
        mat_frame=MATS["GoldTrim"],
    )
    return obj


# ---------------------------------------------------------------------------
# 3. 南侧核心：庆乐升平 · 清代皇家重檐卷棚歇山戏台 + 东西玻璃风窗 + 五间扮戏房
# ---------------------------------------------------------------------------
def build_opera_stage_and_backstage(col):
    obj, mesh = new_mesh_obj("Qingle_Shengping_OperaStage", col)
    mat_list = [
        MATS["StoneGray"],       # 0
        MATS["MarbleWhite"],     # 1
        MATS["WoodRed"],         # 2
        MATS["WoodDark"],        # 3
        MATS["EaveTeal"],        # 4
        MATS["EaveBlue"],        # 5
        MATS["GoldTrim"],        # 6
        MATS["StageFloor"],      # 7
        MATS["GlassWind"],       # 8
        MATS["StageCurtain"],    # 9
        MATS["WallGray"],        # 10
        MATS["WindowPaper"],     # 11
        MATS["RoofGray"],        # 12
        MATS["RoofGreenGlaze"],  # 13
        MATS["RoofRidgeGold"],   # 14
        MATS["WallRed"],         # 15
    ]
    for m in mat_list:
        mesh.materials.append(m)
    bm = bmesh.new()

    sy_stage = -8.6
    z_court = 0.26
    z_stage = 1.88  # 高台戏台（高出庭院 1.62 m，庄重醒目）
    sw, sd = 10.6, 9.6

    # 戏台青白石须弥座高台
    add_box(bm, (0.0, sy_stage, (z_court + z_stage) * 0.5), (sw, sd, z_stage - z_court), mat_idx=0)
    add_box(bm, (0.0, sy_stage, z_stage - 0.10), (sw + 0.28, sd + 0.28, 0.20), mat_idx=1)
    # 戏台楠木台面
    add_box(bm, (0.0, sy_stage, z_stage + 0.03), (sw - 0.35, sd - 0.35, 0.08), mat_idx=7)

    # 下层戏台演出区（高 4.45 m，面朝北 +Y 宽阔敞开台口！）
    h1 = 4.45
    z_e1 = z_stage + h1
    col_xs = [-4.6, -1.9, 1.9, 4.6]
    col_ys = [sy_stage - 4.1, sy_stage + 0.2, sy_stage + 4.1]

    # 北侧台口四根大朱红鎏金柱（前排外露，气势恢宏）
    for x in col_xs:
        add_cyl(bm, (x, col_ys[2], z_stage), (x, col_ys[2], z_stage + 0.20), 0.29, 0.25, segs=8, mat_idx=1)
        add_cyl(bm, (x, col_ys[2], z_stage + 0.18), (x, col_ys[2], z_e1), 0.22, 0.21, segs=10, mat_idx=2)
    # 东西侧中柱与南侧后柱
    for x in (-4.6, 4.6):
        for y in (col_ys[0], col_ys[1]):
            add_cyl(bm, (x, y, z_stage), (x, y, z_stage + 0.18), 0.27, 0.23, segs=8, mat_idx=1)
            add_cyl(bm, (x, y, z_stage + 0.16), (x, y, z_e1), 0.21, 0.20, segs=10, mat_idx=2)
    for x in (-1.9, 1.9):
        add_cyl(bm, (x, col_ys[0], z_stage), (x, col_ys[0], z_e1), 0.20, 0.19, segs=8, mat_idx=2)

    # 北台口两侧低矮朱红鎏金护栏（明间完全敞开，左右次间设精致雕花矮栏）
    for x0, x1 in [(-4.5, -2.0), (2.0, 4.5)]:
        mx = (x0 + x1) * 0.5
        add_box(bm, (mx, col_ys[2], z_stage + 0.42), (2.3, 0.12, 0.72), mat_idx=2)
        add_box(bm, (mx, col_ys[2], z_stage + 0.80), (2.35, 0.16, 0.08), mat_idx=6)

    # 台口鎏金透雕花罩与雀替（清代皇家戏台标志性雕梁画栋！）
    add_box(bm, (0.0, col_ys[2], z_e1 - 0.32), (9.4, 0.30, 0.54), mat_idx=4)   # 青绿彩画额枋
    add_box(bm, (0.0, col_ys[2], z_e1 - 0.72), (9.0, 0.16, 0.24), mat_idx=6)   # 鎏金透雕倒挂楣子
    for x in (-3.25, -1.65, 1.65, 3.25):
        add_box(bm, (x, col_ys[2], z_e1 - 0.96), (0.48, 0.14, 0.36), mat_idx=6)  # 垂花柱头/雀替

    # 东西两侧传统「玻璃风窗」（史料确载：戏台东西两侧安有玻璃窗）
    for sx in (-1.0, 1.0):
        wx = sx * 4.55
        for wy0, wy1 in [(col_ys[0] + 0.25, col_ys[1] - 0.22), (col_ys[1] + 0.22, col_ys[2] - 0.25)]:
            wcy = (wy0 + wy1) * 0.5
            wlen = wy1 - wy0
            # 下墙槛板（朱红木饰）
            add_box(bm, (wx, wcy, z_stage + 0.62), (0.16, wlen, 1.18), mat_idx=2)
            # 玻璃风窗窗扇（青蓝反光玻璃 + 朱红细窗格）
            add_box(bm, (wx, wcy, z_stage + 2.38), (0.08, wlen - 0.16, 2.25), mat_idx=8)
            for k in range(3):
                gy = wy0 + 0.15 + (k + 0.5) * ((wlen - 0.3) / 3.0)
                add_box(bm, (wx + sx * 0.05, gy, z_stage + 2.38), (0.06, 0.07, 2.28), mat_idx=2)
            add_box(bm, (wx + sx * 0.05, wcy, z_stage + 2.38), (0.06, wlen - 0.12, 0.07), mat_idx=2)
            # 上方鎏金格心横窗
            add_box(bm, (wx, wcy, z_stage + 3.72), (0.12, wlen, 0.34), mat_idx=6)

    # 戏台内部「守旧」彩绘木屏墙（位于台后部，设左右「出将」「入相」绣帷门洞）
    y_back = sy_stage - 2.6
    # 中央主屏壁（深红漆 + 鎏金雕框，画堂戏台背景）
    add_box(bm, (0.0, y_back, z_stage + 2.15), (4.4, 0.22, 4.2), mat_idx=15)
    add_box(bm, (0.0, y_back + 0.12, z_stage + 2.20), (3.8, 0.06, 3.3), mat_idx=6)
    add_box(bm, (0.0, y_back + 0.15, z_stage + 2.20), (3.4, 0.06, 2.9), mat_idx=5)
    # 左右「出将」「入相」上下场门及朱红绣帷
    for sx in (-1.0, 1.0):
        px = sx * 3.35
        add_box(bm, (px, y_back, z_stage + 3.55), (2.2, 0.22, 1.45), mat_idx=15)  # 门楣上墙
        add_box(bm, (px, y_back + 0.08, z_stage + 1.50), (1.35, 0.08, 2.75), mat_idx=9)  # 绣帷帘幕
        add_box(bm, (px, y_back + 0.13, z_stage + 2.92), (1.55, 0.10, 0.24), mat_idx=6)  # 门额金框

    # 台内彩画平棊天花（便于斜俯视可见内檐质感）
    add_box(bm, (0.0, sy_stage, z_e1 - 0.05), (9.4, 8.4, 0.18), mat_idx=5)

    # 下层四面平座彩画檐枋与斗拱
    add_box(bm, (0.0, sy_stage, z_e1 + 0.16), (10.2, 9.2, 0.34), mat_idx=5)
    for i in range(9):
        dx = -4.2 + i * (8.4 / 8.0)
        add_box(bm, (dx, sy_stage + 4.55, z_e1 + 0.12), (0.26, 0.42, 0.28), mat_idx=6)
        add_box(bm, (dx, sy_stage - 4.55, z_e1 + 0.12), (0.26, 0.42, 0.28), mat_idx=6)

    # 下层四周挑出副阶腰檐（青灰筒瓦绿琉璃剪边）
    add_curved_xieshan_roof(
        bm,
        cx=0.0,
        cy=sy_stage,
        eave_z=z_e1 + 0.26,
        span_x=12.8,
        span_y=11.6,
        ridge_h=1.65,
        ridge_len_x=7.2,
        mat_tile=12,
        mat_trim=13,
        mat_gold=14,
        juanpeng=False,
        ribs_x=16,
    )

    # 上层重檐轩敞阁楼（清代皇家重檐戏台二层采光与音响共鸣楼，z = z_e1 + 1.45 .. + 3.55）
    z_u0 = z_e1 + 1.38
    uh = 2.15
    z_u1 = z_u0 + uh
    uw, ud = 7.4, 6.4
    # 上层朱红檐柱与花格亮窗
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            add_cyl(bm, (sx * uw * 0.5, sy_stage + sy * ud * 0.5, z_u0), (sx * uw * 0.5, sy_stage + sy * ud * 0.5, z_u1), 0.16, 0.15, segs=8, mat_idx=2)
    for x in (-1.5, 1.5):
        for sy in (-1.0, 1.0):
            add_cyl(bm, (x, sy_stage + sy * ud * 0.5, z_u0), (x, sy_stage + sy * ud * 0.5, z_u1), 0.15, 0.14, segs=8, mat_idx=2)
    add_box(bm, (0.0, sy_stage, z_u0 + uh * 0.5), (uw - 0.18, ud - 0.18, uh - 0.12), mat_idx=15)
    # 上层四面暖白花格窗与鎏金边框
    for sy in (-1.0, 1.0):
        add_box(bm, (0.0, sy_stage + sy * (ud * 0.5 - 0.04), z_u0 + uh * 0.48), (uw - 0.7, 0.08, uh * 0.62), mat_idx=11)
        add_box(bm, (0.0, sy_stage + sy * (ud * 0.5 + 0.02), z_u1 - 0.16), (uw + 0.2, 0.24, 0.30), mat_idx=4)
    for sx in (-1.0, 1.0):
        add_box(bm, (sx * (uw * 0.5 - 0.04), sy_stage, z_u0 + uh * 0.48), (0.08, ud - 0.7, uh * 0.62), mat_idx=11)
        add_box(bm, (sx * (uw * 0.5 + 0.02), sy_stage, z_u1 - 0.16), (0.24, ud + 0.2, 0.30), mat_idx=4)

    # 上层重檐「卷棚歇山顶」（柔和双圆脊 + 青灰筒瓦 + 绿琉璃剪边 + 鎏金走兽）
    add_curved_xieshan_roof(
        bm,
        cx=0.0,
        cy=sy_stage,
        eave_z=z_u1 + 0.05,
        span_x=10.6,
        span_y=9.4,
        ridge_h=2.95,
        ridge_len_x=5.0,
        mat_tile=12,
        mat_trim=13,
        mat_gold=14,
        juanpeng=True,
        ribs_x=14,
    )

    # ------------------------------------------------------------------
    # 南接五间「扮戏房」（史料确载：戏台南侧接扮戏房五间）
    # ------------------------------------------------------------------
    by_back = -17.6
    bw_back, bd_back = 18.4, 6.2
    z_bp = 0.96
    h_back = 3.55
    z_be = z_bp + h_back

    # 扮戏房青石台基
    add_box(bm, (0.0, by_back, (z_court + z_bp) * 0.5), (bw_back + 1.4, bd_back + 1.2, z_bp - z_court), mat_idx=0)
    # 戏台与扮戏房之间的穿堂连廊（Y = -14.5 .. -13.4）
    add_box(bm, (0.0, -14.0, (z_court + z_bp) * 0.5), (6.4, 2.2, z_bp - z_court), mat_idx=0)
    add_box(bm, (0.0, -14.0, z_bp + 1.75), (5.8, 2.0, 3.5), mat_idx=10)
    add_box(bm, (0.0, -14.0, z_bp + 3.65), (6.6, 2.6, 0.38), mat_idx=12)

    # 五间扮戏房青砖墙体 + 檐柱 + 窗格
    add_box(bm, (0.0, by_back, z_bp + h_back * 0.5), (bw_back, bd_back - 0.8, h_back), mat_idx=10)
    bxs = [-9.0, -5.4, -1.8, 1.8, 5.4, 9.0]
    for x in bxs:
        add_cyl(bm, (x, by_back + bd_back * 0.5 - 0.1, z_bp), (x, by_back + bd_back * 0.5 - 0.1, z_be), 0.16, 0.15, segs=8, mat_idx=2)
    # 北面（面向院内）与南面格窗
    for k in range(5):
        cx_bay = -7.2 + k * 3.6
        add_box(bm, (cx_bay, by_back + bd_back * 0.5 - 0.38, z_bp + 1.9), (2.4, 0.12, 1.85), mat_idx=11)
        add_box(bm, (cx_bay, by_back - bd_back * 0.5 + 0.38, z_bp + 1.9), (2.2, 0.12, 1.65), mat_idx=11)
    add_box(bm, (0.0, by_back + bd_back * 0.5 - 0.1, z_be - 0.2), (bw_back + 0.3, 0.28, 0.36), mat_idx=4)

    # 五间扮戏房青灰筒瓦卷棚歇山顶（规制低于主殿与戏台，用纯青灰瓦）
    add_curved_xieshan_roof(
        bm,
        cx=0.0,
        cy=by_back,
        eave_z=z_be + 0.08,
        span_x=20.6,
        span_y=8.2,
        ridge_h=2.55,
        ridge_len_x=14.6,
        mat_tile=12,
        mat_trim=12,
        mat_gold=12,
        juanpeng=True,
        ribs_x=20,
    )

    bm.to_mesh(mesh)
    bm.free()

    # 戏台北台口檐下「平升樂慶」御书匾额（面朝北 +Y，略低悬于额枋下沿确保高机位 100% 无遮挡！）
    add_plaque_mesh(
        "Plaque_QingleShengping",
        col,
        center=(0.0, col_ys[2] + 0.34, z_e1 - 0.88),
        width=2.90,
        height=0.96,
        facing_y=1.0,
        mat_plaque=MATS["PlaqueStage"],
        mat_frame=MATS["GoldTrim"],
    )
    return obj


# ---------------------------------------------------------------------------
# 4. 西看戏配殿、东西抄手游廊与红墙灰瓦宫墙
# ---------------------------------------------------------------------------
def build_side_halls_corridors_and_walls(col):
    obj, mesh = new_mesh_obj("SideHalls_Corridors_Walls", col)
    mat_list = [
        MATS["StoneGray"],   # 0
        MATS["WoodRed"],     # 1
        MATS["EaveTeal"],    # 2
        MATS["WindowPaper"], # 3
        MATS["WallRed"],     # 4
        MATS["WallGray"],    # 5
        MATS["RoofGray"],    # 6
        MATS["GoldTrim"],    # 7
    ]
    for m in mat_list:
        mesh.materials.append(m)
    bm = bmesh.new()

    z_court = 0.26

    # ------------------------------------------------------------------
    # 西看戏配殿（三间，坐西朝东，X = -17.5, Y = +2.2，面向庭院观戏）
    # ------------------------------------------------------------------
    wx, wy = -17.8, 2.2
    ww_y, wd_x = 12.2, 6.4  # 面阔（沿Y）12.2 m，进深（沿X）6.4 m
    z_wp = 0.98
    wh = 3.65
    z_we = z_wp + wh

    add_box(bm, (wx, wy, (z_court + z_wp) * 0.5), (wd_x + 1.4, ww_y + 1.2, z_wp - z_court), mat_idx=0)
    # 东向三步踏跺（沿 +X 方向展开）
    for i in range(4):
        sx = wx + wd_x * 0.5 + 0.7 + (i + 0.5) * 0.32
        sh = (4 - i) * ((z_wp - z_court) / 4.0)
        add_box(bm, (sx, wy, z_court + sh * 0.5), (0.34, 3.0, sh), mat_idx=0)

    # 殿身与东檐柱
    add_box(bm, (wx - 0.55, wy, z_wp + wh * 0.5), (wd_x - 1.2, ww_y - 0.4, wh), mat_idx=5)
    for y_col in [wy - 5.8, wy - 2.1, wy + 2.1, wy + 5.8]:
        add_cyl(bm, (wx + wd_x * 0.5 - 0.15, y_col, z_wp), (wx + wd_x * 0.5 - 0.15, y_col, z_we), 0.17, 0.16, segs=8, mat_idx=1)
    # 东向观戏隔扇窗（三间）
    for y_bay in [wy - 3.95, wy, wy + 3.95]:
        add_box(bm, (wx + wd_x * 0.5 - 1.12, y_bay, z_wp + 2.05), (0.12, 3.1, 2.05), mat_idx=3)
        add_box(bm, (wx + wd_x * 0.5 - 1.12, y_bay, z_wp + 0.55), (0.14, 3.1, 1.0), mat_idx=1)
    add_box(bm, (wx + wd_x * 0.5 - 0.15, wy, z_we - 0.22), (0.28, ww_y, 0.38), mat_idx=2)

    # 西配殿青灰筒瓦歇山顶（旋转 90° 使屋脊沿 Y 轴）
    add_curved_xieshan_roof(
        bm,
        cx=wx,
        cy=wy,
        eave_z=z_we + 0.08,
        span_x=ww_y + 2.6,
        span_y=wd_x + 2.4,
        ridge_h=2.75,
        ridge_len_x=7.2,
        mat_tile=6,
        mat_trim=6,
        mat_gold=7,
        juanpeng=False,
        ribs_x=14,
        rot_z=math.pi * 0.5,
    )

    # ------------------------------------------------------------------
    # 西游廊（南北两段抄手游廊，连通主殿—西配殿—扮戏房）
    # ------------------------------------------------------------------
    def add_corridor(x0, y0, x1, y1, width=2.45):
        v0 = Vector((x0, y0, 0.0))
        v1 = Vector((x1, y1, 0.0))
        dv = v1 - v0
        length = dv.length
        if length < 0.5:
            return
        ang = math.atan2(dv.y, dv.x)
        mid = (v0 + v1) * 0.5
        z_cp = 0.62
        ch = 2.75
        z_ce = z_cp + ch
        # 台基
        add_box(bm, (mid.x, mid.y, (z_court + z_cp) * 0.5), (length + 0.4, width + 0.4, z_cp - z_court), mat_idx=0, rot_z=ang)
        # 双排朱红廊柱 + 倒挂楣子 + 美人靠
        n_bays = max(2, int(round(length / 3.0)))
        perp = Vector((-math.sin(ang), math.cos(ang), 0.0))
        for i in range(n_bays + 1):
            p = v0.lerp(v1, i / n_bays)
            for side in (-1.0, 1.0):
                cp = p + perp * (side * (width * 0.5 - 0.16))
                add_cyl(bm, (cp.x, cp.y, z_cp), (cp.x, cp.y, z_ce), 0.12, 0.11, segs=7, mat_idx=1)
        # 檐枋
        for side in (-1.0, 1.0):
            ep = mid + perp * (side * (width * 0.5 - 0.16))
            add_box(bm, (ep.x, ep.y, z_ce - 0.16), (length, 0.18, 0.28), mat_idx=2, rot_z=ang)
            add_box(bm, (ep.x, ep.y, z_cp + 0.42), (length, 0.12, 0.62), mat_idx=1, rot_z=ang)
        # 卷棚青灰瓦廊顶
        add_curved_xieshan_roof(
            bm,
            cx=mid.x,
            cy=mid.y,
            eave_z=z_ce + 0.02,
            span_x=length + 0.7,
            span_y=width + 1.15,
            ridge_h=0.92,
            ridge_len_x=length + 0.3,
            mat_tile=6,
            mat_trim=6,
            mat_gold=6,
            juanpeng=True,
            ribs_x=max(6, int(length * 1.1)),
            rot_z=ang,
        )

    # 西北折廊（主殿西台基外缘 -> 西配殿北端，与须弥座台基严丝合缝不穿插）
    add_corridor(-16.2, 8.6, -16.2, 14.8)
    add_corridor(-16.2, 14.8, -12.0, 14.8)
    # 西南折廊（西配殿南端 -> 扮戏房西端）
    add_corridor(-16.2, -16.8, -16.2, -4.2)
    add_corridor(-16.2, -16.8, -9.8, -16.8)

    # 东北短耳廊与东南短耳廊（对称收束东侧两端，中间留宽阔临水观景开敞空间！）
    add_corridor(12.0, 14.8, 16.5, 14.8)
    add_corridor(16.5, 10.2, 16.5, 14.8)
    add_corridor(9.8, -16.8, 16.5, -16.8)
    add_corridor(16.5, -16.8, 16.5, -7.2)

    # 西侧与南侧皇家朱红灰瓦宫墙（合围私密观戏内院，墙高 3.1 m）
    def add_palace_wall(x0, y0, x1, y1, h=3.05):
        v0 = Vector((x0, y0, 0.0))
        v1 = Vector((x1, y1, 0.0))
        dv = v1 - v0
        length = dv.length
        ang = math.atan2(dv.y, dv.x)
        mid = (v0 + v1) * 0.5
        add_box(bm, (mid.x, mid.y, z_court + 0.25), (length + 0.3, 0.62, 0.55), mat_idx=0, rot_z=ang)
        add_box(bm, (mid.x, mid.y, z_court + 0.50 + (h - 0.5) * 0.5), (length, 0.46, h - 0.5), mat_idx=4, rot_z=ang)
        add_box(bm, (mid.x, mid.y, z_court + h + 0.14), (length + 0.3, 0.88, 0.28), mat_idx=6, rot_z=ang)

    add_palace_wall(-23.2, -23.0, -23.2, 18.8)   # 西外院墙
    add_palace_wall(-23.2, -23.0, 16.8, -23.0)   # 南外院墙

    bm.to_mesh(mesh)
    bm.free()
    return obj


# ---------------------------------------------------------------------------
# 5. 太湖叠石、庭院牡丹花坛、盛春西府海棠、古松与临湖垂柳
# ---------------------------------------------------------------------------
def build_garden_landscape(col):
    obj, mesh = new_mesh_obj("Garden_Landscape_Spring", col)
    mat_list = [
        MATS["RockTaihu"],      # 0
        MATS["Bark"],           # 1
        MATS["PineFoliage"],    # 2
        MATS["WillowFoliage"],  # 3
        MATS["BlossomPink"],    # 4
        MATS["PeonyRed"],       # 5
        MATS["MarbleWhite"],    # 6
        MATS["SoilBase"],       # 7
    ]
    for m in mat_list:
        mesh.materials.append(m)
    bm = bmesh.new()

    def add_rock(cx, cy, cz, sx, sy, sz, seed_val):
        rng = random.Random(seed_val)
        ret = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
        verts = set(ret["verts"])
        for v in verts:
            # 瘦皱漏透太湖石不规则形变
            n = 0.78 + 0.42 * math.sin(v.co.x * 3.1 + seed_val) * math.cos(v.co.y * 2.7 - seed_val)
            v.co.x = cx + v.co.x * sx * n + rng.uniform(-0.08, 0.08) * sx
            v.co.y = cy + v.co.y * sy * n + rng.uniform(-0.08, 0.08) * sy
            v.co.z = cz + v.co.z * sz * (0.85 + 0.3 * rng.random())
        for f in bm.faces:
            if all(v in verts for v in f.verts):
                f.material_index = 0

    def add_pine(cx, cy, z0, h=9.5, r_crown=3.2, seed_val=1):
        rng = random.Random(seed_val)
        # 微微弯曲古松干（底部深扎地面 -0.25 确保零悬空）
        lean_x = rng.uniform(-0.7, 0.7)
        lean_y = rng.uniform(-0.7, 0.7)
        p0 = (cx, cy, z0 - 0.25)
        p1 = (cx + lean_x * 0.45, cy + lean_y * 0.45, z0 + h * 0.48)
        p2 = (cx + lean_x, cy + lean_y, z0 + h * 0.88)
        add_cyl(bm, p0, p1, 0.34, 0.25, segs=7, mat_idx=1)
        add_cyl(bm, p1, p2, 0.25, 0.14, segs=7, mat_idx=1)
        # 分层盘状松冠（清宫古松造型）
        tiers = [
            (0.0, 0.0, 0.94, 1.0, 0.42),
            (0.55, 0.25, 0.76, 0.82, 0.36),
            (-0.52, -0.30, 0.68, 0.78, 0.34),
            (0.15, -0.55, 0.82, 0.70, 0.32),
        ]
        for ox, oy, hz, rs, hs in tiers:
            ret = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
            verts = set(ret["verts"])
            tx = cx + lean_x + ox * r_crown
            ty = cy + lean_y + oy * r_crown
            tz = z0 + h * hz
            for v in verts:
                v.co.x = tx + v.co.x * r_crown * rs
                v.co.y = ty + v.co.y * r_crown * rs
                v.co.z = tz + v.co.z * r_crown * hs
            for f in bm.faces:
                if all(v in verts for v in f.verts):
                    f.material_index = 2

    def add_willow(cx, cy, z0, h=8.2, r_crown=3.4, seed_val=1):
        rng = random.Random(seed_val)
        lx = rng.uniform(-0.6, 0.6)
        ly = rng.uniform(-0.6, 0.6)
        add_cyl(bm, (cx, cy, z0 - 0.25), (cx + lx, cy + ly, z0 + h * 0.56), 0.30, 0.18, segs=7, mat_idx=1)
        # 柔美垂柳伞冠
        for k in range(5):
            ang = k * (2.0 * math.pi / 5.0) + seed_val * 0.4
            dist = r_crown * (0.48 if k > 0 else 0.0)
            rad = r_crown * (0.68 if k == 0 else 0.55)
            ret = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
            verts = set(ret["verts"])
            tx = cx + lx + math.cos(ang) * dist
            ty = cy + ly + math.sin(ang) * dist
            tz = z0 + h * (0.76 if k == 0 else 0.58)
            for v in verts:
                v.co.x = tx + v.co.x * rad
                v.co.y = ty + v.co.y * rad
                v.co.z = tz + v.co.z * rad * 1.15
            for f in bm.faces:
                if all(v in verts for v in f.verts):
                    f.material_index = 3

    def add_crabapple(cx, cy, z0, h=4.8, r_crown=2.1, seed_val=1):
        """盛春西府海棠花树（粉白花团，点亮绮春园春色，高度克制绝不遮挡匾额！）"""
        add_cyl(bm, (cx, cy, z0 - 0.20), (cx, cy, z0 + h * 0.48), 0.16, 0.10, segs=6, mat_idx=1)
        for k in range(4):
            ang = k * 1.57 + seed_val
            dist = r_crown * (0.0 if k == 0 else 0.46)
            ret = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
            verts = set(ret["verts"])
            tx = cx + math.cos(ang) * dist
            ty = cy + math.sin(ang) * dist
            tz = z0 + h * (0.78 if k == 0 else 0.64)
            for v in verts:
                v.co.x = tx + v.co.x * r_crown * 0.62
                v.co.y = ty + v.co.y * r_crown * 0.62
                v.co.z = tz + v.co.z * r_crown * 0.48
            for f in bm.faces:
                if all(v in verts for v in f.verts):
                    f.material_index = 4

    # 庭院对称汉白玉牡丹花坛（位于主殿前左右两侧，绝不挡御道与双匾）
    for sx in (-8.2, 8.2):
        fy = 4.8
        add_box(bm, (sx, fy, 0.48), (3.4, 2.4, 0.44), mat_idx=6)
        add_box(bm, (sx, fy, 0.66), (3.0, 2.0, 0.14), mat_idx=7)
        # 牡丹丛与中心太湖赏石
        add_rock(sx, fy, 1.15, 0.55, 0.45, 0.72, seed_val=int(abs(sx) * 10 + 3))
        for ox, oy in [(-0.85, -0.45), (0.85, -0.45), (-0.85, 0.45), (0.85, 0.45), (0.0, -0.58)]:
            ret = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.38)
            verts = set(ret["verts"])
            for v in verts:
                v.co += Vector((sx + ox, fy + oy, 0.88))
            for f in bm.faces:
                if all(v in verts for v in f.verts):
                    f.material_index = 5

    # 湖岸太湖叠石群（北湖岸水码头两侧、东湖岸桥头、西南庭院角）
    rock_spots = [
        (-13.5, 20.6, 0.65, 2.2, 1.6, 1.4, 11),
        (-11.2, 20.8, 0.55, 1.5, 1.3, 1.1, 12),
        (13.8, 20.4, 0.72, 2.4, 1.7, 1.6, 13),
        (16.2, 19.6, 0.55, 1.7, 1.4, 1.2, 14),
        (19.0, 6.2, 0.58, 1.4, 1.3, 1.15, 15),
        (19.0, -3.5, 0.52, 1.3, 1.4, 1.05, 16),
        (29.0, 5.2, 0.65, 1.8, 1.6, 1.35, 17),
        (29.0, -2.5, 0.60, 1.6, 1.5, 1.2, 18),
        (-11.8, -11.5, 0.65, 1.7, 1.5, 1.25, 19),
    ]
    for r in rock_spots:
        add_rock(*r)

    # 古松群（环抱西外墙、西南角、西北角与东岸远景，构图层次深厚且严格避开主镜头通廊！）
    pine_spots = [
        (-26.5, 16.5, 0.20, 11.2, 3.6, 101),
        (-28.0, 6.0, 0.20, 10.4, 3.4, 102),
        (-26.8, -6.5, 0.20, 11.6, 3.8, 103),
        (-27.2, -19.5, 0.20, 10.8, 3.5, 104),
        (-15.5, -26.8, 0.20, 10.6, 3.4, 105),
        (6.5, -26.5, 0.20, 11.0, 3.5, 106),
        (17.5, -25.5, 0.20, 9.8, 3.2, 107),
        (-16.5, 19.2, 0.20, 9.6, 3.1, 108),
        (33.5, -14.5, 0.20, 9.8, 3.1, 109),
    ]
    for p in pine_spots:
        add_pine(*p)

    # 临湖垂柳（北岸与东岸水畔，垂丝拂波）
    willow_spots = [
        (-23.0, 19.8, 0.20, 8.2, 3.3, 201),
        (16.8, 18.8, 0.20, 7.6, 2.9, 202),
        (33.2, 10.5, 0.20, 8.4, 3.3, 203),
        (32.8, -6.5, 0.20, 7.8, 3.1, 204),
        (-29.5, -13.0, 0.20, 8.0, 3.2, 205),
        (-4.5, -27.5, 0.20, 8.2, 3.2, 206),
    ]
    for w in willow_spots:
        add_willow(*w)

    # 盛春西府海棠（院中四角与东岸桥畔点缀粉花，绝不挡主殿与戏台！）
    crabapple_spots = [
        (-11.2, 7.8, 0.26, 4.4, 1.9, 301),
        (11.4, -4.8, 0.26, 4.2, 1.85, 302),
        (-10.8, -4.8, 0.26, 4.3, 1.85, 303),
        (31.2, 5.8, 0.20, 4.6, 2.0, 304),
        (14.5, 19.2, 0.20, 4.5, 1.95, 305),
    ]
    for c in crabapple_spots:
        add_crabapple(*c)

    bm.to_mesh(mesh)
    bm.free()
    return obj


# ---------------------------------------------------------------------------
# 灯光、世界环境与相机配置
# ---------------------------------------------------------------------------
def setup_lighting_and_world(bg_mode="sky"):
    scene = bpy.context.scene
    world = bpy.data.worlds.new("World_" + bg_mode)
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")

    if bg_mode == "sky":
        # 温暖北京暮春午后自然天空（太阳高度 17.5°，从东南侧前斜照，戏台北台口与主殿皆受暖阳侧照！）
        sky = nt.nodes.new("ShaderNodeTexSky")
        try:
            sky.sky_type = "MULTIPLE_SCATTERING"
        except TypeError:
            sky.sky_type = "NISHITA"
        sky.sun_disc = True
        sky.sun_size = math.radians(0.65)
        sky.sun_intensity = 1.0
        sky.sun_elevation = math.radians(17.0)
        # 东北偏东向戏台与主殿投射柔和暖阳（确保戏台北台口与主殿南檐均有立体光影层次）
        sky.sun_rotation = math.radians(225.0)
        sky.altitude = 55.0
        if hasattr(sky, "air_density"):
            sky.air_density = 1.45
        if hasattr(sky, "aerosol_density"):
            sky.aerosol_density = 1.85
        elif hasattr(sky, "dust_density"):
            sky.dust_density = 1.85
        if hasattr(sky, "ozone_density"):
            sky.ozone_density = 1.25
        # Blender 5.3 MULTIPLE_SCATTERING 物理天空需匹配低强度以呈现沉稳金秋/暮春暖阳质感
        bg.inputs["Strength"].default_value = 0.22
        nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    else:
        # 三视图专用暖米白博物馆底色 #F2EFE9
        bg.inputs["Color"].default_value = (0.89, 0.865, 0.815, 1.0)
        bg.inputs["Strength"].default_value = 1.0

    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # 补充柔和定向日光（供三视图均匀塑形）
    for obj in list(bpy.data.objects):
        if obj.type == "LIGHT":
            bpy.data.objects.remove(obj, do_unlink=True)
    if bg_mode != "sky":
        sun_data = bpy.data.lights.new("OrthoSun", type="SUN")
        sun_data.energy = 2.6
        sun_data.color = (1.0, 0.94, 0.85)
        sun_obj = bpy.data.objects.new("OrthoSun", sun_data)
        bpy.context.scene.collection.objects.link(sun_obj)
        sun_obj.rotation_euler = Euler((math.radians(58), math.radians(12), math.radians(38)), "XYZ")


def add_horizon_backdrop(col):
    """仅用于 Hero 渲染的远景柔和绿野与连绵淡黛西山（导出 GLB 前移除，保持 GLB 为干净有界微缩台座）。"""
    obj, mesh = new_mesh_obj("Hero_Horizon_Backdrop", col)
    mat_land = make_mat("HorizonLand", (0.145, 0.215, 0.095), roughness=0.95)
    mat_hill = make_mat("HorizonHill", (0.24, 0.30, 0.27), roughness=0.95)
    mesh.materials.append(mat_land)
    mesh.materials.append(mat_hill)
    bm = bmesh.new()

    # 远景平整绿野（低于底座水面，覆盖整个地平线）
    add_box(bm, (-30.0, -20.0, -1.55), (1200.0, 1200.0, 0.4), mat_idx=0)
    # 环形连绵柔和西山远岫（沿半径 340 m 弧线无断口铺展，消除直角边！）
    n_seg = 48
    r_hill = 360.0
    for i in range(n_seg):
        a0 = math.radians(110.0 + i * (180.0 / n_seg))
        a1 = math.radians(110.0 + (i + 1) * (180.0 / n_seg))
        h0 = 20.0 + 14.0 * math.sin(i * 0.45) + 7.0 * math.cos(i * 0.92)
        h1 = 20.0 + 14.0 * math.sin((i + 1) * 0.45) + 7.0 * math.cos((i + 1) * 0.92)
        v0 = bm.verts.new((r_hill * math.cos(a0), r_hill * math.sin(a0), -2.0))
        v1 = bm.verts.new((r_hill * math.cos(a1), r_hill * math.sin(a1), -2.0))
        v2 = bm.verts.new((r_hill * math.cos(a1), r_hill * math.sin(a1), h1))
        v3 = bm.verts.new((r_hill * math.cos(a0), r_hill * math.sin(a0), h0))
        f = bm.faces.new((v0, v1, v2, v3))
        f.material_index = 1

    bm.to_mesh(mesh)
    bm.free()
    return obj


def make_camera(name, loc, target, lens=40.0, ortho=False, ortho_scale=88.0):
    cam_data = bpy.data.cameras.new(name)
    cam_obj = bpy.data.objects.new(name, cam_data)
    bpy.context.scene.collection.objects.link(cam_obj)
    cam_obj.location = Vector(loc)
    direction = Vector(target) - Vector(loc)
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    if ortho:
        cam_data.type = "ORTHO"
        cam_data.ortho_scale = ortho_scale
    else:
        cam_data.type = "PERSP"
        cam_data.lens = lens
    cam_data.clip_start = 0.2
    cam_data.clip_end = 1000.0
    return cam_obj


def save_webp(png_path, webp_path, quality=90, bg_hex=None):
    code = r"""
import json, sys
from PIL import Image
cfg = json.loads(sys.argv[1])
im = Image.open(cfg["src"])
if cfg["bg"] is not None:
    bg = Image.new("RGB", im.size, tuple(cfg["bg"]))
    if im.mode == "RGBA":
        bg.paste(im, mask=im.split()[3])
    else:
        bg.paste(im)
    bg.save(cfg["dst"], "WEBP", quality=cfg["q"], method=6)
else:
    im.convert("RGB").save(cfg["dst"], "WEBP", quality=cfg["q"], method=6)
"""
    payload = json.dumps({"src": str(png_path), "dst": str(webp_path), "q": quality, "bg": bg_hex})
    subprocess.run(["python3", "-c", code, payload], check=True)


# ---------------------------------------------------------------------------
# 主流程：建模 -> 导出纯净 GLB -> 渲染四视图 WebP
# ---------------------------------------------------------------------------
def main():
    clear_scene()
    init_materials()

    col = bpy.data.collections.new("ZhanshiYinglv")
    bpy.context.scene.collection.children.link(col)

    build_island_and_lake(col)
    build_main_viewing_hall(col)
    build_opera_stage_and_backstage(col)
    build_side_halls_corridors_and_walls(col)
    build_garden_landscape(col)

    # 1. 导出纯净无压缩 Y-up GLB（不含远景衬板）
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
    total_tris = sum(len(o.data.polygons) * 2 for o in col.objects if o.type == "MESH")
    print(f"[EXPORT] {GLB_PATH.name}: {glb_mb:.2f} MB (~{total_tris} tris)")

    # 2. 渲染英雄视图（东北偏东三四分视角：正面完整呈现「庆乐升平」重檐戏台敞开台口、
    #    后湖水码头与五间「展诗应律殿」、西配殿游廊与前景白石拱桥！）
    horizon_obj = add_horizon_backdrop(col)
    setup_lighting_and_world("sky")
    cam_hero = make_camera(
        "Cam_Hero",
        loc=(46.5, 29.5, 18.2),
        target=(-0.8, -0.5, 4.2),
        lens=34.0,
    )
    bpy.context.scene.camera = cam_hero
    configure_render(engine="CYCLES", samples=96, res_x=2940, res_y=1912)
    hero_png = RENDER_DIR / "_tmp_hero.png"
    bpy.context.scene.render.filepath = str(hero_png)
    bpy.ops.render.render(write_still=True)
    save_webp(hero_png, RENDER_DIR / "zhanshiyinglv-hero.webp", quality=90)
    hero_png.unlink(missing_ok=True)

    # 移除远景衬板用于纯净博物馆三视图
    bpy.data.objects.remove(horizon_obj, do_unlink=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))

    # 3. 渲染三视图（正立面、侧面、斜俯视，统一暖米白 #F2EFE9 背景）
    setup_lighting_and_world("studio")
    bpy.context.scene.render.film_transparent = True
    configure_render(engine="CYCLES", samples=64, res_x=1920, res_y=1200)
    bpy.context.scene.render.film_transparent = True
    studio_bg = (242, 239, 233)

    views = [
        ("front", (0.0, 95.0, 9.5), (0.0, 0.0, 4.5), True, 92.0),
        ("side", (95.0, 0.0, 9.5), (0.0, 0.0, 4.5), True, 86.0),
        ("oblique", (56.0, 46.0, 42.0), (-1.5, -1.0, 3.2), False, 38.0),
    ]
    for tag, loc, tgt, is_ortho, val in views:
        cam = make_camera(
            f"Cam_{tag}",
            loc=loc,
            target=tgt,
            lens=val if not is_ortho else 50.0,
            ortho=is_ortho,
            ortho_scale=val,
        )
        bpy.context.scene.camera = cam
        tmp_png = RENDER_DIR / f"_tmp_{tag}.png"
        bpy.context.scene.render.filepath = str(tmp_png)
        bpy.ops.render.render(write_still=True)
        save_webp(tmp_png, RENDER_DIR / f"zhanshiyinglv-{tag}.webp", quality=90, bg_hex=studio_bg)
        tmp_png.unlink(missing_ok=True)

    print("[DONE] All Zhanshi Yinglv 3D assets rendered successfully!")


if __name__ == "__main__":
    main()
