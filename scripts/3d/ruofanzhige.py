#!/usr/bin/env python3
"""
若帆之阁（ruofanzhige）Blender 5.3.1 参数化精修重建脚本（替换 Auto-15 低模体量）。

依据 `sceneEvidence.json` / 《圆明园百景图志》条目摘要：
- 位于圆明园大北门内东偏，北骑内层园墙，倚山面溪，建筑面积约 1500 平方米；
- 主体为面宽三间的方形二层重檐殿阁（乾隆二十九年 / 1764 添建），外悬繁体右起匾「閣之帆若」；
- 临水单孔石拱桥跨越清溪，左侧设临水方亭（碧澜亭），右侧配耕云堂与爬山游廊。

Usage:
  /snap/bin/blender --background --python scripts/3d/ruofanzhige.py
"""

import math
import random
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
    render_standard_views,
)


def add_plaque_board(name, center, width, height, mats, mat_key="plaque_main"):
    cx, cy, cz = center
    hw, hh = width * 0.5, height * 0.5
    thick = 0.08
    frame = MeshGroup(f"{name}_Frame", mats)
    frame.add_box((cx, cy, cz), (width + 0.16, thick, height + 0.14), "bronze_gold")
    frame.finalize()

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    y_front = -thick * 0.5 - 0.014
    v0 = bm.verts.new(Vector((cx - hw, cy + y_front, cz - hh)))
    v1 = bm.verts.new(Vector((cx + hw, cy + y_front, cz - hh)))
    v2 = bm.verts.new(Vector((cx + hw, cy + y_front, cz + hh)))
    v3 = bm.verts.new(Vector((cx - hw, cy + y_front, cz + hh)))
    f = bm.faces.new([v0, v1, v2, v3])
    for loop, uv in zip(f.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
        loop[uv_layer].uv = uv
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mats[mat_key])
    return obj


def add_soft_willow(grp, x, y, z0, h=6.2, r=1.9):
    grp.add_cylinder((x, y, z0 + h * 0.28), 0.16, h * 0.56, "bark_brown", segments=7)
    grp.add_sphere((x, y, z0 + h * 0.72), r * 0.90, (1.12, 1.04, 0.72), "willow_leaf", seg=10, ring=7)
    for k in range(5):
        ang = k * (math.pi * 2.0 / 5.0) + 0.35
        grp.add_sphere(
            (x + math.cos(ang) * r * 0.56, y + math.sin(ang) * r * 0.56, z0 + h * 0.62),
            r * 0.50, (0.95, 0.95, 0.86), "willow_leaf", seg=8, ring=6,
        )


