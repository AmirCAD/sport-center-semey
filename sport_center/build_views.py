"""Этап 2: разрезы 1–1, 2–2 и четыре фасада. Собирает общий DXF вместе с планами.
Плановая геометрия берётся из build_sport.py. Высоты и сечения предварительные.
"""
import math

from ezdxf.enums import TextEntityAlignment as Al

import build_sport as bs
from build_sport import HERE, msp, line, poly, rect, text

bs.SHEETS = 5
GROUND = -150
TAN = math.tan(math.radians(6))
EAVES, Y_G, Y_K, RIDGE_Y = 8200, 12900, 42900, 27900  # column/rafter intersection level
RAFTER, HAUNCH, HAUNCH_L, COL = 600, 585, 3000, 754
ROOF_IN, ROOF_OUT = 460, 660  # above the rafter centre line: purlin top, panel top
PARAPET, SLAB2, ROOF_B = 8100, 3600, 7200
SILL, HEAD = 900, 2700
HALL_SILL, HALL_HEAD = 4500, 6500
SEC_X, SEC_Y = 21000, 30000


def rc(y):
    """Rafter centre line level at plan position y."""
    return EAVES + (min(y - Y_G, Y_K - y)) * TAN


def roof_top(y):
    return rc(y) + ROOF_OUT


CLEAR = rc(Y_G + COL / 2) - RAFTER / 2 - HAUNCH

for name, color, lw in (("V-CUT", 7, 50), ("V-HATCH", 8, 9), ("V-VIEW", 7, 18), ("V-FINE", 8, 9),
                        ("V-HIDDEN", 8, 9), ("V-GROUND", 7, 70), ("V-GLAZ", 4, 18), ("V-ANNO", 7, 13)):
    bs.doc.layers.new(name, dxfattribs={"color": color, "lineweight": lw})


class View:
    """Draws one section or elevation in (u, z) coordinates at a model-space offset."""

    def __init__(self, ox, oz):
        self.ox, self.oz = ox, oz

    def p(self, u, z):
        return u + self.ox, z + self.oz

    def line(self, a, b, layer="V-VIEW"):
        line(self.p(*a), self.p(*b), layer)

    def poly(self, pts, layer="V-VIEW", close=True):
        poly([self.p(*q) for q in pts], layer, close)

    def box(self, u0, z0, u1, z1, layer="V-VIEW"):
        if u1 - u0 > 1 and z1 - z0 > 1:
            self.poly([(u0, z0), (u1, z0), (u1, z1), (u0, z1)], layer)

    def cut(self, pts, pattern="ANSI31", scale=40):
        self.poly(pts, "V-CUT")
        h = msp.add_hatch(dxfattribs={"layer": "V-HATCH"})
        if pattern:
            h.set_pattern_fill(pattern, scale=scale)
        h.paths.add_polyline_path([self.p(*q) for q in pts], is_closed=True)

    def cbox(self, u0, z0, u1, z1, pattern="ANSI31", scale=40):
        if u1 - u0 > 1 and z1 - z0 > 1:
            self.cut([(u0, z0), (u1, z0), (u1, z1), (u0, z1)], pattern, scale)

    def text(self, s, u, z, h=300, align=Al.MIDDLE_CENTER, layer="V-ANNO"):
        text(s, self.p(u, z), h, layer, align)

    def level(self, u, z, left=False):
        d, k = (-1 if left else 1), (-1 if z < 0 else 1)
        h = msp.add_hatch(dxfattribs={"layer": "V-ANNO"})
        h.paths.add_polyline_path([self.p(u, z), self.p(u - 130, z + k * 190), self.p(u + 130, z + k * 190)],
                                  is_closed=True)
        self.line((u - 260, z), (u + 260, z), "V-ANNO")
        self.poly([(u, z + k * 190), (u, z + k * 330), (u + d * 1500, z + k * 330)], "V-ANNO", False)
        s = "±0,000" if z == 0 else f"{z / 1000:+.3f}".replace(".", ",")
        align = (Al.BOTTOM_RIGHT if left else Al.BOTTOM_LEFT) if k > 0 else (Al.TOP_RIGHT if left else Al.TOP_LEFT)
        self.text(s, u + d * 120, z + k * 390, 250, align)

    def axes(self, items, z=-3900, dims=True):
        for name, u in items:
            self.line((u, z + 400), (u, -3380), "V-FINE")
            msp.add_circle(self.p(u, z), 400, dxfattribs={"layer": "A-AXIS"})
            self.text(name, u, z, 380)
        if dims:
            us = [u for _, u in items]
            for base, points in ((-2750, us), (-3250, [us[0], us[-1]]))[:2 if len(us) > 2 else 1]:
                for a, b in zip(points, points[1:]):
                    msp.add_linear_dim(base=self.p(0, base), p1=self.p(a, -2400), p2=self.p(b, -2400),
                                       dimstyle="ARCH-100", dxfattribs={"layer": "A-DIMS"}).render()

    def ground(self, u0, u1):
        self.line((u0, GROUND), (u1, GROUND), "V-GROUND")
        u = u0 + 200
        while u < u1 - 100:
            self.line((u, GROUND - 60), (u - 260, GROUND - 340), "V-FINE")
            u += 450

    def person(self, u, z=0):
        msp.add_circle(self.p(u, z + 1620), 120, dxfattribs={"layer": "V-FINE"})
        self.poly([(u, z + 1500), (u, z + 850), (u - 200, z)], "V-FINE", False)
        self.line((u, z + 850), (u + 200, z), "V-FINE")
        self.poly([(u - 300, z + 950), (u, z + 1350), (u + 300, z + 950)], "V-FINE", False)

    def window(self, u0, u1, z0, z1, mullion=1100):
        self.box(u0, z0, u1, z1, "V-VIEW")
        n = max(1, round((u1 - u0) / mullion))
        w = (u1 - u0) / n
        for k in range(n):
            self.box(u0 + k * w + 70, z0 + 70, u0 + (k + 1) * w - 70, z1 - 70, "V-GLAZ")
        self.line((u0 - 80, z0), (u1 + 80, z0))


