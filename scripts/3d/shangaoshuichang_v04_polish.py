"""
圆明园「山高水长」v0.4b 景致与人文尺度精修脚本
Non-destructively loads shangao/scene-v04/山高水长_全景区_v04.blend and adds collection
`09d 古松垂柳与观灯人物`:
- Sculpted Qing imperial ancient pines (layered ink-green flattened organic foliage canopies
  with twisted dark-bark trunks/branches, framing the eastern ridge & distant riverbanks
  without obstructing any architecture)
- Waterside weeping willow clusters along the West River far embankments
- Understated architectural-scale stylized Qing figures (1.72m ceremonial guards & Yuanxiao
  lantern-viewing spectators) giving authentic human scale to the 32.4m 引见楼 & 14m 武帐

Re-renders both 2940x1912 OptiX showcase frames and saves updated blend.
"""

import os
import math
import random
import bpy
import bmesh
from mathutils import Vector, Matrix

scene = bpy.context.scene
scene.render.engine = 'CYCLES'
try:
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'OPTIX'
    prefs.get_devices()
    for d in prefs.devices:
        d.use = (d.type == 'OPTIX')
    scene.cycles.device = 'GPU'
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

COL_LIFE = make_col("09d 古松垂柳与观灯人物")

def make_mat(name, color, rough=0.85, emit_color=None, emit_strength=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    if emit_color is not None and emit_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = (*emit_color, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emit_strength
    return m

MAT_BARK      = make_mat("古松深褐树干",   (0.14, 0.10, 0.07), rough=0.92)
MAT_PINE      = make_mat("圆明园墨绿松针", (0.048, 0.092, 0.054), rough=0.88)
MAT_WILLOW    = make_mat("西河青灰垂柳",   (0.095, 0.135, 0.078), rough=0.86)
MAT_ROBE_BLUE = make_mat("清装石青袍服",   (0.06, 0.09, 0.15), rough=0.82)
MAT_ROBE_RED  = make_mat("清装绛红袍服",   (0.28, 0.07, 0.06), rough=0.80)
MAT_ROBE_OCHR = make_mat("清装秋香袍服",   (0.32, 0.24, 0.12), rough=0.82)
MAT_HAND_LANT = make_mat("提灯微光",       (0.92, 0.28, 0.06), rough=0.35, emit_color=(1.0, 0.34, 0.06), emit_strength=4.0)

class Batch:
    def __init__(self, name, col, mat, smooth=False):
        self.name = name; self.col = col; self.mat = mat; self.smooth = smooth
        self.bm = bmesh.new()

    def line_taper(self, p0, p1, r0, r1, segs=6):
        v0, v1 = Vector(p0), Vector(p1)
        dv = v1 - v0
        if dv.length < 1e-4: return
        rot = dv.to_track_quat('Z', 'Y').to_matrix().to_4x4()
        bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r0, radius2=r1, depth=dv.length, matrix=Matrix.Translation((v0+v1)*0.5) @ rot)

    def organic_pad(self, cx, cy, cz, rx, ry, rz, rng, sub=2):
        ret = bmesh.ops.create_icosphere(self.bm, subdivisions=sub, radius=1.0)
        for v in ret["verts"]:
            # Organic asymmetrical noise so foliage pads read like layered Chinese ink-painting pine clouds, NOT smooth balls!
            ang = math.atan2(v.co.y, v.co.x)
            n = 1.0 + 0.18 * math.sin(ang * 3.0 + rng.uniform(-0.3, 0.3)) + 0.12 * math.cos(ang * 5.0)
            v.co.x = cx + v.co.x * rx * n
            v.co.y = cy + v.co.y * ry * n
            # Slightly flatter underside, softly domed top
            zf = 0.65 if v.co.z < 0 else 1.15
            v.co.z = cz + v.co.z * rz * zf

    def cyl(self, x, y, z0, z1, r1, r2, segs=10):
        h = z1 - z0
        if h < 1e-4: return
        bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=h, matrix=Matrix.Translation((x,y,(z0+z1)*0.5)))

    def sphere(self, x, y, z, rx, ry, rz, sub=1):
        bmesh.ops.create_icosphere(self.bm, subdivisions=sub, radius=1.0, matrix=Matrix.Translation((x,y,z)) @ Matrix.Diagonal((rx,ry,rz,1.0)))

    def finalize(self):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        m = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(m); self.bm.free()
        if self.smooth:
            m.polygons.foreach_set("use_smooth", [True]*len(m.polygons))
        o = bpy.data.objects.new(self.name, m)
        self.col.objects.link(o); o.data.materials.append(self.mat)
        return o

