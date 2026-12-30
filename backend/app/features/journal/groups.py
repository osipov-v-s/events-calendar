"""Школьные шаблоны и личные списки педагогов."""

from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import select

from app.database import Database
from app.features.auth.session import CurrentProfile, require_admin
from app.features.events.queries import calendar_now
from app.models import User

from .models import Group
from .planning import check_version, save
from .schemas import GroupData, NewStudent, Withdrawal

router = APIRouter()


def group_owner(profile, templates, teacher_id=None):
    if templates:
        return None
    owner = teacher_id if profile.role == "ADMIN" else profile.id
    if owner is None:
        raise HTTPException(422, "Выберите педагога.")
    return owner


@router.get("/groups")
def groups(
    db: Database, profile: CurrentProfile, request: Request, templates: bool = False, teacher_id: int | None = None
):
    owner = group_owner(profile, templates, teacher_id)
    today = calendar_now(request).date().isoformat()
    result = []
    for g in db.scalars(select(Group).where(Group.owner_id == owner).order_by(Group.name)):
        names = [s["name"] for s in g.students if s.get("withdrawn", "9999-12-31") > today]
        result.append({"id": g.id, "name": g.name, "count": len(names), "version": g.version, "names": names})
    return result


@router.post("/groups")
def save_group(
    db: Database,
    profile: CurrentProfile,
    data: GroupData,
    request: Request,
    group_id: int | None = None,
    templates: bool = False,
    teacher_id: int | None = None,
):
    if templates:
        require_admin(profile)
    owner = group_owner(profile, templates, teacher_id)
    if owner is not None and profile.role == "ADMIN":
        teacher = db.get(User, owner)
        if not teacher or teacher.is_deleted:
            raise HTTPException(422, "Выберите действующего педагога.")
    if len(set(data.students)) != len(data.students):
        raise HTTPException(422, "Уточните полных тёзок дополнительной пометкой.")
    if group_id is None:
        if not data.students:
            raise HTTPException(422, "Добавьте учеников.")
        group = Group(owner_id=owner, students=[])
        db.add(group)
    else:
        group = db.get(Group, group_id)
        if not group or group.owner_id != owner:
            raise HTTPException(404, "Класс не найден")
        check_version(group, data.version)

    today = calendar_now(request).date().isoformat()
    previous = {s["name"]: s for s in group.students if s.get("withdrawn", "9999-12-31") > today}
    added = {"joined": today} if group_id and not templates else {}
    students = [previous.get(name) or dict(name=name, id=uuid4().hex, **added) for name in data.students]
    if not templates:
        # Выбывшие остаются в личном составе для истории и печати.
        students.extend(
            s if s.get("withdrawn", "9999-12-31") <= today else dict(s, withdrawn=today)
            for s in group.students
            if s.get("withdrawn", "9999-12-31") <= today or s["name"] not in data.students
        )
    group.name, group.students = data.name, students
    save(db)
    return {"id": group.id}


def personal_class(db, profile, group_id, version):
    group = db.get(Group, group_id)
    if not group or group.owner_id is None or (profile.role != "ADMIN" and group.owner_id != profile.id):
        raise HTTPException(403, "Изменять состав может только владелец класса или администратор.")
    check_version(group, version)
    return group


def check_membership(students, student):
    start = student.get("joined", "")
    end = student.get("withdrawn", "9999-12-31")
    if end < start:
        raise HTTPException(422, "Дата выбытия раньше даты зачисления.")
    concurrent = [
        s
        for s in students
        if s["id"] != student["id"] and s.get("joined", "") < end and start < s.get("withdrawn", "9999-12-31")
    ]
    if any(s["name"].casefold() == student["name"].casefold() for s in concurrent):
        raise HTTPException(422, "Ученик с таким ФИО уже есть в классе. Для полного тёзки добавьте пометку.")
    if len(concurrent) >= 150:
        raise HTTPException(422, "В классе может быть до 150 учеников.")


@router.post("/groups/{group_id}/students")
def add_student(group_id: int, data: NewStudent, profile: CurrentProfile, db: Database):
    group = personal_class(db, profile, group_id, data.version)
    student = {"id": uuid4().hex, "name": data.name, "joined": data.joined.isoformat()}
    check_membership(group.students, student)
    group.students = [*group.students, student]
    save(db)
    return {"version": group.version}


@router.put("/groups/{group_id}/students/{student_id}")
def set_withdrawal(group_id: int, student_id: str, data: Withdrawal, profile: CurrentProfile, db: Database):
    group = personal_class(db, profile, group_id, data.version)
    students = [dict(s) for s in group.students]
    student = next((s for s in students if s["id"] == student_id), None)
    if not student:
        raise HTTPException(404, "Ученик не найден.")
    if data.withdrawn is None:
        student.pop("withdrawn", None)
    else:
        student["withdrawn"] = data.withdrawn.isoformat()
    check_membership(students, student)
    group.students = students
    save(db)
    return {"version": group.version}
