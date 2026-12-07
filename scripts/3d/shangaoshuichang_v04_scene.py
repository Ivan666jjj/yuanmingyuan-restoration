"""
圆明园「山高水长」v0.4 方向 A：武帐与元宵火戏全景区版（日景全景 + 元宵火戏夜景 · 精修版）
Non-destructively builds upon shangao/detail-v03/引见楼_渲染精修_v03b.blend,
adding collection `09b 武帐与元宵火戏景区`:
- Imperial Great Yurt ("武帐" 大蒙古包, D=14m) + 4 flanking subsidiary yurts with smooth revolved dome geometry
- Ceremonial stone approach road (御道), riding/archery track (马道), and imperial stele (教谕骑射碑示意)
- Yuanxiao Lantern Festival Firework Archway (with traditional Qing tiled roof caps) & flanking stands
- West River Channel & true 3-arch smooth humped White Marble Bridge ("前带河流")
- Festival Palace Lanterns along 引见楼 9-bay eaves + warm candlelit lattice windows + classical golden beaded fireworks + Fog Glow bloom (night mode)

Outputs (2940x1912 WebP, OptiX GPU Cycles):
- shangao/scene-v04/renders/shangaoshuichang-scene-day.webp
- shangao/scene-v04/renders/shangaoshuichang-lantern-night.webp
"""

import os
import math
import random
import bpy
import bmesh
from mathutils import Vector, Matrix

scene = bpy.context.scene
scene.name = "山高水长 · 武帐与元宵火戏全景区 v0.4"
scene.render.engine = 'CYCLES'
try:
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'OPTIX'
    prefs.get_devices()
    has_gpu = False
    for d in prefs.devices:
        if d.type == 'OPTIX':
            d.use = True; has_gpu = True
        else:
            d.use = False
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

COL_FEST  = make_col("09b 武帐与元宵火戏景区")
COL_NIGHT = make_col("09c 元宵夜景灯火与焰火")

# ==============================================================================
# 1. MATERIALS FOR YURTS, FIREWORK ARCHWAY, BRIDGE, LANTERNS & CLASSICAL FIREWORKS
# ==============================================================================

