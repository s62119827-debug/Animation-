"""Bermuda 3D, flat cartoon look (simple coloured shapes + dark outlines, soft light), built from code, rendered with Blender Cycles on CPU.
Scenes follow the six story lines: 1 flight, 2 strange sky, 3 fog + ghost ship, 4 captain waves, 5 whirlpool + gull, 6 storm.
usage: python bermuda3d.py --chunk 0 --chunks 8 --seconds 15 --out frames   (render 3D small + low fps; the workflow enlarges it to 1080p 30 fps)"""
import argparse, math, os
import numpy as np
import bpy

ap = argparse.ArgumentParser()
ap.add_argument("--chunk", type=int, default=0)
ap.add_argument("--chunks", type=int, default=1)
ap.add_argument("--seconds", type=float, default=15)
ap.add_argument("--fps", type=int, default=15)
ap.add_argument("--w", type=int, default=960)
ap.add_argument("--h", type=int, default=540)
ap.add_argument("--samples", type=int, default=24)
ap.add_argument("--out", default="frames")
ap.add_argument("--seed", type=int, default=7)
ap.add_argument("--build-only", action="store_true")
ap.add_argument("--still", type=float, default=-1, help="render only one still at this second (test)")
A = ap.parse_args()
FPS, TOTAL = A.fps, max(1, int(A.seconds * A.fps))
WEIGHTS = [83, 60, 76, 55, 64, 71]            # relative length of the six story lines
cum = np.cumsum(WEIGHTS) / float(sum(WEIGHTS))

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = A.samples
sc.cycles.use_denoising = True
sc.cycles.max_bounces = 3
sc.cycles.diffuse_bounces = 2
sc.cycles.glossy_bounces = 1
sc.cycles.transmission_bounces = 0
sc.cycles.volume_bounces = 0
sc.cycles.volume_step_rate = 3.0
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = A.w, A.h, 100
sc.render.fps = FPS
sc.render.image_settings.file_format = "PNG"
sc.frame_start, sc.frame_end = 1, TOTAL
try:
    sc.view_settings.view_transform = "Standard"
except Exception:
    pass
try:                                              # dark cartoon outlines
    sc.render.use_freestyle = True
    sc.render.line_thickness = 1.6 * A.w / 960.0
    vl = bpy.context.view_layer
    vl.use_freestyle = True
    ls = vl.freestyle_settings.linesets.new("outline")
    ls.linestyle.color = (0.05, 0.06, 0.16)
    ls.linestyle.thickness = 2.2
except Exception as e:
    print("outlines off:", e)

# ---------------------------------------------------------------- helpers
GROUPS = {k: [] for k in ("flight", "ghost", "whirl", "storm", "sea", "all")}
MATS = {}


def mat(name, col, emit=0.0):
    m = MATS.get(name)
    if m is None:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Roughness"].default_value = 1.0
        for k in ("Specular IOR Level", "Specular"):
            if k in b.inputs:
                b.inputs[k].default_value = 0.0
        MATS[name] = m
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = col + (1,) if len(col) == 3 else col
    if emit:
        b.inputs["Emission Color"].default_value = col + (1,)
        b.inputs["Emission Strength"].default_value = emit
    return m


def prim(kind, grp, col, loc=(0, 0, 0), scale=(1, 1, 1), rot=(0, 0, 0), parent=None, name="o", emit=0.0, **kw):
    if kind == "cube":
        bpy.ops.mesh.primitive_cube_add(size=1)
    elif kind == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.5, segments=14, ring_count=8)
    elif kind == "cyl":
        bpy.ops.mesh.primitive_cylinder_add(radius=0.5, depth=1, vertices=kw.get("v", 12))
    elif kind == "cone":
        bpy.ops.mesh.primitive_cone_add(radius1=0.5, depth=1, vertices=kw.get("v", 12))
    elif kind == "plane":
        bpy.ops.mesh.primitive_plane_add(size=1)
    o = bpy.context.object
    o.name = name
    o.location, o.scale, o.rotation_euler = loc, scale, rot
    for p in o.data.polygons:
        p.use_smooth = False
    o.data.materials.append(mat(name + str(len(MATS)) if False else "m_%s_%s" % (name, "%02x%02x%02x" % tuple(int(c * 255) for c in col[:3])), col, emit))
    if parent is not None:
        o.parent = parent
    GROUPS[grp].append(o)
    GROUPS["all"].append(o)
    return o


