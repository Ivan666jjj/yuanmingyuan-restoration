#!/usr/bin/env python3
"""
Blender 5.3.1 Full-Environment Parametric Restoration Script
Scene: 圆明园 · 勤政亲贤 (Qinzheng Qinxian, Yuanmingyuan)
Historical Basis:
  - 1744 Imperial Silk Album 《圆明园四十景图咏·勤政亲贤》(Plate 2)
  - Qing Yangshi Lei plans & Tongzhi reconstruction archives; 《钦定日下旧闻考》卷八十
  - Located immediately east of Zhengda Guangming: south Qinzheng Gate, 5-bay main governance
    hall, symmetrical 3-bay side halls, eastern connecting veranda to Feiyun Xuan & lakeside garden
Outputs (relative to --out-dir or script directory):
  - qinzhengqinxian.glb (uncompressed core glTF 2.0, metric Y-up, <= 7 MB)
  - renders/qinzhengqinxian-hero.webp    (2940x1912, early-autumn golden sky)
  - renders/qinzhengqinxian-front.webp   (1920x1200, #F2EFE9 studio ortho - South facade)
  - renders/qinzhengqinxian-side.webp    (1920x1200, #F2EFE9 studio ortho - East/West side)
  - renders/qinzhengqinxian-oblique.webp (1920x1200, #F2EFE9 studio oblique)
"""

import argparse
import math
import os
import random
import subprocess
import sys
import tempfile
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector


REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from ymy_kit.photoreal import (
    add_feathered_tree,
    export_photoreal_glb,
    make_solid_pbr_mat,
    make_textured_pbr_mat,
)


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    parser = argparse.ArgumentParser(description="Build Qinzheng Qinxian 3D scene")
    parser.add_argument("--out-dir", type=str, default=None, help="Output directory")
    parser.add_argument("--glb-only", action="store_true", help="Export GLB without rendering views")
    parser.add_argument("--save-blend", action="store_true", help="Save .blend file to output directory")
    return parser.parse_args(argv)


ARGS = parse_args()
if ARGS.out_dir:
    OUT_DIR = Path(ARGS.out_dir).resolve()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    RENDERS_DIR = OUT_DIR / "renders"
    TEX_DIR = OUT_DIR / "textures"
    GLB_PATH = OUT_DIR / "qinzhengqinxian.glb"
else:
    OUT_DIR = REPO_ROOT / "public"
    RENDERS_DIR = REPO_ROOT / "public" / "images" / "3d"
    TEX_DIR = Path(tempfile.gettempdir()) / "ymy_plaques"
    GLB_PATH = REPO_ROOT / "public" / "models" / "qinzhengqinxian.glb"
RENDERS_DIR.mkdir(parents=True, exist_ok=True)
TEX_DIR.mkdir(parents=True, exist_ok=True)
GLB_PATH.parent.mkdir(parents=True, exist_ok=True)
BLEND_PATH = OUT_DIR / "圆明园勤政亲贤_全环境_v02.blend"

random.seed(1744)


