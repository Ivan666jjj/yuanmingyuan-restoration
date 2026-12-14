#!/usr/bin/env python3
"""
Blender 5.3.1 Full-Environment Parametric Restoration Script
Scene: 圆明园 · 汇芳书院 (Huifang Shuyuan, Yuanmingyuan)
Historical Basis:
  - 1744 Imperial Silk Album 《圆明园四十景图咏·汇芳书院》
  - National Library of China Yangshi Lei 《汇芳书院总平面图》 ground plan
  - 1882 Robert de Semallé (谢满禄) archival photographs & 《钦定日下旧闻考》
  - Layout: 5-bay Hanyuan Zhai (涵远斋) & Shuzhao Xuan (抒藻轩) walled courtyard (RTL plaque 「院书芳汇」) ->
    Crescent 2-story terrace hall Meiyue Xuan (眉月轩) with upper white-marble balustrade viewing deck ->
    Southeast Wenjin open pavilion & Taihu rock cave -> East 「断桥残雪」 marble paifang & arch bridge.
Outputs (relative to --out-dir or script directory):
  - huifangshuyuan.glb (uncompressed core glTF 2.0, metric Y-up, <= 7 MB)
  - renders/huifangshuyuan-hero.webp    (2940x1912, crisp autumn academy afternoon)
  - renders/huifangshuyuan-front.webp   (1920x1200, #F2EFE9 studio ortho - South facade)
  - renders/huifangshuyuan-side.webp    (1920x1200, #F2EFE9 studio ortho - East side)
  - renders/huifangshuyuan-oblique.webp (1920x1200, #F2EFE9 studio oblique)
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
    parser = argparse.ArgumentParser(description="Build Huifang Shuyuan 3D scene")
    parser.add_argument("--out-dir", type=str, default=None, help="Output directory")
    return parser.parse_args(argv)


ARGS = parse_args()
OUT_DIR = Path(ARGS.out_dir).resolve() if ARGS.out_dir else Path(__file__).resolve().parent
OUT_DIR.mkdir(parents=True, exist_ok=True)
RENDERS_DIR = OUT_DIR / "renders"
TEX_DIR = OUT_DIR / "textures"
RENDERS_DIR.mkdir(parents=True, exist_ok=True)
TEX_DIR.mkdir(parents=True, exist_ok=True)
GLB_PATH = OUT_DIR / "huifangshuyuan.glb"
BLEND_PATH = OUT_DIR / "圆明园汇芳书院_全环境_v01.blend"

random.seed(174207)


def generate_plaque_texture(filename, chars_rtl, stone_bg=False):
    out_p = TEX_DIR / filename
    bg = (212, 208, 198) if stone_bg else (15, 22, 34)
    fg = (38, 42, 46) if stone_bg else (244, 206, 110)
    border = (145, 140, 130) if stone_bg else (224, 178, 72)
    code = f"""
import os
from PIL import Image, ImageDraw, ImageFont

w, h = 900, 260
im = Image.new("RGB", (w, h), {bg!r})
draw = ImageDraw.Draw(im)
draw.rectangle([4, 4, w - 5, h - 5], outline={border!r}, width=14)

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
              fill={fg!r}, stroke_width=1, stroke_fill={fg!r})