def make_mat(name, color, rough=0.75, metallic=0.0, emit_color=None, emit_strength=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metallic
    if emit_color is not None and emit_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = (*emit_color, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emit_strength
    return m

MAT_STONE       = bpy.data.materials["清青白石_台基栏杆"]
MAT_CRIMSON     = bpy.data.materials["朱红漆木构"]
MAT_GOLD        = bpy.data.materials["贴金装饰线"]
MAT_DOUGONG     = bpy.data.materials["斗栱青绿彩饰"]
MAT_TILE        = bpy.data.materials["青灰筒瓦屋面"]

MAT_FELT_WHITE  = make_mat("武帐象牙白毡",     (0.80, 0.76, 0.68), rough=0.88)
MAT_FELT_TRIM   = make_mat("武帐明黄织锦缘",   (0.74, 0.50, 0.10), rough=0.58)
MAT_FELT_BLUE   = make_mat("武帐藏青云纹带",   (0.09, 0.16, 0.28), rough=0.68)
MAT_ROPE        = make_mat("风绳棕麻",         (0.35, 0.27, 0.19), rough=0.90)
MAT_TRACK       = make_mat("骑射夯土马道",     (0.33, 0.26, 0.19), rough=0.95)
MAT_RIVER       = make_mat("西河反光水面",     (0.03, 0.06, 0.09), rough=0.06)
# Deep saturated imperial crimson lantern glow (stays warm red-orange under AgX!)
MAT_LANTERN     = make_mat("元宵红宫灯发光",   (0.75, 0.08, 0.02), rough=0.35, emit_color=(1.0, 0.14, 0.02), emit_strength=4.8)
MAT_LANTERN_DAY = make_mat("红宫灯日景",       (0.64, 0.09, 0.04), rough=0.45)
# Saturated golden-amber classical Qing gunpowder sparks (avoid AgX blowout to white!)
MAT_FIRE_TRAIL  = make_mat("古法金橘焰火尾迹", (1.0, 0.30, 0.03), rough=0.2, emit_color=(1.0, 0.26, 0.02), emit_strength=7.5)
MAT_FIRE_SPARK  = make_mat("古法琥珀星火珠",   (1.0, 0.58, 0.10), rough=0.2, emit_color=(1.0, 0.54, 0.08), emit_strength=16.0)
MAT_WIN_GLOW    = make_mat("元宵武帐暖灯",     (0.95, 0.55, 0.16), rough=0.4, emit_color=(1.0, 0.45, 0.10), emit_strength=2.8)

# Slightly deepen the expansive演武场 ground and distant hills so daytime afternoon light reads rich and tactile
def tint_existing_ground():
    for mname, mult in [("精修无缝演武场地面", 0.72), ("精修东侧连岗", 0.74), ("远岫淡青远山", 0.78)]:
        m = bpy.data.materials.get(mname)
        if not m or not m.use_nodes:
            continue
        nt = m.node_tree
        for n in nt.nodes:
            if n.type == 'VALTORGB':
                for e in n.color_ramp.elements:
                    e.color = (e.color[0]*mult, e.color[1]*mult, e.color[2]*mult, e.color[3])
            elif n.type == 'BSDF_PRINCIPLED' and not n.inputs["Base Color"].is_linked:
                c = n.inputs["Base Color"].default_value
                n.inputs["Base Color"].default_value = (c[0]*mult, c[1]*mult, c[2]*mult, 1.0)

tint_existing_ground()

class Batch:
    def __init__(self, name, col, mat, smooth=False):
        self.name = name; self.col = col; self.mat = mat; self.smooth = smooth
        self.bm = bmesh.new()

    def box(self, x0, x1, y0, y1, z0, z1):
        xa, xb = min(x0,x1), max(x0,x1); ya, yb = min(y0,y1), max(y0,y1); za, zb = min(z0,z1), max(z0,z1)
        if (xb-xa)<1e-4 or (yb-ya)<1e-4 or (zb-za)<1e-4: return
        bmesh.ops.create_cube(self.bm, size=1.0, matrix=Matrix.Translation(((xa+xb)*0.5,(ya+yb)*0.5,(za+zb)*0.5)) @ Matrix.Diagonal((xb-xa,yb-ya,zb-za,1.0)))

    def cyl(self, x, y, z0, z1, r1, r2, segs=24):
        h = z1 - z0
        if h < 1e-4: return
        bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=h, matrix=Matrix.Translation((x,y,(z0+z1)*0.5)))

    def revolve_profile(self, xc, yc, rz_points, segs=48, cap_top=True, cap_bottom=True):
        """Build ONE continuous smooth revolved surface from list of (radius, z) tuples."""
        rings = []
        for r, z in rz_points:
            ring = []
            for k in range(segs):
                ang = 2.0 * math.pi * k / segs
                ring.append(self.bm.verts.new((xc + r * math.cos(ang), yc + r * math.sin(ang), z)))
            rings.append(ring)
        for i in range(len(rings) - 1):
            r0, r1 = rings[i], rings[i + 1]
            for k in range(segs):
                kn = (k + 1) % segs
                self.bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
        if cap_bottom and rz_points[0][0] > 1e-4:
            self.bm.faces.new(list(reversed(rings[0])))
        if cap_top and rz_points[-1][0] > 1e-4:
            self.bm.faces.new(rings[-1])

    def line_rod(self, p0, p1, radius, segs=6):
        v0, v1 = Vector(p0), Vector(p1)
        dv = v1 - v0
        if dv.length < 1e-4: return
        rot = dv.to_track_quat('Z', 'Y').to_matrix().to_4x4()
        bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=segs, radius1=radius, radius2=radius, depth=dv.length, matrix=Matrix.Translation((v0+v1)*0.5) @ rot)

    def sphere(self, x, y, z, rx, ry, rz, sub=2):
        bmesh.ops.create_icosphere(self.bm, subdivisions=sub, radius=1.0, matrix=Matrix.Translation((x,y,z)) @ Matrix.Diagonal((rx,ry,rz,1.0)))

    def quad_prism(self, quad_xz_list, y0, y1):
        """Extrude a 2D polygon in XZ plane along Y from y0 to y1."""
        v_front = [self.bm.verts.new((x, y0, z)) for (x, z) in quad_xz_list]
        v_back  = [self.bm.verts.new((x, y1, z)) for (x, z) in quad_xz_list]
        n = len(quad_xz_list)
        self.bm.faces.new(v_front)
        self.bm.faces.new(list(reversed(v_back)))
        for i in range(n):
            j = (i + 1) % n
            self.bm.faces.new((v_front[i], v_back[i], v_back[j], v_front[j]))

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
# 2. BUILD IMPERIAL GREAT YURT ("武帐") + 4 FLANKING YURTS (SMOOTH REVOLVED DOMES!)
# ==============================================================================

b_yurt_w = Batch("武帐群_白毡穹庐", COL_FEST, MAT_FELT_WHITE, smooth=True)
b_yurt_y = Batch("武帐群_明黄织锦饰带", COL_FEST, MAT_FELT_TRIM, smooth=True)
b_yurt_b = Batch("武帐群_藏青云纹带", COL_FEST, MAT_FELT_BLUE, smooth=True)
b_yurt_r = Batch("武帐群_朱红哈那门框", COL_FEST, MAT_CRIMSON)
b_yurt_g = Batch("武帐群_鎏金顶刹", COL_FEST, MAT_GOLD, smooth=True)
b_yurt_s = Batch("武帐群_石台基座", COL_FEST, MAT_STONE, smooth=True)
b_rope   = Batch("武帐群_风绳木桩", COL_FEST, MAT_ROPE)