def footing(v, u, cut=False):
    """Indicative pad foundation; depth is to be designed."""
    layer = "V-CUT" if cut else "V-HIDDEN"
    pts = [(u - 250, -300), (u - 250, -1500), (u - 800, -1500), (u - 800, -1950), (u + 800, -1950),
           (u + 800, -1500), (u + 250, -1500), (u + 250, -300)]
    if cut:
        v.cut(pts, "AR-CONC", 2.5)
        return
    for a, b in zip(pts, pts[1:]):  # explicit dashes: beyond the section plane
        length = math.dist(a, b)
        d = 0
        while d < length:
            e = min(d + 150, length)
            v.line(tuple(a[k] + (b[k] - a[k]) * d / length for k in (0, 1)),
                   tuple(a[k] + (b[k] - a[k]) * e / length for k in (0, 1)), layer)
            d += 240


# ------------------------------------------------------------------ section 1-1 (across, looking west)
def section_across(v):
    mid = lambda a, b: (a + b) / 2
    # ground floor build-up and grade beams
    v.cbox(0, -300, 43250, -60, "AR-CONC", 2.0)
    v.cbox(0, -60, 43250, 0, "ANSI31", 12)
    for a, b in ((-450, 0), (11875, 12125), (43250, 43450)):
        v.cbox(a, -800, b, -300 if a >= 0 else GROUND, "AR-CONC", 2.0)
    for y in (0, 4800, 12000, 12900, 42900):
        footing(v, y)
    # south wall: door below, cafe window above
    for z0, z1 in ((2400, SLAB2 + SILL), (SLAB2 + HEAD, PARAPET)):
        v.cbox(-450, z0, 0, z1)
    v.box(-480, PARAPET, 30, PARAPET + 80, "V-CUT")
    for z0, z1 in ((0, 2400), (SLAB2 + SILL, SLAB2 + HEAD)):
        for u in (-260, -190):
            v.line((u, z0), (u, z1), "V-GLAZ")
    # tambour, partitions and the wall to the hall, each cut through a door or window
    v.cbox(2325, 2400, 2475, SLAB2 - 250)
    for z0 in (0, SLAB2):
        v.cbox(6825, z0 + 2100, 6975, (SLAB2 if z0 == 0 else ROOF_B) - 250)
    v.cbox(11875, 2100, 12125, SLAB2 - 500)
    v.cbox(11875, SLAB2, 12125, SLAB2 + SILL)
    v.cbox(11875, SLAB2 + HEAD, 12125, ROOF_B - 500)
    v.cbox(11875, ROOF_B, 12125, PARAPET)
    for u in (11970, 12030):
        v.line((u, SLAB2 + SILL), (u, SLAB2 + HEAD), "V-GLAZ")
    for u in (2400, 6900, 12000):
        for z0 in ((0,) if u == 2400 else (0, SLAB2) if u == 6900 else (0,)):
            v.line((u, z0), (u, z0 + (2400 if u == 2400 else 2100)), "V-FINE")
    # slabs and beams
    v.cbox(0, SLAB2 - 250, 11875, SLAB2 - 50, "AR-CONC", 2.0)
    v.cbox(0, SLAB2 - 50, 11875, SLAB2, "ANSI31", 12)
    v.cbox(0, ROOF_B - 250, 11875, ROOF_B, "AR-CONC", 2.0)
    v.cbox(0, ROOF_B, 11875, ROOF_B + 300, "ANSI37", 50)
    for z in (SLAB2, ROOF_B):
        for a, b in ((4650, 4950), (11875, 12125)):
            v.cbox(a, z - (500 if z else 0), b, z - 250, "AR-CONC", 2.0)
    # columns beyond
    for y in (0, 4800, 12000):
        for z0, z1 in ((0, SLAB2 - 500), (SLAB2, ROOF_B - 500)):
            v.box(max(y - 200, 0), z0, min(y + 200, 11875), z1, "V-VIEW")
    # steel frame beyond (axis 4)
    inner_s, inner_n = Y_G + COL / 2, Y_K - COL / 2
    for y, inner in ((Y_G, inner_s), (Y_K, inner_n)):
        v.box(y - COL / 2, 0, y + COL / 2, rc(inner) + RAFTER / 2, "V-VIEW")
    ys = (inner_s, RIDGE_Y, inner_n)
    for off in (RAFTER / 2, -RAFTER / 2):
        v.poly([(y, rc(y) + off) for y in ys], "V-VIEW", False)
    for y, sign in ((inner_s, 1), (inner_n, -1)):
        end = y + sign * HAUNCH_L
        v.poly([(y, rc(y) - RAFTER / 2), (y, rc(y) - RAFTER / 2 - HAUNCH), (end, rc(end) - RAFTER / 2)],
               "V-VIEW", False)
    v.poly([(RIDGE_Y - 1200, rc(RIDGE_Y - 1200) - RAFTER / 2), (RIDGE_Y, rc(RIDGE_Y) - RAFTER / 2 - 300),
            (RIDGE_Y + 1200, rc(RIDGE_Y + 1200) - RAFTER / 2)], "V-VIEW", False)
    for y in (18900, 24900, 30900, 36900):  # gable posts in the far wall
        v.line((y, 0), (y, rc(y) - RAFTER / 2), "V-FINE")
    # purlins and roof panel, cut
    y = 13100
    while y < 43000:
        v.cbox(y - 40, rc(y) + RAFTER / 2, y + 40, rc(y) + ROOF_IN, None)
        y += 1800
    south, north = 12125, 43450
    top = [(south, roof_top(south)), (RIDGE_Y, roof_top(RIDGE_Y)), (north, roof_top(north))]
    v.cut(top + [(u, z - (ROOF_OUT - ROOF_IN)) for u, z in reversed(top)], "ANSI37", 50)
    v.cbox(12125, PARAPET - 600, 12325, roof_top(south) - 200, "ANSI37", 50)
    # north wall cut through the high window
    for z0, z1 in ((GROUND, HALL_SILL), (HALL_HEAD, roof_top(north) - 200)):
        v.cbox(43250, z0, north, z1, "ANSI37", 50)
    for u in (43320, 43380):
        v.line((u, HALL_SILL), (u, HALL_HEAD), "V-GLAZ")
    # basketball backboard beyond
    cy = mid(bs.HALL[1], bs.HALL[3])
    v.box(cy - 900, 2900, cy + 900, 3950, "V-VIEW")
    v.box(cy - 300, 3050, cy + 300, 3500, "V-FINE")
    v.box(cy - 225, 3020, cy + 225, 3060, "V-VIEW")
    v.box(cy - 80, 0, cy + 80, 2900, "V-FINE")
    for u, z in ((1300, 0), (5800, 0), (9000, 0), (2800, SLAB2), (9600, SLAB2), (20500, 0), (34500, 0)):
        v.person(u, z)
    for s, u, z in (("Тамбур", 1200, 2900), ("Вестибюль", 3600, 2700), ("Коридор", 5850, 2300),
                    ("Раздевалка", 9400, 2500), ("Кафе", 2400, SLAB2 + 2700), ("Коридор", 5850, SLAB2 + 2300),
                    ("Тренажёрный зал", 9400, SLAB2 + 2500)):
        v.text(s, u, z, 250)
    v.text("Спортивный зал", 22000, 5600, 500)
    msp.add_linear_dim(base=v.p(14200, 0), p1=v.p(13900, 0), p2=v.p(inner_s, CLEAR), angle=90,
                       dimstyle="ARCH-100", dxfattribs={"layer": "A-DIMS"}).render()
    msp.add_linear_dim(base=v.p(11200, 0), p1=v.p(11200, 0), p2=v.p(11200, SLAB2), angle=90,
                       dimstyle="ARCH-100", dxfattribs={"layer": "A-DIMS"}).render()
    v.ground(-3600, -450)
    v.ground(43450, 46800)
    for z in (GROUND, 0, SLAB2, ROOF_B, PARAPET):
        v.level(-1100, z, True)
    for u, z in ((44700, GROUND), (44700, HALL_SILL), (44700, HALL_HEAD), (44700, round(roof_top(north)))):
        v.level(u, z)
    v.level(RIDGE_Y, round(roof_top(RIDGE_Y)))
    v.axes([("А", 0), ("Б", 4800), ("В", 12000), ("Г", 12900), ("К", 42900)])
    v.text("Разрез 1–1", 22000, 12300, 800)


