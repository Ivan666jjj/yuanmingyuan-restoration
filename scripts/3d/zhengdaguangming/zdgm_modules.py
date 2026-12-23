"""
圆明园「正大光明 · 主殿」v0.3 可复用精模构件库（Blender 5.3.0 / bmesh）
All builders accept explicit coordinates & dimensions from zdgm_params.py so any
proportion adjustment on Issue #75 propagates automatically across the whole hall!

Included Qing Imperial Main-Hall Components:
1. Material loader binding all 7 bespoke textures from textures/
2. Batch UV-capable mesh builder (box, cyl, uv_quad, line_rod)
3. 五踩重昂斗栱 (add_dougong_set): 坐斗、翘/昂、厢栱、万栱、升、耍头
4. 三交六椀菱花隔扇门 (add_geshan_bay): 四扇/六扇隔扇、抹头、裙板、绦环板、精细菱花格心与素纸
5. 汉白玉须弥座台基剖面 (add_xumizuo_band): 圭角、下枋、下枭、束腰、上枭、上枋阶梯线脚
6. 汉白玉寻杖望柱栏杆 (add_marble_balustrade): 望柱、云龙柱头、华板、寻杖与净瓶
7. 雍正御书「正大光明」鎏金悬匾 (add_imperial_plaque): 12° 前倾龙边匾额（正贴 plaque_zdgm.png）
8. 汉白玉丹陛御路斜坡 (add_danbi_ramp): 带凹凸浮雕 UV 映射与左右垂带石
"""

import os
import math
import bpy
import bmesh
from mathutils import Vector, Matrix

TEX_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "textures")


def _load_img(fname, colorspace="sRGB"):
    p = os.path.join(TEX_DIR, fname)
    img = bpy.data.images.load(p, check_existing=True)
    img.colorspace_settings.name = colorspace
    return img


