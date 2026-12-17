from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import delete, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.database import Database
from app.features.auth.session import CurrentProfile, require_moderator_or_admin
from app.features.events.queries import calendar_now, within_period
from app.features.events.schemas import EventCompletion, EventCreate, EventDetails, EventSummary, EventUpdate
from app.features.organization.settings import get_organization
from app.features.push.models import PushDelivery
from app.features.push.queue import enqueue_assignments
from app.models import Event, User, notification_reads

router = APIRouter(prefix="/events", tags=["events"])
# Скрываем архивные записи только в календаре. PDF загружает исходный состав участников.
visible_responsible = joinedload(Event.responsible.and_(User.is_deleted.is_(False)))
details = (visible_responsible, selectinload(Event.coorganizers.and_(User.is_deleted.is_(False))))


def event_for_change(db: Session, event_id: int) -> Event:
    event = db.get(Event, event_id, with_for_update=True)
    if event is None:
        raise HTTPException(status_code=404, detail="Мероприятие уже удалено или не найдено")
    return event


def save_event(
    db: Session, data: EventCreate | EventUpdate, now: datetime, push_enabled: bool, event: Event | None = None,
) -> Event:
    original_ids = event.participant_ids if event else set()
    archived = []
    if event is not None:
        archived = [person for person in event.coorganizers if person.is_deleted]
        if data.responsible_id is None and not event.responsible.is_deleted:
            raise HTTPException(status_code=422, detail="Выберите ответственного")

    ids = set(data.coorganizer_ids)
    if data.responsible_id is not None:
        ids.add(data.responsible_id)
    query = select(User).where(User.id.in_(ids), User.is_deleted.is_(False)).with_for_update(read=True)
    participants = {user.id: user for user in db.scalars(query)}
    if participants.keys() != ids:
        raise HTTPException(status_code=422, detail="Один из участников не найден")

    if event is None:
        event = Event()
        db.add(event)
    for field, value in data.model_dump(exclude={"coorganizer_ids"}, exclude_none=True).items():
        setattr(event, field, value)
    # В форме нет архивных участников. Сохраняем их для отчётов при правке других полей.
    event.coorganizers = archived + [participants[user_id] for user_id in data.coorganizer_ids]
    if not event.has_started(now):
        event.is_held = False
    db.flush()

    current_ids = event.participant_ids
    added = current_ids - original_ids
    removed = original_ids - current_ids
    if removed:
        db.execute(delete(notification_reads).where(
            notification_reads.c.event_id == event.id, notification_reads.c.user_id.in_(removed),
        ))
        db.execute(delete(PushDelivery).where(PushDelivery.event_id == event.id, PushDelivery.user_id.in_(removed)))
    if push_enabled and added:
        enqueue_assignments(db, event.id, added)

    result = db.get(Event, event.id, options=details, populate_existing=True)
    db.commit()
    return result


@router.get("", response_model=list[EventSummary])
def list_events(start: date, end: date, profile: CurrentProfile, db: Database, mine: bool = False):
    if mine and profile.id is None:
        raise HTTPException(status_code=403, detail="Фильтр доступен только пользователю")
    query = within_period(start, end, profile.id if mine else None)
    return db.scalars(query.options(visible_responsible)).all()


@router.get("/{event_id}", response_model=EventDetails)
def get_event(event_id: int, _profile: CurrentProfile, db: Database):
    event = db.get(Event, event_id, options=details)
    if event is None:
        raise HTTPException(status_code=404, detail="Мероприятие уже удалено или не найдено")
    return event


@router.post("", response_model=EventDetails, status_code=201, dependencies=[Depends(require_moderator_or_admin)])
def create_event(data: EventCreate, db: Database, request: Request):
    now = calendar_now(request)
    if data.date < now.date() and get_organization(db).block_past_creation:
        raise HTTPException(status_code=403, detail="Настройки организации запрещают создавать мероприятия в прошедшие дни.")
    return save_event(db, data, now, request.app.state.push_enabled)


@router.put("/{event_id}", response_model=EventDetails, dependencies=[Depends(require_moderator_or_admin)])
def update_event(event_id: int, data: EventUpdate, db: Database, request: Request):
    event = event_for_change(db, event_id)
    now = calendar_now(request)
    if data.date != event.date:
        rules = get_organization(db)
        if event.date < now.date() and rules.block_past_deletion:
            raise HTTPException(status_code=403, detail="Перенос мероприятий с прошедших дней запрещён.")
        if data.date < now.date() and rules.block_past_creation:
            raise HTTPException(status_code=403, detail="Перенос мероприятий на прошедшие дни запрещён.")
    return save_event(db, data, now, request.app.state.push_enabled, event)


@router.put("/{event_id}/completion", response_model=EventCompletion)
def set_completion(event_id: int, data: EventCompletion, profile: CurrentProfile, db: Database, request: Request):
    event = event_for_change(db, event_id)
    if profile.role not in ("ADMIN", "MODERATOR") and profile.id != event.responsible_id:
        raise HTTPException(status_code=403, detail="Изменить отметку может ответственный, модератор или администратор.")
    if not event.has_started(calendar_now(request)):
        raise HTTPException(status_code=422, detail="Отметка доступна с момента начала мероприятия.")
    event.is_held = data.is_held
    db.commit()
    return data


@router.delete("/{event_id}", status_code=204, dependencies=[Depends(require_moderator_or_admin)])
def delete_event(event_id: int, db: Database, request: Request):
    event = event_for_change(db, event_id)
    if event.date < calendar_now(request).date() and get_organization(db).block_past_deletion:
        raise HTTPException(status_code=403, detail="Настройки организации запрещают удалять мероприятия за прошедшие дни.")
    db.delete(event)
    db.commit()
    return Response(status_code=204)