if not {stone_bg!r}:
    sc = w // 2
    draw.rectangle([sc - 13, 30, sc + 13, 56], fill=(180, 36, 26))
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
    bsdf.inputs["Roughness"].default_value = 0.38
    tex = nt.nodes.new("ShaderNodeTexImage")
    img = bpy.data.images.load(str(img_path))
    img.pack()
    tex.image = img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def build_materials(p_main, p_moon, p_arch):
    return {
        "stone_gray": make_mat("StoneGray", (0.43, 0.42, 0.39), roughness=0.78),
        "marble": make_mat("WhiteMarble", (0.78, 0.77, 0.74), roughness=0.56),
        "brick_court": make_mat("BrickCourt", (0.37, 0.36, 0.34), roughness=0.82),
        "brick_path": make_mat("BrickPath", (0.48, 0.45, 0.41), roughness=0.76),
        "wall_plaster": make_mat("WallPlaster", (0.76, 0.74, 0.70), roughness=0.78),
        "red_wood": make_mat("VermilionTimber", (0.44, 0.075, 0.055), roughness=0.45, coat=0.18),
        "dark_wood": make_mat("DarkTimber", (0.15, 0.09, 0.055), roughness=0.52),
        "eave_paint": make_mat("EaveQingLv", (0.09, 0.22, 0.24), roughness=0.52),
        "roof_tile": make_mat("GreyRoofTile", (0.135, 0.145, 0.165), roughness=0.58),
        "roof_ridge": make_mat("GreyRidge", (0.22, 0.23, 0.25), roughness=0.54),
        "stream_water": make_mat("BrookWater", (0.05, 0.17, 0.16), roughness=0.05, coat=0.82),
        "stream_bed": make_mat("BrookBed", (0.14, 0.15, 0.12), roughness=0.92),
        "grass_autumn": make_mat("GrassAutumn", (0.16, 0.26, 0.095), roughness=0.88),
        "rock_taihu": make_mat("RockTaihu", (0.37, 0.35, 0.33), roughness=0.85),
        "bark": make_mat("TreeBark", (0.20, 0.14, 0.095), roughness=0.88),
        "pine_foliage": make_mat("PineFoliage", (0.075, 0.20, 0.085), roughness=0.78),
        "ginkgo_gold": make_mat("GinkgoGold", (0.72, 0.54, 0.14), roughness=0.72),
        "maple_red": make_mat("MapleRed", (0.58, 0.16, 0.08), roughness=0.72),
        "distant_ground": make_mat("DistantGround", (0.16, 0.21, 0.10), roughness=0.92),
        "distant_hills": make_mat("DistantHills", (0.18, 0.23, 0.18), roughness=0.90),
        "plaque_main": make_plaque_mat("Plaque_Huifang", p_main),
        "plaque_moon": make_plaque_mat("Plaque_Meiyue", p_moon),
        "plaque_arch": make_plaque_mat("Plaque_Duanqiao", p_arch),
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


def add_plaque_mesh(name, center, width, height, yaw, tilt_deg, mat_key, mats):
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
    obj.rotation_euler = (math.radians(tilt_deg), 0.0, yaw)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mats[mat_key])
    return obj


# ---------------------------------------------------------------------------
# 2. Architectural Modules
# ---------------------------------------------------------------------------
def add_rolled_xieshan_roof(g, cx, cy, z_eave, span_x, span_y, ridge_h, over=0.88, ribs=11):
    hx, hy = span_x * 0.5 + over, span_y * 0.5 + over
    rx = max(1.0, span_x * 0.5 - 1.25)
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


def add_hall_block(g, cx, cy, z_floor, bays, bay_w, depth, h_col, open_south=True):
    total_w = bays * bay_w
    hx, hy = total_w * 0.5, depth * 0.5
    for ix in range(bays + 1):
        px = cx - hx + ix * bay_w
        for sy in (-1, 1):
            g.add_cyl((px, cy + sy * hy, z_floor + h_col * 0.5), 0.14, 0.13, h_col, 9, "red_wood")
    g.add_box((cx, cy + hy - 0.15, z_floor + h_col * 0.5), (total_w - 0.2, 0.24, h_col), "wall_plaster")
    for sx in (-1, 1):
        g.add_box((cx + sx * (hx - 0.15), cy, z_floor + h_col * 0.5), (0.24, depth - 0.2, h_col), "wall_plaster")
    y_fac = cy - hy + 0.14
    for ix in range(bays):
        bx = cx - hx + (ix + 0.5) * bay_w
        is_door = open_south and abs(ix - bays * 0.5 + 0.5) <= 0.6
        if is_door:
            g.add_box((bx, y_fac, z_floor + h_col * 0.45), (bay_w - 0.30, 0.12, h_col * 0.86), "dark_wood")
        else:
            g.add_box((bx, y_fac, z_floor + 0.62), (bay_w - 0.28, 0.18, 1.20), "wall_plaster")
            g.add_box((bx, y_fac, z_floor + 2.05), (bay_w - 0.30, 0.12, 1.45), "dark_wood")
    g.add_box((cx, cy - hy, z_floor + h_col - 0.15), (total_w + 0.2, 0.24, 0.28), "eave_paint")
    add_rolled_xieshan_roof(g, cx, cy, z_floor + h_col, total_w, depth, ridge_h=2.35, over=0.88, ribs=11)


