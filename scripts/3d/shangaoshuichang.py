"""
圆明园「山高水长 · 引见楼」三维数字复原精建脚本（v0.3 · 米制交付版）
Software: Blender 5.3.0 (Python / bmesh parametric build)
License:  MIT (script) / CC BY-SA 4.0 (rendered imagery & GLB model)

Coordinate System & Scale:
- Metric (1.0 unit = 1.0 meter), Blender Z-up (exported to glTF/GLB as Y-up)
- Origin (0, 0, 0) = exact center of the stone platform footprint at ground level (Z = 0)
- West (front facade) = -X, East (rear) = +X, North = +Y, South = -Y, Up = +Z
- Working scale estimation: 1 average bay = 3.60 m (central bay 明间 4.32 m, side bays 次间 3.60 m, end bays 尽间 3.24 m)
  Total facade length (9 bays) = 32.40 m; total column depth (4 rows, front/rear galleries) = 11.16 m.
  All absolute meter values are proportional estimates (no Yangshi Lei 018-7/018-4-1 original surveys available).
"""

import os
import math
import bpy
import bmesh
from mathutils import Vector, Matrix

# ==============================================================================
# 1. PARAMETRIC DIMENSIONS (METERS)
# ==============================================================================

S = 3.60  # 1 average bay = 3.60 m (estimated Qing official scale)

# Platform footprint centered EXACTLY at X=0, Y=0, Z=0
PLAT_HALF_X = 8.30    # Total platform depth = 16.60 m (X in [-8.30, +8.30])
PLAT_HALF_Y = 18.10   # Total platform length = 36.20 m (Y in [-18.10, +18.10])
Z_TUCHEN    = 0.18    # Tier 1: 土衬
Z_DOUBAN    = 1.30    # Tier 2: 陡板
Z_PLAT      = 1.52    # Tier 3: 阶条石 top (total platform H = 1.52 m ≈ 0.422 bays)

# Building column grid center offset so West terrace is deeper (4.02 m) than East (1.42 m)
XC = 1.30  # Building symmetry center X = +1.30 m

# 9 Bays (10 column Y positions, total = 32.40 m)
Y_COLS = [y * S for y in (-4.50, -3.60, -2.60, -1.60, -0.60, 0.60, 1.60, 2.60, 3.60, 4.50)]
Y_END  = 4.50 * S  # 16.20 m

# 4-row column X offsets relative to XC (7-purlin front/rear galleries)
DX_EAVE = 1.55 * S   # 5.58 m -> West col X = -4.28 m, East col X = +6.88 m (depth = 11.16 m)
DX_GOLD = 0.95 * S   # 3.42 m -> West wall X = -2.12 m, East wall X = +4.72 m (gallery c-to-c = 2.16 m)

# West Central Steps (垂带踏跺)
STEP_INNER_HY = 0.60 * S   # 2.16 m (matches central bay 明间 = 4.32 m)
CHUIDAI_W     = 0.44       # Width of each 垂带 stone
STEP_OUTER_HY = STEP_INNER_HY + CHUIDAI_W  # 2.60 m
STEP_COUNT    = 6
STEP_TREAD    = 0.34       # 6 * 0.34 = 2.04 m -> west toe at X = -10.34 m
STEP_RISER    = Z_PLAT / (STEP_COUNT + 1)  # 0.2171 m

# Story 1 (首层)
Z_1F_BASE_TOP = Z_PLAT + 0.22     # 1.74 m
Z_1F_TOP      = Z_PLAT + 3.64     # 5.16 m (1F col H = 3.64 m ≈ 1.011 bays)
D_1F_EAVE     = 0.39              # H/D = 9.33
D_1F_GOLD     = 0.40

# Floor / Pingzuo band (二层平坐楼板)
Z_2F_FLOOR    = Z_1F_TOP + 0.32   # 5.48 m

# Waist Eave (06c 层间腰檐 · 默认开启，独立可开关)
WAIST_OH_X    = 1.30              # 0.361 bays overhang beyond eave col axis
WAIST_OH_Y    = 1.30
WAIST_DX_EAVE = DX_EAVE + WAIST_OH_X  # 6.88 m
WAIST_Y_EAVE  = Y_END + WAIST_OH_Y    # 17.50 m
WAIST_Z_TOP   = Z_2F_FLOOR            # 5.48 m
WAIST_Z_EAVE  = 4.96
WAIST_LIFT    = 0.15

# Story 2 (上层)
Z_2F_TOP      = Z_2F_FLOOR + 3.10 # 8.58 m (2F col H = 3.10 m ≈ 0.861 bays; 2F/1F = 0.852)
D_2F_EAVE     = 0.345             # H/D = 8.99
D_2F_GOLD     = 0.36

# Upper Dougong & Eave Frieze
Z_DG_BOT      = Z_2F_TOP          # 8.58 m
Z_DG_TOP      = Z_2F_TOP + 0.34   # 8.92 m

# Upper Roll-Top Hip-and-Gable Roof (卷棚歇山)
ROOF_OH_X     = 2.05              # 0.569 bays overhang beyond eave col axis (lower:upper = 0.634 : 1)
ROOF_OH_Y     = 2.08              # 0.578 bays
ROOF_DX_EAVE  = DX_EAVE + ROOF_OH_X   # 7.63 m (total roof depth = 15.26 m)
ROOF_Y_EAVE   = Y_END + ROOF_OH_Y     # 18.28 m (total roof length = 36.56 m)

# Refined Qing 收山 (inward from end column Y=16.20 m): 1.00 m ≈ 0.278 bays (closer to Qing convention!)
SHOUSHE_IN    = 1.00
Y_SHANHUA     = Y_END - SHOUSHE_IN    # 15.20 m (gable hip depth = 3.08 m)

# C1-continuous roll-top Jujia profile
ROOF_X_ARCH   = 1.36              # Arch half-width (total arch 2.72 m = 17.8% of roof depth)
ROOF_S_TOP    = 0.62              # 31.8 deg at arch tangent
ROOF_S_EAVE   = 0.36              # 19.8 deg at eave tip
ROOF_Z_EAVE   = 8.50              # Mid-span upper surface Z
ROOF_LIFT     = 0.38              # Corner sweep lift (起翘)
ROOF_THICK    = 0.13

_L_SLOPE = ROOF_DX_EAVE - ROOF_X_ARCH  # 6.27 m
_DZ_ARCH = 0.5 * ROOF_S_TOP * ROOF_X_ARCH  # 0.4216 m
_DZ_SLOPE = 0.5 * (ROOF_S_TOP + ROOF_S_EAVE) * _L_SLOPE  # 3.0723 m
ROOF_Z_RIDGE = ROOF_Z_EAVE + _DZ_ARCH + _DZ_SLOPE  # 11.9939 m (~12.0 m!)
ROOF_X_SHANHUA = 2.95             # Half-width of 山花 base

def roof_z_base(adx):
    """C1-smooth Z height for distance adx = |x - XC| from building center."""
    adx = abs(adx)
    if adx <= ROOF_X_ARCH:
        k = ROOF_S_TOP / (2.0 * ROOF_X_ARCH)
        return ROOF_Z_RIDGE - k * (adx * adx)
    u = adx - ROOF_X_ARCH
    z_t = ROOF_Z_RIDGE - _DZ_ARCH
    return z_t - ROOF_S_TOP * u + 0.5 * (ROOF_S_TOP - ROOF_S_EAVE) * (u * u) / _L_SLOPE

ROOF_Z_SHANHUA_BOT = roof_z_base(ROOF_X_SHANHUA)

def corner_lift(adx, ay):
    tx = max(0.0, (abs(adx) - ROOF_X_SHANHUA) / (ROOF_DX_EAVE - ROOF_X_SHANHUA))
    ty = max(0.0, (abs(ay) - Y_SHANHUA) / (ROOF_Y_EAVE - Y_SHANHUA))
    return (tx ** 1.6) * (ty ** 2.2)

def roof_z_world(x, y):
    return roof_z_base(abs(x - XC)) + ROOF_LIFT * corner_lift(abs(x - XC), abs(y))

def hip_y_lim(adx):
    adx = abs(adx)
    if adx <= ROOF_X_SHANHUA:
        return Y_SHANHUA
    t = (adx - ROOF_X_SHANHUA) / (ROOF_DX_EAVE - ROOF_X_SHANHUA)
    return Y_SHANHUA + (ROOF_Y_EAVE - Y_SHANHUA) * t

def waist_z(t_out, t_along):
    z = WAIST_Z_TOP - (WAIST_Z_TOP - WAIST_Z_EAVE) * (1.22 * t_out - 0.22 * t_out * t_out)
    return z + WAIST_LIFT * (t_out ** 1.5) * (t_along ** 2.4)

# ==============================================================================
# 2. CLEAN SCENE, METRIC UNITS & PROCEDURAL PBR MATERIALS
# ==============================================================================

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.name = "山高水长 · 引见楼精模 v0.3"
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 1.0
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = 64
scene.cycles.use_denoising = True
scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - Medium High Contrast'
scene.view_settings.exposure = -2.35

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
TEX_DIR = os.path.join(SCRIPT_DIR, "shangaoshuichang_textures")

def make_col(name):
    col = bpy.data.collections.new(name)
    scene.collection.children.link(col)
    return col

COL_01  = make_col("01 台基与踏跺")
COL_01B = make_col("01b 近景青砖基底")
COL_02  = make_col("02 首层大木柱梁")
COL_03  = make_col("03 上层大木与斗栱")
COL_04  = make_col("04 门窗隔扇与山墙")
COL_05  = make_col("05 石栏杆与木栏杆")
COL_06  = make_col("06 卷棚歇山大屋顶")
COL_06C = make_col("06c 层间腰檐 · 可开关")
COL_07  = make_col("07 审阅与渲染相机")
COL_09  = make_col("09 远景场地与山水环境 · 渲染用")

def load_packed_image(fname):
    p = os.path.join(TEX_DIR, fname)
    img = bpy.data.images.load(p, check_existing=True)
    img.pack()
    return img

