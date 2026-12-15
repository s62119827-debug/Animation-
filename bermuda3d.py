"""Bermuda 3D demo: ship in a storm, built from code, rendered with Blender Cycles on CPU.
usage: python bermuda3d.py --chunk 0 --chunks 8 --seconds 15 --out frames
Every job renders its own slice of frames; the last job joins them (see workflow)."""
import argparse, math, os, random
import bpy

ap = argparse.ArgumentParser()
ap.add_argument("--chunk", type=int, default=0)
ap.add_argument("--chunks", type=int, default=1)
ap.add_argument("--seconds", type=float, default=15)
ap.add_argument("--fps", type=int, default=24)
ap.add_argument("--w", type=int, default=1280)
ap.add_argument("--h", type=int, default=720)
ap.add_argument("--samples", type=int, default=32)
ap.add_argument("--out", default="frames")
ap.add_argument("--seed", type=int, default=7)
ap.add_argument("--build-only", action="store_true", help="build the scene, render nothing")
A = ap.parse_args()
rnd = random.Random(A.seed)
FPS = A.fps
TOTAL = int(A.seconds * FPS)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = A.samples
sc.cycles.use_denoising = True
try:
    sc.cycles.denoiser = "OPENIMAGEDENOISE"
except Exception:
    pass
sc.cycles.max_bounces = 4
sc.cycles.diffuse_bounces = 2
sc.cycles.glossy_bounces = 3
sc.cycles.transmission_bounces = 2
sc.cycles.volume_bounces = 0
sc.cycles.volume_step_rate = 4.0
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = A.w, A.h, 100
sc.render.fps = FPS
sc.render.image_settings.file_format = "PNG"
sc.frame_start, sc.frame_end = 1, TOTAL
try:
    sc.view_settings.view_transform = "Filmic"
except Exception:
    pass