# ------------------------------------------------------------------ section 2-2 (along the hall, looking south)
def section_along(v):
    U = lambda x: bs.LENGTH - x
    cut_z = rc(SEC_Y)
    top = cut_z + ROOF_OUT
    south_top = roof_top(12125)
    v.cbox(-350, -300, 48350, -60, "AR-CONC", 2.0)
    v.cbox(-350, -60, 48350, 0, "ANSI31", 12)
    for a, b in ((-550, -350), (48350, 48550)):
        v.cbox(a, GROUND, b, top - 200, "ANSI37", 50)
        v.cbox(a, -800, b, -300, "AR-CONC", 2.0)
    v.cbox(-550, top - 200, 48550, top, "ANSI37", 50)
    v.line((-350, cut_z + ROOF_IN), (48350, cut_z + ROOF_IN), "V-VIEW")
    # block wall seen beyond, with doors below and glazing above
    v.line((-350, PARAPET), (48350, PARAPET), "V-FINE")
    v.line((-350, south_top - 200), (48350, south_top - 200), "V-FINE")
    for axis, c, a, b, _, leaves in bs.DOORS1:
        if axis == "h" and c == 12000:
            h = 2400 if leaves == 2 else 2100
            v.box(U(b), 0, U(a), h, "V-FINE")
            if leaves == 2:
                v.line((U((a + b) / 2), 0), (U((a + b) / 2), h), "V-FINE")
    for a, b in bs.INNER_WIN2:
        v.window(U(b), U(a), SLAB2 + SILL, SLAB2 + HEAD)
    # columns on axis G, rafters beyond and in section
    column_top = CLEAR
    for x in bs.XAX.values():
        u = U(x)
        half = RAFTER / 2
        v.box(u - 133, 0, u + 133, column_top, "V-VIEW")
        v.box(u - 110, column_top, u + 110, cut_z - half, "V-VIEW")
        for z0, z1 in ((cut_z - half, cut_z - half + 19), (cut_z + half - 19, cut_z + half)):
            v.cbox(u - 110, z0, u + 110, z1, None)
        v.cbox(u - 6, cut_z - half + 19, u + 6, cut_z + half - 19, None)
        footing(v, u)
    for z in (EAVES - 100, EAVES + 100):
        v.line((125, z), (47875, z), "V-FINE")
    for a, b in ((0, 6000), (42000, 48000)):  # wall bracing
        u0, u1 = U(b) + 125, U(a) - 125
        for z0, z1 in ((200, 4000), (4000, EAVES - 100)):
            v.line((u0, z0), (u1, z1), "V-VIEW")
            v.line((u0, z1), (u1, z0), "V-VIEW")
        v.line((u0, 4000), (u1, 4000), "V-VIEW")
    # backboards seen from the side
    for side in (-1, 1):
        base = 24000 + side * 14000
        post, board = U(base + side * 900), U(base - side * 1200)
        v.box(post - 80, 0, post + 80, 3300, "V-VIEW")
        v.line((post, 3300), (board, 3400), "V-VIEW")
        v.box(board - 30, 2900, board + 30, 3950, "V-VIEW")
        rim = U(base - side * 1800)
        v.line((board, 3050), (rim, 3050), "V-VIEW")
    for x in (9000, 22000, 33500):
        v.person(U(x))
    v.text("Спортивный зал", 27000, 7300, 450)
    v.ground(-3600, -550)
    v.ground(48550, 51600)
    msp.add_linear_dim(base=v.p(20500, 0), p1=v.p(20500, 0), p2=v.p(20500, round(CLEAR)), angle=90,
                       dimstyle="ARCH-100", dxfattribs={"layer": "A-DIMS"}).render()
    for z in (GROUND, 0, SLAB2 + SILL, SLAB2 + HEAD):
        v.level(-1300, z, True)
    for z in (EAVES, round(top)):
        v.level(49300, z)
    v.axes([(n, U(x)) for n, x in sorted(bs.XAX.items(), key=lambda i: -i[1])])
    v.text("Разрез 2–2", 24000, 12300, 800)


