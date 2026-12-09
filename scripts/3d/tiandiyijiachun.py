"""
Blender 5.3.1 Full-Environment Parametric Restoration Script
Scene: 绮春园 · 天地一家春 (Tiandi Yijia Chun — Qichun / Wanchun Garden Imperial Inner Palace)
Historical Basis:
  - National Library of China Yangshi Lei drawings & Tangyang models (样式雷图档与烫样)
    for Qichun/Wanchun Garden Fuchuntang / Tiandi Yijia Chun imperial inner palace compound
  - Qichun Garden central archaeological palace ruins & waterway contour
  - Layout: South canal & white-marble arch bridge -> 3-bay yellow-glazed Palace Gate ->
    covered winding corridors (抄手游廊) & symmetrical East/West 3-bay side halls ->
    elevated 5-bay yellow-glazed front-and-rear linked Main Hall 「天地一家春」
    (right-to-left plaque 「春家一地天」) + twin gilded bronze fire vats ->
    North rear 5-bay hall, West garden court & East 2-story lakeside viewing tower (问月楼意象)
    overlooking the rear Qichun Garden lake & boat pier, framed in midspring blossoms.
Outputs (relative to script directory):
  - tiandiyijiachun.glb (uncompressed core glTF 2.0, metric Y-up, <= 7 MB)
  - renders/tiandiyijiachun-hero.webp    (2940x1912, midspring golden sky)
  - renders/tiandiyijiachun-front.webp   (1920x1200, #F2EFE9 studio ortho)
  - renders/tiandiyijiachun-side.webp    (1920x1200, #F2EFE9 studio ortho)
  - renders/tiandiyijiachun-oblique.webp (1920x1200, #F2EFE9 studio oblique)
"""

import math
import os
import subprocess
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

SCRIPT_DIR = Path(__file__).resolve().parent
RENDERS_DIR = SCRIPT_DIR / "renders"
TEX_DIR = SCRIPT_DIR / "textures"
RENDERS_DIR.mkdir(parents=True, exist_ok=True)
TEX_DIR.mkdir(parents=True, exist_ok=True)
GLB_PATH = SCRIPT_DIR / "tiandiyijiachun.glb"
BLEND_PATH = SCRIPT_DIR / "绮春园天地一家春_全环境_v01.blend"


# ---------------------------------------------------------------------------
# 1. Self-Drawn Traditional Calligraphy Plaque (Zero External Assets)
# ---------------------------------------------------------------------------
def generate_plaque_texture():
    out_p = TEX_DIR / "plaque_tiandiyijiachun.png"
    code = f"""
import os
from PIL import Image, ImageDraw, ImageFont

w, h = 1080, 270
im = Image.new("RGB", (w, h), (16, 22, 34))
draw = ImageDraw.Draw(im)
draw.rectangle([4, 4, w - 5, h - 5], outline=(224, 178, 72), width=18)
draw.rectangle([28, 28, w - 29, h - 29], outline=(144, 110, 44), width=5)

font = None
for fp, idx in [
    ("/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc", 3),
    ("/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc", 2),
    ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 3),
]:
    if os.path.exists(fp):
        font = ImageFont.truetype(fp, 146, index=idx)
        break
if font is None:
    font = ImageFont.load_default()

# Right-to-left traditional characters: 春 家 一 地 天
chars = ["春", "家", "一", "地", "天"]
pad_x = 110
span = w - 2 * pad_x
cy = h // 2 + 6
for i, ch in enumerate(chars):
    cx = pad_x + span * i / (len(chars) - 1)
    bb = draw.textbbox((0, 0), ch, font=font, stroke_width=2)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    draw.text((cx - tw / 2 - bb[0], cy - th / 2 - bb[1]), ch, font=font, fill=(244, 206, 110), stroke_width=2, stroke_fill=(226, 182, 82))

sc = w // 2
draw.rectangle([sc - 14, 34, sc + 14, 62], fill=(180, 36, 26))
im.save({str(out_p)!r})
"""
    subprocess.run(["python3", "-c", code], check=True)
    return out_p


