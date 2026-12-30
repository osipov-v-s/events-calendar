"""Read class lists and build printable Excel 97–2003 journals."""

import itertools
import re
import textwrap
from collections import defaultdict
from io import BytesIO
from zipfile import ZipFile

import xlrd
import xlwt

from .logo import JournalBook


def clean(v):
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return " ".join(str(v if v is not None else "").split())


def read_rows(data):
    if data.startswith(b"PK"):
        from openpyxl import load_workbook

        with ZipFile(BytesIO(data)) as z:
            if sum(i.file_size for i in z.infolist()) > 80_000_000:
                raise ValueError("Слишком большой файл.")
        book = load_workbook(BytesIO(data), read_only=True, data_only=True)
        try:
            for sheet in book.worksheets:
                if sheet.sheet_state == "visible":
                    yield sheet.title, sheet.iter_rows(max_col=40, values_only=True)
        finally:
            book.close()
    else:
        book = xlrd.open_workbook(file_contents=data, on_demand=True)
        try:
            for sheet in book.sheets():
                if not sheet.visibility:
                    yield sheet.name, (sheet.row_values(i, 0, 40) for i in range(sheet.nrows))
        finally:
            book.release_resources()


def parse_classes(data):
    classes = defaultdict(list)
    for title, rows in read_rows(data):
        name_cols = []
        class_col = None
        number_col = left_col = None
        for n, row in enumerate(rows):
            if n > 15000:
                raise ValueError("На листе больше 15 000 строк.")
            values = [clean(v) for v in row]
            if not name_cols:
                if n > 20:
                    break
                head = [re.sub("[^а-яёa-z]", "", x.lower()) for x in values]

                def col(*labels, columns=head):
                    return next((i for i, x in enumerate(columns) if x in labels), None)

                full = col(
                    "фио",
                    "фиоученика",
                    "фиоучащегося",
                    "фиообучающегося",
                    "фамилияимяотчество",
                    "фамилияимя",
                    "ученик",
                    "обучающийся",
                )
                class_col = col("класс", "названиекласса", "группа")
                number_col = next(
                    (i for i, v in enumerate(values) if v.lower().replace(" ", "") in ("№", "№п/п")), None
                )
                left_col = col("выбыл", "выбыла", "выбытие")
                if full is not None:
                    name_cols = [full]
                elif "фамилия" in head and "имя" in head:
                    name_cols = [i for i in (col("фамилия"), col("имя"), col("отчество")) if i is not None]
                continue
            values += [""] * 40
            # In numbered rosters a pupil who left loses the row number.
            # Numbered rows can carry renaming notes in the same column.
            if number_col is not None and left_col is not None and not values[number_col] and values[left_col]:
                continue
            name = clean(" ".join(values[i] for i in name_cols))
            if not name:
                continue
            group = values[class_col] if class_col is not None else title
            group = group.upper().replace(" ", "")
            if not group or len(group) > 31 or len(name) > 160:
                raise ValueError(f"Проверьте класс и ФИО на листе «{title}», строка {n + 1}.")
            classes[group].append(name)
    if not classes:
        raise ValueError(
            "Списки не найдены. Нужны заголовки «Класс» и «ФИО» или лист с названием класса и колонкой «ФИО»."
        )
    return classes


def binary(book):
    stream = BytesIO()
    book.save(stream)
    return stream.getvalue()


def template():
    book = xlwt.Workbook()
    sheet = book.add_sheet("Списки")
    for i, label in enumerate(["Класс", "ФИО"]):
        sheet.col(i).width = (15, 48)[i] * 256
        sheet.write(0, i, label, xlwt.easyxf("font: bold on; pattern: pattern solid, fore_colour ice_blue;"))
    for i, (group, name) in enumerate(
        [("5К", "Акимова Алёна Романовна"), ("5К", "Белов Иван Игоревич"), ("6А", "Ветрова Анна Олеговна")], 1
    ):
        sheet.write(i, 0, group)
        sheet.write(i, 1, name)
    return binary(book)


LESSONS_PER_SPREAD = 18


def spread_count(count):
    return (count + LESSONS_PER_SPREAD - 1) // LESSONS_PER_SPREAD


