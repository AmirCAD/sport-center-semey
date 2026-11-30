"""Спортивно-общественный центр: сетка осей, планы двух этажей (DXF, A1, 1:100),
предпросмотр и задание на проектирование (PDF). Все размеры в мм.
Учебный эскиз: нормы, нагрузки и сечения не проверены.
"""
import math
from pathlib import Path

import ezdxf
from ezdxf.enums import TextEntityAlignment as Al

HERE = Path(__file__).parent
XAX = {str(i + 1): i * 6000 for i in range(9)}
YAX = {"А": 0, "Б": 4800, "В": 12000, "Г": 12900, "Д": 18900, "Е": 24900, "Ж": 30900, "И": 36900, "К": 42900}
LENGTH = 48000
FLOOR_H = 3600
SHEETS = 2
STAIR_WINDOW = (8300, 9500)  # upper floor, in both end walls
HALL = (-350, 12125, 48350, 43250)  # clear inner contour of the hall

# name, x0, x1, y0, y1 (wall centre lines)
FLOOR1 = [
    ("Тепловой пункт и электрощитовая", 0, 6000, 0, 4800),
    ("Администрация", 6000, 12000, 0, 4800),
    ("Гардероб", 12000, 18000, 0, 4800),
    ("Вестибюль и ресепшен", 18000, 30000, 0, 4800),
    ("Тамбур", 19200, 22800, 0, 2400),
    ("Пост охраны", 30000, 32700, 0, 2400),
    ("Лифт", 30000, 32700, 2400, 4800),
    ("Санузел мужской", 32700, 36000, 0, 4800),
    ("Санузел женский", 36000, 39000, 0, 4800),
    ("Санузел универсальный (МГН)", 39000, 41700, 0, 4800),
    ("Комната персонала", 41700, 48000, 0, 4800),
    ("Коридор", 0, 48000, 4800, 6900),
    ("Лестничная клетка 1", 0, 6000, 6900, 12000),
    ("Раздевалка 1", 6000, 11400, 6900, 12000),
    ("Санузел раздевалки 1", 11400, 14400, 6900, 9000),
    ("Душевая 1", 11400, 14400, 9000, 12000),
    ("Душевая 2", 14400, 17400, 9000, 12000),
    ("Санузел раздевалки 2", 14400, 17400, 6900, 9000),
    ("Раздевалка 2", 17400, 22800, 6900, 12000),
    ("Тренерская и судейская", 22800, 26400, 6900, 12000),
    ("Проход в спортзал", 26400, 29700, 6900, 12000),
    ("Инвентарная", 29700, 36000, 6900, 12000),
    ("Медицинский кабинет", 36000, 39000, 6900, 12000),
    ("Техническое помещение", 39000, 42000, 6900, 12000),
    ("Лестничная клетка 2", 42000, 48000, 6900, 12000),
]
FLOOR2 = [
    ("Венткамера", 0, 6000, 0, 4800),
    ("Раздевалка фитнеса мужская", 6000, 12000, 0, 4800),
    ("Раздевалка фитнеса женская", 12000, 18000, 0, 4800),
    ("Кафе", 18000, 30000, 0, 4800),
    ("Кладовая кафе", 30000, 32700, 0, 2400),
    ("Лифт", 30000, 32700, 2400, 4800),
    ("Санузел мужской", 32700, 36000, 0, 4800),
    ("Санузел женский", 36000, 39000, 0, 4800),
    ("Санузел универсальный (МГН)", 39000, 41700, 0, 4800),
    ("Офис", 41700, 48000, 0, 4800),
    ("Коридор", 0, 48000, 4800, 6900),
    ("Лестничная клетка 1", 0, 6000, 6900, 12000),
    ("Тренажёрный зал", 6000, 22800, 6900, 12000),
    ("Галерея зрителей", 22800, 31800, 6900, 12000),
    ("Зал групповых занятий", 31800, 42000, 6900, 12000),
    ("Лестничная клетка 2", 42000, 48000, 6900, 12000),
]
# door: (wall axis, wall coordinate, from, to, swing sign, leaves); axis "h" = wall along X
STAIR_DOORS = [("h", 6900, 200, 1300, 1, 1), ("h", 6900, 46700, 47800, 1, 1)]
SHARED = STAIR_DOORS + [
    ("h", 4800, 30800, 31900, 0, 0),  # lift
    ("h", 4800, 33800, 34700, -1, 1), ("h", 4800, 36900, 37800, -1, 1),
    ("h", 4800, 39800, 40800, 1, 1),  # accessible WC opens outwards
    ("h", 4800, 43000, 44000, -1, 1), ("h", 4800, 4400, 5400, -1, 1),
    ("v", 30000, 800, 1700, 1, 1),
]
DOORS1 = SHARED + [
    ("h", 4800, 10400, 11400, -1, 1), ("h", 4800, 12500, 13400, -1, 1), ("v", 18000, 800, 3800, 0, 0),
    ("h", 6900, 7000, 8000, 1, 1), ("h", 6900, 20500, 21500, 1, 1), ("h", 6900, 24600, 25500, 1, 1),
    ("h", 6900, 27000, 29000, 1, 2), ("h", 6900, 31000, 32400, 1, 2), ("h", 6900, 36600, 37600, 1, 1),
    ("h", 6900, 39800, 40700, 1, 1),
    ("h", 12000, 7000, 8000, 1, 1), ("h", 12000, 20500, 21500, 1, 1), ("h", 12000, 24600, 25500, 1, 1),
    ("h", 12000, 27000, 29000, 1, 2), ("h", 12000, 31000, 33400, 1, 2), ("h", 12000, 36600, 37600, 1, 1),
    ("v", 11400, 7500, 8300, 1, 1), ("v", 11400, 9800, 10600, 1, 1),
    ("v", 17400, 7500, 8300, -1, 1), ("v", 17400, 9800, 10600, -1, 1),
    ("h", 0, 20100, 21900, -1, 2), ("h", 2400, 20100, 21900, -1, 2),
    ("v", 0, 8300, 9500, -1, 1), ("v", 48000, 8300, 9500, 1, 1),
]
DOORS2 = SHARED + [
    ("h", 4800, 10400, 11300, -1, 1), ("h", 4800, 12700, 13600, -1, 1), ("h", 4800, 20400, 28800, 0, 0),
    ("h", 6900, 8000, 9400, 1, 2), ("h", 6900, 20000, 21400, 1, 2), ("h", 6900, 24500, 29500, 0, 0),
    ("h", 6900, 33000, 34400, 1, 2),
]
WIN1 = [(1500, 4500), (7500, 10500), (13500, 16500), (25500, 28500), (30700, 32100), (33600, 35100),
        (36800, 38300), (39700, 41100), (43500, 46500)]
