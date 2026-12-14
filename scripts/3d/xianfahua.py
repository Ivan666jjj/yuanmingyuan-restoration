"""
Blender 5.3.1 Full-Environment Parametric Restoration Script
Scene: 长春园 · 线法画 (Perspective Walls / Xianfahua, Xiyanglou)
Historical Basis:
  - 1786 Imperial Copperplate Engravings 《圆明园西洋楼二十景》:
    Plate 20 (湖东线法画 / Perspective Paintings East of the Lake)
  - Yangshi Lei & archival records of the 7-tier converging perspective screen walls
    on the eastern bank of Fanghe (increasing spacing eastward, rear 25.6 m closing wall)
Outputs (relative to --out-dir or script directory):
  - xianfahua.glb (uncompressed core glTF 2.0, metric Y-up, <= 7 MB)
  - renders/xianfahua-hero.webp    (2940x1912, early-summer golden sky)
  - renders/xianfahua-front.webp   (1920x1200, #F2EFE9 studio ortho - West axial view)
  - renders/xianfahua-side.webp    (1920x1200, #F2EFE9 studio ortho - South side)
  - renders/xianfahua-oblique.webp (1920x1200, #F2EFE9 studio oblique)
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
    parser = argparse.ArgumentParser(description="Build Xianfahua 3D scene")
    parser.add_argument("--out-dir", type=str, default=None, help="Output directory")
    return parser.parse_args(argv)


ARGS = parse_args()
OUT_DIR = Path(ARGS.out_dir).resolve() if ARGS.out_dir else Path(__file__).resolve().parent
OUT_DIR.mkdir(parents=True, exist_ok=True)
RENDERS_DIR = OUT_DIR / "renders"
RENDERS_DIR.mkdir(parents=True, exist_ok=True)
GLB_PATH = OUT_DIR / "xianfahua.glb"
BLEND_PATH = OUT_DIR / "长春园线法画_全环境_v01.blend"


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
            "Brick_Gray", (0.44, 0.44, 0.42), roughness=0.78, noise_scale=5.0, noise_strength=0.20
        ),
        "brick_warm": make_pbr_mat(
            "Brick_Warm_Stucco", (0.64, 0.31, 0.23), roughness=0.72, noise_scale=3.0, noise_strength=0.16
        ),
        "mural_cream": make_pbr_mat(
            "Mural_Euro_Cream", (0.82, 0.75, 0.62), roughness=0.68, noise_scale=4.0, noise_strength=0.14
        ),
        "mural_ochre": make_pbr_mat(
            "Mural_Euro_Ochre", (0.75, 0.56, 0.34), roughness=0.68, noise_scale=4.0, noise_strength=0.14
        ),
        "mural_terracotta": make_pbr_mat(
            "Mural_Euro_Roof_Red", (0.58, 0.26, 0.19), roughness=0.72, noise_scale=4.0, noise_strength=0.14
        ),
        "mural_sky_blue": make_pbr_mat(
            "Mural_Vista_Sky", (0.48, 0.63, 0.74), roughness=0.70, noise_scale=2.0, noise_strength=0.10
        ),
        "mural_hill_blue": make_pbr_mat(
            "Mural_Vista_Hill", (0.28, 0.41, 0.46), roughness=0.75, noise_scale=3.0, noise_strength=0.12
        ),
        "window_dark": make_pbr_mat(
            "Mural_Window_Recess", (0.14, 0.17, 0.21), roughness=0.35, specular=0.65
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
        "water_fanghe": make_pbr_mat(
            "Water_Fanghe_Mirror", (0.08, 0.25, 0.28), roughness=0.04, specular=0.92, coat_weight=0.90, coat_roughness=0.02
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

    def add_local_box(self, origin, rot_z, lu, lv, lz, sx, sy, sz, mat_key):
        """Place box in a rotated local frame (lu along local X, lv along local Y)."""
        ca, sa = math.cos(rot_z), math.sin(rot_z)
        wx = origin[0] + lu * ca - lv * sa
        wy = origin[1] + lu * sa + lv * ca
        wz = origin[2] + lz
        self.add_box((wx, wy, wz), (sx, sy, sz), mat_key, rot_z=rot_z)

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

    def add_baroque_urn(self, cx, cy, z_base, scale=1.0):
        s = scale
        self.add_box((cx, cy, z_base + 0.14 * s), (0.58 * s, 0.58 * s, 0.28 * s), "marble_carved")
        self.add_cylinder((cx, cy, z_base + 0.40 * s), 0.22 * s, 0.12 * s, 0.24 * s, 10, "marble_white")
        self.add_cylinder((cx, cy, z_base + 0.72 * s), 0.13 * s, 0.30 * s, 0.42 * s, 10, "marble_white")
        self.add_cylinder((cx, cy, z_base + 1.05 * s), 0.30 * s, 0.16 * s, 0.24 * s, 10, "marble_carved")
        self.add_cylinder((cx, cy, z_base + 1.24 * s), 0.16 * s, 0.22 * s, 0.14 * s, 10, "marble_white")
        self.add_icosphere((cx, cy, z_base + 1.42 * s), 0.13 * s, 1, "marble_white", (1.0, 1.0, 1.3))

    def add_balustrade_run(self, p0, p1, z_base, height=1.00, post_step=2.2):
        v0, v1 = Vector((p0[0], p0[1], 0.0)), Vector((p1[0], p1[1], 0.0))
        dv = v1 - v0
        length = dv.length
        if length < 0.2:
            return
        mid = (v0 + v1) * 0.5
        ang = math.atan2(dv.y, dv.x)
        self.add_box((mid.x, mid.y, z_base + 0.10), (length, 0.36, 0.20), "marble_carved", rot_z=ang)
        self.add_box((mid.x, mid.y, z_base + height - 0.08), (length, 0.38, 0.16), "marble_white", rot_z=ang)
        n_bal = max(2, int(round(length / 0.44)))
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
# 3. Ground Plinth, Fanghe Eastern Shoreline & Tapered Perspective Terrace
# ---------------------------------------------------------------------------
def build_plinth_and_shoreline(mats):
    g = MeshGroup("Xianfahua_Plinth_And_Fanghe_Bank", mats)

    # Bounded diorama plinth: 92m (X in [-46, +46]) x 76m (Y in [-38, +38])
    # Solid lower base
    g.add_box((0.0, 0.0, -1.35), (92.0, 76.0, 0.90), "earth_plinth")
    # Perimeter dressed stone trim
    g.add_box((0.0, -38.0, -0.88), (92.2, 0.55, 1.84), "paving_dark")
    g.add_box((0.0, 38.0, -0.88), (92.2, 0.55, 1.84), "paving_dark")
    g.add_box((-46.0, 0.0, -0.88), (0.55, 76.2, 1.84), "paving_dark")
    g.add_box((46.0, 0.0, -0.88), (0.55, 76.2, 1.84), "paving_dark")

    # West Water Zone (Eastern Bay of Fanghe / 方河东岸水面, X in [-45.7, -21.0], Y in [-37.7, +37.7])
    # Water surface at z = -0.58, cleanly BELOW shoreline stone coping (z = 0.00)!
    g.add_box((-33.4, 0.0, -0.85), (24.8, 75.4, 0.22), "paving_dark")  # submerged lakebed
    g.add_box((-33.4, 0.0, -0.60), (24.6, 75.2, 0.08), "water_fanghe")

    # East Land Bank (X in [-21.0, +45.7], Y in [-37.7, +37.7])
    # earth_plinth top at z=-0.05, grass_summer top at z=+0.02 (no coplanar Z-fighting!)
    g.add_box((12.35, 0.0, -0.50), (66.7, 75.4, 0.90), "earth_plinth")
    g.add_box((12.35, 0.0, -0.01), (66.5, 75.0, 0.06), "grass_summer")

    # Stepped White-Marble Shoreline Revetment along Fanghe East Bank (x = -21.0)
    g.add_box((-21.0, 0.0, -0.45), (1.35, 75.4, 1.05), "marble_carved")
    g.add_box((-20.8, 0.0, 0.14), (1.55, 75.4, 0.24), "marble_white")
    # Waterfront promenade & central viewing quay jutting slightly west to x = -22.8
    g.add_box((-18.5, 0.0, 0.14), (4.6, 48.0, 0.22), "paving_light")
    g.add_box((-22.0, 0.0, -0.42), (2.2, 16.0, 1.00), "marble_carved")
    g.add_box((-22.0, 0.0, 0.18), (2.5, 16.4, 0.26), "marble_white")
    # Shoreline marble balustrades flanking the central open perspective sightline
    g.add_balustrade_run((-20.6, -24.0), (-20.6, -8.5), 0.26, height=0.96, post_step=2.5)
    g.add_balustrade_run((-20.6, 8.5), (-20.6, 24.0), 0.26, height=0.96, post_step=2.5)
    for sy in (-8.2, 8.2):
        g.add_baroque_urn(-22.6, sy, 0.31, scale=0.72)

    # Raised Perspective Stage Podium (x in [-17.5, +37.5], y in [-22.0, +22.0], z = 0.0..0.44)
    g.add_box((10.0, 0.0, 0.22), (55.0, 44.0, 0.44), "paving_dark")
    g.add_box((10.0, 0.0, 0.44), (54.4, 43.2, 0.08), "paving_light")

    # Tapered Central Optical Perspective Avenue (narrowing from ±9.0m at x=-17.5 to ±4.0m at x=+31.5)
    n_seg = 12
    x_s, x_e = -17.5, 31.5
    w_s, w_e = 9.0, 4.0
    for i in range(n_seg):
        u0 = i / n_seg
        u1 = (i + 1) / n_seg
        x0 = x_s + (x_e - x_s) * u0
        x1 = x_s + (x_e - x_s) * u1
        y0 = w_s + (w_e - w_s) * u0
        y1 = w_s + (w_e - w_s) * u1
        pb = [(x0, -y0, 0.45), (x1, -y1, 0.45), (x1, y1, 0.45), (x0, y0, 0.45)]
        pt = [(px, py, 0.52) for (px, py, _) in pb]
        mk = "paving_dark" if i % 2 == 0 else "paving_light"
        g.add_quad_prism(pb, pt, mk)
        # Crisp white marble perspective guide curbs along both tapered edges
        for sgn in (-1.0, 1.0):
            cb = [(x0, sgn * y0, 0.46), (x1, sgn * y1, 0.46), (x1, sgn * (y1 + 0.42), 0.46), (x0, sgn * (y0 + 0.42), 0.46)]
            ct = [(px, py, 0.56) for (px, py, _) in cb]
            g.add_quad_prism(cb, ct, "marble_white")

    # Outer Baroque garden walls on North (y=+27.5), South (y=-27.5), and East (x=+40.5)
    def add_garden_wall(p0, p1):
        v0, v1 = Vector((p0[0], p0[1], 0.0)), Vector((p1[0], p1[1], 0.0))
        dv = v1 - v0
        length = dv.length
        if length < 0.2:
            return
        mid = (v0 + v1) * 0.5
        ang = math.atan2(dv.y, dv.x)
        g.add_box((mid.x, mid.y, 0.28), (length, 0.80, 0.56), "marble_carved", rot_z=ang)
        g.add_box((mid.x, mid.y, 1.48), (length, 0.62, 1.88), "brick_warm", rot_z=ang)
        g.add_box((mid.x, mid.y, 2.52), (length, 0.76, 0.22), "marble_white", rot_z=ang)
        g.add_box((mid.x, mid.y, 2.74), (length, 0.86, 0.22), "glaze_green", rot_z=ang)
        g.add_box((mid.x, mid.y, 2.90), (length, 0.26, 0.12), "glaze_yellow", rot_z=ang)
        n_pil = max(1, int(round(length / 5.5)))
        for k in range(n_pil + 1):
            pt = v0.lerp(v1, k / n_pil)
            g.add_box((pt.x, pt.y, 1.44), (0.48, 0.84, 2.56), "marble_white", rot_z=ang)

    add_garden_wall((-20.6, 27.5), (40.5, 27.5))
    add_garden_wall((-20.6, -27.5), (40.5, -27.5))
    add_garden_wall((40.5, -27.5), (40.5, 27.5))

    return g.finalize()


# ---------------------------------------------------------------------------
# 4. Seven-Tier Converging Perspective Wall Array (七排八字形透视断墙 · Plate 20)
# ---------------------------------------------------------------------------
def build_perspective_walls(mats):
    g = MeshGroup("Xianfahua_Seven_Tier_Perspective_Walls", mats)

    Z_BASE = 0.48

    # Tiers 1..6: Increasing X-spacing eastward, increasing wall length (5.4m -> 8.4m),
    # optically stepping heights, splayed outward like theatrical flats facing WSW/WNW
    tiers = [
        # (x_center, y_inner, length, height, splay_angle_rad, color_key)
        (-14.5, 9.0, 5.4, 8.2, 0.22, "mural_cream"),
        (-10.0, 7.9, 6.0, 7.9, 0.20, "mural_ochre"),
        (-4.5,  6.8, 6.6, 7.6, 0.18, "mural_cream"),
        (2.2,   5.8, 7.2, 7.3, 0.16, "mural_ochre"),
        (10.4,  4.9, 7.8, 7.0, 0.14, "mural_cream"),
        (20.0,  4.1, 8.4, 6.7, 0.12, "mural_ochre"),
    ]

    for idx, (xc, y_in, w_len, h_wall, ang_abs, mural_key) in enumerate(tiers):
        for sgn in (-1.0, 1.0):
            # Wing wall inner edge starts at (xc, sgn * y_in) and extends outward-westward
            # North (sgn=+1): ang_wall = +pi/2 + ang_abs -> dir (-sin, +cos), local +Y points West (-X)
            # South (sgn=-1): ang_wall = -pi/2 - ang_abs -> dir (-sin, -cos), local -Y points West (-X)
            ang_wall = sgn * (math.pi * 0.5 + ang_abs)
            cx = xc + (w_len * 0.5) * math.cos(ang_wall)
            cy = sgn * y_in + (w_len * 0.5) * math.sin(ang_wall)
            origin = (cx, cy, Z_BASE)

            face_sgn = 1.0 if sgn > 0 else -1.0

            # 1) Thick masonry core & white-marble base plinth
            g.add_local_box(origin, ang_wall, 0.0, 0.0, 0.36, w_len + 0.35, 1.08, 0.72, "marble_carved")
            g.add_local_box(origin, ang_wall, 0.0, 0.0, h_wall * 0.5, w_len, 0.84, h_wall, "brick_gray")

            # 2) West-facing European Townhouse Trompe-l'oeil Facade Panel + subtle rear relief panel
            g.add_local_box(origin, ang_wall, 0.0, face_sgn * 0.43, h_wall * 0.5 + 0.10, w_len - 0.6, 0.06, h_wall - 1.2, mural_key)
            g.add_local_box(origin, ang_wall, 0.0, -face_sgn * 0.43, h_wall * 0.5 + 0.10, w_len - 0.6, 0.04, h_wall - 1.2, "brick_warm")

            # 3) Horizontal marble belt course dividing 2-story painted townhouse facade
            g.add_local_box(origin, ang_wall, 0.0, 0.0, h_wall * 0.50, w_len + 0.16, 1.04, 0.24, "marble_white")

            # 4) Vertical white marble pilasters dividing wall into 3 rhythmic bays (both sides)
            n_bays = 3
            bay_w = (w_len - 0.6) / n_bays
            for bi in range(n_bays + 1):
                lu = -0.5 * (w_len - 0.6) + bi * bay_w
                g.add_local_box(origin, ang_wall, lu, 0.0, h_wall * 0.5, 0.34, 1.06, h_wall - 0.4, "marble_white")

            # 5) Recessed faux European arched windows & pitched roof relief per bay (2 stories)
            for bi in range(n_bays):
                lu = -0.5 * (w_len - 0.6) + (bi + 0.5) * bay_w
                for z_win, wh in ((h_wall * 0.29, 1.75), (h_wall * 0.68, 1.55)):
                    g.add_local_box(origin, ang_wall, lu, face_sgn * 0.47, z_win, 0.92, 0.08, wh, "marble_white")
                    g.add_local_box(origin, ang_wall, lu, face_sgn * 0.49, z_win, 0.70, 0.06, wh - 0.22, "window_dark")
                    g.add_local_box(origin, ang_wall, lu, face_sgn * 0.50, z_win + wh * 0.5 + 0.12, 1.08, 0.12, 0.18, "marble_carved")

            # 6) Top Baroque Cornice, Faux Terracotta European Mansard Coping & Glazed Ridge
            g.add_local_box(origin, ang_wall, 0.0, 0.0, h_wall - 0.18, w_len + 0.32, 1.12, 0.36, "marble_white")
            g.add_local_box(origin, ang_wall, 0.0, 0.0, h_wall + 0.32, w_len - 0.30, 0.72, 0.68, "mural_terracotta")
            g.add_local_box(origin, ang_wall, 0.0, 0.0, h_wall + 0.74, w_len + 0.10, 0.46, 0.18, "glaze_green")
            g.add_local_box(origin, ang_wall, 0.0, 0.0, h_wall + 0.88, w_len + 0.10, 0.22, 0.10, "glaze_yellow")

            # 7) Inner end pier & Baroque urn finial framing the perspective corridor
            ux_in = xc + 0.15 * math.cos(ang_wall)
            uy_in = sgn * y_in + 0.15 * math.sin(ang_wall)
            g.add_box((ux_in, uy_in, Z_BASE + h_wall * 0.5), (1.05, 1.05, h_wall + 0.25), "marble_carved", rot_z=ang_wall)
            g.add_baroque_urn(ux_in, uy_in, Z_BASE + h_wall + 0.15, scale=0.68)

    # =========================================================================
    # Tier 7: East Closing Backdrop Screen Wall (25.6m wide, x = +32.5, Plate 20 apex!)
    # =========================================================================
    EX = 32.5
    WALL_W = 25.6
    WALL_H = 10.2
    # Stepped white marble plinth
    g.add_box((EX, 0.0, Z_BASE + 0.42), (2.2, WALL_W + 1.2, 0.84), "marble_carved")
    # Main monumental masonry body
    g.add_box((EX, 0.0, Z_BASE + WALL_H * 0.5), (1.45, WALL_W, WALL_H), "brick_gray")
    # Central recessed vanishing-point mural panel (European streetscape, domed tower & distant hills)
    g.add_box((EX - 0.74, 0.0, Z_BASE + 5.2), (0.14, 13.6, 7.6), "mural_sky_blue")
    # Layered 3D low-relief distant hills & European townscape inside central mural niche
    g.add_box((EX - 0.80, 0.0, Z_BASE + 3.2), (0.10, 12.8, 3.4), "mural_hill_blue")
    g.add_box((EX - 0.84, 0.0, Z_BASE + 2.4), (0.10, 11.4, 2.2), "mural_cream")
    # Central perspective domed European bell-tower motif at vanishing point
    g.add_box((EX - 0.88, 0.0, Z_BASE + 4.0), (0.16, 2.2, 4.4), "mural_ochre")
    g.add_cylinder((EX - 0.88, 0.0, Z_BASE + 6.7), 1.15, 0.45, 1.35, 12, "mural_terracotta")
    g.add_cylinder((EX - 0.88, 0.0, Z_BASE + 7.6), 0.25, 0.05, 0.70, 8, "glaze_yellow")
    # Flanking painted townhouse wings inside the closing wall
    for sgn in (-1.0, 1.0):
        g.add_box((EX - 0.84, sgn * 3.8, Z_BASE + 2.8), (0.14, 3.2, 3.2), "mural_cream")
        g.add_box((EX - 0.84, sgn * 3.8, Z_BASE + 4.7), (0.14, 3.4, 0.8), "mural_terracotta")
        # Outer Baroque masonry bays on the closing screen (y = ±9.6)
        g.add_box((EX - 0.74, sgn * 9.6, Z_BASE + 5.0), (0.18, 5.2, 7.2), "mural_ochre")
        g.add_box((EX - 0.80, sgn * 9.6, Z_BASE + 3.2), (0.12, 1.8, 2.4), "window_dark")
        g.add_box((EX - 0.80, sgn * 9.6, Z_BASE + 6.4), (0.12, 1.6, 2.0), "window_dark")

    # Rhythmic marble pilasters & framing archway surround on the closing wall
    for yp in (-12.4, -7.0, -3.5, 3.5, 7.0, 12.4):
        g.add_box((EX - 0.78, yp, Z_BASE + WALL_H * 0.5), (0.38, 0.68, WALL_H - 0.2), "marble_white")

    # Crown Entablature, Central Baroque Pediment Crest, Glazed Coping & Finial Urns
    g.add_box((EX, 0.0, Z_BASE + WALL_H + 0.22), (2.05, WALL_W + 0.9, 0.44), "marble_white")
    g.add_box((EX, 0.0, Z_BASE + WALL_H + 0.62), (1.35, WALL_W + 0.4, 0.36), "glaze_turquoise")
    g.add_box((EX, 0.0, Z_BASE + WALL_H + 0.88), (0.45, WALL_W + 0.4, 0.20), "glaze_yellow")
    # Grand central scrolled pediment crest at top of vanishing-point axis
    g.add_box((EX, 0.0, Z_BASE + WALL_H + 1.15), (1.65, 8.2, 1.45), "marble_white")
    g.add_cylinder((EX, 0.0, Z_BASE + WALL_H + 2.05), 2.15, 2.15, 1.45, 18, "marble_carved", rot_y=math.pi * 0.5)
    g.add_box((EX - 0.84, 0.0, Z_BASE + WALL_H + 1.25), (0.16, 3.2, 0.95), "glaze_turquoise")
    g.add_box((EX - 0.88, 0.0, Z_BASE + WALL_H + 1.25), (0.16, 1.8, 0.52), "glaze_yellow")
    for sgn in (-1.0, 1.0):
        g.add_baroque_urn(EX, sgn * 4.2, Z_BASE + WALL_H + 0.44, scale=0.72)
        g.add_baroque_urn(EX, sgn * 12.4, Z_BASE + WALL_H + 0.44, scale=0.78)
    g.add_baroque_urn(EX, 0.0, Z_BASE + WALL_H + 4.15, scale=0.92)

    return g.finalize()


# ---------------------------------------------------------------------------
# 5. Early-Summer Baroque Landscape: Clipped Hedges, Cypresses & Pines
# ---------------------------------------------------------------------------
def build_landscape(mats):
    g = MeshGroup("Xianfahua_Landscape_Early_Summer", mats)

    # Clipped evergreen hedges lining the outer perspective stage (behind the wing walls)
    for sgn in (-1.0, 1.0):
        g.add_box((6.5, sgn * 19.6, 1.35), (44.0, 1.65, 1.75), "hedge_green")
        g.add_box((6.5, sgn * 19.6, 2.32), (43.4, 1.30, 0.24), "hedge_green")
        # Flanking hedges at West entrance off Fanghe bank
        g.add_box((-16.5, sgn * 13.5, 1.30), (5.5, 1.50, 1.65), "hedge_green")

    # Conical topiary cypresses stepping outside the wall wings
    for tx, ty in ((-18.2, -11.5), (-18.2, 11.5), (-8.5, -16.8), (-8.5, 16.8), (6.5, -16.5), (6.5, 16.5), (22.0, -16.2), (22.0, 16.2)):
        g.add_cylinder((tx, ty, 0.72), 0.16, 0.14, 0.50, 8, "bark_brown")
        g.add_cylinder((tx, ty, 2.52), 0.90, 0.12, 3.30, 10, "hedge_green")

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

    def add_summer_tree(x, y, z0, h=8.0, scale=1.0):
        g.add_cylinder((x, y, z0 + h * 0.30), 0.24 * scale, 0.14 * scale, h * 0.60, 8, "bark_brown")
        g.add_icosphere((x, y, z0 + h * 0.74), 2.55 * scale, 1, "deciduous_summer", (1.08, 1.02, 0.86))
        g.add_icosphere((x + 0.9 * scale, y - 0.5 * scale, z0 + h * 0.66), 1.65 * scale, 1, "deciduous_summer", (1.0, 1.0, 0.88))

    # Perimeter pines & summer trees framing north, south, and behind east closing wall
    pine_coords = [
        (-16.0, 32.5, 0.0, 9.4, 1.12),
        (-2.0, 32.0, 0.0, 9.0, 1.08),
        (14.0, 33.0, 0.0, 9.6, 1.15),
        (30.0, 32.0, 0.0, 9.2, 1.10),
        (43.0, 22.0, 0.0, 9.8, 1.15),
        (43.5, 4.0, 0.0, 10.2, 1.18),
        (43.0, -16.0, 0.0, 9.4, 1.10),
        (28.0, -32.5, 0.0, 9.0, 1.06),
        (10.0, -33.0, 0.0, 8.8, 1.04),
        (-10.0, -32.5, 0.0, 8.6, 1.02),
    ]
    for x, y, z0, h, s in pine_coords:
        add_pine(x, y, z0, h, s)

    summer_coords = [
        (-10.0, 33.0, 0.0, 8.2, 1.05),
        (6.0, 31.5, 0.0, 8.4, 1.08),
        (22.0, 33.5, 0.0, 8.0, 1.02),
        (37.5, 29.0, 0.0, 8.2, 1.04),
        (42.5, 13.0, 0.0, 8.6, 1.08),
        (42.5, -8.0, 0.0, 8.4, 1.05),
        (36.0, -31.5, 0.0, 7.8, 0.98),
        (18.0, -32.0, 0.0, 8.0, 1.00),
    ]
    for x, y, z0, h, s in summer_coords:
        add_summer_tree(x, y, z0, h, s)

    for rx, ry in ((-15.5, 24.0), (-15.5, -24.0), (36.5, 23.0), (36.5, -23.0)):
        g.add_icosphere((rx, ry, 0.60), 1.45, 1, "rock_taihu", (1.2, 0.9, 0.85))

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
    sky.sun_elevation = math.radians(18.5)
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

    build_plinth_and_shoreline(mats)
    build_perspective_walls(mats)
    build_landscape(mats)

    export_glb()

    backdrop = build_hero_backdrop(mats)
    setup_cycles(samples=44)
    setup_hero_world()

    scene = bpy.context.scene
    scene.render.resolution_x = 2940
    scene.render.resolution_y = 1912
    scene.render.resolution_percentage = 100

    # West-Southwest elevated 3/4 view across Fanghe water mirror down the 7-tier perspective corridor
    cam_hero = add_camera("Cam_Hero", (-60.0, -28.0, 21.0), (8.0, 0.0, 4.2), lens=36.0)
    scene.camera = cam_hero
    tmp_hero = RENDERS_DIR / "_tmp_hero.png"
    scene.render.filepath = str(tmp_hero)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_hero, RENDERS_DIR / "xianfahua-hero.webp", quality=90)

    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))

    bpy.data.objects.remove(backdrop, do_unlink=True)
    setup_studio_world()
    setup_cycles(samples=32)
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1200

    # 1) Front view (from West looking East straight down the perspective axis - Plate 20)
    cam_front = add_camera("Cam_Front", (-115.0, 0.0, 6.5), (0.0, 0.0, 5.2), ortho_scale=88.0)
    scene.camera = cam_front
    tmp_front = RENDERS_DIR / "_tmp_front.png"
    scene.render.filepath = str(tmp_front)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_front, RENDERS_DIR / "xianfahua-front.webp", quality=88, bg_hex=(242, 239, 233))

    # 2) Side view (from South looking North: Fanghe bank on left, 7 stepped tiers on right)
    cam_side = add_camera("Cam_Side", (0.0, -115.0, 6.5), (0.0, 0.0, 5.2), ortho_scale=108.0)
    scene.camera = cam_side
    tmp_side = RENDERS_DIR / "_tmp_side.png"
    scene.render.filepath = str(tmp_side)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_side, RENDERS_DIR / "xianfahua-side.webp", quality=88, bg_hex=(242, 239, 233))

    # 3) Oblique studio 3/4 maquette view
    cam_obl = add_camera("Cam_Oblique", (-72.0, -60.0, 54.0), (4.0, 0.0, 3.0), ortho_scale=116.0)
    scene.camera = cam_obl
    tmp_obl = RENDERS_DIR / "_tmp_oblique.png"
    scene.render.filepath = str(tmp_obl)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_obl, RENDERS_DIR / "xianfahua-oblique.webp", quality=88, bg_hex=(242, 239, 233))

    print("[DONE] Xianfahua 3D assets rendered successfully!")


if __name__ == "__main__":
    main()
