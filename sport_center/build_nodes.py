"""Этап 4: чертежи узлов (DXF, 3 листа А1) и записка по узлам (PDF).
Все усилия и несущие способности берутся из nodes.py. Размеры в мм.
"""
import math
from pathlib import Path

import ezdxf
import pymupdf
from ezdxf.enums import TextEntityAlignment as Al

import nodes

HERE = Path(__file__).parent
N = nodes.run()
R, F, E, A, B, S, RC = (N[k] for k in ("R", "F", "eaves", "apex", "base", "sec", "rc"))
COL, RAF = R["frame"]["col"], R["frame"]["raf"]
T6 = math.tan(math.radians(6))

doc = ezdxf.new("R2018", setup=True)
doc.units = ezdxf.units.MM
doc.header["$MEASUREMENT"] = 1
doc.header["$PSLTSCALE"] = 0
msp = doc.modelspace()
doc.styles.new("ARIAL", dxfattribs={"font": "arial.ttf"})
for name, color, lw in (("N-STEEL", 7, 50), ("N-PLATE", 5, 35), ("N-BOLT", 1, 25), ("N-WELD", 30, 25),
                        ("N-CONC", 8, 35), ("N-REBAR", 1, 35), ("N-AXIS", 6, 9), ("N-DIMS", 8, 13),
                        ("N-TEXT", 7, 18), ("N-SHEET", 7, 25), ("N-VPORT", 6, 0)):
    layer = doc.layers.new(name, dxfattribs={"color": color, "lineweight": lw})
    if name == "N-VPORT":
        layer.dxf.plot = 0
for scale in (5, 10, 20, 25):
    ds = doc.dimstyles.new(f"N-{scale}")
    for key, value in dict(dimscale=scale, dimtxt=2.5, dimtsz=1.0, dimexe=1.0, dimexo=1.0, dimgap=0.6,
                           dimtad=1, dimtih=0, dimtoh=0, dimdec=0, dimzin=8, dimtxsty="ARIAL",
                           dimlwd=13, dimlwe=13).items():
        ds.dxf.set(key, value)


def num(v, n=2):
    return f"{v:.{n}f}".replace(".", ",")


def kn(v):
    return f"{v:.0f}"


class Detail:
    """Drawing helper with a local origin and a plot scale."""

    def __init__(self, ox, scale):
        self.ox, self.s = ox, scale

    def p(self, x, y):
        return (x + self.ox, y)

    def line(self, a, b, layer="N-STEEL"):
        msp.add_line(self.p(*a), self.p(*b), dxfattribs={"layer": layer})

    def poly(self, pts, layer="N-STEEL", close=True):
        msp.add_lwpolyline([self.p(*q) for q in pts], close=close, dxfattribs={"layer": layer})

    def box(self, x0, y0, x1, y1, layer="N-STEEL"):
        self.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], layer)

    def dashed(self, a, b, layer="N-STEEL"):
        length = math.dist(a, b)
        on, step, d = 2.5 * self.s, 4 * self.s, 0.0
        while d < length:
            e = min(d + on, length)
            self.line(tuple(a[k] + (b[k] - a[k]) * d / length for k in (0, 1)),
                      tuple(a[k] + (b[k] - a[k]) * e / length for k in (0, 1)), layer)
            d += step

    def circle(self, c, r, layer="N-BOLT"):
        msp.add_circle(self.p(*c), r, dxfattribs={"layer": layer})

    def dot(self, c, r, layer="N-REBAR"):
        h = msp.add_hatch(color=1, dxfattribs={"layer": layer})
        h.paths.add_edge_path().add_arc(self.p(*c), r, 0, 360)

    def fill(self, pts, layer="N-PLATE", color=5):
        h = msp.add_hatch(color=color, dxfattribs={"layer": layer})
        h.paths.add_polyline_path([self.p(*q) for q in pts], is_closed=True)

    def text(self, s, x, y, h=2.5, align=Al.MIDDLE_LEFT, rot=0):
        t = msp.add_text(s, height=h * self.s, rotation=rot, dxfattribs={"layer": "N-TEXT", "style": "ARIAL"})
        t.set_placement(self.p(x, y), align=align)

    def leader(self, tip, at, rows, align=Al.MIDDLE_LEFT):
        self.line(tip, at, "N-DIMS")
        self.dot(tip, 0.5 * self.s, "N-DIMS")
        dx = 1.2 * self.s if align == Al.MIDDLE_LEFT else -1.2 * self.s
        for i, s in enumerate(rows):
            self.text(s, at[0] + dx, at[1] - i * 4 * self.s, 2.5, align)

    def vdim(self, x, ys, from_x):
        for a, b in zip(ys, ys[1:]):
            msp.add_linear_dim(base=self.p(x, a), p1=self.p(from_x, a), p2=self.p(from_x, b), angle=90,
                               dimstyle=f"N-{self.s}", dxfattribs={"layer": "N-DIMS"}).render()

    def hdim(self, y, xs, from_y):
        for a, b in zip(xs, xs[1:]):
            msp.add_linear_dim(base=self.p(a, y), p1=self.p(a, from_y), p2=self.p(b, from_y),
                               dimstyle=f"N-{self.s}", dxfattribs={"layer": "N-DIMS"}).render()

    def bolt_side(self, y, u0, u1, d=24):
        """Bolt seen from the side, clamping the pack between u0 and u1."""
        for a, b in ((u0 - 0.65 * d, u0), (u1, u1 + 0.85 * d)):
            self.box(a, y - 0.8 * d, b, y + 0.8 * d, "N-BOLT")
        self.line((u0 - 1.5 * d, y), (u1 + 1.5 * d, y), "N-BOLT")

    def hole(self, c, d0):
        self.circle(c, d0 / 2)
        for dx, dy in ((d0 * 0.8, 0), (0, d0 * 0.8)):
            self.line((c[0] - dx, c[1] - dy), (c[0] + dx, c[1] + dy), "N-AXIS")


