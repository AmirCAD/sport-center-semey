"""Build the 3D model of "Дом у берёзы" in Blender and render it.

Usage:
  blender --background --factory-startup --python build_3d.py -- [--render] [--scale 100]
          [--samples 192] [--only courtyard,interior]
Plan geometry is read from build_house.py, so drawings and model share one source.
Units: metres, +Y is north.
"""
import ast
import math
import random
import sys
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def arg(name, default):
    return ARGS[ARGS.index(name) + 1] if name in ARGS else default


# ------------------------------------------------------------------ shared plan data
DATA = {}
WANTED = {"OUTER", "INNER", "PARTITIONS", "WINDOWS", "PORTAL", "ENTRY", "DOORS", "TREE"}
for node in ast.parse((HERE / "build_house.py").read_text(encoding="utf-8")).body:
    if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") in WANTED:
        DATA[node.targets[0].id] = ast.literal_eval(node.value)


def m(v):
    return v / 1000.0


OUTER = [(m(x), m(y)) for x, y in DATA["OUTER"]]
INNER = [(m(x), m(y)) for x, y in DATA["INNER"]]
PARTS = [(m(a), m(b), m(c), m(d), ax, m(f), m(t)) for a, b, c, d, ax, f, t in DATA["PARTITIONS"]]
WINDOWS = [(m(a), m(b), m(c), m(d), ax) for a, b, c, d, ax in DATA["WINDOWS"]]
PORTAL = tuple(m(v) for v in DATA["PORTAL"])
ENTRY = tuple(m(v) for v in DATA["ENTRY"])
DOORS = [tuple((m(x), m(y)) for x, y in d) for d in DATA["DOORS"]]
TREE = (m(DATA["TREE"][0]), m(DATA["TREE"][1]))

GROUND, DECK = -0.45, -0.02
CEIL_L, CEIL_B, TOP_L, TOP_B = 3.0, 2.7, 3.55, 3.25
HEAD, DOOR_H = 2.4, 2.1
CUT_H = 1.35

random.seed(7)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def collection(name):
    c = bpy.data.collections.new(name)
    scene.collection.children.link(c)
    return c


C_SHELL = collection("COL_Shell")
C_ROOF = collection("COL_Roof")
C_OPEN = collection("COL_Openings")
C_CUT = collection("COL_Cutaway_Shell")
C_FURN = collection("COL_Furniture")
C_TALL = collection("COL_Furniture_Tall")
C_TALLCUT = collection("COL_Furniture_Tall_Cut")
C_EXT = collection("COL_Terrace_Site")
C_TREE = collection("COL_Birch")
C_GRASS = collection("COL_Grass")
C_LIGHT = collection("COL_Lights_Cameras")
C_INLIGHT = collection("COL_Interior_Lights")


# ------------------------------------------------------------------ materials
def srgb(hexcode):
    def lin(c):
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return tuple(lin(int(hexcode[i:i + 2], 16)) for i in (0, 2, 4)) + (1.0,)


