"""
Blender 5.3.1 Full-Environment Parametric Restoration Script
Scene: 长春园 · 五竹亭 (Wuzhuting / Five Bamboo Pavilions, Xiyang Lou)
Historical Basis:
  - 1786 Imperial Copperplate Engraving 《圆明园西洋楼二十景》 Plate 9 (竹亭北面 / North Side of the Bamboo Pavilions)
Key Historical Corrections vs. Earlier Models:
  - Replaces the fabricated closed pentagonal loop of 5 square red pavilions with the authentic
    OPEN SEMICIRCULAR CONCAVE CRESCENT EXEDRA opening northward (-Y in script space = Plate 9 viewer):
      * 1 center openwork arched-passage double-eave pavilion (#3, (0, 12.5))
      * 2 intermediate double-eave bamboo-lattice pavilions (#2/#4, (±10.2, 9.0))
      * 2 taller outer Xieshan (hip-and-gable) double-eave terminal pavilions (#1/#5, (±16.2, 0.0))
      * 4 curved covered fretwork & stained-glass galleries totaling 18 bays with stepped end collars
  - Replaces empty courtyard & tall globe pedestal with the centered circular marble-curbed fountain
    basin + vertical water jet, flanked by a straight axial stone walkway and TWO large elliptical
    Baroque scroll-parapet flower parterres brimming with lotus/peony foliage & blooms
  - Adds outer corner Taihu rockeries, paired 3-tier clipped topiaries, rear brick wall, and woodland grove
Outputs (defaults to public/models/wuzhuting.glb & public/images/3d/wuzhuting-*.webp, or --out-dir):
  - wuzhuting.glb (uncompressed core glTF 2.0, metric Y-up, <= 4.0 MB)
  - wuzhuting-hero.webp    (2940x1912, golden autumn afternoon elevated Plate 9 view)
  - wuzhuting-front.webp   (1920x1200, #F2EFE9 studio ortho - North facade facing crescent)
  - wuzhuting-side.webp    (1920x1200, #F2EFE9 studio ortho - West elevation)
  - wuzhuting-oblique.webp (1920x1200, #F2EFE9 studio oblique overview)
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
    parser = argparse.ArgumentParser(description="Build Wuzhuting 3D scene")
    parser.add_argument("--out-dir", type=str, default=None, help="Custom output directory")
    parser.add_argument("--glb-only", action="store_true", help="Export GLB without rendering views")
    parser.add_argument("--samples", type=int, default=36, help="Cycles hero render samples")
    return parser.parse_args(argv)


ARGS = parse_args()
if ARGS.out_dir:
    OUT_DIR = Path(ARGS.out_dir).resolve()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    GLB_PATH = OUT_DIR / "wuzhuting.glb"
    RENDERS_DIR = OUT_DIR / "renders"
    RENDERS_DIR.mkdir(parents=True, exist_ok=True)
else:
    GLB_PATH = ROOT / "public" / "models" / "wuzhuting.glb"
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
        darker = tuple(max(0.0, c * 0.76) for c in color)
        mix.inputs[7].default_value = (*darker, 1.0)
        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = noise_strength
        nt.links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])
        nt.links.new(noise.outputs["Fac"], mul.inputs[0])
        nt.links.new(mul.outputs["Value"], mix.inputs[0])
        nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    return mat


def build_materials():
    return {
        "marble_white": make_pbr_mat(
            "Marble_White", (0.89, 0.86, 0.81), roughness=0.40, specular=0.55, noise_scale=3.2, noise_strength=0.14
        ),
        "marble_carved": make_pbr_mat(
            "Marble_Carved", (0.81, 0.78, 0.72), roughness=0.48, specular=0.50, noise_scale=5.0, noise_strength=0.18
        ),
        "granite_dark": make_pbr_mat(
            "Granite_BlueGrey", (0.44, 0.45, 0.47), roughness=0.66, noise_scale=3.6, noise_strength=0.16
        ),
        "paving_stone": make_pbr_mat(
            "Courtyard_Paving", (0.64, 0.61, 0.56), roughness=0.68, noise_scale=2.2, noise_strength=0.16
        ),
        "paving_dark": make_pbr_mat(
            "Paving_Joints", (0.44, 0.41, 0.37), roughness=0.76, noise_scale=3.0, noise_strength=0.15
        ),
        "brick_gray": make_pbr_mat(
            "Brick_Gray", (0.43, 0.43, 0.45), roughness=0.78, noise_scale=4.2, noise_strength=0.18
        ),
        "bamboo_mottled": make_pbr_mat(
            "Bamboo_Mottled", (0.49, 0.39, 0.25), roughness=0.46, specular=0.58, coat_weight=0.25, noise_scale=9.0, noise_strength=0.35
        ),
        "bamboo_lattice": make_pbr_mat(
            "Bamboo_Fretwork", (0.36, 0.28, 0.18), roughness=0.52, coat_weight=0.20, noise_scale=8.0, noise_strength=0.25
        ),
        "roof_green": make_pbr_mat(
            "Tile_Glazed_Green", (0.07, 0.29, 0.17), roughness=0.20, specular=0.74, coat_weight=0.68, noise_scale=5.0, noise_strength=0.12
        ),
        "roof_gold": make_pbr_mat(
            "Tile_Glazed_Gold", (0.81, 0.57, 0.11), roughness=0.21, specular=0.75, coat_weight=0.68, noise_scale=5.0, noise_strength=0.12
        ),
        "gold_ornament": make_pbr_mat(
            "Gilded_Bronze", (0.87, 0.68, 0.22), roughness=0.24, metallic=0.88, specular=0.80
        ),
        "glass_dark": make_pbr_mat(
            "Glass_Dark", (0.09, 0.13, 0.16), roughness=0.10, specular=0.90, coat_weight=0.60
        ),
        "glass_amber": make_pbr_mat(
            "Glass_Amber", (0.74, 0.48, 0.14), roughness=0.12, specular=0.88, coat_weight=0.55
        ),
        "glass_teal": make_pbr_mat(
            "Glass_Teal", (0.12, 0.44, 0.42), roughness=0.12, specular=0.88, coat_weight=0.55
        ),
        "glass_ruby": make_pbr_mat(
            "Glass_Ruby", (0.58, 0.14, 0.18), roughness=0.12, specular=0.88, coat_weight=0.55
        ),
        "water_pool": make_pbr_mat(
            "Water_Fountain", (0.04, 0.18, 0.19), roughness=0.07, specular=0.80, coat_weight=0.78, coat_roughness=0.04
        ),
        "water_jet": make_pbr_mat(
            "Water_Jet", (0.85, 0.94, 0.97), roughness=0.12, alpha=0.72, transmission=0.35
        ),
        "rock_taihu": make_pbr_mat(
            "Rock_Taihu", (0.32, 0.30, 0.28), roughness=0.84, noise_scale=3.2, noise_strength=0.24
        ),
        "grass": make_pbr_mat(
            "Grass_Lawn", (0.14, 0.23, 0.08), roughness=0.88, noise_scale=2.0, noise_strength=0.20
        ),
        "pine": make_pbr_mat(
            "Cypress_Topiary", (0.07, 0.16, 0.07), roughness=0.78, noise_scale=2.4, noise_strength=0.20
        ),
        "willow": make_pbr_mat(
            "Willow_Foliage", (0.19, 0.28, 0.10), roughness=0.75, noise_scale=2.8, noise_strength=0.20
        ),
        "autumn": make_pbr_mat(
            "Autumn_Canopy", (0.58, 0.42, 0.09), roughness=0.74, noise_scale=2.5, noise_strength=0.20
        ),
        "bark": make_pbr_mat(
            "Tree_Bark", (0.21, 0.15, 0.10), roughness=0.88, noise_scale=4.0, noise_strength=0.22
        ),
        "flower_pink": make_pbr_mat("Flower_Pink", (0.76, 0.34, 0.44), roughness=0.65),
        "flower_cream": make_pbr_mat("Flower_Cream", (0.90, 0.85, 0.72), roughness=0.62),
        "flower_gold": make_pbr_mat("Flower_Gold", (0.85, 0.62, 0.15), roughness=0.62),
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
# 3. Architectural Helpers (Bamboo Columns, Lattice Screens, Double-Eave Roofs)
# ---------------------------------------------------------------------------
def local_pt(origin, u, w, lu, lw, z):
    return (origin[0] + u[0] * lu + w[0] * lw, origin[1] + u[1] * lu + w[1] * lw, z)


def add_bamboo_col(mg, cx, cy, z0, h, r=0.16):
    """Mottled-bamboo column on stone drum base with characteristic bamboo node rings."""
    mg.add_cyl(cx, cy, z0 + 0.14, r * 1.45, r * 1.30, 0.28, 10, "marble_white")
    mg.add_cyl(cx, cy, z0 + 0.28 + (h - 0.28) * 0.5, r, r * 0.94, h - 0.28, 10, "bamboo_mottled")
    for k in range(1, 5):
        nz = z0 + 0.30 + (h - 0.45) * (k / 5.0)
        mg.add_cyl(cx, cy, nz, r * 1.16, r * 1.16, 0.09, 10, "bamboo_lattice")


def add_stained_lattice_bay(mg, center, u, w, z0, bay_w, bay_h, is_open_arch=False, is_front_facade=False):
    """Openwork bamboo-lattice & jewel-tinted stained-glass bay (kept strictly proud of backing)."""
    ang = math.atan2(u[1], u[0])
    # Low dado balustrade base
    if not is_open_arch:
        px, py, pz = local_pt(center, u, w, 0.0, 0.0, z0 + 0.48)
        mg.add_box(px, py, pz, bay_w * 0.92, 0.14, 0.88, "bamboo_mottled", rot_z=ang)
        mg.add_box(px, py, pz, bay_w * 0.72, 0.18, 0.56, "marble_carved", rot_z=ang)

    win_z0 = z0 + (0.10 if is_open_arch else 0.98)
    win_h = bay_h - (0.35 if is_open_arch else 1.25)
    win_zc = win_z0 + win_h * 0.5

    if not is_open_arch:
        if is_front_facade:
            # Open central doorway + slender flanking jewel-glass/nacre filigree side bays (Plate 9!)
            for sgn in (-1, 1):
                sx, sy, sz = local_pt(center, u, w, sgn * 0.34 * bay_w, 0.02, win_zc)
                mg.add_box(sx, sy, sz, bay_w * 0.22, 0.06, win_h * 0.90, "glass_teal" if sgn < 0 else "glass_amber", rot_z=ang)
                fx, fy, fz = local_pt(center, u, w, sgn * 0.34 * bay_w, 0.06, win_zc)
                mg.add_box(fx, fy, fz, 0.07, 0.05, win_h * 0.92, "bamboo_lattice", rot_z=ang)
            # Dark translucent central arch opening + decorative lattice head
            dx, dy, dz = local_pt(center, u, w, 0.0, 0.01, z0 + bay_h * 0.44)
            mg.add_box(dx, dy, dz, bay_w * 0.36, 0.05, bay_h * 0.76, "glass_dark", rot_z=ang)
            hx, hy, hz = local_pt(center, u, w, 0.0, 0.06, z0 + bay_h - 0.62)
            mg.add_box(hx, hy, hz, bay_w * 0.42, 0.08, 0.68, "bamboo_lattice", rot_z=ang)
        else:
            # Subtle dark glass backing with slender jewel-tinted side mullions & crisp bamboo lattice grid
            gx, gy, gz = local_pt(center, u, w, 0.0, 0.02, win_zc)
            mg.add_box(gx, gy, gz, bay_w * 0.78, 0.04, win_h * 0.88, "glass_dark", rot_z=ang)
            for sgn, gmk in ((-0.28, "glass_amber"), (0.28, "glass_ruby")):
                sx, sy, sz = local_pt(center, u, w, sgn * bay_w, 0.035, win_zc)
                mg.add_box(sx, sy, sz, bay_w * 0.14, 0.04, win_h * 0.84, gmk, rot_z=ang)
        for ku in (-0.39, -0.18, 0.18, 0.39):
            fx, fy, fz = local_pt(center, u, w, ku * bay_w, 0.06, win_zc)
            mg.add_box(fx, fy, fz, 0.07, 0.05, win_h * 0.92, "bamboo_lattice", rot_z=ang)
        for kz in (0.25, 0.50, 0.75):
            fx, fy, fz = local_pt(center, u, w, 0.0, 0.06, win_z0 + win_h * kz)
            mg.add_box(fx, fy, fz, bay_w * 0.82, 0.05, 0.07, "bamboo_lattice", rot_z=ang)
    else:
        # Open central portal arch with filigree spandrel lattice above (Plate 9 center bay)
        sp_z = z0 + bay_h - 0.65
        sx, sy, sz = local_pt(center, u, w, 0.0, 0.0, sp_z)
        mg.add_box(sx, sy, sz, bay_w * 0.90, 0.14, 0.95, "bamboo_lattice", rot_z=ang)
        for ku in (-0.28, 0.0, 0.28):
            mx, my, mz = local_pt(center, u, w, ku * bay_w, 0.06, sp_z)
            mg.add_box(mx, my, mz, 0.08, 0.08, 0.82, "marble_carved", rot_z=ang)

    # Top bamboo frieze & architrave beam
    tx, ty, tz = local_pt(center, u, w, 0.0, 0.02, z0 + bay_h - 0.16)
    mg.add_box(tx, ty, tz, bay_w * 0.98, 0.22, 0.32, "bamboo_mottled", rot_z=ang)


def add_double_eave_pavilion(mg, cx, cy, rot_z, w, d, shaft_h, is_center_portal=False, is_xieshan=False):
    """Build one Bamboo Pavilion: plinth + mottled bamboo shaft + double-eave roof & clerestory drum."""
    u = (math.cos(rot_z), math.sin(rot_z))
    n = (-math.sin(rot_z), math.cos(rot_z))  # outward front facing normal (-n faces courtyard? Wait: at rot_z=0, u=(1,0), n=(0,1) so -n = (0,-1) facing -Y!)
    front_dir = (-n[0], -n[1])
    z_deck = 0.45

    # Stepped granite & white marble plinth + front step apron
    mg.add_box(cx, cy, 0.12, w + 1.15, d + 1.15, 0.24, "granite_dark", rot_z=rot_z)
    mg.add_box(cx, cy, 0.34, w + 0.65, d + 0.65, 0.22, "marble_white", rot_z=rot_z)
    sx, sy, _ = local_pt((cx, cy), u, front_dir, 0.0, d * 0.5 + 0.72, 0.0)
    mg.add_box(sx, sy, 0.18, 2.2, 0.75, 0.36, "marble_white", rot_z=rot_z)

    # Four corner mottled-bamboo columns + two front flanking portal piers
    hx, hy = w * 0.46, d * 0.46
    for sx_c in (-1, 1):
        for sy_c in (-1, 1):
            px, py, _ = local_pt((cx, cy), u, front_dir, sx_c * hx, sy_c * hy, 0.0)
            add_bamboo_col(mg, px, py, z_deck, shaft_h, r=0.18)
        px_m, py_m, _ = local_pt((cx, cy), u, front_dir, sx_c * (hx * 0.44), hy, 0.0)
        add_bamboo_col(mg, px_m, py_m, z_deck, shaft_h, r=0.14)

    # Front, rear, left & right carved filigree / stained-glass walls (center pavilion front & back open portal!)
    front_c = local_pt((cx, cy), u, front_dir, 0.0, hy * 0.96, 0.0)[:2]
    rear_c = local_pt((cx, cy), u, front_dir, 0.0, -hy * 0.96, 0.0)[:2]
    add_stained_lattice_bay(mg, front_c, u, front_dir, z_deck, w * 0.86, shaft_h, is_open_arch=is_center_portal, is_front_facade=True)
    add_stained_lattice_bay(mg, rear_c, u, (-front_dir[0], -front_dir[1]), z_deck, w * 0.86, shaft_h, is_open_arch=is_center_portal, is_front_facade=False)

    side_u = n
    for side_sgn in (-1, 1):
        sc = local_pt((cx, cy), u, front_dir, side_sgn * hx * 0.96, 0.0, 0.0)[:2]
        out_w = (u[0] * side_sgn, u[1] * side_sgn)
        add_stained_lattice_bay(mg, sc, side_u, out_w, z_deck, d * 0.84, shaft_h, is_open_arch=False)

    # Lower Chinese upturned glazed-tile eave tiers (Z = z_deck + shaft_h .. +1.05)
    z_eave1 = z_deck + shaft_h
    for layer in range(4):
        t = layer / 3.0
        ew = (w + 1.85) - t * 1.65
        ed = (d + 1.85) - t * 1.65
        mg.add_box(cx, cy, z_eave1 + 0.14 + t * 0.86, ew, ed, 0.24, "roof_green", rot_z=rot_z)
    # Yellow glazed corner ribs & upturned tips on lower roof
    for sx_c in (-1, 1):
        for sy_c in (-1, 1):
            tx, ty, _ = local_pt((cx, cy), u, front_dir, sx_c * (w * 0.5 + 0.82), sy_c * (d * 0.5 + 0.82), 0.0)
            mg.add_ico(tx, ty, z_eave1 + 0.24, 0.16, 0.16, 0.18, "roof_gold", subdiv=1)

    # Clerestory pierced lantern drum between lower & upper eaves (Z = z_eave1 + 1.0 .. +2.1)
    z_drum = z_eave1 + 1.00
    drum_h = 1.15
    mg.add_box(cx, cy, z_drum + drum_h * 0.5, w * 0.68, d * 0.68, drum_h, "bamboo_lattice", rot_z=rot_z)
    mg.add_box(cx, cy, z_drum + drum_h * 0.5, w * 0.72, d * 0.52, drum_h * 0.55, "glass_amber", rot_z=rot_z)
    mg.add_box(cx, cy, z_drum + drum_h * 0.5, w * 0.52, d * 0.72, drum_h * 0.55, "glass_teal", rot_z=rot_z)

    # Upper Chinese glazed-tile roof (Xieshan hip-and-gable for outer end pavilions, 4-slope pyramidal for inner 3!)
    z_eave2 = z_drum + drum_h
    if is_xieshan:
        for layer in range(6):
            t = layer / 5.0
            ew = (w * 0.92 + 1.35) - t * 2.55
            ed = (d * 0.92 + 1.35) - t * (d * 0.85 + 0.8)
            mg.add_box(cx, cy, z_eave2 + 0.14 + t * 1.95, ew, max(0.38, ed), 0.30, "roof_green", rot_z=rot_z)
        # Yellow top ridge + chiwen ridge finials
        mg.add_box(cx, cy, z_eave2 + 2.26, w * 0.52, 0.28, 0.26, "roof_gold", rot_z=rot_z)
        for sgn in (-1, 1):
            fx, fy, _ = local_pt((cx, cy), u, front_dir, sgn * w * 0.24, 0.0, 0.0)
            mg.add_ico(fx, fy, z_eave2 + 2.62, 0.20, 0.20, 0.32, "gold_ornament", subdiv=1)
    else:
        for layer in range(6):
            t = layer / 5.0
            ew = (w * 0.90 + 1.30) * (1.0 - 0.84 * t)
            ed = (d * 0.90 + 1.30) * (1.0 - 0.84 * t)
            mg.add_box(cx, cy, z_eave2 + 0.14 + t * 1.90, max(0.45, ew), max(0.45, ed), 0.30, "roof_green", rot_z=rot_z)
        mg.add_cyl(cx, cy, z_eave2 + 2.30, 0.32, 0.14, 0.42, 8, "roof_gold")
        mg.add_ico(cx, cy, z_eave2 + 2.68, 0.20, 0.20, 0.28, "gold_ornament", subdiv=1)


# ---------------------------------------------------------------------------
# 4. Crescent Arc Layout & Curved Connecting Galleries
# ---------------------------------------------------------------------------
def build_crescent_pavilions_and_galleries(mats):
    cv = MeshGroup("Crescent_Five_Bamboo_Pavilions", mats)

    # 5 Pavilions arranged along the open concave crescent arc (concave opening faces -Y!)
    pavilion_specs = [
        # (cx, cy, rot_z, w, d, shaft_h, is_center_portal, is_xieshan)
        (-16.2, 0.0, math.radians(6.0), 5.6, 5.2, 5.8, False, True),     # West End (#1)
        (-10.2, 9.0, math.radians(38.0), 5.0, 5.0, 5.4, False, False),   # West-Mid (#2)
        (0.0, 12.5, 0.0, 4.8, 4.8, 5.2, True, False),                   # Center (#3)
        (10.2, 9.0, math.radians(-38.0), 5.0, 5.0, 5.4, False, False),   # East-Mid (#4)
        (16.2, 0.0, math.radians(-6.0), 5.6, 5.2, 5.8, False, True),     # East End (#5)
    ]
    for cx, cy, rz, w, d, sh, is_cp, is_xs in pavilion_specs:
        add_double_eave_pavilion(cv, cx, cy, rz, w, d, sh, is_center_portal=is_cp, is_xieshan=is_xs)

    # 4 Curved Fretwork Connecting Galleries between adjacent pavilions (18 bays total!)
    # Defined along smooth concave circular arc centered near (0, -4.0), radius 16.5
    arc_cx, arc_cy, arc_r = 0.0, -4.0, 16.5
    gallery_arcs = [
        # Outer West: End (-16.2, 0.0 -> angle ~ 166 deg) to West-Mid (-10.2, 9.0 -> angle ~ 128 deg)
        (math.radians(156.5), math.radians(138.0), 5, True),
        # Inner West: West-Mid to Center (0.0, 12.5 -> angle = 90 deg)
        (math.radians(118.0), math.radians(100.0), 4, False),
        # Inner East: Center to East-Mid
        (math.radians(80.0), math.radians(62.0), 4, False),
        # Outer East: East-Mid to East End
        (math.radians(42.0), math.radians(23.5), 5, True),
    ]
    z_gal = 0.45
    gal_h = 3.65
    for a_start, a_end, n_bays, has_end_collar in gallery_arcs:
        pts = [
            (
                arc_cx + arc_r * math.cos(a_start + (a_end - a_start) * i / n_bays),
                arc_cy + arc_r * math.sin(a_start + (a_end - a_start) * i / n_bays),
            )
            for i in range(n_bays + 1)
        ]
        for i in range(n_bays):
            p0, p1 = pts[i], pts[i + 1]
            dx, dy = p1[0] - p0[0], p1[1] - p0[1]
            L = math.hypot(dx, dy)
            ang = math.atan2(dy, dx)
            mx, my = 0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1])
            u_g = (dx / L, dy / L)
            n_in = (math.cos(ang + math.pi / 2), math.sin(ang + math.pi / 2))
            # Ensure front faces courtyard center (toward -Y / (0, -4))
            to_c = (arc_cx - mx, arc_cy - my)
            if n_in[0] * to_c[0] + n_in[1] * to_c[1] < 0:
                n_in = (-n_in[0], -n_in[1])

            # Raised stone plinth & front curb
            cv.add_box(mx, my, 0.22, L + 0.28, 2.25, 0.44, "marble_white", rot_z=ang)
            # Bamboo columns along front & back lines of each gallery bay
            for side_off in (-0.82, 0.82):
                bx = p0[0] + n_in[0] * side_off
                by = p0[1] + n_in[1] * side_off
                add_bamboo_col(cv, bx, by, z_gal, gal_h, r=0.11)
            # Gallery rear openwork lattice + stained-glass backing + top bamboo frieze
            cv.add_box(mx - n_in[0] * 0.72, my - n_in[1] * 0.72, z_gal + gal_h * 0.48, L * 0.96, 0.14, gal_h * 0.88, "bamboo_lattice", rot_z=ang)
            cv.add_box(mx - n_in[0] * 0.62, my - n_in[1] * 0.62, z_gal + 2.15, L * 0.78, 0.05, 1.45, ["glass_teal", "glass_amber", "glass_ruby"][i % 3], rot_z=ang)
            cv.add_box(mx + n_in[0] * 0.82, my + n_in[1] * 0.82, z_gal + gal_h - 0.15, L + 0.12, 0.20, 0.28, "bamboo_mottled", rot_z=ang)
            # Gallery double-sloped glazed green roof + yellow ridge
            cv.add_box(mx, my, z_gal + gal_h + 0.18, L + 0.38, 2.95, 0.24, "roof_green", rot_z=ang)
            cv.add_box(mx, my, z_gal + gal_h + 0.44, L + 0.34, 2.10, 0.26, "roof_green", rot_z=ang)
            cv.add_box(mx, my, z_gal + gal_h + 0.70, L + 0.30, 1.15, 0.24, "roof_green", rot_z=ang)
            cv.add_box(mx, my, z_gal + gal_h + 0.90, L + 0.28, 0.26, 0.20, "roof_gold", rot_z=ang)

            # Plate 9 stepped pavilion-bay collar immediately joining each outer end pavilion
            if has_end_collar and ((i == 0 and a_start > 1.5) or (i == n_bays - 1 and a_start < 1.5)):
                cv.add_box(mx, my, z_gal + gal_h + 0.98, L * 0.95, 2.65, 0.32, "roof_green", rot_z=ang)
                cv.add_box(mx, my, z_gal + gal_h + 1.24, L * 0.75, 1.65, 0.28, "roof_gold", rot_z=ang)

    cv.finalize()


# ---------------------------------------------------------------------------
# 5. Foreground Courtyard: Fountain Basin, Elliptical Parterres, Walk & Rocks
# ---------------------------------------------------------------------------
def build_courtyard_and_parterres(mats):
    cy_grp = MeshGroup("Courtyard_Fountain_And_Parterres", mats)

    # Courtyard limestone terrace paving (Z = 0.0)
    cy_grp.add_box(0.0, -3.5, -0.15, 56.0, 42.0, 0.30, "paving_stone")
    for px in range(-24, 26, 4):
        cy_grp.add_box(float(px), -3.5, 0.008, 0.06, 41.0, 0.012, "paving_dark")
    for py in range(-22, 16, 4):
        cy_grp.add_box(0.0, float(py), 0.008, 54.0, 0.06, 0.012, "paving_dark")

    # Straight Axial Flagstone Causeway Walk leading from North foreground (Y=-24) to Circular Fountain
    cy_grp.add_box(0.0, -12.0, 0.03, 3.4, 24.5, 0.06, "paving_stone")
    for sx in (-1, 1):
        cy_grp.add_box(sx * 1.68, -12.0, 0.07, 0.24, 24.5, 0.14, "marble_white")
    for py in range(-23, 1, 2):
        cy_grp.add_box(0.0, float(py), 0.065, 3.1, 0.06, 0.012, "paving_dark")

    # Central Circular Low White-Marble Fountain Basin + Tall Vertical Jet at (0, 4.2) (Plate 9!)
    fx, fy = 0.0, 4.2
    cy_grp.add_cyl(fx, fy, 0.12, 4.05, 3.95, 0.24, 24, "granite_dark")
    cy_grp.add_cyl(fx, fy, 0.32, 3.65, 3.65, 0.38, 24, "marble_white")
    # Recessed water disc & central lotus fountain nozzle
    cy_grp.add_cyl(fx, fy, 0.38, 3.22, 3.22, 0.08, 24, "water_pool")
    cy_grp.add_cyl(fx, fy, 0.62, 0.56, 0.42, 0.56, 12, "marble_carved")
    cy_grp.add_ico(fx, fy, 1.00, 0.36, 0.36, 0.26, "marble_white", subdiv=1)
    # Tall Plate 9 vertical central water plume & delicate mist crown
    cy_grp.add_cyl(fx, fy, 2.70, 0.12, 0.22, 3.30, 10, "water_jet")
    cy_grp.add_ico(fx, fy, 4.35, 0.42, 0.42, 0.32, "water_jet", subdiv=1)
    cy_grp.add_cyl(fx, fy, 0.44, 1.15, 0.90, 0.06, 16, "water_jet")

    # TWO Large Symmetrical Elliptical Baroque Scroll-Parapet Flower Parterres at (±9.2, -3.6) (Plate 9!)
    rng = random.Random(17869)
    for sx in (-1, 1):
        px_c, py_c = sx * 9.2, -3.6
        rx, ry = 5.4, 3.1
        # Stepped elliptical plinth rings + undulating scroll parapet (built as 24 elliptical segments!)
        n_seg = 24
        for i in range(n_seg):
            a0 = 2.0 * math.pi * i / n_seg
            a1 = 2.0 * math.pi * (i + 1) / n_seg
            am = 0.5 * (a0 + a1)
            x0, y0 = px_c + rx * math.cos(a0), py_c + ry * math.sin(a0)
            x1, y1 = px_c + rx * math.cos(a1), py_c + ry * math.sin(a1)
            mx, my = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
            seg_l = math.hypot(x1 - x0, y1 - y0)
            ang = math.atan2(y1 - y0, x1 - x0)
            cy_grp.add_box(mx, my, 0.16, seg_l + 0.16, 0.62, 0.32, "granite_dark", rot_z=ang)
            cy_grp.add_box(mx, my, 0.56, seg_l + 0.08, 0.34, 0.52, "marble_white", rot_z=ang)
            # Carved Baroque scroll crests alternating up/down around rim
            crest_h = 0.34 if i % 2 == 0 else 0.16
            cy_grp.add_box(mx, my, 0.88 + crest_h * 0.4, seg_l * 0.85, 0.28, crest_h, "marble_carved", rot_z=ang)
            if i % 3 == 0:
                cy_grp.add_ico(mx, my, 1.15, 0.22, 0.22, 0.24, "marble_white", subdiv=1)

        # Lush lotus/peony greenery dome & vivid bloom clusters inside the elliptical flowerbed
        for dx, dy, sr, sh in [
            (0.0, 0.0, 2.5, 0.85),
            (-2.1, 0.2, 2.0, 0.72),
            (2.1, -0.2, 2.0, 0.72),
            (-1.0, 0.9, 1.7, 0.68),
            (1.0, -0.9, 1.7, 0.68),
        ]:
            cy_grp.add_ico(px_c + dx, py_c + dy, 0.85, sr, sr * 0.65, sh, "willow", subdiv=2)
        for _ in range(18):
            ang_f = rng.uniform(0.0, 2.0 * math.pi)
            rr = rng.uniform(0.15, 0.82)
            fx_p = px_c + rx * 0.76 * rr * math.cos(ang_f)
            fy_p = py_c + ry * 0.74 * rr * math.sin(ang_f)
            f_mk = rng.choice(["flower_pink", "flower_cream", "flower_gold"])
            cy_grp.add_ico(fx_p, fy_p, rng.uniform(1.18, 1.48), 0.28, 0.28, 0.22, f_mk, subdiv=1)

    # Outer Corner Taihu Rockeries & Paired 3-Tier Clipped Evergreen Topiaries (Plate 9 left/right!)
    for sx in (-1, 1):
        # Rugged foreground rockery clusters
        for rx_o, ry_o, sc in [(sx * 21.8, -6.5, 1.15), (sx * 24.0, -4.8, 0.95), (sx * 20.5, -8.0, 0.85)]:
            cy_grp.add_ico(rx_o, ry_o, 0.55 * sc, 1.45 * sc, 1.15 * sc, 0.78 * sc, "rock_taihu", subdiv=1)
        # Paired signature 3-tier clipped topiaries
        for tx_o, ty_o, sc in [(sx * 22.8, -2.5, 1.15), (sx * 25.0, -3.4, 0.92)]:
            cy_grp.add_cyl(tx_o, ty_o, 0.20, 0.42 * sc, 0.36 * sc, 0.40, 8, "marble_carved")
            cy_grp.add_cyl(tx_o, ty_o, 1.75 * sc, 0.14 * sc, 0.10 * sc, 2.8 * sc, 6, "bark")
            cy_grp.add_ico(tx_o, ty_o, 1.25 * sc, 0.72 * sc, 0.72 * sc, 0.55 * sc, "pine", subdiv=1)
            cy_grp.add_ico(tx_o, ty_o, 2.15 * sc, 0.56 * sc, 0.56 * sc, 0.46 * sc, "pine", subdiv=1)
            cy_grp.add_ico(tx_o, ty_o, 2.95 * sc, 0.38 * sc, 0.38 * sc, 0.44 * sc, "pine", subdiv=1)

    cy_grp.finalize()


# ---------------------------------------------------------------------------
# 6. Rear Brick Enclosure Wall & Woodland Grove Backdrop
# ---------------------------------------------------------------------------
def build_landscape(mats):
    env = MeshGroup("Landscape_Wall_And_Trees", mats)

    # Outer grass lawns flanking & behind courtyard (well clear of paved courtyard Z=0.0)
    env.add_box(0.0, 34.0, -0.35, 130.0, 34.0, 0.40, "grass")
    env.add_box(-48.0, -3.5, -0.35, 42.0, 44.0, 0.40, "grass")
    env.add_box(48.0, -3.5, -0.35, 42.0, 44.0, 0.40, "grass")
    env.add_box(0.0, -38.0, -0.35, 130.0, 26.0, 0.40, "grass")

    # Continuous rear grey-brick & white-marble garden wall behind the crescent (Y = +16.4, Plate 9)
    env.add_box(0.0, 16.4, 1.55, 58.0, 0.56, 3.10, "brick_gray")
    env.add_box(0.0, 16.4, 3.18, 58.4, 0.76, 0.22, "marble_white")

    # Dense woodland backdrop grove rising behind crescent & flanks (keep West X < -22, Y < 8 open for Cam_Side!)
    rng = random.Random(91786)
    for k in range(36):
        tx = -34.0 + k * 1.95 + rng.uniform(-0.5, 0.5)
        ty = rng.uniform(18.0, 33.5)
        sc = rng.uniform(1.15, 1.65)
        mk = rng.choice(["pine", "willow", "autumn", "pine"])
        th = 4.4 * sc
        env.add_cyl(tx, ty, th * 0.45, 0.25 * sc, 0.14 * sc, th, 6, "bark")
        for dx, dy, dz, r in [
            (0.0, 0.0, th + 1.5 * sc, 2.3 * sc),
            (-1.1 * sc, 0.7 * sc, th + 0.9 * sc, 1.7 * sc),
            (1.1 * sc, -0.6 * sc, th + 1.0 * sc, 1.6 * sc),
        ]:
            env.add_ico(tx + dx, ty + dy, dz, r, r, r * 0.80, mk, subdiv=2)

    for sx in (-1, 1):
        for k in range(6):
            tx = sx * rng.uniform(27.5, 34.0)
            ty = 8.5 + k * 2.6 + rng.uniform(-0.4, 0.4)
            sc = rng.uniform(1.05, 1.45)
            mk = rng.choice(["pine", "willow", "autumn"])
            th = 4.0 * sc
            env.add_cyl(tx, ty, th * 0.45, 0.23 * sc, 0.13 * sc, th, 6, "bark")
            env.add_ico(tx, ty, th + 1.3 * sc, 2.1 * sc, 2.1 * sc, 1.8 * sc, mk, subdiv=2)

    env.finalize()


def build_hero_backdrop(mats):
    bd = MeshGroup("Hero_Backdrop", mats)
    # Strictly at Z = -0.60 below paving/water so zero z-fighting with courtyard
    bd.add_box(0.0, 5.0, -0.60, 520.0, 480.0, 0.24, "grass")
    rng = random.Random(951786)
    # Extended distant parkland groves matching Plate 9 far wooded horizon
    for k in range(64):
        bx = -86.0 + k * 2.75 + rng.uniform(-0.8, 0.8)
        by = 36.0 + rng.uniform(0.0, 32.0)
        sc = rng.uniform(1.3, 2.2)
        mk = rng.choice(["pine", "pine", "willow", "autumn"])
        bd.add_cyl(bx, by, 2.5 * sc, 0.28 * sc, 0.16 * sc, 5.0 * sc, 6, "bark")
        bd.add_ico(bx, by, 5.4 * sc, 2.8 * sc, 2.8 * sc, 2.3 * sc, mk, subdiv=2)
    for sx in (-1, 1):
        for k in range(14):
            bx = sx * rng.uniform(29.0, 44.0)
            by = -18.0 + k * 3.4
            sc = rng.uniform(1.2, 1.7)
            mk = rng.choice(["pine", "willow", "autumn"])
            bd.add_cyl(bx, by, 2.2 * sc, 0.24 * sc, 0.14 * sc, 4.4 * sc, 6, "bark")
            bd.add_ico(bx, by, 4.8 * sc, 2.3 * sc, 2.3 * sc, 1.9 * sc, mk, subdiv=2)
    return bd.finalize()


# ---------------------------------------------------------------------------
# 7. Lighting, Cameras, GLB Export & Rendering
# ---------------------------------------------------------------------------
def setup_cycles(samples=36):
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
    sky.sun_elevation = math.radians(24.0)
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
    bg.inputs["Color"].default_value = (0.95, 0.94, 0.91, 1.0)
    bg.inputs["Strength"].default_value = 1.25
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    sun_data = bpy.data.lights.new("Studio_Sun", type="SUN")
    sun_data.energy = 3.0
    sun_data.angle = math.radians(1.5)
    sun_obj = bpy.data.objects.new("Studio_Sun", sun_data)
    sun_obj.rotation_euler = Euler((math.radians(48), math.radians(18), math.radians(-38)), "XYZ")
    bpy.context.collection.objects.link(sun_obj)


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

    build_crescent_pavilions_and_galleries(mats)
    build_courtyard_and_parterres(mats)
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

    # Elevated axial/slightly-SW view echoing Plate 9 《竹亭北面》 framing full crescent, corner topiaries, rocks & fountain
    cam_hero = add_camera("Cam_Hero", (-1.5, -37.5, 11.2), (0.0, 3.8, 3.8), lens=26.5)
    scene.camera = cam_hero
    tmp_hero = RENDERS_DIR / "_tmp_hero.png"
    scene.render.filepath = str(tmp_hero)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_hero, RENDERS_DIR / "wuzhuting-hero.webp", quality=90)

    bpy.data.objects.remove(backdrop, do_unlink=True)
    setup_studio_world()
    setup_cycles(samples=24)
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1200

    # 1) Front view (North facade looking South into crescent, matching Plate 9)
    cam_front = add_camera("Cam_Front", (0.0, -72.0, 5.8), (0.0, 4.0, 4.8), ortho_scale=52.0)
    scene.camera = cam_front
    tmp_front = RENDERS_DIR / "_tmp_front.png"
    scene.render.filepath = str(tmp_front)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_front, RENDERS_DIR / "wuzhuting-front.webp", quality=88, bg_hex=(242, 239, 233))

    # 2) Side view (West elevation)
    cam_side = add_camera("Cam_Side", (-72.0, 2.5, 5.8), (0.0, 2.5, 4.8), ortho_scale=46.0)
    scene.camera = cam_side
    tmp_side = RENDERS_DIR / "_tmp_side.png"
    scene.render.filepath = str(tmp_side)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_side, RENDERS_DIR / "wuzhuting-side.webp", quality=88, bg_hex=(242, 239, 233))

    # 3) Oblique studio overview
    cam_obl = add_camera("Cam_Oblique", (-42.0, -42.0, 34.0), (0.0, 2.5, 3.2), ortho_scale=58.0)
    scene.camera = cam_obl
    tmp_obl = RENDERS_DIR / "_tmp_oblique.png"
    scene.render.filepath = str(tmp_obl)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_obl, RENDERS_DIR / "wuzhuting-oblique.webp", quality=88, bg_hex=(242, 239, 233))

    print("[DONE] Wuzhuting 3D assets rendered successfully!", flush=True)


if __name__ == "__main__":
    main()