def build_imperial_yurt(xc, yc, radius, wall_h, dome_h, is_imperial=True):
    # Circular low stone plinth
    base_h = 0.48 if is_imperial else 0.24
    b_yurt_s.cyl(xc, yc, 0.0, base_h, radius + 0.65, radius + 0.55, segs=48)
    if is_imperial:
        for sx in (-1.0, 1.0):
            b_yurt_s.box(xc + sx*(radius+0.45), xc + sx*(radius+1.45), yc-1.5, yc+1.5, 0.0, base_h*0.5)
            b_yurt_s.box(xc + sx*(radius+0.45), xc + sx*(radius+1.00), yc-1.5, yc+1.5, base_h*0.5, base_h)

    # Felt cylindrical wall (continuous smooth cylinder)
    z_eave = base_h + wall_h
    b_yurt_w.revolve_profile(xc, yc, [
        (radius, base_h),
        (radius * 0.996, base_h + wall_h * 0.5),
        (radius * 0.992, z_eave),
    ], segs=48, cap_top=False, cap_bottom=True)

    # Decorative eave & base brocade bands
    trim_batch = b_yurt_y if is_imperial else b_yurt_b
    trim_batch.cyl(xc, yc, z_eave - 0.34, z_eave + 0.06, radius + 0.04, radius + 0.07, segs=48)
    b_yurt_b.cyl(xc, yc, base_h + 0.02, base_h + 0.24, radius + 0.03, radius + 0.03, segs=48)
    if is_imperial:
        b_yurt_y.cyl(xc, yc, z_eave - 0.62, z_eave - 0.32, radius + 0.07, radius + 0.05, segs=48)

    # Authentic Qing Mongol Yurt ("穹庐") smooth continuous conical-convex dome!
    r_crown = radius * 0.21
    z_top = z_eave + dome_h
    n_prof = 18
    dome_pts = [(radius + 0.05, z_eave)]
    for k in range(1, n_prof + 1):
        t = k / n_prof
        # Subtle graceful convex bow typical of Qing imperial circular felt tents
        r_k = (radius + 0.05) * (1.0 - t) + r_crown * t + radius * 0.055 * math.sin(t * math.pi)
        z_k = z_eave + dome_h * (t ** 0.88)
        dome_pts.append((r_k, z_k))
    # Add gentle domed crown cap (天窗顶盖)
    dome_pts.append((r_crown * 0.92, z_top + 0.26))
    dome_pts.append((r_crown * 0.55, z_top + 0.44))
    dome_pts.append((0.06, z_top + 0.56))
    b_yurt_w.revolve_profile(xc, yc, dome_pts, segs=48, cap_top=True, cap_bottom=False)

    # Crown brocade collar (天窗围带) + Imperial Gilded Finial (鎏金宝瓶顶刹)
    trim_batch.cyl(xc, yc, z_top - 0.06, z_top + 0.24, r_crown * 1.04, r_crown * 0.94, segs=36)
    b_yurt_g.cyl(xc, yc, z_top + 0.52, z_top + (1.42 if is_imperial else 0.96), 0.22 if is_imperial else 0.14, 0.03, segs=16)
    b_yurt_g.sphere(xc, yc, z_top + (0.82 if is_imperial else 0.68), 0.26 if is_imperial else 0.16, 0.26 if is_imperial else 0.16, 0.22 if is_imperial else 0.14, sub=2)

    # Subtle radial felt seams / guy ropes (follow the exact smooth dome curve)
    n_ribs = 16 if is_imperial else 10
    for k in range(n_ribs):
        ang = 2.0 * math.pi * k / n_ribs
        ca, sa = math.cos(ang), math.sin(ang)
        if k % 2 == 0:
            r_stk = radius + (2.4 if is_imperial else 1.4)
            b_rope.line_rod((xc + ca*(radius+0.05), yc + sa*(radius+0.05), z_eave - 0.10),
                            (xc + ca*r_stk, yc + sa*r_stk, 0.22), 0.018)
            b_rope.cyl(xc + ca*r_stk, yc + sa*r_stk, 0.0, 0.35, 0.05, 0.04, segs=6)

    # Crimson wooden door portal facing East (+X toward 引见楼)
    dw = 1.65 if is_imperial else 1.05
    dh = wall_h * 0.84
    dx = xc + radius - 0.05
    b_yurt_r.box(dx - 0.15, dx + 0.26, yc - dw*0.5, yc + dw*0.5, base_h, base_h + dh)
    b_yurt_y.box(dx + 0.16, dx + 0.32, yc - dw*0.56, yc + dw*0.56, base_h + dh - 0.26, base_h + dh + 0.10)