def build_zdgm_materials():
    """Create complete glTF-native Qing imperial PBR material suite (UV + Normal + Roughness)."""
    mats = {}

    def tex_mat(
        name,
        img_file,
        rough=0.65,
        metallic=0.0,
        normal_file=None,
        normal_strength=1.0,
        rough_file=None,
        scale=(1.0, 1.0, 1.0),
        alpha_clip=False,
        double_sided=False,
    ):
        m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metallic
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = scale
        nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])

        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = _load_img(img_file, "sRGB")
        tex.extension = 'CLIP' if alpha_clip else 'REPEAT'
        nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])

        if alpha_clip:
            nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
            if hasattr(m, "blend_method"):
                m.blend_method = 'CLIP'
            if hasattr(m, "alpha_threshold"):
                m.alpha_threshold = 0.42
            if hasattr(m, "surface_render_method"):
                m.surface_render_method = 'DITHERED'

        if double_sided:
            m.use_backface_culling = False

        if rough_file and os.path.exists(os.path.join(TEX_DIR, rough_file)):
            rtex = nt.nodes.new("ShaderNodeTexImage")
            rtex.image = _load_img(rough_file, "Non-Color")
            rtex.extension = 'REPEAT'
            nt.links.new(mp.outputs["Vector"], rtex.inputs["Vector"])
            nt.links.new(rtex.outputs["Color"], bsdf.inputs["Roughness"])

        if normal_file and os.path.exists(os.path.join(TEX_DIR, normal_file)):
            ntex = nt.nodes.new("ShaderNodeTexImage")
            ntex.image = _load_img(normal_file, "Non-Color")
            ntex.extension = 'REPEAT'
            nt.links.new(mp.outputs["Vector"], ntex.inputs["Vector"])
            nmap = nt.nodes.new("ShaderNodeNormalMap")
            nmap.space = 'TANGENT'
            nmap.inputs["Strength"].default_value = normal_strength
            nt.links.new(ntex.outputs["Color"], nmap.inputs["Color"])
            nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
        return m

    def solid_mat(name, color, rough=0.55, metallic=0.0, coat=0.0):
        m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        m.use_nodes = True
        bsdf = m.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = (*color, 1.0)
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metallic
        if coat > 0.0 and "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = coat
        return m

    mats["plaque"]      = tex_mat("匾额_正大光明",     "plaque_zdgm.png",     rough=0.34, metallic=0.22)
    mats["plaque_crxl"] = tex_mat("匾额_出入贤良门",   "plaque_crxl.png",     rough=0.34, metallic=0.22)
    mats["hexi"]        = tex_mat("彩画_金龙和玺额枋", "hexi_beam_band.png",  rough=0.46, metallic=0.10)
    mats["danbi"]       = tex_mat("汉白玉_丹陛御路",   "danbi_yulu.png",      rough=0.46, normal_file="danbi_yulu_normal.png", normal_strength=1.45)

    mats["marble"]      = tex_mat("房山汉白玉_须弥座", "xumizuo_marble.png",  rough=0.46, normal_file="xumizuo_marble_normal.png", normal_strength=0.95, rough_file="xumizuo_marble_rough.png")
    mats["brick"]       = tex_mat("干摆磨砖灰墙",      "gray_brick_wall.png", rough=0.80, normal_file="gray_brick_wall_normal.png", normal_strength=1.05, rough_file="gray_brick_wall_rough.png")
    mats["tile"]        = tex_mat("官式青灰筒瓦",      "qing_tile_glaze.png", rough=0.48, normal_file="qing_tile_glaze_normal.png", normal_strength=1.35, rough_file="qing_tile_glaze_rough.png")

    mats["pave"]        = tex_mat("前朝青砖墁地",      "courtyard_brick.png", rough=0.82, normal_file="courtyard_brick_normal.png", normal_strength=1.15, rough_file="courtyard_brick_rough.png")
    mats["road"]        = tex_mat("前朝青石御道",      "imperial_road.png",   rough=0.66, normal_file="imperial_road_normal.png",   normal_strength=1.05, rough_file="imperial_road_rough.png")
    mats["red_wall"]    = tex_mat("宫廷朱红粉墙",      "palace_wall_red.png", rough=0.86, normal_file="palace_wall_red_normal.png", normal_strength=0.95, rough_file="palace_wall_red_rough.png")
    mats["crimson"]     = tex_mat("正殿朱红漆柱木构",  "crimson_lacquer.png", rough=0.30, normal_file="crimson_lacquer_normal.png", normal_strength=0.55, rough_file="crimson_lacquer_rough.png")
    mats["bark"]        = tex_mat("庭院古松树干",      "pine_bark.png",       rough=0.92, normal_file="pine_bark_normal.png",       normal_strength=1.40)
    mats["pine"]        = tex_mat("庭院墨绿松冠",      "pine_bough_rgba.png", rough=0.84, normal_file="pine_bough_normal.png",      normal_strength=1.05, alpha_clip=True, double_sided=True)

    mats["jujube"]   = solid_mat("隔扇深枣红木棂",    (0.14, 0.020, 0.016), rough=0.40, coat=0.18)
    mats["gold"]     = solid_mat("正殿贴金沥粉",      (0.76, 0.52, 0.12),   rough=0.24, metallic=0.90)
    mats["dg_green"] = solid_mat("斗栱石绿彩饰",      (0.055, 0.19, 0.13),  rough=0.52)
    mats["dg_blue"]  = solid_mat("斗栱石青彩饰",      (0.045, 0.10, 0.20),  rough=0.52)
    mats["paper"]    = solid_mat("糊窗高丽素纸",      (0.68, 0.64, 0.54),   rough=0.84)
    mats["dark_in"]  = solid_mat("殿内深影",          (0.032, 0.028, 0.026), rough=0.94)
    mats["rafter"]   = solid_mat("檐下青绿椽飞",      (0.08, 0.16, 0.13),   rough=0.58)
    return mats


