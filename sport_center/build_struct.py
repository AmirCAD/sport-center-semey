"""Этап 3: конструктивные схемы (DXF, 3 листа А1) и пояснительная записка (PDF).
Все числа берутся из calc.py.
"""
import math

import pymupdf
from ezdxf.enums import TextEntityAlignment as Al

import build_sport as bs
import build_views as bv
import calc
from build_sport import HERE, msp, line, poly, rect, text

R = calc.run()
D = R["frame"]
COL, RAF = D["col"].name, D["raf"].name
P = R["pads"]
doc = bs.doc

for name, color, lw in (("K-FOUND", 7, 35), ("K-BEAM", 5, 18), ("K-STEEL", 7, 50), ("K-PURLIN", 8, 13),
                        ("K-BRACE", 6, 35), ("K-RC", 7, 35), ("K-REBAR", 1, 25), ("K-DIAG", 1, 25),
                        ("K-TEXT", 7, 18)):
    doc.layers.new(name, dxfattribs={"color": color, "lineweight": lw})


def label(s, x, y, h=300, align=Al.MIDDLE_CENTER, rot=0):
    text(s, (x, y), h, "K-TEXT", align, rot=rot)


def dashed(a, b, layer, step=500, on=320):
    length = math.dist(a, b)
    d = 0
    while d < length:
        e = min(d + on, length)
        line(tuple(a[k] + (b[k] - a[k]) * d / length for k in (0, 1)),
             tuple(a[k] + (b[k] - a[k]) * e / length for k in (0, 1)), layer)
        d += step


XS = list(bs.XAX.values())


# ------------------------------------------------------------------ KR-1 foundations
def foundations(o):
    bs.grid(o)

    def pad(mark, x, y, w, h):
        rect(x - w / 2, y - h / 2 + o, x + w / 2, y + h / 2 + o, "K-FOUND")
        label(mark, x + w / 2 - 120, y + h / 2 - 160 + o, 240, Al.TOP_RIGHT)

    def column(x, y, a=400, b=400):
        pts = [(x - a / 2, y - b / 2 + o), (x + a / 2, y - b / 2 + o), (x + a / 2, y + b / 2 + o),
               (x - a / 2, y + b / 2 + o)]
        h = msp.add_hatch(color=7, dxfattribs={"layer": "K-FOUND"})
        h.paths.add_polyline_path(pts, is_closed=True)

    size = {k: (v["B"] * 1000, v["L"] * 1000) for k, v in P.items()}
    for x in XS:
        pad("Фм4", x, 0, size["Фм4"][0], size["Фм4"][1])
        pad("Фм3", x, 4800, size["Фм3"][0], size["Фм3"][1])
        pad("Фм5", x, 12450, *size["Фм5"])
        mark = "Фм1а" if x in (XS[0], XS[1], XS[-2], XS[-1]) else "Фм1"  # braced bays
        pad(mark, x, 42900, *size[mark])
        for y in (0, 4800, 12000):
            column(x, y)
        for y in (12900, 42900):
            column(x, y, 265, 754)
    for x in (0, 48000):
        for y in (18900, 24900, 30900, 36900):
            pad("Фм2", x, y, *size["Фм2"])
            column(x, y, 330, 160)
    # grade beams under walls
    for y in (-250, 12000, 43350):
        dashed((0, y + o), (48000, y + o), "K-BEAM")
    for x, y0, y1 in ((-250, 0, 12000), (48250, 0, 12000), (-450, 12900, 42900), (48450, 12900, 42900)):
        dashed((x, y0 + o), (x, y1 + o), "K-BEAM")
    label("Пунктир по контуру — фундаментные балки под стены", 24000, 33600 + o, 420)
    label("Пунктир вдоль осей 1–9 — затяжки в полу между базами рам", 24000, 21600 + o, 420)
    for x in XS:
        for dx in (-110, 110):
            dashed((x + dx, 14700 + o), (x + dx, 41000 + o), "K-BRACE", 900, 450)


