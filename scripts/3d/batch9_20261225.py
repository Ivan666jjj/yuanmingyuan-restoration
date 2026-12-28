import bpy, bmesh, math, random, os, sys
from pathlib import Path
from mathutils import Vector
REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'scripts' / '3d'))
from ymy_kit import (MeshGroup, add_camera, build_standard_palette, clear_scene, export_glb, render_standard_views)

argv = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
SID = argv[0] if argv else 'xinjingxuan'
OUT = Path(argv[1]) if len(argv)>1 else REPO

def hall(g, cx, cy, z0, bays=5, bay_w=3.6, depth=8.5, col_h=3.5, rot=0.0, tile='roof_gray', trim='glaze_green', rolled=False):
    g.add_courtyard_hall(cx, cy, z0=z0, bays=bays, bay_w=bay_w, depth=depth, col_h=col_h, tile_mk=tile, trim_mk=trim, rolled=rolled, rot_z=rot)

def open_hall(g, cx, cy, z0, bays=3, bay_w=3.2, depth=5.2, col_h=3.2, rot=0.0, tile='roof_gray', trim='glaze_green', rolled=True):
    span = bays * bay_w
    top = g.add_xumizuo_platform(cx, cy, z0, span+2.4, depth+2.2, h=0.55, balustrades=False)
    g.add_column_grid(cx, cy, top, span, depth, bays, col_h=col_h, col_r=0.15, rot_z=rot)
    g.add_eave_bracket_band(cx, cy, top+col_h, span, depth, bays, rot_z=rot)
    g.add_qing_roof(cx, cy, top+col_h, span, depth, ridge_h=depth*0.34, tile_mk=tile, trim_mk=trim, rolled=rolled, rot_z=rot)
    return top

def pav_sq(g, cx, cy, z0, size=4.2, col_h=3.0, rot=0.0, double=False):
    g.add_xumizuo_platform(cx, cy, z0, size+1.6, size+1.6, h=0.5, balustrades=False)
    z = z0 + 0.5
    g.add_column_grid(cx, cy, z, size, size, 1, col_h=col_h, col_r=0.14, rot_z=rot)
    g.add_eave_bracket_band(cx, cy, z+col_h, size, size, 1, rot_z=rot)
    g.add_pyramid_roof(cx, cy, z+col_h, size, ridge_h=size*0.62, tile_mk='roof_gray', trim_mk='glaze_green', rot_z=rot)
    if double:
        u = size*0.68
        g.add_column_grid(cx, cy, z+col_h+0.5, u, u, 1, col_h=col_h*0.6, col_r=0.12, rot_z=rot)
        g.add_pyramid_roof(cx, cy, z+col_h+0.5+col_h*0.6, u, ridge_h=size*0.46, tile_mk='roof_gray', trim_mk='glaze_green', rot_z=rot)

def pav_hex(g, cx, cy, z0, radius=2.6, col_h=3.0):
    g.add_cylinder((cx, cy, z0+0.28), radius+0.9, 0.56, 'marble_white', segments=6)
    pz = z0 + 0.56
    for k in range(6):
        a = k*math.pi/3.0
        g.add_cylinder((cx+math.cos(a)*radius, cy+math.sin(a)*radius, pz+col_h*0.5), 0.12, col_h, 'timber_red', segments=8)
    g.add_cylinder((cx, cy, pz+col_h-0.10), radius+0.35, 0.26, 'eave_painted', segments=6)
    g.add_cone((cx, cy, pz+col_h+1.15), radius+1.05, 0.12, 2.35, 'roof_gray', segments=6)
    g.add_sphere((cx, cy, pz+col_h+2.45), 0.18, (1.0,1.0,1.2), 'bronze_gold', seg=8, ring=6)

def plaque(g, x, y, z, w=2.5, h=0.68, rot=0.0):
    g.add_box((x, y, z), (w+0.14, 0.10, h+0.12), 'bronze_gold', rot_z=rot)
    g.add_box((x, y-0.07, z), (w, 0.06, h), 'timber_lattice', rot_z=rot)

