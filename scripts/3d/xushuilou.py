"""
Blender 5.3.1 Full-Environment Parametric Restoration Script
Scene: 长春园 · 蓄水楼 (Water Tower / Xushuilou, Xiyanglou)
Historical Basis:
  - 1786 Imperial Copperplate Engravings 《圆明园西洋楼二十景》:
    Plate 3 (蓄水楼东面 / East Facade of the Water Tower)
  - 1873 Ernst Ohlmer historic ruins photographs & northwest Xieqiqu hydraulic site survey
  - Elevated tin-lined reservoir ("锡海") feeding Xieqiqu's fountains via copper conduits
Outputs (relative to --out-dir or script directory):
  - xushuilou.glb (uncompressed core glTF 2.0, metric Y-up, <= 7 MB)
  - renders/xushuilou-hero.webp    (2940x1912, early-summer golden sky)
  - renders/xushuilou-front.webp   (1920x1200, #F2EFE9 studio ortho - East facade)
  - renders/xushuilou-side.webp    (1920x1200, #F2EFE9 studio ortho - South side)
  - renders/xushuilou-oblique.webp (1920x1200, #F2EFE9 studio oblique)
"""

import argparse
import math
import os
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
    parser = argparse.ArgumentParser(description="Build Xushuilou 3D scene")
    parser.add_argument("--out-dir", type=str, default=None, help="Output directory")
    return parser.parse_args(argv)


ARGS = parse_args()
OUT_DIR = Path(ARGS.out_dir).resolve() if ARGS.out_dir else Path(__file__).resolve().parent
OUT_DIR.mkdir(parents=True, exist_ok=True)
RENDERS_DIR = OUT_DIR / "renders"
RENDERS_DIR.mkdir(parents=True, exist_ok=True)
GLB_PATH = OUT_DIR / "xushuilou.glb"
BLEND_PATH = OUT_DIR / "长春园蓄水楼_全环境_v01.blend"


# ---------------------------------------------------------------------------
# 1. Scene Reset & Material Library (Pure Procedural PBR, Zero External Maps)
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

    if noise_scale > 0.0 and noise_strength > 0.0:
        tex_coord = nt.nodes.new("ShaderNodeTexCoord")
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = noise_scale
        noise.inputs["Detail"].default_value = 5.0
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
            "Marble_Carved", (0.79, 0.76, 0.70), roughness=0.45, noise_scale=3.5, noise_strength=0.18
        ),
        "brick_gray": make_pbr_mat(
            "Brick_Gray", (0.43, 0.43, 0.41), roughness=0.78, noise_scale=5.0, noise_strength=0.20
        ),
        "brick_warm": make_pbr_mat(
            "Brick_Warm_Stucco", (0.65, 0.31, 0.23), roughness=0.72, noise_scale=3.0, noise_strength=0.16
        ),
        "paving_light": make_pbr_mat(
            "Paving_Light_Stone", (0.67, 0.65, 0.60), roughness=0.68, noise_scale=2.6, noise_strength=0.16
        ),
        "paving_dark": make_pbr_mat(
            "Paving_Dark_Border", (0.42, 0.41, 0.39), roughness=0.72, noise_scale=4.0, noise_strength=0.14
        ),
        "timber_dark": make_pbr_mat(
            "Timber_Door_Dark", (0.26, 0.14, 0.09), roughness=0.58, noise_scale=6.0, noise_strength=0.12
        ),
        "window_glass": make_pbr_mat(
            "Window_Glass_Dark", (0.09, 0.13, 0.16), roughness=0.10, specular=0.85, coat_weight=0.6
        ),
        "glaze_yellow": make_pbr_mat(
            "Glaze_Imperial_Yellow", (0.82, 0.59, 0.11), roughness=0.20, coat_weight=0.7, coat_roughness=0.08
        ),
        "glaze_green": make_pbr_mat(
            "Glaze_Emerald_Green", (0.11, 0.40, 0.24), roughness=0.22, coat_weight=0.65, coat_roughness=0.10
        ),
        "glaze_turquoise": make_pbr_mat(
            "Glaze_Peacock_Turquoise", (0.09, 0.44, 0.47), roughness=0.18, coat_weight=0.75, coat_roughness=0.08
        ),
        "roof_gray": make_pbr_mat(
            "Roof_Gray_Tile", (0.31, 0.33, 0.35), roughness=0.65, noise_scale=4.5, noise_strength=0.15
        ),
        "gold_finial": make_pbr_mat(
            "Gold_Finial", (0.88, 0.69, 0.22), roughness=0.22, metallic=0.88
        ),
        "bronze_pipe": make_pbr_mat(
            "Bronze_Hydraulic", (0.36, 0.30, 0.20), roughness=0.36, metallic=0.82
        ),
        "iron_dark": make_pbr_mat(
            "Wrought_Iron", (0.14, 0.15, 0.16), roughness=0.42, metallic=0.78
        ),
        "water_clear": make_pbr_mat(
            "Water_Basin", (0.09, 0.27, 0.29), roughness=0.05, specular=0.9, coat_weight=0.85, coat_roughness=0.03
        ),
        "grass_summer": make_pbr_mat(
            "Grass_Early_Summer", (0.17, 0.33, 0.12), roughness=0.88, noise_scale=1.6, noise_strength=0.26
        ),
        "earth_plinth": make_pbr_mat(
            "Earth_Plinth_Edge", (0.36, 0.33, 0.28), roughness=0.85
        ),
        "hedge_green": make_pbr_mat(
            "Clipped_Cypress_Hedge", (0.13, 0.29, 0.12), roughness=0.82, noise_scale=4.0, noise_strength=0.22
        ),
        "pine_needle": make_pbr_mat(
            "Pine_Canopy_Dark", (0.10, 0.25, 0.11), roughness=0.84, noise_scale=3.2, noise_strength=0.20
        ),
        "deciduous_summer": make_pbr_mat(
            "Summer_Tree_Fresh", (0.21, 0.40, 0.15), roughness=0.80, noise_scale=2.8, noise_strength=0.22
        ),
        "bark_brown": make_pbr_mat(
            "Tree_Bark", (0.28, 0.20, 0.14), roughness=0.90
        ),
        "rock_taihu": make_pbr_mat(
            "Rock_Taihu", (0.48, 0.46, 0.43), roughness=0.78, noise_scale=3.2, noise_strength=0.22
        ),
        "distant_hills": make_pbr_mat(
            "Distant_Western_Hills", (0.22, 0.31, 0.35), roughness=0.95
        ),
        "distant_ground": make_pbr_mat(
            "Distant_Garden_Ground", (0.36, 0.40, 0.28), roughness=0.94
        ),
    }


