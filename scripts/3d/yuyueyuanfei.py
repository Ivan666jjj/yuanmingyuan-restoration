#!/usr/bin/env python3
"""
Blender 5.3.1 Full-Environment Parametric Restoration Script
Scene: 圆明园 · 鱼跃鸢飞 (Yuyue Yuanfei, Yuanmingyuan)
Historical Basis:
  - 1744 Imperial Silk Album 《圆明园四十景图咏·鱼跃鸢飞》
  - National Library of China Yangshi Lei 《鱼跃鸢飞尺寸》 plan & dimension archive
  - 1882 Robert de Semallé (谢满禄) archival photographs of surviving hall (destroyed 1900) & 《钦定日下旧闻考》
  - Layout: 5x5 square double-eave pyramidal hall with 4-sided open verandas & gilded finial
    (RTL plaque 「飞鸢跃鱼」), eastern winding corridor to 3-bay 「畅观轩」, western balustrade
    to 「溪山」 hall, south 「传妙」 gate & 「铺翠环流」 hall, double winding streams & footbridges.
Outputs (relative to --out-dir or script directory):
  - yuyueyuanfei.glb (uncompressed core glTF 2.0, metric Y-up, <= 7 MB)
  - renders/yuyueyuanfei-hero.webp    (2940x1912, crisp early-autumn clear light)
  - renders/yuyueyuanfei-front.webp   (1920x1200, #F2EFE9 studio ortho - South facade)
  - renders/yuyueyuanfei-side.webp    (1920x1200, #F2EFE9 studio ortho - West side)
  - renders/yuyueyuanfei-oblique.webp (1920x1200, #F2EFE9 studio oblique)
"""

import argparse
import math
import os
import random
import subprocess
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    parser = argparse.ArgumentParser(description="Build Yuyue Yuanfei 3D scene")
    parser.add_argument("--out-dir", type=str, default=None, help="Output directory")
    return parser.parse_args(argv)


ARGS = parse_args()
OUT_DIR = Path(ARGS.out_dir).resolve() if ARGS.out_dir else Path(__file__).resolve().parent
OUT_DIR.mkdir(parents=True, exist_ok=True)
RENDERS_DIR = OUT_DIR / "renders"
TEX_DIR = OUT_DIR / "textures"
RENDERS_DIR.mkdir(parents=True, exist_ok=True)
TEX_DIR.mkdir(parents=True, exist_ok=True)
GLB_PATH = OUT_DIR / "yuyueyuanfei.glb"
BLEND_PATH = OUT_DIR / "圆明园鱼跃鸢飞_全环境_v01.blend"

random.seed(173103)


def generate_plaque_texture(filename, chars_rtl):
    out_p = TEX_DIR / filename
    code = f"""
import os
from PIL import Image, ImageDraw, ImageFont

w, h = 920, 260
im = Image.new("RGB", (w, h), (15, 22, 34))
draw = ImageDraw.Draw(im)
draw.rectangle([4, 4, w - 5, h - 5], outline=(224, 178, 72), width=16)
draw.rectangle([26, 26, w - 27, h - 27], outline=(144, 110, 44), width=5)

font = None
for fp, idx in [
    ("/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc", 3),
    ("/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc", 2),
    ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 3),
]:
    if os.path.exists(fp):
        font = ImageFont.truetype(fp, 136, index=idx)
        break
if font is None:
    font = ImageFont.load_default()

chars = {chars_rtl!r}
pad_x = 120
span = w - 2 * pad_x
cy = h // 2 + 6
for i, ch in enumerate(chars):
    cx = pad_x + span * i / max(1, (len(chars) - 1))
    bb = draw.textbbox((0, 0), ch, font=font, stroke_width=2)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    draw.text((cx - tw / 2 - bb[0], cy - th / 2 - bb[1]), ch, font=font,
              fill=(244, 206, 110), stroke_width=2, stroke_fill=(226, 182, 82))

sc = w // 2
draw.rectangle([sc - 14, 32, sc + 14, 58], fill=(180, 36, 26))
im.save({str(out_p)!r})
"""
    subprocess.run(["python3", "-c", code], check=True)
    return out_p


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0