# Central Great Yurt (D=14.0 m) + 4 symmetric subsidiary yurts (D=7.4 m)
build_imperial_yurt(-31.0,   0.0, 7.0, 2.55, 2.95, is_imperial=True)
for sy in (-13.8, -23.5, 13.8, 23.5):
    build_imperial_yurt(-31.0, sy, 3.7, 1.85, 1.75, is_imperial=False)

# ==============================================================================
# 3. ARCHERY TRACK (马道), IMPERIAL STELE, TILED FIREWORK ARCHWAY & SMOOTH 3-ARCH BRIDGE
# ==============================================================================

b_track  = Batch("骑射夯土马道",             COL_FEST, MAT_TRACK)
b_arch_r = Batch("元宵火戏牌楼与灯架_木构",   COL_FEST, MAT_CRIMSON)
b_arch_g = Batch("元宵火戏牌楼_青绿彩饰",    COL_FEST, MAT_DOUGONG)
b_arch_t = Batch("元宵火戏牌楼_灰瓦小楼檐",  COL_FEST, MAT_TILE)
b_arch_y = Batch("元宵火戏盒架_金饰",        COL_FEST, MAT_GOLD)
b_bridge = Batch("西侧三孔青白石拱桥与驳岸", COL_FEST, MAT_STONE)
b_river  = Batch("西侧弯河水面",             COL_FEST, MAT_RIVER)
b_stele  = Batch("教谕骑射碑占位",           COL_FEST, MAT_STONE)

# Archery riding track running North-South (slightly proud of ground at Z=0.02, beneath御道 at Z=0.05)
b_track.box(-48.5, -43.5, -80.0, 80.0, 0.004, 0.024)

# Imperial Stele (《教谕骑射碑》占位 on north flank of central approach)
b_stele.box(-20.6, -18.4, 7.4, 9.6, 0.0, 0.65)
b_stele.box(-20.2, -18.8, 7.8, 9.2, 0.65, 1.15)
b_stele.box(-19.75, -19.25, 8.05, 8.95, 1.15, 3.85)
b_stele.box(-19.85, -19.15, 7.95, 9.05, 3.85, 4.45)

# Central Grand Yuanxiao Firework Archway (元宵火戏主盒架牌楼 at X=-58.0, Y=0)
FX = -58.0
b_bridge.box(FX-2.2, FX+2.2, -8.2, 8.2, 0.0, 0.55)
for py in (-7.2, -3.2, 3.2, 7.2):
    ph = 10.6 if abs(py) < 4.0 else 8.4
    b_arch_r.cyl(FX, py, 0.55, ph, 0.28, 0.24, segs=12)
    b_bridge.box(FX-0.55, FX+0.55, py-0.55, py+0.55, 0.55, 1.25)
    for sx in (-1.0, 1.0):
        b_arch_r.line_rod((FX + sx*1.7, py, 0.55), (FX, py, 4.8), 0.10)

for pz, y_span in [(5.8, 7.6), (7.6, 7.6), (9.4, 3.6), (10.5, 3.8)]:
    b_arch_r.box(FX-0.26, FX+0.26, -y_span, y_span, pz-0.22, pz+0.22)
    b_arch_g.box(FX-0.22, FX+0.22, -y_span+0.2, y_span-0.2, pz-0.44, pz-0.22)

# Traditional Qing tiled roof caps (三楼牌楼灰瓦小顶) atop central & flanking bays!
def add_archway_roof(xc, y0, y1, z_base, half_x=1.05, ridge_h=0.95):
    pts = [
        (xc - half_x, z_base),
        (xc + half_x, z_base),
        (xc + half_x*0.85, z_base + ridge_h*0.32),
        (xc + 0.14, z_base + ridge_h),
        (xc - 0.14, z_base + ridge_h),
        (xc - half_x*0.85, z_base + ridge_h*0.32),
    ]
    b_arch_t.quad_prism(pts, y0, y1)
    # Ridge beam
    b_arch_t.box(xc - 0.16, xc + 0.16, y0 - 0.12, y1 + 0.12, z_base + ridge_h - 0.04, z_base + ridge_h + 0.22)

add_archway_roof(FX, -4.0, 4.0, 10.65, half_x=1.18, ridge_h=1.05)
add_archway_roof(FX, -8.1, -3.5, 8.35, half_x=0.95, ridge_h=0.82)
add_archway_roof(FX,  3.5,  8.1, 8.35, half_x=0.95, ridge_h=0.82)