class Batch:
    def __init__(self, name, col, mat, smooth=False, uv_scale=0.35, skip_auto_uv=False):
        self.name = name; self.col = col; self.mat = mat; self.smooth = smooth
        self.uv_scale = uv_scale
        self.skip_auto_uv = skip_auto_uv
        self.bm = bmesh.new()
        self.uv_layer = self.bm.loops.layers.uv.new("UVMap")

    def box(self, x0, x1, y0, y1, z0, z1):
        xa, xb = min(x0, x1), max(x0, x1)
        ya, yb = min(y0, y1), max(y0, y1)
        za, zb = min(z0, z1), max(z0, z1)
        if (xb - xa) < 1e-4 or (yb - ya) < 1e-4 or (zb - za) < 1e-4:
            return
        bmesh.ops.create_cube(
            self.bm, size=1.0,
            matrix=Matrix.Translation(((xa + xb) * 0.5, (ya + yb) * 0.5, (za + zb) * 0.5))
                   @ Matrix.Diagonal((xb - xa, yb - ya, zb - za, 1.0))
        )

    def cyl(self, x, y, z0, z1, r1, r2, segs=20):
        h = z1 - z0
        if h < 1e-4:
            return
        bmesh.ops.create_cone(
            self.bm, cap_ends=True, cap_tris=False, segments=segs,
            radius1=r1, radius2=r2, depth=h,
            matrix=Matrix.Translation((x, y, (z0 + z1) * 0.5))
        )

    def sphere(self, x, y, z, rx, ry, rz, sub=2):
        bmesh.ops.create_icosphere(
            self.bm, subdivisions=sub, radius=1.0,
            matrix=Matrix.Translation((x, y, z)) @ Matrix.Diagonal((rx, ry, rz, 1.0))
        )

    def line_rod(self, p0, p1, radius, segs=6):
        v0, v1 = Vector(p0), Vector(p1)
        dv = v1 - v0
        if dv.length < 1e-4:
            return
        rot = dv.to_track_quat('Z', 'Y').to_matrix().to_4x4()
        bmesh.ops.create_cone(
            self.bm, cap_ends=True, cap_tris=False, segments=segs,
            radius1=radius, radius2=radius, depth=dv.length,
            matrix=Matrix.Translation((v0 + v1) * 0.5) @ rot
        )

    def uv_quad(self, p00, p10, p11, p01, u0=0.0, u1=1.0, v0=0.0, v1=1.0):
        """Create a textured quad facing outward (counter-clockwise p00->p10->p11->p01)."""
        verts = [self.bm.verts.new(p) for p in (p00, p10, p11, p01)]
        f = self.bm.faces.new(verts)
        uvs = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
        for loop, uv in zip(f.loops, uvs):
            loop[self.uv_layer].uv = uv
        return f

    def finalize(self):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        # Auto world-space box-projection UVs for every face lacking explicit uv_quad mapping
        if not self.skip_auto_uv:
            s = self.uv_scale
            for f in self.bm.faces:
                has_uv = any(abs(loop[self.uv_layer].uv.x) > 1e-5 or abs(loop[self.uv_layer].uv.y) > 1e-5 for loop in f.loops)
                if has_uv:
                    continue
                n = f.normal
                ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
                for loop in f.loops:
                    co = loop.vert.co
                    if az >= ax and az >= ay:
                        loop[self.uv_layer].uv = (co.x * s, co.y * s)
                    elif ay >= ax:
                        loop[self.uv_layer].uv = (co.x * s, co.z * s)
                    else:
                        loop[self.uv_layer].uv = (co.y * s, co.z * s)
        m = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(m)
        self.bm.free()
        if self.smooth:
            m.polygons.foreach_set("use_smooth", [True] * len(m.polygons))
        o = bpy.data.objects.new(self.name, m)
        self.col.objects.link(o)
        o.data.materials.append(self.mat)
        return o


