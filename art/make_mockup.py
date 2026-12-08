# SPDX-License-Identifier: GPL-3.0-only
"""SHH-1 as an object, floating: the case of art/make_render.py with knobs, keys, buttons and a screen that stand up
from it, lit and photographed in Blender. The picture has no background.

    blender -b --factory-startup -P art/make_mockup.py -- DECALS.png LCD.png OUT.png [--width 2400] [--samples 256]

DECALS.png is `make_render.py --decals` (what is printed and stuck on the case, 1588 x 1006 drawing units), LCD.png
the screen as the firmware draws it. Every measure below is in the drawing's units, read off make_render.py: if a
control moves there, move it here.
"""
import math
import sys

import bmesh
import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
DECALS, LCD, OUT = argv[:3]


def option(name, default):
    return int(argv[argv.index(name) + 1]) if name in argv else default


WIDTH, SAMPLES = option("--width", 2400), option("--samples", 256)

S = 0.01                                    # one drawing unit, in Blender's
BODY = (20, 22, 1588, 1006, 46)             # the case in the drawing: x, y, width, height, corner
CX, CY = BODY[0] + BODY[2] / 2, BODY[1] + BODY[3] / 2
THICK = 132                                 # how thick the case is
BED, WELL = 9, 5                            # how deep the keys' bed and the buttons' wells are

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
things = bpy.data.collections.new("shh-1")
scene.collection.children.link(things)


def P(x, y, z=0.0):
    """A point of the drawing (x right, y down), z above the case's top."""
    return Vector(((x - CX) * S, (CY - y) * S, z * S))


def colour(hex_, a=1.0):
    """#rrggbb as Blender wants it: linear."""
    def lin(c):
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (*(lin(int(hex_[i:i + 2], 16)) for i in (1, 3, 5)), a)


# ---- outlines, in the drawing ------------------------------------------------

def rrect(x, y, w, h, r, seg=10):
    """A rounded rectangle. Its straight sides are cut into pieces no longer than twice a piece of its corners: a
    long flat face beside short curved ones bends the light where they meet."""
    r = min(r, w / 2, h / 2)
    arc = []
    for cx, cy, a0 in ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0), (x + r, y + h - r, 90), (x + r, y + r, 180)):
        for k in range(seg + 1):
            a = math.radians(a0 + 90 * k / seg)
            arc.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    step, pts = 2 * r * math.pi / 2 / seg, []
    for (x0, y0), (x1, y1) in zip(arc, arc[1:] + arc[:1]):
        far = math.hypot(x1 - x0, y1 - y0)
        if far < 1e-6:                      # (a side of no length: the corners touch)
            continue
        n = max(1, math.ceil(far / step))
        pts += [(x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n) for k in range(n)]
    return pts


def circle(cx, cy, r, n=96):
    return [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n)]


def gear(cx, cy, r, teeth=36, depth=3.2):
    """A knob's grip: a circle with flutes."""
    pts = []
    for k in range(teeth):
        for f, rr in ((0.0, r), (0.42, r), (0.56, r - depth), (0.86, r - depth)):
            a = 2 * math.pi * (k + f) / teeth
            pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return pts


def turned(pts, cx, cy, deg):
    """Turned clockwise, as the drawing's rotate()."""
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return [(cx + (x - cx) * c - (y - cy) * s, cy + (x - cx) * s + (y - cy) * c) for x, y in pts]


# ---- solids --------------------------------------------------------------------

