#!/usr/bin/env python3
"""
螺丝牌坊（luosipaifang）Blender 5.3.1 参数化建模脚本。

考据依据（公开史料与 1786 铜版画第十九图「线法山东门」）：
- 位于长春园西洋楼景区东部、线法山东侧，又称「线法山东门」「螺蛳牌楼」；
- 三券凯旋门式巴洛克石牌坊：中券高大、左右侧券略低，柱身配旋卷涡饰与壁柱，
  额枋与券额饰西洋贝壳、番草与卷涡山花，柱顶置石刻花瓶；
- 门前设对称半月形荷花池与规整石道，两侧辅以修剪柏篱与松柳。
- 严格遵循西洋楼形制：全场景无中文匾额、无任何文字或印章。

Usage:
  /snap/bin/blender --background --python scripts/3d/luosipaifang.py
"""

import math
import random
import sys
from pathlib import Path

import bpy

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
    make_pbr_mat,
    render_standard_views,
)


def extend_xiyanglou_mats(mats):
    mats["marble_carved"] = make_pbr_mat(
        "Marble_Carved", (0.76, 0.73, 0.67), roughness=0.45, noise_scale=3.4, noise_strength=0.16
    )
    mats["brick_warm"] = make_pbr_mat(
        "Brick_Warm_Stucco", (0.62, 0.30, 0.22), roughness=0.72, noise_scale=3.2, noise_strength=0.16
    )
    mats["hedge_green"] = make_pbr_mat(
        "Clipped_Cypress_Hedge", (0.12, 0.27, 0.11), roughness=0.82, noise_scale=4.2, noise_strength=0.22
    )
    mats["glaze_turquoise"] = make_pbr_mat(
        "Glaze_Peacock_Turquoise", (0.09, 0.42, 0.46), roughness=0.18, coat_weight=0.72, coat_roughness=0.08
    )
    return mats


def add_stone_urn(grp, x, y, z0, scale=1.0):
    """Carved Baroque marble urn/vase crowning gateway piers."""
    s = scale
    grp.add_box((x, y, z0 + 0.14 * s), (0.66 * s, 0.66 * s, 0.28 * s), "marble_carved")
    grp.add_cylinder((x, y, z0 + 0.38 * s), 0.18 * s, 0.22 * s, "marble_white", segments=10)
    grp.add_sphere((x, y, z0 + 0.78 * s), 0.34 * s, (1.0, 1.0, 1.25), "marble_white", seg=12, ring=8)
    grp.add_cylinder((x, y, z0 + 1.18 * s), 0.22 * s, 0.16 * s, "marble_carved", segments=10)
    grp.add_cylinder((x, y, z0 + 1.30 * s), 0.30 * s, 0.10 * s, "marble_white", segments=10)
    grp.add_cone((x, y, z0 + 1.56 * s), 0.16 * s, 0.03 * s, 0.42 * s, "marble_white", segments=8)


def add_spiral_pilaster(grp, x, y, z0, height, width=0.58):
    """Paired Baroque pilaster with spiral relief bands (echoing 'Luosi' motif)."""
    grp.add_box((x, y, z0 + 0.45), (width * 1.28, 1.32, 0.90), "marble_carved")
    grp.add_box((x, y, z0 + height * 0.5 + 0.2), (width, 1.16, height - 0.5), "marble_white")
    # Decorative spiral/helical relief ribs on front (-Y) and rear (+Y) faces
    n_rings = max(5, int(round(height * 1.6)))
    for i in range(n_rings):
        t = (i + 0.5) / n_rings
        rz = z0 + 0.95 + t * (height - 1.55)
        ox = math.sin(t * math.pi * 4.0) * width * 0.14
        for sy in (-0.62, 0.62):
            grp.add_box((x + ox, y + sy, rz), (width * 0.92, 0.14, 0.14), "marble_carved", rot_y=0.22)
    # Capital molding
    grp.add_box((x, y, z0 + height - 0.12), (width * 1.36, 1.38, 0.28), "marble_carved")
    grp.add_box((x, y, z0 + height + 0.08), (width * 1.50, 1.48, 0.16), "marble_white")


