"""
圆明园长春园「法慧寺（多宝五彩琉璃塔）」v0.1 全环境一体化参数化建模、GLB 导出与四视角渲染脚本
（全站第一座垂直古塔地标！严格遵循 /method/ 与 /3d/ 三条新标准 + 15.5° 北京金秋暖光体系）

Grounded in Yangshi Lei archives (《法慧寺、宝相寺平面图》《法慧寺琉璃塔立样图》), 《钦定日下旧闻考》 & Changchunyuan survey:
1. Iconic West-Court "Duobao Five-Color Glazed Pagoda" (多宝琉璃塔, tallest pagoda in Yuanmingyuan, total height 23.55 m / 七丈三尺五寸):
   - Square white-marble Sumeru pedestal with balustrades: H = 0.99 m
   - Lower 2 square tiers (下层两级正方形): H = 6.91 m, alternating Emerald Jade-Green (翡翠绿) & Imperial Yellow (明黄) glazed eaves + arched Buddha niches
   - Middle 2 octagonal tiers (中层八角式): H = 5.69 m, alternating Sapphire Blue (青色) & Imperial Aubergine Purple (紫色) glazed eaves + 8-face Buddha niches
   - Upper 3 circular tiers (上层圆式): H = 6.97 m, combining Jade-Green, Imperial Yellow & Sapphire Blue circular glazed eaves + cylindrical niches
   - Gilded bronze inverted-bell & brocade-vase finial (铜包金覆钟锦罐式塔刹): H = 3.07 m -> Total Z ≈ 23.63 m (~23.55 m!)
2. West Entry City-Gate "Puxiangjie" (普香界城关山门, facing West):
   - Arched masonry-vermilion city-pass base + upturned yellow-glazed gatehouse pavilion + Qianlong right-to-left plaque 「界香普」
3. East Main Temple Courtyard ("工字殿" I-shaped Main & Rear Halls + South 5-Bay Inverted Building):
   - 5-bay Main Hall (法慧寺大殿) linked by covered gallery (穿廊) to 5-bay Rear Hall (光明性海)
   - South 5-bay 2-story inverted building (倒座楼 · 福佑大千) & East/West side corridors (延楼/配庑)
   - Red imperial temple walls, bronze incense burner, stepped hillslope terrace, ancient pines, cypresses & golden autumn ginkgos on bounded 78 m x 66 m plinth.

Outputs under fahuisi/scene-v01/:
- 长春园法慧寺_全环境_v01.blend
- fahuisi.glb
- renders/fahuisi-{hero,front,side,oblique}.webp

License: MIT (script) / CC BY-SA 4.0 (assets & renders).
"""

import os
import math
import random
import subprocess
import bpy
import bmesh
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
TEX_DIR = os.path.join(HERE, "textures")
os.makedirs(TEX_DIR, exist_ok=True)

def ensure_textures():
    plaque_pxj = os.path.join(TEX_DIR, "plaque_puxiangjie.png")
    plaque_fydq = os.path.join(TEX_DIR, "plaque_fuyoudajian.png")
    if os.path.exists(plaque_pxj) and os.path.exists(plaque_fydq):
        return plaque_pxj, plaque_fydq
    code = f"""
from PIL import Image, ImageDraw, ImageFont
def make_plaque(path, text, bg_rgb, fg_rgb, border_rgb, size=(1024, 400), fsize=184):
    W, H = size
    im = Image.new("RGB", (W, H), bg_rgb)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W-1, H-1], outline=border_rgb, width=22)
    d.rectangle([30, 30, W-31, H-31], outline=border_rgb, width=6)
    font = ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc", fsize, index=3)
    margin_x = 128 if len(text) == 3 else 108
    step = (W - 2 * margin_x) / len(text)
    for idx, ch in enumerate(text):
        bb = d.textbbox((0, 0), ch, font=font)
        cw, chh = bb[2] - bb[0], bb[3] - bb[1]
        cx = margin_x + (idx + 0.5) * step - cw * 0.5 - bb[0]
        cy = H * 0.54 - chh * 0.5 - bb[1]
        d.text((cx + 4, cy + 4), ch, font=font, fill=(10, 12, 18))
        d.text((cx, cy), ch, font=font, fill=fg_rgb)
    d.rectangle([W//2 - 22, 42, W//2 + 22, 98], fill=(176, 36, 26))
    im.save(path)

# Stone-carved / gilded indigo imperial plaques (right-to-left)
make_plaque({plaque_pxj!r},  "界香普", (22, 34, 54), (246, 214, 122), (210, 166, 68), (1024, 400), 186)
make_plaque({plaque_fydq!r}, "千大佑福", (24, 34, 52), (246, 214, 122), (210, 166, 68), (1120, 380), 156)
"""
    subprocess.run(["python3", "-c", code], check=True)
    return plaque_pxj, plaque_fydq

PLAQUE_PXJ, PLAQUE_FYDQ = ensure_textures()

# ==============================================================================
# 1. CLEAN SCENE, CYCLES OPTIX GPU & FIVE-COLOR GLAZED IMPERIAL MATERIALS
# ==============================================================================
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.name = "长春园·法慧寺多宝琉璃塔全环境精模 v0.1"
scene.render.engine = 'CYCLES'
try:
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'OPTIX'
    prefs.get_devices()
    has_gpu = False
    for d in prefs.devices:
        d.use = (d.type == 'OPTIX')
        if d.use: has_gpu = True
    scene.cycles.device = 'GPU' if has_gpu else 'CPU'
    print("Cycles device:", scene.cycles.device)
except Exception:
    scene.cycles.device = 'CPU'

scene.cycles.use_denoising = True
scene.cycles.max_bounces = 8
scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - Medium High Contrast'

def make_col(name):
    col = bpy.data.collections.new(name)
    scene.collection.children.link(col)
    return col

COL_TOWER = make_col("01 西院多宝五彩琉璃塔（23.55米）")
COL_GATE  = make_col("02 普香界西山门城关")
COL_HALL  = make_col("03 东院法慧寺工字殿与倒座楼")
COL_ENV   = make_col("04 长冈阳坡红墙松柏金秋银杏 · 纳入GLB")
COL_HERO  = make_col("09 远景长春园海岳开襟湖山 · 渲染用")
COL_CAM   = make_col("07 审阅与渲染相机")

def solid_mat(name, color, rough=0.82, metallic=0.0, coat=0.0):
    m = bpy.data.materials.new(name)
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metallic
    if coat > 0.0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
    return m

def img_mat(name, img_path, rough=0.42):
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = rough
    tex = nt.nodes.new("ShaderNodeTexImage")
    im = bpy.data.images.load(img_path, check_existing=True)
    im.pack()
    tex.image = im
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    return m

# Calibrated 15.5-deg golden-hour imperial palette (rich, grounded, zero milky washout!)
MAT_MARBLE   = solid_mat("房山汉白玉_塔座栏杆踏跺", (0.54, 0.52, 0.47), rough=0.68)
MAT_RED_WALL = solid_mat("法慧寺朱红宫墙与城台",   (0.185, 0.022, 0.015), rough=0.82)
MAT_CRIMSON  = solid_mat("殿宇朱红漆柱木构",       (0.21, 0.022, 0.014), rough=0.46)
MAT_JUJUBE   = solid_mat("枣红隔扇门窗棂",         (0.13, 0.022, 0.015), rough=0.56)
MAT_PAPER    = solid_mat("糊窗高丽素纸",           (0.66, 0.61, 0.51), rough=0.88)
MAT_BRICK    = solid_mat("城关青灰磨砖城墙",       (0.145, 0.150, 0.155), rough=0.88)
MAT_XZ_G     = solid_mat("旋子彩画_石绿额枋",      (0.038, 0.155, 0.100), rough=0.58)
MAT_XZ_B     = solid_mat("旋子彩画_石青斗栱带",    (0.032, 0.075, 0.175), rough=0.58)
MAT_GOLD     = solid_mat("铜包金塔刹佛像与香炉",   (0.78, 0.52, 0.09), rough=0.26, metallic=0.88)

# FIVE-COLOR GLAZED TILES OF DUOBAO PAGODA (翡翠绿 / 明黄 / 石青 / 茄紫 / 翠绿!)
MAT_GLZ_YEL  = solid_mat("琉璃_明黄釉瓦砖",        (0.50, 0.21, 0.008), rough=0.24, coat=0.76)
MAT_GLZ_YRDG = solid_mat("琉璃_明黄屋脊瓦垄",      (0.36, 0.14, 0.005), rough=0.22, coat=0.78)
MAT_GLZ_EMR  = solid_mat("琉璃_翡翠绿釉瓦砖",      (0.024, 0.195, 0.115), rough=0.24, coat=0.76)
MAT_GLZ_GRN  = solid_mat("琉璃_翠绿釉瓦砖",        (0.030, 0.160, 0.072), rough=0.24, coat=0.74)
MAT_GLZ_BLU  = solid_mat("琉璃_孔雀青蓝釉瓦砖",    (0.022, 0.095, 0.280), rough=0.24, coat=0.76)
MAT_GLZ_PUR  = solid_mat("琉璃_茄皮紫釉瓦砖",      (0.165, 0.036, 0.185), rough=0.26, coat=0.74)
MAT_BODY_GLZ = solid_mat("琉璃塔身_暖黄翠彩砌砖",  (0.42, 0.22, 0.038), rough=0.34, coat=0.50)
MAT_NICHE_DK = solid_mat("塔身佛龛深影内壁",       (0.035, 0.022, 0.018), rough=0.90)