def parts(lessons):
    # Balance the last spread too, e.g. 34 lessons become 17 + 17.
    n = spread_count(len(lessons))
    size, extra = divmod(len(lessons), n)
    start = 0
    for i in range(n):
        stop = start + size + (i < extra)
        yield start, lessons[start:stop]
        start = stop


DIRECTIONS = [
    "Журнал внеурочной деятельности является основным документом учета работы факультативных групп в учреждениях общего образования. Он рассчитан на учебный год.",
    "Администрация учебного учреждения общего образования обеспечивает хранение журналов внеурочной деятельности и осуществляет систематический контроль за правильностью их ведения.",
    "Журнал ведется по каждой параллели классов. При большом количестве классов в параллели можно вести несколько журналов.",
    "Учитель, ведущий факультатив, систематически, четко и аккуратно делает в журнале соответствующие записи.",
]


def style(size, align="center", bold=False, grid=True, shade=False, face="Arial"):
    return xlwt.easyxf(
        f"font: name {face}, height {size * 20}, bold {int(bold)}; "
        f"alignment: horiz {align}, vert center, wrap on; "
        + ("borders: left thin, right thin, top thin, bottom thin; " if grid else "")
        + ("pattern: pattern solid, fore_colour gray25; " if shade else "")
    )


class PrintPage:
    """Logical A4 page. Columns are percentages of the printable width."""

    def __init__(self, name, widths):
        self.name = name
        self.edges = [0]
        for width in widths:
            self.edges.append(self.edges[-1] + width)
        self.rows = defaultdict(list)
        self.heights = {}

    def write(self, row, col, value, fmt):
        self.rows[row].append((self.edges[col], self.edges[col + 1], value, fmt))


def height(sheet, r, pt):
    sheet.heights[r] = pt


def page(book, name, widths):
    sheet = PrintPage(name, widths)
    book.append(sheet)
    return sheet


def line(sheet, row, last_col, text, fmt, points):
    sheet.rows[row].append((0, sheet.edges[last_col + 1], text, fmt))
    height(sheet, row, points)


def cover_pages(book, payload):
    school = payload["school"]
    cover = page(book, "Титульный лист", [10] * 10)

    def serif(size, bold=False, align="center"):
        return style(size, align, bold, grid=False, face="Times New Roman")

    line(cover, 0, 9, "МИНИСТЕРСТВО ПРОСВЕЩЕНИЯ РОССИЙСКОЙ ФЕДЕРАЦИИ", serif(11, True), 42)
    height(cover, 1, 46)
    # Keep the bitmap anchor rows at their native pixel height.
    for r in range(2, 10):
        height(cover, r, 12.75)
    height(cover, 10, 30)
    line(cover, 11, 9, "ЖУРНАЛ", serif(30, True), 43)
    line(cover, 12, 9, "ВНЕУРОЧНОЙ ДЕЯТЕЛЬНОСТИ", serif(20, True), 36)
    height(cover, 13, 34)
    field = serif(14)
    field.borders.bottom = xlwt.Borders.THIN
    caption = serif(10)
    fields = [
        (school["name"], "наименование общеобразовательной организации"),
        (school["city"], "город, село, район"),
        (school["region"], "край, область, округ, республика в составе РФ"),
        (payload["teacher"], "фамилия, имя, отчество педагога"),
    ]
    for i, (value, hint) in enumerate(fields):
        r = 14 + 2 * i
        line(cover, r, 9, value, field, 36 + 20 * max(0, len(textwrap.wrap(value, 54)) - 1))
        line(cover, r + 1, 9, "(" + hint + ")", caption, 18)
    height(cover, 22, 132)
    line(cover, 23, 9, school["year"] + " учебный год", serif(16, True), 34)

    guide = page(book, "Указания", [100])
    height(guide, 0, 145)
    guide.write(1, 0, "УКАЗАНИЯ", serif(18, True))
    height(guide, 1, 26)
    guide.write(2, 0, "к ведению журнала внеурочной деятельности", serif(16, True))
    height(guide, 2, 30)
    height(guide, 3, 20)
    paragraph = serif(14, align="left")
    for i, paragraph_text in enumerate(DIRECTIONS, 1):
        guide.write(i + 3, 0, f"{i}.  {paragraph_text}", paragraph)
        height(guide, i + 3, 86 if i <= 2 else 64)