# ---------------------------------------------------------------------------
# 2. BMesh Geometry Builder Helper
# ---------------------------------------------------------------------------
class MeshGroup:
    def __init__(self, name, mats_dict):
        self.name = name
        self.mats_dict = mats_dict
        self.mat_order = []
        self.mat_idx = {}
        self.bm = bmesh.new()

    def _get_mat_index(self, mat_key):
        if mat_key not in self.mat_idx:
            self.mat_idx[mat_key] = len(self.mat_order)
            self.mat_order.append(mat_key)
        return self.mat_idx[mat_key]

    def add_box(self, center, size, mat_key, rot_z=0.0, rot_y=0.0):
        mi = self._get_mat_index(mat_key)
        sx, sy, sz = size
        m = (
            Matrix.Translation(Vector(center))
            @ Matrix.Rotation(rot_z, 4, "Z")
            @ Matrix.Rotation(rot_y, 4, "Y")
            @ Matrix.Diagonal((sx, sy, sz, 1.0))
        )
        res = bmesh.ops.create_cube(self.bm, size=1.0, matrix=m)
        verts = set(res["verts"])
        for f in self.bm.faces:
            if all(v in verts for v in f.verts):
                f.material_index = mi

    def add_cylinder(self, center, r_bot, r_top, height, segs, mat_key, rot_z=0.0, rot_y=0.0, rot_x=0.0):
        mi = self._get_mat_index(mat_key)
        m = (
            Matrix.Translation(Vector(center))
            @ Matrix.Rotation(rot_z, 4, "Z")
            @ Matrix.Rotation(rot_y, 4, "Y")
            @ Matrix.Rotation(rot_x, 4, "X")
        )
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
        verts = set(res["verts"])
        for f in self.bm.faces:
            if all(v in verts for v in f.verts):
                f.material_index = mi

    def add_icosphere(self, center, radius, subdiv, mat_key, scale=(1.0, 1.0, 1.0)):
        mi = self._get_mat_index(mat_key)
        m = (
            Matrix.Translation(Vector(center))
            @ Matrix.Diagonal((scale[0], scale[1], scale[2], 1.0))
        )
        res = bmesh.ops.create_icosphere(
            self.bm, subdivisions=subdiv, radius=radius, matrix=m
        )
        verts = set(res["verts"])
        for f in self.bm.faces:
            if all(v in verts for v in f.verts):
                f.material_index = mi

    def add_quad_prism(self, pts_bot, pts_top, mat_key):
        mi = self._get_mat_index(mat_key)
        vb = [self.bm.verts.new(Vector(p)) for p in pts_bot]
        vt = [self.bm.verts.new(Vector(p)) for p in pts_top]
        n = len(vb)
        faces = []
        try:
            faces.append(self.bm.faces.new(list(reversed(vb))))
        except ValueError:
            pass
        try:
            faces.append(self.bm.faces.new(vt))
        except ValueError:
            pass
        for i in range(n):
            j = (i + 1) % n
            try:
                faces.append(self.bm.faces.new([vb[i], vb[j], vt[j], vt[i]]))
            except ValueError:
                pass
        for f in faces:
            f.material_index = mi

    def add_arch_opening_wall(
        self,
        center_x,
        center_y,
        z_bot,
        total_w,
        thickness,
        total_h,
        open_w,
        spring_h,
        arch_r,
        mat_key,
        along_y=True,
        segs=12,
    ):
        mi = self._get_mat_index(mat_key)
        half_w = total_w * 0.5
        half_t = thickness * 0.5
        half_o = open_w * 0.5

        def to_world(u, v, z):
            if along_y:
                return (center_x + v, center_y + u, z)
            return (center_x + u, center_y + v, z)

        pier_w = half_w - half_o
        if pier_w > 0.02:
            for sgn in (-1.0, 1.0):
                u0 = sgn * half_o
                u1 = sgn * half_w
                if u0 > u1:
                    u0, u1 = u1, u0
                pb = [
                    to_world(u0, -half_t, z_bot),
                    to_world(u1, -half_t, z_bot),
                    to_world(u1, half_t, z_bot),
                    to_world(u0, half_t, z_bot),
                ]
                pt = [
                    to_world(u0, -half_t, z_bot + total_h),
                    to_world(u1, -half_t, z_bot + total_h),
                    to_world(u1, half_t, z_bot + total_h),
                    to_world(u0, half_t, z_bot + total_h),
                ]
                self.add_quad_prism(pb, pt, mat_key)

        z_top = z_bot + total_h
        z_spring = z_bot + spring_h
        for i in range(segs):
            a0 = math.pi * (1.0 - i / segs)
            a1 = math.pi * (1.0 - (i + 1) / segs)
            u0 = arch_r * math.cos(a0)
            z0 = z_spring + arch_r * math.sin(a0)
            u1 = arch_r * math.cos(a1)
            z1 = z_spring + arch_r * math.sin(a1)

            v_f0 = self.bm.verts.new(Vector(to_world(u0, -half_t, z0)))
            v_f1 = self.bm.verts.new(Vector(to_world(u1, -half_t, z1)))
            v_f2 = self.bm.verts.new(Vector(to_world(u1, -half_t, z_top)))
            v_f3 = self.bm.verts.new(Vector(to_world(u0, -half_t, z_top)))

            v_b0 = self.bm.verts.new(Vector(to_world(u0, half_t, z0)))
            v_b1 = self.bm.verts.new(Vector(to_world(u1, half_t, z1)))
            v_b2 = self.bm.verts.new(Vector(to_world(u1, half_t, z_top)))
            v_b3 = self.bm.verts.new(Vector(to_world(u0, half_t, z_top)))

            for quad in (
                [v_f0, v_f1, v_f2, v_f3],
                [v_b1, v_b0, v_b3, v_b2],
                [v_f3, v_f2, v_b2, v_b3],
                [v_f1, v_f0, v_b0, v_b1],
            ):
                try:
                    f = self.bm.faces.new(quad)
                    f.material_index = mi
                except ValueError:
                    pass

    def add_baroque_urn(self, cx, cy, z_base, scale=1.0):
        s = scale
        self.add_box((cx, cy, z_base + 0.14 * s), (0.60 * s, 0.60 * s, 0.28 * s), "marble_carved")
        self.add_cylinder((cx, cy, z_base + 0.40 * s), 0.22 * s, 0.12 * s, 0.24 * s, 10, "marble_white")
        self.add_cylinder((cx, cy, z_base + 0.72 * s), 0.13 * s, 0.30 * s, 0.42 * s, 10, "marble_white")
        self.add_cylinder((cx, cy, z_base + 1.05 * s), 0.30 * s, 0.16 * s, 0.24 * s, 10, "marble_carved")
        self.add_cylinder((cx, cy, z_base + 1.24 * s), 0.16 * s, 0.22 * s, 0.14 * s, 10, "marble_white")
        self.add_icosphere((cx, cy, z_base + 1.42 * s), 0.13 * s, 1, "marble_white", (1.0, 1.0, 1.3))

    def add_balustrade_run(self, p0, p1, z_base, height=1.02, post_step=2.0):
        v0, v1 = Vector((p0[0], p0[1], 0.0)), Vector((p1[0], p1[1], 0.0))
        dv = v1 - v0
        length = dv.length
        if length < 0.2:
            return
        mid = (v0 + v1) * 0.5
        ang = math.atan2(dv.y, dv.x)
        # Bottom curb & top rail
        self.add_box((mid.x, mid.y, z_base + 0.10), (length, 0.36, 0.20), "marble_carved", rot_z=ang)
        self.add_box((mid.x, mid.y, z_base + height - 0.08), (length, 0.38, 0.16), "marble_white", rot_z=ang)
        # Balusters
        n_bal = max(2, int(round(length / 0.42)))
        for i in range(1, n_bal):
            f = i / n_bal
            pt = v0.lerp(v1, f)
            self.add_cylinder((pt.x, pt.y, z_base + 0.20 + (height - 0.36) * 0.5), 0.075, 0.09, height - 0.36, 8, "marble_white")
        # End & intermediate square piers
        n_posts = max(1, int(round(length / post_step)))
        for k in range(n_posts + 1):
            pt = v0.lerp(v1, k / n_posts)
            self.add_box((pt.x, pt.y, z_base + (height + 0.16) * 0.5), (0.44, 0.44, height + 0.16), "marble_carved", rot_z=ang)
            self.add_icosphere((pt.x, pt.y, z_base + height + 0.28), 0.14, 1, "marble_white", (1.0, 1.0, 1.25))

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


