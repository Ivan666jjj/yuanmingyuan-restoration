"""
圆明园「正大光明」v0.5 前朝全院落拟真化精模、Cycles Vertex AO 烘焙与 GLB 导出脚本
Non-destructively loads base v0.3 main hall .blend (built via build_zdgm_v03_full.py --no-render),
reuses deduplicated glTF-native PBR materials (Albedo + Normal + Roughness + auto world-space box UVs),
upgrades the courtyard compound:
- 72 m x 74 m staggered gray-brick forecourt (青砖墁地 PBR) & bluestone ceremonial road (青石御道 PBR)
- East & West 5-bay side halls with UV-mapped Hexi painted architraves, dougong, eave rafters,
  brick 墀头 pilasters, overhanging 博风板 gable eaves & 悬鱼 pendants
- Southern imperial gate 「出入贤良门」 with 3D gilded door-stud grids (门钉 5x7/leaf), ring knockers,
  sloped stair curbs (垂带), UV-mapped Hexi beams, dougong, rafters, twin 正吻 & imperial plaque 「門良賢入出」
- Four-sided weathered cinnabar palace walls (宫廷朱红粉墙 PBR) + marble plinth & rear Shoushan passage
- 8 sculpted ancient Beijing pines with octagonal marble planters (八角树池), multi-segment gnarled trunks,
  secondary branches & 20 layered organic needle cloud pads per tree (pine_bark & pine_foliage PBR)
- Distance-controlled Cycles Vertex Ambient Occlusion (COLOR_0) bake remapped to [0.48, 1.00]

Outputs directly to:
- public/models/zhengdaguangming.glb (uncompressed, Y-up, metric, JPEG PBR textures, target <= 6.95 MB)
- public/images/3d/zhengdaguangming-{hero,front,side,oblique}.webp

License: MIT (script) / CC BY-SA 4.0 (assets & renders).
"""

import math
import os
import random
import subprocess
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = str(Path(HERE).resolve().parents[2])
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from zdgm_modules import Batch, build_zdgm_materials

scene = bpy.context.scene
scene.name = "正大光明 · 前朝全院落拟真精模 v0.5"
scene.render.engine = 'CYCLES'
try:
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'OPTIX'
    prefs.get_devices()
    has_gpu = False
    for d in prefs.devices:
        d.use = (d.type == 'OPTIX')
        if d.use:
            has_gpu = True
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

# Reuse deduplicated glTF-native PBR materials (load any purged by .blend save)
_mats = build_zdgm_materials()
MAT_MARBLE      = _mats["marble"]
MAT_TILE        = _mats["tile"]
MAT_RIDGE       = bpy.data.materials["屋脊正吻戗脊灰瓦"]
MAT_CRIMSON     = _mats["crimson"]
MAT_JUJUBE      = _mats["jujube"]
MAT_DG_G        = _mats["dg_green"]
MAT_DG_B        = _mats["dg_blue"]
MAT_GOLD        = _mats["gold"]
MAT_BRICK       = _mats["brick"]
MAT_PAPER       = _mats["paper"]
MAT_HEXI        = _mats["hexi"]
MAT_RAFTER      = _mats["rafter"]
MAT_RED_WALL    = _mats["red_wall"]
MAT_PAVE        = _mats["pave"]
MAT_ROAD        = _mats["road"]
MAT_BARK        = _mats["bark"]
MAT_PINE        = _mats["pine"]
MAT_PLAQUE_CRXL = _mats["plaque_crxl"]
MAT_SOIL        = _mats["dark_in"]


class EnvBatch(Batch):
    """Extends zdgm_modules.Batch (world-space box UVs) with prism & organic helpers."""

    def quad_prism_x(self, yz_pts, x0, x1):
        xa, xb = min(x0, x1), max(x0, x1)
        vf = [self.bm.verts.new((xa, y, z)) for (y, z) in yz_pts]
        vb = [self.bm.verts.new((xb, y, z)) for (y, z) in yz_pts]
        n = len(yz_pts)
        self.bm.faces.new(vf)
        self.bm.faces.new(list(reversed(vb)))
        for i in range(n):
            j = (i + 1) % n
            self.bm.faces.new((vf[i], vf[j], vb[j], vb[i]))

    def quad_prism_y(self, xz_pts, y0, y1):
        ya, yb = min(y0, y1), max(y0, y1)
        vf = [self.bm.verts.new((x, ya, z)) for (x, z) in xz_pts]
        vb = [self.bm.verts.new((x, yb, z)) for (x, z) in xz_pts]
        n = len(xz_pts)
        self.bm.faces.new(vf)
        self.bm.faces.new(list(reversed(vb)))
        for i in range(n):
            j = (i + 1) % n
            self.bm.faces.new((vf[i], vb[i], vb[j], vf[j]))

    def line_taper(self, p0, p1, r0, r1, segs=6):
        v0, v1 = Vector(p0), Vector(p1)
        dv = v1 - v0
        if dv.length < 1e-4:
            return
        rot = dv.to_track_quat('Z', 'Y').to_matrix().to_4x4()
        bmesh.ops.create_cone(
            self.bm, cap_ends=True, cap_tris=False, segments=segs,
            radius1=r0, radius2=r1, depth=dv.length,
            matrix=Matrix.Translation((v0 + v1) * 0.5) @ rot,
        )

    def organic_pad(self, cx, cy, cz, rx, ry, rz, rng, sub=1):
        ret = bmesh.ops.create_icosphere(self.bm, subdivisions=sub, radius=1.0)
        ph1 = rng.uniform(0.0, 6.28)
        ph2 = rng.uniform(0.0, 6.28)
        for v in ret["verts"]:
            ang = math.atan2(v.co.y, v.co.x)
            n = 1.0 + 0.22 * math.sin(ang * 3.0 + ph1) + 0.14 * math.cos(ang * 5.0 + ph2) + rng.uniform(-0.06, 0.06)
            v.co.x = cx + v.co.x * rx * n
            v.co.y = cy + v.co.y * ry * n
            zf = 0.56 if v.co.z < 0 else 1.18
            v.co.z = max(-0.35, cz + v.co.z * rz * zf)


