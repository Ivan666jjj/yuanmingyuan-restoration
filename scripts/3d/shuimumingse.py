"""
圆明园「水木明瑟（泰西水法风扇房）」v0.1 全环境一体化参数化建模、GLB 导出与四视角渲染脚本
（全站首景「西洋水法机械风扇殿」+ 盛夏翠绿荷塘竹林季！严格遵循 /method/ 与 /3d/ 全部规范）

Grounded in 《圆明园四十景图咏·水木明瑟》 (1744 Tang Dai & Shen Yuan silk painting) + 《钦定日下旧闻考》:
1. Over-Water Bridge-Hall "Shuimu Mingse Dian" (水木明瑟殿 — 骑溪跨水三间四围出廊大殿):
   - 3 wide bays (~14.4 m wide x 9.2 m deep) with full 4-sided colonnade veranda (四围出廊) & wooden balustrade seats (美人靠),
     straddling directly across the rushing Jade-Spring brook on twin arched stone abutment piers (双券过水石墩)
   - East side bay sits directly above the stone-lined hydraulic flume; exposed wooden waterwheel (泰西水法水车转轮) mounted
     cleanly at the East flume arch driven by cascading rockery spring water (叠石飞瀑 + 青石进水闸)!
   - Sweeping upturned dark charcoal-gray cylinder-tile xieshan roof, cool emerald/blue Su-style painted eaves beams,
     deep chestnut timber columns & lattice doors, and Qianlong right-to-left gilded plaque 「瑟明木水」 under the South front eave.
2. Yangzhou "Shui Zhu Ju" Inspired Waterside Study & Winding Gallery (西侧水竹书屋 + 临水曲廊):
   - West lakeside 3-bay pavilion linked by an open winding covered gallery along the bamboo-lined bank.
3. Northwest Rockery Spring Waterfall & Stone Sluice Gate (西北叠石飞泉 + 进水石闸), Curved White-Marble Arch Bridge (单孔石拱桥)
   & Zigzag Stone Footbridge (曲桥) spanning the turquoise lotus pond!
4. Midsummer Emerald Water-Garden Palette (盛夏清凉翠绿季):
   - Floating emerald lotus pads & blooming pink lotus blossoms (盛夏碧荷红莲), lush Yangzhou bamboo groves (修竹),
     drooping emerald weeping willows (翠柳) & gnarled pines on a bounded 72 m x 68 m stone-curbed plinth (all Z >= -0.40 clamped).

Outputs under shuimumingse/scene-v01/:
- 圆明园水木明瑟_全环境_v01.blend
- shuimumingse.glb
- renders/shuimumingse-{hero,front,side,oblique}.webp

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
    plaque_path = os.path.join(TEX_DIR, "plaque_shuimumingse.png")
    if os.path.exists(plaque_path):
        return plaque_path
    code = f"""
from PIL import Image, ImageDraw, ImageFont
W, H = 1120, 380
im = Image.new("RGB", (W, H), (20, 36, 52))
d = ImageDraw.Draw(im)
d.rectangle([0, 0, W-1, H-1], outline=(210, 168, 72), width=22)
d.rectangle([30, 30, W-31, H-31], outline=(176, 138, 54), width=6)
font = ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc", 162, index=3)
text = "瑟明木水"
margin_x = 104
step = (W - 2 * margin_x) / len(text)
for idx, ch in enumerate(text):
    bb = d.textbbox((0, 0), ch, font=font)
    cw, chh = bb[2] - bb[0], bb[3] - bb[1]
    cx = margin_x + (idx + 0.5) * step - cw * 0.5 - bb[0]
    cy = H * 0.54 - chh * 0.5 - bb[1]
    d.text((cx + 4, cy + 4), ch, font=font, fill=(8, 12, 18))
    d.text((cx, cy), ch, font=font, fill=(246, 216, 124))