# ------------------------------------------------------------------ elevations
def clipped_lines(v, u0, u1, z, holes, layer="V-FINE"):
    """Horizontal joint from u0 to u1, interrupted by openings (u0, u1, z0, z1)."""
    spans = [(u0, u1)]
    for a, b, z0, z1 in holes:
        if z0 < z < z1:
            spans = [s for p, q in spans for s in ((p, min(q, a)), (max(p, b), q)) if s[1] - s[0] > 1]
    for p, q in spans:
        v.line((p, z), (q, z), layer)


def facade_south(v):
    south_top = roof_top(12125)
    ridge = roof_top(RIDGE_Y)
    # hall wall and roof slope rising behind the block
    v.box(-550, PARAPET, 48550, south_top, "V-VIEW")
    v.box(-550, south_top, 48550, ridge, "V-VIEW")
    for x in range(0, 48001, 3000):
        v.line((x, south_top), (x, ridge), "V-FINE")
    v.box(-450, GROUND, 48450, PARAPET, "V-CUT")
    v.box(-480, PARAPET, 48480, PARAPET + 80)
    v.line((-450, 300), (20100, 300), "V-FINE")
    v.line((21900, 300), (48450, 300), "V-FINE")
    holes = [(a, b, SILL, HEAD) for a, b in bs.WIN1] + [(a, b, SLAB2 + SILL, SLAB2 + HEAD) for a, b in bs.WIN2]
    holes += [(19200, 22800, 0, 3150)]
    for a, b in bs.WIN1:
        v.window(a, b, SILL, HEAD)
    for a, b in bs.WIN2:
        v.window(a, b, SLAB2 + SILL, SLAB2 + HEAD)
    # accent cladding over the entrance bays
    v.box(18000, 300, 30000, 7600, "V-VIEW")
    x = 18250
    while x < 30000:
        spans = [(300, 7600)]
        for a, b, z0, z1 in holes + [(19900, 26200, 3350, 4150)]:
            if a - 80 < x < b + 80:
                spans = [s for p, q in spans for s in ((p, min(q, z0)), (max(p, z1), q)) if s[1] - s[0] > 1]
        for p, q in spans:
            v.line((x, p), (x, q), "V-FINE")
        x += 250
    v.window(20100, 21900, 0, 2400, 900)
    v.box(19200, 2850, 22800, 3100, "V-CUT")
    v.text("СПОРТИВНЫЙ ЦЕНТР", 23050, 3750, 480)
    for u in (17000, 31500):
        v.person(u, GROUND)
    v.ground(-3600, 51600)
    for z in (GROUND, 0, SLAB2 + SILL, SLAB2 + HEAD, PARAPET):
        v.level(-1400, z, True)
    for z in (round(south_top), round(ridge)):
        v.level(49300, z)
    v.axes([(n, x) for n, x in bs.XAX.items()])
    v.text("Фасад 1–9 (главный, условно южный)", 24000, 12000, 700)