WIN2 = [(1500, 4500), (7500, 10500), (13500, 16500), (19500, 22500), (25500, 28500), (30700, 32100),
        (33600, 35100), (36800, 38300), (39700, 41100), (43500, 46500)]
INNER_WIN2 = [(7000, 11500), (12500, 17500), (18500, 22000), (23300, 23700), (24300, 29700),
              (30300, 31500), (32500, 35500), (36500, 41500)]  # glazing towards the hall
HALL_EXITS = [(15000, 16800), (33000, 34800)]


# ------------------------------------------------------------------ geometry
def half(axis, c):
    return 125 if axis == "x" and c in (6000, 42000) else 75


def net(room):
    """Clear rectangle of a room from its wall centre lines."""
    name, x0, x1, y0, y1 = room
    if name == "Лифт":
        return x0 + 100, y0 + 100, x1 - 100, y1 - 100
    a = x0 if x0 == 0 else x0 + half("x", x0)
    c = x1 if x1 == LENGTH else x1 - half("x", x1)
    b = y0 if y0 == 0 else y0 + 75
    d = 11875 if y1 == 12000 else y1 - 75
    return a, b, c, d


def area(room, rooms):
    a, b, c, d = net(room)
    s = (c - a) * (d - b)
    if room[0] == "Вестибюль и ресепшен":
        t = next(r for r in rooms if r[0] == "Тамбур")
        s -= (t[2] - t[1] + 150) * (t[4] + 75)
    return s / 1e6


def numbered(rooms, base):
    return [(base + i, r[0], area(r, rooms), r) for i, r in enumerate(rooms)]


