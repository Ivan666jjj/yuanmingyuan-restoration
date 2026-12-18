"""
Blender 5.3.1 Full-Environment Parametric Restoration Script
Scene: 长春园 · 养雀笼 (Yangquelong / Aviary Gate, Xiyang Lou)
Historical Basis:
  - 1786 Imperial Copperplate Engravings 《圆明园西洋楼二十景》:
    Plate 6 (养雀笼西面 / Western Gate: 5-roof Chinese ceremonial archway, aviaries, north pavilion)
    Plate 7 (养雀笼东面 / Eastern Gate: concave Baroque triumphal arch, twin fountain niches, canal bridge)
  - 1870s Thomas Child photograph ("Eastern Gate of Yangquelong", confirming scalloped arch,
    diamond-lattice spandrels, twin 3-tier vase fountain niches & rooftop marble balustrade)
Outputs (defaults to public/models/yangquelong.glb & public/images/3d/yangquelong-*.webp, or --out-dir):
  - yangquelong.glb (uncompressed core glTF 2.0, metric Y-up, <= 5.5 MB)
  - yangquelong-hero.webp    (2940x1912, golden autumn afternoon WSW view - Plate 6)
  - yangquelong-front.webp   (1920x1200, #F2EFE9 studio ortho - West elevation, Plate 6)
  - yangquelong-side.webp    (1920x1200, #F2EFE9 studio ortho - East elevation, Plate 7)
  - yangquelong-oblique.webp (1920x1200, #F2EFE9 studio oblique overview showing both faces)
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
    parser = argparse.ArgumentParser(description="Build Yangquelong 3D scene")
    parser.add_argument("--out-dir", type=str, default=None, help="Custom output directory")
    parser.add_argument("--glb-only", action="store_true", help="Export GLB without rendering views")
    parser.add_argument("--samples", type=int, default=40, help="Cycles hero render samples")
    return parser.parse_args(argv)


ARGS = parse_args()
if ARGS.out_dir:
    OUT_DIR = Path(ARGS.out_dir).resolve()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    GLB_PATH = OUT_DIR / "yangquelong.glb"
    RENDERS_DIR = OUT_DIR / "renders"
    RENDERS_DIR.mkdir(parents=True, exist_ok=True)
else:
    GLB_PATH = ROOT / "public" / "models" / "yangquelong.glb"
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
            "Marble_White", (0.86, 0.83, 0.78), roughness=0.38, noise_scale=2.2, noise_strength=0.14
        ),
        "marble_carved": make_pbr_mat(
            "Marble_Carved", (0.76, 0.73, 0.67), roughness=0.45, noise_scale=3.8, noise_strength=0.18
        ),
        "stone_wall": make_pbr_mat(
            "Stone_Masonry_Base", (0.64, 0.61, 0.56), roughness=0.62, noise_scale=3.4, noise_strength=0.16
        ),
        "brick_gray": make_pbr_mat(
            "Brick_Gray_Wall", (0.43, 0.42, 0.40), roughness=0.78, noise_scale=4.5, noise_strength=0.16
        ),
        "paving_light": make_pbr_mat(
            "Paving_Limestone", (0.61, 0.59, 0.53), roughness=0.68, noise_scale=2.4, noise_strength=0.15
        ),
        "paving_dark": make_pbr_mat(
            "Paving_Joint_Dark", (0.37, 0.36, 0.33), roughness=0.74, noise_scale=3.8, noise_strength=0.14
        ),
        "glaze_peacock": make_pbr_mat(
            "Glaze_Peacock_Green",
            (0.06, 0.28, 0.23),
            roughness=0.20,
            specular=0.68,
            coat_weight=0.84,
            coat_roughness=0.09,
            noise_scale=2.8,
            noise_strength=0.12,
        ),
        "glaze_yellow": make_pbr_mat(
            "Glaze_Imperial_Gold",
            (0.68, 0.48, 0.10),
            roughness=0.22,
            specular=0.68,
            coat_weight=0.84,
            coat_roughness=0.09,
        ),
        "timber_red": make_pbr_mat(
            "Polychrome_Archway_Red", (0.42, 0.11, 0.08), roughness=0.50, noise_scale=3.5, noise_strength=0.14
        ),
        "timber_dark": make_pbr_mat(
            "Timber_Door_Dark", (0.20, 0.08, 0.06), roughness=0.52, noise_scale=4.0, noise_strength=0.14
        ),
        "glass_dark": make_pbr_mat(
            "Window_Glass_Dark", (0.09, 0.12, 0.14), roughness=0.12, specular=0.88, coat_weight=0.55
        ),
        "bronze": make_pbr_mat(
            "Aviary_Copper_Mesh_Iron", (0.24, 0.17, 0.10), roughness=0.38, metallic=0.85, noise_scale=4.5, noise_strength=0.15
        ),
        "water_pool": make_pbr_mat(
            "Water_Canal", (0.04, 0.17, 0.18), roughness=0.08, specular=0.78, coat_weight=0.75, coat_roughness=0.05
        ),
        "rock_taihu": make_pbr_mat(
            "Rock_Taihu", (0.33, 0.31, 0.29), roughness=0.82, noise_scale=3.0, noise_strength=0.22
        ),
        "grass": make_pbr_mat(
            "Grass_Lawn", (0.14, 0.22, 0.08), roughness=0.88, noise_scale=2.0, noise_strength=0.20
        ),
        "pine": make_pbr_mat(
            "Cypress_Topiary", (0.07, 0.16, 0.07), roughness=0.78, noise_scale=2.4, noise_strength=0.20
        ),
        "willow": make_pbr_mat(
            "Willow_Foliage", (0.21, 0.28, 0.10), roughness=0.75, noise_scale=2.8, noise_strength=0.20
        ),
        "autumn": make_pbr_mat(
            "Autumn_Canopy", (0.57, 0.41, 0.08), roughness=0.74, noise_scale=2.5, noise_strength=0.20
        ),
        "bark": make_pbr_mat(
            "Tree_Bark", (0.20, 0.15, 0.10), roughness=0.88, noise_scale=4.0, noise_strength=0.22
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
        mat = (
            Matrix.Translation((cx, cy, cz))
            @ Euler((rot_x, rot_y, rot_z), "XYZ").to_matrix().to_4x4()
            @ Matrix.Diagonal((sx, sy, sz, 1.0))
        )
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

    def add_tube(self, pts, radius, segs, mk):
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
# 3. Roof Helper + Balustrades
# ---------------------------------------------------------------------------
def add_chinese_hip_roof(mg, cx, cy, z0, sx, sy, ridge_h, over=0.55, along_y=True, finials=True):
    """Curved Chinese glazed-tile hip/gable roof with yellow ridges and spire finials."""
    hx, hy = sx * 0.5 + over, sy * 0.5 + over
    if along_y:
        rx = 0.0
        ry = max(0.35, hy - hx * 0.72)
    else:
        rx = max(0.35, hx - hy * 0.72)
        ry = 0.0

    def prof_pt(p_bot, p_top, t):
        xy = p_bot.lerp(p_top, t)
        z_chord = p_bot.z + (p_top.z - p_bot.z) * t
        sag = -0.22 * math.sin(math.pi * t)
        if t < 0.08:
            sag += 0.08 * (1.0 - t / 0.08)
        return Vector((xy.x, xy.y, z_chord + sag))

    corner_bot = [
        Vector((cx - hx, cy - hy, z0)),
        Vector((cx + hx, cy - hy, z0)),
        Vector((cx + hx, cy + hy, z0)),
        Vector((cx - hx, cy + hy, z0)),
    ]
    if along_y:
        corner_top = [
            Vector((cx, cy - ry, z0 + ridge_h)),
            Vector((cx, cy - ry, z0 + ridge_h)),
            Vector((cx, cy + ry, z0 + ridge_h)),
            Vector((cx, cy + ry, z0 + ridge_h)),
        ]
    else:
        corner_top = [
            Vector((cx - rx, cy, z0 + ridge_h)),
            Vector((cx + rx, cy, z0 + ridge_h)),
            Vector((cx + rx, cy, z0 + ridge_h)),
            Vector((cx - rx, cy, z0 + ridge_h)),
        ]

    prev = len(mg.bm.faces)
    tiers = [0.0, 0.45, 1.0]
    rings = [[mg.bm.verts.new(prof_pt(corner_bot[i], corner_top[i], t)) for i in range(4)] for t in tiers]
    mg.bm.faces.new(rings[0][::-1])
    for r_i in range(len(rings) - 1):
        r0, r1 = rings[r_i], rings[r_i + 1]
        for s_i in range(4):
            s_j = (s_i + 1) % 4
            if r_i == len(rings) - 2 and ((along_y and s_i in (0, 2)) or (not along_y and s_i in (1, 3))):
                mg.bm.faces.new((r0[s_i], r0[s_j], r1[s_i]))
            else:
                mg.bm.faces.new((r0[s_i], r0[s_j], r1[s_j], r1[s_i]))
    mg._tag_new_faces(prev, "glaze_peacock")

    mg.add_box(cx, cy, z0 - 0.08, sx + over * 1.96, sy + over * 1.96, 0.16, "glaze_yellow")
    # Hip ridges & main ridge
    for s_i in range(4):
        pts_hip = [prof_pt(corner_bot[s_i], corner_top[s_i], t) + Vector((0, 0, 0.07)) for t in tiers]
        mg.add_tube(pts_hip, 0.075, 5, "glaze_yellow")
    if along_y:
        mg.add_box(cx, cy, z0 + ridge_h + 0.12, 0.22, ry * 2.0 + 0.25, 0.24, "glaze_yellow")
        if finials:
            for sgn in (-1, 1):
                mg.add_cyl(cx, cy + sgn * (ry + 0.06), z0 + ridge_h + 0.48, 0.18, 0.10, 0.65, 8, "glaze_yellow")
                mg.add_ico(cx, cy + sgn * (ry + 0.06), z0 + ridge_h + 0.88, 0.14, 0.14, 0.20, "glaze_yellow", subdiv=1)
    else:
        mg.add_box(cx, cy, z0 + ridge_h + 0.12, rx * 2.0 + 0.25, 0.22, 0.24, "glaze_yellow")
        if finials:
            for sgn in (-1, 1):
                mg.add_cyl(cx + sgn * (rx + 0.06), cy, z0 + ridge_h + 0.48, 0.18, 0.10, 0.65, 8, "glaze_yellow")


def add_balustrade_line(mg, p0, p1, z_base, h=0.88, step=1.35):
    v0, v1 = Vector((p0[0], p0[1], 0.0)), Vector((p1[0], p1[1], 0.0))
    d = v1 - v0
    length = d.length
    if length < 0.25:
        return
    u = d.normalized()
    ang = math.atan2(u.y, u.x)
    mid = (v0 + v1) * 0.5
    mg.add_box(mid.x, mid.y, z_base + 0.09, length, 0.24, 0.18, "marble_carved", rot_z=ang)
    mg.add_box(mid.x, mid.y, z_base + h - 0.08, length + 0.08, 0.26, 0.16, "marble_white", rot_z=ang)
    n_panels = max(1, int(round(length / step)))
    for i in range(n_panels + 1):
        p = v0.lerp(v1, i / n_panels)
        mg.add_box(p.x, p.y, z_base + h * 0.5, 0.24, 0.24, h, "marble_white", rot_z=ang)
        mg.add_ico(p.x, p.y, z_base + h + 0.10, 0.12, 0.12, 0.12, "marble_carved", subdiv=1)
        if i < n_panels:
            for kb in (0.28, 0.50, 0.72):
                pb = v0.lerp(v1, (i + kb) / n_panels)
                mg.add_cyl(pb.x, pb.y, z_base + h * 0.48, 0.06, 0.075, h - 0.26, 6, "marble_carved")


# ---------------------------------------------------------------------------
# 4. West Facade: Chinese 5-Roof Ceremonial Archway & Peacock Aviary (Plate 6)
# ---------------------------------------------------------------------------
def build_west_chinese_archway(mats):
    mg = MeshGroup("West_Chinese_5Roof_Archway", mats)

    # Central elevated stone plinth running north-south under archway (X = -3.8..+1.5, Y = -9.4..+9.4)
    mg.add_box(-1.1, 0.0, 0.22, 5.4, 18.8, 0.44, "marble_white")
    # Twin stepped thresholds in central portal bay
    mg.add_box(-3.95, 0.0, 0.14, 0.65, 3.80, 0.28, "marble_white")

    # 1. Central Tall Portal Bay (Y = -2.1..+2.1, Z = 0..9.2 m)
    for sy in (-1, 1):
        for sx in (-3.25, -0.75):
            mg.add_box(sx, sy * 2.05, 0.58, 0.85, 0.85, 0.72, "marble_carved")
            mg.add_box(sx, sy * 2.05, 3.80, 0.58, 0.58, 6.20, "marble_white")
            # Polychrome beam collar below bracket eaves
            mg.add_box(sx, sy * 2.05, 6.65, 0.68, 0.68, 0.36, "timber_red")
    # Central lintel, carved polychrome architrave & recessed carved wooden double doors (with open upper transom arch)
    mg.add_box(-2.00, 0.0, 6.55, 3.10, 4.30, 0.78, "timber_red")
    mg.add_box(-2.00, 0.0, 5.55, 2.80, 4.10, 0.65, "marble_carved")
    # Carved wooden double door leaves (dark timber with vertical frame stiles & gilt bosses)
    for sy_d in (-0.64, 0.64):
        mg.add_box(-2.45, sy_d, 1.92, 0.16, 1.22, 3.30, "timber_dark")
        for z_p in (0.95, 1.92, 2.95):
            mg.add_box(-2.54, sy_d, z_p, 0.06, 0.92, 0.68, "marble_carved")
    mg.add_box(-2.45, 0.0, 3.72, 0.16, 2.52, 0.24, "timber_dark")
    # Arched transom lattice above doors
    mg.add_box(-2.45, 0.0, 4.35, 0.08, 2.35, 1.05, "glass_dark")
    # Central marble door frame & arch over portal
    pts_a = []
    for k in range(11):
        ang = math.pi * k / 10.0
        pts_a.append((-3.15, math.cos(ang) * 1.45, 3.85 + math.sin(ang) * 1.45))
    mg.add_tube(pts_a, 0.18, 6, "marble_white")
    # Central raised Chinese roof (Z = 7.05 .. 9.35 m) + scrollwork cresting
    add_chinese_hip_roof(mg, -2.00, 0.0, 7.05, 3.40, 4.40, ridge_h=1.95, over=0.55, along_y=True, finials=True)
    mg.add_ico(-2.00, 0.0, 9.28, 0.20, 0.55, 0.32, "glaze_yellow", subdiv=1)

    # 2. Flanking Inner Peacock Aviary Bays (Y = +/-2.1 .. +/-6.1, Z = 0..7.5 m)
    for sy in (-1, 1):
        yc = sy * 4.10
        # Outer piers at Y = +/-6.1
        for sx in (-3.05, -0.75):
            mg.add_box(sx, sy * 6.05, 0.54, 0.78, 0.78, 0.64, "marble_carved")
            mg.add_box(sx, sy * 6.05, 3.15, 0.52, 0.52, 5.00, "marble_white")
            mg.add_box(sx, sy * 6.05, 5.35, 0.62, 0.62, 0.32, "timber_red")
        mg.add_box(-1.90, yc, 5.25, 2.80, 4.10, 0.65, "timber_red")
        # Arched dark aviary recess + fine copper-mesh aviary lattice cage!
        mg.add_box(-1.35, yc, 2.45, 0.16, 3.10, 4.10, "glass_dark")
        # Copper-mesh lattice grid on west plane X = -2.35
        for ky in (-1.2, -0.7, -0.2, 0.3, 0.8, 1.3):
            mg.add_box(-2.35, yc + ky, 2.45, 0.05, 0.045, 3.70, "bronze")
        for kz in (1.1, 1.8, 2.5, 3.2, 3.9):
            mg.add_box(-2.35, yc, kz, 0.05, 2.85, 0.045, "bronze")
        # Arched marble ring over aviary bay
        pts_av = []
        for k in range(9):
            ang = math.pi * k / 8.0
            pts_av.append((-2.50, yc + math.cos(ang) * 1.40, 3.20 + math.sin(ang) * 1.25))
        mg.add_tube(pts_av, 0.15, 6, "marble_white")
        # Carved Lotus-Basin Marble Pedestal & Crouching Guardian Lion in front of cage (Plate 6!)
        mg.add_cyl(-2.75, yc, 0.62, 0.58, 0.72, 0.45, 12, "marble_carved")
        mg.add_cyl(-2.75, yc, 0.92, 0.68, 0.45, 0.25, 12, "marble_white")
        mg.add_box(-2.75, yc, 1.32, 0.68, 0.50, 0.52, "marble_carved")
        mg.add_ico(-2.90, yc, 1.72, 0.26, 0.24, 0.28, "marble_white", subdiv=1)

        # Medium stepped Chinese roof over each aviary bay (Z = 5.65 .. 7.55 m)
        add_chinese_hip_roof(mg, -1.90, yc, 5.65, 3.00, 4.10, ridge_h=1.45, over=0.50, along_y=True, finials=True)

    # 3. Outer Lower End Porch Bays (Y = +/-6.1 .. +/-9.2, Z = 0..5.7 m)
    for sy in (-1, 1):
        yc = sy * 7.65
        for sx in (-2.95, -0.75):
            mg.add_box(sx, sy * 9.10, 0.48, 0.72, 0.72, 0.54, "marble_carved")
            mg.add_box(sx, sy * 9.10, 2.35, 0.48, 0.48, 3.60, "marble_white")
        mg.add_box(-1.85, yc, 3.98, 2.65, 3.15, 0.55, "timber_red")
        add_chinese_hip_roof(mg, -1.85, yc, 4.30, 2.80, 3.15, ridge_h=1.15, over=0.45, along_y=True, finials=True)

    mg.finalize()


# ---------------------------------------------------------------------------
# 5. East Facade: Concave Baroque Triumphal Arch & Twin Vase Fountain Niches (Plate 7 + Child 1870s)
# ---------------------------------------------------------------------------
def build_east_baroque_facade(mats):
    mg = MeshGroup("East_Baroque_Triumphal_Arch", mats)

    # Concave Baroque white-marble curtain wall opening eastward (+X)
    # Central bay sits near X = +0.8, curving cleanly forward toward +X at the NE & SE corner pier pavilions (X = +3.2..+4.8, Y = +/-7.6)
    n_seg = 12
    cy_radius = 16.5
    cx_center = 17.5  # Center far to the east (+X), so west arc points lie near X = 17.5 - 16.5 = +1.0!
    arc_pts = []
    for i in range(n_seg + 1):
        ang = math.radians(150.0 + 60.0 * i / n_seg)  # 150..210 deg around +pi (which points -X -> concave toward +X!)
        px = cx_center + cy_radius * math.cos(ang)
        py = cy_radius * math.sin(ang)
        arc_pts.append(Vector((px, py, 0.0)))

    for i in range(n_seg):
        p0, p1 = arc_pts[i], arc_pts[i + 1]
        d = p1 - p0
        u = d.normalized()
        ang = math.atan2(u.y, u.x)
        mid = (p0 + p1) * 0.5
        if abs(mid.y) < 1.38:
            # Leave central portal archway cleanly OPEN below Z = 3.95 m! Only build arch spandrel wall above!
            mg.add_box(mid.x, mid.y, 4.92, d.length + 0.16, 1.35, 1.96, "marble_white", rot_z=ang)
        else:
            mg.add_box(mid.x, mid.y, 2.95, d.length + 0.16, 1.35, 5.90, "marble_white", rot_z=ang)
        mg.add_box(mid.x, mid.y, 6.02, d.length + 0.24, 1.65, 0.36, "marble_carved", rot_z=ang)

    # Central Semicircular Arched Portal facing East (+X) at X = +1.15, Y = 0
    # Dark glazed backdrop recessed behind ornate wrought-iron filigree double gates (Plate 7!)
    mg.add_box(1.10, 0.0, 2.05, 0.16, 2.55, 3.65, "glass_dark")
    for ky in (-0.95, -0.48, 0.0, 0.48, 0.95):
        mg.add_box(1.52, ky, 2.00, 0.08, 0.05, 3.55, "bronze")
    for kz in (0.85, 1.75, 2.65, 3.55):
        mg.add_box(1.52, 0.0, kz, 0.08, 2.40, 0.05, "bronze")
    # Scalloped beaded Baroque archivolt & pilasters framing central portal (Thomas Child 1870s!)
    for sy in (-1, 1):
        mg.add_box(1.55, sy * 1.75, 2.95, 0.72, 0.75, 5.85, "marble_white")
        mg.add_box(1.62, sy * 1.75, 5.55, 0.88, 0.92, 0.42, "marble_carved")
    pts_ea = []
    for k in range(11):
        ang = math.pi * k / 10.0
        pts_ea.append((1.65, math.cos(ang) * 1.48, 3.80 + math.sin(ang) * 1.48))
    mg.add_tube(pts_ea, 0.24, 8, "marble_carved")
    # Soaring undulating S-scroll pediment & seashell crown above central arch (Z = 5.8 .. 8.1 m)
    mg.add_cyl(1.65, 0.0, 6.45, 0.92, 0.92, 0.36, 12, "marble_carved", rot_y=math.pi / 2)
    mg.add_cyl(1.65, 0.0, 7.65, 0.65, 0.65, 0.26, 10, "marble_white", rot_y=math.pi / 2)
    for sy in (-1, 1):
        mg.add_tube([(1.65, sy * 1.75, 6.25), (1.65, sy * 0.95, 6.65), (1.65, sy * 0.45, 7.35)], 0.16, 6, "marble_carved")

    # Twin Deep Shell-Dome Fountain Vase Niches at Y = +/-4.1 (Thomas Child 1870s!)
    for sy in (-1, 1):
        nx, ny = 2.05, sy * 4.10
        ang_n = -sy * 0.22
        mg.add_box(nx, ny, 2.85, 0.55, 1.95, 4.95, "marble_carved", rot_z=ang_n)
        # Wide scalloped fountain basin below niche
        mg.add_cyl(nx + 0.55, ny, 1.05, 0.92, 0.55, 0.48, 12, "marble_white")
        # Tall 3-tier Baroque carved fountain vase inside niche
        mg.add_cyl(nx + 0.38, ny, 1.85, 0.42, 0.28, 0.90, 10, "marble_carved")
        mg.add_cyl(nx + 0.38, ny, 2.55, 0.36, 0.48, 0.65, 10, "marble_white")
        mg.add_cyl(nx + 0.38, ny, 3.20, 0.26, 0.16, 0.65, 8, "marble_carved")
        # Scalloped shell dome hood above niche
        mg.add_cyl(nx + 0.15, ny, 4.15, 0.85, 0.85, 0.36, 12, "marble_white", rot_y=math.pi / 2, rot_z=ang_n)
        # Corinthian pilasters flanking each niche
        mg.add_box(nx + 0.48, ny + sy * 1.35, 2.95, 0.65, 0.65, 5.85, "marble_white", rot_z=ang_n)

    # NE & SE Projecting Corner Pier Pavilions with coupled Corinthian columns (Plate 7!)
    for sy in (-1, 1):
        px, py = 3.65, sy * 7.65
        mg.add_box(px, py, 2.95, 2.20, 2.20, 5.90, "marble_white")
        mg.add_box(px, py, 6.02, 2.50, 2.50, 0.38, "marble_carved")
        for dx, dy in [(1.12, -0.72), (1.12, 0.72), (0.65, sy * 1.12)]:
            mg.add_cyl(px + dx, py + dy, 3.05, 0.22, 0.18, 5.35, 10, "marble_white")
            mg.add_box(px + dx, py + dy, 5.78, 0.48, 0.48, 0.34, "marble_carved")

    # Continuous Curved Rooftop White-Marble Vase Balustrade + 10 Tall Spire Finials (Plate 7!)
    for i in range(n_seg):
        p0 = arc_pts[i] + Vector((0.35, 0, 0))
        p1 = arc_pts[i + 1] + Vector((0.35, 0, 0))
        add_balustrade_line(mg, (p0.x, p0.y), (p1.x, p1.y), 6.20, h=0.88, step=1.25)
    for i in range(0, n_seg + 1, 2):
        pf = arc_pts[i] + Vector((0.35, 0, 0))
        mg.add_cyl(pf.x, pf.y, 7.45, 0.18, 0.08, 0.72, 6, "marble_carved")
    for sy in (-1, 1):
        add_balustrade_line(mg, (3.2, sy * 8.6), (4.7, sy * 8.6), 6.20, h=0.88, step=1.20)
        for dy in (-0.8, 0.8):
            mg.add_cyl(4.65, sy * (7.65 + dy), 7.45, 0.18, 0.08, 0.72, 6, "marble_carved")

    mg.finalize()


# ---------------------------------------------------------------------------
# 6. Side Pavilions, Medallion Garden Wall, East Canal Bridge & Topiary Park
# ---------------------------------------------------------------------------
def build_environment(mats):
    env = MeshGroup("Ground_Side_Pavilions_And_Bridge", mats)

    # 1. West Courtyard & East Canal Park Ground (X = -32..+32, Y = -24..+24)
    # West half (X = -32..+14.5) is DRY stone plaza & parterres; East canal lies cleanly at X = +14.5..+20.5!
    env.add_box(-8.5, 0.0, -0.25, 46.5, 48.0, 0.50, "paving_light")
    env.add_box(26.5, 0.0, -0.25, 13.0, 48.0, 0.50, "paving_light")
    # Outer lawns
    env.add_box(0.0, 38.0, -0.40, 110.0, 28.0, 0.40, "grass")
    env.add_box(0.0, -38.0, -0.40, 110.0, 28.0, 0.40, "grass")
    env.add_box(-50.0, 0.0, -0.40, 38.0, 98.0, 0.40, "grass")
    env.add_box(50.0, 0.0, -0.40, 38.0, 98.0, 0.40, "grass")

    # Clipped courtyard paving joints (strictly inside West plaza X = -30..+14)
    for px in range(-28, 14, 4):
        env.add_box(float(px), 0.0, 0.012, 0.07, 44.0, 0.016, "paving_dark")
    for py in range(-20, 22, 4):
        env.add_box(-8.0, float(py), 0.012, 42.0, 0.07, 0.016, "paving_dark")

    # West Semicircular Stone Apron (flat stone tiles with crisp curb border) & Central Axial Promenade (Plate 6 foreground!)
    for i_a in range(10):
        a0 = math.radians(90.0 + 180.0 * i_a / 10.0)
        a1 = math.radians(90.0 + 180.0 * (i_a + 1) / 10.0)
        p0 = Vector((-3.5 + 5.5 * math.cos(a0), 5.5 * math.sin(a0)))
        p1 = Vector((-3.5 + 5.5 * math.cos(a1), 5.5 * math.sin(a1)))
        mid = (p0 + p1) * 0.5
        d = p1 - p0
        env.add_box(mid.x, mid.y, 0.045, d.length + 0.14, 0.26, 0.07, "paving_dark", rot_z=math.atan2(d.y, d.x))
    env.add_box(-6.0, 0.0, 0.02, 5.5, 9.6, 0.04, "paving_light")
    env.add_box(-16.0, 0.0, 0.03, 25.0, 3.6, 0.06, "paving_light")
    env.add_box(-16.0, -1.9, 0.045, 25.0, 0.22, 0.08, "paving_dark")
    env.add_box(-16.0, 1.9, 0.045, 25.0, 0.22, 0.08, "paving_dark")

    # Symmetrical Formal West Parterre Beds + Clipped Tiered Conical Cypresses (Plate 6!)
    rng = random.Random(1762)
    for sy in (-1, 1):
        env.add_box(-16.5, sy * 8.2, 0.08, 18.0, 9.2, 0.16, "marble_white")
        env.add_box(-16.5, sy * 8.2, 0.12, 17.2, 8.4, 0.14, "grass")
        for cx, cy_off, h in [(-9.5, 4.8, 3.4), (-13.5, 5.6, 3.8), (-18.5, 5.8, 4.0), (-23.5, 5.6, 3.6),
                              (-11.5, 10.2, 4.2), (-16.5, 10.5, 4.4), (-21.5, 10.2, 4.0)]:
            env.add_cyl(cx, sy * cy_off, 0.45, 0.15, 0.11, 0.90, 6, "bark")
            env.add_cyl(cx, sy * cy_off, 0.80 + h * 0.45, 0.95, 0.10, h, 8, "pine")

    # 2. North 3-Bay Side Pavilion + Circular Medallion Garden Wall (Plate 6 left!)
    nx_p, ny_p = -8.5, 12.6
    env.add_box(nx_p, ny_p, 0.24, 9.4, 5.8, 0.48, "marble_white")
    env.add_box(nx_p, ny_p, 2.05, 8.8, 5.2, 3.20, "brick_gray")
    env.add_box(nx_p, ny_p, 3.72, 9.2, 5.6, 0.24, "marble_white")
    for bx in (-2.6, 0.0, 2.6):
        env.add_box(nx_p + bx, ny_p - 2.63, 2.05, 1.45, 0.08, 2.05, "glass_dark")
        env.add_box(nx_p + bx, ny_p - 2.66, 2.05, 1.65, 0.14, 2.25, "marble_white")
    add_chinese_hip_roof(env, nx_p, ny_p, 3.84, 9.0, 5.4, ridge_h=1.95, over=0.50, along_y=False, finials=True)
    # West garden medallion wall connecting to North pavilion (Plate 6 far left!)
    env.add_box(-19.5, 14.5, 1.50, 14.0, 0.55, 3.00, "brick_gray")
    env.add_box(-19.5, 14.5, 3.08, 14.3, 0.78, 0.24, "marble_white")
    for mx in (-15.5, -19.5, -23.5):
        env.add_cyl(mx, 14.18, 1.65, 0.78, 0.78, 0.14, 12, "marble_carved", rot_x=math.pi / 2)

    # South courtyard low boundary wall & Taihu rockeries
    env.add_box(-15.5, -14.8, 1.35, 22.0, 0.55, 2.70, "brick_gray")
    env.add_box(-15.5, -14.8, 2.78, 22.4, 0.78, 0.24, "marble_white")
    for rx, ry, rs in [(-7.5, -12.8, 1.3), (-11.0, -13.2, 1.1), (-24.5, -12.5, 1.4)]:
        env.add_ico(rx, ry, 0.58 * rs, 1.30 * rs, 1.00 * rs, 0.85 * rs, "rock_taihu", subdiv=1)

    # 3. East Garden Canal & Carved White-Marble Balustraded Bridge (Plate 7!)
    # Canal spans X = +14.5..+20.5, water at Z = -0.85 m, flanked by masonry quay embankments
    env.add_box(17.5, 0.0, -0.88, 5.8, 48.0, 0.12, "water_pool")
    env.add_box(14.6, 0.0, -0.45, 0.50, 48.0, 1.00, "stone_wall")
    env.add_box(20.4, 0.0, -0.45, 0.50, 48.0, 1.00, "stone_wall")
    # Marble bridge across canal at Y = -1.9..+1.9
    env.add_box(17.5, 0.0, 0.16, 7.2, 3.8, 0.42, "marble_white")
    add_balustrade_line(env, (13.8, -1.85), (21.2, -1.85), 0.37, h=0.88, step=1.25)
    add_balustrade_line(env, (13.8, 1.85), (21.2, 1.85), 0.37, h=0.88, step=1.25)
    # East wing garden walls & manicured cypresses flanking Baroque arch (Plate 7!)
    for sy in (-1, 1):
        env.add_box(8.5, sy * 11.5, 1.45, 10.5, 0.55, 2.90, "marble_white")
        for cx in (6.5, 9.5, 12.2):
            env.add_cyl(cx, sy * 5.2, 0.45, 0.15, 0.11, 0.90, 6, "bark")
            env.add_cyl(cx, sy * 5.2, 2.55, 0.90, 0.10, 3.60, 8, "pine")

    # Framing large deciduous & autumn garden trees on outer perimeter (without blocking Hero!)
    for tx, ty, sc, mk in [
        (-26.5, 16.5, 1.25, "autumn"), (-14.5, 18.5, 1.30, "pine"), (-3.0, 18.0, 1.35, "willow"),
        (8.0, 16.5, 1.30, "autumn"), (8.0, -16.5, 1.30, "pine"), (1.5, -19.5, 1.25, "willow"),
        (-26.5, -16.5, 1.20, "autumn"), (24.5, 13.0, 1.25, "pine"), (24.5, -13.0, 1.25, "autumn"),
    ]:
        th = 4.4 * sc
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
    bd.add_box(0.0, 0.0, -0.60, 520.0, 480.0, 0.24, "grass")
    rng = random.Random(1762)
    for k in range(44):
        bx = 30.0 + rng.uniform(0.0, 16.0)
        by = -64.0 + k * 2.9 + rng.uniform(-0.6, 0.6)
        sc = rng.uniform(1.3, 2.0)
        mk = rng.choice(["pine", "pine", "willow", "autumn"])
        bd.add_cyl(bx, by, 2.4 * sc, 0.28 * sc, 0.16 * sc, 4.8 * sc, 6, "bark")
        bd.add_ico(bx, by, 5.2 * sc, 2.8 * sc, 2.8 * sc, 2.3 * sc, mk, subdiv=2)
    for sy in (-1, 1):
        for k in range(20):
            bx = -28.0 + k * 3.0
            by = sy * (24.0 + rng.uniform(0.0, 14.0))
            sc = rng.uniform(1.2, 1.8)
            mk = rng.choice(["pine", "willow", "autumn"])
            bd.add_cyl(bx, by, 2.2 * sc, 0.26 * sc, 0.16 * sc, 4.4 * sc, 6, "bark")
            bd.add_ico(bx, by, 4.8 * sc, 2.5 * sc, 2.5 * sc, 2.1 * sc, mk, subdiv=2)
    return bd.finalize()


# ---------------------------------------------------------------------------
# 7. Lighting, Cameras, GLB Export & Rendering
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
    sky.sun_elevation = math.radians(22.0)
    sky.sun_rotation = math.radians(215.0)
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

    build_west_chinese_archway(mats)
    build_east_baroque_facade(mats)
    build_environment(mats)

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

    # Elevated WSW 3/4 view echoing Plate 6 framing the 5-roof Chinese ceremonial archway,
    # aviaries + lotus-basin lions, north 3-bay side pavilion, semicircular forecourt & cypress parterres
    cam_hero = add_camera("Cam_Hero", (-38.0, -14.0, 11.5), (-4.0, 1.5, 3.2), lens=29.0)
    scene.camera = cam_hero
    tmp_hero = RENDERS_DIR / "_tmp_hero.png"
    scene.render.filepath = str(tmp_hero)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_hero, RENDERS_DIR / "yangquelong-hero.webp", quality=90)

    bpy.data.objects.remove(backdrop, do_unlink=True)
    setup_studio_world()
    setup_cycles(samples=28)
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1200

    # 1) Front view (from West looking East squarely at the 5-roof Chinese archway - Plate 6)
    cam_front = add_camera("Cam_Front", (-72.0, 1.0, 5.2), (0.0, 1.0, 4.8), ortho_scale=38.0)
    scene.camera = cam_front
    tmp_front = RENDERS_DIR / "_tmp_front.png"
    scene.render.filepath = str(tmp_front)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_front, RENDERS_DIR / "yangquelong-front.webp", quality=88, bg_hex=(242, 239, 233))

    # 2) Side view (from East looking West squarely at the Concave Baroque Triumphal Arch - Plate 7!)
    cam_side = add_camera("Cam_Side", (72.0, 0.0, 5.2), (0.0, 0.0, 4.8), ortho_scale=36.0)
    scene.camera = cam_side
    tmp_side = RENDERS_DIR / "_tmp_side.png"
    scene.render.filepath = str(tmp_side)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_side, RENDERS_DIR / "yangquelong-side.webp", quality=88, bg_hex=(242, 239, 233))

    # 3) Oblique studio overview showing BOTH West Chinese archway & East Baroque concave arch + bridge!
    cam_obl = add_camera("Cam_Oblique", (36.0, -44.0, 36.0), (0.0, 0.0, 3.2), ortho_scale=64.0)
    scene.camera = cam_obl
    tmp_obl = RENDERS_DIR / "_tmp_oblique.png"
    scene.render.filepath = str(tmp_obl)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_obl, RENDERS_DIR / "yangquelong-oblique.webp", quality=88, bg_hex=(242, 239, 233))

    print("[DONE] Yangquelong 3D assets rendered successfully!", flush=True)


if __name__ == "__main__":
    main()