def facade_north(v):
    U = lambda x: bs.LENGTH - x
    eaves, ridge = roof_top(43450), roof_top(RIDGE_Y)
    v.box(-550, GROUND, 48550, eaves, "V-CUT")
    v.box(-550, eaves, 48550, ridge, "V-VIEW")
    for x in range(0, 48001, 3000):
        v.line((x, eaves), (x, ridge), "V-FINE")
    exits = [(U(b), U(a), 0, 2400) for a, b in bs.HALL_EXITS]
    windows = []
    for k in range(1, 8):
        a, b = k * 6000 + 900, (k + 1) * 6000 - 900
        if not any(a < e[1] and e[0] < b for e in bs.HALL_EXITS):
            windows.append((U(b), U(a), HALL_SILL, HALL_HEAD))
    holes = exits + windows
    for z in range(1200, int(eaves), 1200):
        clipped_lines(v, -550, 48550, z, holes)
    clipped_lines(v, -550, 48550, 300, holes, "V-VIEW")
    for a, b, z0, z1 in windows:
        v.window(a, b, z0, z1)
    for a, b, z0, z1 in exits:
        v.window(a, b, z0, z1, 900)
        v.box(a - 300, 2600, b + 300, 2750, "V-CUT")
        v.text("ЭВАКУАЦИОННЫЙ ВЫХОД", (a + b) / 2, 3000, 240)
    for u in (-300, 24000, 48300):  # downpipes
        v.box(u - 60, GROUND + 200, u + 60, eaves, "V-VIEW")
    v.person(10000, GROUND)
    v.ground(-3600, 51600)
    for z in (GROUND, 0, HALL_SILL, HALL_HEAD):
        v.level(-1400, z, True)
    for z in (round(eaves), round(ridge)):
        v.level(49300, z)
    v.axes([(n, U(x)) for n, x in sorted(bs.XAX.items(), key=lambda i: -i[1])])
    v.text("Фасад 9–1", 24000, 12000, 700)