# ---------------------------------------------------------------------------
# 3. Ground Plinth, Changchun Garden West Wall & Baroque Hydraulic Forecourt
# ---------------------------------------------------------------------------
def build_plinth_and_courtyard(mats):
    g = MeshGroup("Xushuilou_Plinth_And_Forecourt", mats)

    # Bounded museum plinth: 78m (X in [-36, +42]) x 74m (Y in [-37, +37])
    CX = 3.0
    g.add_box((CX, 0.0, -0.92), (78.0, 74.0, 1.76), "earth_plinth")
    g.add_box((CX, 0.0, -0.02), (77.4, 73.4, 0.06), "grass_summer")

    # Perimeter stone trim
    g.add_box((CX, -37.0, -0.88), (78.2, 0.55, 1.84), "paving_dark")
    g.add_box((CX, 37.0, -0.88), (78.2, 0.55, 1.84), "paving_dark")
    g.add_box((-36.0, 0.0, -0.88), (0.55, 74.2, 1.84), "paving_dark")
    g.add_box((42.0, 0.0, -0.88), (0.55, 74.2, 1.84), "paving_dark")

    # Geometric Baroque stone-paved forecourt on the East side (x in [+7.5, +33.5])
    g.add_box((20.5, 0.0, 0.03), (26.0, 34.0, 0.08), "paving_light")
    for x_band in (8.2, 14.5, 23.5, 32.8):
        g.add_box((x_band, 0.0, 0.05), (0.55, 33.6, 0.06), "paving_dark")
    for y_band in (-16.6, -9.0, 9.0, 16.6):
        g.add_box((20.5, y_band, 0.05), (25.6, 0.55, 0.06), "paving_dark")

    # Axial ceremonial walkway extending east toward Xieqiqu
    g.add_box((27.0, 0.0, 0.06), (29.0, 5.8, 0.06), "paving_light")
    g.add_box((27.0, -3.05, 0.07), (29.0, 0.35, 0.06), "paving_dark")
    g.add_box((27.0, 3.05, 0.07), (29.0, 0.35, 0.06), "paving_dark")

    # Octagonal Baroque Hydraulic Inspection Basin / Conduit Node in East Forecourt (x=25.5, y=0)
    # Kept cleanly offset from the twin stair landing so circulation & Plate 3 silhouette remain crisp
    BX = 26.0
    segs_b = 16
    r_in, r_out = 3.25, 3.85
    # Basin floor & submerged clear water (z = 0.38 < rim z = 0.66)
    g.add_cylinder((BX, 0.0, 0.06), r_out + 0.45, r_out + 0.45, 0.14, segs_b, "marble_carved")
    g.add_cylinder((BX, 0.0, 0.18), r_in, r_in, 0.12, segs_b, "paving_dark")
    g.add_cylinder((BX, 0.0, 0.34), r_in - 0.05, r_in - 0.05, 0.10, segs_b, "water_clear")
    for i in range(segs_b):
        a0 = 2.0 * math.pi * i / segs_b
        a1 = 2.0 * math.pi * (i + 1) / segs_b
        pb = [
            (BX + r_in * math.cos(a0), r_in * math.sin(a0), 0.12),
            (BX + r_out * math.cos(a0), r_out * math.sin(a0), 0.12),
            (BX + r_out * math.cos(a1), r_out * math.sin(a1), 0.12),
            (BX + r_in * math.cos(a1), r_in * math.sin(a1), 0.12),
        ]
        pt = [(px, py, 0.66) for (px, py, _) in pb]
        g.add_quad_prism(pb, pt, "marble_white")
    # Central bronze hydraulic fountain jet nozzle & stone plinth
    g.add_cylinder((BX, 0.0, 0.50), 0.65, 0.52, 0.48, 10, "marble_carved")
    g.add_cylinder((BX, 0.0, 0.85), 0.22, 0.14, 0.32, 10, "bronze_pipe")
    g.add_icosphere((BX, 0.0, 1.08), 0.12, 1, "bronze_pipe")

    # Raised stone-covered hydraulic conduit trench running east from tower basement under forecourt
    g.add_box((16.5, 0.0, 0.09), (11.5, 1.15, 0.08), "marble_carved")
    g.add_box((35.5, 0.0, 0.09), (12.0, 1.15, 0.08), "marble_carved")

    # Changchun Garden Western & Northern/Southern Baroque Enclosure Walls
    # West boundary wall behind Xushuilou at x = -23.5, North y = +24.5, South y = -24.5
    def add_garden_wall(p0, p1):
        v0, v1 = Vector((p0[0], p0[1], 0.0)), Vector((p1[0], p1[1], 0.0))
        dv = v1 - v0
        length = dv.length
        if length < 0.2:
            return
        mid = (v0 + v1) * 0.5
        ang = math.atan2(dv.y, dv.x)
        g.add_box((mid.x, mid.y, 0.28), (length, 0.82, 0.56), "marble_carved", rot_z=ang)
        g.add_box((mid.x, mid.y, 1.50), (length, 0.64, 1.92), "brick_warm", rot_z=ang)
        g.add_box((mid.x, mid.y, 2.56), (length, 0.78, 0.22), "marble_white", rot_z=ang)
        g.add_box((mid.x, mid.y, 2.78), (length, 0.88, 0.22), "glaze_green", rot_z=ang)
        g.add_box((mid.x, mid.y, 2.94), (length, 0.26, 0.12), "glaze_yellow", rot_z=ang)
        n_pil = max(1, int(round(length / 5.4)))
        for k in range(n_pil + 1):
            pt = v0.lerp(v1, k / n_pil)
            g.add_box((pt.x, pt.y, 1.45), (0.48, 0.86, 2.60), "marble_white", rot_z=ang)

    add_garden_wall((-23.5, -24.5), (-23.5, 24.5))
    add_garden_wall((-23.5, 24.5), (34.0, 24.5))
    add_garden_wall((-23.5, -24.5), (34.0, -24.5))
    # East perimeter low screen wall with wide open gateway toward Xieqiqu
    add_garden_wall((34.0, -24.5), (34.0, -4.8))
    add_garden_wall((34.0, 4.8), (34.0, 24.5))
    for sy in (-4.8, 4.8):
        g.add_box((34.0, sy, 1.75), (1.15, 1.15, 3.50), "marble_carved")
        g.add_baroque_urn(34.0, sy, 3.50, scale=0.82)

    return g.finalize()


