#!/usr/bin/env python3
"""
鉴碧亭（jianbiting）—— 2026-12-28 重制（依《圆明园百景图志》「鉴碧亭平面图（道光时期格局）」）

格局（据图二）：
  - 绮春园宫门内西侧湖中，巨池南北向长湖；鉴碧亭居湖心方形小岛上，为重檐方亭、四面各显三间、四围有廊，
    外檐悬「鉴碧亭」匾（右起「亭碧鑑」）；岛周石驳岸，荷叶垂柳。
  - 亭东北一孔石券桥跨水连东岸（即敷春堂西宫门外跨溪桥）；又北原为木盖板桥，通北岸。
  - 湖之北端小岛为天心水面：南北向屋宇五间、前后有廊，前后各接抱厦三间（南临方沼，额为「玩鹤亭」）。
  - 西岸为正觉寺一带（西邻正觉寺）；东岸为敷春堂西宫门院墙与殿宇；湖南岸有值卫房。
"""
import argparse
import math
import random
import sys
from pathlib import Path

import bpy

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from ymy_kit import (
    MeshGroup, add_camera, build_standard_palette, clear_scene, export_glb,
    generate_plaque_texture, render_standard_views,
)
from ymy_env import (
    WATER_TOP, add_extra_mats, add_pavilion, add_plaque_board, add_wall_line,
    blossom_tree, land, lotus_patch, pine_tree, round_island, taihu_rock, water, willow_tree,
)

REPO_ROOT = SCRIPT_DIR.parents[1]
PUBLIC_DIR = REPO_ROOT / "public"


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description="鉴碧亭 三维复原底稿")
    ap.add_argument("--glb-only", action="store_true")
    ap.add_argument("--out", default=str(PUBLIC_DIR / "models" / "jianbiting.glb"))
    ap.add_argument("--renders", default=str(PUBLIC_DIR / "images" / "3d"))
    ap.add_argument("--samples", type=int, default=24)
    return ap.parse_args(argv)


