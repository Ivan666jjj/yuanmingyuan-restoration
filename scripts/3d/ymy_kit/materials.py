"""
Standard scene reset, glTF-native PBR materials (backed by ymy_kit/textures/),
and traditional calligraphy plaques for Qing-dynasty Yuanmingyuan restorations.
"""

import subprocess
from pathlib import Path

import bpy

from .photoreal import make_solid_pbr_mat, make_textured_pbr_mat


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
    """Create a glTF-native Principled BSDF material (drops unexportable procedural noise)."""
    return make_solid_pbr_mat(
        name,
        color,
        roughness=roughness,
        metallic=metallic,
        coat_weight=coat_weight,
        coat_roughness=coat_roughness,
    )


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
    """Return the standard glTF-native PBR Yuanmingyuan Qing-dynasty material dict."""
    mats = {
        "marble_white": make_textured_pbr_mat(
            "Marble_White", "marble_white", rough=0.44, normal_strength=0.90
        ),
        "marble_aged": make_textured_pbr_mat(
            "Marble_Aged", "marble_aged", rough=0.52, normal_strength=1.05
        ),
        "stone_bank": make_textured_pbr_mat(
            "Stone_Revetment", "stone_revetment", rough=0.76, normal_strength=1.25
        ),
        "brick_gray": make_textured_pbr_mat(
            "Brick_Gray", "gray_brick_wall", rough=0.80, normal_strength=1.05
        ),
        "paving_court": make_textured_pbr_mat(
            "Paving_Courtyard_Brick", "courtyard_brick", rough=0.78, normal_strength=1.15
        ),
        "paving_path": make_textured_pbr_mat(
            "Paving_Imperial_Path", "imperial_road", rough=0.66, normal_strength=1.05
        ),
        "wall_palace_red": make_textured_pbr_mat(
            "Wall_Palace_Red", "palace_wall_red", rough=0.82, normal_strength=0.95
        ),
        "wall_white": make_textured_pbr_mat(
            "Wall_Plaster_Warm", "wall_plaster_warm", rough=0.80, normal_strength=0.85
        ),
        "timber_red": make_textured_pbr_mat(
            "Timber_Imperial_Red", "crimson_lacquer", rough=0.34, normal_strength=0.60, coat_weight=0.22
        ),
        "timber_lattice": make_textured_pbr_mat(
            "Timber_Lattice_Dark", "dark_timber", rough=0.44, normal_strength=0.65, coat_weight=0.12
        ),
        "eave_painted": make_solid_pbr_mat("Eave_Qing_Polychrome", (0.09, 0.23, 0.24), roughness=0.48),
        "hexi_beam": make_textured_pbr_mat(
            "Eave_Hexi_Band", "hexi_beam_band", rough=0.44, metallic=0.10,
            has_rough=False, has_normal=False, single_albedo_file="hexi_beam_band_alb.jpg"
        ),
        "glaze_yellow": make_textured_pbr_mat(
            "Glaze_Imperial_Yellow", "glaze_yellow_tile", rough=0.24, normal_strength=1.25, coat_weight=0.65, coat_roughness=0.09
        ),
        "glaze_green": make_textured_pbr_mat(
            "Glaze_Emerald_Green", "glaze_green_tile", rough=0.25, normal_strength=1.25, coat_weight=0.62, coat_roughness=0.10
        ),
        "glaze_blue": make_textured_pbr_mat(
            "Glaze_Peacock_Blue", "glaze_blue_tile", rough=0.25, normal_strength=1.25, coat_weight=0.62, coat_roughness=0.10
        ),
        "roof_gray": make_textured_pbr_mat(
            "Roof_Gray_Tile", "roof_gray_tile", rough=0.50, normal_strength=1.30
        ),
        "glaze_yellow_rib": make_textured_pbr_mat(
            "Glaze_Imperial_Yellow_Rib", "glaze_yellow_tile", rough=0.30, normal_strength=1.20, tint=(0.76, 0.72, 0.65)
        ),
        "glaze_green_rib": make_textured_pbr_mat(
            "Glaze_Emerald_Green_Rib", "glaze_green_tile", rough=0.32, normal_strength=1.20, tint=(0.72, 0.76, 0.74)
        ),
        "glaze_blue_rib": make_textured_pbr_mat(
            "Glaze_Peacock_Blue_Rib", "glaze_blue_tile", rough=0.32, normal_strength=1.20, tint=(0.72, 0.74, 0.78)
        ),
        "roof_gray_rib": make_textured_pbr_mat(
            "Roof_Gray_Tile_Rib", "roof_gray_tile", rough=0.56, normal_strength=1.25, tint=(0.72, 0.73, 0.76)
        ),
        "bronze_gold": make_solid_pbr_mat("Gilded_Bronze", (0.76, 0.56, 0.16), roughness=0.25, metallic=0.88),
        "bronze_patina": make_textured_pbr_mat(
            "Sculpture_Bronze", "bronze_patina", rough=0.36, metallic=0.82, normal_strength=1.0
        ),
        "window_paper": make_solid_pbr_mat("WindowPaper", (0.74, 0.70, 0.60), roughness=0.82),
        "dark_in": make_solid_pbr_mat("Interior_Shadow", (0.04, 0.035, 0.032), roughness=0.94),
        "water_lake": make_solid_pbr_mat(
            "Water_Lake", (0.06, 0.21, 0.21), roughness=0.06, coat_weight=0.92, coat_roughness=0.03, specular=0.78
        ),
        "grass": make_textured_pbr_mat(
            "Grass_Ground", "grass_ground", rough=0.90, normal_strength=1.05
        ),
        "pine_leaf": make_textured_pbr_mat(
            "Pine_Canopy", "pine_bough", rough=0.84, normal_strength=1.0, alpha_clip=True, double_sided=True
        ),
        "willow_leaf": make_textured_pbr_mat(
            "Willow_Foliage", "willow_bough", rough=0.82, normal_strength=0.90, alpha_clip=True, double_sided=True
        ),
        "ginkgo_autumn": make_textured_pbr_mat(
            "Ginkgo_Autumn", "ginkgo_bough", rough=0.78, normal_strength=0.90, alpha_clip=True, double_sided=True
        ),
        "bark_brown": make_textured_pbr_mat(
            "Tree_Bark", "tree_bark", rough=0.92, normal_strength=1.35, has_rough=False
        ),
        "rock_taihu": make_textured_pbr_mat(
            "Rock_Taihu", "rock_taihu", rough=0.82, normal_strength=1.40
        ),
    }
    if plaque_path is not None:
        mats["plaque_main"] = make_image_mat("Plaque_Main", plaque_path)
    return mats
