"""
Shared photorealistic Blender 5.x helpers for Yuanmingyuan 3D restorations (ymy_kit):
- glTF-native PBR texture material builder (Albedo + Normal + Roughness, zero procedural noise nodes)
- World-space box UV auto-projection (preserves explicit plaque, Hexi & foliage [0..1] UVs)
- Layered RGBA feathered tree generator (pine, willow, ginkgo/autumn, cypress, xianfa_pine)
- Fast deterministic hemisphere BVH ray-cast Vertex AO bake (COLOR_0)
- Uncompressed Y-up GLB exporter with automatic glTF JSON alphaMode=MASK patching

License: MIT (script) / CC BY-SA 4.0 (assets).
"""

import json
import math
import random
import struct
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

TEX_DIR = Path(__file__).resolve().parent / "textures"

DEFAULT_MAT_UV_SCALES = {
    "grass": 0.14,
    "lawn": 0.14,
    "paving": 0.22,
    "brick_court": 0.22,
    "courtyard": 0.22,
    "road": 0.20,
    "path": 0.22,
    "limestone": 0.22,
    "marble": 0.30,
    "stone": 0.28,
    "revetment": 0.30,
    "masonry": 0.28,
    "wall": 0.24,
    "plaster": 0.24,
    "brick": 0.42,
    "tile": 0.32,
    "roof": 0.32,
    "glaze": 0.34,
    "timber": 0.52,
    "wood": 0.52,
    "lattice": 0.60,
    "bark": 0.62,
    "rock": 0.30,
    "bronze": 0.55,
    "sculpture": 0.55,
}

DEFAULT_SKIP_AO_KEYS = (
    "plaque",
    "匾",
    "danbi",
    "丹陛",
    "water",
    "lake",
    "pool",
    "jet",
    "spray",
    "mist",
    "pine",
    "willow",
    "ginkgo",
    "autumn",
    "foliage",
    "canopy",
    "bough",
    "松冠",
    "paper",
    "素纸",
    "distant",
)

DEFAULT_ALPHA_MASK_KEYS = (
    "pine_canopy",
    "pine_xianfa",
    "pinefoliage",
    "willow_foliage",
    "willowfoliage",
    "willow_leaf",
    "ginkgo_autumn",
    "ginkgo_gold",
    "ginkgogold",
    "autumn_canopy",
    "松冠",
    "pine_bough",
    "willow_bough",
    "ginkgo_bough",
)


def _load_tex_image(filename, colorspace="sRGB"):
    p = TEX_DIR / filename
    if not p.exists():
        raise FileNotFoundError(f"[ymy_kit.photoreal] Missing texture: {p}")
    img = bpy.data.images.load(str(p), check_existing=True)
    img.colorspace_settings.name = colorspace
    try:
        img.pack()
    except Exception:
        pass
    return img