def add_meiyue_xuan_terrace_hall(g, mats, cx=13.5, cy=1.5):
    """眉月轩: Crescent-shaped two-story terrace hall (continuous curved arc gallery + upper marble deck)."""
    z0 = 0.34
    h_col = 3.55
    z_deck_bot = z0 + 0.46 + h_col
    z_deck_top = z_deck_bot + 0.34
    # Center of crescent circle to the southwest so the arc bows smoothly East-North
    ox, oy = cx - 8.5, cy - 6.5
    r_in, r_out = 9.0, 14.0
    angles = [math.radians(a) for a in (72, 54, 36, 18, 0)]

    def arc_pt(r, ang, z):
        return (ox + r * math.cos(ang), oy + r * math.sin(ang), z)

    # Plinth, continuous lower gallery & upper marble deck along curved arc segments (zero overlap)
    for k in range(len(angles) - 1):
        a0, a1 = angles[k], angles[k + 1]
        # Plinth quad & side face
        g.add_quad(arc_pt(r_in + 0.3, a0, z0 + 0.46), arc_pt(r_out - 0.3, a0, z0 + 0.46),
                   arc_pt(r_out - 0.3, a1, z0 + 0.46), arc_pt(r_in + 0.3, a1, z0 + 0.46), "stone_gray")
        g.add_quad(arc_pt(r_out - 0.3, a0, z0), arc_pt(r_out - 0.3, a1, z0),
                   arc_pt(r_out - 0.3, a1, z0 + 0.46), arc_pt(r_out - 0.3, a0, z0 + 0.46), "stone_gray")
        # Rear inner plaster wall along arc
        g.add_quad(arc_pt(r_in + 0.5, a0, z0 + 0.46), arc_pt(r_in + 0.5, a1, z0 + 0.46),
                   arc_pt(r_in + 0.5, a1, z_deck_bot), arc_pt(r_in + 0.5, a0, z_deck_bot), "wall_plaster")
        # Front lattice partition slightly recessed inside outer columns
        g.add_quad(arc_pt(r_out - 0.9, a1, z0 + 0.46), arc_pt(r_out - 0.9, a0, z0 + 0.46),
                   arc_pt(r_out - 0.9, a0, z_deck_bot - 0.2), arc_pt(r_out - 0.9, a1, z_deck_bot - 0.2), "dark_wood")
        # Upper marble deck top & outer fascia (smooth continuous quad strip)
        g.add_quad(arc_pt(r_in, a0, z_deck_top), arc_pt(r_out, a0, z_deck_top),
                   arc_pt(r_out, a1, z_deck_top), arc_pt(r_in, a1, z_deck_top), "marble")
        g.add_quad(arc_pt(r_out, a0, z_deck_bot), arc_pt(r_out, a1, z_deck_bot),
                   arc_pt(r_out, a1, z_deck_top), arc_pt(r_out, a0, z_deck_top), "marble")
        g.add_quad(arc_pt(r_in, a1, z_deck_bot), arc_pt(r_in, a0, z_deck_bot),
                   arc_pt(r_in, a0, z_deck_top), arc_pt(r_in, a1, z_deck_top), "marble")
        # Upper balustrade panels (outer & inner rails)
        for r_rail in (r_in + 0.14, r_out - 0.14):
            g.add_quad(arc_pt(r_rail, a0, z_deck_top), arc_pt(r_rail, a1, z_deck_top),
                       arc_pt(r_rail, a1, z_deck_top + 0.72), arc_pt(r_rail, a0, z_deck_top + 0.72), "marble")

    # End walls closing both crescent tips + marble columns & balustrade posts
    for ang in angles:
        g.add_cyl(arc_pt(r_out - 0.55, ang, z0 + 0.46 + h_col * 0.5), 0.14, 0.13, h_col, 9, "red_wood")
        g.add_cyl(arc_pt(r_in + 0.55, ang, z0 + 0.46 + h_col * 0.5), 0.14, 0.13, h_col, 9, "red_wood")
        for r_rail in (r_in + 0.14, r_out - 0.14):
            p = arc_pt(r_rail, ang, z_deck_top + 0.42)
            g.add_box(p, (0.18, 0.18, 0.84), "marble", rot_z=ang)
    for tip_ang in (angles[0], angles[-1]):
        g.add_quad(arc_pt(r_in, tip_ang, z0 + 0.46), arc_pt(r_out - 0.4, tip_ang, z0 + 0.46),
                   arc_pt(r_out - 0.4, tip_ang, z_deck_bot), arc_pt(r_in, tip_ang, z_deck_bot), "wall_plaster")
        g.add_quad(arc_pt(r_in + 0.14, tip_ang, z_deck_top), arc_pt(r_out - 0.14, tip_ang, z_deck_top),
                   arc_pt(r_out - 0.14, tip_ang, z_deck_top + 0.72), arc_pt(r_in + 0.14, tip_ang, z_deck_top + 0.72), "marble")

    # Plaque on the middle SE crescent bay facing outward (+radial)
    mid_ang = angles[2]
    px, py, pz = arc_pt(r_out - 0.25, mid_ang, z_deck_bot - 0.22)
    add_plaque_mesh("Plaque_Meiyue", (px, py, pz), 1.95, 0.56, mid_ang + math.radians(90.0), -8.0, "plaque_moon", mats)