# ------------------------------------------------------------------ node 1: eaves
def eaves_side(d):
    h, tf, tfr = COL.h, COL.tf, RAF.tf
    depth, tp = E["depth"], E["tp"]
    for u in (-h, -h + tf, -tf, 0):
        d.line((u, -1650), (u, 150))
    d.box(-h, 150, 0, 165, "N-PLATE")                      # column cap
    d.line((-h - 60, -1650), (60, -1650), "N-AXIS")
    d.box(0, -depth - 30, tp, 110, "N-PLATE")
    end = 1900
    for off in (0, -tfr, -603 + tfr, -603):
        d.line((tp, off), (end, off + end * T6))
    haunch_end = 3000
    slope = ((haunch_end * T6 - 603) - (-depth)) / (haunch_end - tp)
    for off in (0, tfr):
        d.line((tp, -depth + off), (end, -depth + off + (end - tp) * slope))
    d.line((end, 260), (end, -780), "N-AXIS")              # break
    for y in (-tfr / 2, -depth + tfr / 2):                 # column stiffeners
        d.box(-h + tf, y - 7.5, -tf, y + 7.5, "N-PLATE")
        d.fill([(-h + tf, y - 7.5), (-tf, y - 7.5), (-tf, y + 7.5), (-h + tf, y + 7.5)])
    rows = [-z for z in E["z"]] + [-z for z in sorted(E["z_rev"])]
    for y in rows:
        d.bolt_side(y, -tf, tp)
    d.vdim(-h - 130, [110] + rows + [-depth - 30], -h)
    d.vdim(-h - 330, [110, -depth - 30], -h)
    d.hdim(-1760, [-h, 0, tp], -1650)
    d.leader((-400, -600), (350, -1330), [f"Колонна {COL.name}, S355"])
    d.leader((-650, -tfr / 2), (-620, 340), ["Рёбра 2 × 120 × 15 в уровне", "обеих полок, швы a = 8"])
    d.leader((tp, 90), (260, 340), [f"Торцевой лист {E['bp']:.0f} × {depth + 140:.0f} × {tp:.0f}",
                                    "14 болтов M24 кл. 8.8, отв. Ø26"])
    d.leader((800, 800 * T6 - 250), (1000, -80 + 440), [f"Ригель {RAF.name}"])
    d.leader((600, -depth + (600 - tp) * slope + 150), (900, -1480),
             [f"Вут 3,0 м из {RAF.name},", "высота у листа 1190"])
    d.leader((tp + 6, -8), (230, -170), ["шов a = 10 по растянутой полке,", "a = 8 по стенке (двусторонний)"])


def plate_face(d, plate_w, y_top, y_bot, rows, gauge, flanges, title_rows):
    half = plate_w / 2
    d.box(-half, y_bot, half, y_top, "N-PLATE")
    for y0, y1 in flanges:
        d.dashed((-110, y0), (110, y0))
        d.dashed((-110, y1), (110, y1))
    d.dashed((-6, flanges[0][0]), (-6, flanges[-1][0]))
    d.dashed((6, flanges[0][0]), (6, flanges[-1][0]))
    for y in rows:
        for x in (-gauge / 2, gauge / 2):
            d.hole((x, y), 26)
    ys = sorted([y_top, y_bot] + rows, reverse=True)
    d.vdim(half + 130, ys, half)
    d.vdim(-half - 130, [y_top, y_bot], -half)
    d.hdim(y_top + 110, [-half, -gauge / 2, gauge / 2, half], y_top)
    for i, s in enumerate(title_rows):
        d.text(s, 0, y_bot - 80 - 45 * i, 2.5, Al.MIDDLE_CENTER)


# ------------------------------------------------------------------ node 2: apex
def apex_side(d):
    depth, tp, tfr, L = A["depth"], A["tp"], RAF.tf, A["haunch"]
    end = 1550
    for s in (-1, 1):
        d.box(min(0, s * tp), -depth - 110, max(0, s * tp), 30, "N-PLATE")
        for off in (0, -tfr, -603 + tfr, -603):
            d.line((s * tp, off), (s * end, off - (end - tp) * T6))
        toe = tp + L
        for off in (0, tfr):
            y_toe = -603 - (toe - tp) * T6
            d.line((s * tp, -depth + off), (s * toe, y_toe))
        d.line((s * end, 60 - end * T6), (s * end, -700 - end * T6), "N-AXIS")
    rows = [-depth + z for z in A["z_top"]] + [-depth + z for z in reversed(A["z"])]
    for y in rows:
        d.bolt_side(y, -tp, tp)
    d.vdim(-end - 170, [30] + rows + [-depth - 110], -end - 80)
    d.hdim(-depth - 250, [-tp - L, -tp, tp, tp + L], -depth - 110)
    d.leader((700, -300), (520, 180), [f"Ригель {RAF.name}, уклон 6°"])
    d.leader((350, -depth + 150), (520, -depth - 40), [f"Коньковый вут из {RAF.name}:",
                                                        "высота у листа 900, длина 1200"])
    d.leader((-tp, 10), (-420, 180), [f"2 листа {A['bp']:.0f} × {depth + 140:.0f} × {tp:.0f}",
                                      "12 болтов M24 кл. 8.8"], Al.MIDDLE_RIGHT)


