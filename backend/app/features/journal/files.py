import base64
from datetime import date
from io import BytesIO
from typing import Literal

from fastapi import APIRouter, Body, HTTPException, Response
from PIL import Image, ImageOps
from sqlalchemy import select

from app.database import Database
from app.features.auth.session import CurrentProfile
from app.features.organization.models import OrganizationSettings

from .excel_io import clean, journal, parse_classes, read_rows, template
from .models import Program, Review
from .pdf_export import journal_pdf
from .planning import accessible, excluded_dates, lessons, school
from .schemas import Topic
from .xlsx import journal_xlsx

router = APIRouter(prefix="/journal", tags=["journal"])
WEEK = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]


def download(data, filename):
    media = "application/pdf" if filename.endswith(".pdf") else "application/vnd.ms-excel"
    if filename.endswith(".xlsx"):
        media = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    return Response(
        data,
        media_type=media,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )


@router.get("/template")
def example(profile: CurrentProfile):
    return download(template(), "classes.xls")


@router.post("/import/{kind}")
def parse(
    kind: Literal["topics", "classes"],
    profile: CurrentProfile,
    response: Response,
    data: bytes = Body(media_type="application/octet-stream", max_length=8 * 1024 * 1024),
):
    response.headers["Cache-Control"] = "no-store"
    try:
        if kind == "classes":
            return parse_classes(data)
        topics = []
        for _, rows in read_rows(data):
            for i, row in enumerate(rows):
                if i > 15000:
                    raise ValueError
                if not row or not clean(row[0]):
                    continue
                if not topics and clean(row[0]).lower() in ("тема", "тема занятия", "название темы"):
                    continue
                hours = clean(row[1]) if len(row) > 1 else ""
                topics.append(Topic(name=clean(row[0]), hours=hours or 1))
                if len(topics) > 1000:
                    raise ValueError
            break
        if topics:
            return topics
    except Exception as exc:
        raise HTTPException(422, "Проверьте формат Excel и названия колонок.") from exc
    raise HTTPException(422, "На первом листе нет тем.")


def cover_settings(db, settings, start):
    org = db.get(OrganizationSettings, 1)
    year = start.year - int(start.month < 9)
    cover = {"city": "", "region": ""} | settings.cover
    cover["name"] = cover.get("name") or (org.name if org else "")
    cover["year"] = cover.get("year") or f"{year}/{year + 1}"
    if org and org.logo:
        logo = Image.new("RGB", (280, 200), "white")
        image = ImageOps.contain(Image.open(BytesIO(org.logo)).convert("RGBA"), logo.size)
        logo.paste(image, ((280 - image.width) // 2, (200 - image.height) // 2), image)
        stream = BytesIO()
        logo.save(stream, format="PNG")
        cover["logo"] = "data:image/png;base64," + base64.b64encode(stream.getvalue()).decode()
    return cover


@router.get("/print/{fmt}")
def export(
    fmt: Literal["pdf", "xls", "xlsx"],
    teacher_id: int,
    start: date,
    end: date,
    db: Database,
    profile: CurrentProfile,
    program_id: int | None = None,
    schedule_id: int | None = None,
):
    settings = school(db)
    excluded = excluded_dates(settings.holidays)
    query = accessible(profile).where(Program.teacher_id == teacher_id).order_by(Program.id)
    if program_id:
        query = query.where(Program.id == program_id)
    entries, reviews = [], []
    for program in db.scalars(query):
        included = {}
        for s in program.schedules:
            if schedule_id and schedule_id != s.id:
                continue
            rows = [row for row in lessons(s, excluded) if start <= row["date"] <= end]
            if not rows:
                continue
            topics = s.topics if s.topics is not None else program.topics
            if sum(t["hours"] for t in topics) != program.hours:
                raise HTTPException(422, f"Проверьте часы плана «{program.name}», {s.group.name}.")
            if len(rows) > 250:
                raise HTTPException(422, "Сократите период до 250 занятий на класс.")
            students = [
                {
                    "name": p["name"]
                    + (
                        f" (выбыл с {date.fromisoformat(p['withdrawn']):%d.%m.%Y})"
                        if p.get("withdrawn", "9999-12-31") <= end.isoformat()
                        else ""
                    ),
                    "marks": [r["marks"].get(p["id"], "") for r in rows],
                }
                for p in s.group.students
            ]
            for row in rows:
                row["date"] = row["date"].strftime("%d.%m.%Y")
                if not row["topic"]:
                    row["topic"] = row["plan"] + " (план)"
            rule = ", ".join(WEEK[d] for d in s.days) + f" · {s.count} ч."
            entries.append(
                {
                    "course": program.name,
                    "group": s.group.name,
                    "schedule": rule,
                    "hours": program.hours,
                    "lessons": rows,
                    "students": students,
                }
            )
            included[s.id] = s.group.name
            teacher = program.teacher.full_name
        if included:
            for review in db.scalars(select(Review).where(Review.program_id == program.id).order_by(Review.id)):
                if review.schedule_id and review.schedule_id not in included:
                    continue
                label = program.name + (" · " + included[review.schedule_id] if review.schedule_id else "")
                reviews.append([review.created.strftime("%d.%m.%Y"), review.author, label + " — " + review.text])
    if not entries:
        raise HTTPException(422, "Нет доступных занятий за выбранный период.")
    payload = {
        "entries": entries,
        "reviews": reviews,
        "school": cover_settings(db, settings, start),
        "teacher": teacher,
        "period": f"{start:%d.%m.%Y} – {end:%d.%m.%Y}",
    }
    try:
        render = {"pdf": journal_pdf, "xls": journal, "xlsx": journal_xlsx}[fmt]
        return download(render(payload), f"journal-{start}-{end}.{fmt}")
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
