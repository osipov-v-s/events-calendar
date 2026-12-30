import os
from collections.abc import Sequence
from datetime import date, datetime
from functools import lru_cache
from html import escape
from io import BytesIO
from itertools import zip_longest
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    LongTable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    TableStyle,
)

from app.models import Event, User

TABLE_WIDTHS = [154, 93, 183, 183, 80, 72]
CELL_PADDING = 8


@lru_cache(maxsize=1)
def register_fonts() -> None:
    if directory := os.environ.get("CALENDAR_PDF_FONT_DIR"):
        regular, bold = (Path(directory) / name for name in ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf"))
    elif os.name == "nt":
        fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        regular, bold = fonts / "arial.ttf", fonts / "arialbd.ttf"
    else:
        fonts = Path("/usr/share/fonts/truetype/dejavu")
        regular, bold = fonts / "DejaVuSans.ttf", fonts / "DejaVuSans-Bold.ttf"
    pdfmetrics.registerFont(TTFont("Calendar", str(regular)))
    pdfmetrics.registerFont(TTFont("CalendarBold", str(bold)))
    # В системном Arial для Windows нет нужных знаков.
    marks = regular.with_name("seguisym.ttf") if regular.name == "arial.ttf" else regular
    pdfmetrics.registerFont(TTFont("CalendarMarks", str(marks)))


def add_footer(canvas, document):
    canvas.setFont("Calendar", 9)
    canvas.setFillColor(colors.HexColor("#4c5871"))
    canvas.drawString(document.leftMargin, 20, "Календарь мероприятий")
    canvas.drawRightString(document.pagesize[0] - document.rightMargin, 20, f"Стр. {document.page}")


def coorganizer_cells(coorganizers: Sequence[User], style: ParagraphStyle):
    # Если список длинный, делим его на строки, чтобы сохранить данные мероприятия на каждой странице.
    width = TABLE_WIDTHS[2] - 2 * CELL_PADDING
    lines = []
    for member in coorganizers:
        name = escape(member.full_name)
        candidate = Paragraph("<br/>".join([*lines, name]), style)
        if lines and candidate.wrap(width, 300)[1] > 300:
            yield Paragraph("<br/>".join(lines), style)
            lines = []
        lines.append(name)
    yield Paragraph("<br/>".join(lines) or "-", style)


def render_report(
    events: Sequence[Event], start: date, end: date, person: User | None = None, *, now: datetime, reasons=False
) -> bytes:
    register_fonts()
    output = BytesIO()
    title = "Мероприятия за период" if person is None else "Участие в мероприятиях"
    document = SimpleDocTemplate(
        output,
        pagesize=landscape(A4),
        title=title,
        leftMargin=32,
        rightMargin=32,
        topMargin=32,
        bottomMargin=40,
    )
    text = ParagraphStyle(
        "CalendarText",
        fontName="Calendar",
        fontSize=9,
        leading=13,
        textColor=colors.HexColor("#202943"),
    )
    heading = ParagraphStyle(
        "CalendarHeading",
        parent=text,
        fontName="CalendarBold",
        fontSize=21,
        leading=26,
    )
    header = ParagraphStyle(
        "CalendarHeader",
        parent=text,
        fontName="CalendarBold",
        textColor=colors.white,
    )
    story = [
        Paragraph(title, heading),
        Spacer(1, 7),
        Paragraph(f"Период {start:%d.%m.%Y} - {end:%d.%m.%Y} · Всего мероприятий: {len(events)}", text),
    ]
    if person:
        story.append(Paragraph(f"Участник: {escape(person.full_name)} ({person.phone})", text))
    story.append(Spacer(1, 18))

    if not events:
        story.append(Paragraph("За выбранный период мероприятий нет.", text))
    else:
        mark = ParagraphStyle(
            "CalendarMark", parent=text, fontName="CalendarMarks", fontSize=13, leading=15, alignment=TA_CENTER
        )
        story.append(
            Paragraph("Явка учитывается по ответам «Приду». До начала мероприятия в графе явки стоит тире.", text)
        )
        story.append(Spacer(1, 8))
        columns = ("Мероприятие", "Дата и время", "Ответственные", "Соорганизаторы", "Проведено", "Явка, чел.")
        rows = [[Paragraph(label, header) for label in columns]]
        people = [[Paragraph(label, header) for label in ("Мероприятие", "Участник", "Роль", "Ответ", "Явка")]]
        for event in events:
            title = escape(event.title)
            when = f"{event.date:%d.%m.%Y}<br/>{event.start_time:%H:%M} – {event.end_time:%H:%M}"
            status = ""
            attendance = event.attendance_ids(now)
            if attendance is not None:
                status = '<font color="#15704b">✓</font>' if event.is_held else '<font color="#b92441">✗</font>'
            answers = {r.user_id: r for r in event.responses}
            count = str(len(attendance)) if attendance is not None else "—"
            for index, pair in enumerate(
                zip_longest(
                    coorganizer_cells(event.leads, text), coorganizer_cells(event.coorganizers, text), fillvalue=""
                )
            ):
                label = title if not index else title + " (продолжение)"
                rows.append(
                    [
                        Paragraph(label, text),
                        Paragraph(when, text),
                        *pair,
                        Paragraph(status, mark),
                        Paragraph(count if not index else "", text),
                    ]
                )
            for role, members in (("Ответственный", event.leads), ("Соорганизатор", event.coorganizers)):
                for member in members:
                    reply = answers.get(member.id)
                    decision = "Нет ответа"
                    if reply and reply.coming is not None:
                        decision = "Приду" if reply.coming else "Не приду"
                        if reasons and reply.reason:
                            decision += " · " + reply.reason
                    fact = "—" if attendance is None else ("Да" if member.id in attendance else "Нет")
                    people.append(
                        [
                            Paragraph(value, text)
                            for value in (
                                title + "<br/>" + when,
                                escape(member.full_name),
                                role,
                                escape(decision),
                                fact,
                            )
                        ]
                    )
        tables = [(rows, TABLE_WIDTHS)]
        if len(people) > 1:
            tables.append((people, [180, 165, 105, 250, 65]))
        for data, widths in tables:
            if data is people:
                story.extend([Spacer(1, 18), Paragraph("Ответы и явка по подтверждениям", heading), Spacer(1, 10)])
            table = LongTable(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
            table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#303d66")),
                        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f1f4fb")]),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("LEFTPADDING", (0, 0), (-1, -1), CELL_PADDING),
                        ("RIGHTPADDING", (0, 0), (-1, -1), CELL_PADDING),
                        ("TOPPADDING", (0, 0), (-1, -1), 7),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                        ("LINEBELOW", (0, 1), (-1, -1), 0.3, colors.HexColor("#dce2ef")),
                    ]
                )
            )
            story.append(table)

    document.build(story, onFirstPage=add_footer, onLaterPages=add_footer)
    return output.getvalue()
