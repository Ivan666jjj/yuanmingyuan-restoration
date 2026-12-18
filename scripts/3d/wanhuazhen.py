"""
Blender 5.3.1 Full-Environment Parametric Restoration Script
Scene: 长春园 · 万花阵（黄花阵） (Wanhuazhen / Huanghuazhen Maze, Xiyang Lou)
Historical Basis:
  - 1786 Imperial Copperplate Engraving 《圆明园西洋楼二十景》 Plate 5 (花园正面 / Front of the Maze)
Key Historical Corrections vs. Earlier Models:
  - Open 8-column arched Baroque white-marble cupola kiosk on a circular stepped podium with
    embracing twin curved staircases, upturned Chinese glazed eave ring, ribbed Baroque dome,
    and lantern spire finial (replacing the closed red square Chinese hut and tight kiosk moat)
  - Carved brick maze combining rectilinear S/N labyrinth corridors with symmetrical S-curved
    serpentine Baroque walls flanking the central square-octagon plaza, ~50 clipped topiary
    shrubs, and 4 signature umbrella-shaped weeping arbors in the 4 maze quadrants
  - Three twin-pier Baroque gateways crowned with stone pineapple finials (South entrance +
    West & East side portals), flanked by outer angled garden enclosure walls
  - Broad south timber-and-stone bridge + West/East small arched footbridges spanning rock-banked
    garden moats around the maze
  - Raised North Terrace Baroque viewing hall backed by a wooded hill with hilltop garden pavilion
Outputs (defaults to public/models/wanhuazhen.glb & public/images/3d/wanhuazhen-*.webp, or --out-dir):
  - wanhuazhen.glb (uncompressed core glTF 2.0, metric Y-up, <= 5.5 MB)
  - wanhuazhen-hero.webp    (2940x1912, golden autumn afternoon elevated Plate 5 view)
  - wanhuazhen-front.webp   (1920x1200, #F2EFE9 studio ortho - South elevation)
  - wanhuazhen-side.webp    (1920x1200, #F2EFE9 studio ortho - West elevation)
  - wanhuazhen-oblique.webp (1920x1200, #F2EFE9 studio oblique overview)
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
    parser = argparse.ArgumentParser(description="Build Wanhuazhen 3D scene")
    parser.add_argument("--out-dir", type=str, default=None, help="Custom output directory")
    parser.add_argument("--glb-only", action="store_true", help="Export GLB without rendering views")
    parser.add_argument("--samples", type=int, default=36, help="Cycles hero render samples")
    return parser.parse_args(argv)


ARGS = parse_args()
if ARGS.out_dir:
    OUT_DIR = Path(ARGS.out_dir).resolve()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    GLB_PATH = OUT_DIR / "wanhuazhen.glb"
    RENDERS_DIR = OUT_DIR / "renders"
    RENDERS_DIR.mkdir(parents=True, exist_ok=True)
else:
    GLB_PATH = ROOT / "public" / "models" / "wanhuazhen.glb"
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
            "Paving_Joints", (0.45, 0.42, 0.38), roughness=0.76, noise_scale=3.0, noise_strength=0.15
        ),
        "brick_maze": make_pbr_mat(
            "Brick_Maze_PinkGrey", (0.48, 0.37, 0.33), roughness=0.76, noise_scale=5.5, noise_strength=0.22
        ),
        "brick_gray": make_pbr_mat(
            "Brick_Gray", (0.43, 0.43, 0.45), roughness=0.78, noise_scale=4.2, noise_strength=0.18
        ),
        "wall_red": make_pbr_mat(
            "Hall_Red_Wall", (0.54, 0.14, 0.12), roughness=0.58, noise_scale=3.5, noise_strength=0.15
        ),
        "roof_green": make_pbr_mat(
            "Tile_Glazed_Green", (0.08, 0.29, 0.17), roughness=0.22, specular=0.72, coat_weight=0.62, noise_scale=5.0, noise_strength=0.12
        ),
        "roof_gold": make_pbr_mat(
            "Tile_Glazed_Gold", (0.79, 0.56, 0.11), roughness=0.22, specular=0.75, coat_weight=0.65, noise_scale=5.0, noise_strength=0.12
        ),
        "gold_ornament": make_pbr_mat(
            "Gilded_Bronze", (0.86, 0.67, 0.21), roughness=0.25, metallic=0.88, specular=0.80
        ),
        "copper_dome": make_pbr_mat(
            "Cupola_Slate_Bronze", (0.31, 0.36, 0.34), roughness=0.38, metallic=0.35, specular=0.62, noise_scale=4.0, noise_strength=0.14
        ),
        "timber_plank": make_pbr_mat(
            "Timber_Bridge_Deck", (0.34, 0.24, 0.15), roughness=0.72, noise_scale=4.2, noise_strength=0.20
        ),
        "timber_dark": make_pbr_mat(
            "Timber_Dark", (0.19, 0.13, 0.09), roughness=0.62, noise_scale=4.0, noise_strength=0.15
        ),
        "glass_dark": make_pbr_mat(
            "Window_Glass_Dark", (0.09, 0.12, 0.14), roughness=0.12, specular=0.88, coat_weight=0.55
        ),
        "water_pool": make_pbr_mat(
            "Water_Moat", (0.04, 0.17, 0.17), roughness=0.08, specular=0.78, coat_weight=0.75, coat_roughness=0.05
        ),
        "rock_taihu": make_pbr_mat(
            "Rock_Taihu", (0.33, 0.31, 0.29), roughness=0.82, noise_scale=3.0, noise_strength=0.22
        ),
        "grass": make_pbr_mat(
            "Grass_Lawn", (0.14, 0.23, 0.08), roughness=0.88, noise_scale=2.0, noise_strength=0.20
        ),
        "pine": make_pbr_mat(
            "Cypress_Topiary", (0.07, 0.16, 0.07), roughness=0.78, noise_scale=2.4, noise_strength=0.20
        ),
        "willow": make_pbr_mat(
            "Willow_Arbor", (0.20, 0.28, 0.10), roughness=0.75, noise_scale=2.8, noise_strength=0.20
        ),
        "autumn": make_pbr_mat(
            "Autumn_Canopy", (0.57, 0.41, 0.09), roughness=0.74, noise_scale=2.5, noise_strength=0.20
        ),
        "bark": make_pbr_mat(
            "Tree_Bark", (0.21, 0.15, 0.10), roughness=0.88, noise_scale=4.0, noise_strength=0.22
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
# 3. Architectural Helpers
# ---------------------------------------------------------------------------
def add_maze_segment(mg, p0, p1, z0=0.0, h=1.36, thick=0.40):
    """Brick maze wall segment with base plinth, carved swastika/scroll fret band & stone coping."""
    dx = p1[0] - p0[0]
    dy = p1[1] - p0[1]
    length = math.hypot(dx, dy)
    if length < 0.15:
        return
    cx = 0.5 * (p0[0] + p1[0])
    cy = 0.5 * (p0[1] + p1[1])
    ang = math.atan2(dy, dx)
    # Base plinth
    mg.add_box(cx, cy, z0 + 0.11, length + 0.04, thick + 0.10, 0.22, "granite_dark", rot_z=ang)
    # Main brick core
    mg.add_box(cx, cy, z0 + h * 0.50, length, thick, h - 0.16, "brick_maze", rot_z=ang)
    # Carved marble horizontal fretwork band along both faces (slightly proud so visible from afar)
    mg.add_box(cx, cy, z0 + h * 0.54, max(0.08, length - 0.06), thick + 0.06, 0.34, "marble_carved", rot_z=ang)
    # Moulded stone coping cap
    mg.add_box(cx, cy, z0 + h - 0.05, length + 0.08, thick + 0.14, 0.12, "marble_white", rot_z=ang)


def add_maze_polyline(mg, pts, z0=0.0, h=1.36, thick=0.40, topiary_every=0):
    """Place chained brick wall segments and optional wall-flanking spherical topiary shrubs."""
    for i in range(len(pts) - 1):
        add_maze_segment(mg, pts[i], pts[i + 1], z0=z0, h=h, thick=thick)
    if topiary_every > 0:
        for i in range(0, len(pts), topiary_every):
            tx, ty = pts[i]
            mg.add_cyl(tx, ty, z0 + h + 0.12, 0.22, 0.26, 0.22, 8, "marble_carved")
            mg.add_ico(tx, ty, z0 + h + 0.44, 0.26, 0.26, 0.24, "pine", subdiv=1)


def add_balustrade_line(mg, p0, p1, z0, h=0.84, step=1.1):
    dx = p1[0] - p0[0]
    dy = p1[1] - p0[1]
    L = math.hypot(dx, dy)
    if L < 0.2:
        return
    ang = math.atan2(dy, dx)
    cx = 0.5 * (p0[0] + p1[0])
    cy = 0.5 * (p0[1] + p1[1])
    mg.add_box(cx, cy, z0 + 0.08, L + 0.06, 0.22, 0.16, "marble_white", rot_z=ang)
    mg.add_box(cx, cy, z0 + h - 0.06, L + 0.08, 0.24, 0.12, "marble_white", rot_z=ang)
    mg.add_box(cx, cy, z0 + h * 0.48, L * 0.94, 0.10, h * 0.52, "marble_carved", rot_z=ang)
    n = max(2, int(round(L / step)) + 1)
    for k in range(n):
        t = k / (n - 1)
        px = p0[0] + dx * t
        py = p0[1] + dy * t
        mg.add_box(px, py, z0 + h * 0.52, 0.26, 0.26, h + 0.10, "marble_white", rot_z=ang)


def add_curved_balustrade(mg, cx, cy, radius, a0, a1, z0, h=0.86, segs=12):
    pts = [(cx + radius * math.cos(a0 + (a1 - a0) * i / segs), cy + radius * math.sin(a0 + (a1 - a0) * i / segs)) for i in range(segs + 1)]
    for i in range(segs):
        p0, p1 = pts[i], pts[i + 1]
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        L = math.hypot(dx, dy)
        ang = math.atan2(dy, dx)
        mx, my = 0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1])
        mg.add_box(mx, my, z0 + 0.08, L + 0.04, 0.24, 0.16, "marble_white", rot_z=ang)
        mg.add_box(mx, my, z0 + h - 0.06, L + 0.06, 0.26, 0.12, "marble_white", rot_z=ang)
        mg.add_box(mx, my, z0 + h * 0.48, L * 0.90, 0.11, h * 0.50, "marble_carved", rot_z=ang)
        if i % 2 == 0:
            mg.add_box(p0[0], p0[1], z0 + h * 0.54, 0.28, 0.28, h + 0.10, "marble_white", rot_z=ang)


def add_pineapple_gate(mg, cx, cy, z0=0.0, rot_z=0.0, w=5.6, h=4.1):
    """Baroque twin-pier gateway with segmental arch and signature carved pineapple finials (Plate 5)."""
    u = (math.cos(rot_z), math.sin(rot_z))
    n = (-math.sin(rot_z), math.cos(rot_z))

    def place_box(lu, ln, cz, su, sn, sv, mk):
        mg.add_box(cx + u[0] * lu + n[0] * ln, cy + u[1] * lu + n[1] * ln, cz, su, sn, sv, mk, rot_z=rot_z)

    # Flanking square marble-and-brick piers + wing pilasters
    pier_x = w * 0.38
    for sgn in (-1, 1):
        place_box(sgn * pier_x, 0.0, z0 + 0.35, 1.35, 1.35, 0.70, "granite_dark")
        place_box(sgn * pier_x, 0.0, z0 + h * 0.50, 1.12, 1.12, h - 0.70, "brick_gray")
        place_box(sgn * pier_x, 0.0, z0 + h * 0.50, 1.18, 0.88, h - 0.80, "marble_white")
        # Pier capital cornice
        place_box(sgn * pier_x, 0.0, z0 + h + 0.14, 1.42, 1.42, 0.28, "marble_white")
        # Urn base & carved pineapple finial atop each pier
        px = cx + u[0] * (sgn * pier_x)
        py = cy + u[1] * (sgn * pier_x)
        mg.add_cyl(px, py, z0 + h + 0.42, 0.32, 0.24, 0.28, 10, "marble_white")
        mg.add_ico(px, py, z0 + h + 0.88, 0.30, 0.30, 0.40, "marble_carved", subdiv=2)
        mg.add_cyl(px, py, z0 + h + 1.35, 0.16, 0.03, 0.24, 8, "marble_carved")

    # Central masonry arch jambs & overhead curved arch lintel
    arch_r = pier_x - 0.56
    arch_spring_z = z0 + h * 0.62
    for sgn in (-1, 1):
        place_box(sgn * (arch_r + 0.18), 0.0, z0 + h * 0.32, 0.36, 0.92, h * 0.64, "marble_white")
    # Arch ring & curved Baroque entablature cap
    segs = 10
    for i in range(segs):
        a0 = math.pi * i / segs
        a1 = math.pi * (i + 1) / segs
        am = 0.5 * (a0 + a1)
        lu = -(arch_r + 0.14) * math.cos(am)
        lz = arch_spring_z + (arch_r * 0.52) * math.sin(am)
        seg_w = (math.pi * arch_r / segs) + 0.14
        place_box(lu, 0.0, lz, seg_w, 0.92, 0.44, "marble_white")
        place_box(lu, 0.0, lz + 0.42, seg_w + 0.04, 0.80, 0.46, "brick_maze")
        place_box(lu, 0.0, lz + 0.72, seg_w + 0.10, 1.06, 0.18, "marble_white")


def add_topiary_tree(mg, cx, cy, z0=0.0, scale=1.0):
    """Clipped conical/tiered courtyard evergreen topiary shown throughout Plate 5."""
    mg.add_cyl(cx, cy, z0 + 0.12 * scale, 0.24 * scale, 0.20 * scale, 0.24 * scale, 8, "granite_dark")
    mg.add_cyl(cx, cy, z0 + 0.55 * scale, 0.09 * scale, 0.07 * scale, 0.90 * scale, 6, "bark")
    mg.add_ico(cx, cy, z0 + 0.78 * scale, 0.38 * scale, 0.38 * scale, 0.32 * scale, "pine", subdiv=1)
    mg.add_ico(cx, cy, z0 + 1.24 * scale, 0.27 * scale, 0.27 * scale, 0.25 * scale, "pine", subdiv=1)
    mg.add_ico(cx, cy, z0 + 1.62 * scale, 0.15 * scale, 0.15 * scale, 0.16 * scale, "pine", subdiv=1)


def add_umbrella_arbor(mg, cx, cy, z0=0.0, radius=3.3, height=3.8):
    """Signature Plate 5 umbrella-shaped weeping willow arbor shading each maze quadrant."""
    mg.add_cyl(cx, cy, z0 + height * 0.48, 0.24, 0.15, height * 0.96, 8, "bark")
    # Circular bench/table beneath arbor
    mg.add_cyl(cx, cy, z0 + 0.45, 0.75, 0.75, 0.14, 10, "marble_white")
    mg.add_cyl(cx, cy, z0 + 0.22, 0.28, 0.28, 0.40, 8, "marble_carved")
    # Layered organic weeping dome canopy (multiple overlapping clusters, no rigid column legs)
    mg.add_ico(cx, cy, z0 + height * 0.95, radius * 0.96, radius * 0.96, height * 0.26, "willow", subdiv=2)
    for k in range(12):
        ang = 2.0 * math.pi * k / 12.0
        rx = cx + (radius * 0.78) * math.cos(ang)
        ry = cy + (radius * 0.78) * math.sin(ang)
        mg.add_ico(rx, ry, z0 + height * 0.76, 0.85, 0.85, 0.56, "willow", subdiv=1)
        mg.add_cyl(rx * 0.97 + cx * 0.03, ry * 0.97 + cy * 0.03, z0 + height * 0.58, 0.10, 0.22, height * 0.36, 6, "willow")


# ---------------------------------------------------------------------------
# 4. Central Octagonal Baroque-Chinese Cupola Kiosk (Plate 5 Centerpiece)
# ---------------------------------------------------------------------------
def build_central_kiosk(mats):
    ki = MeshGroup("Central_Octagonal_Kiosk", mats)
    cx, cy = 0.0, -1.0  # slightly south of geometric maze midpoint per Plate 5 balance

    # Open paved central octagonal-square plaza (NO inner moat around kiosk!)
    ki.add_box(cx, cy, -0.02, 17.6, 17.2, 0.08, "paving_stone")
    for px in (-6.0, -3.0, 0.0, 3.0, 6.0):
        ki.add_box(cx + px, cy, 0.022, 0.08, 16.8, 0.015, "paving_dark")
    for py in (-6.0, -3.0, 0.0, 3.0, 6.0):
        ki.add_box(cx, cy + py, 0.022, 16.8, 0.08, 0.015, "paving_dark")

    # Stepped rectangular stone podium under central kiosk
    pod_h = 1.95
    ki.add_box(cx, cy, 0.14, 5.8, 5.6, 0.28, "granite_dark")
    ki.add_box(cx, cy, 0.28 + 0.82, 5.0, 4.9, 1.64, "marble_white")
    # Carved relief dragon/scroll panels on South & North podium faces
    for sy in (-1, 1):
        ki.add_box(cx, cy + sy * 2.48, 1.08, 3.4, 0.14, 1.08, "brick_maze")
        ki.add_box(cx, cy + sy * 2.53, 1.08, 2.9, 0.10, 0.82, "marble_carved")
    ki.add_box(cx, cy, pod_h - 0.06, 5.6, 5.6, 0.16, "marble_white")

    # Circular outer platform & embracing twin semicircular staircases (Plate 5 signature!)
    arm_r = 4.65
    ki.add_cyl(cx, cy, 0.08, arm_r + 0.25, arm_r + 0.25, 0.16, 24, "granite_dark")
    # Twin curved stair ramps rising from South landing (angle -pi/2) around East & West to North (angle +pi/2)
    steps = 12
    for side in (-1, 1):  # -1 = West stair arc, +1 = East stair arc
        for i in range(steps):
            t0 = i / steps
            t1 = (i + 1) / steps
            tm = 0.5 * (t0 + t1)
            # Sweeps from -0.44*pi (front left/right) out around +-0.10*pi to +0.55*pi
            ang = -0.5 * math.pi + side * (0.14 * math.pi + tm * 0.92 * math.pi)
            rx = cx + (arm_r - 0.72) * math.cos(ang)
            ry = cy + (arm_r - 0.72) * math.sin(ang)
            sz_top = 0.22 + tm * (pod_h - 0.26)
            ki.add_box(rx, ry, sz_top * 0.5, 1.15, 1.05, sz_top, "marble_white", rot_z=ang)
        # Outer curved marble balustrade wrapping the podium & stairs
        if side < 0:
            add_curved_balustrade(ki, cx, cy, arm_r - 0.10, -0.62 * math.pi, -1.42 * math.pi, 0.16, h=0.92, segs=12)
        else:
            add_curved_balustrade(ki, cx, cy, arm_r - 0.10, -0.38 * math.pi, 0.42 * math.pi, 0.16, h=0.92, segs=12)
    # South axial entrance steps connecting plaza to curved stair vestibule
    for s in range(4):
        ki.add_box(cx, cy - 4.75 + s * 0.34, 0.08 + s * 0.10, 2.4, 0.38, 0.20, "marble_white")

    # Upper octagonal kiosk deck (Z = pod_h)
    oct_r = 3.25
    ki.add_cyl(cx, cy, pod_h + 0.08, oct_r + 0.25, oct_r + 0.25, 0.18, 8, "marble_white", rot_z=math.pi / 8)

    # Interior octagonal imperial dais/balustrade visible through open Baroque arches
    ki.add_cyl(cx, cy, pod_h + 0.35, 1.10, 1.02, 0.45, 8, "marble_carved", rot_z=math.pi / 8)
    ki.add_cyl(cx, cy, pod_h + 0.78, 0.62, 0.52, 0.45, 8, "gold_ornament", rot_z=math.pi / 8)

    # 8 carved Baroque columns + 8 open Baroque stone arches + entablature frieze (Z = pod_h .. 6.25)
    col_r = 2.85
    col_h = 3.35
    col_z = pod_h + 0.17 + col_h * 0.5
    arch_spring_z = pod_h + 0.17 + col_h
    pts_8 = [
        (cx + col_r * math.cos(math.pi / 8 + 2.0 * math.pi * k / 8), cy + col_r * math.sin(math.pi / 8 + 2.0 * math.pi * k / 8))
        for k in range(8)
    ]
    for px, py in pts_8:
        ki.add_box(px, py, pod_h + 0.30, 0.52, 0.52, 0.28, "granite_dark")
        ki.add_cyl(px, py, col_z, 0.20, 0.17, col_h - 0.18, 12, "marble_white")
        ki.add_box(px, py, arch_spring_z - 0.06, 0.50, 0.50, 0.22, "marble_carved")

    # 8 Open Baroque arches + low stone guard balustrades between piers
    for k in range(8):
        p0 = pts_8[k]
        p1 = pts_8[(k + 1) % 8]
        ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
        mx, my = 0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1])
        span = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        # Low balustrade except South front face (k == 5/6 check: front is -Y at angle ~ -pi/2)
        if my > cy - 2.35:
            ki.add_box(mx, my, pod_h + 0.50, span * 0.72, 0.16, 0.56, "marble_carved", rot_z=ang)
        # Round arch ring above columns
        arc_r = span * 0.44
        for s in range(7):
            a0 = math.pi * s / 7
            a1 = math.pi * (s + 1) / 7
            am = 0.5 * (a0 + a1)
            ux = math.cos(ang)
            uy = math.sin(ang)
            ax = mx - ux * arc_r * math.cos(am)
            ay = my - uy * arc_r * math.cos(am)
            az = arch_spring_z + arc_r * 0.55 * math.sin(am)
            ki.add_box(ax, ay, az, (math.pi * arc_r / 7) + 0.08, 0.42, 0.26, "marble_white", rot_z=ang)
        # Carved Baroque entablature cornice & frieze ring above arches
        ki.add_box(mx, my, arch_spring_z + 0.78, span + 0.18, 0.50, 0.44, "brick_maze", rot_z=ang)
        ki.add_box(mx, my, arch_spring_z + 0.98, span + 0.28, 0.62, 0.22, "marble_white", rot_z=ang)

    # Chinese upturned glazed-tile eave ring crowning the Baroque octagon (Plate 5!)
    eave_z = arch_spring_z + 1.15
    ki.add_cyl(cx, cy, eave_z + 0.16, 3.65, 2.85, 0.42, 8, "roof_green", rot_z=math.pi / 8)
    for k in range(8):
        px = cx + 3.58 * math.cos(math.pi / 8 + 2.0 * math.pi * k / 8)
        py = cy + 3.58 * math.sin(math.pi / 8 + 2.0 * math.pi * k / 8)
        ang = math.pi / 8 + 2.0 * math.pi * k / 8
        ki.add_box(px, py, eave_z + 0.26, 0.70, 0.22, 0.24, "roof_gold", rot_z=ang)
        ki.add_ico(px * 1.03, py * 1.03, eave_z + 0.44, 0.10, 0.10, 0.14, "gold_ornament", subdiv=1)

    # Ribbed Baroque cupola dome rising above the Chinese eave collar (Z = 6.7 .. 9.35)
    dome_base_z = eave_z + 0.36
    dome_rings = [
        (0.00, 2.65),
        (0.45, 2.52),
        (0.95, 2.22),
        (1.45, 1.75),
        (1.92, 1.18),
        (2.28, 0.78),
    ]
    for i in range(len(dome_rings) - 1):
        z0_off, r0 = dome_rings[i]
        z1_off, r1 = dome_rings[i + 1]
        h_seg = z1_off - z0_off
        ki.add_cyl(cx, cy, dome_base_z + 0.5 * (z0_off + z1_off), r0, r1, h_seg + 0.02, 16, "copper_dome", rot_z=math.pi / 16)
    # 8 raised white-marble cupola ribs converging on the lantern
    for k in range(8):
        ang = math.pi / 8 + 2.0 * math.pi * k / 8
        pts_rib = [
            (
                cx + (r + 0.08) * math.cos(ang),
                cy + (r + 0.08) * math.sin(ang),
                dome_base_z + dz,
            )
            for dz, r in dome_rings
        ]
        ki.add_tube(pts_rib, 0.11, 6, "marble_white")

    # Miniature open octagonal lantern cupola + gilded imperial spire finial (Z = 9.0 .. 11.1)
    lan_z = dome_base_z + 2.28
    ki.add_cyl(cx, cy, lan_z + 0.08, 0.86, 0.86, 0.18, 8, "marble_white", rot_z=math.pi / 8)
    for k in range(8):
        ang = math.pi / 8 + 2.0 * math.pi * k / 8
        ki.add_cyl(cx + 0.66 * math.cos(ang), cy + 0.66 * math.sin(ang), lan_z + 0.48, 0.08, 0.07, 0.66, 6, "marble_white")
    ki.add_cyl(cx, cy, lan_z + 0.84, 0.90, 0.72, 0.22, 8, "roof_gold", rot_z=math.pi / 8)
    ki.add_cyl(cx, cy, lan_z + 1.08, 0.68, 0.18, 0.36, 8, "copper_dome", rot_z=math.pi / 8)
    ki.add_ico(cx, cy, lan_z + 1.38, 0.18, 0.18, 0.22, "gold_ornament", subdiv=1)
    ki.add_cyl(cx, cy, lan_z + 1.66, 0.09, 0.02, 0.44, 8, "gold_ornament")

    ki.finalize()


# ---------------------------------------------------------------------------
# 5. Brick Fretwork Maze, S-Curved Baroque Walls, Topiaries & 4 Weeping Arbors
# ---------------------------------------------------------------------------
def build_maze_and_garden(mats):
    mz = MeshGroup("Maze_Walls_And_Garden", mats)

    # Maze raised earthen/stone base plinth: X = -25.2..25.2 (50.4m), Y = -20.0..20.0 (40.0m)
    mz.add_box(0.0, 0.0, -0.05, 51.4, 41.0, 0.10, "paving_stone")

    # Outer rectangular maze perimeter walls with South (X=0,Y=-20), West/East (Y=-2), North (X=0,Y=20) openings
    add_maze_polyline(mz, [(-25.2, -20.0), (-2.3, -20.0)], topiary_every=0)
    add_maze_polyline(mz, [(2.3, -20.0), (25.2, -20.0)], topiary_every=0)
    add_maze_polyline(mz, [(-25.2, 20.0), (-3.8, 20.0)], topiary_every=0)
    add_maze_polyline(mz, [(3.8, 20.0), (25.2, 20.0)], topiary_every=0)
    add_maze_polyline(mz, [(-25.2, -20.0), (-25.2, -4.4)], topiary_every=0)
    add_maze_polyline(mz, [(-25.2, 0.4), (-25.2, 20.0)], topiary_every=0)
    add_maze_polyline(mz, [(25.2, -20.0), (25.2, -4.4)], topiary_every=0)
    add_maze_polyline(mz, [(25.2, 0.4), (25.2, 20.0)], topiary_every=0)

    # Central plaza framing low diamond/octagonal curb walls (leaving South, North, W/E passes open)
    for sx in (-1, 1):
        add_maze_polyline(mz, [(sx * 3.0, -10.2), (sx * 8.6, -10.2), (sx * 9.8, -6.5), (sx * 9.8, 4.5), (sx * 8.6, 8.2), (sx * 3.2, 8.2)])

    # South zone concentric parallel E-W corridors (Y = -17.4, -14.8, -12.4) with vestibule & baffles
    add_maze_polyline(mz, [(-2.3, -20.0), (-2.3, -15.8), (-6.8, -15.8)])
    add_maze_polyline(mz, [(2.3, -20.0), (2.3, -15.8), (6.8, -15.8)])
    for sx in (-1, 1):
        add_maze_polyline(mz, [(sx * 4.5, -17.5), (sx * 22.8, -17.5)])
        add_maze_polyline(mz, [(sx * 10.2, -15.0), (sx * 22.8, -15.0), (sx * 22.8, -12.5)])
        add_maze_polyline(mz, [(sx * 2.8, -12.6), (sx * 12.6, -12.6)])
        add_maze_polyline(mz, [(sx * 19.2, -12.6), (sx * 22.8, -12.6), (sx * 22.8, -6.5)])
        # Short N-S cross baffles
        add_maze_segment(mz, (sx * 8.5, -17.5), (sx * 8.5, -15.0))
        add_maze_segment(mz, (sx * 15.6, -15.0), (sx * 15.6, -12.6))
        add_maze_segment(mz, (sx * 20.8, -17.5), (sx * 20.8, -15.0))

    # Signature Plate 5 symmetrical S-CURVED SERPENTINE BAROQUE WALLS flanking Central Plaza!
    for sx in (-1, 1):
        # Inner S-curve framing the SW/SE and center flanks (X ~ 9.8..16.5, Y ~ -9.5..+2.0)
        pts_s1 = []
        for i in range(13):
            t = i / 12.0
            yy = -9.6 + t * 11.4
            xx = sx * (12.2 + 2.6 * math.sin(t * math.pi * 1.65))
            pts_s1.append((xx, yy))
        add_maze_polyline(mz, pts_s1)

        # Outer sweeping curved horseshoe arc embracing the mid-flanks (X ~ 16..23, Y ~ -8.5..+1.5)
        pts_s2 = []
        for i in range(11):
            t = i / 10.0
            yy = -8.6 + t * 9.8
            xx = sx * (18.4 - 2.3 * math.sin(t * math.pi * 1.35))
            pts_s2.append((xx, yy))
        add_maze_polyline(mz, pts_s2)

        # Transverse connecting labyrinth ribs between S-curves and outer gate corridors
        add_maze_segment(mz, (sx * 14.5, -5.2), (sx * 21.8, -5.2))
        add_maze_segment(mz, (sx * 12.4, -0.8), (sx * 17.8, -0.8))
        add_maze_segment(mz, (sx * 21.5, -4.4), (sx * 25.2, -4.4))
        add_maze_segment(mz, (sx * 21.5, 0.4), (sx * 25.2, 0.4))

    # North zone rectilinear labyrinth corridors (Y = +4.6..+17.5)
    for sx in (-1, 1):
        add_maze_polyline(mz, [(sx * 10.0, 5.2), (sx * 22.8, 5.2)])
        add_maze_polyline(mz, [(sx * 4.2, 10.6), (sx * 22.8, 10.6)])
        add_maze_polyline(mz, [(sx * 4.2, 13.4), (sx * 18.8, 13.4)])
        add_maze_polyline(mz, [(sx * 3.8, 16.6), (sx * 22.8, 16.6)])
        # Vertical cross walls & north corridor joints
        add_maze_segment(mz, (sx * 11.4, 5.2), (sx * 11.4, 10.6))
        add_maze_segment(mz, (sx * 17.2, 5.2), (sx * 17.2, 8.2))
        add_maze_segment(mz, (sx * 22.8, 5.2), (sx * 22.8, 16.6))
        add_maze_segment(mz, (sx * 9.5, 13.4), (sx * 9.5, 16.6))
        add_maze_segment(mz, (sx * 15.2, 13.4), (sx * 15.2, 16.6))
        add_maze_segment(mz, (sx * 19.8, 10.6), (sx * 19.8, 13.4))
        add_maze_segment(mz, (sx * 3.8, 16.6), (sx * 3.8, 20.0))

    # Four Signature Umbrella-Shaped Weeping Arbor Trees in the 4 maze quadrants (Plate 5!)
    for ax, ay in [(-16.6, -11.4), (16.6, -11.4), (-15.8, 4.2), (15.8, 4.2)]:
        add_umbrella_arbor(mz, ax, ay, z0=0.0, radius=3.15, height=3.75)

    # Regular clipped tiered cypress topiaries lining corridors & corners (~48 plants, faithful to Plate 5!)
    topiary_pts = []
    for sx in (-1, 1):
        topiary_pts.extend([
            (sx * 4.8, -18.8), (sx * 9.5, -18.8), (sx * 14.5, -18.8), (sx * 19.8, -18.8),
            (sx * 6.5, -16.2), (sx * 12.2, -16.2), (sx * 18.0, -16.2),
            (sx * 5.8, -13.8), (sx * 10.8, -13.8),
            (sx * 10.8, -7.8), (sx * 14.6, -7.2), (sx * 19.8, -7.2),
            (sx * 11.4, -2.6), (sx * 15.5, -2.8), (sx * 20.5, -2.0),
            (sx * 10.8, 2.2), (sx * 14.4, 2.4), (sx * 20.6, 2.6),
            (sx * 6.8, 9.2), (sx * 12.8, 9.2), (sx * 19.2, 9.2),
            (sx * 6.8, 15.0), (sx * 12.8, 15.0), (sx * 19.4, 15.0),
            (sx * 8.2, 18.3), (sx * 16.0, 18.3),
        ])
    for tx, ty in topiary_pts:
        add_topiary_tree(mz, tx, ty, z0=0.0, scale=0.86)

    mz.finalize()


# ---------------------------------------------------------------------------
# 6. Pineapple Gateways, Outer Perimeter Walls & North Viewing Hall (Plate 5)
# ---------------------------------------------------------------------------
def build_gates_and_north_hall(mats):
    ga = MeshGroup("Gates_And_North_Hall", mats)

    # 1) South Main Pineapple Gateway (Y = -20.0, facing -Y) + short axial stone forecourt
    add_pineapple_gate(ga, 0.0, -20.0, z0=0.0, rot_z=0.0, w=5.8, h=4.2)
    ga.add_box(0.0, -21.2, 0.01, 6.2, 2.6, 0.06, "paving_stone")

    # 2) West & East Side Pineapple Gateways (X = -25.2 / +25.2, Y = -2.0)
    add_pineapple_gate(ga, -25.2, -2.0, z0=0.0, rot_z=math.pi / 2, w=5.2, h=3.8)
    add_pineapple_gate(ga, 25.2, -2.0, z0=0.0, rot_z=math.pi / 2, w=5.2, h=3.8)

    # 3) Outer angled brick garden enclosure walls outside East & West moats (Plate 5 upper flanks!)
    for sx in (-1, 1):
        p_front = (sx * 39.0, -16.0)
        p_mid = (sx * 34.5, -2.0)
        p_back = (sx * 31.5, 22.0)
        for q0, q1 in [(p_front, p_mid), (p_mid, p_back)]:
            dx, dy = q1[0] - q0[0], q1[1] - q0[1]
            L = math.hypot(dx, dy)
            ang = math.atan2(dy, dx)
            mx, my = 0.5 * (q0[0] + q1[0]), 0.5 * (q0[1] + q1[1])
            ga.add_box(mx, my, 1.55, L, 0.55, 3.10, "brick_gray", rot_z=ang)
            ga.add_box(mx, my, 3.18, L + 0.12, 0.72, 0.18, "granite_dark", rot_z=ang)
        # Small pitched-roof brick side utility gates near Y ~ +5..+8 on outer enclosure walls
        gx, gy = sx * 33.4, 7.5
        ga.add_box(gx, gy, 2.0, 1.8, 2.8, 4.0, "brick_gray")
        ga.add_box(gx, gy, 4.25, 2.3, 3.3, 0.55, "roof_green")

    # 4) North Viewing Hall (万花阵北台楼, Y = +24.4) on raised stone-balustraded terrace (Plate 5!)
    ny = 24.4
    ter_h = 1.65
    ga.add_box(0.0, ny, 0.12, 19.6, 8.6, 0.24, "granite_dark")
    ga.add_box(0.0, ny, 0.24 + (ter_h - 0.24) * 0.5, 18.6, 7.8, ter_h - 0.24, "marble_white")
    ga.add_box(0.0, ny, ter_h - 0.05, 19.0, 8.2, 0.12, "marble_white")
    # South terrace stairs flanking central view line
    for s in range(7):
        ga.add_box(0.0, 20.1 + s * 0.30, 0.12 + s * 0.22, 4.8, 0.34, 0.24, "marble_white")
    for sx in (-1, 1):
        add_balustrade_line(ga, (sx * 2.5, 20.4), (sx * 9.2, 20.4), ter_h, h=0.84, step=1.3)
        add_balustrade_line(ga, (sx * 9.2, 20.4), (sx * 9.2, 28.0), ter_h, h=0.84, step=1.3)

    # 5-Bay Rectangular Baroque-Chinese Viewing Hall above terrace (Z = 1.65 .. 6.2 m)
    hw, hd, hh = 13.8, 5.4, 4.2
    hz0 = ter_h
    ga.add_box(0.0, ny, hz0 + hh * 0.5, hw, hd, hh, "brick_gray")
    ga.add_box(0.0, ny, hz0 + 0.30, hw + 0.24, hd + 0.24, 0.60, "marble_white")
    ga.add_box(0.0, ny, hz0 + hh + 0.16, hw + 0.42, hd + 0.42, 0.32, "marble_white")
    # 5 arched Baroque openings on South front face
    bay_xs = [-4.8, -2.4, 0.0, 2.4, 4.8]
    yf = ny - hd * 0.5
    for bx in bay_xs:
        ga.add_box(bx, yf - 0.03, hz0 + 2.05, 1.48, 0.06, 2.55, "glass_dark")
        ga.add_box(bx, yf - 0.07, hz0 + 2.05, 0.06, 0.05, 2.50, "timber_dark")
        ga.add_box(bx, yf - 0.07, hz0 + 2.20, 1.44, 0.05, 0.06, "timber_dark")
        for sgn in (-1, 1):
            ga.add_box(bx + sgn * 0.86, yf - 0.11, hz0 + 2.05, 0.24, 0.22, 2.65, "marble_white")
        ga.add_box(bx, yf - 0.13, hz0 + 3.45, 1.96, 0.26, 0.28, "marble_white")
    # Pitched single-eave green-glazed tile roof + ridge finials on North Hall
    roof_z = hz0 + hh + 0.32
    layers = 7
    for k in range(layers):
        t = k / (layers - 1)
        lw = (hw + 1.8) - t * 3.8
        ld = (hd + 1.8) - t * (hd + 1.4)
        lz = roof_z + 0.24 + t * 2.15
        ga.add_box(0.0, ny, lz, lw, max(0.32, ld), 0.32, "roof_green")
    ga.add_box(0.0, ny, roof_z + 2.52, hw - 1.8, 0.28, 0.26, "roof_gold")
    for sx in (-1, 1):
        ga.add_ico(sx * (hw * 0.5 - 1.0), ny, roof_z + 2.86, 0.22, 0.22, 0.36, "gold_ornament", subdiv=1)

    ga.finalize()


# ---------------------------------------------------------------------------
# 7. Moats, Rockery Banks, South Timber-Stone Bridge & Side Footbridges
# ---------------------------------------------------------------------------
def build_moats_and_bridges(mats):
    mb = MeshGroup("Moats_Rocks_And_Bridges", mats)

    # Outer limestone promenade walk framing the maze outside walls (Z = -0.02)
    mb.add_box(0.0, -21.8, -0.04, 56.4, 3.6, 0.12, "paving_stone")
    mb.add_box(-26.8, 0.0, -0.04, 3.4, 46.0, 0.12, "paving_stone")
    mb.add_box(26.8, 0.0, -0.04, 3.4, 46.0, 0.12, "paving_stone")

    # Continuous garden moat wrapping South, West, East (water strictly at Z = -0.90)
    mb.add_box(0.0, -27.4, -0.92, 68.0, 7.6, 0.10, "water_pool")
    mb.add_box(-30.5, -2.0, -0.92, 5.2, 54.0, 0.10, "water_pool")
    mb.add_box(30.5, -2.0, -0.92, 5.2, 54.0, 0.10, "water_pool")

    # South broad axial timber-and-stone bridge (X = 0, Y = -32.2..-20.2)
    mb.add_box(0.0, -26.2, -0.08, 4.8, 12.2, 0.28, "timber_plank")
    for sx in (-1, 1):
        mb.add_box(sx * 2.25, -26.2, 0.08, 0.36, 12.2, 0.22, "marble_white")
        add_balustrade_line(mb, (sx * 2.25, -32.0), (sx * 2.25, -20.5), 0.16, h=0.86, step=1.45)
        # Bridge abutment stone piers under water
        for py in (-23.6, -28.8):
            mb.add_box(sx * 2.0, py, -0.58, 0.72, 1.4, 0.90, "granite_dark")

    # Foreground south lawn bank beyond the moat (Y = -44..-31.2) + left landing dock (full studio width)
    mb.add_box(0.0, -37.6, -0.22, 136.0, 12.8, 0.36, "grass")
    mb.add_box(-16.5, -30.5, -0.10, 2.8, 4.8, 0.22, "timber_plank")

    # West & East small arched wooden footbridges across side moats (at Y = -2.0, Plate 5!)
    for sx in (-1, 1):
        bx_c = sx * 30.2
        by_c = -2.0
        for s in range(7):
            t = s / 6.0 - 0.5
            px = bx_c + t * 5.2
            arch_dz = 0.45 * math.cos(t * math.pi)
            mb.add_box(px, by_c, -0.10 + arch_dz, 0.86, 2.0, 0.18, "timber_plank", rot_y=-t * 0.28)
        for sy in (-1, 1):
            add_balustrade_line(mb, (bx_c - 2.6, by_c + sy * 0.92), (bx_c + 2.6, by_c + sy * 0.92), 0.18, h=0.68, step=1.0)

    # Rugged limestone & Taihu rockery embankments lining South, West & East moat edges (Plate 5!)
    rng = random.Random(1786)
    for k in range(34):
        rx = -27.5 + k * 1.65 + rng.uniform(-0.35, 0.35)
        if abs(rx) < 2.7:
            continue
        sc = rng.uniform(0.65, 1.15)
        mb.add_ico(rx, -23.5 + rng.uniform(-0.3, 0.3), -0.45, 0.95 * sc, 0.85 * sc, 0.62 * sc, "rock_taihu", subdiv=1)
    for sx in (-1, 1):
        for k in range(28):
            ry = -23.0 + k * 1.68 + rng.uniform(-0.35, 0.35)
            if -3.6 < ry < -0.4:
                continue
            sc = rng.uniform(0.60, 1.10)
            mb.add_ico(sx * 28.2 + rng.uniform(-0.3, 0.3), ry, -0.45, 0.85 * sc, 0.95 * sc, 0.62 * sc, "rock_taihu", subdiv=1)
            mb.add_ico(sx * 33.0 + rng.uniform(-0.3, 0.3), ry, -0.40, 0.90 * sc, 1.05 * sc, 0.68 * sc, "rock_taihu", subdiv=1)

    mb.finalize()


# ---------------------------------------------------------------------------
# 8. North Wooded Hill, Hilltop Garden Pavilion & Outer Parkland Foliage
# ---------------------------------------------------------------------------
def build_landscape(mats):
    env = MeshGroup("Landscape_Hill_And_Trees", mats)

    # Outer lawn wings (strictly outside moat channels, flush with South & North grass!)
    env.add_box(-55.5, -2.0, -0.35, 45.0, 58.4, 0.40, "grass")
    env.add_box(55.5, -2.0, -0.35, 45.0, 58.4, 0.40, "grass")

    # Wooded earth hill rising gently behind the North Viewing Hall (Y = +27..+48, Plate 5!)
    for ix in range(-6, 7):
        hx = ix * 6.0
        for iy, h_rise in [(31.0, 2.2), (37.0, 4.8), (43.0, 6.2)]:
            falloff = max(0.35, 1.0 - (abs(hx) / 46.0) * 0.55)
            env.add_ico(hx, iy, h_rise * 0.36 * falloff - 0.5, 5.2, 4.6, h_rise * 0.62 * falloff, "grass", subdiv=1)
    env.add_box(0.0, 38.0, -0.40, 130.0, 28.0, 0.50, "grass")

    # Distant background Chinese double-eave square park pavilion peeking on hill ridge (Plate 5!)
    px, py, pz = -1.2, 36.8, 4.8
    env.add_box(px, py, pz + 0.35, 4.4, 4.4, 0.70, "marble_white")
    env.add_box(px, py, pz + 1.85, 3.6, 3.6, 2.30, "wall_red")
    env.add_box(px, py, pz + 3.22, 4.8, 4.8, 0.36, "roof_green")
    env.add_cyl(px, py, pz + 4.15, 2.4, 0.15, 1.65, 4, "roof_green", rot_z=math.pi / 4)
    env.add_ico(px, py, pz + 5.10, 0.22, 0.22, 0.28, "gold_ornament", subdiv=1)

    # Dense grove of tall backdrop trees on North hill & flanking garden wings (Plate 5)
    rng = random.Random(1786)
    for k in range(28):
        tx = -36.0 + k * 2.65 + rng.uniform(-0.7, 0.7)
        if abs(tx - px) < 2.8:
            continue
        ty = rng.uniform(29.5, 41.5)
        tz = 1.6 if ty < 34.0 else 3.8
        sc = rng.uniform(1.15, 1.65)
        mk = rng.choice(["pine", "willow", "autumn", "pine"])
        th = 4.2 * sc
        env.add_cyl(tx, ty, tz + th * 0.45, 0.24 * sc, 0.14 * sc, th, 6, "bark")
        for dx, dy, dz, r in [
            (0.0, 0.0, th + 1.4 * sc, 2.2 * sc),
            (-1.0 * sc, 0.6 * sc, th + 0.9 * sc, 1.6 * sc),
            (1.0 * sc, -0.7 * sc, th + 1.0 * sc, 1.5 * sc),
        ]:
            env.add_ico(tx + dx, ty + dy, tz + dz, r, r, r * 0.80, mk, subdiv=2)

    for sx in (-1, 1):
        # Keep West side (-1) clear in front of side gate/maze for legible Side ortho view; frame behind Y > +6
        for k in range(8):
            tx = sx * rng.uniform(36.0, 46.0)
            ty = 8.0 + k * 2.8 + rng.uniform(-0.5, 0.5)
            sc = rng.uniform(1.05, 1.45)
            mk = rng.choice(["pine", "willow", "autumn"])
            th = 3.8 * sc
            env.add_cyl(tx, ty, th * 0.45, 0.22 * sc, 0.13 * sc, th, 6, "bark")
            env.add_ico(tx, ty, th + 1.2 * sc, 2.0 * sc, 2.0 * sc, 1.7 * sc, mk, subdiv=2)

    env.finalize()


def build_hero_backdrop(mats):
    bd = MeshGroup("Hero_Backdrop", mats)
    # Kept strictly at Z = -1.35 so moat water (Z = -0.92) never gets occluded
    bd.add_box(0.0, 5.0, -1.35, 520.0, 480.0, 0.24, "grass")
    rng = random.Random(51786)
    for k in range(52):
        bx = -82.0 + k * 3.2 + rng.uniform(-0.7, 0.7)
        by = 44.0 + rng.uniform(0.0, 22.0)
        sc = rng.uniform(1.5, 2.2)
        mk = rng.choice(["pine", "pine", "willow", "autumn"])
        bd.add_cyl(bx, by, 5.2 + 2.4 * sc, 0.28 * sc, 0.16 * sc, 4.8 * sc, 6, "bark")
        bd.add_ico(bx, by, 5.2 + 5.2 * sc, 2.9 * sc, 2.9 * sc, 2.4 * sc, mk, subdiv=2)
    for sx in (-1, 1):
        for k in range(12):
            bx = sx * rng.uniform(37.0, 52.0)
            by = -18.0 + k * 3.2
            sc = rng.uniform(1.2, 1.7)
            mk = rng.choice(["pine", "willow", "autumn"])
            bd.add_cyl(bx, by, 2.2 * sc, 0.24 * sc, 0.14 * sc, 4.4 * sc, 6, "bark")
            bd.add_ico(bx, by, 4.8 * sc, 2.3 * sc, 2.3 * sc, 1.9 * sc, mk, subdiv=2)
    return bd.finalize()


# ---------------------------------------------------------------------------
# 9. Lighting, Cameras, GLB Export & Rendering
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
    sky.sun_rotation = math.radians(232.0)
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

    build_central_kiosk(mats)
    build_maze_and_garden(mats)
    build_gates_and_north_hall(mats)
    build_moats_and_bridges(mats)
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

    # Elevated axial/slightly-SW bird's-eye echoing Plate 5 with clear Beijing autumn sky band
    cam_hero = add_camera("Cam_Hero", (-3.2, -55.0, 17.5), (0.0, 2.0, 3.6), lens=29.5)
    scene.camera = cam_hero
    tmp_hero = RENDERS_DIR / "_tmp_hero.png"
    scene.render.filepath = str(tmp_hero)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_hero, RENDERS_DIR / "wanhuazhen-hero.webp", quality=90)

    bpy.data.objects.remove(backdrop, do_unlink=True)
    setup_studio_world()
    setup_cycles(samples=24)
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1200

    # 1) Front view (South elevation)
    cam_front = add_camera("Cam_Front", (0.0, -96.0, 6.2), (0.0, 0.0, 4.2), ortho_scale=72.0)
    scene.camera = cam_front
    tmp_front = RENDERS_DIR / "_tmp_front.png"
    scene.render.filepath = str(tmp_front)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_front, RENDERS_DIR / "wanhuazhen-front.webp", quality=88, bg_hex=(242, 239, 233))

    # 2) Side view (West elevation)
    cam_side = add_camera("Cam_Side", (-96.0, 1.0, 6.2), (0.0, 1.0, 4.2), ortho_scale=84.0)
    scene.camera = cam_side
    tmp_side = RENDERS_DIR / "_tmp_side.png"
    scene.render.filepath = str(tmp_side)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_side, RENDERS_DIR / "wanhuazhen-side.webp", quality=88, bg_hex=(242, 239, 233))

    # 3) Oblique studio overview
    cam_obl = add_camera("Cam_Oblique", (-58.0, -58.0, 48.0), (0.0, 1.0, 2.5), ortho_scale=88.0)
    scene.camera = cam_obl
    tmp_obl = RENDERS_DIR / "_tmp_oblique.png"
    scene.render.filepath = str(tmp_obl)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_obl, RENDERS_DIR / "wanhuazhen-oblique.webp", quality=88, bg_hex=(242, 239, 233))

    print("[DONE] Wanhuazhen 3D assets rendered successfully!", flush=True)


if __name__ == "__main__":
    main()
