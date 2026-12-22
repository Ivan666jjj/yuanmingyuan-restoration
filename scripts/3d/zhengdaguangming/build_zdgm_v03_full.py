"""
圆明园「正大光明 · 主殿」v0.3 完整七间参数化精模、GLB 导出与 Cycles OptiX 渲染管线
Single source of truth for dimensions: zdgm_params.py (any Issue #75 proportion update
propagates across platform, columns, dougong, lattice doors, balustrades & roof!).

Outputs under zhengdaguangming/detail-v03/:
- 正大光明殿_精模_v03.blend
- zhengdaguangming.glb (uncompressed, Y-up, meter scale, origin at platform ground center, <= 10 MB)
- renders/zhengdaguangming-hero.webp     (2940x1912)
- renders/zhengdaguangming.webp          (1600w restoration image)
- renders/zhengdaguangming-thumb.webp    (720w thumbnail)
- renders/zhengdaguangming-front.webp    (1920x1200 orthographic south elevation)
- renders/zhengdaguangming-side.webp     (1920x1200 orthographic east elevation)
- renders/zhengdaguangming-oblique.webp  (1920x1200 clean southwest 3/4 view)

License: MIT (script) / CC BY-SA 4.0 (assets & renders).
"""

import os
import sys
import math
import random
import bpy
import bmesh
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from zdgm_params import PARAMS, derived
from zdgm_modules import (
    build_zdgm_materials, Batch,
    add_dougong_set, add_geshan_bay, add_xumizuo_block,
    add_imperial_plaque
)

# ==============================================================================
# 1. CLEAN SCENE & OPTIX GPU SETUP
# ==============================================================================
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.name = "正大光明 · 主殿精模 v0.3"
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 1.0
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
    col = bpy.data.collections.new(name)
    scene.collection.children.link(col)
    return col

COL_01 = make_col("01 汉白玉须弥座台基与三路踏跺")
COL_02 = make_col("02 大木柱网与和玺彩画梁枋")
COL_03 = make_col("03 檐下五踩重昂斗栱与封护檐板")
COL_04 = make_col("04 三交六椀隔扇门窗与磨砖围墙")
COL_05 = make_col("05 汉白玉寻杖望柱栏杆")
COL_06 = make_col("06 十檩卷棚歇山灰瓦大屋顶")
COL_07 = make_col("07 审阅与渲染相机")
COL_09 = make_col("09 庭院与远景环境 · 渲染用")

mats = build_zdgm_materials()