# ---------------------------------------------------------------------------
# 4. Main Water Tower Building (蓄水楼主体 · 坐西朝东 · 2-Story Reservoir Tower)
# ---------------------------------------------------------------------------
def build_water_tower(mats):
    g = MeshGroup("Xushuilou_Main_Water_Tower", mats)

    # Main masonry footprint: X in [-8.2, +7.2] (depth 15.4m), Y in [-13.0, +13.0] (width 26.0m)
    X_W, X_E = -8.2, 7.2
    X_C = 0.5 * (X_W + X_E)  # -0.5
    DEPTH = X_E - X_W        # 15.4
    WIDTH = 26.0

    # 4A. White Marble Stepped Plinth (z = 0.0 .. 1.15)
    g.add_box((X_C, 0.0, 0.35), (DEPTH + 1.4, WIDTH + 1.4, 0.70), "marble_carved")
    g.add_box((X_C, 0.0, 0.92), (DEPTH + 0.7, WIDTH + 0.7, 0.46), "marble_white")

    # 4B. Core Structural Shell & Ground Floor (z = 1.15 .. 6.20, h = 5.05m)
    Z1_BOT = 1.15
    Z1_TOP = 6.20
    H1 = Z1_TOP - Z1_BOT

    # Inner dark backing core (recessed behind arches so windows/doors have real depth)
    g.add_box((X_C, 0.0, Z1_BOT + H1 * 0.5), (DEPTH - 0.70, WIDTH - 0.70, H1 - 0.1), "window_glass")
    # Ground floor solid warm red-ochre stucco & gray brick masonry walls with 5 East-West bays
    bay_ys = [-9.6, -4.8, 0.0, 4.8, 9.6]

    # East Facade (x = X_E) & West Facade (x = X_W): 5 arched bays each
    for x_face, sgn_out in ((X_E - 0.32, 1.0), (X_W + 0.32, -1.0)):
        for i, yc in enumerate(bay_ys):
            is_center = (i == 2)
            open_w = 2.45 if is_center else 1.85
            spring_h = 3.25 if is_center else 3.00
            arch_r = open_w * 0.5
            g.add_arch_opening_wall(
                x_face, yc, Z1_BOT, 4.80, 0.65, H1, open_w, spring_h, arch_r,
                "brick_warm", along_y=True, segs=12
            )
            # Outer white marble arch surround & pilasters
            g.add_arch_opening_wall(
                x_face + sgn_out * 0.14, yc, Z1_BOT, 4.80, 0.24, H1, open_w + 0.20, spring_h, arch_r + 0.10,
                "marble_white", along_y=True, segs=12
            )
            # Timber door leaf at center bay; stone balustrade sill + window mullions at side bays
            if is_center:
                g.add_box((x_face - sgn_out * 0.22, yc, Z1_BOT + 1.95), (0.14, open_w - 0.20, 3.80), "timber_dark")
            else:
                g.add_box((x_face + sgn_out * 0.18, yc, Z1_BOT + 0.65), (0.36, open_w + 0.10, 1.30), "marble_carved")
                g.add_box((x_face - sgn_out * 0.12, yc, Z1_BOT + 2.55), (0.10, 0.12, 2.40), "marble_white")
                g.add_box((x_face - sgn_out * 0.12, yc, Z1_BOT + 2.60), (0.10, open_w - 0.10, 0.10), "marble_white")

        # Corner massive rusticated gray-brick / marble quoins at y = ±12.5
        for y_end in (-12.5, 12.5):
            g.add_box((x_face, y_end, Z1_BOT + H1 * 0.5), (0.85, 1.05, H1), "marble_carved")

    # North & South Side Elevations (y = ±13.0): 3 bays along X
    side_xs = [-4.8, 0.0, 4.8]  # shifted by X_C = -0.5 -> [-5.3, -0.5, +4.3]
    for y_face, sgn_out in ((12.68, 1.0), (-12.68, -1.0)):
        for xc in side_xs:
            g.add_arch_opening_wall(
                X_C + xc, y_face, Z1_BOT, 4.80, 0.65, H1, 1.85, 3.00, 0.925,
                "brick_warm", along_y=False, segs=12
            )
            g.add_arch_opening_wall(
                X_C + xc, y_face + sgn_out * 0.14, Z1_BOT, 4.80, 0.24, H1, 2.05, 3.00, 1.025,
                "marble_white", along_y=False, segs=12
            )
            g.add_box((X_C + xc, y_face + sgn_out * 0.18, Z1_BOT + 0.65), (2.0, 0.36, 1.30), "marble_carved")

    # Rhythmic Paired Marble Pilasters between bays on ground floor
    for x_face, sgn_out in ((X_E + 0.10, 1.0), (X_W - 0.10, -1.0)):
        for yp in (-12.0, -7.2, -2.4, 2.4, 7.2, 12.0):
            g.add_box((x_face, yp, Z1_BOT + 0.45), (0.38, 0.62, 0.90), "marble_carved")
            g.add_box((x_face, yp, Z1_BOT + H1 * 0.5), (0.30, 0.46, H1 - 0.4), "marble_white")
            g.add_box((x_face, yp, Z1_TOP - 0.25), (0.42, 0.66, 0.42), "marble_carved")

    # Bold Mid-Story Marble Belt Course / Cornice (z = 6.20 .. 6.75)
    g.add_box((X_C, 0.0, 6.34), (DEPTH + 0.72, WIDTH + 0.72, 0.28), "marble_carved")
    g.add_box((X_C, 0.0, 6.62), (DEPTH + 0.96, WIDTH + 0.96, 0.28), "marble_white")

    # 4C. Upper Reservoir Story ("锡海" Reservoir Level, z = 6.75 .. 11.45, h = 4.70m)
    Z2_BOT = 6.75
    Z2_TOP = 11.45
    H2 = Z2_TOP - Z2_BOT

    # Recessed upper interior enclosure (representing the thick tin-lined reservoir masonry core)
    g.add_box((X_C, 0.0, Z2_BOT + H2 * 0.5), (DEPTH - 0.75, WIDTH - 0.75, H2 - 0.1), "window_glass")

    for x_face, sgn_out in ((X_E - 0.32, 1.0), (X_W + 0.32, -1.0)):
        for i, yc in enumerate(bay_ys):
            is_center = (i == 2)
            open_w = 2.35 if is_center else 1.75
            spring_h = 3.05 if is_center else 2.75
            g.add_arch_opening_wall(
                x_face, yc, Z2_BOT, 4.80, 0.65, H2, open_w, spring_h, open_w * 0.5,
                "brick_gray" if not is_center else "brick_warm", along_y=True, segs=12
            )
            g.add_arch_opening_wall(
                x_face + sgn_out * 0.14, yc, Z2_BOT, 4.80, 0.24, H2, open_w + 0.20, spring_h, open_w * 0.5 + 0.10,
                "marble_white", along_y=True, segs=12
            )
            # Baroque triangular / segmental window pediments & turquoise glazed spandrel plaques
            if not is_center:
                g.add_box((x_face + sgn_out * 0.24, yc, Z2_BOT + 0.45), (0.34, open_w + 0.18, 0.90), "marble_carved")
                g.add_box((x_face + sgn_out * 0.24, yc, Z2_BOT + 3.92), (0.32, open_w + 0.55, 0.28), "marble_carved")
                g.add_box((x_face + sgn_out * 0.18, yc, Z2_BOT + 4.18), (0.14, 1.45, 0.34), "glaze_turquoise")
            else:
                # Center upper portal opening onto the grand East Stair Landing
                g.add_box((x_face - sgn_out * 0.22, yc, Z2_BOT + 1.85), (0.14, open_w - 0.22, 3.60), "timber_dark")
            # Cross window mullions
            g.add_box((x_face - sgn_out * 0.12, yc, Z2_BOT + 2.30), (0.10, 0.10, 2.20), "marble_white")
            g.add_box((x_face - sgn_out * 0.12, yc, Z2_BOT + 2.40), (0.10, open_w - 0.10, 0.10), "marble_white")

        for y_end in (-12.5, 12.5):
            g.add_box((x_face, y_end, Z2_BOT + H2 * 0.5), (0.85, 1.05, H2), "marble_carved")

    # Upper story North & South facades
    for y_face, sgn_out in ((12.68, 1.0), (-12.68, -1.0)):
        for xc in side_xs:
            g.add_arch_opening_wall(
                X_C + xc, y_face, Z2_BOT, 4.80, 0.65, H2, 1.75, 2.75, 0.875,
                "brick_gray", along_y=False, segs=12
            )
            g.add_arch_opening_wall(
                X_C + xc, y_face + sgn_out * 0.14, Z2_BOT, 4.80, 0.24, H2, 1.95, 2.75, 0.975,
                "marble_white", along_y=False, segs=12
            )
            g.add_box((X_C + xc, y_face + sgn_out * 0.24, Z2_BOT + 0.45), (1.95, 0.34, 0.90), "marble_carved")

    # Upper Paired Pilasters & Crown Entablature
    for x_face in (X_E + 0.10, X_W - 0.10):
        for yp in (-12.0, -7.2, -2.4, 2.4, 7.2, 12.0):
            g.add_box((x_face, yp, Z2_BOT + H2 * 0.5), (0.30, 0.46, H2 - 0.3), "marble_white")
            g.add_box((x_face, yp, Z2_TOP - 0.22), (0.42, 0.64, 0.38), "marble_carved")

    # Main Crown Entablature (z = 11.45 .. 12.18)
    g.add_box((X_C, 0.0, 11.62), (DEPTH + 0.85, WIDTH + 0.85, 0.34), "marble_carved")
    g.add_box((X_C, 0.0, 11.98), (DEPTH + 1.25, WIDTH + 1.25, 0.38), "marble_white")

    # East Facade Central Baroque Scrolled Pediment Crest (above center bay, Plate 3 signature!)
    PX = X_E + 0.18
    g.add_box((PX, 0.0, 12.68), (0.95, 5.40, 1.05), "marble_white")
    g.add_box((PX, 0.0, 13.48), (0.85, 3.20, 0.68), "marble_carved")
    g.add_cylinder((PX, 0.0, 13.52), 1.45, 1.45, 0.82, 18, "marble_white", rot_y=math.pi * 0.5)
    g.add_box((PX + 0.46, 0.0, 12.75), (0.14, 2.25, 0.72), "glaze_turquoise")
    g.add_box((PX + 0.50, 0.0, 12.75), (0.14, 1.30, 0.40), "glaze_yellow")
    for sgn in (-1.0, 1.0):
        g.add_cylinder((PX, sgn * 2.55, 12.75), 0.55, 0.55, 0.78, 12, "marble_carved", rot_y=math.pi * 0.5)
        g.add_baroque_urn(PX, sgn * 3.15, 12.18, scale=0.68)
    g.add_baroque_urn(PX, 0.0, 14.32, scale=0.82)

    # Rooftop corner balustrade piers & urns along perimeter cornice
    for x_c in (X_W - 0.15, X_E + 0.15):
        for y_c in (-12.8, -7.2, 7.2, 12.8):
            g.add_baroque_urn(x_c, y_c, 12.17, scale=0.62)

    # 4D. Straight-Eave Sino-Western Glazed Hipped Roof (z = 12.18 .. 15.85)
    # Straight eaves without upturned corners, turquoise roof + green eave border + yellow ridge trim
    Z_RB = 12.18
    ROOF_H = 3.45
    hw_x0, hw_y0 = DEPTH * 0.5 + 0.65, WIDTH * 0.5 + 0.65
    hw_x1, hw_y1 = 0.45, 7.20  # longitudinal N-S ridge
    n_tiers = 6
    for ti in range(n_tiers):
        u0 = ti / n_tiers
        u1 = (ti + 1) / n_tiers
        x0 = hw_x0 * (1.0 - u0) + hw_x1 * u0
        y0 = hw_y0 * (1.0 - u0) + hw_y1 * u0
        x1 = hw_x0 * (1.0 - u1) + hw_x1 * u1
        y1 = hw_y0 * (1.0 - u1) + hw_y1 * u1
        z0 = Z_RB + ROOF_H * (u0 ** 1.05)
        z1 = Z_RB + ROOF_H * (u1 ** 1.05)
        mk = "glaze_green" if ti == 0 else "glaze_turquoise"
        # 4 roof faces around X_C
        quads = [
            [(X_C + x0, -y0, z0), (X_C + x0, y0, z0), (X_C + x1, y1, z1), (X_C + x1, -y1, z1)],
            [(X_C - x0, y0, z0), (X_C - x0, -y0, z0), (X_C - x1, -y1, z1), (X_C - x1, y1, z1)],
            [(X_C - x0, -y0, z0), (X_C + x0, -y0, z0), (X_C + x1, -y1, z1), (X_C - x1, -y1, z1)],
            [(X_C + x0, y0, z0), (X_C - x0, y0, z0), (X_C - x1, y1, z1), (X_C + x1, y1, z1)],
        ]
        for q in quads:
            qt = [(px, py, pz + 0.16) for (px, py, pz) in q]
            g.add_quad_prism(q, qt, mk)

    # Raised Imperial Yellow Main Ridge & 4 Hip Ridges
    g.add_box((X_C, 0.0, Z_RB + ROOF_H + 0.22), (0.62, hw_y1 * 2.0 + 0.4, 0.36), "glaze_yellow")
    for sy in (-1.0, 1.0):
        g.add_cylinder((X_C, sy * hw_y1, Z_RB + ROOF_H + 0.50), 0.34, 0.14, 0.48, 8, "gold_finial")
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            p0 = Vector((X_C + sx * hw_x0, sy * hw_y0, Z_RB + 0.16))
            p1 = Vector((X_C + sx * hw_x1, sy * hw_y1, Z_RB + ROOF_H + 0.16))
            dv = p1 - p0
            perp = Vector((-dv.y, dv.x, 0.0)).normalized() * 0.16
            up_v = Vector((0.0, 0.0, 0.22))
            g.add_quad_prism(
                [p0 - perp, p0 + perp, p1 + perp, p1 - perp],
                [p0 - perp + up_v, p0 + perp + up_v, p1 + perp + up_v, p1 - perp + up_v],
                "glaze_yellow",
            )

    # 4E. Grand East-Facing Twin-Flight Baroque Staircase & Upper Terrace (Plate 3 centerpiece!)
    # Upper terrace deck projecting East from X_E = 7.2 to X_T = 11.4, Y in [-4.0, +4.0], Z = 6.20..6.75
    XT_E = 11.4
    g.add_box((0.5 * (X_E + XT_E), 0.0, 6.45), (XT_E - X_E, 8.0, 0.55), "marble_white")
    # Supporting marble piers & open central ground-floor portal arch beneath terrace
    for sy in (-3.45, 3.45):
        g.add_box((XT_E - 0.55, sy, 3.10), (1.10, 1.10, 6.20), "marble_carved")
    g.add_arch_opening_wall(
        XT_E - 0.55, 0.0, 0.0, 5.80, 1.10, 6.20, 3.20, 3.60, 1.60, "marble_white", along_y=True, segs=12
    )
    # Terrace balustrade
    g.add_balustrade_run((XT_E - 0.2, -3.8), (XT_E - 0.2, 3.8), 6.72, height=1.00, post_step=1.9)
    for sy in (-3.8, 3.8):
        g.add_baroque_urn(XT_E - 0.2, sy, 7.88, scale=0.62)

    # Symmetrical North & South Stepped Stone Stair Flights descending from terrace (y = ±3.8, x = 9.3)
    # outward & forward down to forecourt landings at y = ±10.4, x = 13.6
    for sgn in (-1.0, 1.0):
        # Upper landing pier at y = ±4.8
        n_steps = 20
        x_start, y_start, z_start = 9.3, sgn * 4.0, 6.65
        x_end, y_end, z_end = 13.8, sgn * 11.6, 0.15
        for st in range(n_steps):
            t = st / n_steps
            sx = x_start + (x_end - x_start) * t
            sy = y_start + (y_end - y_start) * t
            sz = z_start + (z_end - z_start) * t
            # Step tread + solid masonry under-support
            g.add_box((sx, sy, sz * 0.5), (2.4, 0.62, sz), "marble_carved")
            g.add_box((sx, sy, sz + 0.06), (2.55, 0.66, 0.14), "marble_white")
        # Sloped marble stair balustrades on inner & outer stringers
        for dx_str in (-1.22, 1.22):
            p_top = Vector((x_start + dx_str, y_start, z_start + 0.15))
            p_bot = Vector((x_end + dx_str, y_end, z_end + 0.15))
            dv = p_bot - p_top
            n_posts = 6
            for k in range(n_posts + 1):
                pk = p_top.lerp(p_bot, k / n_posts)
                g.add_box((pk.x, pk.y, pk.z + 0.55), (0.36, 0.36, 1.10), "marble_carved")
                if k in (0, n_posts):
                    g.add_baroque_urn(pk.x, pk.y, pk.z + 1.10, scale=0.58)
            # Sloped handrail segment
            mid_r = (p_top + p_bot) * 0.5 + Vector((0.0, 0.0, 0.95))
            len_r = dv.length
            ang_xy = math.atan2(dv.y, dv.x)
            pitch = math.atan2(dv.z, math.hypot(dv.x, dv.y))
            m_rail = (
                Matrix.Translation(mid_r)
                @ Matrix.Rotation(ang_xy, 4, "Z")
                @ Matrix.Rotation(-pitch, 4, "Y")
                @ Matrix.Diagonal((len_r, 0.28, 0.16, 1.0))
            )
            res = bmesh.ops.create_cube(g.bm, size=1.0, matrix=m_rail)
            mi_w = g._get_mat_index("marble_white")
            verts = set(res["verts"])
            for f in g.bm.faces:
                if all(v in verts for v in f.verts):
                    f.material_index = mi_w

    return g.finalize()


