"""Batch-decimate the 77 scene GLBs into sandbox LOD models (normalized unit size, no textures)."""
import sys, time, json, math
from pathlib import Path
import bpy, bmesh
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
# 用法：Blender --background --python scripts/3d/make_lod.py [-- <scene-id> ...]
SRC = ROOT / 'public/models'
DST = ROOT / 'public' / 'models-lod'
DST.mkdir(parents=True, exist_ok=True)
TARGET_TRIS = 3200
ids = sorted(p.stem for p in SRC.glob('*.glb'))
only = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
if only:
    ids = only
print('LOD batch:', len(ids), flush=True)

EN_COLORS = {
    'Marble_White': (0.78, 0.76, 0.70), 'Marble_Aged': (0.66, 0.62, 0.55), 'Marble_Carved': (0.72, 0.69, 0.62),
    'Paving_Courtyard_Brick': (0.34, 0.32, 0.29), 'Paving_Dark_Border': (0.16, 0.15, 0.14),
    'Paving_Light_Stone': (0.55, 0.52, 0.46), 'Paving_Qing_Brick': (0.25, 0.27, 0.26),
    'Paving_Imperial_Path': (0.42, 0.39, 0.33), 'Wall_Palace_Red': (0.36, 0.07, 0.05),
    'Grass_Ground': (0.12, 0.18, 0.07), 'Grass_Early_Summer': (0.16, 0.24, 0.08), 'Grass_Midsummer': (0.10, 0.20, 0.06),
    'Grass_Midspring': (0.17, 0.26, 0.09), 'Grass_Hill_Slope': (0.14, 0.20, 0.08),
    'Roof_Gray_Tile': (0.16, 0.18, 0.21), 'Roof_Gray_Cylindrical_Tile': (0.15, 0.17, 0.20),
    'Pine_Canopy': (0.05, 0.12, 0.05), 'Pine_Canopy_Dark': (0.03, 0.08, 0.04),
    'Willow_Foliage': (0.16, 0.24, 0.08), 'Willow_Canopy_Summer': (0.14, 0.24, 0.07),
    'Ginkgo_Autumn': (0.55, 0.42, 0.06), 'Summer_Tree_Fresh': (0.10, 0.22, 0.06),
    'Spring_Crabapple_Pink': (0.72, 0.42, 0.45), 'Spring_Magnolia_White': (0.86, 0.82, 0.78),
    'Spring_Willow_Green': (0.20, 0.30, 0.10), 'Rock_Taihu': (0.28, 0.27, 0.26),
    'Stone_Revetment': (0.42, 0.40, 0.36), 'Bluestone_Revetment': (0.24, 0.27, 0.28),
    'Brick_Warm_Stucco': (0.55, 0.33, 0.24), 'Brick_Gray': (0.30, 0.29, 0.28),
    'Wall_Plaster_Warm': (0.66, 0.58, 0.47), 'Wall_Jiangnan_Plaster': (0.74, 0.72, 0.66),
    'Clipped_Cypress_Hedge': (0.07, 0.14, 0.06), 'Lotus_Leaf_Pad': (0.10, 0.22, 0.08),
    'Timber_Door_Dark': (0.14, 0.04, 0.03), 'Mural_Euro_Cream': (0.66, 0.60, 0.48),
    'Mural_Euro_Roof_Red': (0.40, 0.12, 0.08), 'Mural_Euro_Ochre': (0.55, 0.38, 0.20),
    'Mural_Vista_Sky': (0.55, 0.62, 0.72), 'Mural_Vista_Hill': (0.25, 0.32, 0.30),
    'Ramp_Compacted_Stone': (0.48, 0.44, 0.37), 'Pine_Canopy_Dark': (0.03, 0.08, 0.04),
    'pbr_paving': (0.35, 0.33, 0.30), 'pbr_plaster': (0.60, 0.45, 0.36), 'pbr_marble_white': (0.76, 0.74, 0.68),
    'pbr_marble': (0.76, 0.74, 0.68), 'pbr_carve': (0.70, 0.68, 0.62), 'pbr_lattice': (0.20, 0.05, 0.04),
    'pbr_fanlight': (0.56, 0.48, 0.34), 'pbr_roof_green': (0.08, 0.24, 0.14), 'pbr_roof_red': (0.36, 0.10, 0.07),
    'pbr_roof_yellow': (0.62, 0.45, 0.08), 'pbr_bronze_dark': (0.12, 0.10, 0.07), 'pbr_wood': (0.24, 0.10, 0.07),
}