# Hanging firework "box" (烟火药盒) suspended under central beam
b_arch_y.box(FX-0.75, FX+0.75, -0.95, 0.95, 7.6, 8.85)
b_arch_r.box(FX-0.80, FX+0.80, -1.00, 1.00, 8.85, 9.05)

# 4 Flanking Firework & Lantern Stands (with modest tiled lintel caps)
for sy in (-16.5, -26.5, 16.5, 26.5):
    b_bridge.box(FX-1.6, FX+1.6, sy-3.4, sy+3.4, 0.0, 0.42)
    for dy in (-2.6, 2.6):
        b_arch_r.cyl(FX, sy+dy, 0.42, 6.8, 0.20, 0.17, segs=10)
    b_arch_r.box(FX-0.22, FX+0.22, sy-3.1, sy+3.1, 4.6, 5.0)
    b_arch_r.box(FX-0.22, FX+0.22, sy-3.1, sy+3.1, 6.4, 6.8)
    add_archway_roof(FX, sy-3.4, sy+3.4, 6.78, half_x=0.72, ridge_h=0.60)
    b_arch_y.box(FX-0.55, FX+0.55, sy-0.7, sy+0.7, 5.0, 5.95)

# West River Channel (X in [-88, -72]) & Smooth 3-Arch White Marble Bridge
b_river.box(-88.0, -72.0, -160.0, 160.0, -0.10, 0.04)
# Stone river embankments (驳岸)
for bx0, bx1 in [(-72.6, -71.6), (-88.4, -87.4)]:
    b_bridge.box(bx0, bx1, -160.0, -3.5, -0.20, 0.42)
    b_bridge.box(bx0, bx1,    3.5, 160.0, -0.20, 0.42)
    # Stone coping edge along embankment
    b_bridge.box(bx0 - 0.08, bx1 + 0.08, -160.0, -3.5, 0.42, 0.54)
    b_bridge.box(bx0 - 0.08, bx1 + 0.08,    3.5, 160.0, 0.42, 0.54)

# Smooth Humped 3-Arch Stone Bridge (X from -89.5 to -70.5, span = 19.0 m, 3 semicircular arch openings!)
BR_X0, BR_X1 = -89.5, -70.5
BR_HALF_Y = 3.35
def br_top_z(x):
    t = max(0.0, min(1.0, (x - BR_X0) / (BR_X1 - BR_X0)))
    return 0.08 + 1.55 * (math.sin(t * math.pi) ** 1.15)

# 3 Arch centers & radii: center arch R=2.35 m, side arches R=1.75 m
ARCHES = [(-84.5, 1.65), (-80.0, 2.25), (-75.5, 1.65)]
def br_arch_z(x):
    z_bot = -0.35
    for ax, ar in ARCHES:
        dx = abs(x - ax)
        if dx < ar:
            z_arch = 0.02 + math.sqrt(max(0.0, ar*ar - dx*dx)) * 0.62
            z_bot = max(z_bot, z_arch)
    return z_bot

N_SEG = 64
for k in range(N_SEG):
    xa = BR_X0 + (BR_X1 - BR_X0) * (k / N_SEG)
    xb = BR_X0 + (BR_X1 - BR_X0) * ((k + 1) / N_SEG)
    za_t, zb_t = br_top_z(xa), br_top_z(xb)
    za_b, zb_b = br_arch_z(xa), br_arch_z(xb)
    # Solid arched spandrel body between arch soffit & smooth road deck!
    if za_t > za_b + 0.05 and zb_t > zb_b + 0.05:
        b_bridge.quad_prism([(xa, za_b), (xb, zb_b), (xb, zb_t), (xa, za_t)], -BR_HALF_Y, BR_HALF_Y)
    # Smooth continuous stone coping & marble parapet walls on both North & South sides!
    for sy in (-BR_HALF_Y + 0.16, BR_HALF_Y - 0.16):
        b_bridge.quad_prism([(xa, za_t - 0.05), (xb, zb_t - 0.05), (xb, zb_t + 0.84), (xa, za_t + 0.84)], sy - 0.11, sy + 0.11)
        # Molded top handrail cap
        b_bridge.quad_prism([(xa, za_t + 0.82), (xb, zb_t + 0.82), (xb, zb_t + 0.94), (xa, za_t + 0.94)], sy - 0.15, sy + 0.15)

# Vertical marble balustrade newel posts (望柱) cleanly spaced along the smooth bridge curve
for k in range(11):
    px = BR_X0 + (BR_X1 - BR_X0) * (k / 10.0)
    pz = br_top_z(px)
    for sy in (-BR_HALF_Y + 0.16, BR_HALF_Y - 0.16):
        b_bridge.box(px - 0.14, px + 0.14, sy - 0.17, sy + 0.17, pz, pz + 1.18)
        b_bridge.sphere(px, sy, pz + 1.24, 0.14, 0.14, 0.14, sub=2)