# ==============================================================================
# MODULE 1: 清式五踩重昂斗栱 (facing South -Y, centered at xc, y_axis, z_base)
# ==============================================================================
def add_dougong_set(b_blue, b_green, b_gold, xc, y_axis, z_base, facing_y=-1.0):
    """Build one crisp Qing 5-cai double-ang dougong bracket cluster."""
    sy = facing_y
    # 1) 大斗 / 坐斗 (Base bearing block)
    b_blue.box(xc - 0.14, xc + 0.14, y_axis - 0.14, y_axis + 0.14, z_base, z_base + 0.14)
    b_gold.box(xc - 0.15, xc + 0.15, y_axis - 0.15, y_axis + 0.15, z_base + 0.12, z_base + 0.15)

    # 2) 头翘 + 正心瓜栱 (1st tier transverse + longitudinal arms)
    b_green.box(xc - 0.06, xc + 0.06, y_axis + sy * 0.42, y_axis - sy * 0.34, z_base + 0.14, z_base + 0.28)
    b_blue.box(xc - 0.36, xc + 0.36, y_axis - 0.06, y_axis + 0.06, z_base + 0.14, z_base + 0.27)
    # 十八斗 / 交互斗 on arm tips
    for dx in (-0.30, 0.30):
        b_green.box(xc + dx - 0.065, xc + dx + 0.065, y_axis - 0.065, y_axis + 0.065, z_base + 0.26, z_base + 0.34)
    b_green.box(xc - 0.07, xc + 0.07, y_axis + sy * 0.34 - 0.07, y_axis + sy * 0.34 + 0.07, z_base + 0.27, z_base + 0.35)

    # 3) 重昂 (Double cantilevered downward-sloping ang brackets) + 正心万栱 + 外拽瓜栱
    b_blue.box(xc - 0.055, xc + 0.055, y_axis + sy * 0.72, y_axis - sy * 0.44, z_base + 0.33, z_base + 0.46)
    b_green.box(xc - 0.56, xc + 0.56, y_axis - 0.06, y_axis + 0.06, z_base + 0.33, z_base + 0.45)
    b_green.box(xc - 0.38, xc + 0.38, y_axis + sy * 0.34 - 0.055, y_axis + sy * 0.34 + 0.055, z_base + 0.34, z_base + 0.46)
    # Ang gilded tip beak (昂嘴贴金)
    b_gold.box(xc - 0.05, xc + 0.05, y_axis + sy * 0.76, y_axis + sy * 0.66, z_base + 0.30, z_base + 0.42)

    # 4) 耍头 + 外拽厢栱 + 撩檐枋承托 (Top tier)
    b_green.box(xc - 0.055, xc + 0.055, y_axis + sy * 0.92, y_axis - sy * 0.50, z_base + 0.48, z_base + 0.60)
    b_blue.box(xc - 0.58, xc + 0.58, y_axis + sy * 0.66 - 0.055, y_axis + sy * 0.66 + 0.055, z_base + 0.50, z_base + 0.63)
    b_gold.box(xc - 0.045, xc + 0.045, y_axis + sy * 0.96, y_axis + sy * 0.88, z_base + 0.50, z_base + 0.59)
    # Top bearing blocks (三才升)
    for dx in (-0.48, 0.0, 0.48):
        b_green.box(xc + dx - 0.06, xc + dx + 0.06, y_axis + sy * 0.66 - 0.06, y_axis + sy * 0.66 + 0.06, z_base + 0.62, z_base + 0.70)


