#!/usr/bin/env python3
"""
Blender 5.3.1 Full-Environment Parametric Restoration Script
Scene: 圆明园 · 镂月开云 (Louyue Kaiyun / Peony Terrace, Yuanmingyuan)
Historical Basis:
  - 1744 Imperial Silk Album 《圆明园四十景图咏·镂月开云》(Plate 4, Peony Terrace / 牡丹台)
  - Qing Yangshi Lei plans, 《钦定日下旧闻考》 & southeast Hou Hu site surveys
  - Built in unpainted golden Phoebe zhennan nanmu timber (金丝楠木不施丹雘) under plain grey
    rolled-ridge hip-and-gable roofs, fronted by tiered white-stone peony terraces overlooking Hou Hu
Outputs (relative to --out-dir or script directory):
  - louyuekaiyun.glb (uncompressed core glTF 2.0, metric Y-up, <= 7 MB)
  - renders/louyuekaiyun-hero.webp    (2940x1912, late-spring blooming peony light)
  - renders/louyuekaiyun-front.webp   (1920x1200, #F2EFE9 studio ortho - South facade)
  - renders/louyuekaiyun-side.webp    (1920x1200, #F2EFE9 studio ortho - West side)
  - renders/louyuekaiyun-oblique.webp (1920x1200, #F2EFE9 studio oblique)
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
    parser = argparse.ArgumentParser(description="Build Louyue Kaiyun 3D scene")
    parser.add_argument("--out-dir", type=str, default=None, help="Output directory")
    return parser.parse_args(argv)


ARGS = parse_args()
OUT_DIR = Path(ARGS.out_dir).resolve() if ARGS.out_dir else Path(__file__).resolve().parent
OUT_DIR.mkdir(parents=True, exist_ok=True)
RENDERS_DIR = OUT_DIR / "renders"
TEX_DIR = OUT_DIR / "textures"
RENDERS_DIR.mkdir(parents=True, exist_ok=True)
TEX_DIR.mkdir(parents=True, exist_ok=True)
GLB_PATH = OUT_DIR / "louyuekaiyun.glb"
BLEND_PATH = OUT_DIR / "圆明园镂月开云_全环境_v01.blend"

random.seed(1722)


# ---------------------------------------------------------------------------
# 1. Scene Reset & Material Library (Golden Nanmu Timber + Spring Peonies!)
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
    p_lyky = generate_plaque_texture("plaque_louyuekaiyun.png", ["云", "开", "月", "镂"])
    return {
        "roof_gray": make_mat("RoofGray", (0.16, 0.17, 0.185), roughness=0.62),
        "roof_ridge": make_mat("RoofRidge", (0.12, 0.13, 0.145), roughness=0.56),
        "gold_trim": make_mat("GoldTrim", (0.78, 0.58, 0.18), roughness=0.28, metallic=0.76),
        # Unpainted golden Phoebe zhennan nanmu timber (金丝楠木本色)
        "timber_nanmu": make_mat("TimberNanmu", (0.48, 0.31, 0.15), roughness=0.40, coat=0.14),
        "lattice_nanmu": make_mat("LatticeNanmu", (0.34, 0.20, 0.095), roughness=0.48),
        "eave_subtle": make_mat("EaveSubtleCarved", (0.28, 0.22, 0.14), roughness=0.50),
        "wall_gray": make_mat("WallGray", (0.36, 0.355, 0.34), roughness=0.80),
        "wall_cream": make_mat("WallCream", (0.75, 0.72, 0.65), roughness=0.76),
        "window_paper": make_mat("WindowPaper", (0.85, 0.80, 0.71), roughness=0.66),
        "marble_white": make_mat("MarbleWhite", (0.79, 0.76, 0.70), roughness=0.48),
        "stone_gray": make_mat("StoneGray", (0.43, 0.42, 0.39), roughness=0.76),
        "brick_court": make_mat("BrickCourt", (0.35, 0.34, 0.32), roughness=0.82),
        "path_stone": make_mat("PathStone", (0.58, 0.55, 0.50), roughness=0.70),
        "rock_taihu": make_mat("RockTaihu", (0.38, 0.36, 0.34), roughness=0.84),
        "lake_water": make_mat("LakeWater", (0.055, 0.20, 0.185), roughness=0.05, coat=0.80),
        "lake_bed": make_mat("LakeBed", (0.05, 0.09, 0.08), roughness=0.92),
        "grass_spring": make_mat("GrassSpring", (0.16, 0.34, 0.11), roughness=0.86),
        "soil_dark": make_mat("SoilPeonyBed", (0.17, 0.13, 0.095), roughness=0.92),
        "soil_base": make_mat("SoilBase", (0.24, 0.21, 0.17), roughness=0.90),
        "bark": make_mat("Bark", (0.20, 0.14, 0.095), roughness=0.86),
        "pine_leaf": make_mat("PineFoliage", (0.06, 0.18, 0.06), roughness=0.78),
        "willow_leaf": make_mat("WillowSpring", (0.19, 0.38, 0.12), roughness=0.76),
        "bamboo_leaf": make_mat("BambooFresh", (0.14, 0.34, 0.11), roughness=0.74),
        "peony_leaf": make_mat("PeonyFoliage", (0.11, 0.26, 0.08), roughness=0.78),
        "peony_crimson": make_mat("PeonyCrimson", (0.72, 0.09, 0.16), roughness=0.55),
        "peony_pink": make_mat("PeonyRosePink", (0.86, 0.38, 0.52), roughness=0.52),
        "peony_white": make_mat("PeonyIvory", (0.92, 0.89, 0.83), roughness=0.50),
        "peony_gold": make_mat("PeonyImperialGold", (0.88, 0.68, 0.22), roughness=0.52),
        "distant_hills": make_mat("DistantHills", (0.22, 0.32, 0.36), roughness=0.95),
        "distant_ground": make_mat("DistantGround", (0.30, 0.38, 0.22), roughness=0.94),
        "plaque_lyky": make_plaque_mat("PlaqueLYKY", p_lyky),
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

    def add_cyl(self, p0, p1, r0, r1=None, segs=8, mk="timber_nanmu"):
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
        tile_mk="roof_gray", ridge_mk="roof_ridge", juanpeng=True, ribs_x=16, rot_z=0.0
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
            return eave_z + ridge_h * curve + 0.28 * corner

        nx, ny = 12, 8
        grid, bot_grid = [], []
        for iy in range(ny + 1):
            row, brow = [], []
            ly = -hy + (2.0 * hy) * (iy / ny)
            for ix in range(nx + 1):
                lx = -hx + (2.0 * hx) * (ix / nx)
                z = roof_z(lx, ly)
                row.append(self.bm.verts.new(to_world(lx, ly, z)))
                brow.append(self.bm.verts.new(to_world(lx, ly, z - 0.14)))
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
                self.add_cyl(p0, p1, 0.038, 0.038, segs=4, mk=tile_mk)
                self.add_cyl(p1, p2, 0.038, 0.038, segs=4, mk=tile_mk)

        if juanpeng:
            for sy in (-0.32, 0.32):
                self.add_cyl(to_world(-rl, sy, roof_z(-rl, sy) + 0.06), to_world(rl, sy, roof_z(rl, sy) + 0.06), 0.08, 0.08, segs=5, mk=ridge_mk)
        else:
            rz = eave_z + ridge_h + 0.12
            self.add_box(to_world(0, 0, rz), (ridge_len_x + 0.3, 0.26, 0.28), ridge_mk, rot_z=rot_z)

        for sx in (-1.0, 1.0):
            for sy in (-1.0, 1.0):
                p_start = to_world(sx * rl, sy * (0.32 if juanpeng else 0.0), roof_z(sx * rl, sy * 0.32) + 0.10)
                p_mid = to_world(sx * (rl + (hx - rl) * 0.55), sy * hy * 0.55, roof_z(sx * (rl + (hx - rl) * 0.55), sy * hy * 0.55) + 0.08)
                p_end = to_world(sx * hx * 0.99, sy * hy * 0.99, roof_z(sx * hx * 0.99, sy * hy * 0.99) + 0.10)
                self.add_cyl(p_start, p_mid, 0.09, 0.082, segs=5, mk=ridge_mk)
                self.add_cyl(p_mid, p_end, 0.082, 0.075, segs=5, mk=ridge_mk)
                self.add_box(p_end + Vector((0, 0, 0.09)), (0.12, 0.12, 0.18), "gold_trim", rot_z=rot_z)

    def add_nanmu_hall(
        self, cx, cy, z0, bays, bay_w, depth, col_h, plinth_h=0.82,
        veranda=True, rot_z=0.0
    ):
        span_w = bays * bay_w
        plat_w = span_w + 2.8
        plat_d = depth + (2.8 if veranda else 2.0)
        rot_m = Matrix.Rotation(rot_z, 4, "Z")
        trans_m = Matrix.Translation((cx, cy, 0.0)) @ rot_m

        def W(lx, ly, lz):
            return trans_m @ Vector((lx, ly, lz))

        self.add_box((cx, cy, z0 + plinth_h * 0.5), (plat_w, plat_d, plinth_h), "stone_gray", rot_z=rot_z)
        top_z = z0 + plinth_h
        self.add_box((cx, cy, top_z + 0.015), (plat_w - 0.5, plat_d - 0.5, 0.03), "brick_court", rot_z=rot_z)

        # Front marble stairs
        for st in range(4):
            sh = plinth_h * (1.0 - st / 4.0)
            p_st = W(0.0, -plat_d * 0.5 - (st + 0.5) * 0.35, z0 + sh * 0.5)
            self.add_box(p_st, (min(3.8, span_w * 0.42), 0.37, sh), "marble_white", rot_z=rot_z)

        # Unpainted Nanmu columns
        col_ys = (-depth * 0.5, depth * 0.5)
        for i in range(bays + 1):
            lx = -span_w * 0.5 + i * bay_w
            for ly in col_ys:
                p0 = W(lx, ly, top_z + 0.03)
                p1 = W(lx, ly, top_z + col_h)
                self.add_cyl(p0, p1, 0.17, 0.16, segs=10, mk="timber_nanmu")
                self.add_cyl(p0, p0 + Vector((0, 0, 0.12)), 0.24, 0.22, segs=10, mk="marble_white")

        for ly in col_ys:
            self.add_box(W(0.0, ly, top_z + col_h - 0.16), (span_w + 0.45, 0.30, 0.32), "eave_subtle", rot_z=rot_z)
        for lx in (-span_w * 0.5, span_w * 0.5):
            self.add_box(W(lx, 0.0, top_z + col_h - 0.16), (0.30, depth + 0.25, 0.32), "eave_subtle", rot_z=rot_z)

        inner_w = span_w - 0.5
        inner_d = depth - (2.2 if veranda else 0.7)
        self.add_box(W(0.0, 0.0, top_z + col_h * 0.48), (inner_w, inner_d, col_h * 0.92), "wall_gray", rot_z=rot_z)
        for i in range(bays):
            lx = -span_w * 0.5 + (i + 0.5) * bay_w
            self.add_box(W(lx, -inner_d * 0.5 - 0.05, top_z + col_h * 0.42), (bay_w - 0.50, 0.12, col_h * 0.80), "lattice_nanmu", rot_z=rot_z)
            self.add_box(W(lx, -inner_d * 0.5 - 0.07, top_z + col_h * 0.56), (bay_w - 0.72, 0.10, col_h * 0.38), "window_paper", rot_z=rot_z)

        self.add_curved_xieshan_roof(
            cx, cy, top_z + col_h, span_w + 2.3, depth + 2.3,
            ridge_h=depth * 0.33, ridge_len_x=span_w * 0.66,
            tile_mk="roof_gray", ridge_mk="roof_ridge", juanpeng=True,
            ribs_x=max(12, bays * 4), rot_z=rot_z
        )
        return top_z + col_h

    def add_corridor(self, p0, p1, z0=0.0, width=2.2, col_h=2.9):
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        length = math.hypot(dx, dy)
        if length < 0.4:
            return
        ang = math.atan2(dy, dx)
        cx, cy = (p0[0] + p1[0]) * 0.5, (p0[1] + p1[1]) * 0.5
        self.add_box((cx, cy, z0 + 0.16), (length + 0.4, width + 0.5, 0.32), "stone_gray", rot_z=ang)
        n_bays = max(1, round(length / 3.0))
        ca, sa = math.cos(ang), math.sin(ang)
        for i in range(n_bays + 1):
            lx = (i / n_bays - 0.5) * length
            for sy in (-width * 0.45, width * 0.45):
                wx = cx + lx * ca - sy * sa
                wy = cy + lx * sa + sy * ca
                self.add_cyl((wx, wy, z0 + 0.32), (wx, wy, z0 + col_h), 0.10, 0.095, segs=8, mk="timber_nanmu")
        self.add_box((cx, cy, z0 + col_h - 0.12), (length + 0.5, width + 0.2, 0.22), "eave_subtle", rot_z=ang)
        perp = Vector((-sa, ca, 0.0)) * (width * 0.65)
        v_s = Vector((p0[0], p0[1], z0 + col_h))
        v_e = Vector((p1[0], p1[1], z0 + col_h))
        ridge_h = 0.80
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
# 3. Hou Hu Shoreline, White-Stone Peony Terraces & Nanmu Hall
# ---------------------------------------------------------------------------
def build_ground_and_water(mats):
    g = MeshGroup("Louyue_HouHu_And_Terraces", mats)

    # Bounded diorama base: 76m (X in [-38, +38]) x 72m (Y in [-36, +36])
    g.add_box((0.0, 0.0, -1.42), (76.0, 72.0, 0.76), "soil_base")
    g.add_box((0.0, 0.0, -0.84), (75.8, 71.8, 0.28), "lake_bed")
    g.add_box((0.0, 0.0, -0.42), (75.6, 71.6, 0.14), "lake_water")  # Hou Hu water top = -0.35

    # Main Peninsula Landmass (X in [-13.5, +38], Y in [-15.5, +36]) + SW opposite bank (X in [-38, -22], Y in [-36, -6])
    g.add_box((12.25, 10.25, -0.45), (51.5, 51.5, 0.96), "soil_base")      # top +0.03
    g.add_box((12.25, 10.25, 0.05), (51.3, 51.2, 0.04), "grass_spring")    # top +0.07
    # Southwest opposite shore landing for marble arch bridge
    g.add_box((-30.0, -21.0, -0.45), (16.0, 30.0, 0.96), "soil_base")
    g.add_box((-30.0, -21.0, 0.05), (15.8, 29.8, 0.04), "grass_spring")

    # Bluestone Embankments along Hou Hu shoreline (top z = +0.18, non-overlapping corners)
    g.add_box((-13.5, 10.67, -0.30), (0.85, 50.95, 0.96), "stone_gray")
    g.add_box((12.45, -15.5, -0.30), (51.05, 0.85, 0.96), "stone_gray")
    g.add_box((-22.0, -21.21, -0.30), (0.85, 29.55, 0.96), "stone_gray")
    g.add_box((-30.0, -6.0, -0.30), (16.85, 0.85, 0.96), "stone_gray")

    # Plinth border trim
    g.add_box((0.0, -36.0, -0.90), (76.2, 0.55, 1.84), "stone_gray")
    g.add_box((0.0, 36.0, -0.90), (76.2, 0.55, 1.84), "stone_gray")
    g.add_box((-38.0, 0.0, -0.90), (0.55, 72.2, 1.84), "stone_gray")
    g.add_box((38.0, 0.0, -0.90), (0.55, 72.2, 1.84), "stone_gray")

    # Central Brick Forecourt & Stone Path from SW Bridge to Peony Terrace
    g.add_box((4.5, 3.0, 0.085), (27.0, 29.0, 0.04), "brick_court")
    g.add_box((-5.5, -11.5, 0.10), (18.0, 2.8, 0.05), "path_stone")
    g.add_box((-27.5, -11.5, 0.10), (11.5, 2.8, 0.05), "path_stone")

    # Single-Arch White Marble Bridge crossing West Hou Hu inlet (X in [-22.0, -13.5], cy=-11.5)
    segs = 12
    bx0, bx1 = -22.0, -13.5
    for i in range(segs):
        tm = (i + 0.5) / segs
        xm = bx0 + (bx1 - bx0) * tm
        dx = (bx1 - bx0) / segs + 0.08
        az = 0.22 + 1.25 * math.sin(tm * math.pi)
        g.add_box((xm, -11.5, az), (dx, 3.2, 0.30), "marble_white")
        for sy in (-1.45, 1.45):
            g.add_box((xm, -11.5 + sy, az + 0.44), (dx * 0.92, 0.14, 0.58), "marble_white")
    for bx in (bx0 + 0.25, bx1 - 0.25):
        for sy in (-1.45, 1.45):
            g.add_box((bx, -11.5 + sy, 0.65), (0.24, 0.24, 0.92), "marble_white")

    # Signature Tiered White-Stone Peony Terraces (层叠「牡丹台」, cx=+4.5, cy=-3.2)
    # Tier 1 outer white-marble planter (18.0m x 7.2m, z = 0.08..0.68)
    g.add_box((4.5, -3.2, 0.36), (18.0, 7.2, 0.56), "marble_white")
    g.add_box((4.5, -3.2, 0.66), (17.0, 6.2, 0.12), "soil_dark")
    # Tier 2 upper raised peony bed behind Tier 1 (13.6m x 4.2m, z = 0.68..1.18)
    g.add_box((4.5, -1.6, 0.92), (13.6, 4.2, 0.48), "marble_white")
    g.add_box((4.5, -1.6, 1.18), (12.6, 3.3, 0.10), "soil_dark")
    # Central stone steps flanking peony beds up toward main hall
    for sx in (-10.2, 19.2):
        g.add_box((sx, -3.2, 0.32), (2.2, 4.4, 0.48), "marble_white")

    return g.finalize()


def build_nanmu_architecture(mats):
    g = MeshGroup("Louyue_Nanmu_Architecture", mats)

    # 1. Main Hall: 3-bay 金丝楠木「镂月开云殿」(cx=+4.5, cy=+8.5)
    eave_z = g.add_nanmu_hall(
        4.5, 8.5, z0=0.09, bays=3, bay_w=4.6, depth=9.0, col_h=4.1, plinth_h=0.92, veranda=True
    )
    # Plaque: 自右向左横书「镂月开云」
    add_plaque_mesh(
        "Plaque_LouyueKaiyun", (4.5, 8.5 - 4.5 - 0.14, eave_z - 0.52),
        2.75, 0.84, -1.0, mats["plaque_lyky"], mats["gold_trim"]
    )

    # Flanking 1-bay ear rooms (耳房)
    for sx in (-1.0, 1.0):
        g.add_nanmu_hall(
            4.5 + sx * 9.5, 9.2, z0=0.09, bays=1, bay_w=4.0, depth=6.2, col_h=3.2, plinth_h=0.62, veranda=False
        )

    # Rear 3-bay 纪恩堂 annex (cx=+4.5, cy=+21.0)
    g.add_nanmu_hall(
        4.5, 21.0, z0=0.09, bays=3, bay_w=4.2, depth=7.6, col_h=3.6, plinth_h=0.72, veranda=True
    )

    # West Winding Veranda Corridor & Lakeside Viewing Kiosk (临水小轩, cx=-11.2, cy=+4.2)
    g.add_corridor((-7.2, 9.0), (-11.2, 9.0), z0=0.09, width=2.1, col_h=2.9)
    g.add_corridor((-11.2, 9.0), (-11.2, 5.2), z0=0.09, width=2.1, col_h=2.9)
    # Open lakeside square nanmu kiosk projecting right to the west embankment edge
    kx, ky = -11.2, 2.2
    g.add_box((kx, ky, 0.34), (5.2, 5.2, 0.56), "stone_gray")
    for dx in (-2.0, 2.0):
        for dy in (-2.0, 2.0):
            g.add_cyl((kx + dx, ky + dy, 0.62), (kx + dx, ky + dy, 3.62), 0.13, 0.12, segs=8, mk="timber_nanmu")
    g.add_box((kx, ky, 3.52), (4.4, 4.4, 0.24), "eave_subtle")
    g.add_curved_xieshan_roof(kx, ky, 3.65, 5.8, 5.8, ridge_h=1.80, ridge_len_x=0.35, juanpeng=True, ribs_x=10)

    return g.finalize()


def build_spring_landscape_and_peonies(mats):
    g = MeshGroup("Louyue_Spring_Peonies_And_Landscape", mats)

    # 1. Blooming Spring Peonies packed onto Tier 1 & Tier 2 Peony Terraces!
    bloom_mats = ("peony_crimson", "peony_pink", "peony_white", "peony_gold")
    # Tier 1 bed: X in [-3.4, +12.4], Y in [-5.8, -0.6], z = 0.72
    for ix in range(14):
        for iy in range(4):
            px = -3.0 + ix * 1.16 + random.uniform(-0.18, 0.18)
            py = -5.4 + iy * 1.42 + random.uniform(-0.15, 0.15)
            if abs(px - 4.5) < 5.5 and py > -3.2:
                continue  # keep clear under Tier 2 bed
            g.add_icosphere((px, py, 0.92), 0.44, 1, "peony_leaf", (1.15, 1.15, 0.72))
            for _ in range(3):
                bx = px + random.uniform(-0.22, 0.22)
                by = py + random.uniform(-0.22, 0.22)
                bz = 1.14 + random.uniform(0.0, 0.12)
                g.add_icosphere((bx, by, bz), 0.16, 1, bloom_mats[(ix + iy) % len(bloom_mats)], (1.1, 1.1, 0.85))

    # Tier 2 upper bed: X in [-1.2, +10.2], Y in [-2.8, -0.4], z = 1.22
    for ix in range(10):
        for iy in range(2):
            px = -0.8 + ix * 1.16 + random.uniform(-0.12, 0.12)
            py = -2.4 + iy * 1.45 + random.uniform(-0.10, 0.10)
            g.add_icosphere((px, py, 1.42), 0.42, 1, "peony_leaf", (1.15, 1.15, 0.72))
            for _ in range(3):
                bx = px + random.uniform(-0.20, 0.20)
                by = py + random.uniform(-0.20, 0.20)
                bz = 1.62 + random.uniform(0.0, 0.12)
                g.add_icosphere((bx, by, bz), 0.16, 1, bloom_mats[(ix * 2 + iy + 1) % len(bloom_mats)], (1.1, 1.1, 0.85))

    def add_pine(x, y, z0, h=8.8, scale=1.0):
        g.add_cyl((x, y, z0), (x, y, z0 + h * 0.68), 0.24 * scale, 0.14 * scale, segs=8, mk="bark")
        for dx, dy, dz, r, rz in (
            (0.0, 0.0, h * 0.62, 2.2 * scale, 0.78 * scale),
            (0.6 * scale, 0.3 * scale, h * 0.78, 1.8 * scale, 0.68 * scale),
            (-0.5 * scale, -0.4 * scale, h * 0.88, 1.6 * scale, 0.62 * scale),
            (0.05 * scale, 0.05 * scale, h * 0.99, 1.3 * scale, 0.54 * scale),
        ):
            g.add_icosphere((x + dx, y + dy, z0 + dz), r, 1, "pine_leaf", (1.0, 1.0, rz / r))

    def add_willow(x, y, z0, h=7.4, scale=1.0):
        g.add_cyl((x, y, z0), (x, y, z0 + h * 0.54), 0.22 * scale, 0.13 * scale, segs=8, mk="bark")
        for dx, dy, dz, r in (
            (0.0, 0.0, h * 0.68, 2.2 * scale),
            (0.9 * scale, 0.5 * scale, h * 0.54, 1.5 * scale),
            (-0.9 * scale, -0.6 * scale, h * 0.55, 1.55 * scale),
        ):
            g.add_icosphere((x + dx, y + dy, z0 + dz), r, 1, "willow_leaf", (0.95, 0.95, 1.24))

    def add_bamboo_clump(cx, cy, z0):
        for i in range(6):
            ang = i * math.pi / 3.0
            bx = cx + 0.55 * math.cos(ang)
            by = cy + 0.55 * math.sin(ang)
            bh = 5.4 + (i % 3) * 0.8
            g.add_cyl((bx, by, z0), (bx, by, z0 + bh), 0.06, 0.04, segs=6, mk="bamboo_leaf")
            g.add_icosphere((bx, by, z0 + bh * 0.82), 0.95, 1, "bamboo_leaf", (1.0, 1.0, 1.35))

    # Pines, Bamboo Groves & Spring Weeping Willows
    for x, y, h, s in (
        (-4.0, 29.0, 9.6, 1.12), (16.0, 29.0, 9.4, 1.10), (29.0, 22.0, 9.0, 1.06),
        (29.0, 4.0, 8.8, 1.04), (28.0, -10.5, 8.6, 1.00), (-31.0, -28.0, 8.8, 1.02),
    ):
        add_pine(x, y, 0.06, h=h, scale=s)

    for x, y, h, s in (
        (-10.5, -13.0, 7.2, 0.96), (22.0, -12.5, 7.4, 1.00), (-26.5, -16.5, 7.2, 0.96),
        (-9.5, 22.0, 7.6, 1.02), (24.0, 28.0, 7.5, 1.00),
    ):
        add_willow(x, y, 0.06, h=h, scale=s)

    for cx, cy in ((-9.5, 14.5), (19.5, 14.5), (22.0, 2.5), (-6.5, 27.0)):
        add_bamboo_clump(cx, cy, 0.06)

    # Taihu Rockeries flanking Peony Court & Rear North Slope
    for rx, ry, rr in ((21.5, -6.5, 1.65), (23.0, 10.5, 1.80), (-7.0, 21.5, 1.60), (4.5, 29.5, 2.10), (16.5, 28.5, 1.85)):
        g.add_icosphere((rx, ry, 0.72), rr, 1, "rock_taihu", (1.25, 0.95, 0.90))
        g.add_icosphere((rx + 1.0, ry - 0.5, 0.45), rr * 0.65, 1, "rock_taihu", (1.1, 0.9, 0.80))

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
    world = bpy.data.worlds.new("LateSpring_Sky")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_disc = True
    sky.sun_elevation = math.radians(22.0)
    sky.sun_rotation = math.radians(128.0)
    sky.air_density = 1.10
    sky.aerosol_density = 1.05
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

    build_ground_and_water(mats)
    build_nanmu_architecture(mats)
    build_spring_landscape_and_peonies(mats)

    export_glb()

    backdrop = build_hero_backdrop(mats)
    setup_cycles(samples=44)
    setup_hero_world()

    scene = bpy.context.scene
    scene.render.resolution_x = 2940
    scene.render.resolution_y = 1912
    scene.render.resolution_percentage = 100

    cam_hero = add_camera("Cam_Hero", (-46.0, -46.0, 22.0), (1.0, 1.5, 3.6), lens=36.0)
    scene.camera = cam_hero
    tmp_hero = RENDERS_DIR / "_tmp_hero.png"
    scene.render.filepath = str(tmp_hero)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_hero, RENDERS_DIR / "louyuekaiyun-hero.webp", quality=90)

    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))

    bpy.data.objects.remove(backdrop, do_unlink=True)
    setup_studio_world()
    setup_cycles(samples=32)
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1200

    cam_front = add_camera("Cam_Front", (0.0, -110.0, 8.5), (0.0, 0.0, 3.8), ortho_scale=88.0)
    scene.camera = cam_front
    tmp_front = RENDERS_DIR / "_tmp_front.png"
    scene.render.filepath = str(tmp_front)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_front, RENDERS_DIR / "louyuekaiyun-front.webp", quality=88, bg_hex=(242, 239, 233))

    cam_side = add_camera("Cam_Side", (-110.0, 0.0, 8.5), (0.0, 0.0, 3.8), ortho_scale=84.0)
    scene.camera = cam_side
    tmp_side = RENDERS_DIR / "_tmp_side.png"
    scene.render.filepath = str(tmp_side)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_side, RENDERS_DIR / "louyuekaiyun-side.webp", quality=88, bg_hex=(242, 239, 233))

    cam_obl = add_camera("Cam_Oblique", (-62.0, -60.0, 48.0), (0.0, 0.0, 2.5), ortho_scale=96.0)
    scene.camera = cam_obl
    tmp_obl = RENDERS_DIR / "_tmp_oblique.png"
    scene.render.filepath = str(tmp_obl)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_obl, RENDERS_DIR / "louyuekaiyun-oblique.webp", quality=88, bg_hex=(242, 239, 233))

    print("[DONE] Louyue Kaiyun 3D assets rendered successfully!")


if __name__ == "__main__":
    main()