b_pave   = EnvBatch("院落_青砖墁地基底",         COL_ENV, MAT_PAVE, uv_scale=0.14)
b_road   = EnvBatch("院落_中轴青石御道与甬路",   COL_ENV, MAT_ROAD, uv_scale=0.22)
b_stone  = EnvBatch("院落_配殿宫门石台基与墙基", COL_ENV, MAT_MARBLE, uv_scale=0.28)
b_rwall  = EnvBatch("院落_三面朱红宫墙",         COL_ENV, MAT_RED_WALL, uv_scale=0.22)
b_brick  = EnvBatch("院落_配殿宫门磨砖山墙",     COL_ENV, MAT_BRICK, uv_scale=0.45)
b_col    = EnvBatch("院落_配殿与宫门朱红柱",     COL_ENV, MAT_CRIMSON, smooth=True, uv_scale=0.55)
b_beam   = EnvBatch("院落_配殿与宫门青绿额枋",   COL_ENV, MAT_DG_G, uv_scale=0.4)
b_hexi   = EnvBatch("院落_配殿宫门和玺彩画",     COL_ENV, MAT_HEXI)
b_blue   = EnvBatch("院落_配殿与宫门石青斗栱带", COL_ENV, MAT_DG_B, uv_scale=0.4)
b_rafter = EnvBatch("院落_配殿宫门青绿檐椽",     COL_ENV, MAT_RAFTER, uv_scale=0.4)
b_door   = EnvBatch("院落_配殿与宫门枣红隔扇",   COL_ENV, MAT_JUJUBE, uv_scale=0.5)
b_paper  = EnvBatch("院落_配殿糊窗素纸",         COL_ENV, MAT_PAPER, uv_scale=0.5)
b_gold   = EnvBatch("院落_宫门贴金门钉与匾框",   COL_ENV, MAT_GOLD, uv_scale=0.5)
b_plaque = EnvBatch("院落_出入贤良门匾面",       COL_ENV, MAT_PLAQUE_CRXL)
b_tile   = EnvBatch("院落_配殿宫门墙帽青灰瓦",   COL_ENV, MAT_TILE, uv_scale=0.28)
b_ridge  = EnvBatch("院落_配殿与宫门屋脊",       COL_ENV, MAT_RIDGE, uv_scale=0.35)
b_bark   = EnvBatch("院落_古松苍劲树干",         COL_ENV, MAT_BARK, smooth=True, uv_scale=0.65)
b_pine   = EnvBatch("院落_古松云片松针冠",       COL_ENV, MAT_PINE, smooth=True, skip_auto_uv=True)
b_soil   = EnvBatch("院落_树池深土",             COL_ENV, MAT_SOIL, uv_scale=0.5)

# ==============================================================================
# 1. BOUNDED DIORAMA COURTYARD PAVING PLINTH (72 m x 74 m)
# ==============================================================================
CX0, CX1 = -36.0, 36.0
CY0, CY1 = -56.0, 17.5
b_pave.box(CX0, CX1, CY0, CY1, -0.52, -0.01)
b_stone.box(CX0 - 0.45, CX1 + 0.45, CY0 - 0.45, CY0, -0.55, 0.05)
b_stone.box(CX0 - 0.45, CX1 + 0.45, CY1, CY1 + 0.45, -0.55, 0.05)
b_stone.box(CX0 - 0.45, CX0, CY0, CY1, -0.55, 0.05)
b_stone.box(CX1, CX1 + 0.45, CY0, CY1, -0.55, 0.05)

# Central cut-stone ceremonial road (中轴青石御道) & side walks
b_road.box(-3.2, 3.2, CY0, -21.2, -0.01, 0.035)
b_road.box(-9.0, -6.2, -29.0, -21.2, -0.01, 0.03)
b_road.box(6.2, 9.0, -29.0, -21.2, -0.01, 0.03)
b_road.box(-22.0, 22.0, -30.0, -26.8, -0.01, 0.03)


def add_env_dougong_x(xc, yc, z_base, facing_y=-1.0):
    sy = facing_y
    b_blue.box(xc - 0.11, xc + 0.11, yc - 0.11, yc + 0.11, z_base, z_base + 0.12)
    b_beam.box(xc - 0.28, xc + 0.28, yc - 0.05, yc + 0.05, z_base + 0.12, z_base + 0.24)
    b_beam.box(xc - 0.05, xc + 0.05, yc + sy * 0.34, yc - sy * 0.16, z_base + 0.14, z_base + 0.26)
    b_blue.box(xc - 0.38, xc + 0.38, yc + sy * 0.22 - 0.05, yc + sy * 0.22 + 0.05, z_base + 0.24, z_base + 0.36)
    b_gold.box(xc - 0.04, xc + 0.04, yc + sy * 0.40, yc + sy * 0.30, z_base + 0.20, z_base + 0.30)


def add_env_dougong_y(xc, yc, z_base, facing_x=1.0):
    sx = facing_x
    b_blue.box(xc - 0.11, xc + 0.11, yc - 0.11, yc + 0.11, z_base, z_base + 0.12)
    b_beam.box(xc - 0.05, xc + 0.05, yc - 0.28, yc + 0.28, z_base + 0.12, z_base + 0.24)
    b_beam.box(xc + sx * 0.34, xc - sx * 0.16, yc - 0.05, yc + 0.05, z_base + 0.14, z_base + 0.26)
    b_blue.box(xc + sx * 0.22 - 0.05, xc + sx * 0.22 + 0.05, yc - 0.38, yc + 0.38, z_base + 0.24, z_base + 0.36)
    b_gold.box(xc + sx * 0.40, xc + sx * 0.30, yc - 0.04, yc + 0.04, z_base + 0.20, z_base + 0.30)