def build(mats):
    env = MeshGroup("Terrain_Water", mats)
    pine_nat = MeshGroup("Landscape_Pines", mats)
    willow_nat = MeshGroup("Landscape_Willows", mats)
    rock_nat = MeshGroup("Landscape_Rocks", mats)
    blossom_nat = MeshGroup("Landscape_Blossoms", mats)

    # ---------- 1. 长湖水面与四岸 ----------
    water(env, 0, -8, 150, 170)                                   # 鉴碧亭前巨池（南北长湖）
    land(env, -64, -8, 60, 190, 0.5)                              # 西岸（正觉寺一侧）
    land(env, 58, -8, 60, 190, 0.5)                               # 东岸（敷春堂西宫门一侧）
    land(env, 0, -104, 240, 56, 0.5)                              # 南岸
    land(env, 0, 84, 240, 56, 0.5)                                # 北岸
    round_island(env, 0, -20, 12.0, 0.5)                          # 鉴碧亭小岛
    round_island(env, 0, 44, 11.0, 0.5)                           # 天心水面小岛
    for cx, cy, sx, sy in [(-34, -8, 1.2, 150), (32, -8, 1.2, 150), (0, -76, 64, 1.2), (0, 56, 64, 1.2)]:
        env.add_box((cx, cy, 0.16), (sx, sy, 0.7), "stone_bank")

    # 远端土山（北、东）
    for (mx, my, mr, sx, sy, sz) in [(70, 90, 30, 1.3, 0.8, 0.42), (-80, 80, 26, 1.2, 0.8, 0.4), (40, 130, 30, 1.4, 0.7, 0.36)]:
        env.add_sphere((mx, my, 0.4), mr, (sx, sy, sz), "hill_grass", seg=18, ring=10)

    # ---------- 2. 鉴碧亭：重檐方亭、四面各三间、四围廊 ----------
    g = MeshGroup("Bldg_Jianbiting", mats)
    z = g.add_xumizuo_platform(0, -20, 0.5, 18.0, 18.0, h=0.9, balustrades=True)
    add_pavilion(g, 0, -20, z0=z, size=11.6, col_h=3.6, tile_mk="roof_gray", trim_mk="roof_gray_rib",
                 double_eave=True, ridge_ratio=0.56, bays=3, col_r=0.19)
    g.finalize()
    add_plaque_board("Plaque_Jianbiting", (0, -20 - 6.2, z + 3.0), 2.8, 0.78, mats)

    # ---------- 3. 天心水面：南北向五间 + 前后廊 + 南北抱厦三间 ----------
    g = MeshGroup("Bldg_TianxinShuimian", mats)
    g.add_courtyard_hall(0, 44, z0=0.5, bays=5, bay_w=3.3, depth=6.2, col_h=3.3,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)
    g.add_courtyard_hall(0, 44 - 5.6, z0=0.5, bays=3, bay_w=3.0, depth=3.6, col_h=2.8,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)   # 南抱厦（玩鹤亭）
    g.add_courtyard_hall(0, 44 + 5.6, z0=0.5, bays=3, bay_w=3.0, depth=3.6, col_h=2.8,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)   # 北抱厦
    g.finalize()

    # ---------- 4. 桥：亭东北石券桥连东岸 + 北面盖板桥 ----------
    g = MeshGroup("Bldg_Bridges", mats)
    g.add_marble_bridge(19.2, -12.2, z_water=WATER_TOP, span=21.0, width=3.8, arch_rise=1.45, rot_z=math.radians(13.0))
    g.add_marble_bridge(0.0, 50.8, z_water=WATER_TOP, span=9.6, width=3.2, arch_rise=1.15, rot_z=math.radians(90.0))
    g.add_marble_bridge(18.8, 39.6, z_water=WATER_TOP, span=18.0, width=3.0, arch_rise=1.2, rot_z=math.radians(5.0))
    g.finalize()

    # ---------- 5. 东岸敷春堂西宫门 + 西岸正觉寺 + 南岸值卫房 ----------
    g = MeshGroup("Bldg_FuchuntangGate", mats)
    add_wall_line(g, 30.0, -20.0, 30.0, 60.0, z0=0.5, h=2.9, cap="roof_gray")
    add_wall_line(g, 30.0, 60.0, 66.0, 60.0, z0=0.5, h=2.9, cap="roof_gray")
    add_wall_line(g, 30.0, -20.0, 66.0, -20.0, z0=0.5, h=2.9, cap="roof_gray")
    g.add_courtyard_hall(36, 30, z0=0.5, bays=3, bay_w=3.6, depth=5.6, col_h=3.4,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)   # 西宫门
    g.add_courtyard_hall(50, 30, z0=0.5, bays=5, bay_w=3.6, depth=7.6, col_h=3.6,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=False)  # 宫门内正殿
    g.finalize()

    g = MeshGroup("Bldg_Zhengjuesi", mats)
    add_wall_line(g, -36.0, -30.0, -36.0, 56.0, z0=0.5, h=3.0, cap="roof_gray")
    g.add_courtyard_hall(-48, 10, z0=0.5, bays=5, bay_w=3.6, depth=7.0, col_h=3.4, tile_mk="roof_gray")
    g.add_courtyard_hall(-48, -4, z0=0.5, bays=5, bay_w=3.6, depth=7.0, col_h=3.4, tile_mk="roof_gray")
    g.add_courtyard_hall(-48, -22, z0=0.5, bays=3, bay_w=3.6, depth=5.6, col_h=3.2, tile_mk="roof_gray")
    g.finalize()

    g = MeshGroup("Bldg_Zhiweifang", mats)
    g.add_courtyard_hall(4, -70, z0=0.5, bays=3, bay_w=3.0, depth=4.0, col_h=2.8,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)
    g.finalize()

    # ---------- 6. 花木山石 ----------
    for i, (px, py) in enumerate([(-8.2, -16), (8.4, -17), (-7.6, -25), (8.0, -24), (0, -29.6)]):
        taihu_rock(rock_nat, px, py, 0.5, 2.2, 2.8 + (i % 2) * 0.6, seed=810 + i)
    for i, (px, py) in enumerate([(-6.5, -14.5), (6.2, -25.5), (3.0, -12.4)]):
        pine_tree(pine_nat, px, py, 0.55, h=5.6 + (i % 2) * 0.7, r=1.8, seed=830 + i)
    for i, (px, py) in enumerate([(-10.4, -22), (10.2, -22), (-4.0, -31.0), (5.0, -31.0), (-3.0, 37.0), (4.0, 37.0)]):
        willow_tree(willow_nat, px, py, 0.5, h=5.0, r=1.8, seed=850 + i)
    for i, (px, py) in enumerate([(-33.5, -40), (-33.0, -20), (-33.5, 0), (-33, 20), (-33, 44),
                                    (31.2, -12), (31.0, 8), (31.2, 44), (31.0, -32),
                                    (-10, -77), (12, -77), (-20, 79), (16, 79)]):
        willow_tree(willow_nat, px, py, 0.5, h=5.6 + (i % 2) * 0.5, r=1.9, seed=870 + i)
    for i, (px, py) in enumerate([(-40, 50), (44, 50), (-50, 30), (60, 30), (-20, 90), (30, 90)]):
        pine_tree(pine_nat, px, py, 0.5, h=6.0, r=2.0, seed=890 + i)
    for i, (px, py) in enumerate([(-30, 10), (48, 8), (-12, 62), (18, 62)]):
        blossom_tree(blossom_nat, px, py, 0.5, h=4.0, r=1.6, mk="blossom_pink", seed=910 + i)
    rng = random.Random(1811)
    lotus_patch(pine_nat, rng, 0, -20, 30, 28, n=46)
    lotus_patch(pine_nat, rng, 0, 44, 26, 20, n=26)

    env.finalize()
    for grp in (pine_nat, willow_nat, rock_nat, blossom_nat):
        grp.finalize()

    # ---------- 7. 远景（仅 hero 渲染） ----------
    far = MeshGroup("Scene_Far_Env", mats)
    far.add_box((0, 0, -0.75), (900, 900, 0.5), "grass")
    for (fx, fy, fr, fsx, fsy, fsz) in [(60, 180, 80, 1.9, 0.5, 0.5), (-180, 120, 70, 1.7, 0.5, 0.45), (200, -40, 60, 1.6, 0.5, 0.45)]:
        far.add_sphere((fx, fy, 0), fr, (fsx, fsy, fsz), "hill_grass", seg=18, ring=8)
    far_obj = far.finalize()
    return far_obj