CN_RULES = [
    ('匾', (0.05, 0.08, 0.20)),
    ('黑琉璃', (0.04, 0.05, 0.06)),
    ('翠绿', (0.06, 0.26, 0.12)), ('翡翠', (0.06, 0.26, 0.12)),
    ('琉璃', (0.60, 0.44, 0.08)),
    ('瓦', (0.16, 0.18, 0.21)), ('屋面', (0.16, 0.18, 0.21)),
    ('汉白玉', (0.76, 0.72, 0.65)), ('白石', (0.76, 0.72, 0.65)),
    ('青砖', (0.24, 0.25, 0.24)), ('墁地', (0.24, 0.25, 0.24)),
    ('磨砖', (0.44, 0.44, 0.42)), ('灰墙', (0.44, 0.44, 0.42)), ('砖墙', (0.36, 0.34, 0.31)), ('山墙', (0.46, 0.45, 0.42)),
    ('深枣红', (0.14, 0.02, 0.02)),
    ('朱红', (0.30, 0.06, 0.04)), ('红漆', (0.30, 0.06, 0.04)), ('隔扇', (0.24, 0.05, 0.04)),
    ('木', (0.20, 0.08, 0.05)),
    ('贴金', (0.55, 0.38, 0.10)), ('金', (0.55, 0.38, 0.10)),
    ('糊窗', (0.62, 0.56, 0.44)), ('素纸', (0.62, 0.56, 0.44)),
    ('彩', (0.07, 0.22, 0.20)), ('斗栱', (0.07, 0.22, 0.20)), ('椽', (0.10, 0.24, 0.20)),
    ('水', (0.06, 0.20, 0.20)),
    ('稻', (0.35, 0.40, 0.15)), ('草', (0.12, 0.20, 0.07)),
    ('松', (0.05, 0.12, 0.05)), ('柳', (0.16, 0.24, 0.08)),
]


