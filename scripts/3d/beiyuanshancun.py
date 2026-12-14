#!/usr/bin/env python3
"""
Blender 5.3.1 Full-Environment Parametric Restoration Script
Scene: 圆明园 · 北远山村 (Beiyuan Shancun, Yuanmingyuan)
Historical Basis:
  - 1744 Imperial Silk Album 《圆明园四十景图咏·北远山村》
  - National Library of China Yangshi Lei ground plans & Jiaqing archival repairs
  - 1882 Robert de Semallé (谢满禄) archival photographs of surviving northern timber village halls & 《钦定日下旧闻考》
  - Layout: Golden terraced paddy fields & irrigation canals with timber footbridges ->
    Rustic bamboo-fenced Kenong Xuan (课农轩) & Shuicun Tu (水村图) courtyard (RTL plaque 「村山远北」) ->
    Two-story 5-bay timber Daoliang Lou (稻凉楼, RTL plaque 「楼凉稻」) overlooking rice paddies ->
    East bank Zhiran Ju (织染局) white-plaster & grey-tile rural market cottages and stone pier.
Outputs (relative to --out-dir or script directory):
  - beiyuanshancun.glb (uncompressed core glTF 2.0, metric Y-up, <= 7 MB)
  - renders/beiyuanshancun-hero.webp    (2940x1912, golden autumn harvest afternoon)
  - renders/beiyuanshancun-front.webp   (1920x1200, #F2EFE9 studio ortho - South facade)
  - renders/beiyuanshancun-side.webp    (1920x1200, #F2EFE9 studio ortho - West side)
  - renders/beiyuanshancun-oblique.webp (1920x1200, #F2EFE9 studio oblique)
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
from mathutils import Matrix, Vector


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    parser = argparse.ArgumentParser(description="Build Beiyuan Shancun 3D scene")
    parser.add_argument("--out-dir", type=str, default=None, help="Output directory")
    return parser.parse_args(argv)


ARGS = parse_args()
OUT_DIR = Path(ARGS.out_dir).resolve() if ARGS.out_dir else Path(__file__).resolve().parent
OUT_DIR.mkdir(parents=True, exist_ok=True)
RENDERS_DIR = OUT_DIR / "renders"
TEX_DIR = OUT_DIR / "textures"
RENDERS_DIR.mkdir(parents=True, exist_ok=True)
TEX_DIR.mkdir(parents=True, exist_ok=True)
GLB_PATH = OUT_DIR / "beiyuanshancun.glb"
BLEND_PATH = OUT_DIR / "圆明园北远山村_全环境_v01.blend"

random.seed(174419)


def generate_plaque_texture(filename, chars_rtl):
    out_p = TEX_DIR / filename
    code = f"""
import os
from PIL import Image, ImageDraw, ImageFont

w, h = 900, 260
im = Image.new("RGB", (w, h), (38, 28, 20))
draw = ImageDraw.Draw(im)
draw.rectangle([4, 4, w - 5, h - 5], outline=(212, 168, 76), width=14)
draw.rectangle([24, 24, w - 25, h - 25], outline=(140, 108, 48), width=4)

font = None
for fp, idx in [
    ("/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc", 3),
    ("/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc", 2),
    ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 3),
]:
    if os.path.exists(fp):
        font = ImageFont.truetype(fp, 134, index=idx)
        break
if font is None:
    font = ImageFont.load_default()

chars = {chars_rtl!r}
pad_x = 120
span = w - 2 * pad_x
cy = h // 2 + 6
for i, ch in enumerate(chars):
    cx = pad_x + span * i / max(1, (len(chars) - 1))
    bb = draw.textbbox((0, 0), ch, font=font, stroke_width=2)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    draw.text((cx - tw / 2 - bb[0], cy - th / 2 - bb[1]), ch, font=font,
              fill=(242, 210, 128), stroke_width=2, stroke_fill=(220, 180, 92))