def make_pbr_mat(name, base_color, roughness=0.75, metallic=0.0, tex_file=None, tex_scale=1.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if tex_file:
        tex_img = nt.nodes.new("ShaderNodeTexImage")
        tex_img.image = load_packed_image(tex_file)
        if tex_scale != 1.0:
            tc = nt.nodes.new("ShaderNodeTexCoord")
            mp = nt.nodes.new("ShaderNodeMapping")
            mp.inputs["Scale"].default_value = (tex_scale, tex_scale, tex_scale)
            nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
            nt.links.new(mp.outputs["Vector"], tex_img.inputs["Vector"])
        nt.links.new(tex_img.outputs["Color"], bsdf.inputs["Base Color"])
    return mat

# Qing Imperial Garden Palette (calibrated for physical sky + AgX & glTF <model-viewer>)
MAT_STONE      = make_pbr_mat("清青白石_台基栏杆", (0.76, 0.74, 0.70), roughness=0.76, tex_file="limestone_grain.png")
MAT_PAVING     = make_pbr_mat("清青砖墁地",       (0.42, 0.42, 0.40), roughness=0.86, tex_file="qing_brick_paving.png")
MAT_GRAY_WALL  = make_pbr_mat("磨砖灰白山墙",     (0.58, 0.57, 0.54), roughness=0.88, tex_file="gray_wall_brick.png")
MAT_TILE_DARK  = make_pbr_mat("青灰筒瓦屋面",     (0.115, 0.125, 0.138), roughness=0.52)
MAT_TILE_RIDGE = make_pbr_mat("灰瓦脊兽与博风",   (0.165, 0.175, 0.188), roughness=0.58)
MAT_CRIMSON    = make_pbr_mat("朱红漆木构",       (0.28, 0.048, 0.036), roughness=0.40)
MAT_DARK_WOOD  = make_pbr_mat("深枣红隔扇框",     (0.19, 0.036, 0.028), roughness=0.44)
MAT_EAVE_GREEN = make_pbr_mat("檐下青绿椽飞",     (0.085, 0.185, 0.165), roughness=0.68)
MAT_DOUGONG    = make_pbr_mat("斗栱青绿彩饰",     (0.095, 0.225, 0.195), roughness=0.55)
MAT_BEAM_PAINT = make_pbr_mat("青绿金线彩画额枋", (0.12, 0.26, 0.24), roughness=0.54, tex_file="painted_beam_band.png")
MAT_GOLD       = make_pbr_mat("贴金装饰线",       (0.74, 0.54, 0.20), roughness=0.34, metallic=0.72)
MAT_WINDOW_BG  = make_pbr_mat("窗纸与室内暗影",   (0.11, 0.12, 0.12), roughness=0.48)
MAT_WINDOW_PPR = make_pbr_mat("糊窗素纸",         (0.64, 0.60, 0.53), roughness=0.80)
MAT_PLAQUE     = make_pbr_mat("匾额_山高水长",    (0.08, 0.14, 0.26), roughness=0.36, tex_file="plaque_shangao.png")
MAT_GABLE_WOOD = make_pbr_mat("山花木板",         (0.42, 0.34, 0.26), roughness=0.72)

# Landscape context materials (09 only, excluded from GLB)
MAT_COURTYARD  = make_pbr_mat("远景演武场地面",   (0.46, 0.44, 0.40), roughness=0.92, tex_file="qing_brick_paving.png")
MAT_GRASS_HILL = make_pbr_mat("东侧连岗草坡",     (0.16, 0.22, 0.12), roughness=0.95)
MAT_PINE       = make_pbr_mat("园林松柏树冠",     (0.08, 0.14, 0.08), roughness=0.92)
MAT_TRUNK      = make_pbr_mat("树干",             (0.18, 0.13, 0.09), roughness=0.92)
MAT_WATER      = make_pbr_mat("西侧河流水面",     (0.12, 0.20, 0.24), roughness=0.12)

# ==============================================================================
# 3. BATCHED BMESH BUILDER (LOW POLY, CLEAN BOX-PROJECTED UVS, ZERO OVERHEAD)
# ==============================================================================

class MeshBatch:
    """Collects primitives into one clean bmesh with world-scale box UVs."""
    def __init__(self, name, col, mat, uv_scale=0.35, smooth=False):
        self.name = name
        self.col = col
        self.mat = mat
        self.uv_scale = uv_scale
        self.smooth = smooth
        self.bm = bmesh.new()

    def add_box(self, x0, x1, y0, y1, z0, z1):
        xa, xb = min(x0, x1), max(x0, x1)
        ya, yb = min(y0, y1), max(y0, y1)
        za, zb = min(z0, z1), max(z0, z1)
        if (xb - xa) < 1e-5 or (yb - ya) < 1e-5 or (zb - za) < 1e-5:
            return
        cx, cy, cz = (xa + xb) * 0.5, (ya + yb) * 0.5, (za + zb) * 0.5
        mat = Matrix.Translation((cx, cy, cz)) @ Matrix.Diagonal((xb - xa, yb - ya, zb - za, 1.0))
        bmesh.ops.create_cube(self.bm, size=1.0, matrix=mat)

    def add_cyl(self, x, y, z0, z1, r_bot, r_top, segs=16):
        h = z1 - z0
        if h < 1e-5:
            return
        mat = Matrix.Translation((x, y, (z0 + z1) * 0.5))
        bmesh.ops.create_cone(
            self.bm, cap_ends=True, cap_tris=False, segments=segs,
            radius1=r_bot, radius2=r_top, depth=h, matrix=mat
        )

    def add_prism_y(self, xz_pts, y0, y1):
        ya, yb = min(y0, y1), max(y0, y1)
        vf = [self.bm.verts.new((x, ya, z)) for (x, z) in xz_pts]
        vb = [self.bm.verts.new((x, yb, z)) for (x, z) in xz_pts]
        n = len(xz_pts)
        self.bm.faces.new(vf)
        self.bm.faces.new(list(reversed(vb)))
        for i in range(n):
            j = (i + 1) % n
            self.bm.faces.new([vf[i], vf[j], vb[j], vb[i]])

    def add_prism_x(self, yz_pts, x0, x1):
        xa, xb = min(x0, x1), max(x0, x1)
        vf = [self.bm.verts.new((xa, y, z)) for (y, z) in yz_pts]
        vb = [self.bm.verts.new((xb, y, z)) for (y, z) in yz_pts]
        n = len(yz_pts)
        self.bm.faces.new(vf)
        self.bm.faces.new(list(reversed(vb)))
        for i in range(n):
            j = (i + 1) % n
            self.bm.faces.new([vf[i], vf[j], vb[j], vb[i]])

    def add_tube_strip(self, pts, radius, sides=5):
        """Add a crisp low-poly swept prism tube along a 3D polyline (ideal for barrel tiles & ridges!)."""
        if len(pts) < 2:
            return
        rings = []
        vecs = [Vector(p) for p in pts]
        for i, p in enumerate(vecs):
            if i == 0:
                t = (vecs[1] - vecs[0]).normalized()
            elif i == len(vecs) - 1:
                t = (vecs[-1] - vecs[-2]).normalized()
            else:
                t = (vecs[i + 1] - vecs[i - 1]).normalized()
            up_ref = Vector((0, 0, 1)) if abs(t.z) < 0.92 else Vector((1, 0, 0))
            side = t.cross(up_ref).normalized()
            up = side.cross(t).normalized()
            ring = []
            for k in range(sides):
                ang = 2.0 * math.pi * k / sides
                offset = side * (math.cos(ang) * radius) + up * (math.sin(ang) * radius)
                ring.append(self.bm.verts.new(p + offset))
            rings.append(ring)
        # Connect rings
        for i in range(len(rings) - 1):
            r0, r1 = rings[i], rings[i + 1]
            for k in range(sides):
                kn = (k + 1) % sides
                self.bm.faces.new([r0[k], r0[kn], r1[kn], r1[k]])
        # End caps
        self.bm.faces.new(list(reversed(rings[0])))
        self.bm.faces.new(rings[-1])

    def add_solid_surface(self, grid, thickness):
        """Add a closed thickened quad surface (top + bottom offset -Z + 4 side walls)."""
        rows = len(grid)
        cols = len(grid[0])
        top_v = [[self.bm.verts.new(grid[r][c]) for c in range(cols)] for r in range(rows)]
        bot_v = [[self.bm.verts.new((grid[r][c][0], grid[r][c][1], grid[r][c][2] - thickness)) for c in range(cols)] for r in range(rows)]
        for r in range(rows - 1):
            for c in range(cols - 1):
                self.bm.faces.new([top_v[r][c], top_v[r][c+1], top_v[r+1][c+1], top_v[r+1][c]])
                self.bm.faces.new([bot_v[r][c], bot_v[r+1][c], bot_v[r+1][c+1], bot_v[r][c+1]])
        # Perimeter walls
        for c in range(cols - 1):
            self.bm.faces.new([top_v[0][c], bot_v[0][c], bot_v[0][c+1], top_v[0][c+1]])
            self.bm.faces.new([top_v[-1][c], top_v[-1][c+1], bot_v[-1][c+1], bot_v[-1][c]])
        for r in range(rows - 1):
            self.bm.faces.new([top_v[r][0], top_v[r+1][0], bot_v[r+1][0], bot_v[r][0]])
            self.bm.faces.new([top_v[r][-1], bot_v[r][-1], bot_v[r+1][-1], top_v[r+1][-1]])

    def finalize(self, custom_uv_mode="box"):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        uv_layer = self.bm.loops.layers.uv.verify()
        sc = self.uv_scale
        for f in self.bm.faces:
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for loop in f.loops:
                co = loop.vert.co
                if custom_uv_mode == "beam_y":
                    # Map painted beam texture cleanly along Y/X bay length & Z height
                    if ax >= ay and ax >= az:
                        u = (co.y / S)
                        v = (co.z - 0.0) * 2.2
                    elif ay >= ax and ay >= az:
                        u = (co.x / S)
                        v = (co.z - 0.0) * 2.2
                    else:
                        u, v = co.x * sc, co.y * sc
                    loop[uv_layer].uv = (u, v)
                else:
                    if az >= ax and az >= ay:
                        loop[uv_layer].uv = (co.x * sc, co.y * sc)
                    elif ax >= ay:
                        loop[uv_layer].uv = (co.y * sc, co.z * sc)
                    else:
                        loop[uv_layer].uv = (co.x * sc, co.z * sc)
        mesh = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        if self.smooth:
            mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
        obj = bpy.data.objects.new(self.name, mesh)
        self.col.objects.link(obj)
        obj.data.materials.append(self.mat)
        return obj

# ==============================================================================
# 4. BUILD 01 台基与踏跺 & 01b 近景青砖基底
# ==============================================================================

b_plat_stone  = MeshBatch("台基与垂带踏跺_青白石", COL_01, MAT_STONE, uv_scale=0.35)
b_plat_paving = MeshBatch("台面青砖墁地",         COL_01, MAT_PAVING, uv_scale=0.45)

# 0.90 m stone apron (散水) around platform at Z=0..0.06
b_plat_stone.add_box(-(PLAT_HALF_X + 0.90), (PLAT_HALF_X + 0.90), -(PLAT_HALF_Y + 0.90), (PLAT_HALF_Y + 0.90), 0.00, 0.055)
# Tier 1: 土衬
b_plat_stone.add_box(-(PLAT_HALF_X + 0.14), (PLAT_HALF_X + 0.14), -(PLAT_HALF_Y + 0.14), (PLAT_HALF_Y + 0.14), 0.05, Z_TUCHEN)
# Tier 2: 陡板 (recessed slightly) + rhythmic stone pilaster strips (角柱石/间柱石)
b_plat_stone.add_box(-(PLAT_HALF_X - 0.12), (PLAT_HALF_X - 0.12), -(PLAT_HALF_Y - 0.12), (PLAT_HALF_Y - 0.12), Z_TUCHEN, Z_DOUBAN)
# Subtle vertical stone joints/pilasters on West & East faces aligned with 10 columns
for yc in Y_COLS:
    b_plat_stone.add_box(-(PLAT_HALF_X - 0.06), -(PLAT_HALF_X - 0.16), yc - 0.14, yc + 0.14, Z_TUCHEN, Z_DOUBAN)
    b_plat_stone.add_box( (PLAT_HALF_X - 0.16),  (PLAT_HALF_X - 0.06), yc - 0.14, yc + 0.14, Z_TUCHEN, Z_DOUBAN)
# Corner pilasters (角柱石)
for sx in (-1, 1):
    for sy in (-1, 1):
        cx = sx * (PLAT_HALF_X - 0.12)
        cy = sy * (PLAT_HALF_Y - 0.12)
        b_plat_stone.add_box(cx - 0.18, cx + 0.18, cy - 0.18, cy + 0.18, Z_TUCHEN, Z_DOUBAN)

# Tier 3: 阶条石 perimeter coping frame + recessed interior青砖墁地 (zero coplanar overlap!)
COPING_W = 0.45
b_plat_stone.add_box(-PLAT_HALF_X, -PLAT_HALF_X + COPING_W, -PLAT_HALF_Y, PLAT_HALF_Y, Z_DOUBAN, Z_PLAT)
b_plat_stone.add_box( PLAT_HALF_X - COPING_W,  PLAT_HALF_X, -PLAT_HALF_Y, PLAT_HALF_Y, Z_DOUBAN, Z_PLAT)
b_plat_stone.add_box(-PLAT_HALF_X + COPING_W, PLAT_HALF_X - COPING_W, -PLAT_HALF_Y, -PLAT_HALF_Y + COPING_W, Z_DOUBAN, Z_PLAT)
b_plat_stone.add_box(-PLAT_HALF_X + COPING_W, PLAT_HALF_X - COPING_W,  PLAT_HALF_Y - COPING_W,  PLAT_HALF_Y, Z_DOUBAN, Z_PLAT)
b_plat_paving.add_box(-PLAT_HALF_X + COPING_W, PLAT_HALF_X - COPING_W, -PLAT_HALF_Y + COPING_W, PLAT_HALF_Y - COPING_W, Z_DOUBAN, Z_PLAT)

# West Central Steps (6 treads + 垂带石 + 象眼 + 抱鼓石)
step_x_toe = -PLAT_HALF_X - STEP_COUNT * STEP_TREAD  # -10.34 m
for i in range(STEP_COUNT):
    xr = -PLAT_HALF_X - (STEP_COUNT - 1 - i) * STEP_TREAD
    xl = xr - STEP_TREAD
    zt = (i + 1) * STEP_RISER
    b_plat_stone.add_box(xl, xr + 0.02, -STEP_INNER_HY, STEP_INNER_HY, 0.00, zt)

for sy0, sy1 in [(-STEP_OUTER_HY, -STEP_INNER_HY), (STEP_INNER_HY, STEP_OUTER_HY)]:
    # 象眼 cheek wall
    b_plat_stone.add_prism_y([
        (step_x_toe - 0.12, 0.00),
        (-PLAT_HALF_X + 0.15, 0.00),
        (-PLAT_HALF_X + 0.15, Z_PLAT),
        (-PLAT_HALF_X - 0.06, Z_PLAT),
        (step_x_toe - 0.12, STEP_RISER * 1.15),
    ], sy0 + 0.04, sy1 - 0.04)
    # 垂带石 sloping cap
    b_plat_stone.add_prism_y([
        (step_x_toe - 0.18, 0.00),
        (step_x_toe - 0.18, STEP_RISER * 1.50),
        (-PLAT_HALF_X - 0.05, Z_PLAT + 0.06),
        (-PLAT_HALF_X + 0.22, Z_PLAT + 0.06),
        (-PLAT_HALF_X + 0.22, Z_DOUBAN),
        (step_x_toe + 0.06, 0.00),
    ], sy0, sy1)
    # 抱鼓石 simplified Qing drum-pedestal at toe
    b_plat_stone.add_box(step_x_toe - 0.34, step_x_toe + 0.04, sy0 - 0.03, sy1 + 0.03, 0.00, STEP_RISER * 2.15)
    b_plat_stone.add_cyl(step_x_toe - 0.16, (sy0 + sy1) * 0.5, STEP_RISER * 2.10, STEP_RISER * 2.75, 0.19, 0.16, segs=12)

b_plat_stone.finalize()
b_plat_paving.finalize()

# 01b Compact Courtyard Base (included in GLB so building sits grounded on Qing brick!)
b_glb_base = MeshBatch("近景青砖基底", COL_01B, MAT_PAVING, uv_scale=0.32)
b_glb_base.add_box(-13.8, 11.6, -21.6, 21.6, -0.22, 0.00)
b_glb_base.finalize()

# ==============================================================================
# 5. BUILD 02 首层大木柱梁
# ==============================================================================

b_1f_base  = MeshBatch("首层石柱础",     COL_02, MAT_STONE, uv_scale=0.5)
b_1f_cols  = MeshBatch("首层朱红檐金柱", COL_02, MAT_CRIMSON, uv_scale=0.5, smooth=True)
b_1f_beams = MeshBatch("首层彩画额枋",   COL_02, MAT_BEAM_PAINT, uv_scale=0.35)
b_1f_trim  = MeshBatch("首层雀替与穿插枋", COL_02, MAT_DOUGONG, uv_scale=0.5)

def add_col_base(batch, x, y, z0, d):
    hw = d * 0.72
    batch.add_box(x - hw, x + hw, y - hw, y + hw, z0, z0 + 0.12)
    batch.add_cyl(x, y, z0 + 0.11, z0 + 0.22, d * 0.65, d * 0.56, segs=16)

for y in Y_COLS:
    for sx in (XC - DX_EAVE, XC + DX_EAVE):
        add_col_base(b_1f_base, sx, y, Z_PLAT, D_1F_EAVE)
        b_1f_cols.add_cyl(sx, y, Z_1F_BASE_TOP - 0.01, Z_1F_TOP, D_1F_EAVE * 0.5, D_1F_EAVE * 0.48, segs=16)
    for sx in (XC - DX_GOLD, XC + DX_GOLD):
        add_col_base(b_1f_base, sx, y, Z_PLAT, D_1F_GOLD)
        b_1f_cols.add_cyl(sx, y, Z_1F_BASE_TOP - 0.01, Z_1F_TOP, D_1F_GOLD * 0.5, D_1F_GOLD * 0.48, segs=14)

for sy in (-Y_END, Y_END):
    add_col_base(b_1f_base, XC, sy, Z_PLAT, D_1F_GOLD)
    b_1f_cols.add_cyl(XC, sy, Z_1F_BASE_TOP - 0.01, Z_1F_TOP, D_1F_GOLD * 0.5, D_1F_GOLD * 0.48, segs=14)

# 1F Painted Eave Beams (大额枋 + 小额枋) & Gold Beams
for sx in (XC - DX_EAVE, XC + DX_EAVE):
    b_1f_beams.add_box(sx - 0.19, sx + 0.19, -(Y_END + 0.22), (Y_END + 0.22), Z_1F_TOP - 0.42, Z_1F_TOP)
    b_1f_trim.add_box(sx - 0.15, sx + 0.15, -(Y_END + 0.14), (Y_END + 0.14), Z_1F_TOP - 0.62, Z_1F_TOP - 0.42)
    # 雀替 (classic stepped bracket knees at every bay corner under 小额枋!)
    for bi in range(9):
        ya, yb = Y_COLS[bi] + D_1F_EAVE * 0.45, Y_COLS[bi+1] - D_1F_EAVE * 0.45
        for side_y, sgn in [(ya, 1.0), (yb, -1.0)]:
            # 2-step Qing 雀替 silhouette
            b_1f_trim.add_box(sx - 0.09, sx + 0.09, min(side_y, side_y + sgn * 0.48), max(side_y, side_y + sgn * 0.48), Z_1F_TOP - 0.84, Z_1F_TOP - 0.61)
            b_1f_trim.add_box(sx - 0.08, sx + 0.08, min(side_y, side_y + sgn * 0.26), max(side_y, side_y + sgn * 0.26), Z_1F_TOP - 1.02, Z_1F_TOP - 0.84)

for sx in (XC - DX_GOLD, XC + DX_GOLD):
    b_1f_beams.add_box(sx - 0.18, sx + 0.18, -Y_END, Y_END, Z_1F_TOP - 0.46, Z_1F_TOP)

# 1F Transverse Corridor Tie Beams (穿插枋)
for y in Y_COLS:
    b_1f_trim.add_box(XC - DX_EAVE - 0.15, XC + DX_EAVE + 0.15, y - 0.16, y + 0.16, Z_1F_TOP - 0.44, Z_1F_TOP)

b_1f_base.finalize()
b_1f_cols.finalize()
b_1f_beams.finalize(custom_uv_mode="beam_y")
b_1f_trim.finalize()

# ==============================================================================
# 6. BUILD 03 上层大木与斗栱 (PINGZUO + 2F COLS + BEAMS + 3-TIER DOUGONG + RAFTERS + PLAQUE)
# ==============================================================================

b_2f_floor = MeshBatch("二层平坐楼板",     COL_03, MAT_DARK_WOOD, uv_scale=0.5)
b_2f_cols  = MeshBatch("上层朱红檐金柱",   COL_03, MAT_CRIMSON, uv_scale=0.5, smooth=True)
b_2f_beams = MeshBatch("上层彩画额枋",     COL_03, MAT_BEAM_PAINT, uv_scale=0.35)
b_2f_dg    = MeshBatch("上层斗栱与雀替",   COL_03, MAT_DOUGONG, uv_scale=0.5)
b_2f_eave  = MeshBatch("上层檐椽与飞椽",   COL_03, MAT_EAVE_GREEN, uv_scale=0.5)
b_2f_gold  = MeshBatch("上层金饰线与匾框", COL_03, MAT_GOLD, uv_scale=0.5)

# Pingzuo Floor (no coplanar overlap!)
b_2f_floor.add_box(XC - DX_EAVE - 0.24, XC + DX_EAVE + 0.24, -(Y_END + 0.24), (Y_END + 0.24), Z_1F_TOP, Z_2F_FLOOR)
b_2f_dg.add_box(XC - DX_EAVE - 0.30, XC + DX_EAVE + 0.30, -(Y_END + 0.30), (Y_END + 0.30), Z_1F_TOP + 0.10, Z_2F_FLOOR - 0.04)

# 2F Columns (direct on wood floor, no stone bases)
for y in Y_COLS:
    for sx in (XC - DX_EAVE, XC + DX_EAVE):
        b_2f_cols.add_cyl(sx, y, Z_2F_FLOOR - 0.01, Z_2F_TOP, D_2F_EAVE * 0.5, D_2F_EAVE * 0.48, segs=16)
    for sx in (XC - DX_GOLD, XC + DX_GOLD):
        b_2f_cols.add_cyl(sx, y, Z_2F_FLOOR - 0.01, Z_2F_TOP, D_2F_GOLD * 0.5, D_2F_GOLD * 0.48, segs=14)
for sy in (-Y_END, Y_END):
    b_2f_cols.add_cyl(XC, sy, Z_2F_FLOOR - 0.01, Z_2F_TOP, D_2F_GOLD * 0.5, D_2F_GOLD * 0.48, segs=14)

# 2F Painted Beams + Queti
for sx in (XC - DX_EAVE, XC + DX_EAVE):
    b_2f_beams.add_box(sx - 0.17, sx + 0.17, -(Y_END + 0.20), (Y_END + 0.20), Z_2F_TOP - 0.38, Z_2F_TOP)
    b_2f_dg.add_box(sx - 0.14, sx + 0.14, -(Y_END + 0.12), (Y_END + 0.12), Z_2F_TOP - 0.56, Z_2F_TOP - 0.38)
    for bi in range(9):
        ya, yb = Y_COLS[bi] + D_2F_EAVE * 0.45, Y_COLS[bi+1] - D_2F_EAVE * 0.45
        for side_y, sgn in [(ya, 1.0), (yb, -1.0)]:
            b_2f_dg.add_box(sx - 0.08, sx + 0.08, min(side_y, side_y + sgn * 0.42), max(side_y, side_y + sgn * 0.42), Z_2F_TOP - 0.74, Z_2F_TOP - 0.55)
            b_2f_dg.add_box(sx - 0.07, sx + 0.07, min(side_y, side_y + sgn * 0.22), max(side_y, side_y + sgn * 0.22), Z_2F_TOP - 0.88, Z_2F_TOP - 0.74)

for sx in (XC - DX_GOLD, XC + DX_GOLD):
    b_2f_beams.add_box(sx - 0.17, sx + 0.17, -Y_END, Y_END, Z_2F_TOP - 0.40, Z_2F_TOP)
for y in Y_COLS:
    b_2f_dg.add_box(XC - DX_EAVE - 0.14, XC + DX_EAVE + 0.14, y - 0.15, y + 0.15, Z_2F_TOP - 0.40, Z_2F_TOP)

# 平板枋 + 拱眼壁 (solid light-tight core)
b_2f_eave.add_box(XC - DX_EAVE - 0.22, XC + DX_EAVE + 0.22, -(Y_END + 0.22), (Y_END + 0.22), Z_DG_BOT, Z_DG_BOT + 0.09)
b_2f_eave.add_box(XC - DX_EAVE - 0.08, XC + DX_EAVE + 0.08, -(Y_END + 0.08), (Y_END + 0.08), Z_DG_BOT + 0.09, Z_DG_TOP + 0.14)

# 3-Tier Qing Dougong Brackets (斗 + 拱 + 昂) around all 4 sides
dg_ys = list(Y_COLS)
for bi in range(9):
    y0, y1 = Y_COLS[bi], Y_COLS[bi + 1]
    n_mid = 3 if bi == 4 else 2
    for k in range(1, n_mid + 1):
        dg_ys.append(y0 + (y1 - y0) * k / (n_mid + 1))

for dy in dg_ys:
    for sgn in (-1.0, 1.0):
        # Tier 1: 大斗
        x0 = XC + sgn * (DX_EAVE + 0.06)
        x1 = XC + sgn * (DX_EAVE + 0.24)
        b_2f_dg.add_box(x0, x1, dy - 0.11, dy + 0.11, Z_DG_BOT + 0.09, Z_DG_BOT + 0.18)
        # Tier 2: 瓜拱/万拱 (wider along Y, stepping outward)
        x2 = XC + sgn * (DX_EAVE + 0.40)
        b_2f_dg.add_box(x0, x2, dy - 0.22, dy + 0.22, Z_DG_BOT + 0.18, Z_DG_BOT + 0.27)
        # Tier 3: 厢拱/耍头 (stepping out to support 挑檐桁)
        x3 = XC + sgn * (DX_EAVE + 0.56)
        b_2f_dg.add_box(x0, x3, dy - 0.14, dy + 0.14, Z_DG_BOT + 0.27, Z_DG_TOP + 0.04)

dg_xs = [XC + dx for dx in (-5.58, -4.50, -3.42, -2.28, -1.14, 0.0, 1.14, 2.28, 3.42, 4.50, 5.58)]
for dx in dg_xs:
    for sgn in (-1.0, 1.0):
        y0 = sgn * (Y_END + 0.06)
        y1 = sgn * (Y_END + 0.24)
        y2 = sgn * (Y_END + 0.40)
        y3 = sgn * (Y_END + 0.56)
        b_2f_dg.add_box(dx - 0.11, dx + 0.11, y0, y1, Z_DG_BOT + 0.09, Z_DG_BOT + 0.18)
        b_2f_dg.add_box(dx - 0.22, dx + 0.22, y0, y2, Z_DG_BOT + 0.18, Z_DG_BOT + 0.27)
        b_2f_dg.add_box(dx - 0.14, dx + 0.14, y0, y3, Z_DG_BOT + 0.27, Z_DG_TOP + 0.04)

# 挑檐桁 (eave purlin strip) + Exposed Rafters (飞椽 / 檐椽) under Upper Roof!
b_2f_eave.add_box(XC - DX_EAVE - 0.58, XC + DX_EAVE + 0.58, -(Y_END + 0.58), (Y_END + 0.58), Z_DG_TOP - 0.02, Z_DG_TOP + 0.08)

# Rafters along West & East eaves (strictly kept inside mitered corner hip lines!)
n_raf_we = 60
for ir in range(n_raf_we + 1):
    ry = -(Y_END + 0.10) + 2.0 * (Y_END + 0.10) * (ir / n_raf_we)
    for sgn in (-1.0, 1.0):
        x_in = XC + sgn * (DX_EAVE + 0.35)
        x_out = XC + sgn * (ROOF_DX_EAVE - 0.18)
        z_in = roof_z_world(x_in, ry) - ROOF_THICK - 0.04
        z_out = roof_z_world(x_out, ry) - ROOF_THICK - 0.04
        b_2f_eave.add_tube_strip([(x_in, ry, z_in), (x_out, ry, z_out)], radius=0.052, sides=4)

# Rafters along South & North gable eaves (strictly kept inside corner hips!)
n_raf_sn = 22
for ir in range(n_raf_sn + 1):
    rx = XC - (DX_EAVE + 0.10) + 2.0 * (DX_EAVE + 0.10) * (ir / n_raf_sn)
    for sgn in (-1.0, 1.0):
        y_in = sgn * (Y_END + 0.35)
        y_out = sgn * (ROOF_Y_EAVE - 0.18)
        t_in = max(0.0, (abs(y_in) - Y_SHANHUA) / (ROOF_Y_EAVE - Y_SHANHUA))
        t_out = max(0.0, (abs(y_out) - Y_SHANHUA) / (ROOF_Y_EAVE - Y_SHANHUA))
        xl_in = ROOF_X_SHANHUA + (ROOF_DX_EAVE - ROOF_X_SHANHUA) * t_in
        xl_out = ROOF_X_SHANHUA + (ROOF_DX_EAVE - ROOF_X_SHANHUA) * t_out
        tv_in = min(1.0, abs(rx - XC) / max(0.1, xl_in))
        tv_out = min(1.0, abs(rx - XC) / max(0.1, xl_out))
        z_in = roof_z_base(xl_in) + ROOF_LIFT * corner_lift(xl_in, abs(y_in)) * (tv_in ** 2.2) - ROOF_THICK - 0.04
        z_out = roof_z_base(xl_out) + ROOF_LIFT * corner_lift(xl_out, abs(y_out)) * (tv_out ** 2.2) - ROOF_THICK - 0.04
        b_2f_eave.add_tube_strip([(rx, y_in, z_in), (rx, y_out, z_out)], radius=0.052, sides=4)

# Imperial Plaque 「山高水长」 (Documented: 《钦定日下旧闻考》卷八十一)
# Placed centered under the upper eave of central bay (明间 Y=0, X = West eave beam outer face), tilted slightly downward ~10 deg
plaque_w = 2.60   # Y width
plaque_h = 0.96   # Z height
plaque_x = XC - DX_EAVE - 0.30  # Proud of upper West eave beam
plaque_z = Z_2F_TOP - 0.42      # Center height right across beam/eave zone
# Gold backing frame box
b_2f_gold.add_box(plaque_x - 0.06, plaque_x + 0.08, -plaque_w * 0.52, plaque_w * 0.52, plaque_z - plaque_h * 0.54, plaque_z + plaque_h * 0.54)
# Dedicated UV-mapped front face for 「長水高山」 (reads right-to-left when facing West facade!)
pmesh = bpy.data.meshes.new("山高水长匾额面")
pbm = bmesh.new()
# Looking from West (-X) toward East (+X): Left is +Y (North), Right is -Y (South)!
# So texture U=0 (Left = '長') maps to +Y, and U=1 (Right = '山') maps to -Y!
v_bl = pbm.verts.new((plaque_x - 0.075,  plaque_w * 0.5, plaque_z - plaque_h * 0.5))
v_br = pbm.verts.new((plaque_x - 0.075, -plaque_w * 0.5, plaque_z - plaque_h * 0.5))
v_tr = pbm.verts.new((plaque_x - 0.075, -plaque_w * 0.5, plaque_z + plaque_h * 0.5))
v_tl = pbm.verts.new((plaque_x - 0.075,  plaque_w * 0.5, plaque_z + plaque_h * 0.5))
pf = pbm.faces.new([v_bl, v_br, v_tr, v_tl])
puv = pbm.loops.layers.uv.verify()
uv_coords = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
for loop, uv in zip(pf.loops, uv_coords):
    loop[puv].uv = uv
bmesh.ops.recalc_face_normals(pbm, faces=pbm.faces)
# Ensure normal points -X (West)
if pf.normal.x > 0:
    bmesh.ops.reverse_faces(pbm, faces=pbm.faces)
pbm.to_mesh(pmesh)
pbm.free()
pobj = bpy.data.objects.new("山高水长匾额面", pmesh)
COL_03.objects.link(pobj)
pobj.data.materials.append(MAT_PLAQUE)

b_2f_floor.finalize()
b_2f_cols.finalize()
b_2f_beams.finalize(custom_uv_mode="beam_y")
b_2f_dg.finalize()
b_2f_eave.finalize()
b_2f_gold.finalize()

# ==============================================================================
# 7. BUILD 04 门窗隔扇与山墙 (DETAILED QING LATTICE DOORS/WINDOWS + BRICK WALLS)
# ==============================================================================

b_walls   = MeshBatch("山墙与槛墙_磨砖灰墙", COL_04, MAT_GRAY_WALL, uv_scale=0.35)
b_win_frm = MeshBatch("隔扇槛窗木框与格心",  COL_04, MAT_DARK_WOOD, uv_scale=0.6)
b_win_bg  = MeshBatch("门窗暗影衬底",       COL_04, MAT_WINDOW_BG, uv_scale=0.5)
b_win_ppr = MeshBatch("窗心糊纸面",         COL_04, MAT_WINDOW_PPR, uv_scale=0.5)

# Full-height solid brick Gable Walls (前后廊：封至外檐柱，零缝隙！)
for sy in (-Y_END, Y_END):
    b_walls.add_box(XC - DX_EAVE, XC + DX_EAVE, sy - 0.16, sy + 0.16, Z_PLAT, Z_1F_TOP)
    b_walls.add_box(XC - DX_EAVE, XC + DX_EAVE, sy - 0.16, sy + 0.16, Z_2F_FLOOR, Z_2F_TOP)

def add_qing_bay(x_center, out_sgn, y0, y1, z_bot, z_top, is_door, sill_h, is_front):
    """Build authentic Qing bay enclosure: brick sill wall + stone sill + 4-leaf lattice doors/windows + transom."""
    # Full solid backing strip behind gold columns & top transom (zero gaps!)
    b_walls.add_box(x_center - 0.13, x_center + 0.13, y0, y1, z_bot, z_top)

    margin = 0.28
    oy0, oy1 = y0 + margin, y1 - margin
    ow = oy1 - oy0
    oz0 = (z_bot + 0.08) if is_door else (z_bot + sill_h)
    oz1 = z_top - 0.48
    oz_transom = oz1 - 0.44  # Upper 横披 (transom) band

    # Stone sill coping on top of brick sill wall for windows
    if not is_door:
        b_plat_stone_sill_x0 = x_center + out_sgn * 0.12
        b_plat_stone_sill_x1 = x_center + out_sgn * 0.20
        b_win_frm.add_box(b_plat_stone_sill_x0, b_plat_stone_sill_x1, oy0 - 0.06, oy1 + 0.06, oz0 - 0.07, oz0 + 0.02)

    # Outer glazing/paper recess plane
    px0 = x_center + out_sgn * 0.11
    px1 = x_center + out_sgn * 0.15
    if is_door:
        # Door lower solid wood skirt panels (裙板) + upper lattice glazing
        z_skirt = oz0 + (oz_transom - oz0) * 0.34
        b_win_frm.add_box(px0, px1 + out_sgn * 0.02, oy0, oy1, oz0, z_skirt)
        b_win_ppr.add_box(px0, px1, oy0, oy1, z_skirt, oz1)
    else:
        if is_front:
            b_win_ppr.add_box(px0, px1, oy0, oy1, oz0, oz1)
        else:
            b_win_bg.add_box(px0, px1, oy0, oy1, oz0, oz1)

    # Outer timber frame & lattice mullions (清式六抹隔扇 / 直棂方格槛窗)
    fx0 = x_center + out_sgn * 0.14
    fx1 = x_center + out_sgn * 0.21
    # Perimeter frame + transom rail (中槛)
    b_win_frm.add_box(fx0, fx1, oy0 - 0.04, oy1 + 0.04, oz1 - 0.06, oz1 + 0.04)
    b_win_frm.add_box(fx0, fx1, oy0 - 0.04, oy1 + 0.04, oz0 - 0.04, oz0 + 0.05)
    b_win_frm.add_box(fx0, fx1, oy0, oy1, oz_transom - 0.04, oz_transom + 0.04)

    # 4 leaves (5 vertical stiles) + fine inner vertical/horizontal lattice muntins (格心)
    n_leaves = 4
    leaf_w = ow / n_leaves
    for k in range(n_leaves + 1):
        my = oy0 + leaf_w * k
        b_win_frm.add_box(fx0, fx1, my - 0.032, my + 0.032, oz0, oz1)

    # Inner lattice grid inside each leaf (3 vertical + 4 horizontal slim bars = crisp Qing 步步锦/方格)
    z_grid_bot = (oz0 + (oz_transom - oz0) * 0.34) if is_door else oz0
    for k in range(n_leaves):
        la = oy0 + leaf_w * k + 0.03
        lb = oy0 + leaf_w * (k + 1) - 0.03
        # 2 inner vertical muntins per leaf
        for m in (1, 2):
            my = la + (lb - la) * (m / 3.0)
            b_win_frm.add_box(fx0, fx1 - out_sgn * 0.015, my - 0.014, my + 0.014, z_grid_bot, oz1)
        # 3 inner horizontal muntins in main window + 1 in transom
        for m in (1, 2, 3):
            mz = z_grid_bot + (oz_transom - z_grid_bot) * (m / 4.0)
            b_win_frm.add_box(fx0, fx1 - out_sgn * 0.015, la, lb, mz - 0.014, mz + 0.014)
        mz_t = oz_transom + (oz1 - oz_transom) * 0.5
        b_win_frm.add_box(fx0, fx1 - out_sgn * 0.015, la, lb, mz_t - 0.014, mz_t + 0.014)

for idx in range(9):
    y0, y1 = Y_COLS[idx], Y_COLS[idx + 1]
    is_mid = (idx == 4)
    # 1F West (Main facade: central bay 4-leaf 隔扇门; side bays 槛窗)
    add_qing_bay(XC - DX_GOLD, -1.0, y0, y1, Z_PLAT, Z_1F_TOP, is_door=is_mid, sill_h=0.92, is_front=True)
    # 1F East (Rear facade facing hills: higher brick sill, no door)
    add_qing_bay(XC + DX_GOLD,  1.0, y0, y1, Z_PLAT, Z_1F_TOP, is_door=False, sill_h=1.35, is_front=False)
    # 2F West (Viewing facade: generous low-sill viewing windows)
    add_qing_bay(XC - DX_GOLD, -1.0, y0, y1, Z_2F_FLOOR, Z_2F_TOP, is_door=False, sill_h=0.76, is_front=True)
    # 2F East (Rear 2F windows)
    add_qing_bay(XC + DX_GOLD,  1.0, y0, y1, Z_2F_FLOOR, Z_2F_TOP, is_door=False, sill_h=1.08, is_front=False)

b_walls.finalize()
b_win_frm.finalize()
b_win_bg.finalize()
b_win_ppr.finalize()

# ==============================================================================
# 8. BUILD 05 石栏杆与木栏杆 (CARVED BALUSTRADE + COLUMN-ALIGNED 2F RAILINGS)
# ==============================================================================

b_stone_rail = MeshBatch("台基石栏杆与望柱", COL_05, MAT_STONE, uv_scale=0.5)
b_wood_rail  = MeshBatch("二层廊柱间木栏杆", COL_05, MAT_CRIMSON, uv_scale=0.5)

def add_balustrade_run(batch, p0, p1, z0, h, n_panels, is_stone=True, ends=(True, True)):
    x0, y0 = p0
    x1, y1 = p1
    dx, dy = x1 - x0, y1 - y0
    is_y = abs(dy) > abs(dx)

    # 地袱 (bottom rail), 下枋, 寻杖 (top rail)
    def rbox(a0, a1, z_a, z_b, ht):
        if is_y:
            batch.add_box(x0 - ht, x0 + ht, min(a0, a1), max(a0, a1), z_a, z_b)
        else:
            batch.add_box(min(a0, a1), max(a0, a1), y0 - ht, y0 + ht, z_a, z_b)

    c0, c1 = (y0, y1) if is_y else (x0, x1)
    rbox(c0, c1, z0, z0 + 0.13, 0.10 if is_stone else 0.08)
    rbox(c0, c1, z0 + h * 0.30, z0 + h * 0.30 + 0.08, 0.065)
    rbox(c0, c1, z0 + h - 0.10, z0 + h, 0.085 if is_stone else 0.075)

    # Recessed panel frame (海棠池/栏板) + vertical balusters between posts
    for k in range(n_panels):
        ta = k / n_panels
        tb = (k + 1) / n_panels
        pa = c0 + (c1 - c0) * ta
        pb = c0 + (c1 - c0) * tb
        if is_stone:
            # Stone panel (栏板) with raised inner border (寻杖净瓶/海棠池)
            pad = 0.14 if (pb > pa) else -0.14
            rbox(pa + pad, pb - pad, z0 + 0.13, z0 + h * 0.72, 0.042)
            # Decorative 净瓶 (vase baluster) in upper open zone
            pm = (pa + pb) * 0.5
            rbox(pm - 0.055, pm + 0.055, z0 + h * 0.72, z0 + h - 0.10, 0.05)
        else:
            # 2F wooden railing: slim rhythmic vertical mullions (直棂/花格)
            for m in (1, 2, 3):
                pm = pa + (pb - pa) * (m / 4.0)
                rbox(pm - 0.025, pm + 0.025, z0 + 0.13, z0 + h - 0.10, 0.032)

    # Posts (望柱 + stepped lotus finial 望柱头)
    for k in range(n_panels + 1):
        if k == 0 and not ends[0]:
            continue
        if k == n_panels and not ends[1]:
            continue
        t = k / n_panels
        px, py = x0 + dx * t, y0 + dy * t
        pw = 0.095 if is_stone else 0.070
        batch.add_box(px - pw, px + pw, py - pw, py + pw, z0, z0 + h + 0.10)
        if is_stone:
            # Stepped cloud/lotus finial (莲瓣望柱头)
            batch.add_box(px - pw * 0.76, px + pw * 0.76, py - pw * 0.76, py + pw * 0.76, z0 + h + 0.10, z0 + h + 0.18)
            batch.add_cyl(px, py, z0 + h + 0.18, z0 + h + 0.28, pw * 0.65, pw * 0.25, segs=8)
        else:
            batch.add_box(px - pw * 0.72, px + pw * 0.72, py - pw * 0.72, py + pw * 0.72, z0 + h + 0.10, z0 + h + 0.17)

# Platform closed stone balustrade (H = 0.88 m)
H_SR = 0.88
RX_W = -PLAT_HALF_X + 0.28
RX_E =  PLAT_HALF_X - 0.28
RY_S = -PLAT_HALF_Y + 0.28
RY_N =  PLAT_HALF_Y - 0.28
add_balustrade_run(b_stone_rail, (RX_W, RY_S), (RX_W, -STEP_OUTER_HY), Z_PLAT, H_SR, 7, True, (True, True))
add_balustrade_run(b_stone_rail, (RX_W,  STEP_OUTER_HY), (RX_W, RY_N), Z_PLAT, H_SR, 7, True, (True, True))
add_balustrade_run(b_stone_rail, (RX_W, RY_S), (RX_E, RY_S),           Z_PLAT, H_SR, 7, True, (False, True))
add_balustrade_run(b_stone_rail, (RX_W, RY_N), (RX_E, RY_N),           Z_PLAT, H_SR, 7, True, (False, True))
add_balustrade_run(b_stone_rail, (RX_E, RY_S), (RX_E, RY_N),           Z_PLAT, H_SR, 14, True, (False, False))

# 2F Wooden Railings — strictly between 2F eave columns (H = 0.86 m)
H_WR = 0.86
for sx in (XC - DX_EAVE, XC + DX_EAVE):
    for bi in range(9):
        ya = Y_COLS[bi] + D_2F_EAVE * 0.48
        yb = Y_COLS[bi + 1] - D_2F_EAVE * 0.48
        add_balustrade_run(b_wood_rail, (sx, ya), (sx, yb), Z_2F_FLOOR, H_WR, 3 if bi == 4 else 2, False, (False, False))

b_stone_rail.finalize()
b_wood_rail.finalize()

# ==============================================================================
# 9. BUILD 06c 层间腰檐 · 可开关 (DETAILED WAIST EAVE + TILES + DRIPS + BEASTS)
# ==============================================================================

b_waist_deck  = MeshBatch("腰檐瓦面与筒瓦垄", COL_06C, MAT_TILE_DARK, uv_scale=0.5)
b_waist_ridge = MeshBatch("腰檐角脊与滴水",   COL_06C, MAT_TILE_RIDGE, uv_scale=0.5)
b_waist_eave  = MeshBatch("腰檐椽飞与承托",   COL_06C, MAT_EAVE_GREEN, uv_scale=0.5)

X_W_IN = DX_EAVE + 0.16
Y_W_IN = Y_END + 0.16
NW_U, NW_V = 6, 20

# West & East waist slopes
for sgn in (-1.0, 1.0):
    grid = []
    for iu in range(NW_U + 1):
        tu = iu / NW_U
        x = XC + sgn * (X_W_IN + (WAIST_DX_EAVE - X_W_IN) * tu)
        yl = Y_W_IN + (WAIST_Y_EAVE - Y_W_IN) * tu
        row = []
        for iv in range(NW_V + 1):
            tv = -1.0 + 2.0 * (iv / NW_V)
            row.append((x, tv * yl, waist_z(tu, abs(tv))))
        grid.append(row)
    b_waist_deck.add_solid_surface(grid, 0.10)
    # Eave edge trim
    b_waist_ridge.add_tube_strip([grid[-1][iv] for iv in range(NW_V + 1)], radius=0.055, sides=4)
    # Barrel tile ribs + eave-end 瓦当/滴水 (spaced ~0.42 m)
    n_wr = 80
    for ir in range(1, n_wr):
        tv = -1.0 + 2.0 * (ir / n_wr)
        y_abs = abs(tv) * WAIST_Y_EAVE
        pts = []
        for iu in range(NW_U + 1):
            tu = iu / NW_U
            yl = Y_W_IN + (WAIST_Y_EAVE - Y_W_IN) * tu
            if y_abs <= yl - 0.08:
                x = XC + sgn * (X_W_IN + (WAIST_DX_EAVE - X_W_IN) * tu)
                pts.append((x, math.copysign(y_abs, tv), waist_z(tu, y_abs / yl) + 0.032))
        if len(pts) >= 2:
            b_waist_deck.add_tube_strip(pts, radius=0.042, sides=4)
            # 瓦当 & 滴水 at outer tip
            tx, ty, tz = pts[-1]
            b_waist_ridge.add_box(tx - 0.04, tx + 0.04, ty - 0.055, ty + 0.055, tz - 0.055, tz + 0.045)
            b_waist_ridge.add_box(tx - 0.03, tx + 0.03, ty - 0.030, ty + 0.030, tz - 0.115, tz - 0.055)

# South & North waist slopes
NW_VS = 10
for sgn in (-1.0, 1.0):
    grid = []
    for iu in range(NW_U + 1):
        tu = iu / NW_U
        y = sgn * (Y_W_IN + (WAIST_Y_EAVE - Y_W_IN) * tu)
        xl = X_W_IN + (WAIST_DX_EAVE - X_W_IN) * tu
        row = []
        for iv in range(NW_VS + 1):
            tv = -1.0 + 2.0 * (iv / NW_VS)
            row.append((XC + tv * xl, y, waist_z(tu, abs(tv))))
        grid.append(row)
    b_waist_deck.add_solid_surface(grid, 0.10)
    b_waist_ridge.add_tube_strip([grid[-1][iv] for iv in range(NW_VS + 1)], radius=0.055, sides=4)
    n_wrs = 32
    for ir in range(1, n_wrs):
        tv = -1.0 + 2.0 * (ir / n_wrs)
        x_abs = abs(tv) * WAIST_DX_EAVE
        pts = []
        for iu in range(NW_U + 1):
            tu = iu / NW_U
            xl = X_W_IN + (WAIST_DX_EAVE - X_W_IN) * tu
            if x_abs <= xl - 0.08:
                y = sgn * (Y_W_IN + (WAIST_Y_EAVE - Y_W_IN) * tu)
                pts.append((XC + math.copysign(x_abs, tv), y, waist_z(tu, x_abs / xl) + 0.032))
        if len(pts) >= 2:
            b_waist_deck.add_tube_strip(pts, radius=0.042, sides=4)
            tx, ty, tz = pts[-1]
            b_waist_ridge.add_box(tx - 0.055, tx + 0.055, ty - 0.04, ty + 0.04, tz - 0.055, tz + 0.045)

# 4 Waist Hip Ridges + mini corner beasts
for sx in (-1.0, 1.0):
    for sy in (-1.0, 1.0):
        pts = []
        for iu in range(NW_U + 1):
            tu = iu / NW_U
            x = XC + sx * (X_W_IN + (WAIST_DX_EAVE - X_W_IN) * tu)
            y = sy * (Y_W_IN + (WAIST_Y_EAVE - Y_W_IN) * tu)
            pts.append((x, y, waist_z(tu, 1.0) + 0.055))
        b_waist_ridge.add_tube_strip(pts, radius=0.065, sides=4)
        # Simplified corner immortal + 3 beasts on waist hip
        for k, f_pos in enumerate((0.92, 0.78, 0.66)):
            bx = XC + sx * (X_W_IN + (WAIST_DX_EAVE - X_W_IN) * f_pos)
            by = sy * (Y_W_IN + (WAIST_Y_EAVE - Y_W_IN) * f_pos)
            bz = waist_z(f_pos, 1.0) + 0.09
            bh = 0.22 if k == 0 else 0.16
            b_waist_ridge.add_box(bx - 0.06, bx + 0.06, by - 0.06, by + 0.06, bz, bz + bh)

# Waist soffit support (strictly tucked under waist slope)
b_waist_eave.add_box(XC - DX_EAVE - 0.28, XC + DX_EAVE + 0.28, -(Y_END + 0.28), (Y_END + 0.28), Z_1F_TOP - 0.12, Z_1F_TOP + 0.06)

b_waist_deck.finalize()
b_waist_ridge.finalize()
b_waist_eave.finalize()

# ==============================================================================
# 10. BUILD 06 卷棚歇山大屋顶 (C1 ROOF + BARREL TILES + WADANG/DISHUI + BOFENG + PAISHAN + BEASTS)
# ==============================================================================

b_roof_deck   = MeshBatch("大屋顶瓦面与筒瓦垄",   COL_06, MAT_TILE_DARK, uv_scale=0.45)
b_roof_ridge  = MeshBatch("大屋顶戗脊博风与脊兽", COL_06, MAT_TILE_RIDGE, uv_scale=0.5)
b_roof_gable  = MeshBatch("南北山花木板与悬鱼",   COL_06, MAT_GABLE_WOOD, uv_scale=0.5)
b_roof_attic  = MeshBatch("屋顶内封顶",          COL_06, MAT_EAVE_GREEN, uv_scale=0.5)

# Sample X across roll-top arch + concave slope
x_samples = [ROOF_X_ARCH * (k / 6.0) for k in range(7)] + [
    ROOF_X_ARCH + (ROOF_DX_EAVE - ROOF_X_ARCH) * (k / 14.0) for k in range(1, 15)
]

# 10A. West & East Main Slopes
N_RY = 32
for sgn in (-1.0, 1.0):
    grid = []
    for adx in x_samples:
        yl = hip_y_lim(adx)
        row = []
        for jy in range(N_RY + 1):
            tv = -1.0 + 2.0 * (jy / N_RY)
            x = XC + sgn * adx
            y = tv * yl
            row.append((x, y, roof_z_world(x, y)))
        grid.append(row)
    b_roof_deck.add_solid_surface(grid, ROOF_THICK)
    b_roof_ridge.add_tube_strip([grid[-1][jy] for jy in range(N_RY + 1)], radius=0.075, sides=4)

# 10B. South & North Gable Hip Slopes (山撒头) + 山花 + 博风板 + 排山勾滴 + 悬鱼 + 戗脊 & 脊兽
N_GU, N_GV = 10, 18
for sy_sgn in (-1.0, 1.0):
    grid = []
    for iu in range(N_GU + 1):
        tu = iu / N_GU
        ya = Y_SHANHUA + (ROOF_Y_EAVE - Y_SHANHUA) * tu
        xl = ROOF_X_SHANHUA + (ROOF_DX_EAVE - ROOF_X_SHANHUA) * tu
        zc = roof_z_base(xl)
        row = []
        for iv in range(N_GV + 1):
            tv = -1.0 + 2.0 * (iv / N_GV)
            x = XC + tv * xl
            z = zc + ROOF_LIFT * corner_lift(xl, ya) * (abs(tv) ** 2.2)
            row.append((x, sy_sgn * ya, z))
        grid.append(row)
    b_roof_deck.add_solid_surface(grid, ROOF_THICK)
    b_roof_ridge.add_tube_strip([grid[-1][iv] for iv in range(N_GV + 1)], radius=0.075, sides=4)

    # 山花板 (recessed wooden gable panel) + vertical board joints + 悬鱼 (gable pendant)
    sh_pts = []
    n_sh = 20
    for k in range(n_sh + 1):
        adx = -ROOF_X_SHANHUA + 2.0 * ROOF_X_SHANHUA * (k / n_sh)
        sh_pts.append((XC + adx, roof_z_base(adx)))
    y_sh0 = sy_sgn * (Y_SHANHUA - 0.06)
    y_sh1 = sy_sgn * (Y_SHANHUA - 0.24)
    b_roof_gable.add_prism_y(sh_pts, y_sh0, y_sh1)
    # Gable vertical decorative battens + central 悬鱼 pendant
    for kx in (-2.0, -1.2, -0.4, 0.4, 1.2, 2.0):
        zt = roof_z_base(kx) - 0.04
        b_roof_gable.add_box(XC + kx - 0.035, XC + kx + 0.035, sy_sgn * (Y_SHANHUA - 0.06), sy_sgn * (Y_SHANHUA - 0.02), ROOF_Z_SHANHUA_BOT, zt)
    # 悬鱼 (sculpted pendant at gable apex)
    b_roof_gable.add_box(XC - 0.16, XC + 0.16, sy_sgn * (Y_SHANHUA - 0.03), sy_sgn * (Y_SHANHUA + 0.05), ROOF_Z_RIDGE - 0.82, ROOF_Z_RIDGE - 0.12)

    # 双层博风板 (thick Qing bargeboard) + 排山勾滴 (base gable tile row)
    bf_pts = [(XC + adx, sy_sgn * (Y_SHANHUA + 0.04), roof_z_base(adx) + 0.045) for (adx, _) in [( -ROOF_X_SHANHUA + 2.0 * ROOF_X_SHANHUA * (k / n_sh), 0) for k in range(n_sh + 1)]]
    b_roof_ridge.add_tube_strip(bf_pts, radius=0.105, sides=4)
    # 排山勾滴 (stepped ridge & drip line along base of 山花)
    b_roof_ridge.add_tube_strip([
        (XC - ROOF_X_SHANHUA - 0.06, sy_sgn * (Y_SHANHUA + 0.05), ROOF_Z_SHANHUA_BOT + 0.06),
        (XC + ROOF_X_SHANHUA + 0.06, sy_sgn * (Y_SHANHUA + 0.05), ROOF_Z_SHANHUA_BOT + 0.06),
    ], radius=0.075, sides=4)
    # Row of 排山滴水 tabs under 山花 base
    for ip in range(-7, 8):
        px = XC + ip * 0.38
        b_roof_ridge.add_box(px - 0.06, px + 0.06, sy_sgn * (Y_SHANHUA + 0.02), sy_sgn * (Y_SHANHUA + 0.14), ROOF_Z_SHANHUA_BOT - 0.06, ROOF_Z_SHANHUA_BOT + 0.06)

    # 4 戗脊 (Corner Hip Ridges) + 垂兽 + 仙人 + 5 走兽!
    for x_sgn in (-1.0, 1.0):
        qj_pts = []
        for iu in range(N_GU + 1):
            tu = iu / N_GU
            adx = ROOF_X_SHANHUA + (ROOF_DX_EAVE - ROOF_X_SHANHUA) * tu
            ya = Y_SHANHUA + (ROOF_Y_EAVE - Y_SHANHUA) * tu
            qj_pts.append((XC + x_sgn * adx, sy_sgn * ya, roof_z_world(XC + x_sgn * adx, sy_sgn * ya) + 0.085))
        b_roof_ridge.add_tube_strip(qj_pts, radius=0.10, sides=4)

        # 仙人 + 5 走兽 + 戗兽 along outer third of 戗脊
        beast_specs = [
            (0.95, 0.34, 0.08),  # 骑凤仙人
            (0.86, 0.26, 0.075), # 走兽 1
            (0.79, 0.24, 0.070), # 走兽 2
            (0.72, 0.22, 0.068), # 走兽 3
            (0.65, 0.20, 0.065), # 走兽 4
            (0.58, 0.18, 0.062), # 走兽 5
            (0.46, 0.36, 0.115), # 戗兽 (larger beast behind row)
        ]
        for f_pos, bh, br in beast_specs:
            adx = ROOF_X_SHANHUA + (ROOF_DX_EAVE - ROOF_X_SHANHUA) * f_pos
            ya = Y_SHANHUA + (ROOF_Y_EAVE - Y_SHANHUA) * f_pos
            bx = XC + x_sgn * adx
            by = sy_sgn * ya
            bz = roof_z_world(bx, by) + 0.14
            b_roof_ridge.add_box(bx - br, bx + br, by - br, by + br, bz, bz + bh)
            b_roof_ridge.add_box(bx - br * 0.65, bx + br * 0.65, by - br * 0.65, by + br * 0.65, bz + bh, bz + bh + 0.07)

# 10C. Barrel Tile Ribs (筒瓦垄) + 瓦当 & 滴水 along Upper Roof
N_TILES_MAIN = 84
for ir in range(1, N_TILES_MAIN):
    y = -ROOF_Y_EAVE + 2.0 * ROOF_Y_EAVE * (ir / N_TILES_MAIN)
    ay = abs(y)
    if ay >= ROOF_Y_EAVE - 0.16:
        continue
    if ay <= Y_SHANHUA:
        # Continuous roll-top barrel tile row from West eave over curved arch to East eave!
        pts = []
        for adx in reversed(x_samples[1:]):
            x = XC - adx
            pts.append((x, y, roof_z_world(x, y) + 0.045))
        for adx in x_samples:
            x = XC + adx
            pts.append((x, y, roof_z_world(x, y) + 0.045))
        b_roof_deck.add_tube_strip(pts, radius=0.052, sides=4)
        # 瓦当 + 滴水 on both West & East ends
        for ex, ey, ez in (pts[0], pts[-1]):
            b_roof_ridge.add_cyl(ex, ey, ez - 0.06, ez + 0.06, 0.065, 0.065, segs=6)
            b_roof_ridge.add_box(ex - 0.04, ex + 0.04, ey - 0.04, ey + 0.04, ez - 0.14, ez - 0.05)
    else:
        t = (ay - Y_SHANHUA) / (ROOF_Y_EAVE - Y_SHANHUA)
        dx_s = ROOF_X_SHANHUA + (ROOF_DX_EAVE - ROOF_X_SHANHUA) * t + 0.14
        if dx_s < ROOF_DX_EAVE - 0.16:
            for sgn in (-1.0, 1.0):
                pts = []
                for k in range(5):
                    adx = dx_s + (ROOF_DX_EAVE - dx_s) * (k / 4.0)
                    x = XC + sgn * adx
                    pts.append((x, y, roof_z_world(x, y) + 0.045))
                b_roof_deck.add_tube_strip(pts, radius=0.052, sides=4)
                ex, ey, ez = pts[-1]
                b_roof_ridge.add_cyl(ex, ey, ez - 0.06, ez + 0.06, 0.065, 0.065, segs=6)
                b_roof_ridge.add_box(ex - 0.04, ex + 0.04, ey - 0.04, ey + 0.04, ez - 0.14, ez - 0.05)

# Gable Hip Barrel Tiles + 瓦当/滴水
N_TILES_GABLE = 34
for sy_sgn in (-1.0, 1.0):
    for ir in range(1, N_TILES_GABLE):
        dx = -ROOF_DX_EAVE + 2.0 * ROOF_DX_EAVE * (ir / N_TILES_GABLE)
        adx = abs(dx)
        if adx >= ROOF_DX_EAVE - 0.16:
            continue
        tu_s = 0.0 if adx <= ROOF_X_SHANHUA else (adx - ROOF_X_SHANHUA) / (ROOF_DX_EAVE - ROOF_X_SHANHUA) + 0.04
        if tu_s >= 0.94:
            continue
        pts = []
        for k in range(6):
            tu = tu_s + (1.0 - tu_s) * (k / 5.0)
            ya = Y_SHANHUA + (ROOF_Y_EAVE - Y_SHANHUA) * tu
            xl = ROOF_X_SHANHUA + (ROOF_DX_EAVE - ROOF_X_SHANHUA) * tu
            tv_a = min(1.0, adx / max(0.1, xl))
            z = roof_z_base(xl) + ROOF_LIFT * corner_lift(xl, ya) * (tv_a ** 2.2) + 0.045
            pts.append((XC + dx, sy_sgn * ya, z))
        b_roof_deck.add_tube_strip(pts, radius=0.052, sides=4)
        ex, ey, ez = pts[-1]
        b_roof_ridge.add_cyl(ex, ey, ez - 0.06, ez + 0.06, 0.065, 0.065, segs=6)
        b_roof_ridge.add_box(ex - 0.04, ex + 0.04, ey - 0.04, ey + 0.04, ez - 0.14, ez - 0.05)

# Tightly tucked interior attic closure box (strictly below roof cavity)
b_roof_attic.add_box(XC - 5.10, XC + 5.10, -15.5, 15.5, Z_DG_TOP - 0.02, Z_DG_TOP + 0.22)

b_roof_deck.finalize()
b_roof_ridge.finalize()
b_roof_gable.finalize()
b_roof_attic.finalize()

# ==============================================================================
# 11. BUILD 09 远景场地与山水环境 · 渲染用 (HERO CONTEXT ONLY, EXCLUDED FROM GLB)
# ==============================================================================

b_ctx_ground = MeshBatch("远景演武场与土坡地基", COL_09, MAT_COURTYARD, uv_scale=0.14)
b_ctx_hill   = MeshBatch("东侧连岗丘陵",         COL_09, MAT_GRASS_HILL, uv_scale=0.10, smooth=True)
b_ctx_water  = MeshBatch("西侧河道水面",         COL_09, MAT_WATER, uv_scale=0.10)
b_ctx_pine   = MeshBatch("园林苍松树冠",         COL_09, MAT_PINE, uv_scale=0.3, smooth=True)
b_ctx_trunk  = MeshBatch("园林苍松树干",         COL_09, MAT_TRUNK, uv_scale=0.4)

# Expansive ceremonial forecourt + continuous horizon ground (no cutoff edge in Hero camera!)
b_ctx_ground.add_box(-320.0, 260.0, -320.0, 320.0, -0.40, -0.02)
# Subtle central stone pathway leading westward from the central steps across the forecourt
b_ctx_ground.add_box(-140.0, -10.34, -2.50, 2.50, -0.02, 0.025)
# Distant west river ribbon ("前带河流")
b_ctx_water.add_box(-180.0, -140.0, -300.0, 300.0, -0.03, 0.03)

# Wide continuous rolling earthen hills east behind the hall ("后拥连岗")
hill_grid = []
NH_X, NH_Y = 16, 36
for ix in range(NH_X + 1):
    tx = ix / NH_X
    hx = 16.0 + tx * 110.0
    row = []
    for iy in range(NH_Y + 1):
        ty = -1.0 + 2.0 * (iy / NH_Y)
        hy = ty * 210.0
        ridge_h = (math.sin(tx * math.pi * 0.88) ** 1.2) * (9.5 + 3.2 * math.cos(ty * 4.5) + 1.8 * math.sin(ty * 9.0 + 0.7))
        row.append((hx, hy, max(-0.05, ridge_h)))
    hill_grid.append(row)
b_ctx_hill.add_solid_surface(hill_grid, 0.60)

# Keep 09 landscape serene and architectural (expansive courtyard + rolling rear hills, no toy cone trees)
b_ctx_ground.finalize()
b_ctx_hill.finalize()
b_ctx_water.finalize()
# Clean unused empty batches
b_ctx_pine.bm.free()
b_ctx_trunk.bm.free()

# ==============================================================================
# 12. NATURAL SUNLIT SKY ENVIRONMENT & CAMERAS (HERO + FRONT + SIDE + OBLIQUE)
# ==============================================================================

world = bpy.data.worlds.new("圆明园晴日天空")
scene.world = world
world.use_nodes = True
wnt = world.node_tree
wnt.nodes.clear()
w_out = wnt.nodes.new("ShaderNodeOutputWorld")
w_bg  = wnt.nodes.new("ShaderNodeBackground")
w_sky = wnt.nodes.new("ShaderNodeTexSky")
w_sky.sky_type = 'MULTIPLE_SCATTERING'
w_sky.sun_disc = True
w_sky.sun_elevation = math.radians(28.0)
w_sky.sun_rotation = math.radians(56.0)   # Warm golden afternoon sun from Southwest-West onto the West facade!
w_sky.air_density = 1.25
w_sky.aerosol_density = 1.40 if hasattr(w_sky, "aerosol_density") else 1.40
if hasattr(w_sky, "dust_density"):
    w_sky.dust_density = 1.40
w_sky.ozone_density = 1.5
w_bg.inputs["Strength"].default_value = 0.85
wnt.links.new(w_sky.outputs["Color"], w_bg.inputs["Color"])
wnt.links.new(w_bg.outputs["Background"], w_out.inputs["Surface"])

def add_camera(name, loc, target, cam_type='PERSP', lens=42.0, ortho_scale=42.0):
    cdata = bpy.data.cameras.new(name)
    cdata.type = cam_type
    cdata.lens = lens
    cdata.ortho_scale = ortho_scale
    cdata.clip_end = 500.0
    cobj = bpy.data.objects.new(name, cdata)
    cobj.location = Vector(loc)
    direction = Vector(target) - cobj.location
    cobj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
    COL_07.objects.link(cobj)
    return cobj

# 1. Hero Perspective Camera (Grand architectural eye-slightly-elevated composition, 2940x1912)
cam_hero = add_camera("Hero_主图视角", (-44.5, -26.5, 8.6), (0.8, 0.4, 5.7), cam_type='PERSP', lens=46.0)
# 2. West Front Orthographic Elevation (matching v01/v02 Camera B framing at meter scale)
cam_front = add_camera("Front_正西立面", (-65.0, 0.0, 6.0), (0.0, 0.0, 6.0), cam_type='ORTHO', ortho_scale=42.5)
# 3. South Side Orthographic Elevation (matching v01/v02 Camera C framing at meter scale)
cam_side = add_camera("Side_正南侧面", (0.0, -65.0, 6.0), (0.0, 0.0, 6.0), cam_type='ORTHO', ortho_scale=25.5)
# 4. Southwest Oblique Orthographic View (matching v01/v02 Camera A framing at meter scale)
cam_oblique = add_camera("Oblique_西南斜俯视", (-48.0, -34.0, 26.5), (0.5, 0.0, 4.8), cam_type='ORTHO', ortho_scale=45.5)

scene.camera = cam_hero

# ==============================================================================
# 13. EMBEDDED DOCUMENTATION (ALIGNED WITH IVAN666JJJ'S REVIEW CALIBRATION)
# ==============================================================================

txt = bpy.data.texts.new("阅读我 · v0.3 依据口径与交付说明")
txt.write(f"""山高水长｜引见楼　三维复原精建稿（v0.3 · 米制交付版）

【三层证据口径（严格不混入实测）】
1. 文献可复核确证：
   - 位置与朝向：圆明园西南隅，主楼朝西，前临平衍演武场、后拥连岗、前带河流；
   - 层数与面阔：上下两层重楼，各面阔九间（西向九楹）；
   - 匾额：乾隆御书「山高水长」匾额（见《钦定日下旧闻考》卷八十一）；
   - 楼前武帐与元宵火戏场地：见圆明园管理处尤李《圆明园山高水长武帐宴探析》转述国图样式雷 018-1 号《引见楼前蒙古包及焰火布置平面图》。
2. 据《圆明园四十景图咏》判读（绘画参照，非测绘）：
   - 屋顶大类：卷棚歇山顶（无硬直正脊，弧顶过脊），灰瓦素雅园林官式风貌；
   - 楼前宽阔石台基/月台与西正面长廊格局。
3. 按画册比例与清式权衡估算（非实测，待国图 018-7 / 018-4-1 原档核对）：
   - 米制折算基准：取清代官式次间 ≈ 3.60 m（明间 4.32 m、次间 3.60 m、尽间 3.24 m，通面阔 32.40 m）；所有米制尺寸随开间尺度等比浮动。
   - 柱网与进深：四排柱前后廊，总柱心进深 11.16 m（3.10 开间），前后廊心距 2.16 m（0.60 开间）。
   - 台基与层高：三段式青白石台基总高 1.52 m（0.42 开间），西中单踏步配垂带石、象眼与抱鼓石；首层柱高 3.64 m（高径比 9.33）、上层柱高 3.10 m（高径比 8.99，二/一层比 0.85）。
   - 上下层出檐比例：下层腰檐（独立集合 06c，默认开启，待 018-7/018-4-1 与高清图咏核对）出挑 1.30 m（0.36 开间）；上层大屋顶出挑 2.05 m（0.57 开间），上下出檐比 ≈ 0.63 : 1。
   - 歇山收山口径：本版自端柱中线（Y=±16.20 m）内收 1.00 m（约 0.28 开间，含博风板与排山收进估算），较 v0.2 收紧以贴近清式常例；总高约 12.0 m。
   - 材质与细部：全部采用 Blender 自制程序化 PBR 材质与本脚本自绘贴图（青白石、青砖墁地、磨砖灰墙、青绿彩画带、御书匾额），无来源不明外部贴图。

【GLB 导出规格】
- 原点 (0, 0, 0) 位于台基中心底面；米制；导出 Y-up；不做 Draco 压缩；仅包含主楼、台基踏跺与近景青砖基底（排除远景集合 09）。
""")

# Save .blend file next to script (or under repo public/models when exporting)
blend_path = os.path.join(SCRIPT_DIR, "shangaoshuichang_v03.blend")
bpy.ops.wm.save_as_mainfile(filepath=blend_path)

# Print detailed mesh & triangle budget summary
total_tris = 0
glb_tris = 0
for o in bpy.data.objects:
    if o.type == 'MESH':
        o.data.calc_loop_triangles()
        nt = len(o.data.loop_triangles)
        total_tris += nt
        in_09 = any(c.name.startswith("09") for c in o.users_collection)
        if not in_09:
            glb_tris += nt
print(f"SUCCESS: Saved {blend_path}")
print(f"Total objects: {len(bpy.data.objects)} | Total tris: {total_tris:,} | GLB-only tris: {glb_tris:,}")
print(f"Ridge Z: {ROOF_Z_RIDGE:.3f} m | Platform Z: {Z_PLAT:.3f} m | Depth: {2*DX_EAVE:.2f} m | Width: {2*Y_END:.2f} m")