def add_arch_opening(grp, cx, cy, z_spring, inner_r, thickness, depth, segments=11):
    """Build genuine semicircular stone voussoir arch ring (open beneath for light)."""
    outer_r = inner_r + thickness
    mid_r = (inner_r + outer_r) * 0.5
    for i in range(segments):
        a0 = math.pi * i / segments
        a1 = math.pi * (i + 1) / segments
        am = 0.5 * (a0 + a1)
        chord = outer_r * math.sin(math.pi / segments) * 1.08
        vx = cx + math.cos(am) * mid_r
        vz = z_spring + math.sin(am) * mid_r
        mk = "marble_white" if i % 2 == 0 else "marble_carved"
        # Keystone accent at apex
        if i == segments // 2:
            grp.add_box((vx, cy, vz + 0.06), (chord * 1.15, depth + 0.24, thickness * 1.32), "marble_carved", rot_y=-(am - math.pi * 0.5))
        else:
            grp.add_box((vx, cy, vz), (chord, depth + 0.12, thickness), mk, rot_y=-(am - math.pi * 0.5))


def add_scallop_shell(grp, cx, cy, cz, radius=1.25):
    """Radiating 3D carved Baroque scallop-shell crest over the central arch (NO text)."""
    n_ribs = 9
    for i in range(n_ribs):
        u = i / (n_ribs - 1) - 0.5
        ang = u * 1.55
        rx = cx + math.sin(ang) * radius * 0.52
        rz = cz + math.cos(ang) * radius * 0.52
        mk = "marble_white" if i % 2 == 0 else "marble_carved"
        for sy in (-0.54, 0.54):
            grp.add_box((rx, cy + sy, rz), (0.20, 0.22, radius * 0.92), mk, rot_y=ang)
    for sy in (-0.52, 0.52):
        grp.add_sphere((cx, cy + sy, cz + 0.12), radius * 0.28, (1.4, 0.45, 0.9), "marble_carved", seg=10, ring=6)


def add_crescent_pool(grp, cx, cy, z_water=0.22, rx=5.2, ry=3.6, rot_side=1.0):
    """Crescent-shaped lotus pond flanking the gateway approach with continuous marble coping."""
    # Water surface sits cleanly ABOVE grass top (+0.19) and BELOW marble coping top (+0.52)
    grp.add_cylinder((cx, cy, z_water - 0.04), rx * 0.94, 0.08, "water_lake", segments=24)
    # Continuous oval stone coping rim (24 overlapping segments, zero gaps)
    n_seg = 24
    for i in range(n_seg):
        a = 2.0 * math.pi * i / n_seg
        px = cx + math.cos(a) * rx * 0.95
        py = cy + math.sin(a) * ry * 1.00
        # Match oval tangent angle
        tx = -rx * 0.95 * math.sin(a)
        ty = ry * 1.00 * math.cos(a)
        ang = math.atan2(ty, tx)
        grp.add_box((px, py, 0.34), (1.55, 0.56, 0.44), "marble_white", rot_z=ang)
    # Inner lotus pads resting on top of water
    rng = random.Random(int(abs(cx * 10 + cy)))
    for _ in range(12):
        ang = rng.uniform(0, 2 * math.pi)
        rad = rng.uniform(0.18, 0.72)
        grp.add_cylinder(
            (cx + math.cos(ang) * rx * rad, cy + math.sin(ang) * ry * rad, z_water + 0.02),
            rng.uniform(0.28, 0.48), 0.04, "willow_leaf", segments=9,
        )


