"""
Blender 5.3.1 Full-Environment Parametric Restoration Script
Scene: 圆明园 · 曲院风荷 (Quyuan Fenghe — Breeze-Ruffled Lotus at Quyuan Garden)
Historical Basis:
  - 1744 Imperial Silk Painting 《圆明园四十景图咏·曲院风荷》
  - Imperial archival records & Yuanmingyuan archaeological shoreline surveys:
    * South-facing 5-bay Juanpeng Xieshan main hall 「曲院风荷」 (plaque right-to-left 「荷風院曲」)
    * Flanking waterside pavilion & curved gallery on north-west lotus peninsula
    * Iconic Nine-Arch White-Marble Bridge (九孔桥 / 金鳌玉蝀桥) spanning the lotus lake
    * West archway 「金鳌」 (「鼇金」) & East archway 「玉蝀」 (「蝀玉」)
    * East embankment double-eave square pavilion 「饮练长虹」
    * West willow-lined embankment recalling West Lake's Su Causeway (苏堤春晓)
Outputs (relative to script directory):
  - quyuanfenghe.glb (uncompressed core glTF 2.0, metric Y-up, <= 7 MB)
  - renders/quyuanfenghe-hero.webp    (2940x1912, midsummer golden sky)
  - renders/quyuanfenghe-front.webp   (1920x1200, #F2EFE9 studio ortho)
  - renders/quyuanfenghe-side.webp    (1920x1200, #F2EFE9 studio ortho)
  - renders/quyuanfenghe-oblique.webp (1920x1200, #F2EFE9 studio oblique)
"""

import math
import os
import random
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
GLB_PATH = SCRIPT_DIR / "quyuanfenghe.glb"
BLEND_PATH = SCRIPT_DIR / "圆明园曲院风荷_全环境_v02.blend"


# ---------------------------------------------------------------------------
# 1. Self-Drawn Traditional Calligraphy Plaques (Zero External Assets)
# ---------------------------------------------------------------------------
def generate_plaque_textures():
    """Draw imperial right-to-left traditional calligraphy plaques via system python3 Pillow."""
    plaques = [
        ("plaque_quyuanfenghe.png", "荷風院曲", (920, 280), 156),
        ("plaque_jinao.png", "鼇金", (520, 220), 126),
        ("plaque_yudong.png", "蝀玉", (520, 220), 126),
    ]
    paths = {}
    for fname, text, size, fsize in plaques:
        out_p = TEX_DIR / fname
        paths[fname] = out_p
        code = f"""
import os
from PIL import Image, ImageDraw, ImageFont

w, h = {size[0]}, {size[1]}
im = Image.new("RGB", (w, h), (16, 20, 28))
draw = ImageDraw.Draw(im)
draw.rectangle([4, 4, w - 5, h - 5], outline=(218, 174, 72), width=18)
draw.rectangle([28, 28, w - 29, h - 29], outline=(140, 108, 44), width=5)

font = None
for fp, idx in [
    ("/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc", 3),
    ("/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc", 2),
    ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 3),
]:
    if os.path.exists(fp):
        font = ImageFont.truetype(fp, {fsize}, index=idx)
        break
if font is None:
    font = ImageFont.load_default()

chars = list({text!r})
n = len(chars)
pad_x = 95 if n >= 4 else 110
span = w - 2 * pad_x
cy = h // 2 + 6
for i, ch in enumerate(chars):
    cx = pad_x + (span * i / max(1, n - 1)) if n > 1 else w // 2
    bb = draw.textbbox((0, 0), ch, font=font, stroke_width=2)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    draw.text((cx - tw / 2 - bb[0], cy - th / 2 - bb[1]), ch, font=font, fill=(242, 204, 108), stroke_width=2, stroke_fill=(224, 180, 78))

# Vermilion imperial seal at top center
sc = w // 2
draw.rectangle([sc - 14, 34, sc + 14, 62], fill=(178, 36, 28))
im.save({str(out_p)!r})
"""
        subprocess.run(["python3", "-c", code], check=True)
    return paths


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


