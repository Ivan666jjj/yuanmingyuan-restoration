"""
Blender 5.3.1 Full-Environment Parametric Restoration Script
Scene: 长春园 · 远瀛观 (Yuanyingguan / Hall of Distant Seas, Xiyang Lou)
Historical Basis:
  - 1786 Imperial Copperplate Engraving 《圆明园西洋楼二十景》 Plate 14 (远瀛观正面)
  - 1872-1873 Ernst Ohlmer ruins photograph (giant grapevine columns & sunburst pediment)
  - 1922-1927 Herbert C. White ruins photograph (columns, festoons & stone archway)
Outputs (defaults to public/models/yuanyingguan.glb & public/images/3d/yuanyingguan-*.webp, or --out-dir):
  - yuanyingguan.glb (uncompressed core glTF 2.0, metric Y-up, <= 5.5 MB)
  - yuanyingguan-hero.webp    (2940x1912, golden autumn afternoon 3/4 view)
  - yuanyingguan-front.webp   (1920x1200, #F2EFE9 studio ortho - South elevation)
  - yuanyingguan-side.webp    (1920x1200, #F2EFE9 studio ortho - West elevation)
  - yuanyingguan-oblique.webp (1920x1200, #F2EFE9 studio oblique overview)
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
    parser = argparse.ArgumentParser(description="Build Yuanyingguan 3D scene")
    parser.add_argument("--out-dir", type=str, default=None, help="Custom output directory")
    parser.add_argument("--glb-only", action="store_true", help="Export GLB without rendering views")
    parser.add_argument("--samples", type=int, default=40, help="Cycles hero render samples")
    return parser.parse_args(argv)


ARGS = parse_args()
if ARGS.out_dir:
    OUT_DIR = Path(ARGS.out_dir).resolve()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    GLB_PATH = OUT_DIR / "yuanyingguan.glb"
    RENDERS_DIR = OUT_DIR / "renders"
    RENDERS_DIR.mkdir(parents=True, exist_ok=True)
else:
    GLB_PATH = ROOT / "public" / "models" / "yuanyingguan.glb"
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
            "Stone_Ashlar_Pale", (0.72, 0.68, 0.62), roughness=0.58, noise_scale=3.2, noise_strength=0.16
        ),
        "stone_rustic": make_pbr_mat(
            "Stone_Terrace_Retaining", (0.60, 0.58, 0.53), roughness=0.66, noise_scale=3.4, noise_strength=0.18
        ),
        "brick_gray": make_pbr_mat(
            "Brick_Garden_Wall", (0.45, 0.44, 0.41), roughness=0.78, noise_scale=4.5, noise_strength=0.16
        ),
        "paving_light": make_pbr_mat(
            "Paving_Limestone", (0.62, 0.60, 0.54), roughness=0.68, noise_scale=2.4, noise_strength=0.15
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
            "Timber_Mullion_Dark", (0.21, 0.08, 0.06), roughness=0.52, noise_scale=4.0, noise_strength=0.14
        ),
        "glass_dark": make_pbr_mat(
            "Window_Glass_Dark", (0.09, 0.12, 0.14), roughness=0.12, specular=0.88, coat_weight=0.55
        ),
        "rock_taihu": make_pbr_mat(
            "Rock_Taihu", (0.33, 0.31, 0.29), roughness=0.82, noise_scale=3.0, noise_strength=0.22
        ),
        "grass": make_pbr_mat(
            "Grass_Ground", (0.15, 0.22, 0.09), roughness=0.88, noise_scale=2.0, noise_strength=0.20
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
# 3. Architectural Ornament, Balustrades & Chinese Glazed Roof Helpers
# ---------------------------------------------------------------------------
def add_local_box(mg, origin, u_vec, w_vec, v_vec, lu, lw, lv, su, sw, sv, mk):
    cx = origin[0] + u_vec[0] * lu + w_vec[0] * lw + v_vec[0] * lv
    cy = origin[1] + u_vec[1] * lu + w_vec[1] * lw + v_vec[1] * lv
    cz = origin[2] + u_vec[2] * lu + w_vec[2] * lw + v_vec[2] * lv
    ang = math.atan2(u_vec[1], u_vec[0])
    mg.add_box(cx, cy, cz, su, sw, sv, mk, rot_z=ang)


def add_baroque_arched_opening(mg, face_center, u_vec, w_vec, z_sill, w, h, is_portal=False):
    """Baroque arched window or grand portal; all planes lie strictly outside solid wall face."""
    v_up = (0.0, 0.0, 1.0)
    # 1. Dark reflective glass + timber mullions/door rails
    add_local_box(mg, face_center, u_vec, w_vec, v_up, 0.0, 0.03, z_sill + h * 0.5, w * 0.74, 0.06, h * 0.90, "glass_dark")
    cols = (-0.20, 0.0, 0.20) if not is_portal else (-0.24, 0.0, 0.24)
    for ku in cols:
        add_local_box(mg, face_center, u_vec, w_vec, v_up, ku * w, 0.07, z_sill + h * 0.5, 0.07, 0.05, h * 0.88, "timber_dark")
    for kz in (0.22, 0.48, 0.74):
        add_local_box(mg, face_center, u_vec, w_vec, v_up, 0.0, 0.07, z_sill + h * kz, w * 0.72, 0.05, 0.065, "timber_dark")

    # 2. Carved white-marble jamb pilasters & sill
    for sgn in (-1, 1):
        add_local_box(mg, face_center, u_vec, w_vec, v_up, sgn * w * 0.44, 0.12, z_sill + h * 0.46, 0.26, 0.22, h * 0.96, "marble_white")
        # Hanging carved floral festoon beside jambs (verified in White 1922!)
        add_local_box(mg, face_center, u_vec, w_vec, v_up, sgn * w * 0.62, 0.11, z_sill + h * 0.56, 0.18, 0.14, h * 0.62, "marble_carved")
    if not is_portal:
        add_local_box(mg, face_center, u_vec, w_vec, v_up, 0.0, 0.16, z_sill - 0.07, w * 1.12, 0.28, 0.20, "marble_white")

    # 3. Semicircular scrolled marble arch + scalloped shell keystone
    arch_r = w * 0.45
    arch_z0 = z_sill + h * 0.82
    pts = []
    for i in range(9):
        ang = math.pi * i / 8.0
        uu = math.cos(ang) * arch_r
        zz = math.sin(ang) * (arch_r * 0.58)
        pts.append((face_center[0] + u_vec[0] * uu + w_vec[0] * 0.15, face_center[1] + u_vec[1] * uu + w_vec[1] * 0.15, arch_z0 + zz))
    mg.add_tube(pts, 0.13, 6, "marble_white")
    add_local_box(mg, face_center, u_vec, w_vec, v_up, 0.0, 0.18, arch_z0 + arch_r * 0.62, 0.34, 0.20, 0.46, "marble_carved")
    add_local_box(mg, face_center, u_vec, w_vec, v_up, 0.0, 0.16, arch_z0 + arch_r * 0.98, w * 0.62, 0.20, 0.30, "marble_carved")


def add_balustrade_line(mg, p0, p1, z_base, h=0.92, step=1.40, with_urns=False):
    v0, v1 = Vector((p0[0], p0[1], 0.0)), Vector((p1[0], p1[1], 0.0))
    d = v1 - v0
    length = d.length
    if length < 0.25:
        return
    u = d.normalized()
    ang = math.atan2(u.y, u.x)
    mid = (v0 + v1) * 0.5
    mg.add_box(mid.x, mid.y, z_base + 0.10, length, 0.26, 0.20, "marble_carved", rot_z=ang)
    mg.add_box(mid.x, mid.y, z_base + h - 0.08, length + 0.08, 0.28, 0.16, "marble_white", rot_z=ang)
    n_panels = max(1, int(round(length / step)))
    for i in range(n_panels + 1):
        p = v0.lerp(v1, i / n_panels)
        mg.add_box(p.x, p.y, z_base + h * 0.5, 0.26, 0.26, h, "marble_white", rot_z=ang)
        if with_urns and i % 2 == 0:
            mg.add_cyl(p.x, p.y, z_base + h + 0.18, 0.14, 0.20, 0.28, 6, "marble_carved")
            mg.add_ico(p.x, p.y, z_base + h + 0.36, 0.13, 0.13, 0.15, "marble_white", subdiv=1)
        else:
            mg.add_ico(p.x, p.y, z_base + h + 0.11, 0.12, 0.12, 0.12, "marble_carved", subdiv=1)
        if i < n_panels:
            for kb in (0.28, 0.50, 0.72):
                pb = v0.lerp(v1, (i + kb) / n_panels)
                mg.add_cyl(pb.x, pb.y, z_base + h * 0.48, 0.068, 0.085, h - 0.28, 6, "marble_carved")


def add_curved_pyramidal_roof(mg, cx, cy, z0, sx, sy, ridge_h, over=0.70, short_ridge_x=1.4, rib_step=0.62, finial=True):
    """Curved 4-slope Chinese glazed roof (四坡攒尖 / 小短脊) with concave Jvzhe slope & gold trim."""
    hx, hy = sx * 0.5 + over, sy * 0.5 + over
    rx = min(short_ridge_x * 0.5, hx * 0.45)

    def prof_pt(p_bot, p_top, t):
        xy = p_bot.lerp(p_top, t)
        z_chord = p_bot.z + (p_top.z - p_bot.z) * t
        sag = -0.34 * math.sin(math.pi * t)
        if t < 0.08:
            sag += 0.10 * (1.0 - t / 0.08)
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

    mg.add_box(cx, cy, z0 - 0.08, sx + over * 1.96, sy + over * 1.96, 0.18, "glaze_yellow")
    # Tile ribs along all 4 slopes
    n_ribs = max(4, int((2.0 * hx) / rib_step))
    for i in range(n_ribs + 1):
        px = (cx - hx + 0.18) + (2.0 * hx - 0.36) * i / n_ribs
        t_edge = max(0.0, min(1.0, (abs(px - cx) - rx) / max(0.01, hx - rx)))
        for sgn in (-1, 1):
            p0 = Vector((px, cy + sgn * hy, z0 + 0.05))
            p1 = Vector((max(cx - rx, min(cx + rx, px)), cy + sgn * (t_edge * hy * 0.10), z0 + ridge_h * (1.0 - t_edge) + 0.05))
            pm = prof_pt(p0, p1, 0.5)
            mg.add_tube([p0, pm, p1], 0.05, 5, "glaze_peacock")

    # Hip ridges + top ridge / sculpted urn crown
    for s_i in range(4):
        pts_hip = [prof_pt(corner_bot[s_i], corner_top[s_i], t) + Vector((0, 0, 0.08)) for t in (0.0, 0.35, 0.72, 1.0)]
        mg.add_tube(pts_hip, 0.085, 5, "glaze_yellow")
    mg.add_box(cx, cy, z0 + ridge_h + 0.14, rx * 2.0 + 0.32, 0.28, 0.28, "glaze_yellow")
    if finial:
        # Ornate sculpted crown vase finial (Plate 14 signature!)
        mg.add_box(cx, cy, z0 + ridge_h + 0.48, 0.75, 0.52, 0.42, "glaze_yellow")
        mg.add_cyl(cx, cy, z0 + ridge_h + 1.05, 0.34, 0.52, 0.78, 8, "glaze_yellow")
        mg.add_ico(cx, cy, z0 + ridge_h + 1.62, 0.40, 0.30, 0.46, "glaze_yellow", subdiv=1)


# ---------------------------------------------------------------------------
# 4. Concave U-Shaped Yuanyingguan Palace (三联钟楼式正立面 + 葡萄纹巨柱 + 太阳花大山花)
# ---------------------------------------------------------------------------
def build_grapevine_column(mg, cx, cy, z_base, col_h=4.95):
    """Colossal white-marble freestanding column carved with spiral hanging grapevine clusters."""
    # Stepped square marble pedestal plinth (Plate 14 & Ohlmer 1873)
    mg.add_box(cx, cy, z_base + 0.14, 1.38, 1.38, 0.28, "marble_white")
    mg.add_box(cx, cy, z_base + 0.68, 1.12, 1.12, 0.80, "marble_carved")
    mg.add_box(cx, cy, z_base + 1.14, 1.26, 1.26, 0.16, "marble_white")
    z0 = z_base + 1.22
    # Crouching guardian stone lion right in front of pedestal (Plate 14!)
    mg.add_box(cx, cy - 0.92, z_base + 0.22, 0.62, 0.82, 0.44, "marble_carved")
    mg.add_ico(cx, cy - 0.90, z_base + 0.62, 0.26, 0.34, 0.32, "marble_white", subdiv=1)
    mg.add_ico(cx, cy - 1.02, z_base + 0.92, 0.20, 0.22, 0.22, "marble_carved", subdiv=1)

    # Column shaft
    mg.add_cyl(cx, cy, z0 + col_h * 0.5, 0.40, 0.35, col_h, 14, "marble_white")
    # Carved spiraling grapevine relief bands & grape-cluster beads (signature of Yuanyingguan!)
    n_rings = 7
    for k in range(n_rings):
        zf = z0 + 0.45 + (col_h - 1.05) * k / (n_rings - 1)
        r_shaft = 0.40 - 0.05 * (k / (n_rings - 1))
        mg.add_cyl(cx, cy, zf, r_shaft + 0.07, r_shaft + 0.05, 0.18, 12, "marble_carved")
        for m in range(6):
            ang = 2.0 * math.pi * m / 6.0 + k * 0.45
            gx = cx + (r_shaft + 0.06) * math.cos(ang)
            gy = cy + (r_shaft + 0.06) * math.sin(ang)
            mg.add_ico(gx, gy, zf - 0.10, 0.085, 0.085, 0.11, "marble_carved", subdiv=1)

    # Stepped Corinthian capital & projecting classical entablature block (Ohlmer 1873 & White 1922)
    z_cap = z0 + col_h
    mg.add_cyl(cx, cy, z_cap + 0.22, 0.38, 0.56, 0.46, 12, "marble_carved")
    mg.add_box(cx, cy, z_cap + 0.56, 1.32, 1.32, 0.24, "marble_white")
    mg.add_box(cx, cy, z_cap + 0.80, 1.50, 1.50, 0.24, "marble_white")


def build_sunburst_pediment(mg, z_entab, y_face=-0.85):
    """Soaring Baroque scrolled pediment with circular sunburst/flower medallion (Ohlmer 1873!)."""
    # Solid stone tympanum backing up behind the circular medallion arch so zero dark gap appears
    mg.add_box(0.0, y_face + 0.16, z_entab + 1.45, 4.30, 0.56, 2.90, "marble_white")
    mg.add_cyl(0.0, y_face + 0.16, z_entab + 2.75, 1.82, 1.82, 0.52, 16, "marble_white", rot_x=math.pi / 2)
    mg.add_box(0.0, y_face - 0.12, z_entab + 1.05, 1.85, 0.26, 1.65, "marble_carved")
    # Flanking volute piers & sweeping Baroque S-scroll buttresses
    for sx in (-1, 1):
        mg.add_box(sx * 1.48, y_face - 0.12, z_entab + 1.45, 0.55, 0.34, 2.40, "marble_white")
        # S-scroll wing extending down toward column entablatures
        pts_s = [
            (sx * 3.15, y_face - 0.14, z_entab + 0.15),
            (sx * 2.55, y_face - 0.14, z_entab + 0.42),
            (sx * 2.05, y_face - 0.14, z_entab + 1.25),
            (sx * 1.65, y_face - 0.14, z_entab + 2.10),
        ]
        mg.add_tube(pts_s, 0.20, 6, "marble_carved")
        mg.add_cyl(sx * 3.05, y_face - 0.14, z_entab + 0.26, 0.26, 0.26, 0.30, 8, "marble_white", rot_x=math.pi / 2)

    # Semicircular arched Baroque hood enclosing large circular sunburst rosette medallion (Ohlmer 1873!)
    z_med = z_entab + 2.75
    r_arch = 1.85
    pts_hood = []
    for i in range(11):
        ang = math.pi * i / 10.0
        pts_hood.append((math.cos(ang) * r_arch, y_face - 0.15, z_med + math.sin(ang) * r_arch))
    mg.add_tube(pts_hood, 0.24, 7, "marble_white")
    # Carved circular sunburst medallion + outer petal ring
    mg.add_cyl(0.0, y_face - 0.08, z_med, 1.22, 1.22, 0.34, 16, "marble_carved", rot_x=math.pi / 2)
    mg.add_cyl(0.0, y_face - 0.18, z_med, 0.78, 0.78, 0.22, 12, "marble_white", rot_x=math.pi / 2)
    mg.add_ico(0.0, y_face - 0.24, z_med, 0.30, 0.18, 0.30, "marble_carved", subdiv=1)
    # Crest shell finial at peak of sunburst arch
    mg.add_box(0.0, y_face - 0.18, z_med + r_arch + 0.28, 0.78, 0.30, 0.56, "marble_carved")
    mg.add_ico(0.0, y_face - 0.18, z_med + r_arch + 0.68, 0.32, 0.20, 0.32, "marble_white", subdiv=1)


def build_palace(mats):
    mg = MeshGroup("Yuanyingguan_Palace", mats)
    zt = 2.40  # Top of elevated high terrace!

    # === 1. CENTRAL RECESSED 3-BAY BLOCK (X = -6.8..6.8, Y = -0.5..10.5) ===
    mg.add_box(0.0, 5.0, zt + 0.30, 14.2, 11.4, 0.60, "marble_white")     # palace stylobate plinth
    mg.add_box(0.0, 5.0, zt + 3.60, 13.6, 11.0, 6.20, "stone_wall")       # pale stone ashlar body
    mg.add_box(0.0, 5.0, zt + 6.72, 14.1, 11.5, 0.34, "marble_white")     # upper classical cornice

    # Shallow central entry stone steps in front of the portal (Plate 14!)
    for i, w_step in enumerate((3.4, 3.0)):
        mg.add_box(0.0, -0.75 - (1 - i) * 0.35, zt + 0.15 + i * 0.22, w_step, 0.65, 0.24, "marble_white")

    # Central 3 arched Baroque bays on South (Y = -0.5): portal + 2 flanking windows
    add_baroque_arched_opening(mg, (0.0, -0.50, 0.0), (1.0, 0.0, 0.0), (0.0, -1.0, 0.0), zt + 0.60, 2.25, 4.95, is_portal=True)
    for sx in (-1, 1):
        add_baroque_arched_opening(mg, (sx * 4.80, -0.50, 0.0), (1.0, 0.0, 0.0), (0.0, -1.0, 0.0), zt + 1.05, 1.75, 4.10, is_portal=False)
        # Corner pilasters on central block
        mg.add_box(sx * 6.55, -0.55, zt + 3.70, 0.45, 0.28, 6.00, "marble_white")

    # Rear (North) 3 arched Baroque windows on Y = +10.5
    for bx in (-4.2, 0.0, 4.2):
        add_baroque_arched_opening(mg, (bx, 10.50, 0.0), (-1.0, 0.0, 0.0), (0.0, 1.0, 0.0), zt + 1.05, 1.75, 4.10, is_portal=False)
    for px in (-6.5, -2.1, 2.1, 6.5):
        mg.add_box(px, 10.54, zt + 3.70, 0.45, 0.26, 6.00, "marble_white")

    # Twin freestanding carved grapevine columns flanking central portal (Plate 14 & Ohlmer 1873!)
    for sx in (-1, 1):
        build_grapevine_column(mg, sx * 2.45, -1.25, zt, col_h=4.65)
        # Stone architrave tie beam connecting freestanding column back to central wall
        mg.add_box(sx * 2.45, -0.90, zt + 6.72, 1.45, 1.15, 0.42, "marble_white")

    # Soaring central sunburst/flower pediment (Z = zt + 6.85 .. zt + 12.2 m)
    build_sunburst_pediment(mg, zt + 6.85, y_face=-0.85)

    # Central double-eave curved Chinese glazed-tile roof (Plate 14!)
    # Lower skirt roof over central 3 bays behind the pediment (Y = -0.5..10.5)
    add_curved_pyramidal_roof(mg, 0.0, 5.2, zt + 6.88, 13.8, 11.2, ridge_h=2.35, over=0.72, short_ridge_x=7.0, finial=False)
    # Recessed clerestory lantern & towering upper double-eave roof (Z = zt + 8.8 .. zt + 15.8)
    mg.add_box(0.0, 5.4, zt + 9.25, 8.8, 7.6, 1.25, "stone_wall")
    mg.add_box(0.0, 5.4, zt + 9.90, 9.2, 8.0, 0.26, "marble_white")
    add_curved_pyramidal_roof(mg, 0.0, 5.4, zt + 10.0, 9.0, 7.8, ridge_h=4.10, over=0.80, short_ridge_x=1.5, finial=True)

    # === 2. FORWARD-PROJECTING EAST & WEST WING PAVILIONS (Concave U-Plan, Plate 14!) ===
    # Wings span X = +/-6.8 .. +/-13.2 (width 6.4m), Y = -6.0 .. +2.8 (projecting 5.5m south!)
    for sx in (-1, 1):
        wx_c = sx * 10.0
        wy_c = -1.60
        mg.add_box(wx_c, wy_c, zt + 0.30, 6.8, 9.2, 0.60, "marble_white")
        mg.add_box(wx_c, wy_c, zt + 3.60, 6.4, 8.8, 6.20, "stone_wall")
        mg.add_box(wx_c, wy_c, zt + 6.72, 6.9, 9.3, 0.34, "marble_white")

        # South front bay window (X = +/-10.0, Y = -6.0)
        add_baroque_arched_opening(mg, (wx_c, -6.00, 0.0), (1.0, 0.0, 0.0), (0.0, -1.0, 0.0), zt + 1.05, 1.85, 4.15, is_portal=False)
        # Inner courtyard-facing flank window (X = -/+6.8, Y = -3.3)
        add_baroque_arched_opening(
            mg,
            (sx * 6.80, -3.25, 0.0),
            (0.0, -float(sx), 0.0),
            (-float(sx), 0.0, 0.0),
            zt + 1.05,
            1.75,
            4.10,
            is_portal=False,
        )
        # Outer E/W flank windows (2 bays on X = +/-13.2)
        for py in (-3.6, 0.4):
            add_baroque_arched_opening(
                mg,
                (sx * 13.20, py, 0.0),
                (0.0, float(sx), 0.0),
                (float(sx), 0.0, 0.0),
                zt + 1.05,
                1.70,
                4.10,
                is_portal=False,
            )

        # Coupled marble corner pilasters + carved roof urns on each wing corner
        for dx_c in (-3.15, 3.15):
            for dy_c in (-4.35, 4.35):
                mg.add_box(wx_c + dx_c, wy_c + dy_c, zt + 3.70, 0.48, 0.48, 6.00, "marble_white")
                if dy_c < 0:
                    mg.add_cyl(wx_c + dx_c, wy_c + dy_c, zt + 7.25, 0.16, 0.24, 0.55, 8, "marble_carved")
                    mg.add_ico(wx_c + dx_c, wy_c + dy_c, zt + 7.62, 0.18, 0.18, 0.24, "marble_white", subdiv=1)

        # Flat parapet balustrade on wing roof + low glazed skirt roof behind turret
        add_balustrade_line(mg, (wx_c - 3.1, -5.9), (wx_c + 3.1, -5.9), zt + 6.89, h=0.82, step=1.25)
        add_balustrade_line(mg, (wx_c + sx * 3.1, -5.9), (wx_c + sx * 3.1, 2.7), zt + 6.89, h=0.82, step=1.40)
        add_curved_pyramidal_roof(mg, wx_c, wy_c + 1.2, zt + 6.88, 5.2, 5.6, ridge_h=1.15, over=0.20, short_ridge_x=1.0, rib_step=0.68, finial=False)

        # === TWIN SQUARE CLOCK-TOWER LANTERN ROOFLETS (左右钟楼式阁亭, Plate 14!) ===
        tx_c, ty_c = wx_c, wy_c + 0.5
        mg.add_box(tx_c, ty_c, zt + 8.35, 3.40, 3.40, 2.85, "stone_wall")
        mg.add_box(tx_c, ty_c, zt + 9.85, 3.70, 3.70, 0.26, "marble_white")
        # Circular carved medallion/oculus window on all 4 turret faces!
        for nx, ny in [(0, -1), (0, 1), (-1, 0), (1, 0)]:
            rot_z = 0.0 if ny != 0 else math.pi / 2.0
            mg.add_cyl(tx_c + nx * 1.72, ty_c + ny * 1.72, zt + 8.45, 0.85, 0.85, 0.20, 14, "marble_carved", rot_x=math.pi / 2, rot_z=rot_z)
            mg.add_cyl(tx_c + nx * 1.76, ty_c + ny * 1.76, zt + 8.45, 0.55, 0.55, 0.16, 12, "glass_dark", rot_x=math.pi / 2, rot_z=rot_z)
        add_curved_pyramidal_roof(mg, tx_c, ty_c, zt + 9.98, 3.55, 3.55, ridge_h=2.15, over=0.52, short_ridge_x=0.35, rib_step=0.52, finial=True)

    mg.finalize()


# ---------------------------------------------------------------------------
# 5. Elevated High Terrace, Twin Curved South Stairs & Full Landscape
# ---------------------------------------------------------------------------
def build_terrace_and_landscape(mats):
    env = MeshGroup("Terrace_Stairs_And_Garden", mats)
    zt = 2.40

    # 1. Dry lower Dashuifa-side garden plaza & lawn horizon (NO LAKE under Yuanyingguan!)
    env.add_box(0.0, -8.0, -0.25, 68.0, 58.0, 0.50, "paving_light")
    env.add_box(0.0, 34.0, -0.35, 110.0, 36.0, 0.40, "grass")
    env.add_box(-52.0, -4.0, -0.35, 38.0, 96.0, 0.40, "grass")
    env.add_box(52.0, -4.0, -0.35, 38.0, 96.0, 0.40, "grass")

    # Clipped lower plaza paving grid (strictly inside X = -28..28, Y = -34..20)
    for px in range(-26, 28, 4):
        env.add_box(float(px), -14.0, 0.01, 0.08, 38.0, 0.015, "paving_dark")
    for py in range(-32, 18, 4):
        env.add_box(0.0, float(py), 0.01, 56.0, 0.08, 0.015, "paving_dark")

    # 2. Elevated Broad High Terrace (Z = 0.0 .. 2.40 m, X = -21..21, Y = -18..17)
    env.add_box(0.0, -0.5, zt * 0.5, 42.0, 35.0, zt, "stone_rustic")
    # Shallow forward central terrace projection (X = -9.6..9.6, Y = -19.2..-17.5)
    env.add_box(0.0, -18.35, zt * 0.5, 19.2, 2.0, zt, "stone_rustic")
    env.add_box(0.0, -0.5, zt + 0.02, 41.6, 34.6, 0.08, "paving_light")
    env.add_box(0.0, -18.35, zt + 0.02, 18.8, 1.8, 0.08, "paving_light")

    # Molded white-marble terrace coping bands
    env.add_box(0.0, -0.5, zt - 0.06, 42.4, 35.4, 0.22, "marble_white")
    env.add_box(0.0, -18.35, zt - 0.06, 19.6, 2.2, 0.22, "marble_white")

    # Clipped limestone paving joints across upper terrace (strictly bounded inside X=-19..19, Y=-18.5..15)
    for px in range(-18, 19, 3):
        env.add_box(float(px), -1.8, zt + 0.068, 0.06, 32.0, 0.015, "paving_dark")
    for py in range(-17, 15, 3):
        env.add_box(0.0, float(py), zt + 0.068, 38.0, 0.06, 0.015, "paving_dark")

    # White-marble terrace balustrades with urn finials (Plate 14 foreground!)
    add_balustrade_line(env, (-9.4, -19.25), (9.4, -19.25), zt + 0.05, h=0.96, step=1.45, with_urns=True)
    for sx in (-1, 1):
        add_balustrade_line(env, (sx * 9.4, -19.25), (sx * 9.4, -17.95), zt + 0.05, h=0.96, step=1.20)
        add_balustrade_line(env, (sx * 9.4, -17.95), (sx * 16.5, -17.95), zt + 0.05, h=0.96, step=1.40, with_urns=True)
        add_balustrade_line(env, (sx * 20.8, -14.2), (sx * 20.8, 16.8), zt + 0.05, h=0.96, step=1.55, with_urns=True)
        add_balustrade_line(env, (sx * 20.8, 16.8), (0.0, 16.8), zt + 0.05, h=0.96, step=1.55)

    # 3. Symmetrical Sweeping Curved South Staircases descending E & W corners (Plate 14 bottom corners!)
    # From terrace (sx*16.5, -17.95, 2.40) curving out & down to (sx*21.8, -22.8, 0.0)
    n_stair = 12
    for sx in (-1, 1):
        p_s0 = Vector((sx * 16.2, -17.9))
        p_s1 = Vector((sx * 20.6, -18.5))
        p_s2 = Vector((sx * 21.8, -23.6))
        stair_w = 2.60
        for i in range(n_stair):
            t0 = i / n_stair
            t1 = (i + 1) / n_stair
            tm = 0.5 * (t0 + t1)
            q = (1 - tm) ** 2 * p_s0 + 2 * (1 - tm) * tm * p_s1 + tm ** 2 * p_s2
            qt = 2 * (1 - tm) * (p_s1 - p_s0) + 2 * tm * (p_s2 - p_s1)
            u = qt.normalized()
            ang = math.atan2(u.y, u.x)
            h_step = zt * (1.0 - t0)
            env.add_box(q.x, q.y, h_step * 0.5, 0.72, stair_w, h_step, "marble_white", rot_z=ang)
        # Solid curved stair ramp side stringers & urn piers
        for t in (0.0, 0.5, 1.0):
            q = (1 - t) ** 2 * p_s0 + 2 * (1 - t) * t * p_s1 + t ** 2 * p_s2
            qt = 2 * (1 - t) * (p_s1 - p_s0) + 2 * t * (p_s2 - p_s1)
            u = qt.normalized()
            perp = Vector((-u.y, u.x))
            z_at = zt * (1.0 - t)
            for s_side in (-1, 1):
                pp = q + perp * (s_side * (stair_w * 0.5 + 0.14))
                env.add_box(pp.x, pp.y, z_at + 0.45, 0.36, 0.36, 0.90, "marble_carved")
                env.add_cyl(pp.x, pp.y, z_at + 1.08, 0.14, 0.20, 0.34, 6, "marble_white")

    # 4. East & West Garden Walls + Taihu Rockeries & Wooded Framing Trees (Plate 14 left & right!)
    for sx in (-1, 1):
        env.add_box(sx * 29.0, -4.0, 1.50, 0.60, 48.0, 3.00, "brick_gray")
        env.add_box(sx * 29.0, -4.0, 3.08, 0.85, 48.4, 0.24, "marble_white")

    rng = random.Random(1760)
    # Foreground Taihu garden rockeries tucked outside the sweeping curved stairs
    for sx in (-1, 1):
        for rx, ry, rs in [(sx * 16.5, -22.2, 1.4), (sx * 18.8, -24.5, 1.2), (sx * 23.8, -19.5, 1.5)]:
            env.add_ico(rx, ry, 0.62 * rs, 1.35 * rs, 1.05 * rs, 0.88 * rs, "rock_taihu", subdiv=1)

    # Courtyard cypresses & framing deciduous garden trees (matching Plate 14 flanks!)
    for sx in (-1, 1):
        for cx, cy, h in [(sx * 15.8, -13.0, 4.4), (sx * 17.6, -7.0, 4.8), (sx * 17.4, 1.0, 5.0), (sx * 15.5, 9.0, 4.8)]:
            env.add_cyl(cx, cy, zt + 0.45, 0.16, 0.11, 0.90, 6, "bark")
            env.add_cyl(cx, cy, zt + 0.8 + h * 0.45, 0.92, 0.10, h, 8, "pine")

    for tx, ty, sc, mk in [
        (-25.5, -14.5, 1.25, "autumn"), (-25.5, -3.5, 1.30, "willow"), (-25.5, 9.5, 1.25, "pine"),
        (25.5, -14.5, 1.25, "pine"), (25.5, -3.5, 1.30, "autumn"), (25.5, 9.5, 1.25, "willow"),
        (-16.0, 22.5, 1.30, "pine"), (16.0, 22.5, 1.30, "autumn"), (0.0, 24.5, 1.35, "pine"),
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
    bd.add_box(0.0, 5.0, -0.60, 520.0, 480.0, 0.24, "grass")
    rng = random.Random(1760)
    for k in range(44):
        bx = -68.0 + k * 3.1 + rng.uniform(-0.7, 0.7)
        by = 32.0 + rng.uniform(0.0, 14.0)
        sc = rng.uniform(1.3, 2.0)
        mk = rng.choice(["pine", "pine", "willow", "autumn"])
        bd.add_cyl(bx, by, 2.4 * sc, 0.28 * sc, 0.16 * sc, 4.8 * sc, 6, "bark")
        bd.add_ico(bx, by, 5.2 * sc, 2.8 * sc, 2.8 * sc, 2.3 * sc, mk, subdiv=2)
    for sx in (-1, 1):
        for k in range(18):
            bx = sx * (34.0 + rng.uniform(0.0, 14.0))
            by = -24.0 + k * 3.2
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

    build_palace(mats)
    build_terrace_and_landscape(mats)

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

    # Elevated SW-S 3/4 view echoing Plate 14 so the high marble terrace, both twin curved south stairs,
    # concave U-shaped 3-peak palace, grapevine columns & soaring sunburst pediment sit cleanly in frame
    cam_hero = add_camera("Cam_Hero", (-9.5, -55.5, 14.8), (0.0, -7.0, 6.0), lens=30.0)
    scene.camera = cam_hero
    tmp_hero = RENDERS_DIR / "_tmp_hero.png"
    scene.render.filepath = str(tmp_hero)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_hero, RENDERS_DIR / "yuanyingguan-hero.webp", quality=90)

    bpy.data.objects.remove(backdrop, do_unlink=True)
    setup_studio_world()
    setup_cycles(samples=28)
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1200

    # 1) Front view (South elevation matching Plate 14)
    cam_front = add_camera("Cam_Front", (0.0, -85.0, 8.2), (0.0, 0.0, 7.8), ortho_scale=54.0)
    scene.camera = cam_front
    tmp_front = RENDERS_DIR / "_tmp_front.png"
    scene.render.filepath = str(tmp_front)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_front, RENDERS_DIR / "yuanyingguan-front.webp", quality=88, bg_hex=(242, 239, 233))

    # 2) Side view (West elevation)
    cam_side = add_camera("Cam_Side", (-85.0, -4.0, 8.2), (0.0, -4.0, 7.8), ortho_scale=56.0)
    scene.camera = cam_side
    tmp_side = RENDERS_DIR / "_tmp_side.png"
    scene.render.filepath = str(tmp_side)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_side, RENDERS_DIR / "yuanyingguan-side.webp", quality=88, bg_hex=(242, 239, 233))

    # 3) Oblique studio overview
    cam_obl = add_camera("Cam_Oblique", (-48.0, -48.0, 38.0), (0.0, -4.0, 5.2), ortho_scale=74.0)
    scene.camera = cam_obl
    tmp_obl = RENDERS_DIR / "_tmp_oblique.png"
    scene.render.filepath = str(tmp_obl)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_obl, RENDERS_DIR / "yuanyingguan-oblique.webp", quality=88, bg_hex=(242, 239, 233))

    print("[DONE] Yuanyingguan 3D assets rendered successfully!", flush=True)


if __name__ == "__main__":
    main()