def build_scene(mats):
    # 1. Bounded Xiyanglou grounds, stone avenue, crescent lotus ponds & formal perimeter walls
    env = MeshGroup("LSPF_Site_Ponds", mats)
    env.add_box((0.0, 0.0, -0.45), (62.0, 52.0, 0.65), "stone_bank")
    env.add_box((0.0, 0.0, -0.02), (60.8, 50.8, 0.42), "grass")
    # Axial imperial stone walkway running north-south through all 3 gateway bays
    env.add_box((0.0, 0.0, 0.22), (8.4, 48.0, 0.14), "paving_court")
    env.add_box((0.0, 0.0, 0.25), (4.6, 48.0, 0.12), "paving_path")
    # Apron plaza right beneath the triple-arch gateway
    env.add_box((0.0, 0.0, 0.24), (24.0, 8.2, 0.14), "paving_court")

    # Symmetrical circular-crescent lotus pools flanking the southern (-Y) approach
    add_crescent_pool(env, -11.2, -12.4, z_water=0.24, rx=4.2, ry=4.2, rot_side=-1.0)
    add_crescent_pool(env, 11.2, -12.4, z_water=0.24, rx=4.2, ry=4.2, rot_side=1.0)

    # Low enclosing Baroque brick-and-marble walls along far west/east edges
    for sx in (-26.5, 26.5):
        env.add_box((sx, 0.0, 1.35), (0.65, 42.0, 2.35), "brick_warm")
        env.add_box((sx, 0.0, 2.60), (0.88, 42.4, 0.22), "marble_white")
        env.add_box((sx, 0.0, 2.78), (0.98, 42.4, 0.16), "glaze_green")
    env.finalize()

    # 2. Triple-Arch Baroque Stone Gateway (螺丝牌坊 / 螺蛳牌楼)
    arch = MeshGroup("LSPF_Baroque_Gateway", mats)
    z0 = 0.30

    # Four main piers: inner piers at ±2.65m (central span 4.1m clear), outer piers at ±6.65m (side span 2.7m clear)
    add_spiral_pilaster(arch, -2.65, 0.0, z0, height=5.8, width=0.92)
    add_spiral_pilaster(arch, 2.65, 0.0, z0, height=5.8, width=0.92)
    add_spiral_pilaster(arch, -6.65, 0.0, z0, height=4.5, width=0.84)
    add_spiral_pilaster(arch, 6.65, 0.0, z0, height=4.5, width=0.84)

    # Solid spandrel backing blocks around arches so upper cornice rests solidly
    for sx in (-2.65, 2.65):
        arch.add_box((sx, 0.0, z0 + 5.95), (1.35, 1.48, 0.42), "marble_carved")
    # Central tall round arch (clear radius 2.05m -> apex inner z = 4.3 + 2.05 = 6.35m)
    add_arch_opening(arch, 0.0, 0.0, z_spring=z0 + 3.95, inner_r=2.10, thickness=0.62, depth=1.18, segments=13)
    # Side arch spandrel infill & lower round arches (clear radius 1.45m)
    for sgn in (-1.0, 1.0):
        cx = sgn * 4.65
        add_arch_opening(arch, cx, 0.0, z_spring=z0 + 2.45, inner_r=1.48, thickness=0.50, depth=1.08, segments=11)
        # Spandrel side masonry above side arch haunches
        arch.add_box((cx, 0.0, z0 + 4.35), (3.4, 1.08, 0.56), "marble_white")
        # Side arch entablature & green/yellow glazed tile coping
        arch.add_box((cx, 0.0, z0 + 4.78), (4.4, 1.44, 0.30), "marble_carved")
        arch.add_box((cx, 0.0, z0 + 5.04), (4.6, 1.56, 0.22), "glaze_green")
        # Carved Baroque stone urns crowning outer piers
        add_stone_urn(arch, sgn * 6.65, 0.0, z0 + 4.88, scale=1.05)

    # Central upper entablature above main arch
    arch.add_box((0.0, 0.0, z0 + 6.55), (6.8, 1.46, 0.42), "marble_white")
    arch.add_box((0.0, 0.0, z0 + 6.92), (7.2, 1.64, 0.32), "marble_carved")
    arch.add_box((0.0, 0.0, z0 + 7.18), (7.3, 1.72, 0.18), "glaze_turquoise")

    # Tiered Baroque attic block with blind carved scrollwork frame (ZERO text)
    arch.add_box((0.0, 0.0, z0 + 7.98), (5.2, 1.18, 1.45), "marble_white")
    for sy in (-0.64, 0.64):
        arch.add_box((0.0, sy, z0 + 7.98), (3.8, 0.10, 0.96), "marble_carved")
        arch.add_box((0.0, sy * 1.03, z0 + 7.98), (3.2, 0.06, 0.62), "brick_warm")
    # Curved Baroque scrolled volutes sloping from attic down to side arches
    for sgn in (-1.0, 1.0):
        for k in range(4):
            u = k / 3.0
            vx = sgn * (2.85 + u * 1.65)
            vz = z0 + 7.75 - u * 2.15
            arch.add_box((vx, 0.0, vz), (0.85, 0.96, 0.65), "marble_white", rot_y=sgn * 0.55)
            arch.add_cylinder((vx + sgn * 0.28, 0.0, vz - 0.10), 0.36, 1.08, "marble_carved", segments=10, rot_x=math.pi * 0.5)
        add_stone_urn(arch, sgn * 2.75, 0.0, z0 + 8.75, scale=0.92)

    # Crown cornice & radiating 3D scallop shell centerpiece
    arch.add_box((0.0, 0.0, z0 + 8.85), (5.8, 1.42, 0.30), "marble_carved")
    arch.add_box((0.0, 0.0, z0 + 9.10), (5.9, 1.50, 0.20), "glaze_yellow")
    add_scallop_shell(arch, 0.0, 0.0, z0 + 9.25, radius=1.45)
    add_stone_urn(arch, 0.0, 0.0, z0 + 10.60, scale=0.78)

    # Curved low Baroque wing walls connecting outer piers to side garden hedges
    for sgn in (-1.0, 1.0):
        for k in range(5):
            wx = sgn * (7.4 + k * 2.1)
            wy = -0.35 * k
            wh = 2.65 - k * 0.18
            arch.add_box((wx, wy, z0 + wh * 0.5), (2.25, 0.72, wh), "brick_warm", rot_z=-sgn * 0.16)
            arch.add_box((wx, wy, z0 + wh + 0.14), (2.35, 0.90, 0.26), "marble_white", rot_z=-sgn * 0.16)
            arch.add_box((wx, wy, z0 + wh + 0.34), (2.35, 0.96, 0.16), "glaze_green", rot_z=-sgn * 0.16)
        add_stone_urn(arch, sgn * 16.8, -1.65, z0 + 2.08, scale=0.80)
    arch.finalize()

    # 3. Formal clipped cypress hedges & framing pines/willows (clear central sightline)
    nat = MeshGroup("LSPF_Landscape", mats)
    for sx in (-6.2, 6.2):
        nat.add_box((sx, 11.2, 0.95), (1.35, 13.5, 1.55), "hedge_green")
    for sy in (-19.2, 16.8):
        for sx in (-17.5, 17.5):
            nat.add_box((sx, sy, 0.95), (8.5, 1.35, 1.55), "hedge_green")

    nat.add_tree_cluster(
        [
            (-21.5, 12.5, 0.20), (21.5, 12.5, 0.20),
            (-22.5, 3.0, 0.20), (22.5, 3.0, 0.20),
            (-21.0, -18.5, 0.20), (21.0, -18.5, 0.20),
            (-14.5, 18.5, 0.20), (14.5, 18.5, 0.20),
        ],
        style="pine", seed=1786,
    )
    nat.add_tree_cluster([(-18.5, -11.5, 0.20), (18.5, -11.5, 0.20)], style="willow", seed=1787)
    nat.finalize()


def main():
    clear_scene()
    mats = extend_xiyanglou_mats(build_standard_palette(plaque_path=None))
    build_scene(mats)
    export_glb(REPO_ROOT / "public" / "models" / "luosipaifang.glb")

    hero = add_camera("Cam_Hero", (-16.5, -26.5, 8.2), (0.0, 0.0, 4.2), lens=32.0)
    front = add_camera("Cam_Front", (0.0, -48.0, 5.2), (0.0, 0.0, 4.8), ortho_scale=36.0)
    side = add_camera("Cam_Side", (-52.0, -2.0, 5.2), (0.0, -2.0, 4.6), ortho_scale=44.0)
    oblique = add_camera("Cam_Oblique", (-36.0, -40.0, 28.0), (0.0, -1.0, 3.4), ortho_scale=58.0)
    render_standard_views(REPO_ROOT / "public" / "images" / "3d", "luosipaifang", hero, front, side, oblique)


if __name__ == "__main__":
    main()
