"""
圆明园长春园「狮子林」v0.1 全环境一体化参数化建模、GLB 导出与四视角渲染脚本（长春园中式名园三维第一景！）
Grounded in Qianlong's 1772 1:20 scale imperial imitation of Suzhou's Lion Grove ("长春园狮子林十六景") +
Yangshi Lei archives & Changchunyuan archaeological surveys:
- Signature Sixteen-Views Landmarks included inside `shizilin.glb` (<= 7 MB uncompressed Y-up!):
  1. "Najing Tang" (纳景堂, North lakeside 5-bay single-eave gray-tile xieshan main hall on overhanging stone deck, plaque 「林子獅」)
  2. "Qingbi Ge" (清閟阁, West bank 3-bay 2-story literati painting/book pavilion honoring Ni Zan, connected via winding waterside gallery 曲廊)
  3. Iconic Taihu Stone Rockery Labyrinth (太湖石假山迷宫 — multi-tiered craggy limestone peaks, winding stone steps 磴道, grotto arch 云林石室) crowned by Hexagonal Peak Pavilion "Zhanfeng Ting" (六角攒尖占峰亭!)
  4. Curved White Marble Rainbow Bridge "Hongqiao" (虹桥) arching gracefully across the mirror lake
  5. Moored Waterside Stone & Timber Garden Boat Pavilion "Huafang" (画舫) on the southwest willow shore
  6. Distinct Jiangnan-Imperial whitewashed-plaster & charcoal-gray-tile enclosure walls (粉墙黛瓦), autumn crimson maples (秋枫), weeping willows (垂柳), gnarled pines (古松) & slender bamboo (翠竹) on a bounded 76 m x 72 m stone-curbed plinth (Z in [-0.55, 0.0], all Z >= -0.40 clamped!)

Outputs under shizilin/scene-v01/:
- 长春园狮子林_全环境_v01.blend
- shizilin.glb
- renders/shizilin-{hero,front,side,oblique}.webp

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
    plaque_path = os.path.join(TEX_DIR, "plaque_shizilin.png")
    if os.path.exists(plaque_path):
        return plaque_path
    code = f"""
from PIL import Image, ImageDraw, ImageFont
W, H = 1024, 400
im = Image.new("RGB", (W, H), (22, 34, 54))
d = ImageDraw.Draw(im)
d.rectangle([0, 0, W-1, H-1], outline=(208, 166, 70), width=22)
d.rectangle([30, 30, W-31, H-31], outline=(176, 138, 54), width=6)
font = ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc", 184, index=3)
text = "林子獅"
margin_x = 136
step = (W - 2 * margin_x) / len(text)
for idx, ch in enumerate(text):
    bb = d.textbbox((0, 0), ch, font=font)
    cw, chh = bb[2] - bb[0], bb[3] - bb[1]
    cx = margin_x + (idx + 0.5) * step - cw * 0.5 - bb[0]
    cy = H * 0.53 - chh * 0.5 - bb[1]
    d.text((cx + 4, cy + 4), ch, font=font, fill=(10, 14, 22))
    d.text((cx, cy), ch, font=font, fill=(244, 210, 118))
