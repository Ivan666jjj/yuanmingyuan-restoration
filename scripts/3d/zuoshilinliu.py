"""
圆明园「坐石临流（兰亭流杯亭）」v0.1 全环境一体化参数化建模、GLB 导出与四视角渲染脚本
Grounded in 《圆明园四十景图咏·坐石临流》 + 《钦定日下旧闻考》 +
surviving Beijing Zhongshan Park "Lan Ting Ba Zhu" (兰亭八柱) carved stone columns & stele screen:
- Core Pavilion: Double-Eave Octagonal Pyramidal Lan Ting (重檐八角攒尖兰亭, 乾隆四十四年 1779 形制):
  * Octagonal white-marble Sumeru terrace (R=5.4 m, H=1.05 m) + carved balustrades + 4 cardinal steps
  * 8 authentic carved blue-white stone columns (八根青白石《兰亭八柱帖》石柱) + central giant carved stone stele screen (兰亭碑屏)
  * Double-eave curved octagonal pyramidal gray-tile roofs (重檐青灰筒瓦八角攒尖顶) with 8 sweeping upturned wing ridges & gilded bronze Baoding finial
  * Dark blue-green Suzhou painted architraves & dougong friezes + gilded right-to-left imperial plaque 「流臨石坐」 under South eave
- Full Bounded Literati Mountain-Stream Landscape included in `zuoshilinliu.glb` (<= 7 MB uncompressed Y-up!):
  * 66 m x 66 m bounded garden plinth (Z in [-0.55, 0.0]) with outer stone curb (ZERO floating void!)
  * Winding reflective mountain stream ("清流碧涧") + carved meandering Flowing-Cup Stone Channel ("曲水流觞石渠") right beside the Lan Ting pavilion!
  * Layered Northern & Western Taihu/Qing-stone Rockery Gorge ("奇石峭列") with waterfall rock ledges (all Z >= -0.40 clamped!)
  * Rustic 3-bay waterside literati study "Baopu Caotang" (抱朴草堂) on the west bank with gray-tile roll-top roof & timber veranda
  * Graceful 3-segment zigzag white-marble garden bridge (三折曲桥) + curved single-arch stone footbridge (单孔拱桥)
  * Sculpted weeping willows drooping over the stream, gnarled ancient Beijing pines atop the rockery, and slender green bamboo/cypress clusters

Outputs under zuoshilinliu/scene-v01/:
- 坐石临流_全环境_v01.blend
- zuoshilinliu.glb
- renders/zuoshilinliu-{hero,front,side,oblique}.webp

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
    plaque_path = os.path.join(TEX_DIR, "plaque_zuoshilinliu.png")
    if os.path.exists(plaque_path):
        return plaque_path
    code = f"""
from PIL import Image, ImageDraw, ImageFont
W, H = 1024, 384
im = Image.new("RGB", (W, H), (20, 32, 54))
d = ImageDraw.Draw(im)
d.rectangle([0, 0, W-1, H-1], outline=(208, 166, 72), width=22)
d.rectangle([30, 30, W-31, H-31], outline=(176, 138, 56), width=6)
font = ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc", 164, index=3)
text = "流臨石坐"
margin_x = 104
step = (W - 2 * margin_x) / len(text)
for idx, ch in enumerate(text):
    bb = d.textbbox((0, 0), ch, font=font)
    cw, chh = bb[2] - bb[0], bb[3] - bb[1]
    cx = margin_x + (idx + 0.5) * step - cw * 0.5 - bb[0]
    cy = H * 0.53 - chh * 0.5 - bb[1]
    d.text((cx + 3, cy + 3), ch, font=font, fill=(10, 14, 22))
    d.text((cx, cy), ch, font=font, fill=(242, 208, 118))
