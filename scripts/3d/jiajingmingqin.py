#!/usr/bin/env python3
"""
Blender 5.3.1 Full-Environment Parametric Restoration Script
Scene: 圆明园 · 夹镜鸣琴 (Jiajing Mingqin, Yuanmingyuan)
Historical Basis:
  - 1744 Imperial Silk Album 《圆明园四十景图咏·夹镜鸣琴》
  - National Library of China Yangshi Lei 《夹镜鸣琴亭平面图》 & Daoguang repair archives
  - 《钦定日下旧闻考》: South shore of Fu Hai ("两水夹明镜，双桥落彩虹") ->
    Single-arch marble Rainbow Bridge spanned at mid-arc by open double-eave square pyramidal pavilion
    「夹镜鸣琴」 (RTL plaque 「琴鸣镜夹」), East rocky waterfall cascade ("鸣琴"), sluice gate culvert,
    Guangyu Gong temple compound (marble paifang + Ningxiang Hall) & hillside bell pavilion ("南屏晚钟"),
    Southwest lakeside 2-story 3-bay Juyuan Lou belvedere (聚远楼, RTL plaque 「楼远聚」).
Outputs (relative to --out-dir or script directory):
  - jiajingmingqin.glb (uncompressed core glTF 2.0, metric Y-up, <= 7 MB)
  - renders/jiajingmingqin-hero.webp    (2940x1912, crisp autumn Fu Hai lakeside sky)
  - renders/jiajingmingqin-front.webp   (1920x1200, #F2EFE9 studio ortho - South facade)
  - renders/jiajingmingqin-side.webp    (1920x1200, #F2EFE9 studio ortho - West side)
  - renders/jiajingmingqin-oblique.webp (1920x1200, #F2EFE9 studio oblique)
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
    parser = argparse.ArgumentParser(description="Build Jiajing Mingqin 3D scene")
    parser.add_argument("--out-dir", type=str, default=None, help="Output directory")
    return parser.parse_args(argv)


ARGS = parse_args()
OUT_DIR = Path(ARGS.out_dir).resolve() if ARGS.out_dir else Path(__file__).resolve().parent
OUT_DIR.mkdir(parents=True, exist_ok=True)
RENDERS_DIR = OUT_DIR / "renders"
TEX_DIR = OUT_DIR / "textures"
RENDERS_DIR.mkdir(parents=True, exist_ok=True)
TEX_DIR.mkdir(parents=True, exist_ok=True)
GLB_PATH = OUT_DIR / "jiajingmingqin.glb"
BLEND_PATH = OUT_DIR / "圆明园夹镜鸣琴_全环境_v01.blend"

random.seed(173909)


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


def build_materials(p_main, p_tower):
    return {
        "stone_gray": make_mat("StoneGray", (0.42, 0.41, 0.38), roughness=0.78),
        "marble": make_mat("WhiteMarble", (0.78, 0.77, 0.74), roughness=0.56),
        "brick_court": make_mat("BrickCourt", (0.37, 0.36, 0.34), roughness=0.82),
        "brick_path": make_mat("BrickPath", (0.48, 0.45, 0.41), roughness=0.76),
        "wall_plaster": make_mat("WallPlaster", (0.72, 0.70, 0.65), roughness=0.80),
        "red_wall": make_mat("TempleRedWall", (0.46, 0.095, 0.075), roughness=0.76),
        "red_wood": make_mat("VermilionTimber", (0.44, 0.075, 0.055), roughness=0.45, coat=0.18),
        "dark_wood": make_mat("DarkTimber", (0.15, 0.09, 0.055), roughness=0.52),
        "eave_paint": make_mat("EaveQingLv", (0.09, 0.22, 0.24), roughness=0.52),
        "roof_tile": make_mat("GreyRoofTile", (0.135, 0.145, 0.165), roughness=0.58),
        "roof_ridge": make_mat("GreyRidge", (0.22, 0.23, 0.25), roughness=0.54),
        "yellow_glaze": make_mat("TempleYellowTile", (0.76, 0.56, 0.12), roughness=0.22, coat=0.85),
        "gold": make_mat("GiltBronze", (0.78, 0.58, 0.17), roughness=0.26, metallic=0.88),
        "lake_water": make_mat("FuHaiWater", (0.045, 0.17, 0.16), roughness=0.05, coat=0.82),
        "cascade_foam": make_mat("CascadeWater", (0.62, 0.78, 0.80), roughness=0.18, coat=0.65),
        "lake_bed": make_mat("LakeBed", (0.14, 0.15, 0.12), roughness=0.92),
        "grass_autumn": make_mat("GrassAutumn", (0.16, 0.27, 0.095), roughness=0.88),
        "earth_mound": make_mat("RockyShoreMound", (0.19, 0.25, 0.10), roughness=0.90),
        "rock_taihu": make_mat("RockTaihu", (0.37, 0.35, 0.33), roughness=0.85),
        "bark": make_mat("TreeBark", (0.20, 0.14, 0.095), roughness=0.88),
        "pine_foliage": make_mat("PineFoliage", (0.075, 0.20, 0.085), roughness=0.78),
        "willow_foliage": make_mat("WillowFoliage", (0.20, 0.32, 0.10), roughness=0.76),
        "autumn_maple": make_mat("AutumnMaple", (0.60, 0.20, 0.09), roughness=0.74),
        "distant_ground": make_mat("DistantGround", (0.16, 0.21, 0.10), roughness=0.92),
        "distant_hills": make_mat("DistantHills", (0.18, 0.23, 0.18), roughness=0.90),
        "plaque_main": make_plaque_mat("Plaque_Jiajing", p_main),
        "plaque_tower": make_plaque_mat("Plaque_Juyuan", p_tower),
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
def add_rolled_xieshan_roof(g, cx, cy, z_eave, span_x, span_y, ridge_h, over=0.85, ribs=11, tile_mat="roof_tile"):
    hx, hy = span_x * 0.5 + over, span_y * 0.5 + over
    rx = max(1.0, span_x * 0.5 - 1.2)
    ry_top = 0.42
    g.add_box((cx, cy, z_eave - 0.12), (span_x + over * 1.3, span_y + over * 1.3, 0.16), "eave_paint")

    def rz(t):
        return z_eave + ridge_h * (1.0 - (1.0 - t) ** 1.62)

    for side in (-1, 1):
        for k in range(4):
            t0, t1 = k / 4.0, (k + 1) / 4.0
            y0 = cy + side * (hy * (1.0 - t0) + ry_top * t0)
            y1 = cy + side * (hy * (1.0 - t1) + ry_top * t1)
            x0 = hx * (1.0 - t0) + rx * t0
            x1 = hx * (1.0 - t1) + rx * t1
            z0, z1 = rz(t0), rz(t1)
            pts = [(cx - x0, y0, z0), (cx + x0, y0, z0), (cx + x1, y1, z1), (cx - x1, y1, z1)]
            g.add_quad(*(pts if side < 0 else (pts[1], pts[0], pts[3], pts[2])), tile_mat)
        for i in range(ribs):
            fx = -0.90 + 1.80 * i / max(1, ribs - 1)
            g.add_prism_bar(
                (cx + fx * hx * 0.95, cy + side * hy * 0.96, z_eave + 0.04),
                (cx + fx * rx * 0.95, cy + side * ry_top, z_eave + ridge_h + 0.04),
                0.06, 0.06, "roof_ridge" if tile_mat == "roof_tile" else "yellow_glaze",
            )
    ridge_mat = "roof_ridge" if tile_mat == "roof_tile" else "yellow_glaze"
    for i in range(5):
        a0, a1 = math.pi * i / 5.0, math.pi * (i + 1) / 5.0
        g.add_quad(
            (cx - rx, cy - ry_top * math.cos(a0), z_eave + ridge_h + 0.18 * math.sin(a0)),
            (cx + rx, cy - ry_top * math.cos(a0), z_eave + ridge_h + 0.18 * math.sin(a0)),
            (cx + rx, cy - ry_top * math.cos(a1), z_eave + ridge_h + 0.18 * math.sin(a1)),
            (cx - rx, cy - ry_top * math.cos(a1), z_eave + ridge_h + 0.18 * math.sin(a1)),
            ridge_mat,
        )
    for sx in (-1, 1):
        xg = cx + sx * rx
        g.add_box((xg, cy, z_eave + ridge_h * 0.46), (0.14, span_y * 0.56, ridge_h * 0.84), "wall_plaster")
        p_sw = (cx + sx * hx, cy - hy, z_eave)
        p_nw = (cx + sx * hx, cy + hy, z_eave)
        p_nt = (xg, cy + ry_top, z_eave + ridge_h)
        p_st = (xg, cy - ry_top, z_eave + ridge_h)
        g.add_quad(*( (p_sw, p_nw, p_nt, p_st) if sx > 0 else (p_nw, p_sw, p_st, p_nt) ), tile_mat)
        g.add_prism_bar(p_sw, p_st, 0.12, 0.12, ridge_mat)
        g.add_prism_bar(p_nw, p_nt, 0.12, 0.12, ridge_mat)


def add_pyramidal_eave_ring(g, cx, cy, z_eave, r_outer, r_inner, h_rise, ribs_per_side=7):
    steps = 4
    for k in range(steps):
        t0, t1 = k / steps, (k + 1) / steps
        r0 = r_outer * (1.0 - t0) + r_inner * t0
        r1 = r_outer * (1.0 - t1) + r_inner * t1
        z0 = z_eave + h_rise * (1.0 - (1.0 - t0) ** 1.6)
        z1 = z_eave + h_rise * (1.0 - (1.0 - t1) ** 1.6)
        c0 = [(cx - r0, cy - r0, z0), (cx + r0, cy - r0, z0), (cx + r0, cy + r0, z0), (cx - r0, cy + r0, z0)]
        c1 = [(cx - r1, cy - r1, z1), (cx + r1, cy - r1, z1), (cx + r1, cy + r1, z1), (cx - r1, cy + r1, z1)]
        for s in range(4):
            s2 = (s + 1) % 4
            g.add_quad(c0[s], c0[s2], c1[s2], c1[s], "roof_tile")
    c_bot = [(cx - r_outer, cy - r_outer, z_eave), (cx + r_outer, cy - r_outer, z_eave),
             (cx + r_outer, cy + r_outer, z_eave), (cx - r_outer, cy + r_outer, z_eave)]
    c_top = [(cx - r_inner, cy - r_inner, z_eave + h_rise), (cx + r_inner, cy - r_inner, z_eave + h_rise),
             (cx + r_inner, cy + r_inner, z_eave + h_rise), (cx - r_inner, cy + r_inner, z_eave + h_rise)]
    for s in range(4):
        s2 = (s + 1) % 4
        g.add_prism_bar(c_bot[s], c_top[s], 0.12, 0.12, "roof_ridge")
        for i in range(1, ribs_per_side - 1):
            u = i / (ribs_per_side - 1)
            pb = (c_bot[s][0] * (1 - u) + c_bot[s2][0] * u, c_bot[s][1] * (1 - u) + c_bot[s2][1] * u, z_eave + 0.04)
            pt = (c_top[s][0] * (1 - u) + c_top[s2][0] * u, c_top[s][1] * (1 - u) + c_top[s2][1] * u, z_eave + h_rise + 0.04)
            g.add_prism_bar(pb, pt, 0.05, 0.05, "roof_ridge")


def add_rainbow_bridge_and_pavilion(g, mats, cx=0.0, cy=0.0):
    """夹镜鸣琴虹桥水亭: True open single-arch white-marble rainbow bridge crowned by open double-eave pyramidal pavilion."""
    # East-west arched marble deck spanning channel x=-12.5..+12.5 at y=0
    n_segs = 17
    for i in range(n_segs):
        t = i / (n_segs - 1)
        bx = -12.5 + t * 25.0
        bz = 0.40 + 2.35 * math.sin(t * math.pi)
        g.add_box((bx, cy, bz), (1.58, 4.4, 0.34), "marble")
        # Open arch soffit: spandrel stops above an open semicircular arch vault (clear water view underneath!)
        arch_clear = -0.30 + 2.05 * math.sin(t * math.pi)
        if bz - 0.17 > arch_clear:
            sp_h = (bz - 0.17) - arch_clear
            for sy in (-2.02, 2.02):
                g.add_box((bx, cy + sy, arch_clear + sp_h * 0.5), (1.56, 0.24, sp_h), "stone_gray")
        if abs(bx) > 3.8 and i % 2 == 0:
            for sy in (-2.0, 2.0):
                g.add_box((bx, cy + sy, bz + 0.48), (0.16, 0.16, 0.72), "marble")

    # Central octagonal/square stone-marble bridge deck pier at mid-span (z=2.75)
    z0 = 2.86
    g.add_box((cx, cy, z0 - 0.10), (7.6, 7.6, 0.24), "marble")
    # Open 4-sided 3x3 column grid double-eave square bridge pavilion
    h1 = 3.55
    for sx in (-2.8, 0.0, 2.8):
        for sy in (-2.8, 2.8):
            g.add_cyl((cx + sx, cy + sy, z0 + h1 * 0.5), 0.14, 0.13, h1, 9, "red_wood")
    for sy in (0.0,):
        for sx in (-2.8, 2.8):
            g.add_cyl((cx + sx, cy + sy, z0 + h1 * 0.5), 0.14, 0.13, h1, 9, "red_wood")
    # Red seating rails ("Meirenkao") leaving E-W bridge passage open!
    for sy in (-2.8, 2.8):
        g.add_box((cx, cy + sy, z0 + 0.44), (5.4, 0.28, 0.12), "red_wood")
        g.add_box((cx, cy + sy, z0 + 0.78), (5.4, 0.12, 0.12), "red_wood")

    # Lower eave skirt (r_out=4.6 -> r_in=2.4)
    ze1 = z0 + h1
    g.add_box((cx, cy, ze1 - 0.10), (6.4, 6.4, 0.18), "eave_paint")
    add_pyramidal_eave_ring(g, cx, cy, ze1, 4.5, 2.4, 1.35, ribs_per_side=7)

    # Upper open clerestory lantern & upper pyramidal roof
    z2, h2 = ze1 + 1.25, 1.85
    for sx in (-2.0, 2.0):
        for sy in (-2.0, 2.0):
            g.add_cyl((cx + sx, cy + sy, z2 + h2 * 0.5), 0.12, 0.11, h2, 8, "red_wood")
    g.add_box((cx, cy, z2 + h2 * 0.48), (3.8, 3.8, h2 * 0.90), "dark_wood")
    ze2 = z2 + h2
    g.add_box((cx, cy, ze2 - 0.08), (4.6, 4.6, 0.14), "eave_paint")
    add_pyramidal_eave_ring(g, cx, cy, ze2, 3.4, 0.22, 2.55, ribs_per_side=6)

    # Gilded baoding finial
    z_apex = ze2 + 2.55
    g.add_box((cx, cy, z_apex + 0.06), (0.56, 0.56, 0.18), "roof_ridge")
    g.add_cyl((cx, cy, z_apex + 0.36), 0.24, 0.08, 0.52, 10, "gold")
    g.add_ico((cx, cy, z_apex + 0.68), 0.16, 1, "gold")

    # South facing plaque "夹镜鸣琴"
    add_plaque_mesh("Plaque_Jiajing", (cx, cy - 3.05, ze1 - 0.25), 1.95, 0.56, 0.0, "plaque_main", mats)


def add_two_story_juyuan_lou(g, mats, cx=-23.5, cy=-14.5):
    """聚远楼: Southwest 2-story 3-bay lakeside belvedere."""
    bays, bay_w, depth = 3, 2.9, 5.6
    total_w = bays * bay_w
    hx, hy = total_w * 0.5, depth * 0.5
    g.add_box((cx, cy, 0.55), (total_w + 2.2, depth + 2.2, 0.50), "stone_gray")
    z1, h1 = 0.82, 3.2
    for ix in range(bays + 1):
        px = cx - hx + ix * bay_w
        for sy in (-1, 1):
            g.add_cyl((px, cy + sy * hy, z1 + h1 * 0.5), 0.14, 0.13, h1, 8, "red_wood")
    g.add_box((cx, cy + hy - 0.14, z1 + h1 * 0.5), (total_w - 0.2, 0.22, h1), "wall_plaster")
    for sx in (-1, 1):
        g.add_box((cx + sx * (hx - 0.14), cy, z1 + h1 * 0.5), (0.22, depth - 0.2, h1), "wall_plaster")
    g.add_box((cx, cy - hy + 0.14, z1 + h1 * 0.45), (total_w - 0.4, 0.12, h1 * 0.85), "dark_wood")
    z2, h2 = z1 + h1 + 0.16, 2.85
    g.add_box((cx, cy, z2 - 0.08), (total_w + 1.5, depth + 1.5, 0.22), "eave_paint")
    for ix in range(bays + 1):
        px = cx - hx + ix * bay_w
        for sy in (-1, 1):
            g.add_cyl((px, cy + sy * hy, z2 + h2 * 0.5), 0.12, 0.11, h2, 8, "red_wood")
    g.add_box((cx, cy + hy - 0.14, z2 + h2 * 0.5), (total_w - 0.2, 0.20, h2), "wall_plaster")
    for sx in (-1, 1):
        g.add_box((cx + sx * (hx - 0.14), cy, z2 + h2 * 0.5), (0.20, depth - 0.2, h2), "wall_plaster")
    g.add_box((cx, cy - hy + 0.14, z2 + h2 * 0.45), (total_w - 0.4, 0.12, h2 * 0.85), "dark_wood")
    add_rolled_xieshan_roof(g, cx, cy, z2 + h2, total_w, depth, ridge_h=2.05, over=0.80, ribs=9)
    add_plaque_mesh("Plaque_Juyuan", (cx, cy - hy - 0.16, z2 + h2 - 0.25), 1.85, 0.54, 0.0, "plaque_tower", mats)


# ---------------------------------------------------------------------------
# 3. Fu Hai Shore, Sluice Gate, Guangyu Gong Temple & Landscape
# ---------------------------------------------------------------------------
def build_shores_and_waters(mats):
    g = MeshGroup("Jiajing_FuHai_Shores", mats)

    # Bounded 94m x 94m lake base dividing Fu Hai (North +Y) and Inner Cove (South -Y)
    g.add_box((0.0, 0.0, -0.58), (94.0, 94.0, 0.16), "lake_bed")
    g.add_box((0.0, 0.0, -0.18), (93.6, 93.6, 0.06), "lake_water")

    # West rocky peninsula (x: -47..-12.5, y: -28..+8) holding Juyuan Lou & bridge west approach
    g.add_box((-29.75, -10.0, -0.14), (34.5, 36.0, 0.88), "grass_autumn")
    # East rocky cliff peninsula (x: +12.5..+47, y: -26..+24) holding Guangyu Gong, cascade & bell pavilion
    g.add_box((29.75, -1.0, -0.14), (34.5, 50.0, 0.88), "grass_autumn")
    # South foreground causeway promontory (x: -47..-26, y: -47..-28, non-overlapping!)
    g.add_box((-36.5, -37.5, -0.14), (21.0, 19.0, 0.88), "grass_autumn")

    # Stone embankment copings facing channel & water
    g.add_box((-12.7, -10.0, 0.06), (0.7, 36.0, 0.64), "stone_gray")
    g.add_box((12.7, -1.0, 0.06), (0.7, 50.0, 0.64), "stone_gray")
    g.add_box((-29.75, 8.1, 0.06), (34.5, 0.7, 0.64), "stone_gray")
    g.add_box((29.75, 24.1, 0.06), (34.5, 0.7, 0.64), "stone_gray")

    # Stone approach promenade from Juyuan Lou to rainbow bridge
    g.add_box((-17.5, -4.5, 0.33), (10.5, 3.2, 0.06), "brick_path")
    g.add_box((-22.5, -9.0, 0.33), (3.2, 8.2, 0.06), "brick_path")

    # Sluice gate stone culvert embankment under east bridge approach (x=14.5, y=-9.5)
    g.add_box((14.5, -9.5, 0.45), (3.2, 5.2, 0.90), "stone_gray")
    g.add_box((14.5, -9.5, 0.15), (3.4, 1.8, 0.45), "lake_water")

    # Rocky hillside mounds framed cleanly BEHIND Guangyu Gong and bell pavilion (zero pillar/stair clipping!)
    for hx, hy, hz, rx, ry, rz, rot in [
        (36.0, 17.5, -0.2, 10.5, 7.0, 3.2, 0.18),
        (36.5, -16.5, -0.3, 8.5, 6.5, 2.6, -0.22),
        (-34.5, 0.5, -0.4, 9.5, 6.5, 2.8, 0.15),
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


def build_structures(mats):
    g = MeshGroup("Jiajing_Bridge_Temples", mats)

    # 1. Center Rainbow Bridge + Double-Eave Pyramidal Pavilion (夹镜鸣琴)
    add_rainbow_bridge_and_pavilion(g, mats, cx=0.0, cy=0.0)

    # 2. Southwest Lakeside 2-story Belvedere: Juyuan Lou (聚远楼)
    add_two_story_juyuan_lou(g, mats, cx=-23.5, cy=-14.5)

    # 3. East Hill Guangyu Gong Temple Complex (广育宫 · 前石坊与凝祥殿)
    # Stone stair approach from bridgehead x=13..24
    for s in range(6):
        g.add_box((18.0 + s * 0.7, 5.5, 0.50 + s * 0.26), (0.85, 3.2, 0.30), "marble")
    # Marble archway facing West-South at Guangyu Gong entrance (x=22.5, y=5.5)
    for sy in (-1.65, 1.65):
        g.add_box((22.5, 5.5 + sy, 2.85), (0.38, 0.38, 3.4), "marble")
    g.add_box((22.5, 5.5, 4.15), (0.36, 3.7, 0.38), "marble")
    add_rolled_xieshan_roof(g, 22.5, 5.5, 4.45, 1.8, 3.8, ridge_h=0.80, over=0.2, ribs=5)

    # Raised stone terrace & 5-bay temple main hall (凝祥殿) with yellow glazed tiles
    g.add_box((31.5, 9.5, 1.65), (13.5, 11.5, 1.80), "stone_gray")
    g.add_box((31.5, 9.5, 2.58), (12.9, 10.9, 0.06), "brick_court")
    # Temple enclosure red wall
    g.add_box((25.2, 9.5, 3.45), (0.34, 10.8, 1.7), "red_wall")
    # 5-bay hall facing West (-X) or South (-Y); orient facing South toward bridge & cove!
    hx, hy, zf, hcol = 6.5, 3.4, 2.62, 3.3
    for ix in range(6):
        px = 31.5 - hx + ix * 2.6
        for sy in (-1, 1):
            g.add_cyl((px, 9.5 + sy * hy, zf + hcol * 0.5), 0.13, 0.12, hcol, 8, "red_wood")
    g.add_box((31.5, 9.5 + hy - 0.14, zf + hcol * 0.5), (12.8, 0.22, hcol), "red_wall")
    for sx in (-1, 1):
        g.add_box((31.5 + sx * (hx - 0.14), 9.5, zf + hcol * 0.5), (0.22, 6.6, hcol), "red_wall")
    g.add_box((31.5, 9.5 - hy + 0.14, zf + hcol * 0.45), (12.4, 0.12, hcol * 0.85), "dark_wood")
    add_rolled_xieshan_roof(g, 31.5, 9.5, zf + hcol, 13.0, 6.8, ridge_h=2.35, over=0.78, ribs=11, tile_mat="yellow_glaze")

    # 4. Southeast Bell Pavilion (南屏晚钟意象) at x=28.0, y=-14.5
    g.add_box((28.0, -14.5, 1.15), (6.0, 6.0, 1.10), "stone_gray")
    z_bp, h_bp = 1.72, 2.9
    for sx in (-1.8, 1.8):
        for sy in (-1.8, 1.8):
            g.add_cyl((28.0 + sx, -14.5 + sy, z_bp + h_bp * 0.5), 0.13, 0.12, h_bp, 8, "red_wood")
    g.add_box((28.0, -14.5, z_bp + h_bp - 0.08), (4.6, 4.6, 0.16), "eave_paint")
    add_pyramidal_eave_ring(g, 28.0, -14.5, z_bp + h_bp, 3.1, 0.18, 2.25, ribs_per_side=5)
    g.add_cyl((28.0, -14.5, z_bp + h_bp + 2.48), 0.20, 0.07, 0.40, 8, "gold")

    return g.finalize()


def build_cascade_and_landscape(mats):
    g = MeshGroup("Jiajing_Cascade_Landscape", mats)

    # Acoustic rockery cliff & spring waterfall cascade descending east shore (鳴琴跌水)
    cliff_rocks = [
        (19.5, -2.5, 1.4, 1.9),
        (21.5, -4.0, 1.8, 2.1),
        (17.5, -5.0, 1.0, 1.6),
        (15.5, -3.5, 0.7, 1.4),
        (19.5, -7.0, 1.2, 1.7),
    ]
    for rx, ry, rz, rr in cliff_rocks:
        g.add_ico((rx, ry, rz), rr, 1, "rock_taihu", (1.25, 0.95, 0.95))
    # Stepped cascading spring water ribbons dropping down the rocks into the channel
    for i in range(4):
        cx = 19.2 - i * 1.4
        cy = -3.8 - i * 0.4
        cz = 2.0 - i * 0.52
        g.add_box((cx, cy, cz), (1.3, 1.4, 0.25), "cascade_foam", rot_z=math.radians(18.0))

    def add_tree(x, y, z0, fmat, scale=1.0):
        g.add_cyl((x, y, z0 + 2.0 * scale), 0.25 * scale, 0.14 * scale, 4.0 * scale, 7, "bark")
        for dx, dy, dz, rad in [(0.0, 0.0, 4.5, 2.05), (-1.05, 0.7, 3.8, 1.45), (1.05, -0.6, 3.9, 1.55)]:
            g.add_ico((x + dx * scale, y + dy * scale, z0 + dz * scale), rad * scale, 1,
                      fmat, (1.15, 1.1, 0.88))

    trees = [
        (-16.5, 3.5, 0.30, "willow_foliage", 1.12),
        (-28.0, 1.5, 0.30, "pine_foliage", 1.22),
        (-31.5, -11.5, 0.30, "autumn_maple", 1.15),
        (-16.0, -21.0, 0.30, "willow_foliage", 1.05),
        (-33.5, -33.0, 0.30, "pine_foliage", 1.12),
        (17.5, 16.5, 0.30, "pine_foliage", 1.20),
        (25.5, 19.5, 0.30, "autumn_maple", 1.15),
        (38.5, 18.0, 0.30, "pine_foliage", 1.20),
        (35.0, -6.5, 0.30, "autumn_maple", 1.10),
        (22.0, -18.5, 0.30, "willow_foliage", 1.08),
    ]
    for x, y, z0, fmat, s in trees:
        add_tree(x, y, z0, fmat, s)

    return g.finalize()


def build_hero_backdrop(mats):
    g = MeshGroup("Hero_Distant_Backdrop", mats)
    g.add_box((0.0, 0.0, -0.24), (760.0, 760.0, 0.04), "lake_water")
    g.add_box((30.0, 250.0, -0.18), (1100.0, 260.0, 0.16), "distant_ground")
    hills = [
        (140.0, 340.0, -6.0, 230.0, 105.0, 34.0, 0.25),
        (360.0, 240.0, -6.0, 210.0, 95.0, 30.0, -0.20),
        (-150.0, 370.0, -6.0, 240.0, 110.0, 36.0, 0.35),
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
    world = bpy.data.worlds.new("AutumnFuHai_Sky")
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
    p_main = generate_plaque_texture("plaque_jiajing.png", ["琴", "鸣", "镜", "夹"])
    p_tower = generate_plaque_texture("plaque_juyuan.png", ["楼", "远", "聚"])
    mats = build_materials(p_main, p_tower)

    build_shores_and_waters(mats)
    build_structures(mats)
    build_cascade_and_landscape(mats)

    export_glb()

    backdrop = build_hero_backdrop(mats)
    setup_cycles(samples=36)
    setup_hero_world()

    scene = bpy.context.scene
    scene.render.resolution_x = 2940
    scene.render.resolution_y = 1912
    scene.render.resolution_percentage = 100

    cam_hero = add_camera("Cam_Hero", (-46.0, -64.0, 28.0), (2.0, -2.0, 3.5), lens=32.0)
    scene.camera = cam_hero
    tmp_hero = RENDERS_DIR / "_tmp_hero.png"
    scene.render.filepath = str(tmp_hero)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_hero, RENDERS_DIR / "jiajingmingqin-hero.webp", quality=90)

    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))

    bpy.data.objects.remove(backdrop, do_unlink=True)
    setup_studio_world()
    setup_cycles(samples=28)
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1200

    cam_front = add_camera("Cam_Front", (0.0, -140.0, 7.0), (0.0, -2.0, 4.5), ortho_scale=112.0)
    scene.camera = cam_front
    tmp_front = RENDERS_DIR / "_tmp_front.png"
    scene.render.filepath = str(tmp_front)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_front, RENDERS_DIR / "jiajingmingqin-front.webp", quality=88, bg_rgb=(242, 239, 233))

    cam_side = add_camera("Cam_Side", (-140.0, -2.0, 7.0), (0.0, -2.0, 4.5), ortho_scale=114.0)
    scene.camera = cam_side
    tmp_side = RENDERS_DIR / "_tmp_side.png"
    scene.render.filepath = str(tmp_side)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_side, RENDERS_DIR / "jiajingmingqin-side.webp", quality=88, bg_rgb=(242, 239, 233))

    cam_obl = add_camera("Cam_Oblique", (-70.0, -84.0, 60.0), (0.0, -2.0, 2.5), ortho_scale=128.0)
    scene.camera = cam_obl
    tmp_obl = RENDERS_DIR / "_tmp_oblique.png"
    scene.render.filepath = str(tmp_obl)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_obl, RENDERS_DIR / "jiajingmingqin-oblique.webp", quality=88, bg_rgb=(242, 239, 233))

    print("[DONE] Jiajing Mingqin 3D assets rendered successfully!")


if __name__ == "__main__":
    main()