def land(g, cx, cy, w, d, top=0.40, mat='grass'):
    g.add_box((cx, cy, top-0.36), (w, d, 0.72), mat)
def water(g, cx, cy, w, d, z=-0.30):
    g.add_box((cx, cy, z), (w, d, 0.44), 'water_lake')
def bank(g, cx, cy, w, d, top=0.46):
    g.add_box((cx, cy, top-0.38), (w, d, 0.76), 'stone_bank')

def tree_line(g, pts, style='willow', seed=11):
    g.add_tree_cluster(pts, style=style, seed=seed)

def build(sid, mats):
    env = MeshGroup('Terrain_Water', mats)
    arch = MeshGroup('Architecture', mats)
    nat = MeshGroup('Landscape', mats)
    if sid == 'xinjingxuan':
        water(env, 0, 0, 160, 110)
        land(env, 0, 5, 62, 62, 0.40); bank(env, 0, -25, 62.6, 1.0); bank(env, 0, 35, 62.6, 1.0); bank(env, -31, 5, 1.0, 62); bank(env, 31, 5, 1.0, 62)
        land(env, 58, -20, 22, 18, 0.40)
        hall(arch, 6, 12, 0.40, bays=3, bay_w=3.5, depth=7.2, col_h=3.35, rot=0)
        plaque(arch, 6, 7.8, 0.40+1.05+2.75, 2.2, 0.62)
        arch.add_corridor((-4, 8), (-14, 8), z0=0.40); arch.add_corridor((16, 8), (24, 8), z0=0.40)
        hall(arch, -24, -4, 0.40, bays=3, bay_w=3.2, depth=6.2, col_h=3.2, rot=math.pi/2)
        pav_sq(arch, 22, -16, 0.40, 3.8, 2.9)
        hall(arch, 46, -18, 0.40, bays=3, bay_w=3.0, depth=5.4, col_h=3.0, rot=0)
        hall(arch, 58, -4, 0.40, bays=3, bay_w=3.0, depth=5.4, col_h=3.0, rot=math.pi/2)
        arch.add_box((72, 14, 0.55), (5.0, 1.0, 1.1), 'stone_bank')
        plaque(arch, 46, -14.6, 1.45+2.6, 1.9, 0.55)
        rng = random.Random(1809)
        for rx, ry, rs in [(-8, 30, 4), (-18, 18, 3), (22, 26, 3.5), (-20, -15, 3), (26, 12, 2.8), (-40, 22, 4)]:
            nat.add_sphere((rx, ry, 0.40+0.55*rs), rs*1.25, (1.2, 1.0, 0.75), 'rock_taihu', seg=8, ring=6)
        tree_line(nat, [(-24, 20, .4), (-8, 26, .4), (18, 28, .4), (26, 16, .4), (-28, -10, .4), (28, -8, .4), (12, -20, .4), (-14, 14, .4), (16, 18, .4)], 'willow', 1809)
        tree_line(nat, [(-12, 22, .4), (10, 24, .4), (24, 20, .4), (-26, 4, .4), (-2, 28, .4), (28, 24, .4), (0, -12, .4)], 'pine', 1810)
        hero=((-72, -78, 46), (2, 0, 3.2)); size=170
    elif sid == 'tianxinshuimian':
        water(env, 0, 0, 170, 130)
        land(env, 0, 6, 46, 50, 0.40); bank(env, 0, -19, 46.6, 1.0); bank(env, 0, 31, 46.6, 1.0); bank(env, -23, 6, 1.0, 50); bank(env, 23, 6, 1.0, 50)
        hall(arch, 0, 10, 0.40, bays=5, bay_w=3.2, depth=7.4, col_h=3.35, rot=math.pi/2)
        hall(arch, 0, 4.5, 0.40, bays=3, bay_w=3.2, depth=4.0, col_h=3.0, rot=math.pi/2, rolled=True)
        hall(arch, 0, 15.5, 0.40, bays=3, bay_w=3.2, depth=4.0, col_h=3.0, rot=math.pi/2, rolled=True)
        pav_sq(arch, 0, -12, 0.40, 4.6, 3.0)
        plaque(arch, -4.2, 10, 1.45+2.75, 2.4, 0.66, rot=math.pi/2)
        for i in range(18):
            nat.add_cylinder((-18+random.random()*36, -16+random.random()*10, 0.02), 0.4, 0.04, 'willow_leaf', segments=8)
        tree_line(nat, [(-18, 18, .4), (18, 18, .4), (-20, 0, .4), (20, -4, .4), (-10, 26, .4), (10, 26, .4)], 'willow', 1811)
        tree_line(nat, [(-18, 10, .4), (16, 10, .4)], 'pine', 1812)
        for rx, ry, rs in [(-20, 22, 3), (18, 24, 3.2), (22, -10, 2.4)]:
            nat.add_sphere((rx, ry, 0.40+0.5*rs), rs*1.2, (1.2,1,0.8), 'rock_taihu', seg=8, ring=6)
        hero=((-68, -74, 40), (0, 2, 3)); size=150
    elif sid == 'weizaotang':
        water(env, -20, -10, 46, 70)
        land(env, 22, 8, 90, 86, 0.40)
        hall(arch, 24, 8, 0.40, bays=3, bay_w=3.6, depth=7.0, col_h=3.35, rot=0)
        plaque(arch, 24, 4.2, 1.45+2.75, 2.2, 0.62)
        arch.add_corridor((12, 4), (12, 20), z0=0.40); arch.add_corridor((36, 4), (36, 20), z0=0.40)
        pav_sq(arch, 8, 24, 0.40, 3.6, 2.8)
        pav_sq(arch, 52, -10, 0.40, 3.8, 2.9, double=True)
        arch.add_marble_bridge(-4, -12, z_water=-0.05, span=10.0, width=3.0, arch_rise=1.2, rot_z=math.pi/2)
        hall(arch, 54, 28, 0.40, bays=3, bay_w=3.4, depth=6.0, col_h=3.2, rot=0)
        arch.add_box((14, 32, 1.7), (44, 0.6, 2.6), 'wall_white'); arch.add_box((14, 32, 3.15), (44.6, 0.9, 0.24), 'roof_gray')
        for rx, ry, rs in [(10, 14, 4), (36, 14, 4), (6, 34, 3.4), (46, 6, 3)]:
            nat.add_sphere((rx, ry, 0.40+0.55*rs), rs*1.25, (1.3,1,0.85), 'rock_taihu', seg=8, ring=6)
        tree_line(nat, [(4, 2, .4), (8, 18, .4), (42, 20, .4), (58, 4, .4), (20, 36, .4), (50, 36, .4), (32, 38, .4), (60, 20, .4)], 'pine', 1813)
        tree_line(nat, [(-2, 0, .4), (16, 22, .4), (44, 12, .4), (0, 30, .4), (38, 30, .4), (56, 42, .4)], 'willow', 1814)
        hero=((-48, -58, 38), (22, 6, 3)); size=130
    elif sid == 'pinxiangxie':
        water(env, 0, -34, 120, 30)
        land(env, 0, 8, 84, 62, 0.40)
        # long stone-lined pool: water surface + four marble border strips (no giant slab)
        arch.add_box((0, 4, 0.40), (11.2, 40.4, 0.10), 'water_lake')
        arch.add_box((0, -16.6, 0.46), (12.8, 0.7, 0.14), 'marble_white')
        arch.add_box((0, 24.6, 0.46), (12.8, 0.7, 0.14), 'marble_white')
        arch.add_box((-6.05, 4, 0.46), (0.7, 41.2, 0.14), 'marble_white')
        arch.add_box((6.05, 4, 0.46), (0.7, 41.2, 0.14), 'marble_white')
        open_hall(arch, 0, 28, 0.40, bays=3, bay_w=3.2, depth=4.4, col_h=3.0, rot=0)
        open_hall(arch, 0, -20, 0.40, bays=3, bay_w=3.2, depth=4.4, col_h=3.0, rot=math.pi, rolled=False)
        plaque(arch, 0, -23.0, 1.0+2.6, 2.2, 0.62, rot=math.pi)
        hall(arch, 20, 4, 0.40, bays=3, bay_w=3.0, depth=5.4, col_h=3.0, rot=math.pi/2)
        arch.add_corridor((13, -14), (13, 18), z0=0.40)
        arch.add_marble_bridge(-22, -22, z_water=-0.05, span=7.5, width=2.8, arch_rise=1.0, rot_z=0.5)
        arch.add_marble_bridge(24, -24, z_water=-0.05, span=7.5, width=2.8, arch_rise=1.0, rot_z=-0.4)
        for rx, ry, rs in [(-24, 18, 4), (-20, 34, 4.5), (-26, 2, 3.5), (30, 24, 3.5)]:
            nat.add_sphere((rx, ry, 0.40+0.55*rs), rs*1.2, (1.25,1,0.85), 'rock_taihu', seg=8, ring=6)
        tree_line(nat, [(-28, 12, .4), (-24, 28, .4), (-18, -10, .4), (30, 16, .4), (32, -6, .4), (14, 26, .4)], 'willow', 1815)
        tree_line(nat, [(-30, 6, .4), (-18, 24, .4), (32, 8, .4)], 'pine', 1816)
        hero=((-44, -54, 34), (0, 2, 2.5)); size=110
    elif sid == 'woyunxuan':
        water(env, 0, 0, 160, 130)
        land(env, 0, -6, 48, 42, 0.40); bank(env, 0, -26.5, 48.6, 1.0); bank(env, 0, 14.5, 48.6, 1.0); bank(env, -24, -6, 1.0, 42); bank(env, 24, -6, 1.0, 42)
        land(env, 0, 42, 120, 28, 0.40)
        # 2026-12-28 修：补「南倚土山」「隔池北望生冬室院落（殿宇＋围墙）」、岸边柳行；
        # 原两株柳 (-8,26)/(8,26) 种在水里，移到岛北岸；桥 span 10→13，接到北岸。
        env.add_sphere((0, -23.0, 0.2), 7.5, (1.9, 0.75, 0.40), 'grass', seg=14, ring=8)
        hall(arch, 0, 46, 0.40, bays=5, bay_w=3.6, depth=8.0, col_h=3.5, rot=0)
        hall(arch, -27, 45, 0.40, bays=3, bay_w=3.2, depth=6.0, col_h=3.2, rot=0)
        hall(arch, 27, 45, 0.40, bays=3, bay_w=3.2, depth=6.0, col_h=3.2, rot=0)
        for wx in (-30, 30):
            arch.add_box((wx, 32.0, 1.75), (30, 0.6, 2.7), 'wall_palace_red')
            arch.add_box((wx, 32.0, 3.2), (30.6, 0.95, 0.25), 'roof_gray')
        open_hall(arch, 0, -8, 0.40, bays=3, bay_w=3.4, depth=5.6, col_h=3.25, rot=math.pi)
        plaque(arch, 0, -11.6, 1.0+2.65, 2.2, 0.62, rot=math.pi)
        pav_hex(arch, -18, -10, 0.40, radius=2.4)
        arch.add_marble_bridge(0, 21.5, z_water=-0.05, span=13.0, width=3.0, arch_rise=1.2, rot_z=0)
        for rx, ry, rs in [(-8, 6, 4.5), (8, 4, 4), (-14, 2, 3), (14, 6, 3.2)]:
            nat.add_sphere((rx, ry, 0.40+0.55*rs), rs*1.25, (1.3,1,0.9), 'rock_taihu', seg=8, ring=6)
        tree_line(nat, [(-18, -20, .4), (18, -20, .4), (-20, 8, .4), (20, 8, .4), (-16, 14, .4), (16, 14, .4)], 'willow', 1817)
        tree_line(nat, [(-12, 10, .4), (12, 10, .4), (-20, -2, .4)], 'pine', 1818)
        tree_line(nat, [(-30, 31.0, .4), (30, 31.0, .4), (-8, 31.0, .4), (8, 31.0, .4), (-44, 31.0, .4), (44, 31.0, .4)], 'willow', 1819)
        tree_line(nat, [(-40, 34, .4), (40, 34, .4)], 'pine', 1820)
        hero=((-52, -62, 36), (0, 0, 2.5)); size=150
    elif sid == 'handeyuan':
        water(env, -34, 0, 34, 130)
        land(env, 28, 0, 88, 130, 0.40)
        arch.add_box((12, 0, 1.75), (34, 0.65, 2.7), 'wall_palace_red')
        arch.add_box((12, 0, 3.2), (34.4, 0.95, 0.25), 'roof_gray')
        hall(arch, -8, 0, 0.40, bays=3, bay_w=3.4, depth=7.0, col_h=3.3, rot=math.pi/2)
        plaque(arch, -12.2, 0, 1.45+2.7, 2.2, 0.62, rot=math.pi/2)
        hall(arch, 20, 22, 0.40, bays=3, bay_w=3.2, depth=6.4, col_h=6.0, rot=0)
        arch.add_box((20, 22, 0.40+6.0+2.8), (12.5, 7.6, 2.2), 'timber_red')
        arch.add_qing_roof(20, 22, 0.40+7.4, 12.6, 7.4, ridge_h=2.4, tile_mk='roof_gray', trim_mk='glaze_green', rolled=True)
        arch.add_corridor((4, 12), (4, 32), z0=0.40); arch.add_corridor((36, 12), (36, 32), z0=0.40)
        hall(arch, 20, 44, 0.40, bays=5, bay_w=3.4, depth=7.2, col_h=3.35, rot=0)
        arch.add_box((-52, 0, 0.46), (1.1, 130, 0.80), 'stone_bank')
        arch.add_box((-16, 0, 0.46), (1.1, 130, 0.80), 'stone_bank')
        arch.add_marble_bridge(-34, 0, z_water=-0.05, span=11.0, width=3.4, arch_rise=1.3, rot_z=math.pi/2)
        tree_line(nat, [(-18, 26, .4), (-18, -26, .4), (8, 34, .4), (40, 36, .4), (44, -10, .4), (0, 52, .4), (46, 46, .4), (-8, -46, .4)], 'willow', 1819)
        tree_line(nat, [(34, 14, .4), (10, 48, .4), (-18, 44, .4), (42, 26, .4), (-8, 34, .4), (48, 54, .4)], 'pine', 1820)
        for rx, ry, rs in [(8, 10, 2.6), (34, 0, 2.8)]:
            nat.add_sphere((rx, ry, 0.40+0.5*rs), rs*1.2, (1.2,1,0.8), 'rock_taihu', seg=8, ring=6)
        hero=((-70, -68, 40), (4, 0, 3)); size=150
    elif sid == 'xiyushanfang':
        water(env, 0, -8, 200, 160)
        land(env, 0, 34, 120, 62, 0.40); land(env, 14, -34, 70, 30, 0.40)
        hall(arch, 12, 34, 0.40, bays=5, bay_w=3.5, depth=8.2, col_h=3.5, rot=0)
        hall(arch, 12, 25, 0.40, bays=3, bay_w=3.5, depth=4.2, col_h=3.1, rot=0, rolled=True)
        plaque(arch, 12, 20.0, 1.45+2.8, 2.6, 0.7)
        land(env, -30, -36, 52, 30, 0.40)
        hall(arch, -30, -38, 0.40, bays=5, bay_w=3.2, depth=7.0, col_h=3.4, rot=0)
        hall(arch, -30, -29.5, 0.40, bays=3, bay_w=3.2, depth=4.0, col_h=3.0, rot=0, rolled=True)
        plaque(arch, -30, -33.2, 1.45+2.7, 2.2, 0.62)
        arch.add_marble_bridge(-30, -18, z_water=-0.05, span=10.0, width=3.0, arch_rise=1.15, rot_z=0)
        # west service courtyard 知乐轩
        arch.add_box((-62, 16, 1.75), (30, 0.6, 2.7), 'wall_white'); arch.add_box((-62, 16, 3.2), (30.4, 0.9, 0.24), 'roof_gray')
        hall(arch, -66, 30, 0.40, bays=3, bay_w=3.0, depth=5.6, col_h=3.0, rot=0)
        hall(arch, -68, 46, 0.40, bays=5, bay_w=3.0, depth=6.0, col_h=3.1, rot=0)
        hall(arch, -54, 46, 0.40, bays=3, bay_w=3.0, depth=5.6, col_h=3.0, rot=0)
        arch.add_corridor((-46, 24), (-46, 54), z0=0.40)
        arch.add_box((84, 0, 0.45), (2.0, 160, 0.8), 'stone_bank')
        for rx, ry, rs in [(-12, 46, 4), (36, 46, 4.2), (-44, 2, 3.4), (40, -24, 3)]:
            nat.add_sphere((rx, ry, 0.40+0.55*rs), rs*1.2, (1.25,1,0.82), 'rock_taihu', seg=8, ring=6)
        tree_line(nat, [(40, 22, .4), (-14, 22, .4), (-16, -30, .4), (-44, -30, .4), (24, -46, .4), (-64, 22, .4), (26, 42, .4), (46, 44, .4), (-6, 14, .4), (54, 42, .4)], 'willow', 1821)
        tree_line(nat, [(-8, 50, .4), (32, 50, .4), (48, 34, .4), (-74, 40, .4), (20, 54, .4), (42, 56, .4), (-10, 40, .4), (58, 26, .4)], 'pine', 1822)
        hall(arch, 46, 32, 0.40, bays=3, bay_w=3.0, depth=5.6, col_h=3.0, rot=0)
        hall(arch, 48, 56, 0.40, bays=3, bay_w=3.0, depth=5.4, col_h=3.0, rot=0)
        arch.add_corridor((24, 40), (36, 40), z0=0.40); arch.add_corridor((22, 28), (36, 28), z0=0.40)
        hero=((-55, -110, 58), (0, 0, 3)); size=200
    elif sid == 'huixinch':
        water(env, 26, 0, 150, 120)
        land(env, -44, 0, 62, 110, 0.40); bank(env, -13, 0, 1.2, 110, 0.46)
        arch.add_xumizuo_platform(-20, 0, 0.40, 17.5, 9.5, h=1.25, balustrades=True)
        zt = 0.40 + 1.25
        arch.add_column_grid(-20, 0, zt, 11.8, 5.4, 3, col_h=3.3, col_r=0.16, rot_z=math.pi/2)
        arch.add_eave_bracket_band(-20, 0, zt+3.3, 11.8, 5.4, 3, rot_z=math.pi/2)
        arch.add_qing_roof(-20, 0, zt+3.3, 12.4, 6.0, ridge_h=2.2, tile_mk='roof_gray', trim_mk='glaze_green', rolled=True, rot_z=math.pi/2)
        plaque(arch, -15.2, 0, zt+2.7, 2.2, 0.62, rot=math.pi/2)
        arch.add_box((-14.2, 4.6, 0.65), (3.0, 1.8, 0.5), 'marble_white')
        arch.add_box((-14.2, -4.6, 0.65), (3.0, 1.8, 0.5), 'marble_white')
        for k in range(8):
            nat.add_cylinder((-10+random.random()*10, -30+random.random()*60, 0.03), 0.45, 0.04, 'willow_leaf', segments=8)
        tree_line(nat, [(-30, 34, .4), (-28, -34, .4), (-38, 20, .4), (-42, -16, .4), (-48, 30, .4), (-52, -26, .4), (-24, 44, .4), (-26, -44, .4)], 'willow', 1823)
        tree_line(nat, [(-34, 28, .4), (-36, -28, .4), (-44, 8, .4), (-48, 16, .4), (-50, -12, .4), (-32, 40, .4)], 'pine', 1824)
        for rx, ry, rs in [(-28, 12, 3.2), (-30, -10, 3), (-12, 24, 2.6), (-12, -24, 2.6)]:
            nat.add_sphere((rx, ry, 0.40+0.55*rs), rs*1.2, (1.2,1,0.85), 'rock_taihu', seg=8, ring=6)
        hero=((-52, -66, 32), (-8, 0, 2.5)); size=140
    elif sid == 'siyishuwu-qichun':
        water(env, 0, 0, 160, 150)
        land(env, 0, 4, 70, 110, 0.40); bank(env, 0, -51, 70.6, 1.0); bank(env, 0, 59, 70.6, 1.0); bank(env, -35, 4, 1.0, 110); bank(env, 35, 4, 1.0, 110)
        water(env, -48, 4, 18, 120)
        arch.add_box((0, -40, 2.2), (55, 0.6, 3.4), 'wall_palace_red'); arch.add_box((0, -40, 4.1), (55.6, 0.9, 0.28), 'roof_gray')
        hall(arch, 0, -34, 0.40, bays=3, bay_w=3.4, depth=6.4, col_h=3.3, rot=0)
        plaque(arch, 0, -37.6, 1.45+2.7, 2.2, 0.62)
        hall(arch, 0, -22, 0.40, bays=3, bay_w=2.8, depth=4.2, col_h=2.9, rot=0, rolled=True)
        hall(arch, 0, -6, 0.40, bays=5, bay_w=3.6, depth=8.0, col_h=3.5, rot=0)
        hall(arch, 0, 16, 0.40, bays=5, bay_w=3.6, depth=8.0, col_h=3.5, rot=0)
        hall(arch, -20, 4, 0.40, bays=3, bay_w=3.2, depth=6.0, col_h=3.2, rot=math.pi/2)
        hall(arch, 20, 4, 0.40, bays=3, bay_w=3.2, depth=6.0, col_h=3.2, rot=math.pi/2)
        arch.add_corridor((-12, -24), (-12, -6), z0=0.40); arch.add_corridor((12, -24), (12, -6), z0=0.40)
        arch.add_corridor((-10, 4), (-10, 22), z0=0.40); arch.add_corridor((10, 4), (10, 22), z0=0.40)
        hall(arch, -28, 30, 0.40, bays=3, bay_w=3.0, depth=5.4, col_h=3.0, rot=0)
        hall(arch, 28, 30, 0.40, bays=3, bay_w=3.0, depth=5.4, col_h=3.0, rot=0)
        pav_hex(arch, 0, -52, 0.40, radius=2.8)
        arch.add_marble_bridge(40, -12, z_water=-0.05, span=9.0, width=3.2, arch_rise=1.2, rot_z=math.pi/2)
        arch.add_box((36, -12, 1.75), (0.65, 46, 2.7), 'wall_palace_red')
        for rx, ry, rs in [(-26, -28, 3), (28, -28, 3.2), (-30, 14, 3.4), (28, 16, 3), (18, 42, 3.6)]:
            nat.add_sphere((rx, ry, 0.40+0.55*rs), rs*1.2, (1.25,1,0.85), 'rock_taihu', seg=8, ring=6)
        tree_line(nat, [(-30, -20, .4), (30, -22, .4), (-30, 24, .4), (30, 24, .4), (-18, 44, .4), (16, 44, .4), (-42, 28, .4)], 'willow', 1825)
        tree_line(nat, [(-28, -36, .4), (26, -36, .4), (-34, 42, .4), (32, 42, .4)], 'pine', 1826)
        hero=((-68, -80, 52), (0, 0, 3)); size=170
    else:
        raise SystemExit('unknown scene '+sid)
    env.finalize(); arch.finalize(); nat.finalize()
    return hero, size

clear_scene()
mats = build_standard_palette()
hero_loc, size = build(SID, mats)
export_glb(OUT/'models'/f'{SID}.glb')
hero_loc = hero_loc[0]
r = size
hero = add_camera('Cam_Hero', hero_loc, (0, 0, 3.2), lens=32.0)
front = add_camera('Cam_Front', (0, -r*0.95, 9), (0, 0, 3.5), ortho_scale=r*0.85)
side = add_camera('Cam_Side', (-r*0.95, 0, 9), (0, 0, 3.5), ortho_scale=r*0.85)
oblique = add_camera('Cam_Oblique', (-r*0.55, -r*0.6, r*0.5), (0, 0, 3), ortho_scale=r*0.95)
render_standard_views(OUT/'images'/'3d', SID, hero, front, side, oblique, hero_samples=20, studio_samples=12)