def make_mat(name, color, roughness=0.62, metallic=0.0, coat=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Coat Weight" in bsdf.inputs and coat > 0.0:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.14
    return mat


def make_plaque_mat(name, img_path):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = 0.36
    tex = nt.nodes.new("ShaderNodeTexImage")
    img = bpy.data.images.load(str(img_path))
    img.pack()
    tex.image = img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def build_materials(p_main, p_east):
    return {
        "stone_gray": make_mat("StoneGray", (0.42, 0.41, 0.38), roughness=0.78),
        "marble": make_mat("WhiteMarble", (0.76, 0.75, 0.72), roughness=0.58),
        "brick_court": make_mat("BrickCourt", (0.36, 0.35, 0.33), roughness=0.82),
        "brick_path": make_mat("BrickPath", (0.47, 0.44, 0.40), roughness=0.76),
        "wall_plaster": make_mat("WallPlaster", (0.70, 0.67, 0.62), roughness=0.80),
        "red_wood": make_mat("VermilionTimber", (0.44, 0.075, 0.055), roughness=0.45, coat=0.18),
        "dark_wood": make_mat("DarkTimber", (0.15, 0.09, 0.055), roughness=0.52),
        "bridge_wood": make_mat("WeatheredBridgeWood", (0.28, 0.19, 0.12), roughness=0.72),
        "eave_paint": make_mat("EaveQingLv", (0.09, 0.22, 0.24), roughness=0.52),
        "roof_tile": make_mat("GreyRoofTile", (0.135, 0.145, 0.165), roughness=0.58),
        "roof_ridge": make_mat("GreyRidge", (0.22, 0.23, 0.25), roughness=0.54),
        "gold": make_mat("GiltBronze", (0.78, 0.58, 0.17), roughness=0.26, metallic=0.88),
        "stream_water": make_mat("ClearStreamWater", (0.05, 0.18, 0.165), roughness=0.05, coat=0.82),
        "stream_bed": make_mat("StreamBed", (0.15, 0.16, 0.12), roughness=0.92),
        "grass_autumn": make_mat("GrassEarlyAutumn", (0.16, 0.27, 0.095), roughness=0.88),
        "earth_mound": make_mat("GardenMound", (0.18, 0.25, 0.10), roughness=0.90),
        "rock_taihu": make_mat("RockTaihu", (0.38, 0.36, 0.33), roughness=0.84),
        "bark": make_mat("TreeBark", (0.20, 0.14, 0.095), roughness=0.88),
        "pine_foliage": make_mat("PineFoliage", (0.075, 0.20, 0.085), roughness=0.78),
        "willow_foliage": make_mat("WillowFoliage", (0.21, 0.32, 0.10), roughness=0.76),
        "autumn_maple": make_mat("AutumnAccent", (0.58, 0.22, 0.09), roughness=0.74),
        "distant_ground": make_mat("DistantGround", (0.16, 0.21, 0.10), roughness=0.92),
        "distant_hills": make_mat("DistantHills", (0.18, 0.23, 0.18), roughness=0.90),
        "plaque_main": make_plaque_mat("Plaque_YuyueYuanfei", p_main),
        "plaque_east": make_plaque_mat("Plaque_ChangguanXuan", p_east),
    }


class MeshGroup:
    def __init__(self, name, mats):
        self.name = name
        self.mats = mats
        self.mat_order = []
        self.mat_idx = {}
        self.bm = bmesh.new()

    def _mi(self, key):
        if key not in self.mat_idx:
            self.mat_idx[key] = len(self.mat_order)
            self.mat_order.append(key)
        return self.mat_idx[key]

    def add_box(self, center, size, mat_key, rot_z=0.0):
        m = (
            Matrix.Translation(Vector(center))
            @ Matrix.Rotation(rot_z, 4, "Z")
            @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
        )
        res = bmesh.ops.create_cube(self.bm, size=1.0, matrix=m)
        mi = self._mi(mat_key)
        verts = set(res["verts"])
        for f in self.bm.faces:
            if all(v in verts for v in f.verts):
                f.material_index = mi

    def add_prism_bar(self, p0, p1, w, h, mat_key):
        v0, v1 = Vector(p0), Vector(p1)
        d = v1 - v0
        length = d.length
        if length < 1e-4:
            return
        mid = (v0 + v1) * 0.5
        ang = math.atan2(d.y, d.x)
        pitch = math.asin(max(-1.0, min(1.0, d.z / length)))
        m = (
            Matrix.Translation(mid)
            @ Matrix.Rotation(ang, 4, "Z")
            @ Matrix.Rotation(-pitch, 4, "Y")
            @ Matrix.Diagonal((length, w, h, 1.0))
        )
        res = bmesh.ops.create_cube(self.bm, size=1.0, matrix=m)
        mi = self._mi(mat_key)
        verts = set(res["verts"])
        for f in self.bm.faces:
            if all(v in verts for v in f.verts):
                f.material_index = mi

    def add_cyl(self, center, r_bot, r_top, height, segs, mat_key, rot_z=0.0):
        m = Matrix.Translation(Vector(center)) @ Matrix.Rotation(rot_z, 4, "Z")
        res = bmesh.ops.create_cone(
            self.bm,
            cap_ends=True,
            cap_tris=False,
            segments=segs,
            radius1=r_bot,
            radius2=r_top,
            depth=height,
            matrix=m,
        )
        mi = self._mi(mat_key)
        verts = set(res["verts"])
        for f in self.bm.faces:
            if all(v in verts for v in f.verts):
                f.material_index = mi

    def add_ico(self, center, radius, subdiv, mat_key, scale=(1.0, 1.0, 1.0)):
        m = Matrix.Translation(Vector(center)) @ Matrix.Diagonal((scale[0], scale[1], scale[2], 1.0))
        res = bmesh.ops.create_icosphere(self.bm, subdivisions=subdiv, radius=radius, matrix=m)
        mi = self._mi(mat_key)
        verts = set(res["verts"])
        for f in self.bm.faces:
            if all(v in verts for v in f.verts):
                f.material_index = mi

    def add_quad(self, p0, p1, p2, p3, mat_key):
        vs = [self.bm.verts.new(Vector(p)) for p in (p0, p1, p2, p3)]
        try:
            f = self.bm.faces.new(vs)
            f.material_index = self._mi(mat_key)
        except ValueError:
            pass

    def finalize(self):
        mesh = bpy.data.meshes.new(self.name)
        self.bm.normal_update()
        self.bm.to_mesh(mesh)
        self.bm.free()
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.collection.objects.link(obj)
        for key in self.mat_order:
            obj.data.materials.append(self.mats[key])
        return obj


def add_plaque_mesh(name, center, width, height, yaw, mat_key, mats):
    bm = bmesh.new()
    hw, hh = width * 0.5, height * 0.5
    v0 = bm.verts.new((-hw, 0.0, -hh))
    v1 = bm.verts.new((hw, 0.0, -hh))
    v2 = bm.verts.new((hw, 0.0, hh))
    v3 = bm.verts.new((-hw, 0.0, hh))
    face = bm.faces.new((v0, v1, v2, v3))
    uv_layer = bm.loops.layers.uv.new("UVMap")
    for loop, uv in zip(face.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
        loop[uv_layer].uv = uv
    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(center)
    obj.rotation_euler = (math.radians(-10.0), 0.0, yaw)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mats[mat_key])
    return obj


# ---------------------------------------------------------------------------
# 2. Architectural Modules
# ---------------------------------------------------------------------------
def add_rolled_xieshan_roof(g, cx, cy, z_eave, span_x, span_y, ridge_h, over=0.85, ribs=9):
    hx, hy = span_x * 0.5 + over, span_y * 0.5 + over
    rx = max(1.0, span_x * 0.5 - 1.2)
    ry_top = 0.42
    g.add_box((cx, cy, z_eave - 0.12), (span_x + over * 1.3, span_y + over * 1.3, 0.16), "eave_paint")

    def rz(t):
        return z_eave + ridge_h * (1.0 - (1.0 - t) ** 1.6)

    for side in (-1, 1):
        for k in range(4):
            t0, t1 = k / 4.0, (k + 1) / 4.0
            y0 = cy + side * (hy * (1.0 - t0) + ry_top * t0)
            y1 = cy + side * (hy * (1.0 - t1) + ry_top * t1)
            x0 = hx * (1.0 - t0) + rx * t0
            x1 = hx * (1.0 - t1) + rx * t1
            z0, z1 = rz(t0), rz(t1)
            pts = [(cx - x0, y0, z0), (cx + x0, y0, z0), (cx + x1, y1, z1), (cx - x1, y1, z1)]
            g.add_quad(*(pts if side < 0 else (pts[1], pts[0], pts[3], pts[2])), "roof_tile")
        for i in range(ribs):
            fx = -0.90 + 1.80 * i / max(1, ribs - 1)
            g.add_prism_bar(
                (cx + fx * hx * 0.95, cy + side * hy * 0.96, z_eave + 0.04),
                (cx + fx * rx * 0.95, cy + side * ry_top, z_eave + ridge_h + 0.04),
                0.06, 0.06, "roof_ridge",
            )
    for i in range(5):
        a0, a1 = math.pi * i / 5.0, math.pi * (i + 1) / 5.0
        g.add_quad(
            (cx - rx, cy - ry_top * math.cos(a0), z_eave + ridge_h + 0.18 * math.sin(a0)),
            (cx + rx, cy - ry_top * math.cos(a0), z_eave + ridge_h + 0.18 * math.sin(a0)),
            (cx + rx, cy - ry_top * math.cos(a1), z_eave + ridge_h + 0.18 * math.sin(a1)),
            (cx - rx, cy - ry_top * math.cos(a1), z_eave + ridge_h + 0.18 * math.sin(a1)),
            "roof_ridge",
        )
    for sx in (-1, 1):
        xg = cx + sx * rx
        g.add_box((xg, cy, z_eave + ridge_h * 0.46), (0.14, span_y * 0.56, ridge_h * 0.84), "wall_plaster")
        p_sw = (cx + sx * hx, cy - hy, z_eave)
        p_nw = (cx + sx * hx, cy + hy, z_eave)
        p_nt = (xg, cy + ry_top, z_eave + ridge_h)
        p_st = (xg, cy - ry_top, z_eave + ridge_h)
        g.add_quad(*( (p_sw, p_nw, p_nt, p_st) if sx > 0 else (p_nw, p_sw, p_st, p_nt) ), "roof_tile")
        g.add_prism_bar(p_sw, p_st, 0.12, 0.12, "roof_ridge")
        g.add_prism_bar(p_nw, p_nt, 0.12, 0.12, "roof_ridge")


def add_pyramidal_eave_ring(g, cx, cy, z_eave, r_outer, r_inner, h_rise, ribs_per_side=9):
    """Curved four-hipped eave skirt between outer eave and upper core wall/apex."""
    steps = 5
    for k in range(steps):
        t0, t1 = k / steps, (k + 1) / steps
        r0 = r_outer * (1.0 - t0) + r_inner * t0
        r1 = r_outer * (1.0 - t1) + r_inner * t1
        z0 = z_eave + h_rise * (1.0 - (1.0 - t0) ** 1.65)
        z1 = z_eave + h_rise * (1.0 - (1.0 - t1) ** 1.65)
        c0 = [(cx - r0, cy - r0, z0), (cx + r0, cy - r0, z0), (cx + r0, cy + r0, z0), (cx - r0, cy + r0, z0)]
        c1 = [(cx - r1, cy - r1, z1), (cx + r1, cy - r1, z1), (cx + r1, cy + r1, z1), (cx - r1, cy + r1, z1)]
        for s in range(4):
            s2 = (s + 1) % 4
            g.add_quad(c0[s], c0[s2], c1[s2], c1[s], "roof_tile")

    # Four corner ridges + subtle roof tile ribs
    c_bot = [(cx - r_outer, cy - r_outer, z_eave), (cx + r_outer, cy - r_outer, z_eave),
             (cx + r_outer, cy + r_outer, z_eave), (cx - r_outer, cy + r_outer, z_eave)]
    c_top = [(cx - r_inner, cy - r_inner, z_eave + h_rise), (cx + r_inner, cy - r_inner, z_eave + h_rise),
             (cx + r_inner, cy + r_inner, z_eave + h_rise), (cx - r_inner, cy + r_inner, z_eave + h_rise)]
    for s in range(4):
        s2 = (s + 1) % 4
        g.add_prism_bar(c_bot[s], c_top[s], 0.14, 0.14, "roof_ridge")
        for i in range(1, ribs_per_side - 1):
            u = i / (ribs_per_side - 1)
            pb = (c_bot[s][0] * (1 - u) + c_bot[s2][0] * u, c_bot[s][1] * (1 - u) + c_bot[s2][1] * u, z_eave + 0.04)
            pt = (c_top[s][0] * (1 - u) + c_top[s2][0] * u, c_top[s][1] * (1 - u) + c_top[s2][1] * u, z_eave + h_rise + 0.04)
            g.add_prism_bar(pb, pt, 0.055, 0.055, "roof_ridge")


def add_double_eave_square_hall(g, mats, cx=0.0, cy=0.0):
    """Yuyue Yuanfei flagship: 5x5 square double-eave pyramidal hall with 4-sided verandas."""
    # Terrace platform (z=0.30..0.95)
    g.add_box((cx, cy, 0.62), (20.4, 20.4, 0.66), "stone_gray")
    g.add_box((cx, cy, 0.96), (19.8, 19.8, 0.06), "brick_court")

    # 4-directional marble stairs (N/S/E/W)
    for s in range(4):
        d = 10.45 + s * 0.34
        z = 0.82 - s * 0.16
        g.add_box((cx, cy - d, z), (3.8, 0.38, 0.18), "marble")
        g.add_box((cx, cy + d, z), (3.8, 0.38, 0.18), "marble")
        g.add_box((cx - d, cy, z), (0.38, 3.8, 0.18), "marble")
        g.add_box((cx + d, cy, z), (0.38, 3.8, 0.18), "marble")

    # Terrace balustrade segments leaving 4 stair openings
    h_bal = 0.78
    for sx in (-1, 1):
        for sy in (-1, 1):
            # Corner L-segments
            g.add_box((cx + sx * 5.9, cy + sy * 9.8, 0.99 + h_bal * 0.45), (7.6, 0.12, h_bal * 0.8), "marble")
            g.add_box((cx + sx * 9.8, cy + sy * 5.9, 0.99 + h_bal * 0.45), (0.12, 7.6, h_bal * 0.8), "marble")
            for k in (2.1, 6.0, 9.8):
                g.add_box((cx + sx * k, cy + sy * 9.8, 0.99 + h_bal * 0.5), (0.18, 0.18, h_bal), "marble")
                if k < 9.5:
                    g.add_box((cx + sx * 9.8, cy + sy * k, 0.99 + h_bal * 0.5), (0.18, 0.18, h_bal), "marble")

    # Lower story: 5x5 bay grid (half-width 7.6m outer veranda colonnade, 5.4m inner hall wall)
    z1 = 0.99
    h1 = 4.2
    outer_pts = [-7.6, -4.4, -1.6, 1.6, 4.4, 7.6]
    # Outer open veranda columns (all 4 sides)
    for p in outer_pts:
        g.add_cyl((cx + p, cy - 7.6, z1 + h1 * 0.5), 0.16, 0.15, h1, 10, "red_wood")
        g.add_cyl((cx + p, cy + 7.6, z1 + h1 * 0.5), 0.16, 0.15, h1, 10, "red_wood")
    for p in outer_pts[1:-1]:
        g.add_cyl((cx - 7.6, cy + p, z1 + h1 * 0.5), 0.16, 0.15, h1, 10, "red_wood")
        g.add_cyl((cx + 7.6, cy + p, z1 + h1 * 0.5), 0.16, 0.15, h1, 10, "red_wood")

    # Lower veranda lintels & painted soffits
    for side in (-1, 1):
        g.add_box((cx, cy + side * 7.6, z1 + h1 - 0.16), (15.5, 0.28, 0.32), "eave_paint")
        g.add_box((cx + side * 7.6, cy, z1 + h1 - 0.16), (0.28, 15.5, 0.32), "eave_paint")

    # Inner enclosure wall (10.8m x 10.8m) with doors on all 4 center bays & lattice windows
    g.add_box((cx, cy, z1 + h1 * 0.5), (10.6, 10.6, h1), "dark_wood")
    for s in (-1, 1):
        # Plaster corner panels & red corner pillars
        g.add_box((cx + s * 3.8, cy - 5.32, z1 + 0.65), (2.7, 0.16, 1.25), "wall_plaster")
        g.add_box((cx + s * 3.8, cy + 5.32, z1 + 0.65), (2.7, 0.16, 1.25), "wall_plaster")
        g.add_box((cx - 5.32, cy + s * 3.8, z1 + 0.65), (0.16, 2.7, 1.25), "wall_plaster")
        g.add_box((cx + 5.32, cy + s * 3.8, z1 + 0.65), (0.16, 2.7, 1.25), "wall_plaster")
        for sy in (-1, 1):
            g.add_cyl((cx + s * 5.35, cy + sy * 5.35, z1 + h1 * 0.5), 0.17, 0.16, h1, 10, "red_wood")

    # Lower roof eave skirt (r_outer=8.9m -> r_inner=5.0m)
    z_eave1 = z1 + h1
    g.add_box((cx, cy, z_eave1 - 0.10), (17.2, 17.2, 0.16), "eave_paint")
    add_pyramidal_eave_ring(g, cx, cy, z_eave1, 8.9, 5.0, 2.15, ribs_per_side=11)

    # Upper story (inset 3x3 bays, 9.6m x 9.6m)
    z2 = z_eave1 + 1.85
    h2 = 3.25
    up_pts = [-4.6, -1.6, 1.6, 4.6]
    for px in up_pts:
        for sy in (-1, 1):
            g.add_cyl((cx + px, cy + sy * 4.6, z2 + h2 * 0.5), 0.15, 0.14, h2, 10, "red_wood")
    for py in up_pts[1:-1]:
        for sx in (-1, 1):
            g.add_cyl((cx + sx * 4.6, cy + py, z2 + h2 * 0.5), 0.15, 0.14, h2, 10, "red_wood")
    g.add_box((cx, cy, z2 + h2 * 0.48), (9.0, 9.0, h2 * 0.94), "dark_wood")
    for side in (-1, 1):
        g.add_box((cx, cy + side * 4.6, z2 + h2 - 0.14), (9.5, 0.24, 0.28), "eave_paint")
        g.add_box((cx + side * 4.6, cy, z2 + h2 - 0.14), (0.24, 9.5, 0.28), "eave_paint")

    # Upper pyramidal cuanjianding roof converging to gilded finial
    z_eave2 = z2 + h2
    g.add_box((cx, cy, z_eave2 - 0.08), (11.2, 11.2, 0.14), "eave_paint")
    add_pyramidal_eave_ring(g, cx, cy, z_eave2, 6.2, 0.32, 4.10, ribs_per_side=9)
    # Gilded baoding finial
    z_apex = z_eave2 + 4.10
    g.add_box((cx, cy, z_apex + 0.08), (0.76, 0.76, 0.22), "roof_ridge")
    g.add_cyl((cx, cy, z_apex + 0.48), 0.34, 0.10, 0.70, 12, "gold")
    g.add_ico((cx, cy, z_apex + 0.92), 0.20, 1, "gold")

    # South plaque above lower front veranda center bay (clear of upper eave)
    add_plaque_mesh("Plaque_YuyueYuanfei", (cx, cy - 7.72, z_eave1 - 0.42), 2.35, 0.66, 0.0, "plaque_main", mats)


def add_small_hall(g, cx, cy, z_floor, bays, bay_w, depth, h_col, yaw=0.0):
    total_w = bays * bay_w
    # Build unrotated in helper if yaw == 0; here all auxiliary halls align orthographically
    hx, hy = total_w * 0.5, depth * 0.5
    for ix in range(bays + 1):
        px = cx - hx + ix * bay_w
        for sy in (-1, 1):
            g.add_cyl((px, cy + sy * hy, z_floor + h_col * 0.5), 0.13, 0.12, h_col, 8, "red_wood")
    g.add_box((cx, cy + hy - 0.14, z_floor + h_col * 0.5), (total_w - 0.2, 0.22, h_col), "wall_plaster")
    for sx in (-1, 1):
        g.add_box((cx + sx * (hx - 0.14), cy, z_floor + h_col * 0.5), (0.22, depth - 0.2, h_col), "wall_plaster")
    g.add_box((cx, cy - hy + 0.14, z_floor + h_col * 0.46), (total_w - 0.4, 0.12, h_col * 0.88), "dark_wood")
    g.add_box((cx, cy - hy, z_floor + h_col - 0.14), (total_w + 0.2, 0.22, 0.26), "eave_paint")
    add_rolled_xieshan_roof(g, cx, cy, z_floor + h_col, total_w, depth, ridge_h=2.05, over=0.80, ribs=9)
    _ = yaw


def add_winding_corridor(g, pts, z_floor, w=2.2, h_col=2.85):
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy)
        if length < 0.2:
            continue
        ang = math.atan2(dy, dx)
        ux, uy = math.cos(ang), math.sin(ang)
        nx, ny = -uy, ux
        mid_x, mid_y = (x0 + x1) * 0.5, (y0 + y1) * 0.5
        g.add_box((mid_x, mid_y, z_floor - 0.15), (length + 0.4, w + 0.2, 0.34), "stone_gray", rot_z=ang)
        n_bays = max(1, round(length / 2.6))
        for k in range(n_bays + 1):
            t = k / n_bays
            px, py = x0 + dx * t, y0 + dy * t
            for side in (-1, 1):
                g.add_cyl((px + nx * side * w * 0.42, py + ny * side * w * 0.42, z_floor + h_col * 0.5),
                          0.11, 0.10, h_col, 8, "red_wood")
        z_eave = z_floor + h_col
        hw = w * 0.5 + 0.32
        p_l0 = (x0 - nx * hw, y0 - ny * hw, z_eave)
        p_l1 = (x1 - nx * hw, y1 - ny * hw, z_eave)
        p_r0 = (x0 + nx * hw, y0 + ny * hw, z_eave)
        p_r1 = (x1 + nx * hw, y1 + ny * hw, z_eave)
        p_c0 = (x0, y0, z_eave + 0.85)
        p_c1 = (x1, y1, z_eave + 0.85)
        g.add_quad(p_l0, p_l1, p_c1, p_c0, "roof_tile")
        g.add_quad(p_r1, p_r0, p_c0, p_c1, "roof_tile")
        g.add_prism_bar((x0, y0, z_eave + 0.88), (x1, y1, z_eave + 0.88), 0.11, 0.13, "roof_ridge")


