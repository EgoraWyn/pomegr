# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
"""Builds the lake scene in Blender and renders it, without its sky.

blender -b --factory-startup --python render_lake.py -- <preset> <out dir> [--preview]

Writes <out>/<preset>_<view>.npy (linear RGBA, premultiplied). The views are the six
cube faces, or one panorama with --preview. make_backgrounds.py adds the sky.
"""
import math
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sky as S  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1:]
PRESET, OUT = args[0], args[1]
PREVIEW = "--preview" in args
SIZE, MARGIN = 2048, 64       # the margin hides what the denoiser does at the picture edge
SAMPLES = 32 if PREVIEW else 96
EYE = 6.0                     # metres above the water

# name: (forward, direction of +s, direction of +t) of the OpenGL cube faces, app axes
FACES = {
    "posx": ((1, 0, 0), (0, 0, -1), (0, -1, 0)), "negx": ((-1, 0, 0), (0, 0, 1), (0, -1, 0)),
    "posy": ((0, 1, 0), (1, 0, 0), (0, 0, 1)), "negy": ((0, -1, 0), (1, 0, 0), (0, 0, -1)),
    "posz": ((0, 0, 1), (1, 0, 0), (0, -1, 0)), "negz": ((0, 0, -1), (-1, 0, 0), (0, -1, 0)),
}


def to_blender(v):            # app (x, y up, -z ahead) -> Blender (x, y ahead, z up)
    return np.array([v[0], -v[2], v[1]], float)


bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
rng = np.random.default_rng(3)


# ---- sky pictures used for light, reflections and fog ---------------------------------
def panorama(name, w, h, f):
    lat = ((np.arange(h) + .5) / h - .5) * math.pi
    lon = ((np.arange(w) + .5) / w - .5) * 2 * math.pi
    lon, lat = np.meshgrid(lon, lat)
    # Blender's equirectangular centre looks along +x; u grows towards -y
    bx, by, bz = np.cos(lat) * np.cos(lon), -np.cos(lat) * np.sin(lon), np.sin(lat)
    d = np.stack([bx, bz, -by], -1)
    px = np.ones((h, w, 4), np.float32)
    top = h // 2 - h // 64                                 # nothing below the horizon is ever seen
    px[top:, :, :3] = f(d[top:])
    px[:top, :, :3] = px[top, :, :3]
    img = bpy.data.images.new(name, w, h, float_buffer=True, is_data=True)
    img.pixels.foreach_set(px.ravel())
    img.pack()
    return img


def fog_colour(d):
    flat = d.copy()
    flat[..., 1] = np.clip(flat[..., 1], 0.035, 0.12)
    flat /= np.linalg.norm(flat, axis=-1, keepdims=True)
    return S.gradient(flat.astype(np.float32), PRESET) * np.array([0.78, 0.74, 0.82], np.float32)


print("SKY", flush=True)
SKY = panorama("sky", *((1024, 512) if PREVIEW else (4096, 2048)), lambda d: S.sky(d, PRESET))
FOG = panorama("fog", 1024, 512, fog_colour)

world = bpy.data.worlds.new("World")
scene.world = world
world.use_nodes = True
nt = world.node_tree
nt.nodes.clear()
env, bg, out = (nt.nodes.new(t) for t in ("ShaderNodeTexEnvironment", "ShaderNodeBackground", "ShaderNodeOutputWorld"))
env.image = SKY
nt.links.new(env.outputs[0], bg.inputs[0])
nt.links.new(bg.outputs[0], out.inputs[0])


