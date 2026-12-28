"""Shared full-environment helpers for the 2026-12-28 scene rework scripts.

Used by the rewritten ruguhanjin / jianbiting / yingqingzhai / ruyuan /
songfenglouyue / zhanqingxuan / chunzezhai / shengdongshi scripts.
All helpers mirror the conventions of fanghu.py / zibishanfang.py:
Z-up metres, south = -y, terrain/water groups named `Terrain_*` (growth kind 0),
landscape groups named `Landscape_*` (kind 2), buildings `Bldg_*` (kind 1).
"""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

WATER_TOP = -0.02


def add_extra_mats(mats):
    from ymy_kit.materials import make_pbr_mat
    mats["hill_grass"] = make_pbr_mat("Hill_Grass", (0.20, 0.40, 0.15), roughness=0.90, noise_scale=1.4, noise_strength=0.30)
    mats["blossom_white"] = make_pbr_mat("Blossom_White", (0.90, 0.88, 0.83), roughness=0.80, noise_scale=3.0, noise_strength=0.08)
    mats["blossom_pink"] = make_pbr_mat("Blossom_Pink", (0.86, 0.56, 0.60), roughness=0.80, noise_scale=3.0, noise_strength=0.10)
    mats["reeds"] = make_pbr_mat("Reed_Green", (0.42, 0.46, 0.22), roughness=0.85)
    return mats


def add_plaque_board(name, center, width, height, mats, mat_key="plaque_main", rot_z=0.0):
    """Gilded-framed plaque board (UV-mapped image material) facing -y, rotatable about z."""
    cx, cy, cz = center
    hw, hh = width * 0.5, height * 0.5
    thick = 0.08
    c, s = math.cos(rot_z), math.sin(rot_z)

    def W(lx, ly):
        return (cx + lx * c - ly * s, cy + lx * s + ly * c)

    frame = bmesh.new()
    # frame as a slightly larger thin box behind the panel
    bmesh.ops.create_cube(frame, size=1.0,
                          matrix=Matrix.Translation(Vector((cx, cy, cz)))
                          @ Matrix.Rotation(rot_z, 4, "Z")
                          @ Matrix.Diagonal((width + 0.16, thick, height + 0.14, 1.0)))
    fmesh = bpy.data.meshes.new(name + "_Frame")
    frame.to_mesh(fmesh)
    frame.free()
    fobj = bpy.data.objects.new(name + "_Frame", fmesh)
    bpy.context.collection.objects.link(fobj)
    fobj.data.materials.append(mats["bronze_gold"])

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    y_front = -thick * 0.5 - 0.014
    vs = [bm.verts.new(Vector((*W(lx, y_front), cz + dz))) for lx, dz in ((-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh))]
    f = bm.faces.new(vs)
    for loop, uv in zip(f.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
        loop[uv_layer].uv = uv
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mats[mat_key])
    return obj


def add_pavilion(g, cx, cy, z0=0.0, size=5.0, col_h=3.2, tile_mk="roof_gray", trim_mk=None,
                 rot_z=0.0, raised=0.0, double_eave=False, ridge_ratio=0.62, bays=1, col_r=0.17):
    """Single or double-eave pyramidal square pavilion."""
    base = z0 + raised
    g.add_column_grid(cx, cy, base, size, size, bays, col_h=col_h, col_r=col_r, rot_z=rot_z)
    g.add_eave_bracket_band(cx, cy, base + col_h, size, size, bays, rot_z=rot_z)
    g.add_pyramid_roof(cx, cy, base + col_h, size, ridge_h=size * ridge_ratio, tile_mk=tile_mk, trim_mk=trim_mk, rot_z=rot_z)
    if double_eave:
        u = size * 0.72
        z2 = base + col_h + 0.42
        g.add_column_grid(cx, cy, z2, u, u, 1, col_h=col_h * 0.56, col_r=0.14, rot_z=rot_z)
        g.add_pyramid_roof(cx, cy, z2 + col_h * 0.56, u, ridge_h=size * ridge_ratio * 0.82, tile_mk=tile_mk, trim_mk=trim_mk, rot_z=rot_z)
    return base