# Extra subtle materials for roof trim, dark wood gable & Hero courtyard backdrop
def solid_mat(name, color, rough=0.75, metallic=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metallic
    return m

MAT_RIDGE   = solid_mat("屋脊正吻戗脊灰瓦", (0.16, 0.175, 0.195), rough=0.62)
MAT_GABLE   = solid_mat("东西山花木板",     (0.18, 0.045, 0.038), rough=0.58)
MAT_COURTY  = solid_mat("前朝庭院墁地",     (0.42, 0.40, 0.37),   rough=0.90)
MAT_ROAD    = solid_mat("中轴青石御道",     (0.56, 0.55, 0.52),   rough=0.74)
MAT_HILL_1  = solid_mat("远景园林苍翠丘陵", (0.18, 0.22, 0.17),   rough=0.94)
MAT_HILL_2  = solid_mat("西山淡青远岫",     (0.32, 0.36, 0.40),   rough=0.96)
MAT_BARK    = solid_mat("庭院古松树干",     (0.13, 0.095, 0.068), rough=0.92)
MAT_PINE    = solid_mat("庭院墨绿松冠",     (0.05, 0.095, 0.056), rough=0.88)

# ==============================================================================
# 2. DERIVED METRIC DIMENSIONS FROM zdgm_params.py
# ==============================================================================
P = PARAMS
D = derived(P)
X_COLS     = D["col_xs"]            # 8 columns across 7 bays, [-16.24 .. +16.24]
Y_COLS     = D["col_ys"]            # 6 rows across 5 bays, [-8.00 .. +8.00]
X_END      = 0.5 * D["total_w"]     # 16.24 m
Y_EAVE     = 0.5 * D["total_d"]     # 8.00 m
Y_GOLD     = Y_EAVE - P["gallery_depth"]     # 6.08 m
X_GOLD_END = X_END - P["gallery_depth"]      # 14.32 m
Y_INNER    = 0.5 * P["inner_depths"][1]      # 2.24 m
X_GOLD_LIST = [-X_GOLD_END] + X_COLS[1:-1] + [X_GOLD_END]

Z_PLAT      = P["plat_h"]           # 1.76 m
Z_COL_TOP   = D["z_col_top"]        # 6.88 m
Z_DG_BOT    = Z_COL_TOP + P["pingbanfang_h"] # 7.02 m
Z_DG_TOP    = D["z_dg_top"]         # 7.74 m
COL_R       = P["eave_col_r"]       # 0.27 m

PLAT_X_HALF = X_END + P["plat_margin_x"]     # 18.24 m (total width 36.48 m)
PLAT_Y_N    = Y_EAVE + P["plat_margin_y"]    # +10.00 m
PLAT_Y_S    = -(Y_EAVE + P["plat_margin_y"]) # -10.00 m (v0.1 was -10.40, synced cleanly)
YUE_X_HALF  = 0.5 * P["moon_w"]              # 11.60 m (total 23.20 m)
YUE_Y_S     = PLAT_Y_S - P["moon_proj"]      # -18.20 m
STEP_COUNT  = 9
STEP_RUN    = P["stair_proj"]                # 3.20 m -> south toe at -21.40 m
STEP_TREAD  = STEP_RUN / STEP_COUNT
STEP_RISER  = Z_PLAT / (STEP_COUNT + 1)

# Helper to add extruded prism along X or Y into a Batch
def add_prism_x(batch, yz_pts, x0, x1):
    xa, xb = min(x0, x1), max(x0, x1)
    vf = [batch.bm.verts.new((xa, y, z)) for (y, z) in yz_pts]
    vb = [batch.bm.verts.new((xb, y, z)) for (y, z) in yz_pts]
    n = len(yz_pts)
    batch.bm.faces.new(vf); batch.bm.faces.new(list(reversed(vb)))
    for i in range(n):
        j = (i + 1) % n
        batch.bm.faces.new([vf[i], vf[j], vb[j], vb[i]])

def add_tube_strip(batch, pts, radius, sides=4):
    if len(pts) < 2: return
    vecs = [Vector(p) for p in pts]
    rings = []
    for i, p in enumerate(vecs):
        t = (vecs[1]-vecs[0]).normalized() if i==0 else ((vecs[-1]-vecs[-2]).normalized() if i==len(vecs)-1 else (vecs[i+1]-vecs[i-1]).normalized())
        up_r = Vector((0,0,1)) if abs(t.z)<0.92 else Vector((1,0,0))
        sd = t.cross(up_r).normalized(); up = sd.cross(t).normalized()
        rings.append([batch.bm.verts.new(p + sd*(math.cos(2*math.pi*k/sides)*radius) + up*(math.sin(2*math.pi*k/sides)*radius)) for k in range(sides)])
    for i in range(len(rings)-1):
        r0, r1 = rings[i], rings[i+1]
        for k in range(sides):
            kn = (k+1)%sides
            batch.bm.faces.new([r0[k], r0[kn], r1[kn], r1[k]])
    batch.bm.faces.new(list(reversed(rings[0]))); batch.bm.faces.new(rings[-1])

def add_solid_surface(batch, grid, thick):
    rows, cols = len(grid), len(grid[0])
    tv = [[batch.bm.verts.new(grid[r][c]) for c in range(cols)] for r in range(rows)]
    bv = [[batch.bm.verts.new((grid[r][c][0], grid[r][c][1], grid[r][c][2]-thick)) for c in range(cols)] for r in range(rows)]
    for r in range(rows-1):
        for c in range(cols-1):
            batch.bm.faces.new([tv[r][c], tv[r][c+1], tv[r+1][c+1], tv[r+1][c]])
            batch.bm.faces.new([bv[r][c], bv[r+1][c], bv[r+1][c+1], bv[r][c+1]])
    for c in range(cols-1):
        batch.bm.faces.new([tv[0][c], bv[0][c], bv[0][c+1], tv[0][c+1]])
        batch.bm.faces.new([tv[-1][c], tv[-1][c+1], bv[-1][c+1], bv[-1][c]])
    for r in range(rows-1):
        batch.bm.faces.new([tv[r][0], tv[r+1][0], bv[r+1][0], bv[r][0]])
        batch.bm.faces.new([tv[r][-1], bv[r][-1], bv[r+1][-1], tv[r+1][-1]])

# ==============================================================================
# 3. BUILD 01 汉白玉须弥座台基、南向月台与三路垂带踏跺（中路丹陛御路浮雕）
# ==============================================================================
b_plat  = Batch("汉白玉_须弥座台基与踏跺", COL_01, mats["marble"], uv_scale=0.28)
b_danbi = Batch("汉白玉_中路丹陛御路浮雕", COL_01, mats["danbi"])

# Main hall Sumeru pedestal + South Moon Terrace Sumeru pedestal (aligned flush at Z_PLAT!)
add_xumizuo_block(b_plat, -PLAT_X_HALF, PLAT_X_HALF, PLAT_Y_S, PLAT_Y_N, 0.0, Z_PLAT)
add_xumizuo_block(b_plat, -YUE_X_HALF,  YUE_X_HALF,  YUE_Y_S,  PLAT_Y_S + 0.30, 0.0, Z_PLAT)
# Clean flush marble paving top cap across the T-junction so zero seam shows on deck
b_plat.box(-PLAT_X_HALF + 0.02, PLAT_X_HALF - 0.02, PLAT_Y_S + 0.02, PLAT_Y_N - 0.02, Z_PLAT - 0.08, Z_PLAT + 0.005)
b_plat.box(-YUE_X_HALF + 0.02,  YUE_X_HALF - 0.02,  YUE_Y_S + 0.02,  PLAT_Y_S + 0.08, Z_PLAT - 0.08, Z_PLAT + 0.005)

def add_south_stair(xc, inner_w, has_danbi=False):
    hw = inner_w * 0.5
    cd_w = 0.42
    y_toe = YUE_Y_S - STEP_RUN
    # Treads
    for i in range(STEP_COUNT):
        yn = YUE_Y_S - (STEP_COUNT - 1 - i) * STEP_TREAD
        ys = yn - STEP_TREAD
        zt = (i + 1) * STEP_RISER
        b_plat.box(xc - hw, xc + hw, ys, yn + 0.03, 0.0, zt)
    # Central imperial Danbi dragon ramp (UV-mapped relief!)
    if has_danbi:
        rhw = 1.15  # 2.30 m wide carved dragon slab inside 5.20 m central flight
        add_prism_x(b_plat, [
            (y_toe - 0.02, 0.0),
            (y_toe - 0.02, STEP_RISER * 1.15),
            (YUE_Y_S + 0.04, Z_PLAT + 0.01),
            (YUE_Y_S + 0.04, 0.0),
        ], xc - rhw, xc + rhw)
        # Raised UV-mapped Danbi slab flush 0.02 m atop wedge
        b_danbi.uv_quad(
            (xc - rhw + 0.02, y_toe - 0.02, STEP_RISER * 1.18),
            (xc + rhw - 0.02, y_toe - 0.02, STEP_RISER * 1.18),
            (xc + rhw - 0.02, YUE_Y_S + 0.04, Z_PLAT + 0.03),
            (xc - rhw + 0.02, YUE_Y_S + 0.04, Z_PLAT + 0.03),
            0.0, 1.0, 0.0, 1.0
        )
        # Inner stone curbs flanking Danbi slab
        for sx in (-1.0, 1.0):
            cx0, cx1 = xc + sx * rhw, xc + sx * (rhw + 0.20)
            add_prism_x(b_plat, [
                (y_toe - 0.05, 0.0),
                (y_toe - 0.05, STEP_RISER * 1.45),
                (YUE_Y_S + 0.08, Z_PLAT + 0.07),
                (YUE_Y_S + 0.08, 0.0),
            ], min(cx0, cx1), max(cx0, cx1))
    # Outer 垂带 cheek walls + 象眼 + 抱鼓石
    for sx in (-1.0, 1.0):
        x0, x1 = xc + sx * hw, xc + sx * (hw + cd_w)
        add_prism_x(b_plat, [
            (y_toe - 0.16, 0.0),
            (y_toe - 0.16, STEP_RISER * 1.60),
            (YUE_Y_S - 0.04, Z_PLAT + 0.09),
            (YUE_Y_S + 0.22, Z_PLAT + 0.09),
            (YUE_Y_S + 0.22, 0.0),
        ], min(x0, x1), max(x0, x1))
        b_plat.box(min(x0, x1) - 0.03, max(x0, x1) + 0.03, y_toe - 0.38, y_toe + 0.04, 0.0, STEP_RISER * 2.4)

add_south_stair( 0.00, 5.20, has_danbi=True)
add_south_stair(-7.60, 2.80, has_danbi=False)
add_south_stair( 7.60, 2.80, has_danbi=False)
b_plat.finalize(); b_danbi.finalize()

# ==============================================================================
# 4. BUILD 02 大木柱网、古镜柱础、金龙和玺彩画额枋与「正大光明」鎏金悬匾
# ==============================================================================
b_bases   = Batch("汉白玉_古镜柱础",     COL_02, mats["marble"], uv_scale=0.45)
b_cols    = Batch("朱红漆_周围廊外檐金柱", COL_02, mats["crimson"], smooth=True, uv_scale=0.55)
b_beams   = Batch("朱红漆_大木额枋梁架",   COL_02, mats["crimson"], uv_scale=0.45)
b_hexi    = Batch("金龙和玺青绿彩画额枋",  COL_02, mats["hexi"])
b_smbeam  = Batch("小额枋_石绿彩饰",      COL_02, mats["dg_green"])
b_gold2   = Batch("贴金_雀替与匾框",      COL_02, mats["gold"])
b_plaque  = Batch("御书_正大光明匾面",    COL_02, mats["plaque"])

def add_col(x, y, r=COL_R):
    b_bases.box(x - r*1.35, x + r*1.35, y - r*1.35, y + r*1.35, Z_PLAT, Z_PLAT + 0.13)
    b_bases.cyl(x, y, Z_PLAT + 0.12, Z_PLAT + 0.25, r*1.22, r*1.06, segs=16)
    b_cols.cyl(x, y, Z_PLAT + 0.23, Z_COL_TOP, r, r*0.94, segs=18)

# Outer Eave Perimeter Columns (周围廊)
for x in X_COLS:
    add_col(x, -Y_EAVE, COL_R)
    add_col(x,  Y_EAVE, COL_R)
for y in (-Y_GOLD, -Y_INNER, Y_INNER, Y_GOLD):
    add_col(-X_END, y, COL_R)
    add_col( X_END, y, COL_R)
# Inner Gold Columns
for x in X_GOLD_LIST:
    add_col(x, -Y_GOLD, COL_R * 1.06)
    add_col(x,  Y_GOLD, COL_R * 1.06)
for y in (-Y_INNER, Y_INNER):
    add_col(-X_GOLD_END, y, COL_R * 1.06)
    add_col( X_GOLD_END, y, COL_R * 1.06)

# Perimeter Eave Architraves (大额枋 + UV-mapped 金龙和玺彩画 + 小额枋 + 雀替)
z_af0 = Z_COL_TOP - P["architrave_h"]
z_sf0 = z_af0 - P["small_beam_h"]
for sgn, sy in [(-1.0, -Y_EAVE), (1.0, Y_EAVE)]:
    b_beams.box(-(X_END+0.26), (X_END+0.26), sy-0.22, sy+0.22, z_af0, Z_COL_TOP)
    b_smbeam.box(-(X_END+0.20), (X_END+0.20), sy-0.18, sy+0.18, z_sf0, z_af0 - 0.03)
    # 1 full bay repeat of Hexi painted beam per bay on both South & North facades!
    yf = sy + sgn * 0.232
    for i in range(7):
        xa, xb = X_COLS[i], X_COLS[i+1]
        if sgn < 0:
            b_hexi.uv_quad((xa, yf, z_af0), (xb, yf, z_af0), (xb, yf, Z_COL_TOP), (xa, yf, Z_COL_TOP), 0.0, 1.0, 0.0, 1.0)
        else:
            b_hexi.uv_quad((xb, yf, z_af0), (xa, yf, z_af0), (xa, yf, Z_COL_TOP), (xb, yf, Z_COL_TOP), 0.0, 1.0, 0.0, 1.0)
        # Gilded 雀替 (carved brackets) beside each column
        b_gold2.box(xa + 0.24, xa + 0.84, sy - 0.14, sy + 0.14, z_sf0 - 0.05, z_af0 - 0.02)
        b_gold2.box(xb - 0.84, xb - 0.24, sy - 0.14, sy + 0.14, z_sf0 - 0.05, z_af0 - 0.02)

for sgn, sx in [(-1.0, -X_END), (1.0, X_END)]:
    b_beams.box(sx-0.22, sx+0.22, -(Y_EAVE+0.26), (Y_EAVE+0.26), z_af0, Z_COL_TOP)
    b_smbeam.box(sx-0.18, sx+0.18, -(Y_EAVE+0.20), (Y_EAVE+0.20), z_sf0, z_af0 - 0.03)
    xf = sx + sgn * 0.232
    y_bays = [-Y_EAVE, -Y_GOLD, -Y_INNER, Y_INNER, Y_GOLD, Y_EAVE]
    for i in range(5):
        ya, yb = y_bays[i], y_bays[i+1]
        if sgn > 0:
            b_hexi.uv_quad((xf, ya, z_af0), (xf, yb, z_af0), (xf, yb, Z_COL_TOP), (xf, ya, Z_COL_TOP), 0.0, 1.0, 0.0, 1.0)
        else:
            b_hexi.uv_quad((xf, yb, z_af0), (xf, ya, z_af0), (xf, ya, Z_COL_TOP), (xf, yb, Z_COL_TOP), 0.0, 1.0, 0.0, 1.0)

# Verandah tie-beams (穿插枋) & verandah ceiling soffit
for x in X_COLS:
    b_beams.box(x-0.16, x+0.16, -Y_EAVE, -Y_GOLD, Z_COL_TOP-0.58, Z_COL_TOP)
    b_beams.box(x-0.16, x+0.16,  Y_GOLD,  Y_EAVE, Z_COL_TOP-0.58, Z_COL_TOP)
for y in (-Y_GOLD, -Y_INNER, Y_INNER, Y_GOLD):
    b_beams.box(-X_END, -X_GOLD_END, y-0.16, y+0.16, Z_COL_TOP-0.58, Z_COL_TOP)
    b_beams.box( X_GOLD_END,  X_END, y-0.16, y+0.16, Z_COL_TOP-0.58, Z_COL_TOP)

# 雍正御书「正大光明」鎏金前倾悬匾 (hung prominently under central South bay eave!)
add_imperial_plaque(b_plaque, b_gold2, 0.0, -Y_EAVE - 0.64, Z_COL_TOP - 0.42, width=2.68, height=1.20, tilt_deg=11.0)

b_bases.finalize(); b_cols.finalize(); b_beams.finalize(); b_hexi.finalize(); b_smbeam.finalize(); b_gold2.finalize(); b_plaque.finalize()

# ==============================================================================
# 5. BUILD 03 檐下五踩重昂斗栱、平板枋、撩檐枋与封护檐板 (ALL 4 FACADES!)
# ==============================================================================
b_dg_b = Batch("斗栱_石青彩饰与平板枋", COL_03, mats["dg_blue"])
b_dg_g = Batch("斗栱_石绿彩饰与撩檐枋", COL_03, mats["dg_green"])
b_dg_y = Batch("斗栱_贴金昂嘴饰线",     COL_03, mats["gold"])
b_soff = Batch("檐下_封护檐板与廊顶",   COL_03, mats["dark_in"])

# 平板枋 + solid inner core backing (prevents ANY light/sky leakage through dougong!)
b_dg_b.box(-(X_END+0.28), (X_END+0.28), -(Y_EAVE+0.28), (Y_EAVE+0.28), Z_COL_TOP, Z_DG_BOT)
b_dg_b.box(-(X_END+0.06), (X_END+0.06), -(Y_EAVE+0.06), (Y_EAVE+0.06), Z_DG_BOT, Z_DG_TOP + 0.16)
b_dg_g.box(-(X_END+0.78), (X_END+0.78), -(Y_EAVE+0.78), (Y_EAVE+0.78), Z_DG_TOP - 0.10, Z_DG_TOP + 0.08)
b_dg_y.box(-(X_END+0.80), (X_END+0.80), -(Y_EAVE+0.80), (Y_EAVE+0.80), Z_DG_TOP - 0.04, Z_DG_TOP + 0.02)
b_soff.box(-(X_END+0.40), (X_END+0.40), -(Y_EAVE+0.40), (Y_EAVE+0.40), Z_COL_TOP + 0.04, Z_COL_TOP + 0.14)

# South & North 5-cai dougong rhythm (柱头科 + 平身科: 3 in central bay, 2 in side bays)
dg_xs = list(X_COLS)
for i in range(7):
    n_m = 3 if i == 3 else 2
    for k in range(1, n_m + 1):
        dg_xs.append(X_COLS[i] + (X_COLS[i+1] - X_COLS[i]) * k / (n_m + 1))
for dx in dg_xs:
    add_dougong_set(b_dg_b, b_dg_g, b_dg_y, dx, -Y_EAVE, Z_DG_BOT, facing_y=-1.0)
    add_dougong_set(b_dg_b, b_dg_g, b_dg_y, dx,  Y_EAVE, Z_DG_BOT, facing_y=+1.0)

# East & West 5-cai dougong clusters (rotated 90° around Z along ±X_END)
def add_dougong_x(xc, yc, z_base, facing_x):
    sx = facing_x
    b_dg_b.box(xc - 0.14, xc + 0.14, yc - 0.14, yc + 0.14, z_base, z_base + 0.14)
    b_dg_g.box(xc + sx*0.42, xc - sx*0.30, yc - 0.06, yc + 0.06, z_base + 0.14, z_base + 0.28)
    b_dg_b.box(xc - 0.06, xc + 0.06, yc - 0.36, yc + 0.36, z_base + 0.14, z_base + 0.27)
    b_dg_b.box(xc + sx*0.72, xc - sx*0.40, yc - 0.055, yc + 0.055, z_base + 0.33, z_base + 0.46)
    b_dg_g.box(xc - 0.06, xc + 0.06, yc - 0.54, yc + 0.54, z_base + 0.33, z_base + 0.45)
    b_dg_y.box(xc + sx*0.76, xc + sx*0.66, yc - 0.05, yc + 0.05, z_base + 0.30, z_base + 0.42)
    b_dg_g.box(xc + sx*0.90, xc - sx*0.44, yc - 0.055, yc + 0.055, z_base + 0.48, z_base + 0.60)
    b_dg_b.box(xc + sx*0.66 - 0.055, xc + sx*0.66 + 0.055, yc - 0.56, yc + 0.56, z_base + 0.50, z_base + 0.63)

for dy in (-6.08, -4.16, -2.24, 0.0, 2.24, 4.16, 6.08):
    add_dougong_x(-X_END, dy, Z_DG_BOT, -1.0)
    add_dougong_x( X_END, dy, Z_DG_BOT, +1.0)

b_dg_b.finalize(); b_dg_g.finalize(); b_dg_y.finalize(); b_soff.finalize()

# ==============================================================================
# 6. BUILD 04 干摆磨砖围墙与三交六椀菱花隔扇门/槛窗
# ==============================================================================
b_brick  = Batch("干摆磨砖_山墙与槛墙",     COL_04, mats["brick"], uv_scale=0.45)
b_jujube = Batch("深枣红_三交六椀隔扇门窗", COL_04, mats["jujube"])
b_gold4  = Batch("贴金_隔扇菱花饰件",       COL_04, mats["gold"])
b_paper  = Batch("糊窗_高丽素纸",           COL_04, mats["paper"])
b_dark4  = Batch("殿内_深影衬底",           COL_04, mats["dark_in"])

# Solid East & West gable enclosure walls (干摆磨砖对缝)
for sx in (-X_GOLD_END, X_GOLD_END):
    b_brick.box(sx - 0.24, sx + 0.24, -Y_GOLD, Y_GOLD, Z_PLAT, Z_COL_TOP)

# Helper for 槛窗 (upper lattice windows above brick sill wall for outer 4 bays)
def add_kanchuang_bay(x0, x1, y_plane, z_sill, z_top, facing_y=-1.0, n_leaves=4):
    sy = facing_y
    # Brick lower sill wall (干摆磨砖槛墙)
    b_brick.box(x0, x1, y_plane - 0.22, y_plane + 0.22, Z_PLAT, z_sill)
    # Stone sill cap
    b_jujube.box(x0, x1, y_plane - 0.14, y_plane + 0.14, z_sill, z_sill + 0.10)
    b_jujube.box(x0, x1, y_plane - 0.14, y_plane + 0.14, z_top - 0.10, z_top)
    b_jujube.box(x0, x0 + 0.12, y_plane - 0.12, y_plane + 0.12, z_sill, z_top)
    b_jujube.box(x1 - 0.12, x1, y_plane - 0.12, y_plane + 0.12, z_sill, z_top)
    # Paper & interior dark shadow backing
    b_paper.box(x0 + 0.10, x1 - 0.10, y_plane - sy*0.02, y_plane - sy*0.04, z_sill + 0.08, z_top - 0.08)
    b_dark4.box(x0 + 0.08, x1 - 0.08, y_plane - sy*0.08, y_plane - sy*0.16, z_sill + 0.08, z_top - 0.08)
    # Transom + diamond lattice leaves
    z_tr = z_top - 0.65
    b_jujube.box(x0, x1, y_plane - 0.10, y_plane + 0.10, z_tr, z_tr + 0.09)
    lw = (x1 - x0 - 0.24) / n_leaves
    yo = y_plane + sy * 0.03
    for k in range(n_leaves):
        lx0 = x0 + 0.12 + k * lw
        lx1 = lx0 + lw
        xm = 0.5 * (lx0 + lx1)
        b_jujube.box(lx0, lx0 + 0.045, y_plane - 0.06, y_plane + 0.06, z_sill + 0.10, z_top - 0.10)
        b_jujube.box(lx1 - 0.045, lx1, y_plane - 0.06, y_plane + 0.06, z_sill + 0.10, z_top - 0.10)
        b_jujube.box(xm - 0.014, xm + 0.014, yo - 0.015, yo + 0.015, z_sill + 0.12, z_tr)
        for r in range(3):
            za = z_sill + 0.12 + (z_tr - z_sill - 0.12) * (r / 3.0)
            zb = z_sill + 0.12 + (z_tr - z_sill - 0.12) * ((r + 1) / 3.0)
            zm = 0.5 * (za + zb)
            b_jujube.box(lx0 + 0.05, lx1 - 0.05, yo - 0.015, yo + 0.015, zm - 0.012, zm + 0.012)
            b_jujube.line_rod((lx0 + 0.06, yo, za + 0.02), (lx1 - 0.06, yo, zb - 0.02), 0.012, segs=4)
            b_jujube.line_rod((lx1 - 0.06, yo, za + 0.02), (lx0 + 0.06, yo, zb - 0.02), 0.012, segs=4)
            b_gold4.sphere(xm, yo + sy * 0.012, zm, 0.020, 0.012, 0.020, sub=1)
        # Transom X-bar
        b_jujube.line_rod((lx0 + 0.06, yo, z_tr + 0.10), (lx1 - 0.06, yo, z_top - 0.12), 0.012, segs=4)
        b_jujube.line_rod((lx1 - 0.06, yo, z_tr + 0.10), (lx0 + 0.06, yo, z_top - 0.12), 0.012, segs=4)

# South Front 7 Bays (Center 3 bays: full-height 三交六椀菱花隔扇门; Outer 4 bays: 磨砖槛墙 + 槛窗)
z_door_top = Z_COL_TOP - 0.45
for i in range(7):
    xa, xb = X_GOLD_LIST[i] + 0.28, X_GOLD_LIST[i+1] - 0.28
    # Upper spandrel wall above door/window lintel up to Z_COL_TOP (zero gap!)
    b_jujube.box(X_GOLD_LIST[i], X_GOLD_LIST[i+1], -Y_GOLD - 0.20, -Y_GOLD + 0.20, z_door_top, Z_COL_TOP)
    b_jujube.box(X_GOLD_LIST[i], X_GOLD_LIST[i+1],  Y_GOLD - 0.20,  Y_GOLD + 0.20, z_door_top, Z_COL_TOP)
    if i in (2, 3, 4):
        n_l = 6 if i == 3 else 4
        add_geshan_bay(b_jujube, b_gold4, b_paper, b_dark4, xa, xb, -Y_GOLD, Z_PLAT, z_door_top, n_leaves=n_l)
    else:
        add_kanchuang_bay(xa, xb, -Y_GOLD, Z_PLAT + 1.18, z_door_top, facing_y=-1.0, n_leaves=4)
    # North rear facade: central bay door + flanking 槛窗
    if i == 3:
        add_kanchuang_bay(xa, xb, Y_GOLD, Z_PLAT + 0.16, z_door_top, facing_y=+1.0, n_leaves=4)
    else:
        add_kanchuang_bay(xa, xb, Y_GOLD, Z_PLAT + 1.24, z_door_top, facing_y=+1.0, n_leaves=4)

b_brick.finalize(); b_jujube.finalize(); b_gold4.finalize(); b_paper.finalize(); b_dark4.finalize()

# ==============================================================================
# 7. BUILD 05 汉白玉寻杖望柱栏杆 (T-SHAPED PLATFORM + MOON TERRACE, CLEANLY TERMINATED)
# ==============================================================================
b_rail = Batch("汉白玉_寻杖望柱栏杆", COL_05, mats["marble"], uv_scale=0.42)

def add_rail(p0, p1, n_seg, ends=(True, True)):
    x0, y0 = p0; x1, y1 = p1
    dx, dy = x1 - x0, y1 - y0
    is_y = abs(dy) > abs(dx)
    # 地栿 + 华板 + 盆唇 + 寻杖
    for rz0, rz1, ht in [(0.0, 0.14, 0.14), (0.14, 0.60, 0.055), (0.60, 0.67, 0.075), (0.90, 0.98, 0.085)]:
        if is_y:
            b_rail.box(x0 - ht, x0 + ht, min(y0, y1), max(y0, y1), Z_PLAT + rz0, Z_PLAT + rz1)
        else:
            b_rail.box(min(x0, x1), max(x0, x1), y0 - ht, y0 + ht, Z_PLAT + rz0, Z_PLAT + rz1)
    # Carved 望柱 + lotus finials + upper 寻杖柱 balusters
    for k in range(n_seg + 1):
        if k == 0 and not ends[0]: continue
        if k == n_seg and not ends[1]: continue
        t = k / n_seg
        px, py = x0 + dx * t, y0 + dy * t
        b_rail.box(px - 0.11, px + 0.11, py - 0.11, py + 0.11, Z_PLAT, Z_PLAT + 1.18)
        b_rail.box(px - 0.135, px + 0.135, py - 0.135, py + 0.135, Z_PLAT + 1.06, Z_PLAT + 1.13)
        b_rail.cyl(px, py, Z_PLAT + 1.18, Z_PLAT + 1.42, 0.10, 0.072, segs=10)
        b_rail.sphere(px, py, Z_PLAT + 1.44, 0.082, 0.082, 0.082, sub=1)
    for k in range(n_seg):
        for f in (0.33, 0.67):
            t = (k + f) / n_seg
            px, py = x0 + dx * t, y0 + dy * t
            b_rail.cyl(px, py, Z_PLAT + 0.67, Z_PLAT + 0.90, 0.042, 0.036, segs=8)

O = 0.30
add_rail((-PLAT_X_HALF+O, PLAT_Y_N-O), (PLAT_X_HALF-O, PLAT_Y_N-O), 16, (True, True))
add_rail((-PLAT_X_HALF+O, PLAT_Y_S+O), (-PLAT_X_HALF+O, PLAT_Y_N-O), 9, (True, False))
add_rail(( PLAT_X_HALF-O, PLAT_Y_S+O), ( PLAT_X_HALF-O, PLAT_Y_N-O), 9, (True, False))
add_rail((-PLAT_X_HALF+O, PLAT_Y_S+O), (-YUE_X_HALF+O, PLAT_Y_S+O), 3, (False, True))
add_rail(( YUE_X_HALF-O,  PLAT_Y_S+O), ( PLAT_X_HALF-O, PLAT_Y_S+O), 3, (True, False))
add_rail((-YUE_X_HALF+O, YUE_Y_S+O), (-YUE_X_HALF+O, PLAT_Y_S+O), 4, (True, False))
add_rail(( YUE_X_HALF-O, YUE_Y_S+O), ( YUE_X_HALF-O, PLAT_Y_S+O), 4, (True, False))
# South Moon Terrace segments around the 3 stair flights (center ±3.02, sides ±7.60±1.82)
add_rail((-YUE_X_HALF+O, YUE_Y_S+O), (-9.42, YUE_Y_S+O), 1, (False, True))
add_rail((-5.78, YUE_Y_S+O), (-3.02, YUE_Y_S+O), 2, (True, True))
add_rail(( 3.02, YUE_Y_S+O), ( 5.78, YUE_Y_S+O), 2, (True, True))
add_rail(( 9.42, YUE_Y_S+O), (YUE_X_HALF-O, YUE_Y_S+O), 1, (True, False))
b_rail.finalize()

# ==============================================================================
# 8. BUILD 06 十檩卷棚歇山灰瓦大屋顶 (PROVEN C1 ROLL-TOP MATH + RIBS + RAFTERS + 走兽)
# ==============================================================================
ROOF_OH      = P["eave_overhang"]          # 2.15 m
ROOF_Y_EAVE  = Y_EAVE + ROOF_OH            # 10.15 m
ROOF_X_EAVE  = X_END  + ROOF_OH            # 18.39 m
X_SHANHUA    = X_END  - P["shoushan"]      # 15.09 m (positive Qing 收山!)
ROOF_Y_ARCH  = 1.75
ROOF_S_TOP   = 0.66
ROOF_S_EAVE  = 0.36
ROOF_Z_EAVE  = Z_DG_TOP - 0.30             # Clears 撩檐枋 cleanly (zero bleed-through!) & showcases 五踩斗栱!
ROOF_LIFT    = 0.52
ROOF_THICK   = 0.16
_L_SLOPE     = ROOF_Y_EAVE - ROOF_Y_ARCH
_DZ_ARCH     = 0.5 * ROOF_S_TOP * ROOF_Y_ARCH
_DZ_SLOPE    = 0.5 * (ROOF_S_TOP + ROOF_S_EAVE) * _L_SLOPE
ROOF_Z_RIDGE = ROOF_Z_EAVE + _DZ_ARCH + _DZ_SLOPE
ROOF_Y_SHANHUA = 3.85

def roof_z_base(ay):
    ay = abs(ay)
    if ay <= ROOF_Y_ARCH:
        k = ROOF_S_TOP / (2.0 * ROOF_Y_ARCH)
        return ROOF_Z_RIDGE - k * (ay * ay)
    u = ay - ROOF_Y_ARCH
    z_t = ROOF_Z_RIDGE - _DZ_ARCH
    return z_t - ROOF_S_TOP * u + 0.5 * (ROOF_S_TOP - ROOF_S_EAVE) * (u * u) / _L_SLOPE

ROOF_Z_SHANHUA_BOT = roof_z_base(ROOF_Y_SHANHUA)

def corner_lift(ax, ay):
    ty = max(0.0, (abs(ay) - ROOF_Y_SHANHUA) / (ROOF_Y_EAVE - ROOF_Y_SHANHUA))
    tx = max(0.0, (abs(ax) - X_SHANHUA) / (ROOF_X_EAVE - X_SHANHUA))
    return (ty ** 1.6) * (tx ** 2.2)

def roof_z_world(x, y):
    return roof_z_base(abs(y)) + ROOF_LIFT * corner_lift(abs(x), abs(y))

def hip_x_lim(ay):
    ay = abs(ay)
    if ay <= ROOF_Y_SHANHUA:
        return X_SHANHUA
    t = (ay - ROOF_Y_SHANHUA) / (ROOF_Y_EAVE - ROOF_Y_SHANHUA)
    return X_SHANHUA + (ROOF_X_EAVE - X_SHANHUA) * t

b_roof  = Batch("青灰筒瓦_卷棚歇山大屋顶", COL_06, mats["tile"], smooth=True, uv_scale=0.28)
b_ribs  = Batch("青灰筒瓦_屋面瓦垄与勾头", COL_06, mats["tile"], uv_scale=0.28)
b_rtrim = Batch("灰瓦_博风戗脊与脊兽",     COL_06, MAT_RIDGE)
b_rgab  = Batch("东西山花板与悬鱼",        COL_06, MAT_GABLE)
b_raft  = Batch("檐下_青绿檐椽与飞椽",     COL_06, mats["rafter"])
b_gold6 = Batch("檐口_贴金椽头与悬鱼饰",   COL_06, mats["gold"])

y_samples = [ROOF_Y_ARCH*(k/7.0) for k in range(8)] + [ROOF_Y_ARCH + (ROOF_Y_EAVE-ROOF_Y_ARCH)*(k/14.0) for k in range(1, 15)]
N_RX = 34

# South & North main curved slopes
for sgn in (-1.0, 1.0):
    grid = []
    for ay in y_samples:
        xl = hip_x_lim(ay)
        row = []
        for jx in range(N_RX + 1):
            tv = -1.0 + 2.0 * (jx / N_RX)
            x = tv * xl; y = sgn * ay
            row.append((x, y, roof_z_world(x, y)))
        grid.append(row)
    add_solid_surface(b_roof, grid, ROOF_THICK)
    add_tube_strip(b_rtrim, [grid[-1][jx] for jx in range(N_RX + 1)], radius=0.095, sides=4)

# East & West Gable Hips (山撒头) + 山花 + 博风 + 戗脊 + 仙人走兽 silhouettes
N_GU, N_GV = 10, 18
for sx_sgn in (-1.0, 1.0):
    grid = []
    for iu in range(N_GU + 1):
        tu = iu / N_GU
        xa = X_SHANHUA + (ROOF_X_EAVE - X_SHANHUA) * tu
        yl = ROOF_Y_SHANHUA + (ROOF_Y_EAVE - ROOF_Y_SHANHUA) * tu
        zc = roof_z_base(yl)
        row = []
        for iv in range(N_GV + 1):
            tv = -1.0 + 2.0 * (iv / N_GV)
            y = tv * yl
            z = zc + ROOF_LIFT * corner_lift(xa, yl) * (abs(tv) ** 2.2)
            row.append((sx_sgn * xa, y, z))
        grid.append(row)
    add_solid_surface(b_roof, grid, ROOF_THICK)
    add_tube_strip(b_rtrim, [grid[-1][iv] for iv in range(N_GV + 1)], radius=0.095, sides=4)

    # 山花板 + 博风板 + 贴金悬鱼
    sh_pts = [(-ROOF_Y_SHANHUA + 2.0*ROOF_Y_SHANHUA*(k/22.0), roof_z_base(-ROOF_Y_SHANHUA + 2.0*ROOF_Y_SHANHUA*(k/22.0))) for k in range(23)]
    add_prism_x(b_rgab, sh_pts, sx_sgn*(X_SHANHUA - 0.06), sx_sgn*(X_SHANHUA - 0.28))
    add_tube_strip(b_rtrim, [(sx_sgn*(X_SHANHUA + 0.05), py, pz + 0.06) for (py, pz) in sh_pts], radius=0.125, sides=4)
    add_tube_strip(b_rtrim, [(sx_sgn*(X_SHANHUA + 0.05), -ROOF_Y_SHANHUA, ROOF_Z_SHANHUA_BOT + 0.06),
                             (sx_sgn*(X_SHANHUA + 0.05),  ROOF_Y_SHANHUA, ROOF_Z_SHANHUA_BOT + 0.06)], radius=0.09, sides=4)
    # 贴金悬鱼 ornament centered under gable arch apex
    b_gold6.box(sx_sgn*(X_SHANHUA + 0.06) - 0.06, sx_sgn*(X_SHANHUA + 0.06) + 0.06, -0.34, 0.34, ROOF_Z_RIDGE - 1.15, ROOF_Z_RIDGE - 0.12)

    # 戗脊 (Corner hip ridges) + 7 仙人走兽 silhouettes along lower hip slope
    for y_sgn in (-1.0, 1.0):
        qj = []
        for iu in range(N_GU + 1):
            tu = iu / N_GU
            xa = X_SHANHUA + (ROOF_X_EAVE - X_SHANHUA) * tu
            ya = ROOF_Y_SHANHUA + (ROOF_Y_EAVE - ROOF_Y_SHANHUA) * tu
            qj.append((sx_sgn*xa, y_sgn*ya, roof_z_world(sx_sgn*xa, y_sgn*ya) + 0.11))
        add_tube_strip(b_rtrim, qj, radius=0.12, sides=4)
        for bs_i in range(6):
            tu = 0.56 + bs_i * 0.072
            xa = X_SHANHUA + (ROOF_X_EAVE - X_SHANHUA) * tu
            ya = ROOF_Y_SHANHUA + (ROOF_Y_EAVE - ROOF_Y_SHANHUA) * tu
            zb = roof_z_world(sx_sgn*xa, y_sgn*ya) + 0.22
            h_b = 0.34 if bs_i == 5 else (0.28 - bs_i * 0.015)
            b_rtrim.box(sx_sgn*xa - 0.07, sx_sgn*xa + 0.07, y_sgn*ya - 0.07, y_sgn*ya + 0.07, zb, zb + h_b)

# Cylindrical tile ribs (compact 3-sided tubes for low GLB size + super crisp grazing highlights!)
for ir in range(1, 84):
    x = -ROOF_X_EAVE + 2.0 * ROOF_X_EAVE * (ir / 84.0)
    ax = abs(x)
    if ax >= ROOF_X_EAVE - 0.20: continue
    if ax <= X_SHANHUA:
        pts = [(x, -ay, roof_z_world(x, -ay)+0.04) for ay in reversed(y_samples[1::2])] + [(x, ay, roof_z_world(x, ay)+0.04) for ay in y_samples[::2]]
        add_tube_strip(b_ribs, pts, radius=0.042, sides=3)
    else:
        t = (ax - X_SHANHUA) / (ROOF_X_EAVE - X_SHANHUA)
        ys = ROOF_Y_SHANHUA + (ROOF_Y_EAVE - ROOF_Y_SHANHUA) * t + 0.16
        if ys < ROOF_Y_EAVE - 0.20:
            for sgn in (-1.0, 1.0):
                pts = [(x, sgn*(ys + (ROOF_Y_EAVE-ys)*(k/3.0)), roof_z_world(x, sgn*(ys+(ROOF_Y_EAVE-ys)*(k/3.0)))+0.04) for k in range(4)]
                add_tube_strip(b_ribs, pts, radius=0.042, sides=3)

for sx_sgn in (-1.0, 1.0):
    for ir in range(1, 42):
        y = -ROOF_Y_EAVE + 2.0 * ROOF_Y_EAVE * (ir / 42.0)
        ay = abs(y)
        if ay >= ROOF_Y_EAVE - 0.20: continue
        tu_s = 0.0 if ay <= ROOF_Y_SHANHUA else (ay - ROOF_Y_SHANHUA)/(ROOF_Y_EAVE - ROOF_Y_SHANHUA) + 0.05
        if tu_s >= 0.92: continue
        pts = []
        for k in range(5):
            tu = tu_s + (1.0 - tu_s) * (k / 4.0)
            xa = X_SHANHUA + (ROOF_X_EAVE - X_SHANHUA) * tu
            yl = ROOF_Y_SHANHUA + (ROOF_Y_EAVE - ROOF_Y_SHANHUA) * tu
            tv_a = min(1.0, ay / max(0.1, yl))
            pts.append((sx_sgn*xa, y, roof_z_base(yl) + ROOF_LIFT*corner_lift(xa, yl)*(tv_a**2.2) + 0.04))
        add_tube_strip(b_ribs, pts, radius=0.042, sides=3)

# Eave rafters strictly bounded INSIDE corner hip lines (never protruding!)
for sgn in (-1.0, 1.0):
    for ir in range(1, 72):
        x = -X_END + 2.0 * X_END * (ir / 72.0)
        y_out = sgn * (ROOF_Y_EAVE - 0.18)
        y_in  = sgn * (Y_EAVE - 0.10)
        z_out = roof_z_world(x, y_out) - 0.20
        z_in  = roof_z_world(x, y_in) - 0.22
        b_raft.line_rod((x, y_out, z_out), (x, y_in, z_in), 0.048, segs=4)
        b_gold6.box(x - 0.04, x + 0.04, y_out - 0.03, y_out + 0.03, z_out - 0.04, z_out + 0.04)

# Attic closure box strictly below roof underside
b_roof.box(-14.5, 14.5, -6.8, 6.8, Z_DG_TOP - 0.05, Z_DG_TOP + 0.25)

b_roof.finalize(); b_ribs.finalize(); b_rtrim.finalize(); b_rgab.finalize(); b_raft.finalize(); b_gold6.finalize()

# ==============================================================================
# 9. BUILD 09 HERO RENDER BACKDROP (COURTYARD PAVING + IMPERIAL ROAD + DISTANT HILLS + PINES)
#    Kept strictly in COL_09 and EXCLUDED from GLB export!
# ==============================================================================
b_gnd   = Batch("渲染用_前朝广场墁地", COL_09, MAT_COURTY)
b_road  = Batch("渲染用_中轴御道青石", COL_09, MAT_ROAD)
b_hill1 = Batch("渲染用_远景翠峦",     COL_09, MAT_HILL_1, smooth=True)
b_hill2 = Batch("渲染用_西山淡青远岫", COL_09, MAT_HILL_2, smooth=True)
b_bark  = Batch("渲染用_庭院古松树干", COL_09, MAT_BARK, smooth=True)
b_pine  = Batch("渲染用_庭院云片松冠", COL_09, MAT_PINE, smooth=False)

b_gnd.box(-260.0, 260.0, -260.0, 260.0, -0.30, -0.01)
b_road.box(-3.6, 3.6, -120.0, YUE_Y_S - STEP_RUN + 0.1, -0.01, 0.04)
# Gentle distant northern hills framing behind 正大光明殿 (Y > +60 m)
def add_hill_ridge(batch, y_center, width_x, depth_y, max_h, seed):
    rng = random.Random(seed)
    nx, ny = 36, 12
    grid = []
    for j in range(ny + 1):
        ty = j / ny
        y = y_center - depth_y * 0.5 + depth_y * ty
        ey = math.sin(ty * math.pi)
        row = []
        for i in range(nx + 1):
            tx = i / nx
            x = -width_x * 0.5 + width_x * tx
            ex = math.sin(tx * math.pi) ** 0.7
            wave = 0.55 + 0.28 * math.sin(tx * math.pi * 3.2 + seed) + 0.17 * math.cos(tx * math.pi * 6.5)
            z = max(0.0, max_h * ey * ex * wave)
            row.append((x, y, z - 0.1))
        grid.append(row)
    add_solid_surface(batch, grid, 1.5)

add_hill_ridge(b_hill1,  95.0, 340.0,  75.0, 14.0, 1725)
add_hill_ridge(b_hill2, 185.0, 480.0, 110.0, 32.0, 1736)

b_gnd.finalize(); b_road.finalize(); b_hill1.finalize(); b_hill2.finalize()

# ==============================================================================
# 10. LIGHTING & CAMERAS (HERO 2940x1912 + 3 CLEAN ORTHOGRAPHIC VIEWS)
# ==============================================================================
w = bpy.data.worlds.new("清宫日光天空")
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
wsky.sun_rotation = math.radians(144.0)  # Warm golden afternoon raking South-Southwest facade!
wbg.inputs["Strength"].default_value = 0.82
wnt.links.new(wsky.outputs["Color"], wbg.inputs["Color"])
wnt.links.new(wbg.outputs["Background"], wout.inputs["Surface"])

def add_cam(name, loc, target, cam_type='PERSP', lens=36.0, ortho_scale=46.0):
    cd = bpy.data.cameras.new(name)
    cd.type = cam_type
    if cam_type == 'PERSP': cd.lens = lens
    else: cd.ortho_scale = ortho_scale
    cd.clip_end = 900.0
    co = bpy.data.objects.new(name, cd)
    co.location = Vector(loc)
    co.rotation_euler = (Vector(target) - co.location).to_track_quat('-Z', 'Y').to_euler()
    COL_07.objects.link(co)
    return co

cam_hero    = add_cam("Cam_Hero_西南正殿全景", (-27.0, -45.0, 9.2),  (0.0, -3.0, 4.8),  'PERSP', lens=35.0)
cam_front   = add_cam("Cam_正南立面",          (0.0,   -65.0, 5.8),  (0.0,  0.0, 5.8),  'ORTHO', ortho_scale=44.5)
cam_side    = add_cam("Cam_正东侧面",          (65.0,   -4.2, 5.8),  (0.0, -4.2, 5.8),  'ORTHO', ortho_scale=39.5)
cam_oblique = add_cam("Cam_西南斜俯视",        (-38.0, -46.0, 26.0), (0.0, -4.0, 4.5),  'ORTHO', ortho_scale=47.5)

# Save full v0.3 blend file (allow overriding via ZDGM_V03_BLEND env var so repo stays clean)
blend_out = os.environ.get("ZDGM_V03_BLEND", os.path.join(HERE, "正大光明殿_精模_v03.blend"))
bpy.ops.wm.save_as_mainfile(filepath=blend_out)
print(f"Saved full v0.3 blend: {blend_out} | Ridge Z = {ROOF_Z_RIDGE:.2f} m")

if "--no-render" in sys.argv:
    print("Skipping intermediate v0.3 GLB export & renders (--no-render).")
    sys.exit(0)

# ==============================================================================
# 11. EXPORT UNCOMPRESSED Y-UP METRIC GLB (COLLECTIONS 01..06 ONLY, <= 10 MB!)
# ==============================================================================
bpy.ops.object.select_all(action='DESELECT')
export_cols = [COL_01, COL_02, COL_03, COL_04, COL_05, COL_06]
total_tris = 0
for c in export_cols:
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
    export_image_format='JPEG',  # 100% universal core glTF 2.0 compatibility + compact size!
    export_image_quality=88,
)
glb_mb = os.path.getsize(glb_out) / (1024 * 1024)
print(f"Exported GLB: {glb_out} | Size: {glb_mb:.2f} MB | Triangles: {total_tris:,}")

