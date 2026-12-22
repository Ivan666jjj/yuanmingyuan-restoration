#!/usr/bin/env python3
"""
招凉榭（zhaoliangxie）Blender 5.3.1 参数化建模脚本。

依据 `sceneEvidence.json` / 108 景条目公开说明：
- 位于绮春园含晖楼景区内，为嘉庆朝御制诗题咏的临水消暑水榭；
- 方案为面水石驳岸台基上的三间敞廊卷棚顶水榭（悬繁体右起「榭涼招」匾），
  前伸木质泊舟步阶与荷花水面，配曲廊、角隅方亭、单孔汉白玉拱桥及太湖石松柳。

Usage:
  /snap/bin/blender --background --python scripts/3d/zhaoliangxie.py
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


def add_timber_dock(grp, cx, cy, z_water=-0.05, width=4.8, depth=3.6):
    for i in range(4):
        t = i / 3.0
        sy = cy - depth * 0.5 * t
        sz = z_water + 0.42 - t * 0.36
        grp.add_box((cx, sy, sz), (width, depth * 0.32, 0.14), "bark_brown")
    for sx in (-width * 0.44, width * 0.44):
        grp.add_cylinder((cx + sx, cy - depth * 0.46, z_water + 0.24), 0.12, 0.85, "bark_brown", segments=8)


def add_soft_willow(grp, x, y, z0, h=6.4, r=1.95):
    grp.add_cylinder((x, y, z0 + h * 0.28), 0.16, h * 0.56, "bark_brown", segments=7)
    grp.add_sphere((x, y, z0 + h * 0.72), r * 0.92, (1.14, 1.06, 0.72), "willow_leaf", seg=10, ring=7)
    for k in range(5):
        ang = k * (math.pi * 2.0 / 5.0) + 0.35
        grp.add_sphere(
            (x + math.cos(ang) * r * 0.56, y + math.sin(ang) * r * 0.56, z0 + h * 0.62),
            r * 0.50, (0.95, 0.95, 0.86), "willow_leaf", seg=8, ring=6,
        )


def build_scene(mats):
    # 1. Broad lakeside stone quay & lotus lake
    env = MeshGroup("ZLX_Quay_Lake", mats)
    env.add_box((0.0, 0.0, -0.36), (68.0, 64.0, 0.52), "water_lake")
    env.add_box((-2.0, 6.5, 0.06), (38.0, 22.0, 0.72), "grass")
    for cx, cy, sx, sy in [
        (-2.0, -4.7, 38.8, 1.0), (-2.0, 17.7, 38.8, 1.0),
        (-21.2, 6.5, 1.0, 22.8), (17.2, 6.5, 1.0, 22.8),
    ]:
        env.add_box((cx, cy, 0.10), (sx, sy, 0.76), "stone_bank")
    env.add_box((-2.0, 1.5, 0.42), (24.0, 11.5, 0.09), "paving_court")
    # Small east abutment receiving marble arch bridge
    env.add_box((26.2, 2.0, 0.04), (9.0, 14.0, 0.66), "grass")
    env.add_box((21.5, 2.0, 0.08), (0.8, 14.4, 0.72), "stone_bank")
    env.finalize()

    # 2. Waterside cooling pavilion hall (招凉榭), stepped pier, zig-zag gallery & square pavilion
    arch = MeshGroup("ZLX_Architecture", mats)
    zm = arch.add_xumizuo_platform(-3.5, 2.2, 0.42, 14.8, 9.6, h=0.84, balustrades=True)
    arch.add_column_grid(-3.5, 2.2, zm, 12.2, 6.0, bays=3, col_h=3.65, col_r=0.17)
    arch.add_eave_bracket_band(-3.5, 2.2, zm + 3.65, 12.2, 6.0, bays=3)
    arch.add_qing_roof(-3.5, 2.2, zm + 3.65, 13.0, 6.6, ridge_h=2.55, tile_mk="roof_gray", trim_mk="glaze_green", rolled=True)
    add_plaque_board("ZLX_Plaque_Main", (-3.5, -1.02, zm + 2.86), 2.9, 0.78, mats, mat_key="plaque_main")

    # Stepped wooden boat dock projecting southward into lotus water
    add_timber_dock(arch, -3.5, -5.8, z_water=-0.04, width=4.8, depth=3.6)

    # Rear garden study hall
    arch.add_courtyard_hall(
        -10.2, 12.2, z0=0.42, bays=3, bay_w=2.9, depth=4.8, col_h=3.05,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True,
    )
    # East viewing square pavilion overlooking bridge
    px, py = 10.6, 1.8
    pz = arch.add_xumizuo_platform(px, py, 0.42, 5.4, 5.4, h=0.56, balustrades=False)
    for sx in (-1.75, 1.75):
        for sy in (-1.75, 1.75):
            arch.add_cylinder((px + sx, py + sy, pz + 1.50), 0.13, 3.0, "timber_red", segments=10)
    arch.add_box((px, py, pz + 2.90), (3.9, 3.9, 0.25), "eave_painted")
    arch.add_pyramid_roof(px, py, pz + 3.02, 4.2, ridge_h=1.95, tile_mk="roof_gray", trim_mk="glaze_green")

    # Covered veranda corridor linking hall to east pavilion & west wing
    arch.add_corridor((3.2, 2.2), (8.2, 2.2), z0=0.42, width=2.1, height=2.95)
    arch.add_corridor((-12.2, 2.2), (-12.2, 8.8), z0=0.42, width=2.1, height=2.95)

    # Single-arch white-marble bridge connecting east quay
    arch.add_marble_bridge(19.4, 2.0, z_water=-0.02, span=6.8, width=2.6, arch_rise=1.05, rot_z=0.0)
    arch.finalize()

    # 3. Taihu rockeries, lotus pads, weeping willows & pines
    nat = MeshGroup("ZLX_Landscape", mats)
    rng = random.Random(1812)
    for rx, ry, rs in [(-16.5, 12.2, 2.2), (2.8, 13.5, 2.4), (13.2, 12.2, 1.9)]:
        nat.add_sphere((rx, ry, 0.4 + 0.80 * rs), 1.15 * rs, (1.42, 1.12, 0.86), "rock_taihu", seg=8, ring=6)
    for _ in range(46):
        lx = rng.uniform(-28.0, 22.0)
        ly = rng.uniform(-24.0, -9.0)
        if abs(lx + 3.5) < 4.2 and ly > -11.5:
            continue
        nat.add_cylinder((lx, ly, -0.07), rng.uniform(0.36, 0.68), 0.04, "willow_leaf", segments=10)
    for wx, wy, wh in [
        (-16.8, -1.5, 6.2), (6.5, -2.0, 6.0), (14.5, 9.8, 6.2), (25.5, 5.2, 6.0),
    ]:
        add_soft_willow(nat, wx, wy, 0.36, h=wh, r=1.9)
    nat.add_tree_cluster([(-18.0, 14.5, 0.36), (-2.0, 15.2, 0.36), (11.5, 14.8, 0.36)], style="pine", seed=1812)
    nat.finalize()


def main():
    clear_scene()
    tmp_dir = SCRIPT_DIR / "_tmp_plaques"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    plaque_png = generate_plaque_texture(
        tmp_dir / "plaque_zhaoliangxie.png",
        ["榭", "涼", "招"],
        size=(840, 270),
    )
    mats = build_standard_palette(plaque_path=plaque_png)
    build_scene(mats)
    export_glb(REPO_ROOT / "public" / "models" / "zhaoliangxie.glb")

    if plaque_png.exists():
        plaque_png.unlink()
    if tmp_dir.exists() and not any(tmp_dir.iterdir()):
        tmp_dir.rmdir()

    hero = add_camera("Cam_Hero", (-28.0, -38.0, 16.5), (0.0, 2.5, 2.8), lens=32.0)
    front = add_camera("Cam_Front", (0.0, -90.0, 8.5), (0.0, 2.5, 3.6), ortho_scale=78.0)
    side = add_camera("Cam_Side", (-90.0, 2.5, 8.5), (0.0, 2.5, 3.6), ortho_scale=78.0)
    oblique = add_camera("Cam_Oblique", (-50.0, -52.0, 42.0), (0.0, 2.5, 2.5), ortho_scale=88.0)
    render_standard_views(REPO_ROOT / "public" / "images" / "3d", "zhaoliangxie", hero, front, side, oblique)


if __name__ == "__main__":
    main()
