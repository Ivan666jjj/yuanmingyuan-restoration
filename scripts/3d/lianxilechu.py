#!/usr/bin/env python3
"""
Blender 5.3.1 Full-Environment Parametric Restoration Script
Scene: 圆明园 · 濂溪乐处 (Lianxi Lechu, Yuanmingyuan)
Historical Basis:
  - 1744 Imperial Silk Album 《圆明园四十景图咏·濂溪乐处》
  - National Library of China Yangshi Lei ground plans for Lianxi Lechu island compound
  - 1882 Robert de Semallé (谢满禄) archival photographs of surviving timber halls & 《钦定日下旧闻考》
  - Layout: Large lake-surrounded central lotus island -> South single-arch stone bridge ->
    9-bay Main Hall 「慎修思永」 (rolled-ridge grey-tile xieshan roof, RTL plaque 「永思修慎」) ->
    9-bay dual-ridge Rear Hall 「知过堂」 (ex-Yunxiang Qingsheng) with covered courtyard corridors ->
    Southeast waterside veranda 「香雪廊」, square pavilion 「荷香亭」 & 「芰荷深处」 hall amid summer lotus.
Outputs (relative to --out-dir or script directory):
  - lianxilechu.glb (uncompressed core glTF 2.0, metric Y-up, <= 7 MB)
  - renders/lianxilechu-hero.webp    (2940x1912, midsummer lotus afternoon)
  - renders/lianxilechu-front.webp   (1920x1200, #F2EFE9 studio ortho - South facade)
  - renders/lianxilechu-side.webp    (1920x1200, #F2EFE9 studio ortho - West side)
  - renders/lianxilechu-oblique.webp (1920x1200, #F2EFE9 studio oblique)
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
    parser = argparse.ArgumentParser(description="Build Lianxi Lechu 3D scene")
    parser.add_argument("--out-dir", type=str, default=None, help="Output directory")
    return parser.parse_args(argv)


ARGS = parse_args()
OUT_DIR = Path(ARGS.out_dir).resolve() if ARGS.out_dir else Path(__file__).resolve().parent
OUT_DIR.mkdir(parents=True, exist_ok=True)
RENDERS_DIR = OUT_DIR / "renders"
TEX_DIR = OUT_DIR / "textures"
RENDERS_DIR.mkdir(parents=True, exist_ok=True)
TEX_DIR.mkdir(parents=True, exist_ok=True)
GLB_PATH = OUT_DIR / "lianxilechu.glb"
BLEND_PATH = OUT_DIR / "圆明园濂溪乐处_全环境_v01.blend"

random.seed(174403)


# ---------------------------------------------------------------------------
# 1. Self-Drawn Imperial Calligraphy Plaques & Materials
# ---------------------------------------------------------------------------
def generate_plaque_texture(filename, chars_rtl):
    """chars_rtl: characters ordered visually left-to-right for right-to-left reading."""
    out_p = TEX_DIR / filename
    code = f"""
import os
from PIL import Image, ImageDraw, ImageFont

w, h = 960, 260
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
        font = ImageFont.truetype(fp, 138, index=idx)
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