def avg_image_color(img):
    try:
        px = img.pixels[:]
        n = len(px) // 4
        if n <= 0:
            return None
        step = max(1, n // 3000)
        r = g = b = 0.0
        cnt = 0
        for i in range(0, n, step):
            r += px[i * 4]; g += px[i * 4 + 1]; b += px[i * 4 + 2]; cnt += 1
        if cnt == 0:
            return None
        return (r / cnt, g / cnt, b / cnt)
    except Exception:
        return None


def flatten_material_colors():
    """把程序化节点材质/贴图材质的基色压成常量 baseColorFactor，否则导出 GLB 后变白模。"""
    for mat in bpy.data.materials:
        if not mat.use_nodes or mat.node_tree is None:
            continue
        nt = mat.node_tree
        bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if not bsdf:
            continue
        inp = bsdf.inputs.get('Base Color')
        if inp is None:
            continue
        col = None
        if inp.is_linked:
            src = inp.links[0].from_node
            if src.type == 'TEX_IMAGE' and src.image:
                col = avg_image_color(src.image)
            elif src.type == 'MIX' and getattr(src, 'data_type', '') == 'RGBA':
                col = tuple(src.inputs[6].default_value[:3])
            elif src.type == 'RGB':
                col = tuple(src.outputs[0].default_value[:3])
            for l in list(inp.links):
                nt.links.remove(l)
        if col is None:
            col = tuple(inp.default_value[:3])
        # 近白 / 0.8 默认灰才算「缺色」，按名字补
        mx, mn = max(col), min(col)
        if mn > 0.72 and (mx - mn) < 0.08:
            name = mat.name
            base_name = name.split('.')[0]
            override = EN_COLORS.get(name) or EN_COLORS.get(base_name)
            if override is None:
                for kw, c in CN_RULES:
                    if kw in name:
                        override = c
                        break
            if override is not None:
                col = override
        inp.default_value = (col[0], col[1], col[2], 1.0)


report_path = ROOT / 'scripts' / '3d' / 'lod_report.json'
report = {}
if only and report_path.exists():
    try:
        report = json.loads(report_path.read_text())
    except Exception:
        report = {}
t_all = time.time()
for i, sid in enumerate(ids):
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    try:
        bpy.ops.import_scene.gltf(filepath=str(SRC / f'{sid}.glb'))
    except Exception as e:
        print('IMPORT FAIL', sid, e, flush=True)
        continue
    try:
        flatten_material_colors()
    except Exception as e:
        print('COLOR FLATTEN FAIL', sid, e, flush=True)
    # drop far-environment ground disc (ours names Scene_Far_Env)
    for ob in list(bpy.data.objects):
        if 'Far_Env' in ob.name:
            bpy.data.objects.remove(ob, do_unlink=True)
    meshes = [o for o in bpy.data.objects if o.type == 'MESH']
    if not meshes:
        print('NO MESH', sid, flush=True)
        continue
    bpy.ops.object.select_all(action='DESELECT')
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    me = obj.data
    tris0 = sum(max(1, len(p.vertices) - 2) for p in me.polygons)
    for _ in range(3):
        cur = sum(max(1, len(p.vertices) - 2) for p in obj.data.polygons)
        if cur <= TARGET_TRIS * 1.1:
            break
        mod = obj.modifiers.new('dec', 'DECIMATE')
        mod.ratio = TARGET_TRIS / cur
        bpy.ops.object.modifier_apply(modifier=mod.name)
    cur = sum(max(1, len(p.vertices) - 2) for p in obj.data.polygons)
    if cur > TARGET_TRIS * 1.5:
        xs = [v.co.x for v in obj.data.vertices]
        ys = [v.co.y for v in obj.data.vertices]
        span_xy = max(max(xs) - min(xs), max(ys) - min(ys), 1e-6)
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=span_xy * 0.002)
        bm.to_mesh(obj.data)
        bm.free()
        obj.data.update()
        for _ in range(3):
            cur = sum(max(1, len(p.vertices) - 2) for p in obj.data.polygons)
            if cur <= TARGET_TRIS * 1.1:
                break
            mod = obj.modifiers.new('dec', 'DECIMATE')
            mod.ratio = TARGET_TRIS / cur
            bpy.ops.object.modifier_apply(modifier=mod.name)
    me = obj.data
    for uv in list(me.uv_layers):
        me.uv_layers.remove(uv)
    for ca in list(me.color_attributes):
        me.color_attributes.remove(ca)
    tris = sum(max(1, len(p.vertices) - 2) for p in me.polygons)

    # 平滑法线：减面后按 40° 角平滑（大于 40° 的折线保留硬边），否则沙盘里只能逐面计算硬边法线
    try:
        bpy.ops.object.select_all(action='DESELECT')
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        if me.has_custom_normals:
            bpy.ops.mesh.customdata_custom_splitnormals_clear()
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(40))
    except Exception as e:
        print('SMOOTH FAIL', sid, e, flush=True)

    # normalise: 用「结构带」xy 包围盒（高于最低点 12% 总高的顶点，2%–98% 分位去飞点），
    # 不用整景包围盒（含地面/水面/散树）——否则建筑被缩成贴地薄片
    zs = [v.co.z for v in me.vertices]
    minz, maxz = min(zs), max(zs)
    hgt = max(maxz - minz, 1e-6)
    band = [v.co for v in me.vertices if (v.co.z - minz) > 0.12 * hgt]
    if len(band) < 12:
        band = [v.co for v in me.vertices]
    bx = sorted(c.x for c in band)
    by = sorted(c.y for c in band)
    lo = int(len(bx) * 0.02)
    hi = max(lo + 1, int(len(bx) * 0.98) - 1)
    x0, x1 = bx[lo], bx[hi]
    y0, y1 = by[min(lo, len(by) - 1)], by[min(hi, len(by) - 1)]
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    span = max(x1 - x0, y1 - y0, 1e-6)
    s = 1.0 / span
    for v in me.vertices:
        v.co = Vector(((v.co.x - cx) * s, (v.co.y - cy) * s, (v.co.z - minz) * s))
    me.update()
    norm_h = hgt * s

    out = DST / f'{sid}.glb'
    bpy.ops.export_scene.gltf(
        filepath=str(out), export_format='GLB', export_apply=True,
        export_image_format='NONE', export_materials='EXPORT',
        export_normals=True, export_texcoords=False,
        export_yup=True, use_selection=True,
    )
    kb = out.stat().st_size / 1024
    report[sid] = {'tris': tris, 'tris0': tris0, 'kb': round(kb, 1), 'h': round(norm_h, 3)}
    print(f'[{i+1}/{len(ids)}] {sid} tris {tris0}->{tris} {kb:.0f}KB h={norm_h:.3f} {time.time()-t0:.1f}s', flush=True)

report_path.write_text(json.dumps(report, ensure_ascii=False))
print('DONE', len(report), f'{time.time()-t_all:.0f}s', flush=True)
