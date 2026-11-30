"""Generate DXF drawings for "Дом у берёзы": furnished plan, section A-A, south elevation.

Model space is 1:1 in millimetres; three A3 layouts hold 1:50 viewports.
Plan geometry comes from Dom_u_berezy.pdf. Heights marked ASSUMED are not in the PDF.
"""
import math
from pathlib import Path

import ezdxf
from ezdxf.enums import TextEntityAlignment as Al

OUT = Path(__file__).with_name("Dom_u_berezy.dxf")

# ------------------------------------------------------------------ source data
OUTER = [(0, 0), (7500, 0), (7500, 5700), (14400, 5700), (14400, 11700), (0, 11700)]
INNER = [(300, 300), (7200, 300), (7200, 6000), (14100, 6000), (14100, 11400), (300, 11400)]

# (x0, y0, x1, y1, opening axis, from, to)
PARTITIONS = [
    (300, 5880, 7200, 6000, "x", 5650, 7050),
    (3250, 6000, 3370, 11400, "y", 6200, 7100),
    (3370, 7200, 5470, 7320, "x", 4460, 5260),
    (3370, 9580, 5470, 9700, None, 0, 0),
    (5470, 7200, 5590, 11400, "y", 10380, 11180),
    (7790, 7200, 7910, 11400, None, 0, 0),
    (5590, 9080, 7790, 9200, "x", 5680, 6580),
    (7910, 7200, 10750, 7320, "x", 8770, 9670),
    (10750, 6000, 10870, 11400, "y", 6180, 7080),
]
# windows: rectangle in the outer wall, mullion axis
WINDOWS = [
    (1050, 0, 4150, 300, "x"),
    (8030, 5700, 10330, 6000, "x"),
    (14100, 7900, 14400, 10100, "y"),
    (650, 11400, 2550, 11700, "x"),
    (8170, 11400, 10070, 11700, "x"),
    (11800, 11400, 13500, 11700, "x"),
    (0, 3650, 300, 5050, "y"),
    (0, 7500, 300, 9200, "y"),
]
PORTAL = (7200, 2300, 7500, 4700)
ENTRY = (5900, 11400, 6900, 11700)
# hinge, open leaf end, closed leaf end
DOORS = [
    ((5900, 11400), (5900, 10400), (6900, 11400)),
    ((5680, 9080), (5680, 8180), (6580, 9080)),
    ((3250, 6200), (2350, 6200), (3250, 7100)),
    ((5260, 7320), (5260, 8120), (4460, 7320)),
    ((5470, 11180), (4670, 11180), (5470, 10380)),
    ((8770, 7320), (8770, 8220), (9670, 7320)),
    ((10870, 6180), (11770, 6180), (10870, 7080)),
]
# number, name, area from the PDF, label position
ROOMS = [
    ("01", "Тамбур", 4.8, (6680, 10080)),
    ("02", "Холл и коридор", 13.0, (6950, 8050)),
    ("03", "Кухня-гостиная", 38.5, (4300, 2400)),
    ("04", "Кабинет / гостевая", 15.9, (2100, 8750)),
    ("05", "Ванная", 4.7, (4150, 8500)),
    ("06", "Постирочная", 3.6, (4250, 10850)),
    ("07", "Детская", 11.6, (9100, 9200)),
    ("08", "Спальня", 17.4, (12300, 8300)),
]
TREE = (13000, 3550)
CUT_Y = 3550

# ------------------------------------------------------------------ document
doc = ezdxf.new("R2018", setup=True)
doc.units = ezdxf.units.MM
doc.header["$MEASUREMENT"] = 1
doc.header["$LTSCALE"] = 15
doc.header["$PSLTSCALE"] = 0
msp = doc.modelspace()
doc.styles.new("ARIAL", dxfattribs={"font": "arial.ttf"})
doc.styles.new("TITLE", dxfattribs={"font": "times.ttf"})

LAYERS = {  # name: (ACI colour, lineweight 1/100 mm)
    "A-WALL": (7, 50), "A-WALL-HATCH": (8, 0), "A-GLAZ": (4, 18), "A-DOOR": (3, 25),
    "A-DOOR-SWING": (3, 9), "A-FURN": (30, 18), "A-TERR": (32, 13), "A-TREE": (94, 13),
    "A-ANNO-TEXT": (7, 18), "A-ANNO-DIMS": (8, 13), "A-ANNO-SYMB": (1, 25),
    "S-CUT": (7, 50), "S-CUT-FINE": (7, 25), "S-HATCH": (8, 9), "S-BEYOND": (8, 18),
    "S-GROUND": (7, 70), "A-SHEET": (7, 25), "A-VPORT": (6, 0),
}
for name, (color, lw) in LAYERS.items():
    layer = doc.layers.new(name, dxfattribs={"color": color, "lineweight": lw})
    if name == "A-VPORT":
        layer.dxf.plot = 0