def build_scene(mats):
    # 1. Winding foreground stream, stone-revetted waterfront terrace, wooded hill backdrop & north garden wall
    env = MeshGroup("RFZG_Site_Hill", mats)
    env.add_box((0.0, 0.0, -0.36), (70.0, 64.0, 0.52), "water_lake")
    # North main shoreland
    env.add_box((0.0, 8.5, 0.06), (52.0, 28.0, 0.72), "grass")
    env.add_box((0.0, -5.6, 0.10), (52.8, 1.0, 0.78), "stone_bank")
    env.add_box((-26.2, 8.5, 0.10), (1.0, 28.6, 0.78), "stone_bank")
    env.add_box((26.2, 8.5, 0.10), (1.0, 28.6, 0.78), "stone_bank")
    env.add_box((0.0, 1.2, 0.42), (32.0, 12.8, 0.09), "paving_court")
    # Small foreground southern bank receiving the stone arch bridge
    env.add_box((-2.5, -18.5, 0.02), (34.0, 12.0, 0.62), "grass")
    env.add_box((-2.5, -12.3, 0.05), (34.4, 0.9, 0.66), "stone_bank")
    # Elevated hillside ridge behind the north wall
    for hx, hy, hz, hr, sx, sy, sz in [
        (-12.0, 16.5, 3.2, 7.2, 1.5, 1.1, 0.78),
        (2.0, 18.0, 4.0, 8.2, 1.6, 1.05, 0.85),
        (16.5, 16.2, 3.4, 7.4, 1.45, 1.1, 0.80),
    ]:
        env.add_sphere((hx, hy, hz), hr, (sx, sy, sz), "rock_taihu", seg=9, ring=7)
    # West garden wall stretching left of Bilan Ting
    env.add_box((-20.5, -2.5, 1.85), (10.5, 0.68, 2.95), "wall_palace_red")
    env.add_box((-20.5, -2.5, 3.40), (10.9, 1.05, 0.26), "roof_gray")
    env.finalize()

    # 2. Central 2-story square double-eave tower (若帆之阁), Bilan Ting, Gengyun Tang & marble bridge
    arch = MeshGroup("RFZG_Architecture", mats)
    # Main tower: 3-bay square 2-story double-eave pavilion
    z1 = arch.add_xumizuo_platform(-3.2, 0.6, 0.44, 11.4, 11.4, h=0.88, balustrades=True)
    arch.add_column_grid(-3.2, 0.6, z1, 9.2, 9.2, bays=3, col_h=3.65, col_r=0.17)
    arch.add_eave_bracket_band(-3.2, 0.6, z1 + 3.65, 9.2, 9.2, bays=3)
    arch.add_pyramid_roof(-3.2, 0.6, z1 + 3.65, 9.8, ridge_h=2.55, tile_mk="roof_gray", trim_mk="glaze_green")
    # Upper gallery story with crisp white marble balustrade terrace
    z2 = z1 + 5.05
    arch.add_box((-3.2, 0.6, z2 + 0.35), (7.6, 7.6, 0.72), "marble_white")
    arch.add_box((-3.2, 0.6, z2 + 0.92), (8.2, 8.2, 0.56), "marble_white")
    arch.add_column_grid(-3.2, 0.6, z2 + 0.70, 6.4, 6.4, bays=3, col_h=3.15, col_r=0.14)
    arch.add_eave_bracket_band(-3.2, 0.6, z2 + 3.85, 6.4, 6.4, bays=3)
    arch.add_pyramid_roof(-3.2, 0.6, z2 + 3.85, 7.2, ridge_h=3.25, tile_mk="roof_gray", trim_mk="glaze_green")
    arch.add_cylinder((-3.2, 0.6, z2 + 7.28), 0.22, 0.65, "bronze_gold", segments=10)
    arch.add_sphere((-3.2, 0.6, z2 + 7.75), 0.30, (1.0, 1.0, 1.25), "bronze_gold", seg=10, ring=8)

    # Plaque "閣之帆若" mounted cleanly below the upper eave shadow facing hero camera
    add_plaque_board("RFZG_Plaque_Main", (-3.2, -2.72, z2 + 2.95), 2.5, 0.66, mats, mat_key="plaque_main")

    # Rear left upper hall (elevated on hillside edge)
    arch.add_courtyard_hall(
        -10.2, 9.8, z0=2.35, bays=3, bay_w=2.9, depth=5.2, col_h=3.05,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True,
    )
    # Right side higher hall: 耕云堂 (5-bay hall on stepped terrace)
    arch.add_box((11.5, 6.2, 1.35), (15.5, 9.0, 1.85), "stone_bank")
    arch.add_courtyard_hall(
        11.5, 6.2, z0=2.28, bays=5, bay_w=2.9, depth=5.6, col_h=3.25,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True,
    )
    # Front-right waterside pavilion hall connecting to Gengyun Tang
    arch.add_courtyard_hall(
        5.8, -0.5, z0=0.44, bays=3, bay_w=2.8, depth=4.6, col_h=2.95,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True,
    )
    # Covered corridors ascending toward flanking halls
    arch.add_corridor((-12.5, -1.8), (-10.2, 6.8), z0=0.44, width=1.9, height=2.65)
    arch.add_corridor((11.5, -0.5), (18.8, 1.8), z0=0.44, width=1.9, height=2.65)
    # East wing (small temple/ancillary gable hall on far right)
    arch.add_courtyard_hall(
        21.8, 1.8, z0=0.44, bays=3, bay_w=2.6, depth=4.4, col_h=2.85,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True, rot_z=math.radians(-20.0),
    )

    # Left waterside square pavilion: 碧澜亭
    px, py = -14.2, -3.2
    pz = arch.add_xumizuo_platform(px, py, 0.44, 5.2, 5.2, h=0.52, balustrades=False)
    for sx in (-1.70, 1.70):
        for sy in (-1.70, 1.70):
            arch.add_cylinder((px + sx, py + sy, pz + 1.48), 0.13, 2.95, "timber_red", segments=10)
            arch.add_cylinder((px + sx, py + sy, pz + 0.08), 0.20, 0.16, "marble_white", segments=10)
    arch.add_box((px, py, pz + 2.84), (3.8, 3.8, 0.26), "eave_painted")
    arch.add_pyramid_roof(px, py, pz + 2.96, 4.1, ridge_h=2.05, tile_mk="roof_gray", trim_mk="glaze_green")

    # Iconic single-arch white-marble bridge right in front of the main tower
    arch.add_marble_bridge(-3.2, -8.8, z_water=-0.04, span=6.8, width=3.0, arch_rise=1.22, rot_z=math.pi * 0.5)
    arch.finalize()

    # 3. Lakeside rockery, lotus pads, weeping willows & dense hill pines
    nat = MeshGroup("RFZG_Landscape", mats)
    rng = random.Random(1764)
    for rx, ry, rs in [(4.2, -4.0, 1.35), (6.5, -2.5, 1.1), (-18.5, 2.2, 1.3), (18.5, -4.2, 1.25)]:
        nat.add_sphere((rx, ry, 1.05), 1.05 * rs, (1.35, 1.12, 0.88), "rock_taihu", seg=8, ring=6)

    for _ in range(34):
        lx = rng.uniform(-24.0, 24.0)
        ly = rng.uniform(-11.5, -6.5)
        if abs(lx + 3.2) < 3.4:
            continue
        nat.add_cylinder((lx, ly, -0.07), rng.uniform(0.32, 0.62), 0.04, "willow_leaf", segments=10)

    for wx, wy, wh in [
        (-9.6, -5.2, 6.2), (1.8, -5.0, 6.0), (14.2, -5.2, 6.2),
        (-13.8, -14.8, 6.2), (5.5, -14.5, 6.0), (21.2, -5.2, 5.8),
    ]:
        add_soft_willow(nat, wx, wy, 0.34, h=wh, r=1.95)

    nat.add_tree_cluster(
        [(-16.5, 14.5, 5.4), (-5.5, 15.8, 5.8), (4.5, 16.5, 6.2), (14.5, 15.5, 5.6), (-18.5, 8.8, 0.4)],
        style="pine", seed=1764,
    )
    nat.add_tree_cluster([(22.5, 10.5, 0.4), (-22.0, -14.5, 0.34)], style="ginkgo", seed=1860)
    nat.finalize()


