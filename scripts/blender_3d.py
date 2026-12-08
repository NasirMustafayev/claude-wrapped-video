# Optional 3D elements for the Wrapped video: transparent PNG loops, 30 fps, 120 frames each.
#   blender -b --factory-startup --python blender_3d.py -- --mode spark  --out <project>/public/spark
#   blender -b --factory-startup --python blender_3d.py -- --mode shapes --out <project>/public/shapes
# Add --still 30 to render one test frame. Tested with Blender 4.2 to 5.x (EEVEE).
# spark: the Claude symbol (assets/claude-symbol.svg) extruded in clay, one turn per loop.
# shapes: floating clay torus, sphere, capsule, star and cube on a transparent 1080x1920 frame.
import bpy, bmesh, math, sys, os, argparse, addon_utils

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--mode", default="spark")
ap.add_argument("--out", required=True)
ap.add_argument("--svg", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "claude-symbol.svg"))
ap.add_argument("--still", type=int, default=0)
a = ap.parse_args(argv)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
N = 120
sc.frame_start, sc.frame_end = 1, N
sc.render.fps = 30
engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
sc.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engines else "BLENDER_EEVEE"
sc.view_settings.view_transform = "Standard"
sc.render.film_transparent = True
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_mode = "RGBA"
try:
    sc.eevee.taa_render_samples = 32
    sc.eevee.use_shadows = True
except Exception:
    pass

def hexcol(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x ** 2.2 for x in c] + [1]

def clay(name, hx, rough=0.42, coat=0.35):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = hexcol(hx)
    b.inputs["Roughness"].default_value = rough
    for k in ("Coat Weight", "Clearcoat"):
        if k in b.inputs:
            b.inputs[k].default_value = coat
    return m

# world: soft light
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.9, 0.88, 0.85, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = 0.3

def light(kind, loc, energy, size=4, rot=(0, 0, 0), color=(1, 1, 1)):
    d = bpy.data.lights.new(kind + str(len(bpy.data.lights)), kind)
    d.energy = energy
    d.color = color
    if kind == "AREA":
        d.size = size
    o = bpy.data.objects.new(d.name, d)
    o.location = loc
    o.rotation_euler = rot
    sc.collection.objects.link(o)
    return o

def look_at(o, target=(0, 0, 0)):
    from mathutils import Vector
    d = Vector(target) - o.location
    o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()

k = light("AREA", (4, -5, 6), 900, 6); look_at(k)
r = light("AREA", (-5, 3, 3), 500, 5, color=(1, 0.85, 0.95)); look_at(r)
f = light("AREA", (0, -6, -1), 150, 6); look_at(f)

cam_d = bpy.data.cameras.new("cam")
cam = bpy.data.objects.new("cam", cam_d)
sc.collection.objects.link(cam)
sc.camera = cam

if a.mode == "spark":
    sc.render.resolution_x = sc.render.resolution_y = 1000
    addon_utils.enable("io_curve_svg", default_set=True)
    before = set(bpy.data.objects)
    bpy.ops.import_curve.svg(filepath=a.svg)
    objs = [o for o in bpy.data.objects if o not in before and o.type == "CURVE"]
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
    if len(objs) > 1:
        bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
    o.location = (0, 0, 0)
    dim = max(o.dimensions.x, o.dimensions.y)
    s = 4.0 / dim
    o.scale = (s, s, s)
    o.data.extrude = 0.12 / s
    o.data.bevel_depth = 0.035 / s
    o.data.bevel_resolution = 4
    o.data.materials.clear()
    o.data.materials.append(clay("spark", "#D2643F", 0.36, 0.5))
    o.rotation_euler = (math.radians(90), 0, 0)  # stand it up facing -Y
    piv = bpy.data.objects.new("piv", None); sc.collection.objects.link(piv)
    o.parent = piv
    cam.location = (0, -10.5, 0.4); look_at(cam, (0, 0, 0)); cam_d.lens = 50
    # one full turn per loop with a slow-fast-slow feel, small tilt wobble
    for fr in range(1, N + 2):
        p = (fr - 1) / N
        e = p - math.sin(2 * math.pi * p) / (2 * math.pi) * 0.6
        piv.rotation_euler = (math.radians(10 * math.sin(2 * math.pi * p)), 0, 2 * math.pi * e)
        piv.keyframe_insert("rotation_euler", frame=fr)
