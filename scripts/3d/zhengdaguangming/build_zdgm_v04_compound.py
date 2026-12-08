"""
圆明园「正大光明」v0.4 前朝全院落一体化精模与 GLB 导出脚本（响应牵头人全环境新标准）
Non-destructively loads zhengdaguangming/detail-v03/正大光明殿_精模_v03.blend (4.99 MB main hall)
and adds collection `07b 正大光明前朝院落环境 · 纳入GLB` (EXPORTED INTO zhengdaguangming.glb!):
- Bounded imperial forecourt blue-brick paving plinth (72 m x 75 m, Z in [-0.55, 0.0], carved marble curb)
- Central cut-stone ceremonial road (中轴青石御道) & East-West cross walkways
- East & West Side Halls (东西配殿, 5 bays each, crimson columns, blue-green beams, dark lattice doors, gray-tile roll-top roofs)
- Southern Imperial Gate 「出入贤良门」 (圆明园二宫门, 5 bays with 3 central palace doorways, gray-tile hip-and-gable roof)
- Three-sided Qing imperial crimson courtyard enclosure walls (朱红宫墙 + 汉白玉石碱座 + 青灰筒瓦墙帽)
- Four sculpted ancient Beijing courtyard pines in white-marble planters + subtle flanking rear pines (all Z >= -0.45 clamped!)

Outputs under zhengdaguangming/scene-v04/:
- 正大光明_全院落_v04.blend
- zhengdaguangming.glb (uncompressed, Y-up, metric, full walkable front court, target <= 8.0 MB)
- renders/zhengdaguangming-{hero,front,side,oblique}.webp

License: MIT (script) / CC BY-SA 4.0 (assets & renders).
"""

import os
import math
import random
import bpy
import bmesh
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))