def material(name, color, rough=0.6, metal=0.0, color2=None, scale=6.0, stretch=(1, 1, 1),
             bump=0.0, emission=0.0):
    mat = bpy.data.materials.new("MAT_" + name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = srgb(color)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if emission:
        bsdf.inputs["Emission Color"].default_value = srgb(color)
        bsdf.inputs["Emission Strength"].default_value = emission
    if color2 or bump:
        coord = nt.nodes.new("ShaderNodeNewGeometry")
        mapping = nt.nodes.new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = stretch
        nt.links.new(coord.outputs["Position"], mapping.inputs["Vector"])
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = scale
        noise.inputs["Detail"].default_value = 6.0
        nt.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
        if color2:
            ramp = nt.nodes.new("ShaderNodeValToRGB")
            ramp.color_ramp.elements[0].position = 0.35
            ramp.color_ramp.elements[0].color = srgb(color)
            ramp.color_ramp.elements[1].position = 0.68
            ramp.color_ramp.elements[1].color = srgb(color2)
            nt.links.new(noise.outputs[0], ramp.inputs[0])
            nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
        if bump:
            b = nt.nodes.new("ShaderNodeBump")
            b.inputs["Strength"].default_value = bump
            b.inputs["Distance"].default_value = 0.01
            nt.links.new(noise.outputs[0], b.inputs["Height"])
            nt.links.new(b.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def glass_material():
    mat = bpy.data.materials.new("MAT_Glass")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix = nt.nodes.new("ShaderNodeMixShader")
    clear = nt.nodes.new("ShaderNodeBsdfTransparent")
    clear.inputs["Color"].default_value = (0.93, 0.97, 0.96, 1)
    gloss = nt.nodes.new("ShaderNodeBsdfGlossy")
    gloss.inputs["Roughness"].default_value = 0.0
    weight = nt.nodes.new("ShaderNodeLayerWeight")
    weight.inputs["Blend"].default_value = 0.18
    nt.links.new(weight.outputs["Fresnel"], mix.inputs[0])
    nt.links.new(clear.outputs[0], mix.inputs[1])
    nt.links.new(gloss.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return mat


M = dict(
    render=material("Render_Warm_White", "E9E4D8", 0.9, color2="DFD9CB", scale=30, bump=0.25),
    inner=material("Plaster_Interior", "EFECE4", 0.85, bump=0.08, scale=60),
    plinth=material("Plinth_Dark", "4A4A47", 0.8, color2="3E3E3B", scale=20, bump=0.3),
    poche=material("Cut_Poche", "243D38", 0.9),
    timber=material("Timber_Cladding", "B9895A", 0.65, color2="96683F", scale=3, stretch=(14, 14, 0.7), bump=0.15),
    backing=material("Cladding_Backing", "2B2118", 0.9),
    deck=material("Deck_Larch", "B28A60", 0.7, color2="8F6A47", scale=3, stretch=(14, 0.7, 14), bump=0.2),
    floor=material("Floor_Oak", "C7A074", 0.45, color2="A98054", scale=2.2, stretch=(1.0, 9, 9)),
    tile=material("Tile_Grey", "B9BDB8", 0.35, color2="AEB2AD", scale=3),
    frame=material("Frame_Anthracite", "2F3433", 0.45, 0.6),
    metal=material("Metal_Coping", "3A403F", 0.4, 0.8),
    steel=material("Steel_Brushed", "B8BBBD", 0.28, 1.0),
    black=material("Black_Glass", "0E0F10", 0.08),
    door=material("Door_Oak", "B78E62", 0.5, color2="9C744B", scale=3, stretch=(10, 10, 0.8)),
    cab=material("Cabinet_Sage", "8C9A84", 0.55),
    stone=material("Worktop_Stone", "D8D4CB", 0.25, color2="C4BFB5", scale=14),
    wood=material("Furniture_Oak", "C19A6B", 0.5, color2="A07A4E", scale=4, stretch=(1.5, 12, 12)),
    sofa=material("Fabric_Sage", "8E9E86", 0.95, color2="849479", scale=180, bump=0.35),
    linen=material("Fabric_Linen", "EDEAE2", 0.95, color2="E2DED3", scale=160, bump=0.3),
    blanket=material("Fabric_Blanket", "A9B99C", 0.95, color2="9BAC8F", scale=120, bump=0.4),
    terracotta=material("Terracotta", "A85A3A", 0.8, bump=0.2, scale=40),
    rug=material("Rug_Wool", "D9CDB8", 1.0, color2="CBBDA4", scale=90, bump=0.7),
    ceramic=material("Ceramic_White", "F4F4F2", 0.12),
    lamp=material("Lamp_Warm", "FFD9A0", 0.5, emission=9.0),
    grass=material("Grass_Blades", "6F8F3A", 0.8, color2="94A94C", scale=0.9),
    lawn=material("Lawn_Base", "55702F", 0.95, color2="6C8438", scale=1.4, bump=0.4),
    gravel=material("Gravel", "A8A196", 0.95, color2="807A71", scale=28, bump=1.0),
    bark=material("Birch_Bark", "ECE8DE", 0.8, color2="3B342D", scale=2.2, stretch=(1.6, 1.6, 9), bump=0.5),
    twig=material("Birch_Twig", "5A4636", 0.85),
    leaf=material("Birch_Leaf", "7FA238", 0.6, color2="B5C24E", scale=1.7),
    soil=material("Soil", "4A3A2A", 1.0, bump=0.6, scale=30),
)
M["glass"] = glass_material()
M["leaf_indoor"] = material("Indoor_Leaf", "3E6B35", 0.35, color2="557F3F", scale=14)
GRAIN = {}
for key, light, dark in (("wood", "C19A6B", "AC8559"), ("door", "B78E62", "A27C52")):
    GRAIN[M[key].name] = [material(f"{key}_grain_{'xyz'[a]}", light, 0.5, color2=dark, scale=3.5,
                                   stretch=tuple(0.5 if i == a else 11.0 for i in range(3))) for a in range(3)]
leaf_bsdf = next(n for n in M["leaf"].node_tree.nodes if n.type == "BSDF_PRINCIPLED")
leaf_bsdf.inputs["Transmission Weight"].default_value = 0.25
# birch bark: mostly white with narrow dark lenticels
ramp = next(n for n in M["bark"].node_tree.nodes if n.type == "VALTORGB")
ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = 0.56, srgb("E9E5DA")
ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = 0.64, srgb("332C26")


# ------------------------------------------------------------------ mesh helpers
def new_object(name, verts, faces, mats, coll, face_mats=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    for mat in mats:
        me.materials.append(mat)
    if face_mats:
        for poly, idx in zip(me.polygons, face_mats):
            poly.material_index = idx
    me.update()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob


def box(name, x0, y0, x1, y1, z0, z1, mat, coll=C_FURN, bevel=0.0, zmax=None):
    if zmax is not None:
        z1 = min(z1, zmax)
    if z1 - z0 <= 1e-4 or x1 - x0 <= 1e-4 or y1 - y0 <= 1e-4:
        return None
    if mat.name in GRAIN:
        sizes = (x1 - x0, y1 - y0, z1 - z0)
        mat = GRAIN[mat.name][sizes.index(max(sizes))]
    cx, cy, cz = (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2
    hx, hy, hz = (x1 - x0) / 2, (y1 - y0) / 2, (z1 - z0) / 2
    v = [(sx * hx, sy * hy, sz * hz) for sz in (-1, 1) for sy in (-1, 1) for sx in (-1, 1)]
    f = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    ob = new_object(name, v, f, [mat], coll)
    ob.location = (cx, cy, cz)
    if bevel:
        mod = ob.modifiers.new("bevel", "BEVEL")
        mod.width = min(bevel, 0.45 * min(x1 - x0, y1 - y0, z1 - z0))
        mod.segments = 3
        for p in ob.data.polygons:
            p.use_smooth = True
    return ob


def cylinder(name, x, y, z0, z1, r, mat, coll=C_FURN, r_top=None, segments=40, smooth=True):
    r_top = r if r_top is None else r_top
    v = []
    for rad, z in ((r, z0), (r_top, z1)):
        v += [(x + rad * math.cos(2 * math.pi * k / segments), y + rad * math.sin(2 * math.pi * k / segments), z)
              for k in range(segments)]
    n = segments
    f = [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)]
    f += [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    ob = new_object(name, v, f, [mat], coll)
    if smooth:
        for p in ob.data.polygons[:n]:
            p.use_smooth = True
    return ob


def inside(p, pg):
    x, y = p
    hit = False
    for (ax, ay), (bx, by) in zip(pg, pg[1:] + pg[:1]):
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            hit = not hit
    return hit


# ------------------------------------------------------------------ walls (voxel grid, no inner faces)
def opening_list():
    out = []
    for x0, y0, x1, y1, ax, a, b in PARTS:
        if ax == "x":
            out.append((a, y0, b, y1, 0.0, DOOR_H))
        elif ax == "y":
            out.append((x0, a, x1, b, 0.0, DOOR_H))
    for x0, y0, x1, y1, ax in WINDOWS:
        out.append((x0, y0, x1, y1, 0.3 if y1 < 0.4 else 0.9, HEAD))
    out.append(PORTAL + (0.0, HEAD))
    out.append(ENTRY + (0.0, DOOR_H))
    return out


OPENINGS = opening_list()


def wall_solid(x, y, z):
    ring = inside((x, y), OUTER) and not inside((x, y), INNER)
    part = any(p[0] < x < p[2] and p[1] < y < p[3] for p in PARTS)
    living = x < 7.5 and y < 6.0
    parapet = x < 7.2 and x > 0.3 and 5.88 < y < 6.0 and CEIL_B < z < TOP_L
    if ring:
        ok = GROUND < z < (TOP_L if living else TOP_B)
    elif part:
        ok = 0 < z < (CEIL_L if y < 6.0 else CEIL_B) or parapet
    else:
        return False
    if ok and any(o[0] < x < o[2] and o[1] < y < o[3] and o[4] < z < o[5] for o in OPENINGS):
        return False
    return ok


def walls(name, coll, zmax=None):
    xs = {p[0] for p in OUTER + INNER} | {7.2, 0.3}
    ys = {p[1] for p in OUTER + INNER} | {5.88, 6.0}
    for r in [p[:4] for p in PARTS] + [o[:4] for o in OPENINGS]:
        xs |= {r[0], r[2]}
        ys |= {r[1], r[3]}
    zs = {GROUND, 0.0, 0.3, 0.9, DOOR_H, HEAD, CEIL_B, CEIL_L, TOP_B, TOP_L}
    if zmax:
        zs = {z for z in zs if z < zmax} | {zmax}
    xs, ys, zs = sorted(xs), sorted(ys), sorted(zs)
    mid = lambda a, i: (a[i] + a[i + 1]) / 2
    cells = {(i, j, k) for i in range(len(xs) - 1) for j in range(len(ys) - 1) for k in range(len(zs) - 1)
             if wall_solid(mid(xs, i), mid(ys, j), mid(zs, k))}
    index, verts, faces, fmats = {}, [], [], []

    def vid(i, j, k):
        if (i, j, k) not in index:
            index[(i, j, k)] = len(verts)
            verts.append((xs[i], ys[j], zs[k]))
        return index[(i, j, k)]

    sides = {
        (-1, 0, 0): ((0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0)),
        (1, 0, 0): ((1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1)),
        (0, -1, 0): ((0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)),
        (0, 1, 0): ((0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0)),
        (0, 0, -1): ((0, 0, 0), (0, 1, 0), (1, 1, 0), (1, 0, 0)),
        (0, 0, 1): ((0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)),
    }
    mats = [M["render"], M["inner"], M["plinth"], M["backing"], M["poche"], M["metal"]]
    for i, j, k in cells:
        for d, corners in sides.items():
            if (i + d[0], j + d[1], k + d[2]) in cells:
                continue
            faces.append(tuple(vid(i + a, j + b, k + c) for a, b, c in corners))
            c = [mid(xs, i), mid(ys, j), mid(zs, k)]
            half = ((xs[i + 1] - xs[i]) / 2, (ys[j + 1] - ys[j]) / 2, (zs[k + 1] - zs[k]) / 2)
            p = [c[a] + d[a] * (half[a] + 0.002) for a in range(3)]
            if zmax and d[2] == 1 and abs(zs[k + 1] - zmax) < 1e-6:
                mat = 4
            elif p[2] < 0:
                mat = 2
            elif d[2] == 1 and p[2] > CEIL_B:
                mat = 5
            elif inside((p[0], p[1]), OUTER) and not (p[2] > (CEIL_L if p[0] < 7.5 and p[1] < 6 else CEIL_B)):
                mat = 1
            elif (d == (1, 0, 0) and abs(p[0] - 7.5) < 0.01 and p[1] < 5.7) or \
                 (d == (0, -1, 0) and abs(p[1] - 5.7) < 0.01 and p[0] > 7.5):
                mat = 3
            else:
                mat = 0
            fmats.append(mat)
    return new_object(name, verts, faces, mats, coll, fmats)


def cladding(coll, zmax=None):
    """Vertical larch boards on the two courtyard faces."""
    y = 0.0
    while y < 5.7 - 0.01:
        a, b = y, min(y + 0.118, 5.7)
        for s, e, z0 in ((a, min(b, 2.3), 0.0), (max(a, 4.7), b, 0.0), (max(a, 2.3), min(b, 4.7), HEAD)):
            box("SM_Clad_E", 7.5, s, 7.524, e, z0, TOP_L, M["timber"], coll, 0.003, zmax)
        y += 0.128
    x = 7.524
    while x < 14.4 - 0.01:
        a, b = x, min(x + 0.118, 14.4)
        for s, e, z0, z1 in ((a, min(b, 8.03), 0, TOP_B), (max(a, 10.33), b, 0, TOP_B),
                             (max(a, 8.03), min(b, 10.33), 0, 0.9), (max(a, 8.03), min(b, 10.33), HEAD, TOP_B)):
            box("SM_Clad_S", s, 5.676, e, 5.7, z0, z1, M["timber"], coll, 0.003, zmax)
        x += 0.128


def window_unit(x0, y0, x1, y1, axis, z0, z1, coll, zmax=None):
    """Frame, two sashes and glass in the middle of the wall depth."""
    fw = 0.06

    def part(u0, u1, w0, w1, a, b, mat):
        if axis == "x":
            box("SM_Window", u0, a, u1, b, w0, w1, mat, coll, 0.004 if mat != M["glass"] else 0, zmax)
        else:
            box("SM_Window", a, u0, b, u1, w0, w1, mat, coll, 0.004 if mat != M["glass"] else 0, zmax)

    u0, u1 = (x0, x1) if axis == "x" else (y0, y1)
    d0 = (y0 if axis == "x" else x0) + 0.11
    d1 = d0 + 0.08
    um = (u0 + u1) / 2
    part(u0, u1, z0, z0 + fw, d0, d1, M["frame"])
    part(u0, u1, z1 - fw, z1, d0, d1, M["frame"])
    for a in (u0, um - fw / 2, u1 - fw):
        part(a, a + fw, z0 + fw, z1 - fw, d0, d1, M["frame"])
    for a, b in ((u0 + fw, um - fw / 2), (um + fw / 2, u1 - fw)):
        part(a, b, z0 + fw, z1 - fw, d0 + 0.036, d0 + 0.044, M["glass"])


def slider_leaf(x, y0, y1, coll, zmax=None):
    fw = 0.055
    for z0, z1 in ((0.005, fw), (HEAD - fw, HEAD)):
        box("SM_Slider", x, y0, x + 0.045, y1, z0, z1, M["frame"], coll, 0.004, zmax)
    for a in (y0, y1 - fw):
        box("SM_Slider", x, a, x + 0.045, a + fw, fw, HEAD - fw, M["frame"], coll, 0.004, zmax)
    box("SM_Slider_Glass", x + 0.018, y0 + fw, x + 0.026, y1 - fw, fw, HEAD - fw, M["glass"], coll, 0, zmax)


def openings(coll, zmax=None):
    for x0, y0, x1, y1, axis in WINDOWS:
        z0 = 0.3 if y1 < 0.4 else 0.9
        window_unit(x0, y0, x1, y1, axis, z0, HEAD, coll, zmax)
        # outer sill
        if axis == "x":
            a, b = (y0 - 0.05, y0 + 0.11) if y0 < 11 else (y0 + 0.19, y1 + 0.05)
            box("SM_Sill", x0 - 0.03, a, x1 + 0.03, b, z0 - 0.025, z0, M["metal"], coll, 0, zmax)
        else:
            a, b = (x0 - 0.05, x0 + 0.11) if x0 < 1 else (x0 + 0.19, x1 + 0.05)
            box("SM_Sill", a, y0 - 0.03, b, y1 + 0.03, z0 - 0.025, z0, M["metal"], coll, 0, zmax)
    # sliding door drawn with one leaf slid open
    slider_leaf(7.28, 3.40, 4.68, coll, zmax)
    slider_leaf(7.36, 3.42, 4.70, coll, zmax)
    for y in (2.3, 4.66):
        box("SM_Portal_Jamb", 7.26, y, 7.43, y + 0.04, 0, HEAD, M["frame"], coll, 0.003, zmax)
    box("SM_Portal_Head", 7.26, 2.3, 7.43, 4.7, HEAD - 0.03, HEAD, M["frame"], coll, 0, zmax)
    box("SM_Portal_Track", 7.2, 2.3, 7.5, 4.7, -0.012, 0.002, M["metal"], coll, 0, zmax)
    # entrance door, closed
    box("SM_Entry_Door", 5.93, 11.50, 6.87, 11.57, 0.0, DOOR_H - 0.03, M["door"], coll, 0.006, zmax)
    box("SM_Entry_Handle", 6.72, 11.57, 6.76, 11.62, 0.85, 1.35, M["steel"], coll, 0.008, zmax)
    # internal doors open as on the plan
    for hinge, end, closed in DOORS[1:]:
        t = 0.04
        sx = 1 if closed[0] >= hinge[0] else -1
        sy = 1 if closed[1] >= hinge[1] else -1
        if abs(end[0] - hinge[0]) > abs(end[1] - hinge[1]):
            x0, x1 = sorted((hinge[0], end[0]))
            y0, y1 = sorted((hinge[1], hinge[1] + sy * t))
        else:
            y0, y1 = sorted((hinge[1], end[1]))
            x0, x1 = sorted((hinge[0], hinge[0] + sx * t))
        box("SM_Door_Leaf", x0, y0, x1, y1, 0.008, DOOR_H - 0.02, M["door"], coll, 0.004, zmax)


def roof_and_floor():
    box("SM_Slab_Living", 0.3, 0.3, 7.2, 6.0, -0.3, -0.006, M["plinth"], C_SHELL)
    box("SM_Slab_Wing", 0.3, 6.0, 14.1, 11.4, -0.3, -0.006, M["plinth"], C_SHELL)
    box("SM_Floor_Living", 0.3, 0.3, 7.2, 6.0, -0.006, 0.0, M["floor"], C_SHELL)
    box("SM_Floor_Wing", 0.3, 6.0, 14.1, 11.4, -0.006, 0.0, M["floor"], C_SHELL)
    for x0, y0, x1, y1 in ((5.59, 9.2, 7.79, 11.4), (3.37, 7.32, 5.47, 9.58), (3.37, 9.7, 5.47, 11.4)):
        box("SM_Floor_Tile", x0, y0, x1, y1, -0.004, 0.002, M["tile"], C_SHELL)
    box("SM_Ceiling_Living", 0.3, 0.3, 7.2, 5.88, CEIL_L, CEIL_L + 0.35, M["inner"], C_ROOF)
    box("SM_Ceiling_Wing", 0.3, 6.0, 14.1, 11.4, CEIL_B, CEIL_B + 0.35, M["inner"], C_ROOF)
    box("SM_Roof_Living", 0.3, 0.3, 7.2, 5.88, CEIL_L + 0.351, CEIL_L + 0.37, M["gravel"], C_ROOF)
    box("SM_Roof_Wing", 0.3, 6.0, 14.1, 11.4, CEIL_B + 0.351, CEIL_B + 0.37, M["gravel"], C_ROOF)
    # parapet copings
    for x0, y0, x1, y1, z in (
            (-0.04, -0.04, 7.54, 0.34, TOP_L), (-0.04, 0.34, 0.34, 6.04, TOP_L), (7.16, 0.34, 7.54, 6.04, TOP_L),
            (0.34, 5.84, 7.16, 6.04, TOP_L), (-0.04, 6.04, 0.34, 11.74, TOP_B), (0.34, 11.36, 14.06, 11.74, TOP_B),
            (14.06, 5.66, 14.44, 11.74, TOP_B), (7.54, 5.64, 14.06, 6.04, TOP_B)):
        box("SM_Coping", x0, y0, x1, y1, z, z + 0.045, M["metal"], C_ROOF, 0.006)


# ------------------------------------------------------------------ furniture
def legs(x0, y0, x1, y1, z0, z1, t, mat, coll=C_FURN):
    for x in (x0, x1 - t):
        for y in (y0, y1 - t):
            box("SM_Leg", x, y, x + t, y + t, z0, z1, mat, coll, 0.006)


def chair(x0, y0, x1, y1, back):
    """back: side of the seat carrying the backrest, one of n/s/e/w."""
    legs(x0 + 0.02, y0 + 0.02, x1 - 0.02, y1 - 0.02, 0, 0.44, 0.035, M["wood"])
    box("SM_Chair_Seat", x0, y0, x1, y1, 0.44, 0.49, M["wood"], bevel=0.012)
    t = 0.035
    r = {"n": (x0, y1 - t, x1, y1), "s": (x0, y0, x1, y0 + t),
         "e": (x1 - t, y0, x1, y1), "w": (x0, y0, x0 + t, y1)}[back]
    box("SM_Chair_Back", r[0], r[1], r[2], r[3], 0.66, 0.86, M["wood"], bevel=0.012)
    posts = [(r[0], r[1], r[0] + t, r[1] + t), (r[2] - t, r[3] - t, r[2], r[3])]
    for p in posts:
        box("SM_Chair_Post", *p, 0.49, 0.67, M["wood"], bevel=0.005)


def bed(x0, y0, x1, y1):
    box("SM_Bed_Frame", x0, y0, x1, y1, 0.08, 0.30, M["wood"], bevel=0.015)
    legs(x0 + 0.03, y0 + 0.03, x1 - 0.03, y1 - 0.03, 0, 0.09, 0.06, M["wood"])
    box("SM_Headboard", x0, y1 - 0.07, x1, y1, 0.1, 0.95, M["wood"], bevel=0.015)
    box("SM_Mattress", x0 + 0.04, y0 + 0.03, x1 - 0.04, y1 - 0.08, 0.30, 0.48, M["linen"], bevel=0.05)
    box("SM_Duvet", x0 + 0.02, y0 + 0.02, x1 - 0.02, y1 - 0.55, 0.42, 0.55, M["blanket"], bevel=0.055)
    w = x1 - x0
    for k in range(2 if w > 1.2 else 1):
        n = 2 if w > 1.2 else 1
        a = x0 + 0.1 + k * (w - 0.2) / n
        box("SM_Pillow", a + 0.03, y1 - 0.46, a + (w - 0.2) / n - 0.03, y1 - 0.12, 0.47, 0.60, M["linen"], bevel=0.06)


def wardrobe(x0, y0, x1, y1, front, doors):
    for coll, zmax in ((C_TALL, None), (C_TALLCUT, CUT_H)):
        box("SM_Wardrobe", x0, y0, x1, y1, 0.0, 2.2, M["door"], coll, 0.006, zmax)
        for k in range(1, doors):
            y = y0 + k * (y1 - y0) / doors
            x = x0 - 0.002 if front == "w" else x1 - 0.002
            box("SM_Wardrobe_Gap", x, y - 0.004, x + 0.004, y + 0.004, 0.03, 2.17, M["backing"], coll, 0, zmax)
        for k in range(doors):
            y = y0 + (k + 0.5) * (y1 - y0) / doors
            x = x0 - 0.025 if front == "w" else x1
            box("SM_Handle", x, y - 0.01, x + 0.025, y + 0.01, 0.95, 1.25, M["steel"], coll, 0.006, zmax)


def desk(x0, y0, x1, y1):
    box("SM_Desk_Top", x0, y0, x1, y1, 0.72, 0.76, M["wood"], bevel=0.008)
    legs(x0 + 0.03, y0 + 0.03, x1 - 0.03, y1 - 0.03, 0, 0.72, 0.045, M["frame"])


def pot_plant(x, y, h):
    cylinder("SM_Pot", x, y, 0.0, 0.34, 0.12, M["terracotta"], r_top=0.165)
    cylinder("SM_Pot_Soil", x, y, 0.33, 0.345, 0.15, M["soil"])
    for k in range(5):
        turn = k * 2.39996
        top = h * (1.0 - 0.11 * k)
        lean = 0.02 + 0.015 * k
        foot = Vector((x + 0.04 * math.cos(turn), y + 0.04 * math.sin(turn), 0.34))
        tip = Vector((x + lean * math.cos(turn), y + lean * math.sin(turn), top))
        mid = foot.lerp(tip, 0.5) + Vector((0.025 * math.cos(turn), 0.025 * math.sin(turn), 0))
        curve("SM_Plant_Stem", [foot, mid, tip], [0.009, 0.007, 0.003], M["twig"], C_FURN)
        count = 13
        for i in range(count):
            t = 0.22 + 0.78 * i / (count - 1)
            base = foot.lerp(mid, t * 2) if t < 0.5 else mid.lerp(tip, t * 2 - 1)
            ang = turn + i * 2.39996
            out = Vector((math.cos(ang), math.sin(ang), random.uniform(0.15, 0.8))).normalized()
            side = out.cross(Vector((0, 0, 1))).normalized()
            up = side.cross(out).normalized()
            roll = __import__("mathutils").Quaternion(out, random.uniform(-1.1, 1.1))
            side.rotate(roll)
            up.rotate(roll)
            length = random.uniform(0.17, 0.22) * (1.0 - 0.22 * t)
            start = base + out * 0.025
            curve("SM_Plant_Petiole", [base, start], [0.003, 0.002], M["leaf_indoor"], C_FURN)
            ring = [(0, 0), (0.18, 0.34), (0.45, 0.45), (0.75, 0.30), (1.0, 0)]
            spine = [start + out * (u * length) - up * (0.18 * length * u * u) for u, _ in ring]
            left = [spine[n] + side * (ring[n][1] * length) + up * (0.07 * length) for n in (1, 2, 3)]
            right = [spine[n] - side * (ring[n][1] * length) + up * (0.07 * length) for n in (1, 2, 3)]
            verts = spine + left + right  # 0-4 midrib, 5-7 left edge, 8-10 right edge
            faces = [(0, 1, 5), (1, 2, 6, 5), (2, 3, 7, 6), (3, 4, 7),
                     (0, 8, 1), (1, 8, 9, 2), (2, 9, 10, 3), (3, 10, 4)]
            leaf = new_object("SM_Plant_Leaf", verts, faces, [M["leaf_indoor"]], C_FURN)
            for poly in leaf.data.polygons:
                poly.use_smooth = True


def furniture():
    # kitchen: L-shaped run, sink on the north side, hob moved off the window
    for x0, y0, x1, y1 in ((0.3, 3.3, 0.88, 5.88), (0.88, 5.30, 4.4, 5.88)):
        box("SM_Kitchen_Plinth", x0, y0 + 0.02, x1 - 0.03, y1, 0.0, 0.1, M["backing"])
        box("SM_Kitchen_Base", x0, y0, x1, y1, 0.1, 0.86, M["cab"], bevel=0.004)
    box("SM_Worktop_W", 0.3, 3.3, 0.9, 5.88, 0.86, 0.90, M["stone"], bevel=0.006)
    box("SM_Worktop_N", 0.9, 5.28, 4.4, 5.88, 0.86, 0.90, M["stone"], bevel=0.006)
    for x in (0.9, 1.46, 2.08, 2.72, 3.36, 3.96):
        box("SM_Cab_Gap", x - 0.004, 5.297, x + 0.004, 5.30, 0.12, 0.84, M["backing"])
    for x in (1.18, 1.77, 2.40, 3.04, 3.66, 4.18):
        box("SM_Cab_Handle", x - 0.1, 5.27, x + 0.1, 5.285, 0.76, 0.775, M["steel"], bevel=0.004)
    for y in (3.95, 4.6):
        box("SM_Cab_Gap_W", 0.88, y - 0.004, 0.883, y + 0.004, 0.12, 0.84, M["backing"])
    box("SM_Sink", 2.23, 5.445, 2.575, 5.67, 0.898, 0.903, M["steel"], bevel=0.002)
    cylinder("SM_Tap", 2.40, 5.77, 0.90, 1.18, 0.018, M["steel"])
    box("SM_Tap_Spout", 2.388, 5.60, 2.412, 5.78, 1.155, 1.18, M["steel"], bevel=0.008)
    box("SM_Hob", 3.375, 5.33, 3.945, 5.825, 0.90, 0.91, M["black"], bevel=0.003)
    for x in (3.51, 3.80):
        for y in (5.464, 5.69):
            cylinder("SM_Hob_Ring", x, y, 0.9095, 0.9105, 0.078, M["metal"])
    box("SM_Backsplash", 0.9, 5.868, 4.4, 5.88, 0.90, 1.45, M["stone"])
    for x, r, h in ((1.2, 0.07, 0.22), (1.42, 0.05, 0.15), (4.15, 0.09, 0.1)):
        cylinder("SM_Jar", x, 5.62, 0.90, 0.90 + h, r, M["terracotta"], r_top=r * 0.8)
    # dining
    box("SM_Dining_Top", 4.28, 3.39, 5.76, 4.14, 0.71, 0.75, M["wood"], bevel=0.012)
    legs(4.34, 3.44, 5.70, 4.09, 0, 0.71, 0.055, M["wood"])
    for x in (4.49, 5.11):
        chair(x, 4.02, x + 0.41, 4.46, "n")
        chair(x, 3.06, x + 0.41, 3.50, "s")
    cylinder("SM_Bowl", 5.02, 3.76, 0.75, 0.83, 0.09, M["ceramic"], r_top=0.16)
    cylinder("SM_Pendant_Cord", 5.02, 3.76, 1.95, CEIL_L, 0.006, M["frame"], C_TALL)
    cylinder("SM_Pendant_Shade", 5.02, 3.76, 1.72, 1.96, 0.27, M["terracotta"], C_TALL, r_top=0.07)
    cylinder("SM_Pendant_Glow", 5.02, 3.76, 1.715, 1.725, 0.2, M["lamp"], C_TALL)
    # lounge
    box("SM_Rug", 1.0, 1.05, 3.9, 3.05, 0.001, 0.014, M["rug"], bevel=0.005)
    box("SM_Sofa_Base", 1.28, 0.98, 3.58, 1.82, 0.1, 0.32, M["sofa"], bevel=0.04)
    legs(1.33, 1.02, 3.53, 1.78, 0, 0.11, 0.05, M["wood"])
    box("SM_Sofa_Back", 1.28, 0.96, 3.58, 1.18, 0.3, 0.82, M["sofa"], bevel=0.08)
    for x0 in (1.28, 3.43):
        box("SM_Sofa_Arm", x0, 1.05, x0 + 0.15, 1.82, 0.3, 0.62, M["sofa"], bevel=0.065)
    for x0, x1 in ((1.43, 2.42), (2.44, 3.43)):
        box("SM_Sofa_Seat", x0, 1.17, x1, 1.80, 0.31, 0.47, M["sofa"], bevel=0.065)
        box("SM_Sofa_Cushion", x0 + 0.1, 1.15, x1 - 0.1, 1.32, 0.47, 0.80, M["linen"], bevel=0.075)
    cylinder("SM_Coffee_Top", 2.55, 2.42, 0.36, 0.40, 0.37, M["wood"])
    cylinder("SM_Coffee_Leg", 2.55, 2.42, 0.0, 0.36, 0.09, M["wood"])
    cylinder("SM_Cup", 2.66, 2.38, 0.40, 0.49, 0.04, M["ceramic"])
    box("SM_Sideboard", 6.2, 0.65, 6.7, 1.87, 0.12, 0.74, M["door"], bevel=0.008)
    legs(6.23, 0.68, 6.67, 1.84, 0, 0.13, 0.045, M["frame"])
    for y, c in ((0.85, "sofa"), (0.9, "terracotta"), (0.95, "linen")):
        box("SM_Book", 6.3, y, 6.55, y + 0.045, 0.74, 1.0, M[c], bevel=0.004)
    cylinder("SM_Vase", 6.45, 1.55, 0.74, 1.08, 0.08, M["ceramic"], r_top=0.045)
    pot_plant(6.87, 2.08, 1.35)  # clear of the sideboard and the door opening
    # study / guest room
    desk(0.67, 10.81, 2.39, 11.40)
    chair(1.19, 10.32, 1.71, 10.755, "s")
    box("SM_SofaBed_Base", 0.32, 7.16, 1.18, 9.16, 0.1, 0.34, M["sofa"], bevel=0.04)
    box("SM_SofaBed_Back", 0.31, 7.16, 0.52, 9.16, 0.3, 0.80, M["sofa"], bevel=0.07)
    for a, b in ((7.21, 8.15), (8.17, 9.11)):
        box("SM_SofaBed_Seat", 0.50, a, 1.17, b, 0.33, 0.47, M["sofa"], bevel=0.06)
    box("SM_Book_Shelf", 3.0, 9.4, 3.25, 10.6, 1.4, 1.43, M["wood"])
    # bathroom
    box("SM_Shower_Tray", 3.37, 8.65, 4.27, 9.58, 0.0, 0.04, M["ceramic"], bevel=0.008)
    box("SM_Shower_Screen", 4.26, 8.65, 4.27, 9.58, 0.04, 1.95, M["glass"], C_TALL)
    box("SM_Shower_Screen_Cut", 4.26, 8.65, 4.27, 9.58, 0.04, CUT_H, M["glass"], C_TALLCUT)
    box("SM_Vanity", 4.86, 9.02, 5.47, 9.50, 0.45, 0.80, M["wood"], bevel=0.008)
    box("SM_Basin", 4.93, 9.08, 5.40, 9.43, 0.80, 0.90, M["ceramic"], bevel=0.04)
    box("SM_Mirror", 5.455, 9.0, 5.47, 9.52, 1.15, 1.95, M["steel"], C_TALL)
    box("SM_WC_Tank", 3.37, 7.50, 3.56, 7.94, 0.0, 0.82, M["ceramic"], bevel=0.025)
    cylinder("SM_WC_Bowl", 3.75, 7.72, 0.0, 0.40, 0.14, M["ceramic"], r_top=0.205)
    cylinder("SM_WC_Seat", 3.75, 7.72, 0.40, 0.43, 0.215, M["ceramic"])
    # laundry and hall
    box("SM_Washer", 3.39, 9.72, 4.03, 10.34, 0.0, 0.85, M["ceramic"], bevel=0.03)
    ring = cylinder("SM_Washer_Door", 0, 0, 0.0, 0.025, 0.2, M["black"])
    ring.rotation_euler = (math.radians(-90), 0, 0)
    ring.location = (3.71, 10.34, 0.43)
    box("SM_Laundry_Unit", 4.04, 9.72, 4.70, 10.34, 0.0, 0.85, M["wood"], bevel=0.008)
    wardrobe(7.19, 9.29, 7.79, 11.29, "w", 3)
    # child room
    bed(9.77, 9.31, 10.67, 11.31)
    desk(7.95, 10.82, 9.40, 11.40)
    chair(8.31, 10.36, 8.775, 10.78, "s")
    wardrobe(10.06, 7.33, 10.74, 8.75, "w", 2)
    box("SM_Child_Rug", 8.2, 8.5, 9.7, 9.9, 0.001, 0.012, M["rug"], bevel=0.004)
    for x, y, c in ((8.5, 9.0, "terracotta"), (8.75, 9.25, "blanket"), (9.1, 8.85, "wood")):
        box("SM_Toy_Block", x, y, x + 0.14, y + 0.14, 0.012, 0.152, M[c], bevel=0.015)
    # main bedroom
    bed(11.90, 9.37, 13.52, 11.37)
    for x in (11.39, 13.60):
        box("SM_Nightstand", x, 10.87, x + 0.425, 11.295, 0.1, 0.5, M["wood"], bevel=0.012)
        cylinder("SM_Lamp_Base", x + 0.21, 11.08, 0.5, 0.72, 0.025, M["frame"])
        cylinder("SM_Lamp_Shade", x + 0.21, 11.08, 0.70, 0.90, 0.13, M["linen"], r_top=0.09)
    wardrobe(13.50, 6.02, 14.10, 8.13, "w", 3)
    box("SM_Bed_Rug", 11.4, 8.6, 14.0, 10.4, 0.001, 0.012, M["rug"], bevel=0.004)


# ------------------------------------------------------------------ terrace and site
def site():
    x = 7.6
    while x < 11.69:
        box("SM_Deck_Board", x, 2.1, min(x + 0.15, 11.7), 5.676, DECK - 0.028, DECK, M["deck"], C_EXT, 0.004)
        x += 0.16
    box("SM_Drain", 7.524, 2.1, 7.59, 5.676, DECK - 0.03, DECK - 0.006, M["metal"], C_EXT)
    for y in (2.13, 3.3, 4.5, 5.55):
        box("SM_Joist", 7.55, y, 11.68, y + 0.06, DECK - 0.178, DECK - 0.03, M["backing"], C_EXT)
        for px in (7.65, 9.0, 10.3, 11.55):
            box("SM_Post", px, y, px + 0.09, y + 0.07, GROUND, DECK - 0.178, M["backing"], C_EXT)
    for y in (2.1, 5.62):
        box("SM_Deck_Fascia", 7.55, y, 11.7, y + 0.025, DECK - 0.2, DECK - 0.03, M["deck"], C_EXT, 0.003)
    box("SM_Deck_Fascia_E", 11.675, 2.1, 11.7, 5.66, DECK - 0.2, DECK - 0.03, M["deck"], C_EXT, 0.003)
    # bench
    for k in range(4):
        y = 2.3 + k * 0.115
        box("SM_Bench_Slat", 9.97, y, 11.44, y + 0.095, 0.38, 0.43, M["wood"], C_EXT, 0.01)
    for bx in (10.05, 11.28):
        box("SM_Bench_Leg", bx, 2.32, bx + 0.08, 2.72, DECK, 0.38, M["frame"], C_EXT, 0.008)
    cylinder("SM_Terrace_Pot", 7.95, 5.3, DECK, DECK + 0.42, 0.17, M["terracotta"], C_EXT, r_top=0.24)
    # entrance porch and steps (needed because the floor is 450 mm above ground)
    box("SM_Porch", 5.3, 11.7, 7.5, 12.9, GROUND, DECK, M["tile"], C_EXT, 0.01)
    box("SM_Step_1", 5.3, 12.9, 7.5, 13.2, GROUND, -0.163, M["tile"], C_EXT, 0.01)
    box("SM_Step_2", 5.3, 13.2, 7.5, 13.5, GROUND, -0.306, M["tile"], C_EXT, 0.01)
    box("SM_Canopy", 5.3, 11.7, 7.5, 12.8, 2.45, 2.57, M["metal"], C_ROOF, 0.01)
    box("SM_Path", 5.5, 13.5, 7.3, 22.0, GROUND, GROUND + 0.015, M["gravel"], C_EXT)
    # ground
    s = 150.0
    new_object("SM_Ground", [(-s, -s, GROUND - 0.002), (s, -s, GROUND - 0.002), (s, s, GROUND - 0.002),
                             (-s, s, GROUND - 0.002)], [(0, 1, 2, 3)], [M["lawn"]], C_EXT)
    cylinder("SM_Tree_Bed", TREE[0], TREE[1], GROUND, GROUND + 0.02, 0.75, M["soil"], C_TREE)


def grass():
    clumps = []
    for c in range(8):
        verts, faces = [], []
        for _ in range(45):
            a, r = random.uniform(0, 6.28), math.sqrt(random.random()) * 0.14
            bx, by = r * math.cos(a), r * math.sin(a)
            h, w, t = random.uniform(0.035, 0.095), random.uniform(0.003, 0.006), random.uniform(0, 6.28)
            lx, ly = random.uniform(-0.035, 0.035), random.uniform(-0.035, 0.035)
            n = len(verts)
            verts += [(bx - w * math.cos(t), by - w * math.sin(t), 0), (bx + w * math.cos(t), by + w * math.sin(t), 0),
                      (bx + lx, by + ly, h)]
            faces.append((n, n + 1, n + 2))
        me = bpy.data.meshes.new(f"ME_Grass_{c}")
        me.from_pydata(verts, [], faces)
        me.materials.append(M["grass"])
        clumps.append(me)

    def blocked(x, y):
        if -0.1 < x < 7.65 and -0.1 < y < 11.8 or -0.1 < x < 14.5 and 5.55 < y < 11.8:
            return True
        if 7.4 < x < 11.82 and 1.98 < y < 5.8:
            return True
        if 5.2 < x < 7.6 and 11.7 < y < 22.1:
            return True
        return math.hypot(x - TREE[0], y - TREE[1]) < 0.7

    # face instancing: one small quad per tuft carries its position, turn and size
    quads = {}

    def tuft(px, py, size, tall=False):
        verts, faces = quads.setdefault((random.randrange(len(clumps)), tall), ([], []))
        a, h, n = random.uniform(0, 6.28), size / 2, len(verts)
        for k in range(4):
            t = a + math.pi / 4 + k * math.pi / 2
            verts.append((px + h * math.sqrt(2) * math.cos(t), py + h * math.sqrt(2) * math.sin(t), GROUND - 0.004))
        faces.append((n, n + 1, n + 2, n + 3))

    step = 0.2
    y = -24.0
    while y < 30.0:
        x = -24.0
        while x < 40.0:
            px, py = x + random.uniform(-0.09, 0.09), y + random.uniform(-0.09, 0.09)
            near = -9 < px < 25 and -13 < py < 18
            if not blocked(px, py) and (near or random.random() < 0.4):
                tuft(px, py, random.uniform(0.8, 1.25) * (1.0 if near else 1.5))
            x += step
        y += step
    # ornamental grasses beside the plinth
    beds = [((0.2, -0.35), (0.9, -0.35)), ((4.4, -0.35), (7.2, -0.35)), ((-0.35, 0.3), (-0.35, 3.2)),
            ((14.75, 6.1), (14.75, 11.4)), ((11.95, 5.35), (12.3, 5.35)), ((13.6, 5.35), (14.2, 5.35))]
    for (ax, ay), (bx, by) in beds:
        n = int(math.hypot(bx - ax, by - ay) / 0.09) + 1
        for k in range(n):
            t = k / max(n - 1, 1)
            tuft(ax + (bx - ax) * t + random.gauss(0, 0.07), ay + (by - ay) * t + random.gauss(0, 0.09),
                 random.uniform(0.9, 1.5), tall=True)
    for (k, tall), (verts, faces) in quads.items():
        parent = new_object(f"SM_Grass_Field_{k}_{int(tall)}", verts, faces, [], C_GRASS)
        parent.instance_type = "FACES"
        parent.use_instance_faces_scale = True
        parent.show_instancer_for_render = False
        parent.show_instancer_for_viewport = False
        mesh = clumps[k]
        if tall:
            mesh = mesh.copy()
            for v in mesh.vertices:
                v.co.z *= 3.3
        child = bpy.data.objects.new(f"SM_Grass_Tuft_{k}_{int(tall)}", mesh)
        C_GRASS.objects.link(child)
        child.parent = parent


def curve(name, points, radii, mat, coll):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = 1.0
    cu.bevel_resolution = 4
    cu.use_fill_caps = True
    sp = cu.splines.new("POLY")
    sp.points.add(len(points) - 1)
    for p, co, r in zip(sp.points, points, radii):
        p.co = (co[0], co[1], co[2], 1)
        p.radius = r
    cu.materials.append(mat)
    ob = bpy.data.objects.new(name, cu)
    coll.objects.link(ob)
    return ob


def leaf_cluster(k):
    verts, faces = [], []
    for _ in range(55):
        p = Vector((random.gauss(0, 0.085), random.gauss(0, 0.085), random.gauss(-0.04, 0.12)))
        d = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1.2, 0.3))).normalized()
        side = d.orthogonal().normalized()
        side.rotate(__import__("mathutils").Quaternion(d, random.uniform(0, 6.28)))
        length = random.uniform(0.045, 0.075)
        n = len(verts)
        verts += [p, p + d * length * 0.4 + side * length * 0.38, p + d * length,
                  p + d * length * 0.4 - side * length * 0.38]
        faces.append((n, n + 1, n + 2, n + 3))
    me = bpy.data.meshes.new(f"ME_Leaves_{k}")
    me.from_pydata(verts, [], faces)
    me.materials.append(M["leaf"])
    return me


def birch(coll, base):
    bx, by = base
    trunk = [(bx, by, GROUND), (bx + 0.03, by, 0.9), (bx - 0.02, by + 0.03, 2.3), (bx + 0.05, by, 3.7),
             (bx, by - 0.02, 5.1), (bx + 0.02, by, 6.5)]
    curve("SM_Birch_Trunk", trunk, [0.15, 0.115, 0.095, 0.07, 0.042, 0.012], M["bark"], coll)
    clusters = [leaf_cluster(k) for k in range(6)]

    def leaves(p, scale):
        ob = bpy.data.objects.new("SM_Birch_Leaves", random.choice(clusters))
        ob.location = p
        ob.rotation_euler = (random.uniform(-0.25, 0.25), random.uniform(-0.25, 0.25), random.uniform(0, 6.28))
        ob.scale = (scale,) * 3
        coll.objects.link(ob)

    def along(z):
        for a, b in zip(trunk, trunk[1:]):
            if a[2] <= z <= b[2]:
                t = (z - a[2]) / (b[2] - a[2])
                return Vector(a).lerp(Vector(b), t)
        return Vector(trunk[-1])

    n = 30
    for i in range(n):
        z = 3.0 + 3.35 * i / n
        start = along(z)
        a = i * 2.39996 + random.uniform(-0.3, 0.3)
        reach = 1.35 * math.sin(math.pi * (0.2 + 0.72 * i / n)) * random.uniform(0.75, 1.05)
        out = Vector((math.cos(a), math.sin(a), 0))
        p1 = start + out * reach * 0.45 + Vector((0, 0, reach * 0.42))
        p2 = start + out * reach * 0.8 + Vector((0, 0, reach * 0.52))
        p3 = start + out * reach + Vector((0, 0, reach * 0.28))
        curve("SM_Birch_Branch", [start, p1, p2, p3], [0.032 * (1 - i / n) + 0.012, 0.018, 0.01, 0.004],
              M["bark"] if i < 12 else M["twig"], coll)
        for base_point in (p1, p1.lerp(p2, 0.5), p2, p2.lerp(p3, 0.5), p3):
            for _ in range(3):
                tip = base_point + Vector((random.gauss(0, 0.2), random.gauss(0, 0.2), random.uniform(-0.45, 0.2)))
                curve("SM_Birch_Twig", [base_point, base_point.lerp(tip, 0.5) + Vector((0, 0, 0.06)), tip],
                      [0.006, 0.004, 0.0015], M["twig"], coll)
                leaves(tip, random.uniform(0.75, 1.15))
    for _ in range(24):
        leaves(along(random.uniform(5.3, 6.5)) + Vector((random.gauss(0, 0.22), random.gauss(0, 0.22),
                                                         random.uniform(0, 0.4))), 1.0)


def trees():
    birch(C_TREE, TREE)
    # distant copies share the same data and give the horizon some depth
    spots = []
    for _ in range(60):
        spots.append((random.uniform(-45, 55), random.uniform(27, 48)))
    for _ in range(34):
        spots.append((random.uniform(-48, -17), random.uniform(-25, 30)))
    sources = [o for o in C_TREE.objects if o.name != "SM_Tree_Bed"]
    far = bpy.data.collections.new("ASSET_Far_Birch")
    for ob in sources:
        far.objects.link(ob)
    far.instance_offset = (TREE[0], TREE[1], GROUND)
    for x, y in spots:
        e = bpy.data.objects.new("FAR_Birch", None)
        e.instance_type = "COLLECTION"
        e.instance_collection = far
        e.location = (x, y, GROUND)
        s = random.uniform(0.75, 1.35)
        e.scale = (s * 1.15, s * 1.15, s)
        e.rotation_euler = (0, 0, random.uniform(0, 6.28))
        C_EXT.objects.link(e)


# ------------------------------------------------------------------ light and cameras
def aim(ob, target):
    ob.rotation_euler = (Vector(target) - ob.location).to_track_quat("-Z", "Y").to_euler()


def lighting():
    world = bpy.data.worlds.new("WORLD_Sky")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.elements[0].position, cr.elements[0].color = 0.0, srgb("E6E4DC")
    cr.elements[1].position, cr.elements[1].color = 0.16, srgb("C3D8EA")
    top = cr.elements.new(0.7)
    top.color = srgb("6F9CCF")
    nt.links.new(coord.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], ramp.inputs[0])
    stretch = nt.nodes.new("ShaderNodeMapping")
    stretch.inputs["Scale"].default_value = (1.0, 1.0, 3.5)
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 1.7
    noise.inputs["Detail"].default_value = 9.0
    noise.inputs["Roughness"].default_value = 0.62
    cloud = nt.nodes.new("ShaderNodeMapRange")
    cloud.inputs["From Min"].default_value = 0.48
    cloud.inputs["From Max"].default_value = 0.78
    cloud.inputs["To Max"].default_value = 0.85
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    colour_in = [i for i in mix.inputs if i.type == "RGBA"]
    nt.links.new(coord.outputs["Generated"], stretch.inputs["Vector"])
    nt.links.new(stretch.outputs["Vector"], noise.inputs["Vector"])
    nt.links.new(noise.outputs[0], cloud.inputs["Value"])
    nt.links.new(cloud.outputs["Result"], mix.inputs[0])
    nt.links.new(ramp.outputs["Color"], colour_in[0])
    colour_in[1].default_value = srgb("F7F5F0")
    nt.links.new(next(o for o in mix.outputs if o.type == "RGBA"), bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.85
    nt.links.new(bg.outputs[0], out.inputs["Surface"])

    sun = bpy.data.lights.new("LGT_Sun", "SUN")
    sun.energy = 3.6
    sun.color = (1.0, 0.90, 0.76)
    sun.angle = math.radians(0.8)
    ob = bpy.data.objects.new("LGT_Sun", sun)
    az, el = math.radians(148), math.radians(34)  # clockwise from north: south-south-east
    to_sun = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))
    ob.rotation_euler = (-to_sun).to_track_quat("-Z", "Y").to_euler()
    C_LIGHT.objects.link(ob)

    def area(name, loc, target, w, h, power, color=(1, 0.97, 0.93)):
        light = bpy.data.lights.new(name, "AREA")
        light.shape = "RECTANGLE"
        light.size, light.size_y = w, h
        light.energy = power
        light.color = color
        o = bpy.data.objects.new(name, light)
        o.location = loc
        aim(o, target)
        o.visible_camera = False
        o.visible_glossy = False
        C_INLIGHT.objects.link(o)

    area("LGT_Window_South", (2.6, 0.36, 1.35), (2.6, 3, 1.0), 3.0, 2.0, 70)
    area("LGT_Portal", (7.15, 3.5, 1.3), (4.0, 3.2, 0.8), 2.3, 2.2, 55)
    area("LGT_Window_West", (0.36, 4.35, 1.65), (3, 4.0, 1.0), 1.3, 1.4, 18)
    area("LGT_Ceiling_Fill", (3.6, 2.8, 2.95), (3.6, 2.8, 0), 3.0, 2.5, 22, (1.0, 0.92, 0.82))
    area("LGT_Pendant", (5.02, 3.76, 1.70), (5.02, 3.76, 0), 0.3, 0.3, 14, (1.0, 0.75, 0.48))