# ------------------------------------------------------------------ node 3: column base
def base_front(d):
    L, tp = B["plate"]["L"], B["plate"]["t"]
    h, tf = COL.h, COL.tf
    d.box(-L / 2, 0, L / 2, tp, "N-PLATE")
    for u in (-h / 2, -h / 2 + tf, h / 2 - tf, h / 2):
        d.line((u, tp), (u, 520))
    d.line((-h / 2 - 60, 520), (h / 2 + 60, 520), "N-AXIS")
    d.box(-L / 2, -50, L / 2, 0, "N-CONC")                 # grout
    d.poly([(-600, -1200), (-600, -50), (600, -50), (600, -1200)], "N-CONC", False)
    d.line((-680, -1200), (680, -1200), "N-AXIS")
    d.box(-70, -200, 70, 0)                                # shear key
    d.line((-58, -200), (-58, 0))
    d.line((58, -200), (58, 0))
    for u in (-B["spacing"] / 2, B["spacing"] / 2):
        d.line((u, 95), (u, -650), "N-BOLT")
        d.box(u - 20, tp, u + 20, tp + 45, "N-BOLT")
        d.box(u - 40, -665, u + 40, -650, "N-BOLT")
    for y in (-110, -170):                                  # floor tie looping around the outer side
        d.line((-480, y), (900, y), "N-REBAR")
    d.line((-480, -110), (-480, -170), "N-REBAR")
    for u in (-260, 260):                                   # anchor reinforcement U-bars
        d.line((u, -95), (u, -1150), "N-REBAR")
    d.line((-260, -95), (260, -95), "N-REBAR")
    d.hdim(640, [-L / 2, -B["spacing"] / 2, B["spacing"] / 2, L / 2], 520)
    d.hdim(-1320, [-600, 600], -1200)
    d.vdim(-760, [tp, -50, -650], -600)
    d.leader((300, tp), (520, 250), [f"Опорная плита {L:.0f} × 320 × {tp:.0f}"])
    d.leader((40, -190), (720, -330), [f"Упор сдвига {B['key']['name']}, l = 200,", "швы a = 8; гнездо залить"])
    d.leader((B["spacing"] / 2, -480), (720, -520), ["4 анкера M24 кл. 4.6,", "анкерные пластины 80 × 80 × 15,",
                                        "глубина 450 (БП-1), 600 (БП-2)"])
    d.leader((800, -110), (720, 90), ["Затяжка 4Ø20 B500", "к противоположной базе"])
    d.leader((-260, -900), (-640, -1450), ["4 П-стержня Ø16 у анкеров (БП-2),", "концы анкеровать в подошве"])
    d.text("наружная сторона", -600, 760, 2.5)
    d.text("внутрь здания", 330, 760, 2.5)


def base_plan(d):
    L, W = B["plate"]["L"], B["plate"]["B"]
    h, b, tw, tf = COL.h, COL.b, COL.tw, COL.tf
    d.box(-L / 2, -W / 2, L / 2, W / 2, "N-PLATE")
    for u0 in (-h / 2, h / 2 - tf):
        d.box(u0, -b / 2, u0 + tf, b / 2)
    for w in (-tw / 2, tw / 2):
        d.line((-h / 2 + tf, w), (h / 2 - tf, w))
    for u in (-B["spacing"] / 2, B["spacing"] / 2):
        for w in (-75, 75):
            d.hole((u, w), 30)
    for a, c in (((-70, -70), (70, -70)), ((70, -70), (70, 70)), ((70, 70), (-70, 70)), ((-70, 70), (-70, -70))):
        d.dashed(a, c, "N-BOLT")
    d.box(-6, tw / 2, 6, W / 2, "N-PLATE")
    d.hdim(-W / 2 - 80, [-L / 2, -B["spacing"] / 2, B["spacing"] / 2, L / 2], -W / 2)
    d.vdim(-L / 2 - 80, [W / 2, 75, -75, -W / 2], -L / 2)
    d.leader((0, 130), (130, 240), ["фасонка связи 12 (только БП-2)"])
    d.leader((-B["spacing"] / 2, 75), (-260, 240), ["отв. Ø30, шайбы 8 мм"], Al.MIDDLE_RIGHT)


def base_side(d):
    W, tp = B["plate"]["B"], B["plate"]["t"]
    b = COL.b
    d.box(-W / 2, 0, W / 2, tp, "N-PLATE")
    for u in (-b / 2, b / 2):
        d.line((u, tp), (u, 700))
    d.line((-b / 2 - 60, 700), (b / 2 + 60, 700), "N-AXIS")
    d.box(-W / 2, -50, W / 2, 0, "N-CONC")
    d.poly([(-350, -1200), (-350, -50), (350, -50), (350, -1200)], "N-CONC", False)
    d.line((-430, -1200), (430, -1200), "N-AXIS")
    d.dashed((-70, -200), (70, -200))
    for u in (-70, 70):
        d.dashed((u, -200), (u, 0))
    for u in (-75, 75):
        d.line((u, 95), (u, -650), "N-BOLT")
        d.box(u - 20, tp, u + 20, tp + 45, "N-BOLT")
        d.box(u - 40, -665, u + 40, -650, "N-BOLT")
    for u in (-170, 170):
        d.line((u, -95), (u, -1150), "N-REBAR")
        for y in (-110, -170):
            d.dot((u * 0.6, y), 10)
    # bracing gusset and diagonal
    d.poly([(0, tp), (330, tp), (350, 160), (270, 300), (130, 300), (0, 190)], "N-PLATE")
    ang = math.atan(4.0 / 6.0)
    c, s = math.cos(ang), math.sin(ang)
    for off in (-38, 38):
        d.line((330 * c - off * s, tp + 330 * s + off * c), (850 * c - off * s, tp + 850 * s + off * c))
    for dist in (190, 260, 330):
        d.hole((dist * c, tp + dist * s), 22)
    d.hdim(-1320, [-350, 350], -1200)
    d.hdim(820, [-75, 75], 700)
    d.leader((700 * c, tp + 700 * s), (430, 560), ["Связь Св2, труба 76 × 4"])
    d.text("вид вдоль оси Y (база БП-2), полка колонны", -430, -1450, 2.5)
    d.text("условно прозрачна", -430, -1490, 2.5)


# ------------------------------------------------------------------ small steel joints
def bracing_joint(d):
    ang = math.atan(4.0 / 6.0)
    c, s = math.cos(ang), math.sin(ang)

    def at(dist, off):
        return (dist * c - off * s, dist * s + off * c)

    d.line((-40, 0), (480, 0))
    d.line((0, -40), (0, 360))
    d.poly([(0, 0), (360, 0), (380, 150), (300, 290), (160, 290), (0, 180)], "N-PLATE")
    d.poly([at(150, -45), at(530, -45), at(530, 45), at(150, 45)], "N-PLATE")
    for off in (-38, 38):
        d.line(at(380, off), at(640, off))
    d.line(at(380, -38), at(380, 38))
    for off in (-6, 6):
        d.dashed(at(380, off), at(530, off), "N-PLATE")
    d.line(at(60, 0), at(670, 0), "N-AXIS")
    for dist in (200, 270, 340):
        d.hole(at(dist, 0), 22)
    d.leader(at(270, 0), (400, 60), ["3 M20 кл. 8.8,", "шаг 70, от края 40"])
    d.leader((100, 220), (60, 370), ["фасонка 12, S355"])
    d.leader(at(450, 45), (400, 420), ["прорезь 150,", "4 шва a = 5"])
    d.leader((200, 0), (210, -70), ["швы a = 6 с двух сторон, l ≥ 200"])
    d.text(f"T = {kn(S['brace']['T'])} кН", 380, -130, 3)