MAT_GTILE    = solid_mat("寺院青灰筒瓦屋面",       (0.054, 0.060, 0.068), rough=0.60)
MAT_GRDG     = solid_mat("灰瓦正脊与瓦垄",         (0.034, 0.038, 0.046), rough=0.56)
MAT_PLQ_PXJ  = img_mat("御书_普香界匾面",          PLAQUE_PXJ, rough=0.40)
MAT_PLQ_FYDQ = img_mat("御书_福佑大千匾面",        PLAQUE_FYDQ, rough=0.40)

MAT_PAVE     = solid_mat("寺院青砖墁地基底",       (0.095, 0.100, 0.108), rough=0.90)
MAT_ROAD     = solid_mat("中轴青石甬道",           (0.24, 0.23, 0.21), rough=0.76)
MAT_SLOPE    = solid_mat("长冈阳坡苔草土坡",       (0.088, 0.122, 0.055), rough=0.94)
MAT_ROCK     = solid_mat("阳坡叠石假山",           (0.125, 0.125, 0.118), rough=0.88)
MAT_BARK     = solid_mat("古松柏银杏树干",         (0.105, 0.072, 0.048), rough=0.92)
MAT_PINE     = solid_mat("古松墨绿云片冠",         (0.028, 0.062, 0.030), rough=0.88)
MAT_CYPRESS  = solid_mat("古刹苍柏深翠冠",         (0.034, 0.072, 0.032), rough=0.88)
MAT_GINKGO   = solid_mat("百年金秋古银杏黄叶",     (0.60, 0.33, 0.012), rough=0.82)
MAT_MAPLE    = solid_mat("长冈深秋丹枫红叶",       (0.36, 0.032, 0.012), rough=0.82)

class Batch:
    def __init__(self, name, col, mat, smooth=False):
        self.name = name; self.col = col; self.mat = mat; self.smooth = smooth
        self.bm = bmesh.new()

    def box(self, x0, x1, y0, y1, z0, z1):
        xa, xb = min(x0,x1), max(x0,x1); ya, yb = min(y0,y1), max(y0,y1); za, zb = min(z0,z1), max(z0,z1)
        if (xb-xa)<1e-4 or (yb-ya)<1e-4 or (zb-za)<1e-4: return
        bmesh.ops.create_cube(self.bm, size=1.0, matrix=Matrix.Translation(((xa+xb)*0.5,(ya+yb)*0.5,(za+zb)*0.5)) @ Matrix.Diagonal((xb-xa,yb-ya,zb-za,1.0)))

    def cyl(self, x, y, z0, z1, r1, r2, segs=12, rot_z=0.0):
        h = z1 - z0
        if h < 1e-4: return
        m = Matrix.Translation((x, y, (z0+z1)*0.5)) @ Matrix.Rotation(rot_z, 4, 'Z')
        bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=h, matrix=m)

    def line_taper(self, p0, p1, r0, r1, segs=6):
        v0, v1 = Vector(p0), Vector(p1)
        dv = v1 - v0
        if dv.length < 1e-4: return
        rot = dv.to_track_quat('Z', 'Y').to_matrix().to_4x4()
        bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r0, radius2=r1, depth=dv.length, matrix=Matrix.Translation((v0+v1)*0.5) @ rot)

    def quad_prism_x(self, yz_pts, x0, x1):
        xa, xb = min(x0,x1), max(x0,x1)
        vf = [self.bm.verts.new((xa, y, z)) for (y, z) in yz_pts]
        vb = [self.bm.verts.new((xb, y, z)) for (y, z) in yz_pts]
        n = len(yz_pts)
        self.bm.faces.new(vf); self.bm.faces.new(list(reversed(vb)))
        for i in range(n):
            j = (i+1)%n
            self.bm.faces.new((vf[i], vf[j], vb[j], vb[i]))

    def quad_prism_y(self, xz_pts, y0, y1):
        ya, yb = min(y0,y1), max(y0,y1)
        vf = [self.bm.verts.new((x, ya, z)) for (x, z) in xz_pts]
        vb = [self.bm.verts.new((x, yb, z)) for (x, z) in xz_pts]
        n = len(xz_pts)
        self.bm.faces.new(vf); self.bm.faces.new(list(reversed(vb)))
        for i in range(n):
            j = (i+1)%n
            self.bm.faces.new((vf[i], vb[i], vb[j], vf[j]))

    def sphere(self, x, y, z, rx, ry, rz, sub=1):
        bmesh.ops.create_icosphere(self.bm, subdivisions=sub, radius=1.0, matrix=Matrix.Translation((x,y,z)) @ Matrix.Diagonal((rx,ry,rz,1.0)))

    def organic_blob(self, cx, cy, cz, rx, ry, rz, rng, sub=2, jagged=0.20, clamp_z=-0.40):
        ret = bmesh.ops.create_icosphere(self.bm, subdivisions=sub, radius=1.0)
        for v in ret["verts"]:
            ang = math.atan2(v.co.y, v.co.x)
            n = 1.0 + jagged * math.sin(ang * 3.0 + rng.uniform(-0.4, 0.4)) + (jagged*0.7) * math.cos(ang * 5.0 + v.co.z * 3.0)
            v.co.x = cx + v.co.x * rx * n
            v.co.y = cy + v.co.y * ry * n
            zf = 0.65 if v.co.z < 0 else 1.15
            v.co.z = max(clamp_z, cz + v.co.z * rz * zf)

    def finalize(self):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        m = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(m); self.bm.free()
        if self.smooth:
            m.polygons.foreach_set("use_smooth", [True]*len(m.polygons))
        o = bpy.data.objects.new(self.name, m)
        self.col.objects.link(o); o.data.materials.append(self.mat)
        return o

# Material batches
b_mar  = Batch("法慧寺_汉白玉须弥座栏杆与踏跺", COL_TOWER, MAT_MARBLE)
b_rwal = Batch("法慧寺_朱红宫墙与殿宇墙体",     COL_HALL,  MAT_RED_WALL)
b_col  = Batch("法慧寺_朱红木构檐柱",           COL_HALL,  MAT_CRIMSON, smooth=True)
b_wood = Batch("法慧寺_枣红隔扇门窗棂",         COL_HALL,  MAT_JUJUBE)
b_pap  = Batch("法慧寺_糊窗高丽素纸",           COL_HALL,  MAT_PAPER)
b_brk  = Batch("法慧寺_普香界青灰磨砖城台",     COL_GATE,  MAT_BRICK)
b_xzg  = Batch("法慧寺_石绿旋子彩画额枋",       COL_HALL,  MAT_XZ_G)
b_xzb  = Batch("法慧寺_石青斗栱平板枋",         COL_HALL,  MAT_XZ_B)
b_gold = Batch("多宝塔_铜包金塔刹佛像与香炉",   COL_TOWER, MAT_GOLD, smooth=True)

b_yel  = Batch("多宝塔与正殿_明黄琉璃瓦檐",     COL_TOWER, MAT_GLZ_YEL, smooth=True)
b_yrdg = Batch("多宝塔与正殿_明黄琉璃脊吻瓦垄", COL_TOWER, MAT_GLZ_YRDG)
b_emr  = Batch("多宝塔_翡翠绿琉璃瓦檐与券饰",   COL_TOWER, MAT_GLZ_EMR, smooth=True)
b_grn  = Batch("多宝塔与寺院_翠绿琉璃瓦檐剪边", COL_TOWER, MAT_GLZ_GRN, smooth=True)
b_blu  = Batch("多宝塔_石青蓝琉璃瓦檐",         COL_TOWER, MAT_GLZ_BLU, smooth=True)
b_pur  = Batch("多宝塔_茄皮紫琉璃瓦檐",         COL_TOWER, MAT_GLZ_PUR, smooth=True)
b_tbdy = Batch("多宝塔_五彩琉璃砌筑塔身",       COL_TOWER, MAT_BODY_GLZ)
b_ndrk = Batch("多宝塔_塔身佛龛深影内壁",       COL_TOWER, MAT_NICHE_DK)

