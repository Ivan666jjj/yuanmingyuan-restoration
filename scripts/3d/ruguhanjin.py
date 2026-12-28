#!/usr/bin/env python3
"""
茹古涵今（ruguhanjin）—— 2026-12-28 重制（依《圆明园四十景图咏》绢本《茹古涵今》图 + 《圆明园百景图志》「茹古涵今平面图（乾隆中期格局）」）

格局（据图二平面与图一绢本绘本）：
  - 在坦坦荡荡之南、东北临后湖（后湖在东），本景四面环水、居中一岛，占地约 9000 m²。
  - 自南而北：宫门七间 → 茹古涵今正殿五间（前后有廊，悬乾隆御书「茹古涵今」匾）
    → 方形大殿韶景轩：四面各显五间、四围外廊、上层重檐大亭（悬「韶景轩」匾） → 北为静通斋（西所后殿三间）。
  - 韶景轩前东为茂育斋（三间），西为竹香斋（五间前后廊，斋前翠竹），西侧垂花门、值房；
  - 抄手游廊与朱红院墙围合；西有石桥（五孔木板桥）通西岸，南有桥通南岸；西北土山（松林），岸畔山桃、垂柳、古松。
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
    blossom_tree, land, lotus_patch, pine_tree, taihu_rock, water, willow_tree,
)

REPO_ROOT = SCRIPT_DIR.parents[1]
PUBLIC_DIR = REPO_ROOT / "public"


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description="茹古涵今 三维复原底稿")
    ap.add_argument("--glb-only", action="store_true")
    ap.add_argument("--out", default=str(PUBLIC_DIR / "models" / "ruguhanjin.glb"))
    ap.add_argument("--renders", default=str(PUBLIC_DIR / "images" / "3d"))
    ap.add_argument("--samples", type=int, default=24)
    return ap.parse_args(argv)


def build(mats):
    env = MeshGroup("Terrain_Water", mats)
    pine_nat = MeshGroup("Landscape_Pines", mats)
    willow_nat = MeshGroup("Landscape_Willows", mats)
    rock_nat = MeshGroup("Landscape_Rocks", mats)
    blossom_nat = MeshGroup("Landscape_Blossoms", mats)

    # ---------- 1. 岛、后湖与四岸 ----------
    land(env, 0, 0, 60, 82, 0.5)                                   # 本景岛：x -30..30, y -41..41
    water(env, 58, 10, 56, 120)                                    # 后湖：x 30..86
    water(env, -38, 0, 16, 110)                                    # 西侧水道：x -46..-30
    water(env, 0, -52, 100, 22)                                    # 南侧水面：y -63..-41
    land(env, 0, 78, 140, 44, 0.5)                                 # 北岸（土山）
    land(env, -70, 0, 40, 130, 0.5)                                # 西岸
    land(env, 0, -76, 120, 24, 0.5)                                # 南岸
    for cx, cy, sx, sy in [(0, 41.4, 60, 1.0), (-30.4, 0, 1.0, 82), (30.4, 0, 1.0, 82), (0, -41.4, 60, 1.0)]:
        env.add_box((cx, cy, 0.15), (sx, sy, 0.7), "stone_bank")

    HILLS = [(-24, 56, 0.4, 24, 1.15, 0.85, 0.55), (14, 66, 0.4, 20, 1.3, 0.75, 0.45), (44, 60, 0.4, 16, 1.2, 0.8, 0.4)]
    for (mx, my, mz, mr, sx, sy, sz) in HILLS:
        env.add_sphere((mx, my, mz), mr, (sx, sy, sz), "hill_grass", seg=20, ring=12)

    def hill_surface(x, y):
        best = 0.5
        for (mx, my, mz, mr, sx, sy, sz) in HILLS:
            q = 1.0 - ((x - mx) / (mr * sx)) ** 2 - ((y - my) / (mr * sy)) ** 2
            if q > 0:
                best = max(best, mz + mr * sz * math.sqrt(q))
        return best

    # ---------- 2. 宫门（七间） ----------
    g = MeshGroup("Bldg_Gongmen", mats)
    g.add_courtyard_hall(0, -32, z0=0.5, bays=7, bay_w=2.9, depth=4.6, col_h=3.1,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)
    g.finalize()

    # ---------- 3. 茹古涵今正殿（五间，前后廊） ----------
    g = MeshGroup("Bldg_Ruguhanjin", mats)
    z = g.add_courtyard_hall(0, -18, z0=0.5, bays=5, bay_w=3.8, depth=8.4, col_h=3.8,
                             tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)
    g.finalize()
    add_plaque_board("Plaque_Ruguhanjin", (0, -18 - 4.2 - 1.0, z + 3.15), 3.0, 0.82, mats)

    # ---------- 4. 韶景轩：方形大殿，四面各五间、四围外廊、上层重檐大亭 ----------
    g = MeshGroup("Bldg_Shaojingxuan", mats)
    zs = g.add_xumizuo_platform(0, 8, 0.5, 27.0, 27.0, h=1.0, balustrades=True)
    add_pavilion(g, 0, 8, z0=zs, size=20.0, col_h=4.4, tile_mk="roof_gray", trim_mk="roof_gray_rib",
                 double_eave=True, ridge_ratio=0.40, bays=5, col_r=0.20)
    g.finalize()
    add_plaque_board("Plaque_Shaojingxuan", (0, 8 - 10.6, zs + 3.15), 2.8, 0.78, mats, mat_key="plaque_2")

    # ---------- 5. 东所：茂育斋（三间）＋值房 ----------
    g = MeshGroup("Bldg_Maoyuzhai", mats)
    g.add_courtyard_hall(20, 3, z0=0.5, bays=3, bay_w=3.2, depth=5.6, col_h=3.3,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)
    g.add_courtyard_hall(22, 22, z0=0.5, bays=3, bay_w=3.0, depth=4.2, col_h=2.8,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)
    g.add_courtyard_hall(22, -20, z0=0.5, bays=3, bay_w=3.0, depth=4.2, col_h=2.8,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)
    g.finalize()

    # ---------- 6. 西所：竹香斋（五间前后廊）+ 静通斋（三间）+ 垂花门 ----------
    g = MeshGroup("Bldg_Zhuxiangzhai", mats)
    g.add_courtyard_hall(-19, 3, z0=0.5, bays=5, bay_w=3.0, depth=5.8, col_h=3.3,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)
    g.add_courtyard_hall(-19, 18, z0=0.5, bays=3, bay_w=3.2, depth=5.4, col_h=3.2,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)   # 静通斋
    g.add_courtyard_hall(-21, -14, z0=0.5, bays=1, bay_w=4.4, depth=3.2, col_h=3.0,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)   # 垂花门
    g.finalize()

    # ---------- 7. 游廊与院墙 ----------
    g = MeshGroup("Arch_Corridors", mats)
    g.add_corridor((-12.5, 20.0), (-19.0, 20.0), z0=0.5, width=2.2, height=2.9)
    g.add_corridor((12.5, 20.0), (19.0, 20.0), z0=0.5, width=2.2, height=2.9)
    g.add_corridor((-24.0, 8.0), (-24.0, -4.0), z0=0.5, width=2.2, height=2.9)
    g.add_corridor((24.0, 8.0), (24.0, -4.0), z0=0.5, width=2.2, height=2.9)
    g.add_corridor((-24.0, -6.0), (-24.0, -13.0), z0=0.5, width=2.0, height=2.8)
    g.finalize()
    g = MeshGroup("Bldg_Walls", mats)
    add_wall_line(g, -27.0, 30.0, 27.0, 30.0, z0=0.5, h=2.9)
    add_wall_line(g, -27.0, 30.0, -27.0, 8.0, z0=0.5, h=2.9)
    add_wall_line(g, 27.0, 30.0, 27.0, 8.0, z0=0.5, h=2.9)
    add_wall_line(g, -27.0, -27.0, -27.0, -6.0, z0=0.5, h=2.9)
    add_wall_line(g, 27.0, -27.0, 27.0, -6.0, z0=0.5, h=2.9)
    g.finalize()

    # ---------- 8. 桥（西侧五孔板桥 / 南门桥） ----------
    g = MeshGroup("Bldg_Bridges", mats)
    g.add_marble_bridge(-38.0, -6.0, z_water=WATER_TOP, span=15.0, width=3.2, arch_rise=0.9, rot_z=0.0)
    g.add_marble_bridge(0.0, -46.0, z_water=WATER_TOP, span=11.0, width=4.0, arch_rise=1.2, rot_z=math.pi / 2)
    g.finalize()

    # ---------- 9. 花木山石 ----------
    for i, (px, py) in enumerate([(-25.5, 26), (25.5, 26), (-25.5, -24), (25.5, -24), (-12, -28), (12, -28)]):
        taihu_rock(rock_nat, px, py, 0.55, 2.2, 2.8 + (i % 2) * 0.6, seed=760 + i)
    for i, (px, py) in enumerate([(-22, 40), (-8, 44), (8, 46), (20, 42), (28, 50), (-32, 49), (-16, 54), (2, 58), (18, 58), (34, 54)]):
        pz = hill_surface(px, py) - 0.4
        pine_tree(pine_nat, px, py, max(0.5, pz), h=6.4 + (i % 3) * 0.9, r=2.0, seed=700 + i)
    for i, (px, py) in enumerate([(-28.5, 18), (-28.5, 2), (-28.5, -14), (28.5, 14), (28.5, -4), (28.6, -18), (-12, -39.5), (12, -39.5)]):
        willow_tree(willow_nat, px, py, 0.5, h=5.6 + (i % 2) * 0.5, r=1.9, seed=720 + i)
    for i, (px, py) in enumerate([(-24, 12), (-16, 10), (-16, -6), (17, 12), (15, -8), (6, -4), (-8, 20), (12, 24), (-24, -22), (16, -30)]):
        blossom_tree(blossom_nat, px, py, 0.5, h=4.2, r=1.7, mk="blossom_pink", seed=740 + i)
    for i, (px, py) in enumerate([(18.5, 0.0), (19.5, 4.5), (21.5, 4.0)]):
        pine_tree(pine_nat, px, py, 0.55, h=3.2, r=1.0, seed=800 + i)     # 竹香斋前一丛翠竹（矮丛示意）
    rng = random.Random(1744)
    lotus_patch(pine_nat, rng, 56, 0, 20, 26, n=36)                   # 后湖荷叶

    env.finalize()
    for grp in (pine_nat, willow_nat, rock_nat, blossom_nat):
        grp.finalize()

    far = MeshGroup("Scene_Far_Env", mats)
    far.add_box((0, 0, -0.75), (900, 900, 0.5), "grass")
    for (fx, fy, fr, fsx, fsy, fsz) in [(-60, 170, 80, 1.9, 0.5, 0.5), (90, 190, 80, 1.9, 0.5, 0.5), (-170, 60, 60, 1.6, 0.5, 0.45)]:
        far.add_sphere((fx, fy, 0), fr, (fsx, fsy, fsz), "hill_grass", seg=18, ring=8)
    far_obj = far.finalize()
    return far_obj


def main():
    args = parse_args()
    clear_scene()
    tmp_dir = Path("/tmp/ymy_plaque_ruguhanjin")
    tmp_dir.mkdir(parents=True, exist_ok=True)
    p1 = generate_plaque_texture(tmp_dir / "plaque_ruguhanjin.png", ["今", "涵", "古", "茹"], size=(1080, 270))
    p2 = generate_plaque_texture(tmp_dir / "plaque_shaojingxuan.png", ["軒", "景", "韶"], size=(1040, 280))
    mats = build_standard_palette(plaque_path=p1)
    from ymy_kit.materials import make_image_mat
    mats["plaque_2"] = make_image_mat("Plaque_Shaojingxuan_Mat", p2)
    add_extra_mats(mats)
    far_obj = build(mats)
    far_obj.hide_render = True
    export_glb(args.out)
    if args.glb_only:
        return
    far_obj.hide_render = False
    hero = add_camera("Cam_Hero", (-32.0, -72.0, 36.0), (2.0, 2.0, 3.0), lens=30.0)
    front = add_camera("Cam_Front", (0.0, -118.0, 10.0), (0.0, 4.0, 4.0), ortho_scale=110.0)
    side = add_camera("Cam_Side", (-118.0, 4.0, 10.0), (0.0, 4.0, 4.0), ortho_scale=110.0)
    oblique = add_camera("Cam_Oblique", (-48.0, -70.0, 62.0), (0.0, 4.0, 2.0), ortho_scale=124.0)
    render_standard_views(args.renders, "ruguhanjin", hero, front, side, oblique,
                          hero_samples=args.samples, studio_samples=max(10, args.samples // 2),
                          studio_hide=[far_obj])


if __name__ == "__main__":
    main()
