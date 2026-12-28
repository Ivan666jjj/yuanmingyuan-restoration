#!/usr/bin/env python3
"""
生冬室（shengdongshi）—— 2026-12-28 重制（依《圆明园百景图志》「生冬室平面图（道光咸丰时期格局）」）

格局（据图二、条目文字）：
  - 生冬室位春泽斋池南，南北长 115 m、东西宽 130 m；为绮春园春、夏、秋、冬四序景观之一。
  - 生冬室为南向七间大殿，前（南）抱厦三间、后（北）抱厦五间，外檐悬「生冬室」匾（右起「室冬生」）；
    殿内中层设戏台（暖台），是清帝与皇太后听戏、侍膳之所。
  - 殿前（南）为清池；池南小岛为卧云轩（小殿三间 + 方亭）；东岸涵青榭、含韵等临水小殿；
    东有印月桥跨水道；西北含德园、时登楼；北倚土山，南望池岛，垂柳古松荷池。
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
    add_porched_hall, blossom_tree, land, lotus_patch, pine_tree, round_island,
    taihu_rock, water, willow_tree,
)

REPO_ROOT = SCRIPT_DIR.parents[1]
PUBLIC_DIR = REPO_ROOT / "public"


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description="生冬室 三维复原底稿")
    ap.add_argument("--glb-only", action="store_true")
    ap.add_argument("--out", default=str(PUBLIC_DIR / "models" / "shengdongshi.glb"))
    ap.add_argument("--renders", default=str(PUBLIC_DIR / "images" / "3d"))
    ap.add_argument("--samples", type=int, default=24)
    return ap.parse_args(argv)


def build(mats):
    env = MeshGroup("Terrain_Water", mats)
    pine_nat = MeshGroup("Landscape_Pines", mats)
    willow_nat = MeshGroup("Landscape_Willows", mats)
    rock_nat = MeshGroup("Landscape_Rocks", mats)
    blossom_nat = MeshGroup("Landscape_Blossoms", mats)

    # ---------- 1. 地块与池水 ----------
    land(env, 0, 22, 150, 48, 0.5)                                # 北岸陆地（生冬室一带）：y -2 .. 46
    water(env, 0, -24, 58, 46)                                    # 殿前清池：x -29..29, y -47 .. -1
    land(env, 0, -70, 150, 44, 0.5)                               # 湖南岸
    water(env, 52, -18, 10, 42)                                   # 东侧水道
    round_island(env, 0, -30, 9.0, 0.5)                           # 卧云轩小岛
    for cx, cy, sx, sy in [(0, -0.6, 60, 1.0), (-29.4, -24, 1.0, 30), (29.4, -24, 1.0, 30), (0, -47.4, 60, 1.0)]:
        env.add_box((cx, cy, 0.15), (sx, sy, 0.7), "stone_bank")

    HILLS = [(-40, 44, 0.4, 22, 1.2, 0.8, 0.44), (30, 40, 0.4, 18, 1.3, 0.7, 0.38), (-30, -60, 0.4, 16, 1.2, 0.7, 0.34)]
    for (mx, my, mz, mr, sx, sy, sz) in HILLS:
        env.add_sphere((mx, my, mz), mr, (sx, sy, sz), "hill_grass", seg=20, ring=12)

    def hill_surface(x, y):
        best = 0.5
        for (mx, my, mz, mr, sx, sy, sz) in HILLS:
            q = 1.0 - ((x - mx) / (mr * sx)) ** 2 - ((y - my) / (mr * sy)) ** 2
            if q > 0:
                best = max(best, mz + mr * sz * math.sqrt(q))
        return best

    # ---------- 2. 生冬室（七间 + 前抱厦三间 + 后抱厦五间） ----------
    g = MeshGroup("Bldg_Shengdongshi", mats)
    add_porched_hall(g, 0, 16, z0=0.5, bays=7, bay_w=3.0, depth=6.4, col_h=3.7,
                     front_porch=3, rear_porch=5, tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=False)
    g.finalize()
    add_plaque_board("Plaque_Shengdongshi", (0, 16 - 3.2 - 2.3 - 1.9, 3.6), 2.4, 0.66, mats)

    # ---------- 3. 东岸涵青榭、含韵 ----------
    g = MeshGroup("Bldg_Hanqingxie", mats)
    g.add_courtyard_hall(30, 4.0, z0=0.5, bays=3, bay_w=3.0, depth=4.4, col_h=2.9,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)
    g.add_courtyard_hall(38, 8.0, z0=0.5, bays=3, bay_w=2.8, depth=4.0, col_h=2.8,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)
    g.finalize()

    # ---------- 4. 卧云轩小岛（小殿三间 + 方亭） ----------
    g = MeshGroup("Bldg_Woyunxuan", mats)
    g.add_courtyard_hall(-3, -29, z0=0.5, bays=3, bay_w=3.0, depth=4.6, col_h=3.0,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)
    zp = g.add_xumizuo_platform(6.5, -31.0, 0.5, 6.6, 6.6, h=0.55, balustrades=False)
    add_pavilion(g, 6.5, -31.0, z0=zp, size=4.4, col_h=3.0, tile_mk="roof_gray", trim_mk="roof_gray_rib",
                 double_eave=True, ridge_ratio=0.52)
    g.finalize()

    # ---------- 5. 桥：岛北石桥、东侧印月桥 ----------
    g = MeshGroup("Bldg_Bridges", mats)
    g.add_marble_bridge(0.0, -15.0, z_water=WATER_TOP, span=19.0, width=3.6, arch_rise=1.4, rot_z=math.radians(90.0))
    g.add_marble_bridge(52.0, -6.0, z_water=WATER_TOP, span=13.0, width=3.4, arch_rise=1.2, rot_z=math.radians(0.0))
    g.finalize()

    # ---------- 6. 西北含德园、时登楼 + 值房 ----------
    g = MeshGroup("Bldg_Handeyuan", mats)
    g.add_courtyard_hall(-52, 28, z0=0.5, bays=3, bay_w=3.0, depth=4.6, col_h=2.9,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)
    add_double_eave_hall(g, -42, 26, z0=0.5, bays=3, bay_w=3.2, depth=4.8, col_h=3.2,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True, upper_scale=0.82)
    g.add_courtyard_hall(22, 26, z0=0.5, bays=3, bay_w=3.0, depth=4.4, col_h=2.8,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)
    g.finalize()

    # ---------- 7. 花木山石 ----------
    for i, (px, py) in enumerate([(-6, 0.5), (6, 0.5), (-26, 2), (26, 1)]):
        taihu_rock(rock_nat, px, py, 0.55, 2.4, 2.8 + (i % 2) * 0.6, seed=730 + i)
    for i, (px, py) in enumerate([(-8.6, -30), (8.6, -26), (-5, -36.5), (2.5, -36.2)]):
        taihu_rock(rock_nat, px, py, 0.55, 2.0, 2.6, seed=750 + i)
    for i, (px, py) in enumerate([(-18, 30), (12, 32), (34, 34), (-28, 38), (44, 22)]):
        pz = hill_surface(px, py) - 0.3
        pine_tree(pine_nat, px, py, max(0.5, pz), h=6.0 + (i % 3) * 0.7, r=1.9, seed=770 + i)
    for i, (px, py) in enumerate([(-3, -24), (3, -24), (-7.5, -33), (6.5, -37)]):
        willow_tree(willow_nat, px, py, 0.5, h=4.8, r=1.7, seed=790 + i)
    for i, (px, py) in enumerate([(-30, -2.5), (-16, -2.2), (16, -2.2), (30, -2.4), (-42, 4), (46, 4), (-20, -50), (20, -50)]):
        willow_tree(willow_nat, px, py, 0.5, h=5.4, r=1.9, seed=810 + i)
    for i, (px, py) in enumerate([(-52, 16), (40, 14)]):
        blossom_tree(blossom_nat, px, py, 0.5, h=4.0, r=1.5, mk="blossom_pink", seed=830 + i)
    rng = random.Random(1807)
    lotus_patch(pine_nat, rng, 0, -24, 38, 16, n=44)

    env.finalize()
    for grp in (pine_nat, willow_nat, rock_nat, blossom_nat):
        grp.finalize()

    far = MeshGroup("Scene_Far_Env", mats)
    far.add_box((0, 0, -0.75), (900, 900, 0.5), "grass")
    for (fx, fy, fr, fsx, fsy, fsz) in [(-30, 150, 70, 1.8, 0.5, 0.5), (150, 110, 60, 1.7, 0.5, 0.45), (-160, 40, 60, 1.6, 0.5, 0.45), (20, -160, 70, 1.8, 0.5, 0.4)]:
        far.add_sphere((fx, fy, 0), fr, (fsx, fsy, fsz), "hill_grass", seg=18, ring=8)
    far_obj = far.finalize()
    return far_obj


def main():
    args = parse_args()
    clear_scene()
    tmp_dir = Path("/tmp/ymy_plaque_shengdongshi")
    tmp_dir.mkdir(parents=True, exist_ok=True)
    plaque_png = generate_plaque_texture(tmp_dir / "plaque_shengdongshi.png", ["室", "冬", "生"], size=(1040, 280))
    mats = build_standard_palette(plaque_path=plaque_png)
    add_extra_mats(mats)
    far_obj = build(mats)
    far_obj.hide_render = True
    export_glb(args.out)
    if args.glb_only:
        return
    far_obj.hide_render = False
    hero = add_camera("Cam_Hero", (-62.0, -66.0, 34.0), (0.0, 0.0, 2.0), lens=30.0)
    front = add_camera("Cam_Front", (0.0, -128.0, 10.0), (0.0, 0.0, 4.0), ortho_scale=140.0)
    side = add_camera("Cam_Side", (-140.0, 0.0, 10.0), (0.0, 0.0, 4.0), ortho_scale=140.0)
    oblique = add_camera("Cam_Oblique", (-56.0, -66.0, 62.0), (0.0, 0.0, 2.0), ortho_scale=150.0)
    render_standard_views(args.renders, "shengdongshi", hero, front, side, oblique,
                          hero_samples=args.samples, studio_samples=max(10, args.samples // 2),
                          studio_hide=[far_obj])


if __name__ == "__main__":
    main()