d.rectangle([W//2 - 22, 40, W//2 + 22, 92], fill=(176, 36, 26))
im.save({plaque_path!r})
"""
    subprocess.run(["python3", "-c", code], check=True)
    return plaque_path

PLAQUE_TEX = ensure_textures()

# ==============================================================================
# 1. CLEAN SCENE, CYCLES OPTIX GPU & MIDSUMMER EMERALD WATER-GARDEN MATERIALS
# ==============================================================================
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.name = "圆明园·水木明瑟全环境精模 v0.1"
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

COL_HALL  = make_col("01 骑溪跨水水木明瑟殿与水竹书屋")
COL_HYDRO = make_col("02 泰西水法木水车进水闸与飞瀑")
COL_ENV   = make_col("03 翠溪荷塘曲桥叠石修竹垂柳 · 纳入GLB")
COL_HERO  = make_col("09 远景圆明园盛夏林湖西山 · 渲染用")
COL_CAM   = make_col("07 审阅与渲染相机")

def solid_mat(name, color, rough=0.82, metallic=0.0):
    m = bpy.data.materials.new(name)
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metallic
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

# Grounded midsummer imperial garden palette (calibrated for 18.0-deg golden summer afternoon light!)
MAT_STONE    = solid_mat("青白石_跨溪石墩拱桥与水闸", (0.48, 0.47, 0.43), rough=0.72)
MAT_CHESTNUT = solid_mat("水竹居_深栗红木构柱廊",     (0.16, 0.032, 0.020), rough=0.48)
MAT_WOOD_D   = solid_mat("楠木深褐隔扇窗棂与水车",    (0.11, 0.042, 0.022), rough=0.62)
MAT_WHEEL    = solid_mat("泰西水法_浸湿深棕木水车",   (0.085, 0.038, 0.018), rough=0.45)
MAT_PAPER    = solid_mat("糊窗高丽素纸",              (0.66, 0.62, 0.54), rough=0.88)
MAT_BRICK    = solid_mat("干摆磨砖青灰山墙",          (0.155, 0.160, 0.164), rough=0.86)
MAT_SU_G     = solid_mat("苏式彩画_石绿额枋",         (0.036, 0.165, 0.108), rough=0.58)
MAT_SU_B     = solid_mat("苏式彩画_石青斗栱带",       (0.032, 0.082, 0.185), rough=0.58)
MAT_GOLD     = solid_mat("鎏金匾框与水法铜轴",        (0.76, 0.52, 0.10), rough=0.28, metallic=0.86)
MAT_TILE     = solid_mat("官式素雅青灰筒瓦屋面",      (0.050, 0.056, 0.064), rough=0.58)
MAT_RIDGE    = solid_mat("青灰筒瓦正脊与瓦垄",        (0.032, 0.036, 0.044), rough=0.56)
MAT_PLAQUE   = img_mat("乾隆御书_水木明瑟匾面",       PLAQUE_TEX, rough=0.40)

MAT_GROUND   = solid_mat("盛夏青翠苔草河岸坡地",      (0.068, 0.145, 0.048), rough=0.94)
MAT_PATH     = solid_mat("青石板园路与水岸石坪",      (0.19, 0.195, 0.188), rough=0.82)
MAT_WATER    = solid_mat("玉泉清溪碧潭反光水面",      (0.010, 0.058, 0.062), rough=0.04)
MAT_FOAM     = solid_mat("叠石飞瀑与水车洁白水花",    (0.64, 0.72, 0.74), rough=0.28)
MAT_RIVERBED = solid_mat("清溪深色卵石河床",          (0.028, 0.048, 0.042), rough=0.95)
MAT_ROCK_D   = solid_mat("西北飞泉青灰叠石",          (0.082, 0.086, 0.080), rough=0.88)
MAT_ROCK_L   = solid_mat("房山太湖峭岩",              (0.148, 0.148, 0.138), rough=0.86)
MAT_BARK     = solid_mat("古松垂柳深褐树干",          (0.10, 0.068, 0.045), rough=0.92)
MAT_PINE     = solid_mat("古松苍翠松针冠",            (0.025, 0.072, 0.030), rough=0.88)
MAT_WILLOW   = solid_mat("盛夏翠绿垂柳叶幕",          (0.055, 0.158, 0.042), rough=0.84)
MAT_BAMBOO   = solid_mat("水竹居青翠修竹",            (0.038, 0.165, 0.044), rough=0.78)
MAT_LOTUS_L  = solid_mat("盛夏碧绿荷叶",              (0.036, 0.142, 0.044), rough=0.68)
MAT_LOTUS_F  = solid_mat("盛夏粉红荷花",              (0.68, 0.145, 0.240), rough=0.65)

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

    def cyl_x(self, x0, x1, yc, zc, r, segs=16):
        h = abs(x1 - x0)
        if h < 1e-4: return
        m = Matrix.Translation((0.5*(x0+x1), yc, zc)) @ Matrix.Rotation(math.pi/2, 4, 'Y')
        bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r, radius2=r, depth=h, matrix=m)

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

b_stn  = Batch("水木明瑟_青白石跨溪墩拱桥水闸", COL_HALL,  MAT_STONE)
b_col  = Batch("水木明瑟_栗红木构柱廊",         COL_HALL,  MAT_CHESTNUT, smooth=True)
b_wood = Batch("水木明瑟_楠木隔扇门窗美人靠",   COL_HALL,  MAT_WOOD_D)
b_whl  = Batch("泰西水法_浸湿木水车与水槽",     COL_HYDRO, MAT_WHEEL)
b_pap  = Batch("水木明瑟_糊窗高丽素纸",         COL_HALL,  MAT_PAPER)
b_brk  = Batch("水木明瑟_青灰磨砖山墙",         COL_HALL,  MAT_BRICK)
b_sug  = Batch("水木明瑟_石绿苏式彩画额枋",     COL_HALL,  MAT_SU_G)
b_sub  = Batch("水木明瑟_石青斗栱平板枋",       COL_HALL,  MAT_SU_B)
b_gold = Batch("水木明瑟_鎏金匾框与铜轴",       COL_HYDRO, MAT_GOLD, smooth=True)
b_tile = Batch("水木明瑟_青灰筒瓦屋面",         COL_HALL,  MAT_TILE, smooth=True)
b_rdg  = Batch("水木明瑟_灰瓦正脊垂脊与瓦垄",   COL_HALL,  MAT_RIDGE)
b_gnd  = Batch("水木明瑟_盛夏青草河岸基底",     COL_ENV,   MAT_GROUND, smooth=True)
b_path = Batch("水木明瑟_青石园路与水岸石坪",   COL_ENV,   MAT_PATH)
b_wat  = Batch("水木明瑟_玉泉清溪碧潭水面",     COL_ENV,   MAT_WATER)
b_foam = Batch("泰西水法_叠石飞瀑与水车水花",   COL_HYDRO, MAT_FOAM, smooth=True)
b_rbed = Batch("水木明瑟_清溪深色河床",         COL_ENV,   MAT_RIVERBED)
b_rkd  = Batch("水木明瑟_西北飞泉青灰叠石",     COL_ENV,   MAT_ROCK_D, smooth=False)
b_rkl  = Batch("水木明瑟_房山太湖峭岩",         COL_ENV,   MAT_ROCK_L, smooth=False)
b_bark = Batch("水木明瑟_古松垂柳深褐树干",     COL_ENV,   MAT_BARK, smooth=True)
b_pine = Batch("水木明瑟_古松苍翠松针冠",       COL_ENV,   MAT_PINE, smooth=False)
b_will = Batch("水木明瑟_盛夏翠绿垂柳叶幕",     COL_ENV,   MAT_WILLOW, smooth=False)
b_bamb = Batch("水木明瑟_水竹居青翠修竹",       COL_ENV,   MAT_BAMBOO, smooth=False)
b_lotl = Batch("水木明瑟_盛夏碧绿荷叶",         COL_ENV,   MAT_LOTUS_L, smooth=False)
b_lotf = Batch("水木明瑟_盛夏粉红荷花",         COL_ENV,   MAT_LOTUS_F, smooth=False)

def build_curved_roof(xc, yc, hx, hy, rx, z_eave, z_ridge, lift=0.48, orient_y=False):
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
    if not orient_y:
        step = 0.62
        lx = -hx + 0.48
        while lx <= hx - 0.48:
            for sgny in (-1.0, 1.0):
                pts = []
                for k in range(6):
                    ly = sgny * (0.1 + (hy - 0.1)*(k/5.0))
                    if abs(ly)/hy >= max(0.0, (abs(lx)-rx)/max(0.1, hx-rx)) - 0.03:
                        pts.append((xc+lx, yc+ly, rz(lx, ly) + 0.04))
                for p in range(len(pts)-1):
                    b_rdg.line_taper(pts[p], pts[p+1], 0.038, 0.038, segs=4)
            lx += step
        b_rdg.box(xc-rx, xc+rx, yc-0.16, yc+0.16, z_ridge-0.06, z_ridge+0.38)
        for sx in (-1.0, 1.0):
            b_rdg.box(xc+sx*rx-0.18, xc+sx*rx+0.18, yc-0.18, yc+0.18, z_ridge+0.18, z_ridge+0.88)
            for sy in (-1.0, 1.0):
                hpts = [(xc+sx*(rx+(hx-rx)*(k/6.0)), yc+sy*(hy*(k/6.0)), rz(sx*(rx+(hx-rx)*(k/6.0)), sy*(hy*(k/6.0)))+0.11) for k in range(7)]
                for k in range(6): b_rdg.line_taper(hpts[k], hpts[k+1], 0.11, 0.085, segs=5)
    else:
        b_rdg.box(xc-0.16, xc+0.16, yc-rx, yc+rx, z_ridge-0.06, z_ridge+0.38)
        for sy in (-1.0, 1.0):
            b_rdg.box(xc-0.18, xc+0.18, yc+sy*rx-0.18, yc+sy*rx+0.18, z_ridge+0.18, z_ridge+0.88)
            for sx in (-1.0, 1.0):
                hpts = [(xc+sx*(hx*(k/6.0)), yc+sy*(rx+(hy-rx)*(k/6.0)), rz(sx*(hx*(k/6.0)), sy*(rx+(hy-rx)*(k/6.0)))+0.11) for k in range(7)]
                for k in range(6): b_rdg.line_taper(hpts[k], hpts[k+1], 0.11, 0.085, segs=5)

# ==============================================================================
# 2. BUILD 01: OVER-WATER 3-BAY FAN HALL "SHUIMU MINGSE DIAN" (骑溪跨水三间四围出廊大殿!)
# Positioned straddling the Jade-Spring brook at (MX = 2.0, MY = 4.0)!
# East hydraulic flume runs straight beneath X in [4.5, 8.8] -> water rushes right under the East bay!
# ==============================================================================
MX, MY = 2.0, 4.0
MPH = 1.35  # Raised stone bridge-hall deck spanning high & dry above the rushing brook!
MCH = 4.45

# Twin arched stone bridge-piers supporting the hall straddling the brook (channel open at X in [4.0, 8.6]!)
b_stn.box(MX - 9.4,  4.0, MY - 6.0, MY + 6.0, -0.40, MPH)   # West & center solid stone abutment pier
b_stn.box(8.6, MX + 9.4, MY - 6.0, MY + 6.0, -0.40, MPH)    # East stone abutment pier
# Arched stone bridge slab spanning across the East hydraulic flume (X in [4.0, 8.6], leaving open arch Z < 0.95!)
b_stn.box(3.8, 8.8, MY - 6.0, MY + 6.0, 0.92, MPH)
# Carved stone arch face-molding on South face over the water flume
for k in range(8):
    t = k / 7.0
    ax = 4.0 + 4.6 * t
    az = 0.20 + 0.72 * math.sin(t * math.pi)
    b_stn.box(ax - 0.35, ax + 0.35, MY - 6.05, MY - 5.85, az, MPH)

# Wrap-around open veranda stone balustrade on South & East overlooking the brook + West steps!
for (xa, xb) in [(MX-9.2, MX-2.2), (MX+2.2, MX+9.2)]:
    b_stn.box(xa, xb, MY-5.88, MY-5.74, MPH, MPH+0.78)
for px in (MX-9.1, MX-5.6, MX-2.2, MX+2.2, MX+5.6, MX+9.1):
    b_stn.box(px-0.11, px+0.11, MY-5.94, MY-5.68, MPH, MPH+0.98)
    b_stn.sphere(px, MY-5.81, MPH+1.04, 0.10, 0.10, 0.10, sub=1)
# Front South stone steps descending to the stone viewing jetty
for k in range(5):
    b_stn.box(MX-2.2, MX+2.2, MY-6.0-(k+1)*0.34, MY-6.0-k*0.34, -0.05, MPH*(1.0 - k/5.0))

# 3 Wide Bays + Full 4-Sided Colonnade Veranda (四围出廊!)
mxs = [MX - 7.4, MX - 2.6, MX + 2.6, MX + 7.4]
mys = [MY - 4.6, MY + 4.6]
for x in mxs:
    for y in mys:
        b_stn.box(x-0.28, x+0.28, y-0.28, y+0.28, MPH, MPH+0.12)
        b_col.cyl(x, y, MPH+0.10, MPH+MCH, 0.21, 0.19, segs=10)
# Inner core columns & delicate Nanmu lattice windows/doors (all 4 sides airy for summer breeze!)
for sx in (mxs[0], mxs[-1]):
    b_brk.box(sx-0.22, sx+0.22, MY-2.8, MY+2.8, MPH, MPH+1.10)
    b_wood.box(sx-0.18, sx+0.18, MY-2.8, MY+2.8, MPH+1.10, MPH+MCH)
    b_pap.box(sx-0.20, sx+0.20, MY-2.6, MY+2.6, MPH+1.25, MPH+MCH-0.45)
for k in range(3):
    xa, xb = mxs[k]+0.18, mxs[k+1]-0.18
    for sy_f in (MY - 2.95, MY + 2.95):
        zb = MPH if (k == 1) else (MPH + 1.02)
        if k != 1: b_brk.box(xa, xb, sy_f-0.15, sy_f+0.15, MPH, zb)
        b_wood.box(xa, xb, sy_f-0.10, sy_f+0.10, MPH+MCH-0.46, MPH+MCH+0.16)
        b_pap.box(xa+0.10, xb-0.10, sy_f-0.04, sy_f+0.04, zb+0.08, MPH+MCH-0.48)
        for m in range(5):
            xm = xa + (xb - xa)*(m/4.0)
            b_wood.box(xm-0.045, xm+0.045, sy_f-0.08, sy_f+0.08, zb, MPH+MCH-0.46)
# Veranda wooden railing seats (美人靠) along sides
b_wood.box(mxs[0]-0.05, mxs[0]+0.05, MY-4.4, MY+4.4, MPH+0.52, MPH+0.92)
b_wood.box(mxs[-1]-0.05, mxs[-1]+0.05, MY-4.4, MY+4.4, MPH+0.52, MPH+0.92)
# Su-style green & blue painted eaves beams + sweeping dark gray cylinder-tile xieshan roof!
b_sug.box(mxs[0]-0.2, mxs[-1]+0.2, MY-4.8, MY+4.8, MPH+MCH-0.48, MPH+MCH)
b_sub.box(mxs[0]-0.4, mxs[-1]+0.4, MY-5.0, MY+5.0, MPH+MCH, MPH+MCH+0.46)
build_curved_roof(MX, MY, 9.8, 6.6, 4.8, MPH+MCH+0.40, MPH+MCH+4.25, lift=0.52)

# Qianlong Imperial Plaque 「瑟明木水」 hung cleanly & unobstructed under South front eave!
def build_shuimu_plaque():
    pw, ph, pd = 3.05, 1.06, 0.10
    py = MY - 5.18
    pz = MPH + MCH - 0.60
    rot_m = Matrix.Translation((MX, py, pz)) @ Matrix.Rotation(math.radians(-11.0), 4, 'X')
    bm_f = bmesh.new()
    bmesh.ops.create_cube(bm_f, size=1.0, matrix=rot_m @ Matrix.Diagonal((pw+0.16, pd, ph+0.16, 1.0)))
    mf = bpy.data.meshes.new("水木明瑟_匾额鎏金框"); bm_f.to_mesh(mf); bm_f.free()
    of = bpy.data.objects.new("水木明瑟_匾额鎏金框", mf); COL_HALL.objects.link(of); of.data.materials.append(MAT_GOLD)
    bm_p = bmesh.new(); uv_l = bm_p.loops.layers.uv.verify()
    yf = -pd*0.5 - 0.015
    corners = [(-pw*0.5, yf, -ph*0.5, 0, 0), (pw*0.5, yf, -ph*0.5, 1, 0), (pw*0.5, yf, ph*0.5, 1, 1), (-pw*0.5, yf, ph*0.5, 0, 1)]
    vs = [bm_p.verts.new(rot_m @ Vector((x,y,z))) for (x,y,z,_,_) in corners]
    f = bm_p.faces.new(vs)
    for lp, (_,_,_,u,v) in zip(f.loops, corners): lp[uv_l].uv = (u,v)
    mp = bpy.data.meshes.new("乾隆御书_水木明瑟匾面"); bm_p.to_mesh(mp); bm_p.free()
    op = bpy.data.objects.new("乾隆御书_水木明瑟匾面", mp); COL_HALL.objects.link(op); op.data.materials.append(MAT_PLAQUE)

build_shuimu_plaque()

# ==============================================================================
# 3. BUILD 02: WESTERN HYDRAULICS — WOODEN WATERWHEEL (泰西水法水车!), SLUICE GATE & WATERFALL!
# Positioned prominently right beside the East flume (WX = 11.8, WY = 2.0, Z_axis = 1.65 m) so it's a HERO star!
# ==============================================================================
WX, WY, WZ, WR = 12.2, 2.2, 1.65, 2.15
# Heavy timber A-frame bearings supporting the waterwheel shaft & gilded bronze axle connecting into the East fan bay!
b_stn.box(WX-1.1, WX+1.2, WY-0.8, WY+0.8, -0.35, 0.55)
b_whl.line_taper((WX-0.8, WY-0.65, 0.5), (WX-0.8, WY, WZ+0.15), 0.14, 0.12, segs=6)
b_whl.line_taper((WX-0.8, WY+0.65, 0.5), (WX-0.8, WY, WZ+0.15), 0.14, 0.12, segs=6)
b_whl.line_taper((WX+0.8, WY-0.65, 0.5), (WX+0.8, WY, WZ+0.15), 0.14, 0.12, segs=6)
b_whl.line_taper((WX+0.8, WY+0.65, 0.5), (WX+0.8, WY, WZ+0.15), 0.14, 0.12, segs=6)
# Bronze drive shaft extending from waterwheel center straight into the East bay of Shuimu Mingse Dian!
b_gold.cyl_x(MX + 7.2, WX + 1.0, WY, WZ, 0.13, segs=12)
# Twin wooden wheel rims + 12 radial spokes + 12 wooden paddle buckets!
N_SPK = 12
for k in range(N_SPK):
    a0 = k * (2.0 * math.pi / N_SPK)
    a1 = (k + 1) * (2.0 * math.pi / N_SPK)
    p0 = (WX, WY + WR * math.cos(a0), WZ + WR * math.sin(a0))
    p1 = (WX, WY + WR * math.cos(a1), WZ + WR * math.sin(a1))
    # Twin rims (front/back in X)
    for dx in (-0.42, 0.42):
        b_whl.line_taper((WX+dx, WY, WZ), (p0[0]+dx, p0[1], p0[2]), 0.065, 0.055, segs=5)
        b_whl.line_taper((p0[0]+dx, p0[1], p0[2]), (p1[0]+dx, p1[1], p1[2]), 0.085, 0.085, segs=5)
    # Paddle blade catching the waterfall stream
    pm_y = WY + (WR - 0.12) * math.cos(a0)
    pm_z = WZ + (WR - 0.12) * math.sin(a0)
    m_pad = Matrix.Translation((WX, pm_y, pm_z)) @ Matrix.Rotation(a0, 4, 'X')
    bmesh.ops.create_cube(b_whl.bm, size=1.0, matrix=m_pad @ Matrix.Diagonal((0.92, 0.36, 0.07, 1.0)))

# Elevated wooden/stone water flume (引水木槽 + 进水石闸) channeling water from NE rockery hill straight onto the wheel top!
b_stn.box(11.0, 14.5, 9.5, 13.0, -0.35, 4.35)   # Upper stone sluice-gate reservoir (青石进水闸)
b_whl.box(WX-0.55, WX+0.55, WY+0.8, 10.2, 3.65, 4.05)  # Overhead timber chute feeding waterwheel!
# Cascading white-foam waterfall pouring out of chute onto waterwheel blades & splashing into brook!
for k in range(7):
    t = k / 6.0
    wy_f = WY + 1.15 - 1.5 * t
    wz_f = 3.72 - 3.65 * (t ** 1.65)
    b_foam.sphere(WX, wy_f, wz_f, 0.52 + 0.25*t, 0.38, 0.42, sub=1)
b_foam.sphere(WX, WY - 0.5, 0.05, 1.45, 1.25, 0.32, sub=1)
# Secondary scenic rockery waterfall tumbling into North-East pool
for k in range(5):
    t = k / 4.0
    b_foam.sphere(15.2 + 0.4*t, 9.5 - 3.8*t, 3.4 - 3.35*(t**1.4), 0.72 + 0.2*t, 0.45, 0.48, sub=1)

# ==============================================================================
# 4. BUILD 03: WEST LAKESIDE STUDY "SHUIZHU JU" (西侧水竹书屋) + WINDING GALLERY (曲廊) + BRIDGES!
# ==============================================================================
# 1) West 3-bay Lakeside Study Pavilion (X = -19.5, Y = -2.0, facing East over the lotus pond!)
SX, SY, SPH, SCH = -19.5, -2.0, 0.85, 3.85
b_stn.box(SX-4.4, SX+4.4, SY-6.4, SY+6.4, -0.35, SPH)
sys_b = [SY + dy for dy in (-5.0, -1.7, 1.7, 5.0)]
for y in sys_b:
    b_col.cyl(SX-3.2, y, SPH, SPH+SCH, 0.17, 0.15, segs=8)
    b_col.cyl(SX+3.2, y, SPH, SPH+SCH, 0.17, 0.15, segs=8)
b_brk.box(SX-3.4, SX-3.0, sys_b[0], sys_b[-1], SPH, SPH+SCH)
b_brk.box(SX-3.2, SX+2.2, sys_b[0]-0.18, sys_b[0]+0.18, SPH, SPH+SCH)
b_brk.box(SX-3.2, SX+2.2, sys_b[-1]-0.18, sys_b[-1]+0.18, SPH, SPH+SCH)
# South gable framed bamboo-viewing lattice window facing Hero camera!
b_wood.box(SX-1.8, SX+0.8, sys_b[0]-0.24, sys_b[0]-0.14, SPH+1.05, SPH+SCH-0.65)
b_pap.box(SX-1.65, SX+0.65, sys_b[0]-0.26, sys_b[0]-0.20, SPH+1.18, SPH+SCH-0.78)
b_wood.box(SX+2.1, SX+2.28, sys_b[0]+0.15, sys_b[-1]-0.15, SPH, SPH+SCH)
b_pap.box(SX+2.06, SX+2.10, sys_b[0]+0.3, sys_b[-1]-0.3, SPH+0.95, SPH+SCH-0.42)
b_sug.box(SX-3.4, SX+3.4, sys_b[0]-0.2, sys_b[-1]+0.2, SPH+SCH-0.40, SPH+SCH+0.06)
build_curved_roof(SX, SY, 4.9, 7.2, 2.2, SPH+SCH+0.02, SPH+SCH+3.25, lift=0.44, orient_y=True)

# 2) Winding Waterside Covered Corridor (临水曲廊) linking West Study -> Shuimu Mingse Dian!
for cx0, cx1, cy0, cy1 in [(-19.5, -16.8, 4.2, 8.8), (-16.8, -7.2, 5.8, 8.6)]:
    b_stn.box(cx0, cx1, cy0, cy1, -0.25, 0.62)
    if (cx1-cx0) > (cy1-cy0):
        for kb in range(4):
            px = cx0 + 0.35 + (cx1-cx0-0.70)*(kb/3.0)
            b_col.cyl(px, cy0+0.30, 0.62, 3.55, 0.13, 0.12, segs=8)
            b_col.cyl(px, cy1-0.30, 0.62, 3.55, 0.13, 0.12, segs=8)
        b_wood.box(cx0+0.2, cx1-0.2, cy0+0.26, cy0+0.34, 0.62, 1.20)
        b_sug.box(cx0, cx1, cy0, cy1, 3.25, 3.60)
        yc = 0.5*(cy0+cy1); hr = 0.5*(cy1-cy0)+0.70
        pts = [(yc+(-1+2*k/8.0)*hr, 3.56+1.05*(math.cos((-1+2*k/8.0)*math.pi*0.5)**1.25)) for k in range(9)]
        b_tile.quad_prism_x(pts + [(yc+hr, 3.44),(yc-hr, 3.44)], cx0-0.25, cx1+0.25)
        b_rdg.box(cx0-0.22, cx1+0.22, yc-0.08, yc+0.08, 4.58, 4.74)
    else:
        for kb in range(3):
            py = cy0 + 0.35 + (cy1-cy0-0.70)*(kb/2.0)
            b_col.cyl(cx0+0.30, py, 0.62, 3.55, 0.13, 0.12, segs=8)
            b_col.cyl(cx1-0.30, py, 0.62, 3.55, 0.13, 0.12, segs=8)
        b_sug.box(cx0, cx1, cy0, cy1, 3.25, 3.60)
        xc = 0.5*(cx0+cx1); hr = 0.5*(cx1-cx0)+0.70
        pts = [(xc+(-1+2*k/8.0)*hr, 3.56+1.05*(math.cos((-1+2*k/8.0)*math.pi*0.5)**1.25)) for k in range(9)]
        b_tile.quad_prism_y(pts + [(xc+hr, 3.44),(xc-hr, 3.44)], cy0-0.25, cy1+0.25)
        b_rdg.box(xc-0.08, xc+0.08, cy0-0.22, cy1+0.22, 4.58, 4.74)

# 3) Single-Arch White-Marble Bridge spanning the South Lotus Pond straight toward Shuimu Mingse Dian!
def build_arch_bridge(xc, y0, y1, half_w=1.85):
    yc = 0.5*(y0+y1); span = y1 - y0
    def zt(y):
        t = max(0.0, min(1.0, (y - y0)/span))
        return 0.08 + 1.55 * (math.sin(t * math.pi) ** 1.12)
    def zb(y):
        dy = abs(y - yc); r = 3.6
        if dy < r: return -0.05 + math.sqrt(max(0.0, r*r - dy*dy)) * 0.36
        return -0.38
    N = 20
    for k in range(N):
        ya = y0 + span*(k/N); yb = y0 + span*((k+1)/N)
        za_t, zb_t = zt(ya), zt(yb); za_b, zb_b = zb(ya), zb(yb)
        b_stn.quad_prism_x([(ya, za_b),(yb, zb_b),(yb, zb_t),(ya, za_t)], xc-half_w, xc+half_w)
        for sx in (xc-half_w+0.13, xc+half_w-0.13):
            b_stn.quad_prism_x([(ya, za_t-0.04),(yb, zb_t-0.04),(yb, zb_t+0.75),(ya, za_t+0.75)], sx-0.08, sx+0.08)
            b_stn.quad_prism_x([(ya, za_t+0.73),(yb, zb_t+0.73),(yb, zb_t+0.85),(ya, za_t+0.85)], sx-0.11, sx+0.11)
    for k in range(5):
        py = y0 + span*(k/4.0); pz = zt(py)
        for sx in (xc-half_w+0.13, xc+half_w-0.13):
            b_stn.box(sx-0.11, sx+0.11, py-0.11, py+0.11, pz, pz+1.00)
            b_stn.sphere(sx, py, pz+1.06, 0.10, 0.10, 0.10, sub=1)

build_arch_bridge(2.0, -21.5, -9.5, half_w=1.85)
# Stone viewing jetty linking north end of arch bridge straight to Shuimu Mingse Dian South steps!
b_stn.box(-1.2, 5.2, -9.8, -2.0, -0.35, 0.25)

# 4) Zigzag Stone Footbridge (九曲石桥) meandering across the West lotus bay from Study -> Jetty!
for (x0, x1, y0, y1) in [(-15.2, -10.0, -5.8, -3.6), (-11.6, -9.4, -10.5, -3.6), (-11.6, -1.0, -10.5, -8.3)]:
    b_stn.box(x0, x1, y0, y1, -0.35, 0.28)
    for px in (x0+0.2, x1-0.2):
        for py in (y0+0.2, y1-0.2):
            b_stn.box(px-0.09, px+0.09, py-0.09, py+0.09, 0.28, 0.88)

# ==============================================================================
# 5. BUILD 04: BOUNDED 72 m x 68 m LOTUS POND, ROCKERY SPRING, LOTUS BLOSSOMS & BAMBOO!
# ==============================================================================
DX, DY = 36.0, 34.0

def water_dist(x, y):
    # Central wide lotus pond south & west of Shuimu Mingse Dian + rushing stream channel passing under X in [4.0, 13.5]!
    d_pond = math.hypot((x + 2.0) / 18.5, (y + 11.5) / 10.5) - 1.0
    d_strm = math.hypot((x - 9.5) / 5.2, (y - 3.0) / 14.5) - 1.0
    return min(d_pond, d_strm) * 10.0

def ground_z(x, y):
    d = water_dist(x, y)
    if d < -0.4:
        return -0.38
    elif d < 1.2:
        t = (d + 0.4) / 1.6
        return -0.38 + 0.38 * (t * t * (3.0 - 2.0 * t))
    return 0.0

NGX, NGY = 44, 40
gxs = [-DX + 2.0*DX*(i/NGX) for i in range(NGX+1)]
gys = [-DY + 2.0*DY*(j/NGY) for j in range(NGY+1)]
gv = [[b_gnd.bm.verts.new((x, y, ground_z(x, y))) for y in gys] for x in gxs]
for i in range(NGX):
    for j in range(NGY):
        b_gnd.bm.faces.new((gv[i][j], gv[i+1][j], gv[i+1][j+1], gv[i][j+1]))

b_rbed.box(-DX, DX, -DY, DY, -0.52, -0.34)
b_wat.box(-DX+0.4, DX-0.4, -DY+0.4, DY-0.4, -0.22, -0.10)
# Outer stone diorama curb + South stone approach path
b_stn.box(-DX-0.4, DX+0.4, -DY-0.4, -DY, -0.55, 0.06)
b_stn.box(-DX-0.4, DX+0.4,  DY, DY+0.4,  -0.55, 0.06)
b_stn.box(-DX-0.4, -DX,    -DY, DY,      -0.55, 0.06)
b_stn.box( DX, DX+0.4,     -DY, DY,      -0.55, 0.06)
b_path.box(-1.5, 5.5, -DY, -21.2, -0.02, 0.04)

# Sculpted North-East & North-West Rockery Spring Hills flanking the waterfall & sluice gate!
rng = random.Random(174408)
rockery_specs = [
    (16.5, 13.5, 5.2, 4.6, 5.2), (10.5, 16.5, 4.8, 4.2, 4.8), (21.5,  8.5, 4.6, 4.0, 4.6),
    (19.5,  1.5, 3.8, 3.4, 3.9), (16.5, -6.5, 3.4, 3.0, 3.2), (22.5, -3.5, 4.2, 3.6, 4.0),
    ( 3.5, 18.5, 4.5, 3.8, 4.2), (-6.5, 18.5, 4.2, 3.6, 3.8), (-15.5, 16.5, 3.8, 3.2, 3.5),
    (-19.5,-14.5, 2.8, 2.4, 2.6), (12.5,-18.5, 2.8, 2.4, 2.5),
]
for idx, (rx, ry, sx, sy, sz) in enumerate(rockery_specs):
    tb = b_rkd if idx % 2 == 0 else b_rkl
    tb.organic_blob(rx, ry, sz*0.40, sx, sy, sz*0.56, rng, sub=2, jagged=0.34)
    tb.organic_blob(rx+rng.uniform(-0.8,0.8), ry+rng.uniform(-0.8,0.8), sz*0.85, sx*0.54, sy*0.50, sz*0.48, rng, sub=1, jagged=0.36)

# Floating Midsummer Emerald Lotus Pads & Pink Blossoms (盛夏碧荷红莲!) scattered cleanly in the lotus pond!
lotus_clusters = [
    (-8.5, -14.5, 11), (-4.5, -16.5, 10), (7.8, -14.0, 12), (10.5, -9.5, 10),
    (-12.5, -11.5, 9), (-4.5, -6.5, 8), (6.5, -18.5, 9),
]
for cx, cy, cnt in lotus_clusters:
    for _ in range(cnt):
        lx = cx + rng.uniform(-2.6, 2.6)
        ly = cy + rng.uniform(-2.2, 2.2)
        if water_dist(lx, ly) < -0.8:
            r_pad = rng.uniform(0.32, 0.56)
            b_lotl.cyl(lx, ly, -0.09, -0.05, r_pad, r_pad, segs=8)
            if rng.random() < 0.34:
                b_lotf.sphere(lx, ly, 0.14, 0.18, 0.18, 0.22, sub=1)

# Lush Midsummer Bamboo Groves (水竹居修竹!), Weeping Willows (翠柳!) & Ancient Pines!
def add_pine(x, y, z0, sc=1.0):
    lx, ly = rng.uniform(-0.35,0.35)*sc, rng.uniform(-0.35,0.35)*sc
    p0 = (x, y, max(-0.35, z0-0.12)); p1 = (x+lx*0.4, y+ly*0.4, z0+2.6*sc)
    p2 = (x+lx*0.9, y+ly*0.8, z0+5.4*sc); p3 = (x+lx*0.6, y+ly*0.6, z0+7.4*sc)
    b_bark.line_taper(p0, p1, 0.30*sc, 0.22*sc, segs=6)
    b_bark.line_taper(p1, p2, 0.22*sc, 0.14*sc, segs=6)
    b_bark.line_taper(p2, p3, 0.14*sc, 0.07*sc, segs=5)
    for k in range(4):
        ang = 2.0*math.pi*k/4.0 + rng.uniform(-0.35,0.35)
        bx = p2[0]+math.cos(ang)*2.1*sc; by = p2[1]+math.sin(ang)*2.1*sc; bz = z0+(4.6+0.60*k)*sc
        b_bark.line_taper((p2[0], p2[1], bz-0.5*sc), (bx, by, bz), 0.09*sc, 0.04*sc, segs=5)
        b_pine.organic_blob(bx, by, bz+0.2*sc, 2.0*sc, 1.9*sc, 0.58*sc, rng, sub=2, jagged=0.16)
    b_pine.organic_blob(p3[0], p3[1], p3[2]+0.3*sc, 2.1*sc, 2.0*sc, 0.64*sc, rng, sub=2, jagged=0.16)

def add_willow(x, y, lx, ly, sc=1.0):
    p0 = (x, y, -0.10); p1 = (x+lx*0.45*sc, y+ly*0.45*sc, 2.4*sc); p2 = (x+lx*sc, y+ly*sc, 4.6*sc)
    b_bark.line_taper(p0, p1, 0.24*sc, 0.16*sc, segs=6); b_bark.line_taper(p1, p2, 0.16*sc, 0.07*sc, segs=5)
    for k in range(5):
        ang = 2.0*math.pi*k/5.0 + rng.uniform(-0.35,0.35)
        b_will.organic_blob(p2[0]+math.cos(ang)*1.9*sc, p2[1]+math.sin(ang)*1.9*sc, p2[2]-0.85*sc, 1.35*sc, 1.28*sc, 1.90*sc, rng, sub=2, jagged=0.16)
    b_will.organic_blob(p2[0], p2[1], p2[2]+0.35*sc, 1.95*sc, 1.85*sc, 0.95*sc, rng, sub=2, jagged=0.16)

def add_bamboo(cx, cy, count=8):
    for _ in range(count):
        bx = cx + rng.uniform(-1.8, 1.8); by = cy + rng.uniform(-1.8, 1.8); bh = rng.uniform(4.8, 7.2)
        b_bamb.line_taper((bx, by, -0.1), (bx+rng.uniform(-0.35,0.35), by+rng.uniform(-0.35,0.35), bh), 0.06, 0.025, segs=5)
        b_bamb.organic_blob(bx, by, bh-0.7, 1.05, 1.05, 1.25, rng, sub=1, jagged=0.22)

# Ancient pines behind the hill & corners
for px, py, pz, ps in [
    (-26.5, 22.0, 0.0, 1.25), ( 25.5, 20.5, 0.0, 1.25), ( 27.5,-16.5, 0.0, 1.18),
    (-27.5,-22.5, 0.0, 1.18), ( 18.5, 16.5, 2.0, 1.12), (-10.5, 23.0, 0.0, 1.20),
]:
    add_pine(px, py, pz, ps)
# Emerald weeping willows trailing over the lotus pond & bridges
for wx, wy, lx, ly, ws in [
    (-14.5, -22.5, 0.4, 0.7, 1.08), (14.5, -22.5, -0.4, 0.7, 1.06),
    ( 22.5,  -9.5, -0.7, -0.2, 1.02), (-24.5, -11.5, 0.7, 0.2, 1.04),
]:
    add_willow(wx, wy, lx, ly, ws)
# Dense Yangzhou-style bamboo groves framing Shui Zhu Ju & Shuimu Mingse Dian!
for bx, by, cnt in [
    (-27.5, 4.5, 10), (-26.5, 12.5, 10), (-14.0, 14.5, 9),
    (  2.0, 15.5, 10), ( 26.5,  4.5, 10), ( 18.5, 22.5, 9),
]:
    add_bamboo(bx, by, cnt)

for b in (b_stn, b_col, b_wood, b_whl, b_pap, b_brk, b_sug, b_sub, b_gold, b_tile, b_rdg,
          b_gnd, b_path, b_wat, b_foam, b_rbed, b_rkd, b_rkl, b_bark, b_pine, b_will, b_bamb, b_lotl, b_lotf):
    b.finalize()

# ==============================================================================
# 6. HERO DISTANT CONTEXT (EXCLUDED FROM GLB!) & WARM MIDSUMMER AFTERNOON SKY
# ==============================================================================
MAT_HERO_GND  = solid_mat("远景圆明园盛夏林地", (0.068, 0.125, 0.052), rough=0.95)
MAT_HERO_HILL = solid_mat("远景西山青翠远岫",   (0.062, 0.102, 0.095), rough=0.94)
b_hg = Batch("远景大地", COL_HERO, MAT_HERO_GND)
b_hg.box(-450.0, 450.0, -450.0, 450.0, -0.70, -0.53)
b_hg.finalize()

b_hh = Batch("远景西山丘陵", COL_HERO, MAT_HERO_HILL, smooth=True)
grid = []
for ix in range(17):
    tx = -1.0 + 2.0*(ix/16.0); row = []
    for iy in range(13):
        ty = iy/12.0; hx = tx*320.0; hy = 85.0 + ty*220.0
        h = -0.53 + (math.sin(ty*math.pi)**1.8)*(26.0 + 13.0*math.cos(tx*2.3+0.5) + 7.0*math.sin(tx*5.1))
        row.append(b_hh.bm.verts.new((hx, hy, h)))
    grid.append(row)
for ix in range(16):
    for iy in range(12):
        b_hh.bm.faces.new((grid[ix][iy], grid[ix+1][iy], grid[ix+1][iy+1], grid[ix][iy+1]))
b_hh.finalize()

world = bpy.data.worlds.new("水木明瑟盛夏晴空")
scene.world = world
wnt = world.node_tree
wnt.nodes.clear()
w_out = wnt.nodes.new("ShaderNodeOutputWorld")
w_bg  = wnt.nodes.new("ShaderNodeBackground")
w_sky = wnt.nodes.new("ShaderNodeTexSky")
w_sky.sky_type = 'MULTIPLE_SCATTERING'
w_sky.sun_disc = True
w_sky.sun_elevation = math.radians(18.0)
w_sky.sun_rotation  = math.radians(-132.0)
w_sky.air_density = 1.55
if hasattr(w_sky, "aerosol_density"): w_sky.aerosol_density = 2.25
w_sky.ozone_density = 1.5
w_bg.inputs["Strength"].default_value = 0.88
wnt.links.new(w_sky.outputs["Color"], w_bg.inputs["Color"])
wnt.links.new(w_bg.outputs["Background"], w_out.inputs["Surface"])

# ==============================================================================
# 7. CAMERAS, SAVE BLEND, EXPORT FULL-ENV GLB & RENDER 4 OPTIX VIEWS
# ==============================================================================
def set_cam(name, loc, target, ctype='PERSP', lens=36.0, ortho_scale=88.0):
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

# Iconic Southeast-Southwest Hero framing? Wait: waterwheel is on the EAST side (X=+12.2)!
# So framing from slightly SOUTHEAST (+32, -56, 20.5) shows BOTH the front 「瑟明木水」 plaque, the rushing waterwheel & waterfall on the right, the arch bridge & lotus pond in front, AND Shui Zhu Ju + bamboo on the left!!
cam_hero    = set_cam("Cam_Hero_水木明瑟全环境", ( 32.0, -56.0, 21.0), (0.5,  0.5, 3.6), 'PERSP', lens=37.0)
cam_front   = set_cam("Cam_正南立面",            (  0.0,-115.0,  6.5), (0.0,  0.0, 6.5), 'ORTHO', ortho_scale=84.0)
cam_side    = set_cam("Cam_正东侧面_水车飞瀑",    (115.0,   0.0,  6.5), (0.0,  0.0, 6.5), 'ORTHO', ortho_scale=80.0)
cam_oblique = set_cam("Cam_东南斜俯视",          ( 62.0, -64.0, 56.0), (0.0,  0.0, 3.0), 'ORTHO', ortho_scale=96.0)

blend_out = os.path.join(HERE, "圆明园水木明瑟_全环境_v01.blend")
bpy.ops.wm.save_as_mainfile(filepath=blend_out)
print("Saved Shuimu Mingse v0.1 blend:", blend_out)

bpy.ops.object.select_all(action='DESELECT')
total_tris = 0
for cname in [COL_HALL.name, COL_HYDRO.name, COL_ENV.name]:
    c = bpy.data.collections[cname]
    for o in c.objects:
        if o.type == 'MESH':
            o.select_set(True)
            total_tris += sum(len(p.vertices) - 2 for p in o.data.polygons)

glb_out = os.path.join(HERE, "shuimumingse.glb")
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

raw_dir = os.environ.get("SHUIMU_V01_RAW", os.path.join(HERE, "renders_raw"))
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
scene.view_settings.exposure = -2.62
scene.cycles.samples = 96
scene.camera = cam_hero
scene.render.filepath = os.path.join(raw_dir, "hero.png")
bpy.ops.render.render(write_still=True)
print("Rendered Shuimu Mingse v0.1 hero.png (2940x1912)")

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
    print(f"Rendered Shuimu Mingse v0.1 {name}.png (1920x1200)")
print("SHUIMU MINGSE V01 COMPLETE!")