def empty(grp, loc=(0, 0, 0), parent=None):
    e = bpy.data.objects.new("e", None)
    bpy.context.collection.objects.link(e)
    e.location = loc
    if parent is not None:
        e.parent = parent
    GROUPS[grp].append(e)
    GROUPS["all"].append(e)
    return e


def show(grp, on):
    for o in GROUPS[grp]:
        o.hide_render = not on
        o.hide_viewport = not on


# ---------------------------------------------------------------- world: sky colour + fog (changed per scene)
w = bpy.data.worlds.new("W")
sc.world = w
w.use_nodes = True
WN = w.node_tree
BG = WN.nodes["Background"]
VOL = WN.nodes.new("ShaderNodeVolumeScatter")
VOL.inputs["Color"].default_value = (0.85, 0.9, 0.95, 1)
WN.links.new(VOL.outputs["Volume"], WN.nodes["World Output"].inputs["Volume"])

# ---------------------------------------------------------------- sea: low-poly faceted waves (flat shaded)
N = 96
SIZE = 320.0
xs = np.linspace(-SIZE / 2, SIZE / 2, N)
GX, GY = np.meshgrid(xs, xs)
verts = [(float(x), float(y), 0.0) for y, x in zip(GY.ravel(), GX.ravel())]
faces = [(j * N + i, j * N + i + 1, (j + 1) * N + i + 1, (j + 1) * N + i) for j in range(N - 1) for i in range(N - 1)]
sea_me = bpy.data.meshes.new("sea")
sea_me.from_pydata(verts, [], faces)
sea_me.update()
for p in sea_me.polygons:
    p.use_smooth = False
sea = bpy.data.objects.new("Sea", sea_me)
bpy.context.collection.objects.link(sea)
SEA_MAT = mat("sea", (0.1, 0.5, 0.75))
sea.data.materials.append(SEA_MAT)
R2 = np.hypot(GX, GY).ravel()


def sea_update(t, amp, speed, whirl):
    ph = t * speed
    z = (amp * (0.55 * np.sin(0.11 * GX + ph) + 0.4 * np.sin(0.09 * GY + 0.8 * ph + 1.3) + 0.25 * np.sin(0.2 * (GX + GY) + 1.4 * ph))).ravel()
    if whirl > 0:                                   # funnel: depth grows to the centre, spiral ripples
        ang = np.arctan2(GY, GX).ravel()
        funnel = -whirl * np.exp(-R2 / 38.0)
        z = z * (1 - 0.6 * np.exp(-R2 / 45.0)) + funnel + 0.9 * whirl / 8.0 * np.sin(5 * ang - 0.5 * R2 + 3 * t) * np.exp(-R2 / 70.0)
    co = np.empty(N * N * 3, np.float32)
    co[0::3], co[1::3], co[2::3] = GX.ravel(), GY.ravel(), z
    sea_me.vertices.foreach_set("co", co)
    sea_me.update()


# ---------------------------------------------------------------- sky props: sun / clouds
bpy.ops.object.light_add(type="SUN", rotation=(math.radians(50), 0, math.radians(35)))
sun = bpy.context.object
sun.data.angle = math.radians(12)
clouds = []
rs = np.random.RandomState(A.seed)
for i in range(16):
    cx, cy, cz = rs.uniform(-160, 160), rs.uniform(-120, 160), rs.uniform(26, 48)
    root = empty("all", (cx, cy, cz))
    for k in range(4):
        prim("sphere", "all", (1, 1, 1), loc=(rs.uniform(-6, 6), rs.uniform(-3, 3), rs.uniform(-1, 2)), scale=tuple([rs.uniform(7, 12)] * 2 + [rs.uniform(5, 8)]), parent=root, name="cloud")
    clouds.append((root, cx))