def add_duanqiao_paifang_and_bridge(g, mats, cx=21.5, cy=-13.0):
    """断桥残雪: Single-bay white-marble Paifang standing beside the eastern arch bridge."""
    # Single-arch white marble bridge spanning stream x=25..33 at y=-13
    steps = 11
    for i in range(steps):
        t = i / (steps - 1)
        bx = 24.5 + t * 8.4
        bz = 0.36 + 1.05 * math.sin(t * math.pi)
        g.add_box((bx, cy, bz), (0.88, 3.6, 0.28), "marble")
        if i % 2 == 0:
            for sy in (-1.65, 1.65):
                g.add_box((bx, cy + sy, bz + 0.44), (0.16, 0.16, 0.70), "marble")

    # Marble Paifang (断桥残雪石牌坊) at western bridgehead (cx=22.4, cy=-13.0, facing East-South)
    px, py = 22.4, cy
    ang = math.radians(90.0)  # portal span along Y, facing +X/-X (plus visible from SE!)
    # Base plinths
    for sy in (-1.85, 1.85):
        g.add_box((px, py + sy, 0.55), (0.85, 0.85, 0.55), "marble")
        g.add_box((px, py + sy, 2.75), (0.42, 0.42, 4.10), "marble")
        # Side buttress pier cap
        g.add_box((px, py + sy, 4.95), (0.62, 0.62, 0.28), "roof_tile")
    # Architrave crossbeams & central carved stone lintel panel
    g.add_box((px, py, 3.70), (0.34, 3.70, 0.34), "marble")
    g.add_box((px, py, 4.45), (0.38, 3.85, 0.40), "marble")
    # Centre paifang plaque box & roof cap
    g.add_box((px, py, 4.10), (0.42, 2.15, 0.58), "marble")
    add_rolled_xieshan_roof(g, px, py, 4.82, 2.4, 4.2, ridge_h=0.95, over=0.25, ribs=5)
    # Stone tablet "断桥残雪" facing +X (toward bridge & SE hero camera)
    add_plaque_mesh("Plaque_Duanqiao", (px + 0.24, py, 4.10), 1.85, 0.50, math.radians(90.0), 0.0, "plaque_arch", mats)
    _ = ang


# ---------------------------------------------------------------------------
# 3. Terrain, Water, Compound & Autumn Garden
# ---------------------------------------------------------------------------
def build_terrain_and_water(mats):
    g = MeshGroup("Huifang_Terrain_Brook", mats)

    # Bounded 90m x 90m site with eastern & southern winding brook
    g.add_box((0.0, 0.0, -0.58), (90.0, 90.0, 0.16), "stream_bed")
    g.add_box((0.0, 0.0, -0.18), (89.6, 89.6, 0.06), "stream_water")

    # Main western & central academy ground (y: -24..+32, x: -40..+24)
    g.add_box((-8.0, 4.0, -0.14), (64.0, 56.0, 0.88), "grass_autumn")
    # South bank south of the cove stream (y: -41..-27, zero overlap with main ground!)
    g.add_box((-8.0, -34.0, -0.14), (64.0, 14.0, 0.88), "grass_autumn")
    # East bank across Duanqiao arch bridge (x: 33..44)
    g.add_box((38.5, 0.0, -0.14), (11.0, 82.0, 0.88), "grass_autumn")

    # Stone revetment coping along stream banks (non-overlapping)
    g.add_box((24.1, 4.0, 0.06), (0.7, 56.0, 0.64), "stone_gray")
    g.add_box((32.9, 0.0, 0.06), (0.7, 82.0, 0.64), "stone_gray")
    g.add_box((-8.0, -24.1, 0.06), (63.2, 0.7, 0.64), "stone_gray")

    # Stone flagstone path from Hanyuan/Shuzhao court past Meiyue Xuan to Duanqiao bridge & east bank
    g.add_box((-1.5, -11.5, 0.33), (24.0, 2.6, 0.06), "brick_path")
    g.add_box((16.5, -13.0, 0.33), (12.0, 2.8, 0.06), "brick_path")
    g.add_box((36.5, -13.0, 0.33), (7.5, 2.8, 0.06), "brick_path")

    return g.finalize()