b_gtil = Batch("法慧寺_倒座楼配庑青灰筒瓦",     COL_HALL,  MAT_GTILE, smooth=True)
b_grdg = Batch("法慧寺_灰瓦正脊与筒瓦垄",       COL_HALL,  MAT_GRDG)
b_pave = Batch("法慧寺_庭院青砖墁地基底",       COL_ENV,   MAT_PAVE)
b_road = Batch("法慧寺_中轴青石甬道",           COL_ENV,   MAT_ROAD)
b_slp  = Batch("法慧寺_长冈阳坡青草坡地",       COL_ENV,   MAT_SLOPE, smooth=True)
b_rock = Batch("法慧寺_长冈叠石假山",           COL_ENV,   MAT_ROCK, smooth=False)
b_bark = Batch("法慧寺_古松柏银杏树干",         COL_ENV,   MAT_BARK, smooth=True)
b_pine = Batch("法慧寺_古松云片冠",             COL_ENV,   MAT_PINE, smooth=False)
b_cyp  = Batch("法慧寺_苍柏深翠锥冠",           COL_ENV,   MAT_CYPRESS, smooth=False)
b_gink = Batch("法慧寺_百年金秋古银杏黄叶冠",   COL_ENV,   MAT_GINKGO, smooth=False)
b_mapl = Batch("法慧寺_深秋丹枫红叶冠",         COL_ENV,   MAT_MAPLE, smooth=False)

# ==============================================================================
# 2. BUILD 01: ICONIC 23.55 m "DUOBAO FIVE-COLOR GLAZED PAGODA" (多宝琉璃塔!)
# Centered in West Pagoda Court at (TX = -14.0, TY = +2.5), raised on Z_BASE = 0.0 -> Total Z = 23.62 m!
# ==============================================================================
TX, TY = -14.0, 2.5

def add_poly_eave(xc, yc, z_top, z_eave, r_in, r_out, sides, b_roof, b_ridge, rot_z=0.0, lift=0.34, thick=0.14):
    """Build a crisp upturned polygonal or circular glazed pagoda eave skirt with corner ribs!"""
    NR = 5
    NS = 3 if sides <= 8 else 1
    for f in range(sides):
        a0 = rot_z + f * (2.0 * math.pi / sides)
        a1 = rot_z + (f + 1) * (2.0 * math.pi / sides)
        p0_in  = Vector((r_in  * math.cos(a0), r_in  * math.sin(a0)))
        p1_in  = Vector((r_in  * math.cos(a1), r_in  * math.sin(a1)))
        p0_out = Vector((r_out * math.cos(a0), r_out * math.sin(a0)))
        p1_out = Vector((r_out * math.cos(a1), r_out * math.sin(a1)))
        tv, bv = [], []
        for ir in range(NR + 1):
            tr = ir / NR
            zb = z_top + (z_eave - z_top) * (tr ** 0.78)
            rt, rb = [], []
            for iseg in range(NS + 1):
                ts = iseg / NS
                pin  = p0_in.lerp(p1_in, ts)
                pout = p0_out.lerp(p1_out, ts)
                xy = pin.lerp(pout, tr)
                corner_f = (abs(ts - 0.5) * 2.0) ** 2.0 if sides <= 8 else 0.0
                zc = zb + lift * (tr ** 2.2) * (0.25 + 0.75 * corner_f)
                rt.append(b_roof.bm.verts.new((xc + xy.x, yc + xy.y, zc)))
                rb.append(b_roof.bm.verts.new((xc + xy.x, yc + xy.y, zc - thick)))
            tv.append(rt); bv.append(rb)
        for ir in range(NR):
            for iseg in range(NS):
                b_roof.bm.faces.new((tv[ir][iseg], tv[ir+1][iseg], tv[ir+1][iseg+1], tv[ir][iseg+1]))
                b_roof.bm.faces.new((bv[ir][iseg], bv[ir][iseg+1], bv[ir+1][iseg+1], bv[ir+1][iseg]))
        # Front eave lip
        for iseg in range(NS):
            b_roof.bm.faces.new((bv[NR][iseg], bv[NR][iseg+1], tv[NR][iseg+1], tv[NR][iseg]))
        # Corner ridges on square / octagonal eaves
        if sides <= 8 and b_ridge is not None:
            for ir in range(NR):
                b_ridge.line_taper(tv[ir][0].co + Vector((0,0,0.06)), tv[ir+1][0].co + Vector((0,0,0.06)), 0.075, 0.06, segs=5)
            tip = tv[NR][0].co
            b_gold.cyl(tip.x, tip.y, tip.z - 0.24, tip.z + 0.02, 0.055, 0.025, segs=6)  # Tiny gilt wind-bell (风铎)!

def add_niche_ring(xc, yc, z_mid, r_face, sides, rot_z, n_per_face=1, nw=0.52, nh=1.18):
    """Add recessed glazed Buddha niches with tiny gilded Avalokiteshvara silhouettes around a pagoda story."""
    for f in range(sides):
        a0 = rot_z + f * (2.0 * math.pi / sides)
        a1 = rot_z + (f + 1) * (2.0 * math.pi / sides)
        am = 0.5 * (a0 + a1)
        nx, ny = math.cos(am), math.sin(am)
        tx, ty = -ny, nx
        face_r = r_face * math.cos(math.pi / sides)
        for k in range(n_per_face):
            off = 0.0 if n_per_face == 1 else (k - 0.5*(n_per_face - 1)) * (nw * 1.65)
            cx = xc + nx * (face_r + 0.02) + tx * off
            cy = yc + ny * (face_r + 0.02) + ty * off
            # Dark niche backplane + glazed arch surround + tiny gilded seated Buddha
            m_rot = Matrix.Translation((cx, cy, z_mid)) @ Matrix.Rotation(am, 4, 'Z')
            bmesh.ops.create_cube(b_ndrk.bm, size=1.0, matrix=m_rot @ Matrix.Diagonal((0.12, nw, nh, 1.0)))
            bmesh.ops.create_cube(b_emr.bm,  size=1.0, matrix=m_rot @ Matrix.Translation((0.0, 0.0, nh*0.52)) @ Matrix.Diagonal((0.18, nw+0.18, 0.14, 1.0)))
            bmesh.ops.create_cube(b_emr.bm,  size=1.0, matrix=m_rot @ Matrix.Translation((0.0, 0.0, -nh*0.52)) @ Matrix.Diagonal((0.18, nw+0.20, 0.12, 1.0)))
            b_gold.cyl(cx + nx*0.03, cy + ny*0.03, z_mid - nh*0.36, z_mid + nh*0.18, nw*0.26, nw*0.12, segs=6)
            b_gold.sphere(cx + nx*0.03, cy + ny*0.03, z_mid + nh*0.24, nw*0.14, nw*0.14, nw*0.16, sub=1)

# 1) Square White-Marble Sumeru Pedestal (H = 0.99 m, plus lower plinth step!)
P_H = 0.99
b_mar.box(TX - 5.4, TX + 5.4, TY - 5.4, TY + 5.4, -0.35, 0.24)
b_mar.box(TX - 4.8, TX + 4.8, TY - 4.8, TY + 4.8, 0.24, P_H)
# White marble carved balustrade around all 4 sides (open on West & South for steps!)
for sy in (-4.68, 4.68):
    b_mar.box(TX - 4.68, TX - 1.35, TY + sy - 0.08, TY + sy + 0.08, P_H, P_H + 0.80)
    b_mar.box(TX + 1.35, TX + 4.68, TY + sy - 0.08, TY + sy + 0.08, P_H, P_H + 0.80)
for sx in (-4.68, 4.68):
    b_mar.box(TX + sx - 0.08, TX + sx + 0.08, TY - 4.68, TY - 1.35, P_H, P_H + 0.80)
    b_mar.box(TX + sx - 0.08, TX + sx + 0.08, TY + 1.35, TY + 4.68, P_H, P_H + 0.80)
for px in (-4.68, -2.95, -1.35, 1.35, 2.95, 4.68):
    for sy in (-4.68, 4.68):
        b_mar.box(TX+px-0.11, TX+px+0.11, TY+sy-0.11, TY+sy+0.11, P_H, P_H+1.02)
        b_mar.sphere(TX+px, TY+sy, P_H+1.08, 0.10, 0.10, 0.10, sub=1)
for py in (-2.95, -1.35, 1.35, 2.95):
    for sx in (-4.68, 4.68):
        b_mar.box(TX+sx-0.11, TX+sx+0.11, TY+py-0.11, TY+py+0.11, P_H, P_H+1.02)
        b_mar.sphere(TX+sx, TY+py, P_H+1.08, 0.10, 0.10, 0.10, sub=1)
# Marble steps on West & South sides of pedestal
for k in range(4):
    b_mar.box(TX - 4.8 - (k+1)*0.34, TX - 4.8 - k*0.34, TY - 1.35, TY + 1.35, -0.05, P_H*(1.0 - k/4.0))
    b_mar.box(TX - 1.35, TX + 1.35, TY - 4.8 - (k+1)*0.34, TY - 4.8 - k*0.34, -0.05, P_H*(1.0 - k/4.0))

