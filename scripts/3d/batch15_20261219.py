import bpy, bmesh, math, random, os, sys, json
from mathutils import Vector

argv = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
SID = argv[0]; OUT = argv[1]
os.makedirs(OUT, exist_ok=True)

random.seed(hash(SID) & 0xffff)

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_EEVEE_NEXT'
    sc.eevee.taa_render_samples = 16
    sc.view_settings.view_transform = 'AgX'
    try: sc.view_settings.look = 'AgX - Medium High Contrast'
    except Exception: pass
    sc.render.film_transparent = False
    w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes["Background"]; bg.inputs[0].default_value = (0.50, 0.66, 0.90, 1); bg.inputs[1].default_value = 0.55

MATS = {}
def mat(name, color, rough=0.7, metal=0.0):
    if name in MATS: return MATS[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    MATS[name] = m; return m

def M(kind):
    return {
      'ground': mat('ground', (0.17,0.25,0.13), 0.95),
      'ground2': mat('ground2', (0.20,0.28,0.16), 0.95),
      'stone': mat('stone', (0.55,0.54,0.51), 0.85),
      'stone2': mat('stone2', (0.72,0.70,0.65), 0.8),
      'water': mat('water', (0.04,0.14,0.19), 0.06, 0.15),
      'roof': mat('roof', (0.10,0.105,0.11), 0.7),
      'roofg': mat('roofg', (0.38,0.30,0.15), 0.6, 0.2),
      'red': mat('red', (0.30,0.055,0.045), 0.65),
      'wall': mat('wall', (0.78,0.72,0.62), 0.9),
      'pillar': mat('pillar', (0.36,0.045,0.035), 0.55),
      'wood': mat('wood', (0.10,0.055,0.035), 0.8),
      'trunk': mat('trunk', (0.20,0.14,0.08), 0.9),
      'leaf1': mat('leaf1', (0.16,0.28,0.12), 0.9),
      'leaf2': mat('leaf2', (0.45,0.33,0.11), 0.9),
      'leaf3': mat('leaf3', (0.30,0.38,0.14), 0.9),
      'rock': mat('rock', (0.30,0.30,0.28), 0.95),
    }[kind]

def box(name, x, y, w, d, h, z0, material, rot=0.0):
    if name == 'ground': z0 = -h
    bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, z0 + h/2))
    o = bpy.context.object; o.name = name; o.scale = (w, d, h); o.rotation_euler[2] = rot
    o.data.materials.append(material); return o

def roof_hip(name, x, y, w, d, z0, h, material, ov=0.9, rot=0.0):
    W = w + 2*ov; D = d + 2*ov
    # ridge along longer axis
    if W >= D:
        rl = W * 0.52; rx = rl/2
        verts = [(-W/2,-D/2,0),(W/2,-D/2,0),(W/2,D/2,0),(-W/2,D/2,0),(-rx,0,h),(rx,0,h)]
        faces = [(0,1,5,4),(1,2,5),(2,3,4,5),(3,0,4),(0,3,2,1)]
    else:
        rl = D * 0.52; ry = rl/2
        verts = [(-W/2,-D/2,0),(W/2,-D/2,0),(W/2,D/2,0),(-W/2,D/2,0),(0,-ry,h),(0,ry,h)]
        faces = [(0,1,4),(1,2,5,4),(2,3,5),(3,0,4,5),(0,3,2,1)]
    me = bpy.data.meshes.new(name); me.from_pydata(verts,[],faces); me.materials.append(material); me.update()
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o)
    o.location = (x, y, z0); o.rotation_euler[2] = rot
    return o

def roof_pyramid(name, x, y, w, d, z0, h, material, ov=1.0, rot=0.0):
    W = w + 2*ov; D = d + 2*ov
    verts = [(-W/2,-D/2,0),(W/2,-D/2,0),(W/2,D/2,0),(-W/2,D/2,0),(0,0,h)]
    faces = [(0,1,4),(1,2,4),(2,3,4),(3,0,4),(0,3,2,1)]
    me = bpy.data.meshes.new(name); me.from_pydata(verts,[],faces); me.materials.append(material); me.update()
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o)
    o.location = (x, y, z0); o.rotation_euler[2] = rot
    return o

