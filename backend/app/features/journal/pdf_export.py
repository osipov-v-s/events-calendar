"""Render the journal directly to portrait A4, independent of printer drivers."""

from base64 import b64decode
from io import BytesIO
from os import environ
from pathlib import Path
from threading import Lock

from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

from .excel_io import layout

WIDTH, HEIGHT = A4
MARGIN = 39
INNER = WIDTH - 2 * MARGIN
# ReportLab's TrueType font objects hold document-specific subset state.
render_lock = Lock()


def register_fonts():
    folder = Path(environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    dejavu = Path(environ.get("CALENDAR_PDF_FONT_DIR", "/usr/share/fonts/truetype/dejavu"))
    for face in ("arial", "arialbd", "times", "timesbd"):
        if face not in pdfmetrics.getRegisteredFontNames():
            path = folder / (face + ".ttf")
            if not path.exists():
                path = dejavu / ("DejaVuSans-Bold.ttf" if face.endswith("bd") else "DejaVuSans.ttf")
            pdfmetrics.registerFont(TTFont(face, str(path)))


def wrap(text, face, size, width):
    lines = []
    for paragraph in text.split("\n"):
        line = ""
        for word in paragraph.split():
            candidate = (line + " " + word).strip()
            if pdfmetrics.stringWidth(candidate, face, size) <= width:
                line = candidate
                continue
            if line:
                lines.append(line)
            line = ""
            for char in word:
                if line and pdfmetrics.stringWidth(line + char, face, size) > width:
                    lines.append(line)
                    line = ""
                line += char
        lines.append(line)
    return lines


def prepare(page):
    rows = []
    for r, points in page.heights.items():
        cells = []
        for a, b, value, fmt in page.rows[r]:
            x, w = a * INNER / 100, (b - a) * INNER / 100
            font = fmt.font
            face = "times" if font.name == "Times New Roman" else "arial"
            if font.bold:
                face += "bd"
            size = font.height / 20
            text = str(value)
            if fmt.alignment.shri:
                size = min(size, (w - 6) / max(1, pdfmetrics.stringWidth(text, face, 1)))
                lines = [text]
            else:
                lines = wrap(text, face, size, w - 6)
            points = max(points, 4 + len(lines) * size * 1.16)
            cells.append((x, w, fmt, face, size, lines))
        rows.append((points, cells))
    return rows


def draw_page(canvas, page, number, logo):
    rows = prepare(page)
    canvas.saveState()
    canvas.translate(MARGIN, HEIGHT - MARGIN)
    scale = min(1, (HEIGHT - 2 * MARGIN - 27) / sum(h for h, _ in rows))
    canvas.scale(1, scale)
    canvas.setLineWidth(0.55)
    y = 0
    for r, (h, cells) in enumerate(rows):
        if number == 1 and r == 2 and logo:
            png = b64decode(logo.split(",", 1)[1], validate=True)
            canvas.drawImage(ImageReader(BytesIO(png)), (INNER - 140) / 2, y - 100, 140, 100, mask="auto")
        y -= h
        for x, w, fmt, face, size, lines in cells:
            if fmt.pattern.pattern:
                canvas.setFillGray(0.85)
                canvas.rect(x, y, w, h, stroke=0, fill=1)
                canvas.setFillGray(0)
            if fmt.borders.left:
                canvas.rect(x, y, w, h)
            elif fmt.borders.bottom:
                canvas.line(x, y, x + w, y)
            canvas.setFont(face, size)
            baseline = y + h / 2 + (len(lines) - 1) * size * 0.58 - size * 0.34
            for line in lines:
                if fmt.alignment.horz == 1:
                    canvas.drawString(x + 3, baseline, line)
                else:
                    canvas.drawCentredString(x + w / 2, baseline, line)
                baseline -= size * 1.16
    canvas.restoreState()
    if number >= 3:
        canvas.setFont("arialbd", 11)
        if number % 2:
            canvas.drawRightString(WIDTH - MARGIN, MARGIN, str(number))
        else:
            canvas.drawString(MARGIN, MARGIN, str(number))
    canvas.showPage()


def journal_pdf(payload):
    with render_lock:
        register_fonts()
        buffer = BytesIO()
        canvas = Canvas(buffer, pagesize=A4)
        canvas.setTitle("Журнал внеурочной деятельности")
        for number, page in enumerate(layout(payload), 1):
            draw_page(canvas, page, number, payload["school"].get("logo"))
        canvas.save()
        return buffer.getvalue()
