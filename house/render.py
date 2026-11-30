"""Render the three A3 layouts of the DXF to a PDF (true 1:50) and PNG previews."""
import sys
from pathlib import Path

import ezdxf
import pymupdf
from ezdxf.addons.drawing import Frontend, RenderContext, layout, pymupdf as backend_mod
from ezdxf.addons.drawing.config import BackgroundPolicy, ColorPolicy, Configuration
from ezdxf.math import BoundingBox2d

here = Path(__file__).parent
doc = ezdxf.readfile(here / "Dom_u_berezy.dxf")
png_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else None
pdf = pymupdf.open()
for n, name in enumerate(["01_План", "02_Разрез_А-А", "03_Фасад_Юг"], 1):
    backend = backend_mod.PyMuPdfBackend()
    config = Configuration(background_policy=BackgroundPolicy.WHITE,
                           color_policy=ColorPolicy.BLACK)
    Frontend(RenderContext(doc), backend, config=config).draw_layout(doc.layouts.get(name))
    data = backend.get_pdf_bytes(
        layout.Page(420, 297, layout.Units.mm),
        settings=layout.Settings(fit_page=False, scale=1),
        render_box=BoundingBox2d([(0, 0), (420, 297)]),
    )
    page = pymupdf.open("pdf", data)
    pdf.insert_pdf(page)
    if png_dir:
        page[0].get_pixmap(dpi=150).save(png_dir / f"sheet{n}.png")
pdf.save(here / "Dom_u_berezy_preview.pdf")
print("pages", len(pdf))