# ---------------------------------------------------------------- the plane (scenes 1-2)
plane = empty("flight")
prim("sphere", "flight", (0.95, 0.95, 0.92), scale=(1.9, 0.9, 0.9), parent=plane, name="body")
prim("cone", "flight", (0.9, 0.15, 0.15), loc=(1.15, 0, 0), scale=(0.7, 0.7, 0.5), rot=(0, math.radians(-90), 0), parent=plane, name="nose")
prim("cube", "flight", (0.9, 0.15, 0.15), loc=(0, 0, 0), scale=(0.7, 3.8, 0.1), parent=plane, name="wing")
prim("cube", "flight", (0.9, 0.15, 0.15), loc=(-0.95, 0, 0.1), scale=(0.4, 1.4, 0.06), parent=plane, name="tailw")
prim("cube", "flight", (0.9, 0.15, 0.15), loc=(-0.95, 0, 0.35), scale=(0.4, 0.07, 0.6), parent=plane, name="fin")
prim("sphere", "flight", (0.4, 0.75, 0.95), loc=(0.35, 0, 0.35), scale=(0.7, 0.55, 0.4), parent=plane, name="glass")
prop = empty("flight", (1.45, 0, 0), plane)
prim("cube", "flight", (0.15, 0.15, 0.2), scale=(0.06, 1.5, 0.1), parent=prop, name="blade")
prim("cube", "flight", (0.15, 0.15, 0.2), scale=(0.06, 0.1, 1.5), parent=prop, name="blade2")

# ---------------------------------------------------------------- ghost ship + captain (scenes 3-4) and storm ship (scene 6) share a builder


def build_ship(grp, hull, sail, trim):
    root = empty(grp)
    prim("cube", grp, hull, loc=(0, 0, 0.7), scale=(7.5, 2.3, 1.5), parent=root, name="hull")
    prim("cone", grp, hull, loc=(4.7, 0, 0.9), scale=(2.3, 2.3, 2.2), rot=(0, math.radians(90), math.radians(45)), parent=root, name="bow")
    prim("cube", grp, trim, loc=(0, 0, 1.55), scale=(7.5, 2.4, 0.15), parent=root, name="rail")
    prim("cube", grp, hull, loc=(-3.9, 0, 1.9), scale=(2.2, 2.2, 1.5), parent=root, name="stern")
    for mx, mh in ((1.8, 7.0), (-0.9, 8.5)):
        prim("cyl", grp, trim, loc=(mx, 0, 1.5 + mh / 2), scale=(0.28, 0.28, mh), parent=root, name="mast")
        for zf in (0.38, 0.72):
            prim("cube", grp, sail, loc=(mx + 0.2, 0, 1.5 + mh * zf), scale=(0.15, 3.4, mh * 0.27), parent=root, name="sail")
    lan = prim("sphere", grp, (1.0, 0.8, 0.3), loc=(5.0, 0, 3.0), scale=(0.5, 0.5, 0.5), parent=root, name="lantern", emit=12)
    return root


ghost = build_ship("ghost", (0.55, 0.78, 0.8), (0.85, 0.93, 0.95), (0.35, 0.5, 0.55))
cap = empty("ghost", (1.0, 0.7, 1.7), ghost)
prim("cyl", "ghost", (0.2, 0.3, 0.5), loc=(0, 0, 0.55), scale=(0.75, 0.75, 1.1), parent=cap, name="coat")
prim("sphere", "ghost", (0.98, 0.8, 0.65), loc=(0, 0, 1.45), scale=(0.7, 0.7, 0.7), parent=cap, name="head")
prim("sphere", "ghost", (0.95, 0.95, 0.95), loc=(0.28, 0, 1.25), scale=(0.5, 0.55, 0.45), parent=cap, name="beard")
prim("cyl", "ghost", (0.12, 0.17, 0.3), loc=(0, 0, 1.85), scale=(0.95, 0.95, 0.12), parent=cap, name="hatbrim")
prim("cyl", "ghost", (0.12, 0.17, 0.3), loc=(0, 0, 2.05), scale=(0.62, 0.62, 0.4), parent=cap, name="hat")
prim("sphere", "ghost", (0.05, 0.05, 0.08), loc=(0.33, 0.14, 1.5), scale=(0.1, 0.1, 0.1), parent=cap, name="eye")
prim("sphere", "ghost", (0.05, 0.05, 0.08), loc=(0.33, -0.14, 1.5), scale=(0.1, 0.1, 0.1), parent=cap, name="eye")
arm = empty("ghost", (0, 0.5, 1.0), cap)
prim("cyl", "ghost", (0.2, 0.3, 0.5), loc=(0, 0.35, 0.0), scale=(0.28, 0.28, 0.9), rot=(math.radians(90), 0, 0), parent=arm, name="arm")
prim("sphere", "ghost", (0.98, 0.8, 0.65), loc=(0, 0.85, 0), scale=(0.3, 0.3, 0.3), parent=arm, name="hand")
STORMSHIP = build_ship("storm", (0.55, 0.3, 0.18), (0.9, 0.85, 0.7), (0.3, 0.18, 0.1))