def purlin_joint(d):
    d.box(-110, -19, 110, 0)                               # rafter section
    for x in (-6, 6):
        d.line((x, -19), (x, -150))
    d.line((-50, -150), (50, -150), "N-AXIS")
    for s in (-1, 1):
        x0, x1 = sorted((s * 5, s * 240))
        for y in (5, 12.4, 157.6, 165):
            d.line((x0, y), (x1, y))
        d.line((s * 5, 5), (s * 5, 165))
        d.line((s * 240, -5), (s * 240, 180), "N-AXIS")
        for y in (55, 115):
            d.hole((s * 55, y), 13)
    d.box(-90, 0, 90, 140, "N-PLATE")
    d.hdim(215, [-55, -5, 5, 55], 165)
    d.vdim(-270, [0, 55, 115], -240)
    d.leader((80, 130), (60, 260), ["пластина 180 × 140 × 8,", "шов к ригелю a = 5"])
    d.leader((55, 55), (80, -80), ["по 2 M12 кл. 4.6", "на конец прогона"])
    d.text("прогон IPE 160", -240, -200, 3)


def stay_joint(d):
    for y0 in (0, -581):
        d.box(-110, y0 - 19, 110, y0)
    for x in (-6, 6):
        d.line((x, -581), (x, -19))
    for y in (5, 12.4, 157.6, 165):
        d.line((-750, y), (750, y))
    for s in (-1, 1):
        a, b = (s * 590, 40), (s * 55, -560)
        ang = math.atan2(b[1] - a[1], b[0] - a[0])
        n = (-math.sin(ang) * 22, math.cos(ang) * 22)
        for k in (-1, 1):
            d.line((a[0] + k * n[0], a[1] + k * n[1]), (b[0] + k * n[0], b[1] + k * n[1]))
        for q in (a, b):
            d.hole(q, 18)
        d.poly([(s * 6, -581), (s * 100, -581), (s * 100, -540), (s * 40, -500), (s * 6, -500)], "N-PLATE")
        d.box(min(s * 550, s * 630), 5, max(s * 550, s * 630), 80, "N-PLATE")
    d.leader((300, -285), (330, -420), ["подкос L60 × 6,", "по 1 M16 кл. 8.8"])
    d.leader((80, -565), (200, -700), [f"N = {kn(S['stay']['N'])} кН (2,5 % силы полки)"])
    d.text(f"ригель {RAF.name}", -420, -700, 3)


def post_head(d):
    d.line((-200, 0), (200, 0))
    d.line((-200, 19), (200, 19))
    d.box(-95, -290, 95, 0, "N-PLATE")
    for x in (-80, 80):
        d.line((x, -430), (x, -70))
    d.line((-80, -70), (80, -70))
    d.line((-120, -430), (120, -430), "N-AXIS")
    for x in (-40, 40):
        d.line((x - 11, -110), (x - 11, -230), "N-BOLT")
        d.line((x + 11, -110), (x + 11, -230), "N-BOLT")
        for y, a0, a1 in ((-110, 0, 180), (-230, 180, 360)):
            msp.add_arc(d.p(x, y), 11, a0, a1, dxfattribs={"layer": "N-BOLT"})
        d.hole((x, -170), 20)
    d.vdim(-150, [0, -70, -170, -290], -95)
    d.hdim(70, [-95, -40, 40, 95], 19)
    d.leader((51, -220), (120, -300), ["овальные отв.", "22 × 142 (±60),", "2 M20 кл. 8.8"])
    d.leader((90, -20), (120, -60), ["фасонка 10"])
    d.text("стойка фахверка IPE 330", -200, -490, 3)
    d.text("низ ригеля торцевой рамы", -200, 130, 3)


# ------------------------------------------------------------------ reinforced concrete
def column_lap(d):
    d.box(-1350, -450, 1350, 0, "N-CONC")
    d.line((-200, 0), (-200, 2750), "N-CONC")
    d.line((200, 0), (200, 2750), "N-CONC")
    d.line((-300, 2750), (300, 2750), "N-AXIS")
    d.line((-900, 1350), (900, 1350), "N-CONC")
    lap = math.ceil(RC["lap"] / 100) * 100
    for x, s in ((-150, -1), (150, 1)):
        d.line((x, -390), (x, 1350 + lap), "N-REBAR")              # starter
        d.line((x, -390), (x + s * 250, -390), "N-REBAR")
        d.line((x - s * 25, 1350), (x - s * 25, 2750), "N-REBAR")  # column bar
    y = 100
    while y < 2700:
        d.line((-165, y), (165, y), "N-REBAR")
        y += 200
    d.vdim(-520, [-450, 0, 1350, 1350 + lap], -200)
    d.hdim(-600, [-1350, 1350], -450)
    d.leader((125, 1900), (420, 2150), [f"нахлёст {lap} мм", "(выпуски 8Ø16)"])
    d.leader((300, -390), (450, 280), ["выпуски заведены", f"на {kn(math.ceil(RC['starter'] / 10) * 10)}+ мм, лапа 250"])
    d.text("±0,000", 560, 1420, 2.5)


