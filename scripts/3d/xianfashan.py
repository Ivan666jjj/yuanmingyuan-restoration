"""
Blender 5.3.1 Full-Environment Parametric Restoration Script
Scene: 长春园 · 线法山 (Perspective Hill / Xianfashan, Xiyanglou)
Historical Basis:
  - 1786 Imperial Copperplate Engravings 《圆明园西洋楼二十景》:
    Plate 17 (线法山门正面), Plate 18 (线法山正面), Plate 19 (线法山东门/螺蛳牌楼)
  - Existing circular earthen hill ("转马台") & masonry foundations in Changchun Garden
Outputs (relative to script directory):
  - xianfashan.glb (uncompressed core glTF 2.0, metric Y-up, <= 7 MB)
  - renders/xianfashan-hero.webp    (2940x1912, early-summer golden sky)
  - renders/xianfashan-front.webp   (1920x1200, #F2EFE9 studio ortho)
  - renders/xianfashan-side.webp    (1920x1200, #F2EFE9 studio ortho)
  - renders/xianfashan-oblique.webp (1920x1200, #F2EFE9 studio oblique)
"""

import math
import os
import subprocess
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

SCRIPT_DIR = Path(__file__).resolve().parent
RENDERS_DIR = SCRIPT_DIR / "renders"
RENDERS_DIR.mkdir(parents=True, exist_ok=True)
GLB_PATH = SCRIPT_DIR / "xianfashan.glb"
BLEND_PATH = SCRIPT_DIR / "长春园线法山_全环境_v02.blend"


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
        mix.inputs["Factor"].default_value = noise_strength
        mix.inputs[6].default_value = (*color, 1.0)
        darker = tuple(max(0.0, c * 0.78) for c in color)
        mix.inputs[7].default_value = (*darker, 1.0)
        nt.links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])
        nt.links.new(noise.outputs["Fac"], mix.inputs["Factor"])
        # Clamp noise influence gently via math multiply
        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = noise_strength
        nt.links.new(noise.outputs["Fac"], mul.inputs[0])
        nt.links.new(mul.outputs["Value"], mix.inputs["Factor"])
        nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    return mat


