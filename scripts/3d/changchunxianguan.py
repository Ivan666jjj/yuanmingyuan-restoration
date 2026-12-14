#!/usr/bin/env python3
"""
Blender 5.3.1 Full-Environment Parametric Restoration Script
Scene: 圆明园 · 长春仙馆 (Changchun Xianguan, Yuanmingyuan)
Historical Basis:
  - 1744 Imperial Silk Album 《圆明园四十景图咏·长春仙馆》
  - National Library of China Yangshi Lei plans & Tangyang (《长春仙馆》/《含碧堂》/《藻园》)
  - 《钦定日下旧闻考》: Prince Bao / Qianlong early residence & Empress Dowager Chongqing imperial palace;
    water-encircled island compound -> South bridge & 3-bay Gate -> Chuihua Gate & side halls ->
    5-bay Main Hall 「长春仙馆」 (black-lacquer gilt RTL plaque 「馆仙春长」) ->
    Rear residential Lvyin Xuan / Lijing Xuan court & West lakeside Hanbi Tang rockery pavilion.
Outputs (relative to --out-dir or script directory):
  - changchunxianguan.glb (uncompressed core glTF 2.0, metric Y-up, <= 7 MB)
  - renders/changchunxianguan-hero.webp    (2940x1912, midspring blooming magnolias & crabapples)
  - renders/changchunxianguan-front.webp   (1920x1200, #F2EFE9 studio ortho - South facade)
  - renders/changchunxianguan-side.webp    (1920x1200, #F2EFE9 studio ortho - West side)
  - renders/changchunxianguan-oblique.webp (1920x1200, #F2EFE9 studio oblique)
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
    parser = argparse.ArgumentParser(description="Build Changchun Xianguan 3D scene")
    parser.add_argument("--out-dir", type=str, default=None, help="Output directory")
    return parser.parse_args(argv)


ARGS = parse_args()
OUT_DIR = Path(ARGS.out_dir).resolve() if ARGS.out_dir else Path(__file__).resolve().parent
OUT_DIR.mkdir(parents=True, exist_ok=True)
RENDERS_DIR = OUT_DIR / "renders"
TEX_DIR = OUT_DIR / "textures"
RENDERS_DIR.mkdir(parents=True, exist_ok=True)
TEX_DIR.mkdir(parents=True, exist_ok=True)
GLB_PATH = OUT_DIR / "changchunxianguan.glb"
BLEND_PATH = OUT_DIR / "圆明园长春仙馆_全环境_v01.blend"

random.seed(172909)


def generate_plaque_texture(filename, chars_rtl, black_lacquer=True):
    out_p = TEX_DIR / filename
    bg = (10, 12, 16) if black_lacquer else (15, 22, 34)
    code = f"""
import os
from PIL import Image, ImageDraw, ImageFont

