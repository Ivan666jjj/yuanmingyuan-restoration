"""
圆明园绮春园「正觉寺」v0.1 全环境一体化参数化建模、GLB 导出与四视角渲染脚本（绮春园三维第一景！）
Grounded in 2002–2011 Beijing archaeological survey & on-site reconstruction + Yangshi Lei archives + historic photographs:
- Strict South-to-North 4-Courtyard Imperial Tibetan-Buddhist Temple Axial Sequence (西路主院落):
  1. Mountain Gate (山门, 3 bays, gray-tile green-trimmed roof, vermilion masonry, arched central gateway with plaque 「寺覺正建敕」)
  2. Symmetric Bell & Drum Towers (钟鼓楼, square 2-story gray-tile xieshan pavilions flanking first courtyard)
  3. Hall of Heavenly Kings (天王殿, 5 bays, single-eave gray-tile xieshan roof, vermilion columns, blue-green Xuanzi painted beams)
  4. Hall of Three Sages / Main Buddha Hall (三圣殿 / 正觉殿, 5 wide bays, grand bright-yellow glazed tile hip-and-gable roof, elevated marble platform & central Danbi ramp, East/West 3-bay 配殿)
  5. Iconic Octagonal Double-Eave Manjushri Pavilion (文殊亭, octagonal double-eave bright-yellow glazed pyramidal roof + gilded Baoding finial, historically housing the 10m Manjushri on Blue Lion statue!)
  6. Two-Story Rear Hall "Zuishang Lou" (最上楼, 7 bays wide, 2-story gray-tile xieshan rear cloister building)
- Full Bounded Temple Precinct included in `zhengjuesi.glb` (<= 7 MB uncompressed Y-up!):
  * 66 m x 116 m bounded blue-brick temple courtyard plinth (Z in [-0.55, 0.0]) with outer carved stone curb
  * Four-sided Imperial Crimson Temple Enclosure Walls with gray-tile green-trimmed caps + inner courtyard dividing walls & side gates
  * Famous surviving Centuries-Old Golden Autumn Ginkgo Trees (百年金秋古银杏树!) & ancient temple cypresses/pines inside the courtyards (all Z >= -0.40 clamped!)

Outputs under zhengjuesi/scene-v01/:
- 正觉寺_全环境_v01.blend
- zhengjuesi.glb
- renders/zhengjuesi-{hero,front,side,oblique}.webp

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
    plaque_path = os.path.join(TEX_DIR, "plaque_zhengjuesi.png")
    if os.path.exists(plaque_path):
        return plaque_path
    code = f"""
from PIL import Image, ImageDraw, ImageFont
W, H = 1024, 384
# Imperial Tibetan-Buddhist temple stone-carved/indigo gilded plaque: right-to-left 「寺覺正建敕」
im = Image.new("RGB", (W, H), (22, 34, 56))
d = ImageDraw.Draw(im)
d.rectangle([0, 0, W-1, H-1], outline=(212, 168, 68), width=22)
d.rectangle([30, 30, W-31, H-31], outline=(176, 136, 54), width=6)
font = ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc", 142, index=3)
text = "寺覺正建敕"
margin_x = 84
step = (W - 2 * margin_x) / len(text)
for idx, ch in enumerate(text):
    bb = d.textbbox((0, 0), ch, font=font)
    cw, chh = bb[2] - bb[0], bb[3] - bb[1]
    cx = margin_x + (idx + 0.5) * step - cw * 0.5 - bb[0]
    cy = H * 0.53 - chh * 0.5 - bb[1]
    d.text((cx + 3, cy + 3), ch, font=font, fill=(10, 14, 22))
    d.text((cx, cy), ch, font=font, fill=(244, 210, 118))
