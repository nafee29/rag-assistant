"""Turn the Markdown sources into PDFs, including one that looks scanned.

Run from the backend folder: uv run python ../sample_docs/build.py
"""

import io
import random
import re
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image, ImageFilter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

HERE = Path(__file__).parent
STYLES = getSampleStyleSheet()
BODY = ParagraphStyle("Body", parent=STYLES["BodyText"], fontSize=10.5, leading=15, spaceAfter=6)
CELL = ParagraphStyle("Cell", parent=BODY, fontSize=9.5, leading=12, spaceAfter=0)
HEAD = ParagraphStyle("Head", parent=CELL, fontName="Helvetica-Bold", textColor=colors.white)


def read(path: Path) -> tuple[dict[str, str], str]:
    _, front, body = path.read_text().split("---\n", 2)
    return dict(line.split(": ", 1) for line in front.strip().splitlines()), body.strip()


def table(rows: list[str]) -> Table:
    cells = [[c.strip() for c in r.strip("|").split("|")] for r in rows if not r.startswith("|--")]
    data = [[Paragraph(c, HEAD if i == 0 else CELL) for c in row] for i, row in enumerate(cells)]
    result = Table(data, colWidths=[170 * mm / len(cells[0])] * len(cells[0]), repeatRows=1)
    result.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#22405c")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#9aa7b4")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return result


def render(meta: dict[str, str], body: str) -> bytes:
    def furniture(canvas: Canvas, doc: SimpleDocTemplate) -> None:
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.grey)
        canvas.drawString(20 * mm, 287 * mm, "Larkfield Robotics (fictional company)")
        canvas.drawRightString(190 * mm, 10 * mm, f"Page {doc.page}")

    story = [
        Paragraph(meta["title"], STYLES["Title"]),
        Paragraph(
            f"Version {meta['version']}. Effective from {meta['effective']}. "
            f"Owner: {meta['owner']}.",
            BODY,
        ),
        Spacer(1, 4 * mm),
    ]
    for block in re.split(r"\n\n|(?<=\n)(?=#)", body):
        block = block.strip()
        if block.startswith("#"):
            head, _, rest = block.partition("\n")
            level = len(head) - len(head.lstrip("#"))
            story.append(Paragraph(head.lstrip("# "), STYLES[f"Heading{level + 1}"]))
            block = rest.strip()
        if block.startswith("|"):
            story += [table(block.splitlines()), Spacer(1, 4 * mm)]
        elif re.match(r"\d+\. ", block):
            story += [Paragraph(line, BODY) for line in block.splitlines()]
        elif block:
            story.append(Paragraph(block.replace("\n", " "), BODY))
    out = io.BytesIO()
    SimpleDocTemplate(
        out, pagesize=A4, title=meta["title"], leftMargin=20 * mm, rightMargin=20 * mm, invariant=1
    ).build(story, onFirstPage=furniture, onLaterPages=furniture)
    return out.getvalue()


def scan(pdf: bytes) -> bytes:
    """Photographed-looking pages: slightly crooked, blurred and speckled, with no text layer."""
    rng = random.Random(7)  # noqa: S311
    pages = []
    for page in pdfium.PdfDocument(pdf):
        image = page.render(scale=2).to_pil().convert("L")
        image = image.rotate(0.6, fillcolor=250, resample=Image.Resampling.BICUBIC)
        image = image.filter(ImageFilter.GaussianBlur(0.6))
        for _ in range(500):
            image.putpixel((rng.randrange(image.width), rng.randrange(image.height)), 90)
        pages.append(image)
    out = io.BytesIO()
    pages[0].save(out, "PDF", resolution=144, save_all=True, append_images=pages[1:])
    return out.getvalue()


if __name__ == "__main__":
    for source in sorted((HERE / "src").glob("*.md")):
        meta, body = read(source)
        pdf = render(meta, body)
        if meta.get("scanned"):
            pdf = scan(pdf)
        target = HERE / f"{source.stem}.pdf"
        target.write_bytes(pdf)
        print(f"{target.name}: {len(pdf) // 1024} KB")