def build_materials():
    return {
        "marble_white": make_pbr_mat(
            "Marble_White", (0.82, 0.79, 0.73), roughness=0.40, noise_scale=2.2, noise_strength=0.14
        ),
        "marble_carved": make_pbr_mat(
            "Marble_Carved", (0.80, 0.77, 0.71), roughness=0.44, noise_scale=3.5, noise_strength=0.18
        ),
        "brick_gray": make_pbr_mat(
            "Brick_Gray", (0.43, 0.43, 0.41), roughness=0.78, noise_scale=5.0, noise_strength=0.22
        ),
        "brick_warm": make_pbr_mat(
            "Brick_Warm_Stucco", (0.64, 0.31, 0.23), roughness=0.72, noise_scale=3.0, noise_strength=0.16
        ),
        "paving_light": make_pbr_mat(
            "Paving_Light_Stone", (0.67, 0.65, 0.60), roughness=0.68, noise_scale=2.6, noise_strength=0.16
        ),
        "paving_dark": make_pbr_mat(
            "Paving_Dark_Border", (0.44, 0.43, 0.41), roughness=0.72, noise_scale=4.0, noise_strength=0.14
        ),
        "ramp_gravel": make_pbr_mat(
            "Ramp_Compacted_Stone", (0.56, 0.52, 0.44), roughness=0.78, noise_scale=4.5, noise_strength=0.18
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
        "iron_dark": make_pbr_mat(
            "Wrought_Iron", (0.14, 0.15, 0.16), roughness=0.42, metallic=0.78
        ),
        "grass_summer": make_pbr_mat(
            "Grass_Early_Summer", (0.17, 0.33, 0.12), roughness=0.88, noise_scale=1.6, noise_strength=0.26
        ),
        "grass_hill": make_pbr_mat(
            "Grass_Hill_Slope", (0.20, 0.36, 0.14), roughness=0.86, noise_scale=2.0, noise_strength=0.24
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
        """Extrude an arbitrary 4-point (or N-point) bottom polygon to top polygon."""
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
        """
        Build a solid wall bay with a crisp semicircular arched opening through it.
        along_y=True: wall spans along Y (total_w), thickness along X (East/West facing).
        along_y=False: wall spans along X (total_w), thickness along Y (North/South facing).
        """
        mi = self._get_mat_index(mat_key)
        half_w = total_w * 0.5
        half_t = thickness * 0.5
        half_o = open_w * 0.5

        def to_world(u, v, z):
            if along_y:
                return (center_x + v, center_y + u, z)
            return (center_x + u, center_y + v, z)

        # Left and right full-height piers outside the opening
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

        # Spandrel arch wedges above the semicircular arch up to z_bot + total_h
        z_top = z_bot + total_h
        z_spring = z_bot + spring_h
        for i in range(segs):
            a0 = math.pi * (1.0 - i / segs)
            a1 = math.pi * (1.0 - (i + 1) / segs)
            u0 = arch_r * math.cos(a0)
            z0 = z_spring + arch_r * math.sin(a0)
            u1 = arch_r * math.cos(a1)
            z1 = z_spring + arch_r * math.sin(a1)
            # Build wedge slice between u0..u1 from arch curve up to z_top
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
        """Sculpted white-marble Baroque urn/vase on pedestal."""
        s = scale
        self.add_box((cx, cy, z_base + 0.14 * s), (0.62 * s, 0.62 * s, 0.28 * s), "marble_carved")
        self.add_cylinder((cx, cy, z_base + 0.40 * s), 0.22 * s, 0.12 * s, 0.24 * s, 10, "marble_white")
        self.add_cylinder((cx, cy, z_base + 0.72 * s), 0.13 * s, 0.30 * s, 0.42 * s, 10, "marble_white")
        self.add_cylinder((cx, cy, z_base + 1.05 * s), 0.30 * s, 0.16 * s, 0.24 * s, 10, "marble_carved")
        self.add_cylinder((cx, cy, z_base + 1.24 * s), 0.16 * s, 0.22 * s, 0.14 * s, 10, "marble_white")
        self.add_icosphere((cx, cy, z_base + 1.42 * s), 0.13 * s, 1, "marble_white", (1.0, 1.0, 1.3))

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
# 3. Ground Plinth, Formal Plazas & Baroque Perimeter Walls
# ---------------------------------------------------------------------------
def build_plinth_and_walls(mats):
    g = MeshGroup("Xianfashan_Plinth_And_Walls", mats)

    # Razor-flat bounded museum plinth (96m x 84m, z = -1.80 .. 0.00)
    g.add_box((0.0, 0.0, -0.92), (96.0, 84.0, 1.76), "earth_plinth")
    # Top grass lawn surface
    g.add_box((0.0, 0.0, -0.02), (95.4, 83.4, 0.06), "grass_summer")
    # Perimeter dressed-stone plinth trim
    g.add_box((0.0, -42.0, -0.88), (96.2, 0.55, 1.84), "paving_dark")
    g.add_box((0.0, 42.0, -0.88), (96.2, 0.55, 1.84), "paving_dark")
    g.add_box((-48.0, 0.0, -0.88), (0.55, 84.2, 1.84), "paving_dark")
    g.add_box((48.0, 0.0, -0.88), (0.55, 84.2, 1.84), "paving_dark")

    # West & East formal Baroque stone-paved approach plazas
    for side in (-1.0, 1.0):
        # Outer forecourt plaza
        g.add_box((side * 35.5, 0.0, 0.03), (23.0, 30.0, 0.08), "paving_light")
        # Decorative darker stone geometric framing strips
        for y_band in (-14.6, -7.2, 7.2, 14.6):
            g.add_box((side * 35.5, y_band, 0.05), (22.6, 0.55, 0.06), "paving_dark")
        # Central axial ceremonial stone avenue leading from outer edge to hill base
        g.add_box((side * 35.0, 0.0, 0.06), (25.0, 6.2, 0.06), "paving_light")
        g.add_box((side * 35.0, -3.2, 0.07), (25.0, 0.35, 0.06), "paving_dark")
        g.add_box((side * 35.0, 3.2, 0.07), (25.0, 0.35, 0.06), "paving_dark")

    # Central stone ring promenade around the foot of Perspective Hill (r = 24.4 .. 27.6)
    segs_ring = 48
    r_in, r_out = 24.1, 27.4
    for i in range(segs_ring):
        a0 = 2.0 * math.pi * i / segs_ring
        a1 = 2.0 * math.pi * (i + 1) / segs_ring
        pb = [
            (r_in * math.cos(a0), r_in * math.sin(a0), -0.02),
            (r_out * math.cos(a0), r_out * math.sin(a0), -0.02),
            (r_out * math.cos(a1), r_out * math.sin(a1), -0.02),
            (r_in * math.cos(a1), r_in * math.sin(a1), -0.02),
        ]
        pt = [(x, y, 0.05) for (x, y, _) in pb]
        g.add_quad_prism(pb, pt, "paving_light")

    # Enclosing Baroque garden walls (West x=-33.5, East x=+33.5, North y=+25.5, South y=-25.5)
    wall_h = 2.45
    wall_t = 0.62

    def add_baroque_wall_segment(p0, p1):
        v0, v1 = Vector((p0[0], p0[1], 0.0)), Vector((p1[0], p1[1], 0.0))
        dv = v1 - v0
        length = dv.length
        if length < 0.2:
            return
        mid = (v0 + v1) * 0.5
        ang = math.atan2(dv.y, dv.x)
        # Stone plinth
        g.add_box((mid.x, mid.y, 0.25), (length, wall_t + 0.18, 0.50), "marble_carved", rot_z=ang)
        # Warm red-ochre stucco & brick body
        g.add_box((mid.x, mid.y, 1.32), (length, wall_t, 1.72), "brick_warm", rot_z=ang)
        # White marble upper frieze
        g.add_box((mid.x, mid.y, 2.26), (length, wall_t + 0.14, 0.22), "marble_white", rot_z=ang)
        # Glazed green-and-yellow tile coping ridge
        g.add_box((mid.x, mid.y, 2.48), (length, wall_t + 0.26, 0.22), "glaze_green", rot_z=ang)
        g.add_box((mid.x, mid.y, 2.63), (length, 0.24, 0.12), "glaze_yellow", rot_z=ang)

        # Rhythmic white-marble pilasters along the wall
        n_bays = max(1, int(round(length / 5.2)))
        for k in range(n_bays + 1):
            frac = k / n_bays
            pt = v0.lerp(v1, frac)
            g.add_box((pt.x, pt.y, 1.30), (0.62, wall_t + 0.30, 2.62), "marble_white", rot_z=ang)
            if k in (0, n_bays):
                g.add_baroque_urn(pt.x, pt.y, 2.62, scale=0.72)

    # West wing walls north & south of West Gate (y = ±7.6 .. ±25.5)
    add_baroque_wall_segment((-33.5, 7.6), (-33.5, 25.5))
    add_baroque_wall_segment((-33.5, -7.6), (-33.5, -25.5))
    # East wing walls north & south of East Gate (y = ±7.9 .. ±25.5)
    add_baroque_wall_segment((33.5, 7.9), (33.5, 25.5))
    add_baroque_wall_segment((33.5, -7.9), (33.5, -25.5))
    # North & South enclosing walls
    add_baroque_wall_segment((-33.5, 25.5), (33.5, 25.5))
    add_baroque_wall_segment((-33.5, -25.5), (33.5, -25.5))

    # Baroque entrance marble pedestals with urns along West & East avenues
    for side in (-1.0, 1.0):
        for x_off in (42.5, 28.0):
            for y_off in (-4.4, 4.4):
                g.add_box((side * x_off, y_off, 0.55), (1.05, 1.05, 1.10), "marble_carved")
                g.add_box((side * x_off, y_off, 1.16), (1.22, 1.22, 0.14), "marble_white")
                g.add_baroque_urn(side * x_off, y_off, 1.23, scale=0.85)

    return g.finalize()


# ---------------------------------------------------------------------------
# 4. Circular Perspective Hill & Three-Turn Spiral Horse Ramp (盘山马道)
# ---------------------------------------------------------------------------
def build_hill_and_spiral_ramp(mats):
    g = MeshGroup("Xianfashan_Hill_And_Spiral_Ramp", mats)

    # 4A. Solid green earthen terraced circular mound (R_base = 24.4m -> R_top = 8.4m, H = 8.35m)
    H_TOP = 8.40
    R_BASE = 24.4
    R_TOP = 8.3
    rings = 14
    segs = 64

    ring_verts = []
    for ri in range(rings + 1):
        frac = ri / rings
        # Gentle natural dome-frustum profile
        r = R_BASE * (1.0 - frac) + R_TOP * frac
        z = -0.15 + (H_TOP - 0.12) * (frac ** 0.96)
        row = []
        for si in range(segs):
            a = 2.0 * math.pi * si / segs
            row.append(g.bm.verts.new(Vector((r * math.cos(a), r * math.sin(a), z))))
        ring_verts.append(row)

    mi_hill = g._get_mat_index("grass_hill")
    for ri in range(rings):
        for si in range(segs):
            sj = (si + 1) % segs
            f = g.bm.faces.new(
                [
                    ring_verts[ri][si],
                    ring_verts[ri][sj],
                    ring_verts[ri + 1][sj],
                    ring_verts[ri + 1][si],
                ]
            )
            f.material_index = mi_hill

    # Summit circular stone-paved terrace (R = 8.35m at z = 8.40m)
    g.add_cylinder((0.0, 0.0, H_TOP - 0.18), 8.55, 8.40, 0.36, 48, "paving_light")
    g.add_cylinder((0.0, 0.0, H_TOP + 0.01), 8.42, 8.42, 0.04, 48, "marble_white")
    g.add_cylinder((0.0, 0.0, H_TOP + 0.03), 7.80, 7.80, 0.03, 48, "paving_light")

    # 4B. Continuous Three-Turn Spiral Horse-Riding Ramp (三折盘旋马道: 1.5 full turns = 540°)
    # Starts cleanly at West foot (theta = pi, x = -23.0, y = 0, z = 0.04)
    # Climbs counterclockwise: South -> East (1st turn) -> North -> West (2nd turn) -> South -> East/Summit (3rd turn)
    N_STEPS = 126  # smooth 4.28 deg per step
    THETA_START = math.pi
    THETA_END = math.pi + 3.0 * math.pi  # 1.5 full revolutions (540 deg)
    R_START = 23.0
    R_END = 9.45
    RAMP_W = 3.10  # generous imperial horse-riding ramp width

    def ramp_pose(t):
        th = THETA_START + t * (THETA_END - THETA_START)
        r_mid = R_START + t * (R_END - R_START)
        z = 0.06 + t * (H_TOP - 0.06)
        return th, r_mid, z

    # Build continuous ramp deck, solid downward retaining wall, yellow-green glazed parapet, marble coping
    for i in range(N_STEPS):
        t0 = i / N_STEPS
        t1 = (i + 1) / N_STEPS
        th0, rm0, z0 = ramp_pose(t0)
        th1, rm1, z1 = ramp_pose(t1)

        ri0, ro0 = rm0 - RAMP_W * 0.5, rm0 + RAMP_W * 0.5
        ri1, ro1 = rm1 - RAMP_W * 0.5, rm1 + RAMP_W * 0.5

        c0, s0 = math.cos(th0), math.sin(th0)
        c1, s1 = math.cos(th1), math.sin(th1)

        # 1) Ramp stone deck (sinks 0.45m down into slope so zero floating)
        deck_bot = [
            (ri0 * c0, ri0 * s0, max(-0.2, z0 - 0.45)),
            (ro0 * c0, ro0 * s0, max(-0.2, z0 - 0.45)),
            (ro1 * c1, ro1 * s1, max(-0.2, z1 - 0.45)),
            (ri1 * c1, ri1 * s1, max(-0.2, z1 - 0.45)),
        ]
        deck_top = [
            (ri0 * c0, ri0 * s0, z0),
            (ro0 * c0, ro0 * s0, z0),
            (ro1 * c1, ro1 * s1, z1),
            (ri1 * c1, ri1 * s1, z1),
        ]
        g.add_quad_prism(deck_bot, deck_top, "ramp_gravel")

        # 2) Outer brick retaining wall dropping deeply into hillside (z - 2.35m .. z)
        rw_in0, rw_out0 = ro0 - 0.36, ro0 + 0.14
        rw_in1, rw_out1 = ro1 - 0.36, ro1 + 0.14
        ret_bot = [
            (rw_in0 * c0, rw_in0 * s0, max(-0.25, z0 - 2.35)),
            (rw_out0 * c0, rw_out0 * s0, max(-0.25, z0 - 2.35)),
            (rw_out1 * c1, rw_out1 * s1, max(-0.25, z1 - 2.35)),
            (rw_in1 * c1, rw_in1 * s1, max(-0.25, z1 - 2.35)),
        ]
        ret_top = [
            (rw_in0 * c0, rw_in0 * s0, z0 + 0.04),
            (rw_out0 * c0, rw_out0 * s0, z0 + 0.04),
            (rw_out1 * c1, rw_out1 * s1, z1 + 0.04),
            (rw_in1 * c1, rw_in1 * s1, z1 + 0.04),
        ]
        g.add_quad_prism(ret_bot, ret_top, "brick_gray")

        # 3) Outer Baroque parapet wall above deck: alternating green & yellow glazed tile band + marble coping
        pw_in0, pw_out0 = ro0 - 0.30, ro0 + 0.08
        pw_in1, pw_out1 = ro1 - 0.30, ro1 + 0.08
        # Lower white marble plinth band
        p1_b = [
            (pw_in0 * c0, pw_in0 * s0, z0),
            (pw_out0 * c0, pw_out0 * s0, z0),
            (pw_out1 * c1, pw_out1 * s1, z1),
            (pw_in1 * c1, pw_in1 * s1, z1),
        ]
        p1_t = [
            (pw_in0 * c0, pw_in0 * s0, z0 + 0.22),
            (pw_out0 * c0, pw_out0 * s0, z0 + 0.22),
            (pw_out1 * c1, pw_out1 * s1, z1 + 0.22),
            (pw_in1 * c1, pw_in1 * s1, z1 + 0.22),
        ]
        g.add_quad_prism(p1_b, p1_t, "marble_carved")

        # Middle yellow-and-green glazed brick parapet panel (黄绿琉璃砖矮墙)
        glaze_key = "glaze_green" if (i // 3) % 2 == 0 else "glaze_yellow"
        p2_t = [
            (pw_in0 * c0, pw_in0 * s0, z0 + 0.72),
            (pw_out0 * c0, pw_out0 * s0, z0 + 0.72),
            (pw_out1 * c1, pw_out1 * s1, z1 + 0.72),
            (pw_in1 * c1, pw_in1 * s1, z1 + 0.72),
        ]
        g.add_quad_prism(p1_t, p2_t, glaze_key)

        # Top white-marble Baroque coping cap
        cp_in0, cp_out0 = ro0 - 0.36, ro0 + 0.14
        cp_in1, cp_out1 = ro1 - 0.36, ro1 + 0.14
        p3_b = [
            (cp_in0 * c0, cp_in0 * s0, z0 + 0.72),
            (cp_out0 * c0, cp_out0 * s0, z0 + 0.72),
            (cp_out1 * c1, cp_out1 * s1, z1 + 0.72),
            (cp_in1 * c1, cp_in1 * s1, z1 + 0.72),
        ]
        p3_t = [
            (cp_in0 * c0, cp_in0 * s0, z0 + 0.88),
            (cp_out0 * c0, cp_out0 * s0, z0 + 0.88),
            (cp_out1 * c1, cp_out1 * s1, z1 + 0.88),
            (cp_in1 * c1, cp_in1 * s1, z1 + 0.88),
        ]
        g.add_quad_prism(p3_b, p3_t, "marble_white")

        # 4) Inner stone curb along hillside edge
        ic_in0, ic_out0 = ri0 - 0.10, ri0 + 0.18
        ic_in1, ic_out1 = ri1 - 0.10, ri1 + 0.18
        ic_b = [
            (ic_in0 * c0, ic_in0 * s0, z0 - 0.10),
            (ic_out0 * c0, ic_out0 * s0, z0 - 0.10),
            (ic_out1 * c1, ic_out1 * s1, z1 - 0.10),
            (ic_in1 * c1, ic_in1 * s1, z1 - 0.10),
        ]
        ic_t = [
            (ic_in0 * c0, ic_in0 * s0, z0 + 0.24),
            (ic_out0 * c0, ic_out0 * s0, z0 + 0.24),
            (ic_out1 * c1, ic_out1 * s1, z1 + 0.24),
            (ic_in1 * c1, ic_in1 * s1, z1 + 0.24),
        ]
        g.add_quad_prism(ic_b, ic_t, "marble_carved")

        # 5) Rhythmic white-marble Baroque square posts along outer parapet every 3 steps
        if i % 3 == 0:
            r_post = ro0 - 0.11
            px, py = r_post * c0, r_post * s0
            g.add_box((px, py, z0 + 0.56), (0.48, 0.48, 1.12), "marble_white", rot_z=th0)
            g.add_icosphere((px, py, z0 + 1.20), 0.16, 1, "marble_white", (1.0, 1.0, 1.25))

    # West horse-ramp entry piers (two grand scrolled white-marble Baroque piers with urns at x ≈ -23.0)
    for y_s in (-2.05, 2.05):
        g.add_box((-23.2, y_s, 0.85), (1.15, 1.15, 1.70), "marble_white")
        g.add_box((-23.2, y_s, 1.78), (1.34, 1.34, 0.16), "marble_carved")
        g.add_baroque_urn(-23.2, y_s, 1.86, scale=0.88)

    # Summit circular white-marble balustrade (R = 8.15m, leaving opening at theta ≈ 0 where spiral arrives)
    n_bal = 32
    r_bal = 8.15
    for i in range(n_bal):
        a0 = 2.0 * math.pi * i / n_bal
        a1 = 2.0 * math.pi * (i + 1) / n_bal
        amid = 0.5 * (a0 + a1)
        # Keep clean 28-deg arrival opening at East-Southeast (around theta = 0)
        if abs(((amid + math.pi) % (2.0 * math.pi)) - math.pi) < 0.26:
            continue
        c0, s0 = math.cos(a0), math.sin(a0)
        c1, s1 = math.cos(a1), math.sin(a1)
        # Base rail
        g.add_quad_prism(
            [((r_bal - 0.16) * c0, (r_bal - 0.16) * s0, H_TOP), ((r_bal + 0.16) * c0, (r_bal + 0.16) * s0, H_TOP),
             ((r_bal + 0.16) * c1, (r_bal + 0.16) * s1, H_TOP), ((r_bal - 0.16) * c1, (r_bal - 0.16) * s1, H_TOP)],
            [((r_bal - 0.16) * c0, (r_bal - 0.16) * s0, H_TOP + 0.22), ((r_bal + 0.16) * c0, (r_bal + 0.16) * s0, H_TOP + 0.22),
             ((r_bal + 0.16) * c1, (r_bal + 0.16) * s1, H_TOP + 0.22), ((r_bal - 0.16) * c1, (r_bal - 0.16) * s1, H_TOP + 0.22)],
            "marble_carved",
        )
        # Carved infill panel
        g.add_quad_prism(
            [((r_bal - 0.10) * c0, (r_bal - 0.10) * s0, H_TOP + 0.22), ((r_bal + 0.10) * c0, (r_bal + 0.10) * s0, H_TOP + 0.22),
             ((r_bal + 0.10) * c1, (r_bal + 0.10) * s1, H_TOP + 0.22), ((r_bal - 0.10) * c1, (r_bal - 0.10) * s1, H_TOP + 0.22)],
            [((r_bal - 0.10) * c0, (r_bal - 0.10) * s0, H_TOP + 0.78), ((r_bal + 0.10) * c0, (r_bal + 0.10) * s0, H_TOP + 0.78),
             ((r_bal + 0.10) * c1, (r_bal + 0.10) * s1, H_TOP + 0.78), ((r_bal - 0.10) * c1, (r_bal - 0.10) * s1, H_TOP + 0.78)],
            "marble_white",
        )
        # Top handrail
        g.add_quad_prism(
            [((r_bal - 0.18) * c0, (r_bal - 0.18) * s0, H_TOP + 0.78), ((r_bal + 0.18) * c0, (r_bal + 0.18) * s0, H_TOP + 0.78),
             ((r_bal + 0.18) * c1, (r_bal + 0.18) * s1, H_TOP + 0.78), ((r_bal - 0.18) * c1, (r_bal - 0.18) * s1, H_TOP + 0.78)],
            [((r_bal - 0.18) * c0, (r_bal - 0.18) * s0, H_TOP + 0.94), ((r_bal + 0.18) * c0, (r_bal + 0.18) * s0, H_TOP + 0.94),
             ((r_bal + 0.18) * c1, (r_bal + 0.18) * s1, H_TOP + 0.94), ((r_bal - 0.18) * c1, (r_bal - 0.18) * s1, H_TOP + 0.94)],
            "marble_white",
        )
        # Post
        g.add_box((r_bal * c0, r_bal * s0, H_TOP + 0.56), (0.36, 0.36, 1.12), "marble_white", rot_z=a0)
        g.add_icosphere((r_bal * c0, r_bal * s0, H_TOP + 1.20), 0.13, 1, "marble_white")

    # Small ceremonial stair on East hill foot connecting East plaza up onto the lower east turn of the ramp
    for step_i in range(5):
        g.add_box((23.8 + step_i * 0.36, 0.0, 0.12 * (5 - step_i) * 0.5), (0.40, 3.2, 0.12 * (5 - step_i)), "marble_white")

    return g.finalize()


# ---------------------------------------------------------------------------
# 5. Summit Pavilion: Octagonal Four-Arch Baroque-Qing Pavilion (八方亭)
# ---------------------------------------------------------------------------
def build_summit_pavilion(mats):
    g = MeshGroup("Xianfashan_Summit_Octagonal_Pavilion", mats)

    Z0 = 8.40
    # Octagonal stepped white-marble Sumeru podium (rot_z = pi/8 so faces align with N/S/E/W!)
    OCT_ROT = math.pi / 8.0
    g.add_cylinder((0.0, 0.0, Z0 + 0.22), 5.35, 5.25, 0.44, 8, "marble_carved", rot_z=OCT_ROT)
    g.add_cylinder((0.0, 0.0, Z0 + 0.56), 5.05, 5.05, 0.24, 8, "marble_white", rot_z=OCT_ROT)
    Z_FLOOR = Z0 + 0.68  # 9.08 m

    # 4 cardinal entry stairs (E, W, N, S)
    for ang in (0.0, math.pi * 0.5, math.pi, 1.5 * math.pi):
        ca, sa = math.cos(ang), math.sin(ang)
        for st in range(4):
            d = 4.95 + st * 0.32
            sh = (4 - st) * 0.17
            g.add_box((d * ca, d * sa, Z0 + sh * 0.5), (0.36, 2.30, sh), "marble_white", rot_z=ang)
        # Flanking stair cheek walls
        for sgn in (-1.0, 1.0):
            nx, ny = -sa * sgn * 1.25, ca * sgn * 1.25
            g.add_box((5.40 * ca + nx, 5.40 * sa + ny, Z0 + 0.42), (1.35, 0.26, 0.84), "marble_carved", rot_z=ang)

    # Interior marble floor & central imperial carved stone table
    g.add_cylinder((0.0, 0.0, Z_FLOOR + 0.02), 4.05, 4.05, 0.04, 8, "paving_dark", rot_z=OCT_ROT)
    g.add_cylinder((0.0, 0.0, Z_FLOOR + 0.42), 0.55, 0.42, 0.80, 8, "marble_carved")
    g.add_cylinder((0.0, 0.0, Z_FLOOR + 0.86), 1.05, 1.05, 0.12, 16, "marble_white")

    # 8 Octagonal Pavilion Faces:
    # Radius to face center (apothem) = 3.95m -> side width = 2 * 3.95 * tan(pi/8) = 3.27m
    APOTHEM = 3.95
    SIDE_W = 2.0 * APOTHEM * math.tan(math.pi / 8.0)  # ~3.272m
    WALL_H = 4.45
    WALL_T = 0.58

    for k in range(8):
        ang = k * (math.pi / 4.0)  # k=0(E), 1(NE), 2(N), 3(NW), 4(W), 5(SW), 6(S), 7(SE)
        ca, sa = math.cos(ang), math.sin(ang)
        fc_x, fc_y = APOTHEM * ca, APOTHEM * sa

        # Corner Baroque paired marble pilasters at each vertex between faces
        v_ang = ang + math.pi / 8.0
        r_vert = APOTHEM / math.cos(math.pi / 8.0)
        vx, vy = r_vert * math.cos(v_ang), r_vert * math.sin(v_ang)
        g.add_box((vx, vy, Z_FLOOR + 0.28), (0.86, 0.86, 0.56), "marble_carved", rot_z=v_ang)
        g.add_box((vx, vy, Z_FLOOR + WALL_H * 0.5), (0.68, 0.68, WALL_H), "marble_white", rot_z=v_ang)
        g.add_box((vx, vy, Z_FLOOR + WALL_H - 0.18), (0.88, 0.88, 0.36), "marble_carved", rot_z=v_ang)

        if k % 2 == 0:
            # Cardinal face: open Baroque semicircular arch portal (四面圆券门)
            # Build in local orientation by using helper or rotated segments
            # Since k in {0, 2, 4, 6}, faces are strictly axis-aligned!
            along_y = (k in (0, 4))
            g.add_arch_opening_wall(
                fc_x,
                fc_y,
                Z_FLOOR,
                total_w=SIDE_W,
                thickness=WALL_T,
                total_h=WALL_H,
                open_w=2.05,
                spring_h=2.55,
                arch_r=1.025,
                mat_key="marble_white",
                along_y=along_y,
                segs=12,
            )
            # Sculpted Baroque keystone & turquoise glazed arch spandrel medallions
            g.add_box(
                ((APOTHEM + 0.32) * ca, (APOTHEM + 0.32) * sa, Z_FLOOR + 3.68),
                (0.22, 0.38, 0.48),
                "marble_carved",
                rot_z=ang,
            )
            for sgn in (-1.0, 1.0):
                tx, ty = -sa * sgn * 1.15, ca * sgn * 1.15
                g.add_box(
                    ((APOTHEM + 0.28) * ca + tx, (APOTHEM + 0.28) * sa + ty, Z_FLOOR + 3.65),
                    (0.12, 0.42, 0.42),
                    "glaze_turquoise",
                    rot_z=ang,
                )
        else:
            # Diagonal face: Baroque wall bay with warm stucco panel + recessed glazed niche window
            g.add_box((fc_x, fc_y, Z_FLOOR + WALL_H * 0.5), (WALL_T, SIDE_W, WALL_H), "marble_white", rot_z=ang)
            # Warm ochre-red recessed Baroque panel & glazed ceramic medallion
            g.add_box(
                ((APOTHEM + 0.24) * ca, (APOTHEM + 0.24) * sa, Z_FLOOR + 2.15),
                (0.18, 1.95, 2.75),
                "brick_warm",
                rot_z=ang,
            )
            # Decorative Baroque white-marble window frame + turquoise & yellow glazed inset
            g.add_box(
                ((APOTHEM + 0.31) * ca, (APOTHEM + 0.31) * sa, Z_FLOOR + 2.30),
                (0.14, 1.30, 1.85),
                "marble_carved",
                rot_z=ang,
            )
            g.add_box(
                ((APOTHEM + 0.35) * ca, (APOTHEM + 0.35) * sa, Z_FLOOR + 2.30),
                (0.10, 0.96, 1.48),
                "glaze_turquoise",
                rot_z=ang,
            )
            g.add_box(
                ((APOTHEM + 0.38) * ca, (APOTHEM + 0.38) * sa, Z_FLOOR + 2.30),
                (0.08, 0.42, 0.72),
                "glaze_yellow",
                rot_z=ang,
            )

    # Rich octagonal carved white-marble Baroque entablature & projecting cornice
    Z_ENT = Z_FLOOR + WALL_H  # 13.53 m
    g.add_cylinder((0.0, 0.0, Z_ENT + 0.18), 4.55, 4.55, 0.36, 8, "marble_carved", rot_z=OCT_ROT)
    g.add_cylinder((0.0, 0.0, Z_ENT + 0.48), 4.65, 4.95, 0.26, 8, "marble_white", rot_z=OCT_ROT)
    g.add_cylinder((0.0, 0.0, Z_ENT + 0.72), 4.88, 4.60, 0.22, 8, "glaze_yellow", rot_z=OCT_ROT)

    # Corner Baroque marble finials on the 8 cornice vertices
    for k in range(8):
        v_ang = k * (math.pi / 4.0) + math.pi / 8.0
        vx, vy = 4.68 * math.cos(v_ang), 4.68 * math.sin(v_ang)
        g.add_baroque_urn(vx, vy, Z_ENT + 0.62, scale=0.44)

    # Graceful Concave-Curved Octagonal Qing-Baroque Glazed Pavilion Roof (八角攒尖琉璃顶)
    Z_ROOF_BASE = Z_ENT + 0.78  # 14.31 m
    ROOF_H = 4.30
    R_EAVE = 5.45
    R_APEX = 0.42
    n_tiers = 8

    prev_r = R_EAVE
    prev_z = Z_ROOF_BASE
    for ti in range(1, n_tiers + 1):
        u = ti / n_tiers
        # Concave swooping profile (gentle upturned eave rising to graceful finial peak)
        curr_r = R_EAVE * ((1.0 - u) ** 1.18) + R_APEX * u
        curr_z = Z_ROOF_BASE + ROOF_H * (u ** 1.25)
        # Main turquoise-peacock glazed roof deck with emerald-green eave band at bottom tier
        mk = "glaze_green" if ti == 1 else "glaze_turquoise"
        for k in range(8):
            a0 = k * (math.pi / 4.0) + OCT_ROT
            a1 = (k + 1) * (math.pi / 4.0) + OCT_ROT
            pb = [
                (prev_r * math.cos(a0), prev_r * math.sin(a0), prev_z - 0.10),
                (prev_r * math.cos(a1), prev_r * math.sin(a1), prev_z - 0.10),
                (curr_r * math.cos(a1), curr_r * math.sin(a1), curr_z - 0.10),
                (curr_r * math.cos(a0), curr_r * math.sin(a0), curr_z - 0.10),
            ]
            pt = [
                (prev_r * math.cos(a0), prev_r * math.sin(a0), prev_z + 0.08),
                (prev_r * math.cos(a1), prev_r * math.sin(a1), prev_z + 0.08),
                (curr_r * math.cos(a1), curr_r * math.sin(a1), curr_z + 0.08),
                (curr_r * math.cos(a0), curr_r * math.sin(a0), curr_z + 0.08),
            ]
            g.add_quad_prism(pb, pt, mk)

            # Raised Imperial Yellow Glazed Hip Ridge along each of the 8 corners
            mid_r = 0.5 * (prev_r + curr_r)
            mid_z = 0.5 * (prev_z + curr_z) + 0.12
            seg_len = math.hypot(prev_r - curr_r, curr_z - prev_z) + 0.12
            # Small sloped yellow ridge block
            dr = prev_r - curr_r
            dz = curr_z - prev_z
            ca0, sa0 = math.cos(a0), math.sin(a0)
            p_start = Vector((prev_r * ca0, prev_r * sa0, prev_z + 0.06))
            p_end = Vector((curr_r * ca0, curr_r * sa0, curr_z + 0.06))
            perp = Vector((-sa0, ca0, 0.0)) * 0.12
            up_v = Vector((0.0, 0.0, 0.18))
            g.add_quad_prism(
                [p_start - perp, p_start + perp, p_end + perp, p_end - perp],
                [p_start - perp + up_v, p_start + perp + up_v, p_end + perp + up_v, p_end - perp + up_v],
                "glaze_yellow",
            )
        prev_r, prev_z = curr_r, curr_z

    # Gleaming gilded multi-tiered Baroque-Qing Baoding Finial (鎏金宝顶)
    Z_TOP = Z_ROOF_BASE + ROOF_H
    g.add_cylinder((0.0, 0.0, Z_TOP + 0.18), 0.62, 0.42, 0.36, 8, "glaze_yellow", rot_z=OCT_ROT)
    g.add_icosphere((0.0, 0.0, Z_TOP + 0.62), 0.38, 2, "gold_finial", (1.0, 1.0, 1.15))
    g.add_cylinder((0.0, 0.0, Z_TOP + 1.18), 0.18, 0.04, 0.72, 10, "gold_finial")
    g.add_icosphere((0.0, 0.0, Z_TOP + 1.62), 0.16, 1, "gold_finial")

    return g.finalize()


# ---------------------------------------------------------------------------
# 6. West Gate (线法山门 - Plate 17) & East Gate (螺蛳牌楼 - Plate 19)
# ---------------------------------------------------------------------------
def build_baroque_gates(mats):
    g = MeshGroup("Xianfashan_West_And_East_Baroque_Gates", mats)

    # =========================================================================
    # A. WEST GATE: 线法山门 (4-pillar 3-bay: central round arch + 2 flat side portals)
    #    Centered at x = -33.5, y = 0.0, facing West/East
    # =========================================================================
    WX = -33.5
    # Raised white-marble threshold podium
    g.add_box((WX, 0.0, 0.14), (3.4, 15.6, 0.28), "marble_carved")

    # Central Arched Bay (y in [-2.6, +2.6], height 7.4m above threshold)
    g.add_arch_opening_wall(
        WX,
        0.0,
        z_bot=0.28,
        total_w=5.2,
        thickness=1.65,
        total_h=6.85,
        open_w=3.20,
        spring_h=3.60,
        arch_r=1.60,
        mat_key="marble_white",
        along_y=True,
        segs=14,
    )
    # Paired engaged Baroque columns flanking central arch on both West & East faces
    for y_col in (-2.25, 2.25):
        for x_side in (-0.88, 0.88):
            g.add_box((WX + x_side, y_col, 0.90), (0.68, 0.78, 1.24), "marble_carved")
            g.add_cylinder((WX + x_side, y_col, 3.85), 0.26, 0.23, 4.70, 12, "marble_white")
            g.add_box((WX + x_side, y_col, 6.38), (0.66, 0.76, 0.36), "marble_carved")

    # Bold projecting central Baroque entablature + scrolled pediment + turquoise shell cartouche
    g.add_box((WX, 0.0, 7.22), (2.25, 6.05, 0.44), "marble_carved")
    g.add_box((WX, 0.0, 7.60), (2.45, 6.35, 0.32), "marble_white")
    # Tiered Baroque scrolled gable / pediment
    g.add_box((WX, 0.0, 8.20), (1.85, 4.40, 0.92), "marble_white")
    g.add_box((WX, 0.0, 8.95), (1.60, 2.75, 0.65), "marble_carved")
    g.add_cylinder((WX, 0.0, 8.95), 1.35, 1.35, 1.55, 18, "marble_white", rot_y=math.pi * 0.5)  # arched shell crest
    # Glazed turquoise & yellow central decorative plaque/medallion on both faces
    for x_side in (-0.96, 0.96):
        g.add_box((WX + x_side, 0.0, 8.22), (0.14, 2.10, 0.72), "glaze_turquoise")
        g.add_box((WX + x_side, 0.0, 8.22), (0.18, 1.25, 0.38), "glaze_yellow")
    # Baroque stone urns crowning the central pediment corners and apex
    g.add_baroque_urn(WX, 0.0, 9.52, scale=0.82)
    g.add_baroque_urn(WX, -2.55, 7.76, scale=0.68)
    g.add_baroque_urn(WX, 2.55, 7.76, scale=0.68)

    # Two Flanking Rectangular/Flat-Arched Side Portals (两侧方券小门, y = ±4.95)
    for sgn in (-1.0, 1.0):
        yc = sgn * 4.95
        # Inner & outer piers
        g.add_box((WX, sgn * 3.10, 2.75), (1.50, 1.05, 4.95), "marble_white")
        g.add_box((WX, sgn * 6.85, 2.75), (1.55, 1.25, 4.95), "marble_white")
        # Upper lintel & carved frieze above rectangular portal (clear opening 2.55m x 3.65m)
        g.add_box((WX, yc, 4.65), (1.50, 3.05, 1.45), "marble_white")
        g.add_box((WX, yc, 5.55), (1.92, 4.95, 0.38), "marble_carved")
        g.add_box((WX, yc, 5.88), (2.10, 5.20, 0.28), "marble_white")
        # Turquoise & green glazed Baroque panel inlay in upper side lintel
        for x_side in (-0.78, 0.78):
            g.add_box((WX + x_side, yc, 4.72), (0.12, 1.85, 0.78), "glaze_green")
            g.add_box((WX + x_side, yc, 4.72), (0.16, 1.10, 0.42), "glaze_yellow")
        # Baroque swept scroll buttress connecting side bay up toward central bay
        g.add_box((WX, sgn * 3.55, 6.45), (1.25, 1.55, 0.90), "marble_carved")
        # Crowning Baroque marble urns on outer piers
        g.add_baroque_urn(WX, sgn * 6.85, 6.02, scale=0.76)

    # Open decorative wrought-iron gate leaves tucked neatly back inside the central arch
    for sgn in (-1.0, 1.0):
        g.add_box((WX + 0.55, sgn * 1.48, 2.10), (1.15, 0.08, 3.50), "iron_dark")

    # =========================================================================
    # B. EAST GATE: 线法山东门 / 螺蛳牌楼 (Plate 19: Triple-Arched Baroque Triumphal Arch)
    #    Centered at x = +33.5, y = 0.0, facing East/West
    # =========================================================================
    EX = 33.5
    g.add_box((EX, 0.0, 0.14), (3.8, 16.2, 0.28), "marble_carved")

    # Central Tall Arch (y in [-2.8, +2.8], height 7.6m)
    g.add_arch_opening_wall(
        EX,
        0.0,
        z_bot=0.28,
        total_w=5.6,
        thickness=1.85,
        total_h=7.25,
        open_w=3.40,
        spring_h=3.85,
        arch_r=1.70,
        mat_key="marble_white",
        along_y=True,
        segs=14,
    )
    # Two Flanking Semicircular Side Arches (三券凯旋门式, y = ±5.15)
    for sgn in (-1.0, 1.0):
        yc = sgn * 5.15
        g.add_arch_opening_wall(
            EX,
            yc,
            z_bot=0.28,
            total_w=4.70,
            thickness=1.65,
            total_h=5.45,
            open_w=2.25,
            spring_h=2.70,
            arch_r=1.125,
            mat_key="marble_white",
            along_y=True,
            segs=12,
        )
        # Rusticated stone cornice & Baroque scroll volutes ("螺蛳" coiled reliefs)
        g.add_box((EX, yc, 5.90), (2.05, 5.10, 0.36), "marble_carved")
        g.add_box((EX, yc, 6.22), (2.22, 5.35, 0.28), "marble_white")
        # Coiled scroll / volute wing connecting side arch to tall central triumphal attic
        g.add_box((EX, sgn * 3.55, 6.85), (1.35, 1.55, 1.05), "marble_carved")
        g.add_cylinder((EX, sgn * 4.35, 6.85), 0.62, 0.62, 1.40, 14, "marble_white", rot_y=math.pi * 0.5)
        # Relief plaque (crossed flags / drums motif in carved stone + glazed inlay)
        for x_side in (-0.86, 0.86):
            g.add_box((EX + x_side, yc, 4.95), (0.12, 1.95, 0.72), "marble_carved")
            g.add_box((EX + x_side, yc, 4.95), (0.16, 0.85, 0.42), "glaze_yellow")
        g.add_baroque_urn(EX, sgn * 7.25, 6.36, scale=0.78)

    # Central Triumphal Arch Attic, Coiled Baroque Volute Pediment & Martial Trophy Crest
    for y_col in (-2.45, 2.45):
        for x_side in (-0.98, 0.98):
            g.add_box((EX + x_side, y_col, 0.95), (0.72, 0.82, 1.34), "marble_carved")
            g.add_cylinder((EX + x_side, y_col, 4.05), 0.28, 0.25, 4.95, 12, "marble_white")
            g.add_box((EX + x_side, y_col, 6.70), (0.72, 0.82, 0.38), "marble_carved")

    g.add_box((EX, 0.0, 7.72), (2.42, 6.30, 0.44), "marble_carved")
    g.add_box((EX, 0.0, 8.10), (2.62, 6.60, 0.32), "marble_white")
    g.add_box((EX, 0.0, 8.78), (1.92, 4.65, 1.05), "marble_white")
    # Coiled Baroque "螺蛳" scroll spirals flanking the central attic
    for sgn in (-1.0, 1.0):
        g.add_cylinder((EX, sgn * 2.55, 8.85), 0.68, 0.68, 1.72, 14, "marble_carved", rot_y=math.pi * 0.5)
        g.add_baroque_urn(EX, sgn * 2.85, 8.26, scale=0.68)
    for x_side in (-1.00, 1.00):
        g.add_box((EX + x_side, 0.0, 8.78), (0.14, 2.30, 0.78), "glaze_turquoise")
        g.add_box((EX + x_side, 0.0, 8.78), (0.18, 1.35, 0.44), "glaze_yellow")
    g.add_box((EX, 0.0, 9.52), (1.65, 2.60, 0.48), "marble_carved")
    g.add_baroque_urn(EX, 0.0, 9.76, scale=0.92)

    return g.finalize()


# ---------------------------------------------------------------------------
# 7. Early-Summer Baroque Landscape: Clipped Hedges, Pines, Cypresses & Rocks
# ---------------------------------------------------------------------------
def build_landscape(mats):
    g = MeshGroup("Xianfashan_Landscape_Early_Summer", mats)

    # 7A. Formal Clipped Baroque Evergreen Hedges flanking West & East Plazas (欧式矮松树篱)
    for side in (-1.0, 1.0):
        # Inner hedge rows parallel to central avenues
        for y_h in (-7.2, 7.2):
            g.add_box((side * 39.8, y_h, 0.85), (7.8, 1.55, 1.70), "hedge_green")
            g.add_box((side * 39.8, y_h, 1.78), (7.5, 1.25, 0.24), "hedge_green")
        # Outer hedge rows
        for y_h in (-14.6, 14.6):
            g.add_box((side * 39.5, y_h, 0.95), (9.2, 1.65, 1.90), "hedge_green")
        # Sculpted conical Baroque topiary cypresses flanking gate avenues
        for x_t in (36.4, 41.2, 44.5):
            for y_t in (-5.8, 5.8):
                g.add_cylinder((side * x_t, y_t, 0.25), 0.16, 0.14, 0.50, 8, "bark_brown")
                g.add_cylinder((side * x_t, y_t, 2.05), 0.95, 0.12, 3.30, 10, "hedge_green")

    # 7B. Sculpted Imperial Pines & Early-Summer Deciduous Trees in Outer Garden Quadrants
    def add_pine(x, y, z0, h=8.5, scale=1.0):
        g.add_cylinder((x, y, z0 + h * 0.34), 0.26 * scale, 0.16 * scale, h * 0.68, 8, "bark_brown")
        tiers = [
            (0.0, 0.0, h * 0.62, 2.35 * scale, 0.82 * scale),
            (0.65 * scale, 0.35 * scale, h * 0.78, 1.95 * scale, 0.72 * scale),
            (-0.55 * scale, -0.40 * scale, h * 0.86, 1.75 * scale, 0.68 * scale),
            (0.05 * scale, 0.05 * scale, h * 0.98, 1.45 * scale, 0.60 * scale),
        ]
        for dx, dy, dz, r, rz in tiers:
            g.add_icosphere((x + dx, y + dy, z0 + dz), r, 1, "pine_needle", (1.0, 1.0, rz / r))

    def add_summer_tree(x, y, z0, h=7.8, scale=1.0):
        g.add_cylinder((x, y, z0 + h * 0.30), 0.24 * scale, 0.14 * scale, h * 0.60, 8, "bark_brown")
        g.add_icosphere((x, y, z0 + h * 0.74), 2.55 * scale, 1, "deciduous_summer", (1.08, 1.02, 0.86))
        g.add_icosphere((x + 0.9 * scale, y - 0.5 * scale, z0 + h * 0.66), 1.65 * scale, 1, "deciduous_summer", (1.0, 1.0, 0.88))

    def add_cypress(x, y, z0, h=5.5, r=0.95):
        g.add_cylinder((x, y, z0 + 0.35), 0.15, 0.12, 0.70, 7, "bark_brown")
        g.add_cylinder((x, y, z0 + 0.55 + h * 0.5), r, 0.12, h, 9, "hedge_green")

    # Pines & lush summer trees framing the north, south, and corners (carefully kept clear of hero sightline!)
    pine_coords = [
        (-42.0, 22.0, 0.0, 9.2, 1.10),
        (-36.0, 32.0, 0.0, 8.8, 1.05),
        (-22.0, 34.0, 0.0, 9.6, 1.15),
        (-6.0, 35.5, 0.0, 9.0, 1.08),
        (12.0, 34.5, 0.0, 9.8, 1.15),
        (28.0, 33.0, 0.0, 8.6, 1.02),
        (41.0, 25.0, 0.0, 9.4, 1.12),
        (42.5, -24.0, 0.0, 8.8, 1.05),
        (26.0, -33.5, 0.0, 9.2, 1.10),
        (8.0, -35.0, 0.0, 8.4, 1.00),
        (-16.0, -34.5, 0.0, 8.6, 1.02),
        (-42.0, -28.0, 0.0, 7.6, 0.92),
    ]
    for x, y, z0, h, s in pine_coords:
        add_pine(x, y, z0, h, s)

    summer_coords = [
        (-28.0, 35.0, 0.0, 8.2, 1.05),
        (2.0, 33.5, 0.0, 8.5, 1.10),
        (22.0, 35.5, 0.0, 8.0, 1.02),
        (39.0, 33.5, 0.0, 7.8, 0.98),
        (38.0, -33.0, 0.0, 8.2, 1.04),
        (17.0, -34.0, 0.0, 7.6, 0.96),
        (-28.0, -34.0, 0.0, 7.4, 0.94),
    ]
    for x, y, z0, h, s in summer_coords:
        add_summer_tree(x, y, z0, h, s)

    # Sculpted low cypresses & Taihu rocks tucked inside the green hillside terraces
    # Placed strictly on the green slope zones (avoiding ramp track!)
    hill_accents = [
        (19.5, 9.5, 1.5, 3.8, 0.72),
        (-18.0, 12.0, 1.8, 4.0, 0.75),
        (-12.5, -16.5, 2.0, 3.6, 0.68),
        (14.5, -15.5, 1.7, 3.9, 0.72),
        (4.5, 16.5, 3.2, 3.5, 0.66),
        (-9.5, 13.0, 3.6, 3.4, 0.64),
        (11.5, 10.5, 3.8, 3.4, 0.64),
        (6.0, -13.5, 3.8, 3.2, 0.62),
        (-12.5, -6.5, 4.4, 3.1, 0.60),
    ]
    for x, y, z0, h, r in hill_accents:
        add_cypress(x, y, z0, h, r)

    # Accent ornamental garden rocks near corners of the inner walled enclosure
    rock_spots = [
        (-28.5, 19.5, 0.6, 1.55),
        (-28.5, -19.5, 0.6, 1.45),
        (28.5, 19.5, 0.6, 1.60),
        (28.5, -19.5, 0.6, 1.50),
    ]
    for rx, ry, rz, rr in rock_spots:
        g.add_icosphere((rx, ry, rz), rr, 1, "rock_taihu", (1.25, 0.92, 0.85))
        g.add_icosphere((rx + 1.1, ry - 0.6, rz * 0.7), rr * 0.68, 1, "rock_taihu", (1.1, 0.95, 0.78))

    return g.finalize()


# ---------------------------------------------------------------------------
# 8. Hero Backdrop (Removed BEFORE GLB Export, Kept ONLY for Hero Render)
# ---------------------------------------------------------------------------
def build_hero_backdrop(mats):
    g = MeshGroup("Hero_Distant_Backdrop", mats)
    # Expansive soft surrounding ground plane far below plinth rim
    g.add_box((60.0, 60.0, -1.95), (900.0, 900.0, 0.20), "distant_ground")
    # Distant layered Beijing hills silhouette on East-Northeast horizon
    hills = [
        (360.0, 220.0, -6.0, 210.0, 95.0, 34.0, 0.55),
        (240.0, 380.0, -6.0, 240.0, 105.0, 40.0, 0.30),
        (440.0, 40.0, -6.0, 180.0, 85.0, 26.0, -0.25),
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
# 9. Cameras, Lighting, Export & Multi-View Rendering
# ---------------------------------------------------------------------------
def setup_cycles(samples=48):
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
    sky.sun_elevation = math.radians(17.5)
    # Sun from West-Southwest illuminating West Gate, Spiral Ramp & Octagonal Pavilion crisply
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
    # Exact #F2EFE9 in linear space (~0.888, 0.863, 0.815)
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

    # Clean directional sun lamp for studio ortho/oblique views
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
    tris = sum(
        len(o.data.polygons) * 2
        for o in bpy.data.objects
        if o.type == "MESH"
    )
    print(f"[EXPORT] {GLB_PATH.name}: {size_mb:.2f} MB (~{tris} tris)")


def main():
    clear_scene()
    mats = build_materials()

    # Build all core architectural & full-environment meshes
    build_plinth_and_walls(mats)
    build_hill_and_spiral_ramp(mats)
    build_summit_pavilion(mats)
    build_baroque_gates(mats)
    build_landscape(mats)

    # Export clean bounded diorama GLB BEFORE adding distant hero backdrop or cameras/lights
    export_glb()

    # Hero Render (2940x1912) with distant Changchun Garden backdrop + Early Summer Sky
    backdrop = build_hero_backdrop(mats)
    setup_cycles(samples=44)
    setup_hero_world()

    scene = bpy.context.scene
    scene.render.resolution_x = 2940
    scene.render.resolution_y = 1912
    scene.render.resolution_percentage = 100

    # Exact West-Southwest 3/4 aerial camera framing West Gate + 3-turn Spiral Hill + Summit Pavilion + East Gate
    cam_hero = add_camera("Cam_Hero", (-64.0, -48.0, 29.0), (0.0, 0.0, 5.2), lens=36.0)
    scene.camera = cam_hero
    tmp_hero = RENDERS_DIR / "_tmp_hero.png"
    scene.render.filepath = str(tmp_hero)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_hero, RENDERS_DIR / "xianfashan-hero.webp", quality=90)

    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))

    # Remove distant backdrop for clean studio orthographic/oblique renders on exact #F2EFE9
    bpy.data.objects.remove(backdrop, do_unlink=True)
    setup_studio_world()
    setup_cycles(samples=32)
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1200

    # 1) Front view (from West looking East along main axis: West Gate -> Spiral Hill -> Summit Pavilion)
    cam_front = add_camera("Cam_Front", (-120.0, 0.0, 9.5), (0.0, 0.0, 8.2), ortho_scale=108.0)
    scene.camera = cam_front
    tmp_front = RENDERS_DIR / "_tmp_front.png"
    scene.render.filepath = str(tmp_front)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_front, RENDERS_DIR / "xianfashan-front.webp", quality=88, bg_hex=(242, 239, 233))

    # 2) Side view (from South looking North: West Gate on left, Spiral Hill & Pavilion center, East Gate on right)
    cam_side = add_camera("Cam_Side", (0.0, -125.0, 9.5), (0.0, 0.0, 8.2), ortho_scale=116.0)
    scene.camera = cam_side
    tmp_side = RENDERS_DIR / "_tmp_side.png"
    scene.render.filepath = str(tmp_side)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_side, RENDERS_DIR / "xianfashan-side.webp", quality=88, bg_hex=(242, 239, 233))

    # 3) Oblique studio 3/4 maquette view
    cam_obl = add_camera("Cam_Oblique", (-78.0, -68.0, 62.0), (0.0, 0.0, 4.2), ortho_scale=124.0)
    scene.camera = cam_obl
    tmp_obl = RENDERS_DIR / "_tmp_oblique.png"
    scene.render.filepath = str(tmp_obl)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_obl, RENDERS_DIR / "xianfashan-oblique.webp", quality=88, bg_hex=(242, 239, 233))

    print("[DONE] Xianfashan 3D assets rendered successfully!")


if __name__ == "__main__":
    main()