# ---------------------------------------------------------------------------
# 2. Scene Reset & Material Library
# ---------------------------------------------------------------------------
def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_pbr_mat(
    name,
    color,
    roughness=0.55,
    metallic=0.0,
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
    if "Coat Weight" in bsdf.inputs and coat_weight > 0.0:
        bsdf.inputs["Coat Weight"].default_value = coat_weight
        bsdf.inputs["Coat Roughness"].default_value = coat_roughness

    if noise_scale > 0.0 and noise_strength > 0.0:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = noise_scale
        noise.inputs["Detail"].default_value = 5.0
        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = noise_strength
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.inputs[6].default_value = (*color, 1.0)
        darker = tuple(max(0.0, c * 0.78) for c in color)
        mix.inputs[7].default_value = (*darker, 1.0)
        nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
        nt.links.new(noise.outputs["Fac"], mul.inputs[0])
        nt.links.new(mul.outputs["Value"], mix.inputs["Factor"])
        nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    return mat


def make_image_mat(name, image_path):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex = nt.nodes.new("ShaderNodeTexImage")
    img = bpy.data.images.load(str(image_path))
    img.pack()
    tex.image = img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.28
    return mat


def build_materials(plaque_path):
    mats = {
        "marble_white": make_pbr_mat(
            "Marble_White", (0.80, 0.78, 0.73), roughness=0.40, noise_scale=2.4, noise_strength=0.14
        ),
        "marble_aged": make_pbr_mat(
            "Marble_Aged", (0.68, 0.66, 0.61), roughness=0.48, noise_scale=3.2, noise_strength=0.18
        ),
        "stone_bank": make_pbr_mat(
            "Stone_Revetment", (0.44, 0.43, 0.40), roughness=0.76, noise_scale=4.0, noise_strength=0.20
        ),
        "paving_court": make_pbr_mat(
            "Paving_Courtyard_Brick", (0.50, 0.49, 0.46), roughness=0.74, noise_scale=3.8, noise_strength=0.18
        ),
        "paving_path": make_pbr_mat(
            "Paving_Imperial_Path", (0.64, 0.62, 0.58), roughness=0.66, noise_scale=3.0, noise_strength=0.14
        ),
        "wall_palace_red": make_pbr_mat(
            "Wall_Palace_Red", (0.54, 0.14, 0.11), roughness=0.66, noise_scale=2.8, noise_strength=0.16
        ),
        "wall_white": make_pbr_mat(
            "Wall_Plaster_Warm", (0.78, 0.75, 0.69), roughness=0.72, noise_scale=3.0, noise_strength=0.12
        ),
        "timber_red": make_pbr_mat(
            "Timber_Imperial_Red", (0.48, 0.10, 0.08), roughness=0.42
        ),
        "timber_lattice": make_pbr_mat(
            "Timber_Lattice_Dark", (0.26, 0.10, 0.07), roughness=0.52
        ),
        "eave_painted": make_pbr_mat(
            "Eave_Qing_Polychrome", (0.11, 0.27, 0.29), roughness=0.44
        ),
        "glaze_yellow": make_pbr_mat(
            "Glaze_Imperial_Yellow", (0.78, 0.55, 0.09), roughness=0.20, coat_weight=0.72, coat_roughness=0.08
        ),
        "glaze_green": make_pbr_mat(
            "Glaze_Emerald_Green", (0.10, 0.37, 0.22), roughness=0.22, coat_weight=0.68, coat_roughness=0.09
        ),
        "roof_gray": make_pbr_mat(
            "Roof_Gray_Tile", (0.17, 0.19, 0.21), roughness=0.48, noise_scale=6.0, noise_strength=0.16
        ),
        "bronze_gold": make_pbr_mat(
            "Gilded_Bronze_Vat", (0.76, 0.57, 0.20), roughness=0.28, metallic=0.86
        ),
        "water_spring": make_pbr_mat(
            "Water_Qichun_Lake", (0.10, 0.28, 0.27), roughness=0.06, coat_weight=0.92, coat_roughness=0.03
        ),
        "earth_plinth": make_pbr_mat(
            "Earth_Plinth", (0.34, 0.31, 0.26), roughness=0.85
        ),
        "grass_spring": make_pbr_mat(
            "Grass_Midspring", (0.20, 0.38, 0.14), roughness=0.86, noise_scale=1.8, noise_strength=0.24
        ),
        "pine_leaf": make_pbr_mat(
            "Pine_Canopy", (0.09, 0.23, 0.10), roughness=0.84, noise_scale=3.0, noise_strength=0.18
        ),
        "willow_spring": make_pbr_mat(
            "Spring_Willow_Green", (0.28, 0.47, 0.16), roughness=0.78, noise_scale=2.8, noise_strength=0.22
        ),
        "blossom_pink": make_pbr_mat(
            "Spring_Crabapple_Pink", (0.88, 0.52, 0.60), roughness=0.68, noise_scale=4.0, noise_strength=0.18
        ),
        "blossom_white": make_pbr_mat(
            "Spring_Magnolia_White", (0.93, 0.90, 0.85), roughness=0.62, noise_scale=4.0, noise_strength=0.14
        ),
        "bark_brown": make_pbr_mat(
            "Tree_Bark", (0.26, 0.19, 0.13), roughness=0.90
        ),
        "rock_taihu": make_pbr_mat(
            "Rock_Taihu", (0.46, 0.44, 0.41), roughness=0.78, noise_scale=3.2, noise_strength=0.22
        ),
        "distant_hills": make_pbr_mat(
            "Distant_Hills", (0.23, 0.32, 0.37), roughness=0.95
        ),
        "distant_ground": make_pbr_mat(
            "Distant_Ground", (0.32, 0.40, 0.26), roughness=0.94
        ),
    }
    mats["plaque_main"] = make_image_mat("Plaque_Tiandiyijiachun", plaque_path)
    return mats


# ---------------------------------------------------------------------------
# 3. BMesh Geometry Helper
# ---------------------------------------------------------------------------
class MeshGroup:
    def __init__(self, name, mats_dict):
        self.name = name
        self.mats_dict = mats_dict
        self.mat_order = []
        self.mat_idx = {}
        self.bm = bmesh.new()

    def _mi(self, mk):
        if mk not in self.mat_idx:
            self.mat_idx[mk] = len(self.mat_order)
            self.mat_order.append(mk)
        return self.mat_idx[mk]

    def add_box(self, center, size, mk, rot_z=0.0, rot_y=0.0):
        mi = self._mi(mk)
        m = (
            Matrix.Translation(Vector(center))
            @ Matrix.Rotation(rot_z, 4, "Z")
            @ Matrix.Rotation(rot_y, 4, "Y")
            @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
        )
        res = bmesh.ops.create_cube(self.bm, size=1.0, matrix=m)
        vs = set(res["verts"])
        for f in self.bm.faces:
            if all(v in vs for v in f.verts):
                f.material_index = mi

    def add_cyl(self, center, r1, r2, h, segs, mk, rot_z=0.0, rot_y=0.0):
        mi = self._mi(mk)
        m = (
            Matrix.Translation(Vector(center))
            @ Matrix.Rotation(rot_z, 4, "Z")
            @ Matrix.Rotation(rot_y, 4, "Y")
        )
        res = bmesh.ops.create_cone(
            self.bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=h, matrix=m
        )
        vs = set(res["verts"])
        for f in self.bm.faces:
            if all(v in vs for v in f.verts):
                f.material_index = mi

    def add_ico(self, center, r, subdiv, mk, scale=(1.0, 1.0, 1.0)):
        mi = self._mi(mk)
        m = Matrix.Translation(Vector(center)) @ Matrix.Diagonal((scale[0], scale[1], scale[2], 1.0))
        res = bmesh.ops.create_icosphere(self.bm, subdivisions=subdiv, radius=r, matrix=m)
        vs = set(res["verts"])
        for f in self.bm.faces:
            if all(v in vs for v in f.verts):
                f.material_index = mi

    def add_quad_prism(self, pb, pt, mk):
        mi = self._mi(mk)
        vb = [self.bm.verts.new(Vector(p)) for p in pb]
        vt = [self.bm.verts.new(Vector(p)) for p in pt]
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

    def add_xieshan_roof(self, cx, cy, z_eave, w, d, h_roof, mk_main="glaze_yellow", mk_trim=None, along_y=False, juanpeng=False):
        """Clean curved Qing Xieshan (or Juanpeng Xieshan) roof without poking gable boxes."""
        tiers = 7
        for ti in range(tiers):
            u0 = ti / tiers
            u1 = (ti + 1) / tiers
            if juanpeng:
                z0 = z_eave + h_roof * (math.sin(u0 * math.pi * 0.5) ** 1.15)
                z1 = z_eave + h_roof * (math.sin(u1 * math.pi * 0.5) ** 1.15)
                narrow_d = 0.84
            else:
                z0 = z_eave + h_roof * (u0 ** 1.22)
                z1 = z_eave + h_roof * (u1 ** 1.22)
                narrow_d = 0.94

            if not along_y:
                wx0 = (w * 0.5) * (1.0 - 0.34 * (u0 ** 1.05))
                wx1 = (w * 0.5) * (1.0 - 0.34 * (u1 ** 1.05))
                dy0 = (d * 0.5) * (1.0 - narrow_d * (u0 ** 0.94))
                dy1 = (d * 0.5) * (1.0 - narrow_d * (u1 ** 0.94))
            else:
                wx0 = (w * 0.5) * (1.0 - narrow_d * (u0 ** 0.94))
                wx1 = (w * 0.5) * (1.0 - narrow_d * (u1 ** 0.94))
                dy0 = (d * 0.5) * (1.0 - 0.34 * (u0 ** 1.05))
                dy1 = (d * 0.5) * (1.0 - 0.34 * (u1 ** 1.05))

            mk = mk_trim if (ti == 0 and mk_trim) else mk_main
            pb = [
                (cx - wx0, cy - dy0, z0 - 0.14),
                (cx + wx0, cy - dy0, z0 - 0.14),
                (cx + wx0, cy + dy0, z0 - 0.14),
                (cx - wx0, cy + dy0, z0 - 0.14),
            ]
            pt = [
                (cx - wx1, cy - dy1, z1),
                (cx + wx1, cy - dy1, z1),
                (cx + wx1, cy + dy1, z1),
                (cx - wx1, cy + dy1, z1),
            ]
            self.add_quad_prism(pb, pt, mk)

        # Ridge crest
        ridge_mk = mk_trim if (mk_trim and mk_main == "roof_gray") else mk_main
        z_top = z_eave + h_roof
        if not along_y:
            rw = w * 0.66
            if juanpeng:
                self.add_box((cx, cy - d * 0.07, z_top + 0.08), (rw, 0.22, 0.20), ridge_mk)
                self.add_box((cx, cy + d * 0.07, z_top + 0.08), (rw, 0.22, 0.20), ridge_mk)
            else:
                self.add_box((cx, cy, z_top + 0.14), (rw, 0.32, 0.34), ridge_mk)
                for sx in (-1.0, 1.0):
                    self.add_box((cx + sx * rw * 0.49, cy, z_top + 0.36), (0.38, 0.36, 0.44), ridge_mk)
        else:
            rd = d * 0.66
            if juanpeng:
                self.add_box((cx - w * 0.07, cy, z_top + 0.08), (0.22, rd, 0.20), ridge_mk)
                self.add_box((cx + w * 0.07, cy, z_top + 0.08), (0.22, rd, 0.20), ridge_mk)
            else:
                self.add_box((cx, cy, z_top + 0.14), (0.32, rd, 0.34), ridge_mk)
                for sy in (-1.0, 1.0):
                    self.add_box((cx, cy + sy * rd * 0.49, z_top + 0.36), (0.36, 0.38, 0.44), ridge_mk)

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


def create_uv_plaque(name, center, width, height, mat):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    hw, hh = width * 0.5, height * 0.5
    v0 = bm.verts.new(Vector((-hw, 0.0, -hh)))
    v1 = bm.verts.new(Vector((hw, 0.0, -hh)))
    v2 = bm.verts.new(Vector((hw, 0.0, hh)))
    v3 = bm.verts.new(Vector((-hw, 0.0, hh)))
    f = bm.faces.new([v0, v1, v2, v3])
    for loop, uv in zip(f.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
        loop[uv_layer].uv = uv
    bmesh.ops.create_cube(
        bm,
        size=1.0,
        matrix=Matrix.Translation((0.0, 0.06, 0.0)) @ Matrix.Diagonal((width + 0.12, 0.10, height + 0.12, 1.0)),
    )
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = Vector(center)
    return obj


# ---------------------------------------------------------------------------
# 4. Bounded Imperial Island Plinth, Front Canal, Arch Bridge & Rear Qichun Lake
# ---------------------------------------------------------------------------
def build_island_and_waterways(mats):
    g = MeshGroup("Tiandiyijiachun_Island_And_Waterways", mats)

    # Razor-flat bounded museum plinth (94m x 104m, X in [-47, 47], Y in [-52, 52], z = -1.80 .. 0.0)
    g.add_box((0.0, 0.0, -1.35), (94.0, 104.0, 0.90), "earth_plinth")
    g.add_box((0.0, -52.0, -0.95), (94.4, 0.55, 1.70), "stone_bank")
    g.add_box((0.0, 52.0, -0.95), (94.4, 0.55, 1.70), "stone_bank")
    g.add_box((-47.0, 0.0, -0.95), (0.55, 104.4, 1.70), "stone_bank")
    g.add_box((47.0, 0.0, -0.95), (0.55, 104.4, 1.70), "stone_bank")

    # Continuous water surface at z = -0.35m for both South canal & North Qichun Garden lake
    g.add_box((0.0, 0.0, -0.45), (93.4, 103.4, 0.20), "water_spring")

    def add_land(cx, cy, wx, wy, h_top=0.50, grass=True):
        g.add_box((cx, cy, (-1.10 + h_top) * 0.5), (wx, wy, h_top + 1.10), "stone_bank")
        g.add_box((cx, cy, h_top + 0.04), (wx + 0.18, wy + 0.18, 0.10), "marble_aged")
        if grass:
            g.add_box((cx, cy, h_top + 0.11), (wx - 0.45, wy - 0.45, 0.08), "grass_spring")

    # 1) South outer approach bank (Y in [-51.5, -39.0])
    add_land(0.0, -45.25, 92.8, 12.5, h_top=0.45, grass=True)
    g.add_box((0.0, -45.25, 0.58), (6.4, 12.6, 0.08), "paving_path")

    # 2) Main Palace Island (Y in [-29.0, +31.0], X in [-43.0, +43.0])
    #    South canal runs cleanly at Y in [-39.0, -29.0] (10m wide)!
    #    North rear Qichun Garden Lake opens cleanly at Y in [+31.0, +51.5] (20.5m wide)!
    add_land(0.0, 1.0, 86.0, 60.0, h_top=0.52, grass=True)

    # Paved south forecourt plaza (Y in [-28.5, -18.5], X in [-24, +24])
    g.add_box((0.0, -23.5, 0.62), (48.0, 10.2, 0.08), "paving_court")
    g.add_box((0.0, -23.5, 0.66), (6.4, 10.2, 0.06), "paving_path")

    # Paved central imperial courtyard inside walls (X in [-23, +23], Y in [-18, +26])
    g.add_box((0.0, 4.0, 0.62), (46.0, 44.0, 0.08), "paving_court")
    # Imperial ceremonial central stone axis path
    g.add_box((0.0, -9.5, 0.66), (4.6, 15.0, 0.06), "paving_path")

    # Rear lakeside stone terrace & imperial wooden/stone boat pier (水码头) at North shore (y = +31.0 .. +36.5)
    g.add_box((0.0, 31.8, 0.25), (14.0, 3.2, 0.90), "marble_aged")
    g.add_box((0.0, 34.4, 0.05), (6.8, 2.8, 0.65), "marble_white")
    # Lakeside balustrade along south canal north bank (leaving central 6.2m bridge opening)
    for sx in (-1.0, 1.0):
        x0, x1 = sx * 3.4, sx * 24.5
        xc, wl = 0.5 * (x0 + x1), abs(x1 - x0)
        g.add_box((xc, -28.7, 0.98), (wl, 0.24, 0.72), "marble_white")
        for k in range(8):
            px = x0 + (x1 - x0) * (k / 7.0)
            g.add_box((px, -28.7, 1.08), (0.30, 0.30, 0.96), "marble_white")
            g.add_ico((px, -28.7, 1.62), 0.11, 1, "marble_white")

    # 3) Single-Arch White-Marble Bridge spanning the South Canal (y = -39.2 .. -28.8, x = 0)
    BW = 5.6
    Y0, Y1 = -39.4, -28.6
    BL = Y1 - Y0  # 10.8m
    mi_w = g._mi("marble_white")
    mi_a = g._mi("marble_aged")

    def zb(y):
        u = max(-1.0, min(1.0, (y - (-34.0)) / 5.4))
        return 0.58 + 1.55 * (math.cos(u * math.pi * 0.5) ** 1.25)

    segs = 14
    for i in range(segs):
        a0 = math.pi * (1.0 - i / segs)
        a1 = math.pi * (1.0 - (i + 1) / segs)
        y0 = -34.0 - 4.7 * math.cos(a0)
        z0 = -0.25 + 1.95 * math.sin(a0)
        y1 = -34.0 - 4.7 * math.cos(a1)
        z1 = -0.25 + 1.95 * math.sin(a1)
        zt0, zt1 = zb(y0), zb(y1)
        # Arch vault & spandrel
        v_l0 = g.bm.verts.new(Vector((-BW * 0.5, y0, z0)))
        v_l1 = g.bm.verts.new(Vector((-BW * 0.5, y1, z1)))
        v_l2 = g.bm.verts.new(Vector((-BW * 0.5, y1, zt1)))
        v_l3 = g.bm.verts.new(Vector((-BW * 0.5, y0, zt0)))
        v_r0 = g.bm.verts.new(Vector((BW * 0.5, y0, z0)))
        v_r1 = g.bm.verts.new(Vector((BW * 0.5, y1, z1)))
        v_r2 = g.bm.verts.new(Vector((BW * 0.5, y1, zt1)))
        v_r3 = g.bm.verts.new(Vector((BW * 0.5, y0, zt0)))
        for quad, mi in (
            ([v_l0, v_l1, v_l2, v_l3], mi_w),
            ([v_r1, v_r0, v_r3, v_r2], mi_w),
            ([v_l3, v_l2, v_r2, v_r3], mi_a),
            ([v_l1, v_l0, v_r0, v_r1], mi_a),
        ):
            try:
                f = g.bm.faces.new(quad)
                f.material_index = mi
            except ValueError:
                pass
        # White marble bridge railings
        for sx in (-1.0, 1.0):
            xr = sx * (BW * 0.5 - 0.16)
            g.add_quad_prism(
                [(xr - 0.14, y0, zt0), (xr + 0.14, y0, zt0), (xr + 0.14, y1, zt1), (xr - 0.14, y1, zt1)],
                [(xr - 0.14, y0, zt0 + 0.88), (xr + 0.14, y0, zt0 + 0.88), (xr + 0.14, y1, zt1 + 0.88), (xr - 0.14, y1, zt1 + 0.88)],
                "marble_white",
            )
            if i % 2 == 0 or i == segs - 1:
                py = y0 if i % 2 == 0 else y1
                pz = zt0 if i % 2 == 0 else zt1
                g.add_box((xr, py, pz + 0.54), (0.30, 0.30, 1.08), "marble_white")
                g.add_ico((xr, py, pz + 1.18), 0.12, 1, "marble_white")

    # Small green landscaped islet in north-west corner of rear lake
    add_land(-36.0, 44.0, 16.0, 11.0, h_top=0.42, grass=True)

    return g.finalize()


# ---------------------------------------------------------------------------
# 5. Core Palace Compound: Gate, Main Linked Hall, Side Halls, Corridors & Rear Halls
# ---------------------------------------------------------------------------
def build_palace_compound(mats):
    g = MeshGroup("Tiandiyijiachun_Imperial_Palaces", mats)

    Z0 = 0.66

    def add_hall(
        cx, cy, z_base, w, d, bays_x, bays_y, col_h, roof_h,
        plat_h=0.65, roof_mk="glaze_yellow", trim_mk=None, along_y=False,
        juanpeng=False, wall_mk="wall_palace_red", front_steps=True
    ):
        # Platform
        g.add_box((cx, cy, z_base + plat_h * 0.5), (w + 1.8, d + 2.0, plat_h), "marble_aged")
        g.add_box((cx, cy, z_base + plat_h + 0.05), (w + 2.0, d + 2.2, 0.10), "marble_white")
        zf = z_base + plat_h + 0.10

        # Front stairs
        if front_steps:
            st_n = max(3, int(round(plat_h / 0.18)))
            for s in range(st_n):
                if not along_y:
                    g.add_box((cx, cy - d * 0.5 - 1.15 - s * 0.30, z_base + (st_n - s) * (plat_h / st_n) * 0.5), (3.8, 0.34, (st_n - s) * (plat_h / st_n)), "marble_white")
                else:
                    sgn = 1.0 if cx < 0 else -1.0
                    g.add_box((cx + sgn * (w * 0.5 + 1.15 + s * 0.30), cy, z_base + (st_n - s) * (plat_h / st_n) * 0.5), (0.34, 3.2, (st_n - s) * (plat_h / st_n)), "marble_white")

        # Perimeter columns
        xs = [cx + w * (-0.5 + i / bays_x) for i in range(bays_x + 1)]
        ys = [cy + d * (-0.5 + j / bays_y) for j in range(bays_y + 1)]
        for xk in xs:
            for yk in (ys[0], ys[-1]):
                g.add_cyl((xk, yk, zf + col_h * 0.5), 0.21, 0.19, col_h, 9, "timber_red")
        for yk in ys[1:-1]:
            for xk in (xs[0], xs[-1]):
                g.add_cyl((xk, yk, zf + col_h * 0.5), 0.21, 0.19, col_h, 9, "timber_red")

        # Inner hall walls & carved lattice front
        g.add_box((cx, cy, zf + col_h * 0.48), (w - 1.8, d - 2.0, col_h * 0.94), wall_mk)
        if not along_y:
            g.add_box((cx, cy - d * 0.5 + 0.95, zf + col_h * 0.46), (w - 2.4, 0.28, col_h * 0.88), "timber_lattice")
        else:
            sgn = 1.0 if cx < 0 else -1.0
            g.add_box((cx + sgn * (w * 0.5 - 0.95), cy, zf + col_h * 0.46), (0.28, d - 2.4, col_h * 0.88), "timber_lattice")

        # Polychrome eave beam frieze
        g.add_box((cx, cy, zf + col_h - 0.28), (w + 0.35, d + 0.35, 0.60), "eave_painted")

        # Curved roof
        z_eave = zf + col_h
        g.add_xieshan_roof(cx, cy, z_eave, w + 2.6, d + 2.6, roof_h, mk_main=roof_mk, mk_trim=trim_mk, along_y=along_y, juanpeng=juanpeng)
        return z_eave

    # =========================================================================
    # 1. SOUTH PALACE GATE (内宫门, 3-bay Imperial Yellow Glazed Xieshan at y = -18.5)
    # =========================================================================
    add_hall(0.0, -18.5, Z0, 13.4, 7.6, 3, 2, 3.85, 2.95, plat_h=0.68, roof_mk="glaze_yellow", trim_mk=None, juanpeng=False)
    # Flanking symmetrical 3-bay duty rooms (东西值房, gray-tile green-trimmed)
    for sx in (-1.0, 1.0):
        add_hall(sx * 16.5, -18.5, Z0, 10.6, 6.2, 3, 2, 3.25, 2.15, plat_h=0.45, roof_mk="roof_gray", trim_mk="glaze_green", juanpeng=True, front_steps=False)

    # =========================================================================
    # 2. CENTERPIECE: 5-BAY IMPERIAL LINKED HALL 「天地一家春正殿」 (y = 0.0)
    #    Elevated white-marble Sumeru terrace + Danbi stairs + Yellow-Glazed Juanpeng Xieshan
    # =========================================================================
    # Grand elevated Sumeru terrace & front moon-terrace (月台)
    g.add_box((0.0, -0.5, Z0 + 0.62), (24.6, 17.5, 1.24), "marble_aged")
    g.add_box((0.0, -0.5, Z0 + 1.26), (25.0, 17.9, 0.14), "marble_white")
    # Front protruding moon-terrace & Danbi central stairs
    g.add_box((0.0, -9.8, Z0 + 0.56), (11.5, 4.4, 1.12), "marble_aged")
    g.add_box((0.0, -9.8, Z0 + 1.14), (11.8, 4.7, 0.12), "marble_white")
    for s in range(6):
        g.add_box((0.0, -12.2 - s * 0.32, Z0 + (6 - s) * 0.10), (5.2, 0.36, (6 - s) * 0.20), "marble_white")
    # Carved central Danbi ramp stone
    g.add_box((0.0, -13.1, Z0 + 0.62), (1.85, 2.20, 0.22), "marble_white", rot_y=0.0)
    # Moon-terrace marble balustrades
    for sx in (-1.0, 1.0):
        g.add_box((sx * 4.2, -11.9, Z0 + 1.60), (3.4, 0.24, 0.80), "marble_white")
        g.add_box((sx * 5.75, -9.8, Z0 + 1.60), (0.24, 4.4, 0.80), "marble_white")

    # Main Front 5-Bay Hall (Imperial Yellow Glazed Juanpeng Xieshan)
    ze_main = add_hall(
        0.0, -1.6, Z0 + 1.24, 21.6, 10.6, 5, 3, 4.65, 3.85,
        plat_h=0.10, roof_mk="glaze_yellow", trim_mk=None, juanpeng=True, front_steps=False
    )
    # Linked Rear Roll (连卷后抱厦 — signature Yangshi Lei Gong-shaped/linked imperial residence!)
    add_hall(
        0.0, 7.2, Z0 + 0.80, 15.8, 8.2, 3, 2, 4.10, 3.10,
        plat_h=0.45, roof_mk="glaze_yellow", trim_mk="glaze_green", juanpeng=True, front_steps=False
    )

    # Unobstructed Qianlong/Tongzhi right-to-left plaque 「春家一地天」 centered cleanly under front eave!
    plaque = create_uv_plaque(
        "Plaque_Tiandiyijiachun",
        (0.0, -1.6 - 5.3 - 0.34, ze_main - 0.88),
        3.65,
        0.92,
        mats["plaque_main"],
    )

    # Twin Iconic Gilded Bronze Fire Vats (鎏金铜海缸, historically inscribed 「天地一家春」!)
    for sx in (-1.0, 1.0):
        vx, vy = sx * 4.2, -10.0
        g.add_cyl((vx, vy, Z0 + 1.38), 0.64, 0.56, 0.32, 12, "marble_white")
        g.add_cyl((vx, vy, Z0 + 1.88), 0.52, 0.72, 0.72, 14, "bronze_gold")
        g.add_cyl((vx, vy, Z0 + 2.34), 0.72, 0.62, 0.24, 14, "bronze_gold")

    # =========================================================================
    # 3. SYMMETRICAL EAST & WEST 3-BAY SIDE HALLS + COVERED WINDING CORRIDORS (抄手游廊)
    # =========================================================================
    for sx in (-1.0, 1.0):
        add_hall(
            sx * 17.5, -5.5, Z0, 6.8, 12.6, 2, 3, 3.55, 2.35,
            plat_h=0.52, roof_mk="roof_gray", trim_mk="glaze_green", along_y=True, juanpeng=True, front_steps=True
        )
        # Covered vermilion-columned corridors connecting Gate -> Side Halls -> Main Hall
        # South-to-Side corridor
        g.add_box((sx * 11.2, -15.6, Z0 + 0.22), (10.5, 2.6, 0.44), "marble_aged")
        for k in range(4):
            cx = sx * (6.8 + k * 2.9)
            for cy in (-16.6, -14.6):
                g.add_cyl((cx, cy, Z0 + 0.44 + 1.45), 0.13, 0.12, 2.90, 8, "timber_red")
        g.add_xieshan_roof(sx * 11.2, -15.6, Z0 + 3.34, 11.4, 3.5, 1.15, mk_main="roof_gray", mk_trim="glaze_green", juanpeng=True)

        # Side-to-North corridor along inner perimeter
        g.add_box((sx * 17.5, 8.2, Z0 + 0.22), (2.6, 14.5, 0.44), "marble_aged")
        for k in range(5):
            cy = 2.0 + k * 3.1
            for cx in (sx * 16.5, sx * 18.5):
                g.add_cyl((cx, cy, Z0 + 0.44 + 1.45), 0.13, 0.12, 2.90, 8, "timber_red")
        g.add_xieshan_roof(sx * 17.5, 8.2, Z0 + 3.34, 3.5, 15.6, 1.15, mk_main="roof_gray", mk_trim="glaze_green", along_y=True, juanpeng=True)

    # =========================================================================
    # 4. NORTH REAR 5-BAY RESIDENTIAL HALL (后寝殿, y = +20.0)
    # =========================================================================
    add_hall(
        0.0, 20.2, Z0, 19.6, 9.2, 5, 2, 4.05, 3.10,
        plat_h=0.68, roof_mk="glaze_yellow", trim_mk="glaze_green", juanpeng=True, front_steps=True
    )

    # =========================================================================
    # 5. EAST WING: 2-STORY LAKESIDE VIEWING TOWER (问月楼意象, x = +30.5, y = +14.5)
    # =========================================================================
    EX, EY = 30.5, 14.5
    # Ground floor
    g.add_box((EX, EY, Z0 + 0.42), (12.8, 10.6, 0.84), "marble_aged")
    zf_e = Z0 + 0.84
    for i in range(4):
        cx = EX + 10.8 * (-0.5 + i / 3.0)
        for cy in (EY - 4.2, EY + 4.2):
            g.add_cyl((cx, cy, zf_e + 1.85), 0.19, 0.17, 3.70, 8, "timber_red")
    g.add_box((EX, EY, zf_e + 1.80), (9.2, 6.8, 3.55), "wall_palace_red")
    g.add_box((EX, EY, zf_e + 3.55), (11.2, 8.8, 0.50), "eave_painted")
    # Lower emerald-green glazed skirt roof
    g.add_quad_prism(
        [(EX - 7.1, EY - 5.9, zf_e + 3.70), (EX + 7.1, EY - 5.9, zf_e + 3.70), (EX + 7.1, EY + 5.9, zf_e + 3.70), (EX - 7.1, EY + 5.9, zf_e + 3.70)],
        [(EX - 4.9, EY - 3.9, zf_e + 4.95), (EX + 4.9, EY - 3.9, zf_e + 4.95), (EX + 4.9, EY + 3.9, zf_e + 4.95), (EX - 4.9, EY + 3.9, zf_e + 4.95)],
        "glaze_green",
    )
    # Upper floor
    zf_u = zf_e + 4.90
    for i in range(4):
        cx = EX + 9.2 * (-0.5 + i / 3.0)
        for cy in (EY - 3.5, EY + 3.5):
            g.add_cyl((cx, cy, zf_u + 1.65), 0.17, 0.15, 3.30, 8, "timber_red")
    g.add_box((EX, EY, zf_u + 1.60), (7.8, 5.6, 3.15), "wall_palace_red")
    g.add_box((EX, EY, zf_u + 3.15), (9.6, 7.4, 0.45), "eave_painted")
    # Upper double-eave emerald-green glazed Xieshan roof with imperial yellow ridge!
    g.add_xieshan_roof(EX, EY, zf_u + 3.35, 11.4, 9.0, 2.85, mk_main="glaze_green", mk_trim="glaze_yellow", juanpeng=False)

    # =========================================================================
    # 6. WEST WING: SERENE 3-BAY GARDEN STUDIO (西套院/大雅斋意象, x = -30.5, y = +8.0)
    # =========================================================================
    add_hall(
        -30.5, 8.5, Z0, 11.6, 7.6, 3, 2, 3.50, 2.50,
        plat_h=0.52, roof_mk="roof_gray", trim_mk="glaze_green", juanpeng=True, wall_mk="wall_white", front_steps=True
    )
    # Small graceful square garden pavilion in West Wing front garden (x = -30.5, y = -7.5)
    PX, PY = -30.5, -7.5
    g.add_box((PX, PY, Z0 + 0.30), (6.2, 6.2, 0.60), "marble_aged")
    for sx in (-2.2, 2.2):
        for sy in (-2.2, 2.2):
            g.add_cyl((PX + sx, PY + sy, Z0 + 0.60 + 1.65), 0.16, 0.15, 3.30, 8, "timber_red")
    g.add_box((PX, PY, Z0 + 3.70), (4.8, 4.8, 0.42), "eave_painted")
    # Pyramidal emerald-green glazed pavilion roof
    for ti in range(5):
        u0, u1 = ti / 5.0, (ti + 1) / 5.0
        r0 = 3.5 * ((1.0 - u0) ** 1.12) + 0.16 * u0
        r1 = 3.5 * ((1.0 - u1) ** 1.12) + 0.16 * u1
        z0 = Z0 + 3.90 + 2.55 * (u0 ** 1.22)
        z1 = Z0 + 3.90 + 2.55 * (u1 ** 1.22)
        g.add_quad_prism(
            [(PX - r0, PY - r0, z0 - 0.10), (PX + r0, PY - r0, z0 - 0.10), (PX + r0, PY + r0, z0 - 0.10), (PX - r0, PY + r0, z0 - 0.10)],
            [(PX - r1, PY - r1, z1), (PX + r1, PY - r1, z1), (PX + r1, PY + r1, z1), (PX - r1, PY + r1, z1)],
            "glaze_green",
        )
    g.add_ico((PX, PY, Z0 + 6.72), 0.22, 1, "bronze_gold", (1.0, 1.0, 1.3))

    # =========================================================================
    # 7. CRIMSON IMPERIAL ENCLOSING PALACE WALLS (黄/绿琉璃瓦压顶朱红宫墙)
    # =========================================================================
    def add_palace_wall(p0, p1, cap_mk="glaze_yellow"):
        v0, v1 = Vector((p0[0], p0[1], 0.0)), Vector((p1[0], p1[1], 0.0))
        dv = v1 - v0
        L = dv.length
        if L < 0.2:
            return
        mid = (v0 + v1) * 0.5
        ang = math.atan2(dv.y, dv.x)
        g.add_box((mid.x, mid.y, Z0 + 0.26), (L, 0.78, 0.52), "marble_aged", rot_z=ang)
        g.add_box((mid.x, mid.y, Z0 + 1.56), (L, 0.62, 2.15), "wall_palace_red", rot_z=ang)
        g.add_box((mid.x, mid.y, Z0 + 2.75), (L, 0.92, 0.26), cap_mk, rot_z=ang)
        g.add_box((mid.x, mid.y, Z0 + 2.94), (L, 0.26, 0.16), cap_mk, rot_z=ang)

    # South palace wall flanking Gate & Duty Rooms (y = -18.5)
    add_palace_wall((-39.0, -18.5), (-22.0, -18.5), "glaze_green")
    add_palace_wall((-11.0, -18.5), (-6.8, -18.5), "glaze_yellow")
    add_palace_wall((6.8, -18.5), (11.0, -18.5), "glaze_yellow")
    add_palace_wall((22.0, -18.5), (39.0, -18.5), "glaze_green")
    # Outer East & West palace walls
    add_palace_wall((-39.0, -18.5), (-39.0, 27.5), "glaze_green")
    add_palace_wall((39.0, -18.5), (39.0, 27.5), "glaze_green")
    # Inner courtyard dividing walls between central court & East/West wings
    add_palace_wall((-22.8, -18.5), (-22.8, 27.5), "glaze_yellow")
    add_palace_wall((22.8, -18.5), (22.8, 27.5), "glaze_yellow")
    # North rear lakeside wall (leaving central 10m vista opening to rear boat pier!)
    add_palace_wall((-39.0, 27.5), (-5.5, 27.5), "glaze_green")
    add_palace_wall((5.5, 27.5), (39.0, 27.5), "glaze_green")

    return g.finalize(), plaque


# ---------------------------------------------------------------------------
# 6. Midspring Landscape: Blooming Crabapples, White Magnolias, Willows & Pines
# ---------------------------------------------------------------------------
def build_midspring_landscape(mats):
    g = MeshGroup("Tiandiyijiachun_Landscape_Midspring", mats)

    def add_pine(x, y, z0, h=9.5, scale=1.0):
        g.add_cyl((x, y, z0 + h * 0.35), 0.28 * scale, 0.17 * scale, h * 0.70, 7, "bark_brown")
        for dx, dy, dz, r, rz in [
            (0.0, 0.0, h * 0.62, 2.50 * scale, 0.80 * scale),
            (0.65 * scale, 0.30 * scale, h * 0.80, 2.00 * scale, 0.70 * scale),
            (-0.55 * scale, -0.35 * scale, h * 0.88, 1.80 * scale, 0.66 * scale),
            (0.05 * scale, 0.05 * scale, h * 0.99, 1.45 * scale, 0.56 * scale),
        ]:
            g.add_ico((x + dx, y + dy, z0 + dz), r, 1, "pine_leaf", (1.0, 1.0, rz / r))

    def add_blossom(x, y, z0, h=6.4, scale=1.0, mk="blossom_pink"):
        g.add_cyl((x, y, z0 + h * 0.28), 0.20 * scale, 0.12 * scale, h * 0.56, 7, "bark_brown")
        g.add_ico((x, y, z0 + h * 0.72), 2.15 * scale, 1, mk, (1.10, 1.05, 0.84))
        g.add_ico((x + 0.9 * scale, y - 0.5 * scale, z0 + h * 0.64), 1.45 * scale, 1, mk, (1.05, 1.0, 0.86))
        g.add_ico((x - 0.8 * scale, y + 0.5 * scale, z0 + h * 0.68), 1.35 * scale, 1, mk, (1.0, 1.05, 0.86))

    def add_willow(x, y, z0, h=8.2, scale=1.0):
        g.add_cyl((x, y, z0 + h * 0.28), 0.24 * scale, 0.15 * scale, h * 0.56, 7, "bark_brown", rot_y=0.07)
        g.add_ico((x, y, z0 + h * 0.72), 2.65 * scale, 1, "willow_spring", (1.12, 1.06, 0.92))
        g.add_ico((x + 0.95 * scale, y - 0.7 * scale, z0 + h * 0.55), 1.80 * scale, 1, "willow_spring", (0.95, 0.95, 1.25))

    # Signature Midspring Blossoms inside & flanking the Imperial Courtyard (「天地一家春」!)
    # Kept carefully clear of the central plaque sightline!
    blossoms = [
        (-10.5, -11.0, 0.68, 5.8, 0.92, "blossom_pink"),   # Inner court West crabapple
        (10.5, -11.0, 0.68, 5.8, 0.92, "blossom_white"),   # Inner court East Yulan magnolia
        (-12.5, 13.5, 0.68, 6.2, 0.98, "blossom_white"),   # Rear court West magnolia
        (12.5, 13.5, 0.68, 6.2, 0.98, "blossom_pink"),     # Rear court East crabapple
        (-28.5, -13.5, 0.66, 6.4, 1.00, "blossom_pink"),   # West wing garden crabapple
        (29.5, -6.5, 0.66, 6.6, 1.02, "blossom_pink"),     # East wing garden crabapple
        (33.5, 2.5, 0.66, 6.2, 0.96, "blossom_white"),     # East wing magnolia near tower
        (-20.5, -24.5, 0.66, 5.8, 0.92, "blossom_pink"),   # South forecourt west blossom
        (20.5, -24.5, 0.66, 5.8, 0.92, "blossom_white"),   # South forecourt east blossom
    ]
    for x, y, z0, h, s, mk in blossoms:
        add_blossom(x, y, z0, h, s, mk)

    # Ancient Beijing Pines framing the imperial palace
    pines = [
        (-34.0, 22.0, 0.66, 10.2, 1.15),
        (-18.5, 24.5, 0.66, 9.8, 1.10),
        (17.5, 24.5, 0.66, 10.0, 1.12),
        (35.5, 23.5, 0.66, 9.6, 1.08),
        (34.5, -14.0, 0.66, 9.2, 1.04),
        (-35.5, 1.5, 0.66, 9.4, 1.06),
        (-34.5, -24.5, 0.64, 8.8, 1.00),
        (33.5, -24.5, 0.64, 9.0, 1.02),
        (25.0, -45.5, 0.56, 8.6, 0.98),
        (-28.0, -45.5, 0.56, 8.4, 0.96),
    ]
    for x, y, z0, h, s in pines:
        add_pine(x, y, z0, h, s)

    # Fresh spring green weeping willows lining the front canal & rear Qichun Garden lake
    willows = [
        (-13.5, -43.0, 0.56, 7.6, 0.95),
        (14.5, -43.5, 0.56, 8.0, 1.00),
        (-36.0, 44.0, 0.54, 8.4, 1.04),
        (26.5, 29.2, 0.62, 8.2, 1.02),
        (-26.5, 29.2, 0.62, 8.2, 1.02),
    ]
    for x, y, z0, h, s in willows:
        add_willow(x, y, z0, h, s)

    # Ornate Taihu garden rockeries in the East/West wing gardens & South forecourt
    rocks = [
        (-31.0, -1.5, 1.15, 1.45),
        (28.5, 2.0, 1.20, 1.55),
        (27.5, -13.0, 1.10, 1.35),
        (-14.0, -25.5, 1.05, 1.25),
        (14.0, -25.5, 1.05, 1.25),
    ]
    for rx, ry, rz, rr in rocks:
        g.add_ico((rx, ry, rz), rr, 1, "rock_taihu", (1.25, 0.92, 0.88))
        g.add_ico((rx + 1.1, ry - 0.6, rz * 0.72), rr * 0.65, 1, "rock_taihu", (1.1, 0.95, 0.80))

    return g.finalize()


# ---------------------------------------------------------------------------
# 7. Distant Backdrop (ONLY for Hero Render, Excluded from GLB & Studio Views)
# ---------------------------------------------------------------------------
def build_hero_backdrop(mats):
    g = MeshGroup("Hero_Distant_Backdrop", mats)
    g.add_box((40.0, 80.0, -1.95), (1000.0, 1000.0, 0.20), "distant_ground")
    hills = [
        (120.0, 340.0, -6.0, 230.0, 100.0, 36.0, 0.25),
        (330.0, 290.0, -6.0, 220.0, 95.0, 32.0, -0.20),
        (-130.0, 380.0, -6.0, 240.0, 105.0, 38.0, 0.40),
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


# ---------------------------------------------------------------------------
# 8. Cameras, Lighting, GLB Export & Rendering
# ---------------------------------------------------------------------------
def setup_cycles(samples=42):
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
    world = bpy.data.worlds.new("Midspring_Golden_Sky")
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
    # Warm Southwest-South sunlight illuminating the front facade, plaque, blossoms & lakeside tower
    sky.sun_rotation = math.radians(145.0)
    sky.air_density = 1.2
    sky.aerosol_density = 1.15
    sky.ozone_density = 1.3
    bg.inputs["Strength"].default_value = 0.18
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


def add_camera(name, loc, target, lens=35.0, ortho_scale=None):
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
    print(f"[EXPORT] {GLB_PATH.name}: {size_mb:.2f} MB (~{tris} tris)")


def main():
    clear_scene()
    plaque_path = generate_plaque_texture()
    mats = build_materials(plaque_path)

    build_island_and_waterways(mats)
    build_palace_compound(mats)
    build_midspring_landscape(mats)

    export_glb()

    backdrop = build_hero_backdrop(mats)
    setup_cycles(samples=42)
    setup_hero_world()

    scene = bpy.context.scene
    scene.render.resolution_x = 2940
    scene.render.resolution_y = 1912
    scene.render.resolution_percentage = 100

    # Southwest 3/4 aerial framing: South Canal & Arch Bridge -> Palace Gate -> Main Linked Hall 「春家一地天」
    # -> East 2-story Lakeside Tower & Rear Qichun Garden Lake!
    cam_hero = add_camera("Cam_Hero", (-46.0, -76.0, 34.0), (2.0, 3.0, 4.5), lens=35.0)
    scene.camera = cam_hero
    tmp_hero = RENDERS_DIR / "_tmp_hero.png"
    scene.render.filepath = str(tmp_hero)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_hero, RENDERS_DIR / "tiandiyijiachun-hero.webp", quality=90)

    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))

    # Studio Orthographic & Oblique views on exact #F2EFE9 warm ivory
    bpy.data.objects.remove(backdrop, do_unlink=True)
    setup_studio_world()
    setup_cycles(samples=32)
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1200

    cam_front = add_camera("Cam_Front", (0.0, -140.0, 7.5), (0.0, 0.0, 5.5), ortho_scale=116.0)
    scene.camera = cam_front
    tmp_front = RENDERS_DIR / "_tmp_front.png"
    scene.render.filepath = str(tmp_front)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_front, RENDERS_DIR / "tiandiyijiachun-front.webp", quality=88, bg_rgb=(242, 239, 233))

    cam_side = add_camera("Cam_Side", (-140.0, 0.0, 7.5), (0.0, 0.0, 5.5), ortho_scale=122.0)
    scene.camera = cam_side
    tmp_side = RENDERS_DIR / "_tmp_side.png"
    scene.render.filepath = str(tmp_side)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_side, RENDERS_DIR / "tiandiyijiachun-side.webp", quality=88, bg_rgb=(242, 239, 233))

    cam_obl = add_camera("Cam_Oblique", (-68.0, -82.0, 62.0), (0.0, 0.0, 3.0), ortho_scale=134.0)
    scene.camera = cam_obl
    tmp_obl = RENDERS_DIR / "_tmp_oblique.png"
    scene.render.filepath = str(tmp_obl)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_obl, RENDERS_DIR / "tiandiyijiachun-oblique.webp", quality=88, bg_rgb=(242, 239, 233))

    print("[DONE] Tiandiyijiachun 3D assets rendered successfully!")


if __name__ == "__main__":
    main()