# ==============================================================================
# 4. FESTIVAL PALACE LANTERNS (DAY & NIGHT) + NIGHT FIREWORKS & GLOWS
# ==============================================================================

b_lant_body = Batch("元宵宫灯灯笼群", COL_FEST, MAT_LANTERN_DAY, smooth=True)
b_lant_cap  = Batch("元宵宫灯金框顶盖", COL_FEST, MAT_GOLD)
lantern_positions = []

# 18 Lanterns along 引见楼 1F & 2F West eaves
Y_COLS_M = [y * 3.60 for y in (-4.50, -3.60, -2.60, -1.60, -0.60, 0.60, 1.60, 2.60, 3.60, 4.50)]
for bi in range(9):
    ym = 0.5 * (Y_COLS_M[bi] + Y_COLS_M[bi+1])
    lantern_positions.append((-4.85, ym, 4.42))
    lantern_positions.append((-4.85, ym, 7.82))

# Lanterns lining Imperial Approach Road (御道两侧灯柱)
for lx in (-15.0, -21.0, -39.5, -49.5):
    for ly in (-3.2, 3.2):
        b_arch_r.cyl(lx, ly, 0.0, 3.6, 0.09, 0.07, segs=8)
        b_bridge.box(lx-0.28, lx+0.28, ly-0.28, ly+0.28, 0.0, 0.45)
        lantern_positions.append((lx, ly, 3.72))

# Lanterns on Firework Archway & Flanking Stands
for ly in (-5.2, -1.6, 1.6, 5.2):
    lantern_positions.append((FX + 0.35, ly, 5.15))
    lantern_positions.append((FX + 0.35, ly, 6.95))
for sy in (-16.5, -26.5, 16.5, 26.5):
    for dy in (-1.4, 1.4):
        lantern_positions.append((FX + 0.30, sy + dy, 4.15))
        lantern_positions.append((FX + 0.30, sy + dy, 5.95))

for lx, ly, lz in lantern_positions:
    b_lant_body.sphere(lx, ly, lz, 0.24, 0.24, 0.32, sub=2)
    b_lant_cap.cyl(lx, ly, lz + 0.28, lz + 0.36, 0.16, 0.12, segs=8)
    b_lant_cap.cyl(lx, ly, lz - 0.38, lz - 0.28, 0.12, 0.16, segs=8)

o_lant_body = b_lant_body.finalize()
b_lant_cap.finalize()
b_yurt_w.finalize(); b_yurt_y.finalize(); b_yurt_b.finalize(); b_yurt_r.finalize(); b_yurt_g.finalize(); b_yurt_s.finalize(); b_rope.finalize()
b_track.finalize(); b_arch_r.finalize(); b_arch_g.finalize(); b_arch_t.finalize(); b_arch_y.finalize(); b_bridge.finalize(); b_river.finalize(); b_stele.finalize()

# ==============================================================================
# 5. NIGHT-ONLY ELEMENTS (YURT GLOW + BEADED GOLDEN FIREWORKS + BALANCED LIGHTS)
# ==============================================================================

b_yurt_glow = Batch("武帐内暖光", COL_NIGHT, MAT_WIN_GLOW)
b_yurt_glow.box(-24.2, -23.75, -0.72, 0.72, 0.55, 2.55)
b_yurt_glow.cyl(-31.0, 0.0, 5.90, 6.22, 1.48, 1.48, segs=24)
b_yurt_glow.finalize()

# Classical Qing Yuanxiao Beaded Golden Chrysanthemum Fireworks (gracefully spaced across the sky!)
b_fw_trail = Batch("元宵古法金橘焰火尾迹", COL_NIGHT, MAT_FIRE_TRAIL)
b_fw_spark = Batch("元宵古法琥珀星火珠",   COL_NIGHT, MAT_FIRE_SPARK)