scene = bpy.context.scene
scene.name = "正大光明 · 前朝全院落精模 v0.4"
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
    if name in bpy.data.collections:
        col = bpy.data.collections[name]
        for o in list(col.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        return col
    col = bpy.data.collections.new(name)
    scene.collection.children.link(col)
    return col

COL_ENV = make_col("07b 正大光明前朝院落环境 · 纳入GLB")

# Reuse existing verified v0.3 main hall materials for 100% cohesive look!
MAT_MARBLE  = bpy.data.materials["房山汉白玉_须弥座"]
MAT_TILE    = bpy.data.materials["官式青灰筒瓦"]
MAT_RIDGE   = bpy.data.materials["屋脊正吻戗脊灰瓦"]
MAT_CRIMSON = bpy.data.materials["正殿朱红漆柱木构"]
MAT_JUJUBE  = bpy.data.materials["隔扇深枣红木棂"]
MAT_DG_G    = bpy.data.materials["斗栱石绿彩饰"]
MAT_DG_B    = bpy.data.materials["斗栱石青彩饰"]
MAT_GOLD    = bpy.data.materials["正殿贴金沥粉"]
MAT_BRICK   = bpy.data.materials["干摆磨砖灰墙"]
MAT_PAPER   = bpy.data.materials["糊窗高丽素纸"]

def solid_mat(name, color, rough=0.88):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    return m

MAT_RED_WALL = solid_mat("宫廷朱红粉墙",   (0.185, 0.022, 0.015), rough=0.82)
MAT_PAVE     = solid_mat("前朝青砖墁地",   (0.095, 0.100, 0.106), rough=0.90)
MAT_ROAD     = solid_mat("前朝青石御道",   (0.24, 0.23, 0.21),    rough=0.78)
MAT_BARK     = solid_mat("庭院古松树干",   (0.11, 0.075, 0.050),  rough=0.92)
MAT_PINE     = solid_mat("庭院墨绿松冠",   (0.032, 0.068, 0.034), rough=0.88)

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

b_pave  = Batch("院落_青砖墁地基底",         COL_ENV, MAT_PAVE)
b_road  = Batch("院落_中轴青石御道与甬路",   COL_ENV, MAT_ROAD)
b_stone = Batch("院落_配殿宫门石台基与墙基", COL_ENV, MAT_MARBLE)
b_rwall = Batch("院落_三面朱红宫墙",         COL_ENV, MAT_RED_WALL)
b_brick = Batch("院落_配殿宫门磨砖山墙",     COL_ENV, MAT_BRICK)
b_col   = Batch("院落_配殿与宫门朱红柱",     COL_ENV, MAT_CRIMSON, smooth=True)
b_beam  = Batch("院落_配殿与宫门青绿额枋",   COL_ENV, MAT_DG_G)
b_blue  = Batch("院落_配殿与宫门石青斗栱带", COL_ENV, MAT_DG_B)
b_door  = Batch("院落_配殿与宫门枣红隔扇",   COL_ENV, MAT_JUJUBE)
b_paper = Batch("院落_配殿糊窗素纸",         COL_ENV, MAT_PAPER)
b_gold  = Batch("院落_宫门贴金门钉与匾框",   COL_ENV, MAT_GOLD)
b_tile  = Batch("院落_配殿宫门墙帽青灰瓦",   COL_ENV, MAT_TILE)
b_ridge = Batch("院落_配殿与宫门屋脊",       COL_ENV, MAT_RIDGE)
b_bark  = Batch("院落_古松苍劲树干",         COL_ENV, MAT_BARK, smooth=True)
b_pine  = Batch("院落_古松云片松针冠",       COL_ENV, MAT_PINE, smooth=False)

# ==============================================================================
# 1. BOUNDED DIORAMA COURTYARD PAVING PLINTH (72 m x 74 m, ZERO FLOATING VOID!)
# ==============================================================================
CX0, CX1 = -36.0, 36.0
CY0, CY1 = -56.0, 17.5
b_pave.box(CX0, CX1, CY0, CY1, -0.52, -0.01)
# Carved white-marble outer diorama curb
b_stone.box(CX0-0.4, CX1+0.4, CY0-0.4, CY0, -0.55, 0.04)
b_stone.box(CX0-0.4, CX1+0.4, CY1, CY1+0.4, -0.55, 0.04)
b_stone.box(CX0-0.4, CX0, CY0, CY1, -0.55, 0.04)
b_stone.box(CX1, CX1+0.4, CY0, CY1, -0.55, 0.04)

# Central Ceremonial Cut-Stone Road (中轴青石御道) connecting 出入贤良门 -> Moon Terrace Danbi stairs
b_road.box(-3.2, 3.2, CY0, -21.2, -0.01, 0.035)
# Flanking east/west stair approach walks & East-West cross walk between Side Halls
b_road.box(-9.0, -6.2, -29.0, -21.2, -0.01, 0.03)
b_road.box( 6.2,  9.0, -29.0, -21.2, -0.01, 0.03)
b_road.box(-22.0, 22.0, -30.0, -26.8, -0.01, 0.03)

# ==============================================================================
# 2. EAST & WEST SIDE HALLS (东西配殿, 5 bays each, X = ±27.2 m, Y centered at -28.4 m)
# ==============================================================================
def build_side_hall(xc, face_sgn):
    yc = -28.4
    ph = 0.86; ch = 3.90
    pw = 10.4; pl = 21.8
    # White-marble platform + front steps facing central court
    b_stone.box(xc - pw*0.5, xc + pw*0.5, yc - pl*0.5, yc + pl*0.5, 0.0, ph)
    sx = xc + face_sgn * (pw*0.5)
    for k in range(4):
        b_stone.box(sx + face_sgn*(k*0.36), sx + face_sgn*((k+1)*0.36), yc - 2.3, yc + 2.3, 0.0, ph*(1.0 - k/4.0))
    # 6 x 2 crimson columns (front verandah facing courtyard)
    bys = [yc + dy for dy in (-9.2, -5.6, -2.0, 2.0, 5.6, 9.2)]
    xf = xc + face_sgn * 4.05
    xi = xc + face_sgn * 2.45
    xb = xc - face_sgn * 4.05
    for by in bys:
        b_stone.box(xf-0.28, xf+0.28, by-0.28, by+0.28, ph, ph+0.12)
        b_col.cyl(xf, by, ph+0.10, ph+ch, 0.19, 0.17, segs=12)
        b_col.cyl(xb, by, ph, ph+ch, 0.19, 0.17, segs=12)
    # Brick rear & gable enclosure walls
    b_brick.box(min(xi, xb), max(xi, xb), bys[0]-0.2, bys[0]+0.2, ph, ph+ch+0.15)
    b_brick.box(min(xi, xb), max(xi, xb), bys[-1]-0.2, bys[-1]+0.2, ph, ph+ch+0.15)
    b_brick.box(xb-0.22, xb+0.22, bys[0], bys[-1], ph, ph+ch+0.15)
    # Front inner wall: center bay lattice doors, side bays brick sill + lattice windows
    for k in range(5):
        ya, yb = bys[k] + 0.18, bys[k+1] - 0.18
        is_c = (k == 2)
        zb = ph if is_c else (ph + 1.05)
        if not is_c:
            b_brick.box(xi-0.18, xi+0.18, ya, yb, ph, zb)
        b_door.box(xi-0.12, xi+0.12, ya, yb, ph+ch-0.45, ph+ch+0.15)
        b_paper.box(xi-face_sgn*0.02, xi-face_sgn*0.04, ya+0.08, yb-0.08, zb+0.08, ph+ch-0.48)
        for m in range(5):
            ym = ya + (yb - ya) * (m / 4.0)
            b_door.box(xi-0.08, xi+0.08, ym-0.04, ym+0.04, zb, ph+ch-0.45)
        b_door.box(xi-0.08, xi+0.08, ya, yb, ph+ch-0.95, ph+ch-0.86)
        b_door.box(xi-0.08, xi+0.08, ya, yb, zb, zb+0.08)
    # Front painted architrave + dougong frieze
    b_beam.box(xf-0.18, xf+0.18, bys[0]-0.2, bys[-1]+0.2, ph+ch-0.46, ph+ch)
    b_blue.box(xf-0.36, xf+0.36, bys[0]-0.3, bys[-1]+0.3, ph+ch, ph+ch+0.42)
    # Roll-top gray-tile flush-gable roof (卷棚硬山灰瓦顶)
    ze = ph + ch + 0.32; hr = 5.45; rise = 2.60
    pts = []
    for k in range(13):
        u = -1.0 + 2.0 * (k / 12.0)
        pts.append((xc + u*hr, ze + rise * (math.cos(u * math.pi * 0.5) ** 1.35)))
    pts.append((xc + hr, ze - 0.18)); pts.append((xc - hr, ze - 0.18))
    b_tile.quad_prism_y(pts, yc - 10.15, yc + 10.15)
    # Crisp gray-tile rib lines (瓦垄) along roll-top side-hall roof
    for iy in range(-18, 19):
        ry = yc + iy * 0.52
        b_ridge.quad_prism_y([(px, pz + 0.045) for (px, pz) in pts[:13]] + [(xc+hr, ze-0.06), (xc-hr, ze-0.06)], ry - 0.035, ry + 0.035)
    for gy in (yc - 9.45, yc + 9.45):
        b_brick.quad_prism_y(pts, gy - 0.22, gy + 0.22)
        b_ridge.quad_prism_y([(px, pz+0.08) for (px, pz) in pts[:13]] + [(xc+hr, ze-0.04),(xc-hr, ze-0.04)], gy - 0.26, gy + 0.26)

build_side_hall(-27.2, +1.0)
build_side_hall(+27.2, -1.0)

# ==============================================================================
# 3. SOUTHERN IMPERIAL GATE: 「出入贤良门」 (圆明园二宫门, Y = -46.8 m, 5 bays wide)
# ==============================================================================
GY = -46.8
g_ph = 0.94; g_ch = 4.35
b_stone.box(-12.8, 12.8, GY - 5.2, GY + 5.2, 0.0, g_ph)
for sgn in (-1.0, 1.0):
    for cx, sw in [(-4.4, 1.45), (0.0, 2.05), (4.4, 1.45)]:
        for k in range(4):
            b_stone.box(cx-sw, cx+sw, GY + sgn*(5.2 + k*0.36), GY + sgn*(5.2 + (k+1)*0.36), 0.0, g_ph*(1.0 - k/4.0))

g_xs = [-10.6, -6.5, -2.3, 2.3, 6.5, 10.6]
for gx in g_xs:
    for dy in (-3.8, -1.2, 1.2, 3.8):
        b_stone.box(gx-0.28, gx+0.28, GY+dy-0.28, GY+dy+0.28, g_ph, g_ph+0.12)
        b_col.cyl(gx, GY+dy, g_ph+0.10, g_ph+g_ch, 0.21, 0.19, segs=12)
# End masonry bays + 3 central crimson imperial palace doorways (三启朱红宫门 + 贴金门钉带)
b_rwall.box(-10.6, -6.5, GY-1.4, GY+1.4, g_ph, g_ph+g_ch)
b_rwall.box(  6.5, 10.6, GY-1.4, GY+1.4, g_ph, g_ph+g_ch)
b_rwall.box(-10.8, -10.4, GY-3.8, GY+3.8, g_ph, g_ph+g_ch)
b_rwall.box( 10.4,  10.8, GY-3.8, GY+3.8, g_ph, g_ph+g_ch)
for dx0, dx1 in [(-6.2, -2.6), (-2.0, 2.0), (2.6, 6.2)]:
    b_door.box(dx0, dx1, GY-0.12, GY+0.12, g_ph, g_ph+g_ch-0.65)
    b_gold.box(dx0+0.25, dx1-0.25, GY-0.16, GY+0.16, g_ph+1.35, g_ph+1.52)
b_beam.box(-10.8, 10.8, GY-4.0, GY+4.0, g_ph+g_ch-0.48, g_ph+g_ch)
b_blue.box(-11.1, 11.1, GY-4.3, GY+4.3, g_ph+g_ch, g_ph+g_ch+0.48)

# Gate pitched gray-tile roof with crisp ridge & twin 正吻
gz0 = g_ph + g_ch + 0.36; gh = 5.65; gr = 3.20
gpts = [(GY + (-1.0+2.0*k/12.0)*gh, gz0 + gr*(1.0 - abs(-1.0+2.0*k/12.0)**1.25)) for k in range(13)]
gpts.append((GY+gh, gz0-0.18)); gpts.append((GY-gh, gz0-0.18))
b_tile.quad_prism_x(gpts, -12.3, 12.3)
# Crisp gray-tile rib lines (瓦垄) along gate roof
for ix in range(-22, 23):
    rx = ix * 0.54
    b_ridge.quad_prism_x([(py, pz + 0.045) for (py, pz) in gpts[:13]] + [(GY+gh, gz0-0.06), (GY-gh, gz0-0.06)], rx - 0.035, rx + 0.035)
b_ridge.box(-11.8, 11.8, GY-0.20, GY+0.20, gz0+gr-0.06, gz0+gr+0.38)
for sx in (-1.0, 1.0):
    b_ridge.box(sx*11.4-0.22, sx*11.4+0.22, GY-0.18, GY+0.18, gz0+gr+0.25, gz0+gr+0.92)
    b_ridge.quad_prism_x([(py, pz+0.05) for (py, pz) in gpts[:13]] + [(GY+gh, gz0-0.06),(GY-gh, gz0-0.06)], sx*12.15, sx*12.40)

# ==============================================================================
# 4. THREE-SIDED IMPERIAL CRIMSON COURTYARD WALLS (朱红宫墙 + 汉白玉碱座 + 灰瓦墙帽)
# ==============================================================================
WH = 3.65
def add_cwall_x(x0, x1, yc):
    b_stone.box(x0, x1, yc-0.38, yc+0.38, 0.0, 0.58)
    b_rwall.box(x0, x1, yc-0.30, yc+0.30, 0.58, WH)
    b_tile.quad_prism_x([(yc-0.56, WH),(yc+0.56, WH),(yc+0.12, WH+0.52),(yc-0.12, WH+0.52)], x0-0.1, x1+0.1)
    b_ridge.box(x0-0.12, x1+0.12, yc-0.14, yc+0.14, WH+0.48, WH+0.64)

def add_cwall_y(xc, y0, y1):
    b_stone.box(xc-0.38, xc+0.38, y0, y1, 0.0, 0.58)
    b_rwall.box(xc-0.30, xc+0.30, y0, y1, 0.58, WH)
    b_tile.quad_prism_y([(xc-0.56, WH),(xc+0.56, WH),(xc+0.12, WH+0.52),(xc-0.12, WH+0.52)], y0-0.1, y1+0.1)
    b_ridge.box(xc-0.14, xc+0.14, y0-0.12, y1+0.12, WH+0.48, WH+0.64)

# Four-sided enclosed imperial courtyard walls (South flanking 出入贤良门 + East/West + North rear wall with central 后湖 passage)
add_cwall_x(-33.0, -12.6, GY)
add_cwall_x( 12.6,  33.0, GY)
add_cwall_y(-33.0, GY, 15.6)
add_cwall_y( 33.0, GY, 15.6)
add_cwall_x(-33.0,  -4.8, 15.6)
add_cwall_x(  4.8,  33.0, 15.6)
# Rear central stone-framed gateway leading toward 寿山口 / 后湖
b_stone.box(-5.2, 5.2, 14.9, 16.3, 0.0, 0.62)
b_rwall.box(-5.0, -2.4, 15.1, 16.1, 0.62, WH+0.35)
b_rwall.box( 2.4,  5.0, 15.1, 16.1, 0.62, WH+0.35)
b_door.box(-2.4, 2.4, 15.48, 15.72, 0.62, WH-0.10)
b_tile.quad_prism_x([(14.8, WH+0.35),(16.4, WH+0.35),(15.75, WH+1.25),(15.45, WH+1.25)], -5.5, 5.5)
b_ridge.box(-5.5, 5.5, 15.45, 15.75, WH+1.20, WH+1.38)

# ==============================================================================
# 5. FOUR SYMMETRIC COURTYARD ANCIENT PINES + REAR FLANK PINES (ALL INSIDE WALLS!)
# ==============================================================================
rng = random.Random(172504)
def add_pine(x, y, sc=1.0, planter=True):
    if planter:
        b_stone.cyl(x, y, 0.0, 0.45, 1.55, 1.48, segs=12)
    lx, ly = rng.uniform(-0.35,0.35)*sc, rng.uniform(-0.35,0.35)*sc
    p0 = (x, y, 0.0)
    p1 = (x + lx*0.4, y + ly*0.4, 2.5*sc)
    p2 = (x + lx*0.9, y + ly*0.8, 5.0*sc)
    p3 = (x + lx*0.6, y + ly*0.6, 7.0*sc)
    b_bark.line_taper(p0, p1, 0.30*sc, 0.23*sc, segs=6)
    b_bark.line_taper(p1, p2, 0.23*sc, 0.16*sc, segs=6)
    b_bark.line_taper(p2, p3, 0.16*sc, 0.08*sc, segs=5)
    for k in range(4):
        ang = 2.0 * math.pi * k / 4.0 + rng.uniform(-0.35, 0.35)
        bx = p2[0] + math.cos(ang) * 2.1 * sc
        by = p2[1] + math.sin(ang) * 2.1 * sc
        bz = (4.4 + 0.62 * k) * sc
        b_bark.line_taper((p2[0], p2[1], bz - 0.5*sc), (bx, by, bz), 0.10*sc, 0.04*sc, segs=5)
        b_pine.organic_pad(bx, by, bz + 0.2*sc, 2.0*sc, 1.85*sc, 0.60*sc, rng, sub=2)
    b_pine.organic_pad(p3[0], p3[1], p3[2] + 0.3*sc, 2.1*sc, 1.95*sc, 0.68*sc, rng, sub=2)

# 4 Courtyard Imperial Pines flanking central approach road (clear sightline to 丹陛!) + 4 Rear corner pines cleanly inside walls
for px, py, ps, pl in [
    (-16.8, -24.2, 1.04, True), (16.8, -24.2, 1.02, True),
    (-16.8, -37.2, 1.00, True), (16.8, -37.2, 1.04, True),
    (-27.2,  11.4, 1.15, False),(27.2,  11.4, 1.14, False),
    (-28.6,   2.8, 1.08, False),(28.6,   2.8, 1.10, False),
]:
    add_pine(px, py, ps, pl)

for b in (b_pave, b_road, b_stone, b_rwall, b_brick, b_col, b_beam, b_blue, b_door, b_paper, b_gold, b_tile, b_ridge, b_bark, b_pine):
    b.finalize()

# ==============================================================================
# 6. CAMERAS, SAVE BLEND, EXPORT FULL-COURTYARD GLB & RENDER 4 OPTIX VIEWS
# ==============================================================================
col07 = bpy.data.collections["07 审阅与渲染相机"]
def set_cam(name, loc, target, ctype='PERSP', lens=34.0, ortho_scale=84.0):
    if name in bpy.data.objects:
        bpy.data.objects.remove(bpy.data.objects[name], do_unlink=True)
    cd = bpy.data.cameras.new(name)
    cd.type = ctype
    if ctype == 'PERSP': cd.lens = lens
    else: cd.ortho_scale = ortho_scale
    cd.clip_end = 1000.0
    co = bpy.data.objects.new(name, cd)
    co.location = Vector(loc)
    co.rotation_euler = (Vector(target) - co.location).to_track_quat('-Z', 'Y').to_euler()
    col07.objects.link(co)
    return co

# Sweeping Southwest-elevated Hero framing: full 出入贤良门 + 东西配殿 + 四周红墙古松 + 凸字月台三出陛 + 正大光明主殿!
cam_hero    = set_cam("Cam_Hero_正大光明全院落", (-53.0, -87.0, 31.5), (0.0, -19.0, 4.2), 'PERSP', lens=33.5)
cam_front   = set_cam("Cam_正南立面",            (0.0,   -105.0, 7.5), (0.0,  -15.0, 7.5), 'ORTHO', ortho_scale=78.0)
cam_side    = set_cam("Cam_正东侧面",            (105.0,  -19.5, 7.5), (0.0,  -19.5, 7.5), 'ORTHO', ortho_scale=84.0)
cam_oblique = set_cam("Cam_西南斜俯视",          (-66.0, -82.0, 50.0), (0.0,  -19.5, 4.5), 'ORTHO', ortho_scale=94.0)

v04_blend = os.path.join(HERE, "正大光明_全院落_v04.blend")
bpy.ops.wm.save_as_mainfile(filepath=v04_blend)
print("Saved ZDGM v0.4 full compound blend:", v04_blend)

# Export FULL COMPOUND GLB (COL_01..COL_06 + COL_ENV, excluding infinite horizon COL_09!)
bpy.ops.object.select_all(action='DESELECT')
export_names = [
    "01 汉白玉须弥座台基与三路踏跺",
    "02 大木柱网与和玺彩画梁枋",
    "03 檐下五踩重昂斗栱与封护檐板",
    "04 三交六椀隔扇门窗与磨砖围墙",
    "05 汉白玉寻杖望柱栏杆",
    "06 十檩卷棚歇山灰瓦大屋顶",
    "07b 正大光明前朝院落环境 · 纳入GLB",
]
total_tris = 0
for cname in export_names:
    c = bpy.data.collections.get(cname)
    if not c: continue
    for o in c.objects:
        if o.type == 'MESH':
            o.select_set(True)
            total_tris += sum(len(p.vertices) - 2 for p in o.data.polygons)

glb_out = os.path.join(HERE, "zhengdaguangming.glb")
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
print(f"Exported FULL COMPOUND GLB: {glb_out} | Size: {os.path.getsize(glb_out)/(1024*1024):.2f} MB | Triangles: {total_tris:,}")

# Render Hero (2940x1912) + 3 clean views (1920x1200)
raw_dir = os.environ.get("ZDGM_V04_RAW", os.path.join(HERE, "renders_raw"))
os.makedirs(raw_dir, exist_ok=True)
scene.render.image_settings.file_format = 'PNG'

col09 = bpy.data.collections["09 庭院与远景环境 · 渲染用"]
MAT_HERO_GROUND = solid_mat("远景园林大地", (0.105, 0.118, 0.072), rough=0.95)
MAT_HERO_HILL   = solid_mat("远景西山绿岗", (0.082, 0.105, 0.082), rough=0.94)
for o in col09.objects:
    if "广场墁地" in o.name or "中轴御道" in o.name:
        o.location.z = -0.38
        if o.type == 'MESH':
            o.data.materials.clear()
            o.data.materials.append(MAT_HERO_GROUND)
    elif o.type == 'MESH':
        o.data.materials.clear()
        o.data.materials.append(MAT_HERO_HILL)

# Warm golden-hour Beijing afternoon sky (15.5 deg) matching 2D documentary restoration
if scene.world and scene.world.node_tree:
    for nd in scene.world.node_tree.nodes:
        if nd.type == 'TEX_SKY':
            nd.sun_elevation = math.radians(15.5)
            if hasattr(nd, "aerosol_density"): nd.aerosol_density = 2.60
            if hasattr(nd, "air_density"): nd.air_density = 1.65
            nd.ozone_density = 1.5

def set_vis(col, v):
    col.hide_render = not v
    for o in col.objects: o.hide_render = not v

set_vis(col09, True)
scene.render.film_transparent = False
scene.render.image_settings.color_mode = 'RGB'
scene.render.resolution_x = 2940
scene.render.resolution_y = 1912
scene.view_settings.exposure = -2.65
scene.cycles.samples = 96
scene.camera = cam_hero
scene.render.filepath = os.path.join(raw_dir, "hero.png")
bpy.ops.render.render(write_still=True)
print("Rendered ZDGM v0.4 hero.png (2940x1912)")

set_vis(col09, False)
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
    print(f"Rendered ZDGM v0.4 {name}.png (1920x1200)")
print("ZDGM V04 FULL COMPOUND COMPLETE!")