def build_materials(p_main, p_rear):
    return {
        "stone_gray": make_mat("StoneGray", (0.42, 0.41, 0.38), roughness=0.78),
        "marble": make_mat("WhiteMarble", (0.76, 0.75, 0.72), roughness=0.58),
        "brick_court": make_mat("BrickCourt", (0.36, 0.35, 0.33), roughness=0.82),
        "brick_path": make_mat("BrickPath", (0.47, 0.44, 0.40), roughness=0.76),
        "wall_plaster": make_mat("WallPlaster", (0.70, 0.67, 0.62), roughness=0.80),
        "wall_gray": make_mat("WallGray", (0.35, 0.35, 0.34), roughness=0.80),
        "red_wood": make_mat("VermilionTimber", (0.44, 0.075, 0.055), roughness=0.45, coat=0.18),
        "dark_wood": make_mat("DarkTimber", (0.14, 0.085, 0.055), roughness=0.52),
        "eave_paint": make_mat("EaveQingLv", (0.09, 0.22, 0.24), roughness=0.52),
        "roof_tile": make_mat("GreyRoofTile", (0.135, 0.145, 0.165), roughness=0.58),
        "roof_ridge": make_mat("GreyRidge", (0.22, 0.23, 0.25), roughness=0.54),
        "gold": make_mat("GiltBronze", (0.76, 0.56, 0.16), roughness=0.28, metallic=0.85),
        "lake_water": make_mat("LotusLakeWater", (0.045, 0.16, 0.145), roughness=0.06, coat=0.82),
        "lake_bed": make_mat("LakeBed", (0.13, 0.14, 0.11), roughness=0.92),
        "grass_summer": make_mat("GrassSummer", (0.12, 0.27, 0.085), roughness=0.88),
        "lotus_leaf": make_mat("LotusLeaf", (0.08, 0.29, 0.09), roughness=0.62),
        "lotus_pink": make_mat("LotusPink", (0.86, 0.42, 0.50), roughness=0.48),
        "lotus_white": make_mat("LotusWhite", (0.90, 0.86, 0.84), roughness=0.48),
        "rock_taihu": make_mat("RockTaihu", (0.37, 0.35, 0.33), roughness=0.85),
        "bark": make_mat("TreeBark", (0.19, 0.13, 0.09), roughness=0.88),
        "pine_foliage": make_mat("PineFoliage", (0.075, 0.20, 0.085), roughness=0.78),
        "willow_foliage": make_mat("WillowFoliage", (0.13, 0.30, 0.10), roughness=0.76),
        "distant_ground": make_mat("DistantGround", (0.12, 0.20, 0.09), roughness=0.92),
        "distant_hills": make_mat("DistantHills", (0.16, 0.23, 0.17), roughness=0.90),
        "plaque_main": make_plaque_mat("Plaque_ShenxiuSiyong", p_main),
        "plaque_rear": make_plaque_mat("Plaque_ZhiguoTang", p_rear),
    }