# ==============================================================================
# MODULE 2: 三交六椀菱花隔扇门 (Full-height imperial lattice doors for 1 bay)
# ==============================================================================
def add_geshan_bay(b_wood, b_gold, b_paper, b_dark, x0, x1, y_plane, z0, z1, n_leaves=6):
    """Build n_leaves Qing imperial 三交六椀菱花隔扇 doors spanning [x0, x1] x [z0, z1]."""
    bay_w = x1 - x0
    bay_h = z1 - z0
    # Outer door frame (楹框 + 中槛 + 抱框 + 门槛)
    b_wood.box(x0, x0 + 0.12, y_plane - 0.08, y_plane + 0.08, z0, z1)
    b_wood.box(x1 - 0.12, x1, y_plane - 0.08, y_plane + 0.08, z0, z1)
    b_wood.box(x0, x1, y_plane - 0.09, y_plane + 0.09, z0, z0 + 0.16)            # 门槛
    z_transom = z1 - 0.78
    b_wood.box(x0, x1, y_plane - 0.08, y_plane + 0.08, z_transom, z_transom + 0.11)  # 中槛
    b_wood.box(x0, x1, y_plane - 0.08, y_plane + 0.08, z1 - 0.10, z1)          # 上槛

    # Backing paper & dark interior shadow plane
    b_paper.box(x0 + 0.10, x1 - 0.10, y_plane + 0.015, y_plane + 0.035, z0 + 0.16, z1 - 0.08)
    b_dark.box(x0 + 0.08, x1 - 0.08, y_plane + 0.06, y_plane + 0.14, z0 + 0.16, z1 - 0.08)

    # Upper transom lattice (横披窗 三交六椀菱花)
    leaf_w = (bay_w - 0.24) / n_leaves
    for i in range(n_leaves):
        lx0 = x0 + 0.12 + i * leaf_w
        lx1 = lx0 + leaf_w
        # Transom vertical stile
        b_wood.box(lx0, lx0 + 0.045, y_plane - 0.045, y_plane + 0.02, z_transom + 0.11, z1 - 0.10)
        b_wood.box(lx1 - 0.045, lx1, y_plane - 0.045, y_plane + 0.02, z_transom + 0.11, z1 - 0.10)
        # Diagonal + horizontal Sanjiao-Liuwan star lattice inside transom
        zm = 0.5 * (z_transom + 0.11 + z1 - 0.10)
        b_wood.box(lx0 + 0.04, lx1 - 0.04, y_plane - 0.03, y_plane + 0.015, zm - 0.014, zm + 0.014)
        b_wood.line_rod((lx0 + 0.05, y_plane - 0.012, z_transom + 0.13), (lx1 - 0.05, y_plane - 0.012, z1 - 0.12), 0.013, segs=4)
        b_wood.line_rod((lx1 - 0.05, y_plane - 0.012, z_transom + 0.13), (lx0 + 0.05, y_plane - 0.012, z1 - 0.12), 0.013, segs=4)

        # Main door leaf stiles (边梃)
        b_wood.box(lx0 + 0.005, lx0 + 0.065, y_plane - 0.05, y_plane + 0.04, z0 + 0.16, z_transom)
        b_wood.box(lx1 - 0.065, lx1 - 0.005, y_plane - 0.05, y_plane + 0.04, z0 + 0.16, z_transom)

        # Lower solid wainscot (裙板) + carved waist panel (绦环板) + gilded trim line
        z_qun_top = z0 + 1.05
        z_tao_top = z0 + 1.38
        b_wood.box(lx0 + 0.05, lx1 - 0.05, y_plane - 0.035, y_plane + 0.035, z0 + 0.16, z_qun_top)
        b_gold.box(lx0 + 0.11, lx1 - 0.11, y_plane - 0.042, y_plane - 0.032, z0 + 0.28, z_qun_top - 0.10)
        b_wood.box(lx0 + 0.14, lx1 - 0.14, y_plane - 0.044, y_plane - 0.034, z0 + 0.31, z_qun_top - 0.13)
        # 绦环板 (Waist panel with gilded border)
        b_wood.box(lx0 + 0.05, lx1 - 0.05, y_plane - 0.045, y_plane + 0.035, z_qun_top, z_qun_top + 0.06)
        b_wood.box(lx0 + 0.05, lx1 - 0.05, y_plane - 0.045, y_plane + 0.035, z_tao_top - 0.06, z_tao_top)
        b_wood.box(lx0 + 0.06, lx1 - 0.06, y_plane - 0.03, y_plane + 0.03, z_qun_top + 0.06, z_tao_top - 0.06)
        b_gold.box(lx0 + 0.11, lx1 - 0.11, y_plane - 0.038, y_plane - 0.028, z_qun_top + 0.10, z_tao_top - 0.10)

        # Upper 格心 (Three-row 三交六椀菱花 diamond-and-bar imperial lattice!)
        z_gx0, z_gx1 = z_tao_top, z_transom - 0.05
        b_wood.box(lx0 + 0.05, lx1 - 0.05, y_plane - 0.045, y_plane + 0.02, z_gx1, z_transom)
        n_rows = 4
        rh = (z_gx1 - z_gx0) / n_rows
        xm = 0.5 * (lx0 + lx1)
        # Central vertical mullion bar
        b_wood.box(xm - 0.014, xm + 0.014, y_plane - 0.03, y_plane + 0.015, z_gx0, z_gx1)
        for r in range(n_rows):
            za = z_gx0 + r * rh
            zb = za + rh
            zm_r = 0.5 * (za + zb)
            # Horizontal bar + diagonal X-bars (characteristic 三交六椀 star grid)
            b_wood.box(lx0 + 0.06, lx1 - 0.06, y_plane - 0.03, y_plane + 0.015, zm_r - 0.012, zm_r + 0.012)
            if r > 0:
                b_wood.box(lx0 + 0.06, lx1 - 0.06, y_plane - 0.03, y_plane + 0.015, za - 0.012, za + 0.012)
            b_wood.line_rod((lx0 + 0.065, y_plane - 0.015, za + 0.02), (lx1 - 0.065, y_plane - 0.015, zb - 0.02), 0.012, segs=4)
            b_wood.line_rod((lx1 - 0.065, y_plane - 0.015, za + 0.02), (lx0 + 0.065, y_plane - 0.015, zb - 0.02), 0.012, segs=4)
            # Subtle golden flower-knot boss (菱花贴金中心点)
            b_gold.sphere(xm, y_plane - 0.022, zm_r, 0.024, 0.014, 0.024, sub=1)