# ---------------------------------------------------------------------------
# 5. Early-Summer Baroque Landscape: Clipped Hedges, Topiary, Pines & Rocks
# ---------------------------------------------------------------------------
def build_landscape(mats):
    g = MeshGroup("Xushuilou_Landscape_Early_Summer", mats)

    # Formal Clipped Baroque Cypress Hedges framing the East Forecourt
    for y_h in (-9.0, 9.0):
        g.add_box((20.8, y_h, 0.85), (7.2, 1.45, 1.70), "hedge_green")
        g.add_box((20.8, y_h, 1.78), (6.8, 1.15, 0.24), "hedge_green")
    for y_h in (-16.6, 16.6):
        g.add_box((22.5, y_h, 0.95), (12.0, 1.55, 1.90), "hedge_green")

    # Conical Baroque topiary cypresses flanking central avenue & forecourt corners
    topiary_spots = [
        (16.8, -5.6), (16.8, 5.6),
        (26.0, -5.8), (26.0, 5.8),
        (31.5, -5.6), (31.5, 5.6),
        (14.5, -14.2), (14.5, 14.2),
    ]
    for tx, ty in topiary_spots:
        g.add_cylinder((tx, ty, 0.25), 0.16, 0.14, 0.50, 8, "bark_brown")
        g.add_cylinder((tx, ty, 2.05), 0.92, 0.12, 3.30, 10, "hedge_green")

    def add_pine(x, y, z0, h=8.8, scale=1.0):
        g.add_cylinder((x, y, z0 + h * 0.34), 0.26 * scale, 0.16 * scale, h * 0.68, 8, "bark_brown")
        tiers = [
            (0.0, 0.0, h * 0.62, 2.35 * scale, 0.82 * scale),
            (0.65 * scale, 0.35 * scale, h * 0.78, 1.95 * scale, 0.72 * scale),
            (-0.55 * scale, -0.40 * scale, h * 0.86, 1.75 * scale, 0.68 * scale),
            (0.05 * scale, 0.05 * scale, h * 0.98, 1.45 * scale, 0.60 * scale),
        ]
        for dx, dy, dz, r, rz in tiers:
            g.add_icosphere((x + dx, y + dy, z0 + dz), r, 1, "pine_needle", (1.0, 1.0, rz / r))

    def add_summer_tree(x, y, z0, h=8.0, scale=1.0):
        g.add_cylinder((x, y, z0 + h * 0.30), 0.24 * scale, 0.14 * scale, h * 0.60, 8, "bark_brown")
        g.add_icosphere((x, y, z0 + h * 0.74), 2.55 * scale, 1, "deciduous_summer", (1.08, 1.02, 0.86))
        g.add_icosphere((x + 0.9 * scale, y - 0.5 * scale, z0 + h * 0.66), 1.65 * scale, 1, "deciduous_summer", (1.0, 1.0, 0.88))

    # Pines & summer trees strictly outside the East-Southeast camera sightline!
    pine_coords = [
        (-16.0, 20.0, 0.0, 9.6, 1.12),
        (-2.0, 21.5, 0.0, 9.2, 1.08),
        (12.0, 21.0, 0.0, 9.0, 1.06),
        (26.0, 21.5, 0.0, 8.8, 1.04),
        (-16.5, -20.5, 0.0, 9.4, 1.10),
        (-2.5, -21.5, 0.0, 8.8, 1.04),
        (-29.5, 16.0, 0.0, 9.8, 1.15),
        (-29.5, -14.0, 0.0, 9.2, 1.08),
        (-29.5, 2.0, 0.0, 10.2, 1.18),
        (16.0, 31.0, 0.0, 9.4, 1.10),
        (-12.0, 31.0, 0.0, 9.6, 1.12),
        (-14.0, -31.0, 0.0, 8.8, 1.02),
    ]
    for x, y, z0, h, s in pine_coords:
        add_pine(x, y, z0, h, s)

    summer_coords = [
        (-28.0, 27.0, 0.0, 8.4, 1.05),
        (4.0, 30.5, 0.0, 8.2, 1.04),
        (29.0, 30.0, 0.0, 8.0, 1.00),
        (37.5, 18.5, 0.0, 7.8, 0.98),
        (37.5, -18.5, 0.0, 7.6, 0.96),
        (4.0, -30.5, 0.0, 7.8, 0.98),
        (-28.5, -27.5, 0.0, 8.0, 1.02),
    ]
    for x, y, z0, h, s in summer_coords:
        add_summer_tree(x, y, z0, h, s)

    # Taihu ornamental rocks inside enclosure corners
    for rx, ry in ((-18.5, 19.0), (-18.5, -19.0), (29.5, 19.5), (29.5, -19.5)):
        g.add_icosphere((rx, ry, 0.60), 1.45, 1, "rock_taihu", (1.2, 0.9, 0.85))
        g.add_icosphere((rx + 1.0, ry - 0.5, 0.42), 0.95, 1, "rock_taihu", (1.1, 0.9, 0.75))

    return g.finalize()