def camera(name, loc, target, lens=35.0, shift_y=0.0, level=False, ortho=None):
    cam = bpy.data.cameras.new(name)
    cam.lens = lens
    cam.sensor_width = 36
    cam.shift_y = shift_y
    if ortho:
        cam.type = "ORTHO"
        cam.ortho_scale = ortho
    ob = bpy.data.objects.new(name, cam)
    ob.location = loc
    aim(ob, (target[0], target[1], loc[2]) if level else target)
    C_LIGHT.objects.link(ob)
    return ob


def cameras():
    cams = {}
    cams["courtyard"] = camera("CAM_Courtyard", (17.3, -7.6, 1.45), (8.3, 4.6, 1.45), 31, 0.11, level=True)
    cams["aerial"] = camera("CAM_Aerial", (24.5, -14.5, 15.0), (7.4, 5.4, 0.6), 52)
    cams["interior"] = camera("CAM_Interior", (0.72, 1.98, 1.5), (7.4, 4.15, 1.5), 19, -0.07, level=True)
    el, az = math.radians(58), math.radians(180 - 12)
    centre = Vector((7.2, 6.35, 0.0))
    offset = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el))) * 40
    cams["cutaway"] = camera("CAM_Cutaway", centre + offset, centre, ortho=21.0)
    return cams


