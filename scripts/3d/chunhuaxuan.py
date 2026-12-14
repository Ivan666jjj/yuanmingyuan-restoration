#!/usr/bin/env python3
"""
Blender 5.3.1 Full-Environment Parametric Restoration Script
Scene: 长春园 · 淳化轩 (Chunhua Xuan, Changchun Yuan)
Historical Basis:
  - 2001–2004 Beijing Institute of Cultural Relics systematic excavations of Hanjing Tang–Chunhua Xuan
  - National Library of China Yangshi Lei floor & decoration plans of Chunhua Xuan
  - Surviving 《淳化阁帖》 (Chunhua Ge Tie) carved bluestone stele fragments & 《钦定日下旧闻考》
  - North of Hanjing Tang: 7-bay grey-tile green-trimmed main hall, encircling stele corridor
    courtyard housing 144 stele slabs, south gatehouse, and northern rockery garden
Outputs (relative to --out-dir or script directory):
  - chunhuaxuan.glb (uncompressed core glTF 2.0, metric Y-up, <= 7 MB)
  - renders/chunhuaxuan-hero.webp    (2940x1912, late-autumn golden sky)
  - renders/chunhuaxuan-front.webp   (1920x1200, #F2EFE9 studio ortho - South facade)
  - renders/chunhuaxuan-side.webp    (1920x1200, #F2EFE9 studio ortho - West side)
  - renders/chunhuaxuan-oblique.webp (1920x1200, #F2EFE9 studio oblique)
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
    parser = argparse.ArgumentParser(description="Build Chunhua Xuan 3D scene")
    parser.add_argument("--out-dir", type=str, default=None, help="Output directory")
    return parser.parse_args(argv)


ARGS = parse_args()
OUT_DIR = Path(ARGS.out_dir).resolve() if ARGS.out_dir else Path(__file__).resolve().parent
OUT_DIR.mkdir(parents=True, exist_ok=True)
RENDERS_DIR = OUT_DIR / "renders"
TEX_DIR = OUT_DIR / "textures"
RENDERS_DIR.mkdir(parents=True, exist_ok=True)
TEX_DIR.mkdir(parents=True, exist_ok=True)
GLB_PATH = OUT_DIR / "chunhuaxuan.glb"
BLEND_PATH = OUT_DIR / "长春园淳化轩_全环境_v01.blend"

random.seed(1774)


# ---------------------------------------------------------------------------
# 1. Scene Reset & Material Library
# ---------------------------------------------------------------------------
def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0


def make_mat(name, color, roughness=0.65, metallic=0.0, coat=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Coat Weight" in bsdf.inputs and coat > 0.0:
        bsdf.inputs["Coat Weight"].default_value = coat
    return mat


def generate_plaque_texture(filename, chars_rtl):
    out_p = TEX_DIR / filename
    code = f"""
import os
from PIL import Image, ImageDraw, ImageFont

w, h = 960, 300
im = Image.new("RGB", (w, h), (15, 22, 36))
draw = ImageDraw.Draw(im)
draw.rectangle([4, 4, w - 5, h - 5], outline=(222, 176, 68), width=18)
draw.rectangle([28, 28, w - 29, h - 29], outline=(144, 110, 44), width=5)

font = None
for fp, idx in [
    ("/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc", 3),
    ("/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc", 2),
    ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 3),
]:
    if os.path.exists(fp):
        font = ImageFont.truetype(fp, int(h * 0.56), index=idx)
        break
if font is None:
    font = ImageFont.load_default()

chars = {list(chars_rtl)!r}
pad_x = 140
span = w - 2 * pad_x
cy = h // 2 + 6
n = max(1, len(chars))
for i, ch in enumerate(chars):
    cx = w // 2 if n == 1 else pad_x + span * i / (n - 1)
    bb = draw.textbbox((0, 0), ch, font=font, stroke_width=2)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    draw.text(
        (cx - tw / 2 - bb[0], cy - th / 2 - bb[1]),
        ch,
        font=font,
        fill=(244, 206, 110),
        stroke_width=2,
        stroke_fill=(226, 182, 82),
    )

