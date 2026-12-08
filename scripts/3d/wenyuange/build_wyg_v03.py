"""
圆明园「文源阁」（清代《四库全书》七阁之一）v0.3 参数化三维复原、GLB 导出与 OptiX 渲染脚本
Origin: (0, 0, 0) at pavilion platform center ground; facing South (-Y in Blender = +Z in glTF Y-up).

Historical & Architectural Basis (strictly separated):
- [文献确证]: 仿宁波天一阁「天一生水、地六成之」规制，乾隆四十年(1775)建，坐北朝南、面阔六间、明二暗三层、
  黑琉璃瓦绿剪边重檐楼阁、深绿漆柱、冷色青绿彩画、水磨丝缝青砖墙、悬乾隆御书「文源阁」匾、前临方形防火水池与「玲峰」巨石。
- [样式雷/档案转述]: 1 营造尺 ≈ 0.32 m：面阔六间（明间 16.4 尺 ≈ 5.25 m，次间 12.5 尺 ≈ 4.00 m，东/西梢间 12 尺 ≈ 3.84 m，
  西尽间窄楼梯间 5 尺 ≈ 1.60 m，总面阔 22.53 m），通进深约 38.5 尺（12.32 m）。
- [官式权衡推断]: 须弥座台基高 1.36 m、底层柱高 4.30 m、上层柱高 3.55 m、重檐歇山屋顶总高 Z ≈ 13.8 m、
  前方形防火水池与单孔汉白玉桥及「玲峰」太湖石体量示意（所有尺寸单点集中于 PARAMS 便于联动微调）。

Outputs under wenyuange/detail-v03/:
- 文源阁_精模_v03.blend
- wenyuange.glb (uncompressed, Y-up, metric, <= 10 MB)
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
TEX_DIR = os.path.join(HERE, "textures")

# ==============================================================================
# 1. SINGLE-SOURCE-OF-TRUTH PARAMETERS (1 Qing chi = 0.32 m)
# ==============================================================================
PARAMS = {
    # Authentic Siku Quanshu 6-bay rhythm (West -> East):
    # [西尽间楼梯窄间 5尺=1.60m, 西梢间 3.84m, 西次间 4.00m, 明间 16.4尺=5.25m, 东次间 4.00m, 东梢间 3.84m]
    "bay_widths": [1.60, 3.84, 4.00, 5.25, 4.00, 3.84],  # Total = 22.53 m
    "total_depth": 12.32,       # ~38.5 Qing chi
    "front_gallery": 2.24,      # Front verandah depth
    "rear_gallery": 2.08,       # Rear verandah depth
    "plat_h": 1.36,             # Sumeru white-marble platform height
    "plat_margin_x": 1.85,
    "plat_margin_y": 1.85,
    "h_1f": 4.30,               # 1F column height
    "h_mezz": 1.48,             # Hidden mezzanine (暗层) waist-eave zone height
    "h_2f": 3.55,               # 2F column height
    "dg_h": 0.62,               # 5-cai dougong bracket zone height
    "eave_oh_low": 1.85,        # Lower waist eave overhang
    "eave_oh_up": 2.05,         # Upper main hip-and-gable overhang
    "shoushan": 1.10,           # Positive Qing 收山
    "roof_rise": 3.85,          # Upper pitched hip-and-gable rise
    "pool_y0": -19.2,           # Front rectangular fire-prevention basin south rim
    "pool_y1": -9.8,            # North rim bordering platform south steps
    "pool_hx": 12.4,            # Pool half-width
}

# Derived coordinates
TOTAL_W = sum(PARAMS["bay_widths"])
X_HALF  = 0.5 * TOTAL_W               # 11.265 m
X_COLS  = [-X_HALF]
for bw in PARAMS["bay_widths"]:
    X_COLS.append(X_COLS[-1] + bw)
# Center of the grand central bay (Bay 3: X_COLS[3]..X_COLS[4]) -> aligns stairs, plaque & bridge!
X_AXIS = 0.5 * (X_COLS[3] + X_COLS[4])  # +0.80 m (authentic slight offset due to West narrow staircase bay!)

Y_EAVE  = 0.5 * PARAMS["total_depth"]             # 6.16 m
Y_FRONT_WALL = -Y_EAVE + PARAMS["front_gallery"]  # -3.92 m
Y_REAR_WALL  =  Y_EAVE - PARAMS["rear_gallery"]   # +4.08 m

Z_PLAT    = PARAMS["plat_h"]                      # 1.36 m
Z_1F_TOP  = Z_PLAT + PARAMS["h_1f"]               # 5.66 m
Z_2F_BASE = Z_1F_TOP + PARAMS["h_mezz"]           # 7.14 m
Z_2F_TOP  = Z_2F_BASE + PARAMS["h_2f"]            # 10.69 m
Z_DG_TOP  = Z_2F_TOP + PARAMS["dg_h"]             # 11.31 m

PLAT_X0, PLAT_X1 = -X_HALF - PARAMS["plat_margin_x"], X_HALF + PARAMS["plat_margin_x"]
PLAT_Y0, PLAT_Y1 = -Y_EAVE - PARAMS["plat_margin_y"], Y_EAVE + PARAMS["plat_margin_y"]

# ==============================================================================
# 2. CLEAN SCENE & RTX OPTIX GPU SETUP
# ==============================================================================
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.name = "文源阁 · 皇家藏书楼精模 v0.3"
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 1.0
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

COL_01 = make_col("01 汉白玉须弥座台基与前池石桥")
COL_02 = make_col("02 底层深绿大木柱网与苏式彩画")
COL_03 = make_col("03 暗层重檐黑瓦绿剪边腰檐")
COL_04 = make_col("04 上层楼阁柱廊与乾隆御书匾额")
COL_05 = make_col("05 褐黑隔扇门窗与水磨丝缝防火墙")
COL_06 = make_col("06 重檐歇山黑琉璃瓦绿剪边大顶")
COL_07 = make_col("07 玲峰太湖石与御碑")
COL_08 = make_col("08 审阅与渲染相机")
COL_09 = make_col("09 园林远景环境 · 渲染用")

# ==============================================================================
# 3. BESPOKE MATERIALS (BLACK GLAZED TILE + EMERALD TRIM + GREEN COLUMNS!)
# ==============================================================================
def _load_img(fname, cs="sRGB"):
    img = bpy.data.images.load(os.path.join(TEX_DIR, fname), check_existing=True)
    img.colorspace_settings.name = cs
    return img

def tex_mat(name, img_file, rough=0.45, metallic=0.0, coat=0.0, scale=(1,1,1), box_map=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metallic
    if coat > 0.0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = scale
    nt.links.new(tc.outputs["Object" if box_map else "UV"], mp.inputs["Vector"])
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = _load_img(img_file)
    if box_map:
        tx.projection = 'BOX'
        tx.projection_blend = 0.2
    nt.links.new(mp.outputs["Vector"], tx.inputs["Vector"])
    nt.links.new(tx.outputs["Color"], bsdf.inputs["Base Color"])
    return m

def solid_mat(name, color, rough=0.55, metallic=0.0, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metallic
    if coat > 0.0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
    return m

MAT_BLACK_TILE = tex_mat("黑琉璃筒瓦釉面",    "black_glaze_tile.png", rough=0.22, coat=0.85, scale=(0.38, 0.38, 0.38), box_map=True)
MAT_GREEN_TILE = tex_mat("翡翠绿琉璃剪边瓦",  "green_glaze_tile.png", rough=0.20, coat=0.88, scale=(0.45, 0.45, 0.45), box_map=True)
MAT_BEAM_SUSHI = tex_mat("冷色青绿苏式彩画",  "wyg_beam_sushi.png",   rough=0.48, metallic=0.06)
MAT_PLAQUE     = tex_mat("匾额_文源阁",       "plaque_wyg.png",       rough=0.34, metallic=0.20)
MAT_BRICK      = tex_mat("水磨丝缝青砖墙",    "wyg_brick_wall.png",   rough=0.84, scale=(0.55, 0.55, 0.55), box_map=True)
MAT_MARBLE     = tex_mat("房山青白石汉白玉",  "wyg_marble.png",       rough=0.52, scale=(0.45, 0.45, 0.45), box_map=True)

MAT_COL_GREEN  = solid_mat("深翠绿漆柱木构",  (0.032, 0.145, 0.088), rough=0.34, coat=0.28)
MAT_DARK_WOOD  = solid_mat("褐黑隔扇门窗棂",  (0.085, 0.052, 0.036), rough=0.42, coat=0.14)
MAT_DG_BLUE    = solid_mat("斗栱石青彩饰",    (0.040, 0.105, 0.195), rough=0.52)
MAT_DG_GREEN   = solid_mat("斗栱石绿彩饰",    (0.048, 0.175, 0.118), rough=0.52)
MAT_GOLD_SUB   = solid_mat("典雅浅贴金饰",    (0.68, 0.50, 0.14),    rough=0.28, metallic=0.82)
MAT_PAPER      = solid_mat("糊窗素纸",        (0.68, 0.65, 0.57),    rough=0.84)
MAT_DARK_IN    = solid_mat("阁内暗影",        (0.03, 0.03, 0.03),    rough=0.94)
MAT_WATER      = solid_mat("防火方池反光水",  (0.025, 0.055, 0.068), rough=0.05, coat=0.40)
MAT_TAIHU      = solid_mat("玲峰太湖奇石",    (0.19, 0.20, 0.19),    rough=0.88)
MAT_COURTYARD  = solid_mat("文源阁庭院青砖地",(0.36, 0.36, 0.34),    rough=0.90)
MAT_HILL1      = solid_mat("远景园林苍翠丘陵",(0.16, 0.21, 0.15),    rough=0.94)
MAT_HILL2      = solid_mat("西山淡青远岫",    (0.30, 0.35, 0.40),    rough=0.96)

# ==============================================================================
# 4. COMPACT MESH BATCH HELPER
# ==============================================================================
class Batch:
    def __init__(self, name, col, mat, smooth=False):
        self.name = name; self.col = col; self.mat = mat; self.smooth = smooth
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")

    def box(self, x0, x1, y0, y1, z0, z1):
        xa, xb = min(x0,x1), max(x0,x1); ya, yb = min(y0,y1), max(y0,y1); za, zb = min(z0,z1), max(z0,z1)
        if (xb-xa)<1e-4 or (yb-ya)<1e-4 or (zb-za)<1e-4: return
        bmesh.ops.create_cube(self.bm, size=1.0, matrix=Matrix.Translation(((xa+xb)*0.5,(ya+yb)*0.5,(za+zb)*0.5)) @ Matrix.Diagonal((xb-xa,yb-ya,zb-za,1.0)))

    def cyl(self, x, y, z0, z1, r1, r2, segs=16):
        h = z1 - z0
        if h < 1e-4: return
        bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=h, matrix=Matrix.Translation((x,y,(z0+z1)*0.5)))

    def sphere(self, x, y, z, rx, ry, rz, sub=1):
        bmesh.ops.create_icosphere(self.bm, subdivisions=sub, radius=1.0, matrix=Matrix.Translation((x,y,z)) @ Matrix.Diagonal((rx,ry,rz,1.0)))

    def line_rod(self, p0, p1, r, segs=4):
        v0, v1 = Vector(p0), Vector(p1)
        dv = v1 - v0
        if dv.length < 1e-4: return
        rot = dv.to_track_quat('Z', 'Y').to_matrix().to_4x4()
        bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r, radius2=r, depth=dv.length, matrix=Matrix.Translation((v0+v1)*0.5) @ rot)

    def uv_quad(self, p00, p10, p11, p01, u0=0.0, u1=1.0, v0=0.0, v1=1.0):
        verts = [self.bm.verts.new(p) for p in (p00, p10, p11, p01)]
        f = self.bm.faces.new(verts)
        for loop, uv in zip(f.loops, [(u0,v0),(u1,v0),(u1,v1),(u0,v1)]):
            loop[self.uv].uv = uv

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

    def tube_strip(self, pts, radius, sides=4):
        if len(pts) < 2: return
        vecs = [Vector(p) for p in pts]
        rings = []
        for i, p in enumerate(vecs):
            t = (vecs[1]-vecs[0]).normalized() if i==0 else ((vecs[-1]-vecs[-2]).normalized() if i==len(vecs)-1 else (vecs[i+1]-vecs[i-1]).normalized())
            up_r = Vector((0,0,1)) if abs(t.z)<0.92 else Vector((1,0,0))
            sd = t.cross(up_r).normalized(); up = sd.cross(t).normalized()
            rings.append([self.bm.verts.new(p + sd*(math.cos(2*math.pi*k/sides)*radius) + up*(math.sin(2*math.pi*k/sides)*radius)) for k in range(sides)])
        for i in range(len(rings)-1):
            r0, r1 = rings[i], rings[i+1]
            for k in range(sides):
                kn = (k+1)%sides
                self.bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
        self.bm.faces.new(list(reversed(rings[0]))); self.bm.faces.new(rings[-1])

    def solid_surface(self, grid, thick):
        rows, cols = len(grid), len(grid[0])
        tv = [[self.bm.verts.new(grid[r][c]) for c in range(cols)] for r in range(rows)]
        bv = [[self.bm.verts.new((grid[r][c][0], grid[r][c][1], grid[r][c][2]-thick)) for c in range(cols)] for r in range(rows)]
        for r in range(rows-1):
            for c in range(cols-1):
                self.bm.faces.new((tv[r][c], tv[r][c+1], tv[r+1][c+1], tv[r+1][c]))
                self.bm.faces.new((bv[r][c], bv[r+1][c], bv[r+1][c+1], bv[r][c+1]))
        for c in range(cols-1):
            self.bm.faces.new((tv[0][c], bv[0][c], bv[0][c+1], tv[0][c+1]))
            self.bm.faces.new((tv[-1][c], tv[-1][c+1], bv[-1][c+1], bv[-1][c]))
        for r in range(rows-1):
            self.bm.faces.new((tv[r][0], tv[r+1][0], bv[r+1][0], bv[r][0]))
            self.bm.faces.new((tv[r][-1], bv[r][-1], bv[r+1][-1], tv[r+1][-1]))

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
# 5. BUILD 01 汉白玉须弥座台基、三路踏跺、方形防火水池与单孔汉白玉拱桥
# ==============================================================================
b_plat  = Batch("汉白玉_须弥座台基栏杆与拱桥", COL_01, MAT_MARBLE)
b_water = Batch("方形防火水池水面",            COL_01, MAT_WATER)

# Sumeru platform (须弥座 profile)
for f0, f1, ins in [(0.0,0.16,0.0),(0.16,0.32,0.08),(0.32,0.68,0.18),(0.68,0.84,0.07),(0.84,1.0,0.0)]:
    b_plat.box(PLAT_X0+ins, PLAT_X1-ins, PLAT_Y0+ins, PLAT_Y1-ins, Z_PLAT*f0, Z_PLAT*f1)

# South central stair flight (aligned to grand central bay X_AXIS) + East/West side stairs
def add_stair(xc, hw, y_top, run_len=2.10, steps=7):
    for k in range(steps):
        ya = y_top - (steps - 1 - k) * (run_len / steps)
        yb = ya - (run_len / steps)
        zt = Z_PLAT * ((k + 1) / (steps + 1))
        b_plat.box(xc - hw, xc + hw, yb, ya + 0.03, 0.0, zt)
    for sx in (-1.0, 1.0):
        x0, x1 = xc + sx*hw, xc + sx*(hw + 0.34)
        b_plat.quad_prism_x([
            (y_top - run_len - 0.14, 0.0),
            (y_top - run_len - 0.14, 0.28),
            (y_top - 0.04, Z_PLAT + 0.08),
            (y_top + 0.18, Z_PLAT + 0.08),
            (y_top + 0.18, 0.0),
        ], min(x0,x1), max(x0,x1))

add_stair(X_AXIS, 2.20, PLAT_Y0, run_len=1.80, steps=7)
add_stair(X_AXIS - 7.40, 1.25, PLAT_Y0, run_len=1.80, steps=7)
add_stair(X_AXIS + 7.40, 1.25, PLAT_Y0, run_len=1.80, steps=7)

# Platform white-marble balustrades
def add_rail(p0, p1, n_seg, z_base=Z_PLAT, ends=(True, True)):
    x0, y0 = p0; x1, y1 = p1
    dx, dy = x1 - x0, y1 - y0
    is_y = abs(dy) > abs(dx)
    for rz0, rz1, ht in [(0.0, 0.12, 0.12), (0.12, 0.56, 0.05), (0.56, 0.63, 0.07), (0.84, 0.92, 0.08)]:
        if is_y: b_plat.box(x0-ht, x0+ht, min(y0,y1), max(y0,y1), z_base+rz0, z_base+rz1)
        else:    b_plat.box(min(x0,x1), max(x0,x1), y0-ht, y0+ht, z_base+rz0, z_base+rz1)
    for k in range(n_seg + 1):
        if k==0 and not ends[0]: continue
        if k==n_seg and not ends[1]: continue
        px, py = x0 + dx*(k/n_seg), y0 + dy*(k/n_seg)
        b_plat.box(px-0.10, px+0.10, py-0.10, py+0.10, z_base, z_base+1.10)
        b_plat.cyl(px, py, z_base+1.10, z_base+1.30, 0.09, 0.06, segs=8)
        b_plat.sphere(px, py, z_base+1.32, 0.075, 0.075, 0.075, sub=1)

O = 0.26
add_rail((PLAT_X0+O, PLAT_Y1-O), (PLAT_X1-O, PLAT_Y1-O), 12)
add_rail((PLAT_X0+O, PLAT_Y0+O), (PLAT_X0+O, PLAT_Y1-O), 7, ends=(True, False))
add_rail((PLAT_X1-O, PLAT_Y0+O), (PLAT_X1-O, PLAT_Y1-O), 7, ends=(True, False))
# South front rail segmented around 3 stair flights
add_rail((PLAT_X0+O, PLAT_Y0+O), (X_AXIS-8.99, PLAT_Y0+O), 2, ends=(False, True))
add_rail((X_AXIS-5.81, PLAT_Y0+O), (X_AXIS-2.54, PLAT_Y0+O), 2)
add_rail((X_AXIS+2.54, PLAT_Y0+O), (X_AXIS+5.81, PLAT_Y0+O), 2)
add_rail((X_AXIS+8.99, PLAT_Y0+O), (PLAT_X1-O, PLAT_Y0+O), 1, ends=(True, False))

# Front Rectangular Fire-Prevention Water Basin (方形水池) + Carved Coping Rim + Single-Arch Bridge!
PY0, PY1, PHX = PARAMS["pool_y0"], PARAMS["pool_y1"], PARAMS["pool_hx"]
b_water.box(-PHX, PHX, PY0, PY1, -0.35, -0.14)
# Stone pool embankments (four sides)
b_plat.box(-PHX-0.65, PHX+0.65, PY0-0.65, PY0, -0.50, 0.16)
b_plat.box(-PHX-0.65, PHX+0.65, PY1, PY1+0.65, -0.50, 0.16)
b_plat.box(-PHX-0.65, -PHX, PY0, PY1, -0.50, 0.16)
b_plat.box( PHX, PHX+0.65, PY0, PY1, -0.50, 0.16)
# Low perimeter stone railings along pool north & south flanks
add_rail((-PHX-0.25, PY0-0.25), (X_AXIS-2.20, PY0-0.25), 5, z_base=0.16)
add_rail((X_AXIS+2.20, PY0-0.25), (PHX+0.25, PY0-0.25), 5, z_base=0.16)
add_rail((-PHX-0.25, PY0-0.25), (-PHX-0.25, PY1+0.25), 4, z_base=0.16, ends=(False, True))
add_rail(( PHX+0.25, PY0-0.25), ( PHX+0.25, PY1+0.25), 4, z_base=0.16, ends=(False, True))

# Smooth Single-Arch White Marble Bridge spanning the fire-prevention pool on central doorway axis!
BR_Y0, BR_Y1 = PY0 - 0.55, PY1 + 0.55
BR_HW = 1.95
def br_top_z(y):
    t = max(0.0, min(1.0, (y - BR_Y0) / (BR_Y1 - BR_Y0)))
    return 0.14 + 0.96 * (math.sin(t * math.pi) ** 1.15)
def br_arch_z(y):
    ym = 0.5 * (BR_Y0 + BR_Y1)
    dy = abs(y - ym)
    r = 2.65
    return (-0.20 + math.sqrt(max(0.0, r*r - dy*dy)) * 0.44) if dy < r else -0.45

N_B = 28
for k in range(N_B):
    ya = BR_Y0 + (BR_Y1 - BR_Y0) * (k / N_B)
    yb = BR_Y0 + (BR_Y1 - BR_Y0) * ((k + 1) / N_B)
    zat, zbt = br_top_z(ya), br_top_z(yb)
    zab, zbb = br_arch_z(ya), br_arch_z(yb)
    b_plat.quad_prism_x([(ya, zab), (yb, zbb), (yb, zbt), (ya, zat)], X_AXIS - BR_HW, X_AXIS + BR_HW)
    for sx in (-BR_HW + 0.14, BR_HW - 0.14):
        b_plat.quad_prism_x([(ya, zat-0.04), (yb, zbt-0.04), (yb, zbt+0.78), (ya, zat+0.78)], X_AXIS + sx - 0.09, X_AXIS + sx + 0.09)
        b_plat.quad_prism_x([(ya, zbt+0.76), (yb, zbt+0.76), (yb, zbt+0.86), (ya, zat+0.86)], X_AXIS + sx - 0.13, X_AXIS + sx + 0.13)
for k in range(7):
    py = BR_Y0 + (BR_Y1 - BR_Y0) * (k / 6.0)
    pz = br_top_z(py)
    for sx in (-BR_HW + 0.14, BR_HW - 0.14):
        b_plat.box(X_AXIS+sx-0.11, X_AXIS+sx+0.11, py-0.11, py+0.11, pz, pz+1.04)
        b_plat.sphere(X_AXIS+sx, py, pz+1.10, 0.10, 0.10, 0.10, sub=1)

b_plat.finalize(); b_water.finalize()

# ==============================================================================
# 6. BUILD 02 & 04 & 05: 底层与上层深翠绿柱廊、苏式彩画、斗栱、褐黑隔扇与防火墙
# ==============================================================================
b_col_g  = Batch("深翠绿漆_上下层檐柱与廊栏", COL_02, MAT_COL_GREEN, smooth=True)
b_base_s = Batch("汉白玉_柱础",              COL_02, MAT_MARBLE)
b_beam_s = Batch("冷色青绿苏式彩画额枋",     COL_02, MAT_BEAM_SUSHI)
b_dg_b   = Batch("斗栱_石青彩饰与平板枋",    COL_02, MAT_DG_BLUE)
b_dg_g   = Batch("斗栱_石绿彩饰与撩檐枋",    COL_02, MAT_DG_GREEN)
b_gold   = Batch("典雅贴金_匾框与雀替",      COL_04, MAT_GOLD_SUB)
b_plaque = Batch("乾隆御书_文源阁匾面",      COL_04, MAT_PLAQUE)

b_brick  = Batch("水磨丝缝_防火山墙与槛墙",  COL_05, MAT_BRICK)
b_wood   = Batch("褐黑色_隔扇门窗与格心",    COL_05, MAT_DARK_WOOD)
b_paper  = Batch("糊窗素纸",                 COL_05, MAT_PAPER)
b_dark   = Batch("阁内暗影与封护檐板",       COL_05, MAT_DARK_IN)

def add_col(x, y, z0, z1, r=0.22, has_base=True):
    if has_base:
        b_base_s.box(x-r*1.35, x+r*1.35, y-r*1.35, y+r*1.35, z0, z0+0.12)
        b_base_s.cyl(x, y, z0+0.11, z0+0.22, r*1.20, r*1.05, segs=12)
        b_col_g.cyl(x, y, z0+0.20, z1, r, r*0.95, segs=14)
    else:
        b_col_g.cyl(x, y, z0, z1, r, r*0.95, segs=14)

def add_dougong_y(xc, yc, z0, sy):
    b_dg_b.box(xc-0.12, xc+0.12, yc-0.12, yc+0.12, z0, z0+0.12)
    b_dg_g.box(xc-0.05, xc+0.05, yc+sy*0.36, yc-sy*0.24, z0+0.12, z0+0.24)
    b_dg_b.box(xc-0.30, xc+0.30, yc-0.05, yc+0.05, z0+0.12, z0+0.23)
    b_dg_b.box(xc-0.05, xc+0.05, yc+sy*0.62, yc-sy*0.32, z0+0.28, z0+0.40)
    b_dg_g.box(xc-0.46, xc+0.46, yc-0.05, yc+0.05, z0+0.28, z0+0.39)
    b_dg_g.box(xc-0.045, xc+0.045, yc+sy*0.78, yc-sy*0.36, z0+0.42, z0+0.54)
    b_dg_b.box(xc-0.48, xc+0.48, yc+sy*0.56-0.05, yc+sy*0.56+0.05, z0+0.44, z0+0.56)

def add_dougong_x(xc, yc, z0, sx):
    b_dg_b.box(xc-0.12, xc+0.12, yc-0.12, yc+0.12, z0, z0+0.12)
    b_dg_g.box(xc+sx*0.36, xc-sx*0.24, yc-0.05, yc+0.05, z0+0.12, z0+0.24)
    b_dg_b.box(xc-0.05, xc+0.05, yc-0.30, yc+0.30, z0+0.12, z0+0.23)
    b_dg_b.box(xc+sx*0.62, xc-sx*0.32, yc-0.05, yc+0.05, z0+0.28, z0+0.40)
    b_dg_g.box(xc-0.05, xc+0.05, yc-0.46, yc+0.46, z0+0.28, z0+0.39)
    b_dg_g.box(xc+sx*0.78, xc-sx*0.36, yc-0.045, yc+0.045, z0+0.42, z0+0.54)
    b_dg_b.box(xc+sx*0.56-0.05, xc+sx*0.56+0.05, yc-0.48, yc+0.48, z0+0.44, z0+0.56)

# 1F & 2F Columns + Beams + Dougong (2F recessed slightly 0.25m on front/back for stately layered taper)
Y2_EAVE = Y_EAVE - 0.35
X2_HALF = X_HALF - 0.35
X2_COLS = [x * (X2_HALF / X_HALF) for x in X_COLS]

for x in X_COLS:
    add_col(x, -Y_EAVE, Z_PLAT, Z_1F_TOP, r=0.22, has_base=True)
    add_col(x,  Y_EAVE, Z_PLAT, Z_1F_TOP, r=0.22, has_base=True)
for y in (-Y_EAVE*0.5, 0.0, Y_EAVE*0.5):
    add_col(-X_HALF, y, Z_PLAT, Z_1F_TOP, r=0.22, has_base=True)
    add_col( X_HALF, y, Z_PLAT, Z_1F_TOP, r=0.22, has_base=True)

for x in X2_COLS:
    add_col(x, -Y2_EAVE, Z_2F_BASE, Z_2F_TOP, r=0.19, has_base=False)
    add_col(x,  Y2_EAVE, Z_2F_BASE, Z_2F_TOP, r=0.19, has_base=False)
for y in (-Y2_EAVE*0.5, 0.0, Y2_EAVE*0.5):
    add_col(-X2_HALF, y, Z_2F_BASE, Z_2F_TOP, r=0.19, has_base=False)
    add_col( X2_HALF, y, Z_2F_BASE, Z_2F_TOP, r=0.19, has_base=False)

# 1F & 2F Su-style painted architraves + dougong bands
def build_eave_band(x_list, x_h, y_e, z_top, dg_z0, is_2f=False):
    z_af0 = z_top - 0.46
    for sgn, sy in [(-1.0, -y_e), (1.0, y_e)]:
        b_col_g.box(-x_h-0.22, x_h+0.22, sy-0.18, sy+0.18, z_af0, z_top)
        b_dg_g.box(-x_h-0.16, x_h+0.16, sy-0.15, sy+0.15, z_af0-0.26, z_af0-0.02)
        yf = sy + sgn * 0.195
        for i in range(6):
            xa, xb = x_list[i], x_list[i+1]
            if sgn < 0:
                b_beam_s.uv_quad((xa, yf, z_af0), (xb, yf, z_af0), (xb, yf, z_top), (xa, yf, z_top), 0, 1, 0, 1)
            else:
                b_beam_s.uv_quad((xb, yf, z_af0), (xa, yf, z_af0), (xa, yf, z_top), (xb, yf, z_top), 0, 1, 0, 1)
            if (xb - xa) > 2.2:
                b_gold.box(xa+0.20, xa+0.68, sy-0.12, sy+0.12, z_af0-0.30, z_af0-0.02)
                b_gold.box(xb-0.68, xb-0.20, sy-0.12, sy+0.12, z_af0-0.30, z_af0-0.02)
    for sgn, sx in [(-1.0, -x_h), (1.0, x_h)]:
        b_col_g.box(sx-0.18, sx+0.18, -y_e-0.22, y_e+0.22, z_af0, z_top)
        b_dg_g.box(sx-0.15, sx+0.15, -y_e-0.16, y_e+0.16, z_af0-0.26, z_af0-0.02)
        xf = sx + sgn * 0.195
        for ya, yb in [(-y_e, -y_e*0.5), (-y_e*0.5, 0.0), (0.0, y_e*0.5), (y_e*0.5, y_e)]:
            if sgn > 0: b_beam_s.uv_quad((xf, ya, z_af0), (xf, yb, z_af0), (xf, yb, z_top), (xf, ya, z_top), 0, 1, 0, 1)
            else:       b_beam_s.uv_quad((xf, yb, z_af0), (xf, ya, z_af0), (xf, ya, z_top), (xf, yb, z_top), 0, 1, 0, 1)
    # 平板枋 + solid backing + 撩檐枋
    b_dg_b.box(-x_h-0.24, x_h+0.24, -y_e-0.24, y_e+0.24, z_top, dg_z0)
    b_dark.box(-x_h-0.06, x_h+0.06, -y_e-0.06, y_e+0.06, dg_z0, dg_z0 + 0.72)
    b_dg_g.box(-x_h-0.66, x_h+0.66, -y_e-0.66, y_e+0.66, dg_z0+0.48, dg_z0+0.62)
    # Dougong clusters
    dg_xs = list(x_list)
    for i in range(6):
        nm = 2 if (x_list[i+1]-x_list[i]) > 4.4 else (1 if (x_list[i+1]-x_list[i]) > 2.5 else 0)
        for k in range(1, nm+1):
            dg_xs.append(x_list[i] + (x_list[i+1]-x_list[i])*k/(nm+1))
    for dx in dg_xs:
        add_dougong_y(dx, -y_e, dg_z0, -1.0)
        add_dougong_y(dx,  y_e, dg_z0, +1.0)
    for dy in (-y_e*0.5, 0.0, y_e*0.5):
        add_dougong_x(-x_h, dy, dg_z0, -1.0)
        add_dougong_x( x_h, dy, dg_z0, +1.0)

build_eave_band(X_COLS,  X_HALF,  Y_EAVE,  Z_1F_TOP, Z_1F_TOP + 0.12, is_2f=False)
build_eave_band(X2_COLS, X2_HALF, Y2_EAVE, Z_2F_TOP, Z_2F_TOP + 0.12, is_2f=True)

# 2F Verandah Floor & Dark-Green Wooden Balustrade (平坐廊栏)
b_dark.box(-X2_HALF-0.4, X2_HALF+0.4, -Y2_EAVE-0.4, Y2_EAVE+0.4, Z_2F_BASE-0.18, Z_2F_BASE+0.04)
for sgn, sy in [(-1.0, -Y2_EAVE+0.04), (1.0, Y2_EAVE-0.04)]:
    b_col_g.box(-X2_HALF, X2_HALF, sy-0.06, sy+0.06, Z_2F_BASE+0.78, Z_2F_BASE+0.88)
    b_col_g.box(-X2_HALF, X2_HALF, sy-0.05, sy+0.05, Z_2F_BASE+0.12, Z_2F_BASE+0.20)
    for k in range(36):
        rx = -X2_HALF + 2.0*X2_HALF*(k/35.0)
        b_wood.box(rx-0.03, rx+0.03, sy-0.04, sy+0.04, Z_2F_BASE+0.18, Z_2F_BASE+0.80)
for sx in (-X2_HALF+0.04, X2_HALF-0.04):
    b_col_g.box(sx-0.06, sx+0.06, -Y2_EAVE, Y2_EAVE, Z_2F_BASE+0.78, Z_2F_BASE+0.88)
    b_col_g.box(sx-0.05, sx+0.05, -Y2_EAVE, Y2_EAVE, Z_2F_BASE+0.12, Z_2F_BASE+0.20)

# 乾隆御书「文源阁」鎏金前倾悬匾 (centered under upper eave over the grand central bay!)
X2_AXIS = 0.5 * (X2_COLS[3] + X2_COLS[4])
ang_p = math.radians(11.0)
rot_p = Matrix.Translation((X2_AXIS, -Y2_EAVE - 0.56, Z_2F_TOP - 0.36)) @ Matrix.Rotation(ang_p, 4, 'X')
pw, ph, pth = 2.25, 1.02, 0.10
bmesh.ops.create_cube(b_gold.bm, size=1.0, matrix=rot_p @ Matrix.Translation((0, pth*0.5, 0)) @ Matrix.Diagonal((pw+0.14, pth, ph+0.14, 1.0)))
def _pp(lx, ly, lz):
    v = rot_p @ Vector((lx, ly, lz))
    return (v.x, v.y, v.z)
b_plaque.uv_quad(_pp(-pw*0.5,-0.008,-ph*0.5), _pp(pw*0.5,-0.008,-ph*0.5), _pp(pw*0.5,-0.008,ph*0.5), _pp(-pw*0.5,-0.008,ph*0.5), 0, 1, 0, 1)

# 1F & 2F Solid Water-Polished Firebrick Gable/Rear Walls + Dark-Brown Lattice Doors & Windows!
# East, West & Rear solid fire-resistant brick walls (藏书楼厚实防火山墙!)
for sx in (-X_HALF + 0.18, X_HALF - 0.18):
    b_brick.box(sx-0.24, sx+0.24, Y_FRONT_WALL, Y_REAR_WALL, Z_PLAT, Z_1F_TOP)
for sx in (-X2_HALF + 0.18, X2_HALF - 0.18):
    b_brick.box(sx-0.22, sx+0.22, Y_FRONT_WALL+0.25, Y_REAR_WALL-0.25, Z_2F_BASE, Z_2F_TOP)

# Narrow West Staircase Bay (Bay 0): solid firebrick front enclosure with small scholarly upper transom window!
b_brick.box(X_COLS[0], X_COLS[1], Y_FRONT_WALL-0.22, Y_FRONT_WALL+0.22, Z_PLAT, Z_1F_TOP)
b_brick.box(X2_COLS[0], X2_COLS[1], Y_FRONT_WALL+0.05, Y_FRONT_WALL+0.45, Z_2F_BASE, Z_2F_TOP)
b_brick.box(X_COLS[0], X_COLS[-1], Y_REAR_WALL-0.22, Y_REAR_WALL+0.22, Z_PLAT, Z_1F_TOP)
b_brick.box(X2_COLS[0], X2_COLS[-1], Y_REAR_WALL-0.45, Y_REAR_WALL-0.05, Z_2F_BASE, Z_2F_TOP)

def add_library_bay(xa, xb, yp, z0, z1, is_door=False, n_leaves=4):
    # Upper spandrel & framing
    b_wood.box(xa, xb, yp-0.16, yp+0.16, z1-0.42, z1)
    z_top = z1 - 0.42
    z_bot = z0 if is_door else (z0 + 1.02)
    if not is_door:
        b_brick.box(xa, xb, yp-0.20, yp+0.20, z0, z_bot)
    b_wood.box(xa, xb, yp-0.11, yp+0.11, z_bot, z_bot+0.09)
    b_wood.box(xa, xb, yp-0.11, yp+0.11, z_top-0.09, z_top)
    b_paper.box(xa+0.08, xb-0.08, yp+0.02, yp+0.04, z_bot+0.08, z_top-0.08)
    b_dark.box(xa+0.06, xb-0.06, yp+0.08, yp+0.14, z_bot+0.08, z_top-0.08)
    lw = (xb - xa - 0.16) / n_leaves
    z_tr = z_top - 0.56
    b_wood.box(xa, xb, yp-0.09, yp+0.09, z_tr, z_tr+0.08)
    for k in range(n_leaves):
        lx0 = xa + 0.08 + k * lw
        lx1 = lx0 + lw
        xm = 0.5 * (lx0 + lx1)
        b_wood.box(lx0, lx0+0.045, yp-0.06, yp+0.04, z_bot, z_top)
        b_wood.box(lx1-0.045, lx1, yp-0.06, yp+0.04, z_bot, z_top)
        z_gx0 = (z_bot + 0.92) if is_door else (z_bot + 0.09)
        if is_door:
            b_wood.box(lx0+0.04, lx1-0.04, yp-0.04, yp+0.04, z_bot+0.09, z_gx0)
        b_wood.box(xm-0.014, xm+0.014, yp-0.03, yp+0.02, z_gx0, z_tr)
        for r in range(3):
            zr = z_gx0 + (z_tr - z_gx0) * ((r + 0.5) / 3.0)
            b_wood.box(lx0+0.04, lx1-0.04, yp-0.03, yp+0.02, zr-0.012, zr+0.012)
            za = z_gx0 + (z_tr - z_gx0) * (r / 3.0)
            zb = z_gx0 + (z_tr - z_gx0) * ((r + 1) / 3.0)
            b_wood.line_rod((lx0+0.05, yp-0.015, za+0.02), (lx1-0.05, yp-0.015, zb-0.02), 0.011, segs=4)
            b_wood.line_rod((lx1-0.05, yp-0.015, za+0.02), (lx0+0.05, yp-0.015, zb-0.02), 0.011, segs=4)

# 1F South Bays 1..5 (Central bay 3 = 6-leaf doors; bays 2 & 4 = 4-leaf doors; bays 1 & 5 = brick sill + lattice windows)
for i in range(1, 6):
    xa, xb = X_COLS[i] + 0.18, X_COLS[i+1] - 0.18
    add_library_bay(xa, xb, Y_FRONT_WALL, Z_PLAT, Z_1F_TOP, is_door=(i in (2, 3, 4)), n_leaves=(6 if i == 3 else 4))
# 2F South Bays 1..5 (Full scholarly upper-floor lattice doors/windows opening onto 2F veranda!)
for i in range(1, 6):
    xa, xb = X2_COLS[i] + 0.16, X2_COLS[i+1] - 0.16
    add_library_bay(xa, xb, Y_FRONT_WALL + 0.25, Z_2F_BASE, Z_2F_TOP, is_door=(i == 3), n_leaves=(6 if i == 3 else 4))

b_col_g.finalize(); b_base_s.finalize(); b_beam_s.finalize(); b_dg_b.finalize(); b_dg_g.finalize()
b_gold.finalize(); b_plaque.finalize(); b_brick.finalize(); b_wood.finalize(); b_paper.finalize(); b_dark.finalize()

# ==============================================================================
# 7. BUILD 03 & 06: 黑琉璃瓦绿剪边重檐下檐（腰檐）+ 重檐歇山大屋顶!
# ==============================================================================
b_blk_low = Batch("黑琉璃瓦_下层腰檐坡面",     COL_03, MAT_BLACK_TILE, smooth=True)
b_grn_low = Batch("绿琉璃剪边_下层腰檐边与戗脊", COL_03, MAT_GREEN_TILE)

b_blk_up  = Batch("黑琉璃瓦_上层重檐歇山大顶", COL_06, MAT_BLACK_TILE, smooth=True)
b_ribs_up = Batch("黑琉璃瓦_上层瓦垄",         COL_06, MAT_BLACK_TILE)
b_grn_up  = Batch("绿琉璃剪边_檐口正脊垂脊脊兽", COL_06, MAT_GREEN_TILE)
b_gable_u = Batch("上层山花板",                COL_06, MAT_DARK_WOOD)

# --- LOWER WAIST EAVE (重檐下檐, covering the hidden mezzanine Z_1F_TOP+0.35 -> Z_2F_BASE+0.02) ---
OH_L = PARAMS["eave_oh_low"]
LX_IN, LY_IN   = X2_HALF - 0.15, Y2_EAVE - 0.15
LX_OUT, LY_OUT = X_HALF + OH_L, Y_EAVE + OH_L
LZ_TOP, LZ_BOT = Z_2F_BASE + 0.04, Z_1F_TOP + 0.36
TRIM_FRAC = 0.22  # Outer 22% of eave is gleaming EMERALD GREEN glazed trim (绿剪边)!

# Build 4 trapezoidal sloped skirt planes split cleanly into inner Black Glaze (0..0.78) + outer Emerald Green Trim (0.78..1.0)!
def add_skirt_zone(batch, u0, u1, thick=0.14):
    def p_ring(u):
        xi = LX_IN + (LX_OUT - LX_IN) * u
        yi = LY_IN + (LY_OUT - LY_IN) * u
        # Gentle Qing concave curve + subtle corner lift
        z_b = LZ_TOP - (LZ_TOP - LZ_BOT) * (u ** 0.84)
        return xi, yi, z_b
    xi0, yi0, z0 = p_ring(u0)
    xi1, yi1, z1 = p_ring(u1)
    # 4 sides (South, North, West, East)
    for sgn in (-1.0, 1.0):
        # South & North skirts
        grid = []
        for u, xi, yi, zb in [(u0, xi0, yi0, z0), (u1, xi1, yi1, z1)]:
            row = []
            for k in range(17):
                tv = -1.0 + 2.0 * (k / 16.0)
                lift = 0.28 * (u ** 1.8) * (abs(tv) ** 3.2)
                row.append((tv * xi, sgn * yi, zb + lift))
            grid.append(row)
        batch.solid_surface(grid, thick)
        # West & East skirts
        grid2 = []
        for u, xi, yi, zb in [(u0, xi0, yi0, z0), (u1, xi1, yi1, z1)]:
            row = []
            for k in range(13):
                tv = -1.0 + 2.0 * (k / 12.0)
                lift = 0.28 * (u ** 1.8) * (abs(tv) ** 3.2)
                row.append((sgn * xi, tv * yi, zb + lift))
            grid2.append(row)
        batch.solid_surface(grid2, thick)

add_skirt_zone(b_blk_low, 0.0, 1.0 - TRIM_FRAC, thick=0.14)
add_skirt_zone(b_grn_low, 1.0 - TRIM_FRAC - 0.02, 1.0, thick=0.15)
# Crisp cylindrical tile ribs along South & North lower waist eaves (下层腰檐瓦垄)
for sgn in (-1.0, 1.0):
    for ir in range(1, 56):
        tv = -1.0 + 2.0 * (ir / 56.0)
        x0 = tv * (LX_IN - 0.1)
        x1 = tv * (LX_OUT - 0.25)
        if abs(x1) > LX_OUT - 0.5: continue
        p_in  = (x0, sgn * LY_IN,  LZ_TOP + 0.03)
        p_mid = (x0 + (x1-x0)*0.75, sgn * (LY_IN + (LY_OUT-LY_IN)*0.75), LZ_TOP - (LZ_TOP-LZ_BOT)*(0.75**0.84) + 0.03)
        b_blk_low.line_rod(p_in, p_mid, 0.036, segs=3)
# 4 Emerald-green corner hip ridges on waist eave (下檐角脊)
for sx in (-1.0, 1.0):
    for sy in (-1.0, 1.0):
        pts = []
        for k in range(9):
            u = k / 8.0
            xi = LX_IN + (LX_OUT - LX_IN) * u
            yi = LY_IN + (LY_OUT - LY_IN) * u
            zb = LZ_TOP - (LZ_TOP - LZ_BOT) * (u ** 0.84) + 0.28 * (u ** 1.8) + 0.10
            pts.append((sx * xi, sy * yi, zb))
        b_grn_low.tube_strip(pts, radius=0.105, sides=4)

# --- UPPER MAIN HIP-AND-GABLE ROOF (上层重檐歇山大顶 · 黑琉璃瓦绿剪边!) ---
UX_EAVE = X2_HALF + PARAMS["eave_oh_up"]   # ~12.97 m
UY_EAVE = Y2_EAVE + PARAMS["eave_oh_up"]   # ~7.86 m
UX_SHAN = X2_HALF - PARAMS["shoushan"]     # ~9.82 m (positive 收山!)
UY_SHAN = 3.20
UZ_EAVE = Z_DG_TOP - 0.16                  # ~11.15 m (clears 撩檐枋 cleanly!)
UZ_RIDGE = UZ_EAVE + PARAMS["roof_rise"]   # ~15.00 m
ULIFT = 0.46

def u_roof_z_base(ay):
    ay = abs(ay)
    t = min(1.0, ay / UY_EAVE)
    # Authentic crisp Qing pitched hip-and-gable catenary curve (sharper peak at ridge, graceful upturned eave!)
    return UZ_RIDGE - PARAMS["roof_rise"] * (1.0 - (1.0 - t) ** 1.55)

def u_corner_lift(ax, ay):
    ty = max(0.0, (abs(ay) - UY_SHAN) / (UY_EAVE - UY_SHAN))
    tx = max(0.0, (abs(ax) - UX_SHAN) / (UX_EAVE - UX_SHAN))
    return (ty ** 1.6) * (tx ** 2.2)

def u_roof_z(x, y):
    return u_roof_z_base(abs(y)) + ULIFT * u_corner_lift(abs(x), abs(y))

def u_hip_x(ay):
    ay = abs(ay)
    if ay <= UY_SHAN: return UX_SHAN
    return UX_SHAN + (UX_EAVE - UX_SHAN) * ((ay - UY_SHAN) / (UY_EAVE - UY_SHAN))

# Split main roof slope cleanly into: Black Glazed Upper Slope (0..0.80 UY_EAVE) + Emerald Green Trim Band (0.80..1.0 UY_EAVE)!
y_split = UY_EAVE * 0.80
y_blk_pts = [y_split * (k / 12.0) for k in range(13)]
y_grn_pts = [y_split - 0.08 + (UY_EAVE - y_split + 0.08) * (k / 4.0) for k in range(5)]

for sgn in (-1.0, 1.0):
    # Inner black glazed slope
    grid_b = []
    for ay in y_blk_pts:
        xl = u_hip_x(ay)
        grid_b.append([((-1.0 + 2.0*jx/28.0)*xl, sgn*ay, u_roof_z((-1.0+2.0*jx/28.0)*xl, sgn*ay)) for jx in range(29)])
    b_blk_up.solid_surface(grid_b, 0.15)
    # Outer emerald-green eave trim band (绿剪边!)
    grid_g = []
    for ay in y_grn_pts:
        xl = u_hip_x(ay)
        grid_g.append([((-1.0 + 2.0*jx/28.0)*xl, sgn*ay, u_roof_z((-1.0+2.0*jx/28.0)*xl, sgn*ay) + 0.015) for jx in range(29)])
    b_grn_up.solid_surface(grid_g, 0.16)
    b_grn_up.tube_strip(grid_g[-1], radius=0.095, sides=4)

# East & West Gable Hips (山撒头: inner black glaze + outer green trim!) + 山花 + 绿琉璃博风/正脊/垂脊/戗脊/脊兽!
for sx in (-1.0, 1.0):
    for batch_g, t0, t1, dz_off in [(b_blk_up, 0.0, 0.72, 0.0), (b_grn_up, 0.70, 1.0, 0.015)]:
        grid = []
        for iu in range(7):
            tu = t0 + (t1 - t0) * (iu / 6.0)
            xa = UX_SHAN + (UX_EAVE - UX_SHAN) * tu
            yl = UY_SHAN + (UY_EAVE - UY_SHAN) * tu
            zc = u_roof_z_base(yl)
            row = []
            for iv in range(15):
                tv = -1.0 + 2.0 * (iv / 14.0)
                row.append((sx * xa, tv * yl, zc + ULIFT * u_corner_lift(xa, yl) * (abs(tv) ** 2.2) + dz_off))
            grid.append(row)
        batch_g.solid_surface(grid, 0.15)
    # Gable triangle panel (山花板) + emerald-green 博风板 & 排山
    sh_pts = [(-UY_SHAN + 2.0*UY_SHAN*(k/16.0), u_roof_z_base(-UY_SHAN + 2.0*UY_SHAN*(k/16.0))) for k in range(17)]
    b_gable_u.quad_prism_x(sh_pts, sx*(UX_SHAN - 0.05), sx*(UX_SHAN - 0.24))
    b_grn_up.tube_strip([(sx*(UX_SHAN + 0.04), py, pz + 0.08) for (py, pz) in sh_pts], radius=0.13, sides=4)
    b_grn_up.tube_strip([(sx*(UX_SHAN + 0.04), -UY_SHAN, u_roof_z_base(UY_SHAN)+0.06),
                         (sx*(UX_SHAN + 0.04),  UY_SHAN, u_roof_z_base(UY_SHAN)+0.06)], radius=0.095, sides=4)
    # Emerald-green glazed 戗脊 (hip ridges) + 脊兽
    for sy in (-1.0, 1.0):
        qj = [(sx*(UX_SHAN+(UX_EAVE-UX_SHAN)*(k/8.0)), sy*(UY_SHAN+(UY_EAVE-UY_SHAN)*(k/8.0)),
               u_roof_z(sx*(UX_SHAN+(UX_EAVE-UX_SHAN)*(k/8.0)), sy*(UY_SHAN+(UY_EAVE-UY_SHAN)*(k/8.0))) + 0.12) for k in range(9)]
        b_grn_up.tube_strip(qj, radius=0.12, sides=4)
        for bi in range(5):
            tu = 0.56 + bi * 0.085
            xa = UX_SHAN + (UX_EAVE - UX_SHAN) * tu
            ya = UY_SHAN + (UY_EAVE - UY_SHAN) * tu
            zb = u_roof_z(sx*xa, sy*ya) + 0.22
            b_grn_up.box(sx*xa-0.065, sx*xa+0.065, sy*ya-0.065, sy*ya+0.065, zb, zb + (0.30 if bi==4 else 0.24))

# Iconic Emerald-Green Glazed Main Ridge (绿琉璃正脊) + Twin Zhengwen Dragon Finials (正吻)!
b_grn_up.box(-UX_SHAN - 0.12, UX_SHAN + 0.12, -0.18, 0.18, UZ_RIDGE - 0.04, UZ_RIDGE + 0.48)
b_grn_up.box(-UX_SHAN - 0.16, UX_SHAN + 0.16, -0.22, 0.22, UZ_RIDGE + 0.44, UZ_RIDGE + 0.56)
for sx in (-1.0, 1.0):
    # Tall sculpted emerald-green 正吻 dragon finial at both ends of main ridge!
    rx = sx * (UX_SHAN - 0.15)
    b_grn_up.box(rx - 0.24, rx + 0.24, -0.20, 0.20, UZ_RIDGE + 0.40, UZ_RIDGE + 1.28)
    b_grn_up.box(rx - sx*0.18 - 0.14, rx - sx*0.18 + 0.14, -0.16, 0.16, UZ_RIDGE + 1.12, UZ_RIDGE + 1.56)

# Crisp cylindrical tile ribs across black upper roof slope
for ir in range(1, 62):
    x = -UX_EAVE + 2.0 * UX_EAVE * (ir / 62.0)
    ax = abs(x)
    if ax >= UX_EAVE - 0.20: continue
    if ax <= UX_SHAN:
        pts_s = [(x, -ay, u_roof_z(x, -ay)+0.04) for ay in y_blk_pts[::3]]
        pts_n = [(x,  ay, u_roof_z(x,  ay)+0.04) for ay in y_blk_pts[::3]]
        b_ribs_up.tube_strip(pts_s, radius=0.042, sides=3)
        b_ribs_up.tube_strip(pts_n, radius=0.042, sides=3)

# Attic closure box strictly below roof underside
b_blk_up.box(-UX_SHAN+0.5, UX_SHAN-0.5, -Y2_EAVE+0.6, Y2_EAVE-0.6, Z_DG_TOP-0.05, Z_DG_TOP+0.25)

b_blk_low.finalize(); b_grn_low.finalize(); b_blk_up.finalize(); b_ribs_up.finalize(); b_grn_up.finalize(); b_gable_u.finalize()

# ==============================================================================
# 8. BUILD 07 标志性房山太湖奇石「玲峰」+ 文源阁御碑（分列池东西端，不遮挡主阁格扇）
# ==============================================================================
b_rock  = Batch("玲峰_房山太湖奇石", COL_07, MAT_TAIHU, smooth=True)
b_stele = Batch("文源阁御碑占位",    COL_07, MAT_MARBLE)

# Sculpted slender 5.2m vertical Taihu scholar rock "Lingfeng" (玲峰) on East flank of front pool
RX, RY = X_AXIS + 8.6, -14.5
b_stele.box(RX-1.25, RX+1.25, RY-1.25, RY+1.25, -0.40, 0.50)
rng_r = random.Random(177502)
rock_lobes = [
    (0.0,  0.0,  0.9, 0.85, 0.72, 0.78),
    (-0.18,0.08, 1.8, 0.62, 0.55, 0.85),
    (0.28,-0.12, 2.6, 0.74, 0.60, 0.88),
    (-0.32,0.12, 3.2, 0.68, 0.58, 0.76),
    (0.14, 0.06, 3.9, 0.92, 0.70, 0.82),
    (-0.22,-0.08,4.6, 0.65, 0.52, 0.68),
    (0.16, 0.0,  5.1, 0.44, 0.36, 0.54),
]
for dx, dy, dz, sx_r, sy_r, sz_r in rock_lobes:
    ret = bmesh.ops.create_icosphere(b_rock.bm, subdivisions=2, radius=1.0)
    for v in ret["verts"]:
        ang = math.atan2(v.co.y, v.co.x)
        n = 0.86 + 0.16 * math.sin(ang * 3.0 + dz) + 0.12 * math.cos(v.co.z * 4.0)
        v.co.x = RX + dx + v.co.x * sx_r * n
        v.co.y = RY + dy + v.co.y * sy_r * n
        v.co.z = 0.42 + dz + v.co.z * sz_r * n

# Imperial Inscribed Stele (文源阁御碑) on West flank of front pool
SX, SY = X_AXIS - 9.2, -14.5
b_stele.box(SX-1.05, SX+1.05, SY-1.05, SY+1.05, -0.40, 0.55)
b_stele.box(SX-0.72, SX+0.72, SY-0.46, SY+0.46, 0.55, 1.02)
b_stele.box(SX-0.50, SX+0.50, SY-0.18, SY+0.18, 1.02, 3.35)
b_stele.box(SX-0.60, SX+0.60, SY-0.24, SY+0.24, 3.35, 3.88)
b_stele.sphere(SX, SY, 3.95, 0.46, 0.22, 0.24, sub=2)

b_rock.finalize(); b_stele.finalize()

# ==============================================================================
# 9. BUILD 09 HERO RENDER BACKDROP (EXCLUDED FROM GLB!)
# ==============================================================================
b_gnd = Batch("渲染用_文源阁青砖庭院", COL_09, MAT_COURTYARD)
b_h1  = Batch("渲染用_园林翠峦",       COL_09, MAT_HILL1, smooth=True)
b_h2  = Batch("渲染用_西山远岫",       COL_09, MAT_HILL2, smooth=True)
# Courtyard ground surrounding the sunken fire-prevention pool (4 clean non-overlapping rectangles around pool!)
b_gnd.box(-220, 220, PY1, 220, -0.25, -0.02)
b_gnd.box(-220, 220, -220, PY0, -0.25, -0.02)
b_gnd.box(-220, -PHX, PY0, PY1, -0.25, -0.02)
b_gnd.box( PHX, 220, PY0, PY1, -0.25, -0.02)

def add_ridge(batch, yc, wx, dy, mh, seed):
    nx, ny = 32, 10
    grid = []
    for j in range(ny+1):
        ty = j / ny
        y = yc - dy*0.5 + dy*ty
        ey = math.sin(ty * math.pi)
        row = []
        for i in range(nx+1):
            tx = i / nx
            x = -wx*0.5 + wx*tx
            ex = math.sin(tx * math.pi) ** 0.7
            w = 0.55 + 0.30*math.sin(tx*math.pi*3.0 + seed) + 0.15*math.cos(tx*math.pi*6.0)
            row.append((x, y, max(0.0, mh * ey * ex * w) - 0.1))
        grid.append(row)
    batch.solid_surface(grid, 1.5)

add_ridge(b_h1, 88.0, 300.0, 70.0, 14.0, 1775)
add_ridge(b_h2, 175.0, 440.0, 100.0, 30.0, 1780)
b_gnd.finalize(); b_h1.finalize(); b_h2.finalize()

# ==============================================================================
# 10. LIGHTING, CAMERAS, GLB EXPORT & OPTIX RENDERS
# ==============================================================================
w = bpy.data.worlds.new("清宫晴日天空")
scene.world = w
w.use_nodes = True
wnt = w.node_tree
wnt.nodes.clear()
wout = wnt.nodes.new("ShaderNodeOutputWorld")
wbg  = wnt.nodes.new("ShaderNodeBackground")
wsky = wnt.nodes.new("ShaderNodeTexSky")
wsky.sky_type = 'MULTIPLE_SCATTERING'
wsky.sun_disc = True
wsky.sun_elevation = math.radians(24.0)
wsky.sun_rotation = math.radians(140.0)
wbg.inputs["Strength"].default_value = 0.82
wnt.links.new(wsky.outputs["Color"], wbg.inputs["Color"])
wnt.links.new(wbg.outputs["Background"], wout.inputs["Surface"])

def add_cam(name, loc, target, ctype='PERSP', lens=34.0, ortho_scale=38.0):
    cd = bpy.data.cameras.new(name)
    cd.type = ctype
    if ctype == 'PERSP': cd.lens = lens
    else: cd.ortho_scale = ortho_scale
    cd.clip_end = 900.0
    co = bpy.data.objects.new(name, cd)
    co.location = Vector(loc)
    co.rotation_euler = (Vector(target) - co.location).to_track_quat('-Z', 'Y').to_euler()
    COL_08.objects.link(co)
    return co

cam_hero    = add_cam("Cam_Hero_文源阁西南全景", (-21.0, -39.5, 9.2),  (0.5, -5.5, 5.4), 'PERSP', lens=34.0)
cam_front   = add_cam("Cam_正南立面",            (0.0,   -58.0, 7.4),  (0.0,  0.0, 7.4), 'ORTHO', ortho_scale=35.5)
cam_side    = add_cam("Cam_正东侧面",            (58.0,   -5.5, 7.4),  (0.0, -5.5, 7.4), 'ORTHO', ortho_scale=35.5)
cam_oblique = add_cam("Cam_西南斜俯视",          (-34.0, -42.0, 26.0), (0.0, -5.5, 5.8), 'ORTHO', ortho_scale=44.5)

blend_out = os.path.join(HERE, "文源阁_精模_v03.blend")
bpy.ops.wm.save_as_mainfile(filepath=blend_out)
print(f"Saved Wenyuange v0.3 blend: {blend_out} | Ridge Z = {UZ_RIDGE:.2f} m")

# Export uncompressed Y-up metric GLB (COL_01..COL_07 only, excluding distant backdrop COL_09!)
bpy.ops.object.select_all(action='DESELECT')
total_tris = 0
for c in (COL_01, COL_02, COL_03, COL_04, COL_05, COL_06, COL_07):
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
print(f"Exported GLB: {glb_out} | Size: {os.path.getsize(glb_out)/(1024*1024):.2f} MB | Triangles: {total_tris:,}")

# Render Hero (2940x1912) + 3 clean views (1920x1200) on RTX OptiX GPU!
raw_dir = os.environ.get("WYG_V03_RAW", os.path.join(HERE, "raw_renders"))
os.makedirs(raw_dir, exist_ok=True)
scene.render.image_settings.file_format = 'PNG'

def set_vis(col, v):
    col.hide_render = not v
    for o in col.objects: o.hide_render = not v

set_vis(COL_09, True)
scene.render.film_transparent = False
scene.render.image_settings.color_mode = 'RGB'
scene.render.resolution_x = 2940
scene.render.resolution_y = 1912
scene.view_settings.exposure = -2.40
scene.cycles.samples = 96
scene.camera = cam_hero
scene.render.filepath = os.path.join(raw_dir, "hero.png")
bpy.ops.render.render(write_still=True)
print("Rendered hero.png (2940x1912)")

set_vis(COL_09, False)
scene.render.film_transparent = True
scene.render.image_settings.color_mode = 'RGBA'
scene.render.resolution_x = 1920
scene.render.resolution_y = 1200
scene.view_settings.exposure = -2.30
scene.cycles.samples = 64
for name, cam in [("front", cam_front), ("side", cam_side), ("oblique", cam_oblique)]:
    scene.camera = cam
    scene.render.filepath = os.path.join(raw_dir, f"{name}.png")
    bpy.ops.render.render(write_still=True)
    print(f"Rendered {name}.png (1920x1200)")
print("WENYUANGE V03 COMPLETE!")
