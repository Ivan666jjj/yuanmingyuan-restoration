"""
Standardized Cycles lighting/world setup, studio #F2EFE9 three-view cameras,
WebP conversion helpers, and uncompressed Y-up GLB export.
"""

import math
import os
import subprocess
from pathlib import Path

import bpy
from mathutils import Vector


def setup_cycles(samples=36):
    """Configure Blender Cycles GPU (with automatic CPU fallback) and AgX tone mapping."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons.get("cycles")
    gpu_ready = False
    if prefs:
        cprefs = prefs.preferences
        for dev_type in ("OPTIX", "CUDA", "HIP", "METAL"):
            try:
                cprefs.compute_device_type = dev_type
                cprefs.get_devices()
                if any(d.type == dev_type for d in cprefs.devices):
                    for d in cprefs.devices:
                        d.use = d.type == dev_type
                    gpu_ready = True
                    break
            except Exception:
                continue
    scene.cycles.device = "GPU" if gpu_ready else "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = 0.0


def setup_hero_world(sun_elevation_deg=20.0, sun_rotation_deg=142.0):
    """Configure warm golden-hour multiple-scattering sky matching Yuanmingyuan hero renders."""
    world = bpy.data.worlds.new("Hero_Golden_Sky")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    sky = nt.nodes.new("ShaderNodeTexSky")
    # Blender 5.x uses MULTIPLE_SCATTERING; Blender 4.5 LTS falls back to NISHITA.
    modern_sky = True
    try:
        sky.sky_type = "MULTIPLE_SCATTERING"
    except TypeError:
        modern_sky = False
        # Blender 4.5 LTS: use a clean blue sky + warm sun instead of Nishita defaults.
        bg.inputs["Color"].default_value = (0.58, 0.74, 0.93, 1.0)
        bg.inputs["Strength"].default_value = 1.05
        nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
        sun_data = bpy.data.lights.new("Hero_Sun", type="SUN")
        sun_data.energy = 3.4
        sun_data.angle = math.radians(2.2)
        sun_data.color = (1.0, 0.90, 0.76)
        sun_obj = bpy.data.objects.new("Hero_Sun", sun_data)
        bpy.context.collection.objects.link(sun_obj)
        sun_obj.rotation_euler = (
            math.radians(90.0 - sun_elevation_deg),
            math.radians(18.0),
            math.radians(-sun_rotation_deg + 180.0),
        )
        return
    for attr, value in (
        ("sun_disc", True),
        ("sun_elevation", math.radians(sun_elevation_deg)),
        ("sun_rotation", math.radians(sun_rotation_deg)),
        ("air_density", 1.2),
        ("aerosol_density", 1.15),
        ("dust_density", 1.15),
        ("ozone_density", 1.3),
    ):
        if hasattr(sky, attr):
            try:
                setattr(sky, attr, value)
            except Exception:
                pass
    bg.inputs["Strength"].default_value = 0.22 if modern_sky else 0.62
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def setup_studio_world():
    """Configure crisp studio lighting on warm #F2EFE9 backdrop for ortho/oblique views."""
    world = bpy.data.worlds.new("Studio_WarmIvory")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.95, 0.94, 0.92, 1.0)
    bg.inputs["Strength"].default_value = 0.55
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    sun_data = bpy.data.lights.new("Studio_Sun", type="SUN")
    sun_data.energy = 3.2
    sun_data.angle = math.radians(2.5)
    sun_data.color = (1.0, 0.96, 0.90)
    sun_obj = bpy.data.objects.new("Studio_Sun", sun_data)
    bpy.context.collection.objects.link(sun_obj)
    sun_obj.rotation_euler = (math.radians(46.0), math.radians(14.0), math.radians(-38.0))
    return sun_obj


def add_camera(name, loc, target, lens=35.0, ortho_scale=None):
    """Create and aim a perspective or orthographic camera."""
    cam_data = bpy.data.cameras.new(name)
    if ortho_scale is not None:
        cam_data.type = "ORTHO"
        cam_data.ortho_scale = ortho_scale
    else:
        cam_data.type = "PERSP"
        cam_data.lens = lens
    cam_data.clip_start = 0.2
    cam_data.clip_end = 1600.0
    cam_obj = bpy.data.objects.new(name, cam_data)
    bpy.context.collection.objects.link(cam_obj)
    cam_obj.location = Vector(loc)
    direction = Vector(target) - Vector(loc)
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return cam_obj