def building(x, y, w, d, h, floors=1, roof='hip', rot=0.0, roof_kind='roof', wall_kind='wall', base=True, pavilion=False):
    if base: box('base', x, y, w+1.6, d+1.6, 0.6, 0, M('stone2'), rot)
    z0 = 0.6
    if pavilion:
        # open pavilion: base, columns, roof
        cols = 4
        for sx in (-1,1):
            for sy in (-1,1):
                bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.22, depth=h, location=(x + rot_x(sx*w/2, sy*d/2, rot), y + rot_y(sx*w/2, sy*d/2, rot), z0+h/2))
                bpy.context.object.data.materials.append(M('pillar'))
        roof_pyramid('roof', x, y, w, d, z0+h, max(w,d)*0.42, M(roof_kind), rot=rot)
        if floors == 2:
            box('tier2', x, y, w*0.72, d*0.72, h*0.55, z0+h*0.95, M('red'), rot)
            roof_pyramid('roof2', x, y, w*0.72, d*0.72, z0+h*1.5, max(w,d)*0.30, M(roof_kind), rot=rot)
        return
    # body
    for f in range(floors):
        fh = h if floors == 1 else h/floors
        box(f'body{f}', x, y, w* (1 - 0.08*f), d*(1 - 0.08*f), fh, z0 + f*fh, M(wall_kind if f==0 else 'red'), rot)
        # windows band (dark wood strips) on front & back
        for side in (-1,1):
            for i in range(max(1, int(w/4))):
                if int(w/4) == 0: continue
                ox = -w/2 + (i+0.5)*(w/max(1,int(w/4)))
                wx = x + rot_x(ox, side*(d*0.5*(1-0.08*f)+0.05), rot)
                wy = y + rot_y(ox, side*(d*0.5*(1-0.08*f)+0.05), rot)
                box('win', wx, wy, max(1.0, w/max(1,int(w/4))*0.35), 0.12, fh*0.42, z0+f*fh+fh*0.24, M('wood'), rot)
        if f < floors-1:
            roof_hip('eave', x, y, w*(1-0.08*f), d*(1-0.08*f), z0+(f+1)*fh-0.2, 0.8, M(roof_kind), ov=0.9, rot=rot)
    top_w = w*(1-0.08*(floors-1)); top_d = d*(1-0.08*(floors-1)); top_z = z0 + floors*(h/floors)
    rh = min(top_w, top_d)*0.38 if roof != 'flat' else 0.4
    if roof == 'hip':
        roof_hip('roof', x, y, top_w, top_d, top_z, rh, M(roof_kind), rot=rot)
    elif roof == 'pyramid':
        roof_pyramid('roof', x, y, top_w, top_d, top_z, rh*1.15, M(roof_kind), rot=rot)
    elif roof == 'gable':
        # use hip with long ridge ~ full for gable-ish
        roof_hip('roof', x, y, top_w, top_d, top_z, rh, M(roof_kind), ov=0.7, rot=rot)
    else:
        box('flat', x, y, top_w, top_d, 0.4, top_z, M('stone'))

def rot_x(ox, oy, rot): return ox*math.cos(rot) - oy*math.sin(rot)
def rot_y(ox, oy, rot): return ox*math.sin(rot) + oy*math.cos(rot)