def mat(name, col, rough=0.5, metal=0.0, emit=None, emit_s=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = col
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = emit
        b.inputs["Emission Strength"].default_value = emit_s
    return m


def put(o, m):
    o.data.materials.append(m)
    return o


# ---------------------------------------------------------------- world: dark storm sky + fog
w = bpy.data.worlds.new("W")
sc.world = w
w.use_nodes = True
nt = w.node_tree
bg = nt.nodes["Background"]
tc, gr, mp = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeTexGradient"), nt.nodes.new("ShaderNodeMapping")
ramp = nt.nodes.new("ShaderNodeValToRGB")
mp.inputs["Rotation"].default_value = (0, math.radians(90), 0)
nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
nt.links.new(mp.outputs["Vector"], gr.inputs["Vector"])
nt.links.new(gr.outputs["Fac"], ramp.inputs["Fac"])
ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = 0.0, (0.05, 0.07, 0.08, 1)
ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = 0.6, (0.012, 0.016, 0.022, 1)
nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
bg.inputs["Strength"].default_value = 1.0
vol = nt.nodes.new("ShaderNodeVolumeScatter")
vol.inputs["Density"].default_value = 0.004
vol.inputs["Color"].default_value = (0.55, 0.65, 0.7, 1)
nt.links.new(vol.outputs["Volume"], nt.nodes["World Output"].inputs["Volume"])

# ---------------------------------------------------------------- ocean
bpy.ops.mesh.primitive_plane_add(size=400, location=(0, 0, 0))
sea = bpy.context.object
sea.name = "Sea"
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.subdivide(number_cuts=1)
bpy.ops.object.mode_set(mode="OBJECT")
oc = sea.modifiers.new("Ocean", "OCEAN")
oc.geometry_mode = "GENERATE"
oc.resolution = 16
oc.spatial_size = 60
oc.repeat_x = oc.repeat_y = 6
oc.wave_scale = 1.6
oc.choppiness = 1.6
oc.wind_velocity = 28
oc.wave_alignment = 0.3
oc.random_seed = A.seed
try:
    oc.use_foam = True
    oc.foam_coverage = 0.45
    oc.foam_layer_name = "foam"
except Exception:
    pass
put(sea, mat("Water", (0.012, 0.045, 0.06, 1), rough=0.07))
ms = sea.data.materials[0]
ms.node_tree.nodes["Principled BSDF"].inputs["IOR"].default_value = 1.33
try:
    ms.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.8
except Exception:
    pass

# ---------------------------------------------------------------- ship (all primitives)
ship = bpy.data.objects.new("Ship", None)
bpy.context.collection.objects.link(ship)
wood, dark, cloth = mat("Wood", (0.16, 0.08, 0.035, 1), 0.7), mat("Dark", (0.04, 0.03, 0.025, 1), 0.8), mat("Sail", (0.62, 0.58, 0.48, 1), 0.95)


def child(o, m=None):
    o.parent = ship
    if m:
        put(o, m)
    return o


bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.9))
hull = bpy.context.object
hull.scale = (7.0, 2.0, 1.4)
bpy.ops.object.transform_apply(scale=True)
bv = hull.modifiers.new("b", "BEVEL")
bv.width, bv.segments = 0.22, 3
child(hull, wood)
bpy.ops.mesh.primitive_cube_add(size=1, location=(-3.9, 0, 1.55))
stern = bpy.context.object
stern.scale = (1.8, 1.9, 1.6)
child(stern, wood)
bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=1.45, depth=2.4, location=(3.8, 0, 0.95), rotation=(0, math.radians(90), math.radians(45)))
child(bpy.context.object, wood)
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 1.65))
deck = bpy.context.object
deck.scale = (6.8, 2.0, 0.1)
child(deck, dark)
for i, (mx, mh, sw) in enumerate([(1.8, 8.5, 3.2), (-0.8, 10.0, 3.6), (-3.2, 7.0, 2.4)]):
    bpy.ops.mesh.primitive_cylinder_add(radius=0.11, depth=mh, location=(mx, 0, 1.6 + mh / 2))
    child(bpy.context.object, dark)
    for k, (zf, sc_) in enumerate([(0.34, 1.0), (0.72, 0.8)]):
        bpy.ops.mesh.primitive_plane_add(size=1, location=(mx + 0.05, 0, 1.6 + mh * zf + 0.9))
        s = bpy.context.object
        s.rotation_euler = (math.radians(90), 0, math.radians(90))
        s.scale = (sw * sc_, mh * 0.27, 1)
        lat = s.modifiers.new("bulge", "SIMPLE_DEFORM")
        lat.deform_method, lat.angle, lat.deform_axis = "BEND", math.radians(26), "X"
        child(s, cloth)
        s.data.materials[0].use_backface_culling = False
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.18, location=(4.6, 0, 3.0))
lamp_ball = bpy.context.object
child(lamp_ball, mat("Lantern", (1, 0.6, 0.2, 1), 0.3, emit=(1, 0.55, 0.18, 1), emit_s=40))
bpy.ops.object.light_add(type="POINT", location=(4.6, 0, 3.0))
lan = bpy.context.object
lan.data.energy, lan.data.color, lan.data.shadow_soft_size = 400, (1, 0.6, 0.25), 0.3
lan.parent = ship

# ---------------------------------------------------------------- Bermuda glow: a faint green ring far away
bpy.ops.mesh.primitive_torus_add(major_radius=26, minor_radius=0.5, location=(-40, 150, 42), rotation=(math.radians(88), 0, 0))
ring = bpy.context.object
put(ring, mat("Ring", (0.1, 1, 0.5, 1), 0.5, emit=(0.1, 1, 0.55, 1), emit_s=9))
bpy.ops.object.light_add(type="POINT", location=(-40, 130, 42))
glow = bpy.context.object
glow.data.energy, glow.data.color, glow.data.shadow_soft_size = 120000, (0.2, 1, 0.6), 8