HALL_AREA = (HALL[2] - HALL[0]) * (HALL[3] - HALL[1]) / 1e6
LIST1 = [(101, "Спортивный зал", HALL_AREA, None)] + numbered(FLOOR1, 102)
LIST2 = numbered(FLOOR2, 201)
# lift shafts and stairs on floor 2 are not counted as usable floor area twice
TOTAL1 = sum(a for _, n, a, _ in LIST1 if n != "Лифт")
TOTAL2 = sum(a for _, n, a, _ in LIST2 if n != "Лифт")
FOOTPRINT = (48900 * 12575 + 49100 * (43450 - 12125)) / 1e6


def door_rect(d):
    axis, c, a, b = d[:4]
    t = 600 if c in (0, LENGTH) and axis == "v" or c == 0 else 260
    return (a, c - t, b, c + t) if axis == "h" else (c - t, a, c + t, b)


# ------------------------------------------------------------------ drawing helpers
doc = ezdxf.new("R2018", setup=True)
doc.units = ezdxf.units.MM
doc.header["$MEASUREMENT"] = 1
doc.header["$LTSCALE"] = 500
doc.header["$PSLTSCALE"] = 0
msp = doc.modelspace()
doc.styles.new("ARIAL", dxfattribs={"font": "arial.ttf"})
for name, color, lw in (("A-AXIS", 1, 9), ("A-WALL", 7, 35), ("A-WALL-HATCH", 8, 0), ("S-COLS", 7, 35),
                        ("S-BRACE", 6, 35), ("A-GLAZ", 4, 18), ("A-DOOR", 3, 18), ("A-STAIR", 8, 13),
                        ("A-SPORT", 30, 25), ("A-SPORT-2", 8, 13), ("A-TEXT", 7, 18), ("A-DIMS", 8, 13),
                        ("A-SHEET", 7, 25), ("A-VPORT", 6, 0), ("F1", 7, 18), ("F2", 7, 18)):
    layer = doc.layers.new(name, dxfattribs={"color": color, "lineweight": lw})
    if name == "A-VPORT":
        layer.dxf.plot = 0
ds = doc.dimstyles.new("ARCH-100")
for key, value in dict(dimscale=100, dimtxt=2.5, dimtsz=1.0, dimexe=1.0, dimexo=1.0, dimgap=0.6, dimtad=1,
                       dimtih=0, dimtoh=0, dimdec=0, dimzin=8, dimtxsty="ARIAL", dimlwd=13,
                       dimlwe=13).items():
    ds.dxf.set(key, value)


def line(a, b, layer, sp=msp, **kw):
    return sp.add_line(a, b, dxfattribs={"layer": layer, **kw})


def poly(pts, layer, close=True, sp=msp):
    return sp.add_lwpolyline(pts, close=close, dxfattribs={"layer": layer})


def rect(x0, y0, x1, y1, layer, sp=msp):
    return poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], layer, True, sp)


def text(s, at, h, layer="A-TEXT", align=Al.MIDDLE_CENTER, sp=msp, rot=0):
    t = sp.add_text(s, height=h, rotation=rot, dxfattribs={"layer": layer, "style": "ARIAL"})
    t.set_placement(at, align=align)