def beam_detail(d):
    h = 650
    d.box(-200, 0, 12200, h, "N-CONC")
    for x, label in ((0, "А"), (4800, "Б"), (12000, "В")):
        d.line((x - 200, 0), (x - 200, -600), "N-CONC")
        d.line((x + 200, 0), (x + 200, -600), "N-CONC")
        d.line((x, -700), (x, h + 250), "N-AXIS")
        d.circle((x, -870), 140, "N-AXIS")
        d.text(label, x, -870, 3.5, Al.MIDDLE_CENTER)
    cut = 4800 + math.ceil(RC["floor"]["ext_right"] / 100) * 100
    d.poly([(-150, 250), (-150, 70), (12150, 70), (12150, 450)], "N-REBAR", False)          # bottom
    d.poly([(-140, 200), (-140, h - 70), (cut, h - 70)], "N-REBAR", False)                  # top over A-Б
    d.poly([(cut - 1500, h - 120), (12140, h - 120), (12140, 100)], "N-REBAR", False)       # top end bars
    for x0, x1 in ((200, 4600), (5000, 11800)):
        x = x0 + 50
        while x < x1:
            d.line((x, 50), (x, h - 50), "N-DIMS")
            x += R["floor"]["stirrup"]
    d.hdim(h + 420, [0, 4800, cut, 12000], h)
    d.leader((2300, h - 70), (2600, h + 800), [f"верх {R['floor']['sup']['n']}Ø25: по всему пролёту А–Б"
                                               f" и на {num((cut - 4800) / 1000, 1)} м за ось Б"])
    d.leader((8800, h - 120), (9100, h + 800), ["верх 2Ø25, нахлёст с опорными ≥ 1500,", "у оси В отгиб в колонну"])
    d.leader((7000, 70), (7300, -520), [f"низ {R['floor']['span']['n']}Ø25, на опорах отгиб вверх ≥ 300"])
    d.leader((1325, 330), (1600, -520), [f"хомуты Ø10, шаг {R['floor']['stirrup']}"])


# ------------------------------------------------------------------ sheets
def sheet(name, subtitle, number, views, notes, tables=()):
    lay = doc.layouts.new(name)
    lay.page_setup(size=(841, 594), margins=(0, 0, 0, 0), units="mm")

    def ln(a, b, w=None):
        attr = {"layer": "N-SHEET"}
        if w:
            attr["lineweight"] = w
        lay.add_line(a, b, dxfattribs=attr)

    def t(s, x, y, h):
        e = lay.add_text(s, height=h, dxfattribs={"layer": "N-SHEET", "style": "ARIAL"})
        e.set_placement((x, y), align=Al.BOTTOM_LEFT)

    for a, b in (((5, 5), (836, 5)), ((836, 5), (836, 589)), ((836, 589), (5, 589)), ((5, 589), (5, 5)),
                 ((625, 5), (625, 589)), ((625, 550), (836, 550)), ((625, 40), (836, 40))):
        ln(a, b)
    t("Спортивно-общественный центр", 633, 570, 8.5)
    t("Семей • учебный эскизный проект", 633, 558, 4.5)
    t(subtitle, 633, 537, 5.5)
    y = 524
    for row in notes:
        t(row, 633, y - 6, 3.5)
        y -= 7.5
    t("Предварительно. Не для строительства.", 633, 27, 3.8)
    t(f"Этап 4: узлы • лист КР-{number}", 633, 14, 3.8)
    for (x, y, w, h), (ox, cx, cy), scale, title in views:
        vp = lay.add_viewport(center=(x + w / 2, y + h / 2), size=(w, h), view_center_point=(ox + cx, cy),
                              view_height=h * scale, dxfattribs={"layer": "N-VPORT"})
        vp.dxf.flags = vp.dxf.flags | 16384
        t(f"{title}   М 1:{scale}", x + 4, y + h - 6, 4.2)
    for x, y, widths, rows in tables:
        for i, row in enumerate(rows):
            yy = y - i * 8
            ln((x, yy - 2), (x + sum(widths), yy - 2), 9)
            xx = x
            for width, cell in zip(widths, row):
                t(cell, xx + 1, yy, 3.4 if i else 3.6)
                xx += width