def corridor(x1,y1,x2,y2, w=2.2, h=2.8, roof_kind='roof'):
    dx, dy = x2-x1, y2-y1; L = math.hypot(dx,dy); ang = math.atan2(dy,dx)
    mx, my = (x1+x2)/2, (y1+y2)/2
    box('cor_body', mx, my, L, w, h*0.75, 0.35, M('red'), ang)
    roof_hip('cor_roof', mx, my, L, w, 0.35+h*0.75, 1.0, M(roof_kind), ov=0.5, rot=ang)
    n = max(2, int(L/3))
    for i in range(n+1):
        t = i/n
        cxp = x1 + dx*t; cyp = y1 + dy*t
        bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.16, depth=h*0.8, location=(cxp, cyp, 0.35 + h*0.4))
        bpy.context.object.data.materials.append(M('pillar'))

def wall(x1,y1,x2,y2,h=3.0):
    dx,dy=x2-x1,y2-y1; L=math.hypot(dx,dy); ang=math.atan2(dy,dx)
    box('wall', (x1+x2)/2,(y1+y2)/2, L, 0.6, h, 0, M('wall'), ang)
    roof_hip('wallcap', (x1+x2)/2,(y1+y2)/2, L, 0.6, h, 0.4, M('roof'), ov=0.25, rot=ang)

def water(x,y,w,d,z=0.02):
    box('water', x, y, w, d, 0.05, z, M('water'))

def plaza(x,y,w,d,z=0.05):
    box('plaza', x, y, w, d, 0.08, z, M('stone'))

def bridge(x,y,L,w=3.2,rot=0):
    box('deck', x, y, L, w, 0.5, 1.0, M('stone2'), rot)
    for sy in (-1,1):
        box('rail', x, y+rot_y(0, sy*w/2, rot), L, 0.18, 1.0, 1.5, M('stone'), rot)
    for i in (-1,0,1):
        px=x+rot_x(i*L*0.35,0,rot); py=y+rot_y(i*L*0.35,0,rot)
        box('pier', px, py, 1.6, w*0.8, 1.2, 0.0, M('stone'), rot)

def rockery(cx, cy, radius, n=14, hscale=1.0):
    # boulders sized to the hill radius: ~1.5–5 m each, clustered into a low mound
    base = max(0.9, (radius/10) ** 0.5)
    for i in range(n):
        a = random.random()*2*math.pi; r = random.random()*radius
        sx = cx + math.cos(a)*r; sy = cy + math.sin(a)*r
        s = random.uniform(1.0, 2.2) * base
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1, location=(sx, sy, s*0.45*hscale))
        o = bpy.context.object; o.scale = (s, s*random.uniform(0.75,1.15), s*random.uniform(0.55,0.95)*hscale)
        o.rotation_euler = (random.random(), random.random(), random.random()*3)
        o.data.materials.append(M('rock'))

def tree(x, y, s=1.0, kind=None):
    h = random.uniform(3.0, 5.0)*s
    bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.18*s, depth=h, location=(x, y, h/2))
    bpy.context.object.data.materials.append(M('trunk'))
    for k in range(random.randint(1,3)):
        rr = random.uniform(1.5, 2.6)*s
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=rr, location=(x+random.uniform(-0.4,0.4)*s, y+random.uniform(-0.4,0.4)*s, h + random.uniform(0,1.2)*s))
        o = bpy.context.object; o.scale = (1,1,random.uniform(0.75,1.05))
        o.data.materials.append(M(kind or random.choice(['leaf1','leaf2','leaf3'])))

def scatter_trees(region=(0,0,100,100), n=30, s=1.0, kinds=None):
    x0,y0,w,d=region
    for i in range(n):
        tree(x0+random.random()*w, y0+random.random()*d, s*random.uniform(0.8,1.3), random.choice(kinds) if kinds else None)