# ------------------------------------------------------------------ build
walls("SM_Walls", C_SHELL)
cladding(C_SHELL)
openings(C_OPEN)
walls("SM_Walls_Cut", C_CUT, CUT_H)
cladding(C_CUT, CUT_H)
openings(C_CUT, CUT_H)
roof_and_floor()
furniture()
site()
grass()
trees()
lighting()
CAMS = cameras()

# floor slabs are shared by both views, so they live in their own collection
C_FLOOR = collection("COL_Floors")
for ob in list(C_SHELL.objects):
    if ob.name.startswith(("SM_Floor", "SM_Slab")):
        C_SHELL.objects.unlink(ob)
        C_FLOOR.objects.link(ob)

scene.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
try:
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for dev in prefs.devices:
        dev.use = dev.type == "OPTIX"
    scene.cycles.device = "GPU"
except Exception as exc:
    print("GPU unavailable, using CPU:", exc)
scene.cycles.samples = int(arg("--samples", "192"))
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = 0.015
scene.cycles.use_denoising = True
scene.cycles.transparent_max_bounces = 24
scene.cycles.sample_clamp_indirect = 8.0
scene.render.resolution_x, scene.render.resolution_y = 2400, 1600
scene.render.resolution_percentage = int(arg("--scale", "100"))
scene.render.image_settings.file_format = "PNG"
scene.view_settings.view_transform = "AgX"
for look in ("AgX - Medium High Contrast", "Medium High Contrast"):
    try:
        scene.view_settings.look = look
        break
    except TypeError:
        pass

