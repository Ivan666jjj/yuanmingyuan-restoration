"""
Blender 5.3.1 Full-Environment Parametric Restoration Script
Scene: 长春园 · 谐奇趣 (Xieqiqu / Palace of Harmonious Delights, Xiyang Lou)
Historical Basis:
  - 1786 Imperial Copperplate Engravings 《圆明园西洋楼二十景》:
    Plate 1 (谐奇趣南面 / South Facade of Xieqiqu)
    Plate 2 (谐奇趣北面 / North Side of Xieqiqu)
  - 1872-1873 Ernst Ohlmer ruins photograph (verifying masonry ashlar courses,
    7-bay 2nd story, inset 3-bay 3rd story, solid masonry stair ramps, and absence
    of any Chinese plaque)
Outputs (defaults to public/models/xieqiqu.glb & public/images/3d/xieqiqu-*.webp, or --out-dir):
  - xieqiqu.glb (uncompressed core glTF 2.0, metric Y-up, <= 5.5 MB)
  - xieqiqu-hero.webp    (2940x1912, golden autumn afternoon SSE view)
  - xieqiqu-front.webp   (1920x1200, #F2EFE9 studio ortho - South elevation)
  - xieqiqu-side.webp    (1920x1200, #F2EFE9 studio ortho - West elevation)
  - xieqiqu-oblique.webp (1920x1200, #F2EFE9 studio oblique overview)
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
    parser = argparse.ArgumentParser(description="Build Xieqiqu 3D scene")
    parser.add_argument("--out-dir", type=str, default=None, help="Custom output directory")
    parser.add_argument("--glb-only", action="store_true", help="Export GLB without rendering views")
    parser.add_argument("--samples", type=int, default=40, help="Cycles hero render samples")
    return parser.parse_args(argv)


ARGS = parse_args()
if ARGS.out_dir:
    OUT_DIR = Path(ARGS.out_dir).resolve()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    GLB_PATH = OUT_DIR / "xieqiqu.glb"
    RENDERS_DIR = OUT_DIR / "renders"
    RENDERS_DIR.mkdir(parents=True, exist_ok=True)
else:
    GLB_PATH = ROOT / "public" / "models" / "xieqiqu.glb"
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
            "Marble_White", (0.85, 0.82, 0.77), roughness=0.38, noise_scale=2.2, noise_strength=0.14
        ),
        "marble_carved": make_pbr_mat(
            "Marble_Carved", (0.76, 0.73, 0.67), roughness=0.44, noise_scale=3.6, noise_strength=0.18
        ),
        "stone_rustic": make_pbr_mat(
            "Stone_Rusticated_Warm", (0.64, 0.61, 0.56), roughness=0.64, noise_scale=3.4, noise_strength=0.18
        ),
        "stucco_pink": make_pbr_mat(
            "Stucco_Dusty_Rose", (0.67, 0.40, 0.34), roughness=0.72, noise_scale=3.0, noise_strength=0.15
        ),
        "brick_gray": make_pbr_mat(
            "Brick_Gray", (0.43, 0.42, 0.40), roughness=0.78, noise_scale=4.8, noise_strength=0.16
        ),
        "paving_light": make_pbr_mat(
            "Paving_Light_Stone", (0.59, 0.57, 0.52), roughness=0.68, noise_scale=2.4, noise_strength=0.15
        ),
        "paving_dark": make_pbr_mat(
            "Paving_Dark_Joint", (0.36, 0.35, 0.33), roughness=0.74, noise_scale=3.8, noise_strength=0.14
        ),
        "glaze_peacock": make_pbr_mat(
            "Glaze_Peacock_Turquoise",
            (0.05, 0.25, 0.30),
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
            "Timber_Lattice_Dark", (0.21, 0.08, 0.06), roughness=0.52, noise_scale=4.0, noise_strength=0.14
        ),
        "glass_dark": make_pbr_mat(
            "Window_Glass_Dark", (0.09, 0.12, 0.14), roughness=0.12, specular=0.88, coat_weight=0.55
        ),
        "bronze": make_pbr_mat(
            "Fountain_Bronze", (0.20, 0.15, 0.09), roughness=0.36, metallic=0.84, noise_scale=4.5, noise_strength=0.15
        ),
        "water_pool": make_pbr_mat(
            "Water_Pool", (0.04, 0.17, 0.18), roughness=0.10, specular=0.72, coat_weight=0.65, coat_roughness=0.06
        ),
        "water_jet": make_pbr_mat(
            "Water_Jet", (0.83, 0.92, 0.95), roughness=0.14, alpha=0.70, transmission=0.35
        ),
        "rock_taihu": make_pbr_mat(
            "Rock_Taihu", (0.33, 0.31, 0.29), roughness=0.82, noise_scale=3.0, noise_strength=0.22
        ),
        "grass": make_pbr_mat(
            "Grass_Lawn", (0.15, 0.22, 0.09), roughness=0.88, noise_scale=2.0, noise_strength=0.20
        ),
        "pine": make_pbr_mat(
            "Cypress_Pine", (0.07, 0.16, 0.07), roughness=0.78, noise_scale=2.4, noise_strength=0.20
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

    def add_quad_prism(self, pts_bot, pts_top, mk):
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
# 3. Architectural Ornament & Roof Builders
# ---------------------------------------------------------------------------
def add_local_box(mg, origin, u_vec, v_vec, w_vec, lu, lv, lw, su, sv, sw, mk):
    """Place an oriented box in local (u, v, w) wall frame where w points outward."""
    cx = origin[0] + u_vec[0] * lu + v_vec[0] * lv + w_vec[0] * lw
    cy = origin[1] + u_vec[1] * lu + v_vec[1] * lv + w_vec[1] * lw
    cz = origin[2] + u_vec[2] * lu + v_vec[2] * lv + w_vec[2] * lw
    ang = math.atan2(u_vec[1], u_vec[0])
    mg.add_box(cx, cy, cz, su, sv, sw, mk, rot_z=ang)


def add_baroque_window_local(mg, face_center, u_vec, w_vec, z_sill, w, h, arched=True, with_scroll=True):
    """
    Place a detailed Baroque window on any vertical wall plane oriented with tangent u_vec and outward normal w_vec.
    All components sit STRICTLY outside wall face (glass +0.03, lattice +0.07, marble +0.11..0.18) so solid walls never occlude glass.
    """
    v_up = (0.0, 0.0, 1.0)
    # 1. Dark reflective glass + perimeter mullions
    add_local_box(mg, face_center, u_vec, w_vec, v_up, 0.0, 0.03, z_sill + h * 0.5, w * 0.72, 0.06, h * 0.88, "glass_dark")
    for ku in (-0.21, 0.0, 0.21):
        add_local_box(mg, face_center, u_vec, w_vec, v_up, ku * w, 0.07, z_sill + h * 0.5, 0.06, 0.05, h * 0.85, "timber_dark")
    for kz in (0.24, 0.50, 0.76):
        add_local_box(mg, face_center, u_vec, w_vec, v_up, 0.0, 0.07, z_sill + h * kz, w * 0.70, 0.05, 0.06, "timber_dark")

    # 2. Carved white-marble jambs & molded sill
    for sgn in (-1, 1):
        add_local_box(mg, face_center, u_vec, w_vec, v_up, sgn * w * 0.42, 0.11, z_sill + h * 0.5, 0.20, 0.20, h + 0.12, "marble_white")
    add_local_box(mg, face_center, u_vec, w_vec, v_up, 0.0, 0.15, z_sill - 0.06, w * 1.06, 0.26, 0.18, "marble_white")

    # 3. Arched lintel or cornice hood + scrolled Baroque crest
    if arched:
        # 5-segment segmented arch over window head
        arch_r = w * 0.44
        arch_z0 = z_sill + h * 0.84
        pts = []
        for i in range(7):
            ang = math.pi * i / 6.0
            uu = math.cos(ang) * arch_r
            zz = math.sin(ang) * (arch_r * 0.52)
            p = (
                face_center[0] + u_vec[0] * uu + w_vec[0] * 0.14,
                face_center[1] + u_vec[1] * uu + w_vec[1] * 0.14,
                arch_z0 + zz,
            )
            pts.append(p)
        mg.add_tube(pts, 0.11, 6, "marble_white")
        # Keystone
        add_local_box(mg, face_center, u_vec, w_vec, v_up, 0.0, 0.17, arch_z0 + arch_r * 0.54, 0.22, 0.18, 0.34, "marble_carved")
        if with_scroll:
            add_local_box(mg, face_center, u_vec, w_vec, v_up, 0.0, 0.15, arch_z0 + arch_r * 0.86, w * 0.56, 0.18, 0.24, "marble_carved")
    else:
        add_local_box(mg, face_center, u_vec, w_vec, v_up, 0.0, 0.16, z_sill + h + 0.10, w * 1.08, 0.26, 0.22, "marble_white")
        if with_scroll:
            add_local_box(mg, face_center, u_vec, w_vec, v_up, 0.0, 0.16, z_sill + h + 0.34, w * 0.48, 0.20, 0.24, "marble_carved")


def add_balustrade_line(mg, p0, p1, z_base, h=0.88, step=1.35):
    """Build carved white-marble balustrade (lower rail, turned balusters, top handrail, newel posts)."""
    v0, v1 = Vector((p0[0], p0[1], 0.0)), Vector((p1[0], p1[1], 0.0))
    d = v1 - v0
    length = d.length
    if length < 0.2:
        return
    u = d.normalized()
    ang = math.atan2(u.y, u.x)
    mid = (v0 + v1) * 0.5
    # Bottom plinth rail & top molded cap
    mg.add_box(mid.x, mid.y, z_base + 0.09, length, 0.24, 0.18, "marble_carved", rot_z=ang)
    mg.add_box(mid.x, mid.y, z_base + h - 0.08, length + 0.08, 0.26, 0.16, "marble_white", rot_z=ang)
    # Newel posts & intermediate balusters
    n_panels = max(1, int(round(length / step)))
    for i in range(n_panels + 1):
        t = i / n_panels
        p = v0.lerp(v1, t)
        mg.add_box(p.x, p.y, z_base + h * 0.5, 0.24, 0.24, h, "marble_white", rot_z=ang)
        mg.add_ico(p.x, p.y, z_base + h + 0.10, 0.12, 0.12, 0.12, "marble_carved", subdiv=1)
        if i < n_panels:
            for kb in (0.28, 0.50, 0.72):
                pb = v0.lerp(v1, (i + kb) / n_panels)
                mg.add_cyl(pb.x, pb.y, z_base + h * 0.48, 0.065, 0.08, h - 0.28, 6, "marble_carved")


def add_curved_hip_roof(mg, cx, cy, z0, sx, sy, ridge_h, over=0.65, tile_mk="glaze_peacock", trim_mk="glaze_yellow", rib_step=0.65):
    """Curved Chinese glazed-tile hip roof (庑殿顶) with gentle Jvzhe concave slope, corner upturns, and chiwen."""
    hx, hy = sx * 0.5 + over, sy * 0.5 + over
    rx = max(0.6, hx - hy * 0.80)

    # 3-tier concave profile along slope (t in 0..1)
    def prof_pt(p_bot, p_top, t):
        # Concave Jvzhe curve: dips subtly below chord + lifted eave tip
        xy = p_bot.lerp(p_top, t)
        z_chord = p_bot.z + (p_top.z - p_bot.z) * t
        sag = -0.38 * math.sin(math.pi * t)
        if t < 0.08:
            sag += 0.12 * (1.0 - t / 0.08)
        return Vector((xy.x, xy.y, z_chord + sag))

    prev = len(mg.bm.faces)
    tiers = [0.0, 0.35, 0.72, 1.0]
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

    rings = []
    for t in tiers:
        ring = [mg.bm.verts.new(prof_pt(corner_bot[i], corner_top[i], t)) for i in range(4)]
        rings.append(ring)

    # Bottom soffit cap
    mg.bm.faces.new(rings[0][::-1])
    for r_i in range(len(rings) - 1):
        r0, r1 = rings[r_i], rings[r_i + 1]
        for s_i in range(4):
            s_j = (s_i + 1) % 4
            if r_i == len(rings) - 2 and s_i in (1, 3):
                # Triangle hip ends merge cleanly to ridge endpoints
                mg.bm.faces.new((r0[s_i], r0[s_j], r1[s_i]))
            else:
                mg.bm.faces.new((r0[s_i], r0[s_j], r1[s_j], r1[s_i]))
    mg._tag_new_faces(prev, tile_mk)

    # Eave fascia trim + upturned corner tips
    mg.add_box(cx, cy, z0 - 0.08, sx + over * 1.98, sy + over * 1.98, 0.18, trim_mk)

    # Tile ribs along front/back & end slopes
    n_ribs = max(6, int((2.0 * hx) / rib_step))
    for i in range(n_ribs + 1):
        px = (cx - hx + 0.20) + (2.0 * hx - 0.40) * i / n_ribs
        t_edge = max(0.0, min(1.0, (abs(px - cx) - rx) / max(0.01, hx - rx)))
        for sgn in (-1, 1):
            p0 = Vector((px, cy + sgn * hy, z0 + 0.05))
            x_top = max(cx - rx, min(cx + rx, px))
            y_top = cy + sgn * (t_edge * hy * 0.12)
            z_top = z0 + ridge_h * (1.0 - t_edge) + 0.05
            p1 = Vector((x_top, y_top, z_top))
            pm = prof_pt(p0, p1, 0.5)
            mg.add_tube([p0, pm, p1], 0.055, 5, tile_mk)

    # Main ridge + Chiwen finials + upturned hip ridges with ridge beasts
    mg.add_box(cx, cy, z0 + ridge_h + 0.14, rx * 2.0 + 0.36, 0.26, 0.30, trim_mk)
    for sgn in (-1, 1):
        mg.add_box(cx + sgn * (rx + 0.08), cy, z0 + ridge_h + 0.48, 0.36, 0.24, 0.62, trim_mk)
        mg.add_ico(cx + sgn * (rx + 0.10), cy, z0 + ridge_h + 0.80, 0.22, 0.16, 0.22, trim_mk, subdiv=1)

    for s_i in range(4):
        pts_hip = [prof_pt(corner_bot[s_i], corner_top[s_i], t) + Vector((0, 0, 0.09)) for t in (0.0, 0.35, 0.72, 1.0)]
        mg.add_tube(pts_hip, 0.095, 5, trim_mk)
        # Small corner beast near eave upturn
        p_b = pts_hip[0].lerp(pts_hip[1], 0.22)
        mg.add_box(p_b.x, p_b.y, p_b.z + 0.14, 0.20, 0.20, 0.26, trim_mk)


# ---------------------------------------------------------------------------
# 4. Main Palace (坐北朝南 · 三层七开间，顶层严格收进三开间，无匾额)
# ---------------------------------------------------------------------------
def build_main_palace(mats):
    mg = MeshGroup("Main_Palace", mats)

    # Coordinate frame:
    # Central 3-bay projecting block: X = -5.4..5.4 (width 10.8 = 3 x 3.6m), Y = -5.9..5.9
    # Flanking 2-bay wings (East & West): X = +/-5.4..+/-12.2 (width 6.8 = 2 x 3.4m), Y = -4.9..4.9

    # === 1ST STORY / RUSTICATED PLINTH (Z = 0.0 .. 3.6 m) ===
    mg.add_box(0.0, 0.0, 0.28, 25.0, 10.4, 0.56, "marble_white")   # outer plinth step
    mg.add_box(0.0, 0.0, 0.28, 11.4, 12.4, 0.56, "marble_white")   # central plinth step
    mg.add_box(0.0, 0.0, 1.85, 24.4, 9.8, 3.30, "stone_rustic")    # wing masonry body
    mg.add_box(0.0, 0.0, 1.85, 10.8, 11.8, 3.30, "stone_rustic")   # center masonry body
    mg.add_box(0.0, 0.0, 3.56, 24.8, 10.2, 0.24, "marble_white")   # wing 2nd-floor belt cornice
    mg.add_box(0.0, 0.0, 3.56, 11.2, 12.2, 0.24, "marble_white")   # center 2nd-floor belt cornice

    # Rusticated ashlar horizontal stone bands (verified in Ohlmer 1873)
    for z_band in (0.95, 1.45, 1.95, 2.45, 2.95):
        mg.add_box(0.0, 0.0, z_band, 24.52, 9.92, 0.08, "marble_carved")
        mg.add_box(0.0, 0.0, z_band, 10.92, 11.92, 0.08, "marble_carved")

    # 1st story arched Baroque window niches on flanking outer bays (South & North) & ends
    wing_bays_x = [-10.5, -7.1, 7.1, 10.5]
    for bx in wing_bays_x:
        for sy in (-1, 1):
            add_baroque_window_local(mg, (bx, sy * 4.90, 0.0), (1.0, 0.0, 0.0), (0.0, float(sy), 0.0), 0.85, 1.65, 2.10, arched=True, with_scroll=False)
    for sx in (-1, 1):
        for py in (-2.2, 2.2):
            add_baroque_window_local(mg, (sx * 12.20, py, 0.0), (0.0, 1.0, 0.0), (float(sx), 0.0, 0.0), 0.85, 1.55, 2.10, arched=True, with_scroll=False)

    # 1st story rusticated corner & bay pilasters
    pil_x = [-12.15, -8.80, -5.40, -1.80, 1.80, 5.40, 8.80, 12.15]
    for px in pil_x:
        y_face = 5.95 if abs(px) <= 5.5 else 4.95
        for sy in (-1, 1):
            mg.add_box(px, sy * y_face, 1.95, 0.44, 0.22, 2.95, "marble_white")

    # === 2ND STORY (Z = 3.68 .. 7.80 m) - FULL 7 BAYS ===
    mg.add_box(0.0, 0.0, 5.68, 24.4, 9.8, 4.00, "stucco_pink")     # wing 2nd-story wall
    mg.add_box(0.0, 0.0, 5.68, 10.8, 11.8, 4.00, "stucco_pink")    # center 2nd-story wall
    mg.add_box(0.0, 0.0, 7.68, 24.9, 10.3, 0.32, "marble_white")   # wing roof cornice
    mg.add_box(0.0, 0.0, 7.68, 11.3, 12.3, 0.32, "marble_white")   # center 2nd-story cornice

    # Coupled Baroque marble pilasters + tall windows across ALL 7 south & north bays (NO Chinese plaque!)
    all_bays_x = [-10.5, -7.1, -3.6, 0.0, 3.6, 7.1, 10.5]
    for bx in all_bays_x:
        y_face = 5.90 if abs(bx) < 5.0 else 4.90
        for sy in (-1, 1):
            add_baroque_window_local(
                mg,
                (bx, sy * y_face, 0.0),
                (1.0, 0.0, 0.0),
                (0.0, float(sy), 0.0),
                4.25,
                1.75 if abs(bx) < 5.0 else 1.58,
                2.55,
                arched=True,
                with_scroll=True,
            )
    # Wing East/West end windows (2 bays on each side)
    for sx in (-1, 1):
        for py in (-2.2, 2.2):
            add_baroque_window_local(
                mg,
                (sx * 12.20, py, 0.0),
                (0.0, 1.0, 0.0),
                (float(sx), 0.0, 0.0),
                4.25,
                1.55,
                2.55,
                arched=True,
                with_scroll=True,
            )

    # 2nd-story marble dado & coupled classical pilasters
    for px in pil_x:
        y_face = 5.96 if abs(px) <= 5.5 else 4.96
        for sy in (-1, 1):
            for dx in (-0.16, 0.16):
                mg.add_box(px + dx, sy * y_face, 5.65, 0.24, 0.24, 3.80, "marble_white")
            # Capital & base
            mg.add_box(px, sy * (y_face + 0.02), 7.36, 0.64, 0.30, 0.24, "marble_carved")
            mg.add_box(px, sy * (y_face + 0.02), 3.84, 0.64, 0.30, 0.24, "marble_carved")

    # Side wing flat roof white-marble balustraded parapets + corner urns (Z = 7.84 .. 8.75 m, verified in Plate 1 & 2 & Ohlmer!)
    for sx in (-1, 1):
        x_in, x_out = sx * 5.55, sx * 12.15
        # South edge parapet, North edge parapet, East/West end parapet
        add_balustrade_line(mg, (x_in, -4.85), (x_out, -4.85), 7.84, h=0.86, step=1.30)
        add_balustrade_line(mg, (x_in, 4.85), (x_out, 4.85), 7.84, h=0.86, step=1.30)
        add_balustrade_line(mg, (x_out, -4.85), (x_out, 4.85), 7.84, h=0.86, step=1.30)
        # Carved corner urns/finials on outer wing roof corners
        for sy in (-1, 1):
            mg.add_box(x_out, sy * 4.85, 8.85, 0.42, 0.42, 0.36, "marble_carved")
            mg.add_cyl(x_out, sy * 4.85, 9.25, 0.18, 0.26, 0.46, 8, "marble_white")
            mg.add_ico(x_out, sy * 4.85, 9.58, 0.20, 0.20, 0.26, "marble_carved", subdiv=1)

    # === 3RD STORY (Z = 7.84 .. 11.45 m) - INSET STRICTLY TO CENTRAL 3 BAYS ===
    mg.add_box(0.0, 0.0, 9.58, 10.6, 10.8, 3.50, "stucco_pink")     # central 3-bay upper block
    mg.add_box(0.0, 0.0, 11.38, 11.2, 11.4, 0.34, "marble_white")   # upper entablature cornice

    # Three tall arched Baroque windows on South & North (verified in Plate 1, Plate 2 & Ohlmer!)
    for bx in (-3.55, 0.0, 3.55):
        for sy in (-1, 1):
            add_baroque_window_local(
                mg,
                (bx, sy * 5.40, 0.0),
                (1.0, 0.0, 0.0),
                (0.0, float(sy), 0.0),
                8.28,
                1.65,
                2.32,
                arched=True,
                with_scroll=True,
            )
    # Two windows on East & West ends of 3rd story
    for sx in (-1, 1):
        for py in (-2.3, 2.3):
            add_baroque_window_local(
                mg,
                (sx * 5.30, py, 0.0),
                (0.0, 1.0, 0.0),
                (float(sx), 0.0, 0.0),
                8.28,
                1.55,
                2.32,
                arched=True,
                with_scroll=True,
            )

    # 3rd-story marble pilasters & capitals
    for px in (-5.25, -1.78, 1.78, 5.25):
        for sy in (-1, 1):
            for dx in (-0.15, 0.15):
                mg.add_box(px + dx, sy * 5.46, 9.58, 0.22, 0.22, 3.35, "marble_white")
            mg.add_box(px, sy * 5.48, 11.12, 0.58, 0.28, 0.22, "marble_carved")

    # === 3RD STORY CHINESE CURVED GLAZED-TILE HIP ROOF (Z = 11.55 .. 15.65 m) ===
    add_curved_hip_roof(mg, 0.0, 0.0, 11.55, 11.2, 11.4, ridge_h=3.85, over=0.72)

    mg.finalize()


# ---------------------------------------------------------------------------
# 5. Twin Chevron Staircases (South & North) + North Fountain Courtyard
# ---------------------------------------------------------------------------
def build_chevron_stair(mg, x_start, y_start, x_end, y_end, z_top, width, n_steps=14):
    """Build a solid masonry staircase flight with marble treads and inclined stone balustrade."""
    v0 = Vector((x_start, y_start, 0.0))
    v1 = Vector((x_end, y_end, 0.0))
    d = v1 - v0
    length = d.length
    u = d.normalized()
    perp = Vector((-u.y, u.x, 0.0))
    ang = math.atan2(u.y, u.x)

    # Solid carved stone masonry support ramp wedge under stairs (confirmed in Ohlmer 1873!)
    hw = width * 0.5
    p_b0 = v0 - perp * hw
    p_b1 = v0 + perp * hw
    p_e0 = v1 - perp * hw
    p_e1 = v1 + perp * hw
    # Ramp polygon along vertical face (z from 0 to slope)
    bot_ring = [(p_b0.x, p_b0.y, 0.0), (p_e0.x, p_e0.y, 0.0), (p_e1.x, p_e1.y, 0.0), (p_b1.x, p_b1.y, 0.0)]
    top_ring = [(p_b0.x, p_b0.y, z_top - 0.12), (p_e0.x, p_e0.y, 0.15), (p_e1.x, p_e1.y, 0.15), (p_b1.x, p_b1.y, z_top - 0.12)]
    mg.add_quad_prism(bot_ring, top_ring, "stone_rustic")

    # Individual marble steps
    step_len = length / n_steps
    dz = z_top / n_steps
    for i in range(n_steps):
        t = (i + 0.5) / n_steps
        pc = v0.lerp(v1, t)
        sz_step = z_top * (1.0 - i / n_steps)
        # Only upper tread slab needed above solid ramp wedge
        z_tread = z_top - (i + 0.5) * dz
        mg.add_box(pc.x, pc.y, z_tread, step_len + 0.06, width + 0.08, dz + 0.12, "marble_white", rot_z=ang)

    # Inclined white-marble balustrades along both sides of flight
    slope_ang = math.atan2(-z_top, length)
    diag_len = math.hypot(length, z_top)
    for sgn in (-1, 1):
        rail_mid = (v0 + v1) * 0.5 + perp * (sgn * (hw + 0.10))
        # Handrail & lower stringer
        mat_pos = Vector((rail_mid.x, rail_mid.y, z_top * 0.5 + 0.78))
        prev = len(mg.bm.faces)
        m = (
            Matrix.Translation(mat_pos)
            @ Euler((0.0, -slope_ang, ang), "XYZ").to_matrix().to_4x4()
            @ Matrix.Diagonal((diag_len + 0.25, 0.22, 0.16, 1.0))
        )
        bmesh.ops.create_cube(mg.bm, size=1.0, matrix=m)
        mg._tag_new_faces(prev, "marble_white")
        # Stepped balusters
        for k in range(6):
            tk = (k + 0.5) / 6.0
            pb = v0.lerp(v1, tk) + perp * (sgn * (hw + 0.10))
            zb = z_top * (1.0 - tk)
            mg.add_cyl(pb.x, pb.y, zb + 0.40, 0.065, 0.08, 0.74, 6, "marble_carved")
        # Bottom newel pier & urn
        pe = v1 + perp * (sgn * (hw + 0.12))
        mg.add_box(pe.x, pe.y, 0.58, 0.46, 0.46, 1.16, "marble_white", rot_z=ang)
        mg.add_cyl(pe.x, pe.y, 1.38, 0.16, 0.22, 0.36, 8, "marble_carved")


def build_stairs_and_north_garden(mats):
    mg = MeshGroup("Stairs_And_North_Court", mats)

    # === SOUTH TWIN CHEVRON GRAND STAIRCASES & GROTTO WALL (Plate 1 & Ohlmer 1873) ===
    # Central 2nd-floor terrace platform (X = -3.6..3.6, Y = -8.7..-5.9, Z = 3.6)
    mg.add_box(0.0, -7.30, 1.80, 7.20, 2.80, 3.60, "stone_rustic")
    mg.add_box(0.0, -7.30, 3.58, 7.50, 3.10, 0.24, "marble_white")
    # Balustrade along front edge of 2nd-floor landing
    add_balustrade_line(mg, (-3.55, -8.72), (3.55, -8.72), 3.70, h=0.88, step=1.40)
    # Pair of ornate stone urn pedestals flanking the landing balustrade (Plate 1)
    for sx in (-1, 1):
        mg.add_box(sx * 3.55, -8.72, 4.35, 0.62, 0.62, 1.30, "marble_carved")
        mg.add_cyl(sx * 3.55, -8.72, 5.30, 0.24, 0.34, 0.60, 8, "marble_white")
        mg.add_ico(sx * 3.55, -8.72, 5.72, 0.24, 0.24, 0.32, "marble_carved", subdiv=1)

    # Central Baroque fountain grotto niche under the south terrace (Y = -8.70)
    mg.add_box(0.0, -8.76, 1.58, 2.50, 0.30, 2.75, "marble_carved")
    mg.add_box(0.0, -8.84, 1.48, 1.45, 0.22, 2.15, "stone_rustic")
    # Carved Baroque shell-arch hood & keystone over grotto niche
    pts_g = []
    for k in range(9):
        ang = math.pi * k / 8.0
        pts_g.append((math.cos(ang) * 0.85, -8.88, 2.15 + math.sin(ang) * 0.65))
    mg.add_tube(pts_g, 0.13, 6, "marble_white")
    mg.add_box(0.0, -8.92, 2.84, 0.28, 0.22, 0.36, "marble_carved")
    mg.add_cyl(0.0, -8.90, 1.25, 0.55, 0.32, 0.90, 10, "marble_carved")
    # Semicircular grotto catch pool at ground level
    mg.add_cyl(0.0, -9.55, 0.28, 1.90, 2.00, 0.56, 16, "marble_white")
    mg.add_cyl(0.0, -9.55, 0.45, 1.68, 1.68, 0.12, 16, "water_pool")
    mg.add_tube([(0.0, -8.92, 1.70), (0.0, -9.35, 1.28), (0.0, -9.62, 0.45)], 0.08, 6, "water_jet")

    # Twin chevron staircases curving outward E/W then forward to Y = -12.6
    for sx in (-1, 1):
        build_chevron_stair(mg, sx * 3.4, -7.4, sx * 10.6, -12.4, 3.60, 2.25, n_steps=14)
        # Solid masonry corner pier connecting stairs
        mg.add_box(sx * 10.9, -12.7, 0.58, 1.2, 1.2, 1.16, "marble_carved")

    # === NORTH TWIN CHEVRON GRAND STAIRCASES & BAROQUE FOUNTAIN COURTYARD (Plate 2) ===
    mg.add_box(0.0, 7.35, 1.80, 7.40, 2.90, 3.60, "stone_rustic")
    mg.add_box(0.0, 7.35, 3.58, 7.70, 3.20, 0.24, "marble_white")
    add_balustrade_line(mg, (-3.65, 8.82), (3.65, 8.82), 3.70, h=0.88, step=1.40)
    for sx in (-1, 1):
        build_chevron_stair(mg, sx * 3.5, 7.4, sx * 10.8, 12.2, 3.60, 2.25, n_steps=14)
        # Low balustrade framing north ground terrace bays
        add_balustrade_line(mg, (sx * 10.8, 12.3), (sx * 13.8, 12.3), 0.0, h=0.84, step=1.25)

    # North courtyard multi-lobed fountain basin centered at (0, 18.2, 0.0) (Plate 2)
    ny_f = 18.2
    mg.add_cyl(0.0, ny_f, 0.06, 5.4, 5.6, 0.12, 24, "paving_dark")  # circular stone walk
    # 4-lobed Baroque basin
    n_pts = 48
    ring_in, ring_out, ring_top_in, ring_top_out = [], [], [], []
    for k in range(n_pts):
        th = 2.0 * math.pi * k / n_pts
        r_lobe = 3.45 + 0.65 * math.cos(4.0 * th)
        c, s = math.cos(th), math.sin(th)
        ring_in.append((r_lobe * c, ny_f + r_lobe * s, 0.04))
        ring_out.append(((r_lobe + 0.42) * c, ny_f + (r_lobe + 0.42) * s, 0.04))
        ring_top_in.append((r_lobe * c, ny_f + r_lobe * s, 0.68))
        ring_top_out.append(((r_lobe + 0.42) * c, ny_f + (r_lobe + 0.42) * s, 0.68))
    prev = len(mg.bm.faces)
    v_bi = [mg.bm.verts.new(p) for p in ring_in]
    v_bo = [mg.bm.verts.new(p) for p in ring_out]
    v_ti = [mg.bm.verts.new(p) for p in ring_top_in]
    v_to = [mg.bm.verts.new(p) for p in ring_top_out]
    for k in range(n_pts):
        k2 = (k + 1) % n_pts
        mg.bm.faces.new((v_bo[k], v_bo[k2], v_to[k2], v_to[k]))
        mg.bm.faces.new((v_to[k], v_to[k2], v_ti[k2], v_ti[k]))
        mg.bm.faces.new((v_ti[k], v_ti[k2], v_bi[k2], v_bi[k]))
    mg._tag_new_faces(prev, "marble_white")
    # 4-lobed Baroque basin water surface matched strictly inside inner lobed coping (Z = 0.48 m)
    prev_w = len(mg.bm.faces)
    w_ring = []
    for k in range(n_pts):
        th = 2.0 * math.pi * k / n_pts
        r_lobe = (3.45 + 0.65 * math.cos(4.0 * th)) - 0.04
        w_ring.append(mg.bm.verts.new((r_lobe * math.cos(th), ny_f + r_lobe * math.sin(th), 0.48)))
    mg.bm.faces.new(w_ring)
    mg._tag_new_faces(prev_w, "water_pool")
    # Center tiered Baroque fountain vase & central jet
    mg.add_cyl(0.0, ny_f, 0.85, 0.95, 0.55, 0.85, 10, "marble_carved")
    mg.add_cyl(0.0, ny_f, 1.55, 1.30, 0.45, 0.55, 12, "marble_white")
    mg.add_cyl(0.0, ny_f, 2.35, 0.42, 0.62, 1.05, 10, "marble_carved")
    mg.add_cyl(0.0, ny_f, 3.10, 0.72, 0.25, 0.42, 10, "marble_white")
    mg.add_cyl(0.0, ny_f, 4.95, 0.11, 0.05, 3.40, 8, "water_jet")

    # Clipped European topiary cypresses flanking north parterres (Plate 2)
    for sx in (-1, 1):
        for gx, gy, h in [
            (sx * 7.8, 15.2, 3.4), (sx * 11.5, 15.2, 4.0), (sx * 15.2, 15.2, 3.6),
            (sx * 9.5, 20.8, 4.2), (sx * 14.5, 20.8, 4.4), (sx * 19.2, 18.0, 4.8),
        ]:
            mg.add_cyl(gx, gy, 0.40, 0.16, 0.12, 0.80, 6, "bark")
            mg.add_cyl(gx, gy, 0.75 + h * 0.45, 0.92, 0.10, h, 8, "pine")

    mg.finalize()


# ---------------------------------------------------------------------------
# 6. East & West Curved Baroque Stone Arcades + Two-Story Octagonal Pavilions
# ---------------------------------------------------------------------------
def build_arcades_and_pavilions(mats):
    mg = MeshGroup("Arcades_And_Music_Pavilions", mats)

    # Smooth circular arc connecting main palace side flank (+/-12.2, -2.0) to octagonal pavilion (+/-20.6, -18.8)
    # Center of east arc circle so it passes near (12.2, -2.0) and curves smoothly outward to (20.6, -18.8)
    # Use quadratic Bezier curve in XY for East side, mirror by -X for West side
    p0 = Vector((12.2, -2.0))
    p1 = Vector((19.6, -5.8))
    p2 = Vector((21.2, -16.6))

    n_bays = 8
    arc_pts = []
    for i in range(n_bays + 1):
        t = i / n_bays
        q = (1.0 - t) ** 2 * p0 + 2.0 * (1.0 - t) * t * p1 + (t ** 2) * p2
        arc_pts.append(q)

    gallery_w = 2.80
    for sx in (-1, 1):
        pts_s = [Vector((sx * p.x, p.y)) for p in arc_pts]
        for i in range(n_bays):
            a, b = pts_s[i], pts_s[i + 1]
            d = b - a
            seg_len = d.length
            u = d.normalized()
            # Outward plaza-facing normal (pointing toward center x=0, y=-18)
            inward = Vector((-u.y, u.x))
            if (inward.x * (-a.x) + inward.y * (-18.0 - a.y)) < 0:
                inward = -inward
            outward = -inward
            mid = (a + b) * 0.5
            ang = math.atan2(u.y, u.x)

            # Gallery structural segments: plinth, stucco gallery wall, cornice, top balustrade
            mg.add_box(mid.x, mid.y, 0.30, seg_len + 0.14, gallery_w + 0.20, 0.60, "marble_white", rot_z=ang)
            mg.add_box(mid.x, mid.y, 2.65, seg_len + 0.08, gallery_w, 4.10, "stucco_pink", rot_z=ang)
            mg.add_box(mid.x, mid.y, 4.84, seg_len + 0.22, gallery_w + 0.38, 0.30, "marble_white", rot_z=ang)

            # Flat roof slab & carved marble parapet balustrade on BOTH inner & outer edges (Plate 1!)
            for face_dir in (inward, outward):
                bp0 = a + face_dir * (gallery_w * 0.46)
                bp1 = b + face_dir * (gallery_w * 0.46)
                add_balustrade_line(mg, (bp0.x, bp0.y), (bp1.x, bp1.y), 4.99, h=0.78, step=1.15)
                # Window on both sides of each arcade bay
                w_face = (mid.x + face_dir.x * (gallery_w * 0.50), mid.y + face_dir.y * (gallery_w * 0.50), 0.0)
                add_baroque_window_local(
                    mg,
                    w_face,
                    (u.x, u.y, 0.0),
                    (face_dir.x, face_dir.y, 0.0),
                    0.92,
                    seg_len * 0.58,
                    2.85,
                    arched=True,
                    with_scroll=False,
                )

            # White-marble classical pilasters at pier divisions + stone roof urn finials
            for p_node in (a, b):
                for face_dir in (inward, outward):
                    pp = p_node + face_dir * (gallery_w * 0.52)
                    mg.add_box(pp.x, pp.y, 2.68, 0.38, 0.26, 4.10, "marble_white", rot_z=ang)
                # Small stone urn along gallery roof balustrade
                up_p = p_node + inward * (gallery_w * 0.46)
                mg.add_cyl(up_p.x, up_p.y, 5.95, 0.14, 0.20, 0.34, 6, "marble_carved")

    # === TWIN TWO-STORY OCTAGONAL MUSIC PAVILIONS (Plate 1 left & right!) ===
    for sx in (-1, 1):
        px_c, py_c = sx * 21.6, -19.2
        r1 = 4.35
        r2 = 3.92
        yaw_oct = math.pi / 8.0

        # Ground floor octagonal plinth & body (Z = 0.0 .. 4.10 m)
        mg.add_cyl(px_c, py_c, 0.28, r1 + 0.38, r1 + 0.38, 0.56, 8, "marble_white", rot_z=yaw_oct)
        mg.add_cyl(px_c, py_c, 2.25, r1, r1, 3.45, 8, "stucco_pink", rot_z=yaw_oct)
        mg.add_cyl(px_c, py_c, 4.08, r1 + 0.28, r1 + 0.28, 0.30, 8, "marble_white", rot_z=yaw_oct)

        # 2nd floor octagonal body (Z = 4.23 .. 7.85 m)
        mg.add_cyl(px_c, py_c, 4.36, r2 + 0.18, r2 + 0.18, 0.26, 8, "marble_carved", rot_z=yaw_oct)
        mg.add_cyl(px_c, py_c, 6.08, r2, r2, 3.25, 8, "stucco_pink", rot_z=yaw_oct)
        mg.add_cyl(px_c, py_c, 7.82, r2 + 0.28, r2 + 0.28, 0.30, 8, "marble_white", rot_z=yaw_oct)

        # Paired white-marble corner columns/pilasters on both stories (signature look in Plate 1!)
        for k in range(8):
            ang_v = yaw_oct + 2.0 * math.pi * k / 8.0
            vx = px_c + (r1 + 0.10) * math.cos(ang_v)
            vy = py_c + (r1 + 0.10) * math.sin(ang_v)
            mg.add_cyl(vx, vy, 2.25, 0.20, 0.18, 3.40, 8, "marble_white")
            vx2 = px_c + (r2 + 0.08) * math.cos(ang_v)
            vy2 = py_c + (r2 + 0.08) * math.sin(ang_v)
            mg.add_cyl(vx2, vy2, 6.08, 0.18, 0.16, 3.22, 8, "marble_white")

        # Openings & Baroque relief panels on all 8 octagonal faces
        apothem1 = r1 * math.cos(math.pi / 8.0)
        apothem2 = r2 * math.cos(math.pi / 8.0)
        for k in range(8):
            ang_n = yaw_oct + math.pi / 8.0 + 2.0 * math.pi * k / 8.0
            nx, ny = math.cos(ang_n), math.sin(ang_n)
            tx, ty = -ny, nx
            # Ground floor face
            fc1 = (px_c + nx * apothem1, py_c + ny * apothem1, 0.0)
            if k % 2 == 0:
                add_baroque_window_local(mg, fc1, (tx, ty, 0.0), (nx, ny, 0.0), 0.72, 1.55, 2.65, arched=True, with_scroll=True)
            else:
                add_local_box(mg, fc1, (tx, ty, 0.0), (nx, ny, 0.0), (0, 0, 1), 0.0, 0.09, 2.22, 1.65, 0.16, 2.20, "marble_carved")
                add_local_box(mg, fc1, (tx, ty, 0.0), (nx, ny, 0.0), (0, 0, 1), 0.0, 0.14, 2.22, 0.90, 0.12, 1.15, "marble_white")
            # 2nd floor face
            fc2 = (px_c + nx * apothem2, py_c + ny * apothem2, 0.0)
            if k % 2 == 0:
                add_baroque_window_local(mg, fc2, (tx, ty, 0.0), (nx, ny, 0.0), 4.65, 1.48, 2.55, arched=False, with_scroll=True)
            else:
                add_local_box(mg, fc2, (tx, ty, 0.0), (nx, ny, 0.0), (0, 0, 1), 0.0, 0.09, 6.08, 1.55, 0.16, 2.20, "marble_carved")
                mg.add_cyl(fc2[0] + nx * 0.14, fc2[1] + ny * 0.14, 6.08, 0.52, 0.52, 0.14, 8, "marble_white", rot_x=math.pi / 2, rot_z=ang_n + math.pi / 2)

        # Semicircular front step apron facing south/inward toward plaza
        mg.add_cyl(px_c, py_c - r1 - 0.15, 0.16, 1.45, 1.55, 0.32, 12, "marble_white")

        # Curved octagonal Chinese glazed roof (Z = 7.97 .. 11.15 m) + openwork ridge cresting!
        r_eave = r2 + 0.78
        r_mid = r2 * 0.62
        r_top = 1.25
        prev = len(mg.bm.faces)
        ring_eave = [
            mg.bm.verts.new((px_c + r_eave * math.cos(yaw_oct + 2 * math.pi * k / 8), py_c + r_eave * math.sin(yaw_oct + 2 * math.pi * k / 8), 7.97))
            for k in range(8)
        ]
        ring_mid = [
            mg.bm.verts.new((px_c + r_mid * math.cos(yaw_oct + 2 * math.pi * k / 8), py_c + r_mid * math.sin(yaw_oct + 2 * math.pi * k / 8), 8.95))
            for k in range(8)
        ]
        ring_top = [
            mg.bm.verts.new((px_c + r_top * math.cos(yaw_oct + 2 * math.pi * k / 8), py_c + r_top * math.sin(yaw_oct + 2 * math.pi * k / 8), 10.45))
            for k in range(8)
        ]
        mg.bm.faces.new(ring_eave[::-1])
        mg.bm.faces.new(ring_top)
        for k in range(8):
            k2 = (k + 1) % 8
            mg.bm.faces.new((ring_eave[k], ring_eave[k2], ring_mid[k2], ring_mid[k]))
            mg.bm.faces.new((ring_mid[k], ring_mid[k2], ring_top[k2], ring_top[k]))
        mg._tag_new_faces(prev, "glaze_peacock")

        # Gold eave ring, 8 curved hip ribs, and openwork crown cresting (Plate 1!)
        mg.add_cyl(px_c, py_c, 7.92, r_eave * 0.96, r_eave * 0.98, 0.16, 8, "glaze_yellow", rot_z=yaw_oct)
        for k in range(8):
            ang_v = yaw_oct + 2.0 * math.pi * k / 8.0
            p_e = Vector((px_c + r_eave * math.cos(ang_v), py_c + r_eave * math.sin(ang_v), 8.05))
            p_m = Vector((px_c + r_mid * math.cos(ang_v), py_c + r_mid * math.sin(ang_v), 9.03))
            p_t = Vector((px_c + r_top * math.cos(ang_v), py_c + r_top * math.sin(ang_v), 10.52))
            mg.add_tube([p_e, p_m, p_t], 0.085, 5, "glaze_yellow")
            # Openwork ridge cresting posts around top octagonal platform (signature detail from Plate 1!)
            mg.add_box(p_t.x, p_t.y, 10.92, 0.16, 0.16, 0.85, "glaze_yellow")
            mg.add_ico(p_t.x, p_t.y, 11.42, 0.14, 0.14, 0.18, "glaze_yellow", subdiv=1)

        mg.add_cyl(px_c, py_c, 11.08, r_top * 0.98, r_top * 0.98, 0.22, 8, "glaze_yellow", rot_z=yaw_oct)
        mg.add_cyl(px_c, py_c, 10.52, r_top * 0.95, 0.12, 0.65, 8, "glaze_peacock", rot_z=yaw_oct)
        mg.add_ico(px_c, py_c, 11.15, 0.34, 0.34, 0.44, "glaze_yellow", subdiv=1)

    mg.finalize()


# ---------------------------------------------------------------------------
# 7. South Begonia Fountain Basin (海棠形喷水池 · 翻尾铜鱼 · 喷泉铜禽)
# ---------------------------------------------------------------------------
def begonia_point(th, rx=8.8, ry=5.3):
    """4-lobed begonia (海棠形) plan curve centered at origin."""
    lobe = 1.0 + 0.18 * math.cos(4.0 * th) - 0.08 * math.cos(2.0 * th)
    return rx * lobe * math.cos(th), ry * lobe * math.sin(th)


def build_begonia_fountain(mats):
    mg = MeshGroup("South_Begonia_Fountain", mats)
    cy = -19.2

    # Outer stone coping ring + water strictly below coping (coping Z = 0.72, water Z = 0.44)
    n_pts = 56
    v_bi, v_bo, v_ti, v_to = [], [], [], []
    prev = len(mg.bm.faces)
    water_verts = []
    for k in range(n_pts):
        th = 2.0 * math.pi * k / n_pts
        x_in, y_in = begonia_point(th, rx=8.3, ry=4.9)
        x_out, y_out = begonia_point(th, rx=8.85, ry=5.40)
        v_bi.append(mg.bm.verts.new((x_in, cy + y_in, 0.04)))
        v_bo.append(mg.bm.verts.new((x_out, cy + y_out, 0.04)))
        v_ti.append(mg.bm.verts.new((x_in, cy + y_in, 0.72)))
        v_to.append(mg.bm.verts.new((x_out, cy + y_out, 0.72)))
    for k in range(n_pts):
        k2 = (k + 1) % n_pts
        mg.bm.faces.new((v_bo[k], v_bo[k2], v_to[k2], v_to[k]))
        mg.bm.faces.new((v_to[k], v_to[k2], v_ti[k2], v_ti[k]))
        mg.bm.faces.new((v_ti[k], v_ti[k2], v_bi[k2], v_bi[k]))
    mg._tag_new_faces(prev, "marble_white")

    # Water plane inside basin strictly below coping (Z = 0.44 m)
    prev = len(mg.bm.faces)
    for k in range(n_pts):
        th = 2.0 * math.pi * k / n_pts
        x_w, y_w = begonia_point(th, rx=8.25, ry=4.85)
        water_verts.append(mg.bm.verts.new((x_w, cy + y_w, 0.44)))
    mg.bm.faces.new(water_verts)
    mg._tag_new_faces(prev, "water_pool")

    # Central stone rockery plinth + upturned bronze spouting fish (翻尾铜鱼) + tall central jet
    mg.add_ico(0.0, cy, 0.55, 1.45, 1.25, 0.65, "rock_taihu", subdiv=2)
    mg.add_cyl(0.0, cy, 1.45, 0.55, 0.28, 1.20, 8, "bronze")
    mg.add_ico(0.0, cy + 0.15, 2.15, 0.40, 0.55, 0.30, "bronze", subdiv=1)  # tail fluke
    mg.add_cyl(0.0, cy, 4.35, 0.13, 0.06, 4.30, 8, "water_jet")          # tall central column
    mg.add_ico(0.0, cy, 6.45, 0.42, 0.42, 0.58, "water_jet", subdiv=1)     # splash crown

    # Pair of ornate carved Baroque stone fountain vases flanking the basin foreground (Plate 1!)
    for sx in (-1, 1):
        vx, vy = sx * 4.85, cy - 4.35
        mg.add_box(vx, vy, 0.48, 1.10, 1.10, 0.96, "marble_carved")
        mg.add_cyl(vx, vy, 1.22, 0.38, 0.52, 0.58, 10, "marble_white")
        mg.add_cyl(vx, vy, 1.72, 0.54, 0.28, 0.46, 10, "marble_carved")
        mg.add_cyl(vx, vy, 2.18, 0.24, 0.42, 0.48, 10, "marble_white")
        mg.add_cyl(vx, vy, 3.05, 0.08, 0.22, 1.35, 8, "water_jet")

    # 12 stylized bronze waterfowl/animals on the marble coping spouting inward parabolic water jets
    for i in range(12):
        th = 2.0 * math.pi * i / 12.0 + math.pi / 12.0
        bx, by = begonia_point(th, rx=8.45, ry=5.02)
        by += cy
        ang_in = math.atan2(cy - by, -bx)
        # Bronze plinth & stylized bird/sheep body
        mg.add_box(bx, by, 0.80, 0.34, 0.34, 0.16, "marble_carved", rot_z=ang_in)
        mg.add_ico(bx, by, 1.05, 0.26, 0.18, 0.20, "bronze", subdiv=1)
        mg.add_cyl(bx + math.cos(ang_in) * 0.18, by + math.sin(ang_in) * 0.18, 1.24, 0.06, 0.04, 0.30, 6, "bronze", rot_y=0.35, rot_z=ang_in)
        # Parabolic inward water arc toward central basin
        p_start = Vector((bx + math.cos(ang_in) * 0.28, by + math.sin(ang_in) * 0.28, 1.35))
        p_end = Vector((bx * 0.28, cy + (by - cy) * 0.28, 0.44))
        p_mid = (p_start + p_end) * 0.5 + Vector((0.0, 0.0, 1.55))
        pts_arc = []
        for s in range(7):
            t = s / 6.0
            pts_arc.append((1 - t) ** 2 * p_start + 2 * (1 - t) * t * p_mid + t ** 2 * p_end)
        mg.add_tube(pts_arc, 0.042, 5, "water_jet")

    mg.finalize()


# ---------------------------------------------------------------------------
# 8. Full-Environment Landscape, South Lakeside Balustrade, Lake & West Gate
# ---------------------------------------------------------------------------
def build_landscape(mats):
    env = MeshGroup("Courtyard_And_Landscape", mats)

    # 1. Courtyard stone terrace & outer garden ground (Z = 0.0, Y = -28.8 .. +26.0)
    env.add_box(0.0, -1.4, -0.25, 68.0, 54.8, 0.50, "paving_light")
    # Outer lawns & embankment
    env.add_box(0.0, 44.0, -0.40, 110.0, 36.0, 0.40, "grass")
    env.add_box(-52.0, -1.4, -0.40, 36.0, 90.0, 0.40, "grass")
    env.add_box(52.0, -1.4, -0.40, 36.0, 90.0, 0.40, "grass")

    # Clipped paving joints in courtyard (strictly within X = -28..28, Y = -28.4..25.0)
    for px in range(-26, 28, 4):
        env.add_box(float(px), -1.7, 0.012, 0.08, 53.0, 0.018, "paving_dark")
    for py in range(-26, 26, 4):
        env.add_box(0.0, float(py), 0.012, 56.0, 0.08, 0.018, "paving_dark")

    # 2. South Lakeside White-Marble Balustrade + Central Semicircular Overlook (Plate 1!)
    y_lake_edge = -28.8
    r_overlook = 3.8
    add_balustrade_line(env, (-33.5, y_lake_edge), (-r_overlook, y_lake_edge), 0.0, h=0.92, step=1.35)
    add_balustrade_line(env, (r_overlook, y_lake_edge), (33.5, y_lake_edge), 0.0, h=0.92, step=1.35)
    # Semicircular overlook terrace jutting south over the lake + stone base
    env.add_cyl(0.0, y_lake_edge, -0.45, r_overlook + 0.35, r_overlook + 0.35, 0.90, 16, "marble_white")
    n_arc = 10
    for i in range(n_arc):
        a0 = math.pi + math.pi * i / n_arc
        a1 = math.pi + math.pi * (i + 1) / n_arc
        add_balustrade_line(
            env,
            (r_overlook * math.cos(a0), y_lake_edge + r_overlook * math.sin(a0)),
            (r_overlook * math.cos(a1), y_lake_edge + r_overlook * math.sin(a1)),
            0.0,
            h=0.92,
            step=1.20,
        )

    # Stone quay embankment wall down to lake bottom + South Lake water surface (Z = -1.05 m)
    env.add_box(0.0, -29.0, -0.85, 68.0, 0.60, 1.70, "stone_rustic")
    env.add_box(0.0, -48.0, -1.08, 120.0, 38.5, 0.12, "water_pool")

    # 3. West Baroque Arched Garden Wall & Gate (low stepped wall + tall Baroque portal on Plate 1 left!)
    xw = -31.8
    env.add_box(xw, -6.0, 1.15, 0.55, 46.0, 2.30, "brick_gray")
    env.add_box(xw, -6.0, 2.38, 0.80, 46.4, 0.24, "marble_white")
    # Ornate arched Baroque gateway at (-31.8, -22.5)
    yg = -22.5
    env.add_box(xw + 0.20, yg, 3.10, 1.20, 6.20, 6.20, "marble_white")
    env.add_box(xw + 0.25, yg, 2.20, 1.32, 2.80, 4.10, "glass_dark")
    env.add_box(xw + 0.30, yg, 6.65, 1.38, 4.20, 1.05, "marble_carved")
    env.add_ico(xw + 0.30, yg, 7.50, 0.42, 0.72, 0.62, "marble_carved", subdiv=1)

    # East low boundary wall + Taihu rockeries framing outer edges (Plate 1 right!)
    env.add_box(31.8, -6.0, 1.15, 0.55, 46.0, 2.30, "brick_gray")
    env.add_box(31.8, -6.0, 2.38, 0.80, 46.4, 0.24, "marble_white")

    rng = random.Random(1751)
    for rx, ry, rs in [
        (-28.5, -26.8, 1.2), (-26.8, -27.2, 0.9),
        (28.5, -25.5, 1.5), (30.0, -22.0, 1.8), (29.2, -16.5, 1.4),
    ]:
        env.add_ico(rx, ry, 0.65 * rs, 1.35 * rs, 1.05 * rs, 0.90 * rs, "rock_taihu", subdiv=1)

    # Clipped courtyard evergreen cypresses & framing autumn trees (not blocking the south facade!)
    for cx, cy in [
        (-16.2, -10.5), (-18.0, -14.2), (16.2, -10.5), (18.0, -14.2),
        (-27.2, -8.5), (-27.2, -3.5), (27.2, -8.5), (27.2, -3.5),
    ]:
        h = rng.uniform(3.6, 4.6)
        env.add_cyl(cx, cy, 0.45, 0.15, 0.11, 0.90, 6, "bark")
        env.add_cyl(cx, cy, 0.8 + h * 0.45, 0.88, 0.10, h, 8, "pine")

    for tx, ty, sc, mk in [
        (-29.5, -18.5, 1.20, "autumn"), (-30.5, 4.5, 1.25, "willow"),
        (29.5, -14.5, 1.22, "pine"), (30.2, 3.5, 1.25, "autumn"),
        (-22.5, 22.5, 1.30, "pine"), (22.5, 22.5, 1.30, "willow"),
        (-12.0, 26.5, 1.20, "autumn"), (12.0, 26.5, 1.20, "pine"),
    ]:
        th = 4.3 * sc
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
    bd.add_box(0.0, 20.0, -1.25, 600.0, 520.0, 0.24, "grass")
    bd.add_box(0.0, -78.0, -1.12, 600.0, 110.0, 0.10, "water_pool")
    rng = random.Random(1751)
    # Distant multi-clustered woodland belt framing North, West, and East horizon
    for k in range(44):
        bx = -76.0 + k * 3.5 + rng.uniform(-0.8, 0.8)
        by = 34.0 + rng.uniform(0.0, 16.0)
        sc = rng.uniform(1.2, 1.8)
        mk = rng.choice(["pine", "pine", "willow", "autumn"])
        bd.add_cyl(bx, by, 2.3 * sc, 0.28 * sc, 0.16 * sc, 4.6 * sc, 6, "bark")
        bd.add_ico(bx, by, 5.2 * sc, 2.7 * sc, 2.7 * sc, 2.2 * sc, mk, subdiv=2)
        bd.add_ico(bx - 1.2 * sc, by + 0.8 * sc, 4.5 * sc, 2.0 * sc, 2.0 * sc, 1.7 * sc, mk, subdiv=1)
        bd.add_ico(bx + 1.2 * sc, by - 0.6 * sc, 4.6 * sc, 1.9 * sc, 1.9 * sc, 1.7 * sc, mk, subdiv=1)
    for sx in (-1, 1):
        for k in range(22):
            bx = sx * (38.0 + rng.uniform(0.0, 18.0))
            by = -24.0 + k * 3.2
            sc = rng.uniform(1.1, 1.7)
            mk = rng.choice(["pine", "willow", "autumn"])
            bd.add_cyl(bx, by, 2.2 * sc, 0.26 * sc, 0.16 * sc, 4.4 * sc, 6, "bark")
            bd.add_ico(bx, by, 4.8 * sc, 2.5 * sc, 2.5 * sc, 2.1 * sc, mk, subdiv=2)
    return bd.finalize()


# ---------------------------------------------------------------------------
# 9. Lighting, Cameras, GLB Export & Rendering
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
    sky.sun_rotation = math.radians(225.0)  # golden autumn sun from SW illuminating the South & West elevations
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

    build_main_palace(mats)
    build_stairs_and_north_garden(mats)
    build_arcades_and_pavilions(mats)
    build_begonia_fountain(mats)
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

    # Elevated SSE 3/4 view echoing Plate 1 so main 3-bay-top palace, curved stone arcades,
    # both 2-story octagonal music pavilions, begonia fountain, lakeside balustrade & south lake are all cleanly framed
    cam_hero = add_camera("Cam_Hero", (9.5, -63.0, 15.2), (0.0, -13.5, 4.4), lens=30.0)
    scene.camera = cam_hero
    tmp_hero = RENDERS_DIR / "_tmp_hero.png"
    scene.render.filepath = str(tmp_hero)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_hero, RENDERS_DIR / "xieqiqu-hero.webp", quality=90)

    bpy.data.objects.remove(backdrop, do_unlink=True)
    setup_studio_world()
    setup_cycles(samples=28)
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1200

    # 1) Front view (from South looking North at Plate 1 elevation)
    cam_front = add_camera("Cam_Front", (0.0, -95.0, 6.2), (0.0, -10.0, 5.8), ortho_scale=68.0)
    scene.camera = cam_front
    tmp_front = RENDERS_DIR / "_tmp_front.png"
    scene.render.filepath = str(tmp_front)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_front, RENDERS_DIR / "xieqiqu-front.webp", quality=88, bg_hex=(242, 239, 233))

    # 2) Side view (from West looking East showing palace depth, south & north chevron stairs & pavilions)
    cam_side = add_camera("Cam_Side", (-95.0, -5.0, 6.2), (0.0, -5.0, 5.8), ortho_scale=66.0)
    scene.camera = cam_side
    tmp_side = RENDERS_DIR / "_tmp_side.png"
    scene.render.filepath = str(tmp_side)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_side, RENDERS_DIR / "xieqiqu-side.webp", quality=88, bg_hex=(242, 239, 233))

    # 3) Oblique studio overview (revealing both South begonia basin & North courtyard fountain)
    cam_obl = add_camera("Cam_Oblique", (52.0, -52.0, 42.0), (0.0, -5.0, 3.6), ortho_scale=84.0)
    scene.camera = cam_obl
    tmp_obl = RENDERS_DIR / "_tmp_oblique.png"
    scene.render.filepath = str(tmp_obl)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_obl, RENDERS_DIR / "xieqiqu-oblique.webp", quality=88, bg_hex=(242, 239, 233))

    print("[DONE] Xieqiqu 3D assets rendered successfully!", flush=True)


if __name__ == "__main__":
    main()