# ------------------------------------------------------------------ KR-2 roof and floor framing
def framing(o):
    bs.grid(o)
    for x in XS:
        for dx in (-130, 130):
            line((x + dx, 12900 + o), (x + dx, 42900 + o), "K-STEEL")
        label("Р1", x + 380, 31800 + o, 320)
        for y in (12900, 42900):
            rect(x - 133, y - 377 + o, x + 133, y + 377 + o, "K-STEEL")
        # block frame beams, axis A to V
        rect(x - 200, 0 + o, x + 200, 12000 + o, "K-RC")
        for ya, yb in ((0, 4800), (4800, 12000)):
            label("Б1", x + 520, (ya + yb) / 2 + o, 300)
        for y in (0, 4800, 12000):
            rect(x - 200, y - 200 + o, x + 200, y + 200 + o, "K-RC")
    y = 13100
    while y < 43000:
        line((-300, y + o), (48300, y + o), "K-PURLIN")
        y += 1800
    line((-300, 27900 + o), (48300, 27900 + o), "K-STEEL")
    label("конёк", 21000, 28300 + o, 320)
    label("Пр1, шаг 1800", 21000, 15900 + o, 320)
    for y in (12900, 42900):
        for dy in (-90, 90):
            line((0, y + dy + o), (48000, y + dy + o), "K-BRACE")
        label("Рс1", 15000, y + (650 if y < 20000 else -650) + o, 320)
    nodes = [12900, 18900, 24900, 30900, 36900, 42900]
    for x0 in (0, 42000):
        for y in nodes:
            line((x0, y + o), (x0 + 6000, y + o), "K-BRACE")
        for ya, yb in zip(nodes, nodes[1:]):
            line((x0 + 150, ya + o), (x0 + 5850, yb + o), "K-BRACE")
            line((x0 + 150, yb + o), (x0 + 5850, ya + o), "K-BRACE")
        label("Св1", x0 + 4300, 21900 + o, 340)
    for y in (18900, 24900, 30900, 36900):
        for x in (0, 48000):
            rect(x - 165, y - 80 + o, x + 165, y + 80 + o, "K-STEEL")
    for x in (3000, 15000, 27000, 39000, 45000):
        label("Пм1, h=200", x, 2300 + o, 280)
    for x0, x1, name in ((0, 6000, "лестница 1"), (42000, 48000, "лестница 2")):
        line((x0 + 200, 6900 + o), (x1 - 200, 11875 + o), "K-RC")
        line((x0 + 200, 11875 + o), (x1 - 200, 6900 + o), "K-RC")
        label(name, (x0 + x1) / 2, 6500 + o, 300)
    for a, b in (((30100, 2500), (32600, 4700)), ((30100, 4700), (32600, 2500))):
        line((a[0], a[1] + o), (b[0], b[1] + o), "K-RC")