# ---------------------------------------------------------------------------
# 3. Winding Streams, Bridges, Compound & Landscape
# ---------------------------------------------------------------------------
def build_terrain_and_streams(mats):
    g = MeshGroup("Yuyue_Streams_Terrain", mats)

    # Bounded 90m x 90m terrain base & winding stream channel
    g.add_box((0.0, 0.0, -0.58), (90.0, 90.0, 0.16), "stream_bed")
    g.add_box((0.0, 0.0, -0.18), (89.6, 89.6, 0.06), "stream_water")

    # Central peninsula platform around main hall & east/west wings (clean non-overlapping slabs at z=0.30)
    g.add_box((0.0, 4.0, -0.14), (54.0, 32.0, 0.88), "grass_autumn")
    # South bank holding Chuanmiao Gate & Pucui Huanliu hall
    g.add_box((0.0, -28.0, -0.14), (72.0, 18.0, 0.88), "grass_autumn")
    # Outer East & West garden meadows leaving winding stream y=-19..-12 (clean x split at +/-28)
    g.add_box((-36.0, 14.0, -0.14), (16.0, 56.0, 0.88), "grass_autumn")
    g.add_box((36.0, 14.0, -0.14), (16.0, 56.0, 0.88), "grass_autumn")
    # North earthen mound ridge framing main hall (x: -28..+28 so zero overlap with E/W meadows!)
    g.add_box((0.0, 31.0, -0.14), (56.0, 22.0, 0.88), "grass_autumn")

    # Stone revetment coping along stream banks (z=0.36)
    g.add_box((0.0, -12.1, 0.06), (54.2, 0.7, 0.64), "stone_gray")
    g.add_box((0.0, -19.1, 0.06), (72.2, 0.7, 0.64), "stone_gray")
    g.add_box((-27.1, 4.0, 0.06), (0.7, 32.0, 0.64), "stone_gray")
    g.add_box((27.1, 4.0, 0.06), (0.7, 32.0, 0.64), "stone_gray")

    # Two light timber-and-stone flat footbridges across the south stream (y=-19..-12)
    for bx in (0.0, -17.5):
        g.add_box((bx, -15.6, 0.48), (3.2, 7.6, 0.24), "bridge_wood")
        for sx in (-1.45, 1.45):
            g.add_box((bx + sx, -15.6, 0.92), (0.12, 7.4, 0.08), "red_wood")
            for py in (-18.8, -16.7, -14.5, -12.4):
                g.add_box((bx + sx, py, 0.80), (0.14, 0.14, 0.72), "red_wood")
        g.add_box((bx, -10.8, 0.33), (3.4, 2.2, 0.06), "brick_path")
        g.add_box((bx, -20.6, 0.33), (3.4, 2.4, 0.06), "brick_path")

    # Gentle earthen garden mounds on north & south flanks
    mounds = [
        (-22.0, 28.0, -0.4, 10.5, 6.2, 3.6, 0.20),
        (20.0, 29.0, -0.4, 11.0, 6.8, 3.8, -0.25),
        (0.0, 32.5, -0.5, 15.0, 7.2, 4.4, 0.05),
        (-26.0, -30.5, -0.4, 9.5, 5.5, 2.8, 0.15),
    ]
    for hx, hy, hz, rx, ry, rz, rot in mounds:
        m = (
            Matrix.Translation(Vector((hx, hy, hz)))
            @ Matrix.Rotation(rot, 4, "Z")
            @ Matrix.Diagonal((rx, ry, rz, 1.0))
        )
        res = bmesh.ops.create_icosphere(g.bm, subdivisions=2, radius=1.0, matrix=m)
        mi = g._mi("earth_mound")
        vs = set(res["verts"])
        for f in g.bm.faces:
            if all(v in vs for v in f.verts):
                f.material_index = mi

    return g.finalize()