# ---------------------------------------------------------------- lights: moon + lightning
bpy.ops.object.light_add(type="SUN", location=(0, 0, 50), rotation=(math.radians(62), 0, math.radians(35)))
sun = bpy.context.object
sun.data.color = (0.7, 0.8, 1.0)
bpy.ops.object.light_add(type="SUN", location=(0, 0, 50), rotation=(math.radians(35), 0, math.radians(-130)))
bolt = bpy.context.object
bolt.data.color = (0.75, 0.85, 1.0)

FL = sorted(rnd.sample(range(int(TOTAL * 0.1), TOTAL - 6), max(2, int(A.seconds / 4))))


def flash(f):
    v = 0.0
    for s in FL:
        d = f - s
        if 0 <= d < 8:
            v = max(v, [1, .2, 1.4, .3, .9, .4, .15, .05][d])
    return v


# ---------------------------------------------------------------- camera
bpy.ops.object.camera_add()
cam = bpy.context.object
cam.data.lens = 28
cam.data.dof.use_dof = False
sc.camera = cam


def cam_at(t):
    """t 0..1: slow orbit that pushes in, with a gentle handheld sway"""
    ang = math.radians(-62 + 130 * t)
    r = 38 - 14 * t
    x, y = r * math.sin(ang), -r * math.cos(ang)
    z = 6.5 + 2.0 * math.sin(t * 3.1) + 0.12 * math.sin(t * 90)
    return (x, y, z), (6.0 + 0.4 * math.sin(t * 5), 2.8)


# ---------------------------------------------------------------- per-frame state
def wave_height(x, y, tt):
    """cheap analytic stand-in for the ocean height under the ship (used only for bobbing)"""
    return 0.9 * math.sin(0.55 * x + 1.2 * tt) + 0.7 * math.sin(0.4 * y + 0.9 * tt + 1.3) + 0.35 * math.sin(0.9 * (x + y) + 2.1 * tt)


def set_frame(f):
    sc.frame_set(f)
    tt = f / FPS
    oc.time = tt * 0.85
    pitch = 0.07 * math.sin(tt * 1.3) + 0.03 * math.sin(tt * 3.1)
    roll = 0.11 * math.sin(tt * 1.1 + 0.8) + 0.04 * math.sin(tt * 2.7)
    ship.location = (0, 0, 0.35 + 0.35 * math.sin(tt * 1.15) + 0.12 * math.sin(tt * 2.9))
    ship.rotation_euler = (roll, pitch, math.radians(12) + 0.03 * math.sin(tt * 0.5))
    (cx, cy, cz), (_, _) = cam_at((f - 1) / max(1, TOTAL - 1))
    cam.location = (cx, cy, cz)
    d = (ship.location[0] - cx, ship.location[1] - cy, ship.location[2] + 4.2 - cz)
    # aim: point camera at the ship (track-to without a constraint)
    from mathutils import Vector
    dirv = Vector(d)
    cam.rotation_euler = dirv.to_track_quat("-Z", "Y").to_euler()
    k = flash(f)
    bolt.data.energy = 14 * k
    sun.data.energy = 0.9
    glow.data.energy = 120000 * (0.8 + 0.3 * math.sin(tt * 2.2))
    ring.rotation_euler[2] = tt * 0.35
    world_s = 1.0 + 6.0 * k
    w.node_tree.nodes["Background"].inputs["Strength"].default_value = world_s


set_frame(1)
if A.build_only:
    print("BUILD OK objects:", len(bpy.data.objects), "frames:", TOTAL, "lightning at:", FL)
    raise SystemExit

os.makedirs(A.out, exist_ok=True)
per = math.ceil(TOTAL / A.chunks)
a, b = A.chunk * per + 1, min(TOTAL, (A.chunk + 1) * per)
print(f"chunk {A.chunk + 1}/{A.chunks}: frames {a}-{b} of {TOTAL}")
for f in range(a, b + 1):
    path = os.path.join(A.out, f"{f:04d}.png")
    if os.path.exists(path):
        continue
    set_frame(f)
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("done", f, flush=True)