def build_materials(plaque_paths):
    mats = {
        "marble_white": make_pbr_mat(
            "Marble_White", (0.78, 0.76, 0.71), roughness=0.42, noise_scale=2.4, noise_strength=0.14
        ),
        "marble_aged": make_pbr_mat(
            "Marble_Aged", (0.72, 0.70, 0.65), roughness=0.48, noise_scale=3.2, noise_strength=0.18
        ),
        "stone_bank": make_pbr_mat(
            "Stone_Revetment", (0.46, 0.45, 0.42), roughness=0.76, noise_scale=4.0, noise_strength=0.22
        ),
        "paving_gray": make_pbr_mat(
            "Paving_Qing_Brick", (0.52, 0.51, 0.48), roughness=0.74, noise_scale=3.8, noise_strength=0.18
        ),
        "timber_red": make_pbr_mat(
            "Timber_Imperial_Red", (0.48, 0.11, 0.08), roughness=0.44
        ),
        "timber_dark": make_pbr_mat(
            "Timber_Lattice_Dark", (0.24, 0.10, 0.07), roughness=0.52
        ),
        "wall_white": make_pbr_mat(
            "Wall_Jiangnan_Plaster", (0.76, 0.73, 0.67), roughness=0.74, noise_scale=3.0, noise_strength=0.12
        ),
        "wall_red": make_pbr_mat(
            "Wall_Palace_Red", (0.56, 0.17, 0.13), roughness=0.68, noise_scale=2.8, noise_strength=0.14
        ),
        "eave_painted": make_pbr_mat(
            "Eave_Qing_Polychrome", (0.12, 0.28, 0.25), roughness=0.45
        ),
        "roof_gray": make_pbr_mat(
            "Roof_Gray_Cylindrical_Tile", (0.16, 0.18, 0.20), roughness=0.46, noise_scale=6.0, noise_strength=0.16
        ),
        "glaze_green": make_pbr_mat(
            "Glaze_Emerald_Green", (0.10, 0.38, 0.22), roughness=0.22, coat_weight=0.70, coat_roughness=0.08
        ),
        "glaze_yellow": make_pbr_mat(
            "Glaze_Imperial_Yellow", (0.80, 0.57, 0.11), roughness=0.20, coat_weight=0.72, coat_roughness=0.08
        ),
        "gold_trim": make_pbr_mat(
            "Gold_Trim", (0.86, 0.68, 0.20), roughness=0.24, metallic=0.86
        ),
        "water_lake": make_pbr_mat(
            "Water_Lotus_Lake", (0.09, 0.26, 0.23), roughness=0.07, coat_weight=0.90, coat_roughness=0.03
        ),
        "earth_plinth": make_pbr_mat(
            "Earth_Plinth", (0.34, 0.31, 0.26), roughness=0.85
        ),
        "grass_midsummer": make_pbr_mat(
            "Grass_Midsummer", (0.16, 0.34, 0.12), roughness=0.86, noise_scale=1.8, noise_strength=0.24
        ),
        "lotus_pad": make_pbr_mat(
            "Lotus_Leaf_Pad", (0.13, 0.36, 0.15), roughness=0.62, noise_scale=4.0, noise_strength=0.18
        ),
        "lotus_pink": make_pbr_mat(
            "Lotus_Bloom_Pink", (0.92, 0.48, 0.62), roughness=0.42
        ),
        "lotus_white": make_pbr_mat(
            "Lotus_Bloom_White", (0.95, 0.90, 0.88), roughness=0.40
        ),
        "willow_leaf": make_pbr_mat(
            "Willow_Foliage", (0.21, 0.42, 0.14), roughness=0.78, noise_scale=3.0, noise_strength=0.22
        ),
        "pine_leaf": make_pbr_mat(
            "Pine_Canopy", (0.09, 0.23, 0.10), roughness=0.84, noise_scale=3.0, noise_strength=0.18
        ),
        "bark_brown": make_pbr_mat(
            "Tree_Bark", (0.26, 0.19, 0.13), roughness=0.90
        ),
        "rock_taihu": make_pbr_mat(
            "Rock_Taihu", (0.46, 0.44, 0.41), roughness=0.78, noise_scale=3.2, noise_strength=0.22
        ),
        "distant_hills": make_pbr_mat(
            "Distant_Hills", (0.22, 0.32, 0.36), roughness=0.95
        ),
        "distant_ground": make_pbr_mat(
            "Distant_Ground", (0.24, 0.36, 0.26), roughness=0.94
        ),
    }
    mats["plaque_main"] = make_image_mat("Plaque_Quyuanfenghe", plaque_paths["plaque_quyuanfenghe.png"])
    mats["plaque_jinao"] = make_image_mat("Plaque_Jinao", plaque_paths["plaque_jinao.png"])
    mats["plaque_yudong"] = make_image_mat("Plaque_Yudong", plaque_paths["plaque_yudong.png"])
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

    def add_juanpeng_xieshan_roof(self, cx, cy, z_eave, w, d, h_roof, mk_main="roof_gray", mk_trim="glaze_green"):
        """Smooth curved Jiangnan-imperial Juanpeng Xieshan roof (no poking gable box)."""
        tiers = 7
        for ti in range(tiers):
            u0 = ti / tiers
            u1 = (ti + 1) / tiers
            # Concave eave curve + rounded Juanpeng ridge crest (no sharp peak)
            z0 = z_eave + h_roof * (math.sin(u0 * math.pi * 0.5) ** 1.15)
            z1 = z_eave + h_roof * (math.sin(u1 * math.pi * 0.5) ** 1.15)
            # X narrows toward ridge (Xieshan hipped slope), Y narrows to rounded Juanpeng top
            wx0 = (w * 0.5) * (1.0 - 0.36 * (u0 ** 1.05))
            wx1 = (w * 0.5) * (1.0 - 0.36 * (u1 ** 1.05))
            dy0 = (d * 0.5) * (1.0 - 0.84 * (u0 ** 0.92))
            dy1 = (d * 0.5) * (1.0 - 0.84 * (u1 ** 0.92))
            mk = mk_trim if ti == 0 and mk_trim else mk_main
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

        # Twin rounded Juanpeng parallel ridge lines (双元宝脊)
        w_top = w * 0.64
        d_top = d * 0.16
        z_top = z_eave + h_roof
        self.add_box((cx, cy - d_top * 0.42, z_top + 0.08), (w_top, 0.22, 0.20), mk_trim or mk_main)
        self.add_box((cx, cy + d_top * 0.42, z_top + 0.08), (w_top, 0.22, 0.20), mk_trim or mk_main)
        # Subtle decorative ridge end finials
        for sx in (-1.0, 1.0):
            self.add_box((cx + sx * w_top * 0.50, cy, z_top + 0.14), (0.28, d_top + 0.24, 0.26), mk_trim or mk_main)

    def add_square_pyramidal_roof(self, cx, cy, z_eave, size, h_roof, mk_main="glaze_green", mk_ridge="glaze_yellow"):
        """Curved square攒尖 roof for Yinlián Chánghóng pavilion."""
        tiers = 6
        for ti in range(tiers):
            u0 = ti / tiers
            u1 = (ti + 1) / tiers
            r0 = (size * 0.5) * ((1.0 - u0) ** 1.15) + 0.18 * u0
            r1 = (size * 0.5) * ((1.0 - u1) ** 1.15) + 0.18 * u1
            z0 = z_eave + h_roof * (u0 ** 1.25)
            z1 = z_eave + h_roof * (u1 ** 1.25)
            pb = [
                (cx - r0, cy - r0, z0 - 0.10),
                (cx + r0, cy - r0, z0 - 0.10),
                (cx + r0, cy + r0, z0 - 0.10),
                (cx - r0, cy + r0, z0 - 0.10),
            ]
            pt = [
                (cx - r1, cy - r1, z1),
                (cx + r1, cy - r1, z1),
                (cx + r1, cy + r1, z1),
                (cx - r1, cy + r1, z1),
            ]
            self.add_quad_prism(pb, pt, mk_main)
            # 4 corner yellow glazed ridges
            for sx in (-1.0, 1.0):
                for sy in (-1.0, 1.0):
                    p0 = Vector((cx + sx * r0, cy + sy * r0, z0 + 0.04))
                    p1 = Vector((cx + sx * r1, cy + sy * r1, z1 + 0.04))
                    perp = Vector((-sy, sx, 0.0)).normalized() * 0.11
                    up = Vector((0.0, 0.0, 0.16))
                    self.add_quad_prism(
                        [p0 - perp, p0 + perp, p1 + perp, p1 - perp],
                        [p0 - perp + up, p0 + perp + up, p1 + perp + up, p1 - perp + up],
                        mk_ridge,
                    )
        # Gilded finial
        self.add_cyl((cx, cy, z_eave + h_roof + 0.25), 0.34, 0.18, 0.42, 8, mk_ridge)
        self.add_ico((cx, cy, z_eave + h_roof + 0.66), 0.24, 1, "gold_trim", (1.0, 1.0, 1.3))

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


