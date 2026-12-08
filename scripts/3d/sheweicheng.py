"""
圆明园「舍卫城（皇家佛城）」v0.1 全环境一体化参数化建模、GLB 导出与四视角渲染脚本
（全站首座独立城池式皇家佛城！严格遵循 /method/ 与 /3d/ 全部规范 + 15.5° 北京金秋暖光体系）

Grounded in 1882 Robert de Semalle South Gate photograph + 2019 Beijing Archaeology Institute excavation + 《钦定日下旧闻考》:
1. Excavated South City Gate Bastion (2019 archaeology measured W = 15.4 m x D = 12.6 m):
   - Battered blue-gray city-brick fortress bastion, stone plinth, arched tunnel gateway, crenellated battlements (垛口),
     East & West flanking exterior guardhouses (2019-excavated 东西值房), interior East & West stone ramps (东西马道),
     upturned imperial yellow-glazed South Gatehouse Tower (南城楼), and Yongzheng right-to-left plaque 「城衛舍」 (1882 photo!).
2. South Outer Moat (护城河), Marble Arch Bridge & Ceremonial Timber Archway (1882 photo!):
   - Stone-embanked moat spanning the South front, white-marble single-arch Imperial Bridge, and 4-pillar 3-roof wooden
     ceremonial Pailou (牌楼) anchored in tall carved white-marble clamp-stone piers (夹杆石).
3. Fortified Square City Wall (66 m x 66 m blue-gray brick city wall with crenellated parapets & 4 corner bastions/watchtowers).
4. Axial Four-Hall Buddhist City Sequence Inside (South -> North, per 《钦定日下旧闻考》):
   - 1st Hall: Shouguo Shoumin Dian (寿国寿民殿, 5 bays) + East/West side halls + bronze incense burner
   - 2nd Hall: Renci Dian (仁慈殿, grand 5-bay main double-eave/yellow-glazed hall on marble terrace) + East/West pavilions
   - 3rd Hall: Pufu Gong (普福宫, 5 bays)
   - North City-Wall Bastion Tower: towering 2-story 5-bay Zuisheng Ge (最胜阁) overlooking the entire walled Buddhist city!

Outputs under sheweicheng/scene-v01/:
- 圆明园舍卫城_全环境_v01.blend
- sheweicheng.glb
- renders/sheweicheng-{hero,front,side,oblique}.webp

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
    plaque_path = os.path.join(TEX_DIR, "plaque_sheweicheng.png")
    if os.path.exists(plaque_path):
        return plaque_path
    code = f"""
from PIL import Image, ImageDraw, ImageFont
W, H = 1024, 400
im = Image.new("RGB", (W, H), (22, 34, 54))
d = ImageDraw.Draw(im)
d.rectangle([0, 0, W-1, H-1], outline=(212, 168, 70), width=22)
d.rectangle([30, 30, W-31, H-31], outline=(178, 138, 54), width=6)
font = ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc", 184, index=3)
text = "城衛舍"
margin_x = 128
step = (W - 2 * margin_x) / len(text)
for idx, ch in enumerate(text):
    bb = d.textbbox((0, 0), ch, font=font)
    cw, chh = bb[2] - bb[0], bb[3] - bb[1]
    cx = margin_x + (idx + 0.5) * step - cw * 0.5 - bb[0]
    cy = H * 0.54 - chh * 0.5 - bb[1]
    d.text((cx + 4, cy + 4), ch, font=font, fill=(10, 12, 18))
    d.text((cx, cy), ch, font=font, fill=(246, 214, 122))