def main():
    args = parse_args()
    clear_scene()
    tmp_dir = Path("/tmp/ymy_plaque_jianbiting")
    tmp_dir.mkdir(parents=True, exist_ok=True)
    plaque_png = generate_plaque_texture(tmp_dir / "plaque_jianbiting.png", ["亭", "碧", "鑑"], size=(1040, 280))
    mats = build_standard_palette(plaque_path=plaque_png)
    add_extra_mats(mats)
    far_obj = build(mats)
    far_obj.hide_render = True
    export_glb(args.out)
    if args.glb_only:
        return
    far_obj.hide_render = False
    hero = add_camera("Cam_Hero", (-50.0, -60.0, 30.0), (2.0, -6.0, 2.0), lens=30.0)
    front = add_camera("Cam_Front", (0.0, -132.0, 10.0), (0.0, -10.0, 4.0), ortho_scale=150.0)
    side = add_camera("Cam_Side", (-128.0, -10.0, 10.0), (0.0, -10.0, 4.0), ortho_scale=150.0)
    oblique = add_camera("Cam_Oblique", (-52.0, -78.0, 62.0), (0.0, -8.0, 2.0), ortho_scale=160.0)
    render_standard_views(args.renders, "jianbiting", hero, front, side, oblique,
                          hero_samples=args.samples, studio_samples=max(10, args.samples // 2),
                          studio_hide=[far_obj])


if __name__ == "__main__":
    main()