def create_uv_plaque(name, center, width, height, mat, facing="-Y", rot_z=0.0):
    """Create a crisp UV-mapped plaque mesh facing -Y (South) or +/-X (West/East) with gilt frame."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    hw, hh = width * 0.5, height * 0.5
    # Local quad facing -Y: x in [-hw, hw], z in [-hh, hh], y = 0
    v0 = bm.verts.new(Vector((-hw, 0.0, -hh)))
    v1 = bm.verts.new(Vector((hw, 0.0, -hh)))
    v2 = bm.verts.new(Vector((hw, 0.0, hh)))
    v3 = bm.verts.new(Vector((-hw, 0.0, hh)))
    f = bm.faces.new([v0, v1, v2, v3])
    uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for loop, uv in zip(f.loops, uvs):
        loop[uv_layer].uv = uv

    # Backing box behind plaque
    res = bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0.0, 0.06, 0.0)) @ Matrix.Diagonal((width + 0.12, 0.10, height + 0.12, 1.0)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = Vector(center)
    if facing == "-Y":
        obj.rotation_euler = (0.0, 0.0, rot_z)
    elif facing == "-X":
        obj.rotation_euler = (0.0, 0.0, -math.pi * 0.5 + rot_z)
    elif facing == "+X":
        obj.rotation_euler = (0.0, 0.0, math.pi * 0.5 + rot_z)
    return obj


# ---------------------------------------------------------------------------
# 4. Bounded Lotus Lake Basin, Stone Embankments & Su Causeway
# ---------------------------------------------------------------------------
def build_lake_and_islands(mats):
    g = MeshGroup("Quyuanfenghe_Lake_And_Islands", mats)

    # Razor-flat bounded museum plinth (112m x 92m, X in [-56, 56], Y in [-46, 46], z = -1.80 .. 0.0)
    g.add_box((0.0, 0.0, -1.35), (112.0, 92.0, 0.90), "earth_plinth")
    # Perimeter stone trim framing the bounded water plinth
    g.add_box((0.0, -46.0, -1.05), (112.4, 0.55, 1.50), "stone_bank")
    g.add_box((0.0, 46.0, -1.05), (112.4, 0.55, 1.50), "stone_bank")
    g.add_box((-56.0, 0.0, -1.05), (0.55, 92.4, 1.50), "stone_bank")
    g.add_box((56.0, 0.0, -1.05), (0.55, 92.4, 1.50), "stone_bank")

    # Vast reflective midsummer lotus lake surface at z = -0.35m (covering full interior)
    g.add_box((0.0, 0.0, -0.45), (111.4, 91.4, 0.20), "water_lake")

    def add_bank_block(cx, cy, wx, wy, h_top=0.45, grass=True):
        # Dressed-stone vertical revetment bank from lakebed (-1.10) up to h_top
        g.add_box((cx, cy, (-1.10 + h_top) * 0.5), (wx, wy, h_top + 1.10), "stone_bank")
        g.add_box((cx, cy, h_top + 0.04), (wx + 0.20, wy + 0.20, 0.10), "marble_aged")
        if grass:
            g.add_box((cx, cy, h_top + 0.11), (wx - 0.50, wy - 0.50, 0.08), "grass_midsummer")

    # 1) North-West Main Island (Quyuan Fenghe Palace Courtyard Peninsula: X in [-42, +8], Y in [+14, +43])
    add_bank_block(-17.0, 29.5, 50.0, 27.0, h_top=0.55, grass=True)
    # Southern waterside terrace projection directly under Main Hall (X in [-24, +2], Y in [+10.5, +17])
    add_bank_block(-11.0, 14.0, 26.0, 7.5, h_top=0.55, grass=False)
    g.add_box((-11.0, 14.0, 0.62), (25.2, 6.8, 0.08), "paving_gray")
    # Lakeside stone boat pier jutting gently into the lotus pond
    g.add_box((-11.0, 9.2, 0.10), (5.2, 2.8, 0.85), "marble_aged")
    g.add_box((-11.0, 8.2, -0.10), (5.2, 1.0, 0.45), "marble_white")

    # 2) West Willow-Lined Embankment ("Su Causeway / 苏堤春晓" & West Bridgehead: X in [-55, -28], Y in [-44, +26])
    add_bank_block(-45.5, -10.0, 20.5, 68.0, h_top=0.50, grass=True)
    # West bridgehead plaza jutting out to x = -28.0 at Y in [-18, +4]
    add_bank_block(-33.5, -7.0, 12.0, 20.0, h_top=0.52, grass=False)
    g.add_box((-33.5, -7.0, 0.58), (11.2, 19.0, 0.08), "paving_gray")
    # Curved stone pathway linking West bridgehead north to Quyuan Fenghe courtyard
    g.add_box((-36.5, 9.0, 0.58), (4.6, 20.0, 0.08), "paving_gray")
    g.add_box((-27.0, 20.0, 0.62), (16.0, 4.4, 0.08), "paving_gray")

    # 3) East Embankment & East Bridgehead ("玉蝀" Archway & "饮练长虹" Pavilion: X in [+28, +55], Y in [-44, +44])
    add_bank_block(45.0, 0.0, 21.0, 88.0, h_top=0.52, grass=True)
    # East bridgehead plaza jutting out to x = +28.0 at Y in [-19, +6]
    add_bank_block(33.5, -7.0, 12.0, 22.0, h_top=0.54, grass=False)
    g.add_box((33.5, -7.0, 0.60), (11.2, 21.0, 0.08), "paving_gray")

    # 4) Southern small lotus-viewing green islet / shore cape (bottom-right foreground accent)
    add_bank_block(26.0, -39.5, 22.0, 11.5, h_top=0.42, grass=True)
    add_bank_block(-28.0, -40.0, 20.0, 10.5, h_top=0.40, grass=True)

    # White-marble waterside balustrades along main hall front terrace
    for sx in (-1.0, 1.0):
        # Leave central 5.4m pier opening open
        x_start = -11.0 + sx * 2.8
        x_end = -11.0 + sx * 12.6
        xc = 0.5 * (x_start + x_end)
        wl = abs(x_end - x_start)
        g.add_box((xc, 10.55, 0.96), (wl, 0.24, 0.72), "marble_white")
        n_posts = 5
        for k in range(n_posts + 1):
            px = x_start + (x_end - x_start) * (k / n_posts)
            g.add_box((px, 10.55, 1.08), (0.30, 0.30, 0.96), "marble_white")
            g.add_ico((px, 10.55, 1.62), 0.11, 1, "marble_white")

    return g.finalize()


# ---------------------------------------------------------------------------
# 5. The Iconic Nine-Arch White-Marble Bridge (九孔石桥 / 金鳌玉蝀桥)
# ---------------------------------------------------------------------------
def build_nine_arch_bridge(mats):
    g = MeshGroup("Quyuanfenghe_Nine_Arch_Bridge", mats)

    # Spans East-West from x = -28.0 to x = +28.0 (total length = 56.0 m!) centered at y = -7.0
    YC = -7.0
    BRIDGE_W = 5.40
    HALF_W = BRIDGE_W * 0.5
    X_MIN, X_MAX = -28.0, 28.0
    TOTAL_L = X_MAX - X_MIN  # 56.0 m

    # Bridge vertical hump profile z_deck(x): rises gracefully from z=0.60 at ends to z=3.45 at center!
    def z_deck(x):
        u = max(-1.0, min(1.0, x / 28.0))
        return 0.62 + 2.85 * (math.cos(u * math.pi * 0.5) ** 1.35)

    # 9 Arches: center arch widest & tallest, symmetrically stepping down toward both ends
    # Arch spans: [4.2, 4.6, 5.0, 5.4, 6.2, 5.4, 5.0, 4.6, 4.2] (sum = 44.6m) + 10 piers (1.14m each -> 11.4m) = 56.0m!
    spans = [4.2, 4.6, 5.0, 5.4, 6.2, 5.4, 5.0, 4.6, 4.2]
    pier_w = (TOTAL_L - sum(spans)) / 10.0  # 1.14 m

    # Build 10 sturdy cut-stone piers with pointed boat-cutwaters dropping deep into lakebed (z = -1.20)
    x_cursor = X_MIN
    arch_centers = []
    for idx in range(10):
        px = x_cursor + pier_w * 0.5
        zd = z_deck(px)
        g.add_box((px, YC, (-1.20 + zd) * 0.5), (pier_w + 0.06, BRIDGE_W + 0.24, zd + 1.20), "marble_aged")
        # Pointed triangular cutwaters on north & south sides of each pier
        for sy in (-1.0, 1.0):
            g.add_cyl((px, YC + sy * (HALF_W + 0.24), -0.25), 0.52, 0.44, 1.65, 6, "marble_aged")
        x_cursor += pier_w
        if idx < 9:
            sp = spans[idx]
            arch_centers.append((x_cursor + sp * 0.5, sp))
            x_cursor += sp

    # Build 9 crisp semicircular stone arch vaults + spandrel walls up to z_deck(x)
    mi_white = g._mi("marble_white")
    mi_aged = g._mi("marble_aged")
    for ax, sp in arch_centers:
        r = sp * 0.5
        # Arch spring height rises gently with the bridge profile while keeping arches above water (-0.35m)
        z_crown_max = z_deck(ax) - 0.36
        z_spring = max(-0.22, z_crown_max - r * 0.78)
        arch_ry = max(0.75, z_crown_max - z_spring)
        segs = 12
        for i in range(segs):
            a0 = math.pi * (1.0 - i / segs)
            a1 = math.pi * (1.0 - (i + 1) / segs)
            x0 = ax + r * math.cos(a0)
            z0 = z_spring + arch_ry * math.sin(a0)
            x1 = ax + r * math.cos(a1)
            z1 = z_spring + arch_ry * math.sin(a1)
            zt0 = z_deck(x0)
            zt1 = z_deck(x1)

            # Solid arch spandrel wedge between x0 and x1
            vf0 = g.bm.verts.new(Vector((x0, YC - HALF_W, z0)))
            vf1 = g.bm.verts.new(Vector((x1, YC - HALF_W, z1)))
            vf2 = g.bm.verts.new(Vector((x1, YC - HALF_W, zt1)))
            vf3 = g.bm.verts.new(Vector((x0, YC - HALF_W, zt0)))

            vb0 = g.bm.verts.new(Vector((x0, YC + HALF_W, z0)))
            vb1 = g.bm.verts.new(Vector((x1, YC + HALF_W, z1)))
            vb2 = g.bm.verts.new(Vector((x1, YC + HALF_W, zt1)))
            vb3 = g.bm.verts.new(Vector((x0, YC + HALF_W, zt0)))

            for quad, mi in (
                ([vf0, vf1, vf2, vf3], mi_white),
                ([vb1, vb0, vb3, vb2], mi_white),
                ([vf3, vf2, vb2, vb3], mi_aged),
                ([vf1, vf0, vb0, vb1], mi_aged),
            ):
                try:
                    f = g.bm.faces.new(quad)
                    f.material_index = mi
                except ValueError:
                    pass

        # Protruding white-marble arch ring keystone at crown on both faces
        for sy in (-1.0, 1.0):
            g.add_box((ax, YC + sy * (HALF_W + 0.08), z_crown_max + 0.08), (0.48, 0.20, 0.44), "marble_white")

    # Continuous white-marble roadway cornice & carved balustrades along both north & south sides
    n_seg = 44
    for i in range(n_seg):
        x0 = X_MIN + TOTAL_L * (i / n_seg)
        x1 = X_MIN + TOTAL_L * ((i + 1) / n_seg)
        z0 = z_deck(x0)
        z1 = z_deck(x1)
        # Roadway stone deck top strip
        g.add_quad_prism(
            [(x0, YC - HALF_W, z0 - 0.06), (x1, YC - HALF_W, z1 - 0.06), (x1, YC + HALF_W, z1 - 0.06), (x0, YC + HALF_W, z0 - 0.06)],
            [(x0, YC - HALF_W, z0 + 0.08), (x1, YC - HALF_W, z1 + 0.08), (x1, YC + HALF_W, z1 + 0.08), (x0, YC + HALF_W, z0 + 0.08)],
            "marble_white",
        )
        # North & South white-marble railings
        for sy in (-1.0, 1.0):
            yr = YC + sy * (HALF_W - 0.16)
            # Lower plinth curb
            g.add_quad_prism(
                [(x0, yr - 0.14, z0), (x1, yr - 0.14, z1), (x1, yr + 0.14, z1), (x0, yr + 0.14, z0)],
                [(x0, yr - 0.14, z0 + 0.24), (x1, yr - 0.14, z1 + 0.24), (x1, yr + 0.14, z1 + 0.24), (x0, yr + 0.14, z0 + 0.24)],
                "marble_aged",
            )
            # Carved marble balustrade panel
            g.add_quad_prism(
                [(x0, yr - 0.09, z0 + 0.24), (x1, yr - 0.09, z1 + 0.24), (x1, yr + 0.09, z1 + 0.24), (x0, yr + 0.09, z0 + 0.24)],
                [(x0, yr - 0.09, z0 + 0.82), (x1, yr - 0.09, z1 + 0.82), (x1, yr + 0.09, z1 + 0.82), (x0, yr + 0.09, z0 + 0.82)],
                "marble_white",
            )
            # Top handrail
            g.add_quad_prism(
                [(x0, yr - 0.15, z0 + 0.82), (x1, yr - 0.15, z1 + 0.82), (x1, yr + 0.15, z1 + 0.82), (x0, yr + 0.15, z0 + 0.82)],
                [(x0, yr - 0.15, z0 + 0.96), (x1, yr - 0.15, z1 + 0.96), (x1, yr + 0.15, z1 + 0.96), (x0, yr + 0.15, z0 + 0.96)],
                "marble_white",
            )
            # Rhythmic carved Wangzhu posts (汉白玉望柱) every 2 segments
            if i % 2 == 0 or i == n_seg - 1:
                px = x0 if i % 2 == 0 else x1
                pz = z0 if i % 2 == 0 else z1
                g.add_box((px, yr, pz + 0.56), (0.28, 0.28, 1.12), "marble_white")
                g.add_ico((px, yr, pz + 1.22), 0.12, 1, "marble_white", (1.0, 1.0, 1.25))

    return g.finalize()


# ---------------------------------------------------------------------------
# 6. Main Hall 「曲院风荷」, Flanking Galleries, Bridge Archways & 「饮练长虹」 Pavilion
# ---------------------------------------------------------------------------
def build_architecture(mats):
    g = MeshGroup("Quyuanfenghe_Architecture", mats)
    plaques = []

    # =========================================================================
    # A. MAIN HALL: 5-Bay South-Facing Juanpeng Xieshan 「曲院风荷」正殿
    #    Centered at x = -11.0, y = 21.5, z_base = 0.62
    # =========================================================================
    MX, MY, MZ = -11.0, 21.5, 0.62
    MW, MD = 19.6, 10.6
    # White-marble stepped platform (height 0.95m)
    g.add_box((MX, MY, MZ + 0.48), (MW + 2.4, MD + 2.6, 0.96), "marble_aged")
    g.add_box((MX, MY, MZ + 0.96), (MW + 2.6, MD + 2.8, 0.12), "marble_white")
    Z_FL = MZ + 1.02  # 1.64 m
    # Front central 3-bay marble steps descending to lakeside plaza
    for st in range(5):
        g.add_box((MX, MY - MD * 0.5 - 1.55 - st * 0.34, MZ + (5 - st) * 0.10), (4.8, 0.38, (5 - st) * 0.20), "marble_white")
    for sx in (-2.6, 2.6):
        g.add_box((MX + sx, MY - MD * 0.5 - 2.20, MZ + 0.52), (0.36, 1.95, 1.04), "marble_aged")

    # Timber columns (6x4 grid forming 5 open bays with wrap-around verandah)
    COL_H = 4.35
    col_xs = [MX + MW * (-0.5 + i / 5.0) for i in range(6)]
    col_ys = [MY - MD * 0.5, MY - MD * 0.28, MY + MD * 0.28, MY + MD * 0.5]
    for cx in col_xs:
        for cy in (col_ys[0], col_ys[-1]):
            g.add_cyl((cx, cy, Z_FL + 0.14), 0.30, 0.26, 0.28, 10, "marble_white")
            g.add_cyl((cx, cy, Z_FL + COL_H * 0.5), 0.22, 0.20, COL_H, 10, "timber_red")
    for cy in col_ys[1:-1]:
        for cx in (col_xs[0], col_xs[-1]):
            g.add_cyl((cx, cy, Z_FL + 0.14), 0.30, 0.26, 0.28, 10, "marble_white")
            g.add_cyl((cx, cy, Z_FL + COL_H * 0.5), 0.22, 0.20, COL_H, 10, "timber_red")

    # Inner recessed hall walls (Jiangnan whitewashed walls + dark carved wooden lattice doors facing South)
    g.add_box((MX, MY + 0.4, Z_FL + COL_H * 0.48), (MW - 2.6, MD - 3.2, COL_H * 0.94), "wall_white")
    g.add_box((MX, MY - MD * 0.28, Z_FL + COL_H * 0.46), (MW - 3.2, 0.28, COL_H * 0.88), "timber_dark")
    # Decorative red timber verandah lintels & Qing polychrome eave frieze
    g.add_box((MX, MY, Z_FL + COL_H - 0.28), (MW + 0.3, MD + 0.3, 0.62), "eave_painted")

    # Curved Jiangnan-Imperial Gray Cylindrical-Tile Juanpeng Xieshan Roof with emerald-green trim
    Z_EAVE = Z_FL + COL_H  # 5.99 m
    g.add_juanpeng_xieshan_roof(MX, MY, Z_EAVE, MW + 2.8, MD + 2.8, 3.65, mk_main="roof_gray", mk_trim="glaze_green")

    # Unobstructed Qianlong right-to-left plaque 「荷風院曲」 mounted cleanly forward under south eave
    plaques.append(
        create_uv_plaque(
            "Plaque_Quyuanfenghe",
            (MX, MY - MD * 0.5 - 0.32, Z_EAVE - 0.86),
            3.15,
            0.96,
            mats["plaque_main"],
            facing="-Y",
        )
    )

    # =========================================================================
    # B. WEST LAKESIDE WATERSIDE PAVILION (水榭) & CURVED CORRIDOR (曲廊)
    #    Centered at x = -27.5, y = 21.5 -> connecting east to Main Hall!
    # =========================================================================
    WX, WY = -27.5, 21.5
    g.add_box((WX, WY, MZ + 0.36), (9.8, 8.2, 0.72), "marble_aged")
    for cx in (WX - 4.0, WX - 1.3, WX + 1.3, WX + 4.0):
        for cy in (WY - 3.1, WY + 3.1):
            g.add_cyl((cx, cy, MZ + 0.72 + 1.85), 0.18, 0.17, 3.70, 8, "timber_red")
    g.add_box((WX, WY + 0.4, MZ + 0.72 + 1.75), (6.6, 4.4, 3.40), "wall_white")
    g.add_box((WX, WY, MZ + 0.72 + 3.45), (8.4, 6.6, 0.48), "eave_painted")
    g.add_juanpeng_xieshan_roof(WX, WY, MZ + 4.42, 10.6, 8.6, 2.55, mk_main="roof_gray", mk_trim="glaze_green")

    # Connecting covered gallery (游廊) between Main Hall and West Pavilion (x = -22.8 .. -21.2)
    g.add_box((-21.9, 21.5, MZ + 0.30), (3.4, 3.2, 0.60), "marble_aged")
    for cx in (-22.9, -20.9):
        for cy in (20.2, 22.8):
            g.add_cyl((cx, cy, MZ + 0.60 + 1.55), 0.14, 0.13, 3.10, 8, "timber_red")
    g.add_juanpeng_xieshan_roof(-21.9, 21.5, MZ + 3.70, 4.6, 4.0, 1.35, mk_main="roof_gray", mk_trim="glaze_green")

    # North Rear Courtyard Hall (麴院后殿 / 5-bay serene northern backdrop hall at x = -11.0, y = 35.5)
    NX, NY = -11.0, 35.8
    g.add_box((NX, NY, MZ + 0.38), (17.2, 8.8, 0.76), "marble_aged")
    for i in range(6):
        cx = NX + 15.6 * (-0.5 + i / 5.0)
        for cy in (NY - 3.6, NY + 3.6):
            g.add_cyl((cx, cy, MZ + 0.76 + 1.95), 0.19, 0.18, 3.90, 8, "timber_red")
    g.add_box((NX, NY, MZ + 0.76 + 1.85), (14.4, 6.2, 3.70), "wall_white")
    g.add_box((NX, NY, MZ + 0.76 + 3.65), (16.0, 7.6, 0.50), "eave_painted")
    g.add_juanpeng_xieshan_roof(NX, NY, MZ + 4.66, 18.2, 9.6, 3.15, mk_main="roof_gray", mk_trim="glaze_green")

    # Low Jiangnan whitewashed garden wall with gray tile coping along north/east rear of peninsula
    g.add_box((-17.0, 42.2, MZ + 1.15), (47.0, 0.55, 2.30), "wall_white")
    g.add_box((-17.0, 42.2, MZ + 2.38), (47.4, 0.82, 0.24), "roof_gray")
    g.add_box((6.8, 30.0, MZ + 1.15), (0.55, 24.5, 2.30), "wall_white")
    g.add_box((6.8, 30.0, MZ + 2.38), (0.82, 24.9, 0.24), "roof_gray")

    # =========================================================================
    # C. IMPERIAL BRIDGEHEAD ARCHWAYS: West 「鼇金」 & East 「蝀玉」 (四柱三间牌楼)
    #    Centered on bridge axis y = -7.0 at x = -29.8 (West) & x = +29.8 (East)
    # =========================================================================
    def add_bridge_pailou(px, py, plaque_mat, plaque_name, facing_sign):
        z0 = 0.62
        # 4 white-marble drum-stone pillar bases
        ys = [py - 4.4, py - 1.9, py + 1.9, py + 4.4]
        for yk in ys:
            g.add_box((px, yk, z0 + 0.52), (0.88, 0.88, 1.04), "marble_white")
            # Tall crimson lacquered timber pillars
            h_col = 5.65 if abs(yk - py) < 2.2 else 4.55
            g.add_cyl((px, yk, z0 + 1.04 + h_col * 0.5), 0.24, 0.21, h_col, 10, "timber_red")
        # Horizontal polychrome beams & gilded lintels
        g.add_box((px, py, z0 + 5.75), (0.62, 4.10, 0.68), "eave_painted")
        for sgn in (-1.0, 1.0):
            g.add_box((px, py + sgn * 3.15, z0 + 4.75), (0.56, 2.75, 0.56), "eave_painted")
        # Tiered emerald-green & yellow glazed Pailou roofs (central high + 2 flanking)
        # Note: Pailou spans along Y, thin along X! Build custom 3-roofs along Y:
        # Central roof
        g.add_box((px, py, z0 + 6.50), (1.75, 4.70, 0.45), "glaze_green")
        g.add_box((px, py, z0 + 6.85), (1.10, 4.30, 0.36), "glaze_green")
        g.add_box((px, py, z0 + 7.12), (0.28, 4.50, 0.24), "glaze_yellow")
        # Flanking side roofs
        for sgn in (-1.0, 1.0):
            yc = py + sgn * 3.25
            g.add_box((px, yc, z0 + 5.38), (1.50, 2.95, 0.38), "glaze_green")
            g.add_box((px, yc, z0 + 5.68), (0.95, 2.65, 0.30), "glaze_green")
            g.add_box((px, yc, z0 + 5.92), (0.24, 2.85, 0.20), "glaze_yellow")

        # Plaque mounted cleanly on both West and East faces of central Pailou bay
        face_str = "-X" if facing_sign < 0 else "+X"
        plaques.append(
            create_uv_plaque(
                plaque_name,
                (px + facing_sign * 0.42, py, z0 + 5.75),
                1.65,
                0.72,
                plaque_mat,
                facing=face_str,
            )
        )

    add_bridge_pailou(-29.8, -7.0, mats["plaque_jinao"], "Plaque_Jinao", -1.0)
    add_bridge_pailou(29.8, -7.0, mats["plaque_yudong"], "Plaque_Yudong", -1.0)

    # =========================================================================
    # D. EAST EMBANKMENT DOUBLE-EAVE SQUARE PAVILION: 「饮练长虹」 (四方重檐攒尖亭)
    #    Centered at x = 40.5, y = 4.5 overlooking the east end of the Nine-Arch Bridge
    # =========================================================================
    PX, PY, PZ = 40.5, 4.5, 0.62
    g.add_box((PX, PY, PZ + 0.42), (9.6, 9.6, 0.84), "marble_aged")
    g.add_box((PX, PY, PZ + 0.88), (9.8, 9.8, 0.12), "marble_white")
    Z_PF = PZ + 0.94
    # 12 crimson columns (4x4 perimeter)
    for ix in (-3.6, -1.2, 1.2, 3.6):
        for iy in (-3.6, -1.2, 1.2, 3.6):
            if abs(ix) > 2.0 or abs(iy) > 2.0:
                g.add_cyl((PX + ix, PY + iy, Z_PF + 1.95), 0.20, 0.18, 3.90, 8, "timber_red")
    g.add_box((PX, PY, Z_PF + 3.70), (7.6, 7.6, 0.55), "eave_painted")
    # Lower eave skirt
    g.add_quad_prism(
        [(PX - 5.2, PY - 5.2, Z_PF + 3.85), (PX + 5.2, PY - 5.2, Z_PF + 3.85), (PX + 5.2, PY + 5.2, Z_PF + 3.85), (PX - 5.2, PY + 5.2, Z_PF + 3.85)],
        [(PX - 3.3, PY - 3.3, Z_PF + 5.15), (PX + 3.3, PY - 3.3, Z_PF + 5.15), (PX + 3.3, PY + 3.3, Z_PF + 5.15), (PX - 3.3, PY + 3.3, Z_PF + 5.15)],
        "glaze_green",
    )
    # Upper clerestory drum & crimson pillars
    g.add_box((PX, PY, Z_PF + 5.75), (5.6, 5.6, 1.35), "timber_red")
    g.add_box((PX, PY, Z_PF + 6.38), (5.9, 5.9, 0.42), "eave_painted")
    # Upper curved square glazed pyramidal roof with yellow ridges & gilded Baoding finial
    g.add_square_pyramidal_roof(PX, PY, Z_PF + 6.55, 7.8, 3.60, mk_main="glaze_green", mk_ridge="glaze_yellow")

    # Small lakeside viewing pavilion on southern east bank (x = 42.5, y = -22.5)
    SX, SY = 42.5, -22.5
    g.add_box((SX, SY, PZ + 0.30), (6.4, 6.4, 0.60), "marble_aged")
    for ix in (-2.3, 2.3):
        for iy in (-2.3, 2.3):
            g.add_cyl((SX + ix, SY + iy, PZ + 0.60 + 1.65), 0.16, 0.15, 3.30, 8, "timber_red")
    g.add_box((SX, SY, PZ + 3.70), (5.0, 5.0, 0.40), "eave_painted")
    g.add_square_pyramidal_roof(SX, SY, PZ + 3.90, 6.8, 2.75, mk_main="roof_gray", mk_ridge="glaze_green")

    return g.finalize(), plaques


# ---------------------------------------------------------------------------
# 7. Midsummer Lotus Pond (Pads & Pink/White Blossoms), Weeping Willows & Pines
# ---------------------------------------------------------------------------
def build_lotus_and_landscape(mats):
    g = MeshGroup("Quyuanfenghe_Lotus_And_Trees", mats)
    rng = random.Random(1744)

    # 7A. Lush Midsummer Lotus Patches (接天莲叶 + 粉白荷花) floating at z = -0.31m
    # Keep a clean reflective water channel right around the bridge arches (y in [-11.5, -2.5])
    lotus_clusters = [
        # North-central bay directly in front of Main Hall 「曲院风荷」!
        (-22.0, 4.0, 5.5, 22),
        (-13.0, 3.0, 6.2, 26),
        (-2.0, 5.0, 6.8, 28),
        (10.0, 7.5, 7.2, 30),
        (20.0, 9.0, 6.5, 26),
        (17.0, 21.0, 7.5, 30),
        (24.0, 32.0, 7.0, 24),
        # South bay in foreground below the Nine-Arch Bridge!
        (-21.0, -19.5, 6.8, 28),
        (-9.0, -23.5, 7.5, 32),
        (4.5, -21.0, 7.2, 30),
        (17.5, -23.5, 6.8, 28),
        (-12.0, -35.0, 6.5, 24),
        (6.0, -34.0, 7.0, 26),
    ]
    placed_pads = []
    for cx, cy, rad, count in lotus_clusters:
        for k in range(count):
            ang = rng.uniform(0.0, 2.0 * math.pi)
            dist = rad * math.sqrt(rng.uniform(0.05, 1.0))
            lx = cx + dist * math.cos(ang)
            ly = cy + dist * math.sin(ang)
            # Keep strictly inside water boundaries
            if lx < -26.5 or lx > 26.5 or ly < -41.5 or ly > 40.5:
                continue
            if -11.0 < ly < -3.0:  # keep arch reflection strip clean
                continue
            if lx < 8.8 and ly > 9.2:  # keep main hall island bank clean
                continue
            pad_r = rng.uniform(0.55, 0.96)
            # Enforce non-overlapping spacing so zero coplanar Cycles Z-fighting occurs
            if any(math.hypot(lx - px, ly - py) < (pad_r + pr + 0.14) for px, py, pr in placed_pads):
                continue
            placed_pads.append((lx, ly, pad_r))
            pad_z = -0.315 + (len(placed_pads) % 9) * 0.004
            g.add_cyl((lx, ly, pad_z), pad_r, pad_r, 0.036, 7, "lotus_pad")
            # Add blooming pink or white lotus flower on ~38% of pads
            if rng.random() < 0.38:
                bloom_mk = "lotus_pink" if rng.random() < 0.72 else "lotus_white"
                bx = lx + rng.uniform(-0.25, 0.25)
                by = ly + rng.uniform(-0.25, 0.25)
                bh = rng.uniform(0.32, 0.56)
                g.add_ico((bx, by, -0.30 + bh), rng.uniform(0.20, 0.30), 1, bloom_mk, (1.0, 1.0, 1.15))

    # 7B. Graceful Weeping Willows (垂柳) along Su Causeway (West Bank) & East Bank
    def add_willow(x, y, z0, h=8.2, scale=1.0):
        # Slightly leaning trunk
        g.add_cyl((x, y, z0 + h * 0.28), 0.26 * scale, 0.16 * scale, h * 0.56, 7, "bark_brown", rot_y=0.08)
        # Drooping cascading willow crown
        g.add_ico((x, y, z0 + h * 0.72), 2.85 * scale, 1, "willow_leaf", (1.12, 1.08, 0.92))
        g.add_ico((x + 1.1 * scale, y - 0.8 * scale, z0 + h * 0.55), 1.95 * scale, 1, "willow_leaf", (0.95, 0.95, 1.25))
        g.add_ico((x - 1.0 * scale, y + 0.7 * scale, z0 + h * 0.56), 1.85 * scale, 1, "willow_leaf", (0.95, 0.95, 1.22))

    def add_pine(x, y, z0, h=9.4, scale=1.0):
        g.add_cyl((x, y, z0 + h * 0.35), 0.28 * scale, 0.17 * scale, h * 0.70, 7, "bark_brown")
        for dx, dy, dz, r, rz in [
            (0.0, 0.0, h * 0.62, 2.55 * scale, 0.82 * scale),
            (0.7 * scale, 0.3 * scale, h * 0.80, 2.05 * scale, 0.72 * scale),
            (-0.6 * scale, -0.4 * scale, h * 0.88, 1.85 * scale, 0.68 * scale),
            (0.05 * scale, 0.05 * scale, h * 0.99, 1.50 * scale, 0.58 * scale),
        ]:
            g.add_ico((x + dx, y + dy, z0 + dz), r, 1, "pine_leaf", (1.0, 1.0, rz / r))

    willow_spots = [
        # West Su Causeway weeping willows
        (-41.0, -32.0, 0.55, 8.6, 1.08),
        (-43.5, -19.5, 0.55, 8.8, 1.12),
        (-45.5, 4.5, 0.55, 9.0, 1.15),
        (-44.0, 17.5, 0.55, 8.2, 1.02),
        (-36.0, 14.0, 0.55, 7.6, 0.94),
        # East Embankment willows framing Yinlian Changhong & bridge
        (39.5, 22.0, 0.58, 9.2, 1.15),
        (46.0, 35.0, 0.58, 8.8, 1.08),
        (47.0, 13.5, 0.58, 8.5, 1.05),
        (47.5, -11.5, 0.58, 8.4, 1.04),
        (37.5, -33.5, 0.55, 8.0, 0.98),
        # Main hall peninsula lakeside willow accent (East edge of peninsula)
        (4.5, 19.5, 0.60, 8.4, 1.05),
    ]
    for x, y, z0, h, s in willow_spots:
        add_willow(x, y, z0, h, s)

    pine_spots = [
        # Framing behind Main Hall 「曲院风荷」 & North rear court
        (-34.0, 34.0, 0.60, 9.8, 1.12),
        (-24.0, 38.0, 0.60, 10.4, 1.18),
        (1.0, 36.5, 0.60, 10.2, 1.15),
        (3.5, 28.5, 0.60, 9.0, 1.04),
        # East & West deep groves
        (48.0, 27.0, 0.58, 9.8, 1.12),
        (48.5, -2.5, 0.58, 9.4, 1.08),
        (49.0, -32.0, 0.58, 9.2, 1.05),
        (-49.5, -26.0, 0.55, 9.2, 1.06),
        (-49.0, -4.0, 0.55, 9.6, 1.10),
        (-31.0, -39.0, 0.45, 7.8, 0.92),
    ]
    for x, y, z0, h, s in pine_spots:
        add_pine(x, y, z0, h, s)

    # Taihu garden rockeries flanking Main Hall waterside terrace & Yinlian Changhong
    rocks = [
        (-25.5, 14.0, 1.15, 1.55),
        (2.8, 14.5, 1.20, 1.65),
        (35.0, 11.5, 1.10, 1.50),
        (35.5, -16.5, 1.05, 1.40),
        (-36.5, -17.0, 1.05, 1.45),
    ]
    for rx, ry, rz, rr in rocks:
        g.add_ico((rx, ry, rz), rr, 1, "rock_taihu", (1.25, 0.90, 0.92))
        g.add_ico((rx + 1.2, ry - 0.6, rz * 0.72), rr * 0.66, 1, "rock_taihu", (1.1, 0.95, 0.80))

    return g.finalize()


# ---------------------------------------------------------------------------
# 8. Distant Backdrop (ONLY for Hero Render, Removed BEFORE Studio Views & Excluded from GLB)
# ---------------------------------------------------------------------------
def build_hero_backdrop(mats):
    g = MeshGroup("Hero_Distant_Backdrop", mats)
    g.add_box((0.0, 80.0, -1.95), (1000.0, 1000.0, 0.20), "distant_ground")
    hills = [
        (-220.0, 320.0, -6.0, 230.0, 100.0, 36.0, -0.35),
        (20.0, 390.0, -6.0, 260.0, 110.0, 42.0, 0.10),
        (270.0, 330.0, -6.0, 220.0, 95.0, 32.0, 0.35),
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
# 9. Cameras, Lighting, GLB Export & Rendering
# ---------------------------------------------------------------------------
def setup_cycles(samples=44):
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
    world = bpy.data.worlds.new("Midsummer_Golden_Sky")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_disc = True
    sky.sun_elevation = math.radians(17.0)
    # Warm Southeast-South sunlight casting crisp reflections across lotus pond & Nine-Arch Bridge
    sky.sun_rotation = math.radians(228.0)
    sky.air_density = 1.2
    sky.aerosol_density = 1.15
    sky.ozone_density = 1.3
    bg.inputs["Strength"].default_value = 0.16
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
    sun_obj.rotation_euler = (math.radians(46.0), math.radians(14.0), math.radians(38.0))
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
    plaque_paths = generate_plaque_textures()
    mats = build_materials(plaque_paths)

    build_lake_and_islands(mats)
    build_nine_arch_bridge(mats)
    build_architecture(mats)
    build_lotus_and_landscape(mats)

    # Export clean bounded diorama GLB BEFORE adding distant hero backdrop
    export_glb()

    # Hero Render (2940x1912) from South-Southeast elevated 3/4 view:
    # Frames foreground lotus pond -> full Nine-Arch Bridge + West「鼇金」& East「蝀玉」archways ->
    # East double-eave「饮练长虹」pavilion -> North-West Main Hall「曲院风荷」with clear 「荷風院曲」 plaque!
    backdrop = build_hero_backdrop(mats)
    setup_cycles(samples=42)
    setup_hero_world()

    scene = bpy.context.scene
    scene.render.resolution_x = 2940
    scene.render.resolution_y = 1912
    scene.render.resolution_percentage = 100

    # Camera offset: loc=(28.0, -76.0, 29.0) -> target=(-4.0, 2.0, 3.2)
    cam_hero = add_camera("Cam_Hero", (30.0, -88.0, 34.0), (3.0, 4.0, 3.0), lens=33.0)
    scene.camera = cam_hero
    tmp_hero = RENDERS_DIR / "_tmp_hero.png"
    scene.render.filepath = str(tmp_hero)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_hero, RENDERS_DIR / "quyuanfenghe-hero.webp", quality=90)

    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))

    # Studio Orthographic & Oblique Renders on exact #F2EFE9 warm ivory
    bpy.data.objects.remove(backdrop, do_unlink=True)
    setup_studio_world()
    setup_cycles(samples=32)
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1200

    # 1) Front (from South looking North: full Nine-Arch Bridge in front of Main Hall & East Pavilion)
    cam_front = add_camera("Cam_Front", (0.0, -140.0, 7.5), (0.0, 0.0, 5.5), ortho_scale=126.0)
    scene.camera = cam_front
    tmp_front = RENDERS_DIR / "_tmp_front.png"
    scene.render.filepath = str(tmp_front)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_front, RENDERS_DIR / "quyuanfenghe-front.webp", quality=88, bg_rgb=(242, 239, 233))

    # 2) Side (from East looking West)
    cam_side = add_camera("Cam_Side", (140.0, 0.0, 7.5), (0.0, 0.0, 5.5), ortho_scale=112.0)
    scene.camera = cam_side
    tmp_side = RENDERS_DIR / "_tmp_side.png"
    scene.render.filepath = str(tmp_side)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_side, RENDERS_DIR / "quyuanfenghe-side.webp", quality=88, bg_rgb=(242, 239, 233))

    # 3) Oblique 3/4 studio maquette
    cam_obl = add_camera("Cam_Oblique", (64.0, -84.0, 62.0), (-2.0, 0.0, 2.5), ortho_scale=136.0)
    scene.camera = cam_obl
    tmp_obl = RENDERS_DIR / "_tmp_oblique.png"
    scene.render.filepath = str(tmp_obl)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_obl, RENDERS_DIR / "quyuanfenghe-oblique.webp", quality=88, bg_rgb=(242, 239, 233))

    print("[DONE] Quyuanfenghe 3D assets rendered successfully!")


if __name__ == "__main__":
    main()
