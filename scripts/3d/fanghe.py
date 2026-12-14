"""
Blender 5.3.1 Full-Environment Parametric Restoration Script
Scene: 长春园 · 方河 (Square River / Fanghe, Xiyanglou)
Historical Basis:
  - 1786 Imperial Copperplate Engravings 《圆明园西洋楼二十景》:
    Plate 19 (线法山东门) & Plate 20 (湖东线法画) shared eastern water-mirror axis
  - Changchun Garden imperial ground plans & northeast rectangular artificial lake site
Outputs (relative to --out-dir or script directory):
  - fanghe.glb (uncompressed core glTF 2.0, metric Y-up, <= 7 MB)
  - renders/fanghe-hero.webp    (2940x1912, early-summer golden sky)
  - renders/fanghe-front.webp   (1920x1200, #F2EFE9 studio ortho - West-to-East axis)
  - renders/fanghe-side.webp    (1920x1200, #F2EFE9 studio ortho - South side)
  - renders/fanghe-oblique.webp (1920x1200, #F2EFE9 studio oblique)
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
    parser = argparse.ArgumentParser(description="Build Fanghe 3D scene")
    parser.add_argument("--out-dir", type=str, default=None, help="Output directory")
    return parser.parse_args(argv)


ARGS = parse_args()
OUT_DIR = Path(ARGS.out_dir).resolve() if ARGS.out_dir else Path(__file__).resolve().parent
OUT_DIR.mkdir(parents=True, exist_ok=True)
RENDERS_DIR = OUT_DIR / "renders"
RENDERS_DIR.mkdir(parents=True, exist_ok=True)
GLB_PATH = OUT_DIR / "fanghe.glb"
BLEND_PATH = OUT_DIR / "长春园方河_全环境_v01.blend"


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
        "bluestone": make_pbr_mat(
            "Bluestone_Revetment", (0.42, 0.44, 0.46), roughness=0.72, noise_scale=4.0, noise_strength=0.18
        ),
        "brick_warm": make_pbr_mat(
            "Brick_Warm_Stucco", (0.64, 0.31, 0.23), roughness=0.72, noise_scale=3.0, noise_strength=0.16
        ),
        "mural_cream": make_pbr_mat(
            "Mural_Euro_Cream", (0.81, 0.74, 0.61), roughness=0.68, noise_scale=4.0, noise_strength=0.14
        ),
        "paving_light": make_pbr_mat(
            "Paving_Light_Stone", (0.67, 0.65, 0.60), roughness=0.68, noise_scale=2.6, noise_strength=0.16
        ),
        "paving_dark": make_pbr_mat(
            "Paving_Dark_Border", (0.42, 0.41, 0.39), roughness=0.72, noise_scale=4.0, noise_strength=0.14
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
        "gold_finial": make_pbr_mat(
            "Gold_Finial", (0.88, 0.69, 0.22), roughness=0.22, metallic=0.88
        ),
        "water_fanghe": make_pbr_mat(
            "Water_Fanghe_Lake", (0.07, 0.25, 0.28), roughness=0.03, specular=0.94, coat_weight=0.92, coat_roughness=0.02
        ),
        "lakebed_dark": make_pbr_mat(
            "Lakebed_Silt", (0.12, 0.16, 0.15), roughness=0.92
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
        "willow_summer": make_pbr_mat(
            "Willow_Canopy_Summer", (0.20, 0.42, 0.15), roughness=0.78, noise_scale=3.5, noise_strength=0.22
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

    def add_box(self, center, size, mat_key, rot_z=0.0):
        mi = self._get_mat_index(mat_key)
        sx, sy, sz = size
        m = (
            Matrix.Translation(Vector(center))
            @ Matrix.Rotation(rot_z, 4, "Z")
            @ Matrix.Diagonal((sx, sy, sz, 1.0))
        )
        res = bmesh.ops.create_cube(self.bm, size=1.0, matrix=m)
        verts = set(res["verts"])
        for f in self.bm.faces:
            if all(v in verts for v in f.verts):
                f.material_index = mi

    def add_cylinder(self, center, r_bot, r_top, height, segs, mat_key, rot_z=0.0, rot_y=0.0):
        mi = self._get_mat_index(mat_key)
        m = Matrix.Translation(Vector(center)) @ Matrix.Rotation(rot_z, 4, "Z") @ Matrix.Rotation(rot_y, 4, "Y")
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
        self.add_box((cx, cy, z_base + 0.14 * s), (0.58 * s, 0.58 * s, 0.28 * s), "marble_carved")
        self.add_cylinder((cx, cy, z_base + 0.40 * s), 0.22 * s, 0.12 * s, 0.24 * s, 10, "marble_white")
        self.add_cylinder((cx, cy, z_base + 0.72 * s), 0.13 * s, 0.30 * s, 0.42 * s, 10, "marble_white")
        self.add_cylinder((cx, cy, z_base + 1.05 * s), 0.30 * s, 0.16 * s, 0.24 * s, 10, "marble_carved")
        self.add_cylinder((cx, cy, z_base + 1.24 * s), 0.16 * s, 0.22 * s, 0.14 * s, 10, "marble_white")
        self.add_icosphere((cx, cy, z_base + 1.42 * s), 0.13 * s, 1, "marble_white", (1.0, 1.0, 1.3))

    def add_balustrade_run(self, p0, p1, z_base, height=0.96, post_step=2.5):
        v0, v1 = Vector((p0[0], p0[1], 0.0)), Vector((p1[0], p1[1], 0.0))
        dv = v1 - v0
        length = dv.length
        if length < 0.2:
            return
        mid = (v0 + v1) * 0.5
        ang = math.atan2(dv.y, dv.x)
        self.add_box((mid.x, mid.y, z_base + 0.10), (length, 0.36, 0.20), "marble_carved", rot_z=ang)
        self.add_box((mid.x, mid.y, z_base + height - 0.08), (length, 0.38, 0.16), "marble_white", rot_z=ang)
        n_bal = max(2, int(round(length / 0.48)))
        for i in range(1, n_bal):
            pt = v0.lerp(v1, i / n_bal)
            self.add_cylinder((pt.x, pt.y, z_base + 0.20 + (height - 0.36) * 0.5), 0.075, 0.09, height - 0.36, 8, "marble_white")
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
# 3. Rectangular Fanghe Basin, Masonry Revetments & Embankment Promenades
# ---------------------------------------------------------------------------
def build_basin_and_embankments(mats):
    g = MeshGroup("Fanghe_Basin_And_Embankments", mats)

    # Bounded museum plinth: 104m (X in [-52, +52]) x 78m (Y in [-39, +39])
    # Rectangular Fanghe Lake: X in [-33.0, +33.0] (66m), Y in [-20.0, +20.0] (40m)
    # Lakebed at z = -1.35, Water surface at z = -0.68 (cleanly below 0.00 stone coping!)
    g.add_box((0.0, 0.0, -1.60), (104.0, 78.0, 0.50), "earth_plinth")
    g.add_box((0.0, 0.0, -1.30), (66.4, 40.4, 0.12), "lakebed_dark")
    g.add_box((0.0, 0.0, -0.68), (66.0, 40.0, 0.08), "water_fanghe")

    # Outer grass & stone embankments surrounding the rectangular lake
    # West bank: X in [-52, -33], East bank: X in [+33, +52]
    # North bank: X in [-33, +33], Y in [+20, +39], South bank: X in [-33, +33], Y in [-39, -20]
    banks = [
        ((-42.5, 0.0), (19.0, 78.0)),
        ((42.5, 0.0), (19.0, 78.0)),
        ((0.0, 29.5), (66.0, 19.0)),
        ((0.0, -29.5), (66.0, 19.0)),
    ]
    for (bx, by), (sx, sy) in banks:
        g.add_box((bx, by, -0.68), (sx, sy, 1.36), "earth_plinth")
        g.add_box((bx, by, -0.02), (sx - 0.3, sy - 0.3, 0.06), "grass_summer")

    # Perimeter museum plinth trim
    g.add_box((0.0, -39.0, -0.92), (104.2, 0.55, 1.88), "paving_dark")
    g.add_box((0.0, 39.0, -0.92), (104.2, 0.55, 1.88), "paving_dark")
    g.add_box((-52.0, 0.0, -0.92), (0.55, 78.2, 1.88), "paving_dark")
    g.add_box((52.0, 0.0, -0.92), (0.55, 78.2, 1.88), "paving_dark")

    # Stepped Bluestone & White-Marble Retaining Walls around all 4 lake edges (X=±33, Y=±20)
    for sx in (-1.0, 1.0):
        g.add_box((sx * 33.15, 0.0, -0.68), (1.10, 40.8, 1.36), "bluestone")
        g.add_box((sx * 33.15, 0.0, 0.12), (1.35, 41.4, 0.24), "marble_white")
    for sy in (-1.0, 1.0):
        g.add_box((0.0, sy * 20.15, -0.68), (66.8, 1.10, 1.36), "bluestone")
        g.add_box((0.0, sy * 20.15, 0.12), (67.4, 1.35, 0.24), "marble_white")

    # Continuous Formal Stone Lakeside Promenade around all 4 banks (non-overlapping corners)
    g.add_box((-35.8, 0.0, 0.05), (5.0, 40.6, 0.10), "paving_light")
    g.add_box((35.8, 0.0, 0.05), (5.0, 40.6, 0.10), "paving_light")
    g.add_box((0.0, 22.8, 0.05), (76.6, 5.0, 0.10), "paving_light")
    g.add_box((0.0, -22.8, 0.05), (76.6, 5.0, 0.10), "paving_light")

    # Rhythmic Marble Balustrades along embankments (with openings for landings & viewing terraces)
    # West bank (open center [-7.5, +7.5] for Viewing Terrace)
    g.add_balustrade_run((-33.4, -19.5), (-33.4, -7.8), 0.24, height=0.92, post_step=2.8)
    g.add_balustrade_run((-33.4, 7.8), (-33.4, 19.5), 0.24, height=0.92, post_step=2.8)
    # East bank (open center [-7.5, +7.5] for East Perspective Quay)
    g.add_balustrade_run((33.4, -19.5), (33.4, -7.8), 0.24, height=0.92, post_step=2.8)
    g.add_balustrade_run((33.4, 7.8), (33.4, 19.5), 0.24, height=0.92, post_step=2.8)
    # North & South banks (open center [-4.5, +4.5] for stone water-landing steps)
    for sy in (-1.0, 1.0):
        g.add_balustrade_run((-32.6, sy * 20.4), (-4.6, sy * 20.4), 0.24, height=0.92, post_step=3.5)
        g.add_balustrade_run((4.6, sy * 20.4), (32.6, sy * 20.4), 0.24, height=0.92, post_step=3.5)

    # Corner carved marble finial urns
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            g.add_box((sx * 33.4, sy * 20.4, 0.72), (0.85, 0.85, 1.25), "marble_carved")
            g.add_baroque_urn(sx * 33.4, sy * 20.4, 1.34, scale=0.72)

    # North & South Symmetrical Curved/Stepped Stone Water-Landing Piers (水码头, x=0, y=±20.4)
    for sy in (-1.0, 1.0):
        g.add_box((0.0, sy * 19.6, -0.35), (8.8, 2.2, 0.90), "marble_carved")
        for st in range(4):
            z_st = 0.08 - st * 0.20
            g.add_box((0.0, sy * (19.6 - st * 0.45), z_st), (7.2, 0.50, 0.20), "marble_white")
        for sx in (-4.4, 4.4):
            g.add_baroque_urn(sx, sy * 20.4, 1.32, scale=0.66)

    # Outer Changchun Garden Red-Ochre Enclosure Walls along North (y=+33.5) & South (y=-33.5)
    for sy in (-1.0, 1.0):
        wy = sy * 33.5
        g.add_box((0.0, wy, 0.28), (94.0, 0.80, 0.56), "marble_carved")
        g.add_box((0.0, wy, 1.48), (94.0, 0.62, 1.88), "brick_warm")
        g.add_box((0.0, wy, 2.52), (94.0, 0.76, 0.22), "marble_white")
        g.add_box((0.0, wy, 2.74), (94.0, 0.86, 0.22), "glaze_green")
        g.add_box((0.0, wy, 2.90), (94.0, 0.26, 0.12), "glaze_yellow")
        for kx in range(-45, 46, 6):
            g.add_box((float(kx), wy, 1.44), (0.48, 0.84, 2.56), "marble_white")

    return g.finalize()


# ---------------------------------------------------------------------------
# 4. West Viewing Terrace, Hydraulic Sluice Culverts & East Quay Transition
# ---------------------------------------------------------------------------
def build_architectural_features(mats):
    g = MeshGroup("Fanghe_Terraces_Sluices_And_Quays", mats)

    # 4A. West Bank Imperial Viewing Terrace (观画月台, X in [-38.5, -31.0], Y in [-7.6, +7.6])
    g.add_box((-34.5, 0.0, -0.18), (7.6, 15.2, 0.92), "marble_carved")
    g.add_box((-34.5, 0.0, 0.34), (8.0, 15.6, 0.24), "marble_white")
    # Stepped water-facing edge & projecting viewing balustrade (non-overlapping post intervals)
    g.add_balustrade_run((-30.8, -7.4), (-30.8, -2.9), 0.46, height=0.92, post_step=2.25)
    g.add_balustrade_run((-30.8, 2.9), (-30.8, 7.4), 0.46, height=0.92, post_step=2.25)
    # Low central viewing rail opening so emperor's sightline across Fanghe to Xianfahua is clear
    g.add_balustrade_run((-30.8, -2.35), (-30.8, 2.35), 0.46, height=0.72, post_step=2.35)
    for sy in (-7.4, 7.4):
        g.add_baroque_urn(-30.8, sy, 1.54, scale=0.74)

    # Ceremonial West Approach Plaza & Baroque Gate Piers (linking from Xianfashan East Gate)
    g.add_box((-44.5, 0.0, 0.08), (13.0, 18.0, 0.14), "paving_light")
    g.add_box((-44.5, 0.0, 0.12), (13.0, 6.2, 0.14), "paving_light")
    for sy in (-3.25, 3.25):
        g.add_box((-44.5, sy, 0.14), (13.0, 0.35, 0.12), "paving_dark")

    # Twin Carved White-Marble Baroque Approach Piers flanking West Viewing Terrace (x = -41.5)
    for sy in (-5.6, 5.6):
        g.add_box((-41.5, sy, 1.85), (1.35, 1.35, 3.70), "marble_carved")
        g.add_box((-41.5, sy, 3.85), (1.55, 1.55, 0.34), "marble_white")
        g.add_box((-41.5, sy, 2.15), (1.42, 0.72, 1.65), "glaze_turquoise")
        g.add_baroque_urn(-41.5, sy, 4.02, scale=0.86)

    # 4B. East Bank Perspective Quay & Gateway Lead-in to Xianfahua (x in [+31.5, +46.0])
    g.add_box((34.2, 0.0, -0.18), (6.4, 15.2, 0.92), "marble_carved")
    g.add_box((34.2, 0.0, 0.34), (6.8, 15.6, 0.24), "marble_white")
    g.add_balustrade_run((31.1, -7.4), (31.1, -3.2), 0.46, height=0.92, post_step=2.1)
    g.add_balustrade_run((31.1, 3.2), (31.1, 7.4), 0.46, height=0.92, post_step=2.1)
    for sy in (-7.4, -3.2, 3.2, 7.4):
        g.add_baroque_urn(31.1, sy, 1.54, scale=0.68)

    # Twin Sino-Western Baroque Corner Pavilions / Observation Kiosks on East Quay (x=40.5, y=±12.5)
    for sy in (-12.5, 12.5):
        kx, ky = 40.5, sy
        g.add_box((kx, ky, 0.24), (5.2, 5.2, 0.48), "marble_carved")
        for dx in (-1.95, 1.95):
            for dy in (-1.95, 1.95):
                g.add_box((kx + dx, ky + dy, 0.78), (0.56, 0.56, 0.60), "marble_carved")
                g.add_cylinder((kx + dx, ky + dy, 2.55), 0.22, 0.19, 2.95, 10, "marble_white")
                g.add_box((kx + dx, ky + dy, 4.16), (0.54, 0.54, 0.30), "marble_carved")
        g.add_box((kx, ky, 4.50), (5.0, 5.0, 0.42), "marble_white")
        # Concave 4-slope glazed turquoise & yellow pavilion roof
        g.add_quad_prism(
            [(kx - 2.9, ky - 2.9, 4.72), (kx + 2.9, ky - 2.9, 4.72), (kx + 2.9, ky + 2.9, 4.72), (kx - 2.9, ky + 2.9, 4.72)],
            [(kx - 1.4, ky - 1.4, 5.85), (kx + 1.4, ky - 1.4, 5.85), (kx + 1.4, ky + 1.4, 5.85), (kx - 1.4, ky + 1.4, 5.85)],
            "glaze_green",
        )
        g.add_quad_prism(
            [(kx - 1.4, ky - 1.4, 5.85), (kx + 1.4, ky - 1.4, 5.85), (kx + 1.4, ky + 1.4, 5.85), (kx - 1.4, ky + 1.4, 5.85)],
            [(kx - 0.18, ky - 0.18, 6.75), (kx + 0.18, ky - 0.18, 6.75), (kx + 0.18, ky + 0.18, 6.75), (kx - 0.18, ky + 0.18, 6.75)],
            "glaze_turquoise",
        )
        g.add_cylinder((kx, ky, 7.05), 0.24, 0.06, 0.56, 8, "gold_finial")

    # Lead-in First Pair of East-Bank Perspective Screen Piers (linking cleanly to Xianfahua at x=45.5)
    for sy in (-7.2, 7.2):
        g.add_box((45.5, sy, 0.35), (1.3, 4.6, 0.70), "marble_carved")
        g.add_box((45.5, sy, 3.20), (0.92, 4.2, 5.00), "mural_cream")
        g.add_box((45.5, sy, 5.85), (1.25, 4.5, 0.34), "marble_white")
        g.add_box((45.5, sy, 6.14), (0.65, 4.3, 0.24), "glaze_green")
        g.add_baroque_urn(45.5, sy - sy * 0.28, 6.02, scale=0.62)

    # 4C. Twin Carved Bluestone Arched Hydraulic Sluice / Canal Culverts (水闸涵洞)
    # Inlet on West-Northwest bank (x = -33.2, y = +13.5) and Outlet on South bank (x = -16.0, y = -20.2)
    # West inlet arch
    g.add_arch_opening_wall(
        -33.2, 13.5, -1.25, 5.4, 1.30, 2.35, 2.50, 1.05, 1.25, "bluestone", along_y=True, segs=12
    )
    g.add_box((-33.2, 13.5, 1.20), (1.60, 5.80, 0.24), "marble_white")
    # South canal outlet arch + connecting stone-lined canal strip
    g.add_arch_opening_wall(
        -16.0, -20.2, -1.25, 5.4, 1.30, 2.35, 2.50, 1.05, 1.25, "bluestone", along_y=False, segs=12
    )
    g.add_box((-16.0, -20.2, 1.20), (5.80, 1.60, 0.24), "marble_white")
    g.add_box((-16.0, -26.8, -0.68), (2.45, 12.2, 0.08), "water_fanghe")
    for sx in (-17.4, -14.6):
        g.add_box((sx, -26.8, -0.15), (0.55, 12.2, 1.05), "bluestone")

    return g.finalize()


# ---------------------------------------------------------------------------
# 5. Early-Summer Landscape: Clipped Hedges, Weeping Willows & Imperial Pines
# ---------------------------------------------------------------------------
def build_landscape(mats):
    g = MeshGroup("Fanghe_Landscape_Early_Summer", mats)

    # Formal clipped Baroque cypress hedges flanking West & East terraces
    for sx in (-1.0, 1.0):
        for sy in (-10.5, 10.5):
            g.add_box((sx * 43.0, sy, 0.78), (6.5, 1.45, 1.56), "hedge_green")

    def add_pine(x, y, z0, h=9.0, scale=1.0):
        g.add_cylinder((x, y, z0 + h * 0.34), 0.26 * scale, 0.16 * scale, h * 0.68, 8, "bark_brown")
        tiers = [
            (0.0, 0.0, h * 0.62, 2.35 * scale, 0.82 * scale),
            (0.65 * scale, 0.35 * scale, h * 0.78, 1.95 * scale, 0.72 * scale),
            (-0.55 * scale, -0.40 * scale, h * 0.86, 1.75 * scale, 0.68 * scale),
            (0.05 * scale, 0.05 * scale, h * 0.98, 1.45 * scale, 0.60 * scale),
        ]
        for dx, dy, dz, r, rz in tiers:
            g.add_icosphere((x + dx, y + dy, z0 + dz), r, 1, "pine_needle", (1.0, 1.0, rz / r))

    def add_willow(x, y, z0, h=7.4, scale=1.0):
        g.add_cylinder((x, y, z0 + h * 0.28), 0.24 * scale, 0.14 * scale, h * 0.56, 8, "bark_brown")
        # Drooping layered willow crown
        for dx, dy, dz, r in (
            (0.0, 0.0, h * 0.68, 2.45 * scale),
            (1.1 * scale, 0.6 * scale, h * 0.54, 1.65 * scale),
            (-1.0 * scale, -0.7 * scale, h * 0.56, 1.70 * scale),
            (0.2 * scale, -1.0 * scale, h * 0.50, 1.55 * scale),
        ):
            g.add_icosphere((x + dx, y + dy, z0 + dz), r, 1, "willow_summer", (0.95, 0.95, 1.25))

    # North & outer bank trees framing the mirror lake cleanly without blocking WSW hero view
    pine_coords = [
        (-46.0, 26.0, 0.0, 9.4, 1.12),
        (-28.0, 28.5, 0.0, 9.0, 1.06),
        (-8.0, 29.0, 0.0, 9.6, 1.14),
        (14.0, 28.5, 0.0, 9.2, 1.08),
        (34.0, 28.0, 0.0, 9.4, 1.10),
        (48.5, 22.0, 0.0, 9.0, 1.06),
        (48.5, -20.0, 0.0, 8.8, 1.04),
        (26.0, -29.0, 0.0, 8.6, 1.02),
        (4.0, -29.5, 0.0, 8.4, 1.00),
    ]
    for x, y, z0, h, s in pine_coords:
        add_pine(x, y, z0, h, s)

    willow_coords = [
        (-19.0, 27.5, 0.0, 7.6, 1.05),
        (3.5, 27.5, 0.0, 7.8, 1.08),
        (23.5, 27.5, 0.0, 7.4, 1.02),
        (-47.5, 22.0, 0.0, 7.2, 0.96),
        (15.0, -28.0, 0.0, 7.4, 1.00),
        (36.0, -27.5, 0.0, 7.6, 1.02),
    ]
    for x, y, z0, h, s in willow_coords:
        add_willow(x, y, z0, h, s)

    for rx, ry in ((-38.0, 24.5), (38.0, 24.5), (38.0, -24.5)):
        g.add_icosphere((rx, ry, 0.55), 1.45, 1, "rock_taihu", (1.2, 0.9, 0.85))

    return g.finalize()


# ---------------------------------------------------------------------------
# 6. Hero Backdrop (Removed BEFORE GLB Export, Kept ONLY for Hero Render)
# ---------------------------------------------------------------------------
def build_hero_backdrop(mats):
    g = MeshGroup("Hero_Distant_Backdrop", mats)
    g.add_box((60.0, 40.0, -1.95), (900.0, 900.0, 0.20), "distant_ground")
    hills = [
        (360.0, 200.0, -6.0, 210.0, 95.0, 34.0, 0.55),
        (240.0, 360.0, -6.0, 240.0, 105.0, 40.0, 0.30),
        (430.0, -40.0, -6.0, 180.0, 85.0, 26.0, -0.25),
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
    sky.sun_elevation = math.radians(18.0)
    sky.sun_rotation = math.radians(122.0)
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

    build_basin_and_embankments(mats)
    build_architectural_features(mats)
    build_landscape(mats)

    export_glb()

    backdrop = build_hero_backdrop(mats)
    setup_cycles(samples=44)
    setup_hero_world()

    scene = bpy.context.scene
    scene.render.resolution_x = 2940
    scene.render.resolution_y = 1912
    scene.render.resolution_percentage = 100

    # West-Southwest high 3/4 aerial framing the entire rectangular mirror lake & banks
    cam_hero = add_camera("Cam_Hero", (-68.0, -48.0, 29.0), (2.0, 0.0, 1.8), lens=35.0)
    scene.camera = cam_hero
    tmp_hero = RENDERS_DIR / "_tmp_hero.png"
    scene.render.filepath = str(tmp_hero)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_hero, RENDERS_DIR / "fanghe-hero.webp", quality=90)

    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))

    bpy.data.objects.remove(backdrop, do_unlink=True)
    setup_studio_world()
    setup_cycles(samples=32)
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1200

    # 1) Front view (from West looking East along the Fanghe-Xianfahua optical axis)
    cam_front = add_camera("Cam_Front", (-125.0, 0.0, 12.0), (0.0, 0.0, 2.5), ortho_scale=94.0)
    scene.camera = cam_front
    tmp_front = RENDERS_DIR / "_tmp_front.png"
    scene.render.filepath = str(tmp_front)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_front, RENDERS_DIR / "fanghe-front.webp", quality=88, bg_hex=(242, 239, 233))

    # 2) Side view (from South looking North across the rectangular lake)
    cam_side = add_camera("Cam_Side", (0.0, -125.0, 12.0), (0.0, 0.0, 2.5), ortho_scale=118.0)
    scene.camera = cam_side
    tmp_side = RENDERS_DIR / "_tmp_side.png"
    scene.render.filepath = str(tmp_side)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_side, RENDERS_DIR / "fanghe-side.webp", quality=88, bg_hex=(242, 239, 233))

    # 3) Oblique studio 3/4 maquette view
    cam_obl = add_camera("Cam_Oblique", (-82.0, -70.0, 62.0), (0.0, 0.0, 1.5), ortho_scale=128.0)
    scene.camera = cam_obl
    tmp_obl = RENDERS_DIR / "_tmp_oblique.png"
    scene.render.filepath = str(tmp_obl)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_obl, RENDERS_DIR / "fanghe-oblique.webp", quality=88, bg_hex=(242, 239, 233))

    print("[DONE] Fanghe 3D assets rendered successfully!")


if __name__ == "__main__":
    main()