# ==============================================================================
# 2. EAST & WEST 5-BAY SIDE HALLS (东西配殿 · 卷棚硬山 + 和玺彩画 + 斗栱 + 墀头 + 悬鱼)
# ==============================================================================
def build_side_hall(xc, face_sgn):
    yc = -28.4
    ph = 0.86
    ch = 3.90
    pw = 10.4
    pl = 21.8
    # Stepped Sumeru marble platform + drip lip
    b_stone.box(xc - pw * 0.5, xc + pw * 0.5, yc - pl * 0.5, yc + pl * 0.5, 0.0, ph * 0.42)
    b_stone.box(xc - pw * 0.5 + 0.10, xc + pw * 0.5 - 0.10, yc - pl * 0.5 + 0.10, yc + pl * 0.5 - 0.10, ph * 0.42, ph * 0.72)
    b_stone.box(xc - pw * 0.5 + 0.03, xc + pw * 0.5 - 0.03, yc - pl * 0.5 + 0.03, yc + pl * 0.5 - 0.03, ph * 0.72, ph)
    # Front steps + sloped marble cheek curbs (垂带)
    sx = xc + face_sgn * (pw * 0.5)
    for k in range(4):
        b_stone.box(sx + face_sgn * (k * 0.36), sx + face_sgn * ((k + 1) * 0.36), yc - 2.3, yc + 2.3, 0.0, ph * (1.0 - k / 4.0))
    for cy_s in (yc - 2.48, yc + 2.48):
        p_a = (sx, ph + 0.08)
        p_b = (sx + face_sgn * 1.48, ph * 0.28)
        b_stone.quad_prism_y(
            [(sx, 0.0), p_a, p_b, (sx + face_sgn * 1.48, 0.0)],
            cy_s - 0.18, cy_s + 0.18,
        )

    # Columns
    bys = [yc + dy for dy in (-9.2, -5.6, -2.0, 2.0, 5.6, 9.2)]
    xf = xc + face_sgn * 4.05
    xi = xc + face_sgn * 2.45
    xb = xc - face_sgn * 4.05
    for by in bys:
        b_stone.box(xf - 0.28, xf + 0.28, by - 0.28, by + 0.28, ph, ph + 0.12)
        b_col.cyl(xf, by, ph + 0.10, ph + ch, 0.19, 0.17, segs=12)
        b_col.cyl(xb, by, ph, ph + ch, 0.19, 0.17, segs=12)
        add_env_dougong_y(xf, by, ph + ch - 0.02, facing_x=face_sgn)
    for k in range(5):
        ym = 0.5 * (bys[k] + bys[k + 1])
        add_env_dougong_y(xf, ym, ph + ch - 0.02, facing_x=face_sgn)

    # Brick rear & gable walls + protruding 墀头 pilasters
    b_brick.box(min(xi, xb), max(xi, xb), bys[0] - 0.22, bys[0] + 0.22, ph, ph + ch + 0.15)
    b_brick.box(min(xi, xb), max(xi, xb), bys[-1] - 0.22, bys[-1] + 0.22, ph, ph + ch + 0.15)
    b_brick.box(xb - 0.22, xb + 0.22, bys[0], bys[-1], ph, ph + ch + 0.15)
    for gy in (bys[0] - 0.24, bys[-1] + 0.24):
        b_brick.box(xf - 0.34, xf + 0.34, gy - 0.18, gy + 0.18, ph, ph + ch + 0.18)
        b_stone.box(xf - 0.38, xf + 0.38, gy - 0.22, gy + 0.22, ph, ph + 0.52)

    # Front inner wall: center bay lattice doors, flanking bays sill + lattice windows
    for k in range(5):
        ya, yb = bys[k] + 0.18, bys[k + 1] - 0.18
        is_c = (k == 2)
        zb = ph if is_c else (ph + 1.05)
        if not is_c:
            b_brick.box(xi - 0.18, xi + 0.18, ya, yb, ph, zb)
        b_door.box(xi - 0.12, xi + 0.12, ya, yb, ph + ch - 0.45, ph + ch + 0.15)
        b_paper.box(xi - face_sgn * 0.02, xi - face_sgn * 0.04, ya + 0.08, yb - 0.08, zb + 0.08, ph + ch - 0.48)
        for m in range(5):
            ym = ya + (yb - ya) * (m / 4.0)
            b_door.box(xi - 0.08, xi + 0.08, ym - 0.04, ym + 0.04, zb, ph + ch - 0.45)
        b_door.box(xi - 0.08, xi + 0.08, ya, yb, ph + ch - 0.95, ph + ch - 0.86)
        b_door.box(xi - 0.08, xi + 0.08, ya, yb, zb, zb + 0.08)

    # UV-mapped Hexi painted architrave + lower green beam + eave rafters
    b_beam.box(xf - 0.18, xf + 0.18, bys[0] - 0.2, bys[-1] + 0.2, ph + ch - 0.46, ph + ch)
    x_hf = xf + face_sgn * 0.195
    for k in range(5):
        ya, yb = bys[k] + 0.08, bys[k + 1] - 0.08
        if face_sgn > 0:
            b_hexi.uv_quad((x_hf, ya, ph + ch - 0.44), (x_hf, yb, ph + ch - 0.44), (x_hf, yb, ph + ch - 0.02), (x_hf, ya, ph + ch - 0.02))
        else:
            b_hexi.uv_quad((x_hf, yb, ph + ch - 0.44), (x_hf, ya, ph + ch - 0.44), (x_hf, ya, ph + ch - 0.02), (x_hf, yb, ph + ch - 0.02))
    b_blue.box(xf - 0.34, xf + 0.34, bys[0] - 0.3, bys[-1] + 0.3, ph + ch, ph + ch + 0.38)
    for ry_idx in range(-28, 29):
        ry = yc + ry_idx * 0.34
        b_rafter.box(xf, xf + face_sgn * 1.18, ry - 0.04, ry + 0.04, ph + ch + 0.24, ph + ch + 0.34)

    # Roll-top gray-tile roof with ridge ribs, overhanging 博风板 & 悬鱼 pendants
    ze = ph + ch + 0.32
    hr = 5.45
    rise = 2.60
    pts = []
    for k in range(13):
        u = -1.0 + 2.0 * (k / 12.0)
        pts.append((xc + u * hr, ze + rise * (math.cos(u * math.pi * 0.5) ** 1.35)))
    pts.append((xc + hr, ze - 0.18))
    pts.append((xc - hr, ze - 0.18))
    b_tile.quad_prism_y(pts, yc - 9.42, yc + 9.42)
    # Every 4th ridge rib kept lightly for silhouette; cylindrical barrel ribs carried by PBR normal map!
    for iy in (-18, -12, -6, 0, 6, 12, 18):
        ry = yc + iy * 0.50
        b_ridge.quad_prism_y(
            [(px, pz + 0.036) for (px, pz) in pts[:13]] + [(xc + hr, ze - 0.06), (xc - hr, ze - 0.06)],
            ry - 0.025, ry + 0.025,
        )
    for gy_s, gy in [(-1, yc - 9.52), (1, yc + 9.52)]:
        b_brick.quad_prism_y(pts, gy - 0.24, gy + 0.24)
        b_ridge.quad_prism_y(
            [(px, pz + 0.085) for (px, pz) in pts[:13]] + [(xc + hr, ze - 0.04), (xc - hr, ze - 0.04)],
            gy - 0.26, gy + 0.26,
        )
        # Overhanging 博风板 bargeboard & central 悬鱼 pendant
        b_door.quad_prism_y(
            [(px, pz + 0.04) for (px, pz) in pts[:13]] + [(px, pz - 0.22) for (px, pz) in reversed(pts[:13])],
            gy + gy_s * 0.68, gy + gy_s * 0.80,
        )
        b_gold.box(xc - 0.14, xc + 0.14, gy + gy_s * 0.70, gy + gy_s * 0.84, ze + rise - 0.72, ze + rise - 0.12)