# ==============================================================================
# 12. RENDER HERO (2940x1912) + 3 CLEAN VIEWS (1920x1200)
# ==============================================================================
raw_dir = os.environ.get("ZDGM_V03_RAW", os.path.join(HERE, "raw_renders"))
os.makedirs(raw_dir, exist_ok=True)
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGB'

def set_vis(col, v):
    col.hide_render = not v
    for o in col.objects:
        o.hide_render = not v

# 1) HERO SHOT (with full courtyard & distant hills!)
set_vis(COL_09, True)
scene.render.film_transparent = False
scene.render.resolution_x = 2940
scene.render.resolution_y = 1912
scene.view_settings.exposure = -2.45
scene.cycles.samples = 96
scene.camera = cam_hero
scene.render.filepath = os.path.join(raw_dir, "hero.png")
bpy.ops.render.render(write_still=True)
print("Rendered hero.png (2940x1912)")

# 2) THREE CLEAN ORTHOGRAPHIC / ISOLATED VIEWS (clean pale architectural sky backdrop, no backdrop clutter!)
set_vis(COL_09, False)
scene.render.film_transparent = True
scene.render.image_settings.color_mode = 'RGBA'
scene.render.resolution_x = 1920
scene.render.resolution_y = 1200
scene.view_settings.exposure = -2.35
scene.cycles.samples = 64

for name, cam in [("front", cam_front), ("side", cam_side), ("oblique", cam_oblique)]:
    scene.camera = cam
    scene.render.filepath = os.path.join(raw_dir, f"{name}.png")
    bpy.ops.render.render(write_still=True)
    print(f"Rendered {name}.png (1920x1200)")

print("ZDGM V03 FULL BUILD, GLB & RENDERS COMPLETE!")