def drawings():
    d1, d2, d3, d4 = Detail(0, 10), Detail(20000, 10), Detail(40000, 10), Detail(60000, 10)
    eaves_side(d1)
    rows1 = [-z for z in E["z"]] + [-z for z in sorted(E["z_rev"])]
    plate_face(d2, E["bp"], 110, -E["depth"] - 30, rows1, E["w"],
               [(0, -19), (-581, -600), (-E["depth"] + 19, -E["depth"])],
               ["лист S355, болты M24 кл. 8.8"])
    apex_side(d3)
    rows3 = [-A["depth"] + z for z in A["z_top"]] + [-A["depth"] + z for z in reversed(A["z"])]
    plate_face(d4, A["bp"], 30, -A["depth"] - 110, rows3, A["w"],
               [(0, -19), (-581, -600), (-A["depth"] + 19, -A["depth"])], ["2 листа, S355"])
    sheet("КР-4_Карниз_конёк", "Узлы 1 и 2: карниз и конёк", 4, [
        ((10, 285, 395, 300), (0, 320, -700), 10, "Узел 1. Карнизный узел рамы"),
        ((410, 285, 210, 300), (20000, 0, -560), 10, "Лист узла 1"),
        ((10, 15, 395, 262), (40000, -100, -500), 10, "Узел 2. Коньковый узел"),
        ((410, 15, 210, 262), (60000, 0, -500), 10, "Лист узла 2"),
    ], ["Узел 1:", f"M расч. = {kn(E['M_Ed'])} кНм,", f"M несущ. = {kn(E['M_Rd'])} кНм ({num(E['use'])});",
        f"обратный момент {kn(E['M_rev'])} кНм ({num(E['rev_use'])});", f"стенка колонны, сдвиг: {num(E['V_wp_use'])};",
        f"полка вута, сжатие: {num(E['flange_use'])}.", "", "Узел 2:",
        f"M расч. = {kn(A['M_Ed'])} кНм,", f"M несущ. = {kn(A['M_Rd'])} кНм ({num(A['use'])}).", "",
        "Болты с предварительной затяжкой,", "отверстия Ø26. Сталь S355.", "Катеты швов задавать по толщине",
        "расчётного сечения a (мм)."])

    base_front(Detail(80000, 10))
    base_plan(Detail(100000, 5))
    base_side(Detail(120000, 10))
    types = B["types"]
    sheet("КР-5_Базы_колонн", "Узел 3: базы колонн рам", 5, [
        ((10, 270, 345, 315), (80000, 80, -360), 10, "Узел 3. База, вид в плоскости рамы"),
        ((360, 270, 262, 315), (120000, 130, -340), 10, "Узел 3. Вид сбоку"),
        ((10, 20, 345, 240), (100000, 0, 20), 5, "Узел 3. План опорной плиты"),
    ], ["БП-1: обычные рамы.", "БП-2: оси 1, 2, 8, 9 по Г и К", "(связевые шаги).", "",
        "Распор передаётся упором сдвига", "на бетон и далее затяжкой.", "Трение и анкеры на сдвиг",
        "в расчёте не учитываются.", "", "Бетон C25/30, подливка 50 мм", "прочностью не ниже бетона."],
        tables=[(365, 238, (66, 90, 90), [
            ("Показатель", "БП-1", "БП-2"),
            ("Отрыв, кН", kn(types["БП-1"]["T"]), kn(types["БП-2"]["T"])),
            ("Анкеры", "4 M24 кл. 4.6", "4 M24 кл. 4.6"),
            ("Глубина, мм", "450", "600"),
            ("Сталь анкеров", num(types["БП-1"]["steel"]), num(types["БП-2"]["steel"])),
            ("Конус бетона", num(types["БП-1"]["cone_use"]), num(types["БП-2"]["cone_use"]) + " > 1"),
            ("П-стержни", "конструктивно", "4Ø16, обязательны"),
            ("Подколонник", "700 × 1200", "700 × 1200"),
            ("Фундамент по К", "Фм1", "Фм1а"),
            ("Сдвиг, кН", kn(B["key"]["V"]), kn(B["key"]["V"])),
        ])])

    bracing_joint(Detail(140000, 5))
    purlin_joint(Detail(160000, 5))
    post_head(Detail(180000, 5))
    stay_joint(Detail(200000, 10))
    column_lap(Detail(220000, 20))
    beam_detail(Detail(240000, 25))
    table = [("Ø", "хорошее сцепление", "плохое (верх балок)")] + [
        (f"Ø{d}", f"{math.ceil(g / 10) * 10} мм", f"{math.ceil(p / 10) * 10} мм") for d, g, p in RC["table"]]
    sheet("КР-6_Связи_прогоны_арматура", "Узлы 4–9: вторичные и ж/б", 6, [
        ((10, 400, 178, 185), (140000, 335, 150), 5, "Узел 4. Связь"),
        ((192, 400, 122, 185), (160000, 0, 40), 5, "Узел 5. Прогон"),
        ((318, 400, 122, 185), (180000, 20, -160), 5, "Узел 6. Фахверк"),
        ((444, 400, 178, 185), (200000, 0, -250), 10, "Узел 7. Подкос"),
        ((10, 190, 190, 205), (220000, 0, 1100), 20, "Узел 8. Выпуски К1"),
        ((10, 15, 610, 170), (240000, 6000, 350), 25, "Узел 9. Армирование балки Б1 перекрытия"),
    ], ["Узел 4 также для связей кровли.", "Распорка Рс1: труба 139,7 × 5,", "горячекатаная, фасонки 12,",
        "3 M20 кл. 8.8 на конце.", "", "База стойки фахверка:", "4 анкера M20 кл. 4.6.", "",
        "Подкосы колонн крепить к", "стеновым ригелям; сами ригели", "ещё не подобраны.", "",
        "Защитный слой арматуры 30 мм,", "в подошвах 50 мм."],
        tables=[(215, 340, (50, 90, 90), [("Базовая длина анкеровки, C25/30, B500", "", "")] + table)])


def preview(names):
    from ezdxf.addons.drawing import Frontend, RenderContext, layout, pymupdf as backend_mod
    from ezdxf.addons.drawing.config import BackgroundPolicy, ColorPolicy, Configuration
    from ezdxf.math import BoundingBox2d

    pdf = pymupdf.open()
    for name in names:
        backend = backend_mod.PyMuPdfBackend()
        config = Configuration(background_policy=BackgroundPolicy.WHITE, color_policy=ColorPolicy.BLACK)
        Frontend(RenderContext(doc), backend, config=config).draw_layout(doc.layouts.get(name))
        data = backend.get_pdf_bytes(layout.Page(841, 594, layout.Units.mm),
                                     settings=layout.Settings(fit_page=False, scale=1),
                                     render_box=BoundingBox2d([(0, 0), (841, 594)]))
        pdf.insert_pdf(pymupdf.open("pdf", data))
    pdf.save(HERE / "Sportcentr_uzly_preview.pdf")


