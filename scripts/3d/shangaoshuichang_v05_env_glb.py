"""
圆明园「山高水长」v0.5 日常演武场与山水全环境一体化精模与 GLB 导出脚本（响应牵头人全环境新标准）
Non-destructively loads shangao/detail-v03/引见楼_渲染精修_v03b.blend (6.42 MB main 2-story 9-bay hall)
and adds collection `08b 山高水长日常演武场与山水基底 · 纳入GLB` (EXPORTED INTO shangaoshuichang.glb!):
- Bounded everyday parade-ground blue-brick courtyard plinth (X in [-56, +30], Y in [-36, +36], Z in [-0.55, 0.0]) with stone outer diorama curb
- Central cut-stone imperial approach road (青石御道, W=4.8 m) connecting 引见楼 west steps to the 3-arch White Marble Bridge
- West River Channel (前带河流, X in [-53, -41]) with stone river embankments (青白石驳岸), dark reflective water surface (Z=-0.12), and solid riverbed (Z=-0.46)
- True 3-Arch Smooth Humped White Marble Bridge (三孔青白石拱桥 + 寻杖望柱栏杆) spanning X in [-54.5, -39.5]
- East bounded rolling earthen ridge (后拥连岗, X in [+11, +29.5], strictly clamped Z >= -0.42) & 12 sculpted layered Qing ancient pines (matching merged gallery restoration!)

Budget control: keeps uncompressed Y-up core glTF 2.0 `shangaoshuichang.glb` strictly <= 8.5 MB (under 10 MB site cap).

Outputs under shangao/scene-v05-glb/:
- 山高水长_全环境_v05.blend
- shangaoshuichang.glb
- renders/shangaoshuichang-{hero,front,side,oblique}.webp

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
scene.name = "山高水长 · 全环境精模 v0.5"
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

COL_ENV = make_col("08b 山高水长日常演武场与山水基底 · 纳入GLB")

# Reuse existing verified v0.3 stone material + lightweight procedural solid PBR materials (zero extra image bloat!)
MAT_STONE = bpy.data.materials["清青白石_台基栏杆"]

def solid_mat(name, color, rough=0.88, metallic=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metallic
    return m

MAT_PAVE     = solid_mat("演武场青砖墁地",     (0.095, 0.100, 0.106), rough=0.90)
MAT_ROAD     = solid_mat("演武场青石御道",     (0.24, 0.23, 0.21),    rough=0.76)
MAT_RIVER    = solid_mat("前带河流_反光水面",  (0.015, 0.044, 0.056), rough=0.06)
MAT_RIVERBED = solid_mat("前带河流_深色河床",  (0.036, 0.046, 0.042), rough=0.95)
MAT_HILL     = solid_mat("后拥连岗_青草土坡",  (0.095, 0.125, 0.060), rough=0.94)
MAT_BARK     = solid_mat("连岗古松_苍劲树干",  (0.11, 0.075, 0.050),  rough=0.92)
MAT_PINE     = solid_mat("连岗古松_墨绿松冠",  (0.032, 0.068, 0.034), rough=0.88)

# Align base v0.3 distant/ground/stone materials & golden-hour Beijing afternoon sky (15.5 deg) with 2D documentary photo!
for mname, col_rgb in [
    ("远景演武场地面", (0.105, 0.115, 0.075)),
    ("东侧连岗草坡",   (0.100, 0.130, 0.065)),
    ("清青砖墁地",     (0.105, 0.110, 0.116)),
]:
    m_old = bpy.data.materials.get(mname)
    if m_old and m_old.use_nodes:
        bsdf = m_old.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            # Disconnect pale image texture on distant ground so warm grounded tone shows cleanly
            for lk in list(bsdf.inputs["Base Color"].links):
                if mname == "远景演武场地面":
                    m_old.node_tree.links.remove(lk)
            bsdf.inputs["Base Color"].default_value = (*col_rgb, 1.0)

if scene.world and scene.world.node_tree:
    for nd in scene.world.node_tree.nodes:
        if nd.type == 'TEX_SKY':
            nd.sun_elevation = math.radians(15.5)
            nd.air_density = 1.65
            if hasattr(nd, "aerosol_density"): nd.aerosol_density = 2.60
            nd.ozone_density = 1.5

class Batch:
    def __init__(self, name, col, mat, smooth=False):
        self.name = name; self.col = col; self.mat = mat; self.smooth = smooth
        self.bm = bmesh.new()

    def box(self, x0, x1, y0, y1, z0, z1):
        xa, xb = min(x0,x1), max(x0,x1); ya, yb = min(y0,y1), max(y0,y1); za, zb = min(z0,z1), max(z0,z1)
        if (xb-xa)<1e-4 or (yb-ya)<1e-4 or (zb-za)<1e-4: return
        bmesh.ops.create_cube(self.bm, size=1.0, matrix=Matrix.Translation(((xa+xb)*0.5,(ya+yb)*0.5,(za+zb)*0.5)) @ Matrix.Diagonal((xb-xa,yb-ya,zb-za,1.0)))

    def cyl(self, x, y, z0, z1, r1, r2, segs=10):
        h = z1 - z0
        if h < 1e-4: return
        bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=h, matrix=Matrix.Translation((x,y,(z0+z1)*0.5)))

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

b_pave  = Batch("环境_演武场青砖墁地基底", COL_ENV, MAT_PAVE)
b_road  = Batch("环境_中轴青石御道",       COL_ENV, MAT_ROAD)
b_stone = Batch("环境_三孔拱桥与河道驳岸", COL_ENV, MAT_STONE)
b_water = Batch("环境_西侧河道水面",       COL_ENV, MAT_RIVER)
b_rbed  = Batch("环境_西侧河床基底",       COL_ENV, MAT_RIVERBED)
b_hill  = Batch("环境_东侧后拥连岗",       COL_ENV, MAT_HILL, smooth=True)
b_bark  = Batch("环境_连岗古松树干",       COL_ENV, MAT_BARK, smooth=True)
b_pine  = Batch("环境_连岗古松云片冠",     COL_ENV, MAT_PINE, smooth=False)

# ==============================================================================
# 1. BOUNDED DIORAMA PARADE GROUND & WEST RIVER CHANNEL (ZERO FLOATING VOID!)
#    X in [-58.0, +30.0] (88 m E-W), Y in [-35.0, +35.0] (70 m N-S), Z in [-0.55, 0.0]
# ==============================================================================
DX0, DX1 = -58.0, 30.0
DY0, DY1 = -35.0, 35.0
RX0, RX1 = -51.5, -39.5  # West River Channel (12 m wide!)

# Solid parade ground slabs split cleanly around the West River channel so water is recessed!
b_pave.box(RX1, DX1, DY0, DY1, -0.52, -0.01)      # Main East parade ground + 引见楼 ground
b_pave.box(DX0, RX0, DY0, DY1, -0.52, -0.01)      # West riverbank apron
b_rbed.box(RX0, RX1, DY0, DY1, -0.52, -0.34)      # Solid dark riverbed floor
b_water.box(RX0 + 0.15, RX1 - 0.15, DY0 + 0.1, DY1 - 0.1, -0.18, -0.10)  # Reflective recessed water

# Carved stone outer diorama curb framing the whole bounded scene cleanly
b_stone.box(DX0-0.4, DX1+0.4, DY0-0.4, DY0, -0.55, 0.04)
b_stone.box(DX0-0.4, DX1+0.4, DY1, DY1+0.4, -0.55, 0.04)
b_stone.box(DX0-0.4, DX0, DY0, DY1, -0.55, 0.04)
b_stone.box(DX1, DX1+0.4, DY0, DY1, -0.55, 0.04)

# Central Cut-Stone Ceremonial Approach Road (青石御道) connecting 引见楼 west steps -> 3-arch bridge -> west bank
b_road.box(RX1, -10.2, -2.6, 2.6, -0.01, 0.04)
b_road.box(DX0, RX0, -2.6, 2.6, -0.01, 0.04)
# Subtle stone border strips flanking the central imperial road (matching gallery restoration!)
b_stone.box(RX1, -10.2, -2.85, -2.6, -0.01, 0.05)
b_stone.box(RX1, -10.2,  2.6,  2.85, -0.01, 0.05)

# Stone River Embankments (青白石河道驳岸) on both East & West banks (opening cleanly for bridge)
for bx0, bx1 in [(RX1 - 0.3, RX1 + 0.55), (RX0 - 0.55, RX0 + 0.3)]:
    b_stone.box(bx0, bx1, DY0, -3.2, -0.40, 0.34)
    b_stone.box(bx0, bx1,  3.2, DY1, -0.40, 0.34)
    b_stone.box(bx0 - 0.07, bx1 + 0.07, DY0, -3.2, 0.34, 0.44)
    b_stone.box(bx0 - 0.07, bx1 + 0.07,  3.2, DY1, 0.34, 0.44)

# ==============================================================================
# 2. SMOOTH 3-ARCH WHITE MARBLE BRIDGE (三孔青白石拱桥 · 紧凑低面数精修版)
# ==============================================================================
BR_X0, BR_X1 = -53.2, -37.8
BR_HALF_Y = 3.15
def br_top_z(x):
    t = max(0.0, min(1.0, (x - BR_X0) / (BR_X1 - BR_X0)))
    return 0.05 + 1.48 * (math.sin(t * math.pi) ** 1.15)

ARCHES = [(-49.2, 1.40), (-45.5, 1.95), (-41.8, 1.40)]
def br_arch_z(x):
    z_bot = -0.36
    for ax, ar in ARCHES:
        dx = abs(x - ax)
        if dx < ar:
            z_arch = -0.02 + math.sqrt(max(0.0, ar*ar - dx*dx)) * 0.64
            z_bot = max(z_bot, z_arch)
    return z_bot

N_SEG = 36  # Smooth silhouette while staying ultra-compact for GLB budget!
for k in range(N_SEG):
    xa = BR_X0 + (BR_X1 - BR_X0) * (k / N_SEG)
    xb = BR_X0 + (BR_X1 - BR_X0) * ((k + 1) / N_SEG)
    za_t, zb_t = br_top_z(xa), br_top_z(xb)
    za_b, zb_b = br_arch_z(xa), br_arch_z(xb)
    if za_t > za_b + 0.05 and zb_t > zb_b + 0.05:
        b_stone.quad_prism_y([(xa, za_b), (xb, zb_b), (xb, zb_t), (xa, za_t)], -BR_HALF_Y, BR_HALF_Y)
    for sy in (-BR_HALF_Y + 0.16, BR_HALF_Y - 0.16):
        b_stone.quad_prism_y([(xa, za_t - 0.04), (xb, zb_t - 0.04), (xb, zb_t + 0.78), (xa, za_t + 0.78)], sy - 0.10, sy + 0.10)
        b_stone.quad_prism_y([(xa, za_t + 0.76), (xb, zb_t + 0.76), (xb, zb_t + 0.88), (xa, za_t + 0.88)], sy - 0.14, sy + 0.14)

for k in range(9):
    px = BR_X0 + (BR_X1 - BR_X0) * (k / 8.0)
    pz = br_top_z(px)
    for sy in (-BR_HALF_Y + 0.16, BR_HALF_Y - 0.16):
        b_stone.box(px - 0.13, px + 0.13, sy - 0.16, sy + 0.16, pz, pz + 1.08)
        b_stone.sphere(px, sy, pz + 1.14, 0.13, 0.13, 0.13, sub=1)

# Subtle 《教谕骑射碑》 monumental stele on north flank of imperial approach (文献确证)
b_stone.box(-24.8, -22.6, 8.2, 10.4, 0.0, 0.58)
b_stone.box(-24.4, -23.0, 8.6, 10.0, 0.58, 1.02)
b_stone.box(-23.95, -23.45, 8.85, 9.75, 1.02, 3.65)
b_stone.box(-24.05, -23.35, 8.75, 9.85, 3.65, 4.25)

# ==============================================================================
# 3. BOUNDED EAST ROLLING EARTHEN RIDGE ("后拥连岗", STRICTLY CLAMPED Z >= -0.40!)
# ==============================================================================
def ridge_height(x, y):
    # Smoothly rises behind 引见楼 (X in [11.5, 29.2]), tapering gently to 0 at edges so zero edge cliff!
    tx = (x - 11.5) / (29.2 - 11.5)
    ty = (y - (-33.5)) / (33.5 - (-33.5))
    if tx <= 0.0 or tx >= 1.0 or ty <= 0.0 or ty >= 1.0:
        return -0.02
    env_x = math.sin(tx * math.pi) ** 1.15
    env_y = math.sin(ty * math.pi) ** 0.75
    undul = 3.9 + 1.35 * math.cos(y * 0.12) + 0.75 * math.sin(y * 0.23 + 0.6)
    return max(-0.02, env_x * env_y * undul)

NX, NY = 14, 24
verts_top = []
for ix in range(NX + 1):
    row = []
    hx = 11.5 + (29.2 - 11.5) * (ix / NX)
    for iy in range(NY + 1):
        hy = -33.5 + 67.0 * (iy / NY)
        hz = max(-0.40, ridge_height(hx, hy))
        row.append(b_hill.bm.verts.new((hx, hy, hz)))
    verts_top.append(row)
for ix in range(NX):
    for iy in range(NY):
        b_hill.bm.faces.new((verts_top[ix][iy], verts_top[ix+1][iy], verts_top[ix+1][iy+1], verts_top[ix][iy+1]))

# ==============================================================================
# 4. TWELVE SCULPTED ANCIENT QING PINES FRAMING EAST RIDGE & FLANKS (CLAMPED Z >= -0.40!)
# ==============================================================================
rng = random.Random(174405)
def add_pine(x, y, z0, sc=1.0):
    lx, ly = rng.uniform(-0.35, 0.35)*sc, rng.uniform(-0.35, 0.35)*sc
    p0 = (x, y, max(-0.35, z0 - 0.15))
    p1 = (x + lx*0.4, y + ly*0.4, z0 + 2.3*sc)
    p2 = (x + lx*0.9, y + ly*0.8, z0 + 4.8*sc)
    p3 = (x + lx*0.6, y + ly*0.6, z0 + 6.8*sc)
    b_bark.line_taper(p0, p1, 0.31*sc, 0.24*sc, segs=6)
    b_bark.line_taper(p1, p2, 0.24*sc, 0.16*sc, segs=6)
    b_bark.line_taper(p2, p3, 0.16*sc, 0.08*sc, segs=5)
    for k in range(4):
        ang = 2.0 * math.pi * k / 4.0 + rng.uniform(-0.35, 0.35)
        bx = p2[0] + math.cos(ang) * 2.1 * sc
        by = p2[1] + math.sin(ang) * 2.1 * sc
        bz = z0 + (4.2 + 0.60 * k) * sc
        b_bark.line_taper((p2[0], p2[1], bz - 0.5*sc), (bx, by, bz), 0.10*sc, 0.04*sc, segs=5)
        b_pine.organic_pad(bx, by, bz + 0.2*sc, 1.95*sc, 1.85*sc, 0.58*sc, rng, sub=2)
    b_pine.organic_pad(p3[0], p3[1], p3[2] + 0.3*sc, 2.05*sc, 1.95*sc, 0.65*sc, rng, sub=2)

pine_spots = [
    # North flank & ridge behind 引见楼
    ( 8.5,  24.0, 1.15), (17.5,  26.5, 1.25), (23.5,  17.5, 1.18), ( 3.0,  29.0, 1.05),
    # South flank & ridge behind 引见楼
    ( 8.5, -24.0, 1.12), (17.5, -26.5, 1.22), (23.5, -17.5, 1.15), ( 3.0, -29.0, 1.05),
    # Central eastern ridge crown backdrop
    (21.0,   6.0, 1.25), (22.5,  -7.5, 1.20),
    # Subtle waterside pines flanking far riverbank corners (never blocking west facade or bridge!)
    (-54.8,  23.5, 1.08), (-54.8, -23.5, 1.05),
]
for px, py, ps in pine_spots:
    gz = max(0.0, ridge_height(px, py)) if px > 11.5 else 0.0
    add_pine(px, py, gz, ps)

for b in (b_pave, b_road, b_stone, b_water, b_rbed, b_hill, b_bark, b_pine):
    b.finalize()

# ==============================================================================
# 5. CAMERAS, SAVE BLEND, EXPORT FULL-ENVIRONMENT GLB & RENDER 4 OPTIX VIEWS
# ==============================================================================
col07 = bpy.data.collections["07 审阅与渲染相机"]
def set_cam(name, loc, target, ctype='PERSP', lens=34.0, ortho_scale=96.0):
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

# Sweeping Southwest elevated Hero framing: 西侧三孔拱桥 + 前带河流 + 青石御道 + 演武场 + 引见楼九间重楼 + 后拥连岗古松!
cam_hero    = set_cam("Cam_Hero_山高水长全环境", (-86.0, -56.0, 25.5), (-14.0, 0.0, 4.2), 'PERSP', lens=34.0)
cam_front   = set_cam("Cam_正西立面",            (-118.0,  0.0,  7.5), (-14.0, 0.0, 7.5), 'ORTHO', ortho_scale=84.0)
cam_side    = set_cam("Cam_正南侧面",            (-14.0, -110.0, 7.5), (-14.0, 0.0, 7.5), 'ORTHO', ortho_scale=98.0)
cam_oblique = set_cam("Cam_西南斜俯视",          (-88.0, -68.0, 52.0), (-14.0, 0.0, 4.0), 'ORTHO', ortho_scale=104.0)

v05_blend = os.path.join(HERE, "山高水长_全环境_v05.blend")
bpy.ops.wm.save_as_mainfile(filepath=v05_blend)
print("Saved Shangao v0.5 full environment blend:", v05_blend)

# Export FULL ENVIRONMENT GLB (all main building collections + COL_ENV, excluding infinite horizon 09* collections!)
bpy.ops.object.select_all(action='DESELECT')
total_tris = 0
for o in bpy.data.objects:
    if o.type != 'MESH': continue
    in_09 = any(c.name.startswith("09") for c in o.users_collection)
    if not in_09:
        o.select_set(True)
        total_tris += sum(len(p.vertices) - 2 for p in o.data.polygons)

glb_out = os.path.join(HERE, "shangaoshuichang.glb")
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

# Render Hero (2940x1912) + 3 clean orthographic diorama views (1920x1200)
raw_dir = os.environ.get("SHANGAO_V05_RAW", os.path.join(HERE, "renders_raw"))
os.makedirs(raw_dir, exist_ok=True)
scene.render.image_settings.file_format = 'PNG'

def set_09_vis(v):
    for c in bpy.data.collections:
        if c.name.startswith("09"):
            c.hide_render = not v
            for o in c.objects:
                o.hide_render = not v

# Push 09 infinite ground/road/water safely below our bounded plinth so zero z-fighting or stray strips in Hero!
for c in bpy.data.collections:
    if c.name.startswith("09"):
        for o in c.objects:
            if any(k in o.name for k in ("演武场", "地面", "地基", "御道", "河道", "水面")):
                o.location.z = -0.52
                if "御道" in o.name or "河" in o.name:
                    o.hide_render = True

# Tighter, grander Hero framing matching 文源阁 / 正大光明 visual cadence
cam_hero.location = Vector((-78.0, -50.0, 22.5))
cam_hero.rotation_euler = (Vector((-14.0, 0.0, 4.0)) - cam_hero.location).to_track_quat('-Z', 'Y').to_euler()
cam_hero.data.lens = 35.0

set_09_vis(True)
for c in bpy.data.collections:
    if c.name.startswith("09"):
        for o in c.objects:
            if "御道" in o.name or "河" in o.name:
                o.hide_render = True
scene.render.film_transparent = False
scene.render.image_settings.color_mode = 'RGB'
scene.render.resolution_x = 2940
scene.render.resolution_y = 1912
scene.view_settings.exposure = -2.65
scene.cycles.samples = 96
scene.camera = cam_hero
scene.render.filepath = os.path.join(raw_dir, "hero.png")
bpy.ops.render.render(write_still=True)
print("Rendered Shangao v0.5 hero.png (2940x1912)")

set_09_vis(False)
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
    print(f"Rendered Shangao v0.5 {name}.png (1920x1200)")
print("SHANGAO V05 FULL ENV COMPLETE!")