build_side_hall(-27.2, +1.0)
build_side_hall(+27.2, -1.0)

# ==============================================================================
# 3. SOUTHERN IMPERIAL GATE: 「出入贤良门」 (5 bays, gilded studs, plaque 「門良賢入出」)
# ==============================================================================
GY = -46.8
g_ph = 0.94
g_ch = 4.35
b_stone.box(-12.8, 12.8, GY - 5.2, GY + 5.2, 0.0, g_ph * 0.45)
b_stone.box(-12.7, 12.7, GY - 5.1, GY + 5.1, g_ph * 0.45, g_ph)
for sgn in (-1.0, 1.0):
    for cx, sw in [(-4.4, 1.45), (0.0, 2.05), (4.4, 1.45)]:
        for k in range(4):
            b_stone.box(cx - sw, cx + sw, GY + sgn * (5.2 + k * 0.36), GY + sgn * (5.2 + (k + 1) * 0.36), 0.0, g_ph * (1.0 - k / 4.0))
        for cx_s in (cx - sw - 0.16, cx + sw + 0.16):
            b_stone.quad_prism_x(
                [(GY + sgn * 5.2, 0.0), (GY + sgn * 5.2, g_ph + 0.08), (GY + sgn * 6.66, g_ph * 0.28), (GY + sgn * 6.66, 0.0)],
                cx_s - 0.16, cx_s + 0.16,
            )

g_xs = [-10.6, -6.5, -2.3, 2.3, 6.5, 10.6]
for gx in g_xs:
    for dy in (-3.8, -1.2, 1.2, 3.8):
        b_stone.box(gx - 0.28, gx + 0.28, GY + dy - 0.28, GY + dy + 0.28, g_ph, g_ph + 0.12)
        b_col.cyl(gx, GY + dy, g_ph + 0.10, g_ph + g_ch, 0.21, 0.19, segs=12)
    add_env_dougong_x(gx, GY - 3.8, g_ph + g_ch - 0.02, facing_y=-1.0)
    add_env_dougong_x(gx, GY + 3.8, g_ph + g_ch - 0.02, facing_y=+1.0)
for k in range(5):
    gm = 0.5 * (g_xs[k] + g_xs[k + 1])
    add_env_dougong_x(gm, GY - 3.8, g_ph + g_ch - 0.02, facing_y=-1.0)
    add_env_dougong_x(gm, GY + 3.8, g_ph + g_ch - 0.02, facing_y=+1.0)

# End masonry bays + 3 central imperial crimson palace doorways with 3D gilded door studs (门钉 5x7) & ring knockers
b_rwall.box(-10.6, -6.5, GY - 1.4, GY + 1.4, g_ph, g_ph + g_ch)
b_rwall.box(6.5, 10.6, GY - 1.4, GY + 1.4, g_ph, g_ph + g_ch)
b_rwall.box(-10.8, -10.4, GY - 3.8, GY + 3.8, g_ph, g_ph + g_ch)
b_rwall.box(10.4, 10.8, GY - 3.8, GY + 3.8, g_ph, g_ph + g_ch)
for dx0, dx1 in [(-6.2, -2.6), (-2.0, 2.0), (2.6, 6.2)]:
    # Carved stone door pillows (门枕石)
    for px_d in (dx0 + 0.22, dx1 - 0.22):
        b_stone.box(px_d - 0.18, px_d + 0.18, GY - 0.62, GY + 0.62, g_ph, g_ph + 0.48)
    b_door.box(dx0, dx1, GY - 0.13, GY + 0.13, g_ph, g_ph + g_ch - 0.65)
    # Recessed door lintel & jambs
    b_col.box(dx0 - 0.12, dx1 + 0.12, GY - 0.18, GY + 0.18, g_ph + g_ch - 0.68, g_ph + g_ch - 0.46)
    # Two leaves per doorway, 5x7 gilded studs on south outer face + ring knockers
    dm = 0.5 * (dx0 + dx1)
    for lx0, lx1 in [(dx0 + 0.14, dm - 0.08), (dm + 0.08, dx1 - 0.14)]:
        for r_i in range(7):
            zs = g_ph + 0.85 + r_i * 0.36
            for c_i in range(5):
                xs = lx0 + 0.18 + (lx1 - lx0 - 0.36) * (c_i / 4.0)
                b_gold.box(xs - 0.038, xs + 0.038, GY - 0.18, GY - 0.12, zs - 0.038, zs + 0.038)
        # Gilded ring knocker (铺首衔环)
        kc = 0.5 * (lx0 + lx1)
        b_gold.box(kc - 0.10, kc + 0.10, GY - 0.19, GY + 0.19, g_ph + 1.56, g_ph + 1.76)

# UV-mapped Hexi painted architraves & eave rafters on South & North gate facades
b_beam.box(-10.8, 10.8, GY - 4.0, GY + 4.0, g_ph + g_ch - 0.48, g_ph + g_ch)
for sgn, yf in [(-1.0, GY - 4.015), (1.0, GY + 4.015)]:
    for k in range(5):
        xa, xb = g_xs[k] + 0.06, g_xs[k + 1] - 0.06
        if sgn < 0:
            b_hexi.uv_quad((xa, yf, g_ph + g_ch - 0.46), (xb, yf, g_ph + g_ch - 0.46), (xb, yf, g_ph + g_ch - 0.02), (xa, yf, g_ph + g_ch - 0.02))
        else:
            b_hexi.uv_quad((xb, yf, g_ph + g_ch - 0.46), (xa, yf, g_ph + g_ch - 0.46), (xa, yf, g_ph + g_ch - 0.02), (xb, yf, g_ph + g_ch - 0.02))
b_blue.box(-11.1, 11.1, GY - 4.25, GY + 4.25, g_ph + g_ch, g_ph + g_ch + 0.46)
for ix in range(-32, 33):
    rx = ix * 0.34
    b_rafter.box(rx - 0.04, rx + 0.04, GY - 5.35, GY - 3.8, g_ph + g_ch + 0.28, g_ph + g_ch + 0.38)
    b_rafter.box(rx - 0.04, rx + 0.04, GY + 3.8, GY + 5.35, g_ph + g_ch + 0.28, g_ph + g_ch + 0.38)

