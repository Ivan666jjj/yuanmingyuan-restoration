#!/usr/bin/env python3
"""
春泽斋（chunzezhai）—— 2026-12-28 重制（依《圆明园百景图志》「春泽斋平面图（道光时期格局）」）

格局（据图二、条目文字）：
  - 春泽斋在展诗应律紧西侧，北临后湖、南俯清池，东西宽 125 m、南北长 70 m。
  - 西院正殿春泽斋：面阔七间，接三间前抱厦、五间后抱厦，外檐悬「春泽斋」匾（右起「齋澤春」）；
    殿南临池之三间敞厅水心榭（四围有廊，内额「清池映月」）。
  - 中院正殿畅惠轩五间（前后有廊），其南临池三间抱厦殿蘋香沜。
  - 东院正殿茂悦精舍五间（东北临水），西廊东向敞厅云成榭三间，东廊南接十字亭与临河厅；南有四方亭。
  - 西北六方亭；西南含德斋、时登楼；东南印月桥；西为长河与水关，北为后湖。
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
    add_porched_hall, add_wall_line, blossom_tree, land, lotus_patch, pine_tree,
    taihu_rock, water, willow_tree,
)

REPO_ROOT = SCRIPT_DIR.parents[1]
PUBLIC_DIR = REPO_ROOT / "public"


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description="春泽斋 三维复原底稿")
    ap.add_argument("--glb-only", action="store_true")
    ap.add_argument("--out", default=str(PUBLIC_DIR / "models" / "chunzezhai.glb"))
    ap.add_argument("--renders", default=str(PUBLIC_DIR / "images" / "3d"))
    ap.add_argument("--samples", type=int, default=24)
    return ap.parse_args(argv)


def build(mats):
    env = MeshGroup("Terrain_Water", mats)
    pine_nat = MeshGroup("Landscape_Pines", mats)
    willow_nat = MeshGroup("Landscape_Willows", mats)
    rock_nat = MeshGroup("Landscape_Rocks", mats)
    blossom_nat = MeshGroup("Landscape_Blossoms", mats)

    # ---------- 1. 地块、后湖与清池 ----------
    land(env, 0, 7, 136, 40, 0.5)                                 # 春泽斋一带陆地：y -13 .. 27
    water(env, 0, 58, 220, 64)                                    # 后湖：y 26 .. 90
    water(env, 0, -42, 150, 60)                                   # 南面清池：y -72 .. -12
    water(env, -82, 6, 20, 110)                                   # 西侧长河
    land(env, -108, 6, 32, 130, 0.5)                              # 长河以西
    water(env, 52, -30, 12, 34)                                   # 东南水道
    for cx, cy, sx, sy in [(0, 26.4, 132, 1.0), (0, -12.6, 132, 1.0), (-72, 6, 1.0, 40), (46, -30, 1.0, 34), (58, -30, 1.0, 34)]:
        env.add_box((cx, cy, 0.15), (sx, sy, 0.7), "stone_bank")

    # ---------- 2. 西院：春泽斋（七间 + 三间前抱厦 + 五间后抱厦）与 水心榭 ----------
    g = MeshGroup("Bldg_Chunzezhai", mats)
    add_porched_hall(g, -32, 15, z0=0.5, bays=7, bay_w=2.9, depth=6.4, col_h=3.6,
                     front_porch=3, rear_porch=5, tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=False)
    g.finalize()
    add_plaque_board("Plaque_Chunzezhai", (-32, 15 - 3.2 - 2.3 - 1.9, 3.6), 2.4, 0.66, mats)

    g = MeshGroup("Bldg_Shuixinxie", mats)
    zz = g.add_xumizuo_platform(-32, -8.0, 0.5, 13.4, 9.4, h=0.7, balustrades=True)
    g.add_column_grid(-32, -8.0, zz, 10.6, 6.6, 3, col_h=3.0, col_r=0.15)
    g.add_eave_bracket_band(-32, -8.0, zz + 3.0, 10.6, 6.6, 3)
    g.add_qing_roof(-32, -8.0, zz + 3.0, 10.6, 6.6, ridge_h=2.2, tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)
    g.finalize()

    # ---------- 3. 中院：畅惠轩（五间）与 蘋香沜（三间抱厦） ----------
    g = MeshGroup("Bldg_Changhuixuan", mats)
    g.add_courtyard_hall(0, 14, z0=0.5, bays=5, bay_w=3.2, depth=6.0, col_h=3.5,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=False)
    g.add_courtyard_hall(0, 6.0, z0=0.5, bays=3, bay_w=3.0, depth=3.4, col_h=2.8,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)   # 蘋香沜
    g.finalize()

    # ---------- 4. 东院：茂悦精舍（五间）、云成榭（三间）、十字亭、四方亭 ----------
    g = MeshGroup("Bldg_MaoyueJingshe", mats)
    g.add_courtyard_hall(30, 14, z0=0.5, bays=5, bay_w=3.2, depth=6.0, col_h=3.5,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=False)
    g.add_courtyard_hall(19, 6.5, z0=0.5, bays=3, bay_w=3.0, depth=4.0, col_h=2.9,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)   # 云成榭
    g.finalize()

    g = MeshGroup("Bldg_Pavilions", mats)
    zp = g.add_xumizuo_platform(44, 6.0, 0.5, 8.4, 8.4, h=0.55, balustrades=False)
    add_pavilion(g, 44, 6.0, z0=zp, size=5.4, col_h=3.2, tile_mk="roof_gray", trim_mk="roof_gray_rib",
                 double_eave=True, ridge_ratio=0.5)                                  # 十字亭（示意）
    zp = g.add_xumizuo_platform(12, -6.0, 0.5, 6.4, 6.4, h=0.5, balustrades=False)
    add_pavilion(g, 12, -6.0, z0=zp, size=4.4, col_h=2.9, tile_mk="roof_gray", trim_mk="roof_gray_rib")   # 四方亭
    zp = g.add_xumizuo_platform(-52, 21.0, 0.5, 6.4, 6.4, h=0.5, balustrades=False)
    add_pavilion(g, -52, 21.0, z0=zp, size=4.4, col_h=2.9, tile_mk="roof_gray", trim_mk="roof_gray_rib")   # 六方亭
    g.finalize()

    # ---------- 5. 西南：含德斋、时登楼；东南：印月桥 ----------
    g = MeshGroup("Bldg_Southwest", mats)
    g.add_courtyard_hall(-60, -6.0, z0=0.5, bays=3, bay_w=3.0, depth=4.6, col_h=2.9,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)
    add_double_eave_hall(g, -48, -7.0, z0=0.5, bays=3, bay_w=3.2, depth=4.8, col_h=3.2,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True, upper_scale=0.82)
    g.finalize()

    g = MeshGroup("Bldg_YinyueBridge", mats)
    g.add_marble_bridge(52.0, -13.0, z_water=WATER_TOP, span=11.0, width=3.4, arch_rise=1.2, rot_z=math.radians(90.0))
    g.finalize()

    # ---------- 6. 游廊（示意：西院与中院、中院与东院之间） ----------
    g = MeshGroup("Arch_Corridors", mats)
    g.add_corridor((-20.0, 15.5), (-13.0, 15.5), z0=0.5, width=2.2, height=2.9)
    g.add_corridor((12.5, 15.5), (19.0, 15.5), z0=0.5, width=2.2, height=2.9)
    g.add_corridor((-32.0, 3.0), (-32.0, -3.0), z0=0.5, width=2.0, height=2.7)
    g.add_corridor((-44.0, 12.0), (-44.0, 2.0), z0=0.5, width=2.2, height=2.9)
    g.finalize()

    # ---------- 7. 花木山石 ----------
    for i, (px, py) in enumerate([(-24, -2), (-40, -2), (6, -2), (24, -2), (38, -2)]):
        taihu_rock(rock_nat, px, py, 0.55, 2.2, 2.6 + (i % 2) * 0.7, seed=720 + i)
    for i, (px, py) in enumerate([(-10, 20), (10, 22), (24, 22), (40, 20), (-46, 14), (56, 14)]):
        pine_tree(pine_nat, px, py, 0.5, h=5.4 + (i % 2) * 0.7, r=1.8, seed=740 + i)
    for i, (px, py) in enumerate([(-62, 16), (-22, -10.4), (-44, -10.4), (-10, -10.6), (24, -10.6), (40, -10.4),
                                    (-48, 24), (-16, 24), (16, 24), (52, 22)]):
        willow_tree(willow_nat, px, py, 0.5, h=5.2 + (i % 2) * 0.5, r=1.8, seed=760 + i)
    for i, (px, py) in enumerate([(-60, 20), (34, 22), (58, 8)]):
        blossom_tree(blossom_nat, px, py, 0.5, h=4.0, r=1.5, mk="blossom_pink", seed=780 + i)
    rng = random.Random(1806)
    lotus_patch(pine_nat, rng, -32, -8, 20, 12, n=28)
    lotus_patch(pine_nat, rng, 4, -40, 44, 18, n=44)

    env.finalize()
    for grp in (pine_nat, willow_nat, rock_nat, blossom_nat):
        grp.finalize()

    far = MeshGroup("Scene_Far_Env", mats)
    far.add_box((0, 0, -0.75), (900, 900, 0.5), "grass")
    for (fx, fy, fr, fsx, fsy, fsz) in [(-20, 150, 70, 1.8, 0.5, 0.5), (150, 100, 60, 1.7, 0.5, 0.45), (-170, 60, 60, 1.6, 0.5, 0.45), (30, -150, 70, 1.8, 0.5, 0.4)]:
        far.add_sphere((fx, fy, 0), fr, (fsx, fsy, fsz), "hill_grass", seg=18, ring=8)
    far_obj = far.finalize()
    return far_obj


def main():
    args = parse_args()
    clear_scene()
    tmp_dir = Path("/tmp/ymy_plaque_chunzezhai")
    tmp_dir.mkdir(parents=True, exist_ok=True)
    plaque_png = generate_plaque_texture(tmp_dir / "plaque_chunzezhai.png", ["齋", "澤", "春"], size=(1040, 280))
    mats = build_standard_palette(plaque_path=plaque_png)
    add_extra_mats(mats)
    far_obj = build(mats)
    far_obj.hide_render = True
    export_glb(args.out)
    if args.glb_only:
        return
    far_obj.hide_render = False
    hero = add_camera("Cam_Hero", (-72.0, -64.0, 34.0), (0.0, 6.0, 2.0), lens=30.0)
    front = add_camera("Cam_Front", (0.0, -126.0, 10.0), (0.0, 5.0, 4.0), ortho_scale=140.0)
    side = add_camera("Cam_Side", (-140.0, 5.0, 10.0), (0.0, 5.0, 4.0), ortho_scale=140.0)
    oblique = add_camera("Cam_Oblique", (-64.0, -70.0, 62.0), (0.0, 5.0, 2.0), ortho_scale=150.0)
    render_standard_views(args.renders, "chunzezhai", hero, front, side, oblique,
                          hero_samples=args.samples, studio_samples=max(10, args.samples // 2),
                          studio_hide=[far_obj])


if __name__ == "__main__":
    main()