def add_classical_firework(cx, cy, cz, radius, n_rays, seed):
    frng = random.Random(seed)
    b_fw_spark.sphere(cx, cy, cz, 0.28, 0.28, 0.28, sub=2)
    for k in range(n_rays):
        z_u = 1.0 - 2.0 * (k + 0.5) / n_rays
        r_xy = math.sqrt(max(0.0, 1.0 - z_u * z_u))
        phi = k * 2.39996 + frng.uniform(-0.18, 0.18)
        vx, vy, vz = r_xy * math.cos(phi), r_xy * math.sin(phi), z_u
        L = radius * frng.uniform(0.62, 1.12)
        p0 = Vector((cx, cy, cz))
        # Fine tapering trail + beaded falling golden embers (looks like authentic black-powder gold rain!)
        pts = []
        for s in (0.18, 0.42, 0.66, 0.86, 1.0):
            droop = -L * 0.42 * (s ** 2.2)
            pts.append(p0 + Vector((vx, vy, vz)) * (L * s) + Vector((0, 0, droop)))
        b_fw_trail.line_rod(pts[0], pts[1], 0.020, segs=4)
        b_fw_trail.line_rod(pts[1], pts[2], 0.016, segs=4)
        b_fw_trail.line_rod(pts[2], pts[3], 0.013, segs=4)
        b_fw_spark.line_rod(pts[3], pts[4], 0.022, segs=4)
        # Beaded golden sparks trailing along outer arc
        for bp, br in [(pts[2], 0.050), (pts[3], 0.072), (pts[4], 0.105)]:
            b_fw_spark.sphere(bp.x, bp.y, bp.z, br, br, br, sub=1)

# 3 Well-Separated Classical Golden Bursts: main high-left, secondary right-mid over yurt, delicate low-left!
add_classical_firework(-58.0,  -4.0, 26.5, 8.2, 58, 1744)
add_classical_firework(-35.0,  16.5, 22.5, 6.4, 44, 1755)
add_classical_firework(-68.0, -24.0, 19.5, 5.2, 36, 1766)
b_fw_trail.finalize(); b_fw_spark.finalize()

def add_night_light(name, ltype, loc, color, energy, radius=1.5):
    ld = bpy.data.lights.new(name, type=ltype)
    ld.color = color; ld.energy = energy
    if ltype == 'POINT': ld.shadow_soft_size = radius
    elif ltype == 'AREA': ld.size = radius
    lo = bpy.data.objects.new(name, ld)
    lo.location = Vector(loc)
    COL_NIGHT.objects.link(lo)
    return lo

# Balanced warm lantern lights along 引见楼 West gallery (gentle enough to preserve crimson wood & roof contrast)
for ly in (-12.0, -6.0, 0.0, 6.0, 12.0):
    add_night_light(f"夜廊暖光_1F_{ly}", 'POINT', (-5.5, ly, 3.8), (1.0, 0.50, 0.16), 1500.0, 1.4)
    add_night_light(f"夜廊暖光_2F_{ly}", 'POINT', (-5.5, ly, 7.2), (1.0, 0.52, 0.18), 1300.0, 1.4)
add_night_light("匾额柔光", 'POINT', (-7.2, 0.0, 8.2), (1.0, 0.65, 0.28), 650.0, 2.0)

# Warm practical lights around Great Yurt, Firework Archway & Bridge
add_night_light("武帐夜光_东", 'POINT', (-21.5, 0.0, 3.2), (1.0, 0.56, 0.20), 6500.0, 2.8)
add_night_light("武帐夜光_顶", 'POINT', (-31.0, 0.0, 9.8), (1.0, 0.62, 0.28), 7200.0, 4.5)
add_night_light("火戏牌楼夜光", 'POINT', (-54.0, 0.0, 7.2), (1.0, 0.45, 0.12), 11000.0, 3.8)
sky_fw_light = add_night_light("焰火天空暖光", 'POINT', (-56.0, -4.0, 25.0), (1.0, 0.50, 0.14), 48000.0, 10.0)
sky_fw_light.visible_glossy = False
# Cool indigo moonlight rim from East-North so tile roof curves & distant hills stay crisp
moon = add_night_light("清夜月光", 'SUN', (40.0, 40.0, 60.0), (0.45, 0.60, 0.95), 0.34)
moon.rotation_euler = (Vector((-25.0, 0.0, 0.0)) - moon.location).to_track_quat('-Z', 'Y').to_euler()

# ==============================================================================
# 6. CAMERAS FOR FULL-SCENE DAY & YUANXIAO NIGHT SHOWCASE
# ==============================================================================

col07 = bpy.data.collections["07 审阅与渲染相机"]
def add_scene_cam(name, loc, target, lens=35.0):
    if name in bpy.data.objects:
        bpy.data.objects.remove(bpy.data.objects[name], do_unlink=True)
    cd = bpy.data.cameras.new(name)
    cd.type = 'PERSP'; cd.lens = lens; cd.clip_end = 800.0
    co = bpy.data.objects.new(name, cd)
    co.location = Vector(loc)
    co.rotation_euler = (Vector(target) - co.location).to_track_quat('-Z', 'Y').to_euler()
    col07.objects.link(co)
    return co