# ---------------------------------------------------------------------------
# 2. BMesh Group Utility
# ---------------------------------------------------------------------------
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
    uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for loop, uv in zip(face.loops, uvs):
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
# 3. Architectural Components
# ---------------------------------------------------------------------------
def add_rolled_xieshan_roof(g, cx, cy, z_eave, span_x, span_y, ridge_h, over=1.05, ribs=15):
    """Curved rolled-ridge hip-and-gable roof (卷棚歇山灰瓦顶)."""
    hx, hy = span_x * 0.5 + over, span_y * 0.5 + over
    rx = max(1.2, span_x * 0.5 - 1.55)
    ry_top = 0.52

    g.add_box((cx, cy, z_eave - 0.14), (span_x + over * 1.4, span_y + over * 1.4, 0.18), "eave_paint")

    def roof_z(t):
        return z_eave + ridge_h * (1.0 - (1.0 - t) ** 1.65)

    for side in (-1, 1):
        # South (-1) & North (+1) slopes
        t_steps = 5
        for k in range(t_steps):
            t0, t1 = k / t_steps, (k + 1) / t_steps
            y0 = cy + side * (hy * (1.0 - t0) + ry_top * t0)
            y1 = cy + side * (hy * (1.0 - t1) + ry_top * t1)
            x0 = hx * (1.0 - t0) + rx * t0
            x1 = hx * (1.0 - t1) + rx * t1
            z0, z1 = roof_z(t0), roof_z(t1)
            pts = [
                (cx - x0, y0, z0),
                (cx + x0, y0, z0),
                (cx + x1, y1, z1),
                (cx - x1, y1, z1),
            ]
            if side < 0:
                g.add_quad(pts[0], pts[1], pts[2], pts[3], "roof_tile")
            else:
                g.add_quad(pts[1], pts[0], pts[3], pts[2], "roof_tile")

        # Tile ribs along main slope
        for i in range(ribs):
            fx = -0.92 + 1.84 * i / max(1, ribs - 1)
            p_bot = (cx + fx * hx * 0.96, cy + side * hy * 0.98, z_eave + 0.04)
            p_top = (cx + fx * rx * 0.96, cy + side * ry_top, z_eave + ridge_h + 0.04)
            g.add_prism_bar(p_bot, p_top, 0.07, 0.07, "roof_ridge")

    # Rounded rolled top crown (卷棚顶)
    crown_segs = 6
    for i in range(crown_segs):
        a0 = math.pi * i / crown_segs
        a1 = math.pi * (i + 1) / crown_segs
        y0 = cy - ry_top * math.cos(a0)
        y1 = cy - ry_top * math.cos(a1)
        z0 = z_eave + ridge_h + 0.22 * math.sin(a0)
        z1 = z_eave + ridge_h + 0.22 * math.sin(a1)
        g.add_quad(
            (cx - rx, y0, z0),
            (cx + rx, y0, z0),
            (cx + rx, y1, z1),
            (cx - rx, y1, z1),
            "roof_ridge",
        )

    # East & West gable triangles + lower hip slopes
    for sx in (-1, 1):
        xg = cx + sx * rx
        # Vertical gable tympanum fill
        g.add_box((xg, cy, z_eave + ridge_h * 0.48), (0.16, span_y * 0.56, ridge_h * 0.88), "wall_plaster")
        # Hip skirt on east/west sides
        p_sw = (cx + sx * hx, cy - hy, z_eave)
        p_nw = (cx + sx * hx, cy + hy, z_eave)
        p_nt = (xg, cy + ry_top, z_eave + ridge_h)
        p_st = (xg, cy - ry_top, z_eave + ridge_h)
        if sx > 0:
            g.add_quad(p_sw, p_nw, p_nt, p_st, "roof_tile")
        else:
            g.add_quad(p_nw, p_sw, p_st, p_nt, "roof_tile")
        # Corner ridges
        g.add_prism_bar(p_sw, p_st, 0.14, 0.14, "roof_ridge")
        g.add_prism_bar(p_nw, p_nt, 0.14, 0.14, "roof_ridge")


def add_pitched_corridor_roof(g, x0, y0, x1, y1, z_eave, w_span=2.8, h_ridge=0.95):
    dx, dy = x1 - x0, y1 - y0
    length = math.hypot(dx, dy)
    if length < 0.2:
        return
    ang = math.atan2(dy, dx)
    ux, uy = math.cos(ang), math.sin(ang)
    nx, ny = -uy, ux
    hw = w_span * 0.5 + 0.35

    def pt(s, n_off, z_off):
        return (x0 + ux * s + nx * n_off, y0 + uy * s + ny * n_off, z_eave + z_off)

    g.add_quad(pt(0, -hw, 0), pt(length, -hw, 0), pt(length, 0, h_ridge), pt(0, 0, h_ridge), "roof_tile")
    g.add_quad(pt(length, hw, 0), pt(0, hw, 0), pt(0, 0, h_ridge), pt(length, 0, h_ridge), "roof_tile")
    g.add_prism_bar(pt(0, 0, h_ridge + 0.04), pt(length, 0, h_ridge + 0.04), 0.12, 0.14, "roof_ridge")