dimstyle = doc.dimstyles.new("ARCH-50")
for key, value in dict(dimscale=50, dimtxt=2.0, dimtsz=0.9, dimexe=1.0, dimexo=1.0,
                       dimgap=0.5, dimtad=1, dimtih=0, dimtoh=0, dimdec=0, dimzin=8,
                       dimdle=0.8, dimtxsty="ARIAL", dimlwd=13, dimlwe=13).items():
    dimstyle.dxf.set(key, value)


# ------------------------------------------------------------------ helpers
def att(layer, **kw):
    return {"layer": layer, **kw}


def line(a, b, layer, sp=msp, **kw):
    return sp.add_line(a, b, dxfattribs=att(layer, **kw))


def poly(pts, layer, close=False, sp=msp, **kw):
    return sp.add_lwpolyline(pts, close=close, dxfattribs=att(layer, **kw))


def rect(x0, y0, x1, y1, layer, sp=msp, **kw):
    return poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], layer, True, sp, **kw)


def text(s, at, h, layer="A-ANNO-TEXT", align=Al.MIDDLE_CENTER, sp=msp, style="ARIAL", rot=0):
    t = sp.add_text(s, height=h, rotation=rot, dxfattribs=att(layer, style=style))
    t.set_placement(at, align=align)
    return t


def solid(pts, layer, sp=msp):
    h = sp.add_hatch(dxfattribs=att(layer))
    h.paths.add_polyline_path(pts, is_closed=True)
    return h


def hatch(pts, pattern, scale, sp=msp):
    h = sp.add_hatch(dxfattribs=att("S-HATCH"))
    h.set_pattern_fill(pattern, scale=scale)
    h.paths.add_polyline_path(pts, is_closed=True)


