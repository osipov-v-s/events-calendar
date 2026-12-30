from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import delete, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.database import Database
from app.features.auth.session import CurrentProfile, require_moderator_or_admin
from app.features.events.queries import calendar_now, within_period
from app.features.events.schemas import (
    EventCompletion,
    EventCreate,
    EventDetails,
    EventSummary,
    EventUpdate,
)
from app.features.organization.settings import get_organization
from app.features.push.queue import enqueue_assignments
from app.models import Event, User

from .assignments import remove_assignments
from .files import update_files
from .models import CalendarPolicy, Participation, Reminder
from .options import active_kind

router = APIRouter(prefix="/events", tags=["events"])
# Скрываем архивные записи только в календаре. PDF загружает исходный состав участников.
visible_responsible = joinedload(Event.primary_lead.and_(User.is_deleted.is_(False)))
summary = (
    visible_responsible,
    selectinload(Event.extra_leads.and_(User.is_deleted.is_(False))),
    joinedload(Event.kind),
)
details = (*summary, selectinload(Event.files), selectinload(Event.coorganizers.and_(User.is_deleted.is_(False))))


def event_for_change(db: Session, event_id: int) -> Event:
    event = db.get(Event, event_id, with_for_update=True)
    if event is None:
        raise HTTPException(status_code=404, detail="Мероприятие уже удалено или не найдено")
    return event


def save_event(
    db: Session,
    data: EventCreate | EventUpdate,
    now: datetime,
    push_enabled: bool,
    event: Event | None = None,
) -> Event:
    original_ids = event.participant_ids if event else set()
    archived = []
    if event is not None:
        if event.birthday_for:
            raise HTTPException(409, "Измените дату рождения в профиле.")
        archived = [person for person in event.coorganizers if person.is_deleted]
        if data.responsible_id is None and not event.responsible.is_deleted:
            raise HTTPException(status_code=422, detail="Выберите ответственного")

    ids = set(data.coorganizer_ids + data.extra_lead_ids)
    if data.responsible_id is not None:
        ids.add(data.responsible_id)
    query = select(User).where(User.id.in_(ids), User.is_deleted.is_(False)).with_for_update(read=True)
    participants = {user.id: user for user in db.scalars(query)}
    if participants.keys() != ids:
        raise HTTPException(status_code=422, detail="Один из участников не найден")

    if event is None:
        event = Event()
    if data.kind_id != event.kind_id and "kind_id" in data.model_fields_set:
        if data.kind_id is not None:
            if not db.get(CalendarPolicy, 1).enabled:
                raise HTTPException(422, "Палитра выключена.")
            active_kind(db, data.kind_id)
        event.kind_id = data.kind_id
    if event.id and (data.date, data.start_time) != (event.date, event.start_time):
        db.execute(delete(Participation).where(Participation.event_id == event.id))
        if data.date != event.date:
            db.execute(delete(Reminder).where(Reminder.event_id == event.id))
    for field, value in data.model_dump(
        include={"title", "description", "date", "location", "start_time", "end_time", "responsible_id"},
        exclude_none=True,
    ).items():
        setattr(event, field, value)
    # В форме нет архивных участников. Сохраняем их для отчётов при правке других полей.
    event.coorganizers = archived + [participants[user_id] for user_id in data.coorganizer_ids]
    # Старые клиенты не передают extra_lead_ids. Не допускаем двойного назначения.
    if event.id and "extra_lead_ids" not in data.model_fields_set:
        event.extra_leads = [p for p in event.extra_leads if p.id not in ids]
    else:
        event.extra_leads = [p for p in event.extra_leads if p.is_deleted] + [
            participants[i] for i in data.extra_lead_ids
        ]
    if data.uploads or data.keep_files is not None:
        update_files(event, data, db.get(CalendarPolicy, 1))
    if not event.has_started(now):
        event.is_held = False
    db.add(event)
    db.flush()

    current_ids = event.participant_ids
    added = current_ids - original_ids
    removed = original_ids - current_ids
    remove_assignments(db, event, removed)
    if push_enabled and added:
        enqueue_assignments(db, event.id, added)

    result = db.get(Event, event.id, options=details, populate_existing=True)
    db.commit()
    return result


@router.get("", response_model=list[EventSummary])
def list_events(
    start: date,
    end: date,
    profile: CurrentProfile,
    db: Database,
    mine: bool = False,
    user_id: int | None = None,
):
    if mine and profile.id is None:
        raise HTTPException(status_code=403, detail="Фильтр доступен только пользователю")
    if user_id is not None:
        require_moderator_or_admin(profile)
    query = within_period(start, end, profile.id if mine else user_id).options(*summary)
    if mine or user_id is None:
        return db.scalars(query).all()

    # В списке показываем только решение выбранного участника. Причина доступна в карточке.
    query = query.options(selectinload(Event.responses.and_(Participation.user_id == user_id)))
    result = []
    for event in db.scalars(query):
        item = EventSummary.model_validate(event)
        if event.responses:
            item.coming = event.responses[0].coming
        result.append(item)
    return result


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
        raise HTTPException(
            status_code=403, detail="Настройки организации запрещают создавать мероприятия в прошедшие дни."
        )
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
    if profile.role not in ("ADMIN", "MODERATOR") and profile.id not in {p.id for p in event.leads}:
        raise HTTPException(
            status_code=403, detail="Изменить отметку может ответственный, модератор или администратор."
        )
    if not event.has_started(calendar_now(request)):
        raise HTTPException(status_code=422, detail="Отметка доступна с момента начала мероприятия.")
    event.is_held = data.is_held
    db.commit()
    return data


@router.delete("/{event_id}", status_code=204, dependencies=[Depends(require_moderator_or_admin)])
def delete_event(event_id: int, db: Database, request: Request):
    event = event_for_change(db, event_id)
    if event.birthday_for:
        raise HTTPException(409, "Уберите дату рождения в профиле пользователя.")
    if event.date < calendar_now(request).date() and get_organization(db).block_past_deletion:
        raise HTTPException(
            status_code=403, detail="Настройки организации запрещают удалять мероприятия за прошедшие дни."
        )
    db.delete(event)
    db.commit()
    return Response(status_code=204)