def build_compound(mats):
    g = MeshGroup("Huifang_Compound", mats)

    # 1. Hanyuan Zhai (涵远斋) — 5-bay rear study hall (x=-8, y=9)
    g.add_box((-8.0, 9.0, 0.56), (19.5, 9.6, 0.56), "stone_gray")
    g.add_box((-8.0, 9.0, 0.86), (19.0, 9.0, 0.06), "brick_court")
    add_hall_block(g, -8.0, 9.0, 0.90, bays=5, bay_w=3.2, depth=7.6, h_col=3.8)
    add_plaque_mesh("Plaque_Huifang", (-8.0, 5.02, 4.42), 2.25, 0.65, 0.0, -10.0, "plaque_main", mats)

    # 2. Shuzhao Xuan (抒藻轩) — 5-bay front courtyard hall (x=-8, y=-4)
    g.add_box((-8.0, -4.0, 0.52), (18.8, 8.8, 0.48), "stone_gray")
    g.add_box((-8.0, -4.0, 0.78), (18.2, 8.2, 0.06), "brick_court")
    add_hall_block(g, -8.0, -4.0, 0.82, bays=5, bay_w=3.0, depth=6.8, h_col=3.5)

    # Courtyard paving & whitewashed enclosing walls + side study wings
    g.add_box((-8.0, 2.5, 0.34), (17.0, 7.0, 0.08), "brick_court")
    for sx in (-17.2, 1.2):
        g.add_box((sx, 2.5, 1.75), (0.38, 22.0, 2.9), "wall_plaster")
        g.add_box((sx, 2.5, 3.25), (0.56, 22.2, 0.22), "roof_tile")
    # North & south courtyard walls
    g.add_box((-8.0, 14.2, 1.75), (18.8, 0.38, 2.9), "wall_plaster")
    g.add_box((-8.0, 14.2, 3.25), (19.0, 0.56, 0.22), "roof_tile")
    g.add_box((-13.2, -9.2, 1.65), (8.2, 0.38, 2.7), "wall_plaster")
    g.add_box((-2.8, -9.2, 1.65), (8.2, 0.38, 2.7), "wall_plaster")

    # 3. Crescent 2-story terrace hall: Meiyue Xuan (眉月轩)
    add_meiyue_xuan_terrace_hall(g, mats, cx=13.5, cy=1.5)

    # 4. Southeast Wenjin (问津) 3-bay waterside open pavilion hall (x=6.5, y=-15.5)
    g.add_box((6.5, -15.5, 0.44), (10.4, 6.4, 0.30), "stone_gray")
    add_hall_block(g, 6.5, -15.5, 0.60, bays=3, bay_w=2.8, depth=5.0, h_col=3.1)

    # 5. East Duanqiao Canxue marble paifang & single-arch stone bridge
    add_duanqiao_paifang_and_bridge(g, mats, cx=21.5, cy=-13.0)

    return g.finalize()


def build_landscape(mats):
    g = MeshGroup("Huifang_Autumn_Landscape", mats)

    def add_tree(x, y, z0, foliage_mat, scale=1.0):
        g.add_cyl((x, y, z0 + 2.0 * scale), 0.26 * scale, 0.15 * scale, 4.0 * scale, 7, "bark")
        for dx, dy, dz, rad in [(0.0, 0.0, 4.6, 2.1), (-1.1, 0.8, 3.9, 1.5), (1.1, -0.7, 4.0, 1.6)]:
            g.add_ico((x + dx * scale, y + dy * scale, z0 + dz * scale), rad * scale, 1,
                      foliage_mat, (1.15, 1.1, 0.88))

    trees = [
        (-22.0, 14.0, 0.30, "pine_foliage", 1.25),
        (-21.0, -2.0, 0.30, "ginkgo_gold", 1.15),
        (-18.5, -14.0, 0.30, "maple_red", 1.05),
        (-2.0, 17.5, 0.30, "pine_foliage", 1.20),
        (14.5, 13.5, 0.30, "ginkgo_gold", 1.18),
        (20.5, 10.0, 0.30, "pine_foliage", 1.12),
        (20.5, -2.0, 0.30, "maple_red", 1.05),
        (36.0, -5.0, 0.30, "pine_foliage", 1.15),
        (36.5, -20.0, 0.30, "ginkgo_gold", 1.10),
        (-6.0, -28.0, 0.30, "pine_foliage", 1.12),
        (16.0, -28.0, 0.30, "maple_red", 1.08),
    ]
    for x, y, z0, fmat, s in trees:
        add_tree(x, y, z0, fmat, s)

    # Sculpted Taihu rockeries & Wenjin grotto behind/beside Wenjin pavilion & Meiyue Xuan
    rocks = [
        (13.0, -17.5, 1.15, 1.75),
        (15.2, -16.2, 1.45, 1.95),
        (11.0, -18.2, 0.90, 1.35),
        (5.5, 7.5, 0.95, 1.40),
        (21.2, -7.2, 0.80, 1.20),
        (-20.0, 6.0, 0.95, 1.45),
    ]
    for rx, ry, rz, rr in rocks:
        g.add_ico((rx, ry, rz), rr, 1, "rock_taihu", (1.25, 0.92, 0.92))
        g.add_ico((rx + 0.9, ry - 0.6, rz * 0.7), rr * 0.65, 1, "rock_taihu", (1.1, 0.9, 0.85))

    return g.finalize()