# ---- materials: every one fades into the sky's own colour with distance ------------------
def material(name, build, near=6200.0, low=0.50, low_height=26.0, glow=(0, 0, 0)):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.cycles.emission_sampling = "NONE"      # the mist glows; without this every triangle becomes a lamp
    t = m.node_tree
    t.nodes.clear()
    new, link = t.nodes.new, t.links.new

    def math_(op, a, b=None, clamp=False):
        n = new("ShaderNodeMath")
        n.operation, n.use_clamp = op, clamp
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                link(v, n.inputs[i])
        return n.outputs[0]

    geo = new("ShaderNodeNewGeometry")
    sub = new("ShaderNodeVectorMath")
    sub.operation = "SUBTRACT"
    link(geo.outputs["Position"], sub.inputs[0])
    sub.inputs[1].default_value = (0, 0, EYE)
    length = new("ShaderNodeVectorMath")
    length.operation = "LENGTH"
    link(sub.outputs[0], length.inputs[0])
    dist = length.outputs["Value"]
    sep = new("ShaderNodeSeparateXYZ")
    link(geo.outputs["Position"], sep.inputs[0])
    clear = math_("EXPONENT", math_("DIVIDE", dist, -near))
    # a second, low bank of mist that lies on the water
    bank = math_("EXPONENT", math_("DIVIDE", math_("MAXIMUM", sep.outputs["Z"], 0.0), -low_height))
    reach = math_("SUBTRACT", 1.0, math_("EXPONENT", math_("DIVIDE", dist, -900.0)))
    clear = math_("MULTIPLY", clear, math_("SUBTRACT", 1.0, math_("MULTIPLY", math_("MULTIPLY", bank, reach), low)))
    fog = math_("SUBTRACT", 1.0, clear, clamp=True)
    tex, emit, mix, o = (new(n) for n in
                         ("ShaderNodeTexEnvironment", "ShaderNodeEmission", "ShaderNodeMixShader", "ShaderNodeOutputMaterial"))
    tex.image = FOG
    link(sub.outputs[0], tex.inputs[0])
    link(tex.outputs[0], emit.inputs[0])
    link(fog, mix.inputs[0])
    link(build(t), mix.inputs[1])
    link(emit.outputs[0], mix.inputs[2])
    # the faintest light of its own, so that the water under your feet is dark but not a hole
    add, own = new("ShaderNodeAddShader"), new("ShaderNodeEmission")
    own.inputs[0].default_value = (*glow, 1)
    link(mix.outputs[0], add.inputs[0])
    link(own.outputs[0], add.inputs[1])
    link(add.outputs[0], o.inputs[0])
    return m


def matte(colour):
    def build(t):
        b = t.nodes.new("ShaderNodeBsdfDiffuse")
        b.inputs[0].default_value = (*colour, 1)
        return b.outputs[0]
    return build


def lake(t):
    new, link = t.nodes.new, t.links.new
    geo = new("ShaderNodeNewGeometry")
    bumps = None
    for scale, stretch, strength, dist in ((0.045, (1.0, 2.6, 1), 0.10, 1.0), (0.45, (1.0, 1.9, 1), 0.055, 0.25)):
        mp, n, b = new("ShaderNodeMapping"), new("ShaderNodeTexNoise"), new("ShaderNodeBump")
        mp.inputs["Scale"].default_value = stretch
        link(geo.outputs["Position"], mp.inputs[0])
        link(mp.outputs[0], n.inputs["Vector"])
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = 3
        b.inputs["Strength"].default_value = strength
        b.inputs["Distance"].default_value = dist
        link(n.outputs[0], b.inputs["Height"])
        if bumps:
            link(bumps, b.inputs["Normal"])
        bumps = b.outputs[0]
    deep, gloss, fres, mix = (new(n) for n in
                              ("ShaderNodeBsdfDiffuse", "ShaderNodeBsdfGlossy", "ShaderNodeFresnel", "ShaderNodeMixShader"))
    deep.inputs[0].default_value = (0.010, 0.008, 0.014, 1)
    gloss.inputs[0].default_value = (0.93, 0.93, 0.95, 1)
    gloss.inputs["Roughness"].default_value = 0.045
    fres.inputs[0].default_value = 1.45
    for n in (gloss, fres):
        link(bumps, n.inputs["Normal"])
    link(fres.outputs[0], mix.inputs[0])
    link(deep.outputs[0], mix.inputs[1])
    link(gloss.outputs[0], mix.inputs[2])
    return mix.outputs[0]


M_LAND = material("land", matte((0.020, 0.018, 0.020)))
M_TREE = material("tree", matte((0.016, 0.017, 0.018)))
M_LAKE = material("lake", lake, low=0.0, glow=(0.0034, 0.0024, 0.0050) if PRESET == "dusk" else (0.0018, 0.0020, 0.0042))


def add_mesh(name, verts, tris, mat):
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(verts))
    me.vertices.foreach_set("co", verts.astype(np.float32).ravel())
    me.loops.add(tris.size)
    me.loops.foreach_set("vertex_index", tris.astype(np.int32).ravel())
    me.polygons.add(len(tris))
    me.polygons.foreach_set("loop_start", np.arange(0, tris.size, tris.shape[1], dtype=np.int32))
    me.update(calc_edges=True)
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    return o