# Imperial Plaque「門良賢入出」mounted cleanly on the South center gate eave
pw_g, ph_g = 3.10, 1.14
yp = GY - 4.34
zp_bot = g_ph + g_ch - 0.48
zp_top = zp_bot + ph_g
b_gold.box(-pw_g * 0.5 - 0.11, pw_g * 0.5 + 0.11, yp - 0.01, yp + 0.09, zp_bot - 0.09, zp_top + 0.09)
b_plaque.uv_quad(
    (-pw_g * 0.5, yp - 0.032, zp_bot),
    (pw_g * 0.5, yp - 0.032, zp_bot),
    (pw_g * 0.5, yp - 0.032, zp_top),
    (-pw_g * 0.5, yp - 0.032, zp_top),
)

# Gate pitched gray-tile roof (cylindrical barrel tiles carried by PBR normal map!)
gz0 = g_ph + g_ch + 0.36
gh = 5.65
gr = 3.20
gpts = [(GY + (-1.0 + 2.0 * k / 12.0) * gh, gz0 + gr * (1.0 - abs(-1.0 + 2.0 * k / 12.0) ** 1.25)) for k in range(13)]
gpts.append((GY + gh, gz0 - 0.18))
gpts.append((GY - gh, gz0 - 0.18))
b_tile.quad_prism_x(gpts, -12.15, 12.15)
for ix in (-20, -14, -8, -2, 2, 8, 14, 20):
    rx = ix * 0.54
    b_ridge.quad_prism_x(
        [(py, pz + 0.036) for (py, pz) in gpts[:13]] + [(GY + gh, gz0 - 0.06), (GY - gh, gz0 - 0.06)],
        rx - 0.025, rx + 0.025,
    )
b_ridge.box(-11.8, 11.8, GY - 0.22, GY + 0.22, gz0 + gr - 0.06, gz0 + gr + 0.40)
for sx in (-1.0, 1.0):
    b_ridge.box(sx * 11.4 - 0.24, sx * 11.4 + 0.24, GY - 0.20, GY + 0.20, gz0 + gr + 0.25, gz0 + gr + 0.98)
    b_ridge.quad_prism_x(
        [(py, pz + 0.05) for (py, pz) in gpts[:13]] + [(GY + gh, gz0 - 0.06), (GY - gh, gz0 - 0.06)],
        sx * 12.15, sx * 12.40,
    )
    b_door.quad_prism_x(
        [(py, pz + 0.04) for (py, pz) in gpts[:13]] + [(py, pz - 0.24) for (py, pz) in reversed(gpts[:13])],
        sx * 12.30, sx * 12.44,
    )

# ==============================================================================
# 4. FOUR-SIDED IMPERIAL CRIMSON COURTYARD WALLS (朱红粉墙 PBR + 汉白玉碱座 + 灰瓦墙帽)
# ==============================================================================
WH = 3.65


def add_cwall_x(x0, x1, yc):
    b_stone.box(x0, x1, yc - 0.40, yc + 0.40, 0.0, 0.56)
    b_stone.box(x0, x1, yc - 0.44, yc + 0.44, 0.56, 0.66)
    b_rwall.box(x0, x1, yc - 0.30, yc + 0.30, 0.66, WH)
    b_tile.quad_prism_x([(yc - 0.60, WH), (yc + 0.60, WH), (yc + 0.12, WH + 0.54), (yc - 0.12, WH + 0.54)], x0 - 0.12, x1 + 0.12)
    b_ridge.box(x0 - 0.14, x1 + 0.14, yc - 0.15, yc + 0.15, WH + 0.48, WH + 0.66)


def add_cwall_y(xc, y0, y1):
    b_stone.box(xc - 0.40, xc + 0.40, y0, y1, 0.0, 0.56)
    b_stone.box(xc - 0.44, xc + 0.44, y0, y1, 0.56, 0.66)
    b_rwall.box(xc - 0.30, xc + 0.30, y0, y1, 0.66, WH)
    b_tile.quad_prism_y([(xc - 0.60, WH), (xc + 0.60, WH), (xc + 0.12, WH + 0.54), (xc - 0.12, WH + 0.54)], y0 - 0.12, y1 + 0.12)
    b_ridge.box(xc - 0.15, xc + 0.15, y0 - 0.14, y1 + 0.14, WH + 0.48, WH + 0.66)


add_cwall_x(-33.0, -12.6, GY)
add_cwall_x(12.6, 33.0, GY)
add_cwall_y(-33.0, GY, 15.6)
add_cwall_y(33.0, GY, 15.6)
add_cwall_x(-33.0, -4.8, 15.6)
add_cwall_x(4.8, 33.0, 15.6)

# Rear central stone-framed gateway leading toward 寿山口 / 后湖
b_stone.box(-5.2, 5.2, 14.9, 16.3, 0.0, 0.64)
b_rwall.box(-5.0, -2.4, 15.1, 16.1, 0.64, WH + 0.38)
b_rwall.box(2.4, 5.0, 15.1, 16.1, 0.64, WH + 0.38)
b_stone.box(-2.55, -2.30, 15.05, 16.15, 0.64, WH + 0.35)
b_stone.box(2.30, 2.55, 15.05, 16.15, 0.64, WH + 0.35)
b_door.box(-2.32, 2.32, 15.48, 15.72, 0.64, WH - 0.08)
b_tile.quad_prism_x([(14.8, WH + 0.38), (16.4, WH + 0.38), (15.75, WH + 1.28), (15.45, WH + 1.28)], -5.5, 5.5)
b_ridge.box(-5.5, 5.5, 15.45, 15.75, WH + 1.22, WH + 1.40)

# ==============================================================================
# 5. EIGHT SCULPTED ANCIENT BEIJING PINES + OCTAGONAL MARBLE PLANTERS (八角树池)
# ==============================================================================
rng = random.Random(172505)


def add_octagonal_planter(x, y):
    # Outer white-marble octagonal rim + beveled coping + recessed soil bed
    b_stone.cyl(x, y, 0.0, 0.44, 1.72, 1.66, segs=8)
    b_stone.cyl(x, y, 0.42, 0.50, 1.78, 1.74, segs=8)
    b_soil.cyl(x, y, 0.02, 0.48, 1.38, 1.38, segs=8)


def add_pine_bough_card(cx, cy, cz, size, yaw, pitch, roll):
    """Emit one angled RGBA pine-needle spray card with full 0..1 UV mapping."""
    hs = size * 0.5
    local = [
        Vector((-hs, -hs, 0.0)),
        Vector(( hs, -hs, 0.0)),
        Vector(( hs,  hs, 0.0)),
        Vector((-hs,  hs, 0.0)),
    ]
    mat = Matrix.Rotation(yaw, 3, 'Z') @ Matrix.Rotation(pitch, 3, 'X') @ Matrix.Rotation(roll, 3, 'Y')
    c = Vector((cx, cy, cz))
    pts = [c + mat @ p for p in local]
    b_pine.uv_quad(pts[0], pts[1], pts[2], pts[3], 0.0, 1.0, 0.0, 1.0)