def make_textured_pbr_mat(
    name,
    tex_key,
    rough=0.65,
    metallic=0.0,
    normal_strength=1.0,
    coat_weight=0.0,
    coat_roughness=0.12,
    uv_scale=(1.0, 1.0, 1.0),
    alpha_clip=False,
    double_sided=False,
    tint=None,
    has_rough=True,
    has_normal=True,
    single_albedo_file=None,
):
    """Create a clean glTF-native Principled BSDF material backed by packed image textures."""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metallic
    if coat_weight > 0.0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat_weight
        bsdf.inputs["Coat Roughness"].default_value = coat_roughness
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = uv_scale
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])

    if single_albedo_file is not None:
        alb_file = single_albedo_file
    elif alpha_clip:
        alb_file = f"{tex_key}_rgba.png"
    else:
        alb_file = f"{tex_key}_alb.jpg"

    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = _load_tex_image(alb_file, "sRGB")
    tex.extension = "CLIP" if alpha_clip else "REPEAT"
    nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])

    if tint is not None:
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        mix.inputs[7].default_value = (*tint, 1.0)
        nt.links.new(tex.outputs["Color"], mix.inputs[6])
        nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    else:
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])

    if alpha_clip:
        nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
        if hasattr(m, "blend_method"):
            m.blend_method = "CLIP"
        if hasattr(m, "alpha_threshold"):
            m.alpha_threshold = 0.42
        if hasattr(m, "surface_render_method"):
            m.surface_render_method = "DITHERED"

    if double_sided:
        m.use_backface_culling = False

    if has_rough and not alpha_clip:
        r_path = TEX_DIR / f"{tex_key}_rgh.jpg"
        if r_path.exists():
            rtex = nt.nodes.new("ShaderNodeTexImage")
            rtex.image = _load_tex_image(r_path.name, "Non-Color")
            rtex.extension = "REPEAT"
            nt.links.new(mp.outputs["Vector"], rtex.inputs["Vector"])
            nt.links.new(rtex.outputs["Color"], bsdf.inputs["Roughness"])

    if has_normal:
        n_path = TEX_DIR / f"{tex_key}_nrm.jpg"
        if n_path.exists():
            ntex = nt.nodes.new("ShaderNodeTexImage")
            ntex.image = _load_tex_image(n_path.name, "Non-Color")
            ntex.extension = "CLIP" if alpha_clip else "REPEAT"
            nt.links.new(mp.outputs["Vector"], ntex.inputs["Vector"])
            nmap = nt.nodes.new("ShaderNodeNormalMap")
            nmap.space = "TANGENT"
            nmap.inputs["Strength"].default_value = normal_strength
            nt.links.new(ntex.outputs["Color"], nmap.inputs["Color"])
            nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def make_solid_pbr_mat(
    name,
    color,
    roughness=0.55,
    metallic=0.0,
    coat_weight=0.0,
    coat_roughness=0.12,
    alpha=1.0,
    transmission=0.0,
    specular=0.5,
):
    """Create a clean solid-color Principled BSDF material (water, jets, gold, paper)."""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = specular
    if coat_weight > 0.0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat_weight
        bsdf.inputs["Coat Roughness"].default_value = coat_roughness
    if alpha < 1.0 and "Alpha" in bsdf.inputs:
        bsdf.inputs["Alpha"].default_value = alpha
    if transmission > 0.0 and "Transmission Weight" in bsdf.inputs:
        bsdf.inputs["Transmission Weight"].default_value = transmission
    return m


def _guess_uv_scale(mat_name, default_scale=0.30, mat_scales=None):
    if not mat_name:
        return default_scale
    low = mat_name.lower()
    table = mat_scales or DEFAULT_MAT_UV_SCALES
    for k, v in table.items():
        if k in low:
            return v
    return default_scale


def apply_world_box_uvs(objects, default_scale=0.30, mat_scales=None):
    """
    Assign world-space box-projection UVs to every face whose existing UVs are all (0, 0).
    Explicit plaque UVs, Hexi band UVs, and foliage card [0..1] UVs are preserved untouched.
    """
    for obj in objects:
        if obj is None or obj.type != "MESH" or not obj.data.polygons:
            continue
        me = obj.data
        uv_layer = me.uv_layers.get("UVMap") or me.uv_layers.active
        if uv_layer is None:
            uv_layer = me.uv_layers.new(name="UVMap")
        uv_data = uv_layer.data
        mw = obj.matrix_world
        m3 = mw.to_3x3()
        mats = obj.data.materials
        for poly in me.polygons:
            # Preserve any face with non-zero explicit UV coordinates
            has_uv = False
            for li in poly.loop_indices:
                uv = uv_data[li].uv
                if abs(uv.x) > 1e-5 or abs(uv.y) > 1e-5:
                    has_uv = True
                    break
            if has_uv:
                continue
            mat_name = ""
            if 0 <= poly.material_index < len(mats) and mats[poly.material_index]:
                mat_name = mats[poly.material_index].name
            # Never auto-project plaques or foliage cards
            low = mat_name.lower()
            if "plaque" in low or "匾" in low or "bough" in low or "松冠" in low:
                continue
            s = _guess_uv_scale(mat_name, default_scale, mat_scales)
            n = (m3 @ poly.normal)
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for li in poly.loop_indices:
                vi = me.loops[li].vertex_index
                co = mw @ me.vertices[vi].co
                if az >= ax and az >= ay:
                    uv_data[li].uv = (co.x * s, co.y * s)
                elif ay >= ax:
                    uv_data[li].uv = (co.x * s, co.z * s)
                else:
                    uv_data[li].uv = (co.y * s, co.z * s)