# 2) LOWER SECTION: 2 Square Tiers (下层两级正方形, H = 6.91 m -> Z = 0.99 .. 7.90 m!)
# Alternating Emerald Jade-Green (翡翠绿) & Imperial Yellow (明黄) glazed eaves!
Z1A = P_H               # 0.99
Z1B = Z1A + 3.65        # 4.64
Z1C = Z1A + 6.91        # 7.90
# Lower stone lotus plinth molding + Story 1 square glazed shaft (r_circ = 3.95 -> side = 5.58 m)
b_mar.cyl(TX, TY, Z1A, Z1A + 0.52, 4.25, 4.05, segs=4, rot_z=math.pi/4)
b_tbdy.cyl(TX, TY, Z1A + 0.52, Z1B, 3.92, 3.82, segs=4, rot_z=math.pi/4)
add_niche_ring(TX, TY, Z1A + 2.15, 3.87, sides=4, rot_z=math.pi/4, n_per_face=3, nw=0.58, nh=1.45)
b_xzg.cyl(TX, TY, Z1B - 0.36, Z1B + 0.08, 4.05, 4.05, segs=4, rot_z=math.pi/4)
add_poly_eave(TX, TY, Z1B + 0.65, Z1B - 0.25, 3.72, 5.45, sides=4, b_roof=b_emr, b_ridge=b_yrdg, rot_z=math.pi/4, lift=0.45)

# Story 2 square glazed shaft (smaller taper) -> Imperial Yellow glazed eaves!
b_tbdy.cyl(TX, TY, Z1B + 0.45, Z1C, 3.42, 3.32, segs=4, rot_z=math.pi/4)
add_niche_ring(TX, TY, Z1B + 1.85, 3.37, sides=4, rot_z=math.pi/4, n_per_face=3, nw=0.50, nh=1.22)
b_xzb.cyl(TX, TY, Z1C - 0.34, Z1C + 0.06, 3.55, 3.55, segs=4, rot_z=math.pi/4)
add_poly_eave(TX, TY, Z1C + 0.62, Z1C - 0.22, 3.22, 4.88, sides=4, b_roof=b_yel, b_ridge=b_yrdg, rot_z=math.pi/4, lift=0.42)

# 3) MIDDLE SECTION: 2 Octagonal Tiers (中层八角式, H = 5.69 m -> Z = 7.90 .. 13.59 m!)
# Alternating Sapphire Blue (青色) & Imperial Aubergine Purple (紫色) glazed eaves!
Z2A = Z1C               # 7.90
Z2B = Z2A + 2.95        # 10.85
Z2C = Z2A + 5.69        # 13.59
b_mar.cyl(TX, TY, Z2A + 0.35, Z2A + 0.72, 2.92, 2.82, segs=8, rot_z=math.pi/8)
b_tbdy.cyl(TX, TY, Z2A + 0.72, Z2B, 2.74, 2.66, segs=8, rot_z=math.pi/8)
add_niche_ring(TX, TY, Z2A + 1.78, 2.70, sides=8, rot_z=math.pi/8, n_per_face=1, nw=0.58, nh=1.18)
b_xzg.cyl(TX, TY, Z2B - 0.28, Z2B + 0.05, 2.80, 2.80, segs=8, rot_z=math.pi/8)
add_poly_eave(TX, TY, Z2B + 0.56, Z2B - 0.20, 2.55, 4.05, sides=8, b_roof=b_blu, b_ridge=b_yrdg, rot_z=math.pi/8, lift=0.38)

b_tbdy.cyl(TX, TY, Z2B + 0.42, Z2C, 2.44, 2.36, segs=8, rot_z=math.pi/8)
add_niche_ring(TX, TY, Z2B + 1.56, 2.40, sides=8, rot_z=math.pi/8, n_per_face=1, nw=0.52, nh=1.08)
b_xzb.cyl(TX, TY, Z2C - 0.28, Z2C + 0.05, 2.50, 2.50, segs=8, rot_z=math.pi/8)
add_poly_eave(TX, TY, Z2C + 0.54, Z2C - 0.18, 2.26, 3.68, sides=8, b_roof=b_pur, b_ridge=b_yrdg, rot_z=math.pi/8, lift=0.36)

# 4) UPPER SECTION: 3 Circular Tiers (上层圆式, H = 6.97 m -> Z = 13.59 .. 20.56 m!)
# Combining Jade-Green (绿), Imperial Yellow (黄), and Sapphire Blue (青) circular glazed eaves!
Z3A = Z2C               # 13.59
Z3B = Z3A + 2.45        # 16.04
Z3C = Z3B + 2.30        # 18.34
Z3D = Z3A + 6.97        # 20.56
for z0, z1, r0, r1, r_eave, b_rf in [
    (Z3A + 0.38, Z3B, 2.08, 1.98, 3.25, b_grn),
    (Z3B + 0.35, Z3C, 1.82, 1.72, 2.90, b_yel),
    (Z3C + 0.35, Z3D, 1.56, 1.44, 2.55, b_blu),
]:
    b_tbdy.cyl(TX, TY, z0, z1, r0, r1, segs=18)
    add_niche_ring(TX, TY, 0.5*(z0 + z1) - 0.05, 0.5*(r0 + r1), sides=8, rot_z=0.0, n_per_face=1, nw=0.40, nh=0.88)
    add_poly_eave(TX, TY, z1 + 0.48, z1 - 0.14, r1 - 0.08, r_eave, sides=18, b_roof=b_rf, b_ridge=None, lift=0.22, thick=0.12)

# Conical top imperial-yellow glazed umbrella cap closing into the gilded finial!
add_poly_eave(TX, TY, Z3D + 1.05, Z3D + 0.32, 0.35, 1.85, sides=18, b_roof=b_yel, b_ridge=None, lift=0.14, thick=0.10)

# 5) GILDED BRONZE INVERTED-BELL & BROCADE-VASE FINIAL (铜包金覆钟锦罐式塔刹, H = 3.07 m -> Z = 20.56 .. 23.63 m!)
ZF = Z3D + 0.55  # 21.11 .. 23.65 (total pagoda height 23.65 m ≈ 23.55 m!)
b_gold.cyl(TX, TY, ZF - 0.15, ZF + 0.25, 0.85, 0.62, segs=14)         # Lotus base (仰莲座)
b_gold.cyl(TX, TY, ZF + 0.25, ZF + 0.88, 0.72, 0.36, segs=14)         # Inverted bell (覆钟)
b_gold.sphere(TX, TY, ZF + 1.18, 0.44, 0.44, 0.38, sub=2)             # Brocade vase (锦罐)
for k in range(5):
    rz = ZF + 1.52 + k * 0.16
    rr = 0.30 - k * 0.038
    b_gold.cyl(TX, TY, rz, rz + 0.08, rr, rr * 0.92, segs=12)         # Xianglun rings (相轮)
b_gold.cyl(TX, TY, ZF + 2.30, ZF + 2.85, 0.10, 0.025, segs=10)        # Spire shaft
b_gold.sphere(TX, TY, ZF + 2.75, 0.16, 0.16, 0.22, sub=1)             # Flaming jewel (鎏金宝珠)