VIEWS = {  # name: (hidden collections, exposure)
    "courtyard": ((C_CUT, C_TALLCUT, C_INLIGHT), 0.15),
    "aerial": ((C_CUT, C_TALLCUT, C_INLIGHT), 0.05),
    "interior": ((C_CUT, C_TALLCUT), 0.25),
    "cutaway": ((C_SHELL, C_ROOF, C_OPEN, C_TALL, C_TREE, C_INLIGHT), 0.2),
}


def set_view(name):
    hidden, exposure = VIEWS[name]
    for coll in scene.collection.children:
        coll.hide_render = coll in hidden
        layer = bpy.context.view_layer.layer_collection.children[coll.name]
        layer.hide_viewport = coll in hidden
    scene.camera = CAMS[name]
    scene.view_settings.exposure = exposure
    # a higher sun and brighter sky keep the room-by-room view readable
    high = name == "cutaway"
    az, el = math.radians(165 if high else 148), math.radians(58 if high else 34)
    to_sun = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))
    sun_object = scene.objects["LGT_Sun"]
    sun_object.rotation_euler = (-to_sun).to_track_quat("-Z", "Y").to_euler()
    sun_object.data.energy = 2.8 if high else 3.6
    background = next(n for n in scene.world.node_tree.nodes if n.type == "BACKGROUND")
    background.inputs["Strength"].default_value = 1.35 if high else 0.85


set_view("courtyard")
bpy.ops.wm.save_as_mainfile(filepath=str(HERE / "Dom_u_berezy.blend"), compress=True)
tris = sum(len(o.data.polygons) for o in scene.objects if o.type == "MESH")
print("BUILT objects", len(scene.objects), "faces incl. instances", tris)

if "--render" in ARGS:
    import time
    out_dir = Path(arg("--out", str(HERE / "renders")))
    out_dir.mkdir(parents=True, exist_ok=True)
    only = arg("--only", ",".join(VIEWS)).split(",")
    for i, name in enumerate(VIEWS, 1):
        if name not in only:
            continue
        set_view(name)
        scene.render.filepath = str(out_dir / f"{i:02d}_{name}.png")
        t = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"RENDERED {name} in {time.time() - t:.0f} s", flush=True)