# ---- land ----------------------------------------------------------------------------
def height(x, y):
    r = np.hypot(x, y)
    a = np.arctan2(x, y)                                   # 0 ahead, positive to the right
    ahead = np.exp(-(a / 0.75) ** 2)
    ca, sa = np.cos(a), np.sin(a)
    shore = 520 + 260 * S.fbm(ca * 1.7, sa * 1.7, 0.3, 4) * 2 + 900 * ahead
    for at, width, reach in ((-0.98, 0.17, 430), (1.16, 0.22, 400), (2.55, 0.30, 220), (-2.3, 0.25, 260)):
        da = np.angle(np.exp(1j * (a - at)))
        shore = shore - reach * np.exp(-(da / width) ** 2)  # headlands that reach into the lake
    shore = np.maximum(shore, 190)
    inland = np.clip(r - shore, 0, None)
    near = 120 * S.smooth(0, 700, inland) * (0.55 + 1.5 * S.fbm(x / 620, y / 620, 1.0, 6))
    mid = 430 * S.smooth(900, 4200, inland) * (0.45 + 1.5 * S.fbm(x / 1700, y / 1700, 2.0, 7))
    ridge = 1 - np.abs(S.fbm(x / 4300, y / 4300, 5.0, 8)) * 3.0
    far = 1650 * S.smooth(3600, 9500, inland) * np.clip(ridge, 0.05, 1) ** 1.6
    hills = (np.maximum(near, 0) + np.maximum(mid, 0) + far) * (1 - 0.60 * ahead)
    small = 5.0 * S.fbm(x / 60, y / 60, 9.0, 4) * S.smooth(0, 120, inland)
    bank = 2.2 * S.smooth(0, 14, inland) - 2.5 * S.smooth(0, 40, shore - r)
    return bank + hills + small


NT, NR = (1200, 340) if PREVIEW else (3000, 800)
th = np.linspace(-math.pi, math.pi, NT, endpoint=False)
rr = np.geomspace(150, 15000, NR)
R, T = np.meshgrid(rr, th, indexing="ij")
X, Y = R * np.sin(T), R * np.cos(T)
Z = height(X, Y)
verts = np.stack([X, Y, Z], -1).reshape(-1, 3)
i, j = np.meshgrid(np.arange(NR - 1), np.arange(NT), indexing="ij")
jn = (j + 1) % NT
faces = np.stack([i * NT + j, i * NT + jn, (i + 1) * NT + jn, (i + 1) * NT + j], -1).reshape(-1, 4)
land = add_mesh("land", verts, faces, M_LAND)
land.data.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))

L = 40000
add_mesh("lake", np.array([(-L, -L, 0), (L, -L, 0), (L, L, 0), (-L, L, 0)]), np.array([(0, 1, 2, 3)]), M_LAKE)


# ---- conifers --------------------------------------------------------------------------
def conifer(seed, layers, points):
    """One tree, 1 m tall: jagged skirts around a trunk. Returns vertices and triangles."""
    g = np.random.default_rng(seed)
    v, f = [], []

    def ring(z, radii, zs=None):
        n, s = len(radii), len(v)
        off = g.random() * 6.28
        for k, q in enumerate(radii):
            w = off + 2 * math.pi * k / n
            v.append((q * math.cos(w), q * math.sin(w), z + (zs[k] if zs is not None else 0)))
        return s

    a, b = ring(0, [0.018] * 3), ring(0.96, [0.003] * 3)
    for k in range(3):
        f += [(a + k, a + (k + 1) % 3, b + (k + 1) % 3), (a + k, b + (k + 1) % 3, b + k)]
    lean = g.random() * 0.05 + 0.13
    tall = (0.065, 0.03) if layers > 8 else (0.5 / layers, 0.35 / layers)
    for q in range(layers):
        t = q / (layers - 1)
        rad = lean * (1 - t) ** 0.85 + 0.008
        rim = rad * np.where(np.arange(points) % 2, 0.50, 1.0) * g.uniform(0.70, 1.15, points)
        z = 0.10 + 0.84 * t ** 0.92
        s = ring(z, rim, -rim * 0.42)
        v.append((0, 0, z + tall[0] + tall[1] * (1 - t)))
        f += [(s + k, s + (k + 1) % points, len(v) - 1) for k in range(points)]
    return np.array(v, np.float32), np.array(f, np.int32)


n = 260_000 if PREVIEW else 1_100_000
far_edge = 5200.0
r = 180 * (far_edge / 180) ** (rng.random(n) ** 0.55)
a = rng.uniform(-math.pi, math.pi, n)
x, y = r * np.sin(a), r * np.cos(a)
z = height(x, y)
slope = np.hypot(height(x + 4, y) - z, height(x, y + 4) - z) / 4
wood = S.fbm(x / 260, y / 260, 4.0, 4)
ok = (z > 1.2) & (slope < 0.9) & (wood + 0.22 * rng.random(n) > -0.06)
# keep the spacing natural: one tree per cell, cells grow with distance
cell = np.maximum(4.2, r / 330)
key = np.stack([np.floor(x / cell), np.floor(y / cell)], -1).astype(np.int64)
_, first = np.unique(key[:, 0] * 1_000_003 + key[:, 1], return_index=True)
one = np.zeros(n, bool)
one[first] = True
ok &= one
x, y, z, r, wood = (q[ok] for q in (x, y, z, r, wood))
size = rng.uniform(12, 30, len(x)) * (0.85 + 0.5 * np.clip(wood, 0, 0.5)) * (1 + 0.25 * S.smooth(2000, 5000, r))
print("TREES", len(x), flush=True)