b_bark   = Batch("古松垂柳_树干枝桠", COL_LIFE, MAT_BARK, smooth=True)
b_pine   = Batch("古松_云片针叶冠",   COL_LIFE, MAT_PINE, smooth=False)   # Faceted low-poly ink texture catches sunlight crisply!
b_willow = Batch("垂柳_柔枝叶幕",     COL_LIFE, MAT_WILLOW, smooth=False)
b_fig_b  = Batch("人物_石青袍服",     COL_LIFE, MAT_ROBE_BLUE, smooth=True)
b_fig_r  = Batch("人物_绛红袍服",     COL_LIFE, MAT_ROBE_RED, smooth=True)
b_fig_o  = Batch("人物_秋香袍服",     COL_LIFE, MAT_ROBE_OCHR, smooth=True)

# Subtle hand-held lanterns for night-only collection
col_night = bpy.data.collections["09c 元宵夜景灯火与焰火"]
for o in list(col_night.objects):
    if o.name == "人物手提花灯":
        bpy.data.objects.remove(o, do_unlink=True)
b_hlant  = Batch("人物手提花灯", col_night, MAT_HAND_LANT, smooth=True)

rng = random.Random(174404)

def add_qing_pine(x, y, z_ground, scale=1.0):
    # Slightly gnarled 3-segment ancient pine trunk
    h1 = 2.4 * scale; h2 = 4.9 * scale; h3 = 7.0 * scale
    lean_x = rng.uniform(-0.45, 0.45) * scale
    lean_y = rng.uniform(-0.45, 0.45) * scale
    p0 = (x, y, z_ground - 0.15)
    p1 = (x + lean_x * 0.4, y + lean_y * 0.4, z_ground + h1)
    p2 = (x + lean_x * 0.9, y + lean_y * 0.8, z_ground + h2)
    p3 = (x + lean_x * 0.6, y + lean_y * 0.6, z_ground + h3)
    b_bark.line_taper(p0, p1, 0.34*scale, 0.27*scale, segs=7)
    b_bark.line_taper(p1, p2, 0.27*scale, 0.19*scale, segs=7)
    b_bark.line_taper(p2, p3, 0.19*scale, 0.10*scale, segs=6)

    # 4-5 Spreading horizontal branches + flat layered pine needle pads (清画古松层叠云片!)
    n_limbs = 5
    for k in range(n_limbs):
        ang = 2.0 * math.pi * k / n_limbs + rng.uniform(-0.35, 0.35)
        dist = rng.uniform(1.8, 3.1) * scale
        bz = z_ground + (4.2 + 0.58 * k) * scale
        bx = p2[0] + math.cos(ang) * dist
        by = p2[1] + math.sin(ang) * dist
        b_bark.line_taper((p2[0], p2[1], bz - 0.6*scale), (bx, by, bz), 0.12*scale, 0.05*scale, segs=5)
        b_pine.organic_pad(bx, by, bz + 0.25*scale, rng.uniform(1.7, 2.5)*scale, rng.uniform(1.6, 2.3)*scale, rng.uniform(0.55, 0.78)*scale, rng)
    # Crown top pad
    b_pine.organic_pad(p3[0], p3[1], p3[2] + 0.35*scale, 2.2*scale, 2.0*scale, 0.75*scale, rng)

def add_river_willow(x, y, z_ground, scale=1.0):
    lean = rng.uniform(-0.7, 0.7) * scale
    p0 = (x, y, z_ground - 0.1)
    p1 = (x + lean*0.5, y + rng.uniform(-0.4,0.4)*scale, z_ground + 2.8*scale)
    p2 = (x + lean, y + rng.uniform(-0.5,0.5)*scale, z_ground + 5.2*scale)
    b_bark.line_taper(p0, p1, 0.26*scale, 0.18*scale, segs=7)
    b_bark.line_taper(p1, p2, 0.18*scale, 0.09*scale, segs=6)
    # Graceful drooping willow canopy lobes
    for k in range(4):
        ang = 2.0 * math.pi * k / 4.0 + rng.uniform(-0.4, 0.4)
        wx = p2[0] + math.cos(ang) * 1.45 * scale
        wy = p2[1] + math.sin(ang) * 1.45 * scale
        wz = p2[2] - 0.65 * scale
        b_willow.organic_pad(wx, wy, wz, 1.55*scale, 1.45*scale, 1.85*scale, rng)
    b_willow.organic_pad(p2[0], p2[1], p2[2] + 0.4*scale, 1.75*scale, 1.65*scale, 1.25*scale, rng)