# ---------------------------------------------------------------------------
# 6. Hero Backdrop (Removed BEFORE GLB Export, Kept ONLY for Hero Render)
# ---------------------------------------------------------------------------
def build_hero_backdrop(mats):
    g = MeshGroup("Hero_Distant_Backdrop", mats)
    g.add_box((-40.0, 40.0, -1.95), (900.0, 900.0, 0.20), "distant_ground")
    # Western Hills visible to the West-Northwest behind Changchun Garden's west wall
    hills = [
        (-360.0, 180.0, -6.0, 210.0, 95.0, 36.0, 0.45),
        (-260.0, 360.0, -6.0, 240.0, 105.0, 42.0, 0.20),
        (-420.0, -40.0, -6.0, 180.0, 85.0, 28.0, -0.30),
    ]
    for hx, hy, hz, rx, ry, rz, rot in hills:
        m = (
            Matrix.Translation(Vector((hx, hy, hz)))
            @ Matrix.Rotation(rot, 4, "Z")
            @ Matrix.Diagonal((rx, ry, rz, 1.0))
        )
        res = bmesh.ops.create_icosphere(g.bm, subdivisions=3, radius=1.0, matrix=m)
        mi = g._get_mat_index("distant_hills")
        verts = set(res["verts"])
        for f in g.bm.faces:
            if all(v in verts for v in f.verts):
                f.material_index = mi
    return g.finalize()


