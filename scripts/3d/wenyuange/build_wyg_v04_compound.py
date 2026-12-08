"""
圆明园「文源阁」v0.4 全院落一体化精模与 GLB 导出脚本（响应牵头人 3 条全环境标准）
Non-destructively loads wenyuange/detail-v03/文源阁_精模_v03.blend and adds
`07b 文源阁完整院落环境 · 纳入GLB` (EXPORTED INTO wenyuange.glb!):
- Bounded courtyard blue-brick paving plinth (45 m x 52.5 m, cut cleanly around the sunken fire-prevention pool!)
- Cut-stone ceremonial walkway (青石甬路) from South Palace Gate -> Single-Arch Bridge -> Pavilion stairs
- 4-sided water-polished gray-brick courtyard perimeter walls with stone base & black/emerald-trimmed tile coping
- Southern 3-Bay Imperial Library Gate (文源阁三楹宫门, deep green columns, black glazed roof w/ emerald trim)
- Northern rear limestone rockery mound (后院叠石假山) & square Stele Pavilion (四角攒尖黑瓦绿边御碑亭)
- Sculpted classical Beijing garden ancient pines & cypresses flanking courtyard corners & rear rockery

Outputs under wenyuange/scene-v04/:
- 文源阁_全院落_v04.blend
- wenyuange.glb (uncompressed, Y-up, metric, full walkable compound, target <= 7 MB)
- renders/wenyuange-{hero,front,side,oblique}.webp + wenyuange.webp + wenyuange-thumb.webp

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
scene.name = "文源阁 · 全院落一体化精模 v0.4"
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

COL_ENV = make_col("07b 文源阁完整院落环境 · 纳入GLB")

# Reuse existing verified v0.3 materials + add subtle courtyard paving/foliage materials
MAT_BLACK_TILE = bpy.data.materials["黑琉璃筒瓦釉面"]
MAT_GREEN_TILE = bpy.data.materials["翡翠绿琉璃剪边瓦"]
MAT_BRICK      = bpy.data.materials["水磨丝缝青砖墙"]
MAT_MARBLE     = bpy.data.materials["房山青白石汉白玉"]
MAT_COL_GREEN  = bpy.data.materials["深翠绿漆柱木构"]
MAT_DARK_WOOD  = bpy.data.materials["褐黑隔扇门窗棂"]
MAT_DG_BLUE    = bpy.data.materials["斗栱石青彩饰"]
MAT_DG_GREEN   = bpy.data.materials["斗栱石绿彩饰"]
MAT_TAIHU      = bpy.data.materials["玲峰太湖奇石"]

def solid_mat(name, color, rough=0.88):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    return m

MAT_PAVE_BRICK = solid_mat("院落青砖墁地",     (0.115, 0.120, 0.122), rough=0.90)
MAT_STONE_PATH = solid_mat("院落青石甬路",     (0.26, 0.25, 0.23),    rough=0.76)
MAT_EARTH_BASE = solid_mat("院落假山土坡",     (0.14, 0.135, 0.095),  rough=0.95)
MAT_BARK       = solid_mat("古松柏深褐树干",   (0.11, 0.075, 0.050),  rough=0.92)
MAT_PINE       = solid_mat("园林墨绿松针冠",   (0.032, 0.068, 0.034), rough=0.88)
MAT_CYPRESS    = solid_mat("园林苍翠古柏冠",   (0.040, 0.080, 0.038), rough=0.88)

# Deepen imperial jade-emerald glaze & columns (天一生水·以水克火) so they look rich & museum-grade, never neon!
for m_obj, rgb in [(MAT_GREEN_TILE, (0.025, 0.145, 0.078)), (MAT_COL_GREEN, (0.024, 0.115, 0.068))]:
    if m_obj and m_obj.use_nodes:
        bsdf = m_obj.node_tree.nodes.get("Principled BSDF")
        if bsdf and not bsdf.inputs["Base Color"].links:
            bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)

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

    def organic_pad(self, cx, cy, cz, rx, ry, rz, rng, sub=2, z_min=None):
        ret = bmesh.ops.create_icosphere(self.bm, subdivisions=sub, radius=1.0)
        for v in ret["verts"]:
            ang = math.atan2(v.co.y, v.co.x)
            n = 1.0 + 0.16 * math.sin(ang * 3.0 + rng.uniform(-0.3, 0.3)) + 0.10 * math.cos(ang * 5.0)
            v.co.x = cx + v.co.x * rx * n
            v.co.y = cy + v.co.y * ry * n
            zf = 0.65 if v.co.z < 0 else 1.15
            z_val = cz + v.co.z * rz * zf
            v.co.z = max(z_min, z_val) if z_min is not None else z_val

    def finalize(self):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        m = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(m); self.bm.free()
        if self.smooth:
            m.polygons.foreach_set("use_smooth", [True]*len(m.polygons))
        o = bpy.data.objects.new(self.name, m)
        self.col.objects.link(o); o.data.materials.append(self.mat)
        return o

b_pave  = Batch("院落_青砖墁地基底",       COL_ENV, MAT_PAVE_BRICK)
b_path  = Batch("院落_中轴青石甬路与踏步", COL_ENV, MAT_STONE_PATH)
b_wall  = Batch("院落_四面水磨灰砖围墙",   COL_ENV, MAT_BRICK)
b_wbase = Batch("院落_墙基青白石与宫门台", COL_ENV, MAT_MARBLE)
b_wblk  = Batch("院落_宫门与碑亭黑琉璃瓦", COL_ENV, MAT_BLACK_TILE)
b_wgrn  = Batch("院落_墙帽宫门绿琉璃剪边", COL_ENV, MAT_GREEN_TILE)
b_gcol  = Batch("院落_宫门与碑亭深绿柱",   COL_ENV, MAT_COL_GREEN, smooth=True)
b_gwood = Batch("院落_宫门褐黑板门与槛框", COL_ENV, MAT_DARK_WOOD)
b_gdg   = Batch("院落_宫门青绿额枋彩饰",   COL_ENV, MAT_DG_GREEN)
b_rock  = Batch("院落_后山叠石假山群",     COL_ENV, MAT_TAIHU, smooth=True)
b_earth = Batch("院落_后山假山土坡",       COL_ENV, MAT_EARTH_BASE, smooth=True)
b_bark  = Batch("院落_古松苍柏树干",       COL_ENV, MAT_BARK, smooth=True)
b_pine  = Batch("院落_古松云片松针冠",     COL_ENV, MAT_PINE, smooth=False)
b_cyp   = Batch("院落_苍柏尖塔叶冠",       COL_ENV, MAT_CYPRESS, smooth=False)

# Compound coordinates (matching v0.3 pool PY0=-19.2, PY1=-9.8, PHX=12.4, X_AXIS=+0.80)
X_AXIS = 0.80
CX0, CX1 = -22.5, 22.5
CY0, CY1 = -31.5, 21.5
PY0, PY1, PHX = -19.2, -9.8, 12.4
WALL_Y_S = -27.8
WALL_Y_N =  20.6
WALL_X_W = -21.8
WALL_X_E =  21.8

# ==============================================================================
# 1. BOUNDED DIORAMA COURTYARD PAVING PLINTH (CUT CLEANLY AROUND THE SUNKEN POOL!)
# ==============================================================================
# 4 clean slabs around the pool + solid pool bottom floor so GLB has ZERO holes or floating look!
b_pave.box(CX0, CX1, PY1, CY1, -0.52, -0.01)
b_pave.box(CX0, CX1, CY0, PY0, -0.52, -0.01)
b_pave.box(CX0, -PHX, PY0, PY1, -0.52, -0.01)
b_pave.box(PHX, CX1, PY0, PY1, -0.52, -0.01)
b_pave.box(-PHX-0.5, PHX+0.5, PY0-0.5, PY1+0.5, -0.52, -0.36)  # Solid dark pool bed below water!
# Stone perimeter curb framing the outer diorama edge neatly
b_wbase.box(CX0-0.35, CX1+0.35, CY0-0.35, CY0, -0.55, 0.04)
b_wbase.box(CX0-0.35, CX1+0.35, CY1, CY1+0.35, -0.55, 0.04)
b_wbase.box(CX0-0.35, CX0, CY0, CY1, -0.55, 0.04)
b_wbase.box(CX1, CX1+0.35, CY0, CY1, -0.55, 0.04)

# Central cut-stone ceremonial approach path (青石甬路) from outside South Gate -> Arch Bridge
b_path.box(X_AXIS - 2.0, X_AXIS + 2.0, CY0, PY0 - 0.55, -0.01, 0.03)
# Perimeter stone walkways inside the courtyard
b_path.box(-15.2, 15.2, -9.2, -7.8, -0.01, 0.025)
b_path.box(-15.2, -13.6, -24.5, 9.2, -0.01, 0.025)
b_path.box( 13.6,  15.2, -24.5, 9.2, -0.01, 0.025)

# ==============================================================================
# 2. FOUR-SIDED WATER-POLISHED BRICK COURTYARD WALLS (WITH BLACK+EMERALD COPING!)
# ==============================================================================
WH = 3.20
def add_wall_x(x0, x1, yc):
    b_wbase.box(x0, x1, yc-0.30, yc+0.30, 0.0, 0.52)          # Stone base (石碱座)
    b_wall.box(x0, x1, yc-0.24, yc+0.24, 0.52, WH)            # Fine gray-brick wall
    b_wblk.quad_prism_x([(yc-0.46, WH), (yc+0.46, WH), (yc+0.10, WH+0.46), (yc-0.10, WH+0.46)], x0-0.08, x1+0.08)
    b_wgrn.box(x0-0.10, x1+0.10, yc-0.12, yc+0.12, WH+0.42, WH+0.58)
    b_wgrn.box(x0-0.10, x1+0.10, yc-0.48, yc-0.36, WH-0.04, WH+0.08)
    b_wgrn.box(x0-0.10, x1+0.10, yc+0.36, yc+0.48, WH-0.04, WH+0.08)

def add_wall_y(xc, y0, y1):
    b_wbase.box(xc-0.30, xc+0.30, y0, y1, 0.0, 0.52)
    b_wall.box(xc-0.24, xc+0.24, y0, y1, 0.52, WH)
    b_wblk.quad_prism_y([(xc-0.46, WH), (xc+0.46, WH), (xc+0.10, WH+0.46), (xc-0.10, WH+0.46)], y0-0.08, y1+0.08)
    b_wgrn.box(xc-0.12, xc+0.12, y0-0.10, y1+0.10, WH+0.42, WH+0.58)
    b_wgrn.box(xc-0.48, xc-0.36, y0-0.10, y1+0.10, WH-0.04, WH+0.08)
    b_wgrn.box(xc+0.36, xc+0.48, y0-0.10, y1+0.10, WH-0.04, WH+0.08)

# East, West, North perimeter walls + South front wall flanking the 3-Bay Palace Gate!
add_wall_y(WALL_X_W, WALL_Y_S, WALL_Y_N)
add_wall_y(WALL_X_E, WALL_Y_S, WALL_Y_N)
add_wall_x(WALL_X_W, WALL_X_E, WALL_Y_N)
add_wall_x(WALL_X_W, X_AXIS - 6.0, WALL_Y_S)
add_wall_x(X_AXIS + 6.0, WALL_X_E, WALL_Y_S)

# ==============================================================================
# 3. SOUTHERN 3-BAY IMPERIAL LIBRARY GATE: 「文源阁三楹宫门」 (X_AXIS, WALL_Y_S)
# ==============================================================================
GY = WALL_Y_S
g_ph = 0.52; g_ch = 3.65
b_wbase.box(X_AXIS - 6.2, X_AXIS + 6.2, GY - 2.9, GY + 2.9, 0.0, g_ph)
# Front & rear steps
for sgn in (-1.0, 1.0):
    for k in range(3):
        b_wbase.box(X_AXIS - 2.3, X_AXIS + 2.3, GY + sgn*(2.9 + k*0.36), GY + sgn*(2.9 + (k+1)*0.36), 0.0, g_ph*(1.0 - k/3.0))

# 4 x 2 deep-green gate columns (3 bays: 3.4m / 4.2m / 3.4m)
g_xs = [X_AXIS - 5.5, X_AXIS - 2.1, X_AXIS + 2.1, X_AXIS + 5.5]
for gx in g_xs:
    for dy in (-2.2, 2.2):
        b_gcol.cyl(gx, GY + dy, g_ph, g_ph + g_ch, 0.18, 0.16, segs=12)
# Side masonry bays + central dark-brown palace gate doors (slightly recessed)
b_wall.box(g_xs[0], g_xs[1], GY - 0.35, GY + 0.35, g_ph, g_ph + g_ch)
b_wall.box(g_xs[2], g_xs[3], GY - 0.35, GY + 0.35, g_ph, g_ph + g_ch)
b_wall.box(g_xs[0]-0.22, g_xs[0]+0.22, GY - 2.2, GY + 2.2, g_ph, g_ph + g_ch)
b_wall.box(g_xs[3]-0.22, g_xs[3]+0.22, GY - 2.2, GY + 2.2, g_ph, g_ph + g_ch)
# Openable double dark-brown library gate doors in central bay
b_gwood.box(g_xs[1], g_xs[2], GY - 0.12, GY + 0.12, g_ph, g_ph + g_ch - 0.55)
b_gwood.box(g_xs[1], g_xs[2], GY - 0.18, GY + 0.18, g_ph + g_ch - 0.55, g_ph + g_ch)
# Gate architrave beams
b_gdg.box(g_xs[0]-0.2, g_xs[3]+0.2, GY - 2.35, GY + 2.35, g_ph + g_ch - 0.38, g_ph + g_ch + 0.16)

# Gate pitched black-glazed roof with emerald-green trim & ridge!
gz0 = g_ph + g_ch + 0.12
ghalf = 3.55; grise = 2.25
gpts = [
    (GY - ghalf, gz0),
    (GY - ghalf*0.55, gz0 + grise*0.36),
    (GY - 0.16, gz0 + grise),
    (GY + 0.16, gz0 + grise),
    (GY + ghalf*0.55, gz0 + grise*0.36),
    (GY + ghalf, gz0),
    (GY + ghalf, gz0 - 0.16),
    (GY - ghalf, gz0 - 0.16),
]
b_wblk.quad_prism_x(gpts, X_AXIS - 6.3, X_AXIS + 6.3)
# Emerald-green trim bands along south/north gate eaves + ridge + gable edges
for sgn in (-1.0, 1.0):
    b_wgrn.box(X_AXIS - 6.42, X_AXIS + 6.42, GY + sgn*(ghalf - 0.48), GY + sgn*(ghalf + 0.08), gz0 - 0.10, gz0 + 0.24)
b_wgrn.box(X_AXIS - 6.35, X_AXIS + 6.35, GY - 0.18, GY + 0.18, gz0 + grise - 0.05, gz0 + grise + 0.36)
for sx in (-1.0, 1.0):
    b_wgrn.quad_prism_x([(GY-ghalf, gz0+0.02),(GY, gz0+grise+0.12),(GY+ghalf, gz0+0.02),(GY+ghalf, gz0-0.14),(GY, gz0+grise-0.06),(GY-ghalf, gz0-0.14)],
                        X_AXIS + sx*6.22, X_AXIS + sx*6.46)

# ==============================================================================
# 4. NORTHERN REAR ROCKERY MOUND (后院叠石假山) & SMALL IMPERIAL STELE PAVILION (御碑亭)
# ==============================================================================
rng = random.Random(177504)
# Gentle earthy rockery mound behind main pavilion (Y in [11.5, 19.8])
for ex, ey, erx, ery, erz in [
    (-11.5, 15.8, 7.5, 3.8, 2.6),
    (  0.5, 16.5, 8.8, 3.6, 3.1),
    ( 12.2, 15.6, 7.2, 3.8, 2.5),
]:
    b_earth.organic_pad(ex, ey, 0.2, erx, ery, erz, rng, sub=2, z_min=-0.42)

# Sculpted layered limestone rockery outcrops perched along the rear garden ridge
for rx, ry, rz, rs in [
    (-15.5, 14.5, 1.6, 1.4), (-11.0, 14.0, 2.2, 1.6), (-6.8, 15.2, 2.5, 1.5),
    ( -1.8, 14.8, 2.8, 1.7), (  3.2, 14.6, 2.6, 1.6), ( 7.8, 15.0, 2.3, 1.5),
    ( 13.5, 14.2, 1.8, 1.4), ( 16.8, 15.8, 1.5, 1.2),
    # Small scenic Taihu accent rocks near east/west garden walls
    (-17.8, -6.5, 0.6, 1.0), (17.8, -6.5, 0.6, 1.1),
    (-17.5, -22.5, 0.5, 0.9), (17.5, -22.5, 0.5, 0.9),
]:
    b_rock.organic_pad(rx, ry, rz, 1.35*rs, 1.10*rs, 1.25*rs, rng, sub=2, z_min=-0.35)

# Small Square Imperial Stele Pavilion (后院四角攒尖黑瓦绿边御碑亭 at X=+13.5, Y=+15.5, Z_base=1.8)
PX, PY, PZ = 13.8, 15.2, 1.6
b_wbase.box(PX-2.4, PX+2.4, PY-2.4, PY+2.4, 0.0, PZ)
for dx in (-1.75, 1.75):
    for dy in (-1.75, 1.75):
        b_gcol.cyl(PX+dx, PY+dy, PZ, PZ+2.95, 0.14, 0.12, segs=10)
b_gdg.box(PX-1.9, PX+1.9, PY-1.9, PY+1.9, PZ+2.65, PZ+3.05)
# Pyramid roof (black glazed core + emerald-green eave border & finial!)
pr_z0 = PZ + 3.00; pr_z1 = PZ + 5.20
b_wgrn.box(PX-2.75, PX+2.75, PY-2.75, PY+2.75, pr_z0, pr_z0+0.24)
# Stepped smooth pyramid cone (4-sided rotated 45 deg!)
bmesh.ops.create_cone(b_wblk.bm, cap_ends=True, cap_tris=False, segments=4, radius1=3.45, radius2=0.18, depth=pr_z1-pr_z0,
                      matrix=Matrix.Translation((PX, PY, 0.5*(pr_z0+pr_z1)+0.10)) @ Matrix.Rotation(math.radians(45), 4, 'Z'))
b_wgrn.cyl(PX, PY, pr_z1, pr_z1 + 0.72, 0.18, 0.04, segs=10)

# ==============================================================================
# 5. SCULPTED CLASSICAL BEIJING GARDEN ANCIENT PINES & CYPRESSES (ZERO FACADE OCCLUSION!)
# ==============================================================================
def add_qing_pine(x, y, z0, sc=1.0):
    lx, ly = rng.uniform(-0.35, 0.35)*sc, rng.uniform(-0.35, 0.35)*sc
    p0 = (x, y, z0 - 0.1)
    p1 = (x + lx*0.4, y + ly*0.4, z0 + 2.4*sc)
    p2 = (x + lx*0.9, y + ly*0.8, z0 + 4.8*sc)
    p3 = (x + lx*0.6, y + ly*0.6, z0 + 6.8*sc)
    b_bark.line_taper(p0, p1, 0.28*sc, 0.22*sc, segs=6)
    b_bark.line_taper(p1, p2, 0.22*sc, 0.15*sc, segs=6)
    b_bark.line_taper(p2, p3, 0.15*sc, 0.08*sc, segs=5)
    for k in range(4):
        ang = 2.0 * math.pi * k / 4.0 + rng.uniform(-0.4, 0.4)
        bx = p2[0] + math.cos(ang) * 1.9 * sc
        by = p2[1] + math.sin(ang) * 1.9 * sc
        bz = z0 + (4.2 + 0.60 * k) * sc
        b_bark.line_taper((p2[0], p2[1], bz - 0.5*sc), (bx, by, bz), 0.09*sc, 0.04*sc, segs=5)
        b_pine.organic_pad(bx, by, bz + 0.2*sc, 1.85*sc, 1.75*sc, 0.56*sc, rng, sub=2)
    b_pine.organic_pad(p3[0], p3[1], p3[2] + 0.3*sc, 2.0*sc, 1.85*sc, 0.65*sc, rng, sub=2)

def add_cypress(x, y, z0, sc=1.0):
    b_bark.cyl(x, y, z0 - 0.1, z0 + 2.2*sc, 0.20*sc, 0.13*sc, segs=6)
    for k, (rz, rr, rh) in enumerate([(2.8, 1.35, 1.45), (4.4, 1.15, 1.35), (5.8, 0.90, 1.25), (7.0, 0.58, 1.05)]):
        b_cyp.organic_pad(x + rng.uniform(-0.1,0.1), y + rng.uniform(-0.1,0.1), z0 + rz*sc, rr*sc, rr*sc, rh*sc, rng, sub=2)

# Thoughtfully placed inside the courtyard flanks & rear ridge (NEVER blocking Hero southwest sightline to facade/bridge!)
for px, py, pz, ps in [
    (-17.8,  12.5, 0.0, 1.18), (-10.5,  16.8, 1.5, 1.22), (  2.5,  17.2, 1.8, 1.25),
    ( 18.0,  11.5, 0.0, 1.15), ( 18.2,  -1.5, 0.0, 1.10), (-18.2,   2.5, 0.0, 1.05),
    ( 17.6, -22.5, 0.0, 1.05),
]:
    add_qing_pine(px, py, pz, ps)

for cx, cy, cz, cs in [
    (-18.4, -14.5, 0.0, 1.00), ( 18.4, -14.0, 0.0, 1.08),
    (-16.5,  17.5, 0.6, 1.15), (  8.5,  17.0, 1.2, 1.12), ( 18.6,   5.5, 0.0, 1.05),
]:
    add_cypress(cx, cy, cz, cs)

for b in (b_pave, b_path, b_wall, b_wbase, b_wblk, b_wgrn, b_gcol, b_gwood, b_gdg, b_rock, b_earth, b_bark, b_pine, b_cyp):
    b.finalize()

# ==============================================================================
# 6. UPDATE CAMERAS FOR FULL COURTYARD COMPOUND FRAMING + SAVE BLEND + EXPORT GLB
# ==============================================================================
col08 = bpy.data.collections["08 审阅与渲染相机"]
def set_cam(name, loc, target, ctype='PERSP', lens=34.0, ortho_scale=56.0):
    if name in bpy.data.objects:
        bpy.data.objects.remove(bpy.data.objects[name], do_unlink=True)
    cd = bpy.data.cameras.new(name)
    cd.type = ctype
    if ctype == 'PERSP': cd.lens = lens
    else: cd.ortho_scale = ortho_scale
    cd.clip_end = 900.0
    co = bpy.data.objects.new(name, cd)
    co.location = Vector(loc)
    co.rotation_euler = (Vector(target) - co.location).to_track_quat('-Z', 'Y').to_euler()
    col08.objects.link(co)
    return co

# Sweeping Southwest-elevated Hero framing: Palace Gate + Courtyard Walls + Reflecting Pool + Arch Bridge + Lingfeng + 文源阁 + Rear Pines/Rockery!
cam_hero    = set_cam("Cam_Hero_文源阁全院落", (-29.5, -51.0, 17.5), (0.8, -6.5, 5.2), 'PERSP', lens=34.0)
cam_front   = set_cam("Cam_正南立面",          (0.0,   -76.0, 8.2),  (0.0,  0.0, 8.2), 'ORTHO', ortho_scale=52.0)
cam_side    = set_cam("Cam_正东侧面",          (76.0,   -5.0, 8.2),  (0.0, -5.0, 8.2), 'ORTHO', ortho_scale=60.0)
cam_oblique = set_cam("Cam_西南斜俯视",        (-46.0, -56.0, 36.0), (0.0, -5.0, 5.2), 'ORTHO', ortho_scale=64.0)

v04_blend = os.path.join(HERE, "文源阁_全院落_v04.blend")
bpy.ops.wm.save_as_mainfile(filepath=v04_blend)
print("Saved v0.4 full compound blend:", v04_blend)

# EXPORT FULL WALKABLE COMPOUND INTO wenyuange.glb (COL_01..COL_07 + COL_ENV, excluding infinite distant horizon COL_09!)
bpy.ops.object.select_all(action='DESELECT')
export_names = [
    "01 汉白玉须弥座台基与前池石桥",
    "02 底层深绿大木柱网与苏式彩画",
    "03 暗层重檐黑瓦绿剪边腰檐",
    "04 上层楼阁柱廊与乾隆御书匾额",
    "05 褐黑隔扇门窗与水磨丝缝防火墙",
    "06 重檐歇山黑琉璃瓦绿剪边大顶",
    "07 玲峰太湖石与御碑",
    "07b 文源阁完整院落环境 · 纳入GLB",
]
total_tris = 0
for cname in export_names:
    c = bpy.data.collections.get(cname)
    if not c: continue
    for o in c.objects:
        if o.type == 'MESH':
            o.select_set(True)
            total_tris += sum(len(p.vertices) - 2 for p in o.data.polygons)

glb_out = os.path.join(HERE, "wenyuange.glb")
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

# ==============================================================================
# 7. RENDER HERO (2940x1912) + 3 CLEAN COMPOUND VIEWS (1920x1200) ON RTX OPTIX
# ==============================================================================
raw_dir = os.environ.get("WYG_V04_RAW", os.path.join(HERE, "renders_raw"))
os.makedirs(raw_dir, exist_ok=True)
scene.render.image_settings.file_format = 'PNG'

col09 = bpy.data.collections["09 园林远景环境 · 渲染用"]
MAT_WYG_HERO_GND  = solid_mat("文源阁远景大地", (0.11, 0.125, 0.078), rough=0.95)
MAT_WYG_HERO_HILL = solid_mat("文源阁远景西山", (0.088, 0.108, 0.112), rough=0.94)
def set_vis(col, v):
    col.hide_render = not v
    for o in col.objects: o.hide_render = not v

for o in col09.objects:
    if "青砖庭院" in o.name:
        o.location.z = -0.35
        if o.type == 'MESH':
            o.data.materials.clear()
            o.data.materials.append(MAT_WYG_HERO_GND)
    elif o.type == 'MESH':
        o.data.materials.clear()
        o.data.materials.append(MAT_WYG_HERO_HILL)

if scene.world and scene.world.node_tree:
    for nd in scene.world.node_tree.nodes:
        if nd.type == 'TEX_SKY':
            nd.sun_elevation = math.radians(16.0)
            nd.air_density = 1.60
            if hasattr(nd, "aerosol_density"): nd.aerosol_density = 2.50
            nd.ozone_density = 1.5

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
print("Rendered v0.4 hero.png (2940x1912)")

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
    print(f"Rendered v0.4 {name}.png (1920x1200)")
print("WENYUANGE V04 FULL COMPOUND COMPLETE!")