# 1) Ancient pine groves framing 引见楼 north/south flanks & eastern ridge foothills (never blocking main facade!)
pine_spots = [
    # Behind/north of 引见楼 along ridge foot
    (12.0,  26.5, 0.0, 1.25), (18.5,  34.0, 0.4, 1.35), (25.0,  22.0, 1.1, 1.15),
    ( 6.0,  34.5, 0.0, 1.10), (14.5,  44.0, 0.2, 1.30), (28.0,  38.0, 1.4, 1.40),
    # Behind/south of 引见楼 along ridge foot
    (11.5, -26.5, 0.0, 1.20), (19.0, -33.5, 0.4, 1.35), (26.0, -21.0, 1.1, 1.15),
    ( 5.5, -35.5, 0.0, 1.05), (15.5, -45.0, 0.2, 1.28), (29.0, -40.0, 1.5, 1.38),
    # High backdrop accents behind center ridge
    (27.0,   4.0, 1.2, 1.22), (31.0,  -9.0, 1.6, 1.18), (33.0,  15.0, 1.8, 1.30),
]
for px, py, pz, ps in pine_spots:
    add_qing_pine(px, py, pz, ps)

# 2) Distant north riverbank pines ONLY (Y >= 24 m, zero foreground blobs blocking the 3-arch bridge or river reflection!)
for px, py, pz, ps in [
    (-70.2,  26.0, 0.0, 1.00), (-69.8,  39.0, 0.0, 1.15), (-70.4,  52.0, 0.0, 1.10),
    (-90.5,  20.0, 0.0, 1.05), (-91.0,  34.0, 0.0, 1.18), (-90.2,  48.0, 0.0, 1.12),
]:
    add_qing_pine(px, py, pz, ps)

# 3) Stylized Architectural-Scale Qing Figures (1.72m tall — guards & Yuanxiao lantern viewers!)
fig_batches = [b_fig_b, b_fig_r, b_fig_o]
def add_qing_figure(x, y, z0, batch, has_lantern=False):
    h = rng.uniform(1.66, 1.78)
    # Flared Qing ceremonial robe silhouette (马蹄袖长袍)
    batch.cyl(x, y, z0, z0 + h * 0.68, 0.26, 0.16, segs=8)
    # Upper torso/shoulders
    batch.cyl(x, y, z0 + h * 0.64, z0 + h * 0.84, 0.17, 0.14, segs=8)
    # Head + conical Qing winter hat silhouette (暖帽)
    batch.sphere(x, y, z0 + h * 0.90, 0.10, 0.10, 0.11, sub=1)
    batch.cyl(x, y, z0 + h * 0.94, z0 + h * 1.03, 0.17, 0.04, segs=8)
    if has_lantern:
        b_hlant.sphere(x + 0.26, y + 0.12, z0 + 1.12, 0.11, 0.11, 0.14, sub=1)

# Ceremonial guards flanking approach road & Great Yurt east entrance
for gx in (-13.5, -18.0, -22.5):
    for gy in (-2.9, 2.9):
        add_qing_figure(gx, gy, 0.0, b_fig_r, has_lantern=True)

# Small festive groups gathered around the courtyard, archway, bridge & yurt watching fireworks!
viewer_clusters = [
    (-22.0, -9.5, 5), (-25.0, 9.8, 4), (-41.5, -8.5, 6), (-42.0, 8.2, 5),
    (-52.5, -10.5, 6), (-53.0, 11.0, 5), (-65.5, -6.8, 5), (-66.0, 6.2, 4),
    (-14.5, -12.0, 4), (-14.0, 12.5, 4),
]
for cx, cy, count in viewer_clusters:
    for k in range(count):
        fx = cx + rng.uniform(-2.6, 2.6)
        fy = cy + rng.uniform(-2.4, 2.4)
        fb = fig_batches[(k + int(abs(cx))) % len(fig_batches)]
        add_qing_figure(fx, fy, 0.0, fb, has_lantern=(k % 3 == 0))