# Wide daytime panoramic view capturing the ENTIRE 3-arch bridge + river + firework archway + Great Yurt + 引见楼 + hills!
cam_day   = add_scene_cam("Scene_全景区日景鸟瞰", (-110.0, -64.0, 30.0), (-33.0, -1.0, 3.0), lens=33.0)
# Cinematic Yuanxiao night view from West River bank across 3-arch bridge, archway, Great Yurt toward glowing 引见楼!
cam_night = add_scene_cam("Scene_元宵火戏夜景",   (-104.0, -56.0, 12.8), (-34.0,  0.0, 11.2), lens=28.0)

# Save updated v0.4 scene blend file
v04_blend = os.path.abspath("shangao/scene-v04/山高水长_全景区_v04.blend")
bpy.ops.wm.save_as_mainfile(filepath=v04_blend)
print("Saved v0.4 scene blend:", v04_blend)

# ==============================================================================
# 7. COMPOSITOR FOG GLOW HELPER + RENDER BOTH 2940x1912 OPTIX SHOWCASE RENDERS
# ==============================================================================

def set_night_bloom(enable):
    scene.render.use_compositing = enable
    if not enable:
        scene.compositing_node_group = None
        return
    ng = bpy.data.node_groups.new("YuanxiaoBloom", "CompositorNodeTree")
    ng.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    scene.compositing_node_group = ng
    rl = ng.nodes.new("CompositorNodeRLayers")
    gl = ng.nodes.new("CompositorNodeGlare")
    gl.inputs["Type"].default_value = "Fog Glow"
    gl.inputs["Quality"].default_value = "High"
    gl.inputs["Threshold"].default_value = 1.15
    gl.inputs["Strength"].default_value = 0.65
    gl.inputs["Size"].default_value = 0.65
    out = ng.nodes.new("NodeGroupOutput")
    ng.links.new(rl.outputs["Image"], gl.inputs["Image"])
    ng.links.new(gl.outputs["Image"], out.inputs["Image"])

raw_dir = os.environ.get("SHANGAO_V04_OUT", os.path.abspath("shangao_v04_raw"))
os.makedirs(raw_dir, exist_ok=True)
scene.render.resolution_x = 2940
scene.render.resolution_y = 1912
scene.render.film_transparent = False
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGB'

col01b = bpy.data.collections["01b 近景青砖基底"]
col09  = bpy.data.collections["09 远景场地与山水环境 · 渲染用"]
def set_vis(col, v):
    col.hide_render = not v
    for o in col.objects: o.hide_render = not v

set_vis(col01b, False)
set_vis(col09, True)
set_vis(COL_FEST, True)

w_nt = scene.world.node_tree
w_bg = next(n for n in w_nt.nodes if n.type == 'BACKGROUND')
w_sky = next(n for n in w_nt.nodes if n.type == 'TEX_SKY')
mat_paper = bpy.data.materials.get("糊窗素纸")
bsdf_paper = mat_paper.node_tree.nodes.get("Principled BSDF") if (mat_paper and mat_paper.use_nodes) else None

# --- SHOT 1: DAYTIME FULL SCENE (96 samples OptiX, warm golden afternoon exposure) ---
set_night_bloom(False)
set_vis(COL_NIGHT, False)
o_lant_body.data.materials[0] = MAT_LANTERN_DAY
if bsdf_paper:
    bsdf_paper.inputs["Emission Strength"].default_value = 0.0
w_sky.sun_disc = True
w_sky.sun_elevation = math.radians(17.5)
w_sky.sun_rotation = math.radians(60.0)
w_bg.inputs["Strength"].default_value = 0.80
scene.view_settings.exposure = -2.42
scene.cycles.samples = 96
scene.camera = cam_day
scene.render.filepath = os.path.join(raw_dir, "scene_day.png")
bpy.ops.render.render(write_still=True)
print("Rendered scene_day.png (2940x1912)")

# --- SHOT 2: YUANXIAO LANTERN FESTIVAL NIGHT (128 samples OptiX + Fog Glow) ---
set_night_bloom(True)
set_vis(COL_NIGHT, True)
o_lant_body.data.materials[0] = MAT_LANTERN
if bsdf_paper:
    bsdf_paper.inputs["Emission Color"].default_value = (1.0, 0.40, 0.08, 1.0)
    bsdf_paper.inputs["Emission Strength"].default_value = 1.9
for lk in list(w_bg.inputs["Color"].links):
    w_nt.links.remove(lk)
w_bg.inputs["Color"].default_value = (0.010, 0.018, 0.044, 1.0)
w_bg.inputs["Strength"].default_value = 0.58
scene.view_settings.exposure = -0.55
scene.cycles.samples = 128
scene.camera = cam_night
scene.render.filepath = os.path.join(raw_dir, "lantern_night.png")
bpy.ops.render.render(write_still=True)
print("Rendered lantern_night.png (2940x1912)")
print("V04 POLISHED RENDERS COMPLETE!")