# ---------------------------------------------------------------------------
# 7. Cameras, Lighting, Export & Multi-View Rendering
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
    world = bpy.data.worlds.new("EarlySummer_Sky")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_disc = True
    sky.sun_elevation = math.radians(19.0)
    # Sun from East-Southeast illuminating the main East facade & twin stairs crisply
    sky.sun_rotation = math.radians(-58.0)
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
    sun_obj.rotation_euler = (math.radians(48.0), math.radians(15.0), math.radians(55.0))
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
    direction = Vector(target) - Vector(loc)
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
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

    build_plinth_and_courtyard(mats)
    build_water_tower(mats)
    build_landscape(mats)

    export_glb()

    backdrop = build_hero_backdrop(mats)
    setup_cycles(samples=44)
    setup_hero_world()

    scene = bpy.context.scene
    scene.render.resolution_x = 2940
    scene.render.resolution_y = 1912
    scene.render.resolution_percentage = 100

    # East-Southeast 3/4 aerial camera framing the grand East facade, twin stairs & basin forecourt
    cam_hero = add_camera("Cam_Hero", (52.0, -40.0, 23.0), (2.0, 0.0, 5.2), lens=36.0)
    scene.camera = cam_hero
    tmp_hero = RENDERS_DIR / "_tmp_hero.png"
    scene.render.filepath = str(tmp_hero)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_hero, RENDERS_DIR / "xushuilou-hero.webp", quality=90)

    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))

    bpy.data.objects.remove(backdrop, do_unlink=True)
    setup_studio_world()
    setup_cycles(samples=32)
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1200

    # 1) Front view (from East looking West squarely at East facade - Plate 3)
    cam_front = add_camera("Cam_Front", (110.0, 0.0, 7.5), (0.0, 0.0, 6.8), ortho_scale=88.0)
    scene.camera = cam_front
    tmp_front = RENDERS_DIR / "_tmp_front.png"
    scene.render.filepath = str(tmp_front)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_front, RENDERS_DIR / "xushuilou-front.webp", quality=88, bg_hex=(242, 239, 233))

    # 2) Side view (from South looking North)
    cam_side = add_camera("Cam_Side", (3.0, -110.0, 7.5), (3.0, 0.0, 6.8), ortho_scale=92.0)
    scene.camera = cam_side
    tmp_side = RENDERS_DIR / "_tmp_side.png"
    scene.render.filepath = str(tmp_side)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_side, RENDERS_DIR / "xushuilou-side.webp", quality=88, bg_hex=(242, 239, 233))

    # 3) Oblique studio 3/4 maquette view
    cam_obl = add_camera("Cam_Oblique", (64.0, -56.0, 50.0), (2.0, 0.0, 3.8), ortho_scale=102.0)
    scene.camera = cam_obl
    tmp_obl = RENDERS_DIR / "_tmp_oblique.png"
    scene.render.filepath = str(tmp_obl)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_obl, RENDERS_DIR / "xushuilou-oblique.webp", quality=88, bg_hex=(242, 239, 233))

    print("[DONE] Xushuilou 3D assets rendered successfully!")


if __name__ == "__main__":
    main()
