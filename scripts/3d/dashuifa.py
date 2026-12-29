"""
Blender 5.3.1 Full-Environment Parametric Restoration Script
Scene: 长春园 · 大水法 (Dashuifa / The Great Fountain, Xiyang Lou)
Historical Basis:
  - 1786 Imperial Copperplate Engraving 《圆明园西洋楼二十景》 Plate 15 (大水法正面)
  - c. 1920s-1930s Yadong Yinhuaji ruins photograph (carved chain-link basin rim, festoon piers,
    cascade niche, and ruins of Yuanyingguan terrace behind)
Outputs (defaults to public/models/dashuifa.glb & public/images/3d/dashuifa-*.webp, or --out-dir):
  - dashuifa.glb (uncompressed core glTF 2.0, metric Y-up, <= 5.5 MB)
  - dashuifa-hero.webp    (2940x1912, golden autumn afternoon 3/4 view)
  - dashuifa-front.webp   (1920x1200, #F2EFE9 studio ortho - South elevation)
  - dashuifa-side.webp    (1920x1200, #F2EFE9 studio ortho - West elevation)
  - dashuifa-oblique.webp (1920x1200, #F2EFE9 studio oblique overview)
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
    parser = argparse.ArgumentParser(description="Build Dashuifa 3D scene")
    parser.add_argument("--out-dir", type=str, default=None, help="Custom output directory")
    parser.add_argument("--glb-only", action="store_true", help="Export GLB without rendering views")
    parser.add_argument("--samples", type=int, default=40, help="Cycles hero render samples")
    return parser.parse_args(argv)


ARGS = parse_args()
if ARGS.out_dir:
    OUT_DIR = Path(ARGS.out_dir).resolve()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    GLB_PATH = OUT_DIR / "dashuifa.glb"
    RENDERS_DIR = OUT_DIR / "renders"
    RENDERS_DIR.mkdir(parents=True, exist_ok=True)
else:
    GLB_PATH = ROOT / "public" / "models" / "dashuifa.glb"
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
        "marble_white": make_textured_pbr_mat(
            "Marble_White", "marble_white", rough=0.42, normal_strength=0.90
        ),
        "marble_carved": make_textured_pbr_mat(
            "Marble_Carved", "marble_aged", rough=0.50, normal_strength=1.15
        ),
        "stone_rustic": make_textured_pbr_mat(
            "Stone_Masonry_Backing", "stone_revetment", rough=0.72, normal_strength=1.25
        ),
        "brick_gray": make_textured_pbr_mat(
            "Brick_Garden_Wall", "gray_brick_wall", rough=0.80, normal_strength=1.05
        ),
        "paving_light": make_textured_pbr_mat(
            "Paving_Limestone", "imperial_road", rough=0.66, normal_strength=1.05
        ),
        "paving_dark": make_textured_pbr_mat(
            "Paving_Joint_Dark", "courtyard_brick", rough=0.80, normal_strength=1.10
        ),
        "bronze": make_textured_pbr_mat(
            "Sculpture_Bronze", "bronze_patina", rough=0.35, metallic=0.84, normal_strength=1.05
        ),
        "water_pool": make_solid_pbr_mat(
            "Water_Pool", (0.04, 0.18, 0.18), roughness=0.07, specular=0.78, coat_weight=0.78, coat_roughness=0.04
        ),
        "water_jet": make_solid_pbr_mat(
            "Water_Jet", (0.83, 0.92, 0.95), roughness=0.14, alpha=0.70, transmission=0.35
        ),
        "rock_taihu": make_textured_pbr_mat(
            "Rock_Taihu", "rock_taihu", rough=0.82, normal_strength=1.40
        ),
        "grass": make_textured_pbr_mat(
            "Grass_Lawn", "grass_ground", rough=0.90, normal_strength=1.05
        ),
        "pine": make_textured_pbr_mat(
            "Pine_Xianfa", "pine_bough", rough=0.84, normal_strength=1.0, alpha_clip=True, double_sided=True
        ),
        "willow": make_textured_pbr_mat(
            "Willow_Foliage", "willow_bough", rough=0.82, normal_strength=0.90, alpha_clip=True, double_sided=True
        ),
        "autumn": make_textured_pbr_mat(
            "Autumn_Canopy", "ginkgo_bough", rough=0.78, normal_strength=0.90, alpha_clip=True, double_sided=True
        ),
        "bark": make_textured_pbr_mat(
            "Tree_Bark", "tree_bark", rough=0.92, normal_strength=1.35, has_rough=False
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
        self.uv_layer = self.bm.loops.layers.uv.new("UVMap")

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
# 3. Baroque Waterfall Grotto Niche & Stepped S-Scroll Cascade Wings (Plate 15)
# ---------------------------------------------------------------------------
def build_grotto_backdrop(mats):
    mg = MeshGroup("Bldg_Grotto_Arch_And_Cascades", mats)
    yg = 7.4  # North backdrop wall plane (South face at Y ~ 6.4..7.2)

    # Central monumental Baroque arched grotto structure (X = -3.4..3.4, Z = 0..8.8 m)
    mg.add_box(0.0, yg + 1.0, 4.10, 7.20, 2.40, 8.20, "stone_rustic")
    # Recessed deep waterfall grotto cavity (framed cleanly in white marble)
    mg.add_box(0.0, yg + 0.15, 3.60, 4.00, 1.30, 6.20, "stone_rustic")
    # Flanking marble pilaster piers around central grotto opening
    for sx in (-1, 1):
        mg.add_box(sx * 2.55, yg - 0.15, 3.85, 1.25, 0.95, 7.70, "marble_white")
        mg.add_box(sx * 2.55, yg - 0.45, 7.65, 1.50, 1.15, 0.36, "marble_carved")
        mg.add_box(sx * 2.55, yg - 0.45, 0.35, 1.55, 1.20, 0.70, "marble_carved")

    # Semicircular beaded Baroque arch over central waterfall opening (R = 2.25 m)
    pts_arch = []
    for k in range(13):
        ang = math.pi * k / 12.0
        pts_arch.append((math.cos(ang) * 2.25, yg - 0.25, 5.45 + math.sin(ang) * 2.25))
    mg.add_tube(pts_arch, 0.28, 8, "marble_white")
    # Outer scrolled archivolt & soaring radial scalloped seashell crest (Plate 15!)
    pts_outer = []
    for k in range(13):
        ang = math.pi * k / 12.0
        pts_outer.append((math.cos(ang) * 2.85, yg - 0.22, 6.05 + math.sin(ang) * 2.85))
    mg.add_tube(pts_outer, 0.24, 7, "marble_carved")
    # Solid tympanum behind shell crest + radiating shell flutes (Z = 8.4..12.6 m)
    mg.add_cyl(0.0, yg + 0.05, 8.65, 2.35, 2.35, 0.65, 16, "marble_white", rot_x=math.pi / 2)
    mg.add_cyl(0.0, yg - 0.20, 10.65, 1.55, 1.55, 0.45, 14, "marble_carved", rot_x=math.pi / 2)
    for k in range(7):
        ang = math.radians(30 + k * 20)
        rx = math.cos(ang) * 1.45
        rz = math.sin(ang) * 1.45
        mg.add_tube([(0.0, yg - 0.35, 9.85), (rx, yg - 0.32, 10.65 + rz * 0.85)], 0.12, 6, "marble_white")
    # Top crest scroll finial
    mg.add_ico(0.0, yg - 0.20, 12.35, 0.55, 0.32, 0.52, "marble_white", subdiv=1)

    # 7-tier stepped waterfall cascade inside central arched grotto!
    for i in range(7):
        t = i / 6.0
        zc = 5.45 - t * 4.55
        yc = yg - 0.15 - t * 1.55
        mg.add_box(0.0, yc, zc, 3.30, 0.65, 0.32, "marble_carved")
        mg.add_box(0.0, yc - 0.12, zc + 0.16, 2.95, 0.55, 0.14, "water_jet")

    # Twin Tall Rectangular Marble Piers + Sculpted Urn Finials (X = +/-4.65, Z = 0..10.3 m, 1920s photo!)
    for sx in (-1, 1):
        px = sx * 4.65
        mg.add_box(px, yg - 0.20, 3.70, 1.95, 1.55, 7.40, "marble_white")
        # Festoon niche on front face of each pier (directly visible in 1920s photo!)
        mg.add_box(px, yg - 0.96, 3.60, 1.10, 0.22, 4.60, "marble_carved")
        mg.add_box(px, yg - 1.04, 4.20, 0.42, 0.16, 2.40, "marble_white")
        mg.add_box(px, yg - 0.20, 7.52, 2.25, 1.85, 0.36, "marble_white")
        # Tall Baroque stone urn crowning each pier
        mg.add_box(px, yg - 0.20, 8.05, 1.25, 1.25, 0.72, "marble_carved")
        mg.add_cyl(px, yg - 0.20, 8.95, 0.38, 0.58, 1.05, 10, "marble_white")
        mg.add_cyl(px, yg - 0.20, 9.75, 0.58, 0.24, 0.58, 10, "marble_carved")
        mg.add_ico(px, yg - 0.20, 10.22, 0.26, 0.26, 0.34, "marble_white", subdiv=1)

        # Sweeping Stepped S-Scroll Wing Cascade Walls curving outward & forward (X = +/-5.6..+/-11.8)
        n_wing = 6
        for j in range(n_wing):
            tw = j / (n_wing - 1)
            wx = sx * (5.95 + tw * 5.65)
            wy = (yg - 0.20) - tw * 3.15
            wh = 5.45 - tw * 3.45
            mg.add_box(wx, wy, wh * 0.5, 1.15, 1.35, wh, "marble_white")
            mg.add_box(wx, wy - 0.10, wh + 0.14, 1.28, 1.50, 0.28, "marble_carved")
            # Stepped cascade scroll medallion & water spill sheet along stepped wing
            if j % 2 == 0:
                mg.add_cyl(wx, wy - 0.70, wh * 0.62, 0.38, 0.38, 0.22, 10, "marble_carved", rot_x=math.pi / 2)
                mg.add_box(wx, wy - 0.88, wh * 0.45, 0.55, 0.24, wh * 0.82, "water_jet")
        # Outer S-scroll volute terminal pedestal at X = +/-11.8, Y = 3.8
        mg.add_cyl(sx * 11.85, yg - 3.60, 1.05, 0.78, 0.78, 1.20, 10, "marble_carved", rot_y=math.pi / 2)
        mg.add_box(sx * 12.10, yg - 3.60, 0.42, 1.50, 1.50, 0.84, "marble_white")

    mg.finalize()


# ---------------------------------------------------------------------------
# 4. Lobed Chrysanthemum Basin & Bronze "Hounds Chasing a Stag" (菊花式水池)
# ---------------------------------------------------------------------------
def lobed_main_point(th, rx=9.4, ry=4.7):
    """Multi-lobed Baroque scalloped chrysanthemum basin curve matching 1920s photo & Plate 15."""
    lobe = 1.0 + 0.12 * math.cos(8.0 * th) - 0.06 * math.cos(2.0 * th)
    return rx * lobe * math.cos(th), ry * lobe * math.sin(th)


def build_main_fountain_basin(mats):
    mg = MeshGroup("Bldg_Chrysanthemum_Basin", mats)
    cy = 0.6

    # Outer molded marble basin wall (multi-lobed Baroque curve!) + water strictly below rim (coping 0.92, water 0.58)
    n_pts = 64
    v_bi, v_bo, v_ti, v_to = [], [], [], []
    w_verts = []
    prev = len(mg.bm.faces)
    for k in range(n_pts):
        th = 2.0 * math.pi * k / n_pts
        xi, yi = lobed_main_point(th, rx=8.85, ry=4.30)
        xo, yo = lobed_main_point(th, rx=9.45, ry=4.85)
        v_bi.append(mg.bm.verts.new((xi, cy + yi, 0.04)))
        v_bo.append(mg.bm.verts.new((xo, cy + yo, 0.04)))
        v_ti.append(mg.bm.verts.new((xi, cy + yi, 0.92)))
        v_to.append(mg.bm.verts.new((xo, cy + yo, 0.92)))
        w_verts.append(mg.bm.verts.new((xi * 0.995, cy + yi * 0.995, 0.58)))
    for k in range(n_pts):
        k2 = (k + 1) % n_pts
        mg.bm.faces.new((v_bo[k], v_bo[k2], v_to[k2], v_to[k]))
        mg.bm.faces.new((v_to[k], v_to[k2], v_ti[k2], v_ti[k]))
        mg.bm.faces.new((v_ti[k], v_ti[k2], v_bi[k2], v_bi[k]))
    mg._tag_new_faces(prev, "marble_white")

    prev_w = len(mg.bm.faces)
    mg.bm.faces.new(w_verts)
    mg._tag_new_faces(prev_w, "water_pool")

    # Carved front plinth frieze & oval relief discs along South edge of basin (1920s photo!)
    for bx in range(-7, 8, 2):
        mg.add_box(float(bx), cy - 4.75, 0.55, 1.45, 0.25, 0.42, "marble_carved")

    # Central Taihu rock island + Bronze Sika Stag (梅花鹿) spouting antler water fan!
    mg.add_ico(0.0, cy + 0.1, 0.72, 1.65, 1.35, 0.65, "rock_taihu", subdiv=2)
    # Stylized bronze stag body, neck, head & branching antlers
    mg.add_box(0.0, cy + 0.1, 1.85, 1.45, 0.62, 0.68, "bronze")
    for lx, ly in [(-0.48, -0.18), (-0.48, 0.18), (0.48, -0.18), (0.48, 0.18)]:
        mg.add_cyl(lx, cy + 0.1 + ly, 1.30, 0.08, 0.06, 0.85, 6, "bronze")
    mg.add_cyl(0.58, cy + 0.1, 2.38, 0.20, 0.14, 0.75, 8, "bronze", rot_y=0.45)
    mg.add_ico(0.82, cy + 0.1, 2.75, 0.26, 0.16, 0.18, "bronze", subdiv=1)
    for sy in (-1, 1):
        mg.add_tube([(0.72, cy + 0.1 + sy * 0.10, 2.86), (0.62, cy + 0.1 + sy * 0.34, 3.45), (0.50, cy + 0.1 + sy * 0.52, 3.92)], 0.045, 5, "bronze")

    # Tall upward stag antler fountain plume (8 radiating crystal jets)
    mg.add_cyl(0.0, cy + 0.1, 4.45, 0.12, 0.05, 3.60, 8, "water_jet")
    for a_i in range(8):
        th = 2.0 * math.pi * a_i / 8.0
        p0 = Vector((0.45, cy + 0.1, 3.05))
        p2 = Vector((math.cos(th) * 2.2, cy + 0.1 + math.sin(th) * 1.4, 0.58))
        p1 = (p0 + p2) * 0.5 + Vector((0.0, 0.0, 2.35))
        pts = [(1 - t) ** 2 * p0 + 2 * (1 - t) * t * p1 + t ** 2 * p2 for t in (i / 6.0 for i in range(7))]
        mg.add_tube(pts, 0.042, 5, "water_jet")

    # 10 Bronze Hunting Hounds (5 East, 5 West) on plinths inside the basin spouting water inward!
    hound_pts = [
        (-5.6, -1.6), (-4.4, 0.4), (-3.6, 2.2), (-6.2, 1.4), (-2.6, -2.0),
        (5.6, -1.6), (4.4, 0.4), (3.6, 2.2), (6.2, 1.4), (2.6, -2.0),
    ]
    for hx, hy_off in hound_pts:
        hy = cy + hy_off
        ang = math.atan2((cy + 0.1) - hy, -hx)
        mg.add_ico(hx, hy, 0.56, 0.45, 0.36, 0.30, "rock_taihu", subdiv=1)
        mg.add_box(hx, hy, 0.98, 0.68, 0.28, 0.32, "bronze", rot_z=ang)
        mg.add_cyl(hx + math.cos(ang) * 0.28, hy + math.sin(ang) * 0.28, 1.24, 0.11, 0.08, 0.34, 6, "bronze", rot_y=0.5, rot_z=ang)
        p_s = Vector((hx + math.cos(ang) * 0.40, hy + math.sin(ang) * 0.40, 1.38))
        p_e = Vector((hx * 0.18, cy + 0.1 + hy_off * 0.18, 0.58))
        p_m = (p_s + p_e) * 0.5 + Vector((0.0, 0.0, 1.85))
        pts_h = [(1 - t) ** 2 * p_s + 2 * (1 - t) * t * p_m + t ** 2 * p_e for t in (i / 6.0 for i in range(7))]
        mg.add_tube(pts_h, 0.04, 5, "water_jet")

    mg.finalize()


# ---------------------------------------------------------------------------
# 5. Twin Slender 13-Tier Square Fountain Obelisks in Lobed Side Basins
# ---------------------------------------------------------------------------
def build_side_obelisk_towers(mats):
    for sx, side_name in ((-1, "Bldg_Side_Obelisk_West"), (1, "Bldg_Side_Obelisk_East")):
        mg = MeshGroup(side_name, mats)
        ox, oy = sx * 17.6, -5.2

        # Each obelisk stands inside its OWN 4-lobed Baroque side basin (R ~ 4.4 m, Plate 15!)
        n_pts = 48
        v_bi, v_bo, v_ti, v_to, w_verts = [], [], [], [], []
        prev = len(mg.bm.faces)
        for k in range(n_pts):
            th = 2.0 * math.pi * k / n_pts
            r_in = 3.85 + 0.45 * math.cos(4.0 * th)
            r_out = r_in + 0.46
            c, s = math.cos(th), math.sin(th)
            v_bi.append(mg.bm.verts.new((ox + r_in * c, oy + r_in * s, 0.04)))
            v_bo.append(mg.bm.verts.new((ox + r_out * c, oy + r_out * s, 0.04)))
            v_ti.append(mg.bm.verts.new((ox + r_in * c, oy + r_in * s, 0.85)))
            v_to.append(mg.bm.verts.new((ox + r_out * c, oy + r_out * s, 0.85)))
            w_verts.append(mg.bm.verts.new((ox + r_in * 0.99 * c, oy + r_in * 0.99 * s, 0.54)))
        for k in range(n_pts):
            k2 = (k + 1) % n_pts
            mg.bm.faces.new((v_bo[k], v_bo[k2], v_to[k2], v_to[k]))
            mg.bm.faces.new((v_to[k], v_to[k2], v_ti[k2], v_ti[k]))
            mg.bm.faces.new((v_ti[k], v_ti[k2], v_bi[k2], v_bi[k]))
        mg._tag_new_faces(prev, "marble_white")
        prev_w = len(mg.bm.faces)
        mg.bm.faces.new(w_verts)
        mg._tag_new_faces(prev_w, "water_pool")

        # Ornate carved square pedestal (Z = 0.54 .. 3.15 m) with corner scroll volutes
        mg.add_box(ox, oy, 0.72, 2.90, 2.90, 0.65, "marble_carved")
        mg.add_box(ox, oy, 1.85, 2.40, 2.40, 1.65, "marble_white")
        mg.add_box(ox, oy, 2.82, 2.65, 2.65, 0.34, "marble_carved")
        # Carved floral panels on pedestal faces
        for nx, ny in [(0, -1), (0, 1), (-1, 0), (1, 0)]:
            mg.add_box(ox + nx * 1.24, oy + ny * 1.24, 1.85, 1.60 if ny else 0.16, 0.16 if ny else 1.60, 1.15, "marble_carved")

        # SLENDER 13-Tier Stepped Square Marble Obelisk (Z = 3.00 .. 12.75 m, sleek tapering!)
        z_cur = 3.00
        n_tiers = 13
        tier_h = 0.75
        for t_i in range(n_tiers):
            frac = t_i / (n_tiers - 1)
            w_t = 2.05 * (1.0 - frac) + 0.62 * frac
            mg.add_box(ox, oy, z_cur + tier_h * 0.5, w_t, w_t, tier_h * 0.88, "marble_white")
            mg.add_box(ox, oy, z_cur + tier_h * 0.92, w_t + 0.12, w_t + 0.12, 0.12, "marble_carved")
            z_cur += tier_h

        # Apex nozzle & radial starburst water crown plume (Z = 12.75 .. 15.2 m, Plate 15!)
        mg.add_cyl(ox, oy, z_cur + 0.25, 0.22, 0.12, 0.50, 8, "marble_carved")
        mg.add_cyl(ox, oy, z_cur + 1.45, 0.14, 0.06, 2.15, 8, "water_jet")
        for a_i in range(8):
            th = 2.0 * math.pi * a_i / 8.0
            p0 = Vector((ox, oy, z_cur + 2.35))
            p1 = Vector((ox + math.cos(th) * 0.95, oy + math.sin(th) * 0.95, z_cur + 1.85))
            p2 = Vector((ox + math.cos(th) * 1.45, oy + math.sin(th) * 1.45, z_cur + 0.45))
            mg.add_tube([p0, p1, p2], 0.036, 5, "water_jet")

        # Ring of 16 vertical water-jet columns around the pedestal inside each side basin (Plate 15!)
        n_jets = 16
        for j in range(n_jets):
            th = 2.0 * math.pi * j / n_jets
            r_jet = 2.95 + 0.35 * math.cos(4.0 * th)
            jx = ox + r_jet * math.cos(th)
            jy = oy + r_jet * math.sin(th)
            h_jet = 3.6 + 0.55 * math.cos(4.0 * th)
            mg.add_cyl(jx, jy, 0.62, 0.11, 0.08, 0.24, 6, "marble_carved")
            mg.add_cyl(jx, jy, 0.72 + h_jet * 0.5, 0.065, 0.035, h_jet, 6, "water_jet")

        mg.finalize()


# ---------------------------------------------------------------------------
# 6. Plaza, Foreground Parterres, Multi-Tiered Xianfa Pines & Curved Wall
# ---------------------------------------------------------------------------
def add_xianfa_pine(mg, cx, cy):
    """Iconic 6-tier umbrella-trimmed Xianfa Pine (多层伞形线法松) from Plate 15."""
    mg.add_cyl(cx, cy, 6.1, 0.24, 0.10, 12.2, 8, "bark")
    # Broad hemispherical base foliage dome + 5 progressively smaller umbrella tiers + oval tip
    tiers = [
        (3.4, 2.25, 1.35),
        (5.4, 1.55, 0.48),
        (6.9, 1.30, 0.42),
        (8.3, 1.08, 0.38),
        (9.6, 0.88, 0.34),
        (10.8, 0.68, 0.30),
        (12.2, 0.45, 0.62),
    ]
    for tz, tr, th in tiers:
        mg.add_ico(cx, cy, tz, tr, tr, th, "pine", subdiv=2)


def build_landscape(mats):
    terrain = MeshGroup("Terrain_Plaza_And_Parterres", mats)

    # 1. Paved amphitheater limestone plaza & outer lawn
    terrain.add_box(0.0, -3.5, -0.25, 68.0, 44.0, 0.50, "paving_light")
    terrain.add_box(0.0, 32.0, -0.40, 120.0, 34.0, 0.40, "grass")
    terrain.add_box(0.0, -38.0, -0.40, 120.0, 28.0, 0.40, "grass")
    terrain.add_box(-52.0, -3.5, -0.40, 36.0, 96.0, 0.40, "grass")
    terrain.add_box(52.0, -3.5, -0.40, 36.0, 96.0, 0.40, "grass")

    # Clipped limestone plaza paving grid (subtle seams complementing imperial_road PBR)
    terrain.add_box(0.0, -10.5, 0.03, 3.4, 10.5, 0.04, "paving_light")
    for sx in (-1, 1):
        px_c, py_c = sx * 7.0, -10.6
        # Molded marble parterre border frame
        terrain.add_box(px_c, py_c, 0.08, 9.6, 6.8, 0.16, "marble_white")
        terrain.add_box(px_c, py_c, 0.12, 8.8, 6.0, 0.14, "grass")
    terrain.finalize()

    # 2. Curved Brick-and-Marble Backdrop Perimeter Wall sweeping around rear & outer flanks (Plate 15!)
    wall = MeshGroup("Bldg_Perimeter_Wall", mats)
    n_wall = 16
    for i in range(n_wall):
        t0 = i / n_wall
        t1 = (i + 1) / n_wall
        a0 = math.pi * (0.05 + 0.90 * t0)
        a1 = math.pi * (0.05 + 0.90 * t1)
        p0 = Vector((math.cos(a0) * 28.0, -5.0 + math.sin(a0) * 18.5))
        p1 = Vector((math.cos(a1) * 28.0, -5.0 + math.sin(a1) * 18.5))
        mid = (p0 + p1) * 0.5
        d = p1 - p0
        ang = math.atan2(d.y, d.x)
        wall.add_box(mid.x, mid.y, 1.35, d.length + 0.20, 0.55, 2.70, "brick_gray", rot_z=ang)
        wall.add_box(mid.x, mid.y, 2.80, d.length + 0.24, 0.80, 0.24, "marble_white", rot_z=ang)
    wall.finalize()

    # 3. Parterre cypresses, twin Xianfa umbrella pines, Taihu rockeries & rear trees (Stage 2)
    foliage = MeshGroup("Foliage_Parterres_Trees_And_Rocks", mats)
    rng = random.Random(1765)
    bark_mi = foliage._idx("bark")
    pine_mi = foliage._idx("pine")
    willow_mi = foliage._idx("willow")
    autumn_mi = foliage._idx("autumn")
    for sx in (-1, 1):
        px_c, py_c = sx * 7.0, -10.6
        for dx, dy in [(-2.4, -1.4), (0.0, -1.4), (2.4, -1.4), (-2.4, 1.4), (2.4, 1.4)]:
            add_feathered_tree(foliage.bm, foliage.uv_layer, bark_mi, pine_mi, px_c + dx, py_c + dy, 0.14, style="cypress", scale=0.38, height=2.2, rng=rng)
    add_feathered_tree(foliage.bm, foliage.uv_layer, bark_mi, pine_mi, -8.2, -11.4, 0.14, style="xianfa_pine", scale=1.0, height=11.6, rng=rng)
    add_feathered_tree(foliage.bm, foliage.uv_layer, bark_mi, pine_mi, 8.2, -11.4, 0.14, style="xianfa_pine", scale=1.0, height=11.6, rng=rng)

    # Rugged Taihu rockeries framing outer cascade wings & side basins (Plate 15!)
    for sx in (-1, 1):
        for rx, ry, rs in [
            (sx * 12.8, 1.8, 1.5), (sx * 14.5, 0.2, 1.3),
            (sx * 11.2, -1.2, 1.1), (sx * 24.0, -9.8, 1.3),
        ]:
            foliage.add_ico(rx, ry, 0.62 * rs, 1.35 * rs, 1.05 * rs, 0.88 * rs, "rock_taihu", subdiv=1)

    # Flanking conical cypresses & framing deciduous trees behind curved wall (RGBA feathered cards)
    for sx in (-1, 1):
        for cx, cy, h in [(sx * 15.2, 4.5, 4.8), (sx * 19.8, 3.2, 5.2), (sx * 23.5, -0.5, 4.6)]:
            add_feathered_tree(foliage.bm, foliage.uv_layer, bark_mi, pine_mi, cx, cy, 0.0, style="cypress", scale=1.0, height=h, rng=rng)

    for tx, ty, sc, st, lmi in [
        (-25.0, 9.5, 1.18, "ginkgo", autumn_mi), (-17.5, 13.5, 1.22, "pine", pine_mi), (-7.5, 15.5, 1.22, "willow", willow_mi),
        (7.5, 15.5, 1.20, "ginkgo", autumn_mi), (17.5, 13.5, 1.22, "pine", pine_mi), (25.0, 9.5, 1.18, "willow", willow_mi),
        (-26.5, -14.0, 1.12, "pine", pine_mi), (26.5, -14.0, 1.12, "ginkgo", autumn_mi),
    ]:
        add_feathered_tree(foliage.bm, foliage.uv_layer, bark_mi, lmi, tx, ty, 0.0, style=st, scale=sc, rng=rng)

    foliage.finalize()


def build_hero_backdrop(mats):
    bd = MeshGroup("Hero_Backdrop", mats)
    bd.add_box(0.0, 5.0, -0.60, 520.0, 480.0, 0.24, "grass")
    rng = random.Random(1765)
    bark_mi = bd._idx("bark")
    pine_mi = bd._idx("pine")
    willow_mi = bd._idx("willow")
    autumn_mi = bd._idx("autumn")
    choices = [("pine", pine_mi), ("pine", pine_mi), ("willow", willow_mi), ("ginkgo", autumn_mi)]
    for k in range(28):
        bx = -64.0 + k * 4.7 + rng.uniform(-0.9, 0.9)
        by = 22.0 + rng.uniform(0.0, 14.0)
        sc = rng.uniform(1.05, 1.48)
        st, lmi = rng.choice(choices)
        add_feathered_tree(bd.bm, bd.uv_layer, bark_mi, lmi, bx, by, -0.45, style=st, scale=sc, rng=rng)
    for sx in (-1, 1):
        for k in range(10):
            bx = sx * (34.0 + rng.uniform(0.0, 14.0))
            by = -18.0 + k * 4.8
            sc = rng.uniform(1.00, 1.38)
            st, lmi = rng.choice(choices)
            add_feathered_tree(bd.bm, bd.uv_layer, bark_mi, lmi, bx, by, -0.45, style=st, scale=sc, rng=rng)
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
    sky.sun_elevation = math.radians(21.0)
    sky.sun_rotation = math.radians(235.0)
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
    export_photoreal_glb(GLB_PATH, exclude_names=("Hero_Backdrop",), image_quality=82, warn_mb=7.0)


def main():
    clear_scene()
    mats = build_materials()

    build_grotto_backdrop(mats)
    build_main_fountain_basin(mats)
    build_side_obelisk_towers(mats)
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

    # Elevated SW-S 3/4 view echoing Plate 15 framing the central scalloped grotto, lobed stag fountain,
    # both 13-tier slender obelisk towers in their side basins, foreground parterres & Xianfa pines
    cam_hero = add_camera("Cam_Hero", (-10.0, -52.0, 14.5), (0.0, -2.5, 4.6), lens=29.5)
    scene.camera = cam_hero
    tmp_hero = RENDERS_DIR / "_tmp_hero.png"
    scene.render.filepath = str(tmp_hero)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_hero, RENDERS_DIR / "dashuifa-hero.webp", quality=90)

    bpy.data.objects.remove(backdrop, do_unlink=True)
    setup_studio_world()
    setup_cycles(samples=28)
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1200

    # 1) Front view (South elevation matching Plate 15)
    cam_front = add_camera("Cam_Front", (0.0, -82.0, 7.6), (0.0, 0.0, 7.2), ortho_scale=56.0)
    scene.camera = cam_front
    tmp_front = RENDERS_DIR / "_tmp_front.png"
    scene.render.filepath = str(tmp_front)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_front, RENDERS_DIR / "dashuifa-front.webp", quality=88, bg_hex=(242, 239, 233))

    # 2) Side view (West elevation)
    cam_side = add_camera("Cam_Side", (-82.0, -3.0, 7.6), (0.0, -3.0, 7.2), ortho_scale=52.0)
    scene.camera = cam_side
    tmp_side = RENDERS_DIR / "_tmp_side.png"
    scene.render.filepath = str(tmp_side)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_side, RENDERS_DIR / "dashuifa-side.webp", quality=88, bg_hex=(242, 239, 233))

    # 3) Oblique studio overview
    cam_obl = add_camera("Cam_Oblique", (-48.0, -48.0, 38.0), (0.0, -2.5, 4.5), ortho_scale=72.0)
    scene.camera = cam_obl
    tmp_obl = RENDERS_DIR / "_tmp_oblique.png"
    scene.render.filepath = str(tmp_obl)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_obl, RENDERS_DIR / "dashuifa-oblique.webp", quality=88, bg_hex=(242, 239, 233))

    print("[DONE] Dashuifa 3D assets rendered successfully!", flush=True)


if __name__ == "__main__":
    main()