def build_compound(mats):
    g = MeshGroup("Yuyue_Compound", mats)

    # 1. Centerpiece 5x5 square double-eave pyramidal hall
    add_double_eave_square_hall(g, mats, cx=0.0, cy=0.0)

    # 2. East winding gallery & 3-bay Changguan Xuan (畅观轩)
    add_winding_corridor(g, [(9.8, 2.5), (14.5, 2.5), (14.5, 7.2), (19.0, 7.2)], z_floor=0.50)
    g.add_box((21.5, 7.2, 0.42), (10.2, 6.4, 0.24), "stone_gray")
    add_small_hall(g, 21.5, 7.2, 0.56, bays=3, bay_w=2.9, depth=5.0, h_col=3.1)
    add_plaque_mesh("Plaque_ChangguanXuan", (21.5, 4.52, 3.45), 1.85, 0.54, 0.0, "plaque_east", mats)

    # 3. West balustrade corridor & 3-bay Xishan Hall (溪山殿)
    add_winding_corridor(g, [(-9.8, 2.5), (-15.5, 2.5), (-15.5, -2.5), (-19.5, -2.5)], z_floor=0.50)
    g.add_box((-21.5, -2.5, 0.42), (9.8, 6.2, 0.24), "stone_gray")
    add_small_hall(g, -21.5, -2.5, 0.56, bays=3, bay_w=2.8, depth=4.8, h_col=3.0)

    # 4. South Bank: 3-bay Chuanmiao Gate (传妙宫门) & Pucui Huanliu (铺翠环流)
    g.add_box((0.0, -24.5, 0.42), (11.2, 6.2, 0.24), "stone_gray")
    add_small_hall(g, 0.0, -24.5, 0.56, bays=3, bay_w=3.0, depth=4.6, h_col=3.2)
    g.add_box((0.0, -28.6, 0.33), (3.8, 4.4, 0.06), "brick_path")

    # Pucui Huanliu west-south reverse hall
    g.add_box((-17.5, -25.0, 0.42), (9.8, 5.8, 0.24), "stone_gray")
    add_small_hall(g, -17.5, -25.0, 0.56, bays=3, bay_w=2.8, depth=4.6, h_col=3.0)

    # Courtyard compound enclosure walls (grey brick)
    g.add_box((-10.5, -24.5, 1.55), (9.2, 0.34, 2.5), "stone_gray")
    g.add_box((12.5, -24.5, 1.55), (13.2, 0.34, 2.5), "stone_gray")

    return g.finalize()