def add_pine_bough_cluster(cx, cy, cz, rx, ry, rz, rng, count=14):
    """Build a feathery layered cluster of radiating pine-needle cards (replaces solid icospheres)."""
    for i in range(count):
        ang = (i / float(count)) * math.pi * 2.0 + rng.uniform(-0.35, 0.35)
        dist = rng.uniform(0.05, 0.72)
        px = cx + math.cos(ang) * rx * dist
        py = cy + math.sin(ang) * ry * dist
        pz = cz + rng.uniform(-rz * 0.45, rz * 0.85)
        size = rng.uniform(1.35, 2.15) * (0.55 + 0.32 * max(rx, ry))
        yaw = rng.uniform(0.0, math.pi * 2.0)
        # Mix mostly gently tilted horizontal layers with some angled volume cards
        pitch = rng.uniform(-0.52, 0.52) if (i % 3 == 0) else rng.uniform(-0.26, 0.26)
        roll = rng.uniform(-0.42, 0.42)
        add_pine_bough_card(px, py, pz, size, yaw, pitch, roll)


def add_sculpted_pine(x, y, sc=1.0, planter=True):
    if planter:
        add_octagonal_planter(x, y)
    # Root flare
    for k in range(5):
        ra = k * (math.pi * 2.0 / 5.0) + rng.uniform(-0.25, 0.25)
        b_bark.line_taper(
            (x + math.cos(ra) * 0.52 * sc, y + math.sin(ra) * 0.52 * sc, 0.16),
            (x, y, 0.95 * sc), 0.14 * sc, 0.26 * sc, segs=5,
        )
    # Multi-segment gnarled curving trunk
    pts = [(x, y, 0.0)]
    cx, cy = x, y
    for i in range(1, 6):
        cx += rng.uniform(-0.34, 0.34) * sc
        cy += rng.uniform(-0.34, 0.34) * sc
        pts.append((cx, cy, i * 1.45 * sc))
    radii = [0.32, 0.27, 0.23, 0.18, 0.13, 0.08]
    for i in range(len(pts) - 1):
        b_bark.line_taper(pts[i], pts[i + 1], radii[i] * sc, radii[i + 1] * sc, segs=7)

    # 6 primary crooked limbs + secondary twigs + feathery RGBA needle spray clusters (~195 cards/tree)
    for k in range(6):
        base_pt = pts[2] if k < 2 else (pts[3] if k < 4 else pts[4])
        ang = k * (math.pi * 2.0 / 6.0) + rng.uniform(-0.35, 0.35)
        reach = rng.uniform(1.85, 2.75) * sc
        mid = (
            base_pt[0] + math.cos(ang) * reach * 0.55,
            base_pt[1] + math.sin(ang) * reach * 0.55,
            base_pt[2] + rng.uniform(-0.22, 0.38) * sc,
        )
        tip = (
            base_pt[0] + math.cos(ang) * reach,
            base_pt[1] + math.sin(ang) * reach,
            mid[2] + rng.uniform(0.18, 0.55) * sc,
        )
        b_bark.line_taper(base_pt, mid, 0.11 * sc, 0.07 * sc, segs=5)
        b_bark.line_taper(mid, tip, 0.07 * sc, 0.035 * sc, segs=5)
        add_pine_bough_cluster(tip[0], tip[1], tip[2] + 0.16 * sc, 1.45 * sc, 1.35 * sc, 0.48 * sc, rng, count=14)
        sa = ang + (1 if k % 2 == 0 else -1) * rng.uniform(0.68, 1.08)
        sr = rng.uniform(0.85, 1.25) * sc
        twig_tip = (mid[0] + math.cos(sa) * sr, mid[1] + math.sin(sa) * sr, mid[2] + rng.uniform(0.26, 0.52) * sc)
        b_bark.line_taper(mid, twig_tip, 0.055 * sc, 0.025 * sc, segs=4)
        add_pine_bough_cluster(twig_tip[0], twig_tip[1], twig_tip[2] + 0.08 * sc, 1.15 * sc, 1.05 * sc, 0.40 * sc, rng, count=11)

    top = pts[-1]
    add_pine_bough_cluster(top[0], top[1], top[2] + 0.25 * sc, 1.85 * sc, 1.65 * sc, 0.55 * sc, rng, count=18)
    add_pine_bough_cluster(top[0] + rng.uniform(-0.32, 0.32) * sc, top[1] + rng.uniform(-0.32, 0.32) * sc, top[2] + 0.68 * sc, 1.28 * sc, 1.15 * sc, 0.46 * sc, rng, count=12)


for px, py, ps, pl in [
    (-16.8, -24.2, 1.04, True),  (16.8, -24.2, 1.02, True),
    (-16.8, -37.2, 1.00, True),  (16.8, -37.2, 1.04, True),
    (-27.2,  11.4, 1.16, False), (27.2,  11.4, 1.14, False),
    (-28.6,   2.8, 1.08, False), (28.6,   2.8, 1.10, False),
]:
    add_sculpted_pine(px, py, ps, pl)

for b in (
    b_pave, b_road, b_stone, b_rwall, b_brick, b_col, b_beam, b_hexi,
    b_blue, b_rafter, b_door, b_paper, b_gold, b_plaque, b_tile, b_ridge,
    b_bark, b_pine, b_soil,
):
    b.finalize()

# ==============================================================================
# 6. CAMERAS, CYCLES VERTEX AO BAKE (COLOR_0) & DIRECT GLB EXPORT
# ==============================================================================
col07 = bpy.data.collections["07 审阅与渲染相机"]


def set_cam(name, loc, target, ctype='PERSP', lens=34.0, ortho_scale=84.0):
    if name in bpy.data.objects:
        bpy.data.objects.remove(bpy.data.objects[name], do_unlink=True)
    cd = bpy.data.cameras.new(name)
    cd.type = ctype
    if ctype == 'PERSP':
        cd.lens = lens
    else:
        cd.ortho_scale = ortho_scale
    cd.clip_end = 1000.0
    co = bpy.data.objects.new(name, cd)
    co.location = Vector(loc)
    co.rotation_euler = (Vector(target) - co.location).to_track_quat('-Z', 'Y').to_euler()
    col07.objects.link(co)
    return co