def contents(book, payload):
    index = page(book, "Содержание", [6, 52, 12, 13, 17])
    line(index, 0, 4, "Содержание", style(18, bold=True, grid=False), 50)
    line(index, 1, 4, payload["teacher"], style(13, grid=False), 45)
    line(index, 2, 4, payload["period"], style(11, grid=False), 28)
    hdr, cell, left = style(10, bold=True, shade=True), style(11), style(11, "left")
    for j, label in enumerate(["№", "Курс", "Класс", "Часы", "Страницы"]):
        index.write(3, j, label, hdr)
    height(index, 3, 26)
    first = 4
    for n, entry in enumerate(payload["entries"], 1):
        count = len(entry["lessons"])
        last = first + 2 * spread_count(count) - 1
        for j, value in enumerate([n, entry["course"], entry["group"], count, f"{first}–{last}"]):
            index.write(n + 3, j, value, left if j == 1 else cell)
        height(
            index,
            n + 3,
            25 * max(len(textwrap.wrap(entry["course"], 40)), len(textwrap.wrap(entry["group"], 8)), 1),
        )
        first = last + 1


def layout(payload):
    book = []
    cover_pages(book, payload)
    if payload["school"].get("facing", True):
        contents(book, payload)
    page_number = len(book) + 1
    title = style(13, "left", True, False)
    sub = style(10, "left", False, False)
    header = style(9, bold=True, shade=True)
    normal, left = style(10), style(10, "left")
    name_style = style(10, "left")
    name_style.alignment.wrap = 0
    name_style.alignment.shri = 1
    absent, small = style(10, bold=True), style(9)

    for entry in payload["entries"]:
        students, lessons = entry["students"], entry["lessons"]
        if not 1 <= len(lessons) <= 250 or not 1 <= len(students) < 1000:
            raise ValueError("Проверьте число занятий (1–250) и учеников (1–999).")
        if any(len(s["marks"]) != len(lessons) for s in students):
            raise ValueError("Количество отметок не совпадает с количеством занятий.")
        for start, part in parts(lessons):
            count = len(part)
            width = 60 / count
            front = page(book, f"{page_number:02} Посещения", [4, 36] + [width] * count)
            back = page(book, f"{page_number + 1:02} Темы", [6, 14, 59, 21])
            interval = str(part[0]["number"])
            if count > 1:
                interval += "–" + str(part[-1]["number"])
            for sheet, end, heading in [
                (front, count + 1, "Посещаемость"),
                (back, 3, "Календарно-тематический план"),
            ]:
                main = f"{entry['group']}   /   {entry['course']}"
                detail = f"{heading}    •    Занятия № {interval}    •    {entry['schedule']}"
                line(sheet, 0, end, main, title, 24 * len(textwrap.wrap(main, 55)))
                line(sheet, 1, end, detail, sub, 19 * len(textwrap.wrap(detail, 81)))
                line(
                    sheet,
                    2,
                    end,
                    "Педагог: " + payload["teacher"],
                    sub,
                    19 * len(textwrap.wrap(payload["teacher"], 72)),
                )
            height(front, 3, 32)
            front.write(3, 0, "№", header)
            front.write(3, 1, "Фамилия, имя, отчество", header)
            for j, item in enumerate(part, 2):
                front.write(3, j, item["date"][:5].replace(".", "\n") if width < 7 else item["date"][:5], header)
            for i, student in enumerate(students, 4):
                long_name = len(student["name"]) > 42
                lines = len(textwrap.wrap(student["name"], 28)) if long_name else 1
                height(front, i, max(min(29, 652 / len(students)), 15 * lines))
                front.write(i, 0, i - 3, small)
                front.write(i, 1, student["name"], left if long_name else name_style)
                for j, mark in enumerate(student["marks"][start : start + count], 2):
                    front.write(i, j, mark, absent if mark == "Н" else normal)
            legend = "Присутствие: +     Отсутствие: Н"
            line(
                front,
                i + 1,
                count + 1,
                f"{legend}     |     Учеников: {len(students)}     |     {payload['period']}",
                sub,
                25,
            )
            for j, text in enumerate(["№", "Дата", "Тема занятия", "Заметки учителя"]):
                back.write(3, j, text, header)
            height(back, 3, 30)
            for i, item in enumerate(part, 4):
                lines = max(len(textwrap.wrap(item["topic"], 44)), len(textwrap.wrap(item["note"], 18)), 1)
                height(back, i, max(15 * lines + 3, min(55, 646 / count)))
                for j, val in enumerate([item["number"], item["date"], item["topic"], item["note"]]):
                    back.write(i, j, val, normal if j < 2 else left)
            line(
                back,
                i + 1,
                3,
                f"На странице: {count} ч.    /    За период: {len(lessons)} ч.    /    Программа: {entry['hours']} ч.       Подпись ______________",
                sub,
                28,
            )
            page_number += 2
    # Последний раздел одинаковый на бумаге и в Excel.
    reviews = payload["reviews"]
    for start in range(0, max(1, len(reviews)), 5):
        sheet = page(book, "Контроль", [16, 24, 60])
        line(sheet, 0, 2, "Контроль", title, 36)
        line(sheet, 1, 2, payload["teacher"], sub, 32)
        for j, label in enumerate(["Дата", "Проверяющий", "Программа и замечание"]):
            sheet.write(2, j, label, header)
        height(sheet, 2, 28)
        for i in range(5):
            entry = reviews[start + i] if start + i < len(reviews) else ["", "", ""]
            for j, text in enumerate(entry):
                sheet.write(i + 3, j, text, left)
            height(sheet, i + 3, max(115, 14 * len(textwrap.wrap(entry[2], 45))))
    return book


