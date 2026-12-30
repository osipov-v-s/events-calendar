"""Одна печатная страница на лист. Раскладка общая с PDF и XLS."""

from base64 import b64decode
from io import BytesIO

from openpyxl import Workbook
from openpyxl.drawing.image import Image
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .excel_io import layout


def journal_xlsx(payload):
    book = Workbook()
    book.remove(book.active)
    thin = Side(style="thin")
    for n, page in enumerate(layout(payload), 1):
        ws = book.create_sheet(f"{n} {page.name}"[:31])
        ws.sheet_view.showGridLines = False
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_setup.paperSize = ws.PAPERSIZE_A4
        ws.page_setup.fitToWidth = ws.page_setup.fitToHeight = 1
        ws.print_options.horizontalCentered = True
        ws.page_margins.left = ws.page_margins.right = 0.4
        if n >= 3:
            ws.oddFooter.center.text = str(n)
        if n == 1 and payload["school"].get("logo"):
            image = Image(BytesIO(b64decode(payload["school"]["logo"].split(",")[-1])))
            image.width, image.height = 140, 100
            ws.add_image(image, "E3")
        for i, (x, y) in enumerate(zip(page.edges, page.edges[1:]), 1):
            ws.column_dimensions[get_column_letter(i)].width = y - x
        for r, height in page.heights.items():
            ws.row_dimensions[r + 1].height = min(409, height)
            for left, right, value, fmt in page.rows[r]:
                col, last = page.edges.index(left) + 1, page.edges.index(right)
                cell = ws.cell(r + 1, col, value)
                # Даже введённая вручную тема с начальным "=" остаётся текстом.
                if isinstance(value, str):
                    cell.data_type = "s"
                cell.font = Font(name=fmt.font.name, size=fmt.font.height / 20, bold=bool(fmt.font.bold))
                cell.alignment = Alignment(
                    horizontal={1: "left", 3: "right"}.get(fmt.alignment.horz, "center"),
                    vertical="center",
                    wrap_text=True,
                )
                if fmt.borders.left:
                    cell.border = Border(left=thin, right=thin, top=thin, bottom=thin)
                if fmt.pattern.pattern:
                    cell.fill = PatternFill("solid", fgColor="E4E9F3")
                if col != last:
                    ws.merge_cells(start_row=r + 1, end_row=r + 1, start_column=col, end_column=last)
    output = BytesIO()
    book.save(output)
    return output.getvalue()
