from datetime import date as DateValue

from fastapi import APIRouter, Response
from pydantic import BaseModel, ConfigDict, PositiveInt
from sqlalchemy import literal, select
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from app.database import Database
from app.features.auth.session import CurrentUserId
from app.features.events.queries import involving
from app.models import Event, notification_reads

router = APIRouter(prefix="/notifications", tags=["notifications"])


class Assignment(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    date: DateValue


class ReadAssignments(BaseModel):
    event_ids: list[PositiveInt]


@router.get("", response_model=list[Assignment])
def unread_assignments(user_id: CurrentUserId, db: Database):
    already_read = select(notification_reads.c.event_id).where(notification_reads.c.user_id == user_id)
    query = (
        select(Event.id, Event.title, Event.date)
        .where(involving(user_id), Event.id.not_in(already_read))
        .order_by(Event.date, Event.start_time, Event.id)
    )
    return db.execute(query).mappings().all()


@router.post("/read", status_code=204)
def mark_read(data: ReadAssignments, user_id: CurrentUserId, db: Database):
    assignments = select(literal(user_id), Event.id).where(Event.id.in_(data.event_ids), involving(user_id))
    insert = sqlite_insert if db.get_bind().dialect.name == "sqlite" else postgres_insert
    db.execute(insert(notification_reads).from_select(["user_id", "event_id"], assignments).on_conflict_do_nothing())
    db.commit()
    return Response(status_code=204)