cam_hero    = set_cam("Cam_Hero_正大光明全院落", (-53.0, -87.0, 31.5), (0.0, -19.0, 4.2), 'PERSP', lens=33.5)
cam_front   = set_cam("Cam_正南立面",            (0.0,   -105.0, 7.5), (0.0,  -15.0, 7.5), 'ORTHO', ortho_scale=78.0)
cam_side    = set_cam("Cam_正东侧面",            (105.0,  -19.5, 7.5), (0.0,  -19.5, 7.5), 'ORTHO', ortho_scale=84.0)
cam_oblique = set_cam("Cam_西南斜俯视",          (-66.0, -82.0, 50.0), (0.0,  -19.5, 4.5), 'ORTHO', ortho_scale=94.0)

export_names = [
    "01 汉白玉须弥座台基与三路踏跺",
    "02 大木柱网与和玺彩画梁枋",
    "03 檐下五踩重昂斗栱与封护檐板",
    "04 三交六椀隔扇门窗与磨砖围墙",
    "05 汉白玉寻杖望柱栏杆",
    "06 十檩卷棚歇山灰瓦大屋顶",
    "07b 正大光明前朝院落环境 · 纳入GLB",
]
export_objs = []
total_tris = 0
for cname in export_names:
    c = bpy.data.collections.get(cname)
    if not c:
        continue
    for o in c.objects:
        if o.type == 'MESH':
            export_objs.append(o)
            total_tris += sum(len(p.vertices) - 2 for p in o.data.polygons)

# Fast deterministic hemisphere ray-cast Vertex AO -> single POINT COLOR_0 attribute!
# Wired directly into Principled BSDF Base Color via MULTIPLY so glTF exports real AO with zero warnings.
col09 = bpy.data.collections["09 庭院与远景环境 · 渲染用"]
for o in col09.objects:
    o.hide_viewport = True
    o.hide_render = True
col09.hide_viewport = True
col09.hide_render = True

deps = bpy.context.evaluated_depsgraph_get()
# 10 cosine-weighted hemisphere directions (local +Z up)
hemi_dirs = [
    Vector((0.0, 0.0, 1.0)),
    Vector((0.55, 0.0, 0.84)).normalized(),
    Vector((-0.55, 0.0, 0.84)).normalized(),
    Vector((0.0, 0.55, 0.84)).normalized(),
    Vector((0.0, -0.55, 0.84)).normalized(),
    Vector((0.58, 0.58, 0.57)).normalized(),
    Vector((-0.58, 0.58, 0.57)).normalized(),
    Vector((0.58, -0.58, 0.57)).normalized(),
    Vector((-0.58, -0.58, 0.57)).normalized(),
    Vector((0.35, -0.78, 0.51)).normalized(),
]
AO_DIST = 2.8
ao_min_seen, ao_max_seen, ao_sum, ao_cnt = 1.0, 0.0, 0.0, 0
print(f"Computing BVH ray-cast Vertex AO (distance={AO_DIST}m) onto {len(export_objs)} meshes...")
for o in export_objs:
    me = o.data
    while len(me.color_attributes) > 0:
        me.color_attributes.remove(me.color_attributes[0])
    ca = me.color_attributes.new(name="Color", type='BYTE_COLOR', domain='POINT')
    me.color_attributes.active = ca
    me.color_attributes.active_color = ca
    me.color_attributes.render_color_index = 0
    mw = o.matrix_world
    mn = mw.to_3x3().inverted_safe().transposed()
    is_plaque = "匾面" in o.name or "丹陛" in o.name
    for vi, v in enumerate(me.vertices):
        if is_plaque:
            ca.data[vi].color = (1.0, 1.0, 1.0, 1.0)
            continue
        p = mw @ v.co
        n = (mn @ v.normal).normalized()
        if n.length_squared < 0.01:
            n = Vector((0.0, 0.0, 1.0))
        q = Vector((0.0, 0.0, 1.0)).rotation_difference(n)
        origin = p + n * 0.06
        hits = 0
        for hd in hemi_dirs:
            wd = q @ hd
            hit, loc, hn, idx, ho, hm = scene.ray_cast(deps, origin, wd, distance=AO_DIST)
            if hit:
                hits += 1
        occ = 1.0 - (hits / len(hemi_dirs))
        ao_val = 0.48 + 0.52 * occ
        ca.data[vi].color = (ao_val, ao_val, ao_val, 1.0)
        ao_min_seen = min(ao_min_seen, ao_val)
        ao_max_seen = max(ao_max_seen, ao_val)
        ao_sum += ao_val
        ao_cnt += 1
print(f"Vertex AO complete! verts={ao_cnt:,} min={ao_min_seen:.3f} max={ao_max_seen:.3f} avg={ao_sum/max(1,ao_cnt):.3f}")

# Multiply single Color attribute ONLY into textured materials' Base Color (solid-color materials
# keep their exact rich baseColorFactor, because Blender glTF drops Mix.default_value when unlinked!).
wired_mats = set()
for o in export_objs:
    for mat in o.data.materials:
        if mat is None or mat.name in wired_mats or not mat.use_nodes:
            continue
        if "匾额" in mat.name or "丹陛" in mat.name or "松冠" in mat.name:
            continue
        nt = mat.node_tree
        bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if not bsdf:
            continue
        bc_in = bsdf.inputs["Base Color"]
        if not bc_in.is_linked:
            continue
        wired_mats.add(mat.name)
        vcol = nt.nodes.new("ShaderNodeVertexColor")
        vcol.layer_name = "Color"
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = 'RGBA'
        mix.blend_type = 'MULTIPLY'
        mix.inputs["Factor"].default_value = 0.88
        src_sock = bc_in.links[0].from_socket
        nt.links.remove(bc_in.links[0])
        nt.links.new(src_sock, mix.inputs[6])
        nt.links.new(vcol.outputs["Color"], mix.inputs[7])
        nt.links.new(mix.outputs[2], bc_in)

# Convert opaque textures to temporary JPEGs so export_image_format='AUTO' packs
# 29 compact JPEGs + 1 RGBA PNG (pine_bough_rgba.png) with zero WebP extensions!
glb_q = int(os.environ.get("ZDGM_JPEG_QUALITY", "82"))
glb_out = os.environ.get("ZDGM_GLB_OUT", os.path.join(REPO_ROOT, "public", "models", "zhengdaguangming.glb"))
jpg_tmp = os.environ.get("ZDGM_JPG_PACK", "/tmp/zdgm_jpg_pack")
used_images = set()
for o in export_objs:
    for mat in o.data.materials:
        if mat and mat.use_nodes:
            for nd in mat.node_tree.nodes:
                if nd.type == 'TEX_IMAGE' and nd.image:
                    used_images.add(nd.image)
