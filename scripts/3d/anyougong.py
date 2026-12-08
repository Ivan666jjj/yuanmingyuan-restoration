"""
圆明园「安佑宫」v0.1 全环境一体化参数化建模、GLB 导出与四视角渲染脚本
Strictly grounded in Yangshi Lei archives (《安佑宫图样》《安佑宫供器尺寸及殿底样》) +
《钦定日下旧闻考》 + surviving Peking University & National Library Huabiao relics:
- Main Ancestral Hall (安佑宫正殿, modeled after Jingshan Shouhuangdian):
  * 9 bays wide: Yangshi Lei 十三丈八尺五寸 = 44.32 m (bay widths [4.24, 4.48, 4.96, 5.44, 6.08, 5.44, 4.96, 4.48, 4.24])
  * 5 bays deep with wrap-around veranda (21.60 m), elevated 2-tier white marble Sumeru platform (Z=2.25 m) + Moon Terrace + 3-lane staircases with central carved Cloud-Dragon Danbi ramp + bronze tripod censer
  * Supreme Qing Imperial Bright Yellow Glazed Tile Double-Eave Hip Roof ("明黄琉璃瓦重檐庑殿顶", Z_ridge = 17.65 m) with curved inverted-catenary slopes, upturned wing corners, twin dragon 正吻 finials, and 9 corner ridge beasts
  * Vermilion lacquered columns, Jinlong Hexi blue-green & gold beams/dougong, gilded lattice doors & windows, upper-eave imperial plaque 「宮佑安」 (custom Pillow texture)
- Full Bounded Imperial Ancestral Shrine Compound included in `anyougong.glb` (<= 7 MB uncompressed Y-up!):
  * 96 m x 110 m bounded blue-brick courtyard plinth (Z in [-0.55, 0.0]) with carved outer stone curb & central cut-stone road
  * East & West 5-bay Yellow-Glazed Side Halls (东西配殿) + East & West Yellow-Tile Square Stele/Incense Pavilions (碑亭与燎亭)
  * 4-sided Imperial Crimson Courtyard Walls with Yellow Glazed Tile Caps (红墙黄瓦宫墙)
  * Southern Three-Arch Glazed Imperial Portal (安佑门 / 琉璃券门) with emerald-yellow glazed arches & tiered yellow glazed roofs
  * Outer Crescent River (前临月河) spanned by THREE parallel curved White Marble Arch Bridges (三座并列汉白玉石桥)
  * TWO PAIRS (4 columns) of carved White Marble Huabiao (两对汉白玉云龙华表, surviving height ~8.2 m, octagonal Sumeru base 1.25 m, cloud wings, 承露盘 & 望天吼)
  * 14 sculpted ancient imperial pines & cypresses framing the sacred grounds (all Z >= -0.40 clamped!)

Outputs under anyougong/scene-v01/:
- 安佑宫_全环境_v01.blend
- anyougong.glb
- renders/anyougong-{hero,front,side,oblique}.webp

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

# ==============================================================================
# 0. GENERATE CUSTOM SELF-MADE IMPERIAL PLAQUE TEXTURE (右起「宮佑安」)
# ==============================================================================
def ensure_textures():
    plaque_path = os.path.join(TEX_DIR, "plaque_anyougong.png")
    if os.path.exists(plaque_path):
        return plaque_path
    code = f"""
from PIL import Image, ImageDraw, ImageFont
W, H = 1024, 420
# Imperial ancestral shrine dark indigo-blue lacquer board with rich gilded dragon-scroll double border
im = Image.new("RGB", (W, H), (18, 28, 52))
d = ImageDraw.Draw(im)
d.rectangle([0, 0, W-1, H-1], outline=(212, 168, 66), width=24)
d.rectangle([32, 32, W-33, H-33], outline=(180, 140, 52), width=7)
font = ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc", 192, index=3)
text = "宮佑安"
margin_x = 140
step = (W - 2 * margin_x) / len(text)
for idx, ch in enumerate(text):
    bb = d.textbbox((0, 0), ch, font=font)
    cw, chh = bb[2] - bb[0], bb[3] - bb[1]
    cx = margin_x + (idx + 0.5) * step - cw * 0.5 - bb[0]
    cy = H * 0.54 - chh * 0.5 - bb[1]
    d.text((cx + 4, cy + 4), ch, font=font, fill=(8, 12, 20))
    d.text((cx, cy), ch, font=font, fill=(246, 212, 114))
