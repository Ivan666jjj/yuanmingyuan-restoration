#!/usr/bin/env python3
"""
Starter template demonstrating `ymy_kit` for a new Yuanmingyuan 3D scene restoration:
builds a bounded lakefront courtyard hall + corridors + marble arch bridge + trees,
and exports a metric Y-up uncompressed GLB plus optional hero & 3-view WebP renders.

Usage:
  blender --background --python scripts/3d/template_scene.py -- --glb-only --out /tmp/demo.glb
  blender --background --python scripts/3d/template_scene.py
"""

import argparse
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from ymy_kit import (
    MeshGroup,
    add_camera,
    build_standard_palette,
    clear_scene,
    export_glb,
    render_standard_views,
)


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description="Yuanmingyuan ymy_kit starter scene template")
    ap.add_argument("--glb-only", action="store_true", help="Export GLB only and skip Cycles renders")
    ap.add_argument("--out", default=str(SCRIPT_DIR / "renders" / "template_demo.glb"), help="Output GLB path")
    return ap.parse_args(argv)


def build_demo_scene(mats):
    # 1. Bounded island terrain & lake (zero infinite horizon planes in GLB)
    env = MeshGroup("Demo_Island_Water", mats)
    env.add_box((0.0, 2.0, -0.30), (62.0, 68.0, 0.50), "water_lake")
    env.add_box((0.0, 4.0, -0.02), (44.0, 44.0, 0.55), "grass")
    env.add_box((0.0, -18.5, 0.02), (44.0, 1.0, 0.60), "stone_bank")
    env.add_box((0.0, 4.0, 0.28), (30.0, 32.0, 0.06), "paving_court")
    env.finalize()

    # 2. Front-to-back courtyard compound (Palace Gate -> Main Hall -> Rear Hall + Corridors)
    palace = MeshGroup("Demo_Palace_Compound", mats)
    palace.add_courtyard_hall(0.0, -11.0, z0=0.30, bays=3, bay_w=3.2, depth=5.6, col_h=3.1, tile_mk="roof_gray", trim_mk="glaze_green")
    palace.add_courtyard_hall(0.0, 3.0, z0=0.30, bays=5, bay_w=3.8, depth=9.2, col_h=3.8, tile_mk="glaze_yellow")
    palace.add_courtyard_hall(0.0, 16.5, z0=0.30, bays=5, bay_w=3.4, depth=7.2, col_h=3.3, tile_mk="roof_gray", trim_mk="glaze_green", rolled=True)
    palace.add_corridor((-8.5, -9.5), (-11.0, 2.0), z0=0.30)
    palace.add_corridor((8.5, -9.5), (11.0, 2.0), z0=0.30)
    palace.add_marble_bridge(0.0, -23.5, z_water=-0.05, span=10.5, width=3.4, rot_z=1.5708)
    palace.finalize()

    # 3. Seasonal landscape plantings
    trees = MeshGroup("Demo_Trees", mats)
    trees.add_tree_cluster([(-17.0, -4.0, 0.25), (17.5, -3.5, 0.25), (-16.0, 14.0, 0.25)], style="pine", seed=1744)
    trees.add_tree_cluster([(17.0, 13.5, 0.25), (-12.5, -18.0, 0.25)], style="ginkgo", seed=1860)
    trees.finalize()


def main():
    args = parse_args()
    clear_scene()
    mats = build_standard_palette()
    build_demo_scene(mats)
    export_glb(args.out)

    if not args.glb_only:
        hero = add_camera("Cam_Hero", (-36.0, -52.0, 24.0), (0.0, 2.0, 3.0), lens=35.0)
        front = add_camera("Cam_Front", (0.0, -90.0, 5.5), (0.0, 2.0, 4.0), ortho_scale=76.0)
        side = add_camera("Cam_Side", (-90.0, 2.0, 5.5), (0.0, 2.0, 4.0), ortho_scale=84.0)
        oblique = add_camera("Cam_Oblique", (-50.0, -58.0, 44.0), (0.0, 2.0, 2.5), ortho_scale=92.0)
        render_standard_views(SCRIPT_DIR / "renders", "template_demo", hero, front, side, oblique)


if __name__ == "__main__":
    main()