# One mesh for the whole forest (Cycles is slow to take in many objects), simpler trees further out.
turn, kind = rng.uniform(0, 2 * math.pi, len(x)), rng.integers(0, 5, len(x))
all_v, all_f, base = [], [], 0
for near_r, far_r, layers, points in ((0, 900, 15, 16), (900, 2200, 7, 8), (2200, 1e9, 3, 5)):
    for k in range(5):
        pick = np.flatnonzero((r >= near_r) & (r < far_r) & (kind == k))
        tv, tf = conifer(k, layers, points)
        cs, sn, h = np.cos(turn[pick])[:, None], np.sin(turn[pick])[:, None], size[pick][:, None]
        vx = (tv[:, 0] * cs - tv[:, 1] * sn) * h + x[pick][:, None]
        vy = (tv[:, 0] * sn + tv[:, 1] * cs) * h + y[pick][:, None]
        vz = tv[:, 2] * h + z[pick][:, None] - 0.6
        all_v.append(np.stack([vx, vy, vz], -1).reshape(-1, 3))
        all_f.append((tf[None] + (np.arange(len(pick)) * len(tv))[:, None, None] + base).reshape(-1, 3))
        base += len(pick) * len(tv)
add_mesh("forest", np.concatenate(all_v), np.concatenate(all_f), M_TREE)
print("FOREST triangles", sum(map(len, all_f)), flush=True)

# ---- camera and renderer ---------------------------------------------------------------
cam_data = bpy.data.cameras.new("cam")
cam = bpy.data.objects.new("cam", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam
cam_data.clip_end = 100000
scene.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = "OPTIX"
prefs.get_devices()
for dev in prefs.devices:
    dev.use = dev.type == "OPTIX"
c = scene.cycles
c.device = "GPU"
c.samples = SAMPLES
c.use_denoising = True
c.denoiser = "OPENIMAGEDENOISE"
c.denoising_use_gpu = True
c.denoising_prefilter = "FAST"
c.max_bounces = 5
c.sample_clamp_indirect = 4
scene.render.film_transparent = True
scene.render.threads_mode = "FIXED"
scene.render.threads = 4
scene.render.use_persistent_data = True
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "OPEN_EXR"
scene.render.image_settings.color_mode = "RGBA"
scene.render.image_settings.color_depth = "32"
os.makedirs(OUT, exist_ok=True)


def render(name, w, h):
    scene.render.resolution_x, scene.render.resolution_y = w, h
    path = os.path.join(OUT, f"{PRESET}_{name}.exr")
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(path)
    px = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    os.remove(path)
    return px.reshape(h, w, 4)[::-1]                        # top row first


def aim(right, up, back):
    from mathutils import Matrix
    m = Matrix.Identity(4)
    for k, axis in enumerate((right, up, back)):
        for q in range(3):
            m[q][k] = axis[q]
    m[2][3] = EYE
    cam.matrix_world = m


if PREVIEW:
    cam_data.type = "PANO"
    cam_data.panorama_type = "EQUIRECTANGULAR"
    aim(to_blender((1, 0, 0)), to_blender((0, 1, 0)), to_blender((0, 0, 1)))
    np.save(os.path.join(OUT, f"{PRESET}_pano.npy"), render("pano", 2048, 1024))
else:
    full = SIZE + 2 * MARGIN
    cam_data.angle = 2 * math.atan(full / SIZE)
    for name, (fwd, s, t) in FACES.items():
        if name == "posy":                                      # straight up there is only sky
            np.save(os.path.join(OUT, f"{PRESET}_{name}.npy"), np.zeros((SIZE, SIZE, 4), np.float32))
            continue
        c.samples = SAMPLES // 3 if name == "negy" else SAMPLES
        print("FACE", name, flush=True)
        aim(-to_blender(s), -to_blender(t), -to_blender(fwd))
        px = render(name, full, full)[MARGIN:-MARGIN, MARGIN:-MARGIN]
        np.save(os.path.join(OUT, f"{PRESET}_{name}.npy"), px[:, ::-1])   # cube faces are seen from outside
print("DONE", PRESET)
