#!/usr/bin/env python3
"""
松风萝月（songfenglouyue）—— 2026-12-28 重制（依《圆明园百景图志》「松风萝月平面图（道光咸丰时期格局）」）

格局（据图二、条目文字）：
  - 绮春园后湖北岸西部，临湖屋宇三间、四围有廊，外檐悬「松风萝月」匾（右起「月蘿風松」）；
  - 其东为眺吟楼（倚山面湖，南向楼三间、前后有廊）；其后（北）为秀清村门（丽春门）及虎皮石围墙；
  - 西南为船坞（东船坞，坐西朝东，坞口通后湖）；更西为长河与东西路界墙；
  - 湖面为后湖（旧称北水泡），东望后湖与远岸涵秋馆、展诗应律、春泽斋一线。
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
    ap = argparse.ArgumentParser(description="松风萝月 三维复原底稿")
    ap.add_argument("--glb-only", action="store_true")
    ap.add_argument("--out", default=str(PUBLIC_DIR / "models" / "songfenglouyue.glb"))
    ap.add_argument("--renders", default=str(PUBLIC_DIR / "images" / "3d"))
    ap.add_argument("--samples", type=int, default=24)
    return ap.parse_args(argv)


def build(mats):
    env = MeshGroup("Terrain_Water", mats)
    pine_nat = MeshGroup("Landscape_Pines", mats)
    willow_nat = MeshGroup("Landscape_Willows", mats)
    rock_nat = MeshGroup("Landscape_Rocks", mats)
    blossom_nat = MeshGroup("Landscape_Blossoms", mats)

    # ---------- 1. 后湖与北岸 ----------
    water(env, 8, -34, 250, 120)                                  # 后湖：y -94 .. 26
    land(env, 0, 66, 260, 80, 0.5)                                # 后湖北岸陆地：y 26 .. 106
    land(env, 0, -108, 260, 50, 0.5)                              # 南岸（远岸）
    water(env, -64, 30, 20, 110)                                  # 长河（西侧南北向水道），x -74..-54
    land(env, -92, 30, 30, 130, 0.5)                              # 长河以西
    # 船坞：两条坞池（坐西朝东，通后湖）
    water(env, -36, 14, 15, 20)
    water(env, -20, 15, 10, 14)
    for cx, cy, sx, sy in [(5, 24, 130, 1.2), (-42, 14, 1.0, 16), (-30, 12, 1.0, 16), (-16, 15, 1.0, 14), (-54, 30, 1.2, 110)]:
        env.add_box((cx, cy, 0.15), (sx, sy, 0.7), "stone_bank")

    # 土山（眺吟楼依山，北面远山）
    HILLS = [(16, 44, 0.4, 16, 1.1, 0.8, 0.42), (44, 52, 0.4, 20, 1.3, 0.7, 0.40), (-6, 68, 0.4, 18, 1.2, 0.7, 0.36)]
    for (mx, my, mz, mr, sx, sy, sz) in HILLS:
        env.add_sphere((mx, my, mz), mr, (sx, sy, sz), "hill_grass", seg=20, ring=12)

    def hill_surface(x, y):
        best = 0.5
        for (mx, my, mz, mr, sx, sy, sz) in HILLS:
            q = 1.0 - ((x - mx) / (mr * sx)) ** 2 - ((y - my) / (mr * sy)) ** 2
            if q > 0:
                best = max(best, mz + mr * sz * math.sqrt(q))
        return best

    # ---------- 2. 松风萝月：临湖屋宇三间、四围有廊 ----------
    g = MeshGroup("Bldg_SongfengLuoyue", mats)
    z = g.add_xumizuo_platform(-14, 25, 0.5, 15.4, 9.2, h=0.7, balustrades=True)
    g.add_column_grid(-14, 25, z, 12.4, 7.0, 3, col_h=3.1, col_r=0.16)
    g.add_eave_bracket_band(-14, 25, z + 3.1, 12.4, 7.0, 3)
    g.add_qing_roof(-14, 25, z + 3.1, 12.4, 7.0, ridge_h=2.3, tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)
    g.finalize()
    add_plaque_board("Plaque_SongfengLuoyue", (-14, 25 - 3.5 - 0.55, z + 2.65), 2.6, 0.72, mats)

    # ---------- 3. 眺吟楼（倚山面湖，南向楼三间） ----------
    g = MeshGroup("Bldg_TiaoyinLou", mats)
    hz = hill_surface(14, 36)
    add_double_eave_hall(g, 14, 36, z0=hz - 0.9, bays=3, bay_w=3.4, depth=5.4, col_h=3.6,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True, upper_scale=0.82)
    g.finalize()

    # ---------- 4. 秀清村门与北围墙 ----------
    g = MeshGroup("Bldg_Xiuqingmen", mats)
    add_wall_line(g, -50.0, 56.0, -5.0, 56.0, z0=0.5, h=3.0, mat="stone_bank", cap="roof_gray")
    add_wall_line(g, 5.0, 56.0, 60.0, 56.0, z0=0.5, h=3.0, mat="stone_bank", cap="roof_gray")
    g.add_courtyard_hall(0, 56, z0=0.5, bays=3, bay_w=3.4, depth=5.2, col_h=3.2,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)   # 秀清村门（丽春门）
    g.finalize()

    # ---------- 5. 船坞小屋、值房、西岸桥 ----------
    g = MeshGroup("Bldg_Dock_Huts", mats)
    g.add_courtyard_hall(-43.5, 26.0, z0=0.5, bays=3, bay_w=3.0, depth=4.4, col_h=2.8,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True, rot_z=math.radians(90.0))
    g.add_courtyard_hall(30.0, 33.0, z0=0.5, bays=3, bay_w=3.0, depth=4.4, col_h=2.8,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)
    g.add_courtyard_hall(-8.0, 44.0, z0=0.5, bays=3, bay_w=3.0, depth=4.4, col_h=2.8,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)
    g.finalize()

    g = MeshGroup("Bldg_River_Bridge", mats)
    g.add_marble_bridge(-54.0, 22.0, z_water=WATER_TOP, span=21.0, width=4.0, arch_rise=1.5, rot_z=math.radians(90.0))
    g.finalize()

    # ---------- 6. 远岸（后湖南岸一线：涵秋馆、展诗应律、春泽斋方向） ----------
    g = MeshGroup("Bldg_FarSouthShore", mats)
    for fx, fb in [(-30, -96), (-6, -96), (20, -96), (46, -96)]:
        g.add_courtyard_hall(fx, fb, z0=0.5, bays=5 if fx == 20 else 3, bay_w=3.4, depth=5.6, col_h=3.2,
                             tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)
    g.finalize()

    # ---------- 7. 花木山石 ----------
    for i, (px, py) in enumerate([(-42, 6), (-30, 4), (-16, 7), (0, 22), (26, 24)]):
        taihu_rock(rock_nat, px, py, 0.55, 2.4, 3.0 + (i % 2) * 0.8, seed=820 + i)
    for i, (px, py) in enumerate([(8, 34), (22, 40), (30, 46), (2, 50), (40, 40), (-16, 60), (16, 52)]):
        pz = hill_surface(px, py) - 0.3
        pine_tree(pine_nat, px, py, max(0.5, pz), h=6.2 + (i % 3) * 0.8, r=2.0, seed=840 + i)
    for i, (px, py) in enumerate([(-24, 22), (-6, 20.5), (4, 21), (24, 21), (36, 20), (46, 20), (-46, 30), (-52, 46), (54, 25)]):
        willow_tree(willow_nat, px, py, 0.5, h=5.6 + (i % 2) * 0.5, r=1.9, seed=860 + i)
    for i, (px, py) in enumerate([(-33, -92), (-12, -92), (10, -92), (34, -92), (58, -92)]):
        willow_tree(willow_nat, px, py, 0.5, h=5.6, r=1.9, seed=880 + i)
    for i, (px, py) in enumerate([(30, 44), (-4, 40), (48, 36)]):
        blossom_tree(blossom_nat, px, py, max(0.5, hill_surface(px, py) - 0.2), h=4.2, r=1.6, mk="blossom_pink", seed=900 + i)
    rng = random.Random(1805)
    lotus_patch(pine_nat, rng, 30, 6, 40, 14, n=40)
    lotus_patch(pine_nat, rng, -10, 8, 30, 10, n=22)

    env.finalize()
    for grp in (pine_nat, willow_nat, rock_nat, blossom_nat):
        grp.finalize()

    far = MeshGroup("Scene_Far_Env", mats)
    far.add_box((0, 0, -0.75), (900, 900, 0.5), "grass")
    for (fx, fy, fr, fsx, fsy, fsz) in [(-120, 180, 80, 1.9, 0.5, 0.5), (120, 190, 70, 1.8, 0.5, 0.45), (0, -260, 90, 2.2, 0.5, 0.4)]:
        far.add_sphere((fx, fy, 0), fr, (fsx, fsy, fsz), "hill_grass", seg=18, ring=8)
    far_obj = far.finalize()
    return far_obj


def main():
    args = parse_args()
    clear_scene()
    tmp_dir = Path("/tmp/ymy_plaque_songfenglouyue")
    tmp_dir.mkdir(parents=True, exist_ok=True)
    plaque_png = generate_plaque_texture(tmp_dir / "plaque_songfenglouyue.png", ["月", "蘿", "風", "松"], size=(1080, 270))
    mats = build_standard_palette(plaque_path=plaque_png)
    add_extra_mats(mats)
    far_obj = build(mats)
    far_obj.hide_render = True
    export_glb(args.out)
    if args.glb_only:
        return
    far_obj.hide_render = False
    hero = add_camera("Cam_Hero", (-56.0, -30.0, 26.0), (2.0, 30.0, 2.0), lens=29.0)
    front = add_camera("Cam_Front", (0.0, -128.0, 12.0), (0.0, 24.0, 4.0), ortho_scale=150.0)
    side = add_camera("Cam_Side", (-140.0, 24.0, 12.0), (0.0, 24.0, 4.0), ortho_scale=150.0)
    oblique = add_camera("Cam_Oblique", (-60.0, -70.0, 60.0), (2.0, 24.0, 2.0), ortho_scale=160.0)
    render_standard_views(args.renders, "songfenglouyue", hero, front, side, oblique,
                          hero_samples=args.samples, studio_samples=max(10, args.samples // 2),
                          studio_hide=[far_obj])


if __name__ == "__main__":
    main()
