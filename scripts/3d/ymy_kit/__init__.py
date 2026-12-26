"""
Reusable Blender toolkit for the Yuanmingyuan Digital Restoration Project.
Provides standard Qing-imperial PBR materials, procedural bmesh architecture
builders, golden-hour Cycles + #F2EFE9 studio world presets, and GLB export.
"""

from .architecture import MeshGroup
from .export_render import (
    add_camera,
    convert_png_to_webp,
    export_glb,
    render_standard_views,
    setup_cycles,
    setup_hero_world,
    setup_studio_world,
)
from .materials import (
    build_standard_palette,
    clear_scene,
    generate_plaque_texture,
    make_image_mat,
    make_pbr_mat,
)
from .photoreal import (
    add_feathered_tree,
    apply_world_box_uvs,
    bake_bvh_vertex_ao,
    export_photoreal_glb,
    make_solid_pbr_mat,
    make_textured_pbr_mat,
)

__all__ = [
    "MeshGroup",
    "add_camera",
    "add_feathered_tree",
    "apply_world_box_uvs",
    "bake_bvh_vertex_ao",
    "build_standard_palette",
    "clear_scene",
    "convert_png_to_webp",
    "export_glb",
    "export_photoreal_glb",
    "generate_plaque_texture",
    "make_image_mat",
    "make_pbr_mat",
    "make_solid_pbr_mat",
    "make_textured_pbr_mat",
    "render_standard_views",
    "setup_cycles",
    "setup_hero_world",
    "setup_studio_world",
]
