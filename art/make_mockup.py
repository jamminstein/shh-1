# SPDX-License-Identifier: GPL-3.0-only
"""SHH-1 as the object it is, floating: an FM-1 (cream case, blue silicone keys and buttons, black knobs, a small
screen behind black glass) with SHH-1 on its screen, built in Blender from the measures of art/fm1_panel.py, lit and
photographed. The picture has no background. It is a model, not a photograph: nothing in it is copied from one.

    blender -b --factory-startup -P art/make_mockup.py -- PANEL.png LCD.png OUT.png [--width 2400] [--samples 256]

PANEL.png is `fm1_panel.py`'s drawing of what is printed on the machine, LCD.png the screen as the firmware draws it.
What a picture from above cannot tell is a guess, and is said so where it is set: how thick the case is, how high
the knobs and keys stand.
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fm1_panel as fm1  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
PANEL, LCD, OUT = argv[:3]


def option(name, default):
    return int(argv[argv.index(name) + 1]) if name in argv else default


WIDTH, SAMPLES = option("--width", 2400), option("--samples", 256)

S = 15.88 / fm1.W                           # one unit of the panel, in Blender's: the case is 15.88 wide
CX, CY = fm1.W / 2, fm1.H / 2
THICK = 104                                 # (guessed) how thick the case is
SHEET = 3                                   # how far under the case's top the silicone's sheet lies
KEY_UP, BUTTON_UP, KNOB_UP = 12, 10, 50     # (guessed) how far keys, buttons and knobs stand above the case's top

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
things = bpy.data.collections.new("shh-1")
scene.collection.children.link(things)


def P(x, y, z=0.0):
    """A point of the panel (x right, y down), z above the case's top."""
    return Vector(((x - CX) * S, (CY - y) * S, z * S))


def colour(hex_, a=1.0):
    """#rrggbb as Blender wants it: linear."""
    def lin(c):
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (*(lin(int(hex_[i:i + 2], 16)) for i in (1, 3, 5)), a)


# ---- outlines, on the panel --------------------------------------------------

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


def grown(box, by):
    x, y, w, h, r = box
    return x - by, y - by, w + 2 * by, h + 2 * by, r + by


def circle(cx, cy, r, n=96):
    return [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n)]


def fluted(cx, cy, r, flutes, deep, per=8):
    """A knob's grip: a circle with round grooves down it, and an edge between each two."""
    pts = []
    for k in range(flutes * per):
        a = 2 * math.pi * k / (flutes * per)
        rr = r - deep * abs(math.sin(flutes * a / 2))
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return pts


def turned(pts, cx, cy, deg):
    """Turned clockwise, as seen from above."""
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
    return ob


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


def printed(name, img, rough, sides):
    """Something with PANEL laid on it from above. `sides`: the colour of whatever does not face up (a key's flanks,
    the case's walls)."""
    mat = plastic(name, sides, rough)
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    coord = nt.nodes.new("ShaderNodeTexCoord")
    where = nt.nodes.new("ShaderNodeMapping")
    where.inputs["Location"].default_value = (0.5, 0.5, 0.0)
    where.inputs["Scale"].default_value = (1 / (fm1.W * S), 1 / (fm1.H * S), 1.0)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image, tex.extension, tex.interpolation = img, "EXTEND", "Cubic"
    nt.links.new(coord.outputs["Object"], where.inputs["Vector"])
    nt.links.new(where.outputs["Vector"], tex.inputs["Vector"])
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


panel = picture(PANEL)
CASE = printed("case", panel, 0.42, fm1.CREAM)
SILICONE = printed("silicone", panel, 0.62, fm1.BLUE)
UNDER = plastic("under the silicone", "#16202f", 0.7)
KNOB = plastic("knob", "#131314", 0.32)
POINTER = plastic("pointer", "#f4f4f1", 0.4)
BEZEL = plastic("bezel", "#0a0a0b", 0.08, coat=1.0)
GLASS = lit_glass("screen", picture(LCD))

# ---- the case, and the three places where silicone comes through it ------------
case = solid("case", rrect(0, 0, fm1.W, fm1.H, fm1.CORNER, seg=24), -THICK, 0, CASE)
rounded(case, 15, 8)
PADS = (("keys", fm1.BED), ("buttons", fm1.PAD), ("oct", fm1.OCT_PAD))
for name, box in PADS:
    cut(case, rrect(*grown(box, 1.6), seg=14), SHEET + 7, name + " opening")
rounded(case, 1.4, 3)
weighted(case)
for name, box in PADS:
    solid(name + " under", rrect(*grown(box, 1.6), seg=14), -SHEET - 6.5, -SHEET - 2, UNDER, smooth=False)
    weighted(solid(name + " sheet", rrect(*box, seg=14), -SHEET - 6, -SHEET, SILICONE, bevel=1.2, seg=2))

# ---- knobs: a foot, a fluted grip; MASTER is a finer one with a pointer, turned well down, as it should be ------
for n, (name, cx, cy, kind) in enumerate(fm1.KNOBS):
    weighted(solid(f"foot {n}", circle(cx, cy, fm1.FLANGE_R, 72), 0, 6, KNOB, bevel=2, seg=3))
    grip = fluted(cx, cy, fm1.KNOB_R, 20, 2.9) if kind == "encoder" else fluted(cx, cy, fm1.KNOB_R, 46, 1.3, per=4)
    solid(f"grip {n}", grip, 5, KNOB_UP, KNOB, bevel=1.0, seg=2)
    if kind == "pot":
        mark = turned(rrect(cx - 2.6, cy - 20, 5.2, 15, 2.6, seg=4), cx, cy, -128)
        solid(f"pointer {n}", mark, KNOB_UP - 0.5, KNOB_UP + 0.7, POINTER, smooth=False)

# ---- buttons and keys: lumps of the silicone's sheet --------------------------------
for name, x, y, w, h in fm1.OCT:
    weighted(solid(name, rrect(x, y, w, h, 10), -SHEET - 1, BUTTON_UP, SILICONE, bevel=5, seg=5))
for name, x, y in fm1.BUTTONS:
    weighted(solid(name, rrect(x, y, fm1.BUTTON_W, fm1.BUTTON_H, fm1.BUTTON_R), -SHEET - 1, BUTTON_UP, SILICONE,
                   bevel=5.5, seg=5))
for i, (cx, top, tall, *_) in enumerate(fm1.LOW + fm1.HIGH):
    pill = rrect(cx - fm1.KEY_W / 2, top, fm1.KEY_W, tall, fm1.KEY_W / 2, seg=14)
    weighted(solid(f"key {i}", pill, -SHEET - 1, KEY_UP, SILICONE, bevel=6.5, seg=6))

# ---- the screen: black glass, the display alight in its middle ------------------------
weighted(solid("bezel", rrect(*fm1.BEZEL, seg=14), -3, 1.6, BEZEL, bevel=1.3, seg=3))
x, y, w, h = fm1.LCD
lcd = bpy.data.meshes.new("lcd")
lcd.from_pydata([P(x, y + h, 1.7), P(x + w, y + h, 1.7), P(x + w, y, 1.7), P(x, y, 1.7)], [], [(0, 1, 2, 3)])
uv = lcd.uv_layers.new(name="uv")
for loop, co in zip(lcd.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
    uv.data[loop.index].uv = co
lcd.materials.append(GLASS)
things.objects.link(bpy.data.objects.new("lcd", lcd))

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
elev, azim, dist = math.radians(64), math.radians(-90), 62       # (high enough to read the names over the knobs)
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
