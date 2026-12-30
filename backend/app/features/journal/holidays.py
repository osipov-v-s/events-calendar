"""Предупреждение и подтверждение изменений школьного календаря."""

from collections import defaultdict

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import joinedload
from sqlalchemy.orm.attributes import flag_modified

from app.database import Database
from app.features.auth.session import require_admin
from app.features.events.queries import calendar_now

from .models import CancelledLesson, Program, Schedule
from .planning import check_version, excluded_dates, has_entry, save, school, slots
from .schemas import SchoolData

router = APIRouter(dependencies=[Depends(require_admin)])


def intersections(db, before, after):
    if before == after:
        return
    schedules = (
        select(Schedule)
        .join(Program)
        .where(~Program.deleted)
        .options(joinedload(Schedule.program).joinedload(Program.teacher), joinedload(Schedule.group))
        .order_by(Schedule.id)
    )
    for item in db.scalars(schedules):
        program = item.program
        remaining = {key for _, _, key in slots(item, program.hours, after)}
        days = defaultdict(list)
        for day, _, key in slots(item, program.hours, before):
            if key not in remaining:
                days[day].append(key)
        for day, keys in days.items():
            # При возврате учебного дня лимит часов может сместить конец плана.
            # Записи в конце при этом остаются в разделе «Вне расписания».
            excluded = day in after
            saved = [key for key in keys if has_entry(item.records.get(key, {}))]
            yield (
                item,
                saved if excluded else [],
                {
                    "id": f"{item.id}:{item.version}:{program.version}:{item.group.version}:{day}:{len(keys)}:{excluded}",
                    "date": day,
                    "teacher": program.teacher.full_name,
                    "program": program.name,
                    "group": item.group.name,
                    "count": len(keys),
                    "filled": len(saved),
                    "holiday": excluded,
                },
            )


@router.put("/school")
def save_school(data: SchoolData, db: Database, request: Request):
    settings = school(db)
    check_version(settings, data.version)
    payload = data.model_dump(mode="json", exclude={"approved", "version"})
    holidays = payload.pop("holidays")
    impacts = list(intersections(db, excluded_dates(settings.holidays), excluded_dates(holidays)))
    conflicts = [row for _, _, row in impacts]
    if conflicts and data.approved != [r["id"] for r in conflicts]:
        return {"conflicts": conflicts, "version": settings.version}

    # Архив, записи журналов и настройки меняются одной транзакцией.
    now = calendar_now(request).replace(tzinfo=None)
    for item, keys, _ in impacts:
        # Даже у незаполненного занятия меняется доступность. Устаревшее окно
        # посещаемости должно перечитать расписание перед записью.
        flag_modified(item, "records")
        if not keys:
            continue
        records = dict(item.records)
        for key in keys:
            db.add(CancelledLesson(schedule_id=item.id, key=key, record=records.pop(key), cancelled_at=now))
        item.records = records
    settings.holidays = holidays
    settings.cover = {**settings.cover, **payload}
    db.add(settings)
    save(db)
    return {"version": settings.version, "conflicts": []}