# ------------------------------------------------------------------ KR-3 frame, bracing, RC sections
def frame_elevation(v):
    rc, half = bv.rc, bv.RAFTER / 2
    inner_s, inner_n = 12900 + bv.COL / 2, 42900 - bv.COL / 2
    for y in (12900, 42900):
        v.box(y - bv.COL / 2, 0, y + bv.COL / 2, rc(y + (377 if y < 20000 else -377)) + half, "K-STEEL")
        v.box(y - 600, -80, y + 600, 0, "K-RC")
        v.box(y - 1600, -1950, y + 1600, -1500, "K-FOUND")
        v.box(y - 600, -1500, y + 600, -80, "K-FOUND")
    for off in (half, -half):
        v.poly([(inner_s, rc(inner_s) + off), (27900, rc(27900) + off), (inner_n, rc(inner_n) + off)], "K-STEEL", False)
    for y, s in ((inner_s, 1), (inner_n, -1)):
        end = y + s * 3000
        v.poly([(y, rc(y) - half), (y, rc(y) - half - bv.HAUNCH), (end, rc(end) - half)], "K-STEEL", False)
    v.line((27900, rc(27900) + half), (27900, rc(27900) - half - 300), "K-STEEL")
    v.poly([(26700, rc(26700) - half), (27900, rc(27900) - half - 300), (29100, rc(29100) - half)], "K-STEEL", False)
    y = 13100
    while y < 43000:
        v.box(y - 40, rc(y) + half, y + 40, rc(y) + half + 160, "K-PURLIN")
        y += 1800
    # inner flange restraints: rafter stays at 3, 6, 10.5 m from the eaves node and at the ridge
    for d in (3000, 6000, 10500):
        for y, s in ((12900, 1), (42900, -1)):
            u = y + s * d
            v.line((u, rc(u) - half), (u + s * 650, rc(u + s * 650) + half), "K-BRACE")
            msp.add_circle(v.p(u, rc(u) - half), 90, dxfattribs={"layer": "K-BRACE"})
    # column restraints at one third points up to the haunch
    under = bv.EAVES - 800
    for z in (under / 3, 2 * under / 3, under):
        for y, s in ((inner_s, 1), (inner_n, -1)):
            msp.add_circle(v.p(y, z), 90, dxfattribs={"layer": "K-BRACE"})
            v.line((y, z), (y - s * bv.COL, z + 450), "K-BRACE")
        v.text(f"раскрепление +{z / 1000:.2f}".replace(".", ","), inner_s + 250, z, 220, Al.MIDDLE_LEFT, "K-TEXT")
    v.text(f"Колонна К2: {COL}", 15200, 1100, 320, Al.MIDDLE_LEFT, "K-TEXT")
    v.text(f"Ригель Р1: {RAF}, вуты: карнизный 3,0 м, коньковый 1,2 м", 27900, 7600, 320, layer="K-TEXT")
    v.text("кружки — раскрепления внутренней полки подкосами", 27900, 7000, 260, layer="K-TEXT")
    for z in (0, bv.EAVES, round(bv.roof_top(27900))):
        v.level(10500, z, True)
    v.axes([("Г", 12900), ("К", 42900)], z=-3900)
    v.text("Поперечная рама Рм1 (оси 1–9)", 27900, 12100, 600, layer="K-TEXT")


def moment_diagram(v):
    f, parts = D["f"], D["parts"]
    forces = D["results"]["1,35G+1,5S"]["forces"]
    scale = 2.2  # mm of drawing per kNm
    peak = {}
    for tag in ("cl", "rl", "rr", "cr"):
        ids = parts[tag][1]
        st = calc.stations(f, parts, forces, tag)
        length = st[-1][0]
        (xa, za), (xb, zb) = f.nodes[ids[0]], f.nodes[ids[-1]]
        tx, tz = (xb - xa) / math.hypot(xb - xa, zb - za), (zb - za) / math.hypot(xb - xa, zb - za)
        nx, nz = -tz, tx  # left-hand normal: outward for this left-to-right path
        base, curve = [], []
        for s, N, V, M in st:
            x, z = xa + tx * s, za + tz * s
            value = abs(M) if tag in ("cl", "cr") else M * calc.HOG_SIGN
            u0, z0 = 12900 + x * 1000, z * 1000
            base.append((u0, z0))
            curve.append((u0 + nx * value * scale, z0 + nz * value * scale))
            if abs(value) > abs(peak.get(tag, (0,))[0]):
                peak[tag] = (value, curve[-1])
        v.poly(base, "K-PURLIN", False)
        v.poly([base[0]] + curve + [base[-1]], "K-DIAG", False)
    for tag, (value, (u, z)) in peak.items():
        if tag in ("cl", "rl"):
            v.text(f"{abs(value):.0f} кНм", u - 200 if tag == "cl" else u, z + 300, 300, layer="K-TEXT")
    sag = min((M * calc.HOG_SIGN, s) for s, _, _, M in calc.stations(f, parts, forces, "rl"))[0]
    v.text(f"в пролёте около {abs(sag):.0f} кНм", 22500, 6700, 300, layer="K-TEXT")
    v.text("Эпюра M, сочетание 1,35G + 1,5S (на растянутом волокне)", 27900, 14300, 450, layer="K-TEXT")