# ==============================================================================
# 3. HELPER: CURVED IMPERIAL XIESHAN ROOF & PLAQUE BUILDER
# ==============================================================================
def build_curved_roof(xc, yc, hx, hy, rx, z_eave, z_ridge, b_rf, b_rg, lift=0.45, orient_y=False, trim_batch=None):
    """Build sweeping curved Qing xieshan roof. If orient_y=True, main ridge runs N-S (along Y)."""
    def rz(lx, ly):
        ax, ay = (abs(ly), abs(lx)) if orient_y else (abs(lx), abs(ly))
        hx_e, hy_e = (hy, hx) if orient_y else (hx, hy)
        ux = max(0.0, (ax - rx) / max(0.1, hx_e - rx))
        uy = ay / max(0.1, hy_e)
        u = min(1.0, max(ux, uy))
        z = z_eave + (z_ridge - z_eave) * ((1.0 - u) ** 1.38)
        cx = max(0.0, (ax - (hx_e - 2.2)) / 2.2)
        cy = max(0.0, (ay - (hy_e - 2.2)) / 2.2)
        return z + lift * (cx * cy) ** 1.6

    NX, NY = 16, 12
    xs = [-hx + 2.0*hx*(i/NX) for i in range(NX+1)]
    ys = [-hy + 2.0*hy*(j/NY) for j in range(NY+1)]
    tv, bv = {}, {}
    for i, lx in enumerate(xs):
        for j, ly in enumerate(ys):
            z = rz(lx, ly)
            tv[(i,j)] = b_rf.bm.verts.new((xc+lx, yc+ly, z))
            bv[(i,j)] = b_rf.bm.verts.new((xc+lx, yc+ly, z-0.15))
    for i in range(NX):
        for j in range(NY):
            b_rf.bm.faces.new((tv[(i,j)], tv[(i+1,j)], tv[(i+1,j+1)], tv[(i,j+1)]))
            b_rf.bm.faces.new((bv[(i,j)], bv[(i,j+1)], bv[(i+1,j+1)], bv[(i+1,j)]))
    for i in range(NX):
        b_rf.bm.faces.new((bv[(i,0)], bv[(i+1,0)], tv[(i+1,0)], tv[(i,0)]))
        b_rf.bm.faces.new((bv[(i,NY)], tv[(i,NY)], tv[(i+1,NY)], bv[(i+1,NY)]))
    for j in range(NY):
        b_rf.bm.faces.new((bv[(0,j)], tv[(0,j)], tv[(0,j+1)], bv[(0,j+1)]))
        b_rf.bm.faces.new((bv[(NX,j)], bv[(NX,j+1)], tv[(NX,j+1)], tv[(NX,j)]))
    if not orient_y:
        b_rg.box(xc-rx, xc+rx, yc-0.16, yc+0.16, z_ridge-0.06, z_ridge+0.40)
        for sx in (-1.0, 1.0):
            b_rg.box(xc+sx*rx-0.18, xc+sx*rx+0.18, yc-0.18, yc+0.18, z_ridge+0.18, z_ridge+0.92)
            for sy in (-1.0, 1.0):
                hpts = [(xc+sx*(rx+(hx-rx)*(k/6.0)), yc+sy*(hy*(k/6.0)), rz(sx*(rx+(hx-rx)*(k/6.0)), sy*(hy*(k/6.0)))+0.11) for k in range(7)]
                for k in range(6): b_rg.line_taper(hpts[k], hpts[k+1], 0.11, 0.085, segs=5)
        if trim_batch is not None:
            trim_batch.box(xc-hx+0.1, xc+hx-0.1, yc-hy-0.05, yc-hy+0.28, z_eave-0.06, z_eave+0.18)
            trim_batch.box(xc-hx+0.1, xc+hx-0.1, yc+hy-0.28, yc+hy+0.05, z_eave-0.06, z_eave+0.18)
    else:
        b_rg.box(xc-0.16, xc+0.16, yc-rx, yc+rx, z_ridge-0.06, z_ridge+0.40)
        for sy in (-1.0, 1.0):
            b_rg.box(xc-0.18, xc+0.18, yc+sy*rx-0.18, yc+sy*rx+0.18, z_ridge+0.18, z_ridge+0.92)
            for sx in (-1.0, 1.0):
                hpts = [(xc+sx*(hx*(k/6.0)), yc+sy*(rx+(hy-rx)*(k/6.0)), rz(sx*(hx*(k/6.0)), sy*(rx+(hy-rx)*(k/6.0)))+0.11) for k in range(7)]
                for k in range(6): b_rg.line_taper(hpts[k], hpts[k+1], 0.11, 0.085, segs=5)
        if trim_batch is not None:
            trim_batch.box(xc-hx-0.05, xc-hx+0.28, yc-hy+0.1, yc+hy-0.1, z_eave-0.06, z_eave+0.18)
            trim_batch.box(xc+hx-0.28, xc+hx+0.05, yc-hy+0.1, yc+hy-0.1, z_eave-0.06, z_eave+0.18)

def add_plaque(name, col, mat_img, pos, rot_z_deg, tilt_deg, pw, ph, pd=0.10):
    rot_m = Matrix.Translation(pos) @ Matrix.Rotation(math.radians(rot_z_deg), 4, 'Z') @ Matrix.Rotation(math.radians(tilt_deg), 4, 'X')
    bm_f = bmesh.new()
    bmesh.ops.create_cube(bm_f, size=1.0, matrix=rot_m @ Matrix.Diagonal((pw+0.16, pd, ph+0.16, 1.0)))
    mf = bpy.data.meshes.new(name + "_框"); bm_f.to_mesh(mf); bm_f.free()
    of = bpy.data.objects.new(name + "_框", mf); col.objects.link(of); of.data.materials.append(MAT_GOLD)
    bm_p = bmesh.new(); uv_l = bm_p.loops.layers.uv.verify()
    yf = -pd*0.5 - 0.015
    corners = [(-pw*0.5, yf, -ph*0.5, 0, 0), (pw*0.5, yf, -ph*0.5, 1, 0), (pw*0.5, yf, ph*0.5, 1, 1), (-pw*0.5, yf, ph*0.5, 0, 1)]
    vs = [bm_p.verts.new(rot_m @ Vector((x,y,z))) for (x,y,z,_,_) in corners]
    f = bm_p.faces.new(vs)
    for lp, (_,_,_,u,v) in zip(f.loops, corners): lp[uv_l].uv = (u,v)
    mp = bpy.data.meshes.new(name + "_面"); bm_p.to_mesh(mp); bm_p.free()
    op = bpy.data.objects.new(name + "_面", mp); col.objects.link(op); op.data.materials.append(mat_img)

# ==============================================================================
# 4. BUILD 02: WEST ENTRY CITY-GATE "PUXIANGJIE" (普香界城关山门, X=-31.0, Y=-5.0, facing West!)
# ==============================================================================
GX, GY = -31.0, -5.0
# Stepped blue-brick & vermilion arched city-pass masonry base (H = 4.5 m, W_y = 11.4 m, D_x = 5.6 m)
b_mar.box(GX-3.2, GX+3.2, GY-6.0, GY+6.0, -0.35, 0.55)
# Left & right solid city-gate piers leaving arched pass Y in [GY-1.85, GY+1.85]
b_rwal.box(GX-2.8, GX+2.8, GY-5.7, GY-1.85, 0.55, 4.55)
b_rwal.box(GX-2.8, GX+2.8, GY+1.85, GY+5.7, 0.55, 4.55)
b_rwal.box(GX-2.8, GX+2.8, GY-1.85, GY+1.85, 3.25, 4.55)
# Stone arch spandrel & half-open vermilion temple doors
b_mar.box(GX-2.92, GX-2.76, GY-2.05, GY+2.05, 3.10, 3.38)
b_mar.box(GX-2.92, GX-2.76, GY-2.05, GY-1.82, 0.55, 3.15)
b_mar.box(GX-2.92, GX-2.76, GY+1.82, GY+2.05, 0.55, 3.15)
b_wood.box(GX-0.2, GX+0.0, GY-1.82, GY-0.95, 0.20, 3.10)
b_wood.box(GX-0.2, GX+0.0, GY+0.95, GY+1.82, 0.20, 3.10)
# Battlement crenellations (垛口) atop city-gate terrace
b_brk.box(GX-2.95, GX+2.95, GY-5.85, GY+5.85, 4.50, 4.85)
for my in (-5.2, -3.6, -2.0, -0.4, 1.2, 2.8, 4.4):
    b_brk.box(GX-2.95, GX-2.60, GY+my, GY+my+0.95, 4.85, 5.45)
# 3-bay Imperial City-Gate Watch Pavilion (城楼) atop the city-pass terrace!
gys = [GY + dy for dy in (-3.8, -1.35, 1.35, 3.8)]
for y in gys:
    b_col.cyl(GX-1.7, y, 4.85, 8.15, 0.16, 0.14, segs=8)
    b_col.cyl(GX+1.7, y, 4.85, 8.15, 0.16, 0.14, segs=8)
b_rwal.box(GX-1.7, GX+1.7, gys[0]-0.18, gys[0]+0.18, 4.85, 8.15)
b_rwal.box(GX-1.7, GX+1.7, gys[-1]-0.18, gys[-1]+0.18, 4.85, 8.15)
b_wood.box(GX-1.65, GX-1.50, gys[0]+0.15, gys[-1]-0.15, 4.85, 8.05)
b_pap.box(GX-1.68, GX-1.64, gys[0]+0.35, gys[-1]-0.35, 5.65, 7.65)
b_xzg.box(GX-1.9, GX+1.9, gys[0]-0.2, gys[-1]+0.2, 7.75, 8.18)
b_xzb.box(GX-2.1, GX+2.1, gys[0]-0.3, gys[-1]+0.3, 8.18, 8.52)
build_curved_roof(GX, GY, 3.35, 5.45, 2.4, 8.48, 11.25, b_yel, b_yrdg, lift=0.42, orient_y=True)
# Imperial plaque 「界香普」 mounted cleanly on the West city-gate facade above the arch (visible from SW Hero!)
add_plaque("普香界_御书石匾", COL_GATE, MAT_PLQ_PXJ, (GX - 2.98, GY, 3.92), rot_z_deg=-90.0, tilt_deg=-6.0, pw=2.55, ph=0.96)