def add_wall_line(g, x1, y1, x2, y2, z0=0.5, h=2.9, thick=0.7, mat="wall_palace_red", cap="roof_gray"):
    dx, dy = x2 - x1, y2 - y1
    length = math.hypot(dx, dy)
    if length < 0.3:
        return
    ang = math.atan2(dy, dx)
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    g.add_box((cx, cy, z0 + h / 2), (length, thick, h), mat, rot_z=ang)
    g.add_box((cx, cy, z0 + h + 0.12), (length + 0.5, thick + 0.6, 0.26), cap, rot_z=ang)


def pine_tree(g, x, y, z0, h=6.8, r=2.1, seed=0):
    rng = random.Random(seed)
    g.add_cylinder((x, y, z0 + h * 0.30), 0.18, h * 0.60, "bark_brown", segments=7)
    for i in range(3):
        zz = z0 + h * (0.52 + 0.15 * i)
        rr = r * (1.0 - 0.22 * i)
        g.add_sphere((x + rng.uniform(-0.4, 0.4), y + rng.uniform(-0.4, 0.4), zz), rr,
                     (1.18, 1.05, 0.52), "pine_leaf", seg=10, ring=6)


def willow_tree(g, x, y, z0, h=6.2, r=2.1, seed=0):
    rng = random.Random(seed)
    g.add_cylinder((x, y, z0 + h * 0.30), 0.17, h * 0.60, "bark_brown", segments=7)
    g.add_sphere((x, y, z0 + h * 0.72), r * 0.92, (1.12, 1.05, 0.70), "willow_leaf", seg=10, ring=7)
    for k in range(5):
        ang = k * (math.pi * 2.0 / 5.0) + rng.uniform(-0.2, 0.2)
        g.add_sphere((x + math.cos(ang) * r * 0.56, y + math.sin(ang) * r * 0.56, z0 + h * 0.60),
                     r * 0.48, (0.95, 0.95, 0.90), "willow_leaf", seg=8, ring=6)


def blossom_tree(g, x, y, z0, h=4.4, r=1.7, mk="blossom_white", seed=0):
    rng = random.Random(seed)
    g.add_cylinder((x, y, z0 + h * 0.28), 0.13, h * 0.56, "bark_brown", segments=7)
    for _ in range(3):
        g.add_sphere((x + rng.uniform(-0.55, 0.55), y + rng.uniform(-0.55, 0.55), z0 + h * rng.uniform(0.62, 0.86)),
                     r * rng.uniform(0.62, 0.85), (1.05, 1.0, 0.78), mk, seg=9, ring=6)


def taihu_rock(g, x, y, z0, w, h, seed=0, mk="rock_taihu"):
    rng = random.Random(seed)
    g.add_sphere((x, y, z0 + h * 0.34), w * 0.5, (1.0, 0.82, h * 0.68 / (w * 0.5)), mk, seg=9, ring=6)
    g.add_sphere((x + rng.uniform(-0.22, 0.22) * w, y + rng.uniform(-0.18, 0.18) * w, z0 + h * 0.76),
                 w * 0.30, (1.0, 0.82, h * 0.48 / (w * 0.30)), mk, seg=8, ring=6)


def land(g, cx, cy, w, d, top=0.5, mk="grass"):
    g.add_box((cx, cy, top - 0.43), (w, d, 0.86), mk)


def water(g, cx, cy, w, d, top=WATER_TOP, rot_z=0.0):
    g.add_box((cx, cy, top - 0.25), (w, d, 0.5), "water_lake", rot_z=rot_z)


def round_island(g, cx, cy, r, top=0.5, mk="grass", bank=True):
    """Round island: soil disc (cylinder) plus a thin stone-bank ring just above water."""
    g.add_cylinder((cx, cy, top - 0.43), r, 0.86, mk, segments=36)
    if bank:
        g.add_cylinder((cx, cy, 0.10), r + 0.5, 0.42, "stone_bank", segments=36)