def solid(name, outline, z0, z1, mat, bevel=0.0, seg=4, smooth=True, show=True):
    """The outline pulled up from z0 to z1; its rims rounded by `bevel`."""
    bm = bmesh.new()
    face = bm.faces.new([bm.verts.new(P(x, y, z0)) for x, y in outline])
    up = bmesh.ops.extrude_face_region(bm, geom=[face])
    bmesh.ops.translate(bm, verts=[e for e in up["geom"] if isinstance(e, bmesh.types.BMVert)],
                        vec=Vector((0, 0, (z1 - z0) * S)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    things.objects.link(ob)
    if mat:
        me.materials.append(mat)
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
        me.set_sharp_from_angle(angle=math.radians(40))
    if bevel:
        rounded(ob, bevel, seg)
    if not show:
        ob.hide_render = True
        ob.hide_viewport = True
    return ob


def rounded(ob, width, seg):
    m = ob.modifiers.new("round", "BEVEL")
    m.width, m.segments, m.limit_method, m.angle_limit = width * S, seg, "ANGLE", math.radians(50)
    return m


def weighted(ob):
    """Flat faces stay flat beside a rounded rim."""
    m = ob.modifiers.new("normals", "WEIGHTED_NORMAL")
    m.keep_sharp, m.weight = True, 100


def cut(ob, outline, depth, name):
    """A recess `depth` deep in the top of ob."""
    tool = solid(name, outline, -depth, 40, None, smooth=False, show=False)
    m = ob.modifiers.new(name, "BOOLEAN")
    m.operation, m.object, m.solver = "DIFFERENCE", tool, "EXACT"


# ---- what things are made of -----------------------------------------------------

def plastic(name, hex_, rough=0.4, coat=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = colour(hex_)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Coat Weight"].default_value = coat
    bsdf.inputs["Coat Roughness"].default_value = 0.08
    return mat


def picture(path, space="sRGB"):
    img = bpy.data.images.load(path)
    img.colorspace_settings.name = space
    return img


def printed(name, img, rough, sides=None):
    """Plastic with DECALS laid on it from above. `sides`: the colour of whatever does not face up (a button's flanks)."""
    mat = plastic(name, "#f6f5f2", rough)
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    coord = nt.nodes.new("ShaderNodeTexCoord")
    where = nt.nodes.new("ShaderNodeMapping")
    where.inputs["Location"].default_value = (0.5, 0.5, 0.0)
    where.inputs["Scale"].default_value = (1 / (BODY[2] * S), 1 / (BODY[3] * S), 1.0)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image, tex.extension, tex.interpolation = img, "EXTEND", "Cubic"
    nt.links.new(coord.outputs["Object"], where.inputs["Vector"])
    nt.links.new(where.outputs["Vector"], tex.inputs["Vector"])
    if sides is None:
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        return mat
    up = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(coord.outputs["Normal"], up.inputs["Vector"])
    top = nt.nodes.new("ShaderNodeMath")
    top.operation = "GREATER_THAN"
    top.inputs[1].default_value = 0.985
    nt.links.new(up.outputs["Z"], top.inputs[0])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    a, b = [s for s in mix.inputs if s.name in ("A", "B") and s.type == "RGBA"]
    a.default_value = colour(sides)
    nt.links.new(top.outputs[0], mix.inputs["Factor"])
    nt.links.new(tex.outputs["Color"], b)
    nt.links.new([s for s in mix.outputs if s.type == "RGBA"][0], bsdf.inputs["Base Color"])
    return mat


def lit_glass(name, img):
    """The screen: it gives its own light, under glass."""
    mat = plastic(name, "#050506", 0.06, coat=1.0)
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image, tex.extension = img, "EXTEND"
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 1.0
    return mat


decals = picture(DECALS)
CASE = printed("case", decals, 0.46)
BUTTON = printed("button", decals, 0.4, sides="#efeeea")
SEAM = plastic("seam", "#b9b7b2", 0.6)
GRIP = plastic("knob grip", "#cbc9c4", 0.5)
CAP = plastic("knob cap", "#f3f2ee", 0.34)
MARK = plastic("knob mark", "#86847f", 0.5)
WHITE_KEY = plastic("white key", "#f9f8f5", 0.3)
GREY_KEY = plastic("grey key", "#c4c2bd", 0.34)
WHITE_LINE = plastic("white key line", "#d9d7d2", 0.5)
GREY_LINE = plastic("grey key line", "#e2e0dc", 0.5)
BEZEL = plastic("bezel", "#1b1c1f", 0.1, coat=1.0)
GLASS = lit_glass("screen", picture(LCD))

# ---- the case ------------------------------------------------------------------
case = solid("case", rrect(*BODY, seg=20), -THICK, 0, CASE)
rounded(case, 15, 6)
cut(case, rrect(45, 716, 1538, 300, 44, seg=16), BED, "bed")
cut(case, rrect(66, 497, 329, 80, 18), WELL, "oct well")
cut(case, rrect(1139, 287, 457, 201, 20), WELL, "button well")
rounded(case, 2.2, 3)
weighted(case)
solid("seam", rrect(BODY[0] - 0.4, BODY[1] - 0.4, BODY[2] + 0.8, BODY[3] + 0.8, BODY[4] + 0.4, seg=20), -THICK * 0.58,
      -THICK * 0.58 + 2.2, SEAM, smooth=False)          # where the two halves of the case meet

# ---- knobs: MASTER is turned well down, as it should be ---------------------------
KNOBS = [(143, 178, 58, -128), (320, 178, 58, 0), (143, 380, 58, 0), (320, 380, 58, 0)] + \
        [(cx, 160, 47, 0) for cx in (1189, 1306, 1422, 1539)]
for n, (cx, cy, r, ang) in enumerate(KNOBS):
    tall = 78 if r > 50 else 66
    solid(f"grip {n}", turned(gear(cx, cy, r), cx, cy, ang), -1, tall * 0.44, GRIP, bevel=1.6, seg=2, smooth=False)
    weighted(solid(f"cap {n}", circle(cx, cy, r - 12), -1, tall, CAP, bevel=5, seg=5))
    mark = rrect(cx - 2.5, cy - (r - 17), 5, 20, 2.5, seg=4)
    solid(f"mark {n}", turned(mark, cx, cy, ang), tall - 1, tall + 0.5, MARK, smooth=False)

# ---- buttons ---------------------------------------------------------------------
for x in (80, 238):
    weighted(solid(f"oct {x}", rrect(x, 509, 142, 56, 10), -WELL - 1, 7, BUTTON, bevel=3, seg=3))
for y in (299, 396):
    for x in (1151, 1225, 1298, 1372, 1445, 1519):
        weighted(solid(f"button {x} {y}", rrect(x, y, 64, 80, 10), -WELL - 1, 7, BUTTON, bevel=3, seg=3))

# ---- the screen --------------------------------------------------------------------
weighted(solid("bezel", rrect(449, 35, 654, 653, 32, seg=12), -4, 3, BEZEL, bevel=2, seg=3))
lcd = bpy.data.meshes.new("lcd")
lcd.from_pydata([P(472, 668, 3.1), P(1082, 668, 3.1), P(1082, 58, 3.1), P(472, 58, 3.1)], [], [(0, 1, 2, 3)])
uv = lcd.uv_layers.new(name="uv")
for loop, co in zip(lcd.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
    uv.data[loop.index].uv = co
lcd.materials.append(GLASS)
things.objects.link(bpy.data.objects.new("lcd", lcd))


# ---- keys ------------------------------------------------------------------------
def key(name, cx, y, h, mat, line):
    weighted(solid(name, rrect(cx - 39, y, 78, h, 39, seg=14), -BED - 1, 17, mat, bevel=9, seg=6))
    solid(name + " line", rrect(cx - 2, y + 30, 4, h - 60, 2, seg=4), 16.6, 17.25, line, smooth=False)


for cx in (165, 258, 351, 536, 628, 814, 906, 999, 1184, 1277, 1462):
    key(f"grey key {cx}", cx, 733, 118, GREY_KEY, GREY_LINE)
for i in range(16):
    key(f"white key {i}", round(119 + i * 92.6, 1), 868, 132, WHITE_KEY, WHITE_LINE)

# ---- it floats: everything hangs from one point, tipped a little -------------------
hold = bpy.data.objects.new("hold", None)
things.objects.link(hold)
for ob in list(things.objects):
    if ob is not hold:
        ob.parent = hold
hold.rotation_euler = (math.radians(5), math.radians(-4), math.radians(13))

# ---- light: a big soft window up and to the left, a little from everywhere else --------
world = bpy.data.worlds.new("room")
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = colour("#dfe9f3")          # (the page's sky, paler: the shadows lean to blue)
bg.inputs["Strength"].default_value = 0.42
scene.world = world


def lamp(name, at, size, watts, hex_="#ffffff"):
    data = bpy.data.lights.new(name, "AREA")
    data.shape, data.size, data.energy, data.color = "DISK", size, watts, colour(hex_)[:3]
    ob = bpy.data.objects.new(name, data)
    ob.location = at
    ob.rotation_euler = (Vector((0, 0, 0)) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(ob)


lamp("window", (-20, -12, 28), 20, 10000, "#fff6ea")
lamp("fill", (22, -14, 12), 22, 700, "#e6f0ff")
lamp("rim", (10, 26, 8), 14, 1200)
lamp("glint", (2, 15, 30), 11, 420)                   # (what the glass of the screen has to reflect)

cam_data = bpy.data.cameras.new("camera")
cam_data.lens, cam_data.sensor_width = 110, 36
cam = bpy.data.objects.new("camera", cam_data)
scene.collection.objects.link(cam)
elev, azim, dist = math.radians(56), math.radians(-90), 62
cam.location = (dist * math.cos(elev) * math.cos(azim), dist * math.cos(elev) * math.sin(azim), dist * math.sin(elev))
cam.rotation_euler = (Vector((0, 0, -0.4)) - cam.location).to_track_quat("-Z", "Y").to_euler()
scene.camera = cam

# ---- the photograph ----------------------------------------------------------------
scene.render.engine = "CYCLES"
scene.cycles.samples = SAMPLES
scene.cycles.use_denoising = True
try:                                        # the graphics card, where there is one
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "METAL"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = True
    scene.cycles.device = "GPU"
except Exception as e:                      # noqa: BLE001
    print("rendering on the processor:", e)
scene.render.film_transparent = True
try:                                        # colours as they are drawn, and whites that do not burn out
    scene.view_settings.view_transform = "Khronos PBR Neutral"
except TypeError:
    scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "None"
scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = WIDTH, WIDTH * 3 // 4, 100
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.render.filepath = OUT
bpy.ops.render.render(write_still=True)
print("wrote", OUT)