def wall_bracing(v):
    for x in XS:
        v.box(x - 133, 0, x + 133, bv.EAVES, "K-STEEL")
        v.text(str(x // 6000 + 1), x, -700, 340, layer="K-TEXT")
    for z in (4000, bv.EAVES - 100):
        v.line((0, z), (48000, z), "K-BRACE" if z > 5000 else "K-PURLIN")
    for x0 in (0, 42000):
        v.line((x0, 4000), (x0 + 6000, 4000), "K-BRACE")
        for z0, z1 in ((150, 4000), (4000, bv.EAVES - 100)):
            v.line((x0 + 150, z0), (x0 + 5850, z1), "K-BRACE")
            v.line((x0 + 150, z1), (x0 + 5850, z0), "K-BRACE")
        v.text("Св2", x0 + 3000, 5000, 320, layer="K-TEXT")
    v.text("Рс1", 24000, bv.EAVES + 350, 320, layer="K-TEXT")
    v.line((-500, 0), (48500, 0), "K-STEEL")
    v.text("Вертикальные связи по осям Г и К", 24000, 10100, 450, layer="K-TEXT")


def rc_section(ox, oz, title, b, h, top, bottom, side, note):
    k = 5  # drawn five times larger: reads as 1:20 on a 1:100 sheet
    rect(ox, oz, ox + b * k, oz + h * k, "K-RC")
    c = 30 * k
    rect(ox + c, oz + c, ox + b * k - c, oz + h * k - c, "K-REBAR")

    def row(n, dia, y):
        a = 52 * k
        for i in range(n):
            x = ox + a + i * (b * k - 2 * a) / max(n - 1, 1)
            h_ = msp.add_hatch(color=1, dxfattribs={"layer": "K-REBAR"})
            h_.paths.add_edge_path().add_arc((x, y), dia * k / 2, 0, 360)

    row(top[0], top[1], oz + h * k - 52 * k)
    row(bottom[0], bottom[1], oz + 52 * k)
    if side:
        row(2, side, oz + h * k / 2)
    label(title, ox + b * k / 2, oz + h * k + 550, 360)
    label(f"{b} × {h}", ox + b * k / 2, oz - 350, 300)
    for i, s in enumerate(note):
        label(s, ox + b * k / 2, oz - 850 - 430 * i, 270)


def sheet(name, subtitle, number, notes, centre, rows=None):
    lay = doc.layouts.new(name)
    lay.page_setup(size=(841, 594), margins=(0, 0, 0, 0), units="mm")
    rect(5, 5, 836, 589, "A-SHEET", lay)
    line((625, 5), (625, 589), "A-SHEET", lay)

    def t(s, x, y, h):
        text(s, (x, y), h, "A-SHEET", Al.BOTTOM_LEFT, lay)

    t("Спортивно-общественный центр", 633, 570, 8.5)
    t("Семей • учебный эскизный проект", 633, 558, 4.5)
    line((625, 550), (836, 550), "A-SHEET", lay)
    t(subtitle, 633, 537, 5.5)
    y = 520
    if rows:
        for mark, name_, value in rows:
            line((633, y), (828, y), "A-SHEET", lay, lineweight=9)
            t(mark, 633, y - 7, 3.4)
            t(name_, 650, y - 7, 3.2)
            t(value, 650, y - 13, 3.2)
            y -= 17
        y -= 6
    for row in notes:
        t(row, 633, y - 6, 3.5)
        y -= 7.5
    line((625, 40), (836, 40), "A-SHEET", lay)
    t("Предварительно. Не для строительства.", 633, 27, 3.8)
    t(f"Этап 3: конструкции • лист КР-{number}", 633, 14, 3.8)
    vp = lay.add_viewport(center=(315, 297), size=(612, 576), view_center_point=centre, view_height=57600,
                          dxfattribs={"layer": "A-VPORT"})
    vp.dxf.flags = vp.dxf.flags | 16384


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
    pdf.save(HERE / "Sportcentr_KR_preview.pdf")


def num(v, n=2):
    return f"{v:.{n}f}".replace(".", ",")


def drawings():
    foundations(0)
    pad_rows = [(k, v["use"], f"{num(v['B'], 1)} × {num(v['L'], 1)} м; p = {v['q']:.0f} / {v['qmax']:.0f} кПа")
                for k, v in sorted(P.items())]
    sheet("КР-1_Фундаменты", "Схема фундаментов, М 1:100", 1, [
        "Размер: вдоль оси X × вдоль Y.", f"Принято R грунта = {calc.R_SOIL:.0f} кПа,",
        "заложение −1,950.", "ИЗЫСКАНИЙ НЕТ: размеры и глубину", "пересчитать по геологии", "и промерзанию.",
        "p — среднее / краевое давление.", f"Распор рамы до {R['Hmax']:.0f} кН (расч.):", "нужна затяжка в полу."],
        (23250, 20750), pad_rows)

    framing(-80000)
    br = R["brace"]
    sheet("КР-2_Покрытие_перекрытие", "Покрытие зала и перекрытие блока", 2, [
        "Связи кровли в шагах 1–2 и 8–9.", "Прогоны крепить к обеим соседним", "рамам, разрывы не допускаются.",
        "", "Перекрытие блока: плита 200 мм", "по балкам Б1, шаг 6 м.", "Кровля блока: учтён снеговой мешок."],
        (23250, -59250), [
            ("Рм1", "рама пролётом 30 м, 9 шт.", f"колонна {COL}"), ("Р1", "ригель рамы", RAF),
            ("Пр1", "прогон", R["purlin"]["name"]), ("Стф", "стойка фахверка", R["post"]["name"]),
            ("Св1", "связи кровли", br["name"]), ("Св2", "связи по стенам", br["name"]),
            ("Рс1", "распорка по карнизу", br["strut"]["name"]),
            ("Б1", "балка блока, C25/30", "400 × 650"), ("К1", "колонна блока, C25/30", "400 × 400")])

    frame_elevation(bv.View(0, -150000))
    moment_diagram(bv.View(0, -170500))
    wall_bracing(bv.View(0, -186000))
    bf, rf = R["floor"], R["roof"]
    rc_section(52000, -153000, "Б1, опора", 400, 650, (bf["sup"]["n"], 25), (2, 25), 0,
               [f"верх {bf['sup']['n']}Ø25 B500", "низ 2Ø25", f"хомуты Ø10 / {bf['stirrup']}"])
    rc_section(52000, -164500, "Б1, пролёт 7,2 м", 400, 650, (2, 25), (bf["span"]["n"], 25), 0,
               [f"низ {bf['span']['n']}Ø25 B500", "верх 2Ø25", f"хомуты Ø10 / {bf['stirrup']}"])
    rc_section(52000, -175000, "К1", 400, 400, (3, 16), (3, 16), 16,
               ["8Ø16 B500", "хомуты Ø8 / 200", "защитный слой 30"])
    sheet("КР-3_Рама_связи_сечения", "Рама, связи, ж/б сечения", 3, [
        "Рама и связи: М 1:100.", "Сечения Б1 и К1: М 1:20.", "",
        f"Наибольшая загрузка рамы: {num(max(c['use'] for c in D['checks'].values()))}",
        f"Прогиб конька {D['ridge']:.0f} мм (до {D['limit_ridge']:.0f}).",
        f"Смещение карниза {D['eaves']:.0f} мм (до {D['limit_eaves']:.0f}).", "",
        "Узлы, анкеры и анкеровка", "арматуры: листы КР-4…КР-6", "(файл Sportcentr_uzly)."], (30000, -160500))


def report():
    def table(head, rows):
        out = "<table><tr>" + "".join(f"<th>{h}</th>" for h in head) + "</tr>"
        for r in rows:
            out += "<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>"
        return out + "</table>"

    qp, snow = calc.QP, calc.SNOW
    checks = [(k, num(c["use"]), c["combo"], f"{c['M']:.0f}" if "M" in c else "—",
               f"{c['N']:.0f}" if "N" in c else "—") for k, c in D["checks"].items()]
    react = [(k, f"{v[0][0]:.0f} / {v[0][1]:.0f}", f"{v[1][0]:.0f} / {v[1][1]:.0f}") for k, v in R["react"].items()]
    alpha = [(k, num(v["alpha"], 1) if v["alpha"] < 100 else "&gt; 100") for k, v in D["results"].items()]
    h_drift, mu, ls = calc.drift()
    bf, rf, c = R["floor"], R["roof"], R["column"]
    tried = [(a, b, num(u), f"{rd:.0f}", f"{ev:.0f}", "проходит" if ok else "нет") for a, b, u, rd, ev, ok in D["tried"]]
    purlin, post, br = R["purlin"], R["post"], R["brace"]
    html = f"""
<h1>Пояснительная записка. Конструкции</h1>
<p>Спортивно-общественный центр, г. Семей. Учебный эскизный проект. <b>Расчёт предварительный и не заменяет
проверку инженером-конструктором. Не для строительства.</b></p>

<h2>1. Нормы и исходные предположения</h2>
<p>Методика по Еврокодам: EN 1990, EN 1991-1-1, 1-3, 1-4, EN 1992-1-1, EN 1993-1-1; для рамы использованы
рекомендации SCI P399. Коэффициенты приняты рекомендуемые или британские, <b>а не из Национальных приложений РК</b>.</p>
{table(("Параметр", "Принято", "Статус"), [
 ("Снег на грунте s<sub>k</sub>", f"{num(calc.SK, 1)} кПа", "предположение, подтвердить по НП РК"),
 ("Базовая скорость ветра", f"{calc.VB:.0f} м/с", "предположение, подтвердить по НП РК"),
 ("Тип местности", "II", "предположение"),
 ("Расчётное сопротивление грунта", f"{calc.R_SOIL:.0f} кПа", "предположение, изысканий нет"),
 ("Сейсмика", "не учтена", "проверить по СП РК 2.03-30"),
 ("Сталь / бетон / арматура", "S355 / C25/30 / B500", "принято")])}
<p>Для сведения: в открытых источниках встречается s<sub>k</sub> = 1,5 кПа для III снегового района и
30 м/с для III ветрового района, но принадлежность этих значений Семею по действующим нормам не подтверждена.</p>

<h2>2. Нагрузки на раму (шаг 6 м)</h2>
{table(("Нагрузка", "Значение", "На 1 м ригеля"), [
 ("Кровля зала (панели, прогоны, связи, оборудование)", f"{num(calc.ROOF_G)} кПа", f"{num(calc.ROOF_G * 6)} кН/м + собств. вес"),
 ("Стены", f"{num(calc.WALL_G)} кПа", "в узел карниза"),
 ("Снег: 0,8 · s<sub>k</sub>", f"{num(snow)} кПа", f"{num(snow * 6)} кН/м"),
 ("Пиковое ветровое давление q<sub>p</sub>", f"{num(qp)} кПа", f"{num(qp * 6)} кН/м при c = 1")])}
<p>Ветер задан упрощённо средними коэффициентами по зонам: поперёк здания стены +0,8 и −0,4, скаты −0,7 и −0,5;
вдоль здания стены −0,8, скаты −0,7; внутреннее давление +0,2 или −0,3. Несимметричный снег: половина нагрузки
на одном скате. Несовершенства учтены горизонтальными силами у карниза.</p>

<h2>3. Метод расчёта рамы</h2>
<p>Плоская стержневая модель (собственный решатель метода перемещений на Python), расчёт второго порядка,
шарнирные базы, вуты 3 м переменной жёсткости. Решатель проверен на балке, стойке Эйлера и формуле для
П-образной рамы. Для прогибов учтена номинальная жёсткость баз 20 %.</p>
{table(("Сочетание", "α<sub>cr</sub>"), alpha)}

<h2>4. Подбор сечений</h2>
{table(("Колонна", "Ригель", "Использование", "Прогиб, мм", "Карниз, мм", "Итог"), tried)}
<p><b>Принято: колонна {COL}, ригель {RAF}.</b> Свойства профилей взяты по памяти из европейских и британских
сортаментов; перед использованием сверьте с таблицами производителя или замените на сортамент ГОСТ и пересчитайте.</p>

<h2>5. Проверки рамы (EN 1993-1-1)</h2>
{table(("Проверка", "≤ 1,0", "Сочетание", "M, кНм", "N, кН"), checks)}
<p>Устойчивость из плоскости: формула (6.62), k<sub>zy</sub> = 1,0, кривая b, раскрепления колонны в третях
высоты до вута, подкосы ригеля на 3, 6 и 10,5 м от карниза, прогоны через 1,8 м.</p>
<p>Прогиб конька {D['ridge']:.0f} мм при пределе L/200 = {D['limit_ridge']:.0f} мм. Смещение карниза
{D['eaves']:.0f} мм при пределе h/150 = {D['limit_eaves']:.0f} мм.</p>

<h2>6. Опорные реакции рамы (расчётные), кН</h2>
{table(("Сочетание", "Левая база V / H", "Правая база V / H"), react)}
<p>Минус у V означает отрыв. Наибольший отрыв {abs(R['Nmin']):.0f} кН; удерживающий вес фундамента с грунтом
оценён в {R['uplift']['weight']:.0f} кН. В связевых шагах отрыв с учётом связей достигает
{R['uplift']['braced']:.0f} кН, там принят фундамент Фм1а. Анкеры см. в записке по узлам.</p>

<h2>7. Второстепенные стальные элементы</h2>
{table(("Элемент", "Сечение", "Усилие", "Использование", "Прогиб, мм"), [
 ("Прогон, пролёт 6 м, шаг 1,8 м", purlin['name'], f"M = {purlin['M']:.0f} кНм", num(purlin['use']), f"{purlin['defl']:.0f}"),
 ("Стойка фахверка, 9,8 м", post['name'], f"M = {post['M']:.0f} кНм", num(post['use']), f"{post['defl']:.0f}"),
 ("Диагональ связей (растяжение)", br['name'], f"T = {br['T']:.0f} кН", num(br['use']), "—"),
 ("Распорка по карнизу (сжатие)", br["strut"]["name"], f"N = {br['strut']['N']:.0f} кН", num(br["strut"]["use"]), "—")])}
<p>Прогон проверен только на равномерный снег: у стойки с мешком и от ветрового отсоса требуется отдельная
проверка. Узлы рассчитаны отдельно (Sportcentr_uzly).</p>

<h2>8. Снеговой мешок на кровле блока</h2>
<p>Перепад между карнизом зала и кровлей блока h = {num(h_drift)} м, коэффициент μ = {num(mu)} (вместо 0,8),
длина мешка {ls:.0f} м. Нагрузка учтена в балке покрытия. Южный скат зала сбрасывает воду и снег в сторону блока:
<b>нужны жёлоб или ендова с водостоками, снегозадержатели и обогрев водостока.</b></p>

<h2>9. Балки блока Б1 (двухпролётная, 4,8 + 7,2 м)</h2>
{table(("Показатель", "Перекрытие", "Покрытие"), [
 ("M на опоре, кНм", f"{bf['env']['Msup']:.0f}", f"{rf['env']['Msup']:.0f}"),
 ("M в большом пролёте, кНм", f"{bf['env']['Mspan'][1]:.0f}", f"{rf['env']['Mspan'][1]:.0f}"),
 ("Поперечная сила, кН (предел бетона)", f"{bf['env']['V']:.0f} ({bf['VRdmax']:.0f})", f"{rf['env']['V']:.0f} ({rf['VRdmax']:.0f})"),
 ("Арматура на опоре", f"{bf['sup']['n']}Ø25", f"{rf['sup']['n']}Ø25"),
 ("Арматура в пролёте", f"{bf['span']['n']}Ø25", f"{rf['span']['n']}Ø25"),
 ("Хомуты Ø10, шаг, мм", bf['stirrup'], rf['stirrup']),
 ("l/d факт. (предел)", f"{num(bf['ld'], 1)} ({num(bf['ld_limit'], 1)})", f"{num(rf['ld'], 1)} ({num(rf['ld_limit'], 1)})")])}
<p>Нагрузки перекрытия: постоянная 7,5 кПа с плитой, полезная 3,0 кПа (кафе) и 5,0 кПа (тренажёрный зал).
Покрытие: постоянная 6,5 кПа и снег. Ветровые и горизонтальные нагрузки на каркас блока не рассчитаны.</p>

<h2>10. Средняя колонна блока К1, 400 × 400, 8Ø16</h2>
<p>N = {c['N']:.0f} кН, M с учётом эксцентриситета и гибкости = {c['M']:.0f} кНм, M<sub>Rd</sub> = {c['MRd']:.0f} кНм.
Использование {num(c['use'])}.</p>

<h2>11. Фундаменты (предварительно)</h2>
{table(("Марка", "Назначение", "B × L, м", "Давление ср./макс., кПа"), [
 (k, v['use'], f"{num(v['B'], 1)} × {num(v['L'], 1)}", f"{v['q']:.0f} / {v['qmax']:.0f}") for k, v in sorted(P.items())])}
<p>Размеры получены по давлению на грунт при заложении 1,8 м от пола. Осадки, продавливание, армирование,
промерзание и сдвиг не проверены. Фундаменты осей В и Г объединены, так как оси расположены в 900 мм;
это нужно согласовать с деформационным швом.</p>

<h2>12. Что осталось сделать</h2>
<ul><li>Подтвердить снег, ветер, грунт и сейсмичность и пересчитать.</li>
<li>Проверить край бетона у анкеров и армирование фундаментов (узлы см. в отдельной записке).</li>
<li>Проверить плиту, крайние колонны, лестницы и горизонтальную устойчивость блока.</li>
<li>Проверить огнестойкость и предусмотреть огнезащиту стали.</li>
<li>Проверить модель в сертифицированной расчётной программе.</li></ul>
"""
    css = """body{font-family:sans-serif;font-size:9.2pt;line-height:1.3}
h1{font-size:16pt;margin:0 0 6pt} h2{font-size:11.5pt;margin:11pt 0 4pt}
table{width:100%;border-collapse:collapse} th{text-align:left;border-bottom:1pt solid #333;padding:2pt 3pt}
td{border-bottom:0.4pt solid #bbb;padding:2pt 3pt}"""
    story = pymupdf.Story(html=html, user_css=css)
    writer = pymupdf.DocumentWriter(str(HERE / "Sportcentr_raschet.pdf"))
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
    doc.saveas(HERE / "Sportcentr_KR.dxf")
    preview([n for n in doc.layouts.names_in_taborder() if n != "Model"])
    report()
    print("pads", {k: (v["B"], v["L"]) for k, v in P.items()})
    print("report pages", len(pymupdf.open(HERE / "Sportcentr_raschet.pdf")))