for img in used_images:
    src = bpy.path.abspath(img.filepath)
    if not os.path.exists(src):
        continue
    if "pine_bough_rgba" in os.path.basename(src):
        # Keep true RGBA PNG for ALPHA_MASK pine sprays!
        continue
    base = os.path.splitext(os.path.basename(src))[0]
    jp = os.path.join(jpg_tmp, f"{base}.jpg")
    if os.path.exists(jp):
        img.filepath = jp
        img.reload()

bpy.ops.object.select_all(action='DESELECT')
for o in export_objs:
    o.select_set(True)
bpy.ops.export_scene.gltf(
    filepath=glb_out,
    export_format='GLB',
    use_selection=True,
    export_yup=True,
    export_apply=True,
    export_draco_mesh_compression_enable=False,
    export_materials='EXPORT',
    export_vertex_color='ACTIVE',
    export_all_vertex_colors=False,
    export_attributes=False,
    export_image_format='AUTO',
    export_image_quality=glb_q,
)
# Ensure foliage cutout material exports native glTF alphaMode=MASK (alphaCutoff=0.42)
# even on Blender 5.x where legacy material.blend_method was removed.
import json as _json, struct as _struct
with open(glb_out, "rb") as _f:
    _raw = _f.read()
_magic, _ver, _tot = _struct.unpack_from("<III", _raw, 0)
_jlen, _jtype = _struct.unpack_from("<II", _raw, 12)
_gltf = _json.loads(_raw[20:20 + _jlen].decode("utf-8"))
_patched = False
for _m in _gltf.get("materials", []):
    if "松冠" in _m.get("name", ""):
        _m["alphaMode"] = "MASK"
        _m["alphaCutoff"] = 0.42
        _m["doubleSided"] = True
        _patched = True
if _patched:
    _jb = _json.dumps(_gltf, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    _pad = (-len(_jb)) % 4
    _jb += b" " * _pad
    _tail = _raw[20 + _jlen:]
    _hdr = _struct.pack("<IIIII", _magic, _ver, 20 + len(_jb) + len(_tail), len(_jb), _jtype)
    with open(glb_out, "wb") as _f:
        _f.write(_hdr + _jb + _tail)
    print("Patched GLB material alphaMode=MASK (alphaCutoff=0.42) for 庭院墨绿松冠")

print(f"Exported v0.6 GLB: {glb_out} | Size: {os.path.getsize(glb_out)/(1024*1024):.2f} MB | Triangles: {total_tris:,}")

# ==============================================================================
# 7. RENDER 4 CYCLES VIEWS & CONVERT TO WEBP (skip if ZDGM_SKIP_RENDER=1)
# ==============================================================================
if os.environ.get("ZDGM_SKIP_RENDER") != "1":
    raw_dir = os.environ.get("ZDGM_V04_RAW", "/tmp/zdgm_v05_raw")
    os.makedirs(raw_dir, exist_ok=True)
    webp_dir = os.path.join(REPO_ROOT, "public", "images", "3d")
    scene.render.image_settings.file_format = 'PNG'

    MAT_HERO_GROUND = bpy.data.materials.new("_Hero_Ground")
    MAT_HERO_GROUND.use_nodes = True
    MAT_HERO_GROUND.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.105, 0.118, 0.072, 1.0)
    MAT_HERO_GROUND.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.95
    MAT_HERO_HILL = bpy.data.materials.new("_Hero_Hill")
    MAT_HERO_HILL.use_nodes = True
    MAT_HERO_HILL.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.082, 0.105, 0.082, 1.0)
    MAT_HERO_HILL.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.94

    for o in col09.objects:
        if "广场墁地" in o.name or "中轴御道" in o.name:
            o.location.z = -0.38
            if o.type == 'MESH':
                o.data.materials.clear()
                o.data.materials.append(MAT_HERO_GROUND)
        elif o.type == 'MESH':
            o.data.materials.clear()
            o.data.materials.append(MAT_HERO_HILL)

    if scene.world and scene.world.node_tree:
        for nd in scene.world.node_tree.nodes:
            if nd.type == 'TEX_SKY':
                nd.sun_elevation = math.radians(16.5)
                if hasattr(nd, "aerosol_density"):
                    nd.aerosol_density = 2.40
                if hasattr(nd, "air_density"):
                    nd.air_density = 1.60
                nd.ozone_density = 1.5

    def set_vis(col, v):
        col.hide_viewport = not v
        col.hide_render = not v
        for o in col.objects:
            o.hide_viewport = not v
            o.hide_render = not v

    set_vis(col09, True)
    scene.render.film_transparent = False
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.resolution_x = 2940
    scene.render.resolution_y = 1912
    scene.view_settings.exposure = -2.55
    scene.cycles.samples = 64
    scene.camera = cam_hero
    hero_png = os.path.join(raw_dir, "hero.png")
    scene.render.filepath = hero_png
    bpy.ops.render.render(write_still=True)

    set_vis(col09, False)
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1200
    scene.view_settings.exposure = -2.35
    scene.cycles.samples = 48
    view_pngs = {}
    for name, cam in [("front", cam_front), ("side", cam_side), ("oblique", cam_oblique)]:
        scene.camera = cam
        out_png = os.path.join(raw_dir, f"{name}.png")
        scene.render.filepath = out_png
        bpy.ops.render.render(write_still=True)
        view_pngs[name] = out_png

    # Convert PNGs to WebP cleanly (warm ivory #F2EFE9 matte for 3 ortho/oblique views)
    conv_code = f"""
from PIL import Image
Image.open({hero_png!r}).convert('RGB').save({os.path.join(webp_dir, 'zhengdaguangming-hero.webp')!r}, 'WEBP', quality=88, method=6)
for name, png in {view_pngs!r}.items():
    fg = Image.open(png).convert('RGBA')
    bg = Image.new('RGBA', fg.size, (242, 239, 233, 255))
    Image.alpha_composite(bg, fg).convert('RGB').save(f"{webp_dir}/zhengdaguangming-{{name}}.webp", 'WEBP', quality=88, method=6)
print("Converted all 4 WebPs to {webp_dir}")
"""
    subprocess.run(["python3", "-c", conv_code], check=True)
print("ZDGM V05 PHOTOREAL FULL COMPOUND COMPLETE!")
