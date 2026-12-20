#!/usr/bin/env python3
"""
得全阁（dequange）Blender 5.3.1 参数化精修重建脚本（替换 Auto-15 简略无驳岸方块白模）。

依据 `sceneEvidence.json` / 《圆明园百景图志》条目摘要：
- 位于思永斋西侧稍南对岸，建成于乾隆十二年（1747）；
- 重檐正楼三间，两山接抱厦楼各一间，下檐前后接抱厦各一间；
- 绿色琉璃剪边、中心布筒板瓦，朱红油漆彩画；正楼额曰“天心水面”（繁体右起「面水心天」）；
- 配 dressed-stone 临水驳岸半岛、木质码头、南北配楼、太湖石叠山与松柳。

Usage:
  /snap/bin/blender --background --python scripts/3d/dequange.py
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


def add_timber_dock(grp, cx, cy, z_water=-0.05, width=4.6, depth=3.2):
    """Add a lakeside stepped timber boat dock dipping neatly into the water."""
    for i in range(4):
        t = i / 3.0
        sy = cy - depth * 0.5 * t
        sz = z_water + 0.42 - t * 0.36
        grp.add_box((cx, sy, sz), (width, depth * 0.32, 0.14), "bark_brown")
    for sx in (-width * 0.45, width * 0.45):
        grp.add_cylinder((cx + sx, cy - depth * 0.46, z_water + 0.25), 0.12, 0.85, "bark_brown", segments=8)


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
    # 1. Bounded lake + dressed-stone embankment terrace peninsula + timber docks
    env = MeshGroup("DQG_Lake_Embankment", mats)
    env.add_box((0.0, 0.0, -0.36), (66.0, 62.0, 0.52), "water_lake")
    # Main stone-revetted waterfront peninsula
    env.add_box((0.0, 7.5, 0.04), (42.0, 26.0, 0.68), "grass")
    env.add_box((0.0, -5.8, 0.08), (42.8, 1.1, 0.76), "stone_bank")
    env.add_box((-21.3, 7.5, 0.08), (1.1, 26.8, 0.76), "stone_bank")
    env.add_box((21.3, 7.5, 0.08), (1.1, 26.8, 0.76), "stone_bank")
    # Broad dressed-stone riverside promenade terrace
    env.add_box((0.0, 3.0, 0.40), (34.0, 17.0, 0.09), "paving_court")
    # Timber boat docks projecting cleanly over the lake edge
    add_timber_dock(env, -12.5, -6.4, z_water=-0.05, width=5.2, depth=3.4)
    add_timber_dock(env, 12.5, -6.4, z_water=-0.05, width=4.8, depth=3.2)
    env.finalize()

    # 2. Central 2-story double-eave main tower (得全阁) + front/rear lean-to porches + flanking side annex pavilions
    arch = MeshGroup("DQG_Architecture", mats)
    z1 = arch.add_xumizuo_platform(0.0, 4.5, 0.42, 16.4, 11.4, h=0.95, balustrades=True)
    # Story 1 (3-bay main body + front/rear lean-to annex bays)
    arch.add_column_grid(0.0, 4.5, z1, 11.8, 7.8, bays=3, col_h=3.7, col_r=0.18)
    arch.add_eave_bracket_band(0.0, 4.5, z1 + 3.7, 11.8, 7.8, bays=3)
    arch.add_qing_roof(0.0, 4.5, z1 + 3.7, 12.4, 8.2, ridge_h=2.45, tile_mk="roof_gray", trim_mk="glaze_green", skip_ridge=True)
    # Front lean-to porch (前抱厦)
    arch.add_column_grid(0.0, -0.5, z1, 5.8, 2.8, bays=1, col_h=3.15, col_r=0.15)
    arch.add_qing_roof(0.0, -0.5, z1 + 3.15, 6.2, 3.2, ridge_h=1.25, tile_mk="roof_gray", trim_mk="glaze_green", rolled=True)
    # Story 2 (upper double-eave main hall with surrounding balcony)
    z2 = z1 + 4.85
    arch.add_box((0.0, 4.5, z2 + 0.35), (10.6, 6.8, 0.72), "marble_white")
    arch.add_column_grid(0.0, 4.5, z2 + 0.70, 9.8, 6.0, bays=3, col_h=3.15, col_r=0.15)
    arch.add_eave_bracket_band(0.0, 4.5, z2 + 3.85, 9.8, 6.0, bays=3)
    arch.add_qing_roof(0.0, 4.5, z2 + 3.85, 10.6, 6.8, ridge_h=3.25, tile_mk="roof_gray", trim_mk="glaze_green")

    # Main plaque "面水心天" dropped cleanly below eave shadow facing hero camera
    add_plaque_board("DQG_Plaque_Main", (0.0, 1.18, z2 + 3.04), 2.8, 0.72, mats, mat_key="plaque_main")

    # Flanking left & right (north/south) side annex halls (两山抱厦楼 / 配楼)
    arch.add_courtyard_hall(
        -11.8, 1.8, z0=0.42, bays=3, bay_w=2.9, depth=5.4, col_h=3.15,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True, rot_z=math.radians(8.0),
    )
    arch.add_courtyard_hall(
        11.8, 1.8, z0=0.42, bays=3, bay_w=2.9, depth=5.4, col_h=3.15,
        tile_mk="roof_gray", trim_mk="glaze_green", rolled=True, rot_z=math.radians(-8.0),
    )
    arch.add_corridor((-6.8, 3.6), (-9.2, 3.2), z0=0.42, width=2.0, height=2.75)
    arch.add_corridor((6.8, 3.6), (9.2, 3.2), z0=0.42, width=2.0, height=2.75)

    # Low lakeside marble balustrade segments flanking docks
    for bx in (-3.6, 3.6):
        arch.add_box((bx, -5.2, 0.88), (5.8, 0.14, 0.72), "marble_white")
        for dx in (-2.8, 0.0, 2.8):
            arch.add_box((bx + dx, -5.2, 1.00), (0.20, 0.20, 1.05), "marble_white")
    arch.finalize()

    # 3. Prominent Taihu rockeries, pines, willows & lotus pads
    nat = MeshGroup("DQG_Landscape", mats)
    for rx, ry, rs in [(6.8, -2.5, 1.25), (-6.8, -2.5, 1.1), (16.5, 8.8, 1.4), (-16.8, 8.5, 1.35)]:
        nat.add_sphere((rx, ry, 1.05), 1.05 * rs, (1.35, 1.1, 0.88), "rock_taihu", seg=8, ring=6)
        nat.add_sphere((rx + 1.0, ry - 0.5, 0.82), 0.78 * rs, (1.1, 0.95, 0.80), "rock_taihu", seg=8, ring=6)

    rng = random.Random(1747)
    for _ in range(30):
        lx = rng.uniform(-22.0, 22.0)
        ly = rng.uniform(-16.5, -7.8)
        nat.add_cylinder((lx, ly, -0.07), rng.uniform(0.35, 0.65), 0.04, "willow_leaf", segments=10)

    for wx, wy, wh in [(-18.2, -2.2, 6.2), (18.2, -2.0, 6.0), (-15.5, 13.5, 6.5)]:
        add_soft_willow(nat, wx, wy, 0.36, h=wh, r=1.95)

    nat.add_tree_cluster(
        [(10.2, 12.8, 0.36), (16.2, 12.2, 0.36), (-10.8, 13.2, 0.36), (0.0, 15.2, 0.36)],
        style="pine", seed=1747,
    )
    nat.add_tree_cluster([(19.0, 4.5, 0.36), (-18.5, 4.2, 0.36)], style="ginkgo", seed=1860)
    nat.finalize()


def main():
    clear_scene()
    tmp_dir = SCRIPT_DIR / "_tmp_plaques"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    plaque_png = generate_plaque_texture(
        tmp_dir / "plaque_dequange.png",
        ["面", "水", "心", "天"],
        size=(1080, 270),
    )
    mats = build_standard_palette(plaque_path=plaque_png)
    build_scene(mats)
    export_glb(REPO_ROOT / "public" / "models" / "dequange.glb")

    if plaque_png.exists():
        plaque_png.unlink()
    if tmp_dir.exists() and not any(tmp_dir.iterdir()):
        tmp_dir.rmdir()

    hero = add_camera("Cam_Hero", (-25.0, -34.0, 16.5), (0.0, 3.0, 4.0), lens=34.0)
    front = add_camera("Cam_Front", (0.0, -84.0, 6.5), (0.0, 3.0, 4.5), ortho_scale=68.0)
    side = add_camera("Cam_Side", (-84.0, 3.0, 6.5), (0.0, 3.0, 4.5), ortho_scale=68.0)
    oblique = add_camera("Cam_Oblique", (-46.0, -52.0, 40.0), (0.0, 3.0, 3.2), ortho_scale=80.0)
    render_standard_views(REPO_ROOT / "public" / "images" / "3d", "dequange", hero, front, side, oblique)


if __name__ == "__main__":
    main()