d.rectangle([W//2 - 24, 46, W//2 + 24, 106], fill=(172, 36, 26))
im.save({plaque_path!r})
"""
    subprocess.run(["python3", "-c", code], check=True)
    return plaque_path

PLAQUE_TEX = ensure_textures()

# ==============================================================================
# 1. CLEAN SCENE, CYCLES OPTIX GPU & JIANGNAN-IMPERIAL MATERIALS (粉墙黛瓦!)
# ==============================================================================
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.name = "长春园·狮子林全环境精模 v0.1"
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

COL_HALL = make_col("01 纳景堂清閟阁与临水曲廊")
COL_PEAK = make_col("02 太湖石假山迷宫与峰巅占峰亭")
COL_BOAT = make_col("03 虹桥与西南临水画舫")
COL_ENV  = make_col("04 碧湖粉墙黛瓦与秋枫垂柳古松 · 纳入GLB")
COL_HERO = make_col("09 远景长春园山林 · 渲染用")
COL_CAM  = make_col("07 审阅与渲染相机")

def solid_mat(name, color, rough=0.82, metallic=0.0):
    m = bpy.data.materials.new(name)
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metallic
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

MAT_PLASTER  = solid_mat("江南粉墙_素雅白灰墙",   (0.60, 0.57, 0.51), rough=0.88)
MAT_STONE    = solid_mat("青白石_台基虹桥与石舫", (0.50, 0.49, 0.45), rough=0.72)
MAT_CHESTNUT = solid_mat("江南园林_深栗红木柱",   (0.15, 0.032, 0.020), rough=0.50)
MAT_WOOD_D   = solid_mat("楠木深褐隔扇窗棂",      (0.095, 0.030, 0.018), rough=0.58)
MAT_PAPER    = solid_mat("糊窗高丽素纸",          (0.66, 0.61, 0.51), rough=0.88)
MAT_SU_G     = solid_mat("苏式彩画_石绿额枋",     (0.040, 0.155, 0.105), rough=0.60)
MAT_SU_B     = solid_mat("苏式彩画_石青斗栱带",   (0.036, 0.080, 0.165), rough=0.60)
MAT_GOLD     = solid_mat("鎏金亭刹与匾框",        (0.76, 0.50, 0.10), rough=0.28, metallic=0.85)
MAT_TILE     = solid_mat("江南黛瓦_深青灰筒瓦",   (0.048, 0.052, 0.058), rough=0.60)
MAT_RIDGE    = solid_mat("黛瓦屋脊与筒瓦垄",      (0.032, 0.035, 0.040), rough=0.56)
MAT_PLAQUE   = img_mat("御书_狮子林匾面",         PLAQUE_TEX, rough=0.42)
MAT_PAVE     = solid_mat("庭院青砖墁地",          (0.115, 0.120, 0.122), rough=0.90)
MAT_GROUND   = solid_mat("园林青草苔藓坡地",      (0.082, 0.125, 0.055), rough=0.94)
MAT_WATER    = solid_mat("狮子林碧湖反光水面",    (0.012, 0.044, 0.054), rough=0.05)
MAT_RIVERBED = solid_mat("湖底深色石床",          (0.030, 0.044, 0.040), rough=0.95)
MAT_TAIHU_D  = solid_mat("太湖石迷宫_青灰奇峰",   (0.078, 0.080, 0.076), rough=0.88)
MAT_TAIHU_L  = solid_mat("太湖石迷宫_浅灰峭石",   (0.145, 0.142, 0.132), rough=0.84)
MAT_BARK     = solid_mat("古松垂柳枫树树干",      (0.10, 0.068, 0.045), rough=0.92)
MAT_PINE     = solid_mat("古松墨绿云片冠",        (0.028, 0.062, 0.030), rough=0.88)
MAT_WILLOW   = solid_mat("水岸青翠垂柳叶幕",      (0.072, 0.115, 0.036), rough=0.86)
MAT_MAPLE    = solid_mat("假山深秋丹枫红叶",      (0.36, 0.032, 0.012), rough=0.82)
MAT_BAMBOO   = solid_mat("粉墙翠竹苍叶",          (0.046, 0.115, 0.034), rough=0.80)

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

# Shared material batches
b_plst = Batch("狮子林_江南粉墙白灰墙体", COL_ENV,  MAT_PLASTER)
b_stn  = Batch("狮子林_青白石台基虹桥石舫",COL_BOAT, MAT_STONE)
b_col  = Batch("狮子林_栗红木构柱廊",     COL_HALL, MAT_CHESTNUT, smooth=True)
b_wood = Batch("狮子林_楠木隔扇门窗与廊槛",COL_HALL, MAT_WOOD_D)
b_pap  = Batch("狮子林_糊窗高丽素纸",     COL_HALL, MAT_PAPER)
b_sug  = Batch("狮子林_石绿苏式彩画额枋", COL_HALL, MAT_SU_G)
b_sub  = Batch("狮子林_石青斗栱平板枋",   COL_HALL, MAT_SU_B)
b_gold = Batch("狮子林_鎏金亭刹与匾框",   COL_PEAK, MAT_GOLD, smooth=True)
b_tile = Batch("狮子林_江南黛瓦筒瓦屋面", COL_HALL, MAT_TILE, smooth=True)
b_rdg  = Batch("狮子林_黛瓦正脊垂脊与瓦垄",COL_HALL, MAT_RIDGE)
b_pave = Batch("狮子林_青砖墁地与园路",   COL_ENV,  MAT_PAVE)
b_gnd  = Batch("狮子林_苔藓青草湖岸基底", COL_ENV,  MAT_GROUND, smooth=True)
b_wat  = Batch("狮子林_镜湖反光水面",     COL_ENV,  MAT_WATER)
b_rbed = Batch("狮子林_湖底深色石床",     COL_ENV,  MAT_RIVERBED)
b_rkd  = Batch("狮子林_太湖叠石迷宫深峰", COL_PEAK, MAT_TAIHU_D, smooth=False)
b_rkl  = Batch("狮子林_太湖叠石迷宫峭石", COL_PEAK, MAT_TAIHU_L, smooth=False)
b_bark = Batch("狮子林_古松垂柳枫树树干", COL_ENV,  MAT_BARK, smooth=True)
b_pine = Batch("狮子林_古松云片冠",       COL_ENV,  MAT_PINE, smooth=False)
b_will = Batch("狮子林_水岸垂柳叶幕",     COL_ENV,  MAT_WILLOW, smooth=False)
b_mapl = Batch("狮子林_深秋丹枫红叶冠",   COL_ENV,  MAT_MAPLE, smooth=False)
b_bamb = Batch("狮子林_粉墙翠竹苍叶",     COL_ENV,  MAT_BAMBOO, smooth=False)

def build_curved_roof(xc, yc, hx, hy, rx, z_eave, z_ridge, lift=0.42):
    def rz(lx, ly):
        ax, ay = abs(lx), abs(ly)
        ux = max(0.0, (ax - rx) / max(0.1, hx - rx))
        uy = ay / max(0.1, hy)
        u = min(1.0, max(ux, uy))
        z = z_eave + (z_ridge - z_eave) * ((1.0 - u) ** 1.40)
        cx = max(0.0, (ax - (hx - 2.4)) / 2.4)
        cy = max(0.0, (ay - (hy - 2.4)) / 2.4)
        return z + lift * (cx * cy) ** 1.6

    NX, NY = 18, 12
    xs = [-hx + 2.0*hx*(i/NX) for i in range(NX+1)]
    ys = [-hy + 2.0*hy*(j/NY) for j in range(NY+1)]
    tv, bv = {}, {}
    for i, lx in enumerate(xs):
        for j, ly in enumerate(ys):
            z = rz(lx, ly)
            tv[(i,j)] = b_tile.bm.verts.new((xc+lx, yc+ly, z))
            bv[(i,j)] = b_tile.bm.verts.new((xc+lx, yc+ly, z-0.15))
    for i in range(NX):
        for j in range(NY):
            b_tile.bm.faces.new((tv[(i,j)], tv[(i+1,j)], tv[(i+1,j+1)], tv[(i,j+1)]))
            b_tile.bm.faces.new((bv[(i,j)], bv[(i,j+1)], bv[(i+1,j+1)], bv[(i+1,j)]))
    for i in range(NX):
        b_tile.bm.faces.new((bv[(i,0)], bv[(i+1,0)], tv[(i+1,0)], tv[(i,0)]))
        b_tile.bm.faces.new((bv[(i,NY)], tv[(i,NY)], tv[(i+1,NY)], bv[(i+1,NY)]))
    for j in range(NY):
        b_tile.bm.faces.new((bv[(0,j)], tv[(0,j)], tv[(0,j+1)], bv[(0,j+1)]))
        b_tile.bm.faces.new((bv[(NX,j)], bv[(NX,j+1)], tv[(NX,j+1)], tv[(NX,j)]))
    step = 0.58
    lx = -hx + 0.45
    while lx <= hx - 0.45:
        for sgny in (-1.0, 1.0):
            pts = []
            for k in range(7):
                ly = sgny * (0.1 + (hy - 0.1)*(k/6.0))
                if abs(ly)/hy >= max(0.0, (abs(lx)-rx)/max(0.1, hx-rx)) - 0.03:
                    pts.append((xc+lx, yc+ly, rz(lx, ly) + 0.04))
            for p in range(len(pts)-1):
                b_rdg.line_taper(pts[p], pts[p+1], 0.04, 0.04, segs=4)
        lx += step
    b_rdg.box(xc-rx, xc+rx, yc-0.16, yc+0.16, z_ridge-0.06, z_ridge+0.38)
    for sx in (-1.0, 1.0):
        b_rdg.box(xc+sx*rx-0.18, xc+sx*rx+0.18, yc-0.18, yc+0.18, z_ridge+0.18, z_ridge+0.88)
        for sy in (-1.0, 1.0):
            hpts = [(xc+sx*(rx+(hx-rx)*(k/6.0)), yc+sy*(hy*(k/6.0)), rz(sx*(rx+(hx-rx)*(k/6.0)), sy*(hy*(k/6.0)))+0.11) for k in range(7)]
            for k in range(6): b_rdg.line_taper(hpts[k], hpts[k+1], 0.11, 0.085, segs=5)

# ==============================================================================
# 2. BUILD 01: "NAJING TANG" (纳景堂, Y=+19.5) + "QINGBI GE" (清閟阁, X=-23.5, Y=+8.5) + CORRIDOR
# ==============================================================================
# 1) Najing Tang (5 bays overlooking the central lake, overhanging waterside marble terrace + plaque 「林子獅」!)
NY_H = 19.5; n_ph = 1.08; n_ch = 4.45
b_stn.box(-12.5, 12.5, NY_H - 7.4, NY_H + 5.8, -0.35, n_ph)
# Overhanging waterside viewing balcony with white marble balustrade facing South lake
b_stn.box(-12.3, -2.5, NY_H - 7.25, NY_H - 7.12, n_ph, n_ph + 0.78)
b_stn.box(  2.5, 12.3, NY_H - 7.25, NY_H - 7.12, n_ph, n_ph + 0.78)
for px in (-12.2, -9.0, -5.8, -2.6, 2.6, 5.8, 9.0, 12.2):
    b_stn.box(px-0.11, px+0.11, NY_H-7.32, NY_H-7.08, n_ph, n_ph+0.98)
    b_stn.sphere(px, NY_H-7.20, n_ph+1.04, 0.10, 0.10, 0.10, sub=1)
for k in range(4):
    b_stn.box(-2.4, 2.4, NY_H - 7.4 - (k+1)*0.34, NY_H - 7.4 - k*0.34, -0.10, n_ph*(1.0 - k/4.0))

nxs = [-10.0, -6.2, -2.4, 2.4, 6.2, 10.0]
for x in nxs:
    b_stn.box(x-0.28, x+0.28, NY_H-4.8-0.28, NY_H-4.8+0.28, n_ph, n_ph+0.12)
    b_col.cyl(x, NY_H-4.8, n_ph+0.10, n_ph+n_ch, 0.21, 0.19, segs=10)
    b_col.cyl(x, NY_H+4.6, n_ph, n_ph+n_ch, 0.21, 0.19, segs=10)
# Jiangnan whitewashed-plaster gable & rear walls (粉墙!)
b_plst.box(nxs[0]-0.24, nxs[0]+0.24, NY_H-3.3, NY_H+4.6, n_ph, n_ph+n_ch+0.25)
b_plst.box(nxs[-1]-0.24, nxs[-1]+0.24, NY_H-3.3, NY_H+4.6, n_ph, n_ph+n_ch+0.25)
b_plst.box(nxs[0], nxs[-1], NY_H+4.4, NY_H+4.8, n_ph, n_ph+n_ch+0.25)
# Front delicate Nanmu lattice doors & windows overlooking the lake
for k in range(5):
    xa, xb = nxs[k]+0.16, nxs[k+1]-0.16
    is_c = (1 <= k <= 3)
    zb = n_ph if is_c else (n_ph + 1.05)
    if not is_c: b_plst.box(xa, xb, NY_H-3.45, NY_H-3.15, n_ph, zb)
    b_wood.box(xa, xb, NY_H-3.38, NY_H-3.22, n_ph+n_ch-0.46, n_ph+n_ch+0.18)
    b_pap.box(xa+0.08, xb-0.08, NY_H-3.22, NY_H-3.18, zb+0.08, n_ph+n_ch-0.48)
    for m in range(5):
        xm = xa + (xb - xa)*(m/4.0)
        b_wood.box(xm-0.045, xm+0.045, NY_H-3.36, NY_H-3.24, zb, n_ph+n_ch-0.46)
b_sug.box(nxs[0]-0.2, nxs[-1]+0.2, NY_H-5.0, NY_H+4.8, n_ph+n_ch-0.48, n_ph+n_ch)
b_sub.box(nxs[0]-0.4, nxs[-1]+0.4, NY_H-5.2, NY_H+5.0, n_ph+n_ch, n_ph+n_ch+0.46)
build_curved_roof(0.0, NY_H, 12.2, 6.8, 6.2, n_ph+n_ch+0.40, n_ph+n_ch+4.25, lift=0.52)

# Imperial Plaque 「林子獅」 hung cleanly in full sunlight under the South center bay eave of Najing Tang!
def build_shizilin_plaque():
    pw, ph, pd = 2.75, 1.08, 0.10
    py = NY_H - 5.38
    pz = n_ph + n_ch - 0.62
    rot_m = Matrix.Translation((0.0, py, pz)) @ Matrix.Rotation(math.radians(-11.0), 4, 'X')
    bm_f = bmesh.new()
    bmesh.ops.create_cube(bm_f, size=1.0, matrix=rot_m @ Matrix.Diagonal((pw+0.16, pd, ph+0.16, 1.0)))
    mf = bpy.data.meshes.new("纳景堂_匾额鎏金框"); bm_f.to_mesh(mf); bm_f.free()
    of = bpy.data.objects.new("纳景堂_匾额鎏金框", mf); COL_HALL.objects.link(of); of.data.materials.append(MAT_GOLD)
    bm_p = bmesh.new(); uv_l = bm_p.loops.layers.uv.verify()
    yf = -pd*0.5 - 0.015
    corners = [(-pw*0.5, yf, -ph*0.5, 0, 0), (pw*0.5, yf, -ph*0.5, 1, 0), (pw*0.5, yf, ph*0.5, 1, 1), (-pw*0.5, yf, ph*0.5, 0, 1)]
    vs = [bm_p.verts.new(rot_m @ Vector((x,y,z))) for (x,y,z,_,_) in corners]
    f = bm_p.faces.new(vs)
    for lp, (_,_,_,u,v) in zip(f.loops, corners): lp[uv_l].uv = (u,v)
    mp = bpy.data.meshes.new("御书_狮子林匾面"); bm_p.to_mesh(mp); bm_p.free()
    op = bpy.data.objects.new("御书_狮子林匾面", mp); COL_HALL.objects.link(op); op.data.materials.append(MAT_PLAQUE)

build_shizilin_plaque()

# 2) Qingbi Ge (清閟阁, West bank 3-bay 2-story literati pavilion facing East across lake, X=-23.5, Y=+6.5)
QX, QY = -23.5, 6.5; q_ph = 0.88
b_stn.box(QX-4.8, QX+4.8, QY-7.2, QY+7.2, -0.35, q_ph)
qbys = [QY + dy for dy in (-5.7, -1.9, 1.9, 5.7)]
for st, (z0, z1) in enumerate([(q_ph, q_ph+3.65), (q_ph+3.65, q_ph+6.85)]):
    for by in qbys:
        b_col.cyl(QX+3.6, by, z0, z1, 0.18, 0.16, segs=8)
        b_col.cyl(QX-3.6, by, z0, z1, 0.18, 0.16, segs=8)
    b_plst.box(QX-3.8, QX-3.4, qbys[0], qbys[-1], z0, z1)
    b_plst.box(QX-3.6, QX+2.2, qbys[0]-0.2, qbys[0]+0.2, z0, z1)
    b_plst.box(QX-3.6, QX+2.2, qbys[-1]-0.2, qbys[-1]+0.2, z0, z1)
    # Suzhou-style framed Nanmu lattice windows on South gable wall facing hero camera!
    w_z0 = z0 + 1.05; w_z1 = z1 - 0.65
    b_wood.box(QX-2.3, QX+0.9, qbys[0]-0.26, qbys[0]-0.14, w_z0, w_z1)
    b_pap.box(QX-2.12, QX+0.72, qbys[0]-0.28, qbys[0]-0.22, w_z0+0.12, w_z1-0.12)
    for xm in (QX-1.5, QX-0.7, QX+0.1):
        b_wood.box(xm-0.05, xm+0.05, qbys[0]-0.30, qbys[0]-0.18, w_z0, w_z1)
    b_wood.box(QX-2.3, QX+0.9, qbys[0]-0.30, qbys[0]-0.18, 0.5*(w_z0+w_z1)-0.05, 0.5*(w_z0+w_z1)+0.05)
    for k in range(3):
        ya, yb = qbys[k]+0.14, qbys[k+1]-0.14
        b_wood.box(QX+2.1, QX+2.28, ya, yb, z0, z1)
        b_pap.box(QX+2.06, QX+2.10, ya+0.08, yb-0.08, z0+0.95, z1-0.42)
    b_sug.box(QX-3.8, QX+3.8, qbys[0]-0.2, qbys[-1]+0.2, z1-0.40, z1+0.10)
    if st == 1:
        # 2F wooden balustrade along East viewing gallery
        b_wood.box(QX+3.52, QX+3.66, qbys[0], qbys[-1], z0, z0+0.88)
# Mid-story Jiangnan gray-tile waist eave (腰檐) wrapping Qingbi Ge so 2-story form reads crisply!
build_curved_roof(QX, QY, 4.95, 7.25, 1.5, q_ph+3.35, q_ph+4.45, lift=0.32)
# Upper graceful Jiangnan gray-tile xieshan roof on Qingbi Ge!
build_curved_roof(QX, QY, 5.4, 7.8, 1.8, q_ph+6.95, q_ph+10.25, lift=0.52)

# 3) Covered Winding Waterside Galleries (临水曲廊): West link + East garden viewing corridor!
for cx0, cx1, cy0, cy1 in [
    (-23.5, -20.5, 13.5, 19.5), (-20.5, -12.0, 17.2, 20.2),
    ( 28.8,  31.6, -24.5, 16.5), ( 20.5,  31.6, 14.0, 16.8),
]:
    b_stn.box(cx0, cx1, cy0, cy1, -0.25, 0.55)
    if (cx1-cx0) > (cy1-cy0):
        n_b = max(2, int((cx1-cx0)/3.8))
        for kb in range(n_b+1):
            px = cx0 + 0.35 + (cx1-cx0-0.70)*(kb/n_b)
            b_col.cyl(px, cy0+0.32, 0.55, 3.55, 0.13, 0.12, segs=8)
            b_col.cyl(px, cy1-0.32, 0.55, 3.55, 0.13, 0.12, segs=8)
        b_wood.box(cx0+0.2, cx1-0.2, cy0+0.28, cy0+0.36, 0.55, 1.18)
        b_sug.box(cx0, cx1, cy0, cy1, 3.25, 3.62)
        yc = 0.5*(cy0+cy1); hr = 0.5*(cy1-cy0)+0.72
        pts = [(yc+(-1+2*k/8.0)*hr, 3.58+1.08*(math.cos((-1+2*k/8.0)*math.pi*0.5)**1.25)) for k in range(9)]
        b_tile.quad_prism_x(pts + [(yc+hr, 3.46),(yc-hr, 3.46)], cx0-0.3, cx1+0.3)
        b_rdg.box(cx0-0.25, cx1+0.25, yc-0.08, yc+0.08, 4.62, 4.78)
    else:
        n_b = max(2, int((cy1-cy0)/4.0))
        for kb in range(n_b+1):
            py = cy0 + 0.35 + (cy1-cy0-0.70)*(kb/n_b)
            b_col.cyl(cx0+0.32, py, 0.55, 3.55, 0.13, 0.12, segs=8)
            b_col.cyl(cx1-0.32, py, 0.55, 3.55, 0.13, 0.12, segs=8)
        b_wood.box(cx0+0.28, cx0+0.36, cy0+0.2, cy1-0.2, 0.55, 1.18)
        b_sug.box(cx0, cx1, cy0, cy1, 3.25, 3.62)
        xc = 0.5*(cx0+cx1); hr = 0.5*(cx1-cx0)+0.72
        pts = [(xc+(-1+2*k/8.0)*hr, 3.58+1.08*(math.cos((-1+2*k/8.0)*math.pi*0.5)**1.25)) for k in range(9)]
        b_tile.quad_prism_y(pts + [(xc+hr, 3.46),(xc-hr, 3.46)], cy0-0.3, cy1+0.3)
        b_rdg.box(xc-0.08, xc+0.08, cy0-0.25, cy1+0.25, 4.62, 4.78)

# ==============================================================================
# 3. BUILD 02: ICONIC TAIHU ROCKERY LABYRINTH & HEXAGONAL PEAK PAVILION "ZHANFENG TING" (占峰亭!)
# ==============================================================================
rng = random.Random(177201)
# Sculpted multi-tiered craggy Taihu Stone Rockery Labyrinth rising from the East-Central lake peninsula!
rockery_specs = [
    # Main central labyrinth hill supporting Zhanfeng Ting (around X=19.5, Y=-1.5, rising to Z=5.0 m!)
    (19.5, -1.5, 6.8, 6.4, 4.9), (14.2,  2.5, 3.8, 3.5, 4.5), (24.5,  3.2, 4.2, 3.8, 4.6),
    (14.8, -6.8, 4.0, 3.6, 4.2), (23.8, -7.2, 4.2, 3.8, 4.4), (19.2,-11.0, 3.6, 3.2, 3.8),
    # Craggy slender Nine-Lion Peaks (九狮峰 — 瘦皱漏透!) jutting dramatically right out of the mirror lake!
    ( 9.5, -1.5, 2.0, 1.8, 5.4), (11.2,  6.5, 2.2, 2.0, 4.8), (10.5, -9.5, 1.9, 1.8, 4.4),
    (18.5,  8.5, 2.6, 2.3, 5.1), (25.5, -1.5, 2.6, 2.3, 5.3), ( 7.2, -5.8, 1.5, 1.4, 3.3),
    (13.5, -12.5, 1.8, 1.7, 3.6), (22.0, 6.8, 2.0, 1.9, 4.4),
    # Secondary West & South shoreline Taihu accent peaks
    (-14.5, -4.5, 1.8, 1.6, 3.2), (-11.0, -16.5, 1.7, 1.5, 2.9), ( 3.5, -18.5, 1.8, 1.6, 2.8),
]
for idx, (rx, ry, sx, sy, sz) in enumerate(rockery_specs):
    tb = b_rkd if idx % 2 == 0 else b_rkl
    tb.organic_blob(rx, ry, sz * 0.40, sx, sy, sz * 0.56, rng, sub=2, jagged=0.34)
    tb.organic_blob(rx + rng.uniform(-0.8,0.8), ry + rng.uniform(-0.8,0.8), sz * 0.85, sx*0.50, sy*0.48, sz*0.52, rng, sub=1, jagged=0.36)
    # Add slender top crag spire on tall Lion-Grove peaks
    if sz >= 4.2 and math.hypot(rx - 20.0, ry + 1.5) > 3.8:
        b_rkd.organic_blob(rx + rng.uniform(-0.5,0.5), ry + rng.uniform(-0.5,0.5), sz * 1.18, sx*0.28, sy*0.26, sz*0.34, rng, sub=1, jagged=0.38)

# Winding stone steps (磴道) ascending the rockery from the East bridgehead up to Zhanfeng Ting!
for k in range(12):
    t = k / 11.0
    sx = 11.5 + 7.5 * t; sy = -8.5 + 5.0 * t; sz = 0.25 + 4.45 * t
    b_stn.box(sx - 0.9, sx + 0.9, sy - 0.55, sy + 0.55, sz - 0.25, sz)

# Summit Hexagonal Peak Pavilion "Zhanfeng Ting" (占峰亭, atop the rockery labyrinth at X=20.0, Y=-1.5, Z=4.85 m!)
ZX, ZY, ZZ = 20.0, -1.5, 4.85
ZR_P = 3.55; ZR_C = 2.85; ZH = 3.35
b_stn.cyl(ZX, ZY, ZZ - 0.6, ZZ, ZR_P + 0.15, ZR_P, segs=6)
for k in range(6):
    ang = k * (math.pi / 3.0)
    cx = ZX + ZR_C * math.cos(ang); cy = ZY + ZR_C * math.sin(ang)
    b_col.cyl(cx, cy, ZZ, ZZ + ZH, 0.15, 0.14, segs=8)
    # Hexagonal wooden railing seat (美人靠)
    a1 = (k + 1) * (math.pi / 3.0)
    if k != 4:  # Leave Southwest stair entry open!
        p0 = Vector((cx, cy, ZZ + 0.65)); p1 = Vector((ZX + ZR_C*math.cos(a1), ZY + ZR_C*math.sin(a1), ZZ + 0.65))
        b_wood.line_taper(p0, p1, 0.07, 0.07, segs=6)
b_sug.cyl(ZX, ZY, ZZ + ZH - 0.34, ZZ + ZH, ZR_C + 0.10, ZR_C + 0.10, segs=6)
b_sub.cyl(ZX, ZY, ZZ + ZH, ZZ + ZH + 0.32, ZR_C + 0.24, ZR_C + 0.24, segs=6)

# Sweeping curved hexagonal pyramidal gray-tile roof (六角攒尖黛瓦顶 + 鎏金宝顶!)
def build_hex_pav_roof(r_out, z_eave, z_top, lift=0.45):
    NR, NS = 8, 5
    for f in range(6):
        a0 = f * (math.pi / 3.0); a1 = a0 + (math.pi / 3.0)
        p0 = Vector((r_out * math.cos(a0), r_out * math.sin(a0)))
        p1 = Vector((r_out * math.cos(a1), r_out * math.sin(a1)))
        tv, bv = [], []
        for ir in range(NR + 1):
            tr = ir / NR; zb = z_top + (z_eave - z_top) * (tr ** 0.72)
            rt, rb = [], []
            for iseg in range(NS + 1):
                ts = iseg / NS; xy = p0.lerp(p1, ts) * tr
                zc = zb + lift * (tr ** 2.4) * (abs(ts - 0.5) * 2.0) ** 2.2
                rt.append(b_tile.bm.verts.new((ZX + xy.x, ZY + xy.y, zc)))
                rb.append(b_tile.bm.verts.new((ZX + xy.x, ZY + xy.y, zc - 0.14)))
            tv.append(rt); bv.append(rb)
        for ir in range(NR):
            for iseg in range(NS):
                b_tile.bm.faces.new((tv[ir][iseg], tv[ir+1][iseg], tv[ir+1][iseg+1], tv[ir][iseg+1]))
                b_tile.bm.faces.new((bv[ir][iseg], bv[ir][iseg+1], bv[ir+1][iseg+1], bv[ir+1][iseg]))
            b_rdg.line_taper(tv[ir][0].co + Vector((0,0,0.08)), tv[ir+1][0].co + Vector((0,0,0.08)), 0.09, 0.075, segs=5)
        tip = tv[NR][0].co
        b_rdg.cyl(tip.x, tip.y, tip.z + 0.06, tip.z + 0.34, 0.05, 0.025, segs=5)

build_hex_pav_roof(r_out=4.35, z_eave=ZZ + ZH + 0.25, z_top=ZZ + ZH + 3.45, lift=0.48)
b_gold.cyl(ZX, ZY, ZZ + ZH + 3.40, ZZ + ZH + 4.35, 0.22, 0.03, segs=10)
b_gold.sphere(ZX, ZY, ZZ + ZH + 3.75, 0.24, 0.24, 0.22, sub=1)

# ==============================================================================
# 4. BUILD 03: RAINBOW BRIDGE "HONGQIAO" (虹桥) & MOORED GARDEN BOAT "HUAFANG" (画舫!)
# ==============================================================================
# 1) Curved White Marble Rainbow Bridge "Hongqiao" crossing South bank -> Najing Tang & Rockery (X=-3.5, Y in [-18.5, -2.5])
def build_hongqiao(xc, y0, y1, half_w=1.85):
    yc = 0.5*(y0+y1); span = y1 - y0
    def zt(y):
        t = max(0.0, min(1.0, (y - y0)/span))
        return 0.08 + 1.95 * (math.sin(t * math.pi) ** 1.12)
    def zb(y):
        dy = abs(y - yc); r = 4.6
        if dy < r: return -0.05 + math.sqrt(max(0.0, r*r - dy*dy)) * 0.38
        return -0.38
    N = 24
    for k in range(N):
        ya = y0 + span*(k/N); yb = y0 + span*((k+1)/N)
        za_t, zb_t = zt(ya), zt(yb); za_b, zb_b = zb(ya), zb(yb)
        b_stn.quad_prism_x([(ya, za_b),(yb, zb_b),(yb, zb_t),(ya, za_t)], xc-half_w, xc+half_w)
        for sx in (xc-half_w+0.13, xc+half_w-0.13):
            b_stn.quad_prism_x([(ya, za_t-0.04),(yb, zb_t-0.04),(yb, zb_t+0.78),(ya, za_t+0.78)], sx-0.08, sx+0.08)
            b_stn.quad_prism_x([(ya, za_t+0.76),(yb, zb_t+0.76),(yb, zb_t+0.88),(ya, za_t+0.88)], sx-0.12, sx+0.12)
    for k in range(7):
        py = y0 + span*(k/6.0); pz = zt(py)
        for sx in (xc-half_w+0.13, xc+half_w-0.13):
            b_stn.box(sx-0.12, sx+0.12, py-0.12, py+0.12, pz, pz+1.04)
            b_stn.sphere(sx, py, pz+1.10, 0.11, 0.11, 0.11, sub=1)

build_hongqiao(-3.5, -19.5, -2.5, half_w=1.90)
# Short flagstone pier linking north end of Hongqiao to Najing Tang & East rockery stairs
b_stn.box(-6.0, 12.0, -3.2, 0.2, -0.35, 0.28)
b_stn.box(-5.8, -1.2, -0.2, 12.2, -0.35, 0.28)

# 2) Iconic Moored Marble & Timber Garden Boat Pavilion "Huafang" (画舫, X=-20.0, Y=-14.5, facing East into lake!)
BX, BY = -19.5, -14.0
# Carved white-marble boat hull rising from water (11.5 m long x 3.8 m wide, pointed bow pointing East!)
hull_pts = [(-5.6, -1.75), (3.8, -1.75), (6.0, 0.0), (3.8, 1.75), (-5.6, 1.75)]
vf_h = [b_stn.bm.verts.new((BX+x, BY+y, -0.35)) for (x, y) in hull_pts]
vt_h = [b_stn.bm.verts.new((BX+x, BY+y,  0.72)) for (x, y) in hull_pts]
b_stn.bm.faces.new(vt_h); b_stn.bm.faces.new(list(reversed(vf_h)))
for i in range(len(hull_pts)):
    j = (i+1) % len(hull_pts)
    b_stn.bm.faces.new((vf_h[i], vf_h[j], vt_h[j], vt_h[i]))
# Timber boat cabin (2-tier Jiangnan Huafang silhouette!)
for bx in (-4.8, -1.6, 1.6, 3.6):
    for sy in (-1.45, 1.45):
        b_col.cyl(BX+bx, BY+sy, 0.72, 3.45, 0.12, 0.11, segs=8)
b_wood.box(BX-4.8, BX+1.6, BY-1.35, BY+1.35, 0.72, 3.35)
b_pap.box(BX-4.6, BX+1.4, BY-1.38, BY+1.38, 1.45, 2.95)
b_sug.box(BX-5.0, BX+3.8, BY-1.55, BY+1.55, 3.25, 3.58)
# Curved boat cabin roll-top gray-tile roof + taller stern 2F pavilion roof!
bpts = [(BY + (-1.0+2.0*k/10.0)*2.15, 3.55 + 1.05*(math.cos((-1.0+2.0*k/10.0)*math.pi*0.5)**1.25)) for k in range(11)]
b_tile.quad_prism_x(bpts + [(BY+2.15, 3.42),(BY-2.15, 3.42)], BX-5.2, BX+4.2)
# Small raised stern cabin (船尾阁楼)
b_wood.box(BX-4.8, BX-1.6, BY-1.3, BY+1.3, 3.6, 5.2)
b_tile.quad_prism_x([(BY + (-1.0+2.0*k/8.0)*1.95, 5.2 + 0.95*(math.cos((-1.0+2.0*k/8.0)*math.pi*0.5)**1.25)) for k in range(9)] + [(BY+1.95, 5.08),(BY-1.95, 5.08)], BX-5.1, BX-1.3)

# ==============================================================================
# 5. BUILD 04: BOUNDED MIRROR LAKE, WHITE-PLASTER GARDEN WALLS & AUTUMN TREES (76 m x 72 m!)
# ==============================================================================
DX, DY = 38.0, 36.0

def lake_dist(x, y):
    # Expansive irregular Jiangnan central lake wrapping the rockery peninsula & extending to Najing Tang!
    # Main lake oval centered at (-3.5, -2.5) radii (21.5, 16.5), minus the East rockery peninsula around (20.0, -1.5)!
    d_lake = math.hypot((x + 3.5) / 23.0, (y + 3.0) / 16.0) - 1.0
    # Secondary eastern bay wrapping north/south of rockery
    d_bay = math.hypot((x - 14.0) / 15.0, (y - 6.0) / 11.5) - 1.0
    d = min(d_lake, d_bay) * 14.0
    # Push bank out around East rockery peninsula
    d_pen = 10.5 - math.hypot((x - 20.5) / 1.15, (y + 2.5) / 1.0)
    return max(d, d_pen)

def ground_z(x, y):
    d = lake_dist(x, y)
    if d < -0.5:
        return -0.38
    elif d < 1.2:
        t = (d + 0.5) / 1.7
        return -0.38 + 0.38 * (t * t * (3.0 - 2.0 * t))
    return 0.0

NGX, NGY = 44, 40
gxs = [-DX + 2.0*DX*(i/NGX) for i in range(NGX+1)]
gys = [-DY + 2.0*DY*(j/NGY) for j in range(NGY+1)]
gv = []
for i, x in enumerate(gxs):
    row = []
    for j, y in enumerate(gys):
        row.append(b_gnd.bm.verts.new((x, y, ground_z(x, y))))
    gv.append(row)
for i in range(NGX):
    for j in range(NGY):
        b_gnd.bm.faces.new((gv[i][j], gv[i+1][j], gv[i+1][j+1], gv[i][j+1]))

b_rbed.box(-DX, DX, -DY, DY, -0.52, -0.34)
b_wat.box(-DX+0.5, DX-0.5, -DY+0.5, DY-0.5, -0.22, -0.10)  # Mirror lake revealed smoothly in recessed basin!
# Outer stone diorama curb
b_stn.box(-DX-0.4, DX+0.4, -DY-0.4, -DY, -0.55, 0.05)
b_stn.box(-DX-0.4, DX+0.4,  DY, DY+0.4,  -0.55, 0.05)
b_stn.box(-DX-0.4, -DX,    -DY, DY,      -0.55, 0.05)
b_stn.box( DX, DX+0.4,     -DY, DY,      -0.55, 0.05)

# South & West blue-brick entrance plaza & lakeside garden paths
b_pave.box(-10.0, 5.0, -DY, -19.5, -0.02, 0.04)
b_pave.box(-32.0, -24.0, -16.0, 22.0, -0.02, 0.04)

# DISTINCT JIANGNAN WHITEWASHED-PLASTER & CHARCOAL-GRAY-TILE ENCLOSURE WALLS (粉墙黛瓦!)
WH = 3.35
def add_jn_wall_x(x0, x1, yc):
    b_stn.box(x0, x1, yc-0.34, yc+0.34, 0.0, 0.45)
    b_plst.box(x0, x1, yc-0.26, yc+0.26, 0.45, WH)
    b_tile.quad_prism_x([(yc-0.52, WH),(yc+0.52, WH),(yc+0.10, WH+0.46),(yc-0.10, WH+0.46)], x0-0.1, x1+0.1)
    b_rdg.box(x0-0.12, x1+0.12, yc-0.10, yc+0.10, WH+0.42, WH+0.56)

def add_jn_wall_y(xc, y0, y1):
    b_stn.box(xc-0.34, xc+0.34, y0, y1, 0.0, 0.45)
    b_plst.box(xc-0.26, xc+0.26, y0, y1, 0.45, WH)
    b_tile.quad_prism_y([(xc-0.52, WH),(xc+0.52, WH),(xc+0.10, WH+0.46),(xc-0.10, WH+0.46)], y0-0.1, y1+0.1)
    b_rdg.box(xc-0.10, xc+0.10, y0-0.12, y1+0.12, WH+0.42, WH+0.56)

# Four-sided Jiangnan white-wall enclosure with South garden entry gateway opening at X in [-6.5, -0.5]
add_jn_wall_x(-34.5, -6.5, -31.5); add_jn_wall_x(-0.5, 34.5, -31.5)
add_jn_wall_y(-34.5, -31.5, 31.5); add_jn_wall_y(34.5, -31.5, 31.5)
add_jn_wall_x(-34.5,  34.5, 31.5)
# Elegant South Jiangnan garden gatehouse (粉墙黛瓦歇山门楼 + 栗红大门 + 抱鼓石) over X in [-6.8, -0.2], Y=-31.5
b_plst.box(-7.0, -5.2, -32.2, -30.8, 0.0, 4.1)
b_plst.box(-1.8,  0.0, -32.2, -30.8, 0.0, 4.1)
b_plst.box(-5.2, -1.8, -32.2, -30.8, 3.05, 4.1)
# Dark timber gate lintel & half-open double doors + stone drum piers
b_wood.box(-5.25, -1.75, -31.8, -31.2, 2.95, 3.22)
b_wood.box(-5.2, -4.3, -31.65, -31.5, 0.05, 2.95)
b_wood.box(-2.7, -1.8, -31.65, -31.5, 0.05, 2.95)
b_stn.box(-5.6, -5.0, -32.6, -32.1, 0.0, 0.95)
b_stn.box(-2.0, -1.4, -32.6, -32.1, 0.0, 0.95)
build_curved_roof(-3.5, -31.5, 4.3, 2.2, 2.0, 4.10, 5.75, lift=0.35)
# Suzhou octagonal decorative flower-windows (漏窗) set along the white south & west courtyard walls
for wx in (-24.0, -15.0, 8.5, 17.5, 26.5):
    b_wood.box(wx-1.05, wx+1.05, -31.82, -31.18, 1.35, 2.55)
    b_rdg.box(wx-0.88, wx+0.88, -31.85, -31.15, 1.50, 2.40)
for wy in (-22.0, -11.0, 1.0, 14.0, 24.0):
    b_wood.box(-34.82, -34.18, wy-1.05, wy+1.05, 1.35, 2.55)
    b_rdg.box(-34.85, -34.15, wy-0.88, wy+0.88, 1.50, 2.40)

# SCULPTED ANCIENT PINES, AUTUMN CRIMSON MAPLES (秋枫!), WEEPING WILLOWS & BAMBOO!
def add_pine(x, y, z0, sc=1.0):
    lx, ly = rng.uniform(-0.35,0.35)*sc, rng.uniform(-0.35,0.35)*sc
    p0 = (x, y, max(-0.35, z0 - 0.12)); p1 = (x+lx*0.4, y+ly*0.4, z0+2.4*sc)
    p2 = (x+lx*0.9, y+ly*0.8, z0+4.9*sc); p3 = (x+lx*0.6, y+ly*0.6, z0+6.8*sc)
    b_bark.line_taper(p0, p1, 0.28*sc, 0.21*sc, segs=6)
    b_bark.line_taper(p1, p2, 0.21*sc, 0.14*sc, segs=6)
    b_bark.line_taper(p2, p3, 0.14*sc, 0.07*sc, segs=5)
    for k in range(4):
        ang = 2.0*math.pi*k/4.0 + rng.uniform(-0.35,0.35)
        bx = p2[0]+math.cos(ang)*2.0*sc; by = p2[1]+math.sin(ang)*2.0*sc; bz = z0+(4.2+0.58*k)*sc
        b_bark.line_taper((p2[0], p2[1], bz-0.5*sc), (bx, by, bz), 0.09*sc, 0.04*sc, segs=5)
        b_pine.organic_blob(bx, by, bz+0.2*sc, 1.9*sc, 1.8*sc, 0.56*sc, rng, sub=2, jagged=0.16)
    b_pine.organic_blob(p3[0], p3[1], p3[2]+0.3*sc, 2.0*sc, 1.9*sc, 0.62*sc, rng, sub=2, jagged=0.16)

def add_maple(x, y, z0, sc=1.0):
    b_bark.line_taper((x, y, max(-0.35, z0-0.1)), (x, y, z0+2.4*sc), 0.20*sc, 0.13*sc, segs=6)
    for k in range(5):
        ang = 2.0*math.pi*k/5.0 + rng.uniform(-0.35,0.35)
        mx = x + math.cos(ang)*1.7*sc; my = y + math.sin(ang)*1.7*sc; mz = z0 + (2.9 + 0.55*k)*sc
        b_bark.line_taper((x, y, z0+2.1*sc), (mx, my, mz), 0.08*sc, 0.03*sc, segs=5)
        b_mapl.organic_blob(mx, my, mz+0.2*sc, 1.55*sc, 1.48*sc, 0.85*sc, rng, sub=2, jagged=0.18)
    b_mapl.organic_blob(x, y, z0+5.2*sc, 1.75*sc, 1.65*sc, 0.95*sc, rng, sub=2, jagged=0.18)

def add_willow(x, y, lx, ly, sc=1.0):
    p0 = (x, y, -0.10); p1 = (x+lx*0.45*sc, y+ly*0.45*sc, 2.3*sc); p2 = (x+lx*sc, y+ly*sc, 4.4*sc)
    b_bark.line_taper(p0, p1, 0.22*sc, 0.15*sc, segs=6); b_bark.line_taper(p1, p2, 0.15*sc, 0.07*sc, segs=5)
    for k in range(5):
        ang = 2.0*math.pi*k/5.0 + rng.uniform(-0.35,0.35)
        b_will.organic_blob(p2[0]+math.cos(ang)*1.8*sc, p2[1]+math.sin(ang)*1.8*sc, p2[2]-0.8*sc, 1.25*sc, 1.20*sc, 1.80*sc, rng, sub=2, jagged=0.16)
    b_will.organic_blob(p2[0], p2[1], p2[2]+0.35*sc, 1.85*sc, 1.75*sc, 0.90*sc, rng, sub=2, jagged=0.16)

def add_bamboo(cx, cy):
    for k in range(6):
        bx = cx + rng.uniform(-1.4, 1.4); by = cy + rng.uniform(-1.4, 1.4); bh = rng.uniform(4.0, 5.8)
        b_bamb.line_taper((bx, by, -0.1), (bx+rng.uniform(-0.25,0.25), by+rng.uniform(-0.25,0.25), bh), 0.055, 0.025, segs=5)
        b_bamb.organic_blob(bx, by, bh-0.6, 0.9, 0.9, 1.1, rng, sub=1, jagged=0.20)

# Ancient pines behind Najing Tang & outer garden corners
for px, py, pz, ps in [
    (-28.0, 26.0, 0.0, 1.25), ( 27.5, 25.5, 0.0, 1.22), ( 16.0, 26.0, 0.0, 1.15),
    ( 23.5,-26.5, 0.0, 1.15), (-29.0,-25.0, 0.0, 1.12), ( 24.2,  6.2, 2.2, 1.05),
]:
    add_pine(px, py, pz, ps)
# Vibrant autumn crimson maples (秋枫!) contrasting against white Jiangnan walls & Taihu rockery!
for mx, my, mz, ms in [(13.5, 14.0, 0.0, 1.05), (24.5, -13.5, 0.0, 1.04), (-16.0, -24.5, 0.0, 0.98), (11.5, -24.5, 0.0, 1.02)]:
    add_maple(mx, my, mz, ms)
# Graceful weeping willows trailing over lake beside Huafang & Hongqiao
for wx, wy, lx, ly, ws in [(-27.5, -10.0, 0.6, -0.2, 1.02), (-12.5, -22.5, 0.3, 0.6, 0.98), ( 4.5, -22.5, -0.3, 0.6, 1.00)]:
    add_willow(wx, wy, lx, ly, ws)
# Bamboo groves against white plaster walls
for bx, by in [(-29.5, 16.0), (26.0, 22.5), (-15.5, 27.5)]:
    add_bamboo(bx, by)

for b in (b_plst, b_stn, b_col, b_wood, b_pap, b_sug, b_sub, b_gold, b_tile, b_rdg,
          b_pave, b_gnd, b_wat, b_rbed, b_rkd, b_rkl, b_bark, b_pine, b_will, b_mapl, b_bamb):
    b.finalize()

# ==============================================================================
# 6. HERO DISTANT CONTEXT (EXCLUDED FROM GLB!) & GOLDEN AUTUMN SKY
# ==============================================================================
MAT_HERO_GND  = solid_mat("远景长春园大地",   (0.095, 0.115, 0.068), rough=0.95)
MAT_HERO_HILL = solid_mat("远景西山黛青远岫", (0.080, 0.100, 0.112), rough=0.94)
b_hg = Batch("远景大地", COL_HERO, MAT_HERO_GND)
b_hg.box(-450.0, 450.0, -450.0, 450.0, -0.70, -0.53)
b_hg.finalize()

b_hh = Batch("远景西山丘陵", COL_HERO, MAT_HERO_HILL, smooth=True)
grid = []
for ix in range(17):
    tx = -1.0 + 2.0*(ix/16.0); row = []
    for iy in range(13):
        ty = iy/12.0; hx = tx*320.0; hy = 80.0 + ty*220.0
        h = -0.53 + (math.sin(ty*math.pi)**1.8)*(28.0 + 13.0*math.cos(tx*2.3+0.5) + 7.0*math.sin(tx*5.0))
        row.append(b_hh.bm.verts.new((hx, hy, h)))
    grid.append(row)
for ix in range(16):
    for iy in range(12):
        b_hh.bm.faces.new((grid[ix][iy], grid[ix+1][iy], grid[ix+1][iy+1], grid[ix][iy+1]))
b_hh.finalize()

world = bpy.data.worlds.new("长春园秋日晴空")
scene.world = world
wnt = world.node_tree
wnt.nodes.clear()
w_out = wnt.nodes.new("ShaderNodeOutputWorld")
w_bg  = wnt.nodes.new("ShaderNodeBackground")
w_sky = wnt.nodes.new("ShaderNodeTexSky")
w_sky.sky_type = 'MULTIPLE_SCATTERING'
w_sky.sun_disc = True
w_sky.sun_elevation = math.radians(15.5)
w_sky.sun_rotation  = math.radians(-132.0)
w_sky.air_density = 1.65
if hasattr(w_sky, "aerosol_density"): w_sky.aerosol_density = 2.60
w_sky.ozone_density = 1.5
w_bg.inputs["Strength"].default_value = 0.88
wnt.links.new(w_sky.outputs["Color"], w_bg.inputs["Color"])
wnt.links.new(w_bg.outputs["Background"], w_out.inputs["Surface"])

# ==============================================================================
# 7. CAMERAS, SAVE BLEND, EXPORT FULL-ENV GLB & RENDER 4 OPTIX VIEWS
# ==============================================================================
def set_cam(name, loc, target, ctype='PERSP', lens=35.0, ortho_scale=88.0):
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

# Elevated Southwest Hero framing: Huafang boat + Rainbow Bridge + Mirror Lake + Taihu Rockery Labyrinth & Zhanfeng Ting + Najing Tang (「林子獅」) + Qingbi Ge + East Gallery!
cam_hero    = set_cam("Cam_Hero_狮子林全环境", (-41.0, -63.0, 23.5), (0.8,  2.5, 4.2), 'PERSP', lens=38.0)
cam_front   = set_cam("Cam_正南立面",          (0.0,  -110.0,  6.5), (0.0,  0.0, 6.5), 'ORTHO', ortho_scale=86.0)
cam_side    = set_cam("Cam_正东侧面",          (110.0,   0.0,  6.5), (0.0,  0.0, 6.5), 'ORTHO', ortho_scale=84.0)
cam_oblique = set_cam("Cam_西南斜俯视",        (-66.0, -66.0, 56.0), (0.0,  0.0, 3.0), 'ORTHO', ortho_scale=98.0)

blend_out = os.path.join(HERE, "长春园狮子林_全环境_v01.blend")
bpy.ops.wm.save_as_mainfile(filepath=blend_out)
print("Saved Shizilin v0.1 blend:", blend_out)

bpy.ops.object.select_all(action='DESELECT')
total_tris = 0
for cname in [COL_HALL.name, COL_PEAK.name, COL_BOAT.name, COL_ENV.name]:
    c = bpy.data.collections[cname]
    for o in c.objects:
        if o.type == 'MESH':
            o.select_set(True)
            total_tris += sum(len(p.vertices) - 2 for p in o.data.polygons)

glb_out = os.path.join(HERE, "shizilin.glb")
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

raw_dir = os.environ.get("SHIZILIN_V01_RAW", os.path.join(HERE, "renders_raw"))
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
print("Rendered Shizilin v0.1 hero.png (2940x1912)")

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
    print(f"Rendered Shizilin v0.1 {name}.png (1920x1200)")
print("SHIZILIN V01 COMPLETE!")