def facade_end(v, east):
    """End elevations: west is drawn with u = -y, east with u = y."""
    U = (lambda y: y) if east else (lambda y: -y)

    def span(y0, y1):
        return tuple(sorted((U(y0), U(y1))))

    south, north = 12125, 43450
    gable = [(U(south), GROUND), (U(south), roof_top(south)), (U(RIDGE_Y), roof_top(RIDGE_Y)),
             (U(north), roof_top(north)), (U(north), GROUND)]
    v.poly(gable, "V-CUT")
    v.poly([(U(south), roof_top(south) - 200), (U(RIDGE_Y), roof_top(RIDGE_Y) - 200),
            (U(north), roof_top(north) - 200)], "V-VIEW", False)
    for z in list(range(1200, int(roof_top(RIDGE_Y)) - 200, 1200)) + [300]:
        y0, y1 = south, north
        for edge in (south, north):  # clip the joint under the sloping roof
            low = roof_top(edge) - 200
            if z > low:
                y = edge + (RIDGE_Y - edge) * (z - low) / (roof_top(RIDGE_Y) - 200 - low)
                y0, y1 = (y, y1) if edge == south else (y0, y)
        v.line((U(y0), z), (U(y1), z), "V-FINE")
    a, b = span(-450, 12125)
    v.box(a, GROUND, b, PARAPET, "V-CUT")
    v.box(a - 30, PARAPET, b + 30, PARAPET + 80)
    clipped_lines(v, a, b, 300, [(*span(8300, 9500), 0, 2400)], "V-FINE")
    for z0 in (0, SLAB2):
        v.window(*span(5200, 6500), z0 + SILL, z0 + HEAD, 650)
    v.window(*span(*bs.STAIR_WINDOW), SLAB2 + SILL, SLAB2 + HEAD, 600)
    v.window(*span(8300, 9500), 0, 2400, 1200)
    v.box(*span(8000, 9800)[:1], 2600, span(8000, 9800)[1], 2750, "V-CUT")
    v.person(U(2000), GROUND)
    v.person(U(31000), GROUND)
    lo, hi = span(-450, 43450)
    v.ground(lo - 3000, hi + 3000)
    for z in (GROUND, 0, PARAPET):
        v.level(lo - 900, z, True)
    for z in (round(roof_top(north)), round(roof_top(RIDGE_Y))):
        v.level(hi + 900, z)
    items = [(n, U(bs.YAX[n])) for n in ("А", "Б", "В", "Г", "К")]
    v.axes(sorted(items, key=lambda i: i[1]))
    v.text("Фасад А–К" if east else "Фасад К–А", (lo + hi) / 2, 12000, 700)