def add_square_pavilion(g, cx, cy, z0, radius=2.7, h_col=3.1):
    """荷香亭: 4-column square lotus pavilion with double-curved pyramidal roof."""
    g.add_box((cx, cy, z0 - 0.14), (radius * 2.35, radius * 2.35, 0.34), "stone_gray")
    r_col = radius * 0.72
    for sx in (-1, 1):
        for sy in (-1, 1):
            g.add_cyl((cx + sx * r_col, cy + sy * r_col, z0 + h_col * 0.5), 0.14, 0.13, h_col, 10, "red_wood")
    # Seating benches ("Meirenkao")
    for sy in (-1, 1):
        g.add_box((cx, cy + sy * r_col, z0 + 0.42), (r_col * 1.8, 0.32, 0.12), "red_wood")
    z_eave = z0 + h_col
    g.add_box((cx, cy, z_eave - 0.10), (radius * 2.2, radius * 2.2, 0.20), "eave_paint")
    r_out = radius * 1.28
    h_roof = 2.65
    corners = [
        (cx - r_out, cy - r_out, z_eave),
        (cx + r_out, cy - r_out, z_eave),
        (cx + r_out, cy + r_out, z_eave),
        (cx - r_out, cy + r_out, z_eave),
    ]
    apex = (cx, cy, z_eave + h_roof)
    for idx in range(4):
        p0, p1 = corners[idx], corners[(idx + 1) % 4]
        mid_b = ((p0[0] + p1[0]) * 0.5, (p0[1] + p1[1]) * 0.5, z_eave + 0.12)
        g.add_quad(p0, p1, apex, apex, "roof_tile")
        g.add_prism_bar(p0, apex, 0.13, 0.13, "roof_ridge")
        _ = mid_b
    g.add_cyl((cx, cy, z_eave + h_roof + 0.25), 0.24, 0.08, 0.50, 12, "gold")
    g.add_ico((cx, cy, z_eave + h_roof + 0.56), 0.15, 1, "gold")


def add_hall_structure(g, cx, cy, z_floor, bays, bay_w, depth, h_col, wall_mat="wall_plaster", open_south=True):
    """Build standard Qing hall columns, beams, lattice bays, and side walls."""
    total_w = bays * bay_w
    hx, hy = total_w * 0.5, depth * 0.5
    # Colonade perimeter
    for ix in range(bays + 1):
        px = cx - hx + ix * bay_w
        for sy in (-1, 1):
            g.add_cyl((px, cy + sy * hy, z_floor + h_col * 0.5), 0.16, 0.15, h_col, 10, "red_wood")
    # North & East/West walls
    g.add_box((cx, cy + hy - 0.16, z_floor + h_col * 0.5), (total_w - 0.2, 0.26, h_col), wall_mat)
    for sx in (-1, 1):
        g.add_box((cx + sx * (hx - 0.16), cy, z_floor + h_col * 0.5), (0.26, depth - 0.2, h_col), wall_mat)
    # South lattice facade (doors & windows)
    y_fac = cy - hy + 0.14
    for ix in range(bays):
        bx = cx - hx + (ix + 0.5) * bay_w
        is_door = open_south and abs(ix - bays * 0.5 + 0.5) <= 1.2
        if is_door:
            g.add_box((bx, y_fac, z_floor + h_col * 0.45), (bay_w - 0.34, 0.12, h_col * 0.86), "dark_wood")
        else:
            g.add_box((bx, y_fac, z_floor + 0.65), (bay_w - 0.30, 0.20, 1.25), wall_mat)
            g.add_box((bx, y_fac, z_floor + 2.15), (bay_w - 0.34, 0.12, 1.55), "dark_wood")
    # Upper eaves lintel
    g.add_box((cx, cy - hy, z_floor + h_col - 0.16), (total_w + 0.2, 0.28, 0.32), "eave_paint")


def add_marble_balustrade_seg(g, p0, p1, z0, h=0.82, posts=4):
    v0, v1 = Vector(p0), Vector(p1)
    d = v1 - v0
    length = d.length
    if length < 0.3:
        return
    ang = math.atan2(d.y, d.x)
    mid = (v0 + v1) * 0.5
    g.add_box((mid.x, mid.y, z0 + h * 0.44), (length - 0.14, 0.10, h * 0.62), "marble", rot_z=ang)
    g.add_box((mid.x, mid.y, z0 + h * 0.82), (length - 0.10, 0.14, 0.10), "marble", rot_z=ang)
    for i in range(posts):
        t = i / max(1, posts - 1)
        px = v0.x + d.x * t
        py = v0.y + d.y * t
        g.add_box((px, py, z0 + h * 0.5), (0.17, 0.17, h), "marble")
        g.add_ico((px, py, z0 + h + 0.08), 0.11, 1, "marble")