def convert_png_to_webp(png_path, webp_path, quality=88, bg_rgb=None):
    """Convert rendered PNG to WebP using Pillow, optionally compositing over a flat RGB matte."""
    if bg_rgb is None:
        code = (
            "from PIL import Image; "
            f"im = Image.open({str(png_path)!r}).convert('RGB'); "
            f"im.save({str(webp_path)!r}, 'WEBP', quality={quality}, method=6)"
        )
    else:
        r, g, b = bg_rgb
        code = (
            "from PIL import Image; "
            f"fg = Image.open({str(png_path)!r}).convert('RGBA'); "
            f"bg = Image.new('RGBA', fg.size, ({r}, {g}, {b}, 255)); "
            "out = Image.alpha_composite(bg, fg).convert('RGB'); "
            f"out.save({str(webp_path)!r}, 'WEBP', quality={quality}, method=6)"
        )
    subprocess.run(["python3", "-c", code], check=True)
    os.remove(png_path)


def export_glb(glb_path, warn_mb=7.0):
    """Export core glTF 2.0 Y-up uncompressed GLB and report size / triangle count.

    Only render-visible meshes are exported: backdrops hidden with `hide_render`
    (such as hero-only far terrain) must stay out of the GLB, otherwise they
    blow up the bounding box and the web viewer frames an empty grey ground.
    """
    out_p = Path(glb_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    exportable = [o for o in bpy.context.scene.objects if o.type == "MESH" and not o.hide_render]
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in exportable:
        o.select_set(True)
    if exportable:
        bpy.context.view_layer.objects.active = exportable[0]
    bpy.ops.export_scene.gltf(
        filepath=str(out_p),
        export_format="GLB",
        export_yup=True,
        export_apply=True,
        use_selection=True,
        export_draco_mesh_compression_enable=False,
        export_materials="EXPORT",
        export_cameras=False,
        export_lights=False,
    )
    size_mb = out_p.stat().st_size / (1024 * 1024)
    tris = sum(len(o.data.polygons) * 2 for o in exportable)
    print(f"[EXPORT] {out_p.name}: {size_mb:.2f} MB (~{tris} tris)")
    if size_mb > warn_mb:
        print(f"[WARN] {out_p.name} exceeds {warn_mb:.1f} MB recommended budget ({size_mb:.2f} MB)")
    return size_mb


def render_standard_views(
    renders_dir,
    scene_slug,
    hero_cam,
    front_cam,
    side_cam,
    oblique_cam,
    hero_samples=42,
    studio_samples=32,
    studio_hide=None,
):
    """Render hero (2940x1912) plus front/side/oblique #F2EFE9 studio views (1920x1200).

    Objects in `studio_hide` (e.g. hero-only distant hills) are hidden for the three
    studio views so the ortho views keep a clean paper-colour backdrop.
    """
    rdir = Path(renders_dir)
    rdir.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene

    setup_cycles(samples=hero_samples)
    setup_hero_world()
    scene.render.film_transparent = False
    scene.render.image_settings.color_mode = "RGB"
    scene.render.resolution_x = 2940
    scene.render.resolution_y = 1912
    scene.render.resolution_percentage = 100
    scene.camera = hero_cam
    tmp_hero = rdir / f"_tmp_{scene_slug}_hero.png"
    scene.render.filepath = str(tmp_hero)
    bpy.ops.render.render(write_still=True)
    convert_png_to_webp(tmp_hero, rdir / f"{scene_slug}-hero.webp", quality=90)

    for o in (studio_hide or []):
        o.hide_render = True
    setup_cycles(samples=studio_samples)
    setup_studio_world()
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1200

    for suffix, cam in [("front", front_cam), ("side", side_cam), ("oblique", oblique_cam)]:
        scene.camera = cam
        tmp_p = rdir / f"_tmp_{scene_slug}_{suffix}.png"
        scene.render.filepath = str(tmp_p)
        bpy.ops.render.render(write_still=True)
        convert_png_to_webp(tmp_p, rdir / f"{scene_slug}-{suffix}.webp", quality=88, bg_rgb=(242, 239, 233))
