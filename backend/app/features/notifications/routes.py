from datetime import date as DateValue

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, ConfigDict, PositiveInt
from sqlalchemy import literal, select, update
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from app.database import Database
from app.features.auth.session import CurrentUserId
from app.features.events.models import Reminder
from app.features.events.queries import calendar_now, involving
from app.models import Event, notification_reads

router = APIRouter(prefix="/notifications", tags=["notifications"])


class Assignment(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    date: DateValue
    daily: bool = False


class ReadAssignments(BaseModel):
    event_ids: list[PositiveInt]


@router.get("", response_model=list[Assignment])
def unread_assignments(request: Request, user_id: CurrentUserId, db: Database):
    already_read = select(notification_reads.c.event_id).where(notification_reads.c.user_id == user_id)
    query = (
        select(Event.id, Event.title, Event.date)
        .where(involving(user_id), Event.id.not_in(already_read))
        .order_by(Event.date, Event.start_time, Event.id)
    )
    today = calendar_now(request).date()
    daily = (
        select(Event.id, Event.title, Event.date, literal(True).label("daily"))
        .join(Reminder)
        .where(
            Reminder.day == today,
            Event.date == today,
            Reminder.user_id == user_id,
            ~Reminder.seen,
            involving(user_id),
        )
    )
    return [*db.execute(daily).mappings(), *db.execute(query).mappings()]


@router.post("/read", status_code=204)
def mark_read(data: ReadAssignments, user_id: CurrentUserId, db: Database):
    assignments = select(literal(user_id), Event.id).where(Event.id.in_(data.event_ids), involving(user_id))
    insert = sqlite_insert if db.get_bind().dialect.name == "sqlite" else postgres_insert
    db.execute(
        insert(notification_reads).from_select(["user_id", "event_id"], assignments).on_conflict_do_nothing()
    )
    db.execute(
        update(Reminder)
        .where(Reminder.user_id == user_id, Reminder.event_id.in_(data.event_ids))
        .values(seen=True)
    )
    db.commit()
    return Response(status_code=204)
