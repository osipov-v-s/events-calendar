from datetime import date, datetime
from zoneinfo import ZoneInfo

from fastapi import HTTPException, Request
from sqlalchemy import or_, select

from app.models import Event, User


def calendar_now(request: Request) -> datetime:
    return datetime.now(ZoneInfo(request.app.state.settings.calendar_timezone))


def involving(user_id: int):
    return or_(
        (Event.responsible_id == user_id) & ~Event.no_lead,
        Event.extra_leads.any(User.id == user_id),
        Event.coorganizers.any(User.id == user_id),
    )


def within_period(start: date, end: date, user_id: int | None = None):
    if end < start:
        raise HTTPException(status_code=422, detail="Конец периода должен быть не раньше начала")
    query = select(Event).where(Event.date.between(start, end))
    if user_id is not None:
        query = query.where(involving(user_id))
    return query.order_by(Event.date, Event.start_time, Event.end_time, Event.id)
