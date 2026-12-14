from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import joinedload, selectinload

from app.database import Database
from app.features.auth.session import CurrentProfile, require_admin
from app.features.events.queries import within_period
from app.features.events.schemas import EventCreate, EventDetails, EventSummary
from app.features.push.queue import enqueue_assignments
from app.models import Event, User

router = APIRouter(prefix="/events", tags=["events"])
details = (joinedload(Event.responsible), selectinload(Event.coorganizers))


@router.get("", response_model=list[EventSummary])
def list_events(start: date, end: date, profile: CurrentProfile, db: Database, mine: bool = False):
    if mine and profile.id is None:
        raise HTTPException(status_code=403, detail="Фильтр доступен только пользователю")
    query = within_period(start, end, profile.id if mine else None)
    return db.scalars(query.options(joinedload(Event.responsible))).all()


@router.get("/{event_id}", response_model=EventDetails)
def get_event(event_id: int, _profile: CurrentProfile, db: Database):
    event = db.get(Event, event_id, options=details)
    if event is None:
        raise HTTPException(status_code=404, detail="Мероприятие уже удалено или не найдено")
    return event


@router.post("", response_model=EventDetails, status_code=201, dependencies=[Depends(require_admin)])
def create_event(data: EventCreate, db: Database, request: Request):
    ids = {data.responsible_id, *data.coorganizer_ids}
    participants = {user.id: user for user in db.scalars(select(User).where(User.id.in_(ids)))}
    if participants.keys() != ids:
        raise HTTPException(status_code=422, detail="Один из участников не найден")

    event = Event(
        **data.model_dump(exclude={"coorganizer_ids"}),
        coorganizers=[participants[user_id] for user_id in data.coorganizer_ids],
    )
    db.add(event)
    db.flush()
    if request.app.state.push_enabled:
        # Событие и задания на доставку сохраняются в одной транзакции.
        enqueue_assignments(db, event.id, ids)
    db.commit()
    return db.get(Event, event.id, options=details)


@router.delete("/{event_id}", status_code=204, dependencies=[Depends(require_admin)])
def delete_event(event_id: int, db: Database):
    event = db.get(Event, event_id)
    if event is None:
        raise HTTPException(status_code=404, detail="Мероприятие уже удалено или не найдено")
    db.delete(event)
    db.commit()
    return Response(status_code=204)