# ---------------------------------------------------------------------------
# 4. Island, Lotus Lake & Compound Layout
# ---------------------------------------------------------------------------
def build_island_and_lake(mats):
    g = MeshGroup("Lianxi_Island_LotusLake", mats)

    # Bounded 92m x 92m lake bed & calm summer water surface
    g.add_box((0.0, 0.0, -0.62), (92.0, 92.0, 0.18), "lake_bed")
    g.add_box((0.0, 0.0, -0.18), (91.6, 91.6, 0.06), "lake_water")

    # Central sculpted island (non-overlapping XY slabs so top at z=0.30 is crisp)
    g.add_box((-2.0, 5.0, -0.14), (56.0, 48.0, 0.88), "grass_summer")
    # Southeast lakeside terrace for Xiangxue Lang & Hexiang Ting
    g.add_box((19.0, -14.0, -0.14), (16.0, 14.0, 0.88), "grass_summer")
    # South entrance causeway bank
    g.add_box((0.0, -34.0, -0.14), (24.0, 14.0, 0.88), "grass_summer")

    # Stone revetment coping strips along edges (z=0.38, cleanly above grass z=0.30)
    # West, North, East main island banks (non-overlapping corners)
    g.add_box((-29.8, 5.0, 0.06), (0.8, 48.4, 0.68), "stone_gray")
    g.add_box((-2.0, 29.2, 0.06), (55.2, 0.8, 0.68), "stone_gray")
    g.add_box((26.2, 10.5, 0.06), (0.8, 37.0, 0.68), "stone_gray")
    g.add_box((-17.5, -19.2, 0.06), (25.0, 0.8, 0.68), "stone_gray")
    g.add_box((5.2, -19.2, 0.06), (11.2, 0.8, 0.68), "stone_gray")
    # SE pavilion bank coping
    g.add_box((19.0, -21.2, 0.06), (16.2, 0.8, 0.68), "stone_gray")
    g.add_box((27.2, -14.0, 0.06), (0.8, 14.2, 0.68), "stone_gray")

    # South single-arch stone bridge spanning y=-19..-27
    steps = 11
    for i in range(steps):
        t = i / (steps - 1)
        by = -27.2 + t * 8.4
        bz = 0.34 + 1.05 * math.sin(t * math.pi)
        g.add_box((0.0, by, bz), (3.8, 0.88, 0.30), "marble")
        if i % 2 == 0:
            for sx in (-1.75, 1.75):
                g.add_box((sx, by, bz + 0.45), (0.16, 0.16, 0.72), "marble")
    # Bridge abutments & south avenue
    g.add_box((0.0, -14.0, 0.33), (4.2, 10.2, 0.06), "brick_path")
    g.add_box((0.0, -33.5, 0.33), (4.2, 12.2, 0.06), "brick_path")

    # Dense summer lotus leaf clusters & pink/white lotus blooms across the surrounding lake
    water_zones = [
        (-38.0, -18.0, -12.0, -24.0),
        (8.0, 38.0, -40.0, -24.0),
        (-38.0, -32.0, -20.0, 36.0),
        (30.0, 41.0, -20.0, 36.0),
        (-36.0, 38.0, 32.0, 41.0),
    ]
    for xmin, xmax, ymin, ymax in water_zones:
        for _ in range(42):
            lx = random.uniform(xmin, xmax)
            ly = random.uniform(ymin, ymax)
            r_pad = random.uniform(0.38, 0.72)
            g.add_cyl((lx, ly, -0.12), r_pad, r_pad * 0.96, 0.04, 8, "lotus_leaf")
            if random.random() < 0.36:
                bmat = "lotus_pink" if random.random() < 0.68 else "lotus_white"
                g.add_ico((lx + random.uniform(-0.18, 0.18), ly + random.uniform(-0.18, 0.18), 0.08),
                          0.16, 1, bmat, (1.0, 1.0, 1.25))

    return g.finalize()


