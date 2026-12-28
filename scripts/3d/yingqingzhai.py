#!/usr/bin/env python3
"""
映清斋（yingqingzhai）—— 2026-12-28 重制（依《圆明园百景图志》「映清斋平面图（乾隆中期格局）」）

格局（据图二、条目文字）：
  - 长春园玉玲珑馆之南，乾隆三十一年（1766）新建，占地 5000 m²、建筑面积 1100 m²。
  - 映清斋为东北斜向钟式书斋九间，三面临池，左右为弓形游廊亦面水，外檐悬「映清斋」匾（右起「齋清映」）。
  - 临池重檐四方亭昭旷亭（池北）；池南晴望楼（南向楼上下各五间）；池东敞厅月香水影（朝东三间）。
  - 西院益思堂（三间）、豁如室（五间）、陶嘉书屋；东南六方亭，西侧云容水态；西北石桥跨水。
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
    add_wall_line, blossom_tree, land, lotus_patch, pine_tree, taihu_rock, water, willow_tree,
)

REPO_ROOT = SCRIPT_DIR.parents[1]
PUBLIC_DIR = REPO_ROOT / "public"


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description="映清斋 三维复原底稿")
    ap.add_argument("--glb-only", action="store_true")
    ap.add_argument("--out", default=str(PUBLIC_DIR / "models" / "yingqingzhai.glb"))
    ap.add_argument("--renders", default=str(PUBLIC_DIR / "images" / "3d"))
    ap.add_argument("--samples", type=int, default=24)
    return ap.parse_args(argv)


def build(mats):
    env = MeshGroup("Terrain_Water", mats)
    pine_nat = MeshGroup("Landscape_Pines", mats)
    willow_nat = MeshGroup("Landscape_Willows", mats)
    rock_nat = MeshGroup("Landscape_Rocks", mats)
    blossom_nat = MeshGroup("Landscape_Blossoms", mats)

    # ---------- 1. 池水与环池陆地 ----------
    water(env, 0, 0, 110, 90)
    land(env, 0, -26, 100, 26, 0.5)                               # 南岸：y -39..-13
    land(env, -34, 2, 22, 52, 0.5)                                # 西岸：x -45..-23
    land(env, 30, 4, 32, 56, 0.5)                                 # 东岸半岛：x 14..46
    land(env, 0, 26, 70, 18, 0.5)                                 # 北岸：y 17..35
    # 池岸石驳
    for cx, cy, sx, sy in [(0, -12.6, 56, 1.0), (-23.4, 2, 1.0, 30), (14.4, 4, 1.0, 30), (0, 17.4, 44, 1.0)]:
        env.add_box((cx, cy, 0.15), (sx, sy, 0.7), "stone_bank")

    HILLS = [(-36, 30, 0.4, 14, 1.2, 0.8, 0.40), (36, 32, 0.4, 16, 1.2, 0.8, 0.40), (-44, -20, 0.4, 14, 1.2, 0.8, 0.36)]
    for (mx, my, mz, mr, sx, sy, sz) in HILLS:
        env.add_sphere((mx, my, mz), mr, (sx, sy, sz), "hill_grass", seg=20, ring=12)

    # ---------- 2. 映清斋：九间斜向书斋 + 左右弓形游廊 ----------
    g = MeshGroup("Bldg_Yingqingzhai", mats)
    rz = math.radians(-42.0)
    g.add_courtyard_hall(21, 9, z0=0.5, bays=9, bay_w=2.4, depth=5.4, col_h=3.3,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True, rot_z=rz)
    g.finalize()
    # 匾额（斜向，悬于朝向池心的正立面）
    add_plaque_board("Plaque_Yingqingzhai",
                     (21 + math.sin(rz) * (2.7 + 1.0), 9 - math.cos(rz) * (2.7 + 1.0), 4.25),
                     2.2, 0.6, mats, rot_z=rz)

    g = MeshGroup("Arch_BowCorridors", mats)
    # 左右弓形游廊：用折线（三段）近似弧形，均面水
    def bow(px, py, ang, sgn):
        segs = [(-8.0, 0.0, -46.0), (-3.0, 3.2, -12.0), (3.0, 3.2, 12.0), (8.0, 0.0, 46.0)]
        pts = []
        for (lx, ly, da) in segs:
            a = ang + math.radians(da)
            pts.append((px - lx, py - ly - 5.0 * sgn, a))
        for i in range(3):
            g.add_corridor((pts[i][0], pts[i][1]), (pts[i + 1][0], pts[i + 1][1]), z0=0.5, width=2.0, height=2.7)
    bow(21, 9, rz, 1)
    bow(21, 9, rz, -1)
    g.finalize()

    # ---------- 3. 昭旷亭（临池重檐四方亭） ----------
    g = MeshGroup("Bldg_Zhaokuangting", mats)
    zp = g.add_xumizuo_platform(0, 13.0, 0.5, 9.4, 9.4, h=0.7, balustrades=True)
    add_pavilion(g, 0, 13.0, z0=zp, size=6.6, col_h=3.6, tile_mk="roof_gray", trim_mk="roof_gray_rib",
                 double_eave=True, ridge_ratio=0.52)
    g.finalize()

    # ---------- 4. 晴望楼（池南，南向楼上下各五间） ----------
    g = MeshGroup("Bldg_Qingwanglou", mats)
    add_double_eave_hall(g, 2, -19.0, z0=0.5, bays=5, bay_w=3.2, depth=5.2, col_h=3.5,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True, upper_scale=0.82)
    g.finalize()

    # ---------- 5. 月香水影（池上朝东敞厅三间）＋ 陶嘉书屋 ＋ 六方亭 ----------
    g = MeshGroup("Bldg_YuexiangShuiying", mats)
    g.add_courtyard_hall(8.5, -5.0, z0=0.5, bays=3, bay_w=2.9, depth=4.2, col_h=2.9,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True, rot_z=math.pi / 2)
    g.add_courtyard_hall(7.0, -18.5, z0=0.5, bays=3, bay_w=2.9, depth=4.2, col_h=2.9,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)   # 陶嘉书屋
    g.finalize()
    g = MeshGroup("Bldg_Liufangting", mats)
    zp = g.add_xumizuo_platform(27.0, -15.0, 0.5, 6.4, 6.4, h=0.5, balustrades=False)
    add_pavilion(g, 27.0, -15.0, z0=zp, size=4.6, col_h=2.9, tile_mk="roof_gray", trim_mk="roof_gray_rib")
    g.finalize()

    # ---------- 6. 西院：益思堂（三间）、豁如室（五间）、云容水态 ----------
    g = MeshGroup("Bldg_Xiyuan", mats)
    g.add_courtyard_hall(-28, -4.0, z0=0.5, bays=3, bay_w=3.2, depth=5.4, col_h=3.3,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)    # 益思堂
    g.add_courtyard_hall(-30, 9.0, z0=0.5, bays=5, bay_w=3.0, depth=5.4, col_h=3.3,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)    # 豁如室
    g.add_courtyard_hall(-37, 0.0, z0=0.5, bays=3, bay_w=2.8, depth=4.0, col_h=2.8,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True, rot_z=math.pi / 2)  # 云容水态
    g.finalize()

    # ---------- 7. 西北石桥 ----------
    g = MeshGroup("Bldg_Bridge", mats)
    g.add_marble_bridge(-12.0, 21.0, z_water=WATER_TOP, span=12.0, width=3.0, arch_rise=1.1, rot_z=math.radians(42.0))
    g.finalize()

    # ---------- 8. 花木山石 ----------
    for i, (px, py) in enumerate([(6, 4), (12, 6), (2, -1), (15, 1), (-6, 8), (-14, 4)]):
        taihu_rock(rock_nat, px, py, 0.55, 2.4, 3.0 + (i % 2) * 0.8, seed=760 + i)
    for i, (px, py) in enumerate([(-30, 22), (16, 24), (-40, 12), (34, 22), (-42, -12)]):
        pine_tree(pine_nat, px, py, 0.5, h=6.0 + (i % 2) * 0.8, r=1.9, seed=780 + i)
    for i, (px, py) in enumerate([(-22, -12), (16, -12), (14, 18), (-22, 14), (26, 8), (-18, 20)]):
        willow_tree(willow_nat, px, py, 0.5, h=5.4, r=1.8, seed=800 + i)
    for i, (px, py) in enumerate([(-26, -14), (-12, 12), (4, -14), (24, -20), (-34, 4)]):
        blossom_tree(blossom_nat, px, py, 0.5, h=4.0, r=1.5, mk="blossom_pink", seed=820 + i)
    rng = random.Random(1766)
    lotus_patch(pine_nat, rng, 2, 2, 16, 8, n=30)

    env.finalize()
    for grp in (pine_nat, willow_nat, rock_nat, blossom_nat):
        grp.finalize()

    far = MeshGroup("Scene_Far_Env", mats)
    far.add_box((0, 0, -0.75), (900, 900, 0.5), "grass")
    for (fx, fy, fr, fsx, fsy, fsz) in [(-40, 140, 70, 1.8, 0.5, 0.5), (120, 130, 70, 1.8, 0.5, 0.45), (-130, 40, 60, 1.6, 0.5, 0.45)]:
        far.add_sphere((fx, fy, 0), fr, (fsx, fsy, fsz), "hill_grass", seg=18, ring=8)
    far_obj = far.finalize()
    return far_obj


def main():
    args = parse_args()
    clear_scene()
    tmp_dir = Path("/tmp/ymy_plaque_yingqingzhai")
    tmp_dir.mkdir(parents=True, exist_ok=True)
    plaque_png = generate_plaque_texture(tmp_dir / "plaque_yingqingzhai.png", ["齋", "清", "映"], size=(1040, 280))
    mats = build_standard_palette(plaque_path=plaque_png)
    add_extra_mats(mats)
    far_obj = build(mats)
    far_obj.hide_render = True
    export_glb(args.out)
    if args.glb_only:
        return
    far_obj.hide_render = False
    hero = add_camera("Cam_Hero", (-46.0, -50.0, 30.0), (4.0, 0.0, 2.0), lens=30.0)
    front = add_camera("Cam_Front", (0.0, -108.0, 10.0), (0.0, 0.0, 4.0), ortho_scale=110.0)
    side = add_camera("Cam_Side", (-112.0, 0.0, 10.0), (0.0, 0.0, 4.0), ortho_scale=110.0)
    oblique = add_camera("Cam_Oblique", (-44.0, -58.0, 56.0), (2.0, 0.0, 2.0), ortho_scale=120.0)
    render_standard_views(args.renders, "yingqingzhai", hero, front, side, oblique,
                          hero_samples=args.samples, studio_samples=max(10, args.samples // 2),
                          studio_hide=[far_obj])


if __name__ == "__main__":
    main()
