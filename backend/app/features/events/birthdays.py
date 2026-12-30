"""Дни рождения создаются на текущий и следующий год. Прошлые годы остаются в истории."""

from datetime import date, time

from sqlalchemy import delete, select
from sqlalchemy.orm import selectinload

from app.models import Event, User

from .assignments import remove_assignments
from .models import EventKind, Participation, Reminder


def sync_birthdays(db, today):
    users = db.scalars(select(User).where(~User.is_deleted).order_by(User.id)).all()
    moderators = [user for user in users if user.role == "MODERATOR"]
    moderator_ids = {m.id for m in moderators}
    kind = db.scalar(select(EventKind).where(EventKind.birthday, ~EventKind.archived))
    existing = {
        e.birthday_key: e
        for e in db.scalars(
            select(Event)
            .options(selectinload(Event.extra_leads), selectinload(Event.coorganizers))
            .where(Event.birthday_for.is_not(None), Event.date >= date(today.year, 1, 1))
        )
    }
    for user in users:
        if not user.birthday:
            continue
        for year in (today.year, today.year + 1):
            try:
                day = date.fromisoformat(f"{year}-{user.birthday}")
            except ValueError:  # 29 февраля в невисокосном году
                continue
            key = f"{user.id}-{year}"
            event = existing.pop(key, None)
            if event is None:
                event = Event(
                    birthday_key=key,
                    birthday_for=user.id,
                    start_time=time(0),
                    end_time=time(23, 59),
                    location="Весь день",
                    description="",
                )
                db.add(event)
            else:
                # У бывших модераторов не должны оставаться ответы и уведомления.
                remove_assignments(db, event, event.participant_ids - moderator_ids)
                if event.date != day:
                    for model in (Participation, Reminder):
                        db.execute(delete(model).where(model.event_id == event.id))
                    event.is_held = False
            event.title = ("День рождения · " + user.full_name)[:160]
            event.date = day
            event.kind = kind
            # В старых БД FK обязателен. При отсутствии модераторов никто не назначается.
            event.no_lead = not moderators
            event.primary_lead = moderators[0] if moderators else user
            event.extra_leads = moderators[1:]
    for event in existing.values():
        db.delete(event)