def journal(payload):
    from copy import deepcopy

    pages = layout(payload)
    if len(pages) > 1000 or sum(len(p.heights) + 3 for p in pages) > 65536:
        raise ValueError("Превышен размер листа Excel. Скачайте PDF или сократите период.")
    book = JournalBook(style_compression=2)
    sheet = book.add_sheet("Журнал")
    sheet.show_grid = False
    sheet.portrait = True
    sheet.paper_size_code = 9
    # Fit-to-page ignores manual breaks. Keep all spreads in one print job.
    sheet.fit_num_pages = False
    sheet.print_scaling = 90
    sheet.left_margin = sheet.right_margin = 0.5
    sheet.top_margin = sheet.bottom_margin = 0.45
    sheet.header_str = sheet.footer_str = b""
    sheet.print_centered_horz = True
    sheet.print_centered_vert = True

    # A common grid preserves the exact column boundaries of different tables.
    stops = sorted({round(x * 7) for p in pages for x in p.edges})
    columns = {pos: i for i, pos in enumerate(stops)}
    for col, (start, end) in enumerate(itertools.pairwise(stops)):
        sheet.col(col).width = round((end - start) * 256 / 7)
    if payload["school"].get("logo"):
        book.logo(sheet, payload["school"]["logo"], columns[280], columns[420])

    row = 0

    def add_row(points):
        nonlocal row
        sheet.row(row).height_mismatch = True
        sheet.row(row).height = min(8180, max(1, int(points * 20)))
        row += 1

    breaks, fonts = [], {}
    footers = [style(11, align, True, False) for align in ("left", "right")]
    for number, p in enumerate(pages, 1):
        if row:
            breaks.append((row, 0, 255))
        total = sum(p.heights.values())
        scale = min(1, 768 / total)
        for r, points in p.heights.items():
            for x1, x2, value, fmt in p.rows[r]:
                first, last = columns[round(x1 * 7)], columns[round(x2 * 7)] - 1
                if scale < 1:
                    size = max(20, int(fmt.font.height * scale))
                    key = (id(fmt), size)
                    if key not in fonts:
                        fonts[key] = deepcopy(fmt)
                        fonts[key].font.height = size
                    fmt = fonts[key]
                if first == last:
                    sheet.write(row, first, value, fmt)
                else:
                    sheet.write_merge(row, row, first, last, value, fmt)
            add_row(points * scale)
        if number >= 3:
            # Blank filler rows have a maximum height of 409 points in BIFF8.
            space = 774 - total * scale
            while space > 400:
                add_row(400)
                space -= 400
            add_row(space)
            sheet.write_merge(row, row, 0, len(stops) - 2, str(number), footers[number % 2])
            add_row(24)
    sheet.horz_page_breaks = breaks
    return binary(book)
