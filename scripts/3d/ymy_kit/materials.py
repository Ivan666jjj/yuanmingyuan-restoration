"""
Standard scene reset, procedural PBR materials, and traditional calligraphy plaques
for Qing-dynasty Yuanmingyuan architectural restorations (Blender 4.x / 5.x).
"""

import subprocess
from pathlib import Path

import bpy


def clear_scene():
    """Reset the active Blender file to a clean empty scene."""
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
    """Create a Principled BSDF material with optional procedural noise variation."""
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


def make_image_mat(name, image_path, roughness=0.28):
    """Create a packed image-texture material (safe for standalone GLB export)."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex = nt.nodes.new("ShaderNodeTexImage")
    img = bpy.data.images.load(str(image_path))
    img.pack()
    tex.image = img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = roughness
    return mat


def generate_plaque_texture(out_path, chars_rtl, size=(1080, 270)):
    """
    Render a traditional deep-indigo and gold calligraphy plaque PNG using Pillow.
    `chars_rtl` should list characters in visual left-to-right order (i.e. traditional
    right-to-left reading order, e.g. ["春", "家", "一", "地", "天"]).
    """
    out_p = Path(out_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    w, h = int(size[0]), int(size[1])
    code = f"""
import os
from PIL import Image, ImageDraw, ImageFont

w, h = {w}, {h}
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
        font = ImageFont.truetype(fp, int(h * 0.54), index=idx)
        break
if font is None:
    font = ImageFont.load_default()

chars = {list(chars_rtl)!r}
pad_x = max(72, w // 10)
span = max(1, w - 2 * pad_x)
cy = h // 2 + 6
n = max(1, len(chars))
for i, ch in enumerate(chars):
    cx = w // 2 if n == 1 else pad_x + span * i / (n - 1)
    bb = draw.textbbox((0, 0), ch, font=font, stroke_width=2)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    draw.text(
        (cx - tw / 2 - bb[0], cy - th / 2 - bb[1]),
        ch,
        font=font,
        fill=(244, 206, 110),
        stroke_width=2,
        stroke_fill=(226, 182, 82),
    )

sc = w // 2
draw.rectangle([sc - 14, 34, sc + 14, 62], fill=(180, 36, 26))
im.save({str(out_p)!r})
"""
    subprocess.run(["python3", "-c", code], check=True)
    return out_p


def build_standard_palette(plaque_path=None):
    """Return the standard Yuanmingyuan Qing-dynasty architectural PBR material dict."""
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
        "timber_red": make_pbr_mat("Timber_Imperial_Red", (0.48, 0.10, 0.08), roughness=0.42),
        "timber_lattice": make_pbr_mat("Timber_Lattice_Dark", (0.26, 0.10, 0.07), roughness=0.52),
        "eave_painted": make_pbr_mat("Eave_Qing_Polychrome", (0.11, 0.27, 0.29), roughness=0.44),
        "glaze_yellow": make_pbr_mat(
            "Glaze_Imperial_Yellow", (0.78, 0.55, 0.09), roughness=0.20, coat_weight=0.72, coat_roughness=0.08
        ),
        "glaze_green": make_pbr_mat(
            "Glaze_Emerald_Green", (0.10, 0.37, 0.22), roughness=0.22, coat_weight=0.68, coat_roughness=0.09
        ),
        "glaze_blue": make_pbr_mat(
            "Glaze_Peacock_Blue", (0.10, 0.30, 0.46), roughness=0.22, coat_weight=0.68, coat_roughness=0.09
        ),
        "roof_gray": make_pbr_mat(
            "Roof_Gray_Tile", (0.17, 0.19, 0.21), roughness=0.48, noise_scale=6.0, noise_strength=0.16
        ),
        "glaze_yellow_rib": make_pbr_mat(
            "Glaze_Imperial_Yellow_Rib", (0.50, 0.34, 0.05), roughness=0.34
        ),
        "glaze_green_rib": make_pbr_mat(
            "Glaze_Emerald_Green_Rib", (0.05, 0.22, 0.12), roughness=0.36
        ),
        "glaze_blue_rib": make_pbr_mat(
            "Glaze_Peacock_Blue_Rib", (0.05, 0.18, 0.28), roughness=0.36
        ),
        "roof_gray_rib": make_pbr_mat(
            "Roof_Gray_Tile_Rib", (0.09, 0.10, 0.12), roughness=0.54
        ),
        "bronze_gold": make_pbr_mat("Gilded_Bronze", (0.76, 0.57, 0.20), roughness=0.28, metallic=0.86),
        "water_lake": make_pbr_mat(
            "Water_Lake", (0.10, 0.28, 0.27), roughness=0.06, coat_weight=0.92, coat_roughness=0.03
        ),
        "grass": make_pbr_mat("Grass_Ground", (0.20, 0.38, 0.14), roughness=0.86, noise_scale=1.8, noise_strength=0.24),
        "pine_leaf": make_pbr_mat("Pine_Canopy", (0.09, 0.23, 0.10), roughness=0.84, noise_scale=3.0, noise_strength=0.18),
        "willow_leaf": make_pbr_mat(
            "Willow_Foliage", (0.26, 0.45, 0.16), roughness=0.78, noise_scale=2.8, noise_strength=0.22
        ),
        "ginkgo_autumn": make_pbr_mat(
            "Ginkgo_Autumn", (0.85, 0.62, 0.12), roughness=0.72, noise_scale=3.5, noise_strength=0.18
        ),
        "bark_brown": make_pbr_mat("Tree_Bark", (0.26, 0.19, 0.13), roughness=0.90),
        "rock_taihu": make_pbr_mat(
            "Rock_Taihu", (0.46, 0.44, 0.41), roughness=0.78, noise_scale=3.2, noise_strength=0.22
        ),
    }
    if plaque_path is not None:
        mats["plaque_main"] = make_image_mat("Plaque_Main", plaque_path)
    return mats