else:
    sc.render.resolution_x, sc.render.resolution_y = 1080, 1920
    cam_d.type = "ORTHO"; cam_d.ortho_scale = 13
    cam.location = (0, -20, 0); look_at(cam)
    objs = []
    def add(o, hx, loc, spin, bob=0.3, ph=0.0):
        o.data.materials.append(clay(o.name, hx))
        o.location = loc
        bpy.ops.object.shade_smooth()
        objs.append((o, loc, spin, bob, ph))
    bpy.ops.mesh.primitive_torus_add(major_radius=1.25, minor_radius=0.5, major_segments=64, minor_segments=32)
    add(bpy.context.object, "#FF7AB8", (-2.6, 0, 5.0), (1, 0.4, 0), 0.35, 0.0)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.1, segments=64, ring_count=32)
    add(bpy.context.object, "#C8F43A", (2.8, 0, 5.6), (0, 0, 0.3), 0.4, 1.3)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.7, depth=2.6, vertices=48)
    cap = bpy.context.object
    m = cap.modifiers.new("b", "BEVEL"); m.width = 0.69; m.segments = 12
    add(cap, "#6C4BFF", (2.9, 0, -4.8), (0.5, 0, 1), 0.3, 2.1)
    # 8-point star prism
    me = bpy.data.meshes.new("star"); bm = bmesh.new()
    pts = [(math.cos(i * math.pi / 8) * (1.5 if i % 2 == 0 else 0.85), math.sin(i * math.pi / 8) * (1.5 if i % 2 == 0 else 0.85)) for i in range(16)]
    vs = [bm.verts.new((x, y, -0.3)) for x, y in pts]
    face = bm.faces.new(vs)
    ext = bmesh.ops.extrude_face_region(bm, geom=[face])
    bmesh.ops.translate(bm, verts=[v for v in ext["geom"] if isinstance(v, bmesh.types.BMVert)], vec=(0, 0, 0.6))
    bm.to_mesh(me); bm.free()
    star = bpy.data.objects.new("star", me); sc.collection.objects.link(star)
    bpy.context.view_layer.objects.active = star; star.select_set(True)
    mb = star.modifiers.new("b", "BEVEL"); mb.width = 0.12; mb.segments = 4
    star.rotation_euler = (math.radians(90), 0, 0)
    add(star, "#FFC53D", (-2.8, 0, -5.3), (0, 1, 0.2), 0.35, 3.0)
    bpy.ops.mesh.primitive_cube_add(size=1.5)
    cube = bpy.context.object
    mc = cube.modifiers.new("b", "BEVEL"); mc.width = 0.3; mc.segments = 8
    add(cube, "#55C6F5", (-3.4, 0, 0.6), (1, 1, 0), 0.25, 4.2)
    for o, loc, spin, bob, ph in objs:
        base = tuple(o.rotation_euler)
        for fr in range(1, N + 2):
            p = (fr - 1) / N
            o.location = (loc[0], loc[1], loc[2] + bob * math.sin(2 * math.pi * p + ph))
            o.rotation_euler = tuple(base[i] + spin[i] * 2 * math.pi * p for i in range(3))
            o.keyframe_insert("location", frame=fr)
            o.keyframe_insert("rotation_euler", frame=fr)

for act in bpy.data.actions:
    for fc in getattr(act, "fcurves", []):
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"

os.makedirs(a.out, exist_ok=True)
if a.still:
    sc.frame_set(a.still)
    sc.render.filepath = os.path.join(a.out, f"still_{a.still:04d}.png")
    bpy.ops.render.render(write_still=True)
else:
    sc.render.filepath = os.path.join(a.out, "f_")
    bpy.ops.render.render(animation=True)