# ------------------------------------------------------------------ report
def report():
    def table(head, rows):
        out = "<table><tr>" + "".join(f"<th>{h}</th>" for h in head) + "</tr>"
        for r in rows:
            out += "<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>"
        return out + "</table>"

    def check(name, effect, resistance, unit="кН"):
        use = effect / resistance
        return (name, f"{effect:.0f} {unit}", f"{resistance:.0f} {unit}", num(use))

    head = ("Проверка", "Усилие", "Несущая способность", "Использование")
    rows_e = [(i + 1, f"{E['h'][i]:.0f}", kn(E["basic"][i]), kn(E["forces"][i]), E["governs"][i])
              for i in range(len(E["z"]))]
    rows_a = [(i + 1, f"{A['h'][i]:.0f}", kn(A["basic"][i]), kn(A["forces"][i]), A["governs"][i])
              for i in range(len(A["z"]))]
    key, t1, t2, br, tie = B["key"], B["types"]["БП-1"], B["types"]["БП-2"], S["brace"], F["tie"]
    fl, rf = RC["floor"], RC["roof"]
    pads = R["pads"]
    z_eq = E["M_Rd"] * 1000 / E["total"]
    html = f"""
<h1>Пояснительная записка. Узлы</h1>
<p>Спортивно-общественный центр, г. Семей. Учебный эскизный проект. <b>Расчёт предварительный и не заменяет
проверку инженером-конструктором. Не для строительства.</b> Нагрузки на снег и ветер и свойства грунта остаются
предположениями из записки по конструкциям.</p>

<h2>1. Метод и усилия</h2>
<p>Болты, сварка и фланцевые узлы: EN 1993-1-8 (метод компонентов, эквивалентный Т-образный фланец).
Анкеры: EN 1992-4 в упрощённом виде. Арматура: EN 1992-1-1. Коэффициенты рекомендуемые, не из Национальных
приложений РК. Усилия взяты из расчёта рамы как огибающая двух моделей: с неподвижными базами и с учётом
растяжения затяжки в полу.</p>
{table(("Усилие (расчётное)", "Значение"), [
 ("Момент в карнизном узле у грани колонны", f"{kn(F['eaves'])} кНм"),
 ("То же, обратного знака (ветровой отсос)", f"{kn(F['eaves_rev'])} кНм"),
 ("Момент в коньке (растянут низ) / обратный", f"{kn(F['apex'])} / {kn(F['apex_rev'])} кНм"),
 ("Распор на базе", f"{kn(F['H'])} кН"),
 ("Сжатие / отрыв базы обычной рамы", f"{kn(F['N'])} / {kn(t1['T'])} кН"),
 ("Отрыв базы в связевом шаге", f"{kn(t2['T'])} кН"),
 ("Растяжение диагонали связей", f"{kn(br['T'])} кН")])}
<p><b>Затяжка 4Ø20:</b> смещение подвижной базы до {num(F['spread'], 0)} мм при расчётных нагрузках; прогиб конька
растёт до {tie['ridge']:.0f} мм (предел {R['frame']['limit_ridge']:.0f}). Напряжение в затяжке {kn(B['tie_stress'])} МПа.
Затяжку нужно замоноличить в бетонный пояс, чтобы она воспринимала и сжатие около {kn(R['react']['1,0G+1,5W+'][0][1])} кН при ветре.
Стыки стержней вразбежку, нахлёст не менее 1250 мм.</p>

<h2>2. Узел 1: карниз</h2>
<p>Торцевой лист {E['bp']:.0f} × {E['depth'] + 140:.0f} × {E['tp']:.0f} мм, болты M24 кл. 8.8 (F<sub>t,Rd</sub> =
{kn(E['ft'])} кН), шаг по горизонтали {E['w']:.0f} мм. Центр сжатия принят по середине нижней полки вута.</p>
{table(("Ряд", "Плечо, мм", "Компонент, кН", "Принято, кН", "Что ограничивает"), rows_e)}
{table(head, [
 check("Изгибающий момент", E['M_Ed'], E['M_Rd'], "кНм"),
 check("Обратный момент (2 нижних ряда)", E['M_rev'], E['M_rev_Rd'], "кНм"),
 check("Сдвиг стенки колонны (панель)", E['V_wp_use'] * E['V_wp'], E['V_wp']),
 check("Сжатие стенки колонны с рёбрами", E['comp'], E['stiffened']),
 check("Сжатие нижней полки вута", E['comp'], E['haunch_flange']),
 check("Срез: 4 нижних болта", E['V'], E['shear']),
 check("Шов растянутой полки, a = 10", E['flange_force'], E['flange_weld']),
 check("Стенка ригеля у конца вута", E['toe'], E['toe_web'])])}
<p><b>Рёбра колонны обязательны:</b> без них стенка выдерживает на сжатие только {kn(E['web_plain'])} кН против
{kn(E['comp'])} кН. Плечо внутренней пары около {z_eq:.0f} мм. Усилие в нижнем растянутом ряду
ограничено сжатой полкой вута. Диагональное ребро в панели не требуется.</p>

<h2>3. Узел 2: конёк</h2>
<p>Без вута несущей способности не хватает по плечу болтов, поэтому добавлен коньковый вут высотой 300 мм
(общая высота 900 мм) длиной 1,2 м. Два листа {A['bp']:.0f} × {A['depth'] + 140:.0f} × {A['tp']:.0f} мм.</p>
{table(("Ряд", "Плечо, мм", "Компонент, кН", "Принято, кН", "Что ограничивает"), rows_a)}
{table(head, [
 check("Изгибающий момент", A['M_Ed'], A['M_Rd'], "кНм"),
 check("Обратный момент", A['M_rev'], A['M_rev_Rd'], "кНм"),
 check("Сжатие верхней полки", A['comp'], A['comp_cap']),
 check("Шов растянутой полки, a = 10", A['flange_force'], A['flange_weld'])])}

<h2>4. Узел 3: базы колонн</h2>
<p>Плита {B['plate']['L']:.0f} × {B['plate']['B']:.0f} × {B['plate']['t']:.0f} мм, 4 анкера M24 внутри контура
профиля (условно шарнирная база). Бетон под плитой проходит с большим запасом: нужно
{B['area_need'] / 100:.0f} см², есть около {B['area_have'] / 100:.0f} см².</p>
{table(head, [
 check("Упор HE 140 B: смятие бетона", key['V'], key['bear_Rd']),
 check("Упор: срез стенки", key['V'], key['V'] / key['shear_use']),
 check("Упор: изгиб", key['M'], key['M'] / key['bend_use'], "кНм"),
 check("БП-1: сталь анкеров", t1['T'], 4 * B['ft']),
 check("БП-1: выкалывание конуса бетона", t1['T'], t1['cone']),
 check("БП-2: сталь анкеров", t2['T'], 4 * B['ft']),
 check("БП-2: арматура 4 П-стержня Ø16", t2['T'], B['reinf_Rd']),
 check("БП-2: сцепление П-стержней в конусе", t2['T'], B['reinf_bond'])])}
<p><b>Связевые шаги.</b> Вертикальная составляющая связей добавляет отрыв, которого не было в прошлом этапе:
всего {kn(t2['T'])} кН. Конус бетона выдерживает только {kn(t2['cone'])} кН, поэтому анкеры работают лишь
вместе с арматурой. Фундаменты по оси К в этих шагах увеличены до Фм1а
{num(pads['Фм1а']['B'], 1)} × {num(pads['Фм1а']['L'], 1)} м (удерживающий вес {kn(R['uplift']['weight_a'])} кН
с коэффициентом 0,9). По оси Г общий фундамент Фм5 дополнительно пригружен колонной блока; это нужно
подтвердить расчётом на опрокидывание. Разрушение края бетона и раскалывание не проверены.</p>

<h2>5. Узлы 4–7: связи, распорка, прогоны, подкосы, фахверк</h2>
{table(head, [
 check("Связь: срез 3 болтов M20 8.8", br['T'], br['shear']),
 check("Связь: смятие в фасонке 12", br['T'], br['bear']),
 check("Связь: фасонка нетто", br['T'], br['net']),
 check("Связь: труба в сечении с прорезью", br['T'], br['tube']),
 check("Связь: швы фасонки на сдвиг", br['H'], br['gusset']),
 check("Кровельная связь, крайняя панель: болты", br['roof_T'], br['shear']),
 check("Распорка Рс1 труба 139,7 × 5 на сжатие", R['brace']['strut']['N'], R['brace']['strut']['NRd']),
 check("Распорка: болты", S['strut']['N'], S['strut']['shear']),
 check("Прогон: 2 M12 4.6, давление", S['purlin']['down'], S['purlin']['shear']),
 check("Прогоны: болты на отрыв", 2 * S['purlin']['up'], S['purlin']['tension']),
 check("Подкос: болт M16 8.8", S['stay']['N'], S['stay']['bolt']),
 check("Подкос L60 × 6 на сжатие", S['stay']['N'], S['stay']['angle']),
 check("Фахверк, база: 4 анкера M20 на сдвиг", S['post']['V'], S['post']['base']),
 check("Фахверк, верх: овальные отверстия", S['post']['V'], S['post']['head'])])}
<p>Усилие в кровельной связи оценено приближённо: ветер на торец распределён на пять панелей; полный расчёт
кровельной фермы связей не выполнялся. Край бетона у анкеров стойки фахверка требует проверки или арматуры.</p>

<h2>6. Узлы 8 и 9: арматура</h2>
{table(("Диаметр", "l<sub>b,rqd</sub>, хорошее сцепление, мм", "Плохое сцепление, мм"),
       [(f"Ø{d}", kn(g), kn(p)) for d, g, p in RC['table']])}
{table(("Показатель", "Балка перекрытия", "Балка покрытия"), [
 ("Растянутый верх у оси Б: от и до, м", f"{num(fl['left'], 1)} – {num(fl['right'], 1)}", f"{num(rf['left'], 1)} – {num(rf['right'], 1)}"),
 ("Смещение эпюры a<sub>l</sub>, мм", kn(fl['al']), kn(rf['al'])),
 ("Вылет опорных стержней в пролёт А–Б, м", num(fl['ext_left'] / 1000, 1) + " (весь пролёт)", num(rf['ext_left'] / 1000, 1)),
 ("Вылет в пролёт Б–В, м", num(fl['ext_right'] / 1000, 1), num(rf['ext_right'] / 1000, 1)),
 ("Требуемая анкеровка низа у А, мм", kn(fl['ends'][0]['lbd']), kn(rf['ends'][0]['lbd'])),
 ("Требуемая анкеровка низа у В, мм", kn(fl['ends'][1]['lbd']), kn(rf['ends'][1]['lbd']))])}
<p>Прямого участка в колонне 400 мм (около 360 мм) не везде хватает, поэтому нижние стержни у крайних опор
отгибаются вверх не менее чем на 300 мм. Верхние стержни у крайних опор: не менее 2Ø25. Нахлёст стержней Ø16
колонны: {kn(RC['lap'])} мм, принят 1000 мм. Выпуски из подошвы: расчётная анкеровка {kn(RC['starter'])} мм при
принятом напряжении сжатия 200 МПа. Рамность узлов «балка–колонна» блока и продавливание подошв не проверены.</p>

<h2>7. Что изменилось по сравнению с этапом 3</h2>
<ul><li>Добавлен коньковый вут и рёбра колонны.</li>
<li>Подколонник увеличен до 700 × 1200 мм, добавлены упор сдвига и затяжка 4Ø20.</li>
<li>Появился фундамент Фм1а для связевых шагов.</li>
<li>Подобрана распорка Рс1: труба 139,7 × 5 (использование {num(R['brace']['strut']['use'])}).</li></ul>

<h2>8. Не рассчитано</h2>
<ul><li>Жёсткость узлов (в раме карниз и конёк приняты жёсткими, базы шарнирными).</li>
<li>Край бетона и раскалывание у анкеров, армирование подколонников и подошв.</li>
<li>Стеновые ригели, узлы балок и колонн блока на устойчивость, лестницы, плита.</li>
<li>Огнестойкость узлов, сейсмика, монтажные состояния.</li>
<li>Расчёт выполнен собственной программой; сверьте узлы в сертифицированной программе.</li></ul>
"""
    css = """body{font-family:sans-serif;font-size:9.5pt;line-height:1.35}
h1{font-size:16pt;margin:0 0 6pt} h2{font-size:11.5pt;margin:11pt 0 4pt}
table{width:100%;border-collapse:collapse} th{text-align:left;border-bottom:1pt solid #333;padding:2pt 3pt}
td{border-bottom:0.4pt solid #bbb;padding:2pt 3pt}"""
    story = pymupdf.Story(html=html, user_css=css)
    writer = pymupdf.DocumentWriter(str(HERE / "Sportcentr_uzly.pdf"))
    page = pymupdf.paper_rect("a4")
    more = 1
    while more:
        device = writer.begin_page(page)
        more, _ = story.place(page + (54, 46, -40, -46))
        story.draw(device)
        writer.end_page()
    writer.close()


if __name__ == "__main__":
    drawings()
    doc.layouts.delete("Layout1")
    audit = doc.audit()
    print("audit errors:", len(audit.errors), "fixes:", len(audit.fixes))
    doc.saveas(HERE / "Sportcentr_uzly.dxf")
    preview([n for n in doc.layouts.names_in_taborder() if n != "Model"])
    report()
    print("report pages", len(pymupdf.open(HERE / "Sportcentr_uzly.pdf")))
