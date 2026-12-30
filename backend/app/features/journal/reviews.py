"""Замечания завуча и их персональное прочтение."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select, update

from app.database import Database
from app.features.auth.session import (
    CurrentProfile,
    CurrentUserId,
    require_moderator_or_admin,
)
from app.features.events.queries import calendar_now

from .models import Program, Review
from .planning import find_schedule, program_for, save
from .schemas import Comment

router = APIRouter()
managers = [Depends(require_moderator_or_admin)]


@router.post("/programs/{program_id}/reviews", dependencies=managers)
def review(program_id: int, data: Comment, db: Database, profile: CurrentProfile, request: Request):
    program = program_for(db, profile, program_id)
    if data.schedule_id is not None:
        find_schedule(program, data.schedule_id)
    item = Review(
        schedule_id=data.schedule_id,
        program_id=program.id,
        text=data.text,
        author_id=profile.id,
        author=profile.full_name,
        created=calendar_now(request).replace(tzinfo=None),
        read=profile.id == program.teacher_id,
    )
    db.add(item)
    save(db)
    return {"id": item.id}


@router.get("/notifications")
def notifications(db: Database, user_id: CurrentUserId):
    query = (
        select(Review, Program.name)
        .join(Program)
        .where(Program.teacher_id == user_id, Program.deleted.is_(False), Review.read.is_(False))
        .order_by(Review.id.desc())
    )
    return [
        {
            "id": r.id,
            "schedule_id": r.schedule_id,
            "program_id": r.program_id,
            "title": name,
            "text": r.text,
            "author": r.author,
        }
        for r, name in db.execute(query)
    ]


@router.post("/programs/{program_id}/read")
def read(program_id: int, review_id: int, db: Database, user_id: CurrentUserId):
    db.execute(
        update(Review)
        .where(
            Review.program_id == program_id,
            Review.id == review_id,
            Review.program_id.in_(select(Program.id).where(Program.teacher_id == user_id)),
        )
        .values(read=True)
    )
    save(db)
    return {"ok": True}