# ---------------- scene configs ----------------
def scene(sid):
    if sid=='zaoyuan':
        box('ground',0,0,170,210,0.2,0,M('ground'))
        water(-70,0,45,190); water(75,0,45,190)
        plaza(0,0,100,130)
        corridor(-30,-52,30,-52); corridor(-30,52,30,52)
        building(-10,10,34,12,8,floors=2,roof='gable')
        building(22,-18,26,10,7); building(-25,-25,20,10,6)
        building(12,45,24,10,6)
        building(-28,40,12,10,6,roof='hip')
        building(35,20,16,10,6)
        building(0,72,14,12,4.5,pavilion=True,roof='pyramid')
        corridor(25,5,25,35); corridor(-30,30,-5,30)
        rockery(-48,35,14,16,1.5); rockery(55,55,12,12,1.4); rockery(-50,-40,12,12,1.2)
        wall(-42,-70,42,-70); wall(-42,80,42,80); wall(-42,-70,-42,80); wall(42,-70,42,80)
        scatter_trees((-78,-95,156,185),75,1.05)
        bridge(0,-60,10,3.5)
        cam_d=(0,-100,72)
    elif sid=='zibishanfang':
        box('ground',0,0,150,145,0.2,0,M('ground'))
        water(58,-10,30,140); water(-40,60,120,22)
        # 西北山地园林：山石低缓成丘，散布于殿宇四周，不遮挡中轴主殿
        rockery(-44,18,17,26,1.25); rockery(40,26,15,22,1.2); rockery(-30,-28,12,16,1.05); rockery(38,-28,10,14,1.05)
        building(0,4,26,12,7); building(-22,40,16,10,6); building(22,-10,14,10,5.5)
        building(-36,-8,10,10,4.5,pavilion=True,roof='pyramid'); building(30,42,10,10,4.5,pavilion=True,roof='pyramid')
        building(8,-46,12,9,5.5,roof='hip')
        corridor(-15,12,-15,32); corridor(12,0,28,-6)
        bridge(-10,-64,10,3.2); wall(-65,-60,-65,60); wall(65,-60,65,60)
        scatter_trees((-60,-55,120,110),85,1.05,kinds=['leaf1','leaf1','leaf3','leaf2'])
        cam_d=(15,-102,70)
    elif sid=='ruofanzhige':
        box('ground',0,0,80,70,0.2,0,M('ground'))
        water(0,-30,80,14)
        rockery(-28,12,10,12,1.5); rockery(26,16,10,12,1.5)
        building(0,10,12,12,10,floors=2,roof='hip')
        building(-22,-8,18,10,6); building(22,-8,16,9,6)
        building(0,-12,12,7,4.5,pavilion=True,roof='pyramid')
        corridor(-15,20,15,20); wall(-34,-14,-34,28); wall(34,-14,34,28); wall(-34,28,34,28)
        bridge(0,-26,14,3)
        scatter_trees((-35,-20,15,45),10,1.0); scatter_trees((22,-20,15,45),10,1.0)
        cam_d=(0,-70,48)
    elif sid=='danhuaitang':
        box('ground',0,0,105,230,0.2,0,M('ground'))
        plaza(0,-40,40,70); plaza(0,15,38,60)
        box('screen',0,-106,22,1.2,4.2,0,M('wall'))
        building(0,-92,26,9,5.5,roof='hip'); building(0,-60,22,9,5.5,roof='hip')
        building(0,-8,32,15,7.5,roof='hip')
        building(-24,-6,14,9,5.5); building(24,-6,14,9,5.5)
        building(-20,-50,16,8,5); building(20,-50,16,8,5)
        building(0,38,12,12,4.5,pavilion=True,floors=2,roof='pyramid')
        building(0,88,18,9,5.5,roof='hip')
        corridor(-28,-40,-28,0); corridor(28,-40,28,0); corridor(-15,18,-15,32); corridor(15,18,15,32)
        wall(-48,-100,48,-100); wall(-48,72,48,72); wall(-48,-100,-48,72); wall(48,-100,48,72)
        water(0,112,105,28)
        scatter_trees((-50,-95,20,170),24,1.0); scatter_trees((30,-95,20,170),24,1.0)
        cam_d=(0,-140,62)
    elif sid=='siyongzhai':
        box('ground',0,0,110,100,0.2,0,M('ground2'))
        water(-55,0,45,100); water(55,0,45,100); water(0,62,110,26); water(0,-62,110,26)
        plaza(0,0,62,54)
        building(0,14,24,12,7.5,roof='hip'); building(-22,4,14,10,6); building(22,4,13,9,6)
        building(0,-18,28,9,6.5)
        building(-20,-22,10,10,9,floors=2,roof='hip')
        building(20,-24,10,10,5,pavilion=True,roof='pyramid')
        corridor(-26,10,-26,-14); corridor(26,8,26,-16)
        rockery(28,28,8,12,1.4); rockery(-26,26,8,12,1.3)
        bridge(0,-58,16,3.5); bridge(-55,-10,12,3.2)
        scatter_trees((-35,25,70,20),16,1.0); scatter_trees((-30,20,60,20),14,1.0)
        cam_d=(0,-78,52)
    elif sid=='dequange':
        box('ground',0,0,120,140,0.2,0,M('ground'))
        water(22,0,76,140)
        plaza(-22,0,36,80)
        building(-26,16,14,11,13,floors=2,roof='hip',roof_kind='roofg')
        building(-26,-18,13,10,9,floors=2,roof='hip',roof_kind='roofg')
        building(-26,44,13,10,9,floors=2,roof='hip',roof_kind='roofg')
        box('deck',-4,0,8,50,0.5,0.3,M('stone2'))
        corridor(-40,-34,-40,48,2.0,3)
        scatter_trees((-50,20,25,50),12,1.0); scatter_trees((-50,-60,30,30),10,1.0); scatter_trees((-25,55,10,10),3,1.0)
        cam_d=(26,-84,46)
    elif sid=='zhuanxiangfan':
        box('ground',0,0,110,120,0.2,0,M('ground'))
        water(0,-38,110,44)
        box('terrace',0,18,40,26,2.4,0,M('stone'))
        building(0,22,20,10,6.5,roof='hip'); building(-14,8,16,8,5.5)
        building(15,6,8,8,4.5,pavilion=True,roof='pyramid')
        corridor(-12,14,-12,34); corridor(14,14,14,34)
        rockery(34,16,10,12,1.3); rockery(-38,26,10,12,1.3)
        wall(-48,-6,-48,46); wall(48,-6,48,46); wall(-48,46,48,46)
        scatter_trees((-45,28,20,20),16,1.0); scatter_trees((-45,-15,90,14),18,0.9)
        cam_d=(0,-58,40)
    elif sid=='yingqingzhai':
        box('ground',0,0,90,80,0.2,0,M('ground'))
        water(0,-12,44,30)
        rockery(30,2,12,16,1.4); rockery(-32,10,10,12,1.3)
        building(0,18,28,10,6.5,roof='hip')
        building(-24,16,12,12,9,floors=2,roof='hip')
        building(22,22,12,10,6.5)
        building(14,-18,9,9,4.5,pavilion=True,floors=2,roof='pyramid')
        corridor(-16,24,-16,6); corridor(20,18,30,10)
        corridor(-10,0,-14,-8,2.0,2.6); corridor(2,-2,-8,-14,2.0,2.6)
        wall(-40,28,-40,36); wall(-40,36,40,36)
        scatter_trees((-40,15,80,18),22,1.0)
        bridge(-30,-20,12,3.2)
        cam_d=(0,-68,48)
    elif sid=='ruyuan':
        box('ground',0,0,140,155,0.2,0,M('ground'))
        water(-8,-18,46,34); water(32,26,26,20)
        building(0,42,26,12,7.5,roof='hip')
        building(-26,34,14,10,6); building(26,32,14,10,6)
        building(-38,4,12,12,9,floors=2,roof='hip')
        building(36,-4,12,12,5,pavilion=True,roof='pyramid')
        building(10,-48,18,9,6)
        building(-30,-44,10,10,4.5,pavilion=True,roof='pyramid')
        building(46,40,10,10,5,pavilion=True,roof='pyramid')
        corridor(-20,28,-20,6); corridor(20,28,20,8); corridor(-34,-4,-12,-2)
        rockery(-30,24,14,18,1.6); rockery(34,14,12,14,1.5); rockery(10,-20,10,12,1.3)
        bridge(-8,-26,12,3.2); bridge(30,16,12,3.2)
        wall(-52,-60,-52,58); wall(52,-60,52,58); wall(-52,58,52,58); wall(-52,-60,52,-60)
        scatter_trees((-50,-55,100,25),28,1.0); scatter_trees((-48,20,20,35),14,1.0); scatter_trees((28,20,20,35),14,1.0)
        cam_d=(0,-110,62)
    elif sid=='jianyuan':
        box('ground',0,0,85,105,0.2,0,M('ground'))
        water(-28,-4,28,105)
        plaza(-6,-4,34,50)
        building(-4,-4,22,10,6.5,roof='hip')
        building(22,-18,14,11,7); building(22,14,14,10,7)
        building(18,40,12,12,9,floors=2,roof='hip')
        building(-14,36,14,8,5)
        corridor(-4,16,-4,32); corridor(10,26,26,26)
        rockery(28,-38,10,12,1.4); rockery(-10,46,8,10,1.3)
        wall(38,-48,38,48); wall(38,48,-6,48)
        scatter_trees((12,-44,22,26),14,1.0); scatter_trees((6,28,28,18),12,1.0)
        cam_d=(10,-86,50)
    elif sid=='jianbiting':
        box('ground',0,0,150,140,0.2,0,M('ground2'))
        water(0,0,150,140)
        # island center: round squashed cylinder
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=22, depth=0.8, location=(0,-10,0.4))
        bpy.context.object.data.materials.append(M('ground'))
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=12, depth=0.9, location=(-8,40,0.45))
        bpy.context.object.data.materials.append(M('ground'))
        building(0,-10,10,10,6.5,pavilion=True,floors=2,roof='pyramid')
        box('base2',0,-10,14,14,0.5,0.8,M('stone2'))
        building(-8,40,20,8,5.5,roof='hip')
        bridge(14,6,26,3.4,rot=-0.7)
        scatter_trees((-16,-8,10,20),10,0.95); scatter_trees((-14,36,14,10),8,0.9); scatter_trees((20,-30,18,16),12,0.95)
        rockery(-18,-28,6,8,1.1)
        cam_d=(0,-76,48)
    elif sid=='chunzezhai':
        box('ground',0,0,140,85,0.2,0,M('ground'))
        water(0,-26,110,26)
        plaza(0,14,70,36)
        building(0,20,40,14,7.5,roof='hip')
        building(0,34,26,8,5.5,roof='hip')
        building(-30,6,14,12,7); building(30,6,14,12,7)
        building(-17,-4,8,8,4.5,pavilion=True,roof='pyramid')
        building(18,-4,9,9,4.5,pavilion=True,roof='pyramid')
        corridor(-38,14,-38,0); corridor(38,14,38,0); corridor(-20,28,20,28)
        rockery(-48,22,8,10,1.3); rockery(50,26,8,10,1.3)
        scatter_trees((-60,30,25,25),14,1.0); scatter_trees((40,30,25,25),14,1.0)
        wall(-62,38,-62,34); wall(62,38,62,34)
        cam_d=(0,-70,48)
    elif sid=='shengdongshi':
        box('ground',0,0,135,145,0.2,0,M('ground'))
        water(0,-38,130,56)
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=18, depth=0.8, location=(18,-48,0.4))
        bpy.context.object.data.materials.append(M('ground'))
        plaza(0,26,80,50)
        building(0,36,28,12,7,roof='hip'); building(0,12,24,10,6)
        building(-30,26,14,10,6.5); building(30,26,14,10,6.5)
        building(18,-48,12,10,5,pavilion=True,roof='pyramid')
        corridor(-10,30,-10,44); corridor(10,30,10,44)
        bridge(8,-28,22,3.4,rot=0.5)
        rockery(-42,40,10,12,1.4); rockery(40,44,10,12,1.4)
        scatter_trees((-55,30,25,35),16,1.0); scatter_trees((30,36,25,25),12,1.0)
        cam_d=(0,-88,54)
    elif sid=='songfenglouyue':
        box('ground',0,0,150,120,0.2,0,M('ground'))
        water(0,-28,150,56)
        plaza(0,14,50,26)
        building(0,22,20,9,6)
        building(-24,20,12,12,9,floors=2,roof='hip')
        corridor(-14,16,-14,34); corridor(12,16,12,34)
        building(22,28,10,10,4.5,pavilion=True,roof='pyramid')
        rockery(38,14,10,12,1.4); rockery(-40,22,10,12,1.3)
        wall(-50,40,-50,36); wall(50,40,50,36)
        scatter_trees((-60,26,28,25),18,1.05); scatter_trees((40,26,28,25),18,1.05); scatter_trees((-70,-5,30,8),8,0.95)
        cam_d=(0,-76,46)
    elif sid=='zhanqingxuan':
        box('ground',0,0,100,95,0.2,0,M('ground'))
        water(0,0,100,95)
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=20, depth=0.8, location=(0,0,0.4))
        bpy.context.object.data.materials.append(M('ground'))
        building(0,4,10,12,5.5,roof='hip')
        corridor(-8,12,8,12,2.0,2.6); corridor(-8,-2,8,-2,2.0,2.6)
        building(0,-16,10,8,6,roof='hip')
        building(-12,4,4,4,4,pavilion=True,roof='pyramid')
        rockery(-12,14,6,10,1.2); rockery(12,12,6,10,1.2); rockery(4,-8,5,6,1.0)
        bridge(-20,2,16,3.0,rot=0.2)
        scatter_trees((-12,-14,8,8),6,0.9); scatter_trees((10,-12,10,10),5,0.9)
        cam_d=(0,-56,42)
    else:
        raise SystemExit("unknown "+sid)
    # lighting & camera
    bpy.ops.object.light_add(type='SUN', location=(50,-40,80), rotation=(math.radians(52), 0, math.radians(-35)))
    sun = bpy.context.object; sun.data.energy = 5.2; sun.data.angle = math.radians(3)
    if sid=='zaoyuan': cam_d=(0,-100,72)
    return cam_d