w, h = 920, 260
im = Image.new("RGB", (w, h), {bg!r})
draw = ImageDraw.Draw(im)
draw.rectangle([4, 4, w - 5, h - 5], outline=(228, 184, 74), width=16)
draw.rectangle([26, 26, w - 27, h - 27], outline=(148, 114, 44), width=5)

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
              fill=(246, 210, 112), stroke_width=2, stroke_fill=(228, 184, 82))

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
    bsdf.inputs["Roughness"].default_value = 0.34
    tex = nt.nodes.new("ShaderNodeTexImage")
    img = bpy.data.images.load(str(img_path))
    img.pack()
    tex.image = img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def build_materials(p_main, p_rear):
    return {
        "stone_gray": make_mat("StoneGray", (0.42, 0.41, 0.38), roughness=0.78),
        "marble": make_mat("WhiteMarble", (0.78, 0.77, 0.74), roughness=0.56),
        "brick_court": make_mat("BrickCourt", (0.37, 0.36, 0.34), roughness=0.82),
        "brick_path": make_mat("BrickPath", (0.48, 0.45, 0.41), roughness=0.76),
        "wall_plaster": make_mat("WallPlaster", (0.74, 0.72, 0.67), roughness=0.78),
        "red_wall": make_mat("ImperialRedWall", (0.46, 0.095, 0.075), roughness=0.76),
        "red_wood": make_mat("VermilionTimber", (0.44, 0.075, 0.055), roughness=0.44, coat=0.18),
        "dark_wood": make_mat("DarkTimber", (0.15, 0.09, 0.055), roughness=0.52),
        "eave_paint": make_mat("EaveQingLv", (0.09, 0.22, 0.24), roughness=0.52),
        "roof_tile": make_mat("GreyRoofTile", (0.135, 0.145, 0.165), roughness=0.58),
        "roof_ridge": make_mat("GreyRidge", (0.22, 0.23, 0.25), roughness=0.54),
        "green_trim": make_mat("GreenGlazeTrim", (0.08, 0.30, 0.14), roughness=0.25, coat=0.75),
        "lake_water": make_mat("SpringLakeWater", (0.05, 0.18, 0.165), roughness=0.05, coat=0.82),
        "lake_bed": make_mat("LakeBed", (0.14, 0.15, 0.12), roughness=0.92),
        "grass_spring": make_mat("GrassMidspring", (0.14, 0.31, 0.10), roughness=0.88),
        "rock_taihu": make_mat("RockTaihu", (0.38, 0.36, 0.34), roughness=0.84),
        "bark": make_mat("TreeBark", (0.20, 0.14, 0.095), roughness=0.88),
        "pine_foliage": make_mat("PineFoliage", (0.075, 0.21, 0.085), roughness=0.78),
        "willow_foliage": make_mat("WillowFoliage", (0.17, 0.34, 0.11), roughness=0.74),
        "crabapple_pink": make_mat("CrabapplePink", (0.86, 0.56, 0.62), roughness=0.68),
        "magnolia_white": make_mat("MagnoliaWhite", (0.91, 0.88, 0.84), roughness=0.66),
        "distant_ground": make_mat("DistantGround", (0.15, 0.23, 0.10), roughness=0.92),
        "distant_hills": make_mat("DistantHills", (0.18, 0.24, 0.18), roughness=0.90),
        "plaque_main": make_plaque_mat("Plaque_Changchun", p_main),
        "plaque_rear": make_plaque_mat("Plaque_Lvyin", p_rear),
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
def add_rolled_xieshan_roof(g, cx, cy, z_eave, span_x, span_y, ridge_h, over=0.92, ribs=11, trim_green=False):
    hx, hy = span_x * 0.5 + over, span_y * 0.5 + over
    rx = max(1.0, span_x * 0.5 - 1.25)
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
            mat = "green_trim" if (trim_green and k == 0) else "roof_tile"
            g.add_quad(*(pts if side < 0 else (pts[1], pts[0], pts[3], pts[2])), mat)
        for i in range(ribs):
            fx = -0.91 + 1.82 * i / max(1, ribs - 1)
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


def add_hall_block(g, cx, cy, z_floor, bays, bay_w, depth, h_col, yaw=0.0):
    total_w = bays * bay_w
    hx, hy = total_w * 0.5, depth * 0.5
    ux, uy = math.cos(yaw), math.sin(yaw)
    nx, ny = -uy, ux

    def wp(lx, ly, lz):
        return (cx + ux * lx + nx * ly, cy + uy * lx + ny * ly, lz)

    for ix in range(bays + 1):
        lx = -hx + ix * bay_w
        for sy in (-1, 1):
            g.add_cyl(wp(lx, sy * hy, z_floor + h_col * 0.5), 0.14, 0.13, h_col, 9, "red_wood")
    g.add_box(wp(0, hy - 0.15, z_floor + h_col * 0.5), (total_w - 0.2, 0.24, h_col), "wall_plaster", rot_z=yaw)
    for sx in (-1, 1):
        g.add_box(wp(sx * (hx - 0.15), 0, z_floor + h_col * 0.5), (0.24, depth - 0.2, h_col), "wall_plaster", rot_z=yaw)
    for ix in range(bays):
        lx = -hx + (ix + 0.5) * bay_w
        if abs(ix - bays * 0.5 + 0.5) <= 0.6:
            g.add_box(wp(lx, -hy + 0.14, z_floor + h_col * 0.45), (bay_w - 0.30, 0.12, h_col * 0.86), "dark_wood", rot_z=yaw)
        else:
            g.add_box(wp(lx, -hy + 0.14, z_floor + 0.62), (bay_w - 0.28, 0.18, 1.20), "wall_plaster", rot_z=yaw)
            g.add_box(wp(lx, -hy + 0.14, z_floor + 2.05), (bay_w - 0.30, 0.12, 1.45), "dark_wood", rot_z=yaw)
    g.add_box(wp(0, -hy, z_floor + h_col - 0.14), (total_w + 0.2, 0.24, 0.26), "eave_paint", rot_z=yaw)


def add_corridor_span(g, x0, y0, x1, y1, z_floor, w=2.2, h_col=2.85):
    dx, dy = x1 - x0, y1 - y0
    length = math.hypot(dx, dy)
    if length < 0.2:
        return
    ang = math.atan2(dy, dx)
    ux, uy = math.cos(ang), math.sin(ang)
    nx, ny = -uy, ux
    mx, my = (x0 + x1) * 0.5, (y0 + y1) * 0.5
    g.add_box((mx, my, z_floor - 0.14), (length + 0.3, w + 0.2, 0.32), "stone_gray", rot_z=ang)
    n_bays = max(1, round(length / 2.6))
    for k in range(n_bays + 1):
        t = k / n_bays
        px, py = x0 + dx * t, y0 + dy * t
        for side in (-1, 1):
            g.add_cyl((px + nx * side * w * 0.42, py + ny * side * w * 0.42, z_floor + h_col * 0.5),
                      0.11, 0.10, h_col, 8, "red_wood")
    ze = z_floor + h_col
    hw = w * 0.5 + 0.32
    g.add_quad((x0 - nx * hw, y0 - ny * hw, ze), (x1 - nx * hw, y1 - ny * hw, ze),
               (x1, y1, ze + 0.85), (x0, y0, ze + 0.85), "roof_tile")
    g.add_quad((x1 + nx * hw, y1 + ny * hw, ze), (x0 + nx * hw, y0 + ny * hw, ze),
               (x0, y0, ze + 0.85), (x1, y1, ze + 0.85), "roof_tile")
    g.add_prism_bar((x0, y0, ze + 0.88), (x1, y1, ze + 0.88), 0.11, 0.13, "roof_ridge")


def add_chuihua_gate(g, cx=0.0, cy=-12.8, z_floor=0.56):
    """Ornate festooned inner courtyard gate (垂花门) inside Changchun Xianguan."""
    g.add_box((cx, cy, z_floor - 0.12), (4.8, 3.6, 0.30), "stone_gray")
    for sx in (-1.5, 1.5):
        for sy in (-0.9, 0.9):
            g.add_cyl((cx + sx, cy + sy, z_floor + 1.55), 0.13, 0.12, 3.1, 8, "red_wood")
    g.add_box((cx, cy, z_floor + 1.45), (2.8, 0.18, 2.6), "red_wood")
    add_rolled_xieshan_roof(g, cx, cy, z_floor + 3.1, 3.6, 2.4, ridge_h=1.35, over=0.55, ribs=7, trim_green=True)


# ---------------------------------------------------------------------------
# 3. Island, Compound & Midspring Blossoms
# ---------------------------------------------------------------------------
def build_island_and_water(mats):
    g = MeshGroup("Changchun_Water_Island", mats)

    # Bounded 92m x 92m site with calm surrounding water channels
    g.add_box((0.0, 0.0, -0.58), (92.0, 92.0, 0.16), "lake_bed")
    g.add_box((0.0, 0.0, -0.18), (91.6, 91.6, 0.06), "lake_water")

    # Central imperial residential compound island (x: -29..+25, y: -26..+26)
    g.add_box((-2.0, 0.0, -0.14), (54.0, 52.0, 0.88), "grass_spring")
    # South entrance bridge abutment bank (y: -41..-32)
    g.add_box((0.0, -36.5, -0.14), (26.0, 9.0, 0.88), "grass_spring")

    # Stone revetments around island & south bank
    g.add_box((-2.0, -26.1, 0.06), (54.4, 0.7, 0.64), "stone_gray")
    g.add_box((-2.0, 26.1, 0.06), (54.4, 0.7, 0.64), "stone_gray")
    g.add_box((-29.1, 0.0, 0.06), (0.7, 52.0, 0.64), "stone_gray")
    g.add_box((25.1, 0.0, 0.06), (0.7, 52.0, 0.64), "stone_gray")

    # South single-arch white marble bridge spanning moat y=-32..-26
    steps = 11
    for i in range(steps):
        t = i / (steps - 1)
        by = -32.2 + t * 6.4
        bz = 0.34 + 0.92 * math.sin(t * math.pi)
        g.add_box((0.0, by, bz), (3.8, 0.70, 0.28), "marble")
        if i % 2 == 0:
            for sx in (-1.75, 1.75):
                g.add_box((sx, by, bz + 0.42), (0.16, 0.16, 0.68), "marble")
    g.add_box((0.0, -36.5, 0.33), (4.0, 7.6, 0.06), "brick_path")
    g.add_box((0.0, -24.0, 0.33), (4.0, 3.8, 0.06), "brick_path")

    return g.finalize()


def build_palace_compound(mats):
    g = MeshGroup("Changchun_Compound", mats)

    # 1. South 3-bay Palace Gate & side gatehouses (y=-20.5)
    g.add_box((0.0, -20.5, 0.44), (11.6, 5.8, 0.30), "stone_gray")
    add_hall_block(g, 0.0, -20.5, 0.60, bays=3, bay_w=3.2, depth=4.6, h_col=3.3)
    add_rolled_xieshan_roof(g, 0.0, -20.5, 3.90, 9.6, 4.6, ridge_h=2.05, over=0.80, ribs=9, trim_green=True)

    # Perimeter red palace courtyard walls (imperial Empress Dowager enclosure)
    for sx in (-1, 1):
        g.add_box((sx * 10.2, -20.5, 1.65), (9.0, 0.38, 2.7), "red_wall")
        g.add_box((sx * 10.2, -20.5, 3.05), (9.2, 0.56, 0.22), "roof_tile")
        g.add_box((sx * 14.7, 0.5, 1.65), (0.38, 42.4, 2.7), "red_wall")
        g.add_box((sx * 14.7, 0.5, 3.05), (0.56, 42.6, 0.22), "roof_tile")
    g.add_box((0.0, 21.7, 1.65), (29.8, 0.38, 2.7), "red_wall")
    g.add_box((0.0, 21.7, 3.05), (30.0, 0.56, 0.22), "roof_tile")

    # 2. Chuihua Gate (垂花门) & East/West 3-bay Side Halls (厢房)
    add_chuihua_gate(g, 0.0, -13.2, z_floor=0.56)
    g.add_box((0.0, -6.5, 0.34), (26.0, 14.0, 0.06), "brick_court")
    for sx in (-1, 1):
        hx = sx * 9.8
        g.add_box((hx, -6.8, 0.44), (5.6, 10.6, 0.28), "stone_gray")
        add_hall_block(g, hx, -6.8, 0.58, bays=3, bay_w=3.0, depth=4.6, h_col=3.1,
                       yaw=math.radians(90.0 if sx < 0 else -90.0))
        # Side hall pitched roofs
        add_rolled_xieshan_roof(g, hx, -6.8, 3.68, 4.6, 9.0, ridge_h=1.85, over=0.72, ribs=7)

    # 3. Elevated 5-bay Main Hall: Changchun Xianguan (长春仙馆正殿) at y=0
    g.add_box((0.0, 0.0, 0.58), (20.4, 11.4, 0.58), "stone_gray")
    g.add_box((0.0, 0.0, 0.89), (19.8, 10.8, 0.06), "brick_court")
    for s in range(4):
        g.add_box((0.0, -5.95 - s * 0.32, 0.78 - s * 0.16), (3.8, 0.36, 0.18), "marble")
    add_hall_block(g, 0.0, 0.0, 0.92, bays=5, bay_w=3.4, depth=8.8, h_col=4.1)
    add_rolled_xieshan_roof(g, 0.0, 0.0, 5.02, 17.0, 8.8, ridge_h=2.85, over=0.98, ribs=13, trim_green=True)
    add_plaque_mesh("Plaque_Changchun", (0.0, -4.62, 4.68), 2.35, 0.68, 0.0, "plaque_main", mats)

    # Covered corridors linking Main Hall & Rear Residential Hall
    for sx in (-1, 1):
        add_corridor_span(g, sx * 9.6, 3.2, sx * 9.6, 10.2, 0.52)

    # 4. Rear 5-bay Residential Court: Lvyin Xuan / Lijing Xuan (绿荫轩 / 丽景轩) at y=13.5
    g.add_box((0.0, 13.5, 0.52), (19.2, 10.0, 0.46), "stone_gray")
    g.add_box((0.0, 13.5, 0.77), (18.6, 9.4, 0.06), "brick_court")
    add_hall_block(g, 0.0, 13.5, 0.80, bays=5, bay_w=3.2, depth=7.6, h_col=3.7)
    add_rolled_xieshan_roof(g, 0.0, 13.5, 4.50, 16.0, 7.6, ridge_h=2.45, over=0.88, ribs=11)
    add_plaque_mesh("Plaque_Lvyin", (0.0, 9.48, 4.18), 2.05, 0.58, 0.0, "plaque_rear", mats)

    # 5. West Lakeside Garden Court: Hanbi Tang (含碧堂) at x=-22.5, y=4.0
    g.add_box((-22.5, 4.0, 0.44), (9.8, 13.5, 0.28), "stone_gray")
    add_hall_block(g, -22.5, 6.0, 0.58, bays=3, bay_w=2.8, depth=5.2, h_col=3.1)
    add_rolled_xieshan_roof(g, -22.5, 6.0, 3.68, 8.4, 5.2, ridge_h=1.95, over=0.78, ribs=9)

    return g.finalize()


def build_midspring_landscape(mats):
    g = MeshGroup("Changchun_Midspring_Garden", mats)

    def add_tree(x, y, z0, fmat, scale=1.0):
        g.add_cyl((x, y, z0 + 1.9 * scale), 0.24 * scale, 0.14 * scale, 3.8 * scale, 7, "bark")
        for dx, dy, dz, rad in [(0.0, 0.0, 4.3, 2.0), (-1.0, 0.7, 3.7, 1.45), (1.0, -0.6, 3.8, 1.5)]:
            g.add_ico((x + dx * scale, y + dy * scale, z0 + dz * scale), rad * scale, 1,
                      fmat, (1.12, 1.08, 0.90))

    trees = [
        (-22.5, -14.0, 0.30, "crabapple_pink", 1.15),
        (-21.5, 16.0, 0.30, "pine_foliage", 1.25),
        (-24.0, -3.5, 0.30, "magnolia_white", 1.05),
        (-7.5, -17.5, 0.30, "magnolia_white", 0.92),
        (7.5, -17.5, 0.30, "crabapple_pink", 0.92),
        (20.0, -14.0, 0.30, "willow_foliage", 1.12),
        (20.5, 4.5, 0.30, "crabapple_pink", 1.15),
        (19.5, 18.0, 0.30, "pine_foliage", 1.20),
        (-9.0, 23.8, 0.30, "willow_foliage", 1.10),
        (-9.5, -35.5, 0.30, "willow_foliage", 1.08),
        (9.5, -35.5, 0.30, "crabapple_pink", 1.08),
    ]
    for x, y, z0, fmat, s in trees:
        add_tree(x, y, z0, fmat, s)

    # Taihu garden rockeries flanking west Hanbi Tang & south entrance
    rocks = [
        (-23.5, -9.5, 0.85, 1.35),
        (-20.0, 12.5, 0.90, 1.40),
        (19.5, -4.0, 0.85, 1.30),
        (-13.0, -23.5, 0.72, 1.15),
        (13.0, -23.5, 0.72, 1.15),
    ]
    for rx, ry, rz, rr in rocks:
        g.add_ico((rx, ry, rz), rr, 1, "rock_taihu", (1.25, 0.95, 0.88))
        g.add_ico((rx + 0.9, ry - 0.5, rz * 0.7), rr * 0.62, 1, "rock_taihu", (1.1, 0.9, 0.85))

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
    world = bpy.data.worlds.new("Midspring_Sky")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_disc = True
    sky.sun_elevation = math.radians(21.0)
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
    p_main = generate_plaque_texture("plaque_changchun.png", ["馆", "仙", "春", "长"], black_lacquer=True)
    p_rear = generate_plaque_texture("plaque_lvyin.png", ["轩", "荫", "绿"], black_lacquer=False)
    mats = build_materials(p_main, p_rear)

    build_island_and_water(mats)
    build_palace_compound(mats)
    build_midspring_landscape(mats)

    export_glb()

    backdrop = build_hero_backdrop(mats)
    setup_cycles(samples=36)
    setup_hero_world()

    scene = bpy.context.scene
    scene.render.resolution_x = 2940
    scene.render.resolution_y = 1912
    scene.render.resolution_percentage = 100

    cam_hero = add_camera("Cam_Hero", (-45.0, -68.0, 30.0), (0.0, -2.0, 3.0), lens=32.0)
    scene.camera = cam_hero
    tmp_hero = RENDERS_DIR / "_tmp_hero.png"
    scene.render.filepath = str(tmp_hero)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_hero, RENDERS_DIR / "changchunxianguan-hero.webp", quality=90)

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
    convert_png_to_webp(tmp_front, RENDERS_DIR / "changchunxianguan-front.webp", quality=88, bg_rgb=(242, 239, 233))

    cam_side = add_camera("Cam_Side", (-140.0, -2.0, 6.5), (0.0, -2.0, 4.5), ortho_scale=112.0)
    scene.camera = cam_side
    tmp_side = RENDERS_DIR / "_tmp_side.png"
    scene.render.filepath = str(tmp_side)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_side, RENDERS_DIR / "changchunxianguan-side.webp", quality=88, bg_rgb=(242, 239, 233))

    cam_obl = add_camera("Cam_Oblique", (-70.0, -84.0, 60.0), (0.0, -2.0, 2.5), ortho_scale=126.0)
    scene.camera = cam_obl
    tmp_obl = RENDERS_DIR / "_tmp_oblique.png"
    scene.render.filepath = str(tmp_obl)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_obl, RENDERS_DIR / "changchunxianguan-oblique.webp", quality=88, bg_rgb=(242, 239, 233))

    print("[DONE] Changchun Xianguan 3D assets rendered successfully!")


if __name__ == "__main__":
    main()