sc = w // 2
draw.rectangle([sc - 13, 30, sc + 13, 56], fill=(180, 36, 26))
im.save({str(out_p)!r})
"""
    subprocess.run(["python3", "-c", code], check=True)
    return out_p


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0


def make_mat(name, color, roughness=0.65, metallic=0.0, coat=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Coat Weight" in bsdf.inputs and coat > 0.0:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.14
    return mat


def make_plaque_mat(name, img_path):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = 0.42
    tex = nt.nodes.new("ShaderNodeTexImage")
    img = bpy.data.images.load(str(img_path))
    img.pack()
    tex.image = img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def build_materials(p_main, p_tower):
    return {
        "stone_gray": make_mat("StoneGray", (0.43, 0.42, 0.38), roughness=0.80),
        "earth_bund": make_mat("PaddyBundEarth", (0.28, 0.22, 0.14), roughness=0.90),
        "brick_court": make_mat("BrickCourt", (0.37, 0.35, 0.32), roughness=0.84),
        "earth_yard": make_mat("ThreshingYard", (0.48, 0.40, 0.28), roughness=0.88),
        "wall_plaster": make_mat("WhitewashWall", (0.78, 0.76, 0.72), roughness=0.82),
        "rustic_wood": make_mat("RusticCedarTimber", (0.28, 0.17, 0.10), roughness=0.64),
        "dark_wood": make_mat("DarkTimber", (0.16, 0.10, 0.06), roughness=0.58),
        "bamboo_fence": make_mat("BambooFence", (0.46, 0.38, 0.20), roughness=0.78),
        "roof_tile": make_mat("GreyRoofTile", (0.135, 0.145, 0.165), roughness=0.60),
        "roof_ridge": make_mat("GreyRidge", (0.22, 0.23, 0.25), roughness=0.56),
        "paddy_gold": make_mat("GoldenRicePaddy", (0.58, 0.44, 0.12), roughness=0.86),
        "paddy_warm": make_mat("RipeRiceWarm", (0.48, 0.36, 0.10), roughness=0.88),
        "canal_water": make_mat("CanalWater", (0.055, 0.17, 0.155), roughness=0.06, coat=0.80),
        "canal_bed": make_mat("CanalBed", (0.15, 0.15, 0.12), roughness=0.92),
        "grass_autumn": make_mat("GrassAutumn", (0.22, 0.28, 0.11), roughness=0.88),
        "earth_mound": make_mat("VillageMound", (0.24, 0.26, 0.12), roughness=0.90),
        "bark": make_mat("TreeBark", (0.20, 0.14, 0.095), roughness=0.88),
        "willow_foliage": make_mat("AutumnWillow", (0.30, 0.34, 0.12), roughness=0.76),
        "pine_foliage": make_mat("PineFoliage", (0.08, 0.21, 0.09), roughness=0.78),
        "maple_rust": make_mat("MapleRust", (0.58, 0.25, 0.10), roughness=0.74),
        "bamboo_leaf": make_mat("BambooGreen", (0.14, 0.30, 0.11), roughness=0.74),
        "distant_ground": make_mat("DistantGround", (0.22, 0.24, 0.11), roughness=0.92),
        "distant_hills": make_mat("DistantHills", (0.21, 0.24, 0.17), roughness=0.90),
        "plaque_main": make_plaque_mat("Plaque_Beiyuan", p_main),
        "plaque_tower": make_plaque_mat("Plaque_Daoliang", p_tower),
    }


class MeshGroup:
    def __init__(self, name, mats):
        self.name = name
        self.mats = mats
        self.mat_order = []
        self.mat_idx = {}
        self.bm = bmesh.new()

    def _mi(self, key):
        if key not in self.mat_idx:
            self.mat_idx[key] = len(self.mat_order)
            self.mat_order.append(key)
        return self.mat_idx[key]

    def add_box(self, center, size, mat_key, rot_z=0.0):
        m = (
            Matrix.Translation(Vector(center))
            @ Matrix.Rotation(rot_z, 4, "Z")
            @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
        )
        res = bmesh.ops.create_cube(self.bm, size=1.0, matrix=m)
        mi = self._mi(mat_key)
        verts = set(res["verts"])
        for f in self.bm.faces:
            if all(v in verts for v in f.verts):
                f.material_index = mi

    def add_prism_bar(self, p0, p1, w, h, mat_key):
        v0, v1 = Vector(p0), Vector(p1)
        d = v1 - v0
        length = d.length
        if length < 1e-4:
            return
        mid = (v0 + v1) * 0.5
        ang = math.atan2(d.y, d.x)
        pitch = math.asin(max(-1.0, min(1.0, d.z / length)))
        m = (
            Matrix.Translation(mid)
            @ Matrix.Rotation(ang, 4, "Z")
            @ Matrix.Rotation(-pitch, 4, "Y")
            @ Matrix.Diagonal((length, w, h, 1.0))
        )
        res = bmesh.ops.create_cube(self.bm, size=1.0, matrix=m)
        mi = self._mi(mat_key)
        verts = set(res["verts"])
        for f in self.bm.faces:
            if all(v in verts for v in f.verts):
                f.material_index = mi

    def add_cyl(self, center, r_bot, r_top, height, segs, mat_key, rot_z=0.0):
        m = Matrix.Translation(Vector(center)) @ Matrix.Rotation(rot_z, 4, "Z")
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
        mi = self._mi(mat_key)
        verts = set(res["verts"])
        for f in self.bm.faces:
            if all(v in verts for v in f.verts):
                f.material_index = mi

    def add_ico(self, center, radius, subdiv, mat_key, scale=(1.0, 1.0, 1.0)):
        m = Matrix.Translation(Vector(center)) @ Matrix.Diagonal((scale[0], scale[1], scale[2], 1.0))
        res = bmesh.ops.create_icosphere(self.bm, subdivisions=subdiv, radius=radius, matrix=m)
        mi = self._mi(mat_key)
        verts = set(res["verts"])
        for f in self.bm.faces:
            if all(v in verts for v in f.verts):
                f.material_index = mi

    def add_quad(self, p0, p1, p2, p3, mat_key):
        vs = [self.bm.verts.new(Vector(p)) for p in (p0, p1, p2, p3)]
        try:
            f = self.bm.faces.new(vs)
            f.material_index = self._mi(mat_key)
        except ValueError:
            pass

    def finalize(self):
        mesh = bpy.data.meshes.new(self.name)
        self.bm.normal_update()
        self.bm.to_mesh(mesh)
        self.bm.free()
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.collection.objects.link(obj)
        for key in self.mat_order:
            obj.data.materials.append(self.mats[key])
        return obj


def add_plaque_mesh(name, center, width, height, yaw, mat_key, mats):
    bm = bmesh.new()
    hw, hh = width * 0.5, height * 0.5
    v0 = bm.verts.new((-hw, 0.0, -hh))
    v1 = bm.verts.new((hw, 0.0, -hh))
    v2 = bm.verts.new((hw, 0.0, hh))
    v3 = bm.verts.new((-hw, 0.0, hh))
    face = bm.faces.new((v0, v1, v2, v3))
    uv_layer = bm.loops.layers.uv.new("UVMap")
    for loop, uv in zip(face.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
        loop[uv_layer].uv = uv
    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(center)
    obj.rotation_euler = (math.radians(-8.0), 0.0, yaw)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mats[mat_key])
    return obj


# ---------------------------------------------------------------------------
# 2. Architectural Modules (Yingshan / Xuanshan & 2-Story Timber Pavilion)
# ---------------------------------------------------------------------------
def add_yingshan_roof(g, cx, cy, z_eave, span_x, span_y, ridge_h, over=0.72, ribs=11):
    """Pitched flush-gable grey-tile roof (硬山/悬山灰瓦顶) typical of rural village halls."""
    hx, hy = span_x * 0.5 + over, span_y * 0.5 + over
    for side in (-1, 1):
        p0 = (cx - hx, cy + side * hy, z_eave)
        p1 = (cx + hx, cy + side * hy, z_eave)
        p2 = (cx + hx, cy, z_eave + ridge_h)
        p3 = (cx - hx, cy, z_eave + ridge_h)
        g.add_quad(*( (p0, p1, p2, p3) if side < 0 else (p1, p0, p3, p2) ), "roof_tile")
        for i in range(ribs):
            fx = -0.92 + 1.84 * i / max(1, ribs - 1)
            g.add_prism_bar((cx + fx * hx, cy + side * hy, z_eave + 0.04),
                            (cx + fx * hx, cy, z_eave + ridge_h + 0.04),
                            0.055, 0.055, "roof_ridge")
    g.add_prism_bar((cx - hx - 0.05, cy, z_eave + ridge_h + 0.06),
                    (cx + hx + 0.05, cy, z_eave + ridge_h + 0.06), 0.16, 0.18, "roof_ridge")
    # Flush whitewashed triangular gable walls right up to ridge pitch
    for sx in (-1, 1):
        xg = cx + sx * (span_x * 0.5)
        hy_w = span_y * 0.5
        p_s = (xg, cy - hy_w, z_eave)
        p_n = (xg, cy + hy_w, z_eave)
        p_t = (xg, cy, z_eave + ridge_h)
        g.add_quad(p_s, p_n, p_t, p_t, "wall_plaster")
        g.add_prism_bar((cx + sx * hx, cy - hy, z_eave + 0.04), (cx + sx * hx, cy, z_eave + ridge_h + 0.06),
                        0.12, 0.14, "roof_ridge")
        g.add_prism_bar((cx + sx * hx, cy + hy, z_eave + 0.04), (cx + sx * hx, cy, z_eave + ridge_h + 0.06),
                        0.12, 0.14, "roof_ridge")


def add_rustic_hall(g, cx, cy, z_floor, bays, bay_w, depth, h_col, yaw=0.0):
    total_w = bays * bay_w
    hx, hy = total_w * 0.5, depth * 0.5
    ux, uy = math.cos(yaw), math.sin(yaw)
    nx, ny = -uy, ux

    def wp(lx, ly, lz):
        return (cx + ux * lx + nx * ly, cy + uy * lx + ny * ly, lz)

    for ix in range(bays + 1):
        lx = -hx + ix * bay_w
        for sy in (-1, 1):
            g.add_cyl(wp(lx, sy * hy, z_floor + h_col * 0.5), 0.13, 0.12, h_col, 8, "rustic_wood")
    g.add_box(wp(0, hy - 0.15, z_floor + h_col * 0.5), (total_w - 0.15, 0.24, h_col), "wall_plaster", rot_z=yaw)
    for sx in (-1, 1):
        g.add_box(wp(sx * (hx - 0.15), 0, z_floor + h_col * 0.5), (0.24, depth - 0.15, h_col), "wall_plaster", rot_z=yaw)
    g.add_box(wp(0, -hy + 0.14, z_floor + h_col * 0.45), (total_w - 0.35, 0.12, h_col * 0.85), "dark_wood", rot_z=yaw)
    g.add_box(wp(0, -hy, z_floor + h_col - 0.12), (total_w + 0.2, 0.22, 0.24), "rustic_wood", rot_z=yaw)
    if abs(yaw) < 1e-4:
        add_yingshan_roof(g, cx, cy, z_floor + h_col, total_w, depth, ridge_h=2.05, over=0.72, ribs=11)
    else:
        # Rotated pitched roof for angled cottages
        over = 0.65
        rhx, rhy = total_w * 0.5 + over, depth * 0.5 + over
        z_eave = z_floor + h_col
        rh = 1.85
        for side in (-1, 1):
            p0 = wp(-rhx, side * rhy, z_eave)
            p1 = wp(rhx, side * rhy, z_eave)
            p2 = wp(rhx, 0, z_eave + rh)
            p3 = wp(-rhx, 0, z_eave + rh)
            g.add_quad(*( (p0, p1, p2, p3) if side < 0 else (p1, p0, p3, p2) ), "roof_tile")
        g.add_prism_bar(wp(-rhx, 0, z_eave + rh + 0.05), wp(rhx, 0, z_eave + rh + 0.05), 0.14, 0.16, "roof_ridge")


def add_daoliang_lou_two_story(g, mats, cx=4.5, cy=8.0):
    """稻凉楼: 5-bay two-story timber village belvedere overlooking golden rice terraces."""
    bays, bay_w, depth = 5, 3.0, 7.2
    total_w = bays * bay_w
    hx, hy = total_w * 0.5, depth * 0.5
    # Low stone terrace base
    g.add_box((cx, cy, 0.48), (total_w + 2.6, depth + 2.4, 0.38), "stone_gray")
    g.add_box((cx, cy, 0.69), (total_w + 2.0, depth + 1.8, 0.06), "brick_court")

    # Ground story (h=3.4m)
    z1, h1 = 0.72, 3.4
    for ix in range(bays + 1):
        px = cx - hx + ix * bay_w
        for sy in (-1, 1):
            g.add_cyl((px, cy + sy * hy, z1 + h1 * 0.5), 0.15, 0.14, h1, 8, "rustic_wood")
    g.add_box((cx, cy + hy - 0.15, z1 + h1 * 0.5), (total_w - 0.2, 0.24, h1), "wall_plaster")
    for sx in (-1, 1):
        g.add_box((cx + sx * (hx - 0.15), cy, z1 + h1 * 0.5), (0.24, depth - 0.2, h1), "wall_plaster")
    g.add_box((cx, cy - hy + 0.14, z1 + h1 * 0.45), (total_w - 0.4, 0.12, h1 * 0.86), "dark_wood")
    # Waist eave cornice skirt & wooden upper deck
    z2 = z1 + h1
    g.add_box((cx, cy, z2 + 0.10), (total_w + 1.4, depth + 1.4, 0.24), "rustic_wood")
    g.add_box((cx, cy - hy - 0.45, z2 + 0.62), (total_w + 1.2, 0.10, 0.78), "rustic_wood")
    # Waist eave slope around front/back
    for side in (-1, 1):
        g.add_quad(
            (cx - hx - 0.9, cy + side * (hy + 0.9), z2 - 0.05),
            (cx + hx + 0.9, cy + side * (hy + 0.9), z2 - 0.05),
            (cx + hx + 0.1, cy + side * hy, z2 + 0.30),
            (cx - hx - 0.1, cy + side * hy, z2 + 0.30),
            "roof_tile",
        )

    # Upper story viewing gallery (h=3.0m)
    h2 = 3.0
    for ix in range(bays + 1):
        px = cx - hx + ix * bay_w
        for sy in (-1, 1):
            g.add_cyl((px, cy + sy * hy, z2 + 0.22 + h2 * 0.5), 0.13, 0.12, h2, 8, "rustic_wood")
    g.add_box((cx, cy + hy - 0.15, z2 + 0.22 + h2 * 0.5), (total_w - 0.2, 0.22, h2), "wall_plaster")
    for sx in (-1, 1):
        g.add_box((cx + sx * (hx - 0.15), cy, z2 + 0.22 + h2 * 0.5), (0.22, depth - 0.2, h2), "wall_plaster")
    g.add_box((cx, cy - hy + 0.14, z2 + 0.22 + h2 * 0.45), (total_w - 0.4, 0.12, h2 * 0.85), "dark_wood")
    add_yingshan_roof(g, cx, cy, z2 + 0.22 + h2, total_w, depth, ridge_h=2.5, over=0.85, ribs=15)

    add_plaque_mesh("Plaque_Daoliang", (cx, cy - hy - 0.18, z2 + 0.22 + h2 - 0.28), 2.15, 0.62, 0.0, "plaque_tower", mats)


# ---------------------------------------------------------------------------
# 3. Paddy Terraces, Canals, Rustic Village & Landscape
# ---------------------------------------------------------------------------
def build_paddies_and_terrain(mats):
    g = MeshGroup("Beiyuan_Paddies_Canals", mats)

    # Bounded 94m x 94m base + winding canal
    g.add_box((0.0, 0.0, -0.58), (94.0, 94.0, 0.16), "canal_bed")
    g.add_box((0.0, 0.0, -0.18), (93.6, 93.6, 0.06), "canal_water")

    # Village northern & western higher meadow bank (x: -38..+15.5, y: -10..+34)
    g.add_box((-11.25, 12.0, -0.14), (53.5, 44.0, 0.88), "grass_autumn")
    # East bank for Zhiran Ju rural cottages across the canal (x: +22.5..+44.5, y: -26..+30)
    g.add_box((33.5, 2.0, -0.14), (22.0, 56.0, 0.88), "grass_autumn")
    # South bank framing rice paddies (y: -43..-34.2, clean separation)
    g.add_box((0.0, -38.6, -0.14), (88.0, 8.8, 0.88), "grass_autumn")

    # Terraced golden rice paddy fields in foreground (-34..-11, x=-37..+15) with crop furrow rows
    paddy_grid = [
        (-30.7, -17.0, 12.0, 10.5, "paddy_gold"),
        (-17.3, -17.0, 13.0, 10.5, "paddy_warm"),
        (-3.5, -17.0, 13.0, 10.5, "paddy_gold"),
        (9.3, -17.0, 11.0, 10.5, "paddy_warm"),
        (-30.7, -28.5, 12.0, 10.5, "paddy_warm"),
        (-17.3, -28.5, 13.0, 10.5, "paddy_gold"),
        (-3.5, -28.5, 13.0, 10.5, "paddy_warm"),
        (9.3, -28.5, 11.0, 10.5, "paddy_gold"),
    ]
    for px, py, pw, pd, pmat in paddy_grid:
        g.add_box((px, py, 0.06), (pw - 0.65, pd - 0.65, 0.20), pmat)
        row_mat = "paddy_warm" if pmat == "paddy_gold" else "paddy_gold"
        for ry in (-3.2, -1.6, 0.0, 1.6, 3.2):
            g.add_box((px, py + ry, 0.21), (pw - 1.2, 0.62, 0.14), row_mat)
    # Earthen bund dividers between paddies (clean non-overlapping grids at z=0.28)
    for by in (-11.6, -22.75, -33.9):
        g.add_box((-11.0, by, 0.14), (54.0, 0.72, 0.28), "earth_bund")
    for bx in (-37.2, -24.25, -10.5, 3.5, 15.2):
        g.add_box((bx, -22.75, 0.14), (0.72, 21.8, 0.28), "earth_bund")

    # Low rustic timber footbridge crossing eastern canal (x=15..22 at y=-12)
    g.add_box((18.5, -12.0, 0.44), (7.6, 2.8, 0.20), "rustic_wood")
    for sy in (-1.25, 1.25):
        g.add_box((18.5, -12.0 + sy, 0.86), (7.4, 0.10, 0.08), "rustic_wood")
        for px in (15.2, 17.4, 19.6, 21.8):
            g.add_box((px, -12.0 + sy, 0.74), (0.12, 0.12, 0.66), "rustic_wood")

    # Gentle northern village earth mounds
    for hx, hy, hz, rx, ry, rz, rot in [
        (-24.0, 32.0, -0.4, 14.0, 7.5, 4.2, 0.20),
        (6.0, 34.0, -0.4, 16.0, 8.0, 4.6, -0.15),
        (31.0, 29.0, -0.4, 11.0, 6.5, 3.8, 0.25),
    ]:
        m = (
            Matrix.Translation(Vector((hx, hy, hz)))
            @ Matrix.Rotation(rot, 4, "Z")
            @ Matrix.Diagonal((rx, ry, rz, 1.0))
        )
        res = bmesh.ops.create_icosphere(g.bm, subdivisions=2, radius=1.0, matrix=m)
        mi = g._mi("earth_mound")
        vs = set(res["verts"])
        for f in g.bm.faces:
            if all(v in vs for v in f.verts):
                f.material_index = mi

    return g.finalize()


def build_village_compound(mats):
    g = MeshGroup("Beiyuan_Village_Halls", mats)

    # 1. Daoliang Lou (稻凉楼) 2-story 5-bay timber pavilion (x=4.5, y=8.0)
    add_daoliang_lou_two_story(g, mats, cx=4.5, cy=8.0)

    # 2. Kenong Xuan (课农轩) & Shuicun Tu (水村图) courtyard (x=-13.5, y=1.5)
    g.add_box((-13.5, 1.5, 0.36), (17.5, 15.0, 0.14), "earth_yard")
    add_rustic_hall(g, -13.5, 5.5, 0.54, bays=3, bay_w=3.0, depth=5.6, h_col=3.3)
    add_plaque_mesh("Plaque_Beiyuan", (-13.5, 2.52, 3.55), 2.05, 0.58, 0.0, "plaque_main", mats)
    # Side rustic farmstead shed / Shuicun Tu wing
    add_rustic_hall(g, -20.0, -2.5, 0.48, bays=3, bay_w=2.5, depth=4.4, h_col=2.8)

    # Woven bamboo courtyard fence framing Kenong Xuan & Daoliang Lou (竹篱柴扉)
    fence_segs = [
        ((-22.2, -5.8), (-15.0, -5.8)),
        ((-12.0, -5.8), (-4.8, -5.8)),
        ((-4.8, -5.8), (-4.8, 3.0)),
        ((-4.8, 3.0), (14.5, 3.0)),
    ]
    for p0, p1 in fence_segs:
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        length = math.hypot(dx, dy)
        ang = math.atan2(dy, dx)
        mx, my = (p0[0] + p1[0]) * 0.5, (p0[1] + p1[1]) * 0.5
        g.add_box((mx, my, 0.92), (length, 0.10, 1.18), "bamboo_fence", rot_z=ang)
        n_posts = max(2, round(length / 2.2))
        for k in range(n_posts + 1):
            t = k / n_posts
            g.add_cyl((p0[0] + dx * t, p0[1] + dy * t, 0.98), 0.06, 0.055, 1.32, 6, "rustic_wood")

    # 3. East bank Zhiran Ju (织染局) white-plaster rural cottages along canal
    add_rustic_hall(g, 27.5, -5.0, 0.50, bays=3, bay_w=2.7, depth=4.8, h_col=3.0, yaw=math.radians(15.0))
    add_rustic_hall(g, 31.0, -16.5, 0.50, bays=4, bay_w=2.6, depth=4.8, h_col=3.0, yaw=math.radians(-12.0))
    # Canal stone landing pier (石埠头)
    g.add_box((21.5, -5.5, 0.14), (2.4, 4.2, 0.36), "stone_gray")

    return g.finalize()


def build_landscape(mats):
    g = MeshGroup("Beiyuan_Rural_Landscape", mats)

    def add_tree(x, y, z0, foliage_mat, scale=1.0):
        g.add_cyl((x, y, z0 + 2.0 * scale), 0.26 * scale, 0.14 * scale, 4.0 * scale, 7, "bark")
        for dx, dy, dz, rad in [(0.0, 0.0, 4.5, 2.1), (-1.1, 0.7, 3.8, 1.5), (1.1, -0.6, 3.9, 1.6)]:
            g.add_ico((x + dx * scale, y + dy * scale, z0 + dz * scale), rad * scale, 1,
                      foliage_mat, (1.15, 1.1, 0.90))

    trees = [
        (-25.0, 12.0, 0.30, "pine_foliage", 1.25),
        (-16.0, 17.5, 0.30, "willow_foliage", 1.15),
        (-3.0, 19.0, 0.30, "maple_rust", 1.20),
        (16.0, 16.5, 0.30, "pine_foliage", 1.20),
        (17.5, 4.0, 0.30, "willow_foliage", 1.05),
        (-26.5, -6.5, 0.30, "willow_foliage", 1.08),
        (24.0, 6.0, 0.30, "maple_rust", 1.10),
        (36.0, -10.0, 0.30, "willow_foliage", 1.12),
        (27.0, -25.0, 0.30, "pine_foliage", 1.15),
        (-33.0, -34.0, 0.30, "willow_foliage", 1.10),
        (18.0, -33.5, 0.30, "maple_rust", 1.08),
    ]
    for x, y, z0, fmat, s in trees:
        add_tree(x, y, z0, fmat, s)

    # Bamboo clumps beside Kenong Xuan & Daoliang Lou
    for bx, by in [(-23.5, 4.5), (-4.0, 13.0), (14.5, 11.0)]:
        for k in range(5):
            ox = bx + random.uniform(-0.9, 0.9)
            oy = by + random.uniform(-0.9, 0.9)
            g.add_cyl((ox, oy, 2.2), 0.055, 0.035, 3.8, 6, "bamboo_leaf")
            g.add_ico((ox, oy, 4.1), 0.65, 1, "bamboo_leaf", (1.2, 1.2, 0.9))

    return g.finalize()


def build_hero_backdrop(mats):
    g = MeshGroup("Hero_Distant_Backdrop", mats)
    g.add_box((0.0, 0.0, -0.24), (720.0, 720.0, 0.04), "canal_water")
    g.add_box((25.0, 220.0, -0.18), (1050.0, 320.0, 0.16), "distant_ground")
    hills = [
        (140.0, 320.0, -6.0, 230.0, 105.0, 34.0, 0.25),
        (350.0, 220.0, -6.0, 210.0, 95.0, 30.0, -0.20),
        (-130.0, 360.0, -6.0, 240.0, 110.0, 36.0, 0.35),
    ]
    for hx, hy, hz, rx, ry, rz, rot in hills:
        m = (
            Matrix.Translation(Vector((hx, hy, hz)))
            @ Matrix.Rotation(rot, 4, "Z")
            @ Matrix.Diagonal((rx, ry, rz, 1.0))
        )
        res = bmesh.ops.create_icosphere(g.bm, subdivisions=3, radius=1.0, matrix=m)
        mi = g._mi("distant_hills")
        vs = set(res["verts"])
        for f in g.bm.faces:
            if all(v in vs for v in f.verts):
                f.material_index = mi
    return g.finalize()


def setup_cycles(samples=36):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            if any(d.type != "CPU" for d in prefs.devices):
                for d in prefs.devices:
                    d.use = True
                scene.cycles.device = "GPU"
                break
        except Exception:
            pass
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
    world = bpy.data.worlds.new("GoldenHarvest_Sky")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_disc = True
    sky.sun_elevation = math.radians(18.0)
    sky.sun_rotation = math.radians(144.0)
    sky.air_density = 1.20
    sky.aerosol_density = 1.15
    sky.ozone_density = 1.25
    bg.inputs["Strength"].default_value = 0.17
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def setup_studio_world():
    world = bpy.data.worlds.new("Studio_WarmIvory")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.95, 0.94, 0.92, 1.0)
    bg.inputs["Strength"].default_value = 0.55
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    sun_data = bpy.data.lights.new("Studio_Sun", type="SUN")
    sun_data.energy = 3.2
    sun_data.angle = math.radians(2.5)
    sun_data.color = (1.0, 0.96, 0.90)
    sun_obj = bpy.data.objects.new("Studio_Sun", sun_data)
    bpy.context.collection.objects.link(sun_obj)
    sun_obj.rotation_euler = (math.radians(46.0), math.radians(14.0), math.radians(-38.0))
    return sun_obj


def add_camera(name, loc, target, lens=34.0, ortho_scale=None):
    cam_data = bpy.data.cameras.new(name)
    if ortho_scale is not None:
        cam_data.type = "ORTHO"
        cam_data.ortho_scale = ortho_scale
    else:
        cam_data.type = "PERSP"
        cam_data.lens = lens
    cam_data.clip_start = 0.2
    cam_data.clip_end = 1600.0
    cam_obj = bpy.data.objects.new(name, cam_data)
    bpy.context.collection.objects.link(cam_obj)
    cam_obj.location = Vector(loc)
    direction = Vector(target) - Vector(loc)
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return cam_obj


def convert_png_to_webp(png_path, webp_path, quality=90, bg_rgb=None):
    if bg_rgb is None:
        code = (
            "from PIL import Image; "
            f"im = Image.open({str(png_path)!r}).convert('RGB'); "
            f"im.save({str(webp_path)!r}, 'WEBP', quality={quality}, method=6)"
        )
    else:
        r, g, b = bg_rgb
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
    print(f"[EXPORT] {GLB_PATH.name}: {size_mb:.2f} MB ({GLB_PATH.stat().st_size} bytes, ~{tris} tris)")


def main():
    clear_scene()
    p_main = generate_plaque_texture("plaque_beiyuan.png", ["村", "山", "远", "北"])
    p_tower = generate_plaque_texture("plaque_daoliang.png", ["楼", "凉", "稻"])
    mats = build_materials(p_main, p_tower)

    build_paddies_and_terrain(mats)
    build_village_compound(mats)
    build_landscape(mats)

    export_glb()

    backdrop = build_hero_backdrop(mats)
    setup_cycles(samples=36)
    setup_hero_world()

    scene = bpy.context.scene
    scene.render.resolution_x = 2940
    scene.render.resolution_y = 1912
    scene.render.resolution_percentage = 100

    cam_hero = add_camera("Cam_Hero", (-45.0, -68.0, 29.0), (2.0, -3.0, 3.0), lens=32.0)
    scene.camera = cam_hero
    tmp_hero = RENDERS_DIR / "_tmp_hero.png"
    scene.render.filepath = str(tmp_hero)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_hero, RENDERS_DIR / "beiyuanshancun-hero.webp", quality=90)

    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))

    bpy.data.objects.remove(backdrop, do_unlink=True)
    setup_studio_world()
    setup_cycles(samples=28)
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1200

    cam_front = add_camera("Cam_Front", (0.0, -140.0, 6.5), (0.0, 0.0, 4.5), ortho_scale=112.0)
    scene.camera = cam_front
    tmp_front = RENDERS_DIR / "_tmp_front.png"
    scene.render.filepath = str(tmp_front)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_front, RENDERS_DIR / "beiyuanshancun-front.webp", quality=88, bg_rgb=(242, 239, 233))

    cam_side = add_camera("Cam_Side", (-140.0, 0.0, 6.5), (0.0, 0.0, 4.5), ortho_scale=114.0)
    scene.camera = cam_side
    tmp_side = RENDERS_DIR / "_tmp_side.png"
    scene.render.filepath = str(tmp_side)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_side, RENDERS_DIR / "beiyuanshancun-side.webp", quality=88, bg_rgb=(242, 239, 233))

    cam_obl = add_camera("Cam_Oblique", (-70.0, -82.0, 60.0), (0.0, -2.0, 2.5), ortho_scale=128.0)
    scene.camera = cam_obl
    tmp_obl = RENDERS_DIR / "_tmp_oblique.png"
    scene.render.filepath = str(tmp_obl)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_obl, RENDERS_DIR / "beiyuanshancun-oblique.webp", quality=88, bg_rgb=(242, 239, 233))

    print("[DONE] Beiyuan Shancun 3D assets rendered successfully!")


if __name__ == "__main__":
    main()