# ==============================================================================
# MODULE 3: 汉白玉须弥座台基 (Stepped Qing Sumeru Pedestal Profile)
# ==============================================================================
def add_xumizuo_block(b_marble, x0, x1, y0, y1, z0, z1):
    """Build a crisp Qing 须弥座 platform block with 圭角/下枋/束腰/上枭/上枋 moldings."""
    H = z1 - z0
    tiers = [
        (0.00, 0.14, 0.00),   # 圭角 (widest foot)
        (0.14, 0.26, 0.07),   # 下枋
        (0.26, 0.36, 0.13),   # 下枭 (lotus step inward)
        (0.36, 0.68, 0.22),   # 束腰 (deep shadow recess!)
        (0.68, 0.79, 0.12),   # 上枭 (corbel outward)
        (0.79, 0.92, 0.05),   # 上枋
        (0.92, 1.00, 0.00),   # 压面石 (top coping flush with foot)
    ]
    for f0, f1, inset in tiers:
        b_marble.box(x0 + inset, x1 - inset, y0 + inset, y1 - inset, z0 + H * f0, z0 + H * f1)


# ==============================================================================
# MODULE 4: 汉白玉寻杖望柱栏杆 (Imperial Marble Balustrade Segment)
# ==============================================================================
def add_marble_balustrade_x(b_marble, x0, x1, y_line, z_base, n_bays=2):
    """Build a Qing marble balustrade running along X from x0 to x1."""
    span = (x1 - x0) / n_bays
    # 地栿 (Base curb beam)
    b_marble.box(x0, x1, y_line - 0.16, y_line + 0.16, z_base, z_base + 0.14)
    for k in range(n_bays + 1):
        px = x0 + k * span
        # 望柱 (Newel post + carved lotus-cloud finial)
        b_marble.box(px - 0.11, px + 0.11, y_line - 0.11, y_line + 0.11, z_base, z_base + 1.18)
        b_marble.box(px - 0.135, px + 0.135, y_line - 0.135, y_line + 0.135, z_base + 1.06, z_base + 1.13)
        b_marble.cyl(px, y_line, z_base + 1.18, z_base + 1.44, 0.105, 0.075, segs=12)
        b_marble.sphere(px, y_line, z_base + 1.46, 0.085, 0.085, 0.085, sub=2)
    for k in range(n_bays):
        xa = x0 + k * span + 0.11
        xb = x0 + (k + 1) * span - 0.11
        # 寻杖 (Top handrail), 华板 (carved lower panel), 盆唇 & 净瓶 (balusters)
        b_marble.box(xa, xb, y_line - 0.085, y_line + 0.085, z_base + 0.90, z_base + 0.98)
        b_marble.box(xa, xb, y_line - 0.075, y_line + 0.075, z_base + 0.62, z_base + 0.68)
        b_marble.box(xa, xb, y_line - 0.055, y_line + 0.055, z_base + 0.14, z_base + 0.62)
        # Carved inner relief frame on 华板
        b_marble.box(xa + 0.14, xb - 0.14, y_line - 0.075, y_line + 0.075, z_base + 0.24, z_base + 0.52)
        # 3 寻杖柱 (upper rail balusters)
        for frac in (0.25, 0.50, 0.75):
            bx = xa + (xb - xa) * frac
            b_marble.cyl(bx, y_line, z_base + 0.68, z_base + 0.90, 0.045, 0.038, segs=10)