def build_landscape(mats):
    g = MeshGroup("Yuyue_Autumn_Landscape", mats)

    def add_tree(x, y, z0, foliage_mat, scale=1.0):
        g.add_cyl((x, y, z0 + 2.0 * scale), 0.26 * scale, 0.15 * scale, 4.0 * scale, 7, "bark")
        for dx, dy, dz, rad in [(0.0, 0.0, 4.5, 2.1), (-1.1, 0.7, 3.8, 1.5), (1.1, -0.6, 3.9, 1.6)]:
            g.add_ico((x + dx * scale, y + dy * scale, z0 + dz * scale), rad * scale, 1,
                      foliage_mat, (1.15, 1.1, 0.85))

    trees = [
        (-22.0, 14.0, 0.30, "pine_foliage", 1.25),
        (-15.0, 21.0, 0.30, "pine_foliage", 1.15),
        (16.0, 21.0, 0.30, "pine_foliage", 1.20),
        (24.0, 16.0, 0.30, "autumn_maple", 1.10),
        (24.5, -6.5, 0.30, "willow_foliage", 1.05),
        (-11.0, -10.5, 0.30, "willow_foliage", 1.00),
        (10.5, -10.5, 0.30, "willow_foliage", 1.05),
        (-31.5, -2.0, 0.30, "pine_foliage", 1.18),
        (32.0, -3.0, 0.30, "autumn_maple", 1.12),
        (-9.0, -29.0, 0.30, "willow_foliage", 1.05),
        (10.0, -29.0, 0.30, "pine_foliage", 1.10),
    ]
    for x, y, z0, fmat, s in trees:
        add_tree(x, y, z0, fmat, s)

    rocks = [
        (-13.5, -9.8, 0.72, 1.15),
        (13.5, -9.8, 0.72, 1.20),
        (-24.8, 9.5, 0.82, 1.35),
        (24.5, 13.0, 0.80, 1.30),
        (15.0, -21.0, 0.68, 1.05),
    ]
    for rx, ry, rz, rr in rocks:
        g.add_ico((rx, ry, rz), rr, 1, "rock_taihu", (1.25, 0.95, 0.88))
        g.add_ico((rx + 0.9, ry - 0.5, rz * 0.7), rr * 0.62, 1, "rock_taihu", (1.1, 0.9, 0.8))

    return g.finalize()