def build_palace_compound(mats):
    g = MeshGroup("Lianxi_Halls_Verandas", mats)

    # 1. Main Hall: Shenxiu Siyong (慎修思永) — 9 bays (29.7m x 10.6m) at y=0
    g.add_box((0.0, 0.0, 0.60), (33.4, 14.2, 0.62), "stone_gray")
    g.add_box((0.0, 0.0, 0.93), (32.8, 13.6, 0.06), "brick_court")
    # South main stairway (踏跺)
    for s in range(4):
        g.add_box((0.0, -7.25 - s * 0.34, 0.80 - s * 0.16), (4.6, 0.38, 0.18), "marble")
    add_marble_balustrade_seg(g, (-16.2, -6.7), (-2.5, -6.7), 0.94, posts=7)
    add_marble_balustrade_seg(g, (2.5, -6.7), (16.2, -6.7), 0.94, posts=7)

    add_hall_structure(g, 0.0, 0.0, 0.96, bays=9, bay_w=3.3, depth=10.6, h_col=4.3)
    add_rolled_xieshan_roof(g, 0.0, 0.0, 5.26, 29.7, 10.6, ridge_h=3.45, over=1.20, ribs=19)
    add_plaque_mesh("Plaque_ShenxiuSiyong", (0.0, -5.58, 4.92), 2.55, 0.72, 0.0, "plaque_main", mats)

    # 2. Enclosed Central Courtyard & Rear Dual-Ridge Hall: Zhiguo Tang (知过堂) at y=+16.5m
    g.add_box((0.0, 8.2, 0.60), (26.0, 6.2, 0.60), "brick_court")
    # Rear Hall terrace
    g.add_box((0.0, 16.5, 0.60), (31.6, 12.6, 0.62), "stone_gray")
    g.add_box((0.0, 16.5, 0.93), (31.0, 12.0, 0.06), "brick_court")
    add_hall_structure(g, 0.0, 16.5, 0.96, bays=9, bay_w=3.2, depth=9.8, h_col=4.1)
    # Dual-ridge (两卷勾连搭) roofs
    add_rolled_xieshan_roof(g, 0.0, 14.1, 5.06, 28.8, 5.2, ridge_h=2.35, over=0.95, ribs=17)
    add_rolled_xieshan_roof(g, 0.0, 18.9, 5.06, 28.8, 5.2, ridge_h=2.35, over=0.95, ribs=17)
    add_plaque_mesh("Plaque_ZhiguoTang", (0.0, 11.42, 4.72), 2.35, 0.68, 0.0, "plaque_rear", mats)

    # East & West courtyard covered corridors linking Main Hall & Rear Hall
    for sx in (-1, 1):
        cx = sx * 13.8
        g.add_box((cx, 8.2, 0.62), (2.4, 8.2, 0.56), "stone_gray")
        for iy in range(4):
            py = 4.8 + iy * 2.2
            g.add_cyl((cx - 0.9, py, 2.35), 0.12, 0.11, 2.9, 8, "red_wood")
            g.add_cyl((cx + 0.9, py, 2.35), 0.12, 0.11, 2.9, 8, "red_wood")
        add_pitched_corridor_roof(g, cx, 4.4, cx, 12.0, 3.80, w_span=2.4, h_ridge=0.92)

    # 3. Southeast Waterside Garden Wing: Xiangxue Lang (香雪廊), Hexiang Ting (荷香亭) & Jihe Shenchu
    # Corridor connecting main hall SE corner (x=15.0, y=-3.2) down to lakeside veranda
    g.add_box((19.0, -14.0, 0.34), (14.4, 12.6, 0.06), "brick_court")
    # Hexiang Ting (荷香亭) overlooking southern lotus lake
    add_square_pavilion(g, 22.8, -17.5, 0.38, radius=2.6, h_col=3.0)
    # Xiangxue Lang 3-bay open veranda facing west-south across lotus water
    add_hall_structure(g, 15.2, -11.5, 0.52, bays=3, bay_w=2.8, depth=5.2, h_col=3.1, open_south=True)
    g.add_box((15.2, -11.5, 0.42), (9.6, 6.2, 0.24), "stone_gray")
    add_rolled_xieshan_roof(g, 15.2, -11.5, 3.62, 8.4, 5.2, ridge_h=1.95, over=0.80, ribs=9)
    # Linking covered gallery from Hexiang Ting to Xiangxue Lang
    add_pitched_corridor_roof(g, 18.8, -12.8, 22.4, -15.4, 3.35, w_span=2.0, h_ridge=0.78)

    # 4. West Side Study Courtyard (西偏院竹石书斋)
    g.add_box((-22.5, 4.5, 0.42), (7.6, 12.2, 0.24), "stone_gray")
    add_hall_structure(g, -22.5, 4.5, 0.56, bays=3, bay_w=2.8, depth=5.0, h_col=3.0, open_south=True)
    add_rolled_xieshan_roof(g, -22.5, 4.5, 3.56, 8.4, 5.0, ridge_h=1.90, over=0.80, ribs=9)

    return g.finalize()