# ---------------------------------------------------------------- whirlpool gull (scene 5)
gull = empty("whirl")
prim("sphere", "whirl", (1, 1, 1), scale=(0.9, 0.45, 0.45), parent=gull, name="gbody")
prim("cone", "whirl", (1.0, 0.7, 0.2), loc=(0.5, 0, 0), scale=(0.18, 0.18, 0.35), rot=(0, math.radians(90), 0), parent=gull, name="beak")
wingL, wingR = empty("whirl", (0, 0.2, 0.05), gull), empty("whirl", (0, -0.2, 0.05), gull)
prim("cube", "whirl", (0.92, 0.92, 0.95), loc=(0, 0.7, 0), scale=(0.55, 1.4, 0.06), parent=wingL, name="wing")
prim("cube", "whirl", (0.92, 0.92, 0.95), loc=(0, -0.7, 0), scale=(0.55, 1.4, 0.06), parent=wingR, name="wing")
# storm clouds (scene 6): big dark blobs
dark = []
for i in range(9):
    root = empty("storm", (rs.uniform(-60, 60), rs.uniform(10, 90), rs.uniform(24, 36)))
    for k in range(4):
        prim("sphere", "storm", (0.22, 0.24, 0.32), loc=(rs.uniform(-8, 8), rs.uniform(-4, 4), rs.uniform(-1, 3)), scale=tuple([rs.uniform(11, 17)] * 2 + [rs.uniform(7, 10)]), parent=root, name="dcloud")

# ---------------------------------------------------------------- camera
bpy.ops.object.camera_add()
cam = bpy.context.object
cam.data.lens = 32
sc.camera = cam


def aim(obj, tgt):
    from mathutils import Vector
    d = Vector(tgt) - obj.location
    obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


# per scene: sky colour, fog density, sea colour, sea amplitude/speed, sun colour/strength
LOOK = [
    dict(sky=(0.45, 0.75, 1.0), fog=0.002, sea=(0.1, 0.5, 0.78), amp=0.7, spd=1.2, sunc=(1, 0.95, 0.85), suns=3.0, ws=1.1),
    dict(sky=(0.6, 0.5, 0.9), fog=0.004, sea=(0.15, 0.45, 0.6), amp=0.9, spd=1.5, sunc=(1, 0.8, 0.9), suns=2.4, ws=1.0),
    dict(sky=(0.62, 0.7, 0.72), fog=0.045, sea=(0.35, 0.5, 0.55), amp=0.4, spd=0.8, sunc=(0.9, 0.95, 1), suns=1.2, ws=1.3),
    dict(sky=(0.62, 0.7, 0.72), fog=0.04, sea=(0.35, 0.5, 0.55), amp=0.4, spd=0.8, sunc=(0.9, 0.95, 1), suns=1.2, ws=1.3),
    dict(sky=(0.36, 0.32, 0.5), fog=0.006, sea=(0.08, 0.22, 0.4), amp=1.0, spd=1.6, sunc=(0.8, 0.8, 1), suns=1.6, ws=0.9),
    dict(sky=(0.14, 0.16, 0.24), fog=0.01, sea=(0.06, 0.2, 0.32), amp=2.6, spd=2.6, sunc=(0.7, 0.8, 1), suns=0.8, ws=0.5),
]
FLASH = [int(TOTAL * f) for f in (0.86, 0.93, 0.97)]


def scene_of(f):
    x = (f - 1) / max(1, TOTAL)
    return int(np.searchsorted(cum, x, side="right")), (x - (cum[int(np.searchsorted(cum, x, side="right")) - 1] if np.searchsorted(cum, x, side="right") > 0 else 0)) / (WEIGHTS[min(5, int(np.searchsorted(cum, x, side="right")))] / float(sum(WEIGHTS)))


