"""Одно дополнительное напоминание каждому участнику в день события."""

import asyncio
import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import selectinload

from app.features.events.birthdays import sync_birthdays
from app.features.events.models import Reminder
from app.features.push.queue import enqueue_assignments
from app.models import Event


def reminders(db, today, push):
    insert = sqlite_insert if db.get_bind().dialect.name == "sqlite" else pg_insert
    events = db.scalars(
        select(Event)
        .where(Event.date == today)
        .options(
            selectinload(Event.extra_leads), selectinload(Event.coorganizers), selectinload(Event.primary_lead)
        )
    )
    for event in events:
        targets = {u.id for u in event.leads + event.coorganizers if not u.is_deleted}
        if not targets:
            continue
        existing = db.scalars(select(Reminder.user_id).where(Reminder.event_id == event.id, Reminder.day == today))
        targets.difference_update(existing)
        if not targets:
            continue
        # Уникальный ключ защищает от повторной отправки при перезапусках и нескольких воркерах.
        values = [{"event_id": event.id, "user_id": uid, "day": today} for uid in targets]
        new = set(db.scalars(insert(Reminder).values(values).on_conflict_do_nothing().returning(Reminder.user_id)))
        if push and new:
            enqueue_assignments(db, event.id, new, daily=True)


async def run_daily(state, stop):
    def run(previous):
        today = datetime.now(ZoneInfo(state.settings.calendar_timezone)).date()
        with state.sessions.begin() as db:
            if previous != today:
                sync_birthdays(db, today)
            reminders(db, today, state.push_enabled)
        return today

    previous = None
    while not stop.is_set():
        try:
            previous = await asyncio.to_thread(run, previous)
        except Exception:
            logging.getLogger(__name__).exception("Не удалось обновить напоминания")
        try:
            await asyncio.wait_for(stop.wait(), 60)
        except TimeoutError:
            pass
