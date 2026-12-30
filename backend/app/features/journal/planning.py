from datetime import date, timedelta

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload
from sqlalchemy.orm.exc import StaleDataError

from app.models import User

from .models import Program, Schedule, School


def manager(profile):
    return profile.role in ("ADMIN", "MODERATOR")


def school(db):
    return db.get(School, 1) or School(id=1, holidays=[], cover={}, version=0)


def conflict():
    raise HTTPException(409, "Данные изменились. Закройте форму и откройте её заново.")


def check_version(obj, version):
    if obj.version != version:
        conflict()


def save(db: Session):
    try:
        db.commit()
    except StaleDataError:
        db.rollback()
        conflict()


def accessible(profile):
    query = select(Program).join(Program.teacher).where(User.is_deleted.is_(False), Program.deleted.is_(False))
    if not manager(profile):
        query = query.where(Program.teacher_id == profile.id)
    return query.options(
        selectinload(Program.reviews),
        joinedload(Program.teacher),
        selectinload(Program.schedules).joinedload(Schedule.group),
    )


def program_for(db, profile, program_id):
    program = db.scalar(accessible(profile).where(Program.id == program_id))
    if not program:
        raise HTTPException(404, "Программа не найдена")
    return program


def require_editor(profile, program):
    if profile.role != "ADMIN" and profile.id != program.teacher_id:
        raise HTTPException(403, "Чужой журнал доступен только для просмотра и контроля.")


def active(student, day):
    key = day.isoformat()
    return student.get("joined", "") <= key < student.get("withdrawn", "9999-12-31")


def percent(done, total):
    return round(100 * done / total, 1) if total else None


def excluded_dates(holidays):
    excluded = set()
    for holiday in holidays:
        start = date.fromisoformat(holiday["start"])
        end = date.fromisoformat(holiday["end"])
        excluded.update(start + timedelta(days=n) for n in range((end - start).days + 1))
    return excluded


def slots(schedule, hours, excluded):
    number = 0
    for offset in range((schedule.end - schedule.start).days + 1):
        day = schedule.start + timedelta(days=offset)
        if day.weekday() not in schedule.days or day in excluded:
            continue
        for slot in range(1, schedule.count + 1):
            number += 1
            yield day, number, f"{day}_{slot}"
            if number >= hours:
                return


def has_entry(record):
    # В старых журналах есть пустые записи, созданные генератором пропусков.
    return bool(record.get("marks") or record.get("note") or record.get("topic"))


def protect_records(schedule, hours, excluded, proposed=None):
    before = slots(schedule, schedule.program.hours, excluded)
    saved = {key for _, _, key in before if has_entry(schedule.records.get(key, {}))}
    missing = saved - {key for _, _, key in slots(proposed or schedule, hours, excluded)}
    if missing:
        raise HTTPException(409, f"Изменение скроет заполненные занятия. Проверьте дату {min(missing)[:10]}.")


def lessons(schedule, excluded):
    topics = schedule.topics if schedule.topics is not None else schedule.program.topics
    plan = [t["name"] for t in topics for _ in range(t["hours"])]
    for day, number, key in slots(schedule, schedule.program.hours, excluded):
        record = schedule.records.get(key, {})
        eligible = [s["id"] for s in schedule.group.students if active(s, day)]
        # При изменении даты выбытия прежние фактические отметки снова видны.
        actual = record.get("marks", {})
        marks = {uid: actual[uid] for uid in eligible if actual.get(uid) in ("+", "Н")}
        students = len(eligible)
        missing = students - sum(marks.get(uid) in ("+", "Н") for uid in eligible)
        topic = record.get("topic", "")
        yield {
            "key": key,
            "date": day,
            "number": number,
            "plan": plan[number - 1] if number <= len(plan) else "",
            "topic": topic,
            "note": record.get("note", ""),
            "marks": marks,
            "missing": missing,
            "expected": students,
            "complete": bool(topic and students and not missing),
        }


def summary(program, today, excluded):
    schedules = []
    for schedule in program.schedules:
        items = list(lessons(schedule, excluded))
        due = [row for row in items if row["date"] <= today]
        topics = schedule.topics if schedule.topics is not None else program.topics
        expected = sum(r["expected"] for r in due)
        filled = expected - sum(r["missing"] for r in due)
        hours_due = sum(bool(r["expected"]) for r in due)
        marked_hours = sum(bool(r["expected"]) and not r["missing"] for r in due)
        schedules.append(
            {
                "start": schedule.start,
                "end": schedule.end,
                "filled": filled,
                "expected": expected,
                "marked_hours": marked_hours,
                "marks_percent": percent(filled, expected),
                "hours_due": hours_due,
                "hours_percent": percent(marked_hours, hours_due),
                "unread": any(not r.read and r.schedule_id in (None, schedule.id) for r in program.reviews),
                "id": schedule.id,
                "group": schedule.group.name,
                "total": len(items),
                "due": len(due),
                "completed": sum(row["complete"] for row in due),
                "missing_topics": sum(not row["topic"] for row in due),
                "missing_marks": sum(row["missing"] for row in due),
                "plan_hours": sum(t["hours"] for t in topics),
                "first_gap": next((row["date"] for row in due if not row["complete"]), None),
            }
        )
    return {
        "unread": any(not r.read for r in program.reviews),
        "id": program.id,
        "name": program.name,
        "hours": program.hours,
        "teacher": program.teacher.full_name,
        "teacher_id": program.teacher_id,
        "schedules": schedules,
        "plan_hours": sum(t["hours"] for t in program.topics),
    }


def find_schedule(program, schedule_id):
    for item in program.schedules:
        if item.id == schedule_id:
            return item
    raise HTTPException(404, "Расписание не найдено")