def build_hero_backdrop(mats):
    g = MeshGroup("Hero_Distant_Backdrop", mats)
    g.add_box((0.0, 0.0, -0.24), (720.0, 720.0, 0.04), "stream_water")
    g.add_box((20.0, 220.0, -0.18), (1050.0, 340.0, 0.16), "distant_ground")
    hills = [
        (150.0, 320.0, -6.0, 230.0, 105.0, 34.0, 0.22),
        (350.0, 240.0, -6.0, 210.0, 95.0, 30.0, -0.25),
        (-140.0, 360.0, -6.0, 240.0, 105.0, 36.0, 0.38),
    ]
    for hx, hy, hz, rx, ry, rz, rot in hills:
        m = (
            Matrix.Translation(Vector((hx, hy, hz)))
            @ Matrix.Rotation(rot, 4, "Z")
            @ Matrix.Diagonal((rx, ry, rz, 1.0))
        )
        res = bmesh.ops.create_icosphere(g.bm, subdivisions=3, radius=1.0, matrix=m)
        mi = g._mi("distant_hills")
        vs = set(res["verts"])
        for f in g.bm.faces:
            if all(v in vs for v in f.verts):
                f.material_index = mi
    return g.finalize()


def setup_cycles(samples=36):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            if any(d.type != "CPU" for d in prefs.devices):
                for d in prefs.devices:
                    d.use = True
                scene.cycles.device = "GPU"
                break
        except Exception:
            pass
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 3
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.0