def box(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def dim_chain(points, base, angle=0):
    for p, q in zip(points, points[1:]):
        msp.add_linear_dim(base=base, p1=p, p2=q, angle=angle, dimstyle="ARCH-50",
                           dxfattribs=att("A-ANNO-DIMS")).render()


# ------------------------------------------------------------------ rectilinear walls
def inside(pt, pg):
    x, y = pt
    hit = False
    for (ax, ay), (bx, by) in zip(pg, pg[1:] + pg[:1]):
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            hit = not hit
    return hit


def in_rect(pt, r):
    return r[0] < pt[0] < r[2] and r[1] < pt[1] < r[3]


def openings():
    out = []
    for x0, y0, x1, y1, axis, a, b in PARTITIONS:
        if axis == "x":
            out.append((a, y0, b, y1))
        elif axis == "y":
            out.append((x0, a, x1, b))
    out += [w[:4] for w in WINDOWS] + [PORTAL, ENTRY]
    return out


OPEN = openings()
ALL = [(x, y) for x, y in OUTER + INNER]
XS = sorted({x for x, _ in ALL} | {v for r in OPEN + [p[:4] for p in PARTITIONS] for v in (r[0], r[2])})
YS = sorted({y for _, y in ALL} | {v for r in OPEN + [p[:4] for p in PARTITIONS] for v in (r[1], r[3])})


def is_wall(i, j):
    if not (0 <= i < len(XS) - 1 and 0 <= j < len(YS) - 1):
        return False
    c = ((XS[i] + XS[i + 1]) / 2, (YS[j] + YS[j + 1]) / 2)
    return (inside(c, OUTER) and not inside(c, INNER)) or any(in_rect(c, p[:4]) for p in PARTITIONS)


def is_open(i, j):
    c = ((XS[i] + XS[i + 1]) / 2, (YS[j] + YS[j + 1]) / 2)
    return any(in_rect(c, r) for r in OPEN)


def wall_loops():
    cells = {(i, j) for i in range(len(XS) - 1) for j in range(len(YS) - 1)
             if is_wall(i, j) and not is_open(i, j)}
    edges = {}
    for i, j in cells:
        a, b, c, d = (i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)
        for p, q, nb in ((a, b, (i, j - 1)), (b, c, (i + 1, j)), (c, d, (i, j + 1)), (d, a, (i - 1, j))):
            if nb not in cells:
                edges.setdefault(p, []).append(q)
    loops = []
    while edges:
        start = next(iter(edges))
        loop, cur = [start], start
        while True:
            nxt = edges[cur].pop()
            if not edges[cur]:
                del edges[cur]
            if nxt == start:
                break
            loop.append(nxt)
            cur = nxt
        pts = [(XS[i], YS[j]) for i, j in loop]
        keep = [p for k, p in enumerate(pts)
                if not (pts[k - 1][0] == p[0] == pts[(k + 1) % len(pts)][0]
                        or pts[k - 1][1] == p[1] == pts[(k + 1) % len(pts)][1])]
        loops.append(keep)
    return loops


def room_area(seed):
    """Clear floor area (m2) of the space containing seed; thresholds excluded."""
    i = next(k for k in range(len(XS) - 1) if XS[k] <= seed[0] < XS[k + 1])
    j = next(k for k in range(len(YS) - 1) if YS[k] <= seed[1] < YS[k + 1])
    seen, stack, area = set(), [(i, j)], 0
    while stack:
        i, j = stack.pop()
        if (i, j) in seen or not (0 <= i < len(XS) - 1 and 0 <= j < len(YS) - 1):
            continue
        c = ((XS[i] + XS[i + 1]) / 2, (YS[j] + YS[j + 1]) / 2)
        if not inside(c, INNER) or is_wall(i, j) or is_open(i, j):
            continue
        seen.add((i, j))
        area += (XS[i + 1] - XS[i]) * (YS[j + 1] - YS[j])
        stack += [(i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)]
    return area / 1e6


# ------------------------------------------------------------------ furniture blocks
def block(name, bounds, rects=(), circles=(), lines=()):
    """Block drawn from absolute plan coordinates, inserted at its lower-left corner."""
    x0, y0, x1, y1 = bounds
    b = doc.blocks.new(name)
    rect(0, 0, x1 - x0, y1 - y0, "0", b)
    for r in rects:
        rect(r[0] - x0, r[1] - y0, r[2] - x0, r[3] - y0, "0", b)
    for cx, cy, rad in circles:
        b.add_circle((cx - x0, cy - y0), rad, dxfattribs={"layer": "0"})
    for p, q in lines:
        line((p[0] - x0, p[1] - y0), (q[0] - x0, q[1] - y0), "0", b)
    msp.add_blockref(name, (x0, y0), dxfattribs=att("A-FURN"))


def furniture():
    poly([(300, 3300), (900, 3300), (900, 5280), (4400, 5280), (4400, 5880), (300, 5880)],
         "A-FURN", True)
    for x in (900, 1460, 2080, 2720, 3360, 3960):
        line((x, 5280), (x, 5880), "A-FURN")
    block("SINK", (2150, 5370, 2655, 5745), rects=[(2230, 5445, 2575, 5670)])
    # moved off the PDF position: there it sat under the west window
    block("HOB", (3375, 5330, 3945, 5825),
          circles=[(x, y, 78) for x in (3510, 3800) for y in (5464, 5690)])
    block("DINING_TABLE", (4280, 3390, 5760, 4140))
    for name, y0, back in (("CHAIR_N", 4020, 4400), ("CHAIR_S", 3060, 3120)):
        b = doc.blocks.new(name)
        rect(0, 0, 410, 440, "0", b)
        line((0, back - y0), (410, back - y0), "0", b)
        for x in (4490, 5110):
            msp.add_blockref(name, (x, y0), dxfattribs=att("A-FURN"))
    block("SOFA", (1260, 960, 3610, 1820), rects=[(1330, 1000, 3530, 1175), (1300, 1180, 2400, 1745),
          (2430, 1180, 3530, 1745), (1280, 1160, 1395, 1775), (3450, 1160, 3565, 1775)])
    msp.add_circle((2550, 2420), 370, dxfattribs=att("A-FURN"))
    block("SIDEBOARD", (6200, 650, 6700, 1870))
    block("DESK_OFFICE", (670, 10810, 2390, 11400))
    block("CHAIR_OFFICE", (1190, 10320, 1710, 10755))
    block("SOFA_BED", (320, 7160, 1180, 9160), rects=[(355, 7210, 510, 9110),
          (510, 7260, 1130, 8135), (510, 8190, 1130, 9065)])
    block("SHOWER", (3370, 8650, 4270, 9580), lines=[((3370, 8650), (4270, 9580)),
          ((3370, 9580), (4270, 8650))])
    block("BASIN", (4850, 9010, 5470, 9510), rects=[(4950, 9100, 5360, 9400)])
    b = doc.blocks.new("WC")
    rect(0, 0, 190, 440, "0", b)
    b.add_ellipse((365, 220), major_axis=(235, 0), ratio=210 / 235, dxfattribs={"layer": "0"})
    msp.add_blockref("WC", (3370, 7500), dxfattribs=att("A-FURN"))
    block("WASHER", (3390, 9720, 4030, 10340), circles=[(3710, 10030, 200)])
    block("LAUNDRY_UNIT", (4040, 9720, 4700, 10340))
    block("WARDROBE_HALL", (7190, 9290, 7790, 11290), lines=[((7190, 9980), (7790, 9980)),
          ((7190, 10640), (7790, 10640))])
    block("WARDROBE_CHILD", (10060, 7330, 10740, 8750), lines=[((10060, 8040), (10740, 8040))])
    block("BED_CHILD", (9770, 9310, 10670, 11310), rects=[(9825, 9350, 10615, 10750),
          (9870, 10885, 10550, 11205)], lines=[((9825, 10550), (10615, 10550))])
    block("DESK_CHILD", (7950, 10820, 9400, 11400))
    block("CHAIR_CHILD", (8310, 10360, 8775, 10780))
    block("BED_DOUBLE", (11900, 9370, 13520, 11370), rects=[(11955, 9410, 13465, 10810),
          (12000, 10945, 12680, 11265), (12735, 10945, 13415, 11265)],
          lines=[((11955, 10610), (13465, 10610))])
    block("NIGHTSTAND_L", (11390, 10870, 11815, 11295))
    block("NIGHTSTAND_R", (13600, 10870, 14025, 11295))
    block("WARDROBE_MAIN", (13500, 6020, 14100, 8130), lines=[((13500, 6710), (14100, 6710)),
          ((13500, 7410), (14100, 7410))])
    block("BENCH", (9970, 2300, 11440, 2740), lines=[((10030, y), (11380, y)) for y in (2400, 2500, 2600)])


# ------------------------------------------------------------------ plan
def plan():
    loops = wall_loops()
    fill = msp.add_hatch(dxfattribs=att("A-WALL-HATCH"))
    for pts in loops:
        fill.paths.add_polyline_path(pts, is_closed=True)
        poly(pts, "A-WALL", True)

    for x0, y0, x1, y1, axis in WINDOWS:
        rect(x0, y0, x1, y1, "A-GLAZ")
        if axis == "x":
            for d in (120, 180):
                line((x0, y0 + d), (x1, y0 + d), "A-GLAZ")
            line(((x0 + x1) / 2, y0), ((x0 + x1) / 2, y1), "A-GLAZ")
        else:
            for d in (120, 180):
                line((x0 + d, y0), (x0 + d, y1), "A-GLAZ")
            line((x0, (y0 + y1) / 2), (x1, (y0 + y1) / 2), "A-GLAZ")

    rect(*PORTAL, "A-GLAZ")
    rect(7280, 2300, 7320, 3580, "A-DOOR")
    rect(7380, 3420, 7420, 4700, "A-DOOR")
    for y in (11400, 11700):
        line((ENTRY[0], y), (ENTRY[2], y), "A-DOOR-SWING")

    for hinge, open_end, closed_end in DOORS:
        line(hinge, open_end, "A-DOOR", lineweight=35)
        r = math.dist(hinge, open_end)
        a = math.degrees(math.atan2(open_end[1] - hinge[1], open_end[0] - hinge[0]))
        b = math.degrees(math.atan2(closed_end[1] - hinge[1], closed_end[0] - hinge[0]))
        if (b - a) % 360 > 180:
            a, b = b, a
        msp.add_arc(hinge, r, a, b, dxfattribs=att("A-DOOR-SWING"))

    furniture()

    # terrace boards and drainage strip
    rect(7500, 2100, 11700, 5700, "A-TERR")
    for x in range(7600, 11700, 160):
        if 8650 < x < 9350:  # keep the room label clear
            line((x, 2100), (x, 4150), "A-TERR")
            line((x, 4980), (x, 5700), "A-TERR")
        else:
            line((x, 2100), (x, 5700), "A-TERR")

    # birch
    cx, cy = TREE
    crown = []
    for k in range(48):
        a = 2 * math.pi * k / 48
        r = 1500 + 75 * math.sin(7 * a) + 40 * math.cos(11 * a)
        crown.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    poly(crown, "A-TREE", True)
    for deg, r in ((12, 1100), (52, 1050), (102, 1100), (143, 1080), (188, 1050), (235, 1070), (285, 1000), (325, 1100)):
        a = math.radians(deg)
        line((cx, cy), (cx + r * math.cos(a), cy + r * math.sin(a)), "A-TREE")
    msp.add_circle(TREE, 115, dxfattribs=att("A-TREE", lineweight=35))
    text("Берёза", (cx, 1800), 125)

    for num, _, area, (x, y) in ROOMS:
        msp.add_circle((x, y), 200, dxfattribs=att("A-ANNO-TEXT"))
        text(num, (x, y), 130)
        text(f"{area:.1f}".replace(".", ","), (x, y - 360), 125)
    msp.add_circle((9000, 4700), 200, dxfattribs=att("A-ANNO-TEXT"))
    text("Т", (9000, 4700), 130)
    text("15,1", (9000, 4340), 125)

    # dimensions
    dim_chain([(0, 0), (1050, 0), (4150, 0), (7500, 0), (8030, 0), (10330, 0), (14400, 0)], (0, -400))
    dim_chain([(0, 0), (7500, 0), (14400, 0)], (0, -750))
    dim_chain([(0, 0), (14400, 0)], (0, -1100))
    dim_chain([(x, 11700) for x in (0, 650, 2550, 5900, 6900, 8170, 10070, 11800, 13500, 14400)], (0, 12150))
    dim_chain([(0, y) for y in (0, 3650, 5050, 7500, 9200, 11700)], (-400, 0), 90)
    dim_chain([(0, 0), (0, 11700)], (-750, 0), 90)
    dim_chain([(14400, y) for y in (5700, 7900, 10100, 11700)], (14800, 0), 90)
    dim_chain([(7500, y) for y in (0, 2300, 4700, 5700)], (7900, 0), 90)
    dim_chain([(x, 6000) for x in (300, 3250, 3370, 5470, 5590, 7790, 7910, 10750, 10870, 14100)], (0, 6550))

    # entrance and section marks
    line((6400, 12850), (6400, 12480), "A-ANNO-SYMB")
    solid([(6400, 12380), (6340, 12520), (6460, 12520)], "A-ANNO-SYMB")
    text("ВХОД", (6540, 12660), 130, "A-ANNO-SYMB", Al.MIDDLE_LEFT)
    for xa, xb in ((-1080, -820), (14700, 14980)):
        line((xa, CUT_Y), (xb, CUT_Y), "A-ANNO-SYMB", lineweight=70)
        xm = (xa + xb) / 2
        line((xm, CUT_Y), (xm, CUT_Y + 300), "A-ANNO-SYMB")
        solid([(xm, CUT_Y + 420), (xm - 60, CUT_Y + 270), (xm + 60, CUT_Y + 270)], "A-ANNO-SYMB")
        text("А", (xm, CUT_Y + 620), 220, "A-ANNO-SYMB")


# ------------------------------------------------------------------ vertical drawings
# ASSUMED levels (mm); only the 3000 / 2700 clear heights come from the PDF
GROUND, DECK, CEIL_L, CEIL_B = -450, -20, 3000, 2700
ROOF = 350
PARAPET = 200
TOP_L, TOP_B = CEIL_L + ROOF + PARAPET, CEIL_B + ROOF + PARAPET
SILL, HEAD, SILL_LIVING, DOOR_H = 900, 2400, 300, 2100
SY, EY = -15000, -29000  # model-space origins of section and elevation


def level(x, z, oy, label=None, left=False):
    y = oy + z
    d = -1 if left else 1
    solid([(x, y), (x - 80, y + 110), (x + 80, y + 110)], "A-ANNO-DIMS")
    line((x - 140, y), (x + 140, y), "A-ANNO-DIMS")
    poly([(x, y + 110), (x, y + 210), (x + d * 600, y + 210)], "A-ANNO-DIMS")
    s = label or ("±0,000" if z == 0 else f"{z / 1000:+.3f}".replace(".", ","))
    text(s, (x + d * 60, y + 235), 120, align=Al.BOTTOM_RIGHT if left else Al.BOTTOM_LEFT)


def birch(oy):
    cx = TREE[0]
    poly([(cx - 115, oy + GROUND), (cx - 85, oy + 2200), (cx - 45, oy + 5300), (cx, oy + 6300)], "A-TREE", lineweight=35)
    poly([(cx + 115, oy + GROUND), (cx + 80, oy + 2200), (cx + 40, oy + 5300), (cx, oy + 6300)], "A-TREE", lineweight=35)
    for z, w in ((150, 90), (620, 60), (1150, 100), (1700, 55), (2350, 80), (2900, 50), (3600, 60)):
        line((cx - w, oy + z), (cx + w / 3, oy + z + 15), "A-TREE", lineweight=35)
    for z, dx, dz in ((3300, -900, 900), (3800, 950, 800), (4400, -750, 900), (4900, 650, 850)):
        line((cx, oy + z), (cx + dx, oy + z + dz), "A-TREE")
    crown = []
    for k in range(64):
        a = 2 * math.pi * k / 64
        f = 1 + 0.07 * math.sin(9 * a) + 0.04 * math.cos(13 * a)
        crown.append((cx + 1400 * f * math.cos(a), oy + 5200 + 1650 * f * math.sin(a)))
    poly(crown, "A-TREE", True)


def window(x0, x1, z0, z1, oy):
    rect(x0, oy + z0, x1, oy + z1, "S-BEYOND", lineweight=35)
    m = (x0 + x1) / 2
    for a, b in ((x0, m), (m, x1)):
        rect(a + 60, oy + z0 + 60, b - 60, oy + z1 - 60, "A-GLAZ")
    line((x0 - 60, oy + z0), (x1 + 60, oy + z0), "S-BEYOND")


def split_h(x0, x1, y, layer, gap=(TREE[0] - 115, TREE[0] + 115)):
    """Horizontal line interrupted where the trunk passes in front of it."""
    line((x0, y), (gap[0], y), layer)
    line((gap[1], y), (x1, y), layer)


def ground(x0, x1, y):
    line((x0, y), (x1, y), "S-GROUND")
    x = x0 + 100
    while x < x1 - 100:
        line((x, y - 30), (x - 120, y - 170), "S-HATCH")
        x += 220


def section():
    o = SY

    def cut(pts, pattern="ANSI31", scale=18):
        poly(pts, "S-CUT", True)
        hatch(pts, pattern, scale)

    def b(x0, z0, x1, z1):
        return box(x0, o + z0, x1, o + z1)

    # foundations (depth to be designed), floor and fill
    for x in (0, 7200):
        cut(b(x, -1100, x + 300, -300), "AR-CONC", 0.8)
        poly([(x - 60, o - 1100), (x + 110, o - 1100), (x + 135, o - 1160), (x + 165, o - 1040),
              (x + 190, o - 1100), (x + 360, o - 1100)], "S-CUT-FINE")
    cut(b(300, -300, 7200, -180), "AR-CONC", 0.7)
    cut(b(300, -180, 7200, -80), "ANSI37", 20)
    cut(b(300, -80, 7200, 0), "ANSI31", 8)
    hatch(b(300, -450, 7200, -300), "AR-SAND", 1.0)
    line((300, o + GROUND), (7200, o + GROUND), "S-CUT-FINE")
    # west wall, east lintel, parapets and roof
    cut(b(0, -300, 300, TOP_L))
    cut(b(7200, -300, 7500, 0), "AR-CONC", 0.8)
    cut(b(7200, HEAD, 7500, TOP_L))
    cut(b(300, CEIL_L, 7200, CEIL_L + 200), "AR-CONC", 0.8)
    cut(b(300, CEIL_L + 200, 7200, CEIL_L + ROOF), "ANSI37", 25)
    for x0, x1 in ((-40, 340), (7160, 7540)):
        rect(x0, o + TOP_L, x1, o + TOP_L + 40, "S-CUT-FINE")
    # sliding door: both leaves overlap at the cut line
    for x in (7280, 7380):
        for z0, z1 in ((0, 80), (HEAD - 80, HEAD)):
            cut(b(x, z0, x + 40, z1), "ANSI31", 4)
        for dx in (14, 26):
            line((x + dx, o + 80), (x + dx, o + HEAD - 80), "A-GLAZ")
    # west worktop is cut
    poly(b(300, 0, 880, 860), "S-CUT-FINE", True)
    cut(b(300, 860, 900, 900), "ANSI31", 4)
    rect(3375, o + 900, 3945, o + 915, "S-BEYOND")
    # kitchen run and hall opening beyond
    rect(900, o + 100, 4400, o + 860, "S-BEYOND")
    rect(900, o + 860, 4400, o + 900, "S-BEYOND")
    for x in (1460, 2080, 2720, 3360, 3960):
        line((x, o + 100), (x, o + 860), "S-BEYOND")
    poly([(2400, o + 900), (2400, o + 1160), (2540, o + 1160), (2540, o + 1100)], "S-BEYOND")
    poly([(5650, o), (5650, o + DOOR_H), (7050, o + DOOR_H), (7050, o)], "S-BEYOND")
    # dining table cut, chairs beyond
    for x0 in (4490, 5110):
        for x in (x0 + 20, x0 + 360):
            rect(x, o, x + 30, o + 450, "S-BEYOND")
        rect(x0, o + 450, x0 + 410, o + 490, "S-BEYOND")
        rect(x0 + 20, o + 760, x0 + 390, o + 860, "S-BEYOND")
        for x in (x0 + 20, x0 + 360):
            rect(x, o + 490, x + 30, o + 760, "S-BEYOND")
    cut(b(4280, 710, 5760, 750), "ANSI31", 4)
    for x in (4340, 5640):
        rect(x, o, x + 60, o + 710, "S-BEYOND")
    # terrace: drain grating, boards across the cut, joist, posts and pads
    cut(b(7500, DECK - 28, 7590, DECK), "ANSI31", 3)
    for x in range(7600, 11700, 160):
        cut(b(x, DECK - 28, min(x + 150, 11700), DECK), "ANSI31", 3)
    rect(7600, o + DECK - 178, 11700, o + DECK - 28, "S-BEYOND")
    for x in (7650, 9000, 10300, 11550):
        rect(x, o + GROUND + 60, x + 100, o + DECK - 178, "S-BEYOND")
        rect(x - 80, o + GROUND, x + 180, o + GROUND + 60, "S-BEYOND")
    # bedroom wing beyond
    for x in (7500, 14400):
        line((x, o + (DECK if x == 7500 else GROUND)), (x, o + TOP_B), "S-BEYOND")
    for z in (TOP_B - 60, TOP_B):
        split_h(7500, 14400, o + z, "S-BEYOND")
    split_h(11700, 14400, o, "S-BEYOND")
    window(8030, 10330, SILL, HEAD, o)
    for x in range(7500, 11400, 200):  # hidden ceiling line, explicit dashes
        line((x, o + CEIL_B), (x + 130, o + CEIL_B), "S-BEYOND")
    text("потолок спального крыла +2,700 (за фасадом)", (7650, o + CEIL_B + 100), 110, align=Al.BOTTOM_LEFT)
    birch(o)
    ground(-950, 0, o + GROUND)
    ground(7500, 15050, o + GROUND)

    text("Кухня-гостиная", (2100, o + 2300), 160)
    text("Терраса", (9600, o + 450), 160)
    text("Берёза", (14000, o + 1200), 140)
    text("порог в уровень, водоотводный лоток", (7750, o - 820), 110, align=Al.MIDDLE_LEFT)
    poly([(7545, o - 60), (7545, o - 820), (7700, o - 820)], "A-ANNO-DIMS")

    level(-320, TOP_L, o, left=True)
    level(-320, CEIL_L, o, left=True)
    level(-320, 0, o, left=True)
    level(-320, GROUND, o, left=True)
    level(6300, 0, o)
    level(8600, DECK, o)
    level(14550, TOP_B, o)
    level(11900, GROUND, o)

    dim_chain([(x, o - 1100) for x in (0, 300, 7200, 7500)] + [(11700, o + GROUND), (13000, o + GROUND)], (0, o - 1500))
    dim_chain([(0, o - 1100), (7500, o - 1100), (14400, o + GROUND)], (0, o - 1900))
    dim_chain([(3700, o), (3700, o + CEIL_L)], (3700, o), 90)
    dim_chain([(7200, o), (7200, o + HEAD), (7200, o + CEIL_L)], (6850, o), 90)


def elevation():
    o = EY
    # living wing (front plane)
    rect(0, o + GROUND, 7500, o + TOP_L, "S-CUT-FINE")
    line((0, o + TOP_L - 60), (7500, o + TOP_L - 60), "S-BEYOND")
    line((0, o), (7500, o), "S-BEYOND")
    window(1050, 4150, SILL_LIVING, HEAD, o)
    # bedroom wing in the depth of the courtyard
    line((14400, o + GROUND), (14400, o + TOP_B), "S-BEYOND")
    for z in (TOP_B - 60, TOP_B):
        split_h(7500, 14400, o + z, "S-BEYOND")
    split_h(11700, 14400, o, "S-BEYOND")
    window(8030, 10330, SILL, HEAD, o)
    # terrace edge and bench in front of the corridor glazing
    rect(7500, o + DECK - 28, 11700, o + DECK, "S-CUT-FINE")
    rect(7500, o + DECK - 178, 11700, o + DECK - 28, "S-BEYOND")
    for x in (7650, 9000, 10300, 11550):
        rect(x, o + GROUND, x + 100, o + DECK - 178, "S-BEYOND")
    rect(9970, o + 380, 11440, o + 430, "A-FURN")
    for x in (10050, 11300):
        rect(x, o + DECK, x + 60, o + 380, "A-FURN")
    birch(o)
    ground(-950, 15050, o + GROUND)

    level(-320, TOP_L, o, left=True)
    level(-320, HEAD, o, left=True)
    level(-320, SILL_LIVING, o, left=True)
    level(-320, GROUND, o, left=True)
    level(14550, TOP_B, o)
    level(6300, 0, o)
    dim_chain([(x, o + GROUND) for x in (0, 1050, 4150, 7500, 8030, 10330, 11700, 14400)], (0, o - 950))
    dim_chain([(x, o + GROUND) for x in (0, 7500, 14400)], (0, o - 1350))


# ------------------------------------------------------------------ A3 sheets (paper mm)
def sheet(name, number, subtitle, view_center):
    lay = doc.layouts.new(name)
    lay.page_setup(size=(420, 297), margins=(0, 0, 0, 0), units="mm")
    rect(5, 5, 415, 292, "A-SHEET", lay)
    line((332, 5), (332, 292), "A-SHEET", lay)

    def t(s, x, y, h, align=Al.BOTTOM_LEFT, style="ARIAL"):
        text(s, (x, y), h, "A-SHEET", align, lay, style)

    t("Дом у берёзы", 337, 278, 8, style="TITLE")
    t("Жилой дом / Семей", 337, 270, 3)
    line((332, 265), (415, 265), "A-SHEET", lay)
    t(subtitle, 337, 257, 3.5)
    line((332, 35), (415, 35), "A-SHEET", lay)
    t("Эскизный проект", 337, 27, 3)
    t("А3 • М 1:50 • размеры в мм", 337, 19, 3)
    t(f"Лист {number} / 3", 337, 11, 3)
    # graphic scale bar, 1 m = 20 mm
    for k in range(3):
        pts = box(337 + 20 * k, 44, 357 + 20 * k, 46)
        poly(pts, "A-SHEET", True, lay)
        if k != 1:
            solid(pts, "A-SHEET", lay)
    for k in range(4):
        t(f"{k}" + (" м" if k == 3 else ""), 337 + 20 * k, 39, 2.2, Al.BOTTOM_CENTER)
    vp = lay.add_viewport(center=(168.5, 148.5), size=(323, 285), view_center_point=view_center,
                          view_height=285 * 50, dxfattribs={"layer": "A-VPORT"})
    vp.dxf.flags = vp.dxf.flags | 16384  # lock the display so zooming keeps the scale
    return lay, t


def notes(t, y, rows, h=2.8, step=6):
    for row in rows:
        t(row, 337, y, h)
        y -= step
    return y


def sheets():
    lay, t = sheet("01_План", 1, "План с мебелью", (6975, 5875))
    t("Экспликация", 337, 244, 3)
    t("м²", 410, 244, 3, Al.BOTTOM_RIGHT)
    y = 241
    rows = [(n, name, a) for n, name, a, _ in ROOMS] + [("Т", "Терраса", 15.1)]
    for n, name, a in rows:
        line((337, y), (410, y), "A-SHEET", lay, lineweight=9)
        t(n, 337, y - 6, 2.8)
        t(name, 346, y - 6, 2.8)
        t(f"{a:.1f}".replace(".", ","), 410, y - 6, 2.8, Al.BOTTOM_RIGHT)
        y -= 9
    line((337, y), (410, y), "A-SHEET", lay)
    t("Комнаты и холл", 337, y - 8, 3.2)
    t("109,6", 410, y - 8, 3.2, Al.BOTTOM_RIGHT)
    notes(t, y - 15, ["По внутренним граням,", "без террасы и порогов."], 2.4, 4.5)
    t("Север", 337, 88, 3)
    line((344, 57), (344, 80), "A-SHEET", lay)
    solid([(344, 84), (341.8, 77), (346.2, 77)], "A-SHEET", lay)

    lay, t = sheet("02_Разрез_А-А", 2, "Разрез А–А", (7075, SY + 2400))
    notes(t, 244, ["Линия разреза: Y = 3550.", "Взгляд на север.",
                   "Чистая высота: столовая 3000,", "спальни 2700.", "",
                   "Приняты условно:", "• земля −0,450;", "• настил −0,020;",
                   "• покрытие плоское, 350;", "• высота портала 2400;",
                   "• высота проёма в холл 2100;", "• окна: верх 2400, низ 900;",
                   "• фундамент — по расчёту."])

    lay, t = sheet("03_Фасад_Юг", 3, "Южный фасад", (7075, EY + 2400))
    notes(t, 244, ["Большое окно гостиной и", "остекление коридора",
                   "в глубине двора.", "", "Приняты условно:",
                   "• окно гостиной: 300–2400;", "• окно коридора: 900–2400;",
                   "• парапеты +3,550 и +3,250."])
    doc.layouts.delete("Layout1")


if __name__ == "__main__":
    for num, name, area, seed in ROOMS:
        got = room_area(seed)
        flag = "OK" if round(got, 1) == area else "MISMATCH"
        print(f"{num} {name}: geometry {got:.3f} / PDF {area} {flag}")
    print(f"total {sum(room_area(r[3]) for r in ROOMS):.3f}")
    plan()
    section()
    elevation()
    sheets()
    auditor = doc.audit()
    print("audit errors:", len(auditor.errors), "fixes:", len(auditor.fixes))
    doc.saveas(OUT)
    print("saved", OUT.name)
