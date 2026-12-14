#!/usr/bin/env python3
"""
Blender 5.3.1 Full-Environment Parametric Restoration Script
Scene: 圆明园 · 廓然大公 (Kuoran Dagong / Shuanghe Zhai, Yuanmingyuan)
Historical Basis:
  - 1744 Imperial Silk Album 《圆明园四十景图咏·廓然大公》
  - National Library of China & Palace Museum Yangshi Lei plans & Tangyang (《廓然大公/双鹤斋》)
  - 《钦定日下旧闻考》: Wuxi Jichang Yuan-inspired central inner lake, 7-bay Main Hall Kuoran Dagong
    with lakeside boat pier terrace, south 5-bay dual-ridge Shuanghe Zhai courtyard, west crescent
    covered bridge Guiyue Qiao (规月桥), northwest 2-story Yingshan Lou (影山楼), east rockeries & pavilion.
Outputs (relative to --out-dir or script directory):
  - kuorandagong.glb (uncompressed core glTF 2.0, metric Y-up, <= 7 MB)
  - renders/kuorandagong-hero.webp    (2940x1912, crisp early-autumn lakeside afternoon)
  - renders/kuorandagong-front.webp   (1920x1200, #F2EFE9 studio ortho - South facade)
  - renders/kuorandagong-side.webp    (1920x1200, #F2EFE9 studio ortho - West side)
  - renders/kuorandagong-oblique.webp (1920x1200, #F2EFE9 studio oblique)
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
    parser = argparse.ArgumentParser(description="Build Kuoran Dagong 3D scene")
    parser.add_argument("--out-dir", type=str, default=None, help="Output directory")
    return parser.parse_args(argv)


ARGS = parse_args()
OUT_DIR = Path(ARGS.out_dir).resolve() if ARGS.out_dir else Path(__file__).resolve().parent
OUT_DIR.mkdir(parents=True, exist_ok=True)
RENDERS_DIR = OUT_DIR / "renders"
TEX_DIR = OUT_DIR / "textures"
RENDERS_DIR.mkdir(parents=True, exist_ok=True)
TEX_DIR.mkdir(parents=True, exist_ok=True)
GLB_PATH = OUT_DIR / "kuorandagong.glb"
BLEND_PATH = OUT_DIR / "圆明园廓然大公_全环境_v01.blend"

random.seed(173906)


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
        font = ImageFont.truetype(fp, 134, index=idx)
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


def build_materials(p_main, p_south, p_tower):
    return {
        "stone_gray": make_mat("StoneGray", (0.42, 0.41, 0.38), roughness=0.78),
        "marble": make_mat("WhiteMarble", (0.78, 0.77, 0.74), roughness=0.56),
        "brick_court": make_mat("BrickCourt", (0.36, 0.35, 0.33), roughness=0.82),
        "brick_path": make_mat("BrickPath", (0.47, 0.44, 0.40), roughness=0.76),
        "wall_plaster": make_mat("WallPlaster", (0.72, 0.70, 0.65), roughness=0.80),
        "red_wood": make_mat("VermilionTimber", (0.44, 0.075, 0.055), roughness=0.45, coat=0.18),
        "dark_wood": make_mat("DarkTimber", (0.15, 0.09, 0.055), roughness=0.52),
        "eave_paint": make_mat("EaveQingLv", (0.09, 0.22, 0.24), roughness=0.52),
        "roof_tile": make_mat("GreyRoofTile", (0.135, 0.145, 0.165), roughness=0.58),
        "roof_ridge": make_mat("GreyRidge", (0.22, 0.23, 0.25), roughness=0.54),
        "gold": make_mat("GiltBronze", (0.78, 0.58, 0.17), roughness=0.26, metallic=0.88),
        "lake_water": make_mat("InnerLakeWater", (0.045, 0.17, 0.155), roughness=0.05, coat=0.82),
        "lake_bed": make_mat("LakeBed", (0.14, 0.15, 0.12), roughness=0.92),
        "grass_autumn": make_mat("GrassEarlyAutumn", (0.15, 0.26, 0.095), roughness=0.88),
        "earth_mound": make_mat("JichangSlope", (0.17, 0.25, 0.10), roughness=0.90),
        "rock_taihu": make_mat("RockTaihu", (0.37, 0.35, 0.33), roughness=0.85),
        "bark": make_mat("TreeBark", (0.20, 0.14, 0.095), roughness=0.88),
        "pine_foliage": make_mat("PineFoliage", (0.075, 0.20, 0.085), roughness=0.78),
        "willow_foliage": make_mat("WillowFoliage", (0.18, 0.30, 0.10), roughness=0.76),
        "autumn_maple": make_mat("AutumnMaple", (0.58, 0.18, 0.085), roughness=0.74),
        "distant_ground": make_mat("DistantGround", (0.15, 0.20, 0.10), roughness=0.92),
        "distant_hills": make_mat("DistantHills", (0.18, 0.23, 0.18), roughness=0.90),
        "plaque_main": make_plaque_mat("Plaque_Kuoran", p_main),
        "plaque_south": make_plaque_mat("Plaque_Shuanghe", p_south),
        "plaque_tower": make_plaque_mat("Plaque_Yingshan", p_tower),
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
def add_rolled_xieshan_roof(g, cx, cy, z_eave, span_x, span_y, ridge_h, over=0.95, ribs=13):
    hx, hy = span_x * 0.5 + over, span_y * 0.5 + over
    rx = max(1.0, span_x * 0.5 - 1.35)
    ry_top = 0.45
    g.add_box((cx, cy, z_eave - 0.12), (span_x + over * 1.3, span_y + over * 1.3, 0.16), "eave_paint")

    def rz(t):
        return z_eave + ridge_h * (1.0 - (1.0 - t) ** 1.62)

    for side in (-1, 1):
        for k in range(5):
            t0, t1 = k / 5.0, (k + 1) / 5.0
            y0 = cy + side * (hy * (1.0 - t0) + ry_top * t0)
            y1 = cy + side * (hy * (1.0 - t1) + ry_top * t1)
            x0 = hx * (1.0 - t0) + rx * t0
            x1 = hx * (1.0 - t1) + rx * t1
            z0, z1 = rz(t0), rz(t1)
            pts = [(cx - x0, y0, z0), (cx + x0, y0, z0), (cx + x1, y1, z1), (cx - x1, y1, z1)]
            g.add_quad(*(pts if side < 0 else (pts[1], pts[0], pts[3], pts[2])), "roof_tile")
        for i in range(ribs):
            fx = -0.92 + 1.84 * i / max(1, ribs - 1)
            g.add_prism_bar(
                (cx + fx * hx * 0.96, cy + side * hy * 0.96, z_eave + 0.04),
                (cx + fx * rx * 0.96, cy + side * ry_top, z_eave + ridge_h + 0.04),
                0.065, 0.065, "roof_ridge",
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


def add_hall_block(g, cx, cy, z_floor, bays, bay_w, depth, h_col):
    total_w = bays * bay_w
    hx, hy = total_w * 0.5, depth * 0.5
    for ix in range(bays + 1):
        px = cx - hx + ix * bay_w
        for sy in (-1, 1):
            g.add_cyl((px, cy + sy * hy, z_floor + h_col * 0.5), 0.15, 0.14, h_col, 9, "red_wood")
    g.add_box((cx, cy + hy - 0.15, z_floor + h_col * 0.5), (total_w - 0.2, 0.24, h_col), "wall_plaster")
    for sx in (-1, 1):
        g.add_box((cx + sx * (hx - 0.15), cy, z_floor + h_col * 0.5), (0.24, depth - 0.2, h_col), "wall_plaster")
    y_fac = cy - hy + 0.14
    for ix in range(bays):
        bx = cx - hx + (ix + 0.5) * bay_w
        if abs(ix - bays * 0.5 + 0.5) <= 1.0:
            g.add_box((bx, y_fac, z_floor + h_col * 0.45), (bay_w - 0.30, 0.12, h_col * 0.86), "dark_wood")
        else:
            g.add_box((bx, y_fac, z_floor + 0.65), (bay_w - 0.28, 0.18, 1.22), "wall_plaster")
            g.add_box((bx, y_fac, z_floor + 2.10), (bay_w - 0.30, 0.12, 1.50), "dark_wood")
    g.add_box((cx, cy - hy, z_floor + h_col - 0.15), (total_w + 0.2, 0.24, 0.28), "eave_paint")


def add_square_pavilion(g, cx, cy, z0, radius=2.5, h_col=3.0):
    g.add_box((cx, cy, z0 - 0.14), (radius * 2.3, radius * 2.3, 0.34), "stone_gray")
    r_col = radius * 0.72
    for sx in (-1, 1):
        for sy in (-1, 1):
            g.add_cyl((cx + sx * r_col, cy + sy * r_col, z0 + h_col * 0.5), 0.13, 0.12, h_col, 9, "red_wood")
    z_eave = z0 + h_col
    g.add_box((cx, cy, z_eave - 0.10), (radius * 2.1, radius * 2.1, 0.18), "eave_paint")
    r_out = radius * 1.25
    apex = (cx, cy, z_eave + 2.55)
    corners = [
        (cx - r_out, cy - r_out, z_eave),
        (cx + r_out, cy - r_out, z_eave),
        (cx + r_out, cy + r_out, z_eave),
        (cx - r_out, cy + r_out, z_eave),
    ]
    for i in range(4):
        p0, p1 = corners[i], corners[(i + 1) % 4]
        g.add_quad(p0, p1, apex, apex, "roof_tile")
        g.add_prism_bar(p0, apex, 0.12, 0.12, "roof_ridge")
    g.add_cyl((cx, cy, z_eave + 2.80), 0.22, 0.08, 0.45, 10, "gold")
    g.add_ico((cx, cy, z_eave + 3.08), 0.14, 1, "gold")


def add_guiyue_crescent_bridge(g, ox=-14.5, oy=1.5):
    """规月桥: Crescent-arched stone-and-timber covered corridor bridge spanning west bay."""
    # Curved span from south shore (-12.5, -5.0) bowing west around (-20.0, +1.5) to north shore (-14.5, +8.5)
    r_arc = 7.6
    angles = [math.radians(a) for a in range(118, 243, 18)]  # bows toward -X (West) cleanly!
    # Wait: cos(180)=-1 (-X), sin(120)>0 (+Y north shore), sin(240)<0 (-Y south shore)!
    for k in range(len(angles) - 1):
        a0, a1 = angles[k], angles[k + 1]
        t0, t1 = k / (len(angles) - 1), (k + 1) / (len(angles) - 1)
        z0 = 0.42 + 1.25 * math.sin(t0 * math.pi)
        z1 = 0.42 + 1.25 * math.sin(t1 * math.pi)

        def bpt(r, ang, z):
            return (ox + r * math.cos(ang), oy + r * math.sin(ang), z)

        # Stone deck & side spandrels
        g.add_quad(bpt(r_arc - 1.35, a0, z0), bpt(r_arc + 1.35, a0, z0),
                   bpt(r_arc + 1.35, a1, z1), bpt(r_arc - 1.35, a1, z1), "marble")
        g.add_quad(bpt(r_arc + 1.35, a0, -0.25), bpt(r_arc + 1.35, a1, -0.25),
                   bpt(r_arc + 1.35, a1, z1), bpt(r_arc + 1.35, a0, z0), "stone_gray")
        g.add_quad(bpt(r_arc - 1.35, a1, -0.25), bpt(r_arc - 1.35, a0, -0.25),
                   bpt(r_arc - 1.35, a0, z0), bpt(r_arc - 1.35, a1, z1), "stone_gray")
        # Low balustrade sides
        for r_rail in (r_arc - 1.25, r_arc + 1.25):
            g.add_quad(bpt(r_rail, a0, z0), bpt(r_rail, a1, z1),
                       bpt(r_rail, a1, z1 + 0.65), bpt(r_rail, a0, z0 + 0.65), "red_wood")
        # Curved covered corridor roof ("上置行廊又似舟")
        ze0, ze1 = z0 + 2.65, z1 + 2.65
        zc0, zc1 = ze0 + 0.92, ze1 + 0.92
        g.add_quad(bpt(r_arc - 1.65, a0, ze0), bpt(r_arc - 1.65, a1, ze1),
                   bpt(r_arc, a1, zc1), bpt(r_arc, a0, zc0), "roof_tile")
        g.add_quad(bpt(r_arc + 1.65, a1, ze1), bpt(r_arc + 1.65, a0, ze0),
                   bpt(r_arc, a0, zc0), bpt(r_arc, a1, zc1), "roof_tile")
        g.add_prism_bar(bpt(r_arc, a0, zc0 + 0.05), bpt(r_arc, a1, zc1 + 0.05), 0.12, 0.14, "roof_ridge")

    for k, ang in enumerate(angles):
        t = k / (len(angles) - 1)
        zk = 0.42 + 1.25 * math.sin(t * math.pi)
        for r_col in (r_arc - 1.15, r_arc + 1.15):
            g.add_cyl((ox + r_col * math.cos(ang), oy + r_col * math.sin(ang), zk + 1.32),
                      0.11, 0.10, 2.65, 8, "red_wood")


def add_yingshan_lou(g, mats, cx=-22.5, cy=14.0):
    """影山楼: Two-story 3-bay lakeside pavilion overlooking the inner lake reflections."""
    bays, bay_w, depth = 3, 2.8, 5.4
    total_w = bays * bay_w
    hx, hy = total_w * 0.5, depth * 0.5
    g.add_box((cx, cy, 0.55), (total_w + 2.2, depth + 2.2, 0.50), "stone_gray")
    z1, h1 = 0.82, 3.1
    for ix in range(bays + 1):
        px = cx - hx + ix * bay_w
        for sy in (-1, 1):
            g.add_cyl((px, cy + sy * hy, z1 + h1 * 0.5), 0.13, 0.12, h1, 8, "red_wood")
    g.add_box((cx, cy + hy - 0.14, z1 + h1 * 0.5), (total_w - 0.2, 0.22, h1), "wall_plaster")
    for sx in (-1, 1):
        g.add_box((cx + sx * (hx - 0.14), cy, z1 + h1 * 0.5), (0.22, depth - 0.2, h1), "wall_plaster")
    g.add_box((cx, cy - hy + 0.14, z1 + h1 * 0.45), (total_w - 0.4, 0.12, h1 * 0.85), "dark_wood")
    z2, h2 = z1 + h1 + 0.16, 2.8
    g.add_box((cx, cy, z2 - 0.08), (total_w + 1.4, depth + 1.4, 0.20), "eave_paint")
    for ix in range(bays + 1):
        px = cx - hx + ix * bay_w
        for sy in (-1, 1):
            g.add_cyl((px, cy + sy * hy, z2 + h2 * 0.5), 0.12, 0.11, h2, 8, "red_wood")
    g.add_box((cx, cy + hy - 0.14, z2 + h2 * 0.5), (total_w - 0.2, 0.20, h2), "wall_plaster")
    for sx in (-1, 1):
        g.add_box((cx + sx * (hx - 0.14), cy, z2 + h2 * 0.5), (0.20, depth - 0.2, h2), "wall_plaster")
    g.add_box((cx, cy - hy + 0.14, z2 + h2 * 0.45), (total_w - 0.4, 0.12, h2 * 0.85), "dark_wood")
    add_rolled_xieshan_roof(g, cx, cy, z2 + h2, total_w, depth, ridge_h=2.05, over=0.80, ribs=9)
    add_plaque_mesh("Plaque_Yingshan", (cx, cy - hy - 0.16, z2 + h2 - 0.25), 1.85, 0.54, 0.0, "plaque_tower", mats)


# ---------------------------------------------------------------------------
# 3. Inner Lake, Compound & Jichang-Style Landscape
# ---------------------------------------------------------------------------
def build_lake_and_terrain(mats):
    g = MeshGroup("Kuoran_Lake_Terrain", mats)

    # Bounded 92m x 92m site with central Jichang-inspired inner lake
    g.add_box((0.0, 0.0, -0.58), (92.0, 92.0, 0.16), "lake_bed")
    g.add_box((0.0, 0.0, -0.18), (91.6, 91.6, 0.06), "lake_water")

    # Clean non-overlapping perimeter shores around central lake (lake occupies x: -16..+20, y: -3..+24)
    # South main palace ground (x: -46..+46, y: -46..-3)
    g.add_box((0.0, -24.5, -0.14), (92.0, 43.0, 0.88), "grass_autumn")
    # West shore holding Yingshan Lou & rock slopes (x: -46..-16, y: -3..+46)
    g.add_box((-31.0, 21.5, -0.14), (30.0, 49.0, 0.88), "grass_autumn")
    # East shore holding Jichang rockery & Qixiu Ting pavilion (x: +20..+46, y: -3..+46)
    g.add_box((33.0, 21.5, -0.14), (26.0, 49.0, 0.88), "grass_autumn")
    # North shore enclosing inner lake (x: -16..+20, y: +24..+46)
    g.add_box((2.0, 35.0, -0.14), (36.0, 22.0, 0.88), "grass_autumn")

    # Stone revetments along lake edges
    g.add_box((2.0, -3.1, 0.06), (36.4, 0.7, 0.64), "stone_gray")
    g.add_box((2.0, 24.1, 0.06), (36.4, 0.7, 0.64), "stone_gray")
    g.add_box((-16.1, 10.5, 0.06), (0.7, 27.0, 0.64), "stone_gray")
    g.add_box((20.1, 10.5, 0.06), (0.7, 27.0, 0.64), "stone_gray")

    # Gentle north-west & east earthen slopes
    for hx, hy, hz, rx, ry, rz, rot in [
        (-28.0, 29.0, -0.3, 12.0, 7.5, 4.2, 0.22),
        (2.0, 35.5, -0.4, 15.0, 7.2, 4.0, -0.12),
        (33.0, 25.0, -0.3, 10.5, 8.0, 3.8, 0.30),
    ]:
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
    g = MeshGroup("Kuoran_Palace_Compound", mats)

    # 1. Kuoran Dagong Main Hall (廓然大公殿) — 7 bays (x=2.0, y=-9.5) on north lakeside terrace
    g.add_box((2.0, -9.5, 0.60), (26.6, 12.8, 0.62), "stone_gray")
    g.add_box((2.0, -9.5, 0.93), (26.0, 12.2, 0.06), "brick_court")
    # Waterside northern terrace & marble boat pier projecting over lake edge (y=-3.0..+0.8)
    g.add_box((2.0, -1.2, 0.36), (12.0, 4.4, 0.64), "marble")
    for sx in (-5.6, 5.6):
        g.add_box((2.0 + sx, -1.2, 1.05), (0.14, 4.2, 0.72), "marble")
    add_hall_block(g, 2.0, -9.5, 0.96, bays=7, bay_w=3.2, depth=9.2, h_col=4.2)
    add_rolled_xieshan_roof(g, 2.0, -9.5, 5.16, 22.4, 9.2, ridge_h=3.15, over=1.05, ribs=15)
    add_plaque_mesh("Plaque_Kuoran", (2.0, -14.32, 4.82), 2.35, 0.68, 0.0, "plaque_main", mats)

    # 2. South Courtyard & Shuanghe Zhai (双鹤斋) — 5-bay dual-ridge hall (x=2.0, y=-24.5)
    g.add_box((2.0, -17.0, 0.44), (20.0, 6.2, 0.30), "brick_court")
    g.add_box((2.0, -24.5, 0.56), (20.2, 11.4, 0.54), "stone_gray")
    g.add_box((2.0, -24.5, 0.85), (19.6, 10.8, 0.06), "brick_court")
    add_hall_block(g, 2.0, -24.5, 0.88, bays=5, bay_w=3.2, depth=8.8, h_col=3.8)
    add_rolled_xieshan_roof(g, 2.0, -22.3, 4.68, 16.0, 4.8, ridge_h=2.10, over=0.85, ribs=11)
    add_rolled_xieshan_roof(g, 2.0, -26.7, 4.68, 16.0, 4.8, ridge_h=2.10, over=0.85, ribs=11)
    add_plaque_mesh("Plaque_Shuanghe", (2.0, -29.12, 4.35), 2.15, 0.62, 0.0, "plaque_south", mats)
    # South forecourt promenade
    g.add_box((2.0, -36.5, 0.33), (4.2, 12.2, 0.06), "brick_path")

    # Side covered corridors enclosing court between Kuoran Dagong & Shuanghe Zhai
    for sx in (-1, 1):
        cx = 2.0 + sx * 10.2
        g.add_box((cx, -17.0, 0.50), (2.2, 6.5, 0.42), "stone_gray")
        for py in (-19.6, -17.0, -14.4):
            g.add_cyl((cx - 0.85, py, 2.2), 0.11, 0.10, 2.8, 8, "red_wood")
            g.add_cyl((cx + 0.85, py, 2.2), 0.11, 0.10, 2.8, 8, "red_wood")
        g.add_quad((cx - 1.35, -20.2, 3.60), (cx - 1.35, -13.8, 3.60), (cx, -13.8, 4.45), (cx, -20.2, 4.45), "roof_tile")
        g.add_quad((cx + 1.35, -13.8, 3.60), (cx + 1.35, -20.2, 3.60), (cx, -20.2, 4.45), (cx, -13.8, 4.45), "roof_tile")
        g.add_prism_bar((cx, -20.2, 4.50), (cx, -13.8, 4.50), 0.11, 0.13, "roof_ridge")

    # 3. West Guiyue Qiao crescent covered bridge (规月桥)
    add_guiyue_crescent_bridge(g, ox=-14.5, oy=1.5)

    # 4. Northwest Yingshan Lou 2-story pavilion (影山楼)
    add_yingshan_lou(g, mats, cx=-22.5, cy=14.0)

    # 5. East Shore Qixiu Ting lakeside pavilion (启秀亭)
    add_square_pavilion(g, 27.5, 9.0, 0.36, radius=2.5, h_col=3.0)

    return g.finalize()


def build_landscape(mats):
    g = MeshGroup("Kuoran_Jichang_Landscape", mats)

    def add_tree(x, y, z0, fmat, scale=1.0):
        g.add_cyl((x, y, z0 + 2.0 * scale), 0.26 * scale, 0.15 * scale, 4.0 * scale, 7, "bark")
        for dx, dy, dz, rad in [(0.0, 0.0, 4.6, 2.1), (-1.1, 0.7, 3.9, 1.5), (1.1, -0.6, 4.0, 1.6)]:
            g.add_ico((x + dx * scale, y + dy * scale, z0 + dz * scale), rad * scale, 1,
                      fmat, (1.15, 1.1, 0.88))

    trees = [
        (-26.5, -4.0, 0.30, "willow_foliage", 1.15),
        (-28.0, 6.0, 0.30, "pine_foliage", 1.25),
        (-16.0, 26.5, 0.30, "autumn_maple", 1.10),
        (10.0, 28.5, 0.30, "pine_foliage", 1.20),
        (24.5, 20.5, 0.30, "autumn_maple", 1.15),
        (29.0, 1.5, 0.30, "willow_foliage", 1.05),
        (22.0, -14.0, 0.30, "pine_foliage", 1.15),
        (-14.5, -20.0, 0.30, "willow_foliage", 1.05),
        (-12.0, -34.0, 0.30, "pine_foliage", 1.10),
        (14.5, -34.0, 0.30, "autumn_maple", 1.08),
    ]
    for x, y, z0, fmat, s in trees:
        add_tree(x, y, z0, fmat, s)

    # Jichang-style sculpted Taihu rockery hills along east and west shores
    rocks = [
        (24.5, 14.5, 1.15, 1.85),
        (26.8, 16.5, 1.55, 2.10),
        (23.2, -3.5, 0.85, 1.35),
        (-19.0, 21.0, 0.95, 1.45),
        (-15.5, -11.5, 0.80, 1.25),
    ]
    for rx, ry, rz, rr in rocks:
        g.add_ico((rx, ry, rz), rr, 1, "rock_taihu", (1.25, 0.95, 0.90))
        g.add_ico((rx + 1.0, ry - 0.6, rz * 0.7), rr * 0.65, 1, "rock_taihu", (1.1, 0.9, 0.85))

    return g.finalize()


def build_hero_backdrop(mats):
    g = MeshGroup("Hero_Distant_Backdrop", mats)
    g.add_box((0.0, 0.0, -0.24), (720.0, 720.0, 0.04), "lake_water")
    g.add_box((20.0, 220.0, -0.18), (1050.0, 320.0, 0.16), "distant_ground")
    hills = [
        (140.0, 320.0, -6.0, 230.0, 105.0, 34.0, 0.25),
        (360.0, 220.0, -6.0, 210.0, 95.0, 30.0, -0.20),
        (-140.0, 360.0, -6.0, 240.0, 110.0, 36.0, 0.35),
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
    sky.sun_rotation = math.radians(144.0)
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
    p_main = generate_plaque_texture("plaque_kuoran.png", ["公", "大", "然", "廓"])
    p_south = generate_plaque_texture("plaque_shuanghe.png", ["斋", "鹤", "双"])
    p_tower = generate_plaque_texture("plaque_yingshan.png", ["楼", "山", "影"])
    mats = build_materials(p_main, p_south, p_tower)

    build_lake_and_terrain(mats)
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

    cam_hero = add_camera("Cam_Hero", (-46.0, -68.0, 30.0), (1.0, -2.0, 3.0), lens=32.0)
    scene.camera = cam_hero
    tmp_hero = RENDERS_DIR / "_tmp_hero.png"
    scene.render.filepath = str(tmp_hero)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_hero, RENDERS_DIR / "kuorandagong-hero.webp", quality=90)

    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))

    bpy.data.objects.remove(backdrop, do_unlink=True)
    setup_studio_world()
    setup_cycles(samples=28)
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1200

    cam_front = add_camera("Cam_Front", (0.0, -140.0, 6.5), (0.0, -2.0, 4.5), ortho_scale=110.0)
    scene.camera = cam_front
    tmp_front = RENDERS_DIR / "_tmp_front.png"
    scene.render.filepath = str(tmp_front)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_front, RENDERS_DIR / "kuorandagong-front.webp", quality=88, bg_rgb=(242, 239, 233))

    cam_side = add_camera("Cam_Side", (-140.0, -2.0, 6.5), (0.0, -2.0, 4.5), ortho_scale=112.0)
    scene.camera = cam_side
    tmp_side = RENDERS_DIR / "_tmp_side.png"
    scene.render.filepath = str(tmp_side)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_side, RENDERS_DIR / "kuorandagong-side.webp", quality=88, bg_rgb=(242, 239, 233))

    cam_obl = add_camera("Cam_Oblique", (-70.0, -84.0, 60.0), (0.0, -2.0, 2.5), ortho_scale=126.0)
    scene.camera = cam_obl
    tmp_obl = RENDERS_DIR / "_tmp_oblique.png"
    scene.render.filepath = str(tmp_obl)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_obl, RENDERS_DIR / "kuorandagong-oblique.webp", quality=88, bg_rgb=(242, 239, 233))

    print("[DONE] Kuoran Dagong 3D assets rendered successfully!")


if __name__ == "__main__":
    main()