def setup_hero_world():
    world = bpy.data.worlds.new("EarlyAutumn_Sky")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_disc = True
    sky.sun_elevation = math.radians(20.0)
    sky.sun_rotation = math.radians(146.0)
    sky.air_density = 1.15
    sky.aerosol_density = 1.10
    sky.ozone_density = 1.25
    bg.inputs["Strength"].default_value = 0.17
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def setup_studio_world():
    world = bpy.data.worlds.new("Studio_WarmIvory")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.95, 0.94, 0.92, 1.0)
    bg.inputs["Strength"].default_value = 0.55
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    sun_data = bpy.data.lights.new("Studio_Sun", type="SUN")
    sun_data.energy = 3.2
    sun_data.angle = math.radians(2.5)
    sun_data.color = (1.0, 0.96, 0.90)
    sun_obj = bpy.data.objects.new("Studio_Sun", sun_data)
    bpy.context.collection.objects.link(sun_obj)
    sun_obj.rotation_euler = (math.radians(46.0), math.radians(14.0), math.radians(-38.0))
    return sun_obj


def add_camera(name, loc, target, lens=34.0, ortho_scale=None):
    cam_data = bpy.data.cameras.new(name)
    if ortho_scale is not None:
        cam_data.type = "ORTHO"
        cam_data.ortho_scale = ortho_scale
    else:
        cam_data.type = "PERSP"
        cam_data.lens = lens
    cam_data.clip_start = 0.2
    cam_data.clip_end = 1600.0
    cam_obj = bpy.data.objects.new(name, cam_data)
    bpy.context.collection.objects.link(cam_obj)
    cam_obj.location = Vector(loc)
    direction = Vector(target) - Vector(loc)
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return cam_obj