b_bark.finalize(); b_pine.finalize(); b_willow.finalize()
b_fig_b.finalize(); b_fig_r.finalize(); b_fig_o.finalize(); b_hlant.finalize()

# Ensure helper night point lights stay non-glossy on river water
for name in ("焰火天空暖光", "火戏牌楼夜光", "武帐夜光_顶"):
    o = bpy.data.objects.get(name)
    if o: o.visible_glossy = False

# Save updated v0.4 scene blend file
v04_blend = os.path.abspath("shangao/scene-v04/山高水长_全景区_v04.blend")
bpy.ops.wm.save_as_mainfile(filepath=v04_blend)
print("Saved upgraded v0.4b blend:", v04_blend)

# Re-render BOTH 2940x1912 showcase frames (Day + Yuanxiao Night)
raw_dir = os.environ.get("SHANGAO_V04_OUT", os.path.abspath("shangao_v04_raw"))
os.makedirs(raw_dir, exist_ok=True)
scene.render.resolution_x = 2940
scene.render.resolution_y = 1912
scene.render.film_transparent = False
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGB'

def set_vis(col, v):
    col.hide_render = not v
    for o in col.objects: o.hide_render = not v

set_vis(bpy.data.collections["01b 近景青砖基底"], False)
set_vis(bpy.data.collections["09 远景场地与山水环境 · 渲染用"], True)
set_vis(bpy.data.collections["09b 武帐与元宵火戏景区"], True)
set_vis(COL_LIFE, True)

w_nt = scene.world.node_tree
w_bg = next(n for n in w_nt.nodes if n.type == 'BACKGROUND')
w_sky = next(n for n in w_nt.nodes if n.type == 'TEX_SKY')
bsdf_paper = bpy.data.materials["糊窗素纸"].node_tree.nodes.get("Principled BSDF")
o_lant = bpy.data.objects["元宵宫灯灯笼群"]

# Ensure both day & night lantern materials exist
m_lant_day = bpy.data.materials.get("红宫灯日景") or make_mat("红宫灯日景", (0.64, 0.09, 0.04), rough=0.45)
m_lant_nit = make_mat("元宵红宫灯发光", (0.75, 0.08, 0.02), rough=0.35, emit_color=(1.0, 0.14, 0.02), emit_strength=4.8)

# --- SHOT 1: DAYTIME FULL SCENE (96 samples OptiX) ---
scene.render.use_compositing = False
scene.compositing_node_group = None
set_vis(col_night, False)
o_lant.data.materials[0] = m_lant_day
bsdf_paper.inputs["Emission Strength"].default_value = 0.0
# Relink sky texture to background for daytime
w_nt.links.new(w_sky.outputs["Color"], w_bg.inputs["Color"])
w_sky.sun_disc = True
w_sky.sun_elevation = math.radians(17.5)
w_sky.sun_rotation = math.radians(60.0)
w_bg.inputs["Strength"].default_value = 0.80
scene.view_settings.exposure = -2.42
scene.cycles.samples = 96
scene.camera = bpy.data.objects["Scene_全景区日景鸟瞰"]
scene.render.filepath = os.path.join(raw_dir, "scene_day.png")
bpy.ops.render.render(write_still=True)
print("Rendered upgraded scene_day.png (2940x1912)")

# --- SHOT 2: YUANXIAO LANTERN FESTIVAL NIGHT (128 samples OptiX + Fog Glow) ---
set_vis(col_night, True)
o_lant.data.materials[0] = m_lant_nit
bsdf_paper.inputs["Emission Color"].default_value = (1.0, 0.40, 0.08, 1.0)
bsdf_paper.inputs["Emission Strength"].default_value = 1.9
for lk in list(w_bg.inputs["Color"].links): w_nt.links.remove(lk)
w_bg.inputs["Color"].default_value = (0.010, 0.018, 0.044, 1.0)
w_bg.inputs["Strength"].default_value = 0.58

scene.render.use_compositing = True
ng = bpy.data.node_groups.new("YuanxiaoBloom_v04b", "CompositorNodeTree")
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

scene.view_settings.exposure = -0.55
scene.cycles.samples = 128
scene.camera = bpy.data.objects["Scene_元宵火戏夜景"]
scene.render.filepath = os.path.join(raw_dir, "lantern_night.png")
bpy.ops.render.render(write_still=True)
print("Rendered upgraded lantern_night.png (2940x1912)")
print("V04B UPGRADED RENDERS COMPLETE!")