d.rectangle([W//2 - 22, 46, W//2 + 22, 102], fill=(172, 36, 26))
im.save({plaque_path!r})
"""
    subprocess.run(["python3", "-c", code], check=True)
    return plaque_path

PLAQUE_TEX = ensure_textures()

# ==============================================================================
# 1. CLEAN SCENE, CYCLES OPTIX GPU & LITERATI GARDEN MATERIALS
# ==============================================================================
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.name = "坐石临流（兰亭流杯亭）· 全环境精模 v0.1"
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

COL_PAV  = make_col("01 兰亭八柱重檐八角流杯亭")
COL_HALL = make_col("02 西岸抱朴草堂临水书屋")
COL_ENV  = make_col("03 叠石奇峰曲水流觞溪涧与曲桥 · 纳入GLB")
COL_HERO = make_col("09 远景园林山峦 · 渲染用")
COL_CAM  = make_col("07 审阅与渲染相机")

def solid_mat(name, color, rough=0.80, metallic=0.0, coat=0.0):
    m = bpy.data.materials.new(name)
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metallic
    if coat > 0.0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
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

MAT_MARBLE   = solid_mat("汉白玉_台基曲桥与栏杆",  (0.52, 0.50, 0.46), rough=0.70)
MAT_STCOL    = solid_mat("兰亭八柱_青白刻字石柱",  (0.42, 0.42, 0.39), rough=0.74)
MAT_STELE    = solid_mat("兰亭碑屏_青石刻画碑心",  (0.20, 0.22, 0.22), rough=0.68)
MAT_CRIMSON  = solid_mat("抱朴草堂_朱红木构柱",    (0.19, 0.024, 0.016), rough=0.50)
MAT_JUJUBE   = solid_mat("枣红隔扇门窗与美人靠",   (0.12, 0.022, 0.016), rough=0.58)
MAT_PAPER    = solid_mat("糊窗高丽素纸",           (0.66, 0.61, 0.51), rough=0.88)
MAT_BRICK    = solid_mat("干摆磨砖灰墙",           (0.15, 0.155, 0.158), rough=0.86)
MAT_SU_G     = solid_mat("苏式彩画_石绿额枋",      (0.040, 0.155, 0.105), rough=0.60)
MAT_SU_B     = solid_mat("苏式彩画_石青斗栱带",    (0.036, 0.080, 0.165), rough=0.60)
MAT_GOLD     = solid_mat("鎏金宝顶与匾框",         (0.76, 0.50, 0.10), rough=0.28, metallic=0.85)
MAT_TILE     = solid_mat("官式青灰筒瓦屋面",       (0.052, 0.058, 0.066), rough=0.60)
MAT_RIDGE    = solid_mat("灰瓦垂脊与筒瓦垄",       (0.034, 0.038, 0.045), rough=0.56)
MAT_GRN_TRIM = solid_mat("兰亭绿琉璃剪边饰线",     (0.030, 0.170, 0.086), rough=0.28, coat=0.65)
MAT_PLAQUE   = img_mat("御书_坐石临流匾面",        PLAQUE_TEX, rough=0.42)
MAT_GROUND   = solid_mat("园林苔藓青草坡地",       (0.082, 0.125, 0.055), rough=0.94)
MAT_PATH     = solid_mat("青石板园路与流杯石坪",   (0.18, 0.185, 0.175), rough=0.82)
MAT_WATER    = solid_mat("曲水清溪反光水面",       (0.014, 0.044, 0.056), rough=0.05)
MAT_FOAM     = solid_mat("叠石飞瀑清泉水花",       (0.48, 0.56, 0.58), rough=0.35)
MAT_RIVERBED = solid_mat("溪涧卵石深色河床",       (0.032, 0.044, 0.040), rough=0.95)
MAT_ROCK_D   = solid_mat("青灰太湖叠石峰峦",       (0.085, 0.088, 0.082), rough=0.88)
MAT_ROCK_L   = solid_mat("房山叠石峭岩",           (0.155, 0.152, 0.140), rough=0.86)
MAT_BARK     = solid_mat("古松垂柳深褐树干",       (0.10, 0.068, 0.045), rough=0.92)
MAT_PINE     = solid_mat("古松墨绿云片松冠",       (0.028, 0.062, 0.030), rough=0.88)
MAT_WILLOW   = solid_mat("水岸青翠垂柳叶幕",       (0.068, 0.112, 0.038), rough=0.86)
MAT_BAMBOO   = solid_mat("亭畔翠竹苍叶",           (0.046, 0.115, 0.034), rough=0.80)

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

    def quad_prism_y(self, xz_pts, y0, y1):
        ya, yb = min(y0,y1), max(y0,y1)
        vf = [self.bm.verts.new((x, ya, z)) for (x, z) in xz_pts]
        vb = [self.bm.verts.new((x, yb, z)) for (x, z) in xz_pts]
        n = len(xz_pts)
        self.bm.faces.new(vf); self.bm.faces.new(list(reversed(vb)))
        for i in range(n):
            j = (i+1)%n
            self.bm.faces.new((vf[i], vb[i], vb[j], vf[j]))

    def quad_prism_x(self, yz_pts, x0, x1):
        xa, xb = min(x0,x1), max(x0,x1)
        vf = [self.bm.verts.new((xa, y, z)) for (y, z) in yz_pts]
        vb = [self.bm.verts.new((xb, y, z)) for (y, z) in yz_pts]
        n = len(yz_pts)
        self.bm.faces.new(vf); self.bm.faces.new(list(reversed(vb)))
        for i in range(n):
            j = (i+1)%n
            self.bm.faces.new((vf[i], vf[j], vb[j], vb[i]))

    def sphere(self, x, y, z, rx, ry, rz, sub=1):
        bmesh.ops.create_icosphere(self.bm, subdivisions=sub, radius=1.0, matrix=Matrix.Translation((x,y,z)) @ Matrix.Diagonal((rx,ry,rz,1.0)))

    def organic_blob(self, cx, cy, cz, rx, ry, rz, rng, sub=2, jagged=0.18, clamp_z=-0.42):
        ret = bmesh.ops.create_icosphere(self.bm, subdivisions=sub, radius=1.0)
        for v in ret["verts"]:
            ang = math.atan2(v.co.y, v.co.x)
            n = 1.0 + jagged * math.sin(ang * 3.0 + rng.uniform(-0.35, 0.35)) + (jagged*0.65) * math.cos(ang * 5.0 + v.co.z * 2.5)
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

# ==============================================================================
# 2. BUILD 01: DOUBLE-EAVE OCTAGONAL PYRAMIDAL LAN TING PAVILION (重檐八角攒尖兰亭!)
#    Centered at (PX=4.5, PY=3.5), elevated on octagonal marble Sumeru terrace!
# ==============================================================================
b_p_mar  = Batch("兰亭_八角汉白玉须弥座与栏杆", COL_PAV, MAT_MARBLE)
b_p_col  = Batch("兰亭_八根青白石兰亭八柱",     COL_PAV, MAT_STCOL, smooth=True)
b_p_stl  = Batch("兰亭_亭心曲水流觞巨型石屏",   COL_PAV, MAT_STELE)
b_p_sug  = Batch("兰亭_石绿苏式彩画额枋",       COL_PAV, MAT_SU_G)
b_p_sub  = Batch("兰亭_石青斗栱平板枋",         COL_PAV, MAT_SU_B)
b_p_tile = Batch("兰亭_重檐八角攒尖青灰筒瓦",   COL_PAV, MAT_TILE, smooth=True)
b_p_rdg  = Batch("兰亭_八条垂脊瓦垄与走兽",     COL_PAV, MAT_RIDGE)
b_p_grn  = Batch("兰亭_重檐绿琉璃剪边饰线",     COL_PAV, MAT_GRN_TRIM)
b_p_gld  = Batch("兰亭_鎏金宝顶与匾框",         COL_PAV, MAT_GOLD, smooth=True)
b_p_wd   = Batch("兰亭_二层八角花窗木棂",       COL_PAV, MAT_JUJUBE)

PX, PY = 4.5, 3.5
Z_P0 = 1.15      # Octagonal Sumeru terrace top
R_PLAT = 6.20    # Terrace circumradius
R_COL  = 4.75    # 8 stone columns circumradius
ROT_OCT = math.pi / 8.0  # Flat faces aligned cleanly to N, S, E, W!

# 1) Octagonal White-Marble Sumeru Terrace (须弥座) + 4 Cardinal Steps
b_p_mar.cyl(PX, PY, 0.0, 0.28, R_PLAT + 0.25, R_PLAT + 0.18, segs=8, rot_z=ROT_OCT)
b_p_mar.cyl(PX, PY, 0.28, 0.85, R_PLAT - 0.10, R_PLAT - 0.10, segs=8, rot_z=ROT_OCT)
b_p_mar.cyl(PX, PY, 0.85, Z_P0, R_PLAT + 0.18, R_PLAT + 0.14, segs=8, rot_z=ROT_OCT)

# 4 Cardinal staircases (South, North, West, East)
apothem = R_PLAT * math.cos(ROT_OCT)
for ang_deg in (0, 90, 180, 270):
    a = math.radians(ang_deg)
    ca, sa = math.cos(a), math.sin(a)
    px_dir = Vector((ca, sa, 0.0))
    tx_dir = Vector((-sa, ca, 0.0))
    for k in range(5):
        d0 = apothem + k * 0.36; d1 = apothem + (k + 1) * 0.36
        zk = Z_P0 * (1.0 - k / 5.0)
        # Build oriented stair slab cleanly
        c_mid = Vector((PX, PY, zk * 0.5)) + px_dir * ((d0 + d1) * 0.5)
        rot_m = Matrix.Translation(c_mid) @ Matrix.Rotation(a, 4, 'Z') @ Matrix.Diagonal((0.38, 2.35, zk, 1.0))
        bmesh.ops.create_cube(b_p_mar.bm, size=1.0, matrix=rot_m)

# Octagonal balustrade along the 4 diagonal faces (leaving cardinal stair openings clear!)
for k in range(8):
    a0 = ROT_OCT + k * (math.pi / 4.0)
    a1 = a0 + (math.pi / 4.0)
    p0 = Vector((PX + (R_PLAT - 0.18)*math.cos(a0), PY + (R_PLAT - 0.18)*math.sin(a0), Z_P0))
    p1 = Vector((PX + (R_PLAT - 0.18)*math.cos(a1), PY + (R_PLAT - 0.18)*math.sin(a1), Z_P0))
    # Always place corner newel posts at all 8 octagon vertices!
    b_p_mar.box(p0.x - 0.12, p0.x + 0.12, p0.y - 0.12, p0.y + 0.12, Z_P0, Z_P0 + 0.98)
    b_p_mar.sphere(p0.x, p0.y, Z_P0 + 1.04, 0.11, 0.11, 0.11, sub=1)
    # Place railing panels on the 4 diagonal faces (k = 0, 2, 4, 6 -> mid-angles 45, 135, 225, 315!)
    if k in (0, 2, 4, 6):
        b_p_mar.line_taper(p0 + Vector((0,0,0.72)), p1 + Vector((0,0,0.72)), 0.08, 0.08, segs=6)
        b_p_mar.line_taper(p0 + Vector((0,0,0.38)), p1 + Vector((0,0,0.38)), 0.06, 0.06, segs=6)
        b_p_mar.line_taper(p0 + Vector((0,0,0.12)), p1 + Vector((0,0,0.12)), 0.09, 0.09, segs=6)

# 2) EIGHT AUTHENTIC BLUE-WHITE STONE COLUMNS (兰亭八柱!) + CENTRAL GIANT STONE STELE SCREEN!
H_C1 = 4.15
Z_C1 = Z_P0 + H_C1  # 5.30 m
oct_pts = []
for k in range(8):
    ang = ROT_OCT + k * (math.pi / 4.0)
    cx = PX + R_COL * math.cos(ang); cy = PY + R_COL * math.sin(ang)
    oct_pts.append((cx, cy))
    b_p_mar.cyl(cx, cy, Z_P0, Z_P0 + 0.18, 0.42, 0.36, segs=8)
    b_p_col.cyl(cx, cy, Z_P0 + 0.16, Z_C1, 0.25, 0.23, segs=8, rot_z=ang)

# Central Giant Lan Ting Stone Stele Screen (亭心《曲水流觞图》巨型石屏!)
b_p_mar.box(PX - 1.95, PX + 1.95, PY - 0.62, PY + 0.62, Z_P0, Z_P0 + 0.72)
b_p_mar.box(PX - 1.72, PX + 1.72, PY - 0.46, PY + 0.46, Z_P0 + 0.72, Z_P0 + 1.05)
b_p_stl.box(PX - 1.55, PX + 1.55, PY - 0.24, PY + 0.24, Z_P0 + 1.05, Z_P0 + 3.45)
b_p_mar.box(PX - 1.68, PX + 1.68, PY - 0.34, PY + 0.34, Z_P0 + 3.45, Z_P0 + 3.85)

# Octagonal Suzhou painted architraves & dougong ring (lower & upper stories)
def add_oct_ring(r_ring, z0, z1, batch, thick=0.22):
    for k in range(8):
        a0 = ROT_OCT + k * (math.pi / 4.0); a1 = a0 + (math.pi / 4.0)
        p0 = Vector((PX + r_ring*math.cos(a0), PY + r_ring*math.sin(a0), 0.5*(z0+z1)))
        p1 = Vector((PX + r_ring*math.cos(a1), PY + r_ring*math.sin(a1), 0.5*(z0+z1)))
        dv = p1 - p0; L = dv.length
        ang = math.atan2(dv.y, dv.x)
        m = Matrix.Translation((p0+p1)*0.5) @ Matrix.Rotation(ang, 4, 'Z') @ Matrix.Diagonal((L + thick, thick, z1-z0, 1.0))
        bmesh.ops.create_cube(batch.bm, size=1.0, matrix=m)

add_oct_ring(R_COL, Z_C1 - 0.48, Z_C1, b_p_sug, thick=0.34)
add_oct_ring(R_COL + 0.14, Z_C1, Z_C1 + 0.46, b_p_sub, thick=0.52)

# Upper octagonal drum clerestory (重檐上层八角明楼)
R_U = 3.25; Z_U0 = 6.75; Z_U1 = 8.45; Z_UDG = 8.92
b_p_wd.cyl(PX, PY, Z_C1 + 0.2, Z_UDG - 0.1, R_U - 0.14, R_U - 0.14, segs=8, rot_z=ROT_OCT)
for k in range(8):
    ang = ROT_OCT + k * (math.pi / 4.0)
    b_p_col.cyl(PX + R_U*math.cos(ang), PY + R_U*math.sin(ang), Z_U0, Z_U1, 0.18, 0.16, segs=8)
add_oct_ring(R_U, Z_U1 - 0.36, Z_U1, b_p_sug, thick=0.28)
add_oct_ring(R_U + 0.10, Z_U1, Z_UDG, b_p_sub, thick=0.44)

# 3) DOUBLE-EAVE OCTAGONAL CURVED PYRAMIDAL ROOFS (重檐八角攒尖顶 + 翼角起翘 + 绿剪边 + 鎏金宝顶!)
def build_oct_roof(r_in, r_out, z_in, z_out, lift=0.52, is_top=True):
    NR = 10; NS = 6
    # Build each of the 8 curved triangular/trapezoidal facets with smooth Qing inverted-catenary sag + corner upturn!
    for f in range(8):
        a0 = ROT_OCT + f * (math.pi / 4.0)
        a1 = a0 + (math.pi / 4.0)
        p_in0  = Vector((r_in  * math.cos(a0), r_in  * math.sin(a0)))
        p_in1  = Vector((r_in  * math.cos(a1), r_in  * math.sin(a1)))
        p_out0 = Vector((r_out * math.cos(a0), r_out * math.sin(a0)))
        p_out1 = Vector((r_out * math.cos(a1), r_out * math.sin(a1)))
        tv = []; bv = []
        for ir in range(NR + 1):
            tr = ir / NR
            row_t = []; row_b = []
            z_base = z_in + (z_out - z_in) * (tr ** 0.72)  # Concave Qing举折 curve!
            for iseg in range(NS + 1):
                ts = iseg / NS
                pi = p_in0.lerp(p_in1, ts)
                po = p_out0.lerp(p_out1, ts)
                xy = pi.lerp(po, tr)
                # Corner upturn near outer tips (ts -> 0 or 1, tr -> 1)!
                edge_f = abs(ts - 0.5) * 2.0
                z_cur = z_base + lift * (tr ** 2.4) * (edge_f ** 2.2)
                row_t.append(b_p_tile.bm.verts.new((PX + xy.x, PY + xy.y, z_cur)))
                row_b.append(b_p_tile.bm.verts.new((PX + xy.x, PY + xy.y, z_cur - 0.16)))
            tv.append(row_t); bv.append(row_b)
        for ir in range(NR):
            for iseg in range(NS):
                b_p_tile.bm.faces.new((tv[ir][iseg], tv[ir+1][iseg], tv[ir+1][iseg+1], tv[ir][iseg+1]))
                b_p_tile.bm.faces.new((bv[ir][iseg], bv[ir][iseg+1], bv[ir+1][iseg+1], bv[ir+1][iseg]))
        # Outer green glazed eave trim strip (绿琉璃剪边!) along the eave edge of each facet!
        for iseg in range(NS):
            pA = tv[NR][iseg].co; pB = tv[NR][iseg+1].co
            b_p_grn.line_taper((pA.x, pA.y, pA.z + 0.02), (pB.x, pB.y, pB.z + 0.02), 0.10, 0.10, segs=5)
        # Subtle tile ribs radiating down each facet
        for iseg in range(1, NS):
            for ir in range(NR):
                pA = tv[ir][iseg].co; pB = tv[ir+1][iseg].co
                b_p_rdg.line_taper((pA.x, pA.y, pA.z + 0.035), (pB.x, pB.y, pB.z + 0.035), 0.035, 0.035, segs=4)
        # Sweeping diagonal corner ridge (垂脊) + corner finial!
        for ir in range(NR):
            pA = tv[ir][0].co; pB = tv[ir+1][0].co
            b_p_rdg.line_taper((pA.x, pA.y, pA.z + 0.10), (pB.x, pB.y, pB.z + 0.10), 0.11, 0.09, segs=5)
        tip = tv[NR][0].co
        b_p_rdg.cyl(tip.x, tip.y, tip.z + 0.08, tip.z + 0.42, 0.06, 0.03, segs=5)

# Lower octagonal skirt roof + Upper octagonal pyramidal peak roof + Gilded Baoding Finial!
build_oct_roof(r_in=3.05, r_out=6.55, z_in=7.05, z_out=5.62, lift=0.42, is_top=False)
build_oct_roof(r_in=0.18, r_out=4.95, z_in=12.35, z_out=8.80, lift=0.52, is_top=True)
b_p_grn.cyl(PX, PY, 12.15, 12.55, 0.62, 0.34, segs=8, rot_z=ROT_OCT)
b_p_gld.cyl(PX, PY, 12.50, 13.75, 0.28, 0.04, segs=12)
b_p_gld.sphere(PX, PY, 12.88, 0.34, 0.34, 0.28, sub=2)
b_p_gld.sphere(PX, PY, 13.34, 0.20, 0.20, 0.18, sub=1)

# Imperial Plaque 「流臨石坐」 hung cleanly on the South face of the lower/upper eave!
def build_plaque():
    pw, ph, pd = 2.05, 0.78, 0.10
    py = PY - R_COL * math.cos(ROT_OCT) - 0.16
    pz = Z_C1 - 0.28
    tilt = math.radians(-12.0)
    rot_m = Matrix.Translation((PX, py, pz)) @ Matrix.Rotation(tilt, 4, 'X')

    bm_f = bmesh.new()
    bmesh.ops.create_cube(bm_f, size=1.0, matrix=rot_m @ Matrix.Diagonal((pw + 0.12, pd, ph + 0.12, 1.0)))
    mf = bpy.data.meshes.new("兰亭_匾额鎏金框")
    bm_f.to_mesh(mf); bm_f.free()
    of = bpy.data.objects.new("兰亭_匾额鎏金框", mf)
    COL_PAV.objects.link(of); of.data.materials.append(MAT_GOLD)

    bm_p = bmesh.new()
    uv_l = bm_p.loops.layers.uv.verify()
    yf = -pd * 0.5 - 0.015
    corners = [(-pw*0.5, yf, -ph*0.5, 0, 0), (pw*0.5, yf, -ph*0.5, 1, 0), (pw*0.5, yf, ph*0.5, 1, 1), (-pw*0.5, yf, ph*0.5, 0, 1)]
    vs = [bm_p.verts.new(rot_m @ Vector((x, y, z))) for (x, y, z, _, _) in corners]
    f = bm_p.faces.new(vs)
    for lp, (_, _, _, u, v) in zip(f.loops, corners): lp[uv_l].uv = (u, v)
    mp = bpy.data.meshes.new("御书_坐石临流匾面")
    bm_p.to_mesh(mp); bm_p.free()
    op = bpy.data.objects.new("御书_坐石临流匾面", mp)
    COL_PAV.objects.link(op); op.data.materials.append(MAT_PLAQUE)

build_plaque()

# ==============================================================================
# 3. BUILD 02: RUSTIC WATERSIDE LITERATI STUDY "BAOPU CAOTANG" (抱朴草堂, X=-16.5, Y=-8.5)
# ==============================================================================
b_h_stn  = Batch("抱朴草堂_青石台基与栏杆", COL_HALL, MAT_MARBLE)
b_h_col  = Batch("抱朴草堂_朱红柱廊",       COL_HALL, MAT_CRIMSON, smooth=True)
b_h_brk  = Batch("抱朴草堂_磨砖山墙与槛墙", COL_HALL, MAT_BRICK)
b_h_dr   = Batch("抱朴草堂_枣红隔扇与窗棂", COL_HALL, MAT_JUJUBE)
b_h_pap  = Batch("抱朴草堂_糊窗高丽素纸",   COL_HALL, MAT_PAPER)
b_h_sug  = Batch("抱朴草堂_青绿额枋",       COL_HALL, MAT_SU_G)
b_h_tile = Batch("抱朴草堂_卷棚灰瓦屋顶",   COL_HALL, MAT_TILE)
b_h_rdg  = Batch("抱朴草堂_瓦垄与屋脊",     COL_HALL, MAT_RIDGE)

HX, HY = -17.0, -7.5
h_ph = 0.72; h_ch = 3.45; h_pw = 7.4; h_pl = 13.8
b_h_stn.box(HX - h_pw*0.5, HX + h_pw*0.5, HY - h_pl*0.5, HY + h_pl*0.5, -0.35, h_ph)
for k in range(4):
    b_h_stn.box(HX + h_pw*0.5 + k*0.32, HX + h_pw*0.5 + (k+1)*0.32, HY - 1.5, HY + 1.5, 0.0, h_ph*(1.0 - k/4.0))
hbys = [HY + dy for dy in (-5.6, -1.9, 1.9, 5.6)]
xf = HX + 2.85; xi = HX + 1.45; xb = HX - 2.85
for by in hbys:
    b_h_stn.box(xf-0.22, xf+0.22, by-0.22, by+0.22, h_ph, h_ph+0.10)
    b_h_col.cyl(xf, by, h_ph+0.08, h_ph+h_ch, 0.16, 0.14, segs=10)
    b_h_col.cyl(xb, by, h_ph, h_ph+h_ch, 0.16, 0.14, segs=10)
b_h_brk.box(xb, xi, hbys[0]-0.18, hbys[0]+0.18, h_ph, h_ph+h_ch+0.15)
b_h_brk.box(xb, xi, hbys[-1]-0.18, hbys[-1]+0.18, h_ph, h_ph+h_ch+0.15)
b_h_brk.box(xb-0.20, xb+0.20, hbys[0], hbys[-1], h_ph, h_ph+h_ch+0.15)
for k in range(3):
    ya, yb = hbys[k]+0.14, hbys[k+1]-0.14
    is_c = (k == 1)
    zb = h_ph if is_c else (h_ph + 0.92)
    if not is_c: b_h_brk.box(xi-0.16, xi+0.16, ya, yb, h_ph, zb)
    b_h_dr.box(xi-0.10, xi+0.10, ya, yb, h_ph+h_ch-0.42, h_ph+h_ch+0.15)
    b_h_pap.box(xi-0.02, xi-0.05, ya+0.06, yb-0.06, zb+0.08, h_ph+h_ch-0.44)
    for m in range(5):
        ym = ya + (yb - ya)*(m/4.0)
        b_h_dr.box(xi-0.07, xi+0.07, ym-0.035, ym+0.035, zb, h_ph+h_ch-0.42)
b_h_sug.box(xf-0.15, xf+0.15, hbys[0]-0.2, hbys[-1]+0.2, h_ph+h_ch-0.38, h_ph+h_ch+0.12)
# Roll-top gray-tile roof on Baopu Caotang (卷棚硬山灰瓦顶)
ze = h_ph + h_ch + 0.12; hr = 4.25; rise = 2.15
pts = [(HX + (-1.0+2.0*k/12.0)*hr, ze + rise*(math.cos((-1.0+2.0*k/12.0)*math.pi*0.5)**1.30)) for k in range(13)]
pts.append((HX+hr, ze-0.14)); pts.append((HX-hr, ze-0.14))
b_h_tile.quad_prism_y(pts, HY - 6.65, HY + 6.65)
for iy in range(-12, 13):
    ry = HY + iy * 0.52
    b_h_rdg.quad_prism_y([(px, pz+0.04) for (px, pz) in pts[:13]] + [(HX+hr, ze-0.05),(HX-hr, ze-0.05)], ry-0.03, ry+0.03)
for gy in (HY - 6.0, HY + 6.0):
    b_h_brk.quad_prism_y(pts, gy-0.18, gy+0.18)

# ==============================================================================
# 4. BUILD 03: BOUNDED LITERATI STREAM, FLOWING-CUP CHANNEL, ROCKERY & BRIDGES (66 m x 66 m!)
# ==============================================================================
b_gnd   = Batch("环境_苔藓青草园林基底",   COL_ENV, MAT_GROUND, smooth=True)
b_path  = Batch("环境_青石园路与流杯石坪", COL_ENV, MAT_PATH)
b_stn   = Batch("环境_曲桥拱桥与溪岸驳岸", COL_ENV, MAT_MARBLE)
b_wat   = Batch("环境_清溪碧涧与曲水渠面", COL_ENV, MAT_WATER)
b_foam  = Batch("环境_叠石飞瀑清泉水花",   COL_ENV, MAT_FOAM)
b_rbed  = Batch("环境_溪涧深色河床",       COL_ENV, MAT_RIVERBED)
b_rkd   = Batch("环境_青灰太湖叠石奇峰",   COL_ENV, MAT_ROCK_D, smooth=False)
b_rkl   = Batch("环境_房山峭石假山",       COL_ENV, MAT_ROCK_L, smooth=False)
b_bark  = Batch("环境_古松垂柳树干",       COL_ENV, MAT_BARK, smooth=True)
b_pine  = Batch("环境_古松云片松冠",       COL_ENV, MAT_PINE, smooth=False)
b_will  = Batch("环境_水岸垂柳叶幕",       COL_ENV, MAT_WILLOW, smooth=False)
b_bamb  = Batch("环境_亭畔翠竹苍叶",       COL_ENV, MAT_BAMBOO, smooth=False)

DX = 33.0  # 66 m x 66 m bounded museum diorama plinth!

# Sculpted winding terrain mesh where the stream channel is cleanly recessed below water Z=-0.12!
def stream_dist(x, y):
    """Signed distance to winding mountain stream running from NW rockery waterfall -> S/E around Lan Ting!"""
    # Centerline curve x_s(y) & y_s(x): flows from (-14, +24) -> (-6, +8) -> (-5, -8) -> (+8, -15) -> (+24, -18)
    pts = [
        (-16.0,  25.0, 3.2),
        (-10.5,  15.0, 4.2),
        ( -6.5,   4.5, 4.8),
        ( -5.5,  -7.5, 5.4),
        (  1.5, -14.5, 6.2),
        ( 13.0, -16.5, 6.5),
        ( 26.0, -15.5, 5.8),
        ( 33.0, -14.0, 5.5),
    ]
    best = 999.0
    for i in range(len(pts)-1):
        ax, ay, ar = pts[i]; bx, by, br = pts[i+1]
        vx, vy = bx - ax, by - ay
        l2 = vx*vx + vy*vy
        t = max(0.0, min(1.0, ((x - ax)*vx + (y - ay)*vy) / l2))
        px, py = ax + t*vx, ay + t*vy
        rr = ar + t*(br - ar)
        d = math.hypot(x - px, y - py) - rr
        if d < best: best = d
    return best

def terrain_z(x, y):
    d = stream_dist(x, y)
    if d < -0.5:
        return -0.38
    elif d < 1.2:
        t = (d + 0.5) / 1.7
        return -0.38 + 0.38 * (t * t * (3.0 - 2.0 * t))
    # Gentle scenic earthen mounds on North/East rockery flank behind Lan Ting (strictly clamped Z >= -0.40!)
    mound = 0.0
    # North-West waterfall mound & North-East pine mound
    for mx, my, mr, mh in [(-18.0, 22.0, 14.0, 3.6), (18.0, 20.0, 15.0, 3.2), (24.0, 2.0, 11.0, 1.8)]:
        dist = math.hypot(x - mx, y - my)
        if dist < mr:
            mound += mh * (math.cos((dist / mr) * math.pi * 0.5) ** 1.6)
    # Taper mound smoothly to 0 near outer diorama border & near Lan Ting / Baopu Caotang footprints!
    edge_d = min(DX - abs(x), DX - abs(y))
    edge_f = min(1.0, max(0.0, (edge_d - 1.0) / 4.5))
    pav_d = math.hypot(x - PX, y - PY)
    pav_f = min(1.0, max(0.0, (pav_d - 8.5) / 4.5))
    return max(-0.40, mound * edge_f * pav_f)

# Build watertight bounded terrain block (top surface + solid -0.52 m skirt!)
NG = 44
xs = [-DX + 2.0*DX*(i/NG) for i in range(NG+1)]
ys = [-DX + 2.0*DX*(j/NG) for j in range(NG+1)]
gv = []
for i, x in enumerate(xs):
    row = []
    for j, y in enumerate(ys):
        row.append(b_gnd.bm.verts.new((x, y, terrain_z(x, y))))
    gv.append(row)
for i in range(NG):
    for j in range(NG):
        b_gnd.bm.faces.new((gv[i][j], gv[i+1][j], gv[i+1][j+1], gv[i][j+1]))
# Solid dark base slab beneath water & terrain + crisp carved white-marble outer diorama curb!
b_rbed.box(-DX, DX, -DX, DX, -0.52, -0.34)
b_wat.box(-DX + 0.4, DX - 0.4, -DX + 0.4, DX - 0.4, -0.22, -0.11)  # Continuous water plane naturally revealed ONLY in recessed stream!
b_stn.box(-DX-0.4, DX+0.4, -DX-0.4, -DX, -0.55, 0.05)
b_stn.box(-DX-0.4, DX+0.4,  DX, DX+0.4,  -0.55, 0.05)
b_stn.box(-DX-0.4, -DX,    -DX, DX,      -0.55, 0.05)
b_stn.box( DX, DX+0.4,     -DX, DX,      -0.55, 0.05)

# Iconic Carved Stone Flowing-Cup Water Channel ("曲水流觞石渠") right south-east of Lan Ting terrace!
b_path.box(PX - 7.8, PX + 7.8, PY - 9.8, PY + 7.8, -0.02, 0.05)
# Meandering raised carved white-marble cup-floating stone trough (S-curved stone rim + shimmering blue water trough!)
cup_pts = [(PX - 5.2, PY - 6.8), (PX - 2.6, PY - 8.4), (PX + 0.4, PY - 7.1), (PX + 3.4, PY - 8.6), (PX + 6.2, PY - 7.2)]
for i in range(len(cup_pts)-1):
    p0 = Vector((cup_pts[i][0], cup_pts[i][1], 0.14))
    p1 = Vector((cup_pts[i+1][0], cup_pts[i+1][1], 0.14))
    dv = p1 - p0; L = dv.length; ang = math.atan2(dv.y, dv.x)
    # Stone trough outer walls + glistening water ribbon down center!
    m_s = Matrix.Translation((p0+p1)*0.5) @ Matrix.Rotation(ang, 4, 'Z') @ Matrix.Diagonal((L + 0.5, 1.25, 0.24, 1.0))
    bmesh.ops.create_cube(b_stn.bm, size=1.0, matrix=m_s)
    m_w = Matrix.Translation((p0+p1)*0.5 + Vector((0,0,0.06))) @ Matrix.Rotation(ang, 4, 'Z') @ Matrix.Diagonal((L + 0.3, 0.68, 0.16, 1.0))
    bmesh.ops.create_cube(b_wat.bm, size=1.0, matrix=m_w)

# Winding flagstone paths connecting South bank -> Zigzag Bridge -> Lan Ting -> Baopu Caotang
b_path.box(1.2, 5.0, -DX, -20.5, -0.02, 0.05)
b_path.box(-14.5, -10.5, -13.5, -4.5, -0.02, 0.05)

# 1) GRACEFUL 3-SEGMENT ZIGZAG WHITE-MARBLE BRIDGE (三折曲桥 crossing Southern stream toward Lan Ting!)
zz_pts = [(3.0, -22.5), (0.8, -16.8), (5.2, -12.6), (4.5, -7.2)]
for i in range(len(zz_pts)-1):
    p0 = Vector((zz_pts[i][0], zz_pts[i][1], 0.36))
    p1 = Vector((zz_pts[i+1][0], zz_pts[i+1][1], 0.36))
    dv = p1 - p0; L = dv.length; ang = math.atan2(dv.y, dv.x)
    m_d = Matrix.Translation((p0+p1)*0.5) @ Matrix.Rotation(ang, 4, 'Z') @ Matrix.Diagonal((L + 0.4, 2.25, 0.22, 1.0))
    bmesh.ops.create_cube(b_stn.bm, size=1.0, matrix=m_d)
    # Bridge piers down to riverbed
    b_stn.box(p0.x - 0.35, p0.x + 0.35, p0.y - 0.35, p0.y + 0.35, -0.40, 0.36)
    # Low stone side curbs & newel posts
    n_perp = Vector((-math.sin(ang), math.cos(ang), 0.0))
    for sgn in (-1.0, 1.0):
        off = n_perp * (sgn * 1.02)
        b_stn.line_taper(p0 + off + Vector((0,0,0.45)), p1 + off + Vector((0,0,0.45)), 0.07, 0.07, segs=6)
        b_stn.box(p0.x+off.x-0.11, p0.x+off.x+0.11, p0.y+off.y-0.11, p0.y+off.y+0.11, 0.36, 1.02)
        b_stn.sphere(p0.x+off.x, p0.y+off.y, 1.08, 0.10, 0.10, 0.10, sub=1)

# 2) SINGLE-ARCH WHITE MARBLE FOOTBRIDGE connecting Baopu Caotang (West) -> Lan Ting Island!
def build_west_arch_bridge(x0, x1, yc, half_w=1.65):
    xc = 0.5*(x0+x1); span = x1 - x0
    def zt(x):
        t = max(0.0, min(1.0, (x - x0)/span))
        return 0.06 + 1.15 * (math.sin(t * math.pi) ** 1.15)
    def zb(x):
        dx = abs(x - xc); r = 3.2
        if dx < r: return -0.05 + math.sqrt(max(0.0, r*r - dx*dx)) * 0.38
        return -0.38
    N = 18
    for k in range(N):
        xa = x0 + span*(k/N); xb = x0 + span*((k+1)/N)
        za_t, zb_t = zt(xa), zt(xb); za_b, zb_b = zb(xa), zb(xb)
        b_stn.quad_prism_y([(xa, za_b),(xb, zb_b),(xb, zb_t),(xa, za_t)], yc - half_w, yc + half_w)
        for sy in (yc - half_w + 0.12, yc + half_w - 0.12):
            b_stn.quad_prism_y([(xa, za_t-0.04),(xb, zb_t-0.04),(xb, zb_t+0.72),(xa, za_t+0.72)], sy-0.08, sy+0.08)
    for k in range(5):
        px = x0 + span*(k/4.0); pz = zt(px)
        for sy in (yc - half_w + 0.12, yc + half_w - 0.12):
            b_stn.box(px-0.11, px+0.11, sy-0.11, sy+0.11, pz, pz+0.96)
            b_stn.sphere(px, sy, pz+1.02, 0.10, 0.10, 0.10, sub=1)

build_west_arch_bridge(-12.5, -0.5, -4.0, half_w=1.65)

# 3) SCULPTED LAYERED ROCKERY PEAKS ("奇石峭列") & WATERFALL CASCADE (ALL Z >= -0.40!)
rng = random.Random(174406)
rock_clusters = [
    # Dramatic NW Waterfall Gorge Rockery flanking stream headwaters
    (-19.5, 21.0, 4.2, 3.6, 5.4), (-13.5, 24.5, 3.8, 3.2, 4.8), (-23.0, 14.5, 3.4, 3.0, 3.9),
    ( -7.5, 22.5, 3.6, 3.2, 4.2), (-15.5, 16.0, 2.4, 2.2, 2.8),
    # NE Rockery Backdrop behind Lan Ting
    ( 16.5, 19.5, 4.4, 3.6, 5.0), ( 22.5, 13.5, 3.8, 3.4, 4.2), ( 11.5, 17.5, 2.8, 2.5, 3.2),
    # Waterside Taihu accent boulders ("坐石临流" stepping stones & bridge rocks!)
    ( -1.5, -19.5, 1.8, 1.4, 1.9), (  8.8, -10.5, 1.6, 1.3, 1.8), ( 15.5,  -7.5, 2.4, 2.0, 2.6),
    ( 22.5,  -5.0, 2.8, 2.4, 3.1), (-24.0, -18.0, 2.2, 1.8, 2.4), ( -9.0,  11.5, 2.0, 1.6, 2.1),
]
for idx, (rx, ry, sx, sy, sz) in enumerate(rock_clusters):
    gz = max(0.0, terrain_z(rx, ry))
    target_b = b_rkd if idx % 2 == 0 else b_rkl
    target_b.organic_blob(rx, ry, gz + sz*0.36, sx, sy, sz*0.52, rng, sub=2, jagged=0.24)
    target_b.organic_blob(rx + rng.uniform(-0.8,0.8), ry + rng.uniform(-0.8,0.8), gz + sz*0.72, sx*0.65, sy*0.62, sz*0.42, rng, sub=1, jagged=0.22)

# Subtle cascading white waterfall ribbons pouring from NW rockery gorge into headwater stream!
b_foam.quad_prism_y([(-15.5, 2.2), (-12.5, 2.2), (-11.0, -0.10), (-14.2, -0.10)], 19.5, 22.0)

# 4) SCULPTED ANCIENT PINES, WATERSIDE WEEPING WILLOWS & SLENDER BAMBOO CLUSTERS (ALL Z >= -0.40!)
def add_pine(x, y, sc=1.0):
    gz = max(0.0, terrain_z(x, y))
    lx, ly = rng.uniform(-0.35,0.35)*sc, rng.uniform(-0.35,0.35)*sc
    p0 = (x, y, max(-0.35, gz - 0.15))
    p1 = (x + lx*0.4, y + ly*0.4, gz + 2.4*sc)
    p2 = (x + lx*0.9, y + ly*0.8, gz + 4.9*sc)
    p3 = (x + lx*0.6, y + ly*0.6, gz + 6.9*sc)
    b_bark.line_taper(p0, p1, 0.28*sc, 0.21*sc, segs=6)
    b_bark.line_taper(p1, p2, 0.21*sc, 0.14*sc, segs=6)
    b_bark.line_taper(p2, p3, 0.14*sc, 0.07*sc, segs=5)
    for k in range(4):
        ang = 2.0 * math.pi * k / 4.0 + rng.uniform(-0.35, 0.35)
        bx = p2[0] + math.cos(ang) * 2.0 * sc; by = p2[1] + math.sin(ang) * 2.0 * sc
        bz = gz + (4.2 + 0.58 * k) * sc
        b_bark.line_taper((p2[0], p2[1], bz - 0.5*sc), (bx, by, bz), 0.09*sc, 0.04*sc, segs=5)
        b_pine.organic_blob(bx, by, bz + 0.2*sc, 1.9*sc, 1.8*sc, 0.56*sc, rng, sub=2, jagged=0.16)
    b_pine.organic_blob(p3[0], p3[1], p3[2] + 0.3*sc, 2.0*sc, 1.9*sc, 0.62*sc, rng, sub=2, jagged=0.16)

def add_willow(x, y, lx, ly, sc=1.0):
    gz = max(0.0, terrain_z(x, y))
    p0 = (x, y, max(-0.35, gz - 0.12))
    p1 = (x + lx*0.45*sc, y + ly*0.45*sc, gz + 2.3*sc)
    p2 = (x + lx*sc,      y + ly*sc,      gz + 4.4*sc)
    b_bark.line_taper(p0, p1, 0.23*sc, 0.15*sc, segs=6)
    b_bark.line_taper(p1, p2, 0.15*sc, 0.07*sc, segs=5)
    for k in range(5):
        ang = 2.0 * math.pi * k / 5.0 + rng.uniform(-0.35, 0.35)
        wx = p2[0] + math.cos(ang) * 1.85 * sc; wy = p2[1] + math.sin(ang) * 1.85 * sc
        b_will.organic_blob(wx, wy, p2[2] - 0.85*sc, 1.25*sc, 1.20*sc, 1.85*sc, rng, sub=2, jagged=0.16)
    b_will.organic_blob(p2[0], p2[1], p2[2] + 0.35*sc, 1.90*sc, 1.80*sc, 0.90*sc, rng, sub=2, jagged=0.16)

def add_bamboo_grove(cx, cy):
    gz = max(0.0, terrain_z(cx, cy))
    for k in range(7):
        bx = cx + rng.uniform(-1.6, 1.6); by = cy + rng.uniform(-1.6, 1.6)
        bh = rng.uniform(4.2, 6.2)
        b_bamb.line_taper((bx, by, gz - 0.1), (bx + rng.uniform(-0.3,0.3), by + rng.uniform(-0.3,0.3), gz + bh), 0.06, 0.025, segs=5)
        b_bamb.organic_blob(bx, by, gz + bh - 0.6, 0.95, 0.95, 1.15, rng, sub=1, jagged=0.20)

# Ancient pines crowning the rocky hills behind Lan Ting & Baopu Caotang
for px, py, ps in [
    (-22.0, 23.0, 1.22), (-10.0, 26.5, 1.15), ( 15.0, 24.0, 1.25),
    ( 24.5, 16.5, 1.18), ( 26.0,  3.5, 1.10), (-26.0,  6.5, 1.12),
    (-24.5,-21.5, 1.05),
]:
    add_pine(px, py, ps)

# Graceful weeping willows framing the stream banks (clear sightline to Lan Ting & plaque!)
for wx, wy, lx, ly, ws in [
    ( -7.5, -21.0,  0.6,  0.4, 1.02), ( 16.5, -23.5, -0.3,  0.6, 1.05),
    ( 25.0, -23.0, -0.4,  0.5, 0.98), (-14.0,   4.5,  0.6, -0.3, 0.94),
]:
    add_willow(wx, wy, lx, ly, ws)

# Secluded literati bamboo groves beside Lan Ting & Baopu Caotang (echoing Wang Xizhi's "茂林修竹"!)
for bx, by in [(14.0, 10.5), (-22.5, -2.5), (12.5, -3.5)]:
    add_bamboo_grove(bx, by)

for b in (b_p_mar, b_p_col, b_p_stl, b_p_sug, b_p_sub, b_p_tile, b_p_rdg, b_p_grn, b_p_gld, b_p_wd,
          b_h_stn, b_h_col, b_h_brk, b_h_dr, b_h_pap, b_h_sug, b_h_tile, b_h_rdg,
          b_gnd, b_path, b_stn, b_wat, b_foam, b_rbed, b_rkd, b_rkl, b_bark, b_pine, b_will, b_bamb):
    b.finalize()

# ==============================================================================
# 5. HERO DISTANT CONTEXT (EXCLUDED FROM GLB!) & GOLDEN AUTUMN SKY
# ==============================================================================
MAT_HERO_GND  = solid_mat("远景园林草坡",     (0.095, 0.118, 0.068), rough=0.95)
MAT_HERO_HILL = solid_mat("远景西山黛青远岫", (0.080, 0.102, 0.112), rough=0.94)
b_hg = Batch("远景大地", COL_HERO, MAT_HERO_GND)
b_hg.box(-420.0, 420.0, -420.0, 420.0, -0.70, -0.53)
b_hg.finalize()

b_hh = Batch("远景西山丘陵", COL_HERO, MAT_HERO_HILL, smooth=True)
grid = []
for ix in range(17):
    tx = -1.0 + 2.0 * (ix / 16.0)
    row = []
    for iy in range(13):
        ty = iy / 12.0
        hx = tx * 300.0
        hy = 75.0 + ty * 200.0
        h = -0.53 + (math.sin(ty * math.pi) ** 1.8) * (18.0 + 10.0 * math.cos(tx * 2.4 + 0.5) + 5.0 * math.sin(tx * 5.2))
        row.append(b_hh.bm.verts.new((hx, hy, h)))
    grid.append(row)
for ix in range(16):
    for iy in range(12):
        b_hh.bm.faces.new((grid[ix][iy], grid[ix+1][iy], grid[ix+1][iy+1], grid[ix][iy+1]))
b_hh.finalize()

world = bpy.data.worlds.new("圆明园清秋晴空")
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
w_sky.ozone_density = 1.4
w_bg.inputs["Strength"].default_value = 0.88
wnt.links.new(w_sky.outputs["Color"], w_bg.inputs["Color"])
wnt.links.new(w_bg.outputs["Background"], w_out.inputs["Surface"])

# ==============================================================================
# 6. CAMERAS, SAVE BLEND, EXPORT FULL-ENV GLB & RENDER 4 OPTIX VIEWS
# ==============================================================================
def set_cam(name, loc, target, ctype='PERSP', lens=35.0, ortho_scale=78.0):
    cd = bpy.data.cameras.new(name)
    cd.type = ctype
    if ctype == 'PERSP': cd.lens = lens
    else: cd.ortho_scale = ortho_scale
    cd.clip_end = 1000.0
    co = bpy.data.objects.new(name, cd)
    co.location = Vector(loc)
    co.rotation_euler = (Vector(target) - co.location).to_track_quat('-Z', 'Y').to_euler()
    COL_CAM.objects.link(co)
    return co

# Poetic elevated Southwest Hero framing: Zigzag Bridge + Stream + Flowing-Cup Channel + Octagonal Lan Ting + Baopu Caotang + Rockery Waterfall!
cam_hero    = set_cam("Cam_Hero_坐石临流全环境", (-32.0, -56.0, 26.5), (0.0,  0.0, 3.8), 'PERSP', lens=36.0)
cam_front   = set_cam("Cam_正南立面",            (0.0,   -95.0,  6.5), (0.0,  0.0, 6.5), 'ORTHO', ortho_scale=76.0)
cam_side    = set_cam("Cam_正东侧面",            (95.0,    0.0,  6.5), (0.0,  0.0, 6.5), 'ORTHO', ortho_scale=76.0)
cam_oblique = set_cam("Cam_西南斜俯视",          (-58.0, -58.0, 52.0), (0.0,  0.0, 3.0), 'ORTHO', ortho_scale=88.0)

blend_out = os.path.join(HERE, "坐石临流_全环境_v01.blend")
bpy.ops.wm.save_as_mainfile(filepath=blend_out)
print("Saved Zuoshi Linliu v0.1 blend:", blend_out)

bpy.ops.object.select_all(action='DESELECT')
total_tris = 0
for cname in [COL_PAV.name, COL_HALL.name, COL_ENV.name]:
    c = bpy.data.collections[cname]
    for o in c.objects:
        if o.type == 'MESH':
            o.select_set(True)
            total_tris += sum(len(p.vertices) - 2 for p in o.data.polygons)

glb_out = os.path.join(HERE, "zuoshilinliu.glb")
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

raw_dir = os.environ.get("ZUOSHI_V01_RAW", os.path.join(HERE, "renders_raw"))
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
print("Rendered Zuoshi Linliu v0.1 hero.png (2940x1912)")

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
    print(f"Rendered Zuoshi Linliu v0.1 {name}.png (1920x1200)")
print("ZUOSHI LINLIU V01 COMPLETE!")
