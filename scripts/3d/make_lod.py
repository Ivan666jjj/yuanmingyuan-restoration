"""Batch-decimate the 77 scene GLBs into sandbox LOD models (normalized unit size, no textures)."""
import sys, time, json
from pathlib import Path
import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
# 用法：Blender --background --python scripts/3d/make_lod.py [-- <scene-id> ...]
SRC = ROOT / 'public/models'
DST = ROOT / 'public' / 'models-lod'
DST.mkdir(parents=True, exist_ok=True)
TARGET_TRIS = 2600
ids = sorted(p.stem for p in SRC.glob('*.glb'))
only = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
if only:
    ids = only
print('LOD batch:', len(ids), flush=True)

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
    me = obj.data
    for uv in list(me.uv_layers):
        me.uv_layers.remove(uv)
    for ca in list(me.color_attributes):
        me.color_attributes.remove(ca)
    tris = sum(max(1, len(p.vertices) - 2) for p in me.polygons)

    # normalise: centre on xy bbox centre, base at z=0, max horizontal dim = 1.0
    xs = [v.co.x for v in me.vertices]
    ys = [v.co.y for v in me.vertices]
    zs = [v.co.z for v in me.vertices]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    minz = min(zs)
    span = max(max(xs) - min(xs), max(ys) - min(ys), 1e-3)
    s = 1.0 / span
    for v in me.vertices:
        v.co = Vector(((v.co.x - cx) * s, (v.co.y - cy) * s, (v.co.z - minz) * s))
    me.update()

    out = DST / f'{sid}.glb'
    bpy.ops.export_scene.gltf(
        filepath=str(out), export_format='GLB', export_apply=True,
        export_image_format='NONE', export_materials='EXPORT',
        export_normals=False, export_texcoords=False,
        export_yup=True, use_selection=True,
    )
    kb = out.stat().st_size / 1024
    report[sid] = {'tris': tris, 'tris0': tris0, 'kb': round(kb, 1)}
    print(f'[{i+1}/{len(ids)}] {sid} tris {tris0}->{tris} {kb:.0f}KB {time.time()-t0:.1f}s', flush=True)

(ROOT / 'scripts' / '3d' / 'lod_report.json').write_text(json.dumps(report, ensure_ascii=False))
print('DONE', len(report), f'{time.time()-t_all:.0f}s', flush=True)