def lotus_patch(g, rng, cx, cy, rx, ry, n=26, top=WATER_TOP):
    for _ in range(n):
        a = rng.uniform(0, math.pi * 2)
        rr = math.sqrt(rng.uniform(0.05, 1.0))
        g.add_cylinder((cx + math.cos(a) * rx * rr, cy + math.sin(a) * ry * rr, top + 0.04),
                       rng.uniform(0.30, 0.62), 0.03, "willow_leaf", segments=9)


def add_double_eave_hall(g, cx, cy, z0=0.0, bays=5, bay_w=3.8, depth=9.0, col_h=3.6,
                         tile_mk="roof_gray", trim_mk=None, rolled=False, rot_z=0.0,
                         upper_scale=0.62):
    """重檐殿：须弥座 + 下层柱网/檐 + 上层收进 + 上层屋顶。"""
    span_w = bays * bay_w
    top_z = g.add_xumizuo_platform(cx, cy, z0, span_w + 3.2, depth + 2.8, h=1.05, balustrades=(bays >= 5))
    g.add_column_grid(cx, cy, top_z, span_w, depth, bays, col_h=col_h, rot_z=rot_z)
    g.add_eave_bracket_band(cx, cy, top_z + col_h, span_w, depth, bays, rot_z=rot_z)
    g.add_qing_roof(cx, cy, top_z + col_h, span_w, depth, ridge_h=1.1, tile_mk=tile_mk,
                    trim_mk=trim_mk, rolled=rolled, rot_z=rot_z, skip_ridge=True)
    up_w = span_w * upper_scale
    up_d = depth * upper_scale
    up_z = top_z + col_h + 1.05
    up_h = col_h * 0.72
    g.add_column_grid(cx, cy, up_z, up_w, up_d, bays, col_h=up_h, rot_z=rot_z)
    g.add_eave_bracket_band(cx, cy, up_z + up_h, up_w, up_d, bays, rot_z=rot_z)
    g.add_qing_roof(cx, cy, up_z + up_h, up_w, up_d, ridge_h=max(1.6, up_d * 0.28),
                    tile_mk=tile_mk, trim_mk=trim_mk, rolled=rolled, rot_z=rot_z)
    return top_z


def add_porched_hall(g, cx, cy, z0=0.0, bays=7, bay_w=3.0, depth=6.4, col_h=3.6,
                     front_porch=3, rear_porch=5, tile_mk="roof_gray", trim_mk=None,
                     rolled=False, rot_z=0.0):
    """主殿 + 南向三间前抱厦 + 北向五间后抱厦（春泽斋 / 生冬室式格局）。"""
    z = g.add_courtyard_hall(cx, cy, z0=z0, bays=bays, bay_w=bay_w, depth=depth,
                             col_h=col_h, tile_mk=tile_mk, trim_mk=trim_mk, rolled=rolled, rot_z=rot_z)
    if front_porch:
        dx = -math.sin(rot_z) * (depth * 0.5 + 2.3)
        dy = -math.cos(rot_z) * (depth * 0.5 + 2.3)
        g.add_courtyard_hall(cx + dx, cy + dy, z0=z0, bays=front_porch, bay_w=bay_w,
                             depth=4.2, col_h=col_h * 0.8, tile_mk=tile_mk, trim_mk=trim_mk,
                             rolled=rolled, rot_z=rot_z)
    if rear_porch:
        dx = math.sin(rot_z) * (depth * 0.5 + 1.9)
        dy = math.cos(rot_z) * (depth * 0.5 + 1.9)
        g.add_courtyard_hall(cx + dx, cy + dy, z0=z0, bays=rear_porch, bay_w=bay_w,
                             depth=4.4, col_h=col_h * 0.8, tile_mk=tile_mk, trim_mk=trim_mk,
                             rolled=rolled, rot_z=rot_z)
    return z
