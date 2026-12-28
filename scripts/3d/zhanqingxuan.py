#!/usr/bin/env python3
"""
湛清轩（zhanqingxuan）—— 2026-12-28 重制（依《圆明园百景图志》「湛清轩平面图（嘉庆后期格局）」）

格局（据图二）：
  - 湛清轩居澄心堂东北湖中小岛上，为敞厅三间、四围廊，灰瓦歇山，外檐悬「湛清轩」匾（右起「軒清湛」）；
    三间敞厅各面宽 3.20 m、进深 4.48 m，周围廊各深 1.41 m；岛周太湖石叠岸，水木清华。
  - 岛东侧三间过河厅跨水连东岸；过河厅之南为库房二间、楼房三间（每间约 3.0–3.2 m）。
  - 过河厅之东界墙向北折而西，墙设滴远门（砖门）；东南为正觉寺；南岸有挹爽亭（四方亭）；西北长河出口水城关。
运行：
  blender --background --python scripts/3d/zhanqingxuan.py -- --glb-only --out /tmp/ymy_rework/zhanqingxuan/models/zhanqingxuan.glb
  blender --background --python scripts/3d/zhanqingxuan.py -- --out /tmp/ymy_rework/zhanqingxuan/models/zhanqingxuan.glb --renders /tmp/ymy_rework/zhanqingxuan/images/3d --samples 20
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
    WATER_TOP, add_double_eave_hall, add_extra_mats, add_pavilion, add_plaque_board,
    add_wall_line, blossom_tree, land, lotus_patch, pine_tree, round_island, taihu_rock,
    water, willow_tree,
)

REPO_ROOT = SCRIPT_DIR.parents[1]
PUBLIC_DIR = REPO_ROOT / "public"


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description="湛清轩 三维复原底稿")
    ap.add_argument("--glb-only", action="store_true")
    ap.add_argument("--out", default=str(PUBLIC_DIR / "models" / "zhanqingxuan.glb"))
    ap.add_argument("--renders", default=str(PUBLIC_DIR / "images" / "3d"))
    ap.add_argument("--samples", type=int, default=24)
    return ap.parse_args(argv)


def build(mats):
    env = MeshGroup("Terrain_Water", mats)
    pine_nat = MeshGroup("Landscape_Pines", mats)
    willow_nat = MeshGroup("Landscape_Willows", mats)
    rock_nat = MeshGroup("Landscape_Rocks", mats)
    blossom_nat = MeshGroup("Landscape_Blossoms", mats)

    # ---------- 1. 湖面、湖心岛与四岸 ----------
    water(env, 0, -4, 150, 130)                                   # 澄心堂东北湖面
    land(env, 52, -4, 56, 130, 0.5)                               # 东岸（含正觉寺、界墙）
    land(env, 0, -62, 150, 40, 0.5)                               # 南岸（挹爽亭一带）
    land(env, 0, 56, 150, 40, 0.5)                                # 北岸
    land(env, -58, -4, 40, 130, 0.5)                              # 西岸
    round_island(env, 0, -2, 10.5, 0.5)                           # 湛清轩小岛（径约 21 m）
    # 岸线石驳
    for cx, cy, sx, sy in [(24, -4, 1.2, 100), (-38, -4, 1.2, 100), (5, -42, 80, 1.2), (5, 36, 80, 1.2)]:
        env.add_box((cx, cy, 0.16), (sx, sy, 0.7), "stone_bank")

    # 正觉寺一带的远景土山（东、北）
    for (mx, my, mr, sx, sy, sz) in [(74, 26, 26, 1.2, 0.8, 0.42), (70, 60, 22, 1.3, 0.7, 0.4), (-70, 40, 24, 1.2, 0.7, 0.4)]:
        env.add_sphere((mx, my, 0.4), mr, (sx, sy, sz), "hill_grass", seg=18, ring=10)

    # ---------- 2. 湛清轩敞厅三间（四围廊，灰瓦歇山） ----------
    g = MeshGroup("Bldg_Zhanqingxuan", mats)
    z1 = g.add_xumizuo_platform(0, -2, 0.5, 15.4, 9.8, h=0.75, balustrades=True)
    g.add_column_grid(0, -2, z1, 12.4, 7.3, 3, col_h=3.0, col_r=0.16)
    g.add_eave_bracket_band(0, -2, z1 + 3.0, 12.4, 7.3, 3)
    g.add_qing_roof(0, -2, z1 + 3.0, 12.4, 7.3, ridge_h=2.5, tile_mk="roof_gray", trim_mk="roof_gray_rib")
    g.finalize()
    add_plaque_board("Plaque_Zhanqingxuan", (0, -2 - 3.65 - 0.55, z1 + 2.55), 2.2, 0.62, mats)

    # ---------- 3. 过河厅（岛东三间跨水连东岸）+ 库房 / 楼房 ----------
    g = MeshGroup("Bldg_GuoheHall", mats)
    g.add_box((15.0, -2, 0.34), (11.0, 5.6, 0.62), "stone_bank")        # 跨水石基 x 9.5..20.5
    g.add_courtyard_hall(15.0, -2, z0=0.55, bays=3, bay_w=3.0, depth=3.6, col_h=2.9,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)
    g.finalize()
    g = MeshGroup("Bldg_Kufang", mats)
    g.add_courtyard_hall(17.0, -11.0, z0=0.5, bays=2, bay_w=3.04, depth=3.4, col_h=2.8,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)
    g.finalize()
    g = MeshGroup("Bldg_Loufang", mats)
    add_double_eave_hall(g, 17.0, -19.0, z0=0.5, bays=3, bay_w=3.2, depth=3.6, col_h=2.9,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True, upper_scale=0.84)
    g.finalize()

    # ---------- 4. 界墙 + 滴远门 ----------
    g = MeshGroup("Bldg_Wall_Gate", mats)
    add_wall_line(g, 26.0, -30.0, 26.0, 18.0, z0=0.5, h=2.8, thick=0.7, mat="wall_palace_red", cap="roof_gray")
    add_wall_line(g, 26.0, 18.0, 44.0, 18.0, z0=0.5, h=2.8, thick=0.7, mat="wall_palace_red", cap="roof_gray")
    # 滴远门（砖门三间）
    g.add_box((26.0, 2.0, 2.1), (2.2, 5.0, 3.4), "wall_palace_red")
    g.add_box((26.0, 2.0, 4.0), (3.4, 6.2, 0.5), "roof_gray")
    g.finalize()

    # ---------- 5. 南岸挹爽亭 + 西北水城关 + 值房 ----------
    g = MeshGroup("Bldg_YishuangTing", mats)
    z = g.add_xumizuo_platform(2, -45, 0.5, 7.4, 7.4, h=0.6, balustrades=False)
    add_pavilion(g, 2, -45, z0=z, size=4.4, col_h=2.9, tile_mk="roof_gray", trim_mk="roof_gray_rib")
    g.finalize()

    g = MeshGroup("Bldg_Shuichengguan", mats)
    g.add_box((-20.0, 20.0, 1.6), (2.0, 6.0, 2.6), "stone_bank")
    g.add_box((-16.5, 20.0, 1.6), (2.0, 6.0, 2.6), "stone_bank")
    g.add_box((-18.2, 20.0, 4.3), (9.0, 2.4, 0.5), "roof_gray")
    g.finalize()

    g = MeshGroup("Bldg_Zhifang", mats)
    g.add_courtyard_hall(32, 10, z0=0.5, bays=3, bay_w=3.0, depth=3.6, col_h=2.8,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)
    g.finalize()

    # ---------- 6. 正觉寺（东南，界墙外，一进院落示意） ----------
    g = MeshGroup("Bldg_Zhengjuesi", mats)
    add_wall_line(g, 30.0, -34.0, 54.0, -34.0, z0=0.5, h=3.0)
    add_wall_line(g, 54.0, -34.0, 54.0, -6.0, z0=0.5, h=3.0)
    add_wall_line(g, 30.0, -6.0, 54.0, -6.0, z0=0.5, h=3.0)
    g.add_courtyard_hall(42, -10, z0=0.5, bays=3, bay_w=3.6, depth=6.0, col_h=3.4, tile_mk="roof_gray")
    g.add_courtyard_hall(42, -19, z0=0.5, bays=5, bay_w=3.6, depth=7.0, col_h=3.6, tile_mk="roof_gray")
    g.add_courtyard_hall(42, -28, z0=0.5, bays=5, bay_w=3.8, depth=8.4, col_h=3.8, tile_mk="roof_gray")
    g.finalize()

    # ---------- 7. 花木山石 ----------
    for i, (px, py) in enumerate([(-5.5, 2.5), (5.8, 2.6), (-6.2, -6.8), (5.4, -7.4), (0.5, 5.6)]):
        taihu_rock(rock_nat, px, py, 0.55, 2.0, 2.8 + (i % 2) * 0.7, seed=800 + i)
    for i, (px, py) in enumerate([(-4.8, 0.2), (4.6, -1.2), (1.5, -8.6)]):
        pine_tree(pine_nat, px, py, 0.55, h=5.2 + (i % 2) * 0.8, r=1.7, seed=820 + i)
    for i, (px, py) in enumerate([(-8.6, 3.4), (8.2, 4.4), (-9.4, -8.2), (8.6, -9.0)]):
        willow_tree(willow_nat, px, py, 0.5, h=4.8, r=1.7, seed=840 + i)
    for i, (px, py) in enumerate([(-25.8, -6), (-25.2, 6), (-25.6, 16), (23.2, -18), (22.8, 12), (22.2, -24), (-4, -39.5), (8, -39.5)]):
        willow_tree(willow_nat, px, py, 0.5, h=5.6 + (i % 2) * 0.6, r=1.9, seed=860 + i)
    for i, (px, py) in enumerate([(-16, -36), (14, -36), (-30, 30), (30, 28), (44, 24), (20, 30)]):
        pine_tree(pine_nat, px, py, 0.5, h=5.6, r=1.9, seed=880 + i)
    for i, (px, py) in enumerate([(-10, -35), (10, 34), (-28, 4), (48, -2)]):
        blossom_tree(blossom_nat, px, py, 0.5, h=4.0, r=1.6, mk="blossom_pink", seed=900 + i)
    rng = random.Random(1814)
    lotus_patch(pine_nat, rng, 0, -2, 22, 18, n=40)             # 环岛荷叶（用浅绿荷叶色，单独一组放在 landscape）

    env.finalize()
    for grp in (pine_nat, willow_nat, rock_nat, blossom_nat):
        grp.finalize()

    # ---------- 8. 远景（仅 hero 渲染） ----------
    far = MeshGroup("Scene_Far_Env", mats)
    far.add_box((0, 0, -0.75), (900, 900, 0.5), "grass")
    for (fx, fy, fr, fsx, fsy, fsz) in [(40, 140, 70, 1.8, 0.5, 0.5), (-150, 130, 60, 1.7, 0.5, 0.5), (190, 20, 60, 1.5, 0.5, 0.45)]:
        far.add_sphere((fx, fy, 0), fr, (fsx, fsy, fsz), "hill_grass", seg=18, ring=8)
    far_obj = far.finalize()
    return far_obj


def main():
    args = parse_args()
    clear_scene()
    tmp_dir = Path("/tmp/ymy_plaque_zhanqingxuan")
    tmp_dir.mkdir(parents=True, exist_ok=True)
    plaque_png = generate_plaque_texture(tmp_dir / "plaque_zhanqingxuan.png", ["軒", "清", "湛"], size=(1040, 280))
    mats = build_standard_palette(plaque_path=plaque_png)
    add_extra_mats(mats)
    far_obj = build(mats)
    far_obj.hide_render = True
    export_glb(args.out)
    if args.glb_only:
        return
    far_obj.hide_render = False
    hero = add_camera("Cam_Hero", (-36.0, -46.0, 26.0), (2.0, -3.0, 2.5), lens=31.0)
    front = add_camera("Cam_Front", (0.0, -92.0, 8.0), (2.0, -4.0, 3.0), ortho_scale=92.0)
    side = add_camera("Cam_Side", (-92.0, -4.0, 8.0), (0.0, -4.0, 3.0), ortho_scale=92.0)
    oblique = add_camera("Cam_Oblique", (-44.0, -44.0, 52.0), (2.0, -4.0, 2.0), ortho_scale=104.0)
    render_standard_views(args.renders, "zhanqingxuan", hero, front, side, oblique,
                          hero_samples=args.samples, studio_samples=max(10, args.samples // 2),
                          studio_hide=[far_obj])


if __name__ == "__main__":
    main()
