#!/usr/bin/env python3
"""
三潭印月（santanyinyue）Blender 5.3.1 参数化建模脚本。

考据依据（公开文献整理，不上传版权图版）：
- 位于圆明园福海东北岸、方壶胜境西侧，乾隆九年《方壶胜境》诗序记载：
  “东为蕊珠宫，西则三潭印月，净渌空明，又辟一胜境矣”。
- 写仿杭州西湖十景：西侧广阔水池中鼎立三座葫芦形石塔（高约 2.4 m），东岸建临水敞榭
  （悬御书“三潭印月”匾）与重檐方亭，曲桥（九曲桥意象）跨水连岸，北/西叠石为山并置
  单孔石拱桥（涌金桥意象），池畔点缀荷叶与垂柳。

Usage:
  /snap/bin/blender --background --python scripts/3d/santanyinyue.py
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
    make_pbr_mat,
    render_standard_views,
)


def add_plaque_board(name, center, width, height, mats, mat_key="plaque_main", rot_z=0.0):
    """Add a UV-mapped imperial plaque board facing south (-Y when rot_z=0)."""
    cx, cy, cz = center
    hw, hh = width * 0.5, height * 0.5
    thick = 0.08

    frame = MeshGroup(f"{name}_Frame", mats)
    frame.add_box((cx, cy, cz), (width + 0.16, thick, height + 0.14), "bronze_gold", rot_z=rot_z)
    frame.finalize()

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


def add_stone_lantern_pagoda(grp, x, y, z_water=0.0):
    """Build one of the three iconic West-Lake-style stone gourd pagodas (~2.45m above water)."""
    # Submerged hexagonal pedestal resting solidly on pool bed
    grp.add_cylinder((x, y, z_water - 0.08), 0.72, 0.62, "marble_aged", segments=6)
    grp.add_cylinder((x, y, z_water + 0.28), 0.56, 0.22, "marble_white", segments=6)
    # Tapered waisted base & stem
    grp.add_cone((x, y, z_water + 0.62), 0.44, 0.28, 0.46, "marble_white", segments=6)
    grp.add_cylinder((x, y, z_water + 1.02), 0.20, 0.40, "marble_aged", segments=6)
    # Hollow-effect spherical lantern chamber
    grp.add_sphere((x, y, z_water + 1.48), 0.48, (1.0, 1.0, 0.88), "marble_white", seg=10, ring=8)
    # Five dark recessed round peephole discs around equator (symbolizing candle holes)
    for k in range(5):
        ang = k * (math.pi * 2.0 / 5.0)
        grp.add_cylinder(
            (x + math.cos(ang) * 0.45, y + math.sin(ang) * 0.45, z_water + 1.48),
            0.09,
            0.08,
            "roof_gray_rib",
            segments=8,
            rot_y=math.pi * 0.5,
            rot_z=ang,
        )
    # Hexagonal upturned eaves cap
    grp.add_cone((x, y, z_water + 1.98), 0.66, 0.22, 0.30, "marble_aged", segments=6)
    # Gourd-shaped finial (葫芦顶)
    grp.add_sphere((x, y, z_water + 2.22), 0.16, (1.0, 1.0, 1.1), "marble_white", seg=8, ring=6)
    grp.add_sphere((x, y, z_water + 2.42), 0.10, (1.0, 1.0, 1.3), "marble_white", seg=8, ring=6)


def add_zigzag_bridge(grp, points, z_water=0.0, width=1.85):
    """Build a low white-marble zigzag bridge across the pond with stone posts and piers."""
    deck_z = z_water + 0.42
    for i in range(len(points) - 1):
        x0, y0 = points[i]
        x1, y1 = points[i + 1]
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy)
        ang = math.atan2(dy, dx)
        cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
        # Stone deck slab
        grp.add_box((cx, cy, deck_z), (length + 0.28, width, 0.22), "marble_white", rot_z=ang)
        # Submerged support piers
        n_piers = max(1, int(round(length / 3.2)))
        for k in range(n_piers + 1):
            t = k / n_piers
            px = x0 + dx * t
            py = y0 + dy * t
            grp.add_box((px, py, z_water - 0.02), (0.36, width * 0.78, 0.80), "marble_aged", rot_z=ang)
        # Low balustrade rails & corner posts
        for sy in (-width * 0.44, width * 0.44):
            rx = cx - sy * math.sin(ang)
            ry = cy + sy * math.cos(ang)
            grp.add_box((rx, ry, deck_z + 0.34), (length, 0.10, 0.42), "marble_white", rot_z=ang)
            for t in (0.0, 0.5, 1.0):
                px = x0 + dx * t - sy * math.sin(ang)
                py = y0 + dy * t + sy * math.cos(ang)
                grp.add_box((px, py, deck_z + 0.44), (0.16, 0.16, 0.72), "marble_white", rot_z=ang)


def add_weeping_willow(grp, x, y, z0, h=6.2, r=1.95):
    grp.add_cylinder((x, y, z0 + h * 0.28), 0.16, h * 0.56, "bark_brown", segments=7)
    grp.add_sphere((x, y, z0 + h * 0.72), r * 0.90, (1.12, 1.05, 0.72), "willow_leaf", seg=10, ring=7)
    for k in range(5):
        ang = k * (math.pi * 2.0 / 5.0) + 0.4
        ox = math.cos(ang) * r * 0.58
        oy = math.sin(ang) * r * 0.58
        grp.add_sphere((x + ox, y + oy, z0 + h * 0.62), r * 0.52, (0.95, 0.95, 0.88), "willow_leaf", seg=8, ring=6)


def build_scene(mats):
    # 1. Bounded lotus pool & east/north embankments
    env = MeshGroup("STYY_Pool_Terrain", mats)
    env.add_box((0.0, 0.0, -0.36), (68.0, 62.0, 0.52), "water_lake")
    # East shore land bank for the waterside moon-viewing halls
    env.add_box((18.5, 1.5, -0.02), (24.0, 48.0, 0.58), "grass")
    env.add_box((6.3, 1.5, 0.02), (0.95, 48.2, 0.66), "stone_bank")
    # North rocky embankment backdrop ("二仙洞" shore)
    env.add_box((-6.0, 21.0, -0.02), (38.0, 14.0, 0.58), "grass")
    env.add_box((-6.0, 14.0, 0.02), (38.2, 0.95, 0.66), "stone_bank")
    # Southern small viewing promontory landing for zigzag bridge
    env.add_box((-14.5, -18.5, -0.02), (20.0, 11.0, 0.56), "grass")
    env.add_box((-14.5, -13.0, 0.02), (20.2, 0.90, 0.62), "stone_bank")
    # Stone courtyard paving on east shore
    env.add_box((14.5, 2.5, 0.28), (15.0, 24.0, 0.07), "paving_court")
    env.add_box((-12.0, -16.0, 0.27), (9.0, 5.0, 0.06), "paving_path")
    env.finalize()

    # 2. Iconic 3 stone gourd pagodas (三潭石塔) in western pool
    pagodas = MeshGroup("STYY_Three_Stone_Pagodas", mats)
    for tx, ty in [(-11.5, -1.5), (-4.2, -5.8), (-6.8, 4.8)]:
        add_stone_lantern_pagoda(pagodas, tx, ty, z_water=-0.10)
    pagodas.finalize()

    # 3. East waterside open hall (三潭印月敞榭), moon-viewing pavilion & bridges
    arch = MeshGroup("STYY_Architecture", mats)
    # Main 3-bay lakeside open hall extending slightly over water on stone terrace
    z_hall = arch.add_xumizuo_platform(12.2, 3.0, 0.28, 12.8, 9.2, h=0.88, balustrades=True)
    arch.add_column_grid(12.2, 3.0, z_hall, 10.2, 6.6, bays=3, col_h=3.55, col_r=0.17, rot_z=0.0)
    arch.add_eave_bracket_band(12.2, 3.0, z_hall + 3.55, 10.2, 6.6, bays=3)
    arch.add_qing_roof(
        12.2, 3.0, z_hall + 3.55, 10.6, 7.0, ridge_h=3.1,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=False,
    )

    # Plaque facing southwest/south toward lake & hero camera ("月印潭三")
    add_plaque_board(
        "STYY_Plaque_Main",
        (12.2, -0.78, z_hall + 3.05),
        width=2.6,
        height=0.68,
        mats=mats,
        mat_key="plaque_main",
    )

    # Protruding square moon-viewing pavilion (赏月亭) overlooking the 3 pagodas
    px, py = 3.2, 7.2
    # Submerged masonry island pier extending into the pool
    arch.add_box((px, py, -0.05), (7.6, 7.6, 0.72), "stone_bank")
    pz = arch.add_xumizuo_platform(px, py, 0.30, 6.6, 6.6, h=0.58, balustrades=True)
    for sx in (-2.0, 2.0):
        for sy in (-2.0, 2.0):
            arch.add_cylinder((px + sx, py + sy, pz + 1.65), 0.14, 3.3, "timber_red", segments=10)
            arch.add_cylinder((px + sx, py + sy, pz + 0.08), 0.22, 0.16, "marble_white", segments=10)
    arch.add_box((px, py, pz + 3.16), (4.5, 4.5, 0.30), "eave_painted")
    arch.add_pyramid_roof(px, py, pz + 3.30, 4.8, ridge_h=2.35, tile_mk="glaze_green", trim_mk="glaze_yellow")

    # Covered corridor linking the main hall and the moon-viewing pavilion
    arch.add_corridor((9.2, 6.6), (5.8, 7.2), z0=0.28, width=2.1, height=2.75)

    # Small side gallery wing shifted east so main hall south facade & plaque stay unobstructed
    arch.add_corridor((15.4, -1.6), (15.4, -8.2), z0=0.28, width=2.1, height=2.85)
    arch.add_courtyard_hall(
        13.2, -11.4, z0=0.28, bays=2, bay_w=3.1, depth=4.8, col_h=2.9,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True,
    )

    # Iconic zigzag marble bridge connecting south bank -> near the pagodas -> east terrace
    zigzag_pts = [
        (-9.8, -13.0),
        (-6.2, -10.8),
        (-1.2, -12.6),
        (2.8, -9.2),
        (6.4, -5.0),
    ]
    add_zigzag_bridge(arch, zigzag_pts, z_water=-0.05, width=1.9)

    # Single-arch marble bridge ("涌金桥"意象) at northwest inlet linking north bank to pavilion
    arch.add_marble_bridge(3.2, 12.2, z_water=-0.05, span=6.4, width=2.8, arch_rise=1.05, rot_z=math.pi * 0.5)
    arch.finalize()

    # 4. Lotus pads, Taihu rockeries ("二仙洞") & weeping willows
    nat = MeshGroup("STYY_Landscape_Lotus", mats)
    rng = random.Random(1744)
    # Floating lotus pads (flat green cylinders sitting right on water surface)
    for _ in range(42):
        lx = rng.uniform(-22.0, 4.0)
        ly = rng.uniform(-11.0, 12.5)
        # Keep clear of pagoda bases & bridge footprint
        if any(math.hypot(lx - tx, ly - ty) < 1.8 for tx, ty in [(-11.5, -1.5), (-4.2, -5.8), (-6.8, 4.8)]):
            continue
        if math.hypot(lx - 3.2, ly - 7.2) < 5.0:
            continue
        nat.add_cylinder((lx, ly, -0.07), rng.uniform(0.32, 0.62), 0.04, "willow_leaf", segments=10)

    # Taihu rockery hill on north shore ("二仙洞") — seated above ground plane (no bottom poke)
    for ox, oy, oz, r, sc in [
        (-10.5, 16.5, 1.25, 2.0, (1.7, 1.25, 0.92)),
        (-13.8, 15.8, 0.95, 1.5, (1.25, 1.05, 0.80)),
        (-7.4, 16.2, 1.05, 1.7, (1.35, 1.15, 0.86)),
        (-10.8, 17.5, 2.05, 1.35, (1.15, 0.95, 1.10)),
        (19.2, 12.5, 1.00, 1.6, (1.35, 1.05, 0.82)),
    ]:
        nat.add_sphere((ox, oy, oz), r, sc, "rock_taihu", seg=9, ring=7)

    for wx, wy, wh in [
        (-17.2, -13.6, 6.2), (-12.5, -18.2, 5.8), (-16.2, 14.5, 6.5),
        (-3.2, 15.2, 6.0), (19.5, -2.5, 6.4), (19.8, 8.2, 6.2),
    ]:
        add_weeping_willow(nat, wx, wy, 0.25, h=wh, r=2.0)

    nat.add_tree_cluster(
        [(22.5, 16.0, 0.25), (21.5, -13.5, 0.25), (-20.0, 19.5, 0.25), (-4.0, 21.5, 0.25)],
        style="pine",
        seed=1755,
    )
    nat.add_tree_cluster([(18.8, -14.8, 0.25), (-7.0, 20.5, 0.25)], style="ginkgo", seed=1860)
    nat.finalize()


def main():
    clear_scene()
    tmp_dir = SCRIPT_DIR / "_tmp_plaques"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    plaque_png = generate_plaque_texture(
        tmp_dir / "plaque_santanyinyue.png",
        ["月", "印", "潭", "三"],
        size=(1080, 270),
    )
    mats = build_standard_palette(plaque_path=plaque_png)
    build_scene(mats)
    export_glb(REPO_ROOT / "public" / "models" / "santanyinyue.glb")

    if plaque_png.exists():
        plaque_png.unlink()
    if tmp_dir.exists() and not any(tmp_dir.iterdir()):
        tmp_dir.rmdir()

    hero = add_camera("Cam_Hero", (-25.0, -32.0, 13.5), (3.0, 1.5, 1.6), lens=34.0)
    front = add_camera("Cam_Front", (1.5, -80.0, 5.5), (1.5, 1.5, 2.8), ortho_scale=68.0)
    side = add_camera("Cam_Side", (-80.0, 1.5, 5.5), (1.5, 1.5, 2.8), ortho_scale=68.0)
    oblique = add_camera("Cam_Oblique", (-44.0, -48.0, 36.0), (1.5, 1.5, 1.8), ortho_scale=80.0)
    render_standard_views(REPO_ROOT / "public" / "images" / "3d", "santanyinyue", hero, front, side, oblique)


if __name__ == "__main__":
    main()