def convert_png_to_webp(png_path, webp_path, quality=90, bg_rgb=None):
    if bg_rgb is None:
        code = (
            "from PIL import Image; "
            f"im = Image.open({str(png_path)!r}).convert('RGB'); "
            f"im.save({str(webp_path)!r}, 'WEBP', quality={quality}, method=6)"
        )
    else:
        r, g, b = bg_rgb
        code = (
            "from PIL import Image; "
            f"fg = Image.open({str(png_path)!r}).convert('RGBA'); "
            f"bg = Image.new('RGBA', fg.size, ({r}, {g}, {b}, 255)); "
            "out = Image.alpha_composite(bg, fg).convert('RGB'); "
            f"out.save({str(webp_path)!r}, 'WEBP', quality={quality}, method=6)"
        )
    subprocess.run(["python3", "-c", code], check=True)
    os.remove(png_path)


def export_glb():
    bpy.ops.export_scene.gltf(
        filepath=str(GLB_PATH),
        export_format="GLB",
        export_yup=True,
        export_apply=True,
        export_draco_mesh_compression_enable=False,
        export_materials="EXPORT",
        export_cameras=False,
        export_lights=False,
    )
    size_mb = GLB_PATH.stat().st_size / (1024 * 1024)
    tris = sum(len(o.data.polygons) * 2 for o in bpy.data.objects if o.type == "MESH")
    print(f"[EXPORT] {GLB_PATH.name}: {size_mb:.2f} MB ({GLB_PATH.stat().st_size} bytes, ~{tris} tris)")


def main():
    clear_scene()
    p_main = generate_plaque_texture("plaque_yuyue.png", ["飞", "鸢", "跃", "鱼"])
    p_east = generate_plaque_texture("plaque_changguan.png", ["轩", "观", "畅"])
    mats = build_materials(p_main, p_east)

    build_terrain_and_streams(mats)
    build_compound(mats)
    build_landscape(mats)

    export_glb()

    backdrop = build_hero_backdrop(mats)
    setup_cycles(samples=36)
    setup_hero_world()

    scene = bpy.context.scene
    scene.render.resolution_x = 2940
    scene.render.resolution_y = 1912
    scene.render.resolution_percentage = 100

    cam_hero = add_camera("Cam_Hero", (-36.0, -68.0, 29.0), (0.0, -2.0, 4.2), lens=33.0)
    scene.camera = cam_hero
    tmp_hero = RENDERS_DIR / "_tmp_hero.png"
    scene.render.filepath = str(tmp_hero)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_hero, RENDERS_DIR / "yuyueyuanfei-hero.webp", quality=90)

    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))

    bpy.data.objects.remove(backdrop, do_unlink=True)
    setup_studio_world()
    setup_cycles(samples=28)
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1200

    cam_front = add_camera("Cam_Front", (0.0, -140.0, 7.5), (0.0, 0.0, 5.5), ortho_scale=106.0)
    scene.camera = cam_front
    tmp_front = RENDERS_DIR / "_tmp_front.png"
    scene.render.filepath = str(tmp_front)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_front, RENDERS_DIR / "yuyueyuanfei-front.webp", quality=88, bg_rgb=(242, 239, 233))

    cam_side = add_camera("Cam_Side", (-140.0, 0.0, 7.5), (0.0, 0.0, 5.5), ortho_scale=108.0)
    scene.camera = cam_side
    tmp_side = RENDERS_DIR / "_tmp_side.png"
    scene.render.filepath = str(tmp_side)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_side, RENDERS_DIR / "yuyueyuanfei-side.webp", quality=88, bg_rgb=(242, 239, 233))

    cam_obl = add_camera("Cam_Oblique", (-68.0, -82.0, 60.0), (0.0, -2.0, 3.0), ortho_scale=124.0)
    scene.camera = cam_obl
    tmp_obl = RENDERS_DIR / "_tmp_oblique.png"
    scene.render.filepath = str(tmp_obl)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_obl, RENDERS_DIR / "yuyueyuanfei-oblique.webp", quality=88, bg_rgb=(242, 239, 233))

    print("[DONE] Yuyue Yuanfei 3D assets rendered successfully!")


if __name__ == "__main__":
    main()
