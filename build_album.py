"""Сводный альбом портфолио (PDF, A3) и картинки для README.

Листы берутся из PDF-просмотров чертежей, числа по спортцентру — из расчётных модулей.
"""
import sys
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parent
SPORT, HOUSE, IMG = ROOT / "sport_center", ROOT / "house", ROOT / "docs" / "img"
sys.path.insert(0, str(SPORT))

import build_sport as bs  # noqa: E402
import nodes  # noqa: E402

A3 = pymupdf.paper_rect("a3-l")
RENDERS = [("01_courtyard", "Вид со двора"), ("02_aerial", "Вид сверху"),
           ("03_interior", "Кухня-гостиная"), ("04_cutaway", "План в разрезе")]
CSS = """body{font-family:sans-serif;font-size:11pt;line-height:1.4}
h1{font-size:22pt;margin:0 0 10pt} h2{font-size:13pt;margin:12pt 0 5pt}
table{width:100%;border-collapse:collapse} th{text-align:left;border-bottom:1pt solid #333;padding:3pt 4pt}
td{border-bottom:0.4pt solid #bbb;padding:3pt 4pt}"""


def num(v, n=1):
    return f"{v:.{n}f}".replace(".", ",")


def table(head, rows):
    out = "<table><tr>" + "".join(f"<th>{h}</th>" for h in head) + "</tr>"
    for r in rows:
        out += "<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>"
    return out + "</table>"


def convert_renders():
    """PNG renders carry local file paths in their metadata; publish clean JPG copies."""
    for name, _ in RENDERS:
        png = HOUSE / "renders" / f"{name}.png"
        if png.exists():
            pix = pymupdf.Pixmap(str(png))
            if pix.alpha:
                pix = pymupdf.Pixmap(pix, 0)
            pix.save(str(png.with_suffix(".jpg")), jpg_quality=88)


def text_page(album, left, right=""):
    page = album.new_page(width=A3.width, height=A3.height)
    for rect, html in ((pymupdf.Rect(60, 55, 570, 800), left), (pymupdf.Rect(630, 55, 1130, 800), right)):
        if html:
            spare, _ = page.insert_htmlbox(rect, html, css=CSS, scale_low=1)
            if spare < 0:
                raise RuntimeError("album text does not fit on the page")


def add_sheets(album, pdf, titles, toc):
    source = pymupdf.open(pdf)
    if len(source) != len(titles):
        raise RuntimeError(f"{pdf.name}: {len(source)} sheets, {len(titles)} titles")
    for i, title in enumerate(titles):
        page = album.new_page(width=A3.width, height=A3.height)
        page.show_pdf_page(page.rect, source, i)
        toc.append([2, title, len(album)])


