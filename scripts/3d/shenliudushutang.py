#!/usr/bin/env python3
"""
深柳读书堂（shenliudushutang）Blender 5.3.1 参数化建模脚本。

考据依据（公开文献整理，不上传版权图版）：
- 位于圆明园澡身浴德景区望瀛洲之西，为康熙朝旧构、雍正四年（1726）御题“深柳读书堂”匾，
  后为廓然大公（双鹤斋）前身。
- 主体为南向三间书堂正殿，前后出廊，青灰布瓦歇山顶配翠绿琉璃剪边，东西配厢房与曲廊相属；
  南临溪流，设单孔汉白玉石拱桥，四周叠太湖石、广植垂柳古松。

Usage:
  /snap/bin/blender --background --python scripts/3d/shenliudushutang.py
"""

import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[1]
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from ymy_kit import (
    MeshGroup,
    add_camera,
    build_standard_palette,
    clear_scene,
    export_glb,
    generate_plaque_texture,
    make_pbr_mat,
    render_standard_views,
)


def add_plaque_board(name, center, width, height, mats, mat_key="plaque_main", rot_z=0.0):
    """Add a UV-mapped imperial plaque board facing south (-Y when rot_z=0)."""
    cx, cy, cz = center
    hw, hh = width * 0.5, height * 0.5
    thick = 0.08

    # Frame box
    frame = MeshGroup(f"{name}_Frame", mats)
    frame.add_box((cx, cy, cz), (width + 0.16, thick, height + 0.14), "bronze_gold", rot_z=rot_z)
    frame.finalize()

    # Front UV quad facing -Y
    cos_r = math.cos(rot_z)
    sin_r = math.sin(rot_z)

    def W(lx, ly, lz):
        return Vector((cx + lx * cos_r - ly * sin_r, cy + lx * sin_r + ly * cos_r, cz + lz))

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    y_front = -thick * 0.5 - 0.012
    v0 = bm.verts.new(W(-hw, y_front, -hh))
    v1 = bm.verts.new(W(hw, y_front, -hh))
    v2 = bm.verts.new(W(hw, y_front, hh))
    v3 = bm.verts.new(W(-hw, y_front, hh))
    f = bm.faces.new([v0, v1, v2, v3])
    uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for loop, uv in zip(f.loops, uvs):
        loop[uv_layer].uv = uv
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mats[mat_key])
    return obj


def add_rockery_mound(grp, cx, cy, z0, sx, sy, h, seed_pts):
    """Build layered Taihu rockery clusters."""
    for ox, oy, oz, r, sc in seed_pts:
        grp.add_sphere(
            (cx + ox * sx, cy + oy * sy, z0 + oz * h),
            r,
            sc,
            "rock_taihu",
            seg=8,
            ring=6,
        )


def add_weeping_willow(grp, x, y, z0, h=6.4, r=2.0):
    """Build a stylized Qing garden weeping willow with soft layered foliage clusters."""
    grp.add_cylinder((x, y, z0 + h * 0.28), 0.16, h * 0.56, "bark_brown", segments=7)
    grp.add_sphere((x, y, z0 + h * 0.72), r * 0.90, (1.12, 1.05, 0.72), "willow_leaf", seg=10, ring=7)
    for k in range(5):
        ang = k * (math.pi * 2.0 / 5.0) + 0.35
        ox = math.cos(ang) * r * 0.58
        oy = math.sin(ang) * r * 0.58
        grp.add_sphere((x + ox, y + oy, z0 + h * 0.62), r * 0.52, (0.95, 0.95, 0.88), "willow_leaf", seg=8, ring=6)