# ==============================================================================
# 5. BUILD 03: EAST MAIN TEMPLE COMPOUND — "GONGZI DIAN" (工字殿: 法慧寺大殿 + 穿廊 + 光明性海后殿) + 南倒座楼!
# ==============================================================================
# 1) Main Hall "Fahuisi Dadian" (法慧寺大殿, 5 bays, X=+13.5, Y=+4.0, facing South!)
MX, MY, MPH, MCH = 13.5, 4.0, 1.25, 4.85
b_mar.box(MX-12.4, MX+12.4, MY-6.8, MY+5.8, -0.35, MPH)
for k in range(5):
    b_mar.box(MX-2.6, MX+2.6, MY-6.8-(k+1)*0.34, MY-6.8-k*0.34, -0.05, MPH*(1.0 - k/5.0))
mxs = [MX + dx for dx in (-9.8, -6.1, -2.4, 2.4, 6.1, 9.8)]
for x in mxs:
    b_col.cyl(x, MY-4.6, MPH, MPH+MCH, 0.22, 0.20, segs=10)
    b_col.cyl(x, MY+4.4, MPH, MPH+MCH, 0.22, 0.20, segs=10)
b_rwal.box(mxs[0]-0.24, mxs[0]+0.24, MY-3.3, MY+4.4, MPH, MPH+MCH+0.25)
b_rwal.box(mxs[-1]-0.24, mxs[-1]+0.24, MY-3.3, MY+4.4, MPH, MPH+MCH+0.25)
b_rwal.box(mxs[0], mxs[-1], MY+4.2, MY+4.6, MPH, MPH+MCH+0.25)
for k in range(5):
    xa, xb = mxs[k]+0.16, mxs[k+1]-0.16
    is_c = (1 <= k <= 3)
    zb = MPH if is_c else (MPH + 1.15)
    if not is_c: b_rwal.box(xa, xb, MY-3.45, MY-3.15, MPH, zb)
    b_wood.box(xa, xb, MY-3.38, MY-3.22, MPH+MCH-0.46, MPH+MCH+0.18)
    b_pap.box(xa+0.08, xb-0.08, MY-3.22, MY-3.18, zb+0.08, MPH+MCH-0.48)
    for m in range(5):
        xm = xa + (xb - xa)*(m/4.0)
        b_wood.box(xm-0.045, xm+0.045, MY-3.36, MY-3.24, zb, MPH+MCH-0.46)
b_xzg.box(mxs[0]-0.2, mxs[-1]+0.2, MY-4.8, MY+4.6, MPH+MCH-0.48, MPH+MCH)
b_xzb.box(mxs[0]-0.4, mxs[-1]+0.4, MY-5.0, MY+4.8, MPH+MCH, MPH+MCH+0.48)
build_curved_roof(MX, MY, 12.2, 6.7, 6.2, MPH+MCH+0.42, MPH+MCH+4.45, b_yel, b_yrdg, lift=0.52)

# Bronze temple incense burner (铜鼎香炉) on the central axis before Fahuisi Dadian!
b_mar.box(MX-1.15, MX+1.15, MY-10.2, MY-7.9, 0.0, 0.55)
b_gold.cyl(MX, MY-9.05, 0.55, 1.35, 0.55, 0.72, segs=12)
b_gold.cyl(MX, MY-9.05, 1.35, 1.95, 0.68, 0.35, segs=12)
b_gold.sphere(MX, MY-9.05, 2.02, 0.22, 0.22, 0.22, sub=1)

# 2) Central Connecting Gallery (工字殿穿廊, Y in [9.5, 14.5])
b_mar.box(MX-3.2, MX+3.2, 9.4, 14.6, -0.30, MPH - 0.15)
for px in (MX-2.4, MX+2.4):
    for py in (10.2, 12.0, 13.8):
        b_col.cyl(px, py, MPH-0.15, MPH+3.85, 0.16, 0.15, segs=8)
b_xzg.box(MX-2.6, MX+2.6, 9.6, 14.4, MPH+3.45, MPH+3.88)
pts_cl = [(MX + (-1+2*k/8.0)*3.3, MPH+3.82+1.25*(math.cos((-1+2*k/8.0)*math.pi*0.5)**1.25)) for k in range(9)]
b_yel.quad_prism_y(pts_cl + [(MX+3.3, MPH+3.68),(MX-3.3, MPH+3.68)], 9.2, 14.8)
b_yrdg.box(MX-0.12, MX+0.12, 9.2, 14.8, MPH+5.02, MPH+5.25)

# 3) Rear Hall "Guangming Xinghai" (光明性海后殿, 5 bays, X=+13.5, Y=+19.8, completing the 工字殿!)
RY = 19.8; RPH = 1.15; RCH = 4.60
b_mar.box(MX-12.0, MX+12.0, RY-5.4, RY+5.4, -0.35, RPH)
for x in mxs:
    b_col.cyl(x, RY-4.2, RPH, RPH+RCH, 0.20, 0.18, segs=8)
    b_col.cyl(x, RY+4.2, RPH, RPH+RCH, 0.20, 0.18, segs=8)
b_rwal.box(mxs[0]-0.24, mxs[0]+0.24, RY-4.2, RY+4.2, RPH, RPH+RCH+0.20)
b_rwal.box(mxs[-1]-0.24, mxs[-1]+0.24, RY-4.2, RY+4.2, RPH, RPH+RCH+0.20)
b_rwal.box(mxs[0], mxs[-1], RY+4.0, RY+4.4, RPH, RPH+RCH+0.20)
b_wood.box(mxs[0]+0.2, mxs[-1]-0.2, RY-3.4, RY-3.2, RPH, RPH+RCH)
b_pap.box(mxs[0]+0.3, mxs[-1]-0.3, RY-3.22, RY-3.18, RPH+1.0, RPH+RCH-0.45)
b_xzg.box(mxs[0]-0.2, mxs[-1]+0.2, RY-4.4, RY+4.4, RPH+RCH-0.45, RPH+RCH)
b_xzb.box(mxs[0]-0.4, mxs[-1]+0.4, RY-4.6, RY+4.6, RPH+RCH, RPH+RCH+0.44)
build_curved_roof(MX, RY, 11.8, 6.2, 5.8, RPH+RCH+0.38, RPH+RCH+4.15, b_yel, b_yrdg, lift=0.48)

# 4) South 5-Bay Inverted Building "Fuyou Daqian" (南倒座楼五间, X=+13.5, Y=-18.5, facing North into courtyard, visible from SW Hero!)
SY = -18.5; SPH = 0.85
b_mar.box(MX-11.2, MX+11.2, SY-4.5, SY+4.5, -0.35, SPH)
sxs = [MX + dx for dx in (-9.2, -5.6, -2.0, 2.0, 5.6, 9.2)]
for st, (z0, z1) in enumerate([(SPH, SPH+3.55), (SPH+3.55, SPH+6.55)]):
    for x in sxs:
        b_col.cyl(x, SY-3.4, z0, z1, 0.17, 0.15, segs=8)
        b_col.cyl(x, SY+3.4, z0, z1, 0.17, 0.15, segs=8)
    b_rwal.box(sxs[0]-0.22, sxs[0]+0.22, SY-3.4, SY+3.4, z0, z1)
    b_rwal.box(sxs[-1]-0.22, sxs[-1]+0.22, SY-3.4, SY+3.4, z0, z1)
    b_rwal.box(sxs[0], sxs[-1], SY-3.6, SY-3.2, z0, z1)
    # South rear facade framed temple windows (so SW hero view isn't a blank red wall!)
    for k in range(5):
        xa, xb = sxs[k]+0.45, sxs[k+1]-0.45
        b_wood.box(xa, xb, SY-3.68, SY-3.52, z0+1.15, z1-0.65)
        b_pap.box(xa+0.12, xb-0.12, SY-3.70, SY-3.64, z0+1.25, z1-0.75)
    b_wood.box(sxs[0]+0.15, sxs[-1]-0.15, SY+3.2, SY+3.4, z0, z1)
    b_pap.box(sxs[0]+0.3, sxs[-1]-0.3, SY+3.36, SY+3.40, z0+0.9, z1-0.4)
    b_xzg.box(sxs[0]-0.2, sxs[-1]+0.2, SY-3.6, SY+3.6, z1-0.38, z1+0.08)
build_curved_roof(MX, SY, 11.2, 5.0, 5.6, SPH+3.30, SPH+4.30, b_gtil, b_grdg, lift=0.28, trim_batch=b_grn)
build_curved_roof(MX, SY, 11.6, 5.4, 5.8, SPH+6.60, SPH+9.75, b_gtil, b_grdg, lift=0.45, trim_batch=b_grn)
# Imperial plaque 「千大佑福」 on the South hall facing courtyard (and South entry vista!)
add_plaque("福佑大千_匾额", COL_HALL, MAT_PLQ_FYDQ, (MX, SY - 3.78, SPH + 3.05), rot_z_deg=0.0, tilt_deg=-8.0, pw=2.65, ph=0.92)

