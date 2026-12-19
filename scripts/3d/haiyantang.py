"""
Blender 5.3.1 Full-Environment Parametric Restoration Script
Scene: 长春园 · 海晏堂 (Haiyantang / Hall of Calm Seas, Xiyanglou)
Historical Basis:
  - 1786 Imperial Copperplate Engravings 《圆明园西洋楼二十景》:
    Plate 10 (海晏堂西面 / West Facade of Haiyantang)
    Plate 11 (海晏堂南面 / South Facade of Haiyantang)
  - Pre-1902 historic ruins photograph (western grand stairways & masonry shell)
  - Xiyang Lou site plan (H-shaped footprint combining the 11-bay west palace and east reservoir wing)
Outputs (defaults to public/models/haiyantang.glb & public/images/3d/haiyantang-*.webp, or --out-dir):
  - haiyantang.glb (uncompressed core glTF 2.0, metric Y-up, <= 6.5 MB)
  - haiyantang-hero.webp    (2940x1912, golden autumn afternoon 3/4 view)
  - haiyantang-front.webp   (1920x1200, #F2EFE9 studio ortho - West facade)
  - haiyantang-side.webp    (1920x1200, #F2EFE9 studio ortho - South facade)
  - haiyantang-oblique.webp (1920x1200, #F2EFE9 studio oblique)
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
from mathutils import Euler, Matrix, Vector

ROOT = Path(__file__).resolve().parents[2]


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    parser = argparse.ArgumentParser(description="Build Haiyantang 3D scene")
    parser.add_argument("--out-dir", type=str, default=None, help="Custom output directory")
    parser.add_argument("--glb-only", action="store_true", help="Export GLB without rendering views")
    parser.add_argument("--samples", type=int, default=40, help="Cycles hero render samples")
    return parser.parse_args(argv)


ARGS = parse_args()
if ARGS.out_dir:
    OUT_DIR = Path(ARGS.out_dir).resolve()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    GLB_PATH = OUT_DIR / "haiyantang.glb"
    RENDERS_DIR = OUT_DIR / "renders"
    RENDERS_DIR.mkdir(parents=True, exist_ok=True)
else:
    GLB_PATH = ROOT / "public" / "models" / "haiyantang.glb"
    GLB_PATH.parent.mkdir(parents=True, exist_ok=True)
    RENDERS_DIR = ROOT / "public" / "images" / "3d"
    RENDERS_DIR.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# 1. Scene Reset & Pure Procedural PBR Materials
# ---------------------------------------------------------------------------
def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_pbr_mat(
    name,
    color,
    roughness=0.55,
    metallic=0.0,
    specular=0.5,
    coat_weight=0.0,
    coat_roughness=0.12,
    alpha=1.0,
    transmission=0.0,
    noise_scale=0.0,
    noise_strength=0.0,
):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = specular
    if "Coat Weight" in bsdf.inputs and coat_weight > 0.0:
        bsdf.inputs["Coat Weight"].default_value = coat_weight
        bsdf.inputs["Coat Roughness"].default_value = coat_roughness
    if "Alpha" in bsdf.inputs and alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
    if "Transmission Weight" in bsdf.inputs and transmission > 0.0:
        bsdf.inputs["Transmission Weight"].default_value = transmission

    if noise_scale > 0.0 and noise_strength > 0.0:
        tex_coord = nt.nodes.new("ShaderNodeTexCoord")
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = noise_scale
        noise.inputs["Detail"].default_value = 4.0
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.inputs[6].default_value = (*color, 1.0)
        darker = tuple(max(0.0, c * 0.78) for c in color)
        mix.inputs[7].default_value = (*darker, 1.0)
        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = noise_strength
        nt.links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])
        nt.links.new(noise.outputs["Fac"], mul.inputs[0])
        nt.links.new(mul.outputs["Value"], mix.inputs["Factor"])
        nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    return mat


def build_materials():
    return {
        "marble_white": make_pbr_mat(
            "Marble_White", (0.83, 0.80, 0.74), roughness=0.40, noise_scale=2.2, noise_strength=0.14
        ),
        "marble_carved": make_pbr_mat(
            "Marble_Carved", (0.76, 0.73, 0.66), roughness=0.46, noise_scale=3.6, noise_strength=0.18
        ),
        "stucco_pink": make_pbr_mat(
            "Brick_Warm_Stucco", (0.64, 0.34, 0.27), roughness=0.72, noise_scale=3.0, noise_strength=0.15
        ),
        "brick_gray": make_pbr_mat(
            "Brick_Gray", (0.42, 0.41, 0.39), roughness=0.78, noise_scale=4.8, noise_strength=0.18
        ),
        "paving_light": make_pbr_mat(
            "Paving_Light_Stone", (0.58, 0.56, 0.51), roughness=0.68, noise_scale=2.4, noise_strength=0.16
        ),
        "paving_dark": make_pbr_mat(
            "Paving_Dark_Border", (0.37, 0.36, 0.34), roughness=0.74, noise_scale=3.8, noise_strength=0.14
        ),
        "glaze_peacock": make_pbr_mat(
            "Glaze_Peacock_Green",
            (0.06, 0.29, 0.24),
            roughness=0.22,
            specular=0.65,
            coat_weight=0.82,
            coat_roughness=0.10,
            noise_scale=2.8,
            noise_strength=0.12,
        ),
        "glaze_yellow": make_pbr_mat(
            "Glaze_Yellow_Trim",
            (0.66, 0.47, 0.09),
            roughness=0.22,
            specular=0.65,
            coat_weight=0.82,
            coat_roughness=0.10,
        ),
        "timber_dark": make_pbr_mat(
            "Timber_Door_Dark", (0.20, 0.07, 0.05), roughness=0.52, noise_scale=4.0, noise_strength=0.14
        ),
        "glass_dark": make_pbr_mat(
            "Window_Glass_Dark", (0.09, 0.12, 0.13), roughness=0.14, specular=0.85, coat_weight=0.5
        ),
        "bronze": make_pbr_mat(
            "Zodiac_Bronze", (0.18, 0.13, 0.08), roughness=0.38, metallic=0.82, noise_scale=4.5, noise_strength=0.15
        ),
        "wall_red": make_pbr_mat(
            "Wall_Palace_Red", (0.42, 0.09, 0.07), roughness=0.74, noise_scale=2.5, noise_strength=0.15
        ),
        "water_pool": make_pbr_mat(
            "Water_Pool", (0.06, 0.19, 0.19), roughness=0.06, specular=0.85, coat_weight=0.85, coat_roughness=0.04
        ),
        "water_jet": make_pbr_mat(
            "Water_Jet", (0.82, 0.91, 0.94), roughness=0.15, alpha=0.68, transmission=0.35
        ),
        "rock_taihu": make_pbr_mat(
            "Rock_Taihu", (0.31, 0.30, 0.28), roughness=0.82, noise_scale=3.2, noise_strength=0.22
        ),
        "grass": make_pbr_mat(
            "Grass_Ground", (0.14, 0.21, 0.08), roughness=0.88, noise_scale=2.0, noise_strength=0.20
        ),
        "pine": make_pbr_mat(
            "Pine_Canopy", (0.06, 0.15, 0.06), roughness=0.78, noise_scale=2.4, noise_strength=0.20
        ),
        "willow": make_pbr_mat(
            "Willow_Foliage", (0.20, 0.27, 0.09), roughness=0.75, noise_scale=2.8, noise_strength=0.20
        ),
        "autumn": make_pbr_mat(
            "Ginkgo_Autumn", (0.56, 0.41, 0.08), roughness=0.74, noise_scale=2.5, noise_strength=0.20
        ),
        "bark": make_pbr_mat(
            "Tree_Bark", (0.19, 0.14, 0.10), roughness=0.88, noise_scale=4.0, noise_strength=0.22
        ),
    }


# ---------------------------------------------------------------------------
# 2. BMesh Group Helper
# ---------------------------------------------------------------------------
class MeshGroup:
    def __init__(self, name, mats):
        self.name = name
        self.bm = bmesh.new()
        self.mats = mats
        self.mat_order = []
        self.mat_idx = {}

    def _idx(self, mk):
        if mk not in self.mat_idx:
            self.mat_idx[mk] = len(self.mat_order)
            self.mat_order.append(mk)
        return self.mat_idx[mk]

    def _tag_new_faces(self, prev_cnt, mk):
        mi = self._idx(mk)
        self.bm.faces.ensure_lookup_table()
        for f in self.bm.faces[prev_cnt:]:
            f.material_index = mi

    def add_box(self, cx, cy, cz, sx, sy, sz, mk, rot_z=0.0, rot_y=0.0, rot_x=0.0):
        prev = len(self.bm.faces)
        mat = Matrix.Translation((cx, cy, cz)) @ Euler((rot_x, rot_y, rot_z), "XYZ").to_matrix().to_4x4() @ Matrix.Diagonal((sx, sy, sz, 1.0))
        bmesh.ops.create_cube(self.bm, size=1.0, matrix=mat)
        self._tag_new_faces(prev, mk)

    def add_cyl(self, cx, cy, cz, r1, r2, depth, segs, mk, rot_x=0.0, rot_y=0.0, rot_z=0.0):
        prev = len(self.bm.faces)
        mat = Matrix.Translation((cx, cy, cz)) @ Euler((rot_x, rot_y, rot_z), "XYZ").to_matrix().to_4x4()
        bmesh.ops.create_cone(
            self.bm,
            cap_ends=True,
            cap_tris=False,
            segments=segs,
            radius1=r1,
            radius2=r2,
            depth=depth,
            matrix=mat,
        )
        self._tag_new_faces(prev, mk)

    def add_ico(self, cx, cy, cz, rx, ry, rz, mk, subdiv=1):
        prev = len(self.bm.faces)
        mat = Matrix.Translation((cx, cy, cz)) @ Matrix.Diagonal((rx, ry, rz, 1.0))
        bmesh.ops.create_icosphere(self.bm, subdivisions=subdiv, radius=1.0, matrix=mat)
        self._tag_new_faces(prev, mk)

    def add_quad_prism(self, pts_bot, pts_top, mk):
        """Extrude an arbitrary polygon defined by matching bottom & top 3D rings."""
        prev = len(self.bm.faces)
        vb = [self.bm.verts.new(p) for p in pts_bot]
        vt = [self.bm.verts.new(p) for p in pts_top]
        n = len(pts_bot)
        self.bm.faces.new(vb[::-1])
        self.bm.faces.new(vt)
        for i in range(n):
            j = (i + 1) % n
            self.bm.faces.new((vb[i], vb[j], vt[j], vt[i]))
        self._tag_new_faces(prev, mk)

    def add_tube(self, pts, radius, segs, mk):
        """Sweep a circular cross section along a 3D polyline."""
        if len(pts) < 2:
            return
        prev = len(self.bm.faces)
        rings = []
        vecs = [Vector(p) for p in pts]
        for i, p in enumerate(vecs):
            if i == 0:
                tang = (vecs[1] - vecs[0]).normalized()
            elif i == len(vecs) - 1:
                tang = (vecs[-1] - vecs[-2]).normalized()
            else:
                tang = (vecs[i + 1] - vecs[i - 1]).normalized()
            if tang.length < 1e-6:
                tang = Vector((0, 0, 1))
            up = Vector((0, 0, 1)) if abs(tang.z) < 0.92 else Vector((1, 0, 0))
            u = tang.cross(up).normalized()
            v = tang.cross(u).normalized()
            ring = []
            for k in range(segs):
                a = 2.0 * math.pi * k / segs
                pt = p + (u * math.cos(a) + v * math.sin(a)) * radius
                ring.append(self.bm.verts.new(pt))
            rings.append(ring)
        for i in range(len(rings) - 1):
            r0, r1 = rings[i], rings[i + 1]
            for k in range(segs):
                k2 = (k + 1) % segs
                self.bm.faces.new((r0[k], r0[k2], r1[k2], r1[k]))
        self.bm.faces.new(rings[0][::-1])
        self.bm.faces.new(rings[-1])
        self._tag_new_faces(prev, mk)

    def finalize(self):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        me = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(me)
        self.bm.free()
        obj = bpy.data.objects.new(self.name, me)
        bpy.context.collection.objects.link(obj)
        for mk in self.mat_order:
            obj.data.materials.append(self.mats[mk])
        return obj


# ---------------------------------------------------------------------------
# 3. Architectural Components
# ---------------------------------------------------------------------------
def add_hip_roof(mg, cx, cy, z0, sx, sy, ridge_h, over=0.55, tile_mk="glaze_peacock", trim_mk="glaze_yellow", rib_step=0.72):
    """Chinese hip roof (庑殿顶) with glaze tile ribs, main ridge, hip ridges, and chiwen."""
    hx, hy = sx * 0.5 + over, sy * 0.5 + over
    if sx >= sy:
        rx = max(0.4, hx - hy * 0.85)
        ry = 0.0
    else:
        rx = 0.0
        ry = max(0.4, hy - sx * 0.42)

    bot = [(cx - hx, cy - hy, z0), (cx + hx, cy - hy, z0), (cx + hx, cy + hy, z0), (cx - hx, cy + hy, z0)]
    if rx > 0:
        top = [(cx - rx, cy, z0 + ridge_h), (cx + rx, cy, z0 + ridge_h)]
    else:
        top = [(cx, cy - ry, z0 + ridge_h), (cx, cy + ry, z0 + ridge_h)]

    prev = len(mg.bm.faces)
    vb = [mg.bm.verts.new(p) for p in bot]
    vt = [mg.bm.verts.new(p) for p in top]
    mg.bm.faces.new(vb[::-1])
    if rx > 0:
        mg.bm.faces.new((vb[0], vb[1], vt[1], vt[0]))
        mg.bm.faces.new((vb[1], vb[2], vt[1]))
        mg.bm.faces.new((vb[2], vb[3], vt[0], vt[1]))
        mg.bm.faces.new((vb[3], vb[0], vt[0]))
    else:
        mg.bm.faces.new((vb[0], vb[1], vt[0]))
        mg.bm.faces.new((vb[1], vb[2], vt[1], vt[0]))
        mg.bm.faces.new((vb[2], vb[3], vt[1]))
        mg.bm.faces.new((vb[3], vb[0], vt[0], vt[1]))
    mg._tag_new_faces(prev, tile_mk)

    # Eave fascia trim
    mg.add_box(cx, cy, z0 - 0.10, sx + over * 2.0, sy + over * 2.0, 0.20, trim_mk)

    # Tile ribs along slopes (lightweight box strips)
    if rx > 0:
        n_ribs = max(4, int((2.0 * hx) / rib_step))
        for i in range(n_ribs + 1):
            px = (cx - hx + 0.18) + (2.0 * hx - 0.36) * i / n_ribs
            # slope run along y from edge to ridge
            t = max(0.0, min(1.0, (abs(px - cx) - rx) / max(0.01, hx - rx)))
            y_top = (1.0 - t) * 0.0 + t * (hy * 0.15)
            for sgn in (-1, 1):
                p0 = Vector((px, cy + sgn * hy, z0 + 0.04))
                p1 = Vector((max(cx - rx, min(cx + rx, px)), cy + sgn * y_top, z0 + ridge_h * (1.0 - t) + 0.04))
                mid = (p0 + p1) * 0.5
                d = p1 - p0
                length = d.length
                if length > 0.3:
                    ang_x = math.atan2(d.z, math.hypot(d.x, d.y)) * (-sgn)
                    mg.add_box(mid.x, mid.y, mid.z, 0.12, length, 0.10, tile_mk, rot_x=ang_x)
        # Main ridge + chiwen
        mg.add_box(cx, cy, z0 + ridge_h + 0.14, rx * 2.0 + 0.3, 0.26, 0.28, trim_mk)
        for sgn in (-1, 1):
            mg.add_box(cx + sgn * (rx + 0.05), cy, z0 + ridge_h + 0.45, 0.32, 0.22, 0.55, trim_mk)
        # 4 hip ridges
        for sx_s, sy_s in [(-1, -1), (1, -1), (1, 1), (-1, 1)]:
            p0 = Vector((cx + sx_s * rx, cy, z0 + ridge_h + 0.06))
            p1 = Vector((cx + sx_s * hx, cy + sy_s * hy, z0 + 0.08))
            mg.add_tube([p0, p1], 0.10, 5, trim_mk)
    else:
        n_ribs = max(4, int((2.0 * hy) / rib_step))
        for i in range(n_ribs + 1):
            py = (cy - hy + 0.18) + (2.0 * hy - 0.36) * i / n_ribs
            t = max(0.0, min(1.0, (abs(py - cy) - ry) / max(0.01, hy - ry)))
            x_top = t * (hx * 0.15)
            for sgn in (-1, 1):
                p0 = Vector((cx + sgn * hx, py, z0 + 0.04))
                p1 = Vector((cx + sgn * x_top, max(cy - ry, min(cy + ry, py)), z0 + ridge_h * (1.0 - t) + 0.04))
                mid = (p0 + p1) * 0.5
                d = p1 - p0
                length = d.length
                if length > 0.3:
                    ang_y = math.atan2(d.z, math.hypot(d.x, d.y)) * sgn
                    mg.add_box(mid.x, mid.y, mid.z, length, 0.12, 0.10, tile_mk, rot_y=ang_y)
        mg.add_box(cx, cy, z0 + ridge_h + 0.14, 0.26, ry * 2.0 + 0.3, 0.28, trim_mk)
        for sgn in (-1, 1):
            mg.add_box(cx, cy + sgn * (ry + 0.05), z0 + ridge_h + 0.45, 0.22, 0.32, 0.55, trim_mk)
        for sx_s, sy_s in [(-1, -1), (1, -1), (1, 1), (-1, 1)]:
            p0 = Vector((cx, cy + sy_s * ry, z0 + ridge_h + 0.06))
            p1 = Vector((cx + sx_s * hx, cy + sy_s * hy, z0 + 0.08))
            mg.add_tube([p0, p1], 0.10, 5, trim_mk)


def add_bay_window(mg, x_face, cy, z_sill, w, h, mk_frame="marble_white", mk_glass="glass_dark", mk_mull="timber_dark", facing_x=-1.0):
    """Baroque tall rectangular window with white stone surround, arched scroll hood, and timber lattice."""
    nx = facing_x
    # Recessed glass pane placed just outside solid wall plane so it is never occluded by wall box
    mg.add_box(x_face + nx * 0.03, cy, z_sill + h * 0.5, 0.06, w * 0.72, h * 0.86, mk_glass)
    # Timber mullions (3x4 grid)
    for k in (-0.22, 0.0, 0.22):
        mg.add_box(x_face + nx * 0.07, cy + k * w, z_sill + h * 0.5, 0.05, 0.065, h * 0.84, mk_mull)
    for zf in (0.25, 0.50, 0.75):
        mg.add_box(x_face + nx * 0.07, cy, z_sill + h * zf, 0.05, w * 0.70, 0.065, mk_mull)
    # Carved stone side jambs, sill, and curved Baroque cornice hood
    mg.add_box(x_face + nx * 0.11, cy - w * 0.41, z_sill + h * 0.5, 0.20, 0.22, h + 0.16, mk_frame)
    mg.add_box(x_face + nx * 0.11, cy + w * 0.41, z_sill + h * 0.5, 0.20, 0.22, h + 0.16, mk_frame)
    mg.add_box(x_face + nx * 0.15, cy, z_sill - 0.06, 0.28, w * 1.02, 0.20, mk_frame)
    mg.add_box(x_face + nx * 0.16, cy, z_sill + h + 0.12, 0.32, w * 1.06, 0.24, mk_frame)
    # Crown scroll medallion above lintel
    mg.add_cyl(x_face + nx * 0.16, cy, z_sill + h + 0.42, 0.32, 0.32, 0.20, 8, "marble_carved", rot_y=math.pi / 2)


def add_bay_window_y(mg, cx, y_face, z_sill, w, h, facing_y=-1.0):
    """Baroque tall rectangular window along Y-facing walls (South/North facades)."""
    ny = facing_y
    mg.add_box(cx, y_face + ny * 0.03, z_sill + h * 0.5, w * 0.72, 0.06, h * 0.86, "glass_dark")
    for k in (-0.22, 0.0, 0.22):
        mg.add_box(cx + k * w, y_face + ny * 0.07, z_sill + h * 0.5, 0.065, 0.05, h * 0.84, "timber_dark")
    for zf in (0.25, 0.50, 0.75):
        mg.add_box(cx, y_face + ny * 0.07, z_sill + h * zf, w * 0.70, 0.05, 0.065, "timber_dark")
    mg.add_box(cx - w * 0.41, y_face + ny * 0.11, z_sill + h * 0.5, 0.22, 0.20, h + 0.16, "marble_white")
    mg.add_box(cx + w * 0.41, y_face + ny * 0.11, z_sill + h * 0.5, 0.22, 0.20, h + 0.16, "marble_white")
    mg.add_box(cx, y_face + ny * 0.15, z_sill - 0.06, w * 1.02, 0.28, 0.20, "marble_white")
    mg.add_box(cx, y_face + ny * 0.16, z_sill + h + 0.12, w * 1.06, 0.32, 0.24, "marble_white")
    mg.add_cyl(cx, y_face + ny * 0.16, z_sill + h + 0.42, 0.30, 0.30, 0.20, 8, "marble_carved", rot_x=math.pi / 2)


# ---------------------------------------------------------------------------
# 4. Main Building: H-Shaped 11-Bay West Palace + East Reservoir Wing
# ---------------------------------------------------------------------------
def build_palace(mats):
    pal = MeshGroup("Haiyantang_Palace", mats)

    # ---- A. West Palace Wing (11 Bays North-South: total width 46 m, y in [-23, +23]) ----
    # Layout (North +23 to South -23):
    #   North Pavilion (2 bays): y in [15, 23], x_front = -7.0
    #   North Wing     (2 bays): y in [7, 15],  x_front = -5.0
    #   Center 3 Bays  (3 bays): y in [-7, 7],  x_front = -7.4
    #   South Wing     (2 bays): y in [-15, -7], x_front = -5.0
    #   South Pavilion (2 bays): y in [-23, -15], x_front = -7.0
    #   Rear wall of west block at x = +6.0

    z_g = 0.0
    z_f2 = 4.2   # Second story floor / terrace level
    z_eave = 9.7 # Top of second-story cornice

    # 1) Ground story plinth & walls (z = 0 .. 4.2)
    # Center mass + recessed wings + projecting corner pavilions
    pal.add_box(-0.5, 0.0, z_f2 * 0.5, 13.0, 46.0, z_f2, "stucco_pink")
    # Projecting center ground mass
    pal.add_box(-6.4, 0.0, z_f2 * 0.5, 2.2, 14.0, z_f2, "stucco_pink")
    # Projecting North & South pavilion ground mass + recessed stone-balustrade ground terrace
    for sgn in (-1, 1):
        pal.add_box(-6.0, sgn * 19.0, z_f2 * 0.5, 2.2, 8.2, z_f2, "stucco_pink")
        # Ground floor pilasters & quoins on outer pavilions
        for py in (15.2, 19.0, 22.8):
            pal.add_box(-7.15, sgn * py, z_f2 * 0.5, 0.32, 0.48, z_f2 - 0.1, "marble_white")
        # Ground windows under outer wings (aligned on x = -7.1 face)
        for dy in (-2.0, 2.0):
            add_bay_window(pal, -7.1, sgn * 19.0 + dy, 1.0, 1.8, 2.4, facing_x=-1.0)
        # Ground windows on recessed 2-bay wings (aligned on x = -6.0 wall face, slightly forward of upper recessed gallery)
        for dy in (-2.0, 2.0):
            add_bay_window(pal, -6.0, sgn * 11.0 + dy, 1.0, 1.8, 2.4, facing_x=-1.0)
        # Low balustrade atop ground-floor wing ledges & side terraces (Plate 10)
        pal.add_box(-7.9, sgn * 19.0, z_f2 * 0.5, 1.8, 8.2, z_f2, "stucco_pink")
        pal.add_box(-7.9, sgn * 19.0, z_f2, 1.9, 8.4, 0.32, "marble_white")
        pal.add_box(-8.75, sgn * 19.0, z_f2 + 0.55, 0.24, 8.2, 0.85, "marble_carved")
        for dy in (-2.0, 2.0):
            add_bay_window(pal, -8.8, sgn * 19.0 + dy, 1.0, 1.7, 2.3, facing_x=-1.0)
        pal.add_box(-6.0, sgn * 11.0, z_f2 + 0.52, 0.24, 8.0, 0.82, "marble_carved")

    # Horizontal marble stringcourse separating ground & upper floor + top cornice
    pal.add_box(-0.8, 0.0, z_f2, 13.8, 46.6, 0.36, "marble_white")
    pal.add_box(-6.5, 0.0, z_f2, 2.4, 14.6, 0.36, "marble_white")
    for sgn in (-1, 1):
        pal.add_box(-6.1, sgn * 19.0, z_f2, 2.6, 8.6, 0.36, "marble_white")

    # 2) Upper story walls (z = 4.2 .. 9.7)
    h2 = z_eave - z_f2
    cz2 = z_f2 + h2 * 0.5
    # Recessed wings core
    pal.add_box(0.5, 0.0, cz2, 11.0, 46.0, h2, "stucco_pink")
    # Central 3-bay projection
    pal.add_box(-6.2, 0.0, cz2, 2.4, 14.0, h2, "stucco_pink")
    # North & South 2-bay corner pavilions projection
    for sgn in (-1, 1):
        pal.add_box(-6.0, sgn * 19.0, cz2, 2.2, 8.2, h2, "stucco_pink")

    # Top cornice around west wing
    pal.add_box(0.5, 0.0, z_eave, 11.6, 46.6, 0.42, "marble_white")
    pal.add_box(-6.2, 0.0, z_eave, 2.8, 14.6, 0.42, "marble_white")
    for sgn in (-1, 1):
        pal.add_box(-6.0, sgn * 19.0, z_eave, 2.6, 8.8, 0.42, "marble_white")

    # 3) West Facade Pilasters, Quoins, Central Portal, and 10 Tall Windows (11 bays total)
    # Central portal bay (y = 0, x = -7.4)
    pal.add_box(-7.35, 0.0, z_f2 + 2.1, 0.25, 2.6, 4.0, "timber_dark")
    pal.add_box(-7.42, 0.0, z_f2 + 2.1, 0.14, 2.1, 3.6, "glass_dark")
    for py in (-1.35, 1.35):
        pal.add_cyl(-7.62, py, z_f2 + 2.2, 0.26, 0.23, 4.1, 12, "marble_white")
        pal.add_box(-7.62, py, z_f2 + 0.25, 0.66, 0.66, 0.45, "marble_carved")
        pal.add_box(-7.62, py, z_f2 + 4.35, 0.68, 0.68, 0.36, "marble_carved")
    # Flanking side bays of center 3-bay block (y = -4.6, +4.6)
    for py in (-4.6, 4.6):
        add_bay_window(pal, -7.4, py, z_f2 + 0.9, 2.2, 3.5, facing_x=-1.0)
    # Pilasters on central 3 bays
    for py in (-6.85, -2.55, 2.55, 6.85):
        pal.add_box(-7.45, py, cz2, 0.34, 0.56, h2 - 0.1, "marble_white")
        pal.add_box(-7.45, py, z_f2 + h2 * 0.5, 0.36, 0.60, h2 * 0.06, "marble_carved")

    # Recessed 2-bay wings (y = -13.0, -9.2, +9.2, +13.0 at x = -5.0)
    for py in (-13.0, -9.2, 9.2, 13.0):
        add_bay_window(pal, -5.0, py, z_f2 + 0.9, 2.0, 3.4, facing_x=-1.0)
    for py in (-14.7, -11.1, -7.3, 7.3, 11.1, 14.7):
        pal.add_box(-5.05, py, cz2, 0.30, 0.48, h2 - 0.1, "marble_white")

    # Corner 2-bay pavilions (y = -21.0, -17.0, +17.0, +21.0 at x = -7.1)
    for py in (-21.0, -17.0, 17.0, 21.0):
        add_bay_window(pal, -7.1, py, z_f2 + 0.9, 2.0, 3.4, facing_x=-1.0)
    for py in (-22.85, -19.0, -15.15, 15.15, 19.0, 22.85):
        pal.add_box(-7.15, py, cz2, 0.34, 0.52, h2 - 0.1, "marble_white")

    # 4) Central 3-Bay Baroque Scroll Parapet Pediment (Plate 10 focal silhouette: z = 9.9 .. 13.4)
    pal.add_box(-7.35, 0.0, z_eave + 1.25, 0.55, 14.0, 2.1, "marble_carved")
    # Raised central scalloped arch crest taller than behind ridge
    pal.add_box(-7.35, 0.0, z_eave + 2.55, 0.60, 4.8, 1.3, "marble_carved")
    pal.add_cyl(-7.42, 0.0, z_eave + 2.80, 2.10, 2.10, 0.45, 14, "marble_white", rot_y=math.pi / 2)
    pal.add_cyl(-7.52, 0.0, z_eave + 2.35, 1.10, 1.10, 0.35, 12, "marble_carved", rot_y=math.pi / 2)
    # Side oval/scrolled cartouches and 6 parapet finials (vases/flames)
    for py in (-4.6, 4.6):
        pal.add_box(-7.40, py, z_eave + 1.35, 0.50, 2.4, 1.3, "marble_white")
    for py in (-6.6, -3.3, -1.8, 1.8, 3.3, 6.6):
        pal.add_cyl(-7.42, py, z_eave + 2.55, 0.20, 0.10, 0.72, 8, "marble_white")
        pal.add_ico(-7.42, py, z_eave + 3.02, 0.20, 0.20, 0.26, "marble_carved", subdiv=1)

    # 5) Peacock-Green Glazed Roofs on West Wing (Plate 10 & 11)
    # Central continuous roof behind the Baroque parapet (slightly lower so central pediment crowns it)
    add_hip_roof(pal, 0.4, 0.0, z_eave + 0.20, 11.2, 31.0, ridge_h=2.35, over=0.55)
    # North & South projecting corner pavilions have higher perpendicular hip roofs
    for sgn in (-1, 1):
        add_hip_roof(pal, -0.6, sgn * 19.0, z_eave + 0.20, 13.4, 8.8, ridge_h=3.45, over=0.60)

    # ---- B. East Wing / Reservoir Hall (Xushuilou H-shaped body, Plate 11 South Facade) ----
    # Extends Eastward from x = +6.0 to x = +38.0, width y in [-8.2, +8.2], plus East end cross-wing x in [32, 40], y in [-12, +12]
    pal.add_box(21.0, 0.0, 4.85, 30.0, 16.4, 9.7, "stucco_pink")
    pal.add_box(36.0, 0.0, 4.85, 9.0, 23.0, 9.7, "stucco_pink")
    # Stringcourses & cornices along South/North/East walls
    pal.add_box(21.0, 0.0, z_f2, 30.4, 16.8, 0.34, "marble_white")
    pal.add_box(21.0, 0.0, z_eave, 30.6, 17.0, 0.40, "marble_white")
    pal.add_box(36.0, 0.0, z_f2, 9.4, 23.4, 0.34, "marble_white")
    pal.add_box(36.0, 0.0, z_eave, 9.6, 23.6, 0.40, "marble_white")

    # South & North 9-bay rhythmic pilasters and tall windows (Plate 11)
    bay_xs = [9.5, 12.6, 15.7, 18.8, 21.9, 25.0, 28.1, 31.2, 34.4, 37.6]
    for sy in (-1, 1):
        yf = sy * 8.2
        for bx in bay_xs[:-2]:
            add_bay_window_y(pal, bx, yf, 1.0, 1.6, 2.3, facing_y=sy)
            add_bay_window_y(pal, bx, yf, z_f2 + 0.9, 1.6, 3.3, facing_y=sy)
        for px in [8.0, 11.05, 14.15, 17.25, 20.35, 23.45, 26.55, 29.65, 32.2]:
            pal.add_box(px, yf + sy * 0.05, 4.85, 0.44, 0.28, 9.6, "marble_white")
        # East cross-wing south/north bays
        yf2 = sy * 11.5
        for bx in (34.2, 37.8):
            add_bay_window_y(pal, bx, yf2, 1.0, 1.6, 2.3, facing_y=sy)
            add_bay_window_y(pal, bx, yf2, z_f2 + 0.9, 1.6, 3.3, facing_y=sy)
        for px in (31.8, 36.0, 40.2):
            pal.add_box(px, yf2 + sy * 0.05, 4.85, 0.46, 0.30, 9.6, "marble_white")

    # East facade windows
    for py in (-7.5, -2.5, 2.5, 7.5):
        add_bay_window(pal, 40.5, py, 1.0, 1.7, 2.3, facing_x=1.0)
        add_bay_window(pal, 40.5, py, z_f2 + 0.9, 1.7, 3.3, facing_x=1.0)

    # Reservoir roof balustrade & two crowning Chinese-roof rooftop pavilions (Plate 11)
    for sy in (-1, 1):
        pal.add_box(21.0, sy * 8.15, z_eave + 0.72, 29.8, 0.34, 1.04, "marble_carved")
    pal.add_box(36.0, 0.0, z_eave + 0.72, 8.8, 22.8, 1.04, "marble_carved")
    # Two small glazed-roof rooftop pavilions atop the reservoir (visible in Plate 11 & 1902 photo)
    for tx in (13.0, 35.5):
        pal.add_box(tx, 0.0, z_eave + 1.5, 5.2, 7.2, 2.6, "marble_white")
        add_hip_roof(pal, tx, 0.0, z_eave + 2.8, 5.4, 7.4, ridge_h=2.0, over=0.45)

    # South & North courtyard wing walls flanking west terrace (visible in Plate 10 & 11)
    for sy in (-1, 1):
        pal.add_box(-6.0, sy * 23.2, 2.1, 12.0, 0.45, 4.2, "marble_white")
        # Decorative ground-level side garden arches connecting west wing & reservoir
        for ax in (7.5, 10.5, 13.5):
            pal.add_box(ax, sy * 16.5, 1.8, 2.6, 0.55, 3.6, "stucco_pink")
            pal.add_box(ax, sy * 16.5, 3.7, 2.8, 0.70, 0.35, "marble_white")

    pal.finalize()


# ---------------------------------------------------------------------------
# 5. Signature Twin Chevron Cascade Stairways, Giant Scallop & Fountain Basin
# ---------------------------------------------------------------------------
def build_stairs_and_fountain(mats):
    st = MeshGroup("Haiyantang_Stairs_Basin", mats)

    # 1) Upper terrace landing in front of central portal (x = -10.8 .. -7.2, y = -3.4 .. +3.4, z = 4.2)
    st.add_box(-9.0, 0.0, 2.10, 3.6, 6.8, 4.20, "brick_gray")
    st.add_box(-9.0, 0.0, 4.18, 3.7, 6.9, 0.24, "marble_white")
    # Curved Baroque balustrade capping the landing above the giant scallop (Plate 10)
    st.add_box(-10.75, 0.0, 4.78, 0.42, 5.6, 1.02, "marble_carved")
    st.add_cyl(-10.95, 0.0, 5.15, 0.95, 0.95, 0.36, 10, "marble_carved", rot_y=math.pi / 2)
    for py in (-2.6, -1.3, 1.3, 2.6):
        st.add_cyl(-10.78, py, 5.42, 0.16, 0.09, 0.45, 8, "marble_white")

    # 2) Twin Chevron (八字形) Stairways descending NW & SW from landing to forecourt
    # Each arm runs from (-9.0, ±3.4, z=4.2) down to (-22.0, ±12.6, z=0.0)
    n_steps = 24
    stair_w = 2.9
    for sy in (-1, 1):
        p_start = Vector((-9.2, sy * 3.4, 4.10))
        p_end = Vector((-21.6, sy * 12.6, 0.05))
        dir_xy = Vector((p_end.x - p_start.x, p_end.y - p_start.y, 0.0))
        arm_len = dir_xy.length
        ang_z = math.atan2(dir_xy.y, dir_xy.x)
        # Solid masonry support block under stair ramp (no floating parts; visible in 1902 photo!)
        n_segs = 12
        for i in range(n_segs):
            t0 = i / n_segs
            t1 = (i + 1) / n_segs
            tm = 0.5 * (t0 + t1)
            pos = p_start.lerp(p_end, tm)
            z_top = 4.12 * (1.0 - tm)
            if z_top > 0.15:
                st.add_box(pos.x, pos.y, z_top * 0.5, arm_len / n_segs + 0.12, stair_w, z_top, "brick_gray", rot_z=ang_z)

        # Individual marble stair treads
        for i in range(n_steps):
            tm = (i + 0.5) / n_steps
            pos = p_start.lerp(p_end, tm)
            z_tread = 4.15 * (1.0 - tm)
            st.add_box(pos.x, pos.y, z_tread, arm_len / n_steps + 0.10, stair_w + 0.08, 0.18, "marble_white", rot_z=ang_z)

        # Stepped Baroque cascade balustrades flanking inner & outer edges of each stair arm
        perp = Vector((-dir_xy.y, dir_xy.x, 0.0)).normalized()
        n_bal = 10
        for side_s in (-1, 1):
            offset = perp * (side_s * (stair_w * 0.5 + 0.24))
            for k in range(n_bal):
                tk = (k + 0.5) / n_bal
                pos = p_start.lerp(p_end, tk) + offset
                z_base = 4.15 * (1.0 - tk)
                st.add_box(pos.x, pos.y, z_base * 0.5 + 0.42, arm_len / n_bal + 0.18, 0.36, z_base + 0.84, "marble_carved", rot_z=ang_z)
                # Cascade finial post every 2 steps
                if k % 2 == 0:
                    st.add_box(pos.x, pos.y, z_base + 0.96, 0.48, 0.48, 0.30, "marble_white", rot_z=ang_z)
                    st.add_cyl(pos.x, pos.y, z_base + 1.24, 0.14, 0.08, 0.30, 8, "marble_white")

        # Curved lower embrace wings sweeping forward toward the basin front (Plate 10)
        for j in range(6):
            a = j / 5.0
            cx = -21.6 - 1.6 * math.sin(a * math.pi * 0.55)
            cy = sy * (12.6 - 2.6 * a)
            st.add_box(cx, cy, 0.48, 0.48, 0.85, 0.96, "marble_carved", rot_z=sy * a * 0.65)
            st.add_cyl(cx, cy, 1.08, 0.18, 0.10, 0.34, 8, "marble_white")

    # 3) Natural Rockery & Giant Standing Carved Marble Scallop (under central stair apex)
    rock_pts = [
        (-11.8, 0.0, 0.7, 1.2, 2.2, 0.9),
        (-12.5, -1.3, 0.55, 0.9, 1.1, 0.7),
        (-12.5, 1.3, 0.55, 0.9, 1.1, 0.7),
        (-13.2, -0.5, 0.45, 0.8, 0.9, 0.55),
        (-13.2, 0.5, 0.45, 0.8, 0.9, 0.55),
    ]
    for rx, ry, rz, sx, sy, sz in rock_pts:
        st.add_ico(rx, ry, rz, sx, sy, sz, "rock_taihu", subdiv=1)

    # Giant standing marble scallop shell (Plate 10 centerpiece!)
    shell_x, shell_y, shell_z = -12.2, 0.0, 2.65
    # Backing pedestal & radial ribbed fan
    st.add_box(shell_x + 0.3, shell_y, 1.55, 0.8, 1.4, 1.5, "marble_carved")
    n_ribs = 11
    for i in range(n_ribs):
        ang = -0.78 + 1.56 * i / (n_ribs - 1)
        ry = math.sin(ang) * 0.95
        rz = shell_z + math.cos(ang) * 0.95
        st.add_box(shell_x - 0.05, shell_y + ry, rz, 0.34, 0.30, 1.95, "marble_white", rot_x=ang)
    # Scallop rim lip
    st.add_cyl(shell_x - 0.12, shell_y, shell_z - 0.1, 1.65, 1.65, 0.24, 14, "marble_carved", rot_y=math.pi / 2)

    # 4) Three-Lobed Curved Marble Fountain Basin (water strictly below rim!)
    # Basin spans x in [-23.4, -12.2], y in [-8.6, +8.6]
    # Dark basin floor (z = 0.02 .. 0.12) & recessed calm water sheet (z = 0.30)
    st.add_box(-17.8, 0.0, 0.06, 11.0, 16.4, 0.12, "paving_dark")
    # Build water disc & carved rim arcs
    n_arc = 28
    water_pts = []
    rim_outer = []
    rim_inner = []
    for i in range(n_arc + 1):
        ang = -math.pi * 0.52 + math.pi * 1.04 * i / n_arc
        # Tri-lobed Baroque profile at front edge
        lobe = 1.0 + 0.14 * math.cos(3.0 * ang)
        r_x = 9.4 * lobe
        r_y = 8.4 * (0.95 + 0.05 * math.cos(2.0 * ang))
        px = -13.6 - math.cos(ang) * r_x
        py = math.sin(ang) * r_y
        water_pts.append((px, py, 0.30))
        rim_inner.append((px, py))
        rim_outer.append((px - math.cos(ang) * 0.52, py + math.sin(ang) * 0.52))
    # Close back of basin against rockery/chevron plinth
    water_pts.extend([(-13.2, 8.2, 0.30), (-13.2, -8.2, 0.30)])
    # Water face
    prev = len(st.bm.faces)
    w_verts = [st.bm.verts.new(p) for p in water_pts]
    st.bm.faces.new(w_verts)
    st._tag_new_faces(prev, "water_pool")

    # Carved marble basin rim segments (z = 0.0 .. 0.56)
    for i in range(n_arc):
        p0, p1 = rim_inner[i], rim_inner[i + 1]
        q0, q1 = rim_outer[i], rim_outer[i + 1]
        st.add_quad_prism(
            [(p0[0], p0[1], 0.0), (q0[0], q0[1], 0.0), (q1[0], q1[1], 0.0), (p1[0], p1[1], 0.0)],
            [(p0[0], p0[1], 0.56), (q0[0], q0[1], 0.56), (q1[0], q1[1], 0.56), (p1[0], p1[1], 0.56)],
            "marble_carved",
        )
    # Pair of reclining stone sea-beasts / scroll ornaments at basin front rim (Plate 10)
    for sy in (-1, 1):
        st.add_box(-22.2, sy * 3.8, 0.68, 1.3, 0.48, 0.32, "marble_white", rot_z=sy * 0.45)

    # 5) Central Baroque Stone Vase Fountain in Basin (Plate 10 — NO stone toad!)
    vx, vy = -18.8, 0.0
    st.add_cyl(vx, vy, 0.25, 1.25, 1.15, 0.50, 12, "marble_carved")
    st.add_cyl(vx, vy, 0.72, 0.85, 0.95, 0.48, 12, "marble_white")
    st.add_cyl(vx, vy, 1.20, 0.48, 0.75, 0.52, 12, "marble_carved")
    st.add_cyl(vx, vy, 1.65, 1.05, 0.65, 0.42, 12, "marble_white")
    st.add_cyl(vx, vy, 2.02, 0.40, 0.58, 0.38, 10, "marble_carved")
    # Main vertical water plume + 4 arching fall jets into basin
    st.add_cyl(vx, vy, 3.15, 0.14, 0.06, 2.1, 8, "water_jet")
    st.add_ico(vx, vy, 4.25, 0.28, 0.28, 0.22, "water_jet", subdiv=1)
    for k in range(4):
        a = k * math.pi * 0.5 + 0.4
        pts = [
            (vx + math.cos(a) * 0.25, vy + math.sin(a) * 0.25, 2.25),
            (vx + math.cos(a) * 0.95, vy + math.sin(a) * 0.95, 2.55),
            (vx + math.cos(a) * 1.65, vy + math.sin(a) * 1.65, 1.55),
            (vx + math.cos(a) * 2.15, vy + math.sin(a) * 2.15, 0.30),
        ]
        st.add_tube(pts, 0.045, 5, "water_jet")

    # Scallop cascade water curtain falling from giant shell into basin
    for dy in (-0.85, -0.42, 0.0, 0.42, 0.85):
        st.add_tube(
            [(shell_x - 0.35, dy, 2.25), (shell_x - 0.85, dy * 1.1, 1.45), (shell_x - 1.25, dy * 1.2, 0.30)],
            0.055,
            5,
            "water_jet",
        )

    st.finalize()


# ---------------------------------------------------------------------------
# 6. Twelve Zodiac Bronze Seated Figures in Qing Robes
# ---------------------------------------------------------------------------
def build_zodiac_statues(mats):
    zd = MeshGroup("Haiyantang_Zodiac_Statues", mats)

    # North 6 & South 6 pedestals flanking the chevron basin (Plate 10)
    # Arranged along chevron arms from inner (-13.8, ±4.0) to outer (-20.4, ±8.8)
    target = Vector((-18.5, 0.0, 0.7))
    for sy in (-1, 1):
        for i in range(6):
            t = i / 5.0
            px = -13.8 - 6.8 * t
            py = sy * (4.1 + 4.9 * t)
            # Carved marble pedestal (grounded at z = 0)
            zd.add_box(px, py, 0.42, 1.15, 1.15, 0.84, "marble_carved")
            zd.add_box(px, py, 0.88, 1.28, 1.28, 0.14, "marble_white")

            # Orientation toward pool center
            yaw = math.atan2(target.y - py, target.x - px)
            fwd = Vector((math.cos(yaw), math.sin(yaw), 0.0))
            side = Vector((-fwd.y, fwd.x, 0.0))

            # Seated human body in Qing court robes (dark bronze)
            # Robed lap/legs + seated torso
            zd.add_box(px + fwd.x * 0.10, py + fwd.y * 0.10, 1.22, 0.68, 0.66, 0.56, "bronze", rot_z=yaw)
            zd.add_cyl(px - fwd.x * 0.05, py - fwd.y * 0.05, 1.66, 0.30, 0.25, 0.62, 8, "bronze")
            # Wide robe sleeves & folded hands holding tablet/robe front
            for s_s in (-1, 1):
                sp = Vector((px, py, 1.62)) + side * (s_s * 0.26) + fwd * 0.10
                zd.add_box(sp.x, sp.y, sp.z, 0.24, 0.16, 0.38, "bronze", rot_z=yaw)
            zd.add_box(px + fwd.x * 0.24, py + fwd.y * 0.24, 1.56, 0.18, 0.22, 0.22, "bronze", rot_z=yaw)

            # Zodiac animal head (distinct ears/horns/snout by index)
            hx = px + fwd.x * 0.02
            hy = py + fwd.y * 0.02
            hz = 2.12
            zd.add_ico(hx, hy, hz, 0.17, 0.16, 0.18, "bronze", subdiv=1)
            # Snout/muzzle facing pool
            snout = Vector((hx, hy, hz - 0.03)) + fwd * 0.18
            zd.add_box(snout.x, snout.y, snout.z, 0.16, 0.12, 0.11, "bronze", rot_z=yaw)
            # Species variation: horns (ox/dragon/ram) or tall ears (rat/rabbit/horse/dog)
            kind = i + (0 if sy > 0 else 6)
            if kind in (1, 4, 7):  # Ox, Dragon, Goat -> horns
                for s_s in (-1, 1):
                    hp = Vector((hx, hy, hz + 0.16)) + side * (s_s * 0.12)
                    zd.add_cyl(hp.x, hp.y, hp.z, 0.035, 0.015, 0.18, 5, "bronze", rot_x=s_s * 0.45)
            elif kind in (0, 3, 6, 10):  # Rat, Rabbit, Horse, Dog -> ears
                for s_s in (-1, 1):
                    ep = Vector((hx, hy, hz + 0.18)) + side * (s_s * 0.09)
                    zd.add_box(ep.x, ep.y, ep.z, 0.05, 0.04, 0.16 if kind == 3 else 0.10, "bronze", rot_z=yaw)

            # Water jet arching from zodiac mouth toward basin center
            mouth = Vector((hx, hy, hz - 0.03)) + fwd * 0.28
            mid_jet = mouth.lerp(Vector((-18.5, 0.0, 1.35)), 0.5) + Vector((0.0, 0.0, 0.75))
            land_jet = Vector((-18.5 + (px + 17.0) * 0.15, py * 0.12, 0.30))
            zd.add_tube([mouth, mid_jet, land_jet], 0.032, 5, "water_jet")

    # Continuous stepped marble terrace bench backing the 12 zodiac pedestals
    for sy in (-1, 1):
        p0 = Vector((-13.4, sy * 3.8, 0.40))
        p1 = Vector((-21.2, sy * 9.3, 0.40))
        mid = (p0 + p1) * 0.5
        d = p1 - p0
        zd.add_box(mid.x, mid.y, 0.35, d.length, 1.4, 0.70, "marble_white", rot_z=math.atan2(d.y, d.x))

    zd.finalize()


# ---------------------------------------------------------------------------
# 7. Forecourt Paving, Foreground Twin Lantern Pedestals & Garden Setting
# ---------------------------------------------------------------------------
def build_landscape(mats):
    env = MeshGroup("Haiyantang_Landscape", mats)

    # Diagonal stone forecourt & bounded garden earth base (92 x 82 m)
    env.add_box(2.0, 0.0, -0.35, 92.0, 82.0, 0.70, "grass")
    env.add_box(2.0, 0.0, -0.02, 86.0, 72.0, 0.10, "paving_light")

    # Clipped diagonal stone grid strictly inside the western forecourt (x in [-39, -11], y in [-23, 23])
    for u in range(-18, 19):
        c_val = u * 2.4
        # Line x + y = c_val clipped to x in [-38, -12], y in [-21, 21]
        pts1 = []
        for x_try in (-38.0, -12.0):
            y_try = c_val - x_try
            if -21.0 <= y_try <= 21.0:
                pts1.append((x_try, y_try))
        for y_try in (-21.0, 21.0):
            x_try = c_val - y_try
            if -38.0 <= x_try <= -12.0:
                pts1.append((x_try, y_try))
        if len(pts1) >= 2:
            p0, p1 = Vector((pts1[0][0], pts1[0][1], 0.035)), Vector((pts1[-1][0], pts1[-1][1], 0.035))
            d = p1 - p0
            if d.length > 1.0:
                mid = (p0 + p1) * 0.5
                env.add_box(mid.x, mid.y, 0.035, d.length, 0.07, 0.02, "paving_dark", rot_z=math.atan2(d.y, d.x))
        # Line x - y = c_val clipped similarly
        c2 = -25.0 + u * 2.4
        pts2 = []
        for x_try in (-38.0, -12.0):
            y_try = x_try - c2
            if -21.0 <= y_try <= 21.0:
                pts2.append((x_try, y_try))
        for y_try in (-21.0, 21.0):
            x_try = c2 + y_try
            if -38.0 <= x_try <= -12.0:
                pts2.append((x_try, y_try))
        if len(pts2) >= 2:
            p0, p1 = Vector((pts2[0][0], pts2[0][1], 0.035)), Vector((pts2[-1][0], pts2[-1][1], 0.035))
            d = p1 - p0
            if d.length > 1.0:
                mid = (p0 + p1) * 0.5
                env.add_box(mid.x, mid.y, 0.035, d.length, 0.07, 0.02, "paving_dark", rot_z=math.atan2(d.y, d.x))

    # Foreground Twin Monumental Baroque Stone Lantern/Vase Pedestals (Plate 10 bottom corners!)
    for sy in (-1, 1):
        lx, ly = -28.0, sy * 14.5
        env.add_box(lx, ly, 0.30, 3.0, 3.0, 0.60, "marble_carved")
        env.add_box(lx, ly, 1.25, 2.2, 2.2, 1.30, "marble_white")
        env.add_box(lx, ly, 2.02, 2.5, 2.5, 0.24, "marble_carved")
        env.add_box(lx, ly, 2.65, 1.5, 1.5, 1.05, "marble_white")
        env.add_cyl(lx, ly, 3.55, 0.68, 0.34, 0.85, 8, "marble_carved")
        env.add_ico(lx, ly, 4.18, 0.34, 0.34, 0.46, "marble_white", subdiv=1)

    # Low garden boundary walls so Plate 11 South elevation remains unobstructed
    for sy in (-1, 1):
        env.add_box(2.0, sy * 34.5, 0.85, 84.0, 0.45, 1.70, "wall_red")
        env.add_box(2.0, sy * 34.5, 1.78, 84.4, 0.72, 0.26, "glaze_peacock")
        # Low ornamental inner gallery walls behind foreground pedestals (Plate 10)
        env.add_box(-28.0, sy * 23.0, 1.35, 14.0, 0.45, 2.70, "marble_carved")
        env.add_box(-28.0, sy * 23.0, 2.80, 14.2, 0.65, 0.22, "glaze_peacock")
    # East perimeter wall behind reservoir
    env.add_box(46.0, 0.0, 1.75, 0.55, 69.0, 3.50, "wall_red")
    env.add_box(46.0, 0.0, 3.60, 0.82, 69.4, 0.30, "glaze_peacock")

    # Clipped European conical cypresses & garden trees framing the courtyard (not blocking west facade!)
    rng = random.Random(1786)
    cypress_pts = [
        (-28.0, -20.5), (-24.0, -24.5), (-18.0, -26.5), (-12.0, -27.0),
        (-28.0, 20.5), (-24.0, 24.5), (-18.0, 26.5), (-12.0, 27.0),
        (10.0, -22.5), (16.0, -22.5), (22.0, -22.5), (28.0, -22.5),
        (10.0, 22.5), (16.0, 22.5), (22.0, 22.5), (28.0, 22.5),
    ]
    for cx, cy in cypress_pts:
        h = rng.uniform(3.8, 4.8)
        env.add_cyl(cx, cy, 0.45, 0.16, 0.12, 0.9, 6, "bark")
        env.add_cyl(cx, cy, 0.8 + h * 0.45, 0.95, 0.10, h, 8, "pine")

    # Larger framing pines, willows & autumn trees on outer edges
    big_trees = [
        (-34.0, -27.5, 1.15, "autumn"), (-35.5, 27.0, 1.20, "willow"),
        (-16.0, 30.5, 1.10, "pine"), (-16.0, -30.5, 1.10, "autumn"),
        (2.0, 29.5, 1.25, "willow"), (2.0, -29.5, 1.15, "pine"),
        (24.0, 29.0, 1.15, "autumn"), (24.0, -29.0, 1.15, "willow"),
        (42.0, 26.0, 1.20, "pine"), (42.0, -26.0, 1.20, "autumn"),
    ]
    for tx, ty, sc, mk in big_trees:
        th = 4.2 * sc
        env.add_cyl(tx, ty, th * 0.45, 0.28 * sc, 0.18 * sc, th, 7, "bark")
        for dx, dy, dz, r in [
            (0.0, 0.0, th + 1.6 * sc, 2.3 * sc),
            (-1.2 * sc, 0.8 * sc, th + 1.0 * sc, 1.7 * sc),
            (1.1 * sc, -0.9 * sc, th + 1.1 * sc, 1.6 * sc),
        ]:
            env.add_ico(tx + dx, ty + dy, dz, r, r, r * 0.82, mk, subdiv=2)

    env.finalize()


def build_hero_backdrop(mats):
    bd = MeshGroup("Hero_Backdrop", mats)
    bd.add_box(0.0, 0.0, -0.55, 420.0, 420.0, 0.30, "grass")
    # Distant garden woodland belt framing the background horizon in hero shot
    rng = random.Random(1744)
    for k in range(34):
        bx = 58.0 + rng.uniform(-8.0, 18.0)
        by = -62.0 + k * 4.2 + rng.uniform(-1.0, 1.0)
        sc = rng.uniform(1.3, 2.0)
        mk = rng.choice(["pine", "pine", "willow", "autumn"])
        bd.add_cyl(bx, by, 2.5 * sc, 0.30 * sc, 0.18 * sc, 5.0 * sc, 6, "bark")
        bd.add_ico(bx, by, 5.4 * sc, 3.2 * sc, 3.2 * sc, 2.6 * sc, mk, subdiv=1)
    for k in range(20):
        bx = -20.0 + k * 4.5
        by = 54.0 + rng.uniform(-4.0, 8.0)
        sc = rng.uniform(1.3, 1.9)
        mk = rng.choice(["pine", "willow", "autumn"])
        bd.add_cyl(bx, by, 2.5 * sc, 0.30 * sc, 0.18 * sc, 5.0 * sc, 6, "bark")
        bd.add_ico(bx, by, 5.4 * sc, 3.1 * sc, 3.1 * sc, 2.5 * sc, mk, subdiv=1)
    return bd.finalize()


# ---------------------------------------------------------------------------
# 8. Lighting, Cameras, GLB Export & Rendering
# ---------------------------------------------------------------------------
def setup_cycles(samples=40):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons.get("cycles")
    gpu_ready = False
    if prefs:
        cprefs = prefs.preferences
        for dev_type in ("OPTIX", "CUDA", "HIP", "METAL"):
            try:
                cprefs.compute_device_type = dev_type
                cprefs.get_devices()
                if any(d.type == dev_type for d in cprefs.devices):
                    for d in cprefs.devices:
                        d.use = d.type == dev_type
                    gpu_ready = True
                    break
            except Exception:
                continue
    scene.cycles.device = "GPU" if gpu_ready else "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 3
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"


def setup_hero_world():
    scene = bpy.context.scene
    world = bpy.data.worlds.new("Hero_World")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_disc = True
    sky.sun_elevation = math.radians(20.0)
    sky.sun_rotation = math.radians(55.0)
    sky.air_density = 1.2
    sky.aerosol_density = 1.15
    sky.ozone_density = 1.3
    bg.inputs["Strength"].default_value = 0.22
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def setup_studio_world():
    scene = bpy.context.scene
    for o in list(bpy.data.objects):
        if o.type == "LIGHT":
            bpy.data.objects.remove(o, do_unlink=True)
    world = bpy.data.worlds.new("Studio_World")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.95, 0.94, 0.92, 1.0)
    bg.inputs["Strength"].default_value = 0.55
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    s1 = bpy.data.lights.new("Studio_Sun", type="SUN")
    s1.energy = 3.2
    s1.angle = math.radians(2.5)
    s1.color = (1.0, 0.96, 0.90)
    o1 = bpy.data.objects.new("Studio_Sun", s1)
    o1.rotation_euler = Euler((math.radians(46.0), math.radians(14.0), math.radians(-38.0)), "XYZ")
    bpy.context.collection.objects.link(o1)


def add_camera(name, loc, target, lens=35.0, ortho_scale=None):
    cam_data = bpy.data.cameras.new(name)
    if ortho_scale is not None:
        cam_data.type = "ORTHO"
        cam_data.ortho_scale = ortho_scale
    else:
        cam_data.lens = lens
    cam_data.clip_start = 0.2
    cam_data.clip_end = 600.0
    cam = bpy.data.objects.new(name, cam_data)
    cam.location = Vector(loc)
    direction = Vector(target) - Vector(loc)
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(cam)
    return cam


def convert_png_to_webp(png_path, webp_path, quality=88, bg_hex=None):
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
    tris = sum(sum(max(1, len(p.vertices) - 2) for p in o.data.polygons) for o in bpy.data.objects if o.type == "MESH")
    print(f"[EXPORT] {GLB_PATH.name}: {size_mb:.2f} MB (~{tris} tris)", flush=True)


def main():
    clear_scene()
    mats = build_materials()

    build_palace(mats)
    build_stairs_and_fountain(mats)
    build_zodiac_statues(mats)
    build_landscape(mats)

    export_glb()
    if ARGS.glb_only:
        return

    backdrop = build_hero_backdrop(mats)
    setup_cycles(samples=ARGS.samples)
    setup_hero_world()

    scene = bpy.context.scene
    scene.render.resolution_x = 2940
    scene.render.resolution_y = 1912
    scene.render.resolution_percentage = 100

    # Southwest 3/4 aerial framing the 11-bay west facade, twin chevron stairs, giant scallop, 12 zodiac statues & twin foreground pedestals
    cam_hero = add_camera("Cam_Hero", (-54.0, -34.0, 22.0), (-9.0, 0.5, 4.4), lens=34.0)
    scene.camera = cam_hero
    tmp_hero = RENDERS_DIR / "_tmp_hero.png"
    scene.render.filepath = str(tmp_hero)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_hero, RENDERS_DIR / "haiyantang-hero.webp", quality=90)

    bpy.data.objects.remove(backdrop, do_unlink=True)
    setup_studio_world()
    setup_cycles(samples=28)
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1200

    # 1) Front view (from West looking East squarely at the 11-bay facade - Plate 10)
    cam_front = add_camera("Cam_Front", (-115.0, 0.0, 6.5), (0.0, 0.0, 6.0), ortho_scale=68.0)
    scene.camera = cam_front
    tmp_front = RENDERS_DIR / "_tmp_front.png"
    scene.render.filepath = str(tmp_front)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_front, RENDERS_DIR / "haiyantang-front.webp", quality=88, bg_hex=(242, 239, 233))

    # 2) Side view (from South looking North at H-shaped elevation & reservoir - Plate 11)
    cam_side = add_camera("Cam_Side", (6.0, -115.0, 6.5), (6.0, 0.0, 6.0), ortho_scale=90.0)
    scene.camera = cam_side
    tmp_side = RENDERS_DIR / "_tmp_side.png"
    scene.render.filepath = str(tmp_side)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_side, RENDERS_DIR / "haiyantang-side.webp", quality=88, bg_hex=(242, 239, 233))

    # 3) Oblique studio 3/4 view
    cam_obl = add_camera("Cam_Oblique", (-56.0, -56.0, 44.0), (2.0, 0.0, 3.8), ortho_scale=96.0)
    scene.camera = cam_obl
    tmp_obl = RENDERS_DIR / "_tmp_oblique.png"
    scene.render.filepath = str(tmp_obl)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_obl, RENDERS_DIR / "haiyantang-oblique.webp", quality=88, bg_hex=(242, 239, 233))

    print("[DONE] Haiyantang 3D assets rendered successfully!", flush=True)


if __name__ == "__main__":
    main()