def build_hero_backdrop(mats):
    g = MeshGroup("Hero_Distant_Backdrop", mats)
    g.add_box((0.0, 0.0, -0.24), (720.0, 720.0, 0.04), "stream_water")
    g.add_box((-40.0, 220.0, -0.18), (1050.0, 320.0, 0.16), "distant_ground")
    hills = [
        (-160.0, 320.0, -6.0, 240.0, 110.0, 36.0, 0.25),
        (-360.0, 220.0, -6.0, 220.0, 95.0, 32.0, -0.25),
        (80.0, 360.0, -6.0, 230.0, 105.0, 34.0, 0.35),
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
    world = bpy.data.worlds.new("AutumnAcademy_Sky")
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
    # Warm South-Southeast sunlight illuminating Meiyue Xuan crescent terrace & Duanqiao Paifang
    sky.sun_rotation = math.radians(212.0)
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
    sun_obj.rotation_euler = (math.radians(46.0), math.radians(14.0), math.radians(38.0))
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
    p_main = generate_plaque_texture("plaque_huifang.png", ["院", "书", "芳", "汇"])
    p_moon = generate_plaque_texture("plaque_meiyue.png", ["轩", "月", "眉"])
    p_arch = generate_plaque_texture("plaque_duanqiao.png", ["雪", "残", "桥", "断"], stone_bg=True)
    mats = build_materials(p_main, p_moon, p_arch)

    build_terrain_and_water(mats)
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

    cam_hero = add_camera("Cam_Hero", (46.0, -64.0, 29.0), (5.0, -2.0, 3.0), lens=32.0)
    scene.camera = cam_hero
    tmp_hero = RENDERS_DIR / "_tmp_hero.png"
    scene.render.filepath = str(tmp_hero)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_hero, RENDERS_DIR / "huifangshuyuan-hero.webp", quality=90)

    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))

    bpy.data.objects.remove(backdrop, do_unlink=True)
    setup_studio_world()
    setup_cycles(samples=28)
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1200

    cam_front = add_camera("Cam_Front", (4.0, -140.0, 6.5), (4.0, 0.0, 4.0), ortho_scale=108.0)
    scene.camera = cam_front
    tmp_front = RENDERS_DIR / "_tmp_front.png"
    scene.render.filepath = str(tmp_front)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_front, RENDERS_DIR / "huifangshuyuan-front.webp", quality=88, bg_rgb=(242, 239, 233))

    cam_side = add_camera("Cam_Side", (140.0, -2.0, 6.5), (4.0, -2.0, 4.0), ortho_scale=110.0)
    scene.camera = cam_side
    tmp_side = RENDERS_DIR / "_tmp_side.png"
    scene.render.filepath = str(tmp_side)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_side, RENDERS_DIR / "huifangshuyuan-side.webp", quality=88, bg_rgb=(242, 239, 233))

    cam_obl = add_camera("Cam_Oblique", (72.0, -80.0, 60.0), (4.0, -2.0, 2.5), ortho_scale=124.0)
    scene.camera = cam_obl
    tmp_obl = RENDERS_DIR / "_tmp_oblique.png"
    scene.render.filepath = str(tmp_obl)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_obl, RENDERS_DIR / "huifangshuyuan-oblique.webp", quality=88, bg_rgb=(242, 239, 233))

    print("[DONE] Huifang Shuyuan 3D assets rendered successfully!")


if __name__ == "__main__":
    main()
