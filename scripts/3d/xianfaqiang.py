#!/usr/bin/env python3
"""
线法墙（xianfaqiang）Blender 5.3.1 参数化建模脚本。

考据依据（公开史料与 1786 铜版画第二十图「湖东线法画」）：
- 位于长春园西洋楼景区最东端、方河东岸，为支撑户外焦点透视画的砖石屏风断墙阵列；
- 方案严格体现「七道左右对称八字形断墙 + 后封口大墙」的建筑构造：
  面向中轴的内壁嵌欧式古典街景油画画屏（纯建筑透视彩绘，无文字），
  外背侧设砖砌扶壁与白石压顶，东端立大型封口山花墙，西临方河石驳岸与阶梯。
- 与 `xianfahua` 的远眺湖景视角互补，本景采用高位 3/4 建筑构造视角呈现七排八字墙空间秩序。
- 严格遵循西洋楼形制：全场景无中文匾额、无任何文字或字母。

Usage:
  /snap/bin/blender --background --python scripts/3d/xianfaqiang.py
"""

import math
import subprocess
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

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
    make_image_mat,
    make_pbr_mat,
    render_standard_views,
)


def generate_euro_facade_mural(out_path, size=(512, 384), variant="side"):
    """Generate a clean European Baroque street-perspective mural PNG (ZERO text/letters)."""
    out_p = Path(out_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    w, h = size
    code = f"""
from PIL import Image, ImageDraw

w, h = {w}, {h}
im = Image.new("RGB", (w, h), (168, 198, 222))
draw = ImageDraw.Draw(im)

# Soft sky gradient
for y in range(int(h * 0.52)):
    t = y / max(1, h * 0.52)
    r = int(134 + 68 * t)
    g = int(172 + 44 * t)
    b = int(206 + 18 * t)
    draw.line([(0, y), (w, y)], fill=(r, g, b))

# Distant misty blue hills
draw.polygon([(0, h*0.52), (w*0.2, h*0.42), (w*0.5, h*0.46), (w*0.8, h*0.39), (w, h*0.48), (w, h*0.60), (0, h*0.60)], fill=(120, 146, 152))

if {variant!r} == "closing":
    # Central classical European vista: domed basilica + receding colonnades + paved plaza
    draw.rectangle([0, int(h*0.60), w, h], fill=(192, 180, 156))
    # Perspective plaza lines
    cx, vy = w // 2, int(h * 0.56)
    for k in range(-5, 6):
        draw.line([(cx, vy), (cx + k * w * 0.22, h)], fill=(154, 140, 118), width=2)
    # Flanking receding palaces
    draw.polygon([(0, h*0.18), (w*0.36, h*0.46), (w*0.36, h*0.62), (0, h*0.82)], fill=(214, 192, 156))
    draw.polygon([(w, h*0.18), (w*0.64, h*0.46), (w*0.64, h*0.62), (w, h*0.82)], fill=(204, 178, 140))
    # Terracotta mansard roofs
    draw.polygon([(0, h*0.10), (w*0.36, h*0.42), (w*0.36, h*0.46), (0, h*0.18)], fill=(156, 78, 56))
    draw.polygon([(w, h*0.10), (w*0.64, h*0.42), (w*0.64, h*0.46), (w, h*0.18)], fill=(142, 68, 48))
    # Distant dome tower
    draw.rectangle([int(w*0.43), int(h*0.36), int(w*0.57), int(h*0.59)], fill=(224, 212, 188))
    draw.pieslice([int(w*0.43), int(h*0.24), int(w*0.57), int(h*0.46)], 180, 360, fill=(104, 134, 142))
    draw.rectangle([int(w*0.49), int(h*0.18), int(w*0.51), int(h*0.26)], fill=(198, 172, 118))
    # Recessed arches on side wings
    for row in (0.30, 0.50):
        for i in range(4):
            t = i / 4.0 + 0.05
            ax = int(w * 0.04 + w * 0.28 * t)
            ay = int(h * (row + 0.22 * t))
            aw = int(w * 0.04 * (1.0 - t * 0.5))
            ah = int(h * 0.14 * (1.0 - t * 0.5))
            draw.rectangle([ax, ay, ax + aw, ay + ah], fill=(64, 72, 82))
            draw.rectangle([w - ax - aw, ay, w - ax, ay + ah], fill=(64, 72, 82))
else:
    # Side wing wall: clean European 2-story ochre/cream facade with arched colonnade & roof
    draw.rectangle([0, int(h*0.62), w, h], fill=(178, 168, 146))
    draw.rectangle([0, int(h*0.16), w, int(h*0.62)], fill=(216, 194, 156))
    draw.polygon([(0, int(h*0.04)), (w, int(h*0.04)), (w, int(h*0.18)), (0, int(h*0.18))], fill=(154, 76, 56))
    # String courses
    draw.rectangle([0, int(h*0.38), w, int(h*0.41)], fill=(232, 224, 206))
    draw.rectangle([0, int(h*0.59), w, int(h*0.63)], fill=(228, 220, 202))
    # Classical upper windows & lower arched arcades
    for i in range(4):
        cx = int(w * (0.14 + i * 0.24))
        draw.rectangle([cx - 20, int(h*0.23), cx + 20, int(h*0.35)], fill=(66, 78, 92), outline=(238, 232, 218), width=4)
        draw.pieslice([cx - 24, int(h*0.43), cx + 24, int(h*0.52)], 180, 360, fill=(58, 66, 76))
        draw.rectangle([cx - 24, int(h*0.47), cx + 24, int(h*0.61)], fill=(58, 66, 76))
        draw.rectangle([cx - 32, int(h*0.18), cx - 26, int(h*0.62)], fill=(234, 226, 210))

# Outer warm stone border frame
draw.rectangle([0, 0, w - 1, h - 1], outline=(230, 224, 210), width=10)
im.save({str(out_p)!r})
"""
    subprocess.run(["python3", "-c", code], check=True)
    return out_p


def add_mural_quad(name, p0, p1, z0, z1, mat):
    """Create a UV-mapped vertical mural quad spanning p0->p1 from z0 to z1."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    v0 = bm.verts.new(Vector((p0[0], p0[1], z0)))
    v1 = bm.verts.new(Vector((p1[0], p1[1], z0)))
    v2 = bm.verts.new(Vector((p1[0], p1[1], z1)))
    v3 = bm.verts.new(Vector((p0[0], p0[1], z1)))
    f = bm.faces.new([v0, v1, v2, v3])
    for loop, uv in zip(f.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
        loop[uv_layer].uv = uv
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    return obj


def add_urn(grp, x, y, z0, scale=0.72):
    s = scale
    grp.add_box((x, y, z0 + 0.14 * s), (0.64 * s, 0.64 * s, 0.28 * s), "marble_carved")
    grp.add_sphere((x, y, z0 + 0.65 * s), 0.30 * s, (1.0, 1.0, 1.25), "marble_white", seg=10, ring=7)
    grp.add_cone((x, y, z0 + 1.18 * s), 0.14 * s, 0.02 * s, 0.36 * s, "marble_white", segments=8)


def build_scene(mats):
    # 1. East bank of Fanghe (Square River), stone-revetted podium & tapered perspective avenue
    env = MeshGroup("XFQ_Terrace_Fanghe", mats)
    env.add_box((0.0, 0.0, -0.58), (92.0, 62.0, 0.65), "stone_bank")
    # Recessed western water channel (Fanghe)
    env.add_box((-34.5, 0.0, -0.24), (22.4, 60.8, 0.32), "water_lake")
    # Main east land terrace
    env.add_box((11.5, 0.0, -0.02), (68.0, 60.8, 0.56), "grass")
    # Dressed marble quay wall along east bank of Fanghe (x = -22.8)
    env.add_box((-22.8, 0.0, 0.14), (1.35, 60.8, 0.86), "marble_carved")
    env.add_box((-22.6, 0.0, 0.56), (1.55, 60.8, 0.16), "marble_white")
    # Viewing steps & shoreline balustrades
    for i in range(4):
        env.add_box((-21.6 + i * 0.55, 0.0, 0.34 + i * 0.10), (0.62, 12.0, 0.24), "marble_white")
    for sy_pair in ((-25.0, -7.2), (7.2, 25.0)):
        ym = 0.5 * (sy_pair[0] + sy_pair[1])
        yl = sy_pair[1] - sy_pair[0]
        env.add_box((-22.4, ym, 1.02), (0.28, yl, 0.72), "marble_white")
    add_urn(env, -22.4, -6.9, 0.64, scale=0.80)
    add_urn(env, -22.4, 6.9, 0.64, scale=0.80)

    # Raised perspective podium holding all 7 pairs of splayed screen walls + rear closing wall
    z_pod = 0.68
    env.add_box((9.2, 0.0, 0.44), (58.0, 40.0, 0.48), "paving_court")
    # Converging stone central perspective avenue (narrows from ±10.2m at x=-19 to ±4.2m at x=+33)
    for i in range(10):
        u = i / 10.0
        xc = -19.0 + u * 52.0 + 2.6
        hw = 10.2 - u * 6.0
        mk = "paving_path" if i % 2 == 0 else "paving_court"
        env.add_box((xc, 0.0, z_pod - 0.02), (5.3, hw * 2.0, 0.08), mk)
    # Outer low courtyard perimeter walls
    for sy in (-23.8, 23.8):
        env.add_box((10.5, sy, 1.48), (62.0, 0.68, 2.35), "brick_warm")
        env.add_box((10.5, sy, 2.72), (62.4, 0.88, 0.22), "marble_white")
        env.add_box((10.5, sy, 2.90), (62.4, 0.96, 0.16), "glaze_green")
    env.finalize()

    # 2. Seven symmetrical pairs of splayed perspective screen walls (七道八字形断墙) + rear closing facade
    walls = MeshGroup("XFQ_Seven_Perspective_Walls", mats)
    # Explicitly 7 pairs (indices 0..6) increasing in eastward spacing & subtle height taper
    tiers = [
        # (x_center, y_inner, length, height, splay_angle_rad)
        (-16.2, 10.0, 5.2, 8.2, 0.24),
        (-11.4,  9.0, 5.6, 8.0, 0.22),
        ( -5.8,  8.0, 6.0, 7.8, 0.20),
        (  0.6,  7.0, 6.4, 7.5, 0.18),
        (  7.8,  6.1, 6.8, 7.2, 0.16),
        ( 15.8,  5.2, 7.2, 6.9, 0.14),
        ( 24.4,  4.4, 7.6, 6.6, 0.12),
    ]

    for idx, (xc, y_in, wlen, wh, ang) in enumerate(tiers):
        for sgn in (-1.0, 1.0):
            # Splay outward as moving east (+X)
            rot_z = sgn * ang
            cos_r, sin_r = math.cos(rot_z), math.sin(rot_z)
            cy = sgn * (y_in + wlen * 0.5 * math.sin(abs(ang)) + 0.5)
            # Solid brick masonry wall body
            walls.add_box((xc, cy, z_pod + wh * 0.5), (wlen, 0.78, wh), "brick_warm", rot_z=rot_z)
            # Stone plinth base & white marble pilasters at both ends
            walls.add_box((xc, cy, z_pod + 0.45), (wlen + 0.36, 1.05, 0.90), "marble_carved", rot_z=rot_z)
            for ex in (-wlen * 0.48, wlen * 0.48):
                px = xc + ex * cos_r
                py = cy + ex * sin_r
                walls.add_box((px, py, z_pod + wh * 0.5), (0.48, 0.98, wh + 0.12), "marble_white", rot_z=rot_z)
            # Moulded top cornice & glazed green/yellow coping
            walls.add_box((xc, cy, z_pod + wh + 0.16), (wlen + 0.46, 1.08, 0.32), "marble_white", rot_z=rot_z)
            walls.add_box((xc, cy, z_pod + wh + 0.40), (wlen + 0.56, 1.16, 0.20), "glaze_green", rot_z=rot_z)
            walls.add_box((xc, cy, z_pod + wh + 0.56), (wlen + 0.18, 0.32, 0.14), "glaze_yellow", rot_z=rot_z)
            # Decorative outer masonry buttresses (proves structural screen construction on oblique/rear views!)
            for bx in (-wlen * 0.26, wlen * 0.26):
                nx = -sin_r * sgn
                ny = cos_r * sgn
                fx = xc + bx * cos_r + nx * 0.68
                fy = cy + bx * sin_r + ny * 0.68
                walls.add_box((fx, fy, z_pod + wh * 0.34), (0.52, 0.85, wh * 0.68), "brick_warm", rot_z=rot_z)
                walls.add_box((fx, fy, z_pod + wh * 0.69), (0.58, 0.92, 0.18), "marble_white", rot_z=rot_z)
            # Urn finial on inner leading edge
            ix = xc - wlen * 0.46 * cos_r
            iy = cy - wlen * 0.46 * sin_r
            add_urn(walls, ix, iy, z_pod + wh + 0.50, scale=0.64)

            # Inner-facing European street mural panel facing toward the central axis (-sgn Y)
            inward_n_x = sin_r * sgn
            inward_n_y = -cos_r * sgn
            off = 0.43
            p_start = (xc - (wlen * 0.44) * cos_r + inward_n_x * off, cy - (wlen * 0.44) * sin_r + inward_n_y * off)
            p_end = (xc + (wlen * 0.44) * cos_r + inward_n_x * off, cy + (wlen * 0.44) * sin_r + inward_n_y * off)
            if sgn > 0:
                add_mural_quad(f"XFQ_Mural_{idx}_N", p_end, p_start, z_pod + 0.98, z_pod + wh - 0.32, mats["mural_side"])
            else:
                add_mural_quad(f"XFQ_Mural_{idx}_S", p_start, p_end, z_pod + 0.98, z_pod + wh - 0.32, mats["mural_side"])

    # Rear closing perspective facade wall (x = +33.5m, width 22m, height 10.6m)
    rx = 33.5
    walls.add_box((rx, 0.0, z_pod + 5.2), (1.05, 22.0, 10.4), "brick_warm")
    walls.add_box((rx, 0.0, z_pod + 0.52), (1.35, 22.6, 1.04), "marble_carved")
    for py in (-10.6, -5.4, 5.4, 10.6):
        walls.add_box((rx, py, z_pod + 5.2), (1.36, 0.72, 10.4), "marble_white")
        # Rear brick buttress supporting the tall closing screen
        walls.add_box((rx + 1.15, py, z_pod + 3.4), (1.45, 0.85, 6.8), "brick_warm")
        walls.add_box((rx + 1.15, py, z_pod + 6.88), (1.58, 0.98, 0.22), "marble_white")
    walls.add_box((rx, 0.0, z_pod + 10.55), (1.48, 22.8, 0.38), "marble_white")
    walls.add_box((rx, 0.0, z_pod + 10.86), (1.58, 23.0, 0.24), "glaze_turquoise")
    # Baroque scrolled pediment crown on rear closing wall
    walls.add_box((rx, 0.0, z_pod + 11.75), (1.28, 9.6, 1.55), "marble_white")
    walls.add_box((rx, 0.0, z_pod + 12.66), (1.46, 10.2, 0.28), "glaze_yellow")
    add_urn(walls, rx, 0.0, z_pod + 12.80, scale=0.88)
    add_urn(walls, rx, -10.6, z_pod + 10.98, scale=0.80)
    add_urn(walls, rx, 10.6, z_pod + 10.98, scale=0.80)

    # Large closing vista mural facing west (-X) toward the Fanghe viewer
    add_mural_quad("XFQ_Mural_Closing", (rx - 0.58, -9.8), (rx - 0.58, 9.8), z_pod + 1.05, z_pod + 10.1, mats["mural_closing"])
    walls.finalize()

    # 3. Formal clipped cypress hedges & outer framing pines
    nat = MeshGroup("XFQ_Landscape", mats)
    for sy in (-18.2, 18.2):
        nat.add_box((6.5, sy, 1.05), (44.0, 1.45, 1.65), "hedge_green")
    nat.add_tree_cluster(
        [
            (-16.0, 21.0, 0.26), (4.0, 21.2, 0.26), (26.0, 21.0, 0.26),
            (-16.0, -21.0, 0.26), (4.0, -21.2, 0.26), (26.0, -21.0, 0.26),
            (39.0, -12.0, 0.26), (39.0, 12.0, 0.26), (40.0, 0.0, 0.26),
        ],
        style="pine", seed=1786,
    )
    nat.finalize()


def main():
    clear_scene()
    tmp_dir = SCRIPT_DIR / "_tmp_murals"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    mural_side_png = generate_euro_facade_mural(tmp_dir / "xfq_side.png", variant="side")
    mural_closing_png = generate_euro_facade_mural(tmp_dir / "xfq_closing.png", variant="closing")

    mats = build_standard_palette(plaque_path=None)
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
    mats["mural_side"] = make_image_mat("Mural_Euro_Side", mural_side_png, roughness=0.68)
    mats["mural_closing"] = make_image_mat("Mural_Euro_Closing", mural_closing_png, roughness=0.68)

    build_scene(mats)
    export_glb(REPO_ROOT / "public" / "models" / "xianfaqiang.glb")

    for p in (mural_side_png, mural_closing_png):
        if p.exists():
            p.unlink()
    if tmp_dir.exists() and not any(tmp_dir.iterdir()):
        tmp_dir.rmdir()

    # Elevated 3/4 architectural construction vantage emphasizing all 7 splayed pairs & buttresses
    hero = add_camera("Cam_Hero", (-44.0, -34.0, 22.0), (8.0, 0.0, 3.8), lens=32.0)
    front = add_camera("Cam_Front", (-92.0, 0.0, 6.2), (8.0, 0.0, 4.8), ortho_scale=68.0)
    side = add_camera("Cam_Side", (8.0, -92.0, 6.8), (8.0, 0.0, 4.8), ortho_scale=88.0)
    oblique = add_camera("Cam_Oblique", (-26.0, -68.0, 50.0), (8.0, 0.0, 3.2), ortho_scale=96.0)
    render_standard_views(REPO_ROOT / "public" / "images" / "3d", "xianfaqiang", hero, front, side, oblique)


if __name__ == "__main__":
    main()