# 5) East & West Side Cloisters (东西配庑 / 延楼 framing the main temple courtyard)
for wx, face_dir in [(MX - 14.5, 1), (MX + 14.5, -1)]:
    b_mar.box(wx-2.6, wx+2.6, -11.5, 14.5, -0.30, 0.72)
    for py in (-10.5, -6.3, -2.1, 2.1, 6.3, 10.5, 13.8):
        b_col.cyl(wx-1.9, py, 0.72, 3.85, 0.14, 0.13, segs=8)
        b_col.cyl(wx+1.9, py, 0.72, 3.85, 0.14, 0.13, segs=8)
    bk_x = wx - 1.9*face_dir
    fr_x = wx + 1.4*face_dir
    b_rwal.box(bk_x-0.2, bk_x+0.2, -10.6, 13.9, 0.72, 3.95)
    b_wood.box(fr_x-0.1, fr_x+0.1, -10.5, 13.8, 0.72, 3.85)
    b_pap.box(fr_x-0.12, fr_x+0.12, -10.2, 13.5, 1.45, 3.45)
    b_xzg.box(wx-2.0, wx+2.0, -10.7, 14.0, 3.55, 3.92)
    pts_w = [(wx + (-1+2*k/8.0)*2.85, 3.88+1.25*(math.cos((-1+2*k/8.0)*math.pi*0.5)**1.25)) for k in range(9)]
    b_gtil.quad_prism_y(pts_w + [(wx+2.85, 3.74),(wx-2.85, 3.74)], -11.2, 14.5)
    b_grdg.box(wx-0.10, wx+0.10, -11.2, 14.5, 5.08, 5.28)

# ==============================================================================
# 6. BUILD 04: BOUNDED 78 m x 66 m HILLSLOPE TERRACE, RED WALLS & AUTUMN TREES!
# ==============================================================================
DX, DY = 39.0, 33.0
# Bounded brick courtyard plinth + subtle outer hillslope green border
b_slp.box(-DX, DX, -DY, DY, -0.52, -0.04)
b_pave.box(-32.0, 33.0, -26.5, 27.5, -0.06, 0.02)
# Central blue-stone imperial approach paths: West Puxiangjie Gate -> Pagoda Court -> East Temple Court!
b_road.box(-DX, -14.0, -7.2, -2.8, -0.02, 0.05)
b_road.box(-16.2, -11.8, -5.0, 2.5, -0.02, 0.05)
b_road.box(-14.0, 13.5, -10.5, -6.5, -0.02, 0.05)
b_road.box(11.3, 15.7, -14.5, -2.5, -0.02, 0.05)
# Stone diorama curb
b_mar.box(-DX-0.4, DX+0.4, -DY-0.4, -DY, -0.55, 0.06)
b_mar.box(-DX-0.4, DX+0.4,  DY, DY+0.4,  -0.55, 0.06)
b_mar.box(-DX-0.4, -DX,    -DY, DY,      -0.55, 0.06)
b_mar.box( DX, DX+0.4,     -DY, DY,      -0.55, 0.06)

# Four-sided Imperial Vermilion Temple Walls with Yellow Glazed Tile Copings!
WH = 3.55
def add_red_wall_x(x0, x1, yc):
    b_mar.box(x0, x1, yc-0.36, yc+0.36, 0.0, 0.52)
    b_rwal.box(x0, x1, yc-0.28, yc+0.28, 0.52, WH)
    b_yel.quad_prism_x([(yc-0.56, WH),(yc+0.56, WH),(yc+0.10, WH+0.48),(yc-0.10, WH+0.48)], x0-0.1, x1+0.1)
    b_yrdg.box(x0-0.12, x1+0.12, yc-0.10, yc+0.10, WH+0.44, WH+0.60)

def add_red_wall_y(xc, y0, y1):
    b_mar.box(xc-0.36, xc+0.36, y0, y1, 0.0, 0.52)
    b_rwal.box(xc-0.28, xc+0.28, y0, y1, 0.52, WH)
    b_yel.quad_prism_y([(xc-0.56, WH),(xc+0.56, WH),(xc+0.10, WH+0.48),(xc-0.10, WH+0.48)], y0-0.1, y1+0.1)
    b_yrdg.box(xc-0.10, xc+0.10, y0-0.12, y1+0.12, WH+0.44, WH+0.60)

# Perimeter walls connecting seamlessly to West Puxiangjie City-Gate (GX=-31.0, GY=-5.0, Y in [-11.0, +1.0])
add_red_wall_x(-31.0, 33.0, -26.5)
add_red_wall_x(-31.0, 33.0,  27.5)
add_red_wall_y( 33.0, -26.5, 27.5)
add_red_wall_y(-31.0, -26.5, -10.8)
add_red_wall_y(-31.0,   0.8,  27.5)
# Inner dividing red wall between West Pagoda Court & East Main Temple (with arched doorway at Y in [-10.5, -6.5])
add_red_wall_y(-2.8, -26.5, -10.6)
add_red_wall_y(-2.8,  -6.4,  27.5)
b_rwal.box(-3.1, -2.5, -10.6, -6.4, 2.75, WH)

# Sculpted Hillslope Accent Rocks, Ancient Pines, Cypresses, Golden Ginkgos & Crimson Maples!
rng = random.Random(175101)
for rx, ry, sx, sy, sz in [
    (-24.5, 16.5, 3.6, 2.8, 3.4), (-16.0, 21.0, 4.0, 3.0, 3.8), (-7.5, 19.5, 3.2, 2.6, 3.2),
    (-24.5,-19.5, 3.0, 2.4, 2.8), ( 26.5, 22.5, 3.2, 2.5, 3.0),
]:
    b_rock.organic_blob(rx, ry, sz*0.38, sx, sy, sz*0.54, rng, sub=2, jagged=0.30)

def add_pine(x, y, z0, sc=1.0):
    lx, ly = rng.uniform(-0.35,0.35)*sc, rng.uniform(-0.35,0.35)*sc
    p0 = (x, y, max(-0.35, z0-0.12)); p1 = (x+lx*0.4, y+ly*0.4, z0+2.5*sc)
    p2 = (x+lx*0.9, y+ly*0.8, z0+5.2*sc); p3 = (x+lx*0.6, y+ly*0.6, z0+7.2*sc)
    b_bark.line_taper(p0, p1, 0.30*sc, 0.22*sc, segs=6)
    b_bark.line_taper(p1, p2, 0.22*sc, 0.14*sc, segs=6)
    b_bark.line_taper(p2, p3, 0.14*sc, 0.07*sc, segs=5)
    for k in range(4):
        ang = 2.0*math.pi*k/4.0 + rng.uniform(-0.35,0.35)
        bx = p2[0]+math.cos(ang)*2.1*sc; by = p2[1]+math.sin(ang)*2.1*sc; bz = z0+(4.5+0.60*k)*sc
        b_bark.line_taper((p2[0], p2[1], bz-0.5*sc), (bx, by, bz), 0.09*sc, 0.04*sc, segs=5)
        b_pine.organic_blob(bx, by, bz+0.2*sc, 2.0*sc, 1.9*sc, 0.58*sc, rng, sub=2, jagged=0.16)
    b_pine.organic_blob(p3[0], p3[1], p3[2]+0.3*sc, 2.1*sc, 2.0*sc, 0.64*sc, rng, sub=2, jagged=0.16)

def add_cypress(x, y, sc=1.0):
    b_bark.cyl(x, y, -0.1, 2.0*sc, 0.22*sc, 0.15*sc, segs=6)
    for k in range(5):
        t = k / 4.0
        b_cyp.organic_blob(x, y, (1.8 + 5.6*t)*sc, (1.55 - 1.15*t)*sc, (1.55 - 1.15*t)*sc, 1.25*sc, rng, sub=1, jagged=0.14)

def add_ginkgo(x, y, sc=1.0):
    b_bark.line_taper((x, y, -0.12), (x, y, 3.4*sc), 0.32*sc, 0.22*sc, segs=6)
    for k in range(5):
        ang = 2.0*math.pi*k/5.0 + rng.uniform(-0.3,0.3)
        gx = x+math.cos(ang)*2.2*sc; gy = y+math.sin(ang)*2.2*sc; gz = (4.4 + 0.72*k)*sc
        b_bark.line_taper((x, y, 3.0*sc), (gx, gy, gz), 0.11*sc, 0.04*sc, segs=5)
        b_gink.organic_blob(gx, gy, gz+0.3*sc, 2.05*sc, 1.95*sc, 1.25*sc, rng, sub=2, jagged=0.18)
    b_gink.organic_blob(x, y, 7.6*sc, 2.35*sc, 2.25*sc, 1.45*sc, rng, sub=2, jagged=0.18)

def add_maple(x, y, sc=1.0):
    b_bark.line_taper((x, y, -0.1), (x, y, 2.4*sc), 0.20*sc, 0.13*sc, segs=6)
    for k in range(4):
        ang = 2.0*math.pi*k/4.0 + rng.uniform(-0.35,0.35)
        mx = x+math.cos(ang)*1.7*sc; my = y+math.sin(ang)*1.7*sc; mz = (3.0 + 0.55*k)*sc
        b_bark.line_taper((x, y, 2.1*sc), (mx, my, mz), 0.08*sc, 0.03*sc, segs=5)
        b_mapl.organic_blob(mx, my, mz+0.2*sc, 1.55*sc, 1.48*sc, 0.85*sc, rng, sub=2, jagged=0.18)
    b_mapl.organic_blob(x, y, 5.1*sc, 1.75*sc, 1.65*sc, 0.95*sc, rng, sub=2, jagged=0.18)