def build_landscape(mats):
    g = MeshGroup("Lianxi_Summer_Landscape", mats)

    def add_pine(x, y, z0, scale=1.0):
        g.add_cyl((x, y, z0 + 2.2 * scale), 0.28 * scale, 0.16 * scale, 4.4 * scale, 7, "bark")
        crowns = [
            (0.0, 0.0, 4.8, 2.2, 1.15),
            (-1.2, 0.7, 4.1, 1.5, 0.85),
            (1.3, -0.6, 4.3, 1.6, 0.90),
        ]
        for dx, dy, dz, rad, hz in crowns:
            g.add_ico((x + dx * scale, y + dy * scale, z0 + dz * scale), rad * scale, 1,
                      "pine_foliage", (1.2, 1.15, hz * 0.72))

    def add_willow(x, y, z0, scale=1.0):
        g.add_cyl((x, y, z0 + 1.8 * scale), 0.26 * scale, 0.15 * scale, 3.6 * scale, 7, "bark")
        for dx, dy, dz, rad in [(0.0, 0.0, 4.4, 2.3), (-1.1, 0.8, 3.7, 1.6), (1.0, -0.7, 3.8, 1.7)]:
            g.add_ico((x + dx * scale, y + dy * scale, z0 + dz * scale), rad * scale, 1,
                      "willow_foliage", (1.0, 1.0, 1.35))

    pines = [
        (-25.0, 18.0, 0.30, 1.25),
        (-20.0, 24.5, 0.30, 1.15),
        (21.0, 23.0, 0.30, 1.20),
        (24.0, 12.0, 0.30, 1.05),
        (-19.5, -13.5, 0.30, 1.10),
    ]
    for x, y, z0, s in pines:
        add_pine(x, y, z0, s)

    willows = [
        (-11.0, -17.5, 0.30, 1.05),
        (9.0, -17.0, 0.30, 1.00),
        (25.5, -10.5, 0.30, 1.05),
        (-9.5, -31.5, 0.30, 1.15),
        (9.5, -31.5, 0.30, 1.15),
    ]
    for x, y, z0, s in willows:
        add_willow(x, y, z0, s)

    # Taihu garden rockeries framing the bridge & island shores
    rocks = [
        (-24.5, -9.5, 0.75, 1.4),
        (-6.5, -16.8, 0.65, 1.1),
        (7.5, -16.8, 0.65, 1.1),
        (24.8, -5.0, 0.75, 1.3),
        (-16.0, 24.5, 0.85, 1.5),
    ]
    for rx, ry, rz, rr in rocks:
        g.add_ico((rx, ry, rz), rr, 1, "rock_taihu", (1.3, 0.95, 0.85))
        g.add_ico((rx + 1.0, ry - 0.5, rz * 0.7), rr * 0.65, 1, "rock_taihu", (1.1, 0.9, 0.8))

    return g.finalize()