sc = w // 2
draw.rectangle([sc - 14, 34, sc + 14, 62], fill=(180, 36, 26))
im.save({str(out_p)!r})
"""
    subprocess.run(["python3", "-c", code], check=True)
    return out_p


def make_plaque_mat(name, img_path):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex = nt.nodes.new("ShaderNodeTexImage")
    im = bpy.data.images.load(str(img_path))
    im.pack()
    tex.image = im
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.34
    bsdf.inputs["Metallic"].default_value = 0.14
    return mat


def build_materials():
    p_chx = generate_plaque_texture("plaque_chunhuaxuan.png", ["轩", "化", "淳"])
    return {
        "roof_gray": make_mat("RoofGray", (0.16, 0.17, 0.185), roughness=0.62),
        "roof_ridge": make_mat("RoofRidge", (0.12, 0.13, 0.145), roughness=0.56),
        "glaze_green": make_mat("GlazeGreen", (0.09, 0.38, 0.21), roughness=0.22, coat=0.68),
        "glaze_yellow": make_mat("GlazeYellow", (0.78, 0.55, 0.09), roughness=0.20, coat=0.72),
        "gold_trim": make_mat("GoldTrim", (0.78, 0.58, 0.18), roughness=0.28, metallic=0.76),
        "wood_red": make_mat("WoodRed", (0.37, 0.075, 0.052), roughness=0.44, coat=0.18),
        "eave_teal": make_mat("EaveTeal", (0.06, 0.21, 0.19), roughness=0.52),
        "eave_blue": make_mat("EaveBlue", (0.06, 0.11, 0.22), roughness=0.52),
        "wall_red": make_mat("WallRed", (0.44, 0.11, 0.085), roughness=0.76),
        "wall_gray": make_mat("WallGray", (0.35, 0.345, 0.335), roughness=0.80),
        "window_paper": make_mat("WindowPaper", (0.82, 0.775, 0.685), roughness=0.68),
        "lattice_dark": make_mat("LatticeDark", (0.24, 0.09, 0.065), roughness=0.52),
        "stele_dark": make_mat("SteleChunhuaGeTie", (0.14, 0.15, 0.17), roughness=0.38, coat=0.20),
        "marble_white": make_mat("MarbleWhite", (0.79, 0.76, 0.70), roughness=0.48),
        "stone_gray": make_mat("StoneGray", (0.43, 0.42, 0.39), roughness=0.76),
        "brick_court": make_mat("BrickCourt", (0.35, 0.34, 0.32), roughness=0.82),
        "path_stone": make_mat("PathStone", (0.58, 0.55, 0.50), roughness=0.70),
        "rock_taihu": make_mat("RockTaihu", (0.36, 0.34, 0.32), roughness=0.84),
        "grass": make_mat("GrassLateAutumn", (0.24, 0.27, 0.10), roughness=0.88),
        "soil_base": make_mat("SoilBase", (0.24, 0.21, 0.17), roughness=0.90),
        "bark": make_mat("Bark", (0.20, 0.14, 0.095), roughness=0.86),
        "pine_leaf": make_mat("PineFoliage", (0.06, 0.16, 0.055), roughness=0.78),
        "ginkgo_gold": make_mat("GinkgoGold", (0.78, 0.52, 0.09), roughness=0.72),
        "maple_red": make_mat("MapleRed", (0.56, 0.13, 0.08), roughness=0.74),
        "distant_hills": make_mat("DistantHills", (0.22, 0.31, 0.35), roughness=0.95),
        "distant_ground": make_mat("DistantGround", (0.36, 0.35, 0.22), roughness=0.94),
        "plaque_chx": make_plaque_mat("PlaqueCHX", p_chx),
    }


# ---------------------------------------------------------------------------
# 2. BMesh Helpers
# ---------------------------------------------------------------------------
class MeshGroup:
    def __init__(self, name, mats_dict):
        self.name = name
        self.mats_dict = mats_dict
        self.mat_order = []
        self.mat_idx = {}
        self.bm = bmesh.new()

    def _mi(self, mk):
        if mk not in self.mat_idx:
            self.mat_idx[mk] = len(self.mat_order)
            self.mat_order.append(mk)
        return self.mat_idx[mk]

    def add_box(self, center, size, mk, rot_z=0.0, rot_x=0.0):
        mi = self._mi(mk)
        m = (
            Matrix.Translation(Vector(center))
            @ Matrix.Rotation(rot_z, 4, "Z")
            @ Matrix.Rotation(rot_x, 4, "X")
            @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
        )
        res = bmesh.ops.create_cube(self.bm, size=1.0, matrix=m)
        vs = set(res["verts"])
        for f in self.bm.faces:
            if all(v in vs for v in f.verts):
                f.material_index = mi

    def add_cyl(self, p0, p1, r0, r1=None, segs=8, mk="wood_red"):
        if r1 is None:
            r1 = r0
        mi = self._mi(mk)
        v0, v1 = Vector(p0), Vector(p1)
        dv = v1 - v0
        if dv.length < 1e-5:
            return
        mid = (v0 + v1) * 0.5
        q = Vector((0, 0, 1)).rotation_difference(dv.normalized())
        mat = Matrix.Translation(mid) @ q.to_matrix().to_4x4()
        res = bmesh.ops.create_cone(
            self.bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r0, radius2=r1, depth=dv.length, matrix=mat
        )
        vs = set(res["verts"])
        for f in self.bm.faces:
            if all(v in vs for v in f.verts):
                f.material_index = mi

    def add_icosphere(self, center, radius, subdiv, mk, scale=(1.0, 1.0, 1.0)):
        mi = self._mi(mk)
        m = Matrix.Translation(Vector(center)) @ Matrix.Diagonal((scale[0], scale[1], scale[2], 1.0))
        res = bmesh.ops.create_icosphere(self.bm, subdivisions=subdiv, radius=radius, matrix=m)
        vs = set(res["verts"])
        for f in self.bm.faces:
            if all(v in vs for v in f.verts):
                f.material_index = mi

    def add_curved_xieshan_roof(
        self, cx, cy, eave_z, span_x, span_y, ridge_h, ridge_len_x,
        tile_mk="roof_gray", trim_mk="glaze_green", ridge_mk="roof_ridge",
        juanpeng=False, ribs_x=22, rot_z=0.0
    ):
        hx, hy = span_x * 0.5, span_y * 0.5
        rl = ridge_len_x * 0.5
        trans_m = Matrix.Translation((cx, cy, 0.0)) @ Matrix.Rotation(rot_z, 4, "Z")

        def to_world(lx, ly, lz):
            return trans_m @ Vector((lx, ly, lz))

        def roof_z(lx, ly):
            ax = max(0.0, abs(lx) - rl)
            dx_norm = ax / max(0.001, (hx - rl))
            dy_norm = abs(ly) / max(0.001, hy)
            u = min(1.0, max(dx_norm, dy_norm))
            curve = (math.cos(u * math.pi * 0.5) ** 1.14) if juanpeng else ((1.0 - u) ** 1.48)
            corner = (abs(lx) / hx) ** 2.6 * (abs(ly) / hy) ** 2.6
            return eave_z + ridge_h * curve + 0.30 * corner

        nx, ny = 12, 8
        grid, bot_grid = [], []
        for iy in range(ny + 1):
            row, brow = [], []
            ly = -hy + (2.0 * hy) * (iy / ny)
            for ix in range(nx + 1):
                lx = -hx + (2.0 * hx) * (ix / nx)
                z = roof_z(lx, ly)
                row.append(self.bm.verts.new(to_world(lx, ly, z)))
                brow.append(self.bm.verts.new(to_world(lx, ly, z - 0.15)))
            grid.append(row)
            bot_grid.append(brow)

        mi_tile = self._mi(tile_mk)
        mi_trim = self._mi(trim_mk)
        for iy in range(ny):
            for ix in range(nx):
                is_border = (iy == 0 or iy == ny - 1 or ix == 0 or ix == nx - 1)
                f = self.bm.faces.new((grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix]))
                f.material_index = mi_trim if is_border else mi_tile
                f.smooth = True
                fb = self.bm.faces.new((bot_grid[iy][ix], bot_grid[iy + 1][ix], bot_grid[iy + 1][ix + 1], bot_grid[iy][ix + 1]))
                fb.material_index = mi_tile

        mi_ridge = self._mi(ridge_mk)
        for ix in range(nx):
            for iy_e, flip in ((0, False), (ny, True)):
                vs = (grid[iy_e][ix], bot_grid[iy_e][ix], bot_grid[iy_e][ix + 1], grid[iy_e][ix + 1])
                f = self.bm.faces.new(vs if not flip else tuple(reversed(vs)))
                f.material_index = mi_ridge
        for iy in range(ny):
            for ix_e, flip in ((0, True), (nx, False)):
                vs = (grid[iy][ix_e], bot_grid[iy][ix_e], bot_grid[iy + 1][ix_e], grid[iy + 1][ix_e])
                f = self.bm.faces.new(vs if not flip else tuple(reversed(vs)))
                f.material_index = mi_ridge

        for i in range(1, ribs_x):
            lx = -hx * 0.92 + (1.84 * hx) * (i / ribs_x)
            if abs(lx) > rl + (hx - rl) * 0.55:
                continue
            for sy in (-1.0, 1.0):
                p0 = to_world(lx, sy * 0.25, roof_z(lx, sy * 0.25) + 0.03)
                p1 = to_world(lx, sy * hy * 0.52, roof_z(lx, sy * hy * 0.52) + 0.03)
                p2 = to_world(lx, sy * hy * 0.98, roof_z(lx, sy * hy * 0.98) + 0.03)
                self.add_cyl(p0, p1, 0.04, 0.04, segs=4, mk=tile_mk)
                self.add_cyl(p1, p2, 0.04, 0.04, segs=4, mk=tile_mk)

        rz = eave_z + ridge_h + 0.14
        self.add_box(to_world(0, 0, rz), (ridge_len_x + 0.35, 0.30, 0.32), ridge_mk, rot_z=rot_z)
        for sx in (-1.0, 1.0):
            self.add_box(to_world(sx * (rl + 0.04), 0, rz + 0.24), (0.34, 0.26, 0.42), "gold_trim", rot_z=rot_z)

        for sx in (-1.0, 1.0):
            for sy in (-1.0, 1.0):
                p_start = to_world(sx * rl, 0.0, roof_z(sx * rl, 0.0) + 0.10)
                p_mid = to_world(sx * (rl + (hx - rl) * 0.55), sy * hy * 0.55, roof_z(sx * (rl + (hx - rl) * 0.55), sy * hy * 0.55) + 0.08)
                p_end = to_world(sx * hx * 0.99, sy * hy * 0.99, roof_z(sx * hx * 0.99, sy * hy * 0.99) + 0.10)
                self.add_cyl(p_start, p_mid, 0.095, 0.088, segs=5, mk=ridge_mk)
                self.add_cyl(p_mid, p_end, 0.088, 0.082, segs=5, mk=ridge_mk)
                self.add_box(p_end + Vector((0, 0, 0.10)), (0.14, 0.14, 0.22), "gold_trim", rot_z=rot_z)

    def add_qing_hall(
        self, cx, cy, z0, bays, bay_w, depth, col_h, plinth_h=1.20,
        tile_mk="roof_gray", trim_mk="glaze_green", ridge_mk="roof_ridge",
        veranda=True, danbi=False, rot_z=0.0
    ):
        span_w = bays * bay_w
        plat_w = span_w + 3.6
        plat_d = depth + (3.6 if veranda else 2.4)
        rot_m = Matrix.Rotation(rot_z, 4, "Z")
        trans_m = Matrix.Translation((cx, cy, 0.0)) @ rot_m

        def W(lx, ly, lz):
            return trans_m @ Vector((lx, ly, lz))

        if plinth_h > 0.75:
            h1 = plinth_h * 0.48
            h2 = plinth_h - h1
            self.add_box((cx, cy, z0 + h1 * 0.5), (plat_w, plat_d, h1), "stone_gray", rot_z=rot_z)
            self.add_box((cx, cy, z0 + h1 + h2 * 0.5), (plat_w - 0.36, plat_d - 0.36, h2), "marble_white", rot_z=rot_z)
        else:
            self.add_box((cx, cy, z0 + plinth_h * 0.5), (plat_w, plat_d, plinth_h), "stone_gray", rot_z=rot_z)
        top_z = z0 + plinth_h
        self.add_box((cx, cy, top_z + 0.015), (plat_w - 0.68, plat_d - 0.68, 0.03), "brick_court", rot_z=rot_z)

        if danbi:
            for sx_off, sw, is_d in ((0.0, 4.4, True), (-8.4, 2.5, False), (8.4, 2.5, False)):
                steps = 6
                sd = 2.2
                for st in range(steps):
                    sh = plinth_h * (1.0 - st / steps)
                    p_st = W(sx_off, -plat_d * 0.5 - (st + 0.5) * (sd / steps), z0 + sh * 0.5)
                    self.add_box(p_st, (sw, sd / steps + 0.02, sh), "marble_white", rot_z=rot_z)
                for r_sgn in (-1.0, 1.0):
                    pr = W(sx_off + r_sgn * (sw * 0.5 + 0.18), -plat_d * 0.5 - sd * 0.5, z0 + plinth_h * 0.5)
                    self.add_box(pr, (0.30, sd + 0.20, plinth_h + 0.25), "marble_white", rot_z=rot_z)
                if is_d:
                    ang_x = math.atan2(plinth_h, sd)
                    p_db = W(0.0, -plat_d * 0.5 - sd * 0.5, z0 + plinth_h * 0.5 + 0.06)
                    self.add_box(p_db, (sw * 0.34, math.hypot(sd, plinth_h), 0.16), "marble_white", rot_z=rot_z, rot_x=ang_x)
        else:
            for st in range(4):
                sh = plinth_h * (1.0 - st / 4.0)
                p_st = W(0.0, -plat_d * 0.5 - (st + 0.5) * 0.35, z0 + sh * 0.5)
                self.add_box(p_st, (min(3.6, span_w * 0.36), 0.37, sh), "marble_white", rot_z=rot_z)

        col_ys = (-depth * 0.5, depth * 0.5)
        for i in range(bays + 1):
            lx = -span_w * 0.5 + i * bay_w
            for ly in col_ys:
                p0 = W(lx, ly, top_z + 0.03)
                p1 = W(lx, ly, top_z + col_h)
                self.add_cyl(p0, p1, 0.19, 0.18, segs=10, mk="wood_red")
                self.add_cyl(p0, p0 + Vector((0, 0, 0.14)), 0.27, 0.25, segs=10, mk="marble_white")

        for ly in col_ys:
            self.add_box(W(0.0, ly, top_z + col_h - 0.18), (span_w + 0.5, 0.34, 0.38), "eave_teal", rot_z=rot_z)
            self.add_box(W(0.0, ly, top_z + col_h - 0.44), (span_w + 0.3, 0.28, 0.22), "eave_blue", rot_z=rot_z)
        for lx in (-span_w * 0.5, span_w * 0.5):
            self.add_box(W(lx, 0.0, top_z + col_h - 0.18), (0.34, depth + 0.3, 0.38), "eave_teal", rot_z=rot_z)

        inner_w = span_w - 0.6
        inner_d = depth - (2.6 if veranda else 0.8)
        self.add_box(W(0.0, 0.0, top_z + col_h * 0.48), (inner_w, inner_d, col_h * 0.92), "wall_gray", rot_z=rot_z)
        for i in range(bays):
            lx = -span_w * 0.5 + (i + 0.5) * bay_w
            is_door = abs(i - bays // 2) <= 1
            if is_door:
                self.add_box(W(lx, -inner_d * 0.5 - 0.05, top_z + col_h * 0.42), (bay_w - 0.55, 0.12, col_h * 0.80), "lattice_dark", rot_z=rot_z)
                self.add_box(W(lx, -inner_d * 0.5 - 0.07, top_z + col_h * 0.56), (bay_w - 0.80, 0.10, col_h * 0.38), "window_paper", rot_z=rot_z)
            else:
                self.add_box(W(lx, -inner_d * 0.5 - 0.05, top_z + col_h * 0.20), (bay_w - 0.40, 0.14, col_h * 0.38), "wall_red", rot_z=rot_z)
                self.add_box(W(lx, -inner_d * 0.5 - 0.05, top_z + col_h * 0.58), (bay_w - 0.65, 0.10, col_h * 0.36), "window_paper", rot_z=rot_z)

        self.add_curved_xieshan_roof(
            cx, cy, top_z + col_h, span_w + 2.6, depth + 2.6,
            ridge_h=depth * 0.34, ridge_len_x=span_w * 0.70,
            tile_mk=tile_mk, trim_mk=trim_mk, ridge_mk=ridge_mk,
            juanpeng=False, ribs_x=max(14, bays * 4), rot_z=rot_z
        )
        return top_z + col_h

    def add_stele_corridor(self, p0, p1, z0=0.08, width=3.2, col_h=3.2, stele_side=1.0):
        """
        Covered grey-tile corridor with inner back wall housing framed Chunhua Ge Tie steles.
        stele_side: +1 or -1 in local Y indicating which side has the stele back wall (facing inward!).
        """
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        length = math.hypot(dx, dy)
        if length < 0.5:
            return
        ang = math.atan2(dy, dx)
        ca, sa = math.cos(ang), math.sin(ang)
        cx, cy = (p0[0] + p1[0]) * 0.5, (p0[1] + p1[1]) * 0.5

        def L(lu, lv, lz):
            return (cx + lu * ca - lv * sa, cy + lu * sa + lv * ca, z0 + lz)

        # Stone corridor plinth
        self.add_box((cx, cy, z0 + 0.18), (length + 0.4, width + 0.5, 0.36), "stone_gray", rot_z=ang)
        # Back wall along outer side (stele_side * width * 0.44)
        wall_lv = stele_side * (width * 0.44)
        col_lv = -stele_side * (width * 0.44)
        self.add_box(L(0.0, wall_lv, 0.36 + col_h * 0.46), (length, 0.40, col_h * 0.92), "wall_red", rot_z=ang)

        # Bays, front vermilion columns & recessed engraved Chunhua Ge Tie bluestone steles!
        n_bays = max(2, round(length / 3.4))
        bay_len = length / n_bays
        for i in range(n_bays + 1):
            lu = -length * 0.5 + i * bay_len
            p_c0 = L(lu, col_lv, 0.36)
            p_c1 = L(lu, col_lv, 0.36 + col_h)
            self.add_cyl(p_c0, p_c1, 0.12, 0.11, segs=8, mk="wood_red")
            self.add_cyl(p_c0, (p_c0[0], p_c0[1], p_c0[2] + 0.10), 0.17, 0.16, segs=8, mk="marble_white")

        # Stele slabs mounted inside back wall (facing courtyard side -stele_side)
        in_sgn = -stele_side
        for i in range(n_bays):
            lu = -length * 0.5 + (i + 0.5) * bay_len
            # Carved marble sill + dark engraved calligraphy slab + gilded/wooden trim frame
            self.add_box(L(lu, wall_lv + in_sgn * 0.24, 0.65), (bay_len * 0.68, 0.16, 0.58), "marble_white", rot_z=ang)
            self.add_box(L(lu, wall_lv + in_sgn * 0.25, 1.72), (bay_len * 0.64, 0.14, 1.55), "stele_dark", rot_z=ang)
            self.add_box(L(lu, wall_lv + in_sgn * 0.22, 1.72), (bay_len * 0.72, 0.08, 1.66), "gold_trim", rot_z=ang)

        # Polychrome eave beam & pitched grey-tile roof
        self.add_box(L(0.0, col_lv, 0.36 + col_h - 0.14), (length + 0.5, 0.24, 0.26), "eave_teal", rot_z=ang)
        perp = Vector((-sa, ca, 0.0)) * (width * 0.64)
        v_s = Vector((p0[0], p0[1], z0 + 0.36 + col_h))
        v_e = Vector((p1[0], p1[1], z0 + 0.36 + col_h))
        ridge_h = 0.95
        mi_tile = self._mi("roof_gray")
        for side in (-1.0, 1.0):
            q = [v_s + perp * side, v_e + perp * side, v_e + Vector((0, 0, ridge_h)), v_s + Vector((0, 0, ridge_h))]
            qt = [p + Vector((0, 0, 0.12)) for p in q]
            vb = [self.bm.verts.new(p) for p in q]
            vt = [self.bm.verts.new(p) for p in qt]
            for quad in ([vb[0], vb[1], vb[2], vb[3]], [vt[3], vt[2], vt[1], vt[0]],
                         [vb[0], vb[1], vt[1], vt[0]], [vb[1], vb[2], vt[2], vt[1]],
                         [vb[2], vb[3], vt[3], vt[2]], [vb[3], vb[0], vt[0], vt[3]]):
                try:
                    f = self.bm.faces.new(quad)
                    f.material_index = mi_tile
                except ValueError:
                    pass
        self.add_box((cx, cy, z0 + 0.36 + col_h + ridge_h + 0.12), (length + 0.6, 0.20, 0.18), "roof_ridge", rot_z=ang)

    def add_corner_pavilion(self, cx, cy, z0=0.08):
        self.add_box((cx, cy, z0 + 0.20), (5.0, 5.0, 0.40), "stone_gray")
        for dx in (-1.85, 1.85):
            for dy in (-1.85, 1.85):
                self.add_cyl((cx + dx, cy + dy, z0 + 0.40), (cx + dx, cy + dy, z0 + 3.65), 0.14, 0.13, segs=8, mk="wood_red")
        self.add_box((cx, cy, z0 + 3.55), (4.2, 4.2, 0.28), "eave_teal")
        self.add_curved_xieshan_roof(
            cx, cy, z0 + 3.70, 5.6, 5.6, ridge_h=1.85, ridge_len_x=0.3,
            tile_mk="roof_gray", trim_mk="glaze_green", ridge_mk="roof_ridge",
            juanpeng=False, ribs_x=12
        )
        self.add_cyl((cx, cy, z0 + 5.55), (cx, cy, z0 + 6.25), 0.24, 0.06, segs=8, mk="gold_trim")

    def finalize(self):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        mesh = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        for mk in self.mat_order:
            mesh.materials.append(self.mats_dict[mk])
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.collection.objects.link(obj)
        return obj


def add_plaque_mesh(name, center, width, height, facing_y, mat_plaque, mat_frame):
    mesh = bpy.data.meshes.new(name)
    mesh.materials.append(mat_plaque)
    mesh.materials.append(mat_frame)
    bm = bmesh.new()
    cx, cy, cz = center
    hw, hh = width * 0.5, height * 0.5
    thick = 0.10
    mat_box = Matrix.Translation((cx, cy - facing_y * thick * 0.5, cz)) @ Matrix.Diagonal((width + 0.18, thick, height + 0.16, 1.0))
    bmesh.ops.create_cube(bm, size=1.0, matrix=mat_box)
    for f in bm.faces:
        f.material_index = 1

    fy = cy + facing_y * 0.02
    tilt = 0.08 * facing_y
    if facing_y < 0:
        verts = [(cx - hw, fy, cz - hh), (cx + hw, fy, cz - hh), (cx + hw, fy + tilt, cz + hh), (cx - hw, fy + tilt, cz + hh)]
    else:
        verts = [(cx + hw, fy, cz - hh), (cx - hw, fy, cz - hh), (cx - hw, fy + tilt, cz + hh), (cx + hw, fy + tilt, cz + hh)]
    face = bm.faces.new([bm.verts.new(v) for v in verts])
    face.material_index = 0
    uv_layer = bm.loops.layers.uv.new("UVMap")
    for loop, uv in zip(face.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
        loop[uv_layer].uv = uv
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


# ---------------------------------------------------------------------------
# 3. Ground, Architecture & Autumn Garden
# ---------------------------------------------------------------------------
def build_ground_and_courtyard(mats):
    g = MeshGroup("Chunhuaxuan_Ground_And_Court", mats)

    # Bounded diorama base: 90m (X in [-45, +45]) x 84m (Y in [-42, +42])
    g.add_box((0.0, 0.0, -0.92), (90.0, 84.0, 1.76), "soil_base")     # top -0.04
    g.add_box((0.0, 0.0, 0.00), (89.4, 83.4, 0.08), "grass")          # top +0.04
    # Plinth border trim
    g.add_box((0.0, -42.0, -0.88), (90.2, 0.55, 1.84), "stone_gray")
    g.add_box((0.0, 42.0, -0.88), (90.2, 0.55, 1.84), "stone_gray")
    g.add_box((-45.0, 0.0, -0.88), (0.55, 84.2, 1.84), "stone_gray")
    g.add_box((45.0, 0.0, -0.88), (0.55, 84.2, 1.84), "stone_gray")

    # Spacious Courtyard Brick Paving (X in [-27.5, +27.5], Y in [-29.0, +23.0], top z = +0.10)
    g.add_box((0.0, -3.0, 0.07), (55.0, 52.0, 0.06), "brick_court")
    # Central Axial Bluestone Imperial Way (top z = +0.13)
    g.add_box((0.0, -14.0, 0.115), (4.8, 42.0, 0.03), "path_stone")
    # Transverse stone cross-walkways (split east/west of central axial way to prevent coplanar overlap)
    g.add_box((-12.9, -4.5, 0.115), (21.0, 3.0, 0.03), "path_stone")
    g.add_box((12.9, -4.5, 0.115), (21.0, 3.0, 0.03), "path_stone")

    # Outer Vermilion Enclosure Wall behind Main Hall & Rear Garden (Y in [-26, +34])
    def add_wall(p0, p1):
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        length = math.hypot(dx, dy)
        ang = math.atan2(dy, dx)
        mx, my = (p0[0] + p1[0]) * 0.5, (p0[1] + p1[1]) * 0.5
        g.add_box((mx, my, 0.25), (length, 0.65, 0.50), "stone_gray", rot_z=ang)
        g.add_box((mx, my, 1.65), (length, 0.54, 2.30), "wall_red", rot_z=ang)
        g.add_box((mx, my, 2.92), (length, 0.74, 0.22), "roof_gray", rot_z=ang)
        g.add_box((mx, my, 3.08), (length, 0.24, 0.12), "roof_ridge", rot_z=ang)

    add_wall((-32.0, -25.5), (-32.0, 33.5))
    add_wall((32.0, -25.5), (32.0, 33.5))
    add_wall((-32.0, 33.5), (32.0, 33.5))
    add_wall((-32.0, -25.5), (-26.5, -25.5))
    add_wall((26.5, -25.5), (32.0, -25.5))

    return g.finalize()


def build_architecture(mats):
    g = MeshGroup("Chunhuaxuan_Palace_And_Stele_Galleries", mats)

    # 1. Monumental 7-Bay Main Hall「淳化轩」(cx=0, cy=+11.5, grey-tile green-trimmed xieshan)
    eave_z = g.add_qing_hall(
        0.0, 11.5, z0=0.08, bays=7, bay_w=3.95, depth=12.8, col_h=4.6,
        plinth_h=1.30, tile_mk="roof_gray", trim_mk="glaze_green", ridge_mk="roof_ridge",
        veranda=True, danbi=True
    )
    # Plaque: 自右向左横书「淳化轩」
    add_plaque_mesh(
        "Plaque_ChunhuaXuan", (0.0, 11.5 - 6.4 - 0.14, eave_z - 0.55),
        2.75, 0.86, -1.0, mats["plaque_chx"], mats["gold_trim"]
    )

    # 2. Central South Ceremonial Gatehouse (cy=-23.5, 3-bay linking south toward Hanjing Tang)
    g.add_qing_hall(
        0.0, -23.5, z0=0.08, bays=3, bay_w=3.8, depth=6.8, col_h=3.6,
        plinth_h=0.72, tile_mk="roof_gray", trim_mk="glaze_green", ridge_mk="roof_ridge",
        veranda=False, danbi=False
    )

    # 3. Encircling 《淳化阁帖》 Stele Gallery Corridors (East, West & South around courtyard)
    # West gallery (x = -23.5, y in [-21.0, +9.5]), back wall on West (-X -> stele_side=-1 at ang=+pi/2? Wait:
    # At ang = +pi/2 (from -21 to +9.5): local +X = (0,1), local +Y = (-1,0) = West! So outer West wall is stele_side = +1!
    g.add_stele_corridor((-23.5, -21.0), (-23.5, 9.5), z0=0.08, width=3.2, col_h=3.2, stele_side=1.0)
    # East gallery (x = +23.5, y in [-21.0, +9.5]), ang=+pi/2 -> outer East wall is local -Y -> stele_side = -1!
    g.add_stele_corridor((23.5, -21.0), (23.5, 9.5), z0=0.08, width=3.2, col_h=3.2, stele_side=-1.0)
    # South-West & South-East gallery wings flanking South Gate (y = -23.5, x in [-21.0, -7.2] and [+7.2, +21.0])
    # At ang = 0: local +X = (1,0), local +Y = (0,1) = North (courtyard!). So outer South wall is stele_side = -1!
    g.add_stele_corridor((-21.0, -23.5), (-7.5, -23.5), z0=0.08, width=3.2, col_h=3.2, stele_side=-1.0)
    g.add_stele_corridor((7.5, -23.5), (21.0, -23.5), z0=0.08, width=3.2, col_h=3.2, stele_side=-1.0)
    # Short East/West connecting links from main hall flanks to galleries
    g.add_stele_corridor((-21.5, 11.5), (-15.8, 11.5), z0=0.08, width=2.8, col_h=3.2, stele_side=1.0)
    g.add_stele_corridor((15.8, 11.5), (21.5, 11.5), z0=0.08, width=2.8, col_h=3.2, stele_side=1.0)

    # Symmetrical Corner Pavilions at SE & SW gallery turns
    g.add_corner_pavilion(-23.5, -23.5, z0=0.08)
    g.add_corner_pavilion(23.5, -23.5, z0=0.08)

    return g.finalize()


def build_landscape(mats):
    g = MeshGroup("Chunhuaxuan_Landscape_LateAutumn", mats)

    def add_pine(x, y, z0, h=9.0, scale=1.0):
        g.add_cyl((x, y, z0), (x, y, z0 + h * 0.68), 0.25 * scale, 0.15 * scale, segs=8, mk="bark")
        for dx, dy, dz, r, rz in (
            (0.0, 0.0, h * 0.62, 2.3 * scale, 0.80 * scale),
            (0.6 * scale, 0.3 * scale, h * 0.78, 1.9 * scale, 0.70 * scale),
            (-0.5 * scale, -0.4 * scale, h * 0.88, 1.65 * scale, 0.64 * scale),
            (0.05 * scale, 0.05 * scale, h * 0.99, 1.35 * scale, 0.56 * scale),
        ):
            g.add_icosphere((x + dx, y + dy, z0 + dz), r, 1, "pine_leaf", (1.0, 1.0, rz / r))

    def add_autumn_tree(x, y, z0, mk="ginkgo_gold", h=8.0, scale=1.0):
        g.add_cyl((x, y, z0), (x, y, z0 + h * 0.56), 0.22 * scale, 0.13 * scale, segs=8, mk="bark")
        g.add_icosphere((x, y, z0 + h * 0.76), 2.3 * scale, 1, mk, (1.05, 1.02, 0.90))
        g.add_icosphere((x + 0.8 * scale, y - 0.5 * scale, z0 + h * 0.66), 1.5 * scale, 1, mk, (1.0, 1.0, 0.88))

    # Courtyard pines in carved stone planters & central Taihu sculptural peak rock
    for px, py in ((-14.5, -13.5), (14.5, -13.5)):
        g.add_box((px, py, 0.35), (2.2, 2.2, 0.55), "stone_gray")
        add_pine(px, py, 0.60, h=8.0, scale=0.90)
    # Sculptural Taihu rock features on East/West courtyard corners
    for rx, ry in ((-15.5, -1.5), (15.5, -1.5)):
        g.add_box((rx, ry, 0.25), (2.4, 2.4, 0.35), "marble_white")
        g.add_icosphere((rx, ry, 1.35), 1.05, 1, "rock_taihu", (0.85, 0.85, 1.55))

    # Northern Rear Rockery Ridge (假山叠石, Y in [+23, +31])
    rock_mounds = [
        (-18.0, 26.5, 1.4, 3.2), (-9.0, 27.5, 1.8, 3.8), (0.0, 28.0, 2.2, 4.2),
        (9.5, 27.5, 1.7, 3.6), (18.5, 26.0, 1.3, 3.0),
    ]
    for rx, ry, rz, rr in rock_mounds:
        g.add_icosphere((rx, ry, rz), rr, 1, "rock_taihu", (1.35, 0.95, 0.85))
        g.add_icosphere((rx + 1.2, ry - 0.8, rz * 1.35), rr * 0.55, 1, "rock_taihu", (1.0, 0.9, 1.1))

    # Perimeter Autumn Pines, Golden Ginkgoes & Crimson Maples (clear of SW hero camera)
    for x, y, h, s in (
        (-38.0, 24.0, 9.6, 1.12), (-38.0, 4.0, 9.4, 1.10), (-38.0, -16.0, 9.0, 1.05),
        (-22.0, 37.0, 9.8, 1.15), (-4.0, 37.5, 9.6, 1.12), (16.0, 37.0, 9.6, 1.14),
        (37.5, 26.0, 9.4, 1.10), (37.5, 4.0, 9.2, 1.08), (37.5, -16.0, 8.8, 1.04),
        (26.0, -35.0, 8.8, 1.02),
    ):
        add_pine(x, y, 0.04, h=h, scale=s)

    for x, y, mk, h, s in (
        (-37.0, 34.0, "ginkgo_gold", 8.6, 1.08),
        (-12.0, 36.0, "maple_red", 7.8, 1.00),
        (8.0, 36.5, "ginkgo_gold", 8.8, 1.10),
        (28.0, 36.0, "maple_red", 7.8, 1.00),
        (38.0, 15.0, "ginkgo_gold", 8.4, 1.05),
        (38.0, -6.0, "maple_red", 7.6, 0.96),
        (-37.5, 14.0, "maple_red", 7.6, 0.98),
        (16.0, -35.5, "ginkgo_gold", 8.0, 1.00),
    ):
        add_autumn_tree(x, y, 0.04, mk=mk, h=h, scale=s)

    return g.finalize()


def build_hero_backdrop(mats):
    g = MeshGroup("Hero_Distant_Backdrop", mats)
    g.add_box((40.0, 40.0, -1.95), (900.0, 900.0, 0.20), "distant_ground")
    for hx, hy, hz, rx, ry, rz, rot in (
        (350.0, 220.0, -6.0, 210.0, 95.0, 34.0, 0.55),
        (210.0, 380.0, -6.0, 240.0, 105.0, 40.0, 0.30),
        (430.0, 10.0, -6.0, 180.0, 85.0, 26.0, -0.25),
    ):
        m = Matrix.Translation((hx, hy, hz)) @ Matrix.Rotation(rot, 4, "Z") @ Matrix.Diagonal((rx, ry, rz, 1.0))
        res = bmesh.ops.create_icosphere(g.bm, subdivisions=3, radius=1.0, matrix=m)
        mi = g._mi("distant_hills")
        vs = set(res["verts"])
        for f in g.bm.faces:
            if all(v in vs for v in f.verts):
                f.material_index = mi
    return g.finalize()


# ---------------------------------------------------------------------------
# 4. Rendering & Export
# ---------------------------------------------------------------------------
def setup_cycles(samples=44):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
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
    world = bpy.data.worlds.new("LateAutumn_Sky")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_disc = True
    sky.sun_elevation = math.radians(17.5)
    sky.sun_rotation = math.radians(136.0)
    sky.air_density = 1.15
    sky.aerosol_density = 1.10
    sky.ozone_density = 1.25
    bg.inputs["Strength"].default_value = 0.175
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def setup_studio_world():
    world = bpy.data.worlds.new("Studio_WarmIvory")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    lp = nt.nodes.new("ShaderNodeLightPath")
    bg_cam = nt.nodes.new("ShaderNodeBackground")
    bg_cam.inputs["Color"].default_value = (0.888, 0.863, 0.815, 1.0)
    bg_cam.inputs["Strength"].default_value = 1.0
    bg_light = nt.nodes.new("ShaderNodeBackground")
    bg_light.inputs["Color"].default_value = (0.95, 0.94, 0.92, 1.0)
    bg_light.inputs["Strength"].default_value = 0.55
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
    nt.links.new(bg_light.outputs["Background"], mix.inputs[1])
    nt.links.new(bg_cam.outputs["Background"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])

    sun_data = bpy.data.lights.new("Studio_Sun", type="SUN")
    sun_data.energy = 3.2
    sun_data.angle = math.radians(2.5)
    sun_data.color = (1.0, 0.96, 0.90)
    sun_obj = bpy.data.objects.new("Studio_Sun", sun_data)
    bpy.context.collection.objects.link(sun_obj)
    sun_obj.rotation_euler = (math.radians(48.0), math.radians(15.0), math.radians(-125.0))
    return sun_obj


def add_camera(name, loc, target, lens=35.0, ortho_scale=None):
    cam_data = bpy.data.cameras.new(name)
    if ortho_scale is not None:
        cam_data.type = "ORTHO"
        cam_data.ortho_scale = ortho_scale
    else:
        cam_data.type = "PERSP"
        cam_data.lens = lens
    cam_data.clip_start = 0.2
    cam_data.clip_end = 1500.0
    cam_obj = bpy.data.objects.new(name, cam_data)
    bpy.context.collection.objects.link(cam_obj)
    cam_obj.location = Vector(loc)
    cam_obj.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return cam_obj


def convert_png_to_webp(png_path, webp_path, quality=90, bg_hex=None):
    if bg_hex is None:
        code = (
            "from PIL import Image; "
            f"im = Image.open({str(png_path)!r}).convert('RGB'); "
            f"im.save({str(webp_path)!r}, 'WEBP', quality={quality}, method=6)"
        )
    else:
        r, g, b = bg_hex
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
    print(f"[EXPORT] {GLB_PATH.name}: {size_mb:.2f} MB (~{tris} tris)")


def main():
    clear_scene()
    mats = build_materials()

    build_ground_and_courtyard(mats)
    build_architecture(mats)
    build_landscape(mats)

    export_glb()

    backdrop = build_hero_backdrop(mats)
    setup_cycles(samples=44)
    setup_hero_world()

    scene = bpy.context.scene
    scene.render.resolution_x = 2940
    scene.render.resolution_y = 1912
    scene.render.resolution_percentage = 100

    cam_hero = add_camera("Cam_Hero", (-58.0, -58.0, 30.0), (0.0, 0.0, 4.2), lens=36.0)
    scene.camera = cam_hero
    tmp_hero = RENDERS_DIR / "_tmp_hero.png"
    scene.render.filepath = str(tmp_hero)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_hero, RENDERS_DIR / "chunhuaxuan-hero.webp", quality=90)

    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))

    bpy.data.objects.remove(backdrop, do_unlink=True)
    setup_studio_world()
    setup_cycles(samples=32)
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1200

    cam_front = add_camera("Cam_Front", (0.0, -125.0, 10.0), (0.0, 0.0, 4.5), ortho_scale=102.0)
    scene.camera = cam_front
    tmp_front = RENDERS_DIR / "_tmp_front.png"
    scene.render.filepath = str(tmp_front)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_front, RENDERS_DIR / "chunhuaxuan-front.webp", quality=88, bg_hex=(242, 239, 233))

    cam_side = add_camera("Cam_Side", (-125.0, 0.0, 10.0), (0.0, 0.0, 4.5), ortho_scale=96.0)
    scene.camera = cam_side
    tmp_side = RENDERS_DIR / "_tmp_side.png"
    scene.render.filepath = str(tmp_side)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_side, RENDERS_DIR / "chunhuaxuan-side.webp", quality=88, bg_hex=(242, 239, 233))

    cam_obl = add_camera("Cam_Oblique", (-76.0, -72.0, 58.0), (0.0, -1.0, 3.0), ortho_scale=116.0)
    scene.camera = cam_obl
    tmp_obl = RENDERS_DIR / "_tmp_oblique.png"
    scene.render.filepath = str(tmp_obl)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_obl, RENDERS_DIR / "chunhuaxuan-oblique.webp", quality=88, bg_hex=(242, 239, 233))

    print("[DONE] Chunhua Xuan 3D assets rendered successfully!")


if __name__ == "__main__":
    main()