d.rectangle([W//2 - 20, 44, W//2 + 20, 96], fill=(172, 36, 26))
im.save({plaque_path!r})
"""
    subprocess.run(["python3", "-c", code], check=True)
    return plaque_path

PLAQUE_TEX = ensure_textures()

# ==============================================================================
# 1. CLEAN SCENE, CYCLES OPTIX GPU & IMPERIAL TEMPLE MATERIALS
# ==============================================================================
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.name = "绮春园·正觉寺全院落精模 v0.1"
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

COL_FRONT = make_col("01 山门钟鼓楼与天王殿")
COL_MAIN  = make_col("02 三圣殿东西配殿与八角重檐文殊亭")
COL_REAR  = make_col("03 七间两层最上楼")
COL_ENV   = make_col("04 四进青砖庭院红墙与百年金秋古银杏 · 纳入GLB")
COL_HERO  = make_col("09 远景园林山峦 · 渲染用")
COL_CAM   = make_col("07 审阅与渲染相机")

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

MAT_STONE    = solid_mat("正觉寺青白石台基踏跺",  (0.52, 0.50, 0.45), rough=0.72)
MAT_RED_WALL = solid_mat("皇家古刹朱红宫墙",      (0.185, 0.022, 0.015), rough=0.82)
MAT_CRIMSON  = solid_mat("殿宇朱红漆柱木构",      (0.21, 0.022, 0.014), rough=0.46)
MAT_JUJUBE   = solid_mat("枣红隔扇门窗棂",        (0.14, 0.022, 0.015), rough=0.56)
MAT_PAPER    = solid_mat("糊窗高丽素纸",          (0.68, 0.63, 0.52), rough=0.88)
MAT_BRICK    = solid_mat("干摆磨砖灰墙",          (0.16, 0.165, 0.168), rough=0.86)
MAT_XZ_G     = solid_mat("旋子彩画_石绿额枋",     (0.042, 0.16, 0.105), rough=0.58)
MAT_XZ_B     = solid_mat("旋子彩画_石青斗栱带",   (0.036, 0.080, 0.18), rough=0.58)
MAT_GOLD     = solid_mat("赤金宝顶与香炉匾框",    (0.76, 0.50, 0.09), rough=0.28, metallic=0.85)
MAT_GTILE    = solid_mat("传统官式青灰筒瓦",      (0.058, 0.064, 0.072), rough=0.60)
MAT_GRDG     = solid_mat("灰瓦屋脊与筒瓦垄",      (0.036, 0.040, 0.048), rough=0.56)
MAT_YTILE    = solid_mat("明黄琉璃筒瓦_正殿文殊亭",(0.50, 0.21, 0.008), rough=0.26, coat=0.72)
MAT_YRDG     = solid_mat("明黄琉璃正吻与瓦垄",    (0.36, 0.14, 0.005), rough=0.24, coat=0.76)
MAT_GRN_TRIM = solid_mat("绿琉璃剪边瓦饰",        (0.032, 0.175, 0.088), rough=0.28, coat=0.65)
MAT_PLAQUE   = img_mat("御书_敕建正觉寺匾面",     PLAQUE_TEX, rough=0.42)
MAT_PAVE     = solid_mat("寺院青砖墁地基底",      (0.095, 0.100, 0.108), rough=0.90)
MAT_ROAD     = solid_mat("中轴青石甬道",          (0.24, 0.23, 0.21), rough=0.76)
MAT_BARK     = solid_mat("古银杏古柏苍劲树干",    (0.11, 0.075, 0.050), rough=0.92)
MAT_GINKGO   = solid_mat("百年古银杏金秋黄叶",    (0.62, 0.34, 0.012), rough=0.82)
MAT_PINE     = solid_mat("古松墨绿云片冠",        (0.032, 0.068, 0.032), rough=0.88)
MAT_CYPRESS  = solid_mat("古刹苍柏深翠冠",        (0.036, 0.076, 0.034), rough=0.88)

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

# Shared material batches across temple precinct (clean & compact!)
b_stone  = Batch("正觉寺_青白石台基踏跺与围缘", COL_ENV,   MAT_STONE)
b_pave   = Batch("正觉寺_四进青砖墁地基底",     COL_ENV,   MAT_PAVE)
b_road   = Batch("正觉寺_中轴青石甬道",         COL_ENV,   MAT_ROAD)
b_rwall  = Batch("正觉寺_红墙与殿宇朱红墙体",   COL_ENV,   MAT_RED_WALL)
b_brick  = Batch("正觉寺_磨砖灰墙山墙",         COL_ENV,   MAT_BRICK)
b_col    = Batch("正觉寺_殿宇朱红檐柱",         COL_MAIN,  MAT_CRIMSON, smooth=True)
b_door   = Batch("正觉寺_枣红隔扇门窗",         COL_MAIN,  MAT_JUJUBE)
b_paper  = Batch("正觉寺_糊窗高丽素纸",         COL_MAIN,  MAT_PAPER)
b_xzg    = Batch("正觉寺_石绿旋子彩画额枋",     COL_MAIN,  MAT_XZ_G)
b_xzb    = Batch("正觉寺_石青斗栱平板枋",       COL_MAIN,  MAT_XZ_B)
b_gold   = Batch("正觉寺_赤金宝顶香炉与匾框",   COL_MAIN,  MAT_GOLD, smooth=True)
b_gtile  = Batch("正觉寺_青灰筒瓦屋面与墙帽",   COL_FRONT, MAT_GTILE, smooth=True)
b_grdg   = Batch("正觉寺_灰瓦正脊垂脊与瓦垄",   COL_FRONT, MAT_GRDG)
b_ytile  = Batch("正觉寺_明黄琉璃瓦屋面",       COL_MAIN,  MAT_YTILE, smooth=True)
b_yrdg   = Batch("正觉寺_明黄琉璃正吻与瓦垄",   COL_MAIN,  MAT_YRDG)
b_grn    = Batch("正觉寺_绿琉璃剪边饰线",       COL_FRONT, MAT_GRN_TRIM)
b_bark   = Batch("正觉寺_古银杏古松柏树干",     COL_ENV,   MAT_BARK, smooth=True)
b_gink   = Batch("正觉寺_百年金秋古银杏黄叶冠", COL_ENV,   MAT_GINKGO, smooth=False)
b_pine   = Batch("正觉寺_古松墨绿松冠",         COL_ENV,   MAT_PINE, smooth=False)
b_cyp    = Batch("正觉寺_苍柏深翠冠",           COL_ENV,   MAT_CYPRESS, smooth=False)

# ==============================================================================
# 2. REUSABLE QING TEMPLE HALL & ROOF BUILDERS
# ==============================================================================
def build_xieshan_roof(xc, yc, hx, hy, rx, z_eave, z_ridge, tile_b, rdg_b, lift=0.35, green_trim=False):
    """Build crisp Qing pitched/hip-and-gable roof with curved slope, tile ribs, ridge & twin 正吻."""
    def rz(lx, ly):
        ax, ay = abs(lx), abs(ly)
        ux = max(0.0, (ax - rx) / max(0.1, hx - rx))
        uy = ay / max(0.1, hy)
        u = min(1.0, max(ux, uy))
        z = z_eave + (z_ridge - z_eave) * ((1.0 - u) ** 1.38)
        cx = max(0.0, (ax - (hx - 2.6)) / 2.6)
        cy = max(0.0, (ay - (hy - 2.6)) / 2.6)
        return z + lift * (cx * cy) ** 1.6

    NX, NY = 18, 12
    xs = [-hx + 2.0*hx*(i/NX) for i in range(NX+1)]
    ys = [-hy + 2.0*hy*(j/NY) for j in range(NY+1)]
    tv = {}; bv = {}
    for i, lx in enumerate(xs):
        for j, ly in enumerate(ys):
            z = rz(lx, ly)
            tv[(i,j)] = tile_b.bm.verts.new((xc+lx, yc+ly, z))
            bv[(i,j)] = tile_b.bm.verts.new((xc+lx, yc+ly, z - 0.16))
    for i in range(NX):
        for j in range(NY):
            tile_b.bm.faces.new((tv[(i,j)], tv[(i+1,j)], tv[(i+1,j+1)], tv[(i,j+1)]))
            tile_b.bm.faces.new((bv[(i,j)], bv[(i,j+1)], bv[(i+1,j+1)], bv[(i+1,j)]))
    for i in range(NX):
        tile_b.bm.faces.new((bv[(i,0)], bv[(i+1,0)], tv[(i+1,0)], tv[(i,0)]))
        tile_b.bm.faces.new((bv[(i,NY)], tv[(i,NY)], tv[(i+1,NY)], bv[(i+1,NY)]))
        if green_trim:
            b_grn.line_taper(tv[(i,0)].co, tv[(i+1,0)].co, 0.10, 0.10, segs=4)
            b_grn.line_taper(tv[(i,NY)].co, tv[(i+1,NY)].co, 0.10, 0.10, segs=4)
    for j in range(NY):
        tile_b.bm.faces.new((bv[(0,j)], tv[(0,j)], tv[(0,j+1)], bv[(0,j+1)]))
        tile_b.bm.faces.new((bv[(NX,j)], bv[(NX,j+1)], tv[(NX,j+1)], tv[(NX,j)]))
        if green_trim:
            b_grn.line_taper(tv[(0,j)].co, tv[(0,j+1)].co, 0.10, 0.10, segs=4)
            b_grn.line_taper(tv[(NX,j)].co, tv[(NX,j+1)].co, 0.10, 0.10, segs=4)

    # Tile ribs along front/back slopes
    step = 0.64
    lx = -hx + 0.5
    while lx <= hx - 0.5:
        for sgny in (-1.0, 1.0):
            pts = []
            for k in range(7):
                ly = sgny * (0.1 + (hy - 0.1) * (k / 6.0))
                if abs(ly)/hy >= max(0.0, (abs(lx)-rx)/max(0.1, hx-rx)) - 0.03:
                    pts.append((xc+lx, yc+ly, rz(lx, ly) + 0.045))
            for p in range(len(pts)-1):
                rdg_b.line_taper(pts[p], pts[p+1], 0.042, 0.042, segs=4)
        lx += step

    # Main ridge + twin dragon 正吻 + 4 hip ridges
    rdg_b.box(xc-rx, xc+rx, yc-0.18, yc+0.18, z_ridge-0.06, z_ridge+0.42)
    for sx in (-1.0, 1.0):
        rdg_b.box(xc+sx*rx-0.22, xc+sx*rx+0.22, yc-0.22, yc+0.22, z_ridge+0.22, z_ridge+1.05)
        for sy in (-1.0, 1.0):
            hpts = [(xc + sx*(rx + (hx-rx)*(k/6.0)), yc + sy*(hy*(k/6.0)), rz(sx*(rx+(hx-rx)*(k/6.0)), sy*(hy*(k/6.0))) + 0.12) for k in range(7)]
            for k in range(6):
                rdg_b.line_taper(hpts[k], hpts[k+1], 0.12, 0.09, segs=5)

def build_temple_hall(yc, n_bays, bay_w, depth, plat_h, col_h, is_yellow=False, is_front_door=True, has_rear_steps=True):
    """Build an axial South-facing temple hall (山门 / 天王殿 / 三圣殿)."""
    tot_w = n_bays * bay_w
    pw = tot_w + 3.4; pd = depth + 3.2
    b_stone.box(-pw*0.5, pw*0.5, yc - pd*0.5, yc + pd*0.5, 0.0, plat_h)
    # South steps (+ North steps if pass-through hall!)
    for sgn in ((-1.0, 1.0) if has_rear_steps else (-1.0,)):
        sw = 2.6 if n_bays >= 5 else 1.8
        for k in range(5):
            ya = yc + sgn*(pd*0.5 + k*0.36); yb = yc + sgn*(pd*0.5 + (k+1)*0.36)
            b_stone.box(-sw, sw, ya, yb, 0.0, plat_h*(1.0 - k/5.0))
        for sx in (-sw-0.2, sw+0.2):
            b_stone.box(sx-0.14, sx+0.14, yc+sgn*pd*0.5, yc+sgn*(pd*0.5+1.82), 0.0, plat_h+0.08)

    xs = [-tot_w*0.5 + k*bay_w for k in range(n_bays + 1)]
    yf = yc - depth*0.5; yi = yc - depth*0.5 + 1.45; yb = yc + depth*0.5
    for x in xs:
        b_stone.box(x-0.28, x+0.28, yf-0.28, yf+0.28, plat_h, plat_h+0.12)
        b_col.cyl(x, yf, plat_h+0.10, plat_h+col_h, 0.22, 0.20, segs=10)
        b_col.cyl(x, yb, plat_h, plat_h+col_h, 0.22, 0.20, segs=10)
    # Red enclosure gable & rear walls
    b_rwall.box(xs[0]-0.22, xs[0]+0.22, yi, yb, plat_h, plat_h+col_h+0.2)
    b_rwall.box(xs[-1]-0.22, xs[-1]+0.22, yi, yb, plat_h, plat_h+col_h+0.2)
    b_rwall.box(xs[0], xs[-1], yb-0.24, yb+0.24, plat_h, plat_h+col_h+0.2)
    # Front doors & lattice windows
    for k in range(n_bays):
        xa, xb = xs[k]+0.16, xs[k+1]-0.16
        is_c = (k == n_bays // 2) or (n_bays >= 5 and abs(k - n_bays//2) <= 1 and is_yellow)
        zb = plat_h if (is_c and is_front_door) else (plat_h + 1.15)
        if zb > plat_h:
            b_rwall.box(xa, xb, yi-0.18, yi+0.18, plat_h, zb)
        b_door.box(xa, xb, yi-0.12, yi+0.12, plat_h+col_h-0.48, plat_h+col_h+0.18)
        b_paper.box(xa+0.08, xb-0.08, yi+0.02, yi+0.05, zb+0.08, plat_h+col_h-0.50)
        for m in range(5):
            xm = xa + (xb - xa)*(m/4.0)
            b_door.box(xm-0.045, xm+0.045, yi-0.08, yi+0.08, zb, plat_h+col_h-0.48)
    # Xuanzi painted architrave + dougong band
    b_xzg.box(xs[0]-0.2, xs[-1]+0.2, yf-0.2, yb+0.2, plat_h+col_h-0.50, plat_h+col_h)
    b_xzb.box(xs[0]-0.4, xs[-1]+0.4, yf-0.42, yb+0.42, plat_h+col_h, plat_h+col_h+0.48)
    # Roof
    tb = b_ytile if is_yellow else b_gtile
    rb = b_yrdg  if is_yellow else b_grdg
    ze = plat_h + col_h + 0.42
    rise = 4.25 if is_yellow else (3.35 if n_bays >= 5 else 2.55)
    build_xieshan_roof(0.0, yc, tot_w*0.5 + 1.9, depth*0.5 + 1.9, tot_w*0.30, ze, ze + rise, tb, rb, lift=0.42, green_trim=(not is_yellow))

# ==============================================================================
# 3. BUILD THE 4-COURTYARD AXIAL TEMPLE COMPLEX (Y from -56 to +58!)
# ==============================================================================
CX0, CX1 = -33.0, 33.0
CY0, CY1 = -58.0, 58.0

# Bounded blue-brick plinth + outer stone curb + central cut-stone road
b_pave.box(CX0, CX1, CY0, CY1, -0.52, -0.01)
b_stone.box(CX0-0.4, CX1+0.4, CY0-0.4, CY0, -0.55, 0.04)
b_stone.box(CX0-0.4, CX1+0.4, CY1, CY1+0.4, -0.55, 0.04)
b_stone.box(CX0-0.4, CX0, CY0, CY1, -0.55, 0.04)
b_stone.box(CX1, CX1+0.4, CY0, CY1, -0.55, 0.04)
b_road.box(-2.8, 2.8, CY0, 42.0, -0.01, 0.035)

# 1) MOUNTAIN GATE (山门, Y = -48.0, 3 bays, arched stone portal + plaque 「寺覺正建敕」!)
SY = -48.0
b_stone.box(-7.8, 7.8, SY-3.8, SY+3.8, 0.0, 0.72)
for k in range(3):
    b_stone.box(-2.2, 2.2, SY-3.8-(k+1)*0.36, SY-3.8-k*0.36, 0.0, 0.72*(1.0 - k/3.0))
# Solid red-masonry Mountain Gate body with 3 arched temple doorways (central tall arch!)
b_rwall.box(-6.6, -1.5, SY-2.4, SY+2.4, 0.72, 5.15)
b_rwall.box( 1.5,  6.6, SY-2.4, SY+2.4, 0.72, 5.15)
b_rwall.box(-1.5,  1.5, SY-2.4, SY+2.4, 3.85, 5.15)
b_door.box(-1.45, 1.45, SY-0.15, SY+0.15, 0.72, 3.85)
b_xzg.box(-6.8, 6.8, SY-2.6, SY+2.6, 4.75, 5.15)
b_xzb.box(-7.0, 7.0, SY-2.85, SY+2.85, 5.15, 5.58)
build_xieshan_roof(0.0, SY, 8.2, 4.3, 4.2, 5.50, 8.25, b_gtile, b_grdg, lift=0.35, green_trim=True)

# Imperial Mountain Gate Plaque 「寺覺正建敕」 mounted cleanly above central doorway!
def build_gate_plaque():
    pw, ph, pd = 2.45, 0.90, 0.10
    py = SY - 2.52
    pz = 4.42
    rot_m = Matrix.Translation((0.0, py, pz)) @ Matrix.Rotation(math.radians(-6.0), 4, 'X')
    bm_f = bmesh.new()
    bmesh.ops.create_cube(bm_f, size=1.0, matrix=rot_m @ Matrix.Diagonal((pw+0.14, pd, ph+0.14, 1.0)))
    mf = bpy.data.meshes.new("山门_匾额赤金框"); bm_f.to_mesh(mf); bm_f.free()
    of = bpy.data.objects.new("山门_匾额赤金框", mf); COL_FRONT.objects.link(of); of.data.materials.append(MAT_GOLD)
    bm_p = bmesh.new(); uv_l = bm_p.loops.layers.uv.verify()
    yf = -pd*0.5 - 0.015
    corners = [(-pw*0.5, yf, -ph*0.5, 0, 0), (pw*0.5, yf, -ph*0.5, 1, 0), (pw*0.5, yf, ph*0.5, 1, 1), (-pw*0.5, yf, ph*0.5, 0, 1)]
    vs = [bm_p.verts.new(rot_m @ Vector((x,y,z))) for (x,y,z,_,_) in corners]
    f = bm_p.faces.new(vs)
    for lp, (_,_,_,u,v) in zip(f.loops, corners): lp[uv_l].uv = (u,v)
    mp = bpy.data.meshes.new("御书_敕建正觉寺匾面"); bm_p.to_mesh(mp); bm_p.free()
    op = bpy.data.objects.new("御书_敕建正觉寺匾面", mp); COL_FRONT.objects.link(op); op.data.materials.append(MAT_PLAQUE)

build_gate_plaque()

# 2) SYMMETRIC BELL & DRUM TOWERS (钟鼓楼, X = ±17.5, Y = -36.5, 2-story square towers!)
for xc in (-17.5, 17.5):
    yc = -36.5
    b_stone.box(xc-3.8, xc+3.8, yc-3.8, yc+3.8, 0.0, 0.72)
    b_rwall.box(xc-3.1, xc+3.1, yc-3.1, yc+3.1, 0.72, 4.45)  # 1F masonry base
    b_xzg.box(xc-3.3, xc+3.3, yc-3.3, yc+3.3, 4.15, 4.55)
    build_xieshan_roof(xc, yc, 4.4, 4.4, 1.2, 4.55, 5.85, b_gtile, b_grdg, lift=0.25, green_trim=True)
    # 2F open belfry timber story + top roof
    for sx in (-2.2, 2.2):
        for sy in (-2.2, 2.2):
            b_col.cyl(xc+sx, yc+sy, 5.4, 8.2, 0.18, 0.16, segs=8)
    b_door.box(xc-2.0, xc+2.0, yc-2.0, yc+2.0, 5.4, 7.9)
    b_xzb.box(xc-2.5, xc+2.5, yc-2.5, yc+2.5, 8.0, 8.45)
    build_xieshan_roof(xc, yc, 3.8, 3.8, 1.0, 8.38, 10.65, b_gtile, b_grdg, lift=0.35, green_trim=True)

# 3) HALL OF HEAVENLY KINGS (天王殿, Y = -25.0, 5 bays, single-eave gray-tile green-trimmed xieshan!)
build_temple_hall(yc=-25.0, n_bays=5, bay_w=3.80, depth=10.6, plat_h=0.92, col_h=4.25, is_yellow=False, is_front_door=True, has_rear_steps=True)

# 4) HALL OF THREE SAGES / MAIN BUDDHA HALL (三圣殿, Y = -2.0, 5 wide bays, BRIGHT YELLOW GLAZED TILE!)
build_temple_hall(yc=-2.0, n_bays=5, bay_w=4.45, depth=13.2, plat_h=1.28, col_h=5.05, is_yellow=True, is_front_door=True, has_rear_steps=True)
# Ceremonial incense burner in front of Sansheng Hall
b_stone.cyl(0.0, -13.2, 0.0, 0.65, 1.05, 0.95, segs=8)
b_gold.cyl(0.0, -13.2, 0.65, 2.35, 0.65, 0.78, segs=12)
b_gold.cyl(0.0, -13.2, 2.35, 2.95, 0.72, 0.15, segs=12)

# East & West 3-Bay Side Halls flanking Sansheng Courtyard (东西配殿, X = ±21.5, Y = -12.5)
for xc, sgn in [(-21.5, +1.0), (21.5, -1.0)]:
    yc = -12.5; ph = 0.72; ch = 3.55
    b_stone.box(xc-4.4, xc+4.4, yc-7.6, yc+7.6, 0.0, ph)
    bys = [yc + dy for dy in (-6.0, -2.0, 2.0, 6.0)]
    xf = xc + sgn*3.2; xi = xc + sgn*1.9; xb = xc - sgn*3.2
    for by in bys:
        b_col.cyl(xf, by, ph, ph+ch, 0.17, 0.15, segs=8)
        b_col.cyl(xb, by, ph, ph+ch, 0.17, 0.15, segs=8)
    b_rwall.box(min(xi,xb), max(xi,xb), bys[0]-0.18, bys[0]+0.18, ph, ph+ch+0.15)
    b_rwall.box(min(xi,xb), max(xi,xb), bys[-1]-0.18, bys[-1]+0.18, ph, ph+ch+0.15)
    b_rwall.box(xb-0.2, xb+0.2, bys[0], bys[-1], ph, ph+ch+0.15)
    for k in range(3):
        ya, yb = bys[k]+0.14, bys[k+1]-0.14
        b_door.box(xi-0.08, xi+0.08, ya, yb, ph, ph+ch)
        b_paper.box(xi-sgn*0.02, xi-sgn*0.04, ya+0.08, yb-0.08, ph+0.95, ph+ch-0.45)
    b_xzg.box(xf-0.16, xf+0.16, bys[0]-0.2, bys[-1]+0.2, ph+ch-0.42, ph+ch+0.15)
    pts = [(xc + (-1.0+2.0*k/10.0)*4.6, ph+ch+0.12 + 2.35*((1.0 - abs(-1.0+2.0*k/10.0))**1.28)) for k in range(11)]
    pts.append((xc+4.6, ph+ch)); pts.append((xc-4.6, ph+ch))
    b_gtile.quad_prism_y(pts, yc - 7.6, yc + 7.6)
    b_grdg.box(xc-0.16, xc+0.16, yc-7.3, yc+7.3, ph+ch+2.42, ph+ch+2.74)

# 5) ICONIC OCTAGONAL DOUBLE-EAVE MANJUSHRI PAVILION (文殊亭, Y = +21.5, YELLOW GLAZED DOUBLE-EAVE OCTAGON!)
MX, MY = 0.0, 21.5
M_P = 1.18; M_R = 7.40; M_RC = 5.85; ROT_O = math.pi / 8.0
b_stone.cyl(MX, MY, 0.0, M_P, M_R + 0.25, M_R + 0.12, segs=8, rot_z=ROT_O)
for sgn in (-1.0, 1.0):
    for k in range(5):
        ya = MY + sgn*(M_R*math.cos(ROT_O) + k*0.36); yb = MY + sgn*(M_R*math.cos(ROT_O) + (k+1)*0.36)
        b_stone.box(-2.1, 2.1, ya, yb, 0.0, M_P*(1.0 - k/5.0))
# Red octagonal drum core + 8 crimson outer columns + upper octagon
b_rwall.cyl(MX, MY, M_P, 11.2, M_RC - 1.35, M_RC - 1.35, segs=8, rot_z=ROT_O)
for k in range(8):
    ang = ROT_O + k*(math.pi/4.0)
    b_col.cyl(MX + M_RC*math.cos(ang), MY + M_RC*math.sin(ang), M_P, 6.25, 0.25, 0.23, segs=10)
    b_col.cyl(MX + (M_RC-1.15)*math.cos(ang), MY + (M_RC-1.15)*math.sin(ang), 7.6, 10.65, 0.20, 0.18, segs=8)
b_xzg.cyl(MX, MY, 5.75, 6.25, M_RC+0.15, M_RC+0.15, segs=8, rot_z=ROT_O)
b_xzb.cyl(MX, MY, 6.25, 6.72, M_RC+0.35, M_RC+0.35, segs=8, rot_z=ROT_O)
b_xzg.cyl(MX, MY, 10.25, 10.68, M_RC-1.0, M_RC-1.0, segs=8, rot_z=ROT_O)
b_xzb.cyl(MX, MY, 10.68, 11.15, M_RC-0.8, M_RC-0.8, segs=8, rot_z=ROT_O)

def build_wenshu_oct_roof(r_in, r_out, z_in, z_out, lift=0.52):
    NR, NS = 9, 5
    for f in range(8):
        a0 = ROT_O + f*(math.pi/4.0); a1 = a0 + (math.pi/4.0)
        pi0 = Vector((r_in*math.cos(a0), r_in*math.sin(a0))); pi1 = Vector((r_in*math.cos(a1), r_in*math.sin(a1)))
        po0 = Vector((r_out*math.cos(a0), r_out*math.sin(a0))); po1 = Vector((r_out*math.cos(a1), r_out*math.sin(a1)))
        tv, bv = [], []
        for ir in range(NR+1):
            tr = ir/NR; z_b = z_in + (z_out - z_in)*(tr**0.72)
            rt, rb = [], []
            for iseg in range(NS+1):
                ts = iseg/NS; xy = pi0.lerp(pi1, ts).lerp(po0.lerp(po1, ts), tr)
                zc = z_b + lift*(tr**2.3)*(abs(ts-0.5)*2.0)**2.2
                rt.append(b_ytile.bm.verts.new((MX+xy.x, MY+xy.y, zc)))
                rb.append(b_ytile.bm.verts.new((MX+xy.x, MY+xy.y, zc-0.16)))
            tv.append(rt); bv.append(rb)
        for ir in range(NR):
            for iseg in range(NS):
                b_ytile.bm.faces.new((tv[ir][iseg], tv[ir+1][iseg], tv[ir+1][iseg+1], tv[ir][iseg+1]))
                b_ytile.bm.faces.new((bv[ir][iseg], bv[ir][iseg+1], bv[ir+1][iseg+1], bv[ir+1][iseg]))
        for ir in range(NR):
            b_yrdg.line_taper(tv[ir][0].co + Vector((0,0,0.10)), tv[ir+1][0].co + Vector((0,0,0.10)), 0.12, 0.09, segs=5)
            for iseg in range(1, NS):
                b_yrdg.line_taper(tv[ir][iseg].co + Vector((0,0,0.035)), tv[ir+1][iseg].co + Vector((0,0,0.035)), 0.038, 0.038, segs=4)
        tip = tv[NR][0].co
        b_yrdg.cyl(tip.x, tip.y, tip.z+0.08, tip.z+0.44, 0.065, 0.03, segs=5)

build_wenshu_oct_roof(4.3, 7.95, 8.20, 6.55, lift=0.45)
build_wenshu_oct_roof(0.2, 6.25, 15.65, 11.00, lift=0.58)
b_gold.cyl(MX, MY, 15.55, 17.10, 0.34, 0.05, segs=12)
b_gold.sphere(MX, MY, 16.05, 0.42, 0.42, 0.35, sub=2)

# 6) TWO-STORY 7-BAY REAR HALL "ZUISHANG LOU" (最上楼, Y = +45.0, 7 bays wide, 2 stories!)
ZY = 45.0
z_w = 27.6; z_d = 10.6; z_ph = 0.96
b_stone.box(-z_w*0.5-1.5, z_w*0.5+1.5, ZY-z_d*0.5-1.4, ZY+z_d*0.5+1.4, 0.0, z_ph)
for k in range(4):
    b_stone.box(-2.4, 2.4, ZY-z_d*0.5-1.4-(k+1)*0.36, ZY-z_d*0.5-1.4-k*0.36, 0.0, z_ph*(1.0-k/4.0))
zxs = [-z_w*0.5 + k*(z_w/7.0) for k in range(8)]
for story, (z0, z1) in enumerate([(z_ph, z_ph+3.85), (z_ph+3.85, z_ph+7.35)]):
    for x in zxs:
        b_col.cyl(x, ZY-z_d*0.5, z0, z1, 0.20, 0.18, segs=8)
        b_col.cyl(x, ZY+z_d*0.5, z0, z1, 0.20, 0.18, segs=8)
    b_rwall.box(zxs[0]-0.2, zxs[0]+0.2, ZY-z_d*0.5, ZY+z_d*0.5, z0, z1)
    b_rwall.box(zxs[-1]-0.2, zxs[-1]+0.2, ZY-z_d*0.5, ZY+z_d*0.5, z0, z1)
    b_rwall.box(zxs[0], zxs[-1], ZY+z_d*0.5-0.22, ZY+z_d*0.5+0.22, z0, z1)
    for k in range(7):
        xa, xb = zxs[k]+0.16, zxs[k+1]-0.16
        b_door.box(xa, xb, ZY-z_d*0.5+1.1, ZY-z_d*0.5+1.26, z0, z1)
        b_paper.box(xa+0.08, xb-0.08, ZY-z_d*0.5+1.26, ZY-z_d*0.5+1.30, z0+0.95, z1-0.45)
    b_xzg.box(zxs[0]-0.2, zxs[-1]+0.2, ZY-z_d*0.5-0.2, ZY+z_d*0.5+0.2, z1-0.42, z1+0.12)
# Lower waist eave & upper main gray-tile green-trimmed roof on Zuishang Lou!
build_xieshan_roof(0.0, ZY, z_w*0.5+1.8, z_d*0.5+1.8, z_w*0.34, z_ph+7.45, z_ph+10.85, b_gtile, b_grdg, lift=0.38, green_trim=True)

# 7) FOUR-SIDED IMPERIAL CRIMSON TEMPLE WALLS WITH GRAY-TILE CAPS + INNER COURTYARD SCREEN WALLS
WH = 3.75
def add_twall_x(x0, x1, yc):
    b_stone.box(x0, x1, yc-0.38, yc+0.38, 0.0, 0.60)
    b_rwall.box(x0, x1, yc-0.30, yc+0.30, 0.60, WH)
    b_gtile.quad_prism_x([(yc-0.56, WH),(yc+0.56, WH),(yc+0.12, WH+0.52),(yc-0.12, WH+0.52)], x0-0.1, x1+0.1)
    b_grdg.box(x0-0.12, x1+0.12, yc-0.12, yc+0.12, WH+0.48, WH+0.64)

def add_twall_y(xc, y0, y1):
    b_stone.box(xc-0.38, xc+0.38, y0, y1, 0.0, 0.60)
    b_rwall.box(xc-0.30, xc+0.30, y0, y1, 0.60, WH)
    b_gtile.quad_prism_y([(xc-0.56, WH),(xc+0.56, WH),(xc+0.12, WH+0.52),(xc-0.12, WH+0.52)], y0-0.1, y1+0.1)
    b_grdg.box(xc-0.12, xc+0.12, y0-0.12, y1+0.12, WH+0.48, WH+0.64)

add_twall_x(-29.5, -7.2, SY)
add_twall_x(  7.2, 29.5, SY)
add_twall_y(-29.5, SY, 54.0)
add_twall_y( 29.5, SY, 54.0)
add_twall_x(-29.5, 29.5, 54.0)
# Subtle inner transverse courtyard walls tying 天王殿 & 三圣殿 into sacred enclosures
add_twall_x(-29.5, -10.5, -25.0); add_twall_x(10.5, 29.5, -25.0)
add_twall_x(-29.5, -12.2,  -2.0); add_twall_x(12.2, 29.5,  -2.0)

# 8) FAMOUS SURVIVING CENTURIES-OLD GOLDEN AUTUMN GINKGO TREES (百年金秋古银杏!) & ANCIENT CYPRESSES/PINES!
rng = random.Random(177301)
def add_ginkgo(x, y, sc=1.0):
    b_stone.cyl(x, y, 0.0, 0.40, 1.45, 1.38, segs=10)
    b_bark.line_taper((x, y, -0.05), (x, y, 3.8*sc), 0.36*sc, 0.24*sc, segs=7)
    b_bark.line_taper((x, y, 3.6*sc), (x, y, 7.6*sc), 0.24*sc, 0.10*sc, segs=6)
    for k in range(6):
        ang = 2.0*math.pi*k/6.0 + rng.uniform(-0.3,0.3)
        r = (2.2 if k%2==0 else 1.5)*sc
        z = (5.0 + 0.95*k)*sc
        b_gink.organic_pad(x + math.cos(ang)*r, y + math.sin(ang)*r, z, 2.3*sc, 2.2*sc, 1.45*sc, rng, sub=2)
    b_gink.organic_pad(x, y, 9.2*sc, 2.4*sc, 2.3*sc, 1.65*sc, rng, sub=2)

def add_pine(x, y, sc=1.0):
    lx, ly = rng.uniform(-0.35,0.35)*sc, rng.uniform(-0.35,0.35)*sc
    p0 = (x, y, -0.08); p1 = (x+lx*0.4, y+ly*0.4, 2.5*sc); p2 = (x+lx*0.9, y+ly*0.8, 5.2*sc); p3 = (x+lx*0.6, y+ly*0.6, 7.2*sc)
    b_bark.line_taper(p0, p1, 0.30*sc, 0.22*sc, segs=6)
    b_bark.line_taper(p1, p2, 0.22*sc, 0.15*sc, segs=6)
    b_bark.line_taper(p2, p3, 0.15*sc, 0.07*sc, segs=5)
    for k in range(4):
        ang = 2.0*math.pi*k/4.0 + rng.uniform(-0.35,0.35)
        bx = p2[0] + math.cos(ang)*2.1*sc; by = p2[1] + math.sin(ang)*2.1*sc; bz = (4.5+0.62*k)*sc
        b_bark.line_taper((p2[0], p2[1], bz-0.5*sc), (bx, by, bz), 0.09*sc, 0.04*sc, segs=5)
        b_pine.organic_pad(bx, by, bz+0.2*sc, 2.0*sc, 1.9*sc, 0.60*sc, rng, sub=2)
    b_pine.organic_pad(p3[0], p3[1], p3[2]+0.3*sc, 2.1*sc, 1.95*sc, 0.65*sc, rng, sub=2)

def add_cypress(x, y, sc=1.0):
    b_bark.line_taper((x, y, -0.08), (x, y, 3.0*sc), 0.22*sc, 0.12*sc, segs=6)
    for k in range(5):
        t = k/4.0; r = (1.9 - 1.2*t)*sc; z = (2.8 + 1.25*k)*sc
        b_cyp.organic_pad(x, y, z, r, r, 1.0*sc, rng, sub=1)

# 4 Iconic Golden Autumn Ancient Ginkgos flanking 文殊亭 & 天王殿 (exact signature的正觉寺秋色!)
for gx, gy, gs in [(-16.5, 22.0, 1.22), (16.5, 22.0, 1.18), (-13.5, -14.0, 1.08), (13.5, -14.0, 1.10)]:
    add_ginkgo(gx, gy, gs)
# Sacred ancient cypresses & pines framing the 4 courtyards & rear corners
for cx, cy, cs in [(-11.0, -37.0, 1.05), (11.0, -37.0, 1.05), (-22.0, 34.0, 1.18), (22.0, 34.0, 1.16)]:
    add_cypress(cx, cy, cs)
for px, py, ps in [(-23.5, 50.0, 1.22), (23.5, 50.0, 1.20), (-22.5, -53.5, 1.08), (22.5, -53.5, 1.10)]:
    add_pine(px, py, ps)

for b in (b_stone, b_pave, b_road, b_rwall, b_brick, b_col, b_door, b_paper, b_xzg, b_xzb,
          b_gold, b_gtile, b_grdg, b_ytile, b_yrdg, b_grn, b_bark, b_gink, b_pine, b_cyp):
    b.finalize()

# ==============================================================================
# 4. HERO DISTANT CONTEXT (EXCLUDED FROM GLB!) & GOLDEN AUTUMN SKY
# ==============================================================================
MAT_HERO_GND  = solid_mat("远景绮春园大地",   (0.105, 0.118, 0.072), rough=0.95)
MAT_HERO_HILL = solid_mat("远景西山黛青远岫", (0.082, 0.102, 0.115), rough=0.94)
b_hg = Batch("远景大地", COL_HERO, MAT_HERO_GND)
b_hg.box(-480.0, 480.0, -480.0, 480.0, -0.72, -0.53)
b_hg.finalize()

b_hh = Batch("远景西山丘陵", COL_HERO, MAT_HERO_HILL, smooth=True)
grid = []
for ix in range(17):
    tx = -1.0 + 2.0*(ix/16.0); row = []
    for iy in range(13):
        ty = iy/12.0; hx = tx*360.0; hy = 100.0 + ty*240.0
        h = -0.53 + (math.sin(ty*math.pi)**1.8)*(22.0 + 11.0*math.cos(tx*2.3+0.5) + 6.0*math.sin(tx*5.1))
        row.append(b_hh.bm.verts.new((hx, hy, h)))
    grid.append(row)
for ix in range(16):
    for iy in range(12):
        b_hh.bm.faces.new((grid[ix][iy], grid[ix+1][iy], grid[ix+1][iy+1], grid[ix][iy+1]))
b_hh.finalize()

world = bpy.data.worlds.new("绮春园金秋晴空")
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
# 5. CAMERAS, SAVE BLEND, EXPORT FULL-ENV GLB & RENDER 4 OPTIX VIEWS
# ==============================================================================
def set_cam(name, loc, target, ctype='PERSP', lens=35.0, ortho_scale=116.0):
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

# Sweeping Southwest elevated Hero framing all 4 axial courtyards: 山门 -> 钟鼓楼/天王殿 -> 黄瓦三圣殿 -> 八角重檐文殊亭 -> 最上楼 + 金秋古银杏!
cam_hero    = set_cam("Cam_Hero_正觉寺全院落", (-62.0, -96.0, 42.0), (0.0,  0.0, 5.5), 'PERSP', lens=36.0)
cam_front   = set_cam("Cam_正南立面",          (0.0,  -150.0,  9.5), (0.0,  0.0, 9.5), 'ORTHO', ortho_scale=84.0)
cam_side    = set_cam("Cam_正东侧面",          (150.0,   0.0,  9.5), (0.0,  0.0, 9.5), 'ORTHO', ortho_scale=124.0)
cam_oblique = set_cam("Cam_西南斜俯视",        (-82.0, -88.0, 72.0), (0.0,  0.0, 5.0), 'ORTHO', ortho_scale=128.0)

blend_out = os.path.join(HERE, "正觉寺_全环境_v01.blend")
bpy.ops.wm.save_as_mainfile(filepath=blend_out)
print("Saved Zhengjue Temple v0.1 blend:", blend_out)

bpy.ops.object.select_all(action='DESELECT')
total_tris = 0
for cname in [COL_FRONT.name, COL_MAIN.name, COL_REAR.name, COL_ENV.name]:
    c = bpy.data.collections[cname]
    for o in c.objects:
        if o.type == 'MESH':
            o.select_set(True)
            total_tris += sum(len(p.vertices) - 2 for p in o.data.polygons)

glb_out = os.path.join(HERE, "zhengjuesi.glb")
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

raw_dir = os.environ.get("ZJS_V01_RAW", os.path.join(HERE, "renders_raw"))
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
print("Rendered Zhengjue Temple v0.1 hero.png (2940x1912)")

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
    print(f"Rendered Zhengjue Temple v0.1 {name}.png (1920x1200)")
print("ZHENGJUE TEMPLE V01 COMPLETE!")