def build_scene(mats):
    # 1. Bounded island terrain, winding stream & banks
    env = MeshGroup("SLDST_Island_Water", mats)
    # Water basin (bounded rectangle, no infinite plane)
    env.add_box((0.0, 0.0, -0.35), (66.0, 62.0, 0.50), "water_lake")
    # Main north/central wooded island for the study courtyard
    env.add_box((1.5, 6.0, -0.02), (44.0, 34.0, 0.58), "grass")
    # Southern opposite stream bank path
    env.add_box((-2.0, -21.5, -0.05), (48.0, 11.0, 0.52), "grass")
    # Revetment stone embankments along main island south & west shore
    env.add_box((1.5, -11.3, 0.03), (44.2, 0.95, 0.66), "stone_bank")
    env.add_box((-20.8, 6.0, 0.03), (0.95, 34.2, 0.66), "stone_bank")
    env.add_box((-2.0, -16.0, 0.00), (48.0, 0.85, 0.58), "stone_bank")
    # Courtyard brick paving & entrance path
    env.add_box((1.5, 2.5, 0.28), (24.0, 19.0, 0.07), "paving_court")
    env.add_box((1.5, -9.0, 0.28), (4.6, 5.2, 0.07), "paving_path")
    env.add_box((1.5, -18.8, 0.23), (5.0, 6.2, 0.06), "paving_path")
    env.finalize()

    # 2. Architectural compound: 3-bay south-facing study hall + front/rear verandas + side wings
    arch = MeshGroup("SLDST_Main_Compound", mats)
    # Main 3-bay south-facing study hall (深柳读书堂)
    z_hall = arch.add_xumizuo_platform(1.5, 5.0, 0.28, 15.8, 10.6, h=0.92, balustrades=False)
    arch.add_column_grid(1.5, 5.0, z_hall, 12.6, 7.6, bays=3, col_h=3.65, col_r=0.18)
    # Extra front & rear veranda outer columns ("前后出廊")
    for ly in (-4.4, 4.4):
        for lx in (-6.3, -2.1, 2.1, 6.3):
            arch.add_cylinder((1.5 + lx, 5.0 + ly, z_hall + 1.65), 0.14, 3.3, "timber_red", segments=10)
            arch.add_cylinder((1.5 + lx, 5.0 + ly, z_hall + 0.08), 0.22, 0.16, "marble_white", segments=10)
        arch.add_box((1.5, 5.0 + ly, z_hall + 3.28), (13.0, 0.28, 0.30), "eave_painted")
    arch.add_eave_bracket_band(1.5, 5.0, z_hall + 3.65, 12.6, 8.8, bays=3)
    arch.add_qing_roof(
        1.5, 5.0, z_hall + 3.65, 12.8, 9.0, ridge_h=3.35,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=False,
    )

    # Plaque board on south veranda eave (1.5, 5.0 - 4.4 - 0.15, z_hall + 3.12)
    add_plaque_board(
        "SLDST_Plaque_Main",
        (1.5, 0.42, z_hall + 3.12),
        width=2.8,
        height=0.72,
        mats=mats,
        mat_key="plaque_main",
    )

    # East & west side wing study rooms (2 bays each)
    arch.add_courtyard_hall(
        -9.8, -0.2, z0=0.28, bays=2, bay_w=3.0, depth=4.8, col_h=2.95,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True, rot_z=math.pi * 0.5,
    )
    arch.add_courtyard_hall(
        12.8, -0.2, z0=0.28, bays=2, bay_w=3.0, depth=4.8, col_h=2.95,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True, rot_z=-math.pi * 0.5,
    )
    # Covered winding corridors connecting main hall to wings
    arch.add_corridor((-5.2, 4.4), (-9.6, 3.2), z0=0.28, width=2.0, height=2.75)
    arch.add_corridor((8.2, 4.4), (12.6, 3.2), z0=0.28, width=2.0, height=2.75)
    arch.add_corridor((-9.8, -3.5), (-5.5, -5.8), z0=0.28, width=1.9, height=2.65)
    arch.add_corridor((12.8, -3.5), (8.5, -5.8), z0=0.28, width=1.9, height=2.65)

    # Courtyard enclosure wall (warm white plaster with grey tile coping)
    wall_h = 2.65
    arch.add_box((1.5, 13.8, 0.28 + wall_h * 0.5), (30.0, 0.55, wall_h), "wall_white")
    arch.add_box((1.5, 13.8, 0.28 + wall_h + 0.16), (30.4, 0.90, 0.24), "roof_gray")
    arch.add_box((-13.4, 5.5, 0.28 + wall_h * 0.5), (0.55, 17.0, wall_h), "wall_white")
    arch.add_box((-13.4, 5.5, 0.28 + wall_h + 0.16), (0.90, 17.4, 0.24), "roof_gray")
    arch.add_box((16.4, 5.5, 0.28 + wall_h * 0.5), (0.55, 17.0, wall_h), "wall_white")
    arch.add_box((16.4, 5.5, 0.28 + wall_h + 0.16), (0.90, 17.4, 0.24), "roof_gray")

    # Small courtyard gate pavilion facing south bridge
    arch.add_box((-2.1, -6.4, 0.28 + 1.25), (6.0, 0.48, 2.5), "wall_white")
    arch.add_box((5.1, -6.4, 0.28 + 1.25), (6.0, 0.48, 2.5), "wall_white")
    arch.add_box((1.5, -6.4, 0.28 + 2.9), (3.4, 1.4, 0.55), "eave_painted")
    arch.add_qing_roof(1.5, -6.4, 0.28 + 3.15, 3.8, 2.0, ridge_h=1.15, tile_mk="roof_gray", trim_mk="glaze_green")

    # West lakeside square reading pavilion (观溪亭)
    px, py = -16.2, -5.2
    pz = arch.add_xumizuo_platform(px, py, 0.28, 5.4, 5.4, h=0.55, balustrades=False)
    for sx in (-1.75, 1.75):
        for sy in (-1.75, 1.75):
            arch.add_cylinder((px + sx, py + sy, pz + 1.5), 0.13, 3.0, "timber_red", segments=10)
            arch.add_cylinder((px + sx, py + sy, pz + 0.08), 0.20, 0.16, "marble_white", segments=10)
    arch.add_box((px, py, pz + 2.86), (3.9, 3.9, 0.28), "eave_painted")
    arch.add_pyramid_roof(px, py, pz + 3.0, 4.1, ridge_h=2.0, tile_mk="roof_gray", trim_mk="glaze_green")

    # Stepped single-arch marble bridge crossing the southern stream
    arch.add_marble_bridge(1.5, -13.6, z_water=-0.05, span=6.8, width=3.2, arch_rise=1.15, rot_z=math.pi * 0.5)
    arch.finalize()

    # 3. Taihu rockeries & lush willow-pine landscape
    nat = MeshGroup("SLDST_Landscape_Trees", mats)
    rock_pts = [
        (0.0, 0.0, 0.22, 1.25, (1.3, 1.0, 0.85)),
        (-1.1, 0.4, 0.16, 0.95, (1.1, 0.9, 0.72)),
        (1.0, -0.3, 0.28, 1.05, (0.9, 1.1, 1.05)),
        (0.2, 0.9, 0.36, 0.88, (1.0, 0.9, 1.18)),
    ]
    add_rockery_mound(nat, -16.8, 3.2, 0.25, 1.4, 1.4, 2.2, rock_pts)
    add_rockery_mound(nat, 17.5, -3.5, 0.25, 1.3, 1.2, 2.0, rock_pts)
    add_rockery_mound(nat, -7.8, 10.6, 0.25, 1.1, 0.9, 1.6, rock_pts)

    # Dense weeping willows evoking "深柳" (deep willows)
    for wx, wy, wh in [
        (-11.8, -9.8, 6.2), (-6.2, -10.5, 5.8), (8.8, -10.4, 6.0),
        (14.6, -9.6, 6.6), (-18.4, -10.0, 6.4), (-14.5, -17.5, 6.0),
        (12.2, -17.2, 6.2), (5.8, -17.4, 5.5),
    ]:
        add_weeping_willow(nat, wx, wy, 0.24, h=wh, r=2.0)

    # Courtyard pines & subtle autumn ginkgo behind the wall
    nat.add_tree_cluster(
        [(-16.2, 13.5, 0.25), (-9.0, 17.5, 0.25), (3.5, 18.2, 0.25), (12.0, 17.0, 0.25), (18.5, 10.5, 0.25)],
        style="pine",
        seed=1726,
    )
    nat.add_tree_cluster(
        [(18.2, 2.5, 0.25), (-5.8, 17.0, 0.25), (9.5, -17.5, 0.20)],
        style="ginkgo",
        seed=1744,
    )
    nat.finalize()