def build_hero_backdrop(mats):
    g = MeshGroup("Hero_Distant_Backdrop", mats)
    # Continuous outer lake water sheet around the 92m x 92m island model (at z=-0.20)
    # so the hero render never shows diorama slab edges dropping into empty void.
    g.add_box((0.0, 0.0, -0.24), (720.0, 720.0, 0.04), "lake_water")
    g.add_box((25.0, 220.0, -0.18), (1050.0, 320.0, 0.16), "distant_ground")
    hills = [
        (160.0, 320.0, -6.0, 240.0, 110.0, 34.0, 0.25),
        (370.0, 230.0, -6.0, 210.0, 95.0, 30.0, -0.20),
        (-120.0, 360.0, -6.0, 230.0, 105.0, 36.0, 0.40),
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


# ---------------------------------------------------------------------------
# 5. Cycles Rendering & GLB Export
# ---------------------------------------------------------------------------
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
    world = bpy.data.worlds.new("Midsummer_Sky")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_disc = True
    sky.sun_elevation = math.radians(24.0)
    sky.sun_rotation = math.radians(142.0)
    sky.air_density = 1.15
    sky.aerosol_density = 1.1
    sky.ozone_density = 1.25
    bg.inputs["Strength"].default_value = 0.16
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
    p_main = generate_plaque_texture("plaque_shenxiu.png", ["永", "思", "修", "慎"])
    p_rear = generate_plaque_texture("plaque_zhiguo.png", ["堂", "过", "知"])
    mats = build_materials(p_main, p_rear)

    build_island_and_lake(mats)
    build_palace_compound(mats)
    build_landscape(mats)

    export_glb()

    backdrop = build_hero_backdrop(mats)
    setup_cycles(samples=36)
    setup_hero_world()

    scene = bpy.context.scene
    scene.render.resolution_x = 2940
    scene.render.resolution_y = 1912
    scene.render.resolution_percentage = 100

    cam_hero = add_camera("Cam_Hero", (-48.0, -72.0, 33.0), (1.0, 2.0, 3.0), lens=32.0)
    scene.camera = cam_hero
    tmp_hero = RENDERS_DIR / "_tmp_hero.png"
    scene.render.filepath = str(tmp_hero)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_hero, RENDERS_DIR / "lianxilechu-hero.webp", quality=90)

    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))

    bpy.data.objects.remove(backdrop, do_unlink=True)
    setup_studio_world()
    setup_cycles(samples=28)
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1200

    cam_front = add_camera("Cam_Front", (0.0, -140.0, 6.5), (0.0, 0.0, 4.5), ortho_scale=110.0)
    scene.camera = cam_front
    tmp_front = RENDERS_DIR / "_tmp_front.png"
    scene.render.filepath = str(tmp_front)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_front, RENDERS_DIR / "lianxilechu-front.webp", quality=88, bg_rgb=(242, 239, 233))

    cam_side = add_camera("Cam_Side", (-140.0, 0.0, 6.5), (0.0, 0.0, 4.5), ortho_scale=112.0)
    scene.camera = cam_side
    tmp_side = RENDERS_DIR / "_tmp_side.png"
    scene.render.filepath = str(tmp_side)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_side, RENDERS_DIR / "lianxilechu-side.webp", quality=88, bg_rgb=(242, 239, 233))

    cam_obl = add_camera("Cam_Oblique", (-70.0, -84.0, 62.0), (0.0, 0.0, 2.5), ortho_scale=128.0)
    scene.camera = cam_obl
    tmp_obl = RENDERS_DIR / "_tmp_oblique.png"
    scene.render.filepath = str(tmp_obl)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_obl, RENDERS_DIR / "lianxilechu-oblique.webp", quality=88, bg_rgb=(242, 239, 233))

    print("[DONE] Lianxi Lechu 3D assets rendered successfully!")


if __name__ == "__main__":
    main()