# ---------------------------------------------------------------------------
# 1. Scene Reset & Material Library (Self-Contained PBR + Packed Plaque)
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
    """chars_rtl: visual left-to-right characters for right-to-left reading order."""
    out_p = TEX_DIR / filename
    code = f"""
import os
from PIL import Image, ImageDraw, ImageFont

w, h = 1080, 300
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
        font = ImageFont.truetype(fp, int(h * 0.54), index=idx)
        break
if font is None:
    font = ImageFont.load_default()

chars = {list(chars_rtl)!r}
pad_x = 120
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
    p_qzqx = generate_plaque_texture("_qinzheng_plaque.png", ["贤", "亲", "政", "勤"])
    return {
        "roof_gray": make_textured_pbr_mat("RoofGray", "roof_gray_tile", rough=0.52, normal_strength=1.30),
        "roof_ridge": make_textured_pbr_mat("RoofRidge", "roof_gray_tile", rough=0.50, normal_strength=1.20, tint=(0.74, 0.75, 0.78)),
        "gold_trim": make_solid_pbr_mat("GoldTrim", (0.78, 0.58, 0.18), roughness=0.26, metallic=0.84),
        "wood_red": make_textured_pbr_mat("WoodRed", "crimson_lacquer", rough=0.34, normal_strength=0.60, coat_weight=0.22),
        "eave_teal": make_solid_pbr_mat("EaveTeal", (0.06, 0.21, 0.19), roughness=0.50),
        "eave_blue": make_solid_pbr_mat("EaveBlue", (0.06, 0.11, 0.22), roughness=0.50),
        "wall_red": make_textured_pbr_mat("WallRed", "palace_wall_red", rough=0.82, normal_strength=0.95),
        "wall_gray": make_textured_pbr_mat("WallGray", "gray_brick_wall", rough=0.80, normal_strength=1.05),
        "window_paper": make_solid_pbr_mat("WindowPaper", (0.76, 0.72, 0.62), roughness=0.78),
        "lattice_dark": make_textured_pbr_mat("LatticeDark", "dark_timber", rough=0.44, normal_strength=0.65, coat_weight=0.12),
        "marble_white": make_textured_pbr_mat("MarbleWhite", "marble_white", rough=0.44, normal_strength=0.90),
        "stone_gray": make_textured_pbr_mat("StoneGray", "stone_revetment", rough=0.76, normal_strength=1.25),
        "brick_court": make_textured_pbr_mat("BrickCourt", "courtyard_brick", rough=0.78, normal_strength=1.15),
        "path_stone": make_textured_pbr_mat("PathStone", "imperial_road", rough=0.66, normal_strength=1.05),
        "rock_taihu": make_textured_pbr_mat("RockTaihu", "rock_taihu", rough=0.82, normal_strength=1.40),
        "lake_water": make_solid_pbr_mat("LakeWater", (0.055, 0.19, 0.175), roughness=0.05, coat_weight=0.85, specular=0.78),
        "lake_bed": make_solid_pbr_mat("LakeBed", (0.05, 0.09, 0.08), roughness=0.92),
        "grass": make_textured_pbr_mat("GrassEarlyAutumn", "grass_ground", rough=0.90, normal_strength=1.05),
        "soil_base": make_solid_pbr_mat("SoilBase", (0.20, 0.17, 0.14), roughness=0.92),
        "bark": make_textured_pbr_mat("Bark", "tree_bark", rough=0.92, normal_strength=1.35, has_rough=False),
        "pine_leaf": make_textured_pbr_mat("PineFoliage", "pine_bough", rough=0.84, normal_strength=1.0, alpha_clip=True, double_sided=True),
        "willow_leaf": make_textured_pbr_mat("WillowFoliage", "willow_bough", rough=0.82, normal_strength=0.90, alpha_clip=True, double_sided=True),
        "ginkgo_gold": make_textured_pbr_mat("GinkgoGold", "ginkgo_bough", rough=0.78, normal_strength=0.90, alpha_clip=True, double_sided=True),
        "distant_hills": make_solid_pbr_mat("DistantHills", (0.22, 0.31, 0.35), roughness=0.95),
        "distant_ground": make_solid_pbr_mat("DistantGround", (0.28, 0.32, 0.22), roughness=0.94),
        "plaque_qzqx": make_plaque_mat("PlaqueQZQX", p_qzqx),
    }


# ---------------------------------------------------------------------------
# 2. BMesh Builder Helpers
# ---------------------------------------------------------------------------
class MeshGroup:
    def __init__(self, name, mats_dict):
        self.name = name
        self.mats_dict = mats_dict
        self.mat_order = []
        self.mat_idx = {}
        self.bm = bmesh.new()
        self.uv_layer = self.bm.loops.layers.uv.new("UVMap")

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
        tile_mk="roof_gray", ridge_mk="roof_ridge", juanpeng=True, ribs_x=18, rot_z=0.0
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
        mi_ridge = self._mi(ridge_mk)
        for iy in range(ny):
            for ix in range(nx):
                f = self.bm.faces.new((grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix]))
                f.material_index = mi_tile
                f.smooth = True
                fb = self.bm.faces.new((bot_grid[iy][ix], bot_grid[iy + 1][ix], bot_grid[iy + 1][ix + 1], bot_grid[iy][ix + 1]))
                fb.material_index = mi_tile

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

        if juanpeng:
            for sy in (-0.34, 0.34):
                self.add_cyl(to_world(-rl, sy, roof_z(-rl, sy) + 0.06), to_world(rl, sy, roof_z(rl, sy) + 0.06), 0.085, 0.085, segs=5, mk=ridge_mk)
        else:
            rz = eave_z + ridge_h + 0.14
            self.add_box(to_world(0, 0, rz), (ridge_len_x + 0.35, 0.30, 0.32), ridge_mk, rot_z=rot_z)
            for sx in (-1.0, 1.0):
                self.add_box(to_world(sx * (rl + 0.04), 0, rz + 0.22), (0.30, 0.24, 0.38), "gold_trim", rot_z=rot_z)

        for sx in (-1.0, 1.0):
            for sy in (-1.0, 1.0):
                p_start = to_world(sx * rl, sy * (0.34 if juanpeng else 0.0), roof_z(sx * rl, sy * 0.34) + 0.10)
                p_mid = to_world(sx * (rl + (hx - rl) * 0.55), sy * hy * 0.55, roof_z(sx * (rl + (hx - rl) * 0.55), sy * hy * 0.55) + 0.08)
                p_end = to_world(sx * hx * 0.99, sy * hy * 0.99, roof_z(sx * hx * 0.99, sy * hy * 0.99) + 0.10)
                self.add_cyl(p_start, p_mid, 0.095, 0.088, segs=5, mk=ridge_mk)
                self.add_cyl(p_mid, p_end, 0.088, 0.082, segs=5, mk=ridge_mk)
                self.add_box(p_end + Vector((0, 0, 0.10)), (0.13, 0.13, 0.20), "gold_trim", rot_z=rot_z)

    def add_qing_hall(
        self, cx, cy, z0, bays, bay_w, depth, col_h, plinth_h=0.90,
        veranda=True, juanpeng=True, danbi=False, rot_z=0.0
    ):
        span_w = bays * bay_w
        plat_w = span_w + 3.2
        plat_d = depth + (3.2 if veranda else 2.2)
        rot_m = Matrix.Rotation(rot_z, 4, "Z")
        trans_m = Matrix.Translation((cx, cy, 0.0)) @ rot_m

        def W(lx, ly, lz):
            return trans_m @ Vector((lx, ly, lz))

        # Two-tier marble Sumeru plinth (no coplanar overlap!)
        if plinth_h > 0.75:
            h1 = plinth_h * 0.48
            h2 = plinth_h - h1
            self.add_box((cx, cy, z0 + h1 * 0.5), (plat_w, plat_d, h1), "stone_gray", rot_z=rot_z)
            self.add_box((cx, cy, z0 + h1 + h2 * 0.5), (plat_w - 0.36, plat_d - 0.36, h2), "marble_white", rot_z=rot_z)
        else:
            self.add_box((cx, cy, z0 + plinth_h * 0.5), (plat_w, plat_d, plinth_h), "stone_gray", rot_z=rot_z)
        top_z = z0 + plinth_h
        # Raised brick floor on platform (+0.03m cleanly above marble top)
        self.add_box((cx, cy, top_z + 0.015), (plat_w - 0.65, plat_d - 0.65, 0.03), "brick_court", rot_z=rot_z)

        # Front stairs (single central or triple for main hall)
        if danbi:
            for sx_off, sw, is_d in ((0.0, 4.2, True), (-6.8, 2.4, False), (6.8, 2.4, False)):
                steps = 6
                sd = 2.0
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
                self.add_box(p_st, (min(3.4, span_w * 0.36), 0.37, sh), "marble_white", rot_z=rot_z)

        # Columns & plinth stones
        col_ys = (-depth * 0.5, depth * 0.5)
        for i in range(bays + 1):
            lx = -span_w * 0.5 + i * bay_w
            for ly in col_ys:
                p0 = W(lx, ly, top_z + 0.03)
                p1 = W(lx, ly, top_z + col_h)
                self.add_cyl(p0, p1, 0.18, 0.17, segs=10, mk="wood_red")
                self.add_cyl(p0, p0 + Vector((0, 0, 0.14)), 0.26, 0.24, segs=10, mk="marble_white")

        # Architrave & Qing polychrome eave lintels
        for ly in col_ys:
            self.add_box(W(0.0, ly, top_z + col_h - 0.18), (span_w + 0.5, 0.34, 0.38), "eave_teal", rot_z=rot_z)
            self.add_box(W(0.0, ly, top_z + col_h - 0.44), (span_w + 0.3, 0.28, 0.22), "eave_blue", rot_z=rot_z)
        for lx in (-span_w * 0.5, span_w * 0.5):
            self.add_box(W(lx, 0.0, top_z + col_h - 0.18), (0.34, depth + 0.3, 0.38), "eave_teal", rot_z=rot_z)

        # Recessed core room & lattice facade doors/windows
        inner_w = span_w - 0.6
        inner_d = depth - (2.4 if veranda else 0.8)
        self.add_box(W(0.0, 0.0, top_z + col_h * 0.48), (inner_w, inner_d, col_h * 0.92), "wall_gray", rot_z=rot_z)
        # Front lattice doors/windows
        for i in range(bays):
            lx = -span_w * 0.5 + (i + 0.5) * bay_w
            is_door = (i == bays // 2) or (bays >= 5 and abs(i - bays // 2) <= 1)
            if is_door:
                self.add_box(W(lx, -inner_d * 0.5 - 0.05, top_z + col_h * 0.42), (bay_w - 0.55, 0.12, col_h * 0.80), "lattice_dark", rot_z=rot_z)
                self.add_box(W(lx, -inner_d * 0.5 - 0.07, top_z + col_h * 0.56), (bay_w - 0.80, 0.10, col_h * 0.38), "window_paper", rot_z=rot_z)
            else:
                self.add_box(W(lx, -inner_d * 0.5 - 0.05, top_z + col_h * 0.20), (bay_w - 0.40, 0.14, col_h * 0.38), "wall_red", rot_z=rot_z)
                self.add_box(W(lx, -inner_d * 0.5 - 0.05, top_z + col_h * 0.58), (bay_w - 0.65, 0.10, col_h * 0.36), "window_paper", rot_z=rot_z)

        # Roof
        self.add_curved_xieshan_roof(
            cx, cy, top_z + col_h, span_w + 2.4, depth + 2.4,
            ridge_h=depth * 0.33, ridge_len_x=span_w * 0.68,
            tile_mk="roof_gray", ridge_mk="roof_ridge", juanpeng=juanpeng,
            ribs_x=max(12, bays * 4), rot_z=rot_z
        )
        return top_z + col_h

    def add_balustrade_line(self, p0, p1, z_base, h=0.88, mk="marble_white", post_step=2.2):
        v0, v1 = Vector((p0[0], p0[1], z_base)), Vector((p1[0], p1[1], z_base))
        dv = v1 - v0
        length = dv.length
        if length < 0.3:
            return
        ang = math.atan2(dv.y, dv.x)
        mid = (v0 + v1) * 0.5
        self.add_box((mid.x, mid.y, z_base + h * 0.42), (length, 0.16, h * 0.60), mk, rot_z=ang)
        self.add_box((mid.x, mid.y, z_base + h * 0.84), (length, 0.20, 0.12), mk, rot_z=ang)
        n_posts = max(2, int(round(length / post_step)) + 1)
        for i in range(n_posts):
            p = v0.lerp(v1, i / (n_posts - 1))
            self.add_box((p.x, p.y, z_base + h * 0.52), (0.24, 0.24, h + 0.14), mk, rot_z=ang)

    def add_corridor(self, p0, p1, z0=0.0, width=2.4, col_h=3.0):
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        length = math.hypot(dx, dy)
        if length < 0.4:
            return
        ang = math.atan2(dy, dx)
        cx, cy = (p0[0] + p1[0]) * 0.5, (p0[1] + p1[1]) * 0.5
        self.add_box((cx, cy, z0 + 0.16), (length + 0.4, width + 0.5, 0.32), "stone_gray", rot_z=ang)
        n_bays = max(1, round(length / 3.2))
        ca, sa = math.cos(ang), math.sin(ang)
        for i in range(n_bays + 1):
            lx = (i / n_bays - 0.5) * length
            for sy in (-width * 0.46, width * 0.46):
                wx = cx + lx * ca - sy * sa
                wy = cy + lx * sa + sy * ca
                self.add_cyl((wx, wy, z0 + 0.32), (wx, wy, z0 + col_h), 0.11, 0.10, segs=8, mk="wood_red")
        self.add_box((cx, cy, z0 + col_h - 0.12), (length + 0.5, width + 0.2, 0.22), "eave_teal", rot_z=ang)
        # Pitched corridor roof
        perp = Vector((-sa, ca, 0.0)) * (width * 0.65)
        v_s = Vector((p0[0], p0[1], z0 + col_h))
        v_e = Vector((p1[0], p1[1], z0 + col_h))
        ridge_h = 0.85
        for side in (-1.0, 1.0):
            q = [v_s + perp * side, v_e + perp * side, v_e + Vector((0, 0, ridge_h)), v_s + Vector((0, 0, ridge_h))]
            qt = [p + Vector((0, 0, 0.12)) for p in q]
            mi = self._mi("roof_gray")
            vb = [self.bm.verts.new(p) for p in q]
            vt = [self.bm.verts.new(p) for p in qt]
            for quad in ([vb[0], vb[1], vb[2], vb[3]], [vt[3], vt[2], vt[1], vt[0]],
                         [vb[0], vb[1], vt[1], vt[0]], [vb[1], vb[2], vt[2], vt[1]],
                         [vb[2], vb[3], vt[3], vt[2]], [vb[3], vb[0], vt[0], vt[3]]):
                try:
                    f = self.bm.faces.new(quad)
                    f.material_index = mi
                except ValueError:
                    pass
        self.add_box((cx, cy, z0 + col_h + ridge_h + 0.12), (length + 0.6, 0.18, 0.16), "roof_ridge", rot_z=ang)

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
    res = bmesh.ops.create_cube(bm, size=1.0, matrix=mat_box)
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
# 3. Ground, East Pond, Courtyard & Palace Architecture
# ---------------------------------------------------------------------------
def build_ground_and_pond(mats):
    g = MeshGroup("Terrain_Ground_And_Pond", mats)

    # Bounded plinth: 88m (X in [-44, +44]) x 78m (Y in [-39, +39])
    g.add_box((0.0, 0.0, -1.42), (88.0, 78.0, 0.76), "soil_base")     # top -1.04
    g.add_box((0.0, 0.0, -0.84), (87.8, 77.8, 0.28), "lake_bed")      # top -0.70
    # East garden pond water (X in [+18, +42], Y in [-32, +32]) at z = -0.38
    g.add_box((30.0, 0.0, -0.44), (24.0, 64.0, 0.12), "lake_water")   # water top -0.38

    # West/Central Land Platform (X in [-44, +19.5], Y in [-39, +39]) -> top z = +0.04
    g.add_box((-12.25, 0.0, -0.52), (63.5, 78.0, 1.06), "soil_base")  # top +0.01
    g.add_box((-12.25, 0.0, 0.03), (63.3, 77.6, 0.04), "grass")       # top +0.05
    # East shore land strips (North y in [+26, +39], South y in [-39, -26], East x in [+39, +44])
    g.add_box((31.75, 32.5, -0.52), (24.5, 13.0, 1.06), "soil_base")
    g.add_box((31.75, 32.5, 0.03), (24.3, 12.8, 0.04), "grass")
    g.add_box((31.75, -32.5, -0.52), (24.5, 13.0, 1.06), "soil_base")
    g.add_box((31.75, -32.5, 0.03), (24.3, 12.8, 0.04), "grass")
    g.add_box((41.5, 0.0, -0.52), (5.0, 52.0, 1.06), "soil_base")
    g.add_box((41.5, 0.0, 0.03), (4.8, 51.8, 0.04), "grass")

    # Bluestone Pond Embankments (top z = +0.20, clearly above -0.38 water!)
    g.add_box((19.5, 0.0, -0.35), (0.85, 52.8, 1.10), "stone_gray")
    g.add_box((39.0, 0.0, -0.35), (0.85, 52.8, 1.10), "stone_gray")
    g.add_box((29.25, 26.0, -0.35), (20.2, 0.85, 1.10), "stone_gray")
    g.add_box((29.25, -26.0, -0.35), (20.2, 0.85, 1.10), "stone_gray")

    # Plinth border trim
    g.add_box((0.0, -39.0, -0.90), (88.2, 0.55, 1.84), "stone_gray")
    g.add_box((0.0, 39.0, -0.90), (88.2, 0.55, 1.84), "stone_gray")
    g.add_box((-44.0, 0.0, -0.90), (0.55, 78.2, 1.84), "stone_gray")
    g.add_box((44.0, 0.0, -0.90), (0.55, 78.2, 1.84), "stone_gray")

    # Governance Courtyard Brick Paving (X in [-30, +6], Y in [-29, +29], top z = +0.10)
    g.add_box((-12.0, 0.0, 0.075), (36.0, 58.0, 0.05), "brick_court")
    # Central Axial Bluestone Imperial Way (top z = +0.13)
    g.add_box((-12.0, -10.5, 0.115), (4.2, 36.0, 0.03), "path_stone")
    # East path across marble bridge
    g.add_box((12.8, -10.5, 0.08), (13.4, 2.8, 0.06), "path_stone")

    g.finalize()

    # Single-Arch White Marble Bridge over East Pond (cx=29.25, cy=-10.5, X in [19.5, 39.0])
    br = MeshGroup("Bldg_Marble_Bridge", mats)
    segs = 14
    bx0, bx1 = 19.6, 38.9
    for i in range(segs):
        t0, t1 = i / segs, (i + 1) / segs
        tm = (t0 + t1) * 0.5
        xm = bx0 + (bx1 - bx0) * tm
        dx = (bx1 - bx0) / segs + 0.08
        arch_z = 0.25 + 1.45 * math.sin(tm * math.pi)
        br.add_box((xm, -10.5, arch_z), (dx, 3.4, 0.34), "marble_white")
        for sy in (-1.55, 1.55):
            br.add_box((xm, -10.5 + sy, arch_z + 0.48), (dx * 0.92, 0.16, 0.62), "marble_white")
    # Bridge end posts
    for bx in (bx0 + 0.3, bx1 - 0.3):
        for sy in (-1.55, 1.55):
            br.add_box((bx, -10.5 + sy, 0.72), (0.28, 0.28, 1.02), "marble_white")
    br.finalize()

    # Vermilion Palace Courtyard Enclosure Walls (X in [-30, +6], Y in [-25, +28])
    cw = MeshGroup("Bldg_Courtyard_Walls", mats)

    def add_court_wall(p0, p1):
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        length = math.hypot(dx, dy)
        if length < 0.2:
            return
        ang = math.atan2(dy, dx)
        mx, my = (p0[0] + p1[0]) * 0.5, (p0[1] + p1[1]) * 0.5
        cw.add_box((mx, my, 0.25), (length, 0.62, 0.50), "stone_gray", rot_z=ang)
        cw.add_box((mx, my, 1.65), (length, 0.52, 2.30), "wall_red", rot_z=ang)
        cw.add_box((mx, my, 2.92), (length, 0.72, 0.22), "roof_gray", rot_z=ang)
        cw.add_box((mx, my, 3.08), (length, 0.24, 0.12), "roof_ridge", rot_z=ang)

    # West, North, East (with veranda pass-through), South (split around Qinzheng Gate)
    add_court_wall((-30.0, -24.5), (-30.0, 28.0))
    add_court_wall((-30.0, 28.0), (6.0, 28.0))
    add_court_wall((6.0, -24.5), (6.0, 2.0))
    add_court_wall((6.0, 10.5), (6.0, 28.0))
    add_court_wall((-30.0, -24.5), (-18.2, -24.5))
    add_court_wall((-5.8, -24.5), (6.0, -24.5))

    return cw.finalize()


def build_palace_complex(mats):
    # 1. Main Hall: 5-bay 勤政亲贤殿 (cx=-12.0, cy=+4.5, rolled-ridge grey-tile hip-and-gable)
    main_h = MeshGroup("Bldg_Main_Hall_QinzhengQinxian", mats)
    eave_z = main_h.add_qing_hall(
        -12.0, 4.5, z0=0.05, bays=5, bay_w=4.1, depth=11.4, col_h=4.4,
        plinth_h=1.22, veranda=True, juanpeng=True, danbi=True
    )
    main_obj = main_h.finalize()
    # Plaque: 自右向左横书「勤政亲贤」
    add_plaque_mesh(
        "Plaque_QinzhengQinxian", (-12.0, 4.5 - 5.7 - 0.14, eave_z - 0.55),
        2.95, 0.84, -1.0, mats["plaque_qzqx"], mats["gold_trim"]
    )

    # 2. South Palace Gate: 3-bay 勤政门 (cx=-12.0, cy=-24.5)
    gate = MeshGroup("Bldg_South_Gate_Qinzhengmen", mats)
    gate.add_qing_hall(
        -12.0, -24.5, z0=0.05, bays=3, bay_w=3.9, depth=7.0, col_h=3.6,
        plinth_h=0.68, veranda=False, juanpeng=True, danbi=False
    )
    gate.finalize()

    # 3. Symmetrical East & West 3-bay Side Halls (配殿, cy=-10.0)
    west = MeshGroup("Bldg_West_Side_Hall", mats)
    west.add_qing_hall(
        -25.2, -10.0, z0=0.05, bays=3, bay_w=3.6, depth=6.6, col_h=3.4,
        plinth_h=0.62, veranda=False, juanpeng=True, danbi=False, rot_z=math.pi * 0.5
    )
    west.finalize()

    east = MeshGroup("Bldg_East_Side_Hall", mats)
    east.add_qing_hall(
        1.2, -10.0, z0=0.05, bays=3, bay_w=3.6, depth=6.6, col_h=3.4,
        plinth_h=0.62, veranda=False, juanpeng=True, danbi=False, rot_z=-math.pi * 0.5
    )
    east.finalize()

    # 4. Rear Study Hall (北殿, cx=-12.0, cy=+21.5)
    rear = MeshGroup("Bldg_Rear_Study_Hall", mats)
    rear.add_qing_hall(
        -12.0, 21.5, z0=0.05, bays=5, bay_w=3.6, depth=8.2, col_h=3.8,
        plinth_h=0.78, veranda=True, juanpeng=True, danbi=False
    )
    rear.finalize()

    # 5. East Wing Connecting Veranda & Lakeside Pavilion「飞云轩」(cx=+14.8, cy=+6.5)
    feiyun = MeshGroup("Bldg_East_Veranda_And_Feiyunxuan", mats)
    feiyun.add_corridor((-1.2, 6.5), (10.5, 6.5), z0=0.05, width=2.3, col_h=3.0)
    feiyun.add_qing_hall(
        14.8, 6.5, z0=0.05, bays=3, bay_w=3.4, depth=6.8, col_h=3.5,
        plinth_h=0.70, veranda=True, juanpeng=True, danbi=False, rot_z=-math.pi * 0.5
    )
    # Lakeside marble balustrade in front of Feiyun Xuan
    feiyun.add_balustrade_line((19.0, -3.5), (19.0, 16.5), 0.20, h=0.84, post_step=2.5)
    feiyun.finalize()

    return main_obj


def build_landscape(mats):
    g = MeshGroup("Foliage_EarlyAutumn", mats)
    rng = random.Random(1744)
    bark_mi = g._mi("bark")
    pine_mi = g._mi("pine_leaf")
    willow_mi = g._mi("willow_leaf")
    ginkgo_mi = g._mi("ginkgo_gold")

    # Courtyard pines in octagonal white-marble planters (八角树池)
    for px, py in ((-20.5, -17.5), (-3.5, -17.5), (-20.5, -2.5), (-3.5, -2.5)):
        g.add_cyl((px, py, 0.04), (px, py, 0.54), 1.38, 1.38, segs=8, mk="marble_white")
        g.add_cyl((px, py, 0.54), (px, py, 0.64), 1.48, 1.48, segs=8, mk="stone_gray")
        g.add_cyl((px, py, 0.50), (px, py, 0.59), 1.16, 1.16, segs=8, mk="soil_base")
        add_feathered_tree(g.bm, g.uv_layer, bark_mi, pine_mi, px, py, 0.56, style="pine", scale=0.84, height=7.6, rng=rng)

    # Outer garden pines, willows & subtle early-autumn ginkgoes (kept clear of SW hero camera!)
    for x, y, h, s in (
        (-36.5, 22.0, 9.6, 1.06), (-36.5, 4.0, 9.4, 1.04), (-36.5, -16.0, 9.0, 1.00),
        (-22.0, 33.5, 9.8, 1.08), (-4.0, 33.5, 9.4, 1.06), (14.0, 33.0, 9.6, 1.08),
        (32.0, 33.0, 9.2, 1.04), (38.0, -32.0, 8.6, 0.96), (16.0, -33.0, 8.8, 0.98),
    ):
        add_feathered_tree(g.bm, g.uv_layer, bark_mi, pine_mi, x, y, 0.04, style="pine", scale=s, height=h, rng=rng)

    for x, y, h, s in (
        (17.5, 18.5, 7.6, 1.00), (17.5, -19.5, 7.4, 0.98),
        (40.5, 16.0, 7.8, 1.02), (40.5, -18.0, 7.5, 0.98), (24.0, 31.5, 7.6, 1.00),
    ):
        add_feathered_tree(g.bm, g.uv_layer, bark_mi, willow_mi, x, y, 0.04, style="willow", scale=s, height=h, rng=rng)

    for x, y, h, s in ((-35.0, 32.0, 8.4, 1.02), (6.0, 32.5, 8.2, 0.98), (36.5, 29.0, 8.0, 0.96)):
        add_feathered_tree(g.bm, g.uv_layer, bark_mi, ginkgo_mi, x, y, 0.04, style="ginkgo", scale=s, height=h, rng=rng)

    # Taihu rockeries flanking pond & rear north garden
    for rx, ry, rr in ((21.5, 21.5, 1.65), (36.5, 20.5, 1.75), (35.5, -21.0, 1.55), (-25.0, 32.0, 1.60), (2.0, 32.0, 1.50)):
        g.add_icosphere((rx, ry, 0.70), rr, 1, "rock_taihu", (1.25, 0.95, 0.90))
        g.add_icosphere((rx + 1.1, ry - 0.6, 0.45), rr * 0.65, 1, "rock_taihu", (1.1, 0.9, 0.80))

    return g.finalize()


def build_hero_backdrop(mats):
    g = MeshGroup("Hero_Distant_Backdrop", mats)
    g.add_box((40.0, 40.0, -1.95), (900.0, 900.0, 0.20), "distant_ground")
    for hx, hy, hz, rx, ry, rz, rot in (
        (340.0, 220.0, -6.0, 210.0, 95.0, 34.0, 0.55),
        (200.0, 380.0, -6.0, 240.0, 105.0, 40.0, 0.30),
        (430.0, 20.0, -6.0, 180.0, 85.0, 26.0, -0.25),
    ):
        m = Matrix.Translation((hx, hy, hz)) @ Matrix.Rotation(rot, 4, "Z") @ Matrix.Diagonal((rx, ry, rz, 1.0))
        res = bmesh.ops.create_icosphere(g.bm, subdivisions=4, radius=1.0, matrix=m)
        mi = g._mi("distant_hills")
        vs = set(res["verts"])
        for f in g.bm.faces:
            if all(v in vs for v in f.verts):
                f.material_index = mi
                f.smooth = True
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
    sky.sun_elevation = math.radians(18.5)
    sky.sun_rotation = math.radians(132.0)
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
    export_photoreal_glb(GLB_PATH, exclude_names=("Hero_Distant_Backdrop",), image_quality=82, warn_mb=7.0)


def main():
    clear_scene()
    mats = build_materials()

    build_ground_and_pond(mats)
    build_palace_complex(mats)
    build_landscape(mats)

    export_glb()
    if ARGS.glb_only:
        return

    backdrop = build_hero_backdrop(mats)
    setup_cycles(samples=44)
    setup_hero_world()

    scene = bpy.context.scene
    scene.render.resolution_x = 2940
    scene.render.resolution_y = 1912
    scene.render.resolution_percentage = 100

    cam_hero = add_camera("Cam_Hero", (-56.0, -56.0, 29.0), (2.0, -2.0, 4.2), lens=36.0)
    scene.camera = cam_hero
    tmp_hero = RENDERS_DIR / "_tmp_hero.png"
    scene.render.filepath = str(tmp_hero)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_hero, RENDERS_DIR / "qinzhengqinxian-hero.webp", quality=90)

    if ARGS.save_blend:
        bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))

    bpy.data.objects.remove(backdrop, do_unlink=True)
    setup_studio_world()
    setup_cycles(samples=32)
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1200

    cam_front = add_camera("Cam_Front", (0.0, -120.0, 10.0), (0.0, 0.0, 4.5), ortho_scale=98.0)
    scene.camera = cam_front
    tmp_front = RENDERS_DIR / "_tmp_front.png"
    scene.render.filepath = str(tmp_front)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_front, RENDERS_DIR / "qinzhengqinxian-front.webp", quality=88, bg_hex=(242, 239, 233))

    cam_side = add_camera("Cam_Side", (-120.0, 0.0, 10.0), (0.0, 0.0, 4.5), ortho_scale=92.0)
    scene.camera = cam_side
    tmp_side = RENDERS_DIR / "_tmp_side.png"
    scene.render.filepath = str(tmp_side)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_side, RENDERS_DIR / "qinzhengqinxian-side.webp", quality=88, bg_hex=(242, 239, 233))

    cam_obl = add_camera("Cam_Oblique", (-72.0, -68.0, 56.0), (0.0, -1.0, 3.0), ortho_scale=110.0)
    scene.camera = cam_obl
    tmp_obl = RENDERS_DIR / "_tmp_oblique.png"
    scene.render.filepath = str(tmp_obl)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_obl, RENDERS_DIR / "qinzhengqinxian-oblique.webp", quality=88, bg_hex=(242, 239, 233))

    print("[DONE] Qinzheng Qinxian 3D assets rendered successfully!")


if __name__ == "__main__":
    main()
