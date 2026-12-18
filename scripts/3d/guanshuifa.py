"""
Blender 5.3.1 Full-Environment Parametric Restoration Script
Scene: 长春园 · 观水法 (Guanshuifa / Throne of Viewing Water, Xiyang Lou)
Historical Basis:
  - 1786 Imperial Copperplate Engraving 《圆明园西洋楼二十景》 Plate 16 (观水法正面)
  - 1875-1877 Thomas Child photograph of the Baroque scalloped-eave side stone portal
    ("Side door of the guanshuifa in Yuanmingyuan")
Outputs (defaults to public/models/guanshuifa.glb & public/images/3d/guanshuifa-*.webp, or --out-dir):
  - guanshuifa.glb (uncompressed core glTF 2.0, metric Y-up, <= 5.5 MB)
  - guanshuifa-hero.webp    (2940x1912, golden autumn afternoon 3/4 view)
  - guanshuifa-front.webp   (1920x1200, #F2EFE9 studio ortho - Front elevation)
  - guanshuifa-side.webp    (1920x1200, #F2EFE9 studio ortho - West elevation)
  - guanshuifa-oblique.webp (1920x1200, #F2EFE9 studio oblique overview)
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
    parser = argparse.ArgumentParser(description="Build Guanshuifa 3D scene")
    parser.add_argument("--out-dir", type=str, default=None, help="Custom output directory")
    parser.add_argument("--glb-only", action="store_true", help="Export GLB without rendering views")
    parser.add_argument("--samples", type=int, default=40, help="Cycles hero render samples")
    return parser.parse_args(argv)


ARGS = parse_args()
if ARGS.out_dir:
    OUT_DIR = Path(ARGS.out_dir).resolve()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    GLB_PATH = OUT_DIR / "guanshuifa.glb"
    RENDERS_DIR = OUT_DIR / "renders"
    RENDERS_DIR.mkdir(parents=True, exist_ok=True)
else:
    GLB_PATH = ROOT / "public" / "models" / "guanshuifa.glb"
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
            "Stone_Ashlar_Base", (0.64, 0.61, 0.56), roughness=0.62, noise_scale=3.4, noise_strength=0.16
        ),
        "brick_gray": make_pbr_mat(
            "Brick_Garden_Wall", (0.44, 0.43, 0.40), roughness=0.78, noise_scale=4.5, noise_strength=0.16
        ),
        "paving_light": make_pbr_mat(
            "Paving_Limestone", (0.61, 0.59, 0.53), roughness=0.68, noise_scale=2.4, noise_strength=0.15
        ),
        "paving_dark": make_pbr_mat(
            "Paving_Joint_Dark", (0.37, 0.36, 0.33), roughness=0.74, noise_scale=3.8, noise_strength=0.14
        ),
        "gold_gilt": make_pbr_mat(
            "Imperial_Gold_Gilt", (0.72, 0.53, 0.14), roughness=0.28, metallic=0.82, specular=0.75
        ),
        "lacquer_red": make_pbr_mat(
            "Imperial_Crimson_Lacquer", (0.45, 0.08, 0.07), roughness=0.32, coat_weight=0.65
        ),
        "timber_dark": make_pbr_mat(
            "Timber_Door_Dark", (0.20, 0.08, 0.06), roughness=0.52, noise_scale=4.0, noise_strength=0.14
        ),
        "bronze": make_pbr_mat(
            "Incense_Bronze", (0.22, 0.16, 0.10), roughness=0.36, metallic=0.84, noise_scale=4.5, noise_strength=0.15
        ),
        "hedge": make_pbr_mat(
            "Hedge_Trimmed_Evergreen", (0.08, 0.18, 0.07), roughness=0.82, noise_scale=3.2, noise_strength=0.22
        ),
        "grass": make_pbr_mat(
            "Grass_Ground", (0.15, 0.22, 0.09), roughness=0.88, noise_scale=2.0, noise_strength=0.20
        ),
        "pine": make_pbr_mat(
            "Pine_Xianfa", (0.06, 0.15, 0.06), roughness=0.78, noise_scale=2.4, noise_strength=0.20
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
# 3. Curved 5-Panel Carved Military-Trophy Stone Screen (Plate 16)
# ---------------------------------------------------------------------------
def screen_arc_point(ang_deg, cy_center=-14.0, r_arc=17.6):
    """Concave arc opening forward toward -Y: center back at Y=+3.6, outer ends forward at Y~+1.5."""
    th = math.radians(ang_deg)
    return Vector((r_arc * math.cos(th), cy_center + r_arc * math.sin(th), 0.0))


def build_curved_screen(mats):
    mg = MeshGroup("Curved_5Panel_Marble_Screen", mats)

    # 5 panels spanning theta = 118 deg (West) down to 62 deg (East) so i=0..5 -> 6 pier stations
    ang_start, ang_end = 118.0, 62.0
    n_panels = 5
    pier_pts = [
        screen_arc_point(ang_start + (ang_end - ang_start) * i / n_panels)
        for i in range(n_panels + 1)
    ]

    for i in range(n_panels):
        p0, p1 = pier_pts[i], pier_pts[i + 1]
        d = p1 - p0
        seg_len = d.length
        u = d.normalized()
        ang = math.atan2(u.y, u.x)
        mid = (p0 + p1) * 0.5
        # Outward normal toward front (-Y)
        n_front = Vector((u.y, -u.x, 0.0))
        if n_front.y > 0:
            n_front = -n_front

        # Lower pedestal plinth (Z = 0..1.35), main screen wall (Z = 1.35..5.65), cornice (Z = 5.65..6.05)
        mg.add_box(mid.x, mid.y, 0.68, seg_len + 0.12, 0.85, 1.36, "stone_wall", rot_z=ang)
        mg.add_box(mid.x, mid.y, 3.50, seg_len + 0.06, 0.68, 4.30, "marble_white", rot_z=ang)
        mg.add_box(mid.x, mid.y, 5.86, seg_len + 0.24, 1.05, 0.36, "marble_white", rot_z=ang)

        # Recessed carved military-trophy relief panel on BOTH front & back faces (Plate 16!)
        for sgn in (-1, 1):
            nf = n_front * float(sgn)
            # Outer molded border frame
            c_frame = mid + nf * 0.38
            mg.add_box(c_frame.x, c_frame.y, 3.50, seg_len * 0.72, 0.12, 3.55, "marble_carved", rot_z=ang)
            c_in = mid + nf * 0.43
            mg.add_box(c_in.x, c_in.y, 3.50, seg_len * 0.60, 0.08, 3.20, "marble_white", rot_z=ang)
            # Sculpted European military trophies: crossed banner lances, oval shield/cuirass, ribbon festoon
            c_rel = mid + nf * 0.48
            mg.add_box(c_rel.x, c_rel.y, 3.55, 0.22, 0.14, 2.35, "marble_carved", rot_z=ang, rot_x=0.45)
            mg.add_box(c_rel.x, c_rel.y, 3.55, 0.22, 0.14, 2.35, "marble_carved", rot_z=ang, rot_x=-0.45)
            mg.add_ico(c_rel.x, c_rel.y, 3.65, 0.52, 0.16, 0.68, "marble_carved", subdiv=1)
            # Upper festoon medallion & lower trophy base
            mg.add_cyl(c_rel.x, c_rel.y, 4.65, 0.36, 0.36, 0.16, 10, "marble_carved", rot_x=math.pi / 2, rot_z=ang)
            mg.add_box(c_rel.x, c_rel.y, 2.25, seg_len * 0.46, 0.16, 0.38, "marble_carved", rot_z=ang)

        # Undulating Baroque scroll garland cresting atop cornice between piers (Plate 16!)
        g_left = p0 + Vector((0, 0, 6.22))
        g_right = p1 + Vector((0, 0, 6.22))
        g_mid = (p0 + p1) * 0.5 + Vector((0, 0, 6.58 if i != 2 else 6.72))
        mg.add_tube([g_left, (g_left + g_mid) * 0.5, g_mid, (g_mid + g_right) * 0.5, g_right], 0.14, 6, "marble_carved")

    # 6 Carved Classical Piers + 6 Tall Urn Finials (Plate 16!)
    for idx, p in enumerate(pier_pts):
        ang_p = math.atan2(p.y + 14.0, p.x) - math.pi / 2.0
        mg.add_box(p.x, p.y, 3.00, 0.92, 0.96, 6.00, "marble_white", rot_z=ang_p)
        mg.add_box(p.x, p.y, 5.95, 1.10, 1.14, 0.42, "marble_carved", rot_z=ang_p)
        mg.add_box(p.x, p.y, 0.45, 1.12, 1.16, 0.90, "marble_carved", rot_z=ang_p)
        # Tall Baroque urn finial atop every pier
        mg.add_box(p.x, p.y, 6.38, 0.56, 0.56, 0.44, "marble_carved", rot_z=ang_p)
        mg.add_cyl(p.x, p.y, 6.86, 0.20, 0.30, 0.54, 8, "marble_white")
        mg.add_ico(p.x, p.y, 7.24, 0.20, 0.20, 0.26, "marble_carved", subdiv=1)

    mg.finalize()


# ---------------------------------------------------------------------------
# 4. Imperial Viewing Dais, 5-Step Semicircular Stair & Open Throne + Canopy
# ---------------------------------------------------------------------------
def build_dais_and_open_throne(mats):
    mg = MeshGroup("Imperial_Dais_And_Open_Throne", mats)

    # Raised marble dais terrace in front of curved screen (Z = 0.0 .. 1.05 m)
    mg.add_box(0.0, 0.4, 0.52, 14.2, 5.6, 1.04, "marble_white")
    mg.add_box(0.0, 0.4, 1.02, 14.5, 5.9, 0.14, "marble_carved")

    # Sweeping 5-step semicircular marble stairs projecting forward at center (Plate 16!)
    n_steps = 5
    for i in range(n_steps):
        r_step = 4.4 - i * 0.42
        h_step = 0.21 * (i + 1)
        mg.add_cyl(0.0, -2.2, h_step * 0.5, r_step, r_step, h_step, 20, "marble_white")

    # Flanking carved Baroque marble balustrade wings + twin front lion pedestals (Plate 16!)
    for sx in (-1, 1):
        # Curved wing balustrade flanking the semicircular stair
        for j in range(4):
            bx = sx * (3.8 + j * 1.15)
            by = -2.35 + j * 0.28
            mg.add_box(bx, by, 1.48, 1.05, 0.28, 0.86, "marble_carved")
            mg.add_box(bx, by, 1.94, 1.12, 0.34, 0.14, "marble_white")
        # Front-corner square carved pedestals crowned with gilded bronze lions / incense urns!
        lx, ly = sx * 6.85, -2.45
        mg.add_box(lx, ly, 0.78, 1.65, 1.65, 1.56, "marble_white")
        mg.add_box(lx, ly, 1.62, 1.82, 1.82, 0.20, "marble_carved")
        mg.add_box(lx, ly, 1.95, 0.82, 1.05, 0.48, "bronze")
        mg.add_ico(lx, ly - 0.28, 2.38, 0.32, 0.38, 0.36, "bronze", subdiv=1)

    # OPEN Carved Gilded Imperial Throne & Filigree Canopy (NO YELLOW CHINESE GAZEBO / NO WALLS!)
    tz = 1.05
    # Low carved throne platform & footrest
    mg.add_box(0.0, 0.2, tz + 0.12, 3.20, 2.40, 0.24, "marble_carved")
    mg.add_box(0.0, -0.55, tz + 0.28, 1.25, 0.65, 0.12, "gold_gilt")
    # Imperial carved throne chair (seat, armrests, tall Baroque-Chinese screen back)
    mg.add_box(0.0, 0.25, tz + 0.56, 1.55, 0.95, 0.52, "gold_gilt")
    mg.add_box(0.0, 0.22, tz + 0.84, 1.38, 0.78, 0.10, "lacquer_red")
    for sx in (-1, 1):
        mg.add_box(sx * 0.74, 0.25, tz + 1.05, 0.14, 0.88, 0.52, "gold_gilt")
    mg.add_box(0.0, 0.68, tz + 1.48, 1.82, 0.16, 1.45, "gold_gilt")
    mg.add_ico(0.0, 0.68, tz + 2.30, 0.42, 0.12, 0.28, "gold_gilt", subdiv=1)

    # Four slender gilt standards supporting an OPEN ornate scalloped Imperial Canopy (宝盖/华盖, Plate 16!)
    for sx in (-1, 1):
        for sy in (-1, 1):
            mg.add_cyl(sx * 1.18, 0.25 + sy * 0.92, tz + 1.95, 0.055, 0.045, 3.65, 8, "gold_gilt")
    # Scalloped crimson-and-gold canopy valance & cupola spire (strictly open, no walls or Chinese tiles!)
    z_can = tz + 3.72
    mg.add_cyl(0.0, 0.25, z_can, 1.65, 1.75, 0.36, 12, "lacquer_red")
    mg.add_cyl(0.0, 0.25, z_can - 0.18, 1.76, 1.78, 0.14, 12, "gold_gilt")
    mg.add_cyl(0.0, 0.25, z_can + 0.42, 1.62, 0.55, 0.52, 12, "gold_gilt")
    mg.add_cyl(0.0, 0.25, z_can + 0.85, 0.28, 0.12, 0.48, 8, "gold_gilt")
    mg.add_ico(0.0, 0.25, z_can + 1.18, 0.18, 0.18, 0.24, "gold_gilt", subdiv=1)

    mg.finalize()


# ---------------------------------------------------------------------------
# 5. Twin Flanking Pyramidal Obelisks + Twin Baroque Scalloped-Eave Gateways
# ---------------------------------------------------------------------------
def add_baroque_side_gateway(mg, cx, cy, rot_z):
    """Iconic Baroque scalloped-eave stone portal verified in Plate 16 AND Thomas Child 1875 photo!"""
    u = Vector((math.cos(rot_z), math.sin(rot_z), 0.0))
    n = Vector((u.y, -u.x, 0.0))
    if n.y > 0:
        n = -n

    def p_at(lu, ln, lz):
        v = Vector((cx, cy, 0.0)) + u * lu + n * ln
        return (v.x, v.y, lz)

    # 5-step wide entry marble stairs on front (-n) side
    for i in range(5):
        s_off = 0.85 + (4 - i) * 0.42
        h_s = 0.18 * (i + 1)
        p = p_at(0.0, s_off, h_s * 0.5)
        mg.add_box(p[0], p[1], p[2], 3.80, 0.50, h_s, "marble_white", rot_z=rot_z)

    # Twin carved piers with diamond-rosette relief panels (exact detail from Thomas Child photo!)
    for sx in (-1, 1):
        pp = p_at(sx * 1.48, 0.0, 2.25)
        mg.add_box(pp[0], pp[1], pp[2], 1.15, 1.05, 4.50, "marble_white", rot_z=rot_z)
        # Base & capital moldings
        pb = p_at(sx * 1.48, 0.0, 0.45)
        mg.add_box(pb[0], pb[1], pb[2], 1.32, 1.22, 0.50, "marble_carved", rot_z=rot_z)
        pc = p_at(sx * 1.48, 0.0, 4.25)
        mg.add_box(pc[0], pc[1], pc[2], 1.36, 1.24, 0.36, "marble_carved", rot_z=rot_z)
        # Front vertical diamond-rosette relief panel
        pr = p_at(sx * 1.48, 0.56, 2.35)
        mg.add_box(pr[0], pr[1], pr[2], 0.72, 0.14, 2.65, "marble_carved", rot_z=rot_z)
        for kz in (1.55, 2.35, 3.15):
            pd = p_at(sx * 1.48, 0.64, kz)
            mg.add_box(pd[0], pd[1], pd[2], 0.34, 0.10, 0.34, "marble_white", rot_z=rot_z, rot_x=0.78)

    # Recessed dark timber arched double doorway inside portal
    p_door = p_at(0.0, 0.0, 2.20)
    mg.add_box(p_door[0], p_door[1], p_door[2], 1.90, 0.42, 3.55, "timber_dark", rot_z=rot_z)

    # Semicircular Baroque stone arch + spandrel shells + undulating scalloped-lappet eave overhang!
    pts_arch = []
    for k in range(11):
        ang = math.pi * k / 10.0
        pa = p_at(math.cos(ang) * 1.05, 0.0, 3.35 + math.sin(ang) * 1.05)
        pts_arch.append(pa)
    mg.add_tube(pts_arch, 0.24, 8, "marble_white")
    # Spandrel wall backing + twin radial shell medallions above pier capitals
    p_spand = p_at(0.0, 0.0, 4.95)
    mg.add_box(p_spand[0], p_spand[1], p_spand[2], 4.25, 0.92, 1.35, "marble_white", rot_z=rot_z)
    for sx in (-1, 1):
        ps = p_at(sx * 1.48, 0.50, 4.75)
        mg.add_cyl(ps[0], ps[1], ps[2], 0.42, 0.42, 0.20, 10, "marble_carved", rot_x=math.pi / 2, rot_z=rot_z)

    # Undulating ogee Baroque cornice arch hood + scalloped crown shell crest (signature of Thomas Child photo!)
    pts_hood = []
    for k in range(13):
        t = -1.0 + 2.0 * k / 12.0
        lu = t * 2.35
        # Undulating ogee bell-curve rise in center
        lz = 5.45 + 0.85 * math.exp(-3.2 * (t ** 2))
        pts_hood.append(p_at(lu, 0.22, lz))
    mg.add_tube(pts_hood, 0.24, 7, "marble_carved")
    p_crest = p_at(0.0, 0.18, 6.62)
    mg.add_cyl(p_crest[0], p_crest[1], p_crest[2], 0.62, 0.62, 0.26, 12, "marble_white", rot_x=math.pi / 2, rot_z=rot_z)
    mg.add_ico(p_crest[0], p_crest[1], 7.12, 0.26, 0.20, 0.28, "marble_carved", subdiv=1)


def build_obelisks_and_gateways(mats):
    mg = MeshGroup("Obelisks_And_Side_Gateways", mats)

    # 1. Twin Flanking Tapering Pyramidal Marble Obelisks (slightly behind screen ends, Plate 16!)
    for sx in (-1, 1):
        ox, oy = sx * 12.4, 3.8
        mg.add_box(ox, oy, 0.65, 1.95, 1.95, 1.30, "marble_white")
        mg.add_box(ox, oy, 1.32, 2.15, 2.15, 0.24, "marble_carved")
        # Steeply tapering 4-sided carved pyramidal obelisk (Z = 1.44 .. 5.85 m)
        mg.add_cyl(ox, oy, 3.55, 1.15, 0.28, 4.30, 4, "marble_white", rot_z=math.pi / 4.0)
        mg.add_ico(ox, oy, 5.85, 0.22, 0.22, 0.26, "marble_carved", subdiv=1)
        # Potted clipped topiary shrubs flanking each obelisk
        mg.add_box(ox - sx * 1.65, oy - 0.85, 0.42, 0.85, 0.85, 0.84, "marble_carved")
        mg.add_ico(ox - sx * 1.65, oy - 0.85, 1.25, 0.55, 0.55, 0.55, "hedge", subdiv=1)

    # 2. Twin Iconic Baroque Scalloped-Eave Side Gateways (Plate 16 & Thomas Child 1875!)
    add_baroque_side_gateway(mg, -18.8, -2.0, math.radians(-18.0))
    add_baroque_side_gateway(mg, 18.8, -2.0, math.radians(18.0))

    mg.finalize()


# ---------------------------------------------------------------------------
# 6. Full-Environment Plaza, Semicircular Promenade, Hedges & Garden Wall
# ---------------------------------------------------------------------------
def add_xianfa_pine(mg, cx, cy):
    """6-tier umbrella-trimmed Xianfa Pine from Plate 16."""
    mg.add_cyl(cx, cy, 6.1, 0.24, 0.10, 12.2, 8, "bark")
    for tz, tr, th in [
        (3.4, 2.25, 1.35),
        (5.4, 1.55, 0.48),
        (6.9, 1.30, 0.42),
        (8.3, 1.08, 0.38),
        (9.6, 0.88, 0.34),
        (10.8, 0.68, 0.30),
        (12.2, 0.45, 0.62),
    ]:
        mg.add_ico(cx, cy, tz, tr, tr, th, "pine", subdiv=2)


def build_landscape(mats):
    env = MeshGroup("Plaza_Wall_And_Garden", mats)

    # 1. Limestone courtyard terrace + outer lawn (NO LAKE BEHIND GUANSHUIFA!)
    env.add_box(0.0, -3.5, -0.25, 68.0, 44.0, 0.50, "paving_light")
    env.add_box(0.0, 32.0, -0.40, 120.0, 34.0, 0.40, "grass")
    env.add_box(0.0, -38.0, -0.40, 120.0, 28.0, 0.40, "grass")
    env.add_box(-52.0, -3.5, -0.40, 36.0, 96.0, 0.40, "grass")
    env.add_box(52.0, -3.5, -0.40, 36.0, 96.0, 0.40, "grass")

    # Clipped plaza flagstone joints (strictly inside X = -28..28, Y = -22..14)
    for px in range(-26, 28, 4):
        env.add_box(float(px), -4.0, 0.012, 0.07, 36.0, 0.016, "paving_dark")
    for py in range(-20, 14, 4):
        env.add_box(0.0, float(py), 0.012, 54.0, 0.07, 0.016, "paving_dark")

    # Foreground Semicircular Stone-Flagged Promenade Arc & Central Axial Path (Plate 16!)
    env.add_box(0.0, -10.5, 0.025, 3.2, 16.0, 0.03, "paving_light")
    n_arc = 18
    for i in range(n_arc):
        t0 = i / n_arc
        t1 = (i + 1) / n_arc
        a0 = math.radians(-168.0 + 156.0 * t0)
        a1 = math.radians(-168.0 + 156.0 * t1)
        r_arc = 18.0
        p0 = Vector((r_arc * math.cos(a0), 4.2 + r_arc * 0.88 * math.sin(a0)))
        p1 = Vector((r_arc * math.cos(a1), 4.2 + r_arc * 0.88 * math.sin(a1)))
        mid = (p0 + p1) * 0.5
        d = p1 - p0
        ang = math.atan2(d.y, d.x)
        env.add_box(mid.x, mid.y, 0.026, d.length + 0.16, 2.35, 0.03, "paving_light", rot_z=ang)
        # Raised stone curb edging along promenade arc
        perp = Vector((-d.y, d.x)).normalized()
        for sgn in (-1, 1):
            ce = mid + perp * (sgn * 1.22)
            env.add_box(ce.x, ce.y, 0.045, d.length + 0.14, 0.18, 0.07, "paving_dark", rot_z=ang)

    # 2. Clipped Evergreen Hedge Walls flanking East & West Gateways (Plate 16!)
    for sx in (-1, 1):
        env.add_box(sx * 14.5, -0.5, 1.35, 4.8, 1.15, 2.70, "hedge", rot_z=sx * 0.18)
        env.add_box(sx * 24.5, -3.5, 1.35, 5.2, 1.15, 2.70, "hedge", rot_z=-sx * 0.15)

    # Continuous Grey-Brick & Marble Rear Garden Wall behind Screen (Plate 16, NO LAKE!)
    env.add_box(0.0, 7.6, 1.75, 58.0, 0.65, 3.50, "brick_gray")
    env.add_box(0.0, 7.6, 3.62, 58.4, 0.90, 0.26, "marble_white")
    for sx in (-1, 1):
        env.add_box(sx * 29.0, -5.0, 1.75, 0.65, 25.5, 3.50, "brick_gray")
        env.add_box(sx * 29.0, -5.0, 3.62, 0.90, 25.8, 0.26, "marble_white")

    # Twin foreground Xianfa pines framing outer edges of Plate 16 vista
    add_xianfa_pine(env, -22.5, -14.2)
    add_xianfa_pine(env, 22.5, -14.2)

    # Flowering shrubs around foreground outer borders & dense woodland behind rear wall
    rng = random.Random(1768)
    for sx in (-1, 1):
        for dx, dy in [(19.5, -14.5), (17.5, -15.5), (21.5, -12.0)]:
            env.add_ico(sx * dx, dy, 0.45, 0.65, 0.65, 0.48, "willow", subdiv=1)

    for tx, ty, sc, mk in [
        (-24.5, 11.0, 1.30, "autumn"), (-17.5, 12.2, 1.35, "pine"), (-10.5, 12.8, 1.30, "willow"),
        (-3.5, 13.0, 1.35, "pine"), (3.5, 13.0, 1.35, "autumn"), (10.5, 12.8, 1.30, "pine"),
        (17.5, 12.2, 1.35, "willow"), (24.5, 11.0, 1.30, "autumn"),
        (-26.5, 2.5, 1.25, "pine"), (26.5, 2.5, 1.25, "pine"),
    ]:
        th = 4.6 * sc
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
    rng = random.Random(1768)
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
            by = -20.0 + k * 3.0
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

    build_curved_screen(mats)
    build_dais_and_open_throne(mats)
    build_obelisks_and_gateways(mats)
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

    # Elevated slightly-off-center frontal 3/4 view echoing Plate 16 framing the concave 5-panel screen,
    # open throne & fringed canopy, semicircular 5-step dais, twin flanking pyramidal obelisks,
    # both Baroque scalloped-eave side gateways, semicircular foreground promenade & twin Xianfa pines
    cam_hero = add_camera("Cam_Hero", (-6.5, -54.0, 12.8), (0.0, -2.5, 3.6), lens=28.5)
    scene.camera = cam_hero
    tmp_hero = RENDERS_DIR / "_tmp_hero.png"
    scene.render.filepath = str(tmp_hero)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_hero, RENDERS_DIR / "guanshuifa-hero.webp", quality=90)

    bpy.data.objects.remove(backdrop, do_unlink=True)
    setup_studio_world()
    setup_cycles(samples=28)
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1200

    # 1) Front view (matching Plate 16 elevation)
    cam_front = add_camera("Cam_Front", (0.0, -82.0, 6.2), (0.0, 0.0, 5.8), ortho_scale=54.0)
    scene.camera = cam_front
    tmp_front = RENDERS_DIR / "_tmp_front.png"
    scene.render.filepath = str(tmp_front)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_front, RENDERS_DIR / "guanshuifa-front.webp", quality=88, bg_hex=(242, 239, 233))

    # 2) Side view (West elevation)
    cam_side = add_camera("Cam_Side", (-82.0, -2.0, 6.2), (0.0, -2.0, 5.8), ortho_scale=52.0)
    scene.camera = cam_side
    tmp_side = RENDERS_DIR / "_tmp_side.png"
    scene.render.filepath = str(tmp_side)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_side, RENDERS_DIR / "guanshuifa-side.webp", quality=88, bg_hex=(242, 239, 233))

    # 3) Oblique studio overview
    cam_obl = add_camera("Cam_Oblique", (-48.0, -48.0, 36.0), (0.0, -2.0, 3.8), ortho_scale=72.0)
    scene.camera = cam_obl
    tmp_obl = RENDERS_DIR / "_tmp_oblique.png"
    scene.render.filepath = str(tmp_obl)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_obl, RENDERS_DIR / "guanshuifa-oblique.webp", quality=88, bg_hex=(242, 239, 233))

    print("[DONE] Guanshuifa 3D assets rendered successfully!", flush=True)


if __name__ == "__main__":
    main()