# ==============================================================================
# MODULE 5: 雍正御书「正大光明」鎏金悬匾 (Tilted 12° forward, UV-mapped)
# ==============================================================================
def add_imperial_plaque(b_plaque, b_gold, xc, y_front, z_center, width=2.55, height=1.15, tilt_deg=12.0):
    """Build gilded dragon-frame imperial plaque facing South (-Y), tilted downward toward viewer."""
    ang = math.radians(tilt_deg)
    hw, hh = width * 0.5, height * 0.5
    thick = 0.11
    # Local-to-world rotation around X (top leans slightly South -Y so viewer below sees full face!)
    rot_m = Matrix.Translation((xc, y_front, z_center)) @ Matrix.Rotation(ang, 4, 'X')

    def pt(lx, ly, lz):
        v = rot_m @ Vector((lx, ly, lz))
        return (v.x, v.y, v.z)

    # Carved thick gilded backing & outer molding box rotated cleanly WITH the plaque face!
    bmesh.ops.create_cube(
        b_gold.bm, size=1.0,
        matrix=rot_m @ Matrix.Translation((0.0, thick * 0.5, 0.0))
                     @ Matrix.Diagonal((width + 0.16, thick, height + 0.16, 1.0))
    )
    # Textured front face cleanly 0.008 m proud of the rotated gilded backing box (zero clipping!)
    b_plaque.uv_quad(
        pt(-hw, -0.008, -hh),
        pt(+hw, -0.008, -hh),
        pt(+hw, -0.008, +hh),
        pt(-hw, -0.008, +hh),
        0.0, 1.0, 0.0, 1.0
    )


# ==============================================================================
# MODULE 6: 汉白玉丹陛御路斜坡与两侧踏跺 (Sloped Imperial Dragon Ramp + Flanking Stairs)
# ==============================================================================
def add_danbi_stair_flight(b_marble, b_danbi, xc, y_top, y_bot, z_top, danbi_w=3.20, side_step_w=1.35):
    """Build central imperial marble Danbi ramp flanked by two step flights & 垂带 stone rails."""
    hd = danbi_w * 0.5
    # Solid wedge support beneath the Danbi ramp
    n_sl = 12
    for k in range(n_sl):
        t0, t1 = k / n_sl, (k + 1) / n_sl
        ya = y_top + (y_bot - y_top) * t0
        yb = y_top + (y_bot - y_top) * t1
        zh = z_top * (1.0 - 0.5 * (t0 + t1))
        b_marble.box(xc - hd, xc + hd, yb, ya, 0.0, max(0.06, zh - 0.03))

    # Sloped UV-mapped Danbi relief slab (v=0 at bottom/South sea waves, v=1 at top/North sun pearl!)
    b_danbi.uv_quad(
        (xc - hd, y_bot, 0.04),
        (xc + hd, y_bot, 0.04),
        (xc + hd, y_top, z_top + 0.02),
        (xc - hd, y_top, z_top + 0.02),
        0.0, 1.0, 0.0, 1.0
    )

    # Flanking step flights & 4 sloping 垂带石 (stone cheek walls)
    n_steps = 11
    for sgn in (-1.0, 1.0):
        # Inner & outer 垂带 cheek walls
        for cx in (xc + sgn * (hd + 0.16), xc + sgn * (hd + 0.32 + side_step_w + 0.16)):
            for k in range(n_sl):
                t0, t1 = k / n_sl, (k + 1) / n_sl
                ya = y_top + (y_bot - y_top) * t0
                yb = y_top + (y_bot - y_top) * t1
                zh = z_top * (1.0 - 0.5 * (t0 + t1)) + 0.24
                b_marble.box(cx - 0.16, cx + 0.16, yb, ya, 0.0, zh)
        # Flanking carved stone steps
        sx0 = xc + sgn * (hd + 0.32)
        sx1 = xc + sgn * (hd + 0.32 + side_step_w)
        for k in range(n_steps):
            t0, t1 = k / n_steps, (k + 1) / n_steps
            ya = y_top + (y_bot - y_top) * t0
            yb = y_top + (y_bot - y_top) * t1
            zh = z_top * (1.0 - t0)
            b_marble.box(min(sx0, sx1), max(sx0, sx1), yb, ya, 0.0, zh)