# ------------------------------------------------------------------ plan marks and sheets
def section_marks():
    def mark(x, y, along_x, view, label):
        a, b = ((x - 250, y), (x + 250, y)) if along_x else ((x, y - 250), (x, y + 250))
        line(a, b, "S-BRACE", lineweight=100)
        tip = (x + view[0] * 520, y + view[1] * 520)
        line((x, y), tip, "S-BRACE")
        side = (-view[1] * 110, view[0] * 110)
        back = (tip[0] - view[0] * 200, tip[1] - view[1] * 200)
        poly([(back[0] + side[0], back[1] + side[1]), tip, (back[0] - side[0], back[1] - side[1])], "S-BRACE", False)
        text(label, (tip[0] + view[0] * 300, tip[1] + view[1] * 300), 380, "S-BRACE")

    for y in (-1620, 44150):
        mark(SEC_X, y, False, (-1, 0), "1")
    for x in (-1050, 49000):
        mark(x, SEC_Y, True, (0, -1), "2")


def sheet(name, subtitle, number, notes, centre):
    lay = bs.doc.layouts.new(name)
    lay.page_setup(size=(841, 594), margins=(0, 0, 0, 0), units="mm")
    rect(5, 5, 836, 589, "A-SHEET", lay)
    line((625, 5), (625, 589), "A-SHEET", lay)

    def t(s, x, y, h):
        text(s, (x, y), h, "A-SHEET", Al.BOTTOM_LEFT, lay)

    t("Спортивно-общественный центр", 633, 570, 8.5)
    t("Семей • учебный эскизный проект", 633, 558, 4.5)
    line((625, 550), (836, 550), "A-SHEET", lay)
    t(subtitle, 633, 537, 6)
    y = 515
    for row in notes:
        t(row, 633, y, 3.8)
        y -= 8.5
    line((625, 40), (836, 40), "A-SHEET", lay)
    t("М 1:100 • формат А1 • отметки в м, размеры в мм", 633, 27, 3.8)
    t(f"Этап 2: разрезы и фасады • лист {number} / {bs.SHEETS}", 633, 14, 3.8)
    vp = lay.add_viewport(center=(315, 297), size=(612, 576), view_center_point=centre, view_height=57600,
                          dxfattribs={"layer": "A-VPORT"})
    vp.dxf.flags = vp.dxf.flags | 16384


