#!/usr/bin/env python3
"""
如园（ruyuan）—— 2026-12-28 重制（依《圆明园百景图志》「如园平面图（嘉庆后期格局）」）

格局（据图二、条目文字）：
  - 长春园东南隅园中之园，乾隆三十二年（1767）仿江宁瞻园（中山王徐达西园）而建，占地 19 万 m²。
  - 宫门西向（门殿三间，悬「如园」匾）；入园即翠微亭（四方亭），亭北新赏室，亭南搴芳书屋，
    亭东听泉榭（曲尺形殿）与方沼；再东为云萝山馆、锦穀洲、引胜斋、撷秀亭、香林精舍、可月亭、静怡斋。
  - 园之东北临大池为延清堂（五间大殿，面阔临沼），池东清瑶榭、芝兰室，池南含碧楼（二层楼五间），
    东端观丰榭；池上转翠桥，池西引胜斋、撷秀亭，北倚土山，竹树蒙密，以曲溪、叠石、游廊串联。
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
    ap = argparse.ArgumentParser(description="如园 三维复原底稿")
    ap.add_argument("--glb-only", action="store_true")
    ap.add_argument("--out", default=str(PUBLIC_DIR / "models" / "ruyuan.glb"))
    ap.add_argument("--renders", default=str(PUBLIC_DIR / "images" / "3d"))
    ap.add_argument("--samples", type=int, default=24)
    return ap.parse_args(argv)


def build(mats):
    env = MeshGroup("Terrain_Water", mats)
    pine_nat = MeshGroup("Landscape_Pines", mats)
    willow_nat = MeshGroup("Landscape_Willows", mats)
    rock_nat = MeshGroup("Landscape_Rocks", mats)
    blossom_nat = MeshGroup("Landscape_Blossoms", mats)

    # ---------- 1. 水域 + 岛屿式地块（中间大池，西侧曲溪） ----------
    water(env, 0, 0, 220, 150)
    land(env, 0, 44, 180, 34, 0.5)                                 # 北带：y 27..61
    land(env, 0, -44, 180, 34, 0.5)                                # 南带：y -61..-27
    land(env, 18, 18.5, 92, 17, 0.5)                               # 池北：y 10..27, x -28..64
    land(env, 18, -22.5, 92, 10, 0.5)                              # 池南：y -27..-17, x -28..64
    land(env, -14.5, -3.5, 27, 27, 0.5)                            # 池西：x -28..-1, y -17..10
    land(env, 53, -3.5, 22, 27, 0.5)                               # 池东：x 42..64, y -17..10
    land(env, -60, 0, 40, 55, 0.5)                                 # 西院（宫门一带）：x -80..-40
    land(env, 72, 0, 16, 55, 0.5)                                  # 东端：x 64..80
    # 池岸石驳（大池：x -1..42, y -17..10）
    for cx, cy, sx, sy in [(20.5, 10.2, 46, 1.0), (20.5, -17.2, 46, 1.0), (-1.2, -3.5, 1.0, 28), (42.2, -3.5, 1.0, 28)]:
        env.add_box((cx, cy, 0.15), (sx, sy, 0.7), "stone_bank")

    HILLS = [(-24, 48, 0.4, 22, 1.3, 0.8, 0.50), (18, 54, 0.4, 20, 1.3, 0.75, 0.46), (52, 46, 0.4, 18, 1.2, 0.8, 0.42),
             (70, 26, 0.4, 14, 1.2, 0.8, 0.36), (-62, 38, 0.4, 16, 1.2, 0.8, 0.36)]
    for (mx, my, mz, mr, sx, sy, sz) in HILLS:
        env.add_sphere((mx, my, mz), mr, (sx, sy, sz), "hill_grass", seg=20, ring=12)

    def hill_surface(x, y):
        best = 0.5
        for (mx, my, mz, mr, sx, sy, sz) in HILLS:
            q = 1.0 - ((x - mx) / (mr * sx)) ** 2 - ((y - my) / (mr * sy)) ** 2
            if q > 0:
                best = max(best, mz + mr * sz * math.sqrt(q))
        return best

    # ---------- 2. 宫门（西向）＋翠微亭＋新赏室＋搴芳书屋 ----------
    g = MeshGroup("Bldg_Gongmen", mats)
    g.add_courtyard_hall(-70, 0, z0=0.5, bays=3, bay_w=3.6, depth=5.4, col_h=3.3,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True, rot_z=-math.pi / 2)
    g.finalize()
    add_plaque_board("Plaque_Ruyuan", (-70 - 2.7 - 1.0, -3.7, 4.0), 2.4, 0.66, mats, rot_z=-math.pi / 2)

    g = MeshGroup("Bldg_Cuiweiting", mats)
    zp = g.add_xumizuo_platform(-57, 2, 0.5, 6.4, 6.4, h=0.5, balustrades=False)
    add_pavilion(g, -57, 2, z0=zp, size=4.4, col_h=3.0, tile_mk="roof_gray", trim_mk="roof_gray_rib")
    g.finalize()

    g = MeshGroup("Bldg_WestHalls", mats)
    g.add_courtyard_hall(-57, 14, z0=0.5, bays=3, bay_w=3.0, depth=4.6, col_h=3.0, tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)  # 新赏室
    g.add_courtyard_hall(-58, -12, z0=0.5, bays=3, bay_w=3.0, depth=4.6, col_h=3.0, tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)  # 搴芳书屋
    g.add_courtyard_hall(-48, 4, z0=0.5, bays=3, bay_w=3.0, depth=4.6, col_h=3.0, tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)    # 听泉榭
    g.finalize()

    # ---------- 3. 中西部亭榭：云萝山馆、锦穀洲、引胜斋、撷秀亭、香林精舍、可月亭、静怡斋、挹霞亭 ----------
    g = MeshGroup("Bldg_MidWest", mats)
    g.add_courtyard_hall(-52, 26, z0=0.5, bays=3, bay_w=3.0, depth=4.4, col_h=2.9, tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)  # 云萝山馆
    g.add_courtyard_hall(-20, 14, z0=0.5, bays=3, bay_w=3.0, depth=4.4, col_h=2.9, tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)  # 锦穀洲
    g.add_courtyard_hall(-14, -8, z0=0.5, bays=3, bay_w=3.0, depth=4.4, col_h=2.9, tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)   # 引胜斋
    g.add_courtyard_hall(-6, 8, z0=0.5, bays=3, bay_w=3.0, depth=4.4, col_h=2.9, tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)     # 香林精舍
    g.add_courtyard_hall(8, 16, z0=0.5, bays=3, bay_w=3.0, depth=4.4, col_h=2.9, tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)     # 静怡斋
    g.finalize()

    g = MeshGroup("Bldg_MidWestPavilions", mats)
    for (px, py, doubled) in [(-18, 22, False), (-4, 24, False), (0, 2, False), (8, -22, False), (10, 26, True)]:
        zp = g.add_xumizuo_platform(px, py, 0.5, 6.4, 6.4, h=0.5, balustrades=False)
        add_pavilion(g, px, py, z0=zp, size=4.4, col_h=2.9, tile_mk="roof_gray", trim_mk="roof_gray_rib", double_eave=doubled)
    zp = g.add_xumizuo_platform(-10, 22, 0.5, 12.0, 7.6, h=0.5, balustrades=False)   # 待月台
    g.finalize()

    # ---------- 4. 大池四周：延清堂、芝兰室、清瑶榭、含碧楼、观丰榭 ----------
    g = MeshGroup("Bldg_Yanqingtang", mats)
    g.add_courtyard_hall(24, 19, z0=0.5, bays=5, bay_w=3.4, depth=7.0, col_h=3.6,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=False)
    g.finalize()
    add_plaque_board("Plaque_Yanqingtang", (24, 19 - 3.5 - 1.0, 4.5), 2.6, 0.7, mats, mat_key="plaque_2")

    g = MeshGroup("Bldg_EastPoolside", mats)
    g.add_courtyard_hall(10, 22, z0=0.5, bays=3, bay_w=3.0, depth=4.4, col_h=2.9, tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)   # 芝兰室
    g.add_courtyard_hall(48, 2, z0=0.5, bays=3, bay_w=3.0, depth=4.4, col_h=2.9, tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)     # 清瑶榭
    g.add_courtyard_hall(70, 4, z0=0.5, bays=3, bay_w=3.0, depth=4.4, col_h=2.9, tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True)     # 观丰榭
    g.finalize()

    g = MeshGroup("Bldg_Hanbilou", mats)
    add_double_eave_hall(g, 22, -22.5, z0=0.5, bays=5, bay_w=3.2, depth=5.4, col_h=3.4,
                         tile_mk="roof_gray", trim_mk="roof_gray_rib", rolled=True, upper_scale=0.84)   # 含碧楼（二层）
    g.finalize()

    # ---------- 5. 桥（转翠桥等跨溪） ----------
    g = MeshGroup("Bldg_Bridges", mats)
    g.add_marble_bridge(-33.5, 2.0, z_water=WATER_TOP, span=15.0, width=3.0, arch_rise=1.0, rot_z=0.0)
    g.add_marble_bridge(-33.5, -16.0, z_water=WATER_TOP, span=15.0, width=3.0, arch_rise=1.0, rot_z=0.0)
    g.add_marble_bridge(12.0, 10.0, z_water=WATER_TOP, span=8.0, width=3.2, arch_rise=1.0, rot_z=math.radians(90.0))
    g.finalize()

    # ---------- 6. 游廊 ----------
    g = MeshGroup("Arch_Corridors", mats)
    g.add_corridor((14.0, 19.0), (22.0, 19.0), z0=0.5, width=2.2, height=2.8)
    g.add_corridor((26.0, -14.0), (26.0, -18.0), z0=0.5, width=2.2, height=2.8)
    g.add_corridor((-62.0, 6.0), (-52.0, 6.0), z0=0.5, width=2.2, height=2.8)
    g.finalize()

    # ---------- 7. 花木山石 ----------
    for i, (px, py) in enumerate([(4, 6), (14, 4), (30, 8), (36, 2), (-4, -12), (-24, 6), (46, 8), (0, 14)]):
        taihu_rock(rock_nat, px, py, 0.55, 2.6, 3.2 + (i % 2) * 0.8, seed=700 + i)
    for i, (px, py) in enumerate([(-30, 34), (-10, 40), (10, 44), (30, 40), (46, 38), (62, 36), (-66, 20), (72, 16)]):
        pz = hill_surface(px, py) - 0.35
        pine_tree(pine_nat, px, py, max(0.5, pz), h=6.4 + (i % 3) * 0.8, r=2.0, seed=720 + i)
    for i, (px, py) in enumerate([(-2, 12), (10, 12), (30, 11.5), (44, 8), (-6, -16), (30, -17), (48, -14), (-26, 10)]):
        willow_tree(willow_nat, px, py, 0.5, h=5.4, r=1.8, seed=740 + i)
    for i, (px, py) in enumerate([(-44, 8), (-50, -4), (-40, -20), (-24, -20), (4, -24), (40, 20), (18, 26), (-10, 28), (56, 16), (66, 22)]):
        blossom_tree(blossom_nat, px, py, 0.5, h=4.2, r=1.7, mk="blossom_pink", seed=760 + i)
    rng = random.Random(1767)
    lotus_patch(pine_nat, rng, 20, -4, 18, 10, n=36)

    env.finalize()
    for grp in (pine_nat, willow_nat, rock_nat, blossom_nat):
        grp.finalize()

    far = MeshGroup("Scene_Far_Env", mats)
    far.add_box((0, 0, -0.75), (900, 900, 0.5), "grass")
    for (fx, fy, fr, fsx, fsy, fsz) in [(-30, 160, 80, 1.9, 0.5, 0.5), (130, 140, 70, 1.8, 0.5, 0.45), (-160, 40, 70, 1.7, 0.5, 0.45)]:
        far.add_sphere((fx, fy, 0), fr, (fsx, fsy, fsz), "hill_grass", seg=18, ring=8)
    far_obj = far.finalize()
    return far_obj


def main():
    args = parse_args()
    clear_scene()
    tmp_dir = Path("/tmp/ymy_plaque_ruyuan")
    tmp_dir.mkdir(parents=True, exist_ok=True)
    p1 = generate_plaque_texture(tmp_dir / "plaque_ruyuan.png", ["園", "如"], size=(960, 300))
    p2 = generate_plaque_texture(tmp_dir / "plaque_yanqingtang.png", ["堂", "清", "延"], size=(1040, 280))
    mats = build_standard_palette(plaque_path=p1)
    from ymy_kit.materials import make_image_mat
    mats["plaque_2"] = make_image_mat("Plaque_Yanqingtang_Mat", p2)
    add_extra_mats(mats)
    far_obj = build(mats)
    far_obj.hide_render = True
    export_glb(args.out)
    if args.glb_only:
        return
    far_obj.hide_render = False
    hero = add_camera("Cam_Hero", (-62.0, -76.0, 42.0), (0.0, 0.0, 2.0), lens=30.0)
    front = add_camera("Cam_Front", (0.0, -154.0, 12.0), (0.0, 0.0, 4.0), ortho_scale=170.0)
    side = add_camera("Cam_Side", (-160.0, 0.0, 12.0), (0.0, 0.0, 4.0), ortho_scale=170.0)
    oblique = add_camera("Cam_Oblique", (-58.0, -84.0, 74.0), (0.0, 0.0, 2.0), ortho_scale=180.0)
    render_standard_views(args.renders, "ruyuan", hero, front, side, oblique,
                          hero_samples=args.samples, studio_samples=max(10, args.samples // 2),
                          studio_hide=[far_obj])


if __name__ == "__main__":
    main()