def wall_loops(solid_rects, holes):
    """Outline loops of (union of solid_rects) minus holes, for rectilinear geometry."""
    xs = sorted({v for r in solid_rects + holes for v in (r[0], r[2])})
    ys = sorted({v for r in solid_rects + holes for v in (r[1], r[3])})

    def hit(r, x, y):
        return r[0] < x < r[2] and r[1] < y < r[3]

    cells = set()
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            x, y = (xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2
            if any(hit(r, x, y) for r in solid_rects) and not any(hit(r, x, y) for r in holes):
                cells.add((i, j))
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
        loops.append([(xs[i], ys[j]) for i, j in loop])
    return loops


# ------------------------------------------------------------------ plan elements
def walls(ox, rooms, doors, windows, ground):
    solids = [(-450, -450, 48450, 12125), (-550, 12125, -350, 43450), (48350, 12125, 48550, 43450),
              (-550, 43250, 48550, 43450)]
    holes = [net(r) for r in rooms]
    corridor = next(r for r in rooms if r[0] == "Коридор")
    for r in rooms:
        if r[0] == "Вестибюль и ресепшен":  # open to the corridor
            holes.append((r[1] + 75, 4700, r[2] - 75, corridor[3] + 80))
    holes += [door_rect(d) for d in doors]
    holes += [(a, -460, b, 10) for a, b in windows]
    holes += [(-460, 5200, 10, 6500), (47990, 5200, 48460, 6500)]
    if ground:
        holes += [(a, 43240, b, 43460) for a, b in HALL_EXITS]
    else:
        holes += [(a, 11870, b, 12130) for a, b in INNER_WIN2]
        holes += [(x0 - 10, STAIR_WINDOW[0], x1 + 10, STAIR_WINDOW[1]) for x0, x1 in ((-450, 0), (48000, 48450))]
    tambour = [r for r in rooms if r[0] == "Тамбур"]
    extra = []
    for _, x0, x1, y0, y1 in tambour:
        extra = [(x0 - 75, 0, x0 + 75, y1 + 75), (x1 - 75, 0, x1 + 75, y1 + 75), (x0 - 75, y1 - 75, x1 + 75, y1 + 75)]
    loops = wall_loops(solids, holes)
    if extra:
        loops += wall_loops(extra, [door_rect(d) for d in doors])
    for pts in loops:
        shifted = [(x, y + ox) for x, y in pts]
        poly(shifted, "A-WALL")
    h = msp.add_hatch(dxfattribs={"layer": "A-WALL-HATCH"})
    for pts in loops:
        h.paths.add_polyline_path([(x, y + ox) for x, y in pts], is_closed=True)
    # glazing
    for a, b in windows:
        for y in (-450, -260, -190, 0):
            line((a, y + ox), (b, y + ox), "A-GLAZ")
    for x0, x1 in ((-450, 0), (48000, 48450)):
        for x in (x0, (x0 + x1) / 2, x1):
            line((x, 5200 + ox), (x, 6500 + ox), "A-GLAZ")
            if not ground:
                line((x, STAIR_WINDOW[0] + ox), (x, STAIR_WINDOW[1] + ox), "A-GLAZ")
    if ground:
        for k in range(1, 8):
            a, b = k * 6000 + 900, (k + 1) * 6000 - 900
            if not any(a < e[1] and e[0] < b for e in HALL_EXITS):
                for y in (43250, 43350, 43450):
                    line((a, y + ox), (b, y + ox), "A-GLAZ")
    else:
        for a, b in INNER_WIN2:
            for y in (11875, 12000, 12125):
                line((a, y + ox), (b, y + ox), "A-GLAZ")


def swing(hinge, leaf_end, closed_end):
    line(hinge, leaf_end, "A-DOOR")
    r = math.dist(hinge, leaf_end)
    a = math.degrees(math.atan2(leaf_end[1] - hinge[1], leaf_end[0] - hinge[0]))
    b = math.degrees(math.atan2(closed_end[1] - hinge[1], closed_end[0] - hinge[0]))
    if (b - a) % 360 > 180:
        a, b = b, a
    msp.add_arc(hinge, r, a, b, dxfattribs={"layer": "A-DOOR"})


def doors_draw(ox, doors, ground):
    for axis, c, a, b, s, leaves in doors:
        if not leaves:
            continue
        # leaf sits on the wall face on the side it opens to
        if axis == "h":
            face = {0: 0 if s > 0 else -450, 12000: 12000 + s * 125}.get(c, c + s * 75)
        else:
            face = {0: -450, LENGTH: 48450}.get(c, c + s * 75)
        w = (b - a) / leaves
        for k, (h0, end) in enumerate(((a, a + w), (b, b - w))[:leaves]):
            if axis == "h":
                swing((h0, face + ox), (h0, face + s * w + ox), (end, face + ox))
            else:
                swing((face, h0 + ox), (face + s * w, h0 + ox), (face, end + ox))
    if ground:
        for a, b in HALL_EXITS:
            w = (b - a) / 2
            for h0, end in ((a, a + w), (b, b - w)):
                swing((h0, 43450 + ox), (h0, 43450 + w + ox), (end, 43450 + ox))


def stair(ox, mirrored):
    def mx(x):
        return LENGTH - x if mirrored else x

    for y0 in (7700, 9600):
        for k in range(12):
            x = mx(1400 + 280 * k)
            line((x, y0 + ox), (x, y0 + 1500 + ox), "A-STAIR")
        for y in (y0, y0 + 1500):
            line((mx(1400), y + ox), (mx(4480), y + ox), "A-STAIR")
    line((mx(1500), 8450 + ox), (mx(4300), 8450 + ox), "A-STAIR")
    tip, back = mx(4300), mx(4000)
    poly([(back, 8550 + ox), (tip, 8450 + ox), (back, 8350 + ox)], "A-STAIR", False)


def columns(ox, ground):
    def solid(pts):
        poly(pts, "S-COLS")
        h = msp.add_hatch(color=7, dxfattribs={"layer": "S-COLS"})
        h.paths.add_polyline_path(pts, is_closed=True)

    for x in XAX.values():
        for y in (0, 4800, 12000):
            solid([(x - 200, y - 200 + ox), (x + 200, y - 200 + ox), (x + 200, y + 200 + ox), (x - 200, y + 200 + ox)])
        for y in (12900, 42900):  # frame columns, web in the frame plane
            pts = [(-133, -377), (133, -377), (133, -359), (7, -359), (7, 359), (133, 359), (133, 377),
                   (-133, 377), (-133, 359), (-7, 359), (-7, -359), (-133, -359)]
            solid([(x + px, y + py + ox) for px, py in pts])
    for x in (0, LENGTH):  # gable posts
        for y in (18900, 24900, 30900, 36900):
            pts = [(-165, -80), (-143, -80), (-143, -5), (143, -5), (143, -80), (165, -80), (165, 80),
                   (143, 80), (143, 5), (-143, 5), (-143, 80), (-165, 80)]
            solid([(x + px, y + py + ox) for px, py in pts])
    for x0 in (0, 42000):  # wall bracing bays
        for y in (13150, 42650):
            line((x0 + 300, y - 120 + ox), (x0 + 5700, y + 120 + ox), "S-BRACE")
            line((x0 + 300, y + 120 + ox), (x0 + 5700, y - 120 + ox), "S-BRACE")
            text("связи", (x0 + 3000, y + (450 if y < 20000 else -450) + ox), 220, "S-BRACE")


def courts(ox):
    cx, cy = 24000, (HALL[1] + HALL[3]) / 2 + ox
    rect(cx - 14000, cy - 7500, cx + 14000, cy + 7500, "A-SPORT")
    line((cx, cy - 7500), (cx, cy + 7500), "A-SPORT")
    msp.add_circle((cx, cy), 1800, dxfattribs={"layer": "A-SPORT"})
    for s in (-1, 1):
        base = cx + s * 14000
        rect(min(base, base - s * 5800), cy - 2450, max(base, base - s * 5800), cy + 2450, "A-SPORT")
        msp.add_circle((base - s * 5800, cy), 1800, dxfattribs={"layer": "A-SPORT"})
        basket = base - s * 1575
        msp.add_circle((basket, cy), 225, dxfattribs={"layer": "A-SPORT"})
        t = math.degrees(math.asin(6600 / 6750))
        msp.add_arc((basket, cy), 6750, *((180 - t, 180 + t) if s > 0 else (-t, t)), dxfattribs={"layer": "A-SPORT"})
        for y in (cy - 6600, cy + 6600):
            line((base, y), (basket - s * 6750 * math.cos(math.radians(t)), y), "A-SPORT")
    for x in (8500, 24000, 39500):  # three transverse volleyball training courts
        rect(x - 4500, cy - 9000, x + 4500, cy + 9000, "A-SPORT-2")
        line((x - 5000, cy), (x + 5000, cy), "A-SPORT-2")
    text("Баскетбол 28 × 15 м", (cx, cy - 6900), 350)
    text("Волейбол 3 × (18 × 9 м), тренировочные площадки", (cx, cy + 9500), 300)


def grid(ox):
    for n, x in XAX.items():
        line((x, -3900 + ox), (x, 44700 + ox), "A-AXIS", linetype="DASHDOT")
        for y in (-4300, 45100):
            msp.add_circle((x, y + ox), 400, dxfattribs={"layer": "A-AXIS"})
            text(n, (x, y + ox), 400)
    for n, y in YAX.items():
        line((-3200, y + ox), (49700, y + ox), "A-AXIS", linetype="DASHDOT")
        for x in (-3600, 50100):
            # В and Г are only 900 apart: shift their bubbles so they do not collide
            shift = -150 if n == "В" else 150 if n == "Г" else 0
            msp.add_circle((x, y + shift + ox), 400, dxfattribs={"layer": "A-AXIS"})
            text(n, (x, y + shift + ox), 400)

    def chain(points, base, angle):
        for p, q in zip(points, points[1:]):
            msp.add_linear_dim(base=base, p1=p, p2=q, angle=angle, dimstyle="ARCH-100",
                               dxfattribs={"layer": "A-DIMS"}).render()

    chain([(x, -450 + ox) for x in XAX.values()], (0, -2300 + ox), 0)
    chain([(0, -450 + ox), (LENGTH, -450 + ox)], (0, -3200 + ox), 0)
    chain([(-550, y + ox) for y in YAX.values()], (-1500, ox), 90)
    chain([(-550, ox), (-550, 42900 + ox)], (-2400, ox), 90)


def labels(ox, items):
    for num, name, a, room in items:
        if room is None:
            x, y = 4500, 39800
        else:
            x0, y0, x1, y1 = net(room)
            x, y = (x0 + x1) / 2, (y0 + y1) / 2
            if name == "Вестибюль и ресепшен":
                x, y = 26500, 2500
            if name == "Коридор":
                x = 16000
            if name.startswith("Лестничная"):
                x, y = (5180 if x < 24000 else LENGTH - 5180), 9350
        msp.add_circle((x, y + 260 + ox), 380, dxfattribs={"layer": "A-TEXT"})
        text(str(num), (x, y + 260 + ox), 270)
        text(f"{a:.1f}".replace(".", ","), (x, y - 400 + ox), 260)


OY2 = -70000


def plans():
    for ox, rooms, doors, windows, items, ground in (
            (0, FLOOR1, DOORS1, WIN1, LIST1, True), (OY2, FLOOR2, DOORS2, WIN2, LIST2, False)):
        grid(ox)
        walls(ox, rooms, doors, windows, ground)
        doors_draw(ox, doors, ground)
        stair(ox, False)
        stair(ox, True)
        columns(ox, ground)
        lift = net(next(r for r in rooms if r[0] == "Лифт"))
        rect(lift[0] + 150, lift[1] + 150 + ox, lift[2] - 150, lift[3] - 150 + ox, "A-STAIR")
        line((lift[0] + 150, lift[1] + 150 + ox), (lift[2] - 150, lift[3] - 150 + ox), "A-STAIR")
        labels(ox, items)
        if ground:
            courts(ox)
            y = -1750 + ox
            line((21600, y), (21600, y + 340), "S-BRACE")
            poly([(21480, y + 180), (21600, y + 380), (21720, y + 180)], "S-BRACE", False)
            text("ГЛАВНЫЙ ВХОД", (22300, -1150 + ox), 300, "S-BRACE", Al.MIDDLE_LEFT)
        else:
            centre = ((HALL[0] + HALL[2]) / 2, (HALL[1] + HALL[3]) / 2)
            for corner in ((HALL[0], HALL[1]), (HALL[2], HALL[1]), (HALL[2], HALL[3]), (HALL[0], HALL[3])):
                stop = [corner[k] + 0.7 * (centre[k] - corner[k]) for k in (0, 1)]
                line((corner[0], corner[1] + ox), (stop[0], stop[1] + ox), "A-SPORT-2")
            text("Второй свет спортивного зала", (24000, 27700 + ox), 600)


def sheet(name, subtitle, number, ox, items, total):
    lay = doc.layouts.new(name)
    lay.page_setup(size=(841, 594), margins=(0, 0, 0, 0), units="mm")
    rect(5, 5, 836, 589, "A-SHEET", lay)
    line((625, 5), (625, 589), "A-SHEET", lay)

    def t(s, x, y, h, align=Al.BOTTOM_LEFT):
        text(s, (x, y), h, "A-SHEET", align, lay)

    t("Спортивно-общественный центр", 633, 570, 8.5)
    t("Семей • учебный эскизный проект", 633, 558, 4.5)
    line((625, 550), (836, 550), "A-SHEET", lay)
    t(subtitle, 633, 537, 6)
    t("Экспликация помещений", 633, 522, 4)
    t("м²", 828, 522, 4, Al.BOTTOM_RIGHT)
    y = 517
    for num, room_name, a, _ in items:
        line((633, y), (828, y), "A-SHEET", lay, lineweight=9)
        t(str(num), 633, y - 8, 3.4)
        t(room_name, 648, y - 8, 3.4)
        t(f"{a:.1f}".replace(".", ","), 828, y - 8, 3.4, Al.BOTTOM_RIGHT)
        y -= 11
    line((633, y), (828, y), "A-SHEET", lay)
    t("Итого по этажу (без шахты лифта)", 633, y - 10, 3.8)
    t(f"{total:.1f}".replace(".", ","), 828, y - 10, 3.8, Al.BOTTOM_RIGHT)
    for k, s in enumerate(("Площади по внутренним граням стен,", "колонны не вычтены.",
                           "Нормы, эвакуация и сечения не проверены.")):
        t(s, 633, y - 22 - 7 * k, 3.2)
    line((625, 40), (836, 40), "A-SHEET", lay)
    t("М 1:100 • формат А1 • размеры в мм", 633, 27, 3.8)
    t(f"Этап 1: сетка осей и планировка • лист {number} / {SHEETS}", 633, 14, 3.8)
    vp = lay.add_viewport(center=(315, 297), size=(612, 576), view_center_point=(23250, 20750 + ox),
                          view_height=57600, dxfattribs={"layer": "A-VPORT"})
    vp.dxf.flags = vp.dxf.flags | 16384


# ------------------------------------------------------------------ outputs
def preview():
    import pymupdf
    from ezdxf.addons.drawing import Frontend, RenderContext, layout, pymupdf as backend_mod
    from ezdxf.addons.drawing.config import BackgroundPolicy, ColorPolicy, Configuration
    from ezdxf.math import BoundingBox2d

    pdf = pymupdf.open()
    for name in ("01_План_1_этажа", "02_План_2_этажа"):
        backend = backend_mod.PyMuPdfBackend()
        config = Configuration(background_policy=BackgroundPolicy.WHITE, color_policy=ColorPolicy.BLACK)
        Frontend(RenderContext(doc), backend, config=config).draw_layout(doc.layouts.get(name))
        data = backend.get_pdf_bytes(layout.Page(841, 594, layout.Units.mm),
                                     settings=layout.Settings(fit_page=False, scale=1),
                                     render_box=BoundingBox2d([(0, 0), (841, 594)]))
        pdf.insert_pdf(pymupdf.open("pdf", data))
    pdf.save(HERE / "Sportcentr_plany_preview.pdf")


def brief():
    import pymupdf

    def f(v):
        return f"{v:,.0f}".replace(",", " ")

    def table(rows, head):
        out = "<table><tr>" + "".join(f"<th>{h}</th>" for h in head) + "</tr>"
        for r in rows:
            out += "<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>"
        return out + "</table>"

    rooms = [(n, name, f"{a:.1f}".replace(".", ",")) for n, name, a, _ in LIST1 + LIST2]
    html = f"""
<h1>Задание на проектирование</h1>
<p>Спортивно-общественный центр в г. Семей. Учебный проект, стадия «эскиз».
Значения ниже приняты предварительно.</p>
<h2>1. Назначение</h2>
<p>Тренировки и любительские соревнования (баскетбол, волейбол), фитнес, групповые занятия, кафе.
Здание доступно для маломобильных групп населения (МГН).</p>
<h2>2. Основные показатели</h2>
{table([("Спортивный зал, оси 1–9 / Г–К", "48,0 × 30,0 м"), ("Блок помещений, оси 1–9 / А–В", "48,0 × 12,0 м, 2 этажа"),
        ("Площадь застройки (по наружному контуру)", f"{f(FOOTPRINT)} м²"),
        ("Площадь помещений 1 этажа с залом", f"{f(TOTAL1)} м²"), ("Площадь помещений 2 этажа", f"{f(TOTAL2)} м²"),
        ("Всего", f"{f(TOTAL1 + TOTAL2)} м²"), ("Высота этажа блока", "3,6 м"),
        ("Чистая высота зала", "не менее 7,0 м"), ("Высота рамы до карниза (ориентир)", "около 8,2 м"),
        ("Уклон кровли зала", "6°")], ("Показатель", "Значение"))}
<h2>3. Конструктивная схема</h2>
<p><b>Зал:</b> стальные однопролётные рамы пролётом 30 м, шаг 6 м, базы шарнирные (предварительно).
Вертикальные связи в крайних шагах 1–2 и 8–9. Фахверковые стойки по торцам с шагом 6 м.
Стены и кровля из сэндвич-панелей.</p>
<p><b>Блок:</b> монолитный железобетонный каркас, колонны 400 × 400 мм (ориентир), пролёты 4,8 и 7,2 м,
шаг 6 м. Между блоком и залом принят разрыв осей В–Г 900 мм под деформационный шов.</p>
<h2>4. Что проверить до следующего этапа</h2>
<ul>
<li>Участок: границы, подъезды, ориентация по сторонам света, инженерные сети.</li>
<li>Инженерно-геологические условия и глубина промерзания.</li>
<li>Снеговой и ветровой районы, расчётная температура, сейсмичность площадки.</li>
<li>Расчётная вместимость зала, кафе и тренажёрного зала.</li>
<li>Действующие СН РК и СП РК (включая СП РК EN): общественные здания, спортивные сооружения,
пожарная безопасность и эвакуация, доступность для МГН, теплозащита.</li>
<li>Эвакуация: ширина путей и дверей, расстояния до выходов, противопожарные преграды между залом и блоком.</li>
<li>Тренажёрный зал глубиной около 5 м: достаточно ли этого под выбранное оборудование.</li>
<li>Выход из раздевалок в зал и разделение «чистых» и «грязных» потоков.</li>
</ul>
<h2>5. Состав следующих этапов</h2>
<p>Генплан; фасады и разрезы; схемы каркаса, связей и фундаментов; нагрузки и расчёт рамы, балки и колонны;
узлы; 3D-модель и визуализации.</p>
<h2>6. Состав помещений</h2>
{table(rooms, ("№", "Помещение", "м²"))}
"""
    css = """body{font-family:sans-serif;font-size:10pt;line-height:1.35}
h1{font-size:18pt;margin:0 0 6pt} h2{font-size:12.5pt;margin:12pt 0 4pt}
table{width:100%;border-collapse:collapse} th{text-align:left;border-bottom:1pt solid #333;padding:2pt 4pt}
td{border-bottom:0.4pt solid #bbb;padding:2pt 4pt}"""
    story = pymupdf.Story(html=html, user_css=css)
    writer = pymupdf.DocumentWriter(str(HERE / "Sportcentr_zadanie.pdf"))
    page = pymupdf.paper_rect("a4")
    more = 1
    while more:
        device = writer.begin_page(page)
        more, _ = story.place(page + (56, 48, -42, -48))
        story.draw(device)
        writer.end_page()
    writer.close()


def check():
    problems = []
    for rooms, doors, windows in ((FLOOR1, DOORS1, WIN1), (FLOOR2, DOORS2, WIN2)):
        for i, a in enumerate(rooms):
            for b in rooms[i + 1:]:
                if "Тамбур" in (a[0], b[0]):
                    continue
                if a[1] < b[2] and b[1] < a[2] and a[3] < b[4] and b[3] < a[4]:
                    problems.append(f"overlap {a[0]} / {b[0]}")
        for axis, c, a, b, s, leaves in doors:  # doors must clear the columns
            if not leaves:
                continue
            cols = [(x, 200) for x in XAX.values()] if axis == "h" and c in (0, 4800, 12000) else \
                [(y, 200) for y in (0, 4800, 12000)] if axis == "v" and c in XAX.values() else []
            problems += [f"door {axis} {c} {a}-{b} hits column {p}" for p, h in cols if a < p + h and p - h < b]
        for a, b in windows:
            problems += [f"window {a}-{b} hits column {x}" for x in XAX.values() if a < x + 200 and x - 200 < b]
    return problems


if __name__ == "__main__":
    # drawings are issued by build_views.py; this entry point writes the design brief only
    print("checks:", check() or "no overlaps, doors and windows clear the columns")
    brief()
    print(f"floor1 {TOTAL1:.1f} floor2 {TOTAL2:.1f} total {TOTAL1 + TOTAL2:.1f} hall {HALL_AREA:.1f} footprint {FOOTPRINT:.1f}")