d.rectangle([W//2 - 22, 42, W//2 + 22, 98], fill=(176, 36, 26))
im.save({plaque_path!r})
"""
    subprocess.run(["python3", "-c", code], check=True)
    return plaque_path

PLAQUE_TEX = ensure_textures()

# ==============================================================================
# 1. CLEAN SCENE, CYCLES OPTIX GPU & CALIBRATED GOLDEN-HOUR FORTRESS PALETTE
# ==============================================================================
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.name = "圆明园·舍卫城全环境精模 v0.1"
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

COL_WALL  = make_col("01 舍卫城南门城楼与四面青砖城垣")
COL_FRONT = make_col("02 南门外大牌楼夹杆石与护城河石桥")
COL_HALL  = make_col("03 城内寿国寿民殿仁慈殿普福宫与最胜阁")
COL_ENV   = make_col("04 城内青砖庭院护城河与松柏金秋林 · 纳入GLB")
COL_HERO  = make_col("09 远景圆明园东北园林西山 · 渲染用")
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

def img_mat(name, img_path, rough=0.40):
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

MAT_CITY_BRK = solid_mat("舍卫城_青灰大城砖墙体",   (0.145, 0.150, 0.156), rough=0.88)
MAT_BRK_DARK = solid_mat("城墙女墙垛口深灰砖",     (0.098, 0.102, 0.108), rough=0.88)
MAT_MARBLE   = solid_mat("青白石_台基拱桥夹杆石",   (0.52, 0.50, 0.45), rough=0.70)
MAT_RED_WALL = solid_mat("佛城殿宇朱红墙体",       (0.185, 0.022, 0.015), rough=0.82)
MAT_CRIMSON  = solid_mat("城楼牌楼殿宇朱红木柱",   (0.21, 0.022, 0.014), rough=0.46)
MAT_JUJUBE   = solid_mat("枣红隔扇门窗与城门扉",   (0.13, 0.022, 0.015), rough=0.56)
MAT_PAPER    = solid_mat("糊窗高丽素纸",           (0.66, 0.61, 0.51), rough=0.88)
MAT_XZ_G     = solid_mat("旋子彩画_石绿额枋",      (0.038, 0.155, 0.100), rough=0.58)
MAT_XZ_B     = solid_mat("旋子彩画_石青斗栱带",    (0.032, 0.075, 0.175), rough=0.58)
MAT_GOLD     = solid_mat("鎏金宝顶香炉匾框",       (0.76, 0.50, 0.09), rough=0.28, metallic=0.86)
MAT_YTILE    = solid_mat("皇家佛城_明黄琉璃筒瓦",  (0.49, 0.20, 0.008), rough=0.25, coat=0.74)
MAT_YRDG     = solid_mat("明黄琉璃正吻与瓦垄",     (0.35, 0.135, 0.004), rough=0.24, coat=0.76)
MAT_GTILE    = solid_mat("城楼配庑值房青灰筒瓦",   (0.054, 0.060, 0.068), rough=0.60)
MAT_GRDG     = solid_mat("青灰筒瓦正脊与瓦垄",     (0.034, 0.038, 0.046), rough=0.56)
MAT_GRN_TRIM = solid_mat("绿琉璃剪边饰线",         (0.030, 0.170, 0.086), rough=0.28, coat=0.65)
MAT_PLAQUE   = img_mat("雍正御书_舍卫城匾面",      PLAQUE_TEX, rough=0.40)
MAT_PAVE     = solid_mat("城内青砖墁地基底",       (0.095, 0.100, 0.108), rough=0.90)
MAT_ROAD     = solid_mat("内外中轴青石御路",       (0.24, 0.23, 0.21), rough=0.76)
MAT_GROUND   = solid_mat("城外护城河苔草坡地",     (0.088, 0.122, 0.055), rough=0.94)
MAT_WATER    = solid_mat("护城河反光水面",         (0.014, 0.042, 0.054), rough=0.05)
MAT_RIVERBED = solid_mat("护城河深色河床",         (0.030, 0.044, 0.038), rough=0.95)
MAT_BARK     = solid_mat("古松柏银杏深褐树干",     (0.105, 0.072, 0.048), rough=0.92)
MAT_PINE     = solid_mat("古松墨绿云片冠",         (0.028, 0.062, 0.030), rough=0.88)
MAT_CYPRESS  = solid_mat("古刹苍柏深翠锥冠",       (0.034, 0.072, 0.032), rough=0.88)
MAT_GINKGO   = solid_mat("金秋古银杏黄叶冠",       (0.60, 0.33, 0.012), rough=0.82)
MAT_MAPLE    = solid_mat("深秋丹枫红叶冠",         (0.36, 0.032, 0.012), rough=0.82)

class Batch:
    def __init__(self, name, col, mat, smooth=False):
        self.name = name; self.col = col; self.mat = mat; self.smooth = smooth
        self.bm = bmesh.new()

    def box(self, x0, x1, y0, y1, z0, z1):
        xa, xb = min(x0,x1), max(x0,x1); ya, yb = min(y0,y1), max(y0,y1); za, zb = min(z0,z1), max(z0,z1)
        if (xb-xa)<1e-4 or (yb-ya)<1e-4 or (zb-za)<1e-4: return
        bmesh.ops.create_cube(self.bm, size=1.0, matrix=Matrix.Translation(((xa+xb)*0.5,(ya+yb)*0.5,(za+zb)*0.5)) @ Matrix.Diagonal((xb-xa,yb-ya,zb-za,1.0)))

    def battered_box(self, xc, yc, w0, d0, w1, d1, z0, z1):
        """Battered fortress masonry prism (wider at base z0, tapering cleanly to top z1!)."""
        vb = [
            self.bm.verts.new((xc - w0*0.5, yc - d0*0.5, z0)),
            self.bm.verts.new((xc + w0*0.5, yc - d0*0.5, z0)),
            self.bm.verts.new((xc + w0*0.5, yc + d0*0.5, z0)),
            self.bm.verts.new((xc - w0*0.5, yc + d0*0.5, z0)),
        ]
        vt = [
            self.bm.verts.new((xc - w1*0.5, yc - d1*0.5, z1)),
            self.bm.verts.new((xc + w1*0.5, yc - d1*0.5, z1)),
            self.bm.verts.new((xc + w1*0.5, yc + d1*0.5, z1)),
            self.bm.verts.new((xc - w1*0.5, yc + d1*0.5, z1)),
        ]
        self.bm.faces.new(vt); self.bm.faces.new(list(reversed(vb)))
        for i in range(4):
            j = (i + 1) % 4
            self.bm.faces.new((vb[i], vb[j], vt[j], vt[i]))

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

b_cbrk = Batch("舍卫城_青灰大城砖墙体与城台", COL_WALL,  MAT_CITY_BRK)
b_dbr  = Batch("舍卫城_城墙女墙垛口",         COL_WALL,  MAT_BRK_DARK)
b_mar  = Batch("舍卫城_青白石台基拱桥夹杆石", COL_FRONT, MAT_MARBLE)
b_rwal = Batch("舍卫城_殿宇城楼朱红墙体",     COL_HALL,  MAT_RED_WALL)
b_col  = Batch("舍卫城_朱红木构柱与牌楼柱",   COL_HALL,  MAT_CRIMSON, smooth=True)
b_wood = Batch("舍卫城_枣红隔扇门窗与城门",   COL_HALL,  MAT_JUJUBE)
b_pap  = Batch("舍卫城_糊窗高丽素纸",         COL_HALL,  MAT_PAPER)
b_xzg  = Batch("舍卫城_石绿旋子彩画额枋",     COL_HALL,  MAT_XZ_G)
b_xzb  = Batch("舍卫城_石青斗栱平板枋",       COL_HALL,  MAT_XZ_B)
b_gold = Batch("舍卫城_鎏金宝顶香炉匾框",     COL_HALL,  MAT_GOLD, smooth=True)
b_ytil = Batch("舍卫城_明黄琉璃瓦屋面",       COL_HALL,  MAT_YTILE, smooth=True)
b_yrdg = Batch("舍卫城_明黄琉璃正吻与瓦垄",   COL_HALL,  MAT_YRDG)
b_gtil = Batch("舍卫城_城楼配庑值房青灰筒瓦", COL_WALL,  MAT_GTILE, smooth=True)
b_grdg = Batch("舍卫城_青灰筒瓦正脊与瓦垄",   COL_WALL,  MAT_GRDG)
b_grn  = Batch("舍卫城_绿琉璃剪边瓦饰",       COL_WALL,  MAT_GRN_TRIM, smooth=True)
b_pave = Batch("舍卫城_城内青砖墁地基底",     COL_ENV,   MAT_PAVE)
b_road = Batch("舍卫城_内外中轴青石御路",     COL_ENV,   MAT_ROAD)
b_gnd  = Batch("舍卫城_城外护城河苔草坡地",   COL_ENV,   MAT_GROUND, smooth=True)
b_wat  = Batch("舍卫城_护城河反光水面",       COL_ENV,   MAT_WATER)
b_rbed = Batch("舍卫城_护城河深色河床",       COL_ENV,   MAT_RIVERBED)
b_bark = Batch("舍卫城_古松柏银杏树干",       COL_ENV,   MAT_BARK, smooth=True)
b_pine = Batch("舍卫城_古松云片冠",           COL_ENV,   MAT_PINE, smooth=False)
b_cyp  = Batch("舍卫城_古刹苍柏锥冠",         COL_ENV,   MAT_CYPRESS, smooth=False)
b_gink = Batch("舍卫城_金秋古银杏黄叶冠",     COL_ENV,   MAT_GINKGO, smooth=False)
b_mapl = Batch("舍卫城_深秋丹枫红叶冠",       COL_ENV,   MAT_MAPLE, smooth=False)

def build_curved_roof(xc, yc, hx, hy, rx, z_eave, z_ridge, b_rf, b_rg, lift=0.46, trim_batch=None, ribs=True):
    def rz(lx, ly):
        ax, ay = abs(lx), abs(ly)
        ux = max(0.0, (ax - rx) / max(0.1, hx - rx))
        uy = ay / max(0.1, hy)
        u = min(1.0, max(ux, uy))
        z = z_eave + (z_ridge - z_eave) * ((1.0 - u) ** 1.38)
        cx = max(0.0, (ax - (hx - 2.2)) / 2.2)
        cy = max(0.0, (ay - (hy - 2.2)) / 2.2)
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
    if ribs:
        step = 0.72
        lx = -hx + 0.55
        while lx <= hx - 0.55:
            for sgny in (-1.0, 1.0):
                pts = []
                for k in range(6):
                    ly = sgny * (0.1 + (hy - 0.1)*(k/5.0))
                    if abs(ly)/hy >= max(0.0, (abs(lx)-rx)/max(0.1, hx-rx)) - 0.03:
                        pts.append((xc+lx, yc+ly, rz(lx, ly) + 0.04))
                for p in range(len(pts)-1):
                    b_rg.line_taper(pts[p], pts[p+1], 0.035, 0.035, segs=4)
            lx += step
    b_rg.box(xc-rx, xc+rx, yc-0.16, yc+0.16, z_ridge-0.06, z_ridge+0.40)
    for sx in (-1.0, 1.0):
        b_rg.box(xc+sx*rx-0.18, xc+sx*rx+0.18, yc-0.18, yc+0.18, z_ridge+0.18, z_ridge+0.92)
        for sy in (-1.0, 1.0):
            hpts = [(xc+sx*(rx+(hx-rx)*(k/6.0)), yc+sy*(hy*(k/6.0)), rz(sx*(rx+(hx-rx)*(k/6.0)), sy*(hy*(k/6.0)))+0.11) for k in range(7)]
            for k in range(6): b_rg.line_taper(hpts[k], hpts[k+1], 0.11, 0.085, segs=5)
    if trim_batch is not None:
        trim_batch.box(xc-hx+0.1, xc+hx-0.1, yc-hy-0.05, yc-hy+0.30, z_eave-0.06, z_eave+0.18)
        trim_batch.box(xc-hx+0.1, xc+hx-0.1, yc+hy-0.30, yc+hy+0.05, z_eave-0.06, z_eave+0.18)

# ==============================================================================
# 2. BUILD 01: 2019-EXCAVATED SOUTH CITY GATE (15.4 m x 12.6 m) & FORTIFIED CITY WALL (66 m x 64 m!)
# ==============================================================================
# City wall footprint: X in [-33.0, +33.0], Y in [-24.0, +38.0], Wall height CW_H = 4.65 m!
CW_H = 4.65
GY = -24.0   # Center Y of the excavated South City Gate bastion (W = 15.4 m, D = 12.6 m -> X in [-7.7, +7.7], Y in [-30.3, -17.7]!)

# 1) South City Gate Bastion (2019 measured 15.4 m wide x 12.6 m deep, arched tunnel X in [-2.3, +2.3]!)
b_mar.box(-8.0, -2.3, GY-6.45, GY+6.45, -0.35, 0.52)
b_mar.box( 2.3,  8.0, GY-6.45, GY+6.45, -0.35, 0.52)
# Left & right battered fortress gate piers
b_cbrk.battered_box(-5.0, GY, 5.4, 12.6, 4.9, 11.8, 0.52, 5.45)
b_cbrk.battered_box( 5.0, GY, 5.4, 12.6, 4.9, 11.8, 0.52, 5.45)
# Vaulted brick arch bridge spanning the central gateway (Z = 3.65 .. 5.45)
b_cbrk.box(-2.55, 2.55, GY-5.95, GY+5.95, 3.65, 5.45)
# Carved stone arch surround on South face (1882 photo!)
b_mar.box(-2.60, 2.60, GY-6.12, GY-5.90, 3.48, 3.78)
b_mar.box(-2.60, -2.28, GY-6.12, GY-5.90, 0.52, 3.55)
b_mar.box( 2.28,  2.60, GY-6.12, GY-5.90, 0.52, 3.55)
# Half-open heavy red timber city doors studded with bronze nails inside arch
b_wood.box(-2.25, -1.25, GY-1.2, GY-1.0, 0.05, 3.50)
b_wood.box( 1.25,  2.25, GY-1.2, GY-1.0, 0.05, 3.50)
# Top stone coping + crenellated battlements (垛口) around South bastion perimeter
b_dbr.box(-7.55, 7.55, GY-6.0, GY+6.0, 5.40, 5.72)
for bx in (-7.2, -5.6, -4.0, -2.4, -0.8, 0.8, 2.4, 4.0, 5.6, 6.6):
    b_dbr.box(bx, bx+0.92, GY-6.0, GY-5.65, 5.72, 6.45)
    b_dbr.box(bx, bx+0.92, GY+5.65, GY+6.0, 5.72, 6.45)

# Yongzheng Imperial Plaque 「城衛舍」 mounted prominently on the South City-Gate Watchtower front eave (1882 photo: 城楼门额!)
def build_shewei_plaque():
    pw, ph, pd = 3.10, 1.18, 0.12
    py = GY - 3.92
    pz = 9.05
    rot_m = Matrix.Translation((0.0, py, pz)) @ Matrix.Rotation(math.radians(-10.0), 4, 'X')
    bm_f = bmesh.new()
    bmesh.ops.create_cube(bm_f, size=1.0, matrix=rot_m @ Matrix.Diagonal((pw+0.18, pd, ph+0.18, 1.0)))
    mf = bpy.data.meshes.new("舍卫城_御书匾鎏金框"); bm_f.to_mesh(mf); bm_f.free()
    of = bpy.data.objects.new("舍卫城_御书匾鎏金框", mf); COL_WALL.objects.link(of); of.data.materials.append(MAT_GOLD)
    bm_p = bmesh.new(); uv_l = bm_p.loops.layers.uv.verify()
    yf = -pd*0.5 - 0.015
    corners = [(-pw*0.5, yf, -ph*0.5, 0, 0), (pw*0.5, yf, -ph*0.5, 1, 0), (pw*0.5, yf, ph*0.5, 1, 1), (-pw*0.5, yf, ph*0.5, 0, 1)]
    vs = [bm_p.verts.new(rot_m @ Vector((x,y,z))) for (x,y,z,_,_) in corners]
    f = bm_p.faces.new(vs)
    for lp, (_,_,_,u,v) in zip(f.loops, corners): lp[uv_l].uv = (u,v)
    mp = bpy.data.meshes.new("雍正御书_舍卫城匾面"); bm_p.to_mesh(mp); bm_p.free()
    op = bpy.data.objects.new("雍正御书_舍卫城匾面", mp); COL_WALL.objects.link(op); op.data.materials.append(MAT_PLAQUE)

build_shewei_plaque()
# Carved stone lintel tablet above lower arched brick gateway
b_mar.box(-1.65, 1.65, GY-6.12, GY-5.95, 4.18, 4.92)

# South City-Gate Watchtower (南城楼, 3 bays atop the 15.4 m x 12.6 m bastion, Z = 5.72 .. 13.0 m!)
gxs = [-5.4, -2.0, 2.0, 5.4]
for x in gxs:
    b_col.cyl(x, GY-3.6, 5.72, 9.45, 0.19, 0.17, segs=8)
    b_col.cyl(x, GY+3.6, 5.72, 9.45, 0.19, 0.17, segs=8)
b_rwal.box(gxs[0]-0.2, gxs[0]+0.2, GY-3.6, GY+3.6, 5.72, 9.45)
b_rwal.box(gxs[-1]-0.2, gxs[-1]+0.2, GY-3.6, GY+3.6, 5.72, 9.45)
b_wood.box(gxs[0]+0.15, gxs[-1]-0.15, GY-2.6, GY-2.4, 5.72, 9.35)
b_pap.box(gxs[0]+0.3, gxs[-1]-0.3, GY-2.64, GY-2.58, 6.75, 8.95)
b_xzg.box(gxs[0]-0.2, gxs[-1]+0.2, GY-3.8, GY+3.8, 9.02, 9.48)
b_xzb.box(gxs[0]-0.4, gxs[-1]+0.4, GY-4.0, GY+4.0, 9.48, 9.88)
build_curved_roof(0.0, GY, 7.2, 5.2, 3.6, 9.82, 13.15, b_gtil, b_grdg, lift=0.46, trim_batch=b_grn)

# 2) 2019-Excavated East & West Guardhouses (南城门外东西值房, X = +-13.8, Y = -28.0) & Interior Horse Ramps (东西马道)
for sx in (-1.0, 1.0):
    gx_z = sx * 14.0; gy_z = -28.5
    b_mar.box(gx_z-3.6, gx_z+3.6, gy_z-2.3, gy_z+2.3, -0.25, 0.52)
    b_rwal.box(gx_z-3.2, gx_z+3.2, gy_z-1.9, gy_z+1.9, 0.52, 3.35)
    b_pap.box(gx_z-2.4, gx_z+2.4, gy_z-1.95, gy_z-1.88, 1.35, 2.75)
    pts_z = [(gy_z + (-1+2*k/8.0)*2.65, 3.32+1.15*(math.cos((-1+2*k/8.0)*math.pi*0.5)**1.25)) for k in range(9)]
    b_gtil.quad_prism_x(pts_z + [(gy_z+2.65, 3.20),(gy_z-2.65, 3.20)], gx_z-3.6, gx_z+3.6)
    b_grdg.box(gx_z-3.55, gx_z+3.55, gy_z-0.08, gy_z+0.08, 4.44, 4.62)
    # Interior sloped horse-ramp (马道) ascending from courtyard up to South city wall top
    for k in range(10):
        t = k / 9.0
        rx0 = sx * (8.0 + 11.0 * t); rx1 = sx * (8.0 + 11.0 * (t + 0.12))
        b_cbrk.box(rx0, rx1, -21.5, -18.5, 0.0, CW_H * (1.0 - t * 0.92))

# 3) Four-Sided Fortified Blue-Gray Brick City Walls (X in [-33, +33], Y in [-24, +38]) + 4 Corner Bastions!
def add_city_wall_x(x0, x1, yc):
    cx = 0.5*(x0+x1); w = abs(x1-x0)
    b_mar.box(x0, x1, yc-1.75, yc+1.75, -0.35, 0.45)
    b_cbrk.battered_box(cx, yc, w, 3.3, w, 2.5, 0.45, CW_H)
    b_dbr.box(x0, x1, yc-1.30, yc+1.30, CW_H, CW_H+0.28)
    # Outer crenellated battlements (垛口)
    n_mer = max(2, int(w / 1.85))
    edge_y = yc - 1.28 if yc < 0 else yc + 0.96
    for k in range(n_mer):
        mx = min(x0,x1) + 0.35 + k * (w - 0.7) / n_mer
        b_dbr.box(mx, mx + 0.95, edge_y, edge_y + 0.34, CW_H+0.28, CW_H+1.02)

def add_city_wall_y(xc, y0, y1):
    cy = 0.5*(y0+y1); d = abs(y1-y0)
    b_mar.box(xc-1.75, xc+1.75, y0, y1, -0.35, 0.45)
    b_cbrk.battered_box(xc, cy, 3.3, d, 2.5, d, 0.45, CW_H)
    b_dbr.box(xc-1.30, xc+1.30, y0, y1, CW_H, CW_H+0.28)
    n_mer = max(2, int(d / 1.85))
    edge_x = xc - 1.28 if xc < 0 else xc + 0.96
    for k in range(n_mer):
        my = min(y0,y1) + 0.35 + k * (d - 0.7) / n_mer
        b_dbr.box(edge_x, edge_x + 0.34, my, my + 0.95, CW_H+0.28, CW_H+1.02)

add_city_wall_x(-33.0, -7.5, -24.0); add_city_wall_x(7.5, 33.0, -24.0)
add_city_wall_x(-33.0, 33.0,  38.0)
add_city_wall_y(-33.0, -24.0, 38.0); add_city_wall_y(33.0, -24.0, 38.0)

# 4 Fortified Corner Bastions (四角角台 + 砖石墩台)
for cx in (-33.0, 33.0):
    for cy in (-24.0, 38.0):
        b_mar.box(cx-3.2, cx+3.2, cy-3.2, cy+3.2, -0.35, 0.50)
        b_cbrk.battered_box(cx, cy, 6.0, 6.0, 5.2, 5.2, 0.50, CW_H + 0.35)
        b_dbr.box(cx-2.65, cx+2.65, cy-2.65, cy+2.65, CW_H+0.35, CW_H+0.68)

# ==============================================================================
# 3. BUILD 02: 1882-PHOTO SOUTH CEREMONIAL PAILOU (牌楼 + 夹杆石) & MOAT ARCH BRIDGE!
# ==============================================================================
# 1) 4-Pillar 3-Roof Wooden Ceremonial Archway (四柱三楼大牌楼 + 汉白玉夹杆石, Y = -36.8 right beside north bridgehead!)
PY_PL = -36.8
pxs = [-6.2, -2.4, 2.4, 6.2]
for px in pxs:
    # Tall carved Fangshan white-marble clamp-stone piers (夹杆石, surviving in 1882 photo!)
    b_mar.box(px-0.42, px+0.42, PY_PL-0.85, PY_PL+0.85, -0.10, 1.45)
    b_mar.box(px-0.28, px+0.28, PY_PL-0.55, PY_PL+0.55, 1.45, 2.25)
    # Vermilion Pailou timber pillars
    ph_col = 6.95 if abs(px) < 3.0 else 5.85
    b_col.cyl(px, PY_PL, 0.0, ph_col, 0.22, 0.19, segs=10)
# Crossbeams & Xuanzi painted lintels
for (xa, xb, zh) in [(-6.2, -2.4, 4.45), (-2.4, 2.4, 5.35), (2.4, 6.2, 4.45)]:
    b_xzg.box(xa, xb, PY_PL-0.22, PY_PL+0.22, zh, zh+0.45)
    b_xzb.box(xa, xb, PY_PL-0.26, PY_PL+0.26, zh+0.45, zh+0.88)
# 3 Sweeping Pailou roofs (center tallest + 2 flanking!)
build_curved_roof( 0.0, PY_PL, 3.0, 1.45, 1.6, 6.85, 8.25, b_ytil, b_yrdg, lift=0.35, ribs=False)
build_curved_roof(-4.3, PY_PL, 2.4, 1.25, 1.2, 5.75, 6.95, b_ytil, b_yrdg, lift=0.30, ribs=False)
build_curved_roof( 4.3, PY_PL, 2.4, 1.25, 1.2, 5.75, 6.95, b_ytil, b_yrdg, lift=0.30, ribs=False)

# 2) Single-Arch White-Marble Imperial Bridge crossing the South Moat (Y in [-44.5, -38.0])
def build_moat_bridge(xc, y0, y1, half_w=2.6):
    yc = 0.5*(y0+y1); span = y1 - y0
    def zt(y):
        t = max(0.0, min(1.0, (y - y0)/span))
        return 0.05 + 1.05 * (math.sin(t * math.pi) ** 1.15)
    def zb(y):
        dy = abs(y - yc); r = 2.6
        if dy < r: return -0.05 + math.sqrt(max(0.0, r*r - dy*dy)) * 0.34
        return -0.38
    N = 18
    for k in range(N):
        ya = y0 + span*(k/N); yb = y0 + span*((k+1)/N)
        za_t, zb_t = zt(ya), zt(yb); za_b, zb_b = zb(ya), zb(yb)
        b_mar.quad_prism_x([(ya, za_b),(yb, zb_b),(yb, zb_t),(ya, za_t)], xc-half_w, xc+half_w)
        for sx in (xc-half_w+0.14, xc+half_w-0.14):
            b_mar.quad_prism_x([(ya, za_t-0.04),(yb, zb_t-0.04),(yb, zb_t+0.78),(ya, za_t+0.78)], sx-0.09, sx+0.09)
            b_mar.quad_prism_x([(ya, za_t+0.76),(yb, zb_t+0.76),(yb, zb_t+0.88),(ya, za_t+0.88)], sx-0.12, sx+0.12)
    for k in range(5):
        py = y0 + span*(k/4.0); pz = zt(py)
        for sx in (xc-half_w+0.14, xc+half_w-0.14):
            b_mar.box(sx-0.12, sx+0.12, py-0.12, py+0.12, pz, pz+1.02)
            b_mar.sphere(sx, py, pz+1.08, 0.11, 0.11, 0.11, sub=1)

build_moat_bridge(0.0, -44.8, -38.0, half_w=2.65)

# ==============================================================================
# 4. BUILD 03: INTERIOR AXIAL BUDDHIST HALLS (寿国寿民殿 -> 仁慈殿 -> 普福宫 -> 最胜阁!)
# ==============================================================================
def build_temple_hall(yc, half_w, half_d, ph, ch, b_rf, b_rg, double_eave=False, trim_batch=None):
    b_mar.box(-half_w-2.2, half_w+2.2, yc-half_d-2.2, yc+half_d+1.6, -0.35, ph)
    for k in range(4):
        b_mar.box(-2.4, 2.4, yc-half_d-2.2-(k+1)*0.34, yc-half_d-2.2-k*0.34, -0.05, ph*(1.0 - k/4.0))
    xs = [-half_w + 2.0*half_w*(i/5.0) for i in range(6)]
    for x in xs:
        b_col.cyl(x, yc-half_d+0.3, ph, ph+ch, 0.21, 0.19, segs=8)
        b_col.cyl(x, yc+half_d-0.3, ph, ph+ch, 0.21, 0.19, segs=8)
    b_rwal.box(xs[0]-0.22, xs[0]+0.22, yc-half_d+1.4, yc+half_d-0.2, ph, ph+ch+0.2)
    b_rwal.box(xs[-1]-0.22, xs[-1]+0.22, yc-half_d+1.4, yc+half_d-0.2, ph, ph+ch+0.2)
    b_rwal.box(xs[0], xs[-1], yc+half_d-0.5, yc+half_d-0.1, ph, ph+ch+0.2)
    for k in range(5):
        xa, xb = xs[k]+0.16, xs[k+1]-0.16
        zb = ph if (1 <= k <= 3) else (ph + 1.10)
        if not (1 <= k <= 3): b_rwal.box(xa, xb, yc-half_d+1.35, yc-half_d+1.65, ph, zb)
        b_wood.box(xa, xb, yc-half_d+1.4, yc-half_d+1.6, ph+ch-0.45, ph+ch+0.15)
        b_pap.box(xa+0.08, xb-0.08, yc-half_d+1.56, yc-half_d+1.60, zb+0.08, ph+ch-0.48)
        for m in range(4):
            xm = xa + (xb - xa)*(m/3.0)
            b_wood.box(xm-0.045, xm+0.045, yc-half_d+1.42, yc-half_d+1.58, zb, ph+ch-0.45)
    b_xzg.box(xs[0]-0.2, xs[-1]+0.2, yc-half_d+0.1, yc+half_d-0.1, ph+ch-0.45, ph+ch)
    b_xzb.box(xs[0]-0.4, xs[-1]+0.4, yc-half_d-0.1, yc+half_d+0.1, ph+ch, ph+ch+0.44)
    if double_eave:
        build_curved_roof(0.0, yc, half_w+2.5, half_d+2.2, half_w*0.58, ph+ch+0.36, ph+ch+2.40, b_rf, b_rg, lift=0.42, trim_batch=trim_batch)
        # Upper clerestory drum & upper sweeping imperial yellow roof!
        b_rwal.box(-half_w*0.76, half_w*0.76, yc-half_d*0.66, yc+half_d*0.66, ph+ch+1.60, ph+ch+3.45)
        b_xzg.box(-half_w*0.78, half_w*0.78, yc-half_d*0.68, yc+half_d*0.68, ph+ch+3.10, ph+ch+3.55)
        b_xzb.box(-half_w*0.80, half_w*0.80, yc-half_d*0.70, yc+half_d*0.70, ph+ch+3.55, ph+ch+3.95)
        build_curved_roof(0.0, yc, half_w+0.8, half_d+0.6, half_w*0.48, ph+ch+3.88, ph+ch+7.45, b_rf, b_rg, lift=0.52, trim_batch=trim_batch)
    else:
        build_curved_roof(0.0, yc, half_w+2.4, half_d+2.0, half_w*0.56, ph+ch+0.38, ph+ch+4.25, b_rf, b_rg, lift=0.48, trim_batch=trim_batch)

# 1) 1st Hall: Shouguo Shoumin Dian (寿国寿民殿, Y = -7.0)
build_temple_hall(yc=-7.0, half_w=9.5, half_d=4.4, ph=1.05, ch=4.45, b_rf=b_ytil, b_rg=b_yrdg, double_eave=False)
# 2) 2nd Hall (GRAND CENTERPIECE): Renci Dian (仁慈殿, Y = +9.5, double-eave yellow-glazed Wudian/Xieshan!)
build_temple_hall(yc= 9.5, half_w=11.0, half_d=5.2, ph=1.45, ch=4.85, b_rf=b_ytil, b_rg=b_yrdg, double_eave=True)
# Bronze incense burner before Renci Dian
b_mar.box(-1.1, 1.1, 0.2, 2.4, 0.0, 0.55)
b_gold.cyl(0.0, 1.3, 0.55, 1.35, 0.52, 0.68, segs=12)
b_gold.cyl(0.0, 1.3, 1.35, 1.92, 0.64, 0.34, segs=12)
b_gold.sphere(0.0, 1.3, 1.98, 0.20, 0.20, 0.20, sub=1)
# 3) 3rd Hall: Pufu Gong (普福宫, Y = +25.0)
build_temple_hall(yc=25.0, half_w=9.2, half_d=4.2, ph=1.05, ch=4.35, b_rf=b_ytil, b_rg=b_yrdg, double_eave=False)

# 4) North City-Wall Bastion Tower: Towering 2-Story 5-Bay "Zuisheng Ge" (最胜阁, atop North wall Y = +38.0!)
b_cbrk.battered_box(0.0, 38.0, 21.5, 10.5, 20.0, 9.5, 0.45, 5.45)
b_dbr.box(-10.1, 10.1, 33.2, 42.8, 5.42, 5.75)
zxs = [-8.2, -5.0, -1.8, 1.8, 5.0, 8.2]
for st, (z0, z1) in enumerate([(5.75, 9.55), (9.55, 12.95)]):
    for x in zxs:
        b_col.cyl(x, 34.4, z0, z1, 0.18, 0.16, segs=8)
        b_col.cyl(x, 41.6, z0, z1, 0.18, 0.16, segs=8)
    b_rwal.box(zxs[0]-0.2, zxs[0]+0.2, 34.4, 41.6, z0, z1)
    b_rwal.box(zxs[-1]-0.2, zxs[-1]+0.2, 34.4, 41.6, z0, z1)
    b_rwal.box(zxs[0], zxs[-1], 41.4, 41.8, z0, z1)
    b_wood.box(zxs[0]+0.15, zxs[-1]-0.15, 34.3, 34.5, z0, z1)
    b_pap.box(zxs[0]+0.3, zxs[-1]-0.3, 34.26, 34.30, z0+0.95, z1-0.45)
    b_xzg.box(zxs[0]-0.2, zxs[-1]+0.2, 34.2, 41.8, z1-0.40, z1+0.08)
build_curved_roof(0.0, 38.0, 10.2, 5.2, 5.0, 9.35, 10.45, b_ytil, b_yrdg, lift=0.35, ribs=False)
build_curved_roof(0.0, 38.0, 10.6, 5.6, 5.2, 12.95, 16.55, b_ytil, b_yrdg, lift=0.52)

# 5) East & West Monastic Side Halls / Street-Market Cloisters inside the Buddhist City!
for sx in (-1.0, 1.0):
    for hy_c, hl in [(-6.5, 6.2), (10.0, 7.6), (25.0, 6.0)]:
        hx_c = sx * 22.0
        b_mar.box(hx_c-3.0, hx_c+3.0, hy_c-hl, hy_c+hl, -0.25, 0.72)
        b_rwal.box(hx_c-2.5, hx_c+2.5, hy_c-hl+0.4, hy_c+hl-0.4, 0.72, 3.85)
        fr_x = hx_c - sx * 2.54
        b_pap.box(fr_x-0.04, fr_x+0.04, hy_c-hl+1.2, hy_c+hl-1.2, 1.55, 3.35)
        b_xzg.box(hx_c-2.6, hx_c+2.6, hy_c-hl+0.3, hy_c+hl-0.3, 3.55, 3.92)
        pts_s = [(hx_c + (-1+2*k/8.0)*3.35, 3.88+1.45*(math.cos((-1+2*k/8.0)*math.pi*0.5)**1.25)) for k in range(9)]
        b_gtil.quad_prism_y(pts_s + [(hx_c+3.35, 3.74),(hx_c-3.35, 3.74)], hy_c-hl-0.4, hy_c+hl+0.4)
        b_grdg.box(hx_c-0.10, hx_c+0.10, hy_c-hl-0.4, hy_c+hl+0.4, 5.28, 5.48)

# ==============================================================================
# 5. BUILD 04: BOUNDED 90 m x 96 m PLINTH, SOUTH MOAT, COURTYARD & AUTUMN TREES!
# ==============================================================================
DX, DY = 45.0, 48.0
# Outer ground with recessed South moat channel (Y in [-44.2, -38.4] -> Z = -0.38!)
def ground_z(x, y):
    # South protective moat spanning full width at Y in [-44.2, -38.4]
    d_m = abs(y + 41.3) - 2.9
    if d_m < 0.0:
        return -0.38
    elif d_m < 0.9:
        t = d_m / 0.9
        return -0.38 + 0.38 * (t * t * (3.0 - 2.0 * t))
    return 0.0

NGX, NGY = 36, 40
gxs = [-DX + 2.0*DX*(i/NGX) for i in range(NGX+1)]
gys = [-DY + 2.0*DY*(j/NGY) for j in range(NGY+1)]
gv = [[b_gnd.bm.verts.new((x, y, ground_z(x, y))) for y in gys] for x in gxs]
for i in range(NGX):
    for j in range(NGY):
        b_gnd.bm.faces.new((gv[i][j], gv[i+1][j], gv[i+1][j+1], gv[i][j+1]))

b_rbed.box(-DX, DX, -DY, DY, -0.52, -0.34)
b_wat.box(-DX+0.4, DX-0.4, -44.6, -38.0, -0.22, -0.10)
# Stone moat embankments & outer diorama curb
b_mar.box(-DX, DX, -44.5, -44.1, -0.45, 0.08)
b_mar.box(-DX, DX, -38.5, -38.1, -0.45, 0.08)
b_mar.box(-DX-0.4, DX+0.4, -DY-0.4, -DY, -0.55, 0.06)
b_mar.box(-DX-0.4, DX+0.4,  DY, DY+0.4,  -0.55, 0.06)
b_mar.box(-DX-0.4, -DX,    -DY, DY,      -0.55, 0.06)
b_mar.box( DX, DX+0.4,     -DY, DY,      -0.55, 0.06)

# Blue-brick interior Buddhist city paving & central imperial approach road
b_pave.box(-32.5, 32.5, -23.5, 37.5, -0.04, 0.02)
b_pave.box(-18.0, 18.0, -38.1, -24.0, -0.04, 0.02)
b_road.box(-2.8, 2.8, -DY, -44.4, -0.02, 0.05)
b_road.box(-2.8, 2.8, -38.2, 33.0, -0.02, 0.05)

# Ancient Pines, Cypresses, Golden Ginkgos & Crimson Maples!
rng = random.Random(172701)
def add_pine(x, y, sc=1.0):
    lx, ly = rng.uniform(-0.35,0.35)*sc, rng.uniform(-0.35,0.35)*sc
    p0 = (x, y, -0.12); p1 = (x+lx*0.4, y+ly*0.4, 2.6*sc)
    p2 = (x+lx*0.9, y+ly*0.8, 5.4*sc); p3 = (x+lx*0.6, y+ly*0.6, 7.4*sc)
    b_bark.line_taper(p0, p1, 0.30*sc, 0.22*sc, segs=6)
    b_bark.line_taper(p1, p2, 0.22*sc, 0.14*sc, segs=6)
    b_bark.line_taper(p2, p3, 0.14*sc, 0.07*sc, segs=5)
    for k in range(4):
        ang = 2.0*math.pi*k/4.0 + rng.uniform(-0.35,0.35)
        bx = p2[0]+math.cos(ang)*2.1*sc; by = p2[1]+math.sin(ang)*2.1*sc; bz = (4.6+0.60*k)*sc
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

# Outer moat pines & autumn trees + interior sacred cypresses & golden ginkgos!
for px, py, ps in [
    (-26.0, -33.5, 1.25), ( 26.0, -33.5, 1.22), (-38.5, -14.0, 1.20),
    ( 38.5, -14.0, 1.18), (-38.5,  20.0, 1.22), ( 38.5,  20.0, 1.18),
]:
    add_pine(px, py, ps)
for cx, cy, cs in [
    (-13.5, -15.0, 1.12), (13.5, -15.0, 1.12), (-14.5, 1.5, 1.15), (14.5, 1.5, 1.15),
    (-14.5,  17.5, 1.10), (14.5, 17.5, 1.10),
]:
    add_cypress(cx, cy, cs)
for gx, gy, gs in [(-15.0, -1.5, 1.15), (15.0, -1.5, 1.15), (-15.0, 19.5, 1.12), (15.0, 19.5, 1.12)]:
    add_ginkgo(gx, gy, gs)
for mx, my, ms in [(-24.0, -36.5, 1.02), (24.0, -36.5, 1.00), (-15.5, 32.0, 1.02), (15.5, 32.0, 1.02)]:
    add_maple(mx, my, ms)

for b in (b_cbrk, b_dbr, b_mar, b_rwal, b_col, b_wood, b_pap, b_xzg, b_xzb, b_gold,
          b_ytil, b_yrdg, b_gtil, b_grdg, b_grn, b_pave, b_road, b_gnd, b_wat, b_rbed,
          b_bark, b_pine, b_cyp, b_gink, b_mapl):
    b.finalize()

# ==============================================================================
# 6. HERO DISTANT CONTEXT (EXCLUDED FROM GLB!) & 15.5-DEG GOLDEN AUTUMN SKY
# ==============================================================================
MAT_HERO_GND  = solid_mat("远景圆明园大地",   (0.100, 0.118, 0.070), rough=0.95)
MAT_HERO_HILL = solid_mat("远景西山黛青远岫", (0.080, 0.102, 0.112), rough=0.94)
b_hg = Batch("远景大地", COL_HERO, MAT_HERO_GND)
b_hg.box(-520.0, 520.0, -520.0, 520.0, -0.72, -0.53)
b_hg.finalize()

b_hh = Batch("远景西山丘陵", COL_HERO, MAT_HERO_HILL, smooth=True)
grid = []
for ix in range(17):
    tx = -1.0 + 2.0*(ix/16.0); row = []
    for iy in range(13):
        ty = iy/12.0; hx = tx*380.0; hy = 110.0 + ty*260.0
        h = -0.53 + (math.sin(ty*math.pi)**1.8)*(28.0 + 14.0*math.cos(tx*2.3+0.5) + 7.0*math.sin(tx*5.1))
        row.append(b_hh.bm.verts.new((hx, hy, h)))
    grid.append(row)
for ix in range(16):
    for iy in range(12):
        b_hh.bm.faces.new((grid[ix][iy], grid[ix+1][iy], grid[ix+1][iy+1], grid[ix][iy+1]))
b_hh.finalize()

world = bpy.data.worlds.new("舍卫城金秋晴空")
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
def set_cam(name, loc, target, ctype='PERSP', lens=36.0, ortho_scale=110.0):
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

# Iconic Southwest elevated Hero framing: Moat Bridge + 4-Pillar Pailou + South City Gate (「城衛舍」) + 4-Hall Buddhist City + North Zuisheng Ge!
cam_hero    = set_cam("Cam_Hero_舍卫城全环境", (-46.0, -88.0, 29.5), (0.0,  1.0, 5.8), 'PERSP', lens=37.0)
cam_front   = set_cam("Cam_正南立面",          ( 0.0, -145.0,  9.5), (0.0,  0.0, 9.5), 'ORTHO', ortho_scale=102.0)
cam_side    = set_cam("Cam_正东侧面",          (145.0,   0.0,  9.5), (0.0,  0.0, 9.5), 'ORTHO', ortho_scale=110.0)
cam_oblique = set_cam("Cam_西南斜俯视",        (-78.0, -84.0, 70.0), (0.0,  0.0, 5.0), 'ORTHO', ortho_scale=122.0)

blend_out = os.path.join(HERE, "圆明园舍卫城_全环境_v01.blend")
bpy.ops.wm.save_as_mainfile(filepath=blend_out)
print("Saved Sheweicheng v0.1 blend:", blend_out)

bpy.ops.object.select_all(action='DESELECT')
total_tris = 0
for cname in [COL_WALL.name, COL_FRONT.name, COL_HALL.name, COL_ENV.name]:
    c = bpy.data.collections[cname]
    for o in c.objects:
        if o.type == 'MESH':
            o.select_set(True)
            total_tris += sum(len(p.vertices) - 2 for p in o.data.polygons)

glb_out = os.path.join(HERE, "sheweicheng.glb")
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

raw_dir = os.environ.get("SHEWEI_V01_RAW", os.path.join(HERE, "renders_raw"))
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
print("Rendered Sheweicheng v0.1 hero.png (2940x1912)")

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
    print(f"Rendered Sheweicheng v0.1 {name}.png (1920x1200)")
print("SHEWEICHENG V01 COMPLETE!")
