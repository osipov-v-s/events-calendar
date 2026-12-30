"""Однократный перенос рабочей базы из настольного «Журнала ВД»."""

import argparse
import hashlib
import json
import sqlite3
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.database import Base, create_database_engine
from app.models import User

from .migration import assign_personal_groups
from .models import Group, Program, Schedule, School
from .planning import excluded_dates, slots
from .schemas import Holiday, Topic


def import_data(db, data, digest):
    previous = db.get(School, 1)
    if previous and previous.source == digest:
        print("Эта копия журнала уже перенесена.")
        return
    if previous or db.scalar(select(Program.id).limit(1)) or db.scalar(select(Group.id).limit(1)):
        raise ValueError("В базе уже есть другой журнал. Автоматическое объединение отключено.")
    if data.get("demo"):
        raise ValueError("Выбран демонстрационный файл.")
    teachers = {}
    users = db.scalars(select(User).where(User.is_deleted.is_(False))).all()
    for teacher in data["teachers"]:
        matched = [u for u in users if u.full_name == teacher["name"].strip()]
        if len(matched) != 1:
            raise ValueError("Нужна одна активная учётная запись с точным ФИО педагога из исходного файла.")
        teachers[teacher["id"]] = matched[0]
    holidays = [
        Holiday(name=h["name"], start=h["from"], end=h["to"]).model_dump(mode="json") for h in data["holidays"]
    ]
    db.add(School(id=1, holidays=holidays, source=digest, cover=data.get("school", {})))
    groups = {}
    for item in data["groups"]:
        group = Group(name=item["name"], students=item["students"])
        groups[item["id"]] = group
        db.add(group)
    courses = {c["id"]: c for c in data["courses"]}
    programs = {}
    total = hidden = 0
    for rule in data["rules"]:
        group = groups[rule["group"]]
        teacher = teachers[rule["teacher"]]
        course = courses[rule["course"]]
        pair = (course["id"], teacher.id)
        if pair not in programs:
            programs[pair] = Program(
                name=course["name"],
                teacher=teacher,
                hours=int(course["hours"]),
                topics=[Topic(**t).model_dump() for t in course["topics"]],
            )
        records = defaultdict(dict)
        ids = {s["id"] for s in group.students}
        for key, value in rule.get("marks", {}).items():
            student, day, slot = key.rsplit("_", 2)
            if student not in ids:
                raise ValueError("В списке нет ученика с сохранённой отметкой.")
            if value in ("+", "Н"):
                records[f"{day}_{slot}"].setdefault("marks", {})[student] = value
                total += 1
        for key, text in rule.get("notes", {}).items():
            records[key]["note"] = text
        schedule = Schedule(
            program=programs[pair],
            group=group,
            start=date.fromisoformat(rule["start"]),
            end=date.fromisoformat(rule["end"]),
            days=sorted((d - 1) % 7 for d in rule["days"]),
            count=int(rule["count"]),
            topics=rule.get("topics"),
            records=dict(records),
        )
        db.add(schedule)
        # В старом журнале план не отличал пройденную тему от запланированной.
        # Фактическую тему оставляем на подтверждение педагогу.
        hidden += len(
            set(records) - {key for _, _, key in slots(schedule, schedule.program.hours, excluded_dates(holidays))}
        )
    db.flush()
    assign_personal_groups(db)
    print(
        f"Классов {len(groups)}, учеников {sum(len(g.students) for g in groups.values())}, "
        f"программ {len(programs)}, расписаний {len(data['rules'])}, отметок {total}, "
        f"занятий вне действующего расписания {hidden}."
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    raw = args.source.read_bytes()
    settings = Settings()
    engine = create_database_engine(settings)
    if engine.dialect.name == "sqlite":
        if settings.database_backend != "sqlite" or not settings.sqlite_file.is_file():
            raise ValueError("Для переноса в SQLite укажите существующую базу и DATABASE_BACKEND=sqlite.")
        backup = settings.sqlite_file.with_suffix(f".before-journal-{datetime.now():%Y%m%d-%H%M%S%f}.sqlite3")
        with sqlite3.connect(settings.sqlite_file) as src, sqlite3.connect(backup) as dst:
            src.backup(dst)
        print("Резервная копия", backup)
    Base.metadata.create_all(engine)
    with Session(engine) as db, db.begin():
        import_data(db, json.loads(raw.decode("utf-8-sig")), hashlib.sha256(raw).hexdigest())


if __name__ == "__main__":
    main()
