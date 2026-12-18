"""
Blender 5.3.1 Full-Environment Parametric Restoration Script
Scene: 长春园 · 方外观 (Fangwaiguan / Belvedere of Square Aspect, Xiyang Lou)
Historical Basis:
  - 1786 Imperial Copperplate Engraving 《圆明园西洋楼二十景》 Plate 8 (方外观正面 / Front of Fangwaiguan)
Key Historical Corrections vs. Earlier Models:
  - Full-width two-story 3-bay Baroque pavilion crowned by a SINGLE-EAVE Chinese glazed hip roof
    (replacing earlier inaccurate recessed double-eave Chinese hall)
  - Projecting central ground-story porch on semicircular stairs + projecting 2nd-story balustraded balcony
  - Twin oval Baroque marble windows flanked by rusticated stone masonry on the ground story
  - Twin symmetrical hugging half-ring curved exterior staircases rising to the 2nd floor
  - Single broad axial stone bridge with flared undulating Baroque S-scroll balustrades over garden stream
    (removing earlier overlapping twin bridges and fabricated red wooden corridors)
  - West (left) double-eave octagonal pavilion across a small 2-arch stone footbridge & East octagonal fountain dais
Outputs (defaults to public/models/fangwaiguan.glb & public/images/3d/fangwaiguan-*.webp, or --out-dir):
  - fangwaiguan.glb (uncompressed core glTF 2.0, metric Y-up, <= 5.5 MB)
  - fangwaiguan-hero.webp    (2940x1912, golden autumn afternoon 3/4 view)
  - fangwaiguan-front.webp   (1920x1200, #F2EFE9 studio ortho - South elevation, Plate 8)
  - fangwaiguan-side.webp    (1920x1200, #F2EFE9 studio ortho - West elevation)
  - fangwaiguan-oblique.webp (1920x1200, #F2EFE9 studio oblique overview)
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
    parser = argparse.ArgumentParser(description="Build Fangwaiguan 3D scene")
    parser.add_argument("--out-dir", type=str, default=None, help="Custom output directory")
    parser.add_argument("--glb-only", action="store_true", help="Export GLB without rendering views")
    parser.add_argument("--samples", type=int, default=40, help="Cycles hero render samples")
    return parser.parse_args(argv)


ARGS = parse_args()
if ARGS.out_dir:
    OUT_DIR = Path(ARGS.out_dir).resolve()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    GLB_PATH = OUT_DIR / "fangwaiguan.glb"
    RENDERS_DIR = OUT_DIR / "renders"
    RENDERS_DIR.mkdir(parents=True, exist_ok=True)
else:
    GLB_PATH = ROOT / "public" / "models" / "fangwaiguan.glb"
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
            "Marble_White", (0.86, 0.83, 0.78), roughness=0.38, noise_scale=2.2, noise_strength=0.14
        ),
        "marble_carved": make_pbr_mat(
            "Marble_Carved", (0.76, 0.73, 0.67), roughness=0.45, noise_scale=3.8, noise_strength=0.18
        ),
        "stone_rustic": make_pbr_mat(
            "Stone_Ashlar_Rusticated", (0.64, 0.61, 0.56), roughness=0.64, noise_scale=3.4, noise_strength=0.18
        ),
        "stucco_warm": make_pbr_mat(
            "Stucco_Warm_Rose", (0.69, 0.51, 0.45), roughness=0.70, noise_scale=3.0, noise_strength=0.15
        ),
        "brick_gray": make_pbr_mat(
            "Brick_Gray_Wall", (0.44, 0.43, 0.40), roughness=0.78, noise_scale=4.5, noise_strength=0.16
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
        "timber_dark": make_pbr_mat(
            "Timber_Mullion_Dark", (0.20, 0.08, 0.06), roughness=0.52, noise_scale=4.0, noise_strength=0.14
        ),
        "glass_dark": make_pbr_mat(
            "Window_Glass_Dark", (0.09, 0.12, 0.14), roughness=0.12, specular=0.88, coat_weight=0.55
        ),
        "water_pool": make_pbr_mat(
            "Water_Stream", (0.04, 0.18, 0.18), roughness=0.08, specular=0.78, coat_weight=0.75, coat_roughness=0.05
        ),
        "water_jet": make_pbr_mat(
            "Water_Jet", (0.83, 0.92, 0.95), roughness=0.14, alpha=0.70, transmission=0.35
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
# 3. Architectural Helpers (Windows, Balustrades, Single-Eave Hip Roof)
# ---------------------------------------------------------------------------
def add_local_box(mg, origin, u_vec, w_vec, v_vec, lu, lw, lv, su, sw, sv, mk):
    cx = origin[0] + u_vec[0] * lu + w_vec[0] * lw + v_vec[0] * lv
    cy = origin[1] + u_vec[1] * lu + w_vec[1] * lw + v_vec[1] * lv
    cz = origin[2] + u_vec[2] * lu + w_vec[2] * lw + v_vec[2] * lv
    ang = math.atan2(u_vec[1], u_vec[0])
    mg.add_box(cx, cy, cz, su, sw, sv, mk, rot_z=ang)


def add_baroque_rect_window(mg, face_center, u_vec, w_vec, z_sill, w, h):
    """Tall rectangular Baroque mullioned window with scrolled stone hood (all planes outside wall face)."""
    v_up = (0.0, 0.0, 1.0)
    add_local_box(mg, face_center, u_vec, w_vec, v_up, 0.0, 0.03, z_sill + h * 0.5, w * 0.74, 0.06, h * 0.88, "glass_dark")
    for ku in (-0.21, 0.0, 0.21):
        add_local_box(mg, face_center, u_vec, w_vec, v_up, ku * w, 0.07, z_sill + h * 0.5, 0.06, 0.05, h * 0.86, "timber_dark")
    for kz in (0.25, 0.50, 0.75):
        add_local_box(mg, face_center, u_vec, w_vec, v_up, 0.0, 0.07, z_sill + h * kz, w * 0.72, 0.05, 0.06, "timber_dark")
    for sgn in (-1, 1):
        add_local_box(mg, face_center, u_vec, w_vec, v_up, sgn * w * 0.42, 0.11, z_sill + h * 0.5, 0.22, 0.20, h + 0.14, "marble_white")
    add_local_box(mg, face_center, u_vec, w_vec, v_up, 0.0, 0.15, z_sill - 0.07, w * 1.08, 0.26, 0.18, "marble_white")
    add_local_box(mg, face_center, u_vec, w_vec, v_up, 0.0, 0.16, z_sill + h + 0.12, w * 1.12, 0.28, 0.24, "marble_white")
    add_local_box(mg, face_center, u_vec, w_vec, v_up, 0.0, 0.17, z_sill + h + 0.40, w * 0.56, 0.20, 0.28, "marble_carved")


def add_oval_window(mg, cx, y_face, cz, facing_y=-1.0):
    """Signature Plate 8 oval Baroque stone-framed window on flanking 1st-story bays."""
    ny = facing_y
    mg.add_cyl(cx, y_face + ny * 0.04, cz, 0.65, 0.65, 0.06, 14, "glass_dark", rot_x=math.pi / 2)
    mg.add_box(cx, y_face + ny * 0.08, cz, 0.06, 0.05, 1.25, "timber_dark")
    mg.add_box(cx, y_face + ny * 0.08, cz, 1.20, 0.05, 0.06, "timber_dark")
    # Carved marble oval surround ring + keystones
    pts = []
    for k in range(17):
        ang = 2.0 * math.pi * k / 16.0
        pts.append((cx + math.cos(ang) * 0.66, y_face + ny * 0.12, cz + math.sin(ang) * 0.86))
    mg.add_tube(pts, 0.13, 6, "marble_white")
    mg.add_box(cx, y_face + ny * 0.15, cz + 0.96, 0.30, 0.18, 0.30, "marble_carved")
    mg.add_box(cx, y_face + ny * 0.15, cz - 0.96, 0.30, 0.18, 0.26, "marble_carved")


def add_balustrade_line(mg, p0, p1, z_base, h=0.88, step=1.25):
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


def add_single_eave_hip_roof(mg, cx, cy, z0, sx, sy, ridge_h, over=0.72, rib_step=0.60):
    """Curved Chinese glazed-tile SINGLE-EAVE hip roof (单檐庑殿顶) verified in Plate 8."""
    hx, hy = sx * 0.5 + over, sy * 0.5 + over
    rx = max(0.6, hx - hy * 0.78)

    def prof_pt(p_bot, p_top, t):
        xy = p_bot.lerp(p_top, t)
        z_chord = p_bot.z + (p_top.z - p_bot.z) * t
        sag = -0.35 * math.sin(math.pi * t)
        if t < 0.08:
            sag += 0.11 * (1.0 - t / 0.08)
        return Vector((xy.x, xy.y, z_chord + sag))

    corner_bot = [
        Vector((cx - hx, cy - hy, z0)),
        Vector((cx + hx, cy - hy, z0)),
        Vector((cx + hx, cy + hy, z0)),
        Vector((cx - hx, cy + hy, z0)),
    ]
    corner_top = [
        Vector((cx - rx, cy, z0 + ridge_h)),
        Vector((cx + rx, cy, z0 + ridge_h)),
        Vector((cx + rx, cy, z0 + ridge_h)),
        Vector((cx - rx, cy, z0 + ridge_h)),
    ]

    prev = len(mg.bm.faces)
    tiers = [0.0, 0.35, 0.72, 1.0]
    rings = [[mg.bm.verts.new(prof_pt(corner_bot[i], corner_top[i], t)) for i in range(4)] for t in tiers]
    mg.bm.faces.new(rings[0][::-1])
    for r_i in range(len(rings) - 1):
        r0, r1 = rings[r_i], rings[r_i + 1]
        for s_i in range(4):
            s_j = (s_i + 1) % 4
            if r_i == len(rings) - 2 and s_i in (1, 3):
                mg.bm.faces.new((r0[s_i], r0[s_j], r1[s_i]))
            else:
                mg.bm.faces.new((r0[s_i], r0[s_j], r1[s_j], r1[s_i]))
    mg._tag_new_faces(prev, "glaze_peacock")

    mg.add_box(cx, cy, z0 - 0.08, sx + over * 1.98, sy + over * 1.98, 0.18, "glaze_yellow")
    n_ribs = max(6, int((2.0 * hx) / rib_step))
    for i in range(n_ribs + 1):
        px = (cx - hx + 0.18) + (2.0 * hx - 0.36) * i / n_ribs
        t_edge = max(0.0, min(1.0, (abs(px - cx) - rx) / max(0.01, hx - rx)))
        for sgn in (-1, 1):
            p0 = Vector((px, cy + sgn * hy, z0 + 0.05))
            p1 = Vector((max(cx - rx, min(cx + rx, px)), cy + sgn * (t_edge * hy * 0.12), z0 + ridge_h * (1.0 - t_edge) + 0.05))
            pm = prof_pt(p0, p1, 0.5)
            mg.add_tube([p0, pm, p1], 0.052, 5, "glaze_peacock")

    # Main ridge + central Baroque scroll crest + chiwen + 4 hip ridges (Plate 8!)
    mg.add_box(cx, cy, z0 + ridge_h + 0.14, rx * 2.0 + 0.35, 0.26, 0.28, "glaze_yellow")
    mg.add_ico(cx, cy, z0 + ridge_h + 0.52, 0.52, 0.22, 0.42, "glaze_yellow", subdiv=1)
    for sgn in (-1, 1):
        mg.add_box(cx + sgn * (rx + 0.06), cy, z0 + ridge_h + 0.46, 0.34, 0.22, 0.58, "glaze_yellow")
    for s_i in range(4):
        pts_hip = [prof_pt(corner_bot[s_i], corner_top[s_i], t) + Vector((0, 0, 0.08)) for t in tiers]
        mg.add_tube(pts_hip, 0.09, 5, "glaze_yellow")


# ---------------------------------------------------------------------------
# 4. Main Pavilion (两层齐平三开间 · 单檐庑殿顶 · 抱厦双弧石阶)
# ---------------------------------------------------------------------------
def build_main_pavilion(mats):
    mg = MeshGroup("Fangwaiguan_Main_Pavilion", mats)

    # === 1ST STORY (Z = 0.0 .. 4.35 m, X = -6.8..6.8, Y = -4.6..4.6) ===
    mg.add_box(0.0, 0.0, 0.24, 14.2, 9.8, 0.48, "marble_white")      # plinth step
    mg.add_box(0.0, 0.0, 2.25, 13.4, 9.2, 3.80, "stone_rustic")      # rusticated 1st-story ashlar walls
    mg.add_box(0.0, 0.0, 4.32, 14.2, 9.8, 0.34, "marble_white")      # projecting 2nd-floor cornice

    # Rusticated horizontal stone joints across 1st story (Plate 8!)
    for z_b in (0.95, 1.45, 1.95, 2.45, 2.95, 3.45):
        mg.add_box(0.0, 0.0, z_b, 13.50, 9.30, 0.07, "marble_carved")

    # Projecting central 1st-story portal bay (X = -2.4..2.4, Y = -5.9..-4.6) + 2nd-floor balcony!
    mg.add_box(0.0, -5.25, 2.20, 4.80, 1.40, 3.90, "marble_white")
    mg.add_box(0.0, -5.30, 4.32, 5.40, 1.75, 0.34, "marble_white")
    # 4-step semicircular white-marble entrance apron (Plate 8 center!)
    for i in range(4):
        r_s = 2.65 - i * 0.32
        h_s = 0.12 * (i + 1)
        mg.add_cyl(0.0, -5.95, h_s * 0.5, r_s, r_s, h_s, 16, "marble_white")
    # Banded rusticated square piers framing central rectangular timber double door
    for sx in (-1, 1):
        mg.add_box(sx * 1.85, -5.95, 2.30, 0.85, 0.45, 3.70, "marble_white")
        for zb in (1.0, 1.7, 2.4, 3.1, 3.8):
            mg.add_box(sx * 1.85, -6.02, zb, 0.96, 0.52, 0.24, "marble_carved")
    # Door marble surround (left/right jambs + top lintel, strictly NOT occluding central dark door!)
    for sx in (-1, 1):
        mg.add_box(sx * 0.98, -6.00, 2.05, 0.24, 0.18, 3.30, "marble_white")
    mg.add_box(0.0, -6.00, 3.65, 2.20, 0.20, 0.28, "marble_white")
    mg.add_box(0.0, -6.04, 3.88, 2.36, 0.24, 0.30, "marble_carved")
    # Recessed dark timber double doors + glazed upper panes placed strictly outside wall face (-5.95)
    mg.add_box(0.0, -6.01, 2.02, 1.72, 0.08, 3.00, "timber_dark")
    for sx in (-0.42, 0.42):
        mg.add_box(sx, -6.06, 2.45, 0.62, 0.04, 1.15, "glass_dark")
        mg.add_box(sx, -6.06, 1.25, 0.62, 0.04, 0.85, "marble_carved")

    # Twin oval Baroque windows on East & West 1st-story bays (Plate 8!)
    for sx in (-1, 1):
        add_oval_window(mg, sx * 4.65, -4.60, 2.25, facing_y=-1.0)
        add_oval_window(mg, sx * 4.65, 4.60, 2.25, facing_y=1.0)

    # Projecting 2nd-story central balcony vase balustrade (Z = 4.49 .. 5.38 m)
    add_balustrade_line(mg, (-2.60, -6.08), (2.60, -6.08), 4.49, h=0.88, step=1.25)
    for sx in (-1, 1):
        add_balustrade_line(mg, (sx * 2.60, -6.08), (sx * 2.60, -4.65), 4.49, h=0.88, step=1.25)

    # === 2ND STORY (FULL 3-BAY WIDTH, Z = 4.49 .. 8.55 m, X = -6.6..6.6, Y = -4.6..4.6) ===
    mg.add_box(0.0, 0.0, 6.45, 13.2, 9.0, 3.95, "stucco_warm")      # full-width 2nd-story body!
    mg.add_box(0.0, 0.0, 8.56, 13.9, 9.7, 0.36, "marble_white")      # main entablature cornice

    # Banded corner piers with carved floral lozenge panels (Plate 8!)
    for sx in (-1, 1):
        for sy in (-1, 1):
            px, py = sx * 6.55, sy * 4.48
            mg.add_box(px, py, 6.45, 0.85, 0.85, 3.90, "marble_white")
            for kz in (5.3, 6.45, 7.6):
                mg.add_box(px, py + sy * 0.44, kz, 0.42, 0.10, 0.42, "marble_carved", rot_y=0.78)
    for px in (-2.25, 2.25):
        for sy in (-1, 1):
            mg.add_box(px, sy * 4.55, 6.45, 0.48, 0.24, 3.85, "marble_white")

    # 3 tall rectangular Baroque windows on South & North + 2 on East & West
    for bx in (-4.45, 0.0, 4.45):
        add_baroque_rect_window(mg, (bx, -4.50, 0.0), (1.0, 0.0, 0.0), (0.0, -1.0, 0.0), 4.88, 1.85, 2.75)
        add_baroque_rect_window(mg, (bx, 4.50, 0.0), (-1.0, 0.0, 0.0), (0.0, 1.0, 0.0), 4.88, 1.85, 2.75)
    for sx in (-1, 1):
        for py in (-2.0, 2.0):
            add_baroque_rect_window(mg, (sx * 6.60, py, 0.0), (0.0, float(sx), 0.0), (float(sx), 0.0, 0.0), 4.88, 1.75, 2.75)

    # === SINGLE-EAVE CHINESE GLAZED-TILE HIP ROOF (Z = 8.74 .. 12.45 m, strictly NO lower skirt!) ===
    add_single_eave_hip_roof(mg, 0.0, 0.0, 8.74, 13.6, 9.4, ridge_h=3.55, over=0.75)

    # === TWIN HUGGING HALF-RING EXTERIOR STAIRCASES (左右半环形抱厦石阶, Plate 8!) ===
    n_stair = 16
    stair_w = 2.15
    for sx in (-1, 1):
        # Smooth semicircular arc sweeping from ground (sx*9.2, -5.2) out to (sx*11.4, -2.0) and up to 2nd floor landing (sx*6.8, +0.6, Z=4.49)
        cx_arc, cy_arc, r_arc = sx * 6.8, -2.3, 4.45
        for i in range(n_stair):
            t0 = i / n_stair
            t1 = (i + 1) / n_stair
            tm = 0.5 * (t0 + t1)
            a_start = math.radians(-85.0) if sx > 0 else math.radians(-95.0)
            a_end = math.radians(65.0) if sx > 0 else math.radians(-245.0)
            th = a_start + (a_end - a_start) * tm
            px = cx_arc + r_arc * math.cos(th)
            py = cy_arc + r_arc * math.sin(th)
            tangent = Vector((-math.sin(th), math.cos(th))) * (1.0 if sx > 0 else -1.0)
            ang = math.atan2(tangent.y, tangent.x)
            h_s = 4.45 * tm + 0.15
            # Solid curved masonry step wedge + marble tread
            mg.add_box(px, py, h_s * 0.5, 0.72, stair_w, h_s, "marble_white", rot_z=ang)
            # Outer curved inclined balustrade post
            perp = Vector((-tangent.y, tangent.x))
            po = Vector((px, py)) + perp * (-sx * (stair_w * 0.5 + 0.12))
            mg.add_box(po.x, po.y, h_s + 0.44, 0.30, 0.24, 0.88, "marble_carved", rot_z=ang)
            if i % 3 == 0:
                mg.add_cyl(po.x, po.y, h_s + 1.02, 0.12, 0.18, 0.30, 6, "marble_white")
        # Curved masonry wing connecting top of stairs smoothly to 2nd story flank landing
        mg.add_box(sx * 7.8, -0.2, 2.24, 2.4, 2.4, 4.48, "stone_rustic")
        add_balustrade_line(mg, (sx * 6.7, -1.4), (sx * 8.9, -1.4), 4.48, h=0.88, step=1.10)

    mg.finalize()


# ---------------------------------------------------------------------------
# 5. Foreground Stream, Flared Scroll Bridge, West Octagonal Pavilion & Gardens
# ---------------------------------------------------------------------------
def build_bridge_and_side_pavilions(mats):
    mg = MeshGroup("Bridge_And_West_Octagonal_Pavilion", mats)

    # 1. Single Broad Axial Canal Bridge with Flared Baroque S-Scroll Balustrades (Plate 8!)
    # Stream flows East-West at Y = -14.8 .. -20.2; bridge spans Y = -13.0 .. -22.2 at X = -3.8..+3.8
    mg.add_box(0.0, -17.5, -0.15, 7.6, 9.6, 0.75, "marble_white")       # bridge deck & spandrel
    mg.add_box(0.0, -17.5, 0.24, 7.4, 9.4, 0.08, "paving_light")
    # 3-arch underside cutouts facing stream (visual arches on East & West flanks)
    for ay in (-19.6, -17.5, -15.4):
        mg.add_box(0.0, ay, -0.58, 7.75, 1.35, 0.85, "paving_dark")

    # Flared undulating S-scroll Baroque marble bridge balustrades (Plate 8 foreground!)
    for sx in (-1, 1):
        n_b = 10
        pts_rail = []
        for i in range(n_b + 1):
            t = i / n_b
            by = -13.2 - t * 9.0
            # Flared wide scroll curve at south bank (Y = -22.2) & north approach (Y = -13.2)
            flare = 0.95 * ((t - 0.5) * 2.0) ** 2
            bx = sx * (3.65 + flare)
            bz = 0.85 + 0.45 * math.sin(math.pi * t)
            pts_rail.append(Vector((bx, by, bz)))
            # Balustrade panel & newel piers
            if i < n_b:
                by2 = -13.2 - (i + 1) / n_b * 9.0
                flare2 = 0.95 * (((i + 1) / n_b - 0.5) * 2.0) ** 2
                bx2 = sx * (3.65 + flare2)
                mid = Vector(((bx + bx2) * 0.5, (by + by2) * 0.5, 0.55))
                d = Vector((bx2 - bx, by2 - by, 0.0))
                mg.add_box(mid.x, mid.y, 0.55, d.length + 0.12, 0.28, 0.62, "marble_carved", rot_z=math.atan2(d.y, d.x))
            if i in (0, 5, 10):
                mg.add_box(bx, by, 0.72, 0.55, 0.55, 0.95, "marble_white")
                mg.add_cyl(bx, by, 1.38, 0.16, 0.24, 0.40, 8, "marble_carved")
        mg.add_tube(pts_rail, 0.16, 6, "marble_white")

    # 2. West Side (X = -17.5, Y = -9.2): Small 2-Arch Footbridge + Double-Eave Octagonal Pavilion (Plate 8 left!)
    # Small arched stone footbridge over side tributary stream at X = -12.6, Y = -12.2
    mg.add_box(-12.6, -12.4, 0.08, 4.2, 2.6, 0.42, "marble_white", rot_z=0.35)
    add_balustrade_line(mg, (-14.3, -11.9), (-10.9, -13.1), 0.29, h=0.72, step=1.10)
    add_balustrade_line(mg, (-13.6, -10.1), (-10.2, -11.3), 0.29, h=0.72, step=1.10)

    px_o, py_o = -17.6, -8.8
    r_oct = 3.15
    yaw = math.pi / 8.0
    mg.add_cyl(px_o, py_o, 0.25, r_oct + 0.45, r_oct + 0.45, 0.50, 8, "marble_white", rot_z=yaw)
    mg.add_cyl(px_o, py_o, 2.05, r_oct, r_oct, 3.10, 8, "stucco_warm", rot_z=yaw)
    # 8 classical white-marble corner columns & arched openings
    for k in range(8):
        ang_v = yaw + 2.0 * math.pi * k / 8.0
        mg.add_cyl(px_o + (r_oct + 0.08) * math.cos(ang_v), py_o + (r_oct + 0.08) * math.sin(ang_v), 2.05, 0.16, 0.14, 3.10, 8, "marble_white")
        ang_n = yaw + math.pi / 8.0 + 2.0 * math.pi * k / 8.0
        nx, ny = math.cos(ang_n), math.sin(ang_n)
        ap = r_oct * math.cos(math.pi / 8.0)
        mg.add_box(px_o + nx * (ap + 0.04), py_o + ny * (ap + 0.04), 1.95, 1.15, 0.10, 2.25, "glass_dark", rot_z=ang_n + math.pi / 2)
    # Lower octagonal peacock-green eave skirt (Z = 3.6..4.55)
    mg.add_cyl(px_o, py_o, 4.05, r_oct + 0.65, r_oct * 0.72, 0.95, 8, "glaze_peacock", rot_z=yaw)
    mg.add_cyl(px_o, py_o, 3.55, r_oct + 0.62, r_oct + 0.62, 0.14, 8, "glaze_yellow", rot_z=yaw)
    # Upper octagonal drum + curved upper glazed roof & large gilded urn finial (Z = 4.5..7.8 m)
    mg.add_cyl(px_o, py_o, 4.95, r_oct * 0.68, r_oct * 0.68, 0.85, 8, "marble_white", rot_z=yaw)
    mg.add_cyl(px_o, py_o, 6.15, r_oct * 0.84, 0.25, 1.55, 8, "glaze_peacock", rot_z=yaw)
    mg.add_cyl(px_o, py_o, 5.36, r_oct * 0.82, r_oct * 0.82, 0.14, 8, "glaze_yellow", rot_z=yaw)
    mg.add_cyl(px_o, py_o, 7.22, 0.26, 0.34, 0.60, 8, "glaze_yellow")
    mg.add_ico(px_o, py_o, 7.62, 0.28, 0.28, 0.34, "glaze_yellow", subdiv=1)

    # 3. East Side (X = +17.5, Y = -9.5): Raised Octagonal Marble Fountain Terrace (Plate 8 right!)
    ex, ey = 17.5, -9.2
    mg.add_cyl(ex, ey, 0.55, 3.25, 3.25, 1.10, 8, "marble_white", rot_z=yaw)
    mg.add_cyl(ex, ey, 1.06, 2.45, 2.45, 0.14, 8, "water_pool", rot_z=yaw)
    for k in range(8):
        ang_v = yaw + 2.0 * math.pi * k / 8.0
        vx, vy = ex + 3.1 * math.cos(ang_v), ey + 3.1 * math.sin(ang_v)
        mg.add_box(vx, vy, 1.48, 0.24, 0.24, 0.78, "marble_carved")
    mg.add_cyl(ex, ey, 1.75, 0.48, 0.28, 1.25, 8, "marble_carved")
    mg.add_cyl(ex, ey, 3.20, 0.10, 0.04, 1.85, 8, "water_jet")

    mg.finalize()


def build_landscape(mats):
    env = MeshGroup("Stream_Plaza_And_Gardens", mats)

    # 1. North paved courtyard (Y = -14.8 .. +10.0) & South bank approach (Y = -19.8 .. -32.0)
    env.add_box(0.0, -2.4, -0.25, 64.0, 24.8, 0.50, "paving_light")
    env.add_box(0.0, -25.9, -0.25, 64.0, 12.2, 0.50, "paving_light")
    # Foreground Garden Stream flowing East-West (Y = -14.8..-19.8, water Z = -0.95 m)
    env.add_box(0.0, -17.3, -0.98, 96.0, 5.2, 0.12, "water_pool")
    env.add_box(0.0, -14.8, -0.52, 64.0, 0.55, 1.05, "stone_rustic")
    env.add_box(0.0, -19.8, -0.52, 64.0, 0.55, 1.05, "stone_rustic")

    # Outer lawns (split clean of E-W stream at Y = -14.8..-19.8 so stream water renders crisp & unobstructed)
    env.add_box(0.0, 26.0, -0.40, 120.0, 32.0, 0.40, "grass")
    env.add_box(0.0, -44.0, -0.40, 120.0, 24.0, 0.40, "grass")
    env.add_box(-50.0, -2.4, -0.40, 36.0, 24.8, 0.40, "grass")
    env.add_box(50.0, -2.4, -0.40, 36.0, 24.8, 0.40, "grass")
    env.add_box(-50.0, -25.9, -0.40, 36.0, 12.2, 0.40, "grass")
    env.add_box(50.0, -25.9, -0.40, 36.0, 12.2, 0.40, "grass")

    # Clipped limestone courtyard paving grid (strictly inside North plaza & South bank)
    for px in range(-28, 30, 4):
        env.add_box(float(px), -2.4, 0.012, 0.07, 24.0, 0.016, "paving_dark")
        env.add_box(float(px), -25.8, 0.012, 0.07, 11.4, 0.016, "paving_dark")
    for py in (-12, -8, -4, 0, 4, 8):
        env.add_box(0.0, float(py), 0.012, 58.0, 0.07, 0.016, "paving_dark")

    # South stream-bank low marble scroll balustrades flanking main bridge (Plate 8!)
    for sx in (-1, 1):
        add_balustrade_line(env, (sx * 4.5, -14.6), (sx * 10.5, -11.8), 0.0, h=0.82, step=1.25)

    # Rear paneled grey-brick & white-marble garden wall (Y = +9.2, NO fabricated corridors!)
    env.add_box(0.0, 9.2, 1.55, 58.0, 0.60, 3.10, "brick_gray")
    env.add_box(0.0, 9.2, 3.18, 58.4, 0.85, 0.24, "marble_white")
    for sx in (-1, 1):
        env.add_box(sx * 29.0, -2.5, 1.55, 0.60, 23.6, 3.10, "brick_gray")
        env.add_box(sx * 29.0, -2.5, 3.18, 0.85, 24.0, 0.24, "marble_white")

    # Rugged Taihu rockeries along stream banks (Plate 8)
    for rx, ry, rs in [
        (-13.5, -14.2, 1.2), (-9.8, -14.5, 1.0), (11.5, -14.4, 1.2),
        (-22.5, -13.8, 1.4), (22.5, -13.8, 1.3),
    ]:
        env.add_ico(rx, ry, 0.45 * rs, 1.30 * rs, 1.00 * rs, 0.80 * rs, "rock_taihu", subdiv=1)

    # Clipped European conical cypresses framing courtyard flanks (Plate 8!)
    rng = random.Random(1763)
    for sx in (-1, 1):
        for cx, cy, h in [(sx * 11.8, -8.5, 3.8), (sx * 13.5, -10.8, 3.6), (sx * 14.8, -12.5, 3.4), (sx * 12.2, 4.5, 4.4)]:
            env.add_cyl(cx, cy, 0.45, 0.15, 0.11, 0.90, 6, "bark")
            env.add_cyl(cx, cy, 0.80 + h * 0.45, 0.90, 0.10, h, 8, "pine")

    # Framing pines, willows & autumn deciduous trees behind wall & side banks
    for tx, ty, sc, mk in [
        (-23.5, 6.5, 1.28, "pine"), (-16.5, 12.5, 1.32, "autumn"), (-8.5, 13.5, 1.35, "willow"),
        (8.5, 13.5, 1.35, "pine"), (16.5, 12.5, 1.32, "autumn"), (23.5, 6.5, 1.28, "willow"),
        (-25.0, -6.5, 1.22, "autumn"), (25.0, -6.5, 1.22, "pine"),
        (-22.5, -23.5, 1.20, "willow"), (22.5, -23.5, 1.20, "autumn"),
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
    bd.add_box(0.0, 5.0, -1.35, 520.0, 480.0, 0.24, "grass")
    rng = random.Random(1763)
    for k in range(44):
        bx = -68.0 + k * 3.1 + rng.uniform(-0.7, 0.7)
        by = 18.0 + rng.uniform(0.0, 15.0)
        sc = rng.uniform(1.3, 2.0)
        mk = rng.choice(["pine", "pine", "willow", "autumn"])
        bd.add_cyl(bx, by, 2.4 * sc, 0.28 * sc, 0.16 * sc, 4.8 * sc, 6, "bark")
        bd.add_ico(bx, by, 5.2 * sc, 2.8 * sc, 2.8 * sc, 2.3 * sc, mk, subdiv=2)
    for sx in (-1, 1):
        for k in range(18):
            bx = sx * (33.0 + rng.uniform(0.0, 14.0))
            by = -24.0 + k * 3.0
            sc = rng.uniform(1.2, 1.8)
            mk = rng.choice(["pine", "willow", "autumn"])
            bd.add_cyl(bx, by, 2.2 * sc, 0.26 * sc, 0.16 * sc, 4.4 * sc, 6, "bark")
            bd.add_ico(bx, by, 4.8 * sc, 2.5 * sc, 2.5 * sc, 2.1 * sc, mk, subdiv=2)
    return bd.finalize()


# ---------------------------------------------------------------------------
# 6. Lighting, Cameras, GLB Export & Rendering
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

    build_main_pavilion(mats)
    build_bridge_and_side_pavilions(mats)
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

    # Elevated SW-S 3/4 view echoing Plate 8 framing the full-width 2-story single-eave pavilion,
    # twin half-ring exterior stairs, foreground flared scroll bridge, west octagonal pavilion & east fountain terrace
    cam_hero = add_camera("Cam_Hero", (-9.0, -49.0, 12.6), (0.0, -5.0, 4.2), lens=29.5)
    scene.camera = cam_hero
    tmp_hero = RENDERS_DIR / "_tmp_hero.png"
    scene.render.filepath = str(tmp_hero)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_hero, RENDERS_DIR / "fangwaiguan-hero.webp", quality=90)

    bpy.data.objects.remove(backdrop, do_unlink=True)
    setup_studio_world()
    setup_cycles(samples=28)
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1200

    # 1) Front view (South elevation matching Plate 8)
    cam_front = add_camera("Cam_Front", (0.0, -82.0, 6.2), (0.0, 0.0, 5.8), ortho_scale=52.0)
    scene.camera = cam_front
    tmp_front = RENDERS_DIR / "_tmp_front.png"
    scene.render.filepath = str(tmp_front)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_front, RENDERS_DIR / "fangwaiguan-front.webp", quality=88, bg_hex=(242, 239, 233))

    # 2) Side view (West elevation showing pavilion depth & half-ring stairs)
    cam_side = add_camera("Cam_Side", (-82.0, -6.0, 6.2), (0.0, -6.0, 5.8), ortho_scale=46.0)
    scene.camera = cam_side
    tmp_side = RENDERS_DIR / "_tmp_side.png"
    scene.render.filepath = str(tmp_side)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_side, RENDERS_DIR / "fangwaiguan-side.webp", quality=88, bg_hex=(242, 239, 233))

    # 3) Oblique studio overview
    cam_obl = add_camera("Cam_Oblique", (-46.0, -46.0, 35.0), (0.0, -6.0, 3.8), ortho_scale=68.0)
    scene.camera = cam_obl
    tmp_obl = RENDERS_DIR / "_tmp_oblique.png"
    scene.render.filepath = str(tmp_obl)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_obl, RENDERS_DIR / "fangwaiguan-oblique.webp", quality=88, bg_hex=(242, 239, 233))

    print("[DONE] Fangwaiguan 3D assets rendered successfully!", flush=True)


if __name__ == "__main__":
    main()