# Imperial vermilion seal centered at top
d.rectangle([W//2 - 26, 48, W//2 + 26, 112], fill=(176, 36, 24))
im.save({plaque_path!r})
"""
    subprocess.run(["python3", "-c", code], check=True)
    return plaque_path

PLAQUE_TEX = ensure_textures()

# ==============================================================================
# 1. CLEAN SCENE, CYCLES OPTIX GPU & IMPERIAL GOLD-AND-CRIMSON MATERIALS
# ==============================================================================
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.name = "安佑宫 · 皇家祖祠全环境精模 v0.1"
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

COL_PLAT = make_col("01 安佑宫两层汉白玉须弥座台基与丹陛")
COL_HALL = make_col("02 安佑宫九间大木柱网彩画与隔扇")
COL_ROOF = make_col("03 安佑宫明黄琉璃瓦重檐庑殿大顶")
COL_ENV  = make_col("04 配殿碑亭红墙琉璃门石桥与华表 · 纳入GLB")
COL_HERO = make_col("09 远景园林山峦 · 渲染用")
COL_CAM  = make_col("07 审阅与渲染相机")

def solid_mat(name, color, rough=0.75, metallic=0.0, coat=0.0):
    m = bpy.data.materials.new(name)
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metallic
    if coat > 0.0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.16
    return m

def img_mat(name, img_path, rough=0.45):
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

# Authentic Forbidden City / Shouhuangdian imperial palette (rich under AgX, zero toy neon!)
MAT_MARBLE   = solid_mat("房山汉白玉_台基华表石桥", (0.54, 0.52, 0.47), rough=0.68)
MAT_DANBI    = solid_mat("汉白玉_云龙丹陛御路浮雕", (0.48, 0.46, 0.42), rough=0.64)
MAT_CRIMSON  = solid_mat("安佑宫朱红漆柱木构",     (0.20, 0.020, 0.013), rough=0.44)
MAT_RED_WALL = solid_mat("皇家祖庙朱红宫墙",       (0.18, 0.020, 0.014), rough=0.82)
MAT_JUJUBE   = solid_mat("朱红隔扇三交六椀棂",     (0.13, 0.020, 0.014), rough=0.52)
MAT_PAPER    = solid_mat("糊窗高丽素纸",           (0.66, 0.61, 0.51), rough=0.88)
MAT_DARK     = solid_mat("殿内深影衬底",           (0.02, 0.018, 0.016), rough=0.95)
MAT_HEX_G    = solid_mat("金龙和玺_石绿彩画额枋",  (0.038, 0.155, 0.100), rough=0.56)
MAT_HEX_B    = solid_mat("金龙和玺_石青斗栱平板枋",(0.032, 0.075, 0.175), rough=0.56)
MAT_GOLD     = solid_mat("赤金贴金饰线与铜鼎",     (0.76, 0.50, 0.09), rough=0.28, metallic=0.85)
MAT_YEL_TILE = solid_mat("明黄琉璃筒瓦屋面",       (0.48, 0.195, 0.007), rough=0.26, coat=0.72)
MAT_YEL_RDG  = solid_mat("明黄琉璃正吻垂脊瓦垄",   (0.35, 0.135, 0.004), rough=0.24, coat=0.76)
MAT_GRN_GLZ  = solid_mat("琉璃门翠绿琉璃券饰",     (0.032, 0.175, 0.088), rough=0.28, coat=0.65)
MAT_PLAQUE   = img_mat("御书_安佑宫匾面",          PLAQUE_TEX, rough=0.42)
MAT_PAVE     = solid_mat("祖庙青砖墁地基底",       (0.095, 0.100, 0.108), rough=0.90)
MAT_ROAD     = solid_mat("中轴青石御道",           (0.24, 0.23, 0.21), rough=0.76)
MAT_WATER    = solid_mat("前临月河反光水面",       (0.014, 0.042, 0.054), rough=0.05)
MAT_RIVERBED = solid_mat("月河深色河床",           (0.030, 0.044, 0.038), rough=0.95)
MAT_BARK     = solid_mat("古松苍柏深褐树干",       (0.10, 0.068, 0.045), rough=0.92)
MAT_PINE     = solid_mat("古松墨绿云片松冠",       (0.030, 0.064, 0.032), rough=0.88)
MAT_CYPRESS  = solid_mat("苍柏深翠锥冠",           (0.036, 0.074, 0.034), rough=0.88)

# ==============================================================================
# 2. COMPACT BMESH BATCH BUILDER
# ==============================================================================
class Batch:
    def __init__(self, name, col, mat, smooth=False):
        self.name = name; self.col = col; self.mat = mat; self.smooth = smooth
        self.bm = bmesh.new()

    def box(self, x0, x1, y0, y1, z0, z1):
        xa, xb = min(x0,x1), max(x0,x1); ya, yb = min(y0,y1), max(y0,y1); za, zb = min(z0,z1), max(z0,z1)
        if (xb-xa)<1e-4 or (yb-ya)<1e-4 or (zb-za)<1e-4: return
        bmesh.ops.create_cube(self.bm, size=1.0, matrix=Matrix.Translation(((xa+xb)*0.5,(ya+yb)*0.5,(za+zb)*0.5)) @ Matrix.Diagonal((xb-xa,yb-ya,zb-za,1.0)))

    def cyl(self, x, y, z0, z1, r1, r2, segs=12):
        h = z1 - z0
        if h < 1e-4: return
        bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=h, matrix=Matrix.Translation((x,y,(z0+z1)*0.5)))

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

    def organic_pad(self, cx, cy, cz, rx, ry, rz, rng, sub=2):
        ret = bmesh.ops.create_icosphere(self.bm, subdivisions=sub, radius=1.0)
        for v in ret["verts"]:
            ang = math.atan2(v.co.y, v.co.x)
            n = 1.0 + 0.16 * math.sin(ang * 3.0 + rng.uniform(-0.3, 0.3)) + 0.10 * math.cos(ang * 5.0)
            v.co.x = cx + v.co.x * rx * n
            v.co.y = cy + v.co.y * ry * n
            zf = 0.65 if v.co.z < 0 else 1.15
            v.co.z = max(-0.40, cz + v.co.z * rz * zf)

    def finalize(self):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        m = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(m); self.bm.free()
        if self.smooth:
            m.polygons.foreach_set("use_smooth", [True]*len(m.polygons))
        o = bpy.data.objects.new(self.name, m)
        self.col.objects.link(o); o.data.materials.append(self.mat)
        return o

# ==============================================================================
# 3. BUILD 01: 2-TIER WHITE MARBLE SUMERU PLATFORM + MOON TERRACE + 3-LANE DANBI
# ==============================================================================
b_plat  = Batch("安佑宫_汉白玉须弥座台基与栏杆", COL_PLAT, MAT_MARBLE)
b_danbi = Batch("安佑宫_中路云龙丹陛御路",       COL_PLAT, MAT_DANBI)
b_gold  = Batch("安佑宫_贴金饰件与月台铜鼎",     COL_HALL, MAT_GOLD, smooth=True)

Z_P1 = 1.15   # Lower Sumeru terrace top
Z_P2 = 2.25   # Upper Sumeru terrace top (main hall floor)

def add_sumeru_block(x0, x1, y0, y1, z0, z1):
    # Stepped Sumeru waist molding (圭角 + 束腰 + 枭混上枋)
    h = z1 - z0
    b_plat.box(x0 - 0.16, x1 + 0.16, y0 - 0.16, y1 + 0.16, z0, z0 + h*0.24)
    b_plat.box(x0 + 0.08, x1 - 0.08, y0 + 0.08, y1 - 0.08, z0 + h*0.24, z0 + h*0.76)
    b_plat.box(x0 - 0.14, x1 + 0.14, y0 - 0.14, y1 + 0.14, z0 + h*0.76, z1)

# Lower tier + Moon Terrace apron
add_sumeru_block(-26.4, 26.4, -14.2, 14.2, 0.0, Z_P1)
add_sumeru_block(-16.2, 16.2, -22.6, -14.0, 0.0, Z_P1)
# Upper tier + Upper Moon Terrace
add_sumeru_block(-24.8, 24.8, -12.6, 12.6, Z_P1, Z_P2)
add_sumeru_block(-14.6, 14.6, -21.0, -12.4, Z_P1, Z_P2)

# White marble balustrades (寻杖望柱栏杆) along perimeter segments
def add_rail_x(x0, x1, y, z0):
    L = abs(x1 - x0)
    if L < 0.4: return
    xa, xb = min(x0, x1), max(x0, x1)
    b_plat.box(xa, xb, y - 0.11, y + 0.11, z0, z0 + 0.16)
    b_plat.box(xa, xb, y - 0.06, y + 0.06, z0 + 0.16, z0 + 0.72)
    b_plat.box(xa, xb, y - 0.10, y + 0.10, z0 + 0.72, z0 + 0.84)
    n = max(2, int(round(L / 1.85)) + 1)
    for k in range(n):
        px = xa + (xb - xa) * (k / (n - 1))
        b_plat.box(px - 0.11, px + 0.11, y - 0.12, y + 0.12, z0, z0 + 1.06)
        b_plat.sphere(px, y, z0 + 1.12, 0.10, 0.10, 0.10, sub=1)

def add_rail_y(x, y0, y1, z0):
    L = abs(y1 - y0)
    if L < 0.4: return
    ya, yb = min(y0, y1), max(y0, y1)
    b_plat.box(x - 0.11, x + 0.11, ya, yb, z0, z0 + 0.16)
    b_plat.box(x - 0.06, x + 0.06, ya, yb, z0 + 0.16, z0 + 0.72)
    b_plat.box(x - 0.10, x + 0.10, ya, yb, z0 + 0.72, z0 + 0.84)
    n = max(2, int(round(L / 1.85)) + 1)
    for k in range(n):
        py = ya + (yb - ya) * (k / (n - 1))
        b_plat.box(x - 0.12, x + 0.12, py - 0.11, py + 0.11, z0, z0 + 1.06)
        b_plat.sphere(x, py, z0 + 1.12, 0.10, 0.10, 0.10, sub=1)

# Upper terrace balustrades (clean openings at 3 front staircases & east/west side stairs)
add_rail_x(-24.6, -14.6, -12.4, Z_P2); add_rail_x(14.6, 24.6, -12.4, Z_P2)
add_rail_x(-24.6,  24.6,  12.4, Z_P2)
add_rail_y(-24.6, -12.4,  12.4, Z_P2); add_rail_y(24.6, -12.4, 12.4, Z_P2)
add_rail_y(-14.4, -20.8, -12.4, Z_P2); add_rail_y(14.4, -20.8, -12.4, Z_P2)
add_rail_x(-14.4, -10.8, -20.8, Z_P2); add_rail_x(-6.2, -3.4, -20.8, Z_P2)
add_rail_x(  3.4,   6.2, -20.8, Z_P2); add_rail_x(10.8, 14.4, -20.8, Z_P2)
# Lower terrace outer balustrades
add_rail_x(-26.2, -16.2, -14.0, Z_P1); add_rail_x(16.2, 26.2, -14.0, Z_P1)
add_rail_x(-26.2,  26.2,  14.0, Z_P1)
add_rail_y(-26.2, -14.0,  14.0, Z_P1); add_rail_y(26.2, -14.0, 14.0, Z_P1)
add_rail_y(-16.0, -22.4, -14.0, Z_P1); add_rail_y(16.0, -22.4, -14.0, Z_P1)

# Three-lane grand South staircases (三出陛踏跺) descending from Z=2.25 -> 0.0 (Y=-21.0 -> -26.2)
N_ST = 12
for cx, hw, is_mid in [(-8.5, 2.25, False), (0.0, 3.35, True), (8.5, 2.25, False)]:
    for k in range(N_ST):
        ya = -21.0 - (k + 1) * (5.2 / N_ST)
        yb = -21.0 - k * (5.2 / N_ST)
        zk = Z_P2 * (1.0 - k / N_ST)
        b_plat.box(cx - hw, cx + hw, ya, yb, 0.0, zk)
    # Sloped marble cheek balustrades (垂带石)
    for sx in (cx - hw - 0.24, cx + hw + 0.24):
        b_plat.quad_prism_x([(-21.0, 0.0), (-26.4, 0.0), (-26.4, 0.55), (-21.0, Z_P2 + 0.65)], sx - 0.18, sx + 0.18)
    if is_mid:
        # Central sculpted Cloud-Dragon-Phoenix Imperial Danbi Slab (丹陛御路)
        b_danbi.quad_prism_x([(-21.0, Z_P2 - 0.12), (-26.2, 0.08), (-26.2, 0.34), (-21.0, Z_P2 + 0.14)], -1.45, 1.45)
        for sx in (-1.52, 1.52):
            b_plat.quad_prism_x([(-21.0, Z_P2 - 0.10), (-26.2, 0.06), (-26.2, 0.42), (-21.0, Z_P2 + 0.24)], sx - 0.12, sx + 0.12)

# Ceremonial Gilded Bronze Tripod Incense Burner (鎏金铜鼎炉) & flanking incense stands on Moon Terrace!
b_plat.cyl(0.0, -16.8, Z_P2, Z_P2 + 0.72, 1.25, 1.15, segs=8)
b_gold.cyl(0.0, -16.8, Z_P2 + 0.72, Z_P2 + 2.35, 0.78, 0.96, segs=16)
b_gold.cyl(0.0, -16.8, Z_P2 + 2.35, Z_P2 + 3.05, 0.92, 0.20, segs=16)
b_gold.sphere(0.0, -16.8, Z_P2 + 3.15, 0.22, 0.22, 0.24, sub=1)

# ==============================================================================
# 4. BUILD 02: 9-BAY IMPERIAL HALL TIMBER FRAME (YANGSHI LEI 44.32 m!), DOUGONG & PLAQUE
# ==============================================================================
b_col   = Batch("安佑宫_朱红金柱与檐柱",   COL_HALL, MAT_CRIMSON, smooth=True)
b_hex_g = Batch("安佑宫_石绿和玺彩画额枋", COL_HALL, MAT_HEX_G)
b_hex_b = Batch("安佑宫_石青重昂斗栱带",   COL_HALL, MAT_HEX_B)
b_door  = Batch("安佑宫_朱红隔扇门窗棂",   COL_HALL, MAT_JUJUBE)
b_paper = Batch("安佑宫_糊窗高丽素纸",     COL_HALL, MAT_PAPER)
b_rwall = Batch("安佑宫_朱红山墙与后墙",   COL_HALL, MAT_RED_WALL)
b_dark  = Batch("安佑宫_殿内深影衬底",     COL_HALL, MAT_DARK)

# Exact 9-bay column X coordinates summing to 44.32 m (十三丈八尺五寸)!
BAYS_X = [4.24, 4.48, 4.96, 5.44, 6.08, 5.44, 4.96, 4.48, 4.24]
XS = [-sum(BAYS_X) * 0.5]
for bw in BAYS_X:
    XS.append(round(XS[-1] + bw, 4))
# Depth = 21.60 m (5 bays deep, wrap-around veranda = 2.40 m)
YS = [-10.80, -8.40, -3.20, 3.20, 8.40, 10.80]
H_L = 5.45   # Lower veranda column height
Z_L1 = Z_P2 + H_L  # 7.70 m

# Perimeter veranda columns + stone bases
for x in XS:
    for y in (YS[0], YS[-1]):
        b_plat.box(x-0.36, x+0.36, y-0.36, y+0.36, Z_P2, Z_P2 + 0.16)
        b_col.cyl(x, y, Z_P2 + 0.14, Z_L1, 0.30, 0.27, segs=12)
for y in YS[1:-1]:
    for x in (XS[0], XS[-1]):
        b_plat.box(x-0.36, x+0.36, y-0.36, y+0.36, Z_P2, Z_P2 + 0.16)
        b_col.cyl(x, y, Z_P2 + 0.14, Z_L1, 0.30, 0.27, segs=12)

# Lower Jinlong Hexi painted architrave + golden accent strip + dougong bracket frieze
b_hex_g.box(XS[0]-0.2, XS[-1]+0.2, YS[0]-0.24, YS[0]+0.24, Z_L1-0.68, Z_L1)
b_hex_g.box(XS[0]-0.2, XS[-1]+0.2, YS[-1]-0.24, YS[-1]+0.24, Z_L1-0.68, Z_L1)
b_hex_g.box(XS[0]-0.24, XS[0]+0.24, YS[0], YS[-1], Z_L1-0.68, Z_L1)
b_hex_g.box(XS[-1]-0.24, XS[-1]+0.24, YS[0], YS[-1], Z_L1-0.68, Z_L1)
b_gold.box(XS[0]-0.22, XS[-1]+0.22, YS[0]-0.26, YS[0]+0.26, Z_L1-0.40, Z_L1-0.30)
b_gold.box(XS[0]-0.22, XS[-1]+0.22, YS[-1]-0.26, YS[-1]+0.26, Z_L1-0.40, Z_L1-0.30)

Z_LDG = Z_L1 + 0.64  # 8.34 m
b_hex_b.box(XS[0]-0.45, XS[-1]+0.45, YS[0]-0.52, YS[0]+0.52, Z_L1, Z_LDG)
b_hex_b.box(XS[0]-0.45, XS[-1]+0.45, YS[-1]-0.52, YS[-1]+0.52, Z_L1, Z_LDG)
b_hex_b.box(XS[0]-0.52, XS[0]+0.52, YS[0]-0.45, YS[-1]+0.45, Z_L1, Z_LDG)
b_hex_b.box(XS[-1]-0.52, XS[-1]+0.52, YS[0]-0.45, YS[-1]+0.45, Z_L1, Z_LDG)
# Crisp individual dougong bracket blocks along lower eaves
for k in range(9):
    xa, xb = XS[k], XS[k+1]
    nb = 4 if k == 4 else 3
    for j in range(nb):
        bx = xa + (xb - xa) * ((j + 0.5) / nb)
        b_hex_g.box(bx-0.22, bx+0.22, YS[0]-0.72, YS[0]-0.48, Z_L1+0.08, Z_LDG+0.05)
        b_hex_g.box(bx-0.22, bx+0.22, YS[-1]+0.48, YS[-1]+0.72, Z_L1+0.08, Z_LDG+0.05)

# Inner enclosure walls (recessed 2.40 m behind veranda -> grand imperial front/side colonnade!)
X_IN = 19.76; Y_IN = 8.40
b_rwall.box(-X_IN, X_IN, Y_IN-0.28, Y_IN+0.28, Z_P2, Z_LDG)   # Rear solid crimson palace wall
b_rwall.box(-X_IN-0.28, -X_IN+0.28, -Y_IN, Y_IN, Z_P2, Z_LDG) # West crimson enclosure wall
b_rwall.box( X_IN-0.28,  X_IN+0.28, -Y_IN, Y_IN, Z_P2, Z_LDG) # East crimson enclosure wall
# South facade: central 5 bays full-height gilded lattice doors, outer 4 bays crimson sill + lattice windows!
for k in range(9):
    xa = max(-X_IN, XS[k]); xb = min(X_IN, XS[k+1])
    if xb - xa < 0.5: continue
    is_door = (2 <= k <= 6)
    zb = Z_P2 if is_door else (Z_P2 + 1.35)
    if not is_door:
        b_rwall.box(xa, xb, -Y_IN-0.22, -Y_IN+0.22, Z_P2, zb)
    b_door.box(xa, xb, -Y_IN-0.14, -Y_IN+0.14, Z_L1-0.65, Z_LDG)
    b_dark.box(xa+0.12, xb-0.12, -Y_IN+0.12, -Y_IN+0.20, zb+0.08, Z_L1-0.68)
    b_paper.box(xa+0.12, xb-0.12, -Y_IN+0.02, -Y_IN+0.06, zb+0.12, Z_L1-0.70)
    for m in range(5):
        xm = xa + (xb - xa) * (m / 4.0)
        b_door.box(xm-0.055, xm+0.055, -Y_IN-0.10, -Y_IN+0.10, zb, Z_L1-0.65)
    b_door.box(xa, xb, -Y_IN-0.10, -Y_IN+0.10, Z_L1-1.25, Z_L1-1.15)
    b_gold.box(xa+0.10, xb-0.10, -Y_IN-0.12, -Y_IN+0.12, Z_L1-1.15, Z_L1-1.08)
    if is_door:
        b_door.box(xa, xb, -Y_IN-0.11, -Y_IN+0.11, Z_P2, Z_P2 + 1.10)
        b_gold.box(xa+0.12, xb-0.12, -Y_IN-0.13, -Y_IN+0.13, Z_P2+1.06, Z_P2+1.14)

# Upper Clerestory (重檐上层退收, inset cleanly behind lower skirt roof!)
UX = 18.80; UY = 7.60
Z_U0 = 9.45; Z_U1 = 11.75; Z_UDG = 12.45
b_rwall.box(-UX, UX, -UY, UY, Z_U0 - 0.8, Z_UDG)  # Solid dark-crimson clerestory core
for k in range(1, 9):
    ux = max(-UX, min(UX, XS[k]))
    for sy in (-UY, UY):
        b_col.cyl(ux, sy, Z_U0, Z_U1, 0.25, 0.23, segs=10)
b_hex_g.box(-UX-0.2, UX+0.2, -UY-0.25, UY+0.25, Z_U1-0.55, Z_U1)
b_gold.box(-UX-0.22, UX+0.22, -UY-0.27, UY+0.27, Z_U1-0.32, Z_U1-0.24)
b_hex_b.box(-UX-0.45, UX+0.45, -UY-0.48, UY+0.48, Z_U1, Z_UDG)
for k in range(1, 8):
    bx = 0.5 * (XS[k] + XS[k+1])
    b_hex_g.box(bx-0.24, bx+0.24, -UY-0.72, -UY-0.46, Z_U1+0.08, Z_UDG+0.05)
    b_hex_g.box(bx-0.24, bx+0.24,  UY+0.46,  UY+0.72, Z_U1+0.08, Z_UDG+0.05)

# Imperial Plaque 「宮佑安」 centered under the UPPER eave (Taihedian / Shouhuangdian supreme placement!)
def build_imperial_plaque():
    pw, ph, pd = 3.20, 1.32, 0.14
    py = -UY - 0.82
    pz = Z_U1 - 0.58
    tilt = math.radians(-14.0)
    rot_m = Matrix.Translation((0.0, py, pz)) @ Matrix.Rotation(tilt, 4, 'X')

    bm_f = bmesh.new()
    bmesh.ops.create_cube(bm_f, size=1.0, matrix=rot_m @ Matrix.Diagonal((pw + 0.18, pd, ph + 0.18, 1.0)))
    mf = bpy.data.meshes.new("安佑宫_匾额赤金框")
    bm_f.to_mesh(mf); bm_f.free()
    of = bpy.data.objects.new("安佑宫_匾额赤金框", mf)
    COL_HALL.objects.link(of); of.data.materials.append(MAT_GOLD)

    bm_p = bmesh.new()
    uv_l = bm_p.loops.layers.uv.verify()
    yf = -pd * 0.5 - 0.015
    corners = [
        (-pw*0.5, yf, -ph*0.5, 0.0, 0.0),
        ( pw*0.5, yf, -ph*0.5, 1.0, 0.0),
        ( pw*0.5, yf,  ph*0.5, 1.0, 1.0),
        (-pw*0.5, yf,  ph*0.5, 0.0, 1.0),
    ]
    vs = [bm_p.verts.new(rot_m @ Vector((x, y, z))) for (x, y, z, _, _) in corners]
    f = bm_p.faces.new(vs)
    for lp, (_, _, _, u, v) in zip(f.loops, corners):
        lp[uv_l].uv = (u, v)
    mp = bpy.data.meshes.new("御书_安佑宫匾面")
    bm_p.to_mesh(mp); bm_p.free()
    op = bpy.data.objects.new("御书_安佑宫匾面", mp)
    COL_HALL.objects.link(op); op.data.materials.append(MAT_PLAQUE)

build_imperial_plaque()

# ==============================================================================
# 5. BUILD 03: SUPREME IMPERIAL BRIGHT-YELLOW GLAZED DOUBLE-EAVE HIP ROOF (重檐庑殿顶!)
# ==============================================================================
b_ytile = Batch("安佑宫_明黄琉璃瓦重檐庑殿屋面", COL_ROOF, MAT_YEL_TILE, smooth=True)
b_yridge = Batch("安佑宫_明黄琉璃正吻垂脊与瓦垄", COL_ROOF, MAT_YEL_RDG)

def build_hip_roof_shell(hx, hy, rx, z_eave, z_ridge, lift=0.52, is_skirt=False, inner_hx=0.0, inner_hy=0.0):
    """
    Build a true curved Qing Imperial Wudian Hip Roof (庑殿推山反宇起翘) with solid thickness,
    crisp barrel-tile ribs, 4 diagonal hip ridges, corner beasts, and main ridge + twin dragon 正吻!
    """
    def roof_z(x, y):
        ax, ay = abs(x), abs(y)
        # Normalized slope coordinate u in [0 (ridge), 1 (eave)]
        ux = max(0.0, (ax - rx) / max(0.1, hx - rx))
        uy = ay / max(0.1, hy)
        u = min(1.0, max(ux, uy))
        # Authentic Qing inverted-catenary curve (举折)
        z = z_eave + (z_ridge - z_eave) * ((1.0 - u) ** 1.48)
        # Graceful corner upturn (翼角起翘) near all 4 corners!
        cx = max(0.0, (ax - (hx - 4.2)) / 4.2)
        cy = max(0.0, (ay - (hy - 4.2)) / 4.2)
        z += lift * (cx * cy) ** 1.65
        return z

    NX, NY = 28, 16
    xs = [-hx + 2.0 * hx * (i / NX) for i in range(NX + 1)]
    ys = [-hy + 2.0 * hy * (j / NY) for j in range(NY + 1)]
    tv = {}; bv = {}
    for i, x in enumerate(xs):
        for j, y in enumerate(ys):
            if is_skirt and abs(x) < inner_hx - 0.6 and abs(y) < inner_hy - 0.6:
                continue
            z = roof_z(x, y)
            tv[(i,j)] = b_ytile.bm.verts.new((x, y, z))
            bv[(i,j)] = b_ytile.bm.verts.new((x, y, z - 0.22))
    active = set()
    for i in range(NX):
        for j in range(NY):
            if (i,j) in tv and (i+1,j) in tv and (i+1,j+1) in tv and (i,j+1) in tv:
                active.add((i,j))
                b_ytile.bm.faces.new((tv[(i,j)], tv[(i+1,j)], tv[(i+1,j+1)], tv[(i,j+1)]))
                b_ytile.bm.faces.new((bv[(i,j)], bv[(i,j+1)], bv[(i+1,j+1)], bv[(i+1,j)]))
    for (i,j) in active:
        if (i-1,j) not in active: b_ytile.bm.faces.new((bv[(i,j)], tv[(i,j)], tv[(i,j+1)], bv[(i,j+1)]))
        if (i+1,j) not in active: b_ytile.bm.faces.new((bv[(i+1,j)], bv[(i+1,j+1)], tv[(i+1,j+1)], tv[(i+1,j)]))
        if (i,j-1) not in active: b_ytile.bm.faces.new((bv[(i,j)], bv[(i+1,j)], tv[(i+1,j)], tv[(i,j)]))
        if (i,j+1) not in active: b_ytile.bm.faces.new((bv[(i,j+1)], tv[(i,j+1)], tv[(i+1,j+1)], bv[(i+1,j+1)]))

    # Crisp glazed cylindrical tile ribs (明黄筒瓦垄) along front/back & side slopes!
    step = 0.72
    x = -hx + 0.55
    while x <= hx - 0.55:
        for sgny in (-1.0, 1.0):
            pts = []
            for k in range(9):
                y = sgny * (0.1 + (hy - 0.1) * (k / 8.0))
                if is_skirt and abs(x) < inner_hx - 0.1 and abs(y) < inner_hy - 0.1:
                    continue
                ux = max(0.0, (abs(x) - rx) / max(0.1, hx - rx))
                uy = abs(y) / max(0.1, hy)
                if uy >= ux - 0.02:
                    pts.append((x, y, roof_z(x, y) + 0.055))
            for p in range(len(pts)-1):
                b_yridge.line_taper(pts[p], pts[p+1], 0.052, 0.052, segs=4)
        x += step

    y = -hy + 0.55
    while y <= hy - 0.55:
        for sgnx in (-1.0, 1.0):
            pts = []
            for k in range(8):
                x = sgnx * (rx + (hx - rx) * (k / 7.0))
                if is_skirt and abs(x) < inner_hx - 0.1 and abs(y) < inner_hy - 0.1:
                    continue
                ux = max(0.0, (abs(x) - rx) / max(0.1, hx - rx))
                uy = abs(y) / max(0.1, hy)
                if ux >= uy - 0.02:
                    pts.append((x, y, roof_z(x, y) + 0.055))
            for p in range(len(pts)-1):
                b_yridge.line_taper(pts[p], pts[p+1], 0.052, 0.052, segs=4)
        y += step

    # 4 Sweeping Hip Corner Ridges (垂脊) + Sculpted Ridge Beasts (脊兽)!
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            hpts = []
            for k in range(11):
                t = k / 10.0
                if is_skirt:
                    px = sx * (inner_hx + (hx - inner_hx) * t)
                    py = sy * (inner_hy + (hy - inner_hy) * t)
                else:
                    px = sx * (rx + (hx - rx) * t)
                    py = sy * (hy * t)
                hpts.append((px, py, roof_z(px, py) + 0.16))
            for k in range(len(hpts)-1):
                b_yridge.line_taper(hpts[k], hpts[k+1], 0.16, 0.13, segs=5)
            # Iconic Qing imperial corner ridge beasts (脊兽队列) near upturned wing tip!
            n_beasts = 6 if is_skirt else 9
            for b in range(n_beasts):
                tb = 0.72 + 0.27 * (b / max(1, n_beasts - 1))
                if is_skirt:
                    bx = sx * (inner_hx + (hx - inner_hx) * tb)
                    by = sy * (inner_hy + (hy - inner_hy) * tb)
                else:
                    bx = sx * (rx + (hx - rx) * tb)
                    by = sy * (hy * tb)
                bz = roof_z(bx, by) + 0.22
                bh = 0.44 if b == n_beasts - 1 else 0.26
                b_yridge.cyl(bx, by, bz, bz + bh, 0.07, 0.04, segs=5)

    if not is_skirt:
        # Grand Main Imperial Ridge (正脊) + Twin Giant Sculpted Dragon正吻 Finials!
        b_yridge.box(-rx - 0.1, rx + 0.1, -0.26, 0.26, z_ridge - 0.08, z_ridge + 0.62)
        b_gold.box(-rx, rx, -0.28, 0.28, z_ridge + 0.16, z_ridge + 0.30)
        for sx in (-1.0, 1.0):
            b_yridge.box(sx*rx - 0.34, sx*rx + 0.34, -0.32, 0.32, z_ridge + 0.35, z_ridge + 1.65)
            b_yridge.box(sx*(rx - 0.45) - 0.24, sx*(rx - 0.45) + 0.24, -0.24, 0.24, z_ridge + 1.15, z_ridge + 1.82)

# Lower Yellow Glazed Skirt Roof (下檐黄琉璃腰檐)
build_hip_roof_shell(hx=25.2, hy=13.9, rx=13.0, z_eave=8.18, z_ridge=10.35, lift=0.45, is_skirt=True, inner_hx=18.2, inner_hy=7.2)
# Upper Supreme Yellow Glazed Wudian Hip Roof (上檐明黄琉璃重檐庑殿顶!)
build_hip_roof_shell(hx=22.4, hy=11.4, rx=11.4, z_eave=12.25, z_ridge=17.85, lift=0.68, is_skirt=False)

# ==============================================================================
# 6. BUILD 04: FULL IMPERIAL ANCESTRAL COMPOUND (96 m x 110 m, INCLUDED IN GLB!)
#    - Side Halls (东西配殿) + Square Stele/Incense Pavilions (碑亭/燎亭)
#    - 4-Sided Red Walls with Yellow Glazed Caps (红墙黄瓦)
#    - Southern 3-Arch Glazed Imperial Gate (安佑门 / 琉璃券门)
#    - Outer Crescent River + 3 Parallel White Marble Arch Bridges (月河三桥)
#    - TWO PAIRS (4 COLUMNS) OF SURVIVING-SCALE WHITE MARBLE HUABIAO (汉白玉云龙华表, H=8.2 m!)
#    - 14 Sculpted Imperial Pines & Cypresses (all Z >= -0.40 clamped!)
# ==============================================================================
b_pave   = Batch("环境_祖庙青砖墁地基底",     COL_ENV, MAT_PAVE)
b_road   = Batch("环境_中轴青石御道",         COL_ENV, MAT_ROAD)
b_stone  = Batch("环境_华表石桥驳岸与台基",   COL_ENV, MAT_MARBLE)
b_ewall  = Batch("环境_四周红墙与琉璃门墙",   COL_ENV, MAT_RED_WALL)
b_ecol   = Batch("环境_配殿碑亭朱红柱",       COL_ENV, MAT_CRIMSON, smooth=True)
b_ehex_g = Batch("环境_配殿碑亭石绿额枋",     COL_ENV, MAT_HEX_G)
b_ehex_b = Batch("环境_配殿碑亭石青斗栱带",   COL_ENV, MAT_HEX_B)
b_edoor  = Batch("环境_配殿隔扇门窗",         COL_ENV, MAT_JUJUBE)
b_epaper = Batch("环境_配殿糊窗素纸",         COL_ENV, MAT_PAPER)
b_eytile = Batch("环境_配殿碑亭宫墙明黄琉璃", COL_ENV, MAT_YEL_TILE)
b_eyrdg  = Batch("环境_配殿碑亭宫墙黄琉璃脊", COL_ENV, MAT_YEL_RDG)
b_egrn   = Batch("环境_琉璃门翠绿琉璃券饰",   COL_ENV, MAT_GRN_GLZ)
b_egold  = Batch("环境_亭刹与门饰赤金",       COL_ENV, MAT_GOLD, smooth=True)
b_water  = Batch("环境_月河反光水面",         COL_ENV, MAT_WATER)
b_rbed   = Batch("环境_月河深色河床",         COL_ENV, MAT_RIVERBED)
b_bark   = Batch("环境_祖庙古松苍柏树干",     COL_ENV, MAT_BARK, smooth=True)
b_pine   = Batch("环境_祖庙古松云片冠",       COL_ENV, MAT_PINE, smooth=False)
b_cyp    = Batch("环境_祖庙苍柏深翠冠",       COL_ENV, MAT_CYPRESS, smooth=False)

CX0, CX1 = -48.0, 48.0
CY0, CY1 = -84.0, 26.0
RY0, RY1 = -72.2, -63.4   # Outer Crescent River (月河, 8.8 m wide!)

# 1) Bounded Diorama Plinth split cleanly around the Crescent River + outer carved marble curb
b_pave.box(CX0, CX1, RY1, CY1, -0.52, -0.01)   # Main sacred courtyard & gate apron
b_pave.box(CX0, CX1, CY0, RY0, -0.52, -0.01)   # South Huabiao outer ceremonial bank
b_rbed.box(CX0, CX1, RY0, RY1, -0.52, -0.36)   # Solid dark riverbed floor
b_water.box(CX0+0.2, CX1-0.2, RY0+0.1, RY1-0.1, -0.20, -0.10)  # Reflective crescent river

# Outer diorama stone curb
b_stone.box(CX0-0.4, CX1+0.4, CY0-0.4, CY0, -0.55, 0.04)
b_stone.box(CX0-0.4, CX1+0.4, CY1, CY1+0.4, -0.55, 0.04)
b_stone.box(CX0-0.4, CX0, CY0, CY1, -0.55, 0.04)
b_stone.box(CX1, CX1+0.4, CY0, CY1, -0.55, 0.04)

# Central Ceremonial Cut-Stone Road (中轴青石御道) & side bridge approaches
b_road.box(-3.6, 3.6, RY1, -26.0, -0.01, 0.035)
b_road.box(-3.6, 3.6, CY0, RY0,   -0.01, 0.035)
for bx in (-9.6, 9.6):
    b_road.box(bx-2.0, bx+2.0, -63.4, -56.0, -0.01, 0.03)
    b_road.box(bx-2.0, bx+2.0, -78.0, -72.2, -0.01, 0.03)
b_road.box(-28.0, 28.0, -35.0, -31.5, -0.01, 0.03)  # Cross walkway between Side Halls

# River stone embankments (opening cleanly for the 3 parallel bridges at X = -9.6, 0.0, +9.6)
for ybank in (RY0, RY1):
    for xa, xb in [(CX0, -11.9), (-7.3, -2.9), (2.9, 7.3), (11.9, CX1)]:
        b_stone.box(xa, xb, ybank - 0.38, ybank + 0.38, -0.40, 0.28)
        b_stone.box(xa, xb, ybank - 0.44, ybank + 0.44,  0.28, 0.38)

# 2) THREE PARALLEL CURVED WHITE MARBLE ARCH BRIDGES (三座并列汉白玉石桥, X = -9.6, 0.0, +9.6!)
def build_marble_bridge(xc, half_w, arch_h):
    y0, y1 = RY0 - 0.9, RY1 + 0.9
    yc = 0.5 * (y0 + y1); span = y1 - y0
    def zt(y):
        t = max(0.0, min(1.0, (y - y0) / span))
        return 0.05 + arch_h * (math.sin(t * math.pi) ** 1.15)
    def zb(y):
        dy = abs(y - yc); r = 3.2
        if dy < r: return -0.04 + math.sqrt(max(0.0, r*r - dy*dy)) * 0.40
        return -0.36
    N = 18
    for k in range(N):
        ya = y0 + span * (k / N); yb = y0 + span * ((k+1) / N)
        za_t, zb_t = zt(ya), zt(yb); za_b, zb_b = zb(ya), zb(yb)
        b_stone.quad_prism_x([(ya, za_b),(yb, zb_b),(yb, zb_t),(ya, za_t)], xc - half_w, xc + half_w)
        for sx in (xc - half_w + 0.14, xc + half_w - 0.14):
            b_stone.quad_prism_x([(ya, za_t-0.04),(yb, zb_t-0.04),(yb, zb_t+0.78),(ya, za_t+0.78)], sx - 0.09, sx + 0.09)
            b_stone.quad_prism_x([(ya, za_t+0.76),(yb, zb_t+0.76),(yb, zb_t+0.88),(ya, za_t+0.88)], sx - 0.13, sx + 0.13)
    for k in range(6):
        py = y0 + span * (k / 5.0); pz = zt(py)
        for sx in (xc - half_w + 0.14, xc + half_w - 0.14):
            b_stone.box(sx-0.13, sx+0.13, py-0.13, py+0.13, pz, pz+1.06)
            b_stone.sphere(sx, py, pz+1.12, 0.12, 0.12, 0.12, sub=1)

build_marble_bridge( 0.0, 2.75, 1.28)
build_marble_bridge(-9.6, 2.05, 1.05)
build_marble_bridge( 9.6, 2.05, 1.05)

# 3) TWO PAIRS (4 COLUMNS) OF CARVED WHITE MARBLE HUABIAO (汉白玉云龙华表, SURVIVING HEIGHT ~8.2 m!)
def build_huabiao(xc, yc):
    # Octagonal white marble Sumeru base (座高 1.24 m!) + protective octagonal balustrade collar
    b_stone.cyl(xc, yc, 0.0, 0.35, 1.65, 1.55, segs=8)
    b_stone.cyl(xc, yc, 0.35, 0.92, 1.28, 1.28, segs=8)
    b_stone.cyl(xc, yc, 0.92, 1.26, 1.52, 1.46, segs=8)
    # 8 small octagonal balustrade corner posts around the Sumeru base (exact Peking Univ / NatLib Huabiao silhouette!)
    for k in range(8):
        ang = 2.0 * math.pi * k / 8.0 + math.pi / 8.0
        px = xc + math.cos(ang) * 1.48; py = yc + math.sin(ang) * 1.48
        b_stone.box(px-0.09, px+0.09, py-0.09, py+0.09, 0.0, 1.15)
        b_stone.sphere(px, py, 1.21, 0.09, 0.09, 0.09, sub=1)
    # Tall carved cloud-dragon marble column shaft (周长 316 cm -> D ≈ 1.00 m -> R = 0.50 m, H = 5.55 m!)
    b_stone.cyl(xc, yc, 1.24, 6.80, 0.50, 0.44, segs=12)
    # Subtle relief carved spiral-cloud rings along shaft so sunlight catches authentic relief texture!
    for rz in (2.2, 3.2, 4.2, 5.2, 6.1):
        b_stone.cyl(xc, yc, rz - 0.09, rz + 0.09, 0.52, 0.52, segs=12)
    # Iconic horizontal sculpted Cloud-Wings (云板) piercing near top of shaft!
    b_stone.box(xc - 1.65, xc + 1.65, yc - 0.11, yc + 0.11, 5.75, 6.45)
    b_stone.box(xc - 1.35, xc + 1.35, yc - 0.13, yc + 0.13, 6.45, 6.68)
    # Circular lotus Dew-Catching Cap (承露盘) + perched mythical crouching beast (望天吼, top Z ≈ 8.25 m!)
    b_stone.cyl(xc, yc, 6.76, 7.12, 0.88, 0.96, segs=12)
    b_stone.cyl(xc, yc, 7.12, 7.28, 0.96, 0.62, segs=12)
    # Crouching Wangtianhou beast silhouette facing South
    b_stone.box(xc - 0.28, xc + 0.28, yc - 0.42, yc + 0.36, 7.25, 7.82)
    b_stone.sphere(xc, yc - 0.22, 7.98, 0.26, 0.28, 0.30, sub=1)

# 4 Iconic Huabiao flanking the 3 Marble Bridges & 安佑门!
for hx, hy in [(-16.5, -61.0), (16.5, -61.0), (-16.5, -75.5), (16.5, -75.5)]:
    build_huabiao(hx, hy)

# 4) SOUTHERN THREE-ARCH IMPERIAL GLAZED GATE (安佑门 / 琉璃券门, Y = -57.2 m)
GY = -57.2
b_stone.box(-14.2, 14.2, GY - 2.4, GY + 2.4, 0.0, 0.92)
# Three arched crimson & emerald-yellow glazed portals (central portal taller!)
for cx, bw, bh, is_c in [(-8.6, 5.4, 5.3, False), (0.0, 6.8, 6.2, True), (8.6, 5.4, 5.3, False)]:
    aw = 1.65 if is_c else 1.30
    ah = 3.65 if is_c else 3.15
    # Crimson flanking piers + lintel wall above arch
    b_ewall.box(cx - bw*0.5, cx - aw, GY - 1.25, GY + 1.25, 0.92, 0.92 + bh)
    b_ewall.box(cx + aw, cx + bw*0.5, GY - 1.25, GY + 1.25, 0.92, 0.92 + bh)
    b_ewall.box(cx - aw, cx + aw, GY - 1.25, GY + 1.25, 0.92 + ah, 0.92 + bh)
    # Emerald-green glazed arch surround & yellow glazed cornice frieze (琉璃花饰!)
    b_egrn.box(cx - aw - 0.22, cx - aw + 0.06, GY - 1.32, GY + 1.32, 0.92, 0.92 + ah + 0.22)
    b_egrn.box(cx + aw - 0.06, cx + aw + 0.22, GY - 1.32, GY + 1.32, 0.92, 0.92 + ah + 0.22)
    b_egrn.box(cx - aw - 0.22, cx + aw + 0.22, GY - 1.32, GY + 1.32, 0.92 + ah, 0.92 + ah + 0.28)
    b_ehex_g.box(cx - bw*0.52, cx + bw*0.52, GY - 1.42, GY + 1.42, 0.92 + bh - 0.55, 0.92 + bh)
    b_ehex_b.box(cx - bw*0.55, cx + bw*0.55, GY - 1.55, GY + 1.55, 0.92 + bh, 0.92 + bh + 0.45)
    # Yellow glazed pitched gate roof + ridge + twin 正吻!
    gz0 = 0.92 + bh + 0.40; gh = 2.65 if is_c else 2.25; gr = 2.45 if is_c else 1.95
    gpts = [(GY + (-1.0+2.0*k/10.0)*gh, gz0 + gr*((1.0 - abs(-1.0+2.0*k/10.0))**1.28)) for k in range(11)]
    gpts.append((GY+gh, gz0-0.16)); gpts.append((GY-gh, gz0-0.16))
    b_eytile.quad_prism_x(gpts, cx - bw*0.64, cx + bw*0.64)
    b_eyrdg.box(cx - bw*0.60, cx + bw*0.60, GY-0.18, GY+0.18, gz0+gr-0.06, gz0+gr+0.36)
    for sx in (-1.0, 1.0):
        b_eyrdg.box(cx + sx*bw*0.56 - 0.18, cx + sx*bw*0.56 + 0.18, GY-0.16, GY+0.16, gz0+gr+0.20, gz0+gr+0.84)
# Connecting crimson screen walls between the 3 glazed gate bays
b_ewall.box(-5.9, -3.4, GY - 0.95, GY + 0.95, 0.92, 5.2)
b_ewall.box( 3.4,  5.9, GY - 0.95, GY + 0.95, 0.92, 5.2)
b_eytile.quad_prism_x([(GY-1.35, 5.2),(GY+1.35, 5.2),(GY+0.15, 6.0),(GY-0.15, 6.0)], -6.0, -3.3)
b_eytile.quad_prism_x([(GY-1.35, 5.2),(GY+1.35, 5.2),(GY+0.15, 6.0),(GY-0.15, 6.0)],  3.3,  6.0)

# 5) FOUR-SIDED IMPERIAL CRIMSON COURTYARD WALLS WITH BRIGHT YELLOW GLAZED CAPS (红墙黄瓦宫墙!)
WH = 4.10
def add_red_wall_x(x0, x1, yc):
    b_stone.box(x0, x1, yc-0.44, yc+0.44, 0.0, 0.68)
    b_ewall.box(x0, x1, yc-0.36, yc+0.36, 0.68, WH)
    b_eytile.quad_prism_x([(yc-0.68, WH),(yc+0.68, WH),(yc+0.14, WH+0.62),(yc-0.14, WH+0.62)], x0-0.1, x1+0.1)
    b_eyrdg.box(x0-0.12, x1+0.12, yc-0.14, yc+0.14, WH+0.56, WH+0.74)

def add_red_wall_y(xc, y0, y1):
    b_stone.box(xc-0.44, xc+0.44, y0, y1, 0.0, 0.68)
    b_ewall.box(xc-0.36, xc+0.36, y0, y1, 0.68, WH)
    b_eytile.quad_prism_y([(xc-0.68, WH),(xc+0.68, WH),(xc+0.14, WH+0.62),(xc-0.14, WH+0.62)], y0-0.1, y1+0.1)
    b_eyrdg.box(xc-0.14, xc+0.14, y0-0.12, y1+0.12, WH+0.56, WH+0.74)

add_red_wall_x(-44.5, -13.8, GY)
add_red_wall_x( 13.8,  44.5, GY)
add_red_wall_y(-44.5, GY, 21.0)
add_red_wall_y( 44.5, GY, 21.0)
add_red_wall_x(-44.5, 44.5, 21.0)

# 6) EAST & WEST 5-BAY YELLOW-GLAZED SIDE HALLS (东西配殿, X = ±35.8, Y = -33.2)
def build_side_hall(xc, face_sgn):
    yc = -33.2; ph = 1.02; ch = 4.20; pw = 11.2; pl = 23.2
    b_stone.box(xc-pw*0.5, xc+pw*0.5, yc-pl*0.5, yc+pl*0.5, 0.0, ph)
    sx = xc + face_sgn * (pw*0.5)
    for k in range(5):
        b_stone.box(sx + face_sgn*(k*0.36), sx + face_sgn*((k+1)*0.36), yc-2.5, yc+2.5, 0.0, ph*(1.0 - k/5.0))
    bys = [yc + dy for dy in (-9.6, -5.8, -2.0, 2.0, 5.8, 9.6)]
    xf = xc + face_sgn * 4.35; xi = xc + face_sgn * 2.65; xb = xc - face_sgn * 4.35
    for by in bys:
        b_stone.box(xf-0.28, xf+0.28, by-0.28, by+0.28, ph, ph+0.12)
        b_ecol.cyl(xf, by, ph+0.10, ph+ch, 0.21, 0.19, segs=10)
        b_ecol.cyl(xb, by, ph, ph+ch, 0.21, 0.19, segs=10)
    b_ewall.box(min(xi,xb), max(xi,xb), bys[0]-0.22, bys[0]+0.22, ph, ph+ch+0.2)
    b_ewall.box(min(xi,xb), max(xi,xb), bys[-1]-0.22, bys[-1]+0.22, ph, ph+ch+0.2)
    b_ewall.box(xb-0.24, xb+0.24, bys[0], bys[-1], ph, ph+ch+0.2)
    for k in range(5):
        ya, yb = bys[k]+0.18, bys[k+1]-0.18
        is_c = (k == 2)
        zb = ph if is_c else (ph + 1.15)
        if not is_c: b_ewall.box(xi-0.18, xi+0.18, ya, yb, ph, zb)
        b_edoor.box(xi-0.12, xi+0.12, ya, yb, ph+ch-0.48, ph+ch+0.18)
        b_epaper.box(xi-face_sgn*0.02, xi-face_sgn*0.04, ya+0.08, yb-0.08, zb+0.08, ph+ch-0.50)
        for m in range(5):
            ym = ya + (yb - ya)*(m/4.0)
            b_edoor.box(xi-0.08, xi+0.08, ym-0.04, ym+0.04, zb, ph+ch-0.48)
    b_ehex_g.box(xf-0.20, xf+0.20, bys[0]-0.2, bys[-1]+0.2, ph+ch-0.48, ph+ch)
    b_ehex_b.box(xf-0.38, xf+0.38, bys[0]-0.3, bys[-1]+0.3, ph+ch, ph+ch+0.46)
    # Bright Yellow Glazed Pitched Roof (明黄琉璃瓦顶) + crisp ridge + twin 正吻
    ze = ph + ch + 0.36; hr = 5.95; rise = 3.25
    pts = [(xc + (-1.0+2.0*k/12.0)*hr, ze + rise*((1.0 - abs(-1.0+2.0*k/12.0))**1.28)) for k in range(13)]
    pts.append((xc+hr, ze-0.18)); pts.append((xc-hr, ze-0.18))
    b_eytile.quad_prism_y(pts, yc - 11.4, yc + 11.4)
    for iy in range(-18, 19):
        ry = yc + iy * 0.60
        b_eyrdg.quad_prism_y([(px, pz+0.045) for (px, pz) in pts[:13]] + [(xc+hr, ze-0.06),(xc-hr, ze-0.06)], ry-0.035, ry+0.035)
    b_eyrdg.box(xc-0.20, xc+0.20, yc-11.0, yc+11.0, ze+rise-0.06, ze+rise+0.40)
    for sy in (-1.0, 1.0):
        b_eyrdg.box(xc-0.18, xc+0.18, yc+sy*10.6-0.22, yc+sy*10.6+0.22, ze+rise+0.22, ze+rise+0.92)

build_side_hall(-35.8, +1.0)
build_side_hall(+35.8, -1.0)

# 7) EAST & WEST SQUARE YELLOW-GLAZED STELE / INCENSE PAVILIONS (碑亭与燎亭, X = ±22.5, Y = -47.2)
def build_square_pavilion(xc, yc):
    ph = 0.78; hw = 3.45; ch = 3.95
    b_stone.box(xc-hw-0.7, xc+hw+0.7, yc-hw-0.7, yc+hw+0.7, 0.0, ph)
    for sx in (-hw+0.4, hw-0.4):
        for sy in (-hw+0.4, hw-0.4):
            b_ecol.cyl(xc+sx, yc+sy, ph, ph+ch, 0.22, 0.20, segs=10)
    b_ewall.box(xc-hw+0.3, xc+hw-0.3, yc-hw+0.3, yc+hw-0.3, ph, ph+ch-0.35)
    # Arched dark doorway cutouts hinted by frames + stele inside
    b_edoor.box(xc-1.15, xc+1.15, yc-hw+0.22, yc+hw-0.22, ph, ph+2.85)
    b_edoor.box(xc-hw+0.22, xc+hw-0.22, yc-1.15, yc+1.15, ph, ph+2.85)
    b_ehex_g.box(xc-hw-0.1, xc+hw+0.1, yc-hw-0.1, yc+hw+0.1, ph+ch-0.45, ph+ch)
    b_ehex_b.box(xc-hw-0.28, xc+hw+0.28, yc-hw-0.28, yc+hw+0.28, ph+ch, ph+ch+0.42)
    # Bright Yellow Glazed Pyramidal Roof (明黄琉璃四角攒尖顶) + Gilded Baoding Finial!
    ze = ph + ch + 0.36; rh = hw + 1.25; ztop = ze + 3.65
    v_tip = b_eytile.bm.verts.new((xc, yc, ztop))
    v_c = [
        b_eytile.bm.verts.new((xc-rh, yc-rh, ze)),
        b_eytile.bm.verts.new((xc+rh, yc-rh, ze)),
        b_eytile.bm.verts.new((xc+rh, yc+rh, ze)),
        b_eytile.bm.verts.new((xc-rh, yc+rh, ze)),
    ]
    for k in range(4):
        b_eytile.bm.faces.new((v_c[k], v_c[(k+1)%4], v_tip))
        b_eyrdg.line_taper((v_c[k].co.x, v_c[k].co.y, ze+0.1), (xc, yc, ztop+0.1), 0.13, 0.08, segs=5)
    b_eytile.bm.faces.new(list(reversed(v_c)))
    b_egold.cyl(xc, yc, ztop-0.05, ztop+0.95, 0.24, 0.04, segs=10)
    b_egold.sphere(xc, yc, ztop+0.35, 0.24, 0.24, 0.24, sub=1)

build_square_pavilion(-22.5, -47.2)
build_square_pavilion( 22.5, -47.2)

# 8) 14 SCULPTED ANCIENT IMPERIAL PINES & CYPRESSES (ALL INSIDE BOUNDED PLINTH, Z >= -0.40!)
rng = random.Random(174005)
def add_pine(x, y, sc=1.0):
    lx, ly = rng.uniform(-0.35,0.35)*sc, rng.uniform(-0.35,0.35)*sc
    p0 = (x, y, -0.08)
    p1 = (x + lx*0.4, y + ly*0.4, 2.6*sc)
    p2 = (x + lx*0.9, y + ly*0.8, 5.4*sc)
    p3 = (x + lx*0.6, y + ly*0.6, 7.6*sc)
    b_bark.line_taper(p0, p1, 0.32*sc, 0.24*sc, segs=6)
    b_bark.line_taper(p1, p2, 0.24*sc, 0.16*sc, segs=6)
    b_bark.line_taper(p2, p3, 0.16*sc, 0.08*sc, segs=5)
    for k in range(4):
        ang = 2.0 * math.pi * k / 4.0 + rng.uniform(-0.35, 0.35)
        bx = p2[0] + math.cos(ang) * 2.2 * sc
        by = p2[1] + math.sin(ang) * 2.2 * sc
        bz = (4.8 + 0.65 * k) * sc
        b_bark.line_taper((p2[0], p2[1], bz - 0.5*sc), (bx, by, bz), 0.10*sc, 0.04*sc, segs=5)
        b_pine.organic_pad(bx, by, bz + 0.2*sc, 2.1*sc, 1.95*sc, 0.62*sc, rng, sub=2)
    b_pine.organic_pad(p3[0], p3[1], p3[2] + 0.3*sc, 2.2*sc, 2.0*sc, 0.68*sc, rng, sub=2)

def add_cypress(x, y, sc=1.0):
    b_bark.line_taper((x, y, -0.08), (x, y, 3.2*sc), 0.24*sc, 0.14*sc, segs=6)
    for k in range(5):
        t = k / 4.0
        r = (2.1 - 1.35 * t) * sc
        z = (3.0 + 1.35 * k) * sc
        b_cyp.organic_pad(x + rng.uniform(-0.15,0.15), y + rng.uniform(-0.15,0.15), z, r, r, 1.05*sc, rng, sub=1)

# Sacred ancient pines framing rear corners & outer flanks (never obstructing main hall, bridges, or Huabiao!)
for px, py, ps in [
    (-38.0,  15.0, 1.30), ( 38.0,  15.0, 1.28),
    (-38.5,   2.0, 1.22), ( 38.5,   2.0, 1.24),
    (-36.0, -50.5, 1.12), ( 36.0, -50.5, 1.15),
    (-37.0, -78.5, 1.15), ( 37.0, -78.5, 1.18),
    (-27.0, -78.0, 1.05), ( 27.0, -78.0, 1.05),
]:
    add_pine(px, py, ps)

# 4 Tall sacred cypresses inside inner courtyard flanking the approach between Stele Pavilions & Side Halls
for cx, cy, cs in [(-22.5, -26.5, 1.12), (22.5, -26.5, 1.10), (-32.5, -14.5, 1.18), (32.5, -14.5, 1.16)]:
    add_cypress(cx, cy, cs)

for b in (b_plat, b_danbi, b_gold, b_col, b_hex_g, b_hex_b, b_door, b_paper, b_rwall, b_dark,
          b_ytile, b_yridge, b_pave, b_road, b_stone, b_ewall, b_ecol, b_ehex_g, b_ehex_b,
          b_edoor, b_epaper, b_eytile, b_eyrdg, b_egrn, b_egold, b_water, b_rbed, b_bark, b_pine, b_cyp):
    b.finalize()

# ==============================================================================
# 7. HERO RENDER-ONLY DISTANT CONTEXT (EXCLUDED FROM GLB!) & SUNLIT SKY
# ==============================================================================
MAT_HERO_GND  = solid_mat("远景园林大地",     (0.105, 0.118, 0.072), rough=0.95)
MAT_HERO_HILL = solid_mat("远景西山黛青远岫", (0.082, 0.102, 0.112), rough=0.94)
b_hg = Batch("远景大地", COL_HERO, MAT_HERO_GND)
b_hg.box(-520.0, 520.0, -520.0, 520.0, -0.72, -0.53)
b_hg.finalize()

b_hh = Batch("远景西山丘陵", COL_HERO, MAT_HERO_HILL, smooth=True)
grid = []
for ix in range(17):
    tx = -1.0 + 2.0 * (ix / 16.0)
    row = []
    for iy in range(13):
        ty = iy / 12.0
        hx = tx * 380.0
        hy = 90.0 + ty * 250.0
        h = -0.53 + (math.sin(ty * math.pi) ** 1.8) * (24.0 + 12.0 * math.cos(tx * 2.3 + 0.5) + 7.0 * math.sin(tx * 5.0))
        row.append(b_hh.bm.verts.new((hx, hy, h)))
    grid.append(row)
for ix in range(16):
    for iy in range(12):
        b_hh.bm.faces.new((grid[ix][iy], grid[ix+1][iy], grid[ix+1][iy+1], grid[ix][iy+1]))
b_hh.finalize()

world = bpy.data.worlds.new("圆明园金秋晴空")
scene.world = world
wnt = world.node_tree
wnt.nodes.clear()
w_out = wnt.nodes.new("ShaderNodeOutputWorld")
w_bg  = wnt.nodes.new("ShaderNodeBackground")
w_sky = wnt.nodes.new("ShaderNodeTexSky")
w_sky.sky_type = 'MULTIPLE_SCATTERING'
w_sky.sun_disc = True
w_sky.sun_elevation = math.radians(15.5)
w_sky.sun_rotation  = math.radians(-135.0)  # Golden afternoon sunlight from Southwest illuminating yellow roofs & Huabiao!
w_sky.air_density = 1.65
if hasattr(w_sky, "aerosol_density"): w_sky.aerosol_density = 2.60
w_sky.ozone_density = 1.4
w_bg.inputs["Strength"].default_value = 0.88
wnt.links.new(w_sky.outputs["Color"], w_bg.inputs["Color"])
wnt.links.new(w_bg.outputs["Background"], w_out.inputs["Surface"])

# ==============================================================================
# 8. CAMERAS, SAVE BLEND, EXPORT FULL-ENV GLB & RENDER 4 OPTIX VIEWS
# ==============================================================================
def set_cam(name, loc, target, ctype='PERSP', lens=34.0, ortho_scale=112.0):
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

# Majestic elevated Southwest Hero framing: 4 Huabiao + 3 White Marble Bridges + Glazed 安佑门 + Side Halls + Yellow-Tile 9-bay Wudian Main Hall!
cam_hero    = set_cam("Cam_Hero_安佑宫全环境", (-64.0, -124.0, 40.0), (0.0, -24.0, 6.2), 'PERSP', lens=35.0)
cam_front   = set_cam("Cam_正南立面",          (0.0,   -155.0, 10.5), (0.0, -29.0, 10.5), 'ORTHO', ortho_scale=106.0)
cam_side    = set_cam("Cam_正东侧面",          (155.0,  -29.0, 10.5), (0.0, -29.0, 10.5), 'ORTHO', ortho_scale=118.0)
cam_oblique = set_cam("Cam_西南斜俯视",        (-88.0, -118.0, 74.0), (0.0, -29.0, 5.5), 'ORTHO', ortho_scale=130.0)

blend_out = os.path.join(HERE, "安佑宫_全环境_v01.blend")
bpy.ops.wm.save_as_mainfile(filepath=blend_out)
print("Saved Anyou Palace v0.1 blend:", blend_out)

# Export FULL ENVIRONMENT GLB (01..04, excluding COL_HERO 09!)
bpy.ops.object.select_all(action='DESELECT')
total_tris = 0
for cname in [COL_PLAT.name, COL_HALL.name, COL_ROOF.name, COL_ENV.name]:
    c = bpy.data.collections[cname]
    for o in c.objects:
        if o.type == 'MESH':
            o.select_set(True)
            total_tris += sum(len(p.vertices) - 2 for p in o.data.polygons)

glb_out = os.path.join(HERE, "anyougong.glb")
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

# Render Hero (2940x1912) + 3 orthographic diorama views (1920x1200)
raw_dir = os.environ.get("ANYOU_V01_RAW", os.path.join(HERE, "renders_raw"))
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
scene.view_settings.exposure = -2.68
scene.cycles.samples = 96
scene.camera = cam_hero
scene.render.filepath = os.path.join(raw_dir, "hero.png")
bpy.ops.render.render(write_still=True)
print("Rendered Anyou Palace v0.1 hero.png (2940x1912)")

set_hero_vis(False)
scene.render.film_transparent = True
scene.render.image_settings.color_mode = 'RGBA'
scene.render.resolution_x = 1920
scene.render.resolution_y = 1200
scene.view_settings.exposure = -2.48
scene.cycles.samples = 64
for name, cam in [("front", cam_front), ("side", cam_side), ("oblique", cam_oblique)]:
    scene.camera = cam
    scene.render.filepath = os.path.join(raw_dir, f"{name}.png")
    bpy.ops.render.render(write_still=True)
    print(f"Rendered Anyou Palace v0.1 {name}.png (1920x1200)")
print("ANYOU PALACE V01 COMPLETE!")
