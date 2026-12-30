import asyncio
import logging
from datetime import UTC, datetime, timedelta

import firebase_admin
from firebase_admin import credentials, exceptions, messaging
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.features.push.models import PushDelivery, PushDevice
from app.models import Event

logger = logging.getLogger(__name__)
NOTIFICATION_CHANNEL = "event-assignments"


def initialize_sender(credentials_file: str):
    return firebase_admin.initialize_app(
        credentials.Certificate(credentials_file),
        {"httpTimeout": 10},
        name="calendar-push",
    )


def enqueue_assignments(db: Session, event_id: int, user_ids: set[int], daily=False) -> None:
    devices = db.scalars(select(PushDevice).where(PushDevice.user_id.in_(user_ids)).with_for_update(read=True))
    now = datetime.now(UTC)
    db.add_all(
        [
            PushDelivery(
                daily=daily, token=device.token, user_id=device.user_id, event_id=event_id, next_attempt=now
            )
            for device in devices
        ]
    )


def send_assignment(app, token: str, event: Event, daily=False) -> None:
    # На экране блокировки показываем только факт назначения.
    notification_tag = f"event-{event.id}" + ("-today" if daily else "")
    messaging.send(
        messaging.Message(
            token=token,
            notification=messaging.Notification(
                title="Сегодня вы участвуете в мероприятии" if daily else "Новое мероприятие",
                body="Откройте календарь, чтобы посмотреть детали."
                if daily
                else "Вас добавили в мероприятие. Откройте календарь, чтобы посмотреть детали.",
            ),
            data={"event_id": str(event.id), "date": event.date.isoformat()},
            android=messaging.AndroidConfig(
                priority="high",
                ttl=timedelta(days=1),
                notification=messaging.AndroidNotification(channel_id=NOTIFICATION_CHANNEL, tag=notification_tag),
            ),
            apns=messaging.APNSConfig(
                headers={
                    "apns-collapse-id": notification_tag,
                    "apns-expiration": str(int((datetime.now(UTC) + timedelta(days=1)).timestamp())),
                    "apns-push-type": "alert",
                },
                payload=messaging.APNSPayload(messaging.Aps(sound="default")),
            ),
        ),
        app=app,
    )


def deliver_one(sessions: sessionmaker, app) -> bool:
    with sessions.begin() as db:
        # Сначала блокируем устройство. Удаление токена также идёт от устройства к заданиям.
        job = db.execute(
            select(PushDelivery, PushDevice)
            .join(PushDevice, PushDevice.token == PushDelivery.token)
            .where(PushDelivery.next_attempt <= datetime.now(UTC))
            .order_by(PushDelivery.next_attempt, PushDelivery.id)
            .limit(1)
            .with_for_update(of=PushDevice, skip_locked=True)
        ).first()
        if job is None:
            return False
        delivery, device = job
        event = db.get(Event, delivery.event_id)
        if event is None or device.user_id != delivery.user_id or delivery.user_id not in event.participant_ids:
            db.delete(delivery)
            return True

        try:
            send_assignment(app, device.token, event, delivery.daily)
        except messaging.UnregisteredError:
            # База удалит оставшиеся задания для недействительного токена.
            db.delete(device)
        except exceptions.FirebaseError as exc:
            delivery.attempts += 1
            logger.warning("Push %s: %s, attempt %s", delivery.id, exc.code, delivery.attempts)
            if delivery.attempts >= 5:
                db.delete(delivery)
            else:
                delivery.next_attempt = datetime.now(UTC) + timedelta(seconds=30 * 2 ** (delivery.attempts - 1))
        else:
            db.delete(delivery)
        return True


async def run_worker(sessions: sessionmaker, app, stop: asyncio.Event) -> None:
    try:
        while not stop.is_set():
            try:
                if await asyncio.to_thread(deliver_one, sessions, app):
                    continue
            except Exception:
                logger.exception("Push queue processing failed")
            try:
                await asyncio.wait_for(stop.wait(), timeout=3)
            except TimeoutError:
                pass
    finally:
        firebase_admin.delete_app(app)