def _tag_faces_mi(bm, prev_cnt, mi):
    bm.faces.ensure_lookup_table()
    for f in bm.faces[prev_cnt:]:
        f.material_index = mi


def _add_branch_seg(bm, uv_layer, p0, p1, r0, r1, bark_mi, segs=6):
    v0, v1 = Vector(p0), Vector(p1)
    dv = v1 - v0
    if dv.length < 1e-4:
        return
    prev = len(bm.faces)
    rot = dv.to_track_quat("Z", "Y").to_matrix().to_4x4()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segs,
        radius1=r0,
        radius2=r1,
        depth=dv.length,
        matrix=Matrix.Translation((v0 + v1) * 0.5) @ rot,
    )
    bm.faces.ensure_lookup_table()
    for f in bm.faces[prev:]:
        f.material_index = bark_mi
        f.smooth = True
        for lp in f.loops:
            lp[uv_layer].uv = (0.0, 0.0)


def _add_foliage_card(bm, uv_layer, center, width, height, yaw, pitch, roll, leaf_mi):
    rot = Euler((pitch, roll, yaw), "XYZ").to_matrix()
    hw, hh = width * 0.5, height * 0.5
    c = Vector(center)
    corners = [
        c + rot @ Vector((-hw, 0.0, -hh)),
        c + rot @ Vector((hw, 0.0, -hh)),
        c + rot @ Vector((hw, 0.0, hh)),
        c + rot @ Vector((-hw, 0.0, hh)),
    ]
    verts = [bm.verts.new(p) for p in corners]
    f = bm.faces.new(verts)
    f.material_index = leaf_mi
    f.smooth = True
    for lp, uv in zip(f.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
        lp[uv_layer].uv = uv


def _add_foliage_rosette(bm, uv_layer, cx, cy, cz, rx, ry, rz, leaf_mi, rng, count=10):
    """Layered crossed & tilted RGBA spray cards forming an airy, organic canopy cluster."""
    # Nearly horizontal layered crown sprays (no vertical flat billboard slices)
    n_h = max(3, int(count * 0.6))
    for _ in range(n_h):
        ox = rng.uniform(-rx * 0.58, rx * 0.58)
        oy = rng.uniform(-ry * 0.58, ry * 0.58)
        oz = rng.uniform(-rz * 0.45, rz * 0.65)
        cw = rng.uniform(1.15, 1.72) * (rx + ry) * 0.5
        ch = cw * rng.uniform(0.88, 1.12)
        pitch = math.radians(rng.uniform(62.0, 96.0))
        roll = math.radians(rng.uniform(-22.0, 22.0))
        yaw = rng.uniform(0.0, math.pi * 2.0)
        _add_foliage_card(bm, uv_layer, (cx + ox, cy + oy, cz + oz), cw, ch, yaw, pitch, roll, leaf_mi)
    # Angled side-skirt sprays for full 360-degree silhouette depth
    for k in range(count - n_h):
        ang = (k / max(1, count - n_h)) * math.pi * 2.0 + rng.uniform(-0.35, 0.35)
        rr = rng.uniform(0.28, 0.68)
        ox = math.cos(ang) * rx * rr
        oy = math.sin(ang) * ry * rr
        oz = rng.uniform(-rz * 0.55, rz * 0.35)
        cw = rng.uniform(1.05, 1.55) * (rx + ry) * 0.5
        ch = cw * rng.uniform(0.82, 1.08)
        pitch = math.radians(rng.uniform(28.0, 58.0))
        roll = math.radians(rng.uniform(-18.0, 18.0))
        yaw = ang + math.pi * 0.5 + rng.uniform(-0.4, 0.4)
        _add_foliage_card(bm, uv_layer, (cx + ox, cy + oy, cz + oz), cw, ch, yaw, pitch, roll, leaf_mi)


def add_feathered_tree(bm, uv_layer, bark_mi, leaf_mi, x, y, z0, style="pine", scale=1.0, height=None, rng=None):
    """
    Build a sculpted Qing garden tree with gnarled tapered trunk, secondary branches,
    and layered RGBA cutout foliage cards (zero solid spheres or cones).

    Supported styles: "pine", "willow", "ginkgo", "autumn", "cypress", "xianfa_pine".
    """
    if rng is None:
        rng = random.Random(int(abs(x * 73 + y * 139 + z0 * 17)) + 1744)
    st = (style or "pine").lower()

    if st == "cypress":
        h = (height or 5.0) * scale
        _add_branch_seg(bm, uv_layer, (x, y, z0), (x, y, z0 + h * 0.90), 0.16 * scale, 0.04 * scale, bark_mi, segs=6)
        tiers = 6
        for t in range(tiers):
            u = t / (tiers - 1)
            tz = z0 + h * (0.24 + u * 0.68)
            tr = (1.05 * (1.0 - 0.66 * u) + 0.18) * scale
            n_cards = 5 if t < 4 else 4
            for k in range(n_cards):
                ang = (k / n_cards) * math.pi * 2.0 + t * 0.55
                ox = math.cos(ang) * tr * 0.35
                oy = math.sin(ang) * tr * 0.35
                cw = tr * 1.95
                ch = tr * 2.05
                _add_foliage_card(
                    bm, uv_layer, (x + ox, y + oy, tz), cw, ch,
                    ang + math.pi * 0.5, math.radians(rng.uniform(14.0, 28.0)), math.radians(rng.uniform(-10, 10)),
                    leaf_mi,
                )
        return

    if st == "xianfa_pine":
        # Six-tier umbrella-pruned Baroque Xiyanglou Xianfa pine (线法松)
        h = (height or 11.2) * scale
        _add_branch_seg(bm, uv_layer, (x, y, z0), (x, y, z0 + h * 0.50), 0.32 * scale, 0.22 * scale, bark_mi, segs=8)
        _add_branch_seg(bm, uv_layer, (x, y, z0 + h * 0.50), (x, y, z0 + h * 0.96), 0.22 * scale, 0.06 * scale, bark_mi, segs=7)
        tier_specs = [
            (0.32, 3.15),
            (0.44, 2.75),
            (0.55, 2.30),
            (0.66, 1.85),
            (0.76, 1.40),
            (0.86, 0.96),
            (0.94, 0.62),
        ]
        for idx, (hf, rad) in enumerate(tier_specs):
            tz = z0 + h * hf
            rr = rad * scale
            n_b = 5 if idx < 3 else 4
            for k in range(n_b):
                ang = (k / n_b) * math.pi * 2.0 + idx * 0.6
                end = (x + math.cos(ang) * rr * 0.65, y + math.sin(ang) * rr * 0.65, tz - 0.08 * scale)
                _add_branch_seg(bm, uv_layer, (x, y, tz - 0.22 * scale), end, 0.08 * scale, 0.03 * scale, bark_mi, segs=4)
                cw = rr * 1.18
                _add_foliage_card(
                    bm, uv_layer, (x + math.cos(ang) * rr * 0.50, y + math.sin(ang) * rr * 0.50, tz + 0.05 * scale),
                    cw, cw, ang, math.radians(rng.uniform(76.0, 94.0)), math.radians(rng.uniform(-14.0, 14.0)), leaf_mi,
                )
            _add_foliage_card(
                bm, uv_layer, (x, y, tz + 0.14 * scale), rr * 1.65, rr * 1.65,
                rng.uniform(0, 6.28), math.radians(84.0), 0.0, leaf_mi,
            )
        return

    if st == "willow":
        h = (height or 7.4) * scale
        pts = [(x, y, z0)]
        lean_a = rng.uniform(0.0, math.pi * 2.0)
        for s_i in range(1, 5):
            u = s_i / 4.0
            pts.append((
                x + math.cos(lean_a) * u * 0.72 * scale + rng.uniform(-0.14, 0.14) * scale,
                y + math.sin(lean_a) * u * 0.72 * scale + rng.uniform(-0.14, 0.14) * scale,
                z0 + h * 0.64 * u,
            ))
        for s_i in range(len(pts) - 1):
            r0 = (0.24 - 0.03 * s_i) * scale
            r1 = (0.24 - 0.03 * (s_i + 1)) * scale
            _add_branch_seg(bm, uv_layer, pts[s_i], pts[s_i + 1], r0, r1, bark_mi, segs=7)
        fork = pts[-1]
        # Arching weeping branches + drooping vertical/angled willow frond cards
        n_branches = 6
        for k in range(n_branches):
            ang = (k / n_branches) * math.pi * 2.0 + rng.uniform(-0.28, 0.28)
            reach = rng.uniform(1.65, 2.35) * scale
            tip = (fork[0] + math.cos(ang) * reach, fork[1] + math.sin(ang) * reach, fork[2] + rng.uniform(0.6, 1.25) * scale)
            _add_branch_seg(bm, uv_layer, fork, tip, 0.085 * scale, 0.035 * scale, bark_mi, segs=5)
            # Two drooping curtain cards per branch tip (UV top=1 attaches at branch)
            for j in range(2):
                yaw = ang + (j * 0.55 - 0.275) * math.pi
                cw = rng.uniform(2.3, 3.0) * scale
                ch = rng.uniform(3.2, 4.3) * scale
                cx = tip[0] + math.cos(ang) * rng.uniform(-0.15, 0.25) * scale
                cy = tip[1] + math.sin(ang) * rng.uniform(-0.15, 0.25) * scale
                cz = tip[2] - ch * 0.42
                _add_foliage_card(
                    bm, uv_layer, (cx, cy, cz), cw, ch, yaw,
                    math.radians(rng.uniform(-12.0, 12.0)), math.radians(rng.uniform(-10.0, 10.0)), leaf_mi,
                )
        # Crown dome sprays for soft rounded silhouette from every angle
        for k in range(7):
            ang = (k / 7.0) * math.pi * 2.0 + rng.uniform(-0.22, 0.22)
            _add_foliage_card(
                bm, uv_layer,
                (fork[0] + math.cos(ang) * 0.72 * scale, fork[1] + math.sin(ang) * 0.72 * scale, fork[2] + 1.18 * scale),
                2.9 * scale, 2.7 * scale, ang, math.radians(rng.uniform(52.0, 74.0)), math.radians(rng.uniform(-18, 18)), leaf_mi,
            )
        _add_foliage_card(
            bm, uv_layer,
            (fork[0], fork[1], fork[2] + 1.62 * scale),
            2.6 * scale, 2.5 * scale, rng.uniform(0, 6.28), math.radians(82.0), math.radians(rng.uniform(-10, 10)), leaf_mi,
        )
        return

    if st in ("ginkgo", "autumn"):
        h = (height or 8.2) * scale
        pts = [(x, y, z0)]
        for s_i in range(1, 5):
            u = s_i / 4.0
            pts.append((
                x + rng.uniform(-0.22, 0.22) * scale * u,
                y + rng.uniform(-0.22, 0.22) * scale * u,
                z0 + h * 0.58 * u,
            ))
        for s_i in range(len(pts) - 1):
            _add_branch_seg(bm, uv_layer, pts[s_i], pts[s_i + 1], (0.24 - 0.03 * s_i) * scale, (0.24 - 0.03 * (s_i + 1)) * scale, bark_mi, segs=7)
        fork = pts[-1]
        for k in range(5):
            ang = (k / 5.0) * math.pi * 2.0 + rng.uniform(-0.3, 0.3)
            reach = rng.uniform(1.4, 2.2) * scale
            tip = (fork[0] + math.cos(ang) * reach, fork[1] + math.sin(ang) * reach, fork[2] + rng.uniform(0.9, 1.8) * scale)
            _add_branch_seg(bm, uv_layer, fork, tip, 0.09 * scale, 0.035 * scale, bark_mi, segs=5)
            _add_foliage_rosette(bm, uv_layer, tip[0], tip[1], tip[2] + 0.15 * scale, 1.35 * scale, 1.30 * scale, 0.78 * scale, leaf_mi, rng, count=8)
        _add_foliage_rosette(bm, uv_layer, fork[0], fork[1], fork[2] + 2.15 * scale, 1.75 * scale, 1.65 * scale, 0.85 * scale, leaf_mi, rng, count=10)
        return

    # Default: Sculpted ancient Beijing oil-pine (古油松, matches ZDGM v0.6)
    h = (height or 8.8) * scale
    lean_a = rng.uniform(0.0, math.pi * 2.0)
    pts = [(x, y, z0)]
    for s_i in range(1, 6):
        u = s_i / 5.0
        sw = math.sin(u * math.pi) * 0.42 * scale
        pts.append((
            x + math.cos(lean_a) * sw + rng.uniform(-0.18, 0.18) * scale,
            y + math.sin(lean_a) * sw + rng.uniform(-0.18, 0.18) * scale,
            z0 + h * 0.72 * u,
        ))
    for s_i in range(len(pts) - 1):
        r0 = (0.28 - 0.036 * s_i) * scale
        r1 = (0.28 - 0.036 * (s_i + 1)) * scale
        _add_branch_seg(bm, uv_layer, pts[s_i], pts[s_i + 1], r0, r1, bark_mi, segs=7)
    for k in range(5):
        bp = pts[2 + (k % 3)]
        ang = lean_a + k * 1.26 + rng.uniform(-0.28, 0.28)
        reach = rng.uniform(1.85, 2.85) * scale
        mid = (bp[0] + math.cos(ang) * reach * 0.55, bp[1] + math.sin(ang) * reach * 0.55, bp[2] + rng.uniform(0.28, 0.65) * scale)
        tip = (bp[0] + math.cos(ang) * reach, bp[1] + math.sin(ang) * reach, mid[2] + rng.uniform(0.18, 0.50) * scale)
        _add_branch_seg(bm, uv_layer, bp, mid, 0.10 * scale, 0.065 * scale, bark_mi, segs=5)
        _add_branch_seg(bm, uv_layer, mid, tip, 0.065 * scale, 0.032 * scale, bark_mi, segs=5)
        _add_foliage_rosette(bm, uv_layer, tip[0], tip[1], tip[2] + 0.14 * scale, 1.38 * scale, 1.28 * scale, 0.45 * scale, leaf_mi, rng, count=9)
    top = pts[-1]
    _add_foliage_rosette(bm, uv_layer, top[0], top[1], top[2] + 0.22 * scale, 1.75 * scale, 1.62 * scale, 0.52 * scale, leaf_mi, rng, count=11)


def _should_skip_ao(mat_name, skip_keywords):
    low = (mat_name or "").lower()
    return any(k in low for k in skip_keywords)


def bake_bvh_vertex_ao(objects, ao_dist=2.8, min_ao=0.50, skip_mat_keywords=DEFAULT_SKIP_AO_KEYS):
    """
    Fast deterministic 10-ray cosine-weighted hemisphere BVH ray-cast Vertex AO -> COLOR_0.
    Wires VertexColor MULTIPLY only into textured opaque materials (solid materials untouched).
    """
    scene = bpy.context.scene
    deps = bpy.context.evaluated_depsgraph_get()
    hemi_dirs = [
        Vector((0.0, 0.0, 1.0)),
        Vector((0.55, 0.0, 0.84)).normalized(),
        Vector((-0.55, 0.0, 0.84)).normalized(),
        Vector((0.0, 0.55, 0.84)).normalized(),
        Vector((0.0, -0.55, 0.84)).normalized(),
        Vector((0.58, 0.58, 0.57)).normalized(),
        Vector((-0.58, 0.58, 0.57)).normalized(),
        Vector((0.58, -0.58, 0.57)).normalized(),
        Vector((-0.58, -0.58, 0.57)).normalized(),
        Vector((0.35, -0.78, 0.51)).normalized(),
    ]
    total_v = 0
    ao_sum = 0.0
    ao_min = 1.0

    for o in objects:
        if o is None or o.type != "MESH" or not o.data.vertices:
            continue
        me = o.data
        while len(me.color_attributes) > 0:
            me.color_attributes.remove(me.color_attributes[0])
        ca = me.color_attributes.new(name="Color", type="BYTE_COLOR", domain="POINT")
        me.color_attributes.active = ca
        me.color_attributes.active_color = ca
        me.color_attributes.render_color_index = 0

        mats = me.materials
        skip_verts = set()
        for poly in me.polygons:
            mname = mats[poly.material_index].name if 0 <= poly.material_index < len(mats) and mats[poly.material_index] else ""
            if _should_skip_ao(mname, skip_mat_keywords):
                for vi in poly.vertices:
                    skip_verts.add(vi)

        mw = o.matrix_world
        mn = mw.to_3x3().inverted_safe().transposed()
        for vi, v in enumerate(me.vertices):
            if vi in skip_verts:
                ca.data[vi].color = (1.0, 1.0, 1.0, 1.0)
                continue
            p = mw @ v.co
            n = (mn @ v.normal).normalized()
            if n.length_squared < 0.01:
                n = Vector((0.0, 0.0, 1.0))
            q = Vector((0.0, 0.0, 1.0)).rotation_difference(n)
            origin = p + n * 0.06
            hits = 0
            for hd in hemi_dirs:
                hit, *_ = scene.ray_cast(deps, origin, q @ hd, distance=ao_dist)
                if hit:
                    hits += 1
            occ = 1.0 - (hits / len(hemi_dirs))
            ao_val = min_ao + (1.0 - min_ao) * occ
            ca.data[vi].color = (ao_val, ao_val, ao_val, 1.0)
            total_v += 1
            ao_sum += ao_val
            if ao_val < ao_min:
                ao_min = ao_val

    wired = set()
    for o in objects:
        if o is None or o.type != "MESH":
            continue
        for mat in o.data.materials:
            if mat is None or mat.name in wired or not mat.use_nodes:
                continue
            if _should_skip_ao(mat.name, skip_mat_keywords):
                continue
            nt = mat.node_tree
            if any(n.type == "VERTEX_COLOR" for n in nt.nodes):
                wired.add(mat.name)
                continue
            bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if not bsdf:
                continue
            bc_in = bsdf.inputs["Base Color"]
            if not bc_in.is_linked:
                continue
            wired.add(mat.name)
            vcol = nt.nodes.new("ShaderNodeVertexColor")
            vcol.layer_name = "Color"
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY"
            mix.inputs["Factor"].default_value = 0.84
            src_sock = bc_in.links[0].from_socket
            nt.links.remove(bc_in.links[0])
            nt.links.new(src_sock, mix.inputs[6])
            nt.links.new(vcol.outputs["Color"], mix.inputs[7])
            nt.links.new(mix.outputs[2], bc_in)

    print(f"[AO] Baked {total_v:,} verts | min={ao_min:.3f} avg={ao_sum / max(1, total_v):.3f} | wired={len(wired)} mats", flush=True)


def _patch_glb_alpha_mask(glb_path, alpha_mask_keywords=DEFAULT_ALPHA_MASK_KEYS, alpha_cutoff=0.42):
    raw = Path(glb_path).read_bytes()
    magic, ver, _tot = struct.unpack_from("<III", raw, 0)
    jlen, jtype = struct.unpack_from("<II", raw, 12)
    gltf = json.loads(raw[20 : 20 + jlen].decode("utf-8"))
    patched = []
    for m in gltf.get("materials", []):
        name = m.get("name", "")
        low = name.lower()
        pbr = m.get("pbrMetallicRoughness", {})
        if "baseColorTexture" in pbr and any(k in low for k in alpha_mask_keywords):
            m["alphaMode"] = "MASK"
            m["alphaCutoff"] = alpha_cutoff
            m["doubleSided"] = True
            patched.append(name)
    if patched:
        jb = json.dumps(gltf, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        jb += b" " * ((-len(jb)) % 4)
        tail = raw[20 + jlen :]
        hdr = struct.pack("<IIIII", magic, ver, 20 + len(jb) + len(tail), len(jb), jtype)
        Path(glb_path).write_bytes(hdr + jb + tail)
        print(f"[GLB] Patched alphaMode=MASK ({alpha_cutoff}) doubleSided=true on: {patched}", flush=True)


def export_photoreal_glb(
    glb_path,
    objects=None,
    exclude_names=("Scene_Far_Env", "Hero_Backdrop", "Hero_Distant_Backdrop"),
    alpha_mask_keywords=DEFAULT_ALPHA_MASK_KEYS,
    alpha_cutoff=0.42,
    ao_dist=2.8,
    min_ao=0.50,
    image_quality=82,
    warn_mb=7.0,
    skip_ao=False,
):
    """Apply world-space UVs, bake BVH Vertex AO, export uncompressed Y-up GLB & patch alpha MASK."""
    out_p = Path(glb_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    if objects is None:
        objects = [
            o for o in bpy.context.scene.objects
            if o.type == "MESH" and not o.hide_render and not any(ex in o.name for ex in exclude_names)
        ]

    # Temporarily hide excluded backdrop meshes so AO ray-cast doesn't hit them
    hidden_restore = []
    for o in bpy.data.objects:
        if o.type == "MESH" and o not in objects:
            hidden_restore.append((o, o.hide_viewport, o.hide_render))
            o.hide_viewport = True
            o.hide_render = True

    apply_world_box_uvs(objects)
    if not skip_ao:
        bake_bvh_vertex_ao(objects, ao_dist=ao_dist, min_ao=min_ao)

    bpy.ops.object.select_all(action="DESELECT")
    for o in objects:
        o.select_set(True)

    bpy.ops.export_scene.gltf(
        filepath=str(out_p),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=True,
        export_draco_mesh_compression_enable=False,
        export_materials="EXPORT",
        export_vertex_color="ACTIVE",
        export_all_vertex_colors=False,
        export_attributes=False,
        export_image_format="AUTO",
        export_image_quality=image_quality,
        export_cameras=False,
        export_lights=False,
    )

    for o, hv, hr in hidden_restore:
        o.hide_viewport = hv
        o.hide_render = hr

    _patch_glb_alpha_mask(out_p, alpha_mask_keywords=alpha_mask_keywords, alpha_cutoff=alpha_cutoff)

    size_mb = out_p.stat().st_size / (1024 * 1024)
    tris = sum(sum(max(1, len(p.vertices) - 2) for p in o.data.polygons) for o in objects)
    print(f"[EXPORT] {out_p.name}: {size_mb:.2f} MB ({tris:,} tris)", flush=True)
    if size_mb > warn_mb:
        print(f"[WARN] {out_p.name} exceeds {warn_mb:.1f} MB budget ({size_mb:.2f} MB)", flush=True)
    return size_mb