def main():
    convert_renders()
    N = nodes.run()
    R, E = N["R"], N["eaves"]
    d = R["frame"]
    worst = max(c["use"] for c in d["checks"].values())

    ar = ["План 1 этажа", "План 2 этажа", "Разрезы 1–1 и 2–2", "Фасады 1–9 и 9–1", "Торцевые фасады"]
    kr = ["КР-1. Фундаменты", "КР-2. Покрытие и перекрытие", "КР-3. Рама, связи, сечения"]
    joints = ["КР-4. Карниз и конёк", "КР-5. Базы колонн", "КР-6. Вторичные и ж/б узлы"]
    house = ["План с мебелью", "Разрез А–А", "Южный фасад"]
    p_ar = 3
    p_kr = p_ar + len(ar)
    p_joints = p_kr + len(kr)
    p_house = p_joints + len(joints)
    p_renders = p_house + 1 + len(house)
    last = p_renders + len(RENDERS) - 1

    album, toc = pymupdf.open(), [[1, "Обложка", 1]]
    text_page(album, f"""
<h1>Портфолио: два учебных проекта</h1>
<p>Чертежи, расчёты и визуализации, выполненные программно на Python (ezdxf, NumPy) и в Blender
с помощью ИИ-ассистента Claude.</p>
<h2>Содержание</h2>
{table(("Раздел", "Страницы"), [
    ("Спортивно-общественный центр в г. Семей", f"2–{p_house - 1}"),
    ("— планы, разрезы, фасады", f"{p_ar}–{p_kr - 1}"),
    ("— конструкции", f"{p_kr}–{p_joints - 1}"),
    ("— узлы", f"{p_joints}–{p_house - 1}"),
    ("Дом у берёзы: чертежи", f"{p_house}–{p_renders - 1}"),
    ("Дом у берёзы: визуализации", f"{p_renders}–{last}")])}
<p><b>Учебные проекты. Не для строительства.</b></p>""")

    text_page(album, f"""
<h1>Спортивно-общественный центр</h1>
<p>г. Семей, учебный эскизный проект. Зал 48 × 30 м и двухэтажный блок помещений 48 × 12 м:
баскетбол и волейбол, фитнес, групповые занятия, кафе.</p>
{table(("Показатель", "Значение"), [
    ("Площадь помещений", f"{bs.TOTAL1 + bs.TOTAL2:.0f} м²"),
    ("в том числе спортивный зал", f"{num(bs.HALL_AREA)} м²"),
    ("Площадь застройки", f"{bs.FOOTPRINT:.0f} м²"),
    ("Каркас зала", "стальные рамы пролётом 30 м, шаг 6 м"),
    ("Каркас блока", "монолитный железобетон")])}
<h2>Результаты расчёта (предварительные)</h2>
{table(("Показатель", "Значение"), [
    ("Колонна / ригель", f"{d['col'].name} / {d['raf'].name}"),
    ("Наибольшее использование элементов рамы", num(worst, 2)),
    ("Прогиб конька (предел)", f"{d['ridge']:.0f} мм ({d['limit_ridge']:.0f} мм)"),
    ("Карнизный узел: момент / несущая способность", f"{E['M_Ed']:.0f} / {E['M_Rd']:.0f} кНм"),
    ("Отрыв базы в связевом шаге", f"{R['uplift']['braced']:.0f} кН")])}""", """
<h2>Что принято предположительно</h2>
<ul><li>Снеговая и ветровая нагрузки для Семея и сопротивление грунта.</li>
<li>Частные коэффициенты: рекомендуемые или британские, не из Национальных приложений РК.</li>
<li>Свойства стальных профилей взяты по памяти; колонна — британский профиль UKB.</li></ul>
<h2>Что не сделано</h2>
<ul><li>Генплан и 3D-модель центра.</li>
<li>Сейсмика, огнестойкость, жёсткость узлов, край бетона у анкеров.</li>
<li>Стеновые ригели, плита, лестницы, крайние колонны, армирование фундаментов.</li>
<li>Проверка в сертифицированной расчётной программе и в AutoCAD.</li></ul>
<h2>Масштаб листов</h2>
<p>Листы центра начерчены на формате A1 и уменьшены здесь до A3: фактический масштаб вдвое мельче
указанного на листе. Пояснительные записки приложены отдельными PDF-файлами.</p>""")
    toc.append([1, "Спортивно-общественный центр", 2])
    add_sheets(album, SPORT / "Sportcentr_AR_preview.pdf", ar, toc)
    add_sheets(album, SPORT / "Sportcentr_KR_preview.pdf", kr, toc)
    add_sheets(album, SPORT / "Sportcentr_uzly_preview.pdf", joints, toc)

    text_page(album, """
<h1>Дом у берёзы</h1>
<p>Одноэтажный Г-образный жилой дом. Учебный проект: чертежи в DXF, 3D-модель и визуализации.
Модель строится из той же геометрии плана, что и чертежи.</p>
<table><tr><th>Показатель</th><th>Значение</th></tr>
<tr><td>Комнаты и холл</td><td>109,6 м²</td></tr>
<tr><td>Терраса</td><td>15,1 м²</td></tr>
<tr><td>Высота помещений</td><td>3,0 и 2,7 м</td></tr>
<tr><td>Помещения</td><td>кухня-гостиная, спальня, детская, кабинет, ванная, постирочная, холл, тамбур</td></tr></table>
<p>Высотные отметки, кроме высот помещений, приняты условно.</p>""")
    toc.append([1, "Дом у берёзы", p_house])
    add_sheets(album, HOUSE / "Dom_u_berezy_preview.pdf", house, toc)
    for name, title in RENDERS:
        page = album.new_page(width=A3.width, height=A3.height)
        page.insert_image(pymupdf.Rect(60, 30, A3.width - 60, A3.height - 70),
                          filename=str(HOUSE / "renders" / f"{name}.jpg"))
        page.insert_htmlbox(pymupdf.Rect(60, A3.height - 55, A3.width - 60, A3.height - 25),
                            f"<p>{title}</p>", css=CSS)
        toc.append([2, title, len(album)])
    assert len(album) == last, (len(album), last)

    album.set_toc(toc)
    album.set_metadata({"title": "Портфолио: два учебных проекта"})
    album.subset_fonts()
    album.save(ROOT / "Portfolio_album.pdf", garbage=4, deflate=True)

    IMG.mkdir(parents=True, exist_ok=True)
    previews = [("sport_plan", SPORT / "Sportcentr_AR_preview.pdf", 0),
                ("sport_section", SPORT / "Sportcentr_AR_preview.pdf", 2),
                ("sport_facades", SPORT / "Sportcentr_AR_preview.pdf", 3),
                ("sport_frame", SPORT / "Sportcentr_KR_preview.pdf", 2),
                ("sport_nodes", SPORT / "Sportcentr_uzly_preview.pdf", 0),
                ("house_plan", HOUSE / "Dom_u_berezy_preview.pdf", 0)]
    for name, pdf, i in previews:
        page = pymupdf.open(pdf)[i]
        zoom = 1600 / page.rect.width
        page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom)).save(str(IMG / f"{name}.png"))
    print("album pages", len(album))


if __name__ == "__main__":
    main()
