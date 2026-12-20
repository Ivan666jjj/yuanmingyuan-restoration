#!/usr/bin/env python3
"""
绮春园宫门（qichunyuan-gongmen）Blender 5.3.1 参数化建模脚本。

考据依据（公开史料与仓库条目摘要，不上传版权图版）：
- 嘉庆十四年（1809）添建，俗称“新宫门”，位于正觉寺东，系今圆明园遗址公园南大门；
- 宫门前设大影壁与石铺广场、东西朝房；正中五间宫门殿（青灰布瓦歇山顶、翠绿琉璃剪边），
  额悬「勤政」匾（繁体右起「政勤」）；门内有月河与单孔汉白玉石券桥通往内廷。

Usage:
  /snap/bin/blender --background --python scripts/3d/qichunyuan-gongmen.py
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


def build_scene(mats):
    # 1. Ceremonial imperial approach plaza, inner moon-river moat & rear garden ground
    env = MeshGroup("QCGM_Ground_Moat", mats)
    env.add_box((0.0, 0.0, -0.36), (68.0, 66.0, 0.52), "water_lake")
    # South ceremonial plaza & approach avenue
    env.add_box((0.0, -10.5, 0.00), (48.0, 32.0, 0.58), "grass")
    env.add_box((0.0, -9.2, 0.30), (34.0, 22.0, 0.07), "paving_court")
    env.add_box((0.0, -21.0, 0.30), (9.0, 10.5, 0.07), "paving_path")
    # Inner bank north of the crescent moon river
    env.add_box((0.0, 19.5, 0.00), (48.0, 16.0, 0.58), "grass")
    env.add_box((0.0, 11.4, 0.04), (48.4, 0.9, 0.64), "stone_bank")
    env.add_box((0.0, 5.5, 0.04), (48.4, 0.9, 0.64), "stone_bank")
    env.add_box((0.0, 16.5, 0.30), (14.0, 10.0, 0.07), "paving_court")
    env.finalize()

    # 2. Screen wall (影壁), flanking duty halls (朝房), 5-bay main palace gate (新宫门), palace walls & moat bridge
    arch = MeshGroup("QCGM_Architecture", mats)
    # Grand southern brick screen wall (影壁) with grey-tile coping
    arch.add_box((0.0, -20.6, 0.32 + 1.95), (14.2, 0.95, 3.9), "wall_palace_red")
    arch.add_box((0.0, -20.6, 0.32 + 0.32), (14.8, 1.35, 0.64), "marble_aged")
    arch.add_qing_roof(0.0, -20.6, 0.32 + 3.9, 14.6, 1.6, ridge_h=0.95, tile_mk="roof_gray", trim_mk="glaze_green")

    # 5-bay main palace gate hall (新宫门)
    z_gate = arch.add_xumizuo_platform(0.0, -1.5, 0.32, 22.8, 11.2, h=0.95, balustrades=True)
    arch.add_column_grid(0.0, -1.5, z_gate, 19.0, 8.0, bays=5, col_h=4.05, col_r=0.19)
    arch.add_eave_bracket_band(0.0, -1.5, z_gate + 4.05, 19.0, 8.0, bays=5)
    arch.add_qing_roof(
        0.0, -1.5, z_gate + 4.05, 19.6, 8.4, ridge_h=3.65,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=False,
    )
    # Prominent imperial plaque "政勤" (勤政) under south eave
    add_plaque_board("QCGM_Plaque_Main", (0.0, -5.85, z_gate + 3.45), 2.5, 0.72, mats, mat_key="plaque_main")

    # Flanking east/west red palace walls joining gate hall
    for sx in (-16.8, 16.8):
        arch.add_box((sx, -1.5, 0.32 + 1.65), (12.2, 0.62, 3.3), "wall_palace_red")
        arch.add_box((sx, -1.5, 0.32 + 3.42), (12.6, 1.05, 0.28), "roof_gray")

    # Symmetrical east & west duty halls (东西朝房, 5 bays each facing the plaza)
    arch.add_courtyard_hall(
        -15.8, -11.5, z0=0.32, bays=5, bay_w=2.8, depth=5.2, col_h=3.1,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True, rot_z=math.pi * 0.5,
    )
    arch.add_courtyard_hall(
        15.8, -11.5, z0=0.32, bays=5, bay_w=2.8, depth=5.2, col_h=3.1,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True, rot_z=-math.pi * 0.5,
    )

    # Inner single-arch white-marble ceremonial bridge over the moon river (月河桥)
    arch.add_marble_bridge(0.0, 8.5, z_water=-0.05, span=6.8, width=3.8, arch_rise=1.25, rot_z=math.pi * 0.5)
    # Side flanking bridges for ceremonial symmetry
    arch.add_marble_bridge(-8.5, 8.5, z_water=-0.05, span=6.6, width=2.8, arch_rise=1.10, rot_z=math.pi * 0.5)
    arch.add_marble_bridge(8.5, 8.5, z_water=-0.05, span=6.6, width=2.8, arch_rise=1.10, rot_z=math.pi * 0.5)

    # Distant rear inner gate wall & subtle garden hall roof hint
    arch.add_box((0.0, 18.8, 0.32 + 1.45), (26.0, 0.55, 2.9), "wall_palace_red")
    arch.add_box((0.0, 18.8, 0.32 + 3.02), (26.4, 0.95, 0.24), "roof_gray")
    arch.finalize()

    # 3. Imperial pines & subtle autumn ginkgo framing the ceremonial precinct
    nat = MeshGroup("QCGM_Landscape", mats)
    nat.add_tree_cluster(
        [
            (-21.5, -18.5, 0.30), (21.5, -18.5, 0.30),
            (-21.5, 2.5, 0.30), (21.5, 2.5, 0.30),
            (-16.5, 16.5, 0.30), (16.5, 16.5, 0.30),
            (-9.5, 22.0, 0.30), (9.5, 22.0, 0.30),
        ],
        style="pine", seed=1809,
    )
    nat.add_tree_cluster([(20.5, 13.5, 0.30), (-20.5, 13.5, 0.30)], style="ginkgo", seed=1860)
    nat.finalize()


def main():
    clear_scene()
    tmp_dir = SCRIPT_DIR / "_tmp_plaques"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    plaque_png = generate_plaque_texture(
        tmp_dir / "plaque_qcgm.png",
        ["政", "勤"],
        size=(800, 270),
    )
    mats = build_standard_palette(plaque_path=plaque_png)
    build_scene(mats)
    export_glb(REPO_ROOT / "public" / "models" / "qichunyuan-gongmen.glb")

    if plaque_png.exists():
        plaque_png.unlink()
    if tmp_dir.exists() and not any(tmp_dir.iterdir()):
        tmp_dir.rmdir()

    hero = add_camera("Cam_Hero", (-28.0, -40.0, 18.0), (0.0, -4.0, 3.0), lens=34.0)
    front = add_camera("Cam_Front", (0.0, -90.0, 6.0), (0.0, -2.0, 4.0), ortho_scale=72.0)
    side = add_camera("Cam_Side", (-90.0, -2.0, 6.0), (0.0, -2.0, 4.0), ortho_scale=72.0)
    oblique = add_camera("Cam_Oblique", (-50.0, -56.0, 42.0), (0.0, -2.0, 2.5), ortho_scale=84.0)
    render_standard_views(REPO_ROOT / "public" / "images" / "3d", "qichunyuan-gongmen", hero, front, side, oblique)


if __name__ == "__main__":
    main()
