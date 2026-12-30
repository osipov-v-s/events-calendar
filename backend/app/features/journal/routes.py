from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy import select

from app.database import Database
from app.features.auth.session import CurrentProfile
from app.features.events.queries import calendar_now
from app.models import User

from . import groups, holidays, reviews
from .models import Group, Program, Schedule
from .planning import (
    accessible,
    active,
    check_version,
    excluded_dates,
    find_schedule,
    has_entry,
    lessons,
    manager,
    program_for,
    protect_records,
    require_editor,
    save,
    school,
    slots,
    summary,
)
from .schemas import Entries, ProgramData, ScheduleData, TopicPlan

router = APIRouter(prefix="/journal", tags=["journal"])
router.include_router(groups.router)
router.include_router(holidays.router)
router.include_router(reviews.router)


def check_plan(topics, hours):
    if topics and sum(t["hours"] for t in topics) > hours:
        raise HTTPException(422, "Число часов в плане превышает нагрузку программы.")


@router.get("")
def dashboard(db: Database, profile: CurrentProfile, request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    today = calendar_now(request).date()
    settings = school(db)
    excluded = excluded_dates(settings.holidays)
    rows = db.scalars(accessible(profile).order_by(User.last_name, User.first_name, Program.name))
    return {
        "today": today,
        "programs": [summary(p, today, excluded) for p in rows],
        "holidays": settings.holidays,
        "version": settings.version,
        "cover": {k: v for k, v in settings.cover.items() if k != "logo"},
    }


@router.post("/programs")
def save_program(data: ProgramData, db: Database, profile: CurrentProfile, program_id: int | None = None):
    if not manager(profile) and profile.id != data.teacher_id:
        raise HTTPException(403, "Можно создавать программы только для себя.")
    teacher = db.get(User, data.teacher_id)
    if teacher is None or teacher.is_deleted:
        raise HTTPException(422, "Выберите действующего педагога.")
    if program_id is None:
        program = Program(teacher_id=teacher.id)
        db.add(program)
    else:
        program = program_for(db, profile, program_id)
        require_editor(profile, program)
        check_version(program, data.version)
        if program.teacher_id != data.teacher_id:
            raise HTTPException(422, "Педагога действующего журнала менять нельзя.")
        excluded = excluded_dates(school(db).holidays)
        for s in program.schedules:
            protect_records(s, data.hours, excluded)
            check_plan(s.topics, data.hours)
    program.name, program.hours = data.name, data.hours
    program.topics = [item.model_dump() for item in data.topics]
    check_plan(program.topics, data.hours)
    save(db)
    return {"id": program.id}


@router.put("/programs/{program_id}/topics")
def update_topics(
    program_id: int, data: TopicPlan, db: Database, profile: CurrentProfile, schedule_id: int | None = None
):
    program = program_for(db, profile, program_id)
    require_editor(profile, program)
    target = find_schedule(program, schedule_id) if schedule_id is not None else program
    check_version(target, data.version)
    topics = [topic.model_dump() for topic in data.topics]
    check_plan(topics, program.hours)
    target.topics = topics
    save(db)
    return {"version": target.version}


@router.delete("/programs/{program_id}")
def delete_program(program_id: int, db: Database, profile: CurrentProfile):
    program = program_for(db, profile, program_id)
    require_editor(profile, program)
    program.deleted = True
    save(db)
    return {"ok": True}


@router.post("/programs/{program_id}/schedules")
def save_schedule(
    program_id: int, data: ScheduleData, db: Database, profile: CurrentProfile, schedule_id: int | None = None
):
    program = program_for(db, profile, program_id)
    require_editor(profile, program)
    group = db.scalar(select(Group).where(Group.owner_id == program.teacher_id, Group.id == data.group_id))
    if not group:
        raise HTTPException(404, "Нет доступа к списку класса.")
    excluded = excluded_dates(school(db).holidays)
    if schedule_id is None:
        item = Schedule(program=program, group=group, records={})
        db.add(item)
    else:
        item = find_schedule(program, schedule_id)
        check_version(item, data.version)
        if item.group_id != group.id:
            raise HTTPException(409, "Для другого класса добавьте новое расписание.")
        proposed = Schedule(start=data.start, end=data.end, days=data.days, count=data.count)
        protect_records(item, program.hours, excluded, proposed=proposed)
    item.start, item.end, item.count = data.start, data.end, data.count
    item.days = sorted(set(data.days))
    item.topics = data.model_dump()["topics"]
    check_plan(item.topics, program.hours)
    if not next(slots(item, program.hours, excluded), None):
        raise HTTPException(422, "На указанные дни не приходится ни одного занятия.")
    save(db)
    return {"id": item.id}


@router.get("/programs/{program_id}")
def detail(
    program_id: int,
    db: Database,
    profile: CurrentProfile,
    response: Response,
    request: Request,
    schedule_id: int | None = None,
):
    response.headers["Cache-Control"] = "no-store"
    program = program_for(db, profile, program_id)
    excluded = excluded_dates(school(db).holidays)
    selected = None
    if schedule_id is not None:
        s = find_schedule(program, schedule_id)
        rows = list(lessons(s, excluded))
        outside = set(s.records) - {row["key"] for row in rows}
        selected = {
            "id": s.id,
            "group_id": s.group_id,
            "group_version": s.group.version,
            "group": s.group.name,
            "students": s.group.students,
            "start": s.start,
            "end": s.end,
            "days": s.days,
            "count": s.count,
            "topics": s.topics,
            "version": s.version,
            "lessons": rows,
            "outside": [
                dict(
                    key=k,
                    **{
                        field: value
                        for field, value in s.records[k].items()
                        if field in ("note", "topic", "marks")
                    },
                )
                for k in sorted(outside)
                if has_entry(s.records[k])
            ],
        }
    comments = sorted(program.reviews, key=lambda r: r.id, reverse=True)
    return dict(
        **summary(program, calendar_now(request).date(), excluded),
        topics=program.topics,
        version=program.version,
        selected=selected,
        reviews=[
            {
                "id": r.id,
                "schedule_id": r.schedule_id,
                "author": r.author,
                "created": r.created,
                "text": r.text,
                "read": r.read,
            }
            for r in comments
        ],
    )


@router.put("/programs/{program_id}/schedules/{schedule_id}/entries")
def save_entries(
    program_id: int, schedule_id: int, data: Entries, db: Database, profile: CurrentProfile, request: Request
):
    program = program_for(db, profile, program_id)
    require_editor(profile, program)
    item = find_schedule(program, schedule_id)
    check_version(program, data.program_version)
    check_version(item, data.version)
    check_version(item.group, data.group_version)
    today = calendar_now(request).date()
    available = {
        key: day for day, _, key in slots(item, program.hours, excluded_dates(school(db).holidays)) if day <= today
    }
    records = dict(item.records)
    for entry in data.lessons:
        if entry.key not in available:
            raise HTTPException(422, "Проверьте состав класса и дату. Будущие занятия пока недоступны.")
        old = item.records.get(entry.key, {})
        eligible = {s["id"] for s in item.group.students if active(s, available[entry.key])}
        if not eligible.issuperset(entry.marks):
            raise HTTPException(422, "На дату занятия ученик не числится в классе.")
        # Скрытые отметки вне периода обучения нельзя потерять при правке соседних ячеек.
        marks = {uid: value for uid, value in old.get("marks", {}).items() if uid not in eligible}
        marks.update(entry.marks)
        if marks or entry.topic.strip() or entry.note.strip():
            records[entry.key] = {
                "marks": marks,
                "topic": entry.topic.strip(),
                "note": entry.note.strip(),
            }
        else:
            records.pop(entry.key, None)
    item.records = records
    save(db)
    return {"version": item.version}