def main():
    clear_scene()
    tmp_dir = SCRIPT_DIR / "_tmp_plaques"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    plaque_png = generate_plaque_texture(
        tmp_dir / "plaque_ruofanzhige.png",
        ["閣", "之", "帆", "若"],
        size=(1080, 270),
    )
    mats = build_standard_palette(plaque_path=plaque_png)
    build_scene(mats)
    export_glb(REPO_ROOT / "public" / "models" / "ruofanzhige.glb")

    if plaque_png.exists():
        plaque_png.unlink()
    if tmp_dir.exists() and not any(tmp_dir.iterdir()):
        tmp_dir.rmdir()

    hero = add_camera("Cam_Hero", (-28.0, -38.0, 17.5), (0.0, 1.8, 4.2), lens=34.0)
    front = add_camera("Cam_Front", (0.0, -90.0, 7.5), (0.0, 1.8, 4.6), ortho_scale=78.0)
    side = add_camera("Cam_Side", (-90.0, 1.8, 7.5), (0.0, 1.8, 4.6), ortho_scale=78.0)
    oblique = add_camera("Cam_Oblique", (-52.0, -54.0, 42.0), (0.0, 1.8, 3.6), ortho_scale=88.0)
    render_standard_views(REPO_ROOT / "public" / "images" / "3d", "ruofanzhige", hero, front, side, oblique)


if __name__ == "__main__":
    main()