def preview(names):
    import pymupdf
    from ezdxf.addons.drawing import Frontend, RenderContext, layout, pymupdf as backend_mod
    from ezdxf.addons.drawing.config import BackgroundPolicy, ColorPolicy, Configuration
    from ezdxf.math import BoundingBox2d

    pdf = pymupdf.open()
    for name in names:
        backend = backend_mod.PyMuPdfBackend()
        config = Configuration(background_policy=BackgroundPolicy.WHITE, color_policy=ColorPolicy.BLACK)
        Frontend(RenderContext(bs.doc), backend, config=config).draw_layout(bs.doc.layouts.get(name))
        data = backend.get_pdf_bytes(layout.Page(841, 594, layout.Units.mm),
                                     settings=layout.Settings(fit_page=False, scale=1),
                                     render_box=BoundingBox2d([(0, 0), (841, 594)]))
        pdf.insert_pdf(pymupdf.open("pdf", data))
    pdf.save(HERE / "Sportcentr_AR_preview.pdf")


if __name__ == "__main__":
    print("checks:", bs.check() or "plans OK")
    bs.plans()
    section_marks()
    bs.sheet("01_План_1_этажа", "План 1 этажа", 1, 0, bs.LIST1, bs.TOTAL1)
    bs.sheet("02_План_2_этажа", "План 2 этажа", 2, bs.OY2, bs.LIST2, bs.TOTAL2)

    # model space: each pair shares one sheet, 22 m apart vertically
    section_across(View(2500, -120000))
    section_along(View(0, -143000))
    sheet("03_Разрезы", "Разрезы 1–1 и 2–2", 3, [
        "1–1: по оси входа, X = 21 000,", "взгляд в сторону оси 1.",
        "2–2: вдоль зала, Y = 30 000,", "взгляд в сторону блока.", "",
        f"Чистая высота зала под вутом: {CLEAR / 1000:.2f} м.".replace(".", ",", 1),
        "", "Принято предварительно:", "• пересечение осей колонны и ригеля +8,200;",
        "• колонна 762×267, ригель IPE 600,", "  вуты: карниз 3 000, конёк 1 200;", "• уклон кровли 6°;", "• этаж блока 3,6 м; земля −0,150;",
        "• фундаменты показаны условно,", "  размеры см. лист КР-1."], (24500, -126000))
    facade_south(View(0, -180000))
    facade_north(View(0, -204000))
    sheet("04_Фасады_1-9_9-1", "Фасады 1–9 и 9–1", 4, [
        "Блок: штукатурка, акцент из", "вертикальных ламелей у входа.", "Зал: сэндвич-панели.", "",
        "Окна блока: низ +0,900 и +4,500,", "высота 1,8 м.", "Окна зала: от +4,500 до +6,500.", "",
        "Стороны света условны:", "участок не выбран.", "",
        "Защита окон зала от мяча и бликов", "в эскизе не решена."], (24500, -186500))
    facade_end(View(46000, -240000), east=False)
    facade_end(View(3000, -264000), east=True)
    sheet("05_Фасады_торцы", "Фасады К–А и А–К", 5, [
        "Торцы зала: сэндвич-панели.", "В торцах блока: окна коридора,", "лестниц и наружные выходы.", "",
        "Блок ниже конька зала:", "снеговой мешок на кровле", "блока учтён в расчёте."], (24500, -246500))
    bs.doc.layouts.delete("Layout1")
    audit = bs.doc.audit()
    print("audit errors:", len(audit.errors), "fixes:", len(audit.fixes))
    bs.doc.saveas(HERE / "Sportcentr_AR.dxf")
    names = [n for n in bs.doc.layouts.names_in_taborder() if n != "Model"]
    preview(names)
    print("sheets", names)
    print(f"clear {CLEAR:.0f} ridge {roof_top(RIDGE_Y):.0f} eaves N {roof_top(43450):.0f} S {roof_top(12125):.0f}")