def mix(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def set_frame(f):
    sc.frame_set(f)
    t = f / FPS
    si, u = scene_of(f)
    si = min(5, si)
    u = max(0.0, min(1.0, u))
    L = LOOK[si]
    sky = L["sky"] if si != 1 else mix(LOOK[0]["sky"], LOOK[1]["sky"], u)     # the sky turns strange during line 2
    BG.inputs["Color"].default_value = sky + (1,)
    k = 0.0
    if si == 5:
        for fl in FLASH:
            d = f - fl
            if 0 <= d < 3:
                k = max(k, (1.0, 0.2, 0.8)[d])
    BG.inputs["Strength"].default_value = L["ws"] + 3.0 * k
    VOL.inputs["Density"].default_value = L["fog"]
    sun.data.energy = L["suns"] + 6 * k
    sun.data.color = L["sunc"]
    SEA_MAT.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = L["sea"] + (1,)
    sea_update(t, L["amp"], L["spd"], 9.0 if si == 4 else 0.0)
    sea.location = (0, 0, 0)
    for g, on in (("flight", si in (0, 1)), ("ghost", si in (2, 3)), ("whirl", si == 4), ("storm", si == 5)):
        show(g, on)
    for root, cx in clouds:                                    # light clouds drift (hidden in the storm)
        root.location.x = ((cx - 9 * t + 200) % 400) - 200 if si in (0, 1) else cx
        root.hide_render = si not in (0, 1, 4)
    for o in GROUPS["all"]:
        if o.name.startswith("cloud"):
            o.hide_render = si not in (0, 1, 4)
    if si in (0, 1):
        plane.location = (0, 0, 9 + 0.5 * math.sin(t * 1.3))
        plane.rotation_euler = (0.35 * math.sin(t * 0.9) * (1 + 1.5 * (si == 1) * u), 0.05 * math.sin(t * 1.7), math.radians(0))
        prop.rotation_euler[0] = t * 60
        a = math.radians(-35 + 70 * (u if si == 0 else 1 + u) / 2)
        cam.location = (9 * math.sin(a) + 2, -12 * math.cos(a), 10.5)
        aim(cam, (plane.location[0], 0, plane.location[2] + 0.2))
    elif si in (2, 3):
        bob = 0.3 * math.sin(t * 1.4)
        ghost.location = (0, 0, 0.2 + bob)
        ghost.rotation_euler = (0.05 * math.sin(t * 1.1), 0.04 * math.sin(t * 1.7), math.radians(25))
        arm.rotation_euler = (0, math.radians(-120) + 0.45 * math.sin(t * 6), 0)      # waving arm
        if si == 2:
            cam.location = (30 - 9 * u, -34 + 8 * u, 5.5)
            aim(cam, (0, 0, 3.5))
        else:
            cam.location = (9 - 2 * u, -11 + 2 * u, 5.6)
            aim(cam, (0.8, 0.6, 3.2))
    elif si == 4:
        ang = t * 0.5
        gull.location = (24 * math.cos(ang), 24 * math.sin(ang), 22 + 1.5 * math.sin(t * 2))
        gull.rotation_euler = (0, 0, ang + math.pi / 2)
        wingL.rotation_euler[0] = 0.6 * math.sin(t * 9)
        wingR.rotation_euler[0] = -0.6 * math.sin(t * 9)
        a2 = math.radians(-70 + 20 * u)
        cam.location = (46 * math.sin(a2), -46 * math.cos(a2), 30 - 6 * u)
        aim(cam, (0, 0, 2))
    else:
        STORMSHIP.location = (0, 0, 0.6 + 1.1 * math.sin(t * 1.6))
        STORMSHIP.rotation_euler = (0.22 * math.sin(t * 1.3), 0.12 * math.sin(t * 1.9 + 1), math.radians(18))
        cam.location = (22 - 5 * u, -26 + 4 * u, 6.5)
        aim(cam, (0, 0, 3.2))
    cam.location.z += 0.0


set_frame(1)
if A.build_only:
    print("BUILD OK objects:", len(bpy.data.objects), "frames:", TOTAL, "scenes at frames:", [int(c * TOTAL) for c in cum])
    raise SystemExit

os.makedirs(A.out, exist_ok=True)
if A.still >= 0:
    f = max(1, min(TOTAL, int(A.still * FPS) + 1))
    set_frame(f)
    sc.render.filepath = os.path.join(A.out, "still_%04d.png" % f)
    bpy.ops.render.render(write_still=True)
    raise SystemExit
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
png")
    if os.path.exists(path):
        continue
    set_frame(f)
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("done", f, flush=True)