reset()
cam_d = scene(SID)
cx0, cy0, cz0 = cam_d
cam_d = (cx0*1.0, cy0*1.22, cz0*1.35)
# camera
cam_data = bpy.data.cameras.new('Cam'); cam_obj = bpy.data.objects.new('Cam', cam_data)
bpy.context.collection.objects.link(cam_obj); bpy.context.scene.camera = cam_obj
cam_data.lens = 40
target = Vector((0, 5, 3))
def setcam(loc):
    cam_obj.location = Vector(loc)
    d = target - cam_obj.location
    cam_obj.rotation_euler = d.to_track_quat('-Z','Y').to_euler()
def render(path, loc, res):
    setcam(loc)
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'PNG'
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)

cx, cy, cz = cam_d
render(f"{OUT}/hero.png", (cx*0.92, cy*0.98, cz*1.0), (1920, 1200))
render(f"{OUT}/oblique.png", (cx*0.62, cy*0.86, cz*1.25), (1280, 800))
render(f"{OUT}/front.png", (cx*0.18, cy*1.12, cz*0.42), (1280, 800))
render(f"{OUT}/side.png", (cx*1.30, cy*0.62, cz*0.56), (1280, 800))
# export GLB: select mesh objects
for o in bpy.data.objects:
    o.select_set(o.type == 'MESH')
bpy.ops.export_scene.gltf(filepath=f"{OUT}/model.glb", export_format='GLB', use_selection=True)
print("DONE", SID)
