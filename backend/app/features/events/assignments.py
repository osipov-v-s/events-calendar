from sqlalchemy import delete

from app.features.push.models import PushDelivery
from app.models import notification_reads

from .models import Participation, Reminder


def remove_assignments(db, event, removed):
    """Убираем прежние ответы и задания при изменении состава участников."""
    if removed:
        for model in (Participation, Reminder):
            db.execute(delete(model).where(model.event_id == event.id, model.user_id.in_(removed)))
        db.execute(
            delete(notification_reads).where(
                notification_reads.c.event_id == event.id,
                notification_reads.c.user_id.in_(removed),
            )
        )
        db.execute(
            delete(PushDelivery).where(PushDelivery.event_id == event.id, PushDelivery.user_id.in_(removed))
        )