def main():
    clear_scene()
    tmp_dir = SCRIPT_DIR / "_tmp_plaques"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    plaque_png = generate_plaque_texture(
        tmp_dir / "plaque_shenliudushutang.png",
        ["堂", "書", "讀", "柳", "深"],
        size=(1200, 300),
    )
    mats = build_standard_palette(plaque_path=plaque_png)
    build_scene(mats)
    export_glb(REPO_ROOT / "public" / "models" / "shenliudushutang.glb")

    # Remove temp plaque PNG after embedding into GLB
    if plaque_png.exists():
        plaque_png.unlink()
    if tmp_dir.exists() and not any(tmp_dir.iterdir()):
        tmp_dir.rmdir()

    hero = add_camera("Cam_Hero", (-23.0, -37.0, 16.5), (1.0, 1.5, 2.2), lens=35.0)
    front = add_camera("Cam_Front", (1.5, -82.0, 5.5), (1.5, 2.0, 3.2), ortho_scale=66.0)
    side = add_camera("Cam_Side", (-82.0, 2.0, 5.5), (1.5, 2.0, 3.2), ortho_scale=66.0)
    oblique = add_camera("Cam_Oblique", (-46.0, -52.0, 38.0), (1.0, 1.5, 2.0), ortho_scale=78.0)
    render_standard_views(REPO_ROOT / "public" / "images" / "3d", "shenliudushutang", hero, front, side, oblique)


if __name__ == "__main__":
    main()