# Ancient pines & cypresses framing the Pagoda Court & East Temple!
for px, py, ps in [
    (-24.5, 11.5, 1.25), (-8.0, 16.5, 1.22), (-23.5, -16.5, 1.15),
    ( 35.5, 22.0, 1.15), (-35.5, 18.0, 1.18), ( 35.5, -20.0, 1.12),
]:
    add_pine(px, py, 0.0, ps)
for cx, cy, cs in [
    (-22.5,  1.5, 1.10), (-6.5,  6.5, 1.15), ( 4.5, -7.5, 1.05), ( 22.5, -7.5, 1.05),
    (  3.5, 13.5, 1.08), (23.5, 13.5, 1.08),
]:
    add_cypress(cx, cy, cs)
# Golden autumn ginkgos & crimson maples lighting up the pagoda & temple courtyards!
for gx, gy, gs in [(-8.0, -16.5, 1.12), (24.5, -21.5, 1.05), (-21.0, 21.5, 1.10)]:
    add_ginkgo(gx, gy, gs)
for mx, my, ms in [(-18.5, -19.5, 1.00), ( 2.5, -21.5, 0.98), ( 28.5, 21.5, 1.02)]:
    add_maple(mx, my, ms)

for b in (b_mar, b_rwal, b_col, b_wood, b_pap, b_brk, b_xzg, b_xzb, b_gold,
          b_yel, b_yrdg, b_emr, b_grn, b_blu, b_pur, b_tbdy, b_ndrk,
          b_gtil, b_grdg, b_pave, b_road, b_slp, b_rock, b_bark, b_pine, b_cyp, b_gink, b_mapl):
    b.finalize()

# ==============================================================================
# 7. HERO DISTANT CONTEXT (EXCLUDED FROM GLB!) & 15.5-DEG GOLDEN AUTUMN SKY
# ==============================================================================
MAT_HERO_GND  = solid_mat("远景长春园大地",   (0.100, 0.118, 0.070), rough=0.95)
MAT_HERO_HILL = solid_mat("远景西山黛青远岫", (0.080, 0.102, 0.112), rough=0.94)
b_hg = Batch("远景大地", COL_HERO, MAT_HERO_GND)
b_hg.box(-480.0, 480.0, -480.0, 480.0, -0.72, -0.53)
b_hg.finalize()

b_hh = Batch("远景西山丘陵", COL_HERO, MAT_HERO_HILL, smooth=True)
grid = []
for ix in range(17):
    tx = -1.0 + 2.0*(ix/16.0); row = []
    for iy in range(13):
        ty = iy/12.0; hx = tx*360.0; hy = 95.0 + ty*240.0
        h = -0.53 + (math.sin(ty*math.pi)**1.8)*(28.0 + 14.0*math.cos(tx*2.3+0.5) + 7.0*math.sin(tx*5.1))
        row.append(b_hh.bm.verts.new((hx, hy, h)))
    grid.append(row)
for ix in range(16):
    for iy in range(12):
        b_hh.bm.faces.new((grid[ix][iy], grid[ix+1][iy], grid[ix+1][iy+1], grid[ix][iy+1]))
b_hh.finalize()

world = bpy.data.worlds.new("长春园法慧寺金秋晴空")
scene.world = world
wnt = world.node_tree
wnt.nodes.clear()
w_out = wnt.nodes.new("ShaderNodeOutputWorld")
w_bg  = wnt.nodes.new("ShaderNodeBackground")
w_sky = wnt.nodes.new("ShaderNodeTexSky")
w_sky.sky_type = 'MULTIPLE_SCATTERING'
w_sky.sun_disc = True
w_sky.sun_elevation = math.radians(15.5)
w_sky.sun_rotation  = math.radians(-130.0)
w_sky.air_density = 1.65
if hasattr(w_sky, "aerosol_density"): w_sky.aerosol_density = 2.60
w_sky.ozone_density = 1.5
w_bg.inputs["Strength"].default_value = 0.88
wnt.links.new(w_sky.outputs["Color"], w_bg.inputs["Color"])
wnt.links.new(w_bg.outputs["Background"], w_out.inputs["Surface"])

# ==============================================================================
# 8. CAMERAS, SAVE BLEND, EXPORT FULL-ENV GLB & RENDER 4 OPTIX VIEWS
# ==============================================================================
def set_cam(name, loc, target, ctype='PERSP', lens=35.0, ortho_scale=92.0):
    cd = bpy.data.cameras.new(name)
    cd.type = ctype
    if ctype == 'PERSP': cd.lens = lens
    else: cd.ortho_scale = ortho_scale
    cd.clip_end = 1200.0
    co = bpy.data.objects.new(name, cd)
    co.location = Vector(loc)
    co.rotation_euler = (Vector(target) - co.location).to_track_quat('-Z', 'Y').to_euler()
    COL_CAM.objects.link(co)
    return co

# Iconic Southwest Hero framing: West Puxiangjie City-Gate (「界香普」) + soaring 23.55 m 5-Color Duobao Glazed Pagoda + East Fahuisi Gongzi Hall & South 2F Hall!
cam_hero    = set_cam("Cam_Hero_法慧寺多宝琉璃塔", (-58.0, -56.0, 22.0), (-2.0,  2.0, 7.5), 'PERSP', lens=36.0)
cam_front   = set_cam("Cam_正南立面",              (  0.0,-130.0, 11.0), ( 0.0,  0.0, 11.0), 'ORTHO', ortho_scale=94.0)
cam_side    = set_cam("Cam_正西立面_普香界与塔",    (-130.0,  0.0, 11.0), ( 0.0,  0.0, 11.0), 'ORTHO', ortho_scale=84.0)
cam_oblique = set_cam("Cam_西南斜俯视",            (-74.0, -72.0, 62.0), ( 0.0,  0.0, 6.0),  'ORTHO', ortho_scale=106.0)

blend_out = os.path.join(HERE, "长春园法慧寺_全环境_v01.blend")
bpy.ops.wm.save_as_mainfile(filepath=blend_out)
print("Saved Fahuisi v0.1 blend:", blend_out)

bpy.ops.object.select_all(action='DESELECT')
total_tris = 0
for cname in [COL_TOWER.name, COL_GATE.name, COL_HALL.name, COL_ENV.name]:
    c = bpy.data.collections[cname]
    for o in c.objects:
        if o.type == 'MESH':
            o.select_set(True)
            total_tris += sum(len(p.vertices) - 2 for p in o.data.polygons)

glb_out = os.path.join(HERE, "fahuisi.glb")
bpy.ops.export_scene.gltf(
    filepath=glb_out,
    export_format='GLB',
    use_selection=True,
    export_yup=True,
    export_apply=True,
    export_draco_mesh_compression_enable=False,
    export_materials='EXPORT',
    export_image_format='JPEG',
    export_image_quality=88,
)
print(f"Exported FULL ENV GLB: {glb_out} | Size: {os.path.getsize(glb_out)/(1024*1024):.2f} MB | Triangles: {total_tris:,}")

raw_dir = os.environ.get("FAHUISI_V01_RAW", os.path.join(HERE, "renders_raw"))
os.makedirs(raw_dir, exist_ok=True)
scene.render.image_settings.file_format = 'PNG'

def set_hero_vis(v):
    COL_HERO.hide_render = not v
    for o in COL_HERO.objects: o.hide_render = not v

set_hero_vis(True)
scene.render.film_transparent = False
scene.render.image_settings.color_mode = 'RGB'
scene.render.resolution_x = 2940
scene.render.resolution_y = 1912
scene.view_settings.exposure = -2.65
scene.cycles.samples = 96
scene.camera = cam_hero
scene.render.filepath = os.path.join(raw_dir, "hero.png")
bpy.ops.render.render(write_still=True)
print("Rendered Fahuisi v0.1 hero.png (2940x1912)")

set_hero_vis(False)
scene.render.film_transparent = True
scene.render.image_settings.color_mode = 'RGBA'
scene.render.resolution_x = 1920
scene.render.resolution_y = 1200
scene.view_settings.exposure = -2.45
scene.cycles.samples = 64
for name, cam in [("front", cam_front), ("side", cam_side), ("oblique", cam_oblique)]:
    scene.camera = cam
    scene.render.filepath = os.path.join(raw_dir, f"{name}.png")
    bpy.ops.render.render(write_still=True)
    print(f"Rendered Fahuisi v0.1 {name}.png (1920x1200)")
print("FAHUISI V01 COMPLETE!")
